"""STEP07-D8: ``detect_conflicts`` v2 on the modified slot (synthetic only).

Rule (§3.4): same target + overlapping position slot and the adjusted
order does not decide.  Decided pairs are sequential except
repeal-before-text; ``UNKNOWN`` pairs are unorderable-only; H6 is
retained on ``(target_id, legal_order, old_text)`` for decided
``REPLACE_TEXT`` pairs.  Helpers are imported only from
``test_task003b_temporal_integrity``.
"""
from __future__ import annotations

import unittest
from dataclasses import replace
from datetime import date

from temporal_engine.amendments import (
    OrderingDateStrategy,
    detect_conflicts,
    replay_amendments,
)
from temporal_engine.domain import (
    AddressSource,
    AmendmentOperationType,
    ConflictStatus,
    DateKnowledge,
    DatePrecision,
    ExecutionStatus,
    LegalDate,
    SlotAddress,
)

from test_task003b_temporal_integrity import REC, SYNTHETIC, T1, T2, T3, base, op, prov

ADDR_5 = SlotAddress((("article", "5"),))
ADDR_5_2 = SlotAddress((("article", "5"), ("paragraph", "2")))
ADDR_5_3 = SlotAddress((("article", "5"), ("paragraph", "3")))
EXPLICIT = AddressSource.EXPLICIT

UNKNOWN_LD = LegalDate.unknown()
CONDITIONAL_LD = LegalDate(
    value=None, precision=DatePrecision.UNKNOWN,
    knowledge=DateKnowledge.CONDITIONAL, uncertainty="conditional",
)
CONFLICTING_LD = LegalDate(
    value=None, precision=DatePrecision.UNKNOWN,
    knowledge=DateKnowledge.CONFLICTING,
)
NOT_APPLICABLE_LD = LegalDate.not_applicable()
BEFORE_RECORD_LD = LegalDate(
    value=None, precision=DatePrecision.UNKNOWN,
    knowledge=DateKnowledge.BEFORE_RECORD,
)


def _kinds(conflicts):
    return [c.kind for c in conflicts]


def _replace(oid, eff, new_text, *, old_text="original", legal_order=0,
             recorded_at=T1, legal_date=None, slot_address=None,
             address_source=None):
    operation = op(oid, eff, new_text, old_text=old_text,
                   recorded_at=recorded_at)
    changes = {"legal_order": legal_order}
    if legal_date is not None:
        changes["effective_date"] = legal_date
    if slot_address is not None:
        changes["slot_address"] = slot_address
    if address_source is not None:
        changes["address_source"] = address_source
    return replace(operation, **changes)


