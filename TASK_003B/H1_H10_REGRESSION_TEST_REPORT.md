# H1_H10_REGRESSION_TEST_REPORT.md

Implemented and regression-tested on synthetic data. Code reviewed at `fcb6d1b2b3df8ae2f142e6a5e601afdecfb684dd`.

- Full temporal-engine suite: **409 passed** (`python3 -m compileall -q src tests` + `PYTHONPATH=src python3 -m unittest discover -s tests`).
- New/extended coverage in `tests/test_task003b_temporal_integrity.py` and `tests/test_query_api.py`:
  - H3 inverted interval, H8 honest statuses, H9 input status (`H3H8H9HonestStatuses`)
  - N1/H5 system-axis and tie handling (`N1H5VersionSelection`)
  - H4 precision (`H4DatePrecision`)
  - H6 conflicts (`H6Conflicts`)
  - H7 partial repeal (`H7PartialRepeal`)
  - H1/H2 commencement/retroactive (`H1H2CommencementRetroactive`)
  - F11 query registry evidence (`test_missing_registry_evidence_is_not_exact`)
- Reviewer A on `fcb6d1b`: PASS WITH DOCUMENTED LIMITATIONS. Reviewer B delta on `fcb6d1b`: PASS. Remaining limitations: late conditional delay in direct queries, H2 public ordering API, F6 direct-version_at legacy downgrade, F7 legacy clamp, F11 opt-in defaults.
- Overall project remains `NOT_READY_BLOCKED` (residuals + CI/push/merge/owner gates).
