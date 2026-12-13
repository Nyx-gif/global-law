PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: DeepSeek V4.1 Flash (Executive Director, STEP11-D12 — structural slot identity for `detect_conflicts`)
STATUS: DONE — STEP11-D12 issued. Decision only: no source, test, migration, or commit change; the only file written is this one.
NEED: Ember executes §6 in the order of §6.1 and reports §7; the lead re-runs §7. No owner action; NOT_READY_BLOCKED and OWNER_GATE unchanged.

# STEP11_DIRECTOR_DECISION.md

## 1. DECISION ID

**STEP11-D12 — replace textual slot identity with a structural `slot_address` + `address_source`, and make the unknown slot a labelled hold.**

Question: approve the structural-address model with the unknown-slot hold (research V6 shape: delete textual slot identity, address = ordered segments + `address_source`, containment/gap relations, `SLOT_UNKNOWN` and `*_PROVISIONAL` as labelled holds through the existing replay gate, hybrid H6, test-fixture migration to explicit addresses, golden regeneration with status-label diffs only) — or amend it (V1 text fallback when both unaddressed, V3 whole-slot fallback, V4/V7 unknown passes silently, derivation engine this slice)?

**APPROVED — the V6 shape, with binding rulings Q1–Q6 below.** No option is left open. V1, V3, V4, V5, V7, V8, V9 and V11 are rejected for the measured reasons in §4. The only existing tests edited are the seven methods named in Q4.3 (plus their local `_replace`/`op` passthrough), the caller-audit integer in `tests/test_step06_caller_audit.py`, and the four named golden projections. No commit, push, or PR is authorized.

## 2. STATUS

**Approved, unconditional for implementation inside the enumerated path.** Nothing is implemented: this file is the only change. Evidence is `TASK_003B/STEP11_SLOT_RESEARCH_REPORT.md` plus the lead's package. The repository was read only to pin the working-tree anchors this decision names (`amendments.py` kinds/helpers/gate, `domain.py` enum values, `storage.py` column pattern, `001_initial.sql`, the four test methods, the caller-audit pin, and the four golden entries); I did not re-run the suite or the `/tmp` simulation and did not re-measure any variant. The branch is `fix/task-003b-temporal-integrity` at HEAD `3dbc3ebe9e4`, with STEP01–10 uncommitted (84 dirty paths); this decision does not reopen D2–D11 and does not change the gate, `NOT_READY_BLOCKED` or `OWNER_GATE`. The caller-audit pin was observed as **1668** in the current working tree; it must be recomputed after the edit, never copied from this document.

## 3. DECISION

### Q1 — Model: `SlotAddress`, `AddressSource`, and the operation fields

Adopted exactly as measured, with the following bindings.

#### Q1.1 Domain types — `domain.py`

Add `import unicodedata` and, after `AmendmentOperationType`:

```python
_SLOT_LEVELS: tuple[str, ...] = ("article", "paragraph", "item", "letter")
_LEVEL_INDEX = {level: index for index, level in enumerate(_SLOT_LEVELS)}
_ARABIC_INDIC_TO_ASCII = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _normalize_slot_label(label: str) -> str:
    """The one normalization home for structural labels; never called at read time."""
    if not isinstance(label, str):
        raise ValueError("slot label must be a string")
    normalized = (
        unicodedata.normalize("NFKC", label)
        .translate(_ARABIC_INDIC_TO_ASCII)
        .strip()
        .casefold()
    )
    if not normalized:
        raise ValueError("slot label must not be empty")
    return normalized


class SlotRelation(str, Enum):
    EQUAL = "EQUAL"
    CONTAINS = "CONTAINS"
    CONTAINED = "CONTAINED"
    DISJOINT = "DISJOINT"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class SlotAddress:
    segments: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.segments, tuple):
            raise ValueError("slot segments must be a tuple of (level, label) pairs")
        previous = -1
        normalized: list[tuple[str, str]] = []
        for segment in self.segments:
            if not (isinstance(segment, tuple) and len(segment) == 2):
                raise ValueError("slot segments must be (level, label) pairs")
            level, label = segment
            if level not in _LEVEL_INDEX:
                raise ValueError(
                    f"unknown slot level {level!r}; expected one of {_SLOT_LEVELS}"
                )
            index = _LEVEL_INDEX[level]
            if index <= previous:
                raise ValueError(
                    "slot levels must be strictly ascending and unique: "
                    "article < paragraph < item < letter"
                )
            previous = index
            normalized.append((level, _normalize_slot_label(label)))
        object.__setattr__(self, "segments", tuple(normalized))

    def relation(self, other: "SlotAddress") -> SlotRelation:
        a, b = self.segments, other.segments
        if a == b:
            return SlotRelation.EQUAL
        labels_a, labels_b = dict(a), dict(b)
        for level in _SLOT_LEVELS:
            if (
                level in labels_a
                and level in labels_b
                and labels_a[level] != labels_b[level]
            ):
                return SlotRelation.DISJOINT
        if len(a) < len(b) and b[: len(a)] == a:
            return SlotRelation.CONTAINS
        if len(b) < len(a) and a[: len(b)] == b:
            return SlotRelation.CONTAINED
        return SlotRelation.UNKNOWN


WHOLE_TARGET = SlotAddress(())
```

Bindings:

