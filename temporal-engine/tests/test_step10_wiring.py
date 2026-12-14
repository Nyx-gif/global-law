"""STEP10-D11 Q5: commencement-storage wiring (synthetic only).

Pins the two-authority guard at the engine and replay doors, the single
accepted authority forms, the pre-existing ``None`` guard, order and
open-vs-cutoff fetch equivalence, SQL pushdown without semantic filters,
the (a)/(b) undated pair at all three doors, the storage-memory match,
and the known-only mutant that fails the (a) assertions.  Seeding follows
STEP09: raw parent rows only where no append API exists (jurisdictions,
sources, evidence, plus the instrument/amendment parents the foreign
keys require), and every provision version, amendment operation and
commencement event through the storage append methods.
"""
from __future__ import annotations

import itertools
import sqlite3
from dataclasses import replace
import unittest
from datetime import date

from temporal_engine.amendments import commencement_of, replay_amendments
from temporal_engine.commencement import CommencementStatus, commencement_gate
from temporal_engine.domain import LegalDate, UncertaintyStatus
from temporal_engine.query import TemporalQueryEngine
from temporal_engine.storage import SQLiteStorage, commencement_events_for
from temporal_engine.temporal import version_at

from step08_scenarios import REC, SYN, T1, T2, T3, base, event, op, prov

LEGAL = date(2021, 6, 1)
CUTOFFS = (None, T1, T2, T3, REC)


def _seed_chain(connection: sqlite3.Connection) -> None:
    connection.execute(
        "INSERT INTO jurisdictions(jurisdiction_id, name, level) VALUES ('jur1', 'Synthetic', 'COUNTRY')"
    )
    connection.execute(
        "INSERT INTO sources(source_id, source_name, source_owner, source_url_or_location, source_type, jurisdiction_id, license_or_rights_status, verification_status) "
        "VALUES ('src', 'Synthetic', 'Synthetic', 'synthetic', 'SYNTHETIC', 'jur1', 'RIGHTS_UNKNOWN', 'UNVERIFIED')"
    )
    connection.execute(
        "INSERT INTO evidence(evidence_id, source_id, source_reference, original_source_reference, document_hash, acquisition_timestamp, evidence_verification_status, human_review_status) "
        "VALUES ('ev', 'src', 'synthetic', 'synthetic', '0000000000000000000000000000000000000000000000000000000000000000', '2024-01-01T00:00:00+00:00', 'VERIFIED', 'REVIEWED')"
    )
    connection.execute(
        "INSERT INTO amendment_instruments(amendment_id, jurisdiction_id, title, source_id, amendment_type) "
        "VALUES ('amd', 'jur1', 'Synthetic amendment', 'src', 'AMENDMENT')"
    )
    connection.execute(
        "INSERT INTO legal_instruments(instrument_id, jurisdiction_id, instrument_type, title, language) "
        "VALUES ('inst', 'jur1', 'STATUTE', 'Synthetic instrument', 'en')"
    )
    connection.execute(
        "INSERT INTO legal_provisions(provision_id, instrument_id, provision_label, provision_number, provision_type) "
        "VALUES ('p1', 'inst', 'Art1', '1', 'ARTICLE')"
    )
    connection.commit()


def _event(eid, *, recorded_at, d=None):
    return event(
        eid,
        d or LegalDate.known(date(2020, 1, 15)),
        recorded_at=recorded_at,
    )


def _operation():
    return op("text", date(2021, 1, 1), SYN + " v1", old_text="original", recorded_at=T1)


def _pair_events():
    known = _event("e_known", recorded_at=T1)
    undated = _event("e_undated", recorded_at=None, d=LegalDate.known(date(2021, 1, 1)))
    return known, undated


def _seeded_storage(events):
    storage = SQLiteStorage(":memory:")
    _seed_chain(storage.connection)
    version = base()
    operation = _operation()
    storage.append_provision_version(version)
    storage.append_amendment_operation(operation)
    for item in events:
        storage.append_commencement_event(item)
    return storage, version, operation


