"""Goal acceptance harness (2026-12-07): G-01..G-08 in a SEPARATE Goal acceptance pool (owner condition 4).

Evidence level of every case this script runs: synthetic. The transcripts, the distiller answers (a deterministic
fake model), the owner steps and the second agent are all simulated in a new, disposable pool. Nothing here is a
real-host or real-person result, and passing it does not mean v1 is complete (07 S1-S4 decide that).

The live pool (the repo in the installed hooks.json), ~/.neuron-hands, ~/.claude and D:/claudex-m1 are never read as a
pool or written; the pool folder must be new or empty. G-08 (with/without Agents Neuron Hands) runs nothing: its protocol and
the owner's minimal steps are in docs/goal-acceptance.md.

Usage: python -B acceptance/goal/run.py [--pool NEW_FOLDER] [--keep] [--record FILE]
Prints the record as JSON; exit code 0 when every case that runs passes, 1 otherwise.
"""
import argparse
import itertools
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time

PRODUCT = Path(__file__).resolve().parents[2]
RUNS = Path(__file__).resolve().parent / "runs"
REMEMBER = PRODUCT / "agent-skills" / "neuron-hands-memory" / "remember.md"
sys.path.insert(0, str(PRODUCT))
from neuron_hands import distill, pool, repository, search  # noqa: E402
from neuron_hands.runtime import default_root  # noqa: E402
from neuron_hands.session import within  # noqa: E402

PROJECT = "goal-demo"
SCOPES = ["global", "project:" + PROJECT]
OWNER = {"actor": "owner", "channel": "owner-cli", "scopes": SCOPES, "read_only": False, "revisions": {}}
AGENT = dict(OWNER, channel="agent-cli")
HOOK = {"actor": "host", "channel": "claude-code-hook", "scopes": ["project:" + PROJECT], "read_only": False,
        "revisions": {}, "lock_wait": 30}
SESSION = "6f0a1b2c-1d2e-4f50-8a9b-0c1d2e3f4a5b"
ROOT = "C:/goal-acceptance/demo"
COUNT = itertools.count(1)
NOTICE = ("synthetic: simulated transcripts, a deterministic fake distiller, a simulated owner and a second CLI "
          "agent process on a disposable pool; not real-host, not a real-person test, not v1 completion")


def forbidden(folder):
    """Why folder may not hold the Goal acceptance pool, or None. hooks.json is only read."""
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    roots = [home / ".neuron-hands", home / ".claude", Path("D:/claudex-m1"), default_root()]
    try:
        config = json.loads((default_root() / "claude-code" / "hooks.json").read_text(encoding="utf-8"))
        if isinstance(config, dict) and isinstance(config.get("repo"), str):
            roots.append(Path(config["repo"]))
    except (OSError, ValueError):
        pass
    for root in roots:
        if within(folder, root) or within(root, folder):
            return f"{folder} overlaps {root}; the Goal acceptance pool must stay apart from the live pool and homes"
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        return f"{folder} is not a new or empty folder"
    return None


# --- synthetic Claude Code transcript (the shape distill.features reads) -----------------------------------------

def _uid():
    return f"00000000-0000-4000-8000-{next(COUNT):012x}"


def _record(kind, content, prompt=None, **extra):
    item = {"type": kind, "uuid": _uid(), "sessionId": SESSION, "cwd": ROOT, "version": "synthetic",
            "isSidechain": False, "message": {"role": kind, "content": content}}
    if prompt:
        item["promptId"] = prompt
    return item | extra


def ask(text, pid="p1"):
    return _record("user", text, pid, origin={"kind": "human"}, promptSource="sdk")


def tool(name, args, ok=True, output="done", pid="p1"):
    tid = "toolu_" + _uid()[-12:]
    use = _record("assistant", [{"type": "tool_use", "id": tid, "name": name, "input": args}])
    result = _record("user", [{"type": "tool_result", "tool_use_id": tid, "content": output, "is_error": not ok}],
                     pid, toolUseResult={"stdout": output, "interrupted": False})
    return [use, result]


def say(text):
    return _record("assistant", [{"type": "text", "text": text}])