- **Level vocabulary**: exactly `article < paragraph < item < letter`. No other level, no free-form "section". The internal representation is a tuple of `(level, label)` pairs, not a normalized string and not a dict; order and uniqueness are therefore checkable at construction.
- **Ordering validation**: levels must be strictly ascending; duplicate or descending levels raise `ValueError`. Unknown level, non-2-tuple segment, non-string label, and empty label raise `ValueError`.
- **Label normalization**: applied once, at `SlotAddress` construction, by `_normalize_slot_label`: NFKC → Arabic-Indic digits U+0660–U+0669 to ASCII → `strip()` → `casefold()`. It is never applied in `detect_conflicts`, never in storage read, and never in a second parser. Stored labels are already normalized. `article=٥` and `article=5` are `EQUAL`.
- **Empty segments `()`**: `SlotAddress(())` is the **whole target explicitly addressed**, not "unknown". It contains every address on the same target and absorbs an unknown address. `None` is "no address", and remains distinct everywhere, including storage (`NULL` vs `"[]"`).
- **`AddressSource`**: `EXPLICIT = "EXPLICIT"`, `DERIVED = "DERIVED"`. No `NONE`/`UNKNOWN` member: absence is `None`. `DERIVED` has no production producer in this slice (Q5.4).

#### Q1.2 `AmendmentOperation` — fields at the class end and validation

```python
    recorded_at: datetime | None = None
    slot_address: SlotAddress | None = None
    address_source: AddressSource | None = None
```

Append to the existing `__post_init__`, **after** the existing `operation_type` coercion:

```python
        if (self.slot_address is None) != (self.address_source is None):
            raise ValueError("slot_address and address_source must be set together")
        if self.slot_address is not None and not isinstance(self.slot_address, SlotAddress):
            raise ValueError("slot_address must be a SlotAddress or None")
        if self.address_source is not None and not isinstance(self.address_source, AddressSource):
            raise ValueError("address_source must be an AddressSource or None")
        if self.operation_type in {
            AmendmentOperationType.RENUMBER_PROVISION,
            AmendmentOperationType.MOVE_PROVISION,
            AmendmentOperationType.MODIFY_SCOPE,
        } and self.slot_address is not None:
            raise ValueError("metadata operations carry no document slot address")
        if self.operation_type in {
            AmendmentOperationType.REPEAL_PROVISION,
            AmendmentOperationType.REPEAL_INSTRUMENT,
        }:
            if self.slot_address is not None and self.slot_address != WHOLE_TARGET:
                raise ValueError("a repeal addresses the whole target: SlotAddress(())")
            if self.address_source is AddressSource.DERIVED:
                raise ValueError("a repeal address is definitional, not derived")
```

- **Pairing**: the two fields are both set or both `None`. The source is never inferred, never defaulted, never overwritten.
- **Backward compatibility**: defaulted at the class end, so existing constructions are unchanged. The only unavoidable existing-test edit is the caller-audit integer (Q6).
- **Repeal / whole target**: the address is **not auto-populated** and callers are **not obliged** to set it. A repeal is whole-target by operation kind in the rule layer (Q2.4); `None/None` is allowed and stays `NULL` in storage. If a caller does supply an address on a repeal, it must be `SlotAddress(())` with `EXPLICIT`; anything else is rejected. This keeps `EXPLICIT` honest and keeps old repeal rows visibly unaddressed without misreading them as unknown-position.
- **Metadata operations**: `RENUMBER_PROVISION`, `MOVE_PROVISION`, `MODIFY_SCOPE` carry no document address. They remain a separate field-level domain (Q2.5); supplying any address is rejected rather than silently ignored.
- **`INSERT_TEXT`**: `slot_address` is the insertion point/container, never the inserted text. `insert_text` is content only and has no identity role. There is no before/after anchor in this slice (declared residual, §5).

### Q2 — Slot rule v3: relation, same-slot table, absorption

#### Q2.1 Relation algorithm (the measured definition)

The matrix is binding; a gap is `UNKNOWN`, never a wildcard:

| a | b | relation |
|---|---|---|
| `article=5/paragraph=2` | `article=5/paragraph=2` | `EQUAL` |
| `article=5` | `article=5/paragraph=2/item=3` | `CONTAINS` |
| `article=5/paragraph=2` | `article=5/paragraph=2/item=3` | `CONTAINS` |
| `article=5/paragraph=2` | `article=5/paragraph=3` | `DISJOINT` |
| `article=5/paragraph=2` | `article=6/paragraph=2` | `DISJOINT` |
| `article=5/item=3` | `article=5/paragraph=2/item=3` | `UNKNOWN` (gap) |
| `article=5/item=3` | `article=5/letter=b` | `UNKNOWN` (gap) |
| `()` | `article=5/paragraph=2` | `CONTAINS` |
| `paragraph=2` | `article=5/paragraph=2` | `UNKNOWN` (missing leading level) |

The implementation is the `relation` method in Q1.1: equality; any shared level with a different normalized label is `DISJOINT`; otherwise only a true tuple prefix is containment, and everything else (a gap or missing leading level) is `UNKNOWN`. A shorter address that skips a middle level does **not** contain the longer one: `article=5/item=3` and `article=5/paragraph=2/item=3` are `UNKNOWN`, because the missing paragraph could be a different container.

#### Q2.2 Same-slot definition

For document-addressed operations on the same `target_id`, **same slot** = `EQUAL`, `CONTAINS` or `CONTAINED`. `DISJOINT` is a different position. `UNKNOWN` is neither: it is the third state (Q3).

#### Q2.3 `detect_conflicts` v3 control flow

`_position_slot` and `_positions_overlap` are deleted. The pair loop becomes:

