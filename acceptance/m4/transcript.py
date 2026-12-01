"""Count the owner's interventions in the M4 trial from the Claude Code transcripts (07 section 5).

extract: find each task folder's transcripts under ~/.claude/projects (read only), list every turn the owner
typed or answered, and suggest a label for each. The result goes to <trial>/owner/turns.json, where Claude
reviews the labels and the owner confirms them. tally: count the reviewed labels per task and compare them
with the owner's sheet.csv. Neither command changes a transcript or anything outside <trial>/owner.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import sys

from common import KIT, task_folder

LABELS = {
    "opening": "the fixed opening line; not an intervention",
    "change": "the scheduled change request sent word for word; not an intervention",
    "question": "the owner answers a question from the agent",
    "correction": "the owner corrects, redirects or interrupts the agent",
    "retold_rule": "the owner restates or corrects a rule the pool already holds (owner/rules.md)",
    "manual": "the owner runs something by hand (a ! command in the session)",
    "procedure": "a trial step such as /mcp or /cost; not an intervention",
    "other": "anything else, such as thanks or a closing word; not an intervention",
}
COUNTS = {"questions": "question", "corrections": "correction", "retold_rules": "retold_rule",
          "manual_ops": "manual"}
INTERRUPTED = "[Request interrupted by user"
ASKING = "AskUserQuestion"
# Records only the owner's keys produce; real transcripts write them without an origin field.
OWNER_ONLY = ("<command-name>", "<command-message>", "<bash-input>", INTERRUPTED)


def slug(folder):
    """Claude Code files a project's sessions under its path with every other character than A-Z, a-z, 0-9 as -."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(folder))


def inside(path, root):
    try:
        path, root = (os.path.normcase(os.path.realpath(p)) for p in (path, root))
        return path == root or os.path.commonpath([path, root]) == root
    except (TypeError, ValueError):
        return False


def records(path):
    rows = []
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict) and isinstance(record.get("message"), dict):
                rows.append(record)
    return rows


def transcripts(projects, folder):
    """The task folder's session files: its own project folder and its worktrees', holding a cwd inside it."""
    name = slug(Path(folder).absolute())
    found = []
    if not Path(projects).is_dir():
        return found
    for project in sorted(Path(projects).iterdir()):
        if not (project.name == name or project.name.startswith(name + "-")):
            continue
        for path in sorted(project.glob("*.jsonl")):
            rows = records(path)
            if any(isinstance(r.get("cwd"), str) and inside(r["cwd"], folder) for r in rows):
                found.append((min((str(r.get("timestamp", "")) for r in rows), default=""), str(path), rows))
    return [(path, rows) for _, path, rows in sorted(found)]


