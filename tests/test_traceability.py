from collections import Counter
import csv
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "docs" / "requirements.csv"
TRACE = ROOT / "docs" / "traceability.md"
HEADER = ["ID", "規格來源（基準版本見 traceability.md）", "需求", "適用範圍", "階段",
          "驗收條件", "對應位置", "實際證據／限制", "狀態"]
STAGES = {"首版", "後續", "待定", "取捨", "參考"}
STATUSES = {"未開始", "實作中", "已實作未測", "驗收通過", "失敗", "受阻", "部分已測", "後續／不適用"}
UNTESTED = {"未開始", "實作中", "已實作未測"}
LATER = "後續／不適用"
SOURCE = re.compile(r"^(?:18c217f:)?([\w./-]+?\.md)(?:#L\d+(?:-L\d+)?)?$")


def read_matrix():
    with MATRIX.open(encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))


class MatrixTest(unittest.TestCase):
    def test_rows_keep_the_schema(self):
        rows = read_matrix()
        self.assertEqual(rows[0], HEADER)
        ids = [row[0] for row in rows[1:]]
        self.assertEqual(len(ids), len(set(ids)))
        for row in rows[1:]:
            self.assertEqual(len(row), len(HEADER), row[0])
            self.assertRegex(row[0], r"^[A-Z]+-\d{2}$")
            self.assertIn(row[4], STAGES, row[0])
            self.assertIn(row[8], STATUSES, row[0])
            if row[4] == "首版":
                self.assertNotEqual(row[8], LATER, row[0])
                self.assertTrue(all(row[i].strip() for i in (2, 5, 6, 7)), row[0])
            else:
                self.assertEqual(row[8], LATER, row[0])

    def test_sources_name_files_in_the_repository(self):
        for row in read_matrix()[1:]:
            for source in row[1].split("; "):
                match = SOURCE.match(source)
                self.assertIsNotNone(match, (row[0], source))
                self.assertTrue((ROOT / match.group(1)).is_file(), (row[0], source))

    def test_traceability_counts_match_the_matrix(self):
        rows = read_matrix()[1:]
        first = [row for row in rows if row[4] == "首版"]
        status = Counter(row[8] for row in first)
        text = TRACE.read_text(encoding="utf-8")
        found = re.search(r"(\d+) 個追蹤項中有 (\d+) 個首版項：(\d+) 項驗收通過、(\d+) 項部分已測、"
                          r"(\d+) 項受阻、(\d+) 項完全未測、(\d+) 項已執行後仍失敗；另有 (\d+) 項不計入首版", text)
        self.assertIsNotNone(found)
        self.assertEqual([int(n) for n in found.groups()],
                         [len(rows), len(first), status["驗收通過"], status["部分已測"], status["受阻"],
                          sum(status[s] for s in UNTESTED), status["失敗"], len(rows) - len(first)])
        stages = Counter(row[4] for row in rows if row[4] != "首版")
        later = re.search(r"（後續 (\d+)、參考 (\d+)、待定 (\d+)、取捨 (\d+)）", text)
        self.assertIsNotNone(later)
        self.assertEqual([int(n) for n in later.groups()],
                         [stages["後續"], stages["參考"], stages["待定"], stages["取捨"]])
        for name in ("部分已測", "受阻"):
            listed = re.search(name + r"列：([A-Z0-9、-]+)。", text)
            self.assertIsNotNone(listed, name)
            self.assertEqual(listed.group(1).split("、"), [row[0] for row in first if row[8] == name])


if __name__ == "__main__":
    unittest.main()
