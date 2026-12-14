"""STEP06-D7 Q4: exhaustive 9072-combination property (synthetic only).

Property (STEP06_DIRECTOR_DECISION §3.4): if an unknown source is present
under the cutoff, ``status`` is neither ``KNOWN_COMMENCED`` nor
``NOT_YET_COMMENCED``; the accepted set is exactly
``{NOT_APPLICABLE, CONDITIONAL, CONFLICTING, MISSING_COMMENCEMENT,
KNOWN_WITH_UNKNOWN_COMMENCEMENT}``.  Generator axes are the researcher's
measured labels: instrument 9 x amendment 6 x event 6 x operation 7 x
known_at 2 x as_of_legal 2 = 9072 combinations, run as subTests of one
method.  The unknown-present classifier below is independent of the
implementation (decision §3.4 bullets; research §9).

Declared exclusions: ``BEFORE_RECORD`` is not generated, and invalid
textual injection is not generated.  ``_legal_date_kind`` maps
``BEFORE_RECORD`` to ``KNOWN_COMMENCED`` even when ``value is None``, so
the existing ``assert chosen.value is not None`` can trip; pre-existing,
outside R1, recorded as residual RES-3.
"""
from __future__ import annotations

import itertools
import unittest
from datetime import date

from temporal_engine.amendments import commencement_of
from temporal_engine.commencement import CommencementStatus
from temporal_engine.domain import (
    AmendmentInstrument,
    AmendmentOperation,
    AmendmentOperationType,
    CommencementEvent,
    ConflictStatus,
    DateKnowledge,
    DatePrecision,
    ExecutionStatus,
    LegalDate,
    LegalInstrument,
    LegalInstrumentType,
    ValidationStatus,
)

from test_task003b_temporal_integrity import T1, T3, T4

KNOWN = date(2023, 1, 1)
AS_OF = date(2024, 6, 1)

UNKNOWN = LegalDate.unknown()
NPA = LegalDate.not_applicable()
COND = LegalDate(
    value=None, precision=DatePrecision.UNKNOWN,
    knowledge=DateKnowledge.CONDITIONAL, uncertainty="cond",
)
CONF = LegalDate(
    value=None, precision=DatePrecision.UNKNOWN,
    knowledge=DateKnowledge.CONFLICTING,
)
KNOWN_D = LegalDate.known(KNOWN)

ACCEPTED_WITH_UNKNOWN = {
    CommencementStatus.NOT_APPLICABLE,
    CommencementStatus.CONDITIONAL,
    CommencementStatus.CONFLICTING,
    CommencementStatus.MISSING_COMMENCEMENT,
    CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT,
}
NO_INFO_REASON = (
    "no commencement information found; missing commencement is not 'in force'"
)

# Instrument pairs are (commencement_date, effective_date); the "known"
# label below is built through the default effective_date instead (see
# _build_instrument) and kept as its own axis value so the measured
# 9 x 6 x 6 x 7 x 2 x 2 = 9072 count is preserved.
INSTRUMENT = {
    "none": None,
    "known": (KNOWN_D, UNKNOWN),
    "both_known": (KNOWN_D, KNOWN_D),
    "unknown": (UNKNOWN, UNKNOWN),
    "unk_then_known": (UNKNOWN, KNOWN_D),
    "known_then_unk": (KNOWN_D, UNKNOWN),
    "npa": (NPA, UNKNOWN),
    "cond": (COND, UNKNOWN),
    "conf": (CONF, UNKNOWN),
}
AMENDMENT = {
    "none": None, "known": KNOWN_D, "unknown": UNKNOWN,
    "npa": NPA, "cond": COND, "conf": CONF,
}
EVENT = ("none", "known", "unknown_date", "recorded_none",
         "unknown_kind", "after_cutoff_unknown")
OPERATION = ("none", "known", "missing_date", "unknown_kind",
             "npa", "cond", "conf")
KNOWN_AT = (None, T3)
AS_OF_LEGAL = (None, AS_OF)


def _build_instrument(label, pair):
    if pair is None:
        return None
    commencement, effective = pair
    if label == "known":
        # Default effective_date (unknown), as in the measured generator.
        return LegalInstrument(
            instrument_id="p1", jurisdiction_id="j",
            instrument_type=LegalInstrumentType.LEGISLATION, title="t",
            commencement_date=commencement,
        )
    return LegalInstrument(
        instrument_id="p1", jurisdiction_id="j",
        instrument_type=LegalInstrumentType.LEGISLATION, title="t",
        commencement_date=commencement, effective_date=effective,
    )


