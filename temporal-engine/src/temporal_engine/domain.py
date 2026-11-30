"""Canonical legal and temporal domain model.

All objects are immutable value objects. Unknown values are explicit and are not
conflated with None. No object asserts legal authority or production readiness.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Mapping, Sequence


class JurisdictionLevel(str, Enum):
    COUNTRY = "COUNTRY"
    REGION = "REGION"
    CITY = "CITY"
    OTHER = "OTHER"


class LegalInstrumentType(str, Enum):
    CONSTITUTION = "CONSTITUTION"
    LEGISLATION = "LEGISLATION"
    AMENDMENT = "AMENDMENT"
    DECREE = "DECREE"
    REGULATION = "REGULATION"
    MINISTERIAL_DECISION = "MINISTERIAL_DECISION"
    JUDGMENT = "JUDGMENT"
    TRANSITIONAL = "TRANSITIONAL"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class SourceType(str, Enum):
    OFFICIAL_PRIMARY = "OFFICIAL_PRIMARY"
    GOVERNMENT_REPRODUCTION = "GOVERNMENT_REPRODUCTION"
    OFFICIAL_GAZETTE = "OFFICIAL_GAZETTE"
    COURT = "COURT"
    SECONDARY_LEGAL_DATABASE = "SECONDARY_LEGAL_DATABASE"
    UNOFFICIAL_REPRODUCTION = "UNOFFICIAL_REPRODUCTION"
    TRANSLATION = "TRANSLATION"
    UNKNOWN_PROVENANCE = "UNKNOWN_PROVENANCE"
    SYNTHETIC = "SYNTHETIC"


class RightsStatus(str, Enum):
    RIGHTS_UNKNOWN = "RIGHTS_UNKNOWN"
    RIGHTS_UNDER_REVIEW = "RIGHTS_UNDER_REVIEW"
    REUSE_ALLOWED = "REUSE_ALLOWED"
    REUSE_ALLOWED_WITH_CONDITIONS = "REUSE_ALLOWED_WITH_CONDITIONS"
    REUSE_PROHIBITED = "REUSE_PROHIBITED"
    OWNER_APPROVAL_REQUIRED = "OWNER_APPROVAL_REQUIRED"


class EvidenceVerificationStatus(str, Enum):
    UNVERIFIED = "UNVERIFIED"
    VERIFIED = "VERIFIED"
    DISPUTED = "DISPUTED"
    UNKNOWN = "UNKNOWN"


class HumanReviewStatus(str, Enum):
    NOT_REVIEWED = "NOT_REVIEWED"
    REVIEWED = "REVIEWED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    REJECTED = "REJECTED"


class DatePrecision(str, Enum):
    DAY = "DAY"
    MONTH = "MONTH"
    YEAR = "YEAR"
    UNKNOWN = "UNKNOWN"


class DateKnowledge(str, Enum):
    KNOWN = "KNOWN"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    BEFORE_RECORD = "BEFORE_RECORD"
    CONFLICTING = "CONFLICTING"
    CONDITIONAL = "CONDITIONAL"


class TemporalAxis(str, Enum):
    LEGAL_VALID_TIME = "LEGAL_VALID_TIME"
    SYSTEM_TRANSACTION_TIME = "SYSTEM_TRANSACTION_TIME"


class UncertaintyStatus(str, Enum):
    EXACT = "EXACT"
    PARTIALLY_RECONSTRUCTED = "PARTIALLY_RECONSTRUCTED"
    UNKNOWN_EFFECTIVE_DATE = "UNKNOWN_EFFECTIVE_DATE"
    CONFLICTING_SOURCES = "CONFLICTING_SOURCES"
    MISSING_BASELINE_TEXT = "MISSING_BASELINE_TEXT"
    UNRESOLVED_AMENDMENT = "UNRESOLVED_AMENDMENT"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class AmendmentOperationType(str, Enum):
    REPLACE_TEXT = "REPLACE_TEXT"
    INSERT_TEXT = "INSERT_TEXT"
    DELETE_TEXT = "DELETE_TEXT"
    REPEAL_PROVISION = "REPEAL_PROVISION"
    REPEAL_INSTRUMENT = "REPEAL_INSTRUMENT"
    RENUMBER_PROVISION = "RENUMBER_PROVISION"
    MOVE_PROVISION = "MOVE_PROVISION"
    MODIFY_SCOPE = "MODIFY_SCOPE"
    DELAY_COMMENCEMENT = "DELAY_COMMENCEMENT"
    SET_EFFECTIVE_DATE = "SET_EFFECTIVE_DATE"
    RETROACTIVE_EFFECT = "RETROACTIVE_EFFECT"
    CORRECT_PREVIOUS_AMENDMENT = "CORRECT_PREVIOUS_AMENDMENT"


class ExecutionStatus(str, Enum):
    PENDING = "PENDING"
    APPLIED = "APPLIED"
    INVALID = "INVALID"
    UNRESOLVED = "UNRESOLVED"
    NOT_APPLIED_UNKNOWN_DATE = "NOT_APPLIED_UNKNOWN_DATE"
    CONFLICT = "CONFLICT"


class ValidationStatus(str, Enum):
    UNVALIDATED = "UNVALIDATED"
    VALID = "VALID"
    INVALID = "INVALID"
    UNKNOWN = "UNKNOWN"
    NEEDS_OWNER_REVIEW = "NEEDS_OWNER_REVIEW"


class ConflictStatus(str, Enum):
    NONE = "NONE"
    POSSIBLE_CONFLICT = "POSSIBLE_CONFLICT"
    CONFLICTING_SOURCES = "CONFLICTING_SOURCES"
    UNRESOLVED = "UNRESOLVED"
    RESOLVED_BY_OWNER = "RESOLVED_BY_OWNER"


class Reversibility(str, Enum):
    REVERSIBLE = "REVERSIBLE"
    IRREVERSIBLE = "IRREVERSIBLE"
    UNKNOWN = "UNKNOWN"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("datetime must be timezone-aware")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class LegalDate:
    """Legal date with precision and explicit unknown state."""

    value: date | None
    precision: DatePrecision = DatePrecision.DAY
    knowledge: DateKnowledge = DateKnowledge.KNOWN
    uncertainty: str | None = None
    original_text: str | None = None

    def __post_init__(self) -> None:
        if self.knowledge == DateKnowledge.KNOWN and self.value is None:
            raise ValueError("KNOWN LegalDate requires value")
        if self.knowledge != DateKnowledge.KNOWN and self.value is not None:
            # A known value may accompany conflicting/conditional text; unknown must not pretend precision.
            if self.knowledge in {DateKnowledge.UNKNOWN, DateKnowledge.BEFORE_RECORD, DateKnowledge.NOT_APPLICABLE}:
                raise ValueError(f"{self.knowledge.value} LegalDate must not carry value")
        if self.precision == DatePrecision.UNKNOWN and self.value is not None:
            raise ValueError("UNKNOWN precision cannot carry value")

    @classmethod
    def known(cls, value: date, precision: DatePrecision = DatePrecision.DAY, original_text: str | None = None) -> "LegalDate":
        return cls(value=value, precision=precision, knowledge=DateKnowledge.KNOWN, original_text=original_text)

    @classmethod
    def unknown(cls, original_text: str | None = None, uncertainty: str | None = None) -> "LegalDate":
        return cls(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.UNKNOWN, uncertainty=uncertainty, original_text=original_text)

    @classmethod
    def not_applicable(cls) -> "LegalDate":
        return cls(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.NOT_APPLICABLE)

    def sortable(self) -> date:
        if self.value is None:
            raise ValueError("unknown LegalDate is not sortable")
        return self.value


@dataclass(frozen=True)
class LegalInterval:
    """Legal valid time interval. Start inclusive, end exclusive by default."""

    start: LegalDate
    end: LegalDate = field(default_factory=LegalDate.not_applicable)
    start_inclusive: bool = True
    end_inclusive: bool = False

    def contains(self, as_of: date) -> bool | None:
        if self.start.knowledge == DateKnowledge.UNKNOWN or self.end.knowledge == DateKnowledge.UNKNOWN:
            return None
        if self.start.knowledge == DateKnowledge.BEFORE_RECORD:
            start_ok = True
        elif self.start.knowledge == DateKnowledge.NOT_APPLICABLE:
            start_ok = True
        elif self.start.value is None:
            return None
        else:
            start_ok = as_of >= self.start.value if self.start_inclusive else as_of > self.start.value
        if self.end.knowledge == DateKnowledge.NOT_APPLICABLE:
            end_ok = True
        elif self.end.value is None:
            return None
        else:
            end_ok = as_of <= self.end.value if self.end_inclusive else as_of < self.end.value
        return bool(start_ok and end_ok)


@dataclass(frozen=True)
class TransactionInterval:
    """System transaction time. UTC half-open interval [recorded_at, superseded_at)."""

    recorded_at: datetime
    superseded_at: datetime | None = None

    def __post_init__(self) -> None:
        ensure_utc(self.recorded_at)
        if self.superseded_at is not None:
            ensure_utc(self.superseded_at)
            if self.superseded_at < self.recorded_at:
                raise ValueError("superseded_at cannot precede recorded_at")

    def known_at(self, transaction_time: datetime) -> bool:
        t = ensure_utc(transaction_time)
        if t < self.recorded_at:
            return False
        return self.superseded_at is None or t < self.superseded_at


@dataclass(frozen=True)
class BitemporalInterval:
    legal_start: LegalDate
    legal_end: LegalDate
    transaction: TransactionInterval

    def contains(self, legal_date: date, transaction_time: datetime) -> bool | None:
        legal = LegalInterval(self.legal_start, self.legal_end).contains(legal_date)
        if legal is None:
            return None
        return legal and self.transaction.known_at(transaction_time)


@dataclass(frozen=True)
class Jurisdiction:
    jurisdiction_id: str
    name: str
    level: JurisdictionLevel
    parent_jurisdiction_id: str | None = None
    iso_code: str | None = None


@dataclass(frozen=True)
class SourceDocument:
    source_id: str
    source_name: str
    source_owner: str
    source_url_or_location: str
    source_type: SourceType
    jurisdiction_id: str
    coverage_period: LegalInterval
    document_identifiers: Mapping[str, str] = field(default_factory=dict)
    acquisition_date: date | None = None
    publication_date: date | None = None
    license_or_rights_status: RightsStatus = RightsStatus.RIGHTS_UNKNOWN
    terms_of_use: str | None = None
    attribution_requirements: str | None = None
    reuse_restrictions: tuple[str, ...] = ()
    redistribution_restrictions: tuple[str, ...] = ()
    commercial_use_status: str = "UNKNOWN"
    verification_status: EvidenceVerificationStatus = EvidenceVerificationStatus.UNKNOWN
    reviewer: str | None = None
    supporting_evidence: tuple[str, ...] = ()
    content_hash: str | None = None
    original_filename: str | None = None
    original_preserved: bool = True


@dataclass(frozen=True)
class EvidenceRecord:
    evidence_id: str
    source_id: str
    source_reference: str
    original_source_reference: str
    document_hash: str
    page_or_article_location: str | None
    extracted_text_reference: str | None
    acquisition_timestamp: datetime
    source_version: str | None
    evidence_verification_status: EvidenceVerificationStatus
    conflicting_evidence: tuple[str, ...] = ()
    human_review_status: HumanReviewStatus = HumanReviewStatus.NOT_REVIEWED

    def __post_init__(self) -> None:
        ensure_utc(self.acquisition_timestamp)
        if not self.document_hash:
            raise ValueError("document_hash is required; checksum alone does not prove authenticity")


@dataclass(frozen=True)
class LegalAssertion:
    assertion_id: str
    statement: str
    evidence_ids: tuple[str, ...]
    source_authenticity_status: EvidenceVerificationStatus
    source_integrity_status: EvidenceVerificationStatus
    text_extraction_accuracy_status: EvidenceVerificationStatus
    legal_interpretation_status: str = "NOT_DETERMINED"
    legal_effect_status: str = "NOT_DETERMINED"


@dataclass(frozen=True)
class JurisdictionRef:
    jurisdiction_id: str


@dataclass(frozen=True)
class LegalInstrument:
    instrument_id: str
    jurisdiction_id: str
    instrument_type: LegalInstrumentType
    title: str
    original_identifiers: Mapping[str, str] = field(default_factory=dict)
    source_ids: tuple[str, ...] = ()
    language: str = "UNKNOWN"
    enactment_date: LegalDate = field(default_factory=LegalDate.unknown)
    publication_date: LegalDate = field(default_factory=LegalDate.unknown)
    effective_date: LegalDate = field(default_factory=LegalDate.unknown)
    commencement_date: LegalDate = field(default_factory=LegalDate.unknown)
    end_of_effect: LegalDate = field(default_factory=LegalDate.not_applicable)
    repeal_date: LegalDate = field(default_factory=LegalDate.not_applicable)
    recording_date: datetime | None = None
    source_acquisition_date: date | None = None
    original_text_reference: str | None = None
    repealed: bool = False

    def __post_init__(self) -> None:
        if self.recording_date is not None:
            ensure_utc(self.recording_date)


@dataclass(frozen=True)
class LegalProvision:
    provision_id: str
    instrument_id: str
    provision_label: str
    provision_number: str | None = None
    provision_type: str = "SECTION"
    container: str | None = None
    scope: str | None = None
    original_text_reference: str | None = None
    source_ids: tuple[str, ...] = ()
    stable_identifier_note: str | None = None


@dataclass(frozen=True)
class InstrumentVersion:
    version_id: str
    instrument_id: str
    original_text: str
    normalized_text: str | None
    legal_interval: LegalInterval
    transaction: TransactionInterval
    source_id: str
    evidence_ids: tuple[str, ...] = ()
    content_hash: str | None = None
    correction_of_version_id: str | None = None
    unknown_fields: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProvisionVersion:
    version_id: str
    provision_id: str
    original_text: str
    normalized_text: str | None
    legal_interval: LegalInterval
    transaction: TransactionInterval
    source_id: str
    evidence_ids: tuple[str, ...] = ()
    content_hash: str | None = None
    correction_of_version_id: str | None = None
    unknown_fields: tuple[str, ...] = ()
    variant_kind: str = "permanent"
    repealed: bool = False
    repeal_text: str | None = None


@dataclass(frozen=True)
class AmendmentInstrument:
    amendment_id: str
    jurisdiction_id: str
    title: str
    source_id: str
    amendment_type: LegalInstrumentType = LegalInstrumentType.AMENDMENT
    enactment_date: LegalDate = field(default_factory=LegalDate.unknown)
    publication_date: LegalDate = field(default_factory=LegalDate.unknown)
    effective_date: LegalDate = field(default_factory=LegalDate.unknown)
    evidence_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class AmendmentOperation:
    operation_id: str
    operation_type: AmendmentOperationType
    target_id: str
    source_amendment_id: str
    evidence_id: str
    effective_date: LegalDate
    original_text_reference: str | None
    resulting_text_reference: str | None
    execution_status: ExecutionStatus = ExecutionStatus.PENDING
    validation_status: ValidationStatus = ValidationStatus.UNVALIDATED
    conflict_status: ConflictStatus = ConflictStatus.NONE
    reversibility: Reversibility = Reversibility.UNKNOWN
    corrects_operation_id: str | None = None
    correction_relationship: str | None = None
    legal_order: int = 0
    old_text: str | None = None
    new_text: str | None = None
    insert_text: str | None = None
    delete_text: str | None = None
    repeal_text: str | None = None
    new_provision_number: str | None = None
    new_container: str | None = None
    new_scope: str | None = None
    new_effective_date: LegalDate | None = None
    payload: Mapping[str, str] = field(default_factory=dict)
    evidence_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.evidence_id and not self.evidence_ids:
            raise ValueError("AmendmentOperation requires evidence reference")


@dataclass(frozen=True)
class RepealEvent:
    event_id: str
    target_id: str
    repeal_date: LegalDate
    partial: bool
    affected_text_reference: str | None
    evidence_id: str
    source_amendment_id: str


@dataclass(frozen=True)
class CommencementEvent:
    event_id: str
    target_id: str
    commencement_date: LegalDate
    condition: str | None
    unknown_date: bool
    evidence_id: str
    source_amendment_id: str


@dataclass(frozen=True)
class TransitionalProvision:
    transitional_id: str
    instrument_id: str
    provision_id: str | None
    original_text: str
    applies_to: str
    start: LegalDate
    end: LegalDate
    unknown_end: bool
    evidence_id: str


@dataclass(frozen=True)
class LegalCitation:
    citation_id: str
    source_provision_id: str
    target_provision_id: str | None
    target_instrument_id: str | None
    citation_text: str
    citation_type: str
    resolution_status: UncertaintyStatus
    evidence_id: str | None = None


@dataclass(frozen=True)
class AuditRecord:
    audit_id: str
    actor: str
    action: str
    target_id: str
    occurred_at: datetime
    details: Mapping[str, str] = field(default_factory=dict)
    tenant_id: str | None = None

    def __post_init__(self) -> None:
        ensure_utc(self.occurred_at)
