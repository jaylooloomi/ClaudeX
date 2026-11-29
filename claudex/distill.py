"""Rule gates, transcript excerpts, redaction and the isolated claude -p call for background capture."""
import json
import os
import re

from .pool import require


MAX_LINE = 1 << 20
MAX_WINDOW = 32 << 20
MUTATING = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit"})
SHELLS = frozenset({"Bash", "PowerShell"})
# Verification commands that make a change a verified outcome (G1); allowlist entries add their own.
VERIFY = {
    "pytest": r"\bpytest\b", "unittest": r"\bunittest\b", "tox": r"\btox\b", "nox": r"\bnox\b",
    "npm test": r"\b(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?test\b", "vitest": r"\bvitest\b", "jest": r"\bjest\b",
    "cargo test": r"\bcargo\s+test\b", "go test": r"\bgo\s+test\b", "dotnet test": r"\bdotnet\s+test\b",
    "maven": r"\bmvn\b.*\b(?:test|verify)\b", "gradle": r"\bgradlew?\b.*\b(?:test|check)\b",
    "make test": r"\bmake\s+(?:test|check)\b", "ruff": r"\bruff\b", "mypy": r"\bmypy\b", "tsc": r"\btsc\b",
    "eslint": r"\beslint\b", "pester": r"\bInvoke-Pester\b",
}
DECISION = re.compile(r"決定|決策|改用|採用|取捨|定案|\b(?:decided|decision|go with|instead of|trade-?off|chose)\b", re.I)
PROPOSE = re.compile(r"mcp__.*claudex.*__propose\Z")
INTERRUPTED = "[Request interrupted by user"


def _skip(stream, pos, end):
    """Position just past the next newline in [pos, end), or None when the window ends first."""
    stream.seek(pos)
    while pos < end:
        chunk = stream.readline(min(MAX_LINE, end - pos))
        if not chunk:
            return None
        pos += len(chunk)
        if chunk.endswith(b"\n"):
            return pos
    return None


def _keep(window, seen, line, start):
    if not line.strip():
        return
    try:
        record = json.loads(line)
    except ValueError:
        record = None
    if not isinstance(record, dict):
        window["unparsable"] += 1
        return
    if isinstance(record.get("version"), str):
        window["version"] = record["version"]
    if isinstance(record.get("cwd"), str):
        window["cwds"].setdefault(record["cwd"], start)
    if (record.get("type") not in ("user", "assistant") or record.get("isSidechain")
            or record.get("isMeta") or record.get("isCompactSummary")):
        return
    if not isinstance(record.get("uuid"), str) or not isinstance(record.get("message"), dict):
        window["unparsable"] += 1
    elif record["uuid"] not in seen:
        seen.add(record["uuid"])
        window["records"].append(record)
        window["starts"].append(start)


def read_window(path, start=0, end=None):
    """Stream the complete transcript lines of [start, end): the newest 32 MiB at most, lines over 1 MiB skipped.

    Only main-chain user and assistant records count, once per uuid; isMeta, compact summaries and other
    record types are left out. An unfinished last line stays unread, so "next" is where the next window starts.
    """
    window = {"records": [], "starts": [], "next": start, "truncated": False, "skipped": 0,
              "unparsable": 0, "version": None, "cwds": {}}
    seen = set()
    with open(path, "rb") as stream:
        size = stream.seek(0, os.SEEK_END)
        end = size if end is None else min(end, size)
        require(0 <= start <= end, "the transcript is shorter than the cursor")
        if end - start > MAX_WINDOW:
            start, window["truncated"] = end - MAX_WINDOW, True
            stream.seek(start - 1)
            if stream.read(1) != b"\n":
                start = _skip(stream, start, end)
                if start is None:
                    return window
        pos = start
        stream.seek(pos)
        while pos < end:
            line = stream.readline(min(MAX_LINE + 1, end - pos))
            if line.endswith(b"\n"):
                _keep(window, seen, line, pos)
                pos += len(line)
            elif len(line) <= MAX_LINE:
                break
            else:
                after = _skip(stream, pos + len(line), end)
                if after is None:
                    break
                window["skipped"] += 1
                pos = after
        window["next"] = pos
    return window


def human(record):
    """G3 test from the transcript: origin.kind or turnOrigin says a person typed the prompt."""
    origin = record.get("origin")
    return (isinstance(origin, dict) and origin.get("kind") == "human") or record.get("turnOrigin") == "human"


def _blocks(record):
    content = record["message"].get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def _texts(record):
    return [b["text"] for b in _blocks(record) if b.get("type") == "text" and isinstance(b.get("text"), str)]