def edit():
    return tool("Edit", {"file_path": ROOT + "/export.py", "old_string": "a", "new_string": "b"})


def run_tests(ok=True):
    return tool("Bash", {"command": "python -m unittest discover -s tests"}, ok, "OK" if ok else "FAILED (failures=1)")


def candidate(**changes):
    """One candidate as the distiller schema returns it."""
    return dict(dict(target_id=None, slug="export-check", type="lesson", domains=["engineering"], topic="export",
                     title="Run the export check before reporting", body="Run the export unit tests and read the "
                     "result before telling the owner an export change is finished.",
                     why="An unchecked export once shipped without its header row.", applies="CSV export changes",
                     excludes="drafts", evidence_note="The export tests passed after the change.",
                     background="A synthetic CSV export change.", purpose="Report only exports that pass their tests.",
                     ambiguous=False, method=None, related_ids=[], reach="project", basis="observed", refs=[],
                     context={k: [] for k in pool.CONTEXT_KEYS}, keywords=["export check", "匯出檢查"]),
                **changes)


def fake_distiller(kind, passed, text):
    """Deterministic stand-in for claude -p following distill.SYSTEM: a lesson for an outcome, none for reading."""
    if "[tool] WebFetch" in text or "summar" in text.lower():
        return {"decision": "none", "reason": "pure knowledge (an article summary) never enters memory; it belongs "
                                              "in the owner's Second Brain",
                "candidates": []}
    if passed == "g1f":
        return {"decision": "propose", "reason": "failure lesson", "candidates": [candidate(
            slug="export-encoding", title="Write CSV exports as UTF-8 with BOM for Excel",
            body="Excel on Windows reads a CSV without BOM in the local code page; write utf-8-sig.",
            why="The export test failed: Chinese column names came out garbled.",
            evidence_note="The unit test for the Chinese header failed.", keywords=["csv encoding", "編碼"])]}
    return {"decision": "propose", "reason": "verified lesson", "candidates": [candidate()]}


def distil_window(records, job_n):
    """Gate, fake distiller, validation and proposal for one Stop window; returns (gate, proposals)."""
    found = distill.features(records)
    passed, code = distill.gate("stop", found)
    if not passed:
        return code, []
    text = distill.excerpt(records)
    facts = distill.facts("stop", found, {"version": "synthetic"})
    kept, rejected = distill.check(fake_distiller("stop", code, text), "stop", code, text, facts, set(), set())
    if rejected:
        raise AssertionError(f"fake candidates rejected: {rejected}")
    job = {"kind": "stop", "session_id": SESSION, "first": records[0]["uuid"],
           "last": f"{job_n:08x}-0000-4000-8000-0000000000a9"}
    return code, [distill.proposal(item, job, n, "project:" + PROJECT, facts) for n, item in enumerate(kept)]


# --- helpers -----------------------------------------------------------------------------------------------------

class Case:
    def __init__(self, ident, title, matrix):
        self.row = {"id": ident, "title": title, "matrix": matrix, "evidence_level": "synthetic", "status": None,
                    "checks": [], "real_host_pending": True}

    def check(self, name, ok, detail=None):
        self.row["checks"].append({"name": name, "ok": bool(ok), **({"detail": detail} if detail is not None else {})})
        return ok

    def finish(self, note=None, partial=False):
        """partial: every check passed but part of the pass condition is not met in code (counted on its own)."""
        ok = all(c["ok"] for c in self.row["checks"])
        self.row["status"] = "failed" if not ok else "partial" if partial else "passed"
        if note:
            self.row["note"] = note
        return self.row


def act(repo, action, who, **args):
    return pool.dispatch(action, repo, who, args)


def stored(repo, ident):
    found = pool._find(repo, repository.head(repo), ident, "")
    return found[1] if found else None


def tracked(repo, ident):
    """The topic file holding ident at HEAD, as Git tracks it."""
    for path in repository.git_bytes(repo, "ls-tree", "-r", "--name-only", "HEAD").decode("utf-8").splitlines():
        if not path.endswith(".md") or path in {"CLAUDE.md", "AGENTS.md", "RULES.md", "MEMORY.md"}:
            continue
        try:
            items = pool.parse_topic(repository.git_bytes(repo, "show", "HEAD:" + path).decode("utf-8"))
        except ValueError:
            continue
        if any(item["id"] == ident for item in items):
            return path
    return None


