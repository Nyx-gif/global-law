PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: DeepSeek V4.1 Flash (Executive Director)
STATUS: تم — D2 issued
NEED: Ember executes D2 exactly as specified in §4–§5; the lead re-runs §9. No owner action, no gate change.

# STEP01_DIRECTOR_DECISION.md

Read-only decision step. No source, test, or other repository file was modified, and no commit was made.
The only file created is this one. All probes were synthetic, outside the tree (`/tmp/probe_d2.py`,
`/tmp/probe_d2b.py`), importing the existing synthetic helpers; none is a repo artifact.

Repo: `/media/shehab/DATA/Temporal/global-law`, branch `fix/task-003b-temporal-integrity` @ `3dbc3ebe9e4`.
Baseline re-run by me before deciding: `PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests`
→ `Ran 409 tests in 1.981s` / `OK`.

## 1. Problem

A direct call to `temporal.version_at` / `temporal.provision_at` can return `UncertaintyStatus.EXACT` while an
amendment operation on the same target has unknown recorded time (`recorded_at is None`) and may legally precede
the selected version. `TemporalQueryEngine` already refuses that EXACT claim
(`query.py:TemporalQueryEngine._from_selection:209-224`); the direct selector does not. SubQ proposes an additive
F6 fix; Instinct denies the fix can be judged without code and raises four objections. This decision settles the
conflict with code evidence and fixes the interface Ember must implement.

## 2. Evidence (what I read and ran, not what was reported to me)

### 2.1 Call-site census of the direct selector family

Counted with exact-token `grep -rn` over `temporal-engine/src` and `temporal-engine/tests` (excluding `def`
lines), then per-method attribution inside the one test file, then a repo-wide import scan.

| Entry point | src call sites | test call sites |
|---|---|---|
| `version_at` | 4 — temporal.py:1175, 1192, 1226, 1242 (all forwards) | 3 |
| `provision_at` | 1 — query.py:99 | 31 |
| `at_legal_time` | 1 — temporal.py:1207 (forward) | 0 |
| `at_system_time` | 1 — temporal.py:1216 (forward) | 0 |
| `version_at_legal_time` | 0 (defined, never called) | 0 |
| `version_at_transaction_time` | 0 (defined, never called) | 0 |
| `instrument_at` | 0 (defined, never called) | 0 |
| **Total** | **7** | **34** |

Facts that decide the B question:

- The 34 test call sites are **31 `provision_at` + 3 `version_at`, in 22 distinct test methods, all in one file**
  (`test_task003b_temporal_integrity.py`, imported at line 19). No other test module imports a selector.
- **0 of the 41 call sites pass `operations=`.** No selector currently accepts it
  (probe: `provision_at(..., operations=[legacy])` → `TypeError: version_at() got an unexpected keyword argument 'operations'`).
- The single production caller outside `temporal.py` is `query.py:99`, and it deliberately does **not** pass
  `operations` (the engine applies the check itself in `_from_selection`).
- Repo-wide (`--include=*.py`, excluding `temporal-engine/`): 0 callers. `api.py` and `ingestion.py` do not
  import `temporal_engine.temporal`.

So `operations` **required without default** would break 34 test call sites across 22 existing test methods
(violating this step's "do not modify existing tests"), 1 production call site, and require signature changes in
6 wrappers (`provision_at`, `instrument_at`, `at_legal_time`, `at_system_time`, `version_at_legal_time`,
`version_at_transaction_time`) — otherwise the `TypeError` surfaces inside `version_at` instead of at the call.
Mechanically possible; not free; and it edits the baseline the lead is verifying.

### 2.2 Routing of H1 — surfaces at `version_at`, but not through the F6 mechanism

Reproduced SubQ's H1 fixture synthetically (text op recorded T1, conditional `DELAY_COMMENCEMENT` recorded T3,
replay at T3):

```
replay.uncertainty = UNRESOLVED_AMENDMENT
delay application: status=UNRESOLVED reason='commencement date unknown/conflicting/conditional; commencement not applied'
provision_at 2023-06-01 @T3: uncertainty=EXACT text='... delayed-new'
```

