import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from hook_loader import ROOT, load_hook

sdlc_context = load_hook("sdlc_context")


class GateReportTests(unittest.TestCase):
    def test_missing_gates_point_at_requirements(self):
        with tempfile.TemporaryDirectory() as directory:
            report = sdlc_context.gate_report(Path(directory))
        self.assertIn("Step 1 — Requirements: missing", report)
        self.assertIn("Next gate: Step 1 — Requirements", report)
        self.assertIn("docs/user-story.md", report)
        self.assertIn("Orchestrator:", report)
        self.assertIn(".cursor/rules/orchestrator.mdc", report)
        self.assertIn(".cursor/agents/", report)
        self.assertIn("scripts/load_user_story.py", report)
        self.assertIn("artifacts/<sub-agent>/", report)
        self.assertIn("Run log: no active run", report)

    def test_root_level_artifact_does_not_pass_the_gate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "requirements.md").write_text("# Requirements\n", encoding="utf-8")
            report = sdlc_context.gate_report(root)
        self.assertIn("Step 1 — Requirements: missing", report)

    def test_artifact_under_dot_cursor_does_not_pass_the_gate(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            legacy = root / ".cursor/artifacts/requirements-agent/requirements.md"
            legacy.parent.mkdir(parents=True)
            legacy.write_text("# Requirements\n", encoding="utf-8")
            report = sdlc_context.gate_report(root)
        self.assertIn("Step 1 — Requirements: missing", report)

    def test_next_gate_is_the_first_missing_artifact(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            requirements = root / "artifacts/requirements-agent/requirements.md"
            requirements.parent.mkdir(parents=True)
            requirements.write_text("# Requirements\n", encoding="utf-8")
            report = sdlc_context.gate_report(root)
        self.assertIn("Step 1 — Requirements: present", report)
        self.assertIn("Next gate: Step 2 — Architecture", report)

    def test_completed_planning_gates(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in (
                "artifacts/requirements-agent/requirements.md",
                "artifacts/architect/architecture.md",
                "artifacts/design-reviewer/design-review.md",
                "artifacts/planner/impl-plan.md",
            ):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("# done\n", encoding="utf-8")
            (root / "docs").mkdir()
            (root / "docs" / "user-story.md").write_text("# story\n", encoding="utf-8")
            report = sdlc_context.gate_report(root)
        self.assertIn("Planning gates are present", report)
        self.assertIn("Story input: present", report)

    def test_active_run_is_reported(self):
        run_log = sdlc_context.load_run_log()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = run_log.start_run(root, "HOLD-21")
            report = sdlc_context.gate_report(root)
        self.assertIn(f"Run log: runs/{path.name} is active", report)

    def test_cli_emits_additional_context(self):
        script = ROOT / ".cursor" / "hooks" / "sdlc_context.py"
        with tempfile.TemporaryDirectory() as directory:
            completed = subprocess.run(
                [sys.executable, str(script)],
                input=json.dumps({"session_id": "test", "composer_mode": "agent"}),
                text=True,
                capture_output=True,
                cwd=directory,
                check=False,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertIn("Step 1 — Requirements", payload["additional_context"])


if __name__ == "__main__":
    unittest.main()
