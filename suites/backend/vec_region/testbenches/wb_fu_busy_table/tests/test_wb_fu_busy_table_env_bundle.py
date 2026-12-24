"""Bundle contract self-check on the real native DUT.

These are environment self-checks, not DUT functional scenarios.  They prove the
bundle binds exactly the eight contracted ports and that missing / wrong-width /
wrong-direction / aliased / double-claimed ports fail at the contract boundary
instead of silently zero-filling.
"""

import types

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_xspcomm as _ucv_load_xspcomm
xsp = _ucv_load_xspcomm('wb_fu_busy_table')
from suites.backend.vec_region.testbenches.wb_fu_busy_table.env.bundle import (
    INPUT,
    INPUT_PORTS,
    OUTPUT,
    OUTPUT_PORTS,
    PORT_SPEC,
    PortClaimError,
    PortContractError,
    PortOwnership,
    WbFuBusyTableBundle,
    validate_port_contract,
)


def _fake_root(native_dut, **overrides):
    data = {name: getattr(native_dut, name) for name in PORT_SPEC}
    data.update(overrides)
    return types.SimpleNamespace(**data)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_binds_exactly_eight_real_ports(wb_fu_busy_table__native_dut):
    native_dut = wb_fu_busy_table__native_dut
    bundle = WbFuBusyTableBundle.bind_dut(native_dut)

    assert tuple(bundle.keys()) == tuple(PORT_SPEC)
    assert len(bundle) == 8
    assert set(bundle.input_pins()) == set(INPUT_PORTS)
    assert set(bundle.output_pins()) == set(OUTPUT_PORTS)
    for name, (width, direction) in PORT_SPEC.items():
        assert bundle.width(name) == width
        assert bundle.direction(name) == direction

    assert bundle.out_fuBusyTable_3.value == 0
    assert bundle.out_fuBusyTable_4.value == 0
    snap = bundle.sample()
    assert "out_fuBusyTable_3" in dict(snap.items())


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_missing_port(wb_fu_busy_table__native_dut):
    native_dut = wb_fu_busy_table__native_dut
    pins = {name: getattr(native_dut, name) for name in PORT_SPEC if name != "reset"}
    root = types.SimpleNamespace(**pins)
    with pytest.raises(PortContractError, match="missing DUT port"):
        validate_port_contract(root)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_wrong_width(wb_fu_busy_table__native_dut):
    native_dut = wb_fu_busy_table__native_dut
    wrong = xsp.XData(5, xsp.XData.In)
    root = _fake_root(native_dut, in_fromIssueQueue_3_bits=wrong)
    with pytest.raises(PortContractError, match="width"):
        validate_port_contract(root)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_wrong_direction(wb_fu_busy_table__native_dut):
    native_dut = wb_fu_busy_table__native_dut
    wrong = xsp.XData(0, xsp.XData.Out)
    root = _fake_root(native_dut, in_fromIssueQueue_3_valid=wrong)
    with pytest.raises(PortContractError, match="direction"):
        validate_port_contract(root)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_bundle_rejects_aliased_pins(wb_fu_busy_table__native_dut):
    native_dut = wb_fu_busy_table__native_dut
    root = _fake_root(native_dut, in_fromIssueQueue_3_valid=native_dut.clock)
    with pytest.raises(PortContractError, match="same physical pin"):
        validate_port_contract(root)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_ownership_rejects_double_claim():
    owners = PortOwnership()
    owners.claim("clock", "driver")
    with pytest.raises(PortClaimError, match="already claimed"):
        owners.claim("clock", "monitor")
    with pytest.raises(PortClaimError, match="unknown port"):
        owners.claim("not_a_port", "driver")
    with pytest.raises(PortClaimError, match="direction"):
        owners.claim("out_fuBusyTable_3", "driver", direction=INPUT)
    assert owners.owner("clock") == "driver"
    owners.release("clock", owner="driver")
    assert "clock" in owners.unclaimed()
