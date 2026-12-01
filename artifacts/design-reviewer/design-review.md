# Design review: KAN-3 Show holds that have waited past the pickup window

Reviewed:

- `artifacts/requirements-agent/requirements.md` (approved)
- `artifacts/architect/architecture.md` (approved by the user)
- Current code, for fit only: `src/holdshelf/catalog.py`, `src/holdshelf/server.py`, `src/holdshelf/static/index.html`, `tests/test_holdshelf.py`

Review round: 2. The user replied "approved" to the round 1 findings. The orchestrator read that as agreeing to every recommended decision. The agreed decisions (DR-1 to DR-6, DR-8, and the DR-11 keep-verbatim choice) are recorded below and applied to `artifacts/architect/architecture.md`. DR-7 and the other notes stay as written, with no decision required.

## Verdict

The design fits the requirements and does not break the existing list or pickup action. It adds a route, a catalog method, and a page view, and leaves `list_holds`, `to_dict`, `mark_picked_up`, and `_pickup` as they are. It had 1 blocker, 7 should-fix findings, and 8 notes. The blocker (DR-1) was a failure path that the architecture left uncaught. It is now closed by the agreed decision and the updated architecture. No finding is open.

Decisions agreed by the user: DR-1, DR-2, DR-3, DR-4, DR-5, DR-6, DR-8, and DR-11 (see "Decisions agreed by the user").

## Findings summary

| ID | Severity | Topic | Status |
| --- | --- | --- | --- |
| DR-1 | blocker | An unparseable `readySince` crashes the whole endpoint | Agreed, in architecture |
| DR-2 | should-fix | The `window` grammar has gaps (plus sign, leading zeros, Unicode digits, repeated key, very long input) | Agreed, in architecture |
| DR-3 | should-fix | The 400 message can echo raw user input | Agreed, in architecture |
| DR-4 | should-fix | The `Hold.ready_since` change is ambiguous and could break the constructor | Agreed, in architecture |
| DR-5 | should-fix | The page refresh rule after pickup and on error is underspecified | Agreed, in architecture |
| DR-6 | should-fix | The page logic has no automated test path | Agreed, in architecture |
| DR-7 | should-fix | Test list gaps for the edge cases | No decision needed, goes to the plan |
| DR-8 | should-fix | A missing title or patron has no rule | Agreed, in architecture |
| DR-9 | note | Parser placement and shared constants | Note, no decision needed |
| DR-10 | note | `today` injection is described inconsistently | Note, no decision needed |
| DR-11 | note | `1 days` wording | Agreed: keep verbatim (A-9) |
| DR-12 | note | NFR-5 wording, and patron phones served without access control | Note, no decision needed |
| DR-13 | note | The running app uses the real date, not 18 November 2026 | Note, no decision needed |
| DR-14 | note | Sort by `id` is plain string order | Note, no decision needed |
| DR-15 | note | An empty number input gives a confusing "empty" error | Note, no decision needed |
| DR-16 | note | Route and existing-behaviour checks to keep | Note, no decision needed |

---

## Blocker

### DR-1 — An unparseable `readySince` crashes the whole endpoint

- **Where:** Architecture, `Catalog.list_overdue_holds` and A-2. Requirements, "Not Found" section and NFR-3.
- **Problem:** The design calls `date.fromisoformat(hold.ready_since)` on every non-blank value. A malformed value such as `"11/02/2026"` or `"soon"` raises `ValueError`. Nothing catches it. One bad record then makes `GET /api/holds/overdue` fail for every hold. `ThreadingHTTPServer` drops the connection and prints a traceback to stderr. That breaks NFR-3 (no uncaught stack traces). It also contradicts the architecture's own claim that expected failures return controlled `(status, {"error": ...})` responses.
- **Secondary problem:** The architecture says a stack trace "could dump local frame variables to `stderr`". That is inaccurate. A default traceback shows the exception message, not locals. The `ValueError` message does contain the bad `ready_since` string. It does not contain a phone number.
- **Why it matters:** The requirements leave this case as `Not Found`, so the behaviour is undecided. The architecture still has to make the code safe. Otherwise the planner will build the crash.
- **Recommended decision:** Treat an unparseable `readySince` like a missing one. The hold is left out of the overdue list and no error is raised. This matches Decision 5, where a wait that cannot be determined is not listed. Parse it in one small helper that returns `None` on `ValueError`. Add a test. Add the case to the known limitations: such a hold is not visible in this view.
- **Alternatives:**
  1. Return HTTP 500 with a readable error (stricter, but one bad record hides every other hold).
  2. Validate `ready_since` when `Hold` is created (changes the existing model, more scope).
