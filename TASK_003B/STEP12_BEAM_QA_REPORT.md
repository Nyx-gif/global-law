PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: Beam Contributor (QA & Integration)
STATUS: DONE — independent QA complete; no defects found
NEED: none

# STEP12 (D13) condition gate — independent QA report

## 1. Commands run and literal results

Working directory for all commands below: `global-law/temporal-engine`.

### 7.1 Full suite
```bash
PYTHONPATH=src python3 -m pytest -q
```
Result: `615 passed, 9236 subtests passed in 3.38s`.

### 7.2 New guard tests
```bash
PYTHONPATH=src python3 -m pytest -q tests/test_step12_condition_gate.py
```
Result: `20 passed in 0.14s`.

### 7.3 Invariants, pins and storage
```bash
grep -n "res = commencement_of(" src/temporal_engine/amendments.py
```
Result: `1755:        res = commencement_of(`.

```bash
PYTHONPATH=src python3 -m pytest -q tests/test_step06_caller_audit.py
```
Result: `7 passed, 7 subtests passed in 0.12s`.

```bash
PYTHONPATH=src python3 -m pytest -q tests/test_task003b_temporal_integrity.py -k a12
```
Result: `7 passed, 76 deselected in 0.23s`.

```bash
PYTHONPATH=src python3 -m pytest -q \
  tests/test_step05_mixed_commencement.py \
  tests/test_step06_property.py \
  tests/test_step06_symmetry.py \
  tests/test_step09_commencement_storage.py \
  tests/test_step10_wiring.py
```
Result: `45 passed, 9093 subtests passed in 1.08s`.

```bash
grep -n "selection = provision_at" src/temporal_engine/query.py
```
Result: `99:        selection = provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)`.

### 7.4 Golden and boundaries
```bash
PYTHONPATH=src python3 -m pytest -q \
  tests/test_step08_replay_golden.py \
  tests/test_step08_module_boundaries.py
```
Result: `3 passed, 43 subtests passed in 0.10s`.

```bash
sha256sum tests/fixtures/step08_replay_golden.json tests/fixtures/step09_legacy_schema_001.sql
```
Result:
```text
4865a153f4418ea8266bbae60366bb3183e3cade95985d8cae2f32c9b3dab7fb  tests/fixtures/step08_replay_golden.json
5006654f964fd44a07b0e48fc30161bd2b6c141105195167a4dabfe30b23468f  tests/fixtures/step09_legacy_schema_001.sql
```

### Compile and whitespace
```bash
python3 -m compileall -q src tests
```
Result: exit code `0`.

```bash
git diff --check
```
Result: exit code `0` (silent).

## 2. Judgment by group

### Gate (fail-closed)
PASS. `commencement_gate` returns `(CONDITIONAL, None, None)` for a conditioned event with a concrete known date; `commencement_of` returns `CONDITIONAL` with `CONDITION_UNRESOLVED`. Free-text conditions, including the text `"fulfilled"`, never grant verification. The conditioned known date is never added to `known_dates`. Guard tests 1 and 7 pass, including the `_consider(None)` rank fix in both event orders.

### ConditionFulfillment record and resolution
PASS. The dataclass is in `domain.py` immediately after `CommencementEvent`, is frozen, and validates `recorded_at` like `CommencementEvent`. Resolution requires all five checks in `verified_condition_event_ids`: conditioned event with concrete `KNOWN` date, matching event id, non-empty evidence, `KNOWN` `fulfilled_at` with a value, and a known `recorded_at` inside the cutoff. Existential any-valid resolution and provisional event-date exposure are implemented and pinned by tests 9 and 16.

### Threading, guard and storage fetch
PASS. Engine and replay fetch fulfillments from storage when in storage mode, reject mixed storage/fulfillments authority, and reject `fulfillments=None`. The replay threads records into all five decision points. The two-authority and storage/memory equality guards pass (tests 19 and 20). `query.py:99` remains unchanged and A12 passes (`7 passed, 76 deselected`).

