from __future__ import annotations

import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from temporal_engine.domain import AuditRecord, LegalDate, LegalInterval, ProvisionVersion, TransactionInterval
from temporal_engine.storage import SQLiteStorage


def version(version_id: str, recorded_at: datetime) -> ProvisionVersion:
    return ProvisionVersion(
        version_id=version_id,
        provision_id="p1",
        original_text="synthetic",
        normalized_text="synthetic",
        legal_interval=LegalInterval(start=LegalDate.known(date(2020, 1, 1)), end=LegalDate.not_applicable()),
        transaction=TransactionInterval(recorded_at=recorded_at),
        source_id="synthetic-source",
        evidence_ids=("synthetic-evidence",),
    )


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.storage = SQLiteStorage(":memory:")
        self.storage.connection.execute("INSERT INTO jurisdictions(jurisdiction_id, name, level) VALUES ('synthetic-jurisdiction', 'Synthetic', 'COUNTRY')")
        self.storage.connection.execute(
            "INSERT INTO sources(source_id, source_name, source_owner, source_url_or_location, source_type, jurisdiction_id, license_or_rights_status, verification_status) VALUES ('synthetic-source', 'Synthetic', 'Synthetic', 'synthetic', 'SYNTHETIC', 'synthetic-jurisdiction', 'RIGHTS_UNKNOWN', 'UNVERIFIED')"
        )
        self.storage.connection.execute("INSERT INTO legal_instruments(instrument_id, jurisdiction_id, instrument_type, title, language) VALUES ('synthetic-instrument', 'synthetic-jurisdiction', 'OTHER', 'Synthetic', 'UNKNOWN')")
        self.storage.connection.execute("INSERT INTO legal_provisions(provision_id, instrument_id, provision_label, provision_type) VALUES ('p1', 'synthetic-instrument', 'Section 1', 'SECTION')")
        self.storage.connection.commit()

    def tearDown(self) -> None:
        self.storage.close()

    def test_schema_migration_and_foreign_keys(self) -> None:
        row = self.storage.connection.execute("SELECT version, name FROM schema_migrations").fetchone()
        self.assertEqual(row["version"], 1)
        self.assertEqual(self.storage.connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        self.assertEqual(self.storage.connection.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_append_only_versions_and_roundtrip(self) -> None:
        first = version("v1", datetime(2024, 1, 1, tzinfo=timezone.utc))
        second = version("v2", datetime(2024, 6, 1, tzinfo=timezone.utc))
        self.storage.append_provision_version(first)
        self.storage.append_provision_version(second)
        versions = self.storage.list_provision_versions("p1")
        self.assertEqual([v.version_id for v in versions], ["v1", "v2"])
        self.assertEqual(versions[0].original_text, "synthetic")
        with self.assertRaises(Exception):
            self.storage.connection.execute("UPDATE provision_versions SET original_text='x' WHERE version_id='v1'")
        self.storage.connection.rollback()

    def test_audit_append_only(self) -> None:
        record = AuditRecord(audit_id="a1", actor="synthetic", action="append", target_id="p1", occurred_at=datetime(2024, 1, 1, tzinfo=timezone.utc), details={"k": "v"})
        self.storage.append_audit(record)
        self.assertEqual(len(self.storage.audit_records()), 1)
        with self.assertRaises(Exception):
            self.storage.connection.execute("DELETE FROM audit_records WHERE audit_id='a1'")
        self.storage.connection.rollback()

    def test_audit_detail_email_keys_are_redacted(self) -> None:
        record = AuditRecord(
            audit_id="a-email", actor="synthetic", action="append", target_id="p1",
            occurred_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
            details={"contact@example.com": "v"},
        )
        self.storage.append_audit(record)
        stored = self.storage.audit_records()[0]
        self.assertNotIn("contact@example.com", stored.details)
        self.assertNotIn("@example.com", " ".join(stored.details.keys()))

    def test_audit_redacted_key_collisions_preserve_entries(self) -> None:
        record = AuditRecord(
            audit_id="a-collide", actor="synthetic", action="append", target_id="p1",
            occurred_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
            details={"a@example.com": "first", "b@example.com": "second"},
        )
        self.storage.append_audit(record)
        stored = self.storage.audit_records()[0]
        self.assertEqual(set(stored.details.values()), {"first", "second"})
        self.assertNotIn("@example.com", " ".join(stored.details.keys()))

    def test_audit_redacted_key_collision_with_literal_suffix_preserves_entries(self) -> None:
        record = AuditRecord(
            audit_id="a-collide-2", actor="synthetic", action="append", target_id="p1",
            occurred_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
            details={"a@example.com": "first", "b@example.com": "second", "[REDACTED]-2": "third"},
        )
        self.storage.append_audit(record)
        stored = self.storage.audit_records()[0]
        self.assertEqual(set(stored.details.values()), {"first", "second", "third"})

    def test_partial_database_fails_cleanly_at_open(self) -> None:
        import sqlite3

        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "partial.db"
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE jurisdictions (jurisdiction_id TEXT)")
            conn.commit()
            conn.close()
            with self.assertRaises(ValueError):
                SQLiteStorage(db)

    def test_reversible_migration_rollback_on_isolated_db(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "test.db"
            storage = SQLiteStorage(db)
            storage.connection.executescript(storage.rollback_sql())
            names = {row[0] for row in storage.connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            self.assertNotIn("provision_versions", names)
            storage.close()


if __name__ == "__main__":
    unittest.main()
