"""STEP04-D5 (events slice): CommencementEvent.recorded_at, both doors.

Synthetic only (SYNTHETIC_NOT_REAL_EGYPTIAN_LAW).  Oracle is
``replay.provision("p1").uncertainty`` (never the aggregate
``replay.uncertainty``).  Cases A-E1..A-E5, the A-E6 matched-cutoff
differential, A-E7 (model), A-E8a/b/c/d (``commencement_of`` plus the
replay caller wiring), and A-E10 (``commencements=None`` boundary guard):
12 tests.  A-E9 stays covered by the existing CASE12 audit tests.
Helpers are imported only from ``test_task003b_temporal_integrity``.
"""
from __future__ import annotations

import unittest
from datetime import date, datetime, timedelta, timezone

from temporal_engine.amendments import commencement_of, replay_amendments
from temporal_engine.commencement import CommencementStatus
from temporal_engine.domain import (
    AmendmentOperationType,
    CommencementEvent,
    ConflictStatus,
    DateKnowledge,
    DatePrecision,
    LegalDate,
    UncertaintyStatus,
)
from temporal_engine.query import TemporalQueryEngine
from temporal_engine.temporal import at_legal_time, instrument_at, provision_at, version_at

from test_task003b_temporal_integrity import SYNTHETIC, T1, T2, T3, T4, base, op, prov

LEGAL = date(2023, 6, 1)
OPS = [op("a1", date(2022, 1, 1), "delayed-new", recorded_at=T3, old_text="original")]
CONF = LegalDate(value=None, precision=DatePrecision.UNKNOWN,
                 knowledge=DateKnowledge.CONFLICTING, uncertainty="conflicting")


def _ev(eid, *, d=date(2023, 1, 1), condition=None, unknown=False, recorded=T3, target="p1"):
    return CommencementEvent(eid, target,
                             LegalDate.unknown() if unknown else LegalDate.known(d),
                             condition, unknown, "ev", "amd", recorded)


def _run(events, ops=None, txn=T3):
    ops = OPS if ops is None else ops
    rev = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(),
                            commencements=events, recorded_at=T3)
    direct = provision_at(rev.versions, "p1", LEGAL, transaction_time=txn,
                          operations=ops, commencements=events)
    engine = TemporalQueryEngine(versions=rev.versions, operations=ops,
                                 commencements=events).retrieve_provision_as_of(
                                     "p1", LEGAL, transaction_time=txn)
    return rev, direct, engine


