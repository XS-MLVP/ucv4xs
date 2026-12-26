"""Constrained-random scenario tests on the real ICacheCtrlBuffer DUT.

Each test derives a deterministic stimulus from the ToffeeUT requested seed
(passed by the native fixture as `+verilator+seed+<seed>` and recorded as the
`toffee_ut_seed` node property).  Only legal field widths and legal ready/valid
histories are generated.  Expected outputs come from the accepted-input history
and the independent two-stage FIFO model inside the checker; DUT internals and
DUT output values are never used to construct expectations.

These tests cover the declared scenarios where constrained random stimulus adds
input, history or combination space beyond the directed boundary tests:
random payload bit patterns (A/D fields), random multi-segment backpressure and
pointer-wrap streams (A/D), and random cross-channel interleaving under a
stalled peer (A/D).  Scenarios whose boundary is fixed or whose independent
oracle is still open are recorded as not-applicable in the stage evidence.
"""

from __future__ import annotations

import random

import pytest

from transactions import ARequest, DResponse


def _requested_seed(request) -> int:
    """Read the same requested seed that the native fixture passes to Verilator."""

    config = request.config
    try:
        value = config.getoption("--toffee-ut-seed")
    except (AttributeError, KeyError, ValueError):
        try:
            value = config.getoption("toffee_ut_seed")
        except (AttributeError, KeyError, ValueError):
            value = 1
    return 1 if value is None else int(value)


def _random_a_request(rng: random.Random) -> ARequest:
    return ARequest(
        opcode=rng.randrange(1 << 4),
        param=rng.randrange(1 << 3),
        size=rng.randrange(1 << 2),
        source=rng.randrange(1 << 5),
        address=rng.randrange(1 << 30),
        mask=rng.randrange(1 << 8),
        data=rng.randrange(1 << 64),
        corrupt=rng.randrange(1 << 1),
    )


def _random_d_response(rng: random.Random) -> DResponse:
    return DResponse(
        opcode=rng.randrange(1 << 4),
        size=rng.randrange(1 << 2),
        source=rng.randrange(1 << 5),
        data=rng.randrange(1 << 64),
    )


def _ready_schedule(
    rng: random.Random, cycles: int, *, ready_probability: float = 0.5
) -> list[bool]:
    """Build a bounded random multi-segment ready schedule with both levels."""

    schedule: list[bool] = []
    while len(schedule) < cycles:
        value = rng.random() < ready_probability
        schedule.extend([value] * rng.randint(1, 3))
    schedule = schedule[:cycles]
    if not any(schedule):
        schedule[0] = True
    if all(schedule):
        schedule[0] = False
    return schedule


async def _collect(env, channel: str, requests, *, first_sequence: int = 0, timeout_cycles: int = 80):
    wait = env.wait_delivery_a if channel == "A" else env.wait_delivery_d
    deliveries = []
    for offset, request in enumerate(requests):
        delivery = await wait(timeout_cycles=timeout_cycles)
        assert delivery.channel == channel
        assert delivery.sequence == first_sequence + offset
        expected = request.visible_values()
        assert dict(delivery.expected_fields) == expected
        assert dict(delivery.observed_fields) == expected
        delivery.assert_matches()
        deliveries.append(delivery)
    return deliveries


async def _run_ready_schedule(env, channel: str, schedule) -> None:
    setter = env.set_a_out_ready if channel == "A" else env.set_d_in_ready
    for value in schedule:
        await setter(value)
        await env.wait_cycles(1)
    await setter(True)


