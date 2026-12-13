"""Correction resolution for amendment replay.

Resolves ``CORRECT_PREVIOUS_AMENDMENT`` operations deterministically: target
lookup, correction-on-correction chains, cycles, contradictory corrections and
duplicate operation ids.  Shared ordering/record primitives live in
:mod:`temporal_engine.temporal`.

Provenance: moved verbatim in STEP08 from
:mod:`temporal_engine.amendments`; this module never imports it.
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass, replace
from enum import Enum
from typing import Mapping, Sequence

from .domain import (
    AmendmentOperation,
    AmendmentOperationType,
    ConflictStatus,
    ExecutionStatus,
    LegalDate,
)
from .temporal import (
    _op_evidence,
    _operation_dedup_key,
    operation_sort_key,
)

__all__ = ["Conflict", "Correction", "CorrectionResolution", "apply_corrections", "resolve_corrections", "correct_operation"]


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
