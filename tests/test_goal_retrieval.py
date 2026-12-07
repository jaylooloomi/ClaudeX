"""Goal acceptance set for context retrieval (C-11, owner condition 5): SYNTHETIC entries and queries.

Evidence level: unit/synthetic. These cases are written by the developer; they are not real-host or real-person
results and say nothing about v1 completion. Every category must pass: positive, negative (other stack, "don't run
tests this time", other project, other OS), cross-language (zh query for an en entry and the reverse) and paraphrase.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from neuron_hands import concepts, pool, repository, search

OWNER = {"actor": "owner", "scopes": ["global", "project:alpha", "project:beta"]}


def entry(ident, title, body, applies, excludes="", scope="global", **extra):
    return {"id": ident, "topic": "goal-set", "type": "lesson", "status": "active", "scope": scope, "title": title,
            "body": body, "why": "Synthetic acceptance entry.", "source_ref": "synthetic-goal-set",
            "applies": applies, "excludes": excludes, "evidence": "synthetic", "basis": "observed",
            "approved_at": "2026-12-07T10:00:00Z", "proposed_at": "2026-12-07T09:59:00Z", **extra}


ENTRIES = [
    entry("verify-before-done", "Run the test suite before reporting a task complete",
          "After changing code, run the project's tests and read the result before telling the owner the work is "
          "finished.", "finishing a code change", excludes="not run tests; skip tests",
          context={"task_kind": ["code-change"]}),
    entry("pytest-x", "Use pytest -x to stop at the first failure",
          "In a pytest suite, pass -x so the run stops at the first failing test and the cause stays readable.",
          "debugging a failing python test run", context={"stack": ["pytest"], "language": ["python"]}),
    entry("unittest-discover", "Run unittest discover with an explicit start folder",
          "With the unittest runner, call discover with -s tests so every test module is found.",
          "running python unit tests", context={"stack": ["unittest"], "language": ["python"]}),
    entry("crlf-diff", "Normalize CRLF line endings before diffing generated files",
          "Convert CRLF to LF before comparing generated files, or every line shows as changed.",
          "comparing generated text files", tags=["line endings", "換行符號"], context={"os": ["Windows"]}),
    entry("zh-commit-message", "提交訊息使用祈使句",
          "撰寫提交訊息時以祈使句開頭，第一行簡短說明變更目的，細節放在內文。", "撰寫提交訊息"),
    entry("zh-lockfile", "更新依賴後一併提交鎖定檔",
          "更新套件版本後，把鎖定檔和設定檔放在同一個提交，避免別台機器安裝到不同版本。", "更新依賴版本",
          tags=["lockfile", "鎖定檔"]),
    entry("alpha-release", "Deploy alpha with the blue-green script",
          "Alpha releases go out through the blue-green deploy script; never deploy by hand.", "releasing alpha",
          scope="project:alpha"),
    entry("doc-links", "Review documentation links after moving a page",
          "When a page moves, search the docs for its old path and fix every link.", "moving a documentation page"),
]

# (category, label, args, expected first result or None, IDs that must be absent)
CASES = [
    ("positive", "plain query", {"query": "run tests before done"}, "verify-before-done", ()),
    ("positive", "declared stack", {"query": "pytest stop first failure", "context": {"stack": "pytest"}},
     "pytest-x", ()),
    ("positive", "own project", {"query": "deploy alpha release", "context": {"project": "alpha"}},
     "alpha-release", ()),
    ("positive", "os alias", {"query": "line endings diff", "context": {"os": "win32"}}, "crlf-diff", ()),
    ("positive", "no false exclusion",
     {"query": "run tests before done", "task": "run the tests, not the linter"}, "verify-before-done", ()),
    ("negative", "other stack", {"query": "run python tests", "context": {"stack": ["unittest"]}},
     "unittest-discover", ("pytest-x",)),
    ("negative", "don't run tests (en)",
     {"query": "verify before done", "task": "this time don't run tests, only update the README"}, None,
     ("verify-before-done",)),
    ("negative", "don't run tests (zh)", {"query": "完成前驗證", "task": "這次不用跑測試，只改 README"}, None,
     ("verify-before-done",)),
    ("negative", "other project", {"query": "deploy alpha release", "context": {"project": "beta"}}, None,
     ("alpha-release",)),
    ("negative", "other OS", {"query": "line endings diff", "context": {"os": "macOS"}}, None, ("crlf-diff",)),
    ("cross-language", "zh query, en entry", {"query": "修改程式後要先跑測試再回報完成"}, "verify-before-done", ()),
    ("cross-language", "zh alias, en entry", {"query": "換行符號造成 diff 雜訊"}, "crlf-diff", ()),
    ("cross-language", "en query, zh entry", {"query": "commit message style"}, "zh-commit-message", ()),
    ("cross-language", "en alias, zh entry", {"query": "commit the lockfile after updating dependencies"},
     "zh-lockfile", ()),
    ("paraphrase", "verify my edit", {"query": "how should I verify my edit before saying done"},
     "verify-before-done", ()),
    ("paraphrase", "check before claiming", {"query": "what to check before I claim the change works"},
     "verify-before-done", ()),
    ("paraphrase", "stop at first failing", {"query": "halt when the first test fails", "context": {"stack": "pytest"}},
     "pytest-x", ()),
]

# Review 2026-12-07: cases the independent reviewers wrote against this corpus, kept apart from CASES and reported
# on their own (docs/pool.md#context). At 28552b1, before the fix, 1 of 12 passed; they then drove the fix (clause breaks, the
# negation's scope, OS editions, 交付), so they are no longer unseen either. (category, label, args, first, absent)
HELD_OUT = [
    ("false-exclusion", "commit until tests", {"query": "run tests before done",
                                               "task": "don't commit until you run the tests"}, "verify-before-done", ()),
    ("false-exclusion", "never push without tests", {"query": "run tests before done",
                                                     "task": "never push without running tests first"},
     "verify-before-done", ()),
    ("false-exclusion", "zh not done before tests", {"query": "run tests before done", "task": "不要在跑測試前就說完成"},
     "verify-before-done", ()),
    ("false-exclusion", "task: done without tests", {"query": "verify before done",
                                                     "task": "don't say done without running tests"},
     "verify-before-done", ()),
    ("false-exclusion", "query only: done without tests", {"query": "don't say done without running tests"},
     "verify-before-done", ()),
    ("false-exclusion", "query only: never report", {"query": "never report done without running the tests"},
     "verify-before-done", ()),
    ("negative", "no need for tests", {"query": "verify before done", "task": "no need for tests this round, just docs"},
     None, ("verify-before-done",)),
    ("negative", "tests unnecessary", {"query": "verify before done", "task": "tests are unnecessary here"}, None,
     ("verify-before-done",)),
    ("negative", "zh object first", {"query": "verify before done", "task": "測試先不用跑"}, None,
     ("verify-before-done",)),
    ("negative", "zh skip", {"query": "verify before done", "task": "跳過測試"}, None, ("verify-before-done",)),
    ("paraphrase", "zh deliver after tests pass", {"query": "確認測試通過後再交付"}, "verify-before-done", ()),
    ("os-label", "Windows 11", {"query": "line endings", "context": {"os": "Windows 11"}}, "crlf-diff", ()),
]


def build(root):
    repo = Path(root, "goal-pool")
    repository.dispatch("init", repo, OWNER, {})
    path = repo / "experiences" / "general" / "goal-set.md"
    path.parent.mkdir(parents=True)
    path.write_text(pool.format_topic(ENTRIES), encoding="utf-8")
    repository.git(repo, "add", "--", str(path))
    repository.git(repo, "commit", "-qm", "Synthetic Goal retrieval set")
    return repo


def evaluate(repo, cases=CASES):
    """Run every case; returns {category: [passed, total]} and the failed labels."""
    rates, failed = {}, []
    for category, label, args, first, absent in cases:
        ids = [r["id"] for r in search.dispatch("search", repo, OWNER, args)["results"]]
        ok = (first is None or (ids[:1] == [first])) and not set(absent) & set(ids)
        if absent:
            # Control: without the task and context the same query finds them, so the filter is what left them out.
            plain = {k: v for k, v in args.items() if k not in {"task", "context"}}
            found = {r["id"] for r in search.dispatch("search", repo, OWNER, {**plain, "limit": 10})["results"]}
            ok = ok and set(absent) <= found
        rate = rates.setdefault(category, [0, 0])
        rate[0] += ok
        rate[1] += 1
        if not ok:
            failed.append((category, label, ids))
    return rates, failed


class GoalRetrievalTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(search.forget)
        self.root = temp.name

    def test_every_category_passes(self):
        repo = build(self.root)
        rates, failed = evaluate(repo)
        self.assertEqual(set(rates), {"positive", "negative", "cross-language", "paraphrase"})
        self.assertEqual(failed, [], rates)
        self.assertTrue(all(passed == total for passed, total in rates.values()), rates)

    def test_reviewer_cases_pass(self):
        rates, failed = evaluate(build(self.root), HELD_OUT)
        self.assertEqual(failed, [], rates)
        self.assertEqual(sum(total for _, total in rates.values()), 12)

    def test_get_keeps_a_rule_the_task_asks_for(self):
        repo = build(self.root)
        got = search.dispatch("get", repo, OWNER, {"id": "verify-before-done",
                                                   "task": "don't commit until you run the tests"})
        self.assertEqual(got["entry"]["id"], "verify-before-done")
        with self.assertRaises(ValueError):
            search.dispatch("get", repo, OWNER, {"id": "verify-before-done", "task": "這次不用跑測試"})

    def test_literal_matching_alone_fails_the_set(self):
        # Condition 5: the structured filter alone failed negative, cross-language and paraphrase cases (11 of 17
        # passed on 2026-12-07), so the minimum (concepts: stemming, a small zh/en work-term map, bilingual tags)
        # was added. Keep that evidence.
        with patch.object(concepts, "terms", return_value=[]), patch.object(concepts, "phrases", return_value=[]):
            rates, failed = evaluate(build(self.root))
        missed = {category for category, _, _ in failed}
        self.assertTrue({"negative", "cross-language", "paraphrase"} <= missed, rates)

    def test_get_marks_not_applicable_instead_of_hiding(self):
        repo = build(self.root)
        got = search.dispatch("get", repo, OWNER, {"id": "pytest-x", "context": {"stack": "unittest"}})["entry"]
        self.assertEqual(got["not_applicable"], ["stack"])
        got = search.dispatch("get", repo, OWNER, {"id": "pytest-x", "context": {"stack": ["pytest", "tox"]}})
        self.assertNotIn("not_applicable", got["entry"])
        got = search.dispatch("get", repo, OWNER, {"id": "alpha-release", "context": {"project": "beta"}})["entry"]
        self.assertEqual(got["not_applicable"], ["project"])
        # An entry with no declared field is never filtered by it.
        got = search.dispatch("get", repo, OWNER, {"id": "doc-links", "context": {"stack": "unittest"}})["entry"]
        self.assertNotIn("not_applicable", got)

    def test_index_and_export_apply_the_same_context(self):
        repo = build(self.root)
        index = search.dispatch("index", repo, OWNER, {"limit": 10, "context": {"stack": "unittest", "os": "linux"}})
        self.assertNotIn("pytest-x", index["markdown"])
        self.assertNotIn("crlf-diff", index["markdown"])
        self.assertIn("unittest-discover", index["markdown"])
        markdown = search.dispatch("export", repo, OWNER, {"query": "pytest", "context": {"stack": "pytest"}})
        self.assertIn("Context: stack=pytest; language=python", markdown["markdown"])
        found = search.dispatch("search", repo, OWNER, {"query": "pytest"})["results"]
        self.assertEqual(found[0]["context"], {"stack": ["pytest"], "language": ["python"]})

    def test_request_context_is_validated(self):
        repo = build(self.root)
        for bad in ({"shell": "bash"}, {"stack": []}, {"stack": [1]}, "pytest", {"stack": ["a|b"]}, {}):
            with self.assertRaises(ValueError):
                search.dispatch("search", repo, OWNER, {"query": "pytest", "context": bad})


class ConceptTest(unittest.TestCase):
    def test_stemming_and_bilingual_terms(self):
        self.assertEqual(concepts.terms("verifying"), concepts.terms("verified"))
        self.assertEqual(concepts.terms("tests"), concepts.terms("testing"))
        self.assertIn("test", concepts.terms("跑測試"))
        self.assertIn("verify", concepts.terms("驗證"))
        self.assertEqual(concepts.terms("inspect"), ["inspect"])  # shares the plain word's index row
        self.assertEqual(concepts.terms("the a to"), [])

    def test_exclusion_phrases_need_two_terms_in_order(self):
        phrase = concepts.phrases("the owner says not to run tests")
        self.assertEqual(len(phrase), 1)
        for task, hit in (("don't run the tests this time", True), ("這次不要跑測試", True),
                          ("run the tests, not the linter", False), ("tests", False),
                          ("not now; later we run a long migration and then tests", False),
                          # Review 2026-12-07: the negation's scope, both ways.
                          ("no need for tests this round", True), ("tests are unnecessary here", True),
                          ("測試先不用跑", True), ("finish without running tests", True),
                          ("don't commit until you run the tests", False),
                          ("never push without running tests first", False), ("不要在跑測試前就說完成", False),
                          ("don't say done without running tests", False), ("不要跳過測試", False),
                          ("跑測試前不要說完成", False), ("tests first, never skip them", False)):
            with self.subTest(task=task):
                self.assertEqual(concepts.follows(phrase[0], concepts.positions(task)), hit)
        skip = concepts.phrases("skip tests")[0]
        for task, hit in (("跳過測試", True), ("skip running the tests", True), ("don't skip tests", False),
                          ("不要跳過測試", False)):
            with self.subTest(task=task):
                self.assertEqual(concepts.follows(skip, concepts.positions(task)), hit)
        self.assertEqual(concepts.phrases("pytest; windows"), [])  # one-word phrases stay literal
        self.assertEqual(concepts.decode(concepts.encode(phrase)), phrase)


class ContextFieldTest(unittest.TestCase):
    def test_entry_context_is_validated(self):
        base = {k: v for k, v in entry("x", "t", "b", "a").items() if k not in {"approved_at", "proposed_at"}}
        self.assertEqual(pool.validate({**base, "context": {"stack": [" pytest ", "pytest"]}})["context"],
                         {"stack": ["pytest"]})
        for bad in ({}, {"project": ["alpha"]}, {"stack": []}, {"stack": "pytest"}, {"os": ["a\tb"]},
                    {"os": ["x" * 61]}, {"stack": [str(n) for n in range(9)]}):
            with self.subTest(context=bad), self.assertRaises(ValueError):
                pool.validate({**base, "context": bad})


if __name__ == "__main__":
    unittest.main()
