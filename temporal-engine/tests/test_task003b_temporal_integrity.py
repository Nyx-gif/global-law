"""TASK_003B temporal integrity. SYNTHETIC_NOT_REAL_EGYPTIAN_LAW.

C1 transaction-time reconstruction; no historical rewriting; correction history.
"""
from __future__ import annotations

import ast
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from temporal_engine.amendments import apply_operation, detect_conflicts, replay_amendments
from temporal_engine.domain import (
    AmendmentOperation, AmendmentOperationType, ConflictStatus, DateKnowledge, DatePrecision, ExecutionStatus, LegalDate, LegalInterval, LegalProvision,
    ProvisionVersion, TransactionInterval, UncertaintyStatus, ValidationStatus,
)
from temporal_engine.storage import SQLiteStorage
from temporal_engine.domain import TemporalAxis
from temporal_engine.temporal import compare_legal_dates, provision_at, version_at

SYNTHETIC = "SYNTHETIC_NOT_REAL_EGYPTIAN_LAW"
REC = datetime(2024, 6, 1, tzinfo=timezone.utc)
UTC = timezone.utc


def base() -> ProvisionVersion:
    return ProvisionVersion(
        version_id="base", provision_id="p1", original_text=SYNTHETIC + " original", normalized_text="original",
        legal_interval=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()),
        transaction=TransactionInterval(recorded_at=datetime(2019, 1, 1, tzinfo=UTC)), source_id="src", evidence_ids=("ev",),
    )


def op(oid, eff, txt, otype=AmendmentOperationType.REPLACE_TEXT, *, recorded_at=None, corrects_operation_id=None, old_text=None, new_effective_date=None, new_provision_number=None, target_id="p1", execution_status=ExecutionStatus.PENDING, validation_status=ValidationStatus.VALID, conflict_status=ConflictStatus.NONE, payload=None):
    return AmendmentOperation(
        operation_id=oid, operation_type=otype, target_id=target_id, source_amendment_id="amd", evidence_id="ev",
        effective_date=LegalDate.known(eff), original_text_reference=None, resulting_text_reference=None,
        old_text=old_text, new_text=txt, execution_status=execution_status, validation_status=validation_status,
        conflict_status=conflict_status, evidence_ids=("ev",),
        recorded_at=recorded_at, corrects_operation_id=corrects_operation_id,
        new_effective_date=LegalDate.known(new_effective_date) if new_effective_date is not None else None,
        new_provision_number=new_provision_number,
        payload=payload or {},
    )


def prov():
    return [LegalProvision(provision_id="p1", instrument_id="inst", provision_label="Art1", provision_number="1")]


def replay():
    return replay_amendments(
        base_versions=[base()],
        operations=[op("a1", date(2021, 1, 1), SYNTHETIC + " v1"), op("a2", date(2022, 1, 1), SYNTHETIC + " v2")],
        provisions=prov(), recorded_at=REC,
    ).versions


