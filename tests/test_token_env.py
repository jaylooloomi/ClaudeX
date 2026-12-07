"""token_env: a pool reads its HTTPS token from a named environment variable at each Git network operation.

Every value here is a synthetic placeholder in a temporary sandbox; no real token or remote is used."""
import json
import os
from pathlib import Path
import subprocess
from subprocess import CompletedProcess
import tempfile
import unittest
from unittest.mock import patch
import uuid

from neuron_hands import repository as r, worker


REMOTE = "https://example.test/owner/pool.git"
FAKE = "fake-token-" + uuid.uuid4().hex  # a synthetic value; it must never leave the Git child's environment
HELPER = "credential.https://example.test.helper=" + r.TOKEN_HELPER


def subcommand(argv):
    """The Git arguments after -C PATH and any further -c NAME=VALUE pairs."""
    rest = argv[argv.index("-C") + 2:]
    while rest[0] == "-c":
        rest = rest[2:]
    return rest


def network(argv):
    """The Git subcommand reaches the remote: fetch, push or ls-remote (not ls-remote --get-url)."""
    rest = subcommand(argv)
    return rest[0] in ("fetch", "push") or (rest[0] == "ls-remote" and "--get-url" not in rest)


class TokenEnvTests(unittest.TestCase):
    def setUp(self):
        self.sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(self.sandbox.cleanup)
        self.base = Path(self.sandbox.name).resolve()
        self.repo = self.base / "pool"
        self.name = "NeuronHandsTestToken" + uuid.uuid4().hex[:8]
        env = patch.dict(os.environ, {self.name: FAKE})
        env.start()
        self.addCleanup(env.stop)
        self.call("init")

    def call(self, action, repo=None, **args):
        return r.dispatch(action, repo or self.repo, {"actor": "owner"}, args)

    def configure(self, **extra):
        preview = self.call("remote-preview", remote=REMOTE, token_env=self.name, **extra)
        return self.call("remote-set", **preview, private_confirmed=True)

    def remote_json(self):
        return (r.private_dir(self.repo) / "remote.json").read_text(encoding="utf-8")

    def assert_no_secret_on_disk(self, root):
        for path in Path(root).rglob("*"):
            if path.is_file():
                self.assertNotIn(FAKE.encode(), path.read_bytes(), path)

    # --- validation -----------------------------------------------------------------------------------------------

    def test_names_are_validated_and_values_never_echoed(self):
        for name in ("GithubSelfToken", "_x", "Z" * 64, "MY_TOKEN_2"):
            self.assertEqual(self.call("remote-preview", remote=REMOTE, token_env=name)["token_env"], name)
        tokens = ["ghp_" + "a1B2" * 9, "github_pat_11ABCDEFG0123456789_abcdefghijklmnopqrstuvwxyz", "gho_abc",
                  "0123456789abcdef" * 3, "aB3dE5gH7jK9mN1pQ3sT5vX7zA9cE1gI"]
        for value in ["", "1abc", "has-dash", "has space", "A" * 65, "名字", *tokens]:
            with self.assertRaisesRegex(ValueError, "NAME of the environment variable") as caught:
                self.call("remote-preview", remote=REMOTE, token_env=value)
            if value:
                self.assertNotIn(value, str(caught.exception))
        for value in (5, ["X"], {"name": "X"}):
            with self.assertRaisesRegex(ValueError, "NAME of the environment variable"):
                self.call("remote-preview", remote=REMOTE, token_env=value)
        for value in ("GIT_TOKEN", "git_password"):
            with self.assertRaisesRegex(ValueError, "cannot start with GIT_"):
                self.call("remote-preview", remote=REMOTE, token_env=value)
        for remote in ("ssh://git@example.test/owner/pool", "git@example.test:owner/pool",
                       str(self.base / "backup.git")):
            with self.assertRaisesRegex(ValueError, "needs an https:// remote"):
                self.call("remote-preview", remote=remote, token_env=self.name)
        with self.assertRaisesRegex(ValueError, "needs an https:// remote"):
            self.call("connect", self.base / "second", remote="git@example.test:owner/pool", branch="main",
                      token_env=self.name, private_confirmed=True)
        self.assertFalse((self.base / "second").exists())
        # A token pasted into the URL is still refused, and the message points at token_env.
        with self.assertRaisesRegex(ValueError, "token_env"):
            self.call("remote-preview", remote="https://x-access-token:secret@example.test/owner/pool.git")

    # --- stored policy, preview and status ------------------------------------------------------------------------

    def test_remote_set_stores_the_name_and_status_shows_whether_it_is_set(self):
        result = self.configure()
        self.assertTrue(result["changed"])
        self.assertEqual((result["token_env"], result["token_env_set"]), (self.name, True))
        self.assertEqual(json.loads(self.remote_json()), {"remote": REMOTE, "branch": "main", "token_env": self.name})
        self.assertNotIn(FAKE, self.remote_json())
        self.assertEqual(self.call("status")["remote"],
                         {"remote": REMOTE, "branch": "main", "token_env": self.name, "token_env_set": True})
        with patch.dict(os.environ, {self.name: ""}):
            self.assertFalse(self.call("status")["remote"]["token_env_set"])
            self.assertFalse(self.call("remote-preview", remote=REMOTE)["token_env_set"])
        # Left out, token_env is kept for the same remote; null clears it; another remote never inherits it.
        self.assertEqual(self.call("remote-preview", remote=REMOTE)["token_env"], self.name)
        self.assertIsNone(self.call("remote-preview", remote="https://other.test/owner/pool.git")["token_env"])
        self.assertFalse(self.configure()["changed"])
        # Keeping a token_env needs it sent back from the preview, so a name changed since then is not saved unseen.
        kept = self.call("remote-preview", remote=REMOTE)
        del kept["token_env"]
        with self.assertRaisesRegex(ValueError, "review the current remote preview"):
            self.call("remote-set", **kept, private_confirmed=True)
        preview = self.call("remote-preview", remote=REMOTE, token_env=None)
        self.assertNotIn("token_env_set", preview)
        cleared = self.call("remote-set", **preview, private_confirmed=True)
        self.assertTrue(cleared["changed"])
        self.assertEqual(json.loads(self.remote_json()), {"remote": REMOTE, "branch": "main"})
        self.assertEqual(self.call("status")["remote"], {"remote": REMOTE, "branch": "main"})

    def test_without_token_env_the_policy_and_git_commands_are_unchanged(self):
        preview = self.call("remote-preview", remote=REMOTE)
        self.assertIsNone(preview["token_env"])
        self.call("remote-set", **preview, private_confirmed=True)
        self.assertEqual(json.loads(self.remote_json()), {"remote": REMOTE, "branch": "main"})
        calls = []
        with patch.object(r.subprocess, "run", side_effect=self.fake_remote(calls)):
            self.call("sync")
        self.assertTrue(any(network(argv) for argv, _ in calls))
        for argv, env in calls:
            self.assertFalse(any(arg.startswith("credential.helper") for arg in argv), argv)
            self.assertNotIn(r.TOKEN_VAR, env)

    # --- Git network operations -----------------------------------------------------------------------------------

    def fake_remote(self, calls, fetch_code=0):
        """Answer the network subcommands as an empty remote that accepts a push; run everything else for real."""
        real, pushed = subprocess.run, []

        def run(argv, **kwargs):
            calls.append((list(argv), dict(kwargs.get("env") or {})))
            if not network(argv):
                return real(argv, **kwargs)
            rest = subcommand(argv)
            out = b""
            if rest[0] == "push":
                pushed.append(r.head(self.repo))
            elif rest[0] == "fetch" and pushed and not fetch_code:
                head_file = Path(argv[argv.index("-C") + 1]) / ".git" / "FETCH_HEAD"
                head_file.write_text(f"{pushed[-1]}\t\tbranch 'main' of {REMOTE}\n", encoding="utf-8")
            elif rest[0] == "ls-remote" and "--heads" in rest and pushed:
                out = f"{pushed[-1]}\trefs/heads/main\n".encode()
            code = fetch_code if rest[0] == "fetch" else 0
            return CompletedProcess(argv, code, out, b"remote said " + FAKE.encode())
        return run

    def test_every_network_operation_gets_the_helper_and_never_the_value(self):
        self.configure()
        calls = []
        with patch.object(r.subprocess, "run", side_effect=self.fake_remote(calls)):
            self.assertEqual(self.call("sync", push=True, expected_remote=REMOTE)["status"], "synchronized")
            r.queue_push(self.repo)
            self.assertEqual(r.push_due(self.repo)["status"], "synchronized")
            self.assertEqual(self.call("health", remote=True)["remote_check"], "matching commit")
        kinds = set()
        for argv, env in calls:
            self.assertFalse(any(FAKE in arg for arg in argv), argv)
            if network(argv):
                rest = subcommand(argv)
                kinds.add(rest[0] + (" --refs" if "--refs" in rest else ""))
                # The reset comes first, then the one helper; both precede the subcommand.
                at = argv.index("credential.helper=")
                self.assertEqual(argv[at - 1:at + 3], ["-c", "credential.helper=", "-c", HELPER])
                self.assertEqual((env[r.TOKEN_VAR], env[r.TOKEN_HOST]), (FAKE, "example.test"))
            else:
                self.assertNotIn(HELPER, argv)
                self.assertNotIn(r.TOKEN_VAR, env)
        self.assertEqual(kinds, {"ls-remote", "ls-remote --refs", "push", "fetch"})
        self.assert_no_secret_on_disk(self.repo)

    def test_connect_passes_the_helper_to_the_fetch_and_keeps_errors_free_of_the_value(self):
        calls, target = [], self.base / "second"
        with patch.object(r.subprocess, "run", side_effect=self.fake_remote(calls, fetch_code=128)):
            with self.assertRaises(ValueError) as caught:
                self.call("connect", target, remote=REMOTE, branch="main", token_env=self.name, private_confirmed=True)
        self.assertNotIn(FAKE, str(caught.exception))
        fetches = [(argv, env) for argv, env in calls if network(argv)]
        self.assertEqual(len(fetches), 1)
        self.assertIn(HELPER, fetches[0][0])
        self.assertEqual(fetches[0][1][r.TOKEN_VAR], FAKE)
        self.assertFalse(target.exists())
        self.assertEqual([p.name for p in self.base.iterdir()], ["pool"])

    def test_a_missing_or_empty_variable_fails_fast_and_names_it(self):
        self.configure()
        for value in (None, ""):
            env = {k: v for k, v in os.environ.items() if k.upper() != self.name.upper()}
            if value is not None:
                env[self.name] = value
            with patch.dict(os.environ, env, clear=True), patch.object(r.subprocess, "run", wraps=subprocess.run) as run:
                with self.assertRaisesRegex(ValueError, f"環境變數 {self.name} 未設定或是空的.*{self.name} is not set"):
                    self.call("sync")
                self.assertFalse(any(network(c.args[0]) for c in run.call_args_list))
                target = self.base / "second"
                with self.assertRaisesRegex(ValueError, f"環境變數 {self.name}"):
                    self.call("connect", target, remote=REMOTE, branch="main", token_env=self.name,
                              private_confirmed=True)
                self.assertFalse(target.exists())
                # The background push keeps the marker and reports a text-free code, as for being offline.
                r.queue_push(self.repo)
                result = r.push_due(self.repo, now=1000.0, force=True)
                self.assertEqual((result["status"], result["code"]), ("queued", "token-env"))
                self.assertEqual(r.push_marker(self.repo)["error"], "token-env")
        with patch.dict(os.environ, {self.name: "two\nlines"}):
            with self.assertRaisesRegex(ValueError, "control character") as caught:
                self.call("sync")
            self.assertNotIn("two", str(caught.exception))

    def test_the_helper_answers_git_credential_fill_from_the_variable(self):
        # The same helper text Git runs for a real HTTPS remote, through Git's own sh (Git for Windows too).
        ask = b"protocol=https\nhost=example.test\npath=owner/pool.git\n\n"
        # A stored helper and username for the host are overridden, not consulted.
        r.git(self.repo, "config", "credential.https://example.test.helper", "!echo password=WRONG #")
        fill = lambda data, **kw: r._run(self.repo, "credential", "fill", input_bytes=data, token_env=self.name,
                                         token_url=REMOTE, **kw).stdout.decode()
        answer = fill(ask)
        self.assertIn("username=x-access-token", answer.splitlines())
        self.assertIn("password=" + FAKE, answer.splitlines())
        self.assertNotIn("WRONG", answer)
        odd = "tok'en\"$HOME`x` \\n%s"
        with patch.dict(os.environ, {self.name: odd}):
            answer = fill(ask)
        self.assertIn("password=" + odd, answer.splitlines())
        # Another host (a redirect target), plain http (a proxy asking for its own login) or another port gets no
        # password: Git finds no helper for them, and the helper itself checks protocol and host.
        others = (b"protocol=https\nhost=evil.example.net\n\n", b"protocol=http\nhost=example.test\n\n",
                  b"protocol=http\nhost=proxy.corp\nusername=bob\n\n", b"protocol=https\nhost=example.test:8443\n\n")
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update({r.TOKEN_VAR: FAKE, r.TOKEN_HOST: "example.test", "GIT_TERMINAL_PROMPT": "0"})
        direct = lambda data: subprocess.run(
            ["git", "-c", "credential.helper=", "-c", "credential.helper=" + r.TOKEN_HELPER, "-C", str(self.repo),
             "credential", "fill"], input=data, capture_output=True, cwd=self.repo, env=env)
        self.assertIn(b"password=" + FAKE.encode(), direct(ask).stdout)  # the unscoped helper answers its own host
        for other in others:
            out = r._run(self.repo, "credential", "fill", input_bytes=other, token_env=self.name, token_url=REMOTE,
                         check=False)
            self.assertNotIn(FAKE.encode(), out.stdout + out.stderr)
            # The helper alone, even where Git would ask it, also refuses.
            proc = direct(other)
            self.assertNotIn(FAKE.encode(), proc.stdout + proc.stderr)
        # store and erase do nothing: the helper never writes the token anywhere.
        r._run(self.repo, "credential", "approve", input_bytes=ask[:-1] + b"username=x\npassword=" + FAKE.encode()
               + b"\n\n", token_env=self.name, token_url=REMOTE)
        r._run(self.repo, "credential", "reject", input_bytes=ask, token_env=self.name, token_url=REMOTE)
        r.git(self.repo, "config", "--unset", "credential.https://example.test.helper")
        self.assert_no_secret_on_disk(self.repo)
        # Without token_env the helper is not configured at all.
        helpers = r._run(self.repo, "config", "--get-all", "credential.helper", check=False).stdout.decode()
        self.assertNotIn("NEURON_HANDS_REMOTE_TOKEN", helpers)

    # --- background push processes ------------------------------------------------------------------------------

    def test_background_push_processes_get_the_variable_and_the_distiller_does_not(self):
        self.configure()
        other = "NeuronHandsUnrelatedSecret" + uuid.uuid4().hex[:8]
        hooks = self.base / "hooks.json"
        hooks.write_text(json.dumps({"repo": str(self.repo), "state": str(self.base / "state")}), encoding="utf-8")
        started = []
        with patch.dict(os.environ, {other: "unrelated"}),                 patch.object(worker.subprocess, "Popen", side_effect=lambda argv, **kw: started.append((argv, kw))):
            self.assertTrue(worker.spawn_push(self.repo))
            self.assertTrue(worker.spawn(hooks))
            base = worker.environment()
        self.assertEqual([argv[-1] for argv, _ in started], ["sync-due", str(hooks)])
        for _, kw in started:
            upper = {k.upper(): v for k, v in kw["env"].items()}
            self.assertEqual(upper[self.name.upper()], FAKE)
            self.assertNotIn(other.upper(), upper)
        # The worker hands the distiller environment() without extra: the token never reaches `claude -p`.
        self.assertNotIn(self.name.upper(), {k.upper() for k in base})
        from neuron_hands import distill
        config = {"config_dir": str(self.base / "distiller"), "tmp": str(self.base / "tmp")}
        self.assertNotIn(self.name.upper(), {k.upper() for k in distill.environment(base, config, "r" * 32)})
        # Names match case-insensitively; a pool without token_env, or with a damaged policy, adds nothing.
        self.assertEqual(worker.environment({self.name.upper(): "v"}, extra=(self.name,))[self.name], "v")
        self.assertEqual(worker.token_names(self.base), ())
        (r.private_dir(self.repo) / "remote.json").write_text("{", encoding="utf-8")
        self.assertEqual(worker.token_names(self.repo), ())

    def test_the_sync_due_child_reads_the_variable_it_was_given(self):
        self.configure()
        r.queue_push(self.repo)
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        for extra, code in (((), "token-env"), (worker.token_names(self.repo), None)):
            child = {**worker.environment(env, extra=extra), "PYTHONPATH": str(r.PRODUCT)}
            subprocess.run([os.sys.executable, "-B", "-m", "neuron_hands", "--repo", str(self.repo), "sync-due"],
                           cwd=r.PRODUCT, env=child, capture_output=True, timeout=120)
            marker = r.push_marker(self.repo)
            if code:
                self.assertEqual(marker["error"], code)
                (r.private_dir(self.repo) / r.PUSH_DUE).write_text(json.dumps({**marker, "next_at": 0}),
                                                                    encoding="utf-8")
            else:
                # example.test is unreachable, but the variable was found: the failure is no longer token-env.
                self.assertNotEqual((marker or {}).get("error"), "token-env")
        self.assert_no_secret_on_disk(self.repo)

    def test_cli_status_and_help(self):
        self.configure()
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
        proc = subprocess.run([os.sys.executable, "-B", "-m", "neuron_hands", "--repo", str(self.repo), "status"],
                              cwd=r.PRODUCT, env=env, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["remote"]["token_env_set"], True)
        self.assertNotIn(FAKE, proc.stdout + proc.stderr)
        for action in ("connect", "remote-preview", "remote-set"):
            proc = subprocess.run([os.sys.executable, "-B", "-m", "neuron_hands", action, "--help"],
                                  cwd=r.PRODUCT, env=env, capture_output=True, text=True)
            self.assertIn("token_env", proc.stdout)


if __name__ == "__main__":
    unittest.main()
