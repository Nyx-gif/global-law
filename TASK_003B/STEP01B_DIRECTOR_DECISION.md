PROJECT: Temporal Legal Intelligence Engine (global-law / temporal-engine)
AGENT: DeepSeek V4.1 Flash (Executive Director)
STATUS: تم — D2b issued
NEED: Ember implements D2b-1 and D2b-2 exactly as specified in §4–§5; the lead re-runs §9. F6 closes only after both land green. No owner action, no gate change, no existing test edited.

# STEP01B_DIRECTOR_DECISION.md

Read-only decision. No source, test, or existing repository file was modified; no commit. The only file
created is this one. All probes were synthetic, outside the tree (`/tmp/d2b/probe.py`), importing the
installed package by `PYTHONPATH`; none is a repo artifact, no real data.

Baseline I re-ran before deciding (current tree, unmodified):
`PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests` → `Ran 425 tests` / `OK`;
targeted `…test_task003b_temporal_integrity.F6DirectVersionAtLegacyDowngrade` → `Ran 16 tests` / `OK`.

## 1. The two questions and the rulings

| Ref | Question | Ruling |
|---|---|---|
| D2b-1 | `operations=None` semantics | **`ValueError`, not coercion to `()`.** Validated at the boundary: `version_at` + `TemporalQueryEngine.__init__`. |
| D2b-2 | CASE 12 alias scope | **In:** import aliasing, module-attribute calls, literal `getattr`. **Out:** assignment/dataflow aliases and non-literal indirection, stated as residual. |
| D2b-3 | Instinct's ordering | **Confirmed:** hardening first, then **H1** — not H2. |

## 2. Problem

1. `operations` is documented as "the operations the caller knows" (temporal.py:908-914) with default `()`.
   `None` is not a handled value: it reaches `for op in operations` and raises
   `TypeError: 'NoneType' object is not iterable`. The state is *unhandled*, not *decided* (Instinct, ICM-F6-001).
2. The `optional`-instead-of-`required` choice in D2 §3 rests entirely on CASE 12's fail-loud claim
   ("a new production caller cannot appear without stating its operation context"). That claim is false for
   import aliases (D-02): the audit checks a keyword *was written*, and an aliased call is invisible to it.

## 3. Evidence (positions I read; probe outputs are mine)

| Fact | Where / how |
|---|---|
| Helper iterates `operations` with no `None` guard | `temporal.py:651-672`, loop at `:665` |
| Signature default is `()` and is keyword-only, last | `temporal.py:891` |
| Evidence block handles absence via `is not None` | `temporal.py:1166-1173`; legacy guard follows it at `:1175-1182` (precedence preserved) |
| Engine never sees the helper first: it snapshots tuple at construction | `query.py:93` `self.operations = tuple(operations)` |
| The engine *does* distinguish absent from empty elsewhere | `query.py:94` `self._evidence_supplied = evidence is not None` |
| Argument validation in this codebase is `ValueError` with a message | `domain.py:571-584` (`AmendmentOperation.__post_init__`) |
| CASE 12 currently matches only `Name` / `Attribute` | `tests/…integrity.py:1026-1031`; keyword-only presence check `:1034`; single exemption `query.py:99` at `:1038` |
| Only non-`temporal.py` selector call in `src` | `query.py:99` (`api.py:188` is a method *name*, not a selector call) |
| `getattr` sites in `src` | 10, none passing a selector name or a temporal-module alias → D2b-2's `getattr` rule adds 0 false positives today |

My probe (`/tmp/d2b/probe.py`, synthetic `v2` + `legacy`, same fixtures as CASE 4/9):

```
direct list                 : OK -> PARTIALLY_RECONSTRUCTED
direct None                 : TypeError: 'NoneType' object is not iterable @ temporal.py:665
raw version_at None         : TypeError … @ temporal.py:665
direct ()                   : OK -> EXACT
engine __init__ None        : TypeError … @ query.py:93 in __init__
engine call None            : TypeError … @ query.py:93 in __init__
known_evidence_ids=None+ops : OK -> PARTIALLY_RECONSTRUCTED   (no crash)
```

Two consequences that decide §4.2: the engine crashes **before** the helper is reached, so a guard inside
`_legacy_operation_precedes` cannot cover the engine path; and the helper is only reached after
`winner is not None and uncertainty == EXACT` (`temporal.py:1175-1179`), so a guard there is conditional and late.

## 4. D2b-1 — `operations=None` raises `ValueError`

### 4.1 Ruling and reasons

`operations=None` is a rejected argument, not a synonym for `()`. Ordered by weight:

