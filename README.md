# Agentic SDLC Capstone — Lane Street Library hold shelf

This repository is the Cursor workspace for the Lane Street Library hold shelf. Cursor agents run the delivery lifecycle. The sample application in `src/holdshelf` is the desk tool already in use. The story adds the long-waiting holds view on top of it, after requirements, architecture, design review, and the implementation plan are approved.

## What you practice

Each step is a gated conversation with the agent. The story is pulled from Jira (or Confluence, Word, or a local file). The human answers questions, approves artifacts, and decides when to commit or open a pull request.

| Step | Sub-agent | Outcome | How to start |
| --- | --- | --- | --- |
| 1. Requirements | `requirements-agent` | `artifacts/requirements-agent/requirements.md` | [prompts/01-requirements.md](prompts/01-requirements.md) |
| 2. Architecture | `architect` | `artifacts/architect/architecture.md` | [prompts/02-architecture.md](prompts/02-architecture.md) |
| 3. Design review | `design-reviewer` | `artifacts/design-reviewer/design-review.md` | [prompts/03-design-review.md](prompts/03-design-review.md) |
| 4. Implementation plan | `planner` | `artifacts/planner/impl-plan.md` | [prompts/04-implementation-plan.md](prompts/04-implementation-plan.md) |
| 5. Implementation | `implementer` | Code under `src/holdshelf` and `tests/` | [prompts/05-implementation.md](prompts/05-implementation.md) |
| 6. Review | `code-reviewer` | `artifacts/code-reviewer/code-review.md` | [prompts/06-code-review.md](prompts/06-code-review.md) |
| 7. Verify | `verifier` | `artifacts/verifier/verification-report.md` | [prompts/07-verify.md](prompts/07-verify.md) |
| 8. Pull request | `release-agent` | `artifacts/release-agent/pull-request.md` and `CHANGELOG.md` | [prompts/08-pull-request.md](prompts/08-pull-request.md) |

Each sub-agent writes its markdown under `artifacts/<sub-agent>/` at the repository root, outside `.cursor/`, so Cursor's configuration folder holds only agent configuration. Those folders are created when a step first writes its file. `CHANGELOG.md` stays at the repository root.

## Load the story from Jira

