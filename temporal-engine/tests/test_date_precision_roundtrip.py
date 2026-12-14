"""DatePrecision round-trip regression tests (OD-TIME / TASK 003-A Phase 04).

Precision, uncertainty and original text must survive storage and reload
verbatim.  No fake Jan-1 dates, no forced DAY precision, no unknown date
silently converted to a concrete value.
"""
from __future__ import annotations

import unittest
from datetime import date, datetime, timezone

from temporal_engine.domain import (
    AmendmentOperation,
    AmendmentOperationType,
    DateKnowledge,
    DatePrecision,
    EvidenceRecord,
    EvidenceVerificationStatus,
    HumanReviewStatus,
    LegalDate,
    LegalInterval,
    ProvisionVersion,
    TransactionInterval,
)
from temporal_engine.storage import SQLiteStorage
from temporal_engine.temporal import compare_legal_dates, is_known

SOURCE = "synthetic-source"
EVIDENCE_ID = "synthetic-evidence"
PROVISION = "p1"
NOW = datetime(2024, 1, 1, tzinfo=timezone.utc)


def evidence() -> EvidenceRecord:
    return EvidenceRecord(
        evidence_id=EVIDENCE_ID,
        source_id=SOURCE,
        source_reference="synthetic",
        original_source_reference="synthetic",
        document_hash="0" * 64,
        page_or_article_location=None,
        extracted_text_reference=None,
        acquisition_timestamp=NOW,
        source_version="synthetic-v1",
        evidence_verification_status=EvidenceVerificationStatus.VERIFIED,
        human_review_status=HumanReviewStatus.REVIEWED,
    )


def version_with(start: LegalDate, end: LegalDate) -> ProvisionVersion:
    return ProvisionVersion(
        version_id="v-precision",
        provision_id=PROVISION,
        original_text="synthetic",
        normalized_text="synthetic",
        legal_interval=LegalInterval(start=start, end=end),
        transaction=TransactionInterval(recorded_at=NOW),
        source_id=SOURCE,
        evidence_ids=(EVIDENCE_ID,),
    )


def operation_with(effective: LegalDate, new_effective: LegalDate | None = None) -> AmendmentOperation:
    return AmendmentOperation(
        operation_id="op-precision",
        operation_type=AmendmentOperationType.SET_EFFECTIVE_DATE,
        target_id=PROVISION,
        source_amendment_id="synthetic-amendment",
        evidence_id=EVIDENCE_ID,
        effective_date=effective,
        original_text_reference="synthetic-original",
        resulting_text_reference="synthetic-result",
        new_effective_date=new_effective,
        evidence_ids=(EVIDENCE_ID,),
    )


class StorageFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.storage = SQLiteStorage(":memory:")
        self.storage.connection.execute("INSERT INTO jurisdictions(jurisdiction_id, name, level) VALUES ('synthetic-jurisdiction', 'Synthetic', 'COUNTRY')")
        self.storage.connection.execute(
            "INSERT INTO sources(source_id, source_name, source_owner, source_url_or_location, source_type, jurisdiction_id, license_or_rights_status, verification_status) VALUES ('synthetic-source', 'Synthetic', 'Synthetic', 'synthetic', 'SYNTHETIC', 'synthetic-jurisdiction', 'RIGHTS_UNKNOWN', 'UNVERIFIED')"
        )
        self.storage.connection.execute("INSERT INTO legal_instruments(instrument_id, jurisdiction_id, instrument_type, title, language) VALUES ('synthetic-instrument', 'synthetic-jurisdiction', 'OTHER', 'Synthetic', 'UNKNOWN')")
        self.storage.connection.execute("INSERT INTO legal_provisions(provision_id, instrument_id, provision_label, provision_type) VALUES ('p1', 'synthetic-instrument', 'Section 1', 'SECTION')")
        self.storage.connection.execute(
            "INSERT INTO amendment_instruments(amendment_id, jurisdiction_id, title, source_id, amendment_type) VALUES ('synthetic-amendment', 'synthetic-jurisdiction', 'Synthetic', 'synthetic-source', 'AMENDMENT')"
        )
        self.storage.connection.execute(
            "INSERT INTO evidence(evidence_id, source_id, source_reference, original_source_reference, document_hash, acquisition_timestamp, evidence_verification_status, human_review_status) VALUES ('synthetic-evidence', 'synthetic-source', 'synthetic', 'synthetic', '0000000000000000000000000000000000000000000000000000000000000000', '2024-01-01T00:00:00+00:00', 'VERIFIED', 'REVIEWED')"
        )
        self.storage.connection.commit()

    def tearDown(self) -> None:
        self.storage.close()