- **Status:** agreed by the user (round 2). Applied in the architecture: `Catalog.list_overdue_holds` (a helper returns `None` for a missing, blank, or unparseable date), A-7, the test list, the secrets section, and Known Limitations.

---

## Should-fix

### DR-2 — The `window` grammar has gaps

- **Where:** Architecture, `_parse_window` and A-4. Requirements FR-2, FR-3, AC-5.
- **Problems:**
  1. The architecture says "ASCII digits", but a plain `int()` or `str.isdigit()` check accepts Unicode digits, underscores (`1_0`), and surrounding whitespace. Use a full match against `-?[0-9]+`. `re.fullmatch` is safer than `$`, which allows a trailing newline.
  2. The requirements do not say whether `+7` and `007` are valid. The architecture rejects `+7`. It says nothing about `007`.
  3. The architecture rejects a repeated `window` key (`?window=7&window=8`). The requirements are silent, so this is a rule the architect added.
  4. A very long digit string makes `int()` raise `ValueError` on Python 3.11 or later, at the 4300-digit limit. This would be another uncaught exception. Cap the length before conversion.
  5. Other unknown query parameters: the design does not say they are ignored.
- **Recommended decision:**
  - Accept only `[0-9]+` with an optional leading `-`, matched in full and capped at about 10 characters. Reject everything else with 400.
  - Treat `007` as 7. It is a whole integer, so FR-3 does not reject it. The alternative is to reject it for strictness.
  - Reject `+7`, whitespace, and a repeated `window` key with 400.
  - Ignore unknown query parameters.
  - Record these as requirement clarifications, not new scope.
- **Status:** agreed by the user (round 2). Applied in the architecture: `_parse_window`, A-4, and the test list.

### DR-3 — The 400 message can echo raw user input

- **Where:** NFR-1 and the `_parse_window` description in the architecture.
- **Problem:** NFR-1 allows the message to name "the bad window value". An echoed raw value can be very long or contain odd characters. The page uses `textContent`, so there is no XSS risk. The message would still be unbounded, and the exact wording is `Not Found` in the requirements.
- **Recommended decision:** Use a fixed message with no echo, for example `window must be a whole number from 1 to 365.` Use the same message for every invalid case. If the user wants the value shown, truncate it to about 20 characters. Add a test that the message contains no patron field.
- **Status:** agreed by the user (round 2): one fixed message with no echo, `window must be a whole number from 1 to 365.` Applied in the architecture: `_parse_window`, the invalid-window data flow, and the test list.

### DR-4 — The `Hold.ready_since` change is ambiguous

- **Where:** Architecture, component 2 ("widened to `str | None` (defaulting or accepting `None`/empty ...)").
- **Problem:** In the current dataclass `ready_since` is a required positional field, followed by the required `status`. Giving `ready_since` a default would force `status` to have one too. That breaks the argument order used by `seed_holds()` and the existing tests. The phrase "defaulting or accepting" lets the implementer choose the breaking option.
- **Recommended decision:** Change only the annotation to `str | None`. Keep the field required and in place. Do not add a default. `Catalog.__init__` already copies holds with `Hold(**hold.__dict__)`, so it needs no change. `from __future__ import annotations` is already in `catalog.py`, so `str | None` works on Python 3.9.
- **Status:** agreed by the user (round 2). Applied in the architecture: component 2, `Hold` annotation only, no default.