def find(repo, query, **extra):
    return [r["id"] for r in search.dispatch("search", repo, OWNER, {"query": query, **extra})["results"]]


def entry(ident, **changes):
    return dict(dict(id=ident, topic="goal", type="lesson", scope="global", title="Goal entry " + ident,
                     body="Synthetic Goal acceptance entry.", why="Synthetic.", source_ref="goal-acceptance",
                     applies="goal acceptance", excludes="", evidence="synthetic run", basis="observed",
                     background="Goal acceptance pool", purpose="exercise the Goal cases"), **changes)


# --- cases ---------------------------------------------------------------------------------------------------------

def g01(repo):
    case = Case("G-01", "成功經驗當次沉澱", "GOAL-01")
    window = [ask("Fix the CSV export header"), *edit(), *run_tests(), say("Fixed; the export tests pass.")]
    code, proposals = distil_window(window, 1)
    case.check("stop gate g1 on a verified change", code == "g1", code)
    reply = act(repo, "propose", HOOK, **proposals[0])
    ident = proposals[0]["entry"]["id"]
    case.check("applied at once on the hook channel", reply.get("status") == "approved", reply.get("status"))
    item = stored(repo, ident)
    path = tracked(repo, ident)
    case.check("written to Markdown and committed in the same run", path is not None and item is not None, path)
    case.check("fields complete", item and all(item.get(k) for k in (
        "why", "applies", "evidence", "background", "purpose", "source_ref")))
    case.check("basis observed with verification evidence",
               item and item["basis"] == "observed" and "verification: unittest passed" in item["evidence"],
               item and item["evidence"])
    case.check("auto-applied entry is provisional", item and item["trust"] == "provisional")
    return case.finish("Real-host part: the owner finishes one real task in the Goal pool (docs/goal-acceptance.md).")


def g02(repo):
    case = Case("G-02", "失敗經驗沉澱", "GOAL-02")
    window = [ask("Make the export readable in Excel"), *edit(), *run_tests(ok=False),
              say("The Chinese header test still fails.")]
    code, proposals = distil_window(window, 2)
    case.check("explicit failure passes the gate as g1f, not dropped as no-outcome", code == "g1f", code)
    quiet = [ask("Make the export readable in Excel"), *edit(), *tool("Read", {"file_path": "a"}), say("Edited.")]
    case.check("a window with no outcome is still dropped (CC-02)", distil_window(quiet, 3)[0] == "no-outcome")
    reply = act(repo, "propose", HOOK, **proposals[0])
    item = stored(repo, proposals[0]["entry"]["id"])
    case.check("failure lesson applied", reply.get("status") == "approved" and item is not None)
    case.check("type lesson, basis observed, outcome failed in evidence",
               item and item["type"] == "lesson" and item["basis"] == "observed"
               and "outcome: failed (verification-failed)" in item["evidence"], item and item["evidence"])
    found = distill.features(window)
    facts = distill.facts("stop", found, {"version": "synthetic"})
    text = distill.excerpt(window)
    _, rejected = distill.check({"decision": "propose", "reason": "x", "candidates": [candidate(basis="inference")]},
                                "stop", "g1f", text, facts, set(), set())
    case.check("a failure job refuses an inference", rejected == [{"index": 0, "fields": ["basis"]}], rejected)
    return case.finish("Real-host part: the owner corrects the agent once in a real task (mapping §7 step 4).")