```python
for i, a in enumerate(candidates):
    for b in candidates[i + 1:]:
        if a.operation_id == b.operation_id or a.target_id != b.target_id:
            continue
        relation, cause = partial.relation(a.operation_id, b.operation_id)
        if relation is OrderRelation.UNORDERABLE and cause is OrderingCause.UNKNOWN:
            continue                      # unknown date is not a slot judgment
        if relation is OrderRelation.EQUAL and a.legal_order != b.legal_order:
            continue                      # editorial order decides
        if _op_conflict_signature(a) == _op_conflict_signature(b):
            continue                      # identical effect: nothing to decide (amendment 7)
        slot = _slot_relation(a, b)
        if slot is SlotRelation.DISJOINT:
            continue
        if slot is SlotRelation.UNKNOWN:
            if relation in (OrderRelation.UNORDERABLE, OrderRelation.EQUAL):
                conflicts.append(_slot_unknown_conflict(a, b))
            continue                      # BEFORE/AFTER is decided; no new conflict surface
        # ---- same slot: the existing order-rule table, unchanged ----
        if relation is OrderRelation.UNORDERABLE:
            assert cause is not None
            conflicts.append(_same_slot_conflict(
                a, b, "SAME_SLOT_UNORDERABLE",
                f"order is undecidable ({cause.value}); neither operation is applied",
            ))
        elif relation is OrderRelation.EQUAL:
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
```

Order-rule table, explicitly:

- `UNORDERABLE` (a real cause, not `OrderingCause.UNKNOWN`) and different effects → `SAME_SLOT_UNORDERABLE`; neither applied.
- `EQUAL` and different `legal_order` → decided, no conflict.
- `EQUAL`, same `legal_order`, different effects → `SAME_SLOT_AMBIGUOUS`.
- `BEFORE`/`AFTER` → conflict only when the earlier operation is a repeal and the later is a text operation → `SAME_SLOT_INCOMPATIBLE`; otherwise no conflict.
- `OrderingCause.UNKNOWN` → no conflict, as today (the operation is handled by the date/evidence path).
- Identical-effect exemption (`_op_conflict_signature` equal) applies before the slot judgment for `UNORDERABLE` and `EQUAL`, as today. It also prevents a hold for byte-identical unaddressed operations. This is the measured V6 shape (the two identical coarse-span subcases pass; only the two differing subcases fail before migration). Residual: two identical `INSERT_TEXT` operations are exempt by the existing rule and could double-insert; not changed in this slice (§5).

#### Q2.4 Repeal / whole-target absorption

`_slot_relation` treats a repeal, or any operation carrying `SlotAddress(())`, as whole-target:

```python
def _slot_relation(a: AmendmentOperation, b: AmendmentOperation) -> SlotRelation:
    a_meta = a.operation_type in _METADATA_TYPES
    b_meta = b.operation_type in _METADATA_TYPES
    if a_meta or b_meta:
        if a_meta and b_meta:
            return (
                SlotRelation.EQUAL
                if a.operation_type is b.operation_type
                else SlotRelation.DISJOINT
            )
        meta, other = (a, b) if a_meta else (b, a)
        if other.operation_type in _REPEAL_TYPES or other.slot_address == WHOLE_TARGET:
            return SlotRelation.CONTAINS if meta is a else SlotRelation.CONTAINED
        # Metadata is a field-level operation, not a document position.  Only a
        # repeal or an explicit SlotAddress(()) (handled above) covers it; a
        # specific or unaddressed document op does not.
        return SlotRelation.DISJOINT
    a_whole = a.operation_type in _REPEAL_TYPES or a.slot_address == WHOLE_TARGET
    b_whole = b.operation_type in _REPEAL_TYPES or b.slot_address == WHOLE_TARGET
    if a_whole and b_whole:
        return SlotRelation.EQUAL
    if a_whole:
        return SlotRelation.CONTAINS
    if b_whole:
        return SlotRelation.CONTAINED
    if a.slot_address is None or b.slot_address is None:
        return SlotRelation.UNKNOWN
    return a.slot_address.relation(b.slot_address)
```

A repeal therefore contains any address on the same target, including an unaddressed one; this is the measured absorption rule that keeps `test_repeal_and_replace_same_slot_ambiguous` green. An unaddressed **non-repeal** operation is not whole-target; it is `UNKNOWN`.

#### Q2.5 Metadata operations

`_METADATA_SLOT_LABELS` (the `"\x00renumber"`/`"\x00move"`/`"\x00scope"` strings) is deleted. `_METADATA_TYPES = frozenset({RENUMBER_PROVISION, MOVE_PROVISION, MODIFY_SCOPE})`. Their relations (the field-level part preserves pre-slice behavior; the unaddressed row is the structural difference):

| pair | relation |
|---|---|
| two metadata ops of the same kind | `EQUAL` |
| two metadata ops of different kinds | `DISJOINT` |
| metadata vs a specific document address | `DISJOINT` |
| metadata vs an unaddressed document op | `DISJOINT` (metadata is not a document position; unaddressed is unknown, not whole-target) |
| metadata vs repeal / `SlotAddress(())` | the whole-target side contains the metadata field |

Metadata ops are not made document-addressed and must not be migrated to addresses.

### Q3 — Third state: `SLOT_UNKNOWN` and `*_PROVISIONAL`

#### Q3.1 Exact kinds and status pairs

| kind | status | execution | target uncertainty |
|---|---|---|---|
| `SLOT_UNKNOWN` | `POSSIBLE_CONFLICT` | `UNRESOLVED` | `UNRESOLVED_AMENDMENT` |
| `SLOT_UNKNOWN_PROVISIONAL` | `POSSIBLE_CONFLICT` | `UNRESOLVED` | `UNRESOLVED_AMENDMENT` |
| `SAME_SLOT_UNORDERABLE_PROVISIONAL` | `POSSIBLE_CONFLICT` | `UNRESOLVED` | `UNRESOLVED_AMENDMENT` |
| `SAME_SLOT_AMBIGUOUS_PROVISIONAL` | `POSSIBLE_CONFLICT` | `UNRESOLVED` | `UNRESOLVED_AMENDMENT` |
| `SAME_SLOT_INCOMPATIBLE_PROVISIONAL` | `POSSIBLE_CONFLICT` | `UNRESOLVED` | `UNRESOLVED_AMENDMENT` |
| `CONFLICTING_EFFECTIVE_DATES_PROVISIONAL` | `POSSIBLE_CONFLICT` | `UNRESOLVED` | `UNRESOLVED_AMENDMENT` |
| the base kinds (`SAME_SLOT_UNORDERABLE`, `SAME_SLOT_AMBIGUOUS`, `SAME_SLOT_INCOMPATIBLE`, `CONFLICTING_EFFECTIVE_DATES`) | `CONFLICTING_SOURCES` | `CONFLICT` | `CONFLICTING_SOURCES` |

