"""Canonical legal and temporal domain model.

All objects are immutable value objects. Unknown values are explicit and are not
conflated with None. No object asserts legal authority or production readiness.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from enum import Enum
from typing import Mapping, Sequence
from types import MappingProxyType
import unicodedata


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


_SLOT_LEVELS: tuple[str, ...] = ("article", "paragraph", "item", "letter")
_LEVEL_INDEX = {level: index for index, level in enumerate(_SLOT_LEVELS)}
_ARABIC_INDIC_TO_ASCII = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def _normalize_slot_label(label: str) -> str:
    """The one normalization home for structural labels; never called at read time."""
    if not isinstance(label, str):
        raise ValueError("slot label must be a string")
    normalized = (
        unicodedata.normalize("NFKC", label)
        .translate(_ARABIC_INDIC_TO_ASCII)
        .strip()
        .casefold()
    )
    if not normalized:
        raise ValueError("slot label must not be empty")
    return normalized


class AddressSource(str, Enum):
    EXPLICIT = "EXPLICIT"
    DERIVED = "DERIVED"


class SlotRelation(str, Enum):
    EQUAL = "EQUAL"
    CONTAINS = "CONTAINS"
    CONTAINED = "CONTAINED"
    DISJOINT = "DISJOINT"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class SlotAddress:
    segments: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.segments, tuple):
            raise ValueError("slot segments must be a tuple of (level, label) pairs")
        previous = -1
        normalized: list[tuple[str, str]] = []
        for segment in self.segments:
            if not (isinstance(segment, tuple) and len(segment) == 2):
                raise ValueError("slot segments must be (level, label) pairs")
            level, label = segment
            if level not in _LEVEL_INDEX:
                raise ValueError(
                    f"unknown slot level {level!r}; expected one of {_SLOT_LEVELS}"
                )
            index = _LEVEL_INDEX[level]
            if index <= previous:
                raise ValueError(
                    "slot levels must be strictly ascending and unique: "
                    "article < paragraph < item < letter"
                )
            previous = index
            normalized.append((level, _normalize_slot_label(label)))
        object.__setattr__(self, "segments", tuple(normalized))

    def relation(self, other: "SlotAddress") -> SlotRelation:
        a, b = self.segments, other.segments
        if a == b:
            return SlotRelation.EQUAL
        labels_a, labels_b = dict(a), dict(b)
        for level in _SLOT_LEVELS:
            if (
                level in labels_a
                and level in labels_b
                and labels_a[level] != labels_b[level]
            ):
                return SlotRelation.DISJOINT
        if len(a) < len(b) and b[: len(a)] == a:
            return SlotRelation.CONTAINS
        if len(b) < len(a) and a[: len(b)] == b:
            return SlotRelation.CONTAINED
        return SlotRelation.UNKNOWN


WHOLE_TARGET = SlotAddress(())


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
    # OD-LEGAL: resolution by a reviewer whose identity and authority were
    # verified explicitly.  Never assigned automatically; see
    # ``amendments.resolve_conflict_as_authorized_reviewer``.
    RESOLVED_BY_AUTHORIZED_REVIEWER = "RESOLVED_BY_AUTHORIZED_REVIEWER"


class Reversibility(str, Enum):
    REVERSIBLE = "REVERSIBLE"
    IRREVERSIBLE = "IRREVERSIBLE"
    UNKNOWN = "UNKNOWN"


class RetentionClass(str, Enum):
    """Record classes governed by a retention policy (OD-RET)."""

    ORIGINAL = "ORIGINAL"
    DERIVED = "DERIVED"
    EVIDENCE = "EVIDENCE"
    AUDIT = "AUDIT"
    CORRECTION = "CORRECTION"


class RetentionMode(str, Enum):
    """How long records of a class are retained.

    Retention is an explicit policy decision, never an implicit one.  Any
    mode other than ``RETAIN_UNTIL`` retains; missing/invalid policy can
    never authorize deletion.  ``UNSPECIFIED`` marks retention that has not
    been decided (owner/legal input pending); it is retained conservatively
    and is NOT an owner-approved indefinite-retention claim.
    """

    UNSPECIFIED = "UNSPECIFIED"
    RETAIN_INDEFINITE = "RETAIN_INDEFINITE"
    RETAIN_UNTIL = "RETAIN_UNTIL"
    LEGAL_HOLD = "LEGAL_HOLD"


class RetentionAction(str, Enum):
    """Outcome of evaluating a retention policy (a decision, never a deletion)."""

    RETAIN = "RETAIN"
    ELIGIBLE_FOR_AUTHORIZED_DELETION = "ELIGIBLE_FOR_AUTHORIZED_DELETION"


#: OD-RET: default ``ProvisionVersion.variant_kind`` label.  Retention is
#: governed by :class:`RetentionPolicy`; this label is NOT a retention-policy
#: grant and NOT owner-approved retention duration; nothing is ever deleted
#: automatically.  The former unconditional ``"permanent"`` literal was
#: removed from domain, amendments and schema.
DEFAULT_VARIANT_KIND: str = RetentionMode.RETAIN_INDEFINITE.value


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


def legal_date_span(d: LegalDate) -> tuple[date | None, date | None]:
    """Half-open [lower, upper) span covered by a fully known date; (None, None) otherwise.

    DAY -> [value, value + 1 day); MONTH -> [first of month, first of next
    month); YEAR -> [1 January, 1 January next year).  A date that is not
    KNOWN, has no value, or has UNKNOWN precision has no span.  CONDITIONAL
    and CONFLICTING dates have no span even when they carry an anchor value.
    The projection is mechanical; callers own meaning.
    """
    if (
        d.knowledge is not DateKnowledge.KNOWN
        or d.value is None
        or d.precision is DatePrecision.UNKNOWN
    ):
        return (None, None)
    value = d.value
    if d.precision is DatePrecision.YEAR:
        return (date(value.year, 1, 1), date(value.year + 1, 1, 1))
    if d.precision is DatePrecision.MONTH:
        start = date(value.year, value.month, 1)
        end = (
            date(value.year + 1, 1, 1)
            if value.month == 12
            else date(value.year, value.month + 1, 1)
        )
        return (start, end)
    return (value, value + timedelta(days=1))


@dataclass(frozen=True)
class LegalInterval:
    """Legal valid time interval. Start inclusive, end exclusive by default."""

    start: LegalDate
    end: LegalDate = field(default_factory=LegalDate.not_applicable)
    start_inclusive: bool = True
    end_inclusive: bool = False

    def __post_init__(self) -> None:
        # Well-formedness: a known start cannot be after a known end.
        if (
            self.start.knowledge == DateKnowledge.KNOWN
            and self.end.knowledge == DateKnowledge.KNOWN
            and self.start.value is not None
            and self.end.value is not None
            and self.start.value > self.end.value
        ):
            raise ValueError(
                f"inverted legal interval: start {self.start.value} > end {self.end.value}"
            )

    @staticmethod
    def _possible_range(value: LegalDate) -> tuple[date, date] | None:
        """Possible calendar range ``[low, high)`` for a coarse known date."""

        if value.value is None:
            return None
        if value.precision == DatePrecision.YEAR:
            return (date(value.value.year, 1, 1), date(value.value.year + 1, 1, 1))
        if value.precision == DatePrecision.MONTH:
            low = date(value.value.year, value.value.month, 1)
            if value.value.month == 12:
                high = date(value.value.year + 1, 1, 1)
            else:
                high = date(value.value.year, value.value.month + 1, 1)
            return (low, high)
        return None

    def _start_ok(self, as_of: date) -> bool | None:
        assert self.start.value is not None
        possible = self._possible_range(self.start)
        if possible is not None:
            low, high = possible
            if as_of < low:
                return False
            if as_of >= high:
                return True
            return None
        return as_of >= self.start.value if self.start_inclusive else as_of > self.start.value

    def _end_ok(self, as_of: date) -> bool | None:
        assert self.end.value is not None
        possible = self._possible_range(self.end)
        if possible is not None:
            low, high = possible
            if as_of < low:
                return True
            if as_of >= high:
                return False
            return None
        return as_of <= self.end.value if self.end_inclusive else as_of < self.end.value

    def contains(self, as_of: date) -> bool | None:
        # OD-TIME-006: CONFLICTING / CONDITIONAL are never treated as known;
        # unknown boundaries make membership indeterminate, not False/True.
        if self.start.knowledge in (
            DateKnowledge.UNKNOWN,
            DateKnowledge.CONFLICTING,
            DateKnowledge.CONDITIONAL,
        ) or self.end.knowledge in (
            DateKnowledge.UNKNOWN,
            DateKnowledge.CONFLICTING,
            DateKnowledge.CONDITIONAL,
        ):
            return None
        if self.start.knowledge == DateKnowledge.BEFORE_RECORD:
            start_ok = True
        elif self.start.knowledge == DateKnowledge.NOT_APPLICABLE:
            start_ok = True
        elif self.start.value is None:
            return None
        else:
            start_ok = self._start_ok(as_of)
        if self.end.knowledge == DateKnowledge.NOT_APPLICABLE:
            end_ok = True
        elif self.end.value is None:
            return None
        else:
            end_ok = self._end_ok(as_of)
        if start_ok is False or end_ok is False:
            return False
        if start_ok is None or end_ok is None:
            return None
        return True


@dataclass(frozen=True)
class TransactionInterval:
    """System transaction time. UTC half-open interval [recorded_at, superseded_at)."""

    recorded_at: datetime
    superseded_at: datetime | None = None

    def __post_init__(self) -> None:
        # OD-TIME: store UTC; `ensure_utc` rejects naive datetimes, then we
        # re-assign so persistence/ordering always uses `+00:00`.
        object.__setattr__(self, "recorded_at", ensure_utc(self.recorded_at))
        if self.superseded_at is not None:
            object.__setattr__(self, "superseded_at", ensure_utc(self.superseded_at))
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
        # Store UTC; `ensure_utc` rejects naive datetimes first.
        object.__setattr__(self, "acquisition_timestamp", ensure_utc(self.acquisition_timestamp))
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
            object.__setattr__(self, "recording_date", ensure_utc(self.recording_date))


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
    # OD-RET: retention is governed by ``RetentionPolicy`` (defined below);
    # the label records the default policy decision instead of an
    # unconditional hard-coded claim.
    variant_kind: str = RetentionMode.RETAIN_INDEFINITE.value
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
    # TASK_003B C2: explicit system/transaction time at which this operation
    # became known to the engine.  This is deliberately distinct from the
    # legal ``effective_date``.  ``None`` preserves backward compatibility:
    # replay then uses its explicit ``recorded_at`` fallback (never wall-clock).
    recorded_at: datetime | None = None
    slot_address: SlotAddress | None = None
    address_source: AddressSource | None = None

    def __post_init__(self) -> None:
        if not self.evidence_id and not self.evidence_ids:
            raise ValueError("AmendmentOperation requires evidence reference")
        # R5/A6: validate types so replay never crashes on raw injected values.
        if not isinstance(self.payload, Mapping):
            raise ValueError("AmendmentOperation.payload must be a Mapping[str, str]")
        # A6: validate types so replay never crashes on raw injected values;
        # invalid operation_type / dates are rejected, not silently accepted.
        if not isinstance(self.operation_type, AmendmentOperationType):
            object.__setattr__(self, "operation_type", AmendmentOperationType(self.operation_type))
        if (self.slot_address is None) != (self.address_source is None):
            raise ValueError("slot_address and address_source must be set together")
        if self.slot_address is not None and not isinstance(self.slot_address, SlotAddress):
            raise ValueError("slot_address must be a SlotAddress or None")
        if self.address_source is not None and not isinstance(self.address_source, AddressSource):
            raise ValueError("address_source must be an AddressSource or None")
        if self.operation_type in {
            AmendmentOperationType.RENUMBER_PROVISION,
            AmendmentOperationType.MOVE_PROVISION,
            AmendmentOperationType.MODIFY_SCOPE,
        } and self.slot_address is not None:
            raise ValueError("metadata operations carry no document slot address")
        if self.operation_type in {
            AmendmentOperationType.REPEAL_PROVISION,
            AmendmentOperationType.REPEAL_INSTRUMENT,
        }:
            if self.slot_address is not None and self.slot_address != WHOLE_TARGET:
                raise ValueError("a repeal addresses the whole target: SlotAddress(())")
            if self.address_source is AddressSource.DERIVED:
                raise ValueError("a repeal address is definitional, not derived")
        if not isinstance(self.effective_date, LegalDate):
            raise ValueError("AmendmentOperation.effective_date must be a LegalDate")
        if self.new_effective_date is not None and not isinstance(self.new_effective_date, LegalDate):
            raise ValueError("AmendmentOperation.new_effective_date must be a LegalDate or None")
        if self.recorded_at is not None:
            try:
                object.__setattr__(self, "recorded_at", ensure_utc(self.recorded_at))
            except Exception as exc:
                raise ValueError("AmendmentOperation.recorded_at must be a timezone-aware datetime") from exc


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
    recorded_at: datetime | None = None

    def __post_init__(self) -> None:
        if self.recorded_at is not None:
            try:
                object.__setattr__(self, "recorded_at", ensure_utc(self.recorded_at))
            except Exception as exc:
                raise ValueError(
                    "CommencementEvent.recorded_at must be a timezone-aware datetime"
                ) from exc


@dataclass(frozen=True)
class ConditionFulfillment:
    """A record that the condition on one commencement event was fulfilled.

    The free-text ``CommencementEvent.condition`` is display/interpretation
    only; this record is the decision.  ``fulfilled_at`` is the legal date the
    condition was met and is evidence metadata — it does not replace the
    event's provisional commencement date.  ``recorded_at`` is system time: a
    record with ``None``, or one recorded after a caller's cutoff, never
    resolves the condition.
    """

    fulfillment_id: str
    condition_event_id: str
    fulfilled_at: LegalDate
    evidence_id: str
    source_amendment_id: str | None = None
    recorded_at: datetime | None = None

    def __post_init__(self) -> None:
        if self.recorded_at is not None:
            try:
                object.__setattr__(self, "recorded_at", ensure_utc(self.recorded_at))
            except Exception as exc:
                raise ValueError(
                    "ConditionFulfillment.recorded_at must be a timezone-aware datetime"
                ) from exc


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
        # OD-TIME: store UTC; reject naive; never rely on original offset.
        object.__setattr__(self, "occurred_at", ensure_utc(self.occurred_at))
        # B7: frozen record + immutable details mapping.
        object.__setattr__(self, "details", MappingProxyType(dict(self.details)))


@dataclass(frozen=True)
class ConflictResolution:
    """OD-LEGAL: explicit resolution of a conflict by an authorized reviewer.

    Resolution is never automatic.  Every field is required so that the audit
    trail records *who* resolved the conflict, under which authority, when,
    why, on the basis of which evidence and source versions, and what the
    conflict state was before resolution.  See
    :func:`temporal_engine.amendments.resolve_conflict_as_authorized_reviewer`,
    which is the only supported entry point and requires an explicit
    :class:`temporal_engine.security.Approval`.
    """

    resolution_id: str
    conflict_id: str
    reviewer_id: str
    reviewer_authority: str
    reviewer_role: str
    resolved_at: datetime
    rationale: str
    evidence_refs: tuple[str, ...]
    source_versions: tuple[str, ...]
    previous_status: ConflictStatus
    approval_id: str

    def __post_init__(self) -> None:
        if not self.resolution_id or not self.conflict_id:
            raise ValueError("ConflictResolution requires resolution_id and conflict_id")
        if not self.reviewer_id or not self.reviewer_id.strip():
            raise ValueError("ConflictResolution requires a non-empty reviewer identity")
        if not self.reviewer_authority or not self.reviewer_authority.strip():
            raise ValueError("ConflictResolution requires reviewer authority/role")
        if not self.reviewer_role or not self.reviewer_role.strip():
            raise ValueError("ConflictResolution requires a reviewer role")
        if not self.rationale or not self.rationale.strip():
            raise ValueError("ConflictResolution requires a rationale")
        if not self.evidence_refs:
            raise ValueError("ConflictResolution requires at least one evidence reference")
        if not self.source_versions:
            raise ValueError("ConflictResolution requires at least one source version reference")
        if not self.approval_id:
            raise ValueError("ConflictResolution requires the id of the approving authority")
        if self.previous_status not in (
            ConflictStatus.POSSIBLE_CONFLICT,
            ConflictStatus.CONFLICTING_SOURCES,
            ConflictStatus.UNRESOLVED,
        ):
            raise ValueError(
                "previous_status must be an unresolved conflict state; "
                f"got {self.previous_status.value!r}"
            )
        # OD-LEGAL: store UTC; reject naive; normalize offsets.
        object.__setattr__(self, "resolved_at", ensure_utc(self.resolved_at))


@dataclass(frozen=True)
class RetentionRule:
    """OD-RET: how one record class is retained.

    Retention is an explicit policy decision, never an implicit permanent
    default.  A rule with ``mode=RETAIN_UNTIL`` names a date; a rule with
    ``mode=LEGAL_HOLD`` is retained regardless of any date until the hold is
    lifted by an authorized workflow.
    """

    retention_class: RetentionClass
    #: Default UNSPECIFIED: no duration decided; retained conservatively,
    #: cannot authorize deletion.  An owner-approved duration must name a mode.
    mode: RetentionMode = RetentionMode.UNSPECIFIED
    retain_until: date | None = None

    def __post_init__(self) -> None:
        # Invalid configuration must never be silently accepted; coerce
        # string forms but reject unknown class/mode values.
        if not isinstance(self.retention_class, RetentionClass):
            object.__setattr__(self, "retention_class", RetentionClass(self.retention_class))
        if not isinstance(self.mode, RetentionMode):
            object.__setattr__(self, "mode", RetentionMode(self.mode))
        if self.mode is RetentionMode.RETAIN_UNTIL and self.retain_until is None:
            raise ValueError("RETAIN_UNTIL requires retain_until")
        if self.mode is not RetentionMode.RETAIN_UNTIL and self.retain_until is not None:
            raise ValueError("retain_until is only valid for RETAIN_UNTIL")
        if self.mode is RetentionMode.LEGAL_HOLD and self.retain_until is not None:
            raise ValueError("LEGAL_HOLD must not carry retain_until")


@dataclass(frozen=True)
class RetentionPolicy:
    """OD-RET: configurable retention policy over record classes.

    Replaces the former unconditional permanent-retention defaults.
    The policy only ever *reports* a decision (``RETAIN`` or
    ``ELIGIBLE_FOR_AUTHORIZED_DELETION``); it never deletes anything, and
    deletion eligibility requires an explicit ``RETAIN_UNTIL`` rule whose
    date has passed (and no Legal Hold).  Missing or ``UNSPECIFIED`` rules
    retain conservatively and never authorize deletion.  A legal hold always
    wins.  Actual retention *durations* are an owner/legal decision, not an
    engineering default; no class is silently granted owner-approved
    indefinite retention by this policy object.
    """

    policy_id: str
    rules: tuple[RetentionRule, ...] = ()
    legal_hold: bool = False

    def __post_init__(self) -> None:
        if not self.policy_id or not self.policy_id.strip():
            raise ValueError("RetentionPolicy requires policy_id")
        seen: set[RetentionClass] = set()
        for rule in self.rules:
            if rule.retention_class in seen:
                raise ValueError(f"duplicate rule for {rule.retention_class.value}")
            seen.add(rule.retention_class)

    def rule_for(self, retention_class: RetentionClass) -> RetentionRule | None:
        for rule in self.rules:
            if rule.retention_class is retention_class:
                return rule
        return None

    def action_for(
        self,
        retention_class: RetentionClass,
        *,
        as_of: date,
        hold_classes: frozenset[RetentionClass] = frozenset(),
    ) -> RetentionAction:
        """Decide (never execute) the retention action for a record class.

        Only an explicit ``RETAIN_UNTIL`` rule whose ``retain_until`` has
        passed can yield ``ELIGIBLE_FOR_AUTHORIZED_DELETION``.  Legal Hold
        (policy-wide or per-class) always wins; missing, ``UNSPECIFIED``,
        ``RETAIN_INDEFINITE`` or ``LEGAL_HOLD`` rules always retain.  This
        never deletes and never authorizes deletion from missing/invalid
        policy information.
        """
        if self.legal_hold or retention_class in hold_classes:
            return RetentionAction.RETAIN
        rule = self.rule_for(retention_class)
        if rule is None:
            # No explicit rule: retain (conservative default, no silent deletion).
            return RetentionAction.RETAIN
        if rule.mode is RetentionMode.LEGAL_HOLD:
            return RetentionAction.RETAIN
        if rule.mode is RetentionMode.RETAIN_INDEFINITE:
            return RetentionAction.RETAIN
        if rule.mode is RetentionMode.UNSPECIFIED:
            return RetentionAction.RETAIN
        assert rule.retain_until is not None  # validated in RetentionRule
        if as_of <= rule.retain_until:
            return RetentionAction.RETAIN
        return RetentionAction.ELIGIBLE_FOR_AUTHORIZED_DELETION


#: OD-RET: default policy.  NOTHING is deleted by this policy.
#:
#: Conservative safe defaults, NOT a legally-approved retention schedule:
#:  * originals are always retained, no history rewrite (recorded OD-RET-001);
#:  * evidence integrity and audit history are never silently destroyed;
#:  * these classes are retained conservatively (and, with no deletion path,
#:    effectively indefinitely) but retention *durations* are an owner/legal
#:    decision made later (OD-RET-002), not an indefinite-retention claim;
#:  * DERIVED / CORRECTION have no explicit rule -> retained conservatively;
#:  * retention can be made explicit (``RETAIN_UNTIL`` / ``LEGAL_HOLD`` /
#:    ``RETAIN_INDEFINITE``) per class by an authorized policy;
#:  * ``action_for`` only ever *reports*; it never executes a deletion.
DEFAULT_RETENTION_POLICY = RetentionPolicy(
    policy_id="default-no-automatic-deletion",
    rules=(
        RetentionRule(RetentionClass.ORIGINAL, RetentionMode.RETAIN_INDEFINITE),
        RetentionRule(RetentionClass.EVIDENCE, RetentionMode.RETAIN_INDEFINITE),
        RetentionRule(RetentionClass.AUDIT, RetentionMode.RETAIN_INDEFINITE),
    ),
)
