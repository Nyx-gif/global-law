from __future__ import annotations

import unittest

from temporal_engine.golden import SYNTHETIC_LABEL, golden_dataset_json_schema, load_golden_dataset

REQUIRED = {
    "Unchanged provision",
    "Single amendment",
    "Multiple amendments",
    "Partial text replacement",
    "Text insertion",
    "Text deletion",
    "Full repeal",
    "Partial repeal",
    "Delayed commencement",
    "Retroactive effect",
    "Transitional provision",
    "Unknown effective date",
    "Conflicting sources",
    "Corrected historical record",
    "Renumbered provision",
    "Moved provision",
    "Multiple provisions affected by one amendment",
    "Amendment to already amended provision",
    "Conflicting legal event dates",
    "Incomplete historical baseline",
}


class GoldenDatasetTests(unittest.TestCase):
    def test_20_synthetic_cases_and_required_fields(self) -> None:
        cases = load_golden_dataset()
        self.assertGreaterEqual(len(cases), 20)
        self.assertTrue(REQUIRED.issubset({c.scenario for c in cases}))
        for case in cases:
            self.assertEqual(case.synthetic_label, SYNTHETIC_LABEL)
            self.assertTrue(case.input_legal_events)
            self.assertTrue(case.expected_legal_state)
            self.assertTrue(case.expected_bitemporal_state)
            self.assertTrue(case.expected_uncertainty)
            self.assertTrue(case.expected_provenance)
            self.assertTrue(case.expected_failure_behavior)
            self.assertTrue(case.legal_valid_time_scenario)
        self.assertTrue(any(c.system_transaction_time_scenario for c in cases))

    def test_schema(self) -> None:
        schema = golden_dataset_json_schema()
        self.assertEqual(schema["properties"]["synthetic_label"]["const"], SYNTHETIC_LABEL)  # type: ignore[index]


if __name__ == "__main__":
    unittest.main()