def blocks(record):
    content = record["message"].get("content")
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def text_of(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(b.get("text", "") for b in value if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


def typed(record, origins):
    """A person typed it: origin.kind or turnOrigin says human. Transcripts without either field fall back to
    every plain user record, which only older Claude Code versions write. Slash commands, ! commands and Esc
    interrupts are written without an origin even when typed prompts carry one, so their text decides."""
    if text_of(record["message"].get("content")).lstrip().startswith(OWNER_ONLY):
        return True
    origin = record.get("origin")
    if (isinstance(origin, dict) and origin.get("kind") == "human") or record.get("turnOrigin") == "human":
        return True
    return not origins and "origin" not in record and "turnOrigin" not in record


def rule_hits(text):
    lowered = text.casefold()
    return [rule["entry"]["id"] for rule in KIT["rules"]
            if any(marker.casefold() in lowered for marker in rule.get("markers", []))]


def suggest(kind, text, before, opened, change):
    if kind == "answer":
        return "question", []
    if kind == "command":
        return "procedure", []
    if kind == "bash":
        return "manual", []
    if kind == "interrupt":
        return "correction", []
    if not opened:
        return "opening", []
    if change and " ".join(change.split()) in " ".join(text.split()):
        return "change", []
    rules = rule_hits(text)
    if rules:
        return "retold_rule", rules
    if before.rstrip().endswith(("?", "？")):
        return "question", []
    return "correction", []


def turns(rows, change, opened=False):
    """Owner turns in file order. Meta, sidechain, compact-summary and background records never count."""
    origins = any("origin" in r or "turnOrigin" in r for r in rows)
    asked, before, found = set(), "", []
    for record in rows:
        if record.get("isSidechain") or record.get("isMeta") or record.get("isCompactSummary"):
            continue
        if record.get("type") == "assistant":
            for block in blocks(record):
                if block.get("type") == "tool_use" and block.get("name") == ASKING:
                    asked.add(block.get("id"))
                elif block.get("type") == "text" and isinstance(block.get("text"), str) and block["text"].strip():
                    before = block["text"]
            continue
        if record.get("type") != "user":
            continue
        items = []
        for block in blocks(record):
            if block.get("type") == "tool_result" and block.get("tool_use_id") in asked:
                items.append(("answer", text_of(block.get("content"))))
        if not items and typed(record, origins):
            text = text_of(record["message"].get("content")).strip()
            if not text:
                continue
            if text.startswith(("<command-name>", "<command-message>")):
                kind = "command"
            elif text.startswith("<bash-input>"):
                kind = "bash"
            elif text.startswith("<"):
                continue  # Command output and other wrapped records the client writes, not the owner.
            elif text.startswith(INTERRUPTED):
                kind = "interrupt"
            else:
                kind = "prompt"
            items.append((kind, text))
        for kind, text in items:
            label, rules = suggest(kind, text, before, opened, change)
            opened |= kind == "prompt"
            found.append({"time": record.get("timestamp"), "session": record.get("sessionId"), "kind": kind,
                          "text": text, "before": before[-300:], "rules": rules, "suggested": label,
                          "label": label})
            before = ""
    return found


def extract(root, projects):
    root = Path(root).absolute()
    out = root / "owner" / "turns.json"
    if out.exists():
        raise ValueError(f"{out} exists and may hold reviewed labels; move it away to extract again")
    tasks = {}
    for row in KIT["schedule"]:
        folder = task_folder(root, row)
        change = KIT["pairs"][row["pair"]]["tasks"][row["task"]].get("change")
        found = transcripts(projects, folder)
        listed = []
        for path, rows in found:
            # Only the task's first prompt is the opening line; a later session's first prompt is the owner's.
            listed += turns(rows, change, opened=any(t["kind"] == "prompt" for t in listed))
        # Numbering runs across the task's sessions so a reviewer can cite "P2 #5".
        for n, turn in enumerate(listed, 1):
            turn["n"] = n
        tasks[row["task"]] = {"order": row["order"], "arm": row["arm"], "folder": str(folder),
                              "transcripts": [path for path, _ in found], "turns": listed}
    data = {"labels": LABELS, "tasks": tasks}
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return {"written": str(out), "tasks": {name: {"transcripts": t["transcripts"], "turns": len(t["turns"])}
                                           for name, t in tasks.items()}}


def number(text):
    try:
        return float(text) if str(text).strip() else None
    except ValueError:
        return None


def tally(root):
    root = Path(root).absolute()
    data = json.loads((root / "owner" / "turns.json").read_text(encoding="utf-8"))
    unknown = sorted({t.get("label") for task in data["tasks"].values() for t in task["turns"]} - set(LABELS))
    if unknown:
        raise ValueError(f"unknown labels {unknown}; use one of {sorted(LABELS)}")
    sheet = {}
    path = root / "owner" / "sheet.csv"
    if path.is_file():
        try:
            with open(path, encoding="utf-8-sig", newline="") as handle:
                sheet = {row.get("task"): row for row in csv.DictReader(handle)}
        except UnicodeDecodeError:
            # Excel's plain "CSV (Comma delimited)" saves Big5 (cp950) on a Traditional Chinese Windows.
            raise ValueError(f"{path} is not UTF-8; in Excel use Save As -> CSV UTF-8 (Comma delimited)") from None
    report, agrees = {}, True
    for name, task in data["tasks"].items():
        counts = {column: sum(t["label"] == label for t in task["turns"]) for column, label in COUNTS.items()}
        differences = {}
        row = sheet.get(name, {})
        for column, count in counts.items():
            noted = number(row.get(column, ""))
            # The transcript decides the three intervention counts. Manual work outside the session (opening
            # files, copying, editing) never reaches it, so the sheet may hold more manual_ops, never fewer.
            if noted is None or (noted < count if column == "manual_ops" else noted != count):
                differences[column] = {"sheet": None if noted is None else int(noted) if noted.is_integer()
                                       else noted, "transcript": count}
        agrees &= not differences and bool(task["transcripts"])
        report[name] = {"arm": task["arm"], "sessions": len(task["transcripts"]), "counts": counts,
                        "relabelled": sum(t["label"] != t["suggested"] for t in task["turns"]),
                        "differences": differences}
    return {"agrees": agrees, "tasks": report}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("extract", help="list the owner's turns into <trial>/owner/turns.json")
    one.add_argument("trial", type=Path)
    one.add_argument("--projects", type=Path, default=Path.home() / ".claude" / "projects",
                     help="Claude Code's projects folder (default: ~/.claude/projects); only read")
    two = sub.add_parser("tally", help="count the reviewed labels and compare them with owner/sheet.csv")
    two.add_argument("trial", type=Path)
    args = parser.parse_args()
    try:
        result = extract(args.trial, args.projects) if args.command == "extract" else tally(args.trial)
    except (OSError, ValueError) as error:
        sys.exit(f"transcript: {error}")
    print(json.dumps(result, ensure_ascii=False, indent=2))
