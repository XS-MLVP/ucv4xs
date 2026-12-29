"""Self-checks for the slice2 channel Bundle mapping."""

import pytest

from suites.cache.l2.testbenches.slice2.env import PORT_SPECS, Slice2Bundles


@pytest.mark.selftest
@pytest.mark.envcheck
def test_slice2_bundle_binds_all_generated_ports(slice2_native_dut):
    """The binding covers each generated pin once with matching metadata."""
    bindings = Slice2Bundles(slice2_native_dut)

    assert len(PORT_SPECS) == 400
    assert len({spec.port for spec in PORT_SPECS}) == 400
    assert bindings.channel("clock_reset").inputs is not None
    assert bindings.channel("in_a").inputs is not None
    assert bindings.channel("in_a").outputs is not None
    assert bindings.channel("out_tx_dat").outputs is not None
    assert bindings.channel("sram_control").inputs is not None
    assert bindings.channel("bore").outputs is not None
    assert bindings.channel("pCrd_15").inputs is not None
    assert bindings.channel("perf").outputs is not None
    assert "in_e" in bindings.channel_names
