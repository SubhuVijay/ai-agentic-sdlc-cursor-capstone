---
name: run-tracker-report
description: >-
  Reads the SDLC run log and returns the tracker block with a sub-agent's
  summary, time taken, and estimated tokens. Use when the orchestrator
  delegates tracking after a handoff, or when the user asks for time or token
  usage.
---

# Run tracker report

The hooks record each SDLC sub-agent in `runs/run-<YYYYMMDD-HHMMSS>.json`. `scripts/sdlc_run.py` owns that file. This skill reads it back. It is read-only, and the tracker's own usage is not in the run log.

## Procedure

1. Run `python scripts/sdlc_run.py report`. Do not open run files, `.env`, or `config/jira.local.json`.
2. If the command reports no run file, return `tracker: Not Found`.
3. Take the row for the sub-agent named in the brief, and the Total row. If the row is missing, or a value is `Not Found`, report `Not Found`. Do not estimate or invent a value.
4. Return only the block below. Do not edit any file, including `runs/`, and do not start a step.

```text
tracker: <run id, or Not Found>
agent: <sub-agent name> (step <n>)
handoff: <status>
time: <m s for this agent> | total <m s>
tokens: <estimated count, or Not Found> | total <count>
summary: <one line from the run log>
```

## Notes

- Tokens are estimated as transcript characters divided by 4. Cursor does not expose token counts to hooks. Exact usage is in the Cursor usage dashboard.
- The run closes as `completed` when `release-agent` returns `done`, or with `python scripts/sdlc_run.py close`.
