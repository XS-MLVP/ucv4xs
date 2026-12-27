"""Exercise the fixture and checker with real native observations and single faults."""

from dataclasses import replace

import pytest

from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.prefetch_controller.checker import PrefetchChecker
from suites.cache.l2.testbenches.prefetch_controller.coverage import PrefetchCoverage
from suites.cache.l2.testbenches.prefetch_controller.env.monitor import PrefetchMonitor
from suites.cache.l2.testbenches.prefetch_controller.model import plan_obligations
from suites.cache.l2.testbenches.prefetch_controller.transactions import (
    DEGREE_NAMES, DEMAND, IDLE, RESET_PREFIX, FeedbackFrame, PrefetchPlan, ResetTransition,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]
MIXED = FeedbackFrame(training=1, valid=(1, 0, 1, 0), latency=(40, 80, 120, 160))
PLAN = (*RESET_PREFIX, MIXED, IDLE, IDLE, ResetTransition(True), ResetTransition(False), MIXED)
SCENARIO = "SC-FEEDBACK-MASK"


async def test_checked_replay_observes_async_reset_and_all_channels(prefetch_controller_env, monkeypatch):
    local_groups = {}
    open_window = PrefetchCoverage.window

    def record_window(coverage, scenario):
        local_groups.update(coverage.groups)
        return open_window(coverage, scenario)

    monkeypatch.setattr(PrefetchCoverage, "window", record_window)
    replay = await prefetch_controller_env.replay(PLAN, scenario=SCENARIO)
    points = local_groups["completion"].report()["points"]
    completion = points["compared_window"] if isinstance(points, dict) else next(
        point for point in points if point["name"] == "compared_window"
    )
    assert completion["counts"][SCENARIO] == 1
    assert replay.completion.offered == len(PLAN)
    assert replay.completion.arrivals_checked == len(PLAN)
    assert replay.completion.output_frames_compared == len(PLAN)
    assert replay.completion.degree_fields_compared == 6 * len(PLAN)
    assert tuple(frame.uid for frame in replay.snapshots) == tuple(range(len(PLAN)))

    mixed = replay.snapshots[3]
    assert mixed.before.feedback == mixed.stable.feedback == MIXED
    assert mixed.rise.tick == mixed.before.when.tick + 1 == mixed.stable.when.tick
    assert (mixed.before.clock, mixed.stable.clock) == (0, 1)
    assert mixed.degrees.named() == dict.fromkeys(DEGREE_NAMES, 1)
    asserted, released = replay.snapshots[6:8]
    assert (asserted.before.reset, asserted.stable.reset) == (0, 1)
    assert (released.before.reset, released.stable.reset) == (1, 0)
    assert asserted.rise is released.rise is None
    assert asserted.stable.when.tick == released.stable.when.tick
    assert asserted.stable.when.order < released.stable.when.order


@pytest.mark.parametrize("channel", DEGREE_NAMES)
async def test_checker_rejects_wrong_degree_in_each_named_channel(prefetch_controller_env, monkeypatch, channel):
    capture = PrefetchMonitor.rising_snapshot

    async def bad_degree(monitor, uid, before):
        observed = await capture(monitor, uid, before)
        if uid == 3:
            observed = replace(observed, degrees=replace(observed.degrees, **{channel: 3}))
        return observed

    monkeypatch.setattr(PrefetchMonitor, "rising_snapshot", bad_degree)
    with pytest.raises(ScoreboardMismatch, match=channel):
        await prefetch_controller_env.replay(PLAN, scenario=SCENARIO)


@pytest.mark.parametrize(
    ("fault", "reason"),
    [
        ("missing", "uid=3: missing or invalid monitor snapshot"),
        ("duplicate", "duplicate snapshot uid=2; next uid=3"),
        ("phase", "uid=3: invalid sampling phase"),
    ],
)
async def test_invalid_observation_cannot_complete(prefetch_controller_env, monkeypatch, fault, reason):
    capture = PrefetchMonitor.rising_snapshot

    async def bad_snapshot(monitor, uid, before):
        observed = await capture(monitor, uid, before)
        if uid != 3:
            return observed
        if fault == "missing":
            return None
        if fault == "duplicate":
            return replace(observed, uid=uid - 1)
        return replace(observed, rise=replace(observed.rise, tick=observed.rise.tick + 1))

    monkeypatch.setattr(PrefetchMonitor, "rising_snapshot", bad_snapshot)
    with pytest.raises(AssertionError, match=reason):
        await prefetch_controller_env.replay(PLAN, scenario=SCENARIO)


