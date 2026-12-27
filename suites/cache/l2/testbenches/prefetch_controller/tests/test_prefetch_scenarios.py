"""Native leaf replays for the active port histories in the verification spec.

The parent producer's permitted histories remain under OPEN-PROTOCOL-01 and
OPEN-PARENT-BINDING. All stimuli are expressed as public semantic transactions.
P-DEGREE's six 01 values characterize this reset-start build. Internal arithmetic,
window decisions and consumer behavior retain their existing OPEN obligations.
"""

import os

from random import Random

import pytest

from suites.cache.l2.testbenches.prefetch_controller.transactions import (
    DEMAND, IDLE, RESET_PREFIX, FeedbackFrame, PrefetchPlan, ResetTransition,
)


DEGREES_AFTER_RESET = {"stream": 1, "stride": 1, "berti": 1, "sms": 1, "vbop": 1, "pbop": 1}
BASE_LATENCY = (40, 80, 120, 160)


def _feedback(training, mask, latency=BASE_LATENCY):
    return FeedbackFrame(training, tuple((mask >> lane) & 1 for lane in range(4)), latency)


def _assert_inputs(sample, uid, phase, tick, order, clock, reset, frame):
    assert (sample.when.tick, sample.when.order, sample.clock, sample.reset) == (
        tick, order, clock, reset
    ), f"uid={uid} {phase}"
    observed = sample.feedback
    assert observed.training == frame.training, f"uid={uid} {phase} training"
    for lane in range(4):
        assert (observed.valid[lane], observed.latency[lane]) == (
            frame.valid[lane], frame.latency[lane]
        ), f"uid={uid} {phase} lane={lane} (valid, raw latency)"


async def _replay(prefetch_controller_env, scenario, history, timeout_seconds=10):
    """Use the official checker and coverage, then cross-check the public schedule."""
    events = (*RESET_PREFIX, *history)
    assert events[:3] == (
        ResetTransition(True), FeedbackFrame(0, (0, 0, 0, 0), (0, 0, 0, 0)), ResetTransition(False)
    )
    plan = PrefetchPlan()
    uids = tuple(plan.submit(event) for event in events)
    assert uids == tuple(range(len(events)))
    result = await prefetch_controller_env.finish(
        plan, scenario=scenario, max_events=len(events), timeout_seconds=timeout_seconds
    )
    assert tuple(snapshot.uid for snapshot in result.snapshots) == uids

    first = result.snapshots[0].before.when
    low_tick, order, reset = first.tick, first.order, 0
    staged = FeedbackFrame(0, (0, 0, 0, 0), (0, 0, 0, 0))
    for sample, event in zip(result.snapshots, events, strict=True):
        uid = sample.uid
        rising = isinstance(event, FeedbackFrame)
        if rising:
            staged = event
        _assert_inputs(sample.before, uid, "low", low_tick, order, 0, reset, staged)
        if rising:
            edge = sample.edge_inputs
            assert edge is not None and sample.rise == edge.when, f"uid={uid}: missing effective edge"
            _assert_inputs(edge, uid, "rise", low_tick + 1, order + 1, 1, reset, staged)
            stable_tick, stable_order = low_tick + 1, order + 2
            low_tick += 2
        else:
            assert sample.rise is None and sample.edge_inputs is None, f"uid={uid}: spurious edge"
            reset = int(event.asserted)
            stable_tick, stable_order = low_tick, order + 1
        _assert_inputs(sample.stable, uid, "stable", stable_tick, stable_order, int(rising), reset, staged)
        assert sample.degrees.named() == DEGREES_AFTER_RESET, f"uid={uid}: stable degree frame"
        order = stable_order + 1

    completion = result.completion
    count = len(events)
    assert (completion.offered, completion.arrivals_checked, completion.output_frames_compared,
            completion.degree_fields_compared) == (count, count, count, 6 * count)
    return result.snapshots[3:]


def _edges(snapshots):
    return tuple(sample.edge_inputs for sample in snapshots if sample.edge_inputs is not None)


def _high_edges(edges):
    return tuple(i for i, edge in enumerate(edges, 1) if not edge.reset and edge.feedback.training)


@pytest.mark.scenario("SC-RESET-START")
async def test_reset_start(prefetch_controller_env):
    """Observe the three startup reset phases and two subsequent normal edges."""
    tail = await _replay(prefetch_controller_env, "SC-RESET-START", (IDLE, IDLE))
    assert tuple((edge.reset, edge.feedback.training) for edge in _edges(tail)) == ((0, 0), (0, 0))


