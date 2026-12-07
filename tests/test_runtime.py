"""Runtime snapshots, venv and neuron_hands.pth built from synthetic checkouts in temporary folders only."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from neuron_hands import repository, runtime
from neuron_hands.session import within


ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
PACKAGE = {"neuron_hands/__init__.py": '"""Synthetic Agents Neuron Hands product."""\n__version__ = "0-synthetic"\n',
           "neuron_hands/notes.txt": "first line\nsecond line\n", "README.md": "# Synthetic product\n"}


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="neuron-hands-runtime-")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        # Default locations must land in this temporary folder, never in the owner's profile or %LOCALAPPDATA%.
        patcher = mock.patch.dict(os.environ, {"LOCALAPPDATA": str(self.base / "localappdata"),
                                               "NEURON_HANDS_HOME": str(self.base / "neuron-hands-home")})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.checkout = self.base / "checkout"
        self.root = self.base / "state" / "neuron_hands"
        self.checkout.mkdir()
        repository.git(self.checkout, "init", "-q", "-b", "main")
        repository.git(self.checkout, "config", "core.autocrlf", "true")
        self.first = self.commit(PACKAGE, "First synthetic product")

    def commit(self, files, message):
        for name, text in files.items():
            path = self.checkout / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))
        repository.git(self.checkout, "add", "--all")
        repository.git(self.checkout, "commit", "-qm", message)
        return repository.head(self.checkout)

    def raw_commit(self, entries):
        """Commit {path: (mode, bytes)} with plumbing, bypassing what a checkout would refuse."""
        def tree(items):
            lines = []
            for name in sorted({path.split("/", 1)[0] for path in items}):
                inner = {path.split("/", 1)[1]: value for path, value in items.items() if path.startswith(name + "/")}
                if inner:
                    lines.append(f"040000 tree {tree(inner)}\t{name}")
                else:
                    blob = repository.git(self.checkout, "hash-object", "-w", "--stdin", input_bytes=items[name][1])
                    lines.append(f"{items[name][0]} blob {blob}\t{name}")
            return repository.git(self.checkout, "mktree", input_bytes=("\n".join(lines) + "\n").encode())
        return repository.git(self.checkout, "commit-tree", tree(entries), "-m", "Synthetic raw tree")

    def args(self, commit, **extra):
        return {"commit": commit, "checkout": str(self.checkout), "root": str(self.root), **extra}

    def install(self, commit):
        plan = runtime.runtime_plan(self.args(commit))
        return runtime.runtime_apply(self.args(commit, plan_id=plan["plan_id"]))

    def statuses(self, plan):
        return [item["status"] for item in plan["items"]]

    def receipt(self):
        return json.loads((self.root / "runtime" / runtime.RECEIPT).read_text(encoding="utf-8"))

    def test_plan_lists_ready_items_without_writing(self):
        plan = runtime.runtime_plan(self.args(self.first))
        self.assertTrue(plan["ok"])
        self.assertEqual([item["id"] for item in plan["items"]], ["product", "runtime", "pth"])
        self.assertEqual(self.statuses(plan), ["ready", "ready", "ready"])
        self.assertEqual(plan["tree"], repository.git(self.checkout, "rev-parse", self.first + "^{tree}"))
        self.assertEqual(Path(plan["items"][0]["destination"]), self.root / "product" / self.first)
        self.assertEqual(plan, runtime.runtime_plan(self.args(self.first)))
        self.assertFalse(self.root.parent.exists())
        default = runtime.runtime_plan({"commit": self.first, "checkout": str(self.checkout)})
        self.assertTrue(within(default["items"][0]["destination"], self.base / "neuron-hands-home"))
        self.assertNotIn("warnings", default)

    def test_apply_installs_a_verified_snapshot_and_an_isolated_runtime(self):
        result = self.install(self.first)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["installed"], ["product", "runtime", "pth"])
        product = self.root / "product" / self.first
        # The checkout converts line endings (core.autocrlf=true); the snapshot keeps the committed bytes.
        self.assertEqual((product / "neuron_hands" / "notes.txt").read_bytes(), b"first line\nsecond line\n")
        origin = json.loads((product / "neuron_hands" / runtime.ORIGIN).read_text(encoding="utf-8"))
        self.assertEqual(origin, {"checkout": str(self.checkout), "commit": self.first})
        pth = Path(result["items"][2]["destination"])
        self.assertEqual(pth.read_text(encoding="utf-8"), str(product) + "\n")
        self.assertTrue(within(result["module"], product))
        receipt = self.receipt()
        self.assertEqual({k: receipt[k] for k in ("commit", "tree", "product", "python")},
                         {"commit": self.first, "tree": result["tree"], "product": str(product),
                          "python": result["interpreter"]})
        self.assertEqual(receipt["pth"], hashlib.sha256(pth.read_bytes()).hexdigest())
        listing = repository.git(self.checkout, "ls-tree", "-r", "--format=%(objectname) %(path)", self.first)
        blobs = {path: oid for oid, path in (line.split(" ", 1) for line in listing.splitlines())}
        self.assertEqual(set(receipt["files"]), set(blobs))
        for path, oid in blobs.items():
            data = (product / path).read_bytes()
            self.assertEqual(hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest(), oid)
            self.assertEqual(receipt["files"][path], hashlib.sha256(data).hexdigest())
        # A neuron_hands package in the host's working folder cannot replace the snapshot.
        decoy = self.base / "host-project"
        (decoy / "neuron_hands").mkdir(parents=True)
        (decoy / "neuron_hands" / "__init__.py").write_text("raise SystemExit('decoy')\n", encoding="utf-8")
        run = subprocess.run([result["interpreter"], "-I", "-c", "import neuron_hands; print(neuron_hands.__file__)"],
                             cwd=decoy, env=ENV, capture_output=True, text=True, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(Path(run.stdout.strip()), product / "neuron_hands" / "__init__.py")
        # Rerunning reports satisfied and rewrites nothing; Python's own __pycache__ is not a local change.
        before = (self.root / "runtime" / runtime.RECEIPT).read_bytes()
        again = runtime.runtime_plan(self.args(self.first))
        self.assertEqual(self.statuses(again), ["satisfied"] * 3)
        rerun = runtime.runtime_apply(self.args(self.first, plan_id=again["plan_id"]))
        self.assertEqual((rerun["ok"], rerun["installed"]), (True, []))
        self.assertEqual((self.root / "runtime" / runtime.RECEIPT).read_bytes(), before)

    def test_apply_needs_a_fresh_plan_the_lock_and_no_local_changes(self):
        plan = runtime.runtime_plan(self.args(self.first))
        folder = self.root / "runtime"
        folder.mkdir(parents=True)
        (folder / "owner-notes.txt").write_text("kept", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "fresh plan"):
            runtime.runtime_apply(self.args(self.first, plan_id=plan["plan_id"]))
        blocked = runtime.runtime_plan(self.args(self.first))
        self.assertEqual((blocked["ok"], self.statuses(blocked)), (False, ["ready", "local-changes", "ready"]))
        result = runtime.runtime_apply(self.args(self.first, plan_id=blocked["plan_id"]))
        self.assertEqual((result["ok"], result.get("installed")), (False, None))
        self.assertFalse((self.root / "product" / self.first).exists())
        self.assertEqual([p.name for p in folder.iterdir()], ["owner-notes.txt"])
        (folder / "owner-notes.txt").unlink()
        with open(self.root / "product" / ".lock", "a+b") as held:
            repository._try_lock(held)
            with self.assertRaisesRegex(ValueError, "another runtime change"):
                self.install(self.first)
        self.assertTrue(self.install(self.first)["ok"])

    def test_changed_snapshot_or_pth_is_reported_and_kept(self):
        installed = self.install(self.first)
        product = self.root / "product" / self.first
        pth = Path(installed["items"][2]["destination"])
        for change in ((product / "README.md").write_bytes, (product / "extra.py").write_bytes,
                       (product / "neuron_hands" / runtime.ORIGIN).write_bytes):
            original = {p: p.read_bytes() for p in product.rglob("*") if p.is_file()}
            change(b"edited\n")
            plan = runtime.runtime_plan(self.args(self.first))
            self.assertEqual(self.statuses(plan), ["local-changes", "satisfied", "satisfied"])
            self.assertFalse(runtime.runtime_apply(self.args(self.first, plan_id=plan["plan_id"]))["ok"])
            for path in {p for p in product.rglob("*") if p.is_file()} - set(original):
                path.unlink()
            for path, data in original.items():
                path.write_bytes(data)
        pth.write_text("C:\\elsewhere\n", encoding="utf-8")
        plan = runtime.runtime_plan(self.args(self.first))
        self.assertEqual(self.statuses(plan), ["satisfied", "satisfied", "local-changes"])
        self.assertFalse(runtime.runtime_apply(self.args(self.first, plan_id=plan["plan_id"]))["ok"])
        self.assertEqual(pth.read_text(encoding="utf-8"), "C:\\elsewhere\n")

    def test_upgrade_switches_snapshots_and_a_failed_probe_rolls_back(self):
        installed = self.install(self.first)
        pth = Path(installed["items"][2]["destination"])
        second = self.commit({"neuron_hands/__init__.py": '"""Synthetic Agents Neuron Hands, second release."""\n'}, "Second release")
        plan = runtime.runtime_plan(self.args(second))
        self.assertEqual(self.statuses(plan), ["ready", "satisfied", "upgrade"])
        result = runtime.runtime_apply(self.args(second, plan_id=plan["plan_id"]))
        self.assertEqual((result["ok"], result["installed"]), (True, ["product", "pth"]))
        self.assertTrue(within(result["module"], self.root / "product" / second))
        self.assertTrue((self.root / "product" / self.first / "neuron_hands" / "__init__.py").is_file())
        self.assertEqual(self.receipt()["commit"], second)
        kept = (pth.read_bytes(), (self.root / "runtime" / runtime.RECEIPT).read_bytes())
        broken = self.commit({"neuron_hands/__init__.py": "raise ImportError('synthetic broken release')\n"}, "Broken")
        plan = runtime.runtime_plan(self.args(broken))
        result = runtime.runtime_apply(self.args(broken, plan_id=plan["plan_id"]))
        self.assertFalse(result["ok"])
        self.assertEqual((result["items"][0]["status"], result["items"][2]["status"]), ("installed", "failed"))
        self.assertIn("cannot import", result["items"][2]["reason"])
        self.assertEqual((pth.read_bytes(), (self.root / "runtime" / runtime.RECEIPT).read_bytes()), kept)
        self.assertEqual(self.statuses(runtime.runtime_plan(self.args(broken))), ["satisfied", "satisfied", "upgrade"])

    def test_archive_that_differs_from_the_tree_is_refused(self):
        commits = [self.commit({".gitattributes": "neuron_hands/notes.txt export-subst\n",
                                "neuron_hands/notes.txt": "at $Format:%H$\n"}, "Synthetic export-subst rule"),
                   self.commit({".gitattributes": "README.md export-ignore\n"}, "Synthetic export-ignore rule")]
        if os.name == "nt":  # Two names that differ only in case land on one NTFS file.
            commits.append(self.raw_commit({"neuron_hands/__init__.py": ("100644", b""),
                                            "neuron_hands/Notes.txt": ("100644", b"upper\n"),
                                            "neuron_hands/notes.txt": ("100644", b"lower\n")}))
        for commit in commits:
            plan = runtime.runtime_plan(self.args(commit))
            self.assertTrue(plan["ok"])
            result = runtime.runtime_apply(self.args(commit, plan_id=plan["plan_id"]))
            self.assertEqual((result["ok"], result["items"][0]["status"]), (False, "failed"))
            self.assertIn("ls-tree", result["items"][0]["reason"])
            self.assertEqual([p.name for p in (self.root / "product").iterdir()], [".lock"])
            self.assertFalse((self.root / "runtime").exists())

    def test_plan_refuses_unreviewable_commits_and_shared_folders(self):
        other = self.base / "other-git"
        other.mkdir()
        repository.git(other, "init", "-q")
        package = {"neuron_hands/__init__.py": ("100644", b"")}
        tree = repository.git(self.checkout, "rev-parse", self.first + "^{tree}")
        cases = [
            (self.args(self.first[:12]), "full reviewed commit"),
            (self.args(tree), "identify a commit"),
            (self.args(self.raw_commit({"README.md": ("100644", b"no package\n")})), "neuron_hands package"),
            (self.args(self.raw_commit({**package, "neuron_hands/_origin.json": ("100644", b"{}")})), "neuron_hands package"),
            (self.args(self.raw_commit({**package, "link": ("120000", b"neuron_hands")})), "regular files"),
            (self.args(self.raw_commit({**package, "neuron_hands/aux.txt": ("100644", b"")})), "Windows"),
            (self.args(self.raw_commit({**package, "neuron_hands/a:b": ("100644", b"")})), "Windows"),
            (self.args(self.first, root=str(self.checkout / "state")), "apart"),
            (self.args(self.first, root=str(self.base)), "apart"),
            (self.args(self.first, root=str(other / "state")), "outside Git"),
            (self.args(self.first, root="state"), "absolute"),
            (self.args(self.first, checkout=str(self.checkout / "neuron_hands")), "top folder"),
        ]
        for args, message in cases:
            with self.assertRaisesRegex(ValueError, message, msg=args):
                runtime.runtime_plan(args)
        with self.assertRaisesRegex(ValueError, "apart"):
            runtime.runtime_plan(self.args(self.first), repo=self.root.parent)
        self.assertFalse(self.root.parent.exists())

    def test_product_roots_add_the_origin_checkout_inside_a_snapshot(self):
        self.install(self.first)
        product = self.root / "product" / self.first
        self.assertEqual(runtime.product_roots(self.checkout), [self.checkout])
        self.assertEqual(runtime.product_roots(product), [product, self.checkout])
        self.assertEqual(runtime.product_roots(), [repository.PRODUCT])
        origin = product / "neuron_hands" / runtime.ORIGIN
        for text in ("{", "[]", json.dumps({"checkout": "relative", "commit": self.first}),
                     json.dumps({"checkout": str(self.checkout), "commit": "0" * 40})):
            origin.write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "product origin", msg=text):
                runtime.product_roots(product)

    @unittest.skipUnless((repository.PRODUCT / ".git").exists(), "needs the Agents Neuron Hands Git checkout")
    def test_this_checkout_installs_and_runs_from_its_snapshot(self):
        head = repository.head(repository.PRODUCT)
        args = {"commit": head, "root": str(self.root)}
        result = runtime.runtime_apply(dict(args, plan_id=runtime.runtime_plan(args)["plan_id"]))
        self.assertTrue(result["ok"], result)
        product = self.root / "product" / head
        self.assertEqual(Path(result["module"]), product / "neuron_hands" / "__init__.py")
        self.assertEqual(runtime.product_roots(product), [product, repository.PRODUCT])
        run = subprocess.run([result["interpreter"], "-I", "-m", "neuron_hands", "--version"], cwd=self.root, env=ENV,
                             capture_output=True, text=True, timeout=60)
        self.assertEqual((run.returncode, run.stdout.split()[:1]), (0, ["neuron-hands"]), run.stderr)

    def test_runtime_root_stays_apart_from_the_origin_checkout(self):
        # Running from a snapshot, the checkout recorded in _origin.json is product too.
        origin = self.base / "area" / "origin-checkout"
        origin.mkdir(parents=True)
        with mock.patch.object(runtime, "product_roots", return_value=[repository.PRODUCT, origin]):
            for root in (origin / "state", origin.parent):
                with self.assertRaisesRegex(ValueError, "apart", msg=root):
                    runtime.runtime_plan(self.args(self.first, root=str(root)))
            self.assertTrue(runtime.runtime_plan(self.args(self.first))["ok"])

    def test_root_conflict_names_the_place_without_a_path(self):
        # FU-65: the refusal says which place the root collides with and how, never echoing either path.
        memory = self.base / "memory"
        for root, repo, expected in ((self.checkout / "state", None, "the root is inside the checkout"),
                                     (self.base, None, "the root contains the checkout"),
                                     (memory / "state", memory, "the root is inside the memory repository"),
                                     (self.base / "area", self.base / "area" / "memory",
                                      "the root contains the memory repository")):
            with self.assertRaises(ValueError, msg=root) as raised:
                runtime.runtime_plan(self.args(self.first, root=str(root)), repo=repo)
            message = str(raised.exception)
            self.assertIn("apart", message)
            self.assertIn(expected, message)
            self.assertNotIn(str(self.base), message)
            self.assertNotIn(self.base.name, message)

    def test_dispatch_serves_the_owner_cli_actions(self):
        owner = {"actor": "owner", "channel": "owner-cli", "scopes": ["global"], "read_only": False, "revisions": {}}
        memory = self.base / "memory"
        plan = runtime.dispatch("runtime-plan", memory, owner, self.args(self.first))
        self.assertTrue(runtime.dispatch("runtime-apply", memory, owner, self.args(self.first, plan_id=plan["plan_id"]))["ok"])
        with self.assertRaisesRegex(ValueError, "owner"):
            runtime.dispatch("runtime-plan", memory, dict(owner, actor="host"), self.args(self.first))
        with self.assertRaisesRegex(ValueError, "unknown runtime action"):
            runtime.dispatch("runtime-remove", memory, owner, self.args(self.first))
        with self.assertRaisesRegex(ValueError, "apart"):
            runtime.dispatch("runtime-plan", self.root.parent, owner, self.args(self.first))

    def test_default_root_is_neuron_hands_home_then_the_profile_folder(self):
        # NEURON_HANDS_HOME wins on every OS. Windows otherwise takes %USERPROFILE%/.neuron-hands, never %LOCALAPPDATA%,
        # which MSIX apps such as Claude Desktop redirect for the processes they start.
        local = {"LOCALAPPDATA": "C:\\Users\\Synthetic\\AppData\\Local", "XDG_STATE_HOME": str(self.base / "xdg")}
        self.assertEqual(runtime.default_root(dict(local, NEURON_HANDS_HOME=str(self.base / "home"))), self.base / "home")
        with self.assertRaisesRegex(ValueError, "NEURON_HANDS_HOME"):
            runtime.default_root({"NEURON_HANDS_HOME": "relative"})
        if os.name == "nt":
            self.assertEqual(runtime.default_root(dict(local, USERPROFILE="C:\\Users\\Synthetic")),
                             Path("C:/Users/Synthetic/.neuron-hands"))
            with self.assertRaisesRegex(ValueError, "USERPROFILE"):
                runtime.default_root({"USERPROFILE": "relative"})
        else:
            self.assertEqual(runtime.default_root(local), self.base / "xdg" / "neuron-hands")

    def test_plan_refuses_msix_package_folders_and_warns_under_localappdata(self):
        local = self.base / "localappdata"
        packaged = local / "Packages" / "Claude_pzs8sxrjxfjjc" / "LocalCache" / "Local" / "neuron_hands"
        for action in (runtime.runtime_plan, runtime.runtime_apply):
            with self.assertRaisesRegex(ValueError, "Packages"):
                action(self.args(self.first, root=str(packaged), plan_id="0" * 64))
        plan = runtime.runtime_plan(self.args(self.first, root=str(local / "neuron_hands")))
        if os.name == "nt":
            self.assertEqual(len(plan["warnings"]), 1)
            self.assertIn("may be virtualized for MSIX apps such as Claude Desktop", plan["warnings"][0])
        else:
            self.assertNotIn("warnings", plan)
        self.assertNotIn("warnings", runtime.runtime_plan(self.args(self.first)))
        self.assertFalse(local.exists())

if __name__ == "__main__":
    unittest.main()
