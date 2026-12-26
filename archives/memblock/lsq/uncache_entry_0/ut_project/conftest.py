"""Root pytest fixture registration for the UncacheEntry verification project."""

import pytest

try:
    from ut_project.dut.UncacheEntry import DUTUncacheEntry
    from ut_project.env import UncacheEntryEnv
    from ut_project.coverage import UncacheEntryCoverage
except ImportError:  # pragma: no cover - depends on pytest invocation root
    from dut.UncacheEntry import DUTUncacheEntry
    from env import UncacheEntryEnv
    from coverage import UncacheEntryCoverage


@pytest.fixture(name="native_dut")
def native_dut(request, toffee_register_dut, toffee_ut_sim_args):
    """Create, register and always release this test's real UncacheEntry DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    dut = DUTUncacheEntry(*toffee_ut_sim_args(DUTUncacheEntry, f"+verilator+seed+{seed}"))
    try:
        toffee_register_dut(dut)
        request.node.user_properties.append(("toffee_ut_seed", seed))
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def env(request, native_dut, ut_check):
    """Provide the public transaction environment for one real case."""
    coverage = None if request.node.get_closest_marker("selftest") else UncacheEntryCoverage()
    environment = UncacheEntryEnv(
        native_dut,
        ut_check,
        coverage=coverage,
    )
    try:
        async with environment.run() as active:
            yield active
    finally:
        environment.close()
