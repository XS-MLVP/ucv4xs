"""Function-scoped fixtures for native RTL and the independent model."""

from __future__ import annotations

import os

import pytest



def pytest_configure(config):
    config.addinivalue_line("markers", "modelcheck: independent reference model controls")
    config.addinivalue_line("markers", "idle_startup: evaluate idle inputs before asserting reset")


@pytest.fixture
def spec_miss_a_buffer_reference_model():
    """Provide fresh local history without allocating a native DUT or coverage."""
    from suites.cache.l2.testbenches.spec_miss_a_buffer.model import ReferenceModel

    return ReferenceModel(slice_id=0)


@pytest.fixture
def spec_miss_a_buffer_specmiss_seed(pytestconfig):
    """Use the managed seed for both the native constructor and stimulus."""
    return pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))


@pytest.fixture
def spec_miss_a_buffer_native_dut(toffee_register_dut, spec_miss_a_buffer_specmiss_seed, record_property, request):
    """Register before reset so even the first simulator step is attributed."""
    from suites.cache.l2.dut.spec_miss_a_buffer import DUTSpecMissABufferDut
    from suites.cache.l2.testbenches.spec_miss_a_buffer.env import reset_native
    dut = DUTSpecMissABufferDut(["spec_miss_a_buffer", f"+verilator+seed+{spec_miss_a_buffer_specmiss_seed}"])
    try:
        toffee_register_dut(dut)
        # The case-evidence plugin records the declared constructor seed from
        # this pytest property. It cannot report the simulator's effective seed.
        record_property("toffee_ut_seed", spec_miss_a_buffer_specmiss_seed)
        idle_startup = request.node.get_closest_marker("idle_startup") is not None
        reset_native(dut, initially_in_reset=not idle_startup)
        yield dut
    finally:
        dut.Finish()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    if report.when == "call":
        item.specmiss_call_report = report
    return report


@pytest.fixture
async def spec_miss_a_buffer_env(spec_miss_a_buffer_native_dut, request):
    """Provide one isolated transaction environment for each native test case."""
    from suites.cache.l2.testbenches.spec_miss_a_buffer.env.agent import SpecMissEnvironment

    selftest = request.node.get_closest_marker("selftest") is not None
    slice_id = getattr(request, "param", 0)
    async with SpecMissEnvironment(spec_miss_a_buffer_native_dut, slice_id=slice_id, selftest=selftest) as bench:
        yield bench
        report = getattr(request.node, "specmiss_call_report", None)
        if report is not None and report.passed and not selftest:
            bench.verify_finish()
