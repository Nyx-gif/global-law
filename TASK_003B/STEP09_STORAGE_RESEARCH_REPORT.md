PROJECT: Temporal Legal Intelligence Engine
AGENT: SubQ Savant (Research — design evidence, STEP09 storage)
STATUS: Complete — design evidence and full /tmp simulation; no repository code, test, migration, or decision changed
NEED: Director decision: option (أ) for the storage path, and whether the H2 shared-span refactor lands in this slice or a follow-up

# STEP09_STORAGE_RESEARCH_REPORT.md — commencement-event storage path

## 0. Mandate and method

Design research only. Everything was simulated in a throw-away copy of
`temporal-engine` under `/tmp/step09_sim`; the repository was not edited except
for this report. The branch state used is `fix/task-003b-temporal-integrity` @
`3dbc3ebe9e4` with STEP01–08 uncommitted in the working tree.

Baseline was re-run before any simulation:

```
cd global-law/temporal-engine
PYTHONPATH=src python3 -m pytest -q
550 passed, 9236 subtests passed
```

The `/tmp` copy initially ran `549 passed, 1 skipped` because
`test_performance_bounds.py` skips when `TASK_003_A` is not next to the engine
copy. Copying `TASK_003_A` beside the `/tmp` tree restored `550 passed`, so all
counts below are directly comparable to the repository baseline. No package is
installed in this environment; `PYTHONPATH=src` is how the suite runs.

## 1. Current storage map (verified)

### 1.1 Schema

`migrations/001_initial.sql:197-206`:

```sql
CREATE TABLE commencement_events (
    event_id TEXT PRIMARY KEY,
    target_id TEXT NOT NULL,
    commencement_date TEXT,
    commencement_knowledge TEXT NOT NULL,
    condition TEXT,
    unknown_date INTEGER NOT NULL,
    evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id),
    source_amendment_id TEXT NOT NULL
);
```

- No `recorded_at` column, no range columns, no JSON column.
- No index on this table. The complete index list is
  `001_initial.sql:243-248` (provision_versions ×3, amendment_operations ×2,
  audit_records ×1).
- No append-only trigger on this table either (triggers exist only for
  provision_versions, instrument_versions, amendment_operations, audit_records;
  `001_initial.sql:250-257`). This is pre-existing and noted as an open point in
  §11, not changed by this design.

### 1.2 Python storage

`src/temporal_engine/storage.py`:

- `Storage` Protocol (`:38-44`) has exactly six methods: append/list
  provision versions, append/list amendment operations, append/read audit.
  There is no append/list for commencement events anywhere in `src/`
  (grep over `src/` and `tests/` returns only the table-name set in
  `initialize()`).
- Append pattern (`append_provision_version` `:256-299`,
  `append_amendment_operation` `:311-366`): a single parameterised `INSERT`
  inside `with self.connection`, one placeholder per column, enum `.value`
  written explicitly, dates through `_iso`, datetimes through `_iso_dt`.
- Read pattern (`list_provision_versions` `:301-309`,
  `list_amendment_operations` `:368-376`): `SELECT *`, optional
  `WHERE <one column> = ?`, fixed `ORDER BY`, then a row→object helper
  (`_provision_version_from_row` `:150-199`, `_operation_from_row` `:404-455`).
- Helpers available for reuse: `_legal_date_from_json` `:74-99`,
  `_datetime_from_json` `:102-105`, `_legal_date_from_columns` `:115-147`,
  `_iso` `:458-459`, `_iso_dt` `:462-464`. `_iso_dt` calls `ensure_utc`, so
  stored timestamps are UTC ISO-8601 and lexicographic order equals
  chronological order.
- Foreign keys: `append_provision_version` writes `source_id` /
  `provision_id` FKs and `append_amendment_operation` writes `evidence_id` FK;
  neither inserts parent rows implicitly. With `PRAGMA foreign_keys = ON`
  (`:208`) a missing parent raises `sqlite3.IntegrityError`.

