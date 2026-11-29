import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from claudex import repository, worker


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


def hook_args(event="cc-" + "1" * 40, **changes):
    entry = dict(id="export-check-111111", topic="export", type="lesson", scope="project:m1-demo",
                 title="Verify exports before reporting", body="Run the export check, then report.",
                 why="A missing column shipped once.", source_ref="claude-code:3f2a1b2c1d2e:done:abcdef12",
                 applies="CSV exports", excludes="drafts", evidence="Claude Code 2.1.309 stop window",
                 source_kind="joint", tags=["claude-code", "auto-capture"], links=[])
    return {"event_id": event, "entry": dict(entry, **changes), "intent": "candidate", "ambiguous": False}


class PoolBase(Base):
    def setUp(self):
        super().setUp()
        repository.dispatch("init", self.root / "pool", {"actor": "owner", "scopes": ["global"]}, {})
        self.repo = self.root / "pool"
        self.box = self.repo / ".git" / "claudex" / "hooks" / "outbox"

    def record(self, event):
        return json.loads((self.repo / ".git" / "claudex" / "pool" / f"event-{event}.json").read_text("utf-8"))


class OutboxTest(PoolBase):
    def test_submit_proposes_once_and_replays_from_the_record(self):
        args = hook_args()
        path = worker.enqueue(self.config, args, "project:m1-demo", now=100.0, ledger="f" * 64)
        self.assertEqual(path, self.box / f"{args['event_id']}.json")
        self.assertEqual(worker.submit(self.config, path, now=100.0)[0], "done")
        self.assertFalse(path.exists())
        self.assertEqual(self.record(args["event_id"])["channel"], "claude-code-hook")
        self.assertEqual(json.loads((self.state / "ledger" / ("f" * 64 + ".json")).read_text("utf-8"))["status"],
                         "candidate:" + args["event_id"])
        again = worker.enqueue(self.config, args, "project:m1-demo", now=200.0)
        with patch.object(worker.cli, "dispatch") as dispatch:
            result = worker.submit(self.config, again, now=200.0)
        dispatch.assert_not_called()
        self.assertEqual(result, ("done", {"event_id": args["event_id"], "id": "export-check-111111", "status": "pending"}))
        self.assertFalse(again.exists())

    def test_conflicting_records_become_text_free_dead_letters(self):
        args = hook_args()
        worker.submit(self.config, worker.enqueue(self.config, args, "project:m1-demo", now=1.0), now=1.0)
        changed = hook_args(title="A different secret title")
        path = worker.enqueue(self.config, changed, "project:m1-demo", now=2.0, ledger="e" * 64)
        self.assertEqual(worker.submit(self.config, path, now=2.0), ("dead", "event-conflict"))
        self.assertFalse(path.exists())
        letter = (self.state / "dead" / f"{args['event_id']}.json").read_text("utf-8")
        self.assertEqual(json.loads(letter), {"event_id": args["event_id"], "stage": "propose", "error": "event-conflict",
                                              "attempts": 0, "at": 2.0})
        self.assertNotIn("secret", letter)
        self.assertEqual(json.loads((self.state / "ledger" / ("e" * 64 + ".json")).read_text("utf-8"))["status"], "failed")
        path = worker.enqueue(self.config, args, "global", now=3.0)
        self.assertEqual(worker.submit(self.config, path, now=3.0), ("dead", "event-conflict"))

    def test_propose_stage_retries_back_off_without_the_model(self):
        path = worker.enqueue(self.config, hook_args(), "project:m1-demo", now=0.0)
        busy = ValueError("another operation holds the memory lock; retry")
        clock = 0.0
        with patch.object(worker.cli, "dispatch", side_effect=busy):
            for delay in worker.BACKOFF:
                self.assertEqual(worker.submit(self.config, path, now=clock), ("retry", None))
                row = json.loads(path.read_text("utf-8"))
                self.assertEqual(row["next"], clock + delay)
                clock = row["next"]
            self.assertEqual(worker.submit(self.config, path, now=clock), ("dead", "retries-exhausted"))
        self.assertFalse(path.exists())
        self.assertEqual(worker.BACKOFF, (60, 300, 1800, 7200, 43200))
        path = worker.enqueue(self.config, hook_args("cc-" + "2" * 40), "project:m1-demo", now=0.0)
        with patch.object(worker.cli, "dispatch", side_effect=OSError("disk")):
            self.assertEqual(worker.submit(self.config, path, now=10.0), ("retry", None))
            self.assertEqual(worker.submit(self.config, path, now=48 * 3600.0), ("dead", "retries-exhausted"))

    def test_validation_errors_dead_letter_and_missing_pool_blocks(self):
        path = worker.enqueue(self.config, hook_args("cc-" + "3" * 40, type="nonsense"), "project:m1-demo", now=5.0)
        self.assertEqual(worker.submit(self.config, path, now=5.0), ("dead", "validation"))
        letter = json.loads((self.state / "dead" / ("cc-" + "3" * 40 + ".json")).read_text("utf-8"))
        self.assertEqual(letter["detail"], "unknown memory type")
        path = worker.enqueue(self.config, hook_args("cc-" + "4" * 40), "project:m1-demo", now=5.0)
        (self.repo / ".claudex-memory").rename(self.repo / "moved")
        self.assertEqual(worker.submit(self.config, path, now=5.0), ("blocked", "pool-unavailable"))
        self.assertTrue(path.exists())

    def test_replay_submits_only_due_files(self):
        due = worker.enqueue(self.config, hook_args("cc-" + "5" * 40), "project:m1-demo", now=0.0)
        later = worker.enqueue(self.config, hook_args("cc-" + "6" * 40, id="other-666666"), "project:m1-demo", now=0.0)
        row = json.loads(later.read_text("utf-8"))
        worker._write(later, dict(row, next=500.0))
        self.assertEqual([r[0] for r in worker.replay(self.config, now=100.0)], ["done"])
        self.assertFalse(due.exists())
        self.assertTrue(later.exists())
        self.assertEqual(worker.next_outbox(self.config), 500.0)


if __name__ == "__main__":
    unittest.main()
