# Implementation plan: KAN-3 Show holds that have waited past the pickup window

Inputs (approved):

- `artifacts/requirements-agent/requirements.md`
- `artifacts/architect/architecture.md` (updated with the agreed design review decisions)
- `artifacts/design-reviewer/design-review.md` (DR-1 to DR-6, DR-8, DR-11 agreed; DR-7 test gaps assigned to tasks below)

The plan extends `src/holdshelf` and adds tests to `tests/test_holdshelf.py`. It does not replace `GET /api/holds`, `POST /api/holds/{id}/pickup`, or the existing list on `/`. The existing `HoldShelfTests` cases stay unchanged in every task (`FR-12`, `AC-11`).

Test command for every task: `python -m unittest discover -s tests -v`. Tests that need a date use `today = date(2026, 11, 18)`.

## Task order

| Task | Title | Depends on | Free to start |
| --- | --- | --- | --- |
| T1 | Catalog overdue selection and `Not Found` fields | none | yes |
| T2 | `window` query parser and fixed 400 message | none | yes |
| T3 | `GET /api/holds/overdue` route and injectable `today` | T1, T2 | no |
| T4 | Long-waiting view on the desk page | T3 | no |

**First task free to start: T1.** T2 is also free and can follow T1 in either order, because the two touch different modules. Only one task is implemented at a time.

---

## T1 — Catalog overdue selection and `Not Found` fields

**Outcome:** `Catalog.list_overdue_holds(window_days, today=None)` returns the ready holds that waited strictly longer than the window, with `daysWaiting`, `Not Found` for a blank phone, title, or patron, and the agreed sort order. A missing, blank, or unparseable `readySince` leaves the hold out without an error.

**Files touched:**

- `src/holdshelf/catalog.py`
- `tests/test_holdshelf.py` (new test class, for example `OverdueCatalogTests`)

**Depends on:** none.

**Work:**

1. Change only the annotation of `Hold.ready_since` to `str | None`. The field stays required, in the same position, with no default. `seed_holds()` and `Catalog.__init__` are unchanged (DR-4).
2. Add `Catalog._parse_ready_since(value) -> date | None`. It returns `None` for `None`, an empty string, a whitespace-only string, or a value that `date.fromisoformat` rejects with `ValueError` (DR-1, `AC-7`).
3. Add `Catalog._text_or_not_found(value) -> str`. It returns `"Not Found"` when the value is `None` or blank after `strip()`, otherwise the value unchanged (`FR-7`, DR-8).
4. Add `Catalog.to_overdue_dict(hold, days_waiting) -> dict` with exactly `id`, `title`, `patron`, `readySince`, `phone`, `daysWaiting`. `phone`, `title`, and `patron` go through `_text_or_not_found` (`FR-6`, `FR-7`, DR-8).
5. Add `Catalog.list_overdue_holds(window_days: int, today: date | None = None) -> list[dict]`. `today` defaults to `date.today()`. It accepts only a `date`; the callable form stays on `ShelfApp` (DR-10). A hold is included when `status == "ready"`, the parsed `readySince` is not `None`, and `(today - ready_date).days > window_days` (`FR-4`, `FR-5`, `AC-4`). Results sort by `(-daysWaiting, id)` using plain string order for `id` (`FR-8`, DR-14).
6. Do not change `list_holds`, `to_dict`, or `mark_picked_up`.

**Tests to add (happy path and `Not Found` / missing-field cases):**

- A hold ready since `2026-11-02` with window 7 is listed with `daysWaiting` 16 and `phone` `555-0142` (`AC-1`).
- A ready hold at 2 days and a `picked-up` hold are not listed with window 7 (`AC-2`).
- A fixture with holds at exactly 7 days (`2026-11-11`) and 8 days (`2026-11-10`): window 7 lists only the 8-day hold (`AC-4`, DR-7 item 9).
- A ready hold with `ready_since=None` and one with `""` are left out without error (`AC-7`).
- A whitespace-only `readySince` (`"   "`) is left out (DR-7 item 2).
- An unparseable `readySince` (`"soon"`, `"11/02/2026"`) is left out without error, and the other holds are still returned (DR-1, DR-7 item 1).
- A `readySince` later than today (`2026-11-20`) is left out (DR-7 item 3).
- `phone` of `None`, `""`, and `"   "` each give `"Not Found"` (`FR-7`, `AC-3`, DR-7 item 6).
- `title` and `patron` of `None`, `""`, or whitespace give `"Not Found"` in the overdue item (DR-8).
- Items sort by `daysWaiting` descending, then `id` ascending, including two holds with the same `daysWaiting` (`AC-9`).
- No qualifying hold returns `[]` (`AC-8`).
- Each item has exactly the six keys of `FR-6`, and no `status` key.
- `list_holds()` output is the same before and after `list_overdue_holds()` runs, and `None` phone stays `None` there (`AC-11`, DR-7 item 7).