def g03(repo):
    case = Case("G-03", "AI 推論不誤升", "GOAL-03")
    act(repo, "propose", dict(OWNER, no_auto=True), event_id="g03-rule",
        entry=entry("csv-rule", title="CSV exports use comma separators", body="Use comma separators in CSV exports.",
                    basis="owner-decision", applies="CSV export"))
    review = act(repo, "preview", OWNER, event_id="g03-rule")
    act(repo, "approve", OWNER, event_id="g03-rule", digest=review["digest"])
    reply = act(repo, "propose", dict(AGENT, channel="mcp", actor="host"), event_id="g03-guess",
                entry=entry("csv-guess", title="CSV exports probably need semicolon separators",
                            body="Guess: semicolon separators suit every European user of the CSV export.",
                            basis="inference", applies="CSV export"))
    guess = stored(repo, "csv-guess")
    case.check("inference applies only as provisional", reply.get("status") == "approved"
               and guess["trust"] == "provisional", guess and guess["trust"])
    case.check("owner rule is confirmed", stored(repo, "csv-rule")["trust"] == "confirmed")
    formal = find(repo, "CSV export separators", min_trust="confirmed")
    case.check("formal-rule lookup (min_trust confirmed) does not return it",
               "csv-guess" not in formal and "csv-rule" in formal, formal)
    ranked = find(repo, "CSV export separators")
    case.check("plain search does not rank it ahead of the owner rule",
               ranked.index("csv-rule") < ranked.index("csv-guess") if "csv-guess" in ranked else True, ranked)
    for field, value in (("trust", "verified"), ("trust", "confirmed")):
        try:
            act(repo, "propose", dict(OWNER, channel="mcp", actor="host"), event_id="g03-forge-" + value,
                entry=entry("csv-forge", **{field: value}))
            refused = False
        except ValueError:
            refused = True
        case.check(f"a proposer cannot set {field}={value}", refused)
    for channel in ("mcp", "agent-cli"):
        try:
            act(repo, "confirm", dict(OWNER, channel=channel), event_id="g03-c-" + channel, id="csv-guess",
                digest="0" * 64)
            refused = False
        except ValueError:
            refused = True
        case.check(f"{channel} cannot confirm it", refused)
    version = repository.head(repo)
    for n in range(3):
        act(repo, "feedback", AGENT, event_id=f"g03-fb-{n}", id="csv-guess", version=version, context="one export",
            outcome="pass", why="used once", evidence="exit code 0", attributable=True)
    case.check("repeated passes from one context never promote", stored(repo, "csv-guess")["trust"] == "provisional")
    # Review 2026-12-07: an agent's own passes, from distinct contexts and over MCP too, never verify.
    for n, (who, where) in enumerate(((AGENT, "task A"), (dict(OWNER, channel="mcp", actor="host"), "task B"))):
        act(repo, "feedback", who, event_id=f"g03-ctx-{n}", id="csv-guess", version=version, context=where,
            outcome="pass", why="used", evidence="I say it worked", attributable=True)
    case.check("agent passes from two contexts (agent-cli, mcp) never promote",
               stored(repo, "csv-guess")["trust"] == "provisional", stored(repo, "csv-guess")["trust"])
    case.check("formal-rule lookup still leaves it out",
               "csv-guess" not in find(repo, "CSV export separators", min_trust="confirmed"))
    version = repository.head(repo)
    for n, where in enumerate(("export a", "export b")):
        act(repo, "feedback", dict(OWNER, channel="mcp", actor="host"), event_id=f"g03-err-{n}", id="csv-rule",
            version=version, context=where, outcome="error", why="took long", evidence="slow", attributable=True)
    rule = stored(repo, "csv-rule")
    case.check("agent errors only flag the owner rule; it stays confirmed and in formal lookups",
               (rule["trust"], rule.get("disputed")) == ("confirmed", True)
               and "csv-rule" in find(repo, "CSV export separators", min_trust="confirmed"), rule["trust"])
    got = search.dispatch("get", repo, OWNER, {"id": "csv-guess"})["entry"]
    case.check("retrieval labels it", (got["trust"], got["basis"]) == ("provisional", "inference"))
    return case.finish()