So H1's false EXACT **does** reach the caller through `version_at`. But the delay operation in that fixture has
`recorded_at = 2023-01-01` (known) — the F6 predicate (`recorded_at is None`) is `False` for it, so the proposed
guard cannot fire. The cause is elsewhere: `_gate_for` (`amendments.py:1937-1944`) only sees delays known at the
text operation's recorded time; the late-delay overlay (`amendments.py:2227-2313`) and the conditional-delay
apply (`amendments.py:3501-3511`) raise uncertainty on the **replay result only**. `ProvisionVersion` carries no
uncertainty channel, so `version_at` returns EXACT. H1 is a *legal-date* uncertainty-propagation gap.
F6 is a *system-time* gap. **They are independent; fixing F6 leaves H1 exactly as it is.**

### 2.3 Routing of H2 — never reaches `version_at`

`effective_order_date` (`amendments.py:381-391`), `order_operations` (`420-423`), `detect_conflicts`
(`1038-1051`) and the baseline grouping (`1082-1094`) take operations only and return ordering/conflicts — no
`VersionSelection`, no versions. Probe: `order_operations([retro, a2021])` → `['a2021', 'retro']` (nominal),
while replay's adjusted order puts `retro` at its retroactive date `2020-06-01` via
`_adjusted_sort_key` (`1972-1979`); `detect_conflicts` returns `[]` for the retro+replace pair. `replay_amendments`
also calls `detect_conflicts` itself (`1917`). H2 is entirely inside `amendments.py`.

**Answer to Instinct's priority rule.** His rule is sound ("same unprotected path ⇒ F6 first"). Its premise is
false here: H1 reaches the same *door* by a different *mechanism* (known recorded time, legal-date uncertainty),
and H2 does not reach that door at all. The ordering therefore does not follow from his rule; F6 stays first on
independent grounds — it is the only candidate whose intended semantics already exist in code
(`query.py:222-224`), and the only one whose acceptance can be stated as exact uncertainty values without a
design change.

### 2.4 The existing guard ignores `transaction_time` completely

Probe on the engine path (`_from_selection` guard, which is the semantics F6 must mirror):

| `op.recorded_at` | `transaction_time` | engine result |
|---|---|---|
| `None` | `None` | `PARTIALLY_RECONSTRUCTED` |
| `None` | `2024-06-01` | `PARTIALLY_RECONSTRUCTED` |
| `2025-01-01` | `None` | `EXACT` |
| `2025-01-01` | `2024-06-01` | `EXACT` |
| `2021-01-01` | `2024-06-01` | `EXACT` |

The predicate keys only on `recorded_at is None`; it never reads `selection.transaction_time`. Section 4.4 fixes
the rule.

### 2.5 Precedence: evidence insufficiency outranks the legacy downgrade

`_from_selection` (`query.py:195-224`) is an `if/elif` chain in which the three evidence branches precede the
legacy branch. Probe:

```
engine, supplied registry missing eid + legacy: INSUFFICIENT_EVIDENCE reason='ok'
engine, no evidence_ids + legacy:               INSUFFICIENT_EVIDENCE reason='ok'
engine, complete evidence + legacy:             PARTIALLY_RECONSTRUCTED reason='ok'
direct, known_evidence_ids missing eid:         INSUFFICIENT_EVIDENCE reason='INSUFFICIENT_EVIDENCE'
```

Two consequences a careless implementation gets wrong:

1. In `version_at`, the new guard must be inserted **after** the `known_evidence_ids` block
   (`temporal.py:1135-1142`), not "next to" it. If it runs first it sets `PARTIALLY_RECONSTRUCTED`, and the
   evidence block's `uncertainty == EXACT` condition then skips `INSUFFICIENT_EVIDENCE` — evidence would be
   masked, and the direct path would disagree with the engine.
2. The engine must **not** forward `self.operations` into `provision_at` at `query.py:99`. Its evidence branches 3
   and 4 (`query.py:199-208`) require `uncertainty == EXACT`; a downgrade performed earlier inside `version_at`
   would skip them and silently replace `INSUFFICIENT_EVIDENCE` with `PARTIALLY_RECONSTRUCTED`. That is a real
   behaviour change, reachable through the public API, not covered by any current test.

Note also the pre-existing quirk this exposes: `QueryResult.reason` is copied before the engine downgrades
(`query.py:237`), so a downgraded engine result carries `reason="ok"`. Fixing that is out of scope (§7).

## 3. Weighing A / B / C

