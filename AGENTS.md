# Agent instructions

This repository delivers the Lane Street Library hold shelf story through an Agentic SDLC. The sample app in `src/holdshelf` already lists holds and marks them picked up. The story adds the long-waiting holds view on top of it. This chat is the orchestrator. Follow `.cursor/rules/orchestrator.mdc`, and the `agentic-sdlc` skill for the active step, and delegate that step to the matching sub-agent.

## Order

Each sub-agent writes its markdown in its own folder under `artifacts/` at the repository root. Never at the repository root itself, and never under `.cursor/`.

1. Load the story with `python scripts/load_user_story.py` (Jira, Confluence, Word, or file), read `docs/user-story.md`, clarify with the user, then write `artifacts/requirements-agent/requirements.md`.
2. Write `artifacts/architect/architecture.md` from the approved requirements.
3. Review that architecture, write `artifacts/design-reviewer/design-review.md`, and update the architecture with agreed changes.
4. Write `artifacts/planner/impl-plan.md` in dependency order, including tasks that are blocked.
5. Implement only the task the user approved. Extend `src/holdshelf`. Tests go in `tests/`.
6. Write `artifacts/code-reviewer/code-review.md` using the review checklist in the skill.
7. Run tests and check the hold shelf against the requirements. Write `artifacts/verifier/verification-report.md`.
8. When asked, update `CHANGELOG.md`, write `artifacts/release-agent/pull-request.md`, and open a pull request whose description has Summary, Changes Made, Test Evidence, Known Limitations, and Reviewer Checklist. After the user confirms the description and branch name, create a feature branch (never commit or push on `main`), commit, push it, and open the pull request against `main` with `gh pr create --base main --head <branch>`.

## Gates

- Ask clarifying questions and wait for answers before writing the requirements.
- Do not start a later step while an earlier artifact is missing.
- Do not write production code before `artifacts/planner/impl-plan.md` exists and the user names the task. Do not replace the existing list or pickup action.
- Record unknown facts as `Not Found`.
- Do not print secrets, tokens, `.env` values, `config/jira.local.json`, or credential-file contents.
- Commit, push, and open a pull request only when the user asks.

## Roles

The orchestrator sends one brief, reads the handoff, shows it to the user, and waits. A sub-agent performs that step and returns the handoff. It does not start the next step and it does not speak past the orchestrator.

| Step | Sub-agent | Artifact folder |
| --- | --- | --- |
| 1 Requirements | `requirements-agent` | `artifacts/requirements-agent/` |
| 2 Architecture | `architect` | `artifacts/architect/` |
| 3 Design review | `design-reviewer` | `artifacts/design-reviewer/` |
| 4 Implementation plan | `planner` | `artifacts/planner/` |
| 5 Implementation | `implementer` | none — code in `src/holdshelf` and `tests/` |
| 6 Code review | `code-reviewer` | `artifacts/code-reviewer/` |
| 7 Verify | `verifier` | `artifacts/verifier/` |
| 8 Pull request | `release-agent` | `artifacts/release-agent/` |
| Tracking (after each step) | `run-tracker` | none — read-only, reports from `runs/` |

The orchestrator procedure is in `.cursor/rules/orchestrator.mdc`. The index, run log, and story input are in `.cursor/skills/agentic-sdlc/SKILL.md`. Each file in `.cursor/agents/` holds its own step procedure. The shared procedures are skills in `.cursor/skills/`: `sdlc-handoff-and-rules` (handoff block and sub-agent rules), `not-found-and-secrets`, `artifact-writing`, and `run-tracker-report` (tracker block).

## Run log

Each flow run is one file, `runs/run-<YYYYMMDD-HHMMSS>.json`, with the run `state` and an `events` timeline. The `subagentStart` and `subagentStop` hooks record each sub-agent's summary, time taken, and estimated tokens through `scripts/sdlc_run.py`. After each sub-agent handoff the orchestrator delegates to `run-tracker`, which reads that run file and shows the agent's summary, time taken, and tokens. The orchestrator records approvals with `python scripts/sdlc_run.py approve --step <n>`.

## Inputs

- Story: `docs/user-story.md`, loaded by `scripts/load_user_story.py` from the source in `config/jira.local.json`
- Story source template: `config/jira.example.json`
- Prompts: `prompts/`
- Orchestrator: `.cursor/rules/orchestrator.mdc`
- Step procedures: `.cursor/skills/agentic-sdlc/SKILL.md`
- Sub-agents: `.cursor/agents/`
- Artifacts: `artifacts/`
- Run logs: `runs/`
