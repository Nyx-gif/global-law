"""STEP05-D6: mixed known + unknown commencement (``commencement_of``).

Synthetic only.  AC1-AC10 follow STEP05_MIXED_RESEARCH_REPORT §8 literally;
AC11 pins the accepted INVALID-operation divergence from
STEP05_DIRECTOR_DECISION §3.5.  Helpers are imported only from
``test_task003b_temporal_integrity`` and the STEP04 fixtures pattern
(``_ev``) from ``test_step04_events_recorded_at``; no existing file is edited.
"""
from __future__ import annotations

import unittest
from datetime import date

from temporal_engine.amendments import commencement_of
from temporal_engine.commencement import CommencementStatus, commencement_gate
from temporal_engine.domain import (
    AmendmentOperationType,
    CommencementEvent,
    DateKnowledge,
    DatePrecision,
    LegalDate,
    LegalInstrument,
    LegalInstrumentType,
    ValidationStatus,
)

from test_step04_events_recorded_at import _ev
from test_task003b_temporal_integrity import T1, T2, T3, T4, op

KNOWN_DATE = date(2023, 1, 1)
FUTURE_DATE = date(2025, 1, 1)
AS_OF_LEGAL = date(2024, 6, 1)
REASON_KNOWN_UNKNOWN = "known commencement date; unknown commencement sources present"
REASON_NOT_YET_UNKNOWN = (
    "commencement after as_of_legal; unknown commencement sources present"
)

CONDITIONAL_DATE = LegalDate(
    value=None, precision=DatePrecision.UNKNOWN,
    knowledge=DateKnowledge.CONDITIONAL, uncertainty="conditional commencement",
)
CONFLICTING_DATE = LegalDate(
    value=None, precision=DatePrecision.UNKNOWN,
    knowledge=DateKnowledge.CONFLICTING, uncertainty="conflicting",
)


def _ev_with_date(eid, legal_date, *, recorded=T1):
    return CommencementEvent(eid, "p1", legal_date, None, False, "ev", "amd", recorded)


def _delay(oid, *, new_effective_date=None, validation_status=ValidationStatus.VALID):
    return op(
        oid, date(2022, 1, 1), None,
        otype=AmendmentOperationType.DELAY_COMMENCEMENT, recorded_at=T2,
        new_effective_date=new_effective_date, validation_status=validation_status,
    )


def _ac1():
    return {
        "commencements": [_ev("e1", recorded=T1), _ev("e2", recorded=None)],
        "operations": [],
    }


def _ac2():
    return {
        "commencements": [_ev("e1", recorded=T1), _ev("e3", unknown=True, recorded=T1)],
        "operations": [],
    }


def _ac3():
    return {
        "commencements": [],
        "operations": [
            _delay("d1", new_effective_date=KNOWN_DATE),
            _delay("d2", new_effective_date=None),
        ],
    }


def _ac4():
    instrument = LegalInstrument(
        instrument_id="inst", jurisdiction_id="synthetic-jurisdiction",
        instrument_type=LegalInstrumentType.LEGISLATION, title="Synthetic instrument",
        commencement_date=LegalDate.known(KNOWN_DATE),
    )
    return {
        "commencements": [_ev("e2", recorded=None)],
        "operations": [],
        "instrument": instrument,
    }


def _ac5():
    return {
        "commencements": [
            _ev("e1", d=FUTURE_DATE, recorded=T1),
            _ev("e2", recorded=None),
        ],
        "operations": [],
        "as_of_legal": AS_OF_LEGAL,
    }


def _ac6():
    return {
        "commencements": [
            _ev("e1", recorded=T1),
            _ev("e6", d=date(2023, 2, 1), recorded=T1),
            _ev("e2", recorded=None),
        ],
        "operations": [],
    }


def _ac7():
    return {
        "commencements": [
            _ev("e1", recorded=T1),
            _ev_with_date("e_cond", CONDITIONAL_DATE),
        ],
        "operations": [],
    }


def _ac8():
    return {
        "commencements": [
            _ev("e1", recorded=T1),
            _ev_with_date("e_npa", LegalDate.not_applicable()),
        ],
        "operations": [],
    }


def _ac9():
    return {
        "commencements": [
            _ev("e1", recorded=T1),
            _ev("e_late", d=date(2024, 1, 1), recorded=T4),
            _ev("e_late_unknown", unknown=True, recorded=T4),
        ],
        "operations": [],
    }


