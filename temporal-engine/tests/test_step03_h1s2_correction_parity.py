"""STEP03-D4 (H1 slice 2): correction-guard parity for D0-D15, both doors.

Synthetic only (SYNTHETIC_NOT_REAL_EGYPTIAN_LAW).  Oracle is
``replay.provision(target).uncertainty`` (never the aggregate
``replay.uncertainty``).  Both selectors are fed ``replay.versions`` and the
raw operations; ``apply_corrections`` output is never fed to a selector.
Fixtures mirror the measured matrix in STEP03_H1S2_RESEARCH_REPORT.md §3:
text op ``a1`` recorded T1 effective 2022-01-01, delays ``d1``/``d2``,
corrections ``c1``/``c2``, query legal date 2023-06-01, replay
``recorded_at=T3`` with ``as_of_transaction`` T2 for D2/D5 and T3 otherwise.
Helpers are imported only from ``test_task003b_temporal_integrity``.
"""
from __future__ import annotations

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

LEGAL_DATE = date(2023, 6, 1)
COND = LegalDate(value=None, precision=DatePrecision.UNKNOWN,
                 knowledge=DateKnowledge.CONDITIONAL, uncertainty="condition")
CONF = LegalDate(value=None, precision=DatePrecision.UNKNOWN,
                 knowledge=DateKnowledge.CONFLICTING, uncertainty="conflicting")
KNOWN = LegalDate.known(date(2023, 1, 1))
KNOWN24 = LegalDate.known(date(2024, 1, 1))


def _text_op(oid="a1", recorded_at=T1, target="p1"):
    return op(oid, date(2022, 1, 1), f"{SYNTHETIC} {oid}", recorded_at=recorded_at,
              old_text="original", target_id=target)


def _delay(oid, recorded_at, new_date, target="p1"):
    delay = op(oid, date(2022, 1, 1), None,
               otype=AmendmentOperationType.DELAY_COMMENCEMENT,
               recorded_at=recorded_at, target_id=target)
    return replace(delay, new_effective_date=new_date)


def _corr(oid, recorded_at, target_op, *, payload=None, new_eff=None):
    correction = op(oid, date(2022, 1, 1), None,
                    otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                    recorded_at=recorded_at, corrects_operation_id=target_op,
                    payload=payload)
    if new_eff is not None:
        correction = replace(correction, new_effective_date=new_eff)
    return correction


def _all_cases():
    legacy = replace(_text_op("a1", None), effective_date=LegalDate.known(date(2021, 1, 1)))
    return {
        "D0": ([_text_op(), _delay("d1", T2, KNOWN)], T3),
        "D1": ([_text_op(), _delay("d1", T2, KNOWN),
                _corr("c1", T3, "d1", payload={"field": "new_effective_date", "value": COND})], T3),
        "D2": ([_text_op(), _delay("d1", T2, KNOWN),
                _corr("c1", T3, "d1", payload={"field": "new_effective_date", "value": COND})], T2),
        "D3": ([_text_op(), _delay("d1", T2, KNOWN),
                _corr("c1", T3, "d1", payload={"operation_type": "REPLACE_TEXT"})], T3),
        "D4": ([_text_op(), _delay("d1", T2, COND),
                _corr("c1", T3, "d1", payload={"field": "new_effective_date", "value": KNOWN})], T3),
        "D5": ([_text_op(), _delay("d1", T2, COND),
                _corr("c1", T3, "d1", payload={"field": "new_effective_date", "value": KNOWN})], T2),
        "D6": ([_text_op(), _delay("d1", T2, KNOWN),
                _corr("c1", T3, "d1", payload={"field": "new_effective_date", "value": CONF})], T3),
        "D7": ([_text_op(), _delay("d2", T2, KNOWN, target="p2"),
                _corr("c1", T3, "d2", payload={"field": "new_effective_date", "value": COND})], T3),
        "D8": ([_text_op(), _delay("d1", T2, KNOWN),
                _corr("c1", None, "d1", payload={"field": "new_effective_date", "value": COND})], T3),
        "D9": ([_text_op(), _delay("d1", T2, KNOWN),
                _corr("c1", T2, "d1", payload={"field": "new_effective_date", "value": COND}),
                _corr("c2", T3, "c1", new_eff=KNOWN24)], T3),
        "D10": ([_text_op(), _delay("d1", T2, KNOWN),
                 _corr("c1", T2, "d1", payload={"field": "new_effective_date", "value": COND}),
                 _corr("c2", T3, "d1", payload={"field": "new_effective_date", "value": CONF})], T3),
        "D11": ([_text_op(), _delay("d1", T2, KNOWN), _delay("d2", T2, KNOWN24),
                 _corr("c1", T3, "d2", payload={"operation_type": "REPLACE_TEXT"}),
                 _corr("c2", T3, "c1", payload={"operation_type": "REPLACE_TEXT"})], T3),
        "D12": ([legacy, _corr("c1", T3, "a1", payload={"target_id": "p2"})], T3),
        "D13": ([_text_op(), _corr("c1", T3, "a1", payload={"field": "new_text", "value": "corrected"})], T3),
        "D14": ([_text_op(), _corr("c1", T3, "a1", payload={"operation_type": "DELAY_COMMENCEMENT",
                                                           "field": "new_effective_date", "value": COND})], T3),
        "D15": ([_text_op(), _delay("d1", T1, KNOWN),
                 _corr("c1", T3, "d1", payload={"field": "new_effective_date", "value": COND})], T3),
    }


