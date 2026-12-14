<subagent sessionID="ses_dcc7fdedfffehBraxc3OaL0Is6" state="completed">
# Independent Reviewer A — Temporal / Bitemporal Correctness

**Scope:** `temporal-engine` (`/media/shehab/DATA/Temporal /global-law/temporal-engine`), package `temporal_engine`, at `/media/shehab/DATA/Temporal /global-law` @ commit `7945fa9a997` branch `work/temporal-engine-foundation`. Reviewed actual source (`domain.py`, `temporal.py`, `amendments.py`, `query.py`, `evidence.py`, `citations.py`, `api.py`, `storage.py`, `migrations/001_initial.sql`, `source_registry.py`, `ingestion.py`, `connectors.py`, `security.py`, `golden.py`), the shipped tests, `golden_synthetic_dataset.json`, `openapi.json`, the `migrations`, and the uncommitted diffs (`git diff`: `ingestion.py`, `source_registry.py`, tests, untracked `test_rights_grant_invariant.py`; those changes are rights-scope hardening, not temporal). No implementation report used. **Everything is `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`; no real legal data; no legal interpretation asserted.** Findings are engine-semantics/correctness, not legal conclusions.

**Method:** read source; ran full suite (`PYTHONPATH=src python3 -m unittest discover -s tests` → **338 tests, OK**); built read-only in-memory reproductions via `python3 - <<EOF` on `SYNTHETIC` `ProvisionVersion`/`AmendmentOperation` fixtures; verified `git status` shows no repo modifications by this review (no files written; scratch only on stdin/`/tmp`, cleaned).

**Baseline is honest in many ways** (see INFO at end): `LegalDate` keeps `UNKNOWN/NOT_APPLICABLE/BEFORE_RECORD/CONFLICTING/CONDITIONAL`, `value=None` never faked; `compare_legal_dates`→`None`; `contains`→`None`; `_effective_known` refuses unknown/conflicting/conditional effective dates (`NOT_APPLIED_UNKNOWN_DATE`); conflicts never silently resolved (`detect_conflicts`, `CONFLICT`, `CONFLICTING_SOURCES`, `resolve_conflict_as_authorized_reviewer` + `Approval`); UTC `TransactionInterval`, half-open, naive rejected; append-only storage triggers; `correction_of_version_id` + `apply_version_corrections`; `REPLAY_EPOCH`, no `utc_now()` in replay. **But** several bitemporal-core guarantees are broken as below.

---

## Capability answer (what the engine can / cannot answer)

Notation: `version_at`/`provision_at` (`temporal.py:673`) = core; `TemporalQueryEngine` (`query.py`); `replay_amendments` (`amendments.py:1498`); `ApiService` (`api.py`). "**Yes (with caveats)**" means output exists but see findings.

1. **What text of Article X on date D?** — `provision_at(versions, pid, D[, transaction_time])` / `retrieve_provision_as_of(pid, D[, txn])` returns `ProvisionVersion.original_text`/`normalized_text`, `UNKNOWN_EFFECTIVE_DATE` if indeterminate, `MISSING_BASELINE_TEXT`, `CONFLICTING_SOURCES`, `INSUFFICIENT_EVIDENCE`. **Caveats:** (a) repealed provisions returned as in-force `EXACT` + `repealed` flag, not excluded (`temporal.py` `_matches_legal`, `query._from_selection`); (b) `DatePrecision` ignored in `contains` (C-precision); (c) **cannot query an *unknown* legal date through `TemporalQueryEngine`** — `_coerce_date` raises `TypeError` (only `version_at` supports `None`/`LegalDate.unknown`) (`query.py:233`, `query.py:96`); (d) **article/provision numbering after `RENUMBER_PROVISION` not tracked in version**; stable `provision_id` kept but new number not aliased. **Partial/transitional/constitutional effects not applied** (see findings). So "what text" is answerable only for simple text-amendment histories on a correctly maintained version store.
2. **Evidence support?** — `ProvisionVersion.source_id`, `evidence_ids`, `content_hash`, `unknown_fields`, `correction_of_version_id`, `source_evidence`, `evidence_for`, `TemporalQueryEngine.provenance`, `UncertaintyStatus.INSUFFICIENT_EVIDENCE`, `missing_evidence`, `EvidenceRecord`, `LegalAssertion`, `Provenance`/`ProvenanceChain`, `SourceType`, `RightsStatus`. `_from_selection` downgrades to `INSUFFICIENT_EVIDENCE` if no source/evidence; `MISSING_BASELINE_TEXT` if empty text. `OperationApplication.evidence_ids/evidence_verified`, `Conflict.evidence_ids`, `Correction.evidence_ids`, `ConflictResolution.evidence_refs`. `SHA-256` = integrity not authenticity (`evidence.py`). **Caveats:** unknown evidence id not invalid (`UNKNOWN_EVIDENCE` issue but op still `APPLIED`); `evidence_required` checks presence not resolution; no evidence→version→operation reverse index; `provenance` `original_text_reference` reads nonexistent attr on `ProvisionVersion`. **"No legal authority asserted"** (`legal_interpretation_status`/`legal_effect_status=NOT_DETERMINED`).
3. **What changed between two dates?** — `TemporalQueryEngine.compare_versions_at_dates/compare` → `HistoricalComparison(text_changed, diff, version ids, original_text_a/b, evidence, uncertainty, conflict)`, and `temporal.compare_versions` → `VersionComparison`. **Caveats:** `text_changed=None` if either side missing; no distinction repealed/partial/replaced/corrected; **no producing-amendment field** (`HistoricalComparison` has no `amendment`/`operation` key; `VersionComparison` neither); uncertainty not always propagated; `UNKNOWN` not queryable via engine wrapper. 
4. **Which amendment produced change?** — only indirectly. `ProvisionVersion.version_id` = `f"{provision_id}@{operation_id}"` (`_close_and_append_version`), `source_id`=`op.source_amendment_id`, `OperationApplication.resulting_version_id/prior_version_id`, `ReplayedProvision.applied_operation_ids`, `amendment_history`/`repeal_history`, `Correction`, `conflicting_operation_ids`. **No first-class `source_operation_id` on `ProvisionVersion`; `version_id` naming convention is the only link; no `REPLACED_BY`/`replaced`; `provision_number` not in version.** So answerable with joins + convention, not directly; and unreliable when ties/conflicts (see winner finding).
5. **When system learned?** — `TransactionInterval.recorded_at`, `superseded_at`; `TransactionInterval.known_at`; `version_at(..., transaction_time=...)`; `at_system_time`/`TemporalAxis.SYSTEM_TRANSACTION_TIME`; `apply_version_corrections`; `history(transaction_time=...)`; `LegalInstrument.recording_date`; reconstructed versions stamped `recorded_sys`. **Caveats (C1/C2):** replay stamps *all* appended versions at one `recorded_at`, middle versions get `superseded_at==recorded_at`, base dropped at `t≥rec`; operations carry **no transaction time**; `as_of_transaction` filters only base versions; `apply_corrections` unfiltered. `known_at` on replay output is unreliable.
6. **What was believed at prior transaction time?** — `version_at(..., transaction_time=T)`, `retrieve_bitemporal`, `apply_version_corrections`, `known_at`, `as_of_transaction`, `apply_version_corrections`. **Works** on a correctly maintained version store (verified Q1-Q4, `at_system_time`, correction recorded later vs earlier). **Fails** for `replay_amendments` output (C1/C2) and for operation-level corrections (C2): retroactive rewriting removes pre-correction view; `CORRECT_PREVIOUS_AMENDMENT` not system-time filtered. Golden G14 claims "old system-time view retained" but is only shape-tested.
7. **Certain / conditional / unknown / conflicting?** — `UncertaintyStatus{EXACT,PARTIALLY_RECONSTRUCTED,UNKNOWN_EFFECTIVE_DATE,CONFLICTING_SOURCES,MISSING_BASELINE_TEXT,UNRESOLVED_AMENDMENT,INSUFFICIENT_EVIDENCE}`, `ConflictStatus`, `ExecutionStatus`, `DateKnowledge`, `DatePrecision`, `CommencementStatus`. Unknown never sortable/in-force; conflicting/conditional indeterminate; `conflicting`/`conditional` with value not "known"; `CONFLICTING_SOURCES` emitted; `unresolved`/`pending`/`invalid`. **Caveats:** `DatePrecision.MONTH/YEAR`-known ⇒ `EXACT` (not downgraded); conflicting legal-event *dates* not auto-detected in replay (H); `version_at` maps conflicting boundary to `UNKNOWN_EFFECTIVE_DATE` not `CONFLICTING_SOURCES`; `APPLIED` emitted for no-ops; `UNKNOWN` legal date not passable through `TemporalQueryEngine`. 
8. **Distinguish enacted vs published vs effective vs recorded vs repealed vs partial-amended vs replaced vs correction-published-later.** See table after findings.

