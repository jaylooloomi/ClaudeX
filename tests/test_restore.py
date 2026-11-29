"""Subprocess acceptance tests using only temporary synthetic memory, hosts and data."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest import mock
from pathlib import Path

PRODUCT = Path(__file__).resolve().parents[1]
FIXTURE = PRODUCT / "examples" / "restore"
ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}


class RestoreTests(unittest.TestCase):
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
        proc = subprocess.run([sys.executable, "-m", "claudex", "--repo", str(self.repo),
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


if __name__ == "__main__":
    unittest.main()
