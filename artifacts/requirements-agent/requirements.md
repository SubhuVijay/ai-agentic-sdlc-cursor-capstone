# Requirements: KAN-3 Show holds that have waited past the pickup window

Source: `docs/user-story.md` (Jira KAN-3, status To Do).

## Context and goal

The Lane Street Library hold shelf app in `src/holdshelf` already lists holds (`GET /api/holds`), marks them picked up (`POST /api/holds/{id}/pickup`), and serves a page at `/`. Librarians need to see which ready holds have waited past the pickup window, with the number of days waiting and the patron phone, so they can call those patrons and free the shelf.

This story adds a long-waiting view and an API endpoint on top of the existing app. It does not replace the list or the pickup action.

## Functional requirements

- **FR-1 Endpoint.** `GET /api/holds/overdue` returns the long-waiting holds as a JSON object: `{"windowDays": <n>, "holds": [ ... ]}`.
- **FR-2 Window parameter.** The endpoint reads an optional query parameter `window`. When omitted, the window is 7 days. A valid window is a whole integer from 1 to 365 inclusive.
- **FR-3 Window validation.** A `window` value that is not a whole integer, is zero or negative, is non-numeric (including an empty value), or is greater than 365 returns HTTP 400 with the JSON body `{"error": "<readable message>"}`. The endpoint does not return a list for an invalid window.
- **FR-4 Selection rule.** A hold is listed only when all of the following are true:
  - its `status` is `ready` (picked-up holds are never listed);
  - it has a `readySince` date;
  - its `daysWaiting` is strictly greater than `windowDays`.
- **FR-5 Days waiting.** `daysWaiting` is the number of whole calendar days from the `readySince` date to today. "Today" is the server's local calendar date.
- **FR-6 Item fields.** Each item in `holds` has `id`, `title`, `patron`, `readySince`, `phone`, and `daysWaiting`.
- **FR-7 Phone.** When the patron record has no phone, or the phone is empty or whitespace only, the item's `phone` is the string `Not Found`. The same text is shown on the page.
- **FR-8 Sort order.** Items are sorted by `daysWaiting` descending, then by `id` ascending.
- **FR-9 Empty result.** When no hold qualifies, the endpoint returns HTTP 200 with `holds` as an empty array. The page shows the message `No holds have waited more than N days.` where N is the current window.
- **FR-10 Page view.** The existing page at `/` gains a way to show only the long-waiting holds. This view:
  - loads `GET /api/holds/overdue` when the librarian asks for it;
  - has a number input for the window, defaulting to 7;
  - shows the window next to the result, for example `Holds waiting more than 7 days`;
  - shows each hold's `daysWaiting` and `phone`;
  - offers the existing pickup action for each hold, and refreshes the view after a pickup succeeds.
- **FR-11 Page errors.** When the endpoint returns HTTP 400, the page shows the `error` message from the response body.
- **FR-12 Existing behaviour.** `GET /api/health`, `GET /api/holds`, `POST /api/holds/{id}/pickup`, and the existing list on `/` behave exactly as they do now. `GET /api/holds` gains no `days` field, and its `phone` stays as it is.

## Non-functional requirements

- **NFR-1 Secrets and patron data.** Patron phone numbers and tokens are not written to logs, and no secret values appear in output. Errors name the problem (for example the bad window value) without echoing patron data.
- **NFR-2 Input validation.** The `window` value is validated on the server before any hold is read. The page does not need to be the only check.
- **NFR-3 Readable failures.** A bad window, a missing hold on pickup, and an empty overdue list return readable responses, not uncaught stack traces.
- **NFR-4 Testability.** The "today" date used for `daysWaiting` can be set in tests, so the example in the story can be reproduced.
- **NFR-5 Access control.** Not Found in the story. Decision 10 below: no login or access control is in scope.

## Acceptance criteria