def _build_amendment(d):
    if d is None:
        return None
    return AmendmentInstrument(
        amendment_id="p1", jurisdiction_id="j", title="a", source_id="s",
        effective_date=d,
    )


def _build_event(kind):
    if kind == "none":
        return None
    if kind == "known":
        return CommencementEvent("e1", "p1", KNOWN_D, None, False, "ev", "a", T1)
    if kind == "unknown_date":
        return CommencementEvent("e1", "p1", UNKNOWN, None, True, "ev", "a", T1)
    if kind == "recorded_none":
        return CommencementEvent("e1", "p1", KNOWN_D, None, False, "ev", "a", None)
    if kind == "unknown_kind":
        return CommencementEvent("e1", "p1", UNKNOWN, None, False, "ev", "a", T1)
    if kind == "after_cutoff_unknown":
        return CommencementEvent("e1", "p1", UNKNOWN, None, True, "ev", "a", T4)
    raise AssertionError(kind)


def _build_operation(kind):
    if kind == "none":
        return None
    nd = {
        "known": KNOWN_D, "missing_date": None, "unknown_kind": UNKNOWN,
        "npa": NPA, "cond": COND, "conf": CONF,
    }[kind]
    return AmendmentOperation(
        operation_id="d1", operation_type=AmendmentOperationType.DELAY_COMMENCEMENT,
        target_id="p1", source_amendment_id="a", evidence_id="ev",
        effective_date=KNOWN_D, original_text_reference=None,
        resulting_text_reference=None, execution_status=ExecutionStatus.PENDING,
        validation_status=ValidationStatus.VALID, conflict_status=ConflictStatus.NONE,
        legal_order=1, recorded_at=T1, new_effective_date=nd,
    )


def _unknown_present(inst, am, event, operation, known_at) -> bool:
    """Independent classifier (decision §3.4), not the implementation's flags."""
    if inst is not None and any(
        d.knowledge == DateKnowledge.UNKNOWN
        for d in (inst.commencement_date, inst.effective_date)
    ):
        return True
    if am is not None and am.effective_date.knowledge == DateKnowledge.UNKNOWN:
        return True
    if event is not None:
        if event.recorded_at is None:
            return True
        filtered = known_at is not None and event.recorded_at > known_at
        if not filtered and (
            event.unknown_date
            or event.commencement_date.knowledge == DateKnowledge.UNKNOWN
        ):
            return True
    if operation is not None:
        nd = operation.new_effective_date
        if nd is None or nd.knowledge == DateKnowledge.UNKNOWN:
            return True
    return False


class Step06Property(unittest.TestCase):
    def test_no_known_or_not_yet_when_unknown_present(self) -> None:
        count = 0
        for (ik, ip), (ak, ad), ek, ok, known_at, as_of in itertools.product(
            INSTRUMENT.items(), AMENDMENT.items(), EVENT, OPERATION,
            KNOWN_AT, AS_OF_LEGAL,
        ):
            count += 1
            inst = _build_instrument(ik, ip)
            am = _build_amendment(ad)
            event = _build_event(ek)
            operation = _build_operation(ok)
            unknown = _unknown_present(inst, am, event, operation, known_at)
            res = commencement_of(
                "p1",
                instrument=inst, amendment=am,
                commencements=[event] if event is not None else [],
                operations=[operation] if operation is not None else [],
                as_of_legal=as_of, known_at=known_at,
            )
            with self.subTest(
                instrument=ik, amendment=ak, event=ek, operation=ok,
                known_at=known_at, as_of_legal=as_of,
            ):
                if unknown:
                    self.assertIn(res.status, ACCEPTED_WITH_UNKNOWN)
                    self.assertNotIn(
                        res.status,
                        {CommencementStatus.KNOWN_COMMENCED,
                         CommencementStatus.NOT_YET_COMMENCED},
                    )
                if res.status == CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT:
                    self.assertNotEqual(res.missing_causes, ())
                if (
                    res.status == CommencementStatus.MISSING_COMMENCEMENT
                    and res.missing_causes == ()
                ):
                    self.assertEqual(res.reason, NO_INFO_REASON)
        self.assertEqual(count, 9072)


if __name__ == "__main__":
    unittest.main()