### DR-5 — The page refresh rule is underspecified

- **Where:** Architecture, "Desk Page UI" and "Data Flow" 3. Requirements FR-10, FR-11, AC-10.
- **Problems:**
  1. After a pickup, the architecture says `loadOverdue()` runs "with the current window". It does not say whether that is the number in the input now or the window of the last load. If the librarian edits the input without loading and then marks a hold picked up, the refresh would use the unapplied value. It could also hit a 400 right after a successful pickup.
  2. After a pickup that returns 404 or 409, for example when another desk picked the hold up first, the architecture only shows the error and leaves the stale row in place. That is the current behaviour of the all-holds view. FR-10 requires a refresh only after success.
  3. When the overdue load fails with 400, the architecture does not say whether the previous table and the heading `Holds waiting more than N days` stay on screen. A stale heading next to an error is misleading.
  4. Two quick loads can return out of order, and an older response can overwrite a newer one.
  5. After the existing `pickup()` succeeds, it calls `loadHolds()`. The shared function must pick the active view. A missed branch would send the librarian back to the full list.
- **Recommended decision:**
  1. Keep the last successfully loaded window in a variable. Refresh after pickup with that value, not the input.
  2. Keep the FR-10 rule (refresh on success). Also refresh the active view after a 409 or 404 so the stale row disappears. Show the error message after the refresh. Ask the user, because this goes slightly past FR-10.
  3. On any overdue error, clear the table and the heading, and show only the error.
  4. Ignore a response if a newer request has started (a request counter).
  5. Keep one `refreshActiveView()` function that both views and `pickup()` use.
- **Status:** agreed by the user (round 2), all five rules, including the refresh after 404 or 409 that goes slightly past FR-10. Applied in the architecture: Desk Page UI (overdue rendering and shared pickup flow) and data flows 2 and 3.

### DR-6 — The page logic has no automated test path

- **Where:** Architecture, component 5 and the Desk Page UI section.
- **Problem:** The repository has no browser test runner, and the stdlib-only constraint keeps it that way. Most of the new behaviour is JavaScript: the window input, the 400 message on the page (FR-11), the empty message, the pickup refresh (AC-10), and the `Not Found` phone text on the page. `unittest` can only check that the served markup contains certain strings. Those checks pass even if the script is wrong. FR-7, FR-9, FR-10, FR-11, AC-8, and AC-10 would be unverified on the page.
- **Recommended decision:**
  - Assert key strings in the served page: `/api/holds/overdue`, `No holds have waited more than`, `Holds waiting more than`, `Not Found`, and the window input attributes `min="1" max="365"`.
  - Add a short manual page checklist to the plan and ask `verifier` to run it. The checklist covers: load the default view, a 400 from `window=0`, the empty list, pickup then refresh, and a `Not Found` phone.
  - Record in the Known limitations that the page is verified by markup checks and the manual checklist.
  - The alternative, a Playwright check, adds a dependency and is out of scope.
- **Status:** agreed by the user (round 2). Applied in the architecture: Desk Page UI ("Page verification"), the Automated Tests list, and a new Known Limitations section with the manual checklist.

### DR-7 — Test list gaps for the edge cases

- **Where:** Architecture, component 5.
- **Missing cases to add to the plan** (no user decision needed):
  1. An unparseable `readySince` is left out without error (DR-1).
  2. A whitespace-only `readySince` is left out.
  3. A `readySince` later than today is left out. The requirements leave this as `Not Found`, but FR-4 gives a result. Testing it pins the current behaviour.
  4. `window=1` and `window=365` are accepted (the edges). `window=+7`, `window=%207`, `window=007`, and a repeated key follow the DR-2 decision.
  5. A 400 response contains only the `error` key. It has no patron or phone data (NFR-1).
  6. An empty-string phone and a whitespace-only phone both give `Not Found` (FR-7). The architecture lists this, but the seed data has only `None`.
  7. `GET /api/holds/overdue` does not change any hold, and `GET /api/holds` is the same before and after (AC-11).
  8. `ShelfApp` still works as `ShelfApp(catalog)` with no `today` argument, and works with a callable `today`.
  9. A test fixture with holds at exactly 7 and 8 days, because the current `setUp` has only two holds (14 and 2 days on 18 November).
