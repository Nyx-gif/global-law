from __future__ import annotations

import json
import unittest
from dataclasses import replace
from datetime import date, datetime, timezone

from temporal_engine.api import API_VERSION, AllowAllAuthorizationExtension, ApiService, AuthContext, Page, openapi_document
from temporal_engine.citations import CitationResolutionEngine
from temporal_engine.domain import (
    EvidenceVerificationStatus,
    EvidenceRecord,
    HumanReviewStatus,
    LegalCitation,
    LegalDate,
    LegalInstrument,
    LegalInstrumentType,
    LegalInterval,
    ProvisionVersion,
    TransactionInterval,
    UncertaintyStatus,
)
from temporal_engine.query import TemporalQueryEngine

SYNTHETIC = "SYNTHETIC_NOT_REAL_EGYPTIAN_LAW"


def version(version_id: str, text: str, effective: date, recorded_at: datetime) -> ProvisionVersion:
    return ProvisionVersion(
        version_id=version_id,
        provision_id="p1",
        original_text=text,
        normalized_text=text,
        legal_interval=LegalInterval(start=LegalDate.known(effective), end=LegalDate.not_applicable()),
        transaction=TransactionInterval(recorded_at=recorded_at),
        source_id="synthetic-source",
        evidence_ids=("synthetic-evidence",),
    )


class QueryApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.evidence = EvidenceRecord(
            evidence_id="synthetic-evidence",
            source_id="synthetic-source",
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
        self.v1 = version("v1", "original", date(2020, 1, 1), datetime(2024, 1, 1, tzinfo=timezone.utc))
        self.v2 = version("v2", "revised", date(2022, 1, 1), datetime(2024, 1, 1, tzinfo=timezone.utc))
        self.engine = TemporalQueryEngine(versions=[self.v1, self.v2], evidence={"synthetic-evidence": self.evidence})

    def test_historical_retrieval_and_source_evidence(self) -> None:
        result = self.engine.retrieve_provision_as_of("p1", "2021-01-01")
        self.assertEqual(result.original_text, "original")
        self.assertTrue(result.has_provenance)
        provenance = self.engine.provenance(result.version)  # type: ignore[arg-type]
        self.assertEqual(provenance.legal_interpretation_status, "NOT_DETERMINED")
        self.assertEqual(provenance.legal_effect_status, "NOT_DETERMINED")
        self.assertIn("checksum alone", provenance.note)

    def test_compare_versions(self) -> None:
        comparison = self.engine.compare("p1", "2021-01-01", "2023-01-01")
        self.assertTrue(comparison.text_changed)
        self.assertIn("revised", comparison.original_text_b or "")

    def test_missing_registry_evidence_is_not_exact(self) -> None:
        missing_evidence_version = replace(self.v1, evidence_ids=("missing-evidence",))
        engine = TemporalQueryEngine(
            versions=[missing_evidence_version],
            evidence={"synthetic-evidence": self.evidence},
        )
        result = engine.retrieve_provision_as_of("p1", "2021-01-01")
        self.assertEqual(result.uncertainty, UncertaintyStatus.INSUFFICIENT_EVIDENCE)

    def test_legacy_unknown_recorded_operation_downgrades_query(self) -> None:
        from temporal_engine.domain import AmendmentOperation, AmendmentOperationType, ValidationStatus

        legacy_op = AmendmentOperation(
            operation_id="legacy", operation_type=AmendmentOperationType.REPLACE_TEXT, target_id="p1",
            source_amendment_id="synthetic-amendment", evidence_id="synthetic-evidence",
            effective_date=LegalDate.known(date(2021, 1, 1)), original_text_reference="synthetic",
            resulting_text_reference="synthetic", old_text="original", new_text="v1",
            validation_status=ValidationStatus.VALID, evidence_ids=("synthetic-evidence",),
        )
        engine = TemporalQueryEngine(
            versions=[self.v2], operations=[legacy_op], evidence={"synthetic-evidence": self.evidence}
        )
        result = engine.retrieve_provision_as_of("p1", "2023-01-01")
        self.assertNotEqual(result.uncertainty, UncertaintyStatus.EXACT)

    def test_explicitly_empty_evidence_registry_is_not_exact(self) -> None:
        engine = TemporalQueryEngine(versions=[self.v1], evidence={})
        result = engine.retrieve_provision_as_of("p1", "2021-01-01")
        self.assertEqual(result.uncertainty, UncertaintyStatus.INSUFFICIENT_EVIDENCE)

    def test_unknown_propagates(self) -> None:
        result = self.engine.retrieve_provision_as_of("missing", "2024-01-01")
        self.assertNotEqual(result.uncertainty, UncertaintyStatus.EXACT)
        self.assertIsNone(result.original_text)

    def test_citation_resolution_does_not_invent_targets(self) -> None:
        engine = CitationResolutionEngine(known_provision_ids={"p1"}, known_instrument_ids={"i1"})
        resolved = engine.resolve(LegalCitation(citation_id="c1", source_provision_id="p1", target_provision_id="p1", target_instrument_id=None, citation_text="synthetic", citation_type="INTERNAL", resolution_status=UncertaintyStatus.INSUFFICIENT_EVIDENCE))
        self.assertEqual(resolved.resolution_status, UncertaintyStatus.EXACT)
        unresolved = engine.resolve(LegalCitation(citation_id="c2", source_provision_id="p1", target_provision_id="missing", target_instrument_id=None, citation_text="synthetic", citation_type="INTERNAL", resolution_status=UncertaintyStatus.INSUFFICIENT_EVIDENCE))
        self.assertEqual(unresolved.resolution_status, UncertaintyStatus.UNRESOLVED_AMENDMENT)

    def test_api_versioned_contract_and_openapi(self) -> None:
        instrument = LegalInstrument(instrument_id="i1", jurisdiction_id="synthetic-jurisdiction", instrument_type=LegalInstrumentType.LEGISLATION, title="Synthetic", source_ids=("synthetic-source",))
        # Test-only allow-all authorizer, injected explicitly; never implicit.
        service = ApiService(self.engine, authorizer=AllowAllAuthorizationExtension(), instruments=[instrument])
        ctx = AuthContext(actor="synthetic-test")
        self.assertEqual(service.retrieve_legal_instrument("i1", ctx).data, instrument)
        response = service.retrieve_legal_provision("p1", "2021-01-01", context=ctx)
        self.assertEqual(response.api_version, API_VERSION)
        self.assertTrue(response.evidence_ids)
        doc = openapi_document()
        self.assertEqual(doc["openapi"], "3.1.0")
        self.assertEqual(doc["info"]["version"], API_VERSION)  # type: ignore[index]
        self.assertIn("/v1/provisions/{provision_id}/bitemporal", doc["paths"])  # type: ignore[arg-type]
        self.assertIn("ApiError", doc["components"]["schemas"])  # type: ignore[index]
        json.dumps(doc)

    def test_pagination_and_error_model(self) -> None:
        page = Page(limit=1, offset=0)
        self.assertEqual(len(page.slice([1, 2])), 1)
        with self.assertRaises(ValueError):
            Page(limit=0)
        service = ApiService(self.engine, authorizer=AllowAllAuthorizationExtension())
        unknown = service.retrieve_uncertainty_and_conflict_details("missing", "2024-01-01", context=AuthContext(actor="synthetic-test"))
        self.assertTrue(unknown.errors)


if __name__ == "__main__":
    unittest.main()