- **AC-1.** Given the example data, on 18 November 2026 with the default window (7), `GET /api/holds/overdue` includes H-1042 (ready since 2 November 2026, Maya Chen, phone `555-0142`, `daysWaiting` 16).
- **AC-2.** The same request does not include H-1048 (ready since 16 November 2026, `daysWaiting` 2), and does not include H-0991 (already picked up).
- **AC-3.** With `window=1` on 18 November 2026, H-1048 is included with `phone` set to `Not Found`.
- **AC-4.** A hold ready for exactly 7 days is not listed with window 7. A hold ready for 8 days is listed.
- **AC-5.** `window` values `0`, `-1`, `366`, `abc`, `7.5`, and an empty value each return HTTP 400 with an `error` message.
- **AC-6.** An omitted `window` behaves as `window=7`, and the response has `"windowDays": 7`.
- **AC-7.** A ready hold with no `readySince` is not listed, and does not cause an error.
- **AC-8.** When no hold qualifies, the response is HTTP 200 with `holds: []`, and the page shows `No holds have waited more than N days.`
- **AC-9.** Items are ordered by `daysWaiting` descending, then `id` ascending.
- **AC-10.** From the overdue view, a librarian can mark a hold picked up with the existing action. The list then refreshes, and the hold no longer appears.
- **AC-11.** `GET /api/holds` and the pickup action return the same responses as before this story.

## Error and edge cases

- **Bad window value.** Non-integer, zero, negative, non-numeric, empty, or greater than 365: HTTP 400 with `{"error": "..."}`. The page shows the message (FR-11).
- **Missing hold.** The pickup action keeps its existing behaviour: unknown id returns 404, second pickup returns 409. The overdue view shows the readable error from the existing action.
- **Missing `readySince`.** The hold is left out of the overdue list (FR-4, AC-7). Recorded as a known limitation.
- **Empty overdue list.** HTTP 200 with `holds: []`, and the empty-result message (FR-9, AC-8).
- **Missing phone.** `Not Found` in the JSON and on the page. Empty or whitespace-only phone counts as missing (FR-7).
- **Not Found values in general.** Any field the story does not define stays `Not Found` in the artifacts. See the Not Found section.

## Out of scope

- Sending email or SMS to patrons.
- Connecting to the city library circulation system.
- Changing how a hold is marked picked up (the existing action is reused, not changed).
- Fines, renewals, and checkout.
- Login, roles, or any access control on the page or the endpoint.
- Changing `GET /api/holds`.

## Decisions taken from the user's answers

The user replied "proceed with default answers". Each decision below is a default chosen on the user's instruction, not a separately confirmed answer.

1. **Window.** Default 7 days. The librarian changes it on the page with a number input. The query parameter is `window` (for example `GET /api/holds/overdue?window=7`). An omitted `window` means 7.
2. **Valid window.** Whole integer 1 to 365. Other values return HTTP 400 with `{"error": "<readable message>"}`, and the page shows that message.
3. **Boundary.** "Waited past the window" means strictly longer than the window. A hold ready for exactly 7 days is not listed with window 7. A hold ready for 8 days is listed.
4. **Today.** The server's local calendar date. `daysWaiting` is the number of whole calendar days between the `readySince` date and today.
5. **Missing `readySince`.** Left out of the overdue list, because its wait cannot be determined. Recorded as a known limitation.
6. **Missing phone.** The string `Not Found` in the overdue JSON and on the page. Empty or whitespace-only phone counts as missing.
7. **Existing endpoints.** `GET /api/holds` and the pickup action stay exactly as they are: no `days` field, and phone unchanged.
8. **Overdue response.** Each item has `id`, `title`, `patron`, `readySince`, `phone`, `daysWaiting`. Sorted by `daysWaiting` descending, then `id`. The response object is `{"windowDays": <n>, "holds": [...]}`.
9. **Pickup from the view.** Yes. The librarian can mark an overdue hold picked up from this view with the existing pickup action, and the list refreshes afterward.
10. **Access control.** None. Login and access control are out of scope.
11. **Empty-result message.** `No holds have waited more than N days.`, where N is the current window. The page also shows the window next to the result, for example `Holds waiting more than 7 days`.

## Not Found

These are not defined by the story or the answers. They stay `Not Found` and must not be guessed in later steps.

- Whether the window value is remembered between page visits. Not Found.
- The exact wording of the 400 error message. Not Found; only the JSON key `error` and a readable message are specified.
- The behaviour when `readySince` is later than today. Not Found. FR-4 excludes it, because its `daysWaiting` is not greater than the window, but no test or message is specified.
- The behaviour when `readySince` cannot be parsed as a date. Not Found.
- The title or patron value when the record has none. Not Found.
- The exact page layout, labels, and button text for the long-waiting view. Not Found.

## Known limitations

- A ready hold with no `readySince` is never listed, so a librarian cannot see it in this view (FR-4).
- Holds with a missing phone show `Not Found` and cannot be called from the page.
- Whether the window is stored between visits is Not Found (see the Not Found section).
