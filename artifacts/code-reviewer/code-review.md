# Code review: KAN-3 Show holds that have waited past the pickup window

Reviewed as a peer. Inputs read before judging behavior:

- `artifacts/requirements-agent/requirements.md` (FR-1 to FR-12, NFR-1 to NFR-5, AC-1 to AC-11)
- `artifacts/architect/architecture.md` and `artifacts/design-reviewer/design-review.md` (agreed decisions DR-1 to DR-6, DR-8, DR-11)

Implementation reviewed (approved tasks T1, T2, T3, T4 from `artifacts/planner/impl-plan.md`):

- `src/holdshelf/catalog.py` (T1)
- `src/holdshelf/server.py` (T2)
- `src/holdshelf/static/index.html` (T3)
- `tests/test_holdshelf.py` (T4, plus the tests added with T1 to T3)

No product code was changed in this review. No blocker was found. One non-blocking fix item (F-1) and several notes are recorded.

Test run: not run by this sub-agent, because the shell tool returned no result in this session. The test result is Not Found here. Step 7 (`verifier`) runs `python -m unittest discover -s tests -v` and records it. Findings below come from reading the code and the tests.

## Result summary

| Review area | Result |
| --- | --- |
| Correctness | pass |
| Security | pass |
| Error Handling | pass |
| Test Coverage | pass |
| Code Clarity | pass |
| DRY Principle | fix (non-blocking, F-1) |
| Dependency Safety | pass |

Open blockers: none.

---

## Correctness

**Question:** Does each component behave as specified in the requirements?

**Answer:** Yes. Each requirement maps to code and to a test.

| Requirement | Code | Test |
| --- | --- | --- |
| FR-1 response shape `{"windowDays", "holds"}` | `ShelfApp._overdue`, `server.py` | `test_default_window_lists_h1042_with_days_waiting_and_phone` |
| FR-2 default 7, valid 1 to 365 | `DEFAULT_WINDOW_DAYS`, `MAX_WINDOW_DAYS`, `_parse_window` | `test_absent_window_defaults_to_7`, `test_edges_are_accepted` |
| FR-3 bad window gives 400 `{"error"}` | `_parse_window` returns the fixed `WINDOW_ERROR`; `_overdue` returns 400 | `test_bad_windows_return_the_fixed_400_without_patron_or_phone` (covers `0`, `-1`, `366`, `abc`, `7.5`, empty) |
| FR-4 only `ready`, with `readySince`, strictly greater than the window | `Catalog.list_overdue_holds`, `catalog.py` | `test_exactly_the_window_is_excluded_and_one_day_more_is_included`, `test_skips_recent_and_picked_up_holds` |
| FR-5 whole calendar days to today | `(current_today - ready_date).days`; `ShelfApp._current_today` | `test_lists_a_long_waiting_hold_with_days_waiting_and_phone` (16 days) |
| FR-6 six item fields | `Catalog.to_overdue_dict` | `test_item_has_exactly_the_six_keys_and_no_status` |
| FR-7 blank phone is `Not Found` | `Catalog._text_or_not_found` | `test_blank_phone_is_not_found` (`None`, `""`, whitespace) |
| FR-8 sort `daysWaiting` desc, then `id` | `overdue.sort(key=lambda item: (-item["daysWaiting"], item["id"]))` | `test_sorts_by_days_waiting_descending_then_id` (catalog and endpoint) |
| FR-9 empty list is 200 with `[]` | `_overdue` | `test_large_window_returns_an_empty_list`, `test_no_qualifying_hold_returns_an_empty_list` |
| FR-10 page view, window input default 7, heading, days, phone, pickup, refresh | `index.html`: `#window-days`, `loadOverdue`, `renderOverdue`, `refreshActiveView` | `DeskPageTests` (markup only, DR-6); manual checklist in Step 7 |
| FR-11 page shows the 400 `error` | `loadOverdue` calls `showError(payload.error ...)` | markup check only; manual checklist item 2 |
| FR-12 existing endpoints unchanged | `list_holds`, `to_dict`, `mark_picked_up`, `_pickup` untouched; `/api/holds` has no `days` field | `test_list_holds_is_unchanged_by_the_overdue_query`, `test_all_holds_list_is_the_same_before_and_after_the_overdue_query`, the original `HoldShelfTests` |

