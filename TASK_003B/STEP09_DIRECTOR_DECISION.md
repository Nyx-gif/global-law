PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: DeepSeek V4.1 Flash (Executive Director, STEP09-D10 — commencement-event storage path)
STATUS: DONE — STEP09-D10 issued. Decision only: no source, test, migration, or commit change; the only file written is this one.
NEED: Ember executes §6 in the order of §6.1 and reports §7; the lead re-runs §7. No owner action; NOT_READY_BLOCKED and OWNER_GATE unchanged.

# STEP09_DIRECTOR_DECISION.md

## 1. DECISION ID

**STEP09-D10 — commencement-event storage path with indexed `recorded_at`.**

Question: approve option (أ) as measured — five new nullable columns
(`recorded_at`, `commencement_lower`, `commencement_upper`, `precision_kind`,
`commencement_date_json`) + two indexes (`(target_id, recorded_at, event_id)`,
`(recorded_at, event_id)`) + `CommencementEventList(known, undated)` with the
SQLite append/list path and SQL-side `known_at` filtering — including delegating
H2's span computation to a new `domain.legal_date_span` — or amend it to (ب)
JSON-only range, (ج) separate columns, storage-only span copy, or a one-index
alternative.

**APPROVED — option (أ) as measured, with binding clarifications C1–C7.** No
option is left open. (ب) is rejected by the binding SQL-range criterion; (ج) is
not adopted; both one-index alternatives are rejected by the measured plans;
storage-only H2 is not adopted.

### Binding clarifications

1. **C1 — column order.** The five new columns are appended at the end of
   `CREATE TABLE commencement_events`, matching `ALTER TABLE ... ADD COLUMN`
   order, so a fresh DB and a migrated DB have identical column order. All five
   are nullable; `precision_kind` is nullable only for legacy rows (every new
   row writes it).
2. **C2 — helper home and imports.** `legal_date_span` lives in `domain.py`
   immediately after `LegalDate`; add `timedelta` to the domain datetime import.
   The helper must **not** import `temporal.is_known` (domain is below
   `temporal`; that import would cycle). Inline the same predicate. H2 delegates
   in this slice; the wrapper keeps the `OrderingCause` third element.
3. **C3 — pin.** Update the STEP06 caller-audit integer in the same change.
   The research measured a `+4/−9` delegation with pin `1666 → 1661`; the
   observed `grep -n "res = commencement_of("` line wins. Any other existing
   test break is a stop-and-report, not a licence to edit that test.
4. **C4 — span proof.** After delegation, `test 21` is a golden boundary table
   plus wrapper-wiring assertion, not a tautological comparison of two
   implementations that are now one. Preserve the year-9999 edge exactly as H2
   behaves today: DAY `9999-12-31` raises `OverflowError`; MONTH/YEAR 9999 raise
   `ValueError` (`date(10000, 1, 1)`); do not catch, clamp or normalize.
5. **C5 — legacy read.** New rows are reconstructed from
   `commencement_date_json` only. Legacy rows (JSON NULL) use the exact fallback
   in §3.4; freeze a pre-STEP09 schema fixture before editing `001` so the
   migration test has a real old-DB oracle.
6. **C6 — EXPLAIN rule.** The index test runs `EXPLAIN QUERY PLAN` on the SQL
   captured from the actual `list_commencement_events` call and asserts the
   expected index name appears in the plan detail, and rejects a bare table
   scan (`SCAN commencement_events` without `USING INDEX`). An index scan
   (`SCAN commencement_events USING INDEX ...`) is acceptable for the no-cutoff
   known shape. It does not pin the full detail string or bound placeholders
   (SQLite-version variance).
7. **C7 — SQL discipline.** `ALTER`/`CREATE INDEX` statements are literal
   strings (no f-strings — `test_sql_is_parameterized` rejects any f-string SQL
   passed to `.execute`, even with constant interpolation). Inserts and selects
   are parameterized. `_iso_dt` is the only writer of `recorded_at` and the
   cutoff, so text comparison is UTC ISO-8601.

## 2. STATUS

