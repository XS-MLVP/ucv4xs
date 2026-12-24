"""Native-DUT fixture smoke check.

This is infrastructure self-check only: it proves the root fixture can build,
register, reset and release the real compiled Trace package.  It is not a
functional scenario and does not count as DUT functional coverage.
"""

import pytest


@pytest.mark.selftest
def test_native_dut_fixture(trace__native_dut):
    native_dut = trace__native_dut
    assert native_dut is not None
    assert native_dut.GetSimulator() == "verilator"
    assert native_dut.reset.value == 0
    native_dut.Step(1)
