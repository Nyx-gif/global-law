"""STEP13 expert option (b): permanent cutoff-parity gate (synthetic only).

Expert ruling (PR #3): the two questions are deliberately different.
Replay reconstructs stepwise, judging each operation at that operation's
own ``recorded_at``; the selector evaluates one query at its
``transaction_time``.  There is no cap of the replay cutoff by the query
cutoff (a retroactive law published late would be deleted by such a cap).
What is pinned forever instead:

* T1/T2 -- at *equal* input (same records, same cutoff on both doors) the
  gate verdict, the engine verdict and ``commencement_of`` agree.
* T3 -- the boundary is inclusive in memory and in storage (SQL ``<=``).
* T4 -- the two documented flip directions are fixtures of intentional
  design (b), not bugs: replay knowing more than the selector, and the
  selector knowing more than replay, each pinned so it cannot appear or
  disappear silently.
* Increment 1 -- the selector *shows* the ceiling it used
  (``known_at_ceiling`` / ``operations_after_ceiling``) in its outputs.
* Increment 3 -- single-dimension pairs flip the verdict, proving the
  difference comes from the input dimension, not from the code.

The four class-(ii) sites of STEP13 report section 3.2 are separate
decisions and are not touched here; the one of them that intersects
these scenarios (selector-only legacy downgrade for an operation with
``recorded_at=None``) is pinned explicitly where it appears.
"""
from __future__ import annotations

import unittest
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

from temporal_engine.amendments import commencement_of, replay_amendments
from temporal_engine.commencement import CommencementStatus, commencement_gate
from temporal_engine.domain import (
    AmendmentOperationType,
    ConflictStatus,
    ConditionFulfillment,
    LegalDate,
    LegalInterval,
    TransactionInterval,
    UncertaintyStatus,
)
from temporal_engine.query import TemporalQueryEngine
from temporal_engine.storage import SQLiteStorage, commencement_events_for
from temporal_engine.temporal import REPLAY_EPOCH, commencement_uncertainty, provision_at

from step08_scenarios import CONFLICTING, REC, SYN, T1, T2, T3, UNKNOWN, base, event, op, prov
from test_step10_wiring import _seed_chain

UTC = timezone.utc
T15 = datetime(2024, 1, 15, tzinfo=UTC)
T4 = datetime(2024, 4, 1, tzinfo=UTC)
K = T2
LEGAL = date(2021, 6, 1)
KNOWN_DATE = date(2020, 1, 15)


def _text(recorded_at=K, oid="text"):
    return op(oid, date(2021, 1, 1), SYN + " v1", old_text="original", recorded_at=recorded_at)


def _delay(recorded_at, *, new_date=date(2022, 1, 1)):
    kwargs = (
        dict(new_effective_ld=UNKNOWN) if new_date is None
        else dict(new_effective_date=new_date)
    )
    return op(
        "delay", date(2021, 6, 1), None,
        otype=AmendmentOperationType.DELAY_COMMENCEMENT,
        recorded_at=recorded_at, **kwargs,
    )


def _known_event(eid="e_known", *, recorded_at=T1, target_id="p1"):
    return event(eid, LegalDate.known(KNOWN_DATE), recorded_at=recorded_at, target_id=target_id)


def _bad_event(eid="e_bad", *, recorded_at=T1):
    """An event that fails the gate whenever it is known at the cutoff."""
    return event(eid, LegalDate.known(KNOWN_DATE), recorded_at=recorded_at, unknown=True)


def _cond_event(*, recorded_at=T1):
    return event(
        "e_cond", LegalDate.known(KNOWN_DATE),
        recorded_at=recorded_at, condition="ratification",
    )


def _fulfillment(recorded_at):
    return ConditionFulfillment(
        fulfillment_id="f1", condition_event_id="e_cond",
        fulfilled_at=LegalDate.known(date(2020, 3, 1)), evidence_id="ev",
        source_amendment_id="amd", recorded_at=recorded_at,
    )


def _gate(operations, events, fulfillments=(), known_at=K):
    status, known, _recorded = commencement_gate(
        "p1", operations, events, known_at=known_at, fulfillments=fulfillments
    )
    return (status.value if status else None, known.value.isoformat() if known and known.value else None)


def _co(operations, events, fulfillments=(), known_at=K):
    result = commencement_of(
        "p1", commencements=events, operations=operations,
        known_at=known_at, fulfillments=fulfillments,
    )
    return (
        result.status.value,
        result.commencement_date.value.isoformat() if result.commencement_date and result.commencement_date.value else None,
        result.missing_causes,
    )


def _engine(operations, events=(), fulfillments=(), txn=K, storage=None):
    if storage is not None:
        engine = TemporalQueryEngine(versions=[base()], operations=operations, storage=storage)
    else:
        engine = TemporalQueryEngine(
            versions=[base()], operations=operations,
            commencements=events, fulfillments=fulfillments,
        )
    return engine.retrieve_provision_as_of("p1", LEGAL, txn)


def _replay(operations, events=(), fulfillments=(), recorded_at=K):
    return replay_amendments(
        base_versions=[base()], operations=operations, provisions=prov(),
        recorded_at=recorded_at, commencements=events, fulfillments=fulfillments,
    )


def _replay_text_status(result):
    return {a.operation_id: a.status.value for a in result.applications}["text"]


def _replay_comm(result):
    entry = {c.target_id: c for c in result.commencement}.get("p1")
    if entry is None:
        return None
    return (
        entry.status.value,
        entry.commencement_date.value.isoformat() if entry.commencement_date and entry.commencement_date.value else None,
        entry.missing_causes,
    )


# (name, operations, events, fulfillments, gate, engine, commencement_of, replay text)
# Every row is judged at the SAME explicit cutoff K=T2 on every door: the
# text operation is recorded at K (or, where noted, has recorded_at=None so
# replay's explicit recorded_at=K fallback supplies the same K).
_T1_MATRIX = [
    (
        "known_event", [_text()], [_known_event()], (),
        ("KNOWN_COMMENCED", "2020-01-15"), UncertaintyStatus.EXACT,
        ("KNOWN_COMMENCED", "2020-01-15", ()), "APPLIED",
    ),
    (
        "undated_event_none_recorded", [_text()], [_known_event(recorded_at=None)], (),
        ("UNKNOWN_COMMENCEMENT", None), UncertaintyStatus.UNRESOLVED_AMENDMENT,
        ("MISSING_COMMENCEMENT", None, ("EVENT_UNKNOWN",)), "UNRESOLVED",
    ),
    (
        "unknown_date_event", [_text()], [_bad_event()], (),
        ("UNKNOWN_COMMENCEMENT", None), UncertaintyStatus.UNRESOLVED_AMENDMENT,
        ("MISSING_COMMENCEMENT", None, ("EVENT_UNKNOWN",)), "UNRESOLVED",
    ),
    (
        "conditional_unverified", [_text()], [_cond_event()], (),
        ("CONDITIONAL", None), UncertaintyStatus.UNRESOLVED_AMENDMENT,
        ("CONDITIONAL", None, ("CONDITION_UNRESOLVED",)), "UNRESOLVED",
    ),
    (
        "conditional_verified_at_or_before_cutoff", [_text()], [_cond_event()], [_fulfillment(T1)],
        ("KNOWN_COMMENCED", "2020-01-15"), UncertaintyStatus.EXACT,
        ("KNOWN_COMMENCED", "2020-01-15", ()), "APPLIED",
    ),
    (
        "conditional_fulfillment_recorded_after_cutoff", [_text()], [_cond_event()], [_fulfillment(T3)],
        ("CONDITIONAL", None), UncertaintyStatus.UNRESOLVED_AMENDMENT,
        ("CONDITIONAL", None, ("CONDITION_UNRESOLVED",)), "UNRESOLVED",
    ),
    (
        "conditional_fulfillment_none_recorded", [_text()], [_cond_event()], [_fulfillment(None)],
        ("CONDITIONAL", None), UncertaintyStatus.UNRESOLVED_AMENDMENT,
        ("CONDITIONAL", None, ("CONDITION_UNRESOLVED",)), "UNRESOLVED",
    ),
    (
        "bad_event_recorded_after_cutoff_is_excluded", [_text()], [_bad_event(recorded_at=T3)], (),
        (None, None), UncertaintyStatus.EXACT,
        ("MISSING_COMMENCEMENT", None, ()), "APPLIED",
    ),
    (
        "conflicting_event", [_text()],
        [event("e_conf", CONFLICTING, recorded_at=T1)], (),
        ("CONFLICTING", None), UncertaintyStatus.UNRESOLVED_AMENDMENT,
        ("CONFLICTING", None, ()), "UNRESOLVED",
    ),
    (
        "delay_operation_known_date", [_text(), _delay(K)], [], (),
        ("KNOWN_COMMENCED", "2022-01-01"), UncertaintyStatus.EXACT,
        ("KNOWN_COMMENCED", "2022-01-01", ()), "APPLIED",
    ),
    (
        "delay_operation_unknown_date", [_text(), _delay(K, new_date=None)], [], (),
        ("UNKNOWN_COMMENCEMENT", None), UncertaintyStatus.UNRESOLVED_AMENDMENT,
        ("MISSING_COMMENCEMENT", None, ("OPERATION_UNKNOWN",)), "UNRESOLVED",
    ),
    (
        "other_target_bad_event_ignored", [_text()],
        [event("e_p2", LegalDate.known(KNOWN_DATE), recorded_at=T1, unknown=True, target_id="p2")], (),
        (None, None), UncertaintyStatus.EXACT,
        ("MISSING_COMMENCEMENT", None, ()), "APPLIED",
    ),
]


