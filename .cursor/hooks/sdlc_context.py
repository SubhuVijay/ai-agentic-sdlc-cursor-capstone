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
SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
RUN_LOG_SCRIPT = SCRIPTS / "sdlc_run.py"
ANALYZER_SCRIPT = SCRIPTS / "codebase_analyzer.py"
ANALYZER_FINDINGS_SHOWN = 5


def load_script(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_run_log():
    return load_script("sdlc_run", RUN_LOG_SCRIPT)


def analyzer_status(root: Path) -> str:
    """Facts from the deterministic analyzer. No LLM and no network call is made."""
    try:
        report = load_script("codebase_analyzer", ANALYZER_SCRIPT).analyze(root)
    except Exception:
        return "Codebase facts: Not Found (python scripts/codebase_analyzer.py)."
    summary = report["summary"]
    counts = summary["findings"]
    lines = [
        "Codebase facts (deterministic analyzer, no LLM): "
        f"{summary['files']} files, {summary['python_functions']} Python functions, "
        f"{summary['tests']} test functions, "
        f"findings {counts['error']} error / {counts['warning']} warning / {counts['info']} info, "
        f"fingerprint {report['fingerprint'][:12]}."
    ]
    routes = [f"{r['method']} {r['path']}" for r in report["routes"]]
    lines.append("Routes in code: " + (", ".join(routes) if routes else "Not Found") + ".")
    errors = [f for f in report["findings"] if f["severity"] == "error"]
    for finding in errors[:ANALYZER_FINDINGS_SHOWN]:
        lines.append(f"Analyzer error {finding['rule']}: {finding['file']}:{finding['line']}.")
    lines.append("Full report: python scripts/codebase_analyzer.py (or --format json).")
    return "\n".join(lines)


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
    lines.append(analyzer_status(root))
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
