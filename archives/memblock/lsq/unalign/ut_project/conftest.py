"""Root pytest fixtures for the UnalignQueue Toffee UT project.

This file is the single fixture registration entry point for the project.
Each test uses the real native DUT built for this task:
* `native_dut` creates the real Picker DUT with the requested native seed,
  registers it with Toffee and initialises its clock pin.  It never steps the
  clock directly.
* `env` is the root transaction environment fixture.  It binds the port
  ownership contract, enters the single Toffee `Execution` (with
  `XCommClockBackend(dut.GetXClock())`), owns the driver/monitor/checker and
  releases components/Execution, then Backend, before the native DUT finishes
  on both normal and exceptional paths.  Reset is a contract event driven
  through the environment API, never a direct `dut.Step()`.
"""

from __future__ import annotations

import os

import pytest

from dut.UnalignQueue import DUTUnalignQueue, xspcomm
from env import UnalignQueueEnv


_SEED_ENV_NAMES = (
    "TOFFEE_UT_SEED",
    "TOFFEE_SEED",
    "UCAGENT_SEED",
    "UT_SEED",
    "PYTEST_SEED",
    "SEED",
)


def _requested_seed(config):
    """Resolve the requested native seed (default 1 for direct toffee run)."""
    # When the ToffeeUT runner owns per-case evidence it supplies the task
    # requested seed through --toffee-ut-seed; that value is authoritative.
    try:
        owned_cases = config.getoption("toffee_ut_cases")
    except (AttributeError, ValueError):
        owned_cases = None
    if owned_cases is not None:
        try:
            value = config.getoption("toffee_ut_seed")
        except (AttributeError, ValueError):
            value = None
        if value not in (None, ""):
            return int(value)

    for option in ("seed", "--seed"):
        try:
            value = config.getoption(option)
        except (AttributeError, ValueError):
            value = None
        if value not in (None, ""):
            return int(value)

    try:
        value = config.getini("seed")
    except (AttributeError, ValueError):
        value = None
    if value not in (None, ""):
        return int(value)

    for name in _SEED_ENV_NAMES:
        value = os.environ.get(name)
        if value not in (None, ""):
            return int(value)

    return 1


def _create_dut(seed):
    """Construct the real Picker native DUT with the requested native seed."""
    # This Picker wrapper's native constructor takes no seed argument; the
    # xspcomm runtime exposes XSeed for the requested native RNG seed.
    xspcomm.XSeed(int(seed))
    return DUTUnalignQueue()


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Per-test real DUT fixture with registration, clock init and cleanup."""
    seed = _requested_seed(request.config)
    dut = _create_dut(seed)
    try:
        # Declare the native seed used for this case in the receipt metadata.
        if ("toffee_ut_seed", seed) not in request.node.user_properties:
            request.node.user_properties.append(("toffee_ut_seed", seed))
        toffee_register_dut(dut)
        dut.InitClock("clock")
        yield dut
    finally:
        # Normal and exceptional teardown both release the native DUT after
        # the environment fixture has closed its Execution and backend.
        dut.Finish()


@pytest.fixture
async def env(request, native_dut):
    """Root transaction environment fixture with deterministic teardown."""
    seed = _requested_seed(request.config)
    # Self-check runs are not DUT functional coverage credit.
    coverage_enabled = request.node.get_closest_marker("selftest") is None
    environment = UnalignQueueEnv(
        native_dut, seed, coverage_enabled=coverage_enabled
    )
    await environment.__aenter__()
    try:
        yield environment
    except BaseException as exc:
        await environment.__aexit__(type(exc), exc, exc.__traceback__)
        raise
    else:
        await environment.__aexit__(None, None, None)
