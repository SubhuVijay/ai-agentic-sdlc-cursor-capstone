# Architecture: KAN-3 Show holds that have waited past the pickup window

Input: `artifacts/requirements-agent/requirements.md` (approved).

## Overview

This architecture extends the existing Lane Street Library hold shelf application in `src/holdshelf` to add `GET /api/holds/overdue` and an in-page long-waiting holds view on `/`. All existing endpoints (`GET /api/health`, `GET /api/holds`, `POST /api/holds/{id}/pickup`) and the initial all-holds shelf view on `/` remain unchanged in contract and behavior (`FR-12`, `AC-11`, Decision 7).

---

## Component Diagram

```mermaid
flowchart LR
    Librarian(["Librarian (Browser)"])

    subgraph Browser["Single-Page Desk UI (src/holdshelf/static/index.html)"]
        AllView["All-Holds View\n(existing default table)"]
        OverdueView["Long-Waiting View\n(window input, summary, overdue table)"]
        PickupClient["Shared Pickup Action\n(POST /api/holds/{id}/pickup)"]
    end

    subgraph Server["HTTP Layer (src/holdshelf/server.py)"]
        HTTPHandler["ThreadingHTTPServer +\nBaseHTTPRequestHandler\n(log_message no-op)"]
        Router["ShelfApp.handle()\nRoute dispatcher"]
        WinValidator["ShelfApp._parse_window()\nValidate window 1..365\nbefore reading holds"]
        Clock["Today Provider\n(date.today default,\ninjectable in tests)"]
    end

    subgraph Domain["Domain & Store (src/holdshelf/catalog.py)"]
        Catalog["Catalog\nlist_holds()\nlist_overdue_holds(window_days, today)\nmark_picked_up(hold_id)"]
        HoldsStore[("In-memory Hold records\nseed_holds()")]
    end

    Librarian --> AllView
    Librarian --> OverdueView
    AllView -- "GET /api/health\nGET /api/holds" --> HTTPHandler
    OverdueView -- "GET /api/holds/overdue?window=N" --> HTTPHandler
    AllView --> PickupClient
    OverdueView --> PickupClient
    PickupClient -- "POST /api/holds/{id}/pickup" --> HTTPHandler

    HTTPHandler --> Router
    Router -- "GET /api/holds/overdue" --> WinValidator
    WinValidator -- "valid windowDays" --> Clock
    Clock --> Catalog
    Router -- "GET /api/holds\nPOST /api/holds/{id}/pickup" --> Catalog
    Catalog --> HoldsStore
```

---

## Components and Responsibilities

### 1. CLI Entry Point — `src/holdshelf/__main__.py`
- **Responsibility:** Starts the local HTTP server via `holdshelf.server.serve()`.
- **Changes:** None.

### 2. Domain Model and In-Memory Store — `src/holdshelf/catalog.py`
- **`Hold` dataclass & `seed_holds()`:**
  - Holds shelf attributes (`id`, `title`, `patron`, `ready_since`, `status`, `phone`).
  - Only the `ready_since` type annotation changes, to `str | None` (design review DR-4). The field stays required and keeps its position, with no default, so the argument order used by `seed_holds()`, `Catalog.__init__` and the existing tests is unchanged. `seed_holds()` data is unchanged. `from __future__ import annotations` is already present, so the annotation works on Python 3.9. Missing-`readySince` edge cases (`FR-4`, `AC-7`) are representable in test fixtures by passing `None` or an empty string.
- **`Catalog.list_holds()` & `Catalog.to_dict(hold)` (unchanged):**
  - Continues returning `id`, `title`, `patron`, `readySince`, `status`, and `phone` (keeping `None` as JSON `null` and adding no `daysWaiting` field, per `FR-12`, `AC-11`, Decision 7).
- **`Catalog.mark_picked_up(hold_id)` (unchanged):**
  - Marks a `ready` hold as `picked-up`, returning `"ok"`, `"missing"`, or `"already"`. Reused without modification by both the all-holds view and the long-waiting view (`FR-10`, `FR-12`, Decision 9).
