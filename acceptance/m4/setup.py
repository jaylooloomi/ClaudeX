"""Prepare the M4 owner trial (07 section 5) in a new folder: two pools, four task folders and the owner's sheets.

Nothing outside the new folder is read or written. Every entry is synthetic and comes from kit.json.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import sys

from common import KIT, PRODUCT, SHEET_COLUMNS, TIMING_COLUMNS, cli, scopes, task_folder

sys.path.insert(0, str(PRODUCT))
from neuron_hands.runtime import default_root  # noqa: E402
from neuron_hands.session import within  # noqa: E402


def watched(root):
    """Why the daily install makes root off limits, or None.

    Inside an allowlisted project the installed hooks would queue the trial's sessions for the live pool, and
    the live pool itself must never hold synthetic trial entries. hooks.json is only read, never changed.
    """
    try:
        config = json.loads((default_root() / "claude-code" / "hooks.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(config, dict):
        return None
    for entry in config.get("allowlist") or []:
        if isinstance(entry, dict) and within(root, entry.get("root")):
            return f"{root} is inside the allowlisted project {entry['root']}; choose a folder outside it"
    if within(root, config.get("repo")):
        return f"{root} is inside the live pool {config['repo']}; choose a folder outside it"
    return None


def seed(repo):
    """Seed every owner rule and distractor through the same propose path a host uses.

    Decision E (2026-12-06): a candidate applies at once unless a review gate holds it; a held one is approved
    here through preview and approve, as the owner would."""
    every = scopes()
    cli(repo, "init", {}, every)
    entries = [rule["entry"] for rule in KIT["rules"]] + KIT["distractors"]
    for entry in entries:
        # kit.json stays frozen (README); decision B provenance for the seeded rules is filled in here.
        # basis (2026-12-07): the kit's rules stand for the owner's stated rules.
        entry = {"background": "M4 驗收套件的合成擁有者規則", "purpose": "讓 M4 驗收任務照這條規則交付",
                 "basis": "owner-decision", **entry}
        event = {"event_id": "m4-" + entry["id"]}
        submitted = cli(repo, "propose", {**event, "entry": entry}, every)
        if submitted.get("status") == "approved":
            continue
        if submitted.get("status") != "pending" or not submitted.get("gates"):
            raise RuntimeError(f"{entry['id']} neither applied nor waits behind a review gate: {submitted}")
        digest = cli(repo, "preview", event, every)["digest"]
        cli(repo, "approve", {**event, "digest": digest}, every)
    return len(entries)


CALL_FILE = "neuron-hands-cli.json"


def server(pool):
    """The Agents Neuron Hands CLI call both arms use (decision F, 2026-12-08: no MCP server); the agent runs command, args, then
    the action (search, get, propose --file). -P keeps the task folder off the import path (SEC-1)."""
    return {"neuron-hands-m4": {
        "command": sys.executable,
        "args": ["-P", "-B", "-m", "neuron_hands", "--repo", str(pool), "--scope", "global"],
        "env": {"PYTHONPATH": str(PRODUCT), "PYTHONUTF8": "1"}}}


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
    rules = ["# 記憶庫已有的規則", "", "Agents Neuron Hands 臂的記憶庫已核准下列規則。實測中擁有者每重講或糾正其中一條，",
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
    with open(folder / "timing.csv", "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=TIMING_COLUMNS, restval="")
        writer.writeheader()
        writer.writerows({"order": row["order"], "task": row["task"], "arm": row["arm"], "segment": 1}
                         for row in KIT["schedule"])


def setup(root):
    root = Path(root).absolute()
    if "CLAUDECODE" in os.environ:
        # The CLI refuses init inside Claude Code; checking first leaves no half-made folder behind.
        raise ValueError("run setup.py from your own PowerShell, not inside Claude Code (CLAUDECODE is set)")
    reason = watched(root)
    if reason:
        raise ValueError(reason)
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
        (folder / CALL_FILE).write_text(json.dumps(server(pools[row["arm"]]), indent=2) + "\n",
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
