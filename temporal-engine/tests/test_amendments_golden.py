from __future__ import annotations

import unittest
from datetime import date, datetime, timezone

from temporal_engine.amendments import replay_amendments
from temporal_engine.domain import (
    AmendmentOperation,
    AmendmentOperationType,
    EvidenceVerificationStatus,
    HumanReviewStatus,
    EvidenceRecord,
    LegalDate,
    LegalInterval,
    LegalProvision,
    ProvisionVersion,
    TransactionInterval,
    UncertaintyStatus,
    ValidationStatus,
)

SYNTHETIC = "SYNTHETIC_NOT_REAL_EGYPTIAN_LAW"
SOURCE = "synthetic-source"
EVIDENCE_ID = "synthetic-evidence"
AMENDMENT = "synthetic-amendment"
PROVISION = "p1"


def base(text: str = "original text", *, provision_id: str = PROVISION) -> ProvisionVersion:
    return ProvisionVersion(
        version_id="base",
        provision_id=provision_id,
        original_text=text,
        normalized_text=text,
        legal_interval=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()),
        transaction=TransactionInterval(recorded_at=datetime(2024, 1, 1, tzinfo=timezone.utc)),
        source_id=SOURCE,
        evidence_ids=(EVIDENCE_ID,),
    )


def provision() -> LegalProvision:
    return LegalProvision(provision_id=PROVISION, instrument_id="synthetic-instrument", provision_label="Section 1", provision_number="1", provision_type="SECTION")


def evidence() -> EvidenceRecord:
    return EvidenceRecord(
        evidence_id=EVIDENCE_ID,
        source_id=SOURCE,
        source_reference="synthetic",
        original_source_reference="synthetic",
        document_hash="0" * 64,
        page_or_article_location="synthetic",
        extracted_text_reference="synthetic",
        acquisition_timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
        source_version="synthetic",
        evidence_verification_status=EvidenceVerificationStatus.VERIFIED,
        human_review_status=HumanReviewStatus.REVIEWED,
    )


def op(operation_id: str, operation_type: AmendmentOperationType, *, effective: date = date(2022, 1, 1), old_text: str | None = None, new_text: str | None = None, insert_text: str | None = None, delete_text: str | None = None, target: str = PROVISION, **kwargs: object) -> AmendmentOperation:
    return AmendmentOperation(
        operation_id=operation_id,
        operation_type=operation_type,
        target_id=target,
        source_amendment_id=AMENDMENT,
        evidence_id=EVIDENCE_ID,
        effective_date=LegalDate.known(effective),
        original_text_reference="synthetic-original",
        resulting_text_reference="synthetic-result",
        old_text=old_text,
        new_text=new_text,
        insert_text=insert_text,
        delete_text=delete_text,
        evidence_ids=(EVIDENCE_ID,),
        validation_status=ValidationStatus.VALID,
        **kwargs,  # type: ignore[arg-type]
    )


