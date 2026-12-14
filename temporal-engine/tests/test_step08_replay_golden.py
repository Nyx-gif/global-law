"""STEP08 replay golden test (STEP08-D9 §3.2).

The recorded fixture ``tests/fixtures/step08_replay_golden.json`` is the
source of truth and the behaviour oracle for the pure move of the
``apply_corrections`` closure: this test loads it read-only and never
regenerates it.  Regeneration is a deliberate, reviewable act via
``tests/generate_step08_replay_golden.py``.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from step08_scenarios import project, scenarios

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "step08_replay_golden.json"


class Step08ReplayGolden(unittest.TestCase):
    def test_replay_projection_matches_golden(self) -> None:
        expected = json.loads(FIXTURE.read_text(encoding="utf-8"))
        all_scenarios = scenarios()
        self.assertEqual(set(expected), set(all_scenarios))
        for name, scenario in all_scenarios.items():
            with self.subTest(scenario=name):
                self.assertEqual(project(scenario), expected[name])


if __name__ == "__main__":
    unittest.main()
