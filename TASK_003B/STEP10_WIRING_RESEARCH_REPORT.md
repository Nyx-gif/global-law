PROJECT: Temporal Legal Intelligence Engine
AGENT: SubQ Savant (Research — design evidence, STEP10 wiring)
STATUS: Complete — design evidence and full /tmp simulation; no repository code, test, or decision changed
NEED: Director decision on §6 (recommendation: option A) and, if A, authorization for the caller-audit pin integer 1659→1668; the A12-6 pin needs no change under A.

# STEP10_WIRING_RESEARCH_REPORT.md — wiring commencement storage into the engine, selector and replay

## 0. Mandate and method

Design research only, as instructed by STEP09_CLOSURE §"Instinct closure approval
+ wiring conditions" and the STEP10 brief. Everything was simulated in a
throw-away copy of `temporal-engine` under `/tmp/step10`; the repository was not
edited except for this report. Branch: `fix/task-003b-temporal-integrity` @
`3dbc3ebe9e4` with STEP01–09 uncommitted in the working tree.

Baseline re-run in the repository before any simulation:

```
cd global-law/temporal-engine
PYTHONPATH=src python3 -m pytest -q
571 passed, 9236 subtests passed in 3.46s
```

The `/tmp` copy runs `570 passed, 1 skipped, 9236 subtests passed`: the skip is
`test_performance_bounds.py:191` ("TASK_003_A docs not present") because the
sibling `TASK_003_A` directory is outside the copy, exactly as in the STEP09
research. Counts below are quoted from whichever tree produced them.

Evidence scripts (all in `/tmp/step10`, none in the repository):

| script | what it proves |
|---|---|
| `/tmp/step10/sim/oracle.py` | 19 STEP08 scenarios through the three doors, memory objects vs storage round-trip vs storage wiring, byte-for-byte by canonical JSON + SHA-256 |
| `/tmp/step10/sim/properties.py` | order/bucket independence, open-fetch ≡ cutoff-fetch, undated guard pair + mutant, conflict guards, captured SQL, helper AST |
| `/tmp/step10/temporal-engine/tests/test_step10_wiring.py` | the proposed 11-test acceptance file, run green in the simulated tree |

The simulated wiring (only in `/tmp/step10/temporal-engine`) is: helper
`commencement_events_for` in `storage.py`; guard `_require_commencement_sources`
in `temporal.py`; `storage` keyword on `TemporalQueryEngine.__init__` and on
`replay_amendments`; engine fetches per query with the SQL cutoff; replay
fetches open once.

## 1. The three doors today (verified)

### 1.1 Door 1 — `TemporalQueryEngine`

- **Where commencements come from:** the constructor parameter only,
  stored as `self.commencements` (`src/temporal_engine/query.py:91-93`).
- **Where `known_at` is computed:** `query.py:224`, inside `_from_selection`:
  `known_at=ensure_system_time(transaction_time) if transaction_time is not None else None`.
  It is the query's `transaction_time`; `None` means "no system-time filter".
- **Where the gate runs:** `query.py:220-225` calls `commencement_uncertainty(
  provision_id, self.operations, self.commencements, known_at=...)`, and only
  while `uncertainty == EXACT` and a version was selected
  (`query.py:219`). A non-`None` gate verdict becomes
  `UNRESOLVED_AMENDMENT` (and `CONFLICTING_SOURCES` when the gate says
  conflicting).
- The call to `provision_at` on `query.py:99` receives neither operations nor
  commencements; that documented exemption is what A12-6 pins (§3.3).

### 1.2 Door 2 — `version_at` (the selector used directly)

- **Where commencements come from:** the keyword parameter
  `commencements: Sequence[CommencementEvent] = ()`
  (`src/temporal_engine/temporal.py:997`).
- **Where `known_at` is computed:** `temporal.py:1046`
  (`t = ensure_system_time(transaction_time)`), already used for version
  system-time filtering at `temporal.py:1072`; the gate receives that same `t`
  at `temporal.py:1303-1304`.
- **Where the gate runs:** `temporal.py:1302-1307`, again only while
  uncertainty is `EXACT` and a winner exists.
