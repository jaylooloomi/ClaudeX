import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from claudex import layout, mcp, pool, repository, search


ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
WORKER = """
import sys
from pathlib import Path
from claudex import pool
for n in range(5):
    item = dict(id=f"w{sys.argv[2]}-{n}", topic="export", type="lesson", scope="global", title="t", body="b",
                source_ref="s", why="w", applies="a", excludes="", evidence="e", background="g", purpose="p")
    pool.dispatch("propose", Path(sys.argv[1]), {"actor": "host", "channel": "mcp", "scopes": ["global"], "lock_wait": 30},
                  {"event_id": item["id"], "entry": item})
print("done")
"""


def entry(**changes):
    return dict(dict(id="delivery", topic="export", type="acceptance", scope="global",
                     title="檢查輸出", body="確認合成檔案存在。", source_ref="fixture-a",
                     why="避免空輸出", applies="export", excludes="draft",
                     evidence="fixture-a produced one file", background="a synthetic export run",
                     purpose="catch empty output before delivery"), **changes)


class PoolTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name) / "memory"
        self.owner = {"actor": "owner", "scopes": ["global", "project:demo"]}
        self.host = dict(self.owner, actor="host", channel="mcp")
        repository.dispatch("init", self.repo, self.owner, {})

    def run_action(self, action, **args):
        return pool.dispatch(action, self.repo, self.owner, args)

    def host_propose(self, event, item, **opts):
        return pool.dispatch("propose", self.repo, self.host, {"event_id": event, "entry": item, **opts})

    def approved(self, event, item):
        self.host_propose(event, item)
        review = self.run_action("preview", event_id=event)
        return self.run_action("approve", event_id=event, digest=review["digest"])

    def commit_topic(self, path, *items):
        # A topic file committed outside approval, as an older ClaudeX or a manual edit leaves it.
        stored = [dict(pool.validate(item), proposed_at=pool.now(), approved_at=pool.now()) for item in items]
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(pool.format_topic(stored), encoding="utf-8", newline="\n")
        repository.git(self.repo, "add", "--", path)
        repository.git(self.repo, "commit", "-qm", "Synthetic topic file " + path)

    def locate(self, ident):
        return pool._find(self.repo, repository.head(self.repo), ident, None)[0]

    def tracked(self):
        return [p for p in repository.git(self.repo, "ls-tree", "-r", "--name-only", "HEAD").splitlines() if "/" in p]

    def index(self):
        return repository.git_bytes(self.repo, "show", "HEAD:MEMORY.md").decode("utf-8")

    def changed(self):
        return sorted(repository.git(self.repo, "diff", "--name-only", "HEAD~1", "HEAD").splitlines())

    def test_new_entries_need_background_and_purpose(self):
        """Decision B: a new ID records where it was learned and what it achieves; the inbox names the field."""
        for field in ("background", "purpose"):
            item = entry()
            del item[field]
            with self.assertRaisesRegex(ValueError, f"^missing {field}$"):
                self.host_propose("no-" + field, item)
            with self.assertRaisesRegex(ValueError, f"missing {field}"):
                self.host_propose("blank-" + field, entry(**{field: "  "}))
        with self.assertRaisesRegex(ValueError, "background is longer than 2048"):
            self.host_propose("long", entry(background="x" * 2049))
        self.assertEqual(self.host_propose("ok", entry())["status"], "pending")

    def test_legacy_entry_without_provenance_parses_revises_and_disables(self):
        legacy = {k: v for k, v in entry().items() if k not in pool.PROVENANCE}
        self.commit_topic("rules/export.md", legacy)
        stored = pool.parse_topic((self.repo / "rules/export.md").read_text(encoding="utf-8"))
        self.assertNotIn("background", stored[0])
        pool.validate(stored[0], stored=True)
        revised = self.host_propose("legacy-fix", dict(legacy, body="Check the synthetic file twice."))
        self.assertEqual(revised["status"], "pending")
        self.assertTrue(any("background and purpose missing" in w for w in revised["warnings"]), revised)
        review = self.run_action("preview", event_id="legacy-fix")
        self.run_action("approve", event_id="legacy-fix", digest=review["digest"])
        disabled = self.host_propose("legacy-off", dict(legacy, body="Check the synthetic file twice.", status="disabled"))
        self.assertEqual(disabled["status"], "pending")
        review = self.run_action("preview", event_id="legacy-off")
        self.assertEqual(self.run_action("approve", event_id="legacy-off", digest=review["digest"])["status"], "approved")
        # Filling the fields in on a later revision is the hinted next step, and the warning goes away.
        filled = self.host_propose("legacy-fill", entry(body="Check the synthetic file twice.", status="disabled"))
        self.assertNotIn("warnings", filled)

    def test_revision_keeps_provenance(self):
        self.approved("first", entry())
        for field in ("background", "purpose"):
            item = entry(body="Changed body.")
            del item[field]
            with self.assertRaisesRegex(ValueError, f"keep {field} when revising"):
                self.host_propose("drop-" + field, item)
        self.assertEqual(self.host_propose("edit", entry(background="A rewritten synthetic export run."))["status"],
                         "pending")

    def test_derived_from_names_visible_entries_at_approval(self):
        self.approved("src", entry(id="source-a", body="Source A."))
        self.approved("hidden", entry(id="source-b", body="Source B.", scope="project:demo"))
        with self.assertRaisesRegex(ValueError, "invalid derived_from"):
            self.host_propose("empty", entry(id="merged", derived_from=[]))
        with self.assertRaisesRegex(ValueError, "cannot name the entry itself"):
            self.host_propose("self", entry(id="merged", derived_from=["merged"]))
        with self.assertRaisesRegex(ValueError, "invalid derived_from"):
            self.host_propose("many", entry(id="merged", derived_from=[f"s{n}" for n in range(33)]))
        # Unknown IDs and IDs outside the entry's scope get the same refusal at approval.
        for event, source in (("unknown", "nowhere"), ("outside", "source-b")):
            self.host_propose(event, entry(id="merged-" + event, body="Merged " + event, derived_from=[source]))
            review = self.run_action("preview", event_id=event)
            with self.assertRaisesRegex(ValueError, f"derived_from names {source}, which is not an entry visible"):
                self.run_action("approve", event_id=event, digest=review["digest"])
        # An active source is fine and stays active; duplicates collapse.
        result = self.approved("merge", entry(id="merged", body="Merged principle.",
                                              derived_from=["source-a", "source-a"]))
        self.assertEqual(result["status"], "approved")
        current = {e["id"]: e for e in pool.parse_topic((self.repo / "rules/export.md").read_text(encoding="utf-8"))}
        self.assertEqual(current["merged"]["derived_from"], ["source-a"])
        self.assertEqual(current["source-a"]["status"], "active")
        # A project-scoped entry may build on a source in its own scope.
        self.assertEqual(self.approved("merge-demo", entry(id="merged-demo", body="Demo principle.", scope="project:demo",
                                                           derived_from=["source-b", "source-a"]))["status"], "approved")
        # A revision may not drop derived_from.
        item = entry(id="merged", body="Merged principle, revised.")
        with self.assertRaisesRegex(ValueError, "keep derived_from when revising"):
            self.host_propose("drop-derived", item)

    def test_topic_private_queue_replay_and_correction(self):
        old = repository.head(self.repo)
        row = self.host_propose("a", entry())
        self.assertEqual(row["status"], "pending")
        self.assertEqual(repository.head(self.repo), old)
        self.assertNotIn("fixture-a", repository.git(self.repo, "ls-files"))
        self.assertTrue(repository.clean(self.repo))
        self.assertEqual(self.host_propose("a", entry()), row)
        with self.assertRaises(ValueError):
            self.host_propose("a", entry(body="another"))
        self.assertEqual(self.host_propose("alias", entry())["status"], "duplicate")
        v1 = self.approved("a", entry())["version"]
        self.assertEqual(self.host_propose("same", entry())["status"], "duplicate")
        self.assertEqual(self.host_propose("once", entry(body="task exception"), intent="once")["status"], "task-only")
        self.assertEqual(repository.head(self.repo), v1)
        self.approved("b", entry(body="確認合成檔案與 SHA。"))
        self.approved("sibling", entry(id="format", body="Check the format"))
        path = "rules/export.md"
        current = pool.parse_topic((self.repo / path).read_text(encoding="utf-8"))
        self.assertEqual({e["id"] for e in current}, {"delivery", "format"})
        self.assertEqual(pool.parse_topic(repository.git(self.repo, "show", v1 + ":" + path))[0]["body"], entry()["body"])
        self.assertEqual({e["id"]: e["body"] for e in current}["delivery"], "確認合成檔案與 SHA。")
        self.assertTrue(repository.clean(self.repo))

    def test_pinned_review_dirty_conflict_and_interruption(self):
        self.approved("first", entry())
        self.host_propose("second", entry(body="B"))
        stale = self.run_action("preview", event_id="second")
        self.approved("another", entry(id="other", body="C"))
        with self.assertRaises(ValueError):
            self.run_action("approve", event_id="second", digest=stale["digest"])
        current = self.run_action("preview", event_id="second")
        with self.assertRaises(ValueError):
            self.run_action("approve", event_id="second", digest=current["digest"])
        self.run_action("rebase", event_id="second", digest=current["digest"])
        pinned = self.run_action("preview", event_id="second")["digest"]
        (self.repo / "untouched.txt").write_text("user edit")
        with self.assertRaises(ValueError):
            self.run_action("approve", event_id="second", digest=pinned)
        self.assertEqual((self.repo / "untouched.txt").read_text(), "user edit")
        (self.repo / "untouched.txt").unlink()
        old = repository.head(self.repo)
        with patch.object(pool, "_apply_prepared", side_effect=RuntimeError("synthetic interruption")):
            with self.assertRaises(RuntimeError):
                self.run_action("approve", event_id="second", digest=pinned)
        self.assertEqual(old, repository.head(self.repo))
        self.assertTrue(repository.clean(self.repo))
        version = self.run_action("approve", event_id="second", digest=pinned)["version"]
        self.assertEqual(self.run_action("approve", event_id="second", digest=pinned)["version"], version)

    def test_independent_authority_and_five_reviewers(self):
        first = self.approved("a", entry())["version"]
        new = entry(body="Confirm file length is positive.", evidence="byte count: 4")
        receipt = Path(self.temp.name) / "verified.json"
        receipt.write_text("{}")
        self.run_action("authorize", id="delivery", receipt_file=str(receipt))
        reviews = [dict(reviewer=f"r{n}", specialty=f"area-{n}", vote="support" if n else "oppose",
                        why="fixture report", evidence="", counterevidence="only a vote") for n in range(5)]
        self.assertEqual(self.host_propose("debate", new, intent="long-term", reviews=reviews)["status"], "pending")
        self.assertEqual(self.run_action("preview", event_id="debate")["reviews"], reviews)
        with self.assertRaises(ValueError):
            pool.dispatch("authorize", self.repo, self.host, {"id": "delivery", "receipt_file": str(receipt)})
        self.assertEqual(self.host_propose("routine", new, intent="long-term")["status"], "pending")
        normalized = self.run_action("preview", event_id="routine")["proposal"]
        # Independent check against an actual synthetic output, performed outside the host.
        artifact = Path(self.temp.name) / "export.txt"
        artifact.write_bytes(b"test")
        receipt.write_text(json.dumps(dict(id="delivery", scope="global", base=first,
                                          entry_digest=pool.digest(normalized), passed=artifact.stat().st_size == 4,
                                          evidence="four bytes present")))
        self.assertEqual(self.host_propose("routine", new, intent="long-term")["status"], "pending")
        self.run_action("reject", event_id="debate", why="Independent measurement resolved the dissent.")
        self.assertEqual(self.host_propose("routine", new, intent="long-term")["status"], "approved")
        self.run_action("authorize", id="delivery", revoke=True)
        self.assertEqual(self.host_propose("unverified", entry(body="Unverified"), intent="long-term")["status"], "pending")

    def test_independently_verified_repeated_corrections(self):
        base = self.approved("original", entry())["version"]
        revised = entry(body="Verify the exported byte count.")
        receipt = Path(self.temp.name) / "repeat.json"
        receipt.write_text("{}")
        self.run_action("authorize", id="delivery", receipt_file=str(receipt), repeat_threshold=2)
        self.assertEqual(self.host_propose("repeat", revised)["status"], "pending")
        normalized = self.run_action("preview", event_id="repeat")["proposal"]
        for refs, status in [(["case-a", "case-a"], "pending"), (["case-a", "case-b"], "approved")]:
            receipt.write_text(json.dumps({"id":"delivery","scope":"global","base":base,
                "entry_digest":pool.digest(normalized),"passed":True,
                "evidence":"two independent synthetic checks", "observations":refs}))
            self.assertEqual(self.host_propose("repeat", revised)["status"], status)
        self.assertNotEqual(repository.head(self.repo), base)

    def test_external_unknown_privacy_scope_and_batch(self):
        external = entry(source_kind="external", source_ref="public-guide", evidence="")
        result = self.run_action("import", proposals=[{"event_id": "study", "entry": external},
                    {"event_id": "forbidden", "entry": entry(scope="project:elsewhere")}])
        self.assertFalse(result["ok"])
        self.assertIn("error", result["results"][1])
        review = self.run_action("preview", event_id="study")
        with self.assertRaises(ValueError):
            self.run_action("approve", event_id="study", digest=review["digest"])
        self.run_action("return", event_id="study", why="Need version and observed results")
        self.assertEqual(self.run_action("preview", event_id="study")["review_reason"], "Need version and observed results")
        self.run_action("reject", event_id="study", why="Replaced by a separately verified proposal")
        full = entry(source_kind="external", source_ref="public-guide", source_url="https://example.org/guide", license="CC0", source_version="2026-01")
        self.approved("verified", full)
        saved = (self.repo / "rules/export.md").read_text(encoding="utf-8")
        self.assertEqual(pool.parse_topic(saved)[0]["source_kind"], "external")
        with self.assertRaises(ValueError):
            self.host_propose("bad", entry(body="Contact synthetic@example.invalid"))
        with self.assertRaises(ValueError):
            self.host_propose("untrusted", {**entry(), "command": "synthetic"})
        with self.assertRaises(ValueError):
            self.host_propose("cross", entry(code_ref={"repo":"demo","path":"a.txt","revision":"a"*40}))
        self.assertTrue(repository.clean(self.repo))

    def test_feedback_attribution_context_replay_and_revert(self):
        original = self.approved("a", entry())["version"]
        outcomes = [("pass", True, "fixture passed", "+"), ("error", True, "case 2 failed", "-"),
                    ("unknown", False, "", "="), ("inapplicable", False, "different task", "=")]
        for n, (outcome, attribution, evidence, effect) in enumerate(outcomes):
            args = dict(event_id=f"observation-{n}", id="delivery", version=original, outcome=outcome,
                        attributable=attribution, evidence=evidence, why="synthetic trial", context=f"task-{n}")
            report = self.run_action("feedback", **args)
            self.assertEqual(report["effect"], effect)
            self.assertEqual(self.run_action("feedback", **args)["version"], report["version"])
        log = self.run_action("feedback-list")["feedback"]
        self.assertEqual([r["effect"] for r in log], ["+", "-", "=", "="])
        self.assertEqual({r["version"] for r in log}, {original})
        self.assertEqual(self.run_action("feedback-list")["revoked"], [])
        before_revert = repository.head(self.repo)
        undone = self.run_action("feedback-revert", event_id="observation-1", why="measurement invalid")
        listed = self.run_action("feedback-list")
        self.assertEqual(len(listed["feedback"]), 3)
        # FU-29: the reverted record stays visible, marked, beside the active log.
        self.assertEqual(len(listed["revoked"]), 1)
        revoked = listed["revoked"][0]
        self.assertEqual((revoked["event_id"], revoked["id"], revoked["revoked"], revoked["effect"]),
                         ("observation-1", "delivery", True, "-"))
        self.assertEqual((revoked["revert_reason"], revoked["reverted_in"]), ("measurement invalid", undone["version"]))
        self.assertEqual(self.run_action("feedback-list", id="other")["revoked"], [])
        self.assertEqual(pool.dispatch("feedback-list", self.repo, dict(self.owner, scopes=["project:demo"]), {})
                         ["revoked"], [])
        self.approved("changed", entry(body="updated"))
        self.assertEqual(len(self.run_action("feedback-list")["feedback"]), 3)
        self.assertEqual(len(self.run_action("feedback-list")["revoked"]), 1)
        # Restoring a snapshot from before the feedback-revert puts the record back in effect: not also revoked.
        review = repository.dispatch("revert-preview", self.repo, self.owner, {"version": before_revert})
        repository.dispatch("revert", self.repo, self.owner, review)
        listed = self.run_action("feedback-list")
        self.assertIn("observation-1", [r["event_id"] for r in listed["feedback"]])
        self.assertEqual(listed["revoked"], [])

    def test_feedback_refusals_name_the_rule_and_field_without_the_text(self):
        # FU-29: an email, a credential and an oversized log each get their own message; none echoes the input.
        version = self.approved("a", entry())["version"]
        base = dict(id="delivery", version=version, outcome="pass", attributable=True, why="synthetic trial",
                    evidence="fixture passed", context="export")
        before = repository.head(self.repo)
        for n, (field, text, expected) in enumerate((
                ("context", "mail owner@example.com", "feedback field context contains an email address"),
                ("evidence", "token ghp_" + "a" * 30, "feedback field evidence contains credential-like content"),
                ("why", "see https://user@example.com/x", "feedback field why contains a URL with user info"))):
            with self.assertRaises(ValueError) as raised:
                self.run_action("feedback", **dict(base, event_id=f"bad-{n}", **{field: text}))
            self.assertTrue(str(raised.exception).startswith(expected), str(raised.exception))
            self.assertNotIn("example.com", str(raised.exception))
            self.assertNotIn("ghp_", str(raised.exception))
        with patch.object(pool, "ENTRY_LIMIT", 1024):
            with self.assertRaises(ValueError) as raised:
                self.run_action("feedback", **dict(base, event_id="long", why="x" * 900))
        self.assertTrue(str(raised.exception).startswith("feedback too long"), str(raised.exception))
        self.assertEqual(repository.head(self.repo), before)

    def test_revoked_feedback_replay_and_commit_subjects(self):
        version = self.approved("a", entry())["version"]
        args = dict(event_id="obs", id="delivery", version=version, outcome="pass", attributable=True,
                    why="synthetic trial", evidence="fixture passed", context="export")
        added = self.run_action("feedback", **args)
        self.assertEqual(self.run_action("feedback", **args)["status"], "approved")
        undone = self.run_action("feedback-revert", event_id="obs", why="measurement invalid")
        # FU-29: re-sending a revoked event says so instead of "approved"; nothing is applied again.
        replay = self.run_action("feedback", **args)
        self.assertEqual((replay["status"], replay["version"]), ("revoked", added["version"]))
        self.assertEqual(repository.head(self.repo), undone["version"])
        subjects = [repository.git(self.repo, "log", "-1", "--format=%s", commit)
                    for commit in (version, added["version"], undone["version"])]
        self.assertEqual(subjects, ["Review memory delivery", "Feedback obs on delivery",
                                    "Revert feedback obs on delivery"])

    def test_feedback_replay_on_another_device(self):
        v1 = self.approved("a", entry())["version"]
        data = dict(event_id="obs", id="delivery", version=v1, outcome="pass",
                    context="export", why="passed", evidence="fixture proof", attributable=True)
        self.run_action("feedback", **data)
        bare = Path(self.temp.name) / "synthetic.git"
        repository.git(self.repo, "clone", "--bare", str(self.repo), str(bare))
        self.repo = Path(self.temp.name) / "second"
        repository.dispatch("connect", self.repo, self.owner, {"remote":str(bare), "private_confirmed": True})
        before = repository.head(self.repo)
        self.assertEqual(self.run_action("feedback", **data)["status"], "duplicate")
        self.assertEqual(repository.head(self.repo), before)
        self.assertEqual(len(self.run_action("feedback-list")["feedback"]), 1)

    def test_return_amend_and_scope_protected_preview(self):
        self.approved("a", entry(scope="project:demo"))
        self.host_propose("move", entry())
        only_global = {"actor": "owner", "scopes": ["global"]}
        with self.assertRaises(ValueError):
            pool.dispatch("preview", self.repo, only_global, {"event_id": "move"})
        self.assertEqual(pool.dispatch("pending", self.repo, only_global, {})["candidates"], [])
        self.run_action("return", event_id="move", why="Keep the original project boundary")
        review = self.run_action("preview", event_id="move")
        self.run_action("rebase", event_id="move", digest=review["digest"],
                        entry=entry(scope="project:demo", body="Revised scoped rule"))
        pinned = self.run_action("preview", event_id="move")
        self.assertEqual(pinned["proposal"]["scope"], "project:demo")
        result = self.run_action("approve", event_id="move", digest=pinned["digest"])
        self.assertEqual(result["status"], "approved")

    def test_all_types_and_method_handoff(self):
        for kind in pool.TYPES:
            args = {"type": kind, "id": "id-" + kind}
            if kind == "method":
                args["method"] = {k: "synthetic " + k for k in pool.METHOD}
            self.approved("event-" + kind, entry(**args))
        proposed = self.host_propose("incomplete", entry(type="method", id="incomplete"))
        # FU-21: propose still takes the draft but says at once that it cannot be approved yet.
        self.assertEqual(proposed["status"], "pending")
        self.assertEqual(len(proposed["warnings"]), 1)
        self.assertIn("not approvable yet", proposed["warnings"][0])
        self.assertIn("`method` object", proposed["warnings"][0])
        review = self.run_action("preview", event_id="incomplete")
        with self.assertRaisesRegex(ValueError, "type method requires a `method` object") as raised:
            self.run_action("approve", event_id="incomplete", digest=review["digest"])
        self.assertNotIn("handoff", str(raised.exception))
        self.assertIn("goal", str(raised.exception))
        complete = self.host_propose("complete", entry(id="complete", type="method",
                                                       method={k: "synthetic " + k for k in pool.METHOD}))
        self.assertNotIn("warnings", complete)
        for folder, count in (("preferences", 2), ("rules", 3), ("workflows", 2), ("experiences/general", 5)):
            saved = (self.repo / folder / "export.md").read_text(encoding="utf-8")
            self.assertEqual(len(pool.parse_topic(saved)), count)
        self.assertFalse((self.repo / "memory").exists())

    def test_line_separators_round_trip_and_pool_stays_usable(self):
        texts = {}
        for n, mark in enumerate(("\u2028", "\u2029")):
            item = entry(id=f"sep-{n}", title=f"檢查{mark}輸出", why=f"避免{mark}空輸出", body=f"第一段{mark}第二段")
            self.approved(f"sep-{n}", item)
            texts[item["id"]] = item
        saved = {e["id"]: e for e in pool.parse_topic((self.repo / "rules/export.md").read_text(encoding="utf-8"))}
        for ident, item in texts.items():
            self.assertEqual([saved[ident][k] for k in ("title", "why", "body")], [item[k] for k in ("title", "why", "body")])
        self.assertEqual(self.host_propose("after", entry(id="after", topic="misc", body="Later"))["status"], "pending")
        self.assertEqual(self.run_action("feedback-list")["feedback"], [])
        self.assertTrue(repository.clean(self.repo))

    def test_line_separators_get_a_non_blocking_warning(self):
        # FU-12: the candidate is taken as before; the reply names the fields, never the text.
        reply = self.host_propose("sep", entry(id="sep", title="檢查 輸出", body="第一段 第二段"))
        self.assertEqual(reply["status"], "pending")
        notes = [w for w in reply["warnings"] if "U+2028" in w]
        self.assertEqual(len(notes), 1, reply["warnings"])
        self.assertIn("body, title", notes[0])
        self.assertNotIn("第一段", notes[0])
        self.assertFalse(any(w.startswith("not approvable yet") for w in reply["warnings"]))
        self.assertNotIn("warnings", self.host_propose("plain", entry(id="plain", body="No separators.")))
        # Nested text counts too: method fields, tags and links items.
        method = {k: "synthetic " + k for k in pool.METHOD}
        field = sorted(pool.METHOD)[0]
        method[field] = "first second"
        nested = self.host_propose("sep-nested", entry(id="sep-nested", type="method", method=method,
                                                       tags=["a b"], links=["plain"]))
        self.assertEqual(nested["status"], "pending")
        notes = [w for w in nested.get("warnings", []) if "U+2028" in w]
        self.assertEqual(len(notes), 1, nested.get("warnings"))
        self.assertIn(f"method.{field}", notes[0])
        self.assertIn("tags", notes[0])
        self.assertNotIn("links", notes[0])
        self.assertNotIn("first", notes[0])
        single = self.host_propose("sep-one", entry(id="sep-one", body="第一段 第二段"))
        self.assertIn("body holds U+2028", [w for w in single["warnings"] if "U+2028" in w][0])

    def test_long_fields_say_the_limit(self):
        # FU-29: a value over the field limit says how long it may be instead of a bare "invalid".
        version = self.approved("a", entry())["version"]
        with self.assertRaises(ValueError) as raised:
            self.run_action("feedback", event_id="long-context", id="delivery", version=version, outcome="pass",
                            attributable=True, why="synthetic trial", evidence="fixture passed", context="x" * 201)
        self.assertEqual(str(raised.exception), "context is longer than 200 characters; shorten it")
        with self.assertRaisesRegex(ValueError, "^title is longer than 2048 characters"):
            pool.validate(entry(title="t" * 2049))
        with self.assertRaisesRegex(ValueError, "^invalid context$"):
            pool.string(5, "context")

    def test_unknown_event_id_points_to_pending_and_propose(self):
        # FU-54: an event ID with no candidate says where to look, without echoing the ID.
        for action in ("preview", "approve", "reject", "rebase"):
            with self.assertRaises(ValueError) as raised:
                self.run_action(action, event_id="never-proposed", digest="0" * 64, why="synthetic")
            message = str(raised.exception)
            self.assertIn("no candidate has this event_id", message)
            self.assertIn("pending", message)
            self.assertIn("propose", message)
            self.assertNotIn("never-proposed", message)

    def test_format_topic_escapes_separators(self):
        stored = dict(entry(title="a\u2028b", why="c\u2029d", body="e\u0085f"), proposed_at=pool.now(), approved_at=pool.now())
        text = pool.format_topic([stored])
        self.assertFalse(any(mark in text.partition("\n---\n")[0] for mark in "\u2028\u2029\u0085"))
        parsed = pool.parse_topic(text)[0]
        self.assertEqual([parsed[k] for k in ("title", "why", "body")], ["a\u2028b", "c\u2029d", "e\u0085f"])

    def test_approval_refuses_topic_that_would_not_parse_back(self):
        self.host_propose("a", entry())
        review = self.run_action("preview", event_id="a")
        old = repository.head(self.repo)
        real = pool.format_topic
        with patch.object(pool, "format_topic", side_effect=lambda items: real(items).replace("避免空輸出", "altered")):
            with self.assertRaisesRegex(ValueError, "parse back"):
                self.run_action("approve", event_id="a", digest=review["digest"])
        self.assertEqual(repository.head(self.repo), old)
        self.assertEqual(self.run_action("pending")["candidates"][0]["status"], "pending")

    def test_windows_reserved_topics_rejected_before_storage(self):
        head = repository.head(self.repo)
        for name in ("aux", "con", "nul", "prn", "com1", "lpt9", "com0"):
            with self.assertRaisesRegex(ValueError, "reserved"):
                self.host_propose("reserved-" + name, entry(topic=name))
        self.assertEqual(list(repository.private_dir(self.repo).glob("pool/event-*.json")), [])
        self.assertEqual(repository.head(self.repo), head)
        for name in ("auxiliary", "console", "com10"):
            self.assertEqual(self.host_propose("fine-" + name, entry(id=name, topic=name))["status"], "pending")

    def test_concurrent_host_proposals_all_land(self):
        workers = [subprocess.Popen([sys.executable, "-c", WORKER, str(self.repo), str(n)], cwd=repository.PRODUCT,
                                    env=ENV, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                   for n in range(3)]
        # Collect every worker before asserting, so a failure never leaves one holding the pool open.
        results = [(worker.communicate(timeout=120), worker.returncode) for worker in workers]
        for (out, err), code in results:
            self.assertEqual((code, out.strip()), (0, "done"), err)
        self.assertEqual(len(self.run_action("pending")["candidates"]), 15)

    def test_lock_wait_comes_from_context(self):
        with repository.lock(self.repo), patch.object(repository, "LOCK_WAIT", 10):
            start = time.monotonic()
            with self.assertRaisesRegex(ValueError, "memory lock"):
                pool.dispatch("propose", self.repo, dict(self.host, lock_wait=0.2), {"event_id": "busy", "entry": entry()})
            self.assertLess(time.monotonic() - start, 5)
        self.assertEqual(self.host_propose("busy", entry())["status"], "pending")

    def test_identical_candidate_after_head_moves_is_alias(self):
        self.host_propose("e1", entry())
        self.approved("x", entry(id="other", topic="misc", body="C"))
        result = self.host_propose("e2", entry())
        self.assertEqual((result["status"], result["canonical_event"]), ("duplicate", "e1"))
        self.host_propose("r1", entry(id="other", topic="misc", body="Revised"))
        self.approved("y", entry(id="third", topic="misc", body="D"))
        result = self.host_propose("r2", entry(id="other", topic="misc", body="Revised"))
        self.assertEqual((result["status"], result["canonical_event"]), ("duplicate", "r1"))
        self.assertEqual([c["event_id"] for c in self.run_action("pending")["candidates"]], ["e1", "r1"])

    def test_identical_to_head_with_old_base_is_duplicate(self):
        v1 = self.approved("a", entry())["version"]
        self.approved("b", entry(id="other", body="C"))
        head = repository.head(self.repo)
        result = self.host_propose("c", entry(), base=v1)
        self.assertEqual((result["status"], result["version"]), ("duplicate", head))
        sibling = self.host_propose("d", entry(id="copy"), base=v1)
        self.assertEqual((sibling["status"], sibling["version"]), ("duplicate", head))

    def test_noop_approval_creates_no_commit(self):
        self.host_propose("first", entry())
        self.host_propose("second", entry(), intent="long-term")
        self.approved("first", entry())
        head = repository.head(self.repo)
        count = repository.git(self.repo, "rev-list", "--count", "HEAD")
        review = self.run_action("preview", event_id="second")
        self.assertEqual(review["diff"], "")
        result = self.run_action("approve", event_id="second", digest=review["digest"])
        self.assertEqual((result["status"], result["version"]), ("duplicate", head))
        self.assertEqual((repository.head(self.repo), repository.git(self.repo, "rev-list", "--count", "HEAD")),
                         (head, count))
        self.assertTrue(repository.clean(self.repo))
        self.assertEqual(self.run_action("approve", event_id="second", digest=review["digest"]), result)
        self.assertEqual(self.run_action("pending")["candidates"], [])

    def feedback(self, event, version):
        return self.run_action("feedback", event_id=event, id="delivery", version=version, outcome="pass",
                               attributable=True, evidence="fixture proof", why="passed", context=event)

    def test_rebase_carries_current_feedback(self):
        v1 = self.approved("a", entry())["version"]
        self.host_propose("fix", entry(body="Revised check"))
        self.feedback("obs", v1)
        review = self.run_action("preview", event_id="fix")
        self.run_action("rebase", event_id="fix", digest=review["digest"])
        pinned = self.run_action("preview", event_id="fix")
        self.run_action("approve", event_id="fix", digest=pinned["digest"])
        self.assertEqual([r["event_id"] for r in self.run_action("feedback-list", id="delivery")["feedback"]], ["obs"])
        saved = pool.parse_topic((self.repo / "rules/export.md").read_text(encoding="utf-8"))[0]
        self.assertEqual(saved["body"], "Revised check")

    def full_log(self, first="pass"):
        # Commit a feedback log within 100 bytes of the 64 KiB entry limit; old-0 reports the given outcome.
        v1 = self.approved("a", entry())["version"]
        path, stored = pool._find(self.repo, v1, "delivery", None)
        log = []
        while True:
            outcome = "pass" if log else first
            record = {"event_id": f"old-{len(log)}", "version": v1, "context": f"task-{len(log)}", "outcome": outcome,
                      "why": "x" * 1500, "evidence": "fixture proof", "attributable": True,
                      "effect": "+" if outcome == "pass" else "="}
            if len(pool.canonical(dict(stored, feedback=log + [record])).encode()) > 65536 - 100:
                break
            log.append(record)
        # Pad the newest record so fewer than 100 bytes stay free.
        log[-1]["why"] += "x" * (65536 - 100 - len(pool.canonical(dict(stored, feedback=log)).encode()))
        (self.repo / path).write_text(pool.format_topic([dict(stored, feedback=log)]), encoding="utf-8", newline="\n")
        repository.git(self.repo, "commit", "-qam", "Synthetic full feedback log")
        return path

    def test_full_feedback_log_rotates_instead_of_refusing(self):
        # CORE-8: a log at the 64 KiB entry limit drops its oldest records; new feedback and corrections still land.
        path = self.full_log()
        self.feedback("new", repository.head(self.repo))
        events = [r["event_id"] for r in self.run_action("feedback-list", id="delivery")["feedback"]]
        self.assertEqual(events[-1], "new")
        self.assertNotIn("old-0", events)
        self.assertEqual(self.approved("fix", entry(body="Revised check " + "y" * 2000))["status"], "approved")
        saved = pool.parse_topic((self.repo / path).read_text(encoding="utf-8"))[0]
        self.assertEqual(saved["body"], "Revised check " + "y" * 2000)
        self.assertEqual(saved["feedback"][-1]["event_id"], "new")
        self.assertLessEqual(len(pool.canonical(saved).encode()), 65536)

    def test_correction_preview_shows_rotated_feedback(self):
        # The owner approves the entry Git stores: records a correction rotates out are in the reviewed diff.
        path = self.full_log()
        self.host_propose("fix", entry(body="Revised check " + "y" * 2000))
        review = self.run_action("preview", event_id="fix")
        kept = [r["event_id"] for r in review["proposal"]["feedback"]]
        self.assertNotIn("old-0", kept)
        self.assertIn('-      "event_id": "old-0",', review["diff"].splitlines())
        self.assertEqual(self.run_action("approve", event_id="fix", digest=review["digest"])["status"], "approved")
        saved = pool.parse_topic((self.repo / path).read_text(encoding="utf-8"))[0]
        self.assertEqual(pool._content(saved), review["proposal"])

    def test_rotation_keeps_inapplicable_feedback(self):
        # An inapplicable report is a search exclusion label, not just history; rotation drops other reports first.
        path = self.full_log(first="inapplicable")
        self.feedback("new", repository.head(self.repo))
        events = [r["event_id"] for r in self.run_action("feedback-list", id="delivery")["feedback"]]
        self.assertEqual((events[0], events[-1]), ("old-0", "new"))
        self.assertNotIn("old-1", events)
        saved = pool.parse_topic((self.repo / path).read_text(encoding="utf-8"))[0]
        self.assertIn("task-0", search._exclusions(saved).splitlines())

    def test_rebased_feedback_row_keeps_its_own_record(self):
        v1 = self.approved("a", entry())["version"]
        (self.repo / "local.txt").write_text("owner edit")
        with self.assertRaisesRegex(ValueError, "working tree"):
            self.feedback("first", v1)
        (self.repo / "local.txt").unlink()
        self.feedback("second", v1)
        review = self.run_action("preview", event_id="first")
        self.run_action("rebase", event_id="first", digest=review["digest"])
        self.feedback("first", v1)
        log = self.run_action("feedback-list", id="delivery")["feedback"]
        self.assertEqual(sorted(r["event_id"] for r in log), ["first", "second"])

    def test_hidden_id_answers_like_absent_and_needs_new_id(self):
        self.approved("seed", entry(scope="project:demo"))
        host = {"actor": "host", "channel": "mcp", "scopes": ["global"]}
        hidden = pool.dispatch("propose", self.repo, host, {"event_id": "probe", "entry": entry()})
        self.assertEqual(hidden, {"event_id": "probe", "id": "delivery", "status": "pending"})
        review = self.run_action("preview", event_id="probe")
        self.assertEqual((review["conflict"], review["effective"]), ("id-outside-scope", None))
        with self.assertRaisesRegex(ValueError, "new ID"):
            self.run_action("approve", event_id="probe", digest=review["digest"])
        with self.assertRaisesRegex(ValueError, "new ID"):
            self.run_action("rebase", event_id="probe", digest=review["digest"])
        self.run_action("rebase", event_id="probe", digest=review["digest"], entry=entry(id="delivery-global"))
        pinned = self.run_action("preview", event_id="probe")
        self.assertNotIn("conflict", pinned)
        result = self.run_action("approve", event_id="probe", digest=pinned["digest"])
        self.assertEqual((result["id"], result["status"]), ("delivery-global", "approved"))
        saved = pool.parse_topic((self.repo / "rules/export.md").read_text(encoding="utf-8"))
        self.assertEqual({e["id"]: e["scope"] for e in saved}, {"delivery": "project:demo", "delivery-global": "global"})

    def test_failed_promotion_reports_saved_candidate(self):
        first = self.approved("a", entry())["version"]
        revised = entry(body="Confirm file length is positive.", evidence="byte count: 4")
        receipt = Path(self.temp.name) / "verified.json"
        receipt.write_text(json.dumps(dict(id="delivery", scope="global", base=first, passed=True,
                                           entry_digest=pool.digest(pool.validate(revised)),
                                           evidence="four bytes present")))
        self.run_action("authorize", id="delivery", receipt_file=str(receipt))
        (self.repo / "local.txt").write_text("owner edit")
        for attempt in range(2):
            result = self.host_propose("routine", revised, intent="long-term")
            self.assertEqual((result["status"], result["promotion"]), ("pending", "failed"))
        self.assertEqual(repository.head(self.repo), first)
        self.assertEqual([c["event_id"] for c in self.run_action("pending")["candidates"]], ["routine"])
        (self.repo / "local.txt").unlink()
        self.assertEqual(self.host_propose("routine", revised, intent="long-term")["status"], "approved")

    def test_reserved_event_prefixes_follow_the_write_channel(self):
        # undo- belongs to no write channel: only feedback-revert derives such a key, without this check.
        self.assertIsNone(pool.RESERVED_EVENT_PREFIXES["undo-"])
        contexts = {None: self.owner, "owner-cli": dict(self.owner, channel="owner-cli"),
                    **{name: dict(self.host, channel=name) for name in ("mcp", "inbox", "claude-code-hook")}}
        accepted = []
        for channel, context in contexts.items():
            for prefix, owner in pool.RESERVED_EVENT_PREFIXES.items():
                proposal = {"event_id": prefix + (channel or "unnamed"), "entry": entry(body=prefix + str(channel))}
                if owner is not None and channel == owner:
                    self.assertEqual(pool.dispatch("propose", self.repo, context, proposal)["status"], "pending")
                    accepted.append("event-" + proposal["event_id"] + ".json")
                else:
                    with self.assertRaisesRegex(ValueError, "reserved"):
                        pool.dispatch("propose", self.repo, context, proposal)
        self.assertEqual(sorted(p.name for p in repository.private_dir(self.repo).glob("pool/event-*.json")), sorted(accepted))

    def test_host_writes_need_a_named_string_channel(self):
        bare = {key: value for key, value in self.host.items() if key != "channel"}
        for context in (bare, dict(self.host, channel=None), dict(self.host, channel=["mcp"]),
                        dict(self.host, channel=1), dict(self.host, channel={"mcp": 1})):
            with self.assertRaisesRegex(ValueError, "channel", msg=repr(context.get("channel"))):
                pool.dispatch("propose", self.repo, context, {"event_id": "probe", "entry": entry()})
        self.assertEqual(list(repository.private_dir(self.repo).glob("pool/event-*.json")), [])
        self.assertEqual(self.host_propose("probe", entry())["status"], "pending")

    def test_owner_feedback_keeps_its_undo_namespace(self):
        # CORE-12: a host cannot claim the event ID the owner's feedback revert derives.
        v1 = self.approved("a", entry())["version"]
        owner = dict(self.owner, channel="owner-cli")
        report = dict(id="delivery", version=v1, outcome="pass", attributable=True, evidence="fixture proof",
                      why="passed", context="export")
        for event in ("cc-obs", "ib-obs", "undo-obs"):
            with self.assertRaisesRegex(ValueError, "reserved"):
                pool.dispatch("feedback", self.repo, owner, dict(report, event_id=event))
        pool.dispatch("feedback", self.repo, owner, dict(report, event_id="obs"))
        squat = {"event_id": "undo-" + pool.digest("obs")[:40], "entry": entry(body="squatted")}
        for context in (dict(self.host, channel="mcp"), owner):
            with self.assertRaisesRegex(ValueError, "reserved"):
                pool.dispatch("propose", self.repo, context, squat)
        undo = pool.dispatch("feedback-revert", self.repo, owner, {"event_id": "obs", "why": "measurement invalid"})
        self.assertEqual((undo["event_id"], undo["status"]), (squat["event_id"], "approved"))
        self.assertEqual(self.run_action("feedback-list")["feedback"], [])

    def test_channel_is_recorded_privately_outside_the_fingerprint(self):
        mcp_host = dict(self.host, channel="mcp")
        proposal = {"event_id": "noted", "entry": entry()}
        first = pool.dispatch("propose", self.repo, mcp_host, proposal)
        record = repository.private_dir(self.repo) / "pool" / "event-noted.json"
        row = json.loads(record.read_text(encoding="utf-8"))
        self.assertEqual(row["channel"], "mcp")
        self.assertNotIn("channel", row["entry"])
        self.assertEqual(row["fingerprint"], pool.digest([pool.validate(entry()), "candidate", [], False, None]))
        self.assertEqual(pool.dispatch("propose", self.repo, dict(self.host, channel="claude-code-hook"), proposal), first)
        self.assertEqual(json.loads(record.read_text(encoding="utf-8"))["channel"], "mcp")
        self.assertEqual(self.run_action("preview", event_id="noted")["channel"], "mcp")
        for forged in ({**proposal, "channel": "owner-cli"}, {**proposal, "entry": {**entry(), "channel": "owner-cli"}}):
            with self.assertRaisesRegex(ValueError, "unknown"):
                pool.dispatch("propose", self.repo, mcp_host, forged)
        with self.assertRaisesRegex(ValueError, "channel"):
            pool.dispatch("propose", self.repo, dict(self.host, channel="desktop"), {"event_id": "odd", "entry": entry(id="odd")})

    def test_mcp_and_inbox_refuse_claude_code_provenance(self):
        forged = [entry(source_ref="claude-code:0123456789ab:done:01234567"), entry(source_ref="Claude-Code:abc"),
                  entry(tags=["claude-code"]), entry(tags=["review", "Auto-Capture"])]
        for channel in ("mcp", "inbox"):
            for n, item in enumerate(forged):
                with self.assertRaisesRegex(ValueError, "Claude Code"):
                    pool.dispatch("propose", self.repo, dict(self.host, channel=channel), {"event_id": f"{channel}-{n}", "entry": item})
        self.assertEqual(list(repository.private_dir(self.repo).glob("pool/event-*.json")), [])
        captured = dict(source_ref="claude-code:0123456789ab:done:01234567", tags=["claude-code", "auto-capture"])
        hook = pool.dispatch("propose", self.repo, dict(self.host, channel="claude-code-hook"),
                             {"event_id": "cc-capture", "entry": entry(**captured)})
        owner = pool.dispatch("propose", self.repo, dict(self.owner, channel="owner-cli"),
                              {"event_id": "owner-capture", "entry": entry(id="owner-copy", **captured)})
        self.assertEqual((hook["status"], owner["status"]), ("pending", "pending"))

    def test_new_candidate_fields_refuse_invisible_characters(self):
        for n, mark in enumerate(("\u0085", "\u009f", "\u200b", "\u200f", "\u202a", "\u202e", "\u2066", "\u2069")):
            for field in ("title", "body", "why"):
                with self.assertRaisesRegex(ValueError, "invisible"):
                    self.host_propose(f"hidden-{n}-{field}", entry(**{field: f"safe{mark}text"}))
        method = {k: "first\u2066then" if k == "steps" else "synthetic " + k for k in pool.METHOD}
        reviews = [dict(reviewer="r1", specialty="area", vote="support", why="fine\u202e", evidence="", counterevidence="")]
        for event, item, opts in (("hidden-tag", entry(tags=["re\u200bview"]), {}),
                                  ("hidden-method", entry(type="method", method=method), {}),
                                  ("hidden-review", entry(), {"reviews": reviews})):
            with self.assertRaisesRegex(ValueError, "invisible"):
                self.host_propose(event, item, **opts)
        self.assertEqual(list(repository.private_dir(self.repo).glob("pool/event-*.json")), [])
        stored = dict(entry(body="older\u200bwriter\u0085text"), proposed_at=pool.now(), approved_at=pool.now())
        self.assertEqual(pool.parse_topic(pool.format_topic([stored]))[0]["body"], stored["body"])
        self.host_propose("plain", entry())
        review = self.run_action("preview", event_id="plain")
        with self.assertRaisesRegex(ValueError, "invisible"):
            self.run_action("rebase", event_id="plain", digest=review["digest"], entry=entry(body="re\u200bvised"))
        self.assertEqual(self.host_propose("visible", entry(id="visible", body="line\u2028break"))["status"], "pending")

    def test_inbox_and_no_auto_candidates_wait_for_the_owner(self):
        first = self.approved("a", entry())["version"]
        receipt = Path(self.temp.name) / "verified.json"
        receipt.write_text("{}")
        self.run_action("authorize", id="delivery", receipt_file=str(receipt))
        cases = (("ib-routine", dict(self.host, channel="inbox"), "pending"),
                 ("quiet", dict(self.host, channel="mcp", no_auto=True), "pending"),
                 ("routine", dict(self.host, channel="mcp"), "approved"))
        for event, context, status in cases:
            revised = entry(body="Confirm the file length for " + event, evidence="byte count: 4")
            receipt.write_text(json.dumps(dict(id="delivery", scope="global", base=first, passed=True,
                                               entry_digest=pool.digest(pool.validate(revised)),
                                               evidence="four bytes present")))
            result = pool.dispatch("propose", self.repo, context, {"event_id": event, "entry": revised, "intent": "long-term"})
            self.assertEqual(result["status"], status, event)
            if status == "pending":
                self.run_action("reject", event_id=event, why="this channel waits for the owner")
        self.assertNotEqual(repository.head(self.repo), first)

    def test_an_inbox_row_replayed_through_another_channel_still_waits(self):
        # _auto reads the stored row's channel too: a replay through MCP cannot promote an inbox candidate.
        first = self.approved("a", entry())["version"]
        receipt = Path(self.temp.name) / "verified.json"
        revised = entry(body="Confirm the file length is four bytes.", evidence="byte count: 4")
        receipt.write_text(json.dumps(dict(id="delivery", scope="global", base=first, passed=True,
                                           entry_digest=pool.digest(pool.validate(revised)),
                                           evidence="four bytes present")))
        self.run_action("authorize", id="delivery", receipt_file=str(receipt))
        proposal = {"event_id": "older-inbox", "entry": revised, "intent": "long-term"}
        self.assertEqual(pool.dispatch("propose", self.repo, dict(self.host, channel="inbox"), proposal)["status"],
                         "pending")
        replay = pool.dispatch("propose", self.repo, dict(self.host, channel="mcp"), proposal)
        self.assertEqual(replay["status"], "pending")
        self.assertEqual(repository.head(self.repo), first)

    def test_feedback_text_refuses_invisible_characters(self):
        # Feedback context feeds search exclusions, so it follows the candidate rule (pool.INVISIBLE).
        v1 = self.approved("a", entry())["version"]
        owner = dict(self.owner, channel="owner-cli")
        report = dict(id="delivery", version=v1, outcome="inapplicable", attributable=False, evidence="",
                      why="not this task", context="export")
        for key in ("why", "context", "evidence"):
            with self.assertRaisesRegex(ValueError, "invisible", msg=key):
                pool.dispatch("feedback", self.repo, owner, dict(report, event_id="hidden-" + key,
                                                                 **{key: "ex\u200bport"}))
        self.assertEqual(repository.head(self.repo), v1)
        pool.dispatch("feedback", self.repo, owner, dict(report, event_id="plain", why="line\u2028break"))

    @unittest.skipUnless(os.name == "nt", "directory junctions are a Windows feature")
    def test_a_linked_folder_anywhere_on_the_topic_path_is_refused(self):
        # experiences/<domain>/<topic>.md has two folders; a junction at experiences/ is refused too,
        # even when it points back inside the pool.
        import _winapi
        parked = self.repo / "parked"
        parked.mkdir()
        (self.repo / "experiences").rmdir()  # init leaves the folder empty
        _winapi.CreateJunction(str(parked), str(self.repo / "experiences"))
        self.addCleanup(os.rmdir, self.repo / "experiences")
        head = repository.head(self.repo)
        self.host_propose("linked", entry(id="linked", topic="windows", type="lesson", domains=["engineering"]))
        review = self.run_action("preview", event_id="linked")
        with self.assertRaisesRegex(ValueError, "unsafe topic path"):
            self.run_action("approve", event_id="linked", digest=review["digest"])
        self.assertEqual(repository.head(self.repo), head)
        self.assertEqual(list(parked.iterdir()), [])

    def test_distiller_candidate_with_domains_is_accepted(self):
        candidate = {
            "event_id": "cc-" + pool.digest([1, "stop", "synthetic-session", "u-first", "u-last", 0])[:40],
            "intent": "candidate",
            "entry": {"id": "windows-paths-" + pool.digest("synthetic-event")[:6], "topic": "windows-paths",
                      "type": "lesson", "scope": "project:demo", "domains": ["engineering", "operations"],
                      "title": "Quote Windows paths in Git Bash",
                      "body": "Pass Windows paths to Git Bash with forward slashes inside single quotes.",
                      "why": "Backslashes were consumed by the shell in a verified run.",
                      "background": "A Git Bash session on Windows.", "purpose": "Keep Windows paths intact.",
                      "applies": "Git Bash commands on Windows", "excludes": "PowerShell scripts",
                      "evidence": "verification pattern matched; exit 0",
                      "source_ref": "claude-code:0123456789ab:done:01234567", "source_kind": "joint",
                      "tags": ["claude-code", "auto-capture"], "links": []}}
        mcp.validate_args(candidate, mcp.TOOLS["propose"]["inputSchema"])
        self.assertEqual(pool.validate(candidate["entry"])["domains"], ["engineering", "operations"])
        hook = dict(self.host, channel="claude-code-hook")
        self.assertEqual(pool.dispatch("propose", self.repo, hook, candidate)["status"], "pending")
        review = self.run_action("preview", event_id=candidate["event_id"])
        self.run_action("approve", event_id=candidate["event_id"], digest=review["digest"])
        found = pool._find(self.repo, repository.head(self.repo), candidate["entry"]["id"], "")
        self.assertEqual(found[1]["domains"], ["engineering", "operations"])

    def test_bad_domains_and_cc_topics_are_refused(self):
        for domains in ("engineering", [], ["Engineering"], ["con"], ["cc-hooks"], ["research", "research"],
                        [f"area-{n}" for n in range(6)], [1], ["x" * 81], ["x" * 33]):
            with self.assertRaisesRegex(ValueError, "domain", msg=repr(domains)):
                pool.validate(entry(domains=domains))
        # The cap keeps new paths short; a committed entry with a longer domain still reads.
        self.assertEqual(pool.validate(entry(domains=["x" * 32]))["domains"], ["x" * 32])
        self.assertEqual(pool.validate(dict(entry(domains=["x" * 40]), status="active",
                                            approved_at="2026-11-28T20:00:00Z",
                                            proposed_at="2026-11-28T19:59:00Z"), stored=True)["domains"], ["x" * 40])
        schema = mcp.TOOLS["propose"]["inputSchema"]
        for domains in ("engineering", [1]):
            with self.assertRaisesRegex(ValueError, "domains"):
                mcp.validate_args({"event_id": "e", "entry": entry(domains=domains)}, schema)
        self.assertEqual(pool.validate(entry(domains=["product", "market"]))["domains"], ["product", "market"])
        with self.assertRaisesRegex(ValueError, "cc-"):
            self.host_propose("topic-probe", entry(topic="cc-notes"))
        self.assertEqual(list(repository.private_dir(self.repo).glob("pool/event-*.json")), [])
        stored = dict(entry(topic="cc-notes"), proposed_at=pool.now(), approved_at=pool.now())
        self.assertEqual(pool.parse_topic(pool.format_topic([stored]))[0]["topic"], "cc-notes")

    def test_approval_moves_entries_to_their_layout_destination(self):
        # Design 2.6: the source is the file where the ID sits, legacy memory/ included; the destination follows the layout.
        lesson = entry(id="paths", topic="notes", type="lesson")
        self.commit_topic("memory/notes.md", lesson, entry(id="keep", topic="notes", type="lesson", body="Keep this."))
        self.assertEqual(self.host_propose("copy", dict(lesson, id="copy"))["status"], "duplicate")
        moved = dict(lesson, body="Quote Windows paths.", domains=["engineering"])
        self.approved("move", moved)
        self.assertEqual(self.host_propose("copy-moved", dict(moved, id="copy-moved"))["status"], "duplicate")
        self.approved("keep", entry(id="keep", topic="notes", type="lesson", body="Keep this, revised."))
        self.approved("rule", entry())
        self.approved("retype", entry(type="decision", body="Decided after review."))
        self.assertEqual({ident: self.locate(ident) for ident in ("paths", "keep", "delivery")},
                         {"paths": "experiences/engineering/notes.md", "keep": "experiences/general/notes.md",
                          "delivery": "experiences/general/export.md"})
        self.assertEqual(self.tracked(), ["experiences/engineering/notes.md", "experiences/general/export.md",
                                          "experiences/general/notes.md"])

    def test_promotable_names_only_the_missing_conditions(self):
        # FU-19: a candidate that already has source_ref and evidence is not pointed at them.
        def refusal(**changes):
            with self.assertRaises(ValueError) as raised:
                pool.promotable(pool.validate(entry(**changes)))
            return str(raised.exception)
        only_type = refusal(type="unclassified")
        self.assertEqual(only_type.split(" (")[0], "classification required")
        # The hint names the twelve types (one of them is resource), so only the conditions are checked here.
        self.assertNotIn("source_ref", only_type)
        self.assertNotIn("evidence", only_type)
        for kind in pool.TYPES:
            self.assertIn(kind, only_type)
        self.assertIn("docs/pool.md", only_type)
        self.assertEqual(refusal(evidence="").split(" (")[0], "verification required")
        self.assertEqual(refusal(type="unclassified", source_ref="").split(" (")[0],
                         "classification and source required")
        self.assertEqual(refusal(type="unclassified", source_ref="", evidence="").split(" (")[0],
                         "classification, source and verification required")
        self.assertIn("source_ref", refusal(source_ref=""))

    def test_unclassified_candidate_has_no_destination_until_rebased(self):
        draft = entry(id="draft", topic="notes", type="unclassified")
        self.assertEqual(self.host_propose("draft", draft)["status"], "pending")
        review = self.run_action("preview", event_id="draft")
        with self.assertRaisesRegex(ValueError, "classification") as raised:
            self.run_action("approve", event_id="draft", digest=review["digest"])
        # FU-19: approve names the same next step as the propose warning.
        self.assertIn("revise it with rebase", str(raised.exception))
        self.run_action("rebase", event_id="draft", digest=review["digest"],
                        entry=dict(draft, type="lesson", domains=["research"]))
        self.run_action("approve", event_id="draft", digest=self.run_action("preview", event_id="draft")["digest"])
        self.assertEqual(self.locate("draft"), "experiences/research/notes.md")

    def test_one_id_in_two_topic_files_is_refused(self):
        stored = entry(id="twice", topic="notes", type="lesson")
        self.commit_topic("memory/notes.md", stored)
        self.commit_topic("experiences/general/notes.md", dict(stored, body="A second copy."))
        with self.assertRaisesRegex(ValueError, "duplicate stable ID"):
            self.host_propose("again", dict(stored, body="A third copy."))
        self.assertEqual(list(repository.private_dir(self.repo).glob("pool/event-*.json")), [])

    def test_approval_refuses_an_entry_outside_its_topic_file(self):
        # CORE-2: a topic file renamed by hand must not end with a second copy of the ID.
        self.approved("first", entry(id="alpha", topic="alpha", type="lesson"))
        repository.git(self.repo, "mv", "experiences/general/alpha.md", "experiences/general/renamed.md")
        repository.git(self.repo, "commit", "-qm", "Rename a topic file by hand")
        self.commit_topic("memory/elsewhere.md", entry(id="beta", topic="beta", type="lesson"))
        head = repository.head(self.repo)
        for ident, path in (("alpha", "experiences/general/renamed.md"), ("beta", "memory/elsewhere.md")):
            self.host_propose("fix-" + ident, entry(id=ident, topic=ident, type="lesson", body="Corrected."))
            review = self.run_action("preview", event_id="fix-" + ident)
            with self.assertRaisesRegex(ValueError, path):
                self.run_action("approve", event_id="fix-" + ident, digest=review["digest"])
            self.assertEqual(self.locate(ident), path)
        self.assertEqual(repository.head(self.repo), head)
        repository.git(self.repo, "mv", "experiences/general/renamed.md", "experiences/general/alpha.md")
        repository.git(self.repo, "commit", "-qm", "Restore the topic file name")
        review = self.run_action("preview", event_id="fix-alpha")
        self.run_action("rebase", event_id="fix-alpha", digest=review["digest"])
        self.run_action("approve", event_id="fix-alpha", digest=self.run_action("preview", event_id="fix-alpha")["digest"])
        self.assertEqual(self.locate("alpha"), "experiences/general/alpha.md")

    def test_approval_refuses_a_destination_holding_misplaced_entries(self):
        # CORE-2: entries in the destination match its file name (topic) and folder (type and primary domain).
        self.commit_topic("rules/export.md", entry(id="stray", type="lesson"))
        self.commit_topic("rules/misc.md", entry(id="odd", topic="other"))
        self.commit_topic("experiences/engineering/notes.md", entry(id="far", topic="notes", type="lesson", domains=["research"]))
        head = repository.head(self.repo)
        for event, item in (("rule", entry()), ("misc", entry(id="misc", topic="misc")),
                            ("lesson", entry(id="win", topic="notes", type="lesson", domains=["engineering"]))):
            self.host_propose(event, item)
            review = self.run_action("preview", event_id=event)
            with self.assertRaisesRegex(ValueError, "holds entries"):
                self.run_action("approve", event_id=event, digest=review["digest"])
        self.assertEqual(repository.head(self.repo), head)

    def test_approval_commits_regenerate_the_memory_index(self):
        # Design 2.4: MEMORY.md is regenerated from the committed topic files inside each approval commit.
        self.commit_topic("memory/old.md", entry(id="old", topic="old", type="lesson", title="Legacy note", domains=["operations"]))
        self.approved("tone", entry(id="tone", topic="tone", type="preference", title="Plain tone"))
        self.approved("win", entry(id="win", topic="windows", type="lesson", scope="project:demo",
                                   title="Quote\n  paths", domains=["engineering", "research"]))
        self.approved("rule", entry())
        self.assertEqual(self.index(), layout.INDEX_HEADER
                         + "\n## preferences/\n\n- `tone` Plain tone (global)\n"
                         + "\n## rules/\n\n- `delivery` 檢查輸出 (global)\n"
                         + "\n## workflows/\n\nNo active entries.\n"
                         + "\n## experiences/\n\n- `win` Quote paths (project:demo, Engineering)\n"
                         + "\n## memory/ (legacy)\n\n- `old` Legacy note (global, Operations)\n")
        self.assertEqual(self.changed(), ["MEMORY.md", "rules/export.md"])
        self.approved("retire", entry(id="tone", topic="tone", type="preference", title="Plain tone", status="disabled"))
        self.assertNotIn("`tone`", self.index())
        self.assertEqual(self.changed(), ["MEMORY.md", "preferences/tone.md"])

    def test_memory_index_comes_from_committed_blobs(self):
        # Idempotence compares with HEAD blobs; neither CRLF working copies nor ignored files feed the index.
        self.approved("a", entry())
        self.assertIn("- `delivery` ", self.index())
        blob = repository.git(self.repo, "rev-parse", "HEAD:MEMORY.md")
        self.approved("b", entry(body="Revised body only."))
        self.assertEqual((self.changed(), repository.git(self.repo, "rev-parse", "HEAD:MEMORY.md")), (["rules/export.md"], blob))
        ghost = self.repo / "experiences" / "general" / "ghost.md"
        ghost.parent.mkdir(parents=True)
        stored = dict(pool.validate(entry(id="ghost", topic="ghost", type="lesson")), proposed_at=pool.now(), approved_at=pool.now())
        ghost.write_text(pool.format_topic([stored]), encoding="utf-8")
        (self.repo / ".git" / "info").mkdir(exist_ok=True)
        with (self.repo / ".git" / "info" / "exclude").open("a", encoding="utf-8") as exclude:
            exclude.write("\nexperiences/general/ghost.md\n")
        self.assertTrue(repository.clean(self.repo))
        self.approved("c", entry(id="next", topic="next", type="lesson"))
        self.assertIn("- `next` ", self.index())
        self.assertNotIn("ghost", self.index())