**Definition of done:**

- All tests above pass, and the existing `HoldShelfTests` pass unchanged.
- A ready hold with no phone returns `"Not Found"` from `list_overdue_holds`.
- A hold with an unparseable `readySince` does not raise and is not listed.
- `catalog.py` contains no `print` or `logging` call.

---

## T2 — `window` query parser and fixed 400 message

**Outcome:** A parser turns the query string into a valid window of 1 to 365, defaults to 7 when `window` is absent, and rejects every other form with one fixed message that echoes no input.

**Files touched:**

- `src/holdshelf/server.py`
- `tests/test_holdshelf.py` (new test class, for example `WindowParsingTests`)

**Depends on:** none.

**Work:**

1. Add `ShelfApp._parse_window(query: str) -> tuple[int | None, str | None]` as named in the architecture. It uses no instance state, so it may be a `@staticmethod`; it can then be tested alone (DR-9 note).
2. Define the default (7), the upper bound (365), and the fixed message `window must be a whole number from 1 to 365.` once, as module constants (DR-9 note, DR-3).
3. Parse with `urllib.parse.parse_qs(query, keep_blank_values=True)`.
   - `window` absent: return `(7, None)` (`FR-2`, `AC-6`).
   - More than one `window` value: reject (DR-2).
   - Empty value (`?window=` or `?window`): reject (`FR-3`, `AC-5`).
   - Value longer than about 10 characters: reject before conversion (DR-2).
   - Value that does not `re.fullmatch` `-?[0-9]+`: reject. This rejects `+7`, `%207`, `7.5`, `abc`, Unicode digits, and underscores (DR-2).
   - Converted value outside `1..365`: reject (`FR-3`).
   - Leading zeros are accepted: `007` gives 7 (DR-2).
   - Other query parameters are ignored (DR-2).
   - Every rejection returns `(None, "window must be a whole number from 1 to 365.")` (DR-3).
4. Do not wire the parser into a route in this task. `handle()` stays unchanged.

**Tests to add:**

- Empty query gives `(7, None)`; `window=7` gives `(7, None)` (`AC-6`).
- `window=1` and `window=365` are accepted (DR-7 item 4).
- `window=007` gives 7 (DR-2, DR-7 item 4).
- `window=0`, `-1`, `366`, `abc`, `7.5`, and an empty value are rejected (`AC-5`).
- `window=+7`, `window=%207`, `window=7%20`, `window=7&window=8`, `window=1_0`, a Unicode digit such as `%D9%A7`, and a 4400-digit value are rejected without an uncaught exception (DR-2, DR-7 item 4).
- `window=10&foo=bar` gives 10 (unknown parameters ignored).
- Every rejected case returns exactly `window must be a whole number from 1 to 365.`, and the message does not contain the supplied value (DR-3).

**Definition of done:**

- All tests above pass, and the existing `HoldShelfTests` pass unchanged.
- No input reaches `int()` unless it fully matches `-?[0-9]+` and is within the length cap.
- `GET /api/holds`, pickup, `/`, and the 404 fallback behave as before.

---

## T3 — `GET /api/holds/overdue` route and injectable `today`

**Outcome:** `GET /api/holds/overdue` validates `window` before reading any hold, returns `{"windowDays": n, "holds": [...]}` on success and `400 {"error": ...}` on a bad window. `ShelfApp` accepts an optional `today` so tests reproduce 18 November 2026.

**Files touched:**

- `src/holdshelf/server.py`
- `tests/test_holdshelf.py` (new test class, for example `OverdueEndpointTests`)

**Depends on:** T1 (`Catalog.list_overdue_holds`), T2 (`_parse_window`).

**Work:**

