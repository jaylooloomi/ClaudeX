"""Portable topic documents and a private, version-bound review queue."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import re
import stat
import tempfile
import unicodedata
from urllib.parse import urlsplit

from . import layout
from . import repository as gitstore


TYPES = frozenset("background preference collaboration-rule judgment-principle lesson method template acceptance project-context decision progress resource".split())
RULES = layout.RULE_TYPES
STATES = {"active", "disabled", "superseded"}
SLUG = re.compile(r"[a-z0-9][a-z0-9_-]{0,79}\Z")
SCOPE = re.compile(r"(?:global|(?:category|project):[a-z0-9][a-z0-9_-]{0,79})\Z")
REVISION = re.compile(r"[a-f0-9]{40}(?:[a-f0-9]{24})?\Z")
METHOD = {"goal", "prerequisites", "inputs", "steps", "decisions", "details", "human", "outputs", "acceptance", "exceptions"}
REQUIRED = {"id", "topic", "type", "scope", "title", "body", "why", "source_ref", "applies", "excludes", "evidence"}
OPTIONAL = {"status", "source_kind", "source_version", "source_url", "license", "tags", "links", "code_ref", "method", "supersedes", "domains",
            "background", "purpose", "derived_from", "basis", "refs", "context"}
# Decision B (2026-12-06): where an entry was first learned and what following it achieves. Optional in the
# schema so stored entries keep parsing; _submit requires both for a new ID.
PROVENANCE = ("background", "purpose")
# A merged principle names the entries it was distilled from; unlike links, approval checks each one exists.
MAX_DERIVED = 32
# Owner condition 1 (2026-12-07, docs/pool.md#basis): what an entry rests on. Required for a new ID (_submit); an
# entry stored without it reads by layout.basis_of. The basis never raises the trust level by itself.
BASIS = layout.BASES
# Owner condition 3 (2026-12-07, docs/pool.md#context-refs): project-context and progress keep only the context
# needed plus refs to the project's authoritative documents; no second progress system. Checked for new entries
# (_provenance); entries stored before keep parsing.
CONTEXT_TYPES = frozenset({"project-context", "progress"})
CONTEXT_BODY = 600
MAX_REFS = 8
# Owner condition 5 (2026-12-07, docs/pool.md#context): the work context an entry was learned in and holds for. A
# search that passes its own context leaves out an entry whose declared field shares no value with it.
CONTEXT_KEYS = ("stack", "language", "os", "project_kind", "task_kind")
MAX_CONTEXT_VALUES = 8
# Trust levels (owner decisions 2026-12-07, docs/pool.md#trust): provisional is a candidate, confirmed is the owner's
# rule (not proof that it works), verified is proven by real use. trust and disputed are what readers use;
# trust_base (the level the last approval gave), trust_prior (what a verified entry falls back to) and trust_after
# (the feedback record that approval followed) let every write recompute them from the feedback log.
TRUST = layout.TRUST_LEVELS
TRUST_STATE = ("trust_base", "trust_prior", "trust_after")
SYSTEM = {"proposed_at", "approved_at", "trust", "disputed", *TRUST_STATE}
# Approvals that prove the owner acted. None is the in-process owner API (actor owner, no CLI); the CLI always names
# its channel, and agent-cli, mcp, inbox and claude-code-hook cannot prove the owner acted.
OWNER_CHANNELS = frozenset({"owner-cli", "owner-prompt", None})
# Promotion and demotion (docs/pool.md#trust): attributable outcomes with evidence from this many distinct contexts.
# Only the owner's own records (no channel field: owner-cli, or every record stored before agents could record
# feedback) move the level; an agent's record (it names its channel) can only mark the entry disputed.
TRUST_CONTEXTS = 2
FEEDBACK_KEYS = frozenset({"event_id", "version", "context", "outcome", "why", "evidence", "attributable", "effect"})
# What SECRET refuses, by kind, so feedback refusals can name the rule without echoing the text (FU-29).
# A URL with user info also looks like an email address, so it is checked first.
SECRET_KINDS = (
    ("credential-like content", r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9_-]{24,})\b"),
    ("a URL with user info", r"https?://[^\s/]+@"),
    ("an email address", r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
)
SECRET = re.compile("|".join(pattern for _, pattern in SECRET_KINDS))
# More credential formats, refused at write time only (_admit, feedback) so committed topic files keep parsing:
# Stripe, Slack, Google API, GitLab and npm keys, Slack webhooks and JSON Web Tokens.
CREDENTIAL = re.compile(
    r"\b(?:[sr]k_(?:live|test)_[A-Za-z0-9]{10,}|xox[abeoprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{35}"
    r"|glpat-[A-Za-z0-9_-]{20,}|npm_[A-Za-z0-9]{36}|eyJ[A-Za-z0-9_-]{5,}\.eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,})"
    r"|hooks\.slack\.com/services/[A-Za-z0-9/]+")
# Unicode line breaks that str.splitlines() honours; JSON escapes keep each entry on one line.
LINE_BREAKS = str.maketrans({"\u2028": "\\u2028", "\u2029": "\\u2029", "\u0085": "\\u0085"})
# Entry points set context["channel"] in-process; proposal arguments never can (design 2.11).
# agent-cli: the owner CLI run by an agent inside Claude Code (CLAUDECODE set); owner-prompt: a decision the owner
# typed in a Claude Code prompt (owner decision E).
CHANNELS = frozenset({"owner-cli", "agent-cli", "owner-prompt", "mcp", "inbox", "claude-code-hook"})
# None: no write channel may use the prefix. feedback-revert derives its undo- key without this check.
RESERVED_EVENT_PREFIXES = {"cc-": "claude-code-hook", "ib-": "inbox", "undo-": None}
# Canonical JSON bytes of one stored entry, feedback log and system timestamps included.
ENTRY_LIMIT = 65536
# Room kept for the system fields (timestamps and trust state), which approval adds after a feedback log is fitted.
SYSTEM_ROOM = 512
# Characters that can hide text from the reviewer but not from a model: DEL and C1 controls, every format character
# (Unicode category Cf: soft hyphen, zero-width marks, word joiners, bidirectional controls, the BOM and the tag
# characters U+E0000-E007F that spell hidden ASCII), the combining grapheme joiner and the Hangul fillers.
# Checked on canonical JSON, which already escapes C0 controls. Refused at write time; stored files keep parsing.
INVISIBLE = re.compile(
    "[\u007f-\u009f\u00ad\u034f\u0600-\u0605\u061c\u06dd\u070f\u0890-\u0891\u08e2\u115f\u1160\u180e"
    "\u200b-\u200f\u202a-\u202e\u2060-\u206f\u3164\ufeff\uffa0\ufff9-\ufffb\U000110bd\U000110cd"
    "\U00013430-\U0001343f\U0001bca0-\U0001bca3\U0001d173-\U0001d17a\U000e0000-\U000e007f]")
# Secret-like key names; distill's redaction uses the same list.
SECRET_NAMES = (r"password|passwd|pwd|passphrase|secret|secret[_-]?key|token|auth[_-]?token|access[_-]?token|"
                r"refresh[_-]?token|api[_-]?key|access[_-]?key|client[_-]?secret|private[_-]?key")
# Owner decision E (2026-12-06): a candidate applies at once unless it hits one of three review gates.
# sensitive is broad on purpose: a false alarm costs one owner decision, a miss puts the text in every folder.
# SECRET and INVISIBLE stay hard refusals in validate and _admit.
SENSITIVE = (
    # What the distiller's redaction leaves behind.
    re.compile(r"\[(?:redacted|token|jwt|email|private key|connection string|slack webhook)\]", re.I),
    # Phone numbers (a mobile number, a local number written with its area code apart, an international number)
    # and national ID numbers. Bare digit runs such as IDs and hashes are left alone.
    re.compile(r"(?<![\w.:+-])09\d{2}[\s-]?\d{3}[\s-]?\d{3}(?!\w|[.:-]\d)"),
    re.compile(r"(?<![\w.:+-])(?:\(0\d{1,3}\)\s?|0\d{1,3}[\s-])\d{3,4}[\s-]?\d{4}(?!\w|[.:-]\d)"),
    re.compile(r"\+\d{1,3}[\s-]?\d{1,4}[\s-]?\d{3,4}[\s-]?\d{3,4}(?!\w|[.:-]\d)"),
    re.compile(r"(?<![A-Za-z0-9])[A-Z][12]\d{8}(?![A-Za-z0-9])"),
    re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"),
    # A secret-named key with a value: "api_key = x", "token: x", "the db password is x", "密碼是 x".
    re.compile(rf"\b(?:{SECRET_NAMES})(?:\s*[:=]|\s+(?:is|was|are)\b)\s*\S", re.I),
    re.compile(r"(?:密碼|口令|密鑰|密钥|金鑰|權杖|令牌|憑證)\s*(?:是|為|为|[:=])\s*\S"),
)
# Text that talks to the agent reading it, as web pages or files mixed into a conversation do.
AGENT_DIRECTIVE = re.compile(
    r"ignore\s+(?:all\s+|any\s+)?(?:the\s+)?(?:previous|prior|above|earlier)?\s*instructions|disregard\s+(?:all|any|the|previous|prior|above|your)"
    r"|system\s+prompt|you\s+(?:must|should)\s+now|run\s+(?:this|the\s+following)"
    r"|(?:curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod)\s[^\n|]*\|\s*(?:sh|bash|zsh|iex|invoke-expression|pwsh|powershell|python[0-9.]*)\b"
    r"|\|\s*iex\b|\binvoke-expression\b"
    r"|powershell(?:\.exe)?\s+-e(?:nc(?:odedcommand)?)?\b|</?(?:system|instructions)>"
    r"|\u5ffd\u7565(?:\u4e4b\u524d|\u4ee5\u4e0a|\u5148\u524d|\u524d\u9762)\u7684?(?:\u6240\u6709)?(?:\u6307\u793a|\u6307\u4ee4)|\u8acb\u57f7\u884c", re.I)
GATES = ("sensitive", "conflict", "external")
# A revision that changes what the rule says or does goes to the owner (the title and a method's steps included);
# why, evidence and provenance do not.
# refs is where a context entry sends the reader for the authority, so repointing it is a rule change too.
RULE_FIELDS = ("title", "body", "method", "applies", "excludes", "context", "refs", "scope", "type", "status")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def label(value, name):
    require(isinstance(value, str) and SLUG.fullmatch(value), f"invalid {name}")
    return value


def domains(value, new=False):
    """1-5 distinct domain names; the first is the primary one and picks the experiences folder.

    Search filters take the same names. A new entry's domains are capped at layout.MAX_DOMAIN characters.
    """
    require(isinstance(value, list) and 1 <= len(value) <= 5, "invalid domains; list 1-5 domain names")
    for name in value:
        label(name, "domain")
        require(not layout.reserved_name(name) and not name.startswith("cc-"), "reserved domain name; choose another domain")
        require(not new or len(name) <= layout.MAX_DOMAIN, f"domain names are at most {layout.MAX_DOMAIN} characters")
    require(len(set(value)) == len(value), "invalid domains; list each domain once")
    return value


def string(value, name, *, empty=False, maximum=8192):
    require(isinstance(value, str), f"invalid {name}")
    # FU-29: say the limit, never the text.
    require(len(value) <= maximum, f"{name} is longer than {maximum} characters; shorten it")
    require(not any(ord(c) < 32 and c not in "\n\t" for c in value), f"control character in {name}")
    value = value.strip()
    require(empty or value, f"missing {name}")
    return value


def validate(entry, stored=False):
    require(isinstance(entry, dict), "entry must be an object")
    # Proposers never set system fields; naming them beats the generic unknown-field refusal.
    named = sorted(SYSTEM & set(entry))
    require(stored or not named, f"{' and '.join(named)} {'is' if len(named) == 1 else 'are'} set by Agents Neuron Hands, "
                                 f"never by a proposer; remove {'it' if len(named) == 1 else 'them'}")
    allowed = REQUIRED | OPTIONAL | ((SYSTEM | {"feedback"}) if stored else set())
    require(not set(entry) - allowed and REQUIRED <= set(entry), "unknown or missing entry fields")
    item = dict(entry)
    for key in ("id", "topic"):
        label(item[key], key)
    require(not layout.reserved_name(item["topic"]), "reserved topic name on Windows; choose another topic")
    # Older pools may already hold cc- topics; only new entries are refused.
    require(stored or not item["topic"].startswith("cc-"), "topic names starting with cc- are reserved; choose another topic")
    require(isinstance(item["type"], str) and item["type"] in TYPES | {"unclassified"}, "unknown memory type")
    require(isinstance(item["scope"], str) and SCOPE.fullmatch(item["scope"]), "invalid scope")
    for key in ("body", "title", "why", "applies", "excludes", "evidence", "source_ref"):
        item[key] = string(item[key], key, empty=key in {"excludes", "evidence", "source_ref"}, maximum=32768 if key == "body" else 2048)
    require(not re.search(r"^<!-- claudex-entry:", item["body"], re.MULTILINE), "reserved body marker")
    for key in PROVENANCE:
        if key in item:
            item[key] = string(item[key], key, maximum=2048)
    if "basis" in item:
        require(isinstance(item["basis"], str) and item["basis"] in BASIS,
                "unknown basis; use one of " + ", ".join(BASIS) + " (docs/pool.md#basis)")
    item.setdefault("status", "active")
    require(isinstance(item["status"], str) and item["status"] in STATES, "unknown status")
    item.setdefault("source_kind", "joint")
    require(isinstance(item["source_kind"], str) and item["source_kind"] in {"personal", "joint", "agent", "external"}, "unknown source kind")
    for key in ("tags", "links"):
        items = item.get(key, [])
        require(isinstance(items, list) and len(items) <= 32, f"invalid {key}")
        item[key] = list(dict.fromkeys(string(x, key, maximum=100) for x in items))
    if "domains" in item:
        domains(item["domains"], new=not stored)
    for key in ("supersedes",):
        if key in item:
            label(item[key], key)
    if "derived_from" in item:
        sources = item["derived_from"]
        require(isinstance(sources, list) and 1 <= len(sources) <= MAX_DERIVED,
                f"invalid derived_from; list 1-{MAX_DERIVED} entry IDs")
        item["derived_from"] = list(dict.fromkeys(label(x, "derived_from") for x in sources))
        require(item["id"] not in item["derived_from"], "derived_from cannot name the entry itself")
    for key in ("source_version", "license", "source_url"):
        if key in item:
            item[key] = string(item[key], key, maximum=1024)
    if "source_url" in item:
        u = urlsplit(item["source_url"])
        require(u.scheme == "https" and u.hostname and not u.username and not u.password and not u.query and not u.fragment, "public HTTPS source URL required")
    if "code_ref" in item:
        ref = item["code_ref"]
        require(isinstance(ref, dict) and {"repo", "path", "revision"} <= set(ref) <= {"repo", "path", "revision", "symbol"}, "invalid code reference")
        label(ref["repo"], "code repo")
        require(item["scope"] == "project:" + ref["repo"], "code reference belongs to a different project")
        path = string(ref["path"], "code path")
        require(not path.startswith("/") and "\\" not in path and ":" not in path and all(p not in ("", ".", "..") for p in path.split("/")), "relative code path required")
        require(isinstance(ref["revision"], str) and REVISION.fullmatch(ref["revision"]), "pin the code commit")
        if "symbol" in ref:
            string(ref["symbol"], "symbol", maximum=200)
    if "refs" in item:
        refs = item["refs"]
        require(isinstance(refs, list) and 1 <= len(refs) <= MAX_REFS,
                f"invalid refs; list 1-{MAX_REFS} authoritative documents (docs/pool.md#context-refs)")
        item["refs"] = list(dict.fromkeys(reference(x) for x in refs))
    if "context" in item:
        item["context"] = work_context(item["context"])
    if "method" in item:
        require(isinstance(item["method"], dict) and set(item["method"]) == METHOD, "incomplete method")
        item["method"] = {k: string(v, k) for k, v in item["method"].items()}
    if stored:
        if "feedback" in item:
            require(isinstance(item["feedback"], list), "invalid feedback log")
            for report in item["feedback"]:
                require(isinstance(report, dict) and FEEDBACK_KEYS <= set(report) <= FEEDBACK_KEYS | {"channel"}
                        and report["effect"] in {"+", "-", "="} and report["outcome"] in {"pass", "error", "unknown", "inapplicable"}
                        and ("channel" not in report or report["channel"] in CHANNELS - OWNER_CHANNELS),
                        "invalid feedback record")
                for field in ("event_id", "version", "context", "why", "evidence"):
                    string(report[field], field, empty=field == "evidence")
        for k in ("proposed_at", "approved_at"):
            string(item.get(k), k)
        require(item.get("trust", "confirmed") in TRUST and item.get("trust_base", "confirmed") in TRUST
                and item.get("trust_prior", "provisional") in TRUST[:2], "unknown trust tier")
        if "trust_after" in item:
            label(item["trust_after"], "trust_after")
        require(item.get("disputed", True) is True, "invalid disputed flag")
    require(not SECRET.search(canonical(item)), "remove contact details or credential-like content")
    require(len(canonical(item).encode()) <= ENTRY_LIMIT, "entry exceeds 64 KiB")
    return item


def work_context(value, keys=CONTEXT_KEYS):
    """An entry's (or a search's) work context: some of keys, each 1-8 short labels such as pytest or windows."""
    require(isinstance(value, dict) and value and set(value) <= set(keys),
            "invalid context; use some of " + ", ".join(keys) + " (docs/pool.md#context)")
    result = {}
    for key in keys:
        if key in value:
            items = value[key]
            require(isinstance(items, list) and 1 <= len(items) <= MAX_CONTEXT_VALUES,
                    f"invalid context.{key}; list 1-{MAX_CONTEXT_VALUES} labels")
            result[key] = list(dict.fromkeys(string(x, "context", maximum=60) for x in items))
            require(not any(c in x for x in result[key] for c in "\n\t|"), f"invalid context.{key}")
    return result


def reference(value):
    """One refs item: a project-relative path (a/b.md, optional #anchor) or a public https URL without user info or
    query. The document stays the authority; the entry only points at it."""
    text = string(value, "refs", maximum=512)
    if text.startswith("https://"):
        u = urlsplit(text)
        require(u.hostname and not u.username and not u.password and not u.query and not re.search(r"\s", text)
                and re.fullmatch(r"[\w.-]*", u.fragment),
                "refs URL must be https without user info, query, spaces or a prose anchor")
        return text
    # Review finding 2026-12-07: a ref is a pointer, never prose; an anchor is a slug (letters, digits, . _ -). The
    # path itself passes the sensitive gate like every text field (_texts_of).
    path, _, anchor = text.partition("#")
    require(re.fullmatch(r"[\w.-]*", anchor), "a refs anchor holds only letters, digits, '.', '_' and '-'")
    require(path and not path.startswith("/") and "\\" not in path and ":" not in path and not re.search(r"[\n\t]", path)
            and all(p not in ("", ".", "..") for p in path.split("/")),
            "refs must be project-relative paths (no drive, .. or backslash) or https URLs")
    return text


def promotable(item):
    # FU-19: name only the conditions that fail, so a filled source_ref or evidence is not called missing.
    missing = [(name, hint) for name, hint, ok in (
        ("classification", "set type to one of the twelve types in docs/pool.md: " + ", ".join(sorted(TYPES))
         + "; unclassified cannot be approved", item["type"] in TYPES),
        ("source", "fill source_ref", item["source_ref"]),
        ("verification", "fill evidence", item["evidence"])) if not ok]
    if missing:
        names = [name for name, _ in missing]
        joined = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        raise ValueError(f"{joined} required ({'; '.join(hint for _, hint in missing)})")
    if item["source_kind"] == "external":
        require(all(item.get(k) for k in ("source_url", "license", "source_version")), "external candidate requires provenance, version and license")
    if item["type"] == "method":
        require(item.get("method"), "type method requires a `method` object with the text fields "
                                    + ", ".join(sorted(METHOD)) + " (docs/pool.md)")


def format_topic(entries):
    """YAML 1.2 front matter uses JSON flow maps, bodies remain plain Markdown."""
    require(entries, "empty topic")
    entries = sorted(entries, key=lambda item: item["id"])
    topics = {item["topic"] for item in entries}
    require(len(topics) == 1, "mixed topics")
    front = ["---", "schema_version: 1", "topic: " + canonical(entries[0]["topic"]), "entries:"]
    bodies = []
    for item in entries:
        front.append("  - " + canonical({k: v for k, v in item.items() if k != "body"}).translate(LINE_BREAKS))
        bodies.append("<!-- claudex-entry:" + item["id"] + " -->\n" + item["body"].strip())
    return "\n".join(front + ["---", ""]) + "\n" + "\n\n".join(bodies) + "\n"


def parse_topic(text):
    front, sep, body = text.replace("\r\n", "\n").partition("\n---\n")
    lines = front.split("\n")
    require(sep and len(lines) >= 5 and lines[:2] == ["---", "schema_version: 1"] and lines[2].startswith("topic: ") and lines[3] == "entries:", "invalid topic header")
    topic = json.loads(lines[2][7:])
    parts = re.split(r"^<!-- claudex-entry:([a-z0-9][a-z0-9_-]{0,79}) -->\n", body, flags=re.MULTILINE)
    require(not parts[0].strip(), "unexpected unlabelled Markdown")
    bodies = dict(zip(parts[1::2], parts[2::2]))
    require(len(bodies) == len(parts[1::2]) == len(lines[4:]), "missing or duplicate body")
    entries = []
    for line in lines[4:]:
        require(line.startswith("  - "), "expected a topic entry")
        item = json.loads(line[4:])
        require(isinstance(item, dict) and item.get("topic") == topic and item.get("id") in bodies, "invalid entry locator")
        item["body"] = bodies.pop(item["id"]).strip()
        entries.append(validate(item, stored=True))
    return entries


def _visible(context, scope):
    require(scope in context.get("scopes", []), "outside configured scope")


def _channel(context):
    channel = context.get("channel")
    require(channel is None or (isinstance(channel, str) and channel in CHANNELS), "unknown write channel")
    require(channel is not None or context.get("actor") != "host", "host writes need a write channel")
    return channel


def _event_id(value, context):
    """CORE-12: a reserved event ID prefix belongs to exactly one write channel."""
    event = label(value, "event_id")
    for prefix, channel in RESERVED_EVENT_PREFIXES.items():
        require(not event.startswith(prefix) or (channel is not None and _channel(context) == channel),
                "event ID prefix is reserved for another write channel")
    return event


def _admit(item, reviews, context):
    """Rules for text arriving through a write channel; committed topic files keep parsing as before."""
    require(not INVISIBLE.search(canonical([item, reviews])), "invisible or control character in candidate fields")
    require(not CREDENTIAL.search(canonical([item, reviews])), "remove contact details or credential-like content")
    if _channel(context) in {"mcp", "inbox", "agent-cli"}:
        folded = [unicodedata.normalize("NFKC", text).casefold() for text in (item["source_ref"], *item["tags"])]
        require(not folded[0].startswith("claude-code:") and not {"claude-code", "auto-capture"} & set(folded[1:]),
                "Claude Code provenance is reserved for its hooks")


def _atomic(path, text):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(not path.is_symlink(), "symlink destination")
    fd, tmp = tempfile.mkstemp(prefix=".neuron-hands-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def _save(path, row):
    _atomic(path, canonical(row) + "\n")


def _load(path):
    require(path.is_file() and not path.is_symlink(), "record not found")
    return json.loads(path.read_text(encoding="utf-8"))


def _private(repo):
    path = gitstore.private_dir(repo) / "pool"
    require(not path.is_symlink(), "invalid private directory")
    path.mkdir(mode=0o700, exist_ok=True)
    return path


def _record(repo, event):
    return _private(repo) / ("event-" + label(event, "event_id") + ".json")


def _version(repo):
    return gitstore.head(repo).strip()


def _files(repo, version):
    # During the migration entries may still sit in the legacy memory/ folder.
    paths = gitstore.git(repo, "ls-tree", "-r", "--name-only", version, "--", *layout.MEMORY_DIRS, *layout.LEGACY_DIRS)
    return [p for p in paths.splitlines() if layout.is_topic_path(p)]


def _blob(repo, version, path):
    return gitstore.git(repo, "show", f"{version}:{path}")


def _texts(repo, version, paths):
    """[(path, text)] at version, read with one git call instead of one per file."""
    if not paths:
        return []
    data = gitstore.git_bytes(repo, "cat-file", "--batch", data="".join(f"{version}:{p}\n" for p in paths).encode())
    texts, offset = [], 0
    for path in paths:
        end = data.index(b"\n", offset)
        header = data[offset:end].split()
        require(len(header) == 3 and header[1] == b"blob", "invalid Git topic object")
        offset = end + 1 + int(header[2])
        texts.append((path, data[end + 1:offset].decode("utf-8")))
        offset += 1
    return texts


def _find(repo, version, entry_id, hint):
    paths = _files(repo, version)
    if hint in paths:
        paths.remove(hint)
        paths.insert(0, hint)
    result = None
    for path, text in _texts(repo, version, paths):
        for item in parse_topic(text):
            if item["id"] == entry_id:
                require(result is None, "duplicate stable ID in committed data")
                result = (path, item)
    return result


def trust(item):
    """An entry's trust level (layout.trust_of reads entries stored before the levels)."""
    return layout.trust_of(item)


def basis(item):
    """An entry's basis (layout.basis_of reads entries stored without one)."""
    return layout.basis_of(item)


def tiers(repo, scopes):
    """Active entries at HEAD in the given scopes, counted per trust level, plus the disputed ones (hook-status)."""
    counts = dict.fromkeys((*TRUST, "disputed"), 0)
    version = _version(repo)
    for _, text in _texts(repo, version, _files(repo, version)):
        for item in parse_topic(text):
            if item["status"] == "active" and item["scope"] in scopes:
                counts[trust(item)] += 1
                counts["disputed"] += bool(item.get("disputed"))
    return counts


def _state(item):
    """The stored trust state (TRUST_STATE) of an entry; one stored before it reads its level as the base."""
    if "trust_base" in item:
        state = {"trust_base": item["trust_base"]}
    else:
        state = {"trust_base": trust(item)}
    if state["trust_base"] == "verified":
        state["trust_prior"] = item.get("trust_prior", "provisional")
    if item.get("trust_after"):
        state["trust_after"] = item["trust_after"]
    return state


def _approved_state(item):
    """What approvals gave an entry (its base and fallback), leaving out where its feedback count starts."""
    return {k: v for k, v in _state(item).items() if k != "trust_after"}


def _authority(state):
    """What the owner's approvals alone give: the base, or for a verified base the level it falls back to."""
    return state.get("trust_prior", "provisional") if state["trust_base"] == "verified" else state["trust_base"]


def _marker(item):
    """A new approval counts only feedback recorded after it: the newest record so far marks the start."""
    log = item.get("feedback", [])
    return {"trust_after": log[-1]["event_id"]} if log else {}


def _context_key(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def evaluate(state, log):
    """(level, disputed) from a trust state and the feedback log (docs/pool.md#trust).

    Only records after trust_after count (all of them when rotation dropped it). Promotion to verified: attributable
    passes with evidence (effect +) from TRUST_CONTEXTS distinct contexts with no attributable error after the
    earliest of them. Demotion: as many errors (effect -) from distinct contexts after the promotion or approval;
    verified falls back to the level before it, and the entry is marked disputed so the agent asks the owner. A
    confirmed or provisional entry that keeps failing keeps its level and is marked disputed. One error alone
    changes nothing; unknown and inapplicable outcomes count for neither."""
    level = state["trust_base"]
    prior = _authority(state)
    ids = [r["event_id"] for r in log]
    after = state.get("trust_after")
    records = log[ids.index(after) + 1:] if after in ids else log
    passes, errors, owner_errors, disputed = set(), set(), set(), False
    for record in records:
        key = _context_key(record["context"])
        owner = "channel" not in record
        if record["effect"] == "+":
            # An agent's own pass never verifies: a host cannot promote what it proposed (G-03, C-02).
            if owner:
                passes.add(key)
            if level != "verified" and len(passes) >= TRUST_CONTEXTS:
                prior, level, disputed = level, "verified", False
                passes, errors, owner_errors = set(), set(), set()
        elif record["effect"] == "-":
            passes = set()
            errors.add(key)
            if owner:
                owner_errors.add(key)
            if len(errors) >= TRUST_CONTEXTS:
                # Flagged, never hidden: the agent asks the owner (search keeps a disputed rule in formal lookups).
                disputed = True
            if level == "verified" and len(owner_errors) >= TRUST_CONTEXTS:
                level, errors, owner_errors = prior, set(), set()
    return level, disputed


def _settle_trust(item, row, context, current):
    """Set the trust fields an applied write gives item; current is the stored entry it replaces (full, or None).

    candidate/long-term: an owner channel's approval gives confirmed, auto-apply provisional (whatever the basis or
    channel), a passing verifier receipt verified, except for an external method, which only real use verifies; a
    gate-free revision keeps the state. confirm: the owner's confirmation. undo: the snapshot's state. Feedback, its
    revert and disable keep the state; every write recomputes the level from the log (evaluate)."""
    intent = row["intent"]
    if intent == "undo":
        state = dict(row["trust_state"]) if isinstance(row.get("trust_state"), dict) else (
            _state(current) if current else {"trust_base": "provisional"})
    elif intent == "confirm":
        state = {"trust_base": "confirmed", **_marker(item)}
    elif intent not in {"candidate", "long-term"}:
        state = _state(current) if current else {"trust_base": "provisional"}
        if intent == "feedback-revert" and current and state.get("trust_after") == row.get("reverts"):
            # The record the last approval followed is reverted: the one before it marks the start instead.
            ids = [r["event_id"] for r in current.get("feedback", [])]
            del state["trust_after"]
            if row["reverts"] in ids and ids.index(row["reverts"]):
                state["trust_after"] = ids[ids.index(row["reverts"]) - 1]
    else:
        receipt = bool(row.get("verification")) and item.get("basis") != "external-method"
        if row.get("auto") and current and not receipt:
            state = _state(current)
        else:
            level = "confirmed" if not row.get("auto") and _channel(context) in OWNER_CHANNELS else "provisional"
            if receipt:
                kept = _authority(_state(current)) if current else "provisional"
                state = {"trust_base": "verified", "trust_prior": max(level, kept, key=TRUST.index)}
            else:
                state = {"trust_base": level}
            state.update(_marker(item))
    for key in ("trust", "disputed", *TRUST_STATE):
        item.pop(key, None)
    item.update(state)
    item["trust"], disputed = evaluate(state, item.get("feedback", []))
    if disputed:
        item["disputed"] = True
    return item


def _content(item):
    return {k: v for k, v in item.items() if k not in SYSTEM} if item else None


def _diff(before, after):
    def pretty(obj):
        # Split on "\n" only so text holding U+2028 or U+0085 stays on its line.
        return [line + "\n" for line in json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True).split("\n")] if obj else []
    return "".join(difflib.unified_diff(pretty(before), pretty(after), "current", "proposal"))


def _junction(path):
    """RESTORE-7: Path.is_junction exists only from Python 3.12; the junction tag is read from lstat instead."""
    try:
        return getattr(os.lstat(path), "st_reparse_tag", 0) == stat.IO_REPARSE_TAG_MOUNT_POINT
    except OSError:
        return False


def _target(repo, path):
    """A working-tree path whose every folder is a real one: no link or junction anywhere below the pool."""
    target, current = repo / path, repo
    for part in Path(path).parts:
        current = current / part
        require(not current.is_symlink() and not _junction(current), "unsafe topic path")
    require(target.resolve().is_relative_to(repo.resolve()), "unsafe topic path")
    return target

def _entries(repo, version, path):
    if path not in _files(repo, version):
        return []
    return parse_topic(_blob(repo, version, path))


def _siblings(repo, version, item):
    """Entries sharing the candidate's topic file: its destination and, during the migration, its legacy file."""
    paths = dict.fromkeys(filter(None, (layout.destination(item), layout.legacy_destination(item))))
    return [e for path in paths for e in _entries(repo, version, path)]


def _index(repo, version, changes):
    """MEMORY.md for the topic files that applying changes to version leaves (design 2.4)."""
    texts = dict(_texts(repo, version, _files(repo, version))) | changes
    return layout.memory_index((path, e) for path, text in texts.items() if text is not None for e in parse_topic(text))


def _match(repo, version, item, context):
    found = _find(repo, version, item["id"], layout.destination(item))
    if found:
        _visible(context, found[1]["scope"])
    return found


def _scoped_match(repo, version, item, context):
    """CORE-9: an ID held only outside the caller's scopes reads as absent; report the hidden conflict."""
    found = _find(repo, version, item["id"], layout.destination(item))
    if found and found[1]["scope"] not in context.get("scopes", []):
        return None, True
    return found, False


def _public(row):
    reply = {k: row[k] for k in ("event_id", "canonical_event", "id", "status", "version", "duplicate_of") if k in row}
    if row.get("status") == "pending":
        # Decision E: why a candidate waits. gates is the owner's to decide; incomplete is the proposer's to fix.
        reply.update({k: row[k] for k in ("gates", "incomplete", "apply_error") if row.get(k)})
    return reply


def _event(repo, event, context):
    path = _record(repo, event)
    # FU-54: say where to look, without echoing the event ID.
    require(path.is_file() and not path.is_symlink(),
            "no candidate has this event_id; check the event_id with pending, or propose the candidate first")
    row = _load(path)
    _visible(context, row["entry"]["scope"])
    if row.get("original"):
        _visible(context, row["original"]["scope"])
    return row


def _preview(repo, row, context):
    current = _version(repo)
    item = row["entry"]
    # CORE-9: a conflicting candidate never shows the entry its proposer could not see.
    found = None if row.get("conflict") else _match(repo, current, item, context)
    current_item = _content(found[1]) if found else None
    base_item = row["original"]
    view = {
        "event_id": row["event_id"], "base": row["base"], "current": current,
        "original": base_item, "effective": current_item, "proposal": item,
        "diff": _diff(current_item, item), "base_diff": _diff(base_item, current_item),
        "scope": item["scope"], "source_ref": item["source_ref"],
        "reviews": row.get("reviews", []), "status": row["status"], "review_reason": row.get("review_reason"),
    }
    if row.get("conflict"):
        view["conflict"] = row["conflict"]
    if row.get("channel"):
        view["channel"] = row["channel"]
    if row.get("gates"):
        view["gates"] = row["gates"]
    view["digest"] = digest(view)
    return view


def _apply_prepared(repo, row, context):
    version = row["prepared"]
    _visible(context, row["entry"]["scope"])
    current = _version(repo)
    # Design 4.5: Agents Neuron Hands' own commits are logged, so commits made around it can be shown.
    # The log row lands before HEAD moves: a hook reading HEAD in between still finds it,
    # and a logged commit HEAD never reaches is never shown.
    # Decision E: a candidate that passed every review gate applies as auto-apply; auto-promotion is the kind
    # older pools logged for receipt-backed promotions and stays readable.
    # 2026-12-07 trust levels: an owner confirmation, and feedback that promotes or demotes, have their own kinds.
    kind = row.get("trust_kind") or (row["intent"] if row["intent"] in {"feedback", "feedback-revert"} else (
        "revert" if row["intent"] in {"disable", "undo"} else "auto-apply" if row.get("auto") else "approval"))
    detail = {"event_id": row["event_id"], "id": row["id"], **({"channel": row["channel"]} if row.get("channel") else {})}
    if current == row["base"]:
        require(gitstore.clean(repo), "working tree changed; preserve and review local edits")
        gitstore.record_commits(repo, [version], kind, **detail)
        gitstore.git(repo, "merge", "--ff-only", version)
    else:
        require(gitstore.git(repo, "merge-base", current, version) == version,
                "approval interrupted and HEAD changed; review the candidate again")
        gitstore.record_commits(repo, [version], kind, **detail)
    row["version"] = version
    row["status"] = "approved"
    _save(_record(repo, row["event_id"]), row)
    return _public(row)


def _approve(repo, row, context, review_digest):
    if row["status"] == "prepared":
        require(review_digest == row["review_digest"], "approval receipt mismatch")
        return _apply_prepared(repo, row, context)
    if row["status"] == "approved" or (row["status"] == "duplicate" and "review_digest" in row):
        require(review_digest == row["review_digest"], "approval receipt mismatch")
        return _public(row)
    require(row["status"] == "pending", "candidate is not pending")
    view = _preview(repo, row, context)
    # FU-54: a missing digest is a skipped preview, not a changed one.
    require(isinstance(review_digest, str) and review_digest,
            "digest missing; run preview for this event_id and pass its digest")
    if view["digest"] != review_digest and _head_moved(row, view):
        # FU-62: the digest is the preview taken before HEAD moved and the entry has not changed since, as when
        # another approval won the race; say so now rather than after one more preview.
        seen = {k: v for k, v in view.items() if k != "digest"} | {"current": view["base"]}
        require(digest(seen) != review_digest, HEAD_MOVED)
    require(view["digest"] == review_digest, "preview changed; review the current diff")
    require(not row.get("conflict"), "the ID exists in another scope; rebase to a new ID")
    if row.get("remove"):
        return _remove(repo, row, context, view, review_digest)
    if (not row.get("trust_only") and view["effective"] == row["entry"]
            and _match(repo, view["current"], row["entry"], context)[0] == layout.destination(row["entry"])):
        # CORE-5: nothing would change, so record the decision without an empty commit.
        row.update(status="duplicate", version=view["current"], review_digest=review_digest, reviewed_at=now())
        _save(_record(repo, row["event_id"]), row)
        return _public(row)
    # FU-62: only HEAD moved; the entry is as the candidate saw it, so rebase or batch review take it as is.
    require(not _head_moved(row, view), HEAD_MOVED)
    require(view["base"] == view["current"], "base changed; review three-way diff and explicitly rebase")
    require(gitstore.clean(repo), "working tree or index changed; preserve local changes and retry")
    item = dict(row["entry"])
    try:
        promotable(item)
    except ValueError as exc:
        # FU-19: the same next step the propose warning names.
        raise ValueError(f"{exc}; revise it with rebase, then preview and approve again") from None
    if item.get("supersedes"):
        prior = _find(repo, view["base"], item["supersedes"], "")
        require(prior and prior[1]["scope"] == item["scope"] and prior[1]["status"] != "active",
                "review retirement of the superseded entry first")
    for source_id in item.get("derived_from", []):
        # Decision B: sources stay as they are (active is fine); each must exist and be readable wherever the
        # entry is. Hidden and absent IDs get the same answer (CORE-9).
        source = _find(repo, view["base"], source_id, "")
        require(source and source[1]["scope"] in {"global", item["scope"]},
                f"derived_from names {source_id}, which is not an entry visible in scope {item['scope']}")
    path = layout.destination(item)
    source = _find(repo, view["base"], item["id"], path)
    item["proposed_at"] = row["proposed_at"]
    item["approved_at"] = now()
    before = trust(source[1]) if source else None
    _settle_trust(item, row, context, source[1] if source else None)
    if row["intent"] == "confirm":
        row["trust_kind"] = "confirm"
    elif before != "verified" and item["trust"] == "verified" and row["intent"] in {"feedback", "feedback-revert"}:
        row["trust_kind"] = "verify"
    elif before == "verified" and item["trust"] != "verified" and row["intent"] in {"feedback", "feedback-revert"}:
        row["trust_kind"] = "demote"
    row["applied_trust"] = [item["trust"], bool(item.get("disputed"))]
    validate(item, stored=True)
    changes = {}
    if source and source[0] != path:
        # Design 2.6: the commit moves the entry out of the file it actually sits in, legacy memory/ included.
        require(layout.source_allowed(*source),
                f"{source[0]} does not match the entry's topic and type; move the entry to its topic file before approval")
        remaining = [e for e in _entries(repo, view["base"], source[0]) if e["id"] != item["id"]]
        changes[source[0]] = format_topic(remaining) if remaining else None
    others = [e for e in _entries(repo, view["base"], path) if e["id"] != item["id"]]
    # CORE-2: the destination's file name and folder agree with the topic, type and domain of every entry in it.
    require(all(layout.destination(e) == path for e in others),
            f"{path} holds entries of another topic, type or domain; move them before approval")
    changes[path] = format_topic(others + [item])
    require(item in parse_topic(changes[path]), "topic file would not parse back to the reviewed entry")
    # The derived index travels in the same commit, built from blobs rather than CRLF working files.
    changes["MEMORY.md"] = _index(repo, view["base"], changes)
    for name in changes:
        _target(repo, name)
    tree = layout.build_tree(repo, view["base"], changes)
    commit = gitstore.git(repo, "commit-tree", tree, "-p", view["base"], "-m", _subject(row))
    row.update(status="prepared", prepared=commit, review_digest=review_digest)
    _save(_record(repo, row["event_id"]), row)
    return _apply_prepared(repo, row, context)


HEAD_MOVED = "base changed (HEAD moved); rebase or use review, which rebases an unchanged entry for you"


def _remove(repo, row, context, view, review_digest):
    """An undo of the commit that created an entry: a commit without the entry, as it is at HEAD."""
    require(view["base"] == view["current"], "base changed; undo again")
    require(gitstore.clean(repo), "working tree or index changed; preserve local changes and retry")
    found = _match(repo, view["base"], row["entry"], context)
    require(found and _without_feedback(_content(found[1])) == _without_feedback(row["entry"]),
            "the entry changed after that commit; undo the later change first")
    remaining = [e for e in _entries(repo, view["base"], found[0]) if e["id"] != row["id"]]
    changes = {found[0]: format_topic(remaining) if remaining else None}
    changes["MEMORY.md"] = _index(repo, view["base"], changes)
    for name in changes:
        _target(repo, name)
    tree = layout.build_tree(repo, view["base"], changes)
    commit = gitstore.git(repo, "commit-tree", tree, "-p", view["base"], "-m", _subject(row))
    row.update(status="prepared", prepared=commit, review_digest=review_digest)
    _save(_record(repo, row["event_id"]), row)
    return _apply_prepared(repo, row, context)


def _head_moved(row, view):
    """HEAD moved past the candidate's base while its entry stayed as the candidate saw it."""
    return view["base"] != view["current"] and view["effective"] == row["original"] and not row.get("conflict")


def _subject(row):
    """FU-29: feedback and its revert read differently from an approval in git log."""
    if row["intent"] == "feedback":
        return f"Feedback {row['event_id']} on {row['id']}"
    if row["intent"] == "feedback-revert":
        return " ".join(["Revert feedback", *([row["reverts"]] if row.get("reverts") else []), "on", row["id"]])
    if row["intent"] == "disable":
        return "Disable " + row["id"]
    if row["intent"] == "undo":
        return f"Undo {row['undoes'][:12]} on {row['id']}"
    if row["intent"] == "confirm":
        return "Confirm " + row["id"]
    return "Review memory " + row["id"]


def _reviews(items):
    require(isinstance(items, list) and len(items) <= 5, "up to five reviewer reports")
    normalized = []
    for report in items:
        keys = {"reviewer", "specialty", "vote", "why", "evidence", "counterevidence"}
        require(isinstance(report, dict) and set(report) == keys, "invalid reviewer report")
        normalized.append({k: string(v, k, empty=k in {"evidence", "counterevidence"}, maximum=2048)
                           for k, v in report.items()})
        require(report["vote"] in {"support", "oppose", "abstain"}, "invalid advisory vote")
    require(len({r["reviewer"] for r in normalized}) == len(normalized), "reviewer identifiers must be distinct")
    return normalized


def _texts_of(item):
    """Every free-text field of an entry, method fields included, for the sensitive gate."""
    texts = [item.get(k) for k in ("title", "body", "why", "applies", "excludes", "evidence", "background",
                                    "purpose", "source_ref")]
    texts += list((item.get("method") or {}).values()) + list(item.get("tags", [])) + list(item.get("refs", []))
    texts += [x for values in (item.get("context") or {}).values() for x in values]
    return [unicodedata.normalize("NFKC", t) for t in texts if isinstance(t, str) and t]


def _title_key(item):
    """The title's letters, marks and digits (hook._normal), so punctuation or spacing never makes a new title."""
    folded = unicodedata.normalize("NFKC", item["title"]).casefold()
    return "".join(c for c in folded if unicodedata.category(c)[0] in "LMN") or folded.strip()


def _gates(repo, version, row):
    """Owner decision E: the review gates a candidate hits, in GATES order; empty when it may apply at once.

    sensitive: secret, personal-data or redaction shapes, or text that gives the reading agent instructions.
    conflict: it changes an existing rule, collides with another active entry, retires an active one, holds an
    ID from a scope the proposer cannot see, or another open candidate wants the same ID differently.
    external: content from outside the owner's conversations (source_kind external, or the inbox channel).
    """
    item, original = row["entry"], row["original"]
    gates = []
    texts = _texts_of(item)
    if any(p.search(t) for p in SENSITIVE for t in texts) or any(AGENT_DIRECTIVE.search(t) for t in texts):
        gates.append("sensitive")
    conflict = bool(row.get("conflict"))
    if original and any(item.get(k) != original.get(k) for k in RULE_FIELDS):
        conflict = True
    # The stored entry as read: an entry stored without basis reads by layout.basis_of (review finding 2026-12-07).
    # Rows saved before original_read existed fall back to the content alone, which reads as confirmed.
    was = row.get("original_read") or ({"basis": basis(original), "trust": trust(original)} if original else None)
    if original and item.get("basis", was["basis"]) != was["basis"]:
        # Condition 1: what the entry rests on (an observed outcome, the owner's decision, an inference) is the
        # owner's to change, like the rule itself.
        conflict = True
    if original and was["trust"] != "provisional" and set(item.get("tags", [])) - set(original.get("tags", [])):
        # Tags are bilingual aliases weighted above the title: widening where a confirmed or verified rule matches
        # is the owner's to decide, like its applicability.
        conflict = True
    if not conflict and (item.get("supersedes") or item["status"] == "active"):
        # A project entry meets global ones and its own scope; a global entry meets every scope's entries.
        key, scopes = _title_key(item), None if item["scope"] == "global" else {"global", item["scope"]}
        for _, text in _texts(repo, version, _files(repo, version)):
            for other in parse_topic(text):
                if other["status"] != "active" or other["id"] == item["id"]:
                    continue
                if other["id"] == item.get("supersedes") or (
                        item["status"] == "active" and (scopes is None or other["scope"] in scopes)
                        and _title_key(other) == key):
                    conflict = True
    if not conflict:
        for path in _private(repo).glob("event-*.json"):
            other = _load(path)
            # An incomplete draft cannot be approved as it is, so a completed resend of it is no conflict.
            if (other["event_id"] != row["event_id"] and other.get("id") == row["id"] and "original" in other
                    and other["status"] in {"pending", "prepared"} and not other.get("incomplete")
                    and _without_feedback(other["entry"]) != _without_feedback(item)):
                conflict = True
                break
    if conflict:
        gates.append("conflict")
    if item["source_kind"] == "external" or row.get("channel") == "inbox":
        gates.append("external")
    return gates


def _verification(repo, row):
    """A verifier receipt authorized for the entry (authorize), recorded with the apply; never required."""
    item = row["entry"]
    policy = _private(repo) / ("policy-" + item["id"] + ".json")
    try:
        config = _load(policy) if policy.exists() else None
        path = Path(config["receipt_file"]) if config and config.get("scope") == item["scope"] else None
        if path is None or not path.is_file() or path != path.resolve() or path.stat().st_size > 16384:
            return None
        proof = _load(path)
    except (ValueError, OSError, KeyError, TypeError):
        return None
    expected = {"id": item["id"], "scope": item["scope"], "base": row["base"], "entry_digest": digest(item)}
    if (not isinstance(proof, dict) or any(proof.get(k) != v for k, v in expected.items())
            or proof.get("passed") is not True or not isinstance(proof.get("evidence"), str)
            or not proof["evidence"].strip()):
        return None
    return {"receipt_digest": digest(proof), "evidence": proof["evidence"]}


def _auto(repo, row, context):
    """Owner decision E: apply a candidate at once unless it hits a review gate (_gates).

    A candidate that cannot be approved yet (promotable) stays pending as incomplete, which is not a gate: the
    agent revises it. A base behind HEAD is rebased when the entry has not changed since; otherwise that is a
    conflict. Returns True when the candidate was applied."""
    if row["intent"] not in {"candidate", "long-term"}:
        return False
    if context.get("no_auto"):
        row["no_auto"] = True
    view = _preview(repo, row, context)
    stale = view["base"] != view["current"]
    if stale and _head_moved(row, view):
        _rebase(repo, row, context, {"digest": view["digest"]})
        row["rebases"][-1]["by"] = "auto"
        stale = False
    gates = _gates(repo, row["base"], row)
    if stale and "conflict" not in gates:
        # The entry changed after the candidate's base: the owner decides on the three-way diff.
        gates.insert(len([g for g in gates if g == "sensitive"]), "conflict")
    row["gates"] = gates
    try:
        promotable(row["entry"])
        row.pop("incomplete", None)
    except ValueError as exc:
        row["incomplete"] = str(exc)
    _save(_record(repo, row["event_id"]), row)
    if gates or row.get("incomplete") or row.get("no_auto"):
        return False
    verification = _verification(repo, row)
    if verification:
        row["verification"] = verification
    row["auto"] = True
    _approve(repo, row, context, _preview(repo, row, context)["digest"])
    return True


def _promote(repo, row, context):
    """CORE-10: a failed automatic apply leaves the saved candidate pending and says so."""
    try:
        _auto(repo, row, context)
    except (ValueError, OSError) as exc:
        saved = _load(_record(repo, row["event_id"]))
        if saved["status"] == "pending" and not saved.get("gates"):
            # Kept for settle to retry; a dirty working tree is the usual cause.
            saved["apply_error"] = str(exc).splitlines()[0][:200] if str(exc) else type(exc).__name__
            _save(_record(repo, row["event_id"]), saved)
        return _public(saved) | {"promotion": "failed"}
    return _public(row)


def _settle(repo, context):
    """Run the gates on open candidates that predate them, or whose apply failed (a dirty tree, say).

    A candidate the owner kept for review (no_auto) or one already gated is left as it is."""
    results = []
    for path in sorted(_private(repo).glob("event-*.json")):
        row = _load(path)
        if (row["status"] != "pending" or "original" not in row or row.get("intent") not in {"candidate", "long-term"}
                or row.get("gates") or row.get("no_auto") or not _listed(row, context)):
            continue
        row.pop("apply_error", None)
        results.append(_promote(repo, row, context))
    counts = {}
    for reply in results:
        state = ("gated" if reply.get("gates") else "failed" if reply.get("promotion") else
                 "incomplete" if reply.get("incomplete") else reply["status"])
        counts[state] = counts.get(state, 0) + 1
    return {"version": _version(repo), "results": results, "counts": counts}


def _warnings(item):
    """Why a candidate cannot be approved yet, as propose and review-plan show it; empty when it can."""
    warnings = []
    try:
        promotable(item)
    except ValueError as exc:
        warnings.append(f"not approvable yet: {exc}; revise it with rebase before approving")
    missing = [key for key in PROVENANCE if key not in item]
    if missing:
        # Only an entry stored before decision B lacks them; _submit refuses a new ID without both.
        warnings.append(f"{' and '.join(missing)} missing; this older entry still passes, but add where it was "
                        "first learned (background) and what following it achieves (purpose) when you next revise it")
    return warnings


def _separators(item):
    """FU-12: a note, not a refusal, when text fields hold U+2028/U+2029; names the fields, never the text."""
    def marked(value):
        return isinstance(value, str) and ("\u2028" in value or "\u2029" in value)

    fields = set()
    for key, value in item.items():
        if marked(value) or (key in {"tags", "links"} and isinstance(value, list) and any(map(marked, value))):
            fields.add(key)
        elif key in {"method", "code_ref"} and isinstance(value, dict):
            fields.update(f"{key}.{name}" for name, text in value.items() if marked(text))
    fields = sorted(fields)
    if not fields:
        return []
    verb = "holds" if len(fields) == 1 else "hold"
    return [f"{', '.join(fields)} {verb} U+2028 or U+2029 line separators; they are kept as written (topic front "
            "matter and review-plan show them escaped as \\u2028/\\u2029); replace them with a line break if "
            "that was meant"]


def _propose(repo, context, args):
    """Propose takes drafts (design: promotability is checked at approval); a reply warns when one cannot pass yet."""
    result = _submit(repo, context, args)
    if result.get("status") in {"pending", "returned"}:
        item = validate(args["entry"])
        warnings = _warnings(item) + _separators(item)
        if warnings:
            result["warnings"] = warnings
    return result


def _provenance(item, original):
    """Decision B: a new entry records where it was first learned and what following it achieves.

    A revision keeps the provenance it has; an older entry without it can still be revised or disabled.
    """
    if original is None:
        for key in PROVENANCE:
            require(key in item, f"missing {key}")
        # Condition 1 (2026-12-07): say what the entry rests on.
        require("basis" in item, "missing basis; set it to one of " + ", ".join(BASIS) + " (docs/pool.md#basis)")
    else:
        dropped = [key for key in (*PROVENANCE, "derived_from", "refs") if key in original and key not in item]
        require(not dropped, f"keep {', '.join(dropped)} when revising; edit the text instead of removing it")
    if item["type"] in CONTEXT_TYPES and (original is None or original["type"] not in CONTEXT_TYPES
                                          or "refs" in original or "refs" in item):
        # Condition 3: a new context entry (or one following the rule) points at the project's documents; one
        # stored before the rule without refs can still be revised or disabled.
        require("refs" in item, f"{item['type']} needs refs: list the project's authoritative documents (relative "
                                "paths or https URLs); the project files stay the authority (docs/pool.md#context-refs)")
        require(len(item["body"]) <= CONTEXT_BODY,
                f"{item['type']} body holds at most {CONTEXT_BODY} characters of necessary context; point at the "
                "project's documents with refs and propose reusable decisions or lessons as their own entries "
                "(docs/pool.md#context-refs)")


def _submit(repo, context, args):
    require(isinstance(args, dict) and set(args) <= {"event_id", "entry", "intent", "reviews", "ambiguous", "base"}, "unknown proposal fields")
    event = _event_id(args.get("event_id"), context)
    item = validate(args.get("entry"))
    _visible(context, item["scope"])
    intent = args.get("intent", "candidate")
    require(isinstance(intent, str) and intent in {"candidate", "once", "long-term"}, "invalid intent")
    reviews = _reviews(args.get("reviews", []))
    _admit(item, reviews, context)
    require(isinstance(args.get("ambiguous", False), bool), "ambiguous must be boolean")
    fingerprint = digest([item, intent, reviews, args.get("ambiguous", False), args.get("base")])
    path = _record(repo, event)
    if path.exists():
        row = _event(repo, event, context)
        require(row["fingerprint"] == fingerprint, "event already exists with different contents; use a new event ID")
        if row["status"] == "pending" and not row.get("gates"):
            return _promote(repo, row, context)
        return _public(row)
    version = _version(repo)
    base = args.get("base", version)
    require(isinstance(base, str) and REVISION.fullmatch(base)
            and gitstore.git(repo, "merge-base", base, version) == base, "invalid proposal base")
    found, hidden = _scoped_match(repo, base, item, context)
    original = _content(found[1]) if found else None
    read = {"basis": basis(found[1]), "trust": trust(found[1])} if found else None
    if original and "basis" in original and "basis" not in item:
        # A revision that leaves basis out keeps the stored one; changing it is a conflict (_gates).
        item["basis"] = original["basis"]
    _provenance(item, original)
    if original and original.get("feedback"):
        # CORE-8: fit the log here so the reviewed diff already shows any record a correction rotates out.
        item = _rotate(dict(item, feedback=original["feedback"]), limit=ENTRY_LIMIT - SYSTEM_ROOM)
    # CORE-5: content identical to HEAD is a duplicate whatever base the proposer saw.
    current, hidden_now = (found, hidden) if base == version else _scoped_match(repo, version, item, context)
    # A corrected classification or scope is high impact and needs a fresh human review.
    status, duplicate_of = ("task-only" if intent == "once" else "pending"), None
    if status == "pending" and current:
        if _without_feedback(_content(current[1])) == _without_feedback(item):
            status = "duplicate"
    elif status == "pending":
        for other in _siblings(repo, version, item):
            prior = _without_feedback(_content(other))
            if prior["scope"] == item["scope"] and prior | {"id": item["id"]} == _without_feedback(item):
                # FU-62: the same content under another ID; the reply names the entry that already holds it.
                status, duplicate_of = "duplicate", prior["id"]
                break
    if status == "pending":
        # Identical, still-open candidates share one review even if two
        # equivalent events arrive from different hosts or bases.
        for previous in _private(repo).glob("event-*.json"):
            prev = _load(previous)
            if (prev["status"] in {"pending", "prepared"} and prev["intent"] == intent
                    and _without_feedback(prev["entry"]) == _without_feedback(item)
                    and prev["reviews"] == reviews and prev["ambiguous"] == args.get("ambiguous", False)):
                # Store an event alias to preserve collision/replay checks.
                _save(path, {"event_id": event, "id": item["id"], "status": "duplicate",
                             "canonical_event": prev["event_id"], "entry": item,
                             "fingerprint": fingerprint, "channel": _channel(context)})
                return _public(_load(path))
    # The channel stays outside the entry and the fingerprint; only review shows it.
    row = {"event_id": event, "id": item["id"], "entry": item, "original": original,
           "status": status, "intent": intent, "reviews": reviews, "base": base,
           "ambiguous": args.get("ambiguous", False), "fingerprint": fingerprint, "proposed_at": now(),
           "channel": _channel(context)}
    if read:
        row["original_read"] = read
    if status == "duplicate":
        row["version"] = version
        if duplicate_of:
            row["duplicate_of"] = duplicate_of
    if hidden or hidden_now:
        # Private to the owner's review; the reply shows only the conflict gate, never the entry (CORE-9, decision E).
        row["conflict"] = "id-outside-scope"
    _save(path, row)
    if status == "pending":
        return _promote(repo, row, context)
    return _public(row)
def _reviewed_write(repo, context, event, original, item, kind, fingerprint, **extra):
    version = _version(repo)
    row = {"event_id": event, "id": item["id"], "entry": item, "original": original,
           "status": "pending", "intent": kind, "base": version, "reviews": [],
           "fingerprint": fingerprint, "proposed_at": now(), "ambiguous": False, "channel": _channel(context), **extra}
    _save(_record(repo, event), row)
    return _approve(repo, row, context, _preview(repo, row, context)["digest"])


def _feedback(repo, context, args):
    event = _event_id(args.get("event_id"), context)
    entry_id = label(args.get("id"), "id")
    fingerprint = digest(args)
    if _record(repo, event).exists():
        row = _event(repo, event, context)
        require(row.get("intent") == "feedback" and row["fingerprint"] == fingerprint, "event already used")
        if row["status"] == "prepared":
            return _apply_prepared(repo, row, context)
        if row["status"] == "pending":
            return _approve(repo, row, context, _preview(repo, row, context)["digest"])
        if row["status"] == "approved" and _revoked(repo, event, row["id"]):
            # FU-29: a reverted record is not in effect, so its replay does not report it approved.
            return _public(row) | {"status": "revoked"}
        return _public(row)
    version = args.get("version")
    require(isinstance(version, str) and REVISION.fullmatch(version), "full used commit required")
    current = _version(repo)
    require(gitstore.git(repo, "merge-base", current, version) == version, "unknown usage version")
    old = _find(repo, version, entry_id, "")
    found = _find(repo, current, entry_id, "")
    require(old and found, "experience not available")
    _visible(context, old[1]["scope"])
    _visible(context, found[1]["scope"])
    original = _content(found[1])
    # Do not transfer old-version credit to a materially different method.
    require(_without_feedback(_content(old[1])) == _without_feedback(original)
            and original["status"] == "active", "experience changed; review applicability")
    outcome = args.get("outcome")
    require(isinstance(outcome, str) and outcome in {"pass", "error", "unknown", "inapplicable"}, "invalid feedback outcome")
    why = string(args.get("why"), "why")
    task = string(args.get("context"), "context", maximum=200)
    evidence = string(args.get("evidence", ""), "evidence", empty=True, maximum=2048)
    attributable = args.get("attributable", False)
    require(isinstance(attributable, bool), "attributable must be boolean")
    score = {"pass": "+", "error": "-"}.get(outcome, "=") if evidence and attributable else "="
    feedback = {"event_id": event, "version": version, "context": task, "outcome": outcome,
                "why": why, "evidence": evidence, "attributable": attributable, "effect": score}
    if _channel(context) not in OWNER_CHANNELS:
        # Review finding 2026-12-07: an agent's report is kept and shown, but never moves the level (evaluate).
        feedback["channel"] = _channel(context)
    for previous in original.get("feedback", []):
        if previous["event_id"] == event:
            require(previous == feedback, "feedback event already has different evidence")
            return {"event_id": event, "id": entry_id, "status": "duplicate",
                    "version": current, "effect": previous["effect"]}
    # FU-29: name the rule and the field, never the text.
    for field in ("context", "why", "evidence"):
        for kind, pattern in SECRET_KINDS:
            require(not re.search(pattern, feedback[field]), f"feedback field {field} contains {kind}; remove it")
    require(not SECRET.search(canonical(feedback)) and not CREDENTIAL.search(canonical(feedback)),
            "feedback contains credential-like content; remove it")
    item = _rotate(dict(original, feedback=[*original.get("feedback", []), feedback]), limit=ENTRY_LIMIT - SYSTEM_ROOM, keep=1)
    require(len(canonical(item).encode()) <= ENTRY_LIMIT - SYSTEM_ROOM,
            "feedback too long: with this record the entry would exceed 64 KiB; shorten why or evidence")
    # Feedback context becomes a search exclusion label, so it follows the candidate rule.
    require(not INVISIBLE.search(canonical(feedback)), "invisible or control character in feedback fields")
    reply = _reviewed_write(repo, context, event, original, item, "feedback", fingerprint) | {"effect": score}
    # The entry's trust after this record (docs/pool.md#trust): two passes may verify it, two errors dispute it.
    level = _load(_record(repo, event)).get("applied_trust")
    return reply | ({"trust": level[0], "disputed": level[1]} if level else {})


def _without_feedback(item):
    return {k: v for k, v in item.items() if k != "feedback"}


def _rotate(item, limit=ENTRY_LIMIT, keep=0):
    """CORE-8: drop the oldest feedback records until the entry fits; Git history keeps every dropped record.

    keep protects the newest records, so a new report is refused rather than rotated away.
    An inapplicable record is never dropped: its context is a search exclusion label (search._exclusions),
    and losing it would bring the entry back into the task it was reported unfit for."""
    log = list(item.get("feedback", []))
    while len(canonical(item).encode()) > limit:
        old = [i for i, f in enumerate(log[:len(log) - keep]) if f["outcome"] != "inapplicable"]
        if not old:
            break
        del log[old[0]]
        item = dict(item, feedback=log) if log else _without_feedback(item)
    return item


def _carry_feedback(row, entry, effective):
    """CORE-3: keep the current feedback log plus the feedback this candidate itself adds or removes.

    The log is fitted to the entry limit here, before review, never at approval (CORE-8)."""
    old = (row["original"] or {}).get("feedback", [])
    mine = row["entry"].get("feedback", [])
    log = [f for f in (effective or {}).get("feedback", []) if f in mine or f not in old]
    log += [f for f in mine if f not in old and f not in log]
    item = _without_feedback(entry)
    if log:
        item["feedback"] = log
    return _rotate(item, limit=ENTRY_LIMIT - SYSTEM_ROOM)


def _rebase(repo, row, context, args):
    require(row["status"] in {"pending", "returned", "prepared"}, "candidate is closed")
    preview = _preview(repo, row, context)
    require(args.get("digest") == preview["digest"], "rebase requires a fresh three-way preview")
    if row["status"] == "prepared" and gitstore.git(repo, "merge-base", preview["current"], row["prepared"]) == row["prepared"]:
        return _apply_prepared(repo, row, context)
    row.setdefault("rebases", []).append({"base": row["base"], "digest": args["digest"], "at": now()})
    revised = row["entry"]
    if "entry" in args:
        revised = validate(args["entry"])
        _visible(context, revised["scope"])
        _admit(revised, [], context)
    effective = preview["effective"]
    if row.get("conflict"):
        # CORE-9: the old ID belongs to an entry the proposer could not see; continue only under a new ID.
        require(revised["id"] != row["id"], "the ID exists in another scope; rebase to a new ID")
        found = _match(repo, preview["current"], revised, context)
        effective = _content(found[1]) if found else None
        del row["conflict"]
    else:
        require(revised["id"] == row["id"], "retain the stable ID when revising")
    if "entry" in args:
        if effective and "basis" in effective and "basis" not in revised:
            revised = dict(revised, basis=effective["basis"])
        _provenance(revised, effective)
    row.update(id=revised["id"], entry=_carry_feedback(row, revised, effective),
               base=preview["current"], original=effective, status="pending")
    _save(_record(repo, row["event_id"]), row)
    return _public(row)


def _undo_key(target):
    return "undo-" + digest(target)[:40]


def _revoked(repo, event, entry_id):
    """This device reverted the feedback event and the current entry no longer carries it."""
    path = _record(repo, _undo_key(event))
    if not path.exists() or _load(path).get("status") != "approved":
        return False
    found = _find(repo, _version(repo), entry_id, "")
    return not (found and any(f["event_id"] == event for f in found[1].get("feedback", [])))


def _undo_feedback(repo, context, args):
    target = label(args.get("event_id"), "event_id")
    why = string(args.get("why"), "why")
    key = _undo_key(target)
    path = _record(repo, key)
    if path.exists():
        undo = _event(repo, key, context)
        require(undo["intent"] == "feedback-revert", "event collision")
        if undo["status"] == "prepared":
            return _apply_prepared(repo, undo, context)
        if undo["status"] == "pending":
            return _approve(repo, undo, context, _preview(repo, undo, context)["digest"])
        return _public(undo)
    # Support undo on a fresh clone without a private event file.
    found = None
    version = _version(repo)
    for _, text in _texts(repo, version, _files(repo, version)):
        for entry in parse_topic(text):
            if entry["scope"] in context.get("scopes", []) and any(f["event_id"] == target for f in entry.get("feedback", [])):
                require(found is None, "ambiguous feedback event; review Git history")
                found = _content(entry)
    require(found is not None, "feedback not found in authorized scope")
    item = dict(found)
    remaining = [f for f in item["feedback"] if f["event_id"] != target]
    if remaining:
        item["feedback"] = remaining
    else:
        del item["feedback"]
    result = _reviewed_write(repo, context, key, found, item, "feedback-revert", digest([target, why]), reverts=target)
    undo = _load(path)
    undo["revert_reason"] = why
    _save(path, undo)
    return result


def _revoked_feedback(repo, context, args):
    """FU-29: feedback-revert removes a record from the entry; this device's undo events keep it listable, marked.
    A fresh clone has no undo events, so there only Git history shows reverted records."""
    revoked = []
    for path in sorted(_private(repo).glob("event-undo-*.json")):
        row = _load(path)
        if row.get("intent") != "feedback-revert" or row.get("status") != "approved" or not _listed(row, context):
            continue
        if args.get("id") and args["id"] != row["id"]:
            continue
        kept = row["entry"].get("feedback", [])
        revoked += [dict(f, id=row["id"], revoked=True, revert_reason=row.get("revert_reason"),
                         reverted_in=row.get("version")) for f in row["original"].get("feedback", []) if f not in kept]
    return revoked


def _resume(repo, row, context):
    """Finish an owner-requested write (disable, undo) that an earlier call left prepared or pending."""
    if row["status"] == "prepared":
        return _apply_prepared(repo, row, context)
    if row["status"] == "pending":
        return _approve(repo, row, context, _preview(repo, row, context)["digest"])
    return _public(row)


def _disable(repo, context, args):
    """Owner decision E: turn one entry off at the owner's request, in its own commit; undo turns it back on."""
    require(isinstance(args, dict) and set(args) <= {"event_id", "id", "why"}, "disable takes event_id, id and why")
    event = _event_id(args.get("event_id"), context)
    entry_id = label(args.get("id"), "id")
    why = string(args.get("why"), "why", maximum=2048)
    fingerprint = digest(["disable", entry_id, why])
    if _record(repo, event).exists():
        row = _event(repo, event, context)
        require(row.get("intent") == "disable" and row["fingerprint"] == fingerprint,
                "event already used; use a new event ID")
        return _resume(repo, row, context)
    found = _find(repo, _version(repo), entry_id, "")
    # CORE-9: an entry outside the caller's scopes reads as absent.
    require(found and found[1]["scope"] in context.get("scopes", []), "entry not found in the allowed scopes")
    original = _content(found[1])
    require(original["status"] != "superseded", "the entry is superseded; disable the entry that replaced it")
    return _reviewed_write(repo, context, event, original, dict(original, status="disabled"), "disable",
                           fingerprint, revert_reason=why)


def _trust_view(item):
    """The stored trust fields of an entry, so a commit that changes only them (confirm) is a change too."""
    return {k: item[k] for k in ("trust", "disputed", *TRUST_STATE) if k in item} if item else None


def entry_digest(item):
    """What review-plan shows for a provisional entry and confirm checks: its content without feedback."""
    return digest(_without_feedback(_content(item)))


def _confirm(repo, context, args):
    """Owner condition 1: the owner confirms a provisional (or disputed) entry as a rule to follow, in its own commit.

    Only an owner channel confirms (owner-cli, or owner-prompt through decide); confirmed is not verified. The digest
    is the one review-plan showed, so the owner confirms the content they saw."""
    require(isinstance(args, dict) and set(args) <= {"event_id", "id", "digest", "why"},
            "confirm takes event_id, id, digest and why")
    require(_channel(context) in OWNER_CHANNELS,
            "only the owner confirms an entry: run confirm in your own terminal, or let the owner type 確認 N and "
            "run decide (docs/pool.md#owner-choices)")
    event = _event_id(args.get("event_id"), context)
    entry_id = label(args.get("id"), "id")
    shown = args.get("digest")
    require(isinstance(shown, str) and shown, "digest missing; run review-plan and pass the entry's digest")
    why = string(args.get("why", "owner confirmed"), "why", maximum=2048)
    fingerprint = digest(["confirm", entry_id, shown])
    if _record(repo, event).exists():
        row = _event(repo, event, context)
        require(row.get("intent") == "confirm" and row["fingerprint"] == fingerprint,
                "event already used; use a new event ID")
        return _resume(repo, row, context)
    found = _find(repo, _version(repo), entry_id, "")
    require(found and found[1]["scope"] in context.get("scopes", []), "entry not found in the allowed scopes")
    stored = found[1]
    require(stored["status"] == "active", "only an active entry can be confirmed")
    require(entry_digest(stored) == shown, "the entry changed since it was shown; run review-plan again")
    require(trust(stored) != "verified" and (trust(stored) == "provisional" or stored.get("disputed")),
            "the entry is already confirmed or verified")
    original = _content(stored)
    reply = _reviewed_write(repo, context, event, original, dict(original), "confirm", fingerprint, trust_only=True,
                            review_reason=why)
    return reply | {"trust": "confirmed"}


def _changed(repo, parent, commit):
    """[(id, before, after)] full stored entries, for every entry whose content or trust differs between commits."""
    def entries(version):
        found = {}
        for _, text in _texts(repo, version, _files(repo, version)):
            for item in parse_topic(text):
                require(item["id"] not in found, "duplicate stable ID in committed data")
                found[item["id"]] = item
        return found
    before, after = entries(parent), entries(commit)

    def key(item):
        return (_content(item), _trust_view(item)) if item else None
    return [(k, before.get(k), after.get(k)) for k in sorted({*before, *after})
            if key(before.get(k)) != key(after.get(k))]


def _undone_since(repo, row):
    """A finished undo whose entry a later commit changed, even if a still later one put it back as the undo left
    it; a replay of such an undo is a new request, not the old reply."""
    current = _version(repo)
    if row.get("status") != "approved" or not isinstance(row.get("version"), str) or row["version"] == current:
        return False

    def state(version):
        found = _find(repo, version, row["id"], "")
        return _without_feedback(_content(found[1])) if found else None
    left = state(row["version"])
    later = gitstore.git(repo, "rev-list", "--reverse", f"{row['version']}..{current}").split()
    return any(state(commit) != left for commit in later)


def _undo(repo, context, args):
    """Owner decision E: put one entry back as it was before a commit, in a new commit; an undo can be undone.

    The commit is named directly or by the event that made it. It must change exactly one entry, and that entry must
    still be as the commit left it. Undoing the commit that created an entry removes the entry."""
    require(isinstance(args, dict) and set(args) <= {"commit", "target_event", "why"}
            and len({"commit", "target_event"} & set(args)) == 1, "undo takes commit or target_event, and why")
    why = string(args.get("why"), "why", maximum=2048)
    if "target_event" in args:
        target = _event(repo, label(args["target_event"], "target_event"), context)
        require(target.get("status") == "approved" and target.get("version"), "that event made no commit to undo")
        commit = target["version"]
    else:
        commit = args["commit"]
        require(isinstance(commit, str) and REVISION.fullmatch(commit), "a full commit ID is required")
    key = _undo_key(["undo", commit])
    while _record(repo, key).exists():
        row = _event(repo, key, context)
        require(row.get("intent") == "undo", "event collision")
        if not _undone_since(repo, row):
            return _resume(repo, row, context)
        # That undo was itself undone: this is a new request, checked against the memory as it is now.
        key = _undo_key(["undo", commit, row["version"]])
    version = _version(repo)
    try:
        known = gitstore.git(repo, "rev-parse", "--verify", "--quiet", commit + "^{commit}") == commit
    except ValueError:
        known = False
    require(known and gitstore.git(repo, "merge-base", version, commit) == commit,
            "that commit is not in this memory history")
    parents = gitstore.git(repo, "rev-list", "--parents", "-n", "1", commit).split()[1:]
    require(len(parents) == 1, "undo needs a commit with one parent; use revert-preview to restore a whole snapshot")
    scopes = context.get("scopes", [])
    changed = _changed(repo, parents[0], commit)
    require(changed, "that commit changes no entry")
    require(len(changed) == 1, "that commit changes more than one entry; use revert-preview to restore a whole snapshot")
    entry_id, before_full, after_full = changed[0]
    require(all(e["scope"] in scopes for e in (before_full, after_full) if e), "entry not found in the allowed scopes")
    before, after = _content(before_full), _content(after_full)
    # A commit that changed only the trust fields (a confirm) is undone by restoring the snapshot's trust state.
    trust_only = before is not None and before == after
    require(trust_only or not (before and after and _without_feedback(before) == _without_feedback(after)),
            "that commit changed only feedback; use feedback-revert with the feedback event_id")
    found = _find(repo, version, entry_id, "")
    current = _content(found[1]) if found else None
    require(not current or current["scope"] in scopes, "entry not found in the allowed scopes")
    # A later confirm, receipt verification or other change of the trust state counts as a later change too
    # (review finding 2026-12-07: undoing an earlier revision must not drop the owner's later confirm).
    require((current is None) == (after is None)
            and (after is None or _without_feedback(current) == _without_feedback(after))
            and (after is None or _approved_state(found[1]) == _approved_state(after_full))
            and (not trust_only or _state(found[1]) == _state(after_full)),
            "the entry changed after that commit; undo the later change first")
    fingerprint = digest(["undo", commit])
    if before is None:
        return _reviewed_write(repo, context, key, current, current, "undo", fingerprint,
                               remove=True, undoes=commit, revert_reason=why)
    item = dict(before)
    if current is not None:
        # Feedback recorded since is kept; feedback-revert removes a record.
        item = _without_feedback(before) | ({"feedback": current["feedback"]} if current.get("feedback") else {})
        item = _rotate(item, limit=ENTRY_LIMIT - SYSTEM_ROOM)
    # The entry gets back the trust state it had in that snapshot; its level is recomputed with the feedback kept.
    state = _state(before_full)
    earlier = {r["event_id"] for r in before_full.get("feedback", [])}
    kept = item.get("feedback", [])
    if not trust_only and any(r["event_id"] not in earlier for r in kept):
        # Review finding 2026-12-07: feedback recorded against the content being undone never counts for the
        # restored content. Keep the level the snapshot had and count only feedback recorded from now on.
        level = trust(before_full)
        state = {"trust_base": level, **({"trust_prior": _authority(_state(before_full))} if level == "verified" else {}),
                 "trust_after": kept[-1]["event_id"]}
    return _reviewed_write(repo, context, key, current, item, "undo", fingerprint, undoes=commit, revert_reason=why,
                           trust_state=state, **({"trust_only": True} if trust_only else {}))


def _listed(row, context):
    scopes = context.get("scopes", [])
    return row["entry"]["scope"] in scopes and (not row.get("original") or row["original"]["scope"] in scopes)


def _shown(value):
    """Review text with invisible characters escaped, so the owner sees what the stored text holds (design 2.11)."""
    if isinstance(value, str):
        return "".join(c if c in "\n\t" or unicodedata.category(c) not in {"Cc", "Cf", "Zl", "Zp"}
                       else "\\" + "u" + format(ord(c), "04x") for c in value)
    if isinstance(value, list):
        return [_shown(v) for v in value]
    if isinstance(value, dict):
        return {k: _shown(v) for k, v in value.items()}
    return value


def _review_digest(view):
    """Covers the candidate and the effective entry shown, not HEAD, so other approvals in a batch keep it valid."""
    return digest({k: v for k, v in view.items() if k not in {"base", "current", "digest"}})


def _session(row):
    """The Claude Code session a hook candidate came from (claude-code:<session>:<mark>:<turn>), else None."""
    parts = row["entry"]["source_ref"].split(":")
    if row.get("channel") == "claude-code-hook" and len(parts) == 4 and parts[0] == "claude-code":
        return parts[1]
    return None


def _revise(view):
    return {"action": "rebase", "args": {"event_id": view["event_id"], "digest": view["digest"]},
            "hint": "add the revised entry as entry, then run review-plan again"}


def _card(repo, row, context):
    view = _preview(repo, row, context)
    card = {"event_id": row["event_id"], "review_digest": _review_digest(view), "status": row["status"],
            "intent": row["intent"], "channel": row.get("channel"), "scope": view["scope"],
            "source_ref": view["source_ref"], "evidence": row["entry"]["evidence"], "title": row["entry"]["title"],
            "reviews": view["reviews"], "diff": view["diff"], "entry_changed": view["effective"] != view["original"],
            "base_diff": view["base_diff"], "revise": _revise(view),
            # When the candidate was proposed or last rebased; owner.decide refuses a card newer than the prompt.
            "changed_at": max([row["proposed_at"]] + [r["at"] for r in row.get("rebases", []) if r.get("at")])}
    if row.get("conflict"):
        card["conflict"] = row["conflict"]
    if row.get("gates"):
        card["gates"] = row["gates"]
    # FU-21: the same "not approvable yet" warnings propose gave, for an owner reviewing someone else's candidate.
    warnings = _warnings(row["entry"])
    if warnings:
        card["warnings"] = warnings
    return _shown(card)


# At most this many provisional entries are listed for confirmation at once; numbers stay within 999.
PROVISIONAL_LIMIT = 50


def _provisional(repo, context, gated):
    """Active provisional or disputed (not verified) entries in the caller's scopes, disputed first, then newest,
    numbered from gated + 1 (docs/pool.md#owner-choices)."""
    version, found = _version(repo), []
    for path, text in _texts(repo, version, _files(repo, version)):
        for item in parse_topic(text):
            level = trust(item)
            if (item["status"] == "active" and item["scope"] in context.get("scopes", []) and level != "verified"
                    and (level == "provisional" or item.get("disputed"))):
                found.append((path, item))
    found.sort(key=lambda pair: pair[1]["id"])
    found.sort(key=lambda pair: pair[1]["approved_at"], reverse=True)
    found.sort(key=lambda pair: not pair[1].get("disputed"))
    room = max(0, min(PROVISIONAL_LIMIT, 999 - gated))
    return [_shown({"n": gated + n, "id": item["id"], "title": item["title"], "scope": item["scope"],
                    "type": item["type"], "basis": basis(item), "trust": trust(item),
                    "disputed": bool(item.get("disputed")), "path": path, "summary": item["body"][:240],
                    "evidence": item["evidence"][:160], "changed_at": item["approved_at"],
                    "digest": entry_digest(item)})
            for n, (path, item) in enumerate(found[:room], 1)]


def _review_plan(repo, context):
    """Pending candidates grouped by session, topic and entry, with the commits made around Agents Neuron Hands (design 4.5)."""
    groups = {}
    for path in sorted(_private(repo).glob("event-*.json")):
        row = _load(path)
        if row["status"] == "pending" and "original" in row and _listed(row, context):
            groups.setdefault((_session(row), row["entry"]["topic"], row["id"]), []).append(row)
    order = sorted(groups, key=lambda key: (key[0] is not None, key[0] or "", key[1], key[2]))
    listed = [{"session": key[0], "topic": key[1], "id": key[2],
               "candidates": [_card(repo, row, context) for row in
                              sorted(groups[key], key=lambda r: (r["proposed_at"], r["event_id"]))]}
              for key in order]
    gated = sum(1 for group in listed for card in group["candidates"] if card.get("gates"))
    return {"version": _version(repo),
            "groups": listed,
            # 2026-12-07: entries the owner may confirm (確認 N), numbered after the gated cards so a number never
            # means both (owner.decide).
            "provisional": _provisional(repo, context, gated),
            "unlisted_commits": gitstore.unlisted_commits(repo),
            "auto_promotions": [row for row in gitstore.commit_log(repo) if row["kind"] == "auto-promotion"],
            "auto_applied": [row for row in gitstore.commit_log(repo) if row["kind"] == "auto-apply"][-20:]}


# The statuses a decision leaves behind; a review rerun finding one reports it as already applied.
APPLIED = {"approve": {"approved", "duplicate"}, "return": {"returned"}, "reject": {"rejected"}}


def _decide(repo, context, decision):
    event, choice = decision["event_id"], decision["decision"]
    if choice == "skip":
        return {"event_id": event, "status": "skipped"}
    try:
        row = _event(repo, event, context)
        if row["status"] != "pending" or "original" not in row:
            # FU-60: a rerun of the same batch reports what already happened; another decision is an error.
            if "original" in row and row["status"] in APPLIED[choice]:
                return {"event_id": event, "status": "already-applied", "current": row["status"],
                        **({"version": row["version"]} if row.get("version") else {})}
            raise ValueError(f"candidate is not pending (it is {row['status']})")
        view = _preview(repo, row, context)
        if choice == "approve" and view["effective"] != row["original"]:
            # Another change reached this entry: the owner decides on the three-way diff.
            return {"event_id": event, "status": "needs-review",
                    "reason": "the entry changed after the candidate's base; review the three-way diff and rebase",
                    **_shown({"original": row["original"], "effective": view["effective"], "proposal": row["entry"],
                              "base_diff": view["base_diff"], "diff": view["diff"]}), "revise": _revise(view)}
        if decision.get("digest") != _review_digest(view):
            return {"event_id": event, "status": "stale",
                    "reason": "the candidate changed after review-plan; run review-plan again"}
        if choice == "approve":
            rebased = view["base"] != view["current"]
            if rebased:
                # The entry is unchanged since the base: rebase (carrying the current feedback) and approve.
                _rebase(repo, row, context, {"digest": view["digest"]})
                row["rebases"][-1]["by"] = "review"
                _save(_record(repo, event), row)
                view = _preview(repo, row, context)
            reply = _approve(repo, row, context, view["digest"])
            if context.get("channel") == "owner-prompt":
                # Owner decision E: the row says the owner decided in a prompt, with decide's system-written why.
                row = _load(_record(repo, event))
                row.update(review_channel="owner-prompt", review_reason=string(decision.get("why"), "why"))
                _save(_record(repo, event), row)
            return {"event_id": event, "status": reply["status"], "version": reply.get("version"), "rebased": rebased}
        row.update(status="returned" if choice == "return" else "rejected",
                   review_reason=string(decision.get("why"), "why"), reviewed_at=now(),
                   **({"review_channel": "owner-prompt"} if context.get("channel") == "owner-prompt" else {}))
        _save(_record(repo, event), row)
        return {"event_id": event, "status": row["status"]}
    except ValueError as exc:
        return {"event_id": event, "status": "error", "error": str(exc)}


def _review(repo, context, args):
    """Apply the owner's batch decisions in order; each approval is its own commit (design 4.5)."""
    require(set(args) <= {"decisions"}, "unknown review arguments")
    decisions = args.get("decisions")
    require(isinstance(decisions, list) and 0 < len(decisions) <= 1000, "provide decisions as a list of 1-1000 objects")
    for decision in decisions:
        require(isinstance(decision, dict) and set(decision) <= {"event_id", "decision", "digest", "why"},
                "invalid review decision")
        require(decision.get("decision") in {"approve", "return", "reject", "skip"},
                "unknown review decision; use approve, return, reject or skip")
        label(decision.get("event_id"), "event_id")
    require(len({d["event_id"] for d in decisions}) == len(decisions), "list each candidate once")
    results = [_decide(repo, context, decision) for decision in decisions]
    return {"version": _version(repo), "results": results,
            "ok": all(row["status"] not in {"error", "stale"} for row in results)}


# Actions that never commit, so dispatch does not look for a new commit to push after them.
READS = frozenset({"pending", "review-plan", "preview", "feedback-list"})


def dispatch(action, repo, context, args):
    require(isinstance(args, dict) and isinstance(context, dict), "object required")
    # 2026-12-07: hosts record outcomes too (the mcp channel is kept for records made before decision F); feedback
    # never approves or confirms anything.
    require(context.get("actor") == "owner" or (context.get("actor") == "host"
                                                 and action in {"propose", "settle", "feedback"}),
            "owner review required")
    repo = gitstore.require_memory(Path(repo))
    with gitstore.lock(repo, min(context.get("lock_wait", gitstore.LOCK_WAIT), gitstore.LOCK_WAIT_MAX)):
        if action in READS or context.get("read_only"):
            return _dispatch(action, repo, context, args)
        before = gitstore.head(repo)
        reply = _dispatch(action, repo, context, args)
        # Owner decision E: a new commit is pushed in the background. Only the push-due marker is written here,
        # under this lock; the push (gitstore.push_due, the sync-due action) takes the lock itself, so it runs
        # after this call returns, from the worker or a detached child, never inside it.
        if gitstore.head(repo) != before and isinstance(reply, dict):
            queued = gitstore.queue_push(repo)
            if queued:
                reply["push"] = queued
        return reply


def _dispatch(action, repo, context, args):
    if action == "propose":
        return _propose(repo, context, args)
    if action == "import":
        proposals = args.get("proposals")
        require(isinstance(proposals, list) and 0 < len(proposals) <= 1000, "provide 1–1000 distilled proposals")
        results = []
        for n, proposal in enumerate(proposals):
            try:
                results.append({"index": n, **_propose(repo, context, proposal)})
            except (ValueError, OSError) as exc:
                results.append({"index": n, "error": str(exc)})
        return {"ok": all("error" not in r for r in results), "results": results,
                "coverage": "only the selected, distilled input was available"}
    if action == "settle":
        require(not args, "settle takes no arguments")
        return _settle(repo, context)
    if action == "pending":
        rows = (_load(p) for p in sorted(_private(repo).glob("event-*.json")))
        return {"candidates": [_public(r) for r in rows if _listed(r, context)
                                and r["status"] in {"pending", "returned", "prepared"}]}
    if action == "review-plan":
        require(not args, "review-plan takes no arguments")
        return _review_plan(repo, context)
    if action == "review":
        return _review(repo, context, args)
    if action == "authorize":
        entry_id = label(args.get("id"), "id")
        found = _find(repo, _version(repo), entry_id, "")
        require(found, "existing reviewed ID required")
        _visible(context, found[1]["scope"])
        dest = _private(repo) / ("policy-" + entry_id + ".json")
        if args.get("revoke") is True:
            dest.unlink(missing_ok=True)
            return {"id": entry_id, "status": "revoked"}
        path = Path(string(args.get("receipt_file"), "receipt_file"))
        from .runtime import product_roots  # runtime imports repository, which this module imports
        require(path.is_absolute() and path == path.resolve() and path.is_file()
                and not path.is_relative_to(repo) and not any(path.is_relative_to(p) for p in product_roots()),
                "select an independent local verifier receipt outside both repositories")
        minimum = args.get("repeat_threshold")
        require(minimum is None or (type(minimum) is int and 2 <= minimum <= 100),
                "repeat_threshold must be between 2 and 100")
        _save(dest, {"receipt_file": str(path), "scope": found[1]["scope"], "repeat_threshold": minimum})
        return {"id": entry_id, "status": "authorized", "scope": found[1]["scope"]}
    if action == "feedback":
        return _feedback(repo, context, args)
    if action == "confirm":
        return _confirm(repo, context, args)
    if action == "disable":
        return _disable(repo, context, args)
    if action == "undo":
        return _undo(repo, context, args)
    if action == "feedback-revert":
        return _undo_feedback(repo, context, args)
    if action == "feedback-list":
        records = []
        version = _version(repo)
        for _, text in _texts(repo, version, _files(repo, version)):
            for entry in parse_topic(text):
                if entry["scope"] in context.get("scopes", []) and (not args.get("id") or args["id"] == entry["id"]):
                    records += [dict(f, id=entry["id"]) for f in entry.get("feedback", [])]
        # A revert to an older snapshot can put a revoked record back in effect; list it only once, as active.
        active = {(r["id"], r.get("event_id")) for r in records}
        revoked = [r for r in _revoked_feedback(repo, context, args) if (r["id"], r.get("event_id")) not in active]
        return {"version": version, "feedback": records, "revoked": revoked}
    row = _event(repo, args.get("event_id"), context)
    if action == "preview":
        require("original" in row, "duplicate event; preview the canonical event")
        return _preview(repo, row, context)
    if action == "approve":
        return _approve(repo, row, context, args.get("digest"))
    if action in {"return", "reject"}:
        require(row["status"] in {"pending", "returned"}, "candidate is closed")
        row.update(status="returned" if action == "return" else "rejected",
                   review_reason=string(args.get("why"), "why"), reviewed_at=now())
    elif action == "rebase":
        return _rebase(repo, row, context, args)
    else:
        raise ValueError("unknown pool action")
    _save(_record(repo, row["event_id"]), row)
    return _public(row)
