"""Root pytest fixture registration for the slice1 DUT.

The native package is produced by the registered BuildToffeeDUT recipe.
Each test case receives its own DUT instance, registered with Toffee before
any clock/reset interaction, and released through Finish() on both normal
and exceptional exit paths.
"""

import os

import pytest
from toffee import Agent, Execution
from suites.cache.l2.testbenches.shared.env import IndexedClockBackend as XCommClockBackend

def _reserve_managed_waveform(request, dut) -> None:
    """Open the managed waveform before fixture reset steps advance the DUT."""
    if not request.config.getoption("toffee_ut_waveforms", default=False):
        return
    for _, plugin in request.config.pluginmanager.list_name_plugin():
        observe_native = getattr(plugin, "observe_native", None)
        if callable(observe_native) and hasattr(plugin, "waveforms"):
            observe_native(request.node, dut)
            return


@pytest.fixture
def slice1_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and release one native slice1 DUT for this test."""
    from suites.cache.l2.dut.slice1 import DUTSlice_1Dut
    seed = request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    dut = DUTSlice_1Dut(*toffee_ut_sim_args(DUTSlice_1Dut, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        _reserve_managed_waveform(request, dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        dut.InitClock("clock")
        dut.reset.Set(1)
        dut.Step(1)
        dut.reset.Set(0)
        dut.Step(1)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def slice1_random_seed(request, slice1_native_dut) -> int:
    """Expose the same requested seed used by the native Verilator fixture."""
    return int(request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1"))))


@pytest.fixture
def slice1_reference_model():
    """Yield one isolated independent oracle and clean it in all exit paths."""
    from ..model import Slice1ReferenceModel
    model = Slice1ReferenceModel()
    try:
        yield model
    finally:
        model.close()


@pytest.fixture
async def slice1_env(slice1_native_dut, ut_check):
    """Provide the sole bound transaction environment and Execution owner."""
    from ..env import Slice1Env
    from ..coverage import Slice1Coverage
    backend = XCommClockBackend(slice1_native_dut)
    coverage = Slice1Coverage()
    environment = Slice1Env(slice1_native_dut, coverage=coverage, ut_check=ut_check)
    try:
        async with Execution(
            backend,
            agents=[Agent("slice1", driver=environment.a_driver, monitors={"d": environment.d_monitor})],
        ) as execution:
            environment.attach_execution(execution)
            yield environment
    finally:
        backend.close()