# ---------------------------------------------------------------------------
# Constrained-random payload fields
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-A-FIELDS-PATTERNS")
async def test_random_a_fields_patterns(env, request):
    rng = random.Random(_requested_seed(request))
    requests = [_random_a_request(rng) for _ in range(24)]
    await env.set_a_out_ready(True)
    for start in range(0, len(requests), 8):
        part = requests[start : start + 8]
        handles = [env.submit_a(item) for item in part]
        for handle in handles:
            await env.await_submit(handle, timeout_cycles=60)
        await _collect(env, "A", part, first_sequence=start)
    assert env.checker.accepted_a == len(requests)
    assert env.checker.delivered_a == len(requests)
    assert env.checker.outstanding_a == 0
    await env.finish(timeout_cycles=40, observe_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-D-FIELDS-PATTERNS")
async def test_random_d_fields_patterns(env, request):
    rng = random.Random(_requested_seed(request))
    responses = [_random_d_response(rng) for _ in range(24)]
    await env.set_d_in_ready(True)
    for start in range(0, len(responses), 8):
        part = responses[start : start + 8]
        handles = [env.submit_d(item) for item in part]
        for handle in handles:
            await env.await_submit(handle, timeout_cycles=60)
        await _collect(env, "D", part, first_sequence=start)
    assert env.checker.accepted_d == len(responses)
    assert env.checker.delivered_d == len(responses)
    assert env.checker.outstanding_d == 0
    await env.finish(timeout_cycles=40, observe_cycles=4)


# ---------------------------------------------------------------------------
# Constrained-random backpressure / pointer-wrap histories
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-A-ORDER-BACKPRESSURE")
async def test_random_a_order_backpressure(env, request):
    rng = random.Random(_requested_seed(request))
    requests = [_random_a_request(rng) for _ in range(10)]
    handles = [env.submit_a(item) for item in requests]
    await _run_ready_schedule(env, "A", _ready_schedule(rng, 14))
    for handle in handles:
        await env.await_submit(handle, timeout_cycles=80)
    assert env.checker.accepted_a == len(requests)
    await env.wait_for_deliveries(a=len(requests), timeout_cycles=100)
    await _collect(env, "A", requests)
    assert env.checker.delivered_a == len(requests)
    assert env.checker.outstanding_a == 0
    await env.finish(timeout_cycles=40, observe_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-D-ORDER-BACKPRESSURE")
async def test_random_d_order_backpressure(env, request):
    rng = random.Random(_requested_seed(request))
    responses = [_random_d_response(rng) for _ in range(10)]
    handles = [env.submit_d(item) for item in responses]
    await _run_ready_schedule(env, "D", _ready_schedule(rng, 14))
    for handle in handles:
        await env.await_submit(handle, timeout_cycles=80)
    assert env.checker.accepted_d == len(responses)
    await env.wait_for_deliveries(d=len(responses), timeout_cycles=100)
    await _collect(env, "D", responses)
    assert env.checker.delivered_d == len(responses)
    assert env.checker.outstanding_d == 0
    await env.finish(timeout_cycles=40, observe_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-A-POINTER-WRAP")
async def test_random_a_pointer_wrap(env, request):
    rng = random.Random(_requested_seed(request))
    requests = [_random_a_request(rng) for _ in range(14)]
    handles = [env.submit_a(item) for item in requests]
    await _run_ready_schedule(env, "A", _ready_schedule(rng, 20))
    for handle in handles:
        await env.await_submit(handle, timeout_cycles=100)
    assert env.checker.accepted_a == len(requests)
    await env.wait_for_deliveries(a=len(requests), timeout_cycles=120)
    await _collect(env, "A", requests)
    assert env.checker.delivered_a == len(requests)
    assert env.checker.outstanding_a == 0
    await env.finish(timeout_cycles=40, observe_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-D-POINTER-WRAP")
async def test_random_d_pointer_wrap(env, request):
    rng = random.Random(_requested_seed(request))
    responses = [_random_d_response(rng) for _ in range(14)]
    handles = [env.submit_d(item) for item in responses]
    await _run_ready_schedule(env, "D", _ready_schedule(rng, 20))
    for handle in handles:
        await env.await_submit(handle, timeout_cycles=100)
    assert env.checker.accepted_d == len(responses)
    await env.wait_for_deliveries(d=len(responses), timeout_cycles=120)
    await _collect(env, "D", responses)
    assert env.checker.delivered_d == len(responses)
    assert env.checker.outstanding_d == 0
    await env.finish(timeout_cycles=40, observe_cycles=4)


# ---------------------------------------------------------------------------
# Constrained-random cross-channel interleaving under a stalled peer
# ---------------------------------------------------------------------------


@pytest.mark.random
@pytest.mark.scenario("S-INDEP-A-STALL-D-FLOW")
async def test_random_indep_a_stall_d_flow(env, request):
    rng = random.Random(_requested_seed(request))
    a_requests = [_random_a_request(rng) for _ in range(4)]
    await env.set_a_out_ready(False)
    for item in a_requests:
        await env.send_a(item, timeout_cycles=20)
    await env.wait_cycles(1)
    assert env.checker.accepted_a == 4
    assert env.checker.outstanding_a == 4
    assert env.checker.delivered_a == 0

    d_responses = [_random_d_response(rng) for _ in range(6)]
    d_handles = [env.submit_d(item) for item in d_responses]
    await _run_ready_schedule(env, "D", _ready_schedule(rng, 12, ready_probability=0.6))
    for handle in d_handles:
        await env.await_submit(handle, timeout_cycles=80)
    await env.wait_for_deliveries(d=len(d_responses), timeout_cycles=100)
    await _collect(env, "D", d_responses)
    assert env.checker.delivered_a == 0
    assert env.checker.accepted_d == env.checker.delivered_d == len(d_responses)

    await env.set_a_out_ready(True)
    await env.wait_for_deliveries(a=len(a_requests), timeout_cycles=100)
    await _collect(env, "A", a_requests)
    assert env.checker.accepted_a == env.checker.delivered_a == 4
    assert env.checker.outstanding_a == 0
    assert env.checker.outstanding_d == 0
    await env.finish(timeout_cycles=40, observe_cycles=4)


@pytest.mark.random
@pytest.mark.scenario("S-INDEP-D-STALL-A-FLOW")
async def test_random_indep_d_stall_a_flow(env, request):
    rng = random.Random(_requested_seed(request))
    d_responses = [_random_d_response(rng) for _ in range(4)]
    await env.set_d_in_ready(False)
    for item in d_responses:
        await env.send_d(item, timeout_cycles=20)
    await env.wait_cycles(1)
    assert env.checker.accepted_d == 4
    assert env.checker.outstanding_d == 4
    assert env.checker.delivered_d == 0

    a_requests = [_random_a_request(rng) for _ in range(6)]
    a_handles = [env.submit_a(item) for item in a_requests]
    await _run_ready_schedule(env, "A", _ready_schedule(rng, 12, ready_probability=0.6))
    for handle in a_handles:
        await env.await_submit(handle, timeout_cycles=80)
    await env.wait_for_deliveries(a=len(a_requests), timeout_cycles=100)
    await _collect(env, "A", a_requests)
    assert env.checker.delivered_d == 0
    assert env.checker.accepted_a == env.checker.delivered_a == len(a_requests)

    await env.set_d_in_ready(True)
    await env.wait_for_deliveries(d=len(d_responses), timeout_cycles=100)
    await _collect(env, "D", d_responses)
    assert env.checker.accepted_d == env.checker.delivered_d == 4
    assert env.checker.outstanding_a == 0
    assert env.checker.outstanding_d == 0
    await env.finish(timeout_cycles=40, observe_cycles=4)