class Step04EventsRecordedAt(unittest.TestCase):
    def test_ae1_unknown_date_event_downgrades_both_doors(self) -> None:
        rev, direct, engine = _run([_ev("e1", unknown=True, recorded=T1)])
        self.assertEqual(rev.provision("p1").uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(direct.reason, UncertaintyStatus.UNRESOLVED_AMENDMENT.value)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.reason, UncertaintyStatus.UNRESOLVED_AMENDMENT.value)

    def test_ae2_event_after_cutoff_is_excluded_both_doors(self) -> None:
        rev, direct, engine = _run([_ev("e2", recorded=T4)])
        self.assertEqual(rev.provision("p1").uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(direct.version.version_id, "p1@a1")
        self.assertEqual(direct.version.legal_interval.start.value, date(2022, 1, 1))
        self.assertEqual(engine.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(engine.version.version_id, "p1@a1")
        self.assertEqual(rev.provision("p1").version_chain[-1].legal_interval.start.value, date(2022, 1, 1))

    def test_ae3_event_with_unknown_recorded_time_downgrades_both_doors(self) -> None:
        rev, direct, engine = _run([_ev("e3", recorded=None)])
        self.assertEqual(rev.provision("p1").uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_ae4_event_on_other_target_does_not_gate(self) -> None:
        rev, direct, engine = _run([_ev("e4", recorded=T1, target="p2")])
        self.assertEqual(rev.provision("p1").uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(direct.version.version_id, "p1@a1")
        self.assertEqual(engine.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(engine.version.version_id, "p1@a1")

    def test_ae5_conflicting_event_downgrades_with_conflicting_sources(self) -> None:
        ev = CommencementEvent("e5", "p1", CONF, None, False, "ev", "amd", T3)
        rev, direct, engine = _run([ev])
        self.assertEqual(rev.provision("p1").uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.conflict_status, ConflictStatus.CONFLICTING_SOURCES)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(engine.conflict_status, ConflictStatus.CONFLICTING_SOURCES)

    def test_ae6_matched_cutoff_differential_parity(self) -> None:
        cases = {
            "A-E1": ([_ev("e1", unknown=True, recorded=T1)], UncertaintyStatus.UNRESOLVED_AMENDMENT),
            "A-E2": ([_ev("e2", recorded=T4)], UncertaintyStatus.EXACT),
            "A-E3": ([_ev("e3", recorded=None)], UncertaintyStatus.UNRESOLVED_AMENDMENT),
        }
        for name, (events, expected) in cases.items():
            with self.subTest(case=name):
                rev, direct, engine = _run(events)
                self.assertEqual(rev.provision("p1").uncertainty, expected)
                self.assertEqual(rev.provision("p1").uncertainty, direct.uncertainty)
                self.assertEqual(direct.uncertainty, engine.uncertainty)

    def test_ae7_model_recorded_at_validation_and_equality(self) -> None:
        with self.assertRaises(ValueError) as cm:
            CommencementEvent("e7", "p1", LegalDate.known(date(2023, 1, 1)), None, False,
                              "ev", "amd", datetime(2024, 3, 1, 12, 0))
        self.assertEqual(str(cm.exception),
                         "CommencementEvent.recorded_at must be a timezone-aware datetime")
        plus2 = timezone(timedelta(hours=2))
        ev = CommencementEvent("e7", "p1", LegalDate.known(date(2023, 1, 1)), None, False,
                               "ev", "amd", datetime(2024, 3, 1, 2, 0, tzinfo=plus2))
        self.assertEqual(ev.recorded_at, T3)
        a = _ev("e7", recorded=T1)
        b = _ev("e7", recorded=T2)
        self.assertNotEqual(a, b)
        self.assertEqual(hash(a), hash(_ev("e7", recorded=T1)))

    def test_ae8a_commencement_of_event_after_cutoff_missing(self) -> None:
        ev = _ev("e8", recorded=T4)
        res = commencement_of("p1", commencements=[ev], operations=OPS, known_at=T3)
        self.assertEqual(res.status, CommencementStatus.MISSING_COMMENCEMENT)
        self.assertIsNone(res.commencement_date.value)
        res_unbounded = commencement_of("p1", commencements=[ev], operations=OPS, known_at=None)
        self.assertEqual(res_unbounded.status, CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(res_unbounded.commencement_date.value, date(2023, 1, 1))

    def test_ae8b_commencement_of_unknown_recorded_time_missing(self) -> None:
        ev = _ev("e8", recorded=None)
        res = commencement_of("p1", commencements=[ev], operations=OPS, known_at=T3)
        self.assertEqual(res.status, CommencementStatus.MISSING_COMMENCEMENT)
        self.assertIsNone(res.commencement_date.value)
        res_unbounded = commencement_of("p1", commencements=[ev], operations=OPS, known_at=None)
        self.assertEqual(res_unbounded.status, CommencementStatus.MISSING_COMMENCEMENT)
        self.assertIsNone(res_unbounded.commencement_date.value)

    def test_ae8c_commencement_of_event_at_cutoff_commenced(self) -> None:
        ev = _ev("e8", recorded=T3)
        res = commencement_of("p1", commencements=[ev], operations=OPS, known_at=T3)
        self.assertEqual(res.status, CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(res.commencement_date.value, date(2023, 1, 1))

    def test_ae8d_replay_caller_uses_explicit_recorded_sys(self) -> None:
        delay = op("d1", date(2022, 1, 1), None,
                   otype=AmendmentOperationType.DELAY_COMMENCEMENT, recorded_at=T2,
                   new_effective_date=date(2023, 1, 1))
        ev = CommencementEvent("e8d", "p1", CONF, None, False, "ev", "amd", T4)
        rev, _direct, _engine = _run([ev], ops=[OPS[0], delay])
        self.assertEqual(rev.provision("p1").uncertainty, UncertaintyStatus.EXACT)
        entries = [c for c in rev.commencement if c.target_id == "p1"]
        self.assertTrue(entries)
        for entry in entries:
            self.assertEqual(entry.status, CommencementStatus.KNOWN_COMMENCED)
            self.assertEqual(entry.commencement_date.value, date(2023, 1, 1))
        a1 = next(a for a in rev.applications if a.operation_id == "a1")
        self.assertEqual(a1.commencement_status, CommencementStatus.KNOWN_COMMENCED)

    def test_ae10_commencements_none_raises_at_every_entry(self) -> None:
        def assert_none_rejected(call) -> None:
            with self.assertRaises(ValueError) as cm:
                call()
            self.assertIn("None", str(cm.exception))
            self.assertIn("commencements=()", str(cm.exception))

        assert_none_rejected(lambda: version_at([], None, commencements=None))
        assert_none_rejected(lambda: provision_at([], "p1", LEGAL, commencements=None))
        assert_none_rejected(lambda: at_legal_time([], None, commencements=None))
        assert_none_rejected(lambda: instrument_at([], "i", None, commencements=None))
        assert_none_rejected(lambda: TemporalQueryEngine(versions=[], commencements=None))
        # () and [] assert "no commencement-event context" and are accepted.
        TemporalQueryEngine(versions=[], commencements=())
        TemporalQueryEngine(versions=[], commencements=[])
        self.assertIsNotNone(version_at([], None, commencements=()))
        self.assertIsNotNone(version_at([], None, commencements=[]))


if __name__ == "__main__":
    unittest.main()
