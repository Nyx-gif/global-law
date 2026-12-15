PROJECT: Temporal Legal Intelligence Engine
AGENT: SubQ Savant (Research — classification evidence, STEP13 cutoff divergence)
STATUS: شغال
NEED: لا شيء من المالك؛ السؤال للخبير سيوضع كتعليق على PR #3 بعد تقريرك؛ المدير/الخبير يحكمان على التصنيف

# STEP13_CUTOFF_CLASSIFICATION_REPORT.md — replay/selector cutoff mismatch: cause classification

Research-only. No repository code or test was edited; every simulation ran in `/tmp/step13`
against a byte-copy of `temporal-engine/src` instrumented with trace-only logging (the
instrumented copy still passes the full suite: `Ran 625 tests ... OK`). The only repository
change is this file.

Instinct's binding rule (Telegram 07:43 PM / 08:27 PM): classify before fixing — different
inputs vs different code vs nondeterminism; evidence method is the same input on both paths
with an intermediate-state diff at each step, not a guess from the outcome; acceptance is
"same event list on both paths ⇒ same verdict".

## 0. Verdict in one paragraph

The documented replay-vs-selector cutoff mismatch is **class (i): different inputs**. Replay's
gate cutoff is *per operation* (`op.recorded_at`, else the replay fallback), while the
selector's gate cutoff is the *query's* `transaction_time`; the shared gate
(`commencement.py:120`) then filters events, operations and condition fulfillments against
that cutoff. When both paths are given the identical cutoff and the identical record lists,
their gate traces are byte-identical (36/36 door cases; 36/36 all-operations cases) and across
202 grid comparisons there is **no** case where the full gate input matches but the verdict
differs. Every one of the 41 measured verdict differences is accompanied by a measured input
difference. No nondeterminism was observed (9 processes across 3 `PYTHONHASHSEED` values × 3
repeats × input permutations → one canonical digest). Separate from that, four code-level
inconsistencies (plus one related uncapped-cutoff policy question) exist *inside* the paths
(not in the shared gate); they are named with lines and evidence in §3.2, and none of them is
the cause of the documented mismatch.

## 1. Exact known_at map per door

`K` is the cutoff passed to one call. Inside the gate the cut is
`ensure_utc(ev_recorded) > known_at` → skip (`commencement.py:183-188` for events,
`commencement.py:223-225` for operations), i.e. **recorded_at == K is included**. An event with
`recorded_at=None` is never cut; it contributes `UNKNOWN_COMMENCEMENT`
(`commencement.py:209-212`). Condition fulfillments are cut by their own `recorded_at`
against `known_at` (`commencement.py:102-117`).

| Door | Literal source of known_at | Lines | Value in a replay with explicit `recorded_at=K` |
|---|---|---|---|
| replay pre-pass (`detect_conflicts` → ordering) | `known_at=_replay_known_at`, then `_operation_known_at(op, known_at)` inside `operation_ordering_date` | `amendments.py:1814-1821`, `1813`, `496-499` | fallback `K`, but **per op**: `op.recorded_at` wins |
| replay application gate `_gate_for(op)` | `known_at = _operation_known_at(op, _replay_known_at)` | `amendments.py:1848-1855`, `1892` | per op: `op.recorded_at` if set, else `K` |
| replay `commencement_of` (`record_commencement`) | `known_at=recorded_sys if _recorded_sys_explicit else None` | `amendments.py:1806`, `1794-1810` | **one** value `K` for every record |
| replay corrections filter | `_operation_known_at(_corr_op, recorded_sys if _recorded_sys_explicit else None)` | `amendments.py:1772-1776` | per correction op |
| selector `_from_selection` | `known_at = ensure_system_time(transaction_time) if transaction_time is not None else None` | `query.py:220`, call `228-234` | **one** value `K` = query transaction_time |
| selector `version_at` internal call | same `t` passed in | `temporal.py:1199` (one normalisation, then one `t` for every cutoff check) | `K`, but operations/commencements default to `()` when reached through `provision_at` (`query.py:99`) |
| analytic `commencement_of` | caller-given `known_at` | `amendments.py:1064-1076`, `1110-1112` | caller's choice |

Fallback chain (`amendments.py:1612-1624`, `1813`): `recorded_sys` is the explicit
`recorded_at`/`transaction_time`, else `as_of_transaction`, else `REPLAY_EPOCH`; but
`_replay_known_at` is `recorded_sys` **only when the first was explicit**, else `None`
(open). `REPLAY_EPOCH` is therefore never a gate cutoff. `_operation_known_at`
(`amendments.py:368-380`) returns `op.recorded_at` when present and does **not** cap it by an
explicit replay cutoff.

Measured at one replay call (`recorded_at=2024-03-01`, operations recorded
2024-01-20/02-10/02-20/03-20/None), target `p1`:

