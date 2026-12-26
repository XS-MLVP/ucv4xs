"""Constrained-random real-DUT tests for ICacheBuffer.

Each test draws its stimulus from `random.Random(seed)` where `seed` is the
exact native fixture seed (`--toffee-ut-seed`).  The tests only drive the
existing public transaction API, compare every observed delivery against the
independent expected answers in `transactions.py` (fixed A constant table plus
the accepted input history), and settle obligations with a bounded `finish`.
Random stimulus adds input/history/combination space on top of the directed
boundary scenarios; it never replaces their independent expected answers.
"""

from __future__ import annotations

import asyncio
import random

import pytest

from transactions import (
    ARequest,
    ADelivery,
    DDelivery,
    DResponse,
)


pytestmark = pytest.mark.random


@pytest.fixture
def random_seed(native_dut, request):
    """Return the native seed and confirm the fixture declared the same value.

    `native_dut` reads `--toffee-ut-seed`, calls `xspcomm.XSeed(seed)` before
    constructing the native DUT, and publishes the value on
    `request.node.user_properties`.  Checking that declared property against
    the same request option proves the RNG seed used below is the seed the
    native fixture actually wired, not just a receipt field.
    """
    seeded = int(request.config.getoption("toffee_ut_seed"))
    declared = [
        value
        for name, value in request.node.user_properties
        if name == "toffee_ut_seed"
    ]
    assert declared == [seeded], (
        "native_dut fixture must declare the requested toffee_ut_seed via "
        f"user_properties; requested={seeded} declared={declared}"
    )
    print(
        "[random] requested_seed="
        f"{seeded} native_fixture_declared_seed={declared[0]}"
    )
    return seeded


@pytest.fixture
def random_rng(random_seed):
    return random.Random(random_seed)


def _unique_a_requests(rng: random.Random, count: int) -> list[ARequest]:
    seen: set[tuple[int, int, int]] = set()
    requests: list[ARequest] = []
    while len(requests) < count:
        request = ARequest(
            source=rng.randrange(1 << 4),
            address=rng.randrange(1 << 48),
            user_alias=rng.randrange(1 << 2),
        )
        key = (request.source, request.address, request.user_alias)
        if key in seen:
            continue
        seen.add(key)
        requests.append(request)
    return requests


def _random_d_responses(rng: random.Random, count: int) -> list[DResponse]:
    return [
        DResponse(
            opcode=rng.randrange(1 << 4),
            param=rng.randrange(1 << 2),
            size=rng.randrange(1 << 3),
            source=rng.randrange(1 << 4),
            sink=rng.randrange(1 << 10),
            denied=rng.randrange(2),
            data=rng.getrandbits(256),
            corrupt=rng.randrange(2),
        )
        for _ in range(count)
    ]


def _d_actions(
    rng: random.Random, count: int, *, spaced_tail: bool = False
) -> list[dict]:
    actions: list[dict] = []
    limit = count - 1 if spaced_tail and count >= 2 else count
    index = 0
    if limit >= 2:
        actions.append({"kind": "pair", "positions": (0, 1)})
        index = 2
    while index < limit:
        if index + 1 < limit and rng.random() < 0.45:
            actions.append({"kind": "pair", "positions": (index, index + 1)})
            index += 2
        else:
            actions.append(
                {
                    "kind": "single",
                    "position": index,
                    "gap": rng.choice([0, 1, 2, 3]),
                }
            )
            index += 1
    if spaced_tail:
        actions.append(
            {
                "kind": "single",
                "position": count - 1,
                "gap": rng.randint(1, 3),
            }
        )
    return actions


async def _offer_d_back_to_back(env, first: DResponse, second: DResponse):
    first_handle = env.submit_d(first)
    second_handle = env.submit_d(second)
    await first_handle
    first_cycle = env.cycle
    await second_handle
    second_cycle = env.cycle
    return first_cycle, second_cycle


async def _run_d_actions(env, responses, actions) -> tuple[int, int]:
    pairs = 0
    spaced = 0
    for action in actions:
        if action["kind"] == "pair":
            first_pos, second_pos = action["positions"]
            first_cycle, second_cycle = await _offer_d_back_to_back(
                env, responses[first_pos], responses[second_pos]
            )
            assert second_cycle - first_cycle == 1, (
                "expected back-to-back D acceptances on consecutive edges, got "
                f"cycles {first_cycle} -> {second_cycle}"
            )
            pairs += 1
        else:
            gap = action["gap"]
            if gap:
                await env.wait_cycles(gap)
                spaced += 1
            await env.offer_d(responses[action["position"]])
    return pairs, spaced


