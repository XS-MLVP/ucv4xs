"""Root pytest fixture registration for the InstrUncacheBuffer Toffee UT project.

This module is the single fixture registration point for the project. Every test
owns its own real native DUT instance (no Python stand-in), registers it with
the Toffee managed collector before any simulation advance, resets it to a
deterministic idle state, and always releases it with Finish() on teardown,
including exceptional exits.
"""

import pytest

from dut.InstrUncacheBuffer import DUTInstrUncacheBuffer

_TOP = "InstrUncacheBuffer"

# Every input pin of the real top-level DUT (InstrUncacheBuffer.sv), driven to
# a known idle level before reset is applied.
_IDLE_INPUTS = (
    "reset",
    "auto_in_a_valid",
    "auto_in_a_bits_address",
    "auto_in_a_bits_user_memPageType_NC",
    "auto_in_a_bits_user_memBackType_MM",
    "auto_out_a_ready",
    "auto_out_d_valid",
    "auto_out_d_bits_opcode",
    "auto_out_d_bits_param",
    "auto_out_d_bits_size",
    "auto_out_d_bits_source",
    "auto_out_d_bits_sink",
    "auto_out_d_bits_denied",
    "auto_out_d_bits_data",
    "auto_out_d_bits_corrupt",
)


def _requested_seed(config):
    """Return the native seed requested through the ToffeeUT pytest option."""
    seed = config.getoption("toffee_ut_seed")
    if seed is None:
        return 1
    if type(seed) is not int or seed < 1:
        raise ValueError(f"requested native seed must be a positive integer: {seed!r}")
    return seed


def _native_argv(seed):
    """Build the native constructor argv carrying the requested Verilator seed."""
    return [_TOP, f"+verilator+seed+{seed}"]


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register, reset and always Finish one real DUT per test."""
    seed = _requested_seed(request.config)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    dut = DUTInstrUncacheBuffer(_native_argv(seed))
    toffee_register_dut(dut)
    try:
        dut.InitClock("clock")
        for name in _IDLE_INPUTS:
            getattr(dut, name).value = 0
        dut.reset.value = 1
        dut.Step(2)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Enter the single-Execution transaction environment over the real DUT."""
    from env import InstrUncacheEnv

    async with InstrUncacheEnv(native_dut) as environment:
        yield environment
