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


PRODUCT = Path(__file__).resolve().parents[1]
CLAUDE_EVENTS = ("SessionStart", "UserPromptSubmit", "Stop", "PreCompact", "SessionEnd")


def sandbox_env(root):
    """The environment for every child: home, profile, app-data and Agents Neuron Hands folders inside the sandbox, without the
    calling Claude Code session's or Python's own variables, so nothing reads or writes the owner's real setup."""
    home = root / "home"
    folders = {"HOME": home, "USERPROFILE": home, "LOCALAPPDATA": home / "AppData" / "Local",
               "APPDATA": home / "AppData" / "Roaming", "NEURON_HANDS_HOME": home / ".neuron-hands",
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


def verify_adapters(root, python, repo, env):
    """RESTORE-10: adapter-plan and adapter-apply for Claude Code in sandbox folders (decision F, 2026-12-08, removed
    the MCP configurations for Codex, the Claude desktop chat and Antigravity). settings.json keeps the owner's own
    settings, gets the hooks and the agent's allow rules, plans as satisfied on a repeat, and the hooks, rules and
    guide are removed again, leaving settings.json byte for byte."""
    state, hosts_dir, neutral = root / "adapter-state", root / "hosts", root / "neutral"
    neutral.mkdir()

    def cli(action, **args):
        return json.loads(run(python, "-I", "-B", "-m", "neuron_hands", "--repo", repo, action, "--file", "-",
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
    project = hosts_dir / "claude-code-project"
    hosts_dir.mkdir(parents=True, exist_ok=True)
    project.mkdir()
    settings = hosts_dir / "claude-code" / "settings.json"
    settings.parent.mkdir()
    owner = '{\n  "owner": "synthetic setting",\n  "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "true"}]}]}\n}\n'
    settings.write_text(owner, encoding="utf-8", newline="")
    args = dict(host="claude-code", config=str(settings), root=env["NEURON_HANDS_HOME"], state=str(state),
                allowlist=[{"root": str(project.resolve()), "scope": "project:acceptance"}])
    plan, result = apply(**args)
    assert sorted(result["installed"]) == ["guide:project:acceptance", "hooks", "hooks-json", "inbox-scopes"], result
    data = json.loads(settings.read_text(encoding="utf-8"))
    assert data["owner"] == "synthetic setting" and set(data["hooks"]) == set(CLAUDE_EVENTS), data
    assert data["permissions"]["allow"] == plan["permissions"] and plan["permissions"], data
    assert {"type": "command", "command": "true"} in [h for group in data["hooks"]["Stop"] for h in group["hooks"]]
    for event in CLAUDE_EVENTS:
        assert plan["commands"][event] in [h["command"] for group in data["hooks"][event] for h in group["hooks"]]
    hooks = json.loads(Path(plan["hooks_config"]).read_text(encoding="utf-8"))
    assert Path(hooks["repo"]) == Path(repo) and Path(plan["hooks_config"]).is_relative_to(env["NEURON_HANDS_HOME"])
    assert "Agents Neuron Hands memory pool" in (project / "CLAUDE.md").read_text(encoding="utf-8")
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
    shutil.copytree(PRODUCT / "neuron_hands", source / "neuron_hands", ignore=shutil.ignore_patterns("__pycache__"))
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
        return json.loads(run(python, "-I", "-B", "-m", "neuron_hands", "--repo", repo, action,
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
    adapters = verify_adapters(root, python, second, env)

    return dict(windows=platform.platform(), python=platform.python_version(),
                git=git(root, "--version"), host="codex", host_version=host_version,
                isolated_environment="fresh venv, directories and home/app-data/agents-neuron-hands folders on existing Windows host",
                revision=revision, entry_id=detail["entry"]["id"], source_ref=detail["entry"]["source_ref"],
                first_install=[{key: item[key] for key in ("id", "source", "version", "sha256", "status")}
                               for item in first_apply["items"]], repeat_install_count=0,
                pending_proposal_not_transferred=True, clean_memory_checkout=True,
                adapters=adapters)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host-version", required=True, help="installed Codex version used for compatibility")
    parser.add_argument("--codex", type=Path, help="optional absolute Codex executable whose version must match --host-version")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("run this verification on Windows")
    if args.codex and not (args.codex.is_absolute() and args.codex.is_file()):
        parser.error("--codex requires an existing absolute executable path")
    with TemporaryDirectory(prefix="neuron-hands-windows-restore-") as directory:
        print(json.dumps(verify(Path(directory), args.host_version, args.codex), indent=2))


if __name__ == "__main__":
    main()
