"""Cross-line checks: real approvals meet sync, search, revert and the inbox in synthetic pools."""
import json
from pathlib import Path
import tempfile
import unittest

from neuron_hands import inbox, layout, pool, repository, search


OWNER = {"actor": "owner", "scopes": ["global", "project:demo"]}


def entry(ident, kind, topic, domains, **changes):
    return dict(dict(id=ident, topic=topic, type=kind, scope="global", domains=domains,
                     title="Synthetic " + ident, body="Synthetic body for " + ident + " deliveries.",
                     source_ref="fixture", why="cross-line check", applies="synthetic pools", excludes="",
                     evidence="fixture run", background="synthetic pool setup", basis="observed", purpose="cross-line delivery"),
                **changes)


class IntegrationTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.one, self.two = self.base / "machine-a", self.base / "machine-b"
        self.remote = str(self.base / "synthetic.git")
        repository.dispatch("init", self.one, OWNER, {})

    def repo_call(self, action, repo, **args):
        return repository.dispatch(action, repo, OWNER, args)

    def approve(self, repo, item):
        # Decision E: a host candidate that hits no review gate applies at once.
        result = pool.dispatch("propose", repo, dict(OWNER, actor="host", channel="mcp"),
                               {"event_id": item["id"], "entry": item})
        self.assertEqual(result["status"], "approved", result)
        return result

    def found(self, repo, query, **args):
        return [row["id"] for row in search.dispatch("search", repo, OWNER, {"query": query, **args})["results"]]

    def index_matches(self, repo):
        version = repository.head(repo)
        self.assertEqual(repository.git_bytes(repo, "show", version + ":MEMORY.md").decode("utf-8"),
                         pool._index(repo, version, {}))

    def test_two_machines_approve_into_layout_folders_then_sync_search_and_revert(self):
        repository.git(self.base, "init", "--bare", "-b", "main", self.remote)
        preview = self.repo_call("remote-preview", self.one, remote=self.remote)
        self.repo_call("remote-set", self.one, **preview, private_confirmed=True)
        self.repo_call("sync", self.one, push=True, expected_remote=self.remote)
        self.repo_call("connect", self.two, remote=self.remote, private_confirmed=True)

        before = repository.head(self.one)
        self.approve(self.one, entry("alpha", "lesson", "alpha", ["engineering"]))
        self.approve(self.one, entry("prefer", "preference", "warehouse", ["operations"]))
        self.approve(self.two, entry("beta", "template", "estimate", ["research", "market"]))
        self.approve(self.two, entry("gate", "acceptance", "release", ["engineering"]))
        self.repo_call("sync", self.two, push=True, expected_remote=self.remote)
        merged = self.repo_call("sync", self.one, push=True, expected_remote=self.remote)
        self.assertEqual(merged["status"], "synchronized")
        version = merged["version"]
        topics = {p for p in repository.git(self.one, "ls-tree", "-r", "--name-only", version).splitlines()
                  if layout.is_topic_path(p)}
        self.assertEqual(topics, {"experiences/engineering/alpha.md", "preferences/warehouse.md",
                                  "workflows/estimate.md", "rules/release.md"})
        self.index_matches(self.one)
        self.assertEqual(self.repo_call("sync", self.two)["version"], version)
        for repo in (self.one, self.two):
            self.assertEqual(sorted(self.found(repo, "deliveries")), ["alpha", "beta", "gate", "prefer"])
            self.assertEqual(sorted(self.found(repo, "deliveries", domains=["engineering"])), ["alpha", "gate"])
            self.assertEqual(search.dispatch("get", repo, OWNER, {"id": "beta"})["entry"]["type"], "template")

        restored = self.repo_call("revert", self.one, **self.repo_call("revert-preview", self.one, version=before))
        self.assertTrue(restored["changed"])
        self.assertEqual(self.found(self.one, "deliveries"), [])
        self.index_matches(self.one)

    def test_inbox_candidate_is_approved_into_its_layout_folder_and_found(self):
        item = entry("windows-paths", "lesson", "windows-paths", ["engineering"])
        front = {"intent": "candidate", "entry": {k: v for k, v in item.items() if k != "body"}}
        text = "---\n" + json.dumps(front, ensure_ascii=False) + "\n---\n" + item["body"] + "\n"
        (self.one / "inbox" / "note.md").write_bytes(text.encode("utf-8"))
        inbox.ingest(self.one)
        [row] = pool.dispatch("pending", self.one, OWNER, {})["candidates"]
        review = pool.dispatch("preview", self.one, OWNER, {"event_id": row["event_id"]})
        pool.dispatch("approve", self.one, OWNER, {"event_id": row["event_id"], "digest": review["digest"]})
        self.assertIn("experiences/engineering/windows-paths.md",
                      repository.git(self.one, "ls-tree", "-r", "--name-only", "HEAD").splitlines())
        self.assertEqual(self.found(self.one, "deliveries"), ["windows-paths"])
        self.index_matches(self.one)
        self.assertEqual(list((self.one / "inbox").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
