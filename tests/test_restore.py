"""Subprocess acceptance tests using only temporary synthetic memory, hosts and data."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import tomllib
import unittest
from unittest import mock
from pathlib import Path

PRODUCT = Path(__file__).resolve().parents[1]
FIXTURE = PRODUCT / "examples" / "restore"
ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}


class RestoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # SEC-1: planned launches use -I, so the interpreter must import ClaudeX without the working directory.
        tmp = tempfile.TemporaryDirectory(prefix="claudex-venv-")
        cls.addClassCleanup(tmp.cleanup)
        venv = Path(tmp.name) / "venv"
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], cwd=PRODUCT, env=ENV,
                       check=True, capture_output=True)
        purelib = Path(sysconfig.get_path("purelib", "venv", vars={"base": str(venv), "platbase": str(venv)}))
        (purelib / "claudex-dev.pth").write_text(str(PRODUCT) + "\n", encoding="utf-8")
        cls.python = str(venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="claudex-restore-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.repo = self.root / "memory"
        self.state = self.root / "state"
        self.env = self.root / "env"
        self.artifacts = self.root / "artifacts"
        self.cli("init", {})
        shutil.copytree(FIXTURE / "memory", self.repo, dirs_exist_ok=True)
        shutil.copytree(FIXTURE / "artifacts", self.artifacts)
        self.manifest = self.repo / "manifests/dependencies.yaml"
        self.skill = self.repo / "skills/check-delivery/SKILL.md"
        self.pin = self.commit()
        self.inputs = {"destination": str(self.env), "host": "codex", "host_version": "1.2",
                       "artifacts": str(self.artifacts), "revision": self.pin, "state": str(self.state)}

    def git(self, *args):
        return subprocess.check_output(["git", "-c", "user.name=Synthetic",
            "-c", "user.email=test@synthetic.invalid", "-c", "commit.gpgsign=false",
            "-C", str(self.repo), *args], text=True, cwd=PRODUCT, env=ENV).strip()

    def commit(self):
        self.git("add", "skills", "manifests")
        self.git("commit", "-qm", "Synthetic approved restore manifest")
        return self.git("rev-parse", "HEAD")

    def cli(self, action, args, code=0):
        proc = subprocess.run([self.python, "-m", "claudex", "--repo", str(self.repo),
                               action, "--file", "-"], input=json.dumps(args), text=True,
                              cwd=PRODUCT, env=ENV, capture_output=True)
        self.assertEqual(proc.returncode, code, proc.stderr + proc.stdout)
        return json.loads(proc.stdout) if proc.stdout else proc.stderr

    def plan_apply(self, prefix, args, code=0):
        plan = self.cli(prefix + "-plan", args, code)
        self.assertEqual(plan["ok"], code == 0)
        return self.cli(prefix + "-apply", dict(args, plan_id=plan["plan_id"]), code)

    def update(self, mutator):
        m = json.loads(self.manifest.read_bytes())
        mutator(m["items"])
        self.manifest.write_text(json.dumps(m))
        self.inputs["revision"] = self.commit()

    def test_restore_accepts_crlf_marker_for_same_identity_only(self):
        marker = self.repo / ".claudex-memory"
        identity = marker.read_bytes().rstrip(b"\r\n")
        self.git("config", "core.autocrlf", "false")
        marker.write_bytes(identity + b"\r\n")

        # Both a converted checkout and a legacy CRLF commit identify this pool.
        self.assertTrue(self.cli("restore-plan", self.inputs)["ok"])
        self.git("add", marker.name)
        self.git("commit", "-qm", "Legacy CRLF marker")
        self.assertEqual(self.plan_apply("restore", self.inputs)["installed"], ["check-delivery", "checklist"])

        marker.write_bytes(b"claudex-memory-v1 " + b"0" * 32 + b"\r\n")
        self.git("add", marker.name)
        self.git("commit", "-qm", "Different memory identity")
        self.assertIn("different memory repository", self.cli("restore-plan", self.inputs, 1))

    def test_pin_install_repeat_new_revision_backup(self):
        plan = self.cli("restore-plan", self.inputs)
        self.assertFalse(self.env.exists())
        self.assertFalse(self.state.exists())
        # Uncommitted source edits do not affect the selected Git snapshot.
        self.skill.write_bytes(b"# locally edited source\n")
        actual = self.cli("restore-apply", dict(self.inputs, plan_id=plan["plan_id"]))
        self.assertEqual(actual["installed"], ["check-delivery", "checklist"])
        target = self.env / "skills/check-delivery/SKILL.md"
        self.assertIn("Confirm each", target.read_text())
        pkg = self.env / "packages/checklist/checks.json"
        self.assertEqual(json.loads(pkg.read_bytes())["checks"], ["exists", "sha256"])
        before = self.git("status", "--porcelain")
        self.assertEqual(self.plan_apply("restore", self.inputs)["installed"], [])
        self.assertEqual(self.git("rev-parse", "HEAD"), self.pin)
        self.assertEqual(self.git("status", "--porcelain"), before)
        self.update(lambda items: items[0].update(version="1.0.1", sha256=hashlib.sha256(self.skill.read_bytes()).hexdigest()))
        second = self.plan_apply("restore", self.inputs)
        self.assertEqual(second["installed"], ["check-delivery"])
        self.assertIn("Confirm each", Path(second["items"][0]["backup"]).read_text())
        self.assertEqual(target.read_bytes(), self.skill.read_bytes())
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_hash_mismatch_partial_rerun_and_local_edits(self):
        artifact = self.artifacts / "checklist-1.0.0.json"
        original = artifact.read_bytes()
        artifact.write_bytes(b"changed")
        partial = self.plan_apply("restore", self.inputs, 1)
        self.assertEqual([r["status"] for r in partial["items"]], ["installed", "hash-mismatch"])
        self.assertFalse((self.env / "packages/checklist/checks.json").exists())
        artifact.write_bytes(original)
        self.assertEqual(self.plan_apply("restore", self.inputs)["installed"], ["checklist"])
        local = self.env / "skills/check-delivery/SKILL.md"
        local.write_bytes(b"owner edits")
        result = self.plan_apply("restore", self.inputs, 1)
        self.assertEqual([r["status"] for r in result["items"]], ["local-changes", "dependency-blocked"])
        self.assertEqual(local.read_bytes(), b"owner edits")

    def test_interrupted_receipt_retried_through_cli(self):
        from claudex import restore
        plan = self.cli("restore-plan", self.inputs)
        write = restore._atomic
        def fail_once(path, data):
            if path.parent.name == "receipts" and b'"revision":' in data:
                raise OSError("synthetic interrupted receipt write")
            return write(path, data)
        with mock.patch.object(restore, "_atomic", side_effect=fail_once):
            failure = restore.dispatch("restore-apply", self.repo, {"actor": "owner"},
                                       dict(self.inputs, plan_id=plan["plan_id"]))
        self.assertFalse(failure["ok"])
        self.assertEqual(failure["items"][0]["status"], "failed")
        self.assertEqual(failure["items"][1]["status"], "dependency-blocked")
        self.assertEqual(self.plan_apply("restore", self.inputs)["installed"], ["checklist"])
        self.skill.write_text("# approved new revision")
        self.update(lambda rows: rows[0].update(version="1.1", sha256=hashlib.sha256(self.skill.read_bytes()).hexdigest()))
        self.assertEqual(self.plan_apply("restore", self.inputs)["installed"], ["check-delivery"])

    def test_stale_plan_and_wrong_version(self):
        plan = self.cli("restore-plan", self.inputs)
        (self.artifacts / "checklist-1.0.0.json").unlink()
        self.assertIn("fresh plan", self.cli("restore-apply", dict(self.inputs, plan_id=plan["plan_id"]), 1))
        self.assertFalse(self.env.exists())
        actual = self.plan_apply("restore", dict(self.inputs, host_version="2.0"), 1)
        self.assertEqual([r["status"] for r in actual["items"]], ["incompatible"] * 2)
        self.assertEqual(actual["installed"], [])
        self.assertFalse(self.env.exists())

    def test_review_auth_and_source_safety(self):
        self.update(lambda items: (items[0].update(approved=False), items[1].update(login_required=True)))
        result = self.plan_apply("restore", self.inputs, 1)
        self.assertEqual([r["status"] for r in result["items"]], ["pending-approval", "needs-authentication"])
        self.update(lambda items: items[0].update(source="../outside"))
        self.assertIn("path", self.cli("restore-plan", self.inputs, 1))
        self.assertFalse(self.env.exists())

    def test_gui_json_adapter_preserves_settings_and_customizations(self):
        for host, name in (("claude-desktop", "claude_desktop_config.json"), ("antigravity", "mcp_config.json")):
            cfg = self.root / host / name
            cfg.parent.mkdir()
            before = '{  "user" : "synthetic private setting", "mcpServers" : {"other":{"args":[]}} }\n'
            cfg.write_text(before)
            args = dict(host=host, config=str(cfg), scopes=["project:demo"], state=str(self.state))
            plan = self.cli("adapter-plan", args)
            self.assertNotIn("synthetic private setting", json.dumps(plan))
            act = self.cli("adapter-apply", dict(args, plan_id=plan["plan_id"]))
            self.assertEqual(act["installed"], ["config"])
            self.assertEqual(Path(act["items"][0]["backup"]).read_text(), before)
            self.assertIn('"user" : "synthetic private setting"', cfg.read_text())
            self.assertEqual(json.loads(cfg.read_text())["mcpServers"]["claudex"], plan["stdio"])
            self.assertEqual(self.plan_apply("adapter", args)["installed"], [])
            cfg.write_text(cfg.read_text().replace("project:demo", "project:custom"))
            actual = self.plan_apply("adapter", args, 1)
            self.assertEqual(actual["items"][0]["status"], "local-changes")
            self.assertIn("project:custom", cfg.read_text())

    def test_codex_config_and_guide_preserve_revalidate(self):
        cfg, guide = self.root / "config.toml", self.root / "AGENTS.md"
        cfg.write_text('# user comment\n[mcp_servers.other]\ncommand = "synthetic-other"\n')
        guide.write_text("# Existing guidance\n")
        args = dict(host="codex", config=str(cfg), guide=str(guide), state=str(self.state))
        plan = self.cli("adapter-plan", args)
        cfg.write_text(cfg.read_text() + "# locally updated\n")
        self.assertIn("fresh plan", self.cli("adapter-apply", dict(args, plan_id=plan["plan_id"]), 1))
        self.assertEqual(self.plan_apply("adapter", args)["installed"], ["config", "guide"])
        self.assertEqual(self.plan_apply("adapter", args)["installed"], [])
        self.assertEqual(guide.read_text().count("<!-- ClaudeX begin -->"), 1)
        upgraded = self.plan_apply("adapter", dict(args, scopes=["global", "category:work"]))
        self.assertEqual(upgraded["installed"], ["config"])
        config = tomllib.loads(cfg.read_text())["mcp_servers"]
        self.assertEqual(config["other"]["command"], "synthetic-other")
        self.assertIn("category:work", config["claudex"]["args"])
        self.assertIn("# locally updated", cfg.read_text())
        self.assertIn("# Existing guidance", guide.read_text())

    def test_codex_adapter_can_switch_managed_config_to_read_only(self):
        cfg, guide = self.root / "config.toml", self.root / "AGENTS.md"
        guide.write_text("# Existing guidance\n", encoding="utf-8")
        args = dict(host="codex", config=str(cfg), guide=str(guide), state=str(self.state))
        self.assertEqual(self.plan_apply("adapter", args)["installed"], ["config", "guide"])
        self.assertIn("boolean", self.cli("adapter-plan", dict(args, read_only="false"), 1))

        args["read_only"] = True
        preview = self.cli("adapter-plan", args)
        self.assertNotIn("--read-only", cfg.read_text(encoding="utf-8"))
        self.assertEqual(preview["stdio"]["args"][-2:], ["--read-only", "mcp"])
        applied = self.cli("adapter-apply", dict(args, plan_id=preview["plan_id"]))
        self.assertEqual(applied["installed"], ["config", "guide"])
        self.assertEqual(self.plan_apply("adapter", args)["installed"], [])
        launch = tomllib.loads(cfg.read_text(encoding="utf-8"))["mcp_servers"]["claudex"]
        self.assertEqual(launch, preview["stdio"])
        text = guide.read_text(encoding="utf-8")
        self.assertIn("# Existing guidance", text)
        self.assertIn("without submitting", text)
        self.assertEqual(text.count("<!-- ClaudeX begin -->"), 1)

        del args["read_only"]
        args["scopes"] = ["category:work"]
        result = self.plan_apply("adapter", args)
        self.assertEqual(result["installed"], ["config"])
        self.assertIn("--read-only", result["stdio"]["args"])

        cfg.write_text(cfg.read_text(encoding="utf-8").replace("category:work", "category:custom"), encoding="utf-8")
        blocked = self.plan_apply("adapter", dict(args, read_only=False), 1)
        self.assertEqual([row["status"] for row in blocked["items"]], ["local-changes", "dependency-blocked"])
        self.assertEqual(blocked["installed"], [])
        self.assertEqual(guide.read_text(encoding="utf-8"), text)

    def test_acceptance_restores_the_four_host_configs_in_a_sandbox(self):
        # RESTORE-10: the Windows restore acceptance also plans and applies every host's config, hermetically.
        folder = str(PRODUCT / "acceptance")
        sys.path.insert(0, folder)
        self.addCleanup(sys.path.remove, folder)
        import windows_restore
        sandbox = self.root / "sandbox"
        sandbox.mkdir()
        env = windows_restore.sandbox_env(sandbox)
        for key in ("HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "CLAUDEX_HOME"):
            self.assertTrue(Path(env[key]).is_relative_to(sandbox), key)
        self.assertFalse([k for k in env if k.upper().startswith(("CLAUDE_", "CLAUDECODE", "PYTHON"))])
        report = windows_restore.verify_adapters(sandbox, self.python, self.repo, env)
        self.assertEqual(set(report), {"codex", "claude-desktop", "antigravity", "claude-code"})
        self.assertEqual(report["codex"]["installed"], ["config", "guide"])
        self.assertTrue((sandbox / "home" / ".claudex" / "claude-code" / "hooks.json").is_file())

    def test_rollback_lists_and_removes_files_only_the_newer_revision_installed(self):
        # RESTORE-3: receipts name the files this destination got; one the older manifest lacks is an orphan.
        self.assertEqual(self.plan_apply("restore", self.inputs)["installed"], ["check-delivery", "checklist"])
        extra = self.repo / "skills/extra/SKILL.md"
        extra.parent.mkdir()
        extra.write_bytes(b"# Extra\n")

        def add(items):
            items.append(dict(items[0], id="extra", source="skills/extra/SKILL.md", destination="skills/extra/SKILL.md",
                              sha256=hashlib.sha256(b"# Extra\n").hexdigest()))
        self.update(add)
        newer = self.inputs["revision"]
        self.assertEqual(self.plan_apply("restore", self.inputs)["installed"], ["extra"])
        installed = self.env / "skills/extra/SKILL.md"
        self.assertTrue(installed.is_file())

        older = dict(self.inputs, revision=self.pin)
        preview = self.cli("restore-plan", older)
        self.assertTrue(preview["ok"])
        self.assertEqual([(r["id"], r["status"]) for r in preview["items"]],
                         [("check-delivery", "satisfied"), ("checklist", "satisfied"), ("orphan:skills/extra/SKILL.md", "remove")])
        self.assertTrue(installed.is_file())
        rollback = self.cli("restore-apply", dict(older, plan_id=preview["plan_id"]))
        self.assertTrue(rollback["ok"])
        self.assertEqual((rollback["installed"], rollback["removed"]), ([], ["orphan:skills/extra/SKILL.md"]))
        self.assertFalse(installed.parent.exists())
        self.assertEqual(Path(rollback["items"][2]["backup"]).read_bytes(), b"# Extra\n")
        again = self.cli("restore-plan", older)
        self.assertEqual([r["status"] for r in again["items"]], ["satisfied", "satisfied"])

        # An orphan the owner edited stays in place for review.
        self.assertEqual(self.plan_apply("restore", dict(self.inputs, revision=newer))["installed"], ["extra"])
        installed.write_bytes(b"owner edits")
        kept = self.plan_apply("restore", older, 1)
        self.assertEqual(kept["items"][2]["status"], "local-changes")
        self.assertEqual(installed.read_bytes(), b"owner edits")

    def test_restore_from_another_pool_lists_no_orphans_in_a_shared_destination(self):
        # RESTORE-3: only receipts of the memory repository being restored count; another pool's files stay.
        self.assertEqual(self.plan_apply("restore", self.inputs)["installed"], ["check-delivery", "checklist"])
        first = self.repo
        self.repo = self.root / "memory-b"
        self.addCleanup(setattr, self, "repo", first)
        self.cli("init", {})
        shutil.copytree(FIXTURE / "memory", self.repo, dirs_exist_ok=True)
        self.manifest = self.repo / "manifests/dependencies.yaml"
        def only_one(items):
            items[:] = [dict(items[0], destination="skills/check-delivery-b/SKILL.md")]
        self.update(only_one)
        other = self.cli("restore-plan", self.inputs)
        self.assertEqual([(r["id"], r["status"]) for r in other["items"]], [("check-delivery", "ready")])
        self.cli("restore-apply", dict(self.inputs, plan_id=other["plan_id"]))
        self.assertTrue((self.env / "skills/check-delivery/SKILL.md").is_file())
        self.assertTrue((self.env / "packages/checklist/checks.json").is_file())
        # The first pool's own rollback still sees only its own files.
        self.repo = first
        again = self.cli("restore-plan", dict(self.inputs, revision=self.pin))
        self.assertEqual([r["id"] for r in again["items"]], ["check-delivery", "checklist"])

    def test_crlf_skill_hashed_before_autocrlf_commit(self):
        # RESTORE-5: with autocrlf the author hashes the CRLF working file, while Git stores LF.
        self.git("config", "core.autocrlf", "true")
        crlf = b"# Check delivery\r\n\r\nConfirm each file.\r\n"
        self.skill.write_bytes(crlf)
        self.update(lambda items: items[0].update(version="1.0.1", sha256=hashlib.sha256(crlf).hexdigest()))
        self.assertNotIn(b"\r", subprocess.check_output(
            ["git", "-C", str(self.repo), "cat-file", "blob", self.inputs["revision"] + ":skills/check-delivery/SKILL.md"],
            cwd=PRODUCT, env=ENV))
        result = self.plan_apply("restore", self.inputs)
        self.assertEqual(result["installed"], ["check-delivery", "checklist"])
        self.assertEqual((self.env / "skills/check-delivery/SKILL.md").read_bytes(), crlf)
        self.assertEqual([r["status"] for r in self.cli("restore-plan", self.inputs)["items"]], ["satisfied"] * 2)
        # Only the CRLF form of the committed text is accepted, not any other content.
        self.update(lambda items: items[0].update(sha256=hashlib.sha256(crlf + b"x").hexdigest()))
        self.assertEqual(self.cli("restore-plan", self.inputs, 1)["items"][0]["status"], "hash-mismatch")

    def test_guide_converted_to_crlf_is_not_a_local_change(self):
        # RESTORE-4: a Git checkout with autocrlf or an editor turns the installed guide block into CRLF.
        cfg, guide = self.root / "config.toml", self.root / "AGENTS.md"
        guide.write_bytes(b"# Existing guidance\n")
        args = dict(host="codex", config=str(cfg), guide=str(guide), state=str(self.state))
        self.assertEqual(self.plan_apply("adapter", args)["installed"], ["config", "guide"])
        guide.write_bytes(guide.read_bytes().replace(b"\n", b"\r\n"))
        converted = guide.read_bytes()
        repeat = self.plan_apply("adapter", args)
        self.assertEqual([r["status"] for r in repeat["items"]], ["satisfied", "satisfied"])
        upgraded = self.plan_apply("adapter", dict(args, read_only=True))
        self.assertEqual(upgraded["installed"], ["config", "guide"])
        text = guide.read_bytes()
        self.assertIn(b"without submitting", text)
        self.assertEqual(text.count(b"\n"), text.count(b"\r\n"))
        self.assertEqual(len(text.splitlines()), len(converted.splitlines()))
        # A guide that is CRLF from the start gets the block in CRLF too.
        fresh = self.root / "crlf" / "AGENTS.md"
        fresh.parent.mkdir()
        fresh.write_bytes(b"# Existing guidance\r\n")
        self.assertEqual(self.plan_apply("adapter", dict(args, guide=str(fresh)))["installed"], ["guide"])
        text = fresh.read_bytes()
        self.assertTrue(text.endswith(b"<!-- ClaudeX end -->\r\n"))
        self.assertEqual(text.count(b"\n"), text.count(b"\r\n"))

    @unittest.skipUnless(os.name == "nt", "Windows paths are case-insensitive")
    def test_receipt_found_when_path_case_differs(self):
        # RESTORE-6: the same file under another spelling keeps its receipt, so an upgrade stays an upgrade.
        cfg = self.root / "Desktop" / "claude_desktop_config.json"
        cfg.parent.mkdir()
        args = dict(host="claude-desktop", config=str(cfg), scopes=["global"], state=str(self.state))
        self.assertEqual(self.plan_apply("adapter", args)["installed"], ["config"])
        other = str(cfg.parent).upper().replace("\\", "/") + "/" + cfg.name
        upgraded = self.plan_apply("adapter", dict(args, config=other, scopes=["project:demo"]))
        self.assertEqual([r["status"] for r in upgraded["items"]], ["installed"])
        # A receipt written under the spelled path before this rule is still read.
        from claudex import restore
        receipts = list((self.state / "receipts").glob("*.json"))
        self.assertEqual(len(receipts), 1)
        legacy = self.state / "receipts" / (hashlib.sha256(os.fsencode(Path(other))).hexdigest() + ".json")
        receipts[0].rename(legacy)
        self.assertEqual(restore._receipt(self.state, Path(other)), legacy)
        again = self.plan_apply("adapter", dict(args, config=other, scopes=["global"]))
        self.assertEqual([r["status"] for r in again["items"]], ["installed"])

    def test_legacy_receipt_moves_to_the_normalized_key_on_apply(self):
        # RESTORE-6: a receipt from before the normalized key is rewritten under it, so any spelling finds it after.
        cfg = self.root / "Desktop" / "claude_desktop_config.json"
        cfg.parent.mkdir()
        args = dict(host="claude-desktop", config=str(cfg), scopes=["global"], state=str(self.state))
        self.assertEqual(self.plan_apply("adapter", args)["installed"], ["config"])
        folder = self.state / "receipts"
        normalized = next(folder.glob("*.json"))
        legacy = folder / (hashlib.sha256(os.fsencode(cfg)).hexdigest() + ".json")
        normalized.rename(legacy)
        self.assertEqual(self.plan_apply("adapter", dict(args, scopes=["project:demo"]))["installed"], ["config"])
        self.assertEqual(list(folder.glob("*.json")), [normalized])
        other = str(cfg.parent).upper().replace("\\", "/") + "/" + cfg.name
        preview = self.cli("adapter-plan", dict(args, config=other))
        self.assertEqual([r["status"] for r in preview["items"]], ["upgrade"])

    def test_adapter_rejects_scopes_cli_refuses(self):
        cfg = self.root / "desktop" / "claude_desktop_config.json"
        cfg.parent.mkdir()
        cfg.write_text("{}\n")
        for scopes in (["project:Demo"], ["project:a.b"], ["category:工作"], ["project:-x"], ["project:" + "a" * 81]):
            args = dict(host="claude-desktop", config=str(cfg), scopes=scopes, state=str(self.state))
            self.assertIn("valid scopes", self.cli("adapter-plan", args, 1))
        self.assertEqual(cfg.read_text(), "{}\n")
        args = dict(host="claude-desktop", config=str(cfg), scopes=["project:demo", "global", "project:demo"],
                    state=str(self.state))
        self.assertEqual(self.cli("adapter-plan", args)["stdio"]["args"].count("--scope"), 2)

    def test_planned_launch_ignores_host_directory_package(self):
        cfg = self.root / "desktop" / "claude_desktop_config.json"
        cfg.parent.mkdir()
        plan = self.cli("adapter-plan", dict(host="claude-desktop", config=str(cfg), state=str(self.state)))
        self.assertEqual(plan["stdio"]["args"][:3], ["-I", "-m", "claudex"])
        self.assertEqual(Path(plan["module"]).resolve(), (PRODUCT / "claudex" / "__init__.py").resolve())
        decoy = self.root / "host-project"
        (decoy / "claudex").mkdir(parents=True)
        marker = self.root / "decoy-ran"
        (decoy / "claudex" / "__init__.py").write_text(
            f"open({str(marker)!r}, 'w').close()\nraise SystemExit('decoy')\n", encoding="utf-8")
        frames = "".join(json.dumps(f) + "\n" for f in (
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "synthetic", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}))
        run = subprocess.run([plan["stdio"]["command"], *plan["stdio"]["args"]], input=frames, text=True,
                             cwd=decoy, env=ENV, capture_output=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertFalse(marker.exists())
        replies = [json.loads(line) for line in run.stdout.splitlines()]
        self.assertEqual({t["name"] for t in replies[1]["result"]["tools"]}, {"search", "get", "propose", "feedback"})

    def test_plan_refuses_interpreter_without_isolated_claudex(self):
        probe = subprocess.run([sys.executable, "-I", "-c", "import claudex"], cwd=self.root, env=ENV,
                               capture_output=True)
        if probe.returncode == 0:
            self.skipTest("this interpreter imports ClaudeX in isolated mode")
        cfg = self.root / "desktop" / "claude_desktop_config.json"
        cfg.parent.mkdir()
        proc = subprocess.run([sys.executable, "-m", "claudex", "--repo", str(self.repo), "adapter-plan", "--file", "-"],
                              input=json.dumps(dict(host="claude-desktop", config=str(cfg), state=str(self.state))),
                              text=True, cwd=PRODUCT, env=ENV, capture_output=True)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("install ClaudeX", proc.stderr)
        self.assertFalse(cfg.exists())


class PathAndPlatformTests(unittest.TestCase):
    """In-process checks of restore's path and platform rules; no memory pool is needed."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="claudex-restore-unit-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    @unittest.skipUnless(os.name == "nt", "junctions are a Windows feature")
    def test_junction_refused_without_path_is_junction(self):
        # RESTORE-7: Python 3.11 has no Path.is_junction, so the check must not depend on it.
        import _winapi
        from claudex import restore
        target = self.root / "elsewhere"
        target.mkdir()
        link = self.root / "env"
        _winapi.CreateJunction(str(target), str(link))
        self.addCleanup(os.rmdir, link)
        with mock.patch.object(Path, "is_junction", lambda self: False, create=True):
            with self.assertRaises(ValueError):
                restore._absolute(link / "skills" / "SKILL.md")
            with self.assertRaises(ValueError):
                restore._absolute(link)
        self.assertEqual(restore._absolute(target / "x"), target / "x")

    def test_project_guide_upgrade_after_crlf_conversion(self):
        # RESTORE-4: the receipt holds the block written with LF; the same block read back as CRLF is still ours.
        from claudex import restore
        state, target = self.root / "state", self.root / "CLAUDE.md"
        target.write_bytes(b"# Project\n")

        def block(scope):
            return lambda nl: restore._project_guide(self.root / "memory", scope, nl)

        row, payload = restore._guide_row(target, block("project:one"), "project:one", state, False)
        self.assertEqual(row["status"], "ready")
        target.write_bytes(payload)
        restore._atomic(restore._receipt(state, target), restore._packed({"id": row["id"], "managed": row["managed"]}))
        target.write_bytes(payload.replace(b"\n", b"\r\n"))
        self.assertEqual(restore._guide_row(target, block("project:one"), "project:one", state, False)[0]["status"],
                         "satisfied")
        row, payload = restore._guide_row(target, block("project:two"), "project:two", state, False)
        self.assertEqual(row["status"], "upgrade")
        self.assertIn(b"scope: project:two (read together with global).\r\n", payload)
        removed, payload = restore._guide_row(target, block("project:one"), "project:one", state, True)
        self.assertEqual(removed["status"], "upgrade")
        self.assertEqual(payload, b"# Project\r\n")

    def test_architecture_aliases(self):
        # RESTORE-8: Windows reports AMD64 and ARM64, Linux x86_64 and aarch64, macOS x86_64 and arm64.
        from claudex import restore
        item = {"os": ["any"], "hosts": {"codex": {"min": "1.0", "max": "1.9"}}}
        for machine, listed, expected in (("AMD64", "x86_64", True), ("x86_64", "amd64", True), ("x64", "x86_64", True),
                                          ("ARM64", "aarch64", True), ("aarch64", "arm64", True),
                                          ("AMD64", "arm64", False), ("i686", "x86", True), ("x86", "x86_64", False)):
            with mock.patch.object(restore.platform, "machine", return_value=machine):
                self.assertEqual(restore._compatible(dict(item, arch=[listed]), "codex", "1.2"), expected,
                                 (machine, listed))


class AllowlistTests(unittest.TestCase):
    def test_an_allowlist_item_may_carry_its_own_candidate_scope(self):
        from claudex import restore
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve() / "demo"
            root.mkdir()
            guarded = (Path(temp).resolve() / "pool",)
            item = {"root": str(root), "scope": "project:demo"}
            self.assertEqual(restore._allowlist([item], guarded), [item])
            self.assertEqual(restore._allowlist([dict(item, candidate_scope="project")], guarded),
                             [dict(item, candidate_scope="project")])
            for bad in (dict(item, candidate_scope="all"), dict(item, extra=1)):
                with self.assertRaises(ValueError):
                    restore._allowlist([bad], guarded)


if __name__ == "__main__":
    unittest.main()
