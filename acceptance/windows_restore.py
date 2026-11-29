"""Verify a pinned restore using a fresh Python environment on Windows."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from codex_client import Client, fixture_config


PRODUCT = Path(__file__).resolve().parents[1]


def run(*command, cwd, inputs=None):
    result = subprocess.run(command, cwd=cwd, input=inputs, capture_output=True,
                            encoding="utf-8", timeout=60, check=False)
    if result.returncode:
        raise RuntimeError(f"{command[0]} exited {result.returncode}: {result.stderr or result.stdout}")
    return result.stdout.strip()


def verify_native_read(binary, root, python, repo, expected):
    profile = root / "codex-fixture"
    profile.mkdir()
    config = fixture_config(python, repo, profile, installed=True, read_only=True)
    (profile / "config.toml").write_text(config, encoding="utf-8")
    client = Client(profile, str(binary))
    try:
        init = client.call("initialize", {"clientInfo": {"name": "claudex-windows-restore", "version": "1"},
                                           "capabilities": {"experimentalApi": True}})
        client.send({"method": "initialized"})
        thread = client.call("thread/start", {"cwd": str(profile), "ephemeral": True,
                                               "sandbox": "read-only", "approvalPolicy": "never"})
        thread_id = thread["thread"]["id"]
        inventory = client.call("mcpServerStatus/list", {"threadId": thread_id, "serverName": "claudex"})
        tools = next(server["tools"] for server in inventory["data"] if server["name"] == "claudex")
        assert set(tools) == {"search", "get"}
        result = client.call("mcpServer/tool/call", {"threadId": thread_id, "server": "claudex", "tool": "get",
                                                    "arguments": {"id": expected["entry"]["id"]}})
        assert not result.get("isError"), result
        data = json.loads(result["content"][0]["text"])["data"]
        assert data == expected
        return {"client": init.get("userAgent"), "sha": data["version"], "read_only_tools": sorted(tools)}
    finally:
        client.close()


def verify(root, host_version, binary=None):
    if binary and run(binary, "--version", cwd=root) != f"codex-cli {host_version}":
        raise ValueError("--host-version must match the selected Codex executable")
    # Build in a copy and exercise the installed wheel from outside the checkout.
    source = root / "product"
    source.mkdir()
    shutil.copyfile(PRODUCT / "pyproject.toml", source / "pyproject.toml")
    shutil.copytree(PRODUCT / "claudex", source / "claudex", ignore=shutil.ignore_patterns("__pycache__"))
    wheels = root / "wheels"
    no_index = ("--no-index", "--no-deps", "--disable-pip-version-check")
    run(sys.executable, "-m", "pip", "wheel", *no_index, "--no-build-isolation",
        "--wheel-dir", wheels, source, cwd=root)
    wheel, = wheels.glob("*.whl")
    env = root / "python"
    run(sys.executable, "-m", "venv", "--without-pip", env, cwd=root)
    python = env / "Scripts" / "python.exe"
    run(sys.executable, "-m", "pip", "--python", python, "install", *no_index, wheel, cwd=root)

    def git(repo, *args):
        return run("git", "-C", repo, "-c", "user.name=Synthetic", "-c", "user.email=test@synthetic.invalid",
                   "-c", "commit.gpgsign=false", "-c", f"core.hooksPath={os.devnull}", *args, cwd=root)

    def cli(repo, action, **args):
        return json.loads(run(python, "-I", "-B", "-m", "claudex", "--repo", repo, action,
                              "--file", "-", cwd=root, inputs=json.dumps(args)))

    first = root / "source-memory"
    remote = root / "local-bare.git"
    second = root / "restored-memory"
    fixture = PRODUCT / "examples" / "restore"
    cli(first, "init")
    shutil.copytree(fixture / "memory", first, dirs_exist_ok=True)
    manifest_path = first / "manifests" / "dependencies.yaml"
    manifest = json.loads(manifest_path.read_bytes())
    for item in manifest["items"]:
        item["hosts"]["codex"] = {"min": host_version, "max": host_version}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    git(first, "add", "--", "skills", "manifests")
    git(first, "commit", "-qm", "Synthetic approved restore manifest")

    for example in ("delivery", "estimate"):
        proposal = json.loads((PRODUCT / "examples" / f"{example}.json").read_bytes())
        assert cli(first, "propose", **proposal)["status"] == "pending"
        if example == "delivery":
            assert not cli(first, "search", query="delivery")["results"]
            event = {"event_id": proposal["event_id"]}
            preview = cli(first, "preview", **event)
            revision = cli(first, "approve", digest=preview["digest"], **event)["version"]

    git(root, "init", "--bare", "-q", "-b", "main", remote)
    preview = cli(first, "remote-preview", remote=str(remote))
    cli(first, "remote-set", **preview, private_confirmed=True)
    assert cli(first, "sync", push=True, expected_remote=str(remote))["remote_version"] == revision
    assert git(remote, "rev-parse", "main") == revision
    assert cli(second, "connect", remote=str(remote), private_confirmed=True)["version"] == revision
    detail = cli(second, "get", id="check-delivery")
    assert detail["version"] == revision and detail["entry"]["source_ref"] == "synthetic-delivery-check"
    assert not cli(second, "search", query="estimate")["results"]
    assert set(git(second, "ls-files").splitlines()) == {
        ".claudex-memory", "MEMORY.md", "manifests/dependencies.yaml", "rules/delivery.md",
        "skills/check-delivery/SKILL.md",
    }

    destination = root / "restored-files"
    params = dict(revision=revision, destination=str(destination), artifacts=str(fixture / "artifacts"),
                  host="codex", host_version=host_version, state=str(root / "receipts"))
    initial = cli(second, "restore-plan", **params)
    assert initial["ok"] and not destination.exists()
    first_apply = cli(second, "restore-apply", **params, plan_id=initial["plan_id"])
    assert first_apply["ok"] and first_apply["installed"] == ["check-delivery", "checklist"]
    for item in manifest["items"]:
        payload = (destination / item["destination"]).read_bytes()
        assert hashlib.sha256(payload).hexdigest() == item["sha256"]
    assert {p.relative_to(destination).as_posix() for p in destination.rglob("*") if p.is_file()} == {
        item["destination"] for item in manifest["items"]
    }
    repeat = cli(second, "restore-plan", **params)
    result = cli(second, "restore-apply", **params, plan_id=repeat["plan_id"])
    assert result["ok"] and result["installed"] == []
    assert git(second, "rev-parse", "HEAD") == revision and not git(second, "status", "--porcelain")
    native_read = verify_native_read(binary, root, python, second, detail) if binary else None

    return dict(windows=platform.platform(), python=platform.python_version(),
                git=git(root, "--version"), host="codex", host_version=host_version,
                isolated_environment="fresh venv and directories on existing Windows host",
                revision=revision, entry_id=detail["entry"]["id"], source_ref=detail["entry"]["source_ref"],
                first_install=[{key: item[key] for key in ("id", "source", "version", "sha256", "status")}
                               for item in first_apply["items"]], repeat_install_count=0,
                pending_proposal_not_transferred=True, clean_memory_checkout=True, native_read=native_read)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host-version", required=True, help="installed Codex version used for compatibility")
    parser.add_argument("--codex", type=Path, help="optional absolute Codex executable for a native MCP readback")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("run this verification on Windows")
    if args.codex and not (args.codex.is_absolute() and args.codex.is_file()):
        parser.error("--codex requires an existing absolute executable path")
    with TemporaryDirectory(prefix="claudex-windows-restore-") as directory:
        print(json.dumps(verify(Path(directory), args.host_version, args.codex), indent=2))


if __name__ == "__main__":
    main()