def _engine_uncertainty(version, operation, events):
    return TemporalQueryEngine(
        versions=[version], operations=[operation], commencements=events
    ).retrieve_provision_as_of("p1", LEGAL, T2).uncertainty


def _selector_uncertainty(version, operation, events):
    return version_at(
        [version], LEGAL, T2, identifier="p1", operations=[operation], commencements=events
    ).uncertainty


def _replay_application_status(version, operation, *, events=(), storage=None):
    kwargs = dict(
        base_versions=[version], operations=[operation], provisions=prov(), recorded_at=REC
    )
    if storage is not None:
        kwargs["storage"] = storage
    else:
        kwargs["commencements"] = events
    result = replay_amendments(**kwargs)
    apps = {a.operation_id: a.status.value for a in result.applications}
    return apps["text"]


class Step10WiringTests(unittest.TestCase):
    def test_engine_rejects_storage_and_commencements_together(self) -> None:
        known, _undated = _pair_events()
        storage, version, _operation_obj = _seeded_storage([known])
        self.addCleanup(storage.close)
        with self.assertRaises(ValueError) as cm:
            TemporalQueryEngine(versions=[version], commencements=[known], storage=storage)
        message = str(cm.exception)
        self.assertIn("storage", message)
        self.assertIn("commencements", message)

    def test_replay_rejects_storage_and_commencements_together(self) -> None:
        known, _undated = _pair_events()
        storage, version, operation = _seeded_storage([known])
        self.addCleanup(storage.close)
        with self.assertRaises(ValueError) as cm:
            replay_amendments(
                base_versions=[version],
                operations=[operation],
                commencements=[known],
                storage=storage,
            )
        message = str(cm.exception)
        self.assertIn("storage", message)
        self.assertIn("commencements", message)

    def test_single_authority_is_accepted(self) -> None:
        known, undated = _pair_events()
        storage, version, operation = _seeded_storage([known, undated])
        self.addCleanup(storage.close)

        engine_storage = TemporalQueryEngine(versions=[version], storage=storage)
        self.assertIs(engine_storage.storage, storage)

        engine_events = TemporalQueryEngine(versions=[version], commencements=[known])
        self.assertEqual(engine_events.commencements, (known,))

        engine_both_empty = TemporalQueryEngine(
            versions=[version], storage=storage, commencements=()
        )
        self.assertIs(engine_both_empty.storage, storage)
        self.assertEqual(engine_both_empty.commencements, ())

        replay_storage = replay_amendments(
            base_versions=[version],
            operations=[operation],
            provisions=prov(),
            recorded_at=REC,
            storage=storage,
        )
        self.assertEqual(
            {a.operation_id: a.status.value for a in replay_storage.applications}["text"],
            "UNRESOLVED",
        )

        replay_events = replay_amendments(
            base_versions=[version],
            operations=[operation],
            provisions=prov(),
            recorded_at=REC,
            commencements=[known],
        )
        self.assertEqual(
            {a.operation_id: a.status.value for a in replay_events.applications}["text"],
            "APPLIED",
        )

    def test_none_is_still_rejected_by_the_existing_guard(self) -> None:
        with self.assertRaises(ValueError) as cm:
            TemporalQueryEngine(versions=[], commencements=None)
        message = str(cm.exception)
        self.assertIn("None", message)
        self.assertIn("commencements=()", message)

        with self.assertRaises(ValueError) as cm:
            replay_amendments(commencements=None)
        message = str(cm.exception)
        self.assertIn("None", message)
        self.assertIn("commencements=()", message)

    def test_order_and_bucket_order_cannot_change_a_verdict(self) -> None:
        events = (
            _event("e1", recorded_at=T1),
            _event("e2", recorded_at=None),
            _event("e3", recorded_at=T2, d=LegalDate.known(date(2021, 1, 1))),
        )
        operation = _operation()
        for known_at in CUTOFFS:
            results = set()
            for perm in itertools.permutations(events):
                gate = commencement_gate("p1", [operation], list(perm), known_at=known_at)
                results.add((gate[0].value if gate[0] else None, gate[1], gate[2]))
                comm = commencement_of(
                    "p1", commencements=list(perm), operations=[operation], known_at=known_at
                )
                results.add(("CO:" + comm.status.value, comm.commencement_date, None))
            self.assertEqual(len(results), 2, known_at)

    def test_open_fetch_is_equivalent_to_cutoff_fetch(self) -> None:
        early = _event("e_early", recorded_at=T1)
        late = _event("e_late", recorded_at=T3, d=LegalDate.known(date(2022, 1, 1)))
        undated = _event("e_undated", recorded_at=None, d=LegalDate.known(date(2021, 6, 1)))
        storage, _version, operation = _seeded_storage([early, late, undated])
        self.addCleanup(storage.close)
        open_events = commencement_events_for(storage)
        self.assertEqual(len(open_events), 3)
        smaller = 0
        for known_at in CUTOFFS:
            cutoff_events = commencement_events_for(storage, known_at=known_at)
            if len(cutoff_events) < len(open_events):
                smaller += 1
            self.assertEqual(
                commencement_gate("p1", [operation], open_events, known_at=known_at),
                commencement_gate("p1", [operation], cutoff_events, known_at=known_at),
                known_at,
            )
            open_result = commencement_of("p1", commencements=open_events, operations=[operation], known_at=known_at)
            cutoff_result = commencement_of("p1", commencements=cutoff_events, operations=[operation], known_at=known_at)
            # PR #3 review item 4: the two new counters are input
            # provenance (what this call actually received, cut by the
            # ceiling), not the verdict.  The SQL-cutoff fetch never
            # passes the late T3 event at all, so its counter is 0
            # while the open fetch received it and cut it: 1 vs 0 for
            # that event whenever the cutoff precedes T3, 0 vs 0
            # otherwise (no fulfillments are supplied in this fixture,
            # so that counter is 0 on both sides).  The verdicts must
            # still be identical once the provenance counters are
            # zeroed on the open result.
            self.assertEqual(
                open_result.commencement_events_after_ceiling,
                1 if known_at is not None and T3 > known_at else 0,
                known_at,
            )
            self.assertEqual(cutoff_result.commencement_events_after_ceiling, 0, known_at)
            self.assertEqual(open_result.condition_fulfillments_after_ceiling, 0, known_at)
            self.assertEqual(cutoff_result.condition_fulfillments_after_ceiling, 0, known_at)
            self.assertEqual(
                replace(
                    open_result,
                    commencement_events_after_ceiling=0,
                    condition_fulfillments_after_ceiling=0,
                ),
                cutoff_result,
                known_at,
            )
        self.assertGreaterEqual(smaller, 2)

    def test_engine_pushes_cutoff_to_sql_without_semantic_filters(self) -> None:
        early = _event("e_early", recorded_at=T1)
        late = _event("e_late", recorded_at=T3, d=LegalDate.known(date(2022, 1, 1)))
        undated = _event("e_undated", recorded_at=None, d=LegalDate.known(date(2021, 6, 1)))
        storage, version, operation = _seeded_storage([early, late, undated])
        self.addCleanup(storage.close)
        captured: list[str] = []
        storage.connection.set_trace_callback(captured.append)
        try:
            TemporalQueryEngine(
                versions=[version], operations=[operation], storage=storage
            ).retrieve_provision_as_of("p1", date(2021, 1, 1), T2)
        finally:
            storage.connection.set_trace_callback(None)
        selects = [
            sql
            for sql in captured
            if sql.lstrip().upper().startswith("SELECT") and "commencement_events" in sql
        ]
        self.assertEqual(len(selects), 2)
        cutoff_sql = [sql for sql in selects if "recorded_at <= '" in sql]
        self.assertEqual(len(cutoff_sql), 1)
        self.assertIn(T2.isoformat(), cutoff_sql[0])
        self.assertIn("target_id = 'p1'", cutoff_sql[0])
        banned = (
            "condition",
            "commencement_knowledge",
            "unknown_date",
            "precision_kind",
            "commencement_lower",
            "commencement_upper",
            "commencement_date_json",
        )
        for sql in selects:
            lowered = sql.lower()
            for word in banned:
                self.assertNotIn(word, lowered, sql)

    def test_b_known_only_is_commenced(self) -> None:
        known, undated = _pair_events()
        storage, version, operation = _seeded_storage([known, undated])
        self.addCleanup(storage.close)
        known_only = (known,)
        self.assertEqual(
            _engine_uncertainty(version, operation, known_only), UncertaintyStatus.EXACT
        )
        self.assertEqual(
            _selector_uncertainty(version, operation, known_only), UncertaintyStatus.EXACT
        )
        analysis = commencement_of("p1", commencements=known_only, operations=[operation])
        self.assertEqual(analysis.status, CommencementStatus.KNOWN_COMMENCED)
        self.assertEqual(
            _replay_application_status(version, operation, events=known_only), "APPLIED"
        )

    def test_a_known_plus_undated_is_mixed(self) -> None:
        known, undated = _pair_events()
        storage, version, operation = _seeded_storage([known, undated])
        self.addCleanup(storage.close)
        mixed = (known, undated)
        self.assertEqual(
            _engine_uncertainty(version, operation, mixed),
            UncertaintyStatus.UNRESOLVED_AMENDMENT,
        )
        self.assertEqual(
            _selector_uncertainty(version, operation, mixed),
            UncertaintyStatus.UNRESOLVED_AMENDMENT,
        )
        analysis = commencement_of("p1", commencements=mixed, operations=[operation])
        self.assertEqual(analysis.status, CommencementStatus.KNOWN_WITH_UNKNOWN_COMMENCEMENT)
        self.assertEqual(
            _replay_application_status(version, operation, events=mixed), "UNRESOLVED"
        )

    def test_a_via_storage_matches_memory(self) -> None:
        known, undated = _pair_events()
        storage, version, operation = _seeded_storage([known, undated])
        self.addCleanup(storage.close)
        mixed = (known, undated)
        stored = commencement_events_for(storage)
        self.assertEqual(len(stored), 2)
        self.assertEqual(set(stored), {known, undated})
        self.assertEqual(stored, mixed)

        self.assertEqual(
            _engine_uncertainty(version, operation, stored),
            _engine_uncertainty(version, operation, mixed),
        )
        self.assertEqual(
            _engine_uncertainty(version, operation, stored),
            UncertaintyStatus.UNRESOLVED_AMENDMENT,
        )
        self.assertEqual(
            _selector_uncertainty(version, operation, stored),
            _selector_uncertainty(version, operation, mixed),
        )
        stored_analysis = commencement_of("p1", commencements=stored, operations=[operation])
        memory_analysis = commencement_of("p1", commencements=mixed, operations=[operation])
        self.assertEqual(stored_analysis.status, memory_analysis.status)
        self.assertEqual(stored_analysis.commencement_date, memory_analysis.commencement_date)
        self.assertEqual(stored_analysis.event_ids, memory_analysis.event_ids)

        wired = TemporalQueryEngine(
            versions=[version], operations=[operation], storage=storage
        ).retrieve_provision_as_of("p1", LEGAL, T2)
        self.assertEqual(wired.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)

    def test_mutant_known_only_fails_the_a_assertions(self) -> None:
        known, undated = _pair_events()
        storage, version, operation = _seeded_storage([known, undated])
        self.addCleanup(storage.close)
        mutant_events = storage.list_commencement_events().known
        self.assertEqual(mutant_events, (known,))
        self.assertEqual(
            _engine_uncertainty(version, operation, mutant_events), UncertaintyStatus.EXACT
        )
        self.assertEqual(
            _selector_uncertainty(version, operation, mutant_events), UncertaintyStatus.EXACT
        )
        analysis = commencement_of("p1", commencements=mutant_events, operations=[operation])
        self.assertEqual(analysis.status, CommencementStatus.KNOWN_COMMENCED)


if __name__ == "__main__":
    unittest.main()
