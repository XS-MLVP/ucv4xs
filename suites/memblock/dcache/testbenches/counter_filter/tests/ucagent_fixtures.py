import pytest

from suites.memblock.dcache.testbenches.counter_filter.coverage.ucagent import CounterFilterCoverage
from suites.memblock.dcache.testbenches.shared.env.ucagent_native import ucagent_native_class
from suites.memblock.dcache.testbenches.counter_filter.env.ucagent import CounterFilterEnv


@pytest.fixture
def uca_counter_filter_native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Own and register this test's real CounterFilter DUT before reset or drive."""
    DUTCounterFilter = ucagent_native_class('counter_filter')
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTCounterFilter(*toffee_ut_sim_args(DUTCounterFilter, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def uca_counter_filter_env(uca_counter_filter_native_dut, ut_check):
    """Provide the public transaction environment for one real CounterFilter case."""
    coverage = CounterFilterCoverage()
    cf_env = CounterFilterEnv(uca_counter_filter_native_dut, coverage, ut_check)
    try:
        yield cf_env
    finally:
        cf_env.close()
