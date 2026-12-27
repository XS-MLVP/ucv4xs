"""Replay the native API smoke sequence and exercise observation faults."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.prefetch_controller.env.monitor import PrefetchMonitor
from suites.cache.l2.testbenches.prefetch_controller.transactions import DEMAND, IDLE, RESET_PREFIX, FeedbackFrame, PrefetchPlan


@pytest.mark.api
@pytest.mark.scenario("SC-DEGREE-FRAMES")
async def test_seven_event_replay(prefetch_controller_env):
    """Check actual input arrival and the first stable frame for each submitted UID."""
    feedback = FeedbackFrame(
        training=0, valid=(1, 0, 1, 0), latency=(0, 80, 65535, 160)
    )
    plan = PrefetchPlan()
    offered_uids = tuple(
        plan.submit(event) for event in (*RESET_PREFIX, IDLE, DEMAND, feedback, IDLE)
    )
    assert offered_uids == (0, 1, 2, 3, 4, 5, 6)
    replay = await prefetch_controller_env.finish(
        plan, scenario="SC-DEGREE-FRAMES", max_events=7, timeout_seconds=10
    )
    assert tuple(sample.uid for sample in replay.snapshots) == offered_uids

    # Independent facility expectation from the submitted history. Times are derived
    # from the stage 9 smoke schedule using the stage 10 relative half-tick convention.
    # Spell out the idle and training frames so the check also detects a change
    # to the API's IDLE, DEMAND or RESET_PREFIX constants.
    zeros = (0, 0, 0, 0)
    idle_frame = FeedbackFrame(0, zeros, zeros)
    demand_frame = FeedbackFrame(1, zeros, zeros)

    # Frame, reset before/after, relative low/rise/stable half-ticks, observation orders.
    timing = (
        (idle_frame, 0, 1, (0, None, 0), (1, 2)),
        (idle_frame, 1, 1, (0, 1, 1), (3, 4, 5)),
        (idle_frame, 1, 0, (2, None, 2), (6, 7)),
        (idle_frame, 0, 0, (2, 3, 3), (8, 9, 10)),
        (demand_frame, 0, 0, (4, 5, 5), (11, 12, 13)),
        (feedback, 0, 0, (6, 7, 7), (14, 15, 16)),
        (idle_frame, 0, 0, (8, 9, 9), (17, 18, 19)),
    )
    tick_start = replay.snapshots[0].before.when.tick
    for sample, (frame, reset_before, reset_after, ticks, orders) in zip(
        replay.snapshots, timing, strict=True
    ):
        before, edge, stable = sample.before, sample.edge_inputs, sample.stable
        low_tick, rise_tick, stable_tick = ticks
        assert (before.when.tick - tick_start, stable.when.tick - tick_start) == (
            low_tick, stable_tick
        ), sample.uid
        assert (before.clock, before.reset, before.feedback) == (0, reset_before, frame), sample.uid
        if rise_tick is None:
            assert sample.rise is None and edge is None, sample.uid
            assert (before.when.order, stable.when.order) == orders, sample.uid
        else:
            assert edge is not None and sample.rise == edge.when, sample.uid
            assert edge.when.tick - tick_start == rise_tick, sample.uid
            assert (before.when.order, edge.when.order, stable.when.order) == orders, sample.uid
            assert (edge.clock, edge.reset, edge.feedback) == (1, reset_after, frame), sample.uid
        assert (stable.clock, stable.reset, stable.feedback) == (
            int(rise_tick is not None), reset_after, frame
        ), sample.uid

    # P-DEGREE is an inferred, post-reset RTL2Spec characterization for this build.
    expected_degrees = {"stream": 1, "stride": 1, "berti": 1, "sms": 1, "vbop": 1, "pbop": 1}
    for sample in replay.snapshots:
        assert sample.degrees.named() == expected_degrees, sample.uid

    completion = replay.completion
    assert (
        completion.offered, completion.arrivals_checked, completion.output_frames_compared,
        completion.degree_fields_compared,
    ) == (7, 7, 7, 42)

@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(
    "channel", ("stream", "stride", "berti", "sms", "vbop", "pbop")
)
async def test_checker_rejects_degree_low_bit(prefetch_controller_env, monkeypatch, channel):
    """Flip only the actual sample's low bit after native acquisition."""
    capture = PrefetchMonitor.rising_snapshot

    async def flip_low_bit(monitor, uid, before):
        observed = await capture(monitor, uid, before)
        if uid == 3:
            changed = replace(observed.degrees, **{channel: 0})
            return replace(observed, degrees=changed)
        return observed

    monkeypatch.setattr(PrefetchMonitor, "rising_snapshot", flip_low_bit)
    with pytest.raises(ScoreboardMismatch, match=channel):
        await prefetch_controller_env.replay((*RESET_PREFIX, DEMAND), max_events=4, timeout_seconds=10)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_rejects_missing_degree_field(prefetch_controller_env, monkeypatch):
    """Drop one observed name while leaving the clock, inputs and other names intact."""
    capture = PrefetchMonitor.rising_snapshot

    async def omit_pbop(monitor, uid, before):
        observed = await capture(monitor, uid, before)
        if uid == 3:
            fields = observed.degrees.named()
            del fields["pbop"]
            return replace(observed, degrees=SimpleNamespace(named=lambda: fields))
        return observed

    monkeypatch.setattr(PrefetchMonitor, "rising_snapshot", omit_pbop)
    with pytest.raises(ScoreboardMismatch, match="pbop"):
        await prefetch_controller_env.replay((*RESET_PREFIX, DEMAND), max_events=4, timeout_seconds=10)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checker_rejects_wrong_feedback_valid(prefetch_controller_env, monkeypatch):
    """Reject a single changed valid bit at the actual edge even when degrees agree."""
    capture = PrefetchMonitor.rising_snapshot

    async def flip_lane_two_valid(monitor, uid, before):
        observed = await capture(monitor, uid, before)
        if uid == 3:
            inputs = observed.edge_inputs
            frame = replace(inputs.feedback, valid=(1, 0, 0, 0))
            return replace(observed, edge_inputs=replace(inputs, feedback=frame))
        return observed

    monkeypatch.setattr(PrefetchMonitor, "rising_snapshot", flip_lane_two_valid)
    frame = FeedbackFrame(1, (1, 0, 1, 0), (40, 80, 120, 160))
    with pytest.raises(ScoreboardMismatch, match="valid"):
        await prefetch_controller_env.replay((*RESET_PREFIX, frame), max_events=4, timeout_seconds=10)
