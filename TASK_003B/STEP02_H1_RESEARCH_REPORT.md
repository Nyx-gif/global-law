PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: SubQ Savant (Research — design evidence, STEP02 H1)
STATUS: تم — evidence collected, options costed, recommendation made; no code, test, or repo state changed
NEED: المدير يقرر تصميم H1 بعد هذا التقرير — لا حاجة لإجراء من المالك

# STEP02_H1_RESEARCH_REPORT.md

Read-only research step. No source, test, or other repository file was modified, and no commit
was made. The only file created is this one. All probes are synthetic scripts under `/tmp`
(`/tmp/probe_h1.py`, `/tmp/probe_h1_gate.py`, `/tmp/probe_h1_bump.py`, `/tmp/probe_h1_record.py`,
`/tmp/probe_h1_cases.py`), importing the existing synthetic helpers from
`temporal-engine/tests/test_task003b_temporal_integrity.py`; none is a repo artifact.

Repo: `/media/shehab/DATA/Temporal/global-law`, branch `fix/task-003b-temporal-integrity`.
Baseline re-run by me before researching:

```
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
Ran 439 tests in 0.999s
OK
```

The working tree at that moment carried uncommitted changes I did not make and did not touch:
`temporal-engine/src/temporal_engine/query.py`, `temporal-engine/src/temporal_engine/temporal.py`,
`temporal-engine/tests/test_task003b_temporal_integrity.py` (`git diff --stat`: +456/−11). The 439
baseline includes them. This report was written beside them.

Inputs read: `TASK_003B/STEP01_DIRECTOR_DECISION.md` §2.2 and §7,
`TASK_003B/STEP01B_DIRECTOR_DECISION.md` §6 and §10, `TASK_003B/STEP01_RESEARCH_REPORT.md` row 5,
`TASK_003B/H1_H10_REMEDIATION_MATRIX.md` H1 row, `TASK_003B/H1_H10_REGRESSION_TEST_REPORT.md`,
`TASK_003B/STEP01_CLOSURE.md`, and the source files cited below.

## 1. Exact code map

Line numbers are the current working tree.

### 1.1 `_commencement_gate` and its inputs

`amendments.py:1214-1279`:

```python
def _commencement_gate(
    target_id: str,
    operations: Sequence[AmendmentOperation],
    commencements: Sequence[CommencementEvent],
    *,
    known_at: datetime | None = None,
) -> tuple[CommencementStatus | None, LegalDate | None, datetime | None]:
```

It returns `(status, date, latest_recorded)`:
- explicit commencement events for the target (`1255-1257`), via `_consider`;
- `DELAY_COMMENCEMENT` / `SET_EFFECTIVE_DATE` operations (`_COMMENCEMENT_TYPES`,
  `amendments.py:156-161`) that are still `PENDING`, valid, and non-conflicting (`1258-1266`);
- with `known_at` set, an operation recorded after it is skipped (`1267-1269`);
- `_legal_date_kind` (`1198-1211`) classifies the date: KNOWN → collect; CONDITIONAL / CONFLICTING /
  UNKNOWN → `bad_status`, ranked conflicting > conditional > unknown (`1244-1253`);
- several known dates → the **latest** is the safe gate (`1276-1278`).

Helpers it needs: `CommencementStatus` (`amendments.py:169-180`), `_COMMENCEMENT_TYPES`
(`156-161`), `_legal_date_kind` (`1198-1211`), and `ensure_system_time` from `temporal.py`
(`1268`). `_legal_date_kind` has four other callers in `commencement_of` (`1330`, `1352`,
`1371`, `1389`), so it cannot be moved privately without re-importing it.

`effective_ops` (the `operations` argument in replay) is built at `amendments.py:1865-1870` from
`apply_corrections`, then deduplicated originals; it is **not** the raw caller list. Commencement
events (`commem_events`) are the `commencements=` parameter of `replay_amendments`
(`1692-1708`), copied at `1896-1897`.