class ProvisionVersionPrecisionTests(StorageFixture):
    def test_month_and_year_precision_round_trip(self) -> None:
        start = LegalDate.known(date(2024, 5, 15), precision=DatePrecision.MONTH, original_text="15 May 2024")
        end = LegalDate.known(date(2030, 1, 1), precision=DatePrecision.YEAR, original_text="2030")
        stored = version_with(start, end)
        self.storage.append_provision_version(stored)
        loaded = self.storage.list_provision_versions(PROVISION)[0]
        got_start = loaded.legal_interval.start
        got_end = loaded.legal_interval.end
        self.assertEqual(got_start.precision, DatePrecision.MONTH)
        self.assertEqual(got_start.value, date(2024, 5, 15))
        self.assertEqual(got_start.original_text, "15 May 2024")
        self.assertEqual(got_end.precision, DatePrecision.YEAR)
        self.assertEqual(got_end.value, date(2030, 1, 1))
        self.assertEqual(got_end.original_text, "2030")

    def test_unknown_date_round_trips_without_fake_value(self) -> None:
        start = LegalDate.unknown(original_text="date not stated", uncertainty="text silent")
        stored = version_with(start, LegalDate.not_applicable())
        self.storage.append_provision_version(stored)
        loaded = self.storage.list_provision_versions(PROVISION)[0]
        got = loaded.legal_interval.start
        self.assertIsNone(got.value)
        self.assertEqual(got.precision, DatePrecision.UNKNOWN)
        self.assertEqual(got.knowledge, DateKnowledge.UNKNOWN)
        self.assertEqual(got.uncertainty, "text silent")
        self.assertEqual(got.original_text, "date not stated")
        self.assertFalse(is_known(got))

    def test_not_applicable_end_round_trips(self) -> None:
        stored = version_with(LegalDate.known(date(2024, 1, 1)), LegalDate.not_applicable())
        self.storage.append_provision_version(stored)
        loaded = self.storage.list_provision_versions(PROVISION)[0]
        got_end = loaded.legal_interval.end
        self.assertEqual(got_end.knowledge, DateKnowledge.NOT_APPLICABLE)
        self.assertIsNone(got_end.value)
        self.assertEqual(got_end.precision, DatePrecision.UNKNOWN)

    def test_uncertainty_round_trips(self) -> None:
        start = LegalDate(
            value=date(2024, 2, 1),
            precision=DatePrecision.MONTH,
            knowledge=DateKnowledge.CONDITIONAL,
            uncertainty="subject to ratification",
            original_text="February 2024",
        )
        stored = version_with(start, LegalDate.not_applicable())
        self.storage.append_provision_version(stored)
        loaded = self.storage.list_provision_versions(PROVISION)[0]
        got = loaded.legal_interval.start
        self.assertEqual(got.knowledge, DateKnowledge.CONDITIONAL)
        self.assertEqual(got.uncertainty, "subject to ratification")
        self.assertEqual(got.precision, DatePrecision.MONTH)

    def test_legacy_null_precision_columns_reconstruct_conservatively(self) -> None:
        # Simulate a row written before precision columns existed (NULL).
        self.storage.connection.execute(
            """
            INSERT INTO provision_versions(
                version_id, provision_id, original_text, normalized_text,
                legal_start, legal_end, legal_start_inclusive, legal_end_inclusive,
                legal_start_knowledge, legal_end_knowledge,
                legal_start_precision, legal_end_precision,
                transaction_recorded_at, source_id, evidence_ids, unknown_fields,
                variant_kind, repealed
            ) VALUES ('legacy', 'p1', 'synthetic', 'synthetic',
                      '2024-03-04', NULL, 1, 0, 'KNOWN', 'NOT_APPLICABLE',
                      NULL, NULL, '2024-01-01T00:00:00+00:00', 'synthetic-source',
                      '[]', '[]', 'RETAIN_INDEFINITE', 0)
            """
        )
        self.storage.connection.commit()
        loaded = next(v for v in self.storage.list_provision_versions(PROVISION) if v.version_id == "legacy")
        self.assertEqual(loaded.legal_interval.start.precision, DatePrecision.DAY)
        self.assertEqual(loaded.legal_interval.start.value, date(2024, 3, 4))
        self.assertEqual(loaded.legal_interval.end.precision, DatePrecision.UNKNOWN)
        self.assertIsNone(loaded.legal_interval.end.value)


