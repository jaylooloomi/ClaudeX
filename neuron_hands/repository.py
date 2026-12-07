"""User-owned memory repositories. All remote operations require an explicit target."""

from contextlib import contextmanager, nullcontext
import hashlib
import json
import os
from pathlib import Path
import random
import re
import subprocess
import tempfile
import time
from urllib.parse import urlsplit
import uuid

from . import layout, scaffold


MARKER = ".claudex-memory"
PRODUCT = Path(__file__).resolve().parents[1]
ACTIONS = {"init", "connect", "health", "status", "sync", "sync-due", "remote-preview",
           "remote-set", "revert-preview", "revert"}
OID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
BRANCH = re.compile(r"[A-Za-z0-9][A-Za-z0-9_./-]{0,199}")
LOCK_WAIT = 10.0
LOCK_WAIT_MAX = 30.0
COMMIT_LOG = "commits.jsonl"
COMMIT_KINDS = frozenset({"init", "approval", "feedback", "feedback-revert", "auto-promotion", "revert",
                          "sync-merge", "fetched", "layout-migrate", "auto-apply",
                          # 2026-12-07 trust levels: an owner confirmation, and feedback that verifies or demotes.
                          "confirm", "verify", "demote"})
# Owner decision E: every commit is pushed in the background. The marker says a push is due; push_due clears it.
PUSH_DUE = "push-due.json"
# The worker's retry spacing (worker.BACKOFF), kept here because the worker imports this module.
PUSH_BACKOFF = (60, 300, 1800, 7200, 43200)
# Codes that a retry cannot fix: the owner resolves them (a manual sync), so push_due holds them instead of looping.
PUSH_HELD = frozenset({"merge-conflict", "identity", "remote-refs", "branch", "remote-policy", "local-changes",
                       "unapproved-paths"})
# Git children of the windowless background worker must not open console windows.
NO_WINDOW = 0x08000000 if os.name == "nt" else 0
# token_env: the NAME of an environment variable that holds an HTTPS token for the remote (never the token itself).
TOKEN_ENV = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
# Well-known token prefixes (GitHub classic and fine-grained, GitLab); such a value is a token, not a name.
TOKEN_PREFIX = re.compile(r"(?i)(?:gh[pousr]_|github_pat_|glpat)")
# The helper reads the token from this fixed variable of the Git child: Python on Windows hands environment names
# upper-cased, so the owner's own spelling (GithubSelfToken) would not reach Git's sh. Only the child's environment
# holds the value; argv, files and Git config hold this name and the helper text.
TOKEN_VAR = "NEURON_HANDS_REMOTE_TOKEN"
# The approved remote's host (and port), in a second fixed variable: the helper answers only an https request for
# that host, so a redirect to another host or a proxy's own authentication request never receives the token.
TOKEN_HOST = "NEURON_HANDS_REMOTE_HOST"
# Answers only "get"; store and erase are ignored, so the token is never written to a credential store.
TOKEN_HELPER = ('!f() { test "$1" = get || exit 0; p=; h=; while IFS= read -r l; do case "$l" in '
                'protocol=*) p=${l#protocol=};; host=*) h=${l#host=};; esac; done; '
                'test "$p" = https && test -n "$h" && test "$h" = "$' + TOKEN_HOST + '" || exit 0; '
                "echo username=x-access-token; printf 'password=%s\\n' \"$" + TOKEN_VAR + '"; }; f')


def _looks_like_token(value):
    """A secret pasted where a variable name belongs: a known token prefix, or a long mix of cases and digits."""
    return bool(TOKEN_PREFIX.match(value) or re.fullmatch(r"[0-9a-fA-F]{32,}", value) or (
        len(value) >= 30 and re.search(r"[0-9]", value) and re.search(r"[a-z]", value) and re.search(r"[A-Z]", value)))


def _token_env(value, remote):
    """Validate token_env; errors never repeat the value, which might be a pasted token."""
    if value is None:
        return None
    if not isinstance(value, str) or not TOKEN_ENV.fullmatch(value) or _looks_like_token(value):
        raise ValueError("invalid token_env; give the NAME of the environment variable that holds the token "
                         "(for example GithubSelfToken), never the token itself; a name of 30 or more characters "
                         "that mixes upper case, lower case and digits looks like a token, so use a shorter one "
                         "(token_env 要填環境變數的名稱，不是 token 本身)")
    if value.upper().startswith("GIT_"):
        raise ValueError("token_env cannot start with GIT_: Agents Neuron Hands removes GIT_* variables before running Git; "
                         "choose another name")
    if os.path.isabs(remote) or urlsplit(remote).scheme != "https":
        raise ValueError("token_env needs an https:// remote; SSH remotes use the SSH agent")
    return value


def _token(name):
    """The token's value at operation time. Fails naming the variable, never showing a value."""
    value = os.environ.get(name)
    if not value:
        raise ValueError(f"環境變數 {name} 未設定或是空的 (environment variable {name} is not set or is empty); "
                         "set it as a user environment variable holding the token, then restart the Claude app")
    if any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise ValueError(f"環境變數 {name} 含有換行或控制字元 (environment variable {name} contains a line break "
                         "or control character); store only the token")
    return value


