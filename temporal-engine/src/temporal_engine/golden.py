"""Synthetic Golden Temporal Dataset loader. No real Egyptian legal data."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Sequence

SYNTHETIC_LABEL = "SYNTHETIC_NOT_REAL_EGYPTIAN_LAW"
GOLDEN_DATASET_PATH = Path(__file__).resolve().parents[2] / "golden_synthetic_dataset.json"


@dataclass(frozen=True)
class GoldenCase:
    case_id: str
    scenario: str
    synthetic_label: str
    input_legal_events: Sequence[Mapping[str, object]]
    expected_legal_state: str
    expected_bitemporal_state: str
    expected_uncertainty: str
    expected_provenance: str
    expected_failure_behavior: str
    legal_valid_time_scenario: bool
    system_transaction_time_scenario: bool


def load_golden_dataset(path: Path = GOLDEN_DATASET_PATH) -> tuple[GoldenCase, ...]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    cases: list[GoldenCase] = []
    for item in raw["cases"]:
        if item["synthetic_label"] != SYNTHETIC_LABEL:
            raise ValueError("golden case must be synthetic, not real Egyptian law")
        cases.append(GoldenCase(**item))
    return tuple(cases)


def golden_dataset_json_schema() -> dict[str, object]:
    return {
        "type": "object",
        "required": ["synthetic_label", "cases"],
        "properties": {
            "synthetic_label": {"const": SYNTHETIC_LABEL},
            "cases": {"type": "array", "items": {"type": "object", "required": ["case_id", "scenario", "synthetic_label", "input_legal_events", "expected_legal_state", "expected_bitemporal_state", "expected_uncertainty", "expected_provenance", "expected_failure_behavior", "legal_valid_time_scenario", "system_transaction_time_scenario"]}},
        },
    }