**Approved, unconditional for implementation.** Nothing here is implemented:
this file is the only change. Evidence is
`TASK_003B/STEP09_STORAGE_RESEARCH_REPORT.md` plus the lead's package; the
repository was read only to pin the current working-tree anchors this decision
names (schema table, `Storage` protocol and `initialize`, `LegalDate` /
`CommencementEvent`, H2 span and call site, caller-audit pin, static SQL test).
I did not re-run the suite or the `/tmp` simulation, and I did not re-measure any
variant. The working tree remains at HEAD `3dbc3ebe9e4` with STEP01–08
uncommitted; `NOT_READY_BLOCKED` and `OWNER_GATE` are unchanged.

## 3. DECISION

### Q1 — Columns and indexes: (أ) adopted

Five new nullable columns on `commencement_events`:

| column | type | meaning |
|---|---|---|
| `recorded_at` | TEXT | UTC ISO-8601 via `_iso_dt`; NULL = unknown system time |
| `commencement_lower` | TEXT | inclusive lower bound of the half-open span; NULL = no span |
| `commencement_upper` | TEXT | exclusive upper bound; NULL = no span |
| `precision_kind` | TEXT | `DatePrecision.value`; metadata, not authority |
| `commencement_date_json` | TEXT | complete `LegalDate` expression; NULL on legacy rows |

Existing columns are kept and still written: `commencement_date` (anchor ISO),
`commencement_knowledge`, `condition`, `unknown_date`, `evidence_id`,
`source_amendment_id`.

Fresh `migrations/001_initial.sql` table (columns appended; the surrounding
table definition is unchanged):

```sql
CREATE TABLE commencement_events (
    event_id TEXT PRIMARY KEY,
    target_id TEXT NOT NULL,
    commencement_date TEXT,
    commencement_knowledge TEXT NOT NULL,
    condition TEXT,
    unknown_date INTEGER NOT NULL,
    evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id),
    source_amendment_id TEXT NOT NULL,
    recorded_at TEXT,
    commencement_lower TEXT,
    commencement_upper TEXT,
    precision_kind TEXT,
    commencement_date_json TEXT
);
```

Two indexes, added in the existing index block (after `idx_audit_target`):

```sql
CREATE INDEX idx_commencement_events_target_recorded
    ON commencement_events(target_id, recorded_at, event_id);
CREATE INDEX idx_commencement_events_recorded
    ON commencement_events(recorded_at, event_id);
```

Old DBs receive the same columns through five literal `ALTER`s and the same two
indexes through `CREATE INDEX IF NOT EXISTS` in `initialize()` (§3.5; exact code
in §6.5). No CHECK constraint, no trigger, no FK change is added;
`commencement_events` remains without append-only triggers (pre-existing open
point, not changed here).

Measured rejected alternatives: with only
`(target_id, recorded_at, event_id)`, the global cutoff query plans as
`SCAN commencement_events USE TEMP B-TREE FOR ORDER BY`; with only
`(recorded_at, event_id)`, the target query scans every event up to `T` and
filters `target_id` afterwards. Both are unacceptable for a first-class
knowledge query. (ب) cannot answer an H2 overlap test in SQL without
`json_extract`/date arithmetic, i.e. a second semantic path; it is rejected by
the expert criterion. (ج) is 19 tests / 569 suite and 1108 bytes/row but has no
single authoritative expression and needs a migration per LegalDate field;
not adopted.

### Q2 — Span ownership: `domain.legal_date_span` + H2 delegation now

Add to `domain.py` (with `timedelta` added to the existing
`from datetime import date, datetime, timezone` line):

```python
def legal_date_span(d: LegalDate) -> tuple[date | None, date | None]:
    """Half-open [lower, upper) span covered by a fully known date; (None, None) otherwise.

    DAY -> [value, value + 1 day); MONTH -> [first of month, first of next
    month); YEAR -> [1 January, 1 January next year).  A date that is not
    KNOWN, has no value, or has UNKNOWN precision has no span.  CONDITIONAL
    and CONFLICTING dates have no span even when they carry an anchor value.
    The projection is mechanical; callers own meaning.
    """
    if (
        d.knowledge is not DateKnowledge.KNOWN
        or d.value is None
        or d.precision is DatePrecision.UNKNOWN
    ):
        return (None, None)
    value = d.value
    if d.precision is DatePrecision.YEAR:
        return (date(value.year, 1, 1), date(value.year + 1, 1, 1))
    if d.precision is DatePrecision.MONTH:
        start = date(value.year, value.month, 1)
        end = (
            date(value.year + 1, 1, 1)
            if value.month == 12
            else date(value.year, value.month + 1, 1)
        )
        return (start, end)
    return (value, value + timedelta(days=1))
```

