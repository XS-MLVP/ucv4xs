"""Root pytest fixtures for the LoadQueueReplay Toffee UT project.

The native DUT package under `ut_project/dut/LoadQueueReplay` is built from the
real RTL. Each test receives its own freshly constructed and reset DUT, which is
registered with the Toffee UT runtime before simulation advances and is always
finished during teardown.
"""

from __future__ import annotations

import os

import pytest

from toffee import XCommClockBackend

from dut.LoadQueueReplay import DUTLoadQueueReplay, StringVector
from env.agent import LoadQueueReplayEnv


def _requested_seed(config) -> int:
    """Return the seed requested by RunToffee (default 1 for direct pytest)."""
    for option in ("--toffee-ut-seed", "--seed"):
        try:
            value = config.getoption(option)
        except (ValueError, AttributeError):
            value = None
        if value is not None:
            return int(value)
    for name in ("TOFFEE_UT_SEED", "TOFFEE_SEED"):
        value = os.environ.get(name)
        if value:
            return int(value)
    return 1


def _native_argv(seed: int) -> StringVector:
    """Native Verilator plusarg argv carrying the requested randomization seed."""
    argv = StringVector()
    argv.append("+verilator+seed+{}".format(int(seed)))
    return argv


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, register, reset and finish one real LoadQueueReplay native DUT."""
    seed = _requested_seed(request.config)
    dut = DUTLoadQueueReplay(_native_argv(seed))
    try:
        dut.InitClock("clock")
        request.node.user_properties.append(("toffee_ut_seed", seed))
        toffee_register_dut(dut)
        dut.reset.value = 1
        dut.Step(2)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Own the single Execution, drivers and monitor for one test's DUT."""
    backend = XCommClockBackend(native_dut.GetXClock())
    environment = LoadQueueReplayEnv(native_dut, backend)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
