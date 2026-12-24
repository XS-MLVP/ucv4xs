"""Structural self-check for the IssuePipeVstd functional coverage model.

This verifies that the declarative groups in ``coverage.py`` import, instantiate
and bind to the real native DUT without runtime errors, and that the checkpoint
traceability tables cover the accepted ``C-*`` checkpoints. It performs no
sampling/comparison and claims no functional coverage pass.
"""

import importlib.util
import pathlib

import pytest
from toffee import CoverGroup

COVERAGE_PATH = pathlib.Path(__file__).resolve().parents[1] / "coverage.py"


def _load_coverage_model():
    spec = importlib.util.spec_from_file_location("issuepipe_coverage_model", COVERAGE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.selftest
def test_coverage_model_groups_bind(pipe_vstd__native_dut):
    native_dut = pipe_vstd__native_dut
    model = _load_coverage_model()
    groups = model.instantiate_groups(native_dut)

    definitions = {definition.name: definition for definition in model.ALL_GROUPS}
    assert set(groups) == set(definitions)
    assert groups  # non-empty

    for name, group in groups.items():
        assert isinstance(group, CoverGroup)
        assert name in model.GROUP_REQUIREMENTS
        assert name in model.GROUP_CHECKPOINTS
        assert name in model.GROUP_SCENARIOS

    # Every cover point name maps to a bound native signal.
    for name, definition in definitions.items():
        point_names = {point.name for point in definition.points}
        assert point_names == set(model.GROUP_SIGNALS[name])

    selfcheck = model.build_selfcheck_group(native_dut)
    assert isinstance(selfcheck, CoverGroup)


@pytest.mark.selftest
def test_coverage_checkpoints_traceable():
    model = _load_coverage_model()
    covered = set()
    for checkpoints in model.GROUP_CHECKPOINTS.values():
        covered.update(checkpoints)
    expected = {
        "C-ACCEPT",
        "C-PIPE",
        "C-FAIL",
        "C-FLUSH",
        "C-VPREAD",
        "C-BYPASS",
        "C-WAKEUP",
        "C-RESP",
        "C-EX0",
        "C-VSTD",
        "C-VSTD-SEL",
        "C-RESET",
    }
    assert expected <= covered
