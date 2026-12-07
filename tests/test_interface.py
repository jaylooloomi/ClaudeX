"""Synthetic end-to-end checks through the same CLI entry point agents and the owner use."""
import ast
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from neuron_hands import cli, pool, repository, schema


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


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.repo = Path(work.name) / "synthetic-pool"
        self.cmd = [sys.executable, "-m", "neuron_hands", "--repo", str(self.repo)]
        self.cli("init", {})

    def cli(self, name, args, *flags, expect=0):
        result = subprocess.run([*self.cmd, *flags, name, "--file", "-"], input=json.dumps(args),
                                cwd=PRODUCT, env=ENV, capture_output=True, text=True, encoding="utf-8", timeout=20)
        self.assertEqual(result.returncode, expect, result.stderr)
        if expect:
            return result.stderr
        return result.stdout if name == "export" else json.loads(result.stdout)

    def agent(self, action, args, *flags, repo=None, code=0):
        """One CLI call as an agent inside Claude Code makes it (decision F: agent-cli, JSON through --file)."""
        request = Path(tempfile.mkdtemp(dir=self.repo.parent)) / "args.json"
        request.write_text(json.dumps(args), encoding="utf-8")
        done = subprocess.run([sys.executable, "-m", "neuron_hands", "--repo", str(repo or self.repo), action, *flags,
                               "--file", str(request)], cwd=PRODUCT, env=dict(ENV, CLAUDECODE="1"),
                              capture_output=True, text=True, encoding="utf-8", timeout=20)
        self.assertEqual(done.returncode, code, (action, done.stderr))
        return json.loads(done.stdout) if code == 0 else done.stderr

    def test_agent_propose_search_get_and_export_round_trip(self):
        # Decision F (2026-12-08): what the MCP stdio test covered, through the CLI an agent runs.
        approved = self.agent("propose", {"event_id": "synthetic-check", "entry": ENTRY})
        self.assertEqual(approved["status"], "approved")  # decision E: no review gate holds a new entry
        self.assertEqual([row["id"] for row in self.agent("search", {"query": "artifact"})["results"]], [ENTRY["id"]])
        detail = self.agent("get", {"id": ENTRY["id"]})
        self.assertEqual((detail["entry"]["body"], detail["version"]), (ENTRY["body"], approved["version"]))
        markdown = self.cli("export", {"query": "artifact"})
        self.assertIn(ENTRY["body"], markdown)
        self.assertIn(approved["version"], markdown)
        self.assertIn("JSON object", self.cli("search", [], expect=1))
        self.assertIn("write access", self.cli("approve", {}, "--read-only", expect=2))
        # The agent's propose takes the MCP tool's shape: no owner-only fields, no unknown arguments.
        self.assertIn("unknown tool argument", self.agent("propose", {"event_id": "r", "entry": ENTRY, "reviews": []},
                                                          code=1))
        self.assertIn("missing required tool arguments", self.agent("propose", {"entry": ENTRY}, code=1))

    def test_agent_scopes_are_global_and_the_allowlisted_projects(self):
        # Decision F: the same limit the MCP server's launch scopes set; the adapter writes them as inbox_scopes.
        project = {**ENTRY, "id": "project-note", "scope": "project:demo"}
        refused = self.agent("propose", {"event_id": "p1", "entry": project}, "--scope", "project:demo", code=1)
        self.assertIn("not open to the agent", refused)
        self.assertIn("not open to the agent", self.agent("search", {"query": "x"}, "--scope", "project:other", code=1))
        repository.write_config(self.repo, dict(repository.read_config(self.repo), inbox_scopes=["project:demo"]))
        done = self.agent("propose", {"event_id": "p2", "entry": project}, "--scope", "global", "--scope", "project:demo")
        self.assertEqual(done["status"], "approved")
        self.assertIn("not open to the agent", self.agent("search", {"query": "x"}, "--scope", "project:other", code=1))
        # The owner's own terminal is not limited.
        self.cli("search", {"query": "x"}, "--scope", "project:other")

    def test_hidden_ids_reply_only_the_conflict_gate(self):
        # CORE-9 as amended by decision E: a host learns only that the ID is taken, never what holds it.
        seeded = {**ENTRY, "scope": "project:demo"}
        self.assertEqual(self.cli("propose", {"event_id": "seed", "entry": seeded}, "--scope", "project:demo")["status"],
                         "approved")
        empty = self.repo.parent / "empty-pool"
        subprocess.run([sys.executable, "-m", "neuron_hands", "--repo", str(empty), "init", "--json", "{}"],
                       cwd=PRODUCT, env=ENV, check=True, capture_output=True)
        replies = [self.agent("propose", {"event_id": "probe", "entry": ENTRY}, repo=repo) for repo in (self.repo, empty)]
        hidden, absent = replies
        self.assertEqual(hidden, {"event_id": "probe", "id": ENTRY["id"], "status": "pending", "gates": ["conflict"]})
        self.assertEqual((absent["status"], set(absent)), ("approved", {"event_id", "id", "status", "version"}))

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
        def failed(arguments):
            return self.agent("propose", arguments, code=1) != ""

        other = {**ENTRY, "id": "verify-type", "body": "Confirm the output type."}
        forged = [{"event_id": "cc-forged", "entry": other}, {"event_id": "undo-forged", "entry": other},
                  {"event_id": "tagged", "entry": {**other, "tags": ["auto-capture"]}},
                  {"event_id": "sourced", "entry": {**other, "source_ref": "claude-code:0123456789ab:done:01234567"}},
                  {"event_id": "steered", "entry": other, "channel": "claude-code-hook"}]
        self.assertEqual([failed(args) for args in forged], [True] * len(forged))
        self.agent("propose", {"event_id": "agent-note", "entry": other})
        self.assertEqual(channel("agent-note"), "agent-cli")
        self.assertEqual(sorted(p.name for p in private.glob("event-*.json")),
                         ["event-agent-note.json", "event-owner-note.json"])

    def test_search_tool_cli_search_and_export_share_the_domains_filter(self):
        # The filter has the entry field's shape and one meaning for the agent's search, the owner's and export.
        shape = schema.SEARCH["properties"]["domains"]
        self.assertEqual(shape, schema.ENTRY_SCHEMA["properties"]["domains"])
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

        def ids(results):
            return sorted(r["id"] for r in results)

        self.assertEqual([ids(self.agent("search", {"query": "artifact", **args})["results"])
                          for args in ({}, {"domains": ["research"]}, {"domains": ["engineering", "product"]})],
                         [["flow", "paths", "tone"], ["flow"], ["flow", "paths"]])
        for bad in ("research", ["Research"]):
            self.agent("search", {"query": "artifact", "domains": bad}, code=1)
        self.assertEqual(ids(self.cli("search", {"query": "artifact", "domains": ["research"]})["results"]), ["flow"])
        markdown = self.cli("export", {"query": "artifact", "domains": ["engineering"]})
        self.assertEqual([line for line in markdown.splitlines() if line.startswith(("ID: ", "Domains: "))],
                         ["ID: paths", "Domains: engineering"])

    def neuron_hands(self, *args, env=ENV, data=None, stdin=None):
        return subprocess.run([sys.executable, "-m", "neuron_hands", *args], input=data, stdin=stdin, cwd=PRODUCT,
                              env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)

    def test_claudecode_guard_refuses_changes_but_not_reads(self):
        guarded = dict(ENV, CLAUDECODE="1")
        repo = ["--repo", str(self.repo)]
        # Design 5.3: every guarded command is refused; decision F made propose --file the agent's write command.
        guarded_actions = sorted(set(cli.ACTIONS) - cli.UNGUARDED)
        self.assertIn("import", guarded_actions)
        for action in guarded_actions:
            refused = self.neuron_hands(*repo, action, "--json", "{}", env=guarded)
            self.assertEqual(refused.returncode, 2, action)
            self.assertIn("CLAUDECODE", refused.stderr, action)
            self.assertIn("run it from your own terminal", refused.stderr, action)
            # FU-33: import's in-session route is propose --file (decision F), so only its refusal names it and inbox/.
            self.assertEqual("propose --file" in refused.stderr, action == "import", action)
            self.assertEqual("inbox/" in refused.stderr, action == "import", action)
            self.assertNotIn("MCP", refused.stderr, action)
        # Design 4.5's read-only list, plus the scheduled distiller's two actions (they only create pending
        # candidates on the claude-code-hook channel; owner decision 2026-11-30), owner decision E's agent-run
        # writes: the background push, sync, settle, revert, disable and undo, and decide, which applies only the
        # choices the owner typed in this session's prompt; decision F: propose (the MCP server is gone).
        self.assertEqual(cli.UNGUARDED, {"search", "get", "index", "export", "status", "hosts", "health", "preview",
                                         "pending", "feedback-list", "remote-preview", "revert-preview",
                                         "restore-plan", "adapter-plan", "runtime-plan", "review-plan",
                                         "hook-status", "distill-next", "distill-submit", "propose", "sync-due",
                                         "sync", "settle", "revert", "disable", "undo", "decide",
                                         "feedback", "owner-plan", "owner-run"})
        # Deciding a gated candidate and confirming an entry stay the owner's own; 2026-12-07: the agent records
        # feedback, which never approves or confirms.
        self.assertTrue({"approve", "return", "reject", "review", "rebase", "authorize", "remote-set", "init",
                         "connect", "confirm", "feedback-revert", "layout-migrate"} <= set(guarded_actions))
        for action, args in (("search", {"query": "x"}), ("status", {}), ("pending", {}), ("review-plan", {}),
                             ("feedback-list", {}), ("health", {})):
            allowed = self.neuron_hands(*repo, action, "--json", json.dumps(args), env=guarded)
            self.assertEqual(allowed.returncode, 0, (action, allowed.stderr))
        self.assertEqual(sorted(cli.UNGUARDED - set(cli.ACTIONS)), [])  # every allowed action exists
        self.assertNotIn("mcp", cli.ACTIONS)  # decision F: archived in archive/mcp-server-before-skill-only-2026-12-08

    def test_agent_runs_propose_disable_undo_and_revert_on_the_agent_cli_channel(self):
        # Owner decision E: inside Claude Code the agent runs these for the owner; its writes are marked agent-cli.
        guarded = dict(ENV, CLAUDECODE="1")
        repo = ["--repo", str(self.repo)]

        def run(action, args, code=0):
            done = self.neuron_hands(*repo, action, "--json", json.dumps(args), env=guarded)
            self.assertEqual(done.returncode, code, (action, done.stderr))
            return json.loads(done.stdout) if code == 0 else done.stderr

        start = repository.head(self.repo)
        self.assertIn("import is refused", run("import", {"proposals": []}, code=2))
        imported = run("propose", {"event_id": "agent-note", "entry": ENTRY})
        self.assertEqual(imported["status"], "approved")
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
            refused = self.neuron_hands("--repo", str(self.repo), "approve", "--json", "{}", env=dict(ENV, CLAUDECODE=value))
            self.assertEqual(refused.returncode, 2, value)
            self.assertEqual(refused.stdout, "")
            lines = refused.stderr.splitlines()
            self.assertEqual(len(lines), 1, refused.stderr)
            self.assertTrue(lines[0].startswith("neuron-hands: error: approve is refused inside Claude Code"), lines)
            self.assertIn("run decide", lines[0])  # owner decision E: the in-session route for a gated decision
            self.assertNotIn("usage:", refused.stderr)
        allowed = self.neuron_hands("--repo", str(self.repo), "status", env=dict(ENV, CLAUDECODE=""))
        self.assertEqual(allowed.returncode, 0, allowed.stderr)

    def test_each_action_has_its_own_help(self):
        # FU-01: `<action> --help` names the action's purpose and JSON fields instead of only the global usage.
        self.assertEqual(set(cli.HELP), set(cli.ACTIONS))
        for action, text in cli.HELP.items():
            self.assertIn("docs/", text, action)
        approve = self.neuron_hands("approve", "--help")
        self.assertEqual(approve.returncode, 0, approve.stderr)
        self.assertIn("neuron-hands [options] approve", approve.stdout)
        self.assertIn("event_id", approve.stdout)
        self.assertIn("digest", approve.stdout)
        self.assertIn("docs/pool.md", approve.stdout)
        # Options before the action, -h, and a Claude Code process all show the same text; nothing runs.
        search = self.neuron_hands("--repo", str(self.repo), "search", "-h", env=dict(ENV, CLAUDECODE="1"))
        self.assertEqual(search.returncode, 0, search.stderr)
        self.assertIn("query", search.stdout)
        self.assertIn("domains", search.stdout)
        # The usage line offers only what the action accepts: runtime-* and others add flags.
        usage = {action: self.neuron_hands(action, "--help").stdout.splitlines()[0]
                 for action in ("runtime-apply", "layout-migrate", "hook-status")}
        self.assertIn("[--json OBJECT | --file PATH] [--commit SHA] [--checkout PATH] [--root PATH] [--plan-id ID]",
                      usage["runtime-apply"])
        self.assertIn("[--digest DIGEST]", usage["layout-migrate"])
        self.assertIn("[--config PATH]", usage["hook-status"])
        self.assertNotIn("--commit", approve.stdout.splitlines()[0])
        guarded = self.neuron_hands("--repo", str(self.repo), "approve", "--help", env=dict(ENV, CLAUDECODE="1"))
        self.assertEqual((guarded.returncode, guarded.stderr), (0, ""))
        # The global help still lists every action.
        top = self.neuron_hands("--help")
        self.assertEqual(top.returncode, 0, top.stderr)
        self.assertIn("usage: neuron-hands", top.stdout)
        self.assertIn("feedback-revert", top.stdout)
        # argparse may wrap the epilog after the hyphen in the program name.
        self.assertIn("neuron-hands <action> --help", " ".join(top.stdout.split()).replace("neuron- hands", "neuron-hands"))

    def test_help_and_version_end_lines_alike(self):
        # FU-01 (round two): global help, --version and `<action> --help` all end lines with LF, as JSON output does.
        for args in (("--help",), ("--version",), ("approve", "--help")):
            run = subprocess.run([sys.executable, "-m", "neuron_hands", *args], cwd=PRODUCT, env=ENV,
                                 capture_output=True, timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertTrue(run.stdout.endswith(b"\n"), args)
            self.assertNotIn(b"\r\n", run.stdout, args)

    def test_help_links_use_ascii_anchors_that_exist(self):
        # FU-01 (round two): some viewers cannot jump to anchors made from Chinese headings, so every link the
        # CLI prints uses an ASCII anchor that the doc declares with <a id="...">.
        texts = list(cli.HELP.values())
        from neuron_hands import worker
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
        self.assertIn("SB=$(cygpath -m /d/neuron-hands-sandbox)", recipe)
        self.assertIn("cygpath -m", recipe.split("neuron_hands.pth", 1)[0].rsplit("\n", 1)[1])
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
        checkout, root = self.repo.parent / "product", self.repo.parent / "state" / "neuron_hands"
        (checkout / "neuron_hands").mkdir(parents=True)
        (checkout / "neuron_hands" / "__init__.py").write_text('__version__ = "0-synthetic"\n', encoding="utf-8")
        repository.git(checkout, "init", "-q", "-b", "main")
        repository.git(checkout, "add", "--all")
        repository.git(checkout, "commit", "-qm", "Synthetic product")
        commit = repository.head(checkout)
        env = dict(ENV, LOCALAPPDATA=str(self.repo.parent / "localappdata"),
                   NEURON_HANDS_HOME=str(self.repo.parent / "neuron-hands-home"))
        planned = self.neuron_hands("runtime-plan", "--commit", commit, "--checkout", str(checkout), "--root", str(root), env=env)
        self.assertEqual(planned.returncode, 0, planned.stderr)
        plan = json.loads(planned.stdout)
        self.assertEqual((plan["commit"], plan["ok"], [item["status"] for item in plan["items"]]),
                         (commit, True, ["ready", "ready", "ready"]))
        self.assertFalse(root.exists())
        self.assertEqual(self.neuron_hands("runtime-plan", "--commit", commit, "--plan-id", plan["plan_id"], env=env).returncode, 2)
        self.assertIn("--repo", self.neuron_hands("pending", "--json", "{}", env=env).stderr)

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
        refused = self.neuron_hands("--repo", str(self.repo), "review", stdin=subprocess.DEVNULL)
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
