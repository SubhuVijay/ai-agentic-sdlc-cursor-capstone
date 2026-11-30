#!/usr/bin/env python3
"""Record each Agentic SDLC run as one timestamped state-and-events file.

Each run is ``runs/run-<YYYYMMDD-HHMMSS>.json`` with two parts:

- ``state``: run status, current step, and per-agent summary, time taken,
  and estimated token usage.
- ``events``: an append-only timeline (run started, agent started, agent
  stopped, step approved, run closed).

Hooks call ``python scripts/sdlc_run.py hook subagentStart`` and
``python scripts/sdlc_run.py hook subagentStop``. The orchestrator calls
``start``, ``approve``, ``close``, and ``report``.

Cursor hooks expose ``duration_ms`` but no token counts, so tokens are
estimated from the sub-agent transcript size.
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

RUNS_DIR = "runs"
STORY_PATH = Path("docs") / "user-story.md"
NOT_FOUND = "Not Found"
CHARS_PER_TOKEN = 4
TOKEN_METHOD = "estimated: sub-agent transcript characters / 4"
TASK_EXCERPT = 300
SUMMARY_EXCERPT = 2000

AGENT_STEPS = {
    "requirements-agent": 1,
    "architect": 2,
    "design-reviewer": 3,
    "planner": 4,
    "implementer": 5,
    "code-reviewer": 6,
    "verifier": 7,
    "release-agent": 8,
}
STEP_AGENTS = {step: agent for agent, step in AGENT_STEPS.items()}

SECRET_PATTERNS = (
    (re.compile(r"ATATT[0-9A-Za-z_\-=]+"), "[redacted]"),
    (re.compile(r"(?i)\bbearer\s+[0-9A-Za-z._\-]+"), "Bearer [redacted]"),
    (
        re.compile(r"(?i)\b(api[_-]?token|password|secret)(\"?\s*[:=]\s*)\S+"),
        r"\1\2[redacted]",
    ),
)
HANDOFF_LINE = re.compile(
    r"^\s*(step|agent|status|artifact|summary|questions|blockers)\s*:\s*(.*)$",
    re.IGNORECASE,
)
STORY_ID = re.compile(r"\*\*ID:\*\*\s*(\S+)")


def timestamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def redact(text: str) -> str:
    for pattern, replacement in SECRET_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def excerpt(text: Optional[str], limit: int) -> str:
    if not text:
        return NOT_FOUND
    text = redact(text.strip())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def story_id(root: Path) -> str:
    try:
        match = STORY_ID.search((root / STORY_PATH).read_text(encoding="utf-8"))
    except OSError:
        return NOT_FOUND
    return match.group(1) if match else NOT_FOUND


def load_run(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_run(path: Path, run: dict) -> None:
    path.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")


def add_event(run: dict, kind: str, **details) -> None:
    run["events"].append({"at": timestamp(), "event": kind, **details})


def latest_run(root: Path) -> Optional[Path]:
    runs = sorted((root / RUNS_DIR).glob("run-*.json"), key=lambda path: path.stem)
    return runs[-1] if runs else None


def active_run(root: Path) -> Optional[Path]:
    path = latest_run(root)
    if path is None:
        return None
    try:
        status = load_run(path)["state"]["status"]
    except (OSError, ValueError, KeyError):
        return None
    return path if status == "active" else None


def new_run_path(root: Path) -> Path:
    directory = root / RUNS_DIR
    directory.mkdir(parents=True, exist_ok=True)
    stem = "run-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    path = directory / f"{stem}.json"
    suffix = 2
    while path.exists():
        path = directory / f"{stem}-{suffix:02d}.json"
        suffix += 1
    return path


def close_run(path: Path, status: str, reason: str) -> None:
    run = load_run(path)
    run["state"]["status"] = status
    run["state"]["ended_at"] = timestamp()
    run["state"]["active_agent"] = None
    add_event(run, "run_closed", status=status, reason=reason)
    save_run(path, run)


def start_run(root: Path, story: Optional[str] = None) -> Path:
    previous = active_run(root)
    if previous is not None:
        close_run(previous, "abandoned", "a new run was started")
    path = new_run_path(root)
    run = {
        "run_id": path.stem,
        "state": {
            "status": "active",
            "story": story or story_id(root),
            "started_at": timestamp(),
            "ended_at": None,
            "current_step": None,
            "active_agent": None,
            "token_method": TOKEN_METHOD,
            "agents": {},
        },
        "events": [],
    }
    add_event(run, "run_started", story=run["state"]["story"])
    save_run(path, run)
    return path


def agent_entry(state: dict, agent: str) -> dict:
    return state["agents"].setdefault(
        agent,
        {
            "step": AGENT_STEPS[agent],
            "invocations": 0,
            "status": NOT_FOUND,
            "artifact": NOT_FOUND,
            "summary": NOT_FOUND,
            "duration_ms": 0,
            "tokens_estimated": NOT_FOUND,
            "transcript_tokens": {},
            "message_count": 0,
            "tool_call_count": 0,
            "approved": False,
        },
    )


def estimate_tokens(transcript_path: Optional[str]) -> Optional[int]:
    if not transcript_path:
        return None
    try:
        characters = len(Path(transcript_path).read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    return characters // CHARS_PER_TOKEN


def parse_handoff(text: str) -> dict:
    fields = {}
    current = None
    for line in text.splitlines():
        match = HANDOFF_LINE.match(line)
        if match:
            current = match.group(1).lower()
            fields[current] = match.group(2).strip()
        elif current and line.strip() and not line.strip().startswith("```"):
            fields[current] += "\n" + line.strip()
    return fields


def as_count(value) -> int:
    return value if isinstance(value, int) and value >= 0 else 0


def record_agent_start(root: Path, payload: dict) -> Path:
    agent = payload["subagent_type"]
    path = active_run(root) or start_run(root)
    run = load_run(path)
    state = run["state"]
    entry = agent_entry(state, agent)
    entry["invocations"] += 1
    state["current_step"] = entry["step"]
    state["active_agent"] = agent
    add_event(
        run,
        "agent_started",
        agent=agent,
        step=entry["step"],
        invocation=entry["invocations"],
        model=payload.get("subagent_model") or NOT_FOUND,
        conversation_id=payload.get("parent_conversation_id") or NOT_FOUND,
        task=excerpt(payload.get("task"), TASK_EXCERPT),
    )
    save_run(path, run)
    return path


def record_agent_stop(root: Path, payload: dict) -> Path:
    agent = payload["subagent_type"]
    path = active_run(root) or start_run(root)
    run = load_run(path)
    state = run["state"]
    entry = agent_entry(state, agent)
    output = redact(payload.get("summary") or "")
    handoff = parse_handoff(output)
    duration = as_count(payload.get("duration_ms"))
    tokens = estimate_tokens(payload.get("agent_transcript_path"))

    entry["status"] = handoff.get("status") or payload.get("status") or NOT_FOUND
    entry["artifact"] = handoff.get("artifact") or entry["artifact"]
    entry["summary"] = excerpt(handoff.get("summary") or output, SUMMARY_EXCERPT)
    entry["duration_ms"] += duration
    entry["message_count"] += as_count(payload.get("message_count"))
    entry["tool_call_count"] += as_count(payload.get("tool_call_count"))
    if tokens is not None:
        entry["transcript_tokens"][Path(payload["agent_transcript_path"]).name] = tokens
        entry["tokens_estimated"] = sum(entry["transcript_tokens"].values())
    state["active_agent"] = None

    add_event(
        run,
        "agent_stopped",
        agent=agent,
        step=entry["step"],
        stop_status=payload.get("status") or NOT_FOUND,
        handoff_status=entry["status"],
        duration_ms=duration,
        tokens_estimated=tokens if tokens is not None else NOT_FOUND,
        message_count=as_count(payload.get("message_count")),
        tool_call_count=as_count(payload.get("tool_call_count")),
        modified_files=payload.get("modified_files") or [],
        summary=excerpt(output, SUMMARY_EXCERPT),
    )
    save_run(path, run)
    if agent == "release-agent" and entry["status"] == "done":
        close_run(path, "completed", "release-agent returned done")
    return path


def approve_step(root: Path, step: int, note: Optional[str] = None) -> Path:
    path = active_run(root)
    if path is None:
        raise ValueError("No active run. Start one with: python scripts/sdlc_run.py start")
    run = load_run(path)
    agent = STEP_AGENTS[step]
    agent_entry(run["state"], agent)["approved"] = True
    add_event(run, "step_approved", step=step, agent=agent, note=excerpt(note, TASK_EXCERPT))
    save_run(path, run)
    return path


def format_duration(milliseconds: int) -> str:
    seconds = milliseconds // 1000
    return f"{seconds // 60}m {seconds % 60:02d}s"


def report(path: Path) -> str:
    run = load_run(path)
    state = run["state"]
    lines = [
        f"# {run['run_id']}",
        "",
        f"- Story: {state['story']}",
        f"- Status: {state['status']}",
        f"- Started: {state['started_at']}",
        f"- Ended: {state['ended_at'] or 'Not ended'}",
        f"- Tokens: {state['token_method']}",
        "",
        "| Step | Agent | Runs | Handoff | Approved | Time | Tokens | Summary |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    total_ms = 0
    total_tokens = 0
    agents = sorted(state["agents"].items(), key=lambda item: item[1]["step"])
    for agent, entry in agents:
        total_ms += entry["duration_ms"]
        if isinstance(entry["tokens_estimated"], int):
            total_tokens += entry["tokens_estimated"]
        summary = entry["summary"].replace("\n", " ").replace("|", "/")
        lines.append(
            f"| {entry['step']} | {agent} | {entry['invocations']} | {entry['status']} "
            f"| {'yes' if entry['approved'] else 'no'} | {format_duration(entry['duration_ms'])} "
            f"| {entry['tokens_estimated']} | {summary} |"
        )
    lines.append(f"| | Total | | | | {format_duration(total_ms)} | {total_tokens} | |")
    return "\n".join(lines)


def handle_hook(root: Path, event: str, payload: dict) -> dict:
    is_sdlc_agent = payload.get("subagent_type") in AGENT_STEPS
    if event == "subagentStart":
        if is_sdlc_agent:
            record_agent_start(root, payload)
        return {"permission": "allow"}
    if event == "subagentStop" and is_sdlc_agent:
        record_agent_stop(root, payload)
    return {}


def run_hook(event: str) -> None:
    fallback = {"permission": "allow"} if event == "subagentStart" else {}
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        result = handle_hook(Path.cwd(), event, payload if isinstance(payload, dict) else {})
    except Exception:
        result = fallback
    json.dump(result, sys.stdout)
    sys.stdout.write("\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Agentic SDLC run log under runs/.")
    commands = parser.add_subparsers(dest="command", required=True)

    start = commands.add_parser("start", help="Start a new run file.")
    start.add_argument("--story", help="Story ID. Defaults to the ID in docs/user-story.md.")

    approve = commands.add_parser("approve", help="Record that the user approved a step.")
    approve.add_argument("--step", type=int, required=True, choices=sorted(STEP_AGENTS))
    approve.add_argument("--note", help="Short note about the approval.")

    close = commands.add_parser("close", help="Close the active run.")
    close.add_argument("--status", choices=("completed", "abandoned"), default="completed")

    show = commands.add_parser("report", help="Print the per-agent summary, time, and tokens.")
    show.add_argument("--run", help="Run file path. Defaults to the latest run.")

    hook = commands.add_parser("hook", help="Entry point for Cursor hooks.")
    hook.add_argument("event", choices=("subagentStart", "subagentStop"))
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    root = Path.cwd()
    if args.command == "hook":
        run_hook(args.event)
        return 0
    try:
        if args.command == "start":
            print(start_run(root, args.story).relative_to(root).as_posix())
        elif args.command == "approve":
            print(approve_step(root, args.step, args.note).relative_to(root).as_posix())
        elif args.command == "close":
            path = active_run(root)
            if path is None:
                raise ValueError("No active run to close.")
            close_run(path, args.status, "closed by the orchestrator")
            print(path.relative_to(root).as_posix())
        else:
            path = Path(args.run) if args.run else latest_run(root)
            if path is None or not path.is_file():
                raise ValueError("No run file found under runs/.")
            print(report(path))
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
