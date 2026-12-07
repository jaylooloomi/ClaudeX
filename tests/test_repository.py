import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from neuron_hands import layout, pool, scaffold, schema
from neuron_hands import repository as r
from neuron_hands.pool import format_topic, parse_topic


ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
HOLDER = ("import sys, time\nfrom pathlib import Path\nfrom neuron_hands.repository import lock\n"
          "with lock(Path(sys.argv[1])):\n    print('locked', flush=True)\n    time.sleep(float(sys.argv[2]))\n")


def stored(ident, kind, **extra):
    """An approved synthetic entry as parse_topic returns it."""
    return dict({"topic": ident, "id": ident, "title": "Title " + ident, "type": kind, "scope": "global",
                 "source_ref": "synthetic", "evidence": "fixture", "why": "Git protocol test", "applies": "fixture",
                 "excludes": "", "body": "Synthetic " + ident, "status": "active", "source_kind": "joint",
                 "tags": [], "links": [], "approved_at": "2026-11-28T00:00:00Z",
                 "proposed_at": "2026-11-28T00:00:00Z"}, **extra)


class GitFixture(unittest.TestCase):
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

    def approve(self, repo, path, item, listed):
        """Commit one topic file with MEMORY.md regenerated from `listed`, as an M1 approval does."""
        current = r.head(repo)
        tree = layout.build_tree(repo, current, {path: format_topic([item]), "MEMORY.md": layout.memory_index(listed)})
        r.git(repo, "merge", "--ff-only", r.git(repo, "commit-tree", tree, "-p", current, "-m", "Approve " + item["id"]))
        return r.head(repo)

    def diverge(self):
        """Two clones approve different entries; both rewrite the same MEMORY.md line."""
        self.online()
        self.connect()
        alpha = ("experiences/engineering/alpha.md", stored("alpha", "lesson", domains=["engineering"]))
        beta = ("experiences/research/beta.md", stored("beta", "decision", domains=["research", "market"]))
        local = self.approve(self.one, *alpha, [alpha])
        remote = self.approve(self.two, *beta, [beta])
        self.call("sync", self.two, push=True, expected_remote=self.remote)
        return alpha, beta, local, remote


