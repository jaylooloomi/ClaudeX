"""The Goal acceptance harness (acceptance/goal/run.py) runs as shipped on a disposable pool (owner condition 4).

Evidence level: synthetic. These tests check that the harness passes, labels itself honestly and never touches a
pool outside its own folder; they are not real-host results and say nothing about v1 completion.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PRODUCT = Path(__file__).resolve().parents[1]
RUNNER = PRODUCT / "acceptance" / "goal" / "run.py"
RUNS = PRODUCT / "acceptance" / "goal" / "runs"
BASE_ENV = {k: v for k, v in os.environ.items()
            if k not in {"CLAUDECODE", "CLAUDE_PROJECT_DIR", "CLAUDE_CODE_SESSION_ID"}}
LEVELS = {"not-tested", "blocked", "synthetic", "unit", "independent-review"}  # never real-host from here
CASES = [f"G-0{n}" for n in range(1, 9)]


class GoalHarness(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.tmp = Path(work.name)
        home = self.tmp / "home"
        home.mkdir()
        self.env = dict(BASE_ENV, HOME=str(home), USERPROFILE=str(home), LOCALAPPDATA=str(self.tmp / "local"),
                        NEURON_HANDS_HOME=str(self.tmp / "neuron-hands-home"), PYTHONIOENCODING="utf-8")

    def run_harness(self, *args):
        return subprocess.run([sys.executable, "-B", str(RUNNER), *map(str, args)], cwd=PRODUCT, env=self.env,
                              capture_output=True, text=True, encoding="utf-8", timeout=600)

    def check_record(self, record):
        self.assertEqual(record["evidence_level"], "synthetic")
        self.assertIs(record["real_host"], False)
        self.assertIs(record["v1_complete"], False)
        self.assertIn("not real-host", record["notice"])
        self.assertEqual([c["id"] for c in record["cases"]], CASES)
        for case in record["cases"]:
            self.assertIn(case["evidence_level"], LEVELS, case["id"])
            self.assertTrue(case["real_host_pending"], case["id"])
        self.assertEqual([c["id"] for c in record["conditions"]], ["C-3", "C-4"])
        for case in record["conditions"]:
            self.assertEqual((case["evidence_level"], case["status"]), ("synthetic", "passed"), case["id"])
        g08 = record["cases"][-1]
        self.assertEqual((g08["status"], g08["evidence_level"]), ("not-run", "not-tested"))

    def test_runs_every_case_on_a_disposable_pool(self):
        pool, out = self.tmp / "goal-pool", self.tmp / "record.json"
        result = self.run_harness("--pool", pool, "--record", out)
        self.assertEqual(result.returncode, 0, result.stdout[-2000:] + result.stderr[-2000:])
        record = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(result.stdout), record)
        self.check_record(record)
        failed = {c["id"]: [k for k in c["checks"] if not k["ok"]] for c in record["cases"]
                  if c["status"] == "failed"}
        self.assertEqual(failed, {})
        # G-04 is partial, not passed: a summary proposed directly is not refused by code (review 2026-12-07).
        self.assertEqual(record["summary"], {"passed": 6, "partial": 1, "failed": 0, "not_run": 1})
        self.assertEqual(record["cases"][3]["status"], "partial")
        for case in record["cases"][:-1]:
            self.assertTrue(case["checks"], case["id"])
        # G-04 states its known limit instead of claiming a code-level refusal.
        self.assertIn("not refused by code", record["cases"][3]["known_limit"])
        self.assertFalse(pool.exists())

    def test_refuses_a_used_folder_or_the_live_pool(self):
        used = self.tmp / "used"
        used.mkdir()
        (used / "keep.txt").write_text("x", encoding="utf-8")
        result = self.run_harness("--pool", used, "--record", self.tmp / "r.json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not a new or empty folder", result.stderr)
        self.assertTrue((used / "keep.txt").is_file())
        live = self.tmp / "live"
        config = self.tmp / "neuron-hands-home" / "claude-code" / "hooks.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"repo": str(live)}), encoding="utf-8")
        for folder in (live / "inside", self.tmp / "neuron-hands-home" / "pool", Path(self.env["USERPROFILE"]) / ".claude"
                       / "goal"):
            result = self.run_harness("--pool", folder, "--record", self.tmp / "r.json")
            self.assertEqual(result.returncode, 2, folder)
            self.assertIn("must stay apart", result.stderr)
            self.assertFalse(folder.exists(), folder)
        self.assertFalse((self.tmp / "r.json").exists())

    def test_saved_records_stay_honest(self):
        records = sorted(RUNS.glob("goal-*.json"))
        self.assertTrue(records, "no saved Goal acceptance record")
        for path in records:
            record = json.loads(path.read_text(encoding="utf-8"))
            self.check_record(record)
            self.assertNotIn("kept at", record["pool"], path.name)


if __name__ == "__main__":
    unittest.main()
