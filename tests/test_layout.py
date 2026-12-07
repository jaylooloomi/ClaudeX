from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from neuron_hands import layout, pool, repository, restore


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
                     "experiences/aux/notes.md", "experiences/engineering/nul.md",
                     "experiences/cc-auto/notes.md"):
            self.assertFalse(layout.is_topic_path(path), path)
        # Legacy cc- topics stay readable; only a cc- domain folder is refused.
        for path in ("memory/cc-old.md", "rules/cc-check.md", "experiences/engineering/cc-note.md"):
            self.assertTrue(layout.is_topic_path(path), path)
        match = layout.TOPIC_PATH.fullmatch("experiences/engineering/windows-paths.md")
        self.assertEqual(match.group("folder", "domain", "topic"), (None, "engineering", "windows-paths"))
        self.assertEqual(layout.TOPIC_PATH.fullmatch("memory/old.md").group("folder", "domain", "topic"),
                         ("memory", None, "old"))

    def test_memory_index_lists_active_entries_by_directory(self):
        def item(ident, kind, topic, **extra):
            return dict(dict(id=ident, topic=topic, type=kind, scope="global", title="Title " + ident, status="active"), **extra)

        entries = [
            ("experiences/engineering/windows.md", item("win", "lesson", "windows", domains=["engineering", "research"])),
            ("preferences/tone.md", item("tone", "preference", "tone")),
            ("rules/export.md", item("check", "acceptance", "export", scope="project:demo", title="Check\n  output\u2028twice")),
            ("experiences/general/misc.md", item("misc", "decision", "misc")),
            ("experiences/custom-area/tools.md", item("tools", "resource", "tools", domains=["custom-area"])),
            ("workflows/flow.md", item("flow", "method", "flow", status="superseded")),
            ("memory/old.md", item("old", "lesson", "old", domains=["operations"])),
            ("memory/old.md", item("retired", "lesson", "old", status="disabled")),
            ("memory/old.md", item("plain", "lesson", "old")),
        ]
        expected = (layout.INDEX_HEADER
                    + "\n## preferences/\n\n- `tone` Title tone (global)\n"
                    + "\n## rules/\n\n- `check` Check output twice (project:demo)\n"
                    + "\n## workflows/\n\nNo active entries.\n"
                    + "\n## experiences/\n\n- `tools` Title tools (global, custom-area)\n"
                    + "- `win` Title win (global, Engineering)\n- `misc` Title misc (global, General)\n"
                    + "\n## memory/ (legacy)\n\n- `old` Title old (global, Operations)\n"
                    + "- `plain` Title plain (global)\n")
        self.assertEqual(layout.memory_index(entries), expected)
        self.assertEqual(layout.memory_index(reversed(entries)), expected)
        self.assertTrue(layout.INDEX_HEADER.startswith("# MEMORY\n\n") and "RULES.md" in layout.INDEX_HEADER)
        self.assertNotIn("legacy", layout.memory_index(e for e in entries if not e[0].startswith("memory/")))
        self.assertEqual(layout.memory_index([]).count("No active entries."), 4)
        with self.assertRaises(ValueError):
            layout.memory_index([("MEMORY.md", item("index", "lesson", "index"))])

    def test_trust_levels_and_bases_as_read(self):
        # Owner decisions 2026-12-07 (docs/pool.md#trust): stored values win; older entries read by approval time.
        before, after = "2026-12-05T23:59:59.000000+00:00", "2026-12-06T00:00:00.000000+00:00"
        self.assertEqual([layout.trust_of(e) for e in ({"approved_at": before}, {"approved_at": after}, {},
                                                       {"approved_at": "2026-12-06T07:59:00+08:00"},
                                                       {"approved_at": "garbage"})],
                         ["confirmed", "provisional", "confirmed", "confirmed", "confirmed"])
        self.assertEqual(layout.trust_of({"trust": "verified", "approved_at": after}), "confirmed")  # c1 field
        self.assertEqual(layout.trust_of({"trust": "verified", "trust_base": "provisional"}), "verified")
        self.assertEqual([layout.basis_of(e) for e in ({"approved_at": before}, {"approved_at": after},
                                                       {"basis": "hypothesis", "approved_at": before})],
                         ["owner-decision", "inference", "hypothesis"])
        notes = {(trust, basis, disputed): layout.trust_note(dict(trust=trust, trust_base=trust, basis=basis,
                                                                  **({"disputed": True} if disputed else {})))
                 for trust in layout.TRUST_LEVELS for basis in layout.BASES for disputed in (False, True)}
        for (trust, basis, disputed), note in notes.items():
            self.assertTrue(note.endswith(f"（{trust}/{basis}）"), note)
            if disputed:
                self.assertIn("先問擁有者", note)
            elif trust == "provisional" and basis in {"inference", "hypothesis", "external-method"}:
                self.assertIn("不是事實，不可直接執行", note)
            elif trust == "provisional" and basis == "owner-decision":
                self.assertIn("擁有者尚未確認", note)
            elif trust == "confirmed":
                self.assertIn("不代表方法已實證有效", note)
        # The index marks provisional and disputed entries.
        lines = layout.memory_index([("rules/a.md", dict(id="a", topic="a", type="acceptance", scope="global",
                                                          title="A", status="active", approved_at=after)),
                                     ("rules/b.md", dict(id="b", topic="b", type="acceptance", scope="global",
                                                          title="B", status="active", trust="confirmed",
                                                          trust_base="confirmed", disputed=True))])
        self.assertIn("- `a` A (global) （暫定）\n- `b` B (global) （有爭議）\n", lines)


class TreeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "trees"
        self.repo.mkdir()
        repository.git(self.repo, "init", "-q", "-b", "main")
        for path, text in {"MEMORY.md": "old index\n", "rules/export.md": "rule\n",
                           "memory/old.md": "legacy\n", "tool.sh": "echo\n"}.items():
            (self.repo / path).parent.mkdir(exist_ok=True)
            (self.repo / path).write_text(text, encoding="utf-8", newline="\n")
        repository.git(self.repo, "add", "--", ".")
        repository.git(self.repo, "update-index", "--chmod=+x", "tool.sh")
        repository.git(self.repo, "commit", "-qm", "Synthetic base")
        self.base = repository.head(self.repo)

    def files(self, tree):
        records = repository.git(self.repo, "ls-tree", "-r", "-z", tree).split("\0")
        return {name: (spec.split()[0], repository.git_bytes(self.repo, "cat-file", "blob", spec.split()[2]))
                for record in records if record for spec, name in [record.split("\t", 1)]}

    def test_build_tree_writes_root_and_nested_files_and_prunes_empty_trees(self):
        index = self.repo / ".git" / "index"
        before = (index.read_bytes(), index.stat().st_mtime_ns, (self.repo / "memory" / "old.md").read_bytes())
        changes = {"MEMORY.md": "# MEMORY\n", "experiences/engineering/windows.md": "lesson\n",
                   "preferences/tone.md": "tone\n", "rules/export.md": "rule 2\n", "memory/old.md": None}
        tree = layout.build_tree(self.repo, self.base, changes)
        self.assertEqual(self.files(tree), {
            "MEMORY.md": ("100644", b"# MEMORY\n"), "experiences/engineering/windows.md": ("100644", b"lesson\n"),
            "preferences/tone.md": ("100644", b"tone\n"), "rules/export.md": ("100644", b"rule 2\n"),
            "tool.sh": ("100755", b"echo\n")})
        self.assertEqual(layout.build_tree(self.repo, self.base, dict(reversed(list(changes.items())))), tree)
        self.assertEqual((index.read_bytes(), index.stat().st_mtime_ns, (self.repo / "memory" / "old.md").read_bytes()), before)
        self.assertEqual(repository.head(self.repo), self.base)
        self.assertTrue(repository.clean(self.repo))
        pruned = layout.build_tree(self.repo, tree, {"experiences/engineering/windows.md": None})
        self.assertEqual(repository.git(self.repo, "ls-tree", "--name-only", pruned).split("\n"),
                         ["MEMORY.md", "preferences", "rules", "tool.sh"])
        alone = layout.build_tree(self.repo, None, {"notes.md": "x\n"})
        self.assertEqual(self.files(alone), {"notes.md": ("100644", b"x\n")})
        self.assertEqual(layout.build_tree(self.repo, alone, {"notes.md": None}), "4b825dc642cb6eb9a060e54bf8d69288fbee4904")

    def test_build_tree_base_must_be_none_or_an_object_name(self):
        for base in ("", 0, b"main", ["main"]):
            with self.assertRaises(ValueError, msg=repr(base)):
                layout.build_tree(self.repo, base, {"notes.md": "x\n"})

    def test_build_tree_writes_all_blobs_with_one_git_call(self):
        calls = []
        real = repository.git

        def git(repo, *args, **kwargs):
            calls.append(args[0])
            return real(repo, *args, **kwargs)

        changes = {f"experiences/engineering/t{n}.md": f"lesson {n}\r\n" for n in range(6)}
        changes["MEMORY.md"] = "# MEMORY\n"
        with patch.object(repository, "git", git):
            tree = layout.build_tree(self.repo, self.base, changes)
        self.assertEqual(calls.count("hash-object"), 1)
        files = self.files(tree)
        for path, text in changes.items():
            self.assertEqual(files[path], ("100644", text.encode()))

    def test_build_tree_refuses_unsafe_paths_and_special_files(self):
        for changes in ({"rules/export.md/inner.md": "x\n"}, {"tool.sh": "echo 2\n"}, {"tool.sh": None},
                        {"../escape.md": "x\n"}, {"rules//x.md": "x\n"}, {"/rules/x.md": "x\n"},
                        {"rules/./x.md": "x\n"}, {".git/config": "x\n"}, {"rules/x.md\n": "x\n"},
                        {"rules/x.md.": "x\n"}, {"rules./x.md": "x\n"}, {"rules/x.md ": "x\n"},
                        {"rules /x.md": "x\n"}, {"rules/x:y.md": "x\n"}, {"rules/x.md:stream": "x\n"},
                        {"rules/con.md": "x\n"}, {"Aux/x.md": "x\n"}, {"rules/LPT1": "x\n"},
                        {"rules/nul.tar.gz": "x\n"}):
            with self.assertRaises(ValueError, msg=repr(changes)):
                layout.build_tree(self.repo, self.base, changes)
