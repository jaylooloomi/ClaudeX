"""Per-call project resolution and the allowlist rule shared by hooks and the worker (design 3.2, 3.10).
Hooks and the worker act only inside the allowlist; the hook's auto-recall reads global in every folder (decision F)."""
import json
import os
from pathlib import Path

# Windows venv launchers start the real interpreter as their child; the ancestor walk passes through them.
REDIRECTORS = frozenset({"python.exe", "pythonw.exe"})
MAX_HOPS = 8
MAX_RECORD = 64 * 1024


def _real(path):
    """normcase(realpath(path)) for an absolute path; None for anything else."""
    if isinstance(path, os.PathLike):
        path = os.fspath(path)
    if not isinstance(path, str) or "\0" in path or not os.path.isabs(path):
        return None
    try:
        return os.path.normcase(os.path.realpath(path))
    except (OSError, ValueError):
        return None


def print_run(entrypoint):
    """Design 3.6: a non-interactive print or SDK run (claude -p, --print, the Agent SDKs), whose Claude Code
    entrypoint is sdk-cli, sdk-ts or sdk-py. The Code tab (claude-desktop) and the interactive CLI (cli) are not."""
    return isinstance(entrypoint, str) and entrypoint.startswith("sdk-")


def within(path, root):
    """Design 3.2: equal real paths, or a common path equal to the root. A string prefix never counts."""
    path, root = _real(path), _real(root)
    if path is None or root is None:
        return False
    try:
        return path == root or os.path.commonpath([path, root]) == root
    except ValueError:  # paths on different drives
        return False


def allowed(path, allowlist):
    """The allowlist entry whose root holds path, the deepest root first; None outside every root."""
    hits = [entry for entry in allowlist if within(path, entry["root"])]
    return max(hits, key=lambda entry: len(_real(entry["root"])), default=None)


def spares_dir(home=None, environ=None):
    """~/.claude/spares: Claude Code's spare session folders. A project there is unresolved (design 3.3, 3.10).

    Without home, the home folder comes from USERPROFILE or HOME in environ (default os.environ)."""
    if home is None:
        environ = os.environ if environ is None else environ
        home = environ.get("USERPROFILE") or environ.get("HOME") or os.path.expanduser("~")
    return os.path.join(os.fspath(home), ".claude", "spares")


def scopes(entry):
    """An allowlisted project reads global plus its own project scope."""
    return ["global", entry["scope"]]


def _records(folder):
    """Claude Code session records, folder/*.json. The adjacent .key files are never opened."""
    rows = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return rows
    for name in names:
        path = os.path.join(folder, name)
        if not name.endswith(".json") or os.path.islink(path) or not os.path.isfile(path):
            continue
        try:
            with open(path, "rb") as stream:
                data = stream.read(MAX_RECORD + 1)
            row = json.loads(data) if len(data) <= MAX_RECORD else None
        except (OSError, ValueError):
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _single(rows):
    """The one real working directory every matching record agrees on, else None."""
    found = {_real(row.get("cwd")) for row in rows}
    return found.pop() if len(found) == 1 and None not in found else None


def _processes():
    """Toolhelp32 snapshot as a lookup: pid -> (parent PID, executable name, creation FILETIME or None)."""
    if os.name != "nt":
        return lambda pid: None
    import ctypes
    from ctypes import wintypes

    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", wintypes.WCHAR * 260)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    kernel.Process32FirstW.argtypes = kernel.Process32NextW.argtypes = (wintypes.HANDLE, ctypes.POINTER(Entry))
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.GetProcessTimes.argtypes = (wintypes.HANDLE, *[ctypes.POINTER(wintypes.FILETIME)] * 4)
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    table, entry = {}, Entry(dwSize=ctypes.sizeof(Entry))
    snapshot = kernel.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if snapshot and snapshot != wintypes.HANDLE(-1).value:
        try:
            more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
            while more:
                table[entry.th32ProcessID] = (entry.th32ParentProcessID, entry.szExeFile)
                more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
        finally:
            kernel.CloseHandle(snapshot)

    def created(pid):
        process = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not process:
            return None
        try:
            times = [wintypes.FILETIME() for _ in range(4)]
            ok = kernel.GetProcessTimes(process, *map(ctypes.byref, times))
            return times[0].dwHighDateTime << 32 | times[0].dwLowDateTime if ok else None
        finally:
            kernel.CloseHandle(process)

    def lookup(pid):
        return (*table[pid], created(pid)) if pid in table else None
    return lookup


