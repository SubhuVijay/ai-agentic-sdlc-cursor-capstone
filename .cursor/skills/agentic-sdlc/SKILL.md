---
name: agentic-sdlc
description: >-
  Drives the Agentic SDLC for the Lane Street Library hold shelf. The session
  agent is the orchestrator and delegates each step to a sub-agent:
  requirements, architecture, design review, implementation planning,
  implementation, code review, verification, and pull request. The story is
  loaded from Jira, Confluence, Word, or a local file. Use when the user
  mentions SDLC, the orchestrator, a sub-agent, Jira, the user story,
  requirements, architecture, design review, implementation plan,
  implementation, code review, verification, changelog, run log, or a pull
  request for this hold shelf.
---

# Agentic SDLC

The single skill for every sub-agent: the steps, the handoff format, the run log, and the tracker block. The session agent is the orchestrator (`.cursor/rules/orchestrator.mdc`). Sub-agents perform the steps. The human approves each handoff. Commit only when the user asks.

A sub-agent reads **Sub-agent rules** and **its own step section** only.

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

## Orchestrator

The orchestrator procedure is in `.cursor/rules/orchestrator.mdc`. Sub-agents do not need it.

## Handoff

Each sub-agent returns only this block. The run log parses it.

```text
step: <number>
agent: <sub-agent name>
status: waiting | done | blocked
artifact: <path or none>
summary: <what was done or asked>
questions: <numbered questions, or none>
blockers: <what stopped the step, or none>
```

## Run log

Every flow run is one file, `runs/run-<YYYYMMDD-HHMMSS>.json`, holding `state` (status, current step, and per-agent summary, time taken, and estimated tokens) and `events` (the timeline). `scripts/sdlc_run.py` owns the file. Nobody edits it by hand.

- The `subagentStart` and `subagentStop` hooks record each SDLC sub-agent automatically: model, brief excerpt, handoff status, summary, `duration_ms`, message and tool-call counts, modified files, and estimated tokens.
- The first SDLC sub-agent creates the run if none is active. `python scripts/sdlc_run.py start` begins a fresh run and marks the previous one `abandoned`.
- `python scripts/sdlc_run.py approve --step <n>` records the user's approval.
- `python scripts/sdlc_run.py report` prints the per-agent table. Show it when the user asks for time or token usage.
- The run closes as `completed` when `release-agent` returns `done`, or with `python scripts/sdlc_run.py close`.
- Cursor does not expose token counts to hooks. Tokens are estimated as transcript characters divided by 4. Exact usage is in the Cursor usage dashboard.

## Run tracker

The hooks capture the data. `run-tracker` reads it back so the user sees each agent's summary, time taken, and token usage next to its handoff. It is read-only and its own usage is not in the run log.

1. Run `python scripts/sdlc_run.py report`. Do not open run files, `.env`, or `config/jira.local.json`.
2. If the command reports no run file, return `tracker: Not Found`.
3. Take the row for the sub-agent named in the brief, and the Total row. If the row is missing, or a value is `Not Found`, report `Not Found`. Do not estimate or invent a value.
4. Return only this block. Do not edit any file, including `runs/`, and do not start a step.

```text
tracker: <run id, or Not Found>
agent: <sub-agent name> (step <n>)
handoff: <status>
time: <m s for this agent> | total <m s>
tokens: <estimated count, or Not Found> | total <count>
summary: <one line from the run log>
```

## Story input

The story source is set in `config/jira.local.json`, copied from `config/jira.example.json`. `source` is `jira`, `confluence`, `word`, or `file`. `python scripts/load_user_story.py` writes the story to `docs/user-story.md`. With no local config, the existing `docs/user-story.md` is used. Never open or print `config/jira.local.json`. The script reads it.

Prompt library: `prompts/`.

## Sub-agent rules

