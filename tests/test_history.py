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
                cmd = [sys.executable, "-m", "neuron_hands", "--repo", str(repo), action,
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
            # Decision E: the distilled entry applies at once, once; a replay of the same event adds nothing.
            for attempt in range(2):
                result = cli("import", proposals=[entry])
                self.assertTrue(result["ok"])
                self.assertEqual(result["results"][0]["status"], "approved")
            self.assertEqual(cli("pending")["candidates"],[])
            self.assertTrue(cli("search",query="delivery")["results"])
            self.assertNotEqual(cli("health")["version"],initial)

    def test_missing_source_hint_matches_path_type(self):
        from neuron_hands.history import check_source
        with TemporaryDirectory() as folder:
            absolute = Path(folder) / "secret-name-missing.txt"
            with self.assertRaises(ValueError) as caught:
                check_source(absolute, "sources[1]")
            message = str(caught.exception)
            self.assertIn("sources[1] was not found or is not a file", message)
            self.assertIn("check the path", message)
            self.assertNotIn("relative path", message)
            self.assertNotIn("secret-name-missing", message)
        with self.assertRaises(ValueError) as caught:
            check_source(Path("secret-name-missing.txt"), "sources[0]")
        self.assertIn("relative path resolves against the current folder", str(caught.exception))
        self.assertNotIn("secret-name-missing", str(caught.exception))
