PROJECT: Temporal Legal Intelligence Engine
AGENT: SubQ Savant (Research — design evidence, STEP07 H2)
STATUS: RESEARCH COMPLETE — no repository change; all simulation in /tmp copies
NEED: Nothing from the owner. Director: choose the H2 shape (§9; recommended option A).

# STEP07 H2 research: public ordering / conflict API on the adjusted legal date

Research only. No decision is made here, no repository code or test was edited,
and no commit/push/PR was produced. Every measurement below comes from full
copies of `temporal-engine` under `/tmp/h2sim` (`orig` = pristine, `work` =
simulation, `optb`/`optb2` = option-B variants).

## 0. Question

The public ordering and conflict surface still uses the nominal
`effective_date`, while replay already orders by the adjusted legal-effect date:

- `effective_order_date` (`amendments.py:367`) always returns
  `op.effective_date`, and its docstring states that a `RETROACTIVE_EFFECT`
  op still orders by its own date.
- `order_operations` (`amendments.py:406`) is a total deterministic sort by
  `operation_sort_key` (`:385`), unknown dates last.
- `detect_conflicts` (`amendments.py:1024`) groups by
  `(target, nominal ordinal, legal_order)` and adds the H6 baseline rule.
- Only inside `replay_amendments` do `_adjusted_legal_date` (`:1907` region)
  and `_adjusted_sort_key` (`:1933`) exist, in a closure with a gate cache.

Instinct's binding constraints (Telegram, 09:50 AM) are used as the acceptance
frame: (1) overlapping means unorderable and the first-of-range anchor is
rejected; (2) the public function returns a `PartialOrder` with
`ordered`/`unorderable(cause)` and an explicit `total(strategy=...)`, one engine
with one parameter selecting the operation's date; (3) conflict is a property
of the modified slot, not the date, and the test is "same slot and order does
not decide", with ambiguous when the order is exactly the same;
(4) unorderable is a visible state with a named cause, not "last in the list".

## 1. Method and baseline

- Repository: `global-law`, branch `fix/task-003b-temporal-integrity`,
  uncommitted STEP01–06 work present. Only one new file was added by this task
  (this report).
- In-repo baseline re-run: `PYTHONPATH=src python3 -m pytest -q` →
  **516 passed, 9147 subtests passed in 1.95s**.
- The /tmp copies do not contain `TASK_003_A` docs, so
  `test_performance_bounds.py:191` skips there:
  **515 passed, 1 skipped, 9147 subtests** for both `orig` and `work`.
  Every comparison below is `work` against `orig` under the same condition.
- Differential harness: `probe.py` serializes replay for 19 scenarios
  (retroactive, delay, set-effective, conditional/conflicting events, unknown
  / not-applicable / before-record dates, YEAR precision, correction chain, H6,
  same slot, legal-order ties, recorded-order ties, multi-target, retro+delay).
  `matrix.py` serializes `detect_conflicts` for 18 slot cases.
  `acceptance.py` serializes the proposed ordering API.

## 2. Current-state map (verified by grep over `src`, `tests`, `api`)

No module outside `amendments.py` imports these names; the tests are the only
external consumers.

| Site | Symbol | Role |
|---|---|---|
| `amendments.py:126-130,134` | all six names | `__all__` exports |
| `amendments.py:367,381` | `effective_order_date` | definition; `_effective_known` |
| `amendments.py:385,388` | `operation_sort_key` | definition; nominal key |
| `amendments.py:406,409` | `order_operations` | definition; sort by key |
| `amendments.py:412,416` | `sort_operations`, `ordered_operations` | aliases of `order_operations` |
| `amendments.py:458` | `operation_sort_key` | `_correction_sort_key` |
| `amendments.py:496` | `operation_sort_key` | `_operation_dedup_key` |
| `amendments.py:838` | `operation_sort_key` | `apply_corrections` effective ops |
| `amendments.py:1024,1029,1035` | `detect_conflicts` | definition; `order_operations`; slot ordinal |
| `amendments.py:1079` | `effective_order_date` | H6 baseline rule |
| `amendments.py:1264` | `order_operations` | `commencement_of` commencement ops |
| `amendments.py:1878` | `detect_conflicts` | replay pre-pass on effective ops |
| `amendments.py:1908,1933` | `effective_order_date`, `_adjusted_sort_key` | replay closure |
| `amendments.py:1955` | `effective_order_date` | reported `effective_date` in the loop |
| `amendments.py:2200` | `operation_sort_key` | delay-op overlay ordering |
| `amendments.py:2353` | `operation_sort_key` | corrections topological order |
| `amendments.py:3623` | `effective_order_date` | `apply_operation` |
| `test_task003b_temporal_integrity.py:13,652` | `detect_conflicts` | import; H6 direct test |
| `test_owner_decisions.py:12,250` | `detect_conflicts` | import; "never resolves" test |

