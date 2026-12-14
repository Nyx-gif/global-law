"""Append-only persistence abstraction and SQLite reference implementation.

No production database. No destructive migrations. No real data. Foreign keys
and transactional inserts are enabled. SQLite is a local test/reference store;
owner decision on production database is deferred.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass, is_dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Protocol, Sequence

from .domain import (
    AddressSource,
    AmendmentOperation,
    AmendmentOperationType,
    AuditRecord,
    CommencementEvent,
    ConditionFulfillment,
    ConflictStatus,
    DateKnowledge,
    DatePrecision,
    ExecutionStatus,
    LegalDate,
    LegalInterval,
    ProvisionVersion,
    Reversibility,
    SlotAddress,
    TransactionInterval,
    ValidationStatus,
    ensure_utc,
    legal_date_span,
)
from .security import redact_secrets

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "migrations" / "001_initial.sql"
ROLLBACK_PATH = Path(__file__).resolve().parents[2] / "migrations" / "001_initial.rollback.sql"


@dataclass(frozen=True)
class CommencementEventList:
    """Two-bucket commencement result.

    ``known`` holds rows with a system time, ordered by
    ``(recorded_at, event_id)``.  ``undated`` holds rows with no system time,
    ordered by ``event_id`` for determinism only.  The buckets are never merged:
    an unknown system time is a gap, not a row orderable against a cutoff.
    """

    known: tuple[CommencementEvent, ...]
    undated: tuple[CommencementEvent, ...]


class DanglingEvidenceError(Exception):
    """A condition fulfillment referenced evidence (or its condition event)
    that storage does not hold.

    Raised only by ``append_condition_fulfillment`` when SQLite rejects the
    insert on a foreign key: a semantic rejection naming the fulfillment and
    evidence ids, not a raw ``sqlite3.IntegrityError`` collapse.  Other
    integrity failures (e.g. a duplicate ``fulfillment_id``) still propagate
    as ``sqlite3.IntegrityError``.
    """


class Storage(Protocol):
    def append_provision_version(self, version: ProvisionVersion) -> None: ...
    def list_provision_versions(self, provision_id: str | None = None) -> tuple[ProvisionVersion, ...]: ...
    def append_amendment_operation(self, operation: AmendmentOperation) -> None: ...
    def list_amendment_operations(self, target_id: str | None = None) -> tuple[AmendmentOperation, ...]: ...
    def append_audit(self, record: AuditRecord) -> None: ...
    def audit_records(self) -> tuple[AuditRecord, ...]: ...
    def append_commencement_event(self, event: CommencementEvent) -> None: ...
    def list_commencement_events(
        self, target_id: str | None = None, known_at: datetime | None = None
    ) -> CommencementEventList: ...
    def append_condition_fulfillment(self, fulfillment: ConditionFulfillment) -> None: ...
    def list_condition_fulfillments(
        self, known_at: datetime | None = None
    ) -> tuple[ConditionFulfillment, ...]: ...


def commencement_events_for(
    storage: Storage,
    target_id: str | None = None,
    known_at: datetime | None = None,
) -> tuple[CommencementEvent, ...]:
    """Both storage buckets as one deterministic sequence: ``known`` then ``undated``.

    This is the only place callers turn the two-bucket storage result into the
    flat sequence the commencement gate takes, so nobody repeats the
    "known + undated at the cutoff" step.  ``known_at`` is pushed into SQL
    (indexed, inclusive) rather than filtered here; ``None`` fetches open.
    Order carries no meaning: the gate takes the max over known dates and a
    rank over bad statuses, and ``commencement_of`` sorts by ``event_id``
    itself, so swapping the buckets cannot change a verdict.  This helper adds
    no semantics; the gate remains the only meaning-maker.
    """
    events = storage.list_commencement_events(target_id=target_id, known_at=known_at)
    return events.known + events.undated


def condition_fulfillments_for(
    storage: Storage,
    known_at: datetime | None = None,
) -> tuple[ConditionFulfillment, ...]:
    """The one fetch for condition fulfillments; no semantic filtering.

    ``known_at`` is pushed into SQL on ``recorded_at`` only (inclusive).  With
    ``known_at=None`` the fetch is open and the gate applies each caller's
    cutoff.  An open fetch may include undated records; the
    verification helper ignores them, because an unknown system time is never
    "known".  This helper adds no meaning: the gate owns the verdict.
    """
    return storage.list_condition_fulfillments(known_at=known_at)


def _redact_details(details: dict) -> dict:
    redacted: dict[str, str] = {}
    for k, v in details.items():
        base_key = redact_secrets(str(k), include_pii_email=True)
        key = base_key
        suffix = 1
        while key in redacted:
            suffix += 1
            key = f"{base_key}-{suffix}"
        redacted[key] = redact_secrets(str(v), include_pii_email=True)
    return redacted


def _json_default(value: Any) -> Any:
    if is_dataclass(value):
        return asdict(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    return str(value)


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=_json_default)


def _legal_date_from_json(value: dict[str, Any] | None, fallback: LegalDate | None = None) -> LegalDate:
    if value is None:
        return fallback or LegalDate.unknown()
    raw_value = value.get("value")
    parsed: date | None = date.fromisoformat(raw_value) if isinstance(raw_value, str) else None
    if value.get("knowledge") is not None:
        knowledge = DateKnowledge(value["knowledge"])
    elif parsed is not None:
        knowledge = DateKnowledge.KNOWN
    else:
        knowledge = DateKnowledge.UNKNOWN
    # R9: don't fabricate; pick a precision consistent with `knowledge`/`value`
    # rather than always defaulting to UNKNOWN (which can't carry a value).
    if "precision" in value:
        precision = DatePrecision(value["precision"])
    elif parsed is not None and knowledge in (DateKnowledge.KNOWN, DateKnowledge.CONFLICTING, DateKnowledge.CONDITIONAL):
        precision = DatePrecision.DAY
    else:
        precision = DatePrecision.UNKNOWN
    return LegalDate(
        value=parsed,
        precision=precision,
        knowledge=knowledge,
        uncertainty=value.get("uncertainty"),
        original_text=value.get("original_text"),
    )


def _legal_date_json(value: LegalDate) -> str:
    return _json(
        {
            "value": _iso(value.value),
            "precision": value.precision.value,
            "knowledge": value.knowledge.value,
            "uncertainty": value.uncertainty,
            "original_text": value.original_text,
        }
    )


def _commencement_date_from_row(row: sqlite3.Row) -> LegalDate:
    raw_json = row["commencement_date_json"]
    if raw_json is not None:
        return _legal_date_from_json(json.loads(raw_json))
    raw_value = row["commencement_date"]
    knowledge = DateKnowledge(row["commencement_knowledge"])
    if raw_value is not None:
        value = date.fromisoformat(raw_value)
        if knowledge is DateKnowledge.KNOWN:
            return LegalDate.known(value, DatePrecision.DAY)
        if knowledge in (DateKnowledge.CONDITIONAL, DateKnowledge.CONFLICTING):
            return LegalDate(
                value=value, precision=DatePrecision.DAY, knowledge=knowledge
            )
        return LegalDate(
            value=None, precision=DatePrecision.UNKNOWN, knowledge=knowledge
        )
    if knowledge is DateKnowledge.NOT_APPLICABLE:
        return LegalDate.not_applicable()
    if knowledge is DateKnowledge.KNOWN:
        return LegalDate.unknown()
    return LegalDate(
        value=None, precision=DatePrecision.UNKNOWN, knowledge=knowledge
    )


def _commencement_event_from_row(row: sqlite3.Row) -> CommencementEvent:
    return CommencementEvent(
        event_id=row["event_id"],
        target_id=row["target_id"],
        commencement_date=_commencement_date_from_row(row),
        condition=row["condition"],
        unknown_date=bool(row["unknown_date"]),
        evidence_id=row["evidence_id"],
        source_amendment_id=row["source_amendment_id"],
        recorded_at=_datetime_from_json(row["recorded_at"]),
    )


def _condition_fulfillment_from_row(row: sqlite3.Row) -> ConditionFulfillment:
    return ConditionFulfillment(
        fulfillment_id=row["fulfillment_id"],
        condition_event_id=row["condition_event_id"],
        fulfilled_at=_legal_date_from_json(json.loads(row["fulfilled_at_json"])),
        evidence_id=row["evidence_id"],
        source_amendment_id=row["source_amendment_id"],
        recorded_at=_datetime_from_json(row["recorded_at"]),
    )


def _datetime_from_json(value: str | None) -> datetime | None:
    if value is None:
        return None
    return ensure_utc(datetime.fromisoformat(value))


def _encode_slot_address(address: SlotAddress | None) -> str | None:
    if address is None:
        return None
    return json.dumps(
        [list(segment) for segment in address.segments],
        ensure_ascii=False,
        separators=(",", ":"),
    )


def _decode_slot_address(text: str | None) -> SlotAddress | None:
    if text is None:
        return None
    try:
        raw = json.loads(text)
        return SlotAddress(tuple(tuple(pair) for pair in raw))
    except (TypeError, ValueError) as exc:
        raise ValueError("invalid slot_address JSON") from exc


def _require_audit_timestamp(value: str | None, audit_id: str | None = None) -> datetime:
    """Audit timestamps are mandatory; never fabricate a wall-clock value."""
    if value is None:
        raise ValueError(f"audit record {audit_id!r} has no occurred_at; refusing to fabricate time")
    return ensure_utc(datetime.fromisoformat(value))


def _legal_date_from_columns(
    row: sqlite3.Row,
    *,
    value_col: str,
    knowledge_col: str,
    precision_col: str,
    uncertainty_col: str,
    original_text_col: str,
) -> LegalDate:
    """Rebuild a :class:`LegalDate` from its columns, preserving precision.

    OD-TIME: precision, uncertainty and the original text are stored and
    reloaded verbatim; a missing value never becomes a fabricated date.
    Rows written before the precision columns existed (NULL) keep the old
    conservative reconstruction: DAY only when a concrete value exists.
    """
    keys = row.keys()
    raw_value = row[value_col]
    value = date.fromisoformat(raw_value) if raw_value else None
    knowledge = DateKnowledge(row[knowledge_col])
    if precision_col in keys and row[precision_col]:
        precision = DatePrecision(row[precision_col])
    else:
        precision = DatePrecision.DAY if value else DatePrecision.UNKNOWN
    uncertainty = row[uncertainty_col] if uncertainty_col in keys else None
    original_text = row[original_text_col] if original_text_col in keys else None
    return LegalDate(
        value=value,
        precision=precision,
        knowledge=knowledge,
        uncertainty=uncertainty,
        original_text=original_text,
    )


def _provision_version_from_row(row: sqlite3.Row) -> ProvisionVersion:
    legal_start = _legal_date_from_json(json.loads(row["legal_start_json"]) if "legal_start_json" in row.keys() else None)
    legal_end = _legal_date_from_json(json.loads(row["legal_end_json"]) if "legal_end_json" in row.keys() else None, LegalDate.not_applicable())
    # Prefer explicit JSON if schema has it; otherwise reconstruct from columns.
    if "legal_start_json" not in row.keys():
        legal_start = _legal_date_from_columns(
            row,
            value_col="legal_start",
            knowledge_col="legal_start_knowledge",
            precision_col="legal_start_precision",
            uncertainty_col="legal_start_uncertainty",
            original_text_col="legal_start_original_text",
        )
        legal_end = _legal_date_from_columns(
            row,
            value_col="legal_end",
            knowledge_col="legal_end_knowledge",
            precision_col="legal_end_precision",
            uncertainty_col="legal_end_uncertainty",
            original_text_col="legal_end_original_text",
        )
    recorded = _datetime_from_json(row["transaction_recorded_at"])
    if recorded is None:
        raise ValueError("missing transaction_recorded_at")
    if recorded.tzinfo is None:
        recorded = recorded.replace(tzinfo=timezone.utc)
    superseded = _datetime_from_json(row["transaction_superseded_at"])
    if superseded is not None and superseded.tzinfo is None:
        superseded = superseded.replace(tzinfo=timezone.utc)
    return ProvisionVersion(
        version_id=row["version_id"],
        provision_id=row["provision_id"],
        original_text=row["original_text"],
        normalized_text=row["normalized_text"],
        legal_interval=LegalInterval(
            start=legal_start,
            end=legal_end,
            start_inclusive=bool(row["legal_start_inclusive"]),
            end_inclusive=bool(row["legal_end_inclusive"]),
        ),
        transaction=TransactionInterval(recorded_at=recorded, superseded_at=superseded),
        source_id=row["source_id"],
        evidence_ids=tuple(json.loads(row["evidence_ids"])),
        content_hash=row["content_hash"],
        correction_of_version_id=row["correction_of_version_id"],
        unknown_fields=tuple(json.loads(row["unknown_fields"])),
        variant_kind=row["variant_kind"],
        repealed=bool(row["repealed"]),
        repeal_text=row["repeal_text"],
    )


class SQLiteStorage:
    def __init__(self, database: str | Path = ":memory:", schema_path: Path = SCHEMA_PATH) -> None:
        self.database = str(database)
        self.schema_path = schema_path
        self.connection = sqlite3.connect(self.database)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.execute("PRAGMA recursive_triggers = ON")
        if self.database != ":memory:":
            self.connection.execute("PRAGMA journal_mode = WAL")
        self.initialize()

    def initialize(self) -> None:
        tables = {
            row[0]
            for row in self.connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        _expected_tables = {
            "schema_migrations", "jurisdictions", "sources", "evidence",
            "legal_instruments", "legal_provisions", "instrument_versions",
            "provision_versions", "amendment_instruments", "amendment_operations",
            "repeal_events", "commencement_events", "transitional_provisions",
            "legal_citations", "audit_records",
        }
        if tables & _expected_tables:
            _missing_tables = sorted(_expected_tables - tables)
            if _missing_tables:
                raise ValueError(
                    "partial temporal database; missing tables: " + ", ".join(_missing_tables)
                )
            # Reopening an existing database must not re-run CREATE TABLE.  Add
            # the TASK_003B operation recorded-time column when an older DB
            # predates it; fresh DBs receive it from the schema directly.
            columns = {
                row[1]
                for row in self.connection.execute(
                    "PRAGMA table_info(amendment_operations)"
                ).fetchall()
            }
            if "recorded_at" not in columns:
                with self.connection:
                    self.connection.execute(
                        "ALTER TABLE amendment_operations ADD COLUMN recorded_at TEXT"
                    )
            columns = {
                row[1]
                for row in self.connection.execute(
                    "PRAGMA table_info(amendment_operations)"
                ).fetchall()
            }
            if "slot_address" not in columns:
                with self.connection:
                    self.connection.execute(
                        "ALTER TABLE amendment_operations ADD COLUMN slot_address TEXT"
                    )
            if "address_source" not in columns:
                with self.connection:
                    self.connection.execute(
                        "ALTER TABLE amendment_operations ADD COLUMN address_source TEXT"
                    )
            commencement_columns = {
                row[1]
                for row in self.connection.execute(
                    "PRAGMA table_info(commencement_events)"
                ).fetchall()
            }
            with self.connection:
                if "recorded_at" not in commencement_columns:
                    self.connection.execute(
                        "ALTER TABLE commencement_events ADD COLUMN recorded_at TEXT"
                    )
                if "commencement_lower" not in commencement_columns:
                    self.connection.execute(
                        "ALTER TABLE commencement_events ADD COLUMN commencement_lower TEXT"
                    )
                if "commencement_upper" not in commencement_columns:
                    self.connection.execute(
                        "ALTER TABLE commencement_events ADD COLUMN commencement_upper TEXT"
                    )
                if "precision_kind" not in commencement_columns:
                    self.connection.execute(
                        "ALTER TABLE commencement_events ADD COLUMN precision_kind TEXT"
                    )
                if "commencement_date_json" not in commencement_columns:
                    self.connection.execute(
                        "ALTER TABLE commencement_events ADD COLUMN commencement_date_json TEXT"
                    )
                self.connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_commencement_events_target_recorded "
                    "ON commencement_events(target_id, recorded_at, event_id)"
                )
                self.connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_commencement_events_recorded "
                    "ON commencement_events(recorded_at, event_id)"
                )
                self.connection.execute(
                    "CREATE TABLE IF NOT EXISTS condition_fulfillments ("
                    "fulfillment_id TEXT PRIMARY KEY, "
                    "condition_event_id TEXT NOT NULL REFERENCES commencement_events(event_id), "
                    "fulfilled_at_json TEXT NOT NULL, "
                    "evidence_id TEXT NOT NULL REFERENCES evidence(evidence_id), "
                    "source_amendment_id TEXT, "
                    "recorded_at TEXT)"
                )
                self.connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_condition_fulfillments_event_recorded "
                    "ON condition_fulfillments(condition_event_id, recorded_at)"
                )
                self.connection.execute(
                    "CREATE TRIGGER IF NOT EXISTS condition_fulfillments_append_only_update "
                    "BEFORE UPDATE ON condition_fulfillments BEGIN SELECT RAISE(ABORT, 'append-only'); END"
                )
                self.connection.execute(
                    "CREATE TRIGGER IF NOT EXISTS condition_fulfillments_append_only_delete "
                    "BEFORE DELETE ON condition_fulfillments BEGIN SELECT RAISE(ABORT, 'append-only'); END"
                )
            return
        schema = self.schema_path.read_text(encoding="utf-8")
        with self.connection:
            self.connection.executescript(schema)

    def close(self) -> None:
        self.connection.close()

    def append_provision_version(self, version: ProvisionVersion) -> None:
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO provision_versions(
                    version_id, provision_id, original_text, normalized_text,
                    legal_start, legal_end, legal_start_inclusive, legal_end_inclusive,
                    legal_start_knowledge, legal_end_knowledge,
                    legal_start_precision, legal_start_uncertainty, legal_start_original_text,
                    legal_end_precision, legal_end_uncertainty, legal_end_original_text,
                    transaction_recorded_at, transaction_superseded_at,
                    source_id, evidence_ids, content_hash, correction_of_version_id,
                    unknown_fields, variant_kind, repealed, repeal_text
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    version.version_id,
                    version.provision_id,
                    version.original_text,
                    version.normalized_text,
                    _iso(version.legal_interval.start.value),
                    _iso(version.legal_interval.end.value),
                    int(version.legal_interval.start_inclusive),
                    int(version.legal_interval.end_inclusive),
                    version.legal_interval.start.knowledge.value,
                    version.legal_interval.end.knowledge.value,
                    version.legal_interval.start.precision.value,
                    version.legal_interval.start.uncertainty,
                    version.legal_interval.start.original_text,
                    version.legal_interval.end.precision.value,
                    version.legal_interval.end.uncertainty,
                    version.legal_interval.end.original_text,
                    _iso_dt(version.transaction.recorded_at),
                    _iso_dt(version.transaction.superseded_at),
                    version.source_id,
                    _json(list(version.evidence_ids)),
                    version.content_hash,
                    version.correction_of_version_id,
                    _json(list(version.unknown_fields)),
                    version.variant_kind,
                    int(version.repealed),
                    version.repeal_text,
                ),
            )

    def list_provision_versions(self, provision_id: str | None = None) -> tuple[ProvisionVersion, ...]:
        sql = "SELECT * FROM provision_versions"
        params: tuple[Any, ...] = ()
        if provision_id is not None:
            sql += " WHERE provision_id = ?"
            params = (provision_id,)
        sql += " ORDER BY provision_id, transaction_recorded_at, version_id"
        rows = self.connection.execute(sql, params).fetchall()
        return tuple(_provision_version_from_row(row) for row in rows)

    def append_amendment_operation(self, operation: AmendmentOperation) -> None:
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO amendment_operations(
                    operation_id, operation_type, target_id, source_amendment_id,
                    evidence_id, effective_date, effective_knowledge,
                    effective_precision, effective_uncertainty, effective_original_text,
                    original_text_reference, resulting_text_reference,
                    execution_status, validation_status, conflict_status, reversibility,
                    corrects_operation_id, correction_relationship, legal_order,
                    old_text, new_text, insert_text, delete_text, repeal_text,
                    new_provision_number, new_container, new_scope, new_effective_date,
                    new_effective_knowledge, new_effective_precision,
                    new_effective_uncertainty, new_effective_original_text,
                    payload, evidence_ids, recorded_at, slot_address, address_source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    operation.operation_id,
                    operation.operation_type.value,
                    operation.target_id,
                    operation.source_amendment_id,
                    operation.evidence_id,
                    _iso(operation.effective_date.value),
                    operation.effective_date.knowledge.value,
                    operation.effective_date.precision.value,
                    operation.effective_date.uncertainty,
                    operation.effective_date.original_text,
                    operation.original_text_reference,
                    operation.resulting_text_reference,
                    operation.execution_status.value,
                    operation.validation_status.value,
                    operation.conflict_status.value,
                    operation.reversibility.value,
                    operation.corrects_operation_id,
                    operation.correction_relationship,
                    operation.legal_order,
                    operation.old_text,
                    operation.new_text,
                    operation.insert_text,
                    operation.delete_text,
                    operation.repeal_text,
                    operation.new_provision_number,
                    operation.new_container,
                    operation.new_scope,
                    _iso(operation.new_effective_date.value) if operation.new_effective_date else None,
                    operation.new_effective_date.knowledge.value if operation.new_effective_date else None,
                    operation.new_effective_date.precision.value if operation.new_effective_date else None,
                    operation.new_effective_date.uncertainty if operation.new_effective_date else None,
                    operation.new_effective_date.original_text if operation.new_effective_date else None,
                    _json(dict(operation.payload)),
                    _json(list(operation.evidence_ids)),
                    _iso_dt(operation.recorded_at),
                    _encode_slot_address(operation.slot_address),
                    operation.address_source.value if operation.address_source is not None else None,
                ),
            )

    def list_amendment_operations(self, target_id: str | None = None) -> tuple[AmendmentOperation, ...]:
        sql = "SELECT * FROM amendment_operations"
        params: tuple[Any, ...] = ()
        if target_id is not None:
            sql += " WHERE target_id = ?"
            params = (target_id,)
        sql += " ORDER BY effective_date, legal_order, source_amendment_id, operation_id"
        rows = self.connection.execute(sql, params).fetchall()
        return tuple(_operation_from_row(row) for row in rows)

    def append_commencement_event(self, event: CommencementEvent) -> None:
        lower, upper = legal_date_span(event.commencement_date)
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO commencement_events(
                    event_id, target_id, commencement_date, commencement_knowledge,
                    condition, unknown_date, evidence_id, source_amendment_id,
                    recorded_at, commencement_lower, commencement_upper,
                    precision_kind, commencement_date_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.target_id,
                    _iso(event.commencement_date.value),
                    event.commencement_date.knowledge.value,
                    event.condition,
                    int(event.unknown_date),
                    event.evidence_id,
                    event.source_amendment_id,
                    _iso_dt(event.recorded_at),
                    _iso(lower),
                    _iso(upper),
                    event.commencement_date.precision.value,
                    _legal_date_json(event.commencement_date),
                ),
            )

    def list_commencement_events(
        self, target_id: str | None = None, known_at: datetime | None = None
    ) -> CommencementEventList:
        """Return commencement events in two buckets.

        ``known`` is ordered by ``(recorded_at, event_id)``.  ``undated`` is
        ordered by ``event_id`` for determinism only.  With ``known_at``, ``known``
        is limited to ``recorded_at <= known_at`` (inclusive); rows recorded after
        the cutoff are in neither bucket.  ``undated`` is always returned in full:
        an unknown system time is a gap, not an event from before the cutoff.  A
        naive ``known_at`` raises ``ValueError``.
        """
        cutoff = _iso_dt(known_at)  # ensure_utc: naive -> ValueError

        known_where = ["recorded_at IS NOT NULL"]
        known_params: list[object] = []
        undated_where = ["recorded_at IS NULL"]
        undated_params: list[object] = []
        if target_id is not None:
            known_where.append("target_id = ?")
            undated_where.append("target_id = ?")
            known_params.append(target_id)
            undated_params.append(target_id)
        if cutoff is not None:
            known_where.append("recorded_at <= ?")
            known_params.append(cutoff)

        known_rows = self.connection.execute(
            "SELECT * FROM commencement_events WHERE "
            + " AND ".join(known_where)
            + " ORDER BY recorded_at, event_id",
            tuple(known_params),
        ).fetchall()
        undated_rows = self.connection.execute(
            "SELECT * FROM commencement_events WHERE "
            + " AND ".join(undated_where)
            + " ORDER BY event_id",
            tuple(undated_params),
        ).fetchall()
        return CommencementEventList(
            known=tuple(_commencement_event_from_row(row) for row in known_rows),
            undated=tuple(_commencement_event_from_row(row) for row in undated_rows),
        )

    def append_condition_fulfillment(self, fulfillment: ConditionFulfillment) -> None:
        if (
            not fulfillment.fulfillment_id
            or not fulfillment.condition_event_id
            or not fulfillment.evidence_id
        ):
            raise ValueError(
                "condition fulfillment requires fulfillment_id, "
                "condition_event_id and evidence_id"
            )
        try:
            with self.connection:
                self.connection.execute(
                    """
                    INSERT INTO condition_fulfillments(
                        fulfillment_id, condition_event_id, fulfilled_at_json,
                        evidence_id, source_amendment_id, recorded_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        fulfillment.fulfillment_id,
                        fulfillment.condition_event_id,
                        _legal_date_json(fulfillment.fulfilled_at),
                        fulfillment.evidence_id,
                        fulfillment.source_amendment_id,
                        _iso_dt(fulfillment.recorded_at),
                    ),
                )
        except sqlite3.IntegrityError as exc:
            if "FOREIGN KEY" not in str(exc):
                raise
            raise DanglingEvidenceError(
                f"condition fulfillment {fulfillment.fulfillment_id!r} rejected: "
                f"evidence_id={fulfillment.evidence_id!r} "
                f"condition_event_id={fulfillment.condition_event_id!r}: {exc}"
            ) from exc

    def list_condition_fulfillments(
        self, known_at: datetime | None = None
    ) -> tuple[ConditionFulfillment, ...]:
        """All records, or only ``recorded_at <= known_at`` (inclusive).

        The SQL filter is on ``recorded_at`` only; ``target_id``, condition
        text, evidence and fulfillment date are never filtered in SQL.  A
        naive ``known_at`` raises ``ValueError``; undated rows are excluded by
        a cutoff and returned by an open fetch.
        """
        cutoff = _iso_dt(known_at)  # ensure_utc: naive -> ValueError
        sql = "SELECT * FROM condition_fulfillments"
        params: tuple[object, ...] = ()
        if cutoff is not None:
            sql += " WHERE recorded_at <= ?"
            params = (cutoff,)
        sql += " ORDER BY condition_event_id, recorded_at, fulfillment_id"
        rows = self.connection.execute(sql, params).fetchall()
        return tuple(_condition_fulfillment_from_row(row) for row in rows)

    def append_audit(self, record: AuditRecord) -> None:
        with self.connection:
            self.connection.execute(
                "INSERT INTO audit_records(audit_id, actor, action, target_id, occurred_at, details, tenant_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (redact_secrets(record.audit_id, include_pii_email=True), redact_secrets(record.actor, include_pii_email=True), redact_secrets(record.action, include_pii_email=True), redact_secrets(record.target_id, include_pii_email=True), _iso_dt(record.occurred_at), _json(_redact_details(dict(record.details))), (redact_secrets(record.tenant_id, include_pii_email=True) if record.tenant_id else None)),
            )

    def audit_records(self) -> tuple[AuditRecord, ...]:
        rows = self.connection.execute("SELECT * FROM audit_records ORDER BY occurred_at, audit_id").fetchall()
        return tuple(
            AuditRecord(
                audit_id=row["audit_id"],
                actor=row["actor"],
                action=row["action"],
                target_id=row["target_id"],
                occurred_at=_require_audit_timestamp(row["occurred_at"], row["audit_id"]),
                details=json.loads(row["details"]),
                tenant_id=row["tenant_id"],
            )
            for row in rows
        )

    def rollback_sql(self) -> str:
        return ROLLBACK_PATH.read_text(encoding="utf-8")


