PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Iceman Contributor (Security / Architecture Audit, STEP12-D13 — condition gate fail-closed + fulfillment record)
STATUS: DONE — audit report only; no source/test/migration/fixture/commit change made.
NEED: Lead decision on whether to close the STEP12 slice (recommendation below: no blocker found).

# STEP12_ICEMAN_AUDIT.md

## 0. Scope and method (evidence only)

- Reviewed actual working-tree diff over committed HEAD `3dbc3ebe9e4` (`git diff --stat`: 8 files, +1880/−785 in `temporal-engine/src`+`tests`, plus migration/rollback changes). The diff is an accumulated uncommitted STEP01–11+STEP12 working tree; this audit isolates the STEP12-D13 layer (condition gate + `ConditionFulfillment` + wiring/storage/migration/guard/tests/pins).
- Read: `TASK_003B/STEP12_DIRECTOR_DECISION.md` (full, Q1–Q6/§5/§6.5/§7), `TASK_003B/STEP12_CONDITION_RESEARCH_REPORT.md`, and actual source: `src/temporal_engine/commencement.py`, `amendments.py` (STEP12 sites), `temporal.py`, `query.py`, `storage.py`, `domain.py`, `migrations/001_initial.sql`, `migrations/001_initial.rollback.sql`, `tests/test_step06_caller_audit.py`, `tests/test_step12_condition_gate.py`.
- Baseline rerun by me (temporal-engine, the expected 615 baseline): `cd global-law/temporal-engine && PYTHONPATH=src python3 -m pytest -q` → `615 passed, 9236 subtests passed in 2.59s`.
- Targeted reruns by me: `tests/test_step12_condition_gate.py` → `20 passed`; `tests/test_step06_caller_audit.py` → `7 passed, 7 subtests passed`; `tests/test_task003b_temporal_integrity.py -k a12` → `7 passed, 76 deselected`; `tests/test_step08_replay_golden.py tests/test_step08_module_boundaries.py` → `3 passed, 43 subtests passed`; STEP05/06/09/10 invariants bundle → `45 passed, 9093 subtests passed`.
- "unittest from global-law" (literal root discovery: `python3 -m unittest discover -q` from `global-law/`) collected `Ran 0 tests` (invocation/discovery mismatch at repo root, not a temporal-engine failure); the authoritative STEP12 baseline is the pytest count above, which matches the director's expected `615 passed, 9236 subtests passed`.
- Reproduced STEP12 pillar probes in `/tmp` (no repo files modified) against the working tree (`PYTHONPATH=src`).
- `git diff --check` clean. No file in the repo was modified except this report file.

## 1. STEP12 surface (what the diff actually contains)

- `domain.py`: adds `ConditionFulfillment` frozen dataclass after `CommencementEvent` (`@dataclass(frozen=True) class ConditionFulfillment`, fields `fulfillment_id/condition_event_id/fulfilled_at/evidence_id/source_amendment_id/recorded_at`; `recorded_at` normalized via `ensure_utc` in `__post_init__`, naive => `ValueError`) — `src/temporal_engine/domain.py:753-791`.
- `commencement.py`: adds `ConditionFulfillment` import, `verified_condition_event_ids(...)` single opinion, and fail-closed gate loop (V1c order) + `_consider(None)` rank fix — `src/temporal_engine/commencement.py:13-24, 69-210`.
- `amendments.py`: imports `ConditionFulfillment`, `verified_condition_event_ids`, storage helpers, and fulfillment-source guard; `commencement_of` gains keyword-only `fulfillments=()` and unresolved-condition cause logic; replay/ordering/conflict helpers thread `fulfillments` — `src/temporal_engine/amendments.py:47-112, 1062-1148, 1562-1588, 1748-1818, 1960-1971` (and signature forwarding at `572-604, 867-905, 441-487`).
- `temporal.py`: adds `ConditionFulfillment`, `_require_condition_fulfillment_sources`, fulfillment-aware `commencement_uncertainty` and `version_at` — `src/temporal_engine/temporal.py:22-43, 703-742, 771-809, 1325-1348`.
- `query.py`: in-place constructor/import extension and storage-mode fulfillment fetch in `_from_selection` (local import, no module-level storage import) — `src/temporal_engine/query.py:22-25, 91-100, 221-239`.
- `storage.py`: protocol + `condition_fulfillments_for`, decoder, old-DB `initialize` CREATE TABLE/INDEX/TRIGGER IF NOT EXISTS for `condition_fulfillments`, append/list methods — `src/temporal_engine/storage.py:68-110, 215-235, 431-464, 669-715`.
- Migrations: `001_initial.sql` adds `condition_fulfillments` table + index + 2 append-only triggers; `001_initial.rollback.sql` drops index/table at top. (The migration diff also contains STEP09/STEP11 columns/indexes on `commencement_events`/`amendment_operations`; those are accumulated non-STEP12 working-tree changes, not STEP12 decisions.)
- Tests/pin: `tests/test_step12_condition_gate.py` (new, 20 tests, names match Q5 exactly), `tests/test_step06_caller_audit.py` pin updated to observed `amendments.py:1755`.

