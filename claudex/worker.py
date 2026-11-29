"""The single background worker: claims spooled hook events, gates and distills windows, submits candidates."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from . import cli, pool, repository


# Design 3.6: everything else (CLAUDECODE, CLAUDE_CODE_*, ANTHROPIC_BASE_URL, unrelated tokens) stays behind.
KEEP = ("SystemRoot", "windir", "ComSpec", "PATH", "PATHEXT", "TEMP", "TMP", "USERPROFILE", "HOMEDRIVE", "HOMEPATH",
        "APPDATA", "LOCALAPPDATA", "ProgramData", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "OS",
        "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY")
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
STUCK = 15 * 60
RETRY_WAIT = 2.0
BUSY = {5, 32}
BACKOFF = (60, 300, 1800, 7200, 43200)
SUBMIT_ATTEMPTS = 6
SUBMIT_SPAN = 48 * 3600
RETRYABLE = ("another operation holds the memory lock", "Git unavailable or timed out")
UNAVAILABLE = "a standalone ClaudeX memory repository is required"
KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}\Z")


def environment(source=None):
    """The worker's allowlisted environment plus CLAUDEX_WORKER=1, matching Windows names case-insensitively."""
    upper = {k.upper(): v for k, v in (os.environ if source is None else source).items()}
    env = {name: upper[name.upper()] for name in KEEP if name.upper() in upper}
    env["CLAUDEX_WORKER"] = "1"
    return env


def load(config_path):
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    pool.require(isinstance(config, dict) and all(isinstance(config.get(k), str) for k in ("repo", "state", "runtime")),
                 "invalid hooks config")
    return config


def spawn(config_path):
    """Start the detached, windowless worker from the runtime's pythonw.exe; False when it cannot start."""
    try:
        config = load(config_path)
        state = Path(config["state"])
        state.mkdir(parents=True, exist_ok=True)
        if running(state):
            return False
        exe = Path(config["runtime"]) / "Scripts" / "pythonw.exe"
        subprocess.Popen([str(exe), "-I", "-X", "utf8", "-m", "claudex.worker", "--config", str(config_path)],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=state,
                         env=environment(), creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP, close_fds=True)
        return True
    except (OSError, ValueError):
        return False


def _try_lock(stream):
    if os.name == "nt":
        import msvcrt
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(stream):
    if os.name == "nt":
        import msvcrt
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(stream, fcntl.LOCK_UN)


def _retry(action, wait=RETRY_WAIT):
    """Repeat a rename or replace while Windows reports WinError 5 or 32, until the caller's deadline."""
    deadline = time.monotonic() + wait
    while True:
        try:
            return action()
        except OSError as exc:
            if getattr(exc, "winerror", None) not in BUSY or time.monotonic() >= deadline:
                raise
            time.sleep(0.05)


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".claudex-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(pool.canonical(data) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        _retry(lambda: os.replace(tmp, path))
    finally:
        Path(tmp).unlink(missing_ok=True)


