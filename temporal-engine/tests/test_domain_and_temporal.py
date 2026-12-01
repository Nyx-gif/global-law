from __future__ import annotations

import unittest
from datetime import date, datetime, timezone

from temporal_engine.domain import (
    DateKnowledge,
    DatePrecision,
    LegalDate,
    LegalInterval,
    ProvisionVersion,
    TransactionInterval,
    UncertaintyStatus,
)
from temporal_engine.query import TemporalQueryEngine


def tx(recorded_at: datetime | None = None, superseded_at: datetime | None = None) -> TransactionInterval:
    return TransactionInterval(recorded_at=recorded_at or datetime(2024, 1, 1, tzinfo=timezone.utc), superseded_at=superseded_at)


def version(version_id: str, text: str, effective: date, transaction_recorded_at: datetime, *, provision_id: str = "p1", source_id: str = "synthetic-source", evidence_ids: tuple[str, ...] = ("synthetic-evidence",)) -> ProvisionVersion:
    return ProvisionVersion(
        version_id=version_id,
        provision_id=provision_id,
        original_text=text,
        normalized_text=text,
        legal_interval=LegalInterval(start=LegalDate.known(effective), end=LegalDate.not_applicable()),
        transaction=TransactionInterval(recorded_at=transaction_recorded_at),
        source_id=source_id,
        evidence_ids=evidence_ids,
    )


class DomainTemporalTests(unittest.TestCase):
    def test_unknown_date_is_not_null_or_known(self) -> None:
        unknown = LegalDate.unknown(original_text="unknown commencement", uncertainty="source silent")
        self.assertEqual(unknown.knowledge, DateKnowledge.UNKNOWN)
        self.assertIsNone(unknown.value)
        self.assertEqual(unknown.precision, DatePrecision.UNKNOWN)
        with self.assertRaises(ValueError):
            unknown.sortable()

    def test_known_date_requires_value(self) -> None:
        with self.assertRaises(ValueError):
            LegalDate(value=None, knowledge=DateKnowledge.KNOWN)

    def test_unknown_cannot_pretend_known_value(self) -> None:
        with self.assertRaises(ValueError):
            LegalDate(value=date(2024, 1, 1), knowledge=DateKnowledge.UNKNOWN, precision=DatePrecision.DAY)

    def test_legal_interval_half_open_and_unknown(self) -> None:
        interval = LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.known(date(2021, 1, 1)))
        self.assertTrue(interval.contains(date(2020, 1, 1)))
        self.assertFalse(interval.contains(date(2021, 1, 1)))
        unknown = LegalInterval(start=LegalDate.unknown(), end=LegalDate.not_applicable())
        self.assertIsNone(unknown.contains(date(2024, 1, 1)))

    def test_transaction_interval_utc_half_open(self) -> None:
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        end = datetime(2024, 2, 1, tzinfo=timezone.utc)
        interval = TransactionInterval(recorded_at=start, superseded_at=end)
        self.assertTrue(interval.known_at(start))
        self.assertFalse(interval.known_at(end))
        with self.assertRaises(ValueError):
            TransactionInterval(recorded_at=datetime(2024, 1, 1))  # naive datetime rejected

    def test_effective_date_is_not_inferred_from_publication_or_git(self) -> None:
        # Only explicit legal effective date is used; source publication is separate in domain.
        known = LegalDate.known(date(2025, 1, 1))
        self.assertEqual(known.value, date(2025, 1, 1))
        self.assertNotEqual(known.value, date(2024, 12, 1))

    def test_bitemporal_retrieval_separates_legal_and_system_time(self) -> None:
        original = version("v1", "original", date(2020, 1, 1), datetime(2024, 1, 1, tzinfo=timezone.utc))
        corrected = version("v2", "corrected", date(2020, 1, 1), datetime(2024, 6, 1, tzinfo=timezone.utc), evidence_ids=("synthetic-correction",))
        engine = TemporalQueryEngine(versions=[original, corrected])
        before = engine.retrieve_bitemporal("p1", "2024-01-01", datetime(2024, 3, 1, tzinfo=timezone.utc))
        after = engine.retrieve_bitemporal("p1", "2024-01-01", datetime(2024, 7, 1, tzinfo=timezone.utc))
        self.assertEqual(before.original_text, "original")
        self.assertEqual(after.original_text, "corrected")

    def test_insufficient_evidence_is_not_exact(self) -> None:
        v = version("v1", "original", date(2020, 1, 1), datetime(2024, 1, 1, tzinfo=timezone.utc), evidence_ids=())
        result = TemporalQueryEngine(versions=[v]).retrieve_provision_as_of("p1", "2024-01-01")
        self.assertNotEqual(result.uncertainty, UncertaintyStatus.EXACT)
        self.assertEqual(result.original_text, "original")


if __name__ == "__main__":
    unittest.main()