### 1.3 `initialize()` and migrations

`storage.py:214-251`:

- It reads `sqlite_master`; if any expected table exists it requires all of
  them (partial DB raises `ValueError`) and returns after hand-written
  `ALTER`s. The only existing `ALTER` adds
  `amendment_operations.recorded_at` when an older DB predates it (`:237-247`).
- There is **no real migration mechanism**. The `schema_migrations` table
  exists (`001_initial.sql:3-7`) and is written once by 001 (`:259`), but no
  code reads it to decide migrations; `test_storage.py:40-41` only asserts the
  single row. Schema evolution is "edit 001 for new DBs + hand-write an
  idempotent `ALTER` in `initialize()` for old DBs".
- Rollback is a full drop script (`migrations/001_initial.rollback.sql`):
  drop indexes, then tables, then `schema_migrations`. It is executed by
  `rollback_sql()` (`storage.py:400-401`) and tested at
  `test_storage.py:109-116`.

### 1.4 Existing storage tests

`tests/test_storage.py` uses `SQLiteStorage(":memory:")` with direct SQL
seeding of jurisdiction/source/instrument/provision (`:26-34`), a temporary
partial DB to prove clean failure (`:97-107`), and a temporary DB to execute
the rollback script (`:109-116`). This is the pattern the STEP09 tests follow.

### 1.5 Domain object

`domain.py:601-619`: `CommencementEvent(event_id, target_id, commencement_date:
LegalDate, condition, unknown_date, evidence_id, source_amendment_id,
recorded_at: datetime | None = None)`, with `__post_init__` normalizing
`recorded_at` to UTC and rejecting naive datetimes. `recorded_at` was added in
STEP04 and is memory-only today (`STEP04_CLOSURE.md:38`).

## 2. Binding criteria from Instinct

1. Exclusion must be visible: `list(known_at=T)` returns rows plus the
   excluded-for-missing-`recorded_at` set; use SQL `NULL`, not a sentinel, so
   `recorded_at <= T` drops NULLs fail-closed.
2. Storage guarantees deterministic order; the engine guarantees meaning.
   Storage must not do semantic ordering even when it looks cleaner.
3. No JSON for the compared part: store `commencement_lower` /
   `commencement_upper` (nullable) + `precision_kind` so H2 overlap is a
   SQL-queryable range comparison; keep raw JSON beside them for the original
   expression. Unknown = both NULL so it drops out of range comparisons.
4. `recorded_at` then `event_id` for the known set; unknown-time rows in a
   separate bucket (`known` / `undated`), never mixed into that order. Inside
   `undated`, order by `event_id` for determinism only, with no meaning.
   `recorded_at` is a first-class indexed column because "what did we know at
   T" is a query, not a filter; if the events path needs a second
   ordering/enforcement path, that is information about the abstraction, not a
   justification for a second path.

## 3. Column design (option أ, simulated)

Five columns are added to `commencement_events`; all are nullable so the
`ALTER` on an old DB is legal and old rows keep NULL.

| column | type | meaning |
|---|---|---|
| `recorded_at` | TEXT | UTC ISO-8601 via `_iso_dt`; NULL = unknown system time |
| `commencement_lower` | TEXT | inclusive lower bound of the half-open span; NULL = no span |
| `commencement_upper` | TEXT | exclusive upper bound; NULL = no span |
| `precision_kind` | TEXT | `DatePrecision.value` (DAY/MONTH/YEAR/UNKNOWN); metadata, not authority |
| `commencement_date_json` | TEXT | full LegalDate expression; NULL on legacy rows |

Existing columns are kept and still written: `commencement_date` (the ISO
anchor value), `commencement_knowledge`, `condition`, `unknown_date`,
`evidence_id`, `source_amendment_id`.

### 3.1 Reuse `commencement_date` for JSON, or add a column?

