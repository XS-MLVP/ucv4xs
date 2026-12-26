"""Shared pytest fixtures for the SbufferData unit-test project.

The root conftest.py is the single fixture registration point. Each test gets
its own real native DUT instance built by BuildToffeeDUT from
SbufferData/SbufferData.sv; the instance is registered before the environment
drives reset or advances simulation and is always released on normal or error
exit. The env fixture owns the clocked Execution, unique input driver, output
sampling monitor, independent model/checker and coverage model.
"""

import sys
from pathlib import Path

import pytest
from toffee import Execution, XCommClockBackend

_WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
if str(_WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(_WORKSPACE_ROOT))

from ut_project.coverage import build_coverage
from ut_project.dut.SbufferData import DUTSbufferData
from ut_project.env import (
    SbufferDataDriver,
    SbufferDataEnv,
    SbufferDataPorts,
    build_output_monitor,
)


@pytest.fixture(name="native_dut")
def native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register, yield, and always finish this test's real DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    sim_args = tuple()
    if seed is not None:
        sim_args = (f"+verilator+seed+{seed}",)
    dut = DUTSbufferData(*toffee_ut_sim_args(DUTSbufferData, *sim_args))
    try:
        toffee_register_dut(dut)
        if seed is not None:
            request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut, ut_check):
    """Provide the public SbufferData transaction environment for one case."""
    ports = SbufferDataPorts(native_dut)
    driver = SbufferDataDriver(ports)
    monitor = build_output_monitor(ports)
    backend = XCommClockBackend(native_dut.GetXClock())
    execution = Execution(backend, drivers=[driver], monitors=[monitor])
    environment = SbufferDataEnv(
        native_dut,
        ports,
        driver,
        monitor,
        ut_check=ut_check,
        coverage=build_coverage(),
    )
    entered = False
    try:
        await execution.__aenter__()
        entered = True
        yield environment
    finally:
        cleanup_errors = []
        try:
            await environment.aclose()
        except BaseException as error:
            cleanup_errors.append(error)
        if entered:
            try:
                await execution.__aexit__(None, None, None)
            except BaseException as error:
                cleanup_errors.append(error)
        try:
            backend.close()
        except BaseException as error:
            cleanup_errors.append(error)
        if cleanup_errors:
            raise cleanup_errors[0]
