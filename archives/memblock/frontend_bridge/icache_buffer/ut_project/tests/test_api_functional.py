"""Basic transaction-API functional tests on the real native ICacheBuffer DUT.

Each test drives only the environment transaction API (never raw pins or
Execution steps), compares observed deliveries against the independent expected
answers in `transactions.py` (fixed A constant table plus the accepted input
history), lets the single snapshot consumer/Scoreboard compare every observed
delivery, and settles obligations with a bounded `finish`.  These are
`api` functional nodes, not selftests.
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


@pytest.mark.scenario("A-FWD-SINGLE")
async def test_a_single_request_first_contract_delivery(env):
    """One legal A request is accepted once and delivered once at the first contract handshake."""
    await env.reset()
    request = ARequest(source=0xA, address=0x0000_0000_00A5, user_alias=0x2)

    await env.offer_a(request)
    assert env.a_emitted == 1
    assert env.a_accepted == 1
    assert env.a_outstanding == 1

    delivery = await env.receive_a(timeout_cycles=20)
    assert delivery == ADelivery.expected_for(request)
    assert delivery.opcode == 0x4
    assert delivery.param == 0x0
    assert delivery.size == 0x6
    assert delivery.source == 0xA
    assert delivery.address == 0x0000_0000_00A5
    assert delivery.user_alias == 0x2
    assert delivery.user_reqSource == 0x1
    assert delivery.corrupt == 0x0
    assert env.a_delivered == 1
    assert env.a_outstanding == 0

    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.counts()["a_accepted"] == 1
    assert env.counts()["a_delivered"] == 1
    assert env.counts()["a_outstanding"] == 0


@pytest.mark.scenario("A-CONST")
@pytest.mark.scenario("A-PASSTHRU")
async def test_a_constants_and_passthrough_boundaries_under_backpressure(env):
    """Boundary identities keep the fixed A constants and pass through bit-for-bit after alternating backpressure."""
    await env.reset()
    requests = [
        ARequest(source=0x0, address=0x0000_0000_0000, user_alias=0x0),
        ARequest(source=0xF, address=0xFFFF_FFFF_FFFF, user_alias=0x3),
        ARequest(source=0x5, address=1 << 47, user_alias=0x1),
        ARequest(source=0xA, address=0x5555_5555_5555, user_alias=0x2),
    ]

    async def offer_all():
        for request in requests:
            await env.offer_a(request)

    # Hold downstream backpressure, then alternate ready 1/0 before draining;
    # the producer keeps valid/bits stable whenever auto_in_a_ready is 0.
    await env.set_a_ready(0)
    producer = asyncio.create_task(offer_all())
    try:
        for _ in range(30):
            if env.a_ready_low_seen:
                break
            await env.wait_cycles(1)
        assert env.a_ready_low_seen, (
            "expected out.a valid=1 under ready=0 backpressure for alternating window"
        )
        for _ in range(2):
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
    assert env.a_outstanding == len(requests) - env.a_delivered

    for request in requests:
        delivery = await env.receive_a(timeout_cycles=30)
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

    await env.finish(timeout_cycles=30, observe_cycles=2)
    assert env.counts()["a_accepted"] == len(requests)
    assert env.counts()["a_delivered"] == len(requests)
    assert env.counts()["a_outstanding"] == 0


@pytest.mark.scenario("A-BUFFER")
async def test_a_backpressure_acceptance_and_ordered_drain(env):
    """Accepted A requests are held during sustained backpressure, full readiness is observed, and accepted items drain in order."""
    await env.reset()
    requests = [
        ARequest(source=0x3, address=0x0000_0000_0123, user_alias=0x1),
        ARequest(source=0xC, address=0x0000_0000_0ABC, user_alias=0x2),
        ARequest(source=0x1, address=0x0000_0000_1001, user_alias=0x0),
        ARequest(source=0xE, address=0x8000_0000_0000, user_alias=0x3),
        ARequest(source=0x7, address=0x0000_0000_0F0F, user_alias=0x1),
        ARequest(source=0x9, address=0x5555_5555_5555, user_alias=0x2),
    ]

    async def offer_all():
        for request in requests:
            await env.offer_a(request)

    await env.set_a_ready(0)
    producer = asyncio.create_task(offer_all())
    try:
        # Keep offering while downstream is stalled until the input-side
        # capacity/backpressure is observed; do not assume the exact depth.
        for _ in range(30):
            if env.a_in_ready_low_seen:
                break
            await env.wait_cycles(1)
        assert env.a_in_ready_low_seen, (
            "expected auto_in_a_ready=0 under sustained out.a backpressure "
            f"after {len(requests)} offers; accepted={env.a_accepted}"
        )
        assert env.a_delivered == 0  # no delivery while auto_out_a_ready=0
        assert env.a_accepted >= 1
        assert env.a_outstanding == env.a_accepted
        assert env.a_accepted < len(requests)
        await env.wait_cycles(2)  # hold the sustained backpressure window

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
        assert delivery == ADelivery.expected_for(request)

    await env.finish(timeout_cycles=40, observe_cycles=2)
    assert env.counts()["a_accepted"] == len(requests)
    assert env.counts()["a_delivered"] == len(requests)
    assert env.counts()["a_outstanding"] == 0


@pytest.mark.scenario("D-FWD-SINGLE")
async def test_d_single_response_first_contract_beat(env):
    """One legal D response is accepted once and appears on the first auto_in_d_valid beat."""
    await env.reset()
    response = DResponse(
        opcode=0xF,
        param=0x3,
        size=0x7,
        source=0x5,
        sink=0x3FF,
        denied=1,
        data=(1 << 256) - 1,
        corrupt=1,
    )

    await env.offer_d(response)
    assert env.d_emitted == 1
    assert env.d_accepted == 1
    assert env.d_outstanding == 1

    beat = await env.receive_d(timeout_cycles=20)
    assert beat == DDelivery.expected_for(response)
    assert beat.opcode == 0xF
    assert beat.source == 0x5
    assert beat.denied == 1
    assert beat.data == (1 << 256) - 1
    assert beat.corrupt == 1
    assert env.d_delivered == 1
    assert env.d_outstanding == 0

    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.counts()["d_accepted"] == 1
    assert env.counts()["d_delivered"] == 1
    assert env.counts()["d_outstanding"] == 0


@pytest.mark.scenario("D-FIELDS")
async def test_d_field_passthrough_boundaries(env):
    """Boundary opcode/source/data/denied/corrupt responses pass through bit-for-bit in order."""
    await env.reset()
    all_ones = (1 << 256) - 1
    alternating = sum(1 << bit for bit in range(0, 256, 2))
    responses = [
        DResponse(
            opcode=0x0, param=0x0, size=0x0, source=0x0, sink=0x0,
            denied=0, data=0, corrupt=0,
        ),
        DResponse(
            opcode=0xF, param=0x3, size=0x7, source=0xF, sink=0x3FF,
            denied=1, data=all_ones, corrupt=1,
        ),
        DResponse(
            opcode=0x4, param=0x2, size=0x3, source=0x5, sink=0x155,
            denied=0, data=alternating, corrupt=1,
        ),
        DResponse(
            opcode=0x4, param=0x1, size=0x6, source=0x5, sink=0x2AA,
            denied=1, data=1 << 128, corrupt=0,
        ),
    ]

    for response in responses:
        await env.offer_d(response)
    assert env.d_accepted == len(responses)

    for response in responses:
        beat = await env.receive_d(timeout_cycles=30)
        assert beat == DDelivery.expected_for(response)
        assert beat.opcode == response.opcode
        assert beat.source == response.source
        assert beat.denied == response.denied
        assert beat.data == response.data
        assert beat.corrupt == response.corrupt

    await env.finish(timeout_cycles=30, observe_cycles=2)
    assert env.counts()["d_accepted"] == len(responses)
    assert env.counts()["d_delivered"] == len(responses)
    assert env.counts()["d_outstanding"] == 0


@pytest.mark.scenario("D-BUFFER")
async def test_d_stream_conservation_with_continuous_and_spaced_offers(env):
    """Eight D responses in continuous/spaced offers are accepted only by handshake and delivered exactly once per item."""
    await env.reset()
    responses = [
        DResponse(
            opcode=0x1, param=0x0, size=0x1, source=0x1, sink=0x11,
            denied=0, data=0x1111, corrupt=0,
        ),
        DResponse(
            opcode=0x2, param=0x1, size=0x2, source=0x2, sink=0x22,
            denied=1, data=0x2222, corrupt=0,
        ),
        DResponse(
            opcode=0x3, param=0x2, size=0x3, source=0x3, sink=0x33,
            denied=0, data=0x3333, corrupt=1,
        ),
        DResponse(
            opcode=0x4, param=0x3, size=0x4, source=0x4, sink=0x44,
            denied=1, data=0x4444, corrupt=1,
        ),
        DResponse(
            opcode=0x5, param=0x0, size=0x5, source=0x5, sink=0x55,
            denied=0, data=0x5555, corrupt=0,
        ),
        DResponse(
            opcode=0x6, param=0x1, size=0x6, source=0x6, sink=0x66,
            denied=1, data=0x6666, corrupt=1,
        ),
        DResponse(
            opcode=0x7, param=0x2, size=0x7, source=0x7, sink=0x77,
            denied=0, data=0x7777, corrupt=0,
        ),
        DResponse(
            opcode=0x8, param=0x3, size=0x0, source=0x8, sink=0x88,
            denied=1, data=0x8888, corrupt=1,
        ),
    ]

    await env.offer_d(responses[0])
    first = env.submit_d(responses[1])
    second = env.submit_d(responses[2])
    await first
    await second
    await env.wait_cycles(1)
    await env.offer_d(responses[3])
    await env.wait_cycles(2)
    first = env.submit_d(responses[4])
    second = env.submit_d(responses[5])
    await first
    await second
    await env.wait_cycles(1)
    await env.offer_d(responses[6])
    await env.offer_d(responses[7])
    assert env.d_accepted == len(responses)

    for response in responses:
        beat = await env.receive_d(timeout_cycles=40)
        assert beat == DDelivery.expected_for(response)

    await env.finish(timeout_cycles=40, observe_cycles=2)
    assert not env.d_out_ready_low_seen, (
        "auto_out_d_ready=0 observed, contradicting the inferred constant-high "
        "candidate; record as a D-BUFFER reachability gap instead of passing silently"
    )
    assert env.counts()["d_accepted"] == len(responses)
    assert env.counts()["d_delivered"] == len(responses)
    assert env.counts()["d_outstanding"] == 0


@pytest.mark.scenario("INDEP-CONCURRENT")
async def test_a_and_d_same_edge_accept_are_independent(env):
    """Concurrent A backpressure variation and a continuous/spaced D stream stay independent with no crosstalk."""
    await env.reset()
    a_requests = [
        ARequest(source=0x3, address=0x0000_0000_0ABC, user_alias=0x1),
        ARequest(source=0x7, address=0x0000_0000_1001, user_alias=0x2),
        ARequest(source=0xB, address=0xFFFF_FFFF_FFFF, user_alias=0x0),
        ARequest(source=0xD, address=0x5555_5555_5555, user_alias=0x3),
    ]
    d_responses = [
        DResponse(
            opcode=0x7, param=0x1, size=0x2, source=0x9, sink=0x15,
            denied=1, data=0x5A5A, corrupt=1,
        ),
        DResponse(
            opcode=0x2, param=0x0, size=0x1, source=0x1, sink=0x11,
            denied=0, data=0x1111, corrupt=0,
        ),
        DResponse(
            opcode=0xA, param=0x3, size=0x7, source=0xF, sink=0x2AA,
            denied=1, data=0xFFFF, corrupt=0,
        ),
        DResponse(
            opcode=0x4, param=0x2, size=0x3, source=0x5, sink=0x155,
            denied=0, data=0xAAAA, corrupt=1,
        ),
    ]

    await env.set_a_ready(0)
    # Same-edge acceptance on both channels.
    a_event, d_event = await asyncio.gather(
        env.offer_a(a_requests[0]), env.offer_d(d_responses[0])
    )
    assert a_event.tick == d_event.tick
    assert env.a_accepted == 1 and env.d_accepted == 1
    assert env.a_outstanding == 1

    async def offer_remaining_a():
        for request in a_requests[1:]:
            await env.offer_a(request)

    producer = asyncio.create_task(offer_remaining_a())
    try:
        # Dense D traffic while A is held under backpressure.
        d1 = env.submit_d(d_responses[1])
        d2 = env.submit_d(d_responses[2])
        await d1
        await d2
        await env.wait_cycles(1)

        # Release A for one cycle, re-apply multi-cycle backpressure while D
        # continues, then allow both channels to drain.
        await env.set_a_ready(1)
        await env.wait_cycles(1)
        await env.set_a_ready(0)
        await env.wait_cycles(2)
        await env.offer_d(d_responses[3])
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
        beat = await env.receive_d(timeout_cycles=40)
        assert beat == DDelivery.expected_for(response)
    for request in a_requests:
        delivery = await env.receive_a(timeout_cycles=40)
        assert delivery == ADelivery.expected_for(request)

    await env.finish(timeout_cycles=40, observe_cycles=2)
    assert env.counts() == {
        "a_accepted": 4,
        "a_delivered": 4,
        "a_outstanding": 0,
        "d_accepted": 4,
        "d_delivered": 4,
        "d_outstanding": 0,
    }
