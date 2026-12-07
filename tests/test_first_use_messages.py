"""First-use error messages (first-use test 2026-12-01, section 7): each names the cause and the next step."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PRODUCT = Path(__file__).resolve().parents[1]
ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
ENTRY = {
    "id": "verify-output", "topic": "delivery", "type": "acceptance", "scope": "global",
    "title": "Check artifact", "body": "Confirm the output exists.", "why": "Catch missing files",
    "source_ref": "synthetic-file-test", "applies": "delivery", "excludes": "draft",
    "evidence": "synthetic output existence check",
    "background": "A synthetic delivery run", "basis": "observed", "purpose": "Catch missing artifacts before delivery",
}


class FirstUseMessageTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.repo = self.root / "synthetic-pool"
        # hook-status falls back to <NEURON_HANDS_HOME>/claude-code/hooks.json; keep it inside the sandbox.
        self.env = dict(ENV, NEURON_HANDS_HOME=str(self.root / "neuron-hands-home"))

    def neuron_hands(self, *args, data=None):
        result = subprocess.run([sys.executable, "-m", "neuron_hands", *args], input=data, cwd=PRODUCT, env=self.env,
                                capture_output=True, timeout=60)
        return result.returncode, result.stdout.decode("utf-8"), result.stderr.decode("utf-8")

    def refused(self, *args, data=None):
        code, out, err = self.neuron_hands(*args, data=data)
        self.assertEqual((code, out), (1, ""), err)
        self.assertNotIn("Traceback", err)
        self.assertNotIn("Errno", err)
        return err

    def init(self):
        code, _, err = self.neuron_hands("--repo", str(self.repo), "init")
        self.assertEqual(code, 0, err)

    def test_missing_argument_file_says_so_without_the_raw_errno(self):  # FU-17
        self.init()
        err = self.refused("--repo", str(self.repo), "pending", "--file", str(self.root / "absent-decisions.json"))
        self.assertIn("--file", err)
        self.assertIn("not found", err)
        self.assertNotIn("absent-decisions", err)

    def test_non_utf8_input_suggests_utf8_and_file(self):  # FU-58
        self.init()
        utf16 = self.root / "args.json"
        utf16.write_bytes(json.dumps({"query": "x"}).encode("utf-16"))
        for args, data in ((("--file", str(utf16)), None), (("--file", "-"), utf16.read_bytes())):
            err = self.refused("--repo", str(self.repo), "search", *args, data=data)
            self.assertIn("not UTF-8", err)
            self.assertIn("--file", err)
        err = self.refused("--repo", str(self.repo), "search", "--json", "{query: x}")
        self.assertIn("not valid JSON", err)
        self.assertIn("--file", err)
        self.assertIn("PowerShell", err)
        self.assertNotIn("query", err)

    def test_input_hints_follow_where_the_input_came_from(self):
        self.init()
        utf16 = self.root / "args.json"
        utf16.write_bytes(json.dumps({"query": "x"}).encode("utf-16"))
        # A named file: the file itself needs fixing; no quoting or pipe advice.
        err = self.refused("--repo", str(self.repo), "search", "--file", str(utf16))
        self.assertIn("save the file as UTF-8", err)
        self.assertNotIn("pipe", err)
        bad = self.root / "bad.json"
        bad.write_text('{"query": "x",\n  oops}', encoding="utf-8")
        err = self.refused("--repo", str(self.repo), "search", "--file", str(bad))
        self.assertIn("not valid JSON (line 2, column 3)", err)
        self.assertIn("fix the file", err)
        self.assertNotIn("PowerShell may strip quotes", err)
        self.assertNotIn("oops", err)
        # stdin: the pipe's encoding is the usual cause; a UTF-8 file passed by path avoids it.
        err = self.refused("--repo", str(self.repo), "search", "--file", "-", data=utf16.read_bytes())
        self.assertIn("pipe", err)
        self.assertIn("--file PATH", err)
        err = self.refused("--repo", str(self.repo), "search", "--file", "-", data=b"{oops}")
        self.assertIn("stdin is not valid JSON", err)
        self.assertNotIn("PowerShell may strip quotes", err)
        self.assertNotIn("oops", err)

    def test_non_empty_init_target_says_it_is_not_empty(self):  # FU-03
        self.repo.mkdir()
        (self.repo / "notes.txt").write_text("synthetic", encoding="utf-8")
        err = self.refused("--repo", str(self.repo), "init")
        self.assertIn("not empty", err)
        self.assertIn("empty or new folder", err)
        self.assertEqual(sorted(p.name for p in self.repo.iterdir()), ["notes.txt"])

    def test_init_on_an_ordinary_git_checkout_says_it_is_not_a_memory_repository(self):  # FU-03
        self.repo.mkdir()
        subprocess.run(["git", "init", "--quiet"], cwd=self.repo, env=self.env, check=True, capture_output=True)
        (self.repo / "notes.txt").write_text("synthetic", encoding="utf-8")
        for args in (("init",), ("connect", "--json", json.dumps({"remote": str(self.root / "remote.git"),
                                                                   "private_confirmed": True}))):
            err = self.refused("--repo", str(self.repo), *args)
            self.assertIn("not an Agents Neuron Hands memory repository", err)
            self.assertIn("empty or new folder", err)
        self.assertEqual(sorted(p.name for p in self.repo.iterdir()), [".git", "notes.txt"])

    def test_repo_that_is_a_plain_git_repository_says_the_marker_is_missing(self):  # FU-48
        self.repo.mkdir()
        subprocess.run(["git", "init", "--quiet"], cwd=self.repo, env=self.env, check=True, capture_output=True)
        err = self.refused("--repo", str(self.repo), "pending")
        self.assertIn("a standalone Agents Neuron Hands memory repository is required", err)
        self.assertIn("Git repository but not an Agents Neuron Hands memory repository", err)
        self.assertIn(".claudex-memory", err)
        self.assertNotIn("run init", err)
        self.assertNotIn("synthetic-pool", err)

    def test_hook_status_without_hooks_json_says_capture_is_not_installed(self):  # FU-43
        err = self.refused("hook-status")
        self.assertIn("hooks.json", err)
        self.assertIn("not installed", err)
        self.assertIn("adapter-apply", err)
        self.assertIn("--config", err)
        # Round two: where it looked, as the documented pattern rather than the resolved path.
        self.assertIn("<NEURON_HANDS_HOME>/claude-code/hooks.json", err)
        self.assertNotIn(str(self.root), err)
        self.assertNotIn("neuron-hands-home", err)

    def test_distill_names_the_bad_source_and_the_fix(self):  # FU-47
        self.init()
        notes = self.root / "notes.txt"
        notes.write_text("Synthetic decision.", encoding="utf-8")
        image = self.root / "screen.png"
        image.write_bytes(b"\x89PNG")
        for sources, expected in (([str(notes), "missing-notes.txt"], ["sources[1]", "not found",
                                                                       "current folder", "absolute path"]),
                                  (["missing-notes.txt", str(notes)], ["sources[0]"]),
                                  ([str(image)], ["sources[0]", ".txt, .md or .json"])):
            index = 1 if sources[0] == str(notes) else 0
            err = self.refused("--repo", str(self.repo), "distill", "--json",
                               json.dumps({"sources": sources, "source_index": index}))
            for text in expected:
                self.assertIn(text, err)
            self.assertNotIn("missing-notes", err)

    def test_distill_checks_every_source_on_the_first_page(self):  # FU-47
        self.init()
        notes = self.root / "notes.txt"
        notes.write_text("Synthetic decision.", encoding="utf-8")
        for bad, expected in (("missing-notes.txt", "not found"), (str(self.root / "screen.png"), ".txt, .md or .json")):
            err = self.refused("--repo", str(self.repo), "distill", "--json",
                               json.dumps({"sources": [str(notes), bad]}))
            self.assertIn("sources[1]", err)
            self.assertIn(expected, err)
            self.assertNotIn("missing-notes", err)
        code, out, err = self.neuron_hands("--repo", str(self.repo), "distill", "--json",
                                      json.dumps({"sources": [str(notes), str(notes)]}))
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["next"], {"source_index": 1, "offset": 0})

    def test_repo_pointing_at_a_file_is_refused_before_staging(self):  # FU-03
        target = self.root / "pool.txt"
        target.write_text("synthetic", encoding="utf-8")
        for args in (("init",), ("connect", "--json", json.dumps({"remote": str(self.root / "remote.git"),
                                                                   "private_confirmed": True}))):
            err = self.refused("--repo", str(target), *args)
            self.assertIn("the target is a file, not a folder; choose an empty or new folder", err)
            self.assertNotIn("pool.txt", err)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["pool.txt"])

    def test_file_argument_that_is_a_folder_or_unreadable(self):  # FU-17
        self.init()
        folder = self.root / "decisions-folder"
        folder.mkdir()
        err = self.refused("--repo", str(self.repo), "pending", "--file", str(folder))
        self.assertIn("the --file path is a folder or cannot be read", err)
        self.assertNotIn("decisions-folder", err)

    def test_utf16_without_bom_gets_the_encoding_hint(self):  # FU-59
        self.init()
        bare = self.root / "args.json"
        bare.write_bytes(json.dumps({"query": "x"}).encode("utf-16-le"))
        err = self.refused("--repo", str(self.repo), "search", "--file", str(bare))
        self.assertIn("not UTF-8", err)
        self.assertNotIn("not valid JSON", err)
        err = self.refused("--repo", str(self.repo), "search", "--file", "-", data=bare.read_bytes())
        self.assertIn("stdin is not UTF-8", err)

    def test_explicit_config_that_does_not_exist_says_so(self):  # FU-43
        err = self.refused("hook-status", "--config", str(self.root / "elsewhere" / "hooks.json"))
        self.assertIn("the --config path does not exist", err)
        self.assertNotIn("not installed", err)
        self.assertNotIn("elsewhere", err)

    def test_missing_pool_suggests_init_and_connect_without_remote_is_clear(self):  # FU-54
        err = self.refused("--repo", str(self.repo), "pending")
        self.assertIn("run init", err)
        self.init()
        err = self.refused("--repo", str(self.repo), "connect", "--json",
                           json.dumps({"remote": str(self.root / "remote.git"), "private_confirmed": True}))
        self.assertIn("has no remote", err)
        self.assertIn("remote-preview", err)
        self.assertNotIn("different remote", err)

    def test_repo_that_is_a_file_does_not_suggest_init(self):  # FU-54: init would refuse a file
        self.repo.write_text("not a folder", encoding="utf-8")
        err = self.refused("--repo", str(self.repo), "pending")
        self.assertIn("is a file, not a folder", err)
        self.assertNotIn("run init", err)

    def test_approve_without_digest_asks_for_the_preview_digest(self):  # FU-54
        self.init()
        # An outside source waits behind the external review gate (decision E), so there is something to approve.
        held = dict(ENTRY, source_kind="external", source_url="https://example.org/synthetic-guide",
                    source_version="2026-01", license="CC0-1.0")
        code, out, err = self.neuron_hands("--repo", str(self.repo), "propose", "--file", "-",
                                      data=json.dumps({"event_id": "synthetic-check", "entry": held}).encode())
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["gates"], ["external"])
        err = self.refused("--repo", str(self.repo), "approve", "--json", '{"event_id":"synthetic-check"}')
        self.assertIn("digest", err)
        self.assertIn("missing", err)
        self.assertIn("preview", err)


if __name__ == "__main__":
    unittest.main()