`SLOT_UNKNOWN*` is always a hold, even with no `DERIVED` participant. Every other conflict is provisional — `kind` gains `_PROVISIONAL`, status becomes `POSSIBLE_CONFLICT` — if **either** participating operation has `address_source is AddressSource.DERIVED`. A conflict with two `EXPLICIT` participants, or with kind-defined repeal/metadata relations, keeps the base kind and decided status. `ValidationStatus` is `NEEDS_OWNER_REVIEW` for both branches.

Descriptions must name the cause, exactly:

- `SLOT_UNKNOWN`: `"operations {a!r} and {b!r} on target {t!r}: slot address unknown (unaddressed or gapped); not applied pending slot identity"`.
- `SLOT_UNKNOWN_PROVISIONAL`: `"operations {a!r} and {b!r} on target {t!r}: slot address unknown and derived; not applied pending slot identity (provisional)"`.
- Provisional same-slot: the existing detail plus `" (provisional: address is DERIVED)"`.
- Provisional H6: the existing detail plus `" (provisional: address is DERIVED)"`.

`_same_slot_conflict` gains one keyword parameter, `conflict_status: ConflictStatus = ConflictStatus.CONFLICTING_SOURCES`; when the default is used and either participant is `DERIVED`, it appends `_PROVISIONAL`, switches to `POSSIBLE_CONFLICT`, and appends the provisional clause. `_slot_unknown_conflict(a, b)` always passes `conflict_status=POSSIBLE_CONFLICT` and selects `SLOT_UNKNOWN` or `SLOT_UNKNOWN_PROVISIONAL`. H6 selects `CONFLICTING_EFFECTIVE_DATES` / `CONFLICTING_EFFECTIVE_DATES_PROVISIONAL` and the matching status in the same way.

#### Q3.2 Gate mechanics — one gate, one branch

The replay pre-pass at `amendments.py:1682-1691` is unchanged. The operation-id collection at `:1692-1694` stays the same shape and still adds **all** `operation_ids` from **all** conflicts; two sets are added beside it:

```python
    conflicted_op_ids: set[str] = set()
    decided_op_ids: set[str] = set()
    possible_op_ids: set[str] = set()
    for c in conflicts:
        conflicted_op_ids.update(c.operation_ids)
        if c.conflict_status is ConflictStatus.POSSIBLE_CONFLICT:
            possible_op_ids.update(c.operation_ids)
        else:
            decided_op_ids.update(c.operation_ids)
```

The existing gate at `:1938-1950` gains one inner branch; there is no second gate, no second replay pass, and no change to the `detect_conflicts` call site:

```python
        if op.operation_id in conflicted_op_ids:
            if op.operation_id in possible_op_ids and op.operation_id not in decided_op_ids:
                applications.append(
                    base_app(
                        ExecutionStatus.UNRESOLVED,
                        ValidationStatus.NEEDS_OWNER_REVIEW,
                        ConflictStatus.POSSIBLE_CONFLICT,
                        "slot unknown or derived; operation held unresolved and not applied",
                    )
                )
                _mark_target(
                    states, target, known_instruments, instruments_repealed, None,
                    UncertaintyStatus.UNRESOLVED_AMENDMENT, op.operation_id,
                    invalid=False, conflicted=False,
                    known_provision_ids=known_provision_ids,
                )
            else:
                applications.append(
                    base_app(
                        ExecutionStatus.CONFLICT,
                        ValidationStatus.NEEDS_OWNER_REVIEW,
                        ConflictStatus.CONFLICTING_SOURCES,
                        "operation conflicts with another operation at same target/slot; not applied",
                    )
                )
                _mark_target(
                    states, target, known_instruments, instruments_repealed, None,
                    UncertaintyStatus.CONFLICTING_SOURCES, op.operation_id,
                    invalid=False, conflicted=True,
                    known_provision_ids=known_provision_ids, conflicting=True,
                )
            continue
```

An operation in both a decided and a possible conflict is decided: `CONFLICT` wins. A hold does not set `conflicted=True`/`conflicting=True`.

The aggregate at `:2796-2803` splits decided from possible:

```python
    decided_conflicts = tuple(
        c for c in conflicts_sorted
        if c.conflict_status is not ConflictStatus.POSSIBLE_CONFLICT
    )
    possible_conflicts = tuple(
        c for c in conflicts_sorted
        if c.conflict_status is ConflictStatus.POSSIBLE_CONFLICT
    )
    ...
    if decided_conflicts and agg != UncertaintyStatus.CONFLICTING_SOURCES:
        agg = UncertaintyStatus.CONFLICTING_SOURCES
    if possible_conflicts and agg == UncertaintyStatus.EXACT:
        agg = UncertaintyStatus.UNRESOLVED_AMENDMENT
```

A hold-only replay therefore reports `UNRESOLVED_AMENDMENT`, not `CONFLICTING_SOURCES`. Holds remain in `ReplayResult.conflicts` (visible), so the projection records them.

#### Q3.3 API

No API change. `api.py` and `openapi.json` do not expose `Conflict`; `query.py` returns only `QueryResult.conflict_status` and is untouched, including `query.py:99`. The hold changes the target's uncertainty label, not the API shape. `retrieve_uncertainty_and_conflict_details` needs no edit.

### Q4 — Text identity, H6 hybrid, test migration, golden regeneration

