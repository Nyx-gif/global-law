"""TASK_003B temporal integrity. SYNTHETIC_NOT_REAL_EGYPTIAN_LAW.

C1 transaction-time reconstruction; no historical rewriting; correction history.
"""
from __future__ import annotations

import unittest
from datetime import date, datetime, timedelta, timezone

from temporal_engine.amendments import replay_amendments
from temporal_engine.domain import (
    AmendmentOperation, AmendmentOperationType, LegalDate, LegalInterval, LegalProvision,
    ProvisionVersion, TransactionInterval, UncertaintyStatus, ValidationStatus,
)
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


def op(oid, eff, txt, otype=AmendmentOperationType.REPLACE_TEXT):
    return AmendmentOperation(
        operation_id=oid, operation_type=otype, target_id="p1", source_amendment_id="amd", evidence_id="ev",
        effective_date=LegalDate.known(eff), original_text_reference=None, resulting_text_reference=None,
        new_text=txt, validation_status=ValidationStatus.VALID, evidence_ids=("ev",),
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


if __name__ == "__main__":
    unittest.main()
