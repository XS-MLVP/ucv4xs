"""Root pytest fixtures for the CounterFilter Toffee UT project.

The native DUT is built by `BuildToffeeDUT` from `CounterFilter/CounterFilter.sv`
into `ut_project/dut/CounterFilter`.  This module is the single fixture
registration point for the project: each test gets a fresh native DUT instance,
the requested seed is passed to the native constructor, and `Finish()` is
always called on normal and exceptional exit paths.  The `env` fixture owns
one Toffee `Execution` (drivers, snapshot monitor, model/checker) and releases
it before the native DUT is finished.
"""

from __future__ import annotations

import pytest

from dut.CounterFilter import DUTCounterFilter
from env import CounterFilterEnvironment

CLOCK_PIN = "clock"
RESET_PIN = "reset"
LD_IN_PORTS = 3
QUERY_PORTS = 3
# The design spec requires a clean reset: idle inputs and at least 3 idle
# clock edges to flush the un-reset last3CycleAlloc_REG pipeline; the
# historical environment holds reset for 5 cycles.
RESET_CYCLES = 5
SEED_MAX = 0xFFFFFFFF


def _requested_seed(config) -> int:
    """Read the seed requested for this run from the ToffeeUT pytest option."""
    seed = int(config.getoption("--toffee-ut-seed"))
    if seed < 0 or seed > SEED_MAX:
        raise ValueError(
            f"--toffee-ut-seed must be in [0, {SEED_MAX}], got {seed}"
        )
    return seed


def _drive_idle_inputs(dut) -> None:
    """Drive all legal producer/query inputs idle while reset is applied."""
    for port in range(LD_IN_PORTS):
        getattr(dut, f"io_ld_in_{port}_valid").value = 0
        getattr(dut, f"io_ld_in_{port}_bits_idx").value = 0
        getattr(dut, f"io_ld_in_{port}_bits_way").value = 0
    for port in range(QUERY_PORTS):
        getattr(dut, f"io_query_{port}_req_valid").value = 0
        getattr(dut, f"io_query_{port}_req_bits_idx").value = 0
        getattr(dut, f"io_query_{port}_req_bits_way").value = 0


def _apply_clean_reset(dut) -> None:
    """Apply the clean asynchronous reset sequence before a test advances."""
    _drive_idle_inputs(dut)
    dut.reset.value = 1
    dut.Step(RESET_CYCLES)
    dut.reset.value = 0
    dut.Step(1)


@pytest.fixture
def requested_seed(request) -> int:
    """Expose the run seed so tests and environment fixtures use the same value."""
    return _requested_seed(request.config)


@pytest.fixture
def native_dut(request, requested_seed, toffee_register_dut):
    """Create, register, reset and release one native CounterFilter DUT per test."""
    seed = requested_seed
    # Pass the requested seed as native simulator argv so the Verilator
    # runtime uses it for initial-state randomization.
    argv = [f"+verilator+seed+{seed}"]
    dut = DUTCounterFilter(argv)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    try:
        # Register before advancing simulation; this also associates native
        # coverage collection with this test's real DUT instance.
        toffee_register_dut(dut)
        dut.InitClock(CLOCK_PIN)
        _apply_clean_reset(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut, requested_seed):
    """Yield one entered CounterFilter transaction environment for this test."""
    environment = CounterFilterEnvironment(native_dut, seed=requested_seed)
    async with environment:
        yield environment
