"""Static checks for the agent skills in agent-skills/: they must match the CLI they drive.

Every folder directly under agent-skills/ whose name does not start with "_" is an installable skill (neuron_hands/setup.py
copies each one); agent-skills/_drafts/ holds drafts that are never installed."""
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest

from neuron_hands import cli, restore, schema


PRODUCT = Path(__file__).resolve().parents[1]
ENV = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
SKILLS = PRODUCT / "agent-skills"
FENCE = re.compile(r"^[ \t]*```(\w*)[ \t]*\n(.*?)^[ \t]*```", re.M | re.S)
FLAGS_WITH_VALUE = {"--repo", "--scope", "--json", "--file", "--config", "--revision", "--digest", "--commit",
                    "--checkout", "--root", "--plan-id"}
FLAGS_ALONE = {"--read-only"}
# These read or write candidates in the allowed scopes. Decision A puts most entries in global, and outside the
# allowlist global is the only scope, so every example must carry global; project scopes are added when there are any.
SCOPED = {"review-plan", "preview", "pending", "review", "propose", "settle", "disable", "undo"}
# Agent-run examples are bash blocks. Owner decision E (reaffirmed 2026-12-08): the owner does not use PowerShell, so the
# rare blocks the owner pastes (only when the owner asks for the terminal) are Command Prompt (bat) lines.
OWNER_BLOCKS = {"bat"}


# Repository paths a skill may mention in text (not only as links); each must exist in the product.
REPO_PATH = re.compile(r"(?<![\w/.~-])((?:agent-skills|neuron_hands|docs|tests)/[\w./-]*\w\.(?:md|py|csv))")
# Paths that name a file in the owner's own project as an example (remember.md: refs such as docs/plan.md).
EXAMPLE_PATHS = {"docs/plan.md"}


def skill_dirs():
    return sorted(path for path in SKILLS.iterdir() if path.is_dir() and not path.name.startswith("_"))


def skill_files():
    return sorted(path for folder in skill_dirs() for path in folder.glob("*.md"))


def commands(text):
    """Each neuron_hands invocation in a fenced block: (block language, flags, action, values by flag)."""
    for lang, body in FENCE.findall(text):
        for line in body.splitlines():
            for chunk in line.split("-m neuron_hands")[1:]:
                lexer = shlex.shlex(chunk, posix=True, punctuation_chars=";|&")
                lexer.whitespace_split = True
                tokens = []
                for token in lexer:
                    if token in {";", "|", "&", "&&"} or token.startswith("}"):
                        break
                    tokens.append(token)
                values, action, i = {}, None, 0
                while i < len(tokens):
                    token = tokens[i]
                    if token in FLAGS_WITH_VALUE:
                        values.setdefault(token, []).append(tokens[i + 1])
                        i += 2
                        continue
                    if token in FLAGS_ALONE:
                        values[token] = [True]
                    elif token.startswith("-"):
                        raise AssertionError(f"unknown flag {token!r} in: {line.strip()}")
                    elif action is None:
                        action = token
                    else:
                        raise AssertionError(f"extra argument {token!r} in: {line.strip()}")
                    i += 1
                yield lang, action, values, line.strip()


