"""Temporal query and citation engine.

Public seams operate on immutable `ProvisionVersion` and `AmendmentOperation`
value objects. No database access is exposed to consumers. No legal result is
fabricated when evidence or baseline text is missing.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from difflib import unified_diff
from typing import Mapping, Sequence

from .domain import (
    AmendmentOperation,
    AmendmentOperationType,
    ConflictStatus,
    EvidenceRecord,
    LegalCitation,
    LegalInterval,
    ProvisionVersion,
    UncertaintyStatus, CommencementEvent, ConditionFulfillment,
)
from .temporal import VersionSelection, _legacy_operation_precedes, _require_operations, compare_versions, is_known, provision_at, commencement_uncertainty, ensure_system_time, _require_commencements, _require_commencement_sources, _require_condition_fulfillment_sources, commencement_events_after_ceiling, condition_fulfillments_after_ceiling  # the two counters live in .commencement and are re-exported here

REPEAL_OPERATIONS = {AmendmentOperationType.REPEAL_PROVISION, AmendmentOperationType.REPEAL_INSTRUMENT}


@dataclass(frozen=True)
class QueryResult:
    provision_id: str
    legal_date: date | None
    transaction_time: datetime | None
    version: ProvisionVersion | None
    uncertainty: UncertaintyStatus
    conflict_status: ConflictStatus
    original_text: str | None
    normalized_text: str | None
    source_id: str | None
    evidence_ids: tuple[str, ...]
    effective_period: LegalInterval | None
    reason: str
    candidates: tuple[ProvisionVersion, ...] = ()
    unknown_candidates: tuple[ProvisionVersion, ...] = ()
    repealed: bool = False; known_at_ceiling: datetime | None = None; operations_after_ceiling: int = 0; commencement_events_after_ceiling: int = 0; condition_fulfillments_after_ceiling: int = 0

    @property
    def has_provenance(self) -> bool:
        return bool(self.source_id and self.evidence_ids)

    @property
    def is_exact(self) -> bool:
        return self.version is not None and self.uncertainty == UncertaintyStatus.EXACT


@dataclass(frozen=True)
class HistoricalComparison:
    provision_id: str
    date_a: date
    date_b: date
    version_a_id: str | None
    version_b_id: str | None
    original_text_a: str | None
    original_text_b: str | None
    text_changed: bool | None
    diff: tuple[str, ...]
    uncertainty: UncertaintyStatus
    conflict_status: ConflictStatus
    evidence_ids: tuple[str, ...]
    result_a: QueryResult
    result_b: QueryResult


@dataclass(frozen=True)
class Provenance:
    version_id: str
    source_id: str
    evidence_ids: tuple[str, ...]
    original_text_reference: str | None
    content_hash: str | None
    source_authenticity_status: str
    source_integrity_status: str
    text_extraction_accuracy_status: str
    legal_interpretation_status: str
    legal_effect_status: str
    unknown_fields: tuple[str, ...]
    note: str


class TemporalQueryEngine:
    def __init__(self, versions: Sequence[ProvisionVersion] = (), operations: Sequence[AmendmentOperation] = (), evidence: Mapping[str, EvidenceRecord] | None = None, commencements: Sequence[CommencementEvent] = (), *, storage: object | None = None, fulfillments: Sequence[ConditionFulfillment] = ()) -> None:
        self.versions = tuple(versions)
        _require_operations(operations); _require_commencements(commencements); _require_commencement_sources(storage, commencements); _require_condition_fulfillment_sources(storage, fulfillments); self.operations = tuple(operations); self.commencements = tuple(commencements); self.fulfillments = tuple(fulfillments); self.storage = storage
        self._evidence_supplied = evidence is not None
        self.evidence = dict(evidence or {})

    def retrieve_provision_as_of(self, provision_id: str, legal_date: date | str, transaction_time: datetime | None = None) -> QueryResult:
        """Get provision at legal date, optionally as known at transaction time."""
        selection = provision_at(self.versions, provision_id, _coerce_date(legal_date), transaction_time, commencements=self.commencements, fulfillments=self.fulfillments)
        return self._from_selection(provision_id, selection, transaction_time)

    def retrieve_bitemporal(self, provision_id: str, legal_date: date | str, transaction_time: datetime, **kwargs: object) -> QueryResult:
        """Bitemporal retrieval: legal validity at date, as known at transaction time."""
        return self.retrieve_provision_as_of(provision_id, legal_date, transaction_time)

    def compare_versions_at_dates(self, provision_id: str, date_a: date | str, date_b: date | str, transaction_time: datetime | None = None) -> HistoricalComparison:
        a = self.retrieve_provision_as_of(provision_id, date_a, transaction_time)
        b = self.retrieve_provision_as_of(provision_id, date_b, transaction_time)
        text_a = a.original_text
        text_b = b.original_text
        if text_a is None or text_b is None:
            changed: bool | None = None
            diff: tuple[str, ...] = ()
            uncertainty = UncertaintyStatus.MISSING_BASELINE_TEXT if not text_a or not text_b else UncertaintyStatus.PARTIALLY_RECONSTRUCTED
            if a.uncertainty != UncertaintyStatus.EXACT or b.uncertainty != UncertaintyStatus.EXACT:
                uncertainty = a.uncertainty if a.uncertainty != UncertaintyStatus.EXACT else b.uncertainty
        else:
            changed = text_a != text_b
            diff = tuple(unified_diff(text_a.splitlines(keepends=True), text_b.splitlines(keepends=True), fromfile=a.version.version_id if a.version else "a", tofile=b.version.version_id if b.version else "b"))
            if a.uncertainty != UncertaintyStatus.EXACT or b.uncertainty != UncertaintyStatus.EXACT:
                uncertainty = UncertaintyStatus.PARTIALLY_RECONSTRUCTED
            elif not a.has_provenance or not b.has_provenance:
                uncertainty = UncertaintyStatus.INSUFFICIENT_EVIDENCE
            else:
                uncertainty = UncertaintyStatus.EXACT
        conflict = ConflictStatus.CONFLICTING_SOURCES if ConflictStatus.CONFLICTING_SOURCES in {a.conflict_status, b.conflict_status} else ConflictStatus.NONE
        evidence = tuple(sorted(set(a.evidence_ids + b.evidence_ids)))
        return HistoricalComparison(
            provision_id=provision_id,
            date_a=_coerce_date(date_a),
            date_b=_coerce_date(date_b),
            version_a_id=a.version.version_id if a.version else None,
            version_b_id=b.version.version_id if b.version else None,
            original_text_a=text_a,
            original_text_b=text_b,
            text_changed=changed,
            diff=diff,
            uncertainty=uncertainty,
            conflict_status=conflict,
            evidence_ids=evidence,
            result_a=a,
            result_b=b,
        )

    def compare(self, provision_id: str, date_a: date | str, date_b: date | str, transaction_time: datetime | None = None) -> HistoricalComparison:
        return self.compare_versions_at_dates(provision_id, date_a, date_b, transaction_time)

    def amendment_history(self, target_id: str) -> tuple[AmendmentOperation, ...]:
        return tuple(sorted((op for op in self.operations if op.target_id == target_id), key=lambda op: (_effective_sort(op), op.legal_order, op.source_amendment_id, op.operation_id)))

    def repeal_history(self, target_id: str) -> tuple[AmendmentOperation, ...]:
        return tuple(op for op in self.amendment_history(target_id) if op.operation_type in REPEAL_OPERATIONS)

    def provenance(self, version: ProvisionVersion) -> Provenance:
        evidence = [self.evidence[eid] for eid in version.evidence_ids if eid in self.evidence]
        missing = bool(version.evidence_ids) and len(evidence) != len(version.evidence_ids)
        uncertainty_note = "checksum alone does not prove legal authenticity; legal interpretation and legal effect are not determined"
        if not version.source_id or not version.evidence_ids:
            uncertainty_note += "; insufficient evidence"
        if missing:
            uncertainty_note += "; evidence references missing"
        return Provenance(
            version_id=version.version_id,
            source_id=version.source_id,
            evidence_ids=version.evidence_ids,
            original_text_reference=version.original_text_reference if hasattr(version, "original_text_reference") else None,
            content_hash=version.content_hash,
            source_authenticity_status="UNKNOWN" if not evidence else "EVIDENCE_LINKED_NOT_LEGAL_AUTHORITY",
            source_integrity_status="HASH_RECORDED" if version.content_hash else "UNKNOWN",
            text_extraction_accuracy_status="UNKNOWN" if not evidence else "EVIDENCE_LINKED_NOT_VERIFIED_EXTRACTION",
            legal_interpretation_status="NOT_DETERMINED",
            legal_effect_status="NOT_DETERMINED",
            unknown_fields=version.unknown_fields,
            note=uncertainty_note,
        )

    def resolve_citation(self, citation: LegalCitation, known_targets: set[str] | None = None) -> LegalCitation:
        """Conservative citation resolution. No target is invented."""
        targets = known_targets if known_targets is not None else {v.provision_id for v in self.versions}
        if citation.target_provision_id is None and citation.target_instrument_id is None:
            return _citation_with(citation, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        target_id = citation.target_provision_id or citation.target_instrument_id or ""
        if target_id not in targets and target_id not in {op.target_id for op in self.operations}:
            return _citation_with(citation, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        if citation.resolution_status == UncertaintyStatus.CONFLICTING_SOURCES:
            return citation
        return _citation_with(citation, UncertaintyStatus.EXACT)

    def get_effective_period(self, version: ProvisionVersion) -> LegalInterval:
        return version.legal_interval

    def _from_selection(self, provision_id: str, selection: VersionSelection, transaction_time: datetime | None) -> QueryResult:
        version = selection.version if isinstance(selection.version, ProvisionVersion) else None
        uncertainty = selection.uncertainty
        conflict_status = selection.conflict_status
        reason = selection.reason
        # Every downgrade below moves the reason with it. The selection arrives
        # saying "ok" when it settled on EXACT, so a downgrade that left the
        # reason alone would hand a caller "ok" for a result this door has just
        # declared partial: the reason is the field a caller reports from, and a
        # clean reason on a downgraded result is a wrong answer that looks like a
        # right one. The status value is the reason, as the commencement
        # downgrade below already sets it and as the direct path already does.
        if version is not None and not version.original_text:
            uncertainty = UncertaintyStatus.MISSING_BASELINE_TEXT
            reason = uncertainty.value
        elif version is not None and not version.source_id:
            uncertainty = UncertaintyStatus.INSUFFICIENT_EVIDENCE
            reason = uncertainty.value
        elif version is not None and not version.evidence_ids and uncertainty == UncertaintyStatus.EXACT:
            # Evidence-less synthetic tests can be exact only if caller opts in; default engine is conservative.
            uncertainty = UncertaintyStatus.INSUFFICIENT_EVIDENCE
            reason = uncertainty.value
        elif (
            version is not None
            and getattr(self, "_evidence_supplied", False)
            and uncertainty == UncertaintyStatus.EXACT
            and any(eid not in self.evidence for eid in version.evidence_ids)
        ):
            uncertainty = UncertaintyStatus.INSUFFICIENT_EVIDENCE
            reason = uncertainty.value
        elif (
            version is not None
            and uncertainty == UncertaintyStatus.EXACT
            and _legacy_operation_precedes(self.operations, provision_id, selection.legal_date)
        ):
            # F6/F7: an operation with unknown recorded time may precede this
            # version legally; a downstream EXACT claim would hide that gap.
            uncertainty = UncertaintyStatus.PARTIALLY_RECONSTRUCTED
            reason = uncertainty.value
        if version is not None and uncertainty == UncertaintyStatus.EXACT:
            known_at = ensure_system_time(transaction_time) if transaction_time is not None else None
            if self.storage is not None:
                from .storage import commencement_events_for, condition_fulfillments_for
                commencements = commencement_events_for(self.storage, provision_id, known_at)
                fulfillments = condition_fulfillments_for(self.storage, known_at)
            else:
                commencements = self.commencements
                fulfillments = self.fulfillments
            _gate_uncertainty = commencement_uncertainty(
                provision_id,
                self.operations,
                commencements,
                known_at=known_at,
                fulfillments=fulfillments,
            )
            if _gate_uncertainty is not None:
                uncertainty, _gate_conflict = _gate_uncertainty
                reason = UncertaintyStatus.UNRESOLVED_AMENDMENT.value
                if _gate_conflict is not ConflictStatus.NONE:
                    conflict_status = _gate_conflict
        # STEP13 increment 1 (display only): inherit the selector ceiling
        # from the selection. The line-99 provision_at exemption carries no
        # operations context, so that path's count is always 0; fall back to
        # this engine's own operations so QueryResult reports a true count.
        _known_at_ceiling = getattr(selection, "known_at_ceiling", None)
        _operations_after_ceiling = getattr(selection, "operations_after_ceiling", 0)
        if _known_at_ceiling is not None and not _operations_after_ceiling:
            _operations_after_ceiling = sum(
                1 for _op in self.operations
                if _op.recorded_at is not None and _op.recorded_at > _known_at_ceiling
            )
        # PR #3 review item 1: the event counters, on the same ceiling and the
        # same strict cut as the operations counter, so the door shows what the
        # ceiling cut instead of a bare EXACT.  Inherited from the selection
        # when the selector had the event context; otherwise recomputed here
        # from this engine's own sources.  A storage-backed engine has no
        # in-memory event context (storage is the one authority, and its fetch
        # pushes the cutoff into SQL), so both counts stay 0 there: this field
        # reports records the door could see were cut, and a cutoff-pushed
        # fetch cannot see them.  Pinned in
        # tests/test_step13_cutoff_parity.py, Step13QueryDoorEventCounters.
        _commencement_events_after_ceiling = getattr(
            selection, "commencement_events_after_ceiling", 0
        )
        _condition_fulfillments_after_ceiling = getattr(
            selection, "condition_fulfillments_after_ceiling", 0
        )
        if _known_at_ceiling is not None and not (
            _commencement_events_after_ceiling or _condition_fulfillments_after_ceiling
        ):
            _commencement_events_after_ceiling = commencement_events_after_ceiling(
                provision_id, self.commencements, _known_at_ceiling
            )
            _condition_fulfillments_after_ceiling = condition_fulfillments_after_ceiling(
                provision_id, self.commencements, self.fulfillments, _known_at_ceiling
            )
        return QueryResult(
            provision_id=provision_id,
            legal_date=selection.legal_date,
            transaction_time=transaction_time or selection.transaction_time,
            version=version,
            uncertainty=uncertainty,
            conflict_status=conflict_status,
            original_text=version.original_text if version else None,
            normalized_text=version.normalized_text if version else None,
            source_id=selection.source_id or (version.source_id if version else None),
            evidence_ids=selection.evidence_ids or (version.evidence_ids if version else ()),
            effective_period=version.legal_interval if version else None,
            reason=reason,
            candidates=tuple(v for v in selection.candidates if isinstance(v, ProvisionVersion)),
            unknown_candidates=tuple(v for v in selection.unknown_candidates if isinstance(v, ProvisionVersion)),
            repealed=bool(version.repealed) if version else False,
            known_at_ceiling=_known_at_ceiling,
            operations_after_ceiling=_operations_after_ceiling,
            commencement_events_after_ceiling=_commencement_events_after_ceiling,
            condition_fulfillments_after_ceiling=_condition_fulfillments_after_ceiling,
        )


def _citation_with(citation: LegalCitation, status: UncertaintyStatus) -> LegalCitation:
    return LegalCitation(
        citation_id=citation.citation_id,
        source_provision_id=citation.source_provision_id,
        target_provision_id=citation.target_provision_id,
        target_instrument_id=citation.target_instrument_id,
        citation_text=citation.citation_text,
        citation_type=citation.citation_type,
        resolution_status=status,
        evidence_id=citation.evidence_id,
    )


def _coerce_date(value: date | str) -> date:
    if isinstance(value, date):
        return value
    return date.fromisoformat(value)


def _effective_sort(op: AmendmentOperation) -> str:
    # A1: CONFLICTING/CONDITIONAL/UNKNOWN never sort as if known.
    d = op.effective_date
    return d.value.isoformat() if is_known(d) and d.value else "9999-12-31"
