"""Owner decisions typed in a Claude Code prompt (owner decision E, 2026-12-06).

The UserPromptSubmit hook keeps the numbered choices the owner typed (第 1 筆核准, approve 2, 全部核准) as structured
data under <state_dir>/owner-choices/, never the prompt text. The decide action applies them for the agent: it takes
only the version and the gated event IDs the agent showed, never a verdict, and applies the latest owner-typed prompt
of this session once, within choice_window seconds, after the transcript confirms a person typed it.

This makes a forged decision evident, not impossible: the agent can read and write the state folder and the
transcript (docs/m1-design.md).
"""
import hashlib
import json
import os
from pathlib import Path
import time

from . import distill, pool, session, worker

WINDOW = 600
ACTIONS = ("approve", "return", "reject", "skip")
LIMIT = 50


def _key(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def choices_path(root, session_id):
    """Where the hook keeps one session's latest owner choices."""
    return Path(root) / "owner-choices" / (_key(session_id) + ".json")


def window(config):
    value = config.get("choice_window", WINDOW)
    pool.require(type(value) is int and 30 <= value <= 86400, "choice_window must be 30-86400 seconds")
    return value


def scopes(config):
    """Every scope the owner decides on: global plus each allowlisted project's scope."""
    items = config.get("allowlist") if isinstance(config.get("allowlist"), list) else []
    return list(dict.fromkeys(["global"] + [i["scope"] for i in items if isinstance(i, dict)
                                            and isinstance(i.get("scope"), str)]))


def _record(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        raise ValueError("the owner-choices record cannot be read; ask the owner to type the decision again")
    choices = data.get("choices") if isinstance(data, dict) else None
    pool.require(isinstance(data, dict) and data.get("v") == 1 and isinstance(data.get("at"), (int, float))
                 and isinstance(data.get("prompt"), str) and isinstance(data.get("transcript"), str)
                 and isinstance(choices, list) and 0 < len(choices) <= LIMIT
                 and all(isinstance(c, list) and len(c) == 2 and c[1] in ACTIONS
                         and (c[0] == "all" or (type(c[0]) is int and 1 <= c[0] <= 999)) for c in choices)
                 and isinstance(data.get("used", []), list),
                 "the owner-choices record is malformed; ask the owner to type the decision again")
    return data


def _typed(data, sid, headless):
    """The transcript's prompt record with the recorded promptId must be one a person typed (G3, distill.human)."""
    try:
        records = distill.read_window(data["transcript"])["records"]
    except (OSError, ValueError):
        records = []
    prompt = distill.correction_prompt(records, data["prompt"])
    pool.require(prompt is not None and prompt.get("sessionId") in (None, sid) and distill.human(prompt, headless),
                 "the recorded prompt is not one the owner typed in this session; ask the owner to type the decision")


def _save(path, data):
    temp = path.with_name(f"{path.name}.{os.urandom(3).hex()}.tmp")
    temp.write_text(json.dumps(data, ensure_ascii=True, sort_keys=True) + "\n", encoding="ascii")
    os.replace(temp, path)


def decide(config_path, args, repo=None, env=None, now=None, **sources):
    """Apply the owner's typed choices to the gated cards the agent showed (shown, in review-plan order)."""
    env = os.environ if env is None else env
    pool.require(set(args) <= {"config", "version", "shown"}, "decide takes version and shown only; the owner's "
                 "words decide, so no verdict or why is accepted")
    version, shown = args.get("version"), args.get("shown")
    pool.require(isinstance(version, str) and version, "give the review-plan version the owner saw")
    pool.require(isinstance(shown, list) and 0 < len(shown) <= 1000 and len(set(map(str, shown))) == len(shown),
                 "give shown: the gated event IDs in the numbered order shown to the owner")
    for event in shown:
        pool.label(event, "event_id")
    config = worker.load(config_path)
    if repo is not None:
        pool.require(os.path.normcase(os.path.realpath(repo)) == os.path.normcase(os.path.realpath(config["repo"])),
                     "--repo differs from the hooks configuration's pool")
    sid = session.current_id(env, **sources)
    pool.require(sid, "this Claude Code session cannot be identified (CLAUDE_CODE_SESSION_ID); run decide from the "
                      "session where the owner typed the decision")
    path = choices_path(worker._state_dir(config), sid)
    data = _record(path)
    pool.require(data is not None, "no owner decision is recorded for this session; ask the owner to type it, "
                                   "for example 第 1 筆核准")
    now = time.time() if now is None else now
    pool.require(0 <= now - data["at"] <= window(config),
                 "the owner's decision is older than choice_window; show the cards again and ask the owner")
    used = set(map(str, data.get("used", [])))
    todo = [c for c in data["choices"] if str(c[0]) not in used]
    pool.require(todo and "all" not in used, "the owner's decision was already applied; ask the owner again")
    _typed(data, sid, config.get("headless_human") is True)
    context = {"actor": "owner", "channel": "owner-prompt", "scopes": scopes(config)}
    plan = pool.dispatch("review-plan", config["repo"], context, {})
    cards = [card for group in plan["groups"] for card in group["candidates"] if card.get("gates")]
    if plan["version"] != version or [c["event_id"] for c in cards] != shown:
        return {"status": "stale", "ok": False, "version": plan["version"],
                "reason": "the gated cards changed since they were shown; run review-plan, show them again, "
                          "and ask the owner"}
    why = f"擁有者在對話中決定（prompt {_key(data['prompt'])}）"
    chosen = {c[0]: c[1] for c in todo if c[0] != "all"}
    every = next((c[1] for c in todo if c[0] == "all"), None)
    picks, results = [], []
    for n in sorted(chosen):
        if n > len(cards):
            results.append({"n": n, "status": "error", "error": f"there is no gated card {n}"})
        else:
            picks.append((n, chosen[n]))
    if every:
        picks += [(n, every) for n in range(1, len(cards) + 1) if n not in chosen and str(n) not in used]
    decisions = [{"event_id": cards[n - 1]["event_id"], "decision": action, "digest": cards[n - 1]["review_digest"],
                  "why": why} for n, action in picks]
    reply = pool.dispatch("review", config["repo"], context, {"decisions": decisions}) if decisions else {}
    by_event = {r["event_id"]: r for r in reply.get("results", [])}
    done = set()
    for n, action in picks:
        row = by_event[cards[n - 1]["event_id"]]
        results.append({"n": n, "decision": action, **row})
        if row["status"] not in {"error", "stale", "needs-review"}:
            done.add(str(n))
    if every:
        done.add("all")
    data["used"] = sorted(used | done)
    _save(path, data)
    out = {"version": reply.get("version", plan["version"]), "prompt": _key(data["prompt"]),
           "results": sorted(results, key=lambda r: r["n"]),
           "ok": all(r["status"] not in {"error", "stale", "needs-review"} for r in results)}
    if reply.get("push"):
        out["push"] = reply["push"]
    return out


def dispatch(action, repo, context, args):
    """CLI entry for decide; args["config"] names hooks.json, as for hook-status."""
    pool.require(action == "decide" and isinstance(args.get("config"), str), "unknown owner action or arguments")
    pool.require(Path(args["config"]).is_file(), "hooks.json not found: decide needs the Claude Code capture "
                 "installation, where the hook records what the owner typed (docs/pool.md#owner-choices)")
    return decide(args["config"], args, repo)
