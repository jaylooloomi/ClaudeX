"""Score the owner's filled sheet with the pass rule of 07 section 5.

Each pair passes only if the ClaudeX arm passes the whole checklist, took less active attention than the
empty arm, and needed zero repeated corrections of rules the pool already held. Both pairs must pass.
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


def score(path):
    rows = read(path)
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
            "pairs": pairs, "limit": LIMIT}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sheet", type=Path)
    print(json.dumps(score(parser.parse_args().sheet), ensure_ascii=False, indent=2))
