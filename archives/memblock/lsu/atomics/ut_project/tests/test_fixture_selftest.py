"""Self-check that the root fixture hands tests the real AtomicsUnit DUT."""

import pytest

from ut_project.dut.AtomicsUnit import DUTAtomicsUnit


@pytest.mark.selftest
def test_native_dut_is_real_atomics_unit(native_dut):
    """The root fixture must expose the compiled AtomicsUnit native class."""
    assert isinstance(native_dut, DUTAtomicsUnit)
    assert type(native_dut).__module__ == "ut_project.dut.AtomicsUnit"
    assert native_dut.GetSimulator() == "verilator"
    assert native_dut.clock is not None
    assert native_dut.io_in_ready is not None
    assert native_dut.io_out_toIntRf_valid is not None