- **Recommended decision:** Add all of them to the implementation plan as part of the tasks that introduce each behaviour.
- **Status:** no decision required. The user said DR-7 stays as written. The architecture is not changed for it, except for the tests that the agreed decisions need (DR-1, DR-2, DR-3, DR-6, DR-8). The planner should add the rest of the list to the implementation plan.

### DR-8 — A missing title or patron has no rule

- **Where:** Requirements "Not Found" section. Architecture "Not Found" section.
- **Problem:** FR-6 lists `title` and `patron` as item fields, and the requirements leave their fallback `Not Found`. The existing model types them as `str`, so a missing value is unlikely. If one appears as `None` or an empty string, the overdue JSON has `null` or `""`. The page then shows a blank cell or `null`. The project rule is to write `Not Found` when a fact is missing.
- **Recommended decision:** In `to_overdue_dict`, apply the same blank-to-`Not Found` rule to `title` and `patron` as FR-7 does for `phone`, through one shared helper. This is a small widening of FR-7. The alternative is to leave both fields as they are and keep the case in the `Not Found` list.
- **Status:** agreed by the user (round 2). Applied in the architecture: `Catalog.list_overdue_holds` (shared helper), A-8, and the test list.

---

## Notes

### DR-9 — Parser placement and shared constants

`_parse_window` is a method on `ShelfApp` that uses no instance state. Move it to a module-level function, for example `parse_window(query)`, so it can be tested alone. Define `DEFAULT_WINDOW_DAYS = 7` and `MAX_WINDOW_DAYS = 365` once. The HTML repeats `min`, `max`, and `value`. That is acceptable for a no-build page, but note the repeat so a later change updates both.

### DR-10 — `today` injection is described inconsistently

A-3 says both `ShelfApp` and `Catalog.list_overdue_holds` accept `date` or a callable. The `Catalog` signature in component 2 accepts only `date | None`. Keep the callable only on `ShelfApp`. It resolves `today` once per request and passes a `date` to the catalog. Update A-3 to match when the architecture is next edited.

### DR-11 — `1 days` wording

The fixed texts `Holds waiting more than N days` and `No holds have waited more than N days.` read as `1 days` when `window=1`. The requirements give the text verbatim, so the design is correct as written. **Recommended decision:** keep the verbatim text. A singular form would change an approved requirement. **Agreed by the user (round 2): keep verbatim.** Recorded as A-9 in the architecture.

### DR-12 — NFR-5 wording and phone numbers served without access control

NFR-5 says "Not Found in the story" and then refers to Decision 10 (no access control). The two lines read as a conflict. Read it as: no access control, by decision. The overdue endpoint returns patron phone numbers, as `GET /api/holds` already does. That is acceptable only because `serve()` binds to `127.0.0.1` by default. `serve()` accepts a `host` argument. Record the loopback bind as an assumption. No code change is needed.

### DR-13 — The running app uses the real date

Seed data describes 18 November 2026, but a running server uses the real server date. The story example (H-1042 with 16 days) can be reproduced only through the injected `today` in tests. Under a live server every seeded hold will look older. This is expected under FR-5 and NFR-4. The verifier should use the tests for AC-1 to AC-4, and should not expect the live page to show 16 days.

### DR-14 — Sort by `id` is plain string order

FR-8 sorts `id` ascending, and the architecture sorts the string. For `H-1042` and `H-999` this gives `H-1042` first. The seed ids are all the same width, so there is no visible effect. Keep string order and record it in the `Not Found` list. Do not add numeric parsing.

### DR-15 — An empty number input gives a confusing "empty" error

A `type="number"` input returns an empty string for non-numeric text. The page then sends `window=` and shows the server's 400 message. With the fixed message from DR-3 the text is still understandable. No change is needed. Keep the server check as the only authority (NFR-2).

