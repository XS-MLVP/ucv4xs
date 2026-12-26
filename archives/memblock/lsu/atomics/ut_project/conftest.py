"""Root pytest fixture registration for the AtomicsUnit verification project."""

import pytest
from toffee import Execution, XCommClockBackend

from ut_project.coverage_runtime import CoverageTracker
from ut_project.dut.AtomicsUnit import DUTAtomicsUnit
from ut_project.env import AtomicsUnitEnv


@pytest.fixture(name="native_dut")
def native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own, register, and release one real AtomicsUnit DUT per test case."""
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTAtomicsUnit(*toffee_ut_sim_args(DUTAtomicsUnit, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture(name="env")
async def env(request, native_dut, ut_check):
    """Provide the single owned Execution and transaction environment.

    Release order: SamplingMonitor/Execution -> Backend -> DUT (native_dut).
    """
    dut = native_dut
    backend = XCommClockBackend(dut.GetXClock())
    env_obj = AtomicsUnitEnv(dut, ut_check=ut_check)
    try:
        async with Execution(backend, drivers=[env_obj.driver]) as execution:
            dut.InitClock("clock")
            env_obj.attach_execution(execution)
            await env_obj.reset()
            async with env_obj.monitor.start(execution):
                env_obj._monitor_active = True
                is_selftest = (
                    request.node.get_closest_marker("selftest") is not None
                    or request.node.get_closest_marker("envcheck") is not None
                )
                if not is_selftest:
                    env_obj.attach_coverage(CoverageTracker())
                try:
                    yield env_obj
                finally:
                    env_obj._monitor_active = False
    finally:
        backend.close()
