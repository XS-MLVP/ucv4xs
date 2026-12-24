"""Real-DUT basic transaction API scenarios for ``IssuePipeVstd_1``.

Every test drives the compiled native DUT only through the environment's
transaction API (``offer`` / ``emit`` / ``receive`` / ``settle`` / ``step``),
which owns the single driver, the same-edge sampling monitor, the independent
checker and the bounded completion obligation.  No test writes a physical pin or
calls ``Step`` directly.

Each node is tagged with the verification-spec scenario it implements
(``ut_project/docs/spec/verification/IssuePipeVstd_1.md``).  The expected values
come from the independent oracles in :mod:`env.transactions` (input history
only), never from the DUT output.  Scenarios whose confirmed control domain
needs the not-yet-built flush / is0-failure cycle model are intentionally not
asserted here; the checker raises ``UnsupportedFlowControl`` for them.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd_1.env import (
    FlushSpec,
    IDLE_FRAME,
    InputFrame,
    WritebackBus,
    expected_ex0_control,
    expected_read_port,
    expected_wakeup,
    expected_writeback,
    minimal_legal_uop,
)

pytestmark = pytest.mark.api

# A bounded observation window comfortably longer than the fixed four-stage
# pipeline plus drain; the completion obligation (``finish``) rejects any
# accepted uop that is still outstanding after the window.
WINDOW = 12


def uop(robIdx_value, **overrides):
    """Distinct identity + neutral legal payload, then explicit overrides."""

    return minimal_legal_uop(robIdx_value=robIdx_value, **overrides)


def assert_passthrough(snapshot, uop):
    for field, value in expected_ex0_control(uop).items():
        assert snapshot.ex0[field] == value, f"{field} actual={snapshot.ex0[field]} expected={value}"


def assert_quiet(snapshot, where):
    assert snapshot.ex0_valid == 0, f"{where}: unexpected ex0 completion"
    assert snapshot.channel("rob_wb")["valid"] == 0, f"{where}: unexpected rob writeback"
    assert snapshot.channel("sq_wb")["valid"] == 0, f"{where}: unexpected sq writeback"
    assert snapshot.channel("is1_vp_rd")["ren"] == 0, f"{where}: unexpected vector read"
    assert snapshot.channel("is1_resp")["success"] == 0, f"{where}: unexpected is1 success"
    assert snapshot.channel("is0_resp")["fail"] == 0, f"{where}: unexpected is0 failure"
    assert snapshot.channel("vp_wakeup")["wen"] == 0, f"{where}: unexpected wakeup"


async def run_window(env, frame, *, tail=None, cycles=WINDOW):
    """Drive one frame then ``cycles`` tail frames, returning every snapshot."""

    tail = IDLE_FRAME if tail is None else tail
    snapshots = [await env.step(frame)]
    for _ in range(cycles):
        snapshots.append(await env.step(tail))
    return snapshots


def finish_counts(env, offered):
    counts = env.finish()
    assert counts == {"offered": offered, "accepted": offered, "completed": offered}
    return counts


def channel_hits(snapshots, channel, field, value=1):
    return [index for index, snapshot in enumerate(snapshots) if snapshot.channel(channel)[field] == value]


# ---------------------------------------------------------------------------
# G-INGRESS / G-PIPE / G-IDLE: acceptance, in-order advance, bubbles, idle
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-INGRESS-SINGLE")
async def test_single_uop_accepted_once_and_completes_once(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    request = uop(
        0x10,
        robIdx_flag=0,
        robIdx_isFormer=0,
        fuType=0x00020000,
        opcode=0x0A5,
        psrc_0=0x2C,
        bypassDelay_0=0,
        bypassSource_0_idx=0,
        latency=0,
    )
    handle = await env.offer(request)
    assert handle.accepted and handle.outstanding
    assert env.outstanding == (handle,)

    event = await env.receive(timeout_cycles=8)
    assert event.seq == handle.seq
    assert event.uid == request.uid
    assert handle.completed and not handle.outstanding
    assert_passthrough(event.snapshot, request)
    assert event.ex0["data_src_0"] == 0
    await env.settle(timeout_cycles=8)
    finish_counts(env, 1)


@pytest.mark.scenario("S-PIPE-BACK2BACK")
async def test_back_to_back_uops_complete_in_accept_order(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    requests = [
        uop(0x20, opcode=0x101, psrc_0=0x11, uopIdx=1, fuType=0x00020000, latency=0),
        uop(0x21, opcode=0x102, psrc_0=0x12, uopIdx=2, fuType=0x00020000, latency=0),
        uop(0x22, opcode=0x103, psrc_0=0x13, uopIdx=3, fuType=0x00020000, latency=0),
    ]
    handles = [await env.offer(request) for request in requests]
    assert [handle.seq for handle in handles] == [0, 1, 2]

    events = [await env.receive(timeout_cycles=8) for _ in requests]
    assert [event.uid for event in events] == [request.uid for request in requests]
    for event, request in zip(events, requests):
        assert_passthrough(event.snapshot, request)
    await env.settle(timeout_cycles=8)
    finish_counts(env, 3)


@pytest.mark.scenario("S-PIPE-BUBBLE")
async def test_valid_bubble_pattern_preserves_order_and_phase(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    requests = [
        uop(0x30, opcode=0x201, psrc_0=0x21, fuType=0x00020000, latency=0),
        uop(0x31, opcode=0x202, psrc_0=0x22, fuType=0x00020000, latency=0),
        uop(0x32, opcode=0x203, psrc_0=0x23, fuType=0x00020000, latency=0),
        uop(0x33, opcode=0x204, psrc_0=0x24, fuType=0x00020000, latency=0),
    ]
    pattern = [requests[0], None, requests[1], requests[2], None, requests[3]]
    for request in pattern:
        if request is None:
            await env.idle(1)
        else:
            await env.offer(request)

    events = [await env.receive(timeout_cycles=8) for _ in requests]
    assert [event.uid for event in events] == [request.uid for request in requests]
    for event, request in zip(events, requests):
        assert_passthrough(event.snapshot, request)
    await env.settle(timeout_cycles=8)
    finish_counts(env, 4)


@pytest.mark.scenario("S-EX0-PAYLOAD")
async def test_ex0_payload_and_read_data_passthrough(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    captured = 0x0123456789ABCDEF0123456789ABCDEF
    request = uop(
        0x33,
        robIdx_flag=1,
        robIdx_isFormer=0,
        uopIdx=5,
        fuType=0x00080000,
        opcode=0x3C3,
        latency=1,
        pdest=0x9A,
        sqIdx_first_flag=1,
        sqIdx_second_flag=1,
        sqIdx_value=0x2A,
        src12Rev=1,
        gpRen_0=0,
        fpRen_0=1,
        vpRen_0=1,
        psrc_0=0x2C,
        bypassDelay_0=2,
        bypassSource_0_idx=0x3,
    )
    # Hold the vector read data across the is2 capture edge, not just the
    # accept edge, so the captured value is unambiguous.
    context = InputFrame(vp_rd_data=captured)
    await run_window(env, InputFrame(uop=request, vp_rd_data=captured), tail=context)
    events = list(env.completions)
    assert len(events) == 1
    event = events[0]
    assert event.uid == request.uid
    assert_passthrough(event.snapshot, request)
    assert event.snapshot.ex0["data_src_0"] == captured
    finish_counts(env, 1)


@pytest.mark.scenario("S-EX0-PAYLOAD")
async def test_ex0_latency_three_payload_passthrough_without_writeback(pipe_vstd_1__env):
    """Latency 3 is a legal 3-bit control class that must reach ex0 unchanged.

    The item is not VSTD-writeback eligible (fuSel=0), so the independent
    checker must also see no rob_wb/sq_wb event for it.
    """

    env = pipe_vstd_1__env
    request = uop(
        0x34,
        fuType=0x00000000,
        opcode=0x3C4,
        latency=3,
        pdest=0x8F,
        psrc_0=0x2D,
        bypassDelay_0=3,
        bypassSource_0_idx=0x1,
    )
    snapshots = await run_window(env, InputFrame(uop=request))
    events = list(env.completions)
    assert len(events) == 1
    event = events[0]
    assert event.uid == request.uid
    assert_passthrough(event.snapshot, request)
    assert event.snapshot.rob_wb["valid"] == 0
    assert event.snapshot.sq_wb["valid"] == 0
    for snapshot in snapshots:
        if snapshot.ex0_valid:
            assert snapshot.ex0["ctrl_latency"] == 3
    finish_counts(env, 1)


@pytest.mark.scenario("S-FLUSH-DISABLED")
async def test_flush_disabled_keeps_all_inflight_uops(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    requests = [
        uop(0x40, opcode=0x301, psrc_0=0x31, fuType=0x00020000, latency=0),
        uop(0x41, opcode=0x302, psrc_0=0x32, fuType=0x00020000, latency=0),
        uop(0x42, opcode=0x303, psrc_0=0x33, fuType=0x00020000, latency=0),
    ]
    disabled = FlushSpec(valid=0, level=1, robIdx_flag=0, robIdx_value=0x20, robIdx_isFormer=0)
    for request in requests:
        await env.offer(request, flush=disabled)

    events = [await env.receive(timeout_cycles=8) for _ in requests]
    assert [event.uid for event in events] == [request.uid for request in requests]
    for event, request in zip(events, requests):
        assert_passthrough(event.snapshot, request)
    await env.settle(timeout_cycles=8)
    finish_counts(env, 3)


@pytest.mark.scenario("S-FLUSH-DISABLED")
async def test_flush_disabled_producer_value_classes_keep_all_items(pipe_vstd_1__env):
    """With valid=0 the level/robIdx triple may carry any producer value.

    S-FLUSH-DISABLED confirms only valid gates the predicate, so flag=1,
    robIdx_value=0x10/0xFF and isFormer=1 are legal disabled-flush classes.
    The independent obligation is that no in-flight item is discarded.
    """

    env = pipe_vstd_1__env
    requests = [
        uop(0x43, opcode=0x311, psrc_0=0x34, fuType=0x00020000, latency=0),
        uop(0x44, opcode=0x312, psrc_0=0x35, fuType=0x00020000, latency=0),
        uop(0x45, opcode=0x313, psrc_0=0x36, fuType=0x00020000, latency=0),
    ]
    disabled_classes = [
        FlushSpec(valid=0, level=1, robIdx_flag=1, robIdx_value=0x10, robIdx_isFormer=1),
        FlushSpec(valid=0, level=0, robIdx_flag=0, robIdx_value=0xFF, robIdx_isFormer=0),
        FlushSpec(valid=0, level=1, robIdx_flag=0, robIdx_value=0x40, robIdx_isFormer=1),
    ]
    for request, flush in zip(requests, disabled_classes):
        await env.offer(request, flush=flush)

    events = [await env.receive(timeout_cycles=8) for _ in requests]
    assert [event.uid for event in events] == [request.uid for request in requests]
    for event, request in zip(events, requests):
        assert_passthrough(event.snapshot, request)
    await env.settle(timeout_cycles=8)
    finish_counts(env, 3)


@pytest.mark.scenario("S-IDLE-BUBBLE")
async def test_idle_bubbles_produce_no_completion_events(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    for index in range(2):
        assert_quiet(await env.step(IDLE_FRAME), f"pre-idle {index}")

    request = uop(0x50, opcode=0x401, fuType=0x00020000, latency=0)
    await env.offer(request)
    event = await env.receive(timeout_cycles=8)
    assert event.uid == request.uid

    for index in range(5):
        assert_quiet(await env.step(IDLE_FRAME), f"post-idle {index}")
    finish_counts(env, 1)


@pytest.mark.scenario("S-RESP-IS1SUCC")
async def test_is1_success_pulses_once_per_accepted_uop(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    requests = [
        uop(0x60, opcode=0x501, fuType=0x00020000, latency=0),
        uop(0x61, opcode=0x502, fuType=0x00020000, latency=0),
        uop(0x62, opcode=0x503, fuType=0x00020000, latency=0),
    ]
    snapshots = [await env.step(InputFrame(uop=request)) for request in requests]
    for _ in range(WINDOW):
        snapshots.append(await env.step(IDLE_FRAME))

    successes = channel_hits(snapshots, "is1_resp", "success")
    assert len(successes) == len(requests), f"is1Resp_success pulses={len(successes)} expected={len(requests)}"
    assert channel_hits(snapshots, "is1_resp", "fail") == []
    assert len(env.completions) == len(requests)
    finish_counts(env, len(requests))


# ---------------------------------------------------------------------------
# G-FLUSH reset side: asynchronous reset clears in-flight state, no phantom
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_reset_inflight_clears_state_and_accepts_new_uop(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    stale = uop(0x70, opcode=0x601, fuType=0x00020000, latency=0)
    stale2 = uop(0x71, opcode=0x602, fuType=0x00020000, latency=0)
    await env.offer(stale)
    await env.offer(stale2)
    assert len(env.outstanding) == 2

    await env.reset()
    assert env.outstanding == ()
    for index in range(4):
        assert_quiet(await env.step(IDLE_FRAME), f"post-reset {index}")

    fresh = uop(0x72, opcode=0x603, fuType=0x00020000, latency=0)
    await env.offer(fresh)
    event = await env.receive(timeout_cycles=8)
    assert event.uid == fresh.uid
    assert_passthrough(event.snapshot, fresh)
    await env.settle(timeout_cycles=8)
    finish_counts(env, 1)


@pytest.mark.scenario("S-RESET-EMPTY")
async def test_reset_empty_pipeline_has_no_phantom_and_accepts_first_uop(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    await env.reset()
    for index in range(3):
        assert_quiet(await env.step(IDLE_FRAME), f"empty-reset {index}")

    fresh = uop(0x73, opcode=0x604, fuType=0x00020000, latency=0)
    await env.offer(fresh)
    event = await env.receive(timeout_cycles=8)
    assert event.uid == fresh.uid
    assert_passthrough(event.snapshot, fresh)
    await env.settle(timeout_cycles=8)
    finish_counts(env, 1)


# ---------------------------------------------------------------------------
# G-VPREAD: is1 read address and is2 captured read data
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-VPREAD-ADDR-ON")
@pytest.mark.parametrize("psrc", [0x00, 0xFF])
async def test_vpread_address_enabled_matches_low_seven_bits(pipe_vstd_1__env, psrc):
    env = pipe_vstd_1__env
    request = uop(
        0x80 + (psrc & 0x0F),
        robIdx_flag=1,
        robIdx_isFormer=0,
        chanelIdx=5,
        vpRen_0=1,
        psrc_0=psrc,
        fuType=0x00020000,
        latency=0,
    )
    snapshots = await run_window(env, InputFrame(uop=request))

    expected = expected_read_port(request)
    hits = channel_hits(snapshots, "is1_vp_rd", "ren")
    assert len(hits) == 1, f"ren pulse count={len(hits)} expected=1"
    observed = snapshots[hits[0]].channel("is1_vp_rd")
    for field, value in expected.items():
        assert observed[field] == value, f"{field} actual=0x{observed[field]:x} expected=0x{value:x}"

    finish_counts(env, 1)


@pytest.mark.scenario("S-VPREAD-ADDR-ON")
async def test_vpread_chanel_seven_metadata_passthrough(pipe_vstd_1__env):
    """chanelIdx is a 3-bit metadata field; 7 must pass through on ren=1."""

    env = pipe_vstd_1__env
    request = uop(
        0x81,
        robIdx_flag=1,
        robIdx_isFormer=0,
        chanelIdx=7,
        vpRen_0=1,
        psrc_0=0x2C,
        fuType=0x00020000,
        latency=0,
    )
    snapshots = await run_window(env, InputFrame(uop=request))

    expected = expected_read_port(request)
    hits = channel_hits(snapshots, "is1_vp_rd", "ren")
    assert len(hits) == 1, f"ren pulse count={len(hits)} expected=1"
    observed = snapshots[hits[0]].channel("is1_vp_rd")
    for field, value in expected.items():
        assert observed[field] == value, f"{field} actual=0x{observed[field]:x} expected=0x{value:x}"
    finish_counts(env, 1)


@pytest.mark.scenario("S-VPREAD-ADDR-OFF")
async def test_vpread_address_disabled_never_asserts_ren(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    request = uop(
        0x8F,
        vpRen_0=0,
        psrc_0=0x2C,
        chanelIdx=3,
        fuType=0x00020000,
        latency=0,
    )
    snapshots = await run_window(env, InputFrame(uop=request))
    assert channel_hits(snapshots, "is1_vp_rd", "ren") == []
    finish_counts(env, 1)


@pytest.mark.scenario("S-VPREAD-DATA")
async def test_vpread_data_captured_into_ex0_and_writeback(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    captured = 0xDEADBEEFCAFEBABE0123456789ABCDEF
    request = uop(
        0x90,
        gpRen_0=0,
        fpRen_0=0,
        vpRen_0=0,
        fuType=0x00020000,
        opcode=0x701,
        latency=0,
        sqIdx_value=0x11,
    )
    context = InputFrame(vp_rd_data=captured)
    snapshots = await run_window(env, InputFrame(uop=request, vp_rd_data=captured), tail=context)

    events = list(env.completions)
    assert len(events) == 1
    event = events[0]
    assert event.uid == request.uid
    assert event.snapshot.ex0["data_src_0"] == captured
    assert event.snapshot.sq_wb["valid"] == 1
    assert event.snapshot.sq_wb["data"] == captured
    for index, snapshot in enumerate(snapshots):
        if snapshot.ex0_valid:
            assert snapshot.ex0["data_src_0"] == captured, f"cycle {index}: unexpected read data"
    finish_counts(env, 1)


# ---------------------------------------------------------------------------
# G-WAKEUP: latency stage, exclusions, same-cycle bitwise OR
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-WAKEUP-LAT0")
async def test_wakeup_latency0_reports_at_is0_with_low_pdest(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    request = uop(0xA0, vpWen=1, latency=0, pdest=0x80, fuType=0, gpWen=0, fpWen=0)
    snapshots = await run_window(env, InputFrame(uop=request))

    expected = expected_wakeup(request)
    assert expected["wen"] == 1
    hits = channel_hits(snapshots, "vp_wakeup", "wen")
    assert len(hits) == 1, f"wakeup pulse count={len(hits)} expected=1"
    observed = snapshots[hits[0]].channel("vp_wakeup")
    assert observed["pdest"] == expected["pdest"]
    assert observed["delay"] == expected["delay"]
    finish_counts(env, 1)


@pytest.mark.scenario("S-WAKEUP-LAT0")
@pytest.mark.parametrize("pdest", [0x42, 0x05])
async def test_wakeup_low_seven_bit_pdest_values(pipe_vstd_1__env, pdest):
    """Single-lane wakeup must report exactly the low seven pdest bits."""

    env = pipe_vstd_1__env
    request = uop(0xA2, vpWen=1, latency=0, pdest=pdest, fuType=0, gpWen=0, fpWen=0)
    snapshots = await run_window(env, InputFrame(uop=request))

    expected = expected_wakeup(request)
    assert expected["wen"] == 1
    hits = channel_hits(snapshots, "vp_wakeup", "wen")
    assert len(hits) == 1, f"wakeup pulse count={len(hits)} expected=1"
    observed = snapshots[hits[0]].channel("vp_wakeup")
    assert observed["pdest"] == expected["pdest"], (
        f"pdest actual=0x{observed['pdest']:x} expected=0x{expected['pdest']:x}"
    )
    assert observed["delay"] == expected["delay"]
    finish_counts(env, 1)


@pytest.mark.scenario("S-WAKEUP-LAT1")
async def test_wakeup_latency1_reports_only_at_is1(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    request = uop(0xA1, vpWen=1, latency=1, pdest=0x7B, fuType=0)
    snapshots = await run_window(env, InputFrame(uop=request))

    expected = expected_wakeup(request)
    assert expected["wen"] == 1
    hits = channel_hits(snapshots, "vp_wakeup", "wen")
    assert len(hits) == 1, f"wakeup pulse count={len(hits)} expected=1"
    observed = snapshots[hits[0]].channel("vp_wakeup")
    assert observed["pdest"] == expected["pdest"]
    assert observed["delay"] == 0
    finish_counts(env, 1)


@pytest.mark.scenario("S-WAKEUP-EXCLUDE")
@pytest.mark.parametrize(
    "name,kwargs",
    [
        ("fuType23", {"vpWen": 1, "latency": 0, "fuType": 1 << 23}),
        ("fuType25", {"vpWen": 1, "latency": 0, "fuType": 1 << 25}),
        ("vpWenOff", {"vpWen": 0, "latency": 0, "fuType": 0}),
        ("latency2", {"vpWen": 1, "latency": 2, "fuType": 0}),
    ],
)
async def test_wakeup_exclusions_never_assert_wen(pipe_vstd_1__env, name, kwargs):
    env = pipe_vstd_1__env
    request = uop(0xB0, **kwargs)
    assert expected_wakeup(request)["wen"] == 0, name
    snapshots = await run_window(env, InputFrame(uop=request))
    assert channel_hits(snapshots, "vp_wakeup", "wen") == [], name
    finish_counts(env, 1)


@pytest.mark.scenario("S-WAKEUP-OR")
async def test_same_cycle_wakeup_pdest_is_bitwise_or(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    lane_is1 = uop(0xC0, vpWen=1, latency=1, pdest=0x42, fuType=0)
    lane_is0 = uop(0xC1, vpWen=1, latency=0, pdest=0x05, fuType=0)
    frames = [InputFrame(uop=lane_is1), InputFrame(uop=lane_is0)]
    frames.extend([IDLE_FRAME] * WINDOW)
    snapshots = [await env.step(frame) for frame in frames]

    hits = channel_hits(snapshots, "vp_wakeup", "wen")
    assert len(hits) == 1, f"wakeup pulse count={len(hits)} expected=1"
    observed = snapshots[hits[0]].channel("vp_wakeup")
    assert observed["pdest"] == (lane_is0.pdest | lane_is1.pdest) & 0x7F
    assert observed["delay"] == 0
    finish_counts(env, 2)


# ---------------------------------------------------------------------------
# G-BYPASS: delay group, source channel, ren base (data observed at writeback)
# ---------------------------------------------------------------------------
BYPASS_M1 = tuple(0x1000 + index for index in range(7))
BYPASS_W0 = tuple(0x2000 + index for index in range(7))
BYPASS_W1 = tuple(0x3000 + index for index in range(7))
READ_DATA = 0x4000


def bypass_bus():
    return WritebackBus(vpM1=BYPASS_M1, vpW0=BYPASS_W0, vpW1=BYPASS_W1)


@pytest.mark.scenario("S-BYPASS-DELAY")
async def test_bypass_delay_selects_m1_w0_w1_or_read_data(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    requests = [
        uop(0xD0 + delay, vpRen_0=1, bypassDelay_0=delay, bypassSource_0_idx=0,
            fuType=0x00020000, latency=0)
        for delay in range(4)
    ]
    bus = bypass_bus()
    context = InputFrame(writeback=bus, vp_rd_data=READ_DATA)
    frames = [InputFrame(uop=request, writeback=bus, vp_rd_data=READ_DATA) for request in requests]
    frames.extend([context] * WINDOW)
    await run_frames(env, frames)

    expected_data = [BYPASS_M1[0], BYPASS_W0[0], BYPASS_W1[0], READ_DATA]
    events = list(env.completions)
    assert [event.uid for event in events] == [request.uid for request in requests]
    for event, request, expected in zip(events, requests, expected_data):
        assert event.snapshot.sq_wb["valid"] == 1
        assert event.snapshot.sq_wb["data"] == expected, (
            f"delay {request.bypassDelay_0}: data actual=0x{event.snapshot.sq_wb['data']:x} expected=0x{expected:x}"
        )
    finish_counts(env, 4)


@pytest.mark.scenario("S-BYPASS-SOURCE")
async def test_bypass_source_selects_each_writeback_channel(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    requests = [
        uop(0xE0 + source, vpRen_0=1, bypassDelay_0=0, bypassSource_0_idx=source,
            fuType=0x00020000, latency=0)
        for source in range(7)
    ]
    bus = bypass_bus()
    context = InputFrame(writeback=bus, vp_rd_data=READ_DATA)
    frames = [InputFrame(uop=request, writeback=bus, vp_rd_data=READ_DATA) for request in requests]
    frames.extend([context] * WINDOW)
    await run_frames(env, frames)

    events = list(env.completions)
    assert [event.uid for event in events] == [request.uid for request in requests]
    for event, request in zip(events, requests):
        expected = BYPASS_M1[request.bypassSource_0_idx]
        assert event.snapshot.sq_wb["valid"] == 1
        assert event.snapshot.sq_wb["data"] == expected, (
            f"source {request.bypassSource_0_idx}: "
            f"data actual=0x{event.snapshot.sq_wb['data']:x} expected=0x{expected:x}"
        )
    finish_counts(env, 7)


@pytest.mark.scenario("S-BYPASS-SOURCE")
async def test_bypass_source_index_seven_control_passthrough(pipe_vstd_1__env):
    """Source index 7 is a legal 4-bit control class.

    Only the captured ex0 ``bypassCtrl_bypassSource_0_idx`` passthrough is
    independently compared here.  The 7->0 data-select alias stays deferred
    under O-BYPASS-ALIAS, so no sq_wb data claim is made for this value.
    """

    env = pipe_vstd_1__env
    request = uop(
        0xE7,
        vpRen_0=1,
        bypassDelay_0=0,
        bypassSource_0_idx=7,
        fuType=0x00020000,
        latency=0,
    )
    snapshots = await run_window(env, InputFrame(uop=request))

    events = list(env.completions)
    assert len(events) == 1
    event = events[0]
    assert event.uid == request.uid
    assert event.snapshot.ex0["bypassCtrl_bypassSource_0_idx"] == 7
    assert_passthrough(event.snapshot, request)
    finish_counts(env, 1)


@pytest.mark.scenario("S-BYPASS-RENBASE")
async def test_bypass_ren_base_zeroes_or_keeps_read_data(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    request_a = uop(0xF0, gpRen_0=0, fpRen_0=0, vpRen_0=0, bypassDelay_0=3,
                    bypassSource_0_idx=0, fuType=0x00020000, latency=0)
    request_b_gp = uop(0xF1, gpRen_0=1, fpRen_0=0, vpRen_0=0, bypassDelay_0=3,
                       bypassSource_0_idx=0, fuType=0x00020000, latency=0)
    request_b_fp = uop(0xF2, gpRen_0=0, fpRen_0=1, vpRen_0=0, bypassDelay_0=3,
                       bypassSource_0_idx=0, fuType=0x00020000, latency=0)
    request_c = uop(0xF3, gpRen_0=0, fpRen_0=0, vpRen_0=1, bypassDelay_0=0,
                    bypassSource_0_idx=0, fuType=0x00020000, latency=0)
    requests = [request_a, request_b_gp, request_b_fp, request_c]
    expected_data = [READ_DATA, 0, 0, BYPASS_M1[0]]

    bus = bypass_bus()
    context = InputFrame(writeback=bus, vp_rd_data=READ_DATA)
    frames = [InputFrame(uop=request, writeback=bus, vp_rd_data=READ_DATA) for request in requests]
    frames.extend([context] * WINDOW)
    await run_frames(env, frames)

    events = list(env.completions)
    assert [event.uid for event in events] == [request.uid for request in requests]
    for event, expected in zip(events, expected_data):
        assert event.snapshot.sq_wb["valid"] == 1
        assert event.snapshot.sq_wb["data"] == expected, (
            f"data actual=0x{event.snapshot.sq_wb['data']:x} expected=0x{expected:x}"
        )
    finish_counts(env, 4)


# ---------------------------------------------------------------------------
# G-VSTDWB: writeback validity and payload
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-VSTDWB-VALID")
async def test_valid_vstd_writeback_carries_rob_and_sq_payload(pipe_vstd_1__env):
    env = pipe_vstd_1__env
    value = 0x0BADF00D01234567
    request = uop(
        0xE0,
        fuType=0x00020000,
        opcode=0x1B7,
        latency=0,
        sqIdx_first_flag=1,
        sqIdx_second_flag=0,
        sqIdx_value=0x2A,
        gpRen_0=0,
        fpRen_0=0,
        vpRen_0=0,
    )
    snapshots = await run_window(env, InputFrame(uop=request, vp_rd_data=value),
                                 tail=InputFrame(vp_rd_data=value))
    events = list(env.completions)
    assert len(events) == 1
    event = events[0]
    assert event.uid == request.uid
    assert event.snapshot.rob_wb["valid"] == 1
    assert event.snapshot.sq_wb["valid"] == 1
    assert event.snapshot.rob_wb["robIdx_value"] == request.robIdx_value
    assert event.snapshot.sq_wb["fuType"] == expected_writeback(request)["sq_fuType"]
    assert event.snapshot.sq_wb["fuOpType"] == request.opcode
    assert event.snapshot.sq_wb["data"] == value
    assert event.snapshot.sq_wb["sqIdx_value"] == request.sqIdx_value
    assert event.snapshot.sq_wb["sqIdx_first_flag"] == request.sqIdx_first_flag
    assert event.snapshot.sq_wb["sqIdx_second_flag"] == request.sqIdx_second_flag
    finish_counts(env, 1)


@pytest.mark.scenario("S-VSTDWB-INVALID")
@pytest.mark.parametrize(
    "name,fuType,latency",
    [
        ("fuSel_off_latency0", 0x00000000, 0),
        ("fuSel_on_latency1", 0x00020000, 1),
        ("fuSel_off_latency2", 0x00000000, 2),
    ],
)
async def test_invalid_vstd_writeback_asserts_no_valid(pipe_vstd_1__env, name, fuType, latency):
    env = pipe_vstd_1__env
    request = uop(0xE1, fuType=fuType, latency=latency, sqIdx_value=0x15)
    assert expected_writeback(request)["rob_valid"] == 0, name
    await run_window(env, InputFrame(uop=request))

    events = list(env.completions)
    assert len(events) == 1
    event = events[0]
    assert event.uid == request.uid
    assert event.snapshot.rob_wb["valid"] == 0, name
    assert event.snapshot.sq_wb["valid"] == 0, name
    assert event.writeback is False, name
    finish_counts(env, 1)


async def run_frames(env, frames):
    """Drive a list of full frames on consecutive edges, returning snapshots."""

    return [await env.step(frame) for frame in frames]