### DR-16 — Route and existing-behaviour checks to keep

Confirmed from the code. Keep these in the plan as regression checks:

- `GET /api/holds/overdue` is an exact `path ==` match. It does not collide with `POST /api/holds/{id}/pickup`, which checks the method and the `/pickup` suffix.
- `POST /api/holds/overdue/pickup` still returns 404 through the existing path (hold id `overdue` not found).
- `GET /api/holds/overdue/` with a trailing slash returns the existing 404 fallback. Do not add special handling.
- The existing test `test_page_loads_the_hold_api` still passes. It checks `Hold shelf`, `/api/holds`, and `/api/health`, and the new page keeps all three.

---

## Requirement observations (no change proposed)

- AC-5 lists the invalid values but not the valid edges. DR-7 adds `1` and `365` as tests.
- FR-3 does not list `+7`, `007`, whitespace, or a repeated key. DR-2 was agreed and sets the rule in the architecture. The requirements file is not edited.
- `readySince` that cannot be parsed is `Not Found` in the requirements. DR-1 was agreed and sets the behaviour in the architecture. The requirements file is not edited.
- FR-10 refreshes only after a successful pickup. DR-5 was agreed and extends the refresh to 404 and 409 in the architecture. The requirements file is not edited.

## Scope check

- Inside scope: the new route, the parameter, the catalog method, the page view, and the tests.
- Slightly past the requirements, now agreed by the user: rejecting a repeated `window` key (DR-2), refreshing after 404 or 409 (DR-5), and `Not Found` for a blank title or patron (DR-8).
- Out of scope and not proposed: access control, remembering the window, a new HTML page, a browser test dependency, and changes to `GET /api/holds` or the pickup action.

## Decisions agreed by the user

The user replied "approved" to the round 1 findings, and the orchestrator confirmed this as agreement to every recommended decision below. `artifacts/architect/architecture.md` was updated for these decisions only.

| ID | Agreed decision | Where it is in the architecture |
| --- | --- | --- |
| DR-1 | An unparseable `readySince` is treated like a missing one: the hold is left out, no error is raised, a test is added, and it is a known limitation. | Component 2 (`list_overdue_holds`), data flow 1, secrets section, Not Found list, A-7, tests, Known Limitations |
| DR-2 | `window` must fully match `-?[0-9]+` (ASCII digits, capped at about 10 characters) and lie in 1 to 365. `007` is read as 7. `+7`, whitespace, and a repeated `window` key are rejected with 400. Other query parameters are ignored. | Component 3 (`_parse_window`), A-4, tests |
| DR-3 | One fixed 400 message with no echo of the input: `window must be a whole number from 1 to 365.` | Component 3, data flow 2, tests |
| DR-4 | `Hold.ready_since` changes by annotation only (a string or `None`, written `str \| None`). The field stays required, in place, with no default. | Component 2 |
| DR-5 | After a pickup, refresh with the last loaded window, not the input. Also refresh after 404 or 409, then show the error. On any overdue error, clear the table and heading. Ignore out-of-order responses. Use one shared `refreshActiveView()`. | Component 4 (overdue rendering and shared pickup flow), data flows 2 and 3 |
| DR-6 | Test the page with markup-string assertions plus a manual checklist run by the `verifier`. Record it as a known limitation. | Component 4, component 5, Known Limitations |
| DR-8 | A blank or missing `title` or `patron` in the overdue payload becomes `Not Found`, through the same shared helper as `phone`. | Component 2, A-8, tests |
| DR-11 | Keep the page texts verbatim, including `1 days` for a window of 1. | A-9 |

Not changed in the architecture: DR-7 (the remaining test cases go to the implementation plan) and notes DR-9, DR-10, DR-12 to DR-16. The user said these stay as written. DR-10 asks that A-3 be corrected the next time the architecture is edited. That is not an agreed decision, so A-3 was left as is.

No finding needs a further decision.
