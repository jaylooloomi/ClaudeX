"""Bounded, permission-scoped views of committed Markdown. Index files are disposable."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import unicodedata
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from . import layout, pool, repository

_FIELDS = {
    "search": {"query", "task", "limit", "since", "until", "domains", "min_trust"},
    "get": {"id", "task", "version"},
    "index": {"limit", "task"},
    "export": {"query", "task", "limit", "since", "until", "domains", "min_trust"},
    "reindex": set(),
}
_CJK = r"\u3400-\u9fff\uf900-\ufaff"
_WORD = re.compile(fr"[{_CJK}]+|[^\W_]+", re.UNICODE)
_CJK_RUN = re.compile(fr"^[{_CJK}]+$")
MAX_QUERY_TERMS = 256
# The file name carries the index version. A v1 file covered memory/ and rules/ only, so it could
# claim the current HEAD while missing preferences/, workflows/ and experiences/; it is never opened.
# A v2 file has no applicability words (BENCH-1), so it is never opened either. A v3 file stores entries without
# their trust level and basis as read (2026-12-07), which ranking needs, so it is never opened either.
INDEX_FILE = "search-v4.sqlite3"
# RO-1: a read-only process keeps one in-memory index per pool and refreshes changed topics only.
_MEMORY = {}
_MEMORY_LOCK = threading.Lock()
_MEMORY_POOLS = 4
# SQLite primary result codes for a damaged file (IDX-1); a busy or locked file is never deleted.
_DAMAGED = {11, 26}  # SQLITE_CORRUPT, SQLITE_NOTADB


def _terms(text):
    """Distinct terms in first-occurrence order: Latin words, and one bigram per pair of Han characters."""
    normalized = unicodedata.normalize("NFKC", text).casefold()
    # Split a mixed Latin/Han run even when the Latin letters come first.
    normalized = re.sub(fr"([{_CJK}]+)", r" \1 ", normalized)
    terms = {}
    for word in _WORD.findall(normalized):
        if _CJK_RUN.fullmatch(word) and len(word) > 1:
            terms.update(dict.fromkeys(word[i:i + 2] for i in range(len(word) - 1)))
        else:
            terms[word] = None
    return list(terms)


def words(text):
    return set(_terms(text))


def _timestamp(value):
    if not isinstance(value, str):
        raise ValueError("timestamp must use ISO 8601")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("timestamp requires a timezone")
    try:
        return parsed.astimezone(timezone.utc).isoformat()
    except OverflowError as exc:
        raise ValueError("timestamp is out of range") from exc


def _topic_blobs(repo, version):
    paths = {}
    tree = repository.git_bytes(repo, "ls-tree", "-r", "-z", version, "--",
                                *layout.MEMORY_DIRS, *layout.LEGACY_DIRS)
    for row in tree.split(b"\0"):
        if not row:
            continue
        header, raw_path = row.split(b"\t", 1)
        mode, obj_type, oid = header.split()
        path = raw_path.decode("utf-8")
        if layout.is_topic_path(path):
            if mode not in (b"100644", b"100755") or obj_type != b"blob":
                raise ValueError("memory topic must be a tracked regular file")
            paths[path] = oid.decode("ascii")
    return paths


def _read_topics(repo, items):
    # Bound intermediate output by batches; only changed topic blobs are read.
    for start in range(0, len(items), 8):
        batch = items[start:start + 8]
        payload = "".join(oid + "\n" for _, oid in batch).encode("ascii")
        output = repository.git_bytes(repo, "cat-file", "--batch", data=payload)
        offset = 0
        for path, oid in batch:
            end = output.index(b"\n", offset)
            obj, kind, count = output[offset:end].split()
            if obj.decode() != oid or kind != b"blob":
                raise ValueError("invalid Git topic object")
            offset = end + 1 + int(count)
            yield path, pool.parse_topic(output[end + 1:offset].decode("utf-8"))
            offset += 1


def _schema(conn):
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS topics (path TEXT PRIMARY KEY, oid TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS entries (
            id TEXT PRIMARY KEY, path TEXT REFERENCES topics ON DELETE CASCADE,
            scope TEXT NOT NULL, status TEXT NOT NULL, stamp TEXT NOT NULL,
            excluded TEXT NOT NULL, data TEXT NOT NULL,
            applies TEXT NOT NULL  -- the applicability's words, space-separated (BENCH-1)
        );
        CREATE INDEX IF NOT EXISTS entry_path ON entries(path);
        CREATE TABLE IF NOT EXISTS terms (
            word TEXT NOT NULL, id TEXT REFERENCES entries ON DELETE CASCADE,
            weight INTEGER NOT NULL, PRIMARY KEY(word,id)
        ) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS term_entry ON terms(id);
    """)


