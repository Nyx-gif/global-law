"""STEP11-D12: structural slot identity for ``detect_conflicts`` (synthetic only).

Covers ``SlotAddress`` construction/normalization, the Q2.1 relation matrix,
the labelled unknown/provisional holds through the single replay gate, and
the storage round-trip including the ``NULL`` vs ``"[]"`` distinction and
old-database open.  No test here uses subtests.
"""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from dataclasses import replace
from datetime import date
from pathlib import Path

from temporal_engine.amendments import detect_conflicts, replay_amendments
from temporal_engine.domain import (
    AddressSource,
    AmendmentOperationType,
    ConflictStatus,
    ExecutionStatus,
    SlotAddress,
    SlotRelation,
    UncertaintyStatus,
    WHOLE_TARGET,
)
from temporal_engine.storage import SQLiteStorage

from step08_scenarios import REC, SYN, T1, base, op, prov

A5 = SlotAddress((("article", "5"),))
A5_2 = SlotAddress((("article", "5"), ("paragraph", "2")))
A5_3 = SlotAddress((("article", "5"), ("paragraph", "3")))
EXPLICIT = AddressSource.EXPLICIT
DERIVED = AddressSource.DERIVED
LEGACY_SCHEMA = (
    Path(__file__).resolve().parent / "fixtures" / "step09_legacy_schema_001.sql"
)


def _op(oid, eff, new_text, *, old_text="original",
        otype=AmendmentOperationType.REPLACE_TEXT, recorded_at=T1,
        slot_address=None, address_source=None, legal_order=0,
        new_effective_date=None):
    operation = op(
        oid, eff, new_text, otype=otype, recorded_at=recorded_at,
        old_text=old_text, legal_order=legal_order,
        new_effective_date=new_effective_date,
    )
    changes = {}
    if slot_address is not None:
        changes["slot_address"] = slot_address
    if address_source is not None:
        changes["address_source"] = address_source
    return replace(operation, **changes) if changes else operation


def _kinds(conflicts):
    return [c.kind for c in conflicts]


def _seed_chain(connection: sqlite3.Connection) -> None:
    connection.execute(
        "INSERT INTO jurisdictions(jurisdiction_id, name, level) "
        "VALUES ('jur1', 'Synthetic', 'COUNTRY')"
    )
    connection.execute(
        "INSERT INTO sources(source_id, source_name, source_owner, "
        "source_url_or_location, source_type, jurisdiction_id, "
        "license_or_rights_status, verification_status) VALUES "
        "('src1', 'Synthetic', 'Synthetic', 'synthetic', 'SYNTHETIC', "
        "'jur1', 'RIGHTS_UNKNOWN', 'UNVERIFIED')"
    )
    connection.execute(
        "INSERT INTO evidence(evidence_id, source_id, source_reference, "
        "original_source_reference, document_hash, acquisition_timestamp, "
        "evidence_verification_status, human_review_status) VALUES "
        "('ev', 'src1', 'synthetic', 'synthetic', "
        "'0000000000000000000000000000000000000000000000000000000000000000', "
        "'2024-01-01T00:00:00+00:00', 'VERIFIED', 'REVIEWED')"
    )
    connection.execute(
        "INSERT INTO amendment_instruments(amendment_id, jurisdiction_id, "
        "title, source_id, amendment_type) VALUES "
        "('amd', 'jur1', 'Synthetic amendment', 'src1', 'AMENDMENT')"
    )
    connection.commit()


