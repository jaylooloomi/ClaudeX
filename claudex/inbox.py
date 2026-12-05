"""Inbox intake (design 2.5): agents without MCP leave Markdown candidates in <pool>/inbox/.

Each file passes the checks an MCP proposal passes and enters review through the inbox channel.
Reports name files, fields and reasons, never file content.
"""
import codecs
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import unicodedata

from . import pool, repository


MAX_BYTES = 64 * 1024  # largest inbox file read
MAX_FILES = 20  # files read per run
MAX_PENDING = 20  # inbox candidates awaiting review pause intake
QUARANTINE = timedelta(days=7)  # quarantined files are purged after this
LOCK_WAIT = 10
FRONT_MATTER = {"intent", "entry", "event_id"}  # a file's own event_id is read and ignored
# Validation messages start with "invalid", "missing" or "control character in" and the field, or
# hold one of these clues. pool and MCP messages name fields; they never quote content.
CLUES = (("code", "code_ref"), ("topic", "topic"), ("domain", "domains"), ("memory type", "type"),
         ("status", "status"), ("source kind", "source_kind"), ("body", "body"), ("URL", "source_url"),
         ("method", "method"), ("scope", "scope"))
NESTED = {**dict.fromkeys(pool.METHOD, "method"), "domain": "domains",
          **dict.fromkeys(("repo", "path", "revision", "symbol"), "code_ref")}


class Refused(Exception):
    """The file stays in the inbox, listed by its name, the field and a message without content."""

    def __init__(self, field, message):
        super().__init__(message)
        self.field = field


class Secret(Exception):
    """The file holds a pattern pool.validate refuses; it moves to the private quarantine."""


def _require(ok, field, message):
    if not ok:
        raise Refused(field, message)


def _scan(text):
    """Raise Secret with the reason class of a pool.SECRET match; the match itself is never reported."""
    match = pool.SECRET.search(text)
    if match:
        found = match.group()
        raise Secret("private-key" if found.startswith("-----") else "url-credentials" if "://" in found
                     else "email" if "@" in found else "token")


def _linked(info):
    """Symbolic links and Windows reparse points such as junctions."""
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _plain(info):
    """A regular file with one name; links, hard links and reparse points are never read."""
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and not _linked(info)


def _signature(info):
    return [info.st_size, info.st_mtime_ns]


def _identity(info):
    return info.st_ino, info.st_dev, info.st_size, info.st_mtime_ns


def _same(path, info):
    """The inbox entry is still the file that was read, not one an agent renamed over it."""
    try:
        return _identity(os.lstat(path)) == _identity(info)
    except FileNotFoundError:
        return False


