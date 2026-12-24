"""Static self-check for the Rob coverage model.

This verifies checkpoint/scenario traceability, capture policy and the declared
port-binding inventory without instantiating or running the DUT. It is a
selftest, not DUT functional credit.
"""

import importlib.util
from pathlib import Path

import pytest


def _load_coverage_model():
    path = Path(__file__).resolve().parents[1] / "coverage.py"
    spec = importlib.util.spec_from_file_location("rob_coverage_model", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.selftest
def test_coverage_model_traceability():
    model = _load_coverage_model()
    assert model.validate_coverage_model()
    assert model.SELFCHECK.capture is False
    assert all(item.capture is True for item in model.FORMAL_ITEMS)
    assert all(
        source.startswith(("in_", "out_")) or source in {"clock", "reset"}
        for item in model.FORMAL_ITEMS
        for source in item.point_sources.values()
    )
    assert model.ENQ_ACCEPT.definition.crosses
    assert model.COMMIT.definition.crosses
    plan = model.sampling_plan()
    assert set(plan) == {item.instance for item in model.FORMAL_ITEMS + model.SELFCHECK_ITEMS}
    for item in model.FORMAL_ITEMS:
        assert model.coverage_for_checkpoint(item.checkpoints[0]).instance == item.instance
        assert plan[item.instance]["fields"] == dict(item.point_sources)
        assert plan[item.instance]["trigger"] == "RisingEdge(clock)"
