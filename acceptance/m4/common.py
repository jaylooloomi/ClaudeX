"""Shared pieces of the M4 owner kit: the fixed kit file and the public CLI."""
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PRODUCT = HERE.parents[1]
KIT = json.loads((HERE / "kit.json").read_text(encoding="utf-8"))
SHEET_COLUMNS = ["order", "pair", "task", "arm", "attention_seconds", "questions", "corrections", "retold_rules",
                 "manual_ops", "rework", "checklist_total", "checklist_passed", "failed_items", "tokens",
                 "layout_style", "notes"]
# One row per stopwatch segment of active attention; seconds add up to the sheet's attention_seconds.
TIMING_COLUMNS = ["order", "task", "arm", "segment", "activity", "start", "stop", "seconds", "note"]


def scopes():
    """Every scope the kit seeds; the hosts only ever see global."""
    entries = [rule["entry"] for rule in KIT["rules"]] + KIT["distractors"]
    return sorted({entry["scope"] for entry in entries})


def cli(repo, action, args, scope=("global",)):
    """One public CLI call. The CLI writes UTF-8 whatever the console code page is (ACC-1)."""
    flags = [arg for name in scope for arg in ("--scope", name)]
    cmd = [sys.executable, "-B", "-m", "neuron_hands", "--repo", str(repo), *flags, action, "--file", "-"]
    result = subprocess.run(cmd, input=json.dumps(args), capture_output=True, text=True, encoding="utf-8",
                            cwd=PRODUCT, timeout=60)
    if result.returncode:
        raise RuntimeError(f"{action}: {result.stderr.strip()} {result.stdout.strip()}")
    return json.loads(result.stdout)


def task_folder(root, row):
    return Path(root) / "tasks" / f"{row['order']}-{row['task']}"