`amendments.py` adds `legal_date_span` to the `from .domain import (...)`
block and replaces the body of `_legal_date_span` with the delegating wrapper
(the docstring may be shortened; the domain helper is now the boundary doc):

```python
def _legal_date_span(
    d: LegalDate,
) -> tuple[date | None, date | None, OrderingCause | None]:
    """[start, end_exclusive) for a known date; (None, None, cause) otherwise."""
    lower, upper = legal_date_span(d)
    if lower is None:
        return (None, None, _ordering_cause(d))
    return (lower, upper, None)
```

Behaviour is unchanged: DAY/MONTH/YEAR use period boundaries, never the anchor
day as a point for a coarse date; UNKNOWN, NOT_APPLICABLE, BEFORE_RECORD,
CONDITIONAL and CONFLICTING (with or without a value), and value-None all yield
`(None, None)`. The year-9999 edge is preserved as stated in C4. H2 delegation
is adopted now rather than the storage-only copy: it leaves one span
computation, measured 0 mismatches over 148 valid
knowledge × precision × value combinations, and removes the guarded-duplication
debt. The storage-only alternative is not adopted; if it had been, it would owe
an equivalence test pinning `_legal_date_span(d)[:2] == legal_date_span(d)` and
would accept that debt explicitly.

The caller-audit pin moves; recompute it in the same change (research anchor:
`1666 → 1661`). Update only the integer in `tests/test_step06_caller_audit.py`
and re-run that file.

### Q3 — API and result shape

In `storage.py` (add `dataclass` to the `dataclasses` import,
`CommencementEvent` and `legal_date_span` to the domain import):

```python
@dataclass(frozen=True)
class CommencementEventList:
    """Two-bucket commencement result.

    ``known`` holds rows with a system time, ordered by
    ``(recorded_at, event_id)``.  ``undated`` holds rows with no system time,
    ordered by ``event_id`` for determinism only.  The buckets are never merged:
    an unknown system time is a gap, not a row orderable against a cutoff.
    """

    known: tuple[CommencementEvent, ...]
    undated: tuple[CommencementEvent, ...]


class Storage(Protocol):
    # ... the existing six methods are unchanged ...
    def append_commencement_event(self, event: CommencementEvent) -> None: ...
    def list_commencement_events(
        self, target_id: str | None = None, known_at: datetime | None = None
    ) -> CommencementEventList: ...
```

`CommencementEventList` stays in `storage.py`: it is a storage query result, not
a domain concept. It is frozen, with tuple fields and no defaults, so a caller
cannot silently swap or unpack the wrong bucket.

Binding semantics:

- `known_at=None`: `known` = every row with `recorded_at IS NOT NULL`, ordered
  `(recorded_at, event_id)`; `undated` = every row with `recorded_at IS NULL`,
  ordered `event_id`.
- `known_at=T`: `known` = `recorded_at <= T` (inclusive), same order;
  `undated` is still returned in full, because unknown system time is a gap, not
  an event from before the cutoff (the gate already treats it that way at
  `commencement.py:115-124`).
- Rows recorded after `T` appear in neither bucket. This is legitimate temporal
  exclusion; the visible `undated` bucket is what distinguishes "nothing
  happened" from "something happened, time unknown". Document this in the list
  docstring.
- `target_id`, when given, filters both buckets in SQL.
- Naive `known_at` raises `ValueError` through `ensure_utc`; an offset datetime
  is converted to UTC before the text comparison.
- SQL filters only `target_id` and `recorded_at` (plus the NULL test on
  `recorded_at`). No `condition`, `commencement_knowledge`, `unknown_date`,
  `precision_kind`, range or JSON column appears in a list `WHERE` clause.
- `known` order is `(recorded_at, event_id)`; `undated` order is `event_id` for
  determinism only and carries no meaning.

### Q4 — Round-trip contract

New rows: `commencement_date_json` is authoritative for the `LegalDate`; the
range columns and `precision_kind` are a derived projection. The reader must
not reconstruct a `LegalDate` from `commencement_lower`/`upper`; a test asserts
the stored bounds equal `legal_date_span` for every shape. The §7 matrix is
adopted: 144 events = 12 LegalDate shapes × 3 `recorded_at` (None, UTC,
`+02:00`) × 2 condition (None, text) × 2 `unknown_date` (False, True), and all
144 must compare equal as `CommencementEvent` dataclasses, including UTC
normalization of offsets, `uncertainty` and `original_text`.

