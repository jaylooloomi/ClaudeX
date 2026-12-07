"""Synthetic end-to-end checks through the same CLI and stdio entry points hosts use."""
import ast
import asyncio
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from claudex import cli, mcp, pool, repository


PRODUCT = Path(__file__).resolve().parents[1]
ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
ENTRY = {
    "id": "verify-output", "topic": "delivery", "type": "acceptance", "scope": "global",
    "title": "Check artifact", "body": "Confirm the output exists.", "why": "Catch missing files",
    "source_ref": "synthetic-file-test", "applies": "delivery", "excludes": "draft",
    "evidence": "synthetic output existence check",
    "background": "A synthetic delivery run", "basis": "observed", "purpose": "Catch missing artifacts before delivery",
}


def inbox_file(item, body="Confirm the output exists."):
    """An inbox candidate as RULES.md tells agents to write it."""
    return ("---\n" + json.dumps({"intent": "candidate", "entry": item}) + "\n---\n" + body + "\n").encode("utf-8")


def request(request_id, method, params):
    return {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}


def initialize():
    return request(1, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                      "clientInfo": {"name": "synthetic-client", "version": "1"}})


READY = {"jsonrpc": "2.0", "method": "notifications/initialized"}


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.repo = Path(work.name) / "synthetic-pool"
        self.cmd = [sys.executable, "-m", "claudex", "--repo", str(self.repo)]
        self.cli("init", {})

    def cli(self, name, args, *flags, expect=0):
        result = subprocess.run([*self.cmd, *flags, name, "--file", "-"], input=json.dumps(args),
                                cwd=PRODUCT, env=ENV, capture_output=True, text=True, encoding="utf-8", timeout=20)
        self.assertEqual(result.returncode, expect, result.stderr)
        if expect:
            return result.stderr
        return result.stdout if name == "export" else json.loads(result.stdout)

    def wire(self, requests, *flags):
        data = "".join((line if isinstance(line, str) else json.dumps(line)) + "\n" for line in requests)
        result = subprocess.run([*self.cmd, *flags, "mcp"], cwd=PRODUCT, env=ENV, input=data,
                                text=True, encoding="utf-8", capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()]

    def test_real_stdio_errors_permissions_and_restart(self):
        proposal = {"event_id": "synthetic-check", "entry": ENTRY}
        def call(i, name, args):
            return request(i, "tools/call", {"name": name, "arguments": args})
        frames = self.wire([
            "{", request(0, "tools/list", {}), initialize(), READY, request(2, "tools/list", {}),
            call(3, "propose", proposal), call(4, "search", {"query": "artifact"}),
            call(5, "approve", {}), call(6, "search", {"query": "artifact", "scopes": ["project:other"]}),
            call(7, "propose", {**proposal, "entry": {**ENTRY, "scope": "project:other"}}),
        ])
        self.assertEqual(frames[0]["error"]["code"], -32700)
        self.assertEqual(frames[1]["error"]["code"], -32002)
        self.assertEqual(frames[2]["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual({t["name"] for t in frames[3]["result"]["tools"]}, {"search", "get", "propose", "feedback"})
        self.assertFalse(frames[4]["result"]["isError"])
        # Decision E: the proposal hits no review gate, so it applied at once and the next search finds it.
        approved = json.loads(frames[4]["result"]["content"][0]["text"])["data"]
        self.assertEqual(approved["status"], "approved")
        found = json.loads(frames[5]["result"]["content"][0]["text"])["data"]["results"]
        self.assertEqual([row["id"] for row in found], [ENTRY["id"]])
        self.assertEqual(frames[6]["error"]["code"], -32602)
        self.assertTrue(frames[7]["result"]["isError"])
        self.assertTrue(frames[8]["result"]["isError"])
        restarted = self.wire([initialize(), READY, request(2, "tools/list", {}),
                               call(3, "get", {"id": ENTRY["id"]}),
                               call(4, "propose", proposal)], "--read-only")
        self.assertEqual({t["name"] for t in restarted[1]["result"]["tools"]}, {"search", "get"})
        detail = json.loads(restarted[2]["result"]["content"][0]["text"])["data"]
        self.assertEqual(detail["entry"]["body"], ENTRY["body"])
        self.assertEqual(detail["version"], approved["version"])
        self.assertEqual(restarted[3]["error"]["code"], -32602)
        markdown = self.cli("export", {"query": "artifact"})
        self.assertIn(ENTRY["body"], markdown)
        self.assertIn(approved["version"], markdown)
        self.assertIn("JSON object", self.cli("search", [], expect=1))
        self.assertIn("write access", self.cli("approve", {}, "--read-only", expect=2))

    @unittest.skipUnless(importlib.util.find_spec("mcp"), "optional reference MCP Python SDK unavailable")
    def test_reference_sdk_same_session_refresh(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def run():
            params = StdioServerParameters(command=self.cmd[0], args=[*self.cmd[1:], "mcp"], cwd=PRODUCT)
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as client:
                    initialized = await client.initialize()
                    self.assertEqual(initialized.serverInfo.name, "claudex")
                    self.assertIn("get", [t.name for t in (await client.list_tools()).tools])
                    versions = []
                    for number, body in enumerate([ENTRY["body"], "Verify the output and its type."]):
                        event_id = f"sdk-correction-{number}"
                        proposed = await client.call_tool("propose", {"event_id": event_id,
                                                          "entry": {**ENTRY, "body": body}})
                        self.assertFalse(proposed.isError, proposed.content)
                        # Decision E: the new entry applies at once; the body change waits behind the conflict
                        # gate until the owner approves it.
                        if json.loads(proposed.content[0].text)["data"]["status"] == "pending":
                            review = self.cli("preview", {"event_id": event_id})
                            self.cli("approve", {"event_id": event_id, "digest": review["digest"]})
                        latest = await client.call_tool("get", {"id": ENTRY["id"]})
                        self.assertFalse(latest.isError)
                        data = json.loads(latest.content[0].text)["data"]
                        self.assertEqual(data["entry"]["body"], body)
                        versions.append(data["version"])
                    self.assertNotEqual(*versions)

        asyncio.run(asyncio.wait_for(run(), timeout=45))

    def test_hidden_ids_reply_only_the_conflict_gate(self):
        # CORE-9 as amended by decision E: a host learns only that the ID is taken, never what holds it.
        seeded = {**ENTRY, "scope": "project:demo"}
        self.assertEqual(self.cli("propose", {"event_id": "seed", "entry": seeded}, "--scope", "project:demo")["status"],
                         "approved")
        empty = self.repo.parent / "empty-pool"
        subprocess.run([sys.executable, "-m", "claudex", "--repo", str(empty), "init", "--json", "{}"],
                       cwd=PRODUCT, env=ENV, check=True, capture_output=True)
        frames = "".join(json.dumps(f) + "\n" for f in (initialize(), READY, request(2, "tools/call", {
            "name": "propose", "arguments": {"event_id": "probe", "entry": ENTRY}})))
        replies = []
        for repo in (self.repo, empty):
            run = subprocess.run([sys.executable, "-m", "claudex", "--repo", str(repo), "mcp"], input=frames,
                                 cwd=PRODUCT, env=ENV, capture_output=True, text=True, encoding="utf-8", timeout=20)
            replies.append(run.stdout.splitlines()[1])
        hidden, absent = (json.loads(json.loads(reply)["result"]["content"][0]["text"])["data"] for reply in replies)
        self.assertEqual(hidden, {"event_id": "probe", "id": ENTRY["id"], "status": "pending", "gates": ["conflict"]})
        self.assertEqual((absent["status"], set(absent)), ("approved", {"event_id", "id", "status", "version"}))

    def test_server_survives_out_of_range_timestamp(self):
        frames = self.wire([initialize(), READY, request(2, "tools/call", {"name": "search", "arguments": {
            "query": "x", "since": "0001-01-01T00:00:00+14:00"}}), request(3, "ping", {})])
        self.assertTrue(frames[1]["result"]["isError"])
        self.assertEqual(frames[2], {"jsonrpc": "2.0", "id": 3, "result": {}})

    def test_unexpected_failures_keep_the_session(self):
        session = mcp.Session(self.repo, {"actor": "host", "scopes": ["global"], "read_only": False, "revisions": {}}, False)
        session.receive(initialize())
        session.receive(READY)
        with patch.object(mcp, "dispatch", side_effect=ZeroDivisionError("synthetic defect")):
            reply = session.receive(request(2, "tools/call", {"name": "search", "arguments": {"query": "x"}}))
        self.assertTrue(reply["result"]["isError"])
        self.assertNotIn("synthetic", json.dumps(reply))
        with patch.object(session, "request", side_effect=ZeroDivisionError("synthetic defect")):
            self.assertEqual(session.receive(request(3, "tools/list", {}))["error"]["code"], -32603)
        self.assertEqual(session.receive(request(4, "ping", {}))["result"], {})

    def test_subprocess_launches_pin_directory_and_environment(self):
        # TEST-1: results must not depend on the caller's working directory or an inherited CLAUDECODE.
        loose = []
        for path in sorted(Path(__file__).resolve().parent.glob("test_*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess"
                        and not {"cwd", "env"} <= {k.arg for k in node.keywords}):
                    loose.append(f"{path.name}:{node.lineno}")
        self.assertEqual(loose, [])

    def test_entry_points_set_their_write_channel(self):
        self.assertIn("reserved", self.cli("propose", {"event_id": "cc-forged", "entry": ENTRY}, expect=1))
        self.cli("propose", {"event_id": "owner-note", "entry": ENTRY})
        private = self.repo / ".git" / "claudex" / "pool"

        def channel(event):
            return json.loads((private / f"event-{event}.json").read_text(encoding="utf-8"))["channel"]

        self.assertEqual(channel("owner-note"), "owner-cli")
        session = mcp.Session(self.repo, {"actor": "host", "scopes": ["global"], "read_only": False, "revisions": {}}, False)
        session.receive(initialize())
        session.receive(READY)

        def failed(number, arguments):
            reply = session.receive(request(number, "tools/call", {"name": "propose", "arguments": arguments}))
            return reply["result"]["isError"]

        other = {**ENTRY, "id": "verify-type", "body": "Confirm the output type."}
        forged = [{"event_id": "cc-forged", "entry": other}, {"event_id": "undo-forged", "entry": other},
                  {"event_id": "tagged", "entry": {**other, "tags": ["auto-capture"]}},
                  {"event_id": "sourced", "entry": {**other, "source_ref": "claude-code:0123456789ab:done:01234567"}},
                  {"event_id": "steered", "entry": other, "channel": "claude-code-hook"}]
        self.assertEqual([failed(n, args) for n, args in enumerate(forged, 2)], [True] * len(forged))
        self.assertFalse(failed(9, {"event_id": "mcp-note", "entry": other}))
        self.assertEqual(channel("mcp-note"), "mcp")
        self.assertEqual(sorted(p.name for p in private.glob("event-*.json")), ["event-mcp-note.json", "event-owner-note.json"])

    def test_search_tool_cli_search_and_export_share_the_domains_filter(self):
        # The filter has the entry field's shape and one meaning in all three places.
        shape = mcp.TOOLS["search"]["inputSchema"]["properties"]["domains"]
        self.assertEqual(shape, mcp.ENTRY_SCHEMA["properties"]["domains"])
        stamp = "2026-11-29T12:00:00Z"
        topics = {"workflows/flow.md": dict(ENTRY, id="flow", topic="flow", type="template", domains=["product", "research"]),
                  "experiences/engineering/paths.md": dict(ENTRY, id="paths", topic="paths", type="lesson",
                                                           domains=["engineering"]),
                  "preferences/tone.md": dict(ENTRY, id="tone", topic="tone", type="preference")}
        for path, item in topics.items():
            (self.repo / path).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / path).write_text(pool.format_topic([dict(item, proposed_at=stamp, approved_at=stamp)]),
                                          encoding="utf-8")
        repository.git(self.repo, "add", "--", *topics)
        repository.git(self.repo, "commit", "-qm", "Synthetic topics with domains")

        def call(number, **args):
            return request(number, "tools/call", {"name": "search", "arguments": {"query": "artifact", **args}})

        def ids(results):
            return sorted(r["id"] for r in results)

        frames = self.wire([initialize(), READY, request(2, "tools/list", {}), call(3), call(4, domains=["research"]),
                            call(5, domains=["engineering", "product"]), call(6, domains="research"),
                            call(7, domains=["Research"])])
        listed = {tool["name"]: tool for tool in frames[1]["result"]["tools"]}
        self.assertEqual(listed["search"]["inputSchema"]["properties"]["domains"], shape)
        self.assertEqual([ids(json.loads(f["result"]["content"][0]["text"])["data"]["results"]) for f in frames[2:5]],
                         [["flow", "paths", "tone"], ["flow"], ["flow", "paths"]])
        self.assertEqual([f["result"]["isError"] for f in frames[5:]], [True, True])
        self.assertEqual(ids(self.cli("search", {"query": "artifact", "domains": ["research"]})["results"]), ["flow"])
        markdown = self.cli("export", {"query": "artifact", "domains": ["engineering"]})
        self.assertEqual([line for line in markdown.splitlines() if line.startswith(("ID: ", "Domains: "))],
                         ["ID: paths", "Domains: engineering"])

    def claudex(self, *args, env=ENV, data=None, stdin=None):
        return subprocess.run([sys.executable, "-m", "claudex", *args], input=data, stdin=stdin, cwd=PRODUCT,
                              env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)

    def test_claudecode_guard_refuses_changes_but_not_reads(self):
        guarded = dict(ENV, CLAUDECODE="1")
        repo = ["--repo", str(self.repo)]
        # Design 5.3: every guarded command is refused, propose included (design 4.5: hosts propose through MCP).
        guarded_actions = sorted(set(cli.ACTIONS) - cli.UNGUARDED)
        self.assertIn("propose", guarded_actions)
        for action in guarded_actions:
            refused = self.claudex(*repo, action, "--json", "{}", env=guarded)
            self.assertEqual(refused.returncode, 2, action)
            self.assertIn("CLAUDECODE", refused.stderr, action)
            self.assertIn("run it from your own terminal", refused.stderr, action)
            # FU-33: only propose has an in-session route, so only its refusal names MCP propose and inbox/.
            self.assertEqual("MCP" in refused.stderr, action == "propose", action)
            self.assertEqual("inbox/" in refused.stderr, action == "propose", action)
        # Design 4.5's read-only list, plus mcp, the host channel itself, and the scheduled distiller's two actions
        # (they only create pending candidates on the claude-code-hook channel; owner decision 2026-11-30), and
        # owner decision E's agent-run writes: the background push, import, sync, settle, revert, disable and undo,
        # and decide, which applies only the choices the owner typed in this session's prompt.
        self.assertEqual(cli.UNGUARDED, {"search", "get", "index", "export", "status", "hosts", "health", "preview",
                                         "pending", "feedback-list", "remote-preview", "revert-preview",
                                         "restore-plan", "adapter-plan", "runtime-plan", "review-plan",
                                         "hook-status", "distill-next", "distill-submit", "mcp", "sync-due",
                                         "import", "sync", "settle", "revert", "disable", "undo", "decide",
                                         "feedback", "owner-plan", "owner-run"})
        # Deciding a gated candidate and confirming an entry stay the owner's own; 2026-12-07: the agent records
        # feedback, which never approves or confirms.
        self.assertTrue({"approve", "return", "reject", "review", "rebase", "authorize", "remote-set", "init",
                         "connect", "confirm", "feedback-revert", "layout-migrate"} <= set(guarded_actions))
        for action, args in (("search", {"query": "x"}), ("status", {}), ("pending", {}), ("review-plan", {}),
                             ("feedback-list", {}), ("health", {})):
            allowed = self.claudex(*repo, action, "--json", json.dumps(args), env=guarded)
            self.assertEqual(allowed.returncode, 0, (action, allowed.stderr))
        self.assertEqual(sorted(cli.UNGUARDED - {*cli.ACTIONS, "mcp"}), [])  # every allowed action exists

    def test_agent_runs_import_disable_undo_and_revert_on_the_agent_cli_channel(self):
        # Owner decision E: inside Claude Code the agent runs these for the owner; its writes are marked agent-cli.
        guarded = dict(ENV, CLAUDECODE="1")
        repo = ["--repo", str(self.repo)]

        def run(action, args, code=0):
            done = self.claudex(*repo, action, "--json", json.dumps(args), env=guarded)
            self.assertEqual(done.returncode, code, (action, done.stderr))
            return json.loads(done.stdout) if code == 0 else done.stderr

        start = repository.head(self.repo)
        imported = run("import", {"proposals": [{"event_id": "agent-note", "entry": ENTRY}]})
        self.assertEqual(imported["results"][0]["status"], "approved")
        row = json.loads((self.repo / ".git/claudex/pool/event-agent-note.json").read_text(encoding="utf-8"))
        self.assertEqual(row["channel"], "agent-cli")
        self.assertEqual(run("settle", {})["results"], [])
        off = run("disable", {"event_id": "agent-off", "id": ENTRY["id"], "why": "the owner asked"})
        self.assertEqual(off["status"], "approved")
        back = run("undo", {"target_event": "agent-off", "why": "the owner changed their mind"})
        self.assertEqual(back["status"], "approved")
        self.assertEqual([r["channel"] for r in repository.commit_log(self.repo)[-3:]], ["agent-cli"] * 3)
        # A whole-snapshot revert still needs the current preview.
        self.assertIn("stale revert preview", run("revert", {"version": start, "review": "0" * 64,
                                                             "expected_head": repository.head(self.repo)}, code=1))
        preview = run("revert-preview", {"version": start})
        reverted = run("revert", {k: preview[k] for k in ("version", "review", "expected_head")})
        self.assertTrue(reverted["changed"])
        self.assertEqual(repository.commit_log(self.repo)[-1], {**repository.commit_log(self.repo)[-1],
                                                                "kind": "revert", "channel": "agent-cli"})
        self.assertIn("approve is refused", run("approve", {"event_id": "agent-note", "digest": "x"}, code=2))

    def test_claudecode_guard_checks_presence_and_prints_one_line(self):
        # FU-33: the guard applies whenever CLAUDECODE is present (as hook.py and the docs say), empty included,
        # and the refusal is a single error line instead of the whole argparse usage block.
        for value in ("", "1"):
            refused = self.claudex("--repo", str(self.repo), "approve", "--json", "{}", env=dict(ENV, CLAUDECODE=value))
            self.assertEqual(refused.returncode, 2, value)
            self.assertEqual(refused.stdout, "")
            lines = refused.stderr.splitlines()
            self.assertEqual(len(lines), 1, refused.stderr)
            self.assertTrue(lines[0].startswith("claudex: error: approve is refused inside Claude Code"), lines)
            self.assertIn("run decide", lines[0])  # owner decision E: the in-session route for a gated decision
            self.assertNotIn("usage:", refused.stderr)
        allowed = self.claudex("--repo", str(self.repo), "status", env=dict(ENV, CLAUDECODE=""))
        self.assertEqual(allowed.returncode, 0, allowed.stderr)

    def test_each_action_has_its_own_help(self):
        # FU-01: `<action> --help` names the action's purpose and JSON fields instead of only the global usage.
        self.assertEqual(set(cli.HELP), {*cli.ACTIONS, "mcp"})
        for action, text in cli.HELP.items():
            self.assertIn("docs/", text, action)
        approve = self.claudex("approve", "--help")
        self.assertEqual(approve.returncode, 0, approve.stderr)
        self.assertIn("claudex [options] approve", approve.stdout)
        self.assertIn("event_id", approve.stdout)
        self.assertIn("digest", approve.stdout)
        self.assertIn("docs/pool.md", approve.stdout)
        # Options before the action, -h, and a Claude Code process all show the same text; nothing runs.
        search = self.claudex("--repo", str(self.repo), "search", "-h", env=dict(ENV, CLAUDECODE="1"))
        self.assertEqual(search.returncode, 0, search.stderr)
        self.assertIn("query", search.stdout)
        self.assertIn("domains", search.stdout)
        # The usage line offers only what the action accepts: mcp reads stdin, runtime-* and others add flags.
        usage = {action: self.claudex(action, "--help").stdout.splitlines()[0]
                 for action in ("mcp", "runtime-apply", "layout-migrate", "hook-status")}
        self.assertEqual(usage["mcp"], "usage: claudex [options] mcp [--config PATH]")
        self.assertIn("[--json OBJECT | --file PATH] [--commit SHA] [--checkout PATH] [--root PATH] [--plan-id ID]",
                      usage["runtime-apply"])
        self.assertIn("[--digest DIGEST]", usage["layout-migrate"])
        self.assertIn("[--config PATH]", usage["hook-status"])
        self.assertNotIn("--commit", approve.stdout.splitlines()[0])
        guarded = self.claudex("--repo", str(self.repo), "approve", "--help", env=dict(ENV, CLAUDECODE="1"))
        self.assertEqual((guarded.returncode, guarded.stderr), (0, ""))
        # The global help still lists every action.
        top = self.claudex("--help")
        self.assertEqual(top.returncode, 0, top.stderr)
        self.assertIn("usage: claudex", top.stdout)
        self.assertIn("feedback-revert", top.stdout)
        self.assertIn("claudex <action> --help", " ".join(top.stdout.split()))

    def test_help_and_version_end_lines_alike(self):
        # FU-01 (round two): global help, --version and `<action> --help` all end lines with LF, as JSON output does.
        for args in (("--help",), ("--version",), ("approve", "--help")):
            run = subprocess.run([sys.executable, "-m", "claudex", *args], cwd=PRODUCT, env=ENV,
                                 capture_output=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertTrue(run.stdout.endswith(b"\n"), args)
            self.assertNotIn(b"\r\n", run.stdout, args)

    def test_help_links_use_ascii_anchors_that_exist(self):
        # FU-01 (round two): some viewers cannot jump to anchors made from Chinese headings, so every link the
        # CLI prints uses an ASCII anchor that the doc declares with <a id="...">.
        texts = list(cli.HELP.values())
        from claudex import worker
        texts.append(Path(worker.__file__).read_text(encoding="utf-8"))
        links = {link for text in texts for link in __import__("re").findall(r"docs/[a-z0-9-]+\.md#[^\s),]+", text)}
        self.assertTrue(links)
        for link in sorted(links):
            path, anchor = link.split("#")
            self.assertRegex(anchor, r"\A[a-z0-9-]+\Z", link)
            self.assertIn(f'<a id="{anchor}"></a>', (PRODUCT / path).read_text(encoding="utf-8"), link)

    def test_user_docs_show_line_separator_escapes(self):
        # The docs describe how topic files escape U+2028/U+2029; they show the escapes, never the raw characters.
        docs = [PRODUCT / "README.md", *sorted((PRODUCT / "docs").glob("*.md"))]
        for path in docs:
            text = path.read_text(encoding="utf-8")
            self.assertFalse({"\u2028", "\u2029"} & set(text), path.name)
        pool_doc = (PRODUCT / "docs" / "pool.md").read_text(encoding="utf-8")
        self.assertIn("`\\u2028`／`\\u2029`", pool_doc)

    def test_sandbox_recipe_writes_drive_letter_paths_on_windows(self):
        # Git Bash rewrites /d/... in argv but not in file contents; Windows Python reads /d/x as not absolute.
        text = (PRODUCT / "docs" / "restore.md").read_text(encoding="utf-8")
        recipe = text.split("### 在沙箱試用", 1)[1].split("### 提煉程序", 1)[0]
        self.assertIn("SB=$(cygpath -m /d/claudex-sandbox)", recipe)
        self.assertIn("cygpath -m", recipe.split("claudex.pth", 1)[0].rsplit("\n", 1)[1])
        self.assertIn("D:/", recipe)
        self.assertNotIn("SB=/d/", recipe)

    def test_layout_migrate_previews_read_only_and_applies_with_its_digest(self):
        legacy = pool.format_topic([dict(pool.validate(ENTRY), proposed_at=pool.now(), approved_at=pool.now())])
        (self.repo / "rules").mkdir(exist_ok=True)
        (self.repo / "rules" / "delivery.md").write_text(legacy, encoding="utf-8", newline="\n")
        (self.repo / "memory").mkdir()
        method = dict(ENTRY, id="estimate", topic="estimate", type="method", method=dict.fromkeys(pool.METHOD, "step"))
        (self.repo / "memory" / "estimate.md").write_text(pool.format_topic([dict(
            pool.validate(method), proposed_at=pool.now(), approved_at=pool.now())]), encoding="utf-8", newline="\n")
        repository.git(self.repo, "add", "--all")
        repository.git(self.repo, "commit", "-qm", "Synthetic pre-M1 topics")
        preview = self.cli("layout-migrate", {}, "--read-only")
        self.assertEqual([(row["from"], row["to"]) for row in preview["entries"]],
                         [("memory/estimate.md", "workflows/estimate.md"), ("rules/delivery.md", "rules/delivery.md")])
        self.assertIn("write access", self.cli("layout-migrate", {}, "--read-only", "--digest", preview["digest"],
                                               expect=1))
        self.assertIn("applies to layout-migrate", self.cli("approve", {}, "--digest", preview["digest"], expect=2))
        applied = self.cli("layout-migrate", {}, "--digest", preview["digest"])
        self.assertEqual((applied["changed"], applied["version"]), (True, repository.head(self.repo)))
        self.assertEqual(repository.commit_log(self.repo)[-1]["kind"], "layout-migrate")

    def test_runtime_plan_runs_without_a_memory_repository(self):
        checkout, root = self.repo.parent / "product", self.repo.parent / "state" / "claudex"
        (checkout / "claudex").mkdir(parents=True)
        (checkout / "claudex" / "__init__.py").write_text('__version__ = "0-synthetic"\n', encoding="utf-8")
        repository.git(checkout, "init", "-q", "-b", "main")
        repository.git(checkout, "add", "--all")
        repository.git(checkout, "commit", "-qm", "Synthetic product")
        commit = repository.head(checkout)
        env = dict(ENV, LOCALAPPDATA=str(self.repo.parent / "localappdata"),
                   CLAUDEX_HOME=str(self.repo.parent / "claudex-home"))
        planned = self.claudex("runtime-plan", "--commit", commit, "--checkout", str(checkout), "--root", str(root), env=env)
        self.assertEqual(planned.returncode, 0, planned.stderr)
        plan = json.loads(planned.stdout)
        self.assertEqual((plan["commit"], plan["ok"], [item["status"] for item in plan["items"]]),
                         (commit, True, ["ready", "ready", "ready"]))
        self.assertFalse(root.exists())
        self.assertEqual(self.claudex("runtime-plan", "--commit", commit, "--plan-id", plan["plan_id"], env=env).returncode, 2)
        self.assertIn("--repo", self.claudex("pending", "--json", "{}", env=env).stderr)

    def test_pending_and_review_take_the_inbox_then_apply_decisions(self):
        inbox = self.repo / "inbox"
        (inbox / "good.md").write_bytes(inbox_file(dict({k: v for k, v in ENTRY.items() if k != "body"})))
        (inbox / "broken.md").write_bytes(b"no front matter\n")
        pending = self.cli("pending", {})
        self.assertEqual([row["file"] for row in pending["inbox"]["intake"]["ingested"]], ["good.md"])
        self.assertEqual([(row["file"], row["field"]) for row in pending["inbox"]["errors"]], [("broken.md", "front-matter")])
        event = pending["inbox"]["intake"]["ingested"][0]["event_id"]
        self.assertEqual([row["event_id"] for row in pending["candidates"]], [event])
        self.assertFalse((inbox / "good.md").exists())
        plan = self.cli("review-plan", {})
        card = plan["groups"][0]["candidates"][0]
        self.assertEqual((card["event_id"], card["channel"], plan["inbox"]["errors"][0]["file"]), (event, "inbox", "broken.md"))
        refused = self.claudex("--repo", str(self.repo), "review", stdin=subprocess.DEVNULL)
        self.assertEqual(refused.returncode, 1)
        self.assertIn("--file or --json", refused.stderr)
        decided = self.cli("review", {"decisions": [{"event_id": event, "decision": "approve",
                                                     "digest": card["review_digest"]}]})
        self.assertEqual(([row["status"] for row in decided["results"]], decided["ok"]), (["approved"], True))
        self.assertEqual(decided["results"][0]["version"], repository.head(self.repo))
        self.assertEqual(decided["inbox"]["errors"][0]["file"], "broken.md")

    def test_review_asks_on_a_terminal(self):
        # Outside sources wait behind the external review gate (decision E), so both reach the review.
        external = dict(ENTRY, source_kind="external", source_url="https://example.org/synthetic-guide",
                        source_version="2026-01", license="CC0-1.0")
        for name in ("verify-output", "verify-type"):
            self.assertEqual(self.cli("propose", {"event_id": name, "entry": dict(external, id=name, topic=name)})["gates"],
                             ["external"])
        answers = iter(["x", "a", "j", "duplicate of verify-output"])
        out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        environ = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        with patch.dict(os.environ, environ, clear=True), patch.object(cli.sys, "stdout", out), \
                patch.object(cli, "_terminal", return_value=True), \
                patch("builtins.input", side_effect=lambda prompt: next(answers)):
            self.assertEqual(cli.main(["--repo", str(self.repo), "review"]), 0)
        out.seek(0)
        text = out.buffer.getvalue().decode("utf-8")
        result = json.loads(text[text.rindex("\n{\n") + 1:])
        self.assertEqual([(row["event_id"], row["status"]) for row in result["results"]],
                         [("verify-output", "approved"), ("verify-type", "rejected")])
        self.assertEqual(pool._load(pool._record(self.repo, "verify-type"))["review_reason"], "duplicate of verify-output")
