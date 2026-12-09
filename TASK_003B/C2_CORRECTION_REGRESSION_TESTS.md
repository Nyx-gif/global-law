# C2_CORRECTION_REGRESSION_TESTS.md

Implemented and passing in `temporal-engine/tests/test_task003b_temporal_integrity.py::C2CorrectionHistory` (synthetic only):

- `test_correction_preserves_prior_system_belief`
- `test_as_of_transaction_excludes_future_correction`
- `test_correction_of_correction_chain`
- `test_correction_before_target_known_is_unresolved`
- `test_duplicate_correction_id_is_deterministic_and_not_applied`
- `test_parallel_corrections_latest_wins_current_provision`
- `test_effective_date_correction_keeps_legal_timeline_contiguous`
- `test_equal_timestamp_correction_chain_is_topological`
- `test_legacy_unknown_recorded_time_is_pending_at_as_of`
- `test_explicit_out_of_order_recorded_time_is_not_clamped`
- `test_downstream_version_is_flagged_after_predecessor_correction`
- `test_unsupported_non_text_correction_is_unresolved`
- `test_noop_correction_still_records_application`
- `test_operation_recorded_at_round_trips_through_sqlite_reopen`
- `test_predecessor_overlay_uses_latest_known_predecessor_text`
- `test_later_root_correction_refreshes_predecessor_overlay`
- `test_later_chain_correction_refreshes_predecessor_overlay`
- `test_transitive_downstream_is_flagged`
- `test_rejected_correction_metadata_matches_application`
- `test_correction_cycle_emits_conflict_applications`
- `test_replay_is_deterministic`

Reviewer A recheck on `a9e4132c5de6eb779933af00c799d4388329f405`: PASS WITH DOCUMENTED LIMITATIONS. Full temporal-engine suite at that code SHA: 373 passed.
