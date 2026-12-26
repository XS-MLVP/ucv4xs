"""Root pytest fixtures for the DCacheWrapper Toffee test environment.

This module is the single fixture registration point for the project. Every
test receives its own freshly constructed native DUT instance. The instance
is registered with Toffee before any simulation advance and Finish() is called
on both the normal and the exceptional teardown paths. The env fixture owns
the single Execution/backend pair and releases components/Execution, then
Backend, then DUT.
"""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dut.DCacheWrapper import DUTDCacheWrapper  # noqa: E402
from env import DCacheWrapperEnv  # noqa: E402


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Construct, register and always finalize the real native DCacheWrapper."""
    seed = request.config.getoption("toffee_ut_seed")
    # DUTDCacheWrapper forwards positional arguments to DutUnifiedBase. The
    # argv overload forwards the Verilator plusarg that controls the native
    # RTL random seed ($random / register initialization).
    dut = DUTDCacheWrapper([f"+verilator+seed+{int(seed)}"])
    toffee_register_dut(dut)
    request.node.user_properties.append(("toffee_ut_seed", int(seed)))
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Bind the single-Execution transaction environment around native_dut."""
    environment = DCacheWrapperEnv(native_dut)
    async with environment:
        yield environment