def _exclusions(entry):
    labels = [entry["excludes"]]
    labels.extend(f["context"] for f in entry.get("feedback", [])
                  if f["outcome"] == "inapplicable")
    return "\n".join(labels)


def _insert_entry(conn, path, entry):
    if entry["status"] == "active":
        pool.promotable(entry)
    stamp = _timestamp(entry["approved_at"])
    # 2026-12-07: the level and basis as read (pool.trust, pool.basis), so ranking and every answer use them.
    entry = dict(entry, trust=pool.trust(entry), basis=pool.basis(entry))
    ref = entry.get("code_ref")
    if ref and entry["scope"] != "project:" + ref["repo"]:
        raise ValueError("code references require the matching project scope")
    # Task fit reads these stored words, so a query never tokenizes each candidate's applicability.
    conn.execute("INSERT INTO entries VALUES(?,?,?,?,?,?,?,?)", (
        entry["id"], path, entry["scope"], entry["status"], stamp,
        _exclusions(entry), json.dumps(entry, ensure_ascii=False), " ".join(words(entry["applies"])),
    ))
    weights = {}
    # A match in tags, title or stated applicability outranks a passing mention.
    for value, weight in [(entry["body"], 1), (entry["why"], 2),
                          (entry["applies"], 4), (entry["title"], 6),
                          (" ".join(entry.get("tags", [])), 8)]:
        for word in words(value):
            weights[word] = max(weights.get(word, 0), weight)
    conn.executemany("INSERT INTO terms VALUES(?,?,?)",
                     ((w, entry["id"], n) for w, n in weights.items()))


def _refresh(conn, repo, version, rebuild):
    previous = conn.execute("SELECT value FROM metadata WHERE key='version'").fetchone()
    if not rebuild and previous == (version,):
        return 0
    new = _topic_blobs(repo, version)
    old = dict(conn.execute("SELECT path,oid FROM topics"))
    changed = sorted((p, oid) for p, oid in new.items() if rebuild or old.get(p) != oid)
    remove = (set(old) - set(new)) | {p for p, _ in changed}
    conn.executemany("DELETE FROM topics WHERE path=?", ((p,) for p in remove))
    conn.executemany("INSERT INTO topics VALUES(?,?)", changed)
    for path, entries in _read_topics(repo, changed):
        for entry in entries:
            _insert_entry(conn, path, entry)
    conn.execute("INSERT OR REPLACE INTO metadata VALUES('version',?)", (version,))
    return len(changed)


def _allowed_scopes(context):
    scopes = context.get("scopes", [])
    if not isinstance(scopes, list) or len(scopes) > 128:
        raise ValueError("expected a bounded list of granted scopes")
    if any(not isinstance(s, str) or not s or len(s) > 256 for s in scopes):
        raise ValueError("invalid scope grant")
    return scopes


def _text_arg(args, key, max_length, default=None):
    value = args.get(key, default)
    if not isinstance(value, str) or len(value) > max_length:
        raise ValueError(f"invalid {key}")
    return value.strip()


def _domains_arg(args):
    """The filter takes what an entry's domains field takes (pool.validate): 1-5 distinct domain names."""
    if "domains" not in args:
        return []
    return pool.domains(args["domains"])


