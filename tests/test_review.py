"""Batch review, ClaudeX's own commit log and unlisted commits (design 4.5)."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from claudex import migrate, pool, repository


OWNER = {"actor": "owner", "channel": "owner-cli", "scopes": ["global", "project:demo"]}
HOST = {"actor": "host", "channel": "mcp", "scopes": ["global", "project:demo"]}
HOOK = dict(HOST, channel="claude-code-hook")


def entry(ident, topic, **changes):
    return dict(dict(id=ident, topic=topic, type="lesson", scope="global", domains=["engineering"],
                     title="Synthetic " + ident, body="Synthetic body for " + ident + ".", source_ref="fixture",
                     why="review check", applies="synthetic pools", excludes="", evidence="fixture run",
                     background="synthetic review setup", purpose="review check"), **changes)


class ReviewTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name).resolve() / "memory"
        repository.dispatch("init", self.repo, OWNER, {})

    def run_action(self, action, **args):
        return pool.dispatch(action, self.repo, OWNER, args)

    def propose(self, event, item, context=HOST, **opts):
        return pool.dispatch("propose", self.repo, context, {"event_id": event, "entry": item, **opts})

    def approved(self, event, item):
        self.propose(event, item)
        return self.run_action("approve", event_id=event, digest=self.run_action("preview", event_id=event)["digest"])

    def kinds(self):
        return [(row["commit"], row["kind"]) for row in repository.commit_log(self.repo)]

    def commit_file(self, path, text, message):
        # A commit made outside ClaudeX, as a manual edit or another tool leaves it.
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
        repository.git(self.repo, "add", "--", path)
        repository.git(self.repo, "commit", "-qm", message)
        return repository.head(self.repo)

    def cards(self, plan):
        return {card["event_id"]: card for group in plan["groups"] for card in group["candidates"]}

    def decide(self, plan, event, decision="approve", **extra):
        return dict(event_id=event, decision=decision, digest=self.cards(plan)[event]["review_digest"], **extra)

    def test_every_commit_claudex_makes_is_logged_and_others_are_unlisted(self):
        start = repository.head(self.repo)
        self.assertEqual(self.kinds(), [(start, "init")])
        approval = self.approved("alpha", entry("alpha", "alpha"))["version"]
        feedback = self.run_action("feedback", event_id="trial-1", id="alpha", version=approval, outcome="pass",
                                   attributable=True, evidence="fixture passed", why="synthetic trial",
                                   context="task-1")["version"]
        undone = self.run_action("feedback-revert", event_id="trial-1", why="measurement invalid")["version"]
        receipt = Path(self.temp.name) / "verified.json"
        receipt.write_text("{}")
        self.run_action("authorize", id="alpha", receipt_file=str(receipt))
        revised = entry("alpha", "alpha", body="Synthetic body, verified.")
        self.propose("auto", revised, intent="long-term")
        receipt.write_text(json.dumps(dict(id="alpha", scope="global", base=undone, passed=True, evidence="checked",
                                           entry_digest=pool.digest(self.run_action("preview", event_id="auto")["proposal"]))))
        promoted = self.propose("auto", revised, intent="long-term")["version"]
        review = repository.dispatch("revert-preview", self.repo, OWNER, {"version": approval})
        reverted = repository.dispatch("revert", self.repo, OWNER, review)["version"]
        legacy = pool.format_topic([dict(pool.validate(entry("old", "legacy", type="method", domains=["research"],
                                                                 method=dict.fromkeys(pool.METHOD, "step"))),
                                         proposed_at=pool.now(), approved_at=pool.now())])
        manual = self.commit_file("memory/legacy.md", legacy, "Manual legacy topic")
        self.commit_file("RULES.md", "Edited rules\n", "Manual rules edit")
        moved = migrate.dispatch("layout-migrate", self.repo, OWNER,
                                 {"digest": migrate.dispatch("layout-migrate", self.repo, OWNER, {})["digest"]})["version"]
        self.assertEqual(self.kinds(), [(start, "init"), (approval, "approval"), (feedback, "feedback"),
                                        (undone, "feedback-revert"), (promoted, "auto-promotion"),
                                        (reverted, "revert"), (moved, "layout-migrate")])
        self.assertEqual([row["commit"] for row in repository.unlisted_commits(self.repo)], [manual])
        # A replayed approval lands no new commit and logs nothing twice.
        self.run_action("approve", event_id="alpha", digest=pool._load(pool._record(self.repo, "alpha"))["review_digest"])
        self.assertEqual(len(self.kinds()), 7)
        plan = self.run_action("review-plan")
        self.assertEqual(([row["commit"] for row in plan["unlisted_commits"]], plan["auto_promotions"][0]["commit"]),
                         ([manual], promoted))

    def test_sync_logs_merges_and_fetched_commits(self):
        base = Path(self.temp.name).resolve()
        other, remote = base / "machine-b", str(base / "synthetic.git")
        repository.git(base, "init", "--bare", "-b", "main", remote)
        preview = repository.dispatch("remote-preview", self.repo, OWNER, {"remote": remote})
        repository.dispatch("remote-set", self.repo, OWNER, dict(preview, private_confirmed=True))
        repository.dispatch("sync", self.repo, OWNER, {"push": True, "expected_remote": remote})
        repository.dispatch("connect", other, OWNER, {"remote": remote, "private_confirmed": True})
        self.assertEqual([(r["commit"], r["kind"]) for r in repository.commit_log(other)],
                         [(repository.head(self.repo), "fetched")])
        mine = self.approved("alpha", entry("alpha", "alpha"))["version"]
        pool.dispatch("propose", other, HOST, {"event_id": "beta", "entry": entry("beta", "beta")})
        review = pool.dispatch("preview", other, OWNER, {"event_id": "beta"})
        theirs = pool.dispatch("approve", other, OWNER, {"event_id": "beta", "digest": review["digest"]})["version"]
        repository.dispatch("sync", other, OWNER, {"push": True, "expected_remote": remote})
        merged = repository.dispatch("sync", self.repo, OWNER, {"push": True, "expected_remote": remote})["version"]
        self.assertEqual(self.kinds()[-3:], [(mine, "approval"), (theirs, "fetched"), (merged, "sync-merge")])
        repository.dispatch("sync", other, OWNER, {})
        self.assertEqual([(r["commit"], r["kind"]) for r in repository.commit_log(other)][-2:],
                         [(mine, "fetched"), (merged, "fetched")])
        self.assertEqual((repository.unlisted_commits(self.repo), repository.unlisted_commits(other)), ([], []))

    def watch_merges(self):
        """Note, at every fast-forward ClaudeX makes, whether the commit it moves HEAD to is already logged."""
        seen, real = [], repository.git

        def spy(repo, *args, **kwargs):
            if args[:2] == ("merge", "--ff-only"):
                target = real(repo, "rev-parse", "--verify", args[-1] + "^{commit}")
                listed = {row["commit"] for row in repository.commit_log(repo)} if repository.private_dir(
                    repo, create=False).is_dir() else set()
                # A UserPromptSubmit hook running in this gap sees HEAD's commits through the log.
                seen.append((target, target in listed))
            return real(repo, *args, **kwargs)
        self.addCleanup(patch.stopall)
        patch.object(repository, "git", spy).start()
        return seen

    def test_every_commit_is_logged_before_head_moves(self):
        seen = self.watch_merges()
        approval = self.approved("alpha", entry("alpha", "alpha"))["version"]
        feedback = self.run_action("feedback", event_id="trial-1", id="alpha", version=approval, outcome="pass",
                                   attributable=True, evidence="fixture passed", why="synthetic trial",
                                   context="task-1")["version"]
        review = repository.dispatch("revert-preview", self.repo, OWNER, {"version": approval})
        reverted = repository.dispatch("revert", self.repo, OWNER, review)["version"]
        self.commit_file("memory/legacy.md", pool.format_topic([dict(
            pool.validate(entry("old", "legacy")), proposed_at=pool.now(), approved_at=pool.now())]), "Manual topic")
        moved = migrate.dispatch("layout-migrate", self.repo, OWNER,
                                 {"digest": migrate.dispatch("layout-migrate", self.repo, OWNER, {})["digest"]})["version"]
        fresh = Path(self.temp.name).resolve() / "fresh"
        repository.dispatch("init", fresh, OWNER, {})
        self.assertEqual([t for t, _ in seen][:4], [approval, feedback, reverted, moved])
        self.assertEqual(len(seen), 5)
        self.assertTrue(all(listed for _, listed in seen), seen)

    def test_sync_logs_fetched_and_merge_commits_before_head_moves(self):
        base = Path(self.temp.name).resolve()
        other, remote = base / "machine-b", str(base / "synthetic.git")
        repository.git(base, "init", "--bare", "-b", "main", remote)
        preview = repository.dispatch("remote-preview", self.repo, OWNER, {"remote": remote})
        repository.dispatch("remote-set", self.repo, OWNER, dict(preview, private_confirmed=True))
        repository.dispatch("sync", self.repo, OWNER, {"push": True, "expected_remote": remote})
        seen = self.watch_merges()
        repository.dispatch("connect", other, OWNER, {"remote": remote, "private_confirmed": True})
        self.approved("alpha", entry("alpha", "alpha"))
        pool.dispatch("propose", other, HOST, {"event_id": "beta", "entry": entry("beta", "beta")})
        review = pool.dispatch("preview", other, OWNER, {"event_id": "beta"})
        pool.dispatch("approve", other, OWNER, {"event_id": "beta", "digest": review["digest"]})
        repository.dispatch("sync", other, OWNER, {"push": True, "expected_remote": remote})
        repository.dispatch("sync", self.repo, OWNER, {"push": True, "expected_remote": remote})
        repository.dispatch("sync", other, OWNER, {})
        self.assertEqual(len(seen), 5)
        self.assertTrue(all(listed for _, listed in seen), seen)

    def test_a_failed_log_write_leaves_head_unmoved(self):
        self.propose("alpha", entry("alpha", "alpha"))
        review = self.run_action("preview", event_id="alpha")
        before = repository.head(self.repo)
        with patch.object(repository, "record_commits", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.run_action("approve", event_id="alpha", digest=review["digest"])
        self.assertEqual(repository.head(self.repo), before)
        self.assertEqual(self.run_action("approve", event_id="alpha", digest=review["digest"])["status"], "approved")
        self.assertEqual(repository.unlisted_commits(self.repo), [])

    def test_review_plan_groups_candidates_and_escapes_invisible_text(self):
        hidden = "Committed" + chr(0x200B) + " body"
        self.commit_file("experiences/engineering/gamma.md", pool.format_topic([dict(
            pool.validate(entry("gamma", "gamma", body=hidden)), proposed_at=pool.now(), approved_at=pool.now())]),
            "Manual gamma")
        self.propose("fix-gamma", entry("gamma", "gamma", body="Fixed" + chr(0x2028) + "body"))
        self.propose("cc-0123456789abcdef0123456789abcdef01234567",
                     entry("hooked", "beta", source_ref="claude-code:0123456789ab:done:01234567",
                           tags=["claude-code", "auto-capture"]), context=HOOK)
        self.propose("plain", entry("alpha", "alpha"))
        plan = self.run_action("review-plan")
        self.assertEqual([(g["session"], g["topic"], g["id"]) for g in plan["groups"]],
                         [(None, "alpha", "alpha"), (None, "gamma", "gamma"), ("0123456789ab", "beta", "hooked")])
        cards = self.cards(plan)
        self.assertEqual(cards["cc-0123456789abcdef0123456789abcdef01234567"]["channel"], "claude-code-hook")
        self.assertEqual(cards["plain"]["evidence"], "fixture run")
        text = json.dumps(plan, ensure_ascii=False)
        self.assertNotIn(chr(0x200B), text)
        self.assertNotIn(chr(0x2028), text)
        self.assertIn("\\u200b", cards["fix-gamma"]["diff"])
        self.assertIn("\\u2028", cards["fix-gamma"]["diff"])
        self.assertEqual(cards["fix-gamma"]["revise"]["action"], "rebase")
        self.assertEqual(cards["fix-gamma"]["revise"]["args"]["digest"],
                         self.run_action("preview", event_id="fix-gamma")["digest"])

    def test_batch_review_auto_rebases_unchanged_entries_and_stops_changed_ones(self):
        first = self.approved("seed-alpha", entry("alpha", "alpha"))["version"]
        self.approved("seed-beta", entry("beta", "beta"))
        self.run_action("feedback", event_id="trial-1", id="beta", version=repository.head(self.repo),
                        outcome="pass", attributable=True, evidence="fixture passed", why="synthetic trial",
                        context="task-1")
        self.approved("seed-gamma", entry("gamma", "gamma"))
        self.propose("fix-alpha", entry("alpha", "alpha", body="Alpha, revised."))
        self.propose("fix-beta", entry("beta", "beta", body="Beta, revised."))
        self.propose("fix-gamma-1", entry("gamma", "gamma", body="Gamma, first revision."))
        self.propose("fix-gamma-2", entry("gamma", "gamma", body="Gamma, second revision."))
        plan = self.run_action("review-plan")
        self.assertNotEqual(first, plan["version"])
        result = self.run_action("review", decisions=[self.decide(plan, e) for e in
                                                      ("fix-alpha", "fix-beta", "fix-gamma-1", "fix-gamma-2")])
        statuses = {row["event_id"]: row["status"] for row in result["results"]}
        self.assertEqual(statuses, {"fix-alpha": "approved", "fix-beta": "approved", "fix-gamma-1": "approved",
                                    "fix-gamma-2": "needs-review"})
        stopped = next(row for row in result["results"] if row["event_id"] == "fix-gamma-2")
        self.assertEqual((stopped["original"]["body"], stopped["effective"]["body"], stopped["proposal"]["body"]),
                         ("Synthetic body for gamma.", "Gamma, first revision.", "Gamma, second revision."))
        self.assertEqual(stopped["revise"]["action"], "rebase")
        # Each approval is its own commit; the later ones were rebased onto the commits before them.
        history = repository.git(self.repo, "rev-list", "--reverse", plan["version"] + "..HEAD").splitlines()
        self.assertEqual(history, [row["version"] for row in result["results"] if row["status"] == "approved"])
        beta = pool._load(pool._record(self.repo, "fix-beta"))
        self.assertEqual(len(beta["rebases"]), 1)
        current = pool._find(self.repo, repository.head(self.repo), "beta", None)[1]
        self.assertEqual((current["body"], [f["event_id"] for f in current["feedback"]]), ("Beta, revised.", ["trial-1"]))
        self.assertEqual(pool._load(pool._record(self.repo, "fix-gamma-2"))["status"], "pending")
        self.assertTrue(result["ok"])

    def test_review_plan_cards_carry_the_propose_warnings(self):
        # FU-21: an owner reviewing someone else's candidate sees "not approvable yet" before deciding.
        incomplete = self.propose("method-draft", entry("handoff", "handoff", type="method"))
        self.propose("draft", entry("draft", "draft", type="unclassified"))
        self.propose("ready", entry("ready", "ready"))
        cards = self.cards(self.run_action("review-plan"))
        self.assertEqual(cards["method-draft"]["warnings"], incomplete["warnings"])
        self.assertIn("`method` object", cards["method-draft"]["warnings"][0])
        self.assertTrue(cards["draft"]["warnings"][0].startswith("not approvable yet: classification required"))
        self.assertNotIn("warnings", cards["ready"])

    def test_single_approve_says_when_only_head_moved(self):
        # FU-62: the entry is unchanged and only HEAD moved, so the reply names rebase and review.
        self.propose("later", entry("later", "later"))
        self.approved("first", entry("first", "first"))
        with self.assertRaisesRegex(ValueError, r"^base changed \(HEAD moved\); rebase or use review"):
            self.run_action("approve", event_id="later", digest=self.run_action("preview", event_id="later")["digest"])
        # A changed entry still asks for the three-way review.
        self.approved("seed", entry("seed", "seed"))
        self.propose("fix-seed", entry("seed", "seed", body="Seed, revised."))
        self.approved("other-fix", entry("seed", "seed", body="Seed, revised elsewhere."))
        with self.assertRaisesRegex(ValueError, "^base changed; review three-way diff"):
            self.run_action("approve", event_id="fix-seed",
                            digest=self.run_action("preview", event_id="fix-seed")["digest"])

    def test_concurrent_loser_hears_head_moved_first(self):
        # FU-62 (round two): the loser's digest was taken before the other approval; only HEAD moved since,
        # so the first reply already names rebase or review instead of "preview changed".
        self.propose("winner", entry("winner", "winner"))
        self.propose("loser", entry("loser", "loser"))
        seen = self.run_action("preview", event_id="loser")["digest"]
        self.run_action("approve", event_id="winner", digest=self.run_action("preview", event_id="winner")["digest"])
        head = repository.head(self.repo)
        with self.assertRaisesRegex(ValueError, r"^base changed \(HEAD moved\); rebase or use review"):
            self.run_action("approve", event_id="loser", digest=seen)
        self.assertEqual(repository.head(self.repo), head)
        # A digest that never matched any preview is still a changed preview.
        with self.assertRaisesRegex(ValueError, "^preview changed"):
            self.run_action("approve", event_id="loser", digest="0" * 64)

    def test_review_rerun_reports_decisions_already_applied(self):
        # FU-60: a rerun of the same batch says what already happened and stays ok; a different decision errs.
        for name in ("one", "two", "three"):
            self.propose(name, entry(name, name))
        plan = self.run_action("review-plan")
        decisions = [self.decide(plan, "one"), self.decide(plan, "two", "reject", why="not reusable"),
                     self.decide(plan, "three", "return", why="needs a source")]
        first = self.run_action("review", decisions=decisions)
        self.assertTrue(first["ok"])
        head = repository.head(self.repo)
        again = self.run_action("review", decisions=decisions)
        self.assertEqual([(r["status"], r.get("current")) for r in again["results"]],
                         [("already-applied", "approved"), ("already-applied", "rejected"),
                          ("already-applied", "returned")])
        self.assertEqual(again["results"][0]["version"], first["results"][0]["version"])
        self.assertTrue(again["ok"])
        self.assertEqual(repository.head(self.repo), head)
        changed = self.run_action("review", decisions=[dict(decisions[1], decision="approve")])
        self.assertEqual(changed["results"][0]["status"], "error")
        self.assertIn("rejected", changed["results"][0]["error"])
        self.assertFalse(changed["ok"])

    def test_identical_content_under_a_new_id_names_the_existing_entry(self):
        # FU-62: pool.md documents the duplicate status; the reply says which entry already holds the content.
        self.approved("seed", entry("same", "same"))
        reply = self.propose("copy", dict(entry("same", "same"), id="same-copy"))
        self.assertEqual((reply["status"], reply["duplicate_of"]), ("duplicate", "same"))
        self.assertEqual(self.propose("copy", dict(entry("same", "same"), id="same-copy")), reply)

    def test_return_reject_skip_stale_and_refusals(self):
        for name in ("one", "two", "three", "four"):
            self.propose(name, entry(name, name))
        plan = self.run_action("review-plan")
        self.propose("five", entry("five", "five"))
        decisions = [self.decide(plan, "one", "return", why="needs a source"),
                     self.decide(plan, "two", "reject", why="not reusable"),
                     self.decide(plan, "three", "skip"),
                     self.decide(plan, "four", "reject"),
                     dict(event_id="five", decision="approve", digest="0" * 64)]
        result = self.run_action("review", decisions=decisions)
        self.assertEqual([(row["event_id"], row["status"]) for row in result["results"]],
                         [("one", "returned"), ("two", "rejected"), ("three", "skipped"), ("four", "error"),
                          ("five", "stale")])
        self.assertFalse(result["ok"])
        self.assertEqual(pool._load(pool._record(self.repo, "one"))["review_reason"], "needs a source")
        self.assertEqual(pool._load(pool._record(self.repo, "three"))["status"], "pending")
        for bad, message in (([decisions[2], decisions[2]], "once"), ([dict(decisions[2], decision="merge")], "decision"),
                             ("all", "decisions")):
            with self.assertRaisesRegex(ValueError, message):
                self.run_action("review", decisions=bad)
        with self.assertRaisesRegex(ValueError, "owner"):
            pool.dispatch("review-plan", self.repo, HOST, {})


if __name__ == "__main__":
    unittest.main()