def _operation_from_row(row: sqlite3.Row) -> AmendmentOperation:
    keys = row.keys()
    effective = _legal_date_from_columns(
        row,
        value_col="effective_date",
        knowledge_col="effective_knowledge",
        precision_col="effective_precision",
        uncertainty_col="effective_uncertainty",
        original_text_col="effective_original_text",
    )
    new_effective: LegalDate | None = None
    knowledge_col = "new_effective_knowledge"
    if knowledge_col in keys and row[knowledge_col] is not None:
        # Rebuild verbatim, including non-KNOWN states (never forced to known).
        new_effective = LegalDate(
            value=date.fromisoformat(row["new_effective_date"]) if row["new_effective_date"] else None,
            precision=DatePrecision(row["new_effective_precision"]) if row["new_effective_precision"] else (DatePrecision.DAY if row["new_effective_date"] else DatePrecision.UNKNOWN),
            knowledge=DateKnowledge(row[knowledge_col]),
            uncertainty=row["new_effective_uncertainty"] if "new_effective_uncertainty" in keys else None,
            original_text=row["new_effective_original_text"] if "new_effective_original_text" in keys else None,
        )
    elif row["new_effective_date"]:
        new_effective = LegalDate.known(date.fromisoformat(row["new_effective_date"]))
    return AmendmentOperation(
        operation_id=row["operation_id"],
        operation_type=AmendmentOperationType(row["operation_type"]),
        target_id=row["target_id"],
        source_amendment_id=row["source_amendment_id"],
        evidence_id=row["evidence_id"],
        effective_date=effective,
        original_text_reference=row["original_text_reference"],
        resulting_text_reference=row["resulting_text_reference"],
        execution_status=ExecutionStatus(row["execution_status"]),
        validation_status=ValidationStatus(row["validation_status"]),
        conflict_status=ConflictStatus(row["conflict_status"]),
        reversibility=Reversibility(row["reversibility"]),
        corrects_operation_id=row["corrects_operation_id"],
        correction_relationship=row["correction_relationship"],
        legal_order=row["legal_order"],
        old_text=row["old_text"],
        new_text=row["new_text"],
        insert_text=row["insert_text"],
        delete_text=row["delete_text"],
        repeal_text=row["repeal_text"],
        new_provision_number=row["new_provision_number"],
        new_container=row["new_container"],
        new_scope=row["new_scope"],
        new_effective_date=new_effective,
        payload=json.loads(row["payload"]),
        evidence_ids=tuple(json.loads(row["evidence_ids"])),
        recorded_at=_datetime_from_json(row["recorded_at"]) if "recorded_at" in keys and row["recorded_at"] else None,
        slot_address=_decode_slot_address(row["slot_address"]) if "slot_address" in keys else None,
        address_source=AddressSource(row["address_source"]) if "address_source" in keys and row["address_source"] is not None else None,
    )


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _iso_dt(value: datetime | None) -> str | None:
    # Persist UTC ISO-8601 so lexicographic ordering == chronological.
    return ensure_utc(value).isoformat() if value else None