def _exclusion_test(task):
    """A test of an entry's exclusions against one task context, memoized per exclusions text."""
    # Exclusions are literal context labels or phrases, separated by comma/semicolon.
    # Free-form applicability and why are also returned for host judgement.
    context = unicodedata.normalize("NFKC", task).casefold()
    seen = {}

    def excluded(excludes):
        if excludes not in seen:
            seen[excludes] = False
            for phrase in re.split(r"[,;，；\n]+", excludes):
                term = unicodedata.normalize("NFKC", phrase).casefold().strip()
                # A phrase that is not even a substring of the context cannot match: skip its pattern.
                if not term or term not in context:
                    continue
                if re.search(fr"[{_CJK}]", term) or re.search(
                        r"(?<!\w)" + re.escape(term) + r"(?!\w)", context):
                    seen[excludes] = True
                    break
        return seen[excludes]
    return excluded


def _excluded(excludes, task):
    return bool(task) and _exclusion_test(task)(excludes)


def _freshness(entry, context):
    ref = entry.get("code_ref")
    if not ref:
        return {}
    revision = context.get("revisions", {}).get(ref["repo"])
    status = "unknown" if not revision else "current" if revision == ref["revision"] else "stale"
    return {"code_ref": ref, "freshness": status}


def _summary(entry, path, context, version):
    result = {key: entry[key] for key in ("id", "title", "scope", "type", "source_ref", "source_kind")}
    # Owner condition 1: how far to rely on the entry (docs/pool.md#trust).
    result.update(trust=pool.trust(entry), basis=pool.basis(entry), disputed=bool(entry.get("disputed")))
    if "domains" in entry:
        result["domains"] = entry["domains"]
    result.update({"summary": entry["body"][:240], "why": entry["why"][:160],
                   "evidence": entry["evidence"][:160], "applies": entry["applies"][:160],
                   "excludes": entry["excludes"][:160], "path": path, "version": version})
    for key in ("background", "purpose"):
        # Decision B provenance; entries stored before it may lack the fields.
        if entry.get(key):
            result[key] = entry[key][:160]
    if entry.get("refs"):
        # Condition 3: the project's own documents stay the authority; read them for the current state.
        result["refs"] = entry["refs"]
    if entry["source_kind"] == "external":
        result.update({k: entry[k] for k in ("source_url", "source_version", "license")})
    result.update(_freshness(entry, context))
    return result


