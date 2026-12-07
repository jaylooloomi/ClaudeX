"""S2.4 across hosts: a prototype task in Claude Code and a cost estimate in another host, one shared pool.

prepare  builds a new synthetic pool (the M4 owner rules plus distractors) and one task folder per host.
         Each folder holds the brief, the task data and neuron-hands-cli.json (the Agents Neuron Hands CLI call); no deliverable is shipped.
verify   checks what the hosts delivered against the fixed M4 checklist, and that each task wrote back one
         pending lesson naming the few experiences it used, with why and evidence. Hosts cannot approve.

The deliverables come from the hosts doing the task (CASE-02, ACC-6). The earlier version copied a
ready-made Qt file (reading_room.py) and called that the deliverable; that file is kept only as history.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "m4"))
import check  # noqa: E402
from common import KIT, cli  # noqa: E402
import setup as kit_setup  # noqa: E402

TASKS = {"prototype": ("P", "P1", "prototype.html", "Claude Code"),
         "estimate": ("E", "E1", "estimate.json", "Codex 或 Antigravity")}


def write_back(deliverable):
    return "\n".join([
        "## 完成後寫回",
        "",
        f"交付 {deliverable} 後，用 Agents Neuron Hands CLI 的 `propose --file` 送出一條教訓（type 用 lesson，scope 用 global；"
        "指令是同一資料夾 neuron-hands-cli.json 的 command 加 args，再接 `propose --file <JSON 檔>`）：",
        "",
        "- `links`：列出這次實際取用的經驗 ID，只列真的用到的。",
        "- `why`：這條教訓為什麼值得記住。",
        f"- `evidence`：寫出 {deliverable} 的檢查結果，例如檔案大小、實際點擊或重算的結果。",
        "- `basis`：這次實際檢查過就用 `observed`，只是推測就用 `inference`（2026-12-07 起新條目必填）。",
        "",
        "送出後候選停在待審，由擁有者核准；不要嘗試核准。",
        ""])


def change_request(task):
    """In the M4 trial the owner sends the change mid-task; S2.4 has no owner script, so the brief carries it."""
    return "\n".join([
        "## 需求變更",
        "",
        f"先估一版，再套用這項變更並更新 estimate.json：「{task['change']}」",
        "",
        "`change` 欄寫出變更前的總時數（before_hours）、變更後的總時數（after_hours，等於 total_hours）"
        "與受影響的工作項（changed_items）。",
        ""])


def prepare(root):
    root = Path(root).absolute()
    if root.exists():
        raise ValueError("use a new folder")
    pool = root / "pool"
    root.mkdir(parents=True)
    kit_setup.seed(pool)
    tasks = {}
    for name, (pair_key, task_key, deliverable, host) in TASKS.items():
        pair = KIT["pairs"][pair_key]
        task = pair["tasks"][task_key]
        folder = root / name
        folder.mkdir()
        text = kit_setup.brief(pair, task) + "\n"
        if "change" in task:
            text += change_request(task) + "\n"
        text += write_back(deliverable)
        (folder / "brief.md").write_text(text, encoding="utf-8", newline="\n")
        (folder / kit_setup.CALL_FILE).write_text(json.dumps(kit_setup.server(pool), indent=2) + "\n",
                                                  encoding="utf-8", newline="\n")
        if pair["kind"] == "prototype":
            data = {"items": [dict(zip(task["fields"], values)) for values in task["data"]]}
            (folder / "data.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf-8", newline="\n")
        tasks[name] = str(folder)
    return {"pool": str(pool), "tasks": tasks, "hosts": {name: spec[3] for name, spec in TASKS.items()}}


def lessons(pool):
    """Every written-back lesson, read through public actions: the pending ones with preview, and, since decision E
    (2026-12-06) applies a candidate at once unless a review gate holds it, the applied ones with get."""
    rows = []
    for candidate in cli(pool, "pending", {})["candidates"]:
        view = cli(pool, "preview", {"event_id": candidate["event_id"]})
        rows.append({"event_id": candidate["event_id"], "status": view["status"], "entry": view["proposal"]})
    for applied in cli(pool, "review-plan", {})["auto_applied"]:
        if applied["event_id"].startswith("m4-"):
            continue  # the kit's own seeded rules, not a written-back lesson
        found = cli(pool, "get", {"id": applied["id"]})  # hosts write global lessons, so global reads them
        rows.append({"event_id": applied["event_id"], "status": "approved", "entry": found["entry"]})
    return rows


def verify(root):
    root = Path(root).absolute()
    pool = root / "pool"
    rules = {key: {rule["entry"]["id"] for rule in KIT["rules"] if rule["pair"] == key} for key in KIT["pairs"]}
    every = set().union(*rules.values())
    found = lessons(pool)
    report = {}
    for name, (pair_key, _, deliverable, host) in TASKS.items():
        folder = root / name
        result = check.prototype(folder) if pair_key == "P" else check.estimate(folder)
        failed = sorted(key for key, row in result["items"].items() if row["result"] == "fail")
        mine = [row for row in found if set(row["entry"].get("links", [])) & rules[pair_key]]
        row = {"host": host, "failed": failed, "owner_items": sorted(
            key for key, value in result["items"].items() if value["result"] == "owner"), "status": "missing"}
        if mine:
            lesson = mine[0]["entry"]
            used = sorted(set(lesson.get("links", [])) & every)
            row.update(status=mine[0]["status"], event_id=mine[0]["event_id"], used=used,
                       why=bool(lesson["why"].strip()), evidence=deliverable in lesson["evidence"])
        report[name] = row
    used = {name: set(row.get("used", [])) for name, row in report.items()}
    # Each task uses a few experiences of its own kind, none of the other task's.
    distinct = all(used[name] and used[name] <= rules[TASKS[name][0]] and len(used[name]) <= 4 for name in TASKS)
    auto_passed = distinct and all(row["status"] in {"pending", "approved"} and not row["failed"] and row.get("why")
                                   and row.get("evidence") for row in report.values())
    # The pool records no host, so which host wrote each lesson is always the owner's to confirm.
    pending = [f"{name} {key}" for name, row in report.items() for key in row["owner_items"] + ["host"]]
    # Never an unqualified pass: S2.4 passes only after the owner has done every owner item.
    return {"passed": None if auto_passed else False, "auto_passed": auto_passed, "owner_pending": pending,
            "tasks": report,
            "level": "交付物由宿主產生；本程式只核對清單中可自動判斷的項目。auto_passed 為真時 passed 仍為 null，"
                     "要等擁有者確認 owner_pending：各清單項，以及每條教訓確實由 host 欄的宿主寫回（本程式無法分辨宿主）。"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "verify"):
        sub.add_parser(command).add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps((prepare if args.command == "prepare" else verify)(args.folder),
                         ensure_ascii=False, indent=2))
    except ValueError as error:
        sys.exit(f"prototype: {error}")
