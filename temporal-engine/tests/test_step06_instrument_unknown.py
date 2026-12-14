"""STEP06-D7: instrument-unknown in ``commencement_of`` (Q1 ``sym_uo`` + Q2 causes).

Synthetic only.  Exact pins from STEP06_DIRECTOR_DECISION §3.6:
``UNKNOWN = LegalDate.unknown()``; known dates via ``LegalDate.known``;
``known_at=T3`` where an event exists.  Helpers are imported only from
existing test files; no existing file is edited.
"""
from __future__ import annotations

import unittest
from datetime import date

from temporal_engine.amendments import commencement_of
from temporal_engine.commencement import CommencementStatus
from temporal_engine.domain import (
    DateKnowledge,
    DatePrecision,
    LegalDate,
    LegalInstrument,
    LegalInstrumentType,
)

from test_step04_events_recorded_at import _ev
from test_task003b_temporal_integrity import T1, T3

UNKNOWN = LegalDate.unknown()
KNOWN_DATE = date(2023, 1, 1)
FUTURE_DATE = date(2025, 1, 1)
AS_OF_LEGAL = date(2024, 6, 1)
REASON_KNOWN_UNKNOWN = "known commencement date; unknown commencement sources present"
REASON_NOT_YET_UNKNOWN = (
    "commencement after as_of_legal; unknown commencement sources present"
)
REASON_NO_INFO = "no commencement information found; missing commencement is not 'in force'"

CONDITIONAL_DATE = LegalDate(
    value=None, precision=DatePrecision.UNKNOWN,
    knowledge=DateKnowledge.CONDITIONAL, uncertainty="conditional commencement",
)
CONFLICTING_DATE = LegalDate(
    value=None, precision=DatePrecision.UNKNOWN,
    knowledge=DateKnowledge.CONFLICTING, uncertainty="conflicting",
)


def _inst(commencement, effective):
    return LegalInstrument(
        instrument_id="p1", jurisdiction_id="j",
        instrument_type=LegalInstrumentType.LEGISLATION, title="t",
        commencement_date=commencement, effective_date=effective,
    )


class Step06InstrumentUnknown(unittest.TestCase):
    def test_instrument_unknown_then_known(self) -> None:
        res = commencement_of(
            "p1", instrument=_inst(UNKNOWN, LegalDate.known(KNOWN_DATE)),
        )
        self.assertEqual(res.status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT)
        self.assertEqual(res.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res.event_ids, ())
        self.assertEqual(res.missing_causes, ("INSTRUMENT_UNKNOWN",))
        self.assertEqual(res.reason, REASON_KNOWN_UNKNOWN)

    def test_instrument_known_then_unknown(self) -> None:
        res = commencement_of(
            "p1", instrument=_inst(LegalDate.known(KNOWN_DATE), UNKNOWN),
        )
        self.assertEqual(res.status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT)
        self.assertEqual(res.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res.event_ids, ())
        self.assertEqual(res.missing_causes, ("INSTRUMENT_UNKNOWN",))
        self.assertEqual(res.reason, REASON_KNOWN_UNKNOWN)

    def test_instrument_both_unknown_is_missing(self) -> None:
        res = commencement_of("p1", instrument=_inst(UNKNOWN, UNKNOWN))
        self.assertEqual(res.status, CommencementStatus.MISSING_COMMENCEMENT)
        self.assertIsNone(res.commencement_date.value)
        self.assertEqual(res.event_ids, ())
        self.assertEqual(res.missing_causes, ("INSTRUMENT_UNKNOWN",))
        self.assertEqual(res.reason, "commencement date unknown")

    def test_instrument_both_unknown_with_unknown_event(self) -> None:
        res = commencement_of(
            "p1", instrument=_inst(UNKNOWN, UNKNOWN),
            commencements=[_ev("e1", recorded=None)], known_at=T3,
        )
        self.assertEqual(res.status, CommencementStatus.MISSING_COMMENCEMENT)
        self.assertIsNone(res.commencement_date.value)
        self.assertEqual(res.event_ids, ())
        self.assertEqual(res.missing_causes, ("EVENT_UNKNOWN", "INSTRUMENT_UNKNOWN"))
        self.assertEqual(res.reason, "commencement date unknown")

    def test_instrument_second_unknown_preserves_not_yet_date(self) -> None:
        res = commencement_of(
            "p1", instrument=_inst(LegalDate.known(FUTURE_DATE), UNKNOWN),
            commencements=[_ev("e1", d=FUTURE_DATE, recorded=T1)],
            as_of_legal=AS_OF_LEGAL, known_at=T3,
        )
        self.assertEqual(res.status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT)
        self.assertEqual(res.commencement_date.value, FUTURE_DATE)
        self.assertEqual(res.event_ids, ("e1",))
        self.assertEqual(res.missing_causes, ("INSTRUMENT_UNKNOWN",))
        self.assertEqual(res.reason, REASON_NOT_YET_UNKNOWN)

    def test_known_conflicting_second_date_unchanged(self) -> None:
        inst = _inst(LegalDate.known(KNOWN_DATE), CONFLICTING_DATE)
        res = commencement_of("p1", instrument=inst)
        self.assertEqual(res.status, CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(res.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res.event_ids, ())
        self.assertEqual(res.missing_causes, ())
        self.assertEqual(res.reason, "known commencement date")

        res_not_yet = commencement_of(
            "p1", instrument=inst, as_of_legal=date(2022, 1, 1),
        )
        self.assertEqual(res_not_yet.status, CommencementStatus.NOT_YET_COMMENCED)
        self.assertEqual(res_not_yet.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res_not_yet.event_ids, ())
        self.assertEqual(res_not_yet.missing_causes, ())
        self.assertEqual(res_not_yet.reason, "commencement after as_of_legal")

    def test_known_npa_second_date_unchanged(self) -> None:
        res = commencement_of(
            "p1", instrument=_inst(LegalDate.known(KNOWN_DATE), LegalDate.not_applicable()),
        )
        self.assertEqual(res.status, CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(res.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res.event_ids, ())
        self.assertEqual(res.missing_causes, ())
        self.assertEqual(res.reason, "known commencement date")

    def test_known_conditional_second_date_unchanged(self) -> None:
        res = commencement_of(
            "p1", instrument=_inst(LegalDate.known(KNOWN_DATE), CONDITIONAL_DATE),
        )
        self.assertEqual(res.status, CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(res.commencement_date.value, KNOWN_DATE)
        self.assertEqual(res.event_ids, ())
        self.assertEqual(res.missing_causes, ())
        self.assertEqual(res.reason, "known commencement date")

    def test_no_information_missing_has_empty_causes(self) -> None:
        res = commencement_of("p1")
        self.assertEqual(res.status, CommencementStatus.MISSING_COMMENCEMENT)
        self.assertIsNone(res.commencement_date.value)
        self.assertEqual(res.event_ids, ())
        self.assertEqual(res.missing_causes, ())
        self.assertEqual(res.reason, REASON_NO_INFO)

    def test_instrument_conflicting_first_keeps_unknown_cause(self) -> None:
        res = commencement_of("p1", instrument=_inst(CONFLICTING_DATE, UNKNOWN))
        self.assertEqual(res.status, CommencementStatus.CONFLICTING)
        self.assertIsNone(res.commencement_date.value)
        self.assertEqual(res.event_ids, ())
        self.assertEqual(res.missing_causes, ("INSTRUMENT_UNKNOWN",))
        self.assertEqual(res.reason, "conflicting commencement information")


if __name__ == "__main__":
    unittest.main()
