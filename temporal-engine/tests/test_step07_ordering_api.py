"""STEP07-D8: public ``PartialOrder`` ordering API (synthetic only).

Values follow STEP07_DIRECTOR_DECISION §3.1-§3.3, §3.6 and the research
acceptance table (§8): spans are end-exclusive, ``EQUAL`` exists only for
identical DAY dates, ``legal_order`` never part of the date relation, and
unorderable pairs are lexicographic with a named cause.  Helpers are
imported only from ``test_task003b_temporal_integrity``; non-DAY / unknown
dates are obtained with ``dataclasses.replace`` on those helpers.
"""
from __future__ import annotations

import unittest
from dataclasses import replace
from datetime import date

from temporal_engine.temporal import operation_sort_key
from temporal_engine.amendments import (
    OrderRelation,
    OrderingCause,
    OrderingDateStrategy,
    PartialOrder,
    UnorderablePair,
    operation_partial_order,
    order_operations,
    ordered_operations,
    sort_operations,
)
from temporal_engine.domain import (
    AmendmentOperationType,
    DateKnowledge,
    DatePrecision,
    LegalDate,
)

from test_task003b_temporal_integrity import T1, op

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

_INVERSE = {
    OrderRelation.BEFORE: OrderRelation.AFTER,
    OrderRelation.AFTER: OrderRelation.BEFORE,
    OrderRelation.EQUAL: OrderRelation.EQUAL,
    OrderRelation.UNORDERABLE: OrderRelation.UNORDERABLE,
}


def _day(oid, eff, txt="x", *, legal_order=0):
    return replace(op(oid, eff, txt, old_text="original"), legal_order=legal_order)


def _coarse(oid, value, precision, *, legal_order=0):
    return replace(
        op(oid, value, "x", old_text="original"),
        effective_date=LegalDate.known(value, precision=precision),
        legal_order=legal_order,
    )


def _nonknown(oid, legal_date, *, legal_order=0):
    return replace(
        op(oid, date(2022, 1, 1), "x", old_text="original"),
        effective_date=legal_date,
        legal_order=legal_order,
    )


def _ids(operations):
    return [o.operation_id for o in operations]