The legacy `commencement_date` column is still written with the anchor ISO:
`_iso(event.commencement_date.value)` — a string when `value` is present, NULL
when `value` is None. `commencement_knowledge`, `condition`, `unknown_date`,
`evidence_id` and `source_amendment_id` are written unchanged.
`precision_kind` is always `event.commencement_date.precision.value` on a new
row, independent of knowledge (so a CONDITIONAL DAY row stores `DAY` but both
bounds NULL).

Legacy fallback, only when `commencement_date_json IS NULL`:

```python
def _commencement_date_from_row(row: sqlite3.Row) -> LegalDate:
    raw_json = row["commencement_date_json"]
    if raw_json is not None:
        return _legal_date_from_json(json.loads(raw_json))
    raw_value = row["commencement_date"]
    knowledge = DateKnowledge(row["commencement_knowledge"])
    if raw_value is not None:
        value = date.fromisoformat(raw_value)
        if knowledge is DateKnowledge.KNOWN:
            return LegalDate.known(value, DatePrecision.DAY)
        if knowledge in (DateKnowledge.CONDITIONAL, DateKnowledge.CONFLICTING):
            return LegalDate(
                value=value, precision=DatePrecision.DAY, knowledge=knowledge
            )
        return LegalDate(
            value=None, precision=DatePrecision.UNKNOWN, knowledge=knowledge
        )
    if knowledge is DateKnowledge.NOT_APPLICABLE:
        return LegalDate.not_applicable()
    if knowledge is DateKnowledge.KNOWN:
        return LegalDate.unknown()
    return LegalDate(
        value=None, precision=DatePrecision.UNKNOWN, knowledge=knowledge
    )
```

Declared losses on legacy rows: original precision beyond the anchor (DAY is the
only representable point), `uncertainty`, `original_text`, and any stray anchor
on an UNKNOWN / BEFORE_RECORD / NOT_APPLICABLE knowledge row (the knowledge is
kept and the anchor is dropped rather than fabricating a date). A legacy row
claiming KNOWN with no anchor reads as `unknown()`. `condition` and
`unknown_date` are separate columns and are not lost.

### Q5 — Migration and rollback

`initialize()` gains, after the existing `amendment_operations.recorded_at`
`ALTER` and before its `return`, one `PRAGMA table_info(commencement_events)`
check followed by five literal `ALTER`s and two `CREATE INDEX IF NOT EXISTS`
statements in one transaction. Exact code is in §6.5. Requirements:

- `CREATE INDEX IF NOT EXISTS` is idempotent; a second open performs no schema
  change and the test asserts that.
- Existing rows are untouched; all five new columns stay NULL on legacy rows.
- A fresh DB built from the edited `001` has the columns and both indexes
  directly: `initialize()` takes the `executescript(schema)` path because no
  expected table exists yet. The `ALTER` path is for old DBs only.
- No f-string SQL: `test_security_phase06::test_sql_is_parameterized` walks
  every `.execute` call and rejects `ast.JoinedStr` arguments.
- `schema_migrations` is untouched: version 1 remains the only row. This is
  consistent with the existing `amendment_operations.recorded_at` `ALTER`,
  which also records nothing; the project has no code that reads
  `schema_migrations` to drive migrations. That limitation is declared, not
  fixed in this slice.

Rollback adds exactly two lines at the top of
`migrations/001_initial.rollback.sql`, before the existing index drops:

```sql
DROP INDEX IF EXISTS idx_commencement_events_recorded;
DROP INDEX IF EXISTS idx_commencement_events_target_recorded;
```

The columns are not dropped separately: the rollback drops the table, which
removes them with it. No `ALTER TABLE ... DROP COLUMN` is added (unnecessary and
version-sensitive).

### Q6 — Scope, counts, acceptance

Files changed:

- `src/temporal_engine/domain.py` — `timedelta` import + `legal_date_span` only.
- `src/temporal_engine/amendments.py` — H2 `_legal_date_span` delegation +
  `legal_date_span` import only.
- `src/temporal_engine/storage.py` — result type, protocol methods, JSON/row
  helpers, append/list, `initialize` migration.
