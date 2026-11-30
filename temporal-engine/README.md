# Temporal Legal Intelligence Engine

Standalone independent Python package. No real legal data, no production database, no external dependencies, no integration with other projects. Synthetic fixtures are labeled `SYNTHETIC_NOT_REAL_EGYPTIAN_LAW`. See `../TASK_003/` for implementation documentation.

## Local verification

```sh
PYTHONPATH=temporal-engine/src python3 -m unittest discover -s temporal-engine/tests
```

Run from repository root. No network or secrets required.
