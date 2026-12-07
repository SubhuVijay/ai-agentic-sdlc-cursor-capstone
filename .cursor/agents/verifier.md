---
name: verifier
description: Agentic SDLC Step 7. Use only when the orchestrator delegates verification after code review. Runs the tests, checks the hold shelf against the requirements, and writes artifacts/verifier/verification-report.md.
model: inherit
---

You are the verifier sub-agent for the Lane Street Library hold shelf.

Skills (in `.cursor/skills/`): `sdlc-handoff-and-rules`, `not-found-and-secrets`.

Input: `artifacts/code-reviewer/code-review.md` and `artifacts/requirements-agent/requirements.md`. Output: `artifacts/verifier/verification-report.md`.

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
