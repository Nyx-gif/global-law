"""STEP02-D3 H1: selector refuses EXACT for a bad commencement gate.

Synthetic only (SYNTHETIC_NOT_REAL_EGYPTIAN_LAW).  Every acceptance CASE
asserts both doors (direct ``provision_at`` and the query engine) unless
stated.  Fixtures are replayed with ``recorded_at=T3``; helpers are reused
from ``test_task003b_temporal_integrity`` (import only).
"""
from __future__ import annotations

import json
import unittest
from dataclasses import replace
from datetime import date

from temporal_engine.amendments import replay_amendments
from temporal_engine.domain import (
    AmendmentOperationType,
    ConflictStatus,
    DateKnowledge,
    DatePrecision,
    LegalDate,
    UncertaintyStatus,
)
from temporal_engine.query import TemporalQueryEngine
from temporal_engine.temporal import provision_at

from test_task003b_temporal_integrity import SYNTHETIC, T1, T2, T3, base, op, prov

S = SYNTHETIC


def _a1(recorded_at=T1):
    return op("a1", date(2022, 1, 1), "delayed-new", recorded_at=recorded_at, old_text="original")


def _known_delay(oid, recorded_at, new_date, *, target_id="p1"):
    return op(
        oid, date(2022, 1, 1), None,
        otype=AmendmentOperationType.DELAY_COMMENCEMENT,
        recorded_at=recorded_at, new_effective_date=new_date, target_id=target_id,
    )


def _bad_delay(oid, recorded_at, knowledge, *, target_id="p1"):
    delay = op(
        oid, date(2022, 1, 1), None,
        otype=AmendmentOperationType.DELAY_COMMENCEMENT,
        recorded_at=recorded_at, target_id=target_id,
    )
    if knowledge is DateKnowledge.UNKNOWN:
        new_date = LegalDate.unknown()
    elif knowledge is DateKnowledge.CONDITIONAL:
        new_date = LegalDate(value=None, precision=DatePrecision.UNKNOWN,
                             knowledge=DateKnowledge.CONDITIONAL, uncertainty="condition")
    else:  # CONFLICTING
        new_date = LegalDate(value=None, precision=DatePrecision.UNKNOWN,
                             knowledge=DateKnowledge.CONFLICTING, uncertainty="conflicting")
    return replace(delay, new_effective_date=new_date)


def _versions(ops):
    return replay_amendments(
        base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3,
    ).versions


def _both(versions, passed_ops, legal_date, transaction_time=T3):
    direct = provision_at(versions, "p1", legal_date, transaction_time=transaction_time, operations=passed_ops)
    engine = TemporalQueryEngine(versions=versions, operations=passed_ops).retrieve_provision_as_of(
        "p1", legal_date, transaction_time=transaction_time)
    return direct, engine


def _case1():
    ops = [_a1(T1), _bad_delay("d1", T3, DateKnowledge.CONDITIONAL)]
    return _versions(ops), ops


