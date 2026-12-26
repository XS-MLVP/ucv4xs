"""Root pytest fixtures for the MainPipe UT project.

This module is the single fixture registration point for the project. Each test
receives its own real native MainPipe DUT. The fixture registers the instance
with the ToffeeUT runtime before any clock advance, passes the requested seed
into the native constructor arguments, resets the DUT, and calls Finish on both
normal and failing paths.

Release order is component/Execution -> Backend -> DUT: dependent fixtures must
depend on ``native_dut`` and close their components/Execution and Backend in
their own teardown, so pytest runs that teardown before this fixture's finalizer
calls Finish on the DUT.
"""

import pytest

from dut.MainPipe import DUTMainPipe
from env import MainPipeBundle, MainPipeEnv


def _requested_seed(config):
    """Return the seed requested by the ToffeeUT runner (default 1)."""
    value = config.getoption("toffee_ut_seed")
    return 1 if value is None else int(value)


def _native_args(seed):
    """Native constructor arguments carrying the Verilator seed."""
    return ["+verilator+seed+%d" % seed]


@pytest.fixture()
def native_dut(request, record_property, toffee_register_dut):
    seed = _requested_seed(request.config)
    record_property("toffee_ut_seed", seed)
    dut = DUTMainPipe(*_native_args(seed))
    toffee_register_dut(dut)
    try:
        dut.InitClock("clock")
        dut.reset.value = 1
        dut.clock.value = 0
        dut.Step(1)
        dut.reset.value = 0
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture()
def mainpipe_bundle(native_dut):
    """Checked hierarchical Toffee Bundle over the real MainPipe port surface."""
    return MainPipeBundle.bind(native_dut)


@pytest.fixture()
async def env(native_dut, mainpipe_bundle):
    """Enter the MainPipe transaction environment for one real DUT test."""
    async with MainPipeEnv(native_dut, bundle=mainpipe_bundle) as environment:
        yield environment
