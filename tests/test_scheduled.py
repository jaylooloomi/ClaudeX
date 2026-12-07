"""Scheduled distillation (owner decision 2026-11-30): the worker parks gated jobs in a text-free queue, and a
Claude app scheduled task takes them with distill-next and answers with distill-submit. No model is called."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

from neuron_hands import distill, repository, worker
import test_distill
from test_worker import Distiller, SessionBase, output


PRODUCT = Path(__file__).resolve().parents[1]
# Words of the synthetic transcript; none of them may reach the queue, the receipts or hook-status.
WORDS = ("Fix the export", "Fixed and tested", "export.py", "python -m unittest", "decided to keep CSV",
         "CSV stays", "commit 訊息一律用英文")


class ScheduledBase(SessionBase):
    def setUp(self):
        super().setUp()
        self.write_config(distiller={"mode": "scheduled"})

    def queue(self):
        return sorted((self.state / "queue").glob("*.json"))

    def pending(self):
        return worker.cli.dispatch("pending", self.repo, {"actor": "owner", "scopes": ["global", "project:m1-demo"]},
                                   {})["candidates"]

    def status(self):
        return json.loads((self.state / "status.json").read_text("utf-8"))

    def assert_text_free(self, *folders):
        for folder in folders:
            for path in Path(folder).rglob("*.json"):
                data = path.read_text("utf-8")
                for word in WORDS:
                    self.assertNotIn(word, data, path)

    def park_stop(self, pid="p1", at=100.0):
        size = self.add(*self.verified(pid))
        self.event("stop", at, size, prompt_id=pid)
        fake = Distiller()
        self.assertEqual(self.run_jobs(at + 100.0, fake), (set(), None))
        self.assertEqual(fake.prompts, [])  # no claude is started in scheduled mode
        return size


class ParkTest(ScheduledBase):
    def test_scheduled_mode_parks_a_text_free_job_instead_of_calling_claude(self):
        size = self.park_stop()
        (path,) = self.queue()
        record = json.loads(path.read_text("utf-8"))
        self.assertEqual(path.stem, record["job"])
        self.assertEqual((record["kind"], record["session"], record["scope"], record["gate"]),
                         ("stop", "s1", "project:m1-demo", "g1"))
        self.assertNotIn("version", record)  # the pool is read when distill-next runs, as claude -p read it at call time
        self.assertEqual(record["cursor"], {"stop": 0, "handoff": 0, "distilled": []})
        self.assertEqual(record["events"][0]["transcript"], str(self.transcript))
        self.assertEqual(record["expires"], record["queued_at"] + worker.QUEUE_TTL)
        # Design 3.11: pointers and metadata only, never transcript text at rest.
        self.assert_text_free(self.state)
        # The window counts as handled, so the same turns are never parked twice; one call is budgeted.
        self.assertEqual((self.cursor()["stop"], self.cursor()["distilled"]), (size, ["p1"]))
        self.event("stop", 300.0, size, prompt_id="p1")
        self.run_jobs(400.0, Distiller())
        self.assertEqual(len(self.queue()), 1)
        budget = json.loads(next((self.state / "budget").glob("*.json")).read_text("utf-8"))
        self.assertEqual(budget["calls"], 1)
        self.assertEqual(self.pending(), [])

    def test_hook_status_shows_the_queue_and_needs_no_login(self):
        self.park_stop(at=100.0)
        report = worker.hook_status(self.config_path, now=1300.0)
        self.assertEqual(report["distiller"], {"mode": "scheduled", "login": "not-needed"})
        self.assertEqual(report["work"]["queue"], {"count": 1, "oldest_age": 1100.0})
        self.assert_text_free(self.state)
        self.assertEqual(worker.status(dict(self.config, state=str(self.root / "empty")))["queue"],
                         {"count": 0, "oldest_age": None})

    def test_corrections_park_with_their_ledger_row_queued(self):
        self.add(test_distill.ask("以後 commit 訊息一律用英文", "p2"))
        self.event("correction", 0.0, None, prompt_id="p2", fingerprint="a" * 64)
        self.assertEqual(self.run_jobs(200.0, Distiller()), (set(), None))
        ledger = json.loads((self.state / "ledger" / ("a" * 64 + ".json")).read_text("utf-8"))
        self.assertEqual(ledger["state"], "queued")
        (path,) = self.queue()
        job = path.stem
        answer = {"decision": "propose", "reason": "r",
                  "candidates": [test_distill.candidate(type="preference", slug="commit-language")]}
        result = worker.distill_submit(self.config, job, answer, now=300.0)
        self.assertEqual(result["status"], "submitted")
        ledger = json.loads((self.state / "ledger" / ("a" * 64 + ".json")).read_text("utf-8"))
        self.assertEqual(ledger["state"], "candidate:" + result["candidates"][0])
        # Decision E: the correction applied at once.
        self.assertEqual(self.record(result["candidates"][0])["status"], "approved")


class NextTest(ScheduledBase):
    def test_distill_next_prints_the_prompt_the_old_distiller_received(self):
        self.park_stop()
        served = worker.distill_next(self.config, config_path=self.config_path, now=300.0)
        self.assertEqual([j["kind"] for j in served["jobs"]], ["stop"])
        self.assertEqual((served["system"], served["schema"]), (distill.SYSTEM, distill.SCHEMA))
        self.assertIn("distill-submit", served["instructions"])
        self.assertIn("distill-submit --file -", served["submit"])
        self.assertEqual(served["remaining"], 0)
        # The same window through the claude -p path: reset the cursor and let a fake distiller record its stdin.
        (self.state / "cursors" / "s1.json").unlink()
        self.write_config(distiller={"exe": "unused"})
        self.event("stop", 100.0, self.transcript.stat().st_size, prompt_id="p1")
        fake = Distiller(output())
        self.run_jobs(200.0, fake)
        self.assertEqual(served["jobs"][0]["prompt"], fake.prompts[0])
        self.assertIn("[owner] Fix the export", served["jobs"][0]["prompt"])
        # Serving does not consume the job; the excerpt went only to the caller, not to disk.
        self.assertEqual(len(self.queue()), 1)
        self.assert_text_free(self.state)

    def test_oldest_jobs_come_first_within_the_limit(self):
        self.park_stop("p1", at=100.0)
        self.park_stop("p2", at=1000.0)
        first = worker.distill_next(self.config, limit=1, config_path=self.config_path, now=2000.0)
        self.assertEqual((len(first["jobs"]), first["remaining"]), (1, 1))
        records = {json.loads(p.read_text("utf-8"))["job"]: json.loads(p.read_text("utf-8")) for p in self.queue()}
        self.assertEqual(records[first["jobs"][0]["job"]]["queued_at"], 200.0)
        both = worker.distill_next(self.config, config_path=self.config_path, now=2000.0)
        self.assertEqual(([records[j["job"]]["queued_at"] for j in both["jobs"]], both["remaining"]), ([200.0, 1100.0], 0))

    def test_allowlist_compaction_and_expiry_are_checked_again_at_run_time(self):
        self.park_stop()
        self.write_config(allowlist=[{"root": str(self.root / "other"), "scope": "project:m1-demo"}])
        served = worker.distill_next(self.config, config_path=self.config_path, now=300.0)
        self.assertEqual((served["jobs"], [d["code"] for d in served["dropped"]]), ([], ["outside-allowlist"]))
        self.assertEqual(self.queue(), [])
        self.write_config(allowlist=[{"root": str(self.demo), "scope": "project:m1-demo"}])
        # A handoff whose transcript prefix compaction rewrote after it was parked.
        size = self.add(test_distill.ask("We decided to keep CSV instead of XLSX", "p3"),
                        *test_distill.tool("Read", {"file_path": "a"}, "p3"),
                        *test_distill.tool("Grep", {"pattern": "csv"}, "p3"), test_distill.say("Decision: CSV stays."))
        prefix = hashlib.sha256(self.transcript.read_bytes()[:size]).hexdigest()
        self.event("precompact", 400.0, size, trigger="manual", prefix_sha256=prefix)
        self.run_jobs(400.0, Distiller())
        self.assertEqual(len(self.queue()), 1)
        self.records[0]["message"]["content"] = "Rewritten by compaction"
        self.transcript.write_bytes(test_distill.lines(self.records))
        served = worker.distill_next(self.config, config_path=self.config_path, now=500.0)
        self.assertEqual([d["code"] for d in served["dropped"]], ["compact-rewrote"])
        self.assertEqual(self.status()["blocked_captures"], {"compact-rewrote": 1})
        # A queued job that waited past QUEUE_TTL expires as a text-free dead letter; its correction row fails.
        self.add(test_distill.ask("以後 commit 訊息一律用英文", "p4"))
        self.event("correction", 600.0, None, prompt_id="p4", fingerprint="e" * 64)
        self.run_jobs(800.0, Distiller())
        served = worker.distill_next(self.config, config_path=self.config_path, now=800.0 + worker.QUEUE_TTL)
        self.assertEqual([d["code"] for d in served["dropped"]], ["expired"])
        letters = [json.loads(p.read_text("utf-8")) for p in (self.state / "dead").glob("*.json")]
        self.assertEqual([(l["stage"], l["error"]) for l in letters], [("queue", "expired")])
        ledger = json.loads((self.state / "ledger" / ("e" * 64 + ".json")).read_text("utf-8"))
        self.assertEqual(ledger["state"], "failed")
        self.assertEqual(self.queue(), [])
        self.assert_text_free(self.state)


class SubmitTest(ScheduledBase):
    def test_a_valid_answer_becomes_one_hook_candidate_once(self):
        self.park_stop()
        (path,) = self.queue()
        job = path.stem
        answer = {"decision": "propose", "reason": "r", "candidates": [test_distill.candidate()]}
        result = worker.distill_submit(self.config, job, answer, now=300.0)
        self.assertEqual((result["status"], result["rejected"]), ("submitted", []))
        self.assertNotIn("push", result)  # no approved remote: the commit stays local-only
        (event,) = result["candidates"]
        self.assertTrue(event.startswith("cc-"))
        # Decision E: the candidate hits no review gate, so it applied at once in its own commit.
        self.assertEqual(self.pending(), [])
        stored = self.record(event)
        self.assertEqual((stored["channel"], stored["entry"]["scope"], stored["status"]),
                         ("claude-code-hook", "global", "approved"))
        self.assertTrue(stored["entry"]["source_ref"].startswith("claude-code:3f2a1b2c1d2e:done:"))
        self.assertEqual(self.queue(), [])
        self.assertEqual(list(self.box.glob("*.json")), [])
        self.assertEqual(self.cursor()["submitted"], [[stored["entry"]["id"], stored["entry"]["title"]]])
        budget = json.loads(next((self.state / "budget").glob("*.json")).read_text("utf-8"))
        self.assertEqual(budget, {"calls": 1, "candidates": {"project:m1-demo": 1}})
        # The event ID is the one the claude -p path gives the same window and answer.
        self.assertEqual(event, distill.event_id({"kind": "stop", "session_id": test_distill.SESSION,
                                                  "first": self.records[0]["uuid"],
                                                  "last": self.records[-1]["uuid"]}, 0, "project:m1-demo"))
        again = worker.distill_submit(self.config, job, answer, now=400.0)
        self.assertEqual((again["repeat"], again["candidates"]), (True, [event]))
        self.assertEqual(self.pending(), [])
        self.assertEqual([r["event_id"] for r in repository.commit_log(self.repo) if r["kind"] == "auto-apply"], [event])
        self.assert_text_free(self.state)

    def test_a_submitted_answer_is_pushed_after_the_propose(self):
        # Decision E: distill-submit pushes what it applied, after the propose released the pool lock.
        remote = str(self.root / "remote.git")
        repository.git(self.root, "init", "--bare", "-b", "main", remote)
        preview = repository.dispatch("remote-preview", self.repo, {"actor": "owner"}, {"remote": remote})
        repository.dispatch("remote-set", self.repo, {"actor": "owner"}, dict(preview, private_confirmed=True))
        self.park_stop()
        (path,) = self.queue()
        answer = {"decision": "propose", "reason": "r", "candidates": [test_distill.candidate()]}
        result = worker.distill_submit(self.config, path.stem, answer, now=300.0)
        self.assertEqual((result["status"], result["push"]), ("submitted", "synchronized"))
        self.assertEqual(repository.git(self.root, "--git-dir=" + remote, "rev-parse", "main"),
                         repository.head(self.repo))
        self.assertIsNone(repository.push_marker(self.repo))
        # Offline: the commit and the marker stay, and the receipt says so.
        Path(remote).rename(self.root / "offline.git")
        self.park_stop("p2", at=1000.0)
        (path,) = self.queue()
        answer = {"decision": "propose", "reason": "r",
                  "candidates": [test_distill.candidate(slug="import-check", topic="imports", title="Check imports",
                                                            body="Run the import check before reporting.")]}
        result = worker.distill_submit(self.config, path.stem, answer, now=1300.0)
        self.assertEqual(result["push"], "offline")
        self.assertEqual(repository.push_marker(self.repo)["head"], repository.head(self.repo))

    def test_a_job_parked_during_a_submission_never_moves_the_cursor_back(self):
        self.park_stop("p1", at=100.0)
        (path,) = self.queue()
        check, later = distill.check, []

        def park_meanwhile(*args, **kwargs):
            # The worker, a separate process, parks the session's next Stop while distill-submit is mid-answer.
            later.append(self.park_stop("p2", at=1000.0))
            return check(*args, **kwargs)

        answer = {"decision": "propose", "reason": "r", "candidates": [test_distill.candidate()]}
        with patch.object(worker.distill, "check", side_effect=park_meanwhile):
            result = worker.distill_submit(self.config, path.stem, answer, now=1200.0)
        self.assertEqual(result["status"], "submitted")
        stored = self.record(result["candidates"][0])
        # Both writers' changes survive: the later window, both distilled turns and the submitted candidate.
        self.assertEqual(self.cursor(), {"stop": later[0], "handoff": 0, "distilled": ["p1", "p2"],
                                         "submitted": [[stored["entry"]["id"], stored["entry"]["title"]]]})
        budget = json.loads(next((self.state / "budget").glob("*.json")).read_text("utf-8"))
        self.assertEqual(budget, {"calls": 2, "candidates": {"project:m1-demo": 1}})
        # The p2 window is parked once and the next Stop of the session does not park those turns again.
        self.event("stop", 1300.0, later[0], prompt_id="p2")
        self.run_jobs(1400.0, Distiller())
        self.assertEqual(len(self.queue()), 1)

    def test_a_git_timeout_or_an_unavailable_pool_keeps_the_parked_job(self):
        self.park_stop()
        (path,) = self.queue()
        answer = {"decision": "propose", "reason": "r", "candidates": [test_distill.candidate()]}
        # As the worker's _attempt: a Git timeout or the memory lock is retried later, never a lost job.
        timeout = ValueError("Git unavailable or timed out; inspect local status before retry")
        with patch.object(worker.repository, "git", side_effect=timeout):
            served = worker.distill_next(self.config, config_path=self.config_path, now=300.0)
            result = worker.distill_submit(self.config, path.stem, answer, now=300.0)
        self.assertEqual((served["jobs"], served["dropped"], served["deferred"], served["remaining"]),
                         ([], [], [{"job": path.stem, "code": "retry"}], 1))
        self.assertEqual((result["status"], result["code"], result["candidates"]), ("deferred", "retry", []))
        # An unavailable pool blocks the run and shows in hook-status like the worker's own block.
        unavailable = ValueError(worker.UNAVAILABLE + "; run neuron_hands init")
        with patch.object(worker.repository, "git", side_effect=unavailable):
            served = worker.distill_next(self.config, config_path=self.config_path, now=310.0)
            result = worker.distill_submit(self.config, path.stem, answer, now=310.0)
        self.assertEqual((served["jobs"], served["dropped"], served["deferred"]),
                         ([], [], [{"job": path.stem, "code": "pool-unavailable"}]))
        self.assertEqual((result["status"], result["code"]), ("blocked", "pool-unavailable"))
        self.assertEqual(self.status()["blocked"], "pool-unavailable")
        self.assertEqual((self.queue(), list((self.state / "dead").glob("*.json"))), ([path], []))
        self.assertNotIn("gates", self.status())
        # Once Git answers again the same job is served and submitted.
        self.assertEqual(len(worker.distill_next(self.config, config_path=self.config_path, now=320.0)["jobs"]), 1)
        self.assertEqual(worker.distill_submit(self.config, path.stem, answer, now=330.0)["status"], "submitted")
        self.assertIsNone(self.status()["blocked"])

    def test_the_pool_is_read_at_run_time_not_when_the_job_was_parked(self):
        self.park_stop("p1", at=100.0)
        self.park_stop("p2", at=1000.0)
        first, second = sorted(self.queue(), key=lambda p: json.loads(p.read_text("utf-8"))["queued_at"])
        answer = {"decision": "propose", "reason": "r", "candidates": [test_distill.candidate()]}
        (event,) = worker.distill_submit(self.config, first.stem, answer, now=1200.0)["candidates"]
        # It applied (decision E) after the second job was parked, as claude -p would have seen at call time.
        self.assertEqual(self.record(event)["status"], "approved")
        head, entry = repository.head(self.repo), self.record(event)["entry"]["id"]
        (job,) = worker.distill_next(self.config, config_path=self.config_path, now=1300.0)["jobs"]
        related = next(line for line in job["prompt"].splitlines() if line.startswith("Related approved entries: "))
        self.assertIn(entry, related)
        # The HEAD the prompt was built from is kept for distill-submit; the queue stays text-free.
        self.assertEqual(json.loads(second.read_text("utf-8"))["served"], head)
        self.assert_text_free(self.state)
        update = test_distill.candidate(target_id=entry, title="Verify exports and columns before reporting")
        result = worker.distill_submit(self.config, second.stem, dict(answer, candidates=[update]), now=1400.0)
        self.assertEqual((result["status"], result["rejected"], len(result["candidates"])), ("submitted", [], 1))
        self.assertEqual(self.record(result["candidates"][0])["base"], head)

    def test_invalid_answers_are_rejected_and_recorded(self):
        self.park_stop()
        (path,) = self.queue()
        job = path.stem
        # A malformed answer leaves the job queued so the scheduled session can answer again.
        for bad in ("not an object", {"decision": "maybe", "reason": "r", "candidates": []},
                    {"decision": "propose", "reason": "r", "candidates": "x"}):
            result = worker.distill_submit(self.config, job, bad, now=300.0)
            self.assertEqual((result["status"], result["rejected"]), ("rejected", [{"index": None, "fields": ["output"]}]))
            self.assertTrue(path.exists())
        self.assertEqual(self.status()["rejected"], {"output": 3})
        # Candidates that fail distill.check end the job like the worker does, with field names only.
        wrong_type = test_distill.candidate(type="preference")
        result = worker.distill_submit(self.config, job, {"decision": "propose", "reason": "r", "candidates": [wrong_type]},
                                       now=310.0)
        self.assertEqual((result["status"], result["candidates"], result["rejected"]),
                         ("submitted", [], [{"index": 0, "fields": ["type"]}]))
        self.assertEqual(self.status()["rejected"], {"output": 3, "type": 1})
        self.assertEqual((self.queue(), self.pending()), ([], []))
        with self.assertRaisesRegex(ValueError, "invalid job"):
            worker.distill_submit(self.config, "../x", {}, now=320.0)
        with self.assertRaisesRegex(ValueError, "unknown job"):
            worker.distill_submit(self.config, "q-" + "0" * 24, {}, now=320.0)
        # A "none" answer ends the job with nothing to review.
        self.park_stop("p2", at=1000.0)
        (path,) = self.queue()
        none = worker.distill_submit(self.config, path.stem, {"decision": "none", "reason": "routine", "candidates": []},
                                     now=1200.0)
        self.assertEqual((none["status"], none["candidates"]), ("submitted", []))


class CliTest(ScheduledBase):
    def neuron_hands(self, *args, data=None, claudecode=True, cwd=PRODUCT, **extra):
        home = self.root / "home"
        home.mkdir(exist_ok=True)
        env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_PROJECT_DIR")}
        env.update(NEURON_HANDS_HOME=str(self.root / "neuron-hands-home"), LOCALAPPDATA=str(self.root / "local"),
                   HOME=str(home), USERPROFILE=str(home), PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(PRODUCT), **extra)
        if claudecode:
            env["CLAUDECODE"] = "1"
        return subprocess.run([sys.executable, "-B", "-m", "neuron_hands", "--config", str(self.config_path), *args],
                              input=data, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8",
                              timeout=120)

    def test_a_session_inside_an_allowlisted_project_cannot_take_or_answer_jobs(self):
        self.park_stop(at=time.time() - 200)
        (path,) = self.queue()
        answer = json.dumps({"job": path.stem, "output": {"decision": "none", "reason": "r", "candidates": []}})
        inside = self.demo / "src"
        inside.mkdir()
        # An ordinary Code-tab session in project A, by its working folder or by CLAUDE_PROJECT_DIR.
        for where in ({"cwd": inside}, {"CLAUDE_PROJECT_DIR": str(self.demo)}):
            for args, data in ((("distill-next",), None), (("distill-submit", "--file", "-"), answer)):
                proc = self.neuron_hands(*args, data=data, **where)
                self.assertEqual(proc.returncode, 1, (where, args))
                self.assertIn("outside every allowlisted project", proc.stderr)
                self.assertNotIn("Fix the export", proc.stdout + proc.stderr)
        self.assertEqual(self.queue(), [path])
        self.assertFalse((self.state / "queue" / "done").exists())

    def test_the_scheduled_session_runs_both_actions_inside_claude_code(self):
        self.park_stop(at=time.time() - 200)  # the CLI runs on the real clock, so the job must not have expired
        proc = self.neuron_hands("distill-next", "--json", '{"limit": 5}')
        self.assertEqual(proc.returncode, 0, proc.stderr)
        served = json.loads(proc.stdout)
        (job,) = served["jobs"]
        self.assertIn("[owner] Fix the export", job["prompt"])
        answer = {"job": job["job"], "output": {"decision": "propose", "reason": "r",
                                                "candidates": [test_distill.candidate()]}}
        proc = self.neuron_hands("distill-submit", "--file", "-", data=json.dumps(answer))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(len(result["candidates"]), 1)
        self.assertEqual(self.record(result["candidates"][0])["status"], "approved")
        proc = self.neuron_hands("distill-next", "--json", '{"limit": 0}')
        self.assertEqual(proc.returncode, 1)
        self.assertIn("limit", proc.stderr)

    def test_the_documented_scheduled_task_prompt_uses_the_real_command_forms(self):
        guide = (PRODUCT / "docs" / "scheduled-distill.md").read_text("utf-8")
        self.assertIn("""-I -m neuron_hands --config '<hooks.json>' distill-next --json '{"limit": 5}'""", guide)
        # The documented forms run as written: distill-next with and without its JSON, and the printed submit command.
        for args in (("distill-next",), ("distill-next", "--json", '{"limit": 5}')):
            proc = self.neuron_hands(*args)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            served = json.loads(proc.stdout)
            self.assertEqual((served["jobs"], served["remaining"]), ([], 0))
        self.assertTrue(served["submit"].endswith(" distill-submit --file -"))
        self.assertIn("distill-submit --file -", guide)
        # The permission rules allow exactly the prompt's two command forms (the scheduled session has Bash).
        for action in ("distill-next", "distill-submit"):
            self.assertIn(f"\"Bash('<python>' -I -m neuron_hands --config '<hooks.json>' {action}:*)\"", guide)
        self.assertIn("""'<python>' -I -m neuron_hands --config '<hooks.json>' distill-next --json""", guide.split("### 權限")[0])
        self.assertTrue(served["submit"].startswith(
            f"'{Path(sys.executable).as_posix()}' -I -m neuron_hands --config '{self.config_path.as_posix()}' distill-submit"))


if __name__ == "__main__":
    unittest.main()
