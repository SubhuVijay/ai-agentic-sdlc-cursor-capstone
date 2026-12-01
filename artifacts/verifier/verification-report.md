# Verification report: KAN-3 Show holds that have waited past the pickup window

Inputs: `artifacts/code-reviewer/code-review.md` (no open blocker; F-1 left as is by the user) and `artifacts/requirements-agent/requirements.md`.

## Result

**PASS.** 104 of 104 tests passed. No content-quality failure was found. No code was changed in this step. The manual page checklist was **not executed in a browser** (see below).

## Command

```text
python -m unittest discover -s tests -v
```

Run from the repository root, outside the sandbox (the sandboxed shell returned no result). Exit code 0. The run includes the hook, run-log, story-loader, agent-config, and hold-shelf tests.

## Full output

PowerShell wrapped the first line in a `NativeCommandError` header because `unittest` writes to stderr. That header is omitted here. Long test lines wrapped by the console are joined. Everything else is as printed.

```text
test_agents_are_the_eight_sdlc_steps_plus_the_tracker (test_agents_config.AgentFileTests.test_agents_are_the_eight_sdlc_steps_plus_the_tracker) ... ok
test_each_agent_points_at_the_single_skill (test_agents_config.AgentFileTests.test_each_agent_points_at_the_single_skill) ... ok
test_each_sdlc_agent_names_its_step_section (test_agents_config.AgentFileTests.test_each_sdlc_agent_names_its_step_section) ... ok
test_every_agent_file_name_matches_its_frontmatter (test_agents_config.AgentFileTests.test_every_agent_file_name_matches_its_frontmatter) ... ok
test_skill_is_the_only_skill_file (test_agents_config.AgentFileTests.test_skill_is_the_only_skill_file) ... ok
test_tracker_names_its_skill_section (test_agents_config.AgentFileTests.test_tracker_names_its_skill_section) ... ok
test_hook_commands_point_at_files_that_exist (test_agents_config.HookMatcherTests.test_hook_commands_point_at_files_that_exist) ... ok
test_run_log_hooks_match_every_sdlc_agent_but_not_the_tracker (test_agents_config.HookMatcherTests.test_run_log_hooks_match_every_sdlc_agent_but_not_the_tracker) ... ok
test_agents_md_points_at_the_rule (test_agents_config.OrchestratorRuleTests.test_agents_md_points_at_the_rule) ... ok
test_orchestrator_rule_covers_delegation_tracker_and_approval (test_agents_config.OrchestratorRuleTests.test_orchestrator_rule_covers_delegation_tracker_and_approval) ... ok
test_orchestrator_rule_is_always_on (test_agents_config.OrchestratorRuleTests.test_orchestrator_rule_is_always_on) ... ok
test_orchestrator_rule_names_only_real_agents (test_agents_config.OrchestratorRuleTests.test_orchestrator_rule_names_only_real_agents) ... ok
test_skill_points_at_the_rule_without_repeating_it (test_agents_config.OrchestratorRuleTests.test_skill_points_at_the_rule_without_repeating_it) ... ok
test_tracker_does_not_change_an_existing_run (test_agents_config.TrackerLeavesRunLogAloneTests.test_tracker_does_not_change_an_existing_run) ... ok
test_tracker_start_and_stop_write_nothing (test_agents_config.TrackerLeavesRunLogAloneTests.test_tracker_start_and_stop_write_nothing) ... ok
test_cli_denies_dotenv (test_guard_secrets.GuardSecretsTests.test_cli_denies_dotenv) ... ok
test_project_files_are_allowed (test_guard_secrets.GuardSecretsTests.test_project_files_are_allowed) ... ok
test_secret_files_are_denied (test_guard_secrets.GuardSecretsTests.test_secret_files_are_denied) ... ok
test_cli_allows_git_status (test_guard_shell.GuardShellTests.test_cli_allows_git_status) ... ok
test_destructive_git_asks_for_confirmation (test_guard_shell.GuardShellTests.test_destructive_git_asks_for_confirmation) ... ok
test_env_example_read_is_allowed (test_guard_shell.GuardShellTests.test_env_example_read_is_allowed) ... ok
test_ordinary_git_commands_are_allowed (test_guard_shell.GuardShellTests.test_ordinary_git_commands_are_allowed) ... ok
test_push_of_current_branch_is_denied_only_on_main (test_guard_shell.GuardShellTests.test_push_of_current_branch_is_denied_only_on_main) ... ok
test_push_to_main_is_denied (test_guard_shell.GuardShellTests.test_push_to_main_is_denied) ... ok
test_secret_reads_are_denied (test_guard_shell.GuardShellTests.test_secret_reads_are_denied) ... ok
test_page_does_not_use_innerhtml_or_console_output (test_holdshelf.DeskPageTests.test_page_does_not_use_innerhtml_or_console_output) ... ok
test_page_keeps_the_existing_list_and_pickup_calls (test_holdshelf.DeskPageTests.test_page_keeps_the_existing_list_and_pickup_calls) ... ok
test_page_names_the_overdue_api_and_the_agreed_texts (test_holdshelf.DeskPageTests.test_page_names_the_overdue_api_and_the_agreed_texts) ... ok
test_page_shares_one_refresh_and_renders_with_text_content (test_holdshelf.DeskPageTests.test_page_shares_one_refresh_and_renders_with_text_content) ... ok
test_page_shows_the_overdue_columns (test_holdshelf.DeskPageTests.test_page_shows_the_overdue_columns) ... ok
test_window_input_has_the_agreed_bounds_and_default (test_holdshelf.DeskPageTests.test_window_input_has_the_agreed_bounds_and_default) ... ok
test_health (test_holdshelf.HoldShelfTests.test_health) ... ok
test_lists_holds_and_keeps_a_missing_phone_as_null (test_holdshelf.HoldShelfTests.test_lists_holds_and_keeps_a_missing_phone_as_null) ... ok
test_page_loads_the_hold_api (test_holdshelf.HoldShelfTests.test_page_loads_the_hold_api) ... ok
test_pickup_marks_the_hold_and_rejects_a_second_pickup (test_holdshelf.HoldShelfTests.test_pickup_marks_the_hold_and_rejects_a_second_pickup) ... ok
test_unknown_hold_returns_404 (test_holdshelf.HoldShelfTests.test_unknown_hold_returns_404) ... ok
test_unknown_path_returns_404 (test_holdshelf.HoldShelfTests.test_unknown_path_returns_404) ... ok
test_blank_phone_is_not_found (test_holdshelf.OverdueCatalogTests.test_blank_phone_is_not_found) ... ok
test_blank_title_and_patron_are_not_found (test_holdshelf.OverdueCatalogTests.test_blank_title_and_patron_are_not_found) ... ok
test_exactly_the_window_is_excluded_and_one_day_more_is_included (test_holdshelf.OverdueCatalogTests.test_exactly_the_window_is_excluded_and_one_day_more_is_included) ... ok
test_item_has_exactly_the_six_keys_and_no_status (test_holdshelf.OverdueCatalogTests.test_item_has_exactly_the_six_keys_and_no_status) ... ok
test_list_holds_is_unchanged_by_the_overdue_query (test_holdshelf.OverdueCatalogTests.test_list_holds_is_unchanged_by_the_overdue_query) ... ok
test_lists_a_long_waiting_hold_with_days_waiting_and_phone (test_holdshelf.OverdueCatalogTests.test_lists_a_long_waiting_hold_with_days_waiting_and_phone) ... ok
test_missing_or_blank_ready_since_is_left_out_without_error (test_holdshelf.OverdueCatalogTests.test_missing_or_blank_ready_since_is_left_out_without_error) ... ok
test_no_qualifying_hold_returns_an_empty_list (test_holdshelf.OverdueCatalogTests.test_no_qualifying_hold_returns_an_empty_list) ... ok
test_ready_since_later_than_today_is_left_out (test_holdshelf.OverdueCatalogTests.test_ready_since_later_than_today_is_left_out) ... ok
test_seed_data_lists_only_h1042_with_window_7 (test_holdshelf.OverdueCatalogTests.test_seed_data_lists_only_h1042_with_window_7) ... ok
test_skips_recent_and_picked_up_holds (test_holdshelf.OverdueCatalogTests.test_skips_recent_and_picked_up_holds) ... ok
test_sorts_by_days_waiting_descending_then_id (test_holdshelf.OverdueCatalogTests.test_sorts_by_days_waiting_descending_then_id) ... ok
test_unparseable_ready_since_is_left_out_and_others_are_returned (test_holdshelf.OverdueCatalogTests.test_unparseable_ready_since_is_left_out_and_others_are_returned) ... ok
test_all_holds_list_is_the_same_before_and_after_the_overdue_query (test_holdshelf.OverdueEndpointTests.test_all_holds_list_is_the_same_before_and_after_the_overdue_query) ... ok
test_bad_window_does_not_read_the_catalog (test_holdshelf.OverdueEndpointTests.test_bad_window_does_not_read_the_catalog) ... ok
test_bad_windows_return_the_fixed_400_without_patron_or_phone (test_holdshelf.OverdueEndpointTests.test_bad_windows_return_the_fixed_400_without_patron_or_phone) ... ok
test_callable_today_is_resolved_once_per_request (test_holdshelf.OverdueEndpointTests.test_callable_today_is_resolved_once_per_request) ... ok
test_default_window_leaves_out_recent_and_picked_up_holds (test_holdshelf.OverdueEndpointTests.test_default_window_leaves_out_recent_and_picked_up_holds) ... ok
test_default_window_lists_h1042_with_days_waiting_and_phone (test_holdshelf.OverdueEndpointTests.test_default_window_lists_h1042_with_days_waiting_and_phone) ... ok
test_exactly_7_days_is_excluded_and_8_days_is_included (test_holdshelf.OverdueEndpointTests.test_exactly_7_days_is_excluded_and_8_days_is_included) ... ok
test_large_window_returns_an_empty_list (test_holdshelf.OverdueEndpointTests.test_large_window_returns_an_empty_list) ... ok
test_overdue_path_variants_keep_the_existing_404 (test_holdshelf.OverdueEndpointTests.test_overdue_path_variants_keep_the_existing_404) ... ok
test_picked_up_hold_leaves_the_overdue_list (test_holdshelf.OverdueEndpointTests.test_picked_up_hold_leaves_the_overdue_list) ... ok
test_sorts_by_days_waiting_descending_then_id (test_holdshelf.OverdueEndpointTests.test_sorts_by_days_waiting_descending_then_id) ... ok
test_today_can_be_omitted_a_date_or_a_callable (test_holdshelf.OverdueEndpointTests.test_today_can_be_omitted_a_date_or_a_callable) ... ok
test_unparseable_ready_since_still_gives_200_for_the_other_holds (test_holdshelf.OverdueEndpointTests.test_unparseable_ready_since_still_gives_200_for_the_other_holds) ... ok
test_window_1_includes_a_hold_with_no_phone_as_not_found (test_holdshelf.OverdueEndpointTests.test_window_1_includes_a_hold_with_no_phone_as_not_found) ... ok
test_absent_window_defaults_to_7 (test_holdshelf.WindowParsingTests.test_absent_window_defaults_to_7) ... ok
test_edges_are_accepted (test_holdshelf.WindowParsingTests.test_edges_are_accepted) ... ok
test_explicit_window_is_read (test_holdshelf.WindowParsingTests.test_explicit_window_is_read) ... ok
test_leading_zeros_are_read_as_the_number (test_holdshelf.WindowParsingTests.test_leading_zeros_are_read_as_the_number) ... ok
test_odd_forms_are_rejected_without_an_exception (test_holdshelf.WindowParsingTests.test_odd_forms_are_rejected_without_an_exception) ... ok
test_other_parameters_are_ignored (test_holdshelf.WindowParsingTests.test_other_parameters_are_ignored) ... ok
test_out_of_range_and_non_integer_values_are_rejected (test_holdshelf.WindowParsingTests.test_out_of_range_and_non_integer_values_are_rejected) ... ok
test_rejection_message_does_not_echo_the_input (test_holdshelf.WindowParsingTests.test_rejection_message_does_not_echo_the_input) ... ok
test_blank_jira_token_is_rejected (test_jira_config.StorySourceTests.test_blank_jira_token_is_rejected) ... ok
test_confluence_storage_becomes_text (test_jira_config.StorySourceTests.test_confluence_storage_becomes_text) ... ok
test_example_config_has_no_token (test_jira_config.StorySourceTests.test_example_config_has_no_token) ... ok
test_file_source_does_not_need_a_token (test_jira_config.StorySourceTests.test_file_source_does_not_need_a_token) ... ok
test_flat_jira_config_strips_the_base_url (test_jira_config.StorySourceTests.test_flat_jira_config_strips_the_base_url) ... ok
test_missing_config_leaves_the_story_in_place (test_jira_config.StorySourceTests.test_missing_config_leaves_the_story_in_place) ... ok
test_missing_file_names_the_example (test_jira_config.StorySourceTests.test_missing_file_names_the_example) ... ok
test_word_document_becomes_markdown (test_jira_config.StorySourceTests.test_word_document_becomes_markdown) ... ok
test_active_run_is_reported (test_sdlc_context.GateReportTests.test_active_run_is_reported) ... ok
test_artifact_under_dot_cursor_does_not_pass_the_gate (test_sdlc_context.GateReportTests.test_artifact_under_dot_cursor_does_not_pass_the_gate) ... ok
test_cli_emits_additional_context (test_sdlc_context.GateReportTests.test_cli_emits_additional_context) ... ok
test_completed_planning_gates (test_sdlc_context.GateReportTests.test_completed_planning_gates) ... ok
test_missing_gates_point_at_requirements (test_sdlc_context.GateReportTests.test_missing_gates_point_at_requirements) ... ok
test_next_gate_is_the_first_missing_artifact (test_sdlc_context.GateReportTests.test_next_gate_is_the_first_missing_artifact) ... ok
test_root_level_artifact_does_not_pass_the_gate (test_sdlc_context.GateReportTests.test_root_level_artifact_does_not_pass_the_gate) ... ok
test_approve_rejects_an_unknown_step (test_sdlc_run.HookCliTests.test_approve_rejects_an_unknown_step) ... ok
test_bad_payload_still_allows (test_sdlc_run.HookCliTests.test_bad_payload_still_allows) ... ok
test_start_hook_always_allows (test_sdlc_run.HookCliTests.test_start_hook_always_allows) ... ok
test_stop_hook_returns_empty_object (test_sdlc_run.HookCliTests.test_stop_hook_returns_empty_object) ... ok
test_agent_start_creates_a_run_when_none_is_active (test_sdlc_run.RunFileTests.test_agent_start_creates_a_run_when_none_is_active) ... ok
test_agent_stop_records_summary_time_and_tokens (test_sdlc_run.RunFileTests.test_agent_stop_records_summary_time_and_tokens) ... ok
test_approve_marks_the_step (test_sdlc_run.RunFileTests.test_approve_marks_the_step) ... ok
test_approve_without_a_run_is_rejected (test_sdlc_run.RunFileTests.test_approve_without_a_run_is_rejected) ... ok
test_missing_story_id_is_not_found (test_sdlc_run.RunFileTests.test_missing_story_id_is_not_found) ... ok
test_missing_transcript_tokens_are_not_found (test_sdlc_run.RunFileTests.test_missing_transcript_tokens_are_not_found) ... ok
test_new_start_abandons_the_previous_run (test_sdlc_run.RunFileTests.test_new_start_abandons_the_previous_run) ... ok
test_non_sdlc_subagents_are_ignored (test_sdlc_run.RunFileTests.test_non_sdlc_subagents_are_ignored) ... ok
test_release_agent_done_completes_the_run (test_sdlc_run.RunFileTests.test_release_agent_done_completes_the_run) ... ok
test_report_lists_each_agent_with_time_and_tokens (test_sdlc_run.RunFileTests.test_report_lists_each_agent_with_time_and_tokens) ... ok
test_resumed_agent_counts_its_transcript_once (test_sdlc_run.RunFileTests.test_resumed_agent_counts_its_transcript_once) ... ok
test_secrets_in_the_summary_are_redacted (test_sdlc_run.RunFileTests.test_secrets_in_the_summary_are_redacted) ... ok
No config/jira.local.json. Using docs/user-story.md
Wrote C:\Users\SUBRAM~1\AppData\Local\Temp\tmpialknebn\user-story.md from C:\Users\SUBRAM~1\AppData\Local\Temp\tmpialknebn\story.docx
test_start_creates_a_datetime_named_file_with_state_and_events (test_sdlc_run.RunFileTests.test_start_creates_a_datetime_named_file_with_state_and_events) ... ok

----------------------------------------------------------------------
Ran 104 tests in 0.585s

OK
```

