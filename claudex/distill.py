"""Rule gates, transcript excerpts, redaction and the isolated claude -p call for background capture."""
import json
import os

from .pool import require


MAX_LINE = 1 << 20
MAX_WINDOW = 32 << 20


def _skip(stream, pos, end):
    """Position just past the next newline in [pos, end), or None when the window ends first."""
    stream.seek(pos)
    while pos < end:
        chunk = stream.readline(min(MAX_LINE, end - pos))
        if not chunk:
            return None
        pos += len(chunk)
        if chunk.endswith(b"\n"):
            return pos
    return None


def _keep(window, seen, line, start):
    if not line.strip():
        return
    try:
        record = json.loads(line)
    except ValueError:
        record = None
    if not isinstance(record, dict):
        window["unparsable"] += 1
        return
    if isinstance(record.get("version"), str):
        window["version"] = record["version"]
    if isinstance(record.get("cwd"), str):
        window["cwds"].setdefault(record["cwd"], start)
    if (record.get("type") not in ("user", "assistant") or record.get("isSidechain")
            or record.get("isMeta") or record.get("isCompactSummary")):
        return
    if not isinstance(record.get("uuid"), str) or not isinstance(record.get("message"), dict):
        window["unparsable"] += 1
    elif record["uuid"] not in seen:
        seen.add(record["uuid"])
        window["records"].append(record)
        window["starts"].append(start)


def read_window(path, start=0, end=None):
    """Stream the complete transcript lines of [start, end): the newest 32 MiB at most, lines over 1 MiB skipped.

    Only main-chain user and assistant records count, once per uuid; isMeta, compact summaries and other
    record types are left out. An unfinished last line stays unread, so "next" is where the next window starts.
    """
    window = {"records": [], "starts": [], "next": start, "truncated": False, "skipped": 0,
              "unparsable": 0, "version": None, "cwds": {}}
    seen = set()
    with open(path, "rb") as stream:
        size = stream.seek(0, os.SEEK_END)
        end = size if end is None else min(end, size)
        require(0 <= start <= end, "the transcript is shorter than the cursor")
        if end - start > MAX_WINDOW:
            start, window["truncated"] = end - MAX_WINDOW, True
            stream.seek(start - 1)
            if stream.read(1) != b"\n":
                start = _skip(stream, start, end)
                if start is None:
                    return window
        pos = start
        stream.seek(pos)
        while pos < end:
            line = stream.readline(min(MAX_LINE + 1, end - pos))
            if line.endswith(b"\n"):
                _keep(window, seen, line, pos)
                pos += len(line)
            elif len(line) <= MAX_LINE:
                break
            else:
                after = _skip(stream, pos + len(line), end)
                if after is None:
                    break
                window["skipped"] += 1
                pos = after
        window["next"] = pos
    return window
