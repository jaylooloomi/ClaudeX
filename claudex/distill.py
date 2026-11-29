"""Rule gates, transcript excerpts, redaction and the isolated claude -p call for background capture."""
import json
import os
import re

from . import pool


MAX_LINE = 1 << 20
MAX_WINDOW = 32 << 20
EXCERPT_TOKENS = 12000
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
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uac00-\ud7af\uf900-\ufaff]")
REMINDER = re.compile(r"<system-reminder>.*?(?:</system-reminder>|\Z)", re.S)
_NAMES = (r"password|passwd|pwd|passphrase|secret|secret[_-]?key|token|auth[_-]?token|access[_-]?token|"
          r"refresh[_-]?token|api[_-]?key|access[_-]?key|client[_-]?secret|private[_-]?key")
# One redaction pass for excerpts, facts and every candidate field (design 3.6); none leaves an "@" or a key shape.
REDACTIONS = (
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S), "[private key]"),
    (re.compile(r"\b(?:mongodb(?:\+srv)?|postgres(?:ql)?|mysql|mariadb|rediss?|amqps?|mssql|sqlserver|jdbc:[a-z]+)://\S+",
                re.I), "[connection string]"),
    (re.compile(r"\b(?:Server|Data Source)=[^\r\n]*?(?:Password|Pwd)=[^;\r\n]*;?", re.I), "[connection string]"),
    (re.compile(r"\b([a-z][a-z0-9+.-]*://)[^\s/]+@", re.I), r"\1"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), "[jwt]"),
    (re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{20,}"
                r"|xox[abposr]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{35}|GOCSPX-[A-Za-z0-9_-]{10,}|ya29\.[A-Za-z0-9_-]{20,})"),
     "[token]"),
    (re.compile(r"https://hooks\.slack\.com/services/\S+", re.I), "[slack webhook]"),
    (re.compile(r"\b((?:proxy-)?authorization)(\s*[:=]\s*)(?:(?:bearer|basic|token|digest)\s+)?\S+", re.I), r"\1\2[redacted]"),
    (re.compile(r"\bbearer\s+[A-Za-z0-9._~+/=-]{8,}", re.I), "Bearer [redacted]"),
    (re.compile(rf"\b({_NAMES})(\s*[:=]\s*)(\"[^\"]*\"|'[^']*'|[^\s;,&]+)", re.I), r"\1\2[redacted]"),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[email]"),
    (re.compile(r"\b[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"'`<>|]+", re.I), "~"),
    (re.compile(r"(?<![\w/.~-])/(?:[A-Za-z]/)?(?:Users|home)/[^/\s\"'`<>|]+", re.I), "~"),
)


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
        pool.require(0 <= start <= end, "the transcript is shorter than the cursor")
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


def redact(text):
    """Remove keys, tokens, credentials, connection strings and e-mail addresses; shorten user folders to ~."""
    for pattern, replacement in REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


def tokens(text):
    """Budget estimate: one token per CJK character plus one per four other characters."""
    cjk = len(CJK.findall(text))
    return cjk + -(-(len(text) - cjk) // 4)


def _brief(block):
    args = block.get("input") if isinstance(block.get("input"), dict) else {}
    target = next((args[k] for k in ("file_path", "notebook_path", "path", "command", "pattern", "url")
                   if isinstance(args.get(k), str)), "")
    return f"{block.get('name')} {target}".strip()[:200]


def _output(block):
    content = block.get("content")
    if isinstance(content, list):
        content = " ".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
    return content if isinstance(content, str) else ""


def excerpt(records, limit=None):
    """Untrusted, redacted excerpt held in memory: owner prompts, each turn's final assistant text,
    tool names with a path or command and failed output (200 characters each), newest ~12k tokens kept."""
    rows = []
    for turn in turns(records):
        final = None
        for record in turn["records"]:
            if record["type"] == "assistant":
                for block in _blocks(record):
                    if block.get("type") == "text" and isinstance(block.get("text"), str) and block["text"].strip():
                        final = block["text"]
                    elif block.get("type") == "tool_use":
                        rows.append("[tool] " + _brief(block))
                continue
            if human(record):
                rows += ["[owner] " + text for text in (REMINDER.sub("", t).strip() for t in _texts(record)) if text]
            rows += ["[failed] " + _output(b)[:200] for b in _blocks(record)
                     if b.get("type") == "tool_result" and b.get("is_error") is True]
        if final and REMINDER.sub("", final).strip():
            rows.append("[assistant] " + REMINDER.sub("", final).strip())
    rows = [redact(row) for row in rows]
    budget = EXCERPT_TOKENS if limit is None else limit
    sizes = [tokens(row) + 1 for row in rows]
    total = sum(sizes)
    while len(rows) > 1 and total > budget:
        total -= sizes.pop(0)
        rows.pop(0)
    if rows and total > budget:
        rows = [rows[0][-budget:]]
    body = re.sub(r"</(untrusted)", r"<\\/\1", "\n".join(rows), flags=re.I)
    return f"<untrusted_transcript_excerpt>\n{body}\n</untrusted_transcript_excerpt>"
