import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


PRODUCT = Path(__file__).resolve().parents[1]
ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}


class HistoryTests(unittest.TestCase):
    def test_selected_exports_paging_and_private_batch(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            repo = root / "pool"
            def cli(action, **args):
                cmd = [sys.executable, "-m", "claudex", "--repo", str(repo), action,
                       "--json", json.dumps(args)]
                return json.loads(subprocess.check_output(cmd, cwd=PRODUCT, env=ENV))
            initial = cli("init")["version"]
            text = root / "chat.txt"
            text.write_text("Synthetic decision: review the file before delivery.",encoding="utf-8")
            structured = root / "chat.json"
            structured.write_text(json.dumps({"chat_messages":[{"sender":"human","text":"Synthetic preference."},
                                                              {"sender":"assistant","content":[{"type":"image"}]}]}))
            sources = [str(text),str(structured)]
            first = cli("distill",sources=sources,limit=12)
            self.assertEqual(first["untrusted_excerpt"],text.read_text()[:12])
            rest = cli("distill",sources=sources,**first["next"])
            second = cli("distill",sources=sources,**rest["next"])
            self.assertIn("Synthetic preference.",second["untrusted_excerpt"])
            self.assertEqual(second["skipped_messages"],1)
            self.assertIsNone(second["next"])
            fixture = PRODUCT / "examples/delivery.json"
            entry = json.loads(fixture.read_text())
            entry["entry"]["source_ref"] = first["source_ref"]
            for attempt in range(2):
                self.assertTrue(cli("import", proposals=[entry])["ok"])
            self.assertEqual(len(cli("pending")["candidates"]),1)
            self.assertFalse(cli("search",query="delivery")["results"])
            self.assertEqual(cli("health")["version"],initial)
