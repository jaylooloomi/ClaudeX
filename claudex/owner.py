"""Owner decisions typed in a Claude Code prompt (owner decision E, 2026-12-06).

The UserPromptSubmit hook keeps the numbered choices the owner typed (第 1 筆核准, approve 2, 全部核准) as structured
data under <state_dir>/owner-choices/, never the prompt text. The decide action applies them for the agent: it takes
only the version and the gated event IDs the agent showed, never a verdict, and applies the latest owner-typed prompt
of this session once, within choice_window seconds, after the transcript confirms a person typed it.

The record must match the transcript: the prompt with the recorded promptId is in this session's own transcript
(<session id>.jsonl), a person typed it, and its text parses to the same choices. A card proposed or changed after
the owner typed is refused. The first decide fixes which event each number means, so a retry after a partial
failure never moves a number onto another card.

This makes a forged decision evident, not impossible: the agent can read and write the state folder and the
transcript (docs/m1-design.md).
"""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import time

from . import distill, hook, pool, session, worker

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
                 and isinstance(data.get("used", []), list)
                 and (data.get("map") is None or isinstance(data["map"], dict) and all(
                     isinstance(k, str) and isinstance(v, list) and len(v) == 2
                     and all(isinstance(x, str) for x in v) for k, v in data["map"].items())),
                 "the owner-choices record is malformed; ask the owner to type the decision again")
    return data


def _typed(data, sid, headless):
    """The prompt record with the recorded promptId, in this session's own transcript, must be one a person typed
    (G3, distill.human) and must name the same choices the record holds."""
    records = []
    if Path(data["transcript"]).name == f"{sid}.jsonl":
        try:
            records = distill.read_window(data["transcript"])["records"]
        except (OSError, ValueError):
            pass
    prompt = distill.correction_prompt(records, data["prompt"])
    pool.require(prompt is not None and prompt.get("sessionId") in (None, sid) and distill.human(prompt, headless)
                 and hook._choices("\n".join(distill._texts(prompt))) == data["choices"],
                 "the recorded prompt is not one the owner typed in this session; ask the owner to type the decision")


def _stamp(text):
    try:
        moment = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return float("inf")  # an unknown time counts as after the prompt
    return moment.timestamp() if moment.tzinfo else float("inf")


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
    numbers = data.get("map")
    if numbers is None:
        # The first decide: every card must be older than the owner's prompt, so the numbers mean what the owner saw.
        if any(_stamp(c.get("changed_at")) > data["at"] for c in cards):
            return {"status": "stale", "ok": False, "version": plan["version"],
                    "reason": "a gated card was proposed or changed after the owner typed; run review-plan, show "
                              "the cards again, and ask the owner"}
        numbers = data["map"] = {str(n): [c["event_id"], c["review_digest"]] for n, c in enumerate(cards, 1)}
        _save(path, data)
    waiting = {c["event_id"] for c in cards}
    why = f"擁有者在對話中決定（prompt {_key(data['prompt'])}）"
    chosen = {c[0]: c[1] for c in todo if c[0] != "all"}
    every = next((c[1] for c in todo if c[0] == "all"), None)
    picks, results = [], []
    for n in sorted(chosen):
        if str(n) not in numbers:
            results.append({"n": n, "status": "error", "error": f"there is no gated card {n}"})
        elif numbers[str(n)][0] not in waiting:
            results.append({"n": n, "status": "error", "event_id": numbers[str(n)][0],
                            "error": f"gated card {n} is no longer waiting for review"})
        else:
            picks.append((n, chosen[n]))
    if every:
        picks += [(int(n), every) for n in sorted(numbers, key=int) if int(n) not in chosen and n not in used
                  and numbers[n][0] in waiting]
    decisions = [{"event_id": numbers[str(n)][0], "decision": action, "digest": numbers[str(n)][1], "why": why}
                 for n, action in picks]
    reply = pool.dispatch("review", config["repo"], context, {"decisions": decisions}) if decisions else {}
    by_event = {r["event_id"]: r for r in reply.get("results", [])}
    done = set()
    for n, action in picks:
        row = by_event[numbers[str(n)][0]]
        results.append({"n": n, "decision": action, **row})
        if row["status"] not in {"error", "stale", "needs-review"}:
            done.add(str(n))
    if every and all(str(n) in done for n, _ in picks if n not in chosen):
        done.add("all")  # a card "all" failed on stays open for a retry, as a numbered one does
    data["used"] = sorted(used | done)
    _save(path, data)
    out = {"version": reply.get("version", plan["version"]), "prompt": _key(data["prompt"]),
           "results": sorted(results, key=lambda r: r["n"]),
           "ok": all(r["status"] not in {"error", "stale", "needs-review"} for r in results)}
    if reply.get("push") == "queued":
        # Owner decision E: push now that review released the pool lock; decide runs without --repo, so it pushes
        # itself, as distill-submit does. A failure keeps the commit and the push-due marker for a retry.
        out["push"] = worker.push(config, time.time()) or reply["push"]
    elif reply.get("push"):
        out["push"] = reply["push"]
    return out


def dispatch(action, repo, context, args):
    """CLI entry for decide; args["config"] names hooks.json, as for hook-status."""
    pool.require(action == "decide" and isinstance(args.get("config"), str), "unknown owner action or arguments")
    pool.require(Path(args["config"]).is_file(), "hooks.json not found: decide needs the Claude Code capture "
                 "installation, where the hook records what the owner typed (docs/pool.md#owner-choices)")
    return decide(args["config"], args, repo)