No test references `order_operations`, `sort_operations`, `ordered_operations`,
`operation_sort_key` or `effective_order_date` directly. The public ordering
semantics are therefore pinned by no test at all; the two direct
`detect_conflicts` tests are the only pins on this surface.

## 3. LegalDate semantics

### 3.1 Value and precision

`LegalDate` (`domain.py:203`) is `value: date | None`, `precision`
(`DAY`/`MONTH`/`YEAR`/`UNKNOWN`), `knowledge`, `uncertainty`, `original_text`.
A KNOWN date must carry a value; UNKNOWN/BEFORE_RECORD/NOT_APPLICABLE must not;
CONFLICTING/CONDITIONAL may carry one. The anchor convention for MONTH/YEAR is
the first day (`date(2023,1,1)`, `date(2023,5,1)`), but **the anchor day is not
validated**: `LegalDate.known(date(2023,5,15), precision=YEAR)` is accepted and
the range helpers use only `value.year`/`value.month` (verified). Any code that
uses `d.value` directly for a coarse date is therefore wrong; it must use a
range helper.

### 3.2 Existing range helpers (duplicated)

- `domain.LegalInterval._possible_range` (`domain.py:263`): `[low, high)` for
  YEAR/MONTH, `None` for DAY; used by `LegalInterval.contains` (`:303`).
- `temporal._legal_date_range` (`temporal.py:412`): same computation again;
  used by `compare_legal_dates` (`:428`).
- `temporal._ordering_key` (`:398`): total key, `BEFORE_RECORD → (0,0)`,
  known → `(1, ordinal)`, everything else → `None`.

There is no single shared span helper. A production H2 should introduce one
(e.g. `legal_date_span(d) -> (start, end_exclusive, cause)` in
`domain.py` or `temporal.py`) and make `LegalInterval.contains`,
`compare_legal_dates` and `PartialOrder` use it.

### 3.3 "Before" for a span

With inclusive ranges `[first, last]` (exclusive end `end = last + 1 day`):
**A is before B iff `last(A) < first(B)`, equivalently `end_excl(A) <= start(B)`.**
Measured with `compare_legal_dates`:

| A | B | result | reading |
|---|---|---|---|
| YEAR 2023 | DAY 2024-01-01 | -1 | orderable (boundary `2023-12-31 < 2024-01-01`) |
| YEAR 2023 | DAY 2023-12-31 | None | unorderable (could be the same day) |
| YEAR 2023 | YEAR 2024 | -1 | orderable |
| YEAR 2023 | YEAR 2023 | None | unorderable (could be different days) |
| MONTH 2023-12 | DAY 2024-01-01 | -1 | orderable |
| MONTH 2023-05 | DAY 2023-05-15 | None | unorderable |
| DAY 2023-06-15 | DAY 2023-06-15 | 0 | equal |

So `<=` on the exclusive end is the correct boundary, and "equal" exists only
for two exact DAY dates. Two identical coarse spans are **not** equal.

### 3.4 Knowledge classes and orderability

`is_known` (`temporal.py:343`) requires `knowledge == KNOWN`, a value, and
`precision != UNKNOWN`.

| Knowledge | Carries value? | Span | Proposed cause |
|---|---|---|---|
| KNOWN | required | DAY/MONTH/YEAR span | none (orderable) |
| UNKNOWN | no | none | `UNKNOWN` |
| CONDITIONAL | optional | none (never treated as known) | `CONDITIONAL` |
| CONFLICTING | optional | none (never treated as known) | `CONFLICTING` |
| NOT_APPLICABLE | no | none | `NOT_APPLICABLE` |
| BEFORE_RECORD | no | none | `BEFORE_RECORD` |

