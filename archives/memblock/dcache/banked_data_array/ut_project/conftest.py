"""Root pytest fixtures for the BankedDataArray Toffee UT project.

This file is the single fixture registration entry for ut_project. Each test
constructs its own native DUT from the compiled package, registers it before
any simulation advance, and always releases it through Finish() on both the
normal and the exceptional teardown paths.
"""

from __future__ import annotations

import os

import pytest

from dut.BankedDataArray import DUTBankedDataArray


DEFAULT_SEED = 1


def _requested_seed(config):
    """Resolve the seed requested by the Toffee runner (CLI option or env)."""
    try:
        value = config.getoption("toffee_ut_seed")
    except (ValueError, AttributeError):
        value = None
    if value is not None:
        return int(value)
    for env_name in ("TOFFEE_SEED", "UT_SEED"):
        value = os.environ.get(env_name)
        if value:
            return int(value)
    return DEFAULT_SEED


def _native_argv(seed):
    """Native Verilator plusargs that carry the requested deterministic seed."""
    return [f"+verilator+seed+{seed}", "+verilator+rand+reset+2"]


@pytest.fixture()
def seed(pytestconfig):
    return _requested_seed(pytestconfig)


@pytest.fixture()
def native_dut(request, toffee_register_dut, seed):
    """Create, reset, register and finally finish one real DUT per test."""
    dut = DUTBankedDataArray(_native_argv(seed))
    dut.InitClock("clock")
    request.node.user_properties.append(("toffee_ut_seed", seed))
    toffee_register_dut(dut)
    try:
        dut.reset.Set(1)
        dut.Step(2)
        dut.reset.Set(0)
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture()
async def env(native_dut):
    """Provide the DUT-bound transaction environment for one test.

    The environment owns one Execution (single clock advancement owner), its
    unique-owner drivers, the per-edge SamplingMonitor and the independent
    checker/coverage consumer; teardown stops the consumer and closes the
    Execution before the native DUT fixture releases the simulator.
    """
    from env import BankedDataArrayEnv

    environment = BankedDataArrayEnv(native_dut)
    await environment.start()
    try:
        yield environment
    finally:
        await environment.close()
