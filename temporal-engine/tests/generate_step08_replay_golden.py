"""STEP08 golden fixture generator (run by hand; never imported by any test).

Regenerates ``tests/fixtures/step08_replay_golden.json`` from the current
code.  The fixture is the source of truth: the golden test only reads it,
never regenerates it, so any change here is a reviewable diff.

Run from ``temporal-engine`` as::

    PYTHONPATH=src python3 tests/generate_step08_replay_golden.py
"""
from __future__ import annotations

import json
from pathlib import Path

from step08_scenarios import project, scenarios

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "step08_replay_golden.json"


def build():
    return {name: project(scenario) for name, scenario in scenarios().items()}


def main():
    fixture = build()
    FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE.write_text(json.dumps(fixture, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {FIXTURE} ({FIXTURE.stat().st_size} bytes, {len(fixture)} scenarios)")


if __name__ == "__main__":
    main()
