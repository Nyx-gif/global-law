"""STEP12-D13 Q5: fail-closed condition gate + ConditionFulfillment (synthetic only).

A conditioned commencement event never contributes a known date until a
separate :class:`~temporal_engine.domain.ConditionFulfillment` record proves
the condition fulfilled by the caller's cutoff; the free-text condition alone
never resolves anything.  Seeding follows STEP10: raw parent rows only where
no append API exists (via ``_seed_chain``), and every provision version,
amendment operation and commencement event through the storage append methods.
"""
from __future__ import annotations

import ast
import itertools
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

from temporal_engine.amendments import commencement_of, replay_amendments
from temporal_engine.commencement import (
    CommencementStatus,
    commencement_gate,
    verified_condition_event_ids,
)
from temporal_engine.domain import (
    ConditionFulfillment,
    DateKnowledge,
    DatePrecision,
    LegalDate,
    UncertaintyStatus,
)
from temporal_engine.query import TemporalQueryEngine
from temporal_engine.storage import (
    DanglingEvidenceError,
    SQLiteStorage,
    commencement_events_for,
)
from temporal_engine.temporal import version_at

from step08_scenarios import CONFLICTING, REC, SYN, T1, T2, T3, base, event, op, prov
from test_step10_wiring import _seed_chain

LEGAL = date(2021, 6, 1)
COND_DATE = LegalDate.known(date(2020, 1, 15))


def _cond_event(eid="e_cond", *, recorded_at=T1, d=None, condition="ratification"):
    return event(
        eid,
        d if d is not None else COND_DATE,
        recorded_at=recorded_at,
        condition=condition,
    )


def _plain_event(eid="e_known", *, recorded_at=T1, d=None):
    return event(eid, d if d is not None else COND_DATE, recorded_at=recorded_at)


def _fulfillment(
    fid="f1",
    *,
    event_id="e_cond",
    fulfilled_at=None,
    evidence_id="ev",
    recorded_at=T2,
):
    return ConditionFulfillment(
        fulfillment_id=fid,
        condition_event_id=event_id,
        fulfilled_at=(
            fulfilled_at
            if fulfilled_at is not None
            else LegalDate.known(date(2020, 3, 1))
        ),
        evidence_id=evidence_id,
        source_amendment_id="amd",
        recorded_at=recorded_at,
    )


def _operation():
    return op("text", date(2021, 1, 1), SYN + " v1", old_text="original", recorded_at=T1)


def _seeded_storage(events=(), fulfillments=()):
    storage = SQLiteStorage(":memory:")
    _seed_chain(storage.connection)
    version = base()
    operation = _operation()
    storage.append_provision_version(version)
    storage.append_amendment_operation(operation)
    for item in events:
        storage.append_commencement_event(item)
    for item in fulfillments:
        storage.append_condition_fulfillment(item)
    return storage, version, operation


def _engine_uncertainty(version, operation, *, events=(), fulfillments=(), storage=None):
    if storage is not None:
        engine = TemporalQueryEngine(
            versions=[version], operations=[operation], storage=storage
        )
    else:
        engine = TemporalQueryEngine(
            versions=[version],
            operations=[operation],
            commencements=events,
            fulfillments=fulfillments,
        )
    return engine.retrieve_provision_as_of("p1", LEGAL, T2).uncertainty


def _selector_uncertainty(version, operation, *, events=(), fulfillments=()):
    return version_at(
        [version],
        LEGAL,
        T2,
        identifier="p1",
        operations=[operation],
        commencements=events,
        fulfillments=fulfillments,
    ).uncertainty


def _replay(version, operation, *, events=(), fulfillments=(), storage=None):
    kwargs = dict(
        base_versions=[version],
        operations=[operation],
        provisions=prov(),
        recorded_at=REC,
    )
    if storage is not None:
        kwargs["storage"] = storage
    else:
        kwargs["commencements"] = events
    kwargs["fulfillments"] = fulfillments
    return replay_amendments(**kwargs)


def _replay_application(result, operation_id="text"):
    return {a.operation_id: a for a in result.applications}[operation_id]