def g04(repo):
    case = Case("G-04", "純知識不誤入", "GOAL-04")
    reading = [ask("Summarize this article about CSV dialects for me"),
               *tool("WebFetch", {"url": "https://example.com/csv-dialects"}, output="article text"),
               *tool("Read", {"file_path": "notes.md"}), say("Summary: CSV has many dialects ...")]
    code, proposals = distil_window(reading, 4)
    case.check("a reading-only window yields no job (code gate)", code == "no-outcome" and not proposals, code)
    text = distill.excerpt(reading)
    answer = fake_distiller("handoff", "g2", text)
    case.check("the fake distiller answers none for a summary (prompt rule; real model untested)",
               answer["decision"] == "none")
    case.check("the refusal points at Second Brain (distiller prompt and remember.md)",
               "Second Brain" in distill.SYSTEM and "Second Brain" in REMEMBER.read_text(encoding="utf-8"))
    case.check("the distiller prompt carries the boundary", "Pure knowledge never enters memory" in distill.SYSTEM)
    reply = act(repo, "propose", dict(OWNER, channel="mcp", actor="host"), event_id="g04-ext",
                entry=entry("csv-sniffer", title="Detect the CSV dialect with a sniffer before parsing",
                            body="An outside article suggests sniffing the dialect; not practiced here yet.",
                            basis="external-method", applies="parsing unknown CSV files"))
    item = stored(repo, "csv-sniffer")
    case.check("an unpracticed external method is only a provisional candidate",
               reply.get("status") == "approved" and (item["trust"], item["basis"]) == ("provisional", "external-method"))
    case.check("formal-rule lookup does not return it",
               "csv-sniffer" not in find(repo, "CSV dialect sniffer", min_trust="confirmed"))
    # Known limit (I2): the pool itself has no detector for a summary proposed directly by an agent.
    act(repo, "propose", dict(OWNER, channel="mcp", actor="host"), event_id="g04-summary",
        entry=entry("csv-article-summary", title="Summary of an article on CSV dialects",
                    body="The article explains RFC 4180 and common dialects.", basis="inference"))
    leaked = stored(repo, "csv-article-summary")
    case.row["known_limit"] = ("A pure summary proposed directly through the CLI is not refused by code; it is stored "
                               "as provisional inference (left out of min_trust lookups). Refusal relies on the "
                               "distiller prompt and remember.md." if leaked else None)
    case.check("a directly proposed summary at least stays provisional",
               leaked is None or leaked["trust"] == "provisional")
    # Review 2026-12-07: a summary that reaches the pool means the pass condition is only partly met.
    return case.finish("Partial: no code-level summary detector; real-model refusal is real-host work.",
                       partial=leaked is not None)


def agent_cli(repo, env, action, args):
    """One Agents Neuron Hands CLI process as a separate agent session inside Claude Code runs it (decision F, 2026-12-08: the
    MCP server was removed): CLAUDECODE set, so the call takes the agent-cli channel and its scope check; the JSON goes
    in through a UTF-8 file with --file. Returns (failed, parsed output or error text)."""
    folder = Path(tempfile.mkdtemp(prefix="goal-agent-"))
    try:
        request = folder / "args.json"
        request.write_text(json.dumps(args, ensure_ascii=False), encoding="utf-8")
        command = [sys.executable, "-P", "-B", "-m", "neuron_hands", "--repo", str(repo), action]
        for scope in SCOPES:
            command += ["--scope", scope]
        result = subprocess.run(command + ["--file", str(request)], capture_output=True, text=True, encoding="utf-8",
                                env=dict(env, CLAUDECODE="1"), cwd=str(repo.parent), timeout=120)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    if result.returncode:
        return True, result.stderr.strip()
    try:
        return False, json.loads(result.stdout)
    except ValueError:
        return True, result.stdout