class Step13T1ParityAtEqualInput(unittest.TestCase):
    """T1: equal (events, operations, verified_ids) at equal K => equal verdicts."""

    def test_t1_matrix_gate_engine_and_commencement_of_agree_at_equal_k(self) -> None:
        for name, operations, events, fulfillments, gate, engine, co, replay_text in _T1_MATRIX:
            with self.subTest(scenario=name):
                self.assertEqual(_gate(operations, events, fulfillments), gate)
                mapped = commencement_uncertainty(
                    "p1", operations, events, known_at=K, fulfillments=fulfillments
                )
                mapped_uncertainty = mapped[0] if mapped else UncertaintyStatus.EXACT
                self.assertEqual(mapped_uncertainty, engine)
                result = _engine(operations, events, fulfillments)
                self.assertEqual(result.uncertainty, engine)
                self.assertEqual(_co(operations, events, fulfillments), co)
                replay = _replay(operations, events, fulfillments)
                self.assertEqual(_replay_text_status(replay), replay_text)
                # Clean on one door iff clean on every door, at equal K.
                self.assertEqual(result.uncertainty == UncertaintyStatus.EXACT, replay_text == "APPLIED")
                self.assertEqual(result.uncertainty == UncertaintyStatus.EXACT, gate[0] in (None, "KNOWN_COMMENCED"))
                replay_entry = _replay_comm(replay)
                if replay_entry is not None:
                    self.assertEqual(replay_entry, co)
                if co[0] == "KNOWN_COMMENCED":
                    self.assertEqual(replay_entry, co)

    def test_t1_none_recorded_text_op_legacy_downgrade_is_separate_from_cutoff(self) -> None:
        """STEP13 section 3.2 site 2, pinned apart from T1: the selector-only
        legacy downgrade (operation with recorded_at=None may precede the
        version) refuses EXACT in the engine while the gate, commencement_of
        and replay are clean at the same K.  A separate decision; untouched."""
        operations = [_text(recorded_at=None)]
        events = [_known_event()]
        self.assertEqual(_gate(operations, events), ("KNOWN_COMMENCED", "2020-01-15"))
        self.assertEqual(_co(operations, events), ("KNOWN_COMMENCED", "2020-01-15", ()))
        self.assertEqual(_replay_text_status(_replay(operations, events)), "APPLIED")
        self.assertEqual(
            _engine(operations, events).uncertainty,
            UncertaintyStatus.PARTIALLY_RECONSTRUCTED,
        )


class Step13T2AllOpsRecordedAtK(unittest.TestCase):
    """T2: every operation recorded_at=K vs selector transaction_time=K."""

    def test_t2_gate_traces_match_when_all_operations_recorded_at_k(self) -> None:
        rows = [
            ("known", [_text()], [_known_event()], (), ("KNOWN_COMMENCED", "2020-01-15", ())),
            ("unknown_date", [_text()], [_bad_event()], (), ("UNKNOWN_COMMENCEMENT", None, ("EVENT_UNKNOWN",))),
            ("conditional_verified", [_text()], [_cond_event()], [_fulfillment(T1)], ("KNOWN_COMMENCED", "2020-01-15", ())),
            ("conditional_unverified", [_text()], [_cond_event()], (), ("CONDITIONAL", None, ("CONDITION_UNRESOLVED",))),
            ("delay_known", [_text(), _delay(K)], [], (), ("KNOWN_COMMENCED", "2022-01-01", ())),
            ("delay_unknown", [_text(), _delay(K, new_date=None)], [], (), ("UNKNOWN_COMMENCEMENT", None, ("OPERATION_UNKNOWN",))),
        ]
        for name, operations, events, fulfillments, trace in rows:
            with self.subTest(scenario=name):
                self.assertTrue(all(o.recorded_at == K for o in operations))
                gate_status, gate_date = _gate(operations, events, fulfillments)
                co_status, co_date, causes = _co(operations, events, fulfillments)
                self.assertEqual((gate_status, gate_date, causes), trace)
                engine = _engine(operations, events, fulfillments, txn=K)
                replay = _replay(operations, events, fulfillments, recorded_at=K)
                self.assertEqual(
                    engine.uncertainty == UncertaintyStatus.EXACT,
                    _replay_text_status(replay) == "APPLIED",
                )
                self.assertEqual(
                    engine.uncertainty == UncertaintyStatus.EXACT,
                    gate_status in (None, "KNOWN_COMMENCED"),
                )
                replay_entry = _replay_comm(replay)
                if replay_entry is not None:
                    self.assertEqual(replay_entry, (co_status, co_date, causes))
                if co_status == "KNOWN_COMMENCED":
                    self.assertEqual(replay_entry, (co_status, co_date, causes))


