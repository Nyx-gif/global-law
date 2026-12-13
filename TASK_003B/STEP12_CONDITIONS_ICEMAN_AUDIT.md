PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Iceman Contributor (Security / Architecture Audit, STEP12-D13 closure conditions C1+C2 delta)
STATUS: DONE — audit report only; no source/test/migration/fixture/commit change made.
NEED: Lead/Instinct ruling on whether C1 and C2 are satisfied as formulated (recommendation below: C1 satisfied; C2 satisfied with one MEDIUM memory-gate asymmetry that is documented residual-class but becomes sharper after the storage-door close).

# STEP12_CONDITIONS_ICEMAN_AUDIT.md

## 0. Scope and method (evidence only)

- Audited the STEP12 closure-condition delta (C1 provisional-date separation, C2 append-only+classified-source evidence FK) on top of the already-audited STEP12 slice. No code/test/migration/fixture edit performed.
- Read actual current files (not the closure prose alone): `temporal-engine/src/temporal_engine/commencement.py`, `amendments.py`, `storage.py`, `domain.py`, `query.py`, `temporal-engine/migrations/001_initial.sql`, `001_initial.rollback.sql`, `tests/test_step12_condition_gate.py`, `tests/test_step06_caller_audit.py`.
- Grounding from prior STEP12 artifacts (read): `TASK_003B/STEP12_CLOSURE.md` (C1/C2 conditions + "pin 1755/615 passed" at closure time), `TASK_003B/STEP12_ICEMAN_AUDIT.md` (previous PASS WITH NOTES).
- Commands run (read-only): full grep for `provisional_date`, `commencement_date`, `_conditional_legal_date`, `UPDATE/DELETE condition_fulfillments` over `src/`+`tests/`+`migrations/`; schema/storage FK inspection; `git diff --unified=5` from `global-law/` (the git root) for the touched files; `sha256sum` of golden fixture; targeted pytest (`tests/test_step12_condition_gate.py tests/test_step06_caller_audit.py tests/test_step08_replay_golden.py tests/test_step08_module_boundaries.py` → `38 passed, 50 subtests passed`; `-k a12` → `7 passed, 76 deselected`); full suite `PYTHONPATH=src python3 -m pytest -q` → `623 passed, 9236 subtests passed`; a real DB probe via `SQLiteStorage(':memory:')` + the test helper seed confirming UPDATE/DELETE raise and FK rejects dangling evidence (see C2).
- Evidence baseline: full suite green now at 623 passed (delta added C1/C2 tests; prior closure reported 615). Golden hash unchanged: `4865a153f4418ea8266bbae60366bb3183e3cade95985d8cae2f32c9b3dab7fb  tests/fixtures/step08_replay_golden.json`. Caller-audit pin now `amendments.py:1797` (test allows only that line) and matches the actual call (`sed -n '1793,1802p'` shows `res = commencement_of(` at 1797).

## 1. C1 — separate provisional date field (structural)

### C1.1 Type separation is real (not status-flag only)
- `CommencementResult.commencement_date` type is `LegalDate | None = None` (`amendments.py:255`) with docstring stating CONDITIONAL result carries `commencement_date=None` and the appointed date, when representable, lives only in `provisional_date` as a plain `datetime.date` with no knowledge/precision semantics (`amendments.py:243-253`).
- `CommencementResult.provisional_date` is `date | None = None` (`amendments.py:274-279`) — plain `datetime.date`, not `LegalDate`. The domain `LegalDate` is a different frozen dataclass carrying `value/precision/knowledge/uncertainty/original_text` (`domain.py`); `date` is stdlib and cannot carry those semantics.
- The conditional branch is the only branch that returns `commencement_date=None` (`amendments.py:1346-1360`, comment "STEP12 C1: no known date is claimed for a conditional result"). Conflicting returns `_conflicting_legal_date()` (a LegalDate) (`1268-1280`); known/mixed returns a `LegalDate` (`1291-1326`); NPA returns `not_applicable_date()` (`1328-1341`); missing/empty returns `unknown_date()` (`1362-1391`). This matches "commencement_date=None للفرع المشروط وحده".

