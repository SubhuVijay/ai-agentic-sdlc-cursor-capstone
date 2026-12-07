---
name: artifact-writing
description: >-
  Shape of the SDLC markdown written under artifacts/: stable IDs, assumptions
  section, review severities, and plan task format. Use when writing or
  updating requirements.md, architecture.md, design-review.md, or impl-plan.md.
---

# Artifact writing

Used by `requirements-agent`, `architect`, `design-reviewer`, and `planner`.

- Write the file under `artifacts/<sub-agent>/`. Never at the repository root or under `.cursor/`.
- Keep requirement, decision, and task IDs stable once the user has approved them (`FR-1`, `NFR-1`, `T1`, ...). Do not renumber.
- State assumptions in their own `## Assumptions` section.
- Record unknown facts as `Not Found` (see `not-found-and-secrets`).
- Do not delete an agreed decision. Ask the user first.

## By artifact

| Artifact | Required shape |
| --- | --- |
| `requirements.md` | Numbered `FR-` and `NFR-` items, each testable |
| `architecture.md` | Mermaid component diagram, component responsibilities, data flow, `## Assumptions` |
| `design-review.md` | Each finding has a severity: `blocker`, `should-fix`, or `note`, plus a recommended decision |
| `impl-plan.md` | Tasks in dependency order. Each lists depends-on, blocked-until, and done-when. A blocked list is included |

```markdown
# Bad
## Tasks
- Build the app

# Good
## T2 — Add GET /api/holds/overdue
Depends on: T1
Blocked until: T1 is done
Done when: a ready hold with no phone returns `Not Found`
```