class Step13T3InclusiveBoundary(unittest.TestCase):
    """T3: recorded_at == K is included; K + 1 microsecond is excluded."""

    def test_t3_boundary_in_memory_gate_engine_and_commencement_of(self) -> None:
        at_k = _bad_event(recorded_at=K)
        after_k = replace(at_k, recorded_at=K + timedelta(microseconds=1))
        operations = [_text(recorded_at=T1)]
        self.assertEqual(_gate(operations, [at_k]), ("UNKNOWN_COMMENCEMENT", None))
        self.assertEqual(_engine(operations, [at_k]).uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(_co(operations, [at_k]), ("MISSING_COMMENCEMENT", None, ("EVENT_UNKNOWN",)))
        self.assertEqual(_gate(operations, [after_k]), (None, None))
        self.assertEqual(_engine(operations, [after_k]).uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(_co(operations, [after_k]), ("MISSING_COMMENCEMENT", None, ()))

    def _storage_with_bad_event(self, recorded_at):
        storage = SQLiteStorage(":memory:")
        self.addCleanup(storage.close)
        _seed_chain(storage.connection)
        operation = _text(recorded_at=T1)
        storage.append_provision_version(base())
        storage.append_amendment_operation(operation)
        storage.append_commencement_event(_bad_event(recorded_at=recorded_at))
        return storage, operation

    def test_t3_boundary_in_storage_sql_cutoff_is_inclusive(self) -> None:
        at_k, operation = self._storage_with_bad_event(K)
        self.assertEqual([e.event_id for e in commencement_events_for(at_k, "p1", K)], ["e_bad"])
        self.assertEqual(_engine([operation], storage=at_k).uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)

        after_k_storage, operation2 = self._storage_with_bad_event(K + timedelta(microseconds=1))
        self.assertEqual(commencement_events_for(after_k_storage, "p1", K), ())
        self.assertEqual([e.event_id for e in commencement_events_for(after_k_storage, "p1")], ["e_bad"])
        self.assertEqual(_engine([operation2], storage=after_k_storage).uncertainty, UncertaintyStatus.EXACT)


class Step13T4TwoQuestionsByDesign(unittest.TestCase):
    """T4 fixtures for expert option (b): the difference is INTENTIONAL.

    Replay answers "what does stepwise reconstruction know when this
    operation was recorded?"; the selector answers "what was known at the
    query instant T?".  Neither answer is a bug, and neither door is
    capped by the other's cutoff.  These fixtures pin both directions so
    the difference can never silently appear or disappear.
    """

    def test_t4a_replay_knows_more_than_selector_by_design(self) -> None:
        """Event recorded T2, operation recorded T3, query at T1.5: the
        selector does not know the event yet (EXACT); replay judges the
        operation at T3, knows the event, and withholds application."""
        bad = _bad_event(recorded_at=T2)
        operation = _text(recorded_at=T3)
        selected = _engine([operation], [bad], txn=T15)
        self.assertEqual(selected.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(selected.known_at_ceiling, T15)
        self.assertEqual(selected.operations_after_ceiling, 1)
        replay = _replay([operation], [bad], recorded_at=REC)
        self.assertEqual(_replay_text_status(replay), "UNRESOLVED")

    def test_t4b_selector_knows_more_than_replay_by_design(self) -> None:
        """Event recorded T2, operation recorded T1, query at T4: the
        selector knows the bad event at T4 (withholds EXACT); replay
        judges the operation at T1, before the event existed, and applies."""
        bad = _bad_event(recorded_at=T2)
        operation = _text(recorded_at=T1)
        selected = _engine([operation], [bad], txn=T4)
        self.assertEqual(selected.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(selected.known_at_ceiling, T4)
        self.assertEqual(selected.operations_after_ceiling, 0)
        replay = _replay([operation], [bad], recorded_at=REC)
        self.assertEqual(_replay_text_status(replay), "APPLIED")


class Step13Increment3SingleDimensionPairs(unittest.TestCase):
    """Increment 3: same records, one dimension moved, verdict flips.

    Each pair is built with ``replace`` on a single ``recorded_at`` so the
    flip is provably caused by that input dimension, not by the code.
    """

    def test_pair_event_recorded_at_before_vs_after_cutoff_flips(self) -> None:
        """Direction: a bad event recorded before K blocks; recorded after
        K it is not known yet and the engine stays EXACT."""
        operations = [_text(recorded_at=T1)]
        before = _bad_event(recorded_at=T1)
        after = replace(before, recorded_at=T3)
        self.assertEqual(_engine(operations, [before]).uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(_engine(operations, [after]).uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(_gate(operations, [before]), ("UNKNOWN_COMMENCEMENT", None))
        self.assertEqual(_gate(operations, [after]), (None, None))

    def test_pair_fulfillment_recorded_between_cutoffs_flips(self) -> None:
        """Direction: a fulfillment recorded at/before K verifies the
        conditioned event (EXACT); recorded after K the condition is
        still unresolved at K (UNRESOLVED_AMENDMENT)."""
        operations = [_text(recorded_at=T1)]
        events = [_cond_event(recorded_at=T1)]
        verified = _fulfillment(T1)
        late = replace(verified, recorded_at=T3)
        self.assertEqual(_engine(operations, events, [verified]).uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(_engine(operations, events, [late]).uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(_gate(operations, events, [verified]), ("KNOWN_COMMENCED", "2020-01-15"))
        self.assertEqual(_gate(operations, events, [late]), ("CONDITIONAL", None))

    def test_pair_operation_recorded_at_before_vs_after_cutoff_flips(self) -> None:
        """Direction: an unknown-date DELAY recorded before K gates the
        query (UNRESOLVED_AMENDMENT); recorded after K it is not known
        yet and the query stays EXACT."""
        text_op = _text(recorded_at=T1)
        before = _delay(T1, new_date=None)
        after = replace(before, recorded_at=T3)
        self.assertEqual(_engine([text_op, before]).uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(_engine([text_op, after]).uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(_gate([text_op, before], []), ("UNKNOWN_COMMENCEMENT", None))
        self.assertEqual(_gate([text_op, after], []), (None, None))


class Step13Increment1CeilingDisplay(unittest.TestCase):
    """Increment 1: the selector shows its ceiling and the late-op count."""

    def setUp(self) -> None:
        self.ops_mixed = [
            _text(recorded_at=T1, oid="a"),
            _text(recorded_at=T3, oid="b"),
            _text(recorded_at=None, oid="c"),
            _text(recorded_at=K, oid="d"),
        ]

    def test_version_at_ceiling_present_counts_only_strictly_after(self) -> None:
        selection = provision_at([base()], "p1", LEGAL, K, operations=self.ops_mixed)
        self.assertEqual(selection.known_at_ceiling, K)
        # Only oid "b" (T3 > K); "d" is exactly at K, "c" has no recorded_at.
        self.assertEqual(selection.operations_after_ceiling, 1)

    def test_version_at_no_ceiling_is_none_and_zero(self) -> None:
        selection = provision_at([base()], "p1", LEGAL, None, operations=self.ops_mixed)
        self.assertIsNone(selection.known_at_ceiling)
        self.assertEqual(selection.operations_after_ceiling, 0)

    def test_version_at_all_operations_before_ceiling_counts_zero(self) -> None:
        selection = provision_at([base()], "p1", LEGAL, K, operations=[_text(recorded_at=T1)])
        self.assertEqual(selection.known_at_ceiling, K)
        self.assertEqual(selection.operations_after_ceiling, 0)

    def test_version_at_ceiling_on_every_return_branch(self) -> None:
        unknown_legal = provision_at([base()], "p1", None, K, operations=self.ops_mixed)
        self.assertEqual(unknown_legal.known_at_ceiling, K)
        self.assertEqual(unknown_legal.operations_after_ceiling, 1)
        no_match = provision_at([], "p1", LEGAL, K, operations=self.ops_mixed)
        self.assertEqual(no_match.known_at_ceiling, K)
        self.assertEqual(no_match.operations_after_ceiling, 1)

    def test_query_result_ceiling_and_count(self) -> None:
        late = _engine([_text(recorded_at=T3)])
        self.assertEqual(late.known_at_ceiling, K)
        self.assertEqual(late.operations_after_ceiling, 1)
        self.assertEqual(late.uncertainty, UncertaintyStatus.EXACT)

        early = _engine([_text(recorded_at=T1)])
        self.assertEqual(early.known_at_ceiling, K)
        self.assertEqual(early.operations_after_ceiling, 0)
        self.assertEqual(early.uncertainty, UncertaintyStatus.EXACT)

    def test_query_result_no_ceiling_is_none_and_zero(self) -> None:
        result = _engine([_text(recorded_at=T3)], txn=None)
        self.assertIsNone(result.known_at_ceiling)
        self.assertEqual(result.operations_after_ceiling, 0)

    def test_ceiling_fields_are_display_only_not_verdict_inputs(self) -> None:
        """Same query, same verdict, different counts: the fields report
        the cutoff situation; they never change the judgment."""
        before = provision_at([base()], "p1", LEGAL, K, operations=[_text(recorded_at=T1)])
        after = provision_at([base()], "p1", LEGAL, K, operations=[_text(recorded_at=T3)])
        self.assertEqual(before.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(after.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(before.operations_after_ceiling, 0)
        self.assertEqual(after.operations_after_ceiling, 1)


class Step13UnifiedReplayCeiling(unittest.TestCase):
    """STEP13 expert ruling, second half: ONE ceiling inside a replay call.

    The between-doors option (b) above stands (replay stepwise vs selector
    at T, ceiling shown not imposed across doors).  Inside a single replay
    call, however, STEP13 report section 3.2 sites 3-4 showed the same
    record taking two answers: the gate cut per operation while
    ``commencement_of`` ignored the cutoff (site 3), and with only
    ``as_of_transaction`` given the pre-pass and ``commencement_of`` were
    open while the gate used per-operation recorded time (site 4).  One
    ceiling per replay call now binds the pre-pass, the gate, ordering and
    ``commencement_of`` alike.  Sites 1-2 are separate decisions, untouched.
    """

    def test_a_as_of_transaction_ceiling_unifies_gate_and_commencement_of(self) -> None:
        """Only ``as_of_transaction=T2`` (site 4): a bad event recorded T3
        is invisible to every surface of this replay.  Before unification
        the gate (per-op T1) applied the text op while ``commencement_of``
        (open, known_at=None) degraded the same target with EVENT_UNKNOWN."""
        operations = [_text(recorded_at=T1)]
        events = [_known_event(recorded_at=T1), _bad_event(recorded_at=T3)]
        result = replay_amendments(
            base_versions=[base()], operations=operations, provisions=prov(),
            as_of_transaction=T2, commencements=events,
        )
        self.assertEqual(_replay_text_status(result), "APPLIED")
        self.assertEqual(_replay_comm(result), ("KNOWN_COMMENCED", "2020-01-15", ()))
        self.assertEqual(_co(operations, events, known_at=T2), ("KNOWN_COMMENCED", "2020-01-15", ()))
        entry = {c.target_id: c for c in result.commencement}["p1"]
        self.assertEqual(entry.known_at_ceiling, T2)
        self.assertEqual(entry.operations_after_ceiling, 0)

    def test_a_explicit_ceiling_caps_the_per_operation_gate(self) -> None:
        """Explicit ``recorded_at=T2`` caps a late operation's gate
        (site 5 direction): the text op and the bad event are both
        recorded T3, after the ceiling.  Before unification the gate used
        the operation's own T3, saw the bad event and withheld (UNRESOLVED)
        while ``commencement_of`` at T2 did not know it — replay knowing
        more than its own ceiling.  Now every surface agrees at T2, and the
        four visibility checks are unified on the same ceiling as well:
        an operation recorded T3, after the explicit T2 ceiling, is not
        known in this snapshot, so it stays PENDING (expert ruling) — no
        application under a smaller ceiling."""
        operations = [_text(recorded_at=T3)]
        events = [_known_event(recorded_at=T1), _bad_event(recorded_at=T3)]
        result = replay_amendments(
            base_versions=[base()], operations=operations, provisions=prov(),
            recorded_at=T2, commencements=events,
        )
        self.assertEqual(_replay_text_status(result), "PENDING")
        # The sole operation is PENDING at the ceiling, so this replay call
        # creates no commencement record for the target at all.
        self.assertIsNone(_replay_comm(result))
        # The same field values, proven on the analytic door with the same
        # inputs at the same ceiling.
        entry = commencement_of("p1", commencements=events, operations=operations, known_at=T2)
        self.assertEqual(entry.status.value, "KNOWN_COMMENCED")
        self.assertEqual(entry.commencement_date.value, date(2020, 1, 15))
        self.assertEqual(entry.known_at_ceiling, T2)
        self.assertEqual(entry.operations_after_ceiling, 1)

    def test_a_prepass_ordering_is_capped_by_the_same_ceiling(self) -> None:
        """Pre-pass: chained ops A (2021) -> B (2022), both recorded T3,
        and a known commencement event recorded T3 dated 2022-01-01.
        Uncapped, A's ordering date moves to the gate date 2022 and the
        undecided slot conflicts (SLOT_UNKNOWN); capped at T2 the event
        is not known yet, A keeps its nominal date and nothing conflicts."""
        from temporal_engine.amendments import (
            OrderingDateStrategy,
            detect_conflicts,
            operation_ordering_date,
        )

        a_op = op("A", date(2021, 1, 1), SYN + " v1", old_text="original", recorded_at=T3)
        b_op = op("B", date(2022, 1, 1), SYN + " v2", old_text=SYN + " v1", recorded_at=T3)
        ev2022 = event("e2022", LegalDate.known(date(2022, 1, 1)), recorded_at=T3)
        ops = [a_op, b_op]
        self.assertEqual(
            operation_ordering_date(
                a_op, strategy=OrderingDateStrategy.ADJUSTED,
                operations=ops, commencements=[ev2022], known_at=None,
            ).value,
            date(2022, 1, 1),
        )
        self.assertEqual(
            operation_ordering_date(
                a_op, strategy=OrderingDateStrategy.ADJUSTED,
                operations=ops, commencements=[ev2022], known_at=T2,
            ).value,
            date(2021, 1, 1),
        )
        self.assertEqual(
            [(c.kind, c.operation_ids) for c in detect_conflicts(ops, commencements=[ev2022])],
            [("SLOT_UNKNOWN", ("A", "B"))],
        )
        self.assertEqual(detect_conflicts(ops, commencements=[ev2022], known_at=T2), ())
        result = replay_amendments(
            base_versions=[base()], operations=ops, provisions=prov(),
            as_of_transaction=T2, commencements=[ev2022],
        )
        self.assertEqual(result.conflicts, ())

    def test_b_late_commencement_operation_excluded_from_commencement_of_like_gate(self) -> None:
        """Site 3: a DELAY operation recorded T3, judged at known_at=T2, is
        excluded from ``commencement_of`` exactly as the gate skips it
        (commencement.py:223-225) — no known date from it and no false
        missing cause.  Measured before: gate (None, None) while
        ``commencement_of`` returned KNOWN_COMMENCED from the late op."""
        late_delay = _delay(T3)
        self.assertEqual(_gate([late_delay], [], known_at=T2), (None, None))
        late = commencement_of("p1", operations=[late_delay], known_at=T2)
        self.assertEqual(late.status.value, "MISSING_COMMENCEMENT")
        self.assertEqual(late.missing_causes, ())
        self.assertFalse(late.delayed)
        self.assertEqual(late.known_at_ceiling, T2)
        self.assertEqual(late.operations_after_ceiling, 1)
        # An unknown-date late DELAY must not become a false OPERATION_UNKNOWN.
        late_unknown = commencement_of("p1", operations=[_delay(T3, new_date=None)], known_at=T2)
        self.assertEqual(late_unknown.status.value, "MISSING_COMMENCEMENT")
        self.assertEqual(late_unknown.missing_causes, ())
        # Controls: the same operation recorded at/before T2, or judged
        # with no ceiling at all, is known exactly as before.
        early = commencement_of("p1", operations=[_delay(T1)], known_at=T2)
        self.assertEqual(early.status.value, "KNOWN_COMMENCED")
        self.assertEqual(early.commencement_date.value, date(2022, 1, 1))
        self.assertTrue(early.delayed)
        open_ended = commencement_of("p1", operations=[late_delay], known_at=None)
        self.assertEqual(open_ended.status.value, "KNOWN_COMMENCED")
        self.assertEqual(open_ended.commencement_date.value, date(2022, 1, 1))

    def test_c_no_ceiling_or_distant_recorded_at_keeps_per_operation_behaviour(self) -> None:
        """Measured preservation: with no ceiling at all, and with an
        explicit ``recorded_at=REC`` lying beyond every operation, the
        per-operation gate cutoff is unchanged (``min(per-op, REC)`` is
        the per-op value), so the old verdicts stand: a text op recorded
        T3 sees the bad event recorded T2 and is withheld, while a text
        op recorded T1 is judged before the event existed and applies."""
        bad = _bad_event(recorded_at=T2)
        late_text = [_text(recorded_at=T3)]
        early_text = [_text(recorded_at=T1)]

        def run(operations, **kwargs):
            return _replay_text_status(replay_amendments(
                base_versions=[base()], operations=operations, provisions=prov(),
                commencements=[bad], **kwargs,
            ))

        self.assertEqual(run(late_text), "UNRESOLVED")
        self.assertEqual(run(early_text), "APPLIED")
        self.assertEqual(run(late_text, recorded_at=REC), "UNRESOLVED")
        self.assertEqual(run(early_text, recorded_at=REC), "APPLIED")

    def test_d_commencement_result_shows_ceiling_and_late_operation_count(self) -> None:
        """``CommencementResult`` carries the ceiling it was judged at and
        how many of the operations passed in were recorded after it:
        present with a ceiling, absent (None/0) without one, strict ``>``
        at the boundary — on the analytic door and through replay."""
        mixed = [
            _text(recorded_at=T1, oid="a"),
            _text(recorded_at=T3, oid="b"),
            _text(recorded_at=None, oid="c"),
            _text(recorded_at=T2, oid="d"),
        ]
        with_ceiling = commencement_of("p1", operations=mixed, known_at=T2)
        self.assertEqual(with_ceiling.known_at_ceiling, T2)
        # Only "b" (T3 > T2); "d" is exactly at the ceiling, "c" is undated.
        self.assertEqual(with_ceiling.operations_after_ceiling, 1)
        without_ceiling = commencement_of("p1", operations=mixed, known_at=None)
        self.assertIsNone(without_ceiling.known_at_ceiling)
        self.assertEqual(without_ceiling.operations_after_ceiling, 0)
        known = commencement_of("p1", commencements=[_known_event()], known_at=T2)
        self.assertEqual(known.status.value, "KNOWN_COMMENCED")
        self.assertEqual(known.known_at_ceiling, T2)
        self.assertEqual(known.operations_after_ceiling, 0)
        # Through replay the entry carries the replay call's single ceiling
        # (recorded_at=T2) and counts the late DELAY operation passed in.
        result = replay_amendments(
            base_versions=[base()], operations=[_text(recorded_at=T1), _delay(T3)],
            provisions=prov(), recorded_at=T2, commencements=[_known_event(recorded_at=T1)],
        )
        entry = {c.target_id: c for c in result.commencement}["p1"]
        self.assertEqual(entry.known_at_ceiling, T2)
        self.assertEqual(entry.operations_after_ceiling, 1)
        self.assertFalse(entry.delayed)


class Step13VisibilityChecksUnifiedCeiling(unittest.TestCase):
    """Expert third review (PR #3): the four replay visibility checks take
    the call's single ``ceiling`` -- not ``as_of_transaction`` alone -- and
    ``operations_after_ceiling`` on a ``commencement_of`` result counts
    only this target's operations."""

    def test_visibility_checks_use_ceiling_not_as_of_transaction(self) -> None:
        """Explicit ``recorded_at=T2`` (the ceiling) is smaller than
        ``as_of_transaction=T3`` and the text operation is recorded
        between them (2024-02-15).  The operation is not known at the
        ceiling, so it is not applied (PENDING); before unification the
        main visibility check compared against T3, let it through, and
        replay APPLIED it while the gate and ``commencement_of`` judged
        the same call at T2.  No application under a smaller ceiling."""
        between = datetime(2024, 2, 15, tzinfo=UTC)
        operations = [_text(recorded_at=between)]
        events = [_known_event(recorded_at=T1), _bad_event(recorded_at=T3)]
        result = replay_amendments(
            base_versions=[base()], operations=operations, provisions=prov(),
            as_of_transaction=T3, recorded_at=T2, commencements=events,
        )
        self.assertEqual(_replay_text_status(result), "PENDING")
        # The PENDING reason names the cut actually compared against --
        # the replay ceiling (T2) -- not ``as_of_transaction`` (T3), even
        # though the operation is known at as_of_transaction.
        pending = next(a for a in result.applications if a.operation_id == "text")
        self.assertEqual(
            pending.reason,
            "recorded time unknown or after the replay ceiling; operation not yet known to the system",
        )
        self.assertNotIn("as_of_transaction", pending.reason)
        # The gate and commencement_of agree on the same T2 cut: the known
        # T1 event is in, the bad T3 event is not known yet, and the late
        # operation is counted after the ceiling.
        self.assertEqual(_gate(operations, events, known_at=T2), ("KNOWN_COMMENCED", "2020-01-15"))
        self.assertEqual(_co(operations, events, known_at=T2), ("KNOWN_COMMENCED", "2020-01-15", ()))
        direct = commencement_of("p1", operations=operations, commencements=events, known_at=T2)
        self.assertEqual(direct.status.value, "KNOWN_COMMENCED")
        self.assertEqual(direct.known_at_ceiling, T2)
        self.assertEqual(direct.operations_after_ceiling, 1)
        # Control: without the smaller explicit recorded_at the ceiling is
        # as_of_transaction=T3, the operation recorded 2024-02-15 is known
        # at it, and the bad T3 event is invisible to its own gate, so the
        # same operation applies.
        control = replay_amendments(
            base_versions=[base()], operations=operations, provisions=prov(),
            as_of_transaction=T3, commencements=events,
        )
        self.assertEqual(_replay_text_status(control), "APPLIED")

    def test_correction_pending_reason_names_the_replay_ceiling(self) -> None:
        """Correction visibility: a correction recorded between the
        explicit ceiling T2 and ``as_of_transaction=T3`` stays PENDING,
        and its reason names the replay ceiling -- the cut actually
        compared against -- not ``as_of_transaction``."""
        between = datetime(2024, 2, 15, tzinfo=UTC)
        operations = [
            _text(recorded_at=T1),
            op(
                "corr", date(2021, 1, 1), SYN + " v1-corrected",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=between, corrects_operation_id="text",
                old_text="original",
            ),
        ]
        result = replay_amendments(
            base_versions=[base()], operations=operations, provisions=prov(),
            as_of_transaction=T3, recorded_at=T2,
        )
        corr_app = next(a for a in result.applications if a.operation_id == "corr")
        self.assertEqual(corr_app.status.value, "PENDING")
        self.assertEqual(
            corr_app.reason,
            "correction recorded time unknown or after the replay ceiling; not yet known to the system",
        )
        self.assertNotIn("as_of_transaction", corr_app.reason)

    def test_delay_overlay_visibility_uses_ceiling_not_as_of_transaction(self) -> None:
        """Fifth check: the DELAY overlay's stamp takes the same ceiling.

        Re-fixtured under the PR #3 item-2 ruling (base versions are
        filtered by the unified ceiling, not by ``as_of_transaction``
        alone): the original construction clamped an undated retro
        candidate up to a base recorded 2024-02-15 -- after the ceiling
        T2 (2024-02-01) -- but that base is no longer visible at T2, and
        mechanically no visible candidate can carry a stamp past the
        ceiling any more: an explicit operation is stamped at its own
        ``recorded_at`` (already checked against the ceiling in the
        main loop) and an undated one is clamped to its predecessor,
        inductively at/under the ceiling.  The closest honest
        construction therefore puts the between-cutoffs stamp on the
        DELAY operation itself -- the other component of the overlay
        stamp ``max(delay, candidate)`` -- over a candidate built on
        the visible (2019) base at T1.  The overlay stamp would be
        2024-02-15, after the explicit ceiling T2 and before
        ``as_of_transaction=T3`` (2024-03-01); no overlay is
        materialised in the capped call (the DELAY is cut in the same
        overlay loop, upstream of the stamp comparison).
        Control: with the explicit ``recorded_at`` raised to T3 the
        ceiling is ``as_of_transaction`` itself and the same overlay is
        materialised, stamped 2024-02-15.
        """
        between = datetime(2024, 2, 15, tzinfo=UTC)
        retro = op(
            "retro", date(2023, 1, 1), SYN + " retro",
            otype=AmendmentOperationType.RETROACTIVE_EFFECT,
            new_effective_date=date(2020, 6, 1), old_text="original",
            recorded_at=T1,
        )
        operations = [retro, _delay(between)]

        capped = replay_amendments(
            base_versions=[base()], operations=operations, provisions=prov(),
            as_of_transaction=T3, recorded_at=T2,
        )
        capped_ids = {v.version_id for v in capped.versions}
        self.assertIn("p1@retro", capped_ids)
        candidate = next(v for v in capped.versions if v.version_id == "p1@retro")
        self.assertEqual(candidate.transaction.recorded_at, T1)
        self.assertEqual(
            {a.operation_id: a.status.value for a in capped.applications}["delay"],
            "PENDING",
        )
        self.assertNotIn("p1@delay", capped_ids)
        self.assertNotIn("p1@delay-predecessor", capped_ids)

        control = replay_amendments(
            base_versions=[base()], operations=operations, provisions=prov(),
            as_of_transaction=T3, recorded_at=T3,
        )
        control_ids = {v.version_id for v in control.versions}
        self.assertIn("p1@delay", control_ids)
        self.assertIn("p1@delay-predecessor", control_ids)
        overlay = next(v for v in control.versions if v.version_id == "p1@delay")
        self.assertEqual(overlay.transaction.recorded_at, between)

    def test_operations_after_ceiling_counts_only_this_targets_operations(self) -> None:
        """Two operations recorded after the ceiling, one per target:
        each target's result counts only its own operation (1, not 2)."""
        p1_late = _text(recorded_at=T3, oid="p1_late")
        p2_late = op(
            "p2_late", date(2021, 1, 1), SYN + " v1",
            old_text="original", recorded_at=T3, target_id="p2",
        )
        operations = [p1_late, p2_late]
        result_p1 = commencement_of("p1", operations=operations, known_at=T2)
        result_p2 = commencement_of("p2", operations=operations, known_at=T2)
        self.assertEqual(result_p1.known_at_ceiling, T2)
        self.assertEqual(result_p1.operations_after_ceiling, 1)
        self.assertEqual(result_p2.known_at_ceiling, T2)
        self.assertEqual(result_p2.operations_after_ceiling, 1)


class Step13ReviewItems3And4(unittest.TestCase):
    """PR #3 delegated-review items 3 and 4.

    Item 3: an undated DELAY at ``as_of_transaction=2024-02-01`` (T2)
    previously split the doors -- PENDING in the replay application loop
    (fallback ``None``) but ``KNOWN_COMMENCED`` in ``commencement_of``
    (fallback to the ceiling), with the text operation still ordered
    onto the delay date and ``operations_after_ceiling`` at 0.  The
    fallback is now unified on the ceiling for commencement operations,
    so both doors judge the undated DELAY alike.

    Item 4: the commencement events and condition fulfillments the
    ceiling cuts are counted on ``CommencementResult`` instead of
    vanishing invisibly.
    """

    def test_item3_undated_delay_at_as_of_transaction_agrees_between_doors(self) -> None:
        """Reviewer check at T2: the text op is recorded explicitly at
        T1 (before the ceiling, so it passes the loop's own visibility
        check and shows the ordering), the DELAY has no ``recorded_at``
        at all.  Before unification the DELAY application was PENDING
        while ``commencement_of`` returned KNOWN_COMMENCED 2022-01-01
        and the text version was ordered onto 2022-01-01.  Now the
        loop, the gate/ordering and ``commencement_of`` all judge the
        undated DELAY as known at the ceiling: APPLIED there,
        KNOWN_COMMENCED here, and ``operations_after_ceiling`` = 0 is
        consistent with that judgment (undated is not after the
        ceiling, it is known at it)."""
        ceiling = datetime(2024, 2, 1, tzinfo=UTC)
        self.assertEqual(ceiling, T2)
        operations = [_text(recorded_at=T1), _delay(None)]
        result = replay_amendments(
            base_versions=[base()], operations=operations, provisions=prov(),
            as_of_transaction=ceiling,
        )
        statuses = {a.operation_id: a.status.value for a in result.applications}
        self.assertEqual(statuses["delay"], "APPLIED")
        self.assertEqual(statuses["text"], "APPLIED")
        entry = {c.target_id: c for c in result.commencement}["p1"]
        self.assertEqual(entry.status.value, "KNOWN_COMMENCED")
        self.assertEqual(entry.commencement_date.value, date(2022, 1, 1))
        self.assertTrue(entry.delayed)
        self.assertEqual(entry.known_at_ceiling, ceiling)
        self.assertEqual(entry.operations_after_ceiling, 0)
        # The analytic door at the same ceiling gives the same judgment.
        direct = commencement_of("p1", operations=operations, known_at=ceiling)
        self.assertEqual(direct.status.value, entry.status.value)
        self.assertEqual(direct.commencement_date.value, entry.commencement_date.value)
        self.assertEqual(direct.delayed, entry.delayed)
        self.assertEqual(direct.operations_after_ceiling, 0)
        self.assertEqual(
            _gate(operations, [], known_at=ceiling), ("KNOWN_COMMENCED", "2022-01-01")
        )
        # Ordering the text operation onto the delay date is now backed
        # by the same judgment on every door, not by the gate alone.
        text_version = next(v for v in result.versions if v.version_id == "p1@text")
        self.assertEqual(text_version.legal_interval.start.value, date(2022, 1, 1))
        # Control: with no ceiling at all (explicit ``known_at=None`` on
        # the analytic door, no as_of/explicit recorded time in replay)
        # the undated DELAY is judged exactly as before unification.
        open_result = replay_amendments(
            base_versions=[base()], operations=operations, provisions=prov(),
        )
        open_statuses = {a.operation_id: a.status.value for a in open_result.applications}
        self.assertEqual(open_statuses["delay"], "APPLIED")
        open_entry = {c.target_id: c for c in open_result.commencement}["p1"]
        self.assertEqual(open_entry.status.value, "KNOWN_COMMENCED")
        self.assertIsNone(open_entry.known_at_ceiling)
        self.assertEqual(open_entry.operations_after_ceiling, 0)
        open_direct = commencement_of("p1", operations=operations, known_at=None)
        self.assertEqual(open_direct.status.value, "KNOWN_COMMENCED")
        self.assertEqual(open_direct.commencement_date.value, date(2022, 1, 1))

    def test_item3_undated_text_operation_still_pending_at_as_of(self) -> None:
        """The unification is scoped to commencement operations: an
        undated TEXT operation at a ceiling is still PENDING in the
        loop (legacy fallback), so the preserved behaviour pinned by
        ``test_legacy_unknown_recorded_time_is_pending_at_as_of``
        stands."""
        result = replay_amendments(
            base_versions=[base()], operations=[_text(recorded_at=None)],
            provisions=prov(), as_of_transaction=T2,
        )
        self.assertEqual(_replay_text_status(result), "PENDING")

    def test_item4_cut_event_and_fulfillment_are_counted(self) -> None:
        """A conditioned event and its fulfillment recorded after the
        ceiling are cut invisibly -- the verdict stays clean from the
        known T1 event -- but both new counters report the cut (1
        each), while ``operations_after_ceiling`` keeps its existing
        semantics.  Without a ceiling both counters are 0.  Through
        replay the same counts ride the ``record_commencement`` entry."""
        operations = [_text(recorded_at=T1), _text(recorded_at=T3, oid="late")]
        events = [_known_event(recorded_at=T1), _cond_event(recorded_at=T3)]
        fulfillments = [_fulfillment(T3)]
        cut = commencement_of(
            "p1", operations=operations, commencements=events,
            known_at=T2, fulfillments=fulfillments,
        )
        self.assertEqual(cut.status.value, "KNOWN_COMMENCED")
        self.assertEqual(cut.commencement_date.value, KNOWN_DATE)
        self.assertEqual(cut.known_at_ceiling, T2)
        self.assertEqual(cut.operations_after_ceiling, 1)
        self.assertEqual(cut.commencement_events_after_ceiling, 1)
        self.assertEqual(cut.condition_fulfillments_after_ceiling, 1)
        # No ceiling at all: nothing is cut and both counters are 0
        # (the late fulfillment verifies the conditioned event open-ended).
        open_ended = commencement_of(
            "p1", operations=operations, commencements=events,
            known_at=None, fulfillments=fulfillments,
        )
        self.assertIsNone(open_ended.known_at_ceiling)
        self.assertEqual(open_ended.operations_after_ceiling, 0)
        self.assertEqual(open_ended.commencement_events_after_ceiling, 0)
        self.assertEqual(open_ended.condition_fulfillments_after_ceiling, 0)
        # Through replay (record_commencement -> commencement_of) the
        # entry carries the same cut counts under the replay ceiling.
        result = replay_amendments(
            base_versions=[base()], operations=[_text(recorded_at=T1)],
            provisions=prov(), recorded_at=T2, commencements=events,
            fulfillments=fulfillments,
        )
        entry = {c.target_id: c for c in result.commencement}["p1"]
        self.assertEqual(entry.known_at_ceiling, T2)
        self.assertEqual(entry.commencement_events_after_ceiling, 1)
        self.assertEqual(entry.condition_fulfillments_after_ceiling, 1)

    def test_item4_cut_counts_are_scoped_to_the_target(self) -> None:
        """Another target's cut event and its fulfillment do not inflate
        this target's counters (both new counts are target-scoped, the
        fulfillment through its ``condition_event_id``)."""
        other_event = event(
            "e_p2_cond", LegalDate.known(KNOWN_DATE), recorded_at=T3,
            condition="ratification", target_id="p2",
        )
        other_fulfillment = ConditionFulfillment(
            fulfillment_id="f_p2", condition_event_id="e_p2_cond",
            fulfilled_at=LegalDate.known(date(2020, 3, 1)), evidence_id="ev",
            source_amendment_id="amd", recorded_at=T3,
        )
        result = commencement_of(
            "p1", operations=[_text(recorded_at=T1)],
            commencements=[_known_event(recorded_at=T1), other_event],
            known_at=T2, fulfillments=[other_fulfillment],
        )
        self.assertEqual(result.status.value, "KNOWN_COMMENCED")
        self.assertEqual(result.commencement_events_after_ceiling, 0)
        self.assertEqual(result.condition_fulfillments_after_ceiling, 0)


class Step13CutoffRuleBuiltDirectly(unittest.TestCase):
    """The cutoff rule itself, built directly through ``replay_amendments``.

    Every input family -- base version, operation, DELAY overlay -- is
    stamped on both sides of the call ceiling, and the whole result is
    checked as a rule, not as one line executing: no version carries a
    transaction stamp after the call ceiling, and a target whose inputs
    were cut does not report ``EXACT``.

    One family cannot be built any more: an overlay stamp above the
    ceiling.  That state is impossible by construction, and the reason is
    pinned in the third test's docstring with file and line; the cut that
    would catch it is kept in ``amendments`` as unreachable defence, marked
    as such in the code.  The overlay family itself IS built here -- see
    ``test_overlay_family_is_built_and_stamped_at_or_under_the_ceiling``;
    an earlier version of this class asserted the overlay rule without ever
    materialising an overlay, so the stamp line was never evaluated in it.
    """

    CEILING = T1   # 2024-01-01
    AS_OF = T2     # 2024-02-01
    BETWEEN = datetime(2024, 1, 15, tzinfo=UTC)  # CEILING < BETWEEN < AS_OF

    def _assert_no_version_after(self, result, ceiling):
        for version in result.versions:
            self.assertLessEqual(
                version.transaction.recorded_at, ceiling, version.version_id
            )

    def _late_base(self):
        return replace(
            base(), transaction=TransactionInterval(recorded_at=self.BETWEEN)
        )

    def test_base_stamp_takes_the_ceiling_and_a_cut_base_is_not_exact(self):
        capped = replay_amendments(
            base_versions=[self._late_base()], operations=[], provisions=prov(),
            as_of_transaction=self.AS_OF, recorded_at=self.CEILING,
        )
        self._assert_no_version_after(capped, self.CEILING)
        provision = capped.provision("p1")
        self.assertIsNotNone(provision)
        self.assertNotEqual(provision.uncertainty, UncertaintyStatus.EXACT)

        control = replay_amendments(
            base_versions=[self._late_base()], operations=[], provisions=prov(),
            as_of_transaction=self.AS_OF,
        )
        control_provision = control.provision("p1")
        self.assertIsNotNone(control_provision)
        self.assertEqual(control_provision.uncertainty, UncertaintyStatus.EXACT)

    def test_operation_and_overlay_stamps_never_exceed_the_ceiling(self):
        text = _text(recorded_at=T3)
        capped = replay_amendments(
            base_versions=[base()], operations=[text], provisions=prov(),
            as_of_transaction=self.AS_OF, recorded_at=self.CEILING,
        )
        self._assert_no_version_after(capped, self.CEILING)
        statuses = {a.operation_id: a.status.value for a in capped.applications}
        self.assertEqual(statuses["text"], "PENDING")

        control = replay_amendments(
            base_versions=[base()], operations=[text], provisions=prov(),
            as_of_transaction=T3,
        )
        self._assert_no_version_after(control, T3)
        control_statuses = {
            a.operation_id: a.status.value for a in control.applications
        }
        self.assertEqual(control_statuses["text"], "APPLIED")

        # DELAY overlay: the candidate is the retro op's version, stamped by
        # its clamped predecessor; the overlay stamp is
        # max(delay, candidate).  Capped at T2 the overlay is not built;
        # without the smaller explicit ceiling it is.
        retro = op(
            "retro", date(2023, 1, 1), SYN + " retro",
            otype=AmendmentOperationType.RETROACTIVE_EFFECT,
            new_effective_date=date(2020, 6, 1), old_text="original",
            recorded_at=None,
        )
        late_base = replace(
            base(),
            transaction=TransactionInterval(
                recorded_at=datetime(2024, 2, 15, tzinfo=UTC)
            ),
        )
        overlay_ops = [retro, _delay(T1)]
        overlay_capped = replay_amendments(
            base_versions=[late_base], operations=overlay_ops,
            provisions=prov(), as_of_transaction=T3, recorded_at=T2,
        )
        self._assert_no_version_after(overlay_capped, T2)
        # The base stamped between the ceiling and as_of_transaction grounds
        # nothing: its stamp never appears in the result.
        self.assertNotIn(
            datetime(2024, 2, 15, tzinfo=UTC),
            {v.transaction.recorded_at for v in overlay_capped.versions},
        )

        overlay_control = replay_amendments(
            base_versions=[late_base], operations=overlay_ops,
            provisions=prov(), as_of_transaction=T3,
        )
        self._assert_no_version_after(overlay_control, T3)
        self.assertIn("base-p1", {v.version_id for v in overlay_control.versions})

    def test_overlay_family_is_built_and_stamped_at_or_under_the_ceiling(self):
        """PR #3 review item 3: the overlay family is actually built here.

        The DELAY overlay stamp line was evaluated zero times in this class
        before this test: the earlier "overlay control" only asserted that
        the base version survived, because its undated retro operation is
        PENDING at the ceiling and so never becomes a candidate.  This case
        gives the retro operation an explicit stamp, which makes the
        candidate real, and builds the overlay.
        """
        between = datetime(2024, 2, 15, tzinfo=UTC)
        retro = op(
            "retro", date(2023, 1, 1), SYN + " retro",
            otype=AmendmentOperationType.RETROACTIVE_EFFECT,
            new_effective_date=date(2020, 6, 1), old_text="original",
            recorded_at=T1,
        )
        built = replay_amendments(
            base_versions=[base()], operations=[retro, _delay(between)],
            provisions=prov(), as_of_transaction=T3, recorded_at=T3,
        )
        ids = {v.version_id for v in built.versions}
        self.assertIn("p1@retro", ids)
        self.assertIn("p1@delay", ids)
        self.assertIn("p1@delay-predecessor", ids)
        overlay = next(v for v in built.versions if v.version_id == "p1@delay")
        self.assertEqual(overlay.transaction.recorded_at, between)
        self._assert_no_version_after(built, T3)

        # Same inputs under the smaller explicit ceiling T2: the DELAY is cut
        # before the stamp comparison, so no overlay is materialised.
        capped = replay_amendments(
            base_versions=[base()], operations=[retro, _delay(between)],
            provisions=prov(), as_of_transaction=T3, recorded_at=T2,
        )
        self.assertNotIn("p1@delay", {v.version_id for v in capped.versions})
        self.assertNotIn("p1@delay-predecessor", {v.version_id for v in capped.versions})
        self._assert_no_version_after(capped, T2)

        # Strict boundary: a DELAY recorded exactly at the ceiling is known,
        # so the overlay is built and stamped at the ceiling, not cut.
        at_ceiling = replay_amendments(
            base_versions=[base()], operations=[retro, _delay(T2)],
            provisions=prov(), as_of_transaction=T3, recorded_at=T2,
        )
        self.assertIn("p1@delay", {v.version_id for v in at_ceiling.versions})
        boundary = next(v for v in at_ceiling.versions if v.version_id == "p1@delay")
        self.assertEqual(boundary.transaction.recorded_at, T2)
        self._assert_no_version_after(at_ceiling, T2)

    def test_synthesized_base_stamp_is_clamped_to_the_ceiling(self):
        """PR #3 review item 4: the synthesized baseline takes the ceiling.

        A provision registered with no version gets a synthesized
        ``<id>@base`` stamped at the call's system time.  With
        ``recorded_at`` later than ``as_of_transaction`` that stamp landed
        ABOVE the ceiling -- the one state in which the rule this class
        declares failed, and the state the old docstring of the third test
        below claimed could not exist.
        """
        ceiling = self.AS_OF   # min(as_of_transaction T2, recorded_at T3)
        result = replay_amendments(
            base_versions=[], operations=[], provisions=prov(),
            as_of_transaction=self.AS_OF, recorded_at=T3,
        )
        self._assert_no_version_after(result, ceiling)
        stamped = {v.version_id: v.transaction.recorded_at for v in result.versions}
        self.assertEqual(stamped["p1@base"], ceiling)
        provision = result.provision("p1")
        self.assertIsNotNone(provision)
        self.assertEqual(provision.uncertainty, UncertaintyStatus.MISSING_BASELINE_TEXT)

        # Control: with no cutoff at all there is no ceiling to clamp to, and
        # the synthesized stamp is the replay epoch, exactly as before.
        open_call = replay_amendments(
            base_versions=[], operations=[], provisions=prov(),
        )
        self.assertEqual(
            {v.version_id: v.transaction.recorded_at for v in open_call.versions}["p1@base"],
            REPLAY_EPOCH,
        )

    def test_overlay_stamp_after_the_ceiling_is_impossible_by_construction(self):
        """Why no input can make the overlay stamp exceed the ceiling.

        The overlay stamp is ``max(delay stamp, candidate stamp)`` at
        ``amendments.py:2458``.  Both components are bounded by the
        ceiling before that line: a DELAY operation with an explicit
        ``recorded_at`` after the ceiling is cut at
        ``amendments.py:2183`` (and its sort key falls back to
        ``recorded_sys`` only for an undated operation,
        ``amendments.py:2384``); a candidate version stamp is either the
        operation's own explicit stamp, already cut by the same loop, or
        a clamped implicit stamp that can never exceed its predecessor's
        stamp (``amendments.py:1706``); and base versions themselves are
        filtered on the ceiling (``amendments.py:1833``).  So a stamp
        above the ceiling would need a visible base above the ceiling.
        This test builds the closest case -- a DELAY known at the
        ceiling over a base that is not -- and asserts the rule holds.  The
        overlay family itself is built, not merely reasoned about, in
        ``test_overlay_family_is_built_and_stamped_at_or_under_the_ceiling``.

        The cut is kept in the code as unreachable defence and labelled so
        there, rather than deleted: if any of those three bounds is ever
        broken, the cut is the last guard that keeps a version stamped after
        the ceiling out of the result.  No input reaches it, so no test can
        drive it; that is a property of the bounds, not an untested path.
        """
        capped = replay_amendments(
            base_versions=[self._late_base()], operations=[_delay(T1)],
            provisions=prov(),
            as_of_transaction=self.AS_OF, recorded_at=self.CEILING,
        )
        self._assert_no_version_after(capped, self.CEILING)
        ids = {v.version_id for v in capped.versions}
        self.assertNotIn("p1@delay", ids)
        self.assertNotIn("p1@delay-predecessor", ids)


class Step13QueryDoorEventCounters(unittest.TestCase):
    """PR #3 review item 1: the query door shows what the ceiling cut.

    ``TemporalQueryEngine`` answered ``EXACT`` with a zero counter while a
    commencement event or a condition fulfilment recorded after the
    transaction time had been cut by the gate: the door showed the
    operations cut and nothing else.  Both counts now ride the same ceiling
    and the same strict ``>`` cut, computed by one shared function, so the
    replay door, the selector and the query door cannot disagree.
    """

    CEILING = T2

    def _sources(self):
        """Two records known at the ceiling, two the ceiling cuts."""
        known = _known_event(recorded_at=T1)       # the gate keeps a date
        conditioned = _cond_event(recorded_at=T1)  # resolved by f1 below
        cut_event = event("e_late", LegalDate.known(KNOWN_DATE), recorded_at=T3)
        cut_fulfillment = ConditionFulfillment(
            fulfillment_id="f_late", condition_event_id="e_cond",
            fulfilled_at=LegalDate.known(date(2020, 4, 1)), evidence_id="ev",
            source_amendment_id="amd", recorded_at=T3,
        )
        return [known, conditioned, cut_event], [_fulfillment(T1), cut_fulfillment]

    def test_door_counts_a_cut_event_and_a_cut_fulfillment_and_stays_exact(self) -> None:
        events, fulfillments = self._sources()
        result = _engine((), events, fulfillments, txn=self.CEILING)
        self.assertEqual(result.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(result.known_at_ceiling, self.CEILING)
        self.assertEqual(result.commencement_events_after_ceiling, 1)
        self.assertEqual(result.condition_fulfillments_after_ceiling, 1)

        # The selector carries the same counts, so the door is not keeping a
        # second opinion.
        selection = provision_at(
            [base()], "p1", LEGAL, self.CEILING,
            commencements=events, fulfillments=fulfillments,
        )
        self.assertEqual(selection.known_at_ceiling, self.CEILING)
        self.assertEqual(selection.commencement_events_after_ceiling, 1)
        self.assertEqual(selection.condition_fulfillments_after_ceiling, 1)

        # And the replay door agrees on the same inputs.
        replay = commencement_of(
            "p1", operations=(), commencements=events,
            known_at=self.CEILING, fulfillments=fulfillments,
        )
        self.assertEqual(replay.commencement_events_after_ceiling, 1)
        self.assertEqual(replay.condition_fulfillments_after_ceiling, 1)

    def test_no_ceiling_and_a_clean_ceiling_count_nothing(self) -> None:
        events, fulfillments = self._sources()
        open_door = _engine((), events, fulfillments, txn=None)
        self.assertIsNone(open_door.known_at_ceiling)
        self.assertEqual(open_door.commencement_events_after_ceiling, 0)
        self.assertEqual(open_door.condition_fulfillments_after_ceiling, 0)

        clean_events = [_known_event(recorded_at=T1), _cond_event(recorded_at=T1)]
        clean = _engine((), clean_events, [_fulfillment(T1)], txn=self.CEILING)
        self.assertEqual(clean.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(clean.commencement_events_after_ceiling, 0)
        self.assertEqual(clean.condition_fulfillments_after_ceiling, 0)

    def test_another_targets_cut_records_do_not_inflate_the_count(self) -> None:
        events, fulfillments = self._sources()
        events.append(
            event("e_p2_late", LegalDate.known(KNOWN_DATE), recorded_at=T3, target_id="p2")
        )
        result = _engine((), events, fulfillments, txn=self.CEILING)
        self.assertEqual(result.commencement_events_after_ceiling, 1)
        self.assertEqual(result.condition_fulfillments_after_ceiling, 1)

    def test_storage_backed_door_states_its_limit(self) -> None:
        """A storage-backed engine reports 0, and that is the documented
        limit: storage is the one event authority, its fetch pushes the
        cutoff into SQL (a pinned invariant), so it cannot see the records
        it cut.  The count is exact where the engine holds the event
        context in memory; this test pins the limit rather than leaving it
        to be discovered as a wrong number."""
        storage = SQLiteStorage(":memory:")
        self.addCleanup(storage.close)
        _seed_chain(storage.connection)
        storage.append_provision_version(base())
        storage.append_commencement_event(_known_event(recorded_at=T1))
        storage.append_commencement_event(
            event("e_late", LegalDate.known(KNOWN_DATE), recorded_at=T3)
        )
        result = _engine((), storage=storage, txn=self.CEILING)
        self.assertEqual(result.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(result.known_at_ceiling, self.CEILING)
        self.assertEqual(result.commencement_events_after_ceiling, 0)
        self.assertEqual(result.condition_fulfillments_after_ceiling, 0)


class Step13BaseVersionsFilteredByCeiling(unittest.TestCase):
    """PR #3 review item 2, expert ruling option 1 (filter on the ceiling).

    Every known-at question inside one ``replay_amendments`` call takes
    the call's unified ceiling -- including base-version visibility, which
    is part of it, not an exception to it.  A base version recorded after
    the ceiling is not known in this snapshot, exactly as a late operation
    stays PENDING; the result is as if the base were unknown past the
    ceiling.
    """

    def test_reviewer_example_base_after_ceiling_hidden_control_visible(self) -> None:
        """Reviewer example, literally: a base version recorded
        2024-01-15 with ``recorded_at=2024-01-01`` (T1) and
        ``as_of_transaction=2024-02-01`` (T2) must not appear and must not
        ground the result -- the ceiling is ``min(T1, T2) = T1``.  On the
        old ``as_of_transaction``-only filter the base was known at T2 and
        this test is red.  Control: without the smaller explicit
        ``recorded_at`` the ceiling is ``as_of_transaction`` alone (T2)
        and the same base is visible."""
        late_base = replace(
            base(),
            transaction=TransactionInterval(
                recorded_at=datetime(2024, 1, 15, tzinfo=UTC)
            ),
        )
        capped = replay_amendments(
            base_versions=[late_base], operations=[], provisions=prov(),
            as_of_transaction=T2, recorded_at=T1,
        )
        self.assertNotIn("base-p1", {v.version_id for v in capped.versions})
        provision = capped.provision("p1")
        self.assertIsNotNone(provision)
        self.assertNotEqual(provision.base_version_id, "base-p1")
        self.assertEqual(provision.original_text, "")
        self.assertEqual(
            provision.uncertainty, UncertaintyStatus.MISSING_BASELINE_TEXT
        )
        # Without a provision registry the hidden base leaves no trace.
        bare = replay_amendments(
            base_versions=[late_base], operations=[],
            as_of_transaction=T2, recorded_at=T1,
        )
        self.assertEqual(bare.versions, ())

        control = replay_amendments(
            base_versions=[late_base], operations=[], provisions=prov(),
            as_of_transaction=T2,
        )
        self.assertIn("base-p1", {v.version_id for v in control.versions})
        control_provision = control.provision("p1")
        self.assertIsNotNone(control_provision)
        self.assertEqual(control_provision.base_version_id, "base-p1")
        self.assertEqual(control_provision.original_text, late_base.original_text)
        self.assertEqual(control_provision.uncertainty, UncertaintyStatus.EXACT)


class Step13BaseVersionsAfterCeilingVisibility(unittest.TestCase):
    """The base-version ceiling cut is counted on the target result.

    Reviewer example, literally: a base version recorded 2024-01-15
    with ``recorded_at=2024-01-01`` (T1) and
    ``as_of_transaction=2024-02-01`` (T2).  The ceiling is T1, the base
    is filtered out, and the target's ``CommencementResult`` must say
    so (``base_versions_after_ceiling == 1``) instead of leaving the
    cut invisible.  Control: without the smaller explicit
    ``recorded_at`` the ceiling is T2 alone and the count is 0.
    """

    def _late_base(self):
        return replace(
            base(),
            transaction=TransactionInterval(
                recorded_at=datetime(2024, 1, 15, tzinfo=UTC)
            ),
        )

    def test_reviewer_example_cut_base_counts_one_control_counts_zero(self) -> None:
        from temporal_engine.domain import InstrumentVersion

        late_base = self._late_base()
        # An instrument version at the same late stamp is never counted:
        # it is not attributable to a single target.
        late_instrument = InstrumentVersion(
            version_id="base-inst", instrument_id="inst",
            original_text="synthetic instrument", normalized_text=None,
            legal_interval=late_base.legal_interval,
            transaction=late_base.transaction, source_id="src",
        )
        # Direct door: the count is computed in ``commencement_of``.
        direct_capped = commencement_of(
            "p1", base_versions=[late_base, late_instrument], known_at=T1,
        )
        self.assertEqual(direct_capped.base_versions_after_ceiling, 1)
        self.assertEqual(direct_capped.known_at_ceiling, T1)
        direct_control = commencement_of(
            "p1", base_versions=[late_base, late_instrument], known_at=T2,
        )
        self.assertEqual(direct_control.base_versions_after_ceiling, 0)

        # Replay door, the reviewer example's own parameters.  The T1
        # text operation and T1 known event are only the vehicle that
        # makes replay record a ``p1`` commencement entry.
        capped = replay_amendments(
            base_versions=[late_base, late_instrument],
            operations=[_text(recorded_at=T1)], provisions=prov(),
            as_of_transaction=T2, recorded_at=T1,
            commencements=[_known_event(recorded_at=T1)],
        )
        entry = {c.target_id: c for c in capped.commencement}["p1"]
        self.assertEqual(entry.base_versions_after_ceiling, 1)
        self.assertEqual(entry.known_at_ceiling, T1)

        control = replay_amendments(
            base_versions=[late_base, late_instrument],
            operations=[_text(recorded_at=T1)], provisions=prov(),
            as_of_transaction=T2,
            commencements=[_known_event(recorded_at=T1)],
        )
        control_entry = {c.target_id: c for c in control.commencement}["p1"]
        self.assertEqual(control_entry.base_versions_after_ceiling, 0)
        self.assertEqual(control_entry.known_at_ceiling, T2)

    def test_late_commencement_event_counts_on_same_reviewer_entry(self) -> None:
        """Same reviewer scenario, plus a commencement event recorded
        after the ceiling (T3): both cuts ride the one target entry.

        ``test_item4_cut_event_and_fulfillment_are_counted`` already
        pins ``commencement_events_after_ceiling == 1`` in its own
        scenario; this pins the event count together with the new
        base-version count on the reviewer-example entry."""
        late_base = self._late_base()
        events = [
            _known_event(recorded_at=T1),
            _known_event("e_late", recorded_at=T3),
        ]
        direct = commencement_of(
            "p1", base_versions=[late_base], commencements=events,
            known_at=T1,
        )
        self.assertEqual(direct.base_versions_after_ceiling, 1)
        self.assertEqual(direct.commencement_events_after_ceiling, 1)

        capped = replay_amendments(
            base_versions=[late_base],
            operations=[_text(recorded_at=T1)], provisions=prov(),
            as_of_transaction=T2, recorded_at=T1, commencements=events,
        )
        entry = {c.target_id: c for c in capped.commencement}["p1"]
        self.assertEqual(entry.base_versions_after_ceiling, 1)
        self.assertEqual(entry.commencement_events_after_ceiling, 1)
        self.assertEqual(entry.known_at_ceiling, T1)




class Step13ConflictingCommencementSources(unittest.TestCase):
    """PR #3 review item 1: two independent sources, two doors, one answer.

    Reproduced on the pre-fix code: ``commencement_of`` judged two
    independent commencement events for ``p1`` with different known
    dates (2020-01-15 and 2021-03-01, both recorded at T1) as
    ``CONFLICTING`` with no date value -- the distinct-known-dates
    rule in ``amendments.py`` -- while the query door returned the
    provision as ``EXACT`` with ``conflict_status`` NONE, because
    ``commencement_gate`` picks the latest known date as its safe
    date and ``commencement_uncertainty`` therefore found nothing to
    refuse.  The query path now mirrors the gate's conflict verdict:
    ``UNRESOLVED_AMENDMENT`` + ``CONFLICTING_SOURCES``, never EXACT,
    and ``commencement_of`` itself is unchanged.
    """

    def _events(self):
        return [
            event("e1", LegalDate.known(date(2020, 1, 15)), recorded_at=T1),
            event("e2", LegalDate.known(date(2021, 3, 1)), recorded_at=T1),
        ]

    def test_a_conflicting_sources_agree_on_both_doors(self) -> None:
        events = self._events()
        # Door 1 (the reference gate): CONFLICTING, no date value.
        gate_result = commencement_of("p1", commencements=events, known_at=T2)
        self.assertEqual(gate_result.status, CommencementStatus.CONFLICTING)
        self.assertIsNone(gate_result.commencement_date.value)
        # Door 2 (the query path): never EXACT, conflict visible.
        result = _engine((), events, txn=T2)
        self.assertEqual(result.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(result.conflict_status, ConflictStatus.CONFLICTING_SOURCES)
        self.assertFalse(result.is_exact)
        # The mapper the query door shares with the selector agrees.
        self.assertEqual(
            commencement_uncertainty("p1", (), events, known_at=T2),
            (UncertaintyStatus.UNRESOLVED_AMENDMENT, ConflictStatus.CONFLICTING_SOURCES),
        )
        selection = provision_at(
            [base()], "p1", LEGAL, T2, commencements=events,
        )
        self.assertEqual(selection.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(selection.conflict_status, ConflictStatus.CONFLICTING_SOURCES)

    def test_a_controls_single_and_same_date_events_stay_exact(self) -> None:
        """The refusal is about *disagreeing* dates, not about sources:
        one event, or two events naming the same date, stay EXACT; a
        disagreeing event recorded after the cutoff is not known yet
        and likewise cannot conflict."""
        e1, e2 = self._events()
        same_date = [
            e1,
            event("e_dup", LegalDate.known(date(2020, 1, 15)), recorded_at=T1),
        ]
        for label, evs in (
            ("single", [e1]),
            ("same_date", same_date),
            ("second_after_cutoff", [e1, replace(e2, recorded_at=T3)]),
        ):
            with self.subTest(scenario=label):
                result = _engine((), evs, txn=T2)
                self.assertEqual(result.uncertainty, UncertaintyStatus.EXACT)
                self.assertEqual(result.conflict_status, ConflictStatus.NONE)


class Step13ExactDayBoundaries(unittest.TestCase):
    """PR #3 review item 2: the boundaries are exact to the day.

    The existing tests catch *removing* these checks outright, but
    every fixture sits far from the boundary, so shifting a boundary
    by one day passed them all.  Both checks are now pinned at the
    exact day and at +/- one day, so a one-day shift in either
    direction fails here:

    * Commencement boundary -- ``amendments.py`` in
      ``commencement_of``: ``chosen.value > as_of_legal`` decides
      ``NOT_YET_COMMENCED`` vs ``KNOWN_COMMENCED``.  On the
      commencement date itself the provision HAS commenced
      (the comparison is strict).
    * Validity interval -- ``domain.py`` ``LegalInterval._start_ok``
      (start inclusive: ``as_of >= start``) and ``_end_ok`` (end
      exclusive by default: ``as_of < end``).
    """

    def test_b_commencement_day_itself_has_commenced(self) -> None:
        commenced = date(2023, 1, 1)
        events = [event("e1", LegalDate.known(commenced), recorded_at=T1)]
        cases = (
            (commenced - timedelta(days=1), CommencementStatus.NOT_YET_COMMENCED),
            (commenced, CommencementStatus.KNOWN_COMMENCED),
            (commenced + timedelta(days=1), CommencementStatus.KNOWN_COMMENCED),
        )
        for as_of_legal, expected in cases:
            with self.subTest(as_of_legal=as_of_legal.isoformat()):
                result = commencement_of(
                    "p1", commencements=events, as_of_legal=as_of_legal, known_at=T2,
                )
                self.assertEqual(result.status, expected)
                self.assertEqual(result.commencement_date.value, commenced)

    def test_b_interval_start_inclusive_end_exclusive_to_the_day(self) -> None:
        start = date(2020, 1, 15)
        end = date(2021, 3, 1)
        interval = LegalInterval(
            start=LegalDate.known(start), end=LegalDate.known(end),
        )
        cases = (
            (start - timedelta(days=1), False),
            (start, True),
            (start + timedelta(days=1), True),
            (end - timedelta(days=1), True),
            (end, False),
            (end + timedelta(days=1), False),
        )
        for as_of, expected in cases:
            with self.subTest(as_of=as_of.isoformat()):
                self.assertEqual(interval.contains(as_of), expected)


if __name__ == "__main__":
    unittest.main()