def _proposal(data, event):
    """propose arguments from an inbox file: one line of JSON between two --- lines, then the body."""
    utf16 = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    # Scan first, so a malformed or misencoded file cannot keep a secret in the inbox.
    _scan(data.decode("utf-16" if utf16 else "utf-8", "replace"))
    _require(not utf16, "encoding", "UTF-16 is not accepted; save the file as UTF-8")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Refused("encoding", "not UTF-8 (a legacy code page such as Big5?); save the file as UTF-8") from None
    lines = text.replace("\r\n", "\n").split("\n", 3)
    _require(len(lines) >= 3 and lines[0] == lines[2] == "---", "front-matter",
             "start with a --- line, one line of JSON and a closing --- line")
    try:
        front = json.loads(lines[1])
    except (ValueError, RecursionError):
        front = None
    # JSON escapes can spell a secret the raw text hides; pool.validate scans the decoded form too.
    _scan(json.dumps([front, lines[3:]], ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    _require(isinstance(front, dict), "front-matter", "the front matter line must hold one JSON object")
    unknown = sorted(set(front) - FRONT_MATTER)
    if unknown:
        raise Refused(_named(unknown[0], "front-matter"), "unknown front matter field")
    _require(isinstance(front.get("entry"), dict), "entry", "entry must be a JSON object")
    _require("body" not in front["entry"], "body", "write the body after the front matter")
    # The event ID always comes from the file bytes, so a replayed file never adds a candidate.
    args = {"event_id": event, "entry": dict(front["entry"], body=lines[3] if len(lines) > 3 else "")}
    if "intent" in front:
        args["intent"] = front["intent"]
    return args


def _named(key, general):
    """A key name from the file, quoted back only when it is a short slug; otherwise the general field."""
    return key if len(key) <= 64 and pool.SLUG.fullmatch(key) else general


def _field(message, entry):
    """The field a validation message refers to."""
    if message.startswith("invisible"):
        return next((key for key in sorted(entry) if pool.INVISIBLE.search(pool.canonical(entry[key]))), "entry")
    if message.startswith("Claude Code"):
        source = unicodedata.normalize("NFKC", entry["source_ref"]).casefold()
        return "source_ref" if source.startswith("claude-code:") else "tags"
    if message in {"missing required tool arguments", "unknown tool argument"}:
        return next((key for key in ("method", "code_ref") if key in entry), "entry")
    named = re.match(r"(?:invalid|missing|control character in) (\w+)(?:;|\Z)", message)
    if named:
        return NESTED.get(named[1], named[1])
    return next((field for clue, field in CLUES if clue in message), "entry")


def _checked(repo, args, scopes):
    """The MCP propose checks, pool.validate and the inbox scopes, then a proposal through the inbox channel."""
    from . import mcp  # mcp imports cli; importing it here lets cli import this module
    entry = args["entry"]
    unknown = sorted(set(entry) - set(mcp.ENTRY_SCHEMA["properties"]))
    missing = sorted(set(mcp.ENTRY_SCHEMA["required"]) - set(entry))
    if unknown or missing:
        raise Refused(_named(unknown[0], "entry") if unknown else missing[0],
                      "unknown entry field" if unknown else "missing entry field")
    context = {"actor": "host", "channel": "inbox", "scopes": scopes, "read_only": False,
               "revisions": {}, "lock_wait": LOCK_WAIT}
    try:
        mcp.validate_args(args, mcp.TOOLS["propose"]["inputSchema"])
        _require(pool.validate(entry)["scope"] in scopes, "scope", "scope is not in the inbox scopes")
        return pool.dispatch("propose", repo, context, args)
    except ValueError as exc:
        if str(exc).endswith("retry"):  # the writer lock or Git: the file waits for a later run
            raise
        raise Refused(_field(str(exc), entry), str(exc)) from None


def _folder(repo, kind, create=False):
    """<pool>/.git/claudex/inbox/<kind>: private records that never enter the memory tree."""
    folder = repository.private_dir(repo, create=create) / "inbox" / kind
    for path in (folder.parent, folder):
        try:
            pool.require(not _linked(os.lstat(path)), "invalid private inbox directory")
        except FileNotFoundError:
            pass
    if create:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder


def _write(path, data):
    fd, tmp = tempfile.mkstemp(prefix=".inbox-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(pool.canonical(data) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def _records(repo, kind):
    folder = _folder(repo, kind)
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))] if folder.is_dir() else []


def _key(name):
    return hashlib.sha256(name.encode("utf-8")).hexdigest()[:40] + ".json"


def _note(repo, known, name, info, field, message):
    """Record why a file stays; list_errors shows it while the file keeps this size and time."""
    listed = {"file": name, "field": field, "error": message}
    record = dict(listed, signature=_signature(info))
    if known.get(name) != record:
        _write(_folder(repo, "errors", create=True) / _key(name), record)
    return listed


def _forget(repo, name):
    (_folder(repo, "errors") / _key(name)).unlink(missing_ok=True)


def _listing(inbox):
    """{name: lstat} of the *.md entries; agents write *.tmp and rename it, so these are complete."""
    found = {}
    with os.scandir(inbox) as entries:
        for item in entries:
            if item.name.lower().endswith(".md"):
                try:
                    # Not DirEntry.stat(): on Windows it reports no link count or file ID.
                    found[item.name] = os.lstat(item.path)
                except FileNotFoundError:
                    pass
    return found


def _waiting(repo, scopes):
    """Event IDs of inbox candidates awaiting review; the ib- prefix belongs to the inbox channel alone."""
    rows = pool.dispatch("pending", repo, {"actor": "owner", "scopes": scopes, "lock_wait": LOCK_WAIT}, {})
    return {row["event_id"] for row in rows["candidates"] if row["event_id"].startswith("ib-")}


def _take(repo, path, info, scopes):
    """("ingested", reply), ("quarantined", (event, reason)), ("error", (field, message)) or
    ("changed", None), with the stat of what was read."""
    try:
        _require(info.st_size <= MAX_BYTES, "size", "the file exceeds 64 KiB")
        try:
            with open(path, "rb") as stream:
                opened = os.fstat(stream.fileno())
                data = stream.read(MAX_BYTES + 1)
        except FileNotFoundError:
            return "changed", None, info
        except OSError:
            raise Refused("file", "the file could not be read") from None
        if _identity(opened)[:2] != _identity(info)[:2] or not _plain(opened):
            return "changed", None, opened
        info = opened
        _require(len(data) <= MAX_BYTES, "size", "the file exceeds 64 KiB")
        event = "ib-" + hashlib.sha256(data).hexdigest()[:40]
        return "ingested", _checked(repo, _proposal(data, event), scopes), info
    except Secret as secret:
        return "quarantined", (event, str(secret)), info
    except Refused as refused:
        return "error", (refused.field, str(refused)), info


