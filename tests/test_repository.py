import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from claudex import repository as r
from claudex.pool import format_topic, parse_topic


ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
HOLDER = ("import sys, time\nfrom pathlib import Path\nfrom claudex.repository import lock\n"
          "with lock(Path(sys.argv[1])):\n    print('locked', flush=True)\n    time.sleep(float(sys.argv[2]))\n")


class MemoryGitTests(unittest.TestCase):
    def setUp(self):
        self.sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(self.sandbox.cleanup)
        self.base = Path(self.sandbox.name).resolve()
        self.one = self.base / "machine-a"
        self.two = self.base / "machine-b"
        self.remote = str(self.base / "synthetic.git")
        self.call("init")

    def call(self, action, repo=None, **args):
        return r.dispatch(action, repo or self.one, {"actor": "owner"}, args)

    def configure(self, remote=None):
        remote = remote or self.remote
        preview = self.call("remote-preview", remote=remote)
        self.call("remote-set", **preview, private_confirmed=True)

    def online(self):
        r.git(self.base, "init", "--bare", "-b", "main", self.remote)
        self.configure()
        self.call("sync", push=True, expected_remote=self.remote)

    def connect(self):
        return self.call("connect", self.two, remote=self.remote, private_confirmed=True)

    def add(self, repo, topic, text, stable_id=None):
        path = repo / "memory" / (topic + ".md")
        path.parent.mkdir(exist_ok=True)
        data = {"topic": topic, "id": stable_id or topic, "title": topic, "type": "lesson",
                "scope": "global", "source_ref": "synthetic", "evidence": "fixture",
                "why": "Git protocol test", "applies": "fixture", "excludes": "",
                "body": text, "approved_at": "2026-11-28T00:00:00Z",
                "proposed_at": "2026-11-28T00:00:00Z"}
        path.write_text(format_topic([data]), encoding="utf-8")
        r.git(repo, "add", "--", str(path))
        r.git(repo, "commit", "-qm", "Approve synthetic " + topic)
        return r.head(repo)

    def test_idempotent_init_health_and_local_mode(self):
        version = r.head(self.one)
        self.assertFalse(self.call("init")["changed"])
        self.assertTrue(self.call("status")["clean"])
        self.assertEqual(self.call("health")["private_write"], "passed")
        self.assertEqual(self.call("sync"), {"status": "local-only", "version": version})
        with self.assertRaises(ValueError):
            self.call("sync", push=True)
        self.assertEqual(r.head(self.one), version)
        self.assertEqual(r.git(self.one, "rev-list", "--count", "HEAD"), "1")
        self.assertEqual(r.git(self.one, "ls-files").splitlines(), [".claudex-memory", "MEMORY.md"])

    def test_bare_two_machines_offline_merge_backup_and_repeat(self):
        self.online()
        self.assertTrue(self.connect()["changed"])
        self.assertFalse(self.connect()["changed"])
        (r.private_dir(self.one) / "candidate").write_text("unapproved synthetic proposal")
        offline = self.base / "temporarily-unavailable.git"
        os.rename(self.remote, offline)
        version_a = self.add(self.one, "alpha", "Synthetic A")
        with self.assertRaises(ValueError):
            self.call("sync", push=True, expected_remote=self.remote)
        self.assertEqual(version_a, r.head(self.one))
        os.rename(offline, self.remote)
        version_b = self.add(self.two, "beta", "Synthetic B")
        self.call("sync", self.two, push=True, expected_remote=self.remote)
        merged = self.call("sync", push=True, expected_remote=self.remote)
        self.assertEqual(merged["status"], "synchronized")
        version = merged["version"]
        self.assertEqual(r.git(self.one, "show", "-s", "--format=%P", version), f"{version_a} {version_b}")
        self.assertEqual(self.call("sync", self.two)["version"], version)
        self.assertEqual(self.call("sync", push=True, expected_remote=self.remote)["version"], version)
        self.assertEqual(self.call("health", self.two, remote=True)["remote_version"], version)
        backup = self.base / "independent-backup.git"
        r.git(self.base, "clone", "--bare", "--no-local", "--", self.remote, str(backup))
        recovered = self.base / "recovered"
        self.call("connect", recovered, remote=str(backup), private_confirmed=True)
        self.assertEqual(r.head(recovered), version)
        self.assertEqual(parse_topic((recovered / "memory" / "alpha.md").read_text())[0]["body"], "Synthetic A")
        self.assertEqual(parse_topic((recovered / "memory" / "beta.md").read_text())[0]["body"], "Synthetic B")
        self.assertNotIn("candidate", r.git(recovered, "ls-files"))
        self.assertFalse((r.private_dir(recovered) / "candidate").exists())

    def test_same_topic_conflict_keeps_both_heads_worktree(self):
        self.online()
        self.connect()
        local = self.add(self.one, "same", "local synthetic")
        other = self.add(self.two, "same", "different synthetic")
        self.call("sync", self.two, push=True, expected_remote=self.remote)
        with self.assertRaisesRegex(ValueError, "topic conflict") as caught:
            self.call("sync", push=True, expected_remote=self.remote)
        self.assertIn(local, str(caught.exception))
        self.assertIn(other, str(caught.exception))
        self.assertEqual(r.head(self.one), local)
        self.assertEqual(parse_topic(r.git(self.one, "show", other + ":memory/same.md"))[0]["body"], "different synthetic")
        self.assertEqual(r.git(self.base, "--git-dir=" + self.remote, "rev-parse", "main"), other)
        self.assertTrue(r.clean(self.one))

    def test_distinct_files_conflicting_id_preserved(self):
        self.online()
        self.connect()
        local = self.add(self.one, "design", "First statement", stable_id="same")
        remote = self.add(self.two, "layout", "Second statement", stable_id="same")
        self.call("sync", self.two, push=True, expected_remote=self.remote)
        with self.assertRaisesRegex(ValueError, "related entries require review"):
            self.call("sync", push=True, expected_remote=self.remote)
        self.assertEqual(r.head(self.one), local)
        self.assertEqual(r.git(self.base, "--git-dir=" + self.remote, "rev-parse", "main"), remote)
        self.assertTrue(r.clean(self.one))

    def test_remote_refusal_and_dirty_worktree_keep_local_content(self):
        self.online()
        approved = self.add(self.one, "alpha", "approved synthetic")
        path = self.one / "memory/alpha.md"
        path.write_text("uncommitted changes", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "local changes preserved"):
            self.call("sync", push=True, expected_remote=self.remote)
        self.assertEqual(path.read_text(), "uncommitted changes")
        r.git(self.one, "restore", "memory/alpha.md")
        # Bare remote configured to reject all updates. No hooks or network.
        r.git(self.base, "--git-dir=" + self.remote, "config", "receive.denyCurrentBranch", "refuse")
        r.git(self.base, "--git-dir=" + self.remote, "config", "receive.hideRefs", "refs/heads/main")
        with self.assertRaisesRegex(ValueError, "git push failed"):
            self.call("sync", push=True, expected_remote=self.remote)
        self.assertEqual(r.head(self.one), approved)
        self.assertNotEqual(r.git(self.base, "--git-dir=" + self.remote, "rev-parse", "main"), approved)

    def test_revert_exact_diff_restore_history_and_noop(self):
        v1 = self.add(self.one, "same", "rule A\n")
        v2 = self.add(self.one, "same", "rule B\n")
        first = self.call("revert-preview", version=v1)
        self.assertIn("+rule A", first["diff"])
        self.assertIn("-rule B", first["diff"])
        self.add(self.one, "next", "separate synthetic topic")
        with self.assertRaisesRegex(ValueError, "stale"):
            self.call("revert", **first)
        second = self.call("revert-preview", version=v1)
        restored = self.call("revert", **second)
        self.assertTrue(restored["changed"])
        self.assertNotEqual(restored["version"], v1)
        self.assertEqual(r.git(self.one, "rev-parse", "HEAD^{tree}"), r.git(self.one, "rev-parse", v1 + "^{tree}"))
        self.assertEqual(parse_topic(r.git(self.one, "show", v2 + ":memory/same.md"))[0]["body"], "rule B")
        self.assertFalse(self.call("revert", **self.call("revert-preview", version=v1))["changed"])

    def test_other_repositories_creds_nonempty_and_host_refused(self):
        for path in (r.PRODUCT, r.PRODUCT / "unsafe-memory", self.one / "nested"):
            with self.assertRaises(ValueError):
                self.call("init", path)
        dest = self.base / "not-memory"
        dest.mkdir()
        (dest / "keep").write_text("unrelated")
        with self.assertRaises(ValueError):
            self.call("init", dest)
        self.assertEqual((dest / "keep").read_text(), "unrelated")
        for remote in ("https://user@example.test/org/r", "http://example.test/r",
                       "-remote-option", "https://example.test/r?token=synthetic"):
            with self.assertRaises(ValueError):
                self.call("remote-preview", remote=remote)
        for remote in ("ssh://git@example.test/org/r", "git@example.test:org/r",
                       "https://example.test/org/r"):
            self.assertEqual(self.call("remote-preview", remote=remote)["remote"], remote)
        with self.assertRaises(ValueError):
            r.dispatch("status", self.one, {"actor": "host"}, {})
        with self.assertRaises(ValueError):
            self.call("connect", self.two, remote=self.remote)
        self.assertFalse(self.two.exists())

    def test_remote_policy_stale_or_different_target(self):
        preview = self.call("remote-preview", remote=self.remote)
        self.add(self.one, "alpha", "synthetic")
        with self.assertRaisesRegex(ValueError, "review"):
            self.call("remote-set", **preview, private_confirmed=True)
        self.configure()
        with self.assertRaisesRegex(ValueError, "exact approved remote"):
            self.call("sync", push=True, expected_remote=str(self.base / "different.git"))
        other = self.base / "other"
        self.call("init", other)
        self.configure(str(other))
        with self.assertRaisesRegex(ValueError, "different memory identity"):
            self.call("sync")

    def test_lock_is_released_by_exiting_process(self):
        signature = r.head(self.one)
        with r.lock(self.one), patch.object(r, "LOCK_WAIT", 0.1):
            with self.assertRaisesRegex(ValueError, "lock"):
                self.call("status")
        probe = "from claudex.repository import lock; from pathlib import Path; import os,sys; " \
                "handle=lock(Path(sys.argv[1])); handle.__enter__(); os._exit(3)"
        proc = subprocess.run([os.sys.executable, "-c", probe, str(self.one)], cwd=r.PRODUCT, env=ENV)
        self.assertEqual(proc.returncode, 3)
        self.assertEqual(self.call("status")["version"], signature)

    def test_push_checks_removed_history_and_destination(self):
        self.online()
        start = r.head(self.one)
        flag = self.one / "untracked-export.txt"
        flag.write_text("synthetic test only")
        r.git(self.one, "add", "untracked-export.txt")
        r.git(self.one, "commit", "-qm", "Synthetic unrelated file")
        flag.unlink()
        r.git(self.one, "add", "-u")
        r.git(self.one, "commit", "-qm", "Remove synthetic test file")
        with self.assertRaisesRegex(ValueError, "unapproved paths"):
            self.call("sync", push=True, expected_remote=self.remote)
        self.assertEqual(r.git(self.base, "--git-dir=" + self.remote, "rev-parse", "main"), start)
        r.git(self.one, "config", "url.https://example.test/.insteadOf", self.remote)
        with self.assertRaisesRegex(ValueError, "rewriting changes"):
            self.call("sync")

    def test_cli_new_sync_connect_health(self):
        def cli(repo, action, **args):
            invocation = [os.sys.executable, "-B", "-m", "claudex", "--repo", str(repo),
                          action, "--json", json.dumps(args)]
            result = subprocess.run(invocation, cwd=r.PRODUCT, env=ENV, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        source = self.base / "cli-a"
        target = self.base / "cli-b"
        first = cli(source, "init")
        r.git(self.base, "init", "--bare", "-b", "main", self.remote)
        plan = cli(source, "remote-preview", remote=self.remote)
        cli(source, "remote-set", **plan, private_confirmed=True)
        self.assertEqual(cli(source, "sync", push=True, expected_remote=self.remote)["remote_version"],
                         first["version"])
        self.assertEqual(cli(target, "connect", remote=self.remote, private_confirmed=True)["version"],
                         first["version"])
        self.assertEqual(cli(target, "health", remote=True)["remote_check"], "matching commit")
        self.assertFalse(cli(target, "connect", remote=self.remote, private_confirmed=True)["changed"])

    def test_invalid_connect_does_not_leave_partial_install(self):
        with self.assertRaisesRegex(ValueError, "git fetch failed"):
            self.call("connect", self.two, remote=self.remote, private_confirmed=True)
        self.assertFalse(self.two.exists())
        self.assertFalse(list(self.base.glob(".claudex-setup-*")))

    def hold_lock(self, seconds):
        holder = subprocess.Popen([sys.executable, "-c", HOLDER, str(self.one), str(seconds)],
                                  cwd=r.PRODUCT, env=ENV, stdout=subprocess.PIPE, text=True)
        self.addCleanup(holder.communicate)
        self.assertEqual(holder.stdout.readline().strip(), "locked")

    def test_lock_waits_for_brief_holder(self):
        self.hold_lock(2.0)
        start = time.monotonic()
        self.assertEqual(self.call("status")["version"], r.head(self.one))
        self.assertGreater(time.monotonic() - start, 0.5)

    def test_lock_wait_is_bounded(self):
        self.hold_lock(4)
        start = time.monotonic()
        with patch.object(r, "LOCK_WAIT", 0.2), self.assertRaisesRegex(ValueError, "memory lock"):
            self.call("status")
        self.assertLess(time.monotonic() - start, 3)
        with self.assertRaisesRegex(ValueError, "lock wait"):
            with r.lock(self.one, r.LOCK_WAIT_MAX + 1):
                pass

    def test_private_config_defaults_atomic_write_and_unknown_keys(self):
        version = r.head(self.one)
        private = r.private_dir(self.one)
        before = sorted(p.name for p in private.iterdir())
        self.assertEqual(r.read_config(self.one), {"inbox_scopes": ["global"]})
        self.assertFalse((private / "config.json").exists())
        settings = {"inbox_scopes": ["global", "project:demo"], "later": {"kept": [1, "two"]}}
        r.write_config(self.one, settings)
        self.assertEqual(r.read_config(self.one), settings)
        self.assertEqual(sorted(p.name for p in private.iterdir()), sorted([*before, "config.json"]))
        r.write_config(self.one, dict(r.read_config(self.one), inbox_scopes=["global"]))
        self.assertEqual(json.loads((private / "config.json").read_text(encoding="utf-8")),
                         {"inbox_scopes": ["global"], "later": {"kept": [1, "two"]}})
        (private / "config.json").write_text('{"later": true}', encoding="utf-8")
        self.assertEqual(r.read_config(self.one), {"inbox_scopes": ["global"], "later": True})
        for bad in ([], {"inbox_scopes": "global"}, {"inbox_scopes": ["Global"]},
                    {"inbox_scopes": ["global", "global"]}, {"inbox_scopes": [1]}):
            with self.assertRaisesRegex(ValueError, "config", msg=repr(bad)):
                r.write_config(self.one, bad)
        with self.assertRaises(TypeError):
            r.write_config(self.one, {"inbox_scopes": ["global"], "later": object()})
        self.assertEqual(sorted(p.name for p in private.iterdir()), sorted([*before, "config.json"]))
        (private / "config.json").write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "config"):
            r.read_config(self.one)
        self.assertEqual((r.head(self.one), r.clean(self.one)), (version, True))