def _run(repo, *args, check=True, input_bytes=None, token_env=None, token_url=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_PROTOCOL_FROM_USER="0",
               GIT_SSH_COMMAND="ssh -o BatchMode=yes -o StrictHostKeyChecking=yes",
               LC_ALL="C")
    auth = []
    if token_env:
        # The token goes only to the approved https remote named in this command (or token_url).
        url = token_url or next((a for a in map(str, args) if a.startswith("https://")), None)
        host = urlsplit(url).netloc if url else ""
        if not host:
            raise ValueError("token_env needs an https:// remote")
        env[TOKEN_VAR] = _token(token_env)
        env[TOKEN_HOST] = host
        # The empty value drops every inherited helper (system, global, per-URL), so the OS credential manager is
        # neither asked nor given the token to store; the helper is then set for the remote's https URL alone.
        auth = ["-c", "credential.helper=", "-c", f"credential.https://{host}.helper=" + TOKEN_HELPER]
    cmd = ["git", *auth, "-c", f"core.hooksPath={os.devnull}", "-c", "protocol.allow=never",
           "-c", "protocol.file.allow=always", "-c", "protocol.ssh.allow=always",
           "-c", "protocol.https.allow=always", "-c", "http.sslVerify=true",
           "-c", "user.name=Agents Neuron Hands local", "-c", "user.email=local@neuron-hands.invalid",
           "-c", "commit.gpgsign=false", "-c", "core.fsmonitor=false",
           "-c", "fetch.recurseSubmodules=false", "-C", str(repo), *map(str, args)]
    try:
        proc = subprocess.run(cmd, stdin=subprocess.DEVNULL if input_bytes is None else None,
                              input=input_bytes, capture_output=True,
                              env=env, timeout=60, creationflags=NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError("Git unavailable or timed out; inspect local status before retry") from exc
    if check and proc.returncode:
        # stderr from a remote/helper can include credentials. Keep it out of logs.
        raise ValueError(f"git {args[0]} failed ({proc.returncode}); inspect local status and retry")
    return proc


def git_bytes(repo, *args, data=None, token_env=None):
    return _run(repo, *args, input_bytes=data, token_env=token_env).stdout


def git(repo, *args, input_bytes=None, token_env=None):
    """Return UTF-8 Git output, preserving embedded NULs and data whitespace."""
    return git_bytes(repo, *args, data=input_bytes, token_env=token_env).decode("utf-8").removesuffix("\n")


def head(repo):
    return git(repo, "rev-parse", "--verify", "HEAD^{commit}")


def clean(repo):
    return not git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all")


def _overlaps_product(path):
    """The running product or, inside a runtime snapshot, the checkout it came from (design 4.1)."""
    from .runtime import product_roots  # runtime imports this module
    return any(path == p or p in path.parents or path in p.parents for p in product_roots())


def _separate(repo):
    repo = Path(repo).absolute()
    if repo != repo.resolve() or _overlaps_product(repo):
        raise ValueError("choose a separate memory directory outside the product; avoid symlinks")
    if any((p / ".git").exists() or (p / ".git").is_symlink() for p in repo.parents):
        raise ValueError("memory cannot be nested inside another Git checkout")
    return repo


def _parse_identity(data):
    marker = re.fullmatch(rb"(claudex-memory-v1 [0-9a-f]{32})\r?\n", data)
    if not marker:
        raise ValueError("unsupported memory repository marker")
    return marker[1].decode("ascii")


def _identity(repo, rev="HEAD"):
    return _parse_identity(git_bytes(repo, "show", f"{rev}:{MARKER}"))


def require_memory(repo):
    repo = _separate(repo)
    gitdir = repo / ".git"
    if (not gitdir.is_dir() or gitdir.is_symlink() or
            (repo / MARKER).is_symlink() or not (repo / MARKER).is_file()):
        # FU-54: a folder with no Git data most likely has not been set up yet; init refuses a file, so only
        # --repo is suggested then.
        hint = "; --repo is a file, not a folder; check --repo" if repo.is_file() else (
            "; run init to create one, or check --repo") if not gitdir.exists() else (
            # FU-48: an ordinary Git repository; init would be refused as nested, so only --repo is suggested.
            "; this folder is a Git repository but not an Agents Neuron Hands memory repository (no .claudex-memory marker); "
            "check --repo")
        raise ValueError("a standalone Agents Neuron Hands memory repository is required" + hint)
    if _parse_identity((repo / MARKER).read_bytes()) != _identity(repo):
        raise ValueError("memory repository marker changed")
    return repo


def private_dir(repo, *, create=True):
    path = Path(repo) / ".git" / "claudex"
    if path.is_symlink():
        raise ValueError("private state directory cannot be a symbolic link")
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
    return path


def _try_lock(stream):
    if os.name == "nt":
        import msvcrt
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)


