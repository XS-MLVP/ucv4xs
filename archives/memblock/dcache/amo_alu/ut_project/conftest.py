"""Root pytest fixtures for the AMOALU Toffee UT project.

This file is the single fixture-registration entry point for the project.
Every test receives its own freshly constructed native DUT instance.  The
instance is registered with the managed Toffee coverage runtime before any
evaluation or simulation step and is finalized through Finish() on both normal
and failing paths.
"""

from __future__ import annotations

import os

import pytest

from dut.AMOALU import DUTAMOALU
from dut.AMOALU.xspcomm import XSeed
from env import AmoaluEnv


def _requested_seed(request) -> int:
    """Resolve the seed requested by the ToffeeUT runner; defaults to 1."""
    for option in ("toffee_ut_seed", "toffee_seed", "seed"):
        try:
            value = request.config.getoption(option)
        except Exception:
            continue
        if value is not None:
            return int(value)
    for name in ("TOFFEE_UT_SEED", "TOFFEE_SEED", "UT_SEED"):
        value = os.environ.get(name)
        if value:
            return int(value)
    return 1


@pytest.fixture
def ut_seed(request) -> int:
    """Expose and declare the requested seed for real-DUT random scenarios.

    The ToffeeUT per-case evidence adapter copies its item user property
    `toffee_ut_seed` into each report, making the fixture's declared native
    seed match the seed requested through `RunToffee(seed=...)` /
    `--toffee-ut-seed`.  Constrained-random tests read this same value to
    build their deterministic stimulus stream.
    """
    seed = _requested_seed(request)
    request.node.user_properties.append(("toffee_ut_seed", seed))
    return seed


@pytest.fixture
def native_dut(request, toffee_register_dut, ut_seed):
    """Create, seed, register and finish one real AMOALU DUT per test."""
    # Seed the native xspcomm runtime before constructing this test's DUT.
    # AMOALU itself is purely combinational (no clock, reset or random state);
    # no reset port exists, so construction plus RefreshComb establishes a fresh
    # deterministic combinational state for each test case.
    XSeed(ut_seed)
    dut = DUTAMOALU()
    # Register the factory-owned native instance with the managed Toffee
    # coverage runtime before any evaluation/Finish() can happen.
    toffee_register_dut(dut)
    dut.RefreshComb()
    try:
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Enter one AMOALU Execution environment bound to the real native DUT.

    The root fixture owns the single Execution; its pump is the only
    combinational advancement owner.  Teardown exits the Execution (closing
    the managed agent, driver and monitor) before native_dut finishes the DUT.
    """

    environment = AmoaluEnv(native_dut)
    async with environment:
        yield environment
