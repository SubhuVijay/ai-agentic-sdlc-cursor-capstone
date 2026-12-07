---
name: agentic-sdlc
description: >-
  Index for the Agentic SDLC of the Lane Street Library hold shelf. The session
  agent is the orchestrator and delegates each step to a sub-agent:
  requirements, architecture, design review, implementation planning,
  implementation, code review, verification, and pull request. Use when the
  user mentions SDLC, the orchestrator, a sub-agent, Jira, the user story,
  requirements, architecture, design review, implementation plan,
  implementation, code review, verification, changelog, run log, or a pull
  request for this hold shelf.
---

# Agentic SDLC

The index for the flow. The session agent is the orchestrator (`.cursor/rules/orchestrator.mdc`). Sub-agents perform the steps. The human approves each handoff. Commit only when the user asks.

Each step's procedure lives in its sub-agent file in `.cursor/agents/`. Procedures that several agents share live in their own skills.

## Steps

The active step is the first missing artifact, unless the user names a step.

| Step | Sub-agent | Prerequisite | Writes |
| --- | --- | --- | --- |
| 1 Requirements | `requirements-agent` | none | `artifacts/requirements-agent/requirements.md` |
| 2 Architecture | `architect` | approved requirements | `artifacts/architect/architecture.md` |
| 3 Design review | `design-reviewer` | architecture | `artifacts/design-reviewer/design-review.md` |
| 4 Implementation plan | `planner` | design review agreed, architecture updated | `artifacts/planner/impl-plan.md` |
| 5 Implementation | `implementer` | approved plan and one named task | code in `src/holdshelf` and `tests/` |
| 6 Code review | `code-reviewer` | approved tasks in the tree | `artifacts/code-reviewer/code-review.md` |
| 7 Verify | `verifier` | code review with no open blocker | `artifacts/verifier/verification-report.md` |
| 8 Pull request | `release-agent` | passing verification and the user asked | `artifacts/release-agent/pull-request.md` and `CHANGELOG.md` |

## Shared skills

| Skill | Holds | Used by |
| --- | --- | --- |
| `sdlc-handoff-and-rules` | Handoff block, sub-agent rules, artifact folder rule | Every step sub-agent |
| `not-found-and-secrets` | `Not Found` convention, input validation, secret handling | Every step sub-agent |
| `artifact-writing` | Stable IDs, assumptions section, severities, task format | `requirements-agent`, `architect`, `design-reviewer`, `planner` |
| `run-tracker-report` | Tracker procedure and tracker block | `run-tracker` |

## Run log

Every flow run is one file, `runs/run-<YYYYMMDD-HHMMSS>.json`, holding `state` (status, current step, and per-agent summary, time taken, and estimated tokens) and `events` (the timeline). `scripts/sdlc_run.py` owns the file. Nobody edits it by hand.

- The `subagentStart` and `subagentStop` hooks record each SDLC sub-agent automatically: model, brief excerpt, handoff status, summary, `duration_ms`, message and tool-call counts, modified files, and estimated tokens.
- The first SDLC sub-agent creates the run if none is active. `python scripts/sdlc_run.py start` begins a fresh run and marks the previous one `abandoned`.
- `python scripts/sdlc_run.py approve --step <n>` records the user's approval.
- `python scripts/sdlc_run.py report` prints the per-agent table. Show it when the user asks for time or token usage.
- The run closes as `completed` when `release-agent` returns `done`, or with `python scripts/sdlc_run.py close`.

## Story input

The story source is set in `config/jira.local.json`, copied from `config/jira.example.json`. `source` is `jira`, `confluence`, `word`, or `file`. `python scripts/load_user_story.py` writes the story to `docs/user-story.md`. With no local config, the existing `docs/user-story.md` is used. Never open or print `config/jira.local.json`. The script reads it.

Prompt library: `prompts/`.
