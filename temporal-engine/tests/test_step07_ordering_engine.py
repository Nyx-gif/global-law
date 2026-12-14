"""STEP07-D8: the one adjusted ordering-date engine (synthetic only).

``operation_ordering_date`` (§3.2) reproduces the old replay closure:
retroactive / commencement operations order by a known
``new_effective_date``; text operations move to the commencement gate
date only when the gate is ``KNOWN_COMMENCED``, known, and later than
their own date; corrections never move.  Helpers are imported only
from ``test_task003b_temporal_integrity`` and ``_ev`` from
``test_step04_events_recorded_at``.
"""
from __future__ import annotations

import unittest
from dataclasses import replace
from datetime import date

from temporal_engine.temporal import effective_order_date
from temporal_engine.amendments import (
    OrderingDateStrategy,
    operation_ordering_date,
    operation_partial_order,
)
from temporal_engine.domain import (
    AmendmentOperationType,
    DateKnowledge,
    DatePrecision,
    LegalDate,
)

from test_step04_events_recorded_at import _ev
from test_task003b_temporal_integrity import T1, T2, T3, op

CONDITIONAL_LD = LegalDate(
    value=None, precision=DatePrecision.UNKNOWN,
    knowledge=DateKnowledge.CONDITIONAL, uncertainty="conditional",
)
CONFLICTING_LD = LegalDate(
    value=None, precision=DatePrecision.UNKNOWN,
    knowledge=DateKnowledge.CONFLICTING,
)

_ADJUSTED = OrderingDateStrategy.ADJUSTED
_NOMINAL = OrderingDateStrategy.NOMINAL


def _delay(oid="delay", *, eff=date(2021, 6, 1), new_eff=date(2022, 1, 1),
           recorded_at=T1):
    return op(oid, eff, None,
              otype=AmendmentOperationType.DELAY_COMMENCEMENT,
              new_effective_date=new_eff, recorded_at=recorded_at)