- **`Catalog.list_overdue_holds(window_days: int, today: date | None = None) -> list[dict]` (new):**
  - Resolves `today` to `datetime.date.today()` (server local calendar date) when `today` is `None` (`FR-5`, `NFR-4`, Decision 4).
  - Evaluates each `Hold` in `self._holds.values()` and includes it only when all three conditions hold (`FR-4`, Decision 3, Decision 5):
    1. `hold.status == "ready"` (picked-up holds are excluded, `AC-2`);
    2. `hold.ready_since` is present, non-whitespace, and parses as a calendar date (`AC-7`). A small helper (for example `Catalog._parse_ready_since(value) -> date | None`) returns `None` for a missing, blank, whitespace-only, or unparseable value (it catches `ValueError` from `date.fromisoformat`). A hold whose helper result is `None` is left out of the list without raising an error (design review DR-1; the same rule as Decision 5);
    3. `days_waiting = (today - ready_date).days` is strictly greater than `window_days` (`days_waiting > window_days`, `AC-4`).
  - Serializes each matching hold via a dedicated helper (`Catalog.to_overdue_dict(hold, days_waiting)`) with exact fields:
    - `id`, `title`, `patron`, `readySince`, `phone`, `daysWaiting` (`FR-6`, Decision 8).
    - Applies one shared blank-to-`Not Found` rule through a single helper (for example `Catalog._text_or_not_found(value)`): if the value is `None` or `value.strip() == ""`, it emits `"Not Found"`; otherwise it emits the value unchanged. The helper is used for `phone` (`FR-7`, `AC-3`, Decision 6) and, by design review decision DR-8, for `title` and `patron` too.
  - Sorts matching items by `(-item["daysWaiting"], item["id"])` — `daysWaiting` descending, then `id` ascending (`FR-8`, `AC-9`, Decision 8).

### 3. HTTP Router, Input Validator, and Server — `src/holdshelf/server.py`
- **`ShelfApp.__init__(self, catalog: Catalog | None = None, today: date | Callable[[], date] | None = None)`:**
  - Preserves the single-argument `ShelfApp(catalog)` call pattern used by `serve()` and existing tests while adding an optional `today` parameter (`datetime.date` value or zero-argument callable returning `datetime.date`, defaulting to `datetime.date.today`) to satisfy `NFR-4`.
- **`ShelfApp.handle(self, method: str, target: str) -> tuple[int, object]`:**
  - Parses `parsed = urlparse(target)` and `path = unquote(parsed.path)`.
  - Preserves existing routes verbatim: `GET /api/health`, `GET /api/holds`, `POST /api/holds/{id}/pickup`, `GET /`, and the `404` fallback (`FR-12`, `AC-11`).
  - Adds route `GET /api/holds/overdue`:
    1. Validates query string via `self._parse_window(parsed.query)` **before** reading any hold from `self.catalog` (`NFR-2`).
    2. On invalid `window`, returns `400, {"error": message}` (`FR-3`, `AC-5`).
    3. On valid `window_days`, resolves `current_today` and returns `200, {"windowDays": window_days, "holds": self.catalog.list_overdue_holds(window_days, today=current_today)}` (`FR-1`, `FR-9`, `AC-1`–`AC-9`).
- **`ShelfApp._parse_window(query: str) -> tuple[int | None, str | None]` (new):**
  - Parses `query` with `urllib.parse.parse_qs(query, keep_blank_values=True)`.
  - If `"window"` is absent from the query parameters, returns `(7, None)` (`FR-2`, `AC-6`, Decision 1).
  - If `"window"` is present (window grammar agreed in design review DR-2):
    - Rejects multiple `"window"` parameters (e.g., `?window=7&window=8`) or the empty string `""` (e.g., `?window=` or `?window`).
    - Requires the whole value to match `-?[0-9]+` using `re.fullmatch` (not `$`, which allows a trailing newline, and not bare `int()` or `str.isdigit()`, which accept Unicode digits, underscores, and surrounding whitespace). The value is capped at about 10 characters before conversion, so `int()` never sees a very long digit string. This rejects whitespace (including `%207`), `+7`, decimals such as `7.5`, and non-numeric text such as `abc`. Leading zeros are accepted: `007` is read as `7`.
    - Requires `1 <= value <= 365` (rejecting `0`, negative integers such as `-1`, and values `> 365` such as `366`).
    - Ignores every query parameter other than `window`.
    - Returns `(None, message)` on any check failure, where `message` is one fixed string for every invalid case: `window must be a whole number from 1 to 365.` The message does not echo the supplied value and does not reference hold or patron data (design review DR-3; `FR-3`, `NFR-1`, `NFR-3`, Decision 2).