Add `commencement_date_json` (recommended). There is no reader or writer of
`commencement_date` today, but the column name promises a date and an external
DB could hold ISO strings; `json.loads("2020-01-02")` fails, so a reused column
would need a try/except heuristic to distinguish legacy ISO from JSON, and the
anchor value would be lost for inspection. The new column costs 8 schema lines
and keeps the legacy fallback unambiguous (`commencement_date` +
`commencement_knowledge` still reconstruct a conservative LegalDate).

### 3.2 Range derivation from LegalDate

`legal_date_span(d) -> (lower, upper)` is half-open `[lower, upper)`:

| LegalDate | lower | upper |
|---|---|---|
| DAY, KNOWN, value | value | value + 1 day |
| MONTH, KNOWN, value | first day of month | first day of next month |
| YEAR, KNOWN, value | 1 January | 1 January of next year |
| UNKNOWN / NOT_APPLICABLE / BEFORE_RECORD / value None / precision UNKNOWN | NULL | NULL |
| CONDITIONAL / CONFLICTING (with or without a value) | NULL | NULL |

`precision_kind` is always `DatePrecision.value`, independent of knowledge, so
a CONDITIONAL DAY date stores `precision_kind='DAY'` but both bounds NULL (the
H2 span function also refuses to treat conditional/conflicting as a known
span). Unknown dates therefore cannot accidentally participate in an SQL
overlap test: `NULL < x` is NULL/false in SQL.

### 3.3 Who owns the span computation

The span is a pure function of `LegalDate` and is already implemented for H2 at
`amendments.py:509-524` (`_legal_date_span`). The recommended home is
`domain.py`, immediately after `LegalDate`:

```python
def legal_date_span(d: LegalDate) -> tuple[date | None, date | None]:
    """Half-open [lower, upper) span a fully known date covers; (None, None) otherwise."""
```

`domain` is the bottom of the import DAG, so both `storage` and `amendments`
can use it without a cycle. The simulation implemented it (22 added lines,
1 removed) and measured:

- H2 delegation (`_legal_date_span` calls the helper and keeps the
  `OrderingCause` wrapper): `amendments.py` +4/−9 lines, zero behaviour change.
- Exhaustive equivalence over 148 valid combinations of
  knowledge × precision × value (including leap day, 31 December, year
  boundaries, uncertainty/original_text) compared old vs delegated:
  **0 mismatches**. The year-9999 edge raises `OverflowError` in both versions
  identically (pre-existing limit, §11).
- Cost: the STEP06 caller-audit line pin moves `amendments.py:1666 → 1661`,
  and the test fails until the pin is updated in the same commit
  (`test_step06_caller_audit.py`). With the pin updated the full simulated
  suite is green (569 at the time of the experiment = 550 + 19 STEP09 tests;
  one more STEP09 test was added afterwards, see §9).
- If the director wants a storage-only slice, keep H2 untouched and add an
  equivalence test that pins `_legal_date_span(d)[:2] == legal_date_span(d)`
  for all valid shapes. That is duplication debt, but guarded duplication, and
  it avoids touching `amendments.py` in this slice. Do **not** compute the span
  inside storage itself: that would make storage own range semantics, against
  criterion 2.

## 4. Storage API (option أ, simulated)

```python
@dataclass(frozen=True)
class CommencementEventList:
    known: tuple[CommencementEvent, ...]
    undated: tuple[CommencementEvent, ...]

class Storage(Protocol):
    def append_commencement_event(self, event: CommencementEvent) -> None: ...
    def list_commencement_events(
        self, target_id: str | None = None, known_at: datetime | None = None
    ) -> CommencementEventList: ...
```

`SQLiteStorage` implements both. Result shape is a named two-bucket dataclass
rather than a bare tuple so a caller cannot silently unpack the wrong bucket.

Semantics actually simulated:

- `known_at=None`: `known` = every row with `recorded_at IS NOT NULL`, ordered
  `(recorded_at, event_id)`; `undated` = every row with `recorded_at IS NULL`,
  ordered `event_id`.
