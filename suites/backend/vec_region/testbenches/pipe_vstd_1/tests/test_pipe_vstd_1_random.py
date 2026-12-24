"""Constrained-random real-DUT scenarios for ``IssuePipeVstd_1``.

The verification spec (``ut_project/docs/spec/verification/IssuePipeVstd_1.md``)
uses directed exhaustive coverage for the small control domains (flush
level/isFormer, ren bits, latency, fuSel, bypassDelay) and boundary +
equivalence-class representatives for the wide value domains.  Only the
scenarios whose input/history/combination space is larger than those directed
samples get a constrained-random node here:

* ``S-PIPE-BUBBLE``   - random valid/bubble history and random identities,
  checking in-order completion and field passthrough against the independent
  checker ledger.
* ``S-EX0-PAYLOAD``   - random legal uop field values through the fixed
  pipeline, checking every ex0 control/bypass field and the completion duty.
* ``S-BYPASS-DELAY``  - random delay x source cross with random 128-bit
  writeback/read data, checking the selected writeback data against the
  confirmed P-BYPASS selection model (input history only).
* ``S-VPREAD-ADDR-ON`` - random psrc/vpRen/chanel samples of the low-seven-bit
  read-address map, aligned to the actual ``ren`` pulses.

Every sample is derived from the same native seed the ``dut`` fixture applies
(``native_seed`` -> ``xsp.XSeed``), so a requested seed reproduces the same
frames.  Expected values are computed only from the input history in
``env.transactions`` and the confirmed P-BYPASS text; no expectation reads a
DUT output.  The checker already compares the same-edge snapshot against its
independent four-stage ledger, so a random failure is a real DUT/ledger
disagreement, not a self-fulfilling oracle.
"""

import random

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd_1.env import (
    IDLE_FRAME,
    InputFrame,
    WritebackBus,
    expected_ex0_control,
    expected_read_port,
    minimal_legal_uop,
)

pytestmark = pytest.mark.random

# Bounded drain window comfortably longer than the fixed four-stage pipeline.
WINDOW = 12


async def _drive(env, frames, tail_cycles=WINDOW):
    """Drive ``frames`` then ``tail_cycles`` idle bubbles, returning snapshots."""

    snapshots = [await env.step(frame) for frame in frames]
    for _ in range(tail_cycles):
        snapshots.append(await env.step(IDLE_FRAME))
    return snapshots


def _unique_values(rng, count):
    return rng.sample(range(1 << 8), count)


def _random_pipeline_uop(rng, robIdx_value):
    """Random legal non-side-effecting payload for the pipeline/identity test."""

    return minimal_legal_uop(
        robIdx_value=robIdx_value,
        robIdx_flag=rng.randrange(2),
        robIdx_isFormer=rng.randrange(2),
        fuType=0x00020000,
        opcode=rng.randrange(1 << 12),
        chanelIdx=rng.randrange(1 << 3),
        uopIdx=rng.randrange(1 << 3),
        psrc_0=rng.randrange(1 << 8),
        bypassDelay_0=rng.randrange(1 << 2),
        bypassSource_0_idx=rng.randrange(7),
        latency=rng.randrange(4),
        pdest=rng.randrange(1 << 8),
        sqIdx_first_flag=rng.randrange(2),
        sqIdx_second_flag=rng.randrange(2),
        sqIdx_value=rng.randrange(1 << 6),
        src12Rev=rng.randrange(2),
    )


def _random_full_uop(rng, robIdx_value):
    """Random legal payload across every exported field (ex0 passthrough test)."""

    return minimal_legal_uop(
        robIdx_value=robIdx_value,
        robIdx_flag=rng.randrange(2),
        robIdx_isFormer=rng.randrange(2),
        fuType=rng.randrange(1 << 32),
        opcode=rng.randrange(1 << 12),
        chanelIdx=rng.randrange(1 << 3),
        uopIdx=rng.randrange(1 << 3),
        gpRen_0=rng.randrange(2),
        fpRen_0=rng.randrange(2),
        vpRen_0=rng.randrange(2),
        psrc_0=rng.randrange(1 << 8),
        bypassDelay_0=rng.randrange(1 << 2),
        bypassSource_0_idx=rng.randrange(1 << 4),
        gpWen=rng.randrange(2),
        fpWen=rng.randrange(2),
        vpWen=0,
        v0Wen=rng.randrange(2),
        vlWen=rng.randrange(2),
        latency=rng.randrange(1 << 3),
        pdest=rng.randrange(1 << 8),
        sqIdx_first_flag=rng.randrange(2),
        sqIdx_second_flag=rng.randrange(2),
        sqIdx_value=rng.randrange(1 << 6),
        src12Rev=rng.randrange(2),
    )


# ---------------------------------------------------------------------------
# Random valid/bubble history: in-order advance and field passthrough
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-PIPE-BUBBLE")
async def test_random_valid_bubble_history(pipe_vstd_1__env, pipe_vstd_1__native_seed):
    env = pipe_vstd_1__env
    native_seed = pipe_vstd_1__native_seed
    rng = random.Random(native_seed ^ 0x9E3779B1)
    count = rng.randint(4, 8)
    length = count + rng.randint(4, 10)
    slots = set(rng.sample(range(length), count))
    values = _unique_values(rng, count)

    requests = []
    frames = []
    for index in range(length):
        if index in slots:
            request = _random_pipeline_uop(rng, values[len(requests)])
            requests.append(request)
            frames.append(InputFrame(uop=request))
        else:
            frames.append(IDLE_FRAME)

    await _drive(env, frames)
    events = list(env.completions)
    assert [event.uid for event in events] == [request.uid for request in requests]
    for event, request in zip(events, requests):
        for field, value in expected_ex0_control(request).items():
            assert event.ex0[field] == value, (
                f"random history: {field} actual=0x{event.ex0[field]:x} expected=0x{value:x}"
            )

    counts = env.finish()
    assert counts == {"offered": count, "accepted": count, "completed": count}


