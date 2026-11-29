"""Claude Code hook events with synthetic stdin and transcripts shaped like Claude Code 2.1.309."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from claudex import hook


PRODUCT = Path(__file__).resolve().parents[1]
ENV = {k: v for k, v in os.environ.items()
       if k not in {"CLAUDECODE", "CLAUDE_PROJECT_DIR", "CLAUDEX_WORKER", "CLAUDEX_DISTILLER"}}
SESSION = "6f1c2a9e-3b7d-4c55-9a10-2f4e8d6b7c31"
PROMPT_ID = "0b9e4d2c-1a7f-4e3b-8c6d-5f2a9b8e7d10"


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
        self.env = dict(ENV, USERPROFILE=str(self.home), HOME=str(self.home))
        patcher = patch.object(hook, "WATCHDOG", dict.fromkeys(hook.WATCHDOG, 60.0))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.exit = Mock()
        patcher = patch.object(hook, "_exit", self.exit)
        patcher.start()
        self.addCleanup(patcher.stop)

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
        self.config.unlink()
        self.assertEqual(self.call("UserPromptSubmit", self.payload("UserPromptSubmit", prompt="hi")), (0, b""))
        self.config.write_text("{not json", encoding="utf-8")
        self.assertEqual(self.call("Stop", self.payload("Stop")), (0, b""))
        self.assertFalse(self.hooks.exists())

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
        command = [sys.executable, "-X", "utf8", "-m", "claudex.hook", "--config", str(self.config),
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


if __name__ == "__main__":
    unittest.main()
