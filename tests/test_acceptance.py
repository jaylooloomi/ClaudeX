"""The acceptance kits run as shipped: each script starts as its own process against new synthetic pools."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PRODUCT = Path(__file__).resolve().parents[1]
ATTENTION = PRODUCT / "acceptance" / "attention"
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


if __name__ == "__main__":
    unittest.main()
