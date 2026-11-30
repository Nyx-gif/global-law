"""Append-only persistence abstraction and SQLite reference implementation.

No production database. No destructive migrations. No real data. Foreign keys
and transactional inserts are enabled. SQLite is a local test/reference store;
owner decision on production database is deferred.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, is_dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Protocol, Sequence

from .domain import (
    AmendmentOperation,
    AmendmentOperationType,
    AuditRecord,
    ConflictStatus,
    DateKnowledge,
    DatePrecision,
    ExecutionStatus,
    LegalDate,
    LegalInterval,
    ProvisionVersion,
    Reversibility,
    TransactionInterval,
    ValidationStatus,
)

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "migrations" / "001_initial.sql"
ROLLBACK_PATH = Path(__file__).resolve().parents[2] / "migrations" / "001_initial.rollback.sql"


class Storage(Protocol):
    def append_provision_version(self, version: ProvisionVersion) -> None: ...
    def list_provision_versions(self, provision_id: str | None = None) -> tuple[ProvisionVersion, ...]: ...
    def append_amendment_operation(self, operation: AmendmentOperation) -> None: ...
    def list_amendment_operations(self, target_id: str | None = None) -> tuple[AmendmentOperation, ...]: ...
    def append_audit(self, record: AuditRecord) -> None: ...
    def audit_records(self) -> tuple[AuditRecord, ...]: ...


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
        return fallback or LegalDate.not_applicable()
    raw_value = value.get("value")
    parsed: date | None = date.fromisoformat(raw_value) if isinstance(raw_value, str) else None
    return LegalDate(
        value=parsed,
        precision=DatePrecision(value.get("precision", DatePrecision.DAY.value)),
        knowledge=DateKnowledge(value.get("knowledge", DateKnowledge.KNOWN.value)),
        uncertainty=value.get("uncertainty"),
        original_text=value.get("original_text"),
    )


def _datetime_from_json(value: str | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(value)


def _provision_version_from_row(row: sqlite3.Row) -> ProvisionVersion:
    legal_start = _legal_date_from_json(json.loads(row["legal_start_json"]) if "legal_start_json" in row.keys() else None)
    legal_end = _legal_date_from_json(json.loads(row["legal_end_json"]) if "legal_end_json" in row.keys() else None, LegalDate.not_applicable())
    # Prefer explicit JSON if schema has it; otherwise reconstruct minimal known dates.
    if "legal_start_json" not in row.keys():
        start_knowledge = DateKnowledge(row["legal_start_knowledge"])
        end_knowledge = DateKnowledge(row["legal_end_knowledge"])
        legal_start = LegalDate(
            value=date.fromisoformat(row["legal_start"]) if row["legal_start"] else None,
            precision=DatePrecision.DAY if row["legal_start"] else DatePrecision.UNKNOWN,
            knowledge=start_knowledge,
        )
        legal_end = LegalDate(
            value=date.fromisoformat(row["legal_end"]) if row["legal_end"] else None,
            precision=DatePrecision.DAY if row["legal_end"] else DatePrecision.UNKNOWN,
            knowledge=end_knowledge,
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
                    transaction_recorded_at, transaction_superseded_at,
                    source_id, evidence_ids, content_hash, correction_of_version_id,
                    unknown_fields, variant_kind, repealed, repeal_text
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                    original_text_reference, resulting_text_reference,
                    execution_status, validation_status, conflict_status, reversibility,
                    corrects_operation_id, correction_relationship, legal_order,
                    old_text, new_text, insert_text, delete_text, repeal_text,
                    new_provision_number, new_container, new_scope, new_effective_date,
                    payload, evidence_ids
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    operation.operation_id,
                    operation.operation_type.value,
                    operation.target_id,
                    operation.source_amendment_id,
                    operation.evidence_id,
                    _iso(operation.effective_date.value),
                    operation.effective_date.knowledge.value,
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
                    _json(dict(operation.payload)),
                    _json(list(operation.evidence_ids)),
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

    def append_audit(self, record: AuditRecord) -> None:
        with self.connection:
            self.connection.execute(
                "INSERT INTO audit_records(audit_id, actor, action, target_id, occurred_at, details, tenant_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (record.audit_id, record.actor, record.action, record.target_id, _iso_dt(record.occurred_at), _json(dict(record.details)), record.tenant_id),
            )

    def audit_records(self) -> tuple[AuditRecord, ...]:
        rows = self.connection.execute("SELECT * FROM audit_records ORDER BY occurred_at, audit_id").fetchall()
        return tuple(
            AuditRecord(
                audit_id=row["audit_id"],
                actor=row["actor"],
                action=row["action"],
                target_id=row["target_id"],
                occurred_at=_datetime_from_json(row["occurred_at"]) or datetime.now(timezone.utc),
                details=json.loads(row["details"]),
                tenant_id=row["tenant_id"],
            )
            for row in rows
        )

    def rollback_sql(self) -> str:
        return ROLLBACK_PATH.read_text(encoding="utf-8")


def _operation_from_row(row: sqlite3.Row) -> AmendmentOperation:
    effective = LegalDate(
        value=date.fromisoformat(row["effective_date"]) if row["effective_date"] else None,
        precision=DatePrecision.DAY if row["effective_date"] else DatePrecision.UNKNOWN,
        knowledge=DateKnowledge(row["effective_knowledge"]),
    )
    new_effective = LegalDate.known(date.fromisoformat(row["new_effective_date"])) if row["new_effective_date"] else None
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
    )


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _iso_dt(value: datetime | None) -> str | None:
    return value.isoformat() if value else None
