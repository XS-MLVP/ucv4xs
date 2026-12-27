"""Fixtures for the native IntBuffer simulation."""

from __future__ import annotations

import os

import pytest



@pytest.fixture
def int_buffer_registered_native_dut(request, toffee_register_dut, record_property):
    """Register a seeded IntBuffer before evaluation and always finish it."""
    from suites.soc.plic.dut.int_buffer import DUTIntBufferDut
    seed = int(request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1"))))
    native_args = ["int_buffer", f"+verilator+seed+{seed}"]
    dut = DUTIntBufferDut(native_args)
    try:
        toffee_register_dut(dut)
        record_property("int_buffer_native_seed_arg", native_args[1])
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def int_buffer_native_dut(int_buffer_registered_native_dut):
    """Provide an IntBuffer in the normal clocked idle state."""
    from suites.soc.plic.testbenches.int_buffer.env import IntBufferEnv, reset_to_idle
    dut = int_buffer_registered_native_dut
    dut.InitClock("clock")
    reset_to_idle(dut)
    return dut


@pytest.fixture
def int_buffer_first_reset_observation(int_buffer_registered_native_dut):
    """Observe asserted reset at first evaluation with the clock held low."""
    from suites.soc.plic.testbenches.int_buffer.transactions import Pins
    dut = int_buffer_registered_native_dut
    dut.clock.ImmSet(0)
    dut.auto_in_0.ImmSet(1)
    dut.reset.ImmSet(1)
    dut.RefreshComb()
    return Pins(
        int(dut.clock.value),
        int(dut.reset.value),
        int(dut.auto_in_0.value),
        int(dut.auto_out_0.value),
    )


@pytest.fixture
async def int_buffer_env(request, int_buffer_native_dut):
    """Own the one Execution; native_dut owns final simulator disposal."""
    from suites.soc.plic.testbenches.int_buffer.env import IntBufferEnv, reset_to_idle
    marker = request.node.get_closest_marker("scenario")
    scenario = marker.args[0] if marker and len(marker.args) == 1 else None
    capture = request.node.get_closest_marker("selftest") is None
    async with IntBufferEnv(int_buffer_native_dut, scenario=scenario, capture=capture) as environment:
        yield environment