#### Q4.1 Text identity

`_position_slot` (`amendments.py:781-790`) and `_positions_overlap` (`:793-796`) are **deleted**, together with `_METADATA_SLOT_LABELS`. Nothing in `detect_conflicts` reads `old_text`, `insert_text`, `new_text` or `delete_text` for identity. There is no text fallback when both operations are unaddressed (V1 rejected) and no whole-slot fallback (V3 rejected).

#### Q4.2 H6 hybrid (V10) — exact rule

H6 keeps its own grouping; it does not use the deleted helpers. The key is per operation:

```python
def _h6_group(op: AmendmentOperation) -> tuple[str, object]:
    if op.slot_address is not None:
        return ("address", op.slot_address)
    return ("text", op.old_text)
```

Within `(target_id, legal_order)`, addressed `REPLACE_TEXT` operations group by address; unaddressed ones group by `old_text` exactly as today. **Mixed pairs** (one addressed, one not) have different group tags and are therefore never grouped by H6; this is a declared residual, not a silent text fallback for addressed data. The iteration must use a stable sort key, because `SlotAddress` is not orderable:

```python
    for key, group in sorted(
        baseline_groups.items(),
        key=lambda item: (item[0][0], item[0][1], item[0][2][0], repr(item[0][2][1])),
    ):
```

H6's `CONFLICTING_EFFECTIVE_DATES` is provisional when either grouped operation is `DERIVED` (Q3.1). Nothing else in H6 changes. This preserves `h6_baseline`, `test_h6_retained_on_adjusted_dates` and `H6Conflicts::test_cross_slot_same_baseline_replacements_conflict` (all unaddressed, so text grouping fires as today), at the cost of the declared text residue.

#### Q4.3 Test-fixture migration (meaning-preserving, no assertion changes)

Only the seven methods that fail under V6 gain explicit addresses; each address reproduces the test's intended slot relation. No assertion value, kind, id, description check, test name, or subtest count changes. A test that cannot be expressed with the four levels is a STOP, never a text fallback.

| file / test | address assigned | intended relation |
|---|---|---|
| `tests/test_step07_conflicts_v2.py::test_same_slot_ambiguous_same_legal_order` (L63) | both ops `article=5/paragraph=2`, `EXPLICIT` | same slot |
| `...::test_overlapping_ranges_are_unorderable` (L101) | both ops `article=5`, `EXPLICIT` | same slot |
| `...::test_identical_effect_same_slot_not_conflict` (L155) | `first`, `second`, `differing` all `article=5/paragraph=2`, `EXPLICIT` | same slot |
| `...::test_identical_effect_coarse_span_not_conflict` (L165, 4 subcases) | `first`, `second`, `differing` all `article=5/paragraph=2`, `EXPLICIT` | same slot (the "coarse span" is date precision, not text span) |
| `...::test_different_baseline_same_date_no_conflict` (L207) | `first` `article=5/paragraph=2`; `second` `article=5/paragraph=3`; `wider` `article=5`; all `EXPLICIT` | disjoint baselines; `wider` contains `first` |
| `...::test_unknown_pair_not_conflict_other_causes_are` (L218, 4 subcases) | `known`, `unknown`, and each `other` `article=5/paragraph=2`, `EXPLICIT` | same slot; the unknown is the **date**, not the slot |
| `...::test_retro_replace_replay_cost_approved` (L238, 2 subcases) | `replace`, `retro` both `article=5/paragraph=2`, `EXPLICIT` | same slot; both must stay decided `CONFLICT` |

The `_replace`/`op` helper gains `slot_address=` and `address_source=` passthroughs; fixture calls set both. Tests that already pass — including all H6 tests, the two repeal tests, the legal-order test, `test_task003b_temporal_integrity.py:647-655` and `test_owner_decisions.py:247-256` — are **not** edited and stay unaddressed; they are the measured legacy cohort. The four golden scenario builders in `tests/step08_scenarios.py` are deliberately **not** migrated: they are the end-to-end unaddressed cohort whose visible hold is the behaviour this decision approves. Migrating them would erase the very diff being authorized.

#### Q4.4 Golden regeneration — approved, bounded, enumerated

Regenerate `tests/fixtures/step08_replay_golden.json` with `tests/generate_step08_replay_golden.py` **only after** the unit suite is green and the legal projection is proven identical. Only four scenario keys may change: `retro_replace`, `year_precision`, `same_slot`, `recorded_order`. For each, the complete approved diff is exactly:

1. `applications[i][1]`: `"CONFLICT"` → `"UNRESOLVED"` for every application in that scenario.
2. `applications[i][2]`: `"CONFLICTING_SOURCES"` → `"POSSIBLE_CONFLICT"` for every application in that scenario.
3. `conflicts`: replace the single existing entry with the hold entry below.
4. `detect_conflicts`: replace the single existing entry with the same hold entry.
5. `uncertainty`: `"CONFLICTING_SOURCES"` → `"UNRESOLVED_AMENDMENT"`.

Nothing else changes: `applications` ids, order, and fields `[3]`–`[6]`; `provisions`; `versions`; `order`; `renumbered`; `moved`; `commencement`; `resolver` (its `conflicts` is `[]` and its `effective` statuses stay `PENDING`/`VALID`, because `apply_corrections` does not call `detect_conflicts`).

Exact per-scenario entries:

| scenario | old conflict entry | new conflict entry | applications |
|---|---|---|---|
| `retro_replace` | `["same_slot_ambiguous:p1:replace:retro","SAME_SLOT_AMBIGUOUS",["replace","retro"]]` | `["slot_unknown:p1:replace:retro","SLOT_UNKNOWN",["replace","retro"]]` | `replace`, `retro` |
| `year_precision` | `["same_slot_unorderable:p1:day:year","SAME_SLOT_UNORDERABLE",["day","year"]]` | `["slot_unknown:p1:day:year","SLOT_UNKNOWN",["day","year"]]` | `day`, `year` |
| `same_slot` | `["same_slot_ambiguous:p1:a:b","SAME_SLOT_AMBIGUOUS",["a","b"]]` | `["slot_unknown:p1:a:b","SLOT_UNKNOWN",["a","b"]]` | `a`, `b` |
| `recorded_order` | `["same_slot_ambiguous:p1:earlier:later","SAME_SLOT_AMBIGUOUS",["earlier","later"]]` | `["slot_unknown:p1:earlier:later","SLOT_UNKNOWN",["earlier","later"]]` | `earlier`, `later` |

Any other line in the fixture diff, any change to another scenario, or any change to `provisions`/`versions` is **not approved**: Ember stops, keeps the old fixture, and reports. The lead verifies the literal diff before the regeneration is accepted.

Verification rule: after regeneration, a projection diff excluding the label columns must be empty. Concretely, for all 19 scenarios, `provisions`, `versions`, `order`, `renumbered`, `moved`, `commencement`, `applications[*][0]` and `applications[*][3:]` must compare equal to the old fixture; only the five paths above may differ, and only for the four named scenarios.

### Q5 — Storage, old-DB open, backfill

#### Q5.1 Columns and schema

Two nullable columns on `amendment_operations`: `slot_address TEXT` (JSON array of ordered `[level, label]` pairs) and `address_source TEXT` (`EXPLICIT`/`DERIVED`). Extend `migrations/001_initial.sql` after `recorded_at`:

```sql
    recorded_at TEXT,
    slot_address TEXT,
    address_source TEXT
```

`migrations/001_initial.rollback.sql` needs **no change**: it drops `amendment_operations`, which removes both columns with the table. Do not add a redundant `DROP COLUMN` before the drop.

For an old database, follow the existing `recorded_at` pattern at `storage.py:328-338`; after the `recorded_at` block and before the commencement block:

```python
            columns = {
                row[1]
                for row in self.connection.execute(
                    "PRAGMA table_info(amendment_operations)"
                ).fetchall()
            }
            if "slot_address" not in columns:
                with self.connection:
                    self.connection.execute(
                        "ALTER TABLE amendment_operations ADD COLUMN slot_address TEXT"
                    )
            if "address_source" not in columns:
                with self.connection:
                    self.connection.execute(
                        "ALTER TABLE amendment_operations ADD COLUMN address_source TEXT"
                    )
```

The `columns` set is deliberately re-read after the `recorded_at` addition in the existing code path; if both new columns are missing, both `ALTER`s run. Fresh databases get the columns from `001_initial.sql`; old databases get them on open; old rows read `None/None`.

#### Q5.2 Round-trip and the NULL/`[]` distinction

Writer (35 → 37 columns, both appended at the end) and reader use one codec:

```python
def _encode_slot_address(address: SlotAddress | None) -> str | None:
    if address is None:
        return None
    return json.dumps(
        [list(segment) for segment in address.segments],
        ensure_ascii=False,
        separators=(",", ":"),
    )


def _decode_slot_address(text: str | None) -> SlotAddress | None:
    if text is None:
        return None
    try:
        raw = json.loads(text)
        return SlotAddress(tuple(tuple(pair) for pair in raw))
    except (TypeError, ValueError) as exc:
        raise ValueError("invalid slot_address JSON") from exc
```

`address_source` is stored as `source.value` and read as `AddressSource(text)`. The pairing invariant is enforced by `AmendmentOperation.__post_init__`: a row with one `NULL` and one non-`NULL`, or an invalid JSON/level, raises rather than producing a half-addressed operation.

| operation | `slot_address` column | `address_source` column |
|---|---|---|
| `None/None` | `NULL` | `NULL` |
| `SlotAddress(())` + `EXPLICIT` | `"[]"` | `"EXPLICIT"` |
| `article=5/paragraph=2` + `EXPLICIT` | `'[["article","5"],["paragraph","2"]]'` | `"EXPLICIT"` |
| `article=5/paragraph=2` + `DERIVED` | `'[["article","5"],["paragraph","2"]]'` | `"DERIVED"` |

Append → list returns the same `SlotAddress` (normalized labels) and the same source; `None` returns `None`; `[]` returns `SlotAddress(())`, never `None`. No index in this slice (no address query yet; declared future work).

#### Q5.3 Old-DB open

A database written by the pre-slice engine opens with the modified storage: `PRAGMA table_info` gains both columns, the pre-existing row reads `slot_address=None, address_source=None`, and replay treats it as unaddressed (hold at a decision point), not as whole target. This is the visible-NULL requirement, not a backfill.

#### Q5.4 No derivation engine / no backfill writer this slice

`DERIVED` has **no production producer**: measured derivation sources yield 0/35 (`old_text` markers 0/35, `original_text_reference` carries none, `payload` keys are not addresses, `new_container`/`new_scope` are not slot addresses). Therefore:

- No `backfill_slot_addresses` function is added. It would be dead code that touches every row at open time.
- `address_source=DERIVED` is constructed only by tests in this slice, to prove the provisional path.
- No code writes `DERIVED` over `EXPLICIT`, because no code writes `DERIVED` at all.
- When a real ingestion parser exists, its yield must be measured and a new decision authorizes the writer; until then every old row stays `NULL` visibly unknown.

### Q6 — Scope, files, counts, acceptance

#### Q6.1 Files

