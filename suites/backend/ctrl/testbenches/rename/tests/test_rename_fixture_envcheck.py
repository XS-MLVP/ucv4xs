"""Harness self-check for the root native Rename fixture.

Every test here is marked `selftest` and `envcheck`: it proves the fixture
lifecycle and seed wiring only.  It is not DUT functional credit, does not
exercise a verification scenario and does not claim that the seed changed an
observable stimulus.
"""

import pytest

import conftest as fixture_root

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_native_dut_fixture_creates_registers_resets(rename__native_dut):
    """The fixture must hand over a registered, reset, real native DUT."""
    native_dut = rename__native_dut
    seed = native_dut.toffee_seed
    wiring = native_dut.toffee_seed_wiring
    assert isinstance(seed, int)
    assert wiring["requested_seed"] == seed
    assert f"+verilator+seed+{seed}" in wiring["native_argv"]
    assert native_dut.__class__.__name__ == "DUTRename"
    assert not native_dut._toffee_finish_done
    native_dut.Step(1)


def test_seed_override_reaches_native_constructor():
    """A non-default seed must be present on the native constructor argv."""
    dut = fixture_root.build_native_dut(17)
    try:
        assert dut.toffee_seed == 17
        assert "+verilator+seed+17" in dut.toffee_native_argv
        assert dut.toffee_seed_wiring["constructor"] in {
            "DUTRename(list(argv))",
            "DUTRename(*argv)",
        }
        dut.Step(1)
    finally:
        dut.Finish()

    assert dut._toffee_finish_done is True
    dut.Finish()  # idempotent: the generated __del__ must not finish twice
    assert dut._toffee_finish_done is True


def test_invalid_seed_is_rejected_before_native_construction():
    for bad in (-1, 0x1_0000_0000, "not-a-seed", True, None):
        with pytest.raises(ValueError):
            fixture_root.validate_seed(bad)
    assert fixture_root.validate_seed("17") == 17
