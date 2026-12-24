"""Root pytest fixtures: the only registration point for the DecodeStage DUT."""

import pytest

from suites.backend.ctrl.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTDecodeStage = _ucv_load_dut_class('decode_stage')
from suites.backend.ctrl.testbenches.decode_stage.env import DecodeStageEnv


def _requested_seed(request) -> int:
    """Read the seed supplied by RunToffee and forward it to the native argv."""
    return int(request.config.getoption("toffee_ut_seed"))


@pytest.fixture
def decode_stage__native_dut(request, toffee_register_dut):
    """Create, register and finish one real DecodeStage instance per test."""
    seed = _requested_seed(request)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    dut = DUTDecodeStage([f"+verilator+seed+{seed}"])
    dut.InitClock("clock")
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def decode_stage__env(decode_stage__native_dut):
    """Enter one Execution, reset the DUT and expose the transaction API."""
    native_dut = decode_stage__native_dut
    environment = DecodeStageEnv(native_dut)
    async with environment:
        await environment.reset()
        yield environment


@pytest.fixture
async def decode_stage__selftest_env(decode_stage__native_dut):
    """Environment self-check fixture without formal functional-coverage capture."""
    native_dut = decode_stage__native_dut
    environment = DecodeStageEnv(native_dut, coverage=False)
    async with environment:
        await environment.reset()
        yield environment


@pytest.fixture
def decode_stage__dut(decode_stage__native_dut):
    """Expose the registered native DUT for infrastructure-level checks."""
    native_dut = decode_stage__native_dut
    yield native_dut