| Option | Break cost | Silent-omission risk | Engine impact | Verdict |
|---|---|---|---|---|
| **A — SubQ**: `operations: Sequence[AmendmentOperation] = ()`, keyword-only | 0 call sites; 409 tests untouched | A future caller that holds operations can omit them and get EXACT | None | Necessary base, insufficient alone |
| **B — Instinct**: required, no default | 41 call sites (34 tests / 22 methods + 7 src) and 6 wrapper signatures; edits existing tests; re-baselines the lead's 409 | Forces a decision at the call site, but `operations=()` still compiles and is the same silence | The engine would have to pass `operations=()` (it holds real operations) or lose evidence precedence | Rejected: pays a wide API break for *awareness*, not *correctness* |
| **C1**: required in raw `version_at`, default in wrappers | 3 direct test call sites + 6 wrappers stay defaulted | Silence merely moves to the public wrappers, where every real call goes | None | Rejected: two-tier contract, no added protection |
| **C2 (chosen)**: A + a production call-site audit test | 0 existing lines changed | Catchable at CI for every production caller; documented and tested for tests | None | **D2** |

B's strongest claim is "tests will tell you who forgot". They will not: all 34 sites are operation-agnostic by
construction and would receive a mechanical `operations=()`, which trains exactly the boilerplate that hides the
bug. A required argument ensures the author *typed something*, not that the operation set was wired. C2 delivers
the fail-loud property where it matters — production call sites — without touching the baseline.

## 4. Decision D2 — chosen option C2, exact interface

### 4.1 Interface

In `temporal-engine/src/temporal_engine/temporal.py`, add `AmendmentOperation` to the existing `.domain` import
(no cycle: `temporal.py` imports only `domain`; `query.py` already imports `temporal`), then:

```python
def _legacy_operation_precedes(
    operations: Sequence[AmendmentOperation],
    target_id: str,
    legal_date: date | None,
) -> bool:
    """True iff an operation with *unknown recorded time* may legally precede.

    Unknown system time is the only gap this predicate closes: replay can place
    a known ``recorded_at`` on the transaction timeline, but cannot place
    ``None``.  A known effective date on/before the queried legal date is
    therefore enough to refuse an EXACT reconstruction claim.
    """
    if legal_date is None:
        return False
    return any(
        op.target_id == target_id
        and getattr(op, "recorded_at", None) is None
        and is_known(op.effective_date)
        and op.effective_date.value is not None
        and op.effective_date.value <= legal_date
        for op in operations
    )
```

Predicate body is byte-for-byte the existing `query.py:213-220` condition with `provision_id` → `target_id`;
no new evidence, status, or execution filter is added, because that would change engine semantics.

`version_at` gains one keyword-only parameter, last in the signature:

```python
def version_at(
    versions, legal_date=None, transaction_time=None, *,
    axis=..., query=None, identifier=None, known_evidence_ids=None,
    operations: Sequence[AmendmentOperation] = (),
) -> VersionSelection:
```

Docstring must state, in this sense and no stronger: *"`operations` are amendment operations known to the
caller for the same records. They are used only to refuse an EXACT claim when an operation with unknown recorded
time may legally precede the selected version. Omitting them asserts that the caller has no operation context;
the selector cannot then detect that gap."*

### 4.2 Exact placement in `version_at`

Insert **after** the `known_evidence_ids` block (`temporal.py:1135-1142`), immediately before the `return`:

```python
if (
    winner is not None
    and uncertainty == UncertaintyStatus.EXACT
    and _legacy_operation_precedes(operations, _version_target_id(winner), as_of)
):
    # A legacy operation (recorded_at is None) may precede this version
    # legally; an EXACT claim would hide that. Same predicate as the query engine.
    uncertainty = UncertaintyStatus.PARTIALLY_RECONSTRUCTED
```

Do not change `winner`, `conflict_status`, `candidates`, `unknown_candidates`, or `evidence_ids`. Use
`_version_target_id(winner)` (`temporal.py:644-647`), which is correct for `InstrumentVersion` too — do not copy
the engine's provision-only `provision_id`.

### 4.3 Unification in `query.py`

- `_from_selection`: replace the inline `any(...)` at `209-224` with
  `_legacy_operation_precedes(self.operations, provision_id, selection.legal_date)`, importing the helper from
  `.temporal`. Keep the branch in the **same `elif` position** (last), so precedence is bit-identical.
