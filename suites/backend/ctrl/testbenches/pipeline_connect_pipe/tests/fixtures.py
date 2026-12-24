"""Root fixture registration for the PipelineConnectPipe UT project."""

import pytest

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTPipelineConnectPipe = _ucv_load_dut_class('pipeline_connect_pipe')
from suites.backend.ctrl.testbenches.pipeline_connect_pipe.env import PipelineConnectPipeEnvironment


@pytest.fixture()
def pipeline_connect_pipe__native_dut(request, toffee_register_dut):
    """Create, register and release the real native DUT for one test."""
    seed = int(request.config.getoption("toffee_ut_seed"))
    dut = DUTPipelineConnectPipe([f"+verilator+seed+{seed}"])
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture()
async def pipeline_connect_pipe__env(pipeline_connect_pipe__native_dut):
    """Open the Execution and hand tests a reset, transaction-level environment."""
    native_dut = pipeline_connect_pipe__native_dut
    environment = PipelineConnectPipeEnvironment(native_dut)
    async with environment:
        await environment.reset()
        yield environment