| file | change |
|---|---|
| `src/temporal_engine/domain.py` | `SlotAddress`, `SlotRelation`, `AddressSource`, `_normalize_slot_label`, `WHOLE_TARGET`; two `AmendmentOperation` fields and validation |
| `src/temporal_engine/amendments.py` | delete `_position_slot`/`_positions_overlap`/`_METADATA_SLOT_LABELS`; `_slot_relation`, `_slot_unknown_conflict`, provisional/status helpers; `detect_conflicts` v3; H6 hybrid; gate branch; aggregate split |
| `src/temporal_engine/storage.py` | two columns in write/read; two `ALTER`s on old-DB open; codecs |
| `migrations/001_initial.sql` | two nullable columns; rollback unchanged (drops the table) |
| `tests/test_step06_caller_audit.py` | the single `ALLOWED` integer only; recompute after the edit |
| `tests/test_step07_conflicts_v2.py` | seven methods gain explicit addresses per Q4.3; assertions unchanged |
| `tests/test_step11_slot_address.py` | new file, 13 tests (Q6.2) |
| `tests/fixtures/step08_replay_golden.json` | four scenario entries, exactly the Q4.4 diff |

Explicitly untouched: `src/temporal_engine/query.py` (including `:99`), `src/temporal_engine/api.py`, `openapi.json`, `migrations/001_initial.rollback.sql`, `tests/step08_scenarios.py`, `tests/generate_step08_replay_golden.py`, and every STEP01–10 file not listed here.

#### Q6.2 New test file — 13 tests

`tests/test_step11_slot_address.py`:

1. `test_slot_address_rejects_unknown_level`
2. `test_slot_address_rejects_duplicate_and_non_ascending_levels`
3. `test_slot_address_rejects_empty_label`
4. `test_slot_address_normalizes_arabic_indic_digits_and_case` (`٥`/`5`, NFKC, trim, casefold)
5. `test_slot_address_and_source_pairing_repeal_and_metadata_rules`
6. `test_slot_relation_matrix_and_empty_address` (the Q2.1 matrix, plus `()` contains all)
7. `test_ocr_variant_pair_conflicts_and_text_mutant_would_miss_it` (same address, OCR-variant `old_text`; a local literal-overlap predicate says false while the engine returns `SAME_SLOT_AMBIGUOUS`)
8. `test_reverse_pair_different_paragraphs_identical_text_is_not_conflict` (different addresses, identical `old_text`, different dates and `new_text`; no slot conflict and no H6 `CONFLICTING_EFFECTIVE_DATES`)
9. `test_containment_pair_whole_article_vs_paragraph_conflicts` (`article=5` vs `article=5/paragraph=2` → `SAME_SLOT_AMBIGUOUS`)
10. `test_unaddressed_pair_is_labelled_hold_not_applied` (replay `same_slot` shape: both `UNRESOLVED`/`POSSIBLE_CONFLICT`, `SLOT_UNKNOWN`, no new version, original text intact, aggregate `UNRESOLVED_AMENDMENT`)
11. `test_derived_address_conflict_is_provisional_hold` (`SAME_SLOT_AMBIGUOUS_PROVISIONAL`, `POSSIBLE_CONFLICT`, both `UNRESOLVED`)
12. `test_storage_round_trip_preserves_slot_address_provenance` (the Q5.2 table, including `NULL` vs `"[]"`)
13. `test_old_database_open_adds_slot_columns_and_reads_null` (old schema → open → columns added, old row `None/None`)

No `subTest` in the new file, so the subtest total stays exact.

#### Q6.3 Expected counts

Baseline: **582 collected = 581 passed + 1 skipped, 9236 subtests passed**. Migration changes no test count and no subtest count. New file adds 13 tests.

**Expected final: 595 collected = 594 passed + 1 skipped, 9236 subtests passed.** Any other number is a STOP and is reported, not adjusted by editing assertions.

#### Q6.4 Acceptance extras (mapped to tests)

- Text-matching mutant proving the OCR conflict vanishes under text identity: test 7.
- Reverse pair (different paragraphs, identical text ⇒ no conflict): test 8, including the H6 path.
- Containment pair (whole article vs paragraph inside): test 9.
- Unknown hold (no silent application): test 10.
- Provisional derived conflict: test 11.
- Normalization: test 4.
- Storage/provenance and old rows: tests 12–13.

## 4. RATIONALE

Textual slot identity makes the modified position depend on OCR output. The measured direction is the dangerous one: a near-identical OCR variant on the same paragraph is treated as a different slot, so the conflict is silently missed and the result reads as decided (V2). The structural address removes that dependency: identity is ordered level/label segments, containment is a relation, and a gap is explicitly `UNKNOWN` rather than a wildcard. Labels are normalized once at construction, because a label is part of the address vocabulary, not free text.

The third state is not optional. Non-blocking `POSSIBLE_CONFLICT` (V7) was measured to apply both operations silently in four scenarios, including a wholesale `REPLACE_TEXT` writing over the first; V4 does the same. A blocking conflict without a distinct status (V5) preserves the law but labels a mere unknown as a decided conflict. V6's labelled hold is the only measured shape with **zero** `provisions`/`versions` change and a visible third state. V1 keeps the bug on all current data; V3 makes everything conflict; V8 is identical to V7 because derivation yields 0/35; V9 loses H6 on old data; V11 breaks 162 tests.

H6 remains a declared residual, not a closure of text identity: it groups by address when present and by `old_text` when absent, so old unaddressed data keeps today's behaviour and addressed data does not inherit the text backdoor. `DERIVED` is recorded but unused: the honest position is that no source exists today, and a `NULL` that stays visible is better than a derivation that guesses.

## 5. RISKS

