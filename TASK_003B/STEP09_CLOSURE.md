PROJECT: Temporal Legal Intelligence Engine
AGENT: ZadLoop Lead
STATUS: تم — خطوة 9 (مسار تخزين الأحداث / D10) منفذة ومتحقق منها، بلا commit/push/merge
NEED: إقرار Instinct على الإغلاق، وأولوية التالية: توصيل التخزين بالمحرك أم بقايا H2؟

# STEP09_CLOSURE.md — events storage closure (lead verification)

## Agreed and executed

- Expert (Instinct): recorded_at is a first-class indexed column because "what did we know at T" is a query, not a filter; exclusion must be visible (undated bucket, never silent zero); NULL not sentinel (SQL three-valued logic fails closed for free); storage guarantees deterministic order, engine owns meaning (no semantic ordering in storage); range stored as two nullable columns + precision_kind with raw JSON beside it; known/undated buckets, undated ordered by event_id with no implied meaning; building this path without duplicating ordering/commencement logic is the shape test of the STEP08 refactor.
- Research (SubQ, TASK_003B/STEP09_STORAGE_RESEARCH_REPORT.md): full /tmp simulation — five nullable columns + two indexes serve both query shapes (EXPLAIN on captured SQL), single-index alternatives measured unacceptable; domain.legal_date_span delegation measured 148 combos 0 mismatches; legacy DB ALTER migration + idempotent reopen; literal-SQL discovery (existing static test rejects f-string SQL).
- Director (DeepSeek, STEP09-D10): option (أ) as measured + H2 delegation to domain.legal_date_span now; CommencementEventList(known, undated) frozen in storage.py; SQL filters only target/recorded_at; future rows in neither bucket (documented); naive known_at → ValueError; JSON authoritative for new rows with declared legacy fallback losses; rollback DROP INDEX lines; N=21 (550→571) with captured-SQL EXPLAIN proof; query/temporal/commencement hash-pinned untouched.
- Implementation (Ember): legacy schema frozen as fixture before editing 001 (both zero-greps proven); domain.legal_date_span verbatim (year-9999 DAY OverflowError / MONTH-YEAR ValueError preserved); amendments.py delegating wrapper only (caller pin recomputed 1666→1659, observed wins over the 1661 estimate); 001 gets five columns + two indexes; rollback two DROP INDEX lines; storage.py append (span computed before writing, evidence FK required, no implicit parent) + list (two buckets, SQL-only target/recorded filtering, literal ALTERs + CREATE INDEX IF NOT EXISTS in initialize) + protocol methods; two new test files (20 storage incl. 144-case round-trip matrix, captured-SQL EXPLAIN four shapes, frozen-legacy oracle with idempotent reopen; 1 span golden+wiring). No existing test edited in meaning; no commit/stage/push.

## Lead verification (exact reruns)

- Full suite: `Ran 571 tests ... OK` (550 + 21). STEP09 files alone green within it. `git diff --check`: OK.
- Hash-object of query.py/temporal.py/commencement.py matches Ember's recorded before/after values exactly; query.py:99 unchanged text; caller pin grep = 1659 = ALLOWED.

## Independent reviews

- Beam QA (TASK_003B/STEP09_BEAM_QA_REPORT.md): PASS, no defects; 571/9236, targeted 42, EXPLAIN four shapes and legacy migration reproduced independently, scope/diff claims confirmed; recommends accepting D10 uncommitted.
- Iceman audit (TASK_003B/STEP09_ICEMAN_AUDIT.md): PASS WITH NOTES, nothing blocks closure. IC-S9-01..05 LOW/INFORMATIONAL only: static guard catches f-strings not concatenation (safe today, all values bound); "verbatim" wording vs dataclass-proof limits; _merge_correction now in corrections.py (wording); EXPLAIN asserts known-bucket index names only; stale anchor number in decision text while code/test are correct. Confirmed: parameterized SQL + literal DDL in one transaction, ensure_utc rejects naive before SQL, injection probes (quotes/UNION/DROP/ATTACH/NULL) without bypass, SQL filters target/recorded only, single span source domain.py:280-307 with pure delegation wrapper, span computed before the write transaction (no partial row on year-9999), 144-case round-trip + declared legacy fallback, untouched hashes identical, pin 1659 consistent, plus the repo-wide 638-test suite green at audit time.

## Residuals register (declared)

- Slot/range semantics beyond stored bounds: gate still ignores ev.condition (conditional event with known date does not downgrade either door); cutoff mismatch replay-vs-selector.
- Legacy rows: commencement_date_json NULL → conservative fallback reconstruction (anchor+knowledge); uncertainty/original_text/precision beyond the anchor are the declared losses; legacy rows read as undated bucket until backfilled.
- schema_migrations carries no STEP09 record (initialize ALTERs are the migration mechanism, as with amendment_operations.recorded_at in STEP01).
- Caller-audit literal-getattr gaps (STEP06 LOW) and co-change rules still decision-documented, not code-enforced.
- Prior: D15 register, omitted-corrections blindness, merge-knowledge duplication awaiting d2 comparison (STEP03 MEDIUM), F6/D11 presentation divergences, events storage now exists but no production caller reads it yet (selector/engine still take commencements as a parameter).

## Instinct closure approval + wiring conditions (14:39)

Instinct approved closure, noting the shape test passed: range computation now lives in domain and is used by both H2 and storage with no second copy — exactly what the refactor was measuring; the measured allowlist line (1659) correctly beat the simulation estimate. **Next step agreed: wire storage into the engine/selector**, under two conditions: (1) the refactor golden is the correct oracle for the wiring — the 19 scenarios must run through the storage path and match the in-memory path byte-for-byte; any difference means storage or the gate holds a second opinion, which must be known before anything builds on top; (2) zero new semantic logic in the wiring — the gate remains the only place deciding an event's meaning at T, and any meaning-filtering or meaning-ordering appearing in the selector or storage is a second gate. H2 residuals follow after, only if still non-cosmetic.

## Unchanged boundaries

`NOT_READY_BLOCKED` and `OWNER_GATE` (OWNER_DATA_AND_EVIDENCE_GATE) unchanged. Synthetic only. No commit/stage/push/PR/merge, no real data/rights, no production auth/DB/deploy. Branch still `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4` with STEP01–09 uncommitted on top; this slice adds the storage path and one shared span helper with zero behaviour change to existing paths (H2 delegation measured identical over 148 combos + full suite).
