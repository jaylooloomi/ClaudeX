"""Score the owner's filled sheet with the pass rule of 07 section 5.

Each pair passes only if the ClaudeX arm passes the whole checklist, took less active attention than the
empty arm, and needed zero repeated corrections of rules the pool already held. Both pairs must pass.
When owner/timing.csv beside the sheet logs a task's stopwatch segments, they must add up to its total.
"""
import argparse
import csv
import json
from pathlib import Path

from common import KIT

NUMBERS = ("attention_seconds", "questions", "corrections", "retold_rules", "manual_ops", "rework",
           "checklist_total", "checklist_passed")
LIMIT = "小樣本：擁有者一人、2 組配對、各 1 次；不推論至其他人或其他模型。"


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def value(row, name):
    text = (row.get(name) or "").strip()
    try:
        return float(text) if text else None
    except ValueError:
        return None


def timing(path, rows):
    """Each task logged in timing.csv beside the sheet, with its segments' sum and the sheet's total.

    The log is optional: a task without any filled seconds is left out, a single stopwatch total is enough.
    """
    log = Path(path).with_name("timing.csv")
    if not log.is_file():
        return {}
    logged = {}
    for row in read(log):
        seconds = value(row, "seconds")
        if seconds is not None:
            logged[row.get("task")] = logged.get(row.get("task"), 0.0) + seconds
    sheet = {row.get("task"): value(row, "attention_seconds") for row in rows}
    # A stopwatch reads tenths at best; rounding keeps 10.1 + 20.2 (30.299999999999997) equal to 30.3.
    logged = {task: round(total, 1) for task, total in logged.items()}
    return {task: {"logged": total, "sheet": sheet.get(task),
                   "matches": sheet.get(task) is not None and total == round(sheet[task], 1)}
            for task, total in logged.items()}


def score(path):
    rows = read(path)
    logs = timing(path, rows)
    pairs = {}
    complete = True
    for key in KIT["pairs"]:
        arms = {row["arm"]: row for row in rows if row.get("pair") == key}
        if set(arms) != {"claudex", "empty"}:
            pairs[key] = {"passed": False, "failed": ["sheet"], "missing": ["arm rows"]}
            complete = False
            continue
        numbers = {arm: {name: value(row, name) for name in NUMBERS} for arm, row in arms.items()}
        missing = sorted(f"{arms[arm]['task']}.{name}" for arm in numbers for name, v in numbers[arm].items()
                         if v is None)
        if missing:
            pairs[key] = {"passed": False, "failed": ["incomplete"], "missing": missing}
            complete = False
            continue
        with_, empty = numbers["claudex"], numbers["empty"]
        failed = []
        if with_["checklist_passed"] < with_["checklist_total"]:
            failed.append("checklist")
        if not with_["attention_seconds"] < empty["attention_seconds"]:
            failed.append("attention")
        if with_["retold_rules"]:
            failed.append("retold_rules")
        if any(not logs[arms[arm]["task"]]["matches"] for arm in arms if arms[arm]["task"] in logs):
            failed.append("timing")
        pairs[key] = {
            "passed": not failed, "failed": failed,
            "tasks": {arm: arms[arm]["task"] for arm in arms},
            "attention_seconds": {arm: numbers[arm]["attention_seconds"] for arm in numbers},
            "interventions": {arm: numbers[arm]["questions"] + numbers[arm]["corrections"]
                              + numbers[arm]["retold_rules"] for arm in numbers},
            "manual_ops": {arm: numbers[arm]["manual_ops"] for arm in numbers},
            "rework": {arm: numbers[arm]["rework"] for arm in numbers},
            "checklist": {arm: f"{numbers[arm]['checklist_passed']:g}/{numbers[arm]['checklist_total']:g}"
                          for arm in numbers},
            "failed_items": {arm: arms[arm].get("failed_items", "") for arm in arms},
            "layout_style": {arm: arms[arm].get("layout_style", "") for arm in arms},
        }
    return {"passed": complete and all(p["passed"] for p in pairs.values()), "complete": complete,
            "pairs": pairs, "timing": logs, "limit": LIMIT}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet", type=Path)
    print(json.dumps(score(parser.parse_args().sheet), ensure_ascii=False, indent=2))