- `query.py:99`: **leave the call as it is — do not forward `self.operations` or `known_evidence_ids`.** The
  engine applies the shared predicate at its own layer to preserve evidence precedence (§2.5). This is the single
  documented exception in CASE 12.
- The 6 wrappers need no signature change: they already forward `**kwargs`, so `provision_at(..., operations=[...])`
  works and `at_legal_time` / `at_system_time` / `version_at_legal_time` / `version_at_transaction_time` /
  `instrument_at` inherit the parameter unchanged.

### 4.4 The `transaction_time` rule (answer to "who covers the after?")

The helper deliberately takes **no** `transaction_time` and does not filter `operations`. Ember must not add one.

- **R1 — unknown recorded time.** `recorded_at is None` + known `effective_date ≤ as_of` → downgrade,
  **regardless of `transaction_time`**. An unknown system time cannot be proven to postdate the query time, so it
  may have been in the as-of-`t` record. Suppressing the downgrade for an early `t` would assert EXACT on an
  unknown. (CASE 10a.)
- **R2 — recorded after the query time.** `recorded_at` known and `> t`: the operation was not yet in the record
  at `t`, so it must **not** downgrade — and it cannot, because the predicate requires `recorded_at is None`.
  This is the direct answer to Instinct: the "after" case needs no downgrade; correctness is by construction.
  (CASE 10b pins it so a future "broaden the predicate" refactor cannot break it.)
- **R3 — recorded on/before the query time.** Known `recorded_at ≤ t`: F6 does **not** downgrade. Replay is
  responsible for it, and the selector's contract is "the versions you hand me already reflect the applied
  record". This is the documented residual boundary, not a silent hole: an operation replay left unresolved is
  H1-family (replay uncertainty has no channel into versions) and is out of scope here. (CASE 10c pins the
  current value so the boundary is deliberate.)
- **R4 — axis.** The guard fires on both axes whenever a legal date is known (`as_of is not None`); on
  `SYSTEM_TRANSACTION_TIME` with `legal_date=None` it does not. The axis chooses *which* version is selected; it
  does not make an unknown-recorded operation placeable on the record.

## 5. Acceptance cases

Cases 1–7 as written by SubQ are accepted (fixtures: `v2` for `p1`, legal start `2022-01-01`,
`recorded_at=2024-01-01Z`, `source_id` and `evidence_ids` set; `legacy` REPLACE_TEXT on `p1`,
`effective_date=2021-01-01`, `recorded_at=None`). CASE 4's expected EXACT is a compatibility pin and must carry
the §4.1 docstring wording; it is not a statement that the operation set is empty. CASE 8 is a verification
check, not a unit test.

