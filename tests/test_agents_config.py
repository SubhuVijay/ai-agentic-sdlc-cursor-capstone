import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AGENTS = ROOT / ".cursor" / "agents"
SKILLS = ROOT / ".cursor" / "skills"
SKILL = SKILLS / "agentic-sdlc" / "SKILL.md"
SKILL_DIRS = sorted(path.name for path in SKILLS.iterdir() if path.is_dir())
HOOKS = ROOT / ".cursor" / "hooks.json"
TRACKER = "run-tracker"


def load_run_module():
    spec = importlib.util.spec_from_file_location("sdlc_run", ROOT / "scripts" / "sdlc_run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sdlc_run = load_run_module()
SDLC_AGENTS = set(sdlc_run.AGENT_STEPS)


def frontmatter(path):
    match = re.match(r"^---\r?\n(.*?)\r?\n---", path.read_text(encoding="utf-8"), re.DOTALL)
    fields = {}
    for line in (match.group(1).splitlines() if match else []):
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


class AgentFileTests(unittest.TestCase):
    def test_every_agent_file_name_matches_its_frontmatter(self):
        for path in AGENTS.glob("*.md"):
            with self.subTest(agent=path.stem):
                self.assertEqual(frontmatter(path).get("name"), path.stem)
                self.assertTrue(frontmatter(path).get("description"))

    def test_agents_are_the_eight_sdlc_steps_plus_the_tracker(self):
        names = {path.stem for path in AGENTS.glob("*.md")}
        self.assertEqual(names, SDLC_AGENTS | {TRACKER})

    def test_each_agent_names_only_skills_that_exist(self):
        for path in AGENTS.glob("*.md"):
            with self.subTest(agent=path.stem):
                body = path.read_text(encoding="utf-8")
                self.assertNotIn(".cursor/artifacts", body)
                names = set(re.findall(r"`([a-z]+(?:-[a-z]+)+)`", body)) & set(SKILL_DIRS)
                self.assertTrue(names, f"{path.stem} names no skill")

    def test_each_sdlc_agent_holds_its_own_step_procedure(self):
        for agent, step in sdlc_run.AGENT_STEPS.items():
            with self.subTest(agent=agent):
                body = (AGENTS / f"{agent}.md").read_text(encoding="utf-8")
                self.assertRegex(body, rf"(?m)^## Step {step} — \S")
                self.assertIn("sdlc-handoff-and-rules", body)
                self.assertIn("not-found-and-secrets", body)

    def test_tracker_follows_its_own_skill(self):
        body = (AGENTS / f"{TRACKER}.md").read_text(encoding="utf-8")
        self.assertIn("run-tracker-report", body)
        skill = (SKILLS / "run-tracker-report" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("python scripts/sdlc_run.py report", skill)

    def test_every_skill_folder_has_a_matching_skill_file(self):
        self.assertEqual(
            set(SKILL_DIRS),
            {
                "agentic-sdlc",
                "sdlc-handoff-and-rules",
                "not-found-and-secrets",
                "artifact-writing",
                "run-tracker-report",
            },
        )
        for name in SKILL_DIRS:
            with self.subTest(skill=name):
                path = SKILLS / name / "SKILL.md"
                self.assertEqual(frontmatter(path).get("name"), name)
                self.assertTrue(frontmatter(path).get("description"))

    def test_handoff_block_lives_in_one_skill_only(self):
        for name in SKILL_DIRS:
            body = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            with self.subTest(skill=name):
                has_block = "status: waiting | done | blocked" in body
                self.assertEqual(has_block, name == "sdlc-handoff-and-rules")


class OrchestratorRuleTests(unittest.TestCase):
    RULE = ROOT / ".cursor" / "rules" / "orchestrator.mdc"

    def test_orchestrator_rule_is_always_on(self):
        self.assertEqual(frontmatter(self.RULE).get("alwaysApply"), "true")

    def test_orchestrator_rule_covers_delegation_tracker_and_approval(self):
        body = self.RULE.read_text(encoding="utf-8")
        self.assertIn("Task tool", body)
        self.assertIn(TRACKER, body)
        self.assertIn("scripts/sdlc_run.py approve", body)
        self.assertIn("artifacts/", body)
        self.assertNotIn(".cursor/artifacts", body)

    def test_orchestrator_rule_names_only_real_agents(self):
        body = self.RULE.read_text(encoding="utf-8")
        for name in re.findall(r"`(run-tracker|[a-z]+-agent|architect|planner)`", body):
            self.assertTrue((AGENTS / f"{name}.md").is_file(), name)

    def test_skill_points_at_the_rule_without_repeating_it(self):
        skill = SKILL.read_text(encoding="utf-8")
        self.assertIn(".cursor/rules/orchestrator.mdc", skill)
        self.assertNotIn("Task tool", skill)

    def test_agents_md_points_at_the_rule(self):
        self.assertIn(".cursor/rules/orchestrator.mdc", (ROOT / "AGENTS.md").read_text(encoding="utf-8"))


class HookMatcherTests(unittest.TestCase):
    def setUp(self):
        self.hooks = json.loads(HOOKS.read_text(encoding="utf-8"))["hooks"]

    def test_run_log_hooks_match_every_sdlc_agent_but_not_the_tracker(self):
        for event in ("subagentStart", "subagentStop"):
            matcher = self.hooks[event][0]["matcher"]
            for agent in SDLC_AGENTS:
                with self.subTest(event=event, agent=agent):
                    self.assertIsNotNone(re.search(matcher, agent))
            self.assertIsNone(re.search(matcher, TRACKER))
            self.assertIsNone(re.search(matcher, "explore"))

    def test_hook_commands_point_at_files_that_exist(self):
        for event, entries in self.hooks.items():
            for entry in entries:
                for token in entry["command"].split():
                    if token.endswith(".py"):
                        with self.subTest(event=event, script=token):
                            self.assertTrue((ROOT / token).is_file())


class TrackerLeavesRunLogAloneTests(unittest.TestCase):
    def test_tracker_start_and_stop_write_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            payload = {"subagent_type": TRACKER, "summary": "tracker block"}
            self.assertEqual(
                sdlc_run.handle_hook(root, "subagentStart", payload), {"permission": "allow"}
            )
            self.assertEqual(sdlc_run.handle_hook(root, "subagentStop", payload), {})
            self.assertIsNone(sdlc_run.latest_run(root))

    def test_tracker_does_not_change_an_existing_run(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = sdlc_run.start_run(root, "HOLD-21")
            before = path.read_text(encoding="utf-8")
            sdlc_run.handle_hook(root, "subagentStart", {"subagent_type": TRACKER})
            sdlc_run.handle_hook(root, "subagentStop", {"subagent_type": TRACKER})
            self.assertEqual(path.read_text(encoding="utf-8"), before)


if __name__ == "__main__":
    unittest.main()