class SlotAddressModelTests(unittest.TestCase):
    def test_slot_address_rejects_unknown_level(self) -> None:
        with self.assertRaises(ValueError):
            SlotAddress((("section", "1"),))
        with self.assertRaises(ValueError):
            SlotAddress((("article", "5"), ("chapter", "2")))

    def test_slot_address_rejects_duplicate_and_non_ascending_levels(self) -> None:
        with self.assertRaises(ValueError):
            SlotAddress((("article", "5"), ("article", "5")))
        with self.assertRaises(ValueError):
            SlotAddress((("paragraph", "2"), ("article", "5")))
        with self.assertRaises(ValueError):
            SlotAddress((("article", "5"), ("paragraph", "2"), ("item", "1"), ("paragraph", "3")))

    def test_slot_address_rejects_empty_label(self) -> None:
        with self.assertRaises(ValueError):
            SlotAddress((("article", ""),))
        with self.assertRaises(ValueError):
            SlotAddress((("paragraph", "   "),))

    def test_slot_address_normalizes_arabic_indic_digits_and_case(self) -> None:
        arabic = SlotAddress((("article", "٥"),))
        ascii_form = SlotAddress((("article", "5"),))
        self.assertEqual(arabic, ascii_form)
        self.assertEqual(arabic.segments, (("article", "5"),))
        self.assertEqual(arabic.relation(ascii_form), SlotRelation.EQUAL)
        # NFKC (fullwidth digit five) + trim.
        self.assertEqual(
            SlotAddress((("article", " ５ "),)), ascii_form)
        # Latin casefold.
        upper = SlotAddress((("article", "5"), ("letter", "B")))
        lower = SlotAddress((("article", "5"), ("letter", "b")))
        self.assertEqual(upper, lower)
        self.assertEqual(upper.segments, (("article", "5"), ("letter", "b")))

    def test_slot_address_and_source_pairing_repeal_and_metadata_rules(self) -> None:
        plain = _op("x", date(2022, 1, 1), "X")
        with self.assertRaises(ValueError):
            replace(plain, slot_address=A5_2)
        with self.assertRaises(ValueError):
            replace(plain, address_source=EXPLICIT)
        addressed = replace(plain, slot_address=A5_2, address_source=EXPLICIT)
        self.assertEqual(addressed.slot_address, A5_2)
        self.assertIs(addressed.address_source, EXPLICIT)
        self.assertIsNone(plain.slot_address)
        self.assertIsNone(plain.address_source)
        # Repeal: a supplied address must be the whole target with EXPLICIT.
        repeal = _op(
            "r", date(2022, 1, 1), None,
            otype=AmendmentOperationType.REPEAL_PROVISION)
        self.assertIsNone(repeal.slot_address)
        whole = replace(repeal, slot_address=WHOLE_TARGET, address_source=EXPLICIT)
        self.assertEqual(whole.slot_address, SlotAddress(()))
        with self.assertRaises(ValueError):
            replace(repeal, slot_address=A5_2, address_source=EXPLICIT)
        with self.assertRaises(ValueError):
            replace(repeal, slot_address=WHOLE_TARGET, address_source=DERIVED)
        # Metadata operations carry no document slot address.
        for otype in (
            AmendmentOperationType.RENUMBER_PROVISION,
            AmendmentOperationType.MOVE_PROVISION,
            AmendmentOperationType.MODIFY_SCOPE,
        ):
            meta = _op("m", date(2022, 1, 1), None, otype=otype)
            self.assertIsNone(meta.slot_address)
            with self.assertRaises(ValueError):
                replace(meta, slot_address=A5_2, address_source=EXPLICIT)

    def test_slot_relation_matrix_and_empty_address(self) -> None:
        a5p2i3 = SlotAddress((("article", "5"), ("paragraph", "2"), ("item", "3")))
        a5i3 = SlotAddress((("article", "5"), ("item", "3")))
        a5letter_b = SlotAddress((("article", "5"), ("letter", "b")))
        a6p2 = SlotAddress((("article", "6"), ("paragraph", "2")))
        para2_only = SlotAddress((("paragraph", "2"),))
        whole = SlotAddress(())
        self.assertEqual(A5_2.relation(A5_2), SlotRelation.EQUAL)
        self.assertEqual(A5.relation(a5p2i3), SlotRelation.CONTAINS)
        self.assertEqual(a5p2i3.relation(A5), SlotRelation.CONTAINED)
        self.assertEqual(A5_2.relation(a5p2i3), SlotRelation.CONTAINS)
        self.assertEqual(A5_2.relation(A5_3), SlotRelation.DISJOINT)
        self.assertEqual(A5_2.relation(a6p2), SlotRelation.DISJOINT)
        self.assertEqual(a5i3.relation(a5p2i3), SlotRelation.UNKNOWN)
        self.assertEqual(a5i3.relation(a5letter_b), SlotRelation.UNKNOWN)
        self.assertEqual(whole.relation(A5_2), SlotRelation.CONTAINS)
        self.assertEqual(A5_2.relation(whole), SlotRelation.CONTAINED)
        self.assertEqual(whole.relation(whole), SlotRelation.EQUAL)
        self.assertEqual(para2_only.relation(A5_2), SlotRelation.UNKNOWN)


