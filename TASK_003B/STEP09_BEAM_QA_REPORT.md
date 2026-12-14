PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Beam Contributor (QA & Integration, STEP09-D10)
STATUS: DONE — QA passed; no defects found
NEED: none

# STEP09 (D10) — Beam QA Report

## 1. Scope and method

Independent re-verification of STEP09-D10. No repository file was modified except
this report. Probes ran in `/tmp` only (`/tmp/probe_explain.py`, `/tmp/probe_edges.py`,
`/tmp/probe_legacy.py`). All commands below were executed from
`/media/shehab/DATA/Temporal/global-law` unless stated.

## 2. Commands and literal results

### 2.1 Full suite (§7.1)

```bash
cd /media/shehab/DATA/Temporal/global-law/temporal-engine
PYTHONPATH=src python3 -m pytest -q
```

Result: `571 passed, 9236 subtests passed in 7.83s`.

### 2.2 Targeted files (§7.2)

```bash
PYTHONPATH=src python3 -m pytest -q \
  tests/test_step09_commencement_storage.py \
  tests/test_step09_legal_date_span.py \
  tests/test_step06_caller_audit.py \
  tests/test_security_phase06.py
```

Result: `42 passed, 7 subtests passed in 0.63s`.

### 2.3 compileall

```bash
cd /media/shehab/DATA/Temporal/global-law/temporal-engine
python3 -m compileall -q src tests
```

Result: exit 0, no output (success).

### 2.4 git diff --check

```bash
cd /media/shehab/DATA/Temporal/global-law
git diff --check
```

Result: no output (silent), exit 0.

### 2.5 Frozen fixture proof (§6.1)

```bash
sed -n '/CREATE TABLE commencement_events (/,/);/p' \
  temporal-engine/tests/fixtures/step09_legacy_schema_001.sql \
  | grep -cE 'recorded_at|commencement_lower|commencement_upper|precision_kind|commencement_date_json'
grep -c 'idx_commencement_events' temporal-engine/tests/fixtures/step09_legacy_schema_001.sql
```

Result: `0` and `0` (grep exit 1 on the second because zero matches; both counts are 0).
Fixture sha256: `5006654f964fd44a07b0e48fc30161bd2b6c141105195167a4dabfe30b23468f`
(matches the declared hash).

### 2.6 Caller-audit pin and call site (§7.3)

```bash
grep -n "res = commencement_of(" temporal-engine/src/temporal_engine/amendments.py
grep -n "1659\|1661\|1666" temporal-engine/tests/test_step06_caller_audit.py
```

Result: `1659:        res = commencement_of(`. The audit allowlist pins `1659`.
Note: `def commencement_of(` is at line `974`, not `1184`; the decision only binds the
call site line, so this is informational.

### 2.7 Untouched-file hashes (§7.4)

```bash
sha256sum temporal-engine/src/temporal_engine/query.py \
           temporal-engine/src/temporal_engine/temporal.py \
           temporal-engine/src/temporal_engine/commencement.py
```

Result:
- `query.py`: `df419a8184b0b59f29dd2e126fb593fa880a57d1758e072a802aa940eed69431`
- `temporal.py`: `0593145dab401f02115c66d9090aeef095ba09cad8bd9b5644d903018e1c2b89`
- `commencement.py`: `6b85db1eebc3d4296db20d06d163399f4b9d7601f7ee68698d183941bf813370`

All three match the declared untouched hashes. `query.py` and `commencement.py` are also
byte-identical to `/tmp/step07_baseline`; `temporal.py` differs from that baseline only by
STEP08 pure-move content, not by STEP09.

## 3. Verdicts by group

### 3.1 Storage append / round-trip / buckets
PASS. The 144-event matrix (12 `LegalDate` shapes × 3 `recorded_at` variants × 2
conditions × 2 `unknown_date`) passes, including UTC normalization of offsets,
`uncertainty` and `original_text`. `CommencementEvent` equality holds for all 144.
`recorded_at=None` rows land in `undated`; offset datetimes normalize to UTC in storage.

### 3.2 `domain.legal_date_span` and H2 delegation
PASS. Golden table (DAY/MONTH/YEAR half-open spans; UNKNOWN/NOT_APPLICABLE/
BEFORE_RECORD/CONDITIONAL/CONFLICTING → `(None, None)`) passes. `_legal_date_span`
delegates to `legal_date_span` and keeps the `OrderingCause` third element.
Year-9999 edge preserved: DAY raises `OverflowError`, MONTH (December) and YEAR raise
`ValueError`; append propagates before any row is written.

### 3.3 Indexes / EXPLAIN (C6)
PASS (independent probe reproduced). Captured SQL comes from real
`list_commencement_events` calls via `set_trace_callback`. Plans:
- no cutoff, no target: `SEARCH ... USING INDEX idx_commencement_events_recorded`
- cutoff only: same index, range bound
- target only: `SEARCH ... USING INDEX idx_commencement_events_target_recorded`
- target + cutoff: same target index, both bounds
No bare `SCAN commencement_events` without `USING INDEX` for any of the four shapes.
Captured SQL filters only `target_id` and `recorded_at` (plus the NULL test).

### 3.4 Migration (legacy oracle)
PASS (independent probe reproduced). Building a DB from the frozen fixture, seeding
KNOWN/UNKNOWN/NOT_APPLICABLE rows, then opening with `SQLiteStorage` gives all five
columns and both indexes; legacy rows keep NULL new columns; KNOWN reads as DAY/KNOWN,
UNKNOWN as `LegalDate.unknown()`, NOT_APPLICABLE as `not_applicable()`; reopen is
idempotent (no duplicate columns/indexes, rows intact). `schema_migrations` remains a
single row (`version=1, name=001_initial`).

### 3.5 Rollback
PASS. `migrations/001_initial.rollback.sql` begins with exactly the two required lines:
`DROP INDEX IF EXISTS idx_commencement_events_recorded;` and
`DROP INDEX IF EXISTS idx_commencement_events_target_recorded;`, before the existing
index/table drops.

### 3.6 Scope / SQL discipline
PASS. `test_security_phase06::test_sql_is_parameterized` passes (no f-string SQL passed
to `.execute`). No semantic filtering appears in list SQL (verified by captured SQL and
`test_no_semantic_filtering_in_sql`). Diff `--check` is silent.

## 4. Independent probe notes

- `/tmp/probe_explain.py`: reproduced all four EXPLAIN shapes; no bare scans.
- `/tmp/probe_edges.py`: span boundaries, year-9999 errors, BEFORE_RECORD row has
  NULL range columns and is reconstructed from JSON.
- `/tmp/probe_legacy.py`: legacy migration oracle reproduced; idempotent reopen.

## 5. Defect log

No defects. (D0 — none.)

Non-blocking observations:
1. The `test_legal_date_span` wrapper assertion is equality-based; source inspection
   confirms `_legal_date_span` calls `legal_date_span`. This matches the decision's
   measured delegation but is not a monkeypatch wiring proof.
2. `MONTH 9999` only raises `ValueError` when the month is December (upper bound
   crosses year 10000); other months in 9999 produce valid spans. This is consistent
   with the implementation and with the decision's December case.
3. `def commencement_of` is at line 974; only the call site line 1659 is pinned.

## 6. Closure recommendation

Accept STEP09-D10 as implemented. All §7 checks pass (571 tests, 42 targeted, compileall,
diff check). No defects. Leave uncommitted, consistent with STEP01–08; no commit, stage,
push, PR, merge or tag without separate authorization.
PY