class OrderingEngineTests(unittest.TestCase):
    def test_nominal_strategy_is_effective_order_date(self) -> None:
        cases = [
            op("retro", date(2023, 1, 1), "r",
               otype=AmendmentOperationType.RETROACTIVE_EFFECT,
               new_effective_date=date(2020, 6, 1), old_text="original"),
            op("text", date(2021, 1, 1), "t", old_text="original"),
            _delay(),
            replace(op("u", date(2022, 1, 1), "x", old_text="original"),
                    effective_date=LegalDate.unknown()),
        ]
        for operation in cases:
            with self.subTest(operation=operation.operation_id):
                self.assertEqual(
                    operation_ordering_date(operation, strategy=_NOMINAL),
                    effective_order_date(operation))
                self.assertEqual(
                    operation_ordering_date(operation, strategy=_NOMINAL),
                    operation.effective_date)

    def test_adjusted_retro_uses_new_effective_date(self) -> None:
        retro = op(
            "retro", date(2023, 1, 1), "r",
            otype=AmendmentOperationType.RETROACTIVE_EFFECT,
            old_text="original", new_effective_date=date(2020, 6, 1))
        adjusted = operation_ordering_date(retro, strategy=_ADJUSTED)
        self.assertEqual(adjusted, LegalDate.known(date(2020, 6, 1)))
        self.assertEqual(adjusted.value, date(2020, 6, 1))
        # Commencement operations take the same branch (§3.2).
        self.assertEqual(
            operation_ordering_date(_delay(), strategy=_ADJUSTED),
            LegalDate.known(date(2022, 1, 1)))
        set_effective = op(
            "set", date(2021, 2, 1), None,
            otype=AmendmentOperationType.SET_EFFECTIVE_DATE,
            new_effective_date=date(2023, 1, 1), recorded_at=T1)
        self.assertEqual(
            operation_ordering_date(set_effective, strategy=_ADJUSTED).value,
            date(2023, 1, 1))
        # Unknown / missing retroactive date falls back to nominal.
        unknown_retro = replace(
            retro, new_effective_date=LegalDate.unknown())
        self.assertEqual(
            operation_ordering_date(unknown_retro, strategy=_ADJUSTED),
            effective_order_date(unknown_retro))
        bare_retro = replace(retro, new_effective_date=None)
        self.assertEqual(
            operation_ordering_date(bare_retro, strategy=_ADJUSTED),
            effective_order_date(bare_retro))

    def test_adjusted_commencement_moves_only_later_known_gate(self) -> None:
        text = op("text", date(2021, 1, 1), "t", old_text="original",
                  recorded_at=T1)
        nominal = effective_order_date(text)
        # Later known gate (delay operation) moves the text operation.
        moved = operation_ordering_date(
            text, strategy=_ADJUSTED, operations=[text, _delay()])
        self.assertEqual(moved, LegalDate.known(date(2022, 1, 1)))
        # Later known gate via a commencement event also moves it.
        moved_by_event = operation_ordering_date(
            text, strategy=_ADJUSTED, operations=[text],
            commencements=[_ev("e1", d=date(2022, 1, 1), recorded=T1)])
        self.assertEqual(moved_by_event.value, date(2022, 1, 1))
        # Earlier gate never moves it backwards.
        earlier = _delay("early", new_eff=date(2020, 6, 1))
        self.assertEqual(
            operation_ordering_date(
                text, strategy=_ADJUSTED, operations=[text, earlier]),
            nominal)
        # Non-known gates (conditional / conflicting events) never move it.
        for event_date in (CONDITIONAL_LD, CONFLICTING_LD):
            with self.subTest(event_knowledge=event_date.knowledge.value):
                event = _ev("e1", recorded=T1)
                event = replace(event, commencement_date=event_date)
                self.assertEqual(
                    operation_ordering_date(
                        text, strategy=_ADJUSTED, operations=[text],
                        commencements=[event]),
                    nominal)
        # No gate at all: nominal.
        self.assertEqual(
            operation_ordering_date(text, strategy=_ADJUSTED,
                                    operations=[text]),
            nominal)
        # Delay recorded after the known_at cutoff does not gate yet.
        late_delay = _delay("late", recorded_at=T3)
        self.assertEqual(
            operation_ordering_date(
                text, strategy=_ADJUSTED, operations=[text, late_delay],
                known_at=T2),
            nominal)
        # Unknown-dated text never moves onto a known gate date.
        unknown_text = replace(text, effective_date=LegalDate.unknown())
        self.assertEqual(
            operation_ordering_date(
                unknown_text, strategy=_ADJUSTED, operations=[text, _delay()]),
            LegalDate.unknown())

    def test_adjusted_correction_never_moves(self) -> None:
        correction = op(
            "c1", date(2021, 1, 1), "corrected",
            otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
            corrects_operation_id="a1", old_text="original",
            recorded_at=T3)
        ops = [correction, _delay(recorded_at=T1)]
        self.assertEqual(
            operation_ordering_date(correction, strategy=_ADJUSTED,
                                    operations=ops),
            effective_order_date(correction))
        # Even a known new_effective_date on the correction never moves it.
        with_new = replace(correction,
                           new_effective_date=LegalDate.known(date(2025, 1, 1)))
        self.assertEqual(
            operation_ordering_date(with_new, strategy=_ADJUSTED,
                                    operations=ops).value,
            date(2021, 1, 1))

    def test_gate_cache_reused(self) -> None:
        text = op("text", date(2021, 1, 1), "t", old_text="original",
                  recorded_at=T1)
        delay = _delay()
        cache: dict = {}
        first = operation_ordering_date(
            text, strategy=_ADJUSTED, operations=[text, delay],
            gate_cache=cache)
        self.assertEqual(first.value, date(2022, 1, 1))
        # One shared memo entry keyed (target_id, known_at isoformat).
        self.assertEqual(list(cache), [("p1", T1.isoformat())])
        self.assertEqual(cache[("p1", T1.isoformat())][1],
                         LegalDate.known(date(2022, 1, 1)))
        # Reuse: the cached gate decides even without the delay operation.
        second = operation_ordering_date(
            text, strategy=_ADJUSTED, operations=[], gate_cache=cache)
        self.assertEqual(second, first)
        self.assertEqual(len(cache), 1)
        # ``operation_partial_order`` threads the same dict through.
        shared: dict = {}
        partial = operation_partial_order(
            [text, delay], strategy=_ADJUSTED, gate_cache=shared)
        self.assertEqual(_ids_of(partial), ["delay", "text"])
        self.assertEqual(list(shared), [("p1", T1.isoformat())])


def _ids_of(partial) -> list:
    return [o.operation_id for o in partial.total()]