def _lookup(conn, action, args, context, version):
    scopes = _allowed_scopes(context)
    markers = ",".join("?" for scope in scopes) or "NULL"
    conditions = [f"e.scope IN ({markers})", "e.status='active'"]
    params = list(scopes)
    task = _text_arg(args, "task", 1024, "")
    if action == "get":
        conditions.append("e.id=?")
        params.append(_text_arg(args, "id", 256))
        where = " AND ".join(conditions)
        row = conn.execute(f"SELECT e.data FROM entries e WHERE {where}", params).fetchone()
        if row:
            entry = json.loads(row[0])
            if not _excluded(_exclusions(entry), task):
                entry.update(trust=pool.trust(entry), basis=pool.basis(entry), disputed=bool(entry.get("disputed")))
                entry.update(_freshness(entry, context))
                return {"version": version, "entry": entry}
        raise ValueError("entry unavailable in the current scope and context")

    if action == "index":
        limit = args.get("limit", 5)
        if type(limit) is not int or not 1 <= limit <= 10:
            raise ValueError("limit must be 1 to 10")
        conn.create_function("excluded_here", 1, _exclusion_test(task))
        where = " AND ".join(conditions)
        rows = conn.execute(
            f"SELECT e.path,e.data FROM entries e WHERE {where} AND NOT excluded_here(e.excluded) "
            "ORDER BY e.stamp DESC,e.id LIMIT ?", [*params, limit])
        lines = [f"# Experience Pool · {version}"]
        for path, data in rows:
            entry = json.loads(data)
            brief = " ".join(entry["body"].split())[:120]
            mark = " （有爭議）" if entry.get("disputed") else " （暫定）" if pool.trust(entry) == "provisional" else ""
            lines.append(f"- {entry['title']} ({entry['id']} in {path}){mark} — {brief}")
        return {"version": version, "markdown": "\n".join(lines)}

    query = _text_arg(args, "query", 1024)
    found = _terms(query)
    # CJK-1: Han text yields a term per character pair; keep the earliest terms instead of refusing.
    terms = found[:MAX_QUERY_TERMS]
    limit = args.get("limit", 5)
    if type(limit) is not int or not 1 <= limit <= 10:
        raise ValueError("limit must be 1 to 10")
    for key, op in (("since", ">="), ("until", "<=")):
        if key in args:
            conditions.append(f"e.stamp {op} ?")
            params.append(_timestamp(args[key]))
    if "since" in args and "until" in args and _timestamp(args["since"]) > _timestamp(args["until"]):
        raise ValueError("since is after until")
    domains = _domains_arg(args)
    if domains:
        # Primary and related domains match alike; an entry without domains matches no domain filter.
        marks = ",".join("?" for _ in domains)
        conditions.append(f"EXISTS (SELECT 1 FROM json_each(e.data,'$.domains') WHERE value IN ({marks}))")
        params.extend(domains)
    if "min_trust" in args:
        # Owner condition 1: a formal-rule lookup (min_trust confirmed) never returns a provisional candidate, and
        # verified leaves out confirmed rules not yet proven by use; a disputed entry is left out of either.
        level = args["min_trust"]
        if level not in pool.TRUST:
            raise ValueError("min_trust must be provisional, confirmed or verified")
        allowed = list(pool.TRUST[pool.TRUST.index(level):])
        conditions.append(f"json_extract(e.data,'$.trust') IN ({','.join('?' for _ in allowed)})")
        params.extend(allowed)
        if level != "provisional":
            conditions.append("json_extract(e.data,'$.disputed') IS NULL")
    ranked = []
    if terms and scopes:
        ranked = _rank(conn, conditions, params, terms, task, query, limit)
    if action == "export":
        sections = [
            f"## {e['title']}\n\nID: {e['id']}\nScope: {e['scope']}"
            + (f"\nDomains: {', '.join(e['domains'])}" if "domains" in e else "")
            + f"\nSource: {e['source_ref']}\nTrust: {pool.trust(e)}\nBasis: {pool.basis(e)}"
            + ("\nDisputed: failed in real use; ask the owner before relying on it" if e.get("disputed") else "")
            + f"\nVersion: {version}\nPath: {path}\n\n{e['body']}\n\nWhy: {e['why']}"
            f"\nApplies: {e['applies']}\nExcludes: {e['excludes']}\nEvidence: {e['evidence']}"
            + (f"\nBackground: {e['background']}" if e.get("background") else "")
            + (f"\nPurpose: {e['purpose']}" if e.get("purpose") else "")
            + (f"\nDerived from: {', '.join(e['derived_from'])}" if e.get("derived_from") else "")
            + (f"\nRefs: {', '.join(e['refs'])}" if e.get("refs") else "")
            + ("\nReference: " + json.dumps(_freshness(e, context), ensure_ascii=False)
               if e.get("code_ref") else "") for path, e in ranked]
        result = {"version": version, "markdown": "\n\n".join(sections)}
    else:
        result = {"version": version, "results": [_summary(e, p, context, version) for p, e in ranked]}
    if len(found) > len(terms):
        result["truncated_terms"] = len(found) - len(terms)
    return result