class ConditionGateFailClosed(unittest.TestCase):
    def test_conditioned_known_date_gate_is_conditional(self) -> None:
        ev = _cond_event()
        self.assertEqual(
            commencement_gate("p1", [], [ev]),
            (CommencementStatus.CONDITIONAL, None, None),
        )
        # Free text never grants verification, even text saying "fulfilled".
        ev_text = _cond_event("e_text", condition="fulfilled")
        self.assertEqual(
            commencement_gate("p1", [], [ev_text]),
            (CommencementStatus.CONDITIONAL, None, None),
        )

    def test_conditioned_known_date_engine_and_selector_are_unresolved(self) -> None:
        ev = _cond_event()
        version, operation = base(), _operation()
        engine_uncertainty = _engine_uncertainty(version, operation, events=[ev])
        selector_uncertainty = _selector_uncertainty(version, operation, events=[ev])
        self.assertEqual(engine_uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(selector_uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertNotEqual(engine_uncertainty, UncertaintyStatus.EXACT)
        self.assertNotEqual(selector_uncertainty, UncertaintyStatus.EXACT)

    def test_conditioned_known_date_replay_is_unresolved(self) -> None:
        ev = _cond_event()
        result = _replay(base(), _operation(), events=[ev])
        app = _replay_application(result)
        self.assertEqual(app.status.value, "UNRESOLVED")
        self.assertNotEqual(app.status.value, "APPLIED")

    def test_conditioned_undated_event_reads_conditional_with_both_causes(self) -> None:
        ev = _cond_event(recorded_at=None)
        gate = commencement_gate("p1", [], [ev])
        self.assertEqual(gate, (CommencementStatus.CONDITIONAL, None, None))
        comm = commencement_of("p1", commencements=[ev])
        self.assertEqual(comm.status, CommencementStatus.CONDITIONAL)
        self.assertEqual(
            comm.missing_causes, ("CONDITION_UNRESOLVED", "EVENT_UNKNOWN")
        )
        self.assertEqual(comm.condition, "ratification")

    def test_conditioned_plus_known_is_mixed_with_condition_cause(self) -> None:
        ev_cond = _cond_event("e_cond")
        ev_known = _plain_event("e_known")
        events = [ev_cond, ev_known]
        self.assertEqual(
            commencement_gate("p1", [], events),
            (CommencementStatus.CONDITIONAL, None, None),
        )
        comm = commencement_of("p1", commencements=events)
        self.assertEqual(
            comm.status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT
        )
        self.assertEqual(comm.commencement_date, COND_DATE)
        # STEP12 C1: the known date stays in commencement_date; the
        # unresolved conditioned event's appointed date is separate.
        self.assertEqual(comm.provisional_date, date(2020, 1, 15))
        self.assertEqual(comm.missing_causes, ("CONDITION_UNRESOLVED",))

    def test_conditioned_plus_conflicting_stays_conflicting_with_cause(self) -> None:
        # A separate conflicting event beside a conditioned known-date event.
        ev_conf = event("e_conf", CONFLICTING, recorded_at=T1)
        events = [_cond_event("e_cond"), ev_conf]
        gate = commencement_gate("p1", [], events)
        self.assertEqual(gate[0], CommencementStatus.CONFLICTING)
        self.assertIsNone(gate[1])
        comm = commencement_of("p1", commencements=events)
        self.assertEqual(comm.status, CommencementStatus.CONFLICTING)
        self.assertIn("CONDITION_UNRESOLVED", comm.missing_causes)

        # The conditioned event's own conflicting date: not masked by the condition.
        ev_cc = _cond_event("e_cond_conf", d=CONFLICTING)
        gate_cc = commencement_gate("p1", [], [ev_cc])
        self.assertEqual(gate_cc[0], CommencementStatus.CONFLICTING)
        comm_cc = commencement_of("p1", commencements=[ev_cc])
        self.assertEqual(comm_cc.status, CommencementStatus.CONFLICTING)
        self.assertIn("CONDITION_UNRESOLVED", comm_cc.missing_causes)

    def test_conditioned_order_is_independent(self) -> None:
        ev_a = _cond_event("e_a", condition="ratification")
        ev_b = _cond_event(
            "e_b", d=LegalDate.known(date(2020, 2, 1)), condition="publication"
        )
        for perm in itertools.permutations([ev_a, ev_b]):
            gate = commencement_gate("p1", [], list(perm))
            self.assertEqual(
                gate,
                (CommencementStatus.CONDITIONAL, None, None),
                [e.event_id for e in perm],
            )
            comm = commencement_of("p1", commencements=list(perm))
            self.assertEqual(
                comm.status, CommencementStatus.CONDITIONAL, [e.event_id for e in perm]
            )

        # Conditioned known-date event beside an *unconditioned* undated event:
        # exercises the _consider(None) rank fix in both orders.
        ev_undated = _plain_event(
            "e_undated", recorded_at=None, d=LegalDate.known(date(2021, 1, 1))
        )
        for perm in itertools.permutations([ev_a, ev_undated]):
            gate = commencement_gate("p1", [], list(perm))
            self.assertEqual(
                gate,
                (CommencementStatus.CONDITIONAL, None, None),
                [e.event_id for e in perm],
            )

    def test_conditioned_event_after_cutoff_is_excluded(self) -> None:
        ev = _cond_event(recorded_at=T3)
        gate = commencement_gate("p1", [], [ev], known_at=T2)
        self.assertEqual(gate, (None, None, None))
        self.assertNotEqual(gate[0], CommencementStatus.CONDITIONAL)
        comm = commencement_of("p1", commencements=[ev], known_at=T2)
        self.assertNotIn("CONDITION_UNRESOLVED", comm.missing_causes)
        self.assertNotEqual(comm.status, CommencementStatus.CONDITIONAL)


class ConditionFulfillmentResolution(unittest.TestCase):
    def test_fulfillment_inside_cutoff_resolves_to_provisional_date(self) -> None:
        ev = _cond_event()
        ful = _fulfillment(
            fulfilled_at=LegalDate.known(date(2020, 3, 1)), recorded_at=T2
        )
        gate = commencement_gate("p1", [], [ev], known_at=T3, fulfillments=[ful])
        self.assertEqual(gate[0], CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(gate[1], COND_DATE)
        self.assertEqual(gate[1].value, date(2020, 1, 15))
        comm = commencement_of(
            "p1", commencements=[ev], known_at=T3, fulfillments=[ful]
        )
        self.assertEqual(comm.status, CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(comm.commencement_date, COND_DATE)
        # STEP12 C1: a verified event's date is known, not provisional.
        self.assertIsNone(comm.provisional_date)
        self.assertEqual(comm.missing_causes, ())
        self.assertEqual(comm.condition, "ratification")

    def test_fulfillment_at_cutoff_is_inclusive(self) -> None:
        ev = _cond_event()
        ful = _fulfillment(recorded_at=T2)
        gate = commencement_gate("p1", [], [ev], known_at=T2, fulfillments=[ful])
        self.assertEqual(gate[0], CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(gate[1], COND_DATE)

    def test_fulfillment_after_cutoff_does_not_resolve(self) -> None:
        ev = _cond_event()
        ful = _fulfillment(recorded_at=T3)
        gate = commencement_gate("p1", [], [ev], known_at=T2, fulfillments=[ful])
        self.assertEqual(gate, (CommencementStatus.CONDITIONAL, None, None))
        comm = commencement_of(
            "p1", commencements=[ev], known_at=T2, fulfillments=[ful]
        )
        self.assertEqual(comm.status, CommencementStatus.CONDITIONAL)
        self.assertIn("CONDITION_UNRESOLVED", comm.missing_causes)

    def test_fulfillment_with_unknown_recorded_time_does_not_resolve(self) -> None:
        ev = _cond_event()
        ful = _fulfillment(recorded_at=None)
        self.assertEqual(
            commencement_gate("p1", [], [ev], fulfillments=[ful]),
            (CommencementStatus.CONDITIONAL, None, None),
        )
        self.assertEqual(
            commencement_gate("p1", [], [ev], known_at=T2, fulfillments=[ful])[0],
            CommencementStatus.CONDITIONAL,
        )

    def test_fulfillment_without_evidence_does_not_resolve(self) -> None:
        ev = _cond_event()
        ful = _fulfillment(evidence_id="", recorded_at=T1)
        self.assertEqual(
            commencement_gate("p1", [], [ev], known_at=T2, fulfillments=[ful]),
            (CommencementStatus.CONDITIONAL, None, None),
        )
        storage, _version, _operation_obj = _seeded_storage([ev])
        self.addCleanup(storage.close)
        with self.assertRaises(ValueError):
            storage.append_condition_fulfillment(ful)

    def test_fulfillment_with_unknown_fulfilled_at_does_not_resolve(self) -> None:
        ev = _cond_event()
        ful_unknown = _fulfillment(
            "f_unknown", fulfilled_at=LegalDate.unknown(), recorded_at=T1
        )
        ful_conditional = _fulfillment(
            "f_conditional",
            fulfilled_at=LegalDate(
                value=None,
                precision=DatePrecision.UNKNOWN,
                knowledge=DateKnowledge.CONDITIONAL,
                uncertainty="maybe",
            ),
            recorded_at=T1,
        )
        for ful in (ful_unknown, ful_conditional):
            self.assertEqual(
                commencement_gate("p1", [], [ev], known_at=T2, fulfillments=[ful]),
                (CommencementStatus.CONDITIONAL, None, None),
                ful.fulfillment_id,
            )

    def test_fulfillment_for_unconditioned_event_is_ignored(self) -> None:
        ev = _plain_event("e_plain")
        ful = _fulfillment(event_id="e_plain", recorded_at=T1)
        self.assertEqual(
            verified_condition_event_ids([ev], [ful], T2), frozenset()
        )
        gate_with = commencement_gate("p1", [], [ev], known_at=T2, fulfillments=[ful])
        gate_without = commencement_gate("p1", [], [ev], known_at=T2)
        self.assertEqual(gate_with, gate_without)
        self.assertEqual(gate_with[0], CommencementStatus.KNOWN_COMMENCED)
        comm = commencement_of(
            "p1", commencements=[ev], known_at=T2, fulfillments=[ful]
        )
        self.assertEqual(comm.status, CommencementStatus.KNOWN_COMMENCED)

    def test_any_valid_fulfillment_resolves_regardless_of_date_disagreement(self) -> None:
        ev = _cond_event()
        ful_a = _fulfillment(
            "f_a", fulfilled_at=LegalDate.known(date(2020, 2, 1)), recorded_at=T1
        )
        ful_b = _fulfillment(
            "f_b", fulfilled_at=LegalDate.known(date(2020, 5, 1)), recorded_at=T1
        )
        gate = commencement_gate(
            "p1", [], [ev], known_at=T2, fulfillments=[ful_a, ful_b]
        )
        self.assertEqual(gate[0], CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(gate[1], COND_DATE)
        comm = commencement_of(
            "p1", commencements=[ev], known_at=T2, fulfillments=[ful_a, ful_b]
        )
        self.assertEqual(comm.status, CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(comm.commencement_date, COND_DATE)
        # STEP12 C1: verified again — provisional_date stays None.
        self.assertIsNone(comm.provisional_date)


class ConditionFulfillmentStorage(unittest.TestCase):
    def test_storage_roundtrip_and_recorded_at_cutoff(self) -> None:
        ev = _cond_event()
        storage, _version, _operation_obj = _seeded_storage([ev])
        self.addCleanup(storage.close)
        f_inside = _fulfillment(
            "f_inside",
            fulfilled_at=LegalDate.known(date(2020, 2, 1)),
            recorded_at=T1,
        )
        f_after = _fulfillment(
            "f_after",
            fulfilled_at=LegalDate.known(date(2020, 3, 1)),
            recorded_at=T3,
        )
        f_undated = _fulfillment(
            "f_undated",
            fulfilled_at=LegalDate.known(date(2020, 4, 1)),
            recorded_at=None,
        )
        for record in (f_inside, f_after, f_undated):
            storage.append_condition_fulfillment(record)

        opened = storage.list_condition_fulfillments()
        self.assertEqual(len(opened), 3)
        self.assertEqual(set(opened), {f_inside, f_after, f_undated})
        # Deterministic SQL order: (condition_event_id, recorded_at,
        # fulfillment_id); undated (NULL recorded_at) sorts first in SQLite.
        self.assertEqual(
            tuple(r.fulfillment_id for r in opened),
            ("f_undated", "f_inside", "f_after"),
        )
        by_id = {r.fulfillment_id: r for r in opened}
        self.assertEqual(by_id["f_inside"], f_inside)
        self.assertEqual(by_id["f_after"], f_after)
        self.assertEqual(by_id["f_undated"], f_undated)
        self.assertEqual(by_id["f_inside"].fulfilled_at, f_inside.fulfilled_at)
        self.assertEqual(by_id["f_inside"].recorded_at, T1)

        cutoff = storage.list_condition_fulfillments(known_at=T2)
        self.assertEqual(cutoff, (f_inside,))

        storage.connection.executescript(storage.rollback_sql())
        remaining = storage.connection.execute(
            "SELECT name FROM sqlite_master WHERE name LIKE '%condition_fulfill%'"
        ).fetchall()
        self.assertEqual(remaining, [])

    def test_old_database_opens_and_gains_condition_table(self) -> None:
        ev = _cond_event()
        ful = _fulfillment(recorded_at=T1)
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "old.db")
            storage = SQLiteStorage(path)
            _seed_chain(storage.connection)
            storage.append_commencement_event(ev)
            storage.close()

            raw = sqlite3.connect(path)
            raw.execute("DROP TABLE condition_fulfillments")
            raw.commit()
            raw.close()

            reopened = SQLiteStorage(path)
            objects = {
                (row[0], row[1])
                for row in reopened.connection.execute(
                    "SELECT type, name FROM sqlite_master "
                    "WHERE name LIKE '%condition_fulfill%'"
                ).fetchall()
            }
            self.assertIn(
                ("table", "condition_fulfillments"), objects
            )
            self.assertIn(
                ("index", "idx_condition_fulfillments_event_recorded"), objects
            )
            self.assertIn(
                ("trigger", "condition_fulfillments_append_only_update"), objects
            )
            self.assertIn(
                ("trigger", "condition_fulfillments_append_only_delete"), objects
            )
            self.assertEqual(
                [e.event_id for e in commencement_events_for(reopened)], ["e_cond"]
            )
            reopened.append_condition_fulfillment(ful)
            self.assertEqual(reopened.list_condition_fulfillments(), (ful,))
            reopened.close()

            second = SQLiteStorage(path)
            self.assertEqual(second.list_condition_fulfillments(), (ful,))
            self.assertEqual(
                [e.event_id for e in commencement_events_for(second)], ["e_cond"]
            )
            second.close()


class ConditionFulfillmentWiring(unittest.TestCase):
    def test_two_authority_and_none_guards(self) -> None:
        ev = _cond_event()
        ful = _fulfillment(recorded_at=T1)
        storage, version, operation = _seeded_storage([ev])
        self.addCleanup(storage.close)

        with self.assertRaises(ValueError) as cm:
            TemporalQueryEngine(
                versions=[version], storage=storage, fulfillments=[ful]
            )
        message = str(cm.exception)
        self.assertIn("storage", message)
        self.assertIn("fulfillments", message)

        with self.assertRaises(ValueError) as cm:
            _replay(version, operation, storage=storage, fulfillments=[ful])
        message = str(cm.exception)
        self.assertIn("storage", message)
        self.assertIn("fulfillments", message)

        with self.assertRaises(ValueError) as cm:
            TemporalQueryEngine(versions=[version], fulfillments=None)
        message = str(cm.exception)
        self.assertIn("None", message)
        self.assertIn("fulfillments", message)
        self.assertIn("fulfillments=()", message)

        with self.assertRaises(ValueError) as cm:
            replay_amendments(
                base_versions=[version],
                operations=[operation],
                provisions=prov(),
                recorded_at=REC,
                fulfillments=None,
            )
        message = str(cm.exception)
        self.assertIn("None", message)
        self.assertIn("fulfillments", message)
        self.assertIn("fulfillments=()", message)

    def test_storage_and_memory_agree_at_both_doors(self) -> None:
        ev = _cond_event()
        ful = _fulfillment(
            fulfilled_at=LegalDate.known(date(2020, 3, 1)), recorded_at=T1
        )
        storage, version, operation = _seeded_storage([ev], [ful])
        self.addCleanup(storage.close)

        engine_storage = TemporalQueryEngine(
            versions=[version], operations=[operation], storage=storage
        ).retrieve_provision_as_of("p1", LEGAL, T2)
        engine_memory = TemporalQueryEngine(
            versions=[version],
            operations=[operation],
            commencements=[ev],
            fulfillments=[ful],
        ).retrieve_provision_as_of("p1", LEGAL, T2)
        self.assertEqual(engine_storage, engine_memory)
        self.assertEqual(
            engine_storage.uncertainty, UncertaintyStatus.EXACT
        )

        replay_storage = _replay(version, operation, storage=storage)
        replay_memory = _replay(
            version, operation, events=[ev], fulfillments=[ful]
        )
        app_storage = _replay_application(replay_storage)
        app_memory = _replay_application(replay_memory)
        self.assertEqual(app_storage.status, app_memory.status)
        self.assertEqual(app_storage.status.value, "APPLIED")
        self.assertEqual(app_storage.new_text, app_memory.new_text)
        self.assertEqual(replay_storage.uncertainty, replay_memory.uncertainty)
        self.assertEqual(
            [p.original_text for p in replay_storage.provisions],
            [p.original_text for p in replay_memory.provisions],
        )


class ProvisionalDateSeparation(unittest.TestCase):
    """STEP12 C1: the provisional date is a separate plain-date field."""

    def test_unverified_conditioned_only_splits_provisional_from_known_date(self) -> None:
        comm = commencement_of("p1", commencements=[_cond_event()])
        self.assertEqual(comm.status, CommencementStatus.CONDITIONAL)
        self.assertIsNone(comm.commencement_date)
        self.assertEqual(comm.provisional_date, date(2020, 1, 15))
        # A plain calendar date, structurally not a LegalDate: no
        # knowledge/precision payload a temporal calculation could claim.
        self.assertIs(type(comm.provisional_date), date)
        self.assertNotIsInstance(comm.provisional_date, LegalDate)
        self.assertIn("CONDITION_UNRESOLVED", comm.missing_causes)
        self.assertEqual(comm.condition, "ratification")

    def test_no_temporal_calculation_reads_provisional_date(self) -> None:
        # The provisional date is present for display, yet every temporal
        # door still fails closed: the gate returns no date, and neither
        # the engine/selector nor replay manufactures EXACT/APPLIED.
        ev = _cond_event()
        comm = commencement_of("p1", commencements=[ev])
        self.assertEqual(comm.provisional_date, date(2020, 1, 15))
        self.assertEqual(
            commencement_gate("p1", [], [ev]),
            (CommencementStatus.CONDITIONAL, None, None),
        )
        version, operation = base(), _operation()
        self.assertEqual(
            _engine_uncertainty(version, operation, events=[ev]),
            UncertaintyStatus.UNRESOLVED_AMENDMENT,
        )
        self.assertEqual(
            _selector_uncertainty(version, operation, events=[ev]),
            UncertaintyStatus.UNRESOLVED_AMENDMENT,
        )
        app = _replay_application(_replay(version, operation, events=[ev]))
        self.assertEqual(app.status.value, "UNRESOLVED")
        # Contrast: once verified, the date every calculation consumes is
        # a LegalDate from the known path — never the provisional date.
        ful = _fulfillment(recorded_at=T1)
        gate = commencement_gate("p1", [], [ev], known_at=T2, fulfillments=[ful])
        self.assertIsInstance(gate[1], LegalDate)
        self.assertEqual(gate[1], COND_DATE)

    def test_mixed_known_and_conditioned_carry_distinct_dates(self) -> None:
        ev_cond = _cond_event("e_cond")
        ev_known = _plain_event(
            "e_known", d=LegalDate.known(date(2021, 6, 1))
        )
        comm = commencement_of("p1", commencements=[ev_cond, ev_known])
        self.assertEqual(
            comm.status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT
        )
        self.assertEqual(
            comm.commencement_date, LegalDate.known(date(2021, 6, 1))
        )
        self.assertEqual(comm.provisional_date, date(2020, 1, 15))
        self.assertEqual(comm.missing_causes, ("CONDITION_UNRESOLVED",))

    def test_multiple_unverified_conditioned_pick_earliest_provisional(self) -> None:
        ev_a = _cond_event(
            "e_a", d=LegalDate.known(date(2020, 2, 1)), condition="ratification"
        )
        ev_b = _cond_event(
            "e_b", d=LegalDate.known(date(2020, 1, 15)), condition="publication"
        )
        # Earliest provisional wins (the known_dates rule), either order.
        for perm in itertools.permutations([ev_a, ev_b]):
            comm = commencement_of("p1", commencements=list(perm))
            self.assertEqual(
                comm.status, CommencementStatus.CONDITIONAL, [e.event_id for e in perm]
            )
            self.assertIsNone(comm.commencement_date)
            self.assertEqual(
                comm.provisional_date,
                date(2020, 1, 15),
                [e.event_id for e in perm],
            )

    def test_unrepresentable_provisional_is_none_with_cause_visible(self) -> None:
        # MONTH precision is not a single calendar date: no provisional
        # date is synthesised, and the unresolved cause stays visible.
        month_event = _cond_event(
            d=LegalDate(
                value=date(2020, 3, 15),
                precision=DatePrecision.MONTH,
                knowledge=DateKnowledge.KNOWN,
            )
        )
        comm = commencement_of("p1", commencements=[month_event])
        self.assertEqual(comm.status, CommencementStatus.CONDITIONAL)
        self.assertIsNone(comm.commencement_date)
        self.assertIsNone(comm.provisional_date)
        self.assertIn("CONDITION_UNRESOLVED", comm.missing_causes)
        self.assertEqual(comm.condition, "ratification")

        # An event with unknown recorded time is excluded from every date
        # contribution, provisional included; both causes remain visible.
        undated = _cond_event(recorded_at=None)
        comm_undated = commencement_of("p1", commencements=[undated])
        self.assertEqual(comm_undated.status, CommencementStatus.CONDITIONAL)
        self.assertIsNone(comm_undated.commencement_date)
        self.assertIsNone(comm_undated.provisional_date)
        self.assertEqual(
            comm_undated.missing_causes,
            ("CONDITION_UNRESOLVED", "EVENT_UNKNOWN"),
        )

    def test_ast_only_provisional_date_read_in_src_is_amendments_dedup_key(self) -> None:
        # Instinct (A): mypy is NOT configured in this repo (no
        # [tool.mypy] in temporal-engine/pyproject.toml) and a run over
        # amendments.py reports 84 pre-existing errors, so there is no
        # type guarantee to claim here.  This AST scan of src/ is the
        # actual guarantee until/unless mypy is adopted scoped: the
        # only '.provisional_date' Attribute read in src/ is the dedup
        # identity key in amendments.py — no read in any other file,
        # no assignment target, and no read feeding a temporal
        # calculation (the sole read sits in a dict-comprehension key,
        # i.e. identity/dedup, not a date computation).
        # Limit (Instinct follow-up, same wording discipline as the F6
        # audit): this scan covers direct attribute reads and literal
        # names only; a computed getattr(..., "provisional" + "_date")
        # would not be caught — declared, not hidden.
        src_dir = Path(__file__).resolve().parents[1] / "src" / "temporal_engine"
        files = sorted(src_dir.glob("*.py"))
        self.assertTrue(files, f"no source files found under {src_dir}")
        self.assertIn("amendments.py", {p.name for p in files})

        loads = []  # (filename, node): .provisional_date Attribute in Load ctx
        stores = []  # .provisional_date Attribute in Store/Del ctx
        dedup_key_node_ids: set[int] = set()
        for path in files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            if path.name == "amendments.py":
                for node in ast.walk(tree):
                    if isinstance(node, ast.DictComp):
                        for sub in ast.walk(node.key):
                            dedup_key_node_ids.add(id(sub))
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and node.attr == "provisional_date":
                    if isinstance(node.ctx, ast.Load):
                        loads.append((path.name, node))
                    else:
                        stores.append((path.name, node))

        self.assertEqual(
            stores,
            [],
            "'.provisional_date' must never be an assignment/deletion target in src/",
        )
        self.assertEqual(
            [name for name, _ in loads],
            ["amendments.py"],
            "the only '.provisional_date' read in src/ must be in amendments.py",
        )
        self.assertEqual(
            len(loads),
            1,
            "expected exactly one '.provisional_date' read in src/ (the amendments dedup key)",
        )
        _name, only = loads[0]
        self.assertIn(
            id(only),
            dedup_key_node_ids,
            "the sole '.provisional_date' read must be inside the amendments.py dedup dict-comprehension key",
        )


class ConditionFulfillmentAppendOnly(unittest.TestCase):
    """STEP12 C2: fulfillments are append-only with a classified source.

    ``evidence_id`` is not free text: it is a classified pointer whose
    evidence row carries the document reference and page/article
    location (``evidence.source_reference`` /
    ``evidence.page_or_article_location``).  A correction is a new
    record; the old record is never edited or deleted.
    """

    def test_update_and_delete_on_fulfillments_raise_integrity_error(self) -> None:
        ev = _cond_event()
        ful = _fulfillment(recorded_at=T1)
        storage, _version, _operation_obj = _seeded_storage([ev], [ful])
        self.addCleanup(storage.close)

        with self.assertRaises(sqlite3.IntegrityError):
            storage.connection.execute(
                "UPDATE condition_fulfillments SET fulfilled_at_json = '{}' "
                "WHERE fulfillment_id = ?",
                (ful.fulfillment_id,),
            )
        storage.connection.rollback()
        with self.assertRaises(sqlite3.IntegrityError):
            storage.connection.execute(
                "DELETE FROM condition_fulfillments WHERE fulfillment_id = ?",
                (ful.fulfillment_id,),
            )
        storage.connection.rollback()
        self.assertEqual(storage.list_condition_fulfillments(), (ful,))

    def test_second_fulfillment_for_same_event_appends_and_keeps_first(self) -> None:
        ev = _cond_event()
        f_first = _fulfillment(
            "f_first",
            fulfilled_at=LegalDate.known(date(2020, 2, 1)),
            recorded_at=T1,
        )
        f_correction = _fulfillment(
            "f_correction",
            fulfilled_at=LegalDate.known(date(2020, 5, 1)),
            recorded_at=T2,
        )
        storage, _version, _operation_obj = _seeded_storage([ev], [f_first])
        self.addCleanup(storage.close)
        storage.append_condition_fulfillment(f_correction)

        opened = storage.list_condition_fulfillments()
        self.assertEqual(len(opened), 2)
        self.assertEqual(set(opened), {f_first, f_correction})
        row_count = storage.connection.execute(
            "SELECT COUNT(*) FROM condition_fulfillments "
            "WHERE condition_event_id = 'e_cond'"
        ).fetchone()[0]
        self.assertEqual(row_count, 2)

    def test_fulfillment_with_missing_evidence_row_raises_dangling_evidence_error(self) -> None:
        # evidence_id must name an existing evidence row (the classified
        # document + page/article reference); a dangling id is rejected
        # by the evidence FK instead of resolving on free text.
        ev = _cond_event()
        storage, _version, _operation_obj = _seeded_storage([ev])
        self.addCleanup(storage.close)
        dangling = _fulfillment("f_dangling", evidence_id="ev_missing", recorded_at=T1)
        with self.assertRaises(DanglingEvidenceError) as cm:
            storage.append_condition_fulfillment(dangling)
        self.assertNotIsInstance(cm.exception, sqlite3.IntegrityError)
        message = str(cm.exception)
        self.assertIn(dangling.fulfillment_id, message)
        self.assertIn(dangling.evidence_id, message)
        self.assertEqual(storage.list_condition_fulfillments(), ())

        valid = _fulfillment("f_valid", evidence_id="ev", recorded_at=T1)
        storage.append_condition_fulfillment(valid)
        self.assertEqual(storage.list_condition_fulfillments(), (valid,))

    def test_accepted_asymmetry_dangling_evidence_memory_gate_verifies_but_storage_fk_rejects_because_gate_has_no_registry(self) -> None:
        # STEP12-COND-MED-01, accepted residual (Instinct (B), second
        # branch): the asymmetry is deliberate, not an oversight.  The
        # memory gate is a pure function with no evidence registry by
        # design, so it cannot look evidence up; existence is enforced
        # at the only door owning a registry — storage, via FK.  An
        # in-memory caller is therefore responsible for the integrity
        # of its own evidence ids.  This test pins that split: the
        # SAME dangling-evidence record verifies in memory and is
        # rejected by real SQLite storage.
        ev = _cond_event()
        # "ev_not_in_any_registry" exists in no registry: the seeded
        # storage below holds only the "ev" evidence row (via
        # _seed_chain), and the memory path has no registry at all.
        dangling = _fulfillment(
            "f_dangling_asymmetry",
            evidence_id="ev_not_in_any_registry",
            recorded_at=T1,
        )
        gate = commencement_gate("p1", [], [ev], known_at=T2, fulfillments=[dangling])
        self.assertEqual(gate[0], CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(gate[1], COND_DATE)
        comm = commencement_of(
            "p1", commencements=[ev], known_at=T2, fulfillments=[dangling]
        )
        self.assertEqual(comm.status, CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(comm.commencement_date, COND_DATE)
        self.assertEqual(
            verified_condition_event_ids([ev], [dangling], T2),
            frozenset({"e_cond"}),
        )

        storage, _version, _operation_obj = _seeded_storage([ev])
        self.addCleanup(storage.close)
        with self.assertRaises(DanglingEvidenceError) as cm:
            storage.append_condition_fulfillment(dangling)
        message = str(cm.exception)
        self.assertIn(dangling.fulfillment_id, message)
        self.assertIn(dangling.evidence_id, message)
        self.assertEqual(storage.list_condition_fulfillments(), ())


if __name__ == "__main__":
    unittest.main()
