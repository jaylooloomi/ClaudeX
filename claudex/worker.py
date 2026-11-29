"""The single background worker: claims spooled hook events, gates and distills windows, submits candidates."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from . import pool


# Design 3.6: everything else (CLAUDECODE, CLAUDE_CODE_*, ANTHROPIC_BASE_URL, unrelated tokens) stays behind.
KEEP = ("SystemRoot", "windir", "ComSpec", "PATH", "PATHEXT", "TEMP", "TMP", "USERPROFILE", "HOMEDRIVE", "HOMEPATH",
        "APPDATA", "LOCALAPPDATA", "ProgramData", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "OS",
        "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY")
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200
STUCK = 15 * 60
RETRY_WAIT = 2.0
BUSY = {5, 32}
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
