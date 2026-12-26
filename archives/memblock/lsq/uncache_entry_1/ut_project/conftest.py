"""Root pytest fixtures for the UncacheEntry_1 ToffeeUT project."""

import pytest

from toffee import Execution, XCommClockBackend
from ut_project.dut.UncacheEntry_1 import DUTUncacheEntry_1
from ut_project.env import UncacheEntryEnv


@pytest.fixture
def native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Build the current RTL package DUT, register it, and release it on every exit path."""
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTUncacheEntry_1(*toffee_ut_sim_args(DUTUncacheEntry_1, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut, ut_check):
    """Provide the single transaction environment backed by the real DUT.

    The fixture owns one backend and one Execution, registers the output
    SamplingMonitor with that Execution, and releases components before the
    backend and the per-case native DUT fixture release the hardware instance.
    """
    native_dut.InitClock("clock")
    backend = XCommClockBackend(native_dut.GetXClock())
    environment = UncacheEntryEnv(native_dut, ut_check)
    try:
        async with Execution(backend, monitors=[environment.monitor]) as execution:
            environment.attach(execution)
            try:
                yield environment
            finally:
                await environment.aclose()
    finally:
        backend.close()