def _drop(path, info):
    """Delete a taken file unless an agent renamed a new one over it; a failed delete replays harmlessly."""
    if _same(path, info):
        try:
            path.unlink()
        except OSError:
            pass


def _quarantine(repo, path, info, event, reason, now):
    """Move the file into the private quarantine; its record keeps the file name and reason class only."""
    if not _same(path, info):
        return False
    folder = _folder(repo, "quarantine", create=True)
    try:
        os.replace(path, folder / (event + ".md"))
    except FileNotFoundError:
        return False
    _write(folder / (event + ".json"), {"file": path.name, "reason": reason, "at": now.isoformat(timespec="seconds")})
    return True


def _purge(repo, now):
    """Delete quarantined files after seven days, and any file whose record an interrupted move never wrote."""
    folder = _folder(repo, "quarantine")
    if not folder.is_dir():
        return 0
    purged = 0
    for record in folder.glob("*.json"):
        if now - datetime.fromisoformat(json.loads(record.read_text(encoding="utf-8"))["at"]) >= QUARANTINE:
            record.with_suffix(".md").unlink(missing_ok=True)
            record.unlink()
            purged += 1
    for kept in folder.glob("*.md"):
        if not kept.with_suffix(".json").exists():
            kept.unlink()
            purged += 1
    return purged


def ingest(repo, now=None):
    """Take inbox files into review; the report names each file, never its content.

    now (an aware datetime, default the current time) dates quarantine records and purges them.
    """
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    repo = repository.require_memory(Path(repo))
    report = {"ingested": [], "errors": [], "quarantined": [], "deferred": 0, "paused": False,
              "purged": _purge(repo, now)}
    inbox = repo / "inbox"
    try:
        found = os.lstat(inbox)
    except FileNotFoundError:
        found = None
    if found and (_linked(found) or not stat.S_ISDIR(found.st_mode)):
        return report | {"refused": "the inbox is a link or not a directory; intake refused"}
    listing = _listing(inbox) if found else {}
    known = {record["file"]: record for record in _records(repo, "errors")}
    for name, record in list(known.items()):
        if name not in listing or record["signature"] != _signature(listing[name]):
            _forget(repo, name)
            del known[name]
    files = []
    for name, info in listing.items():
        if _plain(info):
            files.append((name in known, info.st_mtime_ns, name, info))
        else:
            report["errors"].append(_note(repo, known, name, info, "file",
                                          "only regular files are read; links and reparse points are skipped"))
    if not files:
        return report
    # Oldest first; a file that failed before and has not changed waits behind new files.
    files.sort()
    scopes = repository.read_config(repo)["inbox_scopes"]
    done = 0
    try:
        waiting = _waiting(repo, scopes)
        for n, (_, _, name, info) in enumerate(files):
            if n == MAX_FILES or len(waiting) >= MAX_PENDING:
                report["paused"] = len(waiting) >= MAX_PENDING
                break
            kind, value, info = _take(repo, inbox / name, info, scopes)
            if kind == "quarantined" and not _quarantine(repo, inbox / name, info, *value, now):
                kind = "changed"
            if kind == "ingested":
                _drop(inbox / name, info)
                _forget(repo, name)
                report["ingested"].append({"file": name, **value})
                if value["status"] == "pending":
                    waiting.add(value["event_id"])
            elif kind == "quarantined":
                _forget(repo, name)
                report["quarantined"].append({"file": name, "reason": value[1]})
            elif kind == "error":
                report["errors"].append(_note(repo, known, name, info, *value))
            if kind != "changed":
                done += 1
    except (ValueError, OSError) as exc:
        # The writer lock, Git or the file system: the remaining files wait for a later run.
        if not (isinstance(exc, OSError) or str(exc).endswith("retry")):
            raise
        report["stopped"] = str(exc)
    report["deferred"] = len(files) - done
    return report


def list_errors(repo):
    """Files left in the inbox with the failing field, and quarantined files by name and reason class,
    for pending, review and hook-status."""
    repo = repository.require_memory(Path(repo))
    errors = []
    for record in _records(repo, "errors"):
        try:
            info = os.lstat(repo / "inbox" / record["file"])
        except FileNotFoundError:
            continue
        if _signature(info) == record["signature"]:
            errors.append({k: record[k] for k in ("file", "field", "error")})
    quarantined = [{k: record[k] for k in ("file", "reason", "at")} for record in _records(repo, "quarantine")]
    return {"errors": sorted(errors, key=lambda r: r["file"]),
            "quarantined": sorted(quarantined, key=lambda r: (r["at"], r["file"]))}
