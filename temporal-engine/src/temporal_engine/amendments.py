"""Deterministic amendment replay engine.

Replays :class:`~temporal_engine.domain.AmendmentOperation` objects over base
:class:`~temporal_engine.domain.ProvisionVersion` /
:class:`~temporal_engine.domain.InstrumentVersion` records to reconstruct
temporal versions, fully on the public value objects of
:mod:`temporal_engine.domain`.

Guarantees
----------
* **Deterministic.**  Same inputs -> same outputs, byte for byte.  No wall
  clock, no randomness, no input-order dependence.  Corrections are resolved
  first (fixed point, cycle-safe); operations are then applied in a total
  order ``(known effective date, effective date, legal_order,
  source_amendment_id, operation_id, operation_type, target_id)``.  System
  time for reconstructed versions is *explicit* (``recorded_at``; default
  :data:`REPLAY_EPOCH`); nothing calls ``utc_now()``.
* **Invalid targets are reported, never silently dropped.**  Operations whose
  ``target_id`` names no known provision/instrument, or that lack required
  payload, get ``ExecutionStatus.INVALID`` + ``ValidationStatus.INVALID``.
* **Conflicts are reported, never silently resolved.**  Incompatible
  operations sharing target + effective slot, ``old_text`` mismatches,
  duplicate operation ids, and contradictory/cyclic corrections get
  ``ExecutionStatus.CONFLICT`` + :class:`ConflictStatus`; conflicting
  operations are not applied; the conflicted target's uncertainty is
  ``UncertaintyStatus.CONFLICTING_SOURCES``.
* **Missing commencement / unknown dates are explicit.**
  ``ExecutionStatus.NOT_APPLIED_UNKNOWN_DATE`` +
  ``UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE``; see
  :class:`CommencementStatus`.  Nothing is applied "just in case".
* **Evidence is preserved.**  Every operation carries evidence (enforced by
  the domain model); evidence ids are propagated; unresolved evidence ids are
  listed in ``missing_evidence``; ``UncertaintyStatus.INSUFFICIENT_EVIDENCE``.
* **Corrections replay deterministically without rewriting history.**
  ``AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT`` +
  ``corrects_operation_id`` are resolved for validation/conflicts, but the
  legal chain is built from the original operations and each known correction
  appends an overlay version linked by ``correction_of_version_id`` at the
  correction operation's own recorded time.  Correction chains are supported;
  earlier transaction-time beliefs remain reconstructable.  See
  :func:`apply_corrections` for the metadata resolver.
* No real Egyptian (or any other jurisdiction's) legal data; synthetic only.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, replace
from datetime import date, datetime
from enum import Enum
from typing import Mapping, Sequence

from .domain import (
    AmendmentInstrument,
    AmendmentOperation,
    AmendmentOperationType,
    CommencementEvent,
    ConflictResolution,
    ConflictStatus,
    DateKnowledge,
    DatePrecision,
    DEFAULT_VARIANT_KIND,
    EvidenceRecord,
    ExecutionStatus,
    InstrumentVersion,
    LegalDate,
    LegalInstrument,
    LegalInterval,
    LegalProvision,
    ProvisionVersion,
    RepealEvent,
    Reversibility,
    TransactionInterval,
    TransitionalProvision,
    UncertaintyStatus,
    ValidationStatus,
)
from .security import Approval, ApprovalRequiredError
from .temporal import (
    MIN_TRANSACTION_TIME,
    ensure_system_time,
    is_known,
    known_date,
    normalize_text,
    not_applicable_date,
    unknown_date,
)

__all__ = [
    "ConflictResolution",
    "DEFAULT_VARIANT_KIND",
    "resolve_conflict_as_authorized_reviewer",
    "AmendmentOperationType",
    "ExecutionStatus",
    "ValidationStatus",
    "ConflictStatus",
    "UncertaintyStatus",
    "CommencementStatus",
    "ValidationIssue",
    "OperationApplication",
    "AppliedOperation",
    "Conflict",
    "Correction",
    "CorrectionResolution",
    "CommencementResult",
    "ReplayedProvision",
    "ReplayResult",
    "REPLAY_EPOCH",
    "replay_amendments",
    "replay",
    "replay_operations",
    "apply_amendments",
    "apply_operation",
    "apply_operations",
    "apply_amendment",
    "apply_corrections",
    "resolve_corrections",
    "correct_operation",
    "order_operations",
    "sort_operations",
    "operation_sort_key",
    "effective_order_date",
    "detect_conflicts",
    "validate_operation",
    "is_valid_operation",
    "commencement_of",
    "ordered_operations",
]

#: Deterministic system time used for reconstructed versions when no explicit
#: ``recorded_at`` is supplied.  Never "now".
REPLAY_EPOCH: datetime = MIN_TRANSACTION_TIME

_TEXT_MUTATING = frozenset(
    {
        AmendmentOperationType.REPLACE_TEXT,
        AmendmentOperationType.INSERT_TEXT,
        AmendmentOperationType.DELETE_TEXT,
        AmendmentOperationType.RETROACTIVE_EFFECT,
    }
)

# Operation types that do not mutate provision text.
_NON_TEXT = frozenset(
    {
        AmendmentOperationType.REPEAL_PROVISION,
        AmendmentOperationType.REPEAL_INSTRUMENT,
        AmendmentOperationType.RENUMBER_PROVISION,
        AmendmentOperationType.MOVE_PROVISION,
        AmendmentOperationType.MODIFY_SCOPE,
        AmendmentOperationType.DELAY_COMMENCEMENT,
        AmendmentOperationType.SET_EFFECTIVE_DATE,
        AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
    }
)

_COMMENCEMENT_TYPES = frozenset(
    {
        AmendmentOperationType.DELAY_COMMENCEMENT,
        AmendmentOperationType.SET_EFFECTIVE_DATE,
    }
)


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class CommencementStatus(str, Enum):
    """Whether (and when) something commences.  Missing is never "in force"."""

    KNOWN = "KNOWN"
    KNOWN_COMMENCED = "KNOWN_COMMENCED"
    COMMENCED = "KNOWN_COMMENCED"
    NOT_YET_COMMENCED = "NOT_YET_COMMENCED"
    MISSING_COMMENCEMENT = "MISSING_COMMENCEMENT"
    UNKNOWN_COMMENCEMENT = "UNKNOWN_COMMENCEMENT"
    CONDITIONAL = "CONDITIONAL"
    CONFLICTING = "CONFLICTING"
    NOT_APPLICABLE = "NOT_APPLICABLE"


# ---------------------------------------------------------------------------
# Result value objects
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ValidationIssue:
    """A single validation problem."""

    code: str
    message: str
    field_name: str | None = None


@dataclass(frozen=True)
class OperationApplication:
    """Outcome of one amendment operation during replay."""

    operation_id: str
    operation_type: AmendmentOperationType
    target_id: str
    source_amendment_id: str
    status: ExecutionStatus
    validation_status: ValidationStatus
    conflict_status: ConflictStatus
    effective_date: LegalDate
    legal_order: int
    evidence_ids: tuple[str, ...]
    evidence_verified: bool
    reason: str = ""
    issues: tuple[ValidationIssue, ...] = ()
    resulting_version_id: str | None = None
    prior_version_id: str | None = None
    corrects_operation_id: str | None = None
    applied_correction_ids: tuple[str, ...] = ()
    commencement_status: CommencementStatus | None = None
    original_text_reference: str | None = None
    resulting_text_reference: str | None = None
    old_text: str | None = None
    new_text: str | None = None
    unknown_effective: bool = False

    @property
    def applied(self) -> bool:
        return self.status == ExecutionStatus.APPLIED


@dataclass(frozen=True)
class AppliedOperation:
    """A standalone :func:`apply_operation` result."""

    application: OperationApplication
    resulting_version: ProvisionVersion | None = None
    resulting_instrument_version: InstrumentVersion | None = None


@dataclass(frozen=True)
class Conflict:
    """A detected conflict; conflicting operations are not silently applied."""

    conflict_id: str
    kind: str
    target_id: str
    operation_ids: tuple[str, ...]
    description: str
    conflict_status: ConflictStatus = ConflictStatus.UNRESOLVED
    evidence_ids: tuple[str, ...] = ()
    source_amendment_ids: tuple[str, ...] = ()
    resolution: str | None = None


@dataclass(frozen=True)
class Correction:
    """A recorded correction of a previous amendment operation."""

    correction_operation_id: str
    corrects_operation_id: str
    corrected_fields: tuple[str, ...]
    previous_values: Mapping[str, str]
    corrected_values: Mapping[str, str]
    correction_relationship: str | None
    effective_date: LegalDate
    evidence_ids: tuple[str, ...]
    source_amendment_id: str
    chain: tuple[str, ...] = ()
    status: ExecutionStatus = ExecutionStatus.APPLIED
    note: str | None = None


@dataclass(frozen=True)
class CorrectionResolution:
    """Result of resolving ``CORRECT_PREVIOUS_AMENDMENT`` operations."""

    effective_operations: tuple[AmendmentOperation, ...]
    corrections: tuple[Correction, ...]
    invalid: tuple[Correction, ...] = ()
    conflicts: tuple[Conflict, ...] = ()


@dataclass(frozen=True)
class CommencementResult:
    """Commencement analysis for one target."""

    target_id: str
    status: CommencementStatus
    commencement_date: LegalDate
    condition: str | None = None
    event_ids: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()
    source_amendment_ids: tuple[str, ...] = ()
    delayed: bool = False
    retroactive: bool = False
    reason: str = ""

    @property
    def missing(self) -> bool:
        return self.status in {
            CommencementStatus.MISSING_COMMENCEMENT,
            CommencementStatus.UNKNOWN_COMMENCEMENT,
        }


@dataclass(frozen=True)
class ReplayedProvision:
    """Final reconstructed state of one provision after deterministic replay."""

    provision_id: str
    instrument_id: str
    provision_label: str
    provision_number: str | None
    provision_type: str
    container: str | None
    scope: str | None
    original_text: str
    normalized_text: str
    repealed: bool
    repeal_text: str | None
    repeal_date: LegalDate | None
    partial_repeal: bool
    version_id: str
    base_version_id: str
    applied_operation_ids: tuple[str, ...]
    conflicting_operation_ids: tuple[str, ...]
    invalid_operation_ids: tuple[str, ...]
    correction_operation_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    source_ids: tuple[str, ...]
    uncertainty: UncertaintyStatus
    version_chain: tuple[ProvisionVersion, ...]


@dataclass(frozen=True)
class ReplayResult:
    """Deterministic replay output.  Nothing is hidden; nothing is silent."""

    provisions: tuple[ReplayedProvision, ...]
    versions: tuple[ProvisionVersion, ...]
    applications: tuple[OperationApplication, ...]
    applied: tuple[OperationApplication, ...]
    invalid: tuple[OperationApplication, ...]
    unresolved: tuple[OperationApplication, ...]
    pending: tuple[OperationApplication, ...]
    conflicting: tuple[OperationApplication, ...]
    conflicts: tuple[Conflict, ...]
    corrections: tuple[Correction, ...]
    commencement: tuple[CommencementResult, ...]
    repeals: tuple[RepealEvent, ...]
    transitional: tuple[TransitionalProvision, ...]
    evidence: tuple[EvidenceRecord, ...]
    evidence_ids: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    renumbered: Mapping[str, str]
    moved: Mapping[str, str]
    scope_changes: Mapping[str, str]
    instruments_repealed: tuple[str, ...]
    uncertainty: UncertaintyStatus
    as_of_legal: date | None
    as_of_transaction: datetime | None
    recorded_at: datetime

    def provision(self, provision_id: str) -> ReplayedProvision | None:
        for p in self.provisions:
            if p.provision_id == provision_id:
                return p
        return None

    def evidence_for(self, operation_id: str) -> tuple[str, ...]:
        for a in self.applications:
            if a.operation_id == operation_id:
                return a.evidence_ids
        return ()


# ---------------------------------------------------------------------------
# Ordering + correction resolution
# ---------------------------------------------------------------------------


def effective_order_date(op: AmendmentOperation) -> LegalDate:
    """Legal date used for ordering an operation.

    Operations order by their own ``effective_date`` (when they commence).
    ``RETROACTIVE_EFFECT`` additionally applies its effect from a retroactive
    ``new_effective_date`` (used for the created version's legal start), but
    the op itself still orders by its own ``effective_date``.  Unknown dates
    never sort as if known.
    """

    return op.effective_date


def _effective_known(op: AmendmentOperation) -> bool:
    d = effective_order_date(op)
    return is_known(d) and d.value is not None


def operation_sort_key(op: AmendmentOperation) -> tuple:
    """Total deterministic ordering key."""

    d = effective_order_date(op)
    if is_known(d) and d.value is not None:
        ord_value = d.value.toordinal()
        known_rank = 0
    else:
        ord_value = 0
        known_rank = 1  # unknown dates last; they are not applied anyway
    return (
        known_rank,
        ord_value,
        op.legal_order,
        op.source_amendment_id,
        op.operation_id,
        op.operation_type.value,
        op.target_id,
    )


def order_operations(operations: Sequence[AmendmentOperation]) -> list[AmendmentOperation]:
    """Stable deterministic ordering, independent of input order."""

    return sorted(operations, key=operation_sort_key)


def sort_operations(operations: Sequence[AmendmentOperation]) -> list[AmendmentOperation]:
    return order_operations(operations)


def ordered_operations(operations: Sequence[AmendmentOperation]) -> list[AmendmentOperation]:
    return order_operations(operations)


# Correction-overridable scalar fields on AmendmentOperation.
# NOTE: a correction op's own ``operation_type`` (always
# CORRECT_PREVIOUS_AMENDMENT), ``target_id``, ``corrects_operation_id``,
# ``source_amendment_id``, ``evidence_id``/``evidence_ids``, ``legal_order``,
# ``conflict_status``, ``validation_status``, ``execution_status``,
# ``reversibility`` and ``correction_relationship`` describe the *correction*,
# not corrected values; they are NOT used to overwrite the corrected op.
# Corrected operation_type is supported via payload={"operation_type": ...};
# re-targeting via payload={"target_id": ...}; ordering via payload.
_CORRECTION_FIELDS = (
    "original_text_reference",
    "resulting_text_reference",
    "old_text",
    "new_text",
    "insert_text",
    "delete_text",
    "repeal_text",
    "new_provision_number",
    "new_container",
    "new_scope",
)

_OPERATION_FIELD_NAMES = frozenset(f.name for f in dataclasses.fields(AmendmentOperation))
_CORRECT_EFFECTIVE_FROM = "new_effective_date"  # correction overrides target effective


def _field_str(v: object) -> str:
    if v is None:
        return ""
    if isinstance(v, Enum):
        return v.value
    if isinstance(v, LegalDate):
        return v.value.isoformat() if v.value else v.knowledge.value
    return str(v)


def _correction_sort_key(c: AmendmentOperation) -> tuple:
    return (
        operation_sort_key(c),
        c.corrects_operation_id or "",
        c.operation_id,
    )


def _operation_recorded_at(op: AmendmentOperation, fallback: datetime) -> datetime:
    recorded = getattr(op, "recorded_at", None)
    if recorded is not None:
        return ensure_system_time(recorded, "operation.recorded_at")
    return fallback


def _operation_known_at(op: AmendmentOperation, fallback: datetime | None) -> datetime | None:
    """Recorded time usable for filtering, or ``None`` when unknown.

    ``fallback`` is only a known time when replay was given an explicit
    ``recorded_at``/``transaction_time``.  Deriving the fallback from an
    ``as_of_transaction`` cutoff would make filtering vacuous for legacy
    operations whose recorded time is unknown.
    """

    recorded = getattr(op, "recorded_at", None)
    if recorded is not None:
        return ensure_system_time(recorded, "operation.recorded_at")
    return fallback


def _operation_dedup_key(op: AmendmentOperation) -> tuple:
    """Total, input-order-independent key for duplicate operation ids."""

    payload_items = tuple(sorted((op.payload or {}).items()))
    try:
        normalized = replace(op, payload=dict(payload_items))
        content_key = repr(dataclasses.astuple(normalized))
    except Exception:
        content_key = repr(payload_items)
    return (
        operation_sort_key(op),
        _operation_recorded_at(op, REPLAY_EPOCH),
        content_key,
    )


def _corrected_text(
    effective_op: AmendmentOperation,
    prior_text: str,
    *,
    fallback_text: str,
    operation_type: AmendmentOperationType | None = None,
) -> str | None:
    """Derive corrected text for TASK_003B C2 without mutating the original op.

    Returns ``None`` when the corrected operation cannot be reconstructed
    safely from the text that preceded the targeted operation.
    """

    op_type = operation_type or effective_op.operation_type
    if op_type in (AmendmentOperationType.REPLACE_TEXT, AmendmentOperationType.RETROACTIVE_EFFECT):
        if effective_op.old_text is not None:
            if effective_op.old_text not in prior_text:
                return None
            return prior_text.replace(effective_op.old_text, effective_op.new_text or "")
        return effective_op.new_text if effective_op.new_text is not None else fallback_text
    if op_type == AmendmentOperationType.INSERT_TEXT:
        insert = effective_op.insert_text if effective_op.insert_text is not None else (effective_op.new_text or "")
        position = effective_op.payload.get("position") if effective_op.payload else None
        if position in ("prefix", "start"):
            return insert + prior_text
        return prior_text + insert
    if op_type == AmendmentOperationType.DELETE_TEXT:
        if effective_op.delete_text is None:
            return ""
        if effective_op.delete_text not in prior_text:
            return None
        return prior_text.replace(effective_op.delete_text, "")
    return fallback_text


def _merge_correction(target: AmendmentOperation, correction: AmendmentOperation) -> tuple[AmendmentOperation, list[str], dict[str, str], dict[str, str]]:
    """Merge ``correction`` onto ``target``.  Returns (new_target, changed, before, after)."""

    changes: dict = {}
    before: dict[str, str] = {}
    after: dict[str, str] = {}

    def consider(fname: str, current, new_value, key: str | None = None) -> None:
        if new_value is None:
            return
        k = key or fname
        if current != new_value:
            before[k] = _field_str(current)
            after[k] = _field_str(new_value)
            changes[fname] = new_value

    for fname in _CORRECTION_FIELDS:
        consider(fname, getattr(target, fname), getattr(correction, fname))

    # A correction can correct the corrected operation's effective date.
    if correction.new_effective_date is not None:
        consider("effective_date", target.effective_date, correction.new_effective_date, key="effective_date")

    # Payload keys merge over target payload; explicit payload corrections.
    merged_payload = dict(target.payload or {})
    if correction.payload and isinstance(correction.payload, Mapping):
        # reserved meta keys are not copied into target payload
        for k, v in correction.payload.items():
            if k in {"field", "corrected_field", "value", "corrected_value"}:
                continue
            if merged_payload.get(k) != v:
                before[f"payload.{k}"] = _field_str(merged_payload.get(k))
                after[f"payload.{k}"] = _field_str(v)
                merged_payload[k] = v
        # payload={"field": X, "value": Y} style correction onto a field
        fname = correction.payload.get("field") or correction.payload.get("corrected_field")
        if isinstance(fname, str) and ("value" in correction.payload or "corrected_value" in correction.payload):
            value = correction.payload.get("value", correction.payload.get("corrected_value"))
            before[fname] = _field_str(getattr(target, fname, merged_payload.get(fname)))
            after[fname] = _field_str(value)
            if fname in _OPERATION_FIELD_NAMES and fname != "payload":
                changes[fname] = value
        # payload={"operation_type": X} re-types corrected op
        if isinstance(correction.payload, Mapping) and "operation_type" in correction.payload:
            raw = correction.payload["operation_type"]
            try:
                changes["operation_type"] = AmendmentOperationType(raw)
            except ValueError:
                changes["operation_type"] = raw  # replace() will fail -> flagged invalid
        # payload={"target_id": X} re-targets corrected op
        if isinstance(correction.payload, Mapping) and "target_id" in correction.payload:
            changes["target_id"] = correction.payload["target_id"]
        if merged_payload != target.payload:
            changes["payload"] = merged_payload

    changes.setdefault("payload", merged_payload)

    # only keep keys that are real AmendmentOperation fields
    safe_changes = {k: v for k, v in changes.items() if k in _OPERATION_FIELD_NAMES}
    try:
        new_target = replace(target, **safe_changes)
    except (TypeError, ValueError):
        # Invalid corrected field values (e.g. bad enum) -> keep target; caller flags conflict.
        return target, [], before, after
    changed_fields = sorted(set(before) | set(after))
    return new_target, changed_fields, before, after


def apply_corrections(operations: Sequence[AmendmentOperation]) -> CorrectionResolution:
    """Resolve ``CORRECT_PREVIOUS_AMENDMENT`` operations deterministically.

    * Corrections target operations by ``corrects_operation_id``.
    * Unknown correction targets -> invalid correction (recorded), target
      stream unaffected.
    * Self-targeting and correction cycles -> conflict; cycle members are
      excluded from the effective stream and flagged, never silently applied.
    * Correction-on-correction chains are resolved (a correction may correct
      another correction).
    * Contradictory corrections on the same field of the same target -> both
      applied in deterministic order; the field-level conflict is flagged.
      The winner is the deterministically-last correction; never silent.
    * Correction operations themselves are not applied to provision text;
      they only modify earlier operations.  Output ordering is re-derived
      later; outputs are sorted for determinism.

    This resolver is retained for metadata/compatibility.  ``replay_amendments``
    now uses its validation/conflict results but builds the legal chain from
    the original operations and appends correction overlays afterwards, so a
    correction does not rewrite the pre-correction system belief.
    """

    ops = list(operations)
    # Duplicate operation ids: deterministic; keep first by sort key, flag.
    seen_ids: dict[str, AmendmentOperation] = {}
    duplicate_conflicts: list[Conflict] = []
    unique_ops: list[AmendmentOperation] = []
    for op in sorted(ops, key=_operation_dedup_key):
        if op.operation_id in seen_ids:
            duplicate_conflicts.append(
                Conflict(
                    conflict_id=f"duplicate-operation-id:{op.operation_id}",
                    kind="DUPLICATE_OPERATION_ID",
                    target_id=op.target_id,
                    operation_ids=(op.operation_id,),
                    description=f"duplicate operation_id {op.operation_id!r}; keeping deterministic first",
                    conflict_status=ConflictStatus.CONFLICTING_SOURCES,
                    evidence_ids=_op_evidence(op),
                    source_amendment_ids=(op.source_amendment_id,),
                )
            )
            continue
        seen_ids[op.operation_id] = op
        unique_ops.append(op)

    all_ids = set(seen_ids)
    corrections_ops = sorted(
        [o for o in unique_ops if o.operation_type == AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT],
        key=_correction_sort_key,
    )
    base_ops = [o for o in unique_ops if o.operation_type != AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT]
    corr_by_id = {c.operation_id: c for c in corrections_ops}

    invalid_corrections: list[Correction] = []
    conflicts: list[Conflict] = list(duplicate_conflicts)
    applied_corrections: list[Correction] = []
    # track field-level corrections per (target, field) to flag contradictions
    field_values: dict[tuple[str, str], list[tuple[str, str]]] = {}

    # corrected correction ids -> which corrections correct them
    correction_map: dict[str, list[AmendmentOperation]] = {}
    for c in corrections_ops:
        target = c.corrects_operation_id
        if target is None or target == "":
            invalid_corrections.append(
                Correction(
                    correction_operation_id=c.operation_id,
                    corrects_operation_id=target or "",
                    corrected_fields=(),
                    previous_values={},
                    corrected_values={},
                    correction_relationship=c.correction_relationship,
                    effective_date=c.effective_date,
                    evidence_ids=_op_evidence(c),
                    source_amendment_id=c.source_amendment_id,
                    status=ExecutionStatus.INVALID,
                    note="CORRECT_PREVIOUS_AMENDMENT requires corrects_operation_id",
                )
            )
            continue
        if target == c.operation_id:
            invalid_corrections.append(
                Correction(
                    correction_operation_id=c.operation_id,
                    corrects_operation_id=target,
                    corrected_fields=(),
                    previous_values={},
                    corrected_values={},
                    correction_relationship=c.correction_relationship,
                    effective_date=c.effective_date,
                    evidence_ids=_op_evidence(c),
                    source_amendment_id=c.source_amendment_id,
                    status=ExecutionStatus.INVALID,
                    note="correction cannot correct itself",
                )
            )
            continue
        if target not in all_ids:
            invalid_corrections.append(
                Correction(
                    correction_operation_id=c.operation_id,
                    corrects_operation_id=target,
                    corrected_fields=(),
                    previous_values={},
                    corrected_values={},
                    correction_relationship=c.correction_relationship,
                    effective_date=c.effective_date,
                    evidence_ids=_op_evidence(c),
                    source_amendment_id=c.source_amendment_id,
                    status=ExecutionStatus.INVALID,
                    note=f"correction target {target!r} not found; invalid correction target",
                )
            )
            continue
        correction_map.setdefault(target, []).append(c)

    # Resolve effective correction ops (corrections on corrections), cycle-safe.
    resolved_corr: dict[str, AmendmentOperation] = {}
    cycle_members: set[str] = set()

    def resolve_correction(cid: str, visiting: frozenset[str]) -> AmendmentOperation:
        if cid in resolved_corr:
            return resolved_corr[cid]
        c = corr_by_id[cid]
        if cid in visiting:
            cycle_members.update(visiting | {cid})
            return c
        cur = c
        incoming = sorted(correction_map.get(cid, []), key=_correction_sort_key)
        for inc in incoming:
            if inc.operation_id == cid:
                continue
            inc_resolved = resolve_correction(inc.operation_id, visiting | {cid})
            merged, changed, before, after = _merge_correction(cur, inc_resolved)
            cur = merged
            # correction-on-correction is itself recorded
            applied_corrections.append(
                Correction(
                    correction_operation_id=inc.operation_id,
                    corrects_operation_id=cid,
                    corrected_fields=tuple(changed),
                    previous_values=before,
                    corrected_values=after,
                    correction_relationship=inc_resolved.correction_relationship,
                    effective_date=inc_resolved.effective_date,
                    evidence_ids=_op_evidence(inc_resolved),
                    source_amendment_id=inc_resolved.source_amendment_id,
                    chain=(cid, inc.operation_id),
                    status=ExecutionStatus.APPLIED,
                    note="correction on correction",
                )
            )
        resolved_corr[cid] = cur
        return cur

    for c in corrections_ops:
        if c.operation_id in {x.correction_operation_id for x in invalid_corrections}:
            continue
        resolve_correction(c.operation_id, frozenset())

    if cycle_members:
        conflicts.append(
            Conflict(
                conflict_id="correction-cycle",
                kind="CORRECTION_CYCLE",
                target_id="",
                operation_ids=tuple(sorted(cycle_members)),
                description="cycle in correction-on-correction references; corrections not applied",
                conflict_status=ConflictStatus.UNRESOLVED,
            )
        )

    # Apply corrections to base (non-correction) operations.
    effective: dict[str, AmendmentOperation] = {o.operation_id: o for o in base_ops}
    originals: dict[str, AmendmentOperation] = {o.operation_id: o for o in base_ops}

    for target_id in sorted(list(correction_map.keys())):
        if target_id in cycle_members:
            continue
        # if the target is itself a correction, it's handled inside resolve_correction;
        # corrections on corrections don't directly alter a base op here.
        if target_id in corr_by_id and target_id not in effective:
            continue
        if target_id not in effective:
            continue
        cur = effective[target_id]
        chain: list[str] = []
        incoming = sorted(correction_map.get(target_id, []), key=_correction_sort_key)
        for inc in incoming:
            inc_id = inc.operation_id
            if inc_id in cycle_members:
                continue
            inc_resolved = resolved_corr.get(inc_id, inc)
            merged, changed, before, after = _merge_correction(cur, inc_resolved)
            cur = merged
            chain.append(inc_id)
            applied_corrections.append(
                Correction(
                    correction_operation_id=inc_id,
                    corrects_operation_id=target_id,
                    corrected_fields=tuple(changed),
                    previous_values=before,
                    corrected_values=after,
                    correction_relationship=inc_resolved.correction_relationship,
                    effective_date=inc_resolved.effective_date,
                    evidence_ids=_op_evidence(inc_resolved),
                    source_amendment_id=inc_resolved.source_amendment_id,
                    chain=tuple(chain),
                    status=ExecutionStatus.APPLIED,
                )
            )
            for f in changed:
                key = (target_id, f)
                field_values.setdefault(key, []).append((inc_id, after.get(f, "")))
        effective[target_id] = cur

    # Flag contradictory corrections on same field of same target.
    for (target_id, fname), vals in sorted(field_values.items()):
        distinct = sorted({v for _, v in vals})
        if len(distinct) > 1:
            ids = tuple(sorted(cid for cid, _ in vals))
            conflicts.append(
                Conflict(
                    conflict_id=f"correction-conflict:{target_id}:{fname}",
                    kind="CONTRADICTORY_CORRECTIONS",
                    target_id=target_id,
                    operation_ids=ids,
                    description=f"conflicting corrections on {fname} of {target_id!r}: {distinct}; deterministic last applied",
                    conflict_status=ConflictStatus.CONFLICTING_SOURCES,
                )
            )

    effective_ops = tuple(sorted(effective.values(), key=operation_sort_key))
    corrections_sorted = tuple(sorted(applied_corrections, key=lambda c: (c.corrects_operation_id, c.correction_operation_id)))
    invalid_sorted = tuple(sorted(invalid_corrections, key=lambda c: c.correction_operation_id))
    conflicts_sorted = tuple(sorted(conflicts, key=lambda c: c.conflict_id))
    return CorrectionResolution(
        effective_operations=effective_ops,
        corrections=corrections_sorted,
        invalid=invalid_sorted,
        conflicts=conflicts_sorted,
    )


def resolve_corrections(operations: Sequence[AmendmentOperation]) -> CorrectionResolution:
    return apply_corrections(operations)


def correct_operation(
    operation: AmendmentOperation,
    correction: AmendmentOperation,
) -> tuple[AmendmentOperation, Correction]:
    """Apply a single correction operation to ``operation``."""

    res = apply_corrections([operation, correction])
    merged = next((o for o in res.effective_operations if o.operation_id == operation.operation_id), operation)
    corr = res.corrections[0] if res.corrections else Correction(
        correction_operation_id=correction.operation_id,
        corrects_operation_id=operation.operation_id,
        corrected_fields=(),
        previous_values={},
        corrected_values={},
        correction_relationship=correction.correction_relationship,
        effective_date=correction.effective_date,
        evidence_ids=_op_evidence(correction),
        source_amendment_id=correction.source_amendment_id,
        status=ExecutionStatus.INVALID,
    )
    return merged, corr


# ---------------------------------------------------------------------------
# Evidence
# ---------------------------------------------------------------------------


def _is_nonempty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _op_evidence(op: AmendmentOperation) -> tuple[str, ...]:
    ids: list[str] = []
    if op.evidence_id:
        ids.append(op.evidence_id)
    ids.extend(op.evidence_ids)
    # deterministic, de-duplicated, preserve no order assumptions
    return tuple(sorted(set(ids)))


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def validate_operation(
    op: AmendmentOperation,
    known_targets: Sequence[str] = (),
    known_instruments: Sequence[str] = (),
    known_evidence: Sequence[str] = (),
    known_operations: Sequence[str] = (),
    require_known_effective_date: bool = False,
) -> tuple[ValidationIssue, ...]:
    """Validate one operation.  Returns issues; empty tuple = valid.

    Invalid targets (``target_id`` not among known provisions/instruments,
    depending on operation type), missing required payload, unknown operation
    evidence (when a known-evidence set is supplied), and unknown effective
    dates are reported; nothing is silently accepted.
    """

    issues: list[ValidationIssue] = []
    t = op.operation_type

    if not op.operation_id:
        issues.append(ValidationIssue("MISSING_OPERATION_ID", "operation_id is required", "operation_id"))
    if not op.target_id:
        issues.append(ValidationIssue("INVALID_TARGET", "target_id is required", "target_id"))
    if not op.source_amendment_id:
        issues.append(ValidationIssue("MISSING_SOURCE_AMENDMENT", "source_amendment_id is required", "source_amendment_id"))
    if not op.evidence_id and not op.evidence_ids:
        issues.append(ValidationIssue("MISSING_EVIDENCE", "operation requires evidence reference", "evidence_id"))

    known_provs = set(known_targets)
    known_instr = set(known_instruments)

    # Target-kind + existence checks.
    if op.target_id:
        if t == AmendmentOperationType.REPEAL_INSTRUMENT:
            if known_instr and op.target_id not in known_instr and op.target_id not in known_provs:
                issues.append(ValidationIssue("INVALID_TARGET", f"unknown instrument target {op.target_id!r}", "target_id"))
        elif t in _COMMENCEMENT_TYPES:
            if (known_instr or known_provs) and op.target_id not in known_instr and op.target_id not in known_provs:
                issues.append(ValidationIssue("INVALID_TARGET", f"unknown commencement target {op.target_id!r}", "target_id"))
        elif t == AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT:
            if known_operations and (op.corrects_operation_id or "") not in set(known_operations):
                issues.append(ValidationIssue("INVALID_TARGET", f"unknown correction target {op.corrects_operation_id!r}", "corrects_operation_id"))
        else:
            if (known_provs or known_instr) and op.target_id not in known_provs and op.target_id not in known_instr:
                issues.append(ValidationIssue("INVALID_TARGET", f"unknown target {op.target_id!r}", "target_id"))

    # Correction requirements.
    if t == AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT:
        if not op.corrects_operation_id:
            issues.append(ValidationIssue("MISSING_CORRECTS_OPERATION_ID", "CORRECT_PREVIOUS_AMENDMENT requires corrects_operation_id", "corrects_operation_id"))
        elif op.corrects_operation_id == op.operation_id:
            issues.append(ValidationIssue("INVALID_TARGET", "correction cannot correct itself", "corrects_operation_id"))

    # Payload requirements per type.
    if t == AmendmentOperationType.REPLACE_TEXT and op.new_text is None:
        issues.append(ValidationIssue("MISSING_NEW_TEXT", "REPLACE_TEXT requires new_text", "new_text"))
    if t == AmendmentOperationType.INSERT_TEXT and (op.insert_text is None and op.new_text is None):
        issues.append(ValidationIssue("MISSING_INSERT_TEXT", "INSERT_TEXT requires insert_text or new_text", "insert_text"))
    if t == AmendmentOperationType.RETROACTIVE_EFFECT and op.new_text is None and not op.payload:
        issues.append(ValidationIssue("MISSING_RETROACTIVE_PAYLOAD", "RETROACTIVE_EFFECT requires new_text or payload", "new_text"))
    if t == AmendmentOperationType.RENUMBER_PROVISION and not _is_nonempty_str(op.new_provision_number):
        issues.append(ValidationIssue("MISSING_NEW_PROVISION_NUMBER", "RENUMBER_PROVISION requires new_provision_number", "new_provision_number"))
    if t == AmendmentOperationType.MOVE_PROVISION and not _is_nonempty_str(op.new_container) and not _is_nonempty_str(op.new_scope):
        issues.append(ValidationIssue("MISSING_NEW_CONTAINER", "MOVE_PROVISION requires new_container or new_scope", "new_container"))
    if t == AmendmentOperationType.MODIFY_SCOPE and not _is_nonempty_str(op.new_scope):
        issues.append(ValidationIssue("MISSING_NEW_SCOPE", "MODIFY_SCOPE requires new_scope", "new_scope"))
    if t in _COMMENCEMENT_TYPES and op.new_effective_date is None and not op.payload:
        issues.append(ValidationIssue("MISSING_NEW_EFFECTIVE_DATE", f"{t.value} requires new_effective_date", "new_effective_date"))

    # Evidence resolution.
    if known_evidence:
        known = set(known_evidence)
        for eid in _op_evidence(op):
            if eid not in known:
                issues.append(ValidationIssue("UNKNOWN_EVIDENCE", f"evidence {eid!r} not found", "evidence_id"))

    # Unknown effective date.
    if require_known_effective_date and not _effective_known(op):
        issues.append(ValidationIssue("UNKNOWN_EFFECTIVE_DATE", "effective date is unknown", "effective_date"))

    return tuple(issues)


def is_valid_operation(op: AmendmentOperation, **kwargs) -> bool:
    return not validate_operation(op, **kwargs)


# ---------------------------------------------------------------------------
# Conflict detection
# ---------------------------------------------------------------------------


def _op_conflict_signature(op: AmendmentOperation) -> tuple:
    """What makes two same-slot operations incompatible."""

    return (
        op.operation_type.value,
        op.new_text,
        op.insert_text,
        op.delete_text,
        op.old_text,
        op.repeal_text,
        op.new_provision_number,
        op.new_container,
        op.new_scope,
        op.new_effective_date.value.isoformat() if (op.new_effective_date and op.new_effective_date.value) else None,
        tuple(sorted(op.payload.items())),
    )


def _compatible(a: AmendmentOperation, b: AmendmentOperation) -> bool:
    if a.operation_id == b.operation_id:
        return True
    # repeal vs anything mutating same target in same slot -> incompatible
    repeals = {AmendmentOperationType.REPEAL_PROVISION, AmendmentOperationType.REPEAL_INSTRUMENT}
    if (a.operation_type in repeals) != (b.operation_type in repeals):
        return False
    if a.operation_type in repeals and b.operation_type in repeals:
        return True
    if a.operation_type != b.operation_type:
        return False
    return _op_conflict_signature(a) == _op_conflict_signature(b)


def detect_conflicts(operations: Sequence[AmendmentOperation]) -> tuple[Conflict, ...]:
    """Detect conflicts among operations (same target + same effective slot)."""

    conflicts: list[Conflict] = []
    slots: dict[tuple[str, int, int], list[AmendmentOperation]] = {}
    ordered_ops = order_operations(operations)
    for op in ordered_ops:
        if op.operation_type in _COMMENCEMENT_TYPES or op.operation_type == AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT:
            continue
        if not _effective_known(op):
            continue  # unknown-date ops are unresolved, not silently conflicting
        d = effective_order_date(op)
        assert d.value is not None
        slot = (op.target_id, d.value.toordinal(), op.legal_order)
        slots.setdefault(slot, []).append(op)

    for (target_id, ordinal, legal_order), group in sorted(slots.items()):
        if len(group) < 2:
            continue
        # pairwise incompatibility
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                if not _compatible(a, b):
                    ids = tuple(sorted((a.operation_id, b.operation_id)))
                    conflicts.append(
                        Conflict(
                            conflict_id=f"same-slot:{target_id}:{ordinal}:{legal_order}:{ids[0]}:{ids[1]}",
                            kind="SAME_SLOT_INCOMPATIBLE",
                            target_id=target_id,
                            operation_ids=ids,
                            description=(
                                f"incompatible operations {ids[0]!r} and {ids[1]!r} on target {target_id!r} "
                                f"at same effective slot; neither applied"
                            ),
                            conflict_status=ConflictStatus.CONFLICTING_SOURCES,
                            evidence_ids=tuple(sorted(set(_op_evidence(a) + _op_evidence(b)))),
                            source_amendment_ids=tuple(sorted({a.source_amendment_id, b.source_amendment_id})),
                        )
                    )

    # H6: two REPLACE_TEXT operations at different effective dates that both
    # claim to transform the same baseline old_text into different results are
    # alternate successors to that baseline, not a coherent legal sequence.
    baseline_groups: dict[tuple[str, int, str], list[AmendmentOperation]] = {}
    for op in ordered_ops:
        if op.operation_type != AmendmentOperationType.REPLACE_TEXT:
            continue
        if op.old_text is None or not _effective_known(op):
            continue
        baseline_groups.setdefault((op.target_id, op.legal_order, op.old_text), []).append(op)
    for (target_id, legal_order, _old_text), group in sorted(baseline_groups.items()):
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                da, db = effective_order_date(a), effective_order_date(b)
                if da.value is None or db.value is None or da.value == db.value:
                    continue
                if a.new_text == b.new_text:
                    continue
                ids = tuple(sorted((a.operation_id, b.operation_id)))
                conflicts.append(
                    Conflict(
                        conflict_id=f"cross-slot-baseline:{target_id}:{legal_order}:{ids[0]}:{ids[1]}",
                        kind="CONFLICTING_EFFECTIVE_DATES",
                        target_id=target_id,
                        operation_ids=ids,
                        description=(
                            f"operations {ids[0]!r} and {ids[1]!r} claim alternate replacements "
                            f"of the same baseline text on target {target_id!r} at different effective dates"
                        ),
                        conflict_status=ConflictStatus.CONFLICTING_SOURCES,
                        evidence_ids=tuple(sorted(set(_op_evidence(a) + _op_evidence(b)))),
                        source_amendment_ids=tuple(sorted({a.source_amendment_id, b.source_amendment_id})),
                    )
                )
    return tuple(sorted(conflicts, key=lambda c: c.conflict_id))


def resolve_conflict_as_authorized_reviewer(
    conflict: Conflict,
    *,
    reviewer_id: str,
    reviewer_authority: str,
    reviewer_role: str,
    rationale: str,
    evidence_refs: Sequence[str],
    source_versions: Sequence[str],
    approval: Approval,
    resolved_at: datetime,
) -> tuple[Conflict, ConflictResolution]:
    """Resolve a conflict through an authorized human reviewer.

    OD-LEGAL-001..006: resolution is explicit, attributed, and gated by a
    valid ``Approval`` for the ``resolve_conflict`` action on this conflict.
    The system never resolves conflicts automatically and never lets an
    arbitrary actor self-approve: the approval actor must be the reviewer
    and must carry the recorded authority.
    """
    if conflict.conflict_status in (
        ConflictStatus.RESOLVED_BY_AUTHORIZED_REVIEWER,
        ConflictStatus.RESOLVED_BY_OWNER,
    ):
        raise ValueError(
            f"conflict {conflict.conflict_id} already has resolution status "
            f"{conflict.conflict_status.value}"
        )
    if approval.actor != reviewer_id:
        raise ApprovalRequiredError(
            "approval actor must be the reviewer resolving the conflict"
        )
    approval.require(
        action="resolve_conflict",
        target_id=conflict.conflict_id,
        require_scope=reviewer_authority,
        now=resolved_at,  # A3: expiry checked at resolution time, not wall-clock
    )
    # A5: no wildcard scope; approval scope must match reviewer authority,
    # and a non-empty approval_id is mandatory for the audit trail.
    if approval.scope == "*" or approval.scope != reviewer_authority:
        raise ApprovalRequiredError(
            "approval scope must exactly match reviewer authority (no wildcard)"
        )
    if not approval.approval_id:
        raise ApprovalRequiredError("approval_id is required")
    if not reviewer_role.strip() or not reviewer_authority.strip():
        raise ValueError("reviewer role and authority are required")
    if not rationale.strip():
        raise ValueError("resolution rationale is required")
    if not evidence_refs:
        raise ValueError("at least one evidence reference is required")
    if not source_versions:
        raise ValueError("at least one source version is required")

    resolution = ConflictResolution(
        resolution_id=f"resolution-{conflict.conflict_id}",
        conflict_id=conflict.conflict_id,
        reviewer_id=reviewer_id,
        reviewer_authority=reviewer_authority,
        reviewer_role=reviewer_role,
        resolved_at=resolved_at,
        rationale=rationale,
        evidence_refs=tuple(evidence_refs),
        source_versions=tuple(source_versions),
        previous_status=conflict.conflict_status,
        approval_id=approval.approval_id,
    )
    resolved = replace(
        conflict,
        conflict_status=ConflictStatus.RESOLVED_BY_AUTHORIZED_REVIEWER,
        resolution=resolution.resolution_id,
    )
    return resolved, resolution


# ---------------------------------------------------------------------------
# Commencement
# ---------------------------------------------------------------------------


def _legal_date_kind(d: LegalDate) -> CommencementStatus:
    if d.knowledge == DateKnowledge.KNOWN and d.value is not None:
        return CommencementStatus.KNOWN_COMMENCED
    if d.knowledge == DateKnowledge.UNKNOWN:
        return CommencementStatus.UNKNOWN_COMMENCEMENT
    if d.knowledge == DateKnowledge.NOT_APPLICABLE:
        return CommencementStatus.NOT_APPLICABLE
    if d.knowledge == DateKnowledge.BEFORE_RECORD:
        return CommencementStatus.KNOWN_COMMENCED
    if d.knowledge == DateKnowledge.CONFLICTING:
        return CommencementStatus.CONFLICTING
    if d.knowledge == DateKnowledge.CONDITIONAL:
        return CommencementStatus.CONDITIONAL
    return CommencementStatus.UNKNOWN_COMMENCEMENT


def _commencement_gate(
    target_id: str,
    operations: Sequence[AmendmentOperation],
    commencements: Sequence[CommencementEvent],
    *,
    known_at: datetime | None = None,
) -> tuple[CommencementStatus | None, LegalDate | None, datetime | None]:
    """Earliest/latest safe commencement gate for text operations on a target.

    Only explicit commencement events and honourable DELAY/SET operations for
    the target participate.  When ``known_at`` is given, delay operations
    recorded after it (or with a non-pending/invalid/conflicted input status)
    do not gate yet.  A conditional/conflicting/unknown commencement date
    fails closed (returned status, no date); with several known delay/set
    dates the latest is the safe gate (text cannot commence before it).
    """

    known_dates: list[LegalDate] = []
    known_recorded: list[datetime] = []
    bad_status: CommencementStatus | None = None

    def _consider(d: LegalDate | None) -> None:
        nonlocal bad_status
        if d is None:
            bad_status = CommencementStatus.UNKNOWN_COMMENCEMENT
            return
        kind = _legal_date_kind(d)
        if kind == CommencementStatus.KNOWN_COMMENCED:
            known_dates.append(d)
            return
        # Conflicting dominates conditional, which dominates unknown.
        rank = {
            CommencementStatus.UNKNOWN_COMMENCEMENT: 0,
            CommencementStatus.CONDITIONAL: 1,
            CommencementStatus.CONFLICTING: 2,
        }
        if kind in rank and (
            bad_status is None or rank[kind] > rank.get(bad_status, -1)  # type: ignore[arg-type]
        ):
            bad_status = kind

    for ev in commencements:
        if ev.target_id == target_id:
            _consider(None if ev.unknown_date else ev.commencement_date)
    for op in operations:
        if op.target_id != target_id or op.operation_type not in _COMMENCEMENT_TYPES:
            continue
        if op.execution_status != ExecutionStatus.PENDING:
            continue
        if op.validation_status == ValidationStatus.INVALID:
            continue
        if op.conflict_status in {ConflictStatus.CONFLICTING_SOURCES, ConflictStatus.UNRESOLVED}:
            continue
        op_recorded = getattr(op, "recorded_at", None)
        if known_at is not None and op_recorded is not None and ensure_system_time(op_recorded) > known_at:
            continue
        if op_recorded is not None:
            known_recorded.append(ensure_system_time(op_recorded))
        _consider(op.new_effective_date)

    if bad_status is not None:
        return bad_status, None, (max(known_recorded) if known_recorded else None)
    if known_dates:
        chosen = max(known_dates, key=lambda d: d.value or date.min)
        return CommencementStatus.KNOWN_COMMENCED, chosen, (max(known_recorded) if known_recorded else None)
    return None, None, None


def commencement_of(
    target_id: str,
    *,
    instrument: LegalInstrument | None = None,
    amendment: AmendmentInstrument | None = None,
    commencements: Sequence[CommencementEvent] = (),
    operations: Sequence[AmendmentOperation] = (),
    amendments: Sequence[AmendmentInstrument] = (),
    instruments: Sequence[LegalInstrument] = (),
    as_of_legal: date | None = None,
) -> CommencementResult:
    """Determine commencement status for ``target_id``.  Missing is explicit.

    Precedence (deterministic): explicit :class:`CommencementEvent`s, then
    ``SET_EFFECTIVE_DATE``/``DELAY_COMMENCEMENT`` operations, then
    :class:`LegalInstrument`/:class:`AmendmentInstrument` fields.  Conflicting
    sources -> ``CommencementStatus.CONFLICTING``.  Nothing -> ``MISSING_COMMENCEMENT``.
    """

    evidence_ids: list[str] = []
    source_amendments: list[str] = []
    event_ids: list[str] = []
    delayed = False
    retroactive = False
    conditions: list[str] = []

    known_dates: list[LegalDate] = []
    missing_flag = False
    conditional_flag = False
    conflicting_flag = False
    npa_flag = False

    # 1. explicit commencement events for this target
    for ev in sorted(
        [e for e in commencements if e.target_id == target_id],
        key=lambda e: (e.event_id,),
    ):
        event_ids.append(ev.event_id)
        if ev.evidence_id:
            evidence_ids.append(ev.evidence_id)
        if ev.source_amendment_id:
            source_amendments.append(ev.source_amendment_id)
        if ev.condition:
            conditions.append(ev.condition)
            conditional_flag = True
        if ev.unknown_date:
            missing_flag = True
            continue
        kind = _legal_date_kind(ev.commencement_date)
        if kind == CommencementStatus.KNOWN_COMMENCED:
            known_dates.append(ev.commencement_date)
        elif kind == CommencementStatus.NOT_APPLICABLE:
            npa_flag = True
        elif kind == CommencementStatus.CONFLICTING:
            conflicting_flag = True
        elif kind == CommencementStatus.CONDITIONAL:
            conditional_flag = True
        else:
            missing_flag = True

    # 2. commencement-affecting operations
    for op in order_operations([o for o in operations if o.target_id == target_id and o.operation_type in _COMMENCEMENT_TYPES]):
        source_amendments.append(op.source_amendment_id)
        evidence_ids.extend(_op_evidence(op))
        if op.operation_type == AmendmentOperationType.DELAY_COMMENCEMENT:
            delayed = True
        nd = op.new_effective_date
        if nd is None:
            missing_flag = True
            continue
        kind = _legal_date_kind(nd)
        if kind == CommencementStatus.KNOWN_COMMENCED:
            known_dates.append(nd)
        elif kind == CommencementStatus.CONDITIONAL:
            conditional_flag = True
        elif kind == CommencementStatus.CONFLICTING:
            conflicting_flag = True
        elif kind == CommencementStatus.NOT_APPLICABLE:
            npa_flag = True
        else:
            missing_flag = True

    # 3. instrument / amendment fields
    inst = instrument
    if inst is None:
        inst = next((i for i in instruments if i.instrument_id == target_id), None)
    if inst is not None:
        # pick a concrete commencement/effective date if known; prefer commencement_date
        for d in (inst.commencement_date, inst.effective_date):
            kind = _legal_date_kind(d)
            if kind == CommencementStatus.KNOWN_COMMENCED:
                known_dates.append(d)
                break
            if kind == CommencementStatus.NOT_APPLICABLE:
                npa_flag = True
            elif kind == CommencementStatus.CONFLICTING:
                conflicting_flag = True
            elif kind == CommencementStatus.CONDITIONAL:
                conditional_flag = True
        # unknown instrument dates -> missing only if nothing else known
    am = amendment
    if am is None:
        am = next((a for a in amendments if a.amendment_id == target_id), None)
    if am is not None:
        if am.source_id:
            source_amendments.append(am.source_id)
        evidence_ids.extend(am.evidence_ids)
        kind = _legal_date_kind(am.effective_date)
        if kind == CommencementStatus.KNOWN_COMMENCED:
            known_dates.append(am.effective_date)
        elif kind == CommencementStatus.CONFLICTING:
            conflicting_flag = True
        elif kind == CommencementStatus.CONDITIONAL:
            conditional_flag = True
        elif kind == CommencementStatus.NOT_APPLICABLE:
            npa_flag = True
        else:
            missing_flag = True

    # 4. retroactive effect operations targeting this target
    for op in operations:
        if op.target_id == target_id and op.operation_type == AmendmentOperationType.RETROACTIVE_EFFECT:
            retroactive = True

    # resolve status
    evidence = tuple(sorted(set(evidence_ids)))
    sources = tuple(sorted(set(source_amendments)))
    events = tuple(sorted(set(event_ids)))
    condition = conditions[0] if conditions else None

    # conflicting concrete dates among sources
    distinct_known = {d.value for d in known_dates if d.value is not None}
    if conflicting_flag or len(distinct_known) > 1:
        return CommencementResult(
            target_id=target_id,
            status=CommencementStatus.CONFLICTING,
            commencement_date=_conflicting_legal_date(),
            condition=condition,
            event_ids=events,
            evidence_ids=evidence,
            source_amendment_ids=sources,
            delayed=delayed,
            retroactive=retroactive,
            reason="conflicting commencement information",
        )

    if known_dates:
        # earliest known commencement wins deterministically
        known_dates.sort(key=lambda d: (d.value is None, d.value or date.max))
        chosen = known_dates[0]
        assert chosen.value is not None
        if as_of_legal is not None and chosen.value > as_of_legal:
            status = CommencementStatus.NOT_YET_COMMENCED
        else:
            status = CommencementStatus.KNOWN_COMMENCED
        return CommencementResult(
            target_id=target_id,
            status=status,
            commencement_date=chosen,
            condition=condition,
            event_ids=events,
            evidence_ids=evidence,
            source_amendment_ids=sources,
            delayed=delayed,
            retroactive=retroactive,
            reason="known commencement date" if status == CommencementStatus.KNOWN_COMMENCED else "commencement after as_of_legal",
        )

    if npa_flag:
        return CommencementResult(
            target_id=target_id,
            status=CommencementStatus.NOT_APPLICABLE,
            commencement_date=not_applicable_date(),
            condition=condition,
            event_ids=events,
            evidence_ids=evidence,
            source_amendment_ids=sources,
            delayed=delayed,
            retroactive=retroactive,
        )

    if conditional_flag or condition is not None:
        return CommencementResult(
            target_id=target_id,
            status=CommencementStatus.CONDITIONAL,
            commencement_date=_conditional_legal_date(condition),
            condition=condition,
            event_ids=events,
            evidence_ids=evidence,
            source_amendment_ids=sources,
            delayed=delayed,
            retroactive=retroactive,
            reason="commencement conditional",
        )

    if missing_flag:
        return CommencementResult(
            target_id=target_id,
            status=CommencementStatus.MISSING_COMMENCEMENT,
            commencement_date=unknown_date(),
            condition=condition,
            event_ids=events,
            evidence_ids=evidence,
            source_amendment_ids=sources,
            delayed=delayed,
            retroactive=retroactive,
            reason="commencement date unknown",
        )

    return CommencementResult(
        target_id=target_id,
        status=CommencementStatus.MISSING_COMMENCEMENT,
        commencement_date=unknown_date(original_text="no commencement information"),
        condition=condition,
        event_ids=events,
        evidence_ids=evidence,
        source_amendment_ids=sources,
        delayed=delayed,
        retroactive=retroactive,
        reason="no commencement information found; missing commencement is not 'in force'",
    )


def _conflicting_legal_date(original_text: str | None = None) -> LegalDate:
    return LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.CONFLICTING, original_text=original_text)


def _conditional_legal_date(condition: str | None = None) -> LegalDate:
    return LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.CONDITIONAL, uncertainty=condition, original_text=condition)


# ---------------------------------------------------------------------------
# Repeal conversion
# ---------------------------------------------------------------------------


def _repeal_event_to_operation(
    ev: RepealEvent,
    known_instruments: set[str],
) -> AmendmentOperation:
    target_is_instrument = ev.target_id in known_instruments
    op_type = AmendmentOperationType.REPEAL_INSTRUMENT if target_is_instrument else AmendmentOperationType.REPEAL_PROVISION
    payload = {"partial": "true"} if ev.partial else {}
    if ev.affected_text_reference:
        payload["affected_text_reference"] = ev.affected_text_reference
    return AmendmentOperation(
        operation_id=ev.event_id,
        operation_type=op_type,
        target_id=ev.target_id,
        source_amendment_id=ev.source_amendment_id,
        evidence_id=ev.evidence_id or f"repeal-event:{ev.event_id}",
        effective_date=ev.repeal_date,
        original_text_reference=ev.affected_text_reference,
        resulting_text_reference=None,
        repeal_text=None,
        payload=payload,
        reversibility=Reversibility.UNKNOWN,
    )


# ---------------------------------------------------------------------------
# Provision state
# ---------------------------------------------------------------------------


@dataclass
class _ProvisionState:
    provision_id: str
    instrument_id: str
    provision_label: str
    provision_number: str | None
    provision_type: str
    container: str | None
    scope: str | None
    original_text: str
    normalized_text: str
    repealed: bool
    repeal_text: str | None
    repeal_date: LegalDate | None
    partial_repeal: bool
    source_id: str
    evidence_ids: list
    source_ids: list
    unknown_fields: list
    base_version_id: str
    current_version_id: str
    chain: list  # list[ProvisionVersion]
    applied_operation_ids: list
    conflicting_operation_ids: list
    invalid_operation_ids: list
    correction_operation_ids: list
    has_baseline: bool = True
    uncertainty_rank: int = 0
    conflicted: bool = False


def _version_from_base_proposal(
    provision: LegalProvision,
    *,
    recorded_at: datetime,
    source_id: str,
) -> ProvisionVersion:
    """Register a known provision with empty baseline text as a base version."""

    return ProvisionVersion(
        version_id=f"{provision.provision_id}@base",
        provision_id=provision.provision_id,
        original_text="",
        normalized_text="",
        legal_interval=LegalInterval(start=unknown_date(), end=not_applicable_date()),
        transaction=TransactionInterval(recorded_at=recorded_at),
        source_id=source_id,
        evidence_ids=tuple(provision.source_ids),
    )


# ---------------------------------------------------------------------------
# Replay
# ---------------------------------------------------------------------------

_UNCERTAINTY_RANK = {
    UncertaintyStatus.EXACT: 0,
    UncertaintyStatus.PARTIALLY_RECONSTRUCTED: 1,
    UncertaintyStatus.INSUFFICIENT_EVIDENCE: 2,
    UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE: 3,
    UncertaintyStatus.MISSING_BASELINE_TEXT: 3,
    UncertaintyStatus.UNRESOLVED_AMENDMENT: 4,
    UncertaintyStatus.CONFLICTING_SOURCES: 5,
}


def _bump(state: _ProvisionState, status: UncertaintyStatus) -> None:
    rank = _UNCERTAINTY_RANK.get(status, 1)
    if rank > state.uncertainty_rank:
        state.uncertainty_rank = rank
        state._uncertainty = status  # type: ignore[attr-defined]


def _state_uncertainty(state: _ProvisionState) -> UncertaintyStatus:
    return getattr(state, "_uncertainty", UncertaintyStatus.EXACT)


def _close_and_append_version(
    state: _ProvisionState,
    op: AmendmentOperation,
    recorded_at: datetime,
    effective: LegalDate,
    *,
    original_text: str | None = None,
    repealed: bool | None = None,
    repeal_text: str | None = None,
    version_suffix: str = "",
    correction_of_version_id: str | None = None,
    exact_recorded_at: bool = False,
) -> ProvisionVersion:
    """Close current version (immutable copy) and append reconstructed version."""

    # close previous version on legal + transaction timelines with a copy
    rec = recorded_at
    if state.chain:
        prev = state.chain[-1]
        # Fallback replay times are clamped to the previous legal version so a
        # default epoch cannot make a version precede its baseline.  An
        # operation's explicit recorded time is stamped faithfully instead;
        # transaction-time filtering, not clamping, decides visibility.
        rec = recorded_at if exact_recorded_at else max(recorded_at, prev.transaction.recorded_at)
        # C1: appending a new *legal-period* version must NOT transaction-close
        # `prev`; preserve its transaction interval so intermediate states remain
        # reconstructable on system time. Close only the LEGAL interval end.
        closed = replace(
            prev,
            legal_interval=LegalInterval(
                start=prev.legal_interval.start,
                end=effective,
                start_inclusive=prev.legal_interval.start_inclusive,
                end_inclusive=False,
            ),
            transaction=prev.transaction,
        )
        state.chain[-1] = closed

    new_original = state.original_text if original_text is None else original_text
    if repealed is not None:
        new_repealed = repealed
    else:
        new_repealed = state.repealed
    new_repeal_text = state.repeal_text if repeal_text is None else repeal_text
    version_id = f"{state.provision_id}@{op.operation_id}{version_suffix}"
    evidence = _op_evidence(op)
    new_version = ProvisionVersion(
        version_id=version_id,
        provision_id=state.provision_id,
        original_text=new_original,
        normalized_text=normalize_text(new_original),
        legal_interval=LegalInterval(start=effective, end=not_applicable_date()),
        transaction=TransactionInterval(recorded_at=rec),
        source_id=op.source_amendment_id or state.source_id,
        evidence_ids=tuple(sorted(set(state.evidence_ids) | set(evidence))),
        content_hash=None,
        correction_of_version_id=correction_of_version_id,
        unknown_fields=tuple(state.unknown_fields),
        variant_kind=DEFAULT_VARIANT_KIND,
        repealed=new_repealed,
        repeal_text=new_repeal_text,
    )
    state.chain.append(new_version)
    state.current_version_id = version_id
    return new_version


def replay_amendments(
    base_versions: Sequence[ProvisionVersion | InstrumentVersion] = (),
    operations: Sequence[AmendmentOperation] = (),
    *,
    amendments: Sequence[AmendmentInstrument] = (),
    instruments: Sequence[LegalInstrument] = (),
    provisions: Sequence[LegalProvision] = (),
    commencements: Sequence[CommencementEvent] = (),
    repeals: Sequence[RepealEvent] = (),
    transitional: Sequence[TransitionalProvision] = (),
    evidence: Sequence[EvidenceRecord] = (),
    as_of_legal: date | None = None,
    as_of_transaction: datetime | None = None,
    transaction_time: datetime | None = None,
    recorded_at: datetime | None = None,
    evidence_required: bool = True,
) -> ReplayResult:
    """Deterministically replay amendment operations over base versions.

    See module docstring for guarantees.  ``as_of_legal`` restricts applied
    operations to those effective on/before that date (later ones are
    ``PENDING``); unknown-dated operations are ``NOT_APPLIED_UNKNOWN_DATE``.
    ``as_of_transaction`` filters base versions by system time.
    ``recorded_at``/``transaction_time`` set explicit system time stamped on
    reconstructed versions (default :data:`REPLAY_EPOCH`, never "now").
    """

    # ---- explicit system time -------------------------------------------
    if as_of_transaction is not None:
        as_of_t = ensure_system_time(as_of_transaction, "as_of_transaction")
    else:
        as_of_t = None
    rec_sys = recorded_at if recorded_at is not None else transaction_time
    _recorded_sys_explicit = rec_sys is not None
    if rec_sys is not None:
        recorded_sys = ensure_system_time(rec_sys, "recorded_at")
    elif as_of_t is not None:
        recorded_sys = as_of_t
    else:
        recorded_sys = REPLAY_EPOCH

    # ---- base versions ---------------------------------------------------
    base_provision_versions: list[ProvisionVersion] = []
    base_instrument_versions: list[InstrumentVersion] = []
    for v in base_versions:
        if isinstance(v, ProvisionVersion):
            base_provision_versions.append(v)
        elif isinstance(v, InstrumentVersion):
            base_instrument_versions.append(v)

    # system-time filtering of base versions
    if as_of_t is not None:
        base_provision_versions = [v for v in base_provision_versions if v.transaction.known_at(as_of_t)]
        base_instrument_versions = [v for v in base_instrument_versions if v.transaction.known_at(as_of_t)]

    known_instruments: set[str] = set()
    for inst in instruments:
        known_instruments.add(inst.instrument_id)
    for iv in base_instrument_versions:
        known_instruments.add(iv.instrument_id)
    for p in provisions:
        known_instruments.add(p.instrument_id)

    amendments_by_id = {a.amendment_id: a for a in amendments}
    instruments_by_id = {i.instrument_id: i for i in instruments}
    evidence_index = {e.evidence_id: e for e in evidence}

    # ---- provision registry ---------------------------------------------
    # instrument id mapping for provision versions: provision_id -> instrument_id
    provision_instrument: dict[str, str] = {}
    for p in provisions:
        provision_instrument[p.provision_id] = p.instrument_id
    # provision versions don't carry instrument_id; infer instrument registration separately

    # choose latest base version per provision deterministically
    base_by_provision: dict[str, ProvisionVersion] = {}
    for v in sorted(base_provision_versions, key=lambda x: (x.transaction.recorded_at, x.version_id)):
        base_by_provision[v.provision_id] = v

    states: dict[str, _ProvisionState] = {}
    # seed from explicit LegalProvision registry
    for p in sorted(provisions, key=lambda x: x.provision_id):
        if p.instrument_id:
            known_instruments.add(p.instrument_id)

    for pid, v in sorted(base_by_provision.items()):
        instrument_id = provision_instrument.get(pid, _instrument_of(pid, instruments, provisions))
        st = _ProvisionState(
            provision_id=pid,
            instrument_id=instrument_id,
            provision_label=_label_of(pid, provisions),
            provision_number=_number_of(pid, provisions),
            provision_type=_type_of(pid, provisions),
            container=_container_of(pid, provisions),
            scope=_scope_of(pid, provisions),
            original_text=v.original_text,
            normalized_text=v.normalized_text if v.normalized_text is not None else normalize_text(v.original_text),
            repealed=v.repealed,
            repeal_text=v.repeal_text,
            repeal_date=None,
            partial_repeal=False,
            source_id=v.source_id,
            evidence_ids=list(v.evidence_ids),
            source_ids=[v.source_id] if v.source_id else [],
            unknown_fields=list(v.unknown_fields),
            base_version_id=v.version_id,
            current_version_id=v.version_id,
            chain=[v],
            applied_operation_ids=[],
            conflicting_operation_ids=[],
            invalid_operation_ids=[],
            correction_operation_ids=[],
        )
        states[pid] = st
        if instrument_id:
            known_instruments.add(instrument_id)

    # register provisions with no version (known targets but no baseline text)
    for p in provisions:
        if p.provision_id not in states:
            base = _version_from_base_proposal(p, recorded_at=recorded_sys, source_id="")
            st = _ProvisionState(
                provision_id=p.provision_id,
                instrument_id=p.instrument_id,
                provision_label=p.provision_label,
                provision_number=p.provision_number,
                provision_type=p.provision_type,
                container=p.container,
                scope=p.scope,
                original_text="",
                normalized_text="",
                repealed=False,
                repeal_text=None,
                repeal_date=None,
                partial_repeal=False,
                source_id="",
                evidence_ids=list(p.source_ids),
                source_ids=list(p.source_ids),
                unknown_fields=[],
                base_version_id=base.version_id,
                current_version_id=base.version_id,
                chain=[base],
                applied_operation_ids=[],
                conflicting_operation_ids=[],
                invalid_operation_ids=[],
                correction_operation_ids=[],
                has_baseline=False,
            )
            _bump(st, UncertaintyStatus.MISSING_BASELINE_TEXT)
            states[p.provision_id] = st

    # ---- corrections -----------------------------------------------------
    # repeal events converted into repeal operations
    all_input_ops = list(operations)
    known_instruments_for_repeal = set(known_instruments)
    for ev in sorted(repeals, key=lambda e: e.event_id):
        all_input_ops.append(_repeal_event_to_operation(ev, known_instruments_for_repeal))

    # TASK_003B C2: corrections are validated/resolved for metadata, conflicts
    # and invalid targets, but they no longer rewrite the original operations
    # before legal replay.  The legal chain is built from the original
    # non-correction operations; valid corrections are appended afterwards as
    # overlay versions linked with ``correction_of_version_id``.  This preserves
    # the pre-correction system belief at earlier transaction times.
    unique_input_ops: list[AmendmentOperation] = []
    _seen_input_ids: set[str] = set()
    for _op in sorted(all_input_ops, key=_operation_dedup_key):
        if _op.operation_id in _seen_input_ids:
            continue
        _seen_input_ids.add(_op.operation_id)
        unique_input_ops.append(_op)
    original_ops_by_id = {op.operation_id: op for op in unique_input_ops}

    correction_resolution = apply_corrections(all_input_ops)
    effective_ops = [
        original_ops_by_id.get(op.operation_id, op)
        for op in correction_resolution.effective_operations
        if op.operation_id in original_ops_by_id
    ]

    # map corrected op ids -> correction ids (for provenance).  Corrections
    # recorded after an explicit transaction-time cutoff are not treated as
    # known at that cutoff.
    corrections_by_target: dict[str, list[str]] = {}
    for c in correction_resolution.corrections:
        _corr_op = original_ops_by_id.get(c.correction_operation_id)
        if _corr_op is not None and as_of_t is not None:
            _corr_known_at = _operation_known_at(
                _corr_op, recorded_sys if _recorded_sys_explicit else None
            )
            if _corr_known_at is None or _corr_known_at > as_of_t:
                continue
        corrections_by_target.setdefault(c.corrects_operation_id, []).append(c.correction_operation_id)
    for k in corrections_by_target:
        corrections_by_target[k].sort()

    # track which corrections are invalid (recorded; don't silently drop)
    invalid_corrections = list(correction_resolution.invalid)
    conflicts: list[Conflict] = list(correction_resolution.conflicts)

    # known targets for validation
    known_provision_ids = set(states.keys())
    known_operation_ids = {op.operation_id for op in all_input_ops}

    # ---- commencement-derived state -------------------------------------
    commem_events = list(commencements)
    commencement_results: list[CommencementResult] = []

    def record_commencement(target_id: str, amendment_id: str | None = None) -> CommencementResult:
        inst = instruments_by_id.get(target_id)
        am = amendments_by_id.get(target_id) or (amendments_by_id.get(amendment_id) if amendment_id else None)
        res = commencement_of(
            target_id,
            instrument=inst,
            amendment=am,
            commencements=commem_events,
            operations=effective_ops,
            amendments=amendments,
            instruments=instruments,
            as_of_legal=as_of_legal,
        )
        commencement_results.append(res)
        return res

    # ---- conflict detection (pre-pass on ordered effective ops) ---------
    conflicts.extend(detect_conflicts(effective_ops))
    conflicted_op_ids: set[str] = set()
    for c in conflicts:
        conflicted_op_ids.update(c.operation_ids)

    # ---- applications ----------------------------------------------------
    applications: list[OperationApplication] = []
    renumbered: dict[str, str] = {}
    moved: dict[str, str] = {}
    scope_changes: dict[str, str] = {}
    instruments_repealed: set[str] = set()
    evidence_ids_seen: set[str] = set()
    missing_evidence: set[str] = set()

    # H1/H2: order by the legal date at which text actually takes effect.
    # Delayed commencement moves text operations to their commencement date;
    # retroactive operations order by their retroactive legal date, not by
    # the later date on which they were enacted/recorded.
    _commencement_gate_cache: dict[tuple[str, str | None], tuple[CommencementStatus | None, LegalDate | None, datetime | None]] = {}

    def _gate_for(op: AmendmentOperation):
        known_at = _operation_known_at(op, recorded_sys if _recorded_sys_explicit else None)
        cache_key = (op.target_id, known_at.isoformat() if known_at is not None else None)
        if cache_key not in _commencement_gate_cache:
            _commencement_gate_cache[cache_key] = _commencement_gate(
                op.target_id, effective_ops, commem_events, known_at=known_at
            )
        return _commencement_gate_cache[cache_key]

    def _adjusted_legal_date(op: AmendmentOperation) -> LegalDate:
        op_eff = effective_order_date(op)
        if op.operation_type == AmendmentOperationType.RETROACTIVE_EFFECT:
            nd = op.new_effective_date
            if nd is not None and is_known(nd):
                return nd
            return op_eff
        if op.operation_type in _COMMENCEMENT_TYPES:
            nd = op.new_effective_date
            if nd is not None and is_known(nd):
                return nd
            return op_eff
        if op.operation_type != AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT:
            gate_status, gate_date, _gate_recorded = _gate_for(op)
            if (
                gate_status == CommencementStatus.KNOWN_COMMENCED
                and gate_date is not None
                and is_known(gate_date)
                and is_known(op_eff)
                and gate_date.value is not None
                and op_eff.value is not None
                and gate_date.value > op_eff.value
            ):
                return gate_date
        return op_eff

    def _adjusted_sort_key(op: AmendmentOperation) -> tuple:
        d = _adjusted_legal_date(op)
        if is_known(d) and d.value is not None:
            return (0, d.value.toordinal(), op.legal_order, op.source_amendment_id, op.operation_id, op.operation_type.value, op.target_id)
        return (1, 0, op.legal_order, op.source_amendment_id, op.operation_id, op.operation_type.value, op.target_id)

    # order deterministically by adjusted legal effect
    ordered = sorted(effective_ops, key=_adjusted_sort_key)
    _commencement_recorded_targets: set[str] = set()

    def note_evidence(op: AmendmentOperation) -> tuple[tuple[str, ...], bool]:
        ids = _op_evidence(op)
        for eid in ids:
            evidence_ids_seen.add(eid)
            if evidence_index and eid not in evidence_index:
                missing_evidence.add(eid)
        verified = bool(ids) and (not evidence_index or all(e in evidence_index for e in ids))
        return ids, verified

    for op in ordered:
        op_type = op.operation_type
        target = op.target_id
        eff = effective_order_date(op)
        apply_eff = _adjusted_legal_date(op)
        op_known_at = _operation_known_at(op, recorded_sys if _recorded_sys_explicit else None)
        op_recorded_at = op_known_at if op_known_at is not None else recorded_sys
        ev_ids, ev_verified = note_evidence(op)

        issues = list(
            validate_operation(
                op,
                known_targets=sorted(known_provision_ids | known_instruments),
                known_instruments=sorted(known_instruments),
                known_evidence=sorted(evidence_index) if evidence_index else (),
                known_operations=sorted(known_operation_ids),
            )
        )

        applied_correction_ids = tuple(sorted(corrections_by_target.get(op.operation_id, [])))

        # default commencement for source amendment
        comm_status: CommencementStatus | None = None

        def base_app(status: ExecutionStatus, validation: ValidationStatus, conflict: ConflictStatus, reason: str, **kw) -> OperationApplication:
            return OperationApplication(
                operation_id=op.operation_id,
                operation_type=op_type,
                target_id=target,
                source_amendment_id=op.source_amendment_id,
                status=status,
                validation_status=validation,
                conflict_status=conflict,
                effective_date=eff,
                legal_order=op.legal_order,
                evidence_ids=ev_ids,
                evidence_verified=ev_verified,
                reason=reason,
                issues=tuple(issues),
                corrects_operation_id=op.corrects_operation_id,
                commencement_status=comm_status,
                original_text_reference=op.original_text_reference,
                resulting_text_reference=op.resulting_text_reference,
                old_text=op.old_text,
                new_text=op.new_text,
                **_merge_kw(
                    kw,
                    applied_correction_ids=applied_correction_ids,
                    unknown_effective=not _effective_known(op),
                ),
            )

        # ---- unknown / invalid effective date -> NOT_APPLIED_UNKNOWN_DATE
        if not _effective_known(op):
            applications.append(
                base_app(
                    ExecutionStatus.NOT_APPLIED_UNKNOWN_DATE,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.NONE,
                    "effective date unknown/conflicting/conditional; operation not applied; no commencement assumed",
                    unknown_effective=True,
                )
            )
            _mark_target(states, target, known_instruments, instruments_repealed, None, UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE, op.operation_id, invalid=False, conflicted=False)
            continue

        # ---- not yet recorded at as_of_transaction -> PENDING
        if as_of_t is not None and (op_known_at is None or op_known_at > as_of_t):
            applications.append(
                base_app(
                    ExecutionStatus.PENDING,
                    ValidationStatus.VALID,
                    ConflictStatus.NONE,
                    "recorded time unknown or after as_of_transaction; operation not yet known to the system",
                )
            )
            _mark_target(states, target, known_instruments, instruments_repealed, None, UncertaintyStatus.UNKNOWN_EFFECTIVE_DATE, op.operation_id, invalid=False, conflicted=False)
            continue

        # ---- H9: honour input status; never re-apply a non-pending operation
        if (
            op.execution_status != ExecutionStatus.PENDING
            or op.validation_status == ValidationStatus.INVALID
            or op.conflict_status in {ConflictStatus.CONFLICTING_SOURCES, ConflictStatus.UNRESOLVED}
        ):
            if op.execution_status == ExecutionStatus.APPLIED:
                _input_status = ExecutionStatus.PENDING
                _input_validation = ValidationStatus.VALID if op.validation_status == ValidationStatus.VALID else ValidationStatus.UNKNOWN
                _input_reason = "operation already marked APPLIED on input; not re-applied"
            elif op.execution_status == ExecutionStatus.CONFLICT or op.conflict_status == ConflictStatus.CONFLICTING_SOURCES:
                _input_status = ExecutionStatus.CONFLICT
                _input_validation = ValidationStatus.NEEDS_OWNER_REVIEW
                _input_reason = "operation input is conflicted; not applied"
            elif op.execution_status == ExecutionStatus.INVALID or op.validation_status == ValidationStatus.INVALID:
                _input_status = ExecutionStatus.INVALID
                _input_validation = ValidationStatus.INVALID
                _input_reason = "operation input is invalid; not applied"
            else:
                _input_status = op.execution_status
                _input_validation = ValidationStatus.UNKNOWN
                _input_reason = f"operation input status {op.execution_status.value} is not pending; not applied"
            applications.append(base_app(_input_status, _input_validation, op.conflict_status, _input_reason))
            _mark_target(
                states, target, known_instruments, instruments_repealed, None,
                UncertaintyStatus.CONFLICTING_SOURCES if _input_status == ExecutionStatus.CONFLICT else UncertaintyStatus.UNRESOLVED_AMENDMENT,
                op.operation_id,
                invalid=_input_status == ExecutionStatus.INVALID,
                conflicted=_input_status == ExecutionStatus.CONFLICT,
                known_provision_ids=known_provision_ids,
                conflicting=_input_status == ExecutionStatus.CONFLICT,
            )
            continue

        # ---- H1: conditional/conflicting commencement gate fails closed
        _gate_status, _gate_date, _gate_recorded_at = _gate_for(op)
        if op_type not in _COMMENCEMENT_TYPES and op_type != AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT and _gate_status is not None and _gate_status != CommencementStatus.KNOWN_COMMENCED:
            applications.append(
                base_app(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.CONFLICTING_SOURCES if _gate_status == CommencementStatus.CONFLICTING else ConflictStatus.NONE,
                    "commencement is conditional/conflicting/unknown; text operation not applied",
                )
            )
            _mark_target(states, target, known_instruments, instruments_repealed, None, UncertaintyStatus.UNRESOLVED_AMENDMENT, op.operation_id, invalid=False, conflicted=False, known_provision_ids=known_provision_ids)
            continue

        # ---- not yet effective at as_of_legal -> PENDING
        assert apply_eff.value is not None
        if as_of_legal is not None and apply_eff.value > as_of_legal:
            applications.append(
                base_app(
                    ExecutionStatus.PENDING,
                    ValidationStatus.VALID,
                    ConflictStatus.NONE,
                    f"effective {apply_eff.value.isoformat()} after as_of_legal {as_of_legal.isoformat()}; not yet applied",
                )
            )
            continue

        # ---- commencement of source amendment ---------------------------
        source_amendment = amendments_by_id.get(op.source_amendment_id)
        if source_amendment is not None:
            comm = record_commencement(op.source_amendment_id, op.source_amendment_id)
            comm_status = comm.status
            # missing commencement on amendment is surfaced; op-level effective
            # still governs application, but we never claim commencement is known.
        else:
            comm_status = None
        if _gate_status is not None and target not in _commencement_recorded_targets:
            _commencement_recorded_targets.add(target)
            _target_comm = record_commencement(target, op.source_amendment_id)
            if comm_status is None:
                comm_status = _target_comm.status

        # ---- insufficient evidence flag (never silently verified) -------
        if not ev_verified and evidence_index:
            _mark_target(
                states,
                target,
                known_instruments,
                instruments_repealed,
                None,
                UncertaintyStatus.INSUFFICIENT_EVIDENCE,
                op.operation_id,
                invalid=False,
                conflicted=False,
                known_provision_ids=known_provision_ids,
            )

        # ---- invalid target / payload -> INVALID -------------------------
        invalid_target_issues = [i for i in issues if i.code in {"INVALID_TARGET", "MISSING_NEW_TEXT", "MISSING_INSERT_TEXT", "MISSING_NEW_PROVISION_NUMBER", "MISSING_NEW_CONTAINER", "MISSING_NEW_SCOPE", "MISSING_CORRECTS_OPERATION_ID", "MISSING_OPERATION_ID", "MISSING_EVIDENCE"}]
        target_exists = _target_exists(op, known_provision_ids, known_instruments)
        if not target_exists and not any(i.code == "INVALID_TARGET" and i.field_name == "target_id" for i in invalid_target_issues):
            invalid_target_issues.append(ValidationIssue("INVALID_TARGET", f"unknown target {target!r}", "target_id"))
            issues.append(invalid_target_issues[-1])

        if invalid_target_issues or not target_exists:
            reasons = "; ".join(i.message for i in invalid_target_issues) or f"unknown target {target!r}"
            applications.append(
                base_app(
                    ExecutionStatus.INVALID,
                    ValidationStatus.INVALID,
                    ConflictStatus.NONE,
                    f"invalid operation: {reasons}",
                )
            )
            _mark_target(states, target, known_instruments, instruments_repealed, None, UncertaintyStatus.INSUFFICIENT_EVIDENCE, op.operation_id, invalid=True, conflicted=False, known_provision_ids=known_provision_ids)
            continue

        # ---- conflict -> CONFLICT, not applied ---------------------------
        if op.operation_id in conflicted_op_ids:
            st_conflict = ConflictStatus.CONFLICTING_SOURCES
            applications.append(
                base_app(
                    ExecutionStatus.CONFLICT,
                    ValidationStatus.NEEDS_OWNER_REVIEW,
                    st_conflict,
                    "operation conflicts with another operation at same target/slot; not applied",
                )
            )
            _mark_target(states, target, known_instruments, instruments_repealed, None, UncertaintyStatus.CONFLICTING_SOURCES, op.operation_id, invalid=False, conflicted=True, known_provision_ids=known_provision_ids, conflicting=True)
            continue

        # ---- insufficient evidence --------------------------------------
        if evidence_required and not ev_ids:
            applications.append(
                base_app(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.NONE,
                    "no evidence reference; insufficient evidence",
                )
            )
            _mark_target(states, target, known_instruments, instruments_repealed, None, UncertaintyStatus.INSUFFICIENT_EVIDENCE, op.operation_id, invalid=False, conflicted=False, known_provision_ids=known_provision_ids)
            continue

        # ---- apply -------------------------------------------------------
        applied = _apply_operation(
            op,
            states,
            known_instruments,
            instruments_repealed,
            op_recorded_at,
            apply_eff,
            renumbered,
            moved,
            scope_changes,
            known_provision_ids,
            base_app,
            corrections_by_target,
            conflicts,
            exact_recorded_at=getattr(op, "recorded_at", None) is not None,
        )
        applications.extend(applied)

    # ---- H1: late-recorded commencement gates as overlays ----------------
    _predecessor_overlay_ids: set[str] = set()
    _delay_ops = sorted(
        [
            op for op in effective_ops
            if op.operation_type in _COMMENCEMENT_TYPES
            and op.new_effective_date is not None
            and is_known(op.new_effective_date)
            and op.execution_status == ExecutionStatus.PENDING
            and op.validation_status != ValidationStatus.INVALID
            and op.conflict_status not in {ConflictStatus.CONFLICTING_SOURCES, ConflictStatus.UNRESOLVED}
        ],
        key=lambda o: (_operation_recorded_at(o, recorded_sys), operation_sort_key(o), o.operation_id),
    )
    for _delay_op in _delay_ops:
        _delay_nd = _delay_op.new_effective_date
        assert _delay_nd is not None and _delay_nd.value is not None
        _delay_known_at = _operation_known_at(_delay_op, recorded_sys if _recorded_sys_explicit else None)
        if as_of_t is not None and (_delay_known_at is None or _delay_known_at > as_of_t):
            continue
        _delay_recorded = _delay_known_at if _delay_known_at is not None else recorded_sys
        if _delay_op.target_id in states:
            _delay_states = [states[_delay_op.target_id]]
        else:
            _delay_states = [
                states[_pid] for _pid in sorted(states)
                if states[_pid].instrument_id == _delay_op.target_id
            ]
        for _st in _delay_states:
            _originals = [v for v in _st.chain if v.correction_of_version_id is None]
            _candidates = [
                v for v in _originals
                if is_known(v.legal_interval.start)
                and v.legal_interval.start.value is not None
                and v.legal_interval.start.value < _delay_nd.value
                and not (
                    is_known(v.legal_interval.end)
                    and v.legal_interval.end.value is not None
                    and v.legal_interval.end.value <= _delay_nd.value
                )
            ]
            if not _candidates:
                continue
            _candidate = max(
                _candidates,
                key=lambda v: (
                    v.legal_interval.start.value or date.min,
                    v.transaction.recorded_at,
                    v.version_id,
                ),
            )
            _candidate_idx = _originals.index(_candidate)
            if _candidate_idx == 0:
                continue
            _pred = _originals[_candidate_idx - 1]
            # Multi-op late delay: the predecessor segment must extend from
            # before the first version affected by the delay, not merely from
            # the immediate predecessor of the latest candidate.  Segment
            # supersession in temporal.apply_version_corrections then hides
            # intermediate originals inside the extended predecessor segment.
            _delay_eff = _delay_op.effective_date
            if is_known(_delay_eff) and _delay_eff.value is not None:
                _affected = [
                    v for v in _originals
                    if is_known(v.legal_interval.start)
                    and v.legal_interval.start.value is not None
                    and v.legal_interval.start.value >= _delay_eff.value
                    and v.legal_interval.start.value < _delay_nd.value
                ]
                if _affected:
                    _first_affected = min(
                        _affected,
                        key=lambda v: (v.legal_interval.start.value or date.min, v.version_id),
                    )
                    _first_idx = _originals.index(_first_affected)
                    if _first_idx == 0:
                        continue
                    _pred = _originals[_first_idx - 1]
            if not (
                is_known(_pred.legal_interval.start)
                and _pred.legal_interval.start.value is not None
                and _delay_nd.value > _pred.legal_interval.start.value
            ):
                continue
            _overlay_recorded = max(_delay_recorded, _candidate.transaction.recorded_at)
            if as_of_t is not None and _overlay_recorded > as_of_t:
                continue
            _delay_evidence = _op_evidence(_delay_op)
            _pred_overlay = replace(
                _pred,
                version_id=f"{_pred.provision_id}@{_delay_op.operation_id}-predecessor",
                legal_interval=LegalInterval(
                    start=_pred.legal_interval.start,
                    end=_delay_nd,
                    start_inclusive=_pred.legal_interval.start_inclusive,
                    end_inclusive=False,
                ),
                transaction=TransactionInterval(recorded_at=_overlay_recorded),
                source_id=_delay_op.source_amendment_id or _pred.source_id,
                evidence_ids=tuple(sorted(set(_pred.evidence_ids) | set(_delay_evidence))),
                correction_of_version_id=_pred.version_id,
            )
            _target_overlay = replace(
                _candidate,
                version_id=f"{_candidate.provision_id}@{_delay_op.operation_id}",
                legal_interval=LegalInterval(
                    start=_delay_nd,
                    end=_candidate.legal_interval.end,
                    start_inclusive=_candidate.legal_interval.start_inclusive,
                    end_inclusive=_candidate.legal_interval.end_inclusive,
                ),
                transaction=TransactionInterval(recorded_at=_overlay_recorded),
                source_id=_delay_op.source_amendment_id or _candidate.source_id,
                evidence_ids=tuple(sorted(set(_candidate.evidence_ids) | set(_delay_evidence))),
                correction_of_version_id=_candidate.version_id,
            )
            if not any(v.version_id == _pred_overlay.version_id for v in _st.chain):
                _st.chain.append(_pred_overlay)
                _predecessor_overlay_ids.add(_pred_overlay.version_id)
            if not any(v.version_id == _target_overlay.version_id for v in _st.chain):
                _st.chain.append(_target_overlay)
                if _st.current_version_id == _candidate.version_id:
                    _st.current_version_id = _target_overlay.version_id
                for _app_idx, _existing_app in enumerate(applications):
                    if _existing_app.operation_id == _delay_op.operation_id and _existing_app.status == ExecutionStatus.APPLIED:
                        applications[_app_idx] = replace(_existing_app, resulting_version_id=_target_overlay.version_id)
                        break

    # ---- TASK_003B C2: append-only correction overlays -------------------
    # Valid corrections do not rewrite the original operation or its resulting
    # version.  Each known correction appends an overlay version for the exact
    # legal interval of the version it corrects, linked by
    # ``correction_of_version_id`` and stamped with the correction operation's
    # own recorded time.  Queries at earlier transaction times therefore retain
    # the pre-correction belief; queries at/after the correction see the overlay.
    _invalid_correction_ids = {c.correction_operation_id for c in invalid_corrections}
    _cycle_correction_ids: set[str] = set()
    for _conflict in conflicts:
        if _conflict.kind == "CORRECTION_CYCLE":
            _cycle_correction_ids.update(_conflict.operation_ids)
    _duplicate_correction_ids: set[str] = set()
    for _conflict in conflicts:
        if _conflict.kind == "DUPLICATE_OPERATION_ID":
            _duplicate_correction_ids.update(_conflict.operation_ids)
    _correction_overlay_by_id: dict[str, ProvisionVersion] = {}
    # _predecessor_overlay_ids was initialized before H1 delay overlays (above).
    _correction_context: dict[str, tuple[AmendmentOperation, str, AmendmentOperation]] = {}
    _correction_outcome_by_id: dict[str, ExecutionStatus] = {}
    # Process corrections topologically by their corrects_operation_id links so
    # equal-timestamp chains do not depend on alphabetical operation ids.  The
    # recorded-time causality check below still rejects a correction that was
    # recorded before the version it tries to correct.
    _pending_corrections = [
        op for op in unique_input_ops
        if op.operation_type == AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT
    ]
    _correction_ops: list[AmendmentOperation] = []
    while _pending_corrections:
        _pending_ids = {c.operation_id for c in _pending_corrections}
        _ready = [c for c in _pending_corrections if c.corrects_operation_id not in _pending_ids]
        _pool = _ready or _pending_corrections
        _chosen = min(
            _pool,
            key=lambda c: (
                _operation_recorded_at(c, recorded_sys),
                operation_sort_key(c),
                c.corrects_operation_id or "",
                c.operation_id,
            ),
        )
        _correction_ops.append(_chosen)
        _pending_corrections.remove(_chosen)
    for corr in _correction_ops:
        corr_known_at = _operation_known_at(corr, recorded_sys if _recorded_sys_explicit else None)
        corr_recorded_at = corr_known_at if corr_known_at is not None else recorded_sys
        corr_ev_ids, corr_ev_verified = note_evidence(corr)

        def _corr_application(status, validation, conflict_status, reason, *, resulting_version_id=None, prior_version_id=None):
            return OperationApplication(
                operation_id=corr.operation_id,
                operation_type=corr.operation_type,
                target_id=corr.target_id,
                source_amendment_id=corr.source_amendment_id,
                status=status,
                validation_status=validation,
                conflict_status=conflict_status,
                effective_date=corr.effective_date,
                legal_order=corr.legal_order,
                evidence_ids=corr_ev_ids,
                evidence_verified=corr_ev_verified,
                reason=reason,
                resulting_version_id=resulting_version_id,
                prior_version_id=prior_version_id,
                corrects_operation_id=corr.corrects_operation_id,
                original_text_reference=corr.original_text_reference,
                resulting_text_reference=corr.resulting_text_reference,
                old_text=corr.old_text,
                new_text=corr.new_text,
            )

        if corr.operation_id in _invalid_correction_ids:
            continue

        if corr.operation_id in _cycle_correction_ids:
            _correction_outcome_by_id[corr.operation_id] = ExecutionStatus.CONFLICT
            applications.append(
                _corr_application(
                    ExecutionStatus.CONFLICT,
                    ValidationStatus.NEEDS_OWNER_REVIEW,
                    ConflictStatus.UNRESOLVED,
                    "correction is part of a correction cycle; correction not applied",
                )
            )
            _cycle_target_op = original_ops_by_id.get(corr.corrects_operation_id or "")
            if _cycle_target_op is not None and _cycle_target_op.target_id in states:
                _bump(states[_cycle_target_op.target_id], UncertaintyStatus.CONFLICTING_SOURCES)
            continue

        if corr.operation_id in _duplicate_correction_ids:
            _correction_outcome_by_id[corr.operation_id] = ExecutionStatus.CONFLICT
            applications.append(
                _corr_application(
                    ExecutionStatus.CONFLICT,
                    ValidationStatus.NEEDS_OWNER_REVIEW,
                    ConflictStatus.CONFLICTING_SOURCES,
                    "duplicate correction operation_id; correction not applied",
                )
            )
            continue

        if as_of_t is not None and (corr_known_at is None or corr_known_at > as_of_t):
            _correction_outcome_by_id[corr.operation_id] = ExecutionStatus.PENDING
            applications.append(
                _corr_application(
                    ExecutionStatus.PENDING,
                    ValidationStatus.VALID,
                    ConflictStatus.NONE,
                    "correction recorded time unknown or after as_of_transaction; not yet known to the system",
                )
            )
            continue

        _target_id = corr.corrects_operation_id
        if not _target_id:
            continue

        _merged_effective_date: LegalDate | None = None
        if _target_id in _correction_overlay_by_id:
            _target_version = _correction_overlay_by_id[_target_id]
            _base_op, _prior_text, _prev_corr_op = _correction_context[_target_id]
            _merged_corr, _changed, _before, _after = _merge_correction(_prev_corr_op, corr)
            _effective_text_op = _merged_corr
            _effective_type = _base_op.operation_type
            _merged_effective_date = _merged_corr.effective_date
            _next_context_op = _merged_corr
        else:
            _base_op = original_ops_by_id.get(_target_id)
            if _base_op is None or _base_op.operation_type == AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT:
                applications.append(
                    _corr_application(
                        ExecutionStatus.UNRESOLVED,
                        ValidationStatus.UNKNOWN,
                        ConflictStatus.NONE,
                        "correction target operation/version not available; correction not applied",
                    )
                )
                continue
            _target_version = None
            _target_state = None
            _target_idx = None
            _candidate_states = (
                [states[_base_op.target_id]]
                if _base_op.target_id in states
                else [states[pid] for pid in sorted(states)]
            )
            for _st in _candidate_states:
                for _idx, _v in enumerate(_st.chain):
                    if _v.version_id == f"{_st.provision_id}@{_base_op.operation_id}":
                        _target_version = _v
                        _target_state = _st
                        _target_idx = _idx
                        break
                if _target_version is not None:
                    break
            if _target_version is None or _target_state is None or _target_idx is None:
                applications.append(
                    _corr_application(
                        ExecutionStatus.UNRESOLVED,
                        ValidationStatus.UNKNOWN,
                        ConflictStatus.NONE,
                        "correction target version not produced by original replay; correction not applied",
                    )
                )
                continue
            _prior_text = (
                _target_state.chain[_target_idx - 1].original_text
                if _target_idx > 0
                else _target_version.original_text
            )
            _merged_base, _changed, _before, _after = _merge_correction(_base_op, corr)
            _effective_text_op = _merged_base
            _effective_type = _merged_base.operation_type
            _merged_effective_date = _merged_base.effective_date
            _next_context_op = corr

        if corr_known_at is not None and corr_known_at < _target_version.transaction.recorded_at:
            _correction_outcome_by_id[corr.operation_id] = ExecutionStatus.UNRESOLVED
            applications.append(
                _corr_application(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.CONFLICTING_SOURCES,
                    "correction recorded before its target version was known; correction not applied",
                    prior_version_id=_target_version.version_id,
                )
            )
            _causal_state = states.get(_target_version.provision_id)
            if _causal_state is not None:
                if corr.operation_id in _causal_state.correction_operation_ids:
                    _causal_state.correction_operation_ids.remove(corr.operation_id)
                _bump(_causal_state, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            continue
        if corr_known_at is None:
            corr_recorded_at = max(recorded_sys, _target_version.transaction.recorded_at)

        _unsupported_fields = {str(f).split(".")[0] for f in _changed}
        _payload_change_keys = {
            str(f).split(".", 1)[1] for f in _changed if str(f).startswith("payload.")
        }
        _supported_payload_keys = {"position", "partial", "affected_text_reference"}
        _supported_correction_types = {
            AmendmentOperationType.REPLACE_TEXT,
            AmendmentOperationType.INSERT_TEXT,
            AmendmentOperationType.DELETE_TEXT,
            AmendmentOperationType.RETROACTIVE_EFFECT,
            AmendmentOperationType.REPEAL_PROVISION,
        }
        if (
            _unsupported_fields & {"new_provision_number", "new_container", "new_scope", "target_id"}
            or (_payload_change_keys and not _payload_change_keys.issubset(_supported_payload_keys))
            or _effective_type not in _supported_correction_types
            or _effective_text_op.target_id != _base_op.target_id
        ):
            _correction_outcome_by_id[corr.operation_id] = ExecutionStatus.UNRESOLVED
            applications.append(
                _corr_application(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.NONE,
                    "correction changes fields this replay cannot represent append-only; correction not applied",
                    prior_version_id=_target_version.version_id,
                )
            )
            _unsupported_state = states.get(_target_version.provision_id)
            if _unsupported_state is not None:
                if corr.operation_id in _unsupported_state.correction_operation_ids:
                    _unsupported_state.correction_operation_ids.remove(corr.operation_id)
                _bump(_unsupported_state, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            continue

        _corrected_value = _corrected_text(
            _effective_text_op,
            _prior_text,
            fallback_text=_target_version.original_text,
            operation_type=_effective_type,
        )
        if _corrected_value is None:
            applications.append(
                _corr_application(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.CONFLICTING_SOURCES,
                    "corrected text cannot be reconstructed safely from the pre-target text; correction not applied",
                    prior_version_id=_target_version.version_id,
                )
            )
            continue

        _overlay_state = states[_target_version.provision_id]
        _chain_by_id = {v.version_id: v for v in _overlay_state.chain}
        _root_version = _target_version
        _seen_root_ids: set[str] = set()
        while (
            _root_version.correction_of_version_id is not None
            and _root_version.correction_of_version_id in _chain_by_id
            and _root_version.version_id not in _seen_root_ids
        ):
            _seen_root_ids.add(_root_version.version_id)
            _root_version = _chain_by_id[_root_version.correction_of_version_id]
        _original_versions = [v for v in _overlay_state.chain if v.correction_of_version_id is None]
        _root_idx = next(
            (i for i, v in enumerate(_original_versions) if v.version_id == _root_version.version_id),
            None,
        )
        _predecessor_version = (
            _original_versions[_root_idx - 1]
            if _root_idx is not None and _root_idx > 0
            else None
        )
        _has_downstream_original = bool(
            _root_idx is not None and _root_idx + 1 < len(_original_versions)
        )
        _latest_predecessor_version = _predecessor_version
        if _predecessor_version is not None:
            def _version_root(version):
                seen_ids: set[str] = set()
                cur = version
                while (
                    cur.correction_of_version_id is not None
                    and cur.correction_of_version_id in _chain_by_id
                    and cur.version_id not in seen_ids
                ):
                    seen_ids.add(cur.version_id)
                    cur = _chain_by_id[cur.correction_of_version_id]
                return cur

            def _version_depth(version) -> int:
                depth = 0
                seen_ids: set[str] = set()
                cur = version
                while (
                    cur.correction_of_version_id is not None
                    and cur.correction_of_version_id in _chain_by_id
                    and cur.version_id not in seen_ids
                ):
                    seen_ids.add(cur.version_id)
                    depth += 1
                    cur = _chain_by_id[cur.correction_of_version_id]
                return depth

            _predecessor_candidates = [
                v for v in _overlay_state.chain
                if _version_root(v).version_id == _predecessor_version.version_id
                and v.transaction.recorded_at <= corr_recorded_at
            ]
            if _predecessor_candidates:
                _latest_predecessor_version = max(
                    _predecessor_candidates,
                    key=lambda v: (v.transaction.recorded_at, _version_depth(v), v.version_id),
                )

        _overlay_interval = _target_version.legal_interval
        if (
            _merged_effective_date is not None
            and _merged_effective_date != _base_op.effective_date
            and is_known(_merged_effective_date)
        ):
            try:
                _overlay_interval = LegalInterval(
                    start=_merged_effective_date,
                    end=_target_version.legal_interval.end,
                    start_inclusive=_target_version.legal_interval.start_inclusive,
                    end_inclusive=_target_version.legal_interval.end_inclusive,
                )
            except ValueError:
                applications.append(
                    _corr_application(
                        ExecutionStatus.UNRESOLVED,
                        ValidationStatus.UNKNOWN,
                        ConflictStatus.CONFLICTING_SOURCES,
                        "corrected legal interval is inverted; correction not applied",
                        prior_version_id=_target_version.version_id,
                    )
                )
                continue
            if _overlay_interval != _target_version.legal_interval:
                _new_start = _merged_effective_date
                _target_end = _target_version.legal_interval.end
                _invalid_corrected_interval = False
                if (
                    _new_start is not None
                    and is_known(_new_start)
                    and _new_start.value is not None
                    and is_known(_target_end)
                    and _target_end.value is not None
                    and _new_start.value >= _target_end.value
                ):
                    _invalid_corrected_interval = True
                if (
                    _predecessor_version is not None
                    and _new_start is not None
                    and is_known(_new_start)
                    and _new_start.value is not None
                    and is_known(_latest_predecessor_version.legal_interval.start)
                    and _latest_predecessor_version.legal_interval.start.value is not None
                    and _new_start.value < _latest_predecessor_version.legal_interval.start.value
                ):
                    _invalid_corrected_interval = True
                if _new_start is not None and _predecessor_version is None and is_known(_new_start) and _new_start.value is not None and is_known(_target_version.legal_interval.start) and _target_version.legal_interval.start.value is not None and _new_start.value > _target_version.legal_interval.start.value:
                    _invalid_corrected_interval = True
                if _invalid_corrected_interval:
                    applications.append(
                        _corr_application(
                            ExecutionStatus.UNRESOLVED,
                            ValidationStatus.UNKNOWN,
                            ConflictStatus.CONFLICTING_SOURCES,
                            "corrected legal interval would leave a gap or overlap its predecessor; correction not applied",
                            prior_version_id=_target_version.version_id,
                        )
                    )
                    continue

        _overlay_repealed = _target_version.repealed
        _overlay_repeal_text = _target_version.repeal_text
        if _effective_type == AmendmentOperationType.REPEAL_PROVISION and not _is_partial(_effective_text_op):
            _overlay_repealed = True
            _overlay_repeal_text = _effective_text_op.repeal_text
        elif _effective_type != AmendmentOperationType.REPEAL_PROVISION:
            _overlay_repealed = False
            _overlay_repeal_text = None

        if (
            _corrected_value == _target_version.original_text
            and _overlay_interval == _target_version.legal_interval
            and _overlay_repealed == _target_version.repealed
            and _overlay_repeal_text == _target_version.repeal_text
        ):
            _correction_overlay_by_id[corr.operation_id] = _target_version
            _correction_context[corr.operation_id] = (_base_op, _prior_text, _next_context_op)
            if corr.operation_id not in _overlay_state.correction_operation_ids:
                _overlay_state.correction_operation_ids.append(corr.operation_id)
            if evidence_index and not corr_ev_verified:
                _bump(_overlay_state, UncertaintyStatus.INSUFFICIENT_EVIDENCE)
            applications.append(
                _corr_application(
                    ExecutionStatus.APPLIED,
                    ValidationStatus.VALID if corr_ev_verified else ValidationStatus.UNKNOWN,
                    ConflictStatus.NONE,
                    "correction recorded; no resulting legal/text change; original version retained",
                    resulting_version_id=_target_version.version_id,
                    prior_version_id=_target_version.version_id,
                )
            )
            continue

        if _overlay_interval != _target_version.legal_interval and _predecessor_version is not None and _merged_effective_date is not None:
            _predecessor_overlay = replace(
                _latest_predecessor_version,
                version_id=f"{_latest_predecessor_version.provision_id}@{corr.operation_id}-predecessor",
                legal_interval=LegalInterval(
                    start=_latest_predecessor_version.legal_interval.start,
                    end=_merged_effective_date,
                    start_inclusive=_latest_predecessor_version.legal_interval.start_inclusive,
                    end_inclusive=False,
                ),
                transaction=TransactionInterval(recorded_at=corr_recorded_at),
                source_id=corr.source_amendment_id or _latest_predecessor_version.source_id,
                evidence_ids=tuple(sorted(set(_latest_predecessor_version.evidence_ids) | set(corr_ev_ids))),
                correction_of_version_id=_latest_predecessor_version.version_id,
            )
            if not any(v.version_id == _predecessor_overlay.version_id for v in _overlay_state.chain):
                _overlay_state.chain.append(_predecessor_overlay)
                _predecessor_overlay_ids.add(_predecessor_overlay.version_id)

        _overlay = replace(
            _target_version,
            version_id=f"{_target_version.provision_id}@{corr.operation_id}",
            original_text=_corrected_value,
            normalized_text=normalize_text(_corrected_value),
            legal_interval=_overlay_interval,
            transaction=TransactionInterval(recorded_at=corr_recorded_at),
            source_id=corr.source_amendment_id or _target_version.source_id,
            evidence_ids=tuple(sorted(set(_target_version.evidence_ids) | set(corr_ev_ids))),
            correction_of_version_id=_target_version.version_id,
            repealed=_overlay_repealed,
            repeal_text=_overlay_repeal_text,
        )
        _state = _overlay_state
        if any(v.version_id == _overlay.version_id for v in _state.chain):
            continue
        _state.chain.append(_overlay)
        _correction_overlay_by_id[corr.operation_id] = _overlay
        _correction_context[corr.operation_id] = (_base_op, _prior_text, _next_context_op)
        # If this correction changes the root of an earlier predecessor overlay
        # (created by an effective-date correction), refresh that predecessor
        # segment at this correction's recorded time.  The refreshed overlay is
        # chained from the stale predecessor overlay, so queries before this
        # correction still see the older belief and queries at/after it see the
        # corrected predecessor text over the extended segment.
        _chain_for_refresh = {v.version_id: v for v in _state.chain}

        def _refresh_root_id(version) -> str:
            _seen_refresh: set[str] = set()
            _cur = version
            while (
                _cur.correction_of_version_id is not None
                and _cur.correction_of_version_id in _chain_for_refresh
                and _cur.version_id not in _seen_refresh
            ):
                _seen_refresh.add(_cur.version_id)
                _cur = _chain_for_refresh[_cur.correction_of_version_id]
            return _cur.version_id

        def _refresh_chain_contains(version, sought_id: str) -> bool:
            _seen_refresh: set[str] = set()
            _cur = version
            while (
                _cur is not None
                and _cur.correction_of_version_id is not None
                and _cur.version_id not in _seen_refresh
            ):
                if _cur.correction_of_version_id == sought_id:
                    return True
                _seen_refresh.add(_cur.version_id)
                _cur = _chain_for_refresh.get(_cur.correction_of_version_id)
            return False

        _new_overlay_root_id = _refresh_root_id(_overlay)
        for _pred_id in sorted(_predecessor_overlay_ids):
            _pred = _chain_for_refresh.get(_pred_id)
            if _pred is None or _pred.provision_id != _overlay.provision_id:
                continue
            if _pred.transaction.recorded_at > corr_recorded_at:
                continue
            if _refresh_root_id(_pred) != _new_overlay_root_id:
                continue
            _pred_superseded = False
            for _other_id in _predecessor_overlay_ids:
                if _other_id == _pred_id:
                    continue
                _other = _chain_for_refresh.get(_other_id)
                if (
                    _other is not None
                    and _other.transaction.recorded_at <= corr_recorded_at
                    and _refresh_chain_contains(_other, _pred.version_id)
                ):
                    _pred_superseded = True
                    break
            if _pred_superseded:
                continue
            _refreshed_predecessor = replace(
                _pred,
                version_id=f"{_pred.provision_id}@{corr.operation_id}-predecessor-refresh",
                original_text=_overlay.original_text,
                normalized_text=_overlay.normalized_text,
                transaction=TransactionInterval(recorded_at=corr_recorded_at),
                source_id=_overlay.source_id or _pred.source_id,
                evidence_ids=tuple(sorted(set(_pred.evidence_ids) | set(_overlay.evidence_ids))),
                correction_of_version_id=_pred.version_id,
            )
            if not any(v.version_id == _refreshed_predecessor.version_id for v in _state.chain):
                _state.chain.append(_refreshed_predecessor)
                _predecessor_overlay_ids.add(_refreshed_predecessor.version_id)
        if corr.operation_id not in _state.correction_operation_ids:
            _state.correction_operation_ids.append(corr.operation_id)
        if evidence_index and not corr_ev_verified:
            _bump(_state, UncertaintyStatus.INSUFFICIENT_EVIDENCE)
        if _has_downstream_original:
            _bump(_state, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        if any(
            _conflict.kind == "CONTRADICTORY_CORRECTIONS" and corr.operation_id in _conflict.operation_ids
            for _conflict in conflicts
        ):
            _bump(_state, UncertaintyStatus.CONFLICTING_SOURCES)
        _current_after_append = {v.version_id: v for v in _state.chain}

        def _root_id_for(version_id: str) -> str:
            _seen: set[str] = set()
            _cur = _current_after_append.get(version_id)
            while (
                _cur is not None
                and _cur.correction_of_version_id is not None
                and _cur.correction_of_version_id in _current_after_append
                and _cur.version_id not in _seen
            ):
                _seen.add(_cur.version_id)
                _cur = _current_after_append[_cur.correction_of_version_id]
            return _cur.version_id if _cur is not None else version_id

        if _root_id_for(_state.current_version_id) == _root_id_for(_target_version.version_id):
            _state.original_text = _corrected_value
            _state.normalized_text = normalize_text(_corrected_value)
            _state.current_version_id = _overlay.version_id
            _state.repealed = _overlay_repealed
            _state.repeal_text = _overlay_repeal_text
        applications.append(
            _corr_application(
                ExecutionStatus.APPLIED,
                ValidationStatus.VALID if corr_ev_verified else ValidationStatus.UNKNOWN,
                ConflictStatus.NONE,
                "append-only correction overlay applied; original version preserved",
                resulting_version_id=_overlay.version_id,
                prior_version_id=_target_version.version_id,
            )
        )

    # ---- repeal events bookkeeping --------------------------------------
    # (converted repeal ops already replayed; expose raw events)
    repeal_events_sorted = tuple(sorted(repeals, key=lambda e: e.event_id))

    # ---- invalid corrections as applications ----------------------------
    for inv in sorted(invalid_corrections, key=lambda c: c.correction_operation_id):
        applications.append(
            OperationApplication(
                operation_id=inv.correction_operation_id,
                operation_type=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                target_id=inv.corrects_operation_id,
                source_amendment_id=inv.source_amendment_id,
                status=ExecutionStatus.INVALID,
                validation_status=ValidationStatus.INVALID,
                conflict_status=ConflictStatus.NONE,
                effective_date=inv.effective_date,
                legal_order=0,
                evidence_ids=tuple(sorted(set(inv.evidence_ids))),
                evidence_verified=False,
                reason=inv.note or "invalid correction target",
                corrects_operation_id=inv.corrects_operation_id or None,
                unknown_effective=not is_known(inv.effective_date),
            )
        )

    # ---- outputs ---------------------------------------------------------
    applied_list = sorted([a for a in applications if a.status == ExecutionStatus.APPLIED], key=_app_key)
    invalid_list = sorted([a for a in applications if a.status == ExecutionStatus.INVALID], key=_app_key)
    unresolved_list = sorted(
        [a for a in applications if a.status in {ExecutionStatus.UNRESOLVED, ExecutionStatus.NOT_APPLIED_UNKNOWN_DATE}],
        key=_app_key,
    )
    pending_list = sorted([a for a in applications if a.status == ExecutionStatus.PENDING], key=_app_key)
    conflicting_list = sorted([a for a in applications if a.status == ExecutionStatus.CONFLICT], key=_app_key)
    applications_sorted = sorted(applications, key=_app_key)

    replayed_provisions: list[ReplayedProvision] = []
    all_versions: list[ProvisionVersion] = []
    for pid in sorted(states.keys()):
        st = states[pid]
        chain = tuple(st.chain)
        all_versions.extend(chain)
        uncertainty = _state_uncertainty(st)
        if st.conflicted:
            uncertainty = UncertaintyStatus.CONFLICTING_SOURCES
        replayed_provisions.append(
            ReplayedProvision(
                provision_id=st.provision_id,
                instrument_id=st.instrument_id,
                provision_label=st.provision_label,
                provision_number=st.provision_number,
                provision_type=st.provision_type,
                container=st.container,
                scope=st.scope,
                original_text=st.original_text,
                normalized_text=normalize_text(st.original_text),
                repealed=st.repealed,
                repeal_text=st.repeal_text,
                repeal_date=st.repeal_date,
                partial_repeal=st.partial_repeal,
                version_id=st.current_version_id,
                base_version_id=st.base_version_id,
                applied_operation_ids=tuple(sorted(st.applied_operation_ids)),
                conflicting_operation_ids=tuple(sorted(st.conflicting_operation_ids)),
                invalid_operation_ids=tuple(sorted(st.invalid_operation_ids)),
                correction_operation_ids=tuple(sorted(st.correction_operation_ids)),
                evidence_ids=tuple(sorted(set(st.evidence_ids))),
                source_ids=tuple(sorted(set(st.source_ids))),
                uncertainty=uncertainty,
                version_chain=chain,
            )
        )

    _all_versions_by_id = {v.version_id: v for v in all_versions}

    def _correction_depth(version: ProvisionVersion) -> int:
        depth = 0
        seen: set[str] = set()
        cur = version
        while (
            cur.correction_of_version_id is not None
            and cur.correction_of_version_id in _all_versions_by_id
            and cur.version_id not in seen
        ):
            seen.add(cur.version_id)
            depth += 1
            cur = _all_versions_by_id[cur.correction_of_version_id]
        return depth

    all_versions.sort(
        key=lambda v: (
            v.provision_id,
            v.transaction.recorded_at,
            _correction_depth(v),
            v.version_id,
        )
    )

    # evidence output: resolved registry entries used + everything provided, sorted
    evidence_out = tuple(sorted(evidence, key=lambda e: e.evidence_id))

    # commencement output deterministic
    commencement_sorted = tuple(
        sorted({(c.target_id, c.status.value, c.commencement_date, c.condition, c.event_ids, c.evidence_ids, c.source_amendment_ids, c.delayed, c.retroactive, c.reason): c for c in commencement_results}.values(), key=lambda c: c.target_id)
    )

    _application_status_by_id: dict[str, ExecutionStatus] = {}
    for _app in applications:
        _application_status_by_id.setdefault(_app.operation_id, _app.status)
    corrections_sorted = tuple(
        replace(
            c,
            status=_correction_outcome_by_id.get(
                c.correction_operation_id,
                _application_status_by_id.get(c.correction_operation_id, c.status),
            ),
        )
        for c in correction_resolution.corrections
    )
    invalid_corrections_sorted = correction_resolution.invalid
    conflicts_sorted = tuple(sorted({c.conflict_id: c for c in conflicts}.values(), key=lambda c: c.conflict_id))

    # combine corrections in output (applied + invalid)
    all_corrections = tuple(sorted(list(corrections_sorted) + list(invalid_corrections_sorted), key=lambda c: c.correction_operation_id))

    # aggregate uncertainty
    agg = UncertaintyStatus.EXACT
    for p in replayed_provisions:
        if _UNCERTAINTY_RANK.get(p.uncertainty, 0) > _UNCERTAINTY_RANK.get(agg, 0):
            agg = p.uncertainty
    if conflicts_sorted and agg != UncertaintyStatus.CONFLICTING_SOURCES:
        agg = UncertaintyStatus.CONFLICTING_SOURCES
    if (unresolved_list or invalid_list) and agg == UncertaintyStatus.EXACT:
        agg = UncertaintyStatus.UNRESOLVED_AMENDMENT

    # referenced evidence ids + provided evidence ids
    referenced_evidence = sorted(evidence_ids_seen | {e for p in replayed_provisions for e in p.evidence_ids})

    return ReplayResult(
        provisions=tuple(replayed_provisions),
        versions=tuple(all_versions),
        applications=tuple(applications_sorted),
        applied=tuple(applied_list),
        invalid=tuple(invalid_list),
        unresolved=tuple(unresolved_list),
        pending=tuple(pending_list),
        conflicting=tuple(conflicting_list),
        conflicts=conflicts_sorted,
        corrections=all_corrections,
        commencement=commencement_sorted,
        repeals=repeal_events_sorted,
        transitional=tuple(sorted(transitional, key=lambda t: t.transitional_id)),
        evidence=evidence_out,
        evidence_ids=tuple(referenced_evidence),
        missing_evidence=tuple(sorted(missing_evidence)),
        renumbered=dict(sorted(renumbered.items())),
        moved=dict(sorted(moved.items())),
        scope_changes=dict(sorted(scope_changes.items())),
        instruments_repealed=tuple(sorted(instruments_repealed)),
        uncertainty=agg,
        as_of_legal=as_of_legal,
        as_of_transaction=as_of_t,
        recorded_at=recorded_sys,
    )


def _merge_kw(kw: dict, **defaults) -> dict:
    merged = dict(defaults)
    merged.update(kw)
    return merged


def _app_key(a: OperationApplication) -> tuple:
    return (a.operation_id, a.operation_type.value, a.target_id, a.source_amendment_id, a.status.value)


def _instrument_of(pid: str, instruments: Sequence[LegalInstrument], provisions: Sequence[LegalProvision]) -> str:
    for p in provisions:
        if p.provision_id == pid:
            return p.instrument_id
    return ""


def _label_of(pid: str, provisions: Sequence[LegalProvision]) -> str:
    for p in provisions:
        if p.provision_id == pid:
            return p.provision_label
    return pid


def _number_of(pid: str, provisions: Sequence[LegalProvision]) -> str | None:
    for p in provisions:
        if p.provision_id == pid:
            return p.provision_number
    return None


def _type_of(pid: str, provisions: Sequence[LegalProvision]) -> str:
    for p in provisions:
        if p.provision_id == pid:
            return p.provision_type
    return "SECTION"


def _container_of(pid: str, provisions: Sequence[LegalProvision]) -> str | None:
    for p in provisions:
        if p.provision_id == pid:
            return p.container
    return None


def _scope_of(pid: str, provisions: Sequence[LegalProvision]) -> str | None:
    for p in provisions:
        if p.provision_id == pid:
            return p.scope
    return None


def _target_exists(op: AmendmentOperation, known_provisions: set[str], known_instruments: set[str]) -> bool:
    if not op.target_id:
        return False
    t = op.operation_type
    if t == AmendmentOperationType.REPEAL_INSTRUMENT:
        return op.target_id in known_instruments or op.target_id in known_provisions
    if t in _COMMENCEMENT_TYPES:
        return op.target_id in known_instruments or op.target_id in known_provisions or op.target_id in known_instruments
    return op.target_id in known_provisions or op.target_id in known_instruments


def _mark_target(
    states: dict[str, _ProvisionState],
    target: str,
    known_instruments: set[str],
    instruments_repealed: set[str],
    version_id,
    uncertainty: UncertaintyStatus,
    op_id: str,
    invalid: bool,
    conflicted: bool,
    known_provision_ids: set[str] | None = None,
    conflicting: bool = False,
) -> None:
    st = states.get(target)
    if st is None:
        return
    if invalid:
        st.invalid_operation_ids.append(op_id)
    if conflicting:
        st.conflicting_operation_ids.append(op_id)
        st.conflicted = True
    _bump(st, uncertainty)


def _apply_operation(
    op: AmendmentOperation,
    states: dict[str, _ProvisionState],
    known_instruments: set[str],
    instruments_repealed: set[str],
    recorded_sys: datetime,
    eff: LegalDate,
    renumbered: dict[str, str],
    moved: dict[str, str],
    scope_changes: dict[str, str],
    known_provision_ids: set[str],
    base_app,
    corrections_by_target: dict[str, list[str]],
    conflicts_sink: list | None = None,
    exact_recorded_at: bool = False,
) -> list[OperationApplication]:
    """Apply a validated, non-conflicting operation.  Returns applications."""

    def _close(*args, **kwargs):
        kwargs.setdefault("exact_recorded_at", exact_recorded_at)
        return _close_and_append_version(*args, **kwargs)

    op_type = op.operation_type
    target = op.target_id
    applied_correction_ids = tuple(sorted(corrections_by_target.get(op.operation_id, [])))

    # ---- instrument-wide repeal -----------------------------------------
    if op_type == AmendmentOperationType.REPEAL_INSTRUMENT:
        if is_known(eff) and eff.value is not None:
            for _pid, _st in sorted(states.items()):
                if (_st.instrument_id == target or _pid == target) and _st.chain:
                    _prev_start = _st.chain[-1].legal_interval.start
                    if is_known(_prev_start) and _prev_start.value is not None and eff.value < _prev_start.value:
                        _bump(_st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
                        return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.CONFLICTING_SOURCES, "effective date precedes a current legal version start; inverted interval rejected", applied_correction_ids=applied_correction_ids)]
        # A12: partial repeal does not mark the instrument itself repealed.
        if not _is_partial(op):
            instruments_repealed.add(target)
        repealed_ids: list[str] = []
        for pid, st in sorted(states.items()):
            if st.instrument_id == target or pid == target:
                partial = _is_partial(op)
                if not partial:
                    new_version = _close(st, op, recorded_sys, eff, repealed=True, repeal_text=op.repeal_text)
                    st.repealed = True
                    st.repeal_text = op.repeal_text
                    st.repeal_date = eff
                    st.applied_operation_ids.append(op.operation_id)
                    repealed_ids.append(pid)
                else:
                    st.partial_repeal = True
                    _bump(st, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
                    affected = op.repeal_text or (op.payload.get("affected_text_reference") if op.payload else None)
                    if affected is not None and affected in st.original_text:
                        new_text = st.original_text.replace(affected, "")
                        _close(st, op, recorded_sys, eff, original_text=new_text, repeal_text=affected)
                        st.original_text = new_text
                        st.normalized_text = normalize_text(new_text)
                        st.applied_operation_ids.append(op.operation_id)
                        repealed_ids.append(pid)
                    else:
                        _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        # instrument with no provisions still repealed at instrument level
        if _is_partial(op):
            if repealed_ids:
                app = base_app(
                    ExecutionStatus.APPLIED,
                    ValidationStatus.VALID,
                    ConflictStatus.NONE,
                    f"partial instrument repeal applied; affected provisions: {sorted(repealed_ids)}",
                    applied_correction_ids=applied_correction_ids,
                )
            else:
                app = base_app(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.CONFLICTING_SOURCES,
                    "partial instrument repeal affected text not found in any matching provision",
                    applied_correction_ids=applied_correction_ids,
                )
        else:
            app = base_app(
                ExecutionStatus.APPLIED,
                ValidationStatus.VALID,
                ConflictStatus.NONE,
                f"instrument {target!r} repealed; provisions repealed: {sorted(repealed_ids)}",
                applied_correction_ids=applied_correction_ids,
            )
        return [app]

    st = states.get(target)
    if st is None:
        # Only REPEAL_INSTRUMENT (handled above) has an instrument-level effect
        # in this function.  A provision operation targeted at an instrument
        # performs no declared provision effect here; never report APPLIED.
        return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "operation targets an instrument, not a provision; no provision effect applied", applied_correction_ids=applied_correction_ids)]

    # missing baseline text is never fabricated
    if not st.has_baseline and op_type in _TEXT_MUTATING:
        st.applied_operation_ids  # no-op
        _bump(st, UncertaintyStatus.MISSING_BASELINE_TEXT)
        return [
            base_app(
                ExecutionStatus.UNRESOLVED,
                ValidationStatus.UNKNOWN,
                ConflictStatus.NONE,
                "no baseline text for target; missing baseline is not fabricated",
                applied_correction_ids=applied_correction_ids,
            )
        ]

    # H3: never let LegalInterval construction escape as an uncontrolled crash.
    # An operation effective before the current legal version starts would
    # invert that version's interval; fail closed as UNRESOLVED instead.
    if st.chain and is_known(eff) and eff.value is not None:
        _prev_start = st.chain[-1].legal_interval.start
        if is_known(_prev_start) and _prev_start.value is not None and eff.value < _prev_start.value:
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [
                base_app(
                    ExecutionStatus.UNRESOLVED,
                    ValidationStatus.UNKNOWN,
                    ConflictStatus.CONFLICTING_SOURCES,
                    "effective date precedes current legal version start; inverted interval rejected",
                    applied_correction_ids=applied_correction_ids,
                )
            ]

    st.applied_operation_ids.append(op.operation_id)
    for cid in applied_correction_ids:
        st.correction_operation_ids.append(cid)

    # ---- provision-level operations -------------------------------------
    if op_type == AmendmentOperationType.REPLACE_TEXT:
        old = st.original_text
        if op.old_text is not None:
            if op.old_text not in old:
                # conflict: expected old text not present
                st.conflicting_operation_ids.append(op.operation_id)
                st.conflicted = True
                _bump(st, UncertaintyStatus.CONFLICTING_SOURCES)
                # remove the applied marker we added
                st.applied_operation_ids.pop()
                if conflicts_sink is not None:
                    conflicts_sink.append(
                        Conflict(
                            conflict_id=f"old-text-mismatch:{target}:{op.operation_id}",
                            kind="OLD_TEXT_MISMATCH",
                            target_id=target,
                            operation_ids=(op.operation_id,),
                            description="old_text not found in current provision text; operation not applied",
                            conflict_status=ConflictStatus.CONFLICTING_SOURCES,
                            evidence_ids=_op_evidence(op),
                            source_amendment_ids=(op.source_amendment_id,),
                        )
                    )
                return [
                    base_app(
                        ExecutionStatus.CONFLICT,
                        ValidationStatus.NEEDS_OWNER_REVIEW,
                        ConflictStatus.CONFLICTING_SOURCES,
                        f"old_text not found in current provision text; not applied",
                        applied_correction_ids=applied_correction_ids,
                    )
                ]
            new_text = old.replace(op.old_text, op.new_text or "")
        else:
            new_text = op.new_text or ""
        new_version = _close(st, op, recorded_sys, eff, original_text=new_text)
        st.original_text = new_text
        st.normalized_text = normalize_text(new_text)
        app = base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, "replace text applied", resulting_version_id=new_version.version_id, prior_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)
        app = replace(app, resulting_version_id=new_version.version_id, prior_version_id=_prior_id(st, new_version))
        return [app]

    if op_type == AmendmentOperationType.INSERT_TEXT:
        insert = op.insert_text if op.insert_text is not None else (op.new_text or "")
        old = st.original_text
        position = op.payload.get("position") if op.payload else None
        if position == "prefix":
            new_text = insert + old
        elif position == "start":
            new_text = insert + old
        elif position == "suffix" or position is None:
            new_text = old + insert
        elif position == "end":
            new_text = old + insert
        else:
            new_text = old + insert
        new_version = _close(st, op, recorded_sys, eff, original_text=new_text)
        st.original_text = new_text
        st.normalized_text = normalize_text(new_text)
        app = base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, "insert text applied", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)
        return [app]

    if op_type == AmendmentOperationType.DELETE_TEXT:
        old = st.original_text
        if op.delete_text is not None:
            if op.delete_text not in old:
                st.conflicting_operation_ids.append(op.operation_id)
                st.conflicted = True
                _bump(st, UncertaintyStatus.CONFLICTING_SOURCES)
                st.applied_operation_ids.pop()
                if conflicts_sink is not None:
                    conflicts_sink.append(
                        Conflict(
                            conflict_id=f"delete-text-mismatch:{target}:{op.operation_id}",
                            kind="DELETE_TEXT_MISMATCH",
                            target_id=target,
                            operation_ids=(op.operation_id,),
                            description="delete_text not found in current provision text; operation not applied",
                            conflict_status=ConflictStatus.CONFLICTING_SOURCES,
                            evidence_ids=_op_evidence(op),
                            source_amendment_ids=(op.source_amendment_id,),
                        )
                    )
                return [base_app(ExecutionStatus.CONFLICT, ValidationStatus.NEEDS_OWNER_REVIEW, ConflictStatus.CONFLICTING_SOURCES, "delete_text not found; not applied", applied_correction_ids=applied_correction_ids)]
            new_text = old.replace(op.delete_text, "")
        else:
            new_text = ""  # delete whole text content (not a provision repeal)
        new_version = _close(st, op, recorded_sys, eff, original_text=new_text)
        st.original_text = new_text
        st.normalized_text = normalize_text(new_text)
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, "delete text applied", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]

    if op_type == AmendmentOperationType.RETROACTIVE_EFFECT:
        # ordering already used retroactive date; apply payload (text) if any
        if op.new_text is not None:
            old = st.original_text
            if op.old_text is not None:
                if op.old_text not in old:
                    st.conflicting_operation_ids.append(op.operation_id)
                    st.conflicted = True
                    _bump(st, UncertaintyStatus.CONFLICTING_SOURCES)
                    st.applied_operation_ids.pop()
                    if conflicts_sink is not None:
                        conflicts_sink.append(
                            Conflict(
                                conflict_id=f"retroactive-old-text-mismatch:{target}:{op.operation_id}",
                                kind="OLD_TEXT_MISMATCH",
                                target_id=target,
                                operation_ids=(op.operation_id,),
                                description="retroactive old_text not found; operation not applied",
                                conflict_status=ConflictStatus.CONFLICTING_SOURCES,
                                evidence_ids=_op_evidence(op),
                                source_amendment_ids=(op.source_amendment_id,),
                            )
                        )
                    return [base_app(ExecutionStatus.CONFLICT, ValidationStatus.NEEDS_OWNER_REVIEW, ConflictStatus.CONFLICTING_SOURCES, "retroactive old_text not found; not applied", applied_correction_ids=applied_correction_ids)]
                new_text = old.replace(op.old_text, op.new_text)
            else:
                new_text = op.new_text
        else:
            new_text = st.original_text
        effective_retro = op.new_effective_date if (op.new_effective_date and is_known(op.new_effective_date)) else eff
        try:
            new_version = _close(st, op, recorded_sys, effective_retro, original_text=new_text)
        except ValueError:
            # R1: retroactive reconstruction would create an inverted interval;
            # fail closed as UNRESOLVED, never crash replay / silently invert.
            if st.applied_operation_ids and st.applied_operation_ids[-1] == op.operation_id:
                st.applied_operation_ids.pop()
            _bump(st, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.CONFLICTING_SOURCES, "retroactive ordering would create inverted interval; not applied", applied_correction_ids=applied_correction_ids)]
        st.original_text = new_text
        st.normalized_text = normalize_text(new_text)
        _bump(st, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, "retroactive effect applied; ordering uses retroactive date", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]

    if op_type == AmendmentOperationType.REPEAL_PROVISION:
        partial = _is_partial(op)
        if partial:
            affected = op.repeal_text or (op.payload.get("affected_text_reference") if op.payload else None)
            st.partial_repeal = True
            _bump(st, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
            if affected is not None and affected in st.original_text:
                new_text = st.original_text.replace(affected, "")
                new_version = _close(st, op, recorded_sys, eff, original_text=new_text, repeal_text=affected)
                st.original_text = new_text
                st.normalized_text = normalize_text(new_text)
                return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, "partial repeal applied; affected text removed and remainder preserved", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]
            # Affected text missing/unidentifiable: never fabricate a remainder.
            if st.applied_operation_ids and st.applied_operation_ids[-1] == op.operation_id:
                st.applied_operation_ids.pop()
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.CONFLICTING_SOURCES, "partial repeal affected text not found; resulting text not reconstructable", applied_correction_ids=applied_correction_ids)]
        new_version = _close(st, op, recorded_sys, eff, repealed=True, repeal_text=op.repeal_text)
        st.repealed = True
        st.repeal_text = op.repeal_text
        st.repeal_date = eff
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, "provision repealed", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]

    if op_type == AmendmentOperationType.RENUMBER_PROVISION:
        if not _is_nonempty_str(op.new_provision_number):
            if st.applied_operation_ids and st.applied_operation_ids[-1] == op.operation_id:
                st.applied_operation_ids.pop()
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "renumber requires new_provision_number", applied_correction_ids=applied_correction_ids)]
        old_number = st.provision_number
        st.provision_number = op.new_provision_number
        if op.new_provision_number:
            renumbered[target] = op.new_provision_number
        new_version = _close(st, op, recorded_sys, eff)
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, f"renumbered {old_number!r} -> {op.new_provision_number!r}; stable provision_id unchanged", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]

    if op_type == AmendmentOperationType.MOVE_PROVISION:
        if not _is_nonempty_str(op.new_container) and not _is_nonempty_str(op.new_scope):
            if st.applied_operation_ids and st.applied_operation_ids[-1] == op.operation_id:
                st.applied_operation_ids.pop()
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "move requires new_container or new_scope", applied_correction_ids=applied_correction_ids)]
        if _is_nonempty_str(op.new_container):
            st.container = op.new_container
            moved[target] = op.new_container
        if _is_nonempty_str(op.new_scope):
            st.scope = op.new_scope
        new_version = _close(st, op, recorded_sys, eff)
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, f"moved to container {st.container!r}; stable provision_id unchanged", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]

    if op_type == AmendmentOperationType.MODIFY_SCOPE:
        if not _is_nonempty_str(op.new_scope):
            if st.applied_operation_ids and st.applied_operation_ids[-1] == op.operation_id:
                st.applied_operation_ids.pop()
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "modify scope requires new_scope", applied_correction_ids=applied_correction_ids)]
        st.scope = op.new_scope
        scope_changes[target] = op.new_scope or ""
        new_version = _close(st, op, recorded_sys, eff)
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, f"scope modified to {op.new_scope!r}", resulting_version_id=new_version.version_id, applied_correction_ids=applied_correction_ids)]

    if op_type in _COMMENCEMENT_TYPES:
        # Commencement-only: no text change.  The version boundary is the
        # commencement date itself; an unknown/conflicting/conditional date
        # fails closed instead of silently commencing at `eff`.
        nd = op.new_effective_date
        if nd is None or not is_known(nd):
            if st.applied_operation_ids and st.applied_operation_ids[-1] == op.operation_id:
                st.applied_operation_ids.pop()
            _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
            return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.CONFLICTING_SOURCES if nd is not None and nd.knowledge == DateKnowledge.CONFLICTING else ConflictStatus.NONE, "commencement date unknown/conflicting/conditional; commencement not applied", applied_correction_ids=applied_correction_ids)]
        kind = "delay commencement" if op_type == AmendmentOperationType.DELAY_COMMENCEMENT else "set effective date"
        # Commencement operations gate legal effect; they do not themselves
        # create a text version.  Late-recorded gates are materialised as
        # overlays after the main legal replay in replay_amendments.
        return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, kind, resulting_version_id=None, applied_correction_ids=applied_correction_ids)]

    if op_type == AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT:
        # A standalone correction has no targeted resulting version in this
        # state and creates no overlay here.  It must be replayed through
        # replay_amendments (which appends correction overlays); never APPLIED.
        st.applied_operation_ids.pop()
        _bump(st, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "standalone correction cannot be applied without the targeted operation replay; use replay_amendments", applied_correction_ids=applied_correction_ids)]

    # unknown operation type -> unresolved, never silently applied
    st.applied_operation_ids.pop()
    return [base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, f"unknown operation type {op_type!r}", applied_correction_ids=applied_correction_ids)]


def _prior_id(st: _ProvisionState, new_version: ProvisionVersion) -> str | None:
    chain = st.chain
    if len(chain) >= 2:
        return chain[-2].version_id
    return None


def _is_partial(op: AmendmentOperation) -> bool:
    if op.payload:
        v = op.payload.get("partial", "")
        if str(v).lower() in {"true", "1", "yes"}:
            return True
    # affected text reference implies partial repeal
    if op.operation_type == AmendmentOperationType.REPEAL_PROVISION and op.payload and op.payload.get("affected_text_reference"):
        return True
    return False


# ---------------------------------------------------------------------------
# Standalone single-operation application (public)
# ---------------------------------------------------------------------------


def apply_operation(
    op: AmendmentOperation,
    provision: ProvisionVersion,
    *,
    recorded_at: datetime | None = None,
    known_targets: Sequence[str] = (),
    known_instruments: Sequence[str] = (),
    known_evidence: Sequence[str] = (),
    instrument_id: str = "",
) -> AppliedOperation:
    """Apply a single operation to a single provision version (deterministic).

    Returns the outcome + reconstructed version.  Invalid targets, unknown
    effective dates, conflicts and missing evidence are reported, never
    silently applied.  For full deterministic multi-operation replay use
    :func:`replay_amendments`.
    """

    if recorded_at is not None:
        recorded_sys = ensure_system_time(recorded_at, "recorded_at")
        _exact_recorded_at = True
    elif getattr(op, "recorded_at", None) is not None:
        recorded_sys = ensure_system_time(op.recorded_at, "operation.recorded_at")
        _exact_recorded_at = True
    else:
        recorded_sys = REPLAY_EPOCH
        _exact_recorded_at = False
    pid = provision.provision_id
    st = _ProvisionState(
        provision_id=pid,
        instrument_id=instrument_id,
        provision_label=pid,
        provision_number=None,
        provision_type="SECTION",
        container=None,
        scope=None,
        original_text=provision.original_text,
        normalized_text=provision.normalized_text or normalize_text(provision.original_text),
        repealed=provision.repealed,
        repeal_text=provision.repeal_text,
        repeal_date=None,
        partial_repeal=False,
        source_id=provision.source_id,
        evidence_ids=list(provision.evidence_ids),
        source_ids=[provision.source_id] if provision.source_id else [],
        unknown_fields=list(provision.unknown_fields),
        base_version_id=provision.version_id,
        current_version_id=provision.version_id,
        chain=[provision],
        applied_operation_ids=[],
        conflicting_operation_ids=[],
        invalid_operation_ids=[],
        correction_operation_ids=[],
    )

    ev_ids = _op_evidence(op)
    issues = list(validate_operation(op, known_targets=list(known_targets) or [pid], known_instruments=list(known_instruments), known_evidence=list(known_evidence)))

    def base_app(status, validation, conflict, reason, **kw):
        return OperationApplication(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            target_id=op.target_id,
            source_amendment_id=op.source_amendment_id,
            status=status,
            validation_status=validation,
            conflict_status=conflict,
            effective_date=op.effective_date,
            legal_order=op.legal_order,
            evidence_ids=ev_ids,
            evidence_verified=bool(ev_ids),
            reason=reason,
            issues=tuple(issues),
            corrects_operation_id=op.corrects_operation_id,
            original_text_reference=op.original_text_reference,
            resulting_text_reference=op.resulting_text_reference,
            old_text=op.old_text,
            new_text=op.new_text,
            **_merge_kw(kw, unknown_effective=not _effective_known(op)),
        )

    known_provision_ids = set(known_targets) | {pid}
    known_instruments_set = set(known_instruments) | ({instrument_id} if instrument_id else set())

    # H9: honour an input non-pending/invalid/conflicted status standalone too.
    if (
        op.execution_status != ExecutionStatus.PENDING
        or op.validation_status == ValidationStatus.INVALID
        or op.conflict_status in {ConflictStatus.CONFLICTING_SOURCES, ConflictStatus.UNRESOLVED}
    ):
        if op.execution_status == ExecutionStatus.APPLIED:
            _status, _validation = ExecutionStatus.PENDING, ValidationStatus.VALID if op.validation_status == ValidationStatus.VALID else ValidationStatus.UNKNOWN
            _reason = "operation already marked APPLIED on input; not re-applied"
        elif op.execution_status == ExecutionStatus.CONFLICT or op.conflict_status == ConflictStatus.CONFLICTING_SOURCES:
            _status, _validation = ExecutionStatus.CONFLICT, ValidationStatus.NEEDS_OWNER_REVIEW
            _reason = "operation input is conflicted; not applied"
        elif op.execution_status == ExecutionStatus.INVALID or op.validation_status == ValidationStatus.INVALID:
            _status, _validation = ExecutionStatus.INVALID, ValidationStatus.INVALID
            _reason = "operation input is invalid; not applied"
        else:
            _status, _validation = op.execution_status, ValidationStatus.UNKNOWN
            _reason = f"operation input status {op.execution_status.value} is not pending; not applied"
        return AppliedOperation(application=base_app(_status, _validation, op.conflict_status, _reason), resulting_version=None)

    # invalid target
    if op.target_id != pid and op.operation_type not in _COMMENCEMENT_TYPES and op.target_id not in known_provision_ids and op.target_id not in known_instruments_set:
        app = base_app(ExecutionStatus.INVALID, ValidationStatus.INVALID, ConflictStatus.NONE, f"unknown target {op.target_id!r}")
        return AppliedOperation(application=app, resulting_version=None)

    if not _effective_known(op):
        app = base_app(ExecutionStatus.NOT_APPLIED_UNKNOWN_DATE, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "effective date unknown; not applied", unknown_effective=True)
        return AppliedOperation(application=app, resulting_version=None)

    eff = effective_order_date(op)
    results = _apply_operation(
        op,
        {pid: st},
        known_instruments_set,
        set(),
        recorded_sys,
        eff,
        {},
        {},
        {},
        known_provision_ids,
        base_app,
        {},
        None,
        exact_recorded_at=_exact_recorded_at,
    )
    app = results[0] if results else base_app(ExecutionStatus.UNRESOLVED, ValidationStatus.UNKNOWN, ConflictStatus.NONE, "no application")
    resulting = st.chain[-1] if len(st.chain) > 1 else None
    return AppliedOperation(application=app, resulting_version=resulting if isinstance(resulting, ProvisionVersion) else None)


def apply_operations(
    operations: Sequence[AmendmentOperation],
    base_versions: Sequence[ProvisionVersion],
    **kwargs,
) -> ReplayResult:
    return replay_amendments(base_versions, operations, **kwargs)


def apply_amendment(amendment: AmendmentInstrument, operations: Sequence[AmendmentOperation], base_versions: Sequence[ProvisionVersion], **kwargs) -> ReplayResult:
    return replay_amendments(base_versions, operations, amendments=[amendment], **kwargs)


def apply_amendments(base_versions, operations, **kwargs) -> ReplayResult:
    return replay_amendments(base_versions, operations, **kwargs)


def replay(base_versions, operations, **kwargs) -> ReplayResult:
    return replay_amendments(base_versions, operations, **kwargs)


def replay_operations(base_versions, operations, **kwargs) -> ReplayResult:
    return replay_amendments(base_versions, operations, **kwargs)
