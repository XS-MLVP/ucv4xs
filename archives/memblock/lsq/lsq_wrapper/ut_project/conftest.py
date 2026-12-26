"""Shared pytest fixtures for the LsqWrapper ToffeeUT project.

The native package under `dut/LsqWrapper` is compiled from the operator-supplied
RTL (`LsqWrapper/LsqWrapper.sv` plus `LsqWrapper/filelist.f`). Every test owns
its own real native DUT instance, registers it before reset or stimulus, and
releases it on both normal and failing exit paths.

Release order per test: environment components/Execution, then clock backend,
then native DUT.
"""

import pytest
from toffee import Execution

from ut_project.dut.LsqWrapper import DUTLsqWrapper
from ut_project.env import (
    LsqWrapperEnv,
    LsqWrapperPorts,
    create_backend_and_components,
)


@pytest.fixture
def native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and always finish this test's real native DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    sim_args = (f"+verilator+seed+{seed}",) if seed is not None else ()
    dut = DUTLsqWrapper(*toffee_ut_sim_args(DUTLsqWrapper, *sim_args))
    try:
        toffee_register_dut(dut)
        if seed is not None:
            request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut, ut_check):
    """Provide one active, clocked LsqWrapper environment for a real case.

    The fixture owns the single XCommClockBackend and Execution for the test.
    Input driving, pre/post-edge sampling monitors and comparison/coverage
    adapter all share this Execution. Teardown exits the Execution/components,
    closes the backend, and only then lets `native_dut` call `dut.Finish()`.
    """
    ports = LsqWrapperPorts(native_dut)
    environment = LsqWrapperEnv(native_dut, ports, ut_check)
    backend, drivers, monitors = create_backend_and_components(native_dut, environment)
    try:
        async with Execution(
            backend,
            drivers=drivers,
            monitors=monitors,
        ) as execution:
            environment.attach_execution(execution)
            yield environment
    finally:
        backend.close()