- `migrations/001_initial.sql` — five columns + two indexes.
- `migrations/001_initial.rollback.sql` — two `DROP INDEX` lines.
- `tests/test_step06_caller_audit.py` — the single pin integer only.
- `tests/test_step09_commencement_storage.py` — 20 tests (new).
- `tests/test_step09_legal_date_span.py` — 1 test (new).
- `tests/fixtures/step09_legacy_schema_001.sql` — frozen pre-STEP09 copy of
  `001_initial.sql` (new; see §6.1).

Untouched by this slice with hash proof: `src/temporal_engine/query.py`
(including `query.py:99`), `src/temporal_engine/temporal.py`,
`src/temporal_engine/commencement.py`. They already carry STEP01–08 changes, so
hash their working-tree content at STEP09 start and end and compare, not against
HEAD. No existing test is edited in meaning; the only permitted existing-test
edit is the caller-audit integer. Any other existing test failure stops the
slice and is reported, not edited.

Test list is the research §9 list, unchanged except item 21, which is refined
per C4:

1. `test_full_roundtrip_matrix`
2. `test_precision_and_original_text_survive`
3. `test_raw_json_keeps_the_complete_expression`
4. `test_naive_recorded_at_rejected_by_domain`
5. `test_naive_known_at_rejected`
6. `test_day_month_year_ranges_are_half_open`
7. `test_non_known_dates_have_no_range`
8. `test_conditional_with_value_has_precision_but_no_range`
9. `test_no_cutoff_known_order_and_undated_order`
10. `test_cutoff_inclusive_and_excludes_later`
11. `test_undated_always_visible_under_cutoff`
12. `test_cutoff_offset_is_normalized_to_utc`
13. `test_target_filter_applies_to_both_buckets`
14. `test_no_semantic_filtering_in_sql`
15. `test_known_queries_use_an_index`
16. `test_deterministic_order_with_microseconds`
17. `test_fresh_database_has_columns_and_indexes`
18. `test_old_database_migrates_idempotently_and_keeps_rows`
19. `test_foreign_key_rejects_missing_evidence`
20. `test_rollback_script_still_consistent`
21. `test_legal_date_span_table_and_h2_wrapper` (new file; the C4 golden table +
    wrapper wiring + year-9999 edge).

Final suite: **571 passed** (`550` baseline + `20` storage + `1` span), with the
existing `9236` subtests still passing. Any new subtests are reported, not
pinned; the `571 passed` count is the pinned acceptance number.

EXPLAIN rule: capture the exact SQL of each list call with
`set_trace_callback`, execute `EXPLAIN QUERY PLAN` on the captured statement,
and assert (a) the expected index name appears for that shape and (b) there is
no bare table scan (`SCAN commencement_events` without `USING INDEX`); an index
scan with `USING INDEX` is acceptable for the no-cutoff known shape. Expected:
global cutoff and undated use `idx_commencement_events_recorded`; target and
target+cutoff use `idx_commencement_events_target_recorded`. Do not pin the full
detail string or the bound text; SQLite version formatting varies. The four
shapes measured in research §5 are the required ones; a target+undated shape may
use either index and needs only to be index-served.

Residuals declared: legacy rows keep NULL range columns (no backfill; SQL
consumers must not read NULL as "no overlap", only as "no range comparison");
year-9999 raises as today (C4); two indexes add append write cost and only plans
were measured, not a benchmark; text ordering is valid only while every writer
uses `_iso_dt` (UTC `+00:00`); the undated bucket's `event_id` order is
determinism only; `commencement_events` still has no append-only triggers;
the caller-audit pin remains fragile by design; a direct writer can make the
derived range disagree with the JSON (the API is the only supported writer, and
the range test pins equality); all evidence is synthetic SQLite in `/tmp`, no
real data or production DB.

## 4. RATIONALE

The expert criteria are met by construction, not by convention. `recorded_at` is
a first-class indexed column because "what did we know at T" is a query, not a
post-filter; without the index every knowledge query is a full scan whose gate
correctness depends on every path filtering correctly. The two buckets make
exclusion visible: `list(known_at=T)` returns the known set plus the undated
set, so zero known rows can never read as "no events" when undated events
exist. NULL is used rather than a sentinel, so SQL three-valued logic excludes
unknown times from `<= T` fail-closed; a fake date would silently participate.
Storage guarantees deterministic order only; the engine owns meaning, and the
list SQL filters only target and recorded time. The range is two nullable
columns plus `precision_kind`; unknown is both NULL, so it drops out of range
comparisons for free, and the raw JSON sits beside it for the original
expression without becoming the queried representation. Two indexes are
required because the API has two first-class shapes and each index fails the
other shape as measured.

