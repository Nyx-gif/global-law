"""Evidence provenance, hashing and original preservation.

This module records *where evidence came from* and proves *what bytes were
originally received*, on top of the immutable value objects in
:mod:`temporal_engine.domain`.

Guarantees
----------
* **Provenance is explicit.**  Every piece of evidence carries a source id,
  source reference, original source reference, content hash, acquisition
  timestamp, source version, verification status, human review status,
  conflicting-evidence links, and an append-only :class:`ProvenanceChain` of
  custody events.  Unknown values are explicit; nothing is silently assumed.
* **Original preservation.**  :class:`OriginalArtifact` keeps the exact
  original bytes (a copy) plus a SHA-256 hash and byte length.  Originals are
  never mutated; derived/sanitised artifacts (:class:`DerivedArtifact`) are
  separate and reference the original hash.  ``original_preserved`` is
  explicit and verifiable via :meth:`OriginalArtifact.verify_integrity`.
* **Hashing.**  SHA-256 over original bytes is the default content hash.
  A checksum proves *integrity*, not *authenticity* (see domain
  :class:`~temporal_engine.domain.EvidenceRecord`).  Helpers:
  :func:`sha256_bytes`, :func:`sha256_text`, :func:`sha256_file`,
  :func:`verify_sha256`, :func:`content_hash`, :func:`normalized_text_hash`.
* **Domain interop.**  :meth:`EvidenceProvenance.to_domain_record` produces a
  :class:`~temporal_engine.domain.EvidenceRecord`.
* **A checksum alone does not prove authenticity**, and **no legal authority
  is asserted**.  No real Egyptian (or any other) legal data is embedded;
  callers supply synthetic data.

No external dependencies.  System time is explicit UTC
(:class:`~temporal_engine.domain.ensure_utc`); nothing hides wall-clock reads.
"""
from __future__ import annotations

import hashlib
import unicodedata
import uuid
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import Enum
from typing import Iterable, Mapping, Sequence

from .domain import (
    EvidenceRecord,
    EvidenceVerificationStatus,
    HumanReviewStatus,
    ensure_utc,
    utc_now,
)

__all__ = [
    # hashing
    "HASH_ALGORITHM",
    "SHA256_HEX_LENGTH",
    "sha256_bytes",
    "sha256_text",
    "sha256_file",
    "hash_original",
    "verify_sha256",
    "content_hash",
    "normalized_text_hash",
    "normalize_text_for_dedup",
    "is_valid_sha256",
    "HashRecord",
    # original preservation
    "OriginalArtifact",
    "DerivedArtifact",
    "original_preservation",
    # provenance
    "ProvenanceAction",
    "ProvenanceEvent",
    "ProvenanceChain",
    "EvidenceProvenance",
    "build_evidence_provenance",
    "new_evidence_id",
    "new_event_id",
    # re-exports
    "EvidenceVerificationStatus",
    "HumanReviewStatus",
    "EvidenceRecord",
]

HASH_ALGORITHM = "sha256"
SHA256_HEX_LENGTH = 64
_HEX = frozenset("0123456789abcdef")


# --------------------------------------------------------------------------
# Hashing
# --------------------------------------------------------------------------
def sha256_bytes(data: bytes) -> str:
    """SHA-256 hex digest of raw bytes (the original-preservation hash)."""
    if isinstance(data, str):
        raise TypeError("sha256_bytes expects bytes; use sha256_text for str")
    return hashlib.sha256(bytes(data)).hexdigest()


def sha256_text(text: str, *, encoding: str = "utf-8", normalize_newlines: bool = False) -> str:
    """SHA-256 hex digest of text encoded as UTF-8 (no mutation of ``text``)."""
    if normalize_newlines:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(text.encode(encoding)).hexdigest()