@pytest.mark.scenario("A-FWD-BURST-BACKPRESSURE")
@pytest.mark.scenario("A-PASSTHRU")
async def test_random_a_stream_identity_and_backpressure(env, random_rng):
    """A random-identity burst crosses random arrival gaps and random backpressure."""
    await env.reset()
    requests = _unique_a_requests(random_rng, random_rng.randint(6, 9))
    gaps = [random_rng.choice([0, 0, 1, 2]) for _ in requests]
    toggle_holds = [
        random_rng.randint(1, 3) for _ in range(random_rng.randint(2, 4))
    ]

    async def offer_stream():
        for request, gap in zip(requests, gaps):
            if gap:
                await env.wait_cycles(gap)
            await env.offer_a(request)

    await env.set_a_ready(0)
    producer = asyncio.create_task(offer_stream())
    try:
        for _ in range(24):
            if env.a_ready_low_seen:
                break
            await env.wait_cycles(1)
        assert env.a_ready_low_seen, (
            "random A stream never observed auto_out_a_valid under ready=0 backpressure"
        )

        for hold in toggle_holds:
            await env.set_a_ready(1)
            await env.wait_cycles(1)
            await env.set_a_ready(0)
            await env.wait_cycles(hold)

        await env.set_a_ready(1)
        await producer
    finally:
        if not producer.done():
            producer.cancel()
            await asyncio.gather(producer, return_exceptions=True)

    assert env.a_emitted == len(requests)
    assert env.a_accepted == len(requests)
    for request in requests:
        delivery = await env.receive_a(timeout_cycles=60)
        assert delivery == ADelivery.expected_for(request)
        assert delivery.opcode == 0x4
        assert delivery.param == 0x0
        assert delivery.size == 0x6
        assert delivery.user_reqSource == 0x1
        assert delivery.corrupt == 0x0
        assert delivery.source == request.source
        assert delivery.address == request.address
        assert delivery.user_alias == request.user_alias

    await env.finish(timeout_cycles=60, observe_cycles=2)
    assert env.counts()["a_accepted"] == len(requests)
    assert env.counts()["a_delivered"] == len(requests)
    assert env.counts()["a_outstanding"] == 0


@pytest.mark.scenario("A-BUFFER")
async def test_random_a_buffered_fill_and_ordered_drain(env, random_rng):
    """Random A offers fill under sustained backpressure and drain in acceptance order."""
    await env.reset()
    requests = _unique_a_requests(random_rng, random_rng.randint(6, 10))
    hold_cycles = random_rng.randint(1, 4)

    async def offer_all():
        for request in requests:
            await env.offer_a(request)

    await env.set_a_ready(0)
    producer = asyncio.create_task(offer_all())
    try:
        for _ in range(48):
            if env.a_in_ready_low_seen:
                break
            await env.wait_cycles(1)
        assert env.a_in_ready_low_seen, (
            "expected auto_in_a_ready=0 under sustained out.a backpressure; "
            f"accepted={env.a_accepted} offered={len(requests)}"
        )
        assert env.a_delivered == 0
        assert 1 <= env.a_accepted < len(requests)
        assert env.a_outstanding == env.a_accepted
        accepted_at_low = env.a_accepted
        await env.wait_cycles(hold_cycles)
        assert env.a_delivered == 0
        assert env.a_accepted == accepted_at_low

        await env.set_a_ready(1)
        await producer
    finally:
        if not producer.done():
            producer.cancel()
            await asyncio.gather(producer, return_exceptions=True)

    assert env.a_emitted == len(requests)
    assert env.a_accepted == len(requests)
    for request in requests:
        delivery = await env.receive_a(timeout_cycles=60)
        assert delivery == ADelivery.expected_for(request)

    await env.finish(timeout_cycles=60, observe_cycles=2)
    assert env.counts()["a_accepted"] == len(requests)
    assert env.counts()["a_delivered"] == len(requests)
    assert env.counts()["a_outstanding"] == 0


