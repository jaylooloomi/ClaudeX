"""layout-migrate on synthetic pre-M1 pools: preview, digest-bound apply, rerun and refusals."""
from pathlib import Path
import tempfile
import unittest

from neuron_hands import layout, migrate, pool, scaffold
from neuron_hands import repository as r


OLD_INDEX = ("# Experience Pool\n\nUse scoped search for relevant rules and memory topics. "
             "Expand a result by its stable ID and commit.\n")
METHOD = {key: "Synthetic " + key for key in sorted(pool.METHOD)}


def entry(ident, topic, kind, **extra):
    """An approved synthetic entry as parse_topic returns it."""
    return dict({"id": ident, "topic": topic, "type": kind, "scope": "global", "title": "Title " + ident,
                 "body": "Synthetic body " + ident, "why": "Synthetic reason", "applies": "fixture", "excludes": "",
                 "evidence": "fixture", "source_ref": "synthetic", "status": "active", "source_kind": "joint",
                 "tags": [], "links": [], "proposed_at": "2026-11-28T00:00:00Z",
                 "approved_at": "2026-11-28T00:00:00Z"}, **extra)


# One legacy topic file holds four types; the rule types already sit in rules/.
LEGACY = {
    "memory/delivery.md": [entry("delivery-check", "delivery", "lesson", domains=["engineering"]),
                           entry("delivery-tone", "delivery", "preference"),
                           entry("delivery-flow", "delivery", "method", method=METHOD, domains=["product", "research"]),
                           entry("delivery-choice", "delivery", "decision")],
    "rules/delivery.md": [entry("delivery-accept", "delivery", "acceptance")],
    "rules/export.md": [entry("export-rule", "export", "collaboration-rule", scope="project:demo")],
    "memory/notes.md": [entry("notes-background", "notes", "background"),
                        entry("notes-old", "notes", "lesson", status="disabled")],
}
MOVES = [("delivery-accept", "rules/delivery.md", "rules/delivery.md"),
         ("delivery-check", "memory/delivery.md", "experiences/engineering/delivery.md"),
         ("delivery-choice", "memory/delivery.md", "experiences/general/delivery.md"),
         ("delivery-flow", "memory/delivery.md", "workflows/delivery.md"),
         ("delivery-tone", "memory/delivery.md", "preferences/delivery.md"),
         ("export-rule", "rules/export.md", "rules/export.md"),
         ("notes-background", "memory/notes.md", "preferences/notes.md"),
         ("notes-old", "memory/notes.md", "experiences/general/notes.md")]


class MigrateTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve() / "pool"
        self.owner = {"actor": "owner", "channel": "owner-cli", "scopes": ["global"]}
        r.dispatch("init", self.repo, self.owner, {})

    def migrate(self, **args):
        return migrate.dispatch("layout-migrate", self.repo, self.owner, args)

    def legacy(self, topics, extra=None):
        """Make HEAD a pre-M1 pool: the marker, the old MEMORY.md and legacy topic files only."""
        tree = layout.build_tree(self.repo, None, {
            ".claudex-memory": r.git_bytes(self.repo, "show", "HEAD:.claudex-memory").decode(), "MEMORY.md": OLD_INDEX,
            **{path: pool.format_topic(items) for path, items in topics.items()}, **(extra or {})})
        commit = r.git(self.repo, "commit-tree", tree, "-p", r.head(self.repo), "-m", "Synthetic legacy pool")
        r.git(self.repo, "merge", "--ff-only", commit)
        return commit

    def test_preview_apply_and_rerun_move_every_entry_once(self):
        version = self.legacy(LEGACY)
        before = {item["id"]: item for _, text in r._topics(self.repo, version) for item in pool.parse_topic(text)}
        preview = self.migrate()
        self.assertEqual((preview["version"], preview["changed"]), (version, True))
        self.assertEqual([(row["id"], row["from"], row["to"]) for row in preview["entries"]], MOVES)
        # FU-60: the count says how many entries actually move; the list keeps the ones that stay.
        self.assertEqual(preview["moves"], sum(old != to for _, old, to in MOVES))
        self.assertEqual({row["id"]: row["digest"] for row in preview["entries"]},
                         {ident: pool.digest(item) for ident, item in before.items()})
        self.assertEqual(preview["files"], {
            ".gitignore": "A", "AGENTS.md": "A", "CLAUDE.md": "A", "RULES.md": "A", "MEMORY.md": "M",
            "memory/delivery.md": "D", "memory/notes.md": "D", "experiences/engineering/delivery.md": "A",
            "experiences/general/delivery.md": "A", "experiences/general/notes.md": "A",
            "preferences/delivery.md": "A", "preferences/notes.md": "A", "workflows/delivery.md": "A"})
        self.assertEqual((r.head(self.repo), r.clean(self.repo)), (version, True))
        with self.assertRaisesRegex(ValueError, "stale migration preview"):
            self.migrate(digest="0" * 64)
        applied = self.migrate(digest=preview["digest"])
        new = applied["version"]
        self.assertEqual(applied, {"version": new, "changed": True})
        self.assertEqual(r.git(self.repo, "show", "-s", "--format=%P", new), version)
        # Every ID keeps its exact content; only the file it lives in changes.
        after = {item["id"]: (path, item) for path, text in r._topics(self.repo, new) for item in pool.parse_topic(text)}
        self.assertEqual({ident: item for ident, (_, item) in after.items()}, before)
        self.assertEqual(sorted((ident, path) for ident, (path, _) in after.items()), [(i, to) for i, _, to in MOVES])
        for path, text in {**scaffold.files(), "MEMORY.md": layout.memory_index(after.values())}.items():
            self.assertEqual(r.git_bytes(self.repo, "show", f"{new}:{path}").decode(), text, path)
        message = r.git(self.repo, "show", "-s", "--format=%B", new) + "\n"
        self.assertTrue(message.startswith("Migrate memory to the M1 layout\n"))
        for ident, old, to in MOVES:
            self.assertIn(f"\n{ident}: {old} -> {to}\n", message)
        r._check_tree(self.repo, new)
        self.assertTrue(r.clean(self.repo))
        again = self.migrate()
        self.assertEqual((again["version"], again["changed"], again["files"]), (new, False, {}))
        self.assertEqual(again["moves"], 0)
        self.assertEqual([(row["id"], row["from"], row["to"]) for row in again["entries"]], [(i, to, to) for i, _, to in MOVES])
        self.assertEqual(self.migrate(digest=again["digest"]), {"version": new, "changed": False})
        self.assertEqual(r.head(self.repo), new)

    def test_preview_writes_nothing_and_is_allowed_read_only(self):
        version = self.legacy(LEGACY)
        objects = self.repo / ".git" / "objects"
        before = sorted(objects.rglob("*"))
        preview = migrate.dispatch("layout-migrate", self.repo, dict(self.owner, read_only=True), {})
        self.assertEqual((preview["version"], preview["changed"]), (version, True))
        self.assertNotIn("tree", preview)
        self.assertEqual(sorted(objects.rglob("*")), before)
        self.assertEqual((r.head(self.repo), r.clean(self.repo)), (version, True))
        self.assertEqual(self.migrate()["digest"], preview["digest"])

    def test_new_pool_needs_no_migration(self):
        version = r.head(self.repo)
        preview = self.migrate()
        self.assertEqual((preview["version"], preview["changed"], preview["entries"], preview["files"]),
                         (version, False, [], {}))
        self.assertEqual(self.migrate(digest=preview["digest"]), {"version": version, "changed": False})

    def test_apply_removes_the_unused_v1_search_index(self):
        # search-v1.sqlite3 covered memory/ and rules/ only; search never opens it again.
        stale = r.private_dir(self.repo) / "search-v1.sqlite3"
        for legacy in (False, True):
            if legacy:
                self.legacy(LEGACY)
            stale.write_bytes(b"old index")
            preview = migrate.dispatch("layout-migrate", self.repo, dict(self.owner, read_only=True), {})
            self.assertTrue(stale.exists())
            self.migrate(digest=preview["digest"])
            self.assertFalse(stale.exists())

    def test_refusals_leave_the_pool_unchanged(self):
        version = self.legacy(LEGACY)
        preview = self.migrate()
        for context, args, message in ((dict(self.owner, actor="host"), {}, "owner"),
                                       (dict(self.owner, read_only=True), {"digest": preview["digest"]}, "write access"),
                                       (self.owner, {"digest": preview["digest"], "force": True}, "unknown")):
            with self.assertRaisesRegex(ValueError, message):
                migrate.dispatch("layout-migrate", self.repo, context, args)
        with self.assertRaisesRegex(ValueError, "unknown"):
            migrate.dispatch("migrate", self.repo, self.owner, {})
        (self.repo / "memory" / "delivery.md").write_text("local edit", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "local changes preserved"):
            self.migrate(digest=preview["digest"])
        self.assertEqual(r.head(self.repo), version)
        r.git(self.repo, "checkout", "--", "memory/delivery.md")
        later = self.legacy({**LEGACY, "memory/extra.md": [entry("extra", "extra", "resource")]})
        with self.assertRaisesRegex(ValueError, "stale migration preview"):
            self.migrate(digest=preview["digest"])
        self.assertEqual(r.head(self.repo), later)
        for topics, extra, message in (
                ({"memory/odd.md": [entry("odd", "odd", "unclassified")]}, None, "unclassified"),
                ({"memory/a.md": [entry("same", "a", "lesson")], "rules/b.md": [entry("same", "b", "acceptance")]},
                 None, "duplicate stable ID"),
                ({"rules/c.md": [entry("misplaced", "c", "lesson")]}, None, "does not match its folder"),
                # memory/ and rules/ keep pre-M1 extras; the layout folders take topic files only.
                (LEGACY, {"preferences/README.txt": "notes\n"}, "unapproved paths")):
            current = self.legacy(topics, extra)
            with self.assertRaisesRegex(ValueError, message):
                self.migrate()
            self.assertEqual((r.head(self.repo), r.clean(self.repo)), (current, True))