- `provision_at` (`temporal.py:1386`) and the other aliases only forward kwargs;
  there is no wrapper deciding commencements.

### 1.3 Door 3 — `replay_amendments`

- **Where commencements come from:** the keyword parameter
  (`src/temporal_engine/amendments.py:1455`), copied to
  `commem_events = list(commencements)` at `amendments.py:1653`.
- **Where `known_at` is computed:**
  - `_replay_known_at = recorded_sys if _recorded_sys_explicit else None`
    (`amendments.py:1674`) for conflict detection and ordering;
  - per operation, `_operation_known_at(op, _replay_known_at)`
    (`amendments.py:340-351`): the operation's own `recorded_at`, else the
    explicit fallback, else `None`;
  - `_gate_for` (`amendments.py:1702-1708`) caches the gate by
    `(op.target_id, known_at)`;
  - `record_commencement` passes `known_at=recorded_sys if _recorded_sys_explicit else None`
    to `commencement_of` (`amendments.py:1668`);
  - `detect_conflicts` and `operation_partial_order` receive `_replay_known_at`
    but internally re-derive per-operation cutoffs through
    `_operation_known_at` (`amendments.py:1676-1681`, `1712-1726`).

### 1.4 What the gate does with one event (the only semantic filter)

`commencement.py:114-124` for each event:

1. `ev.target_id != target_id` → skip (target scope);
2. `recorded_at is None` → `_consider(None)` → bad `UNKNOWN_COMMENCEMENT`
   (unknown system time is a gap, never "known");
3. `known_at is not None and ensure_utc(recorded_at) > known_at` → skip
   (inclusive cutoff);
4. `unknown_date` → `_consider(None)` → bad;
5. otherwise `legal_date_kind(commencement_date)`: `KNOWN_COMMENCED` joins
   `known_dates`; `CONDITIONAL`/`CONFLICTING`/`UNKNOWN_COMMENCEMENT` set the
   ranked bad status; `NOT_APPLICABLE` is ignored.

Operations (`DELAY_COMMENCEMENT`, `SET_EFFECTIVE_DATE`) are filtered
separately (`commencement.py:125-139`): target, type, `PENDING`, not `INVALID`,
not conflicting, own `recorded_at` against `known_at`, then
`new_effective_date`. The gate returns the max known date if nothing is bad,
and never returns `KNOWN_WITH_UNKNOWN_COMMENCEMENT` (bad dominates). The
analysis function `commencement_of` has its own, deliberately different,
event loop (`amendments.py:1018-1030`): sorted by `event_id`, `None`
recorded_at → missing, cutoff skips the rest; it *can* return
`KNOWN_WITH_UNKNOWN_COMMENCEMENT` when a known date coexists with a missing
source. The wiring passes the same flat sequence to both; it does not choose
between their verdicts.

### 1.5 Where storage must join, and with which `known_at`

| door | known_at at the door | storage fetch | why |
|---|---|---|---|
| engine | `transaction_time` (`query.py:224`) | SQL cutoff, target-scoped | one query, one cutoff; SQL filter is exactly the gate's step 3 |
| selector (direct) | `t` (`temporal.py:1046`) | SQL cutoff, target-scoped | same |
| replay | per operation (§1.3) | open (`known_at=None`), all targets, fetched once | no single cutoff exists; the gate applies each operation's cutoff |

Measured proof that the replay open fetch is semantically safe (properties B):
for three events (known at T1, known at T3, undated) and every cutoff in
`{None, T1, T2, T3, REC}`, `commencement_gate(open, T) == commencement_gate(cutoff_fetch, T)`
and `commencement_of(open, T) == commencement_of(cutoff_fetch, T)`; two of the
five cutoffs actually returned a smaller fetched set, so the check is not
vacuous. The reason is structural: the only rows SQL removes are `recorded_at > T`,
and the gate skips exactly those (`commencement.py:122`) before any use;
undated rows are returned in full by both.

A cache per `(target, known_at)` would require threading storage into
`_gate_for`, `record_commencement`, `detect_conflicts` and
`operation_ordering_date` — four consumers, i.e. a second place deciding which
events exist. The 19 scenarios have at most two distinct
`(target, known_at)` keys per replay (measured), so the cache would save at most
one SQL pair per scenario while adding that surface. Recommendation: open fetch
now; if a large dataset ever makes the open set too big, the single helper
already accepts `known_at`, so a cache can be added inside it without a second
filter path.