def _prompt(record):
    return record["type"] == "user" and bool(record.get("promptId")) and bool(_texts(record))


def turns(records):
    """Records grouped by prompt: a user record with a new promptId starts a turn, the rest join the current one."""
    groups = []
    for record in records:
        pid = record.get("promptId") if record["type"] == "user" else None
        if not groups or (pid and pid != groups[-1]["prompt_id"]):
            groups.append({"prompt_id": pid, "records": []})
        groups[-1]["records"].append(record)
    return groups


def window_end(window, prompt_ids, fallback):
    """Cut a Stop window before the first later prompt that has no due Stop, so an open turn waits for its own."""
    prompts = [(n, r["promptId"]) for n, r in enumerate(window["records"]) if _prompt(r)]
    last = max((n for n, pid in prompts if pid in prompt_ids), default=None)
    if last is None:
        return min(fallback, window["next"])
    return next((window["starts"][n] for n, pid in prompts if n > last and pid not in prompt_ids), window["next"])


def correction_prompt(records, prompt_id):
    """The prompt record a correction job points at, or None while the transcript does not hold it yet."""
    return next((r for r in records if _prompt(r) and r["promptId"] == prompt_id), None)


def features(records, patterns=None):
    """Text-free features the rule gates read: tool calls, verified changes, decisions and owner prompts."""
    checks = [(name, re.compile(regex, re.I)) for name, regex in (patterns or VERIFY).items()]
    found = {"tools": 0, "files": [], "checks": [], "human": 0, "asked": False, "planned": False,
             "decisions": 0, "interrupted": False, "proposed": False, "verified": False}
    uses, tasks, created, changed = {}, {}, 0, False
    for record in records:
        result = record.get("toolUseResult")
        found["interrupted"] |= isinstance(result, dict) and result.get("interrupted") is True
        texts = _texts(record)
        if record["type"] == "user" and texts:
            found["interrupted"] |= any(t.startswith(INTERRUPTED) for t in texts)
            if human(record):
                found["human"] += 1
                found["decisions"] += sum(len(DECISION.findall(t)) for t in texts)
        elif record["type"] == "assistant":
            found["decisions"] += sum(len(DECISION.findall(t)) for t in texts)
        for block in _blocks(record):
            if record["type"] == "assistant" and block.get("type") == "tool_use":
                found["tools"] += 1
                uses[block.get("id")] = (block.get("name"), block.get("input") if isinstance(block.get("input"), dict) else {})
            if record["type"] != "user" or block.get("type") != "tool_result":
                continue
            name, args = uses.get(block.get("tool_use_id"), (None, {}))
            ok = block.get("is_error") is not True
            done = False
            if name in SHELLS and isinstance(args.get("command"), str):
                for label, regex in checks:
                    if regex.search(args["command"]):
                        status = {"pattern": label, "status": "passed" if ok else "failed"}
                        if status not in found["checks"]:
                            found["checks"].append(status)
                        done |= ok
            if not ok:
                continue
            if name in MUTATING:
                path = args.get("file_path") or args.get("notebook_path")
                if isinstance(path, str) and path not in found["files"]:
                    found["files"].append(path)
                changed, found["verified"] = True, False
            elif name == "TodoWrite":
                todos = args.get("todos")
                done = isinstance(todos, list) and bool(todos) and all(
                    isinstance(t, dict) and t.get("status") == "completed" for t in todos)
            elif name == "TaskCreate":
                created += 1
            elif name == "TaskUpdate" and isinstance(args.get("taskId"), str):
                tasks[args["taskId"]] = args.get("status")
                done = len(tasks) >= created and all(s == "completed" for s in tasks.values())
            found["asked"] |= name == "AskUserQuestion"
            found["planned"] |= name == "ExitPlanMode"
            found["proposed"] |= isinstance(name, str) and bool(PROPOSE.match(name))
            if done and changed:
                found["verified"] = True
    return found


def gate(kind, found=None, prompt=None):
    """Design 3.6 rule gates as (passed, code): G1 for Stop, G2 for handoff, G3 for a correction prompt."""
    if kind == "correction":
        if prompt is None:
            return False, "not-ready"
        return (True, "g3") if human(prompt) else (False, "not-human")
    if found["interrupted"]:
        return False, "interrupted"
    if found["tools"] < 2:
        return False, "few-tools"
    if found["proposed"]:
        return False, "proposed"
    if kind == "stop":
        return (True, "g1") if found["verified"] else (False, "no-outcome")
    value = found["asked"] or found["planned"] or found["decisions"] >= 2 or found["verified"]
    return (True, "g2") if found["human"] and value else (False, "no-handoff-value")
