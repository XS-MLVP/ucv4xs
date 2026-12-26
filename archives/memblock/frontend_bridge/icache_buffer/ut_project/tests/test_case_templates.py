"""Scenario-driven functional tests for active ICacheBuffer verification scenarios.

Each test drives only the environment transaction API on the real native
ICacheBuffer DUT, constructs the legal hardware stimulus from the signed
verification specification, compares every observed delivery against the
independent expected answers in `transactions.py` (fixed A constant table plus
the accepted input history, and the accepted D response fields), lets the
single snapshot consumer/Scoreboard compare every observed delivery, and
settles obligations with a bounded `finish`.  No DUT internal state is used as
expected.
"""

from __future__ import annotations

import asyncio

import pytest

from transactions import (
    ARequest,
    ADelivery,
    DDelivery,
    DResponse,
)


pytestmark = pytest.mark.api


@pytest.mark.scenario("A-FWD-BURST-BACKPRESSURE")
async def test_a_burst_with_backpressure_ordered_delivery(env):
    """Six distinct A requests keep acceptance order through held and alternating backpressure."""
    await env.reset()
    requests = [
        ARequest(source=0x0, address=0x0000_0000_0000, user_alias=0x0),
        ARequest(source=0xF, address=0xFFFF_FFFF_FFFF, user_alias=0x3),
        ARequest(source=0x5, address=0x0000_0000_0001, user_alias=0x1),
        ARequest(source=0xA, address=0x5555_5555_5555, user_alias=0x2),
        ARequest(source=0x3, address=0x8000_0000_0000, user_alias=0x0),
        ARequest(source=0xC, address=0x0000_0000_A55A, user_alias=0x3),
    ]

    async def offer_burst():
        for request in requests:
            await env.offer_a(request)

    # Hold downstream backpressure for at least four clock cycles while the
    # upstream offers its burst; the driver keeps valid/bits stable whenever
    # auto_in_a_ready is 0 until acceptance.
    await env.set_a_ready(0)
    producer = asyncio.create_task(offer_burst())
    try:
        await env.wait_cycles(4)
        await env.wait_cycles(2)
        assert env.a_ready_low_seen, (
            "expected auto_out_a_valid=1 under auto_out_a_ready=0 backpressure"
        )
        assert env.a_delivered == 0
        assert env.a_accepted >= 1
        assert env.a_outstanding == env.a_accepted

        # Alternating 1/0 ready pattern for multi-cycle backpressure, then
        # hold ready=1 to drain the remaining requests.
        for _ in range(3):
            await env.set_a_ready(1)
            await env.wait_cycles(1)
            await env.set_a_ready(0)
            await env.wait_cycles(1)
        await env.set_a_ready(1)
        await producer
    finally:
        if not producer.done():
            producer.cancel()
            await asyncio.gather(producer, return_exceptions=True)

    assert env.a_emitted == len(requests)
    assert env.a_accepted == len(requests)

    for request in requests:
        delivery = await env.receive_a(timeout_cycles=40)
        expected = ADelivery.expected_for(request)
        assert delivery == expected
        assert delivery.opcode == 0x4
        assert delivery.param == 0x0
        assert delivery.size == 0x6
        assert delivery.user_reqSource == 0x1
        assert delivery.corrupt == 0x0
        assert delivery.source == request.source
        assert delivery.address == request.address
        assert delivery.user_alias == request.user_alias

    await env.finish(timeout_cycles=40, observe_cycles=2)
    assert env.counts()["a_accepted"] == len(requests)
    assert env.counts()["a_delivered"] == len(requests)
    assert env.counts()["a_outstanding"] == 0


@pytest.mark.scenario("D-FWD-BURST")
async def test_d_burst_mixed_continuous_and_spaced_delivery(env):
    """Six distinguishable D responses mix back-to-back and 1-3 idle-cycle gaps."""
    await env.reset()
    all_ones = (1 << 256) - 1
    alternating = sum(1 << bit for bit in range(0, 256, 2))
    responses = [
        DResponse(
            opcode=0x1, param=0x0, size=0x1, source=0x1, sink=0x11,
            denied=0, data=0x1111, corrupt=0,
        ),
        DResponse(
            opcode=0xF, param=0x3, size=0x7, source=0xF, sink=0x3FF,
            denied=1, data=all_ones, corrupt=1,
        ),
        DResponse(
            opcode=0x4, param=0x1, size=0x6, source=0x5, sink=0x2AA,
            denied=1, data=1 << 128, corrupt=0,
        ),
        DResponse(
            opcode=0x0, param=0x0, size=0x0, source=0x0, sink=0x0,
            denied=0, data=0, corrupt=0,
        ),
        DResponse(
            opcode=0x8, param=0x2, size=0x3, source=0xA, sink=0x155,
            denied=0, data=alternating, corrupt=1,
        ),
        DResponse(
            opcode=0x7, param=0x1, size=0x2, source=0x9, sink=0x15,
            denied=1, data=0x5A5A_5A5A, corrupt=0,
        ),
    ]

    async def offer_back_to_back(first, second):
        first_handle = env.submit_d(first)
        second_handle = env.submit_d(second)
        await first_handle
        first_cycle = env.cycle
        await second_handle
        second_cycle = env.cycle
        return first_cycle, second_cycle

    # Group 1: two responses accepted on consecutive rising edges.
    first_cycle, second_cycle = await offer_back_to_back(
        responses[0], responses[1]
    )
    assert second_cycle - first_cycle == 1, (
        "expected back-to-back D acceptances on consecutive edges, got "
        f"cycles {first_cycle} -> {second_cycle}"
    )

    # Gap of two idle cycles, then one isolated response.
    await env.wait_cycles(2)
    await env.offer_d(responses[2])

    # Gap of one idle cycle, then another back-to-back pair.
    await env.wait_cycles(1)
    first_cycle, second_cycle = await offer_back_to_back(
        responses[3], responses[4]
    )
    assert second_cycle - first_cycle == 1, (
        "expected back-to-back D acceptances on consecutive edges, got "
        f"cycles {first_cycle} -> {second_cycle}"
    )

    # Gap of three idle cycles, then the final response.
    await env.wait_cycles(3)
    await env.offer_d(responses[5])

    assert env.d_emitted == len(responses)
    assert env.d_accepted == len(responses)

    for response in responses:
        beat = await env.receive_d(timeout_cycles=40)
        expected = DDelivery.expected_for(response)
        assert beat == expected
        assert beat.opcode == response.opcode
        assert beat.source == response.source
        assert beat.denied == response.denied
        assert beat.data == response.data
        assert beat.corrupt == response.corrupt

    await env.finish(timeout_cycles=40, observe_cycles=2)
    assert env.counts()["d_accepted"] == len(responses)
    assert env.counts()["d_delivered"] == len(responses)
    assert env.counts()["d_outstanding"] == 0