@contextmanager
def lock(repo, wait=None):
    """OS releases the advisory lock if a process is interrupted. Contention waits with bounded backoff."""
    wait = LOCK_WAIT if wait is None else wait
    if type(wait) not in (int, float) or not 0 <= wait <= LOCK_WAIT_MAX:
        raise ValueError("lock wait must be between 0 and 30 seconds")
    path = private_dir(repo) / "writer.lock"
    if path.is_symlink():
        raise ValueError("invalid writer lock")
    # Unbuffered, so a refused padding write leaves nothing for close() to flush.
    with path.open("a+b", buffering=0) as stream:
        if os.name == "nt" and stream.seek(0, os.SEEK_END) == 0:
            try:
                stream.write(b"\0")
            except PermissionError:
                pass  # another writer already holds byte 0 of the still-empty file; wait for it below
        deadline, delay = time.monotonic() + wait, 0.02
        while True:
            try:
                _try_lock(stream)
                break
            except OSError as exc:
                if time.monotonic() >= deadline:
                    raise ValueError("another operation holds the memory lock; retry") from exc
            # Jittered backoff from 20 ms up to 250 ms keeps waiting writers out of lockstep.
            time.sleep(min(delay * random.uniform(0.5, 1.5), max(0.0, deadline - time.monotonic())))
            delay = min(delay * 2, 0.25)
        yield


def _branch(repo, name):
    if not isinstance(name, str) or not BRANCH.fullmatch(name):
        raise ValueError("invalid branch name")
    git(repo, "check-ref-format", f"refs/heads/{name}")
    return name


def _remote(value):
    if not isinstance(value, str) or not value or any(ord(c) < 32 for c in value):
        raise ValueError("supply an absolute local path, HTTPS or SSH Git URL")
    if os.path.isabs(value):
        path = Path(value).resolve()
        if _overlaps_product(path):
            raise ValueError("the product cannot be the memory remote")
        return str(path)
    # SCP-like SSH syntax. Pass only a simple account/host and repository path.
    if "://" not in value and re.fullmatch(r"(?:[A-Za-z0-9_][A-Za-z0-9_.-]*@)?[A-Za-z0-9][A-Za-z0-9.-]*:[A-Za-z0-9_./-]+", value):
        return value
    u = urlsplit(value)
    if (u.scheme not in ("https", "ssh") or not u.hostname or not u.path.strip("/") or
            u.password is not None or (u.scheme == "https" and u.username is not None) or
            u.query or u.fragment or not re.fullmatch(r"[A-Za-z0-9_.@:\[\]-]+", u.netloc) or
            not re.fullmatch(r"/[A-Za-z0-9_~./%-]+", u.path)):
        raise ValueError("invalid remote; keep credentials out of the URL: use an OS credential helper, an SSH agent, "
                         "or token_env (the name of an environment variable holding an HTTPS token)")
    return value


def _state(repo):
    path = private_dir(repo, create=False) / "remote.json"
    if path.is_symlink():
        raise ValueError("invalid local remote policy")
    if not path.exists():
        return None
    state = json.loads(path.read_text(encoding="utf-8"))
    remote = _remote(state["remote"])
    return _policy(remote, _branch(repo, state["branch"]), _token_env(state.get("token_env"), remote))


def _policy(remote, branch, token_env=None):
    """The stored remote policy; token_env (a variable name) only when configured."""
    return {"remote": remote, "branch": branch, **({"token_env": token_env} if token_env else {})}


def _token_report(name):
    """Whether the named variable is set now; the value itself is never returned."""
    return {"token_env": name, "token_env_set": bool(os.environ.get(name))}


def _save_remote(repo, remote, branch, token_env=None):
    directory = private_dir(repo)
    with tempfile.NamedTemporaryFile(dir=directory, mode="w", encoding="utf-8", delete=False) as f:
        json.dump(_policy(remote, branch, token_env), f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, directory / "remote.json")


def _config(data):
    from .pool import SCOPE  # pool imports this module, so the scope rule is read late.
    scopes = data.get("inbox_scopes", []) if isinstance(data, dict) else None
    if not (isinstance(scopes, list) and all(isinstance(s, str) and SCOPE.fullmatch(s) for s in scopes)
            and len(set(scopes)) == len(scopes)):
        raise ValueError("invalid private config; inbox_scopes must list distinct scopes")
    return data


def read_config(repo):
    """Private settings in .git/claudex/config.json; defaults fill missing keys and unknown keys are kept."""
    path = private_dir(repo, create=False) / "config.json"
    if path.is_symlink():
        raise ValueError("invalid private config")
    data = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=_no_constant)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("invalid private config") from exc
    return {"inbox_scopes": ["global"], **_config(data)}


def _no_constant(name):
    raise ValueError(f"invalid private config; {name} is not JSON")


def _replace(source, target, attempts=20):
    """os.replace, retried briefly while Windows reports a sharing violation (WinError 5 or 32)."""
    for attempt in range(attempts):
        try:
            return os.replace(source, target)
        except OSError as exc:
            if getattr(exc, "winerror", None) not in (5, 32) or attempt == attempts - 1:
                raise
            time.sleep(0.025 * (attempt + 1))


