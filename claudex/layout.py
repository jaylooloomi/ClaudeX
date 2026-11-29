"""Memory repository layout shared by the pool, search, restore and repository modules."""
import re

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
_NAME = r"[a-z0-9][a-z0-9_-]{0,79}"
# Topic files: preferences|rules|workflows/<topic>.md, experiences/<domain>/<topic>.md, legacy memory/<topic>.md.
TOPIC_PATH = re.compile(rf"(?:(?P<folder>preferences|rules|workflows|memory)|experiences/(?P<domain>{_NAME}))/(?P<topic>{_NAME})\.md\Z")
INDEX_HEADER = ("# MEMORY\n\nClaudeX regenerates this index from the committed topic files at every approval, "
                "migration and sync merge; manual edits are overwritten. Each line lists an active entry's ID, "
                "title, scope and primary domain. Read RULES.md before using or proposing memory.\n")


def reserved_name(name):
    return name.upper() in WINDOWS_RESERVED


def is_topic_path(path):
    match = TOPIC_PATH.fullmatch(path)
    return bool(match) and not any(reserved_name(part or "") for part in match.group("domain", "topic"))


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
    from .repository import git  # Imported here so repository may import this module.
    for path, data in changes.items():
        parts = path.split("/") if isinstance(path, str) else [""]
        if (any(p in ("", ".", "..") or p.casefold() == ".git" or "\\" in p or any(ord(c) < 32 for c in p) for p in parts)
                or not (data is None or isinstance(data, str))):
            raise ValueError("tree changes need relative POSIX paths and text or None")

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
                members[name] = "100644 blob " + git(repo, "hash-object", "-w", "--stdin", input_bytes=data.encode())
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


def memory_index(entries):
    """MEMORY.md text for (path, entry) pairs: active entries by directory in a stable order, legacy last."""
    sections = {folder: [] for folder in (*MEMORY_DIRS, *LEGACY_DIRS)}
    for path, item in entries:
        if not is_topic_path(path):
            raise ValueError("the memory index lists topic files only: " + path)
        if item["status"] == "active":
            domain = primary_domain(item)
            line = f"- `{item['id']}` {' '.join(item['title'].split())} ({item['scope']}, {DOMAIN_NAMES.get(domain, domain)})"
            sections[path.split("/")[0]].append((path, item["id"], line))
    text = INDEX_HEADER
    for folder, rows in sections.items():
        if rows or folder in MEMORY_DIRS:
            heading = folder + ("/ (legacy)" if folder in LEGACY_DIRS else "/")
            text += f"\n## {heading}\n\n" + ("".join(row[2] + "\n" for row in sorted(rows)) or "No active entries.\n")
    return text
