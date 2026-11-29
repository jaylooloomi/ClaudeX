"""The single background worker: claims spooled hook events, gates and distills windows, submits candidates."""
import json
import os
from pathlib import Path
import subprocess

from . import pool


# Design 3.6: everything else (CLAUDECODE, CLAUDE_CODE_*, ANTHROPIC_BASE_URL, unrelated tokens) stays behind.
KEEP = ("SystemRoot", "windir", "ComSpec", "PATH", "PATHEXT", "TEMP", "TMP", "USERPROFILE", "HOMEDRIVE", "HOMEPATH",
        "APPDATA", "LOCALAPPDATA", "ProgramData", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "OS",
        "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY")
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200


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
        exe = Path(config["runtime"]) / "Scripts" / "pythonw.exe"
        subprocess.Popen([str(exe), "-I", "-X", "utf8", "-m", "claudex.worker", "--config", str(config_path)],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=state,
                         env=environment(), creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP, close_fds=True)
        return True
    except (OSError, ValueError):
        return False
