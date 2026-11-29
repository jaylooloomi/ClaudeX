"""Inbox intake checks with synthetic pools and agent-written files only."""
import codecs
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from claudex import inbox, pool, repository


def entry(**changes):
    return dict(dict(id="windows-paths", topic="windows-paths", type="lesson", scope="global",
                     domains=["engineering"], title="Quote Windows paths in Git Bash",
                     why="Backslashes were consumed by the shell in a verified run.",
                     applies="Git Bash commands on Windows", excludes="PowerShell scripts",
                     evidence="verification pattern matched; exit 0", source_ref="agent:demo-session"), **changes)


def document(item=None, body="Pass Windows paths with forward slashes inside single quotes.", **front):
    """An inbox file as RULES.md tells agents to write it: one-line JSON front matter, then the body."""
    front = {"intent": "candidate", "entry": entry() if item is None else item, **front}
    return ("---\n" + json.dumps(front, ensure_ascii=False) + "\n---\n" + body + "\n").encode("utf-8")


def event_of(data):
    return "ib-" + hashlib.sha256(data).hexdigest()[:40]


class InboxTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name) / "pool"
        self.owner = {"actor": "owner", "channel": "owner-cli", "scopes": ["global", "project:demo"]}
        repository.dispatch("init", self.repo, self.owner, {})
        # Line 3's init lists inbox/ in .gitignore, so inbox files never enter Git.
        (self.repo / ".gitignore").write_text("inbox/\n", encoding="utf-8")
        repository.git(self.repo, "add", "--", ".gitignore")
        repository.git(self.repo, "commit", "-qm", "Ignore the inbox")
        self.inbox = self.repo / "inbox"
        self.inbox.mkdir()

    def put(self, name, data):
        (self.inbox / name).write_bytes(data)
        return data

    def pending(self):
        return pool.dispatch("pending", self.repo, self.owner, {})["candidates"]

    def record(self, event):
        path = self.repo / ".git" / "claudex" / "pool" / f"event-{event}.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def test_valid_file_enters_review_through_the_inbox_channel(self):
        self.assertEqual(inbox.ingest(self.repo)["ingested"], [])
        self.assertEqual(inbox.list_errors(self.repo)["errors"], [])
        self.assertFalse((self.repo / ".git" / "claudex" / "inbox").exists())
        # The file's own event_id is ignored, even one with a reserved prefix.
        data = self.put("windows-paths.md", document(event_id="cc-claimed-by-agent"))
        self.put("draft.md.tmp", document(item=entry(id="draft", topic="draft")))
        head = repository.head(self.repo)
        report = inbox.ingest(self.repo)
        expected = {"file": "windows-paths.md", "event_id": event_of(data), "id": "windows-paths", "status": "pending"}
        self.assertEqual((report["ingested"], report["errors"]), ([expected], []))
        self.assertEqual(sorted(p.name for p in self.inbox.iterdir()), ["draft.md.tmp"])
        row = self.record(event_of(data))
        self.assertEqual((row["channel"], row["entry"]["domains"]), ("inbox", ["engineering"]))
        self.assertEqual(row["entry"]["body"], "Pass Windows paths with forward slashes inside single quotes.")
        self.assertEqual((repository.head(self.repo), repository.clean(self.repo)), (head, True))
        # The same bytes replay the same event; a UTF-8 BOM and CRLF line ends are accepted.
        self.put("again.md", data)
        self.assertEqual(inbox.ingest(self.repo)["ingested"], [dict(expected, file="again.md")])
        windows = self.put("bom.md", codecs.BOM_UTF8 + document(item=entry(id="bom-note", topic="bom-note")).replace(b"\n", b"\r\n"))
        self.assertEqual(inbox.ingest(self.repo)["ingested"][0]["status"], "pending")
        self.assertEqual(self.record(event_of(windows))["entry"]["body"], row["entry"]["body"])
        self.assertEqual(sorted(c["event_id"] for c in self.pending()), sorted([event_of(data), event_of(windows)]))
        review = pool.dispatch("preview", self.repo, self.owner, {"event_id": event_of(data)})
        self.assertEqual(review["channel"], "inbox")
        approved = pool.dispatch("approve", self.repo, self.owner, {"event_id": event_of(data), "digest": review["digest"]})
        self.assertNotEqual(approved["version"], head)

    def test_bad_files_stay_in_place_and_are_listed_by_field(self):
        text = document().decode("utf-8")
        without_why = entry()
        del without_why["why"]
        bad = {
            "utf16.md": (codecs.BOM_UTF16_LE + text.encode("utf-16-le"), "encoding"),
            "latin1.md": (document().replace(b"Quote", b"Qu" + bytes([0xF6]) + b"te"), "encoding"),
            "plain.md": (b"Remember to quote paths.\n", "front-matter"),
            "pretty.md": (("---\n" + json.dumps({"entry": entry()}, indent=2) + "\n---\nBody\n").encode(), "front-matter"),
            "list.md": (b"---\n[1, 2]\n---\nBody\n", "front-matter"),
            "based.md": (document(base="0" * 40), "base"),
            "inline-body.md": (document(item=entry(body="inline")), "body"),
            "no-entry.md": (document(item="text"), "entry"),
            "unknown.md": (document(item=entry(mood="calm")), "mood"),
            "no-why.md": (document(item=without_why), "why"),
            "memo.md": (document(item=entry(type="memo")), "type"),
            "domains.md": (document(item=entry(domains=["Engineering"])), "domains"),
            "intent.md": (document(intent="forever"), "intent"),
            "elsewhere.md": (document(item=entry(scope="project:elsewhere")), "scope"),
            "forged.md": (document(item=entry(source_ref="claude-code:0123456789ab:done:01234567")), "source_ref"),
            "hidden.md": (document(item=entry(title="Quote" + chr(0x200B) + "paths")), "title"),
            "empty.md": (document(body=""), "body"),
        }
        for name, (data, _) in bad.items():
            self.put(name, data)
        report = inbox.ingest(self.repo)
        self.assertEqual(report["ingested"], [])
        self.assertEqual({e["file"]: e["field"] for e in report["errors"]}, {n: f for n, (_, f) in bad.items()})
        self.assertEqual(sorted(p.name for p in self.inbox.iterdir()), sorted(bad))
        self.assertEqual(self.pending(), [])
        listed = inbox.list_errors(self.repo)
        self.assertEqual(listed["errors"], sorted(report["errors"], key=lambda e: e["file"]))
        self.assertNotIn("Backslashes", json.dumps(listed))
        self.assertTrue(repository.clean(self.repo))
        # A corrected file is taken in; a removed one is no longer listed.
        self.put("no-why.md", document())
        (self.inbox / "memo.md").unlink()
        self.assertEqual([i["file"] for i in inbox.ingest(self.repo)["ingested"]], ["no-why.md"])
        self.assertEqual({e["file"] for e in inbox.list_errors(self.repo)["errors"]}, set(bad) - {"no-why.md", "memo.md"})

    def test_inbox_candidates_never_auto_promote(self):
        host = {"actor": "host", "channel": "mcp", "scopes": ["global"]}
        pool.dispatch("propose", self.repo, host, {"event_id": "first", "entry": dict(entry(), body="Quote paths.")})
        review = pool.dispatch("preview", self.repo, self.owner, {"event_id": "first"})
        first = pool.dispatch("approve", self.repo, self.owner, {"event_id": "first", "digest": review["digest"]})["version"]
        receipt = Path(self.temp.name) / "verified.json"
        receipt.write_text("{}")
        pool.dispatch("authorize", self.repo, self.owner, {"id": "windows-paths", "receipt_file": str(receipt)})
        body = "Pass Windows paths with forward slashes inside single quotes."
        revised = dict(entry(), body=body)
        receipt.write_text(json.dumps({"id": "windows-paths", "scope": "global", "base": first, "passed": True,
                                       "entry_digest": pool.digest(pool.validate(revised)),
                                       "evidence": "the quoted path ran"}))
        self.put("revised.md", document(body=body, intent="long-term"))
        reply = inbox.ingest(self.repo)["ingested"][0]
        self.assertEqual((reply["status"], repository.head(self.repo)), ("pending", first))
        # Control: the same candidate and receipt promote automatically through another channel.
        pool.dispatch("reject", self.repo, self.owner, {"event_id": reply["event_id"], "why": "control run"})
        control = pool.dispatch("propose", self.repo, host, {"event_id": "control", "entry": revised, "intent": "long-term"})
        self.assertEqual(control["status"], "approved")