1. Change `ShelfApp.__init__` to `(self, catalog: Catalog | None = None, today: date | Callable[[], date] | None = None)`. `today` defaults to `date.today`. `ShelfApp(catalog)` and `serve()` keep working unchanged (`NFR-4`, DR-10).
2. Resolve `today` once per request into a `date` and pass that `date` to the catalog (DR-10).
3. In `handle()`, parse the target once with `urlparse`, keep `path = unquote(parsed.path)`, and add an exact match `method == "GET" and path == "/api/holds/overdue"`. Call `_parse_window(parsed.query)` before touching `self.catalog`. On failure return `400, {"error": message}`. On success return `200, {"windowDays": n, "holds": self.catalog.list_overdue_holds(n, today=current_today)}` (`FR-1`, `FR-3`, `FR-9`, `NFR-2`).
4. Keep the existing routes, their order relative to the new route, and their responses as they are (`FR-12`, DR-16).

**Tests to add:**

- Default window on 18 November 2026 with the seed data includes H-1042 with `daysWaiting` 16, `phone` `555-0142`, and `"windowDays": 7` (`AC-1`, `AC-6`).
- The same response leaves out H-1048 and H-0991 (`AC-2`).
- `window=1` includes H-1048 with `phone` `"Not Found"` (`AC-3`).
- Exactly 7 days excluded and 8 days included through the endpoint with window 7 (`AC-4`).
- `window=0`, `-1`, `366`, `abc`, `7.5`, empty, `+7`, and a repeated key each return 400 with the body exactly `{"error": "window must be a whole number from 1 to 365."}`. The body has only the `error` key and contains no patron name or phone (`AC-5`, DR-3, DR-7 item 5).
- A bad window does not read the catalog: use a catalog stub or spy whose `list_overdue_holds` fails the test if called (`NFR-2`).
- A large window (for example 365) with the test fixture returns 200 and `holds: []` (`AC-8`).
- Sort order through the endpoint (`AC-9`).
- After `POST /api/holds/H-1042/pickup`, the next `GET /api/holds/overdue` no longer lists H-1042 (`AC-10`).
- `GET /api/holds` returns the same payload before and after `GET /api/holds/overdue`, with no `daysWaiting` key and `None` phone kept (`AC-11`, DR-7 item 7).
- `ShelfApp(catalog)` with no `today` returns 200 from the overdue route; `ShelfApp(catalog, today=date(...))` and `ShelfApp(catalog, today=lambda: date(...))` both give the AC-1 result (DR-7 item 8).
- Route regressions: `POST /api/holds/overdue/pickup` returns the existing 404 for hold `overdue`; `GET /api/holds/overdue/` with a trailing slash returns the existing 404 fallback (DR-16).
- An unparseable `readySince` in the catalog still gives 200 for the other holds (DR-1).

**Definition of done:**

- All tests above pass, and the existing `HoldShelfTests` pass unchanged.
- A ready hold with no phone returns `Not Found` from `GET /api/holds/overdue`.
- A bad window returns the fixed 400 message before any hold is read.
- `server.py` adds no `print` or logging; `log_message` stays a no-op.

---

## T4 — Long-waiting view on the desk page

**Outcome:** The page at `/` still loads the all-holds list first, and gains controls to show the long-waiting holds with a window input, the window heading, `daysWaiting` and `phone` columns, the empty-list message, the 400 error message, and the shared pickup action with a refresh.

**Files touched:**

- `src/holdshelf/static/index.html`
- `tests/test_holdshelf.py` (new test class, for example `DeskPageTests`)

**Depends on:** T3 (the page calls `GET /api/holds/overdue` and relies on its response and error contract).

**Work:**

1. Keep the initial load (`GET /api/health`, then `GET /api/holds`) and the existing all-holds table (`FR-12`, A-5).
2. Add view controls to switch between the full list and the long-waiting view, a number input with `min="1"`, `max="365"`, `step="1"`, `value="7"`, and a button to load the long-waiting view (`FR-10`).
3. Load with `fetch("/api/holds/overdue?window=" + encodeURIComponent(rawWindow))`. Read the input only when the librarian asks to load (DR-5).
4. On success, show `Holds waiting more than <windowDays> days` and a table with `id`, `title`, `patron`, `readySince`, `daysWaiting`, `phone`, and the pickup button. On `holds: []`, show `No holds have waited more than <windowDays> days.` Use the texts verbatim, including `1 days` (`FR-9`, `FR-10`, A-9).
5. On any error status, clear the overdue table and heading and show `payload.error` in `#message` with `.error` styling (`FR-11`, DR-5).
6. Keep `lastLoadedWindow` (the window of the last successful load) and a request counter that ignores an older response once a newer request has started (DR-5).
7. Add one `refreshActiveView()` used by both views and `pickup()`. After pickup 200, call it. After 404 or 409, call it, then show `payload.error`. In the long-waiting view it reloads with `lastLoadedWindow`, not the input value (DR-5, `AC-10`).
8. Render every hold field with `textContent`. Do not pass API data to `console.*`.
9. Do not add a new HTML page, build step, or browser test dependency (DR-6).