- **`_handler_for(app)` & `serve()` (unchanged):**
  - Encodes `str` payloads as `text/html; charset=utf-8` and dict payloads as `application/json`, with request logging silenced.

### 4. Desk Page UI — `src/holdshelf/static/index.html`
- **View Mode Controls & Window Input:**
  - Retains the initial load behavior (`GET /api/health` followed by `GET /api/holds`) and renders the existing all-holds table (`Hold`, `Title`, `Patron`, `Ready since`, `Status`, action) by default (`FR-12`, `AC-11`).
  - Adds view controls allowing the librarian to switch between the full shelf list and the long-waiting view, alongside a `<input type="number">` for the pickup window initialized to `7` (`min="1"`, `max="365"`, `step="1"`, `value="7"`) and an action button to load/refresh the overdue view (`FR-10`, Decision 1).
- **Overdue View Rendering:**
  - Calls `fetch("/api/holds/overdue?window=" + encodeURIComponent(rawWindow))` via JavaScript so server-side `400` responses are handled uniformly rather than blocked only by HTML form submission (`NFR-2`, `FR-11`).
  - Displays the active window summary adjacent to the table when overdue results load, e.g., `Holds waiting more than <windowDays> days` (`FR-10`, Decision 11).
  - Updates table headers/columns in overdue mode to display `id`, `title`, `patron`, `readySince`, `daysWaiting`, `phone` (`"Not Found"` when missing), and the pickup button (`FR-6`, `FR-7`, `FR-10`).
  - When `holds` is empty (`[]`), renders `No holds have waited more than <windowDays> days.` (`FR-9`, `AC-8`, Decision 11).
  - When the API returns HTTP `400` (or another error status), renders `payload.error` inside `#message` with `.error` styling, and clears the overdue table and the window heading so only the error is shown (design review DR-5; `FR-11`, `NFR-3`).
  - Keeps the window of the last successful load in a variable (`lastLoadedWindow`). The window input value is read only when the librarian asks to load the view (DR-5).
  - Uses a request counter so a response from an older overdue request is ignored when a newer request has started (DR-5).
- **Shared Pickup Flow:**
  - `pickup(id, button)` continues posting to `POST /api/holds/{id}/pickup`. One shared function, `refreshActiveView()`, refreshes whichever view is currently active (`loadOverdue(lastLoadedWindow)` in the long-waiting view, `loadHolds()` in the all-holds view). Both views and `pickup()` use it (DR-5).
  - After `200 OK`, `pickup()` calls `refreshActiveView()`, removing the picked-up hold from the overdue list (`FR-10`, `AC-10`, Decision 9). The refresh uses `lastLoadedWindow`, not the current input value, so an unapplied edit in the input cannot cause a 400 right after a successful pickup.
  - After `404` or `409`, `pickup()` also calls `refreshActiveView()` so the stale row disappears, then shows `payload.error` in `#message` (DR-5, a small extension of `FR-10`).
- **Page verification (DR-6):** The page script cannot be run by `unittest`. The test suite asserts key strings in the served page (see Automated Tests), and the `verifier` runs a manual page checklist (see Known Limitations).