### Storage, append-only and old-DB acquisition
PASS. Round-trip is faithful for `LegalDate`, `recorded_at`, and cutoff filtering. `list_condition_fulfillments(known_at=...)` filters SQL on `recorded_at` only; the captured SQL was `SELECT * FROM condition_fulfillments WHERE recorded_at <= ... ORDER BY condition_event_id, recorded_at, fulfillment_id`. The cutoff is inclusive. An old database acquires the table, index, and both append-only triggers; prior rows survive; a second reopen is idempotent. The rollback script removes the table and index. Append-only `UPDATE`/`DELETE` triggers are present in both the migration and `initialize()`.

### Constants and scope
PASS. `_BAD_COMMENCEMENT` still contains `CONDITIONAL`, `CONFLICTING`, and `UNKNOWN_COMMENCEMENT`; no new status or warning class was added. The caller audit pin is `amendments.py:1755` and passes. Tracked source/migration changes are limited to the STEP12 implementation paths; `git diff --check` is silent. `commencement.py` and `tests/test_step12_condition_gate.py` are untracked new files, as expected for this slice.

### Golden fixture
PASS. `tests/test_step08_replay_golden.py` passed (`1 passed, 19 subtests passed`), and the fixture hash is unchanged: `4865a153f4418ea8266bbae60366bb3183e3cade95985d8cae2f32c9b3dab7fb`.

## 3. Mutant (epistemic value)

A copy of `temporal-engine` was made at `/tmp/step12-mutant`. The condition branch in `commencement_gate` was removed:

```bash
rm -rf /tmp/step12-mutant
cp -a /media/shehab/DATA/Temporal/global-law/temporal-engine /tmp/step12-mutant
cd /tmp/step12-mutant
python3 - <<'PY'
p='src/temporal_engine/commencement.py'
s=open(p).read()
start=s.index('        if getattr(ev, "condition", None) and ev.event_id not in verified_ids:')
end=s.index('        # 3. Unknown system time is a gap;', start)
s=s[:start]+s[end:]
open(p,'w').write(s)
PY
PYTHONPATH=src:tests python3 -m pytest -q tests/test_step12_condition_gate.py
```

Result: `10 failed, 10 passed in 0.20s`. The failing tests are the fail-closed guard tests that specifically require the condition branch. This confirms the guard tests have epistemic value.

## 4. Independent probes

Independent synthetic probes were run outside the test suite:
- Gate/engine/replay inside cutoff: `KNOWN_COMMENCED` / `EXACT` / `APPLIED`.
- Gate/engine/replay after cutoff: `CONDITIONAL` / `UNRESOLVED_AMENDMENT` / `UNRESOLVED`.
- No `recorded_at`: `CONDITIONAL`.
- Empty evidence: `CONDITIONAL`; `append_condition_fulfillment` rejects with `ValueError`.
- Unknown `fulfilled_at`: `CONDITIONAL`.
- Unconditioned event with a fulfillment record: ignored; helper set empty.
- Two valid records with different `fulfilled_at`: still resolve to the provisional event date.
- Old DB probe: table, index, and both triggers acquired; prior event row survived; append and second reopen succeeded.
- SQL capture probe: condition cutoff SQL filtered on `recorded_at` only and was inclusive.

## 5. Defect log

No defects found. No source or test file was modified during QA. The only intended deliverable written is this report.

Observation (not a defect): `commencement.py` and `tests/test_step12_condition_gate.py` are untracked new files in the working tree; `git diff --name-only` therefore lists 10 tracked paths. The global-law corpus `unittest` suite was not run; it is outside the decision's §7 validation set and was not needed for this slice.

## 6. Closure recommendation

Recommend closing STEP12-D13 as implemented and verified. All §7 commands pass, the golden fixture and its hash are unchanged, the mutant confirms guard epistemic value, and independent probes confirm inside/after-cutoff behavior at the gate, engine, and replay doors. No commit, stage, push, PR, merge, or tag was performed.
