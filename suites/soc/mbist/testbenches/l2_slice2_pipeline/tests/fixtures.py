"""Register per-case fixtures for the native DUT and its reference properties."""

import os

import pytest


@pytest.fixture(scope="function")
def l2_slice2_pipeline_reference_model():
    """Provide the stateless clock-window property with no DUT dependency."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.model import window_clock_position

    return window_clock_position


@pytest.fixture(scope="function")
def l2_slice2_pipeline_leaf_model():
    """Provide the explicit stateful leaf oracle; callers supply reset history."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.model import ReferenceModel

    return ReferenceModel


@pytest.fixture
def l2_slice2_pipeline_toffee_seed(pytestconfig):
    """Read the seed option registered by the ToffeeUT runner."""
    seed = pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    return 1 if seed is None else int(seed)


@pytest.fixture
def l2_slice2_pipeline_native_dut(toffee_register_dut, l2_slice2_pipeline_toffee_seed, request):
    """Register a fresh seeded DUT before advancing its simulation."""
    from suites.soc.mbist.dut.l2_slice2_pipeline import DUTL2Slice_2Dut
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.bundle import initialize_idle_dut

    seed_argument = f"+verilator+seed+{l2_slice2_pipeline_toffee_seed}"
    argv = ["l2_slice2_pipeline", seed_argument]
    dut = DUTL2Slice_2Dut(argv)
    try:
        request.node.user_properties.append(("constructor_seed_argument", argv[1]))
        request.node.user_properties.append(("toffee_ut_seed", l2_slice2_pipeline_toffee_seed))
        toffee_register_dut(dut)
        initialize_idle_dut(dut)
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
def l2_slice2_pipeline_env(l2_slice2_pipeline_native_dut, request):
    """Provide the context that scenarios enter to use the typed agent."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env import open_agent

    functional_coverage = request.node.get_closest_marker("selftest") is None
    return open_agent(l2_slice2_pipeline_native_dut, functional_coverage=functional_coverage)