1. **The audit cannot see it.** `operations=maybe_none` satisfies CASE 12's keyword-presence check while carrying
   no context — the one evasion CASE 12 leaves open *after* D2b-2. Coercion turns that into a silent `EXACT`;
   a raise turns it into a one-time integration fix at the caller who must touch the line anyway. This is
   Instinct's own argument applied one level down: the shortcut is only acceptable if the guarantee holds.
2. **Coercion invents an assertion.** `()` means "the caller asserts it has no operation context" (docstring
   `:911-914`). `None` asserts nothing. Converting it to `()` makes the selector state a legal-evidence claim
   the caller never made — against this module's stated doctrine that unknown is never silently upgraded
   (module docstring, `temporal.py:1-26`).
3. **This codebase already refuses to conflate absent with empty.** `_evidence_supplied = evidence is not None`
   (`query.py:94`) exists for exactly this reason; `evidence or {}` would erase the distinction. `operations`
   is the same shape of input, on the assertion side.
4. **Consistency with the established validation style.** Argument violations in this codebase are
   `ValueError` with an actionable message (`domain.py:571-584`), not `TypeError` from whatever line happens to
   dereference the value. The current crash is an accident of iteration order, not a contract.
5. **The neighbouring pattern does not transfer.** `known_evidence_ids=None` = "do not verify" is a *weakening
   of verification*, safe to be silent; `operations=None` feeds a *claim strength* (`EXACT`), where silence is
   the failure mode F6 exists to remove. The asymmetry is deliberate and must be documented as such (§4.3).

Cost accepted: a caller converting a nullable external field now gets a hard error instead of a degraded answer.
No degraded answer exists under coercion — `()` yields `EXACT`, not a downgrade — so the alternative costs the
invariant and buys nothing.

### 4.2 Exact interface and placement

Add to `temporal.py` next to the helper (private, pure, no I/O):

```python
def _require_operations(operations: object) -> None:
    """Reject ``None``: it is not a synonym for "no operation context"."""
    if operations is None:
        raise ValueError(
            "operations must be a Sequence[AmendmentOperation]; got None. "
            "Pass operations=() to assert that the caller has no operation context."
        )
```

- `version_at`: call `_require_operations(operations)` **immediately after the `query is not None` block**
  (`temporal.py:917-920`), before `seq = list(versions)`. This covers the raw call, the direct path, and all six
  wrappers (`provision_at`, `instrument_at`, `at_legal_time`, `at_system_time`, `version_at_legal_time`,
  `version_at_transaction_time`) because each forwards `**kwargs` into `version_at` (`temporal.py:1215-1288`).
  Validating at the top makes the contract independent of whether a winner or an `EXACT` claim exists —
  `provision_at([], "p1", d, operations=None)` must raise too.
- `TemporalQueryEngine.__init__` (`query.py:91-95`): call `_require_operations(operations)` **before**
  `self.operations = tuple(operations)`, importing it on the existing line `query.py:24` next to
  `_legacy_operation_precedes`. Without this line the engine still raises `TypeError` at `query.py:93` (probe).
  No cycle: `query.py` already imports from `.temporal`.
- `_legacy_operation_precedes` (`temporal.py:651-672`) **keeps no `None` branch**. Its contract stays
  `Sequence[AmendmentOperation]`; the docstring gains one sentence: *"`operations` must not be `None`; the
  boundary validates it (`_require_operations`)."* Keeping validation out of the predicate is what makes it
  reachable on every call rather than only on `EXACT` selections.
- Docstring of `version_at` (`:908-914`) gains, in this sense and no stronger: *"Unlike `known_evidence_ids`,
  `None` is rejected: omission is already an assertion (`()`), and `None` would assert on the caller's behalf."*

No signature change, no default change, no wrapper change.

### 4.3 Rejected alternatives

- **Coerce `None` → `()`** (`operations or ()`, suggested as optional in D-01): silent `EXACT` for exactly the
  caller CASE 12 cannot catch. Rejected on §4.1-1/2.
- **Coerce `None` → force `PARTIALLY_RECONSTRUCTED`** (third state "unknown context"): most honest semantics,
  but needs a tri-state channel through `version_at` into a boolean predicate marker — new API surface for a
  case with no caller. Rejected as out of proportion; note it as the option to revisit *if* a real nullable
  caller appears.
- **New `InvalidOperationContextError(ValueError)`**: no precedent here — this codebase validates arguments with
  plain `ValueError` (`domain.py:571-584`). Rejected: `ValueError` is the domain convention.
- **Also type-check `Sequence` / reject `str`** (ICM-F6-002): stays out (§7); it already fails loud, and the
  formatting-only fix would widen the diff without touching the F6 invariant.

## 5. D2b-2 — CASE 12 audit v2, exact scope

### 5.1 In scope (must be detected)