class ConflictsV2Tests(unittest.TestCase):
    def test_same_slot_ambiguous_same_legal_order(self) -> None:
        # Row (a): REPLACE + RETRO share a baseline and, adjusted, a date.
        replace_op = replace(op("replace", date(2020, 6, 1), SYNTHETIC + " replaced",
                        old_text="original"), slot_address=ADDR_5_2, address_source=EXPLICIT)
        retro = replace(op(
            "retro", date(2023, 1, 1), SYNTHETIC + " retro",
            otype=AmendmentOperationType.RETROACTIVE_EFFECT,
            old_text="original", new_effective_date=date(2020, 6, 1)), slot_address=ADDR_5_2, address_source=EXPLICIT)
        conflicts = detect_conflicts([replace_op, retro])
        self.assertEqual(_kinds(conflicts), ["SAME_SLOT_AMBIGUOUS"])
        conflict = conflicts[0]
        self.assertEqual(conflict.operation_ids, ("replace", "retro"))
        self.assertEqual(conflict.target_id, "p1")
        self.assertEqual(
            conflict.conflict_status, ConflictStatus.CONFLICTING_SOURCES)
        self.assertIsNone(conflict.resolution)
        # Nominally the dates decide the sequence: no conflict.
        self.assertEqual(
            detect_conflicts(
                [replace_op, retro],
                strategy=OrderingDateStrategy.NOMINAL),
            ())

    def test_equal_date_different_legal_order_decides(self) -> None:
        # Row (a'): adjusted-equal RETRO/REPLACE, different legal_order.
        replace_op = op("replace", date(2020, 6, 1), SYNTHETIC + " replaced",
                        old_text="original")
        retro = replace(
            op("retro", date(2023, 1, 1), SYNTHETIC + " retro",
               otype=AmendmentOperationType.RETROACTIVE_EFFECT,
               old_text="original", new_effective_date=date(2020, 6, 1)),
            legal_order=1)
        self.assertEqual(detect_conflicts([replace_op, retro]), ())
        # Row (b): equal dates, different legal_order, different texts.
        first = _replace("a", date(2022, 1, 1), "A", legal_order=1)
        second = _replace("b", date(2022, 1, 1), "B", legal_order=2)
        self.assertEqual(detect_conflicts([first, second]), ())

    def test_overlapping_ranges_are_unorderable(self) -> None:
        year = _replace(
            "year", date(2023, 1, 1), "Y",
            legal_date=LegalDate.known(date(2023, 1, 1),
                                       precision=DatePrecision.YEAR),
            slot_address=ADDR_5, address_source=EXPLICIT)
        day = _replace("day", date(2023, 6, 15), "D",
                       slot_address=ADDR_5, address_source=EXPLICIT)
        # Row (b'): different legal_order never decides an overlap.
        differing = detect_conflicts(
            [year, replace(day, legal_order=7)])
        self.assertEqual(_kinds(differing), ["SAME_SLOT_UNORDERABLE"])
        self.assertIn("OVERLAPPING_RANGE", differing[0].description)
        # Row (c): same legal_order is the slot rule, not double-reported H6.
        same = detect_conflicts([year, day])
        self.assertEqual(_kinds(same), ["SAME_SLOT_UNORDERABLE"])
        # Row (c'): overlapping MONTH/DAY.
        month = _replace(
            "month", date(2023, 5, 1), "M",
            legal_date=LegalDate.known(date(2023, 5, 1),
                                       precision=DatePrecision.MONTH),
            slot_address=ADDR_5, address_source=EXPLICIT)
        may_day = _replace("may15", date(2023, 5, 15), "D",
                           slot_address=ADDR_5, address_source=EXPLICIT)
        overlapping = detect_conflicts([month, may_day])
        self.assertEqual(_kinds(overlapping), ["SAME_SLOT_UNORDERABLE"])
        self.assertIn("OVERLAPPING_RANGE", overlapping[0].description)

    def test_h6_retained_on_adjusted_dates(self) -> None:
        # Row (d): decided different dates, same baseline, different results.
        ops = [
            _replace("a", date(2022, 1, 1), "A", recorded_at=T1,
               old_text="original", slot_address=ADDR_5_2, address_source=EXPLICIT),
            _replace("b", date(2023, 1, 1), "B", recorded_at=T1,
               old_text="original", slot_address=ADDR_5_2, address_source=EXPLICIT),
        ]
        conflicts = detect_conflicts(ops)
        self.assertEqual(_kinds(conflicts), ["CONFLICTING_EFFECTIVE_DATES"])
        self.assertEqual(conflicts[0].operation_ids, ("a", "b"))
        # Adjusted decidedness, not nominal: both nominally 2022-01-01,
        # but the later-recorded operation sees the delay to 2023-01-01.
        adjusted_ops = [
            _replace("a", date(2022, 1, 1), "A", recorded_at=T1,
               old_text="original", slot_address=ADDR_5_2, address_source=EXPLICIT),
            _replace("b", date(2022, 1, 1), "B", recorded_at=T3,
               old_text="original", slot_address=ADDR_5_2, address_source=EXPLICIT),
            op("delay", date(2022, 6, 1), None,
               otype=AmendmentOperationType.DELAY_COMMENCEMENT,
               new_effective_date=date(2023, 1, 1), recorded_at=T2),
        ]
        self.assertEqual(
            _kinds(detect_conflicts(
                adjusted_ops, strategy=OrderingDateStrategy.NOMINAL)),
            ["SAME_SLOT_AMBIGUOUS"])
        self.assertEqual(
            _kinds(detect_conflicts(adjusted_ops)),
            ["CONFLICTING_EFFECTIVE_DATES"])

    def test_identical_effect_same_slot_not_conflict(self) -> None:
        # Amended row (§2.7): identical effect leaves nothing to decide.
        first = _replace("a", date(2022, 1, 1), "same", slot_address=ADDR_5_2, address_source=EXPLICIT)
        second = _replace("b", date(2022, 1, 1), "same", slot_address=ADDR_5_2, address_source=EXPLICIT)
        self.assertEqual(detect_conflicts([first, second]), ())
        differing = _replace("b", date(2022, 1, 1), "different", slot_address=ADDR_5_2, address_source=EXPLICIT)
        self.assertEqual(
            _kinds(detect_conflicts([first, differing])),
            ["SAME_SLOT_AMBIGUOUS"])

    def test_identical_effect_coarse_span_not_conflict(self) -> None:
        # STEP07-F1: identical YEAR/MONTH spans are UNORDERABLE, not EQUAL,
        # but the identical-effect rule still leaves nothing to decide.
        cases = [
            (DatePrecision.YEAR, date(2023, 1, 1)),
            (DatePrecision.MONTH, date(2023, 5, 1)),
        ]
        for precision, eff in cases:
            coarse = LegalDate.known(eff, precision=precision)
            with self.subTest(precision=precision, effect="identical"):
                first = _replace("a", eff, "same", legal_date=coarse, slot_address=ADDR_5_2, address_source=EXPLICIT)
                second = _replace("b", eff, "same", legal_date=coarse, slot_address=ADDR_5_2, address_source=EXPLICIT)
                self.assertEqual(detect_conflicts([first, second]), ())
            with self.subTest(precision=precision, effect="different"):
                differing = _replace("b", eff, "different", legal_date=coarse, slot_address=ADDR_5_2, address_source=EXPLICIT)
                conflicts = detect_conflicts([first, differing])
                self.assertEqual(_kinds(conflicts), ["SAME_SLOT_UNORDERABLE"])
                self.assertIn("OVERLAPPING_RANGE", conflicts[0].description)

    def test_repeal_before_later_text_is_incompatible(self) -> None:
        repeal = op("repeal", date(2021, 1, 1), None,
                    otype=AmendmentOperationType.REPEAL_PROVISION)
        later = _replace("repl", date(2022, 1, 1), "X")
        conflicts = detect_conflicts([repeal, later])
        self.assertEqual(_kinds(conflicts), ["SAME_SLOT_INCOMPATIBLE"])
        self.assertEqual(conflicts[0].operation_ids, ("repeal", "repl"))
        # Text first, repeal later is a decided sequence: no conflict.
        earlier_text = _replace("repl", date(2021, 1, 1), "X")
        later_repeal = op("repeal", date(2022, 1, 1), None,
                          otype=AmendmentOperationType.REPEAL_PROVISION)
        self.assertEqual(detect_conflicts([earlier_text, later_repeal]), ())

    def test_repeal_and_replace_same_slot_ambiguous(self) -> None:
        repeal = op("repeal", date(2022, 1, 1), None,
                    otype=AmendmentOperationType.REPEAL_PROVISION)
        text_op = _replace("repl", date(2022, 1, 1), "X")
        conflicts = detect_conflicts([repeal, text_op])
        self.assertEqual(_kinds(conflicts), ["SAME_SLOT_AMBIGUOUS"])
        # Different legal_order decides the exact-equal case.
        decided = replace(text_op, legal_order=3)
        self.assertEqual(detect_conflicts([repeal, decided]), ())

    def test_different_baseline_same_date_no_conflict(self) -> None:
        first = _replace("a", date(2022, 1, 1), "A", old_text="alpha", slot_address=ADDR_5_2, address_source=EXPLICIT)
        second = _replace("b", date(2022, 1, 1), "B", old_text="beta", slot_address=ADDR_5_3, address_source=EXPLICIT)
        self.assertEqual(detect_conflicts([first, second]), ())
        # Substring baselines do overlap (approximate slot, §3.6 residual).
        wider = _replace("b", date(2022, 1, 1), "B",
                         old_text="alpha beta", slot_address=ADDR_5, address_source=EXPLICIT)
        self.assertEqual(
            _kinds(detect_conflicts([first, wider])),
            ["SAME_SLOT_AMBIGUOUS"])

    def test_unknown_pair_not_conflict_other_causes_are(self) -> None:
        known = _day_known()
        unknown = _replace("x", date(2022, 1, 1), "X",
                           legal_date=UNKNOWN_LD, slot_address=ADDR_5_2, address_source=EXPLICIT)
        self.assertEqual(detect_conflicts([known, unknown]), ())
        cases = [
            (CONDITIONAL_LD, "CONDITIONAL"),
            (CONFLICTING_LD, "CONFLICTING"),
            (NOT_APPLICABLE_LD, "NOT_APPLICABLE"),
            (BEFORE_RECORD_LD, "BEFORE_RECORD"),
        ]
        for legal_date, cause in cases:
            with self.subTest(cause=cause):
                other = _replace("x", date(2022, 1, 1), "X",
                                 legal_date=legal_date, slot_address=ADDR_5_2, address_source=EXPLICIT)
                conflicts = detect_conflicts([known, other])
                self.assertEqual(
                    _kinds(conflicts), ["SAME_SLOT_UNORDERABLE"])
                self.assertIn(cause, conflicts[0].description)

    def test_retro_replace_replay_cost_approved(self) -> None:
        # §2.9 / §3.6: both operations become CONFLICT and the baseline
        # text remains; neither is silently applied.
        ops = [
            replace(op("replace", date(2020, 6, 1), SYNTHETIC + " replaced",
               old_text="original"), slot_address=ADDR_5_2, address_source=EXPLICIT),
            replace(op("retro", date(2023, 1, 1), SYNTHETIC + " retro",
               otype=AmendmentOperationType.RETROACTIVE_EFFECT,
               old_text="original", new_effective_date=date(2020, 6, 1)), slot_address=ADDR_5_2, address_source=EXPLICIT),
        ]
        result = replay_amendments(
            base_versions=[base()], operations=ops, provisions=prov(),
            recorded_at=REC)
        self.assertEqual(
            result.provision("p1").original_text, SYNTHETIC + " original")
        applications = {a.operation_id: a for a in result.applications}
        self.assertEqual(set(applications), {"replace", "retro"})
        for operation_id, application in applications.items():
            with self.subTest(operation=operation_id):
                self.assertEqual(
                    application.status, ExecutionStatus.CONFLICT)
                self.assertEqual(
                    application.conflict_status,
                    ConflictStatus.CONFLICTING_SOURCES)
        self.assertIn(
            "SAME_SLOT_AMBIGUOUS",
            [c.kind for c in result.conflicts])


def _day_known():
    return _replace("k", date(2022, 1, 1), "K", slot_address=ADDR_5_2, address_source=EXPLICIT)
