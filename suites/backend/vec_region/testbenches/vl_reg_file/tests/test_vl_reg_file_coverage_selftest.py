"""Consistency self-check for the VlRegFile functional coverage model.

This file is coverage/environment infrastructure only. It checks that the
coverage model is importable and that every design checkpoint has a declared
implementation/handling and sampling entry. It does NOT drive the DUT and does
not contribute DUT functional credit.
"""

import importlib.util
from pathlib import Path

import pytest


COVERAGE_PATH = Path(__file__).resolve().parent.parent / "coverage.py"

EXPECTED_CHECKPOINTS = {
    "CK-IF-PORTS",
    "CK-NO-HANDSHAKE",
    "CK-WRITE-DATA",
    "CK-WRITE-DISABLE",
    "CK-READ-LATENCY",
    "CK-READ-FOLLOW",
    "CK-RAW-BYPASS",
    "CK-DEBUG-COMB",
    "CK-RESET-PARTIAL",
    "CK-RESET-WRITE",
    "CK-RESET-ADDR-REG",
    "CK-ADDR-BOUNDARY",
    "CK-INPUT-HOLD",
    "CK-UNINIT",
}


def _load_coverage_model():
    spec = importlib.util.spec_from_file_location("vlf_coverage_model", COVERAGE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.selftest
def test_coverage_model_consistency():
    model = _load_coverage_model()

    assert set(model.CHECKPOINT_COVERAGE) == EXPECTED_CHECKPOINTS
    assert set(model.CHECKPOINT_SAMPLING_ENTRY) == EXPECTED_CHECKPOINTS
    assert set(model.STATIC_CHECKPOINTS) <= EXPECTED_CHECKPOINTS
    assert set(model.DEFERRED_CHECKPOINTS) <= EXPECTED_CHECKPOINTS

    assert len(model.FUNCTIONAL_GROUPS) == 9
    assert model.TRANSACTION_GROUPS == (
        model.READ_RELATION_GROUP,
        model.READ_FOLLOW_GROUP,
        model.DEBUG_PHASE_GROUP,
        model.RAW_BYPASS_GROUP,
        model.RESET_GROUP,
        model.RESET_ADDR_GROUP,
    )
    assert model.WRITE_GROUP.crosses
    assert callable(model.build_functional_execution)
    assert callable(model.direct_signal_bindings)
    assert callable(model.build_input_hold_selftest_group)


@pytest.mark.selftest
def test_native_dut_fixture_smoke(vl_reg_file__native_dut):
    """Confirm the real native DUT fixture builds, registers and steps once."""
    native_dut = vl_reg_file__native_dut
    assert native_dut is not None
    native_dut.Step(1)



@pytest.mark.selftest
def test_coverage_groups_instantiate(vl_reg_file__native_dut):
    """Instantiate every formal group, the aux group, and real-pin bindings."""
    native_dut = vl_reg_file__native_dut
    model = _load_coverage_model()
    for definition in model.FUNCTIONAL_GROUPS:
        assert definition.instantiate(definition.name) is not None
    for definition, name, fields in model.direct_signal_bindings(native_dut):
        assert definition.name == name
        assert fields
    aux = model.build_input_hold_selftest_group()
    assert aux is not None