class MemoryGitTests(GitFixture):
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
        self.assertEqual(r.git(self.one, "ls-files").splitlines(),
                         [".claudex-memory", ".gitignore", "AGENTS.md", "CLAUDE.md", "MEMORY.md", "RULES.md"])
        # Blobs hold the generated LF text exactly; the CRLF working copy does not matter.
        expected = {**scaffold.files(), "MEMORY.md": layout.memory_index([])}
        self.assertEqual({path: r.git_bytes(self.one, "show", "HEAD:" + path).decode() for path in expected}, expected)
        self.assertRegex(r.git_bytes(self.one, "show", "HEAD:.claudex-memory").decode(), r"\Aclaudex-memory-v1 [0-9a-f]{32}\n\Z")
        self.assertEqual(sorted(p.name for p in self.one.iterdir() if p.is_dir()),
                         [".git", "experiences", "inbox", "preferences", "rules", "workflows"])
        self.assertEqual(json.loads((r.private_dir(self.one) / "config.json").read_text(encoding="utf-8")),
                         {"inbox_scopes": ["global"]})
        (self.one / "inbox" / "draft.md").write_text("synthetic candidate", encoding="utf-8")
        self.assertTrue(self.call("status")["clean"])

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
        # A clean merge regenerates the index from the merged topic files as well.
        self.assertIn("## memory/ (legacy)\n\n- `alpha` alpha (global)\n- `beta` beta (global)\n",
                      r.git_bytes(self.one, "show", version + ":MEMORY.md").decode())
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

    def test_sync_merge_regenerates_a_conflicting_memory_index(self):
        alpha, beta, local, remote = self.diverge()
        r.git(self.one, "fetch", "-q", "--no-tags", self.remote, "main")
        probe = r._run(self.one, "merge-tree", "--write-tree", "--name-only", "--no-messages", local, remote, check=False)
        self.assertEqual((probe.returncode, probe.stdout.decode().split("\n")[1:]), (1, ["MEMORY.md", ""]))
        merged = self.call("sync", push=True, expected_remote=self.remote)
        version = merged["version"]
        self.assertEqual(merged["status"], "synchronized")
        self.assertEqual(r.git(self.one, "show", "-s", "--format=%P", version), f"{local} {remote}")
        self.assertEqual(r.git(self.one, "rev-list", "--merges", "--count", "HEAD"), "1")
        index = layout.memory_index([alpha, beta])
        self.assertEqual(r.git_bytes(self.one, "show", version + ":MEMORY.md").decode(), index)

        def files(rev):
            return set(r.git(self.one, "ls-tree", "-r", "--name-only", rev).splitlines())
        self.assertEqual(files(version), files(local) | files(remote))
        self.assertTrue(r.clean(self.one))
        self.assertFalse([n for n in ("MERGE_HEAD", "MERGE_MSG", "AUTO_MERGE") if (self.one / ".git" / n).exists()])
        self.assertEqual((self.one / "MEMORY.md").read_text(encoding="utf-8"), index)
        self.assertEqual(self.call("sync", self.two)["version"], version)
        self.assertEqual(r.git_bytes(self.two, "show", "HEAD:MEMORY.md").decode(), index)
        self.assertEqual(self.call("sync", push=True, expected_remote=self.remote)["version"], version)

    def test_sync_merge_refuses_conflicts_beyond_the_index(self):
        alpha, beta, local, remote = self.diverge()
        real = r._run

        def other_conflict(repo, *args, **kwargs):
            proc = real(repo, *args, **kwargs)
            if "merge-tree" in args:
                proc.stdout += alpha[0].encode() + b"\0"
            return proc
        with patch.object(r, "_run", other_conflict), self.assertRaisesRegex(ValueError, "merge conflict needs review"):
            self.call("sync", push=True, expected_remote=self.remote)
        self.assertEqual(r.head(self.one), local)
        self.assertTrue(r.clean(self.one))
        self.assertFalse([n for n in ("MERGE_HEAD", "MERGE_MSG", "AUTO_MERGE") if (self.one / ".git" / n).exists()])
        self.assertEqual(r.git(self.base, "--git-dir=" + self.remote, "rev-parse", "main"), remote)
        (self.one / "RULES.md").write_text("locally edited rules\n", encoding="utf-8")
        r.git(self.one, "commit", "-qam", "Edit generated rules by hand")
        with self.assertRaisesRegex(ValueError, "cross-topic merge needs review"):
            self.call("sync", push=True, expected_remote=self.remote)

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

    def test_push_accepts_another_spelling_of_the_approved_path(self):
        # CORE-11: forward slashes or another drive letter case still name the approved local remote.
        self.online()
        spellings = [Path(self.remote).as_posix(), self.remote + os.sep + "."]
        if os.name == "nt":
            spellings.append(self.remote[0].swapcase() + self.remote[1:])
        for n, spelling in enumerate(spellings):
            self.add(self.one, f"spelling-{n}", "synthetic")
            self.assertEqual(self.call("sync", push=True, expected_remote=spelling)["status"], "synchronized")
        for other in (str(self.base / "different.git"), "synthetic.git", ""):
            with self.assertRaisesRegex(ValueError, "exact approved remote"):
                self.call("sync", push=True, expected_remote=other)

    def test_lock_is_released_by_exiting_process(self):
        signature = r.head(self.one)
        with r.lock(self.one), patch.object(r, "LOCK_WAIT", 0.1):
            with self.assertRaisesRegex(ValueError, "lock"):
                self.call("status")
        probe = "from neuron_hands.repository import lock; from pathlib import Path; import os,sys; " \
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
            invocation = [os.sys.executable, "-B", "-m", "neuron_hands", "--repo", str(repo),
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
        # A connected copy is usable at once: same layout on disk and the default private settings.
        self.assertTrue(all((target / folder).is_dir() for folder in (*layout.MEMORY_DIRS, "inbox")))
        self.assertEqual(r.read_config(target), {"inbox_scopes": ["global"]})
        self.assertTrue((r.private_dir(target) / "config.json").is_file())

    def test_invalid_connect_does_not_leave_partial_install(self):
        with self.assertRaisesRegex(ValueError, "git fetch failed"):
            self.call("connect", self.two, remote=self.remote, private_confirmed=True)
        self.assertFalse(self.two.exists())
        self.assertFalse(list(self.base.glob(".neuron-hands-setup-*")))

    def test_remote_that_is_not_a_memory_pool_is_named(self):
        # A new GitHub or Forgejo repository created with "Add a README" already has a main branch without the
        # .claudex-memory marker. Connect and sync must say so plainly and change nothing.
        r.git(self.base, "init", "--bare", "-b", "main", self.remote)
        seed = self.base / "seed"
        r.git(self.base, "init", "-b", "main", str(seed))
        (seed / "README.md").write_text("# synthetic\n", encoding="utf-8")
        r.git(seed, "add", "README.md")
        r.git(seed, "commit", "-qm", "Initial commit")
        r.git(seed, "push", "-q", self.remote, "main")
        readme = r.git(self.base, "--git-dir=" + self.remote, "rev-parse", "main")
        hint = "remote branch main is not an Agents Neuron Hands memory pool"
        with self.assertRaisesRegex(ValueError, hint + r".*empty repository"):
            self.call("connect", self.two, remote=self.remote, private_confirmed=True)
        self.assertFalse(self.two.exists())
        self.assertFalse(list(self.base.glob(".neuron-hands-setup-*")))
        self.configure()
        version = r.head(self.one)
        with self.assertRaisesRegex(ValueError, hint):
            self.call("sync", push=True, expected_remote=self.remote)
        self.assertEqual(r.head(self.one), version)
        self.assertEqual(r.git(self.base, "--git-dir=" + self.remote, "rev-parse", "main"), readme)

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

    @unittest.skipUnless(os.name == "nt", "byte-range locks on an empty file are a Windows case")
    def test_lock_on_a_fresh_empty_file_waits_instead_of_failing(self):
        # Two writers can both find writer.lock empty; the one that locks first holds byte 0 before the other
        # pads the file, and that padding write must count as contention, not end in PermissionError.
        import msvcrt
        path = r.private_dir(self.one) / "writer.lock"
        path.write_bytes(b"")
        with path.open("r+b") as holder:
            msvcrt.locking(holder.fileno(), msvcrt.LK_NBLCK, 1)
            try:
                with self.assertRaisesRegex(ValueError, "memory lock"):
                    with r.lock(self.one, 0.2):
                        pass
            finally:
                holder.seek(0)
                msvcrt.locking(holder.fileno(), msvcrt.LK_UNLCK, 1)
        with r.lock(self.one, 0.2):
            pass
        self.assertEqual(path.stat().st_size, 1)

    def test_private_config_defaults_atomic_write_and_unknown_keys(self):
        version = r.head(self.one)
        private = r.private_dir(self.one)
        self.assertEqual(json.loads((private / "config.json").read_text(encoding="utf-8")), {"inbox_scopes": ["global"]})
        # A pool initialized before init wrote config.json reads the defaults without creating the file.
        (private / "config.json").unlink()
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

    def test_private_config_failed_write_keeps_the_old_file(self):
        private = r.private_dir(self.one)
        r.write_config(self.one, {"inbox_scopes": ["global", "project:demo"]})
        before = (private / "config.json").read_bytes()
        for name in ("replace", "fsync"):
            with patch.object(r.os, name, side_effect=OSError("synthetic failure")):
                with self.assertRaises(OSError):
                    r.write_config(self.one, {"inbox_scopes": ["global"]})
            self.assertEqual((private / "config.json").read_bytes(), before)
            self.assertEqual([p.name for p in private.iterdir() if p.name.startswith(".config-")], [])

    def test_private_config_retries_a_busy_replace(self):
        busy = OSError("sharing violation")
        busy.winerror = 32
        real = os.replace
        calls = []

        def replace(source, target):
            calls.append(target)
            if len(calls) < 3:
                raise busy
            real(source, target)

        with patch.object(r.os, "replace", replace), patch.object(r.time, "sleep"):
            r.write_config(self.one, {"inbox_scopes": ["global", "project:demo"]})
        self.assertEqual(len(calls), 3)
        self.assertEqual(r.read_config(self.one)["inbox_scopes"], ["global", "project:demo"])

    def test_private_config_reading_rules(self):
        path = r.private_dir(self.one) / "config.json"
        path.write_bytes(b"\xef\xbb\xbf" + json.dumps({"inbox_scopes": ["global"], "kept": 1}).encode())
        self.assertEqual(r.read_config(self.one), {"inbox_scopes": ["global"], "kept": 1})
        for text in ('{"inbox_scopes": ["global"], "n": NaN}', '{"inbox_scopes": ["global"], "n": Infinity}',
                     '{"inbox_scopes": ["global"], "n": -Infinity}', '{"inbox_scopes": ', "\x00"):
            path.write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "^invalid private config", msg=repr(text)):
                r.read_config(self.one)

    def test_tree_allowlist_follows_the_layout(self):
        base = r.head(self.one)

        def commit(changes=None, records=None):
            # Reserved names cannot be written by Agents Neuron Hands but can arrive in commits made elsewhere.
            with patch.object(layout, "_component_ok", lambda part: part not in ("", ".", "..")):
                tree = r.git(self.one, "mktree", "-z", input_bytes=records.encode()) if records else \
                    layout.build_tree(self.one, base, changes)
            return r.git(self.one, "commit-tree", tree, "-p", base, "-m", "Synthetic tree")

        allowed = ["CLAUDE.md", "AGENTS.md", "RULES.md", ".gitignore", "MEMORY.md", "preferences/tone.md",
                   "rules/export.md", "workflows/release-check.md", "experiences/engineering/windows.md",
                   "experiences/new-area/tools.md", "memory/old.md", "skills/check/SKILL.md",
                   "manifests/dependencies.yaml", "adapters/claude-code.json", "setup/notes.md"]
        r._check_tree(self.one, commit({path: "synthetic\n" for path in allowed}))
        # The new folders are added to the allowlist; memory/ and rules/ keep accepting what pre-M1 pools held.
        legacy = ["rules/README.md", "memory/notes.txt", "memory/a/b.md", "rules/Export.md"]
        r._check_tree(self.one, commit({path: "synthetic\n" for path in legacy}))
        for path in ("inbox/candidate.md", "notes.md", "TASKS.md", "skills", "memory", "experiences/windows.md",
                     "preferences/sub/tone.md", "preferences/README.md", "workflows/notes.txt",
                     "experiences/aux/tools.md", "skills/.hidden/x.md", ".neuron-hands/x.md", "memory/.hidden.md",
                     "experiences/cc-auto/tools.md"):
            with self.assertRaisesRegex(ValueError, "unapproved paths", msg=path):
                r._check_tree(self.one, commit({path: "synthetic\n"}))
        target = r.git(self.one, "hash-object", "-w", "--stdin", input_bytes=b"MEMORY.md")
        link = r.git(self.one, "ls-tree", "-z", base) + f"120000 blob {target}\tRULES.md\0"
        with self.assertRaisesRegex(ValueError, "links"):
            r._check_tree(self.one, commit(records=link))

    def test_product_checks_cover_the_snapshot_origin_and_git_opens_no_window(self):
        # Design 4.1: inside a runtime snapshot, the checkout it came from is product too.
        origin = self.base / "origin-checkout"
        origin.mkdir()
        owner = {"actor": "owner", "scopes": ["global"]}
        item = {k: v for k, v in stored("gate", "acceptance").items()
                if k not in {"approved_at", "proposed_at", "status", "source_kind", "tags", "links"}}
        item.update(background="synthetic gate check", basis="observed", purpose="product checks cover the origin")
        # Decision E: the entry applies at once.
        self.assertEqual(pool.dispatch("propose", self.one, owner, {"event_id": "gate", "entry": item})["status"],
                         "approved")
        receipt = origin / "receipt.json"
        receipt.write_text("{}", encoding="utf-8")
        with patch("neuron_hands.runtime.product_roots", return_value=[r.PRODUCT, origin]):
            with self.assertRaisesRegex(ValueError, "outside the product"):
                r._separate(origin / "pool")
            with self.assertRaisesRegex(ValueError, "product cannot be the memory remote"):
                r._remote(str(origin / "remote.git"))
            with self.assertRaisesRegex(ValueError, "independent local verifier"):
                pool.dispatch("authorize", self.one, owner, {"id": "gate", "receipt_file": str(receipt)})
        self.assertEqual(r._separate(origin / "pool"), origin / "pool")
        self.assertEqual(pool.dispatch("authorize", self.one, owner, {"id": "gate", "receipt_file": str(receipt)})["status"],
                         "authorized")
        with patch.object(r.subprocess, "run", wraps=subprocess.run) as run:
            r.head(self.one)
        self.assertEqual(run.call_args.kwargs["creationflags"], 0x08000000 if os.name == "nt" else 0)


