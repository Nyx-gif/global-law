# Temporal semantics

Kind: normative for implemented synthetic engine. Audience: engineers, reviewers. Purpose: define time semantics. Non-goals: no legal advice, no real Egyptian validation, no production claim.

## Separate dates

`LegalInstrument` keeps distinct fields:

- `enactment_date`
- `publication_date`
- `effective_date`
- `commencement_date`
- `end_of_effect`
- `repeal_date`
- `recording_date`
- `source_acquisition_date`

Master Roadmap names `Enactment Date`, `Publication Date`, `Effective Date`, `End of Effect`, `Repeal Date`, `Recording Date`, `Legal Valid Time`, `System Transaction Time`. `Commencement Date` and `Source Acquisition Date` also implemented. `Source acquisition` not legal effect. Git commit timestamps/upload timestamps not legal effect. Publication not inferred as effective. `Recording Date` separate from `System Transaction Time`; `recording_date` on instrument + `TransactionInterval.recorded_at`.

## `LegalDate`

`value: date | None`, `precision`, `knowledge`, `uncertainty`, `original_text`. No time-of-day for legal dates; timezone-safe `date`. Unknown explicit. `DatePrecision.DAY/MONTH/YEAR/UNKNOWN`. `DateKnowledge.KNOWN/UNKNOWN/NOT_APPLICABLE/BEFORE_RECORD/CONFLICTING/CONDITIONAL`. Unknown `effective` not applied. Unknown not `in force` or `not in force`; queries return uncertainty. `LegalDate.known` requires value. `UNKNOWN` cannot carry value. No `utcnow` for legal effect. `MIN/MAX` system time in `temporal`. `utc_now` only explicit callers; replay default `REPLAY_EPOCH`, not now. `ensure_utc`; naive datetime rejected.

## `LegalValidTime`

`LEGAL_VALID_TIME`. `LegalInterval(start, end, start_inclusive=True, end_inclusive=False)`. `start` inclusive, `end` exclusive by default. `end` `NOT_APPLICABLE` open. Unknown start/end -> `None` / uncertainty, not false. `contains(as_of)`. `is_in_force`, `legal_contains`. `END_OF_EFFECT`/`repeal` not inferred from text. `expires` half-open in reference LawVM; own `end` explicit. `FUTURE` not automatically applied. `query_type=in_force` vs `governing` in reference LawVM distinction; own query uses known transaction time. `SYNTHETIC`.

## `SystemTransactionTime`

`SYSTEM_TRANSACTION_TIME`. `TransactionInterval(recorded_at, superseded_at)`, timezone-aware UTC, half-open `[recorded_at, superseded_at)`. `known_at`. `transaction_recorded_at` + `transaction_superseded_at`. No system time param `system_as_of` in own `retrieve_bitemporal`; `transaction_time`. `materialized_as_of` reference not full production. Corrections append; no erase. `transaction_time=None` no filtering, not now. `recorded_at` explicit. `RECORDING` separate. `unknown recording` -> insufficient. No tamper-proof claim.

## `BitemporalInterval`

`legal_start`, `legal_end`, `transaction`. `contains(legal_date, transaction_time)`. Two axes separate. `Bitemporal retrieval`: `retrieve_bitemporal(provision_id, legal_date, transaction_time)`. `as known at` transaction time. `compare` optional transaction. Unknown on either axis -> no exact. `Bitemporal` full production not claimed; synthetic test. `CORRECT_PREVIOUS_AMENDMENT`; `correction_of_version_id`. `apply_version_corrections`, `correction_chain`. `NOT APPLIED UNKNOWN`. `CONFLICTING` not silently pick.

## Three questions

1. What legally valid at date `L`? `retrieve_provision_as_of(..., transaction_time=None)`. `LEGAL_VALID_TIME`.
2. What system knew at transaction time `T`? `transaction_time=T`; `transaction.known_at`. `SYSTEM_TRANSACTION_TIME`.
3. Current belief about legal validity at earlier date? `retrieve_bitemporal(provision, L, T_now)`. No erasure; `as known at T` vs current. `UNKNOWN`/conflict. `PARTIALLY_RECONSTRUCTED`. `EXACT` only if version + source + evidence + no conflict + no missing baseline; no invented. `MISSING_BASELINE_TEXT`, `UNRESOLVED_AMENDMENT`, `INSUFFICIENT_EVIDENCE`. `CORRECT_PREVIOUS_AMENDMENT` append. `SYNTHETIC`.

## Uncertainty

`UncertaintyStatus.EXACT`, `PARTIALLY_RECONSTRUCTED`, `UNKNOWN_EFFECTIVE_DATE`, `CONFLICTING_SOURCES`, `MISSING_BASELINE_TEXT`, `UNRESOLVED_AMENDMENT`, `INSUFFICIENT_EVIDENCE`. `ConflictStatus.NONE/POSSIBLE_CONFLICT/CONFLICTING_SOURCES/UNRESOLVED/RESOLVED_BY_OWNER`. `ExecutionStatus.PENDING/APPLIED/INVALID/UNRESOLVED/NOT_APPLIED_UNKNOWN_DATE/CONFLICT`. `ValidationStatus`. `CommencementStatus.MISSING_COMMENCEMENT`, `UNKNOWN_COMMENCEMENT`, `CONDITIONAL`, `NOT_YET_COMMENCED`, `CONFLICTING`, `NOT_APPLICABLE`, `KNOWN_COMMENCED`. `pending_external_resolution` in reference LawVM. `UNKNOWN`. No silent choice. `RIGHTS_UNKNOWN` blocks. `NOT A LEGAL OPINION`.

## Amendment timing

Operations ordered deterministically by known effective date, effective date, `legal_order`, source amendment, operation id. Unknown effective not applied. `RETROACTIVE_EFFECT`: legal effect can precede recording; `in_force` vs `governing`. `DELAY_COMMENCEMENT` / `SET_EFFECTIVE_DATE`; `pending`. `REPEAL` repeal date. `TransitionalProvision` start/end/unknown end; saving semantics not invented; `PARTIALLY_RECONSTRUCTED`. `CORRECT_PREVIOUS_AMENDMENT`. `CONFLICTING_SOURCES`. `MISSING_COMMENCEMENT`. No wall clock.

## Interval inclusivity and timezone

Legal dates ISO `YYYY-MM-DD`; `date`; no legal time-of-day. System UTC `datetime` timezone-aware. `ensure_utc`. `ensure_system_time`. `MIN_TRANSACTION_TIME`, `MAX_TRANSACTION_TIME`. `REPLAY_EPOCH`. `Africa/Cairo` in source not overriding legal dates; no timezone inference. `original_text` preserved. `unknown` explicit. `SYNTHETIC`.
