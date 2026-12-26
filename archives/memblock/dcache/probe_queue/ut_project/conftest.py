"""Root pytest fixtures for the ProbeQueue native DUT and environment.

This file is the single fixture registration point for the project. Every test
receives its own freshly constructed native DUT; toffee_register_dut binds
that instance to the running test (native coverage, waveform and build
identity), and Finish always runs on both normal and exceptional paths.

The env fixture depends on native_dut and owns one ProbeQueueEnv per test.
It enters the Toffee Execution (single time advancer), performs the initial
reset and leaves the environment usable through the transaction API only.
Teardown closes the environment (cancels the checker consumer and exits the
Execution) before native_dut calls Finish.
"""

import pytest

from dut.ProbeQueue import DUTProbeQueue
from env import ProbeQueueEnv

# Verilator accepts +verilator+seed+<n> only for 0 < n < 2**31.
_VERILATOR_SEED_MAX = 2**31 - 1


def requested_seed(request) -> int:
    """Return the native seed requested for this run."""
    seed = int(request.config.getoption("toffee_ut_seed"))
    if not 0 < seed <= _VERILATOR_SEED_MAX:
        raise ValueError(
            f"requested native seed {seed} is outside Verilator's "
            f"+verilator+seed range 1..{_VERILATOR_SEED_MAX}"
        )
    return seed


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, seed, register and release one fresh native ProbeQueue per test."""
    seed = requested_seed(request)
    declaration = ("toffee_ut_seed", seed)
    if declaration not in request.node.user_properties:
        request.node.user_properties.append(declaration)
    dut = DUTProbeQueue([f"+verilator+seed+{seed}"])
    toffee_register_dut(dut)
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Enter the ProbeQueue Toffee environment around one fresh native DUT."""
    async with ProbeQueueEnv(native_dut) as environment:
        yield environment
