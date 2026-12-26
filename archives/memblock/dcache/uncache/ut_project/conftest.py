"""Root pytest fixtures for the Uncache Toffee UT project.

This module is the single fixture registration point. Each test gets its own
real native DUT instance, constructed with the requested run seed, registered
with Toffee before any simulation advance, and finished on normal and error
paths.  The transaction environment owns one Execution, all unique-ownership
drivers and the single cycle monitor.
"""

import pytest

from dut.Uncache import DUTUncache


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Construct, register and finish one real native Uncache DUT per test."""
    seed = int(request.config.getoption("toffee_ut_seed"))
    dut = DUTUncache([f"+verilator+seed+{seed}"])
    request.node.user_properties.append(("toffee_ut_seed", seed))
    try:
        toffee_register_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Entered Uncache transaction environment with formal coverage capture."""
    from env import UncacheEnv

    async with UncacheEnv(native_dut) as instance:
        yield instance


@pytest.fixture
async def env_selftest(native_dut):
    """Environment instance with capture=False local coverage for self-checks."""
    from env import UncacheEnv

    async with UncacheEnv(native_dut, coverage_capture=False) as instance:
        yield instance
