import json
import os
from pathlib import Path
import subprocess
import tempfile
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


if __name__ == "__main__":
    unittest.main()