class C1TransactionTime(unittest.TestCase):
    def test_three_versions_middle_visible_at_all_txn(self) -> None:
        vs = replay()
        # no recorded_at == superseded_at on any appended/intermediate version
        for v in vs:
            self.assertNotEqual(v.transaction.recorded_at, v.transaction.superseded_at)
        txn = REC + timedelta(days=1)
        self.assertEqual(provision_at(vs, "p1", date(2021, 6, 1), transaction_time=txn).version.original_text, SYNTHETIC + " v1")
        self.assertEqual(provision_at(vs, "p1", date(2020, 6, 1), transaction_time=txn).version.original_text, SYNTHETIC + " original")
        self.assertEqual(provision_at(vs, "p1", date(2022, 6, 1), transaction_time=txn).version.original_text, SYNTHETIC + " v2")

    def test_known_at_equal_timestamps(self) -> None:
        t = REC
        iv = TransactionInterval(recorded_at=t, superseded_at=t + timedelta(microseconds=1))
        self.assertTrue(iv.known_at(t))
        # empty [t,t) not visible
        self.assertFalse(TransactionInterval(recorded_at=t, superseded_at=t).known_at(t))

    def test_base_not_dropped(self) -> None:
        vs = replay()
        txn = REC + timedelta(days=1)
        r = provision_at(vs, "p1", date(2020, 6, 1), transaction_time=txn)
        self.assertEqual(r.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(r.version.original_text, SYNTHETIC + " original")


T1 = datetime(2024, 1, 1, tzinfo=UTC)
T2 = datetime(2024, 2, 1, tzinfo=UTC)
T3 = datetime(2024, 3, 1, tzinfo=UTC)
T4 = datetime(2024, 4, 1, tzinfo=UTC)


def correction_ops(*, with_second=False):
    ops = [
        op("a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original"),
        op(
            "c1", date(2021, 1, 1), "v1-corrected",
            otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
            recorded_at=T3, corrects_operation_id="a1", old_text="original",
        ),
    ]
    if with_second:
        ops.append(op(
            "c2", date(2021, 1, 1), "v1-corrected-twice",
            otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
            recorded_at=T4, corrects_operation_id="c1", old_text="original",
        ))
    return ops


class C2CorrectionHistory(unittest.TestCase):
    def test_correction_preserves_prior_system_belief(self) -> None:
        result = replay_amendments(
            base_versions=[base()], operations=correction_ops(), provisions=prov(), recorded_at=T3,
        )
        versions = result.versions
        by_id = {v.version_id: v for v in versions}
        self.assertIn("p1@a1", by_id)
        self.assertIn("p1@c1", by_id)
        self.assertEqual(by_id["p1@a1"].original_text, SYNTHETIC + " v1")
        self.assertEqual(by_id["p1@c1"].original_text, SYNTHETIC + " v1-corrected")
        self.assertEqual(by_id["p1@c1"].correction_of_version_id, "p1@a1")
        self.assertEqual(by_id["p1@a1"].transaction.recorded_at, T1)
        self.assertEqual(by_id["p1@c1"].transaction.recorded_at, T3)

        before = provision_at(versions, "p1", date(2021, 6, 1), transaction_time=T2)
        after = provision_at(versions, "p1", date(2021, 6, 1), transaction_time=T3)
        self.assertEqual(before.version.original_text, SYNTHETIC + " v1")
        self.assertEqual(after.version.original_text, SYNTHETIC + " v1-corrected")
        self.assertEqual(result.provision("p1").original_text, SYNTHETIC + " v1-corrected")

    def test_as_of_transaction_excludes_future_correction(self) -> None:
        result = replay_amendments(
            base_versions=[base()], operations=correction_ops(), provisions=prov(), as_of_transaction=T2,
        )
        version_ids = {v.version_id for v in result.versions}
        self.assertIn("p1@a1", version_ids)
        self.assertNotIn("p1@c1", version_ids)
        self.assertEqual(result.provision("p1").original_text, SYNTHETIC + " v1")

    def test_correction_of_correction_chain(self) -> None:
        result = replay_amendments(
            base_versions=[base()], operations=correction_ops(with_second=True), provisions=prov(), recorded_at=T4,
        )
        by_id = {v.version_id: v for v in result.versions}
        self.assertEqual(by_id["p1@c1"].correction_of_version_id, "p1@a1")
        self.assertEqual(by_id["p1@c2"].correction_of_version_id, "p1@c1")
        at_t3 = provision_at(result.versions, "p1", date(2021, 6, 1), transaction_time=T3)
        at_t4 = provision_at(result.versions, "p1", date(2021, 6, 1), transaction_time=T4)
        self.assertEqual(at_t3.version.original_text, SYNTHETIC + " v1-corrected")
        self.assertEqual(at_t4.version.original_text, SYNTHETIC + " v1-corrected-twice")

    def test_operation_recorded_at_round_trips_through_sqlite_reopen(self) -> None:
        recorded_op = AmendmentOperation(
            operation_id="a1", operation_type=AmendmentOperationType.REPLACE_TEXT, target_id="p1",
            source_amendment_id="synthetic-amendment", evidence_id="synthetic-evidence",
            effective_date=LegalDate.known(date(2021, 1, 1)), original_text_reference="synthetic",
            resulting_text_reference="synthetic", old_text="original", new_text="v1",
            evidence_ids=("synthetic-evidence",), recorded_at=T1,
        )
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "temporal.sqlite3"
            storage = SQLiteStorage(db_path)
            try:
                storage.connection.execute("INSERT INTO jurisdictions(jurisdiction_id, name, level) VALUES ('synthetic-jurisdiction', 'Synthetic', 'COUNTRY')")
                storage.connection.execute(
                    "INSERT INTO sources(source_id, source_name, source_owner, source_url_or_location, source_type, jurisdiction_id, license_or_rights_status, verification_status) VALUES ('synthetic-source', 'Synthetic', 'Synthetic', 'synthetic', 'SYNTHETIC', 'synthetic-jurisdiction', 'RIGHTS_UNKNOWN', 'UNVERIFIED')"
                )
                storage.connection.execute("INSERT INTO legal_instruments(instrument_id, jurisdiction_id, instrument_type, title, language) VALUES ('synthetic-instrument', 'synthetic-jurisdiction', 'OTHER', 'Synthetic', 'UNKNOWN')")
                storage.connection.execute("INSERT INTO legal_provisions(provision_id, instrument_id, provision_label, provision_type) VALUES ('p1', 'synthetic-instrument', 'Section 1', 'SECTION')")
                storage.connection.execute(
                    "INSERT INTO amendment_instruments(amendment_id, jurisdiction_id, title, source_id, amendment_type) VALUES ('synthetic-amendment', 'synthetic-jurisdiction', 'Synthetic', 'synthetic-source', 'AMENDMENT')"
                )
                storage.connection.execute(
                    "INSERT INTO evidence(evidence_id, source_id, source_reference, original_source_reference, document_hash, acquisition_timestamp, evidence_verification_status, human_review_status) VALUES ('synthetic-evidence', 'synthetic-source', 'synthetic', 'synthetic', '0000000000000000000000000000000000000000000000000000000000000000', '2024-01-01T00:00:00+00:00', 'VERIFIED', 'REVIEWED')"
                )
                storage.connection.commit()
                storage.append_amendment_operation(recorded_op)
            finally:
                storage.close()

            reopened = SQLiteStorage(db_path)
            try:
                loaded = reopened.list_amendment_operations("p1")
            finally:
                reopened.close()
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0].recorded_at, T1)

    def test_correction_before_target_known_is_unresolved(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "v1", recorded_at=T3, old_text="original"),
            op(
                "c1", date(2021, 1, 1), "v1-corrected",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T1, corrects_operation_id="a1", old_text="original",
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3)
        self.assertNotIn("p1@c1", {v.version_id for v in result.versions})
        app = next(a for a in result.applications if a.operation_id == "c1")
        self.assertEqual(app.status.value, "UNRESOLVED")

    def test_duplicate_correction_id_is_deterministic_and_not_applied(self) -> None:
        def dup_ops():
            return [
                op("a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original"),
                op(
                    "dupc", date(2021, 1, 1), "first",
                    otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                    recorded_at=T2, corrects_operation_id="a1", old_text="original",
                ),
                op(
                    "dupc", date(2021, 1, 1), "second",
                    otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                    recorded_at=T3, corrects_operation_id="a1", old_text="original",
                ),
            ]

        kwargs = dict(base_versions=[base()], provisions=prov(), recorded_at=T3)
        r1 = replay_amendments(operations=dup_ops(), **kwargs)
        r2 = replay_amendments(operations=list(reversed(dup_ops())), **kwargs)
        self.assertEqual(r1.versions, r2.versions)
        self.assertNotIn("p1@dupc", {v.version_id for v in r1.versions})

    def test_parallel_corrections_latest_wins_current_provision(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original"),
            op(
                "c1", date(2021, 1, 1), "v1-A",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T2, corrects_operation_id="a1", old_text="original",
            ),
            op(
                "c2", date(2021, 1, 1), "v1-B",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T3, corrects_operation_id="a1", old_text="original",
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3)
        self.assertEqual(result.provision("p1").original_text, SYNTHETIC + " v1-B")
        at_t3 = provision_at(result.versions, "p1", date(2021, 6, 1), transaction_time=T3)
        self.assertEqual(at_t3.version.original_text, SYNTHETIC + " v1-B")

    def test_effective_date_correction_keeps_legal_timeline_contiguous(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original"),
            op("a2", date(2022, 1, 1), "v2", recorded_at=T1, old_text="v1"),
            op(
                "c1", date(2021, 1, 1), "v1-fixed",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T3, corrects_operation_id="a1", old_text="original",
                new_effective_date=date(2021, 6, 1),
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3)
        before_start = provision_at(result.versions, "p1", date(2021, 3, 1), transaction_time=T3)
        at_corrected = provision_at(result.versions, "p1", date(2021, 7, 1), transaction_time=T3)
        self.assertEqual(before_start.version.original_text, SYNTHETIC + " original")
        self.assertEqual(at_corrected.version.original_text, SYNTHETIC + " v1-fixed")

    def test_equal_timestamp_correction_chain_is_topological(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original"),
            op(
                "zcorr", date(2021, 1, 1), "v1-c1",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T3, corrects_operation_id="a1", old_text="original",
            ),
            op(
                "acorr", date(2021, 1, 1), "v1-c2",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T3, corrects_operation_id="zcorr", old_text="original",
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3)
        by_id = {v.version_id: v for v in result.versions}
        self.assertEqual(by_id["p1@acorr"].correction_of_version_id, "p1@zcorr")
        self.assertEqual(result.provision("p1").original_text, SYNTHETIC + " v1-c2")

    def test_legacy_unknown_recorded_time_is_pending_at_as_of(self) -> None:
        ops = [op("a1", date(2021, 1, 1), "v1", old_text="original")]
        result = replay_amendments(
            base_versions=[base()], operations=ops, provisions=prov(), as_of_transaction=T2,
        )
        self.assertNotIn("p1@a1", {v.version_id for v in result.versions})
        self.assertEqual(result.provision("p1").original_text, SYNTHETIC + " original")

    def test_explicit_out_of_order_recorded_time_is_not_clamped(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "v1", recorded_at=T3, old_text="original"),
            op("a2", date(2022, 1, 1), "v2", recorded_at=T1, old_text="v1"),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3)
        by_id = {v.version_id: v for v in result.versions}
        self.assertEqual(by_id["p1@a2"].transaction.recorded_at, T1)

    def test_downstream_version_is_flagged_after_predecessor_correction(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original"),
            op("a2", date(2022, 1, 1), "v2", recorded_at=T1, old_text="v1"),
            op(
                "c1", date(2021, 1, 1), "v1-fixed",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T3, corrects_operation_id="a1", old_text="original",
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3)
        downstream = provision_at(result.versions, "p1", date(2022, 6, 1), transaction_time=T3)
        self.assertEqual(downstream.version.original_text, SYNTHETIC + " v2")
        self.assertEqual(downstream.uncertainty, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)

    def test_unsupported_non_text_correction_is_unresolved(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), None, otype=AmendmentOperationType.RENUMBER_PROVISION, recorded_at=T1, new_provision_number="99"),
            op(
                "c1", date(2021, 1, 1), None,
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T3, corrects_operation_id="a1", new_provision_number="42",
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3)
        self.assertNotIn("p1@c1", {v.version_id for v in result.versions})
        app = next(a for a in result.applications if a.operation_id == "c1")
        self.assertEqual(app.status.value, "UNRESOLVED")

    def test_noop_correction_still_records_application(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original"),
            op(
                "c1", date(2021, 1, 1), "v1",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T3, corrects_operation_id="a1", old_text="original",
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3)
        app = next(a for a in result.applications if a.operation_id == "c1")
        self.assertEqual(app.status.value, "APPLIED")
        self.assertEqual(app.resulting_version_id, "p1@a1")

    def test_predecessor_overlay_uses_latest_known_predecessor_text(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original"),
            op("a2", date(2022, 1, 1), "v2", recorded_at=T1, old_text="v1"),
            op(
                "c1", date(2021, 1, 1), "v1-fixed",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T3, corrects_operation_id="a1", old_text="original",
            ),
            op(
                "c2", date(2022, 1, 1), "v2",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T4, corrects_operation_id="a2", old_text="v1",
                new_effective_date=date(2022, 6, 1),
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T4)
        extended = provision_at(result.versions, "p1", date(2022, 3, 1), transaction_time=T4)
        self.assertEqual(extended.version.original_text, SYNTHETIC + " v1-fixed")
        self.assertEqual(extended.uncertainty, UncertaintyStatus.EXACT)

    def test_later_root_correction_refreshes_predecessor_overlay(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original"),
            op("a2", date(2022, 1, 1), "v2", recorded_at=T1, old_text="v1"),
            op(
                "ceff", date(2022, 1, 1), "v2",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T3, corrects_operation_id="a2", old_text="v1",
                new_effective_date=date(2022, 6, 1),
            ),
            op(
                "ctext", date(2021, 1, 1), "v1-fixed",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T4, corrects_operation_id="a1", old_text="original",
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T4)
        extended = provision_at(result.versions, "p1", date(2022, 3, 1), transaction_time=T4)
        self.assertEqual(extended.version.original_text, SYNTHETIC + " v1-fixed")
        self.assertEqual(extended.uncertainty, UncertaintyStatus.EXACT)
        at_t3 = provision_at(result.versions, "p1", date(2022, 3, 1), transaction_time=T3)
        self.assertEqual(at_t3.version.original_text, SYNTHETIC + " v1")

    def test_later_chain_correction_refreshes_predecessor_overlay(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original"),
            op("a2", date(2022, 1, 1), "v2", recorded_at=T1, old_text="v1"),
            op(
                "c1", date(2021, 1, 1), "v1-fixed",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T3, corrects_operation_id="a1", old_text="original",
            ),
            op(
                "ceff", date(2022, 1, 1), "v2",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T4, corrects_operation_id="a2", old_text="v1",
                new_effective_date=date(2022, 6, 1),
            ),
            op(
                "c3", date(2021, 1, 1), "v1-fixed2",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=datetime(2024, 5, 1, tzinfo=UTC), corrects_operation_id="c1", old_text="original",
            ),
        ]
        t5 = datetime(2024, 5, 1, tzinfo=UTC)
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=t5)
        extended = provision_at(result.versions, "p1", date(2022, 3, 1), transaction_time=t5)
        self.assertEqual(extended.version.original_text, SYNTHETIC + " v1-fixed2")
        self.assertEqual(extended.uncertainty, UncertaintyStatus.EXACT)

    def test_transitive_downstream_is_flagged(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original"),
            op("a2", date(2022, 1, 1), "v2", recorded_at=T1, old_text="v1"),
            op("a3", date(2023, 1, 1), "v3", recorded_at=T1, old_text="v2"),
            op(
                "c1", date(2021, 1, 1), "v1-fixed",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T3, corrects_operation_id="a1", old_text="original",
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3)
        downstream = provision_at(result.versions, "p1", date(2023, 6, 1), transaction_time=T3)
        self.assertEqual(downstream.version.original_text, SYNTHETIC + " v3")
        self.assertEqual(downstream.uncertainty, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)

    def test_rejected_correction_metadata_matches_application(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "v1", recorded_at=T3, old_text="original"),
            op(
                "c1", date(2021, 1, 1), "v1-corrected",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T1, corrects_operation_id="a1", old_text="original",
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3)
        correction = next(c for c in result.corrections if c.correction_operation_id == "c1")
        self.assertEqual(correction.status.value, "UNRESOLVED")

    def test_correction_cycle_emits_conflict_applications(self) -> None:
        ops = [
            op("a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original"),
            op(
                "c1", date(2021, 1, 1), "x1",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T3, corrects_operation_id="c2", old_text="original",
            ),
            op(
                "c2", date(2021, 1, 1), "x2",
                otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
                recorded_at=T3, corrects_operation_id="c1", old_text="original",
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3)
        statuses = {a.operation_id: a.status.value for a in result.applications if a.operation_id in {"c1", "c2"}}
        self.assertEqual(statuses, {"c1": "CONFLICT", "c2": "CONFLICT"})
        self.assertNotIn("p1@c1", {v.version_id for v in result.versions})
        self.assertNotIn("p1@c2", {v.version_id for v in result.versions})

    def test_replay_is_deterministic(self) -> None:
        kwargs = dict(base_versions=[base()], provisions=prov(), recorded_at=T3)
        r1 = replay_amendments(operations=correction_ops(), **kwargs)
        r2 = replay_amendments(operations=list(reversed(correction_ops())), **kwargs)
        self.assertEqual(r1.versions, r2.versions)
        self.assertEqual(r1.provision("p1").original_text, r2.provision("p1").original_text)


class H3H8H9HonestStatuses(unittest.TestCase):
    def test_replace_before_base_start_is_unresolved_not_crash(self) -> None:
        bad = op("bad", date(2019, 1, 1), "changed", recorded_at=T1, old_text="original")
        result = replay_amendments(base_versions=[base()], operations=[bad], provisions=prov(), recorded_at=T1)
        app = next(a for a in result.applications if a.operation_id == "bad")
        self.assertEqual(app.status, ExecutionStatus.UNRESOLVED)
        self.assertEqual(result.provision("p1").original_text, SYNTHETIC + " original")
        self.assertNotIn("p1@bad", {v.version_id for v in result.versions})

    def test_instrument_target_text_op_is_not_applied(self) -> None:
        bad = op("bad", date(2021, 1, 1), "changed", recorded_at=T1, target_id="inst")
        result = replay_amendments(base_versions=[base()], operations=[bad], provisions=prov(), recorded_at=T1)
        app = next(a for a in result.applications if a.operation_id == "bad")
        self.assertNotEqual(app.status, ExecutionStatus.APPLIED)
        self.assertEqual(result.provision("p1").original_text, SYNTHETIC + " original")

    def test_standalone_correction_is_unresolved_without_version(self) -> None:
        corr = op(
            "c1", date(2021, 1, 1), "corrected",
            otype=AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT,
            recorded_at=T3, corrects_operation_id="a1", old_text="original",
        )
        applied = apply_operation(corr, base(), recorded_at=T3)
        self.assertEqual(applied.application.status, ExecutionStatus.UNRESOLVED)
        self.assertIsNone(applied.resulting_version)

    def test_input_applied_status_is_not_reapplied(self) -> None:
        already = op(
            "a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original",
            execution_status=ExecutionStatus.APPLIED,
        )
        result = replay_amendments(base_versions=[base()], operations=[already], provisions=prov(), recorded_at=T1)
        app = next(a for a in result.applications if a.operation_id == "a1")
        self.assertEqual(app.status, ExecutionStatus.PENDING)
        self.assertNotIn("p1@a1", {v.version_id for v in result.versions})
        self.assertEqual(result.provision("p1").original_text, SYNTHETIC + " original")

    def test_input_invalid_status_is_not_applied(self) -> None:
        invalid = op(
            "a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original",
            execution_status=ExecutionStatus.INVALID, validation_status=ValidationStatus.INVALID,
        )
        result = replay_amendments(base_versions=[base()], operations=[invalid], provisions=prov(), recorded_at=T1)
        app = next(a for a in result.applications if a.operation_id == "a1")
        self.assertEqual(app.status, ExecutionStatus.INVALID)
        self.assertNotIn("p1@a1", {v.version_id for v in result.versions})
        self.assertEqual(result.provision("p1").original_text, SYNTHETIC + " original")


class N1H5VersionSelection(unittest.TestCase):
    def test_system_axis_without_legal_date_returns_latest_exact(self) -> None:
        result = replay_amendments(
            base_versions=[base()],
            operations=[op("a1", date(2021, 1, 1), "v1", recorded_at=T1, old_text="original"), op("a2", date(2022, 1, 1), "v2", recorded_at=T1, old_text="v1")],
            provisions=prov(), recorded_at=T1,
        )
        sel = version_at(
            result.versions, None, transaction_time=T1 + timedelta(days=1),
            axis=TemporalAxis.SYSTEM_TRANSACTION_TIME, identifier="p1",
        )
        self.assertEqual(sel.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(sel.conflict_status.value, "NONE")
        self.assertEqual(sel.version.original_text, SYNTHETIC + " v2")

    def test_same_recorded_conflicting_texts_do_not_pick_version_id_winner(self) -> None:
        def hand_version(vid: str, text: str) -> ProvisionVersion:
            return ProvisionVersion(
                version_id=vid, provision_id="p1", original_text=text, normalized_text=text,
                legal_interval=LegalInterval(start=LegalDate.known(date(2021, 1, 1)), end=LegalDate.not_applicable()),
                transaction=TransactionInterval(recorded_at=T1), source_id="src", evidence_ids=("ev",),
            )

        versions = [hand_version("p1@a10", "TEN"), hand_version("p1@a2", "TWO")]
        sel = provision_at(versions, "p1", date(2021, 6, 1), transaction_time=T1)
        self.assertEqual(sel.uncertainty, UncertaintyStatus.CONFLICTING_SOURCES)
        self.assertIsNone(sel.version)

    def test_diff_start_tie_uses_legal_start_not_version_id(self) -> None:
        def hand_version(vid: str, text: str, start: date) -> ProvisionVersion:
            return ProvisionVersion(
                version_id=vid, provision_id="p1", original_text=text, normalized_text=text,
                legal_interval=LegalInterval(start=LegalDate.known(start), end=LegalDate.not_applicable()),
                transaction=TransactionInterval(recorded_at=T1), source_id="src", evidence_ids=("ev",),
            )

        versions = [
            hand_version("p1@zzz", "EARLY", date(2020, 1, 1)),
            hand_version("p1@aaa", "LATE", date(2022, 1, 1)),
        ]
        sel = provision_at(versions, "p1", date(2023, 6, 1), transaction_time=T1)
        self.assertEqual(sel.uncertainty, UncertaintyStatus.CONFLICTING_SOURCES)
        self.assertEqual(sel.version.version_id, "p1@aaa")
        self.assertEqual(sel.version.original_text, "LATE")

    def test_system_axis_nonoverlap_diff_start_winner_is_latest_legal_start(self) -> None:
        def hand_version(vid: str, text: str, start: date, end) -> ProvisionVersion:
            return ProvisionVersion(
                version_id=vid, provision_id="p1", original_text=text, normalized_text=text,
                legal_interval=LegalInterval(start=LegalDate.known(start), end=end),
                transaction=TransactionInterval(recorded_at=T1), source_id="src", evidence_ids=("ev",),
            )

        versions = [
            hand_version("p1@zzz", "EARLY", date(2020, 1, 1), LegalDate.known(date(2022, 1, 1))),
            hand_version("p1@aaa", "LATE", date(2022, 1, 1), LegalDate.not_applicable()),
        ]
        sel = version_at(
            versions, None, transaction_time=T1,
            axis=TemporalAxis.SYSTEM_TRANSACTION_TIME, identifier="p1",
        )
        self.assertEqual(sel.version.version_id, "p1@aaa")
        self.assertEqual(sel.version.original_text, "LATE")
        self.assertEqual(sel.uncertainty, UncertaintyStatus.EXACT)


class H4DatePrecision(unittest.TestCase):
    def test_year_precision_start_is_indeterminate_within_year(self) -> None:
        interval = LegalInterval(
            start=LegalDate.known(date(2022, 1, 1), precision=DatePrecision.YEAR, original_text="2022"),
            end=LegalDate.not_applicable(),
        )
        self.assertFalse(interval.contains(date(2021, 12, 31)))
        self.assertIsNone(interval.contains(date(2022, 6, 1)))
        self.assertTrue(interval.contains(date(2023, 1, 1)))

    def test_year_precision_end_is_indeterminate_within_year(self) -> None:
        interval = LegalInterval(
            start=LegalDate.known(date(2020, 1, 1)),
            end=LegalDate.known(date(2022, 1, 1), precision=DatePrecision.YEAR, original_text="2022"),
        )
        self.assertTrue(interval.contains(date(2021, 12, 31)))
        self.assertIsNone(interval.contains(date(2022, 6, 1)))
        self.assertFalse(interval.contains(date(2023, 1, 1)))

    def test_month_precision_start_is_indeterminate_within_month(self) -> None:
        interval = LegalInterval(
            start=LegalDate.known(date(2022, 5, 15), precision=DatePrecision.MONTH, original_text="2022-05"),
            end=LegalDate.not_applicable(),
        )
        self.assertFalse(interval.contains(date(2022, 4, 30)))
        self.assertIsNone(interval.contains(date(2022, 5, 1)))
        self.assertIsNone(interval.contains(date(2022, 5, 31)))
        self.assertTrue(interval.contains(date(2022, 6, 1)))

    def test_coarse_compare_is_indeterminate_when_ranges_overlap(self) -> None:
        year2022 = LegalDate.known(date(2022, 1, 1), precision=DatePrecision.YEAR, original_text="2022")
        day2022 = LegalDate.known(date(2022, 6, 1))
        day2023 = LegalDate.known(date(2023, 1, 1))
        self.assertIsNone(compare_legal_dates(year2022, day2022))
        self.assertEqual(compare_legal_dates(year2022, day2023), -1)

    def test_year_precision_replay_is_not_exact_within_year(self) -> None:
        year_op = AmendmentOperation(
            operation_id="y1", operation_type=AmendmentOperationType.REPLACE_TEXT, target_id="p1",
            source_amendment_id="amd", evidence_id="ev",
            effective_date=LegalDate.known(date(2022, 1, 1), precision=DatePrecision.YEAR, original_text="2022"),
            original_text_reference=None, resulting_text_reference=None, old_text="original", new_text="v-year",
            validation_status=ValidationStatus.VALID, evidence_ids=("ev",), recorded_at=T1,
        )
        result = replay_amendments(base_versions=[base()], operations=[year_op], provisions=prov(), recorded_at=T1)
        sel = provision_at(result.versions, "p1", date(2022, 6, 1))
        self.assertNotEqual(sel.uncertainty, UncertaintyStatus.EXACT)


class H6Conflicts(unittest.TestCase):
    def test_conflicting_date_knowledge_maps_to_conflicting_sources(self) -> None:
        conflicting = ProvisionVersion(
            version_id="conflicting", provision_id="p1", original_text=SYNTHETIC + " disputed", normalized_text="disputed",
            legal_interval=LegalInterval(
                start=LegalDate(value=date(2021, 1, 1), precision=DatePrecision.DAY, knowledge=DateKnowledge.CONFLICTING),
                end=LegalDate.not_applicable(),
            ),
            transaction=TransactionInterval(recorded_at=T1), source_id="src", evidence_ids=("ev",),
        )
        sel = provision_at([conflicting], "p1", date(2021, 6, 1), transaction_time=T1)
        self.assertEqual(sel.uncertainty, UncertaintyStatus.CONFLICTING_SOURCES)
        self.assertEqual(sel.conflict_status, ConflictStatus.CONFLICTING_SOURCES)
        self.assertIsNone(sel.version)

    def test_cross_slot_same_baseline_replacements_conflict(self) -> None:
        ops = [
            op("a", date(2022, 1, 1), "A", recorded_at=T1, old_text="original"),
            op("b", date(2023, 1, 1), "B", recorded_at=T1, old_text="original"),
        ]
        conflicts = detect_conflicts(ops)
        self.assertTrue(any(set(c.operation_ids) == {"a", "b"} for c in conflicts))
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T1)
        self.assertEqual(result.provision("p1").original_text, SYNTHETIC + " original")


class H7PartialRepeal(unittest.TestCase):
    def _alpha_base(self) -> ProvisionVersion:
        return ProvisionVersion(
            version_id="base", provision_id="p1", original_text=SYNTHETIC + " alpha beta", normalized_text="alpha beta",
            legal_interval=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()),
            transaction=TransactionInterval(recorded_at=datetime(2019, 1, 1, tzinfo=UTC)), source_id="src", evidence_ids=("ev",),
        )

    def test_partial_provision_repeal_removes_only_affected_text(self) -> None:
        partial = op(
            "pr", date(2021, 1, 1), None, otype=AmendmentOperationType.REPEAL_PROVISION,
            recorded_at=T1, payload={"partial": "true", "affected_text_reference": "alpha"},
        )
        result = replay_amendments(base_versions=[self._alpha_base()], operations=[partial], provisions=prov(), recorded_at=T1)
        provision = result.provision("p1")
        self.assertIn("beta", provision.original_text)
        self.assertNotIn("alpha", provision.original_text)
        self.assertFalse(provision.repealed)
        self.assertTrue(provision.partial_repeal)
        app = next(a for a in result.applications if a.operation_id == "pr")
        self.assertEqual(app.status, ExecutionStatus.APPLIED)

    def test_partial_repeal_missing_affected_text_is_unresolved(self) -> None:
        partial = op(
            "pr", date(2021, 1, 1), None, otype=AmendmentOperationType.REPEAL_PROVISION,
            recorded_at=T1, payload={"partial": "true", "affected_text_reference": "missing"},
        )
        result = replay_amendments(base_versions=[self._alpha_base()], operations=[partial], provisions=prov(), recorded_at=T1)
        app = next(a for a in result.applications if a.operation_id == "pr")
        self.assertEqual(app.status, ExecutionStatus.UNRESOLVED)
        self.assertEqual(result.provision("p1").original_text, SYNTHETIC + " alpha beta")

    def test_partial_instrument_repeal_does_not_repeal_instrument(self) -> None:
        partial = op(
            "pr", date(2021, 1, 1), None, otype=AmendmentOperationType.REPEAL_INSTRUMENT,
            recorded_at=T1, target_id="inst", payload={"partial": "true", "affected_text_reference": "alpha"},
        )
        result = replay_amendments(base_versions=[self._alpha_base()], operations=[partial], provisions=prov(), recorded_at=T1)
        self.assertNotIn("inst", result.instruments_repealed)
        self.assertIn("beta", result.provision("p1").original_text)
        self.assertNotIn("alpha", result.provision("p1").original_text)


class H1H2CommencementRetroactive(unittest.TestCase):
    def test_delayed_commencement_text_not_in_force_until_delay_date(self) -> None:
        ops = [
            op("a1", date(2022, 1, 1), "delayed-new", recorded_at=T1, old_text="original"),
            op(
                "d1", date(2022, 1, 1), None, otype=AmendmentOperationType.DELAY_COMMENCEMENT,
                recorded_at=T1, new_effective_date=date(2023, 1, 1),
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T1)
        before = provision_at(result.versions, "p1", date(2022, 6, 1), transaction_time=T1)
        after = provision_at(result.versions, "p1", date(2023, 6, 1), transaction_time=T1)
        self.assertEqual(before.version.original_text, SYNTHETIC + " original")
        self.assertEqual(after.version.original_text, SYNTHETIC + " delayed-new")

    def test_late_recorded_delay_preserves_prior_belief(self) -> None:
        ops = [
            op("a1", date(2022, 1, 1), "delayed-new", recorded_at=T1, old_text="original"),
            op(
                "d1", date(2022, 1, 1), None, otype=AmendmentOperationType.DELAY_COMMENCEMENT,
                recorded_at=T3, new_effective_date=date(2023, 1, 1),
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3)
        at_t2 = provision_at(result.versions, "p1", date(2022, 6, 1), transaction_time=T2)
        at_t3_before = provision_at(result.versions, "p1", date(2022, 6, 1), transaction_time=T3)
        at_t3_after = provision_at(result.versions, "p1", date(2023, 6, 1), transaction_time=T3)
        self.assertEqual(at_t2.version.original_text, SYNTHETIC + " delayed-new")
        self.assertEqual(at_t3_before.version.original_text, SYNTHETIC + " original")
        self.assertEqual(at_t3_after.version.original_text, SYNTHETIC + " delayed-new")

        as_of = replay_amendments(
            base_versions=[base()], operations=ops, provisions=prov(), as_of_transaction=T2,
        )
        self.assertIn("delayed-new", as_of.provision("p1").original_text)

    def test_late_delay_with_multiple_prior_ops_keeps_original_until_delay(self) -> None:
        ops = [
            op("a1", date(2022, 1, 1), "v1", recorded_at=T1, old_text="original"),
            op("a2", date(2022, 6, 1), "v2", recorded_at=T1, old_text="v1"),
            op(
                "d1", date(2022, 1, 1), None, otype=AmendmentOperationType.DELAY_COMMENCEMENT,
                recorded_at=T3, new_effective_date=date(2023, 1, 1),
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T3)
        march = provision_at(result.versions, "p1", date(2022, 3, 1), transaction_time=T3)
        july = provision_at(result.versions, "p1", date(2022, 7, 1), transaction_time=T3)
        after = provision_at(result.versions, "p1", date(2023, 6, 1), transaction_time=T3)
        self.assertEqual(march.version.original_text, SYNTHETIC + " original")
        self.assertEqual(july.version.original_text, SYNTHETIC + " original")
        self.assertEqual(after.version.original_text, SYNTHETIC + " v2")

    def test_conditional_commencement_does_not_apply_text(self) -> None:
        conditional_delay = AmendmentOperation(
            operation_id="d1", operation_type=AmendmentOperationType.DELAY_COMMENCEMENT, target_id="p1",
            source_amendment_id="amd", evidence_id="ev", effective_date=LegalDate.known(date(2022, 1, 1)),
            original_text_reference=None, resulting_text_reference=None,
            new_effective_date=LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.CONDITIONAL, uncertainty="condition"),
            validation_status=ValidationStatus.VALID, evidence_ids=("ev",), recorded_at=T1,
        )
        ops = [
            op("a1", date(2022, 1, 1), "delayed-new", recorded_at=T1, old_text="original"),
            conditional_delay,
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T1)
        self.assertEqual(result.provision("p1").original_text, SYNTHETIC + " original")
        app = next(a for a in result.applications if a.operation_id == "a1")
        self.assertNotEqual(app.status, ExecutionStatus.APPLIED)

    def test_retroactive_effect_with_other_amendments(self) -> None:
        ops = [
            op("a2021", date(2021, 1, 1), "amended-2021", recorded_at=T1),
            op(
                "retro", date(2023, 1, 1), "retroactive",
                otype=AmendmentOperationType.RETROACTIVE_EFFECT, recorded_at=T1,
                new_effective_date=date(2020, 6, 1),
            ),
        ]
        result = replay_amendments(base_versions=[base()], operations=ops, provisions=prov(), recorded_at=T1)
        retro_apps = {a.operation_id: a.status for a in result.applications}
        self.assertEqual(retro_apps["retro"], ExecutionStatus.APPLIED)
        self.assertEqual(retro_apps["a2021"], ExecutionStatus.APPLIED)
        self.assertEqual(
            provision_at(result.versions, "p1", date(2020, 6, 15), transaction_time=T1).version.original_text,
            "retroactive",
        )
        self.assertEqual(
            provision_at(result.versions, "p1", date(2021, 6, 1), transaction_time=T1).version.original_text,
            "amended-2021",
        )


class H8StandaloneAndF11Evidence(unittest.TestCase):
    def test_standalone_move_with_empty_strings_is_unresolved(self) -> None:
        move = AmendmentOperation(
            operation_id="m1", operation_type=AmendmentOperationType.MOVE_PROVISION, target_id="p1",
            source_amendment_id="amd", evidence_id="ev", effective_date=LegalDate.known(date(2021, 1, 1)),
            original_text_reference=None, resulting_text_reference=None, new_container="",
            validation_status=ValidationStatus.VALID, evidence_ids=("ev",), recorded_at=T1,
        )
        applied = apply_operation(move, base(), recorded_at=T1)
        self.assertEqual(applied.application.status, ExecutionStatus.UNRESOLVED)
        self.assertIsNone(applied.resulting_version)

    def test_standalone_renumber_whitespace_is_unresolved(self) -> None:
        renumber = op(
            "r1", date(2021, 1, 1), None, otype=AmendmentOperationType.RENUMBER_PROVISION,
            recorded_at=T1, new_provision_number="   ",
        )
        applied = apply_operation(renumber, base(), recorded_at=T1)
        self.assertEqual(applied.application.status, ExecutionStatus.UNRESOLVED)
        self.assertIsNone(applied.resulting_version)

    def test_move_non_string_container_validates_without_crash(self) -> None:
        from temporal_engine.amendments import validate_operation

        move = AmendmentOperation(
            operation_id="m1", operation_type=AmendmentOperationType.MOVE_PROVISION, target_id="p1",
            source_amendment_id="amd", evidence_id="ev", effective_date=LegalDate.known(date(2021, 1, 1)),
            original_text_reference=None, resulting_text_reference=None,
            new_container=123,  # type: ignore[arg-type]
            validation_status=ValidationStatus.VALID, evidence_ids=("ev",), recorded_at=T1,
        )
        codes = {issue.code for issue in validate_operation(move, known_targets=["p1"])}
        self.assertIn("MISSING_NEW_CONTAINER", codes)

    def test_standalone_renumber_without_new_number_is_unresolved(self) -> None:
        renumber = op(
            "r1", date(2021, 1, 1), None, otype=AmendmentOperationType.RENUMBER_PROVISION, recorded_at=T1,
        )
        applied = apply_operation(renumber, base(), recorded_at=T1)
        self.assertEqual(applied.application.status, ExecutionStatus.UNRESOLVED)
        self.assertIsNone(applied.resulting_version)

    def test_version_at_known_evidence_downgrades_missing_evidence(self) -> None:
        version = ProvisionVersion(
            version_id="v1", provision_id="p1", original_text=SYNTHETIC + " text", normalized_text="text",
            legal_interval=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()),
            transaction=TransactionInterval(recorded_at=T1), source_id="src", evidence_ids=("missing-ev",),
        )
        sel = version_at(
            [version], date(2021, 1, 1), transaction_time=T1, identifier="p1",
            known_evidence_ids={"other-evidence"},
        )
        self.assertEqual(sel.uncertainty, UncertaintyStatus.INSUFFICIENT_EVIDENCE)


# CASE 12 audit v2 (D2b sections 5.2-5.5): assignment aliases and non-literal
# getattr/partial/eval/importlib indirection are out of scope by decision.
def _scan_selector_calls(filename: str, source: str) -> tuple[list[str], list[str]]:
    """Return (failures, exemptions) for selector calls in one source."""
    selectors = {
        "version_at", "provision_at", "at_legal_time", "at_system_time",
        "version_at_legal_time", "version_at_transaction_time", "instrument_at",
    }
    tree = ast.parse(source, filename=filename)
    selector_aliases: dict[str, str] = {}
    module_aliases: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if (node.level == 1 and node.module == "temporal") or (
                node.level == 0 and node.module == "temporal_engine.temporal"
            ):
                for alias in node.names:
                    if alias.name in selectors:
                        selector_aliases[alias.asname or alias.name] = alias.name
            elif node.level == 0 and node.module == "temporal_engine":
                for alias in node.names:
                    if alias.name == "temporal":
                        module_aliases.add(alias.asname or "temporal")
            elif node.level == 1 and node.module is None:
                for alias in node.names:
                    if alias.name == "temporal":
                        module_aliases.add(alias.asname or "temporal")
            # Otherwise ignored per section 5.3, e.g. ``from temporal import
            # <sel>`` (level=0, module="temporal") is a different top-level
            # module, and a star import creates no alias.
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "temporal_engine.temporal":
                    module_aliases.add(alias.asname or "temporal_engine")
    failures: list[str] = []
    exemptions: list[str] = []
    is_query_py = Path(filename).name == "query.py"
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        display: str | None = None
        selector: str | None = None
        if isinstance(func, ast.Name):
            if func.id in selectors:
                selector = display = func.id
            elif func.id in selector_aliases:
                selector = selector_aliases[func.id]
                display = func.id
            else:
                continue
        elif isinstance(func, ast.Attribute):
            if func.attr not in selectors:
                continue
            selector = display = func.attr
        elif (
            isinstance(func, ast.Call)
            and isinstance(func.func, ast.Name)
            and func.func.id == "getattr"
            and len(func.args) >= 2
            and isinstance(func.args[0], ast.Name)
            and func.args[0].id in module_aliases
            and isinstance(func.args[1], ast.Constant)
            and isinstance(func.args[1].value, str)
            and func.args[1].value in selectors
        ):
            selector = func.args[1].value
            display = f'getattr({func.args[0].id}, "{selector}")'
        else:
            continue
        if any(kw.arg == "operations" for kw in node.keywords):
            continue
        # Single documented exception by identity (section 5.4): query.py:99
        # provision_at, where the engine applies the predicate itself.
        if is_query_py and node.lineno == 99 and selector == "provision_at":
            exemptions.append(f"{filename}:{node.lineno}: exempted call to {display} without operations=")
            continue
        failures.append(f"{filename}:{node.lineno}: call to {display} without operations=")
    return failures, exemptions


def _selector_call_failures(filename: str, source: str) -> list[str]:
    return _scan_selector_calls(filename, source)[0]


def _audit_selector_calls(src_root: Path) -> list[str]:
    failures: list[str] = []
    for path in sorted(src_root.glob("*.py")):
        if path.name == "temporal.py":
            continue
        failures.extend(_selector_call_failures(str(path), path.read_text(encoding="utf-8")))
    return failures


def _audit_exempted_selector_calls(src_root: Path) -> list[str]:
    """Exempted selector calls on a tree (section 5.4 count, test-only)."""
    exemptions: list[str] = []
    for path in sorted(src_root.glob("*.py")):
        if path.name == "temporal.py":
            continue
        exemptions.extend(_scan_selector_calls(str(path), path.read_text(encoding="utf-8"))[1])
    return exemptions


class F6DirectVersionAtLegacyDowngrade(unittest.TestCase):
    """F6 (D2/C2): direct version_at refuses EXACT for a legacy operation.

    Synthetic only. Fixtures per STEP01: v2 for p1 (legal start 2022-01-01,
    recorded_at=2024-01-01Z, source/evidence set) and a legacy REPLACE_TEXT
    op on p1 (effective 2021-01-01, recorded_at=None), unless a case varies
    one field. CASE 8 is the full-suite check, not a unit test here.
    """

    def _v2(self) -> ProvisionVersion:
        return ProvisionVersion(
            version_id="v2", provision_id="p1",
            original_text=SYNTHETIC + " v2-f6", normalized_text="v2-f6",
            legal_interval=LegalInterval(start=LegalDate.known(date(2022, 1, 1)), end=LegalDate.not_applicable()),
            transaction=TransactionInterval(recorded_at=datetime(2024, 1, 1, tzinfo=UTC)),
            source_id="src", evidence_ids=("ev",),
        )

    def _legacy(self, *, recorded_at=None, effective=date(2021, 1, 1), target_id="p1"):
        return op("legacy", effective, SYNTHETIC + " legacy", recorded_at=recorded_at, target_id=target_id)

    def _engine(self, v2, legacy_op, **kwargs):
        from temporal_engine.query import TemporalQueryEngine

        return TemporalQueryEngine(versions=[v2], operations=[legacy_op], **kwargs)

    # CASES 1-7 (research report §5)
    def test_case01_legacy_preceding_downgrades_direct(self) -> None:
        sel = provision_at([self._v2()], "p1", date(2023, 1, 1), operations=[self._legacy()])
        self.assertEqual(sel.uncertainty, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)

    def test_case02_known_recorded_time_stays_exact(self) -> None:
        sel = provision_at([self._v2()], "p1", date(2023, 1, 1), operations=[self._legacy(recorded_at=T1)])
        self.assertEqual(sel.uncertainty, UncertaintyStatus.EXACT)

    def test_case03_legacy_not_preceding_stays_exact(self) -> None:
        sel = provision_at(
            [self._v2()], "p1", date(2023, 1, 1),
            operations=[self._legacy(effective=date(2024, 1, 1))],
        )
        self.assertEqual(sel.uncertainty, UncertaintyStatus.EXACT)

    def test_case04_no_operations_pin_exact(self) -> None:
        # Compatibility pin, not a claim the operation set is empty: omitting
        # operations asserts the caller has no operation context, so the
        # selector cannot detect the legacy gap (version_at docstring).
        sel = provision_at([self._v2()], "p1", date(2023, 1, 1))
        self.assertEqual(sel.uncertainty, UncertaintyStatus.EXACT)

    def test_case05_target_isolation_stays_exact(self) -> None:
        sel = provision_at(
            [self._v2()], "p1", date(2023, 1, 1),
            operations=[self._legacy(target_id="p2")],
        )
        self.assertEqual(sel.uncertainty, UncertaintyStatus.EXACT)

    def test_case06_unknown_effective_date_stays_exact(self) -> None:
        from dataclasses import replace

        legacy = replace(self._legacy(), effective_date=LegalDate.unknown())
        sel = provision_at([self._v2()], "p1", date(2023, 1, 1), operations=[legacy])
        self.assertEqual(sel.uncertainty, UncertaintyStatus.EXACT)

    def test_case07_engine_parity_stays_partially_reconstructed(self) -> None:
        engine = self._engine(self._v2(), self._legacy())
        result = engine.retrieve_provision_as_of("p1", "2023-01-01")
        self.assertEqual(result.uncertainty, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)

    # CASE 9 (decision §5): differential parity, polarity, per-path reason
    def test_case09a_differential_parity_all_fields(self) -> None:
        v2 = self._v2()
        legacy = self._legacy()
        direct = provision_at([v2], "p1", date(2023, 1, 1), operations=[legacy])
        engine = self._engine(v2, legacy).retrieve_provision_as_of("p1", "2023-01-01")
        self.assertEqual(direct.uncertainty, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
        self.assertEqual(direct.uncertainty, engine.uncertainty)
        self.assertEqual(direct.version.version_id, "v2")
        self.assertEqual(engine.version.version_id, "v2")
        self.assertEqual(direct.version.original_text, engine.original_text)
        self.assertEqual(direct.conflict_status, ConflictStatus.NONE)
        self.assertEqual(engine.conflict_status, ConflictStatus.NONE)
        self.assertEqual(direct.conflict_status, engine.conflict_status)
        self.assertEqual(direct.legal_date, date(2023, 1, 1))
        self.assertEqual(engine.legal_date, date(2023, 1, 1))
        self.assertEqual(direct.legal_date, engine.legal_date)
        self.assertIsNone(direct.transaction_time)
        self.assertIsNone(engine.transaction_time)
        self.assertEqual(direct.transaction_time, engine.transaction_time)
        self.assertEqual(
            tuple(v.version_id for v in direct.candidates),
            tuple(v.version_id for v in engine.candidates),
        )
        self.assertEqual(
            tuple(v.version_id for v in direct.unknown_candidates),
            tuple(v.version_id for v in engine.unknown_candidates),
        )

    def test_case09b_polarity_known_recorded_exact_both(self) -> None:
        v2 = self._v2()
        legacy = self._legacy(recorded_at=T1)
        direct = provision_at([v2], "p1", date(2023, 1, 1), operations=[legacy])
        engine = self._engine(v2, legacy).retrieve_provision_as_of("p1", "2023-01-01")
        self.assertEqual(direct.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.EXACT)

    def test_case09c_reason_per_path_exact(self) -> None:
        v2 = self._v2()
        legacy = self._legacy()
        direct = provision_at([v2], "p1", date(2023, 1, 1), operations=[legacy])
        engine = self._engine(v2, legacy).retrieve_provision_as_of("p1", "2023-01-01")
        self.assertEqual(direct.reason, UncertaintyStatus.PARTIALLY_RECONSTRUCTED.value)
        self.assertEqual(engine.reason, UncertaintyStatus.PARTIALLY_RECONSTRUCTED.value)

    # CASE 9d (review): the invariant, not the five instances.  Every downgrade
    # in ``TemporalQueryEngine._from_selection`` must leave ``reason`` equal to
    # the status it reports.  A case per branch would go stale the first time
    # someone adds a sixth, so this asserts the relation over every branch that
    # block can reach today and names each one, so a branch that stops being
    # reached fails its row instead of quietly dropping out of the table.
    def test_case09d_every_downgrade_carries_its_status_as_the_reason(self) -> None:
        from dataclasses import replace

        from temporal_engine.query import TemporalQueryEngine

        rows = (
            (
                "MISSING_BASELINE_TEXT: version carries no original text",
                {"original_text": ""},
                {},
                UncertaintyStatus.MISSING_BASELINE_TEXT,
            ),
            (
                "INSUFFICIENT_EVIDENCE: version carries no source",
                {"source_id": ""},
                {},
                UncertaintyStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "INSUFFICIENT_EVIDENCE: version carries no evidence ids",
                {"evidence_ids": ()},
                {},
                UncertaintyStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "INSUFFICIENT_EVIDENCE: engine was given evidence and this id is not in it",
                {},
                {"evidence": {}},
                UncertaintyStatus.INSUFFICIENT_EVIDENCE,
            ),
            (
                "PARTIALLY_RECONSTRUCTED: legacy operation with no recorded time",
                {},
                {"operations": [self._legacy()]},
                UncertaintyStatus.PARTIALLY_RECONSTRUCTED,
            ),
        )
        for label, version_changes, engine_kwargs, expected in rows:
            with self.subTest(branch=label):
                version = replace(self._v2(), **version_changes)
                kwargs = {"operations": [], **engine_kwargs}
                engine = TemporalQueryEngine(versions=[version], **kwargs)
                result = engine.retrieve_provision_as_of("p1", "2023-01-01")
                # The row must reach the branch it names, or it is testing
                # something else and passing.
                self.assertEqual(result.uncertainty, expected, label)
                self.assertNotEqual(result.uncertainty, UncertaintyStatus.EXACT, label)
                self.assertEqual(result.reason, result.uncertainty.value, label)

    # CASE 9e (review): the sixth downgrade in that block, which the table above
    # cannot reach. ``retrieve_provision_as_of`` passes the engine's own
    # commencements to the selector (``query.py:99``), so for an in-memory
    # engine the selector has already answered ``UNRESOLVED_AMENDMENT`` with
    # ``reason`` set before the door-side block at ``query.py:247-249`` runs, and
    # deleting that block's assignment changes nothing observable from the public
    # door. The block is live for a storage-backed engine, where the door fetches
    # the events itself (``query.py:233-236``) and the selector saw none of them;
    # calling ``_from_selection`` with an EXACT selection and the events in hand
    # is the smallest honest way to pin its reason, and it fails if the
    # assignment goes. The status itself is pinned end to end on both doors by
    # ``test_step04_events_recorded_at.py:62`` and ``:65``.
    def test_case09e_commencement_downgrade_carries_its_status_as_the_reason(self) -> None:
        from temporal_engine.domain import CommencementEvent, TemporalAxis
        from temporal_engine.query import TemporalQueryEngine
        from temporal_engine.temporal import VersionSelection

        version = self._v2()
        engine = TemporalQueryEngine(
            versions=[version],
            operations=[],
            commencements=[
                CommencementEvent("e1", "p1", LegalDate.unknown(), None, True, "ev", "amd", T1)
            ],
        )
        selection = VersionSelection(
            version=version,
            uncertainty=UncertaintyStatus.EXACT,
            conflict_status=ConflictStatus.NONE,
            legal_date=date(2023, 1, 1),
            transaction_time=None,
            axis=TemporalAxis.LEGAL_VALID_TIME,
            reason="ok",
        )
        result = engine._from_selection("p1", selection, None)
        self.assertEqual(result.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)
        self.assertEqual(result.reason, result.uncertainty.value)

    # CASE 10 (decision §4.4/R1-R3): transaction_time matrix, both paths
    def test_case10a_unknown_recorded_with_transaction_time_downgrades_both(self) -> None:
        v2 = self._v2()
        legacy = self._legacy()  # recorded_at=None (R1)
        txn = datetime(2024, 6, 1, tzinfo=UTC)
        direct = provision_at([v2], "p1", date(2023, 1, 1), transaction_time=txn, operations=[legacy])
        engine = self._engine(v2, legacy).retrieve_provision_as_of("p1", "2023-01-01", transaction_time=txn)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)

    def test_case10b_recorded_after_query_time_exact_both(self) -> None:
        v2 = self._v2()
        legacy = self._legacy(recorded_at=datetime(2025, 1, 1, tzinfo=UTC))  # R2: after t
        txn = datetime(2024, 6, 1, tzinfo=UTC)
        direct = provision_at([v2], "p1", date(2023, 1, 1), transaction_time=txn, operations=[legacy])
        engine = self._engine(v2, legacy).retrieve_provision_as_of("p1", "2023-01-01", transaction_time=txn)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.EXACT)

    def test_case10c_recorded_before_query_time_exact_both(self) -> None:
        v2 = self._v2()
        legacy = self._legacy(recorded_at=datetime(2021, 1, 1, tzinfo=UTC))  # R3 boundary
        txn = datetime(2024, 6, 1, tzinfo=UTC)
        direct = provision_at([v2], "p1", date(2023, 1, 1), transaction_time=txn, operations=[legacy])
        engine = self._engine(v2, legacy).retrieve_provision_as_of("p1", "2023-01-01", transaction_time=txn)
        self.assertEqual(direct.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(engine.uncertainty, UncertaintyStatus.EXACT)

    # CASE 11 (decision §2.5): evidence insufficiency outranks the downgrade
    def test_case11a_evidence_insufficiency_precedes_legacy_direct(self) -> None:
        from dataclasses import replace

        v2 = replace(self._v2(), evidence_ids=("missing-ev",))
        sel = provision_at(
            [v2], "p1", date(2023, 1, 1),
            known_evidence_ids={"other"}, operations=[self._legacy()],
        )
        self.assertEqual(sel.uncertainty, UncertaintyStatus.INSUFFICIENT_EVIDENCE)
        self.assertNotEqual(sel.uncertainty, UncertaintyStatus.PARTIALLY_RECONSTRUCTED)

    def test_case11b_engine_evidence_precedes_legacy(self) -> None:
        v2 = self._v2()
        engine = self._engine(v2, self._legacy(), evidence={})
        result = engine.retrieve_provision_as_of("p1", "2023-01-01")
        self.assertEqual(result.uncertainty, UncertaintyStatus.INSUFFICIENT_EVIDENCE)

    # CASE 12 (decision §5): production call-site audit
    def test_case12_production_selector_calls_must_pass_operations(self) -> None:
        src_root = Path(__file__).resolve().parents[1] / "src" / "temporal_engine"
        self.assertEqual(_audit_selector_calls(src_root), [])


class F6Case12AuditV2(unittest.TestCase):
    """D2b section 5.6 acceptance cases A12-1..A12-7 (synthetic sources)."""

    def _src_root(self) -> Path:
        return Path(__file__).resolve().parents[1] / "src" / "temporal_engine"

    def test_a12_1_import_alias_caught_absolute_and_relative(self) -> None:
        absolute = _selector_call_failures(
            "query_alias.py",
            "from temporal_engine.temporal import version_at as _va\n_va([], None)\n",
        )
        self.assertEqual(len(absolute), 1)
        self.assertIn("query_alias.py:2:", absolute[0])
        self.assertIn("_va", absolute[0])
        self.assertIn("without operations=", absolute[0])
        relative = _selector_call_failures(
            "query_alias.py",
            "from .temporal import provision_at as _p\n_p([], 'p1', None)\n",
        )
        self.assertEqual(len(relative), 1)
        self.assertIn("query_alias.py:2:", relative[0])
        self.assertIn("_p", relative[0])

    def test_a12_2_attribute_call_caught(self) -> None:
        failures = _selector_call_failures(
            "synthetic_attr.py",
            "import temporal_engine.temporal as t\nt.version_at([], None)\n",
        )
        self.assertEqual(len(failures), 1)
        self.assertIn("synthetic_attr.py:2:", failures[0])
        self.assertIn("version_at", failures[0])

    def test_a12_3_getattr_call_caught(self) -> None:
        failures = _selector_call_failures(
            "synthetic_getattr.py",
            'import temporal_engine.temporal as t\ngetattr(t, "instrument_at")([], "i", None)\n',
        )
        self.assertEqual(len(failures), 1)
        self.assertIn("synthetic_getattr.py:2:", failures[0])
        self.assertIn('getattr(t, "instrument_at")', failures[0])

    def test_a12_4_import_alone_is_clean(self) -> None:
        self.assertEqual(
            _selector_call_failures(
                "synthetic_import_only.py",
                "from .temporal import version_at as _va\n",
            ),
            [],
        )
        self.assertEqual(
            _selector_call_failures(
                "synthetic_non_selector_import.py",
                "from .temporal import MIN_TRANSACTION_TIME, is_known\n",
            ),
            [],
        )

    def test_a12_5_alias_with_operations_is_clean(self) -> None:
        self.assertEqual(
            _selector_call_failures(
                "query_alias.py",
                "from temporal_engine.temporal import version_at as _va\n"
                "_va([], None, operations=[])\n",
            ),
            [],
        )

    def test_a12_6_exactly_one_exemption_on_real_tree(self) -> None:
        # Count via the audit's own scan (test-only counter helper), so a
        # second exemption cannot appear without failing here (section 5.4).
        exempted = _audit_exempted_selector_calls(self._src_root())
        self.assertEqual(len(exempted), 1)
        self.assertIn("query.py:99", exempted[0])
        self.assertIn("provision_at", exempted[0])

    def test_a12_7_real_tree_is_green(self) -> None:
        self.assertEqual(_audit_selector_calls(self._src_root()), [])


class F6D2bOperationsNone(unittest.TestCase):
    """D2b sections 4/5.6 D-01 family: operations=None raises ValueError."""

    def _assert_rejected(self, thunk) -> None:
        with self.assertRaises(ValueError) as ctx:
            thunk()
        message = str(ctx.exception)
        self.assertIn("None", message)
        self.assertIn("operations=()", message)

    def test_d01_provision_at_none_raises(self) -> None:
        self._assert_rejected(
            lambda: provision_at([], "p1", date(2023, 1, 1), operations=None)
        )

    def test_d01_version_at_none_raises(self) -> None:
        self._assert_rejected(lambda: version_at([], None, operations=None))

    def test_d01_at_legal_time_none_raises(self) -> None:
        from temporal_engine.temporal import at_legal_time

        self._assert_rejected(lambda: at_legal_time([], None, operations=None))

    def test_d01_instrument_at_none_raises(self) -> None:
        from temporal_engine.temporal import instrument_at

        self._assert_rejected(
            lambda: instrument_at([], "i", None, operations=None)
        )

    def test_d01_engine_operations_none_raises(self) -> None:
        from temporal_engine.query import TemporalQueryEngine

        self._assert_rejected(
            lambda: TemporalQueryEngine(versions=[], operations=None)
        )

    def test_d01_empty_operations_still_return(self) -> None:
        for ops in ((), []):
            sel = provision_at([base()], "p1", date(2023, 1, 1), operations=ops)
            self.assertEqual(sel.uncertainty, UncertaintyStatus.EXACT)

    def test_d01_none_raises_before_any_selection(self) -> None:
        # Empty versions + unknown date would otherwise return an
        # UNKNOWN_EFFECTIVE_DATE selection; the raise must come first.
        self._assert_rejected(lambda: version_at([], None, operations=None))
        self._assert_rejected(lambda: provision_at([], "p1", None, operations=None))


if __name__ == "__main__":
    unittest.main()