---

## Findings by severity

### CRITICAL

**C1. `recorded_at == superseded_at` makes interior versions invisible at every transaction time; bitemporal history from `replay_amendments` output is broken.**
- **Severity:** CRITICAL
- **File:line:** `temporal-engine/src/temporal_engine/amendments.py:1453` (`rec = max(recorded_at, prev.transaction.recorded_at)`), `amendments.py:1464` (`superseded_at=rec`), `amendments.py:1483` (`transaction=TransactionInterval(recorded_at=rec)`), `amendments.py:1526-1536` (single `recorded_sys`); `temporal-engine/src/temporal_engine/domain.py:308-313` (`known_at`: `t < recorded_at → False; superseded_at is None or t < superseded_at`); `domain.py:303-307` (`__post_init__` allows `superseded_at == recorded_at`); `temporal.py:619-622` (`_known_at_or_open`); `temporal.py:758-760` (system filter); `temporal.py:...` `history`. `REPLAY_EPOCH` `amendments.py:128`.
- **Reproduction:** (`PYTHONPATH=src`, stdlib only; synthetic.)
  ```
  python3 - <<'EOF'
  from datetime import date, datetime, timezone
  from temporal_engine.amendments import replay_amendments
  from temporal_engine.temporal import provision_at
  from temporal_engine.domain import (AmendmentOperation,AmendmentOperationType,LegalDate,LegalInterval,LegalProvision,ProvisionVersion,TransactionInterval,ValidationStatus)
  rec=datetime(2024,6,1,tzinfo=timezone.utc)
  base=ProvisionVersion(version_id="base",provision_id="p1",original_text="original",normalized_text="original",legal_interval=LegalInterval(start=LegalDate.known(date(2020,1,1)),end=LegalDate.not_applicable()),transaction=TransactionInterval(recorded_at=datetime(2019,1,1,tzinfo=timezone.utc)),source_id="src",evidence_ids=("ev",))
  def op(oid,eff,txt): return AmendmentOperation(operation_id=oid,operation_type=AmendmentOperationType.REPLACE_TEXT,target_id="p1",source_amendment_id="amd",evidence_id="ev",effective_date=LegalDate.known(eff),original_text_reference=None,resulting_text_reference=None,new_text=txt,validation_status=ValidationStatus.VALID,evidence_ids=("ev",))
  r=replay_amendments(base_versions=[base],operations=[op("a1",date(2021,1,1),"v1"),op("a2",date(2022,1,1),"v2")],provisions=[LegalProvision(provision_id="p1",instrument_id="inst",provision_label="Art1",provision_number="1")],recorded_at=rec)
  for v in r.versions: print(v.version_id, v.transaction.recorded_at.date(), v.transaction.superseded_at.date() if v.transaction.superseded_at else None, v.legal_interval.start.value, v.legal_interval.end.value, v.original_text)
  txn=datetime(2025,1,1,tzinfo=timezone.utc)
  print("legal2021 @txn2025:", provision_at(r.versions,"p1",date(2021,6,1),transaction_time=txn).uncertainty.value)  # UNKNOWN_EFFECTIVE_DATE
  print("legal2020 @txn2025:", provision_at(r.versions,"p1",date(2020,6,1),transaction_time=txn).uncertainty.value)  # UNKNOWN_EFFECTIVE_DATE
  print("no-txn legal2021:", provision_at(r.versions,"p1",date(2021,6,1)).original_text)  # v1
  EOF
  ```
  Observed: `p1@a1` prints `rec=2024-06-01 sup=2024-06-01 legal=[2021-01-01..2022-01-01] text=v1`; `legal2021 @txn2025 → UNKNOWN_EFFECTIVE_DATE`; `legal2020 @txn2025 → UNKNOWN_EFFECTIVE_DATE`; without `transaction_time` `v1`. Also `TransactionInterval(recorded_at=x, superseded_at=x).known_at(x) == False`. And `replay_amendments(..., recorded_at=rec, as_of_transaction=T).provision("p1").original_text == "v2"` for any T + querying at T → `UNKNOWN_EFFECTIVE_DATE`.
- **Impact:** `known_at`, `version_at`, `history`, `apply_version_corrections`, `_known_at_or_open`, `SYSTEM_TRANSACTION_TIME`, `provision_at`/`retrieve_bitemporal`, `replay_amendments(as_of_transaction=...)` all silently drop interior versions. "What was believed at transaction time T?" / historical reconstruction returns `UNKNOWN_EFFECTIVE_DATE` for dates that ARE reconstructable. `REPLAY_EPOCH` (`datetime(1,1,1)`) default makes all appended versions recorded at year 1 + superseded at year 1. Append-only history is effectively unqueryable on system time from replay output. No exception; silent wrong answer (honesty + correctness).
- **Required fix:** never emit `superseded_at <= recorded_at`. Either (a) `superseded_at=rec+ε` / require `>`, or (b) don't supersede same-recorded-at appended versions (leave `superseded_at=None`, rely on legal-interval closing + latest-recorded-wins + `correction_of_version_id`), or (c) stamp each appended version with a **distinct, monotonically increasing `recorded_at`** per operation order and a distinct superseding time. Harden `known_at` or `__post_init__`. Also don't drop base at `t≥rec`. 
- **Verification test:** `test_replay_two_amendments_middle_version_known_at_all_txn`: replay 2 ops at `rec`, assert `provision_at(..., D_mid_2021, transaction_time=rec)` returns `v1`, `transaction_time=rec+δ` returns `v1`, base visible at `t≥rec`, and `history(transaction_time=rec+δ)` length 3; `TransactionInterval(recorded_at=x, superseded_at=x).known_at(x)` semantics pinned. And `test_replay_as_of_transaction_reconstructs_prior_belief`.