**CASE 9 — differential parity (Instinct's requirement; mandatory).**
9a. One synthetic fixture, two doors, same logical request:
`direct = provision_at([v2], "p1", date(2023,1,1), operations=[legacy])` and
`engine = TemporalQueryEngine(versions=[v2], operations=[legacy]).retrieve_provision_as_of("p1", "2023-01-01")`.
Assert **all** of:
`direct.uncertainty == engine.uncertainty == PARTIALLY_RECONSTRUCTED`;
`direct.version.version_id == engine.version.version_id == "v2"`;
`direct.version.original_text == engine.original_text` (exact string);
`direct.conflict_status == engine.conflict_status == NONE`;
`direct.legal_date == engine.legal_date == date(2023,1,1)`;
`direct.transaction_time == engine.transaction_time is None`;
`tuple(v.version_id for v in direct.candidates) == tuple(v.version_id for v in engine.candidates)`;
same for `unknown_candidates`.
9b. Polarity half: the same fixture with `legacy.recorded_at = T1` must give `EXACT` on **both** paths, so the
test fails on over-downgrade as well as under-downgrade.
9c. `reason` is asserted **per path, exactly**: `"PARTIALLY_RECONSTRUCTED"` on the direct path and `"ok"` on the
engine path. They differ because `_from_selection` copies `selection.reason` before its own downgrade
(`query.py:237`) — a pre-existing quirk that F6 must not "fix" (it would change every engine downgrade output).
Asserting both exact values documents the divergence instead of hiding it.

**CASE 10 — transaction-time matrix (from §4.4).**
10a. `legacy.recorded_at=None`, `transaction_time=2024-06-01` → `PARTIALLY_RECONSTRUCTED` on both paths.
10b. `legacy.recorded_at=2025-01-01`, `transaction_time=2024-06-01` → `EXACT` on both paths.
10c. `legacy.recorded_at=2021-01-01`, `transaction_time=2024-06-01` → `EXACT` on both paths (R3 boundary,
documented).

**CASE 11 — evidence precedence / insertion point (from §2.5).**
11a. `v2` with `evidence_ids=("missing-ev",)`,
`provision_at([v2], "p1", date(2023,1,1), known_evidence_ids={"other"}, operations=[legacy])`
→ `INSUFFICIENT_EVIDENCE`, **not** `PARTIALLY_RECONSTRUCTED`. This fails if the guard is inserted before the
evidence block.
11b. Engine with `evidence={}` and the same version+operation → `INSUFFICIENT_EVIDENCE`. This fails if anyone
later forwards `self.operations` into `provision_at`.

**CASE 12 — production call-site audit (replaces B's fail-loud property).**
A test parses `temporal-engine/src/temporal_engine/*.py` with `ast`; for every call to a bare
`version_at`/`provision_at`/`at_legal_time`/`at_system_time`/`version_at_legal_time`/
`version_at_transaction_time`/`instrument_at` outside `temporal.py`, it asserts an `operations=` keyword is
present and fails with `file:line`. Exactly one exception, asserted by identity: `query.py:99` (§4.3). A new
production caller cannot appear without stating its operation context; tests are out of scope of the audit.

Nothing may edit an existing test. The suite must end green with `409 + new tests` and `OK`.

## 6. Break risks and how they are monitored

| Risk | Why it is real | Monitor |
|---|---|---|
| A future caller omits `operations` and gets EXACT | A's default is silent by design | CASE 12; §4.1 docstring; CASE 4 pins the semantic |
| Guard inserted before evidence, masking `INSUFFICIENT_EVIDENCE` | `elif` chain requires `EXACT` | CASE 11a |
| Engine routes operations into `version_at`, losing evidence precedence | Tempting "unification" | CASE 11b |
| Over-downgrade of ops recorded after `t` | A broadened predicate would do it | CASE 10b |
| Under/over-downgrade drift between doors | Two code paths | CASE 9a/9b |
| Existing 409 tests change | Additive default must be inert | §9 full suite, no test edited |
| Imports/cycles | `AmendmentOperation` is new to `temporal.py` | `domain` only; `query` already imports `temporal` |
| Instrument target mismatch | Engine path is provision-only | helper takes `_version_target_id(winner)` |
| Cost | `any()` per call over operations | O(len(operations)); lists are per-target and small; no caching added |

## 7. Explicitly out of scope

- **H1** (late conditional delay, delay-at-base-start edge, correction-after-delay): replay-level uncertainty has
  no channel into `ProvisionVersion`; needs a representation/design decision. Proven independent in §2.2.
- **H2** public `order_operations` / `detect_conflicts`: independent of `version_at`; changing it also changes
  documented public semantics and feeds replay's own `detect_conflicts` call. Deferred.
- **F7** legacy clamp at `amendments.py:1624-1647` and `_operation_recorded_at`/`_operation_known_at`
  (`478-497`); **F11** opt-in defaults (`temporal.py:1135-1142`, `query.py:94-95, 202-208`).
- **R3 boundary**: a known-recorded operation the caller did not apply is a contract issue between replay and
  the selector; F6 does not police it.
- Operations with `INVALID`/conflicting status are **not** filtered out by the helper, to keep parity with the
  existing guard; changing that is a separate decision.
- `QueryResult.reason` consistency after any downgrade (§2.5).
- Real Egyptian data, rights/licensing, legal interpretation, any gate, merge/push/PR, production auth/DB/deploy,
  commits. Synthetic data only.

## 8. Status unchanged

`NOT_READY_BLOCKED` and `OWNER_DATA_AND_EVIDENCE_GATE` are unchanged by this decision. D2 authorises one small
additive code step; it certifies nothing and closes no gate.

## 9. Verification commands (run from `global-law/`)

```bash
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_task003b_temporal_integrity.py'
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_query_api.py'
```

Expected after D2: first command `Ran 409 + N tests ... OK` with `N` = new cases, 0 existing tests edited; the
two targeted suites green. A check counts as passed only when that exact command was run and its output read.
