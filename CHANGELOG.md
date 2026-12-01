# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added (KAN-3 long-waiting holds)

- `GET /api/holds/overdue?window=N` lists ready holds that have waited more than N days (default 7, whole number 1 to 365), sorted by `daysWaiting` descending then id. Each item has `id`, `title`, `patron`, `readySince`, `phone`, and `daysWaiting`. A missing phone shows `Not Found`. A bad `window` returns 400 with a fixed `{"error"}` message.
- The desk page in `src/holdshelf/static/index.html` has a long-waiting holds view with a window input, a `daysWaiting` and `phone` column, an empty-list message, and pickup that refreshes the view.
- Tests for the overdue query, the window check, the endpoint, and the page markup in `tests/test_holdshelf.py`.

### Known limitations (KAN-3)

- A ready hold with a missing, blank, or unparseable `readySince` is never listed.
- The page script is covered by markup tests only. The manual browser checklist has not been run.
- The row and pickup-button building in `index.html` is duplicated between the two views (review finding F-1, left as is).

### Changed

- Retargeted the workspace to the Lane Street Library hold shelf (HOLD-21), with the baseline hold-shelf app in `src/holdshelf`.
- Each sub-agent writes its markdown under `.cursor/artifacts/<sub-agent>/` instead of the repository root.

### Added

- `scripts/load_user_story.py` and `config/jira.example.json` load the story from Jira, Confluence, Word, or a local file into `docs/user-story.md`.
- Hooks block reads of `config/jira.local.json`.

## [0.1.0] - 2026-10-25

### Added

- Agentic SDLC workspace for the Lane Street Library hold shelf: agent instructions, prompts, skill, rules, and hooks.
- Hook tests for the SDLC status report, destructive-command guard, and secret-file guard.
