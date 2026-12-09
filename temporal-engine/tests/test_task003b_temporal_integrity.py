"""TASK_003B temporal integrity. SYNTHETIC_NOT_REAL_EGYPTIAN_LAW.

C1 transaction-time reconstruction; no historical rewriting; correction history.
"""
from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from temporal_engine.amendments import replay_amendments
from temporal_engine.domain import (
    AmendmentOperation, AmendmentOperationType, LegalDate, LegalInterval, LegalProvision,
    ProvisionVersion, TransactionInterval, UncertaintyStatus, ValidationStatus,
)
from temporal_engine.storage import SQLiteStorage
from temporal_engine.temporal import provision_at

SYNTHETIC = "SYNTHETIC_NOT_REAL_EGYPTIAN_LAW"
REC = datetime(2024, 6, 1, tzinfo=timezone.utc)
UTC = timezone.utc


def base() -> ProvisionVersion:
    return ProvisionVersion(
        version_id="base", provision_id="p1", original_text=SYNTHETIC + " original", normalized_text="original",
        legal_interval=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()),
        transaction=TransactionInterval(recorded_at=datetime(2019, 1, 1, tzinfo=UTC)), source_id="src", evidence_ids=("ev",),
    )


def op(oid, eff, txt, otype=AmendmentOperationType.REPLACE_TEXT, *, recorded_at=None, corrects_operation_id=None, old_text=None):
    return AmendmentOperation(
        operation_id=oid, operation_type=otype, target_id="p1", source_amendment_id="amd", evidence_id="ev",
        effective_date=LegalDate.known(eff), original_text_reference=None, resulting_text_reference=None,
        old_text=old_text, new_text=txt, validation_status=ValidationStatus.VALID, evidence_ids=("ev",),
        recorded_at=recorded_at, corrects_operation_id=corrects_operation_id,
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

    def test_replay_is_deterministic(self) -> None:
        kwargs = dict(base_versions=[base()], provisions=prov(), recorded_at=T3)
        r1 = replay_amendments(operations=correction_ops(), **kwargs)
        r2 = replay_amendments(operations=list(reversed(correction_ops())), **kwargs)
        self.assertEqual(r1.versions, r2.versions)
        self.assertEqual(r1.provision("p1").original_text, r2.provision("p1").original_text)


if __name__ == "__main__":
    unittest.main()