## 2. Audit findings (classified)

### STEP12-INFO-01 — Multi-record existential resolution allows conflicting `fulfilled_at` values silently (director-accepted residual)
- **Severity:** INFORMATIONAL (no block; explicitly accepted by director Q2/Q6).
- **Evidence:** `verified_condition_event_ids` returns a `frozenset` of event ids and treats any one satisfying record as sufficient (`commencement.py:96-112`); it never compares `fulfilled_at` across records. Probe (`/tmp/step12_probe.py`): two valid records for same conditioned event with different `fulfilled_at` (`2023-01-01` vs `2025-05-05`) => gate/commencement resolve to provisional event date `2023-01-01`, no conflict, no warning. Test `test_any_valid_fulfillment_resolves_regardless_of_date_disagreement` exists/passes.
- **Why acceptable:** director Q2 rules "existential any-valid" because fulfillment date is evidence metadata and provisional event date is the legal date; disagreement on `fulfilled_at` cannot change the commencement verdict.
- **Risk carried:** an audit trail conflict (two different fulfillment dates both "valid") is not surfaced to caller; declared residual.

### STEP12-INFO-02 — Empty-string condition (`""`) is treated as no condition (spec-literal edge)
- **Severity:** INFORMATIONAL (spec-conformant; narrow malformed-data edge).
- **Evidence:** gate/commencement presence checks use Python truthiness: `getattr(ev, "condition", None)` (`commencement.py:91, 175`) and `if condition_text:` (`amendments.py:1109`). Probe: `condition=""` + concrete known date, no fulfillment => gate `KNOWN_COMMENCED 2023-01-01`, commencement `KNOWN_COMMENCED` no causes. Probe: whitespace `"   "` => fail-closed `CONDITIONAL` with `CONDITION_UNRESOLVED`.
- **Why not a block:** director Q1 states "event whose `condition` is a non-empty string..." — `""` is empty, so treating it as absent matches the spec text. Whitespace-only remains fail-closed. No production producer exists; storage round-trips verbatim.
- **Residual risk:** a malformed/manual row storing `condition=""` (not `NULL`) would bypass the condition gate. Mitigation is at producer/validation layer (out of STEP12 scope).

### STEP12-INFO-03 — Verified condition does not rescue unknown event system time (intended fail-closed)
- **Severity:** INFORMATIONAL.
- **Evidence:** probe "event recorded_at=None + valid record" => gate `UNKNOWN_COMMENCEMENT` (step 3 after verified condition skips step 2 but hits unknown-recorded_at), commencement `MISSING_COMMENCEMENT` with only `EVENT_UNKNOWN` (no `CONDITION_UNRESOLVED`, condition text preserved). Matches `commencement.py:206-209` ("Unknown system time is a gap; a verified condition does not fix it") and V1c order.
- **Why acceptable:** correct fail-closed; record resolves condition, but event's own system-time gap remains.

### STEP12-INFO-04 — Conditioned event with non-KNOWN/concrete date is un-verifiable (intended)
- **Severity:** INFORMATIONAL.
- **Evidence:** helper admits event into `conditioned` only when `condition` truthy, not `unknown_date`, and `commencement_date.knowledge is DateKnowledge.KNOWN` with non-None value (`commencement.py:88-95`). Probe: conflicting-date conditioned event + perfect fulfillment => `CONFLICTING`, `CONDITION_UNRESOLVED`; conditional-date conditioned event + perfect fulfillment => `CONDITIONAL`, `CONDITION_UNRESOLVED`. Fail-closed.

### STEP12-INFO-05 — `condition_fulfillments` omitted from `_expected_tables` by design; missing-table append is loud
- **Severity:** INFORMATIONAL.
- **Evidence:** `_expected_tables` unchanged and does not include `condition_fulfillments` (`storage.py:340-347`). Old-DB branch creates table/index/triggers with `IF NOT EXISTS` (`storage.py:444-464`). Probe: dropping the table after init then `append_condition_fulfillment` => `OperationalError: no such table: condition_fulfillments` (loud). Reopening via `SQLiteStorage` recreates table (`condition_fulfillments exists after reopen: True`). Decision Q3 requires this omission to avoid pre-STEP12 DB "partial temporal database" failure.

