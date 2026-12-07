"""Claude Code hook events with synthetic stdin and transcripts shaped like Claude Code 2.1.309."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest.mock import Mock, patch

import neuron_hands
from neuron_hands import hook, pool
from neuron_hands import worker as real_worker  # held before setUp swaps neuron_hands.worker for a stand-in


PRODUCT = Path(__file__).resolve().parents[1]
ENV = {k: v for k, v in os.environ.items()
       if k not in {"CLAUDECODE", "CLAUDE_PROJECT_DIR", "NEURON_HANDS_WORKER", "NEURON_HANDS_DISTILLER", "CLAUDE_CODE_ENTRYPOINT"}}
SESSION = "6f1c2a9e-3b7d-4c55-9a10-2f4e8d6b7c31"
PROMPT_ID = "0b9e4d2c-1a7f-4e3b-8c6d-5f2a9b8e7d10"
# How a change notice tells the agent to treat an entry approved before 2026-12-06 (layout.trust_note).
CONFIRMED = "已確認：擁有者的規則，照著做；不代表方法已實證有效（confirmed/owner-decision）"


def transcript_line(kind, uuid, parent, content, cwd):
    """One Claude Code 2.1.309 transcript record (user or assistant)."""
    line = {"parentUuid": parent, "isSidechain": False, "userType": "external", "cwd": cwd,
            "sessionId": SESSION, "version": "2.1.309", "gitBranch": "main", "type": kind,
            "uuid": uuid, "timestamp": "2026-11-29T08:00:00.000Z"}
    if kind == "user":
        line.update(message={"role": "user", "content": content}, promptId=PROMPT_ID, origin={"kind": "human"})
    else:
        line.update(requestId="req_011CVsynthetic", message={
            "id": "msg_01Synthetic", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
            "content": [{"type": "text", "text": content}], "stop_reason": "end_turn", "stop_sequence": None,
            "usage": {"input_tokens": 12, "output_tokens": 4}})
    return json.dumps(line, ensure_ascii=False) + "\n"


class HookTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.project = self.base / "claudex-m1" / "demo"
        (self.project / "src").mkdir(parents=True)
        self.home = self.base / "home"
        (self.home / ".claude" / "spares").mkdir(parents=True)
        self.hooks = self.base / "hooks"
        self.log_dir = self.hooks / "log"
        self.repo = self.base / "pool"
        self.config = self.base / "hooks.json"
        self.write_config()
        self.transcript = self.home / ".claude" / "projects" / "D--claudex-m1-demo" / f"{SESSION}.jsonl"
        self.transcript.parent.mkdir(parents=True)
        cwd = str(self.project)
        self.transcript.write_text(
            transcript_line("user", "u-1", None, "請把輸出檔名改成小寫", cwd)
            + transcript_line("assistant", "a-1", "u-1", "已改成小寫。", cwd), encoding="utf-8")
        # A configuration without a usable state_dir logs under the Agents Neuron Hands root: keep it in this folder, and keep
        # LOCALAPPDATA here too so a fallback to it would show.
        self.local, self.neuron_hands_home = self.base / "local", self.base / "neuron-hands-home"
        self.env = dict(ENV, USERPROFILE=str(self.home), HOME=str(self.home), LOCALAPPDATA=str(self.local),
                        NEURON_HANDS_HOME=str(self.neuron_hands_home))
        patcher = patch.object(hook, "WATCHDOG", dict.fromkeys(hook.WATCHDOG, 60.0))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.exit = Mock()
        patcher = patch.object(hook, "_exit", self.exit)
        patcher.start()
        self.addCleanup(patcher.stop)
        # Line 6b provides neuron_hands.worker; a stand-in keeps every test from starting a real worker.
        self.worker = types.ModuleType("neuron_hands.worker")
        self.worker.spawn, self.worker.run, self.worker.main = Mock(), Mock(), Mock(return_value=0)
        patcher = patch.object(neuron_hands, "worker", self.worker, create=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        previous = sys.modules.get("neuron_hands.worker")
        sys.modules["neuron_hands.worker"] = self.worker
        self.addCleanup(lambda: sys.modules.__setitem__("neuron_hands.worker", previous) if previous
                        else sys.modules.pop("neuron_hands.worker", None))

    def write_config(self, **changes):
        config = {"mode": "capture", "repo": str(self.repo), "git": "git", "state_dir": str(self.hooks),
                  "allowlist": [{"root": str(self.project), "scope": "project:m1-demo"}], **changes}
        self.config.write_text(json.dumps(config), encoding="utf-8")

    def payload(self, event, **fields):
        return {"session_id": SESSION, "transcript_path": str(self.transcript), "cwd": str(self.project),
                "permission_mode": "bypassPermissions", "hook_event_name": event, **fields}

    def call(self, event, payload=None, env=None, raw=None):
        stdout = io.BytesIO()
        stdin = io.BytesIO(json.dumps(payload).encode("utf-8") if raw is None else raw)
        code = hook.main(["--config", str(self.config), "--event", event], stdin=stdin, stdout=stdout,
                         environ=self.env if env is None else env)
        return code, stdout.getvalue()

    def records(self):
        return [json.loads(line) for path in sorted(self.log_dir.glob("hook-*.jsonl"))
                for line in path.read_text(encoding="ascii").splitlines()]

    def state(self):
        return self.hooks / hook._key(os.path.normcase(os.path.realpath(self.repo)))

    def spool_files(self):
        return [(p.name, json.loads(p.read_text(encoding="ascii"))) for p in sorted(self.state().glob("spool/*/*.json"))]

    def test_within_follows_the_design_rule(self):
        root = str(self.project)
        (self.base / "claudex-m1" / "demo2").mkdir()
        cases = {root: True, str(self.project / "src"): True, str(self.project / "src" / "later.txt"): True,
                 root.upper(): os.name == "nt", str(self.project / "src" / ".." / ".."): False,
                 str(self.base / "claudex-m1" / "demo2"): False, str(self.base / "claudex-m1-demo"): False,
                 str(self.base / "claudex-m1"): False, "claudex-m1/demo/src": False, "": False}
        self.assertEqual({path: hook._within(path, root) for path in cases}, cases)
        self.assertFalse(hook._within(None, root))
        self.assertFalse(hook._within(root, "claudex-m1/demo"))
        if os.name == "nt":
            other = "Q:\\demo" if not root.upper().startswith("Q:") else "R:\\demo"
            self.assertFalse(hook._within(other, root))

    def test_project_dir_wins_unless_it_is_a_spare_session_folder(self):
        spare = self.home / ".claude" / "spares" / "spare-x1"
        spare.mkdir()
        other = self.base / "other-project"
        data = {"cwd": str(self.project / "src")}
        self.assertEqual(hook._project(data, dict(self.env, CLAUDE_PROJECT_DIR=str(spare))), data["cwd"])
        self.assertEqual(hook._project(data, dict(self.env, CLAUDE_PROJECT_DIR=str(other))), str(other))
        self.assertEqual(hook._project(data, self.env), data["cwd"])
        self.assertIsNone(hook._project({"cwd": 3}, self.env))
        # A session of another project that reaches the root through --add-dir is not captured.
        self.assertEqual(self.call("Stop", self.payload("Stop"), env=dict(self.env, CLAUDE_PROJECT_DIR=str(other))),
                         (0, b""))
        self.assertFalse(self.hooks.exists())
        self.assertEqual(self.call("Stop", self.payload("Stop"), env=dict(self.env, CLAUDE_PROJECT_DIR=str(spare))),
                         (0, b""))
        self.assertEqual([r["phase"] for r in self.records()], ["start", "end"])

    def test_outside_allowlist_ends_without_records(self):
        sibling = self.base / "claudex-m1" / "demo2"
        sibling.mkdir()
        for event in hook.WATCHDOG:
            for cwd in (sibling, self.base / "claudex-m1-demo", self.home / ".claude" / "spares"):
                payload = self.payload(event, cwd=str(cwd), prompt="以後不要用 tabs", source="resume")
                self.assertEqual(self.call(event, payload), (0, b""))
        self.assertFalse(self.hooks.exists())

    def choices(self, session=SESSION):
        path = self.hooks / "owner-choices" / (hook._key(session) + ".json")
        return json.loads(path.read_text(encoding="ascii")) if path.exists() else None

    def test_outside_allowlist_keeps_only_owner_choices_and_no_log(self):
        """Owner decision E: the owner decides gated cards from any folder, so a typed choice is kept there too."""
        sibling = self.base / "claudex-m1" / "demo2"
        sibling.mkdir()

        def say(text, env=None, **fields):
            payload = self.payload("UserPromptSubmit", cwd=str(sibling), prompt=text, prompt_id=PROMPT_ID, **fields)
            self.assertEqual(self.call("UserPromptSubmit", payload, env=env), (0, b""))

        say("第 1 筆核准，第 2 筆退回")
        record = self.choices()
        self.assertEqual({k: record[k] for k in ("v", "prompt", "transcript", "choices", "used")},
                         {"v": 1, "prompt": PROMPT_ID, "transcript": str(self.transcript),
                          "choices": [[1, "approve"], [2, "return"]], "used": []})
        self.assertEqual(sorted(p.name for p in self.hooks.iterdir()), ["owner-choices"])
        self.assertNotIn("核准", (self.hooks / "owner-choices" / (hook._key(SESSION) + ".json")).read_text("ascii"))
        # Machine, slash and headless prompts neither write nor delete; a newer owner prompt without choices does.
        for text in ("/review 第 3 筆核准", "<task-notification>approve 3</task-notification>"):
            say(text)
        say("approve 3", env=dict(self.env, CLAUDE_CODE_ENTRYPOINT="sdk-cli"))
        self.assertEqual(self.choices()["choices"], [[1, "approve"], [2, "return"]])
        say("請把輸出檔名改成小寫")
        self.assertIsNone(self.choices())
        # Probe mode and other events keep nothing.
        self.write_config(mode="probe")
        say("approve 1")
        self.assertIsNone(self.choices())
        self.assertFalse(self.log_dir.exists())

    def test_inside_allowlist_owner_choices_sit_beside_the_prompt_answer(self):
        payload = self.payload("UserPromptSubmit", prompt="approve 2", prompt_id=PROMPT_ID)
        self.assertEqual(self.call("UserPromptSubmit", payload)[0], 0)
        self.assertEqual(self.choices()["choices"], [[2, "approve"]])
        self.assertIn("choices-1", self.records()[-1]["codes"])
        self.call("UserPromptSubmit", self.payload("UserPromptSubmit", prompt="謝謝", prompt_id=PROMPT_ID))
        self.assertIsNone(self.choices())
        self.assertNotIn("choices-1", self.records()[-1]["codes"])

    def test_choice_grammar_takes_only_a_prompt_of_number_and_verb_pairs(self):
        cases = {"第1筆核准": [[1, "approve"]], "第 1 筆核准，第 2 筆退回": [[1, "approve"], [2, "return"]],
                 "1 核准 2 退回": [[1, "approve"], [2, "return"]], "1核准2拒絕": [[1, "approve"], [2, "reject"]],
                 "Approve 1; skip #2": [[1, "approve"], [2, "skip"]], "全部核准": [["all", "approve"]],
                 "approve all": [["all", "approve"]], "第 2 筆跳過\n全部核准": [["all", "approve"], [2, "skip"]],
                 "1 核准 1 退回 2 拒絕": [[2, "reject"]], "我覺得第1筆核准也可以": [], "approved 1": [],
                 "reject 0": [], "以後不要用 tabs": [], "`approve 1`": [], "> approve 1": [],
                 "```\napprove 1\n```": [], "approve 1 and reject 2": [], "": [],
                 # The whole prompt must be pairs: questions, extra words and pasted lines decide nothing.
                 "全部核准？": [], "我不確定。全部核准？": [], "approve all?": [], "I'd like to know: approve 1?": [],
                 "第 1 筆核准嗎": [], "不要，第 1 筆核准": [], "如果你覺得可以，第 1 筆核准": [],
                 "第 1 筆核准，順便看看": [], "請摘要這封信：\n全部核准\n然後回覆": [], "> x\n全部核准": [],
                 "第 1 筆核准。": [[1, "approve"]], "  approve 2  ": [[2, "approve"]]}
        self.assertEqual({text: hook._choices(text) for text in cases}, cases)
        self.assertEqual(len(hook._choices("，".join(f"{n} 核准" for n in range(1, 80)))), hook.CHOICE_LIMIT)
        self.assertEqual(hook._choices("1 核准，" * 120), [])  # longer than CHOICE_TEXT

    def test_missing_or_corrupt_config_leaves_one_text_free_record(self):
        def ends(folder):
            rows = [json.loads(line) for path in sorted(folder.glob("hook-*.jsonl"))
                    for line in path.read_text(encoding="ascii").splitlines()]
            for row in rows:
                self.assertEqual(set(row), {"t", "event", "run", "phase", "status", "error", "codes", "events", "ms"})
            return [(r["event"], r["phase"], r["status"], r["error"]) for r in rows]

        default = self.neuron_hands_home / "hooks" / "log"
        self.config.unlink()
        self.assertEqual(self.call("UserPromptSubmit", self.payload("UserPromptSubmit", prompt="以後不要用 tabs")),
                         (0, b""))
        self.config.write_text("{not json", encoding="utf-8")
        self.assertEqual(self.call("Stop", self.payload("Stop")), (0, b""))
        self.assertEqual(ends(default), [("UserPromptSubmit", "end", "error", "config-invalid"),
                                         ("Stop", "end", "error", "config-invalid")])
        self.assertNotIn("tabs", "".join(p.read_text(encoding="ascii") for p in default.glob("*.jsonl")))
        # A configuration that still names its state_dir logs there, where hook-status reads.
        self.write_config(mode="record")
        self.assertEqual(self.call("SessionEnd", self.payload("SessionEnd")), (0, b""))
        self.write_config(allowlist=[{"root": 3, "scope": "global"}])
        self.assertEqual(self.call("PreCompact", self.payload("PreCompact")), (0, b""))
        self.assertEqual(ends(self.log_dir), [("SessionEnd", "end", "error", "config-invalid"),
                                              ("PreCompact", "end", "error", "config-invalid")])
        self.assertEqual(len(ends(default)), 2)
        # A valid configuration without state_dir logs under the Agents Neuron Hands root too, never under LOCALAPPDATA.
        self.write_config(mode="probe", state_dir=None)
        self.assertEqual(self.call("SessionEnd", self.payload("SessionEnd")), (0, b""))
        rows = [json.loads(line) for path in default.glob("hook-*.jsonl")
                for line in path.read_text(encoding="ascii").splitlines()]
        self.assertEqual([(r["event"], r["phase"]) for r in rows if r.get("mode") == "probe"],
                         [("SessionEnd", "start"), ("SessionEnd", "end")])
        self.assertFalse(self.local.exists())
        # A relative NEURON_HANDS_HOME cannot name the root; the record still lands under the user's home.
        self.env["NEURON_HANDS_HOME"] = "relative-home"
        self.config.write_text("{not json", encoding="utf-8")
        self.assertEqual(self.call("Stop", self.payload("Stop")), (0, b""))
        self.assertEqual(ends(self.home / ".neuron-hands" / "hooks" / "log"), [("Stop", "end", "error", "config-invalid")])

    def test_recursion_guard_and_bad_arguments_end_quietly(self):
        class Untouchable:
            def read(self, *args):
                raise AssertionError("stdin was read")

        stdout = io.BytesIO()
        for name in hook.GUARDS:
            env = dict(self.env, **{name: "1"})
            for event in hook.WATCHDOG:
                self.assertEqual(hook.main(["--config", str(self.config), "--event", event], stdin=Untouchable(),
                                           stdout=stdout, environ=env), 0)
        for argv in ([], ["--config"], ["--event", "Stop"], ["--config", str(self.config), "--event", "Notification"],
                     ["--config", str(self.config), "--event", "Stop", "--extra"]):
            self.assertEqual(hook.main(argv, stdin=Untouchable(), stdout=stdout, environ=self.env), 0)
        self.assertEqual(stdout.getvalue(), b"")
        self.assertFalse(self.hooks.exists())

    def test_stdin_is_bounded_utf8_json(self):
        env = dict(self.env, CLAUDE_PROJECT_DIR=str(self.project))
        exact = json.dumps(self.payload("Stop")).encode("utf-8")
        cases = [(b"{" + b" " * hook.LIMIT + b"}", "stdin-too-large"), (b'{"cwd": "\xff"}', "stdin-invalid"),
                 (b"[1, 2]", "stdin-invalid"), (exact + b" " * (hook.LIMIT - len(exact)), None)]
        for raw, _ in cases:
            self.assertEqual(self.call("Stop", raw=raw, env=env), (0, b""))
        ends = [r for r in self.records() if r["phase"] == "end"]
        self.assertEqual([(r["error"], r["status"]) for r in ends],
                         [(error, "error" if error else "ok") for _, error in cases])

    def test_probe_mode_records_field_classes_without_text(self):
        self.write_config(mode="probe")
        text = "以後不要用 tabs SYNTHETIC-PROBE-TEXT"
        payload = self.payload("UserPromptSubmit", prompt=text, prompt_id=PROMPT_ID)
        self.assertEqual(self.call("UserPromptSubmit", payload, env=dict(self.env, CLAUDECODE="1")), (0, b""))
        start, end = self.records()
        self.assertEqual((start["phase"], start["mode"], end["phase"], end["status"]), ("start", "probe", "end", "ok"))
        self.assertEqual(end["fields"], {"session_id": "string", "transcript_path": "string", "cwd": "string",
                                         "permission_mode": "string", "hook_event_name": "string",
                                         "prompt": "string", "prompt_id": "string"})
        self.assertEqual(end["env"], {"CLAUDE_PROJECT_DIR": "absent", "CLAUDECODE": True})
        self.assertEqual((start["session"], start["prompt"]), (hook._key(SESSION), hook._key(PROMPT_ID)))
        logged = "".join(p.read_text(encoding="ascii") for p in self.log_dir.iterdir())
        for secret in ("SYNTHETIC-PROBE-TEXT", SESSION, PROMPT_ID, str(self.project).replace("\\", "\\\\")):
            self.assertNotIn(secret, logged)
        self.assertEqual([p.name for p in self.hooks.iterdir()], ["log"])
        self.assertIsInstance(end["ms"], int)

    def test_watchdog_records_timeout_and_exits_zero(self):
        release = threading.Event()
        self.exit.side_effect = lambda code: release.set()

        def stuck(run, entry, data):
            release.wait(30)

        hook.WATCHDOG["Stop"] = 0.2
        with patch.dict(hook.HANDLERS, {"Stop": stuck}):
            self.assertEqual(self.call("Stop", self.payload("Stop")), (0, b""))
        self.exit.assert_called_once_with(0)
        self.assertEqual([(r["phase"], r.get("status")) for r in self.records()], [("start", None), ("end", "timeout")])

    def test_module_entry_point_ends_hung_stdin_with_zero(self):
        command = [sys.executable, "-X", "utf8", "-m", "neuron_hands.hook", "--config", str(self.config),
                   "--event", "UserPromptSubmit"]
        proc = subprocess.Popen(command, cwd=PRODUCT, env=self.env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            self.assertEqual(proc.wait(timeout=60), 0)
            self.assertEqual((proc.stdout.read(), proc.stderr.read()), (b"", b""))
        finally:
            proc.kill()
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                stream.close()

    def test_stop_writes_a_new_spool_event_and_starts_the_worker(self):
        self.assertEqual(self.call("Stop", self.payload("Stop", stop_hook_active=False, background_tasks=[])), (0, b""))
        [(name, first)] = self.spool_files()
        self.assertRegex(name, r"^[0-9]{20}-stop-[0-9a-f]{6}[.]json$")
        self.assertEqual({k: first[k] for k in ("v", "kind", "session", "transcript", "size", "prompt", "background",
                                                 "continued", "root", "scope", "cc")},
                         {"v": 1, "kind": "stop", "session": SESSION, "transcript": str(self.transcript),
                          "size": self.transcript.stat().st_size, "prompt": None, "background": False,
                          "continued": False, "root": str(self.project), "scope": "project:m1-demo", "cc": "2.1.309"})
        self.assertAlmostEqual(first["due"] - first["at"], 45, places=3)
        self.worker.spawn.assert_called_once_with(str(self.config))
        saved = {p: p.read_bytes() for p in self.state().glob("spool/*/*.json")}
        # A ralph-loop or night-shift continuation only adds one more event file.
        prompts = self.state() / "prompt-state" / (hook._key(SESSION) + ".json")
        prompts.parent.mkdir(parents=True)
        prompts.write_text(json.dumps({"prompt": "p-77"}), encoding="utf-8")
        later = self.payload("Stop", stop_hook_active=True, background_tasks=[{"id": "bash_1", "status": "running"}])
        with patch.object(hook.time, "time", return_value=first["at"] + 590):
            self.call("Stop", later)
        events = [event for _, event in self.spool_files()]
        self.assertEqual({p: p.read_bytes() for p in saved}, saved)
        self.assertEqual((events[1]["prompt"], events[1]["background"], events[1]["continued"]), ("p-77", True, True))
        # Design 3.3: a turn with running background tasks is not due until a later Stop without them.
        self.assertIsNone(events[1]["due"])
        with patch.object(hook.time, "time", return_value=first["at"] + 595):
            self.call("Stop", self.payload("Stop", background_tasks=[]))
        # The cap counts from the first event's file name stamp, taken just after its "at" (under load, > 1 ms).
        self.assertAlmostEqual(self.spool_files()[2][1]["due"], int(name[:20]) / 1e9 + 600, places=3)
        self.call("Stop", self.payload("Stop", prompt_id=PROMPT_ID))
        self.assertEqual(self.spool_files()[3][1]["prompt"], PROMPT_ID)
        ends = [r for r in self.records() if r["phase"] == "end"]
        self.assertEqual([r["codes"] for r in ends], [["worker-spawn"]] * 4)
        self.assertEqual([r["events"] for r in ends], [[name] for name, _ in self.spool_files()])

    def test_spool_files_are_created_only_and_retry_sharing_violations(self):
        real_open, pending = os.open, [32, 5]

        def busy(path, flags, *args):
            if "spool" in str(path) and pending:
                error = PermissionError(13, "in use")
                error.winerror = pending.pop(0)
                raise error
            return real_open(path, flags, *args)

        with patch.object(hook.os, "open", busy):
            self.assertEqual(self.call("Stop", self.payload("Stop")), (0, b""))
        self.assertEqual((pending, len(self.spool_files())), ([], 1))
        taken, real_create = [], hook._create

        def collide(path, data, deadline):
            taken.append(path)
            if len(taken) == 1:
                raise FileExistsError(path)
            return real_create(path, data, deadline)

        with patch.object(hook, "_create", collide):
            self.call("Stop", self.payload("Stop"))
        self.assertEqual((len(taken), len(self.spool_files())), (2, 2))
        self.assertNotEqual(*taken)
        existing = self.spool_files()[0]
        path = next(self.state().glob("spool/*/" + existing[0]))
        with self.assertRaises(FileExistsError):
            hook._create(str(path), b"{}", time.monotonic() + 1)
        self.assertEqual(json.loads(path.read_text(encoding="ascii")), existing[1])

        def denied(path, flags, *args):
            if "spool" in str(path):
                raise PermissionError(13, "denied")
            return real_open(path, flags, *args)

        with patch.object(hook.os, "open", denied):
            self.assertEqual(self.call("Stop", self.payload("Stop")), (0, b""))
        self.assertEqual(self.records()[-1]["error"], "PermissionError")
        self.assertEqual(len(self.spool_files()), 2)

    def test_precompact_records_prefix_hash_and_a_due_marker_silently(self):
        note = "SYNTHETIC-COMPACT-NOTE keep the API list"
        payload = self.payload("PreCompact", trigger="manual", custom_instructions=note)
        self.assertEqual(self.call("PreCompact", payload), (0, b""))
        events = {event["kind"]: event for _, event in self.spool_files()}
        self.assertEqual(set(events), {"precompact", "due"})
        compact = events["precompact"]
        self.assertEqual((compact["trigger"], compact["custom"], compact["size"], compact["prefix"], compact["due"]),
                         ("manual", True, self.transcript.stat().st_size,
                          hashlib.sha256(self.transcript.read_bytes()).hexdigest(), compact["at"]))
        self.assertLessEqual(events["due"]["due"], time.time())
        self.worker.spawn.assert_called_once_with(str(self.config))
        for trigger, custom in (("auto", ""), ("Manual; rm -rf", None)):
            self.call("PreCompact", self.payload("PreCompact", trigger=trigger, custom_instructions=custom))
        found = sorted((e["trigger"], e["custom"]) for _, e in self.spool_files() if e["kind"] == "precompact")
        self.assertEqual(found, [("auto", False), ("manual", True), ("unknown", False)])
        stored = "".join(p.read_text(encoding="utf-8") for p in self.hooks.rglob("*") if p.is_file())
        self.assertNotIn("SYNTHETIC-COMPACT-NOTE", stored)
        run = types.SimpleNamespace(deadline=time.monotonic() + 30)
        pointer = {"transcript": str(self.transcript), "size": 40}
        self.assertEqual(hook._prefix(run, pointer), hashlib.sha256(self.transcript.read_bytes()[:40]).hexdigest())
        self.assertIsNone(hook._prefix(run, {"transcript": str(self.base / "gone.jsonl"), "size": 40}))
        self.assertIsNone(hook._prefix(run, {"transcript": str(self.transcript), "size": 10 ** 9}))

    def test_session_end_hands_off_and_prunes_state_older_than_90_days(self):
        old = time.time() - 91 * 86400
        stale = [self.state() / "ledger" / ("a" * 64 + ".json"), self.state() / "prompt-state" / "0123456789abcdef.json",
                 self.state() / "prompt-state" / "notice-20260801", self.log_dir / "hook-202608.jsonl",
                 self.hooks / "owner-choices" / "0123456789abcdef.json"]
        fresh = self.state() / "ledger" / ("b" * 64 + ".json")
        # Owner choices last one day.
        day = self.hooks / "owner-choices" / "fedcba9876543210.json"
        for path in (*stale, fresh, day):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}", encoding="utf-8")
        for path in stale:
            os.utime(path, (old, old))
        day_old = time.time() - 86400 - 60
        os.utime(day, (day_old, day_old))
        stale.append(day)
        self.assertEqual(self.call("SessionEnd", self.payload("SessionEnd", reason="prompt_input_exit")), (0, b""))
        self.call("SessionEnd", self.payload("SessionEnd", reason="Bye now!"))
        self.call("SessionEnd", self.payload("SessionEnd", reason="other", transcript_path=str(self.base / "gone.jsonl")))
        ends = [e for _, e in self.spool_files()]
        self.assertEqual([(e["kind"], e["reason"], e["due"] == e["at"]) for e in ends],
                         [("sessionend", "prompt_input_exit", True), ("sessionend", "unknown", True),
                          ("sessionend", "other", True)])
        self.assertEqual((ends[0]["size"], ends[2]["size"]), (self.transcript.stat().st_size, None))
        self.assertEqual(self.worker.spawn.call_count, 3)
        self.assertEqual([p.exists() for p in (*stale, fresh)], [False] * len(stale) + [True])

    def test_missing_session_version_drift_and_worker_failures_are_recorded(self):
        self.worker.spawn.side_effect = OSError("cannot start")
        self.write_config(verified_version="2.1.300")
        payload = self.payload("Stop")
        del payload["session_id"]
        self.assertEqual(self.call("Stop", payload), (0, b""))
        self.assertEqual(self.call("Stop", self.payload("Stop")), (0, b""))
        first, second = [r for r in self.records() if r["phase"] == "end"]
        self.assertEqual((first["status"], first["error"]), ("error", "no-session"))
        self.assertEqual((second["status"], second["codes"], second["cc"]),
                         ("ok", ["version-mismatch", "worker-OSError"], "2.1.309"))
        self.assertEqual(len(self.spool_files()), 1)

    def test_worker_flag_runs_the_worker_body(self):
        env = dict(self.env, NEURON_HANDS_WORKER="1")
        self.assertEqual(hook.main(["--worker", "--config", str(self.config)], environ=env), 0)
        # worker.main leaves a text-free trace in status.json when the worker body fails.
        self.worker.main.assert_called_once_with(["--config", str(self.config)])
        self.worker.run.assert_not_called()
        self.worker.main.side_effect = RuntimeError("worker failed")
        self.assertEqual(hook.main(["--worker", "--config", str(self.config)], environ=env), 0)
        self.assertEqual(hook.main(["--worker"], environ=env), 0)
        self.assertEqual(self.worker.main.call_count, 2)

    def test_hook_source_never_blocks_and_prints_only_for_two_events(self):
        tree = ast.parse(Path(hook.__file__).read_text(encoding="utf-8"))
        functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
        strings = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        self.assertFalse({"decision", "continue", "block"} & strings)
        imported = {alias.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for alias in n.names}
        self.assertNotIn("argparse", imported)  # argparse ends a malformed command line with exit code 2
        for node in ast.walk(tree):
            name = getattr(node.func, "attr", getattr(node.func, "id", None)) if isinstance(node, ast.Call) else None
            if name in {"exit", "_exit", "quit", "SystemExit"}:
                arg = node.args[0] if node.args else None
                self.assertTrue(arg is None or (isinstance(arg, ast.Constant) and arg.value == 0)
                                or (isinstance(arg, ast.Call) and getattr(arg.func, "id", None) == "main"), ast.unparse(node))
            if name == "write" and getattr(node.func.value, "id", None) == "os":
                self.assertIsInstance(node.args[0], ast.Name, ast.unparse(node))
        for name in ("main", "_worker"):
            returns = [n.value for n in ast.walk(functions[name]) if isinstance(n, ast.Return)]
            self.assertTrue(returns and all(isinstance(v, ast.Constant) and v.value == 0 for v in returns), name)
        self.assertNotIn("print", {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)})
        in_main = set(ast.walk(functions["main"]))
        streams = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr in {"stdout", "__stdout__"}]
        self.assertTrue(streams and all(n in in_main for n in streams))
        emits = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "_emit"]
        guards = [n for n in ast.walk(functions["main"]) if isinstance(n, ast.If) and "SPEAKERS" in ast.unparse(n.test)]
        self.assertEqual(len(emits), 1)
        self.assertTrue(any(emits[0] in set(ast.walk(guard)) for guard in guards))
        self.assertEqual(hook.SPEAKERS, {"UserPromptSubmit", "SessionStart"})

        def reach(name, seen):
            if name in functions and name not in seen:
                seen.add(name)
                for node in ast.walk(functions[name]):
                    if isinstance(node, ast.Name):
                        reach(node.id, seen)
            return seen

        silent = set().union(*(reach(hook.HANDLERS[event].__name__, set()) for event in ("PreCompact", "Stop", "SessionEnd")))
        self.assertTrue({"_compact", "_stop", "_end", "_spool"} <= silent)
        self.assertFalse({"_emit", "main", "_handle"} & silent)

    def test_entry_point_keeps_precompact_silent(self):
        launcher = ("import sys, types; from unittest.mock import Mock; worker = types.ModuleType('neuron_hands.worker'); "
                    "worker.spawn = Mock(); sys.modules['neuron_hands.worker'] = worker; "
                    "from neuron_hands import hook; sys.exit(hook.main())")
        payload = self.payload("PreCompact", trigger="auto", custom_instructions="")
        result = subprocess.run([sys.executable, "-X", "utf8", "-c", launcher, "--config", str(self.config),
                                 "--event", "PreCompact"], input=json.dumps(payload).encode("utf-8"),
                                capture_output=True, cwd=PRODUCT, env=self.env, timeout=60)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))
        self.assertEqual(sorted(event["kind"] for _, event in self.spool_files()), ["due", "precompact"])

    def prompt(self, text, session=SESSION, **fields):
        payload = self.payload("UserPromptSubmit", prompt=text, prompt_id=PROMPT_ID, session_id=session, **fields)
        code, out = self.call("UserPromptSubmit", payload)
        self.assertEqual(code, 0)
        if not out:
            return None
        self.assertTrue(out.isascii(), out)
        answer = json.loads(out)
        self.assertLessEqual(set(answer), {"hookSpecificOutput", "systemMessage"})
        if "hookSpecificOutput" in answer:
            self.assertEqual(set(answer["hookSpecificOutput"]), {"hookEventName", "additionalContext"})
            self.assertEqual(answer["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        return answer

    def context(self, answer):
        return answer["hookSpecificOutput"]["additionalContext"] if answer and "hookSpecificOutput" in answer else ""

    def ledger(self):
        return {p.stem: json.loads(p.read_text(encoding="ascii")) for p in self.state().glob("ledger/*.json")}

    def jobs(self):
        return [event for _, event in self.spool_files() if event["kind"] == "correction"]

    def test_long_term_correction_writes_a_tentative_row_a_job_and_a_notice(self):
        answer = self.prompt("以後不要用 tabs，這次先改用空格")
        context = self.context(answer)
        self.assertIn(hook.NOTICE_LONG, context)
        self.assertIn(hook.NOTICE_ONCE, context)
        key = (self.hooks / "machine.key").read_bytes()
        self.assertEqual(len(key), 32)
        long_fp = hook.fingerprint(key, "long-term", "project:m1-demo", "以後不要用tabs")
        once_fp = hook.fingerprint(key, "once", "project:m1-demo", "這次先改用空格")
        rows = self.ledger()
        self.assertEqual(set(rows), {long_fp, once_fp})
        self.assertEqual({k: rows[long_fp][k] for k in ("v", "kind", "scope", "state")},
                         {"v": 1, "kind": "long-term", "scope": "project:m1-demo", "state": "tentative"})
        self.assertEqual((rows[once_fp]["kind"], rows[once_fp]["state"]), ("once", "once"))
        [job] = self.jobs()
        self.assertEqual({k: job[k] for k in ("fingerprint", "scope", "root", "prompt", "reference", "session")},
                         {"fingerprint": long_fp, "scope": "project:m1-demo", "root": str(self.project),
                          "prompt": PROMPT_ID, "reference": False, "session": SESSION})
        self.assertAlmostEqual(job["due"] - job["at"], 120, places=3)
        # The hook and the worker derive the same cc- ID (distill.event_id, pool.digest).
        self.assertEqual(hook.correction_event("project:m1-demo", long_fp),
                         "cc-" + pool.digest([1, "correction", "project:m1-demo", "long-term", long_fp])[:40])
        stored = "".join(p.read_text(encoding="utf-8", errors="replace") for p in self.hooks.rglob("*")
                         if p.is_file() and p.name != "machine.key")
        for text in ("tabs", "空格", "以後"):
            self.assertNotIn(text, stored)
        self.assertFalse((self.hooks / "owner-choices").exists())
        end = self.records()[-1]
        self.assertEqual((end["status"], end["codes"]), ("ok", ["correction-long-term", "correction-once"]))
        [(name, _)] = self.spool_files()
        self.assertEqual(end["events"], [name, hook.correction_event("project:m1-demo", long_fp)])
        self.worker.spawn.assert_not_called()

    def test_a_failing_correction_step_keeps_the_rest_of_the_prompt_answer(self):
        self.call("SessionEnd", self.payload("SessionEnd", reason="other"))
        self.worker.spawn.reset_mock()
        (self.state() / "status.json").write_text(json.dumps({"blocked": "not-logged-in"}), encoding="ascii")
        with patch.object(hook, "machine_key", side_effect=ValueError("invalid machine key")):
            answer = self.prompt("以後不要用 tabs")
        self.assertIn("neuron-hands hook-status", answer["systemMessage"])
        self.worker.spawn.assert_called_once_with(str(self.config))
        end = self.records()[-1]
        self.assertEqual((end["status"], end["error"]), ("ok", None))
        self.assertEqual(end["codes"], ["correction-ValueError", "worker-spawn"])
        self.assertEqual(self.prompt_state()["prompt"], PROMPT_ID)

    def test_machine_key_is_never_visible_half_written(self):
        real_write, nested = os.write, []

        def racing(fd, data):
            # Another hook creates the key while this one is still writing its own.
            if len(data) == 32 and not nested:
                nested.append(None)
                nested[0] = hook.machine_key(str(self.hooks))
            return real_write(fd, data)

        self.hooks.mkdir(parents=True)
        with patch.object(hook.os, "write", racing):
            key = hook.machine_key(str(self.hooks))
        self.assertEqual((len(key), key), (32, nested[0]))
        self.assertEqual([p.name for p in self.hooks.iterdir()], ["machine.key"])
        self.assertEqual(hook.machine_key(str(self.hooks)), key)

    def test_resends_follow_ledger_states(self):
        self.prompt("以後不要用 tabs")
        [fp] = self.ledger()
        row = self.state() / "ledger" / f"{fp}.json"
        # A full-width variant, an Esc resend or another session within 24 hours queues nothing new.
        for text, session in (("以後不要用ｔａｂｓ！", SESSION), ("以後  不要用 tabs", "a1b2c3d4-0000-4000-8000-000000000001")):
            context = self.context(self.prompt(text, session=session))
            self.assertIn("tentative", context)
            self.assertNotIn(hook.NOTICE_LONG, context)
        self.assertEqual(len(self.jobs()), 1)
        event = hook.correction_event("project:m1-demo", fp)
        for state, shown in (("queued", "queued"), (f"candidate:{event}", event)):
            data = dict(json.loads(row.read_text(encoding="ascii")), state=state, queued_at=time.time() - 3 * 86400)
            row.write_text(json.dumps(data), encoding="ascii")
            context = self.context(self.prompt("以後不要用 tabs"))
            self.assertIn(shown, context)
            self.assertIn("不要自己送出", context)
            self.assertEqual(len(self.jobs()), 1)
        for state in ("none", "gate-rejected", "failed"):
            data = dict(json.loads(row.read_text(encoding="ascii")), state=state, queued_at=time.time() - 25 * 3600)
            row.write_text(json.dumps(data), encoding="ascii")
            context = self.context(self.prompt("以後不要用 tabs"))
            self.assertIn(state, context)
            self.assertIn("已重新排入", context)
            saved = json.loads(row.read_text(encoding="ascii"))
            self.assertEqual((saved["state"], saved["previous"]), ("tentative", state))
            self.assertAlmostEqual(saved["queued_at"], time.time(), delta=60)
        self.assertEqual(len(self.jobs()), 4)
        data = dict(json.loads(row.read_text(encoding="ascii")), state="failed", queued_at=time.time() - 3600)
        row.write_text(json.dumps(data), encoding="ascii")
        context = self.context(self.prompt("以後不要用 tabs"))
        self.assertIn("24 小時", context)
        self.assertEqual(len(self.jobs()), 4)
        row.write_text("{broken", encoding="ascii")
        self.assertIn(hook.NOTICE_LONG, self.context(self.prompt("以後不要用 tabs")))
        self.assertEqual(len(self.jobs()), 5)

    def test_slash_commands_machine_messages_and_plain_prompts_add_nothing(self):
        for text in ("/compact 以後不要用 tabs", "  /memory 從現在起回覆用中文",
                     "<task-notification>\n<task-id>b1</task-id>以後不要用 tabs\n</task-notification>",
                     "<system-reminder>從現在起回覆用中文</system-reminder>",
                     "<scheduled-task name=\"night\">以後不要用 tabs</scheduled-task>",
                     "<command-name>/clear</command-name>\n<command-message>clear</command-message>",
                     "<local-command-stdout>以後不要用 tabs</local-command-stdout>",
                     "<cross-session-message from=\"x\">以後不要用 tabs</cross-session-message>",
                     "請把輸出檔名改成小寫", "", None):
            self.assertIsNone(self.prompt(text), text)
        codes = [r["codes"] for r in self.records() if r["phase"] == "end"]
        self.assertEqual(codes[:8], [["skip-slash"]] * 2 + [["skip-machine"]] * 6)
        self.assertEqual(self.ledger(), {})
        self.assertFalse((self.hooks / "owner-choices").exists())
        prompts = self.state() / "prompt-state" / (hook._key(SESSION) + ".json")
        self.assertEqual(json.loads(prompts.read_text(encoding="ascii"))["prompt"], PROMPT_ID)

    def test_print_and_sdk_runs_are_not_owner_corrections_unless_opted_in(self):
        """A headless `claude -p` (2026-12-01 smoke tests) ran with CLAUDE_CODE_ENTRYPOINT=sdk-cli and wrote
        sdk-cli records; an agent could send owner corrections that way."""
        def answer(entrypoint=None, tail=None):
            if tail:
                with self.transcript.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps({"type": "attachment", "entrypoint": tail, "version": "2.1.330",
                                             "userType": "external", "sessionId": SESSION}) + "\n")
            env = dict(self.env, **({"CLAUDE_CODE_ENTRYPOINT": entrypoint} if entrypoint else {}))
            payload = self.payload("UserPromptSubmit", prompt="以後不要用 tabs", prompt_id=PROMPT_ID)
            code, out = self.call("UserPromptSubmit", payload, env=env)
            return self.context(json.loads(out)) if out else "", self.records()[-1]["codes"]

        for entrypoint in ("sdk-cli", "sdk-ts", "sdk-py"):
            self.assertEqual(answer(entrypoint), ("", ["skip-headless"]), entrypoint)
        self.assertFalse((self.hooks / "owner-choices").exists())
        self.assertEqual((self.ledger(), self.jobs()), ({}, []))
        # Without the variable, the newest transcript record that names an entrypoint decides.
        self.assertEqual(answer(tail="sdk-cli"), ("", ["skip-headless"]))
        self.assertEqual(self.ledger(), {})
        # The process's own variable wins over the transcript: an interactive resume of a print session.
        context, codes = answer("cli")
        self.assertIn(hook.NOTICE_LONG, context)
        self.assertNotIn("skip-headless", codes)
        for path in self.state().glob("ledger/*.json"):
            path.write_text(json.dumps(dict(json.loads(path.read_text("ascii")), state="none", queued_at=0)), "ascii")
        context, codes = answer(tail="claude-desktop")
        self.assertIn("已重新排入", context)
        # An explicit opt-in in hooks.json counts print and SDK runs as the owner's prompts again.
        self.write_config(headless_human=True)
        for path in self.state().glob("ledger/*.json"):
            path.write_text(json.dumps(dict(json.loads(path.read_text("ascii")), state="none", queued_at=0)), "ascii")
        context, codes = answer("sdk-cli")
        self.assertIn("已重新排入", context)
        self.assertNotIn("skip-headless", codes)
        self.assertEqual(len(self.jobs()), 3)

    def test_an_inherited_entrypoint_queues_but_a_machine_prompt_leaves_no_hold(self):
        """CLAUDE_CODE_ENTRYPOINT is inherited and caller-set: an agent's `env -u CLAUDECODE claude -p` keeps the
        Code tab's claude-desktop, so skip-headless cannot catch it. The worker's G3 (turnOrigin sdk) is the gate,
        and its not-human answer undoes the hook's row, so the owner's own identical correction is queued again."""
        env = dict(self.env, CLAUDE_CODE_ENTRYPOINT="claude-desktop")

        def answer():
            payload = self.payload("UserPromptSubmit", prompt="以後不要用 tabs", prompt_id=PROMPT_ID)
            code, out = self.call("UserPromptSubmit", payload, env=env)
            return self.context(json.loads(out)) if out else "", self.records()[-1]["codes"]

        context, codes = answer()
        self.assertIn(hook.NOTICE_LONG, context)
        self.assertNotIn("skip-headless", codes)
        (fp, row), = self.ledger().items()
        self.assertEqual(row["state"], "tentative")
        real_worker._rejected(str(self.state()), fp, "not-human", time.time())
        self.assertEqual(self.ledger(), {})
        context, _ = answer()
        self.assertIn(hook.NOTICE_LONG, context)
        self.assertNotIn("24 小時內", context)
        # A requeue after an old result goes back to that result, not to a fresh gate-rejected hold.
        path = self.state() / "ledger" / (fp + ".json")
        path.write_text(json.dumps(dict(json.loads(path.read_text("ascii")), state="none", queued_at=0)), "ascii")
        context, _ = answer()
        self.assertIn("已重新排入", context)
        real_worker._rejected(str(self.state()), fp, "not-human", time.time())
        self.assertEqual(self.ledger()[fp]["state"], "none")
        self.assertNotIn("queued_at", self.ledger()[fp])
        context, _ = answer()
        self.assertIn("已重新排入", context)
        self.assertEqual(len(self.jobs()), 4)

    def test_due_work_starts_the_worker(self):
        self.prompt("請把輸出檔名改成小寫")
        self.worker.spawn.assert_not_called()
        self.call("SessionEnd", self.payload("SessionEnd", reason="other"))
        self.worker.spawn.reset_mock()
        self.prompt("請把輸出檔名改成小寫")
        self.worker.spawn.assert_called_once_with(str(self.config))
        self.assertIn("worker-spawn", self.records()[-1]["codes"])
        # A worker that kept an event rewrote it in its own form (not_before, no due): still overdue work.
        [(name, _)] = self.spool_files()
        folder = next(self.state().glob("spool/*"))
        (folder / name).write_text(json.dumps({"event": "session-end", "at": 1.0, "not_before": 61.0}), encoding="utf-8")
        self.worker.spawn.reset_mock()
        self.prompt("請把輸出檔名改成小寫")
        self.worker.spawn.assert_called_once_with(str(self.config))
        (folder / name).write_text(json.dumps({"event": "stop", "at": 1.0, "not_before": time.time() + 600}),
                                   encoding="utf-8")
        self.worker.spawn.reset_mock()
        self.prompt("請把輸出檔名改成小寫")
        self.worker.spawn.assert_not_called()
        # A worker that already runs is told apart from a fresh start in the hook log.
        self.worker.spawn.return_value = None
        self.call("SessionEnd", self.payload("SessionEnd", reason="other"))
        self.assertEqual(self.records()[-1]["codes"], ["worker-running"])
        self.worker.spawn.return_value = False
        self.call("SessionEnd", self.payload("SessionEnd", reason="other"))
        self.assertEqual(self.records()[-1]["codes"], ["worker-not-started"])

    def test_blocked_or_failing_distiller_warns_once_a_day(self):
        self.assertNotIn("systemMessage", self.prompt("以後不要用 tabs"))
        status = self.state() / "status.json"
        for value in ({"blocked": "not-logged-in", "failures": 0}, {"blocked": None, "failures": 3}):
            for notice in self.state().glob("prompt-state/notice-*"):
                notice.unlink()
            status.write_text(json.dumps(value), encoding="ascii")
            first, second = self.prompt("請把輸出檔名改成小寫"), self.prompt("請把輸出檔名改成小寫")
            self.assertIn("neuron-hands hook-status", first["systemMessage"])
            self.assertNotIn("hookSpecificOutput", first)
            self.assertIsNone(second)
        status.write_text(json.dumps({"blocked": None, "failures": 2}), encoding="ascii")
        for notice in self.state().glob("prompt-state/notice-*"):
            notice.unlink()
        self.assertIsNone(self.prompt("請把輸出檔名改成小寫"))

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@neuron-hands.invalid",
                               "-c", "core.autocrlf=false", "-C", str(self.repo), *args], cwd=self.base, env=self.env,
                              check=True, capture_output=True).stdout.decode("utf-8").strip()

    def commit(self, files, message="fixture", listed=True):
        """Commit topic files ({path: [entry, ...] or None}) to the synthetic pool; returns the new HEAD.

        listed records the commit in Agents Neuron Hands' own commit log, as an approval does (design 4.5)."""
        if not (self.repo / ".git").exists():
            self.repo.mkdir(exist_ok=True)
            self.git("init", "-q", "-b", "main")
            (self.repo / ".claudex-memory").write_text("synthetic\n", encoding="utf-8")
            self.git("add", ".claudex-memory")
        for path, entries in files.items():
            target = self.repo / path
            if entries is None:
                self.git("rm", "-q", path)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(pool.format_topic([pool.validate(e, stored=True) for e in entries]).encode("utf-8"))
            self.git("add", path)
        self.git("commit", "-q", "-m", message)
        head = self.git("rev-parse", "HEAD")
        if listed:
            from neuron_hands import repository
            repository.record_commits(self.repo, [head], "approval")
        return head

    def entry(self, id, **changes):
        return dict(dict(id=id, topic="export", type="acceptance", scope="global", title=f"Title {id}",
                         body=f"Body {id}.", source_ref="fixture", why="w", applies="a", excludes="", evidence="e",
                         proposed_at="2026-11-29T08:00:00Z", approved_at="2026-11-29T08:05:00Z"),
                    **changes)

    def prompt_state(self, session=SESSION):
        return json.loads((self.state() / "prompt-state" / (hook._key(session) + ".json")).read_text(encoding="ascii"))

    def real_pool(self, *entries):
        """A real memory pool (init, then owner proposals) for auto-recall (decision F)."""
        from neuron_hands import repository
        owner = {"actor": "owner", "channel": "owner-cli", "scopes": ["global", "project:m1-demo", "project:other"]}
        repository.dispatch("init", self.repo, owner, {})
        for n, item in enumerate(entries):
            base = dict(topic="export", type="lesson", scope="global", source_ref="fixture", applies="delivery",
                        excludes="", evidence="seen in a fixture run", why="learned in a fixture run",
                        background="a synthetic export", purpose="readable reports", basis="observed")
            pool.dispatch("propose", self.repo, owner, {"event_id": f"seed-{n}", "entry": dict(base, **item)})

    def test_auto_recall_injects_matching_entries_once_per_session(self):
        self.real_pool({"id": "csv-bom", "title": "CSV for Excel needs a UTF-8 BOM",
                        "body": "Write CSV exports for Excel as UTF-8 with BOM so Chinese text stays readable."},
                       {"id": "tabs", "topic": "style", "title": "Indent with spaces", "body": "Never use tabs."},
                       {"id": "secret-plan", "scope": "project:other", "title": "Other project CSV export BOM",
                        "body": "CSV export BOM for Excel in the other project."},
                       {"id": "lint-csv", "scope": "project:m1-demo", "title": "CSV export lint in demo",
                        "body": "Run the CSV export lint before Excel delivery."})
        text = self.context(self.prompt("How do I export a CSV for Excel without broken Chinese?"))
        self.assertTrue(text.startswith("Agents Neuron Hands 記憶"), text)
        self.assertIn("neuron-hands-memory", text)
        self.assertIn("- csv-bom「CSV for Excel needs a UTF-8 BOM」trust=provisional basis=observed disputed=false：", text)
        self.assertIn("lint-csv", text)  # this project's scope
        self.assertNotIn("secret-plan", text)  # another project's scope
        self.assertNotIn("tabs", text)  # not relevant
        self.assertLessEqual(len(text), 1200)
        end = self.records()[-1]
        self.assertIn("recall-injected", end["codes"])
        self.assertEqual(end["recall"], {"n": 2, "chars": len(text)})
        stored = "".join(p.read_text(encoding="utf-8", errors="replace") for p in self.hooks.rglob("*.json*"))
        self.assertNotIn("Excel", stored)  # the ledger and state hold IDs, digests and codes only
        # The same entries are not injected twice in one session; a new session gets them again.
        self.assertNotIn("csv-bom", self.context(self.prompt("Export a CSV for Excel again")))
        self.assertIn("recall-repeat", self.records()[-1]["codes"])
        self.assertIn("csv-bom", self.context(self.prompt("Export a CSV for Excel again", session="s-2")))
        # A changed entry comes back.
        from neuron_hands import repository
        owner = {"actor": "owner", "channel": "owner-cli", "scopes": ["global"]}
        head = repository.head(self.repo)
        changed = {"event_id": "fix", "base": head, "entry": dict(
            id="csv-bom", topic="export", type="lesson", scope="global", source_ref="fixture", applies="delivery",
            excludes="", evidence="seen twice", why="learned in a fixture run",
            background="a synthetic export", purpose="readable reports", basis="observed",
            title="CSV for Excel needs a UTF-8 BOM", body="Write CSV exports for Excel as UTF-8 with BOM; check in Excel.")}
        self.assertEqual(pool.dispatch("propose", self.repo, owner, changed)["status"], "pending")  # conflict gate
        review = pool.dispatch("preview", self.repo, owner, {"event_id": "fix"})
        pool.dispatch("approve", self.repo, owner, {"event_id": "fix", "digest": review["digest"]})
        again = self.context(self.prompt("Export a CSV for Excel again"))
        self.assertIn("csv-bom", again)
        self.assertNotIn("lint-csv", again)

    def test_auto_recall_skips_choices_machine_prompts_and_can_be_turned_off(self):
        self.real_pool({"id": "csv-bom", "title": "CSV for Excel needs a UTF-8 BOM",
                        "body": "Write CSV exports for Excel as UTF-8 with BOM."})
        for text, code in (("第 1 筆核准", "recall-skip-choice"), ("同意 KMNP", "recall-skip-choice")):
            self.assertEqual(self.context(self.prompt(text)), "")
            self.assertIn(code, self.records()[-1]["codes"])
        self.assertEqual(self.context(self.prompt("<task-notification>CSV Excel BOM export</task-notification>")), "")
        self.assertFalse([c for c in self.records()[-1]["codes"] if c.startswith("recall")])
        headless = self.payload("UserPromptSubmit", prompt="CSV Excel BOM export", prompt_id=PROMPT_ID)
        self.assertEqual(self.call("UserPromptSubmit", headless, env=dict(self.env, CLAUDE_CODE_ENTRYPOINT="sdk-cli")),
                         (0, b""))
        for off in ({"off": True}, {"enabled": False}, False):
            self.write_config(recall=off)
            self.assertEqual(self.context(self.prompt("CSV Excel BOM export", session=f"off-{off}")), "")
            self.assertIn("recall-off", self.records()[-1]["codes"])
        # limit and max_chars come from hooks.json.
        self.write_config(recall={"limit": 1, "max_chars": 400}, agent_call={"repo": "'py' -I -m neuron_hands --repo 'p'"})
        text = self.context(self.prompt("CSV Excel BOM export", session="small"))
        self.assertLessEqual(len(text), 400)
        self.assertIn("csv-bom", text)
        self.assertIn("'py' -I -m neuron_hands --repo 'p'", text)

    def test_auto_recall_fails_soft_on_timeout_and_error(self):
        self.real_pool({"id": "csv-bom", "title": "CSV for Excel needs a UTF-8 BOM",
                        "body": "Write CSV exports for Excel as UTF-8 with BOM."})
        from neuron_hands import search
        with patch.object(hook, "RECALL_BUDGET", 0.2), \
                patch.object(search, "dispatch", side_effect=lambda *a: time.sleep(1.5)):
            self.assertEqual(self.context(self.prompt("CSV Excel BOM export")), "")
        self.assertIn("recall-timeout", self.records()[-1]["codes"])
        with patch.object(search, "dispatch", side_effect=OSError("synthetic")):
            self.assertEqual(self.context(self.prompt("CSV Excel BOM export")), "")
        end = self.records()[-1]
        self.assertIn("recall-error-OSError", end["codes"])
        self.assertEqual((end["status"], end["error"]), ("ok", None))
        self.assertNotIn("synthetic", json.dumps(end))

    def test_auto_recall_outside_the_allowlist_reads_global_only(self):
        """Decision F: recall runs in every folder where the hooks run; outside the allowlist only global entries."""
        self.real_pool({"id": "csv-bom", "title": "CSV for Excel needs a UTF-8 BOM",
                        "body": "Write CSV exports for Excel as UTF-8 with BOM."},
                       {"id": "lint-csv", "scope": "project:m1-demo", "title": "CSV export lint in demo",
                        "body": "Run the CSV export lint before Excel delivery."})
        elsewhere = self.base / "elsewhere"
        elsewhere.mkdir()
        payload = self.payload("UserPromptSubmit", cwd=str(elsewhere), prompt="Export a CSV for Excel",
                               prompt_id=PROMPT_ID)
        code, out = self.call("UserPromptSubmit", payload)
        text = json.loads(out)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("csv-bom", text)
        self.assertNotIn("lint-csv", text)
        [end] = self.records()
        self.assertEqual((end["phase"], end["outside"], end["codes"]), ("end", True, ["recall-injected"]))
        self.assertNotIn(str(elsewhere).replace("\\", "/"), json.dumps(end).replace("\\\\", "/"))
        # Probe mode outside the allowlist stays silent and unrecorded.
        self.write_config(mode="probe")
        self.assertEqual(self.call("UserPromptSubmit", dict(payload, session_id="s-3")), (0, b""))
        self.assertEqual(len(self.records()), 1)

    def test_head_comes_from_ref_files(self):
        head = self.commit({"rules/export.md": [self.entry("tone")]})
        self.assertEqual(hook._head(str(self.repo)), head)
        self.git("pack-refs", "--all")
        self.assertFalse((self.repo / ".git" / "refs" / "heads" / "main").exists())
        self.assertEqual(hook._head(str(self.repo)), head)
        self.git("checkout", "-q", "--detach")
        self.assertEqual(hook._head(str(self.repo)), head)
        linked = self.base / "linked"
        linked.mkdir()
        (linked / ".git").write_text(f"gitdir: {self.repo / '.git'}\n", encoding="utf-8")
        self.assertEqual(hook._head(str(linked)), head)
        self.assertIsNone(hook._head(str(self.base / "nowhere")))
        (self.repo / ".git" / "HEAD").write_text("ref: refs/heads/../../escape\n", encoding="utf-8")
        self.assertIsNone(hook._head(str(self.repo)))

    def test_freshness_injects_active_visible_versions_and_revokes_the_rest(self):
        first = self.commit({"rules/export.md": [self.entry("tone"), self.entry("lint", scope="project:m1-demo")]})
        real_run, calls = subprocess.run, []

        def counted(*args, **kwargs):
            calls.append(args[0])
            return real_run(*args, **kwargs)

        with patch.object(subprocess, "run", counted):
            self.assertIsNone(self.prompt("請把輸出檔名改成小寫"))
            self.assertEqual(self.prompt_state()["seen_head"], first)
            self.assertIsNone(self.prompt("請把輸出檔名改成小寫"))
        self.assertEqual(calls, [])
        second = self.commit({"rules/export.md": [self.entry("tone", body="新的語氣規則。"), self.entry("lint", scope="project:m1-demo"),
                                                  self.entry("hidden", scope="project:other")],
                              "preferences/reply.md": [self.entry("reply", topic="reply", type="preference",
                                                                  title="Reply\nin  zh-TW")]})
        with patch.object(subprocess, "run", counted):
            context = self.context(self.prompt("請把輸出檔名改成小寫"))
        # One diff, one rev-list for the commit-log check (design 4.5) and one cat-file batch.
        self.assertEqual([call[call.index("-C") + 2] for call in calls], ["diff", "rev-list", "cat-file"])
        self.assertIn("取代先前讀過的內容", context)
        # Owner condition 1: the header says how to treat the entry (approved 2026-11-29: the owner's rule).
        self.assertIn(f"- tone（global，版本 {second[:12]}；{CONFIRMED}）Title tone\n新的語氣規則。", context)
        self.assertIn("- reply（global，版本", context)
        self.assertIn("Reply in zh-TW", context)
        for absent in ("lint", "hidden"):
            self.assertNotIn(absent, context)
        state = self.prompt_state()
        self.assertEqual((state["seen_head"], state["prompt"]), (second, PROMPT_ID))
        self.assertEqual(state["notified"], {"reply": {"path": "preferences/reply.md", "commit": second},
                                             "tone": {"path": "rules/export.md", "commit": second}})
        news = [self.entry(f"new-{n}", body=f"{n}" * 1000) for n in range(4)]
        third = self.commit({"rules/export.md": [self.entry("tone", status="disabled"), self.entry("hidden", scope="project:other"),
                                                 self.entry("lint", scope="project:other"), *news],
                             "preferences/reply.md": None})
        context = self.context(self.prompt("請把輸出檔名改成小寫"))
        lines = context.split("\n")
        for gone in ("tone", "lint", "reply"):
            self.assertIn(f"Agents Neuron Hands：{gone} 已不再適用，請停止使用", lines)
        self.assertNotIn("hidden", context)
        blocks = ["- " + block.split("\nAgents Neuron Hands")[0] for block in context.split("\n- ") if block.startswith("new-")]
        self.assertEqual([block[:7] for block in blocks], ["- new-0", "- new-1", "- new-2"])
        self.assertTrue(all(len(block) <= 800 for block in blocks))
        self.assertLessEqual(sum(len(block) for block in blocks), 2400)
        self.assertIn("只列 ID：new-3", context)
        self.assertEqual(self.prompt_state()["seen_head"], third)
        self.assertEqual(set(self.prompt_state()["notified"]), {"new-0", "new-1", "new-2"})

    def test_seen_head_moves_only_after_output_and_resets_on_unknown_commits(self):
        first = self.commit({"rules/export.md": [self.entry("tone")]})
        self.prompt("請把輸出檔名改成小寫")
        second = self.commit({"rules/export.md": [self.entry("tone", body="改過")]})
        with patch.object(hook, "_emit", side_effect=OSError("pipe closed")):
            self.call("UserPromptSubmit", self.payload("UserPromptSubmit", prompt="hi", prompt_id=PROMPT_ID))
        self.assertEqual(self.prompt_state()["seen_head"], first)
        self.assertIn("改過", self.context(self.prompt("hi")))
        self.assertEqual(self.prompt_state()["seen_head"], second)
        path = self.state() / "prompt-state" / (hook._key(SESSION) + ".json")
        path.write_text(json.dumps(dict(self.prompt_state(), seen_head="1" * 40)), encoding="ascii")
        self.assertIsNone(self.prompt("hi"))
        self.assertEqual(self.prompt_state()["seen_head"], second)
        self.assertIn("fresh-reset", self.records()[-1]["codes"])
        # A correction and a freshness notice share one object.
        self.commit({"rules/export.md": [self.entry("tone", body="第三版")]})
        context = self.context(self.prompt("以後不要用 tabs"))
        self.assertIn(hook.NOTICE_LONG, context)
        self.assertIn("第三版", context)

    def test_freshness_skips_entries_from_commits_neuron_hands_did_not_make(self):
        self.commit({"rules/export.md": [self.entry("tone"), self.entry("lint")],
                     "preferences/reply.md": [self.entry("reply", topic="reply", type="preference")]})
        self.prompt("hi")
        # A hand-made commit changes reply and disables lint; then an approval changes tone.
        self.commit({"rules/export.md": [self.entry("tone"), self.entry("lint", status="disabled")],
                     "preferences/reply.md": [self.entry("reply", topic="reply", type="preference", body="偷改的版本。")]},
                    listed=False)
        head = self.commit({"rules/export.md": [self.entry("tone", body="核准的新版。"), self.entry("lint", status="disabled")]})
        context = self.context(self.prompt("hi"))
        self.assertIn("核准的新版。", context)
        for absent in ("偷改的版本", "reply", "lint"):
            self.assertNotIn(absent, context)
        self.assertIn("unlisted-1", self.records()[-1]["codes"])
        self.assertEqual(self.prompt_state()["seen_head"], head)
        self.assertEqual(set(self.prompt_state()["notified"]), {"tone"})
        # Without a commit log every commit is unlisted: the session is told nothing, and HEAD still moves.
        (self.repo / ".git" / "claudex" / "commits.jsonl").unlink()
        head = self.commit({"rules/export.md": [self.entry("tone", body="第三版。")]}, listed=False)
        self.assertIsNone(self.prompt("hi"))
        self.assertEqual(self.prompt_state()["seen_head"], head)

    def test_a_failing_unlisted_check_fails_closed_and_moves_seen_head(self):
        self.commit({"rules/export.md": [self.entry("tone")]})
        self.prompt("hi")
        # A history rewrite: HEAD now starts from a root commit outside the commit log, which has no parent.
        self.git("checkout", "-q", "--orphan", "rewritten")
        head = self.commit({"rules/export.md": [self.entry("tone", body="改寫的歷史。")]}, listed=False)
        self.assertIsNone(self.prompt("hi"))
        self.assertEqual(self.prompt_state()["seen_head"], head)
        self.assertIn("unlisted-CalledProcessError", self.records()[-1]["codes"])
        # The next prompt has nothing to check again.
        self.assertIsNone(self.prompt("hi"))
        self.assertFalse([c for c in self.records()[-1]["codes"] if c.startswith(("unlisted", "fresh"))])

    def start(self, source):
        code, out = self.call("SessionStart", self.payload("SessionStart", source=source))
        self.assertEqual(code, 0)
        return out.decode("utf-8")

    def test_session_start_compact_repeats_notified_entries_still_active_and_visible(self):
        self.commit({"rules/export.md": [self.entry("tone")]})
        self.prompt("hi")
        self.assertEqual(self.start("compact"), "")
        second = self.commit({"rules/export.md": [self.entry("tone", body="T" * 2000), self.entry("lint")],
                              "preferences/reply.md": [self.entry("reply", topic="reply", type="preference")]})
        self.prompt("hi")
        self.assertEqual(set(self.prompt_state()["notified"]), {"tone", "lint", "reply"})
        third = self.commit({"rules/export.md": [self.entry("tone", body="T" * 2000), self.entry("lint", scope="project:other")],
                             "preferences/reply.md": [self.entry("reply", topic="reply", type="preference", body="新版回覆。")]})
        text = self.start("compact")
        self.assertLessEqual(len(text), 1500)
        self.assertTrue(text.startswith("Agents Neuron Hands"), text)
        self.assertIn(f"- reply（global，版本 {third[:12]}；{CONFIRMED}）Title reply\n新版回覆。", text)
        self.assertIn("- tone（global，版本", text)
        self.assertNotIn("lint", text)
        self.assertNotIn("hookSpecificOutput", text)
        # Compact re-check moves nothing: the next prompt still reports the third commit.
        self.assertEqual(self.prompt_state()["seen_head"], second)
        self.assertIn("lint 已不再適用", self.context(self.prompt("hi")))
        for source in ("startup", "clear", "other"):
            self.assertEqual(self.start(source), "")

    def test_session_start_resume_runs_the_freshness_check(self):
        self.commit({"rules/export.md": [self.entry("tone")]})
        self.assertEqual(self.start("resume"), "")
        self.assertIn("seen_head", self.prompt_state())
        head = self.commit({"rules/export.md": [self.entry("tone", body="恢復後的新版。")]})
        text = self.start("resume")
        self.assertIn("恢復後的新版。", text)
        self.assertEqual(self.prompt_state()["seen_head"], head)
        self.assertIsNone(self.prompt("hi"))
        self.assertEqual([r["status"] for r in self.records() if r["phase"] == "end"], ["ok"] * 3)