@pytest.mark.scenario("D-FWD-BURST")
@pytest.mark.scenario("D-FIELDS")
async def test_random_d_field_stream_with_mixed_gaps(env, random_rng):
    """Random 256-bit D responses cross random back-to-back and spaced offers."""
    await env.reset()
    responses = _random_d_responses(random_rng, random_rng.randint(6, 9))
    actions = _d_actions(random_rng, len(responses))
    pairs, _ = await _run_d_actions(env, responses, actions)
    assert pairs >= 1

    assert env.d_emitted == len(responses)
    assert env.d_accepted == len(responses)
    for response in responses:
        beat = await env.receive_d(timeout_cycles=60)
        expected = DDelivery.expected_for(response)
        assert beat == expected
        assert beat.opcode == response.opcode
        assert beat.source == response.source
        assert beat.denied == response.denied
        assert beat.data == response.data
        assert beat.corrupt == response.corrupt

    await env.finish(timeout_cycles=60, observe_cycles=2)
    assert env.counts()["d_accepted"] == len(responses)
    assert env.counts()["d_delivered"] == len(responses)
    assert env.counts()["d_outstanding"] == 0


@pytest.mark.scenario("D-BUFFER")
async def test_random_d_buffer_stream_conservation(env, random_rng):
    """A random 8+ D stream mixes consecutive and spaced offers without loss or overwrite."""
    await env.reset()
    responses = _random_d_responses(random_rng, random_rng.randint(8, 12))
    actions = _d_actions(random_rng, len(responses), spaced_tail=True)
    pairs, spaced = await _run_d_actions(env, responses, actions)
    assert pairs >= 1
    assert spaced >= 1

    assert env.d_emitted == len(responses)
    assert env.d_accepted == len(responses)
    for response in responses:
        beat = await env.receive_d(timeout_cycles=60)
        assert beat == DDelivery.expected_for(response)

    await env.finish(timeout_cycles=60, observe_cycles=2)
    assert not env.d_out_ready_low_seen, (
        "auto_out_d_ready=0 observed in the random D stream, contradicting the "
        "inferred constant-high candidate; record as a D-BUFFER reachability gap"
    )
    assert env.counts()["d_accepted"] == len(responses)
    assert env.counts()["d_delivered"] == len(responses)
    assert env.counts()["d_outstanding"] == 0


@pytest.mark.scenario("INDEP-CONCURRENT")
async def test_random_concurrent_a_and_d_channels(env, random_rng):
    """Random A/D traffic and backpressure phases stay ordered on each channel."""
    await env.reset()
    a_requests = _unique_a_requests(random_rng, random_rng.randint(4, 6))
    d_responses = _random_d_responses(random_rng, random_rng.randint(4, 6))
    a_gaps = [random_rng.choice([0, 0, 1]) for _ in a_requests[1:]]
    ready_pattern = [
        (random_rng.choice([0, 1]), random_rng.randint(1, 3))
        for _ in range(random_rng.randint(2, 4))
    ]

    async def offer_remaining_a():
        for request, gap in zip(a_requests[1:], a_gaps):
            if gap:
                await env.wait_cycles(gap)
            await env.offer_a(request)

    await env.set_a_ready(0)
    a_event, d_event = await asyncio.gather(
        env.offer_a(a_requests[0]), env.offer_d(d_responses[0])
    )
    assert a_event.tick == d_event.tick
    assert env.a_accepted == 1 and env.d_accepted == 1

    producer = asyncio.create_task(offer_remaining_a())
    try:
        for index, response in enumerate(d_responses[1:]):
            if index < len(ready_pattern):
                level, cycles = ready_pattern[index]
                await env.set_a_ready(level)
                await env.wait_cycles(cycles)
            await env.offer_d(response)
        await env.set_a_ready(1)
        await producer
    finally:
        if not producer.done():
            producer.cancel()
            await asyncio.gather(producer, return_exceptions=True)

    assert env.a_emitted == len(a_requests)
    assert env.a_accepted == len(a_requests)
    assert env.d_emitted == len(d_responses)
    assert env.d_accepted == len(d_responses)

    for response in d_responses:
        beat = await env.receive_d(timeout_cycles=60)
        assert beat == DDelivery.expected_for(response)
    for request in a_requests:
        delivery = await env.receive_a(timeout_cycles=60)
        assert delivery == ADelivery.expected_for(request)

    await env.finish(timeout_cycles=60, observe_cycles=2)
    assert env.counts() == {
        "a_accepted": len(a_requests),
        "a_delivered": len(a_requests),
        "a_outstanding": 0,
        "d_accepted": len(d_responses),
        "d_delivered": len(d_responses),
        "d_outstanding": 0,
    }