### 5. Automated Tests — `tests/test_holdshelf.py`
- Preserves existing `HoldShelfTests` cases unchanged and adds test methods covering `GET /api/holds/overdue` and `/` markup with an injected `today = date(2026, 11, 18)`:
  - Default window (`7`) and explicit `window` values (`AC-1`, `AC-2`, `AC-3`, `AC-6`).
  - Strict `>` boundary (`7` days excluded vs `8` days included for `window=7`, `AC-4`).
  - Invalid `window` values (`0`, `-1`, `366`, `abc`, `7.5`, empty `?window=`, `AC-5`).
  - Missing/blank `readySince` excluded without error (`AC-7`), an unparseable `readySince` (for example `"soon"`) excluded without error (DR-1), and missing/empty/whitespace `phone` mapped to `"Not Found"` (`FR-7`, `AC-3`).
  - Blank or missing `title` and `patron` mapped to `"Not Found"` in the overdue payload (DR-8).
  - Window grammar (DR-2): `007` accepted as `7`; `+7`, `%207` (whitespace), and a repeated `window` key rejected with `400`; unknown query parameters ignored.
  - Fixed 400 message (DR-3): the body is `{"error": "window must be a whole number from 1 to 365."}`, with no echo of the supplied value and no patron or phone data.
  - Served-page markup strings (DR-6): `/api/holds/overdue`, `Holds waiting more than`, `No holds have waited more than`, `Not Found`, and the window input attributes `min="1"` and `max="365"`, alongside the existing page assertions.
  - Sort order `daysWaiting` desc then `id` asc (`AC-9`), empty overdue list (`AC-8`), pickup removing hold from subsequent overdue query (`AC-10`), and unchanged `GET /api/holds` payload (`AC-11`).

---

## Technology Choice and Why It Fits

| Layer | Technology | Why It Fits the Requirements |
| --- | --- | --- |
| Backend runtime & HTTP | Python 3.9+ standard library (`http.server`, `urllib.parse`, `json`) | Matches `src/holdshelf/server.py` ("The standard library is the only dependency"), `README.md` prerequisites, and `.github/workflows/ci.yml` (which runs `unittest` without installing external packages). Avoids third-party dependency vulnerabilities. |
| Date arithmetic & domain | Python standard library (`dataclasses`, `datetime.date`) | `date.today()` provides the server's local calendar date (`FR-5`), `date.fromisoformat()` parses ISO dates deterministically, and `(today - ready_date).days` computes exact whole calendar days without timezone/DST drift. Easy to inject `date(2026, 11, 18)` in tests (`NFR-4`). |
| Frontend UI | Vanilla HTML5, CSS, and JavaScript (`fetch`, DOM `createElement` / `textContent`) in `src/holdshelf/static/index.html` | Extends the existing single-file desk page with zero build step or external assets, preserves existing `/` tests, supports in-place view switching and `POST /api/holds/{id}/pickup` reuse, and prevents DOM XSS via `textContent`. |
| Test runner | Python `unittest` (`python -m unittest discover -s tests -v`) | Directly integrates with existing hold-shelf, hook, run-log, and CI test suite. |

---

## Data Flow

### 1. Load Long-Waiting Holds (Happy Path and Empty List)
1. **Librarian action:** On `/`, the librarian opens the long-waiting holds view (with default window `7` or a chosen number in the window input) and triggers loading.
2. **Browser request:** JavaScript clears `#message` and sends `GET /api/holds/overdue?window=<value>` (or `GET /api/holds/overdue` when using the default endpoint contract directly).
3. **Server validation (`ShelfApp._parse_window`):** `ShelfApp.handle` extracts the query string and validates `window` as a whole integer in `1..365` using the DR-2 grammar (or defaults to `7` if `window` is omitted) **before** calling `Catalog` (`FR-2`, `NFR-2`).
4. **Domain query (`Catalog.list_overdue_holds`):** `ShelfApp` resolves `today` and calls `catalog.list_overdue_holds(window_days, today=today)`. `Catalog` filters for `status == "ready"`, a `ready_since` that is present and parses as a date (a missing, blank, or unparseable value leaves the hold out without error), and `daysWaiting > window_days`. It replaces a missing or blank `phone`, `title`, or `patron` with `"Not Found"`, and sorts by `(-daysWaiting, id)` (`FR-4`–`FR-8`).
5. **API response:** `Handler._respond` serializes HTTP `200` `application/json` with `{"windowDays": <n>, "holds": [...]}` (`FR-1`, `FR-9`).
6. **Page update:** Browser renders the window heading (`Holds waiting more than <windowDays> days`) and populates `#holds` with each item's `id`, `title`, `patron`, `readySince`, `daysWaiting`, `phone`, and `Mark picked up` button — or, if `holds` is empty, a single status row reading `No holds have waited more than <windowDays> days.` (`FR-9`, `FR-10`).

