"""STEP06-D7 Q3: honest instrument/amendment symmetry (synthetic only).

Table from STEP06_DIRECTOR_DECISION §3.3 verbatim.  Instrument side
``_inst(commencement, effective)``, amendment side ``_am(effective)``; all
events target ``p1``, recorded ``T1`` unless stated.  Per row status,
commencement_date, event_ids and condition are equal across sides, and
each side's ``missing_causes`` equals the exact tuple in the table (the
tuples are not claimed equal when the source differs).  The two
instrument-only orders are pinned separately in the second test: the
amendment has one date and cannot produce them, so no symmetry is
claimed for that shape.
"""
from __future__ import annotations

import unittest
from datetime import date

from temporal_engine.amendments import commencement_of
from temporal_engine.commencement import CommencementStatus
from temporal_engine.domain import (
    AmendmentInstrument,
    CommencementEvent,
    DateKnowledge,
    DatePrecision,
    LegalDate,
    LegalInstrument,
    LegalInstrumentType,
)

from test_task003b_temporal_integrity import T1, T3

KNOWN = date(2023, 1, 1)
UNKNOWN = LegalDate.unknown()
KNOWN_D = LegalDate.known(KNOWN)
NPA = LegalDate.not_applicable()
COND = LegalDate(
    value=None, precision=DatePrecision.UNKNOWN,
    knowledge=DateKnowledge.CONDITIONAL, uncertainty="cond",
)


def _inst(commencement, effective):
    return LegalInstrument(
        instrument_id="p1", jurisdiction_id="j",
        instrument_type=LegalInstrumentType.LEGISLATION, title="t",
        commencement_date=commencement, effective_date=effective,
    )


def _am(effective):
    return AmendmentInstrument(
        amendment_id="p1", jurisdiction_id="j", title="a", source_id="s",
        effective_date=effective,
    )


def _known_event(recorded=T1):
    return CommencementEvent("e1", "p1", KNOWN_D, None, False, "ev", "a", recorded)


# (label, amendment date, instrument pair, events, expected status,
#  amendment causes, instrument causes) -- STEP06_DIRECTOR_DECISION §3.3.
ROWS = [
    ("unknown_alone", UNKNOWN, (UNKNOWN, UNKNOWN), [],
     CommencementStatus.MISSING_COMMENCEMENT,
     ("MISSING_AMENDMENT",), ("INSTRUMENT_UNKNOWN",)),
    ("known_alone", KNOWN_D, (KNOWN_D, KNOWN_D), [],
     CommencementStatus.KNOWN_COMMENCED, (), ()),
    ("unknown_plus_known_event", UNKNOWN, (UNKNOWN, UNKNOWN), [_known_event()],
     CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT,
     ("MISSING_AMENDMENT",), ("INSTRUMENT_UNKNOWN",)),
    ("known_plus_unknown_event", KNOWN_D, (KNOWN_D, KNOWN_D),
     [_known_event(recorded=None)],
     CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT,
     ("EVENT_UNKNOWN",), ("EVENT_UNKNOWN",)),
    ("not_applicable", NPA, (NPA, UNKNOWN), [],
     CommencementStatus.NOT_APPLICABLE, (), ("INSTRUMENT_UNKNOWN",)),
    ("conditional", COND, (COND, UNKNOWN), [],
     CommencementStatus.CONDITIONAL, (), ("INSTRUMENT_UNKNOWN",)),
]


class Step06Symmetry(unittest.TestCase):
    def test_amendment_instrument_symmetry(self) -> None:
        for label, am_date, (ic, ie), events, expected, am_causes, inst_causes in ROWS:
            with self.subTest(case=label):
                am_res = commencement_of(
                    "p1", amendment=_am(am_date), commencements=events, known_at=T3,
                )
                inst_res = commencement_of(
                    "p1", instrument=_inst(ic, ie), commencements=events, known_at=T3,
                )
                self.assertEqual(am_res.status, expected)
                self.assertEqual(inst_res.status, expected)
                self.assertEqual(am_res.status, inst_res.status)
                self.assertEqual(am_res.commencement_date, inst_res.commencement_date)
                self.assertEqual(am_res.event_ids, inst_res.event_ids)
                self.assertEqual(am_res.condition, inst_res.condition)
                self.assertEqual(am_res.missing_causes, am_causes)
                self.assertEqual(inst_res.missing_causes, inst_causes)

    def test_instrument_only_order_cases(self) -> None:
        for label, pair in (
            ("unknown_then_known", (UNKNOWN, KNOWN_D)),
            ("known_then_unknown", (KNOWN_D, UNKNOWN)),
        ):
            with self.subTest(case=label):
                res = commencement_of("p1", instrument=_inst(*pair))
                self.assertEqual(
                    res.status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT,
                )
                self.assertEqual(res.commencement_date.value, KNOWN)
                self.assertEqual(res.event_ids, ())
                self.assertEqual(res.missing_causes, ("INSTRUMENT_UNKNOWN",))
                self.assertNotEqual(res.status, CommencementStatus.KNOWN_COMMENCED)
                self.assertNotEqual(res.status, CommencementStatus.NOT_YET_COMMENCED)


if __name__ == "__main__":
    unittest.main()
