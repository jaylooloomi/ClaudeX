"""Exercise an installed Codex client with synthetic data and no model turn."""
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
    cmd = [sys.executable, "-m", "claudex", "--repo", str(repo), action, "--file", "-"]
    result = subprocess.run(cmd, input=json.dumps(args), capture_output=True,
                            text=True, cwd=ROOT, timeout=30)
    if result.returncode:
        raise RuntimeError(f"{action}: {result.stderr} {result.stdout}")
    return json.loads(result.stdout)


class Client:
    def __init__(self, folder, binary):
        env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "TEMP", "TMP") if k in os.environ}
        env.update(CODEX_HOME=str(folder), HOME=str(folder), USERPROFILE=str(folder),
                   TMPDIR=str(folder), XDG_RUNTIME_DIR=str(folder), PYTHONPATH=str(ROOT), NO_COLOR="1", OTEL_SDK_DISABLED="true")
        self.process = subprocess.Popen([binary, "app-server", "--listen", "stdio://"],
                                        cwd=folder, env=env, stdin=subprocess.PIPE,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        text=True, encoding="utf-8", bufsize=1)
        self.messages = Queue()
        Thread(target=self.consume, daemon=True).start()
        self.counter = 0

    def consume(self):
        for line in self.process.stdout:
            self.messages.put(json.loads(line))
        self.messages.put(None)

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
                raise RuntimeError(f"client closed during {method}")
            if msg.get("id") == self.counter and "method" not in msg:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg["result"]
        raise TimeoutError(method)

    def close(self):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            self.process.wait(timeout=10)


def run():
    binary = shutil.which("codex")
    if not binary:
        raise SystemExit("Codex CLI unavailable")
    with TemporaryDirectory(prefix="claudex-codex-") as directory:
        folder = Path(directory)
        repo = folder / "memory"
        profile = folder / "client"
        profile.mkdir(mode=0o700)
        cli(repo, "init", {})
        proposal = json.loads((ROOT / "examples/delivery.json").read_text())
        cli(repo, "propose", proposal)
        event = {"event_id": proposal["event_id"]}
        sha = cli(repo, "approve", {**event, "digest": cli(repo, "preview", event)["digest"]})["version"]
        # The isolated profile contains no account. No turn/start or network model is requested.
        args = ["-m", "claudex", "--repo", str(repo), "mcp"]
        config = ('[analytics]\nenabled = false\n[mcp_servers.claudex]\n'
                  f'command = {json.dumps(sys.executable)}\nargs = {json.dumps(args)}\n'
                  f'cwd = {json.dumps(str(ROOT))}\n'
                  '[mcp_servers.claudex.env]\n' + f'PYTHONPATH = {json.dumps(str(ROOT))}\n')
        (profile / "config.toml").write_text(config, encoding="utf-8")
        client = Client(profile, binary)
        try:
            init = client.call("initialize", {"clientInfo":{"name":"claudex-acceptance","version":"1"},
                                               "capabilities":{"experimentalApi":True}})
            client.send({"method":"initialized"})
            inventory = client.call("mcpServerStatus/list", {"serverName":"claudex"})
            listed = {s["name"]:sorted(s["tools"]) for s in inventory["data"]}
            print(json.dumps({"native_client":init.get("userAgent"),"discovered":listed}), flush=True)
            thread = client.call("thread/start", {"cwd":str(profile), "ephemeral":True,
                                                   "sandbox":"read-only","approvalPolicy":"never"})
            tid = thread["thread"]["id"]
            inventory = client.call("mcpServerStatus/list", {"threadId":tid, "serverName":"claudex"})
            tools = next(s["tools"] for s in inventory["data"] if s["name"] == "claudex")
            assert set(tools) == {"get", "search", "propose"}, list(tools)

            def invoke(name, args):
                res = client.call("mcpServer/tool/call", {"threadId":tid,"server":"claudex",
                                                          "tool":name,"arguments":args})
                assert not res.get("isError"), res
                return json.loads(res["content"][0]["text"])["data"]

            found = invoke("search", {"query":"delivery"})
            assert found["version"] == sha
            assert [row["id"] for row in found["results"]] == ["check-delivery"]
            proposal["entry"]["body"] += " Confirm that the file is nonempty."
            proposal["event_id"] = "delivery-correction"
            pending = invoke("propose", proposal)
            event = {"event_id":proposal["event_id"]}
            version = cli(repo,"approve",{**event,"digest":cli(repo,"preview",event)["digest"]})["version"]
            newest = invoke("get", {"id":"check-delivery"})
            assert newest["version"] == version and "nonempty" in newest["entry"]["body"]
            deliverable = folder / "test-output.txt"
            deliverable.write_text("synthetic content\n")
            assert deliverable.is_file() and deliverable.stat().st_size > 0
            return {"client":init.get("userAgent"),"tools":sorted(tools),"entry":"check-delivery",
                    "first_version":sha,"proposal_status":pending.get("status"),"next_read":version,
                    "synthetic_file_bytes":deliverable.stat().st_size,
                    "interaction":"Client tool calls driven by test harness; artifact checked by harness. No model turn."}
        finally:
            client.close()


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, ensure_ascii=False))
