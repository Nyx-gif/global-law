"""Performance/resource-bound regression tests (OD-PERF / TASK 003-A Phase 07).

Pagination must be bounded (limit 1..1000, offset >= 0), document intake must
enforce the size cap, and the engine must not invent numeric scores or
performance claims.  No network, no timing flakiness: pure bound checks.
"""
from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from temporal_engine.api import (
    AllowAllAuthorizationExtension,
    ApiService,
    AuthContext,
    Page,
    openapi_document,
)
from temporal_engine.domain import (
    AmendmentOperation,
    AmendmentOperationType,
    EvidenceRecord,
    EvidenceVerificationStatus,
    HumanReviewStatus,
    LegalDate,
    LegalInterval,
    ProvisionVersion,
    TransactionInterval,
)
from temporal_engine.query import TemporalQueryEngine
from temporal_engine.security import (
    MAX_DOCUMENT_BYTES,
    SizeLimitExceededError,
    enforce_size_limit,
    safe_read_bytes,
)

ENGINE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = ENGINE_DIR.parent

CTX = AuthContext(actor="synthetic-reviewer")
SYNTHETIC_EVIDENCE = EvidenceRecord(
    evidence_id="synthetic-evidence",
    source_id="synthetic-source",
    source_reference="synthetic",
    original_source_reference="synthetic",
    document_hash="0" * 64,
    page_or_article_location=None,
    extracted_text_reference=None,
    acquisition_timestamp=datetime(2024, 1, 1, tzinfo=timezone.utc),
    source_version="synthetic-v1",
    evidence_verification_status=EvidenceVerificationStatus.VERIFIED,
    human_review_status=HumanReviewStatus.REVIEWED,
)


def operation(i: int) -> AmendmentOperation:
    return AmendmentOperation(
        operation_id=f"op-{i}",
        operation_type=AmendmentOperationType.REPLACE_TEXT,
        target_id="p1",
        source_amendment_id="synthetic-amendment",
        evidence_id="synthetic-evidence",
        effective_date=LegalDate.known(date(2021 + i, 1, 1)),
        original_text_reference="synthetic-original",
        resulting_text_reference="synthetic-result",
        old_text=f"synthetic-{i}",
        new_text=f"synthetic-{i + 1}",
        evidence_ids=("synthetic-evidence",),
    )


def engine() -> TemporalQueryEngine:
    versions = [
        ProvisionVersion(
            version_id=f"v{i}",
            provision_id="p1",
            original_text=f"synthetic-{i}",
            normalized_text=f"synthetic-{i}",
            legal_interval=LegalInterval(
                start=LegalDate.known(date(2020, 1, 1)),
                end=LegalDate.not_applicable(),
            ),
            transaction=TransactionInterval(
                recorded_at=datetime(2024, 1, 1, tzinfo=timezone.utc)
            ),
            source_id="synthetic-source",
            evidence_ids=("synthetic-evidence",),
        )
        for i in range(3)
    ]
    return TemporalQueryEngine(
        versions=versions,
        operations=[operation(i) for i in range(5)],
        evidence={"synthetic-evidence": SYNTHETIC_EVIDENCE},
    )


class PaginationBoundsTests(unittest.TestCase):
    def test_limit_bounds(self) -> None:
        Page(limit=1, offset=0)  # lower bound accepted
        Page(limit=1000, offset=0)  # upper bound accepted
        for bad in (0, 1001, -5, 1_000_000):
            with self.assertRaises(ValueError, msg=f"limit={bad}"):
                Page(limit=bad, offset=0)

    def test_offset_bounds(self) -> None:
        Page(limit=50, offset=0)
        Page(limit=50, offset=10_000)
        with self.assertRaises(ValueError):
            Page(limit=50, offset=-1)

    def test_slice_respects_limit(self) -> None:
        items = list(range(10))
        self.assertEqual(Page(limit=3, offset=0).slice(items), (0, 1, 2))
        self.assertEqual(Page(limit=3, offset=2).slice(items), (2, 3, 4))
        self.assertEqual(Page(limit=1000, offset=8).slice(items), (8, 9))

    def test_slice_offset_past_end_is_empty_not_error(self) -> None:
        self.assertEqual(Page(limit=10, offset=100).slice([1, 2]), ())

    def test_paged_endpoint_never_exceeds_limit(self) -> None:
        service = ApiService(engine(), authorizer=AllowAllAuthorizationExtension())
        response = service.retrieve_amendment_history(
            "p1", context=CTX, page=Page(limit=2, offset=0)
        )
        self.assertEqual(len(response.data), 2)  # type: ignore[arg-type]
        full = service.retrieve_amendment_history("p1", context=CTX)
        self.assertGreater(len(full.data), 2)  # type: ignore[arg-type]


