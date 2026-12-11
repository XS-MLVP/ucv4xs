"""Fixed-vector and error-rule controls for the native window oracle."""

import pytest

from suites.soc.mbist.testbenches.l2_slice2_pipeline.transactions import IDLE_COMMAND, IDLE_INPUTS, Outputs


@pytest.mark.selftest
@pytest.mark.modelcheck
async def test_reference_model_known_windows(l2_slice2_pipeline_reference_model, l2_slice2_pipeline_env, record_property):
    """Compare fixed clock coordinates with the model and the native checker path."""
    idle = Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, None)
    # Frozen coordinates from the stage 10 facility contract, in native half-ticks.
    # Columns are phase, half-tick, (rising-edge index, clock level), and reset.
    fixed = (
        ("PRE", 3, (2, 0), 0),
        ("POST", 4, (2, 1), 0),
        ("MID", 5, (2, 0), 0),
        ("ASSERT", 5, (2, 0), 1),
        ("RELEASE", 5, (2, 0), 0),
        ("PRE", 5, (3, 0), 0),
        ("POST", 6, (3, 1), 0),
    )
    predictions = tuple(l2_slice2_pipeline_reference_model(phase, tick) for phase, tick, _, _ in fixed)
    record_property("fixed_model_positions", tuple(
        (phase, tick, position) for (phase, tick, _, _), position in zip(fixed, predictions, strict=True)
    ))
    assert predictions == tuple(position for _, _, position, _ in fixed)

    async with l2_slice2_pipeline_env as agent:
        pre, post = await agent.cycle(IDLE_INPUTS, before=idle, after=idle)
        mid = await agent.inter_edge(IDLE_INPUTS, expected=idle)
        asserted = await agent.set_reset(True, expected=idle)
        released = await agent.set_reset(False, expected=idle)
        next_pre, next_post = await agent.cycle(IDLE_INPUTS, before=idle, after=idle)

    frames = (pre, post, mid, asserted, released, next_pre, next_post)
    observed = tuple((frame.phase, frame.timestamp >> 32, frame.edge, frame.reset) for frame in frames)
    record_property("native_windows", observed)
    assert observed == tuple((phase, tick, edge, reset) for phase, tick, (edge, _), reset in fixed)
    assert tuple(frame.ordinal for frame in frames) == tuple(range(1, 8))
    assert all(earlier.timestamp < later.timestamp for earlier, later in zip(frames, frames[1:]))


@pytest.mark.selftest
@pytest.mark.modelcheck
async def test_reference_model_rejects_completed_edge_for_pre(
    l2_slice2_pipeline_reference_model, l2_slice2_pipeline_env, l2_slice2_pipeline_native_dut, monkeypatch, record_property,
):
    """Use the completed-edge rule for PRE and require the real checker to reject it."""
    from suites.soc.mbist.testbenches.l2_slice2_pipeline import checker
    from suites.soc.mbist.testbenches.l2_slice2_pipeline.env import open_environment

    assert l2_slice2_pipeline_reference_model("MID", 3) == (1, 0)
    assert l2_slice2_pipeline_reference_model("PRE", 3) == (2, 0)

    def completed_edge_rule(phase, half_tick):
        model_phase = "MID" if phase == "PRE" else phase
        return l2_slice2_pipeline_reference_model(model_phase, half_tick)

    assert completed_edge_rule("PRE", 3) == (1, 0)
    idle = Outputs(IDLE_COMMAND, IDLE_COMMAND, 0, None)
    with monkeypatch.context() as patch:
        patch.setattr(checker, "window_clock_position", completed_edge_rule)
        async with l2_slice2_pipeline_env as agent:
            mid = await agent.inter_edge(IDLE_INPUTS, expected=idle)
            assert (mid.phase, mid.timestamp >> 32, mid.edge) == ("MID", 3, 1)
            record_property("valid_completed_edge_window", ("MID", 3, 1))
            with pytest.raises(
                AssertionError, match="^PRE at native half-tick 3 expected edge 1, observed 2$",
            ) as rejection:
                await agent.cycle(IDLE_INPUTS, before=idle, after=idle)
            assert agent.failed
            record_property("rejected_pre_rule", str(rejection.value))

    # Both the mutation and the failed environment are scoped to this case.
    assert checker.window_clock_position is l2_slice2_pipeline_reference_model
    async with open_environment(l2_slice2_pipeline_native_dut):
        after_reclaim = (l2_slice2_pipeline_native_dut.GetXClock().GetHalfTick(), l2_slice2_pipeline_native_dut.clock.String())
        assert after_reclaim == (3, "0")
        record_property("after_reclaim", after_reclaim)


@pytest.mark.selftest
@pytest.mark.modelcheck
def test_reference_model_rejects_post_on_low_half_tick(l2_slice2_pipeline_reference_model, record_property):
    """Reject a POST coordinate one half-tick before the valid rising window."""
    assert l2_slice2_pipeline_reference_model("POST", 4) == (2, 1)
    with pytest.raises(
        AssertionError, match="^POST requires a native rising half-tick, got 3$",
    ) as rejection:
        l2_slice2_pipeline_reference_model("POST", 3)
    record_property("rejected_post_phase", str(rejection.value))