```
_gate_for                 known_at=2024-01-20   _gate_for                 known_at=2024-02-20
_gate_for                 known_at=2024-03-20   _gate_for                 known_at=2024-03-01
operation_ordering_date   known_at=2024-02-10   (pre-pass, same per-op rule)
commencement_of           known_at=2024-03-01   (record_commencement, both targets)
selector gate             known_at=2024-03-01   (commencement_uncertainty)
version_at inner gate     known_at=2024-03-01   (n_ops=0, n_events=0 → vacuous)
```

One replay call thus uses **four different gate cutoffs** for four operations, while the
selector uses one. This is the whole mismatch: the same logical query does not supply the same
cutoff to both paths.

Event inclusion is exactly the cutoff comparison. With events recorded at
`ev_at_k1=02-01, ev_between=02-15, ev_at_k2=03-01, ev_after=04-01` (all others earlier or
None), the measured decisions are:

```
known_at 01-20: ev_at_k1..ev_after cut      known_at 02-10: ev_between..ev_after cut
known_at 02-20: ev_at_k2, ev_after cut      known_at 03-01: ev_after cut
known_at 03-20: ev_after cut
```

## 2. The single-input experiment

Design: a scenario catalogue covering the edge cases asked for — events recorded before, at
and after each candidate cutoff; `recorded_at=None` event; `unknown_date` event; conditioned
event with fulfillments recorded on both sides of the cutoffs; conflicting event and
conflicting conditioned event; an event of another target; commencement operations with
known/None/early/late recorded time; a text operation that triggers the gate.

Both paths run the *same literal records*:
- replay: `replay_amendments(base_versions=[v], operations=ops, commencements=events, fulfillments=fs, recorded_at=K)`.
- selector: `TemporalQueryEngine([v], ops, commencements=events, fulfillments=fs).retrieve_provision_as_of("p1", date(2024,1,1), transaction_time=K)`.
- operations are pre-sorted by `_operation_dedup_key` so replay's internal stable sort produces the same order the selector receives.
- the text operation's `recorded_at` is set to `K`, so `_gate_for`'s cutoff equals the selector's.