### 2. Invalid Window Value (HTTP 400 Error Path)
1. **Librarian / API caller action:** Submits an invalid window (e.g., `0`, `-1`, `366`, `abc`, `7.5`, or empty `?window=`).
2. **Server validation:** `ShelfApp._parse_window` rejects the parameter before reading `Catalog` and returns `400, {"error": "window must be a whole number from 1 to 365."}` (the one fixed message, DR-3; `FR-3`, `NFR-2`, `NFR-3`).
3. **Page update:** Browser sees `!response.ok`, reads `payload.error`, clears the overdue table and heading, and displays that message in `#message` (`FR-11`, DR-5).

### 3. Mark Hold Picked Up from the Long-Waiting View
1. **Librarian action:** Clicks `Mark picked up` next to an overdue hold.
2. **Browser request:** Disables the button and sends `POST /api/holds/{id}/pickup`.
3. **Server & domain update:** `ShelfApp._pickup` calls `Catalog.mark_picked_up(id)`.
   - If `"ok"`: transitions `hold.status` to `"picked-up"` and returns `200, {"hold": ...}`.
   - If `"missing"` or `"already"`: returns `404` or `409` with `{"error": ...}` (`NFR-3`).
4. **Page refresh:** On `200`, JavaScript calls `refreshActiveView()`, which re-runs the overdue load with `lastLoadedWindow` (the window of the last successful load, not the current input value); because the hold's status is now `"picked-up"`, `GET /api/holds/overdue` omits it and the refreshed table (or empty message) reflects its removal (`FR-10`, `AC-10`, DR-5). On `404`/`409`, JavaScript also calls `refreshActiveView()` so the stale row disappears, then displays `payload.error` in `#message` (DR-5).

---

## Keeping Secrets and Patron Phone Numbers Out of Logs

1. **HTTP Access Logs Disabled (`src/holdshelf/server.py`):** `BaseHTTPRequestHandler.log_message` in `_handler_for` is an explicit no-op (`return`). Neither request URLs/query strings nor response codes are written to `stdout` or `stderr`. Server startup prints only the static bind address (`Hold shelf at http://{host}:{port}`).
2. **No Domain or Payload Logging (`src/holdshelf/catalog.py`, `src/holdshelf/server.py`):** Neither `Catalog` nor `ShelfApp` calls `print` or `logging` with `Hold` instances, patron names, or patron phone numbers (`NFR-1`). Patron phone numbers exist only in in-memory `Hold` objects and in HTTP JSON responses consumed by the desk page.
3. **Redacted / Patron-Free Error Responses (`src/holdshelf/server.py`):**
   - Window validation executes before `Catalog` is accessed and reports only the invalid window problem, never patron fields (`NFR-1`, `NFR-2`).
   - Pickup errors (`400`, `404`, `409`) include at most the `hold_id` (matching existing behavior) and never include phone numbers.
   - Expected failure cases return controlled `(status, {"error": ...})` responses rather than uncaught exceptions whose traceback would be printed to `stderr` (`NFR-3`). An unparseable `readySince` is one of these cases: it is caught and the hold is left out (DR-1), so one bad record cannot fail the whole overdue request. The 400 message for a bad `window` is fixed text and does not echo the supplied value (DR-3).
4. **Complete Isolation from Credentials (`src/holdshelf/*`):** The application never reads `.env`, `os.environ` secrets, or `config/jira.local.json`. Jira/Confluence tokens remain confined to the offline `scripts/load_user_story.py` script and gitignored `config/jira.local.json`.
5. **Browser Console Hygiene (`src/holdshelf/static/index.html`):** Client scripts render hold fields solely into DOM nodes via `textContent` and never pass API responses or patron phone numbers to `console.log`, `console.warn`, or `console.error`.

---

## Not Found (Preserved from Requirements)

The following items are defined as `Not Found` in `artifacts/requirements-agent/requirements.md` and are intentionally not guessed by this architecture:

- Whether the pickup window value is remembered between page visits: `Not Found`.
- Exact wording of the HTTP 400 error message: `Not Found` (only JSON key `"error"` with a readable message naming the problem is specified).
- Special behavior when `readySince` is later than today: `Not Found` (`FR-4` excludes it naturally because `daysWaiting <= 0` is not `> windowDays`).
- Behavior when `readySince` cannot be parsed as a calendar date: `Not Found` in the requirements. Decided in design review DR-1: the hold is left out of the overdue list without error (see Assumptions A-7).
- Fallback `title` or `patron` value when a hold record has none: `Not Found` in the requirements. Decided in design review DR-8: the overdue payload emits the text `Not Found` (see Assumptions A-8).
- Exact page layout, labels, and button text for the long-waiting view: `Not Found`.
- Access control / authentication (`NFR-5`): `Not Found` in the story (out of scope per Decision 10).

---

## Assumptions

- **A-1 (In-memory session lifecycle):** Holds remain stored in the existing in-memory `Catalog` seeded by `seed_holds()` (or injected in tests) with no database or disk persistence, and the page holds the window input only in memory for the current browser view (persisting the window across page reloads is `Not Found`).
- **A-2 (ISO-8601 `readySince` calendar dates):** Non-empty `readySince` strings on `Hold` records follow the existing `YYYY-MM-DD` format used in `seed_holds()` and are parsed via `datetime.date.fromisoformat` (behavior for unparseable date strings remains `Not Found`).
- **A-3 (Injectable `today` clock on `ShelfApp` and `Catalog`):** Both `ShelfApp` and `Catalog.list_overdue_holds` default "today" to `datetime.date.today()` (the server's local calendar date per `FR-5`) and accept an optional `today` parameter (`date` or callable returning `date`) so unit tests can deterministically evaluate `2026-11-18` without patching global `datetime.date` (`NFR-4`).
- **A-4 (Strict single-parameter integer parsing for `window`):** When `window` appears in the query string, only a single value that fully matches `-?[0-9]+` (ASCII digits, capped at about 10 characters) and lies in `1..365` is accepted. Leading zeros are accepted (`007` is `7`). Whitespace, a `+` sign, a decimal point, an empty value, and a repeated `window` key are rejected. Other query parameters are ignored. Any rejected form returns HTTP `400` with one fixed message, before reading `Catalog` (`FR-2`, `FR-3`, `NFR-2`; DR-2, DR-3).
- **A-5 (Default `/` load preserved with in-page view toggle):** Loading `/` continues to render the existing all-holds shelf list first (`GET /api/health` and `GET /api/holds`) so existing desk behavior and tests stay intact (`FR-12`), while in-page controls switch to and refresh the long-waiting view (`GET /api/holds/overdue`) without adding new HTML pages or build tools (`FR-10`).
- **A-6 (Single-process local desk concurrency):** The app continues running as a single local `ThreadingHTTPServer` process against one in-memory `Catalog` instance without external locking or multi-process state synchronization, matching the existing `src/holdshelf` runtime model.
- **A-7 (Unparseable `readySince` is left out, DR-1):** A `readySince` that is missing, blank, whitespace-only, or not a valid calendar date makes the hold ineligible for the overdue list. No error is raised and the other holds are still returned.
- **A-8 (Blank title or patron is `Not Found`, DR-8):** In the overdue payload only, a `None`, empty, or whitespace-only `title` or `patron` is emitted as the text `Not Found`, through the same shared helper as `phone`. `GET /api/holds` is unchanged.
- **A-9 (Verbatim page texts, DR-11):** The texts `Holds waiting more than N days` and `No holds have waited more than N days.` are used verbatim, including `1 days` when the window is 1.

---

## Known Limitations

- **Hidden holds (DR-1, `FR-4`):** A ready hold whose `readySince` is missing, blank, or unparseable is never listed in the long-waiting view, so a librarian cannot see it there.
- **Page script not covered by unit tests (DR-6):** There is no browser test runner and no new dependency is added. The page script is checked by markup-string assertions in `tests/test_holdshelf.py` and by a manual checklist that the `verifier` runs and records in `artifacts/verifier/verification-report.md`:
  1. Load the long-waiting view with the default window of 7 and confirm the heading, `daysWaiting`, and `phone` columns.
  2. Enter `0` in the window input, load, and confirm the fixed 400 message is shown and the table and heading are cleared.
  3. Use a window large enough to give an empty list and confirm `No holds have waited more than N days.`
  4. Mark an overdue hold picked up and confirm the view refreshes and the hold is gone.
  5. Confirm a hold with no phone shows `Not Found`.
