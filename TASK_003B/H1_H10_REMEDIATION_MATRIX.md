# H1_H10_REMEDIATION_MATRIX.md

Code reviewed at `fcb6d1b2b3df8ae2f142e6a5e601afdecfb684dd`. Reviewer A final verdict: **PASS WITH DOCUMENTED LIMITATIONS** (temporal core); Reviewer B delta verdict: **PASS** (rights). Overall project remains `NOT_READY_BLOCKED` because H1/H5/H8 residuals, F6/F7/F11 query/legacy limitations, CI/push/merge and owner gates remain.

| Finding | Fix implemented | Regression evidence | Reviewer A status |
|---|---|---|---|
| H1 deferred commencement | system-time-aware gate + adjusted ordering + late-delay overlays; all provision-effect ops gated | `test_delayed_commencement_text_not_in_force_until_delay_date`, `test_conditional_commencement_does_not_apply_text`, `test_late_recorded_delay_preserves_prior_belief`, `test_late_delay_with_multiple_prior_ops_keeps_original_until_delay` | FIXED core; documented residuals: late conditional delay in direct queries, delay-at-base-start edge, correction-after-delay flagged conflict |
| H2 retroactive amendments | adjusted ordering by retroactive legal date in replay | `test_retroactive_effect_with_other_amendments` | PARTLY FIXED — public `order_operations`/`detect_conflicts` still use nominal effective date |
| H3 inverted intervals | guard in `_apply_operation` + instrument repeal; typed UNRESOLVED | `test_replace_before_base_start_is_unresolved_not_crash` | FIXED |
| H4 date precision | coarse YEAR/MONTH ranges in `LegalInterval.contains`; range-aware compare | `H4DatePrecision` tests + precision round-trip | FIXED (ordering of coarse ops remains anchor-based but fail-safe via contains=None) |
| H5 version tie-break | legal-start winner selection; true ties return no winner; overlap-aware system-axis conflict | `N1H5VersionSelection` tests | FIXED (overlapping diff-start returns flagged legal-start winner) |
| H6 conflicting versions | cross-slot baseline conflict detection; conflicting boundaries map to `CONFLICTING_SOURCES` | `H6Conflicts` tests | FIXED (scoped) |
| H7 partial repeal | affected text removed only; remainder preserved; instrument partial handled | `H7PartialRepeal` tests | FIXED (low residuals) |
| H8 APPLIED no-op | instrument-target and standalone correction ops are not APPLIED; empty/whitespace/non-string MOVE/SCOPE/RENUMBER guards validated+applied | `H3H8H9HonestStatuses`, `H8StandaloneAndF11Evidence` | FIXED for scoped paths (padded-valid values stored verbatim) |
| H9 input status | replay + standalone honour non-pending/invalid/conflicted input; already-applied ops not re-applied | `test_input_applied_status_is_not_reapplied`, `test_input_invalid_status_is_not_applied` | FIXED (low residuals) |
| H10 correction linkage | replay overlays set `correction_of_version_id`; SQLite round-trip | `C2CorrectionHistory` | FIXED for replay paths |
| N1 system-axis query | system-axis conflict detection uses latest-recorded candidates, not raw chain | `test_system_axis_without_legal_date_returns_latest_exact` | FIXED (subject to H5 diff-start residual) |
| C1 transaction reconstruction | preserved; retested after all changes | C1 tests in full suite | FIXED |
| C2 correction history | append-only overlays + predecessor refresh | 21+ C2 tests | PASS WITH DOCUMENTED LIMITATIONS |

Nothing silently downgraded. No invented legal interpretation. Synthetic only.
