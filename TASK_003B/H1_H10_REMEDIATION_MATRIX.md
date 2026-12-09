# H1_H10_REMEDIATION_MATRIX.md

Code reviewed at `644d4fa0bbe7c300c5760738fa440910e8a0d9e0`. Reviewer A final verdict: **PASS WITH DOCUMENTED LIMITATIONS** (temporal core). Overall project remains `NOT_READY_BLOCKED` because H1/H5/H8 residuals, F6/F7/F11 query/legacy limitations, CI/push/merge and owner gates remain.

| Finding | Fix implemented | Regression evidence | Reviewer A status |
|---|---|---|---|
| H1 deferred commencement | commencement gate + adjusted legal ordering; conditional/conflicting gates fail closed | `test_delayed_commencement_text_not_in_force_until_delay_date`, `test_conditional_commencement_does_not_apply_text` | PARTLY FIXED — gate is system-time-blind for later-recorded delay ops and does not gate non-text ops |
| H2 retroactive amendments | adjusted ordering by retroactive legal date in replay | `test_retroactive_effect_with_other_amendments` | PARTLY FIXED — public `order_operations`/`detect_conflicts` still use nominal effective date |
| H3 inverted intervals | guard in `_apply_operation` + instrument repeal; typed UNRESOLVED | `test_replace_before_base_start_is_unresolved_not_crash` | FIXED |
| H4 date precision | coarse YEAR/MONTH ranges in `LegalInterval.contains`; range-aware compare | `H4DatePrecision` tests + precision round-trip | FIXED (ordering of coarse ops remains anchor-based but fail-safe via contains=None) |
| H5 version tie-break | same-recorded/same-start text ties return no winner; system-axis latest collapse | `test_same_recorded_conflicting_texts_do_not_pick_version_id_winner` | PARTLY FIXED — diff-start system-axis collapse remains flagged/limited |
| H6 conflicting versions | cross-slot baseline conflict detection; conflicting boundaries map to `CONFLICTING_SOURCES` | `H6Conflicts` tests | FIXED (scoped) |
| H7 partial repeal | affected text removed only; remainder preserved; instrument partial handled | `H7PartialRepeal` tests | FIXED (low residuals) |
| H8 APPLIED no-op | instrument-target and standalone correction ops are not APPLIED; phantom paths removed in replay | `H3H8H9HonestStatuses` | PARTLY FIXED — standalone renumber/move/scope empty-value guards remain |
| H9 input status | replay + standalone honour non-pending/invalid/conflicted input; already-applied ops not re-applied | `test_input_applied_status_is_not_reapplied`, `test_input_invalid_status_is_not_applied` | FIXED (low residuals) |
| H10 correction linkage | replay overlays set `correction_of_version_id`; SQLite round-trip | `C2CorrectionHistory` | FIXED for replay paths |
| N1 system-axis query | system-axis conflict detection uses latest-recorded candidates, not raw chain | `test_system_axis_without_legal_date_returns_latest_exact` | FIXED (subject to H5 diff-start residual) |
| C1 transaction reconstruction | preserved; retested after all changes | C1 tests in full suite | FIXED |
| C2 correction history | append-only overlays + predecessor refresh | 21+ C2 tests | PASS WITH DOCUMENTED LIMITATIONS |

Nothing silently downgraded. No invented legal interpretation. Synthetic only.