- `known_at=T`: `known` = `recorded_at <= T` (inclusive), ordered as above;
  `undated` still returned in full, because an unknown system time is a gap,
  not an event from before the cutoff (the gate treats it the same way:
  `commencement.py:117-121`).
- Rows recorded after `T` appear in neither bucket. This is legitimate
  temporal exclusion, documented; the visible `undated` bucket is what
  distinguishes "nothing happened" from "something happened, time unknown".
- `target_id`, when given, filters both buckets in SQL.
- `known_at` is normalized with `ensure_utc`; a naive datetime raises
  `ValueError` (fail closed). An offset datetime is converted to UTC before
  the text comparison.
- SQL filters only `target_id` and `recorded_at`. No `condition`,
  `commencement_knowledge`, `unknown_date` or `precision_kind` appears in the
  list SQL (asserted from `sqlite3` trace output in the simulation).
- Evidence FK: `append` requires an existing `evidence` row; a missing one
  raises `sqlite3.IntegrityError`, matching `append_amendment_operation`. No
  implicit parent insert.

## 5. Index design and measured query plans

Two indexes, because the API has two first-class shapes and one index cannot
serve both:

```sql
CREATE INDEX idx_commencement_events_target_recorded
    ON commencement_events(target_id, recorded_at, event_id);
CREATE INDEX idx_commencement_events_recorded
    ON commencement_events(recorded_at, event_id);
```

`event_id` is included last so `ORDER BY recorded_at, event_id` is index-served
for both shapes. Measured with SQLite 3.45.1 on the exact SQL captured from
`list_commencement_events` via `set_trace_callback` (not hand-written
look-alikes):

| call | plan detail |
|---|---|
| `known_at=T` (no target) | `SEARCH commencement_events USING INDEX idx_commencement_events_recorded (recorded_at>? AND recorded_at<?)` |
| `target_id=p1, known_at=T` | `SEARCH commencement_events USING INDEX idx_commencement_events_target_recorded (target_id=? AND recorded_at>? AND recorded_at<?)` |
| `target_id=p1` (no cutoff) | `SEARCH commencement_events USING INDEX idx_commencement_events_target_recorded (target_id=? AND recorded_at>?)` |
| `undated` (`recorded_at IS NULL`) | `SEARCH commencement_events USING INDEX idx_commencement_events_recorded (recorded_at=?)` |

Measured single-index alternatives: with only
`(target_id, recorded_at, event_id)`, the global query plans as
`SCAN commencement_events USE TEMP B-TREE FOR ORDER BY` (leading column
unconstrained); with only `(recorded_at, event_id)`, the target query still
searches the recorded range and filters `target_id` afterwards, i.e. it scans
every event up to T for each target. Both are unacceptable for a first-class
knowledge query, hence two indexes. The
undated bucket uses the recorded index for the NULL filter; its `event_id`
ordering is not index-served in general, acceptable while the bucket is small.

## 6. Migration and rollback (simulated)

Old DB (schema before STEP09, built from a snapshot of the current 001) opened
by the new code:

1. `PRAGMA table_info(commencement_events)`; for each missing column execute a
   literal `ALTER TABLE ... ADD COLUMN` inside one transaction.
2. `CREATE INDEX IF NOT EXISTS` for both indexes.
3. Existing rows are untouched; all five new columns are NULL.
4. A second open sees the columns and indexes already present and performs no
   changes: idempotent, asserted by reopening in the test.
5. Reading legacy rows: `commencement_date_json` is NULL, so the reader falls
   back to `commencement_date` + `commencement_knowledge`. A legacy row with a
   date reads as DAY/KNOWN; a row with no date and `UNKNOWN` reads as
   `LegalDate.unknown()`; `NOT_APPLICABLE` maps to `not_applicable()`; a row
   claiming KNOWN with no date is read as unknown (never fabricated).
6. Legacy rows land in `undated` because their `recorded_at` is NULL. This is
   the honest answer: their system time is unknown.

Fresh DB from the edited 001: the columns and both indexes exist directly
(asserted with `PRAGMA table_info` / `PRAGMA index_list`).

