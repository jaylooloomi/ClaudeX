"""MCP sessions bound to the hooks configuration: per-call project scopes and mode-aware instructions (design 3.10)."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from claudex import cli, mcp, repository, session


PRODUCT = Path(__file__).resolve().parents[1]
ENV = {k: v for k, v in os.environ.items()
       if k not in {"CLAUDECODE", "CLAUDE_PROJECT_DIR", "CLAUDE_CODE_SESSION_ID"}}
OWNER = {"actor": "owner", "channel": "owner-cli", "scopes": ["global", "project:m1-demo", "project:other"],
         "read_only": False, "revisions": {}}


def entry(id, scope, **changes):
    return dict(dict(id=id, topic="delivery", type="acceptance", scope=scope, title=f"Check {id}",
                     body=f"Confirm the {id} artifact exists.", why="Catch missing files", source_ref="synthetic",
                     applies="delivery", excludes="draft", evidence="synthetic check",
                     background="A synthetic delivery run", basis="observed", purpose="Catch missing artifacts"), **changes)


def request(request_id, method, params):
    return {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}


INITIALIZE = request(1, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                       "clientInfo": {"name": "synthetic-client", "version": "1"}})
READY = {"jsonrpc": "2.0", "method": "notifications/initialized"}


class McpScopeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.repo = self.root / "pool"
        self.demo = self.root / "claudex-m1" / "demo"
        self.other = self.root / "claudex-m1" / "demo2"
        self.home = self.root / "home"
        for folder in (self.demo, self.other, self.home / ".claude" / "sessions"):
            folder.mkdir(parents=True)
        cli.dispatch("init", self.repo, OWNER, {})
        for n, scope in enumerate(("global", "project:m1-demo", "project:other")):
            item = entry(f"artifact-{n}", scope)
            # Decision E: a seed applies at once unless a review gate holds it (the same title in another scope).
            if cli.dispatch("propose", self.repo, OWNER, {"event_id": f"seed-{n}", "entry": item})["status"] == "pending":
                preview = cli.dispatch("preview", self.repo, OWNER, {"event_id": f"seed-{n}"})
                cli.dispatch("approve", self.repo, OWNER, {"event_id": f"seed-{n}", "digest": preview["digest"]})
        self.state = self.root / "hooks"
        self.config = self.root / "hooks.json"
        self.write_config()
        self.env = {"CLAUDE_PROJECT_DIR": str(self.demo)}

    def write_config(self, **changes):
        data = {"mode": "capture", "repo": str(self.repo), "state_dir": str(self.state),
                "allowlist": [{"root": str(self.demo), "scope": "project:m1-demo"}], **changes}
        self.config.write_text(json.dumps(data), encoding="utf-8")

    def resolve(self, allowlist):
        # The real per-call rule with injected sources: no session record, no ancestor, CLAUDE_PROJECT_DIR last.
        return session.visible_scopes(allowlist, self.env, sessions=self.home / ".claude" / "sessions",
                                      home=self.home, processes=lambda pid: None, pid=1)

    def test_writes_are_stored_as_mcp_whatever_channel_the_launcher_passed(self):
        live = mcp.Session(self.repo, {"actor": "host", "channel": "owner-cli", "scopes": ["global"],
                                       "read_only": False, "revisions": {}}, False)
        live.receive(INITIALIZE)
        live.receive(READY)
        result = self.call(live, "propose", {"event_id": "from-mcp", "entry": entry("from-mcp", "global")})
        self.assertFalse(result.get("isError"), result)
        row = json.loads((self.repo / ".git" / "claudex" / "pool" / "event-from-mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(row["channel"], "mcp")
        squat = self.call(live, "propose", {"event_id": "undo-" + "0" * 40, "entry": entry("squat", "global")}, 3)
        self.assertTrue(squat.get("isError"))

    def open(self, read_only=False):
        live = mcp.Session(self.repo, {"actor": "host", "scopes": ["global"], "read_only": read_only, "revisions": {}},
                           read_only, config=self.config, resolve=self.resolve)
        reply = live.receive(INITIALIZE)
        live.receive(READY)
        return live, reply["result"]["instructions"]

    def call(self, live, name, arguments, number=2):
        return live.receive(request(number, "tools/call", {"name": name, "arguments": arguments}))["result"]

    def found(self, result):
        return sorted(r["id"] for r in json.loads(result["content"][0]["text"])["data"]["results"])

    def test_feedback_tool_records_outcomes_in_the_resolved_scopes_but_never_verifies(self):
        # 2026-12-07: hosts record how an entry worked out. Review 2026-12-07: a host's own passes, even from two
        # contexts, never verify (G-03); the record names its channel. The project scope is resolved per call.
        live, text = self.open()
        self.assertIn("feedback", text)
        version = repository.head(self.repo)

        def feedback(n, ident, context, **changes):
            args = dict(event_id=f"mcp-fb-{n}", id=ident, version=version, context=context, outcome="pass",
                        why="followed it", evidence="artifact present", attributable=True) | changes
            reply = self.call(live, "feedback", args, n + 10)
            return reply if reply["isError"] else json.loads(reply["content"][0]["text"])["data"]
        self.assertEqual(feedback(1, "artifact-1", "nightly delivery")["trust"], "provisional")
        self.assertEqual(feedback(2, "artifact-1", "release delivery")["trust"], "provisional")
        found = json.loads(self.call(live, "get", {"id": "artifact-1"}, 30)["content"][0]["text"])["data"]["entry"]
        self.assertEqual((found["trust"], found["basis"]), ("provisional", "observed"))
        self.assertEqual({r["channel"] for r in found["feedback"]}, {"mcp"})
        # Outside the project only global is visible; an unknown outcome is refused by the schema.
        self.env = {"CLAUDE_PROJECT_DIR": str(self.other)}
        self.assertTrue(feedback(3, "artifact-1", "elsewhere")["isError"])
        self.assertTrue(feedback(4, "artifact-0", "elsewhere", outcome="great")["isError"])
        self.assertEqual(feedback(5, "artifact-0", "elsewhere")["status"], "approved")
        # A read-only server lists no feedback tool and refuses a call to it.
        reader, text = self.open(read_only=True)
        self.assertNotIn("feedback", {t["name"] for t in reader.receive(request(9, "tools/list", {}))["result"]["tools"]})
        refused = reader.receive(request(10, "tools/call", {"name": "feedback", "arguments": {}}))
        self.assertEqual(refused["error"]["message"], "unknown tool")

    def test_each_call_resolves_the_project_and_outside_reads_global_only(self):
        live, _ = self.open()
        self.assertEqual(self.found(self.call(live, "search", {"query": "artifact"})), ["artifact-0", "artifact-1"])
        # Owner decision D: any other folder reads and proposes global only.
        self.env = {"CLAUDE_PROJECT_DIR": str(self.other)}  # a string prefix of the root is not inside it
        self.assertEqual(self.found(self.call(live, "search", {"query": "artifact"})), ["artifact-0"])
        self.assertFalse(self.call(live, "get", {"id": "artifact-0"})["isError"])
        self.assertTrue(self.call(live, "get", {"id": "artifact-1"})["isError"])
        outside = self.call(live, "propose", {"event_id": "outside", "entry": entry("x", "global")})
        self.assertFalse(outside["isError"], outside)
        # Decision E: a global entry proposed from any folder applies at once and is read everywhere.
        self.assertEqual(json.loads(outside["content"][0]["text"])["data"]["status"], "approved")
        with patch.object(mcp, "dispatch") as dispatch:
            refused = self.call(live, "propose", {"event_id": "outside-2", "entry": entry("x2", "project:m1-demo")})
        dispatch.assert_not_called()
        self.assertTrue(refused["isError"])
        self.env = {"CLAUDE_PROJECT_DIR": str(self.home / ".claude" / "spares" / "s1")}
        (self.home / ".claude" / "spares" / "s1").mkdir(parents=True)
        self.assertCountEqual(self.found(self.call(live, "search", {"query": "artifact"})), ["artifact-0", "x"])
        self.env = {}
        self.assertCountEqual(self.found(self.call(live, "search", {"query": "artifact"})), ["artifact-0", "x"])
        self.env = {"CLAUDE_PROJECT_DIR": str(self.demo / "src")}
        self.assertCountEqual(self.found(self.call(live, "search", {"query": "artifact"})), ["artifact-0", "artifact-1", "x"])
        self.assertFalse(self.call(live, "get", {"id": "artifact-1"})["isError"])
        self.assertTrue(self.call(live, "get", {"id": "artifact-2"})["isError"])
        # The allowlist is read again on every call: removing the project leaves global only at once.
        self.write_config(allowlist=[])
        self.assertCountEqual(self.found(self.call(live, "search", {"query": "artifact"})), ["artifact-0", "x"])
        # A configuration naming another pool, or one that cannot be read, still answers with no data.
        self.write_config(repo=str(self.root / "another-pool"))
        with patch.object(mcp, "dispatch") as dispatch:
            replies = [self.call(live, "search", {"query": "artifact"}), self.call(live, "get", {"id": "artifact-0"}),
                       self.call(live, "propose", {"event_id": "other-pool", "entry": entry("y", "global")})]
        dispatch.assert_not_called()
        for reply in replies:
            self.assertEqual(reply, {"content": [{"type": "text", "text": mcp.NOT_ENABLED}], "isError": False})
        self.config.write_text("{broken", encoding="utf-8")
        self.assertEqual(self.call(live, "search", {"query": "artifact"})["content"][0]["text"], mcp.NOT_ENABLED)
        self.assertEqual({t["name"] for t in live.receive(request(9, "tools/list", {}))["result"]["tools"]},
                         {"search", "get", "propose", "feedback"})

    def test_an_applied_proposal_is_pushed_by_a_detached_child_after_the_reply(self):
        # Decision E: propose only queues the push; a detached sync-due child pushes after the request returns.
        live, _ = self.open()
        with patch("claudex.worker.spawn_push") as spawn:
            self.assertFalse(self.call(live, "propose", {"event_id": "local", "entry": entry("local", "global")})["isError"])
        spawn.assert_not_called()  # no approved remote: nothing to push
        remote = str(self.root / "remote.git")
        repository.git(self.root, "init", "--bare", "-b", "main", remote)
        preview = cli.dispatch("remote-preview", self.repo, OWNER, {"remote": remote})
        cli.dispatch("remote-set", self.repo, OWNER, dict(preview, private_confirmed=True))
        with patch("claudex.worker.spawn_push") as spawn, \
                patch.object(repository, "_sync", side_effect=AssertionError("no push inside the request")):
            reply = self.call(live, "propose", {"event_id": "pushed", "entry": entry("pushed", "global")})
        data = json.loads(reply["content"][0]["text"])["data"]
        self.assertEqual((data["status"], data["push"]), ("approved", "queued"))
        spawn.assert_called_once_with(self.repo, None)
        self.assertEqual(repository.push_marker(self.repo)["head"], repository.head(self.repo))

    def test_proposals_use_the_resolved_scopes_and_the_mcp_channel(self):
        live, _ = self.open()
        self.assertTrue(self.call(live, "propose", {"event_id": "elsewhere", "entry": entry("y", "project:other")})["isError"])
        reply = self.call(live, "propose", {"event_id": "here", "entry": entry("y", "project:m1-demo")})
        self.assertFalse(reply["isError"], reply)
        record = json.loads((self.repo / ".git" / "claudex" / "pool" / "event-here.json").read_text(encoding="utf-8"))
        self.assertEqual((record["channel"], record["entry"]["scope"]), ("mcp", "project:m1-demo"))
        # Design 2.2: domains holds 1-5 names or is left out; an empty list gets a specific answer.
        for bad in ([], ["a", "b", "c", "d", "e", "f"]):
            reply = self.call(live, "propose", {"event_id": "empty", "entry": entry("z", "global", domains=bad)})
            self.assertEqual(reply, {"content": [{"type": "text", "text": mcp.DOMAINS}], "isError": True})
            self.assertEqual(self.call(live, "search", {"query": "artifact", "domains": bad})["content"][0]["text"],
                             mcp.DOMAINS)
        self.assertEqual(mcp.TOOLS["propose"]["inputSchema"]["properties"]["entry"]["properties"]["domains"],
                         {"type": "array", "items": mcp.TEXT, "minItems": 1, "maxItems": 5})

    def test_instructions_follow_mode_blocked_state_and_registration_scope(self):
        _, text = self.open()
        self.assertEqual(text, mcp.CAPTURE_INSTRUCTIONS)
        self.write_config(mode="probe")
        self.assertEqual(self.open()[1], mcp.INSTRUCTIONS)
        self.write_config(mode="capture", mcp_scope="user")
        self.assertEqual(self.open()[1], " ".join((mcp.CAPTURE_INSTRUCTIONS, mcp.USER_SCOPE, mcp.USER_PROPOSE)))
        # Capture runs only inside an enabled project, so any other folder gets the general text.
        self.env = {"CLAUDE_PROJECT_DIR": str(self.other)}
        self.assertEqual(self.open()[1], " ".join((mcp.INSTRUCTIONS, mcp.USER_SCOPE, mcp.USER_PROPOSE)))
        self.env = {"CLAUDE_PROJECT_DIR": str(self.demo)}
        from claudex import worker
        state = Path(worker.load(self.config)["state"])
        state.mkdir(parents=True)
        (state / "status.json").write_text(json.dumps({"blocked": "not-logged-in"}), encoding="utf-8")
        live, text = self.open()
        self.assertEqual(text, " ".join((mcp.INSTRUCTIONS, mcp.USER_SCOPE, mcp.USER_PROPOSE)))
        result = self.call(live, "search", {"query": "artifact"})
        self.assertEqual(result["content"][1], {"type": "text", "text": mcp.CAPTURE_OFF})
        self.assertEqual(self.found(result), ["artifact-0", "artifact-1"])
        self.assertEqual(len(self.call(live, "get", {"id": "artifact-0"})["content"]), 1)
        # The capture notice is for enabled projects only.
        self.env = {"CLAUDE_PROJECT_DIR": str(self.other)}
        self.assertEqual(len(self.call(live, "search", {"query": "artifact"})["content"]), 1)
        # An unreadable configuration falls back to the general text.
        self.config.write_text("{broken", encoding="utf-8")
        self.assertEqual(self.open()[1], mcp.INSTRUCTIONS)
        # Without a hooks configuration the launcher's scopes and the general text stay as before.
        plain = mcp.Session(self.repo, {"actor": "host", "scopes": ["global"], "read_only": False, "revisions": {}}, False)
        self.assertEqual(plain.receive(INITIALIZE)["result"]["instructions"], mcp.INSTRUCTIONS)
        plain.receive(READY)
        self.assertEqual(self.found(self.call(plain, "search", {"query": "artifact"})), ["artifact-0"])

    def test_read_only_instructions_never_ask_for_proposals(self):
        # MCP-3: a read-only server lists no propose tool, so its instructions must not ask for one.
        self.assertNotIn("propos", mcp.USER_SCOPE.lower())
        for changes in ({}, {"mode": "probe"}, {"mcp_scope": "user"}):
            self.write_config(**changes)
            live, text = self.open(read_only=True)
            self.assertNotIn("propos", text.lower())
            self.assertTrue(text.startswith(mcp.READ_ONLY_INSTRUCTIONS), text)
            self.assertEqual(text.endswith(mcp.USER_SCOPE), "mcp_scope" in changes)
            self.assertEqual({t["name"] for t in live.receive(request(9, "tools/list", {}))["result"]["tools"]},
                             {"search", "get"})
        plain = mcp.Session(self.repo, {"actor": "host", "scopes": ["global"], "read_only": True, "revisions": {}}, True)
        self.assertEqual(plain.receive(INITIALIZE)["result"]["instructions"], mcp.READ_ONLY_INSTRUCTIONS)
        # A writable server keeps asking for distilled proposals.
        self.assertIn("propos", self.open()[1].lower())
        self.assertTrue(self.open()[1].endswith(mcp.USER_PROPOSE))

    def test_batches_follow_the_negotiated_protocol_version(self):
        # MCP-2: 2025-03-26 requires JSON-RPC batches; later versions removed them, earlier ones never had them.
        def start(version):
            live = mcp.Session(self.repo, {"actor": "host", "scopes": ["global"], "read_only": False,
                                           "revisions": {}}, False)
            init = request(1, "initialize", dict(INITIALIZE["params"], protocolVersion=version))
            self.assertEqual(live.handle(init)["result"]["protocolVersion"], version)
            return live
        live = start("2025-03-26")
        replies = live.handle([READY, request(2, "tools/list", {}), {"jsonrpc": "2.0", "method": "notifications/x"},
                               request(3, "tools/call", {"name": "search", "arguments": {"query": "artifact"}}),
                               request(4, "nope", {}), 7, INITIALIZE])
        self.assertEqual([r["id"] for r in replies], [2, 3, 4, None, 1])
        self.assertEqual({t["name"] for t in replies[0]["result"]["tools"]}, {"search", "get", "propose", "feedback"})
        self.assertEqual(self.found(replies[1]["result"]), ["artifact-0"])
        self.assertEqual([r["error"]["code"] for r in replies[2:]], [-32601, -32600, -32600])
        self.assertIsNone(live.handle([{"jsonrpc": "2.0", "method": "notifications/x"}]))
        self.assertEqual(live.handle([])["error"]["code"], -32600)
        # An initialize request is never part of a batch, so a batch before it is refused as a whole.
        fresh = mcp.Session(self.repo, {"actor": "host", "scopes": ["global"], "read_only": False, "revisions": {}},
                            False)
        self.assertEqual(fresh.handle([INITIALIZE])["error"]["code"], -32600)
        self.assertEqual(fresh.state, "new")
        for version in ("2025-11-25", "2025-06-18", "2024-11-05"):
            live = start(version)
            live.handle(READY)
            self.assertEqual(live.handle([request(2, "tools/list", {})]),
                             {"jsonrpc": "2.0", "id": None,
                              "error": {"code": -32600, "message": "batch requests are not supported"}})
        # Over stdio a batch gets one array frame; a batch of notifications gets no frame at all.
        frames = [request(1, "initialize", dict(INITIALIZE["params"], protocolVersion="2025-03-26")),
                  [READY], [request(2, "ping", {}), request(3, "tools/list", {})], request(4, "ping", {})]
        run = subprocess.run([sys.executable, "-m", "claudex", "--repo", str(self.repo), "mcp"],
                             input="".join(json.dumps(f) + "\n" for f in frames), cwd=PRODUCT,
                             env=dict(ENV, USERPROFILE=str(self.home), HOME=str(self.home)), capture_output=True,
                             text=True, encoding="utf-8", timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        init, batch, ping = (json.loads(line) for line in run.stdout.splitlines())
        self.assertEqual([r["id"] for r in batch], [2, 3])
        self.assertEqual((batch[0]["result"], ping["result"]), ({}, {}))

    def test_cli_passes_the_hooks_configuration_to_the_server(self):
        frames = "".join(json.dumps(f) + "\n" for f in (INITIALIZE, READY, request(2, "tools/call", {
            "name": "search", "arguments": {"query": "artifact"}})))
        command = [sys.executable, "-m", "claudex", "--repo", str(self.repo), "--config", str(self.config), "mcp"]
        # The temporary home keeps project resolution away from the real ~/.claude/sessions.
        for folder, instructions, expected in ((self.demo, mcp.CAPTURE_INSTRUCTIONS, ["artifact-0", "artifact-1"]),
                                               (self.other, mcp.INSTRUCTIONS, ["artifact-0"])):
            env = dict(ENV, USERPROFILE=str(self.home), HOME=str(self.home), CLAUDE_PROJECT_DIR=str(folder))
            run = subprocess.run(command, input=frames, cwd=PRODUCT, env=env, capture_output=True, text=True,
                                 encoding="utf-8", timeout=30)
            self.assertEqual(run.returncode, 0, run.stderr)
            init, reply = (json.loads(line) for line in run.stdout.splitlines())
            self.assertEqual(init["result"]["instructions"], instructions)
            self.assertEqual(self.found(reply["result"]), expected)
        run = subprocess.run([sys.executable, "-m", "claudex", "--repo", str(self.repo), "--config", str(self.config),
                              "search", "--json", '{"query": "x"}'], cwd=PRODUCT, env=ENV, capture_output=True,
                             text=True, encoding="utf-8", timeout=30)
        self.assertEqual(run.returncode, 2)
        self.assertIn("--config applies to", run.stderr)


if __name__ == "__main__":
    unittest.main()