def _read(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


@contextmanager
def singleton(state, now=time.time):
    """Yield True while this process holds worker.lock (and worker.json names it), False when another worker does."""
    state = Path(state)
    state.mkdir(parents=True, exist_ok=True)
    with open(state / "worker.lock", "a+b") as stream:
        if os.name == "nt" and stream.seek(0, os.SEEK_END) == 0:
            stream.write(b"\0")
            stream.flush()
        try:
            _try_lock(stream)
        except OSError:
            mine = False
        else:
            mine = True
        if not mine:
            yield False
            return
        try:
            _write(state / "worker.json", {"pid": os.getpid(), "started": now()})
            yield True
        finally:
            (state / "worker.json").unlink(missing_ok=True)
            _unlock(stream)


def running(state):
    path = Path(state) / "worker.lock"
    if not path.is_file():
        return False
    with open(path, "a+b") as stream:
        try:
            _try_lock(stream)
        except OSError:
            return True
        _unlock(stream)
    return False


def status(config, now=None):
    """Text-free worker state for hook-status: idle, running, or worker-stuck after 15 minutes holding the lock."""
    state, now = Path(config["state"]), time.time() if now is None else now
    report = {"worker": "idle"}
    if running(state):
        started = (_read(state / "worker.json") or {}).get("started", now)
        report["worker"] = "worker-stuck" if now - started > STUCK else "running"
    return report


def _key(key):
    pool.require(isinstance(key, str) and KEY.fullmatch(key), "invalid session key")
    return key


def claim(state, key, wait=RETRY_WAIT):
    """Take a session's spool folder by renaming it into work/; None when it is gone or stays busy."""
    source, target = Path(state) / "spool" / _key(key), Path(state) / "work" / f"{key}.{os.getpid()}"
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        _retry(lambda: os.rename(source, target), wait)
    except FileNotFoundError:
        return None
    except OSError as exc:
        if getattr(exc, "winerror", None) in BUSY:
            return None
        raise
    return target


def release(state, key, work, keep=()):
    """Return the event files named in keep to the session's spool folder; delete the processed ones."""
    spool = Path(state) / "spool" / _key(key)
    for path in Path(work).iterdir():
        if path.name in keep:
            spool.mkdir(parents=True, exist_ok=True)
            _retry(lambda: os.replace(path, spool / path.name))
        else:
            _retry(lambda: path.unlink(missing_ok=True))
    _retry(lambda: Path(work).rmdir())


def ledger(state, fingerprint, value, now):
    """Advance a correction's ledger row (queued, candidate:<event_id>, none, gate-rejected, failed); no text."""
    path = Path(state) / "ledger" / f"{_key(fingerprint)}.json"
    _write(path, dict(_read(path, {}), status=value, updated=now))


def _outbox(config):
    return repository.private_dir(Path(config["repo"]), create=False) / "hooks" / "outbox"


def hook_context(scope):
    return {"actor": "host", "channel": "claude-code-hook", "scopes": [scope], "read_only": False, "revisions": {},
            "lock_wait": 30}


def enqueue(config, args, scope, now, ledger=None):
    """Write the propose arguments to <pool>/.git/claudex/hooks/outbox/<event_id>.json before any submission."""
    path = _outbox(config) / f"{pool.label(args['event_id'], 'event_id')}.json"
    if not path.exists():
        _write(path, {"args": args, "scope": scope, "attempts": 0, "first": now, "next": now, "ledger": ledger})
    return path


def _fingerprint(args):
    return pool.digest([pool.validate(args["entry"]), args.get("intent", "candidate"), [], args.get("ambiguous", False),
                        args.get("base")])


def _dead(config, path, row, error, now, detail=None):
    letter = {"event_id": row["args"]["event_id"], "stage": "propose", "error": error, "attempts": row["attempts"],
              "at": now}
    _write(Path(config["state"]) / "dead" / f"{row['args']['event_id']}.json",
           letter | ({"detail": detail} if detail else {}))
    path.unlink(missing_ok=True)
    if row.get("ledger"):
        ledger(config["state"], row["ledger"], "failed", now)
    return "dead", error


def _again(config, path, row, now):
    attempts = row["attempts"] + 1
    if attempts >= SUBMIT_ATTEMPTS or now - row["first"] >= SUBMIT_SPAN:
        return _dead(config, path, dict(row, attempts=attempts), "retries-exhausted", now)
    _write(path, dict(row, attempts=attempts, next=now + BACKOFF[attempts - 1]))
    return "retry", None


def submit(config, path, now):
    """Design 3.8 submission of one outbox file: ("done", reply), ("retry", None), ("dead", code) or ("blocked", code).

    An existing event record is adopted only when its fingerprint and scope match; propose-stage failures
    (memory lock, Git timeout, OSError) back off 1 min, 5 min, 30 min, 2 h, 12 h, at most 6 tries or 48 hours.
    """
    row = _read(path)
    args, scope = row["args"], row["scope"]
    record = repository.private_dir(Path(config["repo"]), create=False) / "pool" / f"event-{args['event_id']}.json"
    try:
        if record.is_file():
            stored = _read(record, {})
            if stored.get("fingerprint") != _fingerprint(args) or stored.get("entry", {}).get("scope") != scope:
                return _dead(config, path, row, "event-conflict", now)
            reply = {k: stored[k] for k in ("event_id", "canonical_event", "id", "status", "version") if k in stored}
        else:
            reply = cli.dispatch("propose", Path(config["repo"]), hook_context(scope), args)
    except ValueError as exc:
        if str(exc).startswith(UNAVAILABLE):
            return "blocked", "pool-unavailable"
        if not str(exc).startswith(RETRYABLE):
            return _dead(config, path, row, "validation", now, str(exc))
        return _again(config, path, row, now)
    except OSError:
        return _again(config, path, row, now)
    path.unlink(missing_ok=True)
    if row.get("ledger"):
        ledger(config["state"], row["ledger"], "candidate:" + args["event_id"], now)
    return "done", reply


def replay(config, now):
    """Submit every due outbox file without calling the model; stop at a blocked pool."""
    results = []
    folder = _outbox(config)
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        row = _read(path)
        if row and row["next"] <= now:
            results.append(submit(config, path, now))
            if results[-1][0] == "blocked":
                break
    return results


def next_outbox(config):
    folder = _outbox(config)
    times = [(_read(p) or {}).get("next") for p in folder.glob("*.json")] if folder.is_dir() else []
    return min((t for t in times if isinstance(t, (int, float))), default=None)
