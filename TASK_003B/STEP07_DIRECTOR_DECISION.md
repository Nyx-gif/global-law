PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: DeepSeek V4.1 Flash (Executive Director, STEP07-D8 — H2 public ordering/conflict API)
STATUS: DONE — STEP07-D8 issued; decision only, no source/test/commit change
NEED: Ember executes §3 and §6 exactly; the lead re-runs §7. No owner action; NOT_READY_BLOCKED and OWNER_GATE unchanged.

# STEP07_DIRECTOR_DECISION.md

Read-only decision step. No source, test, or other repository file was modified; no commit/push/PR/merge was made.
The only file created is this one.

Repo: `/media/shehab/DATA/Temporal/global-law`, branch `fix/task-003b-temporal-integrity`, HEAD `3dbc3ebe9e42`
plus the uncommitted STEP01–STEP06 changes. Evidence base: `TASK_003B/STEP07_H2_RESEARCH_REPORT.md` and the lead's
package; I did not restart the investigation. I re-ran the in-repo baseline on the current tree:
**516 passed, 9147 subtests passed in 1.84s** (`PYTHONPATH=src python3 -m pytest -q`). I also re-checked the line
references this decision depends on (`commencement_of` call `amendments.py:1863`, caller-audit allowlist integer
`1863`, `order_operations` call sites `:413/:417/:1029/:1264`, replay closures `:1898/:1907/:1933/:1940`,
`_merge_correction` `:537`); the package's "six internal `order_operations` callers" is four call sites plus the
definition in the current tree, and every one is covered by §3.5. No variant was re-measured.

## 1. DECISION ID

**STEP07-D8 — H2: public ordering / conflict API on the adjusted legal date + `PartialOrder`.**

Question: approve option (أ) exactly as simulated — `order_operations` returns `PartialOrder` (ordered linear
extension + unorderable pairs with causes + `total(strategy=...)`), one shared adjusted-date engine called by both
the public API and replay, `detect_conflicts` v2 (adjusted slot, H6 retained) — or amend it. **Approved — option
(أ), with ten amendments:** ADJUSTED is the public default, only the `TIEBREAK` totalization is implemented, pairs
are canonical lexicographic, identical-effect same-slot pairs are not conflicts, UNKNOWN pairs are unorderable-only,
BEFORE_RECORD is its own unorderable cause, H6 is retained on decided adjusted relations, `sort_operations`/
`ordered_operations` stay as `total()` wrappers, the retro_replace replay change is approved as the designed
cost, and the STEP06 pin is recomputed as mandated line maintenance.

## 2. STATUS

**Approved — option (أ), amended as follows.**

