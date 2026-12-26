"""Root pytest fixtures for the LqPAddrModule_1 native DUT.

This file is the single fixture registration point for the project.  Every
test creates, registers and resets its own real native DUT and always calls
Finish() on both the normal and the exceptional path.  The `env` fixture owns
one Toffee Execution (drivers, monitor, checker) on top of that DUT and
releases it before the native DUT fixture finishes.
"""

from __future__ import annotations

import pytest

from env import CamEnv, DUTLqPAddrModule_1, native_argv, reset_inputs


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create one real native DUT for this test, register it, and always finish it.

    The requested seed from RunToffee (--toffee-ut-seed) is passed to the
    native Verilator constructor argv and declared as this case's native seed.
    """
    seed = int(request.config.getoption("toffee_ut_seed"))
    request.node.user_properties.append(("toffee_ut_seed", seed))
    dut = DUTLqPAddrModule_1(native_argv(seed))
    try:
        dut.InitClock("clock")
        toffee_register_dut(dut)
        reset_inputs(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Enter the transaction environment on the real DUT for this test."""
    environment = CamEnv(native_dut)
    async with environment:
        yield environment