def _rank(conn, conditions, params, terms, task, query, limit):
    """Rank by matched terms, then task fit, then trust (verified, confirmed, provisional), then term weight, then
    ID, skipping task exclusions. Trust breaks ties only: a provisional entry is never hidden, and one that fits the
    task better or matches more terms still ranks first.
    BENCH-1: SQL only counts and filters. Task fit runs over the applicability words stored at index
    time and exclusions over the candidates that can still reach the limit; payloads are read for the
    kept entries only, so a loose query stays cheap."""
    marks = ",".join("?" for _ in terms)
    applies = ",e.applies" if task else ""
    # Trust levels: 0 verified, 1 confirmed, 2 provisional (the index stores the level as read).
    rows = conn.execute(
        f"""SELECT e.id,h.hits,h.weight,e.excluded,
            CASE json_extract(e.data,'$.trust') WHEN 'verified' THEN 0 WHEN 'confirmed' THEN 1 ELSE 2 END{applies}
            FROM
            (SELECT id,count(*) AS hits,sum(weight) AS weight FROM terms WHERE word IN ({marks}) GROUP BY id) h
            JOIN entries e USING(id) WHERE {" AND ".join(conditions)}""", [*terms, *params]).fetchall()
    excluded = _exclusion_test(task + " " + query)
    task_words = words(task)
    rows.sort(key=lambda r: -r[1])
    keep, start = [], 0
    # A tier of equal matched-term counts is ordered on its own; a later tier never outranks it.
    while start < len(rows) and len(keep) < limit:
        end = start
        while end < len(rows) and rows[end][1] == rows[start][1]:
            end += 1
        tier = sorted(rows[start:end],
                      key=(lambda r: (-len(task_words.intersection(r[5].split())), r[4], -r[2], r[0]))
                      if task else (lambda r: (r[4], -r[2], r[0])))
        for row in tier:
            if len(keep) == limit:
                break
            if not excluded(row[3]):
                keep.append(row[0])
        start = end
    if not keep:
        return []
    found = {ident: (path, json.loads(data)) for ident, path, data in conn.execute(
        f"SELECT id,path,data FROM entries WHERE id IN ({','.join('?' for _ in keep)})", keep)}
    return [found[ident] for ident in keep]


def _historical(repo, context, args):
    if context.get("actor") != "owner":
        raise ValueError("historical reads require the owner CLI")
    version = _text_arg(args, "version", 64)
    if not re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", version):
        raise ValueError("provide a full commit ID")
    # Only read this memory's own history. Verify its marker at both revisions.
    head = repository.head(repo)
    repository.git(repo, "merge-base", "--is-ancestor", version, head)
    if repository.git(repo, "show", version + ":.claudex-memory") != repository.git(
            repo, "show", head + ":.claudex-memory"):
        raise ValueError("version belongs to a different memory")
    ident = _text_arg(args, "id", 256)
    task = _text_arg(args, "task", 1024, "")
    scopes = _allowed_scopes(context)
    found = None
    for _, entries in _read_topics(repo, sorted(_topic_blobs(repo, version).items())):
        for entry in entries:
            if entry["id"] == ident:
                if found is not None:
                    raise ValueError("duplicate ID at this revision")
                found = entry
    if found is None or found["scope"] not in scopes or _excluded(_exclusions(found), task):
        raise ValueError("entry unavailable in the requested scope and revision")
    found.update(trust=pool.trust(found), basis=pool.basis(found), disputed=bool(found.get("disputed")))
    found.update(_freshness(found, context))
    return {"version": version, "entry": found}


def _cache_path(root, *, create):
    cache = repository.private_dir(root, create=create) / INDEX_FILE
    if cache.is_symlink() or (cache.exists() and not cache.is_file()):
        raise ValueError("index must be a private regular file")
    return cache


def _snapshot(cache, version):
    """The disk index opened read-only, or None. WAL files are never opened: their sidecars write."""
    with cache.open("rb") as stream:
        stream.seek(18)
        if stream.read(2) != b"\x01\x01":
            return None
    return sqlite3.connect(cache.as_uri() + "?mode=ro", uri=True, timeout=0)