class SlotRuleV3Tests(unittest.TestCase):
    def test_ocr_variant_pair_conflicts_and_text_mutant_would_miss_it(self) -> None:
        def literal_overlap(x: str, y: str) -> bool:
            return x == y or x in y or y in x

        first = _op(
            "a", date(2022, 1, 1), "A", old_text="alpha bravo",
            slot_address=A5_2, address_source=EXPLICIT)
        second = _op(
            "b", date(2022, 1, 1), "B", old_text="alpha  bravo",
            slot_address=A5_2, address_source=EXPLICIT)
        # The text mutant (literal overlap over old_text) misses this pair.
        self.assertFalse(literal_overlap(first.old_text, second.old_text))
        conflicts = detect_conflicts([first, second])
        self.assertEqual(_kinds(conflicts), ["SAME_SLOT_AMBIGUOUS"])

    def test_reverse_pair_different_paragraphs_identical_text_is_not_conflict(self) -> None:
        first = _op(
            "a", date(2022, 1, 1), "A", old_text="original",
            slot_address=A5_2, address_source=EXPLICIT)
        second = _op(
            "b", date(2023, 1, 1), "B", old_text="original",
            slot_address=A5_3, address_source=EXPLICIT)
        conflicts = detect_conflicts([first, second])
        self.assertEqual(conflicts, ())
        self.assertNotIn(
            "CONFLICTING_EFFECTIVE_DATES", _kinds(conflicts))

    def test_containment_pair_whole_article_vs_paragraph_conflicts(self) -> None:
        whole_article = _op(
            "a", date(2022, 1, 1), "A", slot_address=A5,
            address_source=EXPLICIT)
        paragraph = _op(
            "b", date(2022, 1, 1), "B", slot_address=A5_2,
            address_source=EXPLICIT)
        conflicts = detect_conflicts([whole_article, paragraph])
        self.assertEqual(_kinds(conflicts), ["SAME_SLOT_AMBIGUOUS"])

    def test_unaddressed_pair_is_labelled_hold_not_applied(self) -> None:
        ops = [
            _op("a", date(2022, 1, 1), "A"),
            _op("b", date(2022, 1, 1), "B"),
        ]
        result = replay_amendments(
            base_versions=[base()], operations=ops, provisions=prov(),
            recorded_at=REC)
        self.assertEqual(_kinds(result.conflicts), ["SLOT_UNKNOWN"])
        self.assertEqual(
            result.conflicts[0].conflict_status,
            ConflictStatus.POSSIBLE_CONFLICT)
        applications = {a.operation_id: a for a in result.applications}
        self.assertEqual(set(applications), {"a", "b"})
        for application in applications.values():
            self.assertEqual(application.status, ExecutionStatus.UNRESOLVED)
            self.assertEqual(
                application.conflict_status,
                ConflictStatus.POSSIBLE_CONFLICT)
        self.assertEqual([v.version_id for v in result.versions], ["base-p1"])
        self.assertEqual(
            result.provision("p1").original_text, SYN + " original")
        self.assertEqual(
            result.uncertainty, UncertaintyStatus.UNRESOLVED_AMENDMENT)

    def test_derived_address_conflict_is_provisional_hold(self) -> None:
        ops = [
            _op("a", date(2022, 1, 1), "A", slot_address=A5_2,
                address_source=DERIVED),
            _op("b", date(2022, 1, 1), "B", slot_address=A5_2,
                address_source=EXPLICIT),
        ]
        self.assertEqual(
            _kinds(detect_conflicts(ops)), ["SAME_SLOT_AMBIGUOUS_PROVISIONAL"])
        result = replay_amendments(
            base_versions=[base()], operations=ops, provisions=prov(),
            recorded_at=REC)
        self.assertEqual(
            _kinds(result.conflicts), ["SAME_SLOT_AMBIGUOUS_PROVISIONAL"])
        self.assertEqual(
            result.conflicts[0].conflict_status,
            ConflictStatus.POSSIBLE_CONFLICT)
        self.assertIn(
            "(provisional: address is DERIVED)",
            result.conflicts[0].description)
        applications = {a.operation_id: a for a in result.applications}
        self.assertEqual(set(applications), {"a", "b"})
        for application in applications.values():
            self.assertEqual(application.status, ExecutionStatus.UNRESOLVED)
            self.assertEqual(
                application.conflict_status,
                ConflictStatus.POSSIBLE_CONFLICT)