class Step02H1Uncertainty(unittest.TestCase):
    def _assert_both(self, direct, engine, *, uncertainty, conflict, version_id, text=None):
        self.assertEqual(direct.uncertainty, uncertainty)
        self.assertEqual(engine.uncertainty, uncertainty)
        self.assertEqual(direct.conflict_status, conflict)
        self.assertEqual(engine.conflict_status, conflict)
        self.assertIsNotNone(direct.version)
        self.assertIsNotNone(engine.version)
        self.assertEqual(direct.version.version_id, version_id)
        self.assertEqual(engine.version.version_id, version_id)
        if text is not None:
            self.assertEqual(direct.version.original_text, text)
            self.assertEqual(engine.original_text, text)

    # CASE 1 (Instinct 1): late conditional delay known at T3 refuses EXACT.
    def test_case01_conditional_late_delay_unresolved_both_doors(self) -> None:
        versions, ops = _case1()
        direct, engine = _both(versions, ops, date(2023, 6, 1))
        self._assert_both(direct, engine, uncertainty=UncertaintyStatus.UNRESOLVED_AMENDMENT,
                          conflict=ConflictStatus.NONE, version_id="p1@a1", text=S + " delayed-new")
        self.assertFalse(direct.is_exact)
        self.assertFalse(engine.is_exact)
        # Engine door must not emit the literal "ok" reason (decision §4.3).
        self.assertEqual(engine.reason, UncertaintyStatus.UNRESOLVED_AMENDMENT.value)
        self.assertEqual(direct.reason, UncertaintyStatus.UNRESOLVED_AMENDMENT.value)

    # CASE 2 (Instinct 2): same versions, delay not passed -> stays EXACT.
    def test_case02_without_delay_operation_stays_exact(self) -> None:
        versions, ops = _case1()
        direct, engine = _both(versions, [ops[0]], date(2023, 6, 1))
        self._assert_both(direct, engine, uncertainty=UncertaintyStatus.EXACT,
                          conflict=ConflictStatus.NONE, version_id="p1@a1", text=S + " delayed-new")

    # CASE 3 (Instinct 3): known delay recorded before the text op applies.
    def test_case03_known_delay_before_text_stays_exact(self) -> None:
        ops = [_a1(T2), _known_delay("d1", T1, date(2023, 1, 1))]
        direct, engine = _both(_versions(ops), ops, date(2023, 6, 1))
        self._assert_both(direct, engine, uncertainty=UncertaintyStatus.EXACT,
                          conflict=ConflictStatus.NONE, version_id="p1@a1", text=S + " delayed-new")
        self.assertEqual(direct.version.legal_interval.start.value, date(2023, 1, 1))
        self.assertEqual(engine.effective_period.start.value, date(2023, 1, 1))

    # CASE 4a: two known delays -> winner is exact predecessor overlay.
    def test_case04a_two_known_delays_stays_exact(self) -> None:
        ops = [_a1(T2), _known_delay("d-early", T1, date(2023, 1, 1)),
               _known_delay("d-late", T3, date(2024, 1, 1))]
        direct, engine = _both(_versions(ops), ops, date(2023, 6, 1))
        self._assert_both(direct, engine, uncertainty=UncertaintyStatus.EXACT,
                          conflict=ConflictStatus.NONE, version_id="p1@d-late-predecessor",
                          text=S + " original")
        self.assertEqual(direct.version.legal_interval.start.value, date(2020, 1, 1))
        self.assertEqual(direct.version.legal_interval.end.value, date(2024, 1, 1))
        self.assertEqual(engine.effective_period.start.value, date(2020, 1, 1))
        self.assertEqual(engine.effective_period.end.value, date(2024, 1, 1))

    # CASE 4b (Instinct 4): second delay conditional -> refuses EXACT.
    def test_case04b_late_conditional_delay_unresolved(self) -> None:
        ops = [_a1(T2), _known_delay("d-early", T1, date(2023, 1, 1)),
               _bad_delay("d-late", T3, DateKnowledge.CONDITIONAL)]
        direct, engine = _both(_versions(ops), ops, date(2023, 6, 1))
        self._assert_both(direct, engine, uncertainty=UncertaintyStatus.UNRESOLVED_AMENDMENT,
                          conflict=ConflictStatus.NONE, version_id="p1@a1", text=S + " delayed-new")

    # CASE B: a known late delay is knowledge, not uncertainty.
    def test_case_b_known_late_delay_stays_exact(self) -> None:
        ops = [_a1(T1), _known_delay("d1", T3, date(2023, 1, 1))]
        direct, engine = _both(_versions(ops), ops, date(2022, 6, 1))
        self._assert_both(direct, engine, uncertainty=UncertaintyStatus.EXACT,
                          conflict=ConflictStatus.NONE, version_id="p1@d1-predecessor",
                          text=S + " original")

    # CASE 5 (Instinct 5): legacy operation keeps the F6 downgrade.
    def test_case05_legacy_partially_reconstructed(self) -> None:
        legacy = op("legacy", date(2021, 1, 1), "legacy", recorded_at=None)
        ops = [_a1(T1), legacy]
        direct, engine = _both(_versions(ops), ops, date(2023, 6, 1))
        self._assert_both(direct, engine, uncertainty=UncertaintyStatus.PARTIALLY_RECONSTRUCTED,
                          conflict=ConflictStatus.NONE, version_id="p1@legacy", text="legacy")

    # CASE 6 (transaction time): queried @T2, the T3 delay must not leak back.
    def test_case06_transaction_time_before_delay_stays_exact(self) -> None:
        versions, ops = _case1()
        direct, engine = _both(versions, ops, date(2023, 6, 1), transaction_time=T2)
        self._assert_both(direct, engine, uncertainty=UncertaintyStatus.EXACT,
                          conflict=ConflictStatus.NONE, version_id="p1@a1", text=S + " delayed-new")

    # CASE 7 (conflicting gate): replay parity on conflict status.
    def test_case07_conflicting_gate_unresolved_with_conflict(self) -> None:
        ops = [_a1(T1), _bad_delay("d1", T3, DateKnowledge.CONFLICTING)]
        direct, engine = _both(_versions(ops), ops, date(2023, 6, 1))
        self._assert_both(direct, engine, uncertainty=UncertaintyStatus.UNRESOLVED_AMENDMENT,
                          conflict=ConflictStatus.CONFLICTING_SOURCES, version_id="p1@a1",
                          text=S + " delayed-new")
        self.assertEqual(engine.reason, UncertaintyStatus.UNRESOLVED_AMENDMENT.value)

    # CASE 8 (unknown gate): UNRESOLVED_AMENDMENT without a conflict.
    def test_case08_unknown_gate_unresolved(self) -> None:
        ops = [_a1(T1), _bad_delay("d1", T3, DateKnowledge.UNKNOWN)]
        direct, engine = _both(_versions(ops), ops, date(2023, 6, 1))
        self._assert_both(direct, engine, uncertainty=UncertaintyStatus.UNRESOLVED_AMENDMENT,
                          conflict=ConflictStatus.NONE, version_id="p1@a1", text=S + " delayed-new")

    # CASE 9 (F6 precedence): legacy gap wins; H1 cannot overwrite it.
    def test_case09_f6_precedence_over_h1(self) -> None:
        legacy = op("legacy", date(2021, 1, 1), "legacy", recorded_at=None)
        ops = [_a1(T1), legacy, _bad_delay("d1", T3, DateKnowledge.CONDITIONAL)]
        direct, engine = _both(_versions(ops), ops, date(2023, 6, 1))
        self._assert_both(direct, engine, uncertainty=UncertaintyStatus.PARTIALLY_RECONSTRUCTED,
                          conflict=ConflictStatus.NONE, version_id="p1@a1", text=S + " delayed-new")

    # CASE 10 (isolation): a conditional delay on p2 does not downgrade p1.
    def test_case10_target_isolation_stays_exact(self) -> None:
        ops = [_a1(T1), _bad_delay("d1", T3, DateKnowledge.CONDITIONAL, target_id="p2")]
        direct, engine = _both(_versions(ops), ops, date(2023, 6, 1))
        self._assert_both(direct, engine, uncertainty=UncertaintyStatus.EXACT,
                          conflict=ConflictStatus.NONE, version_id="p1@a1", text=S + " delayed-new")

    # §4.5 pair/serialization pins (no new enum in slice 1).
    def test_no_version_vs_unverified_version_pair_is_distinct(self) -> None:
        no_version = provision_at([], "p1", date(2023, 1, 1))
        self.assertIsNone(no_version.version)
        self.assertEqual(no_version.uncertainty, UncertaintyStatus.MISSING_BASELINE_TEXT)
        versions, ops = _case1()
        unverified = provision_at(versions, "p1", date(2023, 6, 1), transaction_time=T3, operations=ops)
        self.assertIsNotNone(unverified.version)
        self.assertEqual(unverified.version.version_id, "p1@a1")
        self.assertEqual(unverified.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        # The booleans collapse both states; the pair is the discriminator.
        self.assertFalse(no_version.is_exact)
        self.assertTrue(no_version.is_unknown)
        self.assertFalse(unverified.is_exact)
        self.assertTrue(unverified.is_unknown)

    def test_uncertainty_values_serialize_distinctly(self) -> None:
        values = [u.value for u in UncertaintyStatus]
        self.assertEqual(len(values), 7)
        encoded = [json.dumps(v) for v in values]
        self.assertEqual(len(set(encoded)), 7)
        for enc in encoded:
            self.assertNotIn(enc, {"true", "1"})

    def test_no_version_and_unverified_serialize_distinctly(self) -> None:
        no_version = provision_at([], "p1", date(2023, 1, 1))
        versions, ops = _case1()
        unverified = provision_at(versions, "p1", date(2023, 6, 1), transaction_time=T3, operations=ops)
        a = json.dumps({
            "version": None if no_version.version is None else no_version.version.version_id,
            "uncertainty": no_version.uncertainty.value,
        })
        b = json.dumps({
            "version": None if unverified.version is None else unverified.version.version_id,
            "uncertainty": unverified.uncertainty.value,
        })
        self.assertNotEqual(a, b)
        self.assertIn('"version": null', a)
        self.assertIn('"version": "p1@a1"', b)


if __name__ == "__main__":
    unittest.main()