@pytest.mark.parametrize("sample", ("before", "edge_inputs"))
async def test_checker_rejects_wrong_invalid_lane_payload(prefetch_controller_env, monkeypatch, sample):
    capture = PrefetchMonitor.rising_snapshot

    async def wrong_payload(monitor, uid, before):
        observed = await capture(monitor, uid, before)
        if uid != 3:
            return observed
        captured = getattr(observed, sample)
        frame = replace(captured.feedback, latency=(40, 0, 120, 160))
        return replace(observed, **{sample: replace(captured, feedback=frame)})

    monkeypatch.setattr(PrefetchMonitor, "rising_snapshot", wrong_payload)
    with pytest.raises(ScoreboardMismatch, match="latency"):
        await prefetch_controller_env.replay(PLAN, scenario=SCENARIO)


async def test_checker_reports_unsettled_final_obligations(prefetch_controller_env):
    replay = await prefetch_controller_env.replay(PLAN)
    checker = PrefetchChecker(plan_obligations(PLAN))
    for observed in replay.snapshots[:-1]:
        checker.observe(observed)

    with pytest.raises(AssertionError, match=r"missing arrivals \[8\], missing degree comparisons \[8\]"):
        checker.finish()

    checker.observe(replay.snapshots[-1])
    assert checker.finish() == replay.completion


async def test_budget_rejects_plan_before_replaying(prefetch_controller_env):
    with pytest.raises(ValueError, match="budget is 8"):
        await prefetch_controller_env.replay(PLAN, max_events=8)
    assert (await prefetch_controller_env.replay(PLAN, max_events=9)).completion.offered == 9


@pytest.mark.parametrize(
    ("fields", "error", "message"),
    [
        ({"latency": None}, TypeError, "latency"),
        ({"latency": (40, 80, 120)}, ValueError, "four lane values"),
        ({"latency": (0, 65536, 120, 160)}, ValueError, "lane 1 latency"),
        ({"latency": (0, 80, 120, -1)}, ValueError, "lane 3 latency"),
        ({"latency": (0, 80, 120, "X")}, ValueError, "lane 3 latency"),
        ({"valid": (1, 2, 1, 0)}, ValueError, "lane 1 valid"),
        ({"training": 2}, ValueError, "training"),
        ({"extra": 0}, TypeError, "extra"),
    ],
)
def test_feedback_frame_rejects_invalid_fields(fields, error, message):
    complete = {"training": 1, "valid": (1, 0, 1, 0), "latency": (40, 80, 120, 160)}
    with pytest.raises(error, match=message):
        FeedbackFrame(**(complete | fields))


def test_feedback_frame_requires_all_fields():
    with pytest.raises(TypeError, match="latency"):
        FeedbackFrame(training=1, valid=(1, 0, 1, 0))


async def test_finish_observes_only_the_queued_events(prefetch_controller_env):
    plan = PrefetchPlan()
    assert plan.submit(RESET_PREFIX[0]) == 0
    with pytest.raises(ValueError, match="event 1: public reset prefix is missing"):
        await prefetch_controller_env.finish(plan)
    assert plan.submit(RESET_PREFIX[1]) == 1
    assert plan.submit(RESET_PREFIX[2]) == 2
    with pytest.raises(TypeError, match="event 3: expected FeedbackFrame or ResetTransition"):
        plan.submit({"training": 1})

    feedback = FeedbackFrame(training=0, valid=(1, 0, 1, 0), latency=(0, 80, 65535, 160))
    assert plan.submit(IDLE) == 3
    assert plan.submit(DEMAND) == 4
    assert plan.submit(feedback) == 5
    assert plan.submit(IDLE) == 6

    result = await prefetch_controller_env.finish(plan, max_events=7)
    assert tuple(sample.uid for sample in result.snapshots) == tuple(range(7))
    assert tuple(sample.uid for sample in result.snapshots if sample.rise is None) == (0, 2)
    assert tuple(sample.edge_inputs.feedback for sample in result.snapshots if sample.rise) == (
        IDLE, IDLE, DEMAND, feedback, IDLE,
    )
    assert tuple(sample.edge_inputs.reset for sample in result.snapshots if sample.rise) == (
        1, 0, 0, 0, 0,
    )
    completion = result.completion
    assert completion.offered == completion.arrivals_checked == completion.output_frames_compared == 7
    assert completion.degree_fields_compared == 42
