"""Inbox intake checks with synthetic pools and agent-written files only."""
import codecs
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from claudex import inbox, pool, repository


def entry(**changes):
    return dict(dict(id="windows-paths", topic="windows-paths", type="lesson", scope="global",
                     domains=["engineering"], title="Quote Windows paths in Git Bash",
                     why="Backslashes were consumed by the shell in a verified run.",
                     applies="Git Bash commands on Windows", excludes="PowerShell scripts",
                     evidence="verification pattern matched; exit 0", source_ref="agent:demo-session",
                     background="A synthetic Git Bash session on Windows.",
                     purpose="Keep Windows paths intact in shell commands."), **changes)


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
        # init lists inbox/ in .gitignore, so inbox files never enter Git.
        self.assertIn("inbox/", (self.repo / ".gitignore").read_text(encoding="utf-8").splitlines())
        self.inbox = self.repo / "inbox"
        self.assertEqual(list(self.inbox.iterdir()), [])  # init creates the empty inbox folder.

    def put(self, name, data):
        (self.inbox / name).write_bytes(data)
        return data

    def pending(self):
        return pool.dispatch("pending", self.repo, self.owner, {})["candidates"]

    def record(self, event):
        path = self.repo / ".git" / "claudex" / "pool" / f"event-{event}.json"
        return json.loads(path.read_text(encoding="utf-8"))

    def put_at(self, name, data, stamp):
        self.put(name, data)
        os.utime(self.inbox / name, ns=(stamp, stamp))

    def link_directory(self, target, link):
        # Junctions need no privilege on Windows; symbolic links do.
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(target), str(link))
            self.addCleanup(os.rmdir, link)
        else:
            os.symlink(target, link, target_is_directory=True)
            self.addCleanup(os.unlink, link)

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

    def test_new_entry_without_provenance_is_listed_by_field(self):
        """Decision B: a new ID without background or purpose stays in the inbox, named by the missing field."""
        for field in ("background", "purpose"):
            item = entry(id="no-" + field)
            del item[field]
            self.put(f"no-{field}.md", document(item=item))
        report = inbox.ingest(self.repo)
        self.assertEqual(report["ingested"], [])
        self.assertEqual({e["file"]: e["field"] for e in report["errors"]},
                         {"no-background.md": "background", "no-purpose.md": "purpose"})
        self.assertEqual(self.pending(), [])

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
            # Key names come from the file, so only a short slug is ever quoted back.
            "escape-key.md": (document(item=entry(**{chr(0x1B) + "[2J" + chr(0x202E) + "pwned" + "z" * 5000: 1})), "entry"),
            "long-key.md": (document(item=entry(**{"k" * 65: 1})), "entry"),
            "escape-front.md": (document(**{"x" + chr(0x202E): 1}), "front-matter"),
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
        # FU-59: a legacy code page (Big5, Latin-1) gets the same cause and fix as --file.
        legacy = next(e["error"] for e in listed["errors"] if e["file"] == "latin1.md")
        self.assertIn("not UTF-8", legacy)
        self.assertIn("save the file as UTF-8", legacy)
        self.assertFalse(any(chr(0x1B) in str(e) or chr(0x202E) in str(e) or "zzzz" in str(e) for e in listed["errors"]))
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

    def test_files_over_64_kib_and_links_are_not_read(self):
        self.assertEqual(inbox.MAX_BYTES, 64 * 1024)
        padding = "ignored-" + "x" * 300  # a file's event_id is not part of the entry
        room = inbox.MAX_BYTES - len(document(body="", event_id=padding))
        exact = self.put("exact.md", document(body="經" * (room // 3) + "x" * (room % 3), event_id=padding))
        self.assertEqual(len(exact), inbox.MAX_BYTES)
        self.put("over.md", exact + b" ")
        outside = Path(self.temp.name) / "outside.md"
        outside.write_bytes(document(item=entry(id="outside", topic="outside")))
        os.link(outside, self.inbox / "hard.md")
        (self.inbox / "folder.md").mkdir()
        (Path(self.temp.name) / "target").mkdir()
        self.link_directory(Path(self.temp.name) / "target", self.inbox / "junction.md")
        links = {"hard.md", "folder.md", "junction.md"}
        try:
            os.symlink(outside, self.inbox / "symbolic.md")
            links.add("symbolic.md")
        except OSError:  # Windows without Developer Mode cannot create symbolic links
            pass
        report = inbox.ingest(self.repo)
        self.assertEqual([i["file"] for i in report["ingested"]], ["exact.md"])
        self.assertEqual({e["file"]: e["field"] for e in report["errors"]}, {"over.md": "size", **dict.fromkeys(links, "file")})
        self.assertEqual(sorted(p.name for p in self.inbox.iterdir()), sorted(links | {"over.md"}))
        self.assertEqual(outside.read_bytes(), document(item=entry(id="outside", topic="outside")))
        self.assertEqual([c["id"] for c in self.pending()], ["windows-paths"])
        self.assertEqual({e["file"] for e in inbox.list_errors(self.repo)["errors"]}, links | {"over.md"})

    def test_linked_inbox_refuses_intake(self):
        elsewhere = Path(self.temp.name) / "elsewhere"
        elsewhere.mkdir()
        (elsewhere / "note.md").write_bytes(document())
        self.inbox.rmdir()
        self.link_directory(elsewhere, self.inbox)
        report = inbox.ingest(self.repo)
        self.assertEqual((report["refused"], report["ingested"]), ("the inbox is a link or not a directory; intake refused", []))
        self.assertEqual((sorted(p.name for p in elsewhere.iterdir()), self.pending()), (["note.md"], []))

    def test_twenty_files_per_run_and_twenty_pending_pause_intake(self):
        self.assertEqual((inbox.MAX_FILES, inbox.MAX_PENDING), (20, 20))
        stamp = 1_800_000_000 * 10**9
        without_why = entry()
        del without_why["why"]
        for n in range(20):
            self.put_at(f"broken-{n:02}.md", document(item=without_why, body=f"draft {n}"), stamp + n)
        self.put_at("late.md", document(), stamp + 100)
        first = inbox.ingest(self.repo)
        self.assertEqual((len(first["errors"]), first["ingested"], first["deferred"], first["paused"]), (20, [], 1, False))
        # New files go before files that failed earlier and did not change.
        second = inbox.ingest(self.repo)
        self.assertEqual(([i["file"] for i in second["ingested"]], len(second["errors"]), second["deferred"]), (["late.md"], 19, 1))
        for n in range(20):
            (self.inbox / f"broken-{n:02}.md").unlink()
            self.put_at(f"note-{n:02}.md", document(item=entry(id=f"note-{n:02}", topic=f"note-{n:02}")), stamp + n)
        third = inbox.ingest(self.repo)
        self.assertEqual((len(third["ingested"]), third["deferred"], third["paused"]), (19, 1, True))
        self.assertEqual([p.name for p in self.inbox.iterdir()], ["note-19.md"])
        fourth = inbox.ingest(self.repo)
        self.assertEqual((fourth["ingested"], fourth["deferred"], fourth["paused"]), ([], 1, True))
        pool.dispatch("reject", self.repo, self.owner, {"event_id": third["ingested"][0]["event_id"], "why": "make room"})
        fifth = inbox.ingest(self.repo)
        self.assertEqual(([i["file"] for i in fifth["ingested"]], fifth["paused"]), (["note-19.md"], False))

    def test_replaced_files_and_a_held_lock_wait_for_a_later_run(self):
        self.put("note.md", document())
        with repository.lock(self.repo), patch.object(inbox, "LOCK_WAIT", 0):
            report = inbox.ingest(self.repo)
        self.assertEqual((report["stopped"], report["deferred"], report["ingested"]),
                         ("another operation holds the memory lock; retry", 1, []))
        self.assertEqual(inbox.list_errors(self.repo)["errors"], [])
        replacement = document(item=entry(id="replacement", topic="replacement"))
        real = pool.dispatch

        def propose_then_replace(action, repo, context, args):
            result = real(action, repo, context, args)
            if action == "propose":  # an agent renames a new file over the one being taken
                (self.inbox / "note.md.tmp").write_bytes(replacement)
                os.replace(self.inbox / "note.md.tmp", self.inbox / "note.md")
            return result

        with patch.object(pool, "dispatch", side_effect=propose_then_replace):
            self.assertEqual([i["id"] for i in inbox.ingest(self.repo)["ingested"]], ["windows-paths"])
        self.assertEqual((self.inbox / "note.md").read_bytes(), replacement)
        self.assertEqual([i["id"] for i in inbox.ingest(self.repo)["ingested"]], ["replacement"])
        self.assertEqual(list(self.inbox.iterdir()), [])

    def test_secret_files_move_to_the_private_quarantine_for_seven_days(self):
        # Built at run time so no credential-shaped literal sits in the source.
        token, mail = "sk-" + "x" * 24, "owner" + "@" + "example.com"
        key, remote = "-----BEGIN " + "PRIVATE KEY-----", "https://user:pw" + "@" + "example.com/repo.git"
        hidden = "y" * 24  # the JSON escape for "s" hides this token from the raw text
        cases = {
            "token.md": (document(body="Use " + token + " for the demo."), "token"),
            "key.md": ((key + "\nnot even front matter\n").encode(), "private-key"),
            "contact.md": (document(item=entry(evidence="confirmed by " + mail)), "email"),
            "remote.md": (document(body="Clone " + remote), "url-credentials"),
            "utf16.md": (codecs.BOM_UTF16_LE + ("---\n" + token + "\n").encode("utf-16-le"), "token"),
            "escaped.md": (document().replace(b"Quote Windows", b"\\" + b"u0073k-" + hidden.encode()), "token"),
        }
        for name, (data, _) in cases.items():
            self.put(name, data)
        now = datetime(2026, 11, 29, 12, tzinfo=timezone.utc)
        report = inbox.ingest(self.repo, now=now)
        expected = sorted(({"file": n, "reason": r} for n, (_, r) in cases.items()), key=lambda q: q["file"])
        self.assertEqual(sorted(report["quarantined"], key=lambda q: q["file"]), expected)
        self.assertEqual((report["ingested"], report["errors"], list(self.inbox.iterdir()), self.pending()), ([], [], [], []))
        listed = inbox.list_errors(self.repo)
        self.assertEqual(sorted(listed["quarantined"], key=lambda q: q["file"]),
                         [dict(q, at="2026-11-29T12:00:00+00:00") for q in expected])
        for secret in (token, mail, key, remote, hidden):
            self.assertNotIn(secret, json.dumps([report, listed]))
        quarantine = self.repo / ".git" / "claudex" / "inbox" / "quarantine"
        for data, _ in cases.values():
            self.assertEqual((quarantine / f"{event_of(data)}.md").read_bytes(), data)
        self.assertTrue(repository.clean(self.repo))
        self.assertEqual(inbox.ingest(self.repo, now=now + timedelta(days=6, hours=23))["purged"], 0)
        self.assertEqual(inbox.ingest(self.repo, now=now + timedelta(days=7))["purged"], len(cases))
        self.assertEqual((list(quarantine.iterdir()), inbox.list_errors(self.repo)["quarantined"]), ([], []))