class SlotStorageTests(unittest.TestCase):
    def test_storage_round_trip_preserves_slot_address_provenance(self) -> None:
        storage = SQLiteStorage(":memory:")
        try:
            _seed_chain(storage.connection)
            cases = [
                ("o_none", None, None, None, None),
                ("o_whole", SlotAddress(()), EXPLICIT, "[]", "EXPLICIT"),
                (
                    "o_explicit", A5_2, EXPLICIT,
                    '[["article","5"],["paragraph","2"]]', "EXPLICIT",
                ),
                (
                    "o_derived", A5_2, DERIVED,
                    '[["article","5"],["paragraph","2"]]', "DERIVED",
                ),
            ]
            for oid, address, source, _raw, _raw_source in cases:
                storage.append_amendment_operation(
                    _op(oid, date(2022, 1, 1), "X", slot_address=address,
                        address_source=source))
            raw = {
                row[0]: (row[1], row[2])
                for row in storage.connection.execute(
                    "SELECT operation_id, slot_address, address_source "
                    "FROM amendment_operations"
                ).fetchall()
            }
            for oid, _address, _source, raw_address, raw_source in cases:
                self.assertEqual(raw[oid], (raw_address, raw_source))
            loaded = {
                o.operation_id: o for o in storage.list_amendment_operations()
            }
            for oid, address, source, _raw, _raw_source in cases:
                self.assertEqual(loaded[oid].slot_address, address)
                self.assertIs(loaded[oid].address_source, source)
            self.assertIsNone(loaded["o_none"].slot_address)
            self.assertIsNotNone(loaded["o_whole"].slot_address)
            self.assertEqual(loaded["o_whole"].slot_address, SlotAddress(()))
        finally:
            storage.close()

    def test_old_database_open_adds_slot_columns_and_reads_null(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "old.db"
            connection = sqlite3.connect(db_path)
            try:
                connection.executescript(
                    LEGACY_SCHEMA.read_text(encoding="utf-8"))
                _seed_chain(connection)
                connection.execute(
                    "INSERT INTO amendment_operations("
                    "operation_id, operation_type, target_id, "
                    "source_amendment_id, evidence_id, effective_date, "
                    "effective_knowledge, effective_precision, "
                    "execution_status, validation_status, conflict_status, "
                    "reversibility, old_text, new_text) VALUES ("
                    "'old1', 'REPLACE_TEXT', 'p1', 'amd', 'ev', "
                    "'2022-01-01', 'KNOWN', 'DAY', 'PENDING', 'VALID', "
                    "'NONE', 'UNKNOWN', 'original', 'X')"
                )
                connection.commit()
                columns_before = {
                    row[1]
                    for row in connection.execute(
                        "PRAGMA table_info(amendment_operations)"
                    ).fetchall()
                }
            finally:
                connection.close()
            self.assertNotIn("slot_address", columns_before)
            self.assertNotIn("address_source", columns_before)
            storage = SQLiteStorage(db_path)
            try:
                columns_after = {
                    row[1]
                    for row in storage.connection.execute(
                        "PRAGMA table_info(amendment_operations)"
                    ).fetchall()
                }
                self.assertIn("slot_address", columns_after)
                self.assertIn("address_source", columns_after)
                loaded = storage.list_amendment_operations()
                self.assertEqual([o.operation_id for o in loaded], ["old1"])
                self.assertIsNone(loaded[0].slot_address)
                self.assertIsNone(loaded[0].address_source)
            finally:
                storage.close()


if __name__ == "__main__":
    unittest.main()