Each gate call is traced: per-event decision, `known_dates`/`bad_status` after each step,
`verified_ids`, final status/date/recorded. Two comparisons are made:
(a) door-level at matched cutoff (`_gate_for`/ordering call with `known_at=K` vs
`_from_selection`'s call), and (b) a full grid over all operations × a cutoff grid built from
every recorded timestamp, midpoints and ±1 day.

Results (measured):

| Experiment | Scope | Result |
|---|---|---|
| matched door, 6 scenarios × 6 cutoffs (None, 01-01, 02-01, 02-15, 03-01, 04-15) | text-op door at equal K | **36/36 identical** gate traces and verdicts |
| matched, every operation `recorded_at=K` | every gate call, both paths | **36/36 identical** |
| grid, 6 scenarios | 202 (op, K) comparisons | 126 event-list differences, 41 verdict differences, 13 bad-vs-clean, **0 full-input mismatches** |
| determinism | 3 scenarios × 3 cutoffs × 6 event permutations × 2 op orders × both paths, `PYTHONHASHSEED` 0/1/2 × 3 repeats | 9 processes → **1 canonical digest**, 22 distinct verdicts |

The "full gate input" is `(events_in, ops_in, verified_ids)`. The one caution for the
acceptance criterion: the event list alone is **not** the full input — a fulfillment recorded
between two cutoffs can verify a conditioned event while the event list is unchanged. In S3,
3 comparisons had the same event list but different verdicts, all explained by
`verified_ids` differing (`f_between` recorded 02-20: unknown at 02-15, known at 02-20); after
including `verified_ids` the count is zero.

Minimal flip scenarios (both directions, exact reproducer):

```
event ev_flip recorded 2024-02-10, unknown_date=True; op op_text recorded R; query K
R=2024-01-20, K=2024-03-01: replay gate known_at=01-20 → APPLIED
                           selector  known_at=03-01 → UNRESOLVED_AMENDMENT
R=2024-04-01, K=2024-02-01: replay gate known_at=04-01 → UNRESOLVED
                           selector  known_at=02-01 → EXACT
```

The second row is the direction worth a decision: the per-operation cutoff can be **later**
than the query cutoff, so replay may know an event the query says is not known yet.

## 3. Classification with evidence

### 3.1 Class (i) — different inputs: **confirmed, it is the cause**

- At equal inputs the paths agree without exception (§2). The gate is literally one function
  (`commencement.py:120`), called by both.
- The measured differences track the cutoff order: of 202 grid comparisons, 102 have the
  replay cutoff later than the query cutoff and 46 earlier (rest have a None side); the 41
  verdict differences and 13 bad-vs-clean differences all occur where the event/op/fulfillment
  input differs.
- Both failure directions are measured (flip scenarios above), so this is not merely "replay
  is conservative".

Smallest reproducer: `event("e", recorded_at=2024-02-10, unknown_date=True)`, one text op
recorded 2024-01-20, query at 2024-03-01. Replay applies, selector refuses EXACT.

### 3.2 Class (ii) — different code: **present, but not in the shared gate; four named divergences, and one related observation**

These are real code differences at *equal* known_at; none of them is what the STEP04 residual
called the cutoff mismatch, but they must be decided separately:

> **Line references re-checked at `cf90ba81` (2026-12-15).** The findings are unchanged; the
> `temporal.py` and `query.py` line numbers in items 1 and 2, and the `version_at` row in §2,
> were stale after the STEP13 and #12 changes and now point at the code as it stands:
> `_correction_gate_relevant` 749-788 → def at **783**, its call site 815-816 → **865**;
> `_legacy_operation_precedes` 716-739 → def at **740**, its call site 1341 → **1481**, and the
> engine-side downgrade block `query.py:211-218` → **222-230**; the `version_at` internal call
> 1347-1354 → **1199**. Definitions are cited by their `def` line rather than a range, because
> the range moves every time the docstring above it grows and the `def` line does not.

1. **Selector-only correction refusal.** `_correction_gate_relevant` (`temporal.py:783`)
   is consulted at `temporal.py:865`; replay has no counterpart. Measured with a
   correction of a DELAY operation recorded 01-15, `K=02-01`: gate calls identical, but
   replay applies (`APPLIED`, `KNOWN_COMMENCED`) while the selector returns
   `UNRESOLVED_AMENDMENT`. At `K=01-12` (correction not yet recorded) both are clean. This is
   deliberate conservatism, but it is a path difference independent of the cutoff.
2. **Selector-only legacy-operation downgrade.** `_legacy_operation_precedes`
   (`temporal.py:740`, used at `temporal.py:1481` and `query.py:222-230`) refuses EXACT for
   an operation with `recorded_at=None` whose known effective date may precede the version.
   Measured: selector `PARTIALLY_RECONSTRUCTED`; replay's gate has no such rule. The downgrade
   used to leave `reason` at `"ok"`, which was a presentation gap that read as a clean result;
   it now carries `PARTIALLY_RECONSTRUCTED` like the direct path, and
   `tests/test_task003b_temporal_integrity.py::test_case09c_reason_per_path_exact` pins it.
3. **`commencement_of` does not cut operations by `recorded_at`.** The gate cuts
   commencement operations (`commencement.py:223-225`), but the operation loop of
   `commencement_of` (`amendments.py:1172-1200`) ignores recorded time entirely. Measured at
   `K=02-01` with a DELAY operation recorded 03-20: gate → `(None, None)`; `commencement_of`
   → `KNOWN_COMMENCED 2024-07-01`. The same record gets two answers in one path.
4. **Cutoff split inside replay.** With only `as_of_transaction=T2` (no explicit
   `recorded_at`), `_recorded_sys_explicit` is False (`amendments.py:1618`), so
   `_replay_known_at=None` (`1813`): the pre-pass and `commencement_of` are open
   (`1819`, `1806`) while the application gate uses per-operation recorded time (`1849`).
   Measured trace: gate at 01-02 / 01-20 / 02-10, `commencement_of` at `None`.
5. Related, same family: `_operation_known_at` does not cap `op.recorded_at` by an explicit
   replay cutoff (`amendments.py:368-380`, `1849`), which produces the "replay knows more
   than the query" direction measured above. Whether the explicit `recorded_at` is meant as a
   *cap* or only a *fallback timestamp* is a design question, not settled by the code.

**The count, stated once:** items 1-4 are the four divergences of class (ii), each with its own
measured two-door difference. Item 5 is marked above as the same family and is not a fifth
divergence: it is the open design question about whether an explicit `recorded_at` caps or merely
falls back, which is why it is listed here rather than counted. §5 counts four accordingly.

### 3.3 Class (iii) — nondeterminism: **rejected**

Three `PYTHONHASHSEED` values (0, 1, 2), three repeats each, six event permutations and two
operation orders per case, over 3 scenarios × 3 cutoffs, on both paths: all nine processes
produced the same canonical verdict digest. The gate is order-independent by construction
(`max` over known dates, rank over bad statuses, `min` over provisional dates, sorted event
ids in `commencement_of`). No fluctuation was observed.

## 4. STEP10/12 impact

STEP10 wired storage into three doors: the engine fetches commencement events at the SQL cutoff
(`query.py:221-224` → `storage.py:74-91`, cutoff in SQL at `storage.py:649`), while replay does
one **open** fetch (`amendments.py:1790`) and lets the gate apply each operation's cutoff.
Condition fulfillments follow the same shape (`query.py:224`, `amendments.py:1791`,
`storage.py:94-106`, `storage.py:711`).

Measured, memory mode vs storage mode at the same known_at (5 cutoffs, both paths):

```
open fetch = 11 events; cutoff fetch = 8 at 02-01, 9 at 02-15, 10 at 03-01, 11 at 04-15
replay gate memory == storage:   5/5 identical
selector gate memory == storage: 5/5 identical
commencement_of memory == storage: 5/5 identical
```

This covers the exact question asked: an event recorded **between two cutoffs**
(`ev_between`, 02-15) is dropped by the SQL fetch at 02-01 and included at 02-15; a fulfillment
recorded between cutoffs (`f_between`, 02-20) likewise. The two filter mechanisms are
complementary and agree at the boundary (SQL `recorded_at <= K` inclusive ↔ gate
`recorded_at > K` skip), undated events are always fetched, and target scoping in SQL matches
the gate's own `target_id` filter. **Wiring introduced no new input difference between the
doors at equal known_at**; it moved the existing per-operation-vs-query cutoff split into the
fetch layer. The STEP10 oracle (19 scenarios, only 2 of which carry events per §4.5 of its
research report) already covered T1/T3 events against T2 cutoffs at the fetch-equivalence
level; the measurement above extends that to the replay-vs-selector pair.

## 5. Classification recommendation (no fix decided)

- **Dominant class: (i) different inputs.** The cutoff is not one input: replay supplies
  `_operation_known_at(op, fallback)` per operation, the selector supplies the query's
  `transaction_time`. What remains is a semantics decision, not a bug hunt.
- **Class (ii) exists** in the four named divergences of §3.2, each a separate decision.
- **Class (iii) does not exist** in the evidence.

Smallest option per class, with measured size:

1. (i) If the intent is "same query ⇒ same verdict": either cap the per-operation cutoff by
   the explicit replay cutoff (one predicate in `_operation_known_at`; today it changes 13
   bad-vs-clean comparisons in the grid, including the reverse-direction flip) or declare the
   two questions distinct (replay reconstructs stepwise; selector evaluates at T) and pin the
   parity that already holds at matched cutoffs. The zero-behaviour-change option is the
   second plus the acceptance test below.
2. (ii) One decision each: keep and test the selector's correction rule; align or document
   `commencement_of`'s operation filter; choose one cutoff policy for a replay call
   (pre-pass / gate / `commencement_of` currently can differ).
3. (iii) Nothing to fix.

Proposed acceptance tests (Instinct's criterion, made exact):

- **T1:** for any records and any cutoff, if `(events_in, ops_in, verified_ids)` are equal on
  both doors, the gate verdict is equal. Property over the 202-comparison grid: 0 violations
  today.
- **T2:** replay with every operation `recorded_at=K` vs selector at `transaction_time=K`
  yields identical gate traces (36/36 today).
- **T3:** boundary inclusion: an event recorded exactly at `K` is included; one microsecond
  later is excluded, in memory and in storage (SQL `<=` vs gate `>`).
- **T4:** whichever semantics is chosen, pin the two flip scenarios as fixtures so the
  direction "replay knows more than the query" cannot appear or disappear silently.

## 6. Reproduction

Repository suite (unchanged tree): `cd global-law/temporal-engine && PYTHONPATH=src python3 -m unittest discover -s tests` → `Ran 625 tests ... OK`.

Simulation (this session, `/tmp/step13`): `src` is a copy of the repository source with
trace-only logging added to `commencement_gate`; `harness.py` holds the scenarios,
the two path runners, the trace comparator and the six experiments. Because `/tmp` is
ephemeral, the essential recipe is: copy `src`, add a `GATE_TRACE` append after each event/op
decision and before each return in `commencement_gate` (no logic change), then run both paths
with the same records and cutoff:

```
PYTHONPATH=src python3 harness.py 1 2 2b 3 4 6 7
for seed in 0 1 2; do for rep in 1 2 3; do
  PYTHONHASHSEED=$seed PYTHONPATH=src python3 harness.py 5 > exp5_${seed}_${rep}.json; done; done
```

## 7. Evidence limits

- Synthetic records only; no production data, rights, DB or deployment was touched.
- The selector was exercised through `TemporalQueryEngine.retrieve_provision_as_of` and the
  direct `commencement_of` analytic door; the STEP10 direct `version_at(...)` selector door
  was covered only through the engine's internal call (whose context is empty when reached
  through `provision_at`).
- The correction-rule probe uses one hand-built correction shape; other correction shapes
  were not enumerated (STEP03/04 correction residuals remain their own scope).
- Nondeterminism was probed at verdict level with permutations and hash seeds, not with a
  fault-injection or thread/interleaving harness.
- The 625-test rerun is the repository tree before this report; the instrumented /tmp copy
  also passes the same 625.