class OrderingApiTests(unittest.TestCase):
    def test_order_operations_returns_partial_order(self) -> None:
        a = _day("a", date(2021, 1, 1))
        b = _day("b", date(2022, 1, 1))
        partial = order_operations([b, a])
        self.assertIsInstance(partial, PartialOrder)
        # Canonical identity order is input-order independent.
        self.assertEqual(_ids(partial.operations), ["a", "b"])
        self.assertEqual([s[0] for s in partial.spans], ["a", "b"])
        self.assertEqual(_ids(partial.ordered), ["a", "b"])
        self.assertEqual(partial.unorderable, ())

    def test_relation_is_antisymmetric(self) -> None:
        pairs = [
            (_day("a", date(2021, 1, 1)), _day("b", date(2022, 1, 1))),
            (_coarse("year", date(2023, 1, 1), DatePrecision.YEAR),
             _day("day", date(2023, 6, 15))),
            (_nonknown("u", UNKNOWN_LD), _day("k", date(2022, 1, 1))),
            (_day("a", date(2022, 1, 1)), _day("b", date(2022, 1, 1))),
        ]
        for first, second in pairs:
            with self.subTest(first=first.operation_id, second=second.operation_id):
                partial = order_operations([first, second])
                forward, forward_cause = partial.relation(
                    first.operation_id, second.operation_id)
                backward, backward_cause = partial.relation(
                    second.operation_id, first.operation_id)
                self.assertEqual(backward, _INVERSE[forward])
                self.assertEqual(backward_cause, forward_cause)

    def test_equal_only_for_identical_day_dates(self) -> None:
        day_a = _day("a", date(2022, 1, 1))
        day_b = _day("b", date(2022, 1, 1))
        partial = order_operations([day_a, day_b])
        self.assertEqual(
            partial.relation("a", "b"), (OrderRelation.EQUAL, None))
        self.assertEqual(
            partial.relation("a", "a"), (OrderRelation.EQUAL, None))
        coarse_cases = [
            (_coarse("m1", date(2023, 5, 1), DatePrecision.MONTH),
             _coarse("m2", date(2023, 5, 1), DatePrecision.MONTH)),
            (_coarse("y1", date(2023, 1, 1), DatePrecision.YEAR),
             _coarse("y2", date(2023, 1, 1), DatePrecision.YEAR)),
            (_coarse("m", date(2023, 5, 1), DatePrecision.MONTH),
             _day("d", date(2023, 5, 1))),
        ]
        for first, second in coarse_cases:
            with self.subTest(pair=(first.operation_id, second.operation_id)):
                partial = operation_partial_order([first, second])
                self.assertEqual(
                    partial.relation(first.operation_id, second.operation_id),
                    (OrderRelation.UNORDERABLE,
                     OrderingCause.OVERLAPPING_RANGE),
                )

    def test_year_before_day_boundary(self) -> None:
        year2023 = _coarse("y23", date(2023, 1, 1), DatePrecision.YEAR)
        day2024 = _day("d2024", date(2024, 1, 1))
        partial = order_operations([day2024, year2023])
        self.assertEqual(
            partial.relation("y23", "d2024"), (OrderRelation.BEFORE, None))
        self.assertEqual(partial.unorderable, ())
        self.assertEqual(_ids(partial.ordered), ["y23", "d2024"])
        year2025 = _coarse("y25", date(2025, 1, 1), DatePrecision.YEAR)
        partial = order_operations([year2025, year2023])
        self.assertEqual(
            partial.relation("y23", "y25"), (OrderRelation.BEFORE, None))
        self.assertEqual(partial.unorderable, ())
        self.assertEqual(_ids(partial.ordered), ["y23", "y25"])

    def test_year_overlapping_day_unorderable(self) -> None:
        year = _coarse("year", date(2023, 1, 1), DatePrecision.YEAR)
        day = _day("day", date(2023, 6, 15))
        partial = order_operations([day, year])
        self.assertEqual(
            partial.relation("year", "day"),
            (OrderRelation.UNORDERABLE, OrderingCause.OVERLAPPING_RANGE))
        self.assertEqual(
            partial.unorderable,
            (UnorderablePair("day", "year",
                             OrderingCause.OVERLAPPING_RANGE),))
        self.assertEqual(_ids(partial.total()), ["year", "day"])

    def test_month_overlapping_day_unorderable(self) -> None:
        month = _coarse("month", date(2023, 5, 1), DatePrecision.MONTH)
        day = _day("day", date(2023, 5, 15))
        partial = order_operations([day, month])
        self.assertEqual(
            partial.relation("month", "day"),
            (OrderRelation.UNORDERABLE, OrderingCause.OVERLAPPING_RANGE))
        self.assertEqual(
            partial.unorderable,
            (UnorderablePair("day", "month",
                             OrderingCause.OVERLAPPING_RANGE),))
        self.assertEqual(_ids(partial.total()), ["month", "day"])

    def test_unknown_is_visible_not_dropped(self) -> None:
        known = _day("k", date(2022, 1, 1))
        unknown = _nonknown("u", UNKNOWN_LD)
        partial = order_operations([unknown, known])
        self.assertEqual(_ids(partial.operations), ["k", "u"])
        self.assertEqual(_ids(partial.ordered), ["k", "u"])
        self.assertEqual(
            partial.unorderable,
            (UnorderablePair("k", "u", OrderingCause.UNKNOWN),))
        self.assertFalse(partial.fully_ordered)
        span_by_id = {s[0]: s for s in partial.spans}
        self.assertEqual(
            span_by_id["u"], ("u", None, None, OrderingCause.UNKNOWN))

    def test_non_concrete_causes(self) -> None:
        cases = [
            (CONDITIONAL_LD, OrderingCause.CONDITIONAL),
            (CONFLICTING_LD, OrderingCause.CONFLICTING),
            (NOT_APPLICABLE_LD, OrderingCause.NOT_APPLICABLE),
            (BEFORE_RECORD_LD, OrderingCause.BEFORE_RECORD),
            (UNKNOWN_LD, OrderingCause.UNKNOWN),
        ]
        for legal_date, cause in cases:
            with self.subTest(cause=cause.value):
                known = _day("k", date(2022, 1, 1))
                other = _nonknown("x", legal_date)
                partial = order_operations([other, known])
                self.assertEqual(
                    partial.relation("x", "k"),
                    (OrderRelation.UNORDERABLE, cause))
                self.assertEqual(
                    partial.relation("k", "x"),
                    (OrderRelation.UNORDERABLE, cause))
                self.assertEqual(
                    partial.unorderable,
                    (UnorderablePair("k", "x", cause),))
                # Non-concrete operations are never first in the total.
                self.assertEqual(_ids(partial.total()), ["k", "x"])

    def test_cause_priority(self) -> None:
        # OVERLAPPING_RANGE ranks highest but only two concrete coarse
        # spans can produce it; among non-concrete causes the dominant
        # (minimum-rank) cause decides, per §3.3.
        cases = [
            (CONFLICTING_LD, CONDITIONAL_LD, OrderingCause.CONFLICTING),
            (CONDITIONAL_LD, UNKNOWN_LD, OrderingCause.CONDITIONAL),
            (UNKNOWN_LD, NOT_APPLICABLE_LD, OrderingCause.UNKNOWN),
            (NOT_APPLICABLE_LD, BEFORE_RECORD_LD,
             OrderingCause.NOT_APPLICABLE),
            (CONDITIONAL_LD, BEFORE_RECORD_LD, OrderingCause.CONDITIONAL),
            (CONFLICTING_LD, BEFORE_RECORD_LD, OrderingCause.CONFLICTING),
        ]
        for first_date, second_date, dominant in cases:
            with self.subTest(dominant=dominant.value):
                first = _nonknown("a", first_date)
                second = _nonknown("b", second_date)
                partial = order_operations([first, second])
                self.assertEqual(
                    partial.relation("a", "b"),
                    (OrderRelation.UNORDERABLE, dominant))
                self.assertEqual(
                    partial.relation("b", "a"),
                    (OrderRelation.UNORDERABLE, dominant))

    def test_total_tiebreak_reduces_to_operation_sort_key_for_day(self) -> None:
        # Plain known/unknown REPLACE set, no commencements: ADJUSTED and
        # NOMINAL coincide (§3.6 note).
        ops = [
            _day("d2022-lo2", date(2022, 1, 1), legal_order=2),
            _nonknown("u", UNKNOWN_LD),
            _day("d2022-lo1", date(2022, 1, 1), legal_order=1),
            _day("d2021", date(2021, 1, 1), legal_order=5),
        ]
        expected = ["d2021", "d2022-lo1", "d2022-lo2", "u"]
        self.assertEqual(
            _ids(sorted(ops, key=operation_sort_key)), expected)
        for strategy in (OrderingDateStrategy.NOMINAL,
                         OrderingDateStrategy.ADJUSTED):
            with self.subTest(strategy=strategy.value):
                partial = operation_partial_order(ops, strategy=strategy)
                self.assertEqual(_ids(partial.total()), expected)

    def test_ordered_respects_decided_pairs(self) -> None:
        ops = [
            _nonknown("u", UNKNOWN_LD),
            _day("b", date(2024, 1, 1)),
            _day("m", date(2023, 6, 15)),
            _coarse("y", date(2023, 1, 1), DatePrecision.YEAR),
            _day("a", date(2021, 1, 1)),
        ]
        partial = order_operations(ops)
        self.assertEqual(_ids(partial.ordered), ["a", "y", "m", "b", "u"])
        position = {
            op.operation_id: index
            for index, op in enumerate(partial.ordered)
        }
        for left in ops:
            for right in ops:
                if left.operation_id == right.operation_id:
                    continue
                relation, _cause = partial.relation(
                    left.operation_id, right.operation_id)
                if relation is OrderRelation.BEFORE:
                    self.assertLess(
                        position[left.operation_id],
                        position[right.operation_id],
                        f"{left.operation_id} decided before "
                        f"{right.operation_id} but ordered after",
                    )

    def test_deterministic_and_input_order_independent(self) -> None:
        retro = replace(
            op("retro", date(2023, 1, 1), "r",
               otype=AmendmentOperationType.RETROACTIVE_EFFECT,
               old_text="original",
               new_effective_date=date(2020, 6, 1)),
        )
        ops = [
            retro,
            _day("a2021", date(2021, 1, 1)),
            _coarse("year", date(2023, 1, 1), DatePrecision.YEAR),
            _day("day", date(2023, 6, 15)),
        ]
        forward = order_operations(ops)
        backward = order_operations(list(reversed(ops)))
        self.assertEqual(forward, backward)
        self.assertEqual(forward.spans, backward.spans)
        self.assertEqual(forward.unorderable, backward.unorderable)
        self.assertEqual(_ids(forward.total()), _ids(backward.total()))

    def test_fully_ordered_flag(self) -> None:
        decided = order_operations(
            [_day("a", date(2021, 1, 1)), _day("b", date(2022, 1, 1))])
        self.assertTrue(decided.fully_ordered)
        self.assertEqual(decided.unorderable, ())
        overlapping = order_operations([
            _coarse("year", date(2023, 1, 1), DatePrecision.YEAR),
            _day("day", date(2023, 6, 15)),
        ])
        self.assertFalse(overlapping.fully_ordered)
        unknown = order_operations(
            [_day("k", date(2022, 1, 1)), _nonknown("u", UNKNOWN_LD)])
        self.assertFalse(unknown.fully_ordered)
        cases = [
            ([_day("a", date(2021, 1, 1))], True),
            ([], True),
        ]
        for ops, expected in cases:
            with self.subTest(count=len(ops)):
                self.assertEqual(
                    operation_partial_order(ops).fully_ordered, expected)

    def test_aliases_are_total_wrappers(self) -> None:
        retro = op(
            "retro", date(2023, 1, 1), "r",
            otype=AmendmentOperationType.RETROACTIVE_EFFECT,
            old_text="original", new_effective_date=date(2020, 6, 1))
        a2021 = _day("a2021", date(2021, 1, 1))
        ops = [retro, a2021]
        partial = order_operations(ops)
        self.assertIsInstance(partial, PartialOrder)
        for wrapper in (sort_operations, ordered_operations):
            with self.subTest(wrapper=wrapper.__name__):
                result = wrapper(ops)
                self.assertIsInstance(result, list)
                self.assertEqual(result, list(partial.total()))
                # Default strategy is ADJUSTED (§2.1): retro ranks first.
                self.assertEqual(_ids(result), ["retro", "a2021"])

    def test_adjusted_acceptance_rows(self) -> None:
        retro = op(
            "retro", date(2023, 1, 1), "r",
            otype=AmendmentOperationType.RETROACTIVE_EFFECT,
            old_text="original", new_effective_date=date(2020, 6, 1))
        text = op("text", date(2021, 1, 1), "t", old_text="original",
                  recorded_at=T1)
        delay = op(
            "delay", date(2021, 6, 1), None,
            otype=AmendmentOperationType.DELAY_COMMENCEMENT,
            new_effective_date=date(2022, 1, 1), recorded_at=T1)
        rows = [
            # (label, ops, nominal total, adjusted total, unorderable)
            ("retro", [retro, _day("a2021", date(2021, 1, 1))],
             ["a2021", "retro"], ["retro", "a2021"], ()),
            ("delay", [text, delay],
             ["text", "delay"], ["delay", "text"], ()),
            ("year_day_overlap",
             [_coarse("year", date(2023, 1, 1), DatePrecision.YEAR),
              _day("day", date(2023, 6, 15))],
             ["year", "day"], ["year", "day"],
             (UnorderablePair("day", "year",
                              OrderingCause.OVERLAPPING_RANGE),)),
            ("year_year",
             [_coarse("y23", date(2023, 1, 1), DatePrecision.YEAR),
              _coarse("y25", date(2025, 1, 1), DatePrecision.YEAR)],
             ["y23", "y25"], ["y23", "y25"], ()),
            ("unknown", [_nonknown("u", UNKNOWN_LD),
                         _day("k", date(2022, 1, 1))],
             ["k", "u"], ["k", "u"],
             (UnorderablePair("k", "u", OrderingCause.UNKNOWN),)),
            ("conditional", [_nonknown("c", CONDITIONAL_LD),
                             _day("k", date(2022, 1, 1))],
             ["k", "c"], ["k", "c"],
             (UnorderablePair("c", "k", OrderingCause.CONDITIONAL),)),
        ]
        for label, ops, nominal, adjusted, unorderable in rows:
            with self.subTest(row=label):
                nominal_partial = operation_partial_order(
                    ops, strategy=OrderingDateStrategy.NOMINAL)
                self.assertEqual(_ids(nominal_partial.total()), nominal)
                self.assertEqual(
                    nominal_partial.unorderable, unorderable)
                adjusted_partial = operation_partial_order(
                    ops, strategy=OrderingDateStrategy.ADJUSTED)
                self.assertEqual(_ids(adjusted_partial.total()), adjusted)
                self.assertEqual(
                    adjusted_partial.unorderable, unorderable)