RESET_HIGH_FRAMES = {
    "one-empty": (DEMAND,),
    "one-lane0-320": (_feedback(1, 1, (320, 0, 0, 0)),),
    "two-last-empty": (_feedback(1, 1, (320, 0, 0, 0)), DEMAND),
}


async def _check_reset_window(prefetch_controller_env, scenario, mode):
    assert_reset, release_reset = ResetTransition(True), ResetTransition(False)
    if mode in RESET_HIGH_FRAMES:
        high_frames = RESET_HIGH_FRAMES[mode]
        history = (DEMAND,) * 255 + (assert_reset, *high_frames, release_reset) + (DEMAND,) * 257
        reset_high_edges = tuple(range(256, 256 + len(high_frames)))
        resume = 256 + len(high_frames)
    else:
        last_before_reset = _feedback(1, 1, (320, 0, 0, 0))
        pulse = (assert_reset, release_reset) if mode == "async-only" else ()
        tail_edges = 257 if pulse else 258
        history = (DEMAND,) * 254 + (last_before_reset, *pulse) + (DEMAND,) * tail_edges
        reset_high_edges = ()
        resume = 256

    snapshots = await _replay(prefetch_controller_env, scenario, history)
    edges = _edges(snapshots)
    assert tuple(i for i, edge in enumerate(edges, 1) if edge.reset) == reset_high_edges
    high_edges = _high_edges(edges)
    assert high_edges[:255] == tuple(range(1, 256))
    assert high_edges[255:] == tuple(range(resume, len(edges) + 1))
    transitions = tuple(sample for sample in snapshots if sample.rise is None)
    if mode == "no-reset":
        assert not transitions and len(edges) == 513
        return edges
    asserted, released = transitions
    assert (asserted.before.reset, asserted.stable.reset) == (0, 1)
    assert (released.before.reset, released.stable.reset) == (1, 0)
    assert released.stable.when.tick - asserted.stable.when.tick == 2 * len(reset_high_edges)
    assert edges[254].when.order < asserted.before.when.order
    assert released.stable.when.order < edges[resume - 1].when.order
    # The post-release 255th, 256th and 257th high indices are input labels.
    assert high_edges[509:] == (resume + 254, resume + 255, resume + 256)
    return edges


async def _check_pulse_pair(prefetch_controller_env, scenario):
    pulsed = await _check_reset_window(prefetch_controller_env, scenario, "async-only")
    unpulsed = await _check_reset_window(prefetch_controller_env, scenario, "no-reset")
    assert len(pulsed) == 512 and len(unpulsed) == 513
    assert tuple((e.reset, e.feedback) for e in pulsed) == tuple(
        (e.reset, e.feedback) for e in unpulsed[:len(pulsed)]
    )


@pytest.mark.scenario("SC-RESET-BOUNDARY")
@pytest.mark.parametrize("mode", (*RESET_HIGH_FRAMES, "async-vs-no-reset"))
async def test_reset_boundary(prefetch_controller_env, mode):
    """Cover zero, one and two asserted edges and the matching no-reset control."""
    scenario = "SC-RESET-BOUNDARY"
    if mode == "async-vs-no-reset":
        await _check_pulse_pair(prefetch_controller_env, scenario)
    else:
        await _check_reset_window(prefetch_controller_env, scenario, mode)


MASK_ROTATIONS = ((0x0, 0x1, 0x7), (0x1, 0x7, 0x0), (0x7, 0x0, 0x1))


async def _check_demand_window(prefetch_controller_env, scenario, interrupted, rotation):
    history = [DEMAND] * 257
    boundary = 256
    expected_highs = tuple(range(1, 258))
    if interrupted:
        history[255:255] = [IDLE] * 3
        boundary = 259
        expected_highs = (*range(1, 256), 259, 260)
    neighbors = slice(boundary - 2, boundary + 1)
    for index, mask in zip(range(neighbors.start, neighbors.stop), rotation, strict=True):
        history[index] = _feedback(history[index].training, mask)

    edges = _edges(await _replay(prefetch_controller_env, scenario, history))
    highs = _high_edges(edges)
    assert highs == expected_highs
    assert highs[253:] == (254, 255, boundary, boundary + 1)
    observed = tuple(edge.feedback for edge in edges[neighbors])
    assert tuple(sum(bit << lane for lane, bit in enumerate(frame.valid)) for frame in observed) == rotation
    assert tuple(frame.training for frame in observed) == (0 if interrupted else 1, 1, 1)
    assert tuple(frame.latency for frame in observed) == (BASE_LATENCY,) * 3
    if interrupted:
        assert tuple(edge.feedback.training for edge in edges[255:258]) == (0, 0, 0)


