"""Static self-check for the Rob Bundle port map.

Verifies that every declared channel binds a real exported port with the
expected direction and width, that ownership is unique, and that the negative
controls (duplicate claim, missing port, wrong direction, wrong width) fail at
the declared boundary.  This is infrastructure evidence, not DUT functional
credit.
"""

import pytest
from toffee import Bundle, Field

from suites.backend.ctrl.testbenches.rob.env.bundle import (
    ChannelSpec,
    DirectionMismatchError,
    INPUT,
    MissingPortError,
    OUTPUT,
    OwnershipConflictError,
    PortOwnership,
    build_channels,
    validate_bundle_model,
)


@pytest.mark.selftest
def test_bundle_maps_real_ports(rob__dut):
    dut = rob__dut
    report = validate_bundle_model(dut)
    assert report["port_count"] > 0
    assert len(report["owners"]) == report["port_count"]

    for name, channel in report["channels"].items():
        assert channel["direction"] in {INPUT, OUTPUT}
        assert channel["ports"], name
        for port in channel["ports"]:
            assert port in {"clock", "reset"} or port.startswith(("in_", "out_")), (name, port)
            assert report["owners"][port] == channel["owner"], (name, port)

    enq = report["channels"]["enq_req_0"]
    assert "in_enq_req_0_valid" in enq["ports"]
    assert enq["widths"]["in_enq_req_0_bits_robIdx_value"] == 8
    assert enq["widths"]["in_enq_req_0_bits_ftqPtr_value"] == 6
    assert enq["widths"]["in_enq_req_0_bits_ftqOffset"] == 5

    accept = report["channels"]["enq_accept"]
    assert accept["direction"] == OUTPUT
    assert set(accept["ports"]) == {
        "in_enq_canAccept",
        "in_enq_canAcceptForDispatch",
        "in_enq_isEmpty",
    }

    commits = report["channels"]["commits"]
    assert commits["direction"] == OUTPUT
    assert commits["widths"]["out_commits_robIdx_0_value"] == 8
    assert commits["widths"]["out_commits_info_0_ftqIdx_value"] == 6

    exception = report["channels"]["exception"]
    assert exception["widths"]["out_exception_bits_gpaddr"] == 64
    assert exception["widths"]["out_exception_bits_trigger"] == 4

    assert "out_lsq_mmioBusy" not in report["channels"]["lsq"]["ports"]
    assert report["owners"]["out_lsq_mmioBusy"] == "misc_driver"


@pytest.mark.selftest
def test_ownership_conflict_fails(rob__dut):
    dut = rob__dut
    ownership = PortOwnership()
    channels = build_channels(dut, ownership=ownership, names=["enq_accept"])
    with pytest.raises(OwnershipConflictError):
        ownership.claim("second_owner", channels["enq_accept"].ports)


@pytest.mark.selftest
def test_missing_port_fails(rob__dut):
    dut = rob__dut
    spec = ChannelSpec("bad", "bad", INPUT, explicit=("io_not_a_real_port",))
    with pytest.raises(MissingPortError):
        spec.ports(dut)


@pytest.mark.selftest
def test_direction_mismatch_fails(rob__dut):
    dut = rob__dut
    from suites.backend.ctrl.testbenches.rob.env.bundle import _build_channel

    spec = ChannelSpec("bad_dir", "bad_dir", INPUT, explicit=("in_enq_canAccept",))
    with pytest.raises(DirectionMismatchError):
        _build_channel(dut, spec, PortOwnership())


@pytest.mark.selftest
def test_width_mismatch_fails(rob__dut):
    dut = rob__dut
    with pytest.raises(ValueError):
        Bundle.bind(dut, {"bad": Field("in_enq_req_0_valid", 8)}, path="rob.bad")


@pytest.mark.selftest
def test_unknown_bundle_source_fails(rob__dut):
    dut = rob__dut
    with pytest.raises((AttributeError, KeyError, ValueError)):
        Bundle.bind(dut, {"missing": Field("io_not_a_real_port")}, path="rob.missing")
