PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: DeepSeek V4.1 Flash (Executive Director, STEP10-D11 — commencement storage wiring)
STATUS: DONE — STEP10-D11 issued. Decision only: no source, test, migration, or commit change; the only file written is this one.
NEED: Ember executes §6 in the order of §6.1 and reports §7; the lead re-runs §7. No owner action; NOT_READY_BLOCKED and OWNER_GATE unchanged.

# STEP10_DIRECTOR_DECISION.md

## 1. DECISION ID

**STEP10-D11 — wire commencement storage into the engine, the selector helper, and replay.**

Question: approve option A as measured — `TemporalQueryEngine` gains constructor
storage state plus a conflict guard against explicit commencements; one
`commencement_events_for` helper in `storage.py` returns known + undated;
`replay_amendments` gains a `storage` parameter with the same shared guard in
`temporal.py`; the A12-6 line-99 pin stays untouched by extending existing
lines in place; the caller-audit pin is recomputed — or amend it to A′ (module
import + two A12 test edits), B (helper only), C (per-request storage), or T
(protocols in `temporal.py`).

**APPROVED — option A as measured, with binding rulings Q1–Q6 below.** No option
is left open. A′ is rejected, and **no authorization is given to edit A12-6 or
A12-7**. B, C and T are rejected for the reasons in the Q1 table. The only
permitted existing-test edit is the caller-audit integer in
`tests/test_step06_caller_audit.py`.

## 2. STATUS

**Approved, unconditional for implementation.** Nothing is implemented: this
file is the only change. Evidence is
`TASK_003B/STEP10_WIRING_RESEARCH_REPORT.md` plus the lead's package. The
repository was read only to pin the current working-tree anchors this decision
names (`query.py:24/91/93/99`, `temporal.py:670-682`, `amendments.py:1455/1653/1659`,
`storage.py:513-555`, the A12-6/A12-7 pin lines, and the caller-audit pin); the
current caller-audit pin was observed as **1659**. I did not re-run the suite or
the `/tmp` simulation and did not re-measure any variant. The working tree
remains at HEAD `3dbc3ebe9e4` with STEP01–09 uncommitted; this decision does not
reopen D2–D10 and does not change the gate, `NOT_READY_BLOCKED` or `OWNER_GATE`.

## 3. DECISION

### Q1 — Variant: A adopted; exact signatures and code

| option | verdict | reason |
|---|---|---|
| **A. constructor storage + helper in `storage.py` + replay storage + shared guard** | **ADOPTED** | smallest diff that actually enforces the wiring at both entry points; `compare()` inherits storage; A12-6 untouched; one helper; one accepted pin integer |
| A′. A with a module-level `storage` import in `query.py` | REJECTED | adds a line above `query.py:99`, breaks A12-6/A12-7 and requires editing two existing tests for an import; also makes every `import temporal_engine.query` import `sqlite3` |
| B. helper only | REJECTED | wires nothing: forgetting storage returns silent `EXACT` — exactly the mutant state; no guard; replay wiring becomes convention only |
| C. per-request `retrieve(..., storage=)` | REJECTED | `compare()` has no storage parameter and silently drops it; guard would run after selection; each call site must remember |
| T. helper + protocols in `temporal.py` | REJECTED | duplicates the storage method and bucket shape as protocols, +61 lines, persistence-shaped types in the pure core; no pin benefit over A |

#### Q1.1 Helper — `storage.py`

Add at module level, immediately after the `Storage` protocol (after current
line 65) and before `_redact_details`:

```python
def commencement_events_for(
    storage: Storage,
    target_id: str | None = None,
    known_at: datetime | None = None,
) -> tuple[CommencementEvent, ...]:
    """Both storage buckets as one deterministic sequence: ``known`` then ``undated``.

    This is the only place callers turn the two-bucket storage result into the
    flat sequence the commencement gate takes, so nobody repeats the
    "known + undated at the cutoff" step.  ``known_at`` is pushed into SQL
    (indexed, inclusive) rather than filtered here; ``None`` fetches open.
    Order carries no meaning: the gate takes the max over known dates and a
    rank over bad statuses, and ``commencement_of`` sorts by ``event_id``
    itself, so swapping the buckets cannot change a verdict.  This helper adds
    no semantics; the gate remains the only meaning-maker.
    """
    events = storage.list_commencement_events(target_id=target_id, known_at=known_at)
    return events.known + events.undated
```