@pytest.mark.scenario("SC-DEMAND-WINDOW")
@pytest.mark.parametrize("interrupted", (False, True), ids=("continuous", "interrupted"))
@pytest.mark.parametrize("rotation", MASK_ROTATIONS, ids=("m0-m1-m7", "m1-m7-m0", "m7-m0-m1"))
async def test_demand_window(prefetch_controller_env, interrupted, rotation):
    """Cross the three physical neighbors of the candidate boundary with mask classes."""
    await _check_demand_window(prefetch_controller_env, "SC-DEMAND-WINDOW", interrupted, rotation)


async def _check_wait_pair(prefetch_controller_env, scenario):
    prefix = (DEMAND,) * 255 + (IDLE,) * 3
    waiting = _edges(await _replay(prefetch_controller_env, scenario, (*prefix, IDLE, IDLE)))
    boundary = _edges(await _replay(prefetch_controller_env, scenario, (*prefix, DEMAND, IDLE)))
    assert _high_edges(waiting) == tuple(range(1, 256))
    assert _high_edges(boundary) == (*range(1, 256), 259)
    for i, (wait, proceed) in enumerate(zip(waiting, boundary, strict=True), 1):
        assert (wait.reset, wait.feedback.valid, wait.feedback.latency) == (
            proceed.reset, proceed.feedback.valid, proceed.feedback.latency
        ), f"edge={i}: wait pair feedback/reset"
        assert (wait.feedback.training != proceed.feedback.training) == (i == 259), f"edge={i}"


@pytest.mark.scenario("SC-DEMAND-WAIT")
async def test_demand_wait(prefetch_controller_env):
    """Only the actual training bit at the fork distinguishes the two replay arms."""
    await _check_wait_pair(prefetch_controller_env, "SC-DEMAND-WAIT")


MASK_CASES = (
    *(pytest.param(training, mask, None, id=f"train{training}-mask{mask:x}")
      for training in (0, 1) for mask in range(16)),
    *(pytest.param(0, 0, lane, id=f"lane{lane}-single-field-pairs") for lane in range(4)),
    pytest.param(0, 0, "all", id="all-invalid-payloads"),
)


async def _mask_sample(prefetch_controller_env, frame):
    edges = _edges(await _replay(prefetch_controller_env, "SC-FEEDBACK-MASK", (frame, IDLE, IDLE)))
    first, next_edge, tail = edges
    assert next_edge.feedback == tail.feedback == IDLE
    return first.feedback


def _different_lanes(first, second):
    return tuple(lane for lane in range(4) if first[lane] != second[lane])


@pytest.mark.scenario("SC-FEEDBACK-MASK")
@pytest.mark.parametrize(("training", "mask", "control"), MASK_CASES)
async def test_feedback_mask(prefetch_controller_env, training, mask, control):
    """Drive all 32 combinations and compare the actual single-field lane controls."""
    baseline = await _mask_sample(prefetch_controller_env, _feedback(training, mask))
    if control is not None:
        payload = tuple(65535 if control in (lane, "all") else value
                        for lane, value in enumerate(BASE_LATENCY))
        modified = await _mask_sample(prefetch_controller_env, _feedback(0, 0, payload))
        assert (modified.training, modified.valid) == (baseline.training, baseline.valid)
        if control == "all":
            assert _different_lanes(modified.latency, baseline.latency) == (0, 1, 2, 3)
        else:
            assert _different_lanes(modified.latency, baseline.latency) == (control,)
            made_valid = await _mask_sample(prefetch_controller_env, _feedback(0, 1 << control, payload))
            assert (made_valid.training, made_valid.latency) == (modified.training, modified.latency)
            assert _different_lanes(made_valid.valid, modified.valid) == (control,)


