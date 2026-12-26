"""Root pytest fixture registration for IssuePipeVialuVimacVmoveVfcvtVfmac.

Each test gets its own real native Picker DUT, registered with ToffeeUT before
any reset or clock advance, receives the requested native seed, and is released
on both normal and exceptional exit paths. The `env` fixture owns the single
Execution/XCommClockBackend, starts the rising-edge output monitor, and yields
the transaction environment.
"""

import pytest
from toffee import Execution, XCommClockBackend

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeVialuVimacVmoveVfcvtVfmac = _ucv_load_dut_class('pipe_vialu_vimac_vmove_vfcvt_vfmac')
from suites.backend.vec_region.testbenches.pipe_vialu_vimac_vmove_vfcvt_vfmac.env import IssuePipeEnv


@pytest.fixture
def pipe_vialu_vimac_vmove_vfcvt_vfmac__native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own, register, and unconditionally Finish this test's real native DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTIssuePipeVialuVimacVmoveVfcvtVfmac(
        *toffee_ut_sim_args(
            DUTIssuePipeVialuVimacVmoveVfcvtVfmac,
            f"+verilator+seed+{seed}",
        )
    )
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def pipe_vialu_vimac_vmove_vfcvt_vfmac__model():
    """Independent reference model entry with no DUT state or shared mutable state."""
    import suites.backend.vec_region.testbenches.pipe_vialu_vimac_vmove_vfcvt_vfmac.model as reference_model
    return reference_model


@pytest.fixture
async def pipe_vialu_vimac_vmove_vfcvt_vfmac__env(pipe_vialu_vimac_vmove_vfcvt_vfmac__native_dut, request):
    """Provide the transaction environment under one Execution/backend."""
    native_dut = pipe_vialu_vimac_vmove_vfcvt_vfmac__native_dut
    environment = IssuePipeEnv(native_dut)
    # Selftest fixtures/tests are auxiliary and must not count as formal
    # functional-coverage hits (guide_doc/ut_coverage.md).
    markers = {marker.name for marker in request.node.iter_markers()}
    if "selftest" in markers or "envcheck" in markers:
        environment.coverage_enabled = False
    native_dut.InitClock("clock")
    backend = XCommClockBackend(native_dut.GetXClock())
    try:
        async with Execution(backend) as execution:
            async with environment.monitor.start(execution):
                yield environment
    finally:
        backend.close()
