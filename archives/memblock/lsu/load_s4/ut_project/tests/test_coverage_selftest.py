"""Coverage model self-check (auxiliary, not DUT functional credit)."""

import importlib.util
from pathlib import Path

import pytest


def _load_coverage_module():
    path = Path(__file__).resolve().parents[1] / "coverage.py"
    spec = importlib.util.spec_from_file_location("loadunits4_coverage_model", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.selftest
def test_coverage_model_mapping_consistency():
    """Check checkpoint/group/field bookkeeping without claiming DUT PASS."""
    coverage = _load_coverage_module()
    summary = coverage.validate_coverage_model()
    assert summary["payload_fields"] == 43
    assert summary["exported_ports"] == 44
    assert summary["formal_groups"] == 4
    assert summary["checkpoints"] == 6
    assert coverage.COVERAGE_GOAL_PERCENT == 100
    assert set(coverage.CHECKPOINT_COVERAGE_MAP) == {
        "CP-VALID",
        "CP-PAYLOAD",
        "CP-PAYLOAD-VALID0",
        "CP-LEGAL",
        "CP-HANDSHAKE",
        "CP-OBS-BOUNDARY",
    }
    assert len(coverage.PAYLOAD_FIELDS) == 43
    assert len(coverage.EXPORTED_PORTS) == 44
    assert len(coverage.FORMAL_GROUPS) == 4
    assert set(coverage.PAYLOAD_CLASSES) == {
        "all_zero",
        "all_one",
        "walking_one",
        "walking_zero",
        "distinct_swap",
        "samecycle_a_b_a",
        "port_pressure",
    }
    from env.bundle import PAYLOAD_FIELDS

    widths = {field.name: field.width for field in PAYLOAD_FIELDS}
    zero = {name: 0 for name in widths}
    ones = {name: (1 << width) - 1 for name, width in widths.items()}
    assert coverage.classify_payload(zero, widths) == "all_zero"
    assert coverage.classify_payload(ones, widths) == "all_one"
    walking_one = dict(zero)
    walking_one["vaddr"] = 1
    assert coverage.classify_payload(walking_one, widths) == "walking_one"
    walking_zero = dict(ones)
    walking_zero["vaddr"] ^= 1
    assert coverage.classify_payload(walking_zero, widths) == "walking_zero"
    mixed = dict(zero)
    mixed["vaddr"] = 3
    mixed["paddr"] = 5
    assert coverage.classify_payload(mixed, widths) == "port_pressure"
