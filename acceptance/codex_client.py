"""Exercise an installed Codex client with synthetic data and no model turn."""
import argparse
from collections import deque
import json
import os
from pathlib import Path
from queue import Empty, Queue
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]


def cli(repo, action, args):
    cmd = [sys.executable, "-B", "-m", "claudex", "--repo", str(repo), action, "--file", "-"]
    result = subprocess.run(cmd, input=json.dumps(args), capture_output=True,
                            text=True, encoding="utf-8", cwd=ROOT, timeout=30)
    if result.returncode:
        raise RuntimeError(f"{action}: {result.stderr} {result.stdout}")
    return json.loads(result.stdout)


class Client:
    def __init__(self, folder, binary):
        env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "TEMP", "TMP") if k in os.environ}
        env.update(CODEX_HOME=str(folder), HOME=str(folder), USERPROFILE=str(folder),
                   TMPDIR=str(folder), XDG_RUNTIME_DIR=str(folder), PYTHONPATH=str(ROOT), NO_COLOR="1", OTEL_SDK_DISABLED="true")
        # The fixture makes no model calls. Refuse outbound requests from optional startup services.
        offline = "http://127.0.0.1:1"
        env.update(HTTP_PROXY=offline, HTTPS_PROXY=offline, ALL_PROXY=offline, NO_PROXY="")
        self.process = subprocess.Popen([binary, "app-server", "--listen", "stdio://"],
                                        cwd=folder, env=env, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        text=True, encoding="utf-8", bufsize=1)
        self.messages = Queue()
        self.errors = deque(maxlen=20)
        self.stderr_reader = Thread(target=self.consume_errors, daemon=True)
        self.stderr_reader.start()
        Thread(target=self.consume, daemon=True).start()
        self.counter = 0

    def consume(self):
        try:
            for line in self.process.stdout:
                self.messages.put(json.loads(line))
        except (ValueError, OSError) as error:
            self.messages.put(error)
        finally:
            self.messages.put(None)

    def consume_errors(self):
        try:
            for line in self.process.stderr:
                self.errors.append(line.rstrip())
        except (ValueError, OSError) as error:
            self.errors.append(f"could not read app-server stderr: {error}")

    def send(self, msg):
        self.process.stdin.write(json.dumps(msg) + "\n")
        self.process.stdin.flush()

    def call(self, method, params):
        self.counter += 1
        self.send({"id": self.counter, "method": method, "params": params})
        deadline = monotonic() + 35
        while monotonic() < deadline:
            try:
                msg = self.messages.get(timeout=max(0, deadline-monotonic()))
            except Empty:
                break
            if msg is None:
                self.stderr_reader.join(timeout=0.5)
                detail = "\n".join(self.errors.copy())
                raise RuntimeError(f"Codex app-server closed during {method}\n{detail}")
            if isinstance(msg, Exception):
                raise RuntimeError(f"invalid app-server stdout during {method}") from msg
            if msg.get("id") == self.counter and "method" not in msg:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg["result"]
        raise TimeoutError(f"{method}\n" + "\n".join(self.errors.copy()))

    def close(self):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            self.process.wait(timeout=10)


def fixture_config(python, repo, cwd, *, installed=False, read_only=False):
    # The isolated profile contains no account. No turn/start or network model is requested.
    args = ["-B", "-m", "claudex", "--repo", str(repo)]
    if installed:
        args.insert(0, "-I")
    if read_only:
        args.append("--read-only")
    args.append("mcp")
    return ('model_provider = "claudex_acceptance"\ncheck_for_update_on_startup = false\n'
            '[analytics]\nenabled = false\n'
            '[features]\nplugins = false\nremote_plugin = false\nplugin_sharing = false\n'
            '[model_providers.claudex_acceptance]\nname = "ClaudeX acceptance"\n'
            'base_url = "http://127.0.0.1:1/v1"\nsupports_websockets = false\n'
            '[mcp_servers.claudex]\n'
            f'command = {json.dumps(str(python))}\nargs = {json.dumps(args)}\n'
            f'cwd = {json.dumps(str(cwd))}\n')


