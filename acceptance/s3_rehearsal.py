"""Stage C rehearsal (simulation): S3.1, S3.3, S3.4 with bare Git only, and S3.5 with two clones, one offline.

This is NOT the S3 acceptance. It runs on the owner's existing Windows machine, not on a clean VM, and every
"device" is a folder; the private remote is a local bare repository; "offline" means the bare repository is
renamed away for a while. It shows which commands Claude will run on the VM and what they should return.

Everything is written under --root (a new run folder per call): a copy of the product, a venv that imports it,
HOME, USERPROFILE, LOCALAPPDATA, APPDATA, CLAUDEX_HOME and GIT_CONFIG_GLOBAL, the pools, the bare remote, host
configs, receipts, every command with its input, output and exit code (transcript.jsonl) and summary.json.
No child sees the caller's Claude Code, Codex or Python variables, and the owner's live install is refused as a root.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

PRODUCT = Path(__file__).resolve().parents[1]
EXAMPLES = PRODUCT / "examples"
LABEL = "simulation: one Windows machine, folders as devices, local bare Git as the private remote"
PROTECTED = [Path.home() / ".claudex", Path.home() / ".claude", Path("D:/claudex-m1/pool"), Path("D:/claudex-m1/demo")]


def _inside(path, parent):
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


class Run:
    def __init__(self, folder):
        self.root = folder
        self.log = (folder / "transcript.jsonl").open("a", encoding="utf-8")
        self.checks = []
        home = folder / "home"
        self.folders = {"HOME": home, "USERPROFILE": home, "LOCALAPPDATA": home / "AppData" / "Local",
                        "APPDATA": home / "AppData" / "Roaming", "CLAUDEX_HOME": home / ".claudex",
                        "XDG_STATE_HOME": home / ".local" / "state", "XDG_CONFIG_HOME": home / ".config"}
        for path in self.folders.values():
            path.mkdir(parents=True, exist_ok=True)
        gitconfig = home / ".gitconfig"
        gitconfig.write_text("[user]\n\tname = Synthetic Owner\n\temail = owner@synthetic.invalid\n"
                             "[init]\n\tdefaultBranch = main\n[commit]\n\tgpgsign = false\n", encoding="utf-8")
        env = {k: v for k, v in os.environ.items()
               if not k.upper().startswith(("CLAUDE", "CODEX", "PYTHON", "__PYVENV", "GIT_"))
               and k.upper() not in self.folders}
        env.update({k: str(v) for k, v in self.folders.items()})
        # ClaudeX drops GIT_* variables for its own Git calls and reads HOME/.gitconfig plus the system config; the
        # plain Git calls here use the same files (no GIT_CONFIG_NOSYSTEM), so both see the same core.autocrlf.
        env.update(GIT_CONFIG_GLOBAL=str(gitconfig), GIT_TERMINAL_PROMPT="0")
        self.env = env
        self.neutral = folder / "neutral"
        self.neutral.mkdir()

    def record(self, row):
        self.log.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.log.flush()

    def run(self, step, argv, inputs=None):
        proc = subprocess.run([str(a) for a in argv], cwd=self.neutral, env=self.env, input=inputs,
                              capture_output=True, encoding="utf-8", timeout=180)
        self.record({"step": step, "argv": [str(a) for a in argv], "stdin": inputs, "exit": proc.returncode,
                     "stdout": proc.stdout, "stderr": proc.stderr})
        return proc

    def git(self, step, repo, *args):
        proc = self.run(step, ["git", "-C", repo, *args])
        return proc.stdout.strip() if proc.returncode == 0 else None

    def cli(self, step, repo, action, expect=0, **args):
        """One ClaudeX CLI call; returns (exit, parsed stdout or stderr text)."""
        argv = [self.python, "-I", "-B", "-m", "claudex"] + (["--repo", repo] if repo else []) + [action, "--file", "-"]
        proc = self.run(step, argv, json.dumps(args))
        try:
            out = json.loads(proc.stdout) if proc.stdout.strip() else proc.stderr.strip()
        except json.JSONDecodeError:
            out = proc.stdout.strip()
        if proc.returncode != expect:
            self.check(step, f"{action} exits {expect}", False, {"exit": proc.returncode, "stderr": proc.stderr[-800:]})
        return proc.returncode, (out if proc.returncode == 0 else proc.stderr.strip())

    def check(self, step, claim, passed, detail=None):
        self.checks.append({"step": step, "claim": claim, "passed": bool(passed), "detail": detail})
        self.record({"step": step, "check": claim, "passed": bool(passed), "detail": detail})
        return passed

    def approve(self, step, repo, proposal):
        _, proposed = self.cli(step, repo, "propose", **proposal)
        event = {"event_id": proposal["event_id"]}
        _, preview = self.cli(step, repo, "preview", **event)
        _, approved = self.cli(step, repo, "approve", digest=preview["digest"], **event)
        self.check(step, f"{proposal['entry']['id']} approved as one commit",
                   isinstance(approved, dict) and approved.get("status") == "approved", approved)
        return approved.get("version") if isinstance(approved, dict) else None

    def files(self, folder):
        return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(folder.rglob("*")) if p.is_file()}


def proposal(name, event_id=None, **changes):
    data = json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
    if event_id:
        data["event_id"] = event_id
    data["entry"].update(changes)
    return data


def setup(run):
    """Product copy and a venv that imports it with -I (what runtime-apply builds on the VM)."""
    product = run.root / "product"
    shutil.copytree(PRODUCT / "claudex", product / "claudex", ignore=shutil.ignore_patterns("__pycache__"))
    venv = run.root / "venv"
    run.run("setup", [sys.executable, "-m", "venv", "--without-pip", venv])
    site = next((venv / "Lib").glob("site-packages")) if os.name == "nt" else next(venv.glob("lib/python3*/site-packages"))
    (site / "claudex.pth").write_text(str(product) + "\n", encoding="utf-8")
    run.python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    commit = subprocess.run(["git", "-C", PRODUCT, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    return {"product_commit": commit, "python": run.run("setup", [run.python, "--version"]).stdout.strip(),
            "git": run.run("setup", ["git", "--version"]).stdout.strip(), "os": platform.platform()}


def s3_1(run, a, bare):
    step = "S3.1"
    run.cli(step, a, "init")
    shutil.copytree(EXAMPLES / "restore" / "memory", a, dirs_exist_ok=True)
    run.git(step, a, "add", "--", "skills", "manifests")
    run.git(step, a, "commit", "-qm", "Synthetic approved restore manifest")
    revision = run.approve(step, a, proposal("delivery"))
    # A candidate that stays pending and an inbox draft: neither may reach the remote.
    run.cli(step, a, "propose", **proposal("prototype", "prototype-pending"))
    (a / "inbox" / "draft.md").write_text("synthetic unapproved draft\n", encoding="utf-8")
    run.git(step, run.root, "init", "--bare", "-q", "-b", "main", str(bare))
    _, preview = run.cli(step, a, "remote-preview", remote=str(bare), branch="main")
    run.cli(step, a, "remote-set", **preview, private_confirmed=True)
    _, synced = run.cli(step, a, "sync", push=True, expected_remote=str(bare))
    remote_head = run.git(step, bare, "rev-parse", "main")
    run.check(step, "the approved commit is on the private remote", remote_head == revision and
              synced.get("status") == "synchronized", {"local": revision, "remote": remote_head, "sync": synced})
    _, health = run.cli(step, a, "health", remote=True)
    run.check(step, "health --remote reports the matching commit",
              isinstance(health, dict) and health.get("remote_check") == "matching commit", health)
    tracked = set((run.git(step, bare, "ls-tree", "-r", "--name-only", "main") or "").splitlines())
    run.check(step, "pending candidate, inbox and .git/claudex are not on the remote",
              not any(p.startswith(("inbox/", "design")) or "prototype" in p for p in tracked)
              and "rules/delivery.md" in tracked, sorted(tracked))
    _, again = run.cli(step, a, "sync", push=True, expected_remote=str(bare))
    run.check(step, "a repeated push changes nothing", again.get("version") == revision and
              run.git(step, bare, "rev-parse", "main") == revision, again)
    return revision


def readme_remote(run):
    """A hosted repository created with a README: connect and sync must name the cause and change nothing."""
    step = "S3.1-readme"
    bare, seed, pool = run.root / "readme-remote.git", run.root / "readme-seed", run.root / "readme-pool"
    run.git(step, run.root, "init", "--bare", "-q", "-b", "main", str(bare))
    run.git(step, run.root, "init", "-q", "-b", "main", str(seed))
    (seed / "README.md").write_text("# synthetic\n", encoding="utf-8")
    run.git(step, seed, "add", "README.md")
    run.git(step, seed, "commit", "-qm", "Initial commit")
    run.git(step, seed, "push", "-q", str(bare), "main")
    before = run.git(step, bare, "rev-parse", "main")
    code, error = run.cli(step, run.root / "readme-clone", "connect", 1, remote=str(bare), branch="main", private_confirmed=True)
    run.check(step, "connect to a README-only remote names the cause and creates nothing",
              code == 1 and "not a ClaudeX memory pool" in error and not (run.root / "readme-clone").exists(), error)
    run.cli(step, pool, "init")
    _, preview = run.cli(step, pool, "remote-preview", remote=str(bare), branch="main")
    run.cli(step, pool, "remote-set", **preview, private_confirmed=True)
    code, error = run.cli(step, pool, "sync", 1, push=True, expected_remote=str(bare))
    run.check(step, "push to a README-only remote names the cause; remote unchanged",
              code == 1 and "not a ClaudeX memory pool" in error and run.git(step, bare, "rev-parse", "main") == before, error)
    return error


def adapters(run, repo, hosts_dir, state, step):
    """The four host configs in sandbox folders (no real host is touched; no claude.exe, so no MCP registration)."""
    plans = []
    for host, name, owner in (
            ("codex", "config.toml", '# owner comment\n[mcp_servers.other]\ncommand = "synthetic-other"\n'),
            ("claude-desktop", "claude_desktop_config.json", '{"mcpServers": {"other": {"command": "x", "args": []}}}\n'),
            ("antigravity", "mcp_config.json", '{"mcpServers": {"other": {"command": "x", "args": []}}}\n')):
        config = hosts_dir / host / name
        if not config.exists():
            config.parent.mkdir(parents=True, exist_ok=True)
            config.write_text(owner, encoding="utf-8", newline="")
        plans.append(dict(host=host, config=str(config), scopes=["global"], state=str(state)))
    project = hosts_dir / "project"
    project.mkdir(parents=True, exist_ok=True)
    settings = hosts_dir / "claude-code" / "settings.json"
    if not settings.exists():
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text('{\n  "owner": "synthetic setting"\n}\n', encoding="utf-8", newline="")
    plans.append(dict(host="claude-code", config=str(settings), state=str(state), distill_mode="scheduled",
                      allowlist=[{"root": str(project), "scope": "project:rehearsal"}]))
    report = {}
    for args in plans:
        _, plan = run.cli(step, repo, "adapter-plan", **args)
        if not isinstance(plan, dict) or not plan.get("ok"):
            run.check(step, f"adapter-plan {args['host']} succeeds", False, plan)
            continue
        statuses = sorted({row["status"] for row in plan["items"]})
        if statuses == ["satisfied"]:
            report[args["host"]] = {"plan": statuses, "installed": []}
            continue
        _, applied = run.cli(step, repo, "adapter-apply", plan_id=plan["plan_id"], **args)
        report[args["host"]] = {"plan": statuses, "installed": applied.get("installed") if isinstance(applied, dict) else applied}
    return report


def s3_3(run, bare, vm, revision):
    """Connect the 'VM' pool, preview then restore; repeat with the same version: zero installs, zero commits."""
    step = "S3.3"
    _, connected = run.cli(step, vm, "connect", remote=str(bare), branch="main", private_confirmed=True)
    run.check(step, "connect gives the pushed commit", isinstance(connected, dict) and connected.get("version") == revision, connected)
    _, entry = run.cli(step, vm, "get", id="check-delivery")
    run.check(step, "get returns ID, source and commit", isinstance(entry, dict) and entry.get("version") == revision
              and entry["entry"]["source_ref"] == "synthetic-delivery-check", entry)
    destination, receipts, hosts = run.root / "vm-env", run.root / "vm-receipts", run.root / "vm-hosts"
    params = dict(revision=revision, destination=str(destination), artifacts=str(EXAMPLES / "restore" / "artifacts"),
                  host="codex", host_version="1.2", state=str(receipts))
    results = []
    for attempt in (1, 2):
        before = {"files": run.files(destination) if destination.exists() else {}, "hosts": run.files(hosts) if hosts.exists() else {},
                  "commits": run.git(step, vm, "rev-list", "--count", "HEAD"), "remote": run.git(step, bare, "rev-parse", "main")}
        _, plan = run.cli(step, vm, "restore-plan", **params)
        rows = [(row["id"], row["status"]) for row in plan["items"]] if isinstance(plan, dict) else plan
        if attempt == 1:
            run.check(step, "preview writes nothing", not destination.exists(), rows)
        _, applied = run.cli(step, vm, "restore-apply", plan_id=plan["plan_id"], **params)
        host_report = adapters(run, vm, hosts, receipts, step)
        after = {"files": run.files(destination), "hosts": run.files(hosts),
                 "commits": run.git(step, vm, "rev-list", "--count", "HEAD"), "remote": run.git(step, bare, "rev-parse", "main")}
        results.append({"attempt": attempt, "preview": rows, "installed": applied.get("installed"), "hosts": host_report})
        if attempt == 2:
            run.check(step, "same version again: zero reinstall", applied.get("installed") == [], applied)
            run.check(step, "same version again: zero repeated host setup",
                      all(h["installed"] == [] for h in host_report.values()) and before["hosts"] == after["hosts"], host_report)
            run.check(step, "same version again: zero extra commits, clean tree, remote unchanged",
                      before["commits"] == after["commits"] and before["remote"] == after["remote"]
                      and run.git(step, vm, "status", "--porcelain") == "", {"before": before["commits"], "after": after["commits"]})
            run.check(step, "restored files unchanged by the repeat", before["files"] == after["files"], after["files"])
    return results


def s3_4(run, a, vm, bare, revision):
    """Bare Git: approve on one device, clone (connect), fetch (sync), push, restore; same ID, content, commit."""
    step = "S3.4"
    new = run.approve(step, vm, proposal("prototype", "prototype-vm"))
    _, pushed = run.cli(step, vm, "sync", push=True, expected_remote=str(bare))
    _, fetched = run.cli(step, a, "sync")
    c = run.root / "device-c"
    _, cloned = run.cli(step, c, "connect", remote=str(bare), branch="main", private_confirmed=True)
    views = {}
    for name, repo in (("A", a), ("VM", vm), ("C", c)):
        _, got = run.cli(step, repo, "get", id="test-prototype")
        views[name] = {"head": run.git(step, repo, "rev-parse", "HEAD"),
                       "version": got.get("version") if isinstance(got, dict) else None,
                       "body": got["entry"]["body"] if isinstance(got, dict) else got}
    run.check(step, "A, VM and C have the same commit, ID version and content",
              len({json.dumps(v, sort_keys=True) for v in views.values()}) == 1 and views["A"]["head"] == new,
              {"views": views, "push": pushed, "fetch": fetched, "clone": cloned})
    destination = run.root / "c-env"
    params = dict(revision=new, destination=str(destination), artifacts=str(EXAMPLES / "restore" / "artifacts"),
                  host="codex", host_version="1.2", state=str(run.root / "c-receipts"))
    _, plan = run.cli(step, c, "restore-plan", **params)
    run.cli(step, c, "restore-apply", plan_id=plan["plan_id"], **params)
    run.check(step, "restore on C gives the same files as on the VM",
              run.files(destination) == run.files(run.root / "vm-env"), run.files(destination))
    return new


def s3_5(run, a, vm, bare):
    """A approves while offline; the VM changes another entry; back online A merges without force push."""
    step = "S3.5"
    results = {}
    run.cli(step, a, "sync")
    start = run.git(step, bare, "rev-parse", "main")
    away = bare.with_name(bare.name + ".offline")
    bare.rename(away)
    offline = run.approve(step, a, proposal("estimate", "estimate-offline"))
    code, error = run.cli(step, a, "sync", 1, push=True, expected_remote=str(bare))
    run.check(step, "offline push fails clearly and keeps the local commit",
              code == 1 and run.git(step, a, "rev-parse", "HEAD") == offline, error)
    away.rename(bare)
    changed = run.approve(step, vm, proposal("delivery", "delivery-v2-vm",
                                             body="Verify that the expected file exists and is not empty before delivery."))
    run.cli(step, vm, "sync", push=True, expected_remote=str(bare))
    _, merged = run.cli(step, a, "sync", push=True, expected_remote=str(bare))
    head = run.git(step, a, "rev-parse", "HEAD")
    parents = (run.git(step, a, "show", "-s", "--format=%P", head) or "").split()
    run.check(step, "back online: one merge commit with both parents is pushed",
              isinstance(merged, dict) and merged.get("status") == "synchronized" and parents == [offline, changed], merged)
    run.check(step, "no force push: the old remote heads are ancestors of the new one",
              all(run.run(step, ["git", "-C", bare, "merge-base", "--is-ancestor", x, "main"]).returncode == 0
                  for x in (start, changed)))
    _, vm_sync = run.cli(step, vm, "sync")
    entries = {}
    for name, repo in (("A", a), ("VM", vm)):
        for ident in ("estimate-risk-first", "check-delivery"):
            _, got = run.cli(step, repo, "get", id=ident)
            entries[f"{name}:{ident}"] = got["entry"]["body"][:60] if isinstance(got, dict) else got
    run.check(step, "no data lost: both devices hold the offline entry and the other device's change",
              vm_sync.get("version") == head and entries["A:check-delivery"] == entries["VM:check-delivery"]
              and "not empty" in entries["A:check-delivery"] and entries["A:estimate-risk-first"] == entries["VM:estimate-risk-first"],
              entries)
    index = run.git(step, a, "show", "HEAD:MEMORY.md") or ""
    run.check(step, "MEMORY.md regenerated with both entries", "estimate-risk-first" in index and "check-delivery" in index, index)
    results["independent"] = {"offline_commit": offline, "other_commit": changed, "merge": head}

    # Both devices change the same entry: the sync must stop, keep both versions and leave the remote alone.
    away = bare.rename(bare.with_name(bare.name + ".offline"))
    mine = run.approve(step, a, proposal("estimate", "estimate-a", title="Estimate costs (device A wording)"))
    away.rename(bare)
    theirs = run.approve(step, vm, proposal("estimate", "estimate-vm", title="Estimate costs (VM wording)"))
    run.cli(step, vm, "sync", push=True, expected_remote=str(bare))
    code, error = run.cli(step, a, "sync", 1, push=True, expected_remote=str(bare))
    run.check(step, "same entry on both sides: sync stops with base, local, remote and the path",
              code == 1 and "topic conflict" in error and mine in error and theirs in error, error)
    run.check(step, "after the stop: local HEAD, clean tree and remote unchanged",
              run.git(step, a, "rev-parse", "HEAD") == mine and run.git(step, a, "status", "--porcelain") == ""
              and run.git(step, bare, "rev-parse", "main") == theirs)
    # The owner's resolution (simulated decision: keep the VM wording) with standard Git, then sync again.
    run.git(step, a, "fetch", "--no-tags", str(bare), "main")
    run.run(step, ["git", "-C", a, "merge", "--no-ff", "--no-commit", "FETCH_HEAD"])
    conflicted = (run.git(step, a, "diff", "--name-only", "--diff-filter=U") or "").splitlines()
    if conflicted:
        run.git(step, a, "checkout", "--theirs", "--", *conflicted)
    run.git(step, a, "add", "-A")
    run.git(step, a, "commit", "-qm", "Owner resolution: keep the VM wording of estimate-risk-first")
    _, resolved = run.cli(step, a, "sync", push=True, expected_remote=str(bare))
    resolution = run.git(step, a, "rev-parse", "HEAD")
    run.check(step, "after the owner's merge: sync pushes, both versions stay in history, no force push",
              isinstance(resolved, dict) and resolved.get("status") == "synchronized"
              and run.run(step, ["git", "-C", bare, "merge-base", "--is-ancestor", mine, "main"]).returncode == 0
              and run.run(step, ["git", "-C", bare, "merge-base", "--is-ancestor", theirs, "main"]).returncode == 0,
              {"conflicted": conflicted, "sync": resolved})
    results["same-entry"] = {"local": mine, "remote": theirs, "conflicted_files": conflicted, "resolution": resolution}

    # Different entries in the same topic file: what the owner meets when both sides touch one topic.
    run.cli(step, vm, "sync")
    away = bare.rename(bare.with_name(bare.name + ".offline"))
    extra = proposal("delivery", "delivery-sibling-a", id="check-delivery-size",
                     title="Check delivery file size", body="Check that the delivered file is larger than zero bytes.")
    sibling = run.approve(step, a, extra)
    away.rename(bare)
    other = run.approve(step, vm, proposal("delivery", "delivery-v3-vm", body="Verify the expected file exists; name it in the report."))
    _, pushed = run.cli(step, vm, "sync", push=True, expected_remote=str(bare))
    code, error = run.cli(step, a, "sync", 1, push=True, expected_remote=str(bare))
    run.check(step, "different entries in one topic file: sync stops safely (documented behaviour)",
              code == 1 and "topic conflict" in error and run.git(step, a, "rev-parse", "HEAD") == sibling
              and run.git(step, bare, "rev-parse", "main") == other, {"error": error, "vm_push": pushed})
    run.git(step, a, "fetch", "--no-tags", str(bare), "main")
    merge = run.run(step, ["git", "-C", a, "merge", "--no-ff", "--no-commit", "FETCH_HEAD"])
    conflicted = (run.git(step, a, "diff", "--name-only", "--diff-filter=U") or "").splitlines()
    run.run(step, ["git", "-C", a, "merge", "--abort"])
    run.check(step, "after git merge --abort the local pool is as before", run.git(step, a, "rev-parse", "HEAD") == sibling
              and run.git(step, a, "status", "--porcelain") == "")
    # A resolution that needs no hand editing: take the remote side of the conflicted files in a real merge (the
    # local commit stays in history), then propose and approve the local entry again on top, and sync.
    run.git(step, a, "fetch", "--no-tags", str(bare), "main")
    run.run(step, ["git", "-C", a, "merge", "--no-ff", "--no-commit", "FETCH_HEAD"])
    if conflicted:
        run.git(step, a, "checkout", "--theirs", "--", *conflicted)
    run.git(step, a, "add", "-A")
    run.git(step, a, "commit", "-qm", "Owner resolution: keep the remote delivery topic, re-approve the local entry next")
    again = run.approve(step, a, dict(extra, event_id="delivery-sibling-a-again"))
    _, resolved = run.cli(step, a, "sync", push=True, expected_remote=str(bare))
    _, vm_sync = run.cli(step, vm, "sync")
    bodies = {}
    for name, repo in (("A", a), ("VM", vm)):
        for ident in ("check-delivery", "check-delivery-size"):
            _, got = run.cli(step, repo, "get", id=ident)
            bodies[f"{name}:{ident}"] = got["entry"]["body"] if isinstance(got, dict) else got
    run.check(step, "remote side plus re-approval: both entries on both devices, pushed without force",
              isinstance(resolved, dict) and resolved.get("status") == "synchronized" and vm_sync.get("version") == again
              and "name it in the report" in bodies["A:check-delivery"] and bodies["A:check-delivery"] == bodies["VM:check-delivery"]
              and "larger than zero" in bodies["A:check-delivery-size"] and bodies["A:check-delivery-size"] == bodies["VM:check-delivery-size"]
              and run.run(step, ["git", "-C", bare, "merge-base", "--is-ancestor", sibling, "main"]).returncode == 0,
              {"sync": resolved, "bodies": bodies})
    results["same-topic"] = {"local": sibling, "remote": other, "error": error,
                             "plain_git_merge_conflicts": conflicted, "merge_exit": merge.returncode,
                             "re_approved": again}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, required=True, help="sandbox folder; each run gets a new subfolder")
    args = parser.parse_args()
    root = args.root.resolve()
    if any(_inside(root, p) or _inside(p, root) for p in PROTECTED) or _inside(root, PRODUCT):
        parser.error("choose a sandbox outside the live install, ~/.claude, the real pool, the demo project and the product")
    folder = root / ("run-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    folder.mkdir(parents=True)
    run = Run(folder)
    summary = {"label": LABEL, "folder": str(folder), "environment": setup(run)}
    a, vm, bare = folder / "device-a", folder / "device-vm", folder / "private.git"
    try:
        revision = s3_1(run, a, bare)
        summary["S3.1"] = {"revision": revision, "readme_remote_error": readme_remote(run)}
        summary["S3.3"] = s3_3(run, bare, vm, revision)
        summary["S3.4"] = {"revision": s3_4(run, a, vm, bare, revision)}
        summary["S3.5"] = s3_5(run, a, vm, bare)
    except Exception as exc:  # noqa: BLE001 - the transcript keeps what happened; the summary says where it stopped
        run.check("abort", "rehearsal ran to the end", False, repr(exc))
    summary["checks"] = run.checks
    summary["passed"] = sum(c["passed"] for c in run.checks)
    summary["failed"] = [c for c in run.checks if not c["passed"]]
    (folder / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("label", "folder", "passed", "failed")}, indent=2, ensure_ascii=False))
    return 0 if not summary["failed"] else 1


if __name__ == "__main__":
    sys.exit(main())