`BEFORE_RECORD` is inconsistent today: `_ordering_key` sorts it before every
concrete date (verified `-1` vs a known date, `0` vs another BEFORE_RECORD),
while `_effective_known` treats it as not effective-known and replay refuses to
apply it. The design keeps it unorderable with a named cause rather than
silently first; this is a deliberate deviation from `compare_legal_dates` and
is flagged for the director.

## 4. Extracting the adjusted engine (measured)

### 4.1 Design

One module-level function in `amendments.py` (appended after the replay code in
the simulation so the STEP06 line pin stays fixed):

```python
class OrderingDateStrategy(str, Enum):
    NOMINAL = "NOMINAL"    # the operation's own effective_date
    ADJUSTED = "ADJUSTED"  # retroactive / commencement-adjusted legal effect

def operation_ordering_date(
    op, *, strategy=NOMINAL, operations=(), commencements=(),
    known_at=None, gate_cache=None,
) -> LegalDate: ...
```

- `NOMINAL` returns `effective_order_date(op)`.
- `ADJUSTED` reproduces the old closure verbatim: `RETROACTIVE_EFFECT` and
  commencement ops order by a known `new_effective_date`; text ops move to the
  gate date only when the gate is `KNOWN_COMMENCED`, known, and later than the
  operation's own date; corrections never move.
- `known_at` is per operation (`_operation_known_at(op, recorded_sys if
  _recorded_sys_explicit else None)` in replay); `gate_cache` keeps the old
  `(target, known_at)` cache.
- `_order_key(op, d)` is the shared tiebreak; the replay closure becomes a
  two-line wrapper.

Placement: **`amendments.py` module level** is recommended. It is the only
consumer of the gate on this path, the gate is already imported there, and no
new module or import edge is needed. Putting it in `commencement.py` would
require that module to know amendment-operation semantics or to receive the
nominal date as a callable; it is possible but adds a parameter for no gain.
A third option (new `ordering.py` importing `domain` + `commencement`) is
cleaner layering at the cost of one module.

### 4.2 Measured equivalence

- Full suite after extraction: **515 passed, 1 skipped, 9147 subtests**,
  identical to the pristine copy (in-repo equivalent: 516).
- Differential probe: **19/19 scenarios byte-identical** (replay
  applications, conflicts, provisions, versions, uncertainty, renames/moves).
- No test was edited.

## 5. PartialOrder design

### 5.1 Shape

```python
class OrderingCause(str, Enum):
    UNKNOWN, CONDITIONAL, CONFLICTING, NOT_APPLICABLE, BEFORE_RECORD,
    OVERLAPPING_RANGE

class OrderRelation(str, Enum):
    BEFORE, AFTER, EQUAL, UNORDERABLE

class TotalizationStrategy(str, Enum):
    TIEBREAK   # legal_order, source_amendment_id, operation_id, type, target
    RECORDED   # recorded_at first, then TIEBREAK

@dataclass(frozen=True)
class UnorderablePair:
    first_id: str
    second_id: str
    cause: OrderingCause

@dataclass(frozen=True)
class PartialOrder:
    operations: tuple[AmendmentOperation, ...]          # canonical, input-order independent
    spans: tuple[tuple[str, date | None, date | None, OrderingCause | None], ...]
    ordered: tuple[AmendmentOperation, ...]             # linear extension of the decided pairs
    unorderable: tuple[UnorderablePair, ...]            # every undecided pair + cause
    def relation(self, a_id, b_id) -> (OrderRelation, OrderingCause | None)
    def total(self, *, strategy=TotalizationStrategy.TIEBREAK, recorded_at=None) -> tuple[AmendmentOperation, ...]
    @property
    def fully_ordered(self) -> bool
```

`operation_partial_order(operations, *, strategy, peers=(), commencements=(),
known_at_of=None)` builds it with the one engine from §4; `order_operations`
is `operation_partial_order(operations)`.

Design choices and why:

