"""Root pytest fixture registration for the ExceptionInfoGen ToffeeUT project."""

import pytest

from ut_project.dut.ExceptionInfoGen import DUTExceptionInfoGen
from ut_project.env import ExceptionInfoGenEnv


@pytest.fixture(name="native_dut")
def native_dut_fixture(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and release this test's real ExceptionInfoGen DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTExceptionInfoGen(*toffee_ut_sim_args(DUTExceptionInfoGen, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(native_dut, ut_check):
    """Provide the transaction-level environment; release Execution/Backend before DUT."""
    async with ExceptionInfoGenEnv(native_dut, ut_check=ut_check) as environment:
        yield environment
