"""Claude Code hook events for ClaudeX (design 3.1-3.5).

Hooks only record pointers. They never call a model, always exit 0 and never answer with
decision, continue or exit code 2. Only UserPromptSubmit and SessionStart may print; Stop,
PreCompact and SessionEnd stay silent. A folder outside the allowlist ends at once, unrecorded.
"""
import json
import os
import sys
import threading
import time

LIMIT = 1024 * 1024
GUARDS = ("CLAUDEX_WORKER", "CLAUDEX_DISTILLER")
SPEAKERS = frozenset({"UserPromptSubmit", "SessionStart"})
# Each watchdog ends its event before Claude Code's own timeout (design 3.3).
WATCHDOG = {"UserPromptSubmit": 2.5, "Stop": 10.0, "PreCompact": 5.0, "SessionEnd": 3.0, "SessionStart": 8.0}
KINDS = {dict: "object", list: "array", str: "string", bool: "boolean", int: "number", float: "number",
         type(None): "null"}
HANDLERS = {}
_OUT = threading.RLock()
_exit = os._exit


def _key(text):
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _within(path, root):
    """Design 3.2: the real path is the root or lies below it; a shared string prefix is not enough."""
    try:
        if not (os.path.isabs(path) and os.path.isabs(root)):
            return False
        path, root = (os.path.normcase(os.path.realpath(p)) for p in (path, root))
        return path == root or os.path.commonpath([path, root]) == root
    except (OSError, TypeError, ValueError):
        return False


def _spares(environ):
    home = environ.get("USERPROFILE") or environ.get("HOME") or os.path.expanduser("~")
    return os.path.join(home, ".claude", "spares")


def _project(data, environ):
    """CLAUDE_PROJECT_DIR names the project unless it is a spare session folder; then the stdin cwd does."""
    folder = environ.get("CLAUDE_PROJECT_DIR")
    if folder and not _within(folder, _spares(environ)):
        return folder
    return data.get("cwd") if isinstance(data.get("cwd"), str) else None


def _allowed(config, folder):
    """The most specific allowlist entry whose root holds the folder, or None."""
    entries = [e for e in config["allowlist"] if folder and _within(folder, e["root"])]
    return max(entries, key=lambda e: len(os.path.realpath(e["root"])), default=None)


def _config(path):
    with open(path, encoding="utf-8") as stream:
        config = json.load(stream)
    entries = config.get("allowlist") if isinstance(config, dict) else None
    if (not isinstance(entries, list) or config.get("mode") not in ("probe", "capture")
            or not all(isinstance(e, dict) and isinstance(e.get("root"), str) and isinstance(e.get("scope"), str)
                       for e in entries)):
        raise ValueError("invalid hook configuration")
    return config


def _options(argv):
    opts, items = {}, list(argv)
    while items:
        flag = items.pop(0)
        if flag not in ("--config", "--event") or not items:
            return None
        opts[flag[2:]] = items.pop(0)
    return opts if "config" in opts and opts.get("event") in WATCHDOG else None


class _Run:
    """One hook call. Its records hold hashes, codes and timings, never prompt or transcript text."""

    def __init__(self, event, config_path, environ):
        self.event, self.config_path, self.environ = event, config_path, environ
        self.started = time.monotonic()
        self.deadline = self.started + WATCHDOG[event]
        self.config = self.log_dir = self.state = self.error = None
        self.record = {"event": event, "run": os.urandom(4).hex()}
        self.codes, self.events, self.extra, self.closed = [], [], {}, False

    def open(self, config, data):
        """The allowlist matched; from here on the call leaves a start and an end record."""
        root = config.get("state_dir") or os.path.join(
            self.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "claudex", "hooks")
        self.config, self.log_dir = config, config.get("log_dir") or os.path.join(root, "log")
        ids = {"session": data.get("session_id"), "prompt": data.get("prompt_id")}
        self.record.update(mode=config["mode"], **{k: _key(v) if isinstance(v, str) else None for k, v in ids.items()})
        self.log(phase="start")
        if config["mode"] == "capture":
            self.state = os.path.join(root, _key(os.path.normcase(os.path.realpath(config["repo"]))))

    def log(self, **fields):
        if not self.log_dir:
            return
        now = time.gmtime()
        line = json.dumps({"t": time.strftime("%Y-%m-%dT%H:%M:%SZ", now), **self.record, **fields},
                          ensure_ascii=True, sort_keys=True, separators=(",", ":"))
        try:
            os.makedirs(self.log_dir, exist_ok=True)
            with open(os.path.join(self.log_dir, time.strftime("hook-%Y%m.jsonl", now)), "ab") as stream:
                stream.write(line.encode("ascii") + b"\n")
        except OSError:
            pass

    def close(self, status):
        """Exactly one end record, from the main thread or the watchdog, whichever comes first."""
        with _OUT:
            if not self.closed:
                self.closed = True
                self.log(phase="end", status=status, error=self.error, codes=self.codes, events=self.events,
                         ms=round((time.monotonic() - self.started) * 1000), **self.extra)

    def probe(self, data):
        """Probe mode (design 4.4): field names, value classes and timing only; the pool is not touched."""
        folder = self.environ.get("CLAUDE_PROJECT_DIR")
        place = ("absent" if not folder else "spares" if _within(folder, _spares(self.environ))
                 else "allowed" if _allowed(self.config, folder) else "outside")
        self.extra = {"fields": {k: KINDS.get(type(v), "other") for k, v in data.items()},
                      "env": {"CLAUDE_PROJECT_DIR": place, "CLAUDECODE": "CLAUDECODE" in self.environ}}


def _timeout(run):
    """Watchdog: leave a timeout record before Claude Code's limit, then end the process with 0."""
    with _OUT:
        run.close("timeout")
        _exit(0)


def _emit(stdout, text):
    with _OUT:
        stdout.write(text.encode("utf-8"))
        stdout.flush()


def _handle(run, stdin):
    """(text, after_output) for one event. Outside the allowlist nothing more is read or recorded."""
    config = _config(run.config_path)
    raw = stdin.read(LIMIT + 1)
    try:
        data = json.loads(raw.decode("utf-8")) if len(raw) <= LIMIT else None
    except ValueError:
        data = None
    payload = data if isinstance(data, dict) else {}
    entry = _allowed(config, _project(payload, run.environ))
    if entry is None:
        return None
    run.open(config, payload)
    if not isinstance(data, dict):
        run.error = "stdin-too-large" if len(raw) > LIMIT else "stdin-invalid"
    elif config["mode"] == "probe":
        run.probe(data)
    elif run.event in HANDLERS:
        return HANDLERS[run.event](run, entry, data)
    return None


def main(argv=None, stdin=None, stdout=None, environ=None):
    """Hook entry point: every path returns 0, and only UserPromptSubmit and SessionStart print."""
    environ = os.environ if environ is None else environ
    opts = _options(sys.argv[1:] if argv is None else argv)
    if opts is None or any(environ.get(name) for name in GUARDS):
        return 0
    run = _Run(opts["event"], opts["config"], environ)
    timer = threading.Timer(WATCHDOG[run.event], _timeout, (run,))
    timer.daemon = True
    timer.start()
    try:
        text, after = _handle(run, sys.stdin.buffer if stdin is None else stdin) or (None, None)
        if text and run.event in SPEAKERS:
            _emit(sys.stdout.buffer if stdout is None else stdout, text)
        if after:
            after()
    except BaseException as exc:
        run.error = run.error or type(exc).__name__
    finally:
        timer.cancel()
        run.close("error" if run.error else "ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