| # | Pattern | Why |
|---|---|---|
| 1 | Bare `Name` call (`version_at(...)`) | already covered; keep |
| 2 | `Attribute` call whose attr is a selector (`t.version_at(...)`, `temporal.version_at(...)`) | **already covered today** (`func.attr`, `:1028-1029`) and must be *kept and pinned by a test* — it currently has none, so a rewrite could silently drop it |
| 3 | Import aliasing: `from .temporal import version_at as _va` → `_va(...)`; same for every selector, both relative and absolute module forms | the QA-planted evasion (D-02); the plausible refactor, not obfuscation |
| 4 | Module-alias `getattr`: `import temporal_engine.temporal as t` → `getattr(t, "version_at")(...)`; second arg a literal string in the selector set | QA-reported evasion; precise (see 5.3), zero current false positives |

Selector set is unchanged: `version_at`, `provision_at`, `at_legal_time`, `at_system_time`,
`version_at_legal_time`, `version_at_transaction_time`, `instrument_at`.

### 5.2 Out of scope (declare, do not attempt)

| Pattern | Why it stays out |
|---|---|
| Assignment alias `f = version_at; f(...)` | needs dataflow/binding resolution; no occurrence; statically undecidable in Python in general. Fail-open only for deliberate obfuscation. |
| Container/`partial`/`eval`/`importlib` indirection | same class; no occurrence. Residual, named here so it is a decision, not an oversight. |
| Non-literal `getattr(t, name)` | undecidable statically. |
| `**kwargs` forwarding and calls *inside* `temporal.py` | excluded by design: the six wrappers forward `**kwargs`; the raw `version_at` is the single chokepoint. Unchanged from D2. |
| Tests | unchanged: 34 operation-agnostic call sites; the audit is a production-caller guard. |
| `retrieve_*` engine methods | not selectors; the engine applies the shared predicate (`query.py:209-216`, D2 §4.3). |

Alias maps are per module and only resolve *this* package's temporal module (5.3). A local re-binding that
shadows an alias (`_va = other`) can produce a false positive — accepted, it fails loud and the fix is a rename.
The residual is bounded and stated; it is **not** closed by making the parameter required (D2 §3 stands: that
pays 41 call sites for typing, not for wiring).

### 5.3 Module resolution table (implement exactly)

| Import form | Binds | Action |
|---|---|---|
| `from .temporal import <sel> [as a]` (`level=1`, `module="temporal"`) | `a` or `<sel>` | selector alias |
| `from temporal_engine.temporal import <sel> [as a]` | `a` or `<sel>` | selector alias |
| `import temporal_engine.temporal [as t]` | `t` or `temporal_engine` | module alias (for rule 4) |
| `from temporal_engine import temporal [as t]` / `from . import temporal` | `t` / `temporal` | module alias (for rule 4) |
| `from temporal import <sel>` (`level=0`, `module="temporal"`) | — | **not** ours: ignore (a different top-level module) |
| `from .temporal import *` | selectors under own names | no special case: rule 1 already catches them; star-import cannot create an alias |

### 5.4 The one documented exception, kept

`query.py:99` remains the single exemption, asserted by identity (`path.name == "query.py"` **and**
`node.lineno == 99` **and** callee `provision_at`) — D2 §4.3, engine applies the predicate at its own layer.
Add an acceptance case asserting the audit finds **exactly one** exempted call on the real tree, so a second
exemption cannot appear without a failing test. The line-number pin is deliberate: moving that call makes the
audit fail loudly and forces the author to re-affirm §4.3 (ICM-F6-005). A function-name anchor was considered and
rejected here only because it needs parent-stack tracking for no added guarantee.

### 5.5 Structure (makes the new cases testable without planting files in `src`)

In `tests/test_task003b_temporal_integrity.py`, extract the current inline walk into module-level pure helpers
(stdlib only, no new imports beyond `ast`, no src change):

```python
def _selector_call_failures(filename: str, source: str) -> list[str]   # ast.parse + rules 1-4 + 5.4 exception
def _audit_selector_calls(src_root: Path) -> list[str]                 # glob("*.py"), skip temporal.py
```

`test_case12_…` keeps its body as `self.assertEqual(_audit_selector_calls(src_root), [])`; the new cases call
`_selector_call_failures("query_alias.py", SYNTHETIC_SRC)`. The audit stays test-only; no production module gains
auditing code. Failure strings keep the `file:line: call to <name> without operations=` shape for rules 1-3;
rule 4 reports `getattr(t, "version_at")` instead of a bare name.

### 5.6 Acceptance cases (additive; no existing test edited)

- **A12-1 alias caught** — source `from temporal_engine.temporal import version_at as _va` + `_va([], None)`
  → exactly one failure mentioning that line; same for the relative form `from .temporal import provision_at as _p`.
- **A12-2 attribute caught** — `import temporal_engine.temporal as t` + `t.version_at([], None)` → one failure
  (pins behaviour that exists today).