**C2. Operation-level official corrections retroactively rewrite reconstructed history; no per-operation transaction time; `apply_corrections` not filtered by system time; no version-level correction; no `correction_of_version_id`; pre-correction belief not retained.**
- **Severity:** CRITICAL
- **File:line:** `amendments.py:491-530` `AmendmentOperation` (no `recorded_at`/`known_at`; `execution_status`... `new_effective_date`...); `amendments.py:543-...` `apply_corrections`; `amendments.py:1655` (`apply_corrections(all_input_ops)` before ordering, **not** filtered by `as_of_t`); `amendments.py:1547-1549` (only base versions filtered); `_CORRECTION_FIELDS`; `_merge_correction`; `CORRECT_PREVIOUS_AMENDMENT`; `_apply_operation` `CORRECT_PREVIOUS_AMENDMENT` `amendments.py:2367-2372` (`pop`, no version); `_close_and_append_version` `amendments.py:1434-1500` (`correction_of_version_id` param **never passed by any caller**; `_close_and_append_version(...)` calls at 2135/2213/2234/2265/2301/2321/2324/2335/2344/2350/2355); `temporal.apply_version_corrections` `temporal.py:643-668`; `Correction`; `ConflictResolution`; golden G14. `storage` persists `execution_status`/`conflict_status`/`corrects_operation_id` but no `recorded_at`.
- **Reproduction:**
  ```
  python3 - <<'EOF'
  ... # synthetic base + REPLACE_TEXT op a1 effective 2021 new_text=v1 + CORRECT_PREVIOUS_AMENDMENT c1 corrects=a1 effective=2023 new_text=v1-corrected
  r = replay_amendments(base_versions=[base], operations=[a1,c1], provisions=[prov], evidence=[ev], recorded_at=rec)
  print(r.versions)  # p1@a1 text='v1-corrected', NO pre-correction 'v1' version, correction_of_version_id=None, all recorded_at=rec
  print(r.corrections)  # Correction(previous_values={'new_text':'v1'}, corrected_values={'new_text':'v1-corrected'}, effective_date=..., ...)
  # then version_at(r.versions, legal_date=D, transaction_time=rec+1day) cannot recover 'v1' as-known-before-correction
  # and replay_amendments(..., as_of_transaction=rec_correction-1, ...) STILL applies c1 (no filtering of correction ops; no op recorded time)
  EOF
  ```
- **Impact:** **"correction-published-later"** and **"what was believed at prior transaction time?"** are not answerable from `replay_amendments`. A correction enacted/recorded at time Tc rewrites what the system would say for transaction times < Tc. `apply_corrections` can change `effective_date`, `operation_type`, `target_id`, `old_text/new_text`, `new_effective_date`, `payload`, etc., applied irrespective of `as_of_transaction`/`as_of_legal`. The engine's own `CONTRADICTORY_CORRECTIONS` only flags; deterministic-last still applied. Honesty + bitemporal integrity. `apply_version_corrections` works only for caller-built version stores. **NOTE:** C1 compounds.
- **Required fix:** give `AmendmentOperation` a system-time field (`recorded_at`, UTC; `known_at`/`recorded`), filter correction application by transaction time (a correction applies only at transaction times ≥ its `recorded_at`, and never rewrites earlier belief), and on correction emit a **new `ProvisionVersion`** with `correction_of_version_id`=corrected version id, distinct `recorded_at`, preserving the pre-correction version (append-only) so `apply_version_corrections`/`version_at(transaction_time=Tc-ε)` recovers pre-correction view. Keep `Correction.previous_values`. Persist per-version recorded/superseded + per-op recorded time.
- **Verification test:** `test_correction_published_later_preserves_prior_transaction_view`: replay (or hand-build) v1 recorded t1, original op recorded t1, correction recorded t3; assert `version_at(..., transaction_time=t2 in (t1,t3))` = pre-correction text, `transaction_time≥t3` = corrected text, `correction_chain`, `corrected_excluded`, `conflict_status` sane; `replay_amendments(as_of_transaction=t2)` excludes correction ops recorded > t2; correction version has `correction_of_version_id`. `test_replay_emits_version_level_correction`. 

---

### HIGH

**H1. Deferred commencement (`DELAY_COMMENCEMENT`, `SET_EFFECTIVE_DATE`) is NOT honored in legal-time version reconstruction; text applies at `op.effective_date`.**
- **Severity:** HIGH
- **File:line:** `amendments.py:2353-2358` `_COMMENCEMENT_TYPES` → `_close_and_append_version(st, op, recorded_sys, eff)` where `eff=effective_order_date(op)=op.effective_date` (`amendments.py:378-394`, `eff` at loop); `_apply_operation` `REPLACE_TEXT` etc apply regardless of commencement; `_COMMENCEMENT_TYPES` itself requires `_effective_known(op)` (op's own effective, `amendments.py:1769-1783`) and orders by `op.effective_date`; `new_effective_date` used only in `commencement_of`, NOT for `_close_and_append_version`. `commencement_of` `amendments.py:1092-...`; `_COMMENCEMENT_TYPES` filter `o.target_id==target_id`; `record_commencement(op.source_amendment_id, op.source_amendment_id)` `amendments.py:1677,1798-1803`; `record_commencement` only called `if source_amendment is not None`; `commencement` output `amendments.py:1998`. `_legal_date_kind` `amendments.py:1076`. `CommencementEvent`. Golden G09.
- **Reproduction:**
  ```
  python3 - <<'EOF'
  ... # base 'original' start 2020; REPLACE_TEXT a1 effective=2022 new='delayed-new'; DELAY_COMMENCEMENT d1 target=p1 effective=2022 new_effective_date=known(2023-01-01)
  r=replay_amendments(...); 
  # versions: base[2020..2022]; p1@a1[2022..2022] empty; p1@d1[2022..None] 'delayed-new'
  provision_at(r.versions,"p1",date(2022,6,1)).original_text == 'delayed-new'   # should still be 'original' if commencement delayed to 2023
  r.commencement == []                                                          # no p1 commencement; (with amendments=[...] -> target 'amd', delayed=False, commencement=2022)
  commencement_of("p1", operations=ops).commencement_date.value == date(2023,1,1) and .delayed==True and .status==KNOWN_COMMENCED   # separate API disagrees
  EOF
  ```
- **Impact:** **deferred commencement** can't be answered: a provision whose amendment commencement is delayed to a later date is reported in force from `op.effective_date`. `DELAY_COMMENCEMENT`/`SET_EFFECTIVE_DATE` create a (frequently empty `[x..x]`) version boundary at `op.effective_date`, not at `new_effective_date`. Text-amendment application and commencement are decoupled; `commencement_of` and `_apply_operation` use **different targets** (provision vs `source_amendment_id`) and **different sources**; replay emits commencement keyed by amendment id only when `amendments` provided, never for provisions. Combined with C1, system-time also off. Conditional/unknown commencement (`CONDITIONAL`/`UNKNOWN` `new_effective_date`) doesn't prevent application.
- **Required fix:** define precisely whether `op.effective_date`=enactment vs commencement; apply text-amendments at the **commencement date** (or require caller to put commencement in `effective_date` and forbid `DELAY/SET` shifting already-applied text); make `_COMMENCEMENT_TYPES` use `op.new_effective_date` for `_close_and_append_version`, not `eff`, and not emit a spurious empty version; don't apply text before commencement; record commencement per **provision/instrument target**; reconcile `commencement_of` target semantics with `_apply_operation`. Honor `CONDITIONAL`/`UNKNOWN` commencement (don't apply text; emit `CONDITIONAL`/`UNKNOWN_COMMENCEMENT` + uncertainty). 
- **Verification test:** `test_delayed_commencement_text_not_in_force_until_new_effective_date`: base 2020; REPLACE_TEXT effective E; DELAY_COMMENCEMENT new_effective_date=C>E; assert text original for D∈[E,C), new for D≥C; no `[x..x]` empty version; `r.commencement` has target p1 with `delayed`, `commencement_date=C`, `status`; `provision_at` agrees with `commencement_of`. `test_conditional_commencement_not_applied`. 