### 1.2 `_gate_for` and its cache

`amendments.py:1935-1944`:

```python
_commencement_gate_cache: dict[tuple[str, str | None], tuple[...]] = {}

def _gate_for(op: AmendmentOperation):
    known_at = _operation_known_at(op, recorded_sys if _recorded_sys_explicit else None)
    cache_key = (op.target_id, known_at.isoformat() if known_at is not None else None)
    if cache_key not in _commencement_gate_cache:
        _commencement_gate_cache[cache_key] = _commencement_gate(
            op.target_id, effective_ops, commem_events, known_at=known_at
        )
    return _commencement_gate_cache[cache_key]
```

`known_at` is **per operation**, from that operation's own `recorded_at` (`_operation_known_at`,
`amendments.py:485-497`), falling back to replay time only when replay got an explicit
`recorded_at`/`transaction_time` (`_recorded_sys_explicit`, `1724-1731`). This is the root cause:
for the text operation recorded T1, the T3 delay is filtered out, so the gate is empty.

`_gate_for` is consumed twice:
- in ordering, `_adjusted_legal_date` (`1946-1970`): only a `KNOWN_COMMENCED` gate date **later
  than** the operation's own effective date moves the text operation (`1959-1969`);
- in the apply loop, `2104-2116`: a non-`KNOWN_COMMENCED` gate blocks the operation and marks the
  target `UNRESOLVED_AMENDMENT` (conflict status `CONFLICTING_SOURCES` when the gate is
  conflicting).

