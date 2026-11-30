"""Prepare the M4 owner trial (07 section 5) in a new folder: two pools, four task folders and the owner's sheets.

Nothing outside the new folder is read or written. Every entry is synthetic and comes from kit.json.
"""
import argparse
import csv
import json
from pathlib import Path
import sys

from common import KIT, PRODUCT, SHEET_COLUMNS, cli, scopes, task_folder


def seed(repo):
    """Approve every owner rule and distractor through the same propose, preview and approve path a host uses."""
    every = scopes()
    cli(repo, "init", {}, every)
    entries = [rule["entry"] for rule in KIT["rules"]] + KIT["distractors"]
    for entry in entries:
        event = {"event_id": "m4-" + entry["id"]}
        submitted = cli(repo, "propose", {**event, "entry": entry}, every)
        if submitted.get("status") != "pending":
            raise RuntimeError(f"{entry['id']} was not held for review: {submitted}")
        digest = cli(repo, "preview", event, every)["digest"]
        cli(repo, "approve", {**event, "digest": digest}, every)
    return len(entries)


def server(pool):
    """The project MCP server both arms use. -P keeps the task folder off the import path (SEC-1)."""
    return {"mcpServers": {"claudex-m4": {
        "command": sys.executable,
        "args": ["-P", "-B", "-m", "claudex", "--repo", str(pool), "--scope", "global", "mcp"],
        "env": {"PYTHONPATH": str(PRODUCT), "PYTHONUTF8": "1"}}}}


def brief(pair, task):
    lines = [f"# {task['title']}", "", task["prompt"], ""]
    if pair["kind"] == "prototype":
        lines += ["資料在同一資料夾的 data.json。", ""]
    else:
        lines += ["交付格式：" + pair["format"], ""]
    return "\n".join(lines)


def owner_files(folder):
    folder.mkdir()
    rows = []
    for row in KIT["schedule"]:
        total = len(KIT["pairs"][row["pair"]]["checklist"])
        rows.append({**{name: "" for name in SHEET_COLUMNS}, **row, "checklist_total": total})
    # Excel on a Traditional Chinese Windows opens UTF-8 with a BOM correctly.
    with open(folder / "sheet.csv", "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SHEET_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    checklist = ["# 固定驗收清單", "", "兩臂使用同一份清單。實測開始後不得修改。", ""]
    for key in ("P", "E"):
        pair = KIT["pairs"][key]
        checklist += [f"## {pair['title']}", ""] + [f"- [ ] {item}：{text}" for item, text in pair["checklist"]] + [""]
    checklist += ["原型的版面與風格另由擁有者在 layout_style 欄記錄主觀判斷（CASE-07），不計入清單分數。", ""]
    (folder / "checklist.md").write_text("\n".join(checklist), encoding="utf-8", newline="\n")
    rules = ["# 記憶庫已有的規則", "", "ClaudeX 臂的記憶庫已核准下列規則。實測中擁有者每重講或糾正其中一條，",
             "retold_rules 加 1；空記憶庫臂照常記錄，作為對照。", "", "| ID | 規則 | 對應清單 |", "|---|---|---|"]
    rules += [f"| {r['entry']['id']} | {r['entry']['body']} | {'、'.join(r['checks'])} |" for r in KIT["rules"]]
    (folder / "rules.md").write_text("\n".join(rules) + "\n", encoding="utf-8", newline="\n")
    schedule = ["# 執行順序", "","| 順序 | 任務 | 臂 | 資料夾 |", "|---|---|---|---|"]
    for row in KIT["schedule"]:
        schedule.append(f"| {row['order']} | {row['task']} | {row['arm']} | tasks/{row['order']}-{row['task']} |")
    schedule += ["", "## 估算任務中途要送出的需求變更", ""]
    for name, task in KIT["pairs"]["E"]["tasks"].items():
        schedule.append(f"- {name}：Agent 第一次交付 estimate.json 後，原文送出「{task['change']}」")
    (folder / "schedule.md").write_text("\n".join(schedule) + "\n", encoding="utf-8", newline="\n")


def setup(root):
    root = Path(root).absolute()
    if root.exists():
        raise ValueError("use a new folder for the trial")
    root.mkdir(parents=True)
    pools = {"claudex": root / "pools" / "claudex", "empty": root / "pools" / "empty"}
    pools["claudex"].parent.mkdir()
    approved = seed(pools["claudex"])
    cli(pools["empty"], "init", {})
    for row in KIT["schedule"]:
        pair = KIT["pairs"][row["pair"]]
        task = pair["tasks"][row["task"]]
        folder = task_folder(root, row)
        folder.mkdir(parents=True)
        (folder / "brief.md").write_text(brief(pair, task), encoding="utf-8", newline="\n")
        (folder / ".mcp.json").write_text(json.dumps(server(pools[row["arm"]]), indent=2) + "\n",
                                          encoding="utf-8", newline="\n")
        if pair["kind"] == "prototype":
            data = {"items": [dict(zip(task["fields"], values)) for values in task["data"]]}
            (folder / "data.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8", newline="\n")
    owner_files(root / "owner")
    return {"root": str(root), "pools": {arm: str(path) for arm, path in pools.items()}, "approved": approved,
            "tasks": [str(task_folder(root, row)) for row in KIT["schedule"]]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_folder", type=Path)
    try:
        print(json.dumps(setup(parser.parse_args().new_folder), ensure_ascii=False, indent=2))
    except ValueError as error:
        sys.exit(f"setup: {error}")