def sha256_file(path: str, *, chunk_size: int = 1 << 20, base_dir: str | None = None, max_bytes: int | None = None) -> str:
    """Streaming SHA-256 of a file, read-only. No external dependencies.

    B12: when ``base_dir`` is given, enforce path containment; symlinks are
    rejected; no shell; no network; no execution.  When ``max_bytes`` is
    given, refuse files larger than the cap.  SHA-256 proves *integrity*,
    never source authenticity.  Without ``base_dir`` this remains a
    trusted-path utility, not safe intake (use ``safe_read_bytes``).
    """
    from .security import check_path_within, safe_read_bytes, MAX_DOCUMENT_BYTES

    if base_dir is not None:
        data = safe_read_bytes(path, base_dir=base_dir, max_bytes=max_bytes if max_bytes is not None else MAX_DOCUMENT_BYTES)
        return hashlib.sha256(data).hexdigest()

    if max_bytes is not None:
        data = safe_read_bytes(path, max_bytes=max_bytes)
        return hashlib.sha256(data).hexdigest()

    h = hashlib.sha256()
    with open(path, "rb") as fh:  # read-only; never execute
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def hash_original(data: bytes) -> str:
    """Hash of original, unmodified bytes."""
    return sha256_bytes(data)


def is_valid_sha256(value: str | None) -> bool:
    if not isinstance(value, str) or len(value) != SHA256_HEX_LENGTH:
        return False
    return all(c in _HEX for c in value.lower())


def verify_sha256(data: bytes, expected: str) -> bool:
    """Constant-time-ish comparison of digest against expected hex."""
    if not isinstance(expected, str):
        return False
    actual = sha256_bytes(data)
    # avoid early-exit comparison
    if len(actual) != len(expected):
        return False
    diff = 0
    for a, b in zip(actual, expected.lower()):
        diff |= ord(a) ^ ord(b)
    return diff == 0


def normalize_text_for_dedup(text: str) -> str:
    """Normalise text for duplicate detection (NFKC, casefold, ws-collapse)."""
    norm = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(norm.split())


def normalized_text_hash(text: str) -> str:
    """Hash of normalised text for near-duplicate detection."""
    return hashlib.sha256(normalize_text_for_dedup(text).encode("utf-8")).hexdigest()


def content_hash(text: str, *, normalized: bool = False) -> str:
    """Content hash of text; ``normalized`` uses dedup normalisation."""
    return normalized_text_hash(text) if normalized else sha256_text(text)


@dataclass(frozen=True)
class HashRecord:
    """A recorded hash of an artifact."""

    algorithm: str = HASH_ALGORITHM
    hexdigest: str = ""
    byte_length: int = 0
    target: str | None = None

    def verify(self, data: bytes) -> bool:
        if self.algorithm != HASH_ALGORITHM:
            return False
        if len(data) != self.byte_length:
            return False
        return verify_sha256(data, self.hexdigest)


# --------------------------------------------------------------------------
# Original preservation
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class OriginalArtifact:
    """Exact original bytes preserved unmodified, plus integrity metadata."""

    original_bytes: bytes
    sha256: str
    byte_length: int
    original_filename: str | None = None
    original_encoding: str | None = None
    stored_reference: str | None = None
    preserved: bool = True

    @classmethod
    def capture(
        cls,
        data: bytes,
        *,
        original_filename: str | None = None,
        original_encoding: str | None = None,
        stored_reference: str | None = None,
    ) -> "OriginalArtifact":
        raw = bytes(data)
        return cls(
            original_bytes=raw,
            sha256=sha256_bytes(raw),
            byte_length=len(raw),
            original_filename=original_filename,
            original_encoding=original_encoding,
            stored_reference=stored_reference,
            preserved=True,
        )

    def verify_integrity(self) -> bool:
        """True if preserved bytes still hash to recorded SHA-256 + length."""
        return (
            self.preserved
            and len(self.original_bytes) == self.byte_length
            and verify_sha256(self.original_bytes, self.sha256)
        )

    def copy_bytes(self) -> bytes:
        """Return a copy; callers cannot mutate the preserved original."""
        return bytes(self.original_bytes)


@dataclass(frozen=True)
class DerivedArtifact:
    """A transformed artifact derived from an original; original is unchanged."""

    name: str
    content: bytes | str
    source_sha256: str
    transformation: str
    source_original_filename: str | None = None
    output_sha256: str | None = None

    def __post_init__(self) -> None:
        if self.output_sha256 is None:
            data = self.content.encode("utf-8") if isinstance(self.content, str) else bytes(self.content)
            object.__setattr__(self, "output_sha256", sha256_bytes(data))


def original_preservation(artifact: OriginalArtifact) -> bool:
    """True if the original artifact is preserved and verifiable."""
    return artifact.preserved and artifact.verify_integrity()