**H2. `RETROACTIVE_EFFECT` ordering + inverted-interval handling drops retroactive effects; `as_of_legal`/ordering use `effective_date`, not `new_effective_date`.**
- **Severity:** HIGH
- **File:line:** `amendments.py:378-394` `effective_order_date` returns `op.effective_date` (doc says ordering by own `effective_date`; retro date only for created version's legal start); `operation_sort_key` `amendments.py:396-415`; `_apply_operation` `RETROACTIVE_EFFECT` `amendments.py:2270-2312`; `effective_retro = op.new_effective_date if known else eff` `amendments.py:2299`; `_close_and_append_version` closes current chain-tip with `end=effective_retro` `amendments.py:1454-1469`; `try/except ValueError → UNRESOLVED` `amendments.py:2301-2311`; `_effective_known(op)` `amendments.py:1769-1783`; `as_of_legal` `amendments.py:1785-1792`; `_effective_known`. Golden G10. (`RETROACTIVE_EFFECT` retro from before base start also → inverted → UNRESOLVED.)
- **Reproduction:**
  ```
  python3 - <<'EOF'
  ... # base 'original' start 2020; op a2021 REPLACE_TEXT effective=2021-01-01 new='amended-2021'; op retro RETROACTIVE_EFFECT effective=2023-01-01 new='retroactive' new_effective_date=known(2020-06-01)
  r=replay_amendments(...); 
  print(r.applications)  # a2021 APPLIED; retro UNRESOLVED 'retroactive ordering would create inverted interval; not applied'
  provision_at(...,date(2020,6,15))=='original'; provision_at(...,date(2021,6,1))=='amended-2021'; retroactive NOT applied; no retro version
  # ordering retro first only if caller sets op.effective_date=2020-06-01 (and then as_of_legal=2022 makes a2021 PENDING hmm); 
  # with op.effective_date=2020-06-01 + new_effective_date=2020-06-01 + no other ops -> works, but uncertainty=PARTIALLY_RECONSTRUCTED (not EXACT, golden G10 EXACT)
  EOF
  ```
- **Impact:** **retroactive effect** is not correctly reconstructed when combined with other amendments; a retroactive op effective/ordered after a later amendment inverts the current version's interval and is silently→`UNRESOLVED`. Ordering by `effective_date` vs retro `new_effective_date` inconsistent; `as_of_legal` filters by `effective_date`. Simple single-op retroactive works but sets `PARTIALLY_RECONSTRUCTED`. Also **C1** makes retroactive + system-time wrong. `unknown`/`conditional` `new_effective_date` → `effective_retro=eff`. 
- **Required fix:** order operations by the **effective legal start** of their effect (for `RETROACTIVE_EFFECT`, `new_effective_date`/retro date) in a way that reconstructs intervals without inversion; rebuild intervals from scratch per target rather than closing current tip; apply retroactive to the version in force at retro date; treat `as_of_legal` against effective legal start; don't invert; don't require `effective_date` known if retro known. 
- **Verification test:** `test_retroactive_effect_with_other_amendments`: base 2020; amendment effective 2021; retroactive effective/enacted 2023 retro 2020-06-01; assert no `UNRESOLVED`, no inversion, text at 2020-06-15 = retroactive (and 2021-01-01+ per legal precedence), `version_at` agrees, `as_of_legal=2022` vs `2023`, `uncertainty`, no crash. `test_retroactive_unknown_retro_date`. 

**H3. `REPLACE_TEXT` / `INSERT_TEXT` / `DELETE_TEXT` (non-`RETROACTIVE_EFFECT`) can crash `replay_amendments` with uncaught `ValueError: inverted legal interval`.**
- **Severity:** HIGH
- **File:line:** `amendments.py:2213` `_close_and_append_version(st, op, recorded_sys, eff, original_text=new_text)` (no `try`); `amendments.py:2234`, `amendments.py:2265`; `domain.py:247-260` `LegalInterval.__post_init__` raises `ValueError("inverted legal interval...")`; contrast `_apply_operation RETROACTIVE_EFFECT` `try/except ValueError` `amendments.py:2301-2311`. (`_effective_known` doesn't prevent `effective < prev.start`.) 
- **Reproduction:** synthetic base legal start `2020-01-01`; `REPLACE_TEXT` op `effective=2019-01-01` `new_text="changed"`. `replay_amendments(...)` → `ValueError: inverted legal interval: start 2020-01-01 > end 2019-01-01`. No `OperationApplication`, no `UNRESOLVED`, whole replay aborts. 
- **Impact:** a single operation whose `effective` precedes current version start (e.g. retroactive-ish amendment modeled with `REPLACE_TEXT`, or correcting baseline start) crashes deterministic replay; nothing reported. Contradicts "Invalid targets are reported, never silently dropped" + `ExecutionStatus.INVALID/UNRESOLVED`. `order_operations` sorts by effective but base start not reconciled. 
- **Required fix:** wrap `_close_and_append_version` for all op types in `try/except ValueError` → `UNRESOLVED`/`CONFLICTING_SOURCES` (mirror `RETROACTIVE_EFFECT`), or rebuild intervals without inversion; never let `LegalInterval` construction escape replay. 
- **Verification test:** `test_replace_text_effective_before_base_start_no_crash_unresolved`, `test_insert/delete...`, assert `ExecutionStatus` + uncertainty, original preserved, no `ValueError`, replay deterministic. 

**H4. `LegalInterval.contains` ignores `DatePrecision`; `MONTH`/`YEAR`-known dates treated as exact fully-known days; boundary anchor not normalized; ordering is precision-insensitive.**
- **Severity:** HIGH
- **File:line:** `domain.py:262-291` `LegalInterval.contains` (uses `start.value`/`end.value`, `start_inclusive`,`end_inclusive`; never reads `precision`); `domain.py:200-233` `LegalDate` (`__post_init__` allows `KNOWN`+`MONTH/YEAR`+`value`; `is_known`-equivalent); `temporal.py:339-345` `is_known` (`precision != UNKNOWN`, `knowledge==KNOWN`, `value` not None → True); `temporal.py:394-421` `_ordering_key`/`compare_legal_dates` (ordinal of `value`, precision ignored; doc "precision-coarse dates still sort by their concrete anchor"); `amendments.py:396-415` `operation_sort_key` (`d.value.toordinal()`); `_effective_known` `is_known`; `_close_and_append_version` `end=effective`,`start=effective`; storage round-trip preserves precision but semantics don't use it. `UncertaintyStatus` has no precision-driven downgrade. `_legal_date_from_columns` reconstructs precision. 
- **Reproduction:**
  ```
  python3 - <<'EOF'
  from temporal_engine.domain import LegalDate, LegalInterval, DatePrecision
  iv=LegalInterval(start=LegalDate.known(date(2020,1,1),precision=DatePrecision.YEAR,original_text="2020"),end=LegalDate.not_applicable())
  print(iv.contains(date(2019,12,31)), iv.contains(date(2020,1,1)), iv.contains(date(2020,6,15)), iv.contains(date(2020,12,31)))  # False True True True ; "effective 2020" indeterminate within year
  iv2=LegalInterval(start=LegalDate.known(date(2010,1,1)),end=LegalDate.known(date(2020,1,1),precision=DatePrecision.YEAR,original_text="2020"))
  print(iv2.contains(date(2020,6,15)))  # False ; year-precision END excludes whole 2020 due end-exclusive anchor 2020-01-01
  # month precision anchor 2020-05-15 excludes 2020-05-01
  print(LegalInterval(start=LegalDate.known(date(2020,5,15),precision=DatePrecision.MONTH),end=LegalDate.not_applicable()).contains(date(2020,5,1)))  # False
  # replay with YEAR effective '2022': p1@a1 start 2022-01-01 prec=YEAR; base end prec=YEAR; provision_at(...,2022-06-1) EXACT
  EOF
  ```
  Also `compare_legal_dates(year_anchored_2020_01_01, known_2020_01_02) == -1`, `... vs known_2020_01_01 == 0`. 
- **Impact:** **date precision** is *recorded* + persisted verbatim but NOT applied. A `YEAR`-precision effective date "2022" or `MONTH` "May 2020" yields `EXACT` in-force answers for days within the period where boundary is unknown; a year-precision *end* can incorrectly exclude the entire period; ordering/conflict `operation_sort_key`/`_ordering_key` treat coarse dates as exact anchors; `replay_amendments` closes intervals at coarse boundaries. Silent overstatement of certainty. Contradicts README OD-TIME-006 framing. 
- **Required fix:** define per-precision interval semantics; normalize anchors (e.g. year→[YYYY-01-01, next-year-01-01), month→[.., next-month)); for `contains`, return `None` (indeterminate) when boundary precision can't decide `as_of`, or widen interval; downgrade `UncertaintyStatus` (e.g. `PARTIALLY_RECONSTRUCTED`/not `EXACT`) when any boundary precision≠DAY; `_ordering_key`/`operation_sort_key` return `None`/lower confidence for coarse; preserve `original_text`. 
- **Verification test:** `test_month_precision_start_contains_whole_month_or_indeterminate`, `test_year_precision_end_not_exclude_period`, `test_year_precision_effective_not_exact`, `test_compare_coarse_vs_day_indeterminate`, `test_operation_sort_coarse_not_known_rank`, round-trip + semantics. 

**H5. `version_at` winner selection breaks ties on `version_id` STRING, not legal/application order; `_version_transaction_key=(recorded_at, version_id)`; replay stamps uniform `recorded_at`.**
- **Severity:** HIGH
- **File:line:** `temporal.py:615-616`; `temporal.py:758-768` (`matches.sort`,`unknown_candidates.sort`); `temporal.py:819-825` `winner=candidates_out[-1]` / `winner=matches[-1]`; `temporal.py:789-806`; `_apply_operation` `version_id=f"{pid}@{op.operation_id}{version_suffix}"` `_close_and_append_version` `amendments.py:1479`; `recorded_sys` single; `storage.py:264` `ORDER BY provision_id, transaction_recorded_at, version_id`. `order_operations` ordering is separate from version selection ordering.
- **Reproduction:** two appended versions same `recorded_at`, both matching `as_of`, different text → winner = lexicographically-larger `version_id`. E.g. `p1@a10` sorts before `p1@a2`. With replay (C1) interior versions invisible; when visible (no `transaction_time`, or hand-built store) ordering by string `version_id`. Conflict still flagged `CONFLICTING_SOURCES`, but `version` returned. 
- **Impact:** "which version/amendment is current" can be wrong; `winner` not guaranteed latest-applied/latest-legal; `pX@a10` vs `pX@a2`; operation-id ordering not chronological; `CORRECT...`. Combined with C1/C2. Conflict flagged but `is_exact` false though version returned. 
- **Required fix:** store explicit monotonic application `seq`/`recorded_at` + `legal_order`; order by `(recorded_at, application_order, version_id)`; don't rely on `version_id` lexicographic; on conflict, don't silently return a winner (or make winner choice explicit + `CONFLICTING_SOURCES`). 
- **Verification test:** `test_version_tiebreak_not_string_version_id`, `test_a10_vs_a2_ordering`, `test_conflicting_versions_no_silent_winner_or_explicit`. 

**H6. Conflicting legal event dates are NOT detected; `detect_conflicts` is same-(target,effective-ordinal,legal_order)-slot only; conflicting `DateKnowledge` mapping.**
- **Severity:** HIGH
- **File:line:** `amendments.py:939-990` `_compatible`/`detect_conflicts` `slot=(target, d.value.toordinal(), legal_order)`; applied sequentially; no cross-slot conflict; `_apply_operation` applies; `version_at` `conflict_status=CONFLICTING_SOURCES` only for overlapping in-force same-target differing text/interval, NOT conflicting `DateKnowledge` boundary; `_matches_legal` None→`unknown_candidates`→`UNKNOWN_EFFECTIVE_DATE` + `conflict_status=NONE` `temporal.py:...`; `commencement_of` has conflicting-date detection (`distinct_known>1`, `conflicting_flag` `amendments.py:1223-1235`) but replay doesn't use it for amendment effective dates. Golden G13/G19. 
- **Reproduction:** synthetic two `REPLACE_TEXT` same target same `new_text="X"`, `effective=2022-01-01` vs `effective=2023-01-01`, different `source_amendment_id` → both `APPLIED`, `conflicts=[]`, `uncertainty=EXACT`. Two ops `new_text=A` vs `B`, effective 2022 vs 2023 → both applied, final=B (later ordered), no `CONFLICTING_SOURCES`. A `ProvisionVersion` with `start.knowledge=CONFLICTING` → `version_at` `UNKNOWN_EFFECTIVE_DATE`, `conflict_status=NONE`. 
- **Impact:** **conflicting** legal event dates/content across sources not surfaced as conflict; silent ordered application; no silent-winner guarantee violated for date conflicts. Golden G19 unverified. 
- **Required fix:** detect cross-slot conflicts for same target+op-kind with different effective dates / `DateKnowledge.CONFLICTING`, and same-target incompatible changes across slots; map `DateKnowledge.CONFLICTING`/`CONDITIONAL` boundary to `ConflictStatus.CONFLICTING_SOURCES`/`UNKNOWN_EFFECTIVE_DATE` + uncertainty; don't apply conflicted ops. 
- **Verification test:** `test_conflicting_effective_dates_across_sources_conflict`, `test_conflicting_content_across_dates_conflict`, `test_conflicting_date_knowledge_maps_conflicting_sources`. 

**H7. Partial repeal / partial amendment does NOT reduce text; `UNRESOLVED`; `affected_text_reference` recorded not applied; no `PARTIALLY_AMENDED`.**
- **Severity:** HIGH
- **File:line:** `amendments.py:2315-2328` `REPEAL_PROVISION partial` → `_close_and_append_version(st, op, recorded_sys, eff, repeal_text=...)` (no `original_text`, `repealed` not set; `new_original=state.original_text` `_close_and_append_version`); `partial_repeal`, `UNRESOLVED`, `PARTIALLY_RECONSTRUCTED`, `UNRESOLVED_AMENDMENT`; `_is_partial` `amendments.py:...` (`payload partial`, `affected_text_reference`); `REPEAL_INSTRUMENT partial` `amendments.py:2126-2153`. `REPLACE_TEXT`/`DELETE_TEXT`/`INSERT_TEXT` = partial text amendment separately. Golden G08 (uses `DELETE_TEXT`, not partial-repeal op). `ProvisionVersion` no partial flag; `ReplayedProvision.partial_repeal`. 
- **Reproduction:** synthetic base `"alpha beta"`; `REPEAL_PROVISION` `effective=...` `payload={"partial":"true","affected_text_reference":"alpha"}` (or `RepealEvent(partial=True, affected_text_reference="alpha")`) → new version **unchanged `"alpha beta"`**, `partial_repeal=True`, `ExecutionStatus.UNRESOLVED`, `repealed=False`, `repeal_text="alpha"`, NOT applied to text. `provision_at` after eff returns `"alpha beta"`. 
- **Impact:** **partial-amended** can't be reconstructed; partial repeal not reduced; partial repeal reported `UNRESOLVED` not applied; `partial_repeal` flag only on `ReplayedProvision`, not `ProvisionVersion`. 
- **Required fix:** model partial repeal/partial amendment; apply `affected_text_reference` removal when safe; emit `PARTIALLY_AMENDED`/`partial` on version; propagate `partial_repeal`; keep `UNRESOLVED` only when text not reconstructable. 
- **Verification test:** `test_partial_repeal_removes_affected_text_when_known`, `test_partial_repeal_unresolved_when_text_not_reconstructable`, `test_partial_vs_full_repeal`. 

**H8. `ExecutionStatus.APPLIED` is emitted for operations that apply NOTHING.**
- **Severity:** HIGH
- **File:line:** `amendments.py:2155-2157` `if st is None: return [base_app(ExecutionStatus.APPLIED, ValidationStatus.VALID, ConflictStatus.NONE, "applied at instrument level",...)]` (comment "target is instrument-level only; handled above" — only `REPEAL_INSTRUMENT` handled above); `_target_exists` `amendments.py:...` allows `target in known_instruments` for non-repeal; `_apply_operation` `_COMMENCEMENT_TYPES` after `st` None; `apply_operation` standalone `amendments.py:2455-2458` `_apply_operation` + `resulting = st.chain[-1]...`; `_apply_operation` `CORRECT_PREVIOUS_AMENDMENT` `amendments.py:2367-2372` returns `APPLIED` `"correction recorded; applied to corrected operation"` but `st.applied_operation_ids.pop()`, no version; `apply_operation` standalone `CORRECT_PREVIOUS_AMENDMENT` `amendments.py:2392+` no `apply_corrections`, returns `APPLIED`, `resulting_version=None`. `CORRECT_PREVIOUS_AMENDMENT` branch in `apply_corrections` removes from effective stream. 
- **Reproduction:** synthetic instrument `inst` + provision `p1`; `REPLACE_TEXT target="inst" new="X"` → `APPLIED` `"applied at instrument level"`, `p1` unchanged, `versions` length unchanged. `apply_operation(CORRECT_PREVIOUS_AMENDMENT corrects=a1 new_text=..., pv, known_targets=[p1,a1])` → `APPLIED`, `resulting_version=None`, no change. In `replay_amendments`, `CORRECT_PREVIOUS_AMENDMENT` `APPLIED` but no provision change (correction applied to target op; honest-ish but paired with C2). 
- **Impact:** false "done" / honesty violation; `applied` list claims applied; caller can't trust `ExecutionStatus.APPLIED`. `apply_operation` public API misreports. 
- **Required fix:** return `INVALID_TARGET`/`UNRESOLVED` for non-repeal on instrument-only targets; `_apply_operation` should not emit `APPLIED` when `st is None`; standalone `apply_operation` for `CORRECT_PREVIOUS_AMENDMENT` should call `apply_corrections` or return `UNRESOLVED`/`INVALID`, never `APPLIED` + `resulting_version=None`; align with `correct_operation`. 
- **Verification test:** `test_applied_requires_mutation`, `test_instrument_target_non_repeal_invalid`, `test_standalone_correction_applies_or_not_applied`, `test_correct_previous_amendment_no_phantom_applied`. 

**H9. `AmendmentOperation.execution_status`, `validation_status`, `conflict_status` on input are ignored; replay re-derives; persisted statuses round-tripped but not honored.**
- **Severity:** HIGH (or MEDIUM)
- **File:line:** `domain.py:491-530`; `amendments.py` `_apply_operation`/`validate_operation` (no read of those fields; `invalid_target_issues` only structural); `_apply_operation` emits fresh `OperationApplication.status`; `storage._operation_from_row` reads `execution_status`/`validation_status`/`conflict_status` (`storage.py:...`); `list_amendment_operations`. 
- **Reproduction:** synthetic `REPLACE_TEXT` `new_text=X` + `execution_status=INVALID`, `validation_status=INVALID`, `conflict_status=UNRESOLVED` → replay emits `APPLIED`/`VALID`/`NONE`, applies X. 
- **Impact:** a caller-persisted op recorded as invalid/conflicting/unresolved is re-applied; honesty; conflict not honored. 
- **Required fix:** honor input `execution_status`/`conflict_status` (skip non-applied; carry conflict), or document replay re-derives and don't persist as authoritative; reconcile. 
- **Verification test:** `test_input_invalid_status_not_applied`, `test_input_conflict_status_respected`, `test_roundtrip_then_replay`. 

**H10. `_apply_operation` `_close_and_append_version` doesn't set `correction_of_version_id`; version-level correction linkage not produced by replay; `apply_version_corrections` can't filter replay output.** (subset of C2 but explicit)
- **Severity:** HIGH
- **File:line:** `_close_and_append_version` `amendments.py:1434-1500` `correction_of_version_id=correction_of_version_id` default `None`; **no caller passes it** (`_apply_operation` calls 2135/2213/2234/2265/2301/2321/2324/2335/2344/2350/2355); `temporal.apply_version_corrections` `temporal.py:643`; `correction_chain` `temporal.py:623`. 
- **Impact:** replay-produced "corrected" versions can't be filtered via `apply_version_corrections`; no append-only correction version; pre-correction not retained. See C2. 
- **Verification test:** `test_replay_correction_emits_correction_of_version_id`. (fold into C2 verification)

---

### MEDIUM

**M1. `replay_amendments` `as_of_transaction` only filters base versions; `as_of_legal` only filters operation application, not base legal start; `ReplayedProvision` output isn't "in force at as_of_legal"; single `recorded_sys`.** (See C1/C2; separate.)
- **Severity:** MEDIUM
- **File:line:** `amendments.py:1519-1536`, `1547-1549`, `1655`, `1785-1792`, `1913-2014`; `_apply_operation`. `as_of_transaction` doc `amendments.py:1519`. `recorded_sys` `REPLAY_EPOCH`. 
- **Reproduction:** base legal start 2030 no ops `as_of_legal=2020-01-01` → `ReplayedProvision.original_text='future-base'`, `EXACT`. `as_of_transaction=T` + recorded_at explicit + ops not filtered. 
- **Impact:** `replay_amendments(as_of_legal=D).provision(pid).original_text` ≠ text on D; `as_of_transaction` not full system-time reconstruction; `recorded_at` uniform. Use `version_at` on `.versions`. 
- **Required fix:** filter base versions by legal `contains(as_of_legal)`, apply `version_at` for output, make `as_of_transaction` full system-time, per-op recorded. 
- **Verification test:** `test_as_of_legal_excludes_future_base`, `test_replayed_output_matches_version_at`, `test_as_of_transaction_full`. 

**M2. `TransitionalProvision` is passed through, sorted, never applied; no effect on version selection or uncertainty.** Golden G11 unverified.
- **Severity:** MEDIUM
- **File:line:** `domain.py:558-568`; `amendments.py:2002` `transitional=tuple(sorted(...))`; `ReplayedProvision`/`ProvisionVersion`; `version_at`; `_apply_operation`. `schema transitional_provisions`. 
- **Reproduction:** synthetic base `permanent` 2020; `TransitionalProvision(transitional_id,instrument,provision p1, original_text='temporary', applies_to, start=2020,end=2023,unknown_end=False,evidence)` → `provision_at` at 2021 = `permanent`, at 2024=`permanent`; `r.transitional` passthrough; `uncertainty=EXACT`. 
- **Impact:** **transitional provisions** can't be answered. 
- **Required fix:** incorporate `TransitionalProvision` into version reconstruction / `version_at`, apply `applies_to`, honor `start/end/unknown_end`, emit `PARTIALLY_RECONSTRUCTED`, don't assume unknown end. 
- **Verification test:** `test_transitional_applies_before_end`, `test_transitional_unknown_end_not_assumed`, `test_transitional_partially_reconstructed`. 

**M3. No constitutional-ruling / judicial-review model.** `LegalInstrumentType.JUDGMENT` + `CONSTITUTION` exist; no relationship/op for a ruling striking down/invalidating an instrument or amendment, no retroactive constitutional effect, no effective date for ruling, no linking ruling→affected provisions/versions, no reconstruction. (Do NOT invent legal interpretation.)
- **Severity:** MEDIUM
- **File:line:** `domain.py` `LegalInstrumentType` (CONSTITUTION, JUDGMENT, TRANSITIONAL, ...); `AmendmentOperationType` (no judicial invalidation); `_apply_operation`; `RepealEvent`; `ConflictResolution`. 
- **Reproduction:** no API; `replay_amendments` cannot apply a synthetic `JUDGMENT` instrument that repeals/invalidates `p1`/amendment `a1` or retroactively restores text. 
- **Impact:** **constitutional rulings** can't be modeled/reconstructed. 
- **Required fix:** add synthetic `RULING`/judicial op type(s) + relationships (target instrument/provision/amendment, ruling legal/effective date, retroactivity, transitional savings, linking ruling→version), apply in ordering; remain `NOT_DETERMINED` on legal effect. 
- **Verification test:** synthetic constitutional-ruling invalidation reconstructed on both axes. 

**M4. No explicit `REPLACED` / `PARTIALLY_AMENDED` provision state; repealed provisions returned as in-force `EXACT`; no `REPEALED` uncertainty.**
- **Severity:** MEDIUM
- **File:line:** `ProvisionVersion.repealed/repeal_text`; `temporal._matches_legal` (no repealed check); `version_at`; `query._from_selection` `repealed=bool(...)`, `uncertainty` not downgraded; `UncertaintyStatus`; `REPEAL_*`; `partial_repeal`; `end_of_effect`. No `REPLACED`. 
- **Reproduction:** repeal p1 effective 2022 → `provision_at(p1, 2023)` returns repealed version `original_text`, `uncertainty=EXACT`, `repealed=True`, `is_exact=True`. `compare_versions_at_dates` doesn't distinguish. 
- **Impact:** **repealed vs partial-amended vs replaced vs corrected** not in uncertainty; "current text" callers must check `repealed` manually; `is_exact`. 
- **Required fix:** exclude repealed from in-force matching or emit `REPEALED` + not `EXACT`; add `REPLACED`/`PARTIALLY_AMENDED`; propagate. 
- **Verification test:** `test_repealed_not_exact_in_force`, `test_replaced_distinguished`, `test_partial_amended_flag`. 

**M5. Enacted / published / effective / recorded not all modeled on `AmendmentOperation`/`ProvisionVersion`; `enactment` not propagated; no per-operation transaction time.** (see table.)
- **Severity:** MEDIUM
- **File:line:** `domain.py` `LegalInstrument` (enactment/publication/effective/commencement/recording/end_of_effect/repeal), `AmendmentInstrument` (enactment/publication/effective), `AmendmentOperation` (only `effective_date`+`new_effective_date`; no `enacted`/`published`/`recorded_at`), `ProvisionVersion` (`legal_interval`+`transaction`); `migrations`. 
- **Impact:** can't distinguish enacted vs published vs effective on operations; `DELAY_COMMENCEMENT`... see H1; `AmendmentOperation.effective_date` overloaded. 
- **Required fix:** explicit fields; see C1/C2/H1. 
- **Verification test:** synthetic enacted≠published≠effective≠commencement≠recorded. 

**M6. `RENUMBER_PROVISION` keeps stable `provision_id` but new number isn't aliased; `MOVE_PROVISION` doesn't change instrument; `ProvisionVersion` lacks `provision_number`.**
- **Severity:** MEDIUM
- **File:line:** `amendments.py:2330-2348`; `known_provision_ids`; `renumbered`/`moved`; `ProvisionVersion`; `REPEAL_INSTRUMENT` `st.instrument_id==target`. 
- **Reproduction:** `RENUMBER_PROVISION new_provision_number=5` then `REPLACE_TEXT target="5"` → `INVALID_TARGET unknown target '5'`; only `target="art-1"`. `MOVE_PROVISION new_container=...` doesn't re-instrument. 
- **Impact:** provision identity across renumbering/move; `Article X` by number unreliable. 
- **Required fix:** alias new number→stable id; version carries `provision_number`; re-target on renumber; `MOVE_PROVISION` new instrument. 
- **Verification test:** `test_renumber_then_target_new_number`, `test_provision_number_in_version`, `test_move_to_instrument`. 

**M7. `InstrumentVersion` inputs are dropped; instrument versions not reconstructed/output; `REPEAL_INSTRUMENT` emits no repealed instrument version.**
- **Severity:** MEDIUM
- **File:line:** `amendments.py` base_instrument_versions, `all_versions` ProvisionVersion-only, `_apply_operation REPEAL_INSTRUMENT`, `ReplayResult.versions`; `replay_amendments`. `InstrumentVersion`. `version_at` accepts `InstrumentVersion`. `storage` `instrument_versions` schema no Python writer. 
- **Reproduction:** `replay_amendments(base_versions=[InstrumentVersion...], REPEAL_INSTRUMENT...)` → `versions=()`, `instruments_repealed=('inst',)`, `APPLIED`. 
- **Impact:** legal **instrument** version identity/history not reconstructed. 
- **Required fix:** output instrument versions; emit repealed instrument version; persist. 
- **Verification test:** `test_instrument_version_roundtrip_replay`. 

**M8. `_effective_sort`/`amendment_history` unknown→"9999-12-31" last; `SQLiteStorage.list_amendment_operations` `ORDER BY effective_date` SQLite NULL-first; inconsistent ordering.** (`query.py:239`, `storage.py:330`, `order_operations`.)
- **Severity:** MEDIUM
- **Reproduction:** stored unknown-effective + known → `list_amendment_operations` returns unknown first; `amendment_history` returns unknown last. 
- **Required fix:** consistent unknown-last + stable key; raw storage order match `order_operations`. 
- **Verification test:** `test_unknown_effective_ordering_consistent`. 

**M9. `apply_version_corrections` correction precedence vs `known_at(superseded_at)`; `corrected[target]=...`; not combined robustly with replay (see C1/C2).** 
- **Severity:** MEDIUM
- **File:line:** `temporal.py:643-668`. 
- **Reproduction:** corrected target also `superseded_at`... etc. 
- **Required fix:** define precedence; test. 

**M10. `TemporalQueryEngine`/`ApiService` cannot express unknown/conditional/conflicting legal date; `_coerce_date` raises `TypeError`; `legal_date` `date|str`.** (vs `version_at`.)
- **Severity:** MEDIUM
- **File:line:** `query.py:233-236`, `query.py:96-103`, `api.py retrieve_legal_provision`, `openapi`. 
- **Reproduction:** `retrieve_provision_as_of("p1", None|LegalDate.unknown())` → `TypeError fromisoformat`. 
- **Required fix:** `_coerce_date` accept `None`→unknown + `LegalDate`; `legal_date` type; map `UNKNOWN_EFFECTIVE_DATE`. 
- **Verification test:** `test_unknown_legal_date_through_query_engine`. 

**M11. `_apply_operation` `_COMMENCEMENT_TYPES` creates degenerate empty `[x..x]` version + relies on C1; `_COMMENCEMENT_TYPES` require own `effective_date` known.** (part H1.)
- **Severity:** MEDIUM

**M12. `_apply_operation` `_close_and_append_version` `_matches_legal`... `end_inclusive` forced False; `start_inclusive`=True; preserves prev `start_inclusive`; not `end_inclusive`.** 
- **Severity:** LOW/MEDIUM. 

---

### LOW

**L1. `_field_str` stringifies `LegalDate` in `Correction.previous_values/corrected_values` (`isoformat`/knowledge); precision/uncertainty/original_text lost in correction record.** (`amendments.py`.) 
**L2. `provenance` reads `version.original_text_reference` via `hasattr` → always `None` on `ProvisionVersion`.** (`query.py`.) 
**L3. `_is_partial` `REPEAL_PROVISION` `affected_text_reference`→partial; `repeal_text or payload.get(...) if payload...` precedence.** 
**L4. `apply_operation` standalone `evidence_verified=bool(ev_ids)`, not resolution; `known_evidence`.** 
**L5. `UNKNOWN_EVIDENCE` not in `invalid_target_issues`; evidence-less construction `evidence_ids=("",)`.** 
**L6. `content_hash` not set on replayed versions (`content_hash=None`).** 
**L7. `_ordering_key` `BEFORE_RECORD` `(0,0)` vs `contains` `end.value is None→None`.** 
**L8. `_version_from_base_proposal` empty baseline `legal start UNKNOWN`.** etc.

### INFO (things that are correct / honest)
- Append-only, UTC `TransactionInterval`, half-open `[recorded_at, superseded_at)`, `[start,end)`, naive rejected, `ensure_utc`, no `utc_now()` in replay, `REPLAY_EPOCH`, deterministic total order `operation_sort_key`, no input-order dependence, `unknown` never sortable/in-force, no fabricated dates, `CONFLICTING`/`CONDITIONAL` indeterminate, `_effective_known`→`NOT_APPLIED_UNKNOWN_DATE`, conflicts never silently resolved + `resolve_conflict_as_authorized_reviewer`, missing baseline not fabricated, `_TEXT_MUTATING` + `has_baseline`, `RETROACTIVE_EFFECT` inversion → `UNRESOLVED` (R1), renumber keeps stable id + says so, `legal_interpretation_status=NOT_DETERMINED`, `SHA-256` integrity-not-authenticity, storage append-only triggers + round-trip precision, `retention` conservative, `apply_corrections` cycle-safe + `CONTRADICTORY_CORRECTIONS`, `apply_version_corrections` + `correction_chain`, `SYSTEM_TRANSACTION_TIME`, `unknown_candidates`, `PARTIALLY_RECONSTRUCTED`, `_from_selection` evidence downgrades. **BUT** `test_golden` only validates dataset shape (not engine output vs golden expectations); `test_bitemporal_retrieval_separates_legal_and_system_time` checks only `.original_text` not `conflict_status`; shipped tests pass (338) while above bugs reproduce.

---

## Enacted vs published vs effective vs recorded vs repealed vs partial-amended vs replaced vs correction-published-later

| Concept | Modeled? | Where | Caveat |
|---|---|---|---|
| **Enacted** | Partial | `LegalInstrument.enactment_date`, `AmendmentInstrument.enactment_date`; `migrations` `enactment_date`. NOT on `AmendmentOperation`, NOT on `ProvisionVersion`, NOT propagated to version. | Operation `effective_date` overloaded; see M5. |
| **Published** | Partial | `LegalInstrument.publication_date`, `AmendmentInstrument.publication_date`, `SourceDocument.publication_date`, `source_acquisition_date`. NOT on `AmendmentOperation`, NOT separate from effective on op. | Not used in legal-time ordering; `test_effective_date_is_not_inferred_from_publication_or_git`. |
| **Effective** | Yes | `LegalInstrument.effective_date`, `AmendmentOperation.effective_date`, `new_effective_date`, `ProvisionVersion.legal_interval`. | But **deferred commencement not honored** (H1); **retroactive** (H2); `effective_date` vs commencement conflated; `as_of_legal`. |
| **Recorded** | Partial | `TransactionInterval.recorded_at`, `LegalInstrument.recording_date`. | Operation has no `recorded_at`; replay stamps uniform `recorded_sys`; **C1/C2**. |
| **Repealed** | Yes | `ProvisionVersion.repealed/repeal_text`, `repeal_date`, `REPEAL_PROVISION/REPEAL_INSTRUMENT`, `RepealEvent`, `instruments_repealed`, `LegalInstrument.repealed/end_of_effect/repeal_date`, `repeal_history`. | Repealed version returned `EXACT`+`repealed`; no `REPEALED` uncertainty (M4); instrument versions dropped (M7); partial repeal (H7). |
| **Partial-amended** | Partial | `REPLACE_TEXT(old→new)`, `INSERT_TEXT`, `DELETE_TEXT`, `PARTIALLY_RECONSTRUCTED`, `UNRESOLVED_AMENDMENT`. | `REPEAL partial` doesn't reduce text (H7); no `PARTIALLY_AMENDED`. |
| **Replaced** | **No** | `REPLACE_TEXT` replaces *text*, not provision; `RENUMBER/MOVE` stable id. | No `REPLACED` status/`replaced_by`. |
| **Correction-published-later** | Partial | `CORRECT_PREVIOUS_AMENDMENT`, `corrects_operation_id`, `correction_relationship`, `Correction`, `correction_of_version_id`, `apply_corrections`, `apply_version_corrections`, `correction_chain`, `ConflictResolution`, `LegalInstrument`... `apply_version_corrections`. | **C2**: replay rewrites; no version-level correction; no per-op recorded time; not system-time filtered; no pre-correction retention; replay never sets `correction_of_version_id`. |

---

## Direct answers recap

- **What text of Article X on date D?** `provision_at`/`retrieve_provision_as_of`. Answerable for plain `REPLACE/INSERT/DELETE` on a correctly-maintained store; **not** with current `replay_amendments` output under `transaction_time` (C1); **not** reliably after renumbering (M6); **not** for transitional (M2)/partial-repeal (H7)/constitutional (M3)/deferred-commencement (H1)/retroactive-in-combination (H2); `UNKNOWN` date not passable via `TemporalQueryEngine` (M10); repealed not excluded (M4); `DatePrecision` not applied (H4); `Article X` numbering not tracked in version (M6).
- **Evidence support?** `evidence_ids`, `source_id`, `content_hash`, `Provenance`, `source_evidence`, `UNKNOWN_EVIDENCE`, `INSUFFICIENT_EVIDENCE`, no authority; `APPLIED`≠evidence-verified; unknown evidence id not invalid; **APPLIED-for-noop** (H8). 
- **What changed between two dates?** `HistoricalComparison`/`VersionComparison`; `text_changed`, `diff`; **no producing amendment**; no repealed/partial/replaced/corrected distinction; uncertainty/conflict partial. 
- **Which amendment produced change?** Only via `version_id`=`pid@opid`, `source_id`, `OperationApplication`, `applied_operation_ids`, `amendment_history`, `Correction`; no first-class link; tie→`version_id` string (H5); conflicted target uncertain. 
- **When system learned?** `recorded_at`/`known_at`; **unreliable from replay (C1)**. 
- **What was believed at prior transaction time?** `version_at(transaction_time=T)`/`at_system_time`/`apply_version_corrections` on a good store; **replay + corrections break it (C1/C2)**. 
- **Certain / conditional / unknown / conflicting?** `UncertaintyStatus`+`ConflictStatus`+`DateKnowledge`+`DatePrecision`; honest for `CONFLICTING`/`CONDITIONAL`/`UNKNOWN` *if marked*; **but** coarse precision→`EXACT` (H4); conflicting *dates* not auto-detected (H6); `UNKNOWN` not queryable via wrapper (M10); `APPLIED` noop (H8). 
- **Distinguish enacted/published/effective/recorded/repealed/partial-amended/replaced/correction-published-later?** See table. `repealed`, `partial_repeal`, `correction_of_version_id`, `Correction`, `instruments_repealed`, `recording_date`, `enactment/publication/effective/commencement`, `end_of_effect`... **`replaced` absent**; **deferred commencement not honored**; **correction-published-later not preserved**; **`AmendmentOperation` no recorded time**. 

## Recommended highest-priority fixes
1. **C1**: per-version distinct `recorded_at`, never `superseded_at <= recorded_at`, full `as_of_transaction`. 
2. **C2**: per-operation transaction time; filter corrections by system time; emit append-only version-level correction with `correction_of_version_id`; preserve pre-correction. 
3. **H1**: honor `DELAY_COMMENCEMENT`/`SET_EFFECTIVE_DATE` for legal-time; `new_effective_date` for `_close_and_append_version`; don't apply text before commencement; consistent commencement targets. 
4. **H2**: retroactive ordering + interval reconstruction. 
5. **H3**: no uncaught `ValueError`. 
6. **H4**: precision-aware `contains`/ordering + downgrade uncertainty. 
7. **H5**: winner not `version_id` string. 
8. **H6/H7/H8/H9** as listed. 

No repo files were created, modified, moved, or deleted by this review.
</subagent>