Acceptance criteria: AC-1 and AC-2 are `test_default_window_lists_h1042_with_days_waiting_and_phone` and `test_default_window_leaves_out_recent_and_picked_up_holds`. AC-3 is `test_window_1_includes_a_hold_with_no_phone_as_not_found`. AC-4 is `test_exactly_7_days_is_excluded_and_8_days_is_included`. AC-5 and AC-6 are the window tests. AC-7 is `test_missing_or_blank_ready_since_is_left_out_without_error`. AC-8 is `test_large_window_returns_an_empty_list` for the API. The page message is a markup check. AC-9 is the sort tests. AC-10 is `test_picked_up_hold_leaves_the_overdue_list` for the API. The page refresh is a manual check. AC-11 is the unchanged-list tests.

Agreed design decisions, checked in the code:

- DR-1: `_parse_window`-style helper `Catalog._parse_ready_since` returns `None` for missing, blank, non-string, or unparseable values. Test: `test_unparseable_ready_since_is_left_out_and_others_are_returned`.
- DR-2: `WINDOW_PATTERN = -?[0-9]+` with `fullmatch`, a 10-character cap, a repeated key rejected, other parameters ignored. Tests: `test_odd_forms_are_rejected_without_an_exception`, `test_leading_zeros_are_read_as_the_number`, `test_other_parameters_are_ignored`.
- DR-3: one fixed message, no echo. Test: `test_rejection_message_does_not_echo_the_input`.
- DR-4: `ready_since: str | None`, still required and in place (`catalog.py`, `Hold`).
- DR-5: `lastLoadedWindow`, `requestCounter`, one `refreshActiveView()`, refresh after 404 or 409 then the error, table and heading cleared on an overdue error (`index.html`).
- DR-8: `title` and `patron` go through `_text_or_not_found`. Test: `test_blank_title_and_patron_are_not_found`.
- DR-11: texts kept verbatim (`index.html`, `renderOverdue`).

Observations that are not defects:

- The window is validated before any hold is read (NFR-2). `test_bad_window_does_not_read_the_catalog` proves it with a spy.
- A `readySince` later than today is left out (negative days is never greater than the window). `test_ready_since_later_than_today_is_left_out` pins this. The requirements leave it `Not Found`.
- On Python 3.11 and later, `date.fromisoformat` also accepts some other ISO forms (for example `20261102`). Such a value is listed and its raw text is shown in `readySince`. The requirements leave unparseable formats as `Not Found`. Note N-1, no change needed.

**Result: pass.**

---

## Security

**Question:** Are secrets excluded from output? Is user input validated?

**Answer:** Yes to both.