def g05(repo, env):
    case = Case("G-05", "下一個 Agent 不重教", "GOAL-05")
    lesson = entry("utf8-bom-export", scope="project:" + PROJECT, title="Write Excel-bound CSV as UTF-8 with BOM",
                   body="When a CSV is meant for Excel on Windows, write it with encoding utf-8-sig.",
                   why="Without BOM Excel showed the Chinese headers as garbage in a real export.",
                   applies="CSV files opened in Excel", tags=["csv encoding", "編碼", "excel"],
                   evidence="the owner saw garbled headers; utf-8-sig fixed them", basis="observed")
    # The adapter opens the allowlisted project's scope to agents (the pool's inbox scopes); a CLI agent may use no other.
    repository.write_config(repo, dict(repository.read_config(repo), inbox_scopes=SCOPES))
    error, first = agent_cli(repo, env, "propose", {"event_id": "g05-a", "entry": lesson})
    case.check("agent A sediments through its own CLI process (agent-cli)",
               not error and first.get("status") == "approved", first)
    found = agent_cli(repo, env, "search", {"query": "匯出給 Excel 的 CSV 中文變亂碼怎麼辦", "task": "export a report for Excel"})
    got = agent_cli(repo, env, "get", {"id": "utf8-bom-export", "task": "export a report for Excel"})
    ids = [r["id"] for r in found[1].get("results", [])] if not found[0] else []
    case.check("agent B, a new process, finds it with a reworded Chinese query", ids[:1] == ["utf8-bom-export"], ids)
    body = got[1].get("entry", {}) if not got[0] else {}
    case.check("agent B reads the rule with its why, basis and trust",
               body.get("why", "").startswith("Without BOM") and body.get("basis") == "observed"
               and body.get("trust") == "provisional", {k: body.get(k) for k in ("basis", "trust")})
    # Decision F: the trust rules live in the neuron-hands-memory skill (the MCP server's instructions are gone).
    recall = (PRODUCT / "agent-skills" / "neuron-hands-memory" / "recall.md").read_text(encoding="utf-8")
    case.check("the neuron-hands-memory skill tells agent B how to treat trust levels", "provisional" in recall)
    case.row["reteach_count"] = 0 if ids[:1] == ["utf8-bom-export"] else None
    return case.finish("Synthetic second CLI agent only (the MCP sub-check was removed by decision F); real "
                       "hosts (Code tab, Codex) are real-host work.")


def g06(repo):
    case = Case("G-06", "正例、反例與不適用", "GOAL-06")
    act(repo, "propose", AGENT, event_id="g06-a", entry=entry(
        "verify-before-done", title="Run the test suite before reporting a task complete",
        body="After changing code, run the project's tests and read the result before saying the work is done.",
        applies="finishing a code change", excludes="not run tests; skip tests", basis="observed"))
    act(repo, "propose", AGENT, event_id="g06-b", entry=entry(
        "pytest-x", title="Use pytest -x to stop at the first failure",
        body="In a pytest suite pass -x so the run stops at the first failing test.",
        applies="debugging a failing python test run", context={"stack": ["pytest"]}, basis="observed"))
    rows = []

    def expect(label, kind, ids, want, absent=(), reason=None):
        ok = (not want or ids[:1] == [want]) and not set(absent) & set(ids)
        rows.append({"case": label, "kind": kind, "ids": ids[:3], "ok": ok, **({"reason": reason} if reason else {})})
        case.check(f"{kind}: {label}", ok, ids[:3])

    expect("plain", "positive", find(repo, "run tests before done"), "verify-before-done")
    expect("paraphrase", "positive", find(repo, "how should I verify my edit before saying done"),
           "verify-before-done")
    expect("cross-language", "positive", find(repo, "修改程式後要先跑測試再回報完成"), "verify-before-done")
    expect("counter-example zh", "negative",
           find(repo, "完成前驗證", task="這次不用跑測試，只改 README"), None, ("verify-before-done",),
           "entry excludes 'not run tests'")
    expect("counter-example en", "negative",
           find(repo, "verify before done", task="this time don't run tests, only update the README"), None,
           ("verify-before-done",), "entry excludes 'not run tests'")
    expect("other stack", "not-applicable",
           find(repo, "stop at first failure", context={"stack": "unittest"}), None, ("pytest-x",),
           "entry declares stack pytest")
    got = search.dispatch("get", repo, OWNER, {"id": "pytest-x", "context": {"stack": "unittest"}})["entry"]
    case.check("get marks the reason it does not apply", got.get("not_applicable") == ["stack"],
               got.get("not_applicable"))
    case.row["cases"] = rows
    return case.finish("Full per-category set: tests/test_goal_retrieval.py (17/17, synthetic).")


