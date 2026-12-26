"""Project-wide pytest fixtures for the real native MissReadyGen DUT.

This is the single fixture registration point for ut_project.  Each test gets
its own native DUT instance created through the generated Verilator wrapper,
registered before any pin access/advancement, and finished on both normal and
exception paths.
"""

from __future__ import annotations

import pytest

from dut.MissReadyGen import DUTMissReadyGen
from env import MissReadyGenEnv


def _requested_seed(request) -> int:
    """Read the seed supplied by the runner, defaulting to template seed 1."""

    try:
        return int(request.config.getoption("toffee_ut_seed"))
    except (AttributeError, TypeError, ValueError):
        return 1


def _native_args(seed: int) -> list[str]:
    """Build argv passed to the native constructor so Verilator adopts seed."""

    # DutUnifiedBase(vector<string>) forwards argv to VerilatedContext::commandArgs.
    return ["MissReadyGen", f"+verilator+seed+{seed}"]


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register and release one fresh real native DUT per test case."""

    seed = _requested_seed(request)
    dut = None
    try:
        dut = DUTMissReadyGen(_native_args(seed))
        # Declare the requested seed in the case receipt, then register before
        # any DUT advancement (this DUT is combinational: reset is not present).
        request.node.user_properties.append(("toffee_ut_seed", seed))
        toffee_register_dut(dut)
        yield dut
    finally:
        if dut is not None:
            dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Active MissReadyGen transaction environment bound to the real DUT.

    The root fixture owns one Execution per test; drivers/monitors are closed
    before the native DUT fixture finishes the real DUT instance.
    """

    environment = MissReadyGenEnv(native_dut)
    async with environment as active:
        yield active
