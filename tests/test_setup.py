"""2026-12-08 one-approval install (neuron_hands/setup.py, install.py, agent-skills/neuron-hands-install). Everything runs in temporary
folders with a fake Claude app (LOCALAPPDATA/Claude-Data), NEURON_HANDS_HOME, CLAUDE_CONFIG_DIR and a synthetic transcript;
nothing touches the real ~/.claude or ~/.neuron-hands, and no runtime is installed."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from neuron_hands import approval, cli, repository, setup

PRODUCT = Path(__file__).resolve().parents[1]
SESSION = "5b1c2d3e-4f50-4a61-8b72-9c8d7e6f5a40"
SECRET = "test-token-value-never-shown-123"
DROP = ("CLAUDECODE", "CLAUDE_PROJECT_DIR", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CONFIG_DIR", "NEURON_HANDS_HOME",
        "GithubSelfToken", "CLAUDE_CODE_ENTRYPOINT")


def stamp(at):
    return datetime.fromtimestamp(at, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def blob_id(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


class Sandbox(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.home = self.base / "home"
        self.home.mkdir()
        self.claude = self.base / "claude"
        self.root = self.base / "neuron-hands-home"
        self.local = self.base / "local"
        for version, build in (("2.1.200", "a"), ("2.1.309", "b")):
            exe = self.local / "Claude-Data" / "claude_x1" / "claude-code" / version / build / "claude.exe"
            exe.parent.mkdir(parents=True)
            exe.write_bytes(b"fake")
        self.project = self.base / "work" / "my-app"
        self.project.mkdir(parents=True)
        env = {k: v for k, v in os.environ.items() if k not in DROP}
        env.update(USERPROFILE=str(self.home), HOME=str(self.home), NEURON_HANDS_HOME=str(self.root),
                   CLAUDE_CONFIG_DIR=str(self.claude), LOCALAPPDATA=str(self.local),
                   CLAUDE_CODE_SESSION_ID=SESSION)
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        folder = self.claude / "projects" / "C--work-my-app"
        folder.mkdir(parents=True)
        self.transcript = folder / f"{SESSION}.jsonl"
        self.transcript.write_text("", encoding="utf-8")

    def say(self, text, at):
        record = {"type": "user", "sessionId": SESSION, "promptId": f"p-{at}", "uuid": f"u-{at}",
                  "timestamp": stamp(at), "origin": {"kind": "human"}, "turnOrigin": "human",
                  "isSidechain": False, "userType": "external", "entrypoint": "claude-desktop",
                  "message": {"role": "user", "content": text}}
        with open(self.transcript, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")

    def opts(self, **extra):
        return {"pool": str(self.base / "pool"), "remote": None, "branch": "main", "token_env": "GithubSelfToken",
                "project": [f"{self.project.as_posix()}=project:my-app"], **extra}


class PieceTest(Sandbox):
    def test_prompt_and_settings_match_the_scheduled_distill_doc(self):
        doc = (PRODUCT / "docs" / "scheduled-distill.md").read_text(encoding="utf-8")
        prompt = re.search(r"排程任務的提示（原文照貼）：\n\n```text\n(.*?)\n```", doc, re.S).group(1)
        self.assertEqual(setup.PROMPT, prompt)
        block = re.search(r"### 權限.*?```json\n(.*?)\n```", doc, re.S).group(1)
        python, hooks_json = "C:/Users/me/.neuron-hands/runtime/Scripts/python.exe", "C:/Users/me/.neuron-hands/claude-code/hooks.json"
        want = json.loads(block.replace("<python>", python).replace("<hooks.json>", hooks_json))
        self.assertEqual(json.loads(setup.scheduled_settings(python, hooks_json)), want)
        filled = setup.task_prompt(python, hooks_json)
        self.assertIn(f"'{python}' -I -m neuron_hands --config '{hooks_json}' distill-next", filled)
        self.assertNotIn("<python>", filled)

    def test_projects(self):
        rows = setup.projects([f"{self.project.as_posix()}=project:my-app", f"{self.base.as_posix()}/work=work"])
        self.assertEqual([r["scope"] for r in rows], ["project:my-app", "project:work"])
        self.assertEqual(rows[0]["root"], str(self.project.resolve()))
        for bad in ("no-equals-sign", f"{self.project.as_posix()}=project:My App",
                    f"{(self.base / 'missing').as_posix()}=project:x", "relative/path=project:x"):
            with self.assertRaises(ValueError, msg=bad):
                setup.projects([bad])
        with self.assertRaisesRegex(ValueError, "重複"):
            setup.projects([f"{self.project.as_posix()}=project:a", f"{self.base.as_posix()}/work=project:a"])

    def test_pool_modes_and_token_only_as_a_bool(self):
        new = self.base / "new-pool"
        self.assertEqual(setup.pool_plan(new)["mode"], "init")
        remote = "https://github.com/example/pool.git"
        with self.assertRaises(ValueError) as caught:
            setup.pool_plan(new, remote, env={})
        self.assertIn("編輯您帳戶的環境變數", str(caught.exception))
        row = setup.pool_plan(new, remote, env={"GithubSelfToken": SECRET})
        self.assertEqual((row["mode"], row["token_env"], row["token_env_set"]), ("connect", "GithubSelfToken", True))
        self.assertNotIn(SECRET, json.dumps(row))
        with self.assertRaisesRegex(ValueError, "token_env"):
            setup.pool_plan(new, remote, token_env="ghp_" + "a" * 36, env={})
        # An existing healthy pool is reused whatever --remote says; a folder holding something else is refused.
        repository.dispatch("init", self.base / "pool", setup.OWNER, {})
        self.assertEqual(setup.pool_plan(self.base / "pool", remote)["mode"], "reuse")
        other = self.base / "other"
        other.mkdir()
        (other / "x.txt").write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "不是 Agents Neuron Hands 記憶庫"):
            setup.pool_plan(other)

    def test_newest_bundled_claude(self):
        exe, version = setup.claude_exe({"LOCALAPPDATA": str(self.local), "PATH": ""})
        self.assertEqual(version, "2.1.309")
        self.assertTrue(exe.endswith("claude.exe"))
        with self.assertRaisesRegex(ValueError, "找不到 Claude Code"):
            setup.claude_exe({"LOCALAPPDATA": str(self.base / "empty"), "PATH": ""})

    def test_skill_copy_backs_up_and_is_idempotent(self):
        skills = {"neuron-hands-memory": {"SKILL.md": b"# memory\n", "sync.md": b"sync\n"},
                  "neuron-hands-install": {"SKILL.md": b"# install\n"}}
        product = self.base / "product"
        items = []
        for name, files in skills.items():
            source = product / setup.SKILLS / name
            source.mkdir(parents=True)
            for rel, data in files.items():
                (source / rel).write_bytes(data)
            items.append({"name": name, "source": f"{setup.SKILLS}/{name}",
                          "target": str(self.claude / "skills" / name),
                          "files": {rel: blob_id(data) for rel, data in files.items()}})
        memory = self.claude / "skills" / "neuron-hands-memory"
        memory.mkdir(parents=True)
        (memory / "SKILL.md").write_bytes(b"old\n")
        plan = {"runtime": {"product": str(product)},
                "skill": {"items": items, "backup": str(self.root / "install" / "backups")}}
        self.assertEqual(setup.skill_status(memory, items[0]["files"]), "upgrade")
        self.assertEqual(setup.skill_status(self.claude / "skills" / "neuron-hands-install", items[1]["files"]), "ready")
        status, reason = setup._skill(plan, setup.OWNER)
        self.assertEqual(status, setup.OK, reason)
        self.assertIn("neuron-hands-memory", reason)
        self.assertIn("neuron-hands-install", reason)
        self.assertEqual((memory / "sync.md").read_bytes(), b"sync\n")
        self.assertEqual((self.claude / "skills" / "neuron-hands-install" / "SKILL.md").read_bytes(), b"# install\n")
        backups = list((self.root / "install" / "backups").iterdir())
        self.assertEqual(len(backups), 1)
        self.assertTrue(backups[0].name.startswith("neuron-hands-memory-"))
        self.assertEqual((backups[0] / "SKILL.md").read_bytes(), b"old\n")
        again = setup._skill(plan, setup.OWNER)[1]
        self.assertEqual(again.count("已是最新"), 2, again)

    def test_skills_are_also_copied_for_other_agent_tools(self):
        # Decision F: ~/.agents/skills/<name> gets the same files, backed up like the .claude copy.
        product = self.base / "product"
        source = product / setup.SKILLS / "neuron-hands-memory"
        source.mkdir(parents=True)
        (source / "SKILL.md").write_bytes(b"# memory\n")
        files = {"SKILL.md": blob_id(b"# memory\n")}
        claude, agents = self.claude / "skills" / "neuron-hands-memory", self.home / ".agents" / "skills" / "neuron-hands-memory"
        agents.mkdir(parents=True)
        (agents / "SKILL.md").write_bytes(b"older\n")
        items = [{"name": "neuron-hands-memory", "tool": tool, "source": f"{setup.SKILLS}/neuron-hands-memory",
                  "target": str(target), "files": files} for tool, target in (("claude", claude), ("agents", agents))]
        plan = {"runtime": {"product": str(product)},
                "skill": {"items": items, "backup": str(self.root / "install" / "backups")}}
        status, reason = setup._skill(plan, setup.OWNER)
        self.assertEqual(status, setup.OK, reason)
        for target in (claude, agents):
            self.assertEqual((target / "SKILL.md").read_bytes(), b"# memory\n")
        [backup] = (self.root / "install" / "backups").iterdir()
        self.assertTrue(backup.name.startswith("agents-neuron-hands-memory-"))
        self.assertEqual((backup / "SKILL.md").read_bytes(), b"older\n")
        self.assertEqual(setup._skill(plan, setup.OWNER)[1].count("已是最新"), 2)

    def test_skill_copy_checks_every_file_before_writing(self):
        product = self.base / "product"
        good = product / setup.SKILLS / "neuron-hands-memory"
        good.mkdir(parents=True)
        (good / "SKILL.md").write_bytes(b"# memory\n")
        bad = product / setup.SKILLS / "neuron-hands-install"
        bad.mkdir(parents=True)
        (bad / "SKILL.md").write_bytes(b"changed\n")
        items = [{"name": "neuron-hands-memory", "source": f"{setup.SKILLS}/neuron-hands-memory",
                  "target": str(self.claude / "skills" / "neuron-hands-memory"), "files": {"SKILL.md": blob_id(b"# memory\n")}},
                 {"name": "neuron-hands-install", "source": f"{setup.SKILLS}/neuron-hands-install",
                  "target": str(self.claude / "skills" / "neuron-hands-install"), "files": {"SKILL.md": blob_id(b"# install\n")}}]
        plan = {"runtime": {"product": str(product)},
                "skill": {"items": items, "backup": str(self.root / "install" / "backups")}}
        with self.assertRaisesRegex(ValueError, "neuron-hands-install/SKILL.md"):
            setup._skill(plan, setup.OWNER)
        self.assertFalse((self.claude / "skills" / "neuron-hands-memory").exists())

    def test_installable_skills_skip_drafts(self):
        commit = repository.git(PRODUCT, "rev-parse", "HEAD")
        names = setup.skill_names(PRODUCT, commit)
        self.assertIn("neuron-hands-memory", names)
        self.assertIn("neuron-hands-install", names)
        self.assertFalse([n for n in names if n.startswith("_")], names)

    def test_scheduled_folder_and_capture(self):
        python = (self.root / "runtime" / "Scripts" / "python.exe").as_posix()
        hooks_json = self.root / "claude-code" / "hooks.json"
        payload = setup.scheduled_settings(python, hooks_json)
        folder = self.root / "scheduled"
        plan = {"runtime": {"interpreter": python}, "hooks_config": str(hooks_json),
                "skill": {"backup": str(self.root / "install" / "backups")},
                "scheduled": {"folder": str(folder), "settings": str(folder / ".claude" / "settings.json"),
                              "sha256": hashlib.sha256(payload).hexdigest()}}
        self.assertEqual(setup._scheduled(plan, setup.OWNER)[0], setup.OK)
        self.assertEqual((folder / ".claude" / "settings.json").read_bytes(), payload)
        self.assertIn("已設定好", setup._scheduled(plan, setup.OWNER)[1])
        hooks_json.parent.mkdir(parents=True)
        hooks_json.write_text(json.dumps({"mode": "probe", "allowlist": [], "distiller": {"mode": "scheduled"}}),
                              encoding="utf-8")
        self.assertIn("改成開始擷取", setup._capture(plan, setup.OWNER)[1])
        saved = json.loads(hooks_json.read_text(encoding="utf-8"))
        self.assertEqual((saved["mode"], saved["distiller"]), ("capture", {"mode": "scheduled"}))
        self.assertIn("已經是", setup._capture(plan, setup.OWNER)[1])

    def test_child_runs_only_for_a_claimed_request(self):
        plan = {"v": 1, "kind": setup.KIND, "x": 1}
        self.assertFalse(setup._claimed(plan))
        used = self.root / "hooks" / "owner-approvals" / "used"
        used.mkdir(parents=True)
        (used / "KMNP.json").write_text(json.dumps({"action": "install", "args": plan, "at": time.time()}),
                                        encoding="utf-8")
        self.assertTrue(setup._claimed(plan))
        self.assertFalse(setup._claimed(dict(plan, x=2)))
        (used / "KMNP.json").write_text(json.dumps({"action": "install", "args": plan, "at": time.time() - 7200}),
                                        encoding="utf-8")
        self.assertFalse(setup._claimed(plan))

    def test_install_is_an_approvable_guarded_action(self):
        self.assertIn("install", approval.APPROVABLE)
        self.assertIn("install", cli.ACTIONS)
        self.assertIn("install", cli.REPOLESS)
        self.assertNotIn("install", cli.UNGUARDED)
        self.assertIn("docs/install.md#one-step-install", cli.HELP["install"])


class FlowTest(Sandbox):
    def fakes(self, adapter=(setup.OK, "已接上")):
        calls = []

        def step(name, result):
            def run(plan, context):
                calls.append((name, context.get("channel")))
                return result
            return run

        runners = {"runtime": step("runtime", (setup.OK, "ok")), "pool": step("pool", (setup.OK, "ok")),
                   "sync": step("sync", (setup.SKIPPED, "沒有遠端")), "capture": step("capture", (setup.OK, "ok")),
                   "skill": step("skill", (setup.OK, "ok")), "scheduled": step("scheduled", (setup.OK, "ok"))}
        return calls, runners, (lambda plan: (calls.append(("adapter", None)), adapter)[1])

    def test_plan_needs_a_project_on_a_new_computer(self):
        with self.assertRaisesRegex(ValueError, "專案資料夾"):
            setup.make_plan(self.opts(project=None))

    def test_plan_then_one_approval_runs_every_step(self):
        result = setup.plan_command(self.opts())
        plan = json.loads(Path(result["plan_file"]).read_text(encoding="utf-8"))
        self.assertTrue(Path(result["plan_file"]).is_relative_to(self.root / "install"))
        self.assertEqual((plan["mode"], plan["pool"]["mode"]), ("install", "init"))
        self.assertEqual(plan["adapter"]["code_version"], "2.1.309")
        self.assertNotIn("mcp_scope", plan["adapter"])  # decision F: no MCP registration
        self.assertEqual(plan["adapter"]["distill_mode"], "scheduled")
        self.assertEqual(plan["adapter"]["allowlist"], [{"root": str(self.project.resolve()), "scope": "project:my-app"}])
        items = {item["name"]: item for item in plan["skill"]["items"] if item["tool"] == "claude"}
        self.assertLessEqual({"neuron-hands-memory", "neuron-hands-install"}, set(items))
        self.assertFalse([name for name in items if name.startswith("_")])
        for name, item in items.items():
            self.assertEqual(Path(item["target"]), self.claude / "skills" / name)
            self.assertEqual(item["source"], f"agent-skills/{name}")
            self.assertIn("SKILL.md", item["files"])
            self.assertEqual(item["status"], "ready")
        # Decision F: every skill is also copied for other agent tools to %USERPROFILE%/.agents/skills.
        agents = {item["name"]: item for item in plan["skill"]["items"] if item["tool"] == "agents"}
        self.assertEqual(set(agents), set(items))
        for name, item in agents.items():
            self.assertEqual(Path(item["target"]), self.home / ".agents" / "skills" / name)
            self.assertEqual(item["files"], items[name]["files"])
        described = setup.describe(plan)
        self.assertIn("skill neuron-hands-memory", described)
        self.assertIn("skill neuron-hands-install", described)
        self.assertIn(str(self.home / ".agents" / "skills" / "neuron-hands-memory"), described)
        self.assertEqual(Path(plan["scheduled"]["folder"]), self.root / "scheduled")
        self.assertEqual(result["owner_types"], f"同意 {result['code']}")
        self.assertIn(str(self.base / "pool"), result["tell_owner"])
        self.assertTrue(result["tell_owner"].endswith("分鐘內有效）"))
        self.assertIn("distill-next", result["scheduled_task"]["prompt"])
        # Nothing was installed by planning.
        self.assertFalse((self.root / "runtime").exists())
        self.assertFalse((self.base / "pool").exists())
        # owner-run refuses until the owner's own latest message is 同意 CODE, then runs every step once.
        calls, runners, adapter = self.fakes()
        with mock.patch.dict(setup.RUNNERS, runners), mock.patch.object(setup, "spawn_adapter", adapter):
            with self.assertRaisesRegex(ValueError, "同意"):
                approval.run({"code": result["code"]}, now=time.time() + 2)
            self.say(f"同意 {result['code']}", time.time() + 1)
            done = approval.run({"code": result["code"]}, now=time.time() + 2)
            self.assertTrue(done["ok"], done)
            self.assertEqual([name for name, _ in calls],
                             ["runtime", "skill", "pool", "sync", "adapter", "capture", "scheduled"])
            self.assertEqual(calls[0][1], "owner-prompt")
            steps = done["result"]["steps"]
            self.assertEqual([s["name"] for s in steps], [name for _, name in setup.STEPS])
            self.assertEqual(steps[3]["status"], setup.SKIPPED)  # sync: no remote
            self.assertIn("| 執行環境 | 正常 |", done["result"]["table"])
            with self.assertRaisesRegex(ValueError, "already used"):
                approval.run({"code": result["code"]}, now=time.time() + 3)

    def test_run_stops_at_the_first_failure(self):
        plan = json.loads(Path(setup.plan_command(self.opts())["plan_file"]).read_text(encoding="utf-8"))
        calls, runners, adapter = self.fakes(adapter=(setup.FAILED, "settings.json 有本機修改"))
        with mock.patch.dict(setup.RUNNERS, runners):
            done = setup.execute(plan, adapter=lambda p, c: adapter(p))
        self.assertFalse(done["ok"])
        self.assertEqual([s["status"] for s in done["steps"]],
                         [setup.OK, setup.OK, setup.OK, setup.SKIPPED, setup.FAILED, setup.SKIPPED, setup.SKIPPED])
        self.assertEqual(done["steps"][5]["reason"], "前一步失敗，沒有執行")
        self.assertNotIn("capture", [name for name, _ in calls])
        self.assertNotIn("scheduled_task", done)

    def test_second_computer_plan_names_the_token_variable_only(self):
        os.environ["GithubSelfToken"] = SECRET
        result = setup.plan_command(self.opts(remote="https://github.com/example/agents-neuron-hands-memory.git"))
        text = Path(result["plan_file"]).read_text(encoding="utf-8")
        self.assertNotIn(SECRET, text)
        self.assertNotIn(SECRET, json.dumps(result, ensure_ascii=False))
        self.assertIn("GithubSelfToken", result["tell_owner"])
        self.assertTrue(result["checks"]["token_env_set"])
        self.assertEqual(json.loads(text)["pool"]["mode"], "connect")

    def test_update_reuses_the_installed_allowlist_and_pool(self):
        repository.dispatch("init", self.base / "pool", setup.OWNER, {})
        hooks_json = self.root / "claude-code" / "hooks.json"
        hooks_json.parent.mkdir(parents=True)
        allowlist = [{"root": str(self.project.resolve()), "scope": "project:my-app"}]
        hooks_json.write_text(json.dumps({"mode": "capture", "repo": str(self.base / "pool"),
                                          "allowlist": allowlist}), encoding="utf-8")
        plan = setup.make_plan(self.opts(pool=None, project=None))
        self.assertEqual((plan["mode"], plan["pool"]["mode"]), ("update", "reuse"))
        self.assertEqual(plan["adapter"]["allowlist"], allowlist)
        self.assertIn("更新 Agents Neuron Hands", setup.describe(plan))

    def test_install_py_prints_the_reason_in_chinese(self):
        run = subprocess.run([sys.executable, str(PRODUCT / "install.py"), "plan", "--pool",
                              str(self.base / "pool")], cwd=PRODUCT, env=dict(os.environ), capture_output=True,
                             timeout=120)
        self.assertEqual(run.returncode, 1, run.stderr)
        out = run.stdout.decode("utf-8")
        self.assertTrue(out.startswith("沒有辦法規劃："), out)
        self.assertIn("專案資料夾", out)


class GuideTest(unittest.TestCase):
    def test_install_agent_guide(self):
        guide = PRODUCT / "agent-skills" / "neuron-hands-install" / "SKILL.md"
        text = guide.read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 80)  # frontmatter included
        for needed in ("install.py plan", "install.py run --code", "同意", "GithubSelfToken", "編輯您帳戶的環境變數",
                       "Agents Neuron Hands 排程提煉", "hook-status", "transcript cannot be found", "neuron-hands-memory",
                       "neuron-hands-install", "_drafts"):
            self.assertIn(needed, text)
        self.assertNotIn("env -u CLAUDECODE ", text.replace("`env -u CLAUDECODE`", ""))
        # The owner's one-line prompt still names INSTALL-AGENT.md, which points the agent to the skill.
        pointer = (PRODUCT / "INSTALL-AGENT.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(pointer.splitlines()), 5)
        self.assertIn("agent-skills/neuron-hands-install/SKILL.md", pointer)
        prompt = "幫我安裝 Agents Neuron Hands：clone https://github.com/jaylooloomi/agents-neuron-hands 到 D:\\agents-neuron-hands，照裡面的 INSTALL-AGENT.md 做。"
        self.assertIn(prompt, text)
        for doc in ("README.md", "docs/install.md"):
            self.assertIn(prompt, (PRODUCT / doc).read_text(encoding="utf-8"), doc)


if __name__ == "__main__":
    unittest.main()