## 2. The single helper

### 2.1 Home

| home | lines added | import edges | assessment |
|---|---|---|---|
| `storage.py` (chosen) | +19 (helper only) | query.py imports it lazily in the storage branch; amendments.py imports it at module level | owns `Storage` and `CommencementEventList`; one declaration of the query shape |
| `temporal.py` | +34 (2 protocols + helper) | none (query/amendments already import temporal) | keeps persistence out of the pure core but re-declares the storage method and the two-bucket shape as protocols |
| `amendments.py` | +19 | query.py would need an amendments import (new edge, wrong direction) | rejected |

`storage.py` is recommended: it already owns the two-bucket result type and the
`Storage` protocol, so the helper needs no second declaration. The price is one
local import in the engine (§3.1) and one module import in `amendments.py`.
Measured: `import temporal_engine.query` does **not** import `temporal_engine.storage`
or `sqlite3` with the local import; a module-level import makes both true.

### 2.2 Signature and body (simulated, verbatim)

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
    itself, so swapping the buckets cannot change a verdict.
    """
    events = storage.list_commencement_events(target_id=target_id, known_at=known_at)
    return events.known + events.undated
```

Callers: the engine in storage mode (`_from_selection`), a direct
`version_at` caller (tests/application code), and `replay_amendments` (open).
`known_at=None` fetches open by the STEP09 contract
(`storage.py:513-555`: `known_at=None` returns every known row plus every
undated row).

### 2.3 Order cannot matter (proof)

`properties.py` A: six event sets (two known; known+undated;
known+conditional; known+conflicting; known+unknown_date; mixed), five cutoffs,
**all permutations** of each set. For each permutation and cutoff it compares
`commencement_gate` triples and `commencement_of` status/date. Every set/cutoff
had exactly the two expected distinct results (gate vs analysis), never a third:
no permutation changed a verdict. `known + undated` and `undated + known` are
two of the permutations, so the bucket order is covered. Structurally the gate
only takes `max()` over known dates, a rank over bad statuses and `max()` over
known recorded times, and `commencement_of` sorts the events by `event_id`
first (`amendments.py:1018-1021`).

### 2.4 No semantic logic

`properties.py` G parses the helper's source: two statements (docstring
aside), exactly one call (`list_commencement_events`), and no name from
`{condition, commencement_knowledge, unknown_date, precision, recorded_at}`
outside the parameters. Captured SQL (`properties.py` E) contains only
`recorded_at IS NOT NULL`, `target_id = ?`, `recorded_at <= ?` and the undated
NULL test; no `condition`, knowledge, `unknown_date`, precision, range or JSON
column appears in a list `WHERE`.

## 3. Storage mode, guards and line cost

### 3.1 Engine constructor (simulated, zero lines added above `query.py:99`)

`query.py:91` (same line, extended):

```python
def __init__(self, versions: Sequence[ProvisionVersion] = (), operations: Sequence[AmendmentOperation] = (), evidence: Mapping[str, EvidenceRecord] | None = None, commencements: Sequence[CommencementEvent] = (), *, storage: object | None = None) -> None:
```

`query.py:93` (same line, extended):

```python
_require_operations(operations); _require_commencements(commencements); _require_commencement_sources(storage, commencements); self.operations = tuple(operations); self.commencements = tuple(commencements); self.storage = storage
```

`_from_selection` (below the pin):

```python
known_at = ensure_system_time(transaction_time) if transaction_time is not None else None
if self.storage is not None:
    from .storage import commencement_events_for
    commencements = commencement_events_for(self.storage, provision_id, known_at)
else:
    commencements = self.commencements
_gate_uncertainty = commencement_uncertainty(
    provision_id, self.operations, commencements, known_at=known_at,
)
```

`storage` is keyword-only, so every existing caller keeps working (full suite
green). `compare_versions_at_dates` and `retrieve_bitemporal` inherit the
constructor state with no signature change. The measured cost is the
`object | None` annotation: no type checker runs in this project, and the
alternative `Storage | None` needs a module-level import (+1 line, §3.3) or a
protocol in `temporal.py` (+34 lines, §2.1).

### 3.2 The conflict guard

`_require_commencement_sources(storage, commencements)` lives in
`temporal.py` next to `_require_commencements` (`temporal.py:670-682`). Both
`query.py` and `amendments.py` already import `temporal`, so no new import line
is needed in `query.py` above line 99.

```python
def _require_commencement_sources(storage: object, commencements: object) -> None:
    """Reject two commencement authorities at once. ..."""
    if storage is not None and commencements:
        raise ValueError(
            "storage and commencements are two commencement authorities; pass exactly one. "
            f"Got storage={type(storage).__name__!r} and {len(commencements)} explicit commencement event(s)."
        )
```

Checked at construction (engine) and at replay entry, before any work. Measured
messages:

```
storage and commencements are two commencement authorities; pass exactly one. Got storage='SQLiteStorage' and 1 explicit commencement event(s).
```

Semantics the director should know:

- An **empty** sequence with storage is accepted (`()` is not a second
  authority; it asserts no event context). Python cannot distinguish an explicit
  `commencements=()` from the default without a sentinel; a sentinel would
  change the public default and the existing `_require_commencements`
  contract, so the truthiness check is deliberate.
- `commencements=None` is still rejected first by the pre-existing guard with
  its original message (proved by the existing `test_step04_events_recorded_at`
  A-E10 family and the simulated test).
- `commencements` is documented as a `Sequence`; a bare generator would pass
  the truthiness check and then fail on `len` inside the message. If generators
  must be supported, replace the count with a non-consuming description.

### 3.3 A12-6: what the pin says, and what moving line 99 costs

`tests/test_task003b_temporal_integrity.py:1186-1192` asserts exactly one
exempted selector call and that it reads `query.py:99` with `provision_at`.
The exemption itself is decided by identity in `_scan_selector_calls`
(`test_task003b_temporal_integrity.py:921-923`):

```python
if is_query_py and node.lineno == 99 and selector == "provision_at":
```

The comments state the purpose: "Single documented exception by identity
(section 5.4): query.py:99 provision_at, where the engine applies the predicate
itself" and "so a second exemption cannot appear without failing here
(section 5.4)". The number is an identity anchor for the *only* exemption, not
a claim that line 99 is special; its fragility is the point.

Measured cost of a module-level storage import in `query.py` (+1 line above 99):

```
FAILED tests/test_task003b_temporal_integrity.py::F6Case12AuditV2::test_a12_6_exactly_one_exemption_on_real_tree
FAILED tests/test_task003b_temporal_integrity.py::F6Case12AuditV2::test_a12_7_real_tree_is_green
```

A12-7's message: `query.py:100: call to provision_at without operations=`.
Restoring green requires **two edits inside the existing test code**:
`node.lineno == 99` → `100` and `"query.py:99"` → `"query.py:100"`; after those,
`7 passed, 76 deselected`. Under this project's rule (STEP09 C3: another
existing test break is a stop-and-report, not a licence to edit), that variant
needs explicit director authorization.

Measured variants above line 99: module-level storage import `+1` → pin 100
(two tests fail); readable constructor reflow with the guard and `self.storage`
on their own lines `+2` → pin 101 (two tests fail). The zero-line design in
§3.1 is therefore specifically the in-place form: extend lines 24, 91 and 93
instead of adding lines.

Measured cost of the zero-line design (§3.1): A12-6 and A12-7 pass untouched.

### 3.4 Replay storage parameter and the shared guard

`amendments.py:1455` (same style as the other keyword parameters):

```python
storage: object | None = None,
```

Entry (after the docstring):

```python
_require_commencements(commencements)
_require_commencement_sources(storage, commencements)
```

`amendments.py:1653`:

```python
commem_events = list(commencement_events_for(storage)) if storage is not None else list(commencements)
```

`_require_commencements` is added here too so `commencements=None` keeps the
project-wide message instead of a later `TypeError`. Measured: one open SQL pair
for the whole replay regardless of operation count (`properties.py` F), no
cutoff bound in it, and the per-operation cutoffs are applied by the gate
(§1.5).

### 3.5 Caller-audit pin

`grep -n "res = commencement_of(" src/temporal_engine/amendments.py` moves
**1659 → 1668 (+9)** for the simulated design: +3 import lines, +1 signature,
+2 docstring, +3 guard lines. This is the same integer STEP09 already moved
(1666 → 1659) and the same class of edit its decision authorized ("update only
the integer ... and re-run that file"). The observed value must be recomputed
in the real change; do not trust 1668 from this report.

## 4. Wiring oracle

### 4.1 Minimal FK seeding chain

The repository's storage schema requires, in this order:

1. `jurisdictions` (`jur1`);
2. `sources` (`src`; the STEP08 base versions use `source_id="src"`);
3. `evidence` (`ev`; required by commencement events and operations);
4. `amendment_instruments` (`amd`; required by `amendment_operations.source_amendment_id`);
5. `legal_instruments` (`inst`) then `legal_provisions` (`p1`, `p2`);
6. `append_provision_version` per base version;
7. `append_amendment_operation` per operation;
8. `append_commencement_event` per event.

`commencement_events.source_amendment_id` has no FK (plain `TEXT NOT NULL`), so
events do not need step 4; operations do. `append_commencement_event` computes
the span before writing and raises on a missing evidence row, like
`append_amendment_operation`.

### 4.2 What runs through which door

All 19 scenarios run through all three doors:

- **replay:** `replay_amendments` on memory objects; on storage-read objects
  (versions, operations, events passed explicitly); and on storage wiring
  (`storage=` only). Additionally the **full STEP08 projection**
  (`step08_scenarios.project`, including `order`, `detect_conflicts` and
  `resolver`) is computed through the storage door and compared to
  `tests/fixtures/step08_replay_golden.json` itself.
- **engine:** `TemporalQueryEngine(...).retrieve_provision_as_of(target, legal, txn)`
  over 9 legal dates × 5 transaction times × every target (1–2 per scenario),
  in three variants: memory, storage-read objects, storage wiring.
- **selector:** `version_at(..., identifier=target, operations=..., commencements=...)`
  over the same grid, in three variants: memory; storage-read objects; and
  storage-read objects with `commencement_events_for(storage, target, known_at)`
  (the direct-caller pattern, since `version_at` deliberately gets no storage
  parameter).

### 4.3 Results (byte-for-byte)

Canonical JSON (`sort_keys=True`, tuples as lists) per result, SHA-256 accumulated
for the memory stream and the storage stream per scenario:

```
19 scenarios: replay=19  engine=900  version_at=900
mismatches: 0        memory digest == storage digest for every scenario
full STEP08 projection through the storage door == golden: 19 / 19
```

The 900 engine and 900 selector comparisons are not vacuous (§4.4). The
memory-vs-storage-objects leg isolates the storage round-trip from the wiring;
the storage-wiring leg adds the helper. Both are equal everywhere.

### 4.4 Coverage (why zero mismatches means something)

Over the full grid, per gate: `EXACT 730`, `PARTIALLY_RECONSTRUCTED 80`,
`UNRESOLVED_AMENDMENT 90` (identical for the engine and the selector). Replay
produced 35 applications: `APPLIED 15`, `CONFLICT 14`,
`NOT_APPLIED_UNKNOWN_DATE 3`, `UNRESOLVED 2`, `PENDING 1`, and 4
`KNOWN_COMMENCED` commencement analyses.

### 4.5 Scenarios without events

17 of the 19 carry no commencement events at all; only `conditional_event` and
`conflicting_event` do. For those 17 the storage door returns
`CommencementEventList((), ())`, the helper returns `()`, and
`_require_commencements(())` accepts: an empty dataset is allowed and must mean
"no events", not an error. Their 810 engine/selector comparisons therefore
prove empty-dataset equivalence, not event handling; the event evidence is the
remaining 90 comparisons per gate plus §2.3 and §5.

### 4.6 Limits

- The STEP08 grid is replay-shaped; the engine/selector dates and transaction
  times are chosen by this research (operation dates plus a fixed grid), not by
  the golden.
- `list_amendment_operations` returns a different order than the scenario
  lists; the replay projection still matches byte-for-byte, which is a further
  confirmation of the documented input-order independence.
- Only `SQLiteStorage` is exercised; no production database exists.

## 5. The undated guard pair (condition 3)

Proposed in `tests/test_step10_wiring.py` (new file, §7), class
`UndatedGuardPairTests`, with two commencement events for `p1`: a known event
recorded at T1 and an undated event (recorded_at `None`) with a known date.

### 5.1 (a) and (b)

| observable | (b) known only | (a) known + undated |
|---|---|---|
| engine `QueryResult.uncertainty` | `EXACT` | `UNRESOLVED_AMENDMENT` |
| `version_at` `VersionSelection.uncertainty` | `EXACT` | `UNRESOLVED_AMENDMENT` |
| `commencement_of` status | `KNOWN_COMMENCED` | `KNOWN_WITH_UNKNOWN_COMMENCEMENT` |
| replay application | `APPLIED` | `UNRESOLVED` |
| engine in storage mode (SQL fetch at T2) | `EXACT` | `UNRESOLVED_AMENDMENT` |

The literal `KNOWN_WITH_UNKNOWN_COMMENCEMENT` exists only in the analysis
function `commencement_of`; the gate is fail-closed and reports
`UNKNOWN_COMMENCEMENT`, which the engine/selector map to
`UNRESOLVED_AMENDMENT` (by design, `commencement.py:85-88`). The pair asserts
each door's real observable rather than claiming the analysis enum where it
never appears. The same assertions pass on the storage-read event tuple
(`commencement_events_for(storage)`), which is the wiring under test.

### 5.2 Mutant proof

The mutant is "drop the undated bucket before passing events"
(`storage.list_commencement_events().known` only). Measured: engine `EXACT`,
selector `EXACT`, `commencement_of` `KNOWN_COMMENCED` — i.e. every (a)
assertion fails and collapses to (b). That is the weight the pair carries: if
the helper ever silently returned only the known bucket, (a) goes red, (b)
stays green.

### 5.3 Where they live

One new file, `tests/test_step10_wiring.py`, with three classes:
`StorageAuthorityGuardTests` (guards), `HelperTests` (order, open-vs-cutoff,
SQL pushdown) and `UndatedGuardPairTests` (the pair + mutant). Measured green:
`11 passed` and the full suite `581 passed, 1 skipped, 9236 subtests passed`
in the `/tmp` tree (the repository equivalent would be `582 passed`, arithmetic
from `571 + 11`, not run in the repository).

## 6. Options matrix and recommendation

All sizes measured in `/tmp`; "fractions" = existing tests failing before any
authorized pin update.

| option | files / lines | pins | fractions | risks |
|---|---|---|---|---|
| **A. engine constructor storage + helper in storage.py + replay storage + shared guard** | storage +19, temporal +16, query +6, amendments +9 = **+50** in 4 files; +11 tests | A12 untouched (99); caller pin 1659→1668 (1 integer) | 1 (caller pin only) | local import in the storage branch; `object \| None` annotation; per-query SQL pair; caller owns storage lifetime |
| A′. A with module-level storage import | +51 | A12 99→100 (**2 edits in test code**) | 3 (caller pin + A12-6 + A12-7) | needs explicit authorization for the A12 edits |
| **B. helper only, no engine/replay state** | storage +19 = **+19** in 1 file | none | 0 | not enforced: forgetting storage silently returns `EXACT` (the undated pair's mutant is exactly this state); no conflict guard; each caller chooses the cutoff; replay wiring is convention, not API |
| **C. per-request `retrieve(..., storage=)`** | query +7, temporal +9, storage +19 = **+35** in 3 files | none | 0 | `compare()` has no storage parameter and silently falls back (`query.py:145`); every call site must remember; guard runs per request after selection; replay still needs its own decision |
| **T. helper + protocols in temporal.py** | temporal +50, query +2, amendments +9 = **+61** in 3 files | A12 untouched; caller pin 1659→1668 | 1 (caller pin) | re-declares the storage method and bucket shape as protocols; persistence-shaped types in the pure core; largest diff |

Measured suite states: A `1 failed, 569 passed, 1 skipped` before the pin update →
green after; A′ `2 failed` (A12-6/A12-7) plus the caller pin; B and C green with no
edits; T `1 failed` (caller pin only).

**Recommendation: option A.** It is the smallest diff that actually enforces
the wiring (constructor + replay), it keeps the storage contract in one place,
`compare()` inherits storage, and it leaves the A12-6 identity pin untouched.
The one accepted cost is the caller-audit integer (1659→1668), the same pin
STEP09 already moved on purpose. Option B is the honest fallback if the
director refuses any existing-test edit, but it wires nothing: the proof would
rest entirely on caller discipline. Option C is rejected because `compare()`
would silently ignore storage and the guard would run after selection. Option T
is a valid pin-safe alternative if the local import and `object` annotation are
considered worse than 11 extra lines and a duplicated protocol.

## 7. Proposed acceptance tests (`tests/test_step10_wiring.py`, 11)

1. `test_engine_rejects_storage_and_commencements_together`
2. `test_replay_rejects_storage_and_commencements_together`
3. `test_single_authority_is_accepted`
4. `test_none_is_still_rejected_by_the_existing_guard`
5. `test_order_and_bucket_order_cannot_change_a_verdict`
6. `test_open_fetch_is_equivalent_to_cutoff_fetch`
7. `test_engine_pushes_cutoff_to_sql_without_semantic_filters`
8. `test_b_known_only_is_commenced`
9. `test_a_known_plus_undated_is_mixed`
10. `test_a_via_storage_matches_memory`
11. `test_mutant_known_only_fails_the_a_assertions`

Plus the unchanged STEP08 golden (`test_step08_replay_golden.py`) as the
byte-for-byte replay oracle. Expected repository suite: 582 passed
(571 + 11), 9236 subtests; measured in the `/tmp` tree as
`581 passed, 1 skipped` (environmental skip).

## 8. Residuals and limits (declared)

- The caller-audit pin is fragile by design; it moves with any line above
  `amendments.py:1659`. 1668 is this design's observed value, not a promise.
- The engine's `storage` parameter is annotated `object | None` in the
  simulated design; a precise `Storage` annotation costs either the A12 pin
  (module import) or a duplicated protocol (temporal home).
- The engine fetches per query (two SELECTs) and does not cache; a `compare`
  call fetches twice. No benchmark was run; STEP09 already measured the plans.
- The engine only holds the storage reference; connection lifetime, transaction
  scope and thread safety stay the caller's (a `sqlite3` connection is not
  shareable across threads by default).
- Replay open fetch loads every event into memory. It is proven equivalent,
  not benchmarked; a cache can be added inside the helper later.
- An explicit `commencements=()` beside storage is accepted (no sentinel);
  a bare generator beside storage would fail on `len` inside the guard message.
- `version_at` gets no storage parameter by design; a direct caller that
  forgets the helper is in the same silent state as option B.
- The 19-scenario engine/selector grid uses research-chosen dates and
  transaction times; only the replay projection is golden.
- All evidence is synthetic SQLite under `/tmp`; no real data, no production
  database, no commit/stage/push/PR/merge, `NOT_READY_BLOCKED` and
  `OWNER_GATE` unchanged.

## 9. Reproducing the evidence

```bash
# baseline (repository)
cd global-law/temporal-engine && PYTHONPATH=src python3 -m pytest -q   # 571 passed, 9236 subtests

# simulation tree (copy of the working tree, wiring applied only there)
cd /tmp/step10/temporal-engine && PYTHONPATH=src python3 -m pytest -q  # 581 passed, 1 skipped, 9236 subtests

# byte-for-byte oracle and properties
cd /tmp/step10/sim && python3 oracle.py        # 19/900/900 comparisons, 0 mismatches
cd /tmp/step10/sim && python3 properties.py    # ALL PROPERTIES PASSED

# pin measurements
cd /tmp/step10/variant_pin && PYTHONPATH=src python3 -m pytest -q tests/test_task003b_temporal_integrity.py -k a12
cd /tmp/step10/temporal-engine && grep -n "res = commencement_of(" src/temporal_engine/amendments.py
```