1. **Public default is `ADJUSTED` (changed from the simulation's `NOMINAL`).** H2 exists because the public answer
   was nominal; a new type that still defaults to nominal leaves the defect in place. `NOMINAL` remains a named
   opt-out. `commencement_of` is the one internal caller pinned to `NOMINAL`, explicitly, so STEP05/06 semantics do
   not move. Every other internal adjusted call site passes the strategy explicitly; the public
   `order_operations(operations)` is the one place the ADJUSTED default applies.
2. **`TotalizationStrategy` has exactly one member, `TIEBREAK`.** `RECORDED` is deferred: no caller needs it, and
   its missing-`recorded_at` policy would be a new owner decision. The parameter stays so policy is named at the
   call site, and a future strategy is additive without a signature change.
3. **`unorderable` is pairwise** — `UnorderablePair(first_id, second_id, cause)` — with ids in lexicographic order
   and the tuple sorted, so the shape is input-order independent. A per-operation view is derivable; no per-op
   field is stored.
4. **UNKNOWN pairs stay unorderable-only, never conflicts.** CONDITIONAL / CONFLICTING / NOT_APPLICABLE /
   BEFORE_RECORD pairs are conflicts; the dominant cause decides which of those applies when both are non-concrete.
5. **BEFORE_RECORD is its own cause and is never orderable by span logic, never first.** This deliberately
   deviates from `temporal._ordering_key`/`compare_legal_dates`, which sort BEFORE_RECORD before every concrete
   date; the deviation is declared, not hidden.
6. **H6 is retained**, on adjusted dates, with the exact existing grouping key `(target_id, legal_order, old_text)`
   and `REPLACE_TEXT` only, firing only when the adjusted relation is decided (`BEFORE`/`AFTER`) and `new_text`
   differs. Without H6, exactly `tests/test_task003b_temporal_integrity.py:652` fails; with H6 the research measured
   515 passed + 1 skip in `/tmp` (516 in-repo) — zero breakage.
7. **Identical-effect same-slot pairs are not conflicts (amends §7.3 row).** `EQUAL` + same `legal_order` +
   `_op_conflict_signature(a) == _op_conflict_signature(b)` yields no conflict; different effect yields
   `SAME_SLOT_AMBIGUOUS`. The simulation's row said identical text becomes `SAME_SLOT_AMBIGUOUS`; that is a false
   positive with no legal decision to make. `test_owner_decisions.py:250` still gets a conflict because its two
   operations differ in `new_text`.
8. **`sort_operations` and `ordered_operations` are kept as `total()` wrappers**, returning lists. They are not
   deprecated and not renamed: the exports stay usable, and their docstrings state the TIEBREAK policy.
9. **The retro_replace replay change is approved as the cost of "ambiguous → needs a source".** In that one
   scenario both operations now become `CONFLICT` and the provision stays at the baseline text, instead of the
   REPLACE applying and the retro operation failing `OLD_TEXT_MISMATCH`. This is a visible behaviour change and is
   pinned by a new test; it is not carved out.
10. **The STEP06 line pin moves and is recomputed in the same change.** The new API is placed in the ordering
    section, not appended after replay. `test_step06_caller_audit.py`'s allowlist integer is line maintenance
    mandated by STEP06-D7 Q5, not a meaning edit; the test's own docstring requires recomputing it with
    `grep -n "res = commencement_of("` and writing it in the same change. Never copy the integer from this document.

## 3. DECISION (Q1–Q6)

### 3.1 Q1 — `PartialOrder` shape, enums, signatures

All names are module-level in `src/temporal_engine/amendments.py`, placed immediately after `_operation_known_at`
(currently `:471-477`) and before `_operation_dedup_key`. They are added to `__all__`; the old names stay.

```python
class OrderingDateStrategy(str, Enum):
    """Which date an operation takes when it is ordered."""
    NOMINAL = "NOMINAL"      # the operation's own effective_date
    ADJUSTED = "ADJUSTED"    # retroactive / commencement-adjusted legal effect


class OrderingCause(str, Enum):
    UNKNOWN = "UNKNOWN"
    CONDITIONAL = "CONDITIONAL"
    CONFLICTING = "CONFLICTING"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    BEFORE_RECORD = "BEFORE_RECORD"
    OVERLAPPING_RANGE = "OVERLAPPING_RANGE"


class OrderRelation(str, Enum):
    BEFORE = "BEFORE"
    AFTER = "AFTER"
    EQUAL = "EQUAL"
    UNORDERABLE = "UNORDERABLE"


class TotalizationStrategy(str, Enum):
    """Explicit policy for turning a partial order into a total sequence.

    Only the legacy deterministic tiebreak is implemented.  ``RECORDED`` was
    considered and is deliberately deferred: no caller needs it, and the
    missing-``recorded_at`` policy would be a new owner decision.
    """
    TIEBREAK = "TIEBREAK"


@dataclass(frozen=True)
class UnorderablePair:
    first_id: str
    second_id: str
    cause: OrderingCause


@dataclass(frozen=True)
class PartialOrder:
    operations: tuple[AmendmentOperation, ...]              # canonical identity order, input-order independent
    spans: tuple[tuple[str, date | None, date | None, OrderingCause | None], ...]
    ordered: tuple[AmendmentOperation, ...]                  # deterministic linear extension, not a comparability claim
    unorderable: tuple[UnorderablePair, ...]                 # every undecided pair, with cause; never dropped

    def relation(self, first_id: str, second_id: str) -> tuple[OrderRelation, OrderingCause | None]:
        """Temporal relation of two operations.

        ``EQUAL`` for an operation against itself and for two distinct
        operations only when both carry identical DAY dates.
        """
        spans = {s[0]: (s[1], s[2], s[3]) for s in self.spans}
        try:
            a = spans[first_id]
            b = spans[second_id]
        except KeyError as exc:
            raise KeyError(f"operation {exc.args[0]!r} is not in this partial order") from None
        if first_id == second_id:
            return (OrderRelation.EQUAL, None)
        return _compare_order_spans(a, b)
    def total(self, *, strategy: TotalizationStrategy = TotalizationStrategy.TIEBREAK) -> tuple[AmendmentOperation, ...]:
        """Opt-in total sequence.  ``TIEBREAK`` is the only policy implemented.

        This is a presentation policy, not a legal claim: consult
        ``fully_ordered``/``unorderable`` before treating the order as law.
        Unknown/conditional/... operations sort last exactly as the legacy
        key did and are never applied by replay.
        """
        if strategy is not TotalizationStrategy.TIEBREAK:
            raise ValueError(f"unsupported totalization strategy: {strategy!r}")
        return self.ordered

    @property
    def fully_ordered(self) -> bool:
        return not self.unorderable
```

`order_operations` becomes `operation_partial_order(operations)`; `sort_operations` and `ordered_operations` stay,
returning lists:

```python
def order_operations(operations: Sequence[AmendmentOperation]) -> PartialOrder:
    """Ordering on the adjusted legal date by default (see operation_partial_order)."""
    return operation_partial_order(operations)


def sort_operations(operations: Sequence[AmendmentOperation]) -> list[AmendmentOperation]:
    """List wrapper; totalizes with TIEBREAK (see PartialOrder.total)."""
    return list(order_operations(operations).total())


def ordered_operations(operations: Sequence[AmendmentOperation]) -> list[AmendmentOperation]:
    """List wrapper; totalizes with TIEBREAK (see PartialOrder.total)."""
    return list(order_operations(operations).total())
```

`operation_partial_order` signature (the `peers` parameter in the simulation is dropped; the operation sequence is
the population, so a separate peer set cannot silently disagree with what is being ordered):

```python
def operation_partial_order(
    operations: Sequence[AmendmentOperation],
    *,
    strategy: OrderingDateStrategy = OrderingDateStrategy.ADJUSTED,
    commencements: Sequence[CommencementEvent] = (),
    known_at: datetime | None = None,
    gate_cache: dict[tuple[str, str | None], tuple[CommencementStatus | None, LegalDate | None, datetime | None]] | None = None,
) -> PartialOrder:
    ...
```

`gate_cache` is a replay-threading hook only (one memo shared with replay's existing `_commencement_gate_cache`);
public callers omit it, and every call without it gets a fresh per-call dict. The simulation's `known_at_of`
parameter is renamed `known_at`: it takes one cutoff, and `_operation_known_at(op, known_at)` still gives an
operation's own `recorded_at` precedence, exactly like today's `_gate_for`. `peers` is dropped as explained above.

### 3.2 Q2 — the one adjusted engine

`operation_ordering_date` is module-level in `amendments.py` (same block), and reproduces the old replay closure
verbatim. `NOMINAL` is `effective_order_date(op)`; `ADJUSTED` is the old `_adjusted_legal_date` body.

```python
def operation_ordering_date(
    op: AmendmentOperation,
    *,
    strategy: OrderingDateStrategy = OrderingDateStrategy.ADJUSTED,
    operations: Sequence[AmendmentOperation] = (),
    commencements: Sequence[CommencementEvent] = (),
    known_at: datetime | None = None,
    gate_cache: dict[tuple[str, str | None], tuple[CommencementStatus | None, LegalDate | None, datetime | None]] | None = None,
) -> LegalDate:
    """The date an operation takes under the named strategy.

    ADJUSTED: RETROACTIVE_EFFECT and commencement operations order by a known
    new_effective_date; text operations move to the commencement gate date only
    when the gate is KNOWN_COMMENCED, known, and later than their own date;
    corrections never move.  NOMINAL: effective_order_date (legacy view).
    """
    nominal = effective_order_date(op)
    if strategy is OrderingDateStrategy.NOMINAL:
        return nominal
    if strategy is not OrderingDateStrategy.ADJUSTED:
        raise ValueError(f"unknown ordering date strategy: {strategy!r}")
    if op.operation_type is AmendmentOperationType.RETROACTIVE_EFFECT or op.operation_type in _COMMENCEMENT_TYPES:
        nd = op.new_effective_date
        if nd is not None and is_known(nd):
            return nd
        return nominal
    if op.operation_type is AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT:
        return nominal
    cache = gate_cache if gate_cache is not None else {}
    op_known_at = _operation_known_at(op, known_at)
    cache_key = (op.target_id, op_known_at.isoformat() if op_known_at is not None else None)
    if cache_key not in cache:
        cache[cache_key] = _commencement_gate(op.target_id, operations, commencements, known_at=op_known_at)
    gate_status, gate_date, _gate_recorded = cache[cache_key]
    if (
        gate_status is CommencementStatus.KNOWN_COMMENCED
        and gate_date is not None
        and is_known(gate_date)
        and is_known(nominal)
        and gate_date.value is not None
        and nominal.value is not None
        and gate_date.value > nominal.value
    ):
        return gate_date
    return nominal
```

Gate-cache lifetime and defaults:

- One dict per `operation_partial_order`/`detect_conflicts` call; replay passes its existing
  `_commencement_gate_cache` so the application ordering and the later `_gate_for(op)` calls at `:2066` share it.
- Cache key is exactly the old `(target_id, known_at.isoformat() | None)`; the gate function and its statuses are
  untouched (`commencement.py` has no diff).
- Public door: `known_at=None` resolves per operation through `_operation_known_at(op, None)` — an explicit
  `recorded_at` wins, otherwise the gate is unbounded, exactly like `_gate_for` when replay has no explicit
  `recorded_sys`. There is no wall-clock default and no callable parameter.

`operation_partial_order` builds spans and the linear extension in one pass:

```python
def operation_partial_order(
    operations: Sequence[AmendmentOperation],
    *,
    strategy: OrderingDateStrategy = OrderingDateStrategy.ADJUSTED,
    commencements: Sequence[CommencementEvent] = (),
    known_at: datetime | None = None,
    gate_cache: dict[tuple[str, str | None], tuple[CommencementStatus | None, LegalDate | None, datetime | None]] | None = None,
) -> PartialOrder:
    cache = gate_cache if gate_cache is not None else {}
    ops = tuple(sorted(operations, key=operation_sort_key))   # canonical identity order (nominal key, not a legal claim)
    dates = tuple(
        operation_ordering_date(
            op, strategy=strategy, operations=operations, commencements=commencements,
            known_at=known_at, gate_cache=cache,
        )
        for op in ops
    )
    spans = tuple((op.operation_id, *_legal_date_span(d)) for op, d in zip(ops, dates))
    span_by_id = {s[0]: (s[1], s[2], s[3]) for s in spans}
    unorderable: list[UnorderablePair] = []
    for i, a in enumerate(ops):
        for b in ops[i + 1:]:
            relation, cause = _compare_order_spans(span_by_id[a.operation_id], span_by_id[b.operation_id])
            if relation is OrderRelation.UNORDERABLE:
                assert cause is not None
                first, second = sorted((a.operation_id, b.operation_id))
                unorderable.append(UnorderablePair(first, second, cause))
    unorderable.sort(key=lambda p: (p.first_id, p.second_id))
    ordered = tuple(sorted(ops, key=lambda op: _order_total_key(op, span_by_id[op.operation_id])))
    return PartialOrder(operations=ops, spans=spans, ordered=ordered, unorderable=tuple(unorderable))
```

### 3.3 Q3 — spans, before/equality, causes, priority, legal_order

Span is end-exclusive; `A before B` iff `end_excl(A) <= start(B)`; equality exists only for two identical DAY
dates. `timedelta` is added to the existing `from datetime import date, datetime` import.

```python
_ORDERING_CAUSE_BY_KNOWLEDGE = {
    DateKnowledge.UNKNOWN: OrderingCause.UNKNOWN,
    DateKnowledge.CONDITIONAL: OrderingCause.CONDITIONAL,
    DateKnowledge.CONFLICTING: OrderingCause.CONFLICTING,
    DateKnowledge.NOT_APPLICABLE: OrderingCause.NOT_APPLICABLE,
    DateKnowledge.BEFORE_RECORD: OrderingCause.BEFORE_RECORD,
}

_CAUSE_PRIORITY: tuple[OrderingCause, ...] = (
    OrderingCause.OVERLAPPING_RANGE,   # highest; only possible with two concrete coarse spans
    OrderingCause.CONFLICTING,
    OrderingCause.CONDITIONAL,
    OrderingCause.UNKNOWN,
    OrderingCause.NOT_APPLICABLE,
    OrderingCause.BEFORE_RECORD,
)
_CAUSE_RANK = {cause: rank for rank, cause in enumerate(_CAUSE_PRIORITY)}


def _dominant_cause(*causes: OrderingCause) -> OrderingCause:
    return min(causes, key=_CAUSE_RANK.__getitem__)


def _ordering_cause(d: LegalDate) -> OrderingCause | None:
    if is_known(d):
        return None
    return _ORDERING_CAUSE_BY_KNOWLEDGE.get(d.knowledge, OrderingCause.UNKNOWN)


def _legal_date_span(d: LegalDate) -> tuple[date | None, date | None, OrderingCause | None]:
    """[start, end_exclusive) for a known date; (None, None, cause) otherwise.

    DAY/MONTH/YEAR use the period boundaries, never ``d.value`` as a point for
    a coarse date (the anchor day is not validated by the domain).
    """
    if not is_known(d) or d.value is None:
        return (None, None, _ordering_cause(d))
    value = d.value
    if d.precision is DatePrecision.YEAR:
        return (date(value.year, 1, 1), date(value.year + 1, 1, 1), None)
    if d.precision is DatePrecision.MONTH:
        start = date(value.year, value.month, 1)
        end = date(value.year + 1, 1, 1) if value.month == 12 else date(value.year, value.month + 1, 1)
        return (start, end, None)
    return (value, value + timedelta(days=1), None)


def _compare_order_spans(
    a: tuple[date | None, date | None, OrderingCause | None],
    b: tuple[date | None, date | None, OrderingCause | None],
) -> tuple[OrderRelation, OrderingCause | None]:
    a_start, a_end, a_cause = a
    b_start, b_end, b_cause = b
    if a_cause is not None or b_cause is not None:
        if a_cause is None:
            return (OrderRelation.UNORDERABLE, b_cause)
        if b_cause is None:
            return (OrderRelation.UNORDERABLE, a_cause)
        return (OrderRelation.UNORDERABLE, _dominant_cause(a_cause, b_cause))
    assert a_start is not None and a_end is not None
    assert b_start is not None and b_end is not None
    # EQUAL first: an equal DAY span also satisfies ``a_end <= b_start``.
    if a_start == b_start and a_end == b_end and (a_end - a_start) == timedelta(days=1):
        return (OrderRelation.EQUAL, None)
    if a_end <= b_start:
        return (OrderRelation.BEFORE, None)
    if b_end <= a_start:
        return (OrderRelation.AFTER, None)
    return (OrderRelation.UNORDERABLE, OrderingCause.OVERLAPPING_RANGE)
```

Rules locked:

- **Span per precision.** DAY `[v, v+1d)`, MONTH `[first, first of next month)`, YEAR `[Jan 1, next Jan 1)`;
  non-concrete `(None, None, cause)`. No use of `d.value` as a point for MONTH/YEAR.
- **Before.** `end_excl(A) <= start(B)`. Boundary cases measured in the research: YEAR 2023 vs DAY 2024-01-01 is
  orderable; YEAR 2023 vs DAY 2023-12-31 is unorderable; identical MONTH/YEAR spans are unorderable, not equal.
- **Equality.** For two distinct operations, only `DAY` + identical `value` is `EQUAL` (an operation against
  itself is also `EQUAL`). For partial-order purposes `EQUAL` is not "orderable" by date; it is a distinct relation
  used by the slot rule (§3.4).
- **Causes.** KNOWN with a value → no cause; otherwise the knowledge maps to its cause. `OVERLAPPING_RANGE` is
  assigned only by two concrete coarse spans that overlap. Priority when both are non-concrete:
  `OVERLAPPING_RANGE > CONFLICTING > CONDITIONAL > UNKNOWN > NOT_APPLICABLE > BEFORE_RECORD`.
- **BEFORE_RECORD.** Its own cause, never first, never treated as earliest. Deviation from
  `temporal.compare_legal_dates` (where `_ordering_key` sorts it first) is declared in §5.
- **legal_order.** Never part of the date relation. It appears only in `total()`'s tiebreak and in the slot rule
  when the adjusted dates are exactly `EQUAL` (different editorial numbers decide there, as today).
- **Per target vs global.** The poset is global over the given sequence (as today's sort); conflicts are grouped
  per target and different targets never pair (§3.4).

`total()`'s key is `(unknown_rank, span_start, span_end, tiebreak)` and reduces to the current key for DAY dates:

```python
def _order_total_key(op: AmendmentOperation, span: tuple[date | None, date | None, OrderingCause | None]) -> tuple:
    start, end, cause = span
    if cause is not None or start is None or end is None:
        unknown_rank, start_ord, end_ord = 1, 0, 0
    else:
        unknown_rank, start_ord, end_ord = 0, start.toordinal(), end.toordinal()
    return (
        unknown_rank, start_ord, end_ord,
        op.legal_order, op.source_amendment_id, op.operation_id, op.operation_type.value, op.target_id,
    )
```

For DAY dates this is order-isomorphic to `(known_rank, ordinal, legal_order, source, operation_id, type,
target_id)` because `end == start + 1 day`; that is the byte-identity argument for replay.

### 3.4 Q4 — `detect_conflicts` v2

Signature and rule (one engine call; no separate nominal pre-pass):

```python
_TEXT_SLOT_TYPES = frozenset({
    AmendmentOperationType.REPLACE_TEXT,
    AmendmentOperationType.DELETE_TEXT,
    AmendmentOperationType.RETROACTIVE_EFFECT,
})
_REPEAL_TYPES = frozenset({
    AmendmentOperationType.REPEAL_PROVISION,
    AmendmentOperationType.REPEAL_INSTRUMENT,
})
_METADATA_SLOT_LABELS = {
    AmendmentOperationType.RENUMBER_PROVISION: "\x00renumber",
    AmendmentOperationType.MOVE_PROVISION: "\x00move",
    AmendmentOperationType.MODIFY_SCOPE: "\x00scope",
}


def _position_slot(op: AmendmentOperation) -> str | None:
    """Approximate modified position; ``None`` means the whole provision."""
    t = op.operation_type
    if t in _TEXT_SLOT_TYPES:
        return op.old_text
    if t is AmendmentOperationType.INSERT_TEXT:
        return op.insert_text if op.insert_text is not None else op.new_text
    if t in _REPEAL_TYPES:
        return None
    return _METADATA_SLOT_LABELS.get(t)


def _positions_overlap(a: str | None, b: str | None) -> bool:
    if a is None or b is None:
        return True
    return a == b or a in b or b in a


def _same_slot_conflict(a: AmendmentOperation, b: AmendmentOperation, kind: str, detail: str) -> Conflict:
    ids = tuple(sorted((a.operation_id, b.operation_id)))
    return Conflict(
        conflict_id=f"{kind.lower()}:{a.target_id}:{ids[0]}:{ids[1]}",
        kind=kind,
        target_id=a.target_id,
        operation_ids=ids,
        description=f"operations {ids[0]!r} and {ids[1]!r} on target {a.target_id!r}: {detail}",
        conflict_status=ConflictStatus.CONFLICTING_SOURCES,
        evidence_ids=tuple(sorted(set(_op_evidence(a) + _op_evidence(b)))),
        source_amendment_ids=tuple(sorted({a.source_amendment_id, b.source_amendment_id})),
    )


def detect_conflicts(
    operations: Sequence[AmendmentOperation],
    *,
    strategy: OrderingDateStrategy = OrderingDateStrategy.ADJUSTED,
    commencements: Sequence[CommencementEvent] = (),
    known_at: datetime | None = None,
) -> tuple[Conflict, ...]:
    """Conflicts on the modified position: same slot and the order does not decide."""
    partial = operation_partial_order(
        operations, strategy=strategy, commencements=commencements, known_at=known_at
    )
    candidates = [
        op for op in partial.operations
        if op.operation_type not in _COMMENCEMENT_TYPES
        and op.operation_type is not AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT
    ]
    conflicts: list[Conflict] = []
    for i, a in enumerate(candidates):
        for b in candidates[i + 1:]:
            if a.operation_id == b.operation_id or a.target_id != b.target_id:
                continue
            if not _positions_overlap(_position_slot(a), _position_slot(b)):
                continue
            relation, cause = partial.relation(a.operation_id, b.operation_id)
            if relation is OrderRelation.UNORDERABLE:
                if cause is OrderingCause.UNKNOWN:
                    continue  # UNKNOWN pairs stay unorderable-only (approved policy)
                assert cause is not None
                conflicts.append(_same_slot_conflict(
                    a, b, "SAME_SLOT_UNORDERABLE",
                    f"order is undecidable ({cause.value}); neither operation is applied",
                ))
            elif relation is OrderRelation.EQUAL:
                if a.legal_order != b.legal_order:
                    continue  # editorial order decides exact-equal dates
                if _op_conflict_signature(a) == _op_conflict_signature(b):
                    continue  # identical effect: nothing to decide (amendment 7)
                conflicts.append(_same_slot_conflict(
                    a, b, "SAME_SLOT_AMBIGUOUS",
                    "same adjusted legal date and same legal_order with different effects",
                ))
            else:
                earlier, later = (a, b) if relation is OrderRelation.BEFORE else (b, a)
                if earlier.operation_type in _REPEAL_TYPES and later.operation_type in _TEXT_SLOT_TYPES:
                    conflicts.append(_same_slot_conflict(
                        a, b, "SAME_SLOT_INCOMPATIBLE",
                        "a repeal precedes a later amendment of the same position",
                    ))

    # H6: alternate successors to the same baseline, even when their adjusted
    # dates are ordered.  Grouping key is unchanged: (target, legal_order, old_text).
    baseline_groups: dict[tuple[str, int, str], list[AmendmentOperation]] = {}
    for op in partial.operations:
        if op.operation_type is not AmendmentOperationType.REPLACE_TEXT:
            continue
        if op.old_text is None:
            continue
        baseline_groups.setdefault((op.target_id, op.legal_order, op.old_text), []).append(op)
    for (target_id, legal_order, _old_text), group in sorted(baseline_groups.items()):
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                relation, _cause = partial.relation(a.operation_id, b.operation_id)
                if relation not in (OrderRelation.BEFORE, OrderRelation.AFTER):
                    continue  # EQUAL/overlap is the slot rule's job; do not double-report
                if a.new_text == b.new_text:
                    continue
                ids = tuple(sorted((a.operation_id, b.operation_id)))
                conflicts.append(Conflict(
                    conflict_id=f"cross-slot-baseline:{target_id}:{legal_order}:{ids[0]}:{ids[1]}",
                    kind="CONFLICTING_EFFECTIVE_DATES",
                    target_id=target_id,
                    operation_ids=ids,
                    description=(
                        f"operations {ids[0]!r} and {ids[1]!r} claim alternate replacements "
                        f"of the same baseline text on target {target_id!r} at different adjusted legal dates"
                    ),
                    conflict_status=ConflictStatus.CONFLICTING_SOURCES,
                    evidence_ids=tuple(sorted(set(_op_evidence(a) + _op_evidence(b)))),
                    source_amendment_ids=tuple(sorted({a.source_amendment_id, b.source_amendment_id})),
                ))
    return tuple(sorted(conflicts, key=lambda c: c.conflict_id))
```

`_compatible` (`:1010`) loses its only caller in this rewrite: delete it. `_op_conflict_signature` (`:992`) stays
and is used by the `EQUAL` identical-effect rule. `Conflict.kind` stays a free `str`; no dataclass change.

Rule table adopted, with the identical-effect row amended by amendment 7:

| Case | v1 (today) | v2 (approved) |
|---|---|---|
| (a) REPLACE + RETRO same baseline, same `legal_order`, adjusted dates equal | `[]` | `SAME_SLOT_AMBIGUOUS` |
| (a′) same, different `legal_order` | `[]` | `[]` |
| (b) equal dates, different `legal_order` | `[]` | `[]` |
| (b′) overlapping YEAR/DAY, different `legal_order` | `[]` | `SAME_SLOT_UNORDERABLE` (`OVERLAPPING_RANGE`) |
| (c) overlapping YEAR/DAY, same `legal_order` | `CONFLICTING_EFFECTIVE_DATES` (H6) | `SAME_SLOT_UNORDERABLE` |
| (c′) overlapping MONTH/DAY | `CONFLICTING_EFFECTIVE_DATES` (H6) | `SAME_SLOT_UNORDERABLE` |
| (d) H6 baseline, decided different dates, different `new_text` | `CONFLICTING_EFFECTIVE_DATES` | same (H6 kept) |
| equal date, same `legal_order`, different text | `SAME_SLOT_INCOMPATIBLE` | `SAME_SLOT_AMBIGUOUS` |
| equal date, same `legal_order`, identical effect | `[]` | `[]` (**amended**; simulation said ambiguous) |
| unknown vs known | `[]` | `[]` (unorderable-only; UNKNOWN pairs are never conflicts) |
| conditional vs known | `[]` | `SAME_SLOT_UNORDERABLE` (`CONDITIONAL`) |
| not-applicable vs known | `[]` | `SAME_SLOT_UNORDERABLE` (`NOT_APPLICABLE`) |
| before-record vs known | `[]` | `SAME_SLOT_UNORDERABLE` (`BEFORE_RECORD`) |
| different baselines, same date, same `legal_order` | `SAME_SLOT_INCOMPATIBLE` | `[]` |
| repeal first, replace later (same position) | `[]` | `SAME_SLOT_INCOMPATIBLE` |
| repeal + replace same date, same `legal_order` | `SAME_SLOT_INCOMPATIBLE` | `SAME_SLOT_AMBIGUOUS` |
| disjoint years, same baseline | `CONFLICTING_EFFECTIVE_DATES` | same with H6; `[]` without |
| different targets | `[]` | `[]` |

The `unknown vs known` row deserves its exact reading: `detect_conflicts` **skips** a pair whose dominant cause is
`UNKNOWN` (no conflict), while `PartialOrder` still reports it as `UNORDERABLE (UNKNOWN)`. If the other operation is
CONDITIONAL/CONFLICTING/NOT_APPLICABLE/BEFORE_RECORD, the dominant cause is not UNKNOWN and a
`SAME_SLOT_UNORDERABLE` conflict is emitted. No test distinguishes the two policies; this decision picks the
researcher's/lead's policy to avoid blocking the known operation.

New `Conflict.kind` strings (`Conflict.kind` is a free `str`; no schema change): `SAME_SLOT_AMBIGUOUS`,
`SAME_SLOT_UNORDERABLE`; existing `SAME_SLOT_INCOMPATIBLE` retained for the repeal-before-text case; existing
`CONFLICTING_EFFECTIVE_DATES` retained for H6. `conflict_id` loses the nominal ordinal/`legal_order` components
(they no longer define the slot): `same_slot_ambiguous|same_slot_unorderable|same_slot_incompatible:{target}:{id_a}:{id_b}`;
H6 keeps its existing id scheme. Conflict ids are opaque; no test or caller pins them.

### 3.5 Q5 — internal caller migration (exact)

`commencement_of` (`:1264`) — explicit NOMINAL; its status composition is untouched:

```python
    commencement_ops = [
        o for o in operations
        if o.target_id == target_id and o.operation_type in _COMMENCEMENT_TYPES
    ]
    for op in operation_partial_order(
        commencement_ops, strategy=OrderingDateStrategy.NOMINAL
    ).total(strategy=TotalizationStrategy.TIEBREAK):
        ...
```

`detect_conflicts` pre-pass in replay (`:1878`) — explicit ADJUSTED with the replay cutoff and events. The
`_replay_known_at` fallback is hoisted **above this pre-pass** (around `:1875`); the gate-cache declaration stays
where it is at `:1896`:

```python
    _replay_known_at = recorded_sys if _recorded_sys_explicit else None
    conflicts.extend(
        detect_conflicts(
            effective_ops,
            strategy=OrderingDateStrategy.ADJUSTED,
            commencements=commem_events,
            known_at=_replay_known_at,
        )
    )
```

Replay ordering (`:1896-1940`) — one local wrapper, delete `_adjusted_sort_key`, keep `_gate_for`'s exact cache
semantics with the shared fallback:

```python
    _commencement_gate_cache: dict[tuple[str, str | None], tuple[CommencementStatus | None, LegalDate | None, datetime | None]] = {}

    def _gate_for(op: AmendmentOperation):
        known_at = _operation_known_at(op, _replay_known_at)
        cache_key = (op.target_id, known_at.isoformat() if known_at is not None else None)
        if cache_key not in _commencement_gate_cache:
            _commencement_gate_cache[cache_key] = _commencement_gate(
                op.target_id, effective_ops, commem_events, known_at=known_at
            )
        return _commencement_gate_cache[cache_key]

    def _adjusted_legal_date(op: AmendmentOperation) -> LegalDate:
        return operation_ordering_date(
            op,
            strategy=OrderingDateStrategy.ADJUSTED,
            operations=effective_ops,
            commencements=commem_events,
            known_at=_replay_known_at,
            gate_cache=_commencement_gate_cache,
        )

    ordered = operation_partial_order(
        effective_ops,
        strategy=OrderingDateStrategy.ADJUSTED,
        commencements=commem_events,
        known_at=_replay_known_at,
        gate_cache=_commencement_gate_cache,
    ).total(strategy=TotalizationStrategy.TIEBREAK)
```

`apply_eff = _adjusted_legal_date(op)` at `:1956` is unchanged. `effective_order_date` and `operation_sort_key`
stay; they are the NOMINAL view and still serve `apply_operation` (`:3623`), the reported `effective_date`
(`:1955`), `apply_corrections` (`:838`), delay overlays (`:2200`) and corrections topological order (`:2353`).
Those five internal `operation_sort_key` consumers remain nominal by design and are not migrated in this slice.

STEP06 pin: the allowlist entry is currently
`("amendments.py", 1863, "commencement_of", "replay wiring: ...")`. After the source edits, Ember runs
`grep -n "res = commencement_of(" src/temporal_engine/amendments.py` and writes the resulting integer in
`tests/test_step06_caller_audit.py` in the same change. This is line maintenance mandated by STEP06-D7 Q5; the
meaning of the test (one production call site, explicit allowlist) is unchanged and the reason string is unchanged.
Do not add a new `commencement_of` call site; the engine calls `_commencement_gate` directly.

### 3.6 Q6 — scope, counts, acceptance, residuals

**Files for this slice (Ember writes 1–5; this decision file is already written):**

1. `temporal-engine/src/temporal_engine/amendments.py`.
2. `temporal-engine/tests/test_step07_ordering_api.py` (new, 15 tests).
3. `temporal-engine/tests/test_step07_ordering_engine.py` (new, 5 tests).
4. `temporal-engine/tests/test_step07_conflicts_v2.py` (new, 10 tests).
5. `temporal-engine/tests/test_step06_caller_audit.py` (allowlist integer only; no other change).
6. `global-law/TASK_003B/STEP07_DIRECTOR_DECISION.md` (this file).

`commencement.py`, `temporal.py`, `query.py`, `domain.py`, `api/` and OpenAPI outputs stay untouched. No existing
test is edited in meaning; the allowlist integer is the sole exception and is line maintenance. **N = 30; suite
516 → 546 passed.** Subtest count grows by the new property cases and is recorded, not predicted here.

**Test inventory (exact names and counts):**

`tests/test_step07_ordering_api.py` — 15:
`test_order_operations_returns_partial_order`, `test_relation_is_antisymmetric`,
`test_equal_only_for_identical_day_dates`, `test_year_before_day_boundary`,
`test_year_overlapping_day_unorderable`, `test_month_overlapping_day_unorderable`,
`test_unknown_is_visible_not_dropped`, `test_non_concrete_causes`, `test_cause_priority`,
`test_total_tiebreak_reduces_to_operation_sort_key_for_day`, `test_ordered_respects_decided_pairs`,
`test_deterministic_and_input_order_independent`, `test_fully_ordered_flag`,
`test_aliases_are_total_wrappers`, `test_adjusted_acceptance_rows`. The tiebreak test uses a plain known/unknown
REPLACE set with no commencement events, so ADJUSTED and NOMINAL coincide.

`tests/test_step07_ordering_engine.py` — 5:
`test_nominal_strategy_is_effective_order_date`, `test_adjusted_retro_uses_new_effective_date`,
`test_adjusted_commencement_moves_only_later_known_gate`, `test_adjusted_correction_never_moves`,
`test_gate_cache_reused`.

`tests/test_step07_conflicts_v2.py` — 10:
`test_same_slot_ambiguous_same_legal_order`, `test_equal_date_different_legal_order_decides`,
`test_overlapping_ranges_are_unorderable`, `test_h6_retained_on_adjusted_dates`,
`test_identical_effect_same_slot_not_conflict`, `test_repeal_before_later_text_is_incompatible`,
`test_repeal_and_replace_same_slot_ambiguous`, `test_different_baseline_same_date_no_conflict`,
`test_unknown_pair_not_conflict_other_causes_are`, `test_retro_replace_replay_cost_approved`.

**Acceptance cases — ordering (literal, from research §8; columns are the `strategy=` passed to
`operation_partial_order` before `.total(strategy=TIEBREAK)`):**

| Case | Nominal strategy total | Adjusted strategy total | `unorderable` |
|---|---|---|---|
| retro (eff 2023, new_effective 2020-06-01) vs op at 2021-01-01 | `[a2021, retro]` | `[retro, a2021]` | none |
| text at 2021-01-01 + DELAY to 2022-01-01 | `[text, delay]` | `[delay, text]` (same date, id tie) | none |
| YEAR 2023 vs DAY 2023-06-15 | `[year, day]` | `[year, day]` | `(day, year, OVERLAPPING_RANGE)` |
| YEAR 2023 vs YEAR 2025 | `[y23, y25]` | `[y23, y25]` | none |
| UNKNOWN vs DAY 2022-01-01 | `[k, u]` | `[k, u]` | `(k, u, UNKNOWN)` |
| CONDITIONAL vs DAY 2022-01-01 | `[k, c]` | `[k, c]` | `(c, k, CONDITIONAL)` |

Pair ids are lexicographic, as the acceptance table shows (`(day, year)`, `(k, u)`, `(c, k)`), independent of the
total sequence. `relation()` must return the inverse relation with the same cause for the reversed arguments.

**Accepted residuals (declared, not hidden):**

- The slot is an approximation: `AmendmentOperation` has no character offsets, so "same modified position" is
  `old_text` identity/substring, `insert_text` identity, or a whole-provision sentinel. False negatives are
  possible for genuinely overlapping ranges with different `old_text`; the domain fix (offsets/position reference)
  is a later slice.
- `known_at` is the replay cutoff; H2 does not unify it with `as_of_legal`/text-validity cutoffs. No new cutoff is
  invented.
- `BEFORE_RECORD` has no span and is never ordered by range logic; it is unorderable with its own cause and sorts
  last only in the explicit `total()`, as the legacy key did.
- UNKNOWN pairs are not conflicts (policy §2.4); they remain visible as `unorderable` and replay keeps
  `NOT_APPLIED_UNKNOWN_DATE`.
- `TotalizationStrategy.RECORDED` is not implemented; `TIEBREAK` is the only policy.
- The shared span helper is private to `amendments.py` for this slice; `domain._possible_range`,
  `temporal._legal_date_range` and the new helper remain duplicated. Unifying them is a later refactor that would
  touch frozen modules.
- Non-canonical coarse anchors (e.g. `LegalDate.known(date(2023, 5, 15), precision=YEAR)`) order by the period
  start under the span key, not by the raw anchor as the old replay key did. The domain accepts such values but no
  test pins the old anchor behaviour; the research's 19-scenario probe and full suite measured byte-identical
  replay, so this is declared rather than treated as a break.
- Repeal-before-text marks both operations conflict and applies neither; that is the conservative reading of a
  text amendment after a repeal, measured by the rule matrix, not a substitution of `_merge_correction` semantics.
- Operation ids are assumed unique within the ordered sequence (replay deduplicates by `_operation_dedup_key`
  before this point). `relation()` is id-keyed, so a duplicate id would collapse to one span; no caller in the repo
  hits this, and the public API does not silently drop duplicates.
- No real-data run and no OpenAPI regeneration (synthetic only, as constrained).

## 4. RATIONALE

- **The type change is the fix, not a sidecar.** Option C would leave current callers on the wrong answer and was
  rejected by Instinct. `order_operations` now returns the object that tells the truth: a linear extension plus
  the pairs it could not decide, with causes, plus an explicit `total()` opt-in.
- **One engine, one strategy parameter.** Replay no longer owns a private adjusted-date closure; the public door
  and replay call the same `operation_ordering_date`, so the two answers cannot drift. `NOMINAL` is preserved as
  the legacy view for the internal consumers that need it, and `effective_order_date`/`operation_sort_key` stay as
  its documentation.
- **ADJUSTED by default because the defect was the default.** A `PartialOrder` that still defaults to nominal
  would reproduce the H2 problem inside a richer type. The only internal caller that must not move is
  `commencement_of`, and it names `NOMINAL` explicitly.
- **Unorderable is a state, not a position.** Pairs carry the cause; `fully_ordered` is the honest claim. Unknown
  and conditional operations are never silently dropped or silently "first"/"last" in the relation; only the
  explicit `total()` assigns a deterministic slot, and replay still refuses to apply unknown-date operations.
- **Conflict is a slot property.** Two operations that touch the same modified position at the same adjusted
  position and cannot be sequenced are a conflict even when their nominal dates differ. H6 is the one place where
  a decided order is still a conflict, because alternate successors to one baseline cannot both be in force; that
  rule is retained and now measured on adjusted dates.
- **The retro_replace change is the correct cost.** Today the REPLACE silently wins and the retro operation fails
  on text mismatch; v2 reports that the slot cannot be decided without a source. Marking both `CONFLICT` is more
  honest than an accidental winner. It is explicitly approved here rather than carved out, so the semantics are
  not split into two conflict models.
- **Scope discipline.** The slice is one module plus tests; gate logic, `_merge_correction`, corrections, query and
  temporal helpers are untouched. The measured research (full suite identical with H6; 19/19 replay byte-identical
  on extraction) is the evidence base; the repo re-run of 516/9147 confirms the starting point.

## 5. RISKS

1. **Public default change.** `order_operations`/`sort_operations`/`ordered_operations` now default to ADJUSTED;
   no repo caller or test pins the old nominal result, but external API consumers would see retro operations
   reordered. Mitigation: the strategy parameter and docstrings; `NOMINAL` remains available.
2. **Pin movement.** `test_step06_caller_audit.py` fails until the integer is recomputed. Mitigation: §3.5
   mandates the same-change recomputation; the test itself documents the rule.
3. **Approximation in the slot.** Baseline-text overlap can both miss and invent overlaps where the provision has
   similar or repeated text. Mitigation: declared residual; the domain gap (offsets) is named.
4. **H6 breadth.** Cross-slot alternate replacements remain conflicts even when dates are ordered. That is
   deliberate (alternate successors), and it is what keeps `test_task003b:652` green.
5. **Retro_replace replay change.** One measured replay scenario changes. Approved; pinned by a new test; the
   research probe is the differential proof.
6. **Coarse anchors.** Non-canonical YEAR/MONTH anchors sort by period start in `total()`. Accepted by the domain
   but not a legal anchor; declared, with replay equivalence measured on the research scenarios.
7. **Performance.** `detect_conflicts` scans O(n²) pairs and each `relation()` lookup rebuilds an id map, so a
   very large batch is O(n³); existing batches are small, the performance-bound test passes in research and is
   re-run in §7. If the bound test fails, stop and report rather than silently adding caching.
8. **Total is still available.** `total()` places unorderable operations deterministically (last for unknown) so a
   careless last-operation consumer can still pick an unknown; mitigation is the visible `unorderable`/
   `fully_ordered` state and the docstring, plus replay's `NOT_APPLIED_UNKNOWN_DATE`.
9. **Two temporal APIs disagree on BEFORE_RECORD.** `compare_legal_dates` sorts it first; `PartialOrder` reports
   it unorderable. Declared and intentional (Instinct 4), but callers must not mix the two readings.

## 6. EXECUTION CONDITIONS

1. Write only files 1–5 in §3.6. No commit, push, PR, merge, or branch operation. No owner decision is
   requested; `NOT_READY_BLOCKED` and `OWNER_GATE` are unchanged.
2. Do not edit `commencement.py`, `temporal.py`, `query.py`, `domain.py`, `api/`, or any STEP01–06 test in meaning.
   The only existing-test edit is the caller-audit allowlist integer, recomputed with
   `grep -n "res = commencement_of("` after the source edits and written in the same change (STEP06-D7 Q5).
3. Co-change rules confirmed:
   - **Gate logic is not touched.** The engine calls the existing imported `commencement_gate`; no status, date,
     `COMMENCEMENT_TYPES`, or `legal_date_kind` change. Mixed status remains composed in `commencement_of` only,
     and its ordering is pinned to NOMINAL so STEP05/06 results do not move.
   - **`_merge_correction` is not touched.** No hunk in `_merge_correction` (`:537`) or its callers; corrections
     stay nominal in replay and in `apply_corrections`.
   - **F6/H1 precedence guards are not touched.** v2 changes the conflict inventory, not application guards.
   - **The events channel is unchanged.** No diff in `CommencementEvent` handling, commencement inputs, or the
     commencement results channel; mixed status is still composed in `commencement_of` only.
   - The property/acceptance evidence required is the §3.6 test inventory plus the full suite and the replay probe
     in §7; research measured zero breakage with H6 (516 in-repo) and 19/19 replay byte-identical on extraction.
4. If any test fails, or the replay probe shows a scenario diff beyond retro_replace, or a diff appears in the four
   untouched modules, **stop and report**; do not edit an existing test to fit and do not carve the change out
   silently.
5. Keep fixtures synthetic (`SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`); do not import real legal data.
6. Use `_replay_known_at` once in replay; do not introduce a second inline expression for the fallback. Keep the
   existing `_commencement_gate_cache` key and `_gate_for` semantics.
7. `__all__` adds `PartialOrder`, `UnorderablePair`, `OrderingCause`, `OrderRelation`, `OrderingDateStrategy`,
   `TotalizationStrategy`, `operation_partial_order`, `operation_ordering_date`; it removes nothing.

## 7. VALIDATION

Run from `/media/shehab/DATA/Temporal/global-law/temporal-engine`.

1. **Full suite (must pass exactly):**
   `PYTHONPATH=src python3 -m pytest -q` → **546 passed**, subtest count recorded (baseline 9147 + new property
   subtests). No new skip.
2. **The 30 new tests:**
   `PYTHONPATH=src python3 -m pytest -q tests/test_step07_ordering_api.py tests/test_step07_ordering_engine.py tests/test_step07_conflicts_v2.py`
   → **30 passed**.
3. **The two existing conflict pins and the caller audit:**
   `PYTHONPATH=src python3 -m pytest -q tests/test_task003b_temporal_integrity.py tests/test_owner_decisions.py tests/test_step06_caller_audit.py`
   → pass. The H6 test (`:652`) must still get `CONFLICTING_EFFECTIVE_DATES`; the no-auto-resolution test's two
   differing-`new_text` operations must still yield a conflict (in the measured shape, `SAME_SLOT_AMBIGUOUS`) and
   no resolution.
4. **Replay differential proof (research probe; it exists at `/tmp/h2sim/probe.py`):**
   - Before editing, copy the tree read-only: `cp -a /media/shehab/DATA/Temporal/global-law/temporal-engine /tmp/step07_baseline`.
   - Baseline: `PYTHONPATH=/tmp/step07_baseline/src python3 /tmp/h2sim/probe.py > /tmp/step07_before.json`.
   - After: `PYTHONPATH=src python3 /tmp/h2sim/probe.py > /tmp/step07_after.json`.
   - Compare **behavioural** replay payloads only: drop `order`, `order_error`, `detect_conflicts` and `conflicts`
     from both JSONs (conflict ids/kinds are intentionally new and are pinned by the new tests), then print the
     differing scenario names. Expected: `['retro_replace']` only; every other scenario's applications,
     provisions, versions, uncertainty, renumbered and moved fields byte-identical. This matches the research's
     `work2.json` vs `work3.json` behavioural diff. If the probe file is absent, stop and report — do not invent a
     replacement probe and do not claim byte-identity. Any additional scenario diff is an unapproved change: stop
     and report.
   - Per-scenario hash form:
     `python3 - <<'PY'` … build `{scenario: sha256(json.dumps(projected_payload, sort_keys=True))}` for both files
     and print the names whose digests differ. Expected exactly `['retro_replace']`; the other 18 digests are
     identical. Record the two printed digests for that scenario and the equality count (18/19) in the closeout.
5. **Untouched-file proof** (against the pre-edit copy from item 4; `git status` is not usable because STEP01–06
   changes are already uncommitted/untracked):
   `diff -q /tmp/step07_baseline/src/temporal_engine/commencement.py src/temporal_engine/commencement.py` and the
   same for `temporal.py`, `query.py`, `domain.py` → no output. This proves `query.py:99` and the frozen
   temporal/domain helpers are untouched.
6. **No gate / no merge-correction diff** (pre-edit copy as the left side):
   `diff -u /tmp/step07_baseline/src/temporal_engine/amendments.py src/temporal_engine/amendments.py | grep -nE '^[+-][^+-].*(def commencement_gate|_merge_correction|KNOWN_WITH_UNKNOWN_COMMENCEMENT|COMMENCEMENT_TYPES *=)'`
   → no output. `grep -rn "KNOWN_WITH_UNKNOWN_COMMENCEMENT" src/temporal_engine --include='*.py'` → the same four
   hits as today (`amendments.py:1206`, `amendments.py:1373`, `commencement.py:42`, `commencement.py:85`); the only
   `CommencementResult` construction site for that status (`amendments.py:1373`) is not in the diff.
7. **Caller audit recomputation:**
   `grep -n "res = commencement_of(" src/temporal_engine/amendments.py` → exactly one hit; that integer is the
   allowlist value. `PYTHONPATH=src python3 -m pytest -q tests/test_step06_caller_audit.py` → pass.
8. **Diff surface** (against the pre-edit copy; ignore bytecode):
   `diff -rq -x '__pycache__' -x '*.pyc' /tmp/step07_baseline/src src` → only
   `src/temporal_engine/amendments.py` differs.
   `diff -rq -x '__pycache__' -x '*.pyc' /tmp/step07_baseline/tests tests` → only the three new
   `test_step07_*.py` files and `test_step06_caller_audit.py` differ. Nothing else changed.

## 8. HUMAN APPROVAL

No human approval is required for this decision. This document explicitly approves the one behaviour change the
research flagged (retro_replace: both operations become `CONFLICT` and the baseline text remains), as the designed
cost of "ambiguous position → needs a source". No commit/push/PR is authorized by this decision; the lead owns
integration. `OWNER_DECISIONS_REQUIRED.md` is unchanged and H2 introduces no new owner decision. If Ember measures a
semantic break outside the approved set, execution stops for human review rather than editing an existing test or
narrowing the change silently.
