#!/usr/bin/env python3
"""sessionStart hook: report which Agentic SDLC artifacts exist and the active run."""

import importlib.util
import json
import sys
from pathlib import Path

GATES = (
    ("artifacts/requirements-agent/requirements.md", "Step 1 — Requirements"),
    ("artifacts/architect/architecture.md", "Step 2 — Architecture"),
    ("artifacts/design-reviewer/design-review.md", "Step 3 — Design review"),
    ("artifacts/planner/impl-plan.md", "Step 4 — Implementation plan"),
)
RUN_LOG_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "sdlc_run.py"


def load_run_log():
    spec = importlib.util.spec_from_file_location("sdlc_run", RUN_LOG_SCRIPT)
    if spec is None or spec.loader is None:
        raise ImportError(RUN_LOG_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_status(root: Path) -> str:
    try:
        run_log = load_run_log()
        path = run_log.active_run(root)
        if path is None:
            return (
                "Run log: no active run. The first SDLC sub-agent creates "
                "runs/run-<YYYYMMDD-HHMMSS>.json."
            )
        state = run_log.load_run(path)["state"]
    except Exception:
        return "Run log: Not Found (python scripts/sdlc_run.py report)."
    step = state.get("current_step") or "none yet"
    return f"Run log: runs/{path.name} is active, current step {step}."


def gate_report(root: Path) -> str:
    lines = ["Agentic SDLC gate status:"]
    next_step = None
    for filename, label in GATES:
        present = (root / filename).is_file()
        state = "present" if present else "missing"
        lines.append(f"- {label}: {state} ({filename})")
        if not present and next_step is None:
            next_step = label
    if next_step is None:
        lines.append(
            "Planning gates are present. Continue from the approved task in "
            "artifacts/planner/impl-plan.md, then code review, "
            "verification, and the pull request."
        )
    else:
        lines.append(
            f"Next gate: {next_step}. Wait for human approval before advancing."
        )
    story = root / "docs" / "user-story.md"
    story_state = "present" if story.is_file() else "missing"
    lines.append(f"Story input: {story_state} (docs/user-story.md).")
    lines.append(
        "Story loader: python scripts/load_user_story.py "
        "(Jira, Confluence, Word, or file, set in config/jira.local.json)."
    )
    lines.append("Artifacts: artifacts/<sub-agent>/ at the repository root.")
    lines.append(run_status(root))
    lines.append("Step procedures: .cursor/skills/agentic-sdlc/SKILL.md.")
    lines.append(
        "Orchestrator: the parent agent delegates one step, then waits for approval "
        "(.cursor/rules/orchestrator.mdc)."
    )
    lines.append("Sub-agents: .cursor/agents/.")
    return "\n".join(lines)


def main() -> None:
    sys.stdin.read()
    report = gate_report(Path.cwd())
    json.dump({"additional_context": report}, sys.stdout)
    sys.stdout.write("\n")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        json.dump({}, sys.stdout)
        sys.stdout.write("\n")
