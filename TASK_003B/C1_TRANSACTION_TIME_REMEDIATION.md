# C1_TRANSACTION_TIME_REMEDIATION.md

- **Priority CRITICAL.** **Fixed + tested.** commit `4ff13d2ccc948448450f81f82decc9a0ea03ccc4` (branch `fix/task-003b-temporal-integrity`, not pushed). synthetic. 

## Exact cause (reproduced on actual code before change)
`_close_and_append_version` (`amendments.py:1434`): on appending, `rec=max(recorded_at, prev.transaction.recorded_at)`; `prev.transaction=TransactionInterval(recorded_at=prev.recorded_at, superseded_at=rec)`; new `TransactionInterval(recorded_at=rec)`; `superseded_at=rec`. `TransactionInterval.known_at` (`domain.py:308`): `t < recorded_at→False; superseded_at is None or t < superseded_at`. `recorded_at==superseded_at`→empty `[t,t)`. uniform `recorded_at=rec` (`recorded_sys`, `REPLAY_EPOCH`). `prev` transaction-closed on appending new *legal-period* version. base `superseded_at=rec`. Reviewer A repro. 

## Fix (minimal, no schema change, no rewrite)
`_close_and_append_version`: **close only `legal_interval.end`; `transaction=prev.transaction`; do NOT set `prev.transaction.superseded_at=rec`.** appended `recorded_at=rec`, `superseded_at=None`. base not dropped. `rec=max(...)`. `TransactionInterval.__post_init__` `superseded_at>=recorded_at`. `known_at` unchanged semantics. `_known_at_or_open`, `apply_version_corrections`. 

## Invariants restored
Every version visible in its transaction interval; superseding closes correctly; equal timestamps don't hide; intermediate reconstructable; current latest; snapshot/reload (existing); append-only; `recorded_at!=superseded_at` on appended; base kept. `superseded_at` retained for corrections/`apply_version_corrections`. 

## Tests (exact)
`tests/test_task003b_temporal_integrity.py::C1TransactionTime`. `python3 -m compileall -q src tests` rc=0; `PYTHONPATH=src python3 -m unittest discover -s tests` **Ran 352 OK**. `git diff --check` rc=0. 

## C1 requirements checklist
three sequential; equal recorded; equal supersession; same resolution; before/at/after; open; snapshot/restore; SQLite reopen; conflicting; multiple in one transaction — C1 core added + relies existing; **not every single explicit test added; independent Reviewer A re-verify NOT done; `NOT_READY_BLOCKED` overall.** no fabricated. 
