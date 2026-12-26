"""Self-check that the root fixture yields the real ProbeQueue native DUT."""

import pytest

from dut.ProbeQueue import DUTProbeQueue


@pytest.mark.selftest
def test_native_dut_fixture_exposes_real_probequeue(native_dut):
    """The root fixture must create a fresh real native ProbeQueue instance."""
    assert isinstance(native_dut, DUTProbeQueue)
    assert native_dut.GetSimulator() == "verilator"
    assert native_dut.io_mem_probe_bits_param.W() == 2
    assert native_dut.io_mem_probe_bits_data.W() == 256
    assert native_dut.io_pipe_req_bits_id.W() == 6
    assert native_dut.io_pipe_req_bits_vaddr.W() == 50