class AgentSkillTest(unittest.TestCase):
    def test_installable_skills(self):
        names = [path.name for path in skill_dirs()]
        self.assertIn("neuron-hands-memory", names)
        self.assertIn("neuron-hands-install", names)
        self.assertTrue((SKILLS / "README.md").is_file())
        index = (SKILLS / "README.md").read_text(encoding="utf-8")
        for name in names:
            self.assertIn(name, index)
        self.assertFalse((PRODUCT / "drafts").exists())
        self.assertTrue((SKILLS / "_drafts" / "memory-classification" / "SKILL.md").is_file())

    def test_skills_exist_with_frontmatter(self):
        for folder in skill_dirs():
            path = folder / "SKILL.md"
            self.assertTrue(path.is_file(), folder)
            text = path.read_text(encoding="utf-8")
            match = re.match(r"---\n(.*?)\n---\n", text, re.S)
            self.assertIsNotNone(match, path)
            fields = dict(line.split(": ", 1) for line in match.group(1).splitlines())
            self.assertEqual(set(fields), {"name", "description"}, path)
            self.assertEqual(fields["name"], folder.name)
            self.assertTrue(fields["description"].strip(), path)
            self.assertLessEqual(len(fields["description"]), 1024, path)

    def test_referenced_files_exist(self):
        for path in skill_files():
            text = path.read_text(encoding="utf-8")
            for link in re.findall(r"\]\(([^)#:]+\.md)\)", text):
                self.assertTrue((path.parent / link).is_file(), f"{path}: {link}")
            for mention in set(REPO_PATH.findall(text)) - EXAMPLE_PATHS:
                self.assertTrue((PRODUCT / mention).is_file(), f"{path}: {mention}")

    def test_install_skill_triggers(self):
        text = (SKILLS / "neuron-hands-install" / "SKILL.md").read_text(encoding="utf-8")
        description = re.match(r"---\n(.*?)\n---\n", text, re.S).group(1)
        for trigger in ("安裝 Agents Neuron Hands", "更新 Agents Neuron Hands", "重裝 Agents Neuron Hands", "install Agents Neuron Hands", "update Agents Neuron Hands",
                        "安裝 ClaudeX", "更新 ClaudeX", "重裝 ClaudeX", "update ClaudeX"):
            self.assertIn(trigger, description)
        memory = (SKILLS / "neuron-hands-memory" / "SKILL.md").read_text(encoding="utf-8")
        route = memory[memory.index("## 更新或重裝 Agents Neuron Hands"):]
        self.assertIn("neuron-hands-install", route.split("\n## ", 1)[0])

    def test_unguarded_list_matches_cli(self):
        declared = []
        for folder in skill_dirs():
            text = (folder / "SKILL.md").read_text(encoding="utf-8")
            listed = re.search(r"<!-- unguarded:start -->(.*?)<!-- unguarded:end -->", text, re.S)
            if listed:
                declared.append(folder.name)
                self.assertEqual({a.strip() for a in listed.group(1).split(",")}, cli.UNGUARDED, folder)
        # neuron-hands-memory is the skill that runs neuron_hands actions, so it must always declare the list.
        self.assertIn("neuron-hands-memory", declared)

    def test_commands_parse_and_respect_the_guard(self):
        seen = 0
        for path in skill_files():
            for lang, action, values, line in commands(path.read_text(encoding="utf-8")):
                seen += 1
                where = f"{path.parent.name}/{path.name}: {line}"
                self.assertIn(action, cli.ACTIONS, where)
                self.assertIn(lang, {"bash", *OWNER_BLOCKS}, where)
                if lang == "bash":
                    self.assertIn(action, cli.UNGUARDED, f"agent block runs a guarded action: {where}")
                if action not in cli.REPOLESS:
                    self.assertIn("--repo", values, where)
                if action in SCOPED:
                    self.assertIn("global", values.get("--scope", []), where)
                for raw in values.get("--json", []):
                    self.assertIsInstance(json.loads(raw), dict, where)
                if "--read-only" in values:
                    self.assertIn(action, cli.READ_ONLY, where)
        self.assertGreater(seen, 10)

    def test_agent_commands_use_the_pre_allowed_call_form_and_files(self):
        """Decision F: an agent command starts exactly like the permission rule the install adds (Bash(<prefix>
        <action>:*)), puts every other flag after the action, and passes JSON only through --file."""
        call = restore.agent_call("C:/Users/<帳號>/.neuron-hands/runtime/Scripts/python.exe", "<pool>")
        rules = [rule[len("Bash("):-len(":*)")] for rule in restore.agent_rules(call)]
        bootstrap = ('"$USERPROFILE/.neuron-hands/runtime/Scripts/python.exe" -I -m neuron_hands hook-status',
                     'cd "D:/agents-neuron-hands" && python -m neuron_hands ')
        checked = 0
        for path in skill_files():
            for lang, action, values, line in commands(path.read_text(encoding="utf-8")):
                if lang != "bash":
                    continue
                where = f"{path.parent.name}/{path.name}: {line}"
                self.assertNotIn("--json", values, where)
                if line.startswith(bootstrap):
                    continue
                checked += 1
                if action == "revert":  # not pre-allowed: Claude Code asks once more (docs/restore.md#agent-permissions)
                    self.assertTrue(line.startswith(f"{call['repo']} revert "), where)
                    continue
                self.assertTrue([r for r in rules if line == r or line.startswith(r + " ")], where)
        self.assertGreater(checked, 10)
        self.assertIn("propose", {r.rsplit(" ", 1)[1] for r in rules})

    def test_propose_examples_match_the_agent_schema(self):
        """A field in the wrong place (ambiguous inside entry) makes the whole candidate fail."""
        tool = schema.PROPOSE
        entry = schema.ENTRY_SCHEMA
        checked = 0
        for path in skill_files():
            for lang, body in FENCE.findall(path.read_text(encoding="utf-8")):
                if lang != "json" or '"entry"' not in body:
                    continue
                example = json.loads(body)
                self.assertLessEqual(set(example), set(tool["properties"]), path)
                self.assertLessEqual(set(tool["required"]), set(example), path)
                self.assertLessEqual(set(example["entry"]), set(entry["properties"]), path)
                self.assertLessEqual(set(entry["required"]), set(example["entry"]), path)
                checked += 1
        self.assertGreater(checked, 0)

    def test_owner_blocks_cover_the_owner_actions(self):
        found = [(lang, action) for path in skill_files()
                 for lang, action, _, _ in commands(path.read_text(encoding="utf-8"))]
        owner = {action for lang, action in found if lang in OWNER_BLOCKS}
        agent = {action for lang, action in found if lang == "bash"}
        # Owner decision E: the owner pastes a Command Prompt line only when the chat approval cannot find this
        # session's transcript (the first remote with its first push), or for the terminal review the owner asks for.
        self.assertIn("remote-set", owner)
        self.assertLessEqual(owner, {"remote-set", "sync", "review"})
        # Everything else the agent runs itself, gated candidates included through decide.
        # 2026-12-08: owner-only actions go through owner-plan and owner-run after the owner types 同意 CODE.
        self.assertTrue({"propose", "sync", "settle", "revert", "disable", "undo", "sync-due", "decide",
                         "review-plan", "owner-plan", "owner-run"} <= agent, agent)


