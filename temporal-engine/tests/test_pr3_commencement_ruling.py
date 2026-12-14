"""PR #3 delegated ruling: pooled commencement sources + exact start day.

Synthetic only (SYNTHETIC_NOT_REAL_EGYPTIAN_LAW).  Helpers are imported
only from ``test_task003b_temporal_integrity`` and ``_ev`` from
``test_step04_events_recorded_at``; no existing file is edited.

1. A commencement event (2021-03-01) and a SET_EFFECTIVE_DATE operation
   (2021-09-01) known at the same ceiling dispute the start date: the
   gate still applies the text from the latest date (2021-09-01), but
   neither the replay provision nor either query door may claim EXACT.
2. With a single known commencement source, the query engine decides
   in-force exactly on the start day: the day before returns the base
   text, the start day itself returns the amended text, both EXACT.
   Any one-day shift of the selector boundary (``_matches_legal``)
   turns this test red.
"""
from __future__ import annotations

import unittest
from datetime import date, datetime, timezone

from temporal_engine.amendments import commencement_of, replay_amendments
from temporal_engine.commencement import CommencementStatus, commencement_gate
from temporal_engine.domain import (
    AmendmentOperationType,
    ConflictStatus,
    DateKnowledge,
    LegalDate,
    UncertaintyStatus,
)
from temporal_engine.query import TemporalQueryEngine
from temporal_engine.temporal import provision_at

from test_step04_events_recorded_at import _ev
from test_task003b_temporal_integrity import SYNTHETIC, base, op, prov

UTC = timezone.utc
TREC = datetime(2021, 1, 1, tzinfo=UTC)  # both sources recorded here
TXN = datetime(2022, 1, 1, tzinfo=UTC)   # query ceiling after TREC
S = SYNTHETIC


