"""layout-migrate: move a pre-M1 pool into the M1 layout in one reviewed commit."""
from . import layout, repository, scaffold
from .pool import digest, format_topic, parse_topic, require

ACTIONS = {"layout-migrate"}
TITLE = "Migrate memory to the M1 layout"


def _blob(repo, version, path):
    proc = repository._run(repo, "cat-file", "blob", f"{version}:{path}", check=False)
    return proc.stdout.decode("utf-8") if proc.returncode == 0 else None


def _plan(repo):
    """Preview against HEAD blobs: every entry's old and new path, the changed files and the resulting tree."""
    version = repository.head(repo)
    repository._check_tree(repo, version)
    topics = repository._topics(repo, version)
    rows, targets, seen = [], {}, set()
    for path, text in topics:
        for item in parse_topic(text):
            require(item["id"] not in seen, "duplicate stable ID; resolve it before migrating: " + item["id"])
            seen.add(item["id"])
            require(item["type"] != "unclassified", "unclassified entries need a type before migrating: " + item["id"])
            require(layout.source_allowed(path, item), "entry type does not match its folder: " + item["id"])
            to = layout.destination(item)
            rows.append({"id": item["id"], "from": path, "to": to, "digest": digest(item)})
            targets.setdefault(to, []).append(item)
    old = dict(topics)
    changes = {path: None for path in old if path not in targets}
    for path, items in targets.items():
        if path not in old or sorted(parse_topic(old[path]), key=lambda item: item["id"]) != sorted(
                items, key=lambda item: item["id"]):
            changes[path] = format_topic(items)
    generated = scaffold.files(_blob(repo, version, ".gitignore") or "")
    generated["MEMORY.md"] = layout.memory_index((path, item) for path, items in targets.items() for item in items)
    for path, text in generated.items():
        if _blob(repo, version, path) != text:
            changes[path] = text
    files = {path: "D" if text is None else "M" if _blob(repo, version, path) is not None else "A"
             for path, text in changes.items()}
    tree = layout.build_tree(repo, version, changes) if changes else repository.git(repo, "rev-parse", version + "^{tree}")
    rows.sort(key=lambda row: row["id"])
    return {"version": version, "changed": bool(changes), "entries": rows, "files": files, "tree": tree,
            "digest": digest([version, tree, rows])}


def dispatch(action, repo, context, args):
    require(action in ACTIONS, "unknown migration action")
    require(context.get("actor", "owner") == "owner", "layout-migrate requires the owner CLI")
    require(set(args) <= {"digest"}, "unknown layout-migrate arguments: " + ", ".join(sorted(set(args) - {"digest"})))
    repo = repository.require_memory(repo)
    if "digest" not in args:
        return _plan(repo)
    require(not context.get("read_only"), "layout-migrate requires write access")
    with repository.lock(repo, min(context.get("lock_wait", repository.LOCK_WAIT), repository.LOCK_WAIT_MAX)):
        repository._check_checkout(repo)
        plan = _plan(repo)
        require(args["digest"] == plan["digest"], "stale migration preview; preview again and review the changes")
        if not plan["changed"]:
            return {"version": plan["version"], "changed": False}
        moves = "".join(f"{row['id']}: {row['from']} -> {row['to']}\n" for row in plan["entries"])
        commit = repository.git(repo, "commit-tree", plan["tree"], "-p", plan["version"],
                                input_bytes=f"{TITLE}\n\n{moves}".encode("utf-8"))
        repository.git(repo, "merge", "--ff-only", commit)
        return {"version": commit, "changed": True}
