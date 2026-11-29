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
