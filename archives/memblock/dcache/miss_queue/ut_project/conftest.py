"""Project-root pytest fixture registration for the real MissQueue DUT.

This is the single fixture registration entry point for the project. The
native DUT is created and reset by each test's own fixture, registered with
Toffee's native collector before any simulation advance, and released with
Finish() on both normal and error paths. Dependent fixtures (agent/Execution,
XCommClockBackend) must be created after native_dut and are torn down before
native_dut yields to its finally block, giving the required release order:
components/Execution -> Backend -> DUT.
"""

from __future__ import annotations

import pytest
from toffee import XCommClockBackend  # noqa: F401  (re-exported for env fixture)
from dut.MissQueue import DUTMissQueue
from env import MissQueueBundles, MissQueueEnv


def _requested_seed(config) -> int:
    """Return the seed requested for this run (default 1 for direct runs)."""
    try:
        seed = config.getoption("toffee_ut_seed")
    except (AttributeError, ValueError):
        seed = None
    if seed is None:
        try:
            seed = config.getoption("--toffee-ut-seed")
        except (AttributeError, ValueError):
            seed = None
    if seed is None:
        try:
            seed = config.getoption("--seed")
        except (AttributeError, ValueError):
            seed = 1
    return int(seed) if seed is not None else 1


def _native_argv(seed: int) -> list[str]:
    """Build native constructor argv; Verilator consumes +verilator+seed+N."""
    return ["MissQueue", f"+verilator+seed+{int(seed)}"]


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, reset, register and finish one real native MissQueue DUT."""
    seed = _requested_seed(request.config)
    dut = DUTMissQueue(_native_argv(seed))
    try:
        # Register before advancing simulation so native coverage/waveforms are
        # attributed to this real DUT and the owning test case.
        toffee_register_dut(dut)
        properties = request.node.user_properties
        declaration = ("toffee_ut_seed", seed)
        if declaration not in properties:
            properties.append(declaration)

        # Initialize the only clock pin and apply a deterministic reset.
        dut.InitClock("clock")
        dut.clock.value = 0
        dut.reset.value = 1
        dut.Step(4)
        dut.reset.value = 0
        dut.Step(2)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def bundles(native_dut):
    """Bind and validate every exported MissQueue port through Toffee Bundles."""
    return MissQueueBundles(native_dut)


@pytest.fixture
async def env(request, native_dut, bundles):
    """Root transaction environment: one Execution, drivers, monitors, checker.

    Self-test marked tests instantiate their coverage groups with
    capture=False so environment self-checks never pollute DUT functional
    coverage.  Teardown order is Execution/components -> Backend -> native DUT.
    """
    capture = "selftest" not in request.node.keywords
    environment = MissQueueEnv(native_dut, bundles, coverage_capture=capture)
    await environment.__aenter__()
    try:
        yield environment
    finally:
        await environment.__aexit__(None, None, None)