1. Copy `config/jira.example.json` to `config/jira.local.json`. The local file is gitignored, and the hooks block agents from reading it.
2. Set `source` to `jira` and fill in `baseUrl`, `email`, `apiToken`, and `issueKey` (for example `HOLD-21`). Create the API token at [id.atlassian.com](https://id.atlassian.com/manage-profile/security/api-tokens).
3. Run Step 1. The `requirements-agent` runs `python scripts/load_user_story.py`, which writes the issue to `docs/user-story.md` without printing the token.

`source` can also be `confluence` (a page id), `word` (a `.docx` path), or `file`. A Word document can be loaded directly with `python scripts/load_user_story.py --word docs/incoming/user-story.docx`. Without `config/jira.local.json`, the story already in [docs/user-story.md](docs/user-story.md) is used.

## Agent surface

| Exercise concept | Where it lives |
| --- | --- |
| Orchestrator | This chat, instructed by [AGENTS.md](AGENTS.md) and [.cursor/rules/orchestrator.mdc](.cursor/rules/orchestrator.mdc) |
| Sub-agents | [.cursor/agents](.cursor/agents) — each file holds its own step procedure and names the shared skills it uses |
| Artifacts | `artifacts/<sub-agent>/` |
| Run log | `runs/run-<YYYYMMDD-HHMMSS>.json`, written by [scripts/sdlc_run.py](scripts/sdlc_run.py) through the `subagentStart` / `subagentStop` hooks |
| Tracker | [run-tracker](.cursor/agents/run-tracker.md) — read-only; after each handoff it shows that agent's summary, time taken, and tokens |
| Instructions | [.cursor/rules](.cursor/rules) |
| Prompts | [prompts](prompts) |
| Skills | [.cursor/skills](.cursor/skills) — [agentic-sdlc](.cursor/skills/agentic-sdlc/SKILL.md) is the index. Shared procedures: `sdlc-handoff-and-rules`, `not-found-and-secrets`, `artifact-writing`, `run-tracker-report` |
| Hooks | [.cursor/hooks.json](.cursor/hooks.json) |
| Story loader | [scripts/load_user_story.py](scripts/load_user_story.py) and [config/jira.example.json](config/jira.example.json) |

Open a new Agent chat and paste the prompt for the step you are on, or ask to run that step. That chat is the orchestrator. It delegates the step to the sub-agent in `.cursor/agents/`, shows you the handoff, and waits for approval before the next step. Each sub-agent file holds its own step procedure and loads the shared skills (handoff and rules, `Not Found` and secrets, artifact writing). The `agentic-sdlc` skill is the index. Prompts only select the step.

## Run log

Every flow run gets one file, `runs/run-<YYYYMMDD-HHMMSS>.json`, with two parts:

- `state`: run status, story, current step, and per sub-agent: invocations, last handoff status, artifact, summary, total time, estimated tokens, message and tool-call counts, and whether you approved the step.
- `events`: the timeline — `run_started`, `agent_started`, `agent_stopped`, `step_approved`, `run_closed`.

The `subagentStart` and `subagentStop` hooks fill it in automatically for the eight SDLC sub-agents. The first sub-agent creates the run if none is active, and the run closes when `release-agent` returns `done`.

```bash
python scripts/sdlc_run.py start                # begin a fresh run (the previous one is marked abandoned)
python scripts/sdlc_run.py approve --step 1     # the orchestrator records your approval
python scripts/sdlc_run.py report               # per-agent summary, time taken, and tokens
python scripts/sdlc_run.py close                # close the active run early
```

The orchestrator delegates to the read-only `run-tracker` agent after each handoff, so the tracker block (agent, handoff status, time, tokens, one-line summary) appears under every step. The tracker's own usage is not in the run log.

Time comes from Cursor's `duration_ms`. Cursor does not give hooks token counts, so tokens are estimated as the sub-agent transcript's characters divided by 4. The Cursor usage dashboard has the exact billed usage. `runs/` is listed in `.cursorindexingignore`, so run logs stay out of codebase search.

## Deterministic codebase analyzer (no LLM)

[scripts/codebase_analyzer.py](scripts/codebase_analyzer.py) reports the codebase's languages, lines, Python functions and complexity, HTTP routes, tests, third-party imports, secret-like literals, and SDLC gate files. It uses only the standard library, `ast`, and fixed regular expressions. It makes no LLM or network call, so the same tree gives the same report and fingerprint. Files that hold credentials are listed and never opened.

```bash
python scripts/codebase_analyzer.py                       # text report
python scripts/codebase_analyzer.py --format json         # machine-readable, with fingerprint
python scripts/codebase_analyzer.py --check               # exit 1 on an error finding
python scripts/codebase_analyzer.py --prove-no-llm        # offline and determinism evidence
```

It runs in the SDLC flow in two places, both without a model:

- **`sessionStart` hook.** [.cursor/hooks/sdlc_context.py](.cursor/hooks/sdlc_context.py) calls `analyze()` and adds a few lines to the session context: file, function, and test counts, the routes read from the code, finding counts, and any error finding by file and line. The orchestrator and every sub-agent start from those facts. If the analyzer fails, the context says `Not Found` and the session continues.
- **CI.** [.github/workflows/ci.yml](.github/workflows/ci.yml) runs `--check` (fails the build on an error finding) and `--prove-no-llm`.

The step-by-step demo is [docs/demo-checklist.md](docs/demo-checklist.md).

## Layout

```text
AGENTS.md                 Orchestrator contract for every session
docs/user-story.md        Incoming story (Step 1 input), written by the loader
config/jira.example.json  Story source template (Jira, Confluence, Word, or file)
scripts/load_user_story.py Loads that source into docs/user-story.md
scripts/sdlc_run.py       Run log: hook entry point and start/approve/close/report CLI
scripts/codebase_analyzer.py Deterministic analyzer: no LLM, no network
docs/demo-checklist.md    Demo script for the analyzer
prompts/                  One prompt per SDLC step
artifacts/                Markdown each sub-agent writes, one folder per sub-agent
runs/                     One state-and-events JSON file per flow run
.cursor/agents/           Sub-agents: role, step procedure, and the shared skills they use
.cursor/rules/            Persistent instructions
.cursor/skills/           Index skill plus shared skills: handoff and rules, Not Found and secrets, artifact writing, run tracker
.cursor/hooks.json        Session context, run log, shell guard, secret-file guard
src/holdshelf/            Sample app: list holds and mark them picked up
tests/                    Hook, run-log, story-loader, and hold-shelf tests
```

Run the sample app, then open http://127.0.0.1:8765 :

```bash
PYTHONPATH=src python -m holdshelf
```

On PowerShell: `$env:PYTHONPATH = "src"; python -m holdshelf`

The overdue API and the "waiting too long" view are not in the app yet. Step 5 adds them after the story is approved.

## Hooks

Project hooks load when this folder is a trusted Cursor workspace.

| Hook | Behavior |
| --- | --- |
| `sessionStart` | Reports which SDLC artifacts exist under `artifacts/`, which gate is next, the active run file, how the story is loaded, and the deterministic codebase facts from `scripts/codebase_analyzer.py` |
| `subagentStart` / `subagentStop` | Records each SDLC sub-agent's start, handoff, summary, time taken, and estimated tokens in the active `runs/` file. Never blocks a sub-agent |
| `beforeShellExecution` | Asks before force-push, `git reset --hard`, and forced `git clean`; blocks pushes to `main`/`master`; blocks commands that print `.env`, `config/jira.local.json`, or the environment |
| `beforeReadFile` | Blocks reads of `.env` (except `.env.example` and `.env.sample`), `config/jira.local.json`, keys, and credential files |

Hooks call `python` and use the standard library only. If `python` is not on `PATH`, Cursor logs the failure and continues (fail-open) so a missing interpreter does not freeze the session.

## Checks

```bash
python -m unittest discover -s tests -v
```

GitHub Actions runs the same command on pull requests. See [.github/workflows/ci.yml](.github/workflows/ci.yml).

## Prerequisites

- Cursor, with this folder opened as the workspace
- Git, and the GitHub CLI (`gh`) if Step 8 should open the pull request from the terminal
- Python 3.9 or newer, available as `python`
- A Jira Cloud API token, if the story is loaded from Jira

## Working agreement

- The orchestrator delegates one step to a sub-agent, shows the handoff, and waits before the next step. Requirements are not written until you answer the clarifying questions.
- A missing patron phone on the long-waiting view is recorded as `Not Found`. Missing facts are not guessed.
- Secrets stay out of chat, logs, commits, and generated docs. The Jira token lives only in `config/jira.local.json`.
- Commits and pull requests happen when you ask for them.
