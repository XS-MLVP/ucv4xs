"""Register per-case fixtures for the native DUT and its reference properties."""

import os
import pytest


@pytest.fixture(scope="function")
def l2_slice2_pipeline_reference_model():
    """Provide the stateless window oracle with no DUT dependency or cleanup."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.model import window_clock_position

    return window_clock_position


@pytest.fixture
def l2_slice2_pipeline_toffee_seed(pytestconfig):
    """Read the seed option registered by the ToffeeUT runner."""
    seed = int(os.environ.get("UCV_SEED", "1"))
    return 1 if seed is None else int(seed)


@pytest.fixture
def l2_slice2_pipeline_native_dut(toffee_register_dut, l2_slice2_pipeline_toffee_seed, request, tmp_path):
    """Register a fresh seeded DUT before advancing its simulation."""
    from suites.soc.mbist.dut.l2_slice2_pipeline import DUTL2Slice_2Dut
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env.bundle import initialize_idle_dut

    seed_argument = f"+verilator+seed+{l2_slice2_pipeline_toffee_seed}"
    argv = ["l2_slice2_pipeline", seed_argument]
    dut = DUTL2Slice_2Dut(argv)
    dut.dut.SetWaveform(str(tmp_path / "l2_slice2_pipeline.fst"))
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