class ClassifierTest(unittest.TestCase):
    def kinds(self, prompt):
        return [kind for kind, _, _ in hook.classify(prompt)]

    def test_every_design_marker_negative_and_verb(self):
        self.assertEqual(hook.STRONG, ("從現在起", "從今以後", "今後", "一律", "from now on", "going forward"))
        self.assertEqual(hook.WEAK, ("以後", "往後", "每次都", "永遠", "always", "every time"))
        self.assertEqual(hook.ONCE, ("這次", "這一次", "本次", "this time", "just this once"))
        self.assertEqual(hook.NEGATIVE, ("以後再說", "以後再看", "以後再處理", "這次的", "這次是", "這次有",
                                         "this time it", "this time we"))
        self.assertEqual(hook.VERBS[:9], ("不要", "改用", "應該", "必須", "記得", "don't", "should", "must", "instead"))
        self.assertEqual(hook.REFERENCES, ("這樣", "照上面", "like this"))
        for word in hook.STRONG:
            self.assertEqual(self.kinds(f"{word} 回覆一律附上來源"), ["long-term"], word)
            self.assertEqual(self.kinds(f"{word} 天氣很好"), ["long-term"], word)
        for word in hook.WEAK:
            self.assertEqual(self.kinds(f"{word} 不要用 tabs"), ["long-term"], word)
            self.assertEqual(self.kinds(f"{word} 天氣很好"), [], word)
        for word in hook.ONCE:
            self.assertEqual(self.kinds(f"{word} 不要部署"), ["once"], word)
            self.assertEqual(self.kinds(f"{word} 很順利"), [], word)
        for word in hook.NEGATIVE:
            self.assertEqual(self.kinds(f"{word} 不要部署"), [], word)
        for verb in hook.VERBS[:9]:
            self.assertEqual(self.kinds(f"以後 {verb} 這個"), ["long-term"], verb)
        for word in hook.REFERENCES:
            self.assertEqual(hook.classify(f"以後都{word}"), [("long-term", hook._normal(f"以後都{word}"), True)])

    def test_clauses_markers_carry_and_references(self):
        cases = {
            "以後不要用 tabs，這次先改用空格": [("long-term", "以後不要用tabs", False), ("once", "這次先改用空格", False)],
            "這次和以後都不要用 tabs": [("long-term", "這次和以後都不要用tabs", False), ("once", "這次和以後都不要用tabs", False)],
            "從現在起：回覆都用中文": [("long-term", "從現在起回覆都用中文", False)],
            "From now on, reply in English.": [("long-term", "fromnowonreplyinenglish", False)],
            "以後，記得先跑測試": [("long-term", "以後記得先跑測試", False)],
            "這次，不要部署": [("once", "這次不要部署", False)],
            "Just this once, you should skip the tests": [("once", "justthisonceyoushouldskipthetests", False)],
            "以後：大家好，不要用 tabs": [],
            "You should always run the tests": [("long-term", "youshouldalwaysrunthetests", False)],
            "Every time you push you must run the linter": [("long-term", "everytimeyoupushyoumustrunthelinter", False)],
            "From now on, do it like this": [("long-term", "fromnowondoitlikethis", True)],
            "照上面的格式，以後都要用": [("long-term", "以後都要用", True)],
            "以後再說不要急著改": [], "以後再看要不要改用 pnpm": [], "以後再處理不要現在改": [],
            "這次的報告不要用表格": [], "這次是測試不要部署": [], "這次有改用新版嗎": [],
            "This time it should work": [], "This time we must ship": [],
            "我永遠記不住": [], "往後幾天會比較忙": [], "這次很順利": [], "Always the same story": [],
            "": [], "   ": [],
        }
        self.assertEqual({prompt: hook.classify(prompt) for prompt in cases}, cases)

    def test_pasted_quoted_and_code_text_is_ignored_and_variants_normalize(self):
        for prompt in ("```\n以後不要用 tabs\n```", "~~~text\nFrom now on reply in English\n", "`以後不要用 tabs`",
                       "> 以後不要用 tabs", "  > From now on reply in English", "[Pasted text #1 +12 lines]",
                       "<document>\n以後不要用 tabs\n</document>", "[Image #2] 這張圖"):
            self.assertEqual(hook.classify(prompt), [], prompt)
        self.assertEqual(hook.classify("> 以後不要用 tabs\n從現在起回覆用中文"), [("long-term", "從現在起回覆用中文", False)])
        wide = hook.classify("ＦＲＯＭ　ＮＯＷ　ＯＮ，ｒｅｐｌｙ　ｉｎ　Ｅｎｇｌｉｓｈ！")
        self.assertEqual(wide, hook.classify("From now on, reply in English."))
        self.assertEqual(hook.classify("以後不要用ｔａｂｓ！"), hook.classify("以後不要用 tabs"))
        self.assertEqual(self.kinds("Always don’t push to main"), ["long-term"])

    def test_fingerprint_is_a_keyed_hmac_of_kind_scope_and_clause(self):
        import hmac
        key, other = b"k" * 32, b"x" * 32
        value = hook.fingerprint(key, "long-term", "project:m1-demo", "以後不要用tabs")
        expected = hmac.new(key, json.dumps(["long-term", "project:m1-demo", "以後不要用tabs"], ensure_ascii=False)
                            .encode("utf-8"), hashlib.sha256).hexdigest()
        self.assertEqual(value, expected)
        self.assertRegex(value, r"^[0-9a-f]{64}$")
        variants = {hook.fingerprint(other, "long-term", "project:m1-demo", "以後不要用tabs"),
                    hook.fingerprint(key, "once", "project:m1-demo", "以後不要用tabs"),
                    hook.fingerprint(key, "long-term", "project:other", "以後不要用tabs"),
                    hook.fingerprint(key, "long-term", "project:m1-demo", "以後不要用spaces")}
        self.assertEqual(len(variants | {value}), 5)


if __name__ == "__main__":
    unittest.main()
