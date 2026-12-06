"""Memory repository layout shared by the pool, search, restore and repository modules."""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import tempfile

# Device names Windows reserves in every directory, with or without an extension.
WINDOWS_RESERVED = frozenset({"CON", "PRN", "AUX", "NUL", *(f"{p}{n}" for p in ("COM", "LPT") for n in range(10))})
RULE_TYPES = frozenset({"collaboration-rule", "judgment-principle", "acceptance"})
TYPE_DIRS = {
    "preference": "preferences", "background": "preferences",
    "collaboration-rule": "rules", "judgment-principle": "rules", "acceptance": "rules",
    "method": "workflows", "template": "workflows",
    "lesson": "experiences", "decision": "experiences", "project-context": "experiences",
    "progress": "experiences", "resource": "experiences",
}
MEMORY_DIRS = ("preferences", "rules", "workflows", "experiences")
LEGACY_DIRS = ("memory",)
ROOT_DOCS = ("CLAUDE.md", "AGENTS.md", "RULES.md")
GENERATED = ("MEMORY.md",)
START_DOMAINS = ("engineering", "research", "product", "market", "business", "management", "operations")
DEFAULT_DOMAIN = "general"
DOMAIN_NAMES = {name: name.title() for name in (*START_DOMAINS, DEFAULT_DOMAIN)}
# experiences/<domain>/<topic>.md stays well under MAX_PATH with core.longpaths off.
MAX_DOMAIN = 32
_NAME = r"[a-z0-9][a-z0-9_-]{0,79}"
# Topic files: preferences|rules|workflows/<topic>.md, experiences/<domain>/<topic>.md, legacy memory/<topic>.md.
TOPIC_PATH = re.compile(rf"(?:(?P<folder>preferences|rules|workflows|memory)|experiences/(?P<domain>{_NAME}))/(?P<topic>{_NAME})\.md\Z")
INDEX_HEADER = ("# MEMORY\n\nClaudeX regenerates this index from the committed topic files at every approval, "
                "migration and sync merge; manual edits are overwritten. Each line lists an active entry's ID, "
                "title, scope and, when it has one, primary domain; （暫定） marks a provisional entry, a candidate to "
                "check against the task before relying on it, and （有爭議） one that failed in real use and needs the "
                "owner. Read RULES.md before using or proposing memory.\n")
# Trust levels and bases (owner decisions 2026-12-07; docs/pool.md#trust, #basis). Kept here so the hook, the index
# and search read them without importing the pool.
TRUST_LEVELS = ("provisional", "confirmed", "verified")
BASES = ("observed", "owner-decision", "inference", "hypothesis", "external-method")
# Entries stored without a trust field: those approved before this moment were all owner-reviewed (confirmed); later
# ones may have been applied at once under decision E (2026-12-06), so they read as provisional.
LEGACY_CUTOFF = datetime(2026, 12, 6, tzinfo=timezone.utc)


def trust_of(item):
    """An entry's trust level; one stored without the field reads by LEGACY_CUTOFF."""
    if item.get("trust") in TRUST_LEVELS:
        # The first, two-level trust field (2026-12-07 c1) called an owner approval verified; without trust_base
        # that is an owner approval, not proof by real use.
        return "confirmed" if item["trust"] == "verified" and "trust_base" not in item else item["trust"]
    try:
        approved = datetime.fromisoformat(str(item["approved_at"]).replace("Z", "+00:00"))
        if approved.tzinfo is None:
            raise ValueError("naive timestamp")
    except (KeyError, ValueError):
        return "confirmed"  # never stored through an approval, as in hand-written fixtures
    return "confirmed" if approved < LEGACY_CUTOFF else "provisional"


def basis_of(item):
    """An entry's basis; one stored without it reads as the owner's decision unless it is still provisional."""
    if item.get("basis") in BASES:
        return item["basis"]
    return "inference" if trust_of(item) == "provisional" else "owner-decision"


def trust_note(item):
    """How an agent treats the entry, in Traditional Chinese (hook notices); docs/pool.md#trust."""
    level, basis = trust_of(item), basis_of(item)
    if item.get("disputed"):
        note = "有爭議：實際使用多次失敗，使用前先問擁有者"
    elif level == "verified":
        note = "已實證：實際使用的證據支持"
    elif level == "confirmed":
        note = "已確認：擁有者的規則，照著做；不代表方法已實證有效"
    elif basis == "observed":
        note = "暫定的實際經驗：過去真的發生過，套用前確認情境相同"
    elif basis == "owner-decision":
        note = "暫定：說是擁有者的決定，但擁有者尚未確認，不可當事實；先對照任務，必要時問擁有者"
    else:
        note = "暫定的推論或假設：不是事實，不可直接執行；先對照目前任務確認"
    return f"{note}（{level}/{basis}）"


def reserved_name(name):
    return name.upper() in WINDOWS_RESERVED


def is_topic_path(path):
    match = TOPIC_PATH.fullmatch(path)
    if not match or (match.group("domain") or "").startswith("cc-"):
        return False  # cc- names belong to Claude Code capture; legacy cc- topics stay readable.
    return not any(reserved_name(part or "") for part in match.group("domain", "topic"))


