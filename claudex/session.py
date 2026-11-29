"""Per-call project resolution and the allowlist rule shared by hooks, the worker and MCP (design 3.2, 3.10)."""
import os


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


def scopes(entry):
    """An allowlisted project reads global plus its own project scope."""
    return ["global", entry["scope"]]
