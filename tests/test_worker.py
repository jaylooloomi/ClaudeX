import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from claudex import worker


ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}


class Base(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / "state"
        self.config_path = self.root / "hooks.json"
        self.config = {"mode": "capture", "repo": str(self.root / "pool"), "state": str(self.state),
                       "runtime": str(self.root / "runtime"),
                       "allowlist": [{"root": str(self.root / "demo"), "scope": "project:m1-demo"}]}
        self.write_config()

    def write_config(self, **changes):
        self.config.update(changes)
        self.config_path.write_text(json.dumps(self.config), encoding="utf-8")


class SpawnTest(Base):
    def test_environment_keeps_only_the_allowlist(self):
        source = {"SystemRoot": "C:/Windows", "Path": "C:/bin", "TEMP": "C:/t", "USERPROFILE": "C:/Users/u",
                  "https_proxy": "http://proxy:8080", "CLAUDECODE": "1", "CLAUDE_CODE_ENTRYPOINT": "cli",
                  "ANTHROPIC_BASE_URL": "http://x", "GITHUB_TOKEN": "t", "PYTHONPATH": "C:/evil"}
        self.assertEqual(worker.environment(source),
                         {"SystemRoot": "C:/Windows", "PATH": "C:/bin", "TEMP": "C:/t", "USERPROFILE": "C:/Users/u",
                          "HTTPS_PROXY": "http://proxy:8080", "CLAUDEX_WORKER": "1"})
        self.assertEqual(set(worker.KEEP), {"SystemRoot", "windir", "ComSpec", "PATH", "PATHEXT", "TEMP", "TMP",
                                            "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA",
                                            "ProgramData", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "OS",
                                            "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY"})
        self.assertNotIn("CLAUDECODE", worker.environment())

    def test_spawn_starts_a_detached_windowless_pythonw(self):
        with patch.object(worker.subprocess, "Popen") as popen:
            self.assertTrue(worker.spawn(self.config_path))
        (args,), options = popen.call_args
        self.assertEqual(args, [str(self.root / "runtime" / "Scripts" / "pythonw.exe"), "-I", "-X", "utf8",
                                "-m", "claudex.worker", "--config", str(self.config_path)])
        self.assertEqual(options["creationflags"], 0x00000008 | 0x00000200)
        self.assertEqual((options["stdin"], options["stdout"], options["stderr"]), (subprocess.DEVNULL,) * 3)
        self.assertEqual(Path(options["cwd"]), self.state)
        self.assertEqual(options["env"]["CLAUDEX_WORKER"], "1")
        self.assertNotIn("CLAUDECODE", options["env"])
        self.assertTrue(self.state.is_dir())
        with patch.object(worker.subprocess, "Popen", side_effect=OSError("missing")):
            self.assertFalse(worker.spawn(self.config_path))
        self.config_path.write_text("{broken", encoding="utf-8")
        self.assertFalse(worker.spawn(self.config_path))


class LockTest(Base):
    def test_singleton_lock_and_stuck_report(self):
        self.assertEqual(worker.status(self.config, now=1000.0)["worker"], "idle")
        with worker.singleton(self.state, now=lambda: 1000.0) as mine:
            self.assertTrue(mine)
            info = json.loads((self.state / "worker.json").read_text(encoding="utf-8"))
            self.assertEqual(info, {"pid": os.getpid(), "started": 1000.0})
            with worker.singleton(self.state) as other:
                self.assertFalse(other)
            self.assertTrue(worker.running(self.state))
            with patch.object(worker.subprocess, "Popen") as popen:
                self.assertFalse(worker.spawn(self.config_path))
            popen.assert_not_called()
            self.assertEqual(worker.status(self.config, now=1000.0 + 899)["worker"], "running")
            self.assertEqual(worker.status(self.config, now=1000.0 + 901)["worker"], "worker-stuck")
        self.assertFalse((self.state / "worker.json").exists())
        self.assertFalse(worker.running(self.state))
        self.assertEqual(worker.STUCK, 15 * 60)


class ClaimTest(Base):
    def spool(self, key, *names):
        folder = self.state / "spool" / key
        folder.mkdir(parents=True, exist_ok=True)
        for name in names:
            (folder / name).write_text("{}", encoding="utf-8")
        return folder

    def test_claim_renames_the_session_folder_and_release_returns_the_rest(self):
        self.spool("s1", "a.json", "b.json")
        self.assertIsNone(worker.claim(self.state, "missing"))
        work = worker.claim(self.state, "s1")
        self.assertEqual(work, self.state / "work" / f"s1.{os.getpid()}")
        self.assertEqual(sorted(p.name for p in work.iterdir()), ["a.json", "b.json"])
        self.assertFalse((self.state / "spool" / "s1").exists())
        self.spool("s1", "c.json")
        worker.release(self.state, "s1", work, keep={"b.json"})
        self.assertEqual(sorted(p.name for p in (self.state / "spool" / "s1").iterdir()), ["b.json", "c.json"])
        self.assertFalse(work.exists())
        with self.assertRaisesRegex(ValueError, "session key"):
            worker.claim(self.state, "../x")

    @unittest.skipUnless(os.name == "nt", "Windows sharing violations")
    def test_claim_retries_sharing_violations(self):
        folder = self.spool("s2", "a.json")
        stream = open(folder / "a.json", "rb")
        self.addCleanup(stream.close)
        self.assertIsNone(worker.claim(self.state, "s2", wait=0.2))
        self.assertTrue(folder.exists())
        timer = threading.Timer(0.4, stream.close)
        timer.start()
        self.addCleanup(timer.cancel)
        started = time.monotonic()
        work = worker.claim(self.state, "s2", wait=10)
        self.assertGreaterEqual(time.monotonic() - started, 0.3)
        self.assertTrue((work / "a.json").is_file())


if __name__ == "__main__":
    unittest.main()
