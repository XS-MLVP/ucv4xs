"""Provide independent model and registered native fixtures for each case."""

import os

import pytest


@pytest.fixture(scope="function")
def l2_slice1_pipeline_pipeline_model():
    """Start a new input history at the model's reset-to-idle cut point."""
    from suites.soc.mbist.testbenches.l2_slice1_pipeline.model import PipelineModel

    return PipelineModel()


@pytest.fixture
def l2_slice1_pipeline_native_dut(pytestconfig, toffee_register_dut, request):
    """Create, register, and reset a fresh Picker DUT for one case."""
    from suites.soc.mbist.dut.l2_slice1_pipeline import DUTL2Slice_1Dut
    from suites.soc.mbist.testbenches.l2_slice1_pipeline.env import reset_to_idle

    requested_seed = pytestconfig.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1")))
    seed = 1 if requested_seed is None else int(requested_seed)
    argv = [f"+verilator+seed+{seed}"]
    dut = DUTL2Slice_1Dut(argv)
    try:
        dut.toffee_ut_seed = seed
        toffee_register_dut(dut)
        request.node.user_properties.extend((
            ("toffee_ut_seed", seed),
            ("runner_seed_option", requested_seed),
            ("native_constructor_argv", argv[0]),
        ))
        startup = getattr(request, "param", "released")
        if startup not in ("released", "asserted"):
            raise ValueError(f"Unknown reset startup mode {startup!r}")
        request.node.user_properties.append(("reset_startup", startup))
        reset_to_idle(dut, start_asserted=startup == "asserted")
        yield dut
    finally:
        dut.Finish()


@pytest.fixture
async def l2_slice1_pipeline_env(l2_slice1_pipeline_native_dut, request):
    """Bind one native transaction environment for the duration of the case."""
    from suites.soc.mbist.testbenches.l2_slice1_pipeline.env.agent import PipelineAgent

    capture = request.node.get_closest_marker("selftest") is None
    async with PipelineAgent.open(l2_slice1_pipeline_native_dut, capture=capture) as agent:
        yield agent