def write_config(repo, data):
    """Atomically replace the private settings; write back what read_config returned to keep unknown keys."""
    text = json.dumps(_config(data), ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n"
    directory = private_dir(repo)
    if (directory / "config.json").is_symlink():
        raise ValueError("invalid private config")
    fd, tmp = tempfile.mkstemp(prefix=".config-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        _replace(tmp, directory / "config.json")
    finally:
        Path(tmp).unlink(missing_ok=True)


def _log_rows(path):
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    rows = []
    for line in text.split("\n"):
        try:
            row = json.loads(line)
        except ValueError:
            continue  # an interrupted append leaves a partial line; its commit then shows as unlisted
        if isinstance(row, dict) and isinstance(row.get("commit"), str) and OID.fullmatch(row["commit"]):
            rows.append(row)
    return text, rows


def _log_path(repo, create=False):
    path = private_dir(repo, create=create) / COMMIT_LOG
    if path.is_symlink():
        raise ValueError("invalid commit log")
    return path


def commit_log(repo):
    """Agents Neuron Hands' private commit log (design 4.5): one row per commit it made or fetched from the approved remote."""
    return _log_rows(_log_path(repo))[1]


def record_commits(repo, commits, kind, **detail):
    """Append commits to the commit log before HEAD moves to them (design 4.5).

    Callers hold the writer lock. A listed commit is not added again, and a logged
    commit that never reaches HEAD is harmless: readers only look at HEAD's history."""
    if kind not in COMMIT_KINDS:
        raise ValueError("unknown commit kind")
    path = _log_path(repo, create=True)
    text, rows = _log_rows(path)
    known = {row["commit"] for row in rows}
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    lines = []
    for commit in commits:
        if not isinstance(commit, str) or not OID.fullmatch(commit):
            raise ValueError("a full Git commit ID is required")
        if commit not in known:
            known.add(commit)
            lines.append(json.dumps({"commit": commit, "kind": kind, "at": at, **detail},
                                    ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n")
    if lines:
        with path.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(("\n" if text and not text.endswith("\n") else "") + "".join(lines))
            stream.flush()
            os.fsync(stream.fileno())


def unlisted_commits(repo, rev="HEAD"):
    """Commits reachable from rev that touch the memory folders but that Agents Neuron Hands neither made nor fetched."""
    known = {row["commit"] for row in commit_log(repo)}
    data = git(repo, "log", "--full-history", "--format=%H%x00%s", rev, "--", *layout.MEMORY_DIRS, *layout.LEGACY_DIRS)
    return [{"commit": commit, "subject": subject} for commit, _, subject in
            (line.partition("\0") for line in data.splitlines() if line) if commit not in known]


def _status(repo):
    # Obtain the worktree state, branch and commit together. Git otherwise
    # can refresh its index file as a side effect of a status read.
    report = git(repo, "--no-optional-locks", "status", "--porcelain=v2", "--branch",
                 "-z", "--untracked-files=all")
    headers = {}
    clean_tree = True
    for row in report.split("\0"):
        if not row:
            continue
        if not row.startswith("# "):
            clean_tree = False
            break
        key, _, value = row[2:].partition(" ")
        headers[key] = value
    branch = headers["branch.head"]
    state = _state(repo)
    if state and state.get("token_env"):
        state = {**state, **_token_report(state["token_env"])}
    return {"version": headers["branch.oid"], "clean": clean_tree, "remote": state,
            "branch": "" if branch == "(detached)" else branch}


def _check_checkout(repo):
    if not clean(repo):
        changes = git(repo, "status", "--porcelain", "--untracked-files=normal")
        raise ValueError(f"local changes preserved; review or commit them before retrying:\n{changes}")
    if any((repo / ".git" / name).exists() for name in
           ["MERGE_HEAD", "REVERT_HEAD", "CHERRY_PICK_HEAD", "rebase-merge", "rebase-apply"]):
        raise ValueError("finish the existing Git operation first")


def _require_marker(repo, rev, branch):
    """A fetched branch without the marker is someone else's history, typically a new hosted repository's README."""
    if _run(repo, "cat-file", "-e", f"{rev}:{MARKER}", check=False).returncode:
        raise ValueError(f"the remote branch {branch} is not an Agents Neuron Hands memory pool (no {MARKER}); nothing was "
                         "changed. A new GitHub or Forgejo repository created with a README, license or .gitignore "
                         "already has this branch: use an empty repository, or another branch")


def _check_tree(repo, rev):
    # A private, explicitly trusted memory remote is still data, not executable
    # installation instructions. Reject links, submodules and Git control files.
    _identity(repo, rev)
    root = {MARKER, ".gitignore", *layout.ROOT_DOCS, *layout.GENERATED}
    for entry in git(repo, "ls-tree", "-rz", rev).split("\0"):
        if not entry:
            continue
        mode, path = entry.split("\t", 1)
        folder, nested, _ = path.partition("/")
        # The layout folders are added; memory/ and rules/ keep accepting whatever pre-M1 pools held there.
        allowed = (path in root or layout.is_topic_path(path) or
                   bool(nested) and folder in {"memory", "rules", "skills", "manifests", "adapters", "setup"})
        if (not allowed or mode.split(" ")[0] not in ("100644", "100755") or
                (path not in (MARKER, ".gitignore") and any(part.startswith(".") for part in path.split("/")))):
            raise ValueError("memory tree contains unapproved paths, links or Git control files")


def _create(repo, args, connect):
    repo = _separate(repo)
    branch = args.get("branch", "main")
    remote = _remote(args.get("remote")) if connect else None
    token_env = _token_env(args.get("token_env"), remote) if connect else None
    if connect and args.get("private_confirmed") is not True:
        raise ValueError("confirm privacy and ownership of the exact remote before connecting")
    if repo.is_dir() and any(repo.iterdir()):
        if not (repo / MARKER).exists():
            # FU-03: name the cause, an ordinary Git checkout included; init and connect only fill an empty or new folder.
            kind = "a Git repository but" if (repo / ".git").exists() else "not empty and is"
            raise ValueError(f"the target folder is {kind} not an Agents Neuron Hands memory repository; "
                             "choose an empty or new folder")
        require_memory(repo)
        state = _state(repo) if connect else None
        if connect and state is None:
            # FU-54: connect only fills an empty or new folder; this one already holds a local-only repository.
            raise ValueError("this folder already holds a memory repository that has no remote; connect only "
                             "fills an empty or new folder, so add the remote with remote-preview and remote-set")
        if connect and state != _policy(remote, branch, token_env):
            raise ValueError("existing repository has a different remote or token_env; preview a remote change")
        return {"repo": str(repo), "version": head(repo), "changed": False}
    if repo.exists() and not repo.is_dir():
        # FU-03: refuse before staging; afterwards it would read as a destination that changed during setup.
        raise ValueError("the target is a file, not a folder; choose an empty or new folder")
    if not repo.parent.is_dir():
        raise ValueError("create the parent directory first")
    if token_env:
        _token(token_env)  # fail before staging when the variable is missing
    # Never leave an incomplete init/clone in the chosen destination.
    with tempfile.TemporaryDirectory(prefix=".neuron-hands-setup-", dir=repo.parent) as stage:
        staged = Path(stage) / "memory"
        staged.mkdir(mode=0o700)
        _branch(staged, branch)
        git(staged, "init", "--quiet", "-b", branch)
        if connect:
            _check_route(staged, remote)
            git(staged, "fetch", "--no-tags", "--", remote, f"refs/heads/{branch}", token_env=token_env)
            _require_marker(staged, "FETCH_HEAD", branch)
            _check_tree(staged, "FETCH_HEAD")
            record_commits(staged, git(staged, "rev-list", "--reverse", "FETCH_HEAD").split(), "fetched")
            git(staged, "merge", "--ff-only", "FETCH_HEAD")
            _save_remote(staged, remote, branch, token_env)
        else:
            # Blobs hold the generated LF text exactly, whatever the local line ending settings.
            files = {MARKER: f"claudex-memory-v1 {uuid.uuid4().hex}\n", "MEMORY.md": layout.memory_index([]),
                     **scaffold.files()}
            tree = layout.build_tree(staged, None, files)
            commit = git(staged, "commit-tree", tree, "-m", "Initialize local experience pool")
            record_commits(staged, [commit], "init")
            git(staged, "merge", "--ff-only", commit)
        # Git records no empty folders; the layout exists on disk until entries land in it.
        for folder in (*layout.MEMORY_DIRS, "inbox"):
            (staged / folder).mkdir(exist_ok=True)
        write_config(staged, {"inbox_scopes": ["global"]})
        if repo.exists() and (not repo.is_dir() or any(repo.iterdir())):
            raise ValueError("destination changed during setup; retry with a separate directory")
        # Windows cannot atomically replace an empty directory. Move the staged
        # directory into a vacant path after checking the requested empty target.
        if repo.is_dir() and os.name == "nt":
            repo.rmdir()
        os.rename(staged, repo)
    return {"repo": str(repo), "version": head(repo), "changed": True}


def _check_route(repo, remote):
    if git(repo, "ls-remote", "--get-url", "--", remote) != remote:
        raise ValueError("Git URL rewriting changes the destination; review the effective URL first")


def _names_remote(expected, remote):
    """CORE-11: any spelling of the approved local path names it (slashes, drive letter case); URLs match exactly."""
    if expected == remote:
        return True
    if not (isinstance(expected, str) and os.path.isabs(expected) and os.path.isabs(remote)):
        return False
    return os.path.normcase(str(Path(expected).resolve())) == os.path.normcase(remote)


def _remote_head(repo, remote, branch, token_env=None):
    _check_route(repo, remote)
    lines = git(repo, "ls-remote", "--heads", "--", remote, f"refs/heads/{branch}", token_env=token_env)
    return lines.split("\t")[0] if lines else None


def _changes(repo, base, tip):
    data = git(repo, "diff", "--no-renames", "--name-only", "-z", base, tip, "--")
    return set(filter(None, data.split("\0")))


def _semantic_keys(repo, base, tip, paths):
    from .pool import parse_topic
    keys = set()
    for rev in (base, tip):
        for path in paths:
            spec = f"{rev}:{path}"
            if _run(repo, "cat-file", "-e", spec, check=False).returncode:
                continue
            for item in parse_topic(git(repo, "show", spec)):
                keys.add(("id", item["id"]))
                keys.add(("title", item["scope"], item["title"].casefold().strip()))
                keys.update(("id", link) for link in item.get("links", []))
                keys.update(("id", source) for source in item.get("derived_from", []))
                if item.get("supersedes"):
                    keys.add(("id", item["supersedes"]))
    return keys


def _topics(repo, rev):
    """(path, text) of every topic file in rev, read with one ls-tree and one cat-file call."""
    listing = git(repo, "ls-tree", "-r", "-z", rev, "--", *layout.MEMORY_DIRS, *layout.LEGACY_DIRS)
    files = [(spec.split()[2], path) for spec, path in (row.split("\t", 1) for row in listing.split("\0") if row)
             if spec.split()[0] in ("100644", "100755") and layout.is_topic_path(path)]
    data = git_bytes(repo, "cat-file", "--batch", data="".join(oid + "\n" for oid, _ in files).encode()) if files else b""
    texts, pos = [], 0
    for _, path in files:
        end = data.index(b"\n", pos)
        size = int(data[pos:end].split()[2])
        texts.append((path, data[end + 1:end + 1 + size].decode("utf-8")))
        pos = end + 2 + size
    return texts


def _index(repo, rev):
    """MEMORY.md regenerated from every topic file in rev."""
    from .pool import parse_topic
    return layout.memory_index((path, item) for path, text in _topics(repo, rev) for item in parse_topic(text))


def _merge(repo, base, current, fetched):
    """One merge commit of independent topic changes; MEMORY.md is regenerated, never merged as text."""
    left = _changes(repo, base, current) - set(layout.GENERATED)
    right = _changes(repo, base, fetched) - set(layout.GENERATED)
    overlap = left & right
    if overlap:
        raise ValueError(
            f"topic conflict; working tree unchanged. base={base} local={current} remote={fetched}; "
            f"paths={sorted(overlap)}; compare both git diffs and resolve before retry")
    # Only independent topical memories qualify for automatic merge.
    # Other repo-wide changes (policy, manifest, adapters) require review.
    if not all(layout.is_topic_path(p) for p in left | right):
        raise ValueError(f"cross-topic merge needs review; base={base} local={current} remote={fetched}")
    if _semantic_keys(repo, base, current, left) & _semantic_keys(repo, base, fetched, right):
        raise ValueError(f"related entries require review; base={base} local={current} remote={fetched}")
    # Rename detection could move one side's new topic into a folder the other side renamed.
    proc = _run(repo, "-c", "merge.renames=false", "merge-tree", "--write-tree", "-z", "--name-only",
                "--no-messages", "--merge-base=" + base, current, fetched, check=False)
    names = proc.stdout.decode("utf-8").split("\0")
    if proc.returncode not in (0, 1) or set(filter(None, names[1:])) - {"MEMORY.md"}:
        raise ValueError(f"merge conflict needs review; base={base} local={current} remote={fetched}")
    tree = layout.build_tree(repo, names[0], {"MEMORY.md": _index(repo, names[0])})
    return git(repo, "commit-tree", tree, "-p", current, "-p", fetched, "-m", "Merge remote memory " + fetched)


def _sync(repo, args):
    _check_checkout(repo)
    state = _state(repo)
    current = head(repo)
    if not state:
        if args.get("push"):
            raise ValueError("no approved remote; local commits retained")
        return {"status": "local-only", "version": current}
    remote, branch, token_env = state["remote"], state["branch"], state.get("token_env")
    if git(repo, "symbolic-ref", "-q", "HEAD") != f"refs/heads/{branch}":
        raise ValueError("switch to the approved local branch before synchronizing")
    push = args.get("push", False)
    if not isinstance(push, bool) or (push and not _names_remote(args.get("expected_remote"), remote)):
        raise ValueError("a push requires the exact approved remote as expected_remote")
    advertised = _remote_head(repo, remote, branch, token_env)
    if advertised:
        git(repo, "fetch", "--no-tags", "--", remote, f"refs/heads/{branch}", token_env=token_env)
        fetched = git(repo, "rev-parse", "--verify", "FETCH_HEAD^{commit}")
        _require_marker(repo, fetched, branch)
        _check_tree(repo, fetched)
        if _identity(repo, fetched) != _identity(repo):
            raise ValueError("different memory identity; local and remote commits preserved")
        base = git(repo, "merge-base", current, fetched)
        incoming = git(repo, "rev-list", "--reverse", fetched, "^" + current).split()
        if current == base:
            record_commits(repo, incoming, "fetched")
            git(repo, "merge", "--ff-only", fetched)
        elif fetched != base:
            # Plumbing only: a refused merge leaves HEAD, the index and the working tree as they were.
            merged = _merge(repo, base, current, fetched)
            record_commits(repo, incoming, "fetched")
            record_commits(repo, [merged], "sync-merge")
            git(repo, "merge", "--ff-only", merged)
    local = head(repo)
    if push and not advertised and git(repo, "ls-remote", "--refs", "--", remote, token_env=token_env):
        raise ValueError("remote contains other refs but no approved branch; inspect the destination")
    if push and advertised != local:
        # Changes later removed from HEAD still travel in Git history. Inspect all
        # outgoing trees before publishing the first commit or a batch of updates.
        outgoing = git(repo, "rev-list", local, *(["^" + advertised] if advertised else []))
        for version in outgoing.splitlines():
            _check_tree(repo, version)
        # An explicit pushurl keeps pushInsteadOf aliases from silently routing
        # the approved fetch URL to a second write destination.
        probe = "neuron-hands-" + uuid.uuid4().hex
        update = _run(repo, "-c", f"remote.{probe}.url={remote}",
                      "-c", f"remote.{probe}.pushurl={remote}",
                      "push", "--porcelain", "--", probe, f"HEAD:refs/heads/{branch}", check=False,
                      token_env=token_env, token_url=remote)
        if update.returncode:
            raise ValueError(f"git push failed ({update.returncode}); local commits retained")
    actual = _remote_head(repo, remote, branch, token_env)
    if push and actual != local:
        raise ValueError("the remote no longer points at the local commit; fetch and review")
    return {"status": "synchronized" if actual == local else "local-ahead",
            "version": local, "remote_version": actual}


def _push_path(repo, create=True):
    path = private_dir(repo, create=create) / PUSH_DUE
    if path.is_symlink():
        raise ValueError("invalid push marker")
    return path


def push_marker(repo):
    """The push-due marker {head, at, attempts, next_at, error}, or None; a damaged marker reads as due now."""
    path = _push_path(repo, create=False)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = None
    return data if isinstance(data, dict) else {"head": None, "at": None, "attempts": 0}


def _write_marker(repo, data):
    directory = private_dir(repo)
    with tempfile.NamedTemporaryFile(dir=directory, mode="w", encoding="utf-8", delete=False) as f:
        json.dump(data, f, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, directory / PUSH_DUE)


def queue_push(repo):
    """Mark HEAD as due for the background push; returns "queued", or None with no approved remote.

    Callers hold the writer lock, so push_due (which takes it too) never clears a marker for a commit it did not
    push. Only a file is written here: the push itself never runs inside a caller's lock (it would deadlock and
    block on the network)."""
    try:
        if _state(repo) is None:
            return None
    except (OSError, ValueError, KeyError, TypeError):
        pass  # a damaged remote policy still queues; push_due reports remote-policy
    marker = push_marker(repo) or {}
    at = marker.get("at") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _write_marker(repo, {**marker, "head": head(repo), "at": at,
                         "attempts": marker.get("attempts") if type(marker.get("attempts")) is int else 0})
    return "queued"


def _push_code(message):
    """A text-free code for a failed background push; Git and remote text never leaves this function."""
    for prefix, code in (("topic conflict", "merge-conflict"), ("cross-topic merge", "merge-conflict"),
                         ("related entries require review", "merge-conflict"), ("merge conflict", "merge-conflict"),
                         ("different memory identity", "identity"), ("remote contains other refs", "remote-refs"),
                         ("the remote branch", "remote-refs"), ("memory tree contains", "unapproved-paths"),
                         ("Git URL rewriting", "remote-policy"),
                         ("switch to the approved local branch", "branch"), ("local changes preserved", "local-changes"),
                         ("finish the existing Git operation", "local-changes"), ("git push failed", "push-failed"),
                         ("the remote no longer points", "remote-moved"),
                         # token_env names a variable that is missing or empty: retried, as the next process (after
                         # the owner sets it and restarts the Claude app) can read it.
                         ("環境變數", "token-env")):
        if message.startswith(prefix):
            return code
    return "offline"


def _push_locked(repo, now, force):
    marker = push_marker(repo)
    if marker is None:
        return {"status": "none", "version": head(repo)}
    if not force and marker.get("error") in PUSH_HELD:
        return {"status": "held", "code": marker["error"], "since": marker.get("at")}
    if not force and isinstance(marker.get("next_at"), (int, float)) and marker["next_at"] > now:
        return {"status": "waiting", "code": marker.get("error"), "next_at": marker["next_at"]}
    try:
        state = _state(repo)
    except (OSError, ValueError, KeyError, TypeError):
        state, code = None, "remote-policy"
    else:
        code = None
        if state is None:
            # The remote was removed after the commit: nothing to push to, and local commits stay as they are.
            _push_path(repo).unlink(missing_ok=True)
            return {"status": "local-only", "version": head(repo)}
    if code is None:
        try:
            result = _sync(repo, {"push": True, "expected_remote": state["remote"]})
        except ValueError as exc:
            code = _push_code(str(exc))
        else:
            _push_path(repo).unlink(missing_ok=True)
            return {"status": "synchronized", "version": result["version"]}
    attempts = (marker.get("attempts") if type(marker.get("attempts")) is int else 0) + 1
    held = code in PUSH_HELD
    data = {**marker, "attempts": attempts, "error": code,
            "last_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
            "next_at": None if held else now + PUSH_BACKOFF[min(attempts, len(PUSH_BACKOFF)) - 1]}
    _write_marker(repo, data)
    return {"status": "held" if held else "queued", "code": code, "attempts": attempts, "next_at": data["next_at"],
            "since": marker.get("at")}


def push_due(repo, now=None, wait=LOCK_WAIT, force=False):
    """Owner decision E: push the commits a push-due marker names to the approved remote, under the writer lock.

    Success clears the marker. A failure keeps the marker (and every local commit) with attempts, next_at and a
    text-free code; a merge refusal and the other PUSH_HELD codes are not retried until the owner resolves them or
    force is given. With no approved remote the marker is cleared as local-only. Statuses: none, synchronized,
    local-only, queued (retry later), waiting (not due yet), held or busy (another writer holds the lock)."""
    repo = require_memory(Path(repo))
    now = time.time() if now is None else now
    try:
        with lock(repo, wait):
            return _push_locked(repo, now, force)
    except ValueError as exc:
        if str(exc).startswith("another operation holds the memory lock"):
            return {"status": "busy"}
        raise


def _review_revert(repo, version):
    if not isinstance(version, str) or not OID.fullmatch(version):
        raise ValueError("a full Git commit ID is required")
    _check_checkout(repo)
    current = head(repo)
    if git(repo, "rev-parse", "--verify", version + "^{commit}") != version:
        raise ValueError("version is not a commit")
    if git(repo, "merge-base", current, version) != version:
        raise ValueError("select a reviewed ancestor of this memory history")
    _check_tree(repo, version)
    if _identity(repo, version) != _identity(repo):
        raise ValueError("memory identity differs")
    diff = git(repo, "diff", "--no-ext-diff", "--no-textconv", "--binary", current, version, "--")
    review = hashlib.sha256((current + version + diff).encode()).hexdigest()
    return {"expected_head": current, "version": version, "diff": diff, "review": review}


def dispatch(action, repo, context, args):
    if action not in ACTIONS:
        raise ValueError("unknown repository action")
    if context.get("actor", "owner") != "owner":
        raise ValueError("this action requires the owner CLI")
    if action in {"init", "connect"}:
        return _create(repo, args, action == "connect")
    repo = require_memory(repo)
    if action == "sync-due":
        # The background push takes the writer lock itself; it pushes only to the stored remote.
        if args:
            raise ValueError("sync-due takes no arguments")
        return push_due(repo)
    with nullcontext() if action == "status" and context.get("read_only") else lock(repo):
        if action == "status":
            return _status(repo)
        if action == "health":
            _check_checkout(repo)
            # Real read and write in the same private filesystem as the inbox.
            with tempfile.TemporaryFile(dir=private_dir(repo)) as probe:
                probe.write(b"neuron-hands-health")
                probe.seek(0)
                if probe.read() != b"neuron-hands-health":
                    raise ValueError("private candidate storage failed read after write")
            report = {"status": "healthy", "version": head(repo), "read": "passed",
                      "private_write": "passed", "remote_check": "not requested"}
            git(repo, "show", "HEAD:MEMORY.md")
            if args.get("remote"):
                state = _state(repo)
                if not state:
                    raise ValueError("no approved remote to check")
                report["remote_version"] = _remote_head(repo, state["remote"], state["branch"],
                                                        state.get("token_env"))
                if report["remote_version"] != report["version"]:
                    raise ValueError("local and remote commits differ; review sync status")
                report["remote_check"] = "matching commit"
            return report
        if action.startswith("remote-"):
            remote = _remote(args.get("remote"))
            branch = _branch(repo, args.get("branch", "main"))
            old = _state(repo)
            # token_env: a name sets it, null clears it; left out, it is kept only for the same remote, so a token
            # never follows a change to another host.
            token_env = args["token_env"] if "token_env" in args else (
                old.get("token_env") if old and old["remote"] == remote else None)
            token_env = _token_env(token_env, remote)
            preview = {"expected_head": head(repo), "expected_old": old["remote"] if old else None,
                       "remote": remote, "branch": branch, "token_env": token_env,
                       **(_token_report(token_env) if token_env else {})}
            if action == "remote-preview":
                return preview
            if (args.get("private_confirmed") is not True or "expected_old" not in args or
                    any(args.get(k) != preview[k] for k in ("expected_head", "expected_old")) or
                    # A kept token_env must be the one the owner saw: send the preview's token_env back.
                    (token_env and "token_env" not in args)):
                raise ValueError("review the current remote preview and confirm private access")
            _save_remote(repo, remote, branch, token_env)
            return {**preview, "changed": old != _policy(remote, branch, token_env)}
        if action == "sync":
            result = _sync(repo, args)
            if args.get("push") and result["status"] == "synchronized":
                _push_path(repo).unlink(missing_ok=True)  # a manual push also settles a due background push
            return result
        reviewed = _review_revert(repo, args.get("version"))
        if action == "revert-preview":
            return reviewed
        if any(args.get(k) != reviewed[k] for k in ("review", "expected_head")):
            raise ValueError("stale revert preview; review the current diff")
        if not reviewed["diff"]:
            return {"version": head(repo), "changed": False}
        # Make a new commit whose complete tree matches the selected snapshot.
        # The subsequent fast-forward uses Git's working tree/index safety checks.
        commit = git(repo, "commit-tree", reviewed["version"] + "^{tree}",
                     "-p", reviewed["expected_head"], "-m", "Restore memory snapshot " + reviewed["version"])
        record_commits(repo, [commit], "revert", **({"channel": context["channel"]} if context.get("channel") else {}))
        git(repo, "merge", "--ff-only", commit)
        return {"version": head(repo), "changed": True, **({"push": "queued"} if queue_push(repo) else {})}