A `CONDITIONAL` gate is therefore neither moved nor (if unseen at the text op's recorded time)
blocked.

### 1.3 The late-delay overlay and the conditional apply

Late-delay overlay, `amendments.py:2227-2353` (main materialisation `2241-2353`):
- `_delay_ops` (`2229-2240`) keeps only commencement ops with a **known** `new_effective_date`,
  `PENDING`, valid, non-conflicting, sorted by recorded time;
- `2245-2246` skips an op not known at `as_of_transaction`;
- it finds the latest original version starting before the delay date (`2257-2277`), refuses when
  the candidate is the first original (`2278-2280`, the delay-at-base-start edge), extends the
  predecessor segment for multi-op delays (`2282-2304`), and appends two `replace(...)` overlays:
  a predecessor segment ending at the delay date and a target starting at it (`2315-2342`),
  stamped `recorded_at = max(delay_recorded, candidate_recorded)` (`2311`).
- It **does not call `_bump`**: probe B below shows `ReplayResult.uncertainty = EXACT` for the
  known late-delay case. So the task statement's "overlay … raises uncertainty" holds for the
  selector's lack of channel, not for the replay aggregate: only the conditional apply raises it.

Conditional apply, `_apply_operation` inside `amendments.py:3497-3511`: when
`new_effective_date` is missing or not known, `3503-3506` pops the applied id, `_bump`s the state
to `UNRESOLVED_AMENDMENT`, and returns `UNRESOLVED` with the literal reason
`"commencement date unknown/conflicting/conditional; commencement not applied"`. The known case
(`3507-3511`) returns `APPLIED` with `resulting_version_id=None`: a commencement op never creates
its own text version.

### 1.4 Where versions are written

- `_close_and_append_version` (`amendments.py:1624-1689`) is the only constructor of replayed
  text versions (`1671-1687`, append at `1687`). It is called through `_close` at eleven sites
  inside `_apply_operation` (`3209`, `3221`, `3334`, `3355`, `3386`, `3422`, `3444`, `3453`,
  `3469`, `3483`, `3494`).
- Overlay versions are appended with `replace(...)`: late-delay overlays at `2344`/`2347`,
  correction overlays at `2778`/`2797`/`2868`.
- Base versions are built at `1586`.

Any per-version field would therefore be set in `_close_and_append_version` and inherited by all
overlays automatically (`dataclasses.replace` copies it), but not retroactively by overlays onto
versions written earlier.

### 1.5 Per-version vs per-provision uncertainty

There is no uncertainty field on any version at any stage:

```
ProvisionVersion fields:
['version_id', 'provision_id', 'original_text', 'normalized_text', 'legal_interval',
 'transaction', 'source_id', 'evidence_ids', 'content_hash', 'correction_of_version_id',
 'unknown_fields', 'variant_kind', 'repealed', 'repeal_text']          # probe /tmp/probe_h1.py
ReplayedProvision fields:
[..., 'uncertainty', 'version_chain']                                  # amendments.py:305-331
```

Uncertainty is a rank on the **provision state** (`_ProvisionState.uncertainty_rank`,
`amendments.py:1548-1575`), bumped by `_bump` (`1613-1617`) into a dynamic `_uncertainty`
attribute read by `_state_uncertainty` (`1620-1621`). `ReplayedProvision.uncertainty` is that
aggregate (`2955`, `2981`), and `ReplayResult.uncertainty` aggregates further (`3038-3046`). The
versions in `version_chain` carry nothing.

**Feasibility verdict for "a field on the version written by replay":** possible to add, but the
replay is a single ordered pass; uncertainty can be bumped *after* a version is written. Probe
`/tmp/probe_h1_bump.py` monkey-patches `_bump` (runtime only, no repo change) and logs the chain
at each bump for the pinned fixture:

```
chain at end: ['base', 'p1@a1']
bump log (status, chain_at_bump, current):
  ('UNRESOLVED_AMENDMENT', ['base', 'p1@a1'], 'p1@a1')
```

The `UNRESOLVED_AMENDMENT` is bumped after `p1@a1` exists. A stamp written inside
`_close_and_append_version` would therefore record `EXACT` for exactly the version that produces
the false EXACT. Only a post-pass rewriting all chain versions could attach the later value.

## 2. Option (b) — recompute at query time

### 2.1 Can `temporal.py` call the gate today?

No. Runtime evidence, clean subprocesses:

```
$ python3 -c "import temporal_engine.temporal; ..."
amendments loaded after temporal import: False
$ python3 -c "import temporal_engine.amendments; ..."
temporal loaded after amendments import: True
```

`amendments.py` imports from `temporal` (`78`), `temporal.py` imports only `domain` (`37`), so
`temporal → amendments` is a cycle. `query.py` imports `temporal` only (`24`), so it can call
anything that lives in `temporal` or below it.

### 2.2 Extraction cost (single implementation, no cycle)

What must move for a shared gate: `_commencement_gate` (66 lines), `_legal_date_kind` (14),
`_COMMENCEMENT_TYPES` (6), and `CommencementStatus` (12) ≈ **98 lines**. `ensure_system_time` is
used only at `1268`; `AmendmentOperation.__post_init__` already enforces UTC-aware
`recorded_at` (`domain.py:583-587`), so a local `ensure_utc` call in the shared module is
behaviour-equivalent for valid operations (exception type differs only for naive input, which
domain already rejects).

| Placement | Import direction | Cost | Verdict |
|---|---|---|---|
| New `commencement.py` (imports `domain` only) | `domain ← commencement ← temporal ← amendments` | 1 new module, ~98 lines moved, 3 files touched, `CommencementStatus` re-exported from `amendments` (no test imports it directly — checked), no behaviour change | Cleanest layering |
| Into `temporal.py` (already imported by `amendments`) | `domain ← temporal ← amendments` | 0 new modules, `temporal.py` grows ~1100→~1200 lines and becomes the home of commencement semantics, `ensure_system_time` already local | Acceptable, less cohesive |
| Into `domain.py` | both already import it | 0 new modules but value-object module grows logic (~100 lines), `CommencementStatus` fits as an enum | Works, weakest cohesion |

Then the selector API: `version_at` already has `operations: Sequence[AmendmentOperation] = ()`
(`temporal.py:893`, after F6). Full parity with the gate also needs
`commencements: Sequence[CommencementEvent] = ()` (additive; all six wrappers forward `**kwargs`,
`1221-1302`; zero call sites pass it). `TemporalQueryEngine` would need a new constructor argument
for commencements if the engine door is fixed too.

### 2.3 Mini reimplementation in `temporal.py` instead

A late-delay-only predicate is ~20-30 lines: filter commencement ops for the target known at
`transaction_time` (or unknown), map their dates to the gate statuses, compare with the winner.
It needs no move and no cycle. But it duplicates the status ranking (`1244-1253`), the input
filters (`1258-1266`), and the latest-date rule (`1276-1278`). Any future change to the replay
gate silently diverges. Instinct's constraint ("الـrecompute لازم ينادي نفس الدالة اللي
الـreplay بيستخدمها") is exactly about this; the honest comparison is: the copy is cheaper today
(0 refactor lines vs ~98 moved) and more expensive on the first gate change.

Even with the shared function, divergence does not vanish: replay passes `effective_ops`
(post correction resolution, `1865-1870`) while the selector would pass the caller's raw
operations, and replay has `commem_events` while the selector defaults to none. The shared
function guarantees the *logic*, not the *inputs*; input parity must be documented.

### 2.4 Predicate variants (what "downgrade" means)

Let `gate = _commencement_gate(target, operations, commencements, known_at=t)` at the winner's
target:

| Variant | Downgrade when | CASE 1 | CASE 3 | CASE 4a | CASE 4b | CASE B |
|---|---|---|---|---|---|---|
| `R-bad` (status only) | gate status ∈ {CONDITIONAL, CONFLICTING, UNKNOWN_COMMENCEMENT} | yes | no (EXACT) | no (EXACT) | yes | no (EXACT) |
| `R-start` | `R-bad` or known date > winner start | yes | no | yes | yes | yes |
| `R-end` | `R-bad` or known date > winner end | yes | no | no | yes | no |
| `R-recorded` | gate latest recorded > winner recorded | yes | no | no | yes | no |

Gate values measured (`/tmp/probe_h1_gate.py`):

```
A pinned known_at=T3  status=CONDITIONAL date=None
A pinned known_at=T1  status=None date=None            <- root cause
B known late T3       status=KNOWN_COMMENCED date=2023-01-01
C delay before text   status=KNOWN_COMMENCED date=2023-01-01
D two delays          status=KNOWN_COMMENCED date=2024-01-01
A without T3 op       status=None date=None
```

CASE B (a known late delay, query before its date) and CASE 4a are structurally identical for
the selector: the winner is a predecessor overlay recorded T3 with start 2020-01-01. No rule
keyed on version fields can downgrade 4a while keeping B EXACT; only R-bad keeps B EXACT and
then 4a stays EXACT too. This is the central semantic choice for the director.

### 2.5 Which door?

The pinned false EXACT is reachable through both doors. Engine probe:

```
engine: EXACT p1@a1 'SYNTHETIC_NOT_REAL_EGYPTIAN_LAW delayed-new' reason= ok
```

`query.py:99` deliberately does not forward operations (D2 §4.3). The F6 pattern is: shared
predicate, called in `version_at` **and** in `_from_selection` after the evidence branches
(`query.py:192-250`, current F6 branch `224-235`). For H1 the engine door needs no API change at
all (it already holds `self.operations`); the direct door does.

## 3. Option (a) — a field on `ProvisionVersion`

### 3.1 Touch points

| Surface | Cost |
|---|---|
| `domain.py:501-519` | +1 field with a default (`UncertaintyStatus = UncertaintyStatus.EXACT` or `str | None = None`). All 23 constructors (3 src, 20 tests) are keyword-style, so a defaulted field is backward compatible |
| `storage.py:150-199` row mapping | +1 line |
| `storage.py:256-299` INSERT | +1 column, +1 placeholder (26 → 27), +1 value |
| `migrations/001_initial.sql:107-134` | +1 column. There is **no** `002` migration: `schema_migrations` holds only version 1 (`001_initial.sql:259`) and `test_storage.py:41` asserts it. The established evolution pattern is the in-place `ALTER TABLE ... ADD COLUMN recorded_at TEXT` at `storage.py:234-248`, which a new column must copy |
| `001_initial.rollback.sql` | no change (it drops whole tables) |
| OpenAPI / API | no change needed: `openapi.json` has no `ProvisionVersion` schema (response `data` is untyped `{}`), and `api.py` only passes versions into `provenance` |
| Equality tests | none assert a literal full object. The only whole-object assertions are replay-determinism `r1.versions == r2.versions` (`test_amendments_golden.py:170`, `test_task003b_temporal_integrity.py:222`); both sides get the same new value, so they stay green |
| New tests | a storage round-trip (precedent: the `recorded_at` round-trip test around `test_task003b_temporal_integrity.py:160-188`) |

Size: 4 source files, ~12 lines, plus one test. No compatibility break; old databases need the ALTER.

### 3.2 What would the value mean in the late-delay path?

- **Write-time stamp:** at `_close_and_append_version` for `p1@a1`, the state is still EXACT
  (probe 1.5). The field records EXACT exactly where the bug is. It cannot record the T3 delay,
  which was unknown when the version was written.
- **Final-state stamp (post-pass):** attaches T3 knowledge to a version recorded T1. The version
  is a single object with one `transaction` interval; the stamp is not transaction-filtered. The
  selector at T2 would then see a downgrade caused by knowledge from T3. Simulated with the
  existing persisted `unknown_fields` channel (`/tmp/probe_h1_record.py`):

```
current @2024-01-01: uncertainty=EXACT version=p1@a1
current @2024-02-01: uncertainty=EXACT version=p1@a1
current @2024-03-01: uncertainty=EXACT version=p1@a1
final-state stamp @2024-01-01: version=p1@a1 unknown_fields=('RECORDED_UNCERTAINTY=UNRESOLVED_AMENDMENT',) uncertainty=EXACT
final-state stamp @2024-02-01: version=p1@a1 unknown_fields=('RECORDED_UNCERTAINTY=UNRESOLVED_AMENDMENT',) uncertainty=EXACT
final-state stamp @2024-03-01: version=p1@a1 unknown_fields=('RECORDED_UNCERTAINTY=UNRESOLVED_AMENDMENT',) uncertainty=EXACT
```

(the selector still says EXACT because it does not read the channel; a real field would be read,
and the T3 value would then appear at T1/T2 as well). This contradicts the C1/C2 stance
("queries at earlier transaction times retain the pre-correction belief", `amendments.py:2355-2362`).

- **Overlay-time stamp:** only the known-delay overlays exist, and none are created in the
  conditional case; the conditional case is the pinned bug.

Conclusion: option (a) alone does not fix CASE 1, and its only value that does (final-state)
leaks across transaction time. It is a genuine audit channel, not a decision channel.

## 4. Option (c) — the split design

### 4.1 Minimal first slice

Decision only, late-commencement path only:
1. Extract the gate to a shared module (single implementation; see 2.2).
2. Add `commencements: Sequence[CommencementEvent] = ()` to `version_at` (optional for slice 1;
   operations-only covers the pinned case).
3. After the F6 guard in `version_at`, apply `R-bad` (or the director's chosen variant):
   downgrade when the gate known at `transaction_time` is CONDITIONAL / CONFLICTING / UNKNOWN.
   `known_at=t` makes it transaction-time correct for free: at T2 the T3 delay is filtered and
   the result stays EXACT.
4. Mirror the call in `_from_selection` after the evidence branches, using `self.operations`.
5. No `ProvisionVersion` change, no storage, no migration.

### 4.2 Is (a) required for correctness?

No. The replay already knows the answer (`ReplayedProvision.uncertainty = UNRESOLVED_AMENDMENT`);
what is missing is a channel from operations to the selector. The decision side closes that with
`operations` (direct door) and `self.operations` (engine door). The record side is an audit
question whose write-time value is provably EXACT and whose final value leaks. It can be decided
later without blocking this fix.

### 4.3 The NO_VERSION / UNVERIFIED_VERSION distinction

No existing enum has those names (`grep` over `*.py`, `*.md`, `*.json`: none). What exists:

| Concept | Existing representation | Evidence |
|---|---|---|
| NO_VERSION | `selection.version is None`, with uncertainty ∈ {MISSING_BASELINE_TEXT, UNKNOWN_EFFECTIVE_DATE, CONFLICTING_SOURCES} | `temporal.py:1010-1041`; probe: `no version in force → version=None uncertainty=UNKNOWN_EFFECTIVE_DATE`; `no versions at all → MISSING_BASELINE_TEXT` |
| UNVERIFIED_VERSION | `selection.version is not None and uncertainty != EXACT`, e.g. `UNRESOLVED_AMENDMENT`, `PARTIALLY_RECONSTRUCTED`, `CONFLICTING_SOURCES`, `INSUFFICIENT_EVIDENCE` | probe: `version=p1@a1 uncertainty=EXACT` (the bug); CASE 5 `version=p1@legacy uncertainty=PARTIALLY_RECONSTRUCTED` |

`VersionSelection.is_exact` / `is_unknown` (`temporal.py:615-621`) are booleans that **collapse**
the two (both are `is_unknown == True`), which is presumably why Instinct asks for a two-valued
enum. So: the pair `(version, uncertainty)` already carries the distinction, but no single field
does. If a dedicated enum is mandated, it is a new public type (e.g.
`version_gap: VersionGap | None` with `NO_VERSION` / `UNVERIFIED_VERSION`, `None` = verified);
serialization is distinct by construction for a `str` enum (`json.dumps(NO_VERSION.value) !=
json.dumps(UNVERIFIED_VERSION.value)`), and that assertion is worth adding because a bool/float
would serialize as `true`/`1`. `UncertaintyStatus` already serializes distinctly (`distinct:
True` over all 7 values). No duplicate enum should be added to `UncertaintyStatus` for this.

## 5. Reproduction and acceptance CASES

Pinned case, literal output (`/tmp/probe_h1.py`, `/tmp/probe_h1_cases.py`; fixture: `base()` from
the test file, `T1=2024-01-01`, `T2=2024-02-01`, `T3=2024-03-01`, text op `a1` effective
2022-01-01 recorded T1, old_text `original`, delay `d1` effective 2022-01-01 recorded T3 with a
CONDITIONAL `new_effective_date`, replay `recorded_at=T3`, query 2023-06-01):

```
replay.uncertainty=UNRESOLVED_AMENDMENT
provision_uncertainty=UNRESOLVED_AMENDMENT
apps={"a1": ["APPLIED", "replace text applied"], "d1": ["UNRESOLVED", "commencement date unknown/conflicting/conditional; commencement not applied"]}
provision_at 2023-06-01 @2024-03-01T00:00:00+00:00: uncertainty=EXACT version=p1@a1 start=2022-01-01 text='SYNTHETIC_NOT_REAL_EGYPTIAN_LAW delayed-new'
chain=[('base', '2020-01-01', '2019-01-01T00:00:00+00:00'), ('p1@a1', '2022-01-01', '2024-01-01T00:00:00+00:00')]
```

Current values for every case (`S = SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`):

| Case | Fixture | Selector today | Required |
|---|---|---|---|
| 1 pinned | `[a1(T1), d1-conditional(T3)]`, query 2023-06-01 @T3, `operations=all` | `EXACT`, `p1@a1`, `S delayed-new` | **not EXACT** |
| 2 no T3 op | same, `operations=[a1]` | `EXACT` | `EXACT` (must stay) |
| 3 delay before text | `a1` recorded T2, `d1` known 2023-01-01 recorded T1, query 2023-06-01 @T3 | `EXACT`, `p1@a1`, start 2023-01-01, `S delayed-new` | `EXACT`, delay applied |
| 4a two known delays | `a1(T2)`, `d-early(T1→2023-01-01)`, `d-late(T3→2024-01-01)`, query 2023-06-01 @T3 | `EXACT`, `p1@d-late-predecessor`, `S original` | "the later one downgrades" — ambiguous, see §2.4 |
| 4b second delay conditional | `a1(T2)`, `d-early(T1→2023-01-01)`, `d-late-conditional(T3)`, query 2023-06-01 @T3 | `EXACT`, `p1@a1`, `S delayed-new` | not EXACT |
| B known late delay | `[a1(T1), d1 known 2023-01-01 (T3)]`, query 2022-06-01 @T3 | `EXACT`, `p1@d1-predecessor`, `S original` | unspecified; conflicts with 4a under `R-start` |
| 5 unknown recorded_at | `[a1(T1), legacy(recorded_at=None)]`, query 2023-06-01 @T3, `operations=all` | `PARTIALLY_RECONSTRUCTED`, `p1@legacy` | `PARTIALLY_RECONSTRUCTED` (must stay, F6 guard) |

Case 1 expected value: if the rule maps gate status the way replay does (`2104-2116`), the natural
values are `UNRESOLVED_AMENDMENT` for CONDITIONAL/UNKNOWN and `UNRESOLVED_AMENDMENT` +
`conflict_status=CONFLICTING_SOURCES` for CONFLICTING. `PARTIALLY_RECONSTRUCTED` is the other
candidate (same as F6, already consumed by callers). `version_at` has never emitted
`UNRESOLVED_AMENDMENT` (`temporal.py`, `query.py`: only citation resolution does), so choosing it
adds a new output value to the selector.

## 6. Final options matrix

| | (a) field on version | (b) recompute at query | (c) split: decision now, record later |
|---|---|---|---|
| Files | `domain.py`, `storage.py`, `001_initial.sql`, `storage.initialize`, tests | `commencement.py` (new) or `temporal.py`, `amendments.py`, `temporal.py`, `query.py`, tests | same as (b) for slice 1; (a) untouched |
| Size | ~12 src lines + 1 test | ~98 moved + ~30 new + tests | ~98 moved + ~30 new + tests |
| Compatibility | none (default field); old DB needs ALTER | none (additive keyword-only); output changes only when `operations` passed | same |
| Fixes CASE 1 | **no** as write-time; yes as final-state but leaks | yes (if operations passed / engine door) | yes |
| Divergence risk | high (stale or leaky stamp) | medium (shared function, different inputs) | medium, same |
| Reversible | drop field, data remains | yes, selector only | yes |

**Recommendation: (c), slice 1 = decision only**, implemented by extracting the gate into a
shared module (one implementation, `R-bad` predicate first), mirrored in `version_at` and
`_from_selection`. It fixes the pinned case on both doors, is transaction-time correct, adds no
model/storage/migration surface, and keeps the record channel open for a later, separately
argued decision.

**Rejected alternative: (a) first (field on `ProvisionVersion`).** Documented reason: the
write-time value is EXACT for the very version that lies (probe 1.5), the final-state value
leaks T3 knowledge into T1/T2 queries (§3.2), and it costs a model field, a storage column, a
schema ALTER and a round-trip test without fixing CASE 1. Rejected for slice 1, not for ever.

**Also rejected for slice 1: a mini gate copy in `temporal.py`** (Instinct's constraint): it
saves the ~98-line move but guarantees divergence on the first change to the replay gate.

**Open for the director, not decided here:** `R-bad` vs `R-start` (§2.4); whether CASE 4a must
downgrade; whether the engine door is in slice 1; and whether a dedicated `NO_VERSION` /
`UNVERIFIED_VERSION` enum is added on top of the existing `(version, uncertainty)` pair (§4.3).

`NOT_READY_BLOCKED` and `OWNER_DATA_AND_EVIDENCE_GATE` are unchanged. Synthetic data only.