# --------------------------------------------------------------------------
# Provenance
# --------------------------------------------------------------------------
class ProvenanceAction(str, Enum):
    """Append-only custody event kinds."""

    RECEIVED = "RECEIVED"
    SAFE_HANDLING_APPLIED = "SAFE_HANDLING_APPLIED"
    ORIGINAL_PRESERVED = "ORIGINAL_PRESERVED"
    HASHED = "HASHED"
    FORMAT_DETECTED = "FORMAT_DETECTED"
    SANITIZED = "SANITIZED"
    EXTRACTED_TEXT = "EXTRACTED_TEXT"
    VALIDATED = "VALIDATED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    RIGHTS_CHECKED = "RIGHTS_CHECKED"
    RIGHTS_BLOCKED = "RIGHTS_BLOCKED"
    DUPLICATE_CHECKED = "DUPLICATE_CHECKED"
    DUPLICATE_DETECTED = "DUPLICATE_DETECTED"
    QUARANTINED = "QUARANTINED"
    QUARANTINE_RELEASED = "QUARANTINE_RELEASED"
    QUARANTINE_DISCARDED = "QUARANTINE_DISCARDED"
    APPROVED = "APPROVED"
    PREVIEWED = "PREVIEWED"
    DRY_RUN = "DRY_RUN"
    IMPORTED = "IMPORTED"
    REJECTED = "REJECTED"
    CORRECTED = "CORRECTED"
    NOTE = "NOTE"


@dataclass(frozen=True)
class ProvenanceEvent:
    """A single immutable custody event."""

    event_id: str
    action: ProvenanceAction
    actor: str
    occurred_at: datetime
    details: Mapping[str, str] = field(default_factory=dict)
    input_sha256: str | None = None
    output_sha256: str | None = None
    approval_id: str | None = None
    note: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "occurred_at", ensure_utc(self.occurred_at))


@dataclass(frozen=True)
class ProvenanceChain:
    """Append-only chain of custody. ``append`` returns a new chain."""

    events: tuple[ProvenanceEvent, ...] = field(default_factory=tuple)

    def append(self, event: ProvenanceEvent) -> "ProvenanceChain":
        return ProvenanceChain(events=self.events + (event,))

    def record(
        self,
        action: ProvenanceAction | str,
        *,
        actor: str,
        occurred_at: datetime | None = None,
        details: Mapping[str, str] | None = None,
        input_sha256: str | None = None,
        output_sha256: str | None = None,
        approval_id: str | None = None,
        note: str | None = None,
    ) -> "ProvenanceChain":
        act = ProvenanceAction(action) if not isinstance(action, ProvenanceAction) else action
        evt = ProvenanceEvent(
            event_id=new_event_id(),
            action=act,
            actor=actor,
            occurred_at=occurred_at or utc_now(),
            details=dict(details or {}),
            input_sha256=input_sha256,
            output_sha256=output_sha256,
            approval_id=approval_id,
            note=note,
        )
        return self.append(evt)

    def __len__(self) -> int:
        return len(self.events)

    def __iter__(self):
        return iter(self.events)


