# C1_TRANSACTION_TIME_REGRESSION_TESTS.md
commit `4ff13d2ccc948448450f81f82decc9a0ea03ccc4`. SYNTHETIC_NOT_REAL_EGYPTIAN_LAW.

command: `cd temporal-engine && python3 -m compileall -q src tests && PYTHONPATH=src python3 -m unittest discover -s tests` rc=0; `Ran 352 OK`; `git diff --check` rc=0.

## tests (test_task003b_temporal_integrity.C1TransactionTime)
- `test_three_versions_middle_visible_at_all_txn`: 3 versions; no `recorded_at==superseded_at`; `provision_at(legal, txn=REC+1d)`→original/v1/v2 correct at legal2020/2021/2022; `EXACT`. 
- `test_known_at_equal_timestamps`: `[t,t+1µs)`.known_at(t)=True; `[t,t)`.known_at(t)=False. 
- `test_base_not_dropped`: base not dropped at `txn>=REC`. 
## existing C1-relevant
existing `test_rights_...`; temporal `version_at`/`apply_version_corrections`/snapshot/`SQLiteStorage` tests in suite (349→352). 
NOT independently re-verified; C1 snapshot/sqlite explicit added not all; `NOT_READY_BLOCKED`.