def _memory_index(root, version):
    """This process's index for root at version: seeded from the disk index, then refreshed in place."""
    key = os.path.normcase(os.path.realpath(root))
    conn = _MEMORY.pop(key, None)
    if conn is None:
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.execute("PRAGMA temp_store=MEMORY")
        try:
            disk = _snapshot(_cache_path(root, create=False), version)
        except (FileNotFoundError, PermissionError, ValueError, sqlite3.DatabaseError):
            disk = None
        if disk is not None:
            try:
                with closing(disk):
                    disk.backup(conn)
            except sqlite3.DatabaseError:
                conn.close()
                conn = sqlite3.connect(":memory:", check_same_thread=False)
                conn.execute("PRAGMA temp_store=MEMORY")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            _schema(conn)
        except sqlite3.DatabaseError:
            conn.close()
            conn = sqlite3.connect(":memory:", check_same_thread=False)
            conn.execute("PRAGMA temp_store=MEMORY")
            conn.execute("PRAGMA foreign_keys=ON")
            _schema(conn)
    try:
        with conn:
            _refresh(conn, root, version, False)
    except BaseException:
        conn.close()
        raise
    while len(_MEMORY) >= _MEMORY_POOLS:
        _MEMORY.pop(next(iter(_MEMORY))).close()
    _MEMORY[key] = conn
    return conn


def forget():
    """Close every in-memory index this process keeps (tests and long-lived hosts)."""
    with _MEMORY_LOCK:
        while _MEMORY:
            _MEMORY.popitem()[1].close()


def _read_only_lookup(root, action, args, context):
    version = repository.head(root)
    try:
        cache = _cache_path(root, create=False)
        disk = _snapshot(cache, version)
        if disk is not None:
            with closing(disk) as conn:
                conn.execute("PRAGMA temp_store=MEMORY")
                # Pin metadata and entries to the same SQLite read transaction.
                conn.execute("BEGIN")
                row = conn.execute("SELECT value FROM metadata WHERE key='version'").fetchone()
                if row == (version,):
                    return _lookup(conn, action, args, context, version)
    except (FileNotFoundError, PermissionError, sqlite3.DatabaseError):
        # No usable snapshot: use this process's index, refreshed from committed Git objects.
        pass
    with _MEMORY_LOCK:
        conn = _memory_index(root, version)
        return _lookup(conn, action, args, context, version)


def _writable_lookup(root, action, args, context):
    cache = _cache_path(root, create=True)
    with closing(sqlite3.connect(cache, timeout=30)) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        _schema(conn)
        # One transaction binds results and metadata to the same commit. Capture
        # HEAD after locking so concurrent requests cannot roll the cache backward.
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            version = repository.head(root)
            parsed = _refresh(conn, root, version, action == "reindex")
            if action == "reindex":
                topics = conn.execute("SELECT COUNT(*) FROM topics").fetchone()[0]
                count = conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
                return {"version": version, "topics": topics, "entries": count,
                        "parsed_topics": parsed}
            return _lookup(conn, action, args, context, version)


def _damaged(exc):
    code = getattr(exc, "sqlite_errorcode", None)
    return code is not None and code & 0xFF in _DAMAGED


def _discard(root):
    """Remove a damaged disposable index and its rollback journal so the next open rebuilds it."""
    cache = _cache_path(root, create=False)
    for path in (cache, cache.with_name(cache.name + "-journal")):
        try:
            path.unlink()
        except FileNotFoundError:
            pass


def dispatch(action: str, repo: Path, context: dict, args: dict):
    if action not in _FIELDS or args.keys() - _FIELDS[action]:
        raise ValueError("unknown retrieval action or arguments")
    if action == "reindex" and (context.get("actor") != "owner" or context.get("read_only")):
        raise ValueError("reindex requires owner write access")
    root = repository.require_memory(repo)
    if action == "get" and "version" in args:
        return _historical(root, context, args)
    try:
        if context.get("read_only"):
            return _read_only_lookup(root, action, args, context)
        try:
            return _writable_lookup(root, action, args, context)
        except sqlite3.IntegrityError:
            raise
        except sqlite3.DatabaseError as exc:
            # IDX-1: the index is derived from Git, so a damaged file is rebuilt, not left to the owner.
            if not _damaged(exc):
                raise
            try:
                _discard(root)
            except OSError:
                raise exc from None
            return _writable_lookup(root, action, args, context)
    except sqlite3.IntegrityError as exc:
        raise ValueError("duplicate entry or inconsistent topic metadata at this revision") from exc
    except sqlite3.DatabaseError as exc:
        raise ValueError(f"derived index unavailable; close clients, remove {INDEX_FILE} and retry") from exc
