"""STEP09-D10: ``domain.legal_date_span`` golden table + H2 wrapper wiring.

The span values below are pinned independently (the H2 boundary table, C4);
the ``amendments._legal_date_span`` wrapper is asserted to delegate to the
domain helper while keeping its ``OrderingCause`` third element.  The
year-9999 edge is preserved exactly as H2 behaved before delegation:
DAY 9999-12-31 raises ``OverflowError``; MONTH/YEAR 9999 raise ``ValueError``.
"""
from __future__ import annotations

import unittest
from datetime import date

from temporal_engine.amendments import _legal_date_span, _ordering_cause
from temporal_engine.domain import (
    DateKnowledge,
    DatePrecision,
    LegalDate,
    legal_date_span,
)


def _cases() -> list[tuple[str, LegalDate, date | None, date | None]]:
    return [
        ("day", LegalDate.known(date(2020, 3, 15), DatePrecision.DAY), date(2020, 3, 15), date(2020, 3, 16)),
        ("month-anchor-ignored", LegalDate.known(date(2020, 3, 15), DatePrecision.MONTH), date(2020, 3, 1), date(2020, 4, 1)),
        ("month-december", LegalDate.known(date(2020, 12, 15), DatePrecision.MONTH), date(2020, 12, 1), date(2021, 1, 1)),
        ("year", LegalDate.known(date(2020, 6, 15), DatePrecision.YEAR), date(2020, 1, 1), date(2021, 1, 1)),
        ("unknown", LegalDate.unknown(), None, None),
        ("not-applicable", LegalDate.not_applicable(), None, None),
        (
            "before-record",
            LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.BEFORE_RECORD),
            None,
            None,
        ),
        (
            "conditional-with-value",
            LegalDate(value=date(2020, 3, 15), precision=DatePrecision.DAY, knowledge=DateKnowledge.CONDITIONAL),
            None,
            None,
        ),
        (
            "conditional-no-value",
            LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.CONDITIONAL),
            None,
            None,
        ),
        (
            "conflicting-with-value",
            LegalDate(value=date(2020, 3, 15), precision=DatePrecision.MONTH, knowledge=DateKnowledge.CONFLICTING),
            None,
            None,
        ),
        (
            "conflicting-no-value",
            LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.CONFLICTING),
            None,
            None,
        ),
    ]


class LegalDateSpanTests(unittest.TestCase):
    def test_legal_date_span_table_and_h2_wrapper(self) -> None:
        for label, shape, expected_lower, expected_upper in _cases():
            self.assertEqual(
                legal_date_span(shape),
                (expected_lower, expected_upper),
                label,
            )
            lower, upper, cause = _legal_date_span(shape)
            self.assertEqual((lower, upper), (expected_lower, expected_upper), label)
            if expected_lower is None:
                self.assertEqual(cause, _ordering_cause(shape), label)
                self.assertIsNotNone(cause, label)
            else:
                self.assertIsNone(cause, label)

        # Year-9999 edge preserved exactly (C4): no catching, clamping, or
        # normalizing in either the helper or the delegating wrapper.
        day_9999 = LegalDate.known(date(9999, 12, 31), DatePrecision.DAY)
        with self.assertRaises(OverflowError):
            legal_date_span(day_9999)
        with self.assertRaises(OverflowError):
            _legal_date_span(day_9999)
        month_9999 = LegalDate.known(date(9999, 12, 15), DatePrecision.MONTH)
        with self.assertRaises(ValueError):
            legal_date_span(month_9999)
        with self.assertRaises(ValueError):
            _legal_date_span(month_9999)
        year_9999 = LegalDate.known(date(9999, 6, 15), DatePrecision.YEAR)
        with self.assertRaises(ValueError):
            legal_date_span(year_9999)
        with self.assertRaises(ValueError):
            _legal_date_span(year_9999)


if __name__ == "__main__":
    unittest.main()
