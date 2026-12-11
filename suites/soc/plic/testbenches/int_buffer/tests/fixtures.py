"""Fixtures for the native IntBuffer simulation."""

import os
import pytest

from suites.soc.plic.testbenches.int_buffer.env import IntBufferEnv, reset_to_idle
from suites.soc.plic.testbenches.int_buffer.transactions import Pins


@pytest.fixture
def int_buffer_registered_native_dut(request, toffee_register_dut, record_property, tmp_path):
    """Register a seeded IntBuffer before evaluation and always finish it."""
    seed = int(int(os.environ.get("UCV_SEED", "1")))
    native_args = ["int_buffer", f"+verilator+seed+{seed}"]
    from suites.soc.plic.dut.int_buffer import DUTIntBufferDut

    dut = DUTIntBufferDut(native_args)
    dut.dut.SetWaveform(str(tmp_path / "int_buffer.fst"))
    try:
        toffee_register_dut(dut)
        record_property("int_buffer_native_seed_arg", native_args[1])
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def int_buffer_native_dut(int_buffer_registered_native_dut):
    """Provide an IntBuffer in the normal clocked idle state."""
    dut = int_buffer_registered_native_dut
    dut.InitClock("clock")
    reset_to_idle(dut)
    return dut


@pytest.fixture
def int_buffer_first_reset_observation(int_buffer_registered_native_dut):
    """Observe asserted reset at first evaluation with the clock held low."""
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
    """Own the one Execution; int_buffer_native_dut owns final simulator disposal."""
    marker = request.node.get_closest_marker("scenario")
    scenario = marker.args[0] if marker and len(marker.args) == 1 else None
    capture = request.node.get_closest_marker("selftest") is None
    async with IntBufferEnv(int_buffer_native_dut, scenario=scenario, capture=capture) as environment:
        yield environment