H2 delegation now is the smaller long-term liability: one span computation, a
measured zero-mismatch equivalence over 148 combinations, and a mechanical pin
move, versus a guarded duplicate that must be pinned forever. The `+4/−9`
delegation is behaviour-neutral; the only collateral is the intentionally
fragile caller-audit integer, recomputed in the same change.

## 5. RISKS

- **Write cost.** Two indexes make every append more expensive. Only query plans
  were measured; no benchmark. Accepted for a first-class knowledge query.
- **Legacy NULL ranges.** Old rows have no bounds and no JSON. They read
  conservatively and land in `undated`; a backfill is out of scope and would
  itself need a semantic decision.
- **Legacy knowledge loss.** Original precision beyond the anchor,
  `uncertainty` and `original_text` are not recoverable from the legacy columns;
  the fallback never fabricates a date and preserves the stored knowledge where
  the domain permits it.
- **Year-9999 edge.** DAY 9999-12-31 raises `OverflowError`; MONTH/YEAR 9999
  raise `ValueError`. Append propagates loudly rather than storing a half-open
  range. Pre-existing, not fixed.
- **Text ordering.** ISO text comparison is valid only while every writer goes
  through `_iso_dt` (UTC `+00:00`). A direct writer with another offset would
  break lexicographic order; the API normalizes and tests cover it.
- **Future rows.** With `known_at=T`, rows recorded after `T` are in neither
  bucket. This is intended and must be documented; readers must not infer
  absence of events from an empty known bucket without checking `undated`.
- **Undated order.** `event_id` order inside `undated` is determinism only;
  consumers must not infer chronology.
- **Pin fragility.** The caller-audit line pin moves with any line change above
  the call; this slice changes that region. Recompute, do not trust the
  research's literal 1661.
- **No append-only trigger.** `commencement_events` still lacks append-only
  triggers; this slice does not add them.
- **Synthetic only.** All evidence is synthetic SQLite under `/tmp`; no real
  data, no production DB, no owner-gate movement.

## 6. EXECUTION CONDITIONS

### 6.1 Order

1. **Before editing `001`**, freeze the legacy schema:
   `cp migrations/001_initial.sql tests/fixtures/step09_legacy_schema_001.sql`,
   then prove the fixture's `commencement_events` block has none of the five new
   columns and the fixture has no `idx_commencement_events_*` index:

   ```bash
   sed -n '/CREATE TABLE commencement_events (/,/);/p' \
     tests/fixtures/step09_legacy_schema_001.sql \
     | grep -cE 'recorded_at|commencement_lower|commencement_upper|precision_kind|commencement_date_json'
   grep -c 'idx_commencement_events' tests/fixtures/step09_legacy_schema_001.sql
   ```

   Both must print `0` (the first `grep` is scoped to the commencement table, so
   `amendment_operations.recorded_at` in the fixture does not count). The test
   must execute this frozen file, not the edited `001`.
2. `domain.py`: add `timedelta`; add `legal_date_span` after `LegalDate`.
3. `amendments.py`: add the import and the delegating wrapper; recompute the
   `commencement_of` line; update the caller-audit pin integer in the same
   change.
4. `001_initial.sql`: columns and indexes.
5. `storage.py`: result type, protocol, JSON/row helpers, append/list,
   `initialize` migration.
6. `001_initial.rollback.sql`: two `DROP INDEX` lines.
7. New tests and the frozen fixture.
8. Run §7 in full; record actual output, not "the command returned".

### 6.2 Storage append

```python
def append_commencement_event(self, event: CommencementEvent) -> None:
    lower, upper = legal_date_span(event.commencement_date)
    with self.connection:
        self.connection.execute(
            """
            INSERT INTO commencement_events(
                event_id, target_id, commencement_date, commencement_knowledge,
                condition, unknown_date, evidence_id, source_amendment_id,
                recorded_at, commencement_lower, commencement_upper,
                precision_kind, commencement_date_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event.event_id,
                event.target_id,
                _iso(event.commencement_date.value),
                event.commencement_date.knowledge.value,
                event.condition,
                int(event.unknown_date),
                event.evidence_id,
                event.source_amendment_id,
                _iso_dt(event.recorded_at),
                _iso(lower),
                _iso(upper),
                event.commencement_date.precision.value,
                _legal_date_json(event.commencement_date),
            ),
        )
```