@dataclass(frozen=True)
class EvidenceProvenance:
    """Full provenance record for a piece of evidence.

    Wraps and is convertible to :class:`~temporal_engine.domain.EvidenceRecord`.
    """

    evidence_id: str
    source_id: str
    source_reference: str
    original_source_reference: str
    document_hash: str
    acquisition_timestamp: datetime
    evidence_verification_status: EvidenceVerificationStatus = EvidenceVerificationStatus.UNVERIFIED
    human_review_status: HumanReviewStatus = HumanReviewStatus.NOT_REVIEWED
    page_or_article_location: str | None = None
    extracted_text_reference: str | None = None
    source_version: str | None = None
    original_filename: str | None = None
    original_byte_length: int | None = None
    original_preserved: bool = True
    original_artifact: OriginalArtifact | None = None
    extraction_method: str | None = None
    conflicting_evidence: tuple[str, ...] = field(default_factory=tuple)
    chain: ProvenanceChain = field(default_factory=ProvenanceChain)

    def __post_init__(self) -> None:
        object.__setattr__(self, "acquisition_timestamp", ensure_utc(self.acquisition_timestamp))
        if not self.document_hash:
            raise ValueError("document_hash is required; checksum alone does not prove authenticity")

    # -- provenance events ------------------------------------------------
    def with_event(
        self,
        action: ProvenanceAction | str,
        *,
        actor: str,
        occurred_at: datetime | None = None,
        details: Mapping[str, str] | None = None,
        input_sha256: str | None = None,
        output_sha256: str | None = None,
        approval_id: str | None = None,
        note: str | None = None,
    ) -> "EvidenceProvenance":
        new_chain = self.chain.record(
            action,
            actor=actor,
            occurred_at=occurred_at,
            details=details,
            input_sha256=input_sha256,
            output_sha256=output_sha256,
            approval_id=approval_id,
            note=note,
        )
        return replace(self, chain=new_chain)

    def with_conflicting_evidence(self, evidence_id: str) -> "EvidenceProvenance":
        if evidence_id in self.conflicting_evidence:
            return self
        return replace(self, conflicting_evidence=self.conflicting_evidence + (evidence_id,))

    def with_verification(self, status: EvidenceVerificationStatus) -> "EvidenceProvenance":
        return replace(self, evidence_verification_status=status)

    def with_human_review(self, status: HumanReviewStatus) -> "EvidenceProvenance":
        return replace(self, human_review_status=status)

    # -- verification -----------------------------------------------------
    def verify_original_integrity(self) -> bool:
        if self.original_artifact is None:
            return False
        return self.original_artifact.verify_integrity() and self.original_artifact.sha256 == self.document_hash

    def verify_document_hash(self, data: bytes) -> bool:
        """True if ``data`` matches the recorded original document hash."""
        return verify_sha256(data, self.document_hash)

    # -- domain interop ---------------------------------------------------
    def to_domain_record(self) -> EvidenceRecord:
        return EvidenceRecord(
            evidence_id=self.evidence_id,
            source_id=self.source_id,
            source_reference=self.source_reference,
            original_source_reference=self.original_source_reference,
            document_hash=self.document_hash,
            page_or_article_location=self.page_or_article_location,
            extracted_text_reference=self.extracted_text_reference,
            acquisition_timestamp=self.acquisition_timestamp,
            source_version=self.source_version,
            evidence_verification_status=self.evidence_verification_status,
            conflicting_evidence=self.conflicting_evidence,
            human_review_status=self.human_review_status,
        )


def new_evidence_id() -> str:
    return f"evidence-{uuid.uuid4().hex}"


def new_event_id() -> str:
    return f"event-{uuid.uuid4().hex}"


def build_evidence_provenance(
    *,
    source_id: str,
    source_reference: str,
    original_source_reference: str,
    document_hash: str,
    acquisition_timestamp: datetime | None = None,
    evidence_id: str | None = None,
    evidence_verification_status: EvidenceVerificationStatus = EvidenceVerificationStatus.UNVERIFIED,
    human_review_status: HumanReviewStatus = HumanReviewStatus.NOT_REVIEWED,
    page_or_article_location: str | None = None,
    extracted_text_reference: str | None = None,
    source_version: str | None = None,
    original_filename: str | None = None,
    original_byte_length: int | None = None,
    original_preserved: bool = True,
    original_artifact: OriginalArtifact | None = None,
    extraction_method: str | None = None,
    conflicting_evidence: Sequence[str] = (),
    chain: ProvenanceChain | None = None,
) -> EvidenceProvenance:
    return EvidenceProvenance(
        evidence_id=evidence_id or new_evidence_id(),
        source_id=source_id,
        source_reference=source_reference,
        original_source_reference=original_source_reference,
        document_hash=document_hash,
        acquisition_timestamp=acquisition_timestamp or utc_now(),
        evidence_verification_status=evidence_verification_status,
        human_review_status=human_review_status,
        page_or_article_location=page_or_article_location,
        extracted_text_reference=extracted_text_reference,
        source_version=source_version,
        original_filename=original_filename,
        original_byte_length=original_byte_length,
        original_preserved=original_preserved,
        original_artifact=original_artifact,
        extraction_method=extraction_method,
        conflicting_evidence=tuple(conflicting_evidence),
        chain=chain or ProvenanceChain(),
    )