The two lines `No config/jira.local.json...` and `Wrote ...story.docx` come from the story-loader test and contain no secret.

Of the 104 tests, 47 are in `tests/test_holdshelf.py`: 6 `DeskPageTests`, 6 `HoldShelfTests`, 13 `OverdueCatalogTests`, 14 `OverdueEndpointTests`, and 8 `WindowParsingTests`. The other 57 are hook, run-log, story-loader, guard, and agent-config tests.

## Check against the requirements

Evidence is the test run above plus a direct call of `ShelfApp.handle` with `today = 2026-11-18` on the seed data (a throwaway script outside the repository; no file in the repository was changed by it).

| Check | Requirement | Result | Evidence |
| --- | --- | --- | --- |
| Existing `GET /api/health`, `GET /api/holds`, pickup, and the list on `/` unchanged | FR-12, AC-11 | pass | `HoldShelfTests` (original cases) and `test_list_holds_is_unchanged_by_the_overdue_query`, `test_all_holds_list_is_the_same_before_and_after_the_overdue_query` pass. `GET /api/holds` has no `days` field and the missing phone stays `null`. Pickup returned 200, then 409 on a second pickup, and 404 for `NOPE`. |
| Default window and shape | FR-1, FR-2, AC-1, AC-6 | pass | `GET /api/holds/overdue` returned 200, `windowDays` 7, one item: H-1042, Maya Chen, `555-0142`, `daysWaiting` 16. |
| Recent and picked-up holds excluded | FR-4, AC-2 | pass | H-1048 (2 days) and H-0991 (picked up) are absent with window 7. |
| Missing phone is `Not Found` | FR-7, AC-3 | pass | `window=1` lists H-1048 with `"phone": "Not Found"`. `test_blank_phone_is_not_found` covers `None`, empty, and whitespace. |
| Sort order | FR-8, AC-9 | pass | `window=1` order is H-1042 (16), H-1102 (6), H-1048 (2). Tie-break by id is covered by `test_sorts_by_days_waiting_descending_then_id`. |
| Boundary is strictly greater | FR-4, AC-4 | pass | `test_exactly_7_days_is_excluded_and_8_days_is_included`. |
| Bad window gives 400 `{"error"}` | FR-3, AC-5 | pass | `0`, `366`, `abc`, `7.5`, and empty each returned 400 with `{"error": "window must be a whole number from 1 to 365."}`. `-1` is covered by `test_bad_windows_return_the_fixed_400_without_patron_or_phone`. Edge `365` returned 200. |
| Validation before any hold is read | NFR-2 | pass | `test_bad_window_does_not_read_the_catalog`. |
| Empty list | FR-9, AC-8 (API) | pass | `window=365` returned 200 with `"holds": []`. After H-1042 was picked up, the default window returned `holds: []` (AC-10, API side). |
| Missing `readySince` | FR-4, AC-7 | pass | `test_missing_or_blank_ready_since_is_left_out_without_error`, `test_unparseable_ready_since_still_gives_200_for_the_other_holds`. |
| Item has exactly the six fields | FR-6 | pass | `test_item_has_exactly_the_six_keys_and_no_status`. |
| No secrets, tokens, or `.env` values | NFR-1 | pass | A search of `src/holdshelf` for `ATATT`, `token`, `password`, `secret`, `os.environ`, `.env`, `jira.local`, `print(`, `logging`, and `console.` found one match: the static bind-address `print` in `serve()`. `Handler.log_message` is a no-op. The 400 body is a fixed string with no input echoed. No `.env` or `config/jira.local.json` was opened in this step. |

