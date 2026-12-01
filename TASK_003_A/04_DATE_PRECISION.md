# 04 — DatePrecision preservation (OD-TIME)

Phase 04 of TASK 003-A. Defect: the reference store reconstructed every
`LegalDate` as `DAY` if a value existed, otherwise `UNKNOWN`, silently
dropping `MONTH`/`YEAR` precision, `uncertainty` and `original_text`; a
`new_effective_date` was forced through `LegalDate.known()` (never
conditional/conflicting).

## Defect evidence (pre-fix)

- `storage.py` `_provision_version_from_row`: `precision=DatePrecision.DAY if row["legal_start"] else DatePrecision.UNKNOWN` (and the same for `legal_end`).
- `storage.py` `_operation_from_row`: same pattern for `effective_date`;
  `new_effective_date = LegalDate.known(...)` when a value existed.
- `migrations/001_initial.sql`: no precision/uncertainty/original_text columns
  on `provision_versions` or `amendment_operations`.

## Fix

- `migrations/001_initial.sql`: added
  `legal_start_precision/uncertainty/original_text`,
  `legal_end_precision/uncertainty/original_text`,
  `effective_precision/uncertainty/original_text`, and
  `new_effective_knowledge/precision/uncertainty/original_text` columns.
- `storage.py`: new `_legal_date_from_columns()` rebuilds `LegalDate`
  verbatim from columns. Rows written before the columns existed (`NULL`)
  keep the previous conservative reconstruction (DAY only with a concrete
  value; UNKNOWN otherwise) — no fabricated dates either way.
- Writers persist all new fields; `_operation_from_row` no longer forces
  `new_effective_date` to `KNOWN`/`DAY` and returns `None` only when the
  field is genuinely absent.

## Regression tests

`tests/test_date_precision_roundtrip.py` — 15 tests:

- MONTH and YEAR precision round-trip on provision legal start/end.
- Unknown date round-trips with `value=None`, `precision=UNKNOWN`,
  uncertainty and original text intact; `is_known()` stays false.
- NOT_APPLICABLE end round-trips; conditional dates keep knowledge.
- Legacy `NULL` precision columns reconstruct conservatively (DAY-with-value,
  UNKNOWN-without).
- Amendment `effective_date` MONTH/YEAR round-trip; unknown effective date
  without value; no fake Jan-1.
- `new_effective_date`: conditional stays conditional (never forced known),
  MONTH precision round-trip, absent stays `None`.
- Ordering after reload: `compare_legal_dates` returns `None` for unknown and
  conflicting dates (indeterminate, never silently ordered), concrete dates
  still compare correctly.

## Verification

- Engine suite: `Ran 147 tests / OK` (132 before + 15 new).
- Full suite: `Ran 638 tests / OK (skipped=159, expected failures=2)`.
- `compileall` rc=0.

Action label: `IMPLEMENTED`. Scope: synthetic reference store only; no
production migration, no data deletion.
