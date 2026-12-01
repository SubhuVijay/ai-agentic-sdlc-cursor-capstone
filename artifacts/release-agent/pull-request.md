## Summary

Adds the long-waiting holds view to the Lane Street Library hold shelf (KAN-3). A librarian can now see which ready holds have waited more than a chosen number of days (default 7) together with each patron's phone number, so they can call those patrons and free the shelf. The existing hold list, `GET /api/holds`, and the pickup action are kept as they were.

## Changes Made

- `src/holdshelf/catalog.py` (modified): adds `Catalog.list_overdue_holds` and `to_overdue_dict`. A hold is listed only when it is `ready` and has waited strictly more than the window. Results are sorted by `daysWaiting` descending, then id. A missing, empty, or whitespace-only phone, title, or patron is `Not Found`. A hold with a missing, blank, or unparseable `readySince` is left out without an error.
- `src/holdshelf/server.py` (modified): adds `GET /api/holds/overdue?window=N`. The window defaults to 7 and must be a whole number from 1 to 365. A bad value returns 400 with a fixed `{"error": "window must be a whole number from 1 to 365."}` and does not echo the input. The window is checked before any hold is read. `ShelfApp` takes an optional `today` so tests can fix the date.
- `src/holdshelf/static/index.html` (modified): adds the window input, the "Show long-waiting holds" button, the long-waiting table with `daysWaiting` and `phone` columns, the heading `Holds waiting more than N days`, the empty-list message `No holds have waited more than N days.`, and a shared refresh so marking a hold picked up updates the view. The page writes text with `textContent`, not `innerHTML`.
- `tests/test_holdshelf.py` (modified): adds the overdue catalog, endpoint, window-parsing, and page-markup tests. The original hold shelf tests are kept.
- `docs/user-story.md` (modified): the KAN-3 story, loaded with `scripts/load_user_story.py`.
- `CHANGELOG.md` (modified): `## [Unreleased]` entry for KAN-3.
- `artifacts/requirements-agent/requirements.md`, `artifacts/architect/architecture.md`, `artifacts/design-reviewer/design-review.md`, `artifacts/planner/impl-plan.md`, `artifacts/code-reviewer/code-review.md`, `artifacts/verifier/verification-report.md`, `artifacts/release-agent/pull-request.md` (added): the SDLC step artifacts for this change.

## Test Evidence

Source: `artifacts/verifier/verification-report.md`.

Command, run from the repository root:

```text
python -m unittest discover -s tests -v
```

Result: `Ran 104 tests in 0.585s` / `OK`, exit code 0. 47 of the tests are in `tests/test_holdshelf.py` (6 `DeskPageTests`, 6 `HoldShelfTests`, 13 `OverdueCatalogTests`, 14 `OverdueEndpointTests`, 8 `WindowParsingTests`). The other 57 are hook, run-log, story-loader, guard, and agent-config tests.

A direct call of `ShelfApp.handle` on the seed data with today set to 2026-11-18 confirmed:

- Default window: 200, `windowDays` 7, one item (H-1042, `daysWaiting` 16).
- `window=1` lists H-1042, H-1102, H-1048 in that order, and H-1048 shows `phone` `Not Found`.
- `window` of `0`, `366`, `abc`, `7.5`, and empty each return 400 with the fixed message. `365` returns 200 with an empty list.
- Pickup returns 200, then 409 for a second pickup and 404 for an unknown id.

The run used CPython 3.13 on one machine. Other Python versions were not run.

## Known Limitations

- **F-1 (DRY, not blocking):** the row and pickup-button building in `index.html` is duplicated between the all-holds view and the long-waiting view. It was left as is by decision.
- **Page script not run in a browser:** the page script is verified by markup tests only (`DeskPageTests`). The five-item manual browser checklist in the verification report was not run.
- **No `readySince`, no listing:** a ready hold with a missing, blank, or unparseable `readySince` is never listed.
- **Phone `Not Found`:** a hold with no phone shows `Not Found` and cannot be called from the page.
- **No access control:** phone numbers are served with no login (out of scope). `serve()` binds to `127.0.0.1` by default.
- **No real-server test:** tests call `ShelfApp.handle` directly, not the `ThreadingHTTPServer` handler.
- **Not Found in the requirements (not defined by the story or the answers):**
  - Whether the window is remembered between page visits: Not Found.
  - The exact wording of the 400 message: Not Found in the story (the implementation uses the fixed text above).
  - The behaviour when `readySince` is later than today: Not Found (the hold is left out because `daysWaiting` is not above the window).
  - The behaviour when `readySince` cannot be parsed: Not Found (the hold is left out).
  - The title or patron value when the record has none: Not Found (shown as `Not Found`).
  - The exact page layout, labels, and button text: Not Found in the story.
- **Out of scope:** email or SMS to patrons, the city circulation system, changes to the pickup action, fines, renewals, checkout, login or roles, and changes to `GET /api/holds`.

## Reviewer Checklist

- [ ] Correctness — Does each component behave as specified in artifacts/requirements-agent/requirements.md?
- [ ] Security — Are secrets excluded from output? Is user input validated?
- [ ] Error Handling — Are bad input, a missing hold, and an empty overdue list handled gracefully?
- [ ] Test Coverage — Do tests cover the happy path AND the 'Not Found' / missing-field edge cases?
- [ ] Code Clarity — Are function names self-explanatory? Is logic easy to follow without comments?
- [ ] DRY Principle — Is there duplicated logic that could be refactored into a shared function?
- [ ] Dependency Safety — Are any known-vulnerable package versions in use?