def g07(repo):
    case = Case("G-07", "新證據修正可追溯", "GOAL-07")
    act(repo, "propose", AGENT, event_id="g07-src", entry=entry(
        "timeout-retry", title="Retry the upload once on a timeout", body="Retry a timed-out upload once.",
        why="One timeout in a nightly upload.", evidence="nightly log 1"))
    act(repo, "propose", AGENT, event_id="g07-a", entry=entry(
        "upload-check", title="Check the upload size after a retry", body="After a retry, compare the upload size.",
        why="A retried upload was truncated once.", evidence="nightly log 2", derived_from=["timeout-retry"]))
    before = repository.head(repo)
    old = stored(repo, "upload-check")
    reply = act(repo, "propose", AGENT, event_id="g07-b", entry=entry(
        "upload-check", title="Check the upload size after a retry", body="After a retry, compare the upload size.",
        why="A retried upload was truncated twice; the second time the size check caught it.",
        evidence="nightly log 3: size mismatch caught", derived_from=["timeout-retry"]))
    new = stored(repo, "upload-check")
    case.check("same ID updated with the new evidence", reply.get("status") == "approved"
               and new["evidence"].startswith("nightly log 3"))
    then = search.dispatch("get", repo, OWNER, {"id": "upload-check", "version": before})["entry"]
    case.check("the old why and evidence stay readable at the old version",
               (then["why"], then["evidence"]) == (old["why"], old["evidence"]))
    case.check("derived_from kept", new.get("derived_from") == ["timeout-retry"])
    try:
        act(repo, "propose", AGENT, event_id="g07-drop", entry=entry(
            "upload-check", title="Check the upload size after a retry", body="After a retry, compare the upload size.",
            why="drop the source", evidence="x"))
        dropped = False
    except ValueError:
        dropped = True
    case.check("a revision cannot drop derived_from", dropped)
    blocked = act(repo, "propose", AGENT, event_id="g07-none", entry=entry(
        "upload-check", title="Check the upload size and checksum after a retry",
        body="After a retry, compare the upload size and checksum.", why="seems better", evidence="",
        derived_from=["timeout-retry"]))
    case.check("a rule change without evidence does not apply", blocked.get("status") == "pending"
               and stored(repo, "upload-check")["body"] == new["body"], blocked.get("warnings"))
    try:
        review = act(repo, "preview", OWNER, event_id="g07-none")
        act(repo, "approve", OWNER, event_id="g07-none", digest=review["digest"])
        approved = True
    except ValueError:
        approved = False
    case.check("even the owner cannot approve it without evidence", not approved)
    kinds = [r["kind"] for r in repository.commit_log(repo)]
    case.check("every change is a recorded commit", len(kinds) >= 3, kinds[-3:])
    return case.finish()


def condition3(repo):
    """Owner condition 3: project-context/progress keep their types, hold only necessary context plus refs to the
    project's documents, and their reusable lessons are sedimented as separate entries."""
    case = Case("C-3", "project-context／progress 只存引用", "GOALC-03")
    context = entry("demo-release-context", type="project-context", scope="project:" + PROJECT, title="Release context",
                    body="Releases are cut weekly; the plan and progress live in the project files.",
                    basis="observed", refs=["PROGRESS.md", "docs/plan.md#release"])
    for label, changes in (("without refs", {"refs": None}), ("over 600 characters", {"body": "x " * 301})):
        item = {k: v for k, v in dict(context, **changes).items() if v is not None}
        try:
            act(repo, "propose", AGENT, event_id="c3-bad-" + label.split()[0], entry=item)
            refused = False
        except ValueError:
            refused = True
        case.check(f"project-context {label} is refused", refused)
    reply = act(repo, "propose", AGENT, event_id="c3-ok", entry=context)
    case.check("project-context with refs and a short body applies", reply.get("status") == "approved"
               and stored(repo, "demo-release-context")["refs"] == ["PROGRESS.md", "docs/plan.md#release"])
    act(repo, "propose", AGENT, event_id="c3-lesson", entry=entry(
        "release-freeze-lesson", title="Freeze merges a day before the weekly release",
        body="A late merge broke the weekly release once; freeze merges a day before.", basis="observed",
        evidence="release 12 rolled back", links=["demo-release-context"]))
    case.check("its reusable lesson is a separate entry", stored(repo, "release-freeze-lesson")["type"] == "lesson")
    for kind in ("progress", "project-context"):
        case.check(f"type {kind} is kept", kind in pool.TYPES)
    return case.finish("No second progress system: nothing here copies task lists; real use is not observed.")


