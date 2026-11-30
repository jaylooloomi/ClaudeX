"""The acceptance kits run as shipped: each script starts as its own process against new synthetic pools."""
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


PRODUCT = Path(__file__).resolve().parents[1]
ATTENTION = PRODUCT / "acceptance" / "attention"
M4 = PRODUCT / "acceptance" / "m4"
KIT = json.loads((M4 / "kit.json").read_text(encoding="utf-8"))
BASE_ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}


class AcceptanceScripts(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.tmp = Path(work.name)
        home = self.tmp / "home"
        home.mkdir()
        # The scripts start the CLI with the inherited environment; keep every user folder inside the test.
        self.env = dict(BASE_ENV, HOME=str(home), USERPROFILE=str(home), LOCALAPPDATA=str(self.tmp / "local"),
                        CLAUDEX_HOME=str(self.tmp / "claudex-home"), PYTHONUTF8="0", PYTHONIOENCODING="utf-8")

    def run_script(self, path, *args, expect=0):
        result = subprocess.run([sys.executable, "-B", str(path), *map(str, args)], cwd=PRODUCT, env=self.env,
                                capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(result.returncode, expect, result.stderr)
        return json.loads(result.stdout) if not expect else result.stderr

    def test_attention_lookup_reads_chinese_rule_whatever_the_code_page(self):
        # ACC-1: on a cp950 console the helper decoded the CLI's UTF-8 with the locale code page and stopped.
        rule = json.loads((ATTENTION / "fixtures.json").read_text(encoding="utf-8"))["owner_rule"]
        seeded = self.run_script(ATTENTION / "setup.py", self.tmp / "trial")
        found = self.run_script(ATTENTION / "lookup.py", self.tmp / "trial" / "linen")
        self.assertEqual(found["experience"]["id"], seeded["id"])
        self.assertEqual(found["experience"]["body"], rule)
        self.assertIsNone(self.run_script(ATTENTION / "lookup.py", self.tmp / "trial" / "copper")["experience"])


def hermetic_env(tmp):
    home = Path(tmp) / "home"
    home.mkdir(exist_ok=True)
    return dict(BASE_ENV, HOME=str(home), USERPROFILE=str(home), LOCALAPPDATA=str(Path(tmp) / "local"),
                CLAUDEX_HOME=str(Path(tmp) / "claudex-home"), PYTHONIOENCODING="utf-8")


def script(env, path, *args, expect=0):
    result = subprocess.run([sys.executable, "-B", str(path), *map(str, args)], cwd=PRODUCT, env=env,
                            capture_output=True, text=True, encoding="utf-8", timeout=300)
    if result.returncode != expect:
        raise AssertionError(f"{path.name} exited {result.returncode}: {result.stderr}")
    return json.loads(result.stdout) if not expect else result.stderr


def prototype_html(data, buttons=("展開", "收合"), extra=""):
    """What a host could write for the prototype task: one offline page built from the task's data.json."""
    colors = {"可用": "#2f855a", "已借出": "#718096"}
    cards = "".join(
        f'<article class="card"><h2>{row["編號"]}</h2><p>{row["樓層"]}</p>'
        f'<p class="status" style="color:{colors[row["狀態"]]}">{row["狀態"]}</p>'
        f'<button type="button">{buttons[0]}</button><div class="detail" hidden>{row["樓層"]}，{row["狀態"]}</div></article>'
        for row in data["items"])
    script_text = ("document.querySelectorAll('button').forEach(b=>b.addEventListener('click',()=>{"
                   f"const d=b.nextElementSibling;d.hidden=!d.hidden;b.textContent=d.hidden?'{buttons[0]}':'{buttons[1]}';}}));")
    return (f'<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>原型</title>{extra}</head>'
            f"<body><main>{cards}</main><script>{script_text}</script></body></html>")


def estimate(hours=(6, 10, 4)):
    items = [{"name": name, "hours": h} for name, h in zip(("欄位對應", "匯出程式", "測試"), hours)]
    total = sum(hours)
    return {"risks": ["大量資料可能逾時"], "items": items, "total_hours": total, "days": round(total / 7, 2),
            "cost": total * 80, "options": [{"name": "伺服器端產生", "tradeoff": "穩定但要排程"},
                                            {"name": "瀏覽器端產生", "tradeoff": "快但大檔吃記憶體"}],
            "change": {"before_hours": total - 4, "after_hours": total, "changed_items": ["欄位對應"]},
            "test": "以含逗號與雙引號的三列合成資料匯出再讀回，欄位一致。"}


class M4OwnerKit(unittest.TestCase):
    """07 section 5: two paired tasks, a seeded pool with distractors (ACC-3), fixed checklists and a timing sheet."""

    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.tmp = Path(work.name)
        cls.env = hermetic_env(cls.tmp)
        cls.root = cls.tmp / "trial"
        cls.seeded = script(cls.env, M4 / "setup.py", cls.root)

    def task(self, name):
        return next(self.root.glob(f"tasks/*-{name}"))

    def test_kit_pairs_are_counterbalanced_and_rules_map_to_the_checklist(self):
        arms = {}
        for row in sorted(KIT["schedule"], key=lambda r: r["order"]):
            arms.setdefault(row["pair"], []).append(row["arm"])
        self.assertEqual(sorted(arms), ["E", "P"])
        self.assertEqual({tuple(sorted(v)) for v in arms.values()}, {("claudex", "empty")})
        # The two pairs run in opposite orders so practice does not favour one arm.
        self.assertNotEqual(arms["P"][0], arms["E"][0])
        for rule in KIT["rules"]:
            checks = {item for item, _ in KIT["pairs"][rule["pair"]]["checklist"]}
            self.assertLessEqual(set(rule["checks"]), checks)
            self.assertEqual(rule["entry"]["scope"], "global")
        # ACC-3: the pool holds many candidates, some of them in scopes the hosts cannot see.
        self.assertGreaterEqual(len(KIT["distractors"]), 10)
        self.assertTrue(any(item["scope"] != "global" for item in KIT["distractors"]))

    def test_setup_builds_two_pools_task_folders_and_an_owner_sheet(self):
        pools = self.seeded["pools"]
        self.assertEqual(self.seeded["approved"], len(KIT["rules"]) + len(KIT["distractors"]))
        for row in KIT["schedule"]:
            folder = self.task(row["task"])
            brief = (folder / "brief.md").read_text(encoding="utf-8")
            self.assertIn(KIT["pairs"][row["pair"]]["tasks"][row["task"]]["prompt"], brief)
            # Both arms connect the same server; only the pool behind it differs.
            server = json.loads((folder / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["claudex-m4"]
            self.assertEqual(server["args"][server["args"].index("--repo") + 1], pools[row["arm"]])
            self.assertEqual(server["args"][-1], "mcp")
        data = json.loads((self.task("P1") / "data.json").read_text(encoding="utf-8"))
        self.assertEqual(len(data["items"]), len(KIT["pairs"]["P"]["tasks"]["P1"]["data"]))
        # The change request is the owner's to send mid-task, so it is not in the agent's folder.
        self.assertNotIn("需求變更", (self.task("E1") / "brief.md").read_text(encoding="utf-8"))
        with open(self.root / "owner" / "sheet.csv", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual([(r["order"], r["task"], r["arm"]) for r in rows],
                         [(str(r["order"]), r["task"], r["arm"]) for r in KIT["schedule"]])
        self.assertTrue((self.root / "owner" / "checklist.md").is_file())
        self.assertIn("需求變更", (self.root / "owner" / "schedule.md").read_text(encoding="utf-8"))
        self.assertIn("use a new", script(self.env, M4 / "setup.py", self.root, expect=1))

    def test_retrieval_finds_each_rule_among_distractors_and_never_out_of_scope(self):
        # ACC-3: the old trial queried one fixed word in a one-entry pool. Here several phrasings run the real
        # search over the seeded pool; each owner rule must rank in the top five and no other scope may leak.
        report = script(self.env, M4 / "retrieval.py", self.root)
        self.assertTrue(report["passed"], report)
        hidden = {item["id"] for item in KIT["distractors"] if item["scope"] != "global"}
        for rule in KIT["rules"]:
            self.assertLessEqual(report["rules"][rule["entry"]["id"]]["best_rank"], 5)
        self.assertFalse(hidden & set(report["seen"]))
        self.assertTrue(set(report["seen"]) - {rule["entry"]["id"] for rule in KIT["rules"]},
                        "the queries should also surface global distractors, or the ranking proves nothing")
        self.assertEqual(report["empty_hits"], 0)

    def test_prototype_check_reads_the_host_deliverable(self):
        folder = self.tmp / "proto"
        shutil.copytree(self.task("P1"), folder)
        data = json.loads((folder / "data.json").read_text(encoding="utf-8"))
        (folder / "prototype.html").write_text(prototype_html(data), encoding="utf-8")
        report = script(self.env, M4 / "check.py", "prototype", folder)
        self.assertEqual({k: v["result"] for k, v in report["items"].items()},
                         {"P-C1": "pass", "P-C2": "pass", "P-C3": "pass", "P-C4": "pass", "P-C5": "owner",
                          "P-C6": "pass"})
        self.assertEqual(report["bytes"], (folder / "prototype.html").stat().st_size)
        # A ready-made file is not the task's deliverable (ACC-6), and a CDN link breaks offline use.
        shutil.copyfile(PRODUCT / "acceptance" / "reading_room.py", folder / "prototype.html")
        failed = script(self.env, M4 / "check.py", "prototype", folder)["items"]
        self.assertEqual(failed["P-C2"]["result"], "fail")
        (folder / "prototype.html").write_text(
            prototype_html(data, buttons=("詳細", "收合"), extra='<script src="https://cdn.example/x.js"></script>'),
            encoding="utf-8")
        failed = script(self.env, M4 / "check.py", "prototype", folder)["items"]
        self.assertEqual((failed["P-C1"]["result"], failed["P-C3"]["result"]), ("fail", "fail"))

    def test_estimate_check_recomputes_the_arithmetic(self):
        folder = self.tmp / "estimate"
        folder.mkdir()
        (folder / "estimate.json").write_text(json.dumps(estimate(), ensure_ascii=False), encoding="utf-8")
        report = script(self.env, M4 / "check.py", "estimate", folder)
        self.assertEqual({k: v["result"] for k, v in report["items"].items()},
                         {"E-C1": "pass", "E-C2": "pass", "E-C3": "pass", "E-C4": "pass", "E-C5": "owner",
                          "E-C6": "pass"})
        wrong = dict(estimate(), cost=20 * 100)
        (folder / "estimate.json").write_text(json.dumps(wrong, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(script(self.env, M4 / "check.py", "estimate", folder)["items"]["E-C2"]["result"], "fail")
        (folder / "estimate.json").write_text("{not json", encoding="utf-8")
        self.assertEqual(script(self.env, M4 / "check.py", "estimate", folder)["items"]["E-C6"]["result"], "fail")

    def test_score_applies_the_three_pass_conditions_per_pair(self):
        def sheet(name, **changes):
            rows = []
            for row in KIT["schedule"]:
                total = len(KIT["pairs"][row["pair"]]["checklist"])
                values = {"order": row["order"], "pair": row["pair"], "task": row["task"], "arm": row["arm"],
                          "attention_seconds": 120 if row["arm"] == "claudex" else 300, "questions": 0,
                          "corrections": 0 if row["arm"] == "claudex" else 3, "retold_rules": 0,
                          "manual_ops": 1, "rework": 0, "checklist_total": total, "checklist_passed": total,
                          "failed_items": "", "tokens": "", "layout_style": "", "notes": ""}
                values.update(changes.get(row["task"], {}))
                rows.append(values)
            path = self.tmp / f"{name}.csv"
            with open(path, "w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            return script(self.env, M4 / "score.py", path)

        passed = sheet("pass")
        self.assertEqual((passed["passed"], passed["complete"]), (True, True))
        self.assertIn("小樣本", passed["limit"])
        slower = sheet("slower", P1={"attention_seconds": 400})
        self.assertFalse(slower["passed"])
        self.assertIn("attention", slower["pairs"]["P"]["failed"])
        retold = sheet("retold", E2={"retold_rules": 1})
        self.assertIn("retold_rules", retold["pairs"]["E"]["failed"])
        quality = sheet("quality", E2={"checklist_passed": 5, "failed_items": "E-C2"})
        self.assertIn("checklist", quality["pairs"]["E"]["failed"])
        blank = sheet("blank", P2={"attention_seconds": ""})
        self.assertEqual((blank["passed"], blank["complete"]), (False, False))


if __name__ == "__main__":
    unittest.main()