class Step03H1S2CorrectionParity(unittest.TestCase):
    def _measure(self, case):
        operations, transaction_time = _all_cases()[case]
        replay = replay_amendments(base_versions=[base()], operations=operations,
                                   provisions=prov(), recorded_at=T3,
                                   as_of_transaction=transaction_time)
        expected = replay.provision("p1").uncertainty
        direct = provision_at(replay.versions, "p1", LEGAL_DATE,
                              transaction_time=transaction_time, operations=operations)
        engine = TemporalQueryEngine(versions=replay.versions, operations=operations).retrieve_provision_as_of(
            "p1", LEGAL_DATE, transaction_time=transaction_time)
        return expected, direct, engine

    def test_d00(self) -> None:
        expected, direct, engine = self._measure("D0")
        self.assertEqual(expected, UncertaintyStatus.EXACT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d01(self) -> None:
        expected, direct, engine = self._measure("D1")
        self.assertEqual(expected, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d02(self) -> None:
        expected, direct, engine = self._measure("D2")
        self.assertEqual(expected, UncertaintyStatus.EXACT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d03(self) -> None:
        expected, direct, engine = self._measure("D3")
        self.assertEqual(expected, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d04(self) -> None:
        expected, direct, engine = self._measure("D4")
        self.assertEqual(expected, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d05(self) -> None:
        expected, direct, engine = self._measure("D5")
        self.assertEqual(expected, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d06(self) -> None:
        expected, direct, engine = self._measure("D6")
        self.assertEqual(expected, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d07(self) -> None:
        expected, direct, engine = self._measure("D7")
        self.assertEqual(expected, UncertaintyStatus.EXACT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d08(self) -> None:
        expected, direct, engine = self._measure("D8")
        self.assertEqual(expected, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d09(self) -> None:
        expected, direct, engine = self._measure("D9")
        self.assertEqual(expected, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d10(self) -> None:
        expected, direct, engine = self._measure("D10")
        self.assertEqual(expected, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d11(self) -> None:
        # Measured pin (research matrix raw column agrees): overlapping
        # versions set CONFLICTING_SOURCES before the gate is consulted, so
        # both doors report it as uncertainty and conflict; replay provision
        # is UNRESOLVED_AMENDMENT.
        expected, direct, engine = self._measure("D11")
        self.assertEqual(expected, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.CONFLICTING_SOURCES)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.CONFLICTING_SOURCES)
        self.assertEqual(direct.conflict_status, ConflictStatus.CONFLICTING_SOURCES)
        self.assertEqual(engine.conflict_status, ConflictStatus.CONFLICTING_SOURCES)

    def test_d12(self) -> None:
        expected, direct, engine = self._measure("D12")
        self.assertEqual(expected, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d13(self) -> None:
        expected, direct, engine = self._measure("D13")
        self.assertEqual(expected, UncertaintyStatus.EXACT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d14(self) -> None:
        expected, direct, engine = self._measure("D14")
        self.assertEqual(expected, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_d15(self) -> None:
        expected, direct, engine = self._measure("D15")
        self.assertEqual(expected, UncertaintyStatus.EXACT)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)

    def test_door_parity_all_cases(self) -> None:
        for case in _all_cases():
            with self.subTest(case=case):
                _expected, direct, engine = self._measure(case)
                self.assertEqual(direct.uncertainty, engine.uncertainty)
                if case == "D11":
                    self.assertEqual(direct.conflict_status, engine.conflict_status)

    def test_no_false_exact_all_cases(self) -> None:
        for case in _all_cases():
            with self.subTest(case=case):
                expected, direct, engine = self._measure(case)
                if expected != UncertaintyStatus.EXACT:
                    self.assertNotEqual(direct.uncertainty, UncertaintyStatus.EXACT)
                    self.assertNotEqual(engine.uncertainty, UncertaintyStatus.EXACT)

    def test_conservative_register_is_exactly_d15(self) -> None:
        register = set()
        for case in _all_cases():
            expected, direct, engine = self._measure(case)
            if expected == UncertaintyStatus.EXACT and direct.uncertainty != UncertaintyStatus.EXACT:
                register.add(case)
            if expected == UncertaintyStatus.EXACT and engine.uncertainty != UncertaintyStatus.EXACT:
                register.add(case)
        self.assertEqual(register, {"D15"})


if __name__ == "__main__":
    unittest.main()