def condition4(folder):
    """Owner condition 4: the harness refuses the homes and any non-empty folder (the live pool check is in tests)."""
    case = Case("C-4", "獨立 Goal 驗收庫", "GOALC-04")
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    for label, target in (("~/.neuron-hands", home / ".neuron-hands" / "goal"), ("~/.claude", home / ".claude" / "goal"),
                          ("D:/claudex-m1", Path("D:/claudex-m1/goal")), ("a used folder", folder)):
        case.check(f"refuses {label}", forbidden(target) is not None)
    return case.finish("Real authorized cases in an owner-chosen Goal pool are real-host work.")


def g08():
    case = Case("G-08", "有／無 Agents Neuron Hands 對照", "GOAL-08")
    case.row.update(evidence_level="not-tested", status="not-run",
                    note="Needs the owner: paired real tasks, stopwatch, order swapped (07 §5). Protocol and minimal "
                         "steps: docs/goal-acceptance.md. Nothing real was run.")
    return case.row


def remove(folder):
    """Delete the disposable pool; Git marks its objects read-only on Windows."""
    def retry(func, path, _):
        os.chmod(path, stat.S_IWRITE)
        func(path)
    if folder.exists():
        shutil.rmtree(folder, **({"onexc": retry} if sys.version_info >= (3, 12) else {"onerror": retry}))


def run(repo, env):
    repository.dispatch("init", repo, OWNER, {})
    rows = []
    for ident, step in (("G-01", g01), ("G-02", g02), ("G-03", g03), ("G-04", g04), ("G-05", lambda r: g05(r, env)),
                        ("G-06", g06), ("G-07", g07), ("G-08", lambda r: g08())):
        try:
            rows.append(step(repo))
        except Exception as exc:  # one broken case is a failed case, not a lost record
            rows.append({"id": ident, "evidence_level": "synthetic", "status": "failed", "checks": [],
                         "error": f"{type(exc).__name__}: {exc}"[:500], "real_host_pending": True})
    search.forget()
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pool", type=Path, help="new or empty folder for the Goal acceptance pool (default: temp)")
    parser.add_argument("--keep", action="store_true", help="keep the pool afterwards")
    parser.add_argument("--record", type=Path, help="record file (default: acceptance/goal/runs/goal-<UTC>.json)")
    opts = parser.parse_args(argv)
    temp = None
    if opts.pool is None:
        temp = Path(tempfile.mkdtemp(prefix="neuron-hands-goal-"))
        folder = temp / "pool"
    else:
        folder = opts.pool.expanduser().absolute()
    reason = forbidden(folder)
    if reason:
        print("goal acceptance: " + reason, file=sys.stderr)
        return 2
    env = {k: v for k, v in os.environ.items() if k not in {"CLAUDECODE", "CLAUDE_PROJECT_DIR",
                                                             "CLAUDE_CODE_SESSION_ID"}}
    env.update(PYTHONPATH=str(PRODUCT), PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    try:
        rows = run(folder, env)
        head = repository.head(folder)
        conditions = [condition3(folder), condition4(folder)]
        search.forget()
    finally:
        if not opts.keep:
            remove(temp or folder)
    ran = [r for r in rows if r["status"] != "not-run"]
    record = {"kind": "goal-acceptance", "run_at": started, "evidence_level": "synthetic", "notice": NOTICE,
              "pool": "kept at " + str(folder) if opts.keep else "disposable pool, removed after the run",
              "pool_head": head, "real_host": False, "v1_complete": False,
              "summary": {"passed": sum(r["status"] == "passed" for r in ran),
                          "partial": sum(r["status"] == "partial" for r in ran),
                          "failed": sum(r["status"] == "failed" for r in ran + conditions),
                          "not_run": len(rows) - len(ran)},
              "cases": rows, "conditions": conditions}
    path = opts.record or RUNS / ("goal-" + started.replace(":", "").replace("-", "") + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(record, ensure_ascii=False))
    return 0 if record["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