- The orchestrator is the only voice to the user. Return only the handoff.
- If the step's prerequisite is missing, write nothing and return `status: blocked`.
- Write markdown only in `artifacts/<your-sub-agent>/`. Create the folder when you first write the file. Never write step markdown at the repository root or under `.cursor/`. `CHANGELOG.md` stays at the repository root.
- Do not start a later step, do not commit, and do not launch another sub-agent.
- Record unknown facts as `Not Found`. Do not print secrets, `.env` values, tokens, `config/jira.local.json`, or credential file contents.
- Do not touch `runs/`. The hooks record your run.

## Step 1 — Requirements

1. Run `python scripts/load_user_story.py`. If the brief gives a `.docx` path, run `python scripts/load_user_story.py --word <path>`. If there is no local config, keep the story already in `docs/user-story.md`. If the script fails, return its error as a blocker. Do not guess the story.
2. Read `docs/user-story.md`.
3. If the brief has no answers to the open questions, write nothing. Return `status: waiting` with numbered questions: the open questions in the story, plus any question that would change scope, data, or failure behavior.
4. If the brief includes the answers, write `artifacts/requirements-agent/requirements.md` and return `status: done`. Include:
   - Context and goal
   - Functional requirements (`FR-1`, ...)
   - Non-functional requirements (`NFR-1`, ...)
   - Acceptance criteria
   - Error and edge cases: a bad window value, a missing hold, a missing `readySince`, an empty overdue list, and `Not Found` phones
   - Out of scope
   - Decisions taken from the user's answers

## Step 2 — Architecture

Prerequisite: `artifacts/requirements-agent/requirements.md` exists and the brief says the user approved it.

1. Write `artifacts/architect/architecture.md` for those requirements only. It extends the existing app in `src/holdshelf`. Include:
   - A mermaid component diagram
   - Each component and its responsibility
   - The technology choice and why it fits the requirements
   - Data flow from the librarian's action to the API response and the page
   - Where secrets and patron phone numbers are kept out of logs
   - Assumptions, in their own section
2. When the brief contains changes the user asked for, update the architecture for those changes only.
3. List the assumptions in the handoff summary.

Do not review the design, plan tasks, or write product code.

## Step 3 — Design review

Prerequisite: `artifacts/architect/architecture.md` and `artifacts/requirements-agent/requirements.md`.

Review both as a senior reviewer. Do not write production code.

1. Identify risks and gaps: missing failure paths, secret leakage, unclear component boundaries, untested `Not Found` cases, changes that would break the existing list or pickup action, and scope that the requirements do not include.
2. Give each finding a severity of blocker, should-fix, or note, plus a recommended decision.
3. Write `artifacts/design-reviewer/design-review.md`. Record a decision only when the brief says the user agreed to it. Return `status: done` and list the findings that need a decision in `questions`.
4. When the brief contains agreed decisions, update `artifacts/architect/architecture.md` for those decisions only, then update the design review.

## Step 4 — Implementation plan

Prerequisite: `artifacts/design-reviewer/design-review.md`, and `artifacts/architect/architecture.md` includes the agreed review decisions.

Write `artifacts/planner/impl-plan.md` from the approved architecture:

- Order tasks by dependency (`T1`, `T2`, ...).
- For each task record the outcome, the files it will touch, what it depends on, and the definition of done.
- Add a blocked list: tasks that cannot start until another task finishes.
- Name the first task that is free to start, in the plan and in the handoff.

Do not implement a task.

## Step 5 — Implementation

Prerequisite: the user approved `artifacts/planner/impl-plan.md` and the brief names one task.

1. Implement that task only.
2. Follow `artifacts/requirements-agent/requirements.md`, `artifacts/architect/architecture.md`, and the decisions in `artifacts/design-reviewer/design-review.md`.
3. Extend `src/holdshelf` and put tests in `tests/`. Do not replace the existing list or pickup action. Do not write a markdown artifact.
4. Validate user input. Keep secrets out of output and logs. Write `Not Found` when the story says a missing phone or date cannot be determined.
5. Handle a bad window value, a missing hold, and an empty overdue list with a readable result, not an uncaught stack trace.
6. Add tests for the happy path and for the missing-field / `Not Found` cases this task introduces. Run them.
7. In the handoff, list the files changed and the test result.

