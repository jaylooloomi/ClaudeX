"""The retrieval benchmark itself: its loose queries rank over the whole corpus and are checked (BENCH-1)."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import retrieval
from neuron_hands import search


class RetrievalBenchmarkTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        home = self.root / "home"
        env = {"NEURON_HANDS_HOME": str(home / ".neuron-hands"), "LOCALAPPDATA": str(home / "local"),
               "HOME": str(home), "USERPROFILE": str(home)}
        patcher = patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(search.forget)

    def test_loose_queries_are_measured_and_gated(self):
        # Every synthetic body shares the loose words, so ranking and exclusion run over every entry.
        row = retrieval.measure(self.root / "pool", 100, lambda text: None)
        loose = row["loose"]
        self.assertEqual(loose["warm"]["rounds"], 10 * len(retrieval.LOOSE))
        self.assertEqual(len(loose["queries"]), len(retrieval.LOOSE))
        for case in loose["queries"]:
            self.assertEqual(case["matched"], 96)  # 100 entries less the four wrong-scope decoys
            self.assertEqual(len(case["returned"]), 5)
            self.assertEqual(case["returned"], case["expected"])
            self.assertTrue(case["exact_result"])
            self.assertTrue({"p50_ms", "p95_ms"} <= case["warm"].keys())
        excluded = next(c for c in loose["queries"] if "archived batch 3" in c.get("task", ""))
        # Every seventh entry carries the excluded label; sample-00003 would otherwise be fourth.
        self.assertEqual(excluded["returned"],
                         ["sample-00000", "sample-00001", "sample-00002", "sample-00008", "sample-00009"])
        fit = next(c for c in loose["queries"] if c.get("task") == "synthetic development review")
        # Every fifth entry's applicability also names review, so the task reorders the first tier.
        self.assertEqual(fit["returned"],
                         ["sample-00000", "sample-00010", "sample-00015", "sample-00020", "sample-00025"])
        self.assertTrue(row["passed"])
        self.assertIn("loose_p95_ms", retrieval.GATES)

    def test_fixture_texts_vary_per_entry(self):
        # A shared applies or excludes text would let search's per-text memo hide the task-fit and exclusion cost.
        entries = [retrieval.sample(i) for i in range(10000)]
        self.assertEqual(len({e["applies"] for e in entries}), 10000)
        self.assertEqual(len({e["excludes"] for e in entries}), 10000)


if __name__ == "__main__":
    unittest.main()