Content-quality failures: none.

## Manual page checklist (from T4 and the architecture's Known Limitations)

**Not executed in a browser.** This sub-agent has no browser step in its brief and did not start a server or open the page. Only the markup assertions in `DeskPageTests` ran (they passed). Each item below is open for a person to run (`python -c "import sys; sys.path.insert(0, 'src'); from holdshelf.server import serve; serve()"`, then open `http://127.0.0.1:8765/`).

| # | Check | Requirements | Status |
| --- | --- | --- | --- |
| 1 | Load the long-waiting view with the default window of 7. Confirm the heading `Holds waiting more than 7 days`, the `daysWaiting` column, and the `phone` column. | FR-10, AC-1 | Not executed |
| 2 | Enter `0` in the window input and load. Confirm the fixed 400 message is shown and the table and heading are cleared. | FR-11, AC-5 | Not executed |
| 3 | Use a window large enough for an empty list (for example `365`). Confirm `No holds have waited more than 365 days.` | FR-9, AC-8 | Not executed |
| 4 | Mark an overdue hold picked up. Confirm the view refreshes and the hold is gone. | FR-10, AC-10 | Not executed |
| 5 | Use `window=1` and confirm a hold with no phone (H-1048) shows `Not Found`. | FR-7, AC-3 | Not executed |

## Known limitations carried forward

- **F-1 (DRY, non-blocking):** the user chose to leave the duplicated row and pickup-button building in `index.html` as is. It is not fixed.
- The page script has markup checks only (DR-6). Items 1 to 5 above are the only check of its behavior, and they are open.
- A ready hold with a missing, blank, or unparseable `readySince` is never listed (FR-4).
- A hold with no phone shows `Not Found` and cannot be called from the page.
- Phones are served with no access control (Decision 10). `serve()` binds to `127.0.0.1` by default.
- No test goes through the real `ThreadingHTTPServer` handler; tests call `ShelfApp.handle` directly (N-6).
- `src/holdshelf/catalog.py`, `server.py`, and `static/index.html` are untracked in git, so there is no baseline diff to prove the existing code is byte-for-byte unchanged. "Unchanged" rests on the retained original tests and the direct calls above.
- `__pycache__/*.pyc` files are untracked and must not be committed (Step 8).
- Python version: the run used the CPython 3.13 interpreter on this machine. Other versions were not run.

## Assumptions

- "Today" in the direct calls was fixed to 2026-11-18, as in the story's example.
- The test count (104) is from this run only.