## Step 6 — Code review

Prerequisite: the brief identifies approved implementation tasks that are in the tree.

Review the implementation as a peer. Read `artifacts/requirements-agent/requirements.md` before judging behavior. Write `artifacts/code-reviewer/code-review.md` with one section per review area. For each area, answer the question, cite the file or test that supports the answer, and mark the result pass or fix.

| Review Area | Review Question |
| --- | --- |
| Correctness | Does each component behave as specified in the requirements? |
| Security | Are secrets excluded from output? Is user input validated? |
| Error Handling | Are bad input, a missing hold, and an empty overdue list handled gracefully? |
| Test Coverage | Do tests cover the happy path AND the 'Not Found' / missing-field edge cases? |
| Code Clarity | Are function names self-explanatory? Is logic easy to follow without comments? |
| DRY Principle | Is there duplicated logic that could be refactored into a shared function? |
| Dependency Safety | Are any known-vulnerable package versions in use? |

Change product code only for a blocker the brief says the user agreed to fix, then update the review. Do not open a pull request.

## Step 7 — Verify

Prerequisite: `artifacts/code-reviewer/code-review.md` exists and the brief does not say a blocker is still open.

1. Run `python -m unittest discover -s tests -v`. Record the command and the full output. Hook, run-log, story-loader, and hold-shelf tests are in the same run.
2. Check the hold shelf against `artifacts/requirements-agent/requirements.md`:
   - The existing list and pickup action still behave as they do now.
   - The long-waiting view and `GET /api/holds/overdue` match the approved rules.
   - A missing phone is the text `Not Found` where the requirements require it.
   - Secrets, tokens, and `.env` values are absent.
3. Write `artifacts/verifier/verification-report.md` with the command, the pass or fail result, and any content-quality failures.
4. Fix in-scope failures, re-run, and replace the recorded output. Do not widen a fix past the approved tasks. Put the command and the result in the handoff.

## Step 8 — Pull request

Prerequisite: `artifacts/verifier/verification-report.md` records a passing run, and the brief says the user asked for the pull request.

1. Add an `## [Unreleased]` entry to `CHANGELOG.md` for the product changes since `0.1.0`.
2. Write the pull request description to `artifacts/release-agent/pull-request.md`, using `.github/PULL_REQUEST_TEMPLATE.md`. It must contain:
   - Summary — 2-3 sentence overview of what was built and why.
   - Changes Made — bulleted list of all files added/modified and the reason.
   - Test Evidence — from `artifacts/verifier/verification-report.md` or CI on the branch.
   - Known Limitations — out-of-scope requirements and fields whose value is `Not Found`.
   - Reviewer Checklist — left unticked for the reviewer.
3. On the first call, return `status: waiting`. Do not create a branch, commit, or push. Put these in the handoff for the user to confirm: the description, the remote, the proposed feature branch name, and the base branch `main`. Propose `feature/<story-key>-<short-slug>` unless the user names another. Never propose `main` or `master` as the head branch.
4. Continue only when the brief says the user confirmed the description, the remote, the feature branch name, and base `main`. Then, in this order:
   - Run `git branch --show-current`. If the feature branch does not exist, create it from the current commit with `git switch -c <branch>`. If it exists, switch to it. Never commit on `main`.
   - Commit the product changes, `CHANGELOG.md`, and the artifacts on the feature branch.
   - Run `git push -u origin <branch>`. Never push to `main`.
   - Run `gh pr create --base main --head <branch> --title "<title>" --body-file artifacts/release-agent/pull-request.md`.
   - Return `status: done`, the branch name, and the pull request URL.
5. If the current branch or the requested base is not what the user confirmed, return `status: blocked`. Do not force-push, and do not use `--force`.

## Hard stops

- Do not write `artifacts/requirements-agent/requirements.md` until the user has answered the clarifying questions.
- Do not write production code before `artifacts/planner/impl-plan.md` exists and the user has named the task.
