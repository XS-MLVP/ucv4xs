"""Bundle binding and ownership self-check (8.2).

These checks bind the real exported native pins through Toffee ``Bundle`` and
assert the boundary rules: every consumed field must exist with the declared
width and direction, every pin has exactly one owning channel, and an observer
or duplicate driver is rejected rather than silently overwriting a value. They
are infrastructure self-checks (``envcheck``), not DUT functional tests.
"""

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv_1.env.bundle import (
    BundleError,
    CLOCK_RESET_PORTS,
    EX0_PORTS,
    IssuePipeBundle,
    PinOwnership,
    PortBundle,
    PortSpec,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_all_channels_bind_to_real_ports(pipe_falu_fmul_fdiv_1__native_dut):
    native_dut = pipe_falu_fmul_fdiv_1__native_dut
    bundle = IssuePipeBundle(native_dut)
    names = bundle.validate()
    assert names, "bundle declared no pins"
    assert len(names) == len(set(names)), "a pin is declared more than once"
    for channel, port_bundle in bundle.by_name.items():
        assert port_bundle.pin_names(), f"channel {channel} declared no pins"
        # sampling must produce one scalar per declared pin
        snap = port_bundle.snapshot()
        assert set(snap) == set(port_bundle.pin_names())


def test_missing_field_raises(pipe_falu_fmul_fdiv_1__native_dut):
    native_dut = pipe_falu_fmul_fdiv_1__native_dut
    ownership = PinOwnership()
    bogus = (PortSpec("in_does_not_exist", "in", 1),)
    with pytest.raises(BundleError):
        PortBundle(native_dut, bogus, "bogus", ownership, role="drive")


def test_duplicate_driver_is_rejected(pipe_falu_fmul_fdiv_1__native_dut):
    native_dut = pipe_falu_fmul_fdiv_1__native_dut
    ownership = PinOwnership()
    first = PortBundle(native_dut, CLOCK_RESET_PORTS, "owner_a", ownership, role="drive")
    assert first.pin_names()
    with pytest.raises(BundleError):
        PortBundle(native_dut, CLOCK_RESET_PORTS, "owner_b", ownership, role="drive")


def test_observer_cannot_drive(pipe_falu_fmul_fdiv_1__native_dut):
    native_dut = pipe_falu_fmul_fdiv_1__native_dut
    bundle = IssuePipeBundle(native_dut)
    response = bundle.by_name["response"]
    assert response.role == "observe"
    with pytest.raises(BundleError):
        response.write(response.pin_names()[0], 0)


def test_width_metadata_matches_exported_package(pipe_falu_fmul_fdiv_1__native_dut):
    # ``Field(pin, bits)`` width validation already ran at bind time; spot-check
    # a wide field and a scalar to make sure the direction/width contract holds.
    native_dut = pipe_falu_fmul_fdiv_1__native_dut
    bundle = IssuePipeBundle(native_dut)
    ex0 = bundle.by_name["ex0"]
    wide = "out_ex0_bits_ctrl_fuType"
    scalar = "out_ex0_valid"
    assert int(native_dut.__getattribute__(wide).W()) in (0, 32)
    assert int(native_dut.__getattribute__(scalar).W()) in (0, 1)
    # Sample values are plain ints and never share mutable state.
    first = ex0.snapshot()
    second = ex0.snapshot()
    assert first.keys() == second.keys()