def _ancestor(rows, lookup, pid):
    """The working directory of the host found by _owner, or None."""
    matches = _owner(rows, lookup, pid)
    return _single(matches) if matches else None


def _owner(rows, lookup, pid):
    """Walk up from pid's parent, at most MAX_HOPS hops, to the first ancestor owning a record whose
    procStart equals its creation time, and return its records; python.exe/pythonw.exe redirectors never match, and
    ancestors with no matching record (a shell, node) are passed, so a record left by an exited process never
    matches."""
    seen, child = {pid}, lookup(pid)
    while child is not None and len(seen) <= MAX_HOPS:
        parent_pid, _, born = child
        parent = None if parent_pid in seen else lookup(parent_pid)
        # A parent created after its child holds a reused PID: the real parent has exited.
        if parent is None or parent[2] is None or born is None or parent[2] > born:
            return []
        matches = [] if parent[1].lower() in REDIRECTORS else [
            row for row in rows if row.get("pid") == parent_pid and row.get("procStart") == str(parent[2])]
        if matches:
            return matches
        seen.add(parent_pid)
        child = parent
    return []


def current_id(env=None, *, sessions=None, processes=None, pid=None, home=None):
    """This process's Claude Code session ID: CLAUDE_CODE_SESSION_ID, else the sessionId of the host record the
    ancestor walk finds when every matching record agrees on it; None otherwise. There is no fallback to another
    session (owner decision E: owner.decide applies only choices typed in this session)."""
    env = os.environ if env is None else env
    sid = env.get("CLAUDE_CODE_SESSION_ID")
    if isinstance(sid, str) and sid:
        return sid
    home = Path.home() if home is None else Path(home)
    rows = _records(home / ".claude" / "sessions" if sessions is None else sessions)
    found = {row.get("sessionId") for row in _owner(rows, processes or _processes(), os.getpid() if pid is None else pid)}
    found = found.pop() if len(found) == 1 else None
    return found if isinstance(found, str) and found else None


def project_dir(env=None, *, sessions=None, processes=None, pid=None, home=None):
    """Resolve the current project for one call (design 3.10); call it again on every call.

    Returns (path, step). path is normcase(realpath()) of the project, or None when unresolved; step names
    the source that decided: "session" (CLAUDE_CODE_SESSION_ID matched a record's sessionId), "ancestor"
    (the Toolhelp32 walk found the host's record) or "project-dir" (CLAUDE_PROJECT_DIR); None when no
    source applied. A path under ~/.claude/spares is unresolved: answer "not enabled" and ask again next call.
    """
    env = os.environ if env is None else env
    home = Path.home() if home is None else Path(home)
    rows = _records(home / ".claude" / "sessions" if sessions is None else sessions)
    sid = env.get("CLAUDE_CODE_SESSION_ID")
    path, step = sid and _single([row for row in rows if row.get("sessionId") == sid]), "session"
    if not path:
        path, step = _ancestor(rows, processes or _processes(), os.getpid() if pid is None else pid), "ancestor"
    if not path:
        path, step = _real(env.get("CLAUDE_PROJECT_DIR")), "project-dir"
    if not path:
        return None, None
    return (None if within(path, spares_dir(home)) else path), step


def visible_scopes(allowlist, env=None, **sources):
    """Scopes one call may read: global plus the allowlisted project's scope; global alone in any other folder,
    a spare or an unresolved one (owner decision D, 2026-12-06)."""
    path, _ = project_dir(env, **sources)
    entry = allowed(path, allowlist) if path else None
    return scopes(entry) if entry else ["global"]