No CRITICAL / HIGH / MEDIUM / LOW finding was identified in the STEP12 logic.

## 3. Required audit questions (evidence)

### Q-A1. Fail-closed is real? (gate + commencement_of + all paths)

- **Gate (`commencement.py:164-210`):** target filter first; cutoff excludes event recorded after `known_at` (step 1); unresolved condition checked before `recorded_at is None` (step 2, V1c) => unresolved condition never falls through to date-known path and never appends to `known_dates`; conflicting own date is surfaced before synthetic CONDITIONAL (`_consider(ev.commencement_date)` then synthetic CONDITIONAL) so CONFLICTING outranks; unknown system time only after condition branch (step 3); only then normal date classification (step 5). `_consider(None)` rank-corrected (`bad_rank` applies to `None`/UNKNOWN) preventing order-dependent downgrade (`commencement.py:140-163`).
- **commencement_of (`amendments.py:1091-1148`):** uses same `verified_condition_event_ids` (`1092-1094`); unresolved condition sets `conditional_flag + missing_flag + CONDITION_UNRESOLVED` and does not append known date (`1112-1138`); keeps condition text for display (`1110-1111`); `recorded_at is None` => `EVENT_UNKNOWN` and continue; unknown/conflicting/conditional kinds classified; final conditional branch is `if conditional_flag:` (`1304`) not re-conditionalized by mere presence of text.
- **No free-text evaluation:** `.condition` usages in src are presence checks / display / persistence only: `commencement.py:175,198` (presence + uncertainty display), `amendments.py:1109-1111, 1300?` display flow, `amendments.py:2890` result projection includes `c.condition`, `storage.py:207,613` persistence, `domain.py:760` docstring. No branch compares condition text to "fulfilled"/any value.
- **Helper pillars (probe-verified):** no fulfillment => CONDITIONAL/CONDITION_UNRESOLVED; valid fulfillment => resolves to provisional `2023-01-01` (not fulfillment date); empty evidence / record recorded_at None / record after cutoff / fulfilled_at unknown-conditional-conflicting / wrong event_id / condition text says "fulfilled..." / unknown_date event / conditional/conflicting event-date => all stay unresolved (CONDITIONAL / MISSING as applicable). Recorded_at == known_at resolves (inclusive).
- **Replay/engine/version_at:** probe shows conditioned no-fulfillment yields replay app `UNRESOLVED` (`reason "commencement is conditional/conflicting/unknown; text operation not applied"` at `amendments.py:1960-1971`), engine uncertainty `UNRESOLVED_AMENDMENT`, version_at `UNRESOLVED_AMENDMENT`. STEP12 tests 1-3 pass.

### Q-A2. Single opinion / no second logic / ordering helpers default-safe

- `verified_condition_event_ids` is defined once (`commencement.py:69`) and used only by gate (`commencement.py:146`) and `commencement_of` (`amendments.py:89 import, 1092 call`). `grep` for `verified_condition_event_ids|condition_event_id` in src shows only these definition/call sites plus storage serde/DDL/field references and domain field (no alternate verifier).
- Ordering/conflict helpers accept `fulfillments=()` default and forward: `operation_ordering_date` (`amendments.py:441-487`, forwards to gate, doc states cache must not outlive one fulfillment set), `operation_partial_order` (`572-604`, forwards into `operation_ordering_date`), `detect_conflicts` (`867-905`, forwards into `operation_partial_order`). Replay passes same `condition_records` to detect_conflicts / partial_order / _adjusted_legal_date / _gate_for / record_commencement (`1755, 1761-1776, 1795-1817`). No behavior change without fulfillments (default empty => no verification).
- Multi-record conflicting `fulfilled_at` passes silently by director-accepted existential rule (STEP12-INFO-01).

### Q-A3. Guards / fetch / no semantic SQL

- Two-authority guards present and exact: `temporal._require_condition_fulfillment_sources` rejects `fulfillments is None` with required message and rejects `storage is not None and fulfillments` with required message (`temporal.py:703-727`); called by engine constructor (`query.py:93`) and replay (`amendments.py:1568`). Probe confirms both rejections on engine and replay.
- Engine storage-mode fetch: on storage, fetches `commencement_events_for(self.storage, provision_id, known_at)` and `condition_fulfillments_for(self.storage, known_at)` (cutoff-aware), else uses in-memory (`query.py:221-239`). Replay fetch: open once (`commencement_events_for(storage)` / `condition_fulfillments_for(storage)` without known_at), gate applies per-op known_at (`amendments.py:1748-1755, 1785-1807`).
- No semantic SQL filter for fulfillments: SQL is `SELECT * FROM condition_fulfillments` + optional `WHERE recorded_at <= ?` + fixed order; no condition/evidence/fulfilled_at/target filter (`storage.py:702-715`, docstring states this). Storage `condition` mentions are table/column names or commencement_events persistence, not WHERE predicates.
- A door forgetting fulfillments fails closed only (defaults `()`), but never resolves — declared residual; engine/selector/replay/storage-memory agreement covered by STEP12 tests 19-20.