- **Pairs, not a flat "unorderable list".** An operation can be decided against
  one peer and undecided against another; only a pairwise relation says which.
  `unorderable` records every undecided pair with its cause, so nothing is
  deleted or silently placed. A per-operation view is derivable
  (`{op: cause}` from the pairs) if the director prefers Instinct's literal
  `unorderable(cause)` field.
- **`ordered` is a linear extension, not a comparability claim.**
  `fully_ordered` is the claim; `ordered` is deterministic and respects every
  decided pair. `total()` is the explicit opt-in that also fixes a policy for
  the undecided pairs. This is the honest reading of "the total order is
  requested by name".
- **Cause priority** when both dates are non-concrete:
  `OVERLAPPING_RANGE > CONFLICTING > CONDITIONAL > UNKNOWN > NOT_APPLICABLE >
  BEFORE_RECORD`.
- **`total` key**: `(unknown_rank, span_start, span_end, tiebreak)`. Sorting by
  `(start, end)` is provably a linear extension of the decided pairs of an
  interval order. For DAY dates this reduces exactly to the current key
  `(ordinal, legal_order, source, id, type, target)`, which is why the
  interface change is behaviour-preserving (§6).

### 5.2 legal_order, Source, Id

`legal_order` is **not** part of the partial order. It is an editorial sequence
inside one instrument, not a legal date fact, and numbers from different
instruments are not comparable. It is used in exactly two places:

1. `total(TIEBREAK)`: tiebreak among equal/overlapping spans (current
   behaviour preserved).
2. Same-slot conflicts: when the adjusted dates are exactly `EQUAL`, a
   different `legal_order` decides the sequence (today's slot already includes
   `legal_order`, so this preserves the current outcome). When spans merely
   **overlap**, `legal_order` does not decide: the conflict stays, because an
   editorial number cannot prove which text was legally in force (measured
   `b_overlap_diff_legal_order`: today no conflict → after conflict).

`source_amendment_id` and `operation_id` are never legal facts and appear only
in `total()`.

### 5.3 Per target or global

