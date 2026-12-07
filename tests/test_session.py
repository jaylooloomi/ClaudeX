"""Allowlist membership and per-call project resolution with synthetic folders, records and process tables."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from neuron_hands import session


PRODUCT = Path(__file__).resolve().parents[1]
ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
OPENED = []  # Audit hooks stay installed for the whole run, so this list switches the recording on and off.


def _audit(event, args):
    if OPENED and event == "open" and isinstance(args[0], (str, os.PathLike)):
        OPENED[-1].append(os.fspath(args[0]))


sys.addaudithook(_audit)


class AllowlistTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="neuron-hands-session-")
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

    def test_hooks_worker_and_distiller_share_this_rule(self):
        from neuron_hands import distill, hook, worker
        self.assertIs(hook._within, session.within)
        self.assertIs(distill.inside, session.within)
        inner = self.demo / "src"
        config = {"allowlist": [{"root": str(self.demo), "scope": "project:m1-demo"},
                                {"root": str(inner), "scope": "project:m1-inner"}]}
        for path, scope in ((inner / "a.py", "project:m1-inner"), (self.demo / "b.py", "project:m1-demo")):
            self.assertEqual(hook._allowed(config, str(path))["scope"], scope)
            self.assertEqual(worker._allowed(config, str(path))["scope"], scope)
        for path in (None, "", "demo", str(self.base / "claudex-m1" / "demo2")):
            self.assertIsNone(hook._allowed(config, path))
            self.assertIsNone(worker._allowed(config, path))

    def test_hooks_and_workers_share_the_spares_rule(self):
        from neuron_hands import hook
        home = self.base / "home"
        spares = str(home / ".claude" / "spares")
        self.assertEqual(session.spares_dir(home), spares)
        self.assertEqual(session.spares_dir(environ={"USERPROFILE": str(home)}), spares)
        self.assertEqual(session.spares_dir(environ={"HOME": str(home)}), spares)
        environ = {"USERPROFILE": str(home), "CLAUDE_PROJECT_DIR": spares + "/spare-k9IhQg"}
        self.assertEqual(hook._project({"cwd": str(self.demo)}, environ), str(self.demo))
        self.assertFalse(hasattr(hook, "_spares"))


class ProjectTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="neuron-hands-project-")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.home = self.base / "home"
        self.sessions = self.home / ".claude" / "sessions"
        self.spare = self.home / ".claude" / "spares" / "spare-k9IhQg"
        self.demo, self.other = self.base / "demo", self.base / "other"
        for folder in (self.sessions, self.spare, self.demo / "src", self.other):
            folder.mkdir(parents=True)
        # This MCP server (500) <- venv redirector (400) <- Claude Code (300) <- Claude Desktop (200).
        self.table = {500: (400, "python.exe", 1300), 400: (300, "Python.exe", 1200),
                      300: (200, "claude.exe", 1100), 200: (100, "claude.exe", 1000)}

    def record(self, pid, cwd, session_id, proc_start):
        data = {"pid": pid, "sessionId": session_id, "cwd": str(cwd), "startedAt": 1795936408384,
                "procStart": str(proc_start), "kind": "interactive", "entrypoint": "claude-desktop"}
        (self.sessions / f"{pid}.json").write_text(json.dumps(data), encoding="utf-8")
        (self.sessions / f"{pid}.{'5e' * 32}.key").write_text("synthetic key material", encoding="utf-8")

    def resolve(self, env, table=None):
        return session.project_dir(env, sessions=self.sessions, home=self.home,
                                   processes=(self.table if table is None else table).get, pid=500)

    def real(self, path):
        return os.path.normcase(os.path.realpath(path))

    def test_session_id_selects_the_record_and_key_files_stay_closed(self):
        self.record(300, self.demo, "s-demo", 1100)
        self.record(301, self.other, "s-other", 1101)
        (self.sessions / "302.json").write_text("{", encoding="utf-8")
        (self.sessions / "303.json").write_text("[]", encoding="utf-8")
        OPENED.append([])
        try:
            found = self.resolve({"CLAUDE_CODE_SESSION_ID": "s-other", "CLAUDE_PROJECT_DIR": str(self.demo)})
        finally:
            opened = OPENED.pop()
        self.assertEqual(found, (self.real(self.other), "session"))
        self.assertTrue([path for path in opened if path.endswith("301.json")])
        self.assertEqual([path for path in opened if path.endswith(".key")], [])

    def test_ancestor_walk_passes_redirectors_and_rejects_reused_pids(self):
        self.record(300, self.demo, "s-demo", 1100)
        expected = (self.real(self.demo), "ancestor")
        self.assertEqual(self.resolve({}), expected)
        self.assertEqual(self.resolve({"CLAUDE_CODE_SESSION_ID": "s-unknown"}), expected)
        # Ancestors without a record (a shell, node) are walked past until one owns a matching record.
        shells = {500: (450, "python.exe", 1300), 450: (440, "node.exe", 1250), 440: (400, "bash.exe", 1240),
                  400: (300, "cmd.exe", 1200), 300: (200, "claude.exe", 1100), 200: (100, "claude.exe", 1000)}
        self.assertEqual(self.resolve({}, shells), expected)
        broken = {
            "a reused PID above a shell": {**shells, 300: (200, "claude.exe", 1230)},
            "the record sits beyond MAX_HOPS": {**{1000 + hop: (1001 + hop, "bash.exe", 2000 - hop)
                                                   for hop in range(session.MAX_HOPS + 1)},
                                                500: (1000, "python.exe", 2100),
                                                1000 + session.MAX_HOPS + 1: (300, "cmd.exe", 1500),
                                                300: (200, "claude.exe", 1100)},
            "parent PID reused after the server started": {**self.table, 300: (200, "claude.exe", 1400)},
            "unknown start time": {**self.table, 300: (200, "claude.exe", None)},
            "parent gone": {pid: row for pid, row in self.table.items() if pid != 300},
            "loop": {500: (400, "python.exe", 1300), 400: (500, "python.exe", 1200)},
        }
        for label, table in broken.items():
            self.assertEqual(self.resolve({}, table), (None, None), label)
        self.record(300, self.demo, "s-demo", 1099)  # Same PID, another process start: a stale record.
        self.assertEqual(self.resolve({}, shells), (None, None), "no ancestor has a record")
        self.assertEqual(self.resolve({}), (None, None))

    def test_current_id_takes_the_variable_else_the_ancestor_record_never_another_session(self):
        # Owner decision E: decide reads the choices of this session only.
        def current(env, table=None):
            return session.current_id(env, sessions=self.sessions, home=self.home,
                                      processes=(self.table if table is None else table).get, pid=500)

        self.assertEqual(current({"CLAUDE_CODE_SESSION_ID": "s-env"}), "s-env")
        self.assertIsNone(current({}))
        self.record(301, self.other, "s-other", 1101)  # another live session, not an ancestor
        self.assertIsNone(current({}))
        self.record(300, self.demo, "s-demo", 1100)
        self.assertEqual(current({}), "s-demo")
        self.assertEqual(current({"CLAUDE_CODE_SESSION_ID": ""}), "s-demo")
        self.assertIsNone(current({}, {pid: row for pid, row in self.table.items() if pid != 300}))

    def test_project_dir_comes_last_and_spares_stay_unresolved(self):
        self.assertEqual(self.resolve({"CLAUDE_PROJECT_DIR": str(self.demo / "src")}),
                         (self.real(self.demo / "src"), "project-dir"))
        for value in ("demo", "", str(self.demo) + "\0"):
            self.assertEqual(self.resolve({"CLAUDE_PROJECT_DIR": value}), (None, None), repr(value))
        self.assertEqual(self.resolve({"CLAUDE_PROJECT_DIR": str(self.spare)}), (None, "project-dir"))
        # The first source holding a record decides: a spare folder there is unresolved, with no fallback.
        self.record(300, self.spare, "s-spare", 1100)
        self.assertEqual(self.resolve({"CLAUDE_CODE_SESSION_ID": "s-spare", "CLAUDE_PROJECT_DIR": str(self.demo)}),
                         (None, "session"))
        self.assertEqual(self.resolve({"CLAUDE_PROJECT_DIR": str(self.demo)}), (None, "ancestor"))
        # Two records claim one session ID with different folders: the ancestor walk settles it.
        self.record(300, self.demo, "s-twice", 1100)
        self.record(301, self.other, "s-twice", 1101)
        self.assertEqual(self.resolve({"CLAUDE_CODE_SESSION_ID": "s-twice"}), (self.real(self.demo), "ancestor"))

    def test_visible_scopes_follow_the_allowlist(self):
        allowlist = [{"root": str(self.demo), "scope": "project:m1-demo"}]

        def visible(env):
            return session.visible_scopes(allowlist, env, sessions=self.sessions, home=self.home,
                                          processes={}.get, pid=500)

        self.assertEqual(visible({"CLAUDE_PROJECT_DIR": str(self.demo / "src")}), ["global", "project:m1-demo"])
        for env in ({"CLAUDE_PROJECT_DIR": str(self.other)}, {"CLAUDE_PROJECT_DIR": str(self.spare)}, {}):
            # Owner decision D: any other folder, a spare or an unresolved one reads global only.
            self.assertEqual(visible(env), ["global"], env)

    @unittest.skipUnless(os.name == "nt", "Toolhelp32 snapshots are a Windows API")
    def test_windows_snapshot_walks_real_ancestors(self):
        lookup = session._processes()
        me = lookup(os.getpid())
        self.assertEqual(me[0], os.getppid())
        self.assertIsInstance(me[2], int)
        # The runner and its child are python.exe, so the first other live ancestor stands in for Claude Code.
        pid, row = os.getpid(), me
        while row[1].lower() in session.REDIRECTORS:
            parent = lookup(row[0])
            if not parent or parent[2] is None or parent[2] > row[2]:
                self.skipTest("no live non-Python ancestor to stand in for Claude Code")
            pid, row = row[0], parent
        self.record(pid, self.demo, "s-real", row[2])
        probe = ("import json,sys; sys.path.insert(0, sys.argv[1]); from neuron_hands import session; "
                 "print(json.dumps(session.project_dir({}, sessions=sys.argv[2], home=sys.argv[3])))")
        run = subprocess.run([sys.executable, "-I", "-c", probe, str(PRODUCT), str(self.sessions), str(self.home)],
                             cwd=self.base, env=ENV, capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), [self.real(self.demo), "ancestor"])


if __name__ == "__main__":
    unittest.main()