@pytest.mark.scenario("SC-FEEDBACK-THRESHOLD")
@pytest.mark.parametrize("primed", (False, True), ids=("reset-state", "400-then-idle"))
@pytest.mark.parametrize("latency", (499, 500, 501))
async def test_feedback_threshold(prefetch_controller_env, primed, latency):
    """Separate the zero-estimate and 400-prefix probes at each threshold neighbor."""
    prefix = (_feedback(0, 0xF, (400,) * 4), IDLE) if primed else ()
    stimulus = _feedback(0, 0xF, (latency,) * 4)
    edges = _edges(await _replay(prefetch_controller_env, "SC-FEEDBACK-THRESHOLD", (*prefix, stimulus, IDLE, IDLE)))
    # The next edge is a candidate consumption point. 449/450/400 are inferred
    # estimates for the primed probes. Only inputs and the stable degrees are read.
    write, next_edge, tail = edges[len(prefix):]
    assert write.feedback.latency == (latency,) * 4
    assert next_edge.feedback == tail.feedback == IDLE


@pytest.mark.scenario("SC-LATENCY-WRAP")
@pytest.mark.parametrize(("lane0", "raw_sum"), ((16383, 65535), (16384, 65536), (16385, 65537),
                                               (16388, 65540)),
                         ids=("sum65535", "sum65536", "sum65537", "sum65540"))
async def test_latency_wrap(prefetch_controller_env, lane0, raw_sum):
    """Calculate the input sum from the actual full-width rising-edge payloads."""
    stimulus = _feedback(0, 0xF, (lane0, 16384, 16384, 16384))
    write, next_edge, tail = _edges(
        await _replay(prefetch_controller_env, "SC-LATENCY-WRAP", (stimulus, IDLE, IDLE))
    )
    assert write.feedback.valid == (1, 1, 1, 1)
    assert sum(write.feedback.latency) == raw_sum
    assert next_edge.feedback == tail.feedback == IDLE
    # CASE-STATS labels the internal result as 16383/0/0/1. It is unobserved.


@pytest.mark.scenario("SC-LATENCY-WRAP")
async def test_multi_epoch_latency_snapshot_history(prefetch_controller_env):
    """Replay complete demand windows after a maximal single-lane refill."""
    refill = _feedback(0, 0x1, (65535, 0, 0, 0))
    reset_assert, reset_release = ResetTransition(True), ResetTransition(False)
    history = (*(DEMAND,) * 255, refill, IDLE, DEMAND, reset_assert, reset_release, IDLE)
    snapshots = await _replay(prefetch_controller_env, "SC-LATENCY-WRAP", history)
    edges = _edges(snapshots)

    assert edges[255].feedback == refill
    assert edges[256].feedback == IDLE
    highs = _high_edges(edges)
    assert highs == (*range(1, 256), 258)
    assert edges[257].feedback == DEMAND
    assert tuple(sample.stable.reset for sample in snapshots[-3:]) == (1, 0, 0)
    assert snapshots[-1].stable.feedback == IDLE
    # The refill, propagation edge, and completed windows are public inputs;
    # all named degree frames remain checked by _replay on every sampled phase.


@pytest.mark.scenario("SC-LATENCY-MIX")
async def test_latency_mix(prefetch_controller_env):
    """Retain the stimulus, consumption candidate and all four empty-edge phases."""
    prime = _feedback(0, 0x1, (400, 0, 0, 0))
    mixed = _feedback(0, 0x5, (500, 65535, 501, 40))
    edges = _edges(await _replay(prefetch_controller_env, "SC-LATENCY-MIX", (prime, IDLE, mixed, IDLE, IDLE, IDLE, IDLE)))
    assert tuple(i for i, edge in enumerate(edges, 1) if any(edge.feedback.valid)) == (1, 3)
    assert edges[3].when.tick == edges[2].when.tick + 2
    # CASE-STATS labels the four empty-edge estimates 150/0/150/0. They are unobserved.


@pytest.mark.scenario("SC-LATENCY-HALF")
@pytest.mark.parametrize("second_latency", (199, 200, 201))
async def test_latency_half(prefetch_controller_env, second_latency):
    """Compare actual traffic through two input-derived candidate boundaries."""
    history = [DEMAND] * 514
    history[256] = history[513] = IDLE
    history[253] = _feedback(1, 0xF, (400,) * 4)
    history[510] = _feedback(1, 0xF, (second_latency,) * 4)
    edges = _edges(await _replay(prefetch_controller_env, "SC-LATENCY-HALF", history))
    highs = _high_edges(edges)
    assert highs[:256] == tuple(range(1, 257))
    assert highs[256:] == tuple(range(258, 514))
    assert tuple((i, edge.feedback.latency) for i, edge in enumerate(edges, 1)
                 if any(edge.feedback.valid)) == ((254, (400,) * 4), (511, (second_latency,) * 4))
    assert edges[256].feedback == edges[513].feedback == IDLE
    # Old B=400 and old A=199/200/201 label the inferred strict drop outcomes
    # true/false/false at 513. The public comparison covers the named degrees.


