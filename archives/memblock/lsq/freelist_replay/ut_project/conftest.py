"""Root pytest fixture registration for the real BitMapFreeList_2 native DUT.

This is the only fixture registration point for the project. Every test gets a
fresh native DUT constructed from the built Verilator package in
`ut_project/dut/BitMapFreeList_2`; the DUT is registered with the ToffeeUT
managed coverage collector before any simulation step and finished on both
normal and exception paths.
"""

import os

import pytest

from dut.BitMapFreeList_2 import DUTBitMapFreeList_2, xsp
from env import BitMapFreeList2Env


def _requested_seed(request):
    """Return the seed requested by RunToffee/pytest, defaulting to 1."""
    for option in ("--toffee-ut-seed", "--seed", "--toffee-seed"):
        try:
            value = request.config.getoption(option)
        except (ValueError, AttributeError):
            continue
        if value is not None:
            return int(value)
    for name in ("TOFFEE_SEED", "TOFFEE_UT_SEED", "UCAGENT_SEED", "UT_SEED"):
        value = os.environ.get(name)
        if value not in (None, ""):
            return int(value)
    return 1


@pytest.fixture
def native_dut(request, toffee_register_dut):
    """Create, seed, register and always finish one real native DUT per test.

    `toffee_register_dut` is the Toffee managed-coverage fixture; it wraps
    native discovery so the signed run can bind each case to the built DUT
    package. The seed is passed through the native xspcomm XSeed hook because
    this generated wrapper's DUT constructor takes no Python seed argument.
    """
    seed = int(_requested_seed(request))
    declared = ("toffee_ut_seed", seed)
    if declared not in request.node.user_properties:
        request.node.user_properties.append(declared)
    if callable(getattr(xsp, "XSeed", None)):
        xsp.XSeed(seed)
    dut = DUTBitMapFreeList_2()
    try:
        dut.InitClock("clock")
        toffee_register_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut):
    """Enter the real transaction environment around each test."""
    environment = BitMapFreeList2Env(native_dut)
    async with environment:
        yield environment