class Pr3CommencementRuling(unittest.TestCase):
    def test_event_plus_set_effective_date_conflicts_both_doors(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "amended", recorded_at=TREC, old_text="original"),
            op("s1", date(2021, 2, 1), None,
               otype=AmendmentOperationType.SET_EFFECTIVE_DATE,
               recorded_at=TREC, new_effective_date=date(2021, 9, 1)),
        ]
        events = [_ev("e1", d=date(2021, 3, 1), recorded=TREC)]
        rev = replay_amendments(
            base_versions=[base()], operations=ops, provisions=prov(),
            commencements=events, recorded_at=TREC,
        )
        # The commencement item itself disputes the date...
        self.assertEqual(len(rev.commencement), 1)
        self.assertEqual(rev.commencement[0].status.value, "CONFLICTING")
        self.assertIsNone(rev.commencement[0].commencement_date.value)
        # ...so the provision inherits it instead of claiming EXACT,
        # while the text still applies from the gate's latest date.
        self.assertEqual(rev.provision("p1").uncertainty,
                         UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(rev.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        amended = [v for v in rev.versions if v.original_text.endswith("amended")]
        self.assertEqual([v.legal_interval.start.value for v in amended],
                         [date(2021, 9, 1)])

        engine = TemporalQueryEngine(
            versions=rev.versions, operations=ops, commencements=events)
        for legal in (date(2021, 4, 1), date(2021, 10, 1)):
            with self.subTest(legal_date=legal):
                result = engine.retrieve_provision_as_of(
                    "p1", legal, transaction_time=TXN)
                self.assertEqual(result.uncertainty,
                                 UncertaintyStatus.UNRESOLVED_AMENDMENT)
                self.assertEqual(result.conflict_status,
                                 ConflictStatus.CONFLICTING_SOURCES)

    def test_gate_reports_the_conflict_commencement_of_reports(self) -> None:
        """The gate may not claim a settled commencement the sources dispute.

        Same shared inputs as the ruling above: commencement event
        2021-03-01 against SET_EFFECTIVE_DATE 2021-09-01.  On 4f45dd00 the
        gate answers KNOWN_COMMENCED with 2021-09-01 while commencement_of
        answers CONFLICTING with no date.  The gate now reports CONFLICTING
        too, and keeps the latest safe date, because the text still has to
        land somewhere; the verdict is what refuses certainty.
        """
        ops = [
            op("a1", date(2021, 1, 1), "amended", recorded_at=TREC, old_text="original"),
            op("s1", date(2021, 2, 1), None,
               otype=AmendmentOperationType.SET_EFFECTIVE_DATE,
               recorded_at=TREC, new_effective_date=date(2021, 9, 1)),
        ]
        events = [_ev("e1", d=date(2021, 3, 1), recorded=TREC)]

        gate_status, gate_date, _recorded = commencement_gate(
            "p1", ops, events, known_at=TREC)
        self.assertEqual(gate_status, CommencementStatus.CONFLICTING)
        self.assertIsNotNone(gate_date)
        self.assertEqual(gate_date.value, date(2021, 9, 1))
        self.assertEqual(gate_date.knowledge, DateKnowledge.KNOWN)

        reference = commencement_of(
            "p1", commencements=events, operations=ops, known_at=TREC)
        self.assertEqual(reference.status, CommencementStatus.CONFLICTING)
        self.assertIsNone(reference.commencement_date.value)
        self.assertEqual(gate_status, reference.status)

        # Controls: the conflict is about disagreeing dates, not about
        # counting sources.  Sequential SET/DELAY dates never dispute each
        # other, and one source alone is not a dispute.
        delays = [
            op("d-early", date(2021, 1, 1), None,
               otype=AmendmentOperationType.DELAY_COMMENCEMENT,
               recorded_at=TREC, new_effective_date=date(2023, 1, 1)),
            op("d-late", date(2021, 1, 1), None,
               otype=AmendmentOperationType.DELAY_COMMENCEMENT,
               recorded_at=TREC, new_effective_date=date(2024, 1, 1)),
        ]
        self.assertEqual(
            commencement_gate("p1", delays, [], known_at=TREC)[:2],
            (CommencementStatus.KNOWN_COMMENCED, LegalDate.known(date(2024, 1, 1))),
        )
        self.assertEqual(
            commencement_gate("p1", [], events, known_at=TREC)[0],
            CommencementStatus.KNOWN_COMMENCED,
        )

    def test_engine_decides_in_force_exactly_on_start_day(self) -> None:
        ops = [op("a1", date(2021, 1, 1), "amended", recorded_at=TREC,
                  old_text="original")]
        events = [_ev("e1", d=date(2021, 3, 1), recorded=TREC)]
        rev = replay_amendments(
            base_versions=[base()], operations=ops, provisions=prov(),
            commencements=events, recorded_at=TREC,
        )
        engine = TemporalQueryEngine(
            versions=rev.versions, operations=ops, commencements=events)

        before = engine.retrieve_provision_as_of(
            "p1", date(2021, 2, 28), transaction_time=TXN)
        self.assertEqual(before.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(before.conflict_status, ConflictStatus.NONE)
        self.assertEqual(before.version.version_id, "base")
        self.assertEqual(before.original_text, S + " original")

        # The start day itself: amended text is already in force.  A
        # one-day-later selector boundary fails exactly here.
        on_start = engine.retrieve_provision_as_of(
            "p1", date(2021, 3, 1), transaction_time=TXN)
        self.assertEqual(on_start.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(on_start.conflict_status, ConflictStatus.NONE)
        self.assertEqual(on_start.version.version_id, "p1@a1")
        self.assertEqual(on_start.original_text, S + " amended")
        self.assertEqual(on_start.version.legal_interval.start.value,
                         date(2021, 3, 1))

        # A one-day-earlier selector boundary fails on the day before.
        after = engine.retrieve_provision_as_of(
            "p1", date(2021, 3, 2), transaction_time=TXN)
        self.assertEqual(after.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(after.version.version_id, "p1@a1")
        self.assertEqual(after.original_text, S + " amended")


    def test_two_sequential_delays_do_not_conflict_but_event_plus_operation_does(self) -> None:
        # Leader's two-delay decision: DELAY/SET operations contribute only
        # their single latest visible known date (the gate's
        # latest-is-safe rule), so sequential delays never dispute each
        # other; each commencement event still counts separately, and one
        # operation date can dispute an event date.
        delay_ops = [
            op("a1", date(2021, 1, 1), "amended", recorded_at=TREC, old_text="original"),
            op("d-early", date(2021, 1, 1), None,
               otype=AmendmentOperationType.DELAY_COMMENCEMENT,
               recorded_at=TREC, new_effective_date=date(2023, 1, 1)),
            op("d-late", date(2021, 1, 1), None,
               otype=AmendmentOperationType.DELAY_COMMENCEMENT,
               recorded_at=TREC, new_effective_date=date(2024, 1, 1)),
        ]
        rev_delays = replay_amendments(
            base_versions=[base()], operations=delay_ops, provisions=prov(),
            recorded_at=TREC,
        )
        engine_delays = TemporalQueryEngine(
            versions=rev_delays.versions, operations=delay_ops)
        result = engine_delays.retrieve_provision_as_of(
            "p1", date(2025, 1, 1), transaction_time=TXN)
        self.assertEqual(result.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(result.conflict_status, ConflictStatus.NONE)
        self.assertTrue(result.original_text.endswith("amended"))
        direct = provision_at(
            rev_delays.versions, "p1", date(2025, 1, 1),
            transaction_time=TXN, operations=delay_ops)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)

        # Contrast: one event date disputed by one SET operation date.
        mixed_ops = [
            op("a1", date(2021, 1, 1), "amended", recorded_at=TREC, old_text="original"),
            op("s1", date(2021, 2, 1), None,
               otype=AmendmentOperationType.SET_EFFECTIVE_DATE,
               recorded_at=TREC, new_effective_date=date(2021, 9, 1)),
        ]
        mixed_events = [_ev("e1", d=date(2021, 3, 1), recorded=TREC)]
        rev_mixed = replay_amendments(
            base_versions=[base()], operations=mixed_ops, provisions=prov(),
            commencements=mixed_events, recorded_at=TREC,
        )
        engine_mixed = TemporalQueryEngine(
            versions=rev_mixed.versions, operations=mixed_ops,
            commencements=mixed_events)
        result_mixed = engine_mixed.retrieve_provision_as_of(
            "p1", date(2021, 10, 1), transaction_time=TXN)
        self.assertEqual(result_mixed.uncertainty,
                         UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(result_mixed.conflict_status,
                         ConflictStatus.CONFLICTING_SOURCES)


if __name__ == "__main__":
    unittest.main()