Name, home, signature and body are binding. `Storage`, `CommencementEvent` and
`CommencementEventList` are already available in `storage.py`; no import change
is needed there.

#### Q1.2 Guard — `temporal.py`

Add immediately after `_require_commencements` (after current line 676), before
`_legacy_operation_precedes`:

```python
def _require_commencement_sources(storage: object, commencements: object) -> None:
    """Reject two commencement authorities at once.

    ``storage`` and an explicit non-empty ``commencements`` sequence are
    alternative sources of commencement events.  Merging them would invent a
    knowledge set no caller held; letting one silently win would ignore the
    other.  A deliberate overlay is a named future mode, not default behaviour.
    """
    if storage is not None and commencements:
        raise ValueError(
            "storage and commencements are two commencement authorities; pass exactly one. "
            f"Got storage={type(storage).__name__!r} and {len(commencements)} explicit commencement event(s)."
        )
```

The message must name both parties; the exact template above is binding. The
guard is shared by the engine constructor and replay entry (Q2).

#### Q1.3 Engine — `query.py`

The three edits above line 99 are **in-place line extensions**, not new lines:

Current line 24, extended (add `_require_commencement_sources` to the existing
temporal import; this is the complete line after the edit):

```python
from .temporal import VersionSelection, _legacy_operation_precedes, _require_operations, compare_versions, is_known, provision_at, commencement_uncertainty, ensure_system_time, _require_commencements, _require_commencement_sources
```

Current line 91, extended (complete line after the edit):

```python
    def __init__(self, versions: Sequence[ProvisionVersion] = (), operations: Sequence[AmendmentOperation] = (), evidence: Mapping[str, EvidenceRecord] | None = None, commencements: Sequence[CommencementEvent] = (), *, storage: object | None = None) -> None:
```

Current line 92 stays `self.versions = tuple(versions)`.

Current line 93, extended (complete line after the edit):

```python
        _require_operations(operations); _require_commencements(commencements); _require_commencement_sources(storage, commencements); self.operations = tuple(operations); self.commencements = tuple(commencements); self.storage = storage
```

In `_from_selection` (below the pin), replace the existing gate block
(current lines 219–225) with:

```python
        if version is not None and uncertainty == UncertaintyStatus.EXACT:
            known_at = ensure_system_time(transaction_time) if transaction_time is not None else None
            if self.storage is not None:
                from .storage import commencement_events_for
                commencements = commencement_events_for(self.storage, provision_id, known_at)
            else:
                commencements = self.commencements
            _gate_uncertainty = commencement_uncertainty(
                provision_id,
                self.operations,
                commencements,
                known_at=known_at,
            )
```

`storage` is keyword-only, the last parameter, typed `object | None`, default
`None`. The annotation is deliberate: a precise `Storage` annotation costs
either the A12 pin (module import) or a duplicated protocol (T). The local
import lives in the storage branch, below line 99, and is the approved form;
`query.py` must not gain a module-level `storage` import in this slice.

`retrieve_bitemporal`, `compare_versions_at_dates` and `compare` keep their
signatures and inherit `self.storage` through `retrieve_provision_as_of`.

#### Q1.4 Replay — `amendments.py`

Imports: add `commencement_events_for` to the existing module-level imports and
the two guard names to the existing temporal import block (three new import
lines total; no other new import surface):

```python
from .security import Approval, ApprovalRequiredError
from .storage import commencement_events_for
from .temporal import (
    MIN_TRANSACTION_TIME,
    REPLAY_EPOCH,
    _op_evidence,
    _operation_dedup_key,
    _operation_recorded_at,
    _require_commencement_sources,
    _require_commencements,
    effective_order_date,
    ensure_system_time,
    is_known,
    known_date,
    normalize_text,
    not_applicable_date,
    operation_sort_key,
    unknown_date,
)
```

Signature — add after `commencements` (current line 1455), inside the existing
keyword-only block:

```python
    commencements: Sequence[CommencementEvent] = (),
    storage: object | None = None,
```

Docstring — add these two lines before the closing `"""`:

```
    ``storage`` supplies commencement events instead of ``commencements``; both
    at once is rejected, and the gate applies each operation's own cutoff.
```

Entry — immediately after the docstring and before the explicit-system-time
block:

```python
    _require_commencements(commencements)
    _require_commencement_sources(storage, commencements)
```

Commencement-derived state — replace current line 1653 with:

```python
    commem_events = list(commencement_events_for(storage)) if storage is not None else list(commencements)
```

That is the single open fetch for the whole replay (Q3). The guard runs before
any work, so a conflict cannot half-run a replay.

#### Q1.5 Selector — `temporal.py`

`version_at` gets **no** `storage` parameter and no wrapper. A direct caller
uses the helper with the same `known_at` it passes to `version_at`:

```python
known_at = ensure_system_time(transaction_time)  # or None, if no cutoff
events = commencement_events_for(storage, target_id, known_at)
selection = version_at(
    versions,
    legal_date,
    transaction_time,
    identifier=target_id,
    operations=operations,
    commencements=events,
)
```

The selector signature and its gate call are otherwise unchanged; only the new
`_require_commencement_sources` function is added to `temporal.py`. There is no
second door for "known + undated at cutoff".

### Q2 — Guards: home, message, placement, `None`/`()` semantics

- **Home/name:** `_require_commencement_sources` in `temporal.py`, next to
  `_require_commencements`. One definition, two call sites.
- **Message:** the exact template in Q1.2; it contains the words `storage` and
  `commencements`, the storage type name, and the explicit event count, so an
  operator can tell which two sources collided.
- **Checked where:** engine at construction (`__init__`, line 93, before
  operations/commencements/storage are stored) and replay at entry (after the
  docstring, before explicit system time or any replay work).
- **Order:** `_require_commencements(commencements)` runs first, then
  `_require_commencement_sources(storage, commencements)`. A `None` sequence is
  therefore still rejected by the pre-existing guard with its original message
  (`commencements=()` is the documented empty form); test 4 pins this on the
  engine. Replay gets the same `_require_commencements` call so `None` raises
  the project-wide message instead of a later `TypeError`.
- **`()` with storage:** accepted. An empty sequence is not a second authority;
  Python cannot distinguish an explicit `commencements=()` from the default
  without a sentinel, and a sentinel would change the public default and the
  existing guard contract. The truthiness check is deliberate and binding.
- **`storage=None`:** every current caller is unchanged; the engine keeps
  `self.commencements` and replay keeps the explicit sequence.