class AmendmentOperationPrecisionTests(StorageFixture):
    def test_effective_date_month_precision_round_trip(self) -> None:
        effective = LegalDate.known(date(2024, 7, 1), precision=DatePrecision.MONTH, original_text="July 2024")
        self.storage.append_amendment_operation(operation_with(effective))
        loaded = self.storage.list_amendment_operations(PROVISION)[0]
        got = loaded.effective_date
        self.assertEqual(got.precision, DatePrecision.MONTH)
        self.assertEqual(got.value, date(2024, 7, 1))
        self.assertEqual(got.original_text, "July 2024")
        self.assertEqual(got.knowledge, DateKnowledge.KNOWN)

    def test_year_precision_effective_date_round_trip(self) -> None:
        effective = LegalDate.known(date(2025, 1, 1), precision=DatePrecision.YEAR, original_text="2025")
        self.storage.append_amendment_operation(operation_with(effective))
        loaded = self.storage.list_amendment_operations(PROVISION)[0]
        self.assertEqual(loaded.effective_date.precision, DatePrecision.YEAR)

    def test_unknown_effective_date_round_trips_without_value(self) -> None:
        effective = LegalDate.unknown(original_text="not stated", uncertainty="silent")
        self.storage.append_amendment_operation(operation_with(effective))
        loaded = self.storage.list_amendment_operations(PROVISION)[0]
        got = loaded.effective_date
        self.assertIsNone(got.value)
        self.assertEqual(got.precision, DatePrecision.UNKNOWN)
        self.assertEqual(got.knowledge, DateKnowledge.UNKNOWN)
        self.assertEqual(got.uncertainty, "silent")
        self.assertEqual(got.original_text, "not stated")

    def test_new_effective_date_not_forced_to_known(self) -> None:
        # A conditional new effective date must not become a known DAY date.
        new_effective = LegalDate(
            value=None,
            precision=DatePrecision.UNKNOWN,
            knowledge=DateKnowledge.CONDITIONAL,
            uncertainty="pending regulation",
            original_text="to be notified",
        )
        effective = LegalDate.known(date(2024, 1, 1))
        self.storage.append_amendment_operation(operation_with(effective, new_effective))
        loaded = self.storage.list_amendment_operations(PROVISION)[0]
        got = loaded.new_effective_date
        self.assertIsNotNone(got)
        assert got is not None
        self.assertEqual(got.knowledge, DateKnowledge.CONDITIONAL)
        self.assertIsNone(got.value)
        self.assertEqual(got.precision, DatePrecision.UNKNOWN)
        self.assertEqual(got.uncertainty, "pending regulation")
        self.assertEqual(got.original_text, "to be notified")

    def test_new_effective_date_month_precision_round_trip(self) -> None:
        new_effective = LegalDate.known(date(2026, 3, 1), precision=DatePrecision.MONTH, original_text="March 2026")
        effective = LegalDate.known(date(2024, 1, 1))
        self.storage.append_amendment_operation(operation_with(effective, new_effective))
        loaded = self.storage.list_amendment_operations(PROVISION)[0]
        got = loaded.new_effective_date
        assert got is not None
        self.assertEqual(got.precision, DatePrecision.MONTH)
        self.assertEqual(got.value, date(2026, 3, 1))
        self.assertEqual(got.original_text, "March 2026")

    def test_absent_new_effective_date_stays_none(self) -> None:
        effective = LegalDate.known(date(2024, 1, 1))
        self.storage.append_amendment_operation(operation_with(effective))
        loaded = self.storage.list_amendment_operations(PROVISION)[0]
        self.assertIsNone(loaded.new_effective_date)

    def test_no_fake_jan1_for_unknown_round_trip(self) -> None:
        effective = LegalDate.unknown()
        self.storage.append_amendment_operation(operation_with(effective))
        loaded = self.storage.list_amendment_operations(PROVISION)[0]
        self.assertNotEqual(loaded.effective_date.value, date(1, 1, 1))
        self.assertNotEqual(loaded.effective_date.value, date(2024, 1, 1))
        self.assertIsNone(loaded.effective_date.value)


class OrderingAfterRoundTripTests(StorageFixture):
    def test_compare_unknown_returns_none_after_reload(self) -> None:
        unknown = LegalDate.unknown(original_text="silent")
        self.storage.append_amendment_operation(operation_with(unknown))
        loaded = self.storage.list_amendment_operations(PROVISION)[0]
        other = LegalDate.known(date(2024, 1, 1))
        self.assertIsNone(compare_legal_dates(loaded.effective_date, other))
        self.assertIsNone(compare_legal_dates(other, loaded.effective_date))

    def test_month_precision_date_still_comparable_after_reload(self) -> None:
        month = LegalDate.known(date(2024, 5, 1), precision=DatePrecision.MONTH)
        self.storage.append_amendment_operation(operation_with(month))
        loaded = self.storage.list_amendment_operations(PROVISION)[0]
        # H4: a month-precision date is a range, so its relation to a day inside
        # that month is indeterminate; it is still before the next month.
        self.assertIsNone(compare_legal_dates(loaded.effective_date, LegalDate.known(date(2024, 5, 1))))
        self.assertEqual(compare_legal_dates(loaded.effective_date, LegalDate.known(date(2024, 6, 1))), -1)

    def test_conflicting_date_stays_indeterminate_after_reload(self) -> None:
        conflicting = LegalDate(
            value=None,
            precision=DatePrecision.UNKNOWN,
            knowledge=DateKnowledge.CONFLICTING,
            original_text="two sources differ",
        )
        self.storage.append_amendment_operation(operation_with(conflicting))
        loaded = self.storage.list_amendment_operations(PROVISION)[0]
        self.assertEqual(loaded.effective_date.knowledge, DateKnowledge.CONFLICTING)
        self.assertIsNone(compare_legal_dates(loaded.effective_date, LegalDate.known(date(2024, 1, 1))))


if __name__ == "__main__":
    unittest.main()