- **A12-3 getattr caught** — `t` aliased module + `getattr(t, "instrument_at")([], "i", None)` → one failure.
- **A12-4 no false positive on import alone** — `from .temporal import version_at as _va` with no call, and a
  module importing `MIN_TRANSACTION_TIME`/`is_known` (as `amendments.py:78-85` does) → `[]`.
- **A12-5 alias *with* `operations=` is clean** — `_va([], None, operations=[])` → `[]` (keyword presence is the
  contract; do not require the value).
- **A12-6 exactly one exemption** — over the real `src_root`, the exempted-call count is `1` and it is
  `query.py:99` / `provision_at`.
- **A12-7 real tree green** — `_audit_selector_calls(real_src_root) == []`.
- **D-01 family (4 cases)** — `provision_at([], "p1", date(2023,1,1), operations=None)`, `version_at([], None,
  operations=None)`, `at_legal_time([], None, operations=None)`, `instrument_at([], "i", None, operations=None)`
  each raise `ValueError` with `"None"` and `"operations=()"` in the message; the engine construction
  `TemporalQueryEngine(versions=[], operations=None)` raises the same; `operations=()` and `operations=[]` still
  return normally (CASE 4 semantics untouched); `operations=None` raises **before** any selection work
  (empty `versions` + unknown date must still raise, not return).
- **Non-regression** — all 16 existing `F6DirectVersionAtLegacyDowngrade` cases pass unchanged; no test line edited.

## 6. Ordering (D2b-3): Instinct is right — hardening, then H1

Confirmed. Grounds, all from D2 §2.2–§2.3 and unchanged by this decision: H1 reaches the *same public door*
(`version_at`) through a different mechanism (known `recorded_at`, legal-date uncertainty from a late/conditional
delay) and is therefore the only remaining candidate that can produce a false `EXACT` through the selector the F6
work touched; H2's functions (`order_operations`, `detect_conflicts`) return ordering/conflicts and never build a
`VersionSelection`. So after F6 hardening, H1 is the highest-value next unit and H2 is deferred.

Two constraints on H1, so it does not become a grab-bag: it is a **design** step first — the gap is that
`ProvisionVersion` carries no uncertainty channel (`D2 §2.2`, `amendments.py:2227-2313`, `3501-3511`) — its
acceptance criteria must be written before any code, and it must not absorb the R3 boundary (`D2 §7`), which
stays a replay/selector contract issue.

## 7. Out of scope

- Coercion of `operations=None`, the tri-state "unknown context" option, and `InvalidOperationContextError` (§4.3).
- ICM-F6-002 (malformed operation elements), ICM-F6-003 (system axis + unknown legal date, `R4`), ICM-F6-004
  (omission default) — all documented boundaries of D2; unchanged.
- Dataflow-level audit hardening (§5.2), `QueryResult.reason` divergence (`D2 §2.5`), F7, F11, R3.
- H1/H2 implementation (ordering only, §6). Real Egyptian data, rights/licensing, legal interpretation, gates,
  commits, push/PR, production auth/DB/deploy. Synthetic data only, no test edited.

## 8. Status unchanged

`NOT_READY_BLOCKED` and `OWNER_DATA_AND_EVIDENCE_GATE` are unchanged. D2b authorises one small hardening step;
it certifies nothing, closes no gate, and does not close F6 by itself — closure is the lead's re-run after §9.

## 9. Verification (run from `global-law/`)

```bash
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_task003b_temporal_integrity.py'
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests -p 'test_query_api.py'
```

Expected: first command `Ran 425 + N tests … OK` with `N` = new cases, `0` existing tests edited, both targeted
suites green. A check counts as passed only when that exact command was run and its output read.

## 10. Closure addendum — residual register (Instinct approval condition, appended by lead)

Instinct approved F6 closure (Telegram, after D2b implementation at 439 tests) on the condition that the residuals below be written in this record itself, not only in chat. This addendum restates §5.2 as an explicit register; it changes no ruling above.

CASE 12 audit v2 does **not** detect, by deliberate decision (§5.2):
- assignment aliases (`f = version_at; f(...)`) — needs dataflow/binding resolution;
- container / `functools.partial` / `eval` / `importlib` indirection;
- non-literal `getattr(module, name)` where `name` is not a string literal in the selector set;
- calls forwarding through `**kwargs` and calls inside `temporal.py` (the wrappers forward to the single `version_at` chokepoint by design);
- any selector call in tests (unchanged: the audit guards production callers only).

Any future reader seeing "CASE 12 AST audit" must read this register as its boundary. Next agreed step after F6 closure: H1 — design first, acceptance criteria before code; the uncertainty channel must distinguish "no version exists" from "a version exists but is uncertain" (the latter is what produces false `EXACT`).
