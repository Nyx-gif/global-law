from __future__ import annotations

import unittest
from datetime import datetime, timezone

from temporal_engine.domain import RightsStatus
from temporal_engine.evidence import OriginalArtifact, sha256_bytes
from temporal_engine.source_registry import SourceRegistry, check_rights, synthetic_source

SYNTHETIC = b"SYNTHETIC_NOT_REAL_EGYPTIAN_LAW\noriginal"


class EvidenceSourceRightsTests(unittest.TestCase):
    def test_original_preservation_hash_and_integrity(self) -> None:
        artifact = OriginalArtifact.capture(SYNTHETIC, original_filename="synthetic.txt")
        self.assertEqual(artifact.original_bytes, SYNTHETIC)
        self.assertEqual(artifact.sha256, sha256_bytes(SYNTHETIC))
        self.assertTrue(artifact.verify_integrity())
        self.assertEqual(artifact.original_bytes, SYNTHETIC)

    def test_checksum_not_authenticity(self) -> None:
        artifact = OriginalArtifact.capture(SYNTHETIC)
        self.assertTrue(artifact.verify_integrity())
        # No legal authority/source authenticity field is set by checksum.
        self.assertFalse(hasattr(artifact, "legal_authority"))

    def test_unknown_rights_blocked(self) -> None:
        source = synthetic_source(source_id="s", rights_status=RightsStatus.RIGHTS_UNKNOWN)
        decision = check_rights(source, purpose="import", now=datetime(2024, 1, 1, tzinfo=timezone.utc))
        self.assertFalse(decision.can_proceed)

    def test_allowed_rights_and_registry(self) -> None:
        source = synthetic_source(source_id="s", rights_status=RightsStatus.REUSE_ALLOWED)
        registry = SourceRegistry()
        registry.register(source)
        self.assertEqual(registry.get("s").source_id, "s")
        self.assertTrue(check_rights(source, purpose="import", now=datetime(2024, 1, 1, tzinfo=timezone.utc)).can_proceed)

    def test_reuse_prohibited_cannot_be_overridden(self) -> None:
        source = synthetic_source(source_id="s", rights_status=RightsStatus.REUSE_PROHIBITED)
        self.assertFalse(check_rights(source, purpose="import").can_proceed)


if __name__ == "__main__":
    unittest.main()