Rollback: add the two `DROP INDEX IF EXISTS` lines before the existing index
drops. The script still runs cleanly and removes the table (asserted). The
`schema_migrations` row remains version 1: there is no mechanism to record a
second version, consistent with the existing `amendment_operations.recorded_at`
`ALTER`, which also records nothing.

Implementation constraint found by simulation: `test_security_phase06.py::
StaticSecurityPostureTests::test_sql_is_parameterized` rejects **any** f-string
SQL passed to `execute`, even with constant interpolation. The `ALTER`
statements must be literal strings (the first simulation draft used an f-string
and failed this test). Any implementation of this design must respect that.

## 7. Round-trip proof

The simulation inserted 144 events = 12 LegalDate shapes × 3 recorded_at
(None, UTC, +02:00 offset) × 2 condition (None, text) × 2 unknown_date
(False, True), then read them back through `list_commencement_events` and
compared with dataclass equality.

Covered shapes: DAY/MONTH/YEAR KNOWN; UNKNOWN bare and with
uncertainty/original_text; NOT_APPLICABLE; BEFORE_RECORD; CONDITIONAL with and
without value; CONFLICTING with and without value.

Result: **144/144 equal**, including `recorded_at` offset normalization,
`unknown_date`, `condition`, `uncertainty` and `original_text`. **No state was
found that cannot be reconstructed**, so no extra column is required beyond the
design in §3. The raw JSON is authoritative for the LegalDate; the range and
`precision_kind` columns are derived and are asserted equal to
`legal_date_span` in the range tests.

## 8. Options matrix (all measured in /tmp)

Counts are repository baseline 550 plus the new STEP09 tests; all runs include
the 9236 existing subtests.

| | (أ) full path: range columns + raw JSON + two indexes + buckets | (ب) `recorded_at` + index only, full LegalDate in JSON | (ج) separate columns for every LegalDate field (provision_versions style) |
|---|---|---|---|
| files | storage.py, domain.py, 001_initial.sql, rollback, new test file | storage.py, 001_initial.sql, rollback, new test file | storage.py, domain.py, 001_initial.sql, rollback, new test file |
| production diff | storage +150/−1, domain +22/−1, schema +8/−1, rollback +2 | storage +141/−1, schema +5/−1, rollback +2 | storage +140/−1, domain +22/−1, schema +10/−1, rollback +2 |
| test file | 388 lines, 20 tests | 335 lines, 17 tests | 373 lines, 19 tests |
| simulated suite | **570 passed** | 567 passed | 569 passed |
| bytes/row (5000 rows, long original_text) | 1214 | 1187 | 1108 |
| criterion 3 (SQL range) | met | **violated** (range only inside JSON; an SQL overlap test would need `json_extract`/date arithmetic in SQL, i.e. a second path) | met |
| raw original expression | yes (JSON) | yes (JSON) | no (columns only) |
| main risk | two indexes; legacy rows have NULL range until backfill | cannot answer H2 overlap in SQL without a second semantic path | LegalDate evolution needs a migration per field; reader always goes through the legacy-inference helper; no single authoritative expression |

Recommendation: **(أ)**. It is only 8 production lines larger than (ج) and 34
larger than (ب), meets criterion 3, keeps the raw expression for audit, and
makes the range a derived, testable projection rather than the only copy of
the date. (ب) is rejected by the binding criterion 3. (ج) is a legitimate
fallback if JSON is unwanted, but it is the most brittle to LegalDate
evolution.

Span ownership recommendation: add `legal_date_span` to `domain.py`; adopt it
in H2 in the same slice only if the pin update (`1666 → 1661`) is acceptable,
otherwise keep H2 and pin the two implementations with an equivalence test
(§3.3).

## 9. Proposed acceptance tests (literal list for the director)

Storage file `tests/test_step09_commencement_storage.py`:

1. `test_full_roundtrip_matrix` — 144 events; every bucket element equals the original dataclass.
2. `test_precision_and_original_text_survive` — MONTH precision and original text survive.
3. `test_raw_json_keeps_the_complete_expression` — JSON holds value/precision/knowledge/uncertainty/original_text.
4. `test_naive_recorded_at_rejected_by_domain` — naive `recorded_at` raises.
5. `test_naive_known_at_rejected` — naive `known_at` raises.
6. `test_day_month_year_ranges_are_half_open` — DAY/MONTH/YEAR boundaries, including December.
7. `test_non_known_dates_have_no_range` — every non-KNOWN shape stores NULL/NULL and `precision_kind` still recorded.
8. `test_conditional_with_value_has_precision_but_no_range` — CONDITIONAL DAY keeps precision metadata, no range.
9. `test_no_cutoff_known_order_and_undated_order` — `(recorded_at, event_id)` and `event_id` orders.
10. `test_cutoff_inclusive_and_excludes_later` — `recorded_at == T` included; after T absent.
11. `test_undated_always_visible_under_cutoff` — undated bucket returned even when known is empty.
12. `test_cutoff_offset_is_normalized_to_utc` — +02:00 cutoff equals the UTC instant.
13. `test_target_filter_applies_to_both_buckets` — target filters known and undated.
14. `test_no_semantic_filtering_in_sql` — trace SQL contains only target/recorded filters.
15. `test_known_queries_use_an_index` — EXPLAIN on the captured SQL shows both indexes, no scan.
16. `test_deterministic_order_with_microseconds` — microsecond ties order by event_id.
17. `test_fresh_database_has_columns_and_indexes` — 001 provides columns and both indexes.
18. `test_old_database_migrates_idempotently_and_keeps_rows` — ALTER path, legacy read, second open.
19. `test_foreign_key_rejects_missing_evidence` — `sqlite3.IntegrityError`.
20. `test_rollback_script_still_consistent` — rollback runs and removes the table.

If H2 adopts the helper:

21. `test_legal_date_span_matches_h2` (or the H2 file’s own test) — exhaustive equivalence; caller-audit pin updated `1666 → 1661`.

## 10. Reproducing the evidence

All paths are `/tmp` copies; the repository was only read.

```
cp -a global-law/temporal-engine /tmp/step09_sim/temporal-engine
cp -a global-law/TASK_003_A /tmp/step09_sim/TASK_003_A      # restores the 550 baseline
cd /tmp/step09_sim/temporal-engine && PYTHONPATH=src python3 -m pytest -q
# baseline 550; with the simulated STEP09 design + tests: 570 passed
```

Variants: `/tmp/step09_b` (option ب), `/tmp/step09_c` (option ج),
`/tmp/step09_h2_sim` (H2 delegation + pin update). The legacy schema snapshot is
`/tmp/step09_sim/old_schema_001.sql`. The byte/row measurement script is
`/tmp/step09_size.py`.

## 11. Residuals and limits (declared)

- Legacy rows keep NULL range columns; SQL range/overlap consumers must treat
  NULL as "no range comparison" and must not read it as "no overlap". A
  backfill is out of scope and would itself need a semantic decision.
- Year 9999 (31 December) raises `OverflowError` in the span helper, identical
  to H2 today. Storage append would propagate it loudly rather than store a
  half-open range. Pre-existing edge, not fixed here.
- Two indexes add write cost to append; only query plans were measured, not a
  benchmark.
- `commencement_events` still has no append-only triggers (pre-existing).
  Whether the event log should be enforced append-only is an open decision.
- ISO text ordering is valid only while every writer goes through `_iso_dt`
  (UTC `+00:00`). A direct writer with another offset would break
  lexicographic order; the API normalizes and the tests cover it.
- The undated bucket’s `event_id` order is determinism only, not meaning, as
  required; consumers must not infer chronology from it.
- The H2 delegation moves the caller-audit pin; the pin is fragile by design
  (already recorded in STEP08 closure).
- All evidence is synthetic SQLite in `/tmp`; no real data, no production DB.