class DocumentSizeLimitTests(unittest.TestCase):
    def test_cap_is_25_mib(self) -> None:
        self.assertEqual(MAX_DOCUMENT_BYTES, 25 * 1024 * 1024)

    def test_enforce_size_limit(self) -> None:
        enforce_size_limit(0)
        enforce_size_limit(MAX_DOCUMENT_BYTES)  # exactly at cap: allowed
        with self.assertRaises(SizeLimitExceededError):
            enforce_size_limit(MAX_DOCUMENT_BYTES + 1)
        with self.assertRaises(ValueError):
            enforce_size_limit(-1)

    def test_safe_read_bytes_enforces_custom_max(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "doc.txt"
            path.write_bytes(b"x" * 1024)
            data = safe_read_bytes(path, base_dir=tmp, max_bytes=2048)
            self.assertEqual(len(data), 1024)
            with self.assertRaises(SizeLimitExceededError):
                safe_read_bytes(path, base_dir=tmp, max_bytes=512)

    def test_safe_read_bytes_rejects_oversized_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "big.bin"
            path.write_bytes(b"x" * 4096)
            with self.assertRaises(SizeLimitExceededError):
                safe_read_bytes(path, base_dir=tmp, max_bytes=2048)
            # exactly at the cap is accepted
            exact = Path(tmp) / "exact.bin"
            exact.write_bytes(b"x" * 2048)
            self.assertEqual(len(safe_read_bytes(exact, base_dir=tmp, max_bytes=2048)), 2048)

    def test_openapi_documents_page_bounds(self) -> None:
        doc = openapi_document()
        page_schema = doc["components"]["schemas"]["Page"]  # type: ignore[index]
        limit_schema = page_schema["properties"]["limit"]  # type: ignore[index]
        self.assertEqual(limit_schema["minimum"], 1)
        self.assertEqual(limit_schema["maximum"], 1000)
        self.assertEqual(limit_schema["default"], 50)


class NoInventedScoresTests(unittest.TestCase):
    """OD-PERF-001: no fabricated numeric scores or SLA claims."""

    def test_openapi_makes_no_performance_claims(self) -> None:
        doc = openapi_document()
        text = str(doc).lower()
        for needle in ("latency", "throughput", "qps", "sla", "p99"):
            self.assertNotIn(needle, text, f"performance claim {needle!r} found")

    def test_query_results_carry_uncertainty_not_scores(self) -> None:
        service = ApiService(engine(), authorizer=AllowAllAuthorizationExtension())
        response = service.retrieve_amendment_history("p1", context=CTX)
        payload = str(response.data).lower()
        for needle in ("score", "confidence", "relevance"):
            self.assertNotIn(needle, payload, f"invented score {needle!r} found")

    def test_phase_docs_make_no_performance_claims(self) -> None:
        docs_dir = REPO_ROOT / "TASK_003_A"
        if not docs_dir.exists():
            self.skipTest("TASK_003_A docs not present")
        for path in sorted(docs_dir.glob("*.md")):
            if path.name == "07_PERFORMANCE.md":
                continue  # this document records measured runtimes explicitly
            text = path.read_text(encoding="utf-8").lower()
            for needle in ("99.9%", "sub-second", " qps", "p99"):
                self.assertNotIn(needle, text, f"{needle!r} in {path.name}")


if __name__ == "__main__":
    unittest.main()
