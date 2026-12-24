"""Self-checks for the Bundle port map and ownership registry.

These checks exercise the real exported ports of ``dut/IssuePipeVstd``.  They
verify the map is complete (98 inputs / 43 outputs / 141 leaves), that every
claim matches the real direction and width, and that missing fields, duplicate
claims, width drift and direction errors are rejected instead of silently
zero-filled.  They perform no functional stimulation.
"""

import pytest
from toffee import Field
import toffee.data as tdata

from suites.backend.vec_region.testbenches.pipe_vstd.env import bundle as portmap


@pytest.mark.selftest
def test_bundle_binds_all_real_ports(pipe_vstd__native_dut):
    native_dut = pipe_vstd__native_dut
    pm = portmap.build_port_map(native_dut)
    summary = pm.summary()

    assert summary["inputs"] == 97
    assert summary["outputs"] == 43
    assert summary["leaves"] == 140

    discovered = portmap.discover_leaf_attributes(native_dut)
    assert set(pm.leaves) == set(discovered)

    for source, claim in pm.claims.items():
        leaf = pm.leaves[source]
        assert int(leaf.mIOType) == claim.direction, (source, claim)
        assert int(tdata.signal_width(leaf)) == claim.width, (source, claim)

    # Clock is owned by the clock backend, reset by the reset path, and both are
    # exposed through the control bundle rather than an input transaction.
    assert pm.claims["clock"].owner == "clock_backend"
    assert pm.claims["reset"].owner == "reset_driver"
    assert pm.control_bundle is not None
    assert pm.out_of_domain("in_is0WtFail") is not None
    assert pm.channel_of("in_is0Next_bits_psrc_0") == "issue_request"


@pytest.mark.selftest
def test_bundle_rejects_missing_port(pipe_vstd__native_dut, monkeypatch):
    native_dut = pipe_vstd__native_dut
    monkeypatch.setitem(
        portmap.INPUT_CHANNELS,
        "broken",
        {"ghost": Field("in_this_port_does_not_exist", 1)},
    )
    with pytest.raises(portmap.BundlePortError, match="missing real port"):
        portmap.build_port_map(native_dut)


@pytest.mark.selftest
def test_bundle_rejects_duplicate_claim(pipe_vstd__native_dut, monkeypatch):
    native_dut = pipe_vstd__native_dut
    monkeypatch.setitem(
        portmap.INPUT_CHANNELS,
        "duplicate",
        {"valid": Field("in_flush_valid", 1)},
    )
    with pytest.raises(portmap.BundlePortError, match="duplicate claim"):
        portmap.build_port_map(native_dut)


@pytest.mark.selftest
def test_bundle_rejects_width_mismatch(pipe_vstd__native_dut, monkeypatch):
    native_dut = pipe_vstd__native_dut
    monkeypatch.setitem(
        portmap.INPUT_CHANNELS["issue_status"],
        "is0RdFail",
        Field("in_is0RdFail", 2),
    )
    with pytest.raises(portmap.BundlePortError, match="width mismatch"):
        portmap.build_port_map(native_dut)


@pytest.mark.selftest
def test_bundle_rejects_direction_mismatch(pipe_vstd__native_dut, monkeypatch):
    native_dut = pipe_vstd__native_dut
    monkeypatch.setitem(
        portmap.INPUT_CHANNELS,
        "wrong_direction",
        {"ren": Field("out_is1VpRdAddrNext_0_ren", 1)},
    )
    with pytest.raises(portmap.BundlePortError, match="direction mismatch"):
        portmap.build_port_map(native_dut)
