"""Register the pure reference model and per-case native fixtures."""

import os

import pytest


@pytest.fixture
def mbist_intf_l2_reference_model():
    """Expose the stateless oracle with no native dependencies or resources to close."""
    from suites.soc.mbist.testbenches.mbist_intf_l2.model import expected_outputs

    return expected_outputs


@pytest.fixture
def mbist_intf_l2_native_dut(tmp_path, monkeypatch, toffee_register_dut):
    """Register the Verilator instance and establish a quiescent input vector."""
    from suites.soc.mbist.dut.mbist_intf_l2 import DUTMbistIntfL2Dut

    seed = int(os.environ.get("UCV_SEED", os.environ.get("TOFFEE_SEED", "1")))
    # Picker opens its default waveform relative to the working directory.
    monkeypatch.chdir(tmp_path)
    dut = DUTMbistIntfL2Dut(["mbist_intf_l2", f"+verilator+seed+{seed}"])
    try:
        toffee_register_dut(dut)

        # This leaf has no reset pin or clock. Initialize both sides before evaluation.
        for pin in (
            dut.mbist_array,
            dut.mbist_all,
            dut.mbist_req,
            dut.mbist_writeen,
            dut.mbist_be,
            dut.mbist_addr,
            dut.mbist_indata,
            dut.mbist_readen,
            dut.mbist_addr_rd,
            dut.toPipeline_0_ack,
            dut.toPipeline_0_outdata,
        ):
            pin.AsImmWrite()
            pin.value = 0
        dut.RefreshComb()

        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def mbist_intf_l2_env(mbist_intf_l2_native_dut, request):
    """Expose the logical leaf API and keep selftest coverage local."""
    from suites.soc.mbist.testbenches.mbist_intf_l2.env import MbistAgent

    capture = request.node.get_closest_marker("selftest") is None
    return MbistAgent(mbist_intf_l2_native_dut, capture_coverage=capture)
