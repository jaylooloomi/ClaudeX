"""GIT-08 and GIT-09 on this machine: loopback HTTPS and SSH endpoints and a self-hosted backup restore.

Everything lives in one new folder: certificates, keys, endpoints, pools and the Git configuration the
clients use (HOME points inside it). Nothing reaches the user's own Git, SSH or Agents Neuron Hands settings.
The run prints one JSON record and, with --out, also saves it as the raw output (ACC-2).

GIT-08  HTTPS (git http-backend behind Python ssl) and SSH (Windows OpenSSH sshd on 127.0.0.1, temporary
        ED25519 keys): push, fresh connect, same SHA and entry; a wrong CA, a wrong host key and an
        unauthorised client key are refused and leave no partial checkout.
GIT-09  The bare endpoint is bundled into a separate owner-only folder, restored to a new bare endpoint,
        checked with git fsck --strict and served over mutual TLS: no client certificate is refused, the
        read-only client reads the same SHA but cannot push, pending candidates did not move.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
ENTRY = json.loads((ROOT / "examples" / "delivery.json").read_text(encoding="utf-8"))


def tool(name):
    """A Git for Windows tool when it is not on PATH (openssl, ssh-keygen live beside git)."""
    found = shutil.which(name)
    if found:
        return found
    git = shutil.which("git")
    if git:
        base = Path(git).resolve().parents[1]
        for folder in (base / "mingw64" / "bin", base / "usr" / "bin", base.parent / "usr" / "bin"):
            for suffix in ("", ".exe"):
                if (folder / (name + suffix)).is_file():
                    return str(folder / (name + suffix))
    return None


def run(cmd, env=None, cwd=None, data=None, check=True):
    proc = subprocess.run([str(c) for c in cmd], input=data, capture_output=True, env=env, cwd=cwd, timeout=120)
    if check and proc.returncode:
        raise RuntimeError(f"{Path(str(cmd[0])).name} {cmd[1]} failed: {proc.stderr.decode(errors='replace')}")
    return proc


def git(*args, **kw):
    return run(["git", *args], **kw).stdout.decode().strip()


class Roles:
    """One client identity per role: its own HOME with its own .gitconfig and .ssh folder."""

    def __init__(self, work):
        self.work = work
        self.base = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "CLAUDECODE"}

    def env(self, role):
        home = self.work / "homes" / role
        (home / ".ssh").mkdir(parents=True, exist_ok=True)
        return dict(self.base, HOME=str(home), USERPROFILE=str(home), LOCALAPPDATA=str(home / "local"),
                    NEURON_HANDS_HOME=str(home / "neuron_hands"), GIT_CONFIG_NOSYSTEM="1", PYTHONUTF8="1")

    def gitconfig(self, role, text):
        path = Path(self.env(role)["HOME"]) / ".gitconfig"
        path.write_text(text, encoding="utf-8")


def neuron_hands(roles, role, repo, action, args, expect_ok=True):
    proc = subprocess.run([sys.executable, "-B", "-m", "neuron_hands", "--repo", str(repo), action, "--file", "-"],
                          input=json.dumps(args), capture_output=True, text=True, encoding="utf-8",
                          cwd=ROOT, env=roles.env(role), timeout=120)
    if expect_ok and proc.returncode:
        raise RuntimeError(f"{action}: {proc.stderr.strip()}")
    if not expect_ok:
        return {"returncode": proc.returncode, "stderr": proc.stderr.strip()}
    return json.loads(proc.stdout)


def variant(event_id, entry_id, body):
    """Another synthetic entry; distinct text so it is never taken for a duplicate of the first."""
    return {"event_id": event_id, "entry": {**ENTRY["entry"], "id": entry_id, "body": body}}


def approve(roles, role, repo, proposal):
    submitted = neuron_hands(roles, role, repo, "propose", proposal)
    if submitted.get("status") == "approved":  # decision E: it applies at once unless a review gate holds it
        return submitted["version"]
    event = {"event_id": proposal["event_id"]}
    digest = neuron_hands(roles, role, repo, "preview", event)["digest"]
    return neuron_hands(roles, role, repo, "approve", {**event, "digest": digest})["version"]


def publish(roles, role, repo, remote):
    plan = neuron_hands(roles, role, repo, "remote-preview", {"remote": remote})
    neuron_hands(roles, role, repo, "remote-set", {**plan, "private_confirmed": True})
    return neuron_hands(roles, role, repo, "sync", {"push": True, "expected_remote": remote})


def refused_connect(roles, role, repo, remote):
    """A refused connect must fail and leave nothing behind."""
    result = neuron_hands(roles, role, repo, "connect", {"remote": remote, "private_confirmed": True}, expect_ok=False)
    return {"refused": result["returncode"] != 0, "left_checkout": Path(repo).exists(),
            "message": result["stderr"][-200:]}


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


# --- certificates -----------------------------------------------------------------------------------------

def pki(folder):
    openssl = tool("openssl")
    if not openssl:
        raise RuntimeError("openssl not found")
    folder.mkdir()

    def ca(name):
        run([openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", f"/CN={name}",
             "-keyout", folder / f"{name}.key", "-out", folder / f"{name}.pem"])
        return folder / f"{name}.pem"

    def leaf(name, issuer, usage, san=None):
        ext = folder / f"{name}.ext"
        ext.write_text(f"extendedKeyUsage={usage}\n" + (f"subjectAltName={san}\n" if san else ""), encoding="ascii")
        run([openssl, "req", "-newkey", "rsa:2048", "-nodes", "-subj", f"/CN={name}",
             "-keyout", folder / f"{name}.key", "-out", folder / f"{name}.csr"])
        run([openssl, "x509", "-req", "-in", folder / f"{name}.csr", "-CA", folder / f"{issuer}.pem",
             "-CAkey", folder / f"{issuer}.key", "-CAcreateserial", "-days", "2", "-extfile", ext,
             "-out", folder / f"{name}.pem"])
        return folder / f"{name}.pem", folder / f"{name}.key"

    paths = {"ca": ca("synthetic-ca"), "wrong_ca": ca("wrong-ca"), "client_ca": ca("synthetic-client-ca")}
    paths["server"] = leaf("127.0.0.1", "synthetic-ca", "serverAuth", "IP:127.0.0.1")
    paths["writer"] = leaf("writer", "synthetic-client-ca", "clientAuth")
    paths["reader"] = leaf("reader", "synthetic-client-ca", "clientAuth")
    paths["openssl"] = run([openssl, "version"]).stdout.decode().strip()
    return paths


def https_config(port, ca, cert=None):
    # Git for Windows defaults to schannel, which ignores sslCAInfo and client certificates.
    lines = ["[http]", "\tsslBackend = openssl", f'[http "https://127.0.0.1:{port}/"]',
             f"\tsslCAInfo = {Path(ca).as_posix()}"]
    if cert:
        lines += [f"\tsslCert = {Path(cert[0]).as_posix()}", f"\tsslKey = {Path(cert[1]).as_posix()}"]
    return "\n".join(lines) + "\n"


# --- HTTPS endpoint ---------------------------------------------------------------------------------------

class GitHandler(BaseHTTPRequestHandler):
    """Smart HTTP through git http-backend. Pushes need a writer: any client, or a listed certificate name."""
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        self.server.log.append(self.requestline)

    def body(self):
        if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
            data = b""
            while True:
                size = int(self.rfile.readline().strip(), 16)
                if not size:
                    self.rfile.readline()
                    return data
                data += self.rfile.read(size)
                self.rfile.readline()
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

    def handle_git(self):
        cert = self.connection.getpeercert()
        name = dict(item[0] for item in cert["subject"]).get("commonName") if cert else None
        path, _, query = self.path.partition("?")
        push = path.endswith("/git-receive-pack") or query == "service=git-receive-pack"
        if push and self.server.writers is not None and name not in self.server.writers:
            self.server.refused.append({"client": name, "path": path})
            self.send_error(403, "read-only client")
            return
        data = self.body() if self.command == "POST" else b""
        env = {k: v for k, v in os.environ.items() if k.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP"}}
        env.update(GIT_PROJECT_ROOT=str(self.server.project_root), GIT_HTTP_EXPORT_ALL="1", PATH_INFO=path,
                   QUERY_STRING=query, REQUEST_METHOD=self.command, REMOTE_ADDR="127.0.0.1",
                   REMOTE_USER=name or "synthetic", CONTENT_TYPE=self.headers.get("Content-Type", ""),
                   CONTENT_LENGTH=str(len(data)))
        for header in ("Content-Encoding", "Git-Protocol"):
            if self.headers.get(header):
                env["HTTP_" + header.upper().replace("-", "_")] = self.headers[header]
        out = subprocess.run(["git", "http-backend"], input=data, capture_output=True, env=env, timeout=60).stdout
        head, _, payload = out.partition(b"\r\n\r\n") if b"\r\n\r\n" in out else out.partition(b"\n\n")
        headers = [line.split(":", 1) for line in head.decode("latin-1").splitlines() if ":" in line]
        status = next((int(v.split()[0]) for k, v in headers if k.lower() == "status"), 200)
        self.send_response(status)
        for key, value in headers:
            if key.lower() not in {"status", "content-length"}:
                self.send_header(key, value.strip())
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = handle_git


@contextmanager
def https_server(project_root, certs, client_ca=None, writers=None):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(*certs["server"])
    if client_ca:
        context.verify_mode = ssl.CERT_REQUIRED
        context.load_verify_locations(client_ca)
    port = free_port()
    server = ThreadingHTTPServer(("127.0.0.1", port), GitHandler)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    server.project_root, server.writers, server.log, server.refused = project_root, writers, [], []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, port
    finally:
        server.shutdown()
        server.server_close()


def bare(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    git("init", "--bare", "-b", "main", path)
    git("-C", path, "config", "http.receivepack", "true")
    return path


def https_case(work, roles, certs):
    """GIT-08 over HTTPS: push, fresh connect, same SHA and entry; a wrong CA is refused."""
    root = work / "srv-https"
    endpoint = bare(root / "memory.git")
    with https_server(root, certs) as (server, port):
        url = f"https://127.0.0.1:{port}/memory.git"
        roles.gitconfig("https-owner", https_config(port, certs["ca"]))
        roles.gitconfig("https-wrong-ca", https_config(port, certs["wrong_ca"]))
        source, target = work / "https-a", work / "https-b"
        neuron_hands(roles, "https-owner", source, "init", {})
        version = approve(roles, "https-owner", source, ENTRY)
        pushed = publish(roles, "https-owner", source, url)
        connected = neuron_hands(roles, "https-owner", target, "connect", {"remote": url, "private_confirmed": True})
        entry = neuron_hands(roles, "https-owner", target, "get", {"id": ENTRY["entry"]["id"]})
        health = neuron_hands(roles, "https-owner", target, "health", {"remote": True})
        wrong = refused_connect(roles, "https-wrong-ca", work / "https-wrong", url)
    endpoint_sha = git("-C", endpoint, "rev-parse", "main")
    return {"remote": "https://127.0.0.1:<port>/memory.git", "approved": version,
            "pushed": pushed.get("remote_version"), "endpoint": endpoint_sha, "connected": connected["version"],
            "entry_version": entry["version"], "entry_body": entry["entry"]["body"],
            "remote_check": health.get("remote_check"), "wrong_ca": wrong,
            "passed": (version == pushed.get("remote_version") == endpoint_sha == connected["version"]
                       and entry["entry"]["body"] == ENTRY["entry"]["body"]
                       and health.get("remote_check") == "matching commit"
                       and wrong["refused"] and not wrong["left_checkout"])}


# --- self-hosted backup -----------------------------------------------------------------------------------

def owner_only(folder):
    """Restrict the backup folder to the current account; report what the platform did."""
    if os.name == "nt":
        user = os.environ.get("USERNAME", "")
        run(["icacls", folder, "/inheritance:r", "/grant:r", f"{user}:(OI)(CI)F"])
        # icacls prints in the console (OEM) code page; keep only the access lines, not the summary.
        lines = run(["icacls", folder]).stdout.decode("oem", errors="replace").strip().splitlines()
        account = os.environ.get("USERDOMAIN", "") + "\\" + user
        return [line.replace(str(folder), "<backup>").replace(account, "<account>").strip()
                for line in lines if "(" in line]
    os.chmod(folder, 0o700)
    return [oct(folder.stat().st_mode & 0o777)]


def backup_case(work, roles, certs):
    """GIT-09: bundle, restore elsewhere, fsck, serve with mutual TLS, read-only client cannot push."""
    source_root = work / "srv-source"
    source_bare = bare(source_root / "memory.git")
    owner = work / "backup-owner"
    neuron_hands(roles, "local", owner, "init", {})
    approved = approve(roles, "local", owner, {**ENTRY, "event_id": "backup-v1"})
    publish(roles, "local", owner, str(source_bare))
    # A candidate still waiting for review lives in the private folder and must not travel with the backup.
    held = variant("backup-held", "held-candidate", "A candidate that stays pending during the backup.")
    # An outside source keeps it behind the external review gate (decision E).
    held["entry"].update(source_kind="external", source_url="https://example.org/synthetic-guide",
                         source_version="2026-01", license="CC0-1.0")
    neuron_hands(roles, "local", owner, "propose", held)
    backup = work / "backup"
    backup.mkdir()
    acl = owner_only(backup)
    bundle = backup / "memory.bundle"
    git("-C", source_bare, "bundle", "create", bundle, "--all")
    # git bundle verify reports "okay" on stderr; a failure raises.
    git("-C", source_bare, "bundle", "verify", bundle)
    restored_root = work / "srv-restored"
    restored_root.mkdir()
    restored = restored_root / "memory.git"
    git("clone", "--bare", bundle, restored)
    git("-C", restored, "config", "http.receivepack", "true")
    fsck = run(["git", "-C", restored, "fsck", "--strict"], check=False)
    restored_sha = git("-C", restored, "rev-parse", "main")
    with https_server(restored_root, certs, client_ca=certs["client_ca"], writers={"writer"}) as (server, port):
        url = f"https://127.0.0.1:{port}/memory.git"
        roles.gitconfig("reader", https_config(port, certs["ca"], certs["reader"]))
        roles.gitconfig("writer", https_config(port, certs["ca"], certs["writer"]))
        roles.gitconfig("no-cert", https_config(port, certs["ca"]))
        no_cert = refused_connect(roles, "no-cert", work / "backup-no-cert", url)
        reader = work / "backup-reader"
        connected = neuron_hands(roles, "reader", reader, "connect", {"remote": url, "private_confirmed": True})
        entry = neuron_hands(roles, "reader", reader, "get", {"id": ENTRY["entry"]["id"]})
        health = neuron_hands(roles, "reader", reader, "health", {"remote": True})
        pending = neuron_hands(roles, "reader", reader, "pending", {})["candidates"]
        approve(roles, "reader", reader, variant("reader-change", "reader-change", "Written by the read-only client."))
        reader_push = neuron_hands(roles, "reader", reader, "sync", {"push": True, "expected_remote": url},
                              expect_ok=False)
        after_reader = git("-C", restored, "rev-parse", "main")
        writer = work / "backup-writer"
        neuron_hands(roles, "writer", writer, "connect", {"remote": url, "private_confirmed": True})
        writer_version = approve(roles, "writer", writer,
                                 variant("writer-change", "writer-change", "Written by the authorised client."))
        writer_push = neuron_hands(roles, "writer", writer, "sync", {"push": True, "expected_remote": url})
        refused = list(server.refused)
    return {"approved": approved, "bundle_verify": "okay", "backup_acl": acl,
            "restored": restored_sha, "fsck_strict": {"returncode": fsck.returncode,
                                                       "output": fsck.stderr.decode(errors="replace").strip()},
            "no_client_certificate": no_cert, "reader_connected": connected["version"],
            "reader_entry_version": entry["version"], "remote_check": health.get("remote_check"),
            "pending_moved": [row.get("id") for row in pending],
            "reader_push": {"refused": reader_push["returncode"] != 0, "endpoint_unchanged": after_reader == restored_sha},
            "server_refusals": refused, "writer_push": writer_push.get("remote_version") == writer_version,
            "passed": (approved == restored_sha == connected["version"] and fsck.returncode == 0
                       and no_cert["refused"] and not no_cert["left_checkout"]
                       and health.get("remote_check") == "matching commit" and not pending
                       and reader_push["returncode"] != 0 and after_reader == restored_sha
                       and writer_push.get("remote_version") == writer_version)}


# --- SSH endpoint -----------------------------------------------------------------------------------------

# Windows sshd runs commands through cmd.exe, which does not understand Git's quoted path. The forced
# command serves only repositories under the endpoint folder, named relative to it. cmd.exe also strips
# the outer quotes of a quoted command line, so the paths are written into the script, not passed to it.
FORCE = '''import os, pathlib, shlex, subprocess, sys
root, git = pathlib.Path(ROOT), GIT
with open(root / "force.log", "a", encoding="utf-8") as log:
    try:
        verb, path = shlex.split(os.environ.get("SSH_ORIGINAL_COMMAND", ""))
        target = (root / path.strip("/")).resolve()
        assert verb in ("git-upload-pack", "git-receive-pack") and target.parent == root.resolve(), verb
        log.flush()
        code = subprocess.call([git, verb[4:], str(target)], stderr=log)
    except Exception as error:
        log.write(repr(error) + "\\n")
        code = 1
sys.exit(code)
'''


def quote(path):
    text = Path(path).as_posix()
    return f'"{text}"' if " " in text else text


def keygen(path, comment):
    run([tool("ssh-keygen"), "-q", "-t", "ed25519", "-N", "", "-C", comment, "-f", path])
    return Path(str(path) + ".pub").read_text(encoding="ascii").strip()


def fingerprint(public_key_file):
    return run([tool("ssh-keygen"), "-l", "-f", public_key_file]).stdout.decode().split()[1]


def key_log(stderr, keys):
    """The server's own view of each client key: its authentication lines, and whether it accepted each key.

    Every line names the same user, so only the key fingerprint at the end tells the keys apart (sshd prints it
    at LogLevel VERBOSE and above). The client address and port are dropped from the record.
    """
    lines = [re.sub(r" from \S+ port \d+", "", line) for line in stderr.splitlines()
             if line.startswith(("Accepted publickey", "Failed", "Connection closed by authenticating"))]
    accepted = {name: any(line.startswith("Accepted") and line.split()[-1] == fp for line in lines)
                for name, fp in keys.items()}
    return {"lines": lines, "accepted": accepted}


def ssh_case(work, roles):
    """GIT-08 over SSH with Windows OpenSSH sshd on loopback. Blocked results are reported as such."""
    sshd = tool("sshd")
    if not sshd or not tool("ssh-keygen"):
        return {"status": "blocked", "reason": "sshd or ssh-keygen not found", "passed": False}
    folder = work / "srv-ssh"
    folder.mkdir()
    # sshd refuses a host key that other accounts can read; new files inherit this folder's owner-only ACL.
    owner_only(folder)
    host_pub = keygen(folder / "host_key", "synthetic-host")
    wrong_host_pub = keygen(folder / "wrong_host_key", "wrong-host")
    client_pub = keygen(folder / "client_key", "synthetic-client")
    keygen(folder / "stranger_key", "unauthorised-client")
    keys = {name: fingerprint(folder / f"{file}.pub") for name, file in
            (("authorised", "client_key"), ("unauthorised", "stranger_key"))}
    (folder / "authorized_keys").write_text(client_pub + "\n", encoding="ascii")
    (folder / "force.py").write_text(f"ROOT = {str(folder)!r}\nGIT = {shutil.which('git')!r}\n" + FORCE,
                                     encoding="utf-8")
    endpoint = bare(folder / "memory.git")
    port = free_port()
    config = folder / "sshd_config"
    config.write_text("\n".join([
        f"Port {port}", "ListenAddress 127.0.0.1", f"HostKey {folder.as_posix()}/host_key",
        f"AuthorizedKeysFile {folder.as_posix()}/authorized_keys", "PasswordAuthentication no",
        "PubkeyAuthentication yes", "StrictModes no", "LogLevel VERBOSE", f"PidFile {folder.as_posix()}/sshd.pid",
        f"ForceCommand {quote(sys.executable)} {quote(folder / 'force.py')}",
        ""]), encoding="ascii")
    # The verbose log goes to a file: an undrained pipe fills up and stalls sshd mid-run.
    log_path = folder / "sshd.log"
    with open(log_path, "wb") as log_file:
        server = subprocess.Popen([sshd, "-D", "-e", "-f", config], stdout=subprocess.DEVNULL, stderr=log_file)

    def sshd_log():
        server.terminate()
        server.wait(timeout=10)
        return log_path.read_text(encoding="utf-8", errors="replace")

    time.sleep(2)
    if server.poll() is not None:
        return {"status": "blocked", "reason": "sshd did not start for this account",
                "sshd_output": sshd_log().strip()[-400:], "passed": False}
    user = os.environ.get("USERNAME") or os.environ.get("USER")
    url = f"ssh://{user}@127.0.0.1:{port}/{endpoint.name}"

    def client(role, key, known):
        env = roles.env(role)
        ssh = Path(env["HOME"]) / ".ssh"
        (ssh / "known_hosts").write_text(f"[127.0.0.1]:{port} {known}\n", encoding="ascii")
        (ssh / "config").write_text(f"Host 127.0.0.1\n  IdentityFile {Path(key).as_posix()}\n  IdentitiesOnly yes\n"
                                    f"  UserKnownHostsFile {(ssh / 'known_hosts').as_posix()}\n", encoding="ascii")
    try:
        client("ssh-owner", folder / "client_key", host_pub)
        client("ssh-wrong-host", folder / "client_key", wrong_host_pub)
        client("ssh-stranger", folder / "stranger_key", host_pub)
        source, target = work / "ssh-a", work / "ssh-b"
        neuron_hands(roles, "ssh-owner", source, "init", {})
        version = approve(roles, "ssh-owner", source, ENTRY)
        try:
            pushed = publish(roles, "ssh-owner", source, url)
        except RuntimeError as error:
            log = sshd_log().strip()
            forced = folder / "force.log"
            return {"status": "blocked", "reason": "push through the temporary sshd failed",
                    "message": str(error)[-400:], "sshd_output": log[-600:],
                    "forced_command": forced.read_text(encoding="utf-8")[-600:] if forced.exists() else "",
                    "passed": False}
        connected = neuron_hands(roles, "ssh-owner", target, "connect", {"remote": url, "private_confirmed": True})
        wrong_host = refused_connect(roles, "ssh-wrong-host", work / "ssh-wrong-host", url)
        stranger = refused_connect(roles, "ssh-stranger", work / "ssh-stranger", url)
        endpoint_sha = git("-C", endpoint, "rev-parse", "main")
        # The server's own view, by key fingerprint: the authorised key was accepted, the unauthorised never.
        log = key_log(sshd_log(), keys)
        return {"status": "ran", "remote": "ssh://<user>@127.0.0.1:<port>/memory.git", "approved": version,
                "sshd_auth_log": log["lines"], "key_fingerprints": keys, "sshd_accepted": log["accepted"],
                "pushed": pushed.get("remote_version"), "endpoint": endpoint_sha,
                "connected": connected["version"], "wrong_host_key": wrong_host, "unauthorised_key": stranger,
                "passed": (version == pushed.get("remote_version") == endpoint_sha == connected["version"]
                           and wrong_host["refused"] and not wrong_host["left_checkout"]
                           and stranger["refused"] and not stranger["left_checkout"]
                           and log["accepted"] == {"authorised": True, "unauthorised": False})}
    finally:
        server.terminate()
        server.wait(timeout=10)


def environment():
    versions = {"python": platform.python_version(), "platform": platform.platform(),
                "git": git("--version")}
    for name in ("ssh", "sshd"):
        path = tool(name)
        if path:
            proc = run([path, "-V"], check=False)
            versions[name] = (proc.stderr or proc.stdout).decode(errors="replace").strip()
    return versions


def main(work, parts):
    roles = Roles(work)
    record = {"started": datetime.now(timezone.utc).isoformat(timespec="seconds"), "environment": environment()}
    certs = pki(work / "pki")
    record["environment"]["openssl"] = certs["openssl"]
    if "https" in parts:
        record["GIT-08 https"] = https_case(work, roles, certs)
    if "ssh" in parts:
        record["GIT-08 ssh"] = ssh_case(work, roles)
    if "backup" in parts:
        record["GIT-09 backup"] = backup_case(work, roles, certs)
    record["passed"] = {key: value["passed"] for key, value in record.items() if isinstance(value, dict)
                        and "passed" in value}
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", action="append", choices=("https", "ssh", "backup"),
                        help="run only these parts (repeat); default: all three")
    parser.add_argument("--out", type=Path, help="also save the JSON record here")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="neuron-hands-git-", ignore_cleanup_errors=True) as directory:
        result = main(Path(directory), set(args.only or ("https", "ssh", "backup")))
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    sys.stdout.buffer.write(text.encode("utf-8"))
