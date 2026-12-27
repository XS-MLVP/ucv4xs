"""Selfchecks for the real native Bundle shape and input ownership."""

import pytest

from suites.cache.l2.testbenches.l_credit2_decoupled.env.bundle import INPUT_NAMES, PORTS, LCreditBundle


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_native_bundle_shape_and_claim_arbitration(l_credit2_decoupled_native_dut):
    """Independent wrappers expose all pins and share one ownership registry."""
    bundle = LCreditBundle(l_credit2_decoupled_native_dut)
    second = LCreditBundle(l_credit2_decoupled_native_dut)

    for port in PORTS:
        value = bundle.read(port.name)
        assert 0 <= value < (1 << port.width)

    owner = object()
    pins = bundle.claim(owner, INPUT_NAMES)
    assert len(pins) == len(INPUT_NAMES)
    try:
        with pytest.raises(RuntimeError, match="already claimed"):
            second.claim(object(), INPUT_NAMES)
        with pytest.raises(RuntimeError, match="requires its owner"):
            second.drive(object(), io_in_flit=1)
        with pytest.raises(ValueError, match="driver cannot claim clock"):
            second.claim(object(), ("clock",))
        with pytest.raises(ValueError, match="driver cannot claim io_out_valid"):
            second.claim(object(), ("io_out_valid",))
        with pytest.raises(ValueError, match="unknown native port absent"):
            second.claim(object(), ("absent",))
        with pytest.raises(ValueError, match="distinct input ports"):
            second.claim(object(), ("reset", "reset"))
        with pytest.raises(ValueError, match="needs an owner"):
            second.claim(None, ("reset",))
        with pytest.raises(ValueError, match="not writable"):
            second.drive(owner, io_out_valid=1)
        with pytest.raises(ValueError, match="unknown native port absent"):
            second.read("absent")
    finally:
        bundle.release(owner)

    second.claim(owner, INPUT_NAMES)
    second.release(owner)
    replacement_owner = object()
    second.claim(replacement_owner, INPUT_NAMES)
    second.release(replacement_owner)


def test_drive_validates_the_whole_image_before_writing(l_credit2_decoupled_native_dut):
    """A rejected later field must leave an earlier field unchanged."""
    bundle = LCreditBundle(l_credit2_decoupled_native_dut)
    owner = object()
    bundle.claim(owner, ("io_in_flit", "io_out_ready"))
    try:
        original = bundle.read("io_in_flit")
        with pytest.raises(ValueError, match="io_out_ready requires an unsigned 1-bit"):
            bundle.drive(owner, io_in_flit=1, io_out_ready=2)
        assert bundle.read("io_in_flit") == original
    finally:
        bundle.release(owner)


def test_bad_native_port_shape_or_alias_is_rejected(l_credit2_decoupled_native_dut):
    """Missing, truncated, reversed, and aliased boundary ports all fail."""

    class Export:
        def __init__(self, replacement=None):
            self.replacement = replacement

        def __getattr__(self, name):
            if name == "io_in_flit":
                if self.replacement is None:
                    raise AttributeError(name)
                return getattr(l_credit2_decoupled_native_dut, self.replacement)
            return getattr(l_credit2_decoupled_native_dut, name)

    with pytest.raises(ValueError, match="missing required native port io_in_flit"):
        LCreditBundle(Export())
    with pytest.raises(ValueError, match="io_in_flit needs In/115"):
        LCreditBundle(Export("io_out_bits_qos"))
    with pytest.raises(ValueError, match="io_in_flit needs In/115"):
        LCreditBundle(Export("io_in_lcrdv"))

    class WrongDirection:
        def __getattr__(self, name):
            replacement = "io_in_lcrdv" if name == "io_in_flitv" else name
            return getattr(l_credit2_decoupled_native_dut, replacement)

    with pytest.raises(ValueError, match="io_in_flitv needs In/1"):
        LCreditBundle(WrongDirection())

    class AliasedInput:
        def __getattr__(self, name):
            replacement = "io_in_flitv" if name == "io_out_ready" else name
            return getattr(l_credit2_decoupled_native_dut, replacement)

    with pytest.raises(ValueError, match="io_in_flitv and io_out_ready alias"):
        LCreditBundle(AliasedInput())