def _component_ok(part):
    """A path component Git and Windows both store as written."""
    return not (part in ("", ".", "..") or part.casefold() == ".git" or "\\" in part or ":" in part
                or any(ord(c) < 32 for c in part) or part[-1] in ". "
                or reserved_name(part.split(".", 1)[0]))


def primary_domain(item):
    return (item.get("domains") or [DEFAULT_DOMAIN])[0]


def destination(item):
    """Topic file an entry belongs in; an unclassified entry has none until it is rebased to a type."""
    if item["type"] == "unclassified":
        return None
    folder = TYPE_DIRS[item["type"]]
    if folder == "experiences":
        folder += "/" + primary_domain(item)
    return f"{folder}/{item['topic']}.md"


def legacy_destination(item):
    """Pre-M1 location: rule types under rules/, every other type under memory/."""
    return f"{'rules' if item['type'] in RULE_TYPES else 'memory'}/{item['topic']}.md"


def source_allowed(path, item):
    """During the migration an entry may still live at its legacy location instead of its destination."""
    return path in (destination(item), legacy_destination(item))


def build_tree(repo, base, changes):
    """Tree ID of base (commit, tree or None) with {path: text or None} applied as 100644 blobs.

    Directories appear as needed and disappear when empty. Only the object store is written;
    the index and the working tree stay untouched.
    """
    from . import repository  # Imported here so repository may import this module.
    git = repository.git
    if base is not None and not (isinstance(base, str) and base):
        raise ValueError("tree base must be None or a commit or tree name")
    for path, data in changes.items():
        parts = path.split("/") if isinstance(path, str) else [""]
        if not all(_component_ok(p) for p in parts) or not (data is None or isinstance(data, str)):
            raise ValueError("tree changes need relative POSIX paths Windows can store, and text or None")
    blobs = _hash_blobs(repo, [data for data in changes.values() if data is not None])

    def write(tree, edits, keep):
        raw = git(repo, "ls-tree", "-z", tree) if tree else ""
        members = {name: spec for record in raw.split("\0") if record for spec, name in [record.split("\t", 1)]}
        nested = {}
        for path, data in edits.items():
            name, below, rest = path.partition("/")
            if below:
                nested.setdefault(name, {})[rest] = data
            elif not members.get(name, "100644 blob ").startswith("100644 blob "):
                raise ValueError("only regular files can change: " + name)
            elif data is None:
                members.pop(name, None)
            else:
                members[name] = "100644 blob " + blobs[data]
        for name, edits_below in nested.items():
            spec = members.get(name)
            if spec is not None and not spec.startswith("040000 tree "):
                raise ValueError("not a directory in the tree: " + name)
            child = write(spec and spec.split()[2], edits_below, False)
            if child:
                members[name] = "040000 tree " + child
            else:
                members.pop(name, None)
        if not members and not keep:
            return None
        records = "".join(f"{spec}\t{name}\0" for name, spec in sorted(members.items()))
        return git(repo, "mktree", "-z", input_bytes=records.encode())

    return write(base, changes, True)


def _hash_blobs(repo, texts):
    """{text: blob ID} for every text, written to the object store with one git call."""
    from . import repository
    texts = list(dict.fromkeys(texts))
    if not texts:
        return {}
    if len(texts) == 1:
        return {texts[0]: repository.git(repo, "hash-object", "-w", "--stdin", input_bytes=texts[0].encode())}
    with tempfile.TemporaryDirectory(prefix="claudex-blobs-") as folder:
        paths = []
        for n, text in enumerate(texts):
            path = Path(folder, f"{n}.blob")
            path.write_bytes(text.encode())
            paths.append(str(path))
        # --no-filters: the bytes are stored as given, like --stdin, whatever core.autocrlf says.
        ids = repository.git(repo, "hash-object", "-w", "--no-filters", "--stdin-paths",
                             input_bytes="".join(p + "\n" for p in paths).encode()).split()
    if len(ids) != len(texts):
        raise ValueError("git did not store every blob")
    return dict(zip(texts, ids))


def memory_index(entries):
    """MEMORY.md text for (path, entry) pairs: active entries by directory in a stable order, legacy last."""
    sections = {folder: [] for folder in (*MEMORY_DIRS, *LEGACY_DIRS)}
    for path, item in entries:
        if not is_topic_path(path):
            raise ValueError("the memory index lists topic files only: " + path)
        if item["status"] == "active":
            # Preferences, rules and workflows need no domain; experiences/ always has a primary one.
            label = item["scope"]
            if item.get("domains") or path.startswith("experiences/"):
                domain = primary_domain(item)
                label += ", " + DOMAIN_NAMES.get(domain, domain)
            line = f"- `{item['id']}` {' '.join(item['title'].split())} ({label})"
            if item.get("disputed"):
                line += " （有爭議）"
            elif trust_of(item) == "provisional":
                # Trust levels (2026-12-07): a candidate applied without owner proof (trust_of reads older entries).
                line += " （暫定）"
            sections[path.split("/")[0]].append((path, item["id"], line))
    text = INDEX_HEADER
    for folder, rows in sections.items():
        if rows or folder in MEMORY_DIRS:
            heading = folder + ("/ (legacy)" if folder in LEGACY_DIRS else "/")
            text += f"\n## {heading}\n\n" + ("".join(row[2] + "\n" for row in sorted(rows)) or "No active entries.\n")
    return text
