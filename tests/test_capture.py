"""End to end on synthetic data: Claude Code hook events, the background worker and a fake claude executable
produce pending claude-code-hook candidates (design 3.3-3.9). No model is called; the pool is a temporary one."""
import io
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from neuron_hands import cli, hook, worker
import test_distill


ENV = {k: v for k, v in os.environ.items()
       if k not in {"CLAUDECODE", "CLAUDE_PROJECT_DIR", "NEURON_HANDS_WORKER", "NEURON_HANDS_DISTILLER"}}
SCOPE = "project:m1-demo"
CORRECTION = "以後 commit 訊息一律用英文"
# The stand-in distiller answers by job kind and appends each kind to CALLS; the texts never copy the transcript.
ANSWERS = {
    "stop": test_distill.candidate(),
    "handoff": test_distill.candidate(type="decision", slug="import-order", topic="imports",
                                      title="Sort imports before running the suite",
                                      body="Group standard library imports first so the import check stays quiet.",
                                      why="The import check failed on mixed groups.", applies="Python modules",
                                      excludes="generated code", evidence_note="The suite passed after sorting."),
    "correction": test_distill.candidate(type="preference", slug="commit-language", topic="commits",
                                         domains=[], title="Commit messages in English",
                                         body="Write every commit message in English.",
                                         why="The owner asked for it as a standing rule.", applies="all commits",
                                         excludes="", evidence_note="Stated by the owner.",
                                         basis="owner-decision"),
}
BODY = """
kind = next(line.split(":", 1)[1].strip() for line in stdin.splitlines() if line.startswith("Job kind:"))
with open(CALLS, "a", encoding="utf-8") as stream:
    stream.write(kind + "\\n")
answer = {"decision": "propose", "reason": "reusable", "candidates": [ANSWERS[kind]]}
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "",
                  "structured_output": answer, "total_cost_usd": 0.01, "usage": {"input_tokens": 9}}))
"""


class Clock:
    def __init__(self, start):
        self.t = start

    def now(self):
        return self.t

    def sleep(self, seconds):
        self.t += seconds