class Step05MixedCommencement(unittest.TestCase):
    def test_ac1_none_recorded_event_with_known_event(self) -> None:
        res = commencement_of("p1", known_at=T3, **_ac1())
        self.assertEqual(res.status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT)
        self.assertEqual(res.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res.reason, REASON_KNOWN_UNKNOWN)
        self.assertEqual(res.event_ids, ("e1",))

    def test_ac2_unknown_date_event_with_known_event(self) -> None:
        res = commencement_of("p1", known_at=T3, **_ac2())
        self.assertEqual(res.status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT)
        self.assertEqual(res.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res.reason, REASON_KNOWN_UNKNOWN)
        self.assertEqual(res.event_ids, ("e1", "e3"))

    def test_ac3_operation_without_new_effective_date(self) -> None:
        res = commencement_of("p1", known_at=T3, **_ac3())
        self.assertEqual(res.status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT)
        self.assertEqual(res.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res.reason, REASON_KNOWN_UNKNOWN)

    def test_ac4_instrument_known_date_with_none_event(self) -> None:
        res = commencement_of("p1", known_at=T3, **_ac4())
        self.assertEqual(res.status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT)
        self.assertEqual(res.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res.reason, REASON_KNOWN_UNKNOWN)

    def test_ac5_not_yet_with_missing(self) -> None:
        res = commencement_of("p1", known_at=T3, **_ac5())
        self.assertEqual(res.status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT)
        self.assertEqual(res.commencement_date.value, FUTURE_DATE)
        self.assertEqual(res.reason, REASON_NOT_YET_UNKNOWN)

    def test_ac6_conflicting_beats_missing(self) -> None:
        res = commencement_of("p1", known_at=T3, **_ac6())
        self.assertEqual(res.status, CommencementStatus.CONFLICTING)
        self.assertIsNone(res.commencement_date.value)
        self.assertEqual(res.reason, "conflicting commencement information")

    def test_ac7_known_with_conditional_only(self) -> None:
        res = commencement_of("p1", known_at=T3, **_ac7())
        self.assertEqual(res.status, CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(res.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res.reason, "known commencement date")

    def test_ac8_known_with_npa(self) -> None:
        res = commencement_of("p1", known_at=T3, **_ac8())
        self.assertEqual(res.status, CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(res.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res.reason, "known commencement date")

    def test_ac9_event_after_cutoff_not_unknown(self) -> None:
        res = commencement_of("p1", known_at=T3, **_ac9())
        self.assertEqual(res.status, CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(res.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res.event_ids, ("e1",))

    def test_ac10_gate_never_emits_new_status(self) -> None:
        allowed = {
            None,
            CommencementStatus.KNOWN_COMMENCED,
            CommencementStatus.UNKNOWN_COMMENCEMENT,
            CommencementStatus.CONDITIONAL,
            CommencementStatus.CONFLICTING,
        }
        fixtures = [
            ("ac1", _ac1()), ("ac2", _ac2()), ("ac3", _ac3()), ("ac4", _ac4()),
            ("ac5", _ac5()), ("ac6", _ac6()), ("ac7", _ac7()), ("ac8", _ac8()),
            ("ac9", _ac9()),
            ("empty", {"commencements": [], "operations": []}),
            ("conflicting", {
                "commencements": [_ev_with_date("e_conf", CONFLICTING_DATE)],
                "operations": [],
            }),
            ("conditional", {
                "commencements": [_ev_with_date("e_cond", CONDITIONAL_DATE)],
                "operations": [],
            }),
            ("npa", {
                "commencements": [_ev_with_date("e_npa", LegalDate.not_applicable())],
                "operations": [],
            }),
        ]
        for name, kwargs in fixtures:
            with self.subTest(case=name):
                status, _legal_date, _recorded = commencement_gate(
                    "p1", kwargs["operations"], kwargs["commencements"], known_at=T3,
                )
                self.assertIn(status, allowed)
                self.assertNotEqual(
                    status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT,
                )

    def test_ac11_invalid_operation_divergence_pinned(self) -> None:
        operations = [
            _delay("d1", new_effective_date=KNOWN_DATE),
            _delay("d2", new_effective_date=None,
                   validation_status=ValidationStatus.INVALID),
        ]
        res = commencement_of("p1", operations=operations, known_at=T3)
        self.assertEqual(res.status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT)
        self.assertEqual(res.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res.reason, REASON_KNOWN_UNKNOWN)

        gate_status, gate_date, _recorded = commencement_gate(
            "p1", operations, [], known_at=T3,
        )
        self.assertEqual(gate_status, CommencementStatus.KNOWN_COMMENCED)
        self.assertIsNotNone(gate_date)
        self.assertEqual(gate_date.value, KNOWN_DATE)


if __name__ == "__main__":
    unittest.main()
