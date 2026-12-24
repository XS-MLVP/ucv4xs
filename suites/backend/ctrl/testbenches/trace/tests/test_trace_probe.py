"""Fixture registration self-check.

Verifies the root fixture declares the requested native seed, binds the real
DUTTrace class from the compiled Trace package, and does not substitute a
Python model.  Infrastructure evidence only; not DUT functional coverage.
"""

import pytest


@pytest.mark.selftest
def test_native_fixture_registration(request, trace__native_dut):
    native_dut = trace__native_dut
    declared = dict(request.node.user_properties).get("toffee_ut_seed")
    requested = int(request.config.getoption("--toffee-ut-seed"))
    assert declared == requested
    assert type(native_dut).__name__ == "DUTTrace"
    assert native_dut.GetSimulator() == "verilator"
    assert native_dut.GetXClock() is not None
