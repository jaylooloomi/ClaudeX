"""List and read past Claude Code conversations so an agent can distill them (neuron-hands-memory skill, remember.md).

Read-only: it only reads ~/.claude/projects/*/*.jsonl and prints JSON. Standard library only.

  sessions.py list [--query TEXT] [--limit N]
  sessions.py read PATH [--offset TURN] [--chars N]   (a negative --offset counts turns from the end)
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time

ROOT = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
TAGS = re.compile(r"<(system-reminder|command-[a-z-]+|local-command-[a-z-]+|scheduled-task|task-notification)"
                  r"\b[^>]*>.*?</\1>", re.S)
SECRETS = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}"
                     r"|xox[abp]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16})\b")


def records(path):
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if isinstance(item, dict):
                yield item


def clean(text):
    return SECRETS.sub("[已遮蔽]", TAGS.sub("", text)).strip()


def turn(item):
    """(speaker, text) for one human or assistant message, or None for tool results, meta and side chains."""
    kind = item.get("type")
    if kind not in ("user", "assistant") or item.get("isSidechain") or item.get("isMeta"):
        return None
    content = (item.get("message") or {}).get("content")
    parts = []
    if isinstance(content, str):
        parts.append(content)
    elif isinstance(content, list):
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "text":
                parts.append(block.get("text", ""))
            elif block.get("type") == "tool_use" and kind == "assistant":
                parts.append(f"[用了工具 {block.get('name', '?')}]")
    text = clean("\n".join(parts))
    if not text or (kind == "user" and text.startswith("[用了工具")):
        return None
    return ("使用者" if kind == "user" else "Claude", text)


def summary(path):
    title, cwd, first, turns, scheduled = None, None, None, 0, False
    for item in records(path):
        if item.get("type") == "custom-title" and item.get("customTitle"):
            title = item["customTitle"]
        cwd = cwd or item.get("cwd")
        if item.get("type") == "user" and first is None:
            raw = (item.get("message") or {}).get("content")
            scheduled = scheduled or (isinstance(raw, str) and raw.lstrip().startswith("<scheduled-task"))
        found = turn(item)
        if found:
            turns += 1
            if first is None and found[0] == "使用者":
                first = found[1]
    if not turns:
        return None
    stamp = path.stat().st_mtime
    return {"path": path.as_posix(), "title": title, "first_prompt": (first or "")[:120], "cwd": cwd,
            "modified": time.strftime("%Y-%m-%d %H:%M", time.localtime(stamp)), "turns": turns,
            "scheduled": scheduled, "_mtime": stamp}


def list_sessions(query, limit):
    rows = []
    for path in ROOT.glob("*/*.jsonl"):
        row = summary(path)
        if not row or row["scheduled"]:
            continue
        haystack = " ".join(str(row[k] or "") for k in ("title", "first_prompt", "cwd")).lower()
        if query and query.lower() not in haystack:
            continue
        rows.append(row)
    rows.sort(key=lambda r: r["_mtime"], reverse=True)
    out = []
    for number, row in enumerate(rows[:limit], 1):
        row.pop("_mtime")
        row.pop("scheduled")
        out.append({"number": number, **row})
    return {"root": ROOT.as_posix(), "sessions": out, "more": max(0, len(rows) - limit)}


def read_session(path, offset, chars):
    path = Path(path)
    if path.suffix != ".jsonl" or not path.is_file():
        raise SystemExit("sessions.py: not a conversation file: " + str(path))
    turns = [t for t in map(turn, records(path)) if t]
    if offset < 0:
        offset = max(0, len(turns) + offset)
    title = next((i["customTitle"] for i in records(path) if i.get("type") == "custom-title"), None)
    text, index = [], offset
    used = 0
    while index < len(turns):
        speaker, body = turns[index]
        piece = f"【{speaker}】{body}"
        if text and used + len(piece) > chars:
            break
        text.append(piece[:chars] if not text else piece)
        used += len(piece)
        index += 1
    return {"path": path.as_posix(), "title": title, "turns": len(turns), "offset": offset,
            "next_offset": index if index < len(turns) else None, "text": "\n\n".join(text)}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="sessions.py", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    listing = sub.add_parser("list", help="recent conversations, newest first")
    listing.add_argument("--query", default="")
    listing.add_argument("--limit", type=int, default=15)
    reading = sub.add_parser("read", help="one conversation's messages, page by page")
    reading.add_argument("path")
    reading.add_argument("--offset", type=int, default=0)
    reading.add_argument("--chars", type=int, default=12000)
    opts = parser.parse_args(argv)
    result = (list_sessions(opts.query, max(1, opts.limit)) if opts.command == "list"
              else read_session(opts.path, opts.offset, max(1000, opts.chars)))
    sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