def run(binary=None):
    binary = binary or shutil.which("codex")
    if not binary:
        raise SystemExit("Codex CLI unavailable; add it to PATH or pass its absolute path with --codex")
    if not Path(binary).is_absolute() or not Path(binary).is_file():
        raise SystemExit("select an existing Codex executable by absolute path")
    with TemporaryDirectory(prefix="claudex-codex-") as directory:
        folder = Path(directory)
        repo = folder / "memory"
        profile = folder / "client"
        profile.mkdir(mode=0o700)
        cli(repo, "init", {})
        proposal = json.loads((ROOT / "examples/delivery.json").read_text(encoding="utf-8"))
        cli(repo, "propose", proposal)
        event = {"event_id": proposal["event_id"]}
        sha = cli(repo, "approve", {**event, "digest": cli(repo, "preview", event)["digest"]})["version"]
        config = fixture_config(sys.executable, repo, ROOT)
        config += '[mcp_servers.claudex.env]\n' + f'PYTHONPATH = {json.dumps(str(ROOT))}\n'
        (profile / "config.toml").write_text(config, encoding="utf-8")
        client = Client(profile, binary)
        try:
            init = client.call("initialize", {"clientInfo":{"name":"claudex-acceptance","version":"1"},
                                               "capabilities":{"experimentalApi":True}})
            client.send({"method":"initialized"})
            inventory = client.call("mcpServerStatus/list", {"serverName":"claudex"})
            listed = {s["name"]:sorted(s["tools"]) for s in inventory["data"]}
            print(json.dumps({"native_client":init.get("userAgent"),"discovered":listed}), flush=True)
            def start_thread():
                thread = client.call("thread/start", {"cwd": str(profile), "ephemeral": True,
                                                       "sandbox": "read-only", "approvalPolicy": "never"})
                return thread["thread"]["id"]

            tid = start_thread()
            inventory = client.call("mcpServerStatus/list", {"threadId":tid, "serverName":"claudex"})
            tools = next(s["tools"] for s in inventory["data"] if s["name"] == "claudex")
            assert set(tools) == {"get", "search", "propose"}, list(tools)

            def invoke(thread_id, name, args):
                res = client.call("mcpServer/tool/call", {"threadId": thread_id, "server": "claudex",
                                                          "tool": name, "arguments": args})
                assert not res.get("isError"), res
                return json.loads(res["content"][0]["text"])["data"]

            entry_id = proposal["entry"]["id"]
            original_body = proposal["entry"]["body"]
            found = invoke(tid, "search", {"query": "delivery"})
            assert found["version"] == sha
            assert [row["id"] for row in found["results"]] == [entry_id]
            proposal["entry"]["body"] += " Confirm that the file is nonempty."
            proposal["event_id"] = "delivery-correction"
            pending = invoke(tid, "propose", proposal)
            assert pending["status"] == "pending"
            before_approval = invoke(tid, "get", {"id": entry_id})
            assert before_approval["version"] == sha and before_approval["entry"]["body"] == original_body
            event = {"event_id":proposal["event_id"]}
            version = cli(repo,"approve",{**event,"digest":cli(repo,"preview",event)["digest"]})["version"]
            assert version != sha
            newest = invoke(tid, "get", {"id": entry_id})
            assert newest["version"] == version and newest["entry"]["body"] == proposal["entry"]["body"]
            next_thread = start_thread()
            assert next_thread != tid
            reopened = invoke(next_thread, "get", {"id": entry_id})
            assert reopened["version"] == version
            for key in ("id", "scope", "source_ref", "body"):
                assert reopened["entry"][key] == proposal["entry"][key]
            deliverable = folder / "test-output.txt"
            deliverable.write_text("synthetic content\n", encoding="utf-8", newline="\n")
            assert deliverable.is_file() and deliverable.stat().st_size > 0
            return {"client": init.get("userAgent"), "tools": sorted(tools), "entry": entry_id,
                    "scope": reopened["entry"]["scope"], "source_ref": reopened["entry"]["source_ref"],
                    "first_version": sha, "proposal_status": pending["status"],
                    "before_approval": before_approval["version"], "next_read": version,
                    "new_thread_read": reopened["version"], "synthetic_file_bytes": deliverable.stat().st_size,
                    "interaction": "Client tool calls driven by test harness; artifact checked by harness. No model turn."}
        finally:
            client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", help="absolute path to the Codex executable, otherwise use PATH")
    print(json.dumps(run(parser.parse_args().codex), indent=2, ensure_ascii=False))