class SessionsScriptTest(unittest.TestCase):
    """sessions.py lists and pages past conversations without tool output, meta turns or secrets."""

    def run_script(self, home, *args):
        env = {**ENV, "CLAUDE_CONFIG_DIR": str(home)}
        result = subprocess.run([sys.executable, "-I", str(SKILLS / "neuron-hands-memory" / "sessions.py"), *args],
                                capture_output=True, cwd=PRODUCT, env=env)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        return json.loads(result.stdout.decode("utf-8"))

    def test_list_and_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            project = home / "projects" / "D--work-app"
            project.mkdir(parents=True)
            rows = [
                {"type": "custom-title", "customTitle": "麻將遊戲開發"},
                {"type": "user", "cwd": "D:\\work\\app", "message": {"content": "幫我做一個麻將遊戲"}},
                {"type": "assistant", "message": {"content": [
                    {"type": "thinking", "thinking": "hidden"}, {"type": "text", "text": "好的，先建專案。"},
                    {"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}]}},
                {"type": "user", "message": {"content": [{"type": "tool_result", "content": "secret output"}]}},
                {"type": "user", "isMeta": True, "message": {"content": "meta note"}},
                {"type": "user", "isSidechain": True, "message": {"content": "subagent prompt"}},
                {"type": "user", "message": {"content": "token ghp_" + "a" * 36 + " 記得用 UTF-8"
                                                        "<system-reminder>internal</system-reminder>"}},
            ]
            (project / "11111111-aaaa.jsonl").write_text(
                "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\nnot json\n", encoding="utf-8")
            (project / "22222222-bbbb.jsonl").write_text(json.dumps(
                {"type": "user", "message": {"content": "<scheduled-task name=\"neuron-hands-distill\">x</scheduled-task>"
                                                        " run"}}) + "\n", encoding="utf-8")
            listed = self.run_script(home, "list")
            self.assertEqual([s["title"] for s in listed["sessions"]], ["麻將遊戲開發"])
            self.assertEqual(listed["sessions"][0]["turns"], 3)
            self.assertEqual(self.run_script(home, "list", "--query", "nothing")["sessions"], [])
            page = self.run_script(home, "read", listed["sessions"][0]["path"])
            self.assertIn("【使用者】幫我做一個麻將遊戲", page["text"])
            self.assertIn("[用了工具 Bash]", page["text"])
            self.assertIn("[已遮蔽]", page["text"])
            for hidden in ("secret output", "meta note", "subagent prompt", "hidden", "internal", "ghp_"):
                self.assertNotIn(hidden, page["text"])
            self.assertIsNone(page["next_offset"])
            tail = self.run_script(home, "read", listed["sessions"][0]["path"], "--offset", "-1")
            self.assertEqual(tail["offset"], 2)
            first = self.run_script(home, "read", listed["sessions"][0]["path"], "--chars", "1000")
            self.assertEqual(first["turns"], 3)


class SkillFlowTest(unittest.TestCase):
    """The owner and agent steps the skill describes, run in order against a synthetic pool and bare remote."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.pool, self.remote = self.base / "pool", (self.base / "remote.git").as_posix()
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", self.remote], check=True, cwd=PRODUCT, env=ENV)
        self.run_cli("init", "--json", "{}", repo=True)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, repo=True, scopes=(), data=None, expect=0):
        cmd = [sys.executable, "-m", "neuron_hands", *(["--repo", str(self.pool)] if repo else [])]
        for scope in scopes:
            cmd += ["--scope", scope]
        result = subprocess.run([*cmd, *args], input=data, capture_output=True, cwd=PRODUCT, env=ENV,
                                encoding="utf-8")
        self.assertEqual(result.returncode, expect, result.stderr + result.stdout)
        return json.loads(result.stdout) if result.stdout.strip() else None

    def write(self, name, value):
        path = self.base / name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        return str(path)

    def test_remember_review_sync_recall(self):
        scopes = ("global", "project:my-app")
        # sync.md: no remote yet, then remote-preview -> remote.json (+ private_confirmed) -> remote-set -> push.
        self.assertIsNone(self.run_cli("--read-only", "status")["remote"])
        self.run_cli("sync", "--file", "-", data=json.dumps({"push": True, "expected_remote": self.remote}),
                     expect=1)
        preview = self.run_cli("remote-preview", "--json", json.dumps({"remote": self.remote, "branch": "main"}))
        self.assertIsNone(preview["expected_old"])
        self.run_cli("remote-set", "--file", self.write("remote.json", {**preview, "private_confirmed": True}))
        push = json.dumps({"push": True, "expected_remote": self.remote})
        self.assertEqual(self.run_cli("sync", "--file", "-", data=push)["status"], "synchronized")
        # remember.md section 6: the import fallback with source_kind agent.
        entry = {"id": "windows-paths", "topic": "windows-paths", "type": "lesson", "scope": "project:my-app",
                 "title": "Windows 路徑在指令中一律用正斜線", "body": "寫 Windows 路徑時用 C:/Users/...。",
                 "why": "反斜線要跳脫，漏掉時找不到檔案。", "applies": "在 Windows 上寫指令或 JSON",
                 "excludes": "", "source_ref": "conversation-2026-12-06", "evidence": "改成正斜線後指令成功",
                 "domains": ["engineering"], "source_kind": "agent",
                 "background": "在 Windows 上用 Git Bash 執行含路徑的指令", "basis": "observed", "purpose": "讓指令在各種殼層都找得到檔案"}
        # Decision E: the conversation's lesson applies at once; a web page's advice waits behind the external gate.
        guide = dict(entry, id="windows-quoting-guide", topic="windows-quoting", title="引號包住含空白的路徑",
                     body="含空白的路徑要用引號包起來。", source_kind="external", source_ref="public-shell-guide",
                     source_url="https://example.org/shell-guide", source_version="2026-01", license="CC0-1.0")
        batch = self.write("import.json", {"proposals": [
            {"event_id": "remember-20261206-windows-paths", "intent": "candidate", "ambiguous": False, "entry": entry},
            {"event_id": "remember-20261206-quoting-guide", "intent": "candidate", "ambiguous": False, "entry": guide}]})
        imported = self.run_cli("import", "--file", batch, scopes=scopes)
        self.assertTrue(imported["ok"], imported)
        self.assertEqual([(r["status"], r.get("gates")) for r in imported["results"]],
                         [("approved", None), ("pending", ["external"])])
        self.assertEqual([r["id"] for r in self.run_cli("search", "--json", '{"query":"windows"}', scopes=scopes)["results"]],
                         ["windows-paths"])
        # review.md: review-plan cards, decisions.json with review_digest, then review --file and push.
        cards = [c for g in self.run_cli("review-plan", scopes=scopes)["groups"] for c in g["candidates"]]
        self.assertEqual([(c["event_id"], c["gates"]) for c in cards], [("remember-20261206-quoting-guide", ["external"])])
        decisions = self.write("decisions.json", {"decisions": [
            {"event_id": cards[0]["event_id"], "decision": "approve", "digest": cards[0]["review_digest"]}]})
        self.assertTrue(self.run_cli("review", "--file", decisions, scopes=scopes)["ok"])
        self.assertEqual(self.run_cli("sync", "--file", "-", data=push)["status"], "synchronized")
        self.assertEqual(self.run_cli("health", "--json", '{"remote":true}')["remote_check"], "matching commit")
        # recall.md: the CLI fallback finds the approved entry with its commit.
        found = self.run_cli("--read-only", "search", "--json", '{"query":"windows"}', scopes=scopes)["results"]
        self.assertEqual(sorted(r["id"] for r in found), ["windows-paths", "windows-quoting-guide"])
        # status.md sections 3 and 4: the agent disables an entry, then undoes that.
        off = self.run_cli("disable", "--json", json.dumps({"event_id": "disable-20261206-windows-paths",
                                                             "id": "windows-paths", "why": "owner asked"}),
                           scopes=scopes)
        self.assertEqual(off["status"], "approved")
        self.assertEqual(self.run_cli("undo", "--json", json.dumps({"target_event": off["event_id"], "why": "back"}),
                                      scopes=scopes)["status"], "approved")
        # status.md section 5: revert-preview output saved as is, then revert.
        first = self.run_cli("--read-only", "status")["version"]
        history = subprocess.run(["git", "-C", str(self.pool), "rev-list", "--reverse", "HEAD"],
                                 capture_output=True, text=True, check=True, cwd=PRODUCT, env=ENV).stdout.split()
        preview = self.run_cli("revert-preview", "--json", json.dumps({"version": history[0]}))
        self.assertNotEqual(self.run_cli("revert", "--file", self.write("revert.json", preview))["version"], first)


if __name__ == "__main__":
    unittest.main()
