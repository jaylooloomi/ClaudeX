"""The claude-code adapter host, hosts detection and the distiller entry points (design 4.2, 4.3).

Every test uses temporary settings files, temporary claude stubs and temporary folders; no model is called."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from neuron_hands import restore, runtime, worker

import test_distill

PRODUCT = Path(__file__).resolve().parents[1]
ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
EVENTS = ("SessionStart", "UserPromptSubmit", "Stop", "PreCompact", "SessionEnd")
SETTINGS = """{
  "permissions": {"allow": ["Bash(ls:*)"]},
  "hooks": {
    "Stop": [
      {"matcher": "", "hooks": [{"type": "command", "command": "echo  keep-me"}]}
    ]
  },
  "theme":   "dark"
}
"""
# A claude stand-in for `mcp add-json`, `mcp remove` and `--version`: it keeps its entries in STORE, laid out
# like ~/.claude.json, and logs each call in LOG.
MCP = r'''
STORE, LOG = Path(STORE), Path(LOG)
args = sys.argv[1:]
with LOG.open("a", encoding="utf-8") as log:
    log.write(json.dumps({"argv": args, "cwd": os.getcwd()}) + "\n")
if args == ["--version"]:
    print("2.1.309 (Claude Code)")
    sys.exit(0)
data = json.loads(STORE.read_text(encoding="utf-8")) if STORE.exists() else {}
scope = args[args.index("--scope") + 1]
if scope == "user":
    servers = data.setdefault("mcpServers", {})
else:
    servers = data.setdefault("projects", {}).setdefault(os.getcwd().replace("\\", "/"), {}).setdefault("mcpServers", {})
if args[:2] == ["mcp", "add-json"]:
    if "claudex" in servers:
        print("MCP server claudex already exists", file=sys.stderr)
        sys.exit(1)
    entry = json.loads(args[-1])
    if Path(str(STORE) + ".corrupt").exists() and "--read-only" not in entry["args"]:
        entry["args"] = ["broken"]
    servers["claudex"] = entry
elif args[:2] == ["mcp", "remove"]:
    if "claudex" not in servers:
        sys.exit(1)
    del servers["claudex"]
STORE.write_text(json.dumps(data, indent=2), encoding="utf-8")
'''
DISTILLER = r'''
if sys.argv[1:] == ["--version"]:
    print("2.1.309 (Claude Code)")
    sys.exit(0)
config = Path(os.environ.get("CLAUDE_CONFIG_DIR", "."))
if (config / "logged-out").exists():
    print(json.dumps({"type": "result", "is_error": True, "result": "Not logged in - Please run /login"}))
    sys.exit(1)
if "-p" in sys.argv:
    print(json.dumps({"type": "result", "is_error": False, "result": "", "total_cost_usd": 0.0,
                      "structured_output": {"decision": "none", "reason": "synthetic", "candidates": []}}))
'''


def has_launcher():
    return os.name == "nt" and test_distill.LAUNCHER.is_file()


class ClaudeCodeAdapterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Planned launches use -I, so the interpreter must import Agents Neuron Hands without the working directory.
        tmp = tempfile.TemporaryDirectory(prefix="neuron-hands-venv-")
        cls.addClassCleanup(tmp.cleanup)
        venv = Path(tmp.name) / "venv"
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], cwd=PRODUCT, env=ENV,
                       check=True, capture_output=True)
        purelib = Path(sysconfig.get_path("purelib", "venv", vars={"base": str(venv), "platbase": str(venv)}))
        (purelib / "neuron-hands-dev.pth").write_text(str(PRODUCT) + "\n", encoding="utf-8")
        cls.venv = venv
        cls.python = str(venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="neuron-hands-cc-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.repo = self.tmp / "memory"
        self.state = self.tmp / "state"
        self.root = self.tmp / "local"
        self.project = self.tmp / "demo"
        self.project.mkdir()
        (self.project / "CLAUDE.md").write_bytes(b"# Demo project\n")
        self.settings = self.tmp / "home" / ".claude" / "settings.json"
        self.settings.parent.mkdir(parents=True)
        self.settings.write_bytes(SETTINGS.encode())
        self.hooks = self.root / "claude-code" / "hooks.json"
        self.cli("init", {}, repo=True)
        self.inputs = {"host": "claude-code", "config": str(self.settings), "state": str(self.state),
                       "root": str(self.root), "allowlist": [{"root": str(self.project), "scope": "project:m1-demo"}]}

    def cli(self, action, args, code=0, repo=True, env=ENV):
        command = [self.python, "-m", "neuron_hands"] + (["--repo", str(self.repo)] if repo else [])
        proc = subprocess.run(command + [action, "--json", json.dumps(args)], text=True, encoding="utf-8",
                              cwd=PRODUCT, env=env, stdin=subprocess.DEVNULL, capture_output=True)
        self.assertEqual(proc.returncode, code, proc.stderr + proc.stdout)
        return json.loads(proc.stdout) if proc.stdout else proc.stderr

    def plan_apply(self, args, code=0):
        plan = self.cli("adapter-plan", args)
        self.assertTrue(plan["ok"], plan)
        return plan, self.cli("adapter-apply", dict(args, plan_id=plan["plan_id"]), code)

    def command(self, event):
        python, hooks = self.python.replace("\\", "/"), str(self.hooks).replace("\\", "/")
        return f"'{python}' -I -X utf8 -m neuron_hands.hook --config '{hooks}' --event {event}"

    def rows(self, plan):
        return {row["id"]: row for row in plan["items"]}

    def fake(self, body, **names):
        folder = self.tmp / "bin"
        folder.mkdir(exist_ok=True)
        prefix = "".join(f"{key} = {str(value)!r}\n" for key, value in names.items())
        return test_distill.fake_claude(folder, prefix + body, self.tmp / "capture.json")

    def test_hooks_are_spliced_into_settings_byte_for_byte_and_rerun_is_satisfied(self):
        plan, applied = self.plan_apply(self.inputs)
        self.assertTrue(applied["ok"], applied)
        self.assertEqual([row["id"] for row in plan["items"]],
                         ["hooks-json", "inbox-scopes", "guide:project:m1-demo", "hooks"])
        text = self.settings.read_bytes().decode()
        # Bytes outside the inserted groups are unchanged, including the odd spacing.
        self.assertTrue(restore._splice_allow(text, []).startswith(SETTINGS[:SETTINGS.index("]\n  },")].rstrip()))
        self.assertIn('"theme":   "dark"', text)
        data = json.loads(text)
        # Decision F: the agent's Agents Neuron Hands commands are pre-allowed after the owner's own rules.
        self.assertEqual(data["permissions"], {"allow": ["Bash(ls:*)", *plan["permissions"]]})
        python, pool = self.python.replace("\\", "/"), self.repo.as_posix()
        self.assertEqual(plan["agent_call"], {"plain": f"'{python}' -I -m neuron_hands",
                                              "repo": f"'{python}' -I -m neuron_hands --repo '{pool}'"})
        self.assertIn(f"Bash('{python}' -I -m neuron_hands --repo '{pool}' propose:*)", plan["permissions"])
        self.assertIn(f"Bash('{python}' -I -m neuron_hands owner-run:*)", plan["permissions"])
        for guarded in ("revert", "import", "approve", "install", "adapter-apply", "hooks-mode"):
            self.assertFalse([rule for rule in plan["permissions"] if f" {guarded}:*)" in rule], guarded)
        self.assertEqual(data["hooks"]["Stop"][0], {"matcher": "", "hooks": [{"type": "command", "command": "echo  keep-me"}]})
        for event in EVENTS:
            groups = [g for g in data["hooks"][event] if "-m neuron_hands.hook" in json.dumps(g)]
            self.assertEqual(len(groups), 1, event)
            self.assertEqual(set(groups[0]), {"hooks"})
            (hook,) = groups[0]["hooks"]
            self.assertEqual(hook["command"], self.command(event))
            self.assertEqual(hook["type"], "command")
            # Design 3.3: per-event timeouts above each watchdog; only Stop runs asynchronously.
            self.assertEqual(hook["timeout"], {"UserPromptSubmit": 3, "Stop": 30, "PreCompact": 10,
                                               "SessionEnd": 5, "SessionStart": 10}[event])
            self.assertEqual(hook.get("async"), True if event == "Stop" else None)
            self.assertFalse({"args", "onFailure", "asyncRewake"} & set(hook))
        config = json.loads(self.hooks.read_bytes())
        self.assertEqual(config["mode"], "probe")
        self.assertEqual(config["repo"], str(self.repo))
        self.assertEqual(config["allowlist"], self.inputs["allowlist"])
        self.assertNotIn("mcp_scope", config)  # decision F: no MCP registration
        self.assertEqual(config["agent_call"], plan["agent_call"])
        self.assertEqual(config["recall"], {"limit": 3, "max_chars": 1200})  # decision F: hook auto-recall
        self.assertEqual(config["state_dir"], str(self.root / "hooks"))
        self.assertEqual(Path(config["runtime"]), self.venv)
        guide = (self.project / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertTrue(guide.startswith("# Demo project\n"))
        self.assertIn(self.repo.as_posix(), guide)
        self.assertIn(self.repo.as_posix() + "/RULES.md", guide)
        self.assertIn("project:m1-demo", guide)
        private = json.loads((self.repo / ".git" / "claudex" / "config.json").read_bytes())
        self.assertEqual(private["inbox_scopes"], ["global", "project:m1-demo"])
        again = self.cli("adapter-plan", self.inputs)
        self.assertEqual({row["status"] for row in again["items"]}, {"satisfied"}, again)
        # A capture-mode hooks.json keeps its mode and other keys on a rerun.
        config.update(mode="capture", budgets={"daily_calls": 5})
        self.hooks.write_text(json.dumps(config), encoding="utf-8")
        _, applied = self.plan_apply(self.inputs)
        self.assertEqual(json.loads(self.hooks.read_bytes())["mode"], "capture")
        self.assertEqual(json.loads(self.hooks.read_bytes())["budgets"], {"daily_calls": 5})

    def test_remove_and_read_only_delete_only_the_neuron_hands_groups(self):
        self.plan_apply(self.inputs)
        _, removed = self.plan_apply(dict(self.inputs, remove=True))
        self.assertTrue(removed["ok"], removed)
        self.assertEqual(self.settings.read_bytes(), SETTINGS.encode())
        self.assertEqual((self.project / "CLAUDE.md").read_bytes(), b"# Demo project\n")
        self.plan_apply(self.inputs)
        plan, applied = self.plan_apply(dict(self.inputs, read_only=True))
        self.assertTrue(applied["ok"], applied)
        self.assertEqual(self.settings.read_bytes(), SETTINGS.encode())
        # A settings file without any hooks gets the hooks key and loses it again on removal.
        bare = '{\r\n  "theme": "light"\r\n}\r\n'
        self.settings.write_bytes(bare.encode())
        self.plan_apply(self.inputs)
        self.assertIn('\r\n  "hooks": {', self.settings.read_bytes().decode())
        self.plan_apply(dict(self.inputs, remove=True))
        self.assertEqual(self.settings.read_bytes(), bare.encode())

    def test_shared_or_unrecorded_neuron_hands_groups_are_local_changes(self):
        shared = json.loads(SETTINGS)
        shared["hooks"]["Stop"][0]["hooks"].append({"type": "command", "command": "python -m neuron_hands.hook --event Stop"})
        self.settings.write_text(json.dumps(shared), encoding="utf-8")
        plan = self.cli("adapter-plan", self.inputs, code=1)
        self.assertFalse(plan["ok"])
        self.assertEqual(self.rows(plan)["hooks"]["status"], "local-changes")
        own = json.loads(SETTINGS)
        own["hooks"]["Stop"].append({"hooks": [{"type": "command", "command": "py -m neuron_hands.hook --event Stop"}]})
        self.settings.write_text(json.dumps(own), encoding="utf-8")
        self.assertEqual(self.rows(self.cli("adapter-plan", self.inputs, code=1))["hooks"]["status"], "local-changes")
        self.assertEqual(self.rows(self.cli("adapter-plan", dict(self.inputs, remove=True), code=1))["hooks"]["status"],
                         "local-changes")

    def test_paths_with_single_quotes_or_control_characters_are_refused(self):
        quoted = self.tmp / "it's"
        message = self.cli("adapter-plan", dict(self.inputs, root=str(quoted)), code=1)
        self.assertIn("single quotes or control characters", message)
        for text in ("C:/a'b/python.exe", "C:/a\tb/python.exe", "C:/a\x7fb/python.exe"):
            with self.assertRaises(ValueError):
                restore._shell_path(text)
        self.assertEqual(restore._shell_path(r"C:\x y\python.exe"), "'C:/x y/python.exe'")

    def test_bash_syntax_check(self):
        bash = restore._bash({})
        if bash is None:
            self.skipTest("bash is not available")
        self.assertTrue(restore._bash_ok(bash, self.command("Stop")))
        self.assertFalse(restore._bash_ok(bash, "echo 'unterminated"))

    def test_targets_inside_the_pool_product_or_state_are_refused(self):
        for key, value in (("config", self.repo / "settings.json"), ("root", self.state / "nested")):
            self.cli("adapter-plan", dict(self.inputs, **{key: str(value)}), code=1)
        inside = dict(self.inputs, allowlist=[{"root": str(PRODUCT), "scope": "project:product"}])
        self.cli("adapter-plan", inside, code=1)
        self.cli("adapter-plan", dict(self.inputs, allowlist=[{"root": str(self.project), "scope": "global"}]), code=1)
        self.cli("adapter-plan", dict(self.inputs, config=str(self.tmp / "other.json")), code=1)

    def test_default_root_follows_neuron_hands_home_and_msix_folders_are_refused(self):
        # Design 4.1: without root the plan uses NEURON_HANDS_HOME (the profile's .neuron-hands on Windows otherwise), never
        # %LOCALAPPDATA%, which MSIX apps such as Claude Desktop redirect for the processes they start.
        local, home = self.tmp / "localappdata", self.tmp / "neuron-hands-home"
        env = dict(ENV, LOCALAPPDATA=str(local), NEURON_HANDS_HOME=str(home))
        inputs = {k: v for k, v in self.inputs.items() if k != "root"}
        plan = self.cli("adapter-plan", inputs, env=env)
        self.assertEqual((plan["root"], plan["hooks_config"]), (str(home), str(home / "claude-code" / "hooks.json")))
        self.assertNotIn("warnings", plan)
        packaged = local / "Packages" / "Claude_pzs8sxrjxfjjc" / "LocalCache" / "Local" / "neuron_hands"
        self.assertIn("Packages", self.cli("adapter-plan", dict(inputs, root=str(packaged)), code=1, env=env))
        plan = self.cli("adapter-plan", dict(inputs, root=str(local / "neuron_hands")), env=env)
        if os.name == "nt":
            self.assertEqual(len(plan["warnings"]), 1)
            self.assertIn("may be virtualized for MSIX apps such as Claude Desktop", plan["warnings"][0])
        else:
            self.assertNotIn("warnings", plan)
        self.assertFalse(local.exists())
        self.assertFalse(home.exists())
        # The restore state and hook-status's hooks.json default to the same root.
        with mock.patch.dict(os.environ, {"NEURON_HANDS_HOME": str(home)}):
            self.assertEqual(restore._state_for({}), home / "restore")
        status = subprocess.run([self.python, "-m", "neuron_hands", "--read-only", "hook-status"], text=True,
                                encoding="utf-8", cwd=PRODUCT, env=env, stdin=subprocess.DEVNULL, capture_output=True)
        self.assertEqual(status.returncode, 1)
        # FU-43: the message names the cause and next step without echoing the path.
        self.assertIn("Claude Code capture is not installed", status.stderr)
        self.assertNotIn(str(home), status.stderr)
        # With a file at NEURON_HANDS_HOME/claude-code/hooks.json, hook-status reads that file instead.
        (home / "claude-code").mkdir(parents=True)
        (home / "claude-code" / "hooks.json").write_text("{}", encoding="utf-8")
        status = subprocess.run([self.python, "-m", "neuron_hands", "--read-only", "hook-status"], text=True,
                                encoding="utf-8", cwd=PRODUCT, env=env, stdin=subprocess.DEVNULL, capture_output=True)
        self.assertEqual(status.returncode, 1)
        self.assertTrue(status.stderr.startswith("neuron_hands: "), status.stderr)
        self.assertNotIn("not installed", status.stderr)

    def test_agent_rules_are_replaced_on_update_and_removed_with_the_hooks(self):
        # An older set of Agents Neuron Hands rules (another interpreter) is replaced; the owner's rules stay where they are.
        old = "Bash('C:/old/python.exe' -I -m neuron_hands --repo 'D:/old' search:*)"
        settings = json.loads(SETTINGS)
        settings["permissions"]["allow"] = ["Bash(ls:*)", old, "Bash(git status:*)"]
        self.settings.write_text(json.dumps(settings, indent=2), encoding="utf-8")
        plan, applied = self.plan_apply(self.inputs)
        self.assertTrue(applied["ok"], applied)
        allow = json.loads(self.settings.read_bytes())["permissions"]["allow"]
        self.assertEqual(allow, ["Bash(ls:*)", "Bash(git status:*)", *plan["permissions"]])
        self.assertEqual(self.rows(self.cli("adapter-plan", self.inputs))["hooks"]["status"], "satisfied")
        _, removed = self.plan_apply(dict(self.inputs, remove=True))
        self.assertTrue(removed["ok"], removed)
        self.assertEqual(json.loads(self.settings.read_bytes())["permissions"]["allow"],
                         ["Bash(ls:*)", "Bash(git status:*)"])
        # Settings that only ever held Agents Neuron Hands rules lose the permissions key again.
        self.settings.write_bytes(b'{\n  "theme": "light"\n}\n')
        self.plan_apply(self.inputs)
        self.assertIn('"permissions"', self.settings.read_text(encoding="utf-8"))
        self.plan_apply(dict(self.inputs, remove=True))
        self.assertEqual(self.settings.read_bytes(), b'{\n  "theme": "light"\n}\n')
        # mcp_scope is gone with the MCP server.
        self.assertIn("mcp_scope", self.cli("adapter-plan", dict(self.inputs, mcp_scope="user"), code=1))
        # The owner's own auto-recall setting survives an update.
        self.plan_apply(self.inputs)
        config = json.loads(self.hooks.read_bytes())
        self.hooks.write_text(json.dumps(dict(config, recall={"off": True}), indent=2, sort_keys=True) + "\n",
                              encoding="utf-8")
        _, again = self.plan_apply(self.inputs)
        self.assertTrue(again["ok"], again)
        self.assertEqual(json.loads(self.hooks.read_bytes())["recall"], {"off": True})

    @unittest.skipUnless(has_launcher(), "needs Windows and pip's script launcher")
    def test_an_older_claudex_mcp_registration_is_removed(self):
        # Decision F (2026-12-08): installing over an Agents Neuron Hands that registered its MCP server for the user removes it.
        store, log = self.tmp / "claude.json", self.tmp / "claude-calls.jsonl"
        exe = self.fake(test_distill.textwrap.dedent(MCP), STORE=store, LOG=log)
        launch = {"type": "stdio", "command": self.python,
                  "args": ["-I", "-m", "claudex", "--repo", str(self.repo), "--scope", "global", "mcp"], "env": {}}
        store.write_text(json.dumps({"mcpServers": {"claudex": launch, "other": {"command": "x"}},
                                     "projects": {"C:/elsewhere": {"mcpServers": {"x": {}}}}}), encoding="utf-8")
        args = dict(self.inputs, claude=str(exe), claude_json=str(store))
        plan, applied = self.plan_apply(args)
        self.assertTrue(applied["ok"], applied)
        row = self.rows(plan)["mcp"]
        self.assertEqual((row["scope"], row["status"], row["action"], row["sha256"]), ("user", "ready", "remove", None))
        self.assertEqual(row["exe_sha256"], hashlib.sha256(exe.read_bytes()).hexdigest())
        self.assertEqual(plan["mcp_removal"], ["mcp"])
        calls = [json.loads(line)["argv"] for line in log.read_text(encoding="utf-8").splitlines()]
        self.assertIn(["mcp", "remove", "--scope", "user", "claudex"], calls)
        self.assertFalse([c for c in calls if c[:2] == ["mcp", "add-json"]])
        data = json.loads(store.read_bytes())
        self.assertNotIn("claudex", data["mcpServers"])
        self.assertEqual(data["mcpServers"]["other"], {"command": "x"})
        self.assertEqual(data["projects"]["C:/elsewhere"], {"mcpServers": {"x": {}}})
        # The receipt keeps the removed entry; the state never holds a copy of the claude configuration.
        receipts = [json.loads(p.read_bytes()) for p in (self.state / "receipts").glob("*.json")]
        (receipt,) = [r for r in receipts if r["id"] == "mcp"]
        self.assertEqual(receipt["previous"], launch)
        for path in self.state.rglob("*"):
            if path.is_file():
                self.assertNotEqual(path.read_bytes(), store.read_bytes())
        self.assertNotIn("mcp", self.rows(self.cli("adapter-plan", args)))

    @unittest.skipUnless(has_launcher(), "needs Windows and pip's script launcher")
    def test_an_mcp_entry_named_claudex_that_is_not_claudex_is_left_alone(self):
        store, log = self.tmp / "claude.json", self.tmp / "claude-calls.jsonl"
        exe = self.fake(test_distill.textwrap.dedent(MCP), STORE=store, LOG=log)
        store.write_text(json.dumps({"mcpServers": {"claudex": {"command": "C:/other/python.exe", "args": []}}}),
                         encoding="utf-8")
        args = dict(self.inputs, claude=str(exe), claude_json=str(store))
        plan, applied = self.plan_apply(args)
        self.assertTrue(applied["ok"], applied)
        self.assertNotIn("mcp", self.rows(plan))
        self.assertIn("claudex", json.loads(store.read_bytes())["mcpServers"])

    @unittest.skipUnless(has_launcher(), "needs Windows and pip's script launcher")
    def test_recorded_local_registrations_are_removed_too(self):
        store, log = self.tmp / "claude.json", self.tmp / "claude-calls.jsonl"
        exe = self.fake(test_distill.textwrap.dedent(MCP), STORE=store, LOG=log)
        launch = {"command": self.python, "args": ["-I", "-m", "claudex", "--repo", str(self.repo), "mcp"]}
        store.write_text(json.dumps({"projects": {self.project.as_posix(): {"mcpServers": {"claudex": launch}}}}),
                         encoding="utf-8")
        # A per-project registration an older Agents Neuron Hands installed left this receipt.
        where = f"{store}#local:{self.project.as_posix()}"
        receipt = restore._receipt_keys(self.state, where)[0]
        receipt.parent.mkdir(parents=True, exist_ok=True)
        receipt.write_text(json.dumps({"id": "mcp:project:m1-demo", "installed": "0" * 64, "scope": "local",
                                       "cwd": str(self.project)}), encoding="utf-8")
        args = dict(self.inputs, claude=str(exe), claude_json=str(store))
        plan, applied = self.plan_apply(args)
        self.assertTrue(applied["ok"], applied)
        old = self.rows(plan)["mcp:project:m1-demo"]
        self.assertEqual((old["scope"], old["status"]), ("local", "ready"))
        self.assertNotIn("claudex", json.loads(store.read_bytes())["projects"][self.project.as_posix()]["mcpServers"])
        again = self.rows(self.cli("adapter-plan", args))
        self.assertNotIn("mcp:project:m1-demo", again)
        # Receipts for another claude_json are not this one.
        other = self.tmp / "other-claude.json"
        self.assertNotIn("mcp:project:m1-demo", self.rows(self.cli("adapter-plan", dict(args, claude_json=str(other)))))

    def test_a_scheduled_distiller_pins_no_claude_and_needs_no_login(self):
        # Owner decision 2026-11-30: a Claude app scheduled task distills, so nothing is pinned or logged in.
        self.assertIn("distill_mode", self.cli("adapter-plan", dict(self.inputs, distill_mode="cron"), code=1))
        store, log = self.tmp / "claude.json", self.tmp / "claude-calls.jsonl"
        exe = self.fake(test_distill.textwrap.dedent(MCP), STORE=store, LOG=log)
        args = dict(self.inputs, claude=str(exe), claude_json=str(store), distill_mode="scheduled")
        plan, applied = self.plan_apply(args)
        self.assertTrue(applied["ok"], applied)
        self.assertNotIn("mcp", self.rows(plan))  # nothing to remove: decision F registers no MCP server
        config = json.loads(self.hooks.read_bytes())
        self.assertEqual(config["distiller"], {"mode": "scheduled"})
        # Without distill_mode the stored mode stays.
        self.assertEqual(self.rows(self.cli("adapter-plan", self.inputs))["hooks-json"]["status"], "satisfied")
        self.assertIn("scheduled", self.cli("distiller-check", {"root": str(self.root)}, code=1, repo=False))
        self.assertIn("scheduled", self.cli("distiller-login", {"root": str(self.root)}, code=1, repo=False))
        self.assertEqual(worker.hook_status(self.hooks)["distiller"], {"mode": "scheduled", "login": "not-needed"})
        # claude-p switches back and pins the given claude again.
        self.assertTrue(self.plan_apply(dict(args, distill_mode="claude-p"))[1]["ok"])
        config = json.loads(self.hooks.read_bytes())
        self.assertEqual((config["distiller"]["mode"], config["distiller"]["exe"]), ("claude-p", str(exe)))

    @unittest.skipUnless(has_launcher(), "needs Windows and pip's script launcher")
    def test_verified_version_is_the_given_code_tab_version_and_survives_a_distiller_re_pin(self):
        store, log = self.tmp / "claude.json", self.tmp / "claude-calls.jsonl"
        body = test_distill.textwrap.dedent(MCP)
        exe = self.fake(body, STORE=store, LOG=log)
        args = dict(self.inputs, claude=str(exe), claude_json=str(store))
        # The distiller's own version (2.1.309 here) is never taken as the Code tab's verified version.
        self.assertTrue(self.plan_apply(args)[1]["ok"])
        self.assertNotIn("verified_version", json.loads(self.hooks.read_bytes()))
        self.assertIn("code_version", str(self.cli("adapter-plan", dict(args, code_version="latest"), code=1)))
        self.assertTrue(self.plan_apply(dict(args, code_version="2.1.300"))[1]["ok"])
        self.assertEqual(json.loads(self.hooks.read_bytes())["verified_version"], "2.1.300")
        # A Code tab on another version is reported by hook-status (design 3.12, 5.3).
        logs = self.root / "hooks" / "log"
        logs.mkdir(parents=True, exist_ok=True)
        (logs / "hook-202611.jsonl").write_text(json.dumps({"t": "2026-11-30T00:00:00Z", "event": "Stop", "run": "r1",
                                                            "phase": "end", "cc": "2.1.400"}) + "\n", encoding="ascii")
        report = worker.hook_status(self.hooks)
        self.assertEqual(report["version"], {"verified": "2.1.300", "seen": "2.1.400", "mismatch": True})
        # Re-pinning a new distiller (3.7, 5.1) keeps it; a new code_version moves it.
        self.fake(body.replace("2.1.309", "2.1.500"), STORE=store, LOG=log)
        self.assertTrue(self.plan_apply(args)[1]["ok"])
        config = json.loads(self.hooks.read_bytes())
        self.assertEqual((config["distiller"]["version"], config["verified_version"]), ("2.1.500", "2.1.300"))
        self.assertTrue(self.plan_apply(dict(args, code_version="2.1.400"))[1]["ok"])
        self.assertFalse(worker.hook_status(self.hooks)["version"]["mismatch"])

    @unittest.skipUnless(has_launcher(), "needs Windows and pip's script launcher")
    def test_distiller_login_and_check_with_a_fake_claude(self):
        exe = self.fake(test_distill.textwrap.dedent(DISTILLER))
        args = {"claude": str(exe), "root": str(self.root)}
        login = self.cli("distiller-login", args, repo=False)
        folder = self.root / "distiller"
        self.assertEqual(json.loads((folder / "config" / "settings.json").read_bytes()), {"disableAllHooks": True})
        self.assertEqual(json.loads((folder / "config" / ".claude.json").read_bytes()), {"autoUpdates": False})
        captured = json.loads((self.tmp / "capture.json").read_bytes())
        self.assertEqual(Path(captured["cwd"]), folder / "work")
        self.assertEqual(captured["env"]["CLAUDE_CONFIG_DIR"], str(folder / "config"))
        self.assertEqual(captured["env"]["DISABLE_AUTOUPDATER"], "1")
        self.assertNotIn("CLAUDECODE", captured["env"])
        self.assertTrue(login["ok"], login)
        check = self.cli("distiller-check", args, repo=False)
        self.assertTrue(check["ok"], check)
        self.assertEqual(check["sha256"], hashlib.sha256(exe.read_bytes()).hexdigest())
        self.assertTrue(all(check["checks"].values()), check)
        captured = json.loads((self.tmp / "capture.json").read_bytes())
        self.assertIn("--restricted", captured["argv"])
        self.assertEqual(captured["env"]["NEURON_HANDS_DISTILLER"], "1")
        self.assertEqual(json.loads((folder / "check.json").read_bytes())["ok"], True)
        self.assertEqual(list((folder / "work").iterdir()), [])
        (folder / "config" / "logged-out").write_text("", encoding="utf-8")
        check = self.cli("distiller-check", args, code=1, repo=False)
        self.assertFalse(check["checks"]["login"])
        self.assertEqual(check["error"], "not-logged-in")
        # Both actions are refused inside Claude Code.
        proc = subprocess.run([self.python, "-m", "neuron_hands", "distiller-check", "--json", json.dumps(args)],
                              cwd=PRODUCT, env=dict(ENV, CLAUDECODE="1"), stdin=subprocess.DEVNULL, capture_output=True)
        self.assertEqual(proc.returncode, 2)


class HostDetectionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="neuron-hands-hosts-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()

    def test_desktop_msix_and_bundled_claude_executables(self):
        local = self.tmp / "Local"
        (local / "Packages" / "Claude_pzs8sxrjxfjjc").mkdir(parents=True)
        for version, build in (("2.1.9", "aaa"), ("2.1.10", "bbb"), ("beta", "ccc")):
            folder = local / "Claude-Data" / "claude_pzs8sxrjxfjjc" / "claude-code" / version / build
            folder.mkdir(parents=True)
            (folder / "claude.exe").write_bytes(b"MZ")
        row = restore._claude_code({"LOCALAPPDATA": str(local), "PATH": ""})
        self.assertTrue(row["detected"])
        self.assertEqual(row["version"], "2.1.10")
        self.assertEqual(Path(row["path"]).parent.name, "bbb")
        self.assertEqual([b["version"] for b in row["bundled"]], ["2.1.9", "2.1.10"])
        self.assertEqual(row["desktop"]["msix"], ["Claude_pzs8sxrjxfjjc"])
        self.assertEqual(restore._claude_code({"LOCALAPPDATA": str(self.tmp / "none"), "PATH": ""})["detected"], False)

    def test_path_lookup_never_uses_the_current_directory(self):
        here = self.tmp / "here"
        here.mkdir()
        name = "claude.exe" if os.name == "nt" else "claude"
        (here / name).write_bytes(b"")
        (here / name).chmod(0o755)
        elsewhere = self.tmp / "bin"
        elsewhere.mkdir()
        cwd = os.getcwd()
        os.chdir(here)
        self.addCleanup(os.chdir, cwd)
        env = {"PATH": os.pathsep.join([".", "", "relative", str(here)]), "PATHEXT": ".EXE"}
        self.assertIsNone(restore._which("claude", env))
        env["PATH"] = os.pathsep.join([".", str(elsewhere)])
        self.assertIsNone(restore._which("claude", env))
        shutil.copy(here / name, elsewhere / name)
        self.assertEqual(Path(restore._which("claude", env)), elsewhere / name)
        report = restore._host_report()
        self.assertIn("claude-code", report["hosts"])
        for row in report["hosts"].values():
            self.assertFalse(row["path"] and Path(row["path"]).parent == here, row)

    def test_claude_children_leave_the_claude_code_session_variables_behind(self):
        session = {"CLAUDECODE": "1", "CLAUDE_CODE_ENTRYPOINT": "cli", "CLAUDE_CODE_SSE_PORT": "1234",
                   "CLAUDE_AGENT_SDK_VERSION": "0.1", "CLAUDE_EFFORT": "high", "CLAUDE_PID": "42",
                   "CLAUDE_PROJECT_DIR": "C:/demo", "CLAUDE_ENV_FILE": "C:/env.sh", "__PYVENV_LAUNCHER__": "x"}
        kept = {"PATH": "C:/bin", "USERPROFILE": "C:/Users/u", "HOME": "C:/Users/u", "APPDATA": "C:/a",
                "LOCALAPPDATA": "C:/l", "SystemRoot": "C:/Windows", "CLAUDE_CONFIG_DIR": "C:/cfg",
                "CLAUDE_CODE_GIT_BASH_PATH": "C:/Git/bin/bash.exe", "CLAUDE_CODE_USE_BEDROCK": "1"}
        with mock.patch.dict(os.environ, {**session, **kept}, clear=True):
            # Windows keeps environment names in upper case.
            self.assertEqual({k.upper(): v for k, v in restore._child_env().items()},
                             {k.upper(): v for k, v in kept.items()})

    def test_product_checks_cover_the_snapshot_and_its_origin_checkout(self):
        snapshot, checkout = self.tmp / "product" / ("a" * 40), self.tmp / "checkout"
        with mock.patch.object(restore, "product_roots", return_value=[snapshot, checkout]):
            for state in (checkout / "state", snapshot / "state", self.tmp):
                with self.assertRaises(ValueError):
                    restore._state_for({"state": str(state)})
            self.assertEqual(restore._state_for({"state": str(self.tmp / "state")}), self.tmp / "state")
            self.assertTrue(restore._in_product(checkout / "CLAUDE.md"))
            self.assertFalse(restore._in_product(self.tmp / "demo" / "CLAUDE.md"))


if __name__ == "__main__":
    unittest.main()