### C1.2 Gate does not expose a provisional LegalDate
- Gate unresolved-condition path (`commencement.py:174-206`): constructs a `LegalDate(knowledge=CONDITIONAL, uncertainty=ev.condition)` only to feed `_consider(...)`, which sets `bad_status` and returns no date; when `bad_status is not None` the gate returns `(bad_status, None, max(known_recorded)|None)` (`commencement.py:254-256`). Gate never returns a date for CONDITIONAL/CONFLICTING/UNKNOWN bad status.
- `verified_condition_event_ids` returns only event ids (`commencement.py:69-117`); no provisional/fulfilled date is surfaced.

### C1.3 Production reads of `provisional_date` (full grep, src+tests+migrations)
- `grep -rn "provisional_date" global-law/temporal-engine/src global-law/temporal-engine/tests global-law/temporal-engine/migrations` = 30 hits total; in `src/` exactly 16 hits, all inside `amendments.py` (dataclass doc/field, local computation `provisional_dates` list + `min(...)`, construction sites, and one dedup key). No other src file reads it. No migration reads it.
- The single non-definition read in production logic is `amendments.py:2932` inside replay result dedup: `sorted({(..., c.commencement_date, c.provisional_date, ..., c.missing_causes): c for c in commencement_results}.values(), key=lambda c: c.target_id)`.
- Classification: **acceptable (identity-preserving dedup key, not a temporal calculation)**. It places the field in a tuple key for equality/dedup of `CommencementResult` objects; it does not compare it to legal/transaction time, does not feed gate/version selection, does not sort by it as a date axis, and does not convert it to `LegalDate`. Omitting it would wrongly collapse two results that differ only by provisional provenance. This is the "dedup مفتاح مقبول معلل" case named in the task.

### C1.4 No temporal calculation reads provisional_date
- No src consumer compares/orders/arithmetizes `provisional_date`. Gate/selector/engine/replay gate paths never reference it (`grep` confirms absence outside `amendments.py`).
- Tests assert the contract explicitly: `test_no_temporal_calculation_reads_provisional_date` (`tests/test_step12_condition_gate.py:574-608`) checks the provisional date is present on the result but gate returns `(CONDITIONAL,None,None)`, engine+selector return `UNRESOLVED_AMENDMENT`, replay application is `UNRESOLVED`; then contrasts that a verified case yields a `LegalDate` from the gate's known path.
- `test_unverified_conditioned_only_splits_provisional_from_known_date` (`546-573`) asserts `commencement_date is None`, `provisional_date == date(2020,1,15)`, `type(provisional_date) is date`, and `not isinstance(provisional_date, LegalDate)`.

### C1.5 `commencement_date=None` consumer impact (conditional branch only)
- Production src accesses to `.commencement_date` on a CommencementResult: only `amendments.py:2932` (tuple key inclusion). No `.commencement_date.value` / `.commencement_date.knowledge` access on any `CommencementResult` in `src/` (`grep` over `src/` shows all other `.commencement_date` accesses are on `CommencementEvent` / instrument / amendment objects, or storage row decoding/encoding of event dates). Tuple equality/hash with `None` is safe.
- Shape change is real: before C1 delta a CONDITIONAL unresolved result carried a `LegalDate(knowledge=CONDITIONAL, value=None, precision=UNKNOWN, uncertainty=condition_text)` in `commencement_date`; after delta it carries `None`. A consumer doing `result.commencement_date.value` on a CONDITIONAL result would now `AttributeError` (previously it returned `None`). But no such production consumer exists in `src/`; existing tests that read `.commencement_date.value` do so on KNOWN/MISSING/NOT_APPLICABLE/CONFLICTING/KNOWN_WITH_UNKNOWN_COMMENCEMENT cases, which still return `LegalDate`. Step12 tests were updated to the new contract (`is None` for conditional-unresolved).
- Replay `ReplayResult.commencement` carries the objects; dedup/printing/comparison do not dereference through `.value`. No `api/` package exists under `temporal-engine/src` (and no non-test python outside `temporal-engine` imports `temporal_engine` except src/tests per `grep`).

