"""STEP08 golden scenario builders (synthetic only).

The ``base``/``prov``/``op``/``event`` constructors, the date constants and
``scenarios()`` are ported verbatim from the research probe
(``/tmp/h2sim/probe.py``) so the golden fixture records exactly the 19
scenario set that produced the STEP08 research evidence.  ``project()``
is the probe's ``ser_result`` plus the ``order`` and ``detect_conflicts``
blocks (as in the research golden generator) plus the STEP08-D9 ``commencement``
and ``resolver`` blocks; every value is JSON-native (lists, never tuples).

This module imports only public API.  ``apply_corrections`` is imported on
its own line so that STEP08 phase 2 changes exactly that import line (its
home moves from ``temporal_engine.amendments`` to
``temporal_engine.corrections``).
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from temporal_engine.corrections import apply_corrections
from temporal_engine.amendments import detect_conflicts, order_operations, replay_amendments
from temporal_engine.domain import (
    AmendmentOperation,
    AmendmentOperationType,
    CommencementEvent,
    ConflictStatus,
    DateKnowledge,
    DatePrecision,
    ExecutionStatus,
    LegalDate,
    LegalInterval,
    LegalProvision,
    ProvisionVersion,
    TransactionInterval,
    ValidationStatus,
)

UTC = timezone.utc
T1 = datetime(2024, 1, 1, tzinfo=UTC)
T2 = datetime(2024, 2, 1, tzinfo=UTC)
T3 = datetime(2024, 3, 1, tzinfo=UTC)
REC = datetime(2024, 6, 1, tzinfo=UTC)
SYN = "SYNTHETIC_NOT_REAL_EGYPTIAN_LAW"


def base(pid="p1", start=date(2020, 1, 1), text=SYN + " original"):
    return ProvisionVersion(
        version_id=f"base-{pid}", provision_id=pid, original_text=text, normalized_text=text.replace(SYN + " ", ""),
        legal_interval=LegalInterval(start=LegalDate.known(start), end=LegalDate.not_applicable()),
        transaction=TransactionInterval(recorded_at=datetime(2019, 1, 1, tzinfo=UTC)), source_id="src", evidence_ids=("ev",),
    )


def prov(*pids):
    return [LegalProvision(provision_id=p, instrument_id="inst", provision_label="Art1", provision_number="1") for p in (pids or ("p1",))]


def op(oid, eff, txt, otype=AmendmentOperationType.REPLACE_TEXT, *, recorded_at=None,
       corrects_operation_id=None, old_text=None, new_effective_date=None, target_id="p1",
       legal_order=0, execution_status=ExecutionStatus.PENDING,
       validation_status=ValidationStatus.VALID, conflict_status=ConflictStatus.NONE,
       payload=None, precision=DatePrecision.DAY, new_effective_ld=None):
    if isinstance(eff, LegalDate):
        effd = eff
    else:
        effd = LegalDate.known(eff, precision=precision)
    if new_effective_ld is not None:
        ned = new_effective_ld
    elif new_effective_date is not None:
        ned = LegalDate.known(new_effective_date)
    else:
        ned = None
    return AmendmentOperation(
        operation_id=oid, operation_type=otype, target_id=target_id, source_amendment_id="amd", evidence_id="ev",
        effective_date=effd, original_text_reference=None, resulting_text_reference=None,
        old_text=old_text, new_text=txt, execution_status=execution_status, validation_status=validation_status,
        conflict_status=conflict_status, evidence_ids=("ev",), recorded_at=recorded_at,
        corrects_operation_id=corrects_operation_id, new_effective_date=ned,
        legal_order=legal_order, payload=payload or {},
    )


def event(eid, d, *, recorded_at=T1, condition=None, unknown=False, target_id="p1"):
    return CommencementEvent(
        event_id=eid, target_id=target_id, commencement_date=d, condition=condition,
        unknown_date=unknown, evidence_id="ev", source_amendment_id="amd", recorded_at=recorded_at,
    )


UNKNOWN = LegalDate.unknown(original_text="?")
CONDITIONAL = LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.CONDITIONAL, uncertainty="condition")
CONFLICTING = LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.CONFLICTING)
NOT_APPLICABLE = LegalDate.not_applicable()
BEFORE_RECORD = LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.BEFORE_RECORD)


def scenarios():
    out = {}
    out["retro_replace"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[
            op("replace", date(2020, 6, 1), SYN + " replaced", old_text="original"),
            op("retro", date(2023, 1, 1), SYN + " retro", otype=AmendmentOperationType.RETROACTIVE_EFFECT,
               new_effective_date=date(2020, 6, 1), old_text="original"),
        ],
    )
    out["retro_unknown_nd"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[
            op("replace", date(2020, 6, 1), SYN + " replaced", old_text="original"),
            op("retro", date(2023, 1, 1), SYN + " retro", otype=AmendmentOperationType.RETROACTIVE_EFFECT,
               new_effective_ld=UNKNOWN, old_text="original"),
        ],
    )
    out["delay_moves_text"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[
            op("text", date(2021, 1, 1), SYN + " v1", old_text="original", recorded_at=T1),
            op("delay", date(2021, 6, 1), None, otype=AmendmentOperationType.DELAY_COMMENCEMENT,
               new_effective_date=date(2022, 1, 1), recorded_at=T1),
        ],
    )
    out["delay_late_recorded_cutoff"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC, as_of_transaction=T2,
        operations=[
            op("text", date(2021, 1, 1), SYN + " v1", old_text="original", recorded_at=T1),
            op("delay", date(2021, 6, 1), None, otype=AmendmentOperationType.DELAY_COMMENCEMENT,
               new_effective_date=date(2022, 1, 1), recorded_at=T3),
        ],
    )
    out["set_effective"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[
            op("text", date(2021, 1, 1), SYN + " v1", old_text="original", recorded_at=T1),
            op("set", date(2021, 2, 1), None, otype=AmendmentOperationType.SET_EFFECTIVE_DATE,
               new_effective_date=date(2023, 1, 1), recorded_at=T1),
        ],
    )
    out["conditional_event"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        commencements=[event("e1", CONDITIONAL, condition="ratification")],
        operations=[op("text", date(2021, 1, 1), SYN + " v1", old_text="original", recorded_at=T1)],
    )
    out["conflicting_event"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        commencements=[event("e1", CONFLICTING)],
        operations=[op("text", date(2021, 1, 1), SYN + " v1", old_text="original", recorded_at=T1)],
    )
    out["unknown_effective"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[op("u", UNKNOWN, SYN + " v1", old_text="original", recorded_at=T1)],
    )
    out["not_applicable_effective"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[op("na", NOT_APPLICABLE, SYN + " v1", old_text="original", recorded_at=T1)],
    )
    out["before_record_effective"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[op("br", BEFORE_RECORD, SYN + " v1", old_text="original", recorded_at=T1)],
    )
    out["year_precision"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[
            op("year", date(2023, 1, 1), SYN + " year", old_text="original", precision=DatePrecision.YEAR, recorded_at=T1),
            op("day", date(2023, 6, 15), SYN + " day", old_text="original", recorded_at=T1),
        ],
    )
    out["correction_chain"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=T3,
        operations=[
            op("a1", date(2021, 1, 1), "v1", old_text="original", recorded_at=T1),
            op("c1", date(2021, 1, 1), "v1-corrected", otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
               recorded_at=T3, corrects_operation_id="a1", old_text="original"),
        ],
    )
    out["h6_baseline"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[
            op("a", date(2022, 1, 1), "A", old_text="original", recorded_at=T1),
            op("b", date(2023, 1, 1), "B", old_text="original", recorded_at=T1),
        ],
    )
    out["same_slot"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[
            op("a", date(2022, 1, 1), "A", old_text="original", recorded_at=T1),
            op("b", date(2022, 1, 1), "B", old_text="original", recorded_at=T1),
        ],
    )
    out["same_slot_legal_order"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[
            op("a", date(2022, 1, 1), "A", old_text="original", recorded_at=T1, legal_order=1),
            op("b", date(2022, 1, 1), "B", old_text="original", recorded_at=T1, legal_order=2),
        ],
    )
    out["multi_target"] = dict(
        base_versions=[base(), base("p2", text=SYN + " second")], provisions=prov("p1", "p2"), recorded_at=REC,
        operations=[
            op("t1", date(2021, 1, 1), SYN + " one", old_text="original", recorded_at=T1),
            op("t2", date(2021, 1, 1), SYN + " two", old_text="second", target_id="p2", recorded_at=T1),
            op("d2", date(2021, 6, 1), None, otype=AmendmentOperationType.DELAY_COMMENCEMENT,
               new_effective_date=date(2022, 1, 1), target_id="p2", recorded_at=T1),
        ],
    )
    out["retro_plus_delay"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[
            op("text", date(2021, 1, 1), SYN + " v1", old_text="original", recorded_at=T1),
            op("delay", date(2021, 6, 1), None, otype=AmendmentOperationType.DELAY_COMMENCEMENT,
               new_effective_date=date(2022, 6, 1), recorded_at=T1),
            op("retro", date(2023, 1, 1), SYN + " retro", otype=AmendmentOperationType.RETROACTIVE_EFFECT,
               new_effective_date=date(2020, 1, 1), old_text="original", recorded_at=T2),
        ],
    )
    out["legal_order_tie"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[
            op("b", date(2021, 1, 1), SYN + " B", old_text="original", recorded_at=T1, legal_order=2),
            op("a", date(2021, 1, 1), SYN + " A", old_text="original", recorded_at=T1, legal_order=1),
        ],
    )
    out["recorded_order"] = dict(
        base_versions=[base()], provisions=prov(), recorded_at=REC,
        operations=[
            op("later", date(2021, 1, 1), SYN + " later", old_text="original", recorded_at=T2),
            op("earlier", date(2021, 1, 1), SYN + " earlier", old_text="original", recorded_at=T1),
        ],
    )
    return out


def _ser_order(operations):
    po = order_operations(operations)
    ids = [o.operation_id for o in po.operations]
    pairs = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            relation, cause = po.relation(a, b)
            pairs.append([a, b, relation.value, cause.value if cause else None])
    return {
        "ordered": [o.operation_id for o in po.ordered],
        "spans": [
            [s[0], s[1].isoformat() if s[1] else None, s[2].isoformat() if s[2] else None,
             s[3].value if s[3] else None]
            for s in po.spans
        ],
        "unorderable": [[p.first_id, p.second_id, p.cause.value] for p in po.unorderable],
        "relations": pairs,
    }


def _ser_resolver(operations):
    resolution = apply_corrections(operations)
    return {
        "effective": [
            [o.operation_id, o.operation_type.value, o.execution_status.value, o.validation_status.value]
            for o in resolution.effective_operations
        ],
        "corrections": [
            [c.correction_operation_id, c.corrects_operation_id, list(c.corrected_fields),
             dict(c.previous_values), dict(c.corrected_values), list(c.chain), c.status.value]
            for c in resolution.corrections
        ],
        "invalid": [
            [c.correction_operation_id, c.corrects_operation_id, c.status.value]
            for c in resolution.invalid
        ],
        "conflicts": [
            [c.conflict_id, c.kind, list(c.operation_ids)] for c in resolution.conflicts
        ],
    }


def project(scenario):
    """Full STEP08 projection (D9 §3.2) of one scenario's replay kwargs."""
    result = replay_amendments(**scenario)
    return {
        "applications": [
            [a.operation_id, a.status.value, a.conflict_status.value,
             a.effective_date.value.isoformat() if a.effective_date.value else None,
             a.effective_date.knowledge.value, a.effective_date.precision.value,
             a.commencement_status.value if a.commencement_status else None]
            for a in result.applications
        ],
        "conflicts": [[c.conflict_id, c.kind, list(c.operation_ids)] for c in result.conflicts],
        "provisions": [[p.provision_id, p.original_text, p.repealed, getattr(p, "partial_repeal", None)] for p in result.provisions],
        "versions": [
            [v.version_id, v.original_text,
             v.legal_interval.start.value.isoformat() if v.legal_interval.start.value else None,
             v.legal_interval.end.value.isoformat() if v.legal_interval.end.value else None]
            for v in result.versions
        ],
        "uncertainty": result.uncertainty.value,
        "renumbered": dict(result.renumbered),
        "moved": dict(result.moved),
        "order": _ser_order(scenario["operations"]),
        "detect_conflicts": [
            [c.conflict_id, c.kind, list(c.operation_ids)] for c in detect_conflicts(scenario["operations"])
        ],
        "commencement": [
            [c.target_id, c.status.value, list(c.missing_causes)] for c in result.commencement
        ],
        "resolver": _ser_resolver(scenario["operations"]),
    }