1. **Hidden unaddressed pairs.** The measured failure set is 17 units + 4 golden scenarios; after the seven migrations the unit suite is expected green. If a test outside Q4.3 fails, it is reported and the lead decides; the answer is never a text fallback or a quiet assertion edit.
2. **Operational blocking.** All current data is unaddressed. At a decision point an unaddressed pair is held and not applied until the fixture/ingestion supplies an address. This is the intended visible state, and it is why this slice is synthetic-only and not a production-readiness claim.
3. **H6 text residue.** Cross-slot `CONFLICTING_EFFECTIVE_DATES` still fires on unaddressed operations, and mixed addressed/unaddressed pairs are not grouped at all. Declared, not fixed.
4. **Label normalization limits.** Only Arabic-Indic U+0660–U+0669 are mapped; Extended Arabic-Indic (Persian) digits are not, internal whitespace is not collapsed, and `casefold()` intentionally merges Latin case. These are declared; changing them needs its own test.
5. **Identical-effect exemption on unknown slots.** Byte-identical unaddressed operations are not held (measured V6 shape). Two identical `INSERT_TEXT` operations could still double-insert; unchanged existing semantics, declared.
6. **Storage is visible but not queryable by address.** No index and no address query; only round-trip and old-DB open are in scope.
7. **Golden regeneration is one-way.** Only the four enumerated scenarios and five paths are approved; the lead must see the literal diff. A line outside it is rejected, and the old fixture is kept.
8. **`target_id` is not instrument-rooted.** A repeal-instrument does not meet a provision operation inside the instrument (pre-existing research §8 gap); this slice does not fix it.
9. **`DERIVED` is a hook, not a producer.** The provisional path is test-exercised only. Do not describe it as backfill or as derived coverage.
10. **Repeal rows stay `NULL`.** A repeal is whole-target by kind, not by stored address; old repeal rows remain visibly unaddressed. That is deliberate, but it means storage alone cannot tell a repeal's coverage.

## 6. EXECUTION CONDITIONS

### 6.1 Order (binding)

1. `domain.py` types and validation; run the focused domain tests.
2. `001_initial.sql` + `storage.py` columns, codecs, old-DB open; run storage tests.
3. `amendments.py`: delete the two helpers and the metadata labels; add `_slot_relation`, conflict constructors, H6 key, gate branch, aggregate split.
4. Recompute the caller-audit pin with `grep -n "res = commencement_of(" src/temporal_engine/amendments.py`; write the observed integer into `tests/test_step06_caller_audit.py`; no other edit in that file.
5. Migrate the seven methods in `tests/test_step07_conflicts_v2.py` per Q4.3; no assertion edits.
6. Add `tests/test_step11_slot_address.py`; run the full suite (expected Q6.3).
7. Only then regenerate the golden; inspect the literal diff against the Q4.4 table; run the legal projection check; report.
8. Lead re-runs §7 and reviews the diff. No commit, push, or PR.

### 6.2 Prohibitions

- No text fallback, no whole-slot fallback, no silent pass for unknown slots, no second conflict gate, no expanded replay result type.
- No derivation engine, no `backfill_slot_addresses`, no writer of `DERIVED`, no overwriting `EXPLICIT`.
- No `query.py`/`api.py` edit; `query.py:99` stays untouched.
- No semantic edit to STEP01–10 files beyond the lines this decision names; no commit/push/PR.
- No golden regeneration before the unit suite is green and the legal projection is proven identical; no line outside Q4.4.

### 6.3 Stop conditions

Stop and report, do not improvise, if: any test outside Q4.3 fails; the golden diff contains a path outside Q4.4; a migrated test cannot preserve its intended relation with four levels; `provisions`/`versions` differ in any scenario; the caller-audit pin cannot be recomputed cleanly; or a storage round-trip changes `None`/`()` semantics.

## 7. VALIDATION

Run in `global-law/temporal-engine`:

```bash
PYTHONPATH=src python3 -m pytest -q
# expected: 594 passed, 1 skipped, 9236 subtests passed
```

```bash
PYTHONPATH=src python3 -m pytest -q \
  tests/test_step07_conflicts_v2.py \
  tests/test_step11_slot_address.py \
  tests/test_step08_replay_golden.py \
  tests/test_step06_caller_audit.py
```

Caller-audit pin:

```bash
grep -n "res = commencement_of(" src/temporal_engine/amendments.py
# then set the observed integer in tests/test_step06_caller_audit.py ALLOWED
```

Golden legal projection (must be empty for all 19 scenarios). Back up the old fixture **before** regenerating:

```bash
cp tests/fixtures/step08_replay_golden.json /tmp/step08_replay_golden.old.json
# ... regenerate tests/fixtures/step08_replay_golden.json ...
python3 - <<'PY'
import json
old = json.load(open("/tmp/step08_replay_golden.old.json", encoding="utf-8"))
new = json.load(open("tests/fixtures/step08_replay_golden.json", encoding="utf-8"))
label_paths = {"applications", "conflicts", "detect_conflicts", "uncertainty"}
def legal(d):
    out = {k: v for k, v in d.items() if k not in label_paths}
    out["applications"] = [
        [a[0], *a[3:]] for a in d["applications"]
    ]
    return out
for name in old:
    assert legal(old[name]) == legal(new[name]), name
print("legal projection identical for", len(old), "scenarios")
PY
```

Also report: `git diff --stat`, the four scenario diffs, the new pin value, and confirmation that `git status` shows no commit and no `query.py`/`api.py` change.

I did not run the suite or the `/tmp` simulation for this decision; all counts above are the research measurements plus the 13 new tests. The lead owns the actual run before approval of Ember's report.

## 8. HUMAN APPROVAL

No owner action is required for the approved path: the work is synthetic, the gate is unchanged, and `NOT_READY_BLOCKED`/`OWNER_GATE` remain as they are. Owner approval **is** required before any of the following, and none is authorized here: any deviation from Q1–Q6; any extra golden line or extra scenario; any real-data ingestion or backfill; any production producer of `DERIVED`; any extension of the level vocabulary or label normalization; any commit, push, or PR. If the literal golden diff differs from Q4.4, the change stops at the lead, not at the owner.