# ---------------------------------------------------------------------------
# Random legal field values through the fixed four-stage pipeline
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-EX0-PAYLOAD")
async def test_random_legal_uop_field_passthrough(pipe_vstd_1__env, pipe_vstd_1__native_seed):
    env = pipe_vstd_1__env
    native_seed = pipe_vstd_1__native_seed
    rng = random.Random(native_seed ^ 0x7F4A7C15)
    count = rng.randint(4, 6)
    values = _unique_values(rng, count)
    requests = [_random_full_uop(rng, value) for value in values]

    await _drive(env, [InputFrame(uop=request) for request in requests])
    events = list(env.completions)
    assert [event.uid for event in events] == [request.uid for request in requests]
    for event, request in zip(events, requests):
        for field, value in expected_ex0_control(request).items():
            assert event.ex0[field] == value, (
                f"random payload: {field} actual=0x{event.ex0[field]:x} expected=0x{value:x}"
            )

    counts = env.finish()
    assert counts == {"offered": count, "accepted": count, "completed": count}


# ---------------------------------------------------------------------------
# Random delay x source cross with random 128-bit data (P-BYPASS model)
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-BYPASS-DELAY")
async def test_random_bypass_delay_source_data_selection(pipe_vstd_1__env, pipe_vstd_1__native_seed):
    env = pipe_vstd_1__env
    native_seed = pipe_vstd_1__native_seed
    rng = random.Random(native_seed ^ 0xB7A5C0DE)
    count = rng.randint(5, 8)
    values = _unique_values(rng, count)
    samples = [(rng.randrange(4), rng.randrange(7)) for _ in range(count)]

    m1 = tuple(rng.getrandbits(128) for _ in range(7))
    w0 = tuple(rng.getrandbits(128) for _ in range(7))
    w1 = tuple(rng.getrandbits(128) for _ in range(7))
    read_data = rng.getrandbits(128)
    bus = WritebackBus(vpM1=m1, vpW0=w0, vpW1=w1)
    context = InputFrame(writeback=bus, vp_rd_data=read_data)

    requests = [
        minimal_legal_uop(
            robIdx_value=values[index],
            gpRen_0=0,
            fpRen_0=0,
            vpRen_0=1,
            bypassDelay_0=delay,
            bypassSource_0_idx=source,
            fuType=0x00020000,
            latency=0,
        )
        for index, (delay, source) in enumerate(samples)
    ]
    frames = [
        InputFrame(uop=request, writeback=bus, vp_rd_data=read_data)
        for request in requests
    ]
    frames.extend([context] * WINDOW)
    await _drive(env, frames, 0)

    selected = {0: m1, 1: w0, 2: w1}
    events = list(env.completions)
    assert [event.uid for event in events] == [request.uid for request in requests]
    for event, request, (delay, source) in zip(events, requests, samples):
        expected = read_data if delay == 3 else selected[delay][source]
        assert event.snapshot.sq_wb["valid"] == 1, (
            f"delay {delay}/source {source}: missing writeback"
        )
        assert event.snapshot.sq_wb["data"] == expected, (
            f"delay {delay}/source {source}: "
            f"data actual=0x{event.snapshot.sq_wb['data']:032x} expected=0x{expected:032x}"
        )

    counts = env.finish()
    assert counts == {"offered": count, "accepted": count, "completed": count}


# ---------------------------------------------------------------------------
# Random samples of the 8-bit psrc -> low-seven-bit read-address map
# ---------------------------------------------------------------------------
@pytest.mark.scenario("S-VPREAD-ADDR-ON")
async def test_random_vpread_low_seven_address_map(pipe_vstd_1__env, pipe_vstd_1__native_seed):
    env = pipe_vstd_1__env
    native_seed = pipe_vstd_1__native_seed
    rng = random.Random(native_seed ^ 0x51ED2A17)
    count = rng.randint(5, 8)
    values = _unique_values(rng, count)
    requests = [
        minimal_legal_uop(
            robIdx_value=value,
            robIdx_flag=rng.randrange(2),
            robIdx_isFormer=rng.randrange(2),
            chanelIdx=rng.randrange(1 << 3),
            vpRen_0=rng.randrange(2),
            psrc_0=rng.randrange(1 << 8),
            fuType=0x00020000,
            latency=0,
        )
        for value in values
    ]

    snapshots = await _drive(env, [InputFrame(uop=request) for request in requests])
    pulses = [
        snapshot.channel("is1_vp_rd")
        for snapshot in snapshots
        if snapshot.channel("is1_vp_rd")["ren"]
    ]
    enabled = [request for request in requests if request.vpRen_0]
    assert len(pulses) == len(enabled), (
        f"ren pulses={len(pulses)} expected={len(enabled)}"
    )
    for observed, request in zip(pulses, enabled):
        expected = expected_read_port(request)
        for field, value in expected.items():
            assert observed[field] == value, (
                f"random psrc=0x{request.psrc_0:02x}: {field} "
                f"actual=0x{observed[field]:x} expected=0x{value:x}"
            )

    events = list(env.completions)
    assert [event.uid for event in events] == [request.uid for request in requests]
    counts = env.finish()
    assert counts == {"offered": count, "accepted": count, "completed": count}