class AmendmentReplayTests(unittest.TestCase):
    def replay(self, operations: list[AmendmentOperation], base_text: str = "original text") -> object:
        return replay_amendments(base_versions=[base(base_text)], operations=operations, provisions=[provision()], evidence=[evidence()], recorded_at=datetime(2024, 1, 1, tzinfo=timezone.utc))

    def test_original_no_amendment(self) -> None:
        result = self.replay([])
        p = result.provision(PROVISION)  # type: ignore[attr-defined]
        self.assertEqual(p.original_text, "original text")
        self.assertFalse(p.repealed)

    def test_replace_text(self) -> None:
        result = self.replay([op("replace", AmendmentOperationType.REPLACE_TEXT, old_text="original", new_text="revised")])
        self.assertEqual(result.provision(PROVISION).original_text, "revised text")  # type: ignore[attr-defined]

    def test_insert_text(self) -> None:
        result = self.replay([op("insert", AmendmentOperationType.INSERT_TEXT, insert_text=" added")])
        self.assertIn("added", result.provision(PROVISION).original_text)  # type: ignore[attr-defined]

    def test_delete_text(self) -> None:
        result = self.replay([op("delete", AmendmentOperationType.DELETE_TEXT, delete_text="original ")])
        self.assertNotIn("original", result.provision(PROVISION).original_text)  # type: ignore[attr-defined]

    def test_full_repeal(self) -> None:
        result = self.replay([op("repeal", AmendmentOperationType.REPEAL_PROVISION)])
        self.assertTrue(result.provision(PROVISION).repealed)  # type: ignore[attr-defined]

    def test_partial_repeal(self) -> None:
        result = self.replay([op("partial-repeal", AmendmentOperationType.DELETE_TEXT, delete_text="original ")])
        p = result.provision(PROVISION)  # type: ignore[attr-defined]
        self.assertEqual(p.original_text, "text")
        self.assertFalse(p.repealed)

    def test_multiple_chronological_amendments(self) -> None:
        operations = [
            op("a1", AmendmentOperationType.REPLACE_TEXT, effective=date(2021, 1, 1), old_text="original", new_text="v1", legal_order=1),
            op("a2", AmendmentOperationType.REPLACE_TEXT, effective=date(2022, 1, 1), old_text="v1", new_text="v2", legal_order=1),
        ]
        result = self.replay(operations)
        self.assertEqual(result.provision(PROVISION).original_text, "v2 text")  # type: ignore[attr-defined]

    def test_invalid_target_not_silently_dropped(self) -> None:
        result = self.replay([op("bad", AmendmentOperationType.REPLACE_TEXT, target="missing", old_text="x", new_text="y")])
        self.assertTrue(result.invalid)  # type: ignore[attr-defined]
        self.assertTrue(any(a.operation_id == "bad" for a in result.invalid))  # type: ignore[attr-defined]

    def test_missing_baseline_text_not_fabricated(self) -> None:
        result = replay_amendments(base_versions=[], operations=[op("x", AmendmentOperationType.REPLACE_TEXT, old_text="original", new_text="revised")], provisions=[provision()], evidence=[evidence()])
        self.assertTrue(result.invalid or result.unresolved)  # type: ignore[attr-defined]

    def test_unknown_effective_date_not_applied(self) -> None:
        unknown = AmendmentOperation(
            operation_id="unknown-date",
            operation_type=AmendmentOperationType.REPLACE_TEXT,
            target_id=PROVISION,
            source_amendment_id=AMENDMENT,
            evidence_id=EVIDENCE_ID,
            effective_date=LegalDate.unknown(original_text="unknown"),
            original_text_reference="synthetic",
            resulting_text_reference="synthetic",
            old_text="original",
            new_text="revised",
            evidence_ids=(EVIDENCE_ID,),
        )
        result = self.replay([unknown])
        self.assertEqual(result.provision(PROVISION).original_text, "original text")  # type: ignore[attr-defined]
        self.assertTrue(any(a.operation_id == "unknown-date" and a.status.value == "NOT_APPLIED_UNKNOWN_DATE" for a in result.applications))  # type: ignore[attr-defined]
        self.assertNotEqual(result.uncertainty, UncertaintyStatus.EXACT)  # type: ignore[attr-defined]

    def test_conflicting_sources_not_silently_resolved(self) -> None:
        operations = [
            op("a", AmendmentOperationType.REPLACE_TEXT, old_text="original", new_text="version-a"),
            op("b", AmendmentOperationType.REPLACE_TEXT, old_text="original", new_text="version-b"),
        ]
        result = self.replay(operations)
        self.assertTrue(result.conflicting or result.conflicts)  # type: ignore[attr-defined]

    def test_correction_of_previous_amendment(self) -> None:
        original = op("a1", AmendmentOperationType.REPLACE_TEXT, old_text="original", new_text="wrong")
        correction = op("fix", AmendmentOperationType.CORRECT_PREVIOUS_AMENDMENT, corrects_operation_id="a1", new_text="corrected", old_text="original", effective=date(2023, 1, 1))
        result = self.replay([original, correction])
        self.assertIn("corrected", result.provision(PROVISION).original_text)  # type: ignore[attr-defined]
        self.assertTrue(result.corrections)  # type: ignore[attr-defined]

    def test_deterministic_replay(self) -> None:
        operations = [op("a1", AmendmentOperationType.REPLACE_TEXT, old_text="original", new_text="v1")]
        r1 = self.replay(operations)
        r2 = self.replay(list(reversed(operations)))
        self.assertEqual(r1.provision(PROVISION).original_text, r2.provision(PROVISION).original_text)  # type: ignore[attr-defined]
        self.assertEqual(r1.versions, r2.versions)  # type: ignore[attr-defined]


if __name__ == "__main__":
    unittest.main()
