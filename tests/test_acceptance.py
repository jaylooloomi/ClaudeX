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
                        NEURON_HANDS_HOME=str(self.tmp / "neuron-hands-home"), PYTHONUTF8="0", PYTHONIOENCODING="utf-8")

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
                NEURON_HANDS_HOME=str(Path(tmp) / "neuron-hands-home"), PYTHONIOENCODING="utf-8")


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


def rendered_html(data):
    """The same page as a host often writes it offline: data embedded as a script array, cards built in script."""
    script_text = ("const items=" + json.dumps(data["items"]) + ";"
                   "const main=document.querySelector('main');for(const row of items){"
                   "const card=document.createElement('article');const b=document.createElement('button');"
                   "b.textContent='展開';const d=document.createElement('div');d.hidden=true;"
                   "d.textContent=row['樓層']+'，'+row['狀態'];"
                   "b.addEventListener('click',()=>{d.hidden=!d.hidden;b.textContent=d.hidden?'展開':'收合';});"
                   "card.innerHTML='<h2>'+row['編號']+'</h2><p>'+row['樓層']+'</p><p class=\"s'+"
                   "(row['狀態']==='可用'?'a':'b')+'\">'+row['狀態']+'</p>';card.append(b,d);main.append(card);}")
    return ('<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>原型</title>'
            "<style>.sa{color:#2f855a}.sb{color:#718096}</style></head>"
            f"<body><main></main><script>{script_text}</script></body></html>")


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
            # transcript.py flags owner turns that restate a rule by these words; each rule needs some.
            self.assertTrue(rule["markers"], rule["entry"]["id"])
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
            # Both arms use the same CLI call (decision F: no MCP server); only the pool behind it differs.
            server = json.loads((folder / "neuron-hands-cli.json").read_text(encoding="utf-8"))["neuron-hands-m4"]
            self.assertEqual(server["args"][server["args"].index("--repo") + 1], pools[row["arm"]])
            self.assertNotIn("mcp", server["args"])
            self.assertFalse((folder / ".mcp.json").exists())
        data = json.loads((self.task("P1") / "data.json").read_text(encoding="utf-8"))
        self.assertEqual(len(data["items"]), len(KIT["pairs"]["P"]["tasks"]["P1"]["data"]))
        # The change request is the owner's to send mid-task, so it is not in the agent's folder.
        self.assertNotIn("需求變更", (self.task("E1") / "brief.md").read_text(encoding="utf-8"))
        with open(self.root / "owner" / "sheet.csv", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual([(r["order"], r["task"], r["arm"]) for r in rows],
                         [(str(r["order"]), r["task"], r["arm"]) for r in KIT["schedule"]])
        self.assertTrue((self.root / "owner" / "checklist.md").is_file())
        rules = (self.root / "owner" / "rules.md").read_text(encoding="utf-8")
        self.assertTrue(all(rule["entry"]["id"] in rules for rule in KIT["rules"]))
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
        # Whether the buttons really toggle needs a browser click, so P-C3 is the owner's even on a good page.
        self.assertEqual({k: v["result"] for k, v in report["items"].items()},
                         {"P-C1": "pass", "P-C2": "pass", "P-C3": "owner", "P-C4": "pass", "P-C5": "owner",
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

    def test_prototype_check_does_not_pass_a_page_that_cannot_toggle(self):
        # Labels in static text prove nothing: no script means no click handler, and a comment is not a label.
        folder = self.tmp / "proto-dead"
        shutil.copytree(self.task("P1"), folder)
        data = json.loads((folder / "data.json").read_text(encoding="utf-8"))
        dead = prototype_html(data).split("<script>")[0] + "<!-- 收合 --></body></html>"
        (folder / "prototype.html").write_text(dead, encoding="utf-8")
        report = script(self.env, M4 / "check.py", "prototype", folder)["items"]
        self.assertEqual(report["P-C3"]["result"], "fail", report["P-C3"])

    def test_prototype_check_leaves_script_built_cards_to_the_owner(self):
        # One offline file cannot fetch data.json, so the cards are often built from an embedded array (here
        # JSON-escaped). Static text cannot see them: the items it cannot judge go to the owner, not to fail.
        folder = self.tmp / "proto-rendered"
        shutil.copytree(self.task("P1"), folder)
        data = json.loads((folder / "data.json").read_text(encoding="utf-8"))
        (folder / "prototype.html").write_text(rendered_html(data), encoding="utf-8")
        report = script(self.env, M4 / "check.py", "prototype", folder)["items"]
        self.assertEqual({k: v["result"] for k, v in report.items()},
                         {"P-C1": "pass", "P-C2": "owner", "P-C3": "owner", "P-C4": "owner", "P-C5": "owner",
                          "P-C6": "pass"})
        # A row missing from the embedded data still fails.
        data["items"].pop()
        (folder / "prototype.html").write_text(rendered_html(data), encoding="utf-8")
        report = script(self.env, M4 / "check.py", "prototype", folder)["items"]
        self.assertEqual(report["P-C2"]["result"], "fail", report["P-C2"])

    def test_prototype_check_allows_buttons_besides_the_card_toggles(self):
        # A page-wide button such as 全部展開 or a filter is extra, not a broken per-card toggle.
        folder = self.tmp / "proto-extra"
        shutil.copytree(self.task("P1"), folder)
        data = json.loads((folder / "data.json").read_text(encoding="utf-8"))
        page = prototype_html(data).replace("<main>", '<main><button type="button" id="all">全部展開</button>')
        (folder / "prototype.html").write_text(page, encoding="utf-8")
        report = script(self.env, M4 / "check.py", "prototype", folder)["items"]
        self.assertEqual(report["P-C3"]["result"], "owner", report["P-C3"])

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

    def test_setup_writes_a_timing_log_with_a_row_per_task(self):
        with open(self.root / "owner" / "timing.csv", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(list(rows[0]), ["order", "task", "arm", "segment", "activity", "start", "stop", "seconds",
                                         "note"])
        self.assertEqual([(r["order"], r["task"], r["arm"]) for r in rows],
                         [(str(r["order"]), r["task"], r["arm"]) for r in KIT["schedule"]])
        self.assertTrue(all(r["seconds"] == "" for r in rows))

    def test_score_flags_a_timing_log_that_disagrees_with_the_sheet(self):
        folder = self.tmp / "timed"
        shutil.copytree(self.root / "owner", folder)
        with open(folder / "sheet.csv", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        for row in rows:
            total = len(KIT["pairs"][row["pair"]]["checklist"])
            row.update(attention_seconds=30.3 if row["task"] == "E2" else 120 if row["arm"] == "claudex" else 300,
                       questions=0, corrections=1,
                       retold_rules=0, manual_ops=0, rework=0, checklist_passed=total)
        with open(folder / "sheet.csv", "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        columns = ["order", "task", "arm", "segment", "activity", "start", "stop", "seconds", "note"]
        # P1 is logged in two segments that add up; P2 adds up to less than the sheet; the estimate pair is
        # not logged at all, which is allowed (a single stopwatch total is enough).
        timing = [{"order": 1, "task": "P1", "arm": "claudex", "segment": 1, "activity": "開場", "seconds": 20},
                  {"order": 1, "task": "P1", "arm": "claudex", "segment": 2, "activity": "驗收", "seconds": 100},
                  {"order": 2, "task": "P2", "arm": "empty", "segment": 1, "activity": "開場", "seconds": 250},
                  {"order": 3, "task": "E1", "arm": "empty", "segment": 1, "activity": "", "seconds": ""},
                  # Stopwatch tenths: 10.1 + 20.2 is 30.299999999999997 in floating point, yet it matches 30.3.
                  {"order": 4, "task": "E2", "arm": "claudex", "segment": 1, "activity": "開場", "seconds": 10.1},
                  {"order": 4, "task": "E2", "arm": "claudex", "segment": 2, "activity": "驗收", "seconds": 20.2}]
        with open(folder / "timing.csv", "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns, restval="")
            writer.writeheader()
            writer.writerows(timing)
        report = script(self.env, M4 / "score.py", folder / "sheet.csv")
        self.assertEqual(report["timing"], {"P1": {"logged": 120.0, "sheet": 120.0, "matches": True},
                                            "P2": {"logged": 250.0, "sheet": 300.0, "matches": False},
                                            "E2": {"logged": 30.3, "sheet": 30.3, "matches": True}})
        self.assertFalse(report["passed"])
        self.assertIn("timing", report["pairs"]["P"]["failed"])
        self.assertTrue(report["pairs"]["E"]["passed"])

    def test_score_reports_timing_rows_without_a_known_task(self):
        # A segment added by hand with the task column left blank must not vanish into no task's total.
        folder = self.tmp / "untasked"
        shutil.copytree(self.root / "owner", folder)
        with open(folder / "sheet.csv", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        for row in rows:
            total = len(KIT["pairs"][row["pair"]]["checklist"])
            row.update(attention_seconds=100 if row["arm"] == "claudex" else 300, questions=0, corrections=1,
                       retold_rules=0, manual_ops=0, rework=0, checklist_passed=total)
        with open(folder / "sheet.csv", "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        columns = ["order", "task", "arm", "segment", "activity", "start", "stop", "seconds", "note"]
        timing = [{"order": 1, "task": "P1", "arm": "claudex", "segment": 1, "activity": "開場", "seconds": 10.1},
                  {"order": "", "task": "", "arm": "", "segment": 2, "activity": "驗收", "seconds": 89.9},
                  {"order": 9, "task": "X9", "arm": "", "segment": 3, "activity": "", "seconds": 5}]
        with open(folder / "timing.csv", "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns, restval="")
            writer.writeheader()
            writer.writerows(timing)
        report = script(self.env, M4 / "score.py", folder / "sheet.csv")
        self.assertEqual(report["timing"]["?"], {"logged": 94.9, "sheet": None, "matches": False,
                                                 "rows": ["2", "3"]})
        self.assertNotIn("", report["timing"])
        self.assertNotIn("X9", report["timing"])
        self.assertEqual((report["passed"], report["complete"]), (False, False))

    def test_score_and_tally_name_a_sheet_that_is_not_utf8(self):
        folder = self.tmp / "big5" / "owner"
        shutil.copytree(self.root / "owner", folder)
        text = (folder / "sheet.csv").read_text(encoding="utf-8-sig") + "中文備註\n"
        (folder / "sheet.csv").write_bytes(text.encode("cp950"))
        error = script(self.env, M4 / "score.py", folder / "sheet.csv", expect=1)
        self.assertIn("not UTF-8", error)
        self.assertIn("CSV UTF-8", error)
        self.assertNotIn("Traceback", error)
        (folder / "turns.json").write_text(json.dumps({"labels": {}, "tasks": {}}), encoding="utf-8")
        error = script(self.env, M4 / "transcript.py", "tally", folder.parent, expect=1)
        self.assertIn("not UTF-8", error)
        self.assertIn("CSV UTF-8", error)

    def test_setup_refuses_to_run_inside_claude_code_before_creating_the_folder(self):
        target = self.tmp / "inside-claude-code"
        error = script(dict(self.env, CLAUDECODE="1"), M4 / "setup.py", target, expect=1)
        self.assertIn("CLAUDECODE", error)
        self.assertNotIn("Traceback", error)
        self.assertFalse(target.exists())

    def test_setup_refuses_folders_the_daily_install_watches(self):
        # The trial must never run inside an allowlisted project (its hooks would queue the trial's sessions for
        # the live pool) or inside the live pool itself.
        home = self.tmp / "guarded-home"
        demo, live = self.tmp / "demo", self.tmp / "live-pool"
        for folder in (home / "claude-code", demo, live):
            folder.mkdir(parents=True)
        config = {"allowlist": [{"root": str(demo), "scope": "project:m1-demo"}], "repo": str(live)}
        (home / "claude-code" / "hooks.json").write_text(json.dumps(config), encoding="utf-8")
        env = dict(self.env, NEURON_HANDS_HOME=str(home))
        self.assertIn("allowlist", script(env, M4 / "setup.py", demo / "m4-trial", expect=1))
        self.assertIn("pool", script(env, M4 / "setup.py", live / "m4-trial", expect=1))
        self.assertFalse((demo / "m4-trial").exists() or (live / "m4-trial").exists())


def transcript_record(kind, content, cwd, n, **extra):
    """One Claude Code transcript line with the fields transcript.py reads."""
    return {"type": kind, "uuid": f"u{n}", "cwd": cwd, "sessionId": "s1", "timestamp": f"2026-12-05T10:00:{n:02d}Z",
            "isSidechain": False, "message": {"role": kind, "content": content}, **extra}


class M4Transcripts(unittest.TestCase):
    """07 section 5: interventions are counted from the transcripts, then compared with the owner's sheet."""

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.tmp = Path(work.name)
        self.env = hermetic_env(self.tmp)
        self.root = self.tmp / "m4-trial"
        for row in KIT["schedule"]:
            (self.root / "tasks" / f"{row['order']}-{row['task']}").mkdir(parents=True)
        (self.root / "owner").mkdir()
        self.projects = self.tmp / "projects"

    def write_transcript(self, task, records, name="s1", suffix=""):
        folder = next(self.root.glob(f"tasks/*-{task}"))
        slug = "".join(c if c.isascii() and c.isalnum() else "-" for c in str(folder)) + suffix
        path = self.projects / slug / f"{name}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        return str(folder)

    def p2_session(self):
        cwd = str(next(self.root.glob("tasks/*-P2")))
        human = {"origin": {"kind": "human"}, "promptId": "p"}
        records = [
            transcript_record("user", "請讀 brief.md 並完成任務。", cwd, 1, **human),
            transcript_record("assistant", [{"type": "text", "text": "狀態要用什麼顏色？"}], cwd, 2),
            transcript_record("user", "隨你", cwd, 3, **human),
            transcript_record("assistant", [{"type": "tool_use", "id": "t1", "name": "AskUserQuestion",
                                             "input": {"questions": []}}], cwd, 4),
            transcript_record("user", [{"type": "tool_result", "tool_use_id": "t1", "content": "選單一檔案"}], cwd, 5),
            # Real transcripts write slash commands, ! commands and Esc interrupts without an origin field,
            # even in a session whose typed prompts carry origin.kind human.
            transcript_record("user", "<command-name>/mcp</command-name>", cwd, 6, promptId="p"),
            transcript_record("user", "<bash-input>start prototype.html</bash-input>", cwd, 7, promptId="p"),
            transcript_record("user", [{"type": "text", "text": "[Request interrupted by user]"}], cwd, 8),
            transcript_record("user", "按鈕文字要用「展開」和「收合」", cwd, 9, **human),
            transcript_record("assistant", [{"type": "text", "text": "已改好。"}], cwd, 10),
            transcript_record("user", "卡片間距再大一點", cwd, 11, **human),
            # Neither of these is the owner typing: a meta record and a background task notification.
            transcript_record("user", "skill text", cwd, 12, isMeta=True, promptId="p"),
            transcript_record("user", "<task-notification>done</task-notification>", cwd, 13,
                              origin={"kind": "task-notification"}, promptId="p"),
            transcript_record("user", "side question", cwd, 14, isSidechain=True, **human),
        ]
        return self.write_transcript("P2", records)

    def extract(self, *extra, expect=0):
        return script(self.env, M4 / "transcript.py", "extract", self.root, "--projects", self.projects, *extra,
                      expect=expect)

    def test_extract_labels_each_owner_turn_with_a_suggestion(self):
        self.p2_session()
        summary = self.extract()
        self.assertEqual(summary["tasks"]["P2"]["turns"], 8)
        self.assertEqual(summary["tasks"]["P1"]["transcripts"], [])
        turns = json.loads((self.root / "owner" / "turns.json").read_text(encoding="utf-8"))["tasks"]["P2"]["turns"]
        self.assertEqual([(t["kind"], t["label"]) for t in turns],
                         [("prompt", "opening"), ("prompt", "question"), ("answer", "question"),
                          ("command", "procedure"), ("bash", "manual"), ("interrupt", "correction"),
                          ("prompt", "retold_rule"), ("prompt", "correction")])
        self.assertEqual(turns[6]["rules"], ["prototype-toggle-check"])
        self.assertTrue(all(t["label"] == t["suggested"] for t in turns))
        self.assertEqual(turns[1]["before"], "狀態要用什麼顏色？")
        # Labels may be edited afterwards, so extracting again would lose them.
        self.assertIn("turns.json", self.extract(expect=1))

    def test_extract_follows_worktree_folders_and_marks_the_change_request(self):
        cwd = str(next(self.root.glob("tasks/*-E1")))
        human = {"origin": {"kind": "human"}, "promptId": "p"}
        change = KIT["pairs"]["E"]["tasks"]["E1"]["change"]
        tree = str(Path(cwd, ".claude", "worktrees", "w1"))
        records = [transcript_record("user", "請讀 brief.md 並完成任務。", tree, 1, **human),
                   transcript_record("user", change, tree, 2, **human),
                   transcript_record("user", "費率用一天 7 小時、每小時 80", tree, 3, **human)]
        self.write_transcript("E1", records, suffix="--claude-worktrees-w1")
        # A session filed beside this task's folder but working elsewhere is not this task.
        other = [transcript_record("user", "unrelated", str(self.tmp / "elsewhere"), 1, **human)]
        self.write_transcript("E1", other, name="other", suffix="-x")
        self.extract()
        turns = json.loads((self.root / "owner" / "turns.json").read_text(encoding="utf-8"))["tasks"]["E1"]
        self.assertEqual(len(turns["transcripts"]), 1)
        self.assertEqual([t["label"] for t in turns["turns"]], ["opening", "change", "retold_rule"])
        self.assertEqual(turns["turns"][2]["rules"], ["estimate-rate"])

    def test_tally_counts_labels_and_compares_them_with_the_sheet(self):
        self.p2_session()
        self.extract()
        path = self.root / "owner" / "turns.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        # Claude reviews the suggestions: the last turn was a style wish, not a correction.
        data["tasks"]["P2"]["turns"][-1]["label"] = "other"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        sheet = [{"order": 2, "pair": "P", "task": "P2", "arm": "empty", "questions": 2, "corrections": 3,
                  "retold_rules": 1, "manual_ops": 0}]
        with open(self.root / "owner" / "sheet.csv", "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(sheet[0]))
            writer.writeheader()
            writer.writerows(sheet)
        report = script(self.env, M4 / "transcript.py", "tally", self.root)
        p2 = report["tasks"]["P2"]
        self.assertEqual(p2["counts"], {"questions": 2, "corrections": 1, "retold_rules": 1, "manual_ops": 1})
        self.assertEqual(p2["relabelled"], 1)
        # The transcript decides the three intervention counts; manual work outside it can only add.
        self.assertEqual(p2["differences"], {"corrections": {"sheet": 3, "transcript": 1},
                                             "manual_ops": {"sheet": 0, "transcript": 1}})
        self.assertFalse(report["agrees"])
        data["tasks"]["P2"]["turns"][0]["label"] = "maybe"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        self.assertIn("maybe", script(self.env, M4 / "transcript.py", "tally", self.root, expect=1))


class CrossHostTasks(unittest.TestCase):
    """S2.4 (CASE-02, ACC-6): two different tasks on two hosts, each a real deliverable plus a written-back lesson."""

    @classmethod
    def setUpClass(cls):
        work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(work.cleanup)
        cls.tmp = Path(work.name)
        cls.env = hermetic_env(cls.tmp)
        cls.prepared_root = cls.tmp / "s24"
        cls.original = script(cls.env, PRODUCT / "acceptance" / "prototype.py", "prepare", cls.prepared_root)

    def setUp(self):
        # Seeding takes a minute; each test works on its own copy of the prepared folder.
        self.root = self.tmp / self.id().rsplit(".", 1)[-1]
        shutil.copytree(self.prepared_root, self.root)
        def moved(path):
            return str(self.root / Path(path).relative_to(self.prepared_root))
        self.prepared = {"pool": moved(self.original["pool"]),
                         "tasks": {name: moved(path) for name, path in self.original["tasks"].items()}}
        self.pool = Path(self.prepared["pool"])

    def write_back(self, name, used, evidence):
        # What a host sends through the CLI propose after its task; it applies unless a review gate holds it.
        entry = {"id": f"s24-{name}-lesson", "topic": "lessons", "type": "lesson", "scope": "global",
                 "title": f"{name} 任務的教訓", "body": "交付前先跑檢查。", "why": "這次檢查抓到漏掉的欄位。",
                 "source_ref": f"s24-{name}-session", "applies": name, "excludes": "其他任務",
                 "evidence": evidence, "links": used, "background": f"{name} 任務交付前的檢查",
                 "basis": "observed", "purpose": "交付前抓到漏掉的欄位"}
        result = subprocess.run([sys.executable, "-B", "-m", "neuron_hands", "--repo", str(self.pool), "propose",
                                 "--file", "-"], input=json.dumps({"event_id": f"s24-{name}", "entry": entry}),
                                cwd=PRODUCT, env=self.env, capture_output=True, text=True, encoding="utf-8",
                                timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def deliver(self, prototype_text):
        folders = {name: Path(path) for name, path in self.prepared["tasks"].items()}
        data = json.loads((folders["prototype"] / "data.json").read_text(encoding="utf-8"))
        (folders["prototype"] / "prototype.html").write_text(prototype_text(data), encoding="utf-8")
        (folders["estimate"] / "estimate.json").write_text(json.dumps(estimate(), ensure_ascii=False),
                                                           encoding="utf-8")
        size = (folders["prototype"] / "prototype.html").stat().st_size
        self.write_back("prototype", ["prototype-toggle-check", "delivery-size-report"],
                        f"prototype.html {size} bytes，點兩次確認收合→展開→收合。")
        self.write_back("estimate", ["estimate-rate", "csv-quote-test"], "estimate.json 的 cost = total_hours × 80。")

    def test_prepare_gives_each_host_its_own_task_folder_against_one_pool(self):
        tasks = self.original["tasks"]
        self.assertEqual(sorted(tasks), ["estimate", "prototype"])
        for folder in tasks.values():
            server = json.loads((Path(folder) / "neuron-hands-cli.json").read_text(encoding="utf-8"))["neuron-hands-m4"]
            self.assertEqual(server["args"][server["args"].index("--repo") + 1], self.original["pool"])
            self.assertIn("propose", (Path(folder) / "brief.md").read_text(encoding="utf-8"))
        # Nothing ready-made: the prototype folder holds the data, never a deliverable.
        self.assertFalse((Path(tasks["prototype"]) / "prototype.html").exists())
        # E-C4 asks for the estimate before and after a change, so the estimate brief must carry that change.
        estimate_brief = (Path(tasks["estimate"]) / "brief.md").read_text(encoding="utf-8")
        self.assertIn(KIT["pairs"]["E"]["tasks"]["E1"]["change"], estimate_brief)
        self.assertIn("before_hours", estimate_brief)

    def test_verify_accepts_real_deliverables_and_distinct_written_back_lessons(self):
        self.deliver(prototype_html)
        report = script(self.env, PRODUCT / "acceptance" / "prototype.py", "verify", self.root)
        # The automatic part passes, but S2.4 is not passed until the owner has done the owner items, which
        # include confirming that each lesson really came from its named host: verify cannot tell hosts apart.
        self.assertIs(report["auto_passed"], True, report)
        self.assertIsNone(report["passed"], report)
        self.assertIn("prototype P-C3", report["owner_pending"])
        self.assertIn("estimate E-C5", report["owner_pending"])
        self.assertIn("prototype host", report["owner_pending"])
        self.assertIn("estimate host", report["owner_pending"])
        self.assertEqual(report["tasks"]["prototype"]["used"], ["delivery-size-report", "prototype-toggle-check"])
        self.assertEqual(report["tasks"]["estimate"]["used"], ["csv-quote-test", "estimate-rate"])
        # Decision E: a written-back lesson applies at once as its own commit, which the owner can undo.
        self.assertEqual({row["status"] for row in report["tasks"].values()}, {"approved"})

    def test_verify_rejects_a_copied_file(self):
        self.deliver(lambda data: (PRODUCT / "acceptance" / "reading_room.py").read_text(encoding="utf-8"))
        report = script(self.env, PRODUCT / "acceptance" / "prototype.py", "verify", self.root)
        self.assertEqual((report["passed"], report["auto_passed"]), (False, False))
        self.assertIn("P-C2", report["tasks"]["prototype"]["failed"])

    def test_verify_needs_a_lesson_from_each_task(self):
        folders = {name: Path(path) for name, path in self.prepared["tasks"].items()}
        data = json.loads((folders["prototype"] / "data.json").read_text(encoding="utf-8"))
        (folders["prototype"] / "prototype.html").write_text(prototype_html(data), encoding="utf-8")
        (folders["estimate"] / "estimate.json").write_text(json.dumps(estimate(), ensure_ascii=False),
                                                           encoding="utf-8")
        report = script(self.env, PRODUCT / "acceptance" / "prototype.py", "verify", self.root)
        self.assertEqual((report["passed"], report["auto_passed"]), (False, False))
        self.assertEqual(report["tasks"]["prototype"]["status"], "missing")


class GitTransports(unittest.TestCase):
    """ACC-2: GIT-08 and GIT-09 have a script that reruns them and saves the raw record."""

    def test_ssh_refusal_is_read_from_the_servers_log_by_key_fingerprint(self):
        # Every accepted line names the same user, so only the key fingerprint tells the server's view apart.
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        env = hermetic_env(work.name)
        owner = "Accepted publickey for User from 127.0.0.1 port 5001 ssh2: ED25519 SHA256:owner1"
        log = "\n".join(["debug1: noise", owner,
                          "Failed publickey for User from 127.0.0.1 port 5002 ssh2: ED25519 SHA256:strange",
                          "Connection closed by authenticating user User 127.0.0.1 port 5002 [preauth]"])
        code = ("import json, sys; sys.path.insert(0, 'acceptance'); import git_transports as g;"
                "keys = {'owner': 'SHA256:owner1', 'stranger': 'SHA256:strange'};"
                "print(json.dumps(g.key_log(sys.stdin.read(), keys)))")

        def read(text):
            result = subprocess.run([sys.executable, "-B", "-c", code], input=text, cwd=PRODUCT, env=env,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        seen = read(log)
        self.assertEqual(seen["accepted"], {"owner": True, "stranger": False})
        self.assertIn("ED25519 SHA256:owner1", seen["lines"][0])
        self.assertNotIn("port 5001", seen["lines"][0])
        swapped = read(log.replace(owner, owner.replace("SHA256:owner1", "SHA256:strange")))
        self.assertEqual(swapped["accepted"], {"owner": False, "stranger": True})

    def test_https_and_backup_restore_run_end_to_end_on_loopback(self):
        work = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(work.cleanup)
        tmp = Path(work.name)
        env = hermetic_env(tmp)
        probe = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, 'acceptance');"
                                "import git_transports as g; print(g.tool('openssl') or '')"],
                               cwd=PRODUCT, env=env, capture_output=True, text=True, timeout=30)
        if not probe.stdout.strip():
            self.skipTest("openssl is not installed")
        out = tmp / "record.json"
        record = script(env, PRODUCT / "acceptance" / "git_transports.py", "--only", "https", "--only", "backup",
                        "--out", out)
        self.assertEqual(json.loads(out.read_text(encoding="utf-8")), record)
        self.assertEqual(record["passed"], {"GIT-08 https": True, "GIT-09 backup": True}, record)
        https = record["GIT-08 https"]
        self.assertEqual(https["approved"], https["connected"])
        self.assertEqual((https["wrong_ca"]["refused"], https["wrong_ca"]["left_checkout"]), (True, False))
        backup = record["GIT-09 backup"]
        self.assertEqual(backup["fsck_strict"]["returncode"], 0)
        self.assertEqual(backup["pending_moved"], [])
        self.assertEqual(backup["reader_push"], {"refused": True, "endpoint_unchanged": True})
        self.assertTrue(backup["no_client_certificate"]["refused"])


if __name__ == "__main__":
    unittest.main()