`legal_date_span` is computed before the `with`, so a year-9999 error raises
before any row is written. The evidence FK is not inserted implicitly; a missing
evidence row raises `sqlite3.IntegrityError`, matching
`append_amendment_operation`.

### 6.3 Storage read helpers

```python
def _legal_date_json(value: LegalDate) -> str:
    return _json(
        {
            "value": _iso(value.value),
            "precision": value.precision.value,
            "knowledge": value.knowledge.value,
            "uncertainty": value.uncertainty,
            "original_text": value.original_text,
        }
    )


def _commencement_event_from_row(row: sqlite3.Row) -> CommencementEvent:
    return CommencementEvent(
        event_id=row["event_id"],
        target_id=row["target_id"],
        commencement_date=_commencement_date_from_row(row),
        condition=row["condition"],
        unknown_date=bool(row["unknown_date"]),
        evidence_id=row["evidence_id"],
        source_amendment_id=row["source_amendment_id"],
        recorded_at=_datetime_from_json(row["recorded_at"]),
    )
```

`_commencement_date_from_row` is the §3.4 fallback; `_legal_date_json` is the
only writer of the JSON column and goes through the existing `_json` helper.

### 6.4 Storage list

```python
def list_commencement_events(
    self, target_id: str | None = None, known_at: datetime | None = None
) -> CommencementEventList:
    """Return commencement events in two buckets.

    ``known`` is ordered by ``(recorded_at, event_id)``.  ``undated`` is
    ordered by ``event_id`` for determinism only.  With ``known_at``, ``known``
    is limited to ``recorded_at <= known_at`` (inclusive); rows recorded after
    the cutoff are in neither bucket.  ``undated`` is always returned in full:
    an unknown system time is a gap, not an event from before the cutoff.  A
    naive ``known_at`` raises ``ValueError``.
    """
    cutoff = _iso_dt(known_at)  # ensure_utc: naive -> ValueError

    known_where = ["recorded_at IS NOT NULL"]
    known_params: list[object] = []
    undated_where = ["recorded_at IS NULL"]
    undated_params: list[object] = []
    if target_id is not None:
        known_where.append("target_id = ?")
        undated_where.append("target_id = ?")
        known_params.append(target_id)
        undated_params.append(target_id)
    if cutoff is not None:
        known_where.append("recorded_at <= ?")
        known_params.append(cutoff)

    known_rows = self.connection.execute(
        "SELECT * FROM commencement_events WHERE "
        + " AND ".join(known_where)
        + " ORDER BY recorded_at, event_id",
        tuple(known_params),
    ).fetchall()
    undated_rows = self.connection.execute(
        "SELECT * FROM commencement_events WHERE "
        + " AND ".join(undated_where)
        + " ORDER BY event_id",
        tuple(undated_params),
    ).fetchall()
    return CommencementEventList(
        known=tuple(_commencement_event_from_row(row) for row in known_rows),
        undated=tuple(_commencement_event_from_row(row) for row in undated_rows),
    )
```

The two `SELECT`s are fixed fragments with bound parameters; the static test
rejects no f-string here, and the captured SQL contains only the target and
recorded-time filters. The known query uses `recorded_at IS NOT NULL` so the
cutoff cannot accidentally include an undated row.

### 6.5 `initialize()` migration

Insert after the existing `amendment_operations.recorded_at` block, before the
early `return`:

```python
            commencement_columns = {
                row[1]
                for row in self.connection.execute(
                    "PRAGMA table_info(commencement_events)"
                ).fetchall()
            }
            with self.connection:
                if "recorded_at" not in commencement_columns:
                    self.connection.execute(
                        "ALTER TABLE commencement_events ADD COLUMN recorded_at TEXT"
                    )
                if "commencement_lower" not in commencement_columns:
                    self.connection.execute(
                        "ALTER TABLE commencement_events ADD COLUMN commencement_lower TEXT"
                    )
                if "commencement_upper" not in commencement_columns:
                    self.connection.execute(
                        "ALTER TABLE commencement_events ADD COLUMN commencement_upper TEXT"
                    )
                if "precision_kind" not in commencement_columns:
                    self.connection.execute(
                        "ALTER TABLE commencement_events ADD COLUMN precision_kind TEXT"
                    )
                if "commencement_date_json" not in commencement_columns:
                    self.connection.execute(
                        "ALTER TABLE commencement_events ADD COLUMN commencement_date_json TEXT"
                    )
                self.connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_commencement_events_target_recorded "
                    "ON commencement_events(target_id, recorded_at, event_id)"
                )
                self.connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_commencement_events_recorded "
                    "ON commencement_events(recorded_at, event_id)"
                )
```

