import unittest

from claudex import layout, pool, restore


class LayoutTest(unittest.TestCase):
    def test_windows_reserved_names_in_any_case(self):
        self.assertEqual(len(layout.WINDOWS_RESERVED), 24)
        for name in ("con", "PRN", "Aux", "nul", "com0", "COM9", "lpt0", "Lpt9"):
            self.assertTrue(layout.reserved_name(name), name)
        for name in ("console", "auxiliary", "com10", "lpt", "con-notes", "general"):
            self.assertFalse(layout.reserved_name(name), name)

    def test_restore_paths_share_reserved_names(self):
        for path in ("skills/com0/SKILL.md", "skills/check/LPT0.md", "skills/aux.txt/x.md"):
            with self.assertRaises(ValueError):
                restore._relative(path)
        self.assertEqual(restore._relative("skills/com10/SKILL.md"), ["skills", "com10", "SKILL.md"])

    def test_types_map_to_memory_directories(self):
        self.assertEqual(layout.TYPE_DIRS, {
            "preference": "preferences", "background": "preferences",
            "collaboration-rule": "rules", "judgment-principle": "rules", "acceptance": "rules",
            "method": "workflows", "template": "workflows",
            "lesson": "experiences", "decision": "experiences", "project-context": "experiences",
            "progress": "experiences", "resource": "experiences"})
        self.assertEqual(set(layout.TYPE_DIRS), pool.TYPES)
        self.assertEqual(layout.RULE_TYPES, {kind for kind, folder in layout.TYPE_DIRS.items() if folder == "rules"})
        self.assertEqual(layout.MEMORY_DIRS, ("preferences", "rules", "workflows", "experiences"))
        self.assertEqual((layout.LEGACY_DIRS, layout.ROOT_DOCS, layout.GENERATED),
                         (("memory",), ("CLAUDE.md", "AGENTS.md", "RULES.md"), ("MEMORY.md",)))
        self.assertEqual(layout.START_DOMAINS,
                         ("engineering", "research", "product", "market", "business", "management", "operations"))
        self.assertEqual(layout.DEFAULT_DOMAIN, "general")
        self.assertEqual(layout.DOMAIN_NAMES, {
            "engineering": "Engineering", "research": "Research", "product": "Product", "market": "Market",
            "business": "Business", "management": "Management", "operations": "Operations", "general": "General"})

    def test_destination_follows_type_and_primary_domain(self):
        def item(kind, **extra):
            return dict(id="paths", topic="windows-paths", type=kind, **extra)

        cases = [(item("preference"), "preferences/windows-paths.md"),
                 (item("background", domains=["research"]), "preferences/windows-paths.md"),
                 (item("judgment-principle"), "rules/windows-paths.md"),
                 (item("template", domains=["product"]), "workflows/windows-paths.md"),
                 (item("lesson", domains=["engineering", "research"]), "experiences/engineering/windows-paths.md"),
                 (item("decision"), "experiences/general/windows-paths.md"),
                 (item("unclassified", domains=["engineering"]), None)]
        self.assertEqual([layout.destination(i) for i, _ in cases], [path for _, path in cases])
        self.assertEqual([layout.legacy_destination(item(kind)) for kind in ("acceptance", "lesson", "preference")],
                         ["rules/windows-paths.md", "memory/windows-paths.md", "memory/windows-paths.md"])
        self.assertEqual(layout.primary_domain(item("lesson")), "general")
        lesson = item("lesson", domains=["engineering"])
        allowed = {"experiences/engineering/windows-paths.md": True, "memory/windows-paths.md": True,
                   "experiences/research/windows-paths.md": False, "experiences/general/windows-paths.md": False,
                   "rules/windows-paths.md": False, "memory/other.md": False}
        self.assertEqual({path: layout.source_allowed(path, lesson) for path in allowed}, allowed)
        self.assertTrue(layout.source_allowed("rules/windows-paths.md", item("acceptance")))
        self.assertFalse(layout.source_allowed("memory/windows-paths.md", item("acceptance")))
        self.assertFalse(layout.source_allowed("rules/windows-paths.md", item("preference")))

    def test_topic_paths_cover_new_and_legacy_layouts(self):
        for path in ("preferences/tone.md", "rules/export.md", "workflows/release-check.md", "memory/old-notes.md",
                     "experiences/engineering/windows-paths.md", "experiences/new_domain/a-b.md"):
            self.assertTrue(layout.is_topic_path(path), path)
        for path in ("MEMORY.md", "RULES.md", "CLAUDE.md", "inbox/x.md", "skills/x.md", "experiences/windows-paths.md",
                     "experiences/a/b/c.md", "preferences/sub/tone.md", "memory/a/b.md", "rules/Export.md",
                     "rules/export.txt", "rules/.md", "/rules/export.md", "rules/con.md",
                     "experiences/aux/notes.md", "experiences/engineering/nul.md"):
            self.assertFalse(layout.is_topic_path(path), path)
        match = layout.TOPIC_PATH.fullmatch("experiences/engineering/windows-paths.md")
        self.assertEqual(match.group("folder", "domain", "topic"), (None, "engineering", "windows-paths"))
        self.assertEqual(layout.TOPIC_PATH.fullmatch("memory/old.md").group("folder", "domain", "topic"),
                         ("memory", None, "old"))