The poset is **global over the given sequence** (as today's sort is global).
Conflicts are then grouped per `(target, modified position)` and commencement
filters per target. Different targets never conflict (measured
`different_targets`: no conflict today and after).

## 6. Interface change and measured breakage

`order_operations` was changed in the simulation to return `PartialOrder`:

- `sort_operations` / `ordered_operations` become `order_operations(ops).total()`
  (kept as list-returning wrappers; no caller exists besides the exports).
- `commencement_of` calls `.total()` explicitly for its commencement ops.
- `detect_conflicts` calls `.total()` for its nominal pre-pass (until §7).
- replay calls `operation_partial_order(effective_ops, strategy=ADJUSTED,
  commencements=commem_events, known_at_of=...).total()`.

Measured: **515 passed, 1 skipped** (identical to pristine), and the
19-scenario replay probe is **byte-identical**. The STEP06 caller-audit pin
(`test_step06_caller_audit.py`, allowlist line 1863) is untouched because the
new code was appended after the pinned call; in a real change the pin moves and
must be updated in the same commit (its own docstring requires that).

`effective_order_date` and `operation_sort_key` **stay**, documented as the
NOMINAL strategy: `operation_sort_key` still has five internal consumers
(correction key, dedup key, `apply_corrections`, delay overlays, corrections
topological order) and `effective_order_date` still feeds the reported
`effective_date` (`:1955`), `apply_operation` (`:3623`) and the nominal
strategy itself.

## 7. detect_conflicts v2 (slot + order)

### 7.1 Slot definition

The slot is the modified position, not the date:

- text operations (`REPLACE_TEXT`, `DELETE_TEXT`, `RETROACTIVE_EFFECT`): the
  baseline text they rewrite (`old_text`); an empty baseline means the whole
  provision. Two text keys overlap when equal or one is a substring of the
  other.
- `INSERT_TEXT`: the inserted text key.
- `REPEAL_PROVISION` / `REPEAL_INSTRUMENT`: a provision slot that overlaps
  every position on the target.
- `RENUMBER`/`MOVE`/`MODIFY_SCOPE`: the metadata field they write.
- commencement and correction operations are excluded, as today.

Limit: `AmendmentOperation` carries no character offsets, so "overlapping
modified position" is approximated by baseline-text identity/substring. A real
implementation should either normalize `affected_text_reference` into the slot
or add an explicit position reference. This is the main domain gap H2 exposes.

### 7.2 Rule

For each pair on the same target with overlapping positions:

- order decided (`BEFORE`/`AFTER`) → sequential amendment, no conflict,
  except a repeal that precedes a later text operation (`SAME_SLOT_INCOMPATIBLE`).
- order undecided → `SAME_SLOT_UNORDERABLE` with the cause in the description.
- exactly `EQUAL` → different `legal_order` decides; same `legal_order` →
  `SAME_SLOT_AMBIGUOUS`.
- H6 is retained as a separate `CONFLICTING_EFFECTIVE_DATES` rule on adjusted
  dates: two `REPLACE_TEXT` ops claiming the same baseline with different
  results are alternate successors even when their dates are ordered.

`Conflict.kind` is a free `str` in the frozen dataclass, so new kinds need no
schema change.

### 7.3 Matrix (today = nominal, after = v2 with H6)

| Case | Today | After |
|---|---|---|
| (a) REPLACE + RETRO same baseline, same legal_order, adjusted dates equal | `[]` | `SAME_SLOT_AMBIGUOUS` |
| (a′) same, different legal_order | `[]` | `[]` |
| (b) equal dates, different legal_order | `[]` | `[]` |
| (b′) overlapping YEAR/DAY, different legal_order | `[]` | `SAME_SLOT_UNORDERABLE` |
| (c) overlapping YEAR/DAY, same legal_order | `CONFLICTING_EFFECTIVE_DATES` (H6) | `SAME_SLOT_UNORDERABLE` |
| (c′) overlapping MONTH/DAY | `CONFLICTING_EFFECTIVE_DATES` (H6) | `SAME_SLOT_UNORDERABLE` |
| (d) H6 baseline, different dates | `CONFLICTING_EFFECTIVE_DATES` | same (H6 kept); `[]` without H6 |
| equal date, same legal_order, different text | `SAME_SLOT_INCOMPATIBLE` | `SAME_SLOT_AMBIGUOUS` |
| equal date, same legal_order, identical text | `[]` | `SAME_SLOT_AMBIGUOUS` |
| unknown vs known | `[]` | `SAME_SLOT_UNORDERABLE` (UNKNOWN) |
| conditional vs known | `[]` | `SAME_SLOT_UNORDERABLE` (CONDITIONAL) |
| not-applicable vs known | `[]` | `SAME_SLOT_UNORDERABLE` (NOT_APPLICABLE) |
| before-record vs known | `[]` | `SAME_SLOT_UNORDERABLE` (BEFORE_RECORD) |
| different baselines, same date | `SAME_SLOT_INCOMPATIBLE` | `[]` |
| repeal first, replace later | `[]` | `SAME_SLOT_INCOMPATIBLE` |
| repeal + replace same date | `SAME_SLOT_INCOMPATIBLE` | `SAME_SLOT_AMBIGUOUS` |
| disjoint years (same baseline) | `CONFLICTING_EFFECTIVE_DATES` | same with H6; `[]` without |
| different targets | `[]` | `[]` |

### 7.4 Measured suite impact

- v2 **without** H6: **1 failed, 514 passed, 1 skipped**; the only failure is
  `test_task003b_temporal_integrity.py:652`
  (`H6Conflicts.test_cross_slot_same_baseline_replacements_conflict`).
- v2 **with** H6: **515 passed, 1 skipped** (in-repo equivalent 516). Both
  direct tests survive: `test_owner_decisions.py:250` still gets a conflict
  (kind changes from `SAME_SLOT_INCOMPATIBLE` to `SAME_SLOT_AMBIGUOUS`), and
  `test_task003b:652` gets the H6 conflict.
- Replay behaviour changes in exactly one probe scenario: in `retro_replace`,
  the REPLACE and the RETROACTIVE op now share an adjusted slot, so both are
  `CONFLICT` and the provision stays at the baseline text (today the REPLACE
  applies and only the retro op is `OLD_TEXT_MISMATCH`). That is the intended
  cost of "ambiguous → needs a source", but it is a visible behaviour change
  and must be stated in the decision.
- Unknown-date pairs: including them (`include_unknown=True`) creates
  conflicts; excluding only `UNKNOWN` keeps conditional/not-applicable/
  before-record pairs as conflicts. No test distinguishes the two. Replay
  already marks unknown ops `NOT_APPLIED_UNKNOWN_DATE`; my recommendation is to
  keep `UNKNOWN` pairs in `unorderable` but not in `conflicts` (avoid blocking
  the known op), and to treat CONDITIONAL/CONFLICTING/NOT_APPLICABLE/
  BEFORE_RECORD as conflicts. Director choice.

## 8. Acceptance cases (literal, measured)

Ordering (`order_operations` nominal / replay-adjusted):

| Case | Nominal total | Adjusted total | Unorderable |
|---|---|---|---|
| retro (eff 2023, new_effective 2020-06-01) vs op at 2021-01-01 | `[a2021, retro]` | `[retro, a2021]` | none |
| text at 2021-01-01 + DELAY to 2022-01-01 | `[text, delay]` | `[delay, text]` (same date, id tie) | none |
| YEAR 2023 vs DAY 2023-06-15 | `[year, day]` | `[year, day]` | `(day, year, OVERLAPPING_RANGE)` |
| YEAR 2023 vs YEAR 2025 | `[y23, y25]` | `[y23, y25]` | none |
| UNKNOWN vs DAY 2022-01-01 | `[k, u]` | `[k, u]` | `(k, u, UNKNOWN)` |
| CONDITIONAL vs DAY 2022-01-01 | `[k, c]` | `[k, c]` | `(c, k, CONDITIONAL)` |

Conflicts: the (a)–(d) rows in §7.3. Replay equivalence: the 19-scenario probe
is byte-identical before/after extraction and after the `PartialOrder` wiring;
with v2+H6 the only replay diff is the documented `retro_replace` conflict.

## 9. Options matrix and recommendation

| Option | Change | Size (measured in /tmp) | Breaks (measured) | Verdict |
|---|---|---|---|---|
| **A. PartialOrder + explicit total + one adjusted engine** | `order_operations -> PartialOrder`; shared engine; v2 conflicts; H6 kept | 1 file (`amendments.py`), prototype +420 lines including scaffolding and v1+v2 coexisting; production estimate ~+300 net | 0 semantic breaks with H6 (515+1 skip); 1 without H6 (`test_task003b:652`); STEP06 line pin must be updated in the same commit | **Recommended** |
| B. Keep `order_operations` total, adjusted dates only | 4 lines in `operation_sort_key` (or in `effective_order_date`) | ~4-8 lines | Only the STEP06 line pin; conflict matrix unchanged when only the sort key changes; with `effective_order_date` adjusted, only the retro case improves (`SAME_SLOT_INCOMPATIBLE`) | Rejected by Instinct's shape constraint; also fixes only half the surface |
| C. Add a partial interface beside the public one | new `order_operations_partial` + `PartialOrder` | ~+200 lines, 0 breaks | 0 | Rejected by Instinct explicitly; the public shape stays wrong |

Recommendation: **A**, with H6 retained, `sort_operations`/`ordered_operations`
kept as `total()` wrappers, `effective_order_date`/`operation_sort_key` kept and
documented as the NOMINAL strategy, and the shared engine at module level in
`amendments.py`. The remaining director choices are: unknown-date conflicts
(§7.4), BEFORE_RECORD treatment (§3.4), and whether `unorderable` is pairwise
(as measured) or per-operation with a cause.

## 10. Limits and what was not checked

- The /tmp copies skip one performance-bound test because `TASK_003_A` docs are
  absent; in-repo baseline is 516.
- The slot definition is an approximation: no character offsets exist in
  `AmendmentOperation`, so "overlapping position" is baseline-text
  identity/substring only.
- The simulation kept `detect_conflicts` v1 and v2 side by side for
  measurement; a production change replaces v1, so the final line delta is
  smaller than the prototype's +420.
- No `api/` Python callers exist for these symbols (grep over `src` found none);
  the OpenAPI surface was not regenerated or inspected.
- Real-data behaviour was not tested (synthetic only, as required).
