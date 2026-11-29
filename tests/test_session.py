"""Allowlist membership and per-call project resolution with synthetic folders, records and process tables."""
import os
from pathlib import Path
import tempfile
import unittest

from claudex import session


class AllowlistTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="claudex-session-")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.demo = self.base / "claudex-m1" / "demo"
        (self.demo / "src").mkdir(parents=True)

    def test_membership_uses_real_paths_never_string_prefixes(self):
        demo = str(self.demo)
        inside = [demo, demo + os.sep, str(self.demo / "src"), str(self.demo / "src" / "missing.txt"),
                  str(self.demo / "src" / "..")]
        if os.name == "nt":
            inside += [demo.upper(), demo.replace("\\", "/")]
        for path in inside:
            self.assertTrue(session.within(path, demo), path)
            self.assertTrue(session.within(Path(path), Path(demo)), path)
        other_drive = "Z:\\claudex-m1\\demo" if os.name == "nt" else "/elsewhere/claudex-m1/demo"
        for path in (demo + "2", str(self.base / "claudex-m1-demo"), str(self.base / "claudex-m1"),
                     "demo", "", other_drive, demo + "\0"):
            self.assertFalse(session.within(path, demo), repr(path))
        self.assertFalse(session.within(demo, "demo"))

    @unittest.skipUnless(os.name == "nt", "junctions are a Windows feature")
    def test_membership_follows_junctions_to_the_real_folder(self):
        import _winapi
        elsewhere = self.base / "elsewhere"
        elsewhere.mkdir()
        door, exit_ = self.base / "door", self.demo / "exit"
        _winapi.CreateJunction(str(self.demo), str(door))
        _winapi.CreateJunction(str(elsewhere), str(exit_))
        self.assertTrue(session.within(str(door / "src"), str(self.demo)))
        self.assertFalse(session.within(str(exit_ / "notes.md"), str(self.demo)))
        self.assertTrue(session.within(str(exit_), str(elsewhere)))

    def test_allowlist_picks_the_deepest_root_and_its_scopes(self):
        inner = self.demo / "src"
        allowlist = [{"root": str(self.demo), "scope": "project:m1-demo"},
                     {"root": str(inner), "scope": "project:m1-inner"}]
        for order in (allowlist, allowlist[::-1]):
            self.assertEqual(session.allowed(str(inner / "a.py"), order)["scope"], "project:m1-inner")
            self.assertEqual(session.allowed(str(self.demo / "b.py"), order)["scope"], "project:m1-demo")
            self.assertIsNone(session.allowed(str(self.base / "claudex-m1" / "demo2"), order))
        self.assertIsNone(session.allowed(str(self.demo), []))
        self.assertEqual(session.scopes(allowlist[0]), ["global", "project:m1-demo"])


if __name__ == "__main__":
    unittest.main()