@pytest.mark.scenario("SC-UPDATE-ZERO-HISTORY")
@pytest.mark.parametrize("family", ("idle", "demand", "wait", "reset"))
async def test_update_zero_history(prefetch_controller_env, family):
    """Replay the public zero-history contexts for P-UPDATE's reset-start check."""
    scenario = "SC-UPDATE-ZERO-HISTORY"
    if family == "idle":
        tail = await _replay(prefetch_controller_env, scenario, (IDLE, IDLE))
        assert tuple((edge.reset, edge.feedback.training) for edge in _edges(tail)) == (
            (0, 0), (0, 0)
        )
    elif family == "demand":
        for interrupted in (False, True):
            for rotation in MASK_ROTATIONS:
                await _check_demand_window(prefetch_controller_env, scenario, interrupted, rotation)
    elif family == "wait":
        await _check_wait_pair(prefetch_controller_env, scenario)
    else:
        for mode in RESET_HIGH_FRAMES:
            await _check_reset_window(prefetch_controller_env, scenario, mode)
        await _check_pulse_pair(prefetch_controller_env, scenario)


def _random_generator(request):
    """Bind the stimulus generator to the same option as the native fixture."""
    seed = int(request.config.getoption("toffee_ut_seed", default=int(os.environ.get("UCV_SEED", "1"))))
    native_seeds = [
        value for name, value in request.node.user_properties if name == "toffee_ut_seed"
    ]
    assert native_seeds == [seed], "native fixture seed differs from the generator seed"
    request.node.user_properties.append(("stimulus_seed", seed))
    return Random(seed)


@pytest.mark.random
@pytest.mark.scenario("SC-FEEDBACK-MASK")
async def test_random_feedback_lane_payload_pairs(prefetch_controller_env, request):
    """Isolate each valid bit under distinct lane data and a varying idle history."""
    rng = _random_generator(request)
    lanes = rng.sample(range(4), 4)
    payloads = rng.sample(range(32, 256), 16)
    gaps = [rng.randint(2, 4) for _ in lanes]
    windows = [
        (lane, tuple(payloads[index:index + 4]), gap)
        for index, lane, gap in zip(range(0, 16, 4), lanes, gaps, strict=True)
    ]
    request.node.user_properties.append(("stimulus_lane_payload_gaps", repr(windows)))

    all_invalid = []
    single_lane = []
    refill_indices = {}
    for lane, payload, gap in windows:
        refill_indices[len(single_lane)] = lane
        all_invalid.extend((_feedback(0, 0, payload), *((IDLE,) * gap)))
        single_lane.extend((_feedback(0, 1 << lane, payload), *((IDLE,) * gap)))

    baseline = _edges(await _replay(prefetch_controller_env, "SC-FEEDBACK-MASK", all_invalid))
    refill = _edges(await _replay(prefetch_controller_env, "SC-FEEDBACK-MASK", single_lane))
    for index, (empty, valid) in enumerate(zip(baseline, refill, strict=True)):
        assert (empty.reset, valid.reset) == (0, 0)
        assert (empty.feedback.training, valid.feedback.training) == (0, 0)
        assert empty.feedback.latency == valid.feedback.latency, f"edge={index + 1} payload"
        changed = _different_lanes(empty.feedback.valid, valid.feedback.valid)
        expected = (refill_indices[index],) if index in refill_indices else ()
        assert changed == expected, f"edge={index + 1} changed lane"
        assert not any(empty.feedback.valid)
        assert sum(valid.feedback.valid) == len(expected)