class PushDueTests(GitFixture):
    """Owner decision E: commits are pushed in the background through the push-due marker."""

    def queue(self, repo=None):
        with r.lock(repo or self.one):
            return r.queue_push(repo or self.one)

    def remote_head(self):
        return r.git(self.base, "--git-dir=" + self.remote, "rev-parse", "main")

    def test_push_due_success_clears_the_marker(self):
        self.assertIsNone(self.queue())  # no approved remote: nothing to queue
        self.assertIsNone(r.push_marker(self.one))
        self.online()
        version = self.add(self.one, "alpha", "Synthetic A")
        self.assertEqual(self.queue(), "queued")
        marker = r.push_marker(self.one)
        self.assertEqual((marker["head"], marker["attempts"]), (version, 0))
        self.assertEqual(r.push_due(self.one), {"status": "synchronized", "version": version})
        self.assertIsNone(r.push_marker(self.one))
        self.assertEqual(self.remote_head(), version)
        self.assertEqual(r.push_due(self.one), {"status": "none", "version": version})
        # The CLI action takes no arguments and runs through repository.dispatch.
        self.assertEqual(self.call("sync-due")["status"], "none")
        with self.assertRaisesRegex(ValueError, "no arguments"):
            self.call("sync-due", force=True)

    def test_push_due_offline_keeps_the_marker_and_the_commit(self):
        self.online()
        offline = self.base / "temporarily-unavailable.git"
        os.rename(self.remote, offline)
        version = self.add(self.one, "alpha", "Synthetic A")
        self.queue()
        since = r.push_marker(self.one)["at"]
        result = r.push_due(self.one, now=1000.0)
        self.assertEqual((result["status"], result["code"], result["attempts"], result["next_at"]),
                         ("queued", "offline", 1, 1000.0 + r.PUSH_BACKOFF[0]))
        self.assertEqual(r.head(self.one), version)
        marker = r.push_marker(self.one)
        self.assertEqual((marker["head"], marker["at"], marker["error"], marker["attempts"]),
                         (version, since, "offline", 1))
        self.assertNotIn("failed", json.dumps(marker))  # codes only, never Git text
        self.assertEqual(r.push_due(self.one, now=1001.0)["status"], "waiting")
        self.assertEqual(r.push_due(self.one, now=2000.0)["attempts"], 2)
        # A newer commit keeps the first time it became due and the attempt count.
        later = self.add(self.one, "beta", "Synthetic B")
        self.queue()
        self.assertEqual((r.push_marker(self.one)["head"], r.push_marker(self.one)["at"],
                          r.push_marker(self.one)["attempts"]), (later, since, 2))
        os.rename(offline, self.remote)
        self.assertEqual(r.push_due(self.one, now=10 ** 6)["status"], "synchronized")
        self.assertEqual(self.remote_head(), later)
        self.assertIsNone(r.push_marker(self.one))

    def test_push_due_merge_refusal_is_held_not_retried(self):
        self.online()
        self.connect()
        local = self.add(self.one, "design", "First statement", stable_id="same")
        remote = self.add(self.two, "layout", "Second statement", stable_id="same")
        self.call("sync", self.two, push=True, expected_remote=self.remote)
        self.queue()
        result = r.push_due(self.one, now=1000.0)
        self.assertEqual((result["status"], result["code"], result["next_at"]), ("held", "merge-conflict", None))
        self.assertEqual((r.head(self.one), self.remote_head()), (local, remote))
        with patch.object(r, "_sync", side_effect=AssertionError("held markers are not retried")):
            self.assertEqual(r.push_due(self.one, now=10 ** 9)["status"], "held")
        # Nothing was merged and the working tree is untouched.
        self.assertTrue(r.clean(self.one))

    def test_push_due_without_a_remote_is_local_only(self):
        version = self.add(self.one, "alpha", "Synthetic A")
        r._write_marker(self.one, {"head": version, "at": "2026-12-06T00:00:00Z", "attempts": 0})
        self.assertEqual(r.push_due(self.one), {"status": "local-only", "version": version})
        self.assertIsNone(r.push_marker(self.one))
        self.assertEqual(r.head(self.one), version)

    def test_push_due_cli_write_pushes_after_releasing_the_lock(self):
        self.online()
        item = {"id": "cli-push", "topic": "delivery", "type": "lesson", "scope": "global", "title": "CLI push",
                "body": "Synthetic body.", "why": "fixture", "source_ref": "synthetic", "applies": "fixture",
                "excludes": "", "evidence": "fixture", "background": "a synthetic run", "basis": "observed", "purpose": "test the push"}
        proc = subprocess.run([os.sys.executable, "-B", "-m", "neuron_hands", "--repo", str(self.one), "propose", "--json",
                               json.dumps({"event_id": "cli-push", "entry": item})],
                              cwd=r.PRODUCT, env=ENV, capture_output=True, text=True, encoding="utf-8", timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual((result["status"], result["push"]), ("approved", "synchronized"))
        self.assertEqual(self.remote_head(), r.head(self.one))
        self.assertIsNone(r.push_marker(self.one))
        # Inside Claude Code, sync-due runs too: it only pushes to the approved remote.
        proc = subprocess.run([os.sys.executable, "-B", "-m", "neuron_hands", "--repo", str(self.one), "sync-due"],
                              cwd=r.PRODUCT, env=dict(ENV, CLAUDECODE="1"), capture_output=True, text=True,
                              encoding="utf-8", timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["status"], "none")

    def test_push_due_waits_for_the_lock_and_a_manual_sync_clears_the_marker(self):
        self.online()
        version = self.add(self.one, "alpha", "Synthetic A")
        self.queue()
        with r.lock(self.one):
            self.assertEqual(r.push_due(self.one, wait=0.1), {"status": "busy"})
        self.assertEqual(r.push_marker(self.one)["attempts"], 0)
        self.call("sync", push=True, expected_remote=self.remote)
        self.assertIsNone(r.push_marker(self.one))
        self.assertEqual(self.remote_head(), version)


class ScaffoldTests(unittest.TestCase):
    def test_rules_cover_layout_classification_and_safe_use(self):
        text = scaffold.rules_text()
        self.assertTrue(text.startswith("# RULES\n") and text.endswith("\n"))
        self.assertFalse("\r" in text or pool.INVISIBLE.search(text))
        rows = {line.split("`")[1]: line for line in text.splitlines() if line.startswith("| `")}
        for kind, folder in layout.TYPE_DIRS.items():
            homes = [key for key, line in rows.items() if f"`{kind}`" in line and key.split("/")[0] in layout.MEMORY_DIRS]
            self.assertEqual([key.split("/")[0] for key in homes], [folder], kind)
        scopes = {"engineering": "程式開發、技術架構、除錯、測試、部署", "research": "技術研究、資料蒐集、實驗、可行性分析",
                  "product": "創意發想、需求規劃、產品設計、UI/UX、CSS", "market": "市場調研、競品分析、產業趨勢",
                  "business": "商業模式、商務談判、銷售、報價、成本評估", "management": "專案管理、人員協作、任務分配、決策",
                  "operations": "日常營運、行政作業、流程優化"}
        self.assertEqual(tuple(scopes), layout.START_DOMAINS)
        self.assertEqual({slug: rows[slug] for slug in scopes}, {slug: f"| `{slug}` | {scope} |" for slug, scope in scopes.items()})
        for field in sorted(pool.REQUIRED | pool.OPTIONAL | pool.METHOD) + ["global", "category:<名稱>", "project:<名稱>"]:
            self.assertIn(f"`{field}`", text)
        for phrase in ("以程式檢查為準", "手動修改會在下次產生時被覆蓋", "不需要匯入歷史對話、種子資料",
                       "類型（`type`）", "主領域與關聯領域（`domains`）", "範圍（`scope`）", "只存一份權威內容",
                       "標為 `unclassified`", "保留來源與適用條件", "不擴大範圍或權限", "只能讀取，不得宣稱已更新",
                       "忽略 `status` 不是 `active` 的條目", "不讀 `inbox/` 與 `.git/claudex/`",
                       "先寫成 `inbox/<名稱>.tmp`", "列在 `.gitignore`，永不進 Git"):
            self.assertIn(phrase, text)
        topic, inbox = re.findall(r"^```text\n(.*?)^```\n", text, re.MULTILINE | re.DOTALL)
        stored, = pool.parse_topic(topic)
        self.assertEqual(pool.format_topic([stored]), topic)
        self.assertIn(f"完整範例（`{layout.destination(stored)}`）", text)
        first, line, second, *body = inbox.split("\n")
        self.assertEqual((first, second), ("---", "---"))
        data = json.loads(line)
        self.assertEqual(set(data), {"intent", "entry"})
        candidate = dict(data["entry"], body="\n".join(body).strip())
        self.assertEqual(pool.validate(candidate)["body"], candidate["body"])
        schema.validate_args({"event_id": "ib-" + "0" * 40, "entry": candidate, "intent": data["intent"]},
                             schema.PROPOSE)

    def test_entry_documents_and_ignore_rule(self):
        files = scaffold.files()
        self.assertEqual(set(files), {*layout.ROOT_DOCS, ".gitignore"})
        self.assertEqual((files["CLAUDE.md"], files["AGENTS.md"], files["RULES.md"]),
                         (scaffold.entry_doc_text(), scaffold.entry_doc_text(), scaffold.rules_text()))
        text = scaffold.entry_doc_text()
        self.assertTrue(text.startswith("# ") and text.endswith("\n"))
        self.assertFalse("\r" in text or pool.INVISIBLE.search(text))
        for phrase in ("`RULES.md`", "`MEMORY.md`", "`search`", "`get`", "`propose --file`", "`global`",
                       "忽略 `status` 不是 `active` 的條目", "不讀 `inbox/` 與 `.git/claudex/`",
                       "只能讀取，不得宣稱已更新", "不需要匯入歷史對話或種子資料"):
            self.assertIn(phrase, text)
        self.assertEqual(files[".gitignore"], "inbox/\n")
        for current, expected in (("*.log\n", "*.log\ninbox/\n"), ("*.log", "*.log\ninbox/\n"),
                                  ("/inbox/\r\n", "/inbox/\r\n"), ("dist/\ninbox/\n", "dist/\ninbox/\n")):
            self.assertEqual(scaffold.files(current)[".gitignore"], expected)