- Secrets: `src/holdshelf` does not read `.env`, `os.environ`, or `config/jira.local.json`. `catalog.py` and `server.py` have no `print` or `logging` call on holds or phones. The only `print` is the static bind address in `serve()`. `Handler.log_message` is a no-op, so query strings are not logged (`server.py`).
- Page: every hold field is written with `textContent`. The page has no `innerHTML` and no `console.` call. Test: `test_page_does_not_use_innerhtml_or_console_output`.
- Input validation: the `window` value is checked on the server by a full match on `-?[0-9]+`, a length cap of 10 (so Python 3.11's very-long-integer limit is never reached), a repeated key rejection, and a range check, all before the catalog is read (`_parse_window`). Tests: `test_odd_forms_are_rejected_without_an_exception` (includes `+7`, `%207`, a 4400-digit value, a Unicode digit, `7%0A`, `%ZZ`).
- Error text: the 400 body is one fixed string and contains no patron or phone data. Tests: `test_bad_windows_return_the_fixed_400_without_patron_or_phone`, `test_rejection_message_does_not_echo_the_input`.
- Pickup errors still echo only the hold id, as before (`_pickup`). They contain no phone.

Notes (no change needed):

- N-2: the overdue endpoint returns patron phone numbers with no access control, as decided (Decision 10, NFR-5, DR-12). `serve()` binds to `127.0.0.1` by default (`HOST` in `server.py`). A caller who passes another `host` would expose phones. That is the agreed assumption.
- `git status` lists `__pycache__/*.pyc` files as untracked. They hold no secrets, but they should not be committed. Raise this at Step 8.

**Result: pass.**

---

## Error Handling

**Question:** Are bad input, a missing hold, and an empty overdue list handled gracefully?

**Answer:** Yes. None of the three paths can raise an uncaught exception.

- Bad input: any invalid `window` returns `400` with `{"error": "window must be a whole number from 1 to 365."}` (`_overdue`). A bad `readySince` on a record does not fail the request. The hold is left out and the other holds are returned (`Catalog._parse_ready_since`). Tests: `test_unparseable_ready_since_still_gives_200_for_the_other_holds`, `test_odd_forms_are_rejected_without_an_exception`.
- Missing hold: the existing pickup path is unchanged. Unknown id gives 404 and a second pickup gives 409 (`_pickup`). Tests: `test_unknown_hold_returns_404`, `test_pickup_marks_the_hold_and_rejects_a_second_pickup`. On the page, `pickup()` refreshes the active view for 404 and 409 and then shows the error (`index.html`, DR-5).
- Empty overdue list: HTTP 200 with `holds: []` (`test_large_window_returns_an_empty_list`). The page shows `No holds have waited more than N days.` (`renderOverdue`).
- Path variants keep the existing 404 (`test_overdue_path_variants_keep_the_existing_404`).
- The page handles an overdue error by clearing the table and heading and showing only the error (`loadOverdue`). A failed fetch shows `API unreachable` through the click handlers.

Notes (no change needed):

- N-3: `pickup()` in `index.html` has no `try/catch` around `fetch`. If the network call itself fails, the promise rejects unhandled and the button stays disabled. This is a transport failure, not one of the three named cases. The page already behaves this way for the existing list action, so I treat it as outside this story.
- N-4: `Catalog._text_or_not_found` calls `.strip()`, so a non-string `title`, `patron`, or `phone` would raise `AttributeError`. The `Hold` model types these as strings, and the design only requires `None` and blank handling. No change needed.

**Result: pass.**

---

## Test Coverage

**Question:** Do tests cover the happy path AND the 'Not Found' / missing-field edge cases?

**Answer:** Yes for the server and the data. The page script is covered by markup checks only, as agreed in DR-6.

- Happy path: `test_lists_a_long_waiting_hold_with_days_waiting_and_phone`, `test_seed_data_lists_only_h1042_with_window_7`, `test_default_window_lists_h1042_with_days_waiting_and_phone`.
- `Not Found` and missing fields: `test_blank_phone_is_not_found` (`None`, empty, whitespace), `test_blank_title_and_patron_are_not_found`, `test_window_1_includes_a_hold_with_no_phone_as_not_found`, `test_missing_or_blank_ready_since_is_left_out_without_error` (`None`, empty, whitespace), `test_unparseable_ready_since_is_left_out_and_others_are_returned`, `test_ready_since_later_than_today_is_left_out`.
- Edges: window boundaries 7 and 8 days, `1`, `365`, `007`, `+7`, `%207`, repeated key, long digit strings, `window=` and `window`, the empty list, sort order and ties, `ShelfApp` with no `today`, a date, and a callable, and a callable resolved once per request.
- Regression for FR-12 and AC-11: the unchanged-list tests and the original `HoldShelfTests` are kept as they were.
- Page: `DeskPageTests` checks the API path, the agreed texts, the window input attributes, the existing list and pickup calls, `textContent`, and the absence of `innerHTML` and `console.`.

Gaps (recorded, no fix needed now):

- N-5: page behavior for FR-10, FR-11, AC-8 (page message), and AC-10 (page refresh) is not exercised by `unittest`. DR-6 agreed this. The `verifier` must run the five-item manual checklist in `artifacts/architect/architecture.md` (Known Limitations) and record it.
- N-6: no test goes through the real `ThreadingHTTPServer` handler (`_handler_for`). The existing tests also use `ShelfApp.handle` directly, so this matches the current approach.

**Result: pass.**

---

## Code Clarity

**Question:** Are function names self-explanatory? Is logic easy to follow without comments?

**Answer:** Yes. Names state the fact they collect or the failure they handle:

- `list_overdue_holds`, `to_overdue_dict`, `_parse_ready_since`, `_text_or_not_found` (`catalog.py`)
- `_parse_window`, `_current_today`, `_overdue`, `WINDOW_ERROR`, `DEFAULT_WINDOW_DAYS`, `MAX_WINDOW_DAYS` (`server.py`)
- `loadOverdue`, `renderOverdue`, `refreshActiveView`, `clearOverdueView`, `lastLoadedWindow` (`index.html`)

Each function is short and does one thing. The selection rule reads in order: status, date, days. Docstrings are short and say what is returned, including the rule that a bad `readySince` is left out. Test names state the case.

Notes (no change needed):

- N-7: `_parse_window` is a static method of `ShelfApp`, not a module function (design review note DR-9, not an agreed decision). Tests call `ShelfApp._parse_window` directly and it works.
- N-8: the `MAX_WINDOW_TEXT_LENGTH = 10` cap has no comment explaining why. The reason is in the design review (DR-2). Optional.

**Result: pass.**

---

## DRY Principle

**Question:** Is there duplicated logic that could be refactored into a shared function?

**Answer:** Mostly no. The server side shares one blank-to-`Not Found` helper (`Catalog._text_or_not_found`) for `phone`, `title`, and `patron`, and one `NOT_FOUND` constant. The page shares `refreshActiveView()` between both views and `pickup()`. Some small duplication is left in `index.html`.

**Fix item F-1 (non-blocking, should-fix):**

- `render` and `renderOverdue` in `index.html` each build a row, write cells with `textContent`, and build the same `Mark picked up` button with the same `pickup(hold.id, button)` handler. The code could share one `pickupButton(hold)` function and one `appendCells(row, values)` function.
- In `pickup()`, `showError(text)` is called in the 404/409 branch and again in the generic branch. The two branches differ only in the refresh and the button re-enable.
- `textOrNotFound` in `index.html` repeats the server's blank-to-`Not Found` rule. Keeping it is a defensible second guard for the page, but the `"Not Found"` text is then in two places. Optional.

Impact: none on behavior. The duplication is small and the tests do not depend on it. I do not recommend fixing it before Step 7 unless the user wants it. If the user agrees, the `implementer` makes the change as a separate task and the tests must still pass.

**Result: fix (non-blocking).** This does not block verification.

---

## Dependency Safety

**Question:** Are any known-vulnerable package versions in use?

**Answer:** No. The application and the tests import only the Python standard library: `dataclasses`, `datetime`, `re`, `json`, `http.server`, `urllib.parse`, `pathlib`, `collections.abc`, and `unittest` (`catalog.py`, `server.py`, `test_holdshelf.py`). The repository has no `requirements*.txt`, `pyproject.toml`, or `package.json` (searched). The page loads no external script, stylesheet, or font (`index.html`). So there is no third-party version to check.

Runtime note: the cached bytecode in `src/holdshelf/__pycache__` is for CPython 3.13. The code also works on the 3.9 floor in the architecture, since it uses `from __future__ import annotations` and `str.removeprefix`. The 10-character cap on the window text keeps `int()` clear of the 3.11 digit-limit exception.

**Result: pass.**

---

## Findings and decisions

| ID | Severity | Area | Finding | Needs a decision |
| --- | --- | --- | --- | --- |
| F-1 | should-fix (non-blocking) | DRY Principle | Duplicate row and pickup-button building in `index.html`, and a duplicated `showError` call in `pickup()` | Yes: fix now as a separate implementer task, or leave |
| N-1 | note | Correctness | Python 3.11+ `fromisoformat` accepts more date forms than `YYYY-MM-DD` | No |
| N-2 | note | Security | Phones are served without access control; the loopback bind is the safeguard | No |
| N-3 | note | Error Handling | `pickup()` does not catch a failed `fetch` (existing behavior) | No |
| N-4 | note | Error Handling | `_text_or_not_found` assumes a string or `None` | No |
| N-5 | note | Test Coverage | Page script has markup checks only; the verifier runs the manual checklist | No |
| N-6 | note | Test Coverage | No test through the real HTTP handler | No |
| N-7 | note | Code Clarity | `_parse_window` is a static method on `ShelfApp` | No |
| N-8 | note | Code Clarity | `MAX_WINDOW_TEXT_LENGTH` has no explaining comment | No |

Open blockers: none. Step 7 may start once the user accepts this review.

## Assumptions

- The approved tasks are T1 to T4 as named in the brief. `artifacts/planner/impl-plan.md` was not re-read for task text. Task-to-file mapping follows the brief.
- The tests pass. This was not confirmed here (see "Test run" at the top).
- `git` state was not checked beyond the status given at the start of the session, so which parts of `src/holdshelf` existed before this story is taken from the architecture and design review, not from a diff.
