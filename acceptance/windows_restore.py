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
import tomllib

from codex_client import Client, fixture_config


PRODUCT = Path(__file__).resolve().parents[1]
HOST_FILES = {"codex": "config.toml", "claude-desktop": "claude_desktop_config.json", "antigravity": "mcp_config.json"}
CLAUDE_EVENTS = ("SessionStart", "UserPromptSubmit", "Stop", "PreCompact", "SessionEnd")


def sandbox_env(root):
    """The environment for every child: home, profile, app-data and ClaudeX folders inside the sandbox, without the
    calling Claude Code session's or Python's own variables, so nothing reads or writes the owner's real setup."""
    home = root / "home"
    folders = {"HOME": home, "USERPROFILE": home, "LOCALAPPDATA": home / "AppData" / "Local",
               "APPDATA": home / "AppData" / "Roaming", "CLAUDEX_HOME": home / ".claudex",
               "XDG_STATE_HOME": home / ".local" / "state", "XDG_CONFIG_HOME": home / ".config"}
    for folder in folders.values():
        folder.mkdir(parents=True, exist_ok=True)
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("CLAUDE", "CODEX", "PYTHON", "__PYVENV")) and k.upper() not in folders}
    env.update({k: str(v) for k, v in folders.items()})
    return env


def run(*command, cwd, env, inputs=None):
    result = subprocess.run(command, cwd=cwd, env=env, input=inputs, capture_output=True,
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


def mcp_tools(stdio, cwd, env):
    """Start the planned MCP launch the way a host does and list its tools."""
    frames = "".join(json.dumps(frame) + "\n" for frame in (
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-11-25", "capabilities": {},
            "clientInfo": {"name": "claudex-acceptance", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}))
    replies = [json.loads(line) for line in run(stdio["command"], *stdio["args"], cwd=cwd, env=env,
                                                 inputs=frames).splitlines()]
    return sorted(tool["name"] for tool in replies[-1]["result"]["tools"])


def verify_adapters(root, python, repo, env):
    """RESTORE-10: adapter-plan and adapter-apply for the four hosts' configs in sandbox folders. Each config keeps
    the owner's own settings, gets the planned launch and plans as satisfied on a repeat, and the launch it now holds
    starts ClaudeX; the claude-code hooks and guide are removed again, leaving settings.json byte for byte."""
    state, hosts_dir, neutral = root / "adapter-state", root / "hosts", root / "neutral"
    neutral.mkdir()

    def cli(action, **args):
        return json.loads(run(python, "-I", "-B", "-m", "claudex", "--repo", repo, action, "--file", "-",
                              cwd=neutral, env=env, inputs=json.dumps(args)))

    def apply(**args):
        plan = cli("adapter-plan", **args)
        assert plan["ok"], plan
        result = cli("adapter-apply", **args, plan_id=plan["plan_id"])
        assert result["ok"], result
        repeat = cli("adapter-plan", **args)
        assert repeat["ok"] and {row["status"] for row in repeat["items"]} == {"satisfied"}, repeat
        return plan, result

    report = {}
    for host, name in HOST_FILES.items():
        folder = hosts_dir / host
        folder.mkdir(parents=True)
        config = folder / name
        if host == "codex":
            owner = '# owner comment\n[mcp_servers.other]\ncommand = "synthetic-other"\n'
        else:
            owner = '{"owner": "synthetic setting", "mcpServers": {"other": {"command": "synthetic-other", "args": []}}}\n'
        config.write_text(owner, encoding="utf-8", newline="")
        args = dict(host=host, config=str(config), scopes=["global"], state=str(state))
        if host == "codex":
            guide = folder / "AGENTS.md"
            guide.write_text("# Owner guidance\n", encoding="utf-8", newline="")
            args["guide"] = str(guide)
        plan, result = apply(**args)
        assert result["installed"] == (["config", "guide"] if host == "codex" else ["config"]), result
        assert Path(result["items"][0]["backup"]).read_text(encoding="utf-8") == owner
        text = config.read_text(encoding="utf-8")
        servers = tomllib.loads(text)["mcp_servers"] if host == "codex" else json.loads(text)["mcpServers"]
        assert servers["claudex"] == plan["stdio"] and servers["other"]["command"] == "synthetic-other", servers
        if host == "codex":
            assert "# owner comment" in text and "# Owner guidance" in guide.read_text(encoding="utf-8")
        else:
            assert json.loads(text)["owner"] == "synthetic setting"
        tools = mcp_tools(plan["stdio"], neutral, env)
        assert tools == ["feedback", "get", "propose", "search"], tools
        report[host] = {"installed": result["installed"], "stdio_args": plan["stdio"]["args"], "tools": tools}

    project = hosts_dir / "claude-code-project"
    project.mkdir()
    settings = hosts_dir / "claude-code" / "settings.json"
    settings.parent.mkdir()
    owner = '{\n  "owner": "synthetic setting",\n  "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "true"}]}]}\n}\n'
    settings.write_text(owner, encoding="utf-8", newline="")
    args = dict(host="claude-code", config=str(settings), root=env["CLAUDEX_HOME"], state=str(state),
                allowlist=[{"root": str(project.resolve()), "scope": "project:acceptance"}])
    plan, result = apply(**args)
    assert sorted(result["installed"]) == ["guide:project:acceptance", "hooks", "hooks-json", "inbox-scopes"], result
    data = json.loads(settings.read_text(encoding="utf-8"))
    assert data["owner"] == "synthetic setting" and set(data["hooks"]) == set(CLAUDE_EVENTS), data
    assert {"type": "command", "command": "true"} in [h for group in data["hooks"]["Stop"] for h in group["hooks"]]
    for event in CLAUDE_EVENTS:
        assert plan["commands"][event] in [h["command"] for group in data["hooks"][event] for h in group["hooks"]]
    hooks = json.loads(Path(plan["hooks_config"]).read_text(encoding="utf-8"))
    assert Path(hooks["repo"]) == Path(repo) and Path(plan["hooks_config"]).is_relative_to(env["CLAUDEX_HOME"])
    assert "ClaudeX memory pool" in (project / "CLAUDE.md").read_text(encoding="utf-8")
    removed = apply(**args, remove=True)[1]
    assert sorted(removed["installed"]) == ["guide:project:acceptance", "hooks"], removed
    assert settings.read_text(encoding="utf-8") == owner and not (project / "CLAUDE.md").read_text(encoding="utf-8")
    report["claude-code"] = {"installed": result["installed"], "removed_again": removed["installed"],
                             "events": list(CLAUDE_EVENTS)}
    return report


def verify(root, host_version, binary=None):
    env = sandbox_env(root)
    if binary and run(binary, "--version", cwd=root, env=env) != f"codex-cli {host_version}":
        raise ValueError("--host-version must match the selected Codex executable")
    # Build in a copy and exercise the installed wheel from outside the checkout.
    source = root / "product"
    source.mkdir()
    shutil.copyfile(PRODUCT / "pyproject.toml", source / "pyproject.toml")
    shutil.copytree(PRODUCT / "claudex", source / "claudex", ignore=shutil.ignore_patterns("__pycache__"))
    wheels = root / "wheels"
    no_index = ("--no-index", "--no-deps", "--disable-pip-version-check")
    run(sys.executable, "-m", "pip", "wheel", *no_index, "--no-build-isolation",
        "--wheel-dir", wheels, source, cwd=root, env=env)
    wheel, = wheels.glob("*.whl")
    venv = root / "python"
    run(sys.executable, "-m", "venv", "--without-pip", venv, cwd=root, env=env)
    python = venv / "Scripts" / "python.exe"
    run(sys.executable, "-m", "pip", "--python", python, "install", *no_index, wheel, cwd=root, env=env)

    def git(repo, *args):
        return run("git", "-C", repo, "-c", "user.name=Synthetic", "-c", "user.email=test@synthetic.invalid",
                   "-c", "commit.gpgsign=false", "-c", f"core.hooksPath={os.devnull}", *args, cwd=root, env=env)

    def cli(repo, action, **args):
        return json.loads(run(python, "-I", "-B", "-m", "claudex", "--repo", repo, action,
                              "--file", "-", cwd=root, env=env, inputs=json.dumps(args)))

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
    tracked = set(git(second, "ls-files").splitlines())
    # The M1 scaffold from init, the approved entry and the restore inputs; the pending proposal stays behind.
    assert tracked == {
        ".claudex-memory", ".gitignore", "AGENTS.md", "CLAUDE.md", "MEMORY.md", "RULES.md",
        "manifests/dependencies.yaml", "rules/delivery.md", "skills/check-delivery/SKILL.md",
    }, sorted(tracked)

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
    adapters = verify_adapters(root, python, second, env)

    return dict(windows=platform.platform(), python=platform.python_version(),
                git=git(root, "--version"), host="codex", host_version=host_version,
                isolated_environment="fresh venv, directories and home/app-data/ClaudeX folders on existing Windows host",
                revision=revision, entry_id=detail["entry"]["id"], source_ref=detail["entry"]["source_ref"],
                first_install=[{key: item[key] for key in ("id", "source", "version", "sha256", "status")}
                               for item in first_apply["items"]], repeat_install_count=0,
                pending_proposal_not_transferred=True, clean_memory_checkout=True, native_read=native_read,
                adapters=adapters)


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