### C1.6 min-for-multiple and representability
- Multiple unresolved conditioned events: `provisional_dates` collects only appointed dates that are `value is not None` and `precision is DatePrecision.DAY` (`amendments.py:1148-1161`); `provisional_date = min(provisional_dates) if provisional_dates else None` (`1262-1264`). Order-independent. Test `test_multiple_unverified_conditioned_pick_earliest_provisional` (`620-643`) confirms earliest wins in both permutations.
- Unrepresentable (non-DAY precision): no provisional date synthesized, cause remains visible. Test `test_unrepresentable_provisional_is_none_with_cause_visible` (`645-673`) covers MONTH precision and undated-recorded_at exclusion.
- This cannot create legal certainty because the result stays `CONDITIONAL`, `commencement_date` stays `None`, gate/engine/selector/replay remain fail-closed, and the field is a plain `date` not consumed by any temporal calculation.

### C1.7 `_conditional_legal_date` removal
- `grep -rn "_conditional_legal_date" global-law/temporal-engine/src global-law/temporal-engine/tests` = no hits.

### C1.8 The "three remaining confirmations in commencement_date" (not circumvention)
The task asked to confirm these are correct in meaning (known/verified originally), not a circumvention. Actual assertions found (4, all correct):
- `tests/test_step12_condition_gate.py:196` — mixed known + unresolved-conditioned, status `KNOWN_WITH_UNKNOWN_COMMENCEMENT`: `commencement_date == COND_DATE` is the known plain event's date; unresolved conditioned event's appointed date is separately in `provisional_date` (line 199) and cause is `CONDITION_UNRESOLVED`. Correct (known date comes from a known source, not from the unresolved condition).
- `tests/test_step12_condition_gate.py:275` — fulfillment resolves (recorded inside cutoff): status `KNOWN_COMMENCED`, `commencement_date == COND_DATE` (the conditioned event's own appointed date, now legitimately verified). `provisional_date is None` (277). Correct by STEP12 Q6 ruling (resolved-to-provisional-event-date, not `fulfilled_at`).
- `tests/test_step12_condition_gate.py:377` — multiple valid fulfillments, existential resolution: same as 275; `provisional_date is None` (379). Correct.
- `tests/test_step12_condition_gate.py:613` — mixed known+conditioned distinct dates: `commencement_date == LegalDate.known(2021-06-01)` (the known event's date), `provisional_date == date(2020,1,15)` (conditioned unresolved). Correct; explicitly distinguishes the two fields.

No assertion sets `commencement_date` to a non-None value for an unresolved-CONDITIONAL-only result. The unresolved-only cases assert `commencement_date is None` (565, 631, 650, 660).

## 2. C2 — append-only + classified evidence FK

### C2.1 Append-only triggers raise (real DB probe)
- Migration (`001_initial.sql:273-274`): creates `condition_fulfillments_append_only_update` BEFORE UPDATE and `condition_fulfillments_append_only_delete` BEFORE DELETE, both `SELECT RAISE(ABORT, 'append-only')`.
- Old-DB init (`storage.py:457-464`): creates the same two triggers with `IF NOT EXISTS`.
- Rollback (`001_initial.rollback.sql:1-2`) drops index then table.
- Real probe (SQLiteStorage(':memory:'), seeded via `_seed_chain`, one real fulfillment row inserted): `UPDATE ... SET fulfilled_at_json='{}'` -> `IntegrityError append-only`; `DELETE ...` -> `IntegrityError append-only` (both rolled back). Confirms triggers fire on the actual initialized DB, not just migration text.

### C2.2 Evidence FK rejects dangling ref (new table, storage door)
- Migration table DDL (`001_initial.sql:215-222`): `evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id)`.
- Old-DB init DDL (`storage.py:444-452`): same FK in `CREATE TABLE IF NOT EXISTS condition_fulfillments`.
- Storage append guard (`storage.py:669-679`) rejects empty `fulfillment_id/condition_event_id/evidence_id` with `ValueError`.
- Real probe: appending a fulfillment with `evidence_id='ev_missing'` (non-empty, no evidence row) -> `IntegrityError FOREIGN KEY constraint failed`; row not stored. Existing test `test_fulfillment_with_missing_evidence_row_raises_integrity_error` (`tests/test_step12_condition_gate.py:721-739`) asserts the same.

### C2.3 "Old tables without FK" — code/comment honesty
- Single-evidence-id tables in migration: `commencement_events.evidence_id` REFERENCES evidence (NOT NULL) (`001_initial.sql:153` context / line ~206 in file), `repeal_events.evidence_id` REFERENCES evidence (NOT NULL) (~195), `amendment_operations.evidence_id` REFERENCES evidence (NOT NULL) (~153), `condition_fulfillments.evidence_id` REFERENCES evidence (NOT NULL) (219), `transitional_provisions.evidence_id` REFERENCES evidence (NOT NULL) (235). `legal_citations.evidence_id` is nullable FK (`246`). These FKs are in the base migration.
- JSON-array evidence reference columns (`provision_versions.evidence_ids`, `instrument_versions.evidence_ids`, `amendment_instruments.evidence_ids`, `amendment_operations.evidence_ids`) cannot carry SQL FK by structure; this is not documented in src code/comments (no `dangling/FK/no FK` comment found in `src/temporal_engine/`).
- The old-DB initialize path creates/repairs only `condition_fulfillments` (plus column additions/indexes for commencement_events/amendment_operations) and does not recreate existing old tables; but since 001_initial.sql is the only migration and already contains those FKs, a DB created from this schema has them. For a hypothetical pre-FK DB there is no migration path adding FK to old tables (SQLite limitation) — also not documented in code.
- Judgment: the storage-door claim is **true for condition_fulfillments and for fresh/migrated DBs of the single-evidence-id tables**. The "bقية الجداول القديمة بلا FK معلنة بدقة" statement is **partly overstated as written** (single-id old tables do have FK in migration) but **materially true** for JSON-array evidence-id fields and for the in-memory gate; and that limitation is **not declared in code/comments, only in audit/report text**.

### C2.4 Memory gate accepts dangling non-empty evidence_id (judgment requested)
- Real probe (same DB, dangling fulfillment object kept in memory, never appended): `verified_condition_event_ids([ev], [dangling], T3)` returned `frozenset({'e_cond'})`; `commencement_gate(...)` returned `(KNOWN_COMMENCED, LegalDate(2020-01-15, DAY, KNOWN))`; `commencement_of(...)` returned `KNOWN_COMMENCED` with no causes. The dangling non-empty evidence reference was accepted by the verifier and resolved the condition in memory.
- Empty evidence_id is fail-closed in memory: verifier returns empty set, gate/commencement return CONDITIONAL. (Storage append also rejects empty.)
- Domain `ConditionFulfillment` does not validate evidence_id non-empty/existent (`domain.py:753-791` only normalizes `recorded_at`).
- Judgment (classified): **MEDIUM (design asymmetry), not a storage-door regression.** Before C2, storage and memory were equally permissive about dangling refs. After C2, storage is closed (FK) but memory can still verify on a dangling ref. This means an in-memory-constructed fulfillment (engine/replay `fulfillments=` argument, no storage) can produce a KNOWN_COMMENCED verdict backed by no evidence row — the opposite of fail-closed for evidence existence. It is mitigated by (a) no production producer constructs fulfillments, (b) the storage path cannot persist such a record, (c) the verifier does check non-empty evidence_id / recorded_at / fulfilled_at / target match. But post-C2 the asymmetry is sharper and should be declared as a residual (code comment or explicit residual register), not only left in report history. This does **not** negate C2 as formulated (C2 required FK+append-only at storage and a classified source, which are satisfied); it is a remaining memory-side integrity gap.

### C2.5 No UPDATE in any code path on condition_fulfillments
- `grep -rn "UPDATE condition_fulfillments|update_condition_fulfillment|DELETE FROM condition_fulfillments" global-law/temporal-engine/src global-law/temporal-engine/tests global-law/temporal-engine/migrations` = only `tests/test_step12_condition_gate.py:686` and `:693`, both inside the probe test that asserts the trigger raises. No src/migration UPDATE/DELETE path. (Test strings are probe assertions, not production/code-path updates.)

## 3. Boundaries (requested)

- `query.py:99` is `selection = provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)` — A12 intact (`sed` confirmed). A12 tests: 7 passed, 76 deselected.
- Golden hash unchanged: `4865a153f4418ea8266bbae60366bb3183e3cade95985d8cae2f32c9b3dab7fb` (matches STEP12 closure). `tests/test_step08_replay_golden.py` passed.
- Caller-audit pin is `amendments.py:1797` (`tests/test_step06_caller_audit.py` allowlist); actual call at 1797 confirmed. Caller audit passed (7 passed, 7 subtests).
- No new dependencies observed in the diff (schema/src/tests only); no packaging file in diff.
- "Three remaining confirmations in commencement_date" are correct in meaning (see C1.8): all are verified/known cases (KNOWN_COMMENCED after fulfillment, or KNOWN_WITH_UNKNOWN_COMMENCEMENT where the known date comes from a separate known event) — none is an unresolved-CONDITIONAL case claiming a known date.

## 4. Classified finding register

| ID | Severity | Location | Evidence | Why it matters / disposition |
|---|---|---|---|---|
| STEP12-COND-MED-01 | MEDIUM | `commencement.py:96-117` (`verified_condition_event_ids`) + in-memory callers (`amendments.py`, `temporal.py`, `query.py`) | Real probe: dangling non-empty `evidence_id` not present in `evidence` table verifies in memory (`verified_condition_event_ids` returns the event id; gate returns `KNOWN_COMMENCED`; `commencement_of` returns `KNOWN_COMMENCED`, no causes). Storage append correctly rejects same object with FK `IntegrityError`. | Memory gate can verify a condition on a dangling evidence ref after storage door was closed; asymmetry is sharper post-C2. Not a C2 storage failure; residual integrity gap to declare. |
| STEP12-COND-LOW-01 | LOW | `src/temporal_engine/` (no comments), JSON-array evidence-id columns in migration/storage model | No `dangling/FK` comment in src; JSON-array `evidence_ids` columns have no SQL FK by structure; single-id columns do have FK in migration. | The "old tables without FK / memory gate accepts dangling" limitation is report-only, not code/comment-declared; easy to lose on future refactor. |
| STEP12-COND-INFO-01 | INFORMATIONAL | `amendments.py:2932` | Only src read of `provisional_date` is replay-result dedup key tuple. | Acceptable identity-preserving dedup, not temporal calculation (task allows if explained). |
| STEP12-COND-INFO-02 | INFORMATIONAL | `amendments.py:1148-1161`, `1262-1264` | Provisional collected only for DAY-precision, non-None value, unresolved conditioned event not excluded by unknown recorded_at/unknown_date; min() picks earliest. | Correctly bounded display-only provenance; cannot create certainty. |
| STEP12-COND-INFO-03 | INFORMATIONAL | shape change, conditional branch | `commencement_date` for unresolved CONDITIONAL changed from `LegalDate(CONDITIONAL, value=None, ...)` to `None`. | No production src dereference of `.value/.knowledge` on CommencementResult.commencement_date; tuple/repr safe; but an out-of-tree consumer using old shape would break loudly (AttributeError) rather than silently. |

## 5. Judgment (the two conditions)

- **C1 (separate field, different type, no temporal calculation reads it): SATISFIED.** `provisional_date` is a plain `datetime.date | None` (different type from `LegalDate`), carried only on the unresolved-conditional path; `commencement_date` is `None` for that branch alone; gate/engine/selector/replay do not read provisional_date; the only src read is the replay dedup-key tuple (identity-preserving, explained); tests explicitly assert the split and the non-consumption. `_conditional_legal_date` removed.
- **C2 (append-only + classified source, not free text): SATISFIED at storage/schema level, with one memory-side residual.** `condition_fulfillments` has append-only UPDATE/DELETE triggers in migration and old-DB init (real probe: both raise `IntegrityError append-only`); `evidence_id` is `NOT NULL REFERENCES evidence(evidence_id)` in migration and old-DB init (real probe: dangling ref raises FK `IntegrityError`); storage append rejects empty evidence id; no UPDATE/DELETE code path exists. The "classified source" is represented by the FK to `evidence` (whose row carries `source_reference` / `page_or_article_location`) rather than a free-text fulfillment field — this matches the stated condition. Residual: memory gate still verifies a dangling non-empty evidence_id (MEDIUM asymmetry, report-only until now).

## 6. Recommendation

**C1 = closeable. C2 = closeable as formulated, but record MEDIUM STEP12-COND-MED-01 as an explicit residual (memory verifier accepts dangling non-empty evidence ref even though storage now rejects it).** No CRITICAL/HIGH blocking defect found in the audited C1/C2 delta itself. Full suite green (623 passed, 9236 subtests), golden hash unchanged, A12/caller pin intact.
