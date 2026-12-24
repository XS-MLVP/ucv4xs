"""Root pytest fixture registration for the IssuePipeVialu native DUT.

The fixture creates the real picker-generated native model, registers it with the
Toffee UT runtime before any clock is advanced, and releases it on every path.
The transaction environment is the single owner of the driver, sampling monitor
and Toffee Execution; its teardown closes the Execution before the DUT.
"""

import pytest

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeVialu = _ucv_load_dut_class('pipe_vialu')

NATIVE_CLASS = DUTIssuePipeVialu
NATIVE_SOURCE = "dut/IssuePipeVialu/__init__.py"

try:
    from toffee import toffee_register_dut
except ImportError:
    try:
        from toffee_ut import toffee_register_dut
    except ImportError:
        def toffee_register_dut(dut):
            return None


def _requested_seed(config):
    for option in ("--seed", "--toffee-seed"):
        try:
            value = config.getoption(option)
        except (ValueError, AttributeError):
            continue
        if value is not None:
            return int(value)
    return None


def _construct(seed):
    """Construct the native model, forwarding the requested runtime seed."""
    if seed is None:
        return DUTIssuePipeVialu()
    return DUTIssuePipeVialu(f"+verilator+seed+{seed}")


@pytest.fixture
def pipe_vialu__native_dut(request):
    """Per-case native DUT instance bound to the IssuePipeVialu build."""
    seed = _requested_seed(request.config)
    dut = _construct(seed)
    toffee_register_dut(dut)
    dut.InitClock("clock")
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def pipe_vialu__issuepipevialu(pipe_vialu__native_dut):
    """Testbench-named alias for the single native DUT instance."""
    native_dut = pipe_vialu__native_dut
    return native_dut


@pytest.fixture
def pipe_vialu__dut(pipe_vialu__native_dut):
    """Short alias for the single native DUT instance."""
    native_dut = pipe_vialu__native_dut
    return native_dut


@pytest.fixture
async def pipe_vialu__env(pipe_vialu__native_dut):
    """Transaction environment over the real DUT; owns Execution lifecycle."""
    native_dut = pipe_vialu__native_dut
    from suites.backend.vec_region.testbenches.pipe_vialu.env import IssuePipeVialuEnv

    environment = IssuePipeVialuEnv(native_dut)
    async with environment:
        yield environment