@unittest.skipUnless(os.name == "nt" and test_distill.LAUNCHER.is_file(), "needs Windows and pip's script launcher")
class CaptureTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo, self.demo, self.home = self.root / "pool", self.root / "claudex-m1" / "demo", self.root / "home"
        for folder in (self.demo, self.home / ".claude" / "spares", self.root / "bin"):
            folder.mkdir(parents=True)
        cli.dispatch("init", self.repo, {"actor": "owner", "channel": "owner-cli", "scopes": ["global"]}, {})
        self.calls = self.root / "calls.txt"
        body = f"CALLS = {str(self.calls)!r}\nANSWERS = {ANSWERS!r}\n" + BODY
        exe = test_distill.fake_claude(self.root / "bin", body, self.root / "capture.json")
        distiller = {"exe": str(exe), "sha256": test_distill.hashlib.sha256(exe.read_bytes()).hexdigest(),
                     "version": "2.1.322", "config_dir": str(self.root / "distiller" / "config"),
                     "workdir": str(self.root / "distiller" / "work"), "tmp": str(self.root / "distiller" / "tmp"),
                     "model": "claude-opus-5-5", "effort": "low", "max_budget_usd": 0.25, "timeout": 120}
        self.config = self.root / "hooks.json"
        self.config.write_text(json.dumps({
            "mode": "capture", "repo": str(self.repo), "git": "git", "state_dir": str(self.root / "hooks"),
            "runtime": str(self.root / "runtime"), "verified_version": "2.1.309",
            "allowlist": [{"root": str(self.demo), "scope": SCOPE}], "distiller": distiller, "budgets": {}}),
            encoding="utf-8")
        self.transcript = self.home / ".claude" / "projects" / "demo" / f"{test_distill.SESSION}.jsonl"
        self.transcript.parent.mkdir(parents=True)
        self.records = []
        self.env = dict(ENV, USERPROFILE=str(self.home), HOME=str(self.home), LOCALAPPDATA=str(self.root / "local"),
                        NEURON_HANDS_HOME=str(self.root / "neuron-hands-home"), CLAUDE_PROJECT_DIR=str(self.demo))
        for name, value in (("WATCHDOG", dict.fromkeys(hook.WATCHDOG, 60.0)),):
            patcher = patch.object(hook, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        # The hooks start the real worker detached; here it runs in this process so the test can wait for it.
        patcher = patch.object(worker, "spawn", return_value=True)
        self.spawn = patcher.start()
        self.addCleanup(patcher.stop)

    def add(self, *records):
        for record in records:
            record["cwd"] = str(self.demo)
        self.records += records
        self.transcript.write_bytes(test_distill.lines(self.records))

    def verified(self, pid, text):
        edit = test_distill.tool("Edit", {"file_path": str(self.demo / "export.py")}, pid)
        check = test_distill.tool("Bash", {"command": "python -m unittest"}, pid)
        return [test_distill.ask(text, pid), *edit, *check, test_distill.say("Done; the suite passes.")]

    def hook(self, event, session=test_distill.SESSION, **fields):
        payload = {"session_id": session, "transcript_path": str(self.transcript), "cwd": str(self.demo),
                   "hook_event_name": event, **fields}
        stdout = io.BytesIO()
        code = hook.main(["--config", str(self.config), "--event", event],
                         stdin=io.BytesIO(json.dumps(payload).encode("utf-8")), stdout=stdout, environ=self.env)
        self.assertEqual(code, 0)
        if event not in hook.SPEAKERS:
            self.assertEqual(stdout.getvalue(), b"")
        text = stdout.getvalue().decode("ascii")
        return json.loads(text)["hookSpecificOutput"]["additionalContext"] if text else ""

    def run_worker(self):
        clock = Clock(time.time() + 1000)  # every spooled event is due
        return worker.run(self.config, now=clock.now, sleep=clock.sleep)

    def pending(self):
        context = {"actor": "owner", "scopes": ["global", SCOPE]}
        return cli.dispatch("pending", self.repo, context, {})["candidates"]

    def captured(self):
        """Every hook candidate's record, applied or pending (decision E applies one unless a gate holds it)."""
        folder = self.repo / ".git" / "claudex" / "pool"
        return [self.stored(p.name[len("event-"):-len(".json")]) for p in sorted(folder.glob("event-cc-*.json"))]

    def stored(self, event):
        return json.loads((self.repo / ".git" / "claudex" / "pool" / f"event-{event}.json").read_text(encoding="utf-8"))

    def test_hook_events_become_candidates_and_a_resent_correction_adds_none(self):
        self.add(*self.verified("p1", "Please repair the export column"))
        self.assertEqual(self.hook("UserPromptSubmit", prompt="Please repair the export column", prompt_id="p1"), "")
        self.hook("Stop", stop_hook_active=False)
        self.add(test_distill.ask(CORRECTION, "p2"), test_distill.say("Understood."))
        notice = self.hook("UserPromptSubmit", prompt=CORRECTION, prompt_id="p2")
        self.assertIn(hook.NOTICE_LONG, notice)
        self.add(*self.verified("p3", "Now tidy the import groups"))
        self.hook("PreCompact", trigger="manual", custom_instructions="")
        self.assertTrue(self.spawn.called)
        self.assertEqual(self.run_worker(), "idle")
        self.assertEqual(sorted(self.calls.read_text(encoding="utf-8").split()), ["correction", "handoff", "stop"])
        rows = self.captured()
        self.assertEqual(len(rows), 3)
        # Decision E: each applied at once, or waits behind a review gate.
        self.assertTrue(all(r["status"] == "approved" or r.get("gates") for r in rows), rows)
        waiting = sum(r["status"] == "pending" for r in rows)
        self.assertEqual(len(self.pending()), waiting)
        stored = {r["entry"]["type"]: r for r in rows}
        self.assertEqual(set(stored), {"lesson", "decision", "preference"})
        for record in stored.values():
            self.assertTrue(record["event_id"].startswith("cc-"))
            # Owner decision A: captured candidates are global; the correction's event ID keeps the capture scope.
            self.assertEqual((record["channel"], record["entry"]["scope"]), ("claude-code-hook", "global"))
            self.assertEqual(record["entry"]["tags"], ["claude-code", "auto-capture"])
        self.assertIn(":done:", stored["lesson"]["entry"]["source_ref"])
        self.assertIn(":ho:", stored["decision"]["entry"]["source_ref"])
        self.assertTrue(stored["preference"]["entry"]["source_ref"].startswith("claude-code:correction:"))
        # The hook's ledger row and the worker's submission name the same session-independent event.
        state = Path(worker.load(self.config)["state"])
        [row] = [json.loads(p.read_text(encoding="utf-8")) for p in (state / "ledger").glob("*.json")]
        [fp] = [p.stem for p in (state / "ledger").glob("*.json")]
        self.assertEqual(row["state"], "candidate:" + hook.correction_event(SCOPE, fp))
        self.assertEqual(stored["preference"]["event_id"], hook.correction_event(SCOPE, fp))
        # A resend from another session is held by the ledger: no job, no distiller call, no candidate.
        other = "a1b2c3d4-0000-4000-8000-000000000001"
        notice = self.hook("UserPromptSubmit", session=other, prompt=CORRECTION, prompt_id="p9")
        self.assertIn(stored["preference"]["event_id"], notice)
        self.assertIn("不要自己送出", notice)
        self.assertEqual(list((state / "spool").glob("*/*.json")), [])
        self.assertEqual(self.run_worker(), "idle")
        self.assertEqual(len(self.calls.read_text(encoding="utf-8").split()), 3)
        self.assertEqual(len(self.captured()), 3)
        self.assertEqual(len(self.pending()), waiting)
        report = worker.hook_status(self.config)
        self.assertEqual(report["pending"], {"total": waiting, "claude-code-hook": waiting, "gated": waiting,
                                             "incomplete": 0, "apply_failed": 0})
        self.assertEqual(report["auto_applied"]["total"], 3 - waiting)
        # Trust levels: every capture that applied at once is provisional until confirmed or verified.
        self.assertEqual(report["trust"], {"provisional": 3 - waiting, "confirmed": 0, "verified": 0, "disputed": 0})
        self.assertEqual((report["work"]["blocked"], report["work"]["failures"], report["work"]["outbox"]), (None, 0, 0))
        self.assertEqual(report["ledger"], {"candidate": 1})
        self.assertEqual(report["unlisted_commits"], [])
        # Nothing the distiller saw stays behind in its temporary or config folders.
        self.assertEqual(list((self.root / "distiller" / "tmp").iterdir()), [])
        self.assertFalse((self.root / "distiller" / "config" / "projects").exists())
        self.assertEqual(report["work"].get("leaks"), None)


if __name__ == "__main__":
    unittest.main()
