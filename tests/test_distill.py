import itertools
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from claudex import distill


ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
SESSION = "3f2a1b2c-1d2e-4f50-8a9b-0c1d2e3f4a5b"
ROOT = "D:/claudex-m1/demo"
COUNT = itertools.count(1)


def uid():
    return f"00000000-0000-4000-8000-{next(COUNT):012x}"


def record(kind, content, prompt=None, **extra):
    item = {"type": kind, "uuid": uid(), "sessionId": SESSION, "cwd": ROOT, "version": "2.1.309",
            "isSidechain": False, "message": {"role": kind, "content": content}}
    if prompt:
        item["promptId"] = prompt
    return item | extra


def ask(text, pid, human=True):
    origin = {"origin": {"kind": "human"}, "promptSource": "sdk"} if human else {"turnOrigin": "task_notification"}
    return record("user", text, pid, **origin)


def tool(name, args, pid, ok=True, output="done"):
    tid = "toolu_" + uid()[-12:]
    use = record("assistant", [{"type": "tool_use", "id": tid, "name": name, "input": args}])
    result = record("user", [{"type": "tool_result", "tool_use_id": tid, "content": output, "is_error": not ok}],
                    pid, toolUseResult={"stdout": output, "interrupted": False})
    return [use, result]


def say(text, thinking=None):
    blocks = [{"type": "thinking", "thinking": thinking}] if thinking else []
    return record("assistant", blocks + [{"type": "text", "text": text}])


def lines(records):
    return b"".join(json.dumps(r, ensure_ascii=False).encode("utf-8") + b"\n" for r in records)


class ReaderTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "session.jsonl"

    def test_reader_keeps_whole_main_chain_lines_once(self):
        self.assertEqual((distill.MAX_LINE, distill.MAX_WINDOW), (1 << 20, 32 << 20))
        first, reply, last = ask("Check the export", "p1"), say("Checked"), ask("Next", "p2")
        skipped = [dict(say("side"), isSidechain=True), dict(ask("meta", "p1"), isMeta=True),
                   dict(ask("summary", "p1"), isCompactSummary=True), {"type": "attachment", "cwd": "D:/elsewhere"},
                   {"type": "api-request-blob", "uuid": uid()}, dict(first)]
        huge = ask("x" * (distill.MAX_LINE + 10), "p1")
        data = lines([first, reply, *skipped, huge]) + b"{not json\n" + lines([last])
        self.path.write_bytes(data + b'{"type": "user", "uuid": "unfinished')
        window = distill.read_window(self.path, 0)
        self.assertEqual([r["uuid"] for r in window["records"]], [first["uuid"], reply["uuid"], last["uuid"]])
        self.assertEqual(window["starts"][0], 0)
        self.assertEqual(window["next"], len(data))
        self.assertEqual((window["skipped"], window["unparsable"], window["truncated"]), (1, 1, False))
        self.assertEqual(window["version"], "2.1.309")
        self.assertEqual(window["cwds"], {ROOT: 0, "D:/elsewhere": data.index(b'{"type": "attachment"')})
        # A window deduplicates only within itself and stops before a line that runs past its end.
        second = distill.read_window(self.path, window["starts"][1], window["starts"][2] + 5)
        self.assertEqual([r["uuid"] for r in second["records"]], [reply["uuid"], first["uuid"]])
        self.assertEqual(second["next"], window["starts"][2])
        self.assertEqual(distill.read_window(self.path, len(data))["records"], [])
        with self.assertRaisesRegex(ValueError, "shorter"):
            distill.read_window(self.path, len(data) + 4096)

    def test_reader_scans_only_the_newest_window(self):
        records = [ask(f"prompt {n}", f"p{n}") for n in range(40)]
        data = lines(records)
        self.path.write_bytes(data)
        with patch.object(distill, "MAX_WINDOW", 1000):
            window = distill.read_window(self.path, 0)
        self.assertTrue(window["truncated"])
        kept = [r["uuid"] for r in window["records"]]
        self.assertEqual(kept, [r["uuid"] for r in records[-len(kept):]])
        self.assertLessEqual(len(data) - window["starts"][0], 1000)
        self.assertEqual(window["next"], len(data))
        with patch.object(distill, "MAX_WINDOW", 50), patch.object(distill, "MAX_LINE", 40):
            self.assertEqual(distill.read_window(self.path, 0)["records"], [])


if __name__ == "__main__":
    unittest.main()