**Tests to add (markup-string assertions on `GET /`, DR-6):**

- The page contains `/api/holds/overdue`, `Holds waiting more than`, `No holds have waited more than`, and `Not Found`.
- The window input has `min="1"`, `max="365"`, and `value="7"`.
- The page still contains `Hold shelf`, `/api/holds`, and `/api/health` (the existing `test_page_loads_the_hold_api` passes unchanged, DR-16).
- The page contains `refreshActiveView` and `textContent`, and no `console.log`.

**Definition of done:**

- All tests above pass, and the full suite passes.
- The page shows `Not Found` for a hold with no phone in the long-waiting view (the API sends it; the page renders it as text).
- The manual page checklist below is ready for the `verifier` in Step 7. It is not run in this task.

**Manual page checklist for the verifier (DR-6, Known Limitations):**

1. Load the long-waiting view with the default window of 7 and confirm the heading, `daysWaiting`, and `phone` columns.
2. Enter `0`, load, and confirm the fixed 400 message is shown and the table and heading are cleared.
3. Use a window large enough to give an empty list and confirm `No holds have waited more than N days.`
4. Mark an overdue hold picked up and confirm the view refreshes and the hold is gone.
5. Confirm a hold with no phone shows `Not Found`.

The live server uses the real date, not 18 November 2026, so seeded holds look older on the live page. AC-1 to AC-4 are checked by the tests, not by the live page (DR-13).

---

## Blocked list

| Task | Blocked until | Reason |
| --- | --- | --- |
| T3 | T1 and T2 are done | The route calls `Catalog.list_overdue_holds` (T1) and `ShelfApp._parse_window` (T2). |
| T4 | T3 is done | The page calls `GET /api/holds/overdue` and depends on its 200 body and 400 error contract. |

Not blocked: T1 and T2.

## DR-7 test gaps, by task

| DR-7 item | Task |
| --- | --- |
| 1 Unparseable `readySince` left out | T1 (catalog), T3 (endpoint stays 200) |
| 2 Whitespace-only `readySince` left out | T1 |
| 3 `readySince` later than today left out | T1 |
| 4 `window=1`, `365`, `+7`, `%207`, `007`, repeated key | T2 (parser), T3 (endpoint 400) |
| 5 400 body has only `error`, no patron or phone | T3 |
| 6 Empty and whitespace-only phone give `Not Found` | T1 |
| 7 Overdue query changes no hold; `GET /api/holds` same before and after | T1, T3 |
| 8 `ShelfApp(catalog)` without `today`, and with a callable `today` | T3 |
| 9 Fixture with holds at exactly 7 and 8 days | T1, T3 |

## Assumptions

- **P-1:** `_parse_window` keeps the architecture name on `ShelfApp` (as a static method). Moving it to a module-level function (DR-9) is a note, not an agreed decision, so it is not done.
- **P-2:** The callable `today` is accepted only by `ShelfApp`; `Catalog.list_overdue_holds` accepts a `date` or `None`, matching the component signatures in the architecture (DR-10). A-3 in the architecture is not edited by this plan.
- **P-3:** All new tests go in `tests/test_holdshelf.py` as new test classes. The existing `HoldShelfTests` class is not edited.
- **P-4:** The server keeps binding to `127.0.0.1` by default; no task changes `serve()` (DR-12).

## Not Found

Carried from the requirements and not decided by this plan:

- Whether the window value is remembered between page visits: Not Found (not implemented).
- Exact page layout, labels, and button text beyond the verbatim texts: Not Found (the implementer picks plain labels).
- Access control: Not Found in the story; out of scope by Decision 10.
