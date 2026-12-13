"""STEP09-D10: commencement-event storage path (synthetic only).

Covers the round-trip matrix, stored half-open ranges, the two-bucket list
semantics, index-served queries (EXPLAIN on SQL captured from the actual
``list_commencement_events`` calls), the fresh-schema shape, and the legacy
oracle built from the frozen pre-STEP09 schema fixture.  Storage orders and
filters only; no semantic filtering may appear in list SQL.
"""
from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from temporal_engine.domain import (
    CommencementEvent,
    DateKnowledge,
    DatePrecision,
    LegalDate,
    legal_date_span,
)
from temporal_engine.storage import SQLiteStorage

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "step09_legacy_schema_001.sql"
UTC = timezone.utc
T0 = datetime(2024, 1, 1, tzinfo=UTC)


def _seed_chain(connection: sqlite3.Connection) -> None:
    connection.execute(
        "INSERT INTO jurisdictions(jurisdiction_id, name, level) VALUES ('jur1', 'Synthetic', 'COUNTRY')"
    )
    connection.execute(
        "INSERT INTO sources(source_id, source_name, source_owner, source_url_or_location, source_type, jurisdiction_id, license_or_rights_status, verification_status) "
        "VALUES ('src1', 'Synthetic', 'Synthetic', 'synthetic', 'SYNTHETIC', 'jur1', 'RIGHTS_UNKNOWN', 'UNVERIFIED')"
    )
    connection.execute(
        "INSERT INTO evidence(evidence_id, source_id, source_reference, original_source_reference, document_hash, acquisition_timestamp, evidence_verification_status, human_review_status) "
        "VALUES ('ev1', 'src1', 'synthetic', 'synthetic', '0000000000000000000000000000000000000000000000000000000000000000', '2024-01-01T00:00:00+00:00', 'VERIFIED', 'REVIEWED')"
    )
    connection.commit()


def _event(
    event_id: str,
    *,
    target_id: str = "t1",
    commencement_date: LegalDate | None = None,
    condition: str | None = None,
    unknown_date: bool = False,
    evidence_id: str = "ev1",
    recorded_at: datetime | None = None,
) -> CommencementEvent:
    return CommencementEvent(
        event_id=event_id,
        target_id=target_id,
        commencement_date=commencement_date or LegalDate.known(date(2020, 1, 15)),
        condition=condition,
        unknown_date=unknown_date,
        evidence_id=evidence_id,
        source_amendment_id="amd1",
        recorded_at=recorded_at,
    )


class CommencementStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.storage = SQLiteStorage(":memory:")
        _seed_chain(self.storage.connection)

    def tearDown(self) -> None:
        self.storage.close()

    def _raw_row(self, event_id: str) -> sqlite3.Row:
        row = self.storage.connection.execute(
            "SELECT * FROM commencement_events WHERE event_id = ?", (event_id,)
        ).fetchone()
        self.assertIsNotNone(row, event_id)
        return row

    def _captured_selects(self, **kwargs: object) -> tuple[object, list[str]]:
        captured: list[str] = []
        self.storage.connection.set_trace_callback(captured.append)
        try:
            result = self.storage.list_commencement_events(**kwargs)  # type: ignore[arg-type]
        finally:
            self.storage.connection.set_trace_callback(None)
        selects = [
            sql
            for sql in captured
            if sql.lstrip().upper().startswith("SELECT") and "commencement_events" in sql
        ]
        return result, selects

    # 1 ------------------------------------------------------------------
    def test_full_roundtrip_matrix(self) -> None:
        shapes: list[LegalDate] = [
            LegalDate.known(date(2020, 3, 15), DatePrecision.DAY, original_text="15 March 2020"),
            LegalDate.known(date(2020, 3, 15), DatePrecision.MONTH, original_text="March 2020"),
            LegalDate.known(date(2020, 6, 15), DatePrecision.YEAR),
            LegalDate(
                value=date(2020, 3, 15),
                precision=DatePrecision.DAY,
                knowledge=DateKnowledge.KNOWN,
                uncertainty="approx",
                original_text="mid-March",
            ),
            LegalDate.unknown(original_text="unknown", uncertainty="missing"),
            LegalDate.not_applicable(),
            LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.BEFORE_RECORD),
            LegalDate(
                value=date(2020, 3, 15),
                precision=DatePrecision.DAY,
                knowledge=DateKnowledge.CONDITIONAL,
                original_text="on notification",
            ),
            LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.CONDITIONAL, original_text="pending"),
            LegalDate(
                value=date(2020, 3, 15),
                precision=DatePrecision.MONTH,
                knowledge=DateKnowledge.CONFLICTING,
                uncertainty="two sources",
                original_text="March?",
            ),
            LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.CONFLICTING),
            LegalDate(
                value=date(2021, 1, 1),
                precision=DatePrecision.YEAR,
                knowledge=DateKnowledge.KNOWN,
                uncertainty="u",
                original_text="2021",
            ),
        ]
        self.assertEqual(len(shapes), 12)
        recorded_variants: list[datetime | None] = [
            None,
            datetime(2024, 1, 1, tzinfo=UTC),
            datetime(2024, 1, 1, 4, 0, tzinfo=timezone(timedelta(hours=2))),
        ]
        events: list[CommencementEvent] = []
        index = 0
        for shape in shapes:
            for recorded_at in recorded_variants:
                for condition in (None, "if gazetted"):
                    for unknown_date in (False, True):
                        events.append(
                            _event(
                                f"m{index:03d}",
                                commencement_date=shape,
                                condition=condition,
                                unknown_date=unknown_date,
                                recorded_at=recorded_at,
                            )
                        )
                        index += 1
        self.assertEqual(len(events), 144)
        for event in events:
            self.storage.append_commencement_event(event)

        result = self.storage.list_commencement_events()
        self.assertEqual(len(result.known), 96)
        self.assertEqual(len(result.undated), 48)
        by_id = {item.event_id: item for item in result.known + result.undated}
        self.assertEqual(len(by_id), 144)
        for event in events:
            self.assertEqual(by_id[event.event_id], event, event.event_id)
        self.assertEqual(
            {item.event_id for item in result.known},
            {event.event_id for event in events if event.recorded_at is not None},
        )
        self.assertEqual(
            {item.event_id for item in result.undated},
            {event.event_id for event in events if event.recorded_at is None},
        )

    # 2 ------------------------------------------------------------------
    def test_precision_and_original_text_survive(self) -> None:
        original = LegalDate(
            value=date(2020, 3, 15),
            precision=DatePrecision.MONTH,
            knowledge=DateKnowledge.KNOWN,
            uncertainty="month only",
            original_text="March 2020",
        )
        self.storage.append_commencement_event(
            _event("p1", commencement_date=original, recorded_at=T0)
        )
        (stored,) = self.storage.list_commencement_events().known
        self.assertEqual(stored.commencement_date, original)
        self.assertIs(stored.commencement_date.precision, DatePrecision.MONTH)
        self.assertEqual(stored.commencement_date.original_text, "March 2020")
        self.assertEqual(stored.commencement_date.uncertainty, "month only")
        self.assertEqual(stored.commencement_date.value, date(2020, 3, 15))

    # 3 ------------------------------------------------------------------
    def test_raw_json_keeps_the_complete_expression(self) -> None:
        original = LegalDate(
            value=date(2020, 3, 15),
            precision=DatePrecision.MONTH,
            knowledge=DateKnowledge.KNOWN,
            uncertainty="u-1",
            original_text="March 2020 (gazette)",
        )
        self.storage.append_commencement_event(_event("j1", commencement_date=original))
        raw = self._raw_row("j1")["commencement_date_json"]
        self.assertIsNotNone(raw)
        self.assertEqual(
            json.loads(raw),
            {
                "value": "2020-03-15",
                "precision": "MONTH",
                "knowledge": "KNOWN",
                "uncertainty": "u-1",
                "original_text": "March 2020 (gazette)",
            },
        )

    # 4 ------------------------------------------------------------------
    def test_naive_recorded_at_rejected_by_domain(self) -> None:
        with self.assertRaises(ValueError):
            _event("n1", recorded_at=datetime(2024, 1, 1))  # naive

    # 5 ------------------------------------------------------------------
    def test_naive_known_at_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.storage.list_commencement_events(known_at=datetime(2024, 1, 1))  # naive

    # 6 ------------------------------------------------------------------
    def test_day_month_year_ranges_are_half_open(self) -> None:
        cases = [
            ("r-day", LegalDate.known(date(2020, 3, 15), DatePrecision.DAY)),
            ("r-month", LegalDate.known(date(2020, 3, 15), DatePrecision.MONTH)),
            ("r-month-dec", LegalDate.known(date(2020, 12, 15), DatePrecision.MONTH)),
            ("r-year", LegalDate.known(date(2020, 6, 15), DatePrecision.YEAR)),
        ]
        for event_id, legal_date in cases:
            self.storage.append_commencement_event(
                _event(event_id, commencement_date=legal_date)
            )
            row = self._raw_row(event_id)
            lower, upper = legal_date_span(legal_date)
            self.assertEqual(row["commencement_lower"], lower.isoformat(), event_id)  # type: ignore[union-attr]
            self.assertEqual(row["commencement_upper"], upper.isoformat(), event_id)  # type: ignore[union-attr]
            self.assertEqual(row["precision_kind"], legal_date.precision.value, event_id)
        self.assertEqual(self._raw_row("r-day")["commencement_lower"], "2020-03-15")
        self.assertEqual(self._raw_row("r-day")["commencement_upper"], "2020-03-16")
        self.assertEqual(self._raw_row("r-month")["commencement_lower"], "2020-03-01")
        self.assertEqual(self._raw_row("r-month")["commencement_upper"], "2020-04-01")
        self.assertEqual(self._raw_row("r-month-dec")["commencement_upper"], "2021-01-01")
        self.assertEqual(self._raw_row("r-year")["commencement_lower"], "2020-01-01")
        self.assertEqual(self._raw_row("r-year")["commencement_upper"], "2021-01-01")

    # 7 ------------------------------------------------------------------
    def test_non_known_dates_have_no_range(self) -> None:
        shapes = [
            LegalDate.unknown(original_text="?", uncertainty="missing"),
            LegalDate.not_applicable(),
            LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.BEFORE_RECORD),
            LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.CONDITIONAL),
            LegalDate(value=None, precision=DatePrecision.UNKNOWN, knowledge=DateKnowledge.CONFLICTING),
        ]
        for index, shape in enumerate(shapes):
            event_id = f"nk{index}"
            self.storage.append_commencement_event(
                _event(event_id, commencement_date=shape)
            )
            row = self._raw_row(event_id)
            self.assertIsNone(row["commencement_lower"], event_id)
            self.assertIsNone(row["commencement_upper"], event_id)
            self.assertEqual(row["precision_kind"], shape.precision.value, event_id)
        result = self.storage.list_commencement_events()
        by_id = {item.event_id: item for item in result.undated}
        for index, shape in enumerate(shapes):
            self.assertEqual(by_id[f"nk{index}"].commencement_date, shape, f"nk{index}")

    # 8 ------------------------------------------------------------------
    def test_conditional_with_value_has_precision_but_no_range(self) -> None:
        shape = LegalDate(
            value=date(2020, 3, 15),
            precision=DatePrecision.DAY,
            knowledge=DateKnowledge.CONDITIONAL,
            original_text="on notification",
        )
        self.storage.append_commencement_event(
            _event("c1", commencement_date=shape, condition="if notified")
        )
        row = self._raw_row("c1")
        self.assertEqual(row["precision_kind"], "DAY")
        self.assertIsNone(row["commencement_lower"])
        self.assertIsNone(row["commencement_upper"])
        (stored,) = self.storage.list_commencement_events().undated
        self.assertEqual(stored.commencement_date, shape)

    # 9 ------------------------------------------------------------------
    def test_no_cutoff_known_order_and_undated_order(self) -> None:
        self.storage.append_commencement_event(_event("k-c", recorded_at=T0 + timedelta(days=3)))
        self.storage.append_commencement_event(_event("k-a", recorded_at=T0 + timedelta(days=1)))
        self.storage.append_commencement_event(_event("k-b", recorded_at=T0 + timedelta(days=2)))
        self.storage.append_commencement_event(_event("u2"))
        self.storage.append_commencement_event(_event("u1"))
        result = self.storage.list_commencement_events()
        self.assertEqual([e.event_id for e in result.known], ["k-a", "k-b", "k-c"])
        self.assertEqual([e.event_id for e in result.undated], ["u1", "u2"])

    # 10 -----------------------------------------------------------------
    def test_cutoff_inclusive_and_excludes_later(self) -> None:
        cutoff = datetime(2024, 2, 1, 12, 0, tzinfo=UTC)
        self.storage.append_commencement_event(_event("before", recorded_at=cutoff - timedelta(seconds=1)))
        self.storage.append_commencement_event(_event("at", recorded_at=cutoff))
        self.storage.append_commencement_event(_event("after", recorded_at=cutoff + timedelta(seconds=1)))
        result = self.storage.list_commencement_events(known_at=cutoff)
        self.assertEqual([e.event_id for e in result.known], ["before", "at"])
        visible = {e.event_id for e in result.known + result.undated}
        self.assertNotIn("after", visible)

    # 11 -----------------------------------------------------------------
    def test_undated_always_visible_under_cutoff(self) -> None:
        self.storage.append_commencement_event(_event("u-b"))
        self.storage.append_commencement_event(_event("u-a"))
        self.storage.append_commencement_event(
            _event("future", recorded_at=datetime(2030, 1, 1, tzinfo=UTC))
        )
        result = self.storage.list_commencement_events(known_at=T0)
        self.assertEqual(result.known, ())
        self.assertEqual([e.event_id for e in result.undated], ["u-a", "u-b"])

    # 12 -----------------------------------------------------------------
    def test_cutoff_offset_is_normalized_to_utc(self) -> None:
        instant_utc = datetime(2024, 1, 1, 0, 0, tzinfo=UTC)
        self.storage.append_commencement_event(_event("off1", recorded_at=instant_utc))
        same_instant_plus2 = datetime(2024, 1, 1, 2, 0, tzinfo=timezone(timedelta(hours=2)))
        result = self.storage.list_commencement_events(known_at=same_instant_plus2)
        self.assertEqual([e.event_id for e in result.known], ["off1"])
        just_before_plus2 = datetime(2024, 1, 1, 1, 59, 59, tzinfo=timezone(timedelta(hours=2)))
        earlier = self.storage.list_commencement_events(known_at=just_before_plus2)
        self.assertEqual(earlier.known, ())

    # 13 -----------------------------------------------------------------
    def test_target_filter_applies_to_both_buckets(self) -> None:
        self.storage.append_commencement_event(_event("t1-known", target_id="t1", recorded_at=T0))
        self.storage.append_commencement_event(_event("t1-undated", target_id="t1"))
        self.storage.append_commencement_event(_event("t2-known", target_id="t2", recorded_at=T0))
        self.storage.append_commencement_event(_event("t2-undated", target_id="t2"))
        only_t1 = self.storage.list_commencement_events(target_id="t1")
        self.assertEqual([e.event_id for e in only_t1.known], ["t1-known"])
        self.assertEqual([e.event_id for e in only_t1.undated], ["t1-undated"])
        only_t2 = self.storage.list_commencement_events(target_id="t2")
        self.assertEqual([e.event_id for e in only_t2.known], ["t2-known"])
        self.assertEqual([e.event_id for e in only_t2.undated], ["t2-undated"])
        missing = self.storage.list_commencement_events(target_id="nope")
        self.assertEqual(missing.known, ())
        self.assertEqual(missing.undated, ())

    # 14 -----------------------------------------------------------------
    def test_no_semantic_filtering_in_sql(self) -> None:
        self.storage.append_commencement_event(_event("s1", condition="hidden", recorded_at=T0))
        forbidden = (
            "condition",
            "commencement_knowledge",
            "unknown_date",
            "precision_kind",
            "commencement_lower",
            "commencement_upper",
            "commencement_date_json",
            "knowledge",
        )
        for kwargs in (
            {},
            {"target_id": "t1"},
            {"known_at": T0},
            {"target_id": "t1", "known_at": T0},
        ):
            _result, selects = self._captured_selects(**kwargs)
            self.assertEqual(len(selects), 2, kwargs)
            for sql in selects:
                lowered = sql.lower()
                self.assertIn("recorded_at", lowered, sql)
                for word in forbidden:
                    self.assertNotIn(word, lowered, sql)
            if "target_id" in kwargs:
                for sql in selects:
                    self.assertIn("target_id", sql.lower(), sql)

    # 15 -----------------------------------------------------------------
    def test_known_queries_use_an_index(self) -> None:
        for index in range(60):
            self.storage.append_commencement_event(
                _event(
                    f"idx{index:03d}",
                    target_id=f"t{index % 3}",
                    recorded_at=T0 + timedelta(days=index),
                )
            )
        self.storage.append_commencement_event(_event("idx-undated", target_id="t0"))
        shapes = [
            ({"known_at": T0 + timedelta(days=30)}, "idx_commencement_events_recorded"),
            ({}, "idx_commencement_events_recorded"),
            ({"target_id": "t1"}, "idx_commencement_events_target_recorded"),
            (
                {"target_id": "t1", "known_at": T0 + timedelta(days=30)},
                "idx_commencement_events_target_recorded",
            ),
        ]
        for kwargs, expected_index in shapes:
            _result, selects = self._captured_selects(**kwargs)
            self.assertEqual(len(selects), 2, kwargs)
            details_by_sql = {}
            for sql in selects:
                rows = self.storage.connection.execute(
                    "EXPLAIN QUERY PLAN " + sql
                ).fetchall()
                details_by_sql[sql] = " ".join(str(row[3]) for row in rows)
            for detail in details_by_sql.values():
                self.assertFalse(
                    "SCAN commencement_events" in detail and "USING INDEX" not in detail,
                    detail,
                )
            known_sql = next(sql for sql in selects if "IS NOT NULL" in sql)
            self.assertIn(expected_index, details_by_sql[known_sql], details_by_sql[known_sql])

    # 16 -----------------------------------------------------------------
    def test_deterministic_order_with_microseconds(self) -> None:
        base = datetime(2024, 1, 1, 12, 0, 0, 100, tzinfo=UTC)
        self.storage.append_commencement_event(_event("x2", recorded_at=base))
        self.storage.append_commencement_event(_event("x0", recorded_at=base + timedelta(microseconds=1)))
        self.storage.append_commencement_event(_event("x1", recorded_at=base))
        result = self.storage.list_commencement_events()
        self.assertEqual([e.event_id for e in result.known], ["x1", "x2", "x0"])

    # 17 -----------------------------------------------------------------
    def test_fresh_database_has_columns_and_indexes(self) -> None:
        info = self.storage.connection.execute(
            "PRAGMA table_info(commencement_events)"
        ).fetchall()
        names = [row[1] for row in info]
        self.assertEqual(
            names[-5:],
            [
                "recorded_at",
                "commencement_lower",
                "commencement_upper",
                "precision_kind",
                "commencement_date_json",
            ],
        )
        index_names = {
            row[0]
            for row in self.storage.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            ).fetchall()
        }
        self.assertIn("idx_commencement_events_target_recorded", index_names)
        self.assertIn("idx_commencement_events_recorded", index_names)
        target_cols = [
            row[2]
            for row in self.storage.connection.execute(
                "PRAGMA index_info(idx_commencement_events_target_recorded)"
            ).fetchall()
        ]
        self.assertEqual(target_cols, ["target_id", "recorded_at", "event_id"])
        recorded_cols = [
            row[2]
            for row in self.storage.connection.execute(
                "PRAGMA index_info(idx_commencement_events_recorded)"
            ).fetchall()
        ]
        self.assertEqual(recorded_cols, ["recorded_at", "event_id"])
        migrations = self.storage.connection.execute(
            "SELECT version, name FROM schema_migrations ORDER BY version"
        ).fetchall()
        self.assertEqual([tuple(row) for row in migrations], [(1, "001_initial")])

    # 18 -----------------------------------------------------------------
    def test_old_database_migrates_idempotently_and_keeps_rows(self) -> None:
        legacy_sql = FIXTURE.read_text(encoding="utf-8")
        self.assertNotIn("idx_commencement_events", legacy_sql)
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "legacy.db"
            raw = sqlite3.connect(db_path)
            raw.executescript(legacy_sql)
            _seed_chain(raw)
            raw.execute(
                "INSERT INTO commencement_events(event_id, target_id, commencement_date, commencement_knowledge, condition, unknown_date, evidence_id, source_amendment_id) "
                "VALUES ('legacy-known', 't1', '2020-03-15', 'KNOWN', NULL, 0, 'ev1', 'amd1')"
            )
            raw.execute(
                "INSERT INTO commencement_events(event_id, target_id, commencement_date, commencement_knowledge, condition, unknown_date, evidence_id, source_amendment_id) "
                "VALUES ('legacy-unknown', 't1', NULL, 'UNKNOWN', 'cond-x', 1, 'ev1', 'amd1')"
            )
            raw.execute(
                "INSERT INTO commencement_events(event_id, target_id, commencement_date, commencement_knowledge, condition, unknown_date, evidence_id, source_amendment_id) "
                "VALUES ('legacy-na', 't1', NULL, 'NOT_APPLICABLE', NULL, 0, 'ev1', 'amd1')"
            )
            raw.commit()
            raw.close()

            storage = SQLiteStorage(db_path)
            try:
                columns = [
                    row[1]
                    for row in storage.connection.execute(
                        "PRAGMA table_info(commencement_events)"
                    ).fetchall()
                ]
                self.assertEqual(len(columns), len(set(columns)))
                for column in (
                    "recorded_at",
                    "commencement_lower",
                    "commencement_upper",
                    "precision_kind",
                    "commencement_date_json",
                ):
                    self.assertIn(column, columns)
                index_names = {
                    row[0]
                    for row in storage.connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'index'"
                    ).fetchall()
                }
                self.assertIn("idx_commencement_events_target_recorded", index_names)
                self.assertIn("idx_commencement_events_recorded", index_names)

                # Legacy rows are untouched: old columns verbatim, new columns NULL.
                row = storage.connection.execute(
                    "SELECT commencement_date, commencement_knowledge, recorded_at, commencement_lower, commencement_upper, precision_kind, commencement_date_json "
                    "FROM commencement_events WHERE event_id = 'legacy-known'"
                ).fetchone()
                self.assertEqual(tuple(row)[:2], ("2020-03-15", "KNOWN"))
                self.assertEqual(tuple(row)[2:], (None, None, None, None, None))

                result = storage.list_commencement_events(target_id="t1")
                self.assertEqual(result.known, ())
                by_id = {item.event_id: item for item in result.undated}
                self.assertEqual(set(by_id), {"legacy-known", "legacy-unknown", "legacy-na"})
                self.assertEqual(
                    by_id["legacy-known"].commencement_date,
                    LegalDate.known(date(2020, 3, 15), DatePrecision.DAY),
                )
                self.assertEqual(
                    by_id["legacy-unknown"].commencement_date, LegalDate.unknown()
                )
                self.assertEqual(by_id["legacy-unknown"].condition, "cond-x")
                self.assertTrue(by_id["legacy-unknown"].unknown_date)
                self.assertEqual(
                    by_id["legacy-na"].commencement_date, LegalDate.not_applicable()
                )
                columns_before = columns
                indexes_before = index_names
            finally:
                storage.close()

            # Reopen: idempotent, no duplicate columns or indexes, rows intact.
            reopened = SQLiteStorage(db_path)
            try:
                columns_after = [
                    row[1]
                    for row in reopened.connection.execute(
                        "PRAGMA table_info(commencement_events)"
                    ).fetchall()
                ]
                self.assertEqual(columns_after, columns_before)
                indexes_after = {
                    row[0]
                    for row in reopened.connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'index'"
                    ).fetchall()
                }
                self.assertEqual(indexes_after, indexes_before)
                again = reopened.list_commencement_events(target_id="t1")
                self.assertEqual(
                    {item.event_id for item in again.undated},
                    {"legacy-known", "legacy-unknown", "legacy-na"},
                )
            finally:
                reopened.close()

    # 19 -----------------------------------------------------------------
    def test_foreign_key_rejects_missing_evidence(self) -> None:
        with self.assertRaises(sqlite3.IntegrityError):
            self.storage.append_commencement_event(
                _event("fk1", evidence_id="missing-evidence", recorded_at=T0)
            )
        count = self.storage.connection.execute(
            "SELECT COUNT(*) FROM commencement_events"
        ).fetchone()[0]
        self.assertEqual(count, 0)

    # 20 -----------------------------------------------------------------
    def test_rollback_script_still_consistent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "rollback.db"
            storage = SQLiteStorage(db_path)
            try:
                _seed_chain(storage.connection)
                storage.append_commencement_event(_event("rb1", recorded_at=T0))
                storage.connection.executescript(storage.rollback_sql())
                names = {
                    row[0]
                    for row in storage.connection.execute(
                        "SELECT name FROM sqlite_master WHERE type IN ('table', 'index')"
                    ).fetchall()
                }
                self.assertNotIn("commencement_events", names)
                self.assertNotIn("idx_commencement_events_recorded", names)
                self.assertNotIn("idx_commencement_events_target_recorded", names)
            finally:
                storage.close()


if __name__ == "__main__":
    unittest.main()
