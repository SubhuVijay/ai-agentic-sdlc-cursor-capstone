import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "sdlc_run.py"


def load_run_module():
    spec = importlib.util.spec_from_file_location("sdlc_run", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sdlc_run = load_run_module()

HANDOFF = """step: 1
agent: requirements-agent
status: waiting
artifact: none
summary: Loaded HOLD-21 and asked five questions.
questions: 1. What is the pickup window?
blockers: none"""


def start_payload(agent="requirements-agent"):
    return {
        "subagent_type": agent,
        "subagent_model": "test-model",
        "parent_conversation_id": "conv-1",
        "task": "Step 1 brief",
    }


def stop_payload(transcript, agent="requirements-agent", summary=HANDOFF):
    return {
        "subagent_type": agent,
        "status": "completed",
        "summary": summary,
        "duration_ms": 65000,
        "message_count": 4,
        "tool_call_count": 3,
        "modified_files": [],
        "agent_transcript_path": str(transcript),
    }


class RunFileTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        (self.root / "docs").mkdir()
        (self.root / "docs" / "user-story.md").write_text(
            "# Story\n\n**ID:** HOLD-21\n", encoding="utf-8"
        )
        self.transcript = self.root / "transcript.jsonl"
        self.transcript.write_text("x" * 400, encoding="utf-8")

    def tearDown(self):
        self.directory.cleanup()

    def run_file(self, path):
        return json.loads(path.read_text(encoding="utf-8"))

    def test_start_creates_a_datetime_named_file_with_state_and_events(self):
        path = sdlc_run.start_run(self.root)
        self.assertRegex(path.name, r"^run-\d{8}-\d{6}\.json$")
        self.assertEqual(path.parent, self.root / "runs")
        run = self.run_file(path)
        self.assertEqual(run["state"]["status"], "active")
        self.assertEqual(run["state"]["story"], "HOLD-21")
        self.assertEqual(run["events"][0]["event"], "run_started")

    def test_missing_story_id_is_not_found(self):
        (self.root / "docs" / "user-story.md").unlink()
        run = self.run_file(sdlc_run.start_run(self.root))
        self.assertEqual(run["state"]["story"], "Not Found")

    def test_new_start_abandons_the_previous_run(self):
        first = sdlc_run.start_run(self.root)
        second = sdlc_run.start_run(self.root)
        self.assertNotEqual(first, second)
        self.assertEqual(self.run_file(first)["state"]["status"], "abandoned")
        self.assertEqual(sdlc_run.active_run(self.root), second)

    def test_agent_start_creates_a_run_when_none_is_active(self):
        path = sdlc_run.record_agent_start(self.root, start_payload())
        state = self.run_file(path)["state"]
        self.assertEqual(state["current_step"], 1)
        self.assertEqual(state["active_agent"], "requirements-agent")
        self.assertEqual(state["agents"]["requirements-agent"]["invocations"], 1)

    def test_agent_stop_records_summary_time_and_tokens(self):
        sdlc_run.record_agent_start(self.root, start_payload())
        path = sdlc_run.record_agent_stop(self.root, stop_payload(self.transcript))
        run = self.run_file(path)
        entry = run["state"]["agents"]["requirements-agent"]
        self.assertEqual(entry["status"], "waiting")
        self.assertEqual(entry["summary"], "Loaded HOLD-21 and asked five questions.")
        self.assertEqual(entry["duration_ms"], 65000)
        self.assertEqual(entry["tokens_estimated"], 100)
        self.assertEqual(run["events"][-1]["event"], "agent_stopped")
        self.assertIsNone(run["state"]["active_agent"])

    def test_resumed_agent_counts_its_transcript_once(self):
        for _ in range(2):
            sdlc_run.record_agent_start(self.root, start_payload())
            path = sdlc_run.record_agent_stop(self.root, stop_payload(self.transcript))
        entry = self.run_file(path)["state"]["agents"]["requirements-agent"]
        self.assertEqual(entry["invocations"], 2)
        self.assertEqual(entry["duration_ms"], 130000)
        self.assertEqual(entry["tokens_estimated"], 100)

    def test_missing_transcript_tokens_are_not_found(self):
        sdlc_run.record_agent_start(self.root, start_payload())
        path = sdlc_run.record_agent_stop(
            self.root, stop_payload(self.root / "missing.jsonl")
        )
        entry = self.run_file(path)["state"]["agents"]["requirements-agent"]
        self.assertEqual(entry["tokens_estimated"], "Not Found")

    def test_secrets_in_the_summary_are_redacted(self):
        leaky = HANDOFF.replace(
            "asked five questions.", "asked five questions. apiToken: ATATT3xSECRET"
        )
        sdlc_run.record_agent_start(self.root, start_payload())
        path = sdlc_run.record_agent_stop(self.root, stop_payload(self.transcript, summary=leaky))
        self.assertNotIn("ATATT3xSECRET", path.read_text(encoding="utf-8"))

    def test_approve_marks_the_step(self):
        sdlc_run.start_run(self.root)
        path = sdlc_run.approve_step(self.root, 1, "answers accepted")
        run = self.run_file(path)
        self.assertTrue(run["state"]["agents"]["requirements-agent"]["approved"])
        self.assertEqual(run["events"][-1]["event"], "step_approved")

    def test_approve_without_a_run_is_rejected(self):
        with self.assertRaises(ValueError):
            sdlc_run.approve_step(self.root, 1)

    def test_release_agent_done_completes_the_run(self):
        done = HANDOFF.replace("status: waiting", "status: done")
        sdlc_run.record_agent_start(self.root, start_payload("release-agent"))
        path = sdlc_run.record_agent_stop(
            self.root, stop_payload(self.transcript, "release-agent", done)
        )
        run = self.run_file(path)
        self.assertEqual(run["state"]["status"], "completed")
        self.assertIsNone(sdlc_run.active_run(self.root))

    def test_report_lists_each_agent_with_time_and_tokens(self):
        sdlc_run.record_agent_start(self.root, start_payload())
        path = sdlc_run.record_agent_stop(self.root, stop_payload(self.transcript))
        text = sdlc_run.report(path)
        self.assertIn("| 1 | requirements-agent | 1 | waiting | no | 1m 05s | 100 |", text)
        self.assertIn("| | Total | | | | 1m 05s | 100 | |", text)

    def test_non_sdlc_subagents_are_ignored(self):
        result = sdlc_run.handle_hook(self.root, "subagentStart", {"subagent_type": "explore"})
        self.assertEqual(result, {"permission": "allow"})
        self.assertIsNone(sdlc_run.latest_run(self.root))


class HookCliTests(unittest.TestCase):
    def run_hook(self, event, stdin, cwd):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "hook", event],
            input=stdin,
            text=True,
            capture_output=True,
            cwd=cwd,
            check=False,
        )

    def test_start_hook_always_allows(self):
        with tempfile.TemporaryDirectory() as directory:
            completed = self.run_hook("subagentStart", json.dumps(start_payload()), directory)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(json.loads(completed.stdout), {"permission": "allow"})
            self.assertEqual(len(list((Path(directory) / "runs").glob("run-*.json"))), 1)

    def test_bad_payload_still_allows(self):
        with tempfile.TemporaryDirectory() as directory:
            completed = self.run_hook("subagentStart", "{not json", directory)
        self.assertEqual(json.loads(completed.stdout), {"permission": "allow"})

    def test_stop_hook_returns_empty_object(self):
        with tempfile.TemporaryDirectory() as directory:
            completed = self.run_hook("subagentStop", json.dumps({"subagent_type": "explore"}), directory)
        self.assertEqual(json.loads(completed.stdout), {})

    def test_approve_rejects_an_unknown_step(self):
        with tempfile.TemporaryDirectory() as directory:
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), "approve", "--step", "9"],
                text=True,
                capture_output=True,
                cwd=directory,
                check=False,
            )
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("invalid choice", completed.stderr)


if __name__ == "__main__":
    unittest.main()
