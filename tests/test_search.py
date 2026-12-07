from contextlib import closing
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from neuron_hands import layout, pool, repository, search


ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
_connect = sqlite3.connect


def record(ident, topic="checks", **extra):
    entry = dict(id=ident, topic=topic, type="lesson", status="active", scope="global",
                 title="Delivery file check", body="Check the output exists.",
                 source_ref="example-run", why="An empty output fails acceptance.",
                 applies="delivery", excludes="", evidence="Fixture passed",
                 approved_at="2026-11-28T20:00:00Z", proposed_at="2026-11-28T19:59:00Z")
    return {**entry, **extra}


class SearchTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name, "memory")
        self.owner = {"actor": "owner", "scopes": ["global", "project:demo"]}
        repository.dispatch("init", self.repo, self.owner, {})
        (self.repo / "memory").mkdir()
        self.addCleanup(search.forget)

    def save(self, topic, entries, commit=True, folder="memory"):
        path = self.repo / folder / (topic + ".md")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(pool.format_topic(entries), encoding="utf-8")
        if commit:
            repository.git(self.repo, "add", "--", str(path))
            repository.git(self.repo, "commit", "-qm", "Synthetic topic update")
        return path

    def call(self, action, args, context=None):
        return search.dispatch(action, self.repo, self.owner if context is None else context, args)

    def test_all_read_paths_scope_status_and_exclusion(self):
        items = [record("approved"), record("private", scope="project:other"),
                 record("retired", status="disabled"), record("old", status="superseded"),
                 record("skip", excludes="prototype")]
        self.save("checks", items)
        query = {"query": "delivery", "task": "prototype"}
        result = self.call("search", query)
        self.assertEqual([r["id"] for r in result["results"]], ["approved"])
        for ident in ("private", "retired", "old", "skip"):
            with self.assertRaises(ValueError):
                self.call("get", {"id": ident, "task": "prototype"})
        markdown = self.call("export", query)["markdown"]
        self.assertIn("ID: approved", markdown)
        self.assertNotIn("ID: private", markdown)
        self.assertEqual(self.call("search", query, {})["results"], [])
        with self.assertRaises(ValueError):
            self.call("search", {**query, "scopes": ["project:other"]})
        with self.assertRaises(ValueError):
            self.call("reindex", {}, {"actor": "host"})

    def test_stable_id_current_commit_only_and_incremental(self):
        self.save("checks", [record("rule")])
        self.save("other", [record("second", "other")])
        first = self.call("get", {"id": "rule"})
        revised = record("rule", title="Release audit", body="Confirm checksum.")
        path = self.save("checks", [revised], commit=False)
        self.assertEqual(first, self.call("get", {"id": "rule"}))
        repository.git(self.repo, "add", "--", str(path))
        repository.git(self.repo, "commit", "-qm", "Update synthetic rule")
        with patch.object(pool, "parse_topic", wraps=pool.parse_topic) as parser:
            current = self.call("get", {"id": "rule"})
            self.assertEqual(parser.call_count, 1)
            self.call("search", {"query": "checksum"})
            self.assertEqual(parser.call_count, 1)
        self.assertNotEqual(first["version"], current["version"])
        self.assertEqual(current["entry"]["body"], "Confirm checksum.")
        self.save("checks", [dict(revised, status="disabled")])
        self.assertEqual(self.call("search", {"query": "checksum"})["results"], [])
        report = self.call("reindex", {})
        self.assertEqual((report["topics"], report["entries"]), (2, 2))
        self.assertTrue(repository.clean(self.repo))

    def test_read_only_cli_cold_warm_and_stale(self):
        item = record("approved")
        topic = self.save("checks", [item, record("other", scope="project:other"),
                                     record("retired", status="disabled"), record("skip", excludes="demo")])
        gitdir = self.repo / ".git"
        private = gitdir / "claudex"
        flags = [sys.executable, "-B", "-m", "neuron_hands", "--repo", str(self.repo), "--read-only"]
        query = {"query": "delivery", "task": "demo"}

        def cli(action, args):
            return subprocess.check_output([*flags, action, "--json", json.dumps(args)], encoding="utf-8",
                                           cwd=repository.PRODUCT, env=ENV)

        topic.touch()  # A status call may otherwise refresh the cached mtime in the Git index.
        index = gitdir / "index"
        index_before = (index.stat().st_mtime_ns, index.read_bytes())
        version = repository.head(self.repo)
        self.assertEqual(json.loads(cli("status", {})), {
            "version": version, "clean": True, "remote": None, "branch": "main"})
        topic.write_text("uncommitted synthetic change", encoding="utf-8")
        self.assertFalse(json.loads(cli("status", {}))["clean"])
        self.assertEqual((index.stat().st_mtime_ns, index.read_bytes()), index_before)
        cold = json.loads(cli("search", query))
        self.assertEqual([r["id"] for r in cold["results"]], ["approved"])
        self.assertEqual(json.loads(cli("get", {"id": "approved"}))["entry"]["body"], item["body"])
        self.assertIn("approved", cli("index", {"task": "demo"}))
        self.assertIn("ID: approved", cli("export", query))
        self.assertEqual(sorted(private.iterdir()), [private / "commits.jsonl", private / "config.json"])

        # A normal writable read builds the reusable cache. A read-only call
        # can use this exact revision without parsing topic files again.
        self.assertEqual(self.call("search", query), cold)
        cache = private / search.INDEX_FILE
        before = (cache.stat().st_mtime_ns, cache.read_bytes())
        with patch.object(pool, "parse_topic", wraps=pool.parse_topic) as parser:
            self.assertEqual(self.call("search", query, {**self.owner, "read_only": True}), cold)
            parser.assert_not_called()
        self.save("checks", [dict(item, body="Revised after review.")])
        detail = json.loads(cli("get", {"id": "approved"}))
        self.assertEqual(detail["entry"]["body"], "Revised after review.")
        self.assertEqual(detail["version"], repository.head(self.repo))
        self.assertNotEqual(detail["version"], version)
        self.assertEqual((cache.stat().st_mtime_ns, cache.read_bytes()), before)
        self.assertEqual(sorted(private.iterdir()), [private / "commits.jsonl", private / "config.json", cache])

    def test_read_only_recovers_from_damaged_disposable_index(self):
        self.save("checks", [record("approved"), record("hidden", scope="project:other")])
        self.call("reindex", {})
        cache = repository.private_dir(self.repo) / search.INDEX_FILE
        damaged = bytes(18) + b"\x01\x01" + bytes(100)
        cache.write_bytes(damaged)
        result = self.call("search", {"query": "delivery"}, {**self.owner, "read_only": True})
        self.assertEqual([r["id"] for r in result["results"]], ["approved"])
        self.assertEqual(cache.read_bytes(), damaged)

    def test_read_only_reuses_its_index_and_refreshes_changed_topics(self):
        # RO-1: a read-only process keeps its index after HEAD moves and parses only changed topics.
        for name in ("alpha", "beta", "gamma"):
            self.save(name, [record(name, name)])
        reader = {**self.owner, "read_only": True}
        with patch.object(pool, "parse_topic", wraps=pool.parse_topic) as parser:
            self.assertEqual(len(self.call("search", {"query": "delivery"}, reader)["results"]), 3)
            self.assertEqual(parser.call_count, 3)
            self.save("beta", [record("beta", "beta", title="Revised delivery check")])
            parser.reset_mock()
            found = self.call("search", {"query": "revised"}, reader)["results"]
            self.assertEqual([r["id"] for r in found], ["beta"])
            self.assertEqual(parser.call_count, 1)
            parser.reset_mock()
            self.call("search", {"query": "delivery"}, reader)
            parser.assert_not_called()
            repository.git(self.repo, "rm", "-q", "--", "memory/gamma.md")
            repository.git(self.repo, "commit", "-qm", "Remove a topic")
            found = self.call("search", {"query": "delivery"}, reader)["results"]
            self.assertEqual(sorted(r["id"] for r in found), ["alpha", "beta"])
            parser.assert_not_called()
        self.assertFalse((repository.private_dir(self.repo) / search.INDEX_FILE).exists())

    def test_read_only_starts_from_a_stale_disk_index(self):
        for name in ("alpha", "beta", "gamma"):
            self.save(name, [record(name, name)])
        self.call("reindex", {})
        cache = repository.private_dir(self.repo) / search.INDEX_FILE
        before = cache.read_bytes()
        self.save("beta", [record("beta", "beta", title="Revised delivery check")])
        with patch.object(pool, "parse_topic", wraps=pool.parse_topic) as parser:
            found = self.call("search", {"query": "revised"}, {**self.owner, "read_only": True})["results"]
            self.assertEqual(parser.call_count, 1)
        self.assertEqual([r["id"] for r in found], ["beta"])
        self.assertEqual(cache.read_bytes(), before)

    def test_a_failed_read_only_refresh_is_not_kept(self):
        self.save("alpha", [record("alpha", "alpha")])
        reader = {**self.owner, "read_only": True}
        self.call("search", {"query": "delivery"}, reader)
        self.save("beta", [record("alpha", "beta")])  # One ID in two topic files.
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.call("search", {"query": "delivery"}, reader)
        repository.git(self.repo, "rm", "-q", "--", "memory/beta.md")
        repository.git(self.repo, "commit", "-qm", "Remove the duplicate")
        self.assertEqual([r["id"] for r in self.call("search", {"query": "delivery"}, reader)["results"]],
                         ["alpha"])

    def test_writable_reads_and_reindex_rebuild_a_corrupt_index(self):
        # IDX-1: a damaged disposable index never blocks reads or reindex.
        self.save("checks", [record("approved")])
        cache = repository.private_dir(self.repo) / search.INDEX_FILE
        for action, args in (("search", {"query": "delivery"}), ("reindex", {})):
            cache.write_bytes(b"not a database" + bytes(4096))
            result = self.call(action, args)
            if action == "search":
                self.assertEqual([r["id"] for r in result["results"]], ["approved"])
            else:
                self.assertEqual((result["topics"], result["entries"]), (1, 1))
            with closing(sqlite3.connect(cache)) as conn:
                self.assertEqual(conn.execute("SELECT value FROM metadata").fetchone(),
                                 (repository.head(self.repo),))

    def test_a_locked_index_is_reported_not_deleted(self):
        self.save("checks", [record("approved")])
        self.call("reindex", {})
        cache = repository.private_dir(self.repo) / search.INDEX_FILE
        self.save("checks", [record("approved", title="Changed")])
        with closing(sqlite3.connect(cache)) as holder:
            holder.execute("BEGIN EXCLUSIVE")
            with patch.object(sqlite3, "connect", lambda *a, **k: _connect(*a, **{**k, "timeout": 0})):
                with self.assertRaisesRegex(ValueError, "derived index unavailable"):
                    self.call("search", {"query": "delivery"})
            holder.rollback()
        self.assertTrue(cache.exists())

    def test_owner_history_and_scoped_catalog(self):
        item = record("approved")
        self.save("checks", [item, record("hidden", scope="project:other")])
        original = repository.head(self.repo)
        self.save("checks", [dict(item, title="Changed title")])
        self.assertEqual(self.call("get", {"id": "approved", "version": original})
                         ["entry"]["title"], item["title"])
        for context, ident in (({"actor": "host", "scopes": ["global"]}, "approved"),
                               (self.owner, "hidden")):
            with self.assertRaises(ValueError):
                self.call("get", {"id": ident, "version": original}, context)
        self.assertIn("memory/checks.md", self.call("index", {})["markdown"])
        self.assertNotIn("hidden", self.call("index", {})["markdown"])

    def test_feedback_updates_excluded_context(self):
        entry = record("rule")
        entry["feedback"] = [{"event_id": "f1", "version": "a" * 40, "context": "print layout",
                              "outcome": "inapplicable", "effect": "=", "attributable": False,
                              "why": "Fixture lacks a file", "evidence": "Synthetic review"}]
        self.save("checks", [entry])
        self.assertEqual(self.call("search", {"query": "delivery", "task": "print layout"})
                         ["results"], [])
        self.assertEqual(self.call("search", {"query": "delivery", "task": "app demo"})
                         ["results"][0]["id"], "rule")

    def test_time_context_reference_and_language(self):
        ref = {"repo": "demo", "path": "ui/view.py", "symbol": "Preview",
               "revision": "a" * 40}
        self.save("checks", [
            record("morning", approved_at="2026-11-28T08:00:00Z"),
            record("evening", scope="project:demo", title="確認交付產物", code_ref=ref),
        ])
        context = {**self.owner, "revisions": {"demo": "b" * 40}}
        found = self.call("search", {"query": "交付", "since": "2026-11-28T12:00:00Z"}, context)
        self.assertEqual(found["results"][0]["id"], "evening")
        self.assertEqual(found["results"][0]["freshness"], "stale")
        self.assertEqual(self.call("get", {"id": "evening"})["entry"]["freshness"], "unknown")
        self.assertEqual(self.call("get", {"id": "evening"}, {**self.owner, "revisions":
                         {"demo": "a" * 40}})["entry"]["freshness"], "current")
        self.assertEqual(self.call("search", {"query": "output", "until": "2026-11-28T12:00:00Z"})
                         ["results"][0]["id"], "morning")
        with self.assertRaises(ValueError):
            self.call("get", {"id": "evening"}, {"scopes": ["global", "project:elsewhere"]})

    def test_cli_rechecks_authorized_reference_after_project_commit(self):
        # Simulate an authorized host following the returned link in a disposable
        # project. The search service receives a revision label only.
        project = self.repo.parent / "demo"
        project.mkdir()
        repository.git(project, "init", "-q", "-b", "main")
        asset = project / "layout.txt"
        asset.write_text("grid A", encoding="utf-8")
        repository.git(project, "add", "--", "layout.txt")
        repository.git(project, "commit", "-qm", "First fixture layout")
        original = repository.head(project)
        ref = {"repo": "demo", "path": "layout.txt", "revision": original}
        self.save("checks", [record("layout", scope="project:demo", code_ref=ref)])
        asset.write_text("grid B", encoding="utf-8")
        repository.git(project, "add", "--", "layout.txt")
        repository.git(project, "commit", "-qm", "Revise fixture layout")
        revised = repository.head(project)
        cmd = [sys.executable, "-m", "neuron_hands", "--repo", str(self.repo),
               "--scope", "project:demo", "--revision", f"demo={revised}",
               "get", "--json", json.dumps({"id": "layout"})]
        result = json.loads(subprocess.check_output(cmd, cwd=repository.PRODUCT, env=ENV))
        self.assertEqual(result["entry"]["freshness"], "stale")
        path = result["entry"]["code_ref"]["path"]
        self.assertEqual(repository.git(project, "show", f"{revised}:{path}"), "grid B")
        self.assertNotIn("grid B", json.dumps(result))
        self.save("checks", [record("layout", scope="project:demo", code_ref={**ref, "revision": revised})])
        self.assertEqual(json.loads(subprocess.check_output(cmd, cwd=repository.PRODUCT, env=ENV))
                         ["entry"]["freshness"], "current")

    def test_task_switch_reranks_shared_query(self):
        self.save("checks", [record("a-design", applies="prototype"),
                             record("b-estimate", applies="cost estimates")])
        for task, expected in [("prototype", "a-design"), ("estimate cost", "b-estimate")]:
            results = self.call("search", {"query": "delivery", "task": task, "limit": 1})
            self.assertEqual(results["results"][0]["id"], expected)

    def test_rank_limits_absence_and_validation(self):
        self.save("checks", [record("incidental", body="A prototype."),
                             record("tagged", tags=["prototype"])])
        self.assertEqual(self.call("search", {"query": "prototype", "limit": 1})
                         ["results"][0]["id"], "tagged")
        for query in ("unmatched", "", "?!"):
            self.assertEqual(self.call("search", {"query": query})["results"], [])
        for args in ({"query": "delivery", "limit": True}, {"query": "x", "limit": 11},
                     {"query": "x", "since": "not-a-date"}, {"query": "x", "since": "2026-11-28"}):
            with self.assertRaises(ValueError):
                self.call("search", args)

    def test_loose_query_order_and_exclusions_across_rank_tiers(self):
        # BENCH-1 moved task fit and exclusions out of SQL; the order stays matched terms, task fit, weight, ID.
        self.save("checks", [
            record("a-both", body="Check output review."),  # two matched terms
            record("b-both-excluded", body="Check output review.", excludes="draft, prototype run"),
            record("c-fit", applies="prototype delivery"), record("d-plain"), record("e-plain"),
            record("f-tagged", tags=["output"]), record("g-scope", scope="project:other"),
        ])
        def ids(**args):
            return [r["id"] for r in self.call("search", {"query": "output review", **args})["results"]]
        self.assertEqual(ids(), ["a-both", "b-both-excluded", "f-tagged", "c-fit", "d-plain"])
        self.assertEqual(ids(task="prototype run"), ["a-both", "c-fit", "f-tagged", "d-plain", "e-plain"])
        self.assertEqual(ids(task="prototype run", limit=2), ["a-both", "c-fit"])
        self.assertEqual(ids(task="a prototype runner"), ["a-both", "b-both-excluded", "c-fit", "f-tagged", "d-plain"])
        self.assertEqual(ids(task="draft", limit=10), ["a-both", "f-tagged", "c-fit", "d-plain", "e-plain"])

    def test_task_fit_reads_indexed_applicability_words(self):
        # BENCH-1: a loose task query fits every candidate; tokenizing each applies text per query cost
        # about 90 ms at 10,000 entries, so fit counts words stored at index time instead.
        self.save("checks", [record(f"n-{i:02d}", applies=f"delivery area{i:02d}" + (" review" if i % 4 else ""))
                             for i in range(12)])
        self.call("reindex", {})
        for context in (self.owner, {**self.owner, "read_only": True}):
            with patch.object(search, "words", wraps=search.words) as tokenize:
                found = self.call("search", {"query": "output", "task": "delivery review", "limit": 3}, context)
            self.assertEqual([r["id"] for r in found["results"]], ["n-01", "n-02", "n-03"])
            self.assertLessEqual(tokenize.call_count, 1)  # the task itself, never a candidate's applies

    def test_legacy_topic_with_raw_separator_is_searchable(self):
        # Older writers left U+2028/U+2029 raw inside the front matter JSON.
        item = record("legacy", title="Delivery\u2028file check", why="Older\u2029writer")
        text = pool.format_topic([item]).replace("\\u2028", "\u2028").replace("\\u2029", "\u2029")
        self.assertIn("\u2028", text.partition("\n---\n")[0])
        path = self.repo / "memory" / "checks.md"
        path.write_text(text, encoding="utf-8")
        repository.git(self.repo, "add", "--", str(path))
        repository.git(self.repo, "commit", "-qm", "Legacy raw separator")
        self.assertEqual([r["id"] for r in self.call("search", {"query": "delivery"})["results"]], ["legacy"])
        self.assertEqual(self.call("get", {"id": "legacy"})["entry"]["title"], "Delivery\u2028file check")

    def test_extreme_timestamps_are_value_errors(self):
        self.save("checks", [record("approved")])
        for key, value in (("since", "0001-01-01T00:00:00+14:00"), ("until", "9999-12-31T23:59:59-14:00")):
            with self.assertRaisesRegex(ValueError, "range"):
                self.call("search", {"query": "delivery", key: value})

    def test_long_chinese_query_is_bounded_not_rejected(self):
        self.save("checks", [record("deliver", title="確認交付產物存在", body="交付前檢查輸出檔案存在且非空。")])
        text = ("我們這個原型專案需要在週五之前交付給客戶審查，請先確認所有輸出檔案都已經產生並且內容完整，"
                "接著檢查版面配置與色彩是否符合品牌規範，然後估算剩餘工作所需的人力成本與時程風險，"
                "最後整理一份簡短的交付說明，列出已知限制、待辦事項以及下一步需要擁有者決定的問題。")
        for size in (90, 97, 120):
            query = text[:size]
            self.assertGreater(len(search.words(query)), 80)
            result = self.call("search", {"query": query})
            self.assertEqual([r["id"] for r in result["results"]], ["deliver"])
            self.assertNotIn("truncated_terms", result)

    def test_query_term_cap_reports_truncation(self):
        self.save("checks", [record("deliver")])
        pairs = [a + b for a in "abcdefghijklmnopqrstuvwxyz" for b in "abcdefghijklmnopqrstuvwxyz"][:300]
        query = "交付 delivery " + " ".join(pairs)
        self.assertLessEqual(len(query), 1024)
        dropped = len(search.words(query)) - search.MAX_QUERY_TERMS
        self.assertGreater(dropped, 0)
        result = self.call("search", {"query": query})
        self.assertEqual(([r["id"] for r in result["results"]], result["truncated_terms"]), (["deliver"], dropped))
        self.assertEqual(self.call("export", {"query": query})["truncated_terms"], dropped)

    def test_topics_in_new_and_legacy_directories_are_indexed(self):
        # Approvals and layout-migrate write the new directories; legacy memory/ stays readable meanwhile.
        placed = {"preferences": record("tone", "tone", type="preference"),
                  "rules": record("check", "export", type="acceptance"),
                  "workflows": record("release", "release", type="template"),
                  "experiences/engineering": record("paths", "paths", domains=["engineering"]),
                  "experiences/general": record("misc", "misc", type="decision"),
                  "memory": record("legacy", "checks")}
        for folder, item in placed.items():
            self.save(item["topic"], [item], folder=folder)
        paths = {item["id"]: f"{folder}/{item['topic']}.md" for folder, item in placed.items()}
        found = self.call("search", {"query": "delivery", "limit": 10})["results"]
        self.assertEqual({r["id"]: r["path"] for r in found}, paths)
        self.assertEqual(self.call("get", {"id": "paths"})["entry"]["domains"], ["engineering"])
        self.assertIn("(paths in experiences/engineering/paths.md)", self.call("index", {"limit": 10})["markdown"])
        self.assertIn("Path: workflows/release.md", self.call("export", {"query": "delivery", "limit": 10})["markdown"])
        original = repository.head(self.repo)
        self.save("paths", [dict(placed["experiences/engineering"], title="Changed title")], folder="experiences/engineering")
        self.assertEqual(self.call("get", {"id": "paths", "version": original})["entry"]["title"], "Delivery file check")
        report = self.call("reindex", {})
        self.assertEqual((report["topics"], report["entries"]), (6, 6))

    def test_paths_outside_the_topic_layout_are_ignored(self):
        self.save("checks", [record("real")])
        base = repository.head(self.repo)
        # Reserved names cannot be checked out on Windows but can arrive in commits made elsewhere.
        strays = ("experiences/stray.md", "experiences/engineering/deep/nested.md", "preferences/sub/tone.md",
                  "workflows/Release.md", "rules/notes.txt", "rules/con.md", "experiences/aux/notes.md",
                  "inbox/candidate.md", "MEMORY.md", "experiences/cc-auto/notes.md")
        changes = {path: pool.format_topic([record(f"stray-{n}", "stray")]) for n, path in enumerate(strays)}
        with patch.object(layout, "_component_ok", lambda part: part not in ("", ".", "..")):
            tree = layout.build_tree(self.repo, base, changes)
        commit = repository.git(self.repo, "commit-tree", tree, "-p", base, "-m", "Synthetic stray files")
        repository.git(self.repo, "update-ref", "HEAD", commit)
        self.assertEqual([r["id"] for r in self.call("search", {"query": "delivery", "limit": 10})["results"]], ["real"])
        self.assertEqual(self.call("reindex", {})["topics"], 1)

    def test_moving_a_topic_to_its_new_directory_reparses_one_blob(self):
        self.save("checks", [record("moved")])
        self.save("other", [record("stay", "other")])
        self.call("search", {"query": "delivery"})
        repository.git(self.repo, "rm", "-q", "--", "memory/checks.md")
        self.save("checks", [record("moved")], folder="experiences/general")
        with patch.object(pool, "parse_topic", wraps=pool.parse_topic) as parser:
            found = self.call("search", {"query": "delivery"})["results"]
            self.assertEqual(parser.call_count, 1)
        self.assertEqual({r["id"]: r["path"] for r in found},
                         {"moved": "experiences/general/checks.md", "stay": "memory/other.md"})
        # As in approvals, one ID in two topic files is refused rather than guessed.
        self.save("checks", [record("moved")])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.call("search", {"query": "delivery"})

    def test_older_index_files_are_never_consulted(self):
        # A v1 index covered memory/ and rules/ only: at the same HEAD it would hide the new directories.
        # A v2 index has no applicability words (BENCH-1), so every task would fit nothing.
        self.save("tone", [record("tone", "tone", type="preference")], folder="preferences")
        # A v3 index stores entries without their trust level and basis as read (2026-12-07), so ranking would
        # treat every entry as provisional. A v4 index has no concept terms or work context (condition 5); a v5 index
        # reads OS editions and exclusion phrases as before the 2026-12-07 review.
        for name in ("search-v1.sqlite3", "search-v2.sqlite3", "search-v3.sqlite3", "search-v4.sqlite3",
                     "search-v5.sqlite3"):
            stale = repository.private_dir(self.repo) / name
            with closing(sqlite3.connect(stale)) as conn:
                search._schema(conn)
                conn.execute("INSERT INTO metadata VALUES('version',?)", (repository.head(self.repo),))
                conn.commit()
            before = stale.read_bytes()
            for context in ({**self.owner, "read_only": True}, self.owner):
                self.assertEqual([r["id"] for r in self.call("search", {"query": "delivery"}, context)["results"]],
                                 ["tone"])
            self.assertEqual(stale.read_bytes(), before)
            search.forget()
        self.assertEqual(search.INDEX_FILE, "search-v6.sqlite3")

    def test_domains_filter_matches_primary_and_related_domains(self):
        # An entry without domains matches no domain filter, not even general: that name only
        # labels the folder and index line of experiences filed without a domain.
        self.save("flow", [record("flow", "flow", type="template", domains=["product", "research", "engineering"])],
                  folder="workflows")
        self.save("paths", [record("paths", "paths", domains=["engineering"]),
                            record("hidden", "paths", scope="project:other", domains=["engineering"]),
                            record("retired", "paths", status="disabled", domains=["engineering"])],
                  folder="experiences/engineering")
        self.save("survey", [record("survey", "survey", domains=["market", "product"])], folder="experiences/market")
        self.save("stated", [record("stated", "stated", type="decision", domains=["general"])], folder="experiences/general")
        self.save("misc", [record("misc", "misc", type="decision")], folder="experiences/general")
        self.save("tone", [record("tone", "tone", type="preference")], folder="preferences")

        def ids(context=None, **args):
            return sorted(r["id"] for r in self.call("search", {"query": "delivery", "limit": 10, **args}, context)["results"])

        self.assertEqual(ids(), ["flow", "misc", "paths", "stated", "survey", "tone"])
        cases = {("research",): ["flow"], ("product",): ["flow", "survey"], ("engineering",): ["flow", "paths"],
                 ("engineering", "market"): ["flow", "paths", "survey"], ("general",): ["stated"], ("operations",): []}
        self.assertEqual({names: ids(domains=list(names)) for names in cases}, cases)
        self.assertEqual(ids({**self.owner, "read_only": True}, domains=["product"]), ["flow", "survey"])
        self.assertEqual(ids(query="unmatched", domains=["product"]), [])
        found = self.call("search", {"query": "delivery", "limit": 10})["results"]
        self.assertEqual({r["id"]: r.get("domains") for r in found if r["id"] in ("survey", "tone")},
                         {"survey": ["market", "product"], "tone": None})
        markdown = self.call("export", {"query": "delivery", "limit": 10, "domains": ["product"]})["markdown"]
        self.assertEqual([line for line in markdown.splitlines() if line.startswith("ID: ")], ["ID: flow", "ID: survey"])
        self.assertIn("ID: survey\nScope: global\nDomains: market, product\nSource: example-run\n", markdown)
        for action, args in (("get", {"id": "flow"}), ("index", {})):
            with self.assertRaisesRegex(ValueError, "unknown retrieval"):
                self.call(action, {**args, "domains": ["product"]})

    def test_domain_filter_values_follow_the_entry_rules(self):
        # The filter takes exactly what an entry's domains field takes and refuses the rest alike.
        self.save("checks", [record("tagged", domains=["research"])])
        for value in (["research"], ["product", "research"], [f"area-{n}" for n in range(5)], ["general"],
                      "research", [], None, ["Research"], ["con"], ["cc-hooks"], ["research", "research"],
                      [f"area-{n}" for n in range(6)], [1], ["x" * 81]):
            with self.subTest(domains=value):
                try:
                    pool.validate(record("probe", domains=value), stored=True)
                except ValueError as refused:
                    with self.assertRaises(ValueError) as caught:
                        self.call("search", {"query": "delivery", "domains": value})
                    self.assertEqual(str(caught.exception), str(refused))
                else:
                    found = self.call("search", {"query": "delivery", "domains": value})["results"]
                    self.assertEqual([r["id"] for r in found], ["tagged"] if "research" in value else [])