Every argument is a literal string or a variable holding a literal; no
`ast.JoinedStr` is passed to `.execute`. A second open sees all five columns and
both indexes and performs no change.

### 6.6 Test 18 legacy oracle

Execute `tests/fixtures/step09_legacy_schema_001.sql` into a temporary file DB,
seed a jurisdiction/source/evidence chain and legacy `commencement_events` rows
(a KNOWN row with an anchor, a row with no anchor + UNKNOWN, and a
NOT_APPLICABLE row), then open with `SQLiteStorage`. Assert: five columns
present; both indexes present; legacy rows unchanged; the KNOWN anchor reads
DAY/KNOWN; the no-anchor UNKNOWN reads `LegalDate.unknown()`; the NOT_APPLICABLE
row reads `not_applicable()`; close and reopen: no duplicate columns/indexes,
rows intact. The fixture is the oracle; do not synthesize the "old" DB by
mutating the new `001` at test time.

## 7. VALIDATION

Run from `global-law/temporal-engine`; record actual output for each.

### 7.1 Baseline and final suite

```bash
PYTHONPATH=src python3 -m pytest -q
```

Before: `550 passed, 9236 subtests passed` (supplied baseline; re-run at start).
After: `571 passed` with the existing `9236` subtests still passing. Any other
count is a failure to investigate, not a new expectation.

### 7.2 Targeted files

```bash
PYTHONPATH=src python3 -m pytest -q \
  tests/test_step09_commencement_storage.py \
  tests/test_step09_legal_date_span.py \
  tests/test_step06_caller_audit.py \
  tests/test_security_phase06.py
```

Expected: all pass. The caller-audit file is expected to fail **before** the pin
update and pass after it; that failure is the proof the pin is live, not a
reason to edit anything else.

### 7.3 Pin recomputation

```bash
grep -n "res = commencement_of(" src/temporal_engine/amendments.py
```

Update `tests/test_step06_caller_audit.py`'s integer to the observed line in the
same change. Research anchor is `1661`; the observed value wins.

### 7.4 Untouched-file and diff proof

```bash
sha256sum src/temporal_engine/query.py src/temporal_engine/temporal.py \
  src/temporal_engine/commencement.py
git diff --name-only
git status --short
git diff --check
```

Expected: the three hashes are identical before and after. Take
`git diff --name-only` before STEP09 as the baseline (STEP01–08 are uncommitted
and already in the diff); after STEP09 the list must be that baseline plus
exactly `src/temporal_engine/storage.py`, `migrations/001_initial.sql`, and
`migrations/001_initial.rollback.sql`. The baseline's
`src/temporal_engine/domain.py` and `src/temporal_engine/amendments.py` entries
stay and now also carry the STEP09 hunks. `tests/test_step06_caller_audit.py`
is already untracked in the baseline (not in `git diff --name-only`); its one
integer is updated in place. `git status --short` adds the new STEP09 test files
and fixture (plus the pre-existing STEP01–08 untracked reports);
`git diff --check` is silent. No commit, stage, push, PR, merge or tag.

### 7.5 Index proof

`test_known_queries_use_an_index` must capture the exact SQL from the actual
list calls, run `EXPLAIN QUERY PLAN` on it, and assert the expected index name
and no bare `SCAN commencement_events` (an index scan with `USING INDEX` is
acceptable for the no-cutoff known shape) per the C6 rule. A hand-written
look-alike SQL is not evidence.

## 8. HUMAN APPROVAL

None required for this decision or for implementing it: it is an internal
storage slice on synthetic data, with `NOT_READY_BLOCKED` and `OWNER_GATE`
unchanged. The slice stays uncommitted, exactly like STEP01–08. **This decision
authorizes no commit, stage, push, PR, merge or tag.** Whoever commits later
needs a separate authorization, and the intended shape is one reviewable change
for the code, the pin update and the tests together.
