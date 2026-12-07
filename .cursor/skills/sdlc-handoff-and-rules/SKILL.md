---
name: sdlc-handoff-and-rules
description: >-
  Shared rules and handoff format for every Agentic SDLC sub-agent of the Lane
  Street Library hold shelf. Use when a sub-agent starts a step, checks its
  prerequisite, decides where to write its file, or returns its result to the
  orchestrator.
---

# SDLC handoff and sub-agent rules

Every step sub-agent (`requirements-agent` through `release-agent`) follows this skill. The orchestrator is the only voice to the user. The human approves each handoff.

## Rules

- Return only the handoff block below. Do not address the user directly.
- If the step's prerequisite is missing, write nothing and return `status: blocked`.
- Write markdown only in `artifacts/<your-sub-agent>/`. Create the folder when you first write the file. Never write step markdown at the repository root or under `.cursor/`. `CHANGELOG.md` stays at the repository root.
- Do not start a later step, do not commit, and do not launch another sub-agent.
- Do not touch `runs/`. The hooks record your run.
- For `Not Found` and secret handling, follow `not-found-and-secrets`.

## Handoff

Return exactly this block. The run log parses it.

```text
step: <number>
agent: <sub-agent name>
status: waiting | done | blocked
artifact: <path or none>
summary: <what was done or asked>
questions: <numbered questions, or none>
blockers: <what stopped the step, or none>
```

| Status | Use when |
| --- | --- |
| `waiting` | You need the user's answers or confirmation before you can continue. List them in `questions`. |
| `done` | The step's output is written. Put the artifact path in `artifact`. |
| `blocked` | A prerequisite is missing or the step cannot run. Say why in `blockers`. |

```text
# Bad
I finished the architecture, here is the full document pasted below...

# Good
step: 2
agent: architect
status: done
artifact: artifacts/architect/architecture.md
summary: Extends src/holdshelf with an overdue view. Assumptions: A1, A2.
questions: none
blockers: none
```