- **Contract:** `commencements` is a `Sequence`; a generator is out of contract
  (the guard's `len` would raise inside the message). Do not add generator
  support in this slice.

### Q3 — Fetch semantics per door

| door | fetch point | `known_at` | scope | cache |
|---|---|---|---|---|
| engine | per gated query in `_from_selection` | `transaction_time`; `None` = open | `provision_id` as `target_id` | none |
| selector (direct) | caller-invoked helper | the same `t` the selector uses (`temporal.py:1046`) | caller's `target_id` | none |
| replay | once at `commem_events` | open (`known_at=None`) | all targets | none |

- **Engine:** compute `known_at` once from `transaction_time`; pass the same
  value to the SQL fetch and the gate. SQL applies the inclusive cutoff and
  target filter; `transaction_time=None` fetches open. The fetch only runs when
  the gate can run (`version is not None` and `uncertainty == EXACT`).
- **Selector:** no `version_at` signature change, no storage parameter, no
  wrapper. Direct callers must use `commencement_events_for(storage, target,
  known_at)`; the helper's contract is that the undated bucket is always
  included.
- **Replay:** one open fetch for the whole replay, then the gate applies each
  operation's own `known_at` through `_gate_for`/`_operation_known_at`; the
  analysis function `commencement_of` applies its own cutoff. The
  per-`(target, known_at)` cache is **rejected**: it would require threading
  storage into four consumers (`_gate_for`, `record_commencement`,
  `detect_conflicts`, `operation_ordering_date`) and saves at most one SQL pair
  across the 19 scenarios. No cache is added; the helper already accepts
  `known_at`, so a future cache can live inside it without a second filter path.
- **Undated:** always included by the helper; SQL never applies a cutoff to the
  undated bucket. The gate turns unknown system time into a bad status; it is a
  gap, not "known before T".
- **Future known rows:** excluded in SQL for the engine and selector; returned
  by the replay open fetch and skipped by the gate before any use. This is the
  measured equivalence: at every cutoff, the open set and the cutoff set produce
  identical gate/analysis results (two of five cutoffs actually returned a
  smaller set, so the check is not vacuous).
- **`compare()`:** inherits storage from the constructor; it calls two
  retrievals and therefore issues two SQL pairs. Accepted, not cached.

### Q4 — Line discipline and pin recomputation

- **`query.py`:** extend current lines 24, 91 and 93 in place; add no line above
  line 99. The `_from_selection` changes start at line 219, below the pin.
  Line 99 must remain:
  `selection = provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time)`
  with `provision_at` the only exempted selector call.
- **A12-6/A12-7:** `tests/test_task003b_temporal_integrity.py` keeps
  `node.lineno == 99` and `"query.py:99"` unedited. Any new line above 99 moves
  the exemption to 100/101 and breaks both; that is the A′ failure mode and is
  not authorized. Verify with
  `PYTHONPATH=src python3 -m pytest -q tests/test_task003b_temporal_integrity.py -k a12`
  (expected `7 passed, 76 deselected`).
- **Caller-audit pin:** `tests/test_step06_caller_audit.py:31` currently holds
  **1659** (observed in this working tree). The replay edits add +3 import
  lines, +1 signature line, +2 docstring lines and +3 entry-guard lines, so the
  expected new value is **1668**. Recompute in the same change with:

  ```bash
  grep -n "res = commencement_of(" src/temporal_engine/amendments.py
  ```

  Write the observed integer, not 1668 from this document. Update only the
  integer; the test's synthetic `amendments.py:99` self-check is untouched.
- **Other line-pinned tests:** none are expected to move under A. Named at-risk
  pins are A12-6/A12-7 (must stay green unedited) and the caller-audit integer
  (the one authorized edit). `tests/test_step08_module_boundaries.py` is
  expected to stay green: adding a module-level helper to `storage.py` or
  `temporal.py` is not an `amendments` module-level def/assignment, and an
  import in `amendments.py` is not an orphan. Any other existing test failure
  stops the slice and is reported; it is not a licence to edit that test.

### Q5 — Acceptance tests, counts, seeding, mutant

New file only: `tests/test_step10_wiring.py`, exactly these 11 tests:

1. `test_engine_rejects_storage_and_commencements_together` — `ValueError` at
   construction; message contains both `storage` and `commencements`.
2. `test_replay_rejects_storage_and_commencements_together` — `ValueError` at
   replay entry; message contains both.
3. `test_single_authority_is_accepted` — engine storage-only, engine
   commencements-only, engine storage + `commencements=()`, replay storage-only,
   replay commencements-only.
4. `test_none_is_still_rejected_by_the_existing_guard` — `commencements=None`
   raises the pre-existing message with `None` and `commencements=()`.
5. `test_order_and_bucket_order_cannot_change_a_verdict` — three events, five
   cutoffs, all permutations; exactly two distinct results (gate vs analysis),
   never a third.
6. `test_open_fetch_is_equivalent_to_cutoff_fetch` — gate and analysis equal for
   open vs cutoff at every cutoff in `{None, T1, T2, T3, REC}`; at least two
   cutoffs return a smaller fetched set.
7. `test_engine_pushes_cutoff_to_sql_without_semantic_filters` — capture the
   actual SQL: exactly two `commencement_events` SELECTs, one with
   `recorded_at <= '<T2>'`, target `p1`, and no `condition`,
   `commencement_knowledge`, `unknown_date`, `precision_kind`,
   `commencement_lower`, `commencement_upper` or `commencement_date_json`.
8. `test_b_known_only_is_commenced` — engine `EXACT`, selector `EXACT`,
   analysis `KNOWN_COMMENCED`, replay application `APPLIED`.
9. `test_a_known_plus_undated_is_mixed` — engine/selector
   `UNRESOLVED_AMENDMENT`, analysis `KNOWN_WITH_UNKNOWN_COMMENCEMENT`, replay
   application `UNRESOLVED`.
10. `test_a_via_storage_matches_memory` — `commencement_events_for(storage)`
    returns both events; engine, selector and analysis match the memory (a)
    case; the storage-wired engine also reports `UNRESOLVED_AMENDMENT`.
11. `test_mutant_known_only_fails_the_a_assertions` — substitute the known bucket
    (`storage.list_commencement_events().known`) in the test only; engine
    `EXACT`, selector `EXACT`, analysis `KNOWN_COMMENCED`.
    This is an in-test substitution/monkeypatch, not a production change and not
    a second helper.

Seeding: use the STEP09 `_seed_chain` pattern for the three parent rows that
have no append API (`jurisdictions`, `sources`, `evidence`) through the storage
connection; seed every provision version, amendment operation and commencement
event only through `append_provision_version`, `append_amendment_operation` and
`append_commencement_event`. Do not raw-`INSERT` into those append-only tables.
The tests are synthetic SQLite only.

Counts: repository baseline is `571 passed, 9236 subtests`; adding 11 tests is
**582 passed, 9236 subtests** expected. The `/tmp` equivalent was `581 passed,
1 skipped` (environmental skip). If new subtests are introduced, report them;
do not pin a changed subtest count. The existing STEP08 golden test
(`tests/test_step08_replay_golden.py`) must stay unchanged and green; the
19-scenario storage-wired replay oracle is validated separately in §7.5.

### Q6 — Scope, untouched files, residuals

Files changed:

| file | change |
|---|---|
| `src/temporal_engine/storage.py` | helper `commencement_events_for` only |
| `src/temporal_engine/temporal.py` | guard `_require_commencement_sources` only |
| `src/temporal_engine/query.py` | constructor storage state + guard + per-query fetch; lines 24/91/93 extended in place |
| `src/temporal_engine/amendments.py` | replay `storage` parameter, two docstring lines, entry guard, one open fetch |
| `tests/test_step06_caller_audit.py` | the single caller-audit integer only |
| `tests/test_step10_wiring.py` | the 11 tests (new) |

Untouched by STEP10, with before/after SHA-256 proof on the working-tree
content (not against HEAD, because STEP01–09 already modified some of these):
`src/temporal_engine/commencement.py`, `src/temporal_engine/domain.py`,
`migrations/001_initial.sql`, `migrations/001_initial.rollback.sql`,
`tests/test_step08_replay_golden.py`, `tests/fixtures/step08_replay_golden.json`.
The gate stays the sole meaning-maker; the helper and wiring add no semantic
logic. `query.py`, `temporal.py`, `storage.py` and `amendments.py` already
carry STEP01–09 changes; `tests/test_step06_caller_audit.py` is untracked and
carries its STEP06/STEP09 pin history. STEP10 is additive on top and must not
rewrite them.

Residuals, declared:

- The caller owns the storage object's lifetime, connection scope and thread
  safety (a `sqlite3` connection is not shareable across threads by default);
  the engine only holds the reference.
- The engine fetches per query (two SELECTs) and does not cache; `compare()`
  fetches twice. Plans were measured in STEP09, not benchmarked here.
- Replay loads every event in one open fetch. It is proven equivalent to a
  cutoff fetch at every cutoff, but not benchmarked; a cache can later live
  inside the helper.
- `storage: object | None` is a loose annotation; the project runs no type
  checker. A precise annotation costs A′ or T and is not adopted.
- A direct `version_at` caller that forgets the helper is in the silent
  option-B state. `version_at` stays pure; the helper is the documented path
  and test 10 pins its use for the storage case.
- `commencements=()` beside storage is accepted; a generator is out of contract.
- A storage + explicit overlay is not built. Combining the two authorities is
  an error in this slice; a future overlay must be a named mode, not a silent
  merge or a precedence rule.
- The caller-audit pin remains fragile by design and moves with any line above
  the `commencement_of` call; recompute, do not trust 1668.
- A12-6's line-99 identity pin remains fragile by design; any future line above
  `query.py:99` breaks it, which is the purpose of the pin.
- All evidence is synthetic SQLite under `/tmp`; no real data, no production
  database. `NOT_READY_BLOCKED` and `OWNER_GATE` are unchanged.

## 4. RATIONALE

A is the smallest shape that actually enforces the contract. The engine's
constructor state makes storage a first-class authority; replay's parameter
makes the same authority explicit at the second entry point; the helper is the
one place that turns the two buckets into the flat sequence the gate expects;
the shared guard prevents a merge that would invent a knowledge set nobody
held. `compare()` and `compare_versions_at_dates` inherit storage through the
same `_from_selection` path, so the C defect (silent drop) cannot occur.

The guard is load-bearing, not decorative: storage precedence would silently
ignore an explicit parameter, and merging would fabricate context. The error
names both sources, and `()` is deliberately not a second authority. The
undated bucket is the difference between "nothing happened" and "something
happened at an unknown time"; the pair in tests 8/9 and the mutant in test 11
prove that dropping it manufactures `EXACT` at every door.

The replay open fetch is structurally safe, not merely tested: SQL removes
exactly rows with `recorded_at > T`, and the gate's first use skips exactly
those rows; undated rows are returned in full by both paths. The 19-scenario
simulation measured zero mismatches at every cutoff and matched the STEP08
golden 19/19 through the storage door. The per-`(target, known_at)` cache was
rejected because it would create a second place deciding which events exist for
at most one saved SQL pair.

The wiring adds no semantic logic: the helper has two statements and one call,
and the SQL filters only target and recorded time. The gate remains the only
place deciding an event's meaning at `T`. A′ was rejected because the A12
identity pin is intentionally fragile and editing two existing tests for an
import is a larger, less honest change than a local import below line 99. B
wires nothing, C drops storage in `compare()`, and T duplicates the storage
contract. The one accepted cost is the caller-audit integer, the same class of
pin movement STEP09 already authorized.

## 5. RISKS

- **Connection lifetime.** The engine holds a reference; the caller must keep
  the connection open and not share it across threads. A closed connection
  surfaces as a storage error at query time, not at construction.
- **Per-query SQL cost.** Every gated engine query issues a known + undated SQL
  pair; `compare()` issues four SELECTs across two retrievals. No cache, no
  benchmark. Accepted for explicit knowledge semantics.
- **Open replay fetch.** Replay loads all commencement events once. It is proven
  equivalent to a cutoff fetch, but a very large event table will be loaded
  whole; a future cache must live inside the helper and preserve the same
  cutoff semantics.
- **Loose annotation.** `object | None` will not catch a wrong storage object
  until the helper calls `list_commencement_events`; the project has no type
  checker. The protocol remains the real contract.
- **Selector discipline.** `version_at` cannot enforce the helper; a direct
  caller can still pass only the known bucket and get a silent `EXACT`. This is
  the option-B hole for the selector door, deliberately left because a wrapper
  or storage parameter would either duplicate the door or move the pin.
- **Empty sequence ambiguity.** `commencements=()` beside storage is accepted;
  there is no sentinel, so an explicit empty context and the default are
  indistinguishable by design.
- **Generator misuse.** A generator is not a `Sequence`; the guard's `len` can
  raise inside the error message. Declared and out of contract.
- **Pin fragility.** The caller-audit integer moves with line changes above
  `amendments.py:1659`. The A12-6 line-99 pin moves with any line added above
  `query.py:99`; this slice adds none.
- **Synthetic only.** All evidence is `/tmp` SQLite; no real data and no
  production database. No owner-gate movement.

## 6. EXECUTION CONDITIONS

### 6.1 Order

1. **Baseline before edits.** From `global-law/temporal-engine`, run
   `PYTHONPATH=src python3 -m pytest -q`; record `571 passed, 9236 subtests`.
   Record `sha256sum` of the untouched files listed in Q6 and
   `git diff --name-only` as the STEP01–09 baseline.
2. `storage.py`: add `commencement_events_for` after the `Storage` protocol.
3. `temporal.py`: add `_require_commencement_sources` after
   `_require_commencements`.
4. `query.py`: extend lines 24, 91 and 93 in place; replace the gate block in
   `_from_selection`. Immediately confirm
   `grep -n "selection = provision_at" src/temporal_engine/query.py` still
   prints `99`.
5. `amendments.py`: add the three import lines, the `storage` signature line,
   the two docstring lines, the two entry guards and the `commem_events` line.
6. **Same change:** run
   `grep -n "res = commencement_of(" src/temporal_engine/amendments.py`, then
   write the observed integer into `tests/test_step06_caller_audit.py`. Do not
   touch any other existing test.
7. Add `tests/test_step10_wiring.py` with the 11 tests in §Q5.
8. Run §7 in full; record actual output, not "the command returned".

No source edit is made until the baseline of step 1 is recorded. The order
matters because the caller-audit test is expected to fail between steps 5 and 6;
that failure is the pin being live, not a bug.

### 6.2 Pin procedure

```bash
grep -n "res = commencement_of(" src/temporal_engine/amendments.py
# expected: 1668 for this design; the observed line wins
```

Update only the integer in `tests/test_step06_caller_audit.py` (current 1659).
Expected delta is +9: +3 imports, +1 signature, +2 docstring, +3 entry guards.
If the observed delta differs, report it; do not "correct" the source to reach
1668.

### 6.3 A12-6 preservation

Do not add any line above `query.py:99`. In particular, do not add a
module-level `from .storage import ...`. The local import inside
`_from_selection` is binding. After the edit:

```bash
grep -n "selection = provision_at" src/temporal_engine/query.py   # 99
PYTHONPATH=src python3 -m pytest -q tests/test_task003b_temporal_integrity.py -k a12
# 7 passed, 76 deselected
```

If either check disagrees, stop and report; do not edit A12-6/A12-7.

### 6.4 Test seeding

Use the existing STEP09 `_seed_chain` pattern for `jurisdictions`, `sources` and
`evidence` (no append API exists for those parent rows), then the three storage
append methods for versions, operations and commencement events. The mutant is
an in-test substitution of the known bucket; no production branch or flag is
added for it.

## 7. VALIDATION

Run from `global-law/temporal-engine`; record actual output for each.

### 7.1 Baseline and final suite

```bash
PYTHONPATH=src python3 -m pytest -q
```

Before: `571 passed, 9236 subtests passed`. After: `582 passed, 9236 subtests
passed` expected. Any other count is a failure to investigate, not a new
expectation.

### 7.2 New wiring tests

```bash
PYTHONPATH=src python3 -m pytest -q tests/test_step10_wiring.py
# 11 passed
```

### 7.3 Pin and A12

```bash
grep -n "res = commencement_of(" src/temporal_engine/amendments.py
PYTHONPATH=src python3 -m pytest -q tests/test_step06_caller_audit.py
PYTHONPATH=src python3 -m pytest -q tests/test_task003b_temporal_integrity.py -k a12
# caller audit: pass after the integer update
# A12: 7 passed, 76 deselected, with the test file unedited
grep -n "selection = provision_at" src/temporal_engine/query.py   # 99
```

### 7.4 Golden and boundaries

```bash
PYTHONPATH=src python3 -m pytest -q \
  tests/test_step08_replay_golden.py \
  tests/test_step08_module_boundaries.py
# pass; the golden fixture is byte-identical
```

### 7.5 Replay oracle (19 scenarios, three doors)

Re-run the research oracle against the real working tree (adapt only the import
paths; the `/tmp` copy must not be used as the oracle for the repository). The
required result:

- replay: 19 scenarios, storage-wired projection compared byte-for-byte to
  `tests/fixtures/step08_replay_golden.json`, 19/19;
- engine: 900 comparisons, memory vs storage wiring, zero mismatches;
- selector: 900 comparisons, memory vs storage-read objects with
  `commencement_events_for`, zero mismatches;
- per-scenario canonical JSON and SHA-256 digests recorded; the memory digest
  equals the storage digest for every scenario.

This is a validation run, not a committed test; the suite count stays 582.

### 7.6 Hash and diff proof

```bash
sha256sum src/temporal_engine/commencement.py src/temporal_engine/domain.py \
  migrations/001_initial.sql migrations/001_initial.rollback.sql \
  tests/test_step08_replay_golden.py tests/fixtures/step08_replay_golden.json
git diff --check
git diff --name-only
git status --short
```

Expected: the six hashes are identical before and after STEP10 (they already
carry their STEP01–09 working-tree state); the tracked diff adds the four
production files, while `git status` additionally shows the new test file and
the updated untracked caller-audit file; `git diff --check` is silent. No
commit, stage, push, PR, merge or tag.

## 8. HUMAN APPROVAL

None required for this decision or for implementing it: it is an internal
wiring slice on synthetic data, with `NOT_READY_BLOCKED` and `OWNER_GATE`
unchanged and D2–D10 standing. The slice stays uncommitted, exactly like
STEP01–09. **This decision authorizes no commit, stage, push, PR, merge or tag.**
The only authorized existing-test edit is the caller-audit integer; A12-6 and
A12-7 are not authorized for editing. Whoever commits later needs a separate
authorization, and the intended shape is one reviewable change for the wiring,
the pin update and the tests together.