@pytest.mark.scenario("SC-DEGREE-FRAMES")
async def test_parent_epoch_public_history(prefetch_controller_env):
    """Replay the retained long public history while comparing all named frames.

    The timing values are treated only as a public input schedule. They do not
    establish the current parent binding or an independent degree policy.
    """
    cases = (
        # timer, feedback tick, first train tick, 256th train tick, lastEpoch
        (128, 2385, 2409, 11081, 32),
        (2048, 6225, 6249, 14921, 512),
        (16384, 34897, 34921, 43593, 4096),
        (128, 2385, 2409, 11079, 0),
    )
    for timer, feedback_tick, first_train_tick, last_train_tick, parent_last_epoch in cases:
        phase_control = last_train_tick == 11079
        assert parent_last_epoch == (0 if phase_control else timer // 4)
        assert first_train_tick - feedback_tick == 24
        assert last_train_tick - first_train_tick == (
            255 * 34 + 2 * int(not phase_control)
        )

        feedback = _feedback(0, 0x1, (timer, 0, 0, 0))
        history = [IDLE] * timer
        history.append(feedback)
        history.extend((IDLE,) * 11)
        history.append(DEMAND)
        for train_index in range(1, 256):
            gap = 17 if not phase_control and train_index == 255 else 16
            history.extend((IDLE,) * gap)
            history.append(DEMAND)

        edges = _edges(
            await _replay(prefetch_controller_env, "SC-DEGREE-FRAMES", history, timeout_seconds=60)
        )
        feedback_index = timer
        train_indices = tuple(
            feedback_index + 12 + 17 * index + int(not phase_control and index == 255)
            for index in range(256)
        )
        assert edges[feedback_index].feedback == feedback
        assert tuple(edges[index].feedback for index in train_indices) == (DEMAND,) * 256
        assert all(
            edge.feedback == IDLE
            for index, edge in enumerate(edges)
            if index != feedback_index and index not in train_indices
        )
        assert train_indices[0] * 2 == timer * 2 + 24
        assert tuple(
            edges[right].when.tick - edges[left].when.tick
            for left, right in zip(train_indices, train_indices[1:])
        ) == (34,) * 254 + ((34,) if phase_control else (36,))
        assert len(edges) == timer + 4348 + int(not phase_control)



@pytest.mark.random
@pytest.mark.scenario("SC-DEGREE-FRAMES")
async def test_random_degree_sparse_history(prefetch_controller_env, request):
    """Compare all six named ports across reordered, separated train and refill edges."""
    rng = _random_generator(request)
    sources = [*range(4), *([-1] * 4)]
    rng.shuffle(sources)
    payloads = rng.sample(range(32, 256), len(sources))
    gaps = [rng.randint(1, 3) for _ in sources]
    schedule = list(zip(sources, payloads, gaps, strict=True))
    request.node.user_properties.append(("stimulus_source_payload_gaps", repr(schedule)))

    history = []
    source_edges = []
    for lane, payload, gap in schedule:
        source_edges.append(len(history))
        if lane == -1:
            history.append(DEMAND)
        else:
            raw = tuple(payload if index == lane else 0 for index in range(4))
            history.append(_feedback(0, 1 << lane, raw))
        history.extend((IDLE,) * gap)
    history.extend((IDLE, IDLE))

    edges = _edges(await _replay(prefetch_controller_env, "SC-DEGREE-FRAMES", history))
    for index, (lane, payload, gap) in zip(source_edges, schedule, strict=True):
        active = edges[index].feedback
        assert active.training == int(lane == -1), f"edge={index + 1} training"
        assert tuple(i for i, valid in enumerate(active.valid) if valid) == (
            () if lane == -1 else (lane,)
        ), f"edge={index + 1} active lane"
        if lane != -1:
            assert active.latency[lane] == payload, f"edge={index + 1} lane={lane} payload"
        assert all(edge.feedback == IDLE for edge in edges[index + 1:index + 1 + gap])
    assert tuple(edge.feedback for edge in edges[-2:]) == (IDLE, IDLE)


@pytest.mark.scenario("SC-DEGREE-FRAMES")
async def test_degree_frames(prefetch_controller_env):
    """Compare all six named ports across reset and boundary-history phases."""
    feedback = _feedback(0, 0xF)
    history = (IDLE, IDLE, *((DEMAND,) * 256), feedback, IDLE, IDLE)
    snapshots = await _replay(prefetch_controller_env, "SC-DEGREE-FRAMES", history)
    edges = _edges(snapshots)

    assert len(snapshots) == len(history) == 261
    assert tuple((edge.reset, edge.feedback.training) for edge in edges[:2]) == (
        (0, 0), (0, 0)
    )
    assert _high_edges(edges) == tuple(range(3, 259))
    assert edges[256].feedback == edges[257].feedback == DEMAND
    assert edges[258].feedback == feedback
    assert edges[259].feedback == edges[260].feedback == IDLE
    assert all(sample.degrees.named() == DEGREES_AFTER_RESET for sample in snapshots)