### Q-A4. Storage / migration

- `condition_fulfillments` table has PK, NOT NULL fields, `condition_event_id` FK to `commencement_events(event_id)`, `recorded_at` nullable (`001_initial.sql:215-222`, storage old-DB DDL `storage.py:444-452`).
- Index `(condition_event_id, recorded_at)` present in migration and old-DB init (`001_initial.sql:261-262`, `storage.py:453-456`).
- Append-only triggers present in migration and old-DB init (`001_initial.sql:273-274`, `storage.py:457-464`). Rollback drops index then table at top (`001_initial.rollback.sql:1-2`).
- Old-DB reopen: existing-DB branch (all `_expected_tables` present) creates table/index/triggers IF NOT EXISTS, no row mutation; reopen idempotent (covered by test 18 passing). `_expected_tables` unchanged and does not include `condition_fulfillments` (`storage.py:340-347`) so pre-STEP12 DBs are not misclassified as "partial".
- Missing table + append fails loudly (`OperationalError no such table`, probed). No UPDATE path for condition_fulfillments (`grep -rn "UPDATE condition_fulfillments|update_condition_fulfillment" src migrations` = none).
- Append guard rejects empty `fulfillment_id/condition_event_id/evidence_id` (`storage.py:669-679`); decoder round-trips `fulfilled_at_json` and `recorded_at` (`storage.py:215-225`).

### Q-A5. Constants / boundaries

- `_BAD_COMMENCEMENT` unchanged (`temporal.py:721-725` = CONDITIONAL, CONFLICTING, UNKNOWN_COMMENCEMENT). `CommencementStatus` enum unchanged (`commencement.py:37-49`, CONDITIONAL already present).
- `missing_flag ⇔ causes` preserved: every cause insertion in `commencement_of` is paired with `missing_flag = True` in same branch (condition unresolved, event recorded_at None, event unknown_date, operation unknown, instrument unknown, missing amendment). No cause added without flag. STEP06 property/symmetry green (invariant bundle passes: 45 passed, 9093 subtests).
- Mixed case keeps known date + new cause: probe shows gate CONDITIONAL, commencement_of `KNOWN_WITH_UNKNOWN_COMMENCEMENT` at known date with `('CONDITION_UNRESOLVED',)`.
- A12 pin intact: `query.py:99` is still `selection = provision_at(...)` (`grep` confirmed). A12 targeted run `7 passed, 76 deselected`.
- Caller-audit pin updated to observed line: `amendments.py:1755` = `res = commencement_of(`; `tests/test_step06_caller_audit.py` allows exactly that line. Caller-audit test passes.
- Golden hash unchanged: `4865a153f4418ea8266bbae60366bb3183e3cade95985d8cae2f32c9b3dab7fb  tests/fixtures/step08_replay_golden.json`; golden+boundaries pass (`3 passed, 43 subtests passed`).
- `fulfilled_at` is never used as effective/commencement date: grep shows only helper validation (`commencement.py:101-103`), storage serde/DDL (`storage.py:219,447,683,690`), and domain field/doc (`domain.py:761,770`). No assignment to `commencement_date`, no append to `known_dates`, no gate/selector return of fulfillment date.

## 4. Verdict

**No blocking finding (CRITICAL/HIGH/MEDIUM/LOW = none) against closing the STEP12-D13 slice as implemented.**

The STEP12 condition gate is fail-closed on the audited paths: unresolved conditioned events do not enter `known_dates` (gate, commencement_of, replay gate, engine/selector through commencement_uncertainty), free-text condition is presence/display only, verification requires the full pillar set (conditioned+known-concrete event, matching event id, non-empty evidence, KNOWN concrete `fulfilled_at`, known record `recorded_at` not after cutoff), and the single verifier is shared. Storage/migration are append-only and old-DB safe; two-authority/None guards are explicit at engine/replay; A12/caller-audit pin/golden hash/baseline are green.

Residuals carried forward (director-accepted / already declared): existential multi-record validity with no `fulfilled_at` disagreement conflict (INFO-01), retroactive provisional-date semantics (Q6), dangling non-empty evidence id not FK-validated (Q6), open replay fetch cost class (Q6), future doors must thread fulfillments (Q6), and malformed `condition=""` being spec-literally "non-empty string = false" (INFO-02).

I did not modify any repository file other than this report. No commit/stage/push/PR/merge/tag performed.
