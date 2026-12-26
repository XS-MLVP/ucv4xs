"""Basic transaction-API functional tests on the real ICacheCtrlBuffer DUT.

Each test drives legal transactions only through the environment transaction API
(submit_a/submit_d, await_submit/send_*, set_*_ready, wait_delivery_*, finish),
checks actual acceptance, the first contract response phase, per-field
independent comparison against accepted input history, and bounded settlement.
"""

import pytest

from transactions import (
    A_VISIBLE_OUTPUT_FIELDS,
    D_VISIBLE_OUTPUT_FIELDS,
    ARequest,
    DResponse,
)


def _a_request(index: int, **overrides) -> ARequest:
    values = dict(
        opcode=(index * 3 + 1) & 0xF,
        param=(index * 5 + 2) & 0x7,
        size=(index + 1) & 0x3,
        source=(index * 7 + 3) & 0x1F,
        address=(0x1000_0000 + index * 0x104) & 0x3FFF_FFFF,
        mask=(index * 0x11 + 0x5) & 0xFF,
        data=(
            0x0123_4567_89AB_CDEF ^ (index * 0x0101_0101_0101_0101)
        ) & 0xFFFF_FFFF_FFFF_FFFF,
        corrupt=index & 0x1,
    )
    values.update(overrides)
    return ARequest(**values)


def _d_response(index: int, **overrides) -> DResponse:
    values = dict(
        opcode=(index * 3 + 2) & 0xF,
        size=(index + 2) & 0x3,
        source=(index * 5 + 1) & 0x1F,
        data=(
            0xFEDC_BA98_7654_3210 ^ (index * 0x1111_1111_1111_1111)
        ) & 0xFFFF_FFFF_FFFF_FFFF,
    )
    values.update(overrides)
    return DResponse(**values)


def _a_field_pattern_requests():
    patterns = [
        ARequest(
            opcode=0, param=0, size=0, source=0, address=0, mask=0, data=0, corrupt=0
        ),
        ARequest(
            opcode=0x1, param=0, size=0, source=0, address=0, mask=0, data=0, corrupt=0
        ),
        ARequest(
            opcode=0, param=0, size=0, source=0, address=0, mask=0, data=1 << 63, corrupt=0
        ),
        ARequest(
            opcode=0xF,
            param=0x7,
            size=0x3,
            source=0x1F,
            address=0x3FFF_FFFF,
            mask=0xFF,
            data=0xFFFF_FFFF_FFFF_FFFF,
            corrupt=1,
        ),
        ARequest(
            opcode=0x1, param=0x1, size=0x1, source=0x1, address=1, mask=0x1, data=1, corrupt=0
        ),
        ARequest(
            opcode=0x8,
            param=0x4,
            size=0x2,
            source=0x10,
            address=1 << 29,
            mask=0x80,
            data=1 << 63,
            corrupt=1,
        ),
        ARequest(
            opcode=0x2, param=0x2, size=0x0, source=0x2, address=2, mask=0x2, data=2, corrupt=0
        ),
        ARequest(
            opcode=0x4,
            param=0x3,
            size=0x2,
            source=0x8,
            address=0x2AAA_AAAA,
            mask=0x55,
            data=0xAAAA_AAAA_AAAA_AAAA,
            corrupt=0,
        ),
        ARequest(
            opcode=0x5,
            param=0x5,
            size=0x1,
            source=0x15,
            address=0x1555_5555,
            mask=0xAA,
            data=0x5555_5555_5555_5555,
            corrupt=1,
        ),
    ]
    patterns.extend(_a_request(i) for i in range(1, 5))
    return patterns


def _d_field_pattern_requests():
    patterns = [
        DResponse(opcode=0, size=0, source=0, data=0),
        DResponse(opcode=0x1, size=0, source=0, data=0),
        DResponse(opcode=0, size=0, source=0, data=1 << 63),
        DResponse(opcode=0xF, size=0x3, source=0x1F, data=0xFFFF_FFFF_FFFF_FFFF),
        DResponse(opcode=0x1, size=0x1, source=0x1, data=1),
        DResponse(opcode=0x8, size=0x2, source=0x10, data=1 << 63),
        DResponse(opcode=0x2, size=0x0, source=0x2, data=2),
        DResponse(opcode=0x4, size=0x2, source=0x8, data=0xAAAA_AAAA_AAAA_AAAA),
        DResponse(opcode=0x5, size=0x1, source=0x15, data=0x5555_5555_5555_5555),
    ]
    patterns.extend(_d_response(i) for i in range(1, 5))
    return patterns


def _output_fields(snapshot, channel: str) -> dict:
    if channel == "A":
        return {field: int(snapshot[f"a_out_{field}"]) for field in A_VISIBLE_OUTPUT_FIELDS}
    return {field: int(snapshot[f"d_in_{field}"]) for field in D_VISIBLE_OUTPUT_FIELDS}


def _assert_empty_levels(env):
    snapshot = env.checker.last_snapshot
    assert snapshot is not None
    assert int(snapshot["a_in_ready"]) == 1
    assert int(snapshot["a_out_valid"]) == 0
    assert int(snapshot["d_out_ready"]) == 1
    assert int(snapshot["d_in_valid"]) == 0


def _assert_output_held(env, channel: str, expected_fields: dict):
    snapshot = env.checker.last_snapshot
    if channel == "A":
        assert int(snapshot["a_out_valid"]) == 1
        assert int(snapshot["a_out_ready"]) == 0
    else:
        assert int(snapshot["d_in_valid"]) == 1
        assert int(snapshot["d_in_ready"]) == 0
    assert _output_fields(snapshot, channel) == expected_fields


def _simultaneous(snapshot, channel: str):
    if channel == "A":
        return (
            bool(int(snapshot["a_in_valid"]) and int(snapshot["a_in_ready"])),
            bool(int(snapshot["a_out_valid"]) and int(snapshot["a_out_ready"])),
        )
    return (
        bool(int(snapshot["d_out_valid"]) and int(snapshot["d_out_ready"])),
        bool(int(snapshot["d_in_valid"]) and int(snapshot["d_in_ready"])),
    )


async def _wait_for_snapshot_value(env, key: str, value: int, *, cycles: int = 6):
    for _ in range(cycles):
        await env.wait_cycles(1)
        if int(env.checker.last_snapshot[key]) == value:
            return env.checker.last_snapshot
    raise AssertionError(
        f"snapshot {key} did not become {value} within {cycles} cycles"
    )


async def _collect(env, channel: str, requests, *, first_sequence: int = 0, timeout_cycles: int = 40):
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


async def _send_one_and_check(env, channel: str, request, *, timeout_cycles: int = 20):
    if channel == "A":
        await env.send_a(request, timeout_cycles=timeout_cycles)
    else:
        await env.send_d(request, timeout_cycles=timeout_cycles)
    accept_cycle = env.cycle_count
    wait = env.wait_delivery_a if channel == "A" else env.wait_delivery_d
    delivery = await wait(timeout_cycles=timeout_cycles)
    assert delivery.channel == channel
    assert delivery.sequence == 0
    assert delivery.cycle - accept_cycle >= 2
    expected = request.visible_values()
    assert dict(delivery.expected_fields) == expected
    assert dict(delivery.observed_fields) == expected
    delivery.assert_matches()
    return accept_cycle, delivery


# ---------------------------------------------------------------------------
# A channel scenarios
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-A-ORDER-BASIC")
async def test_api_a_order_basic(env):
    single = _a_request(0)
    _, _ = await _send_one_and_check(env, "A", single)
    assert env.checker.accepted_a == env.checker.delivered_a == 1
    assert env.checker.outstanding_a == 0
    snapshot = env.checker.last_snapshot
    assert int(snapshot["d_in_valid"]) == 0
    assert int(snapshot["d_out_ready"]) == 1

    requests = [_a_request(i) for i in range(1, 5)]
    handles = [env.submit_a(request) for request in requests]
    for handle in handles:
        await env.await_submit(handle, timeout_cycles=20)
    assert env.checker.accepted_a == 5
    await env.wait_for_deliveries(a=5, timeout_cycles=30)
    await _collect(env, "A", requests, first_sequence=1)
    assert env.checker.delivered_a == 5
    assert env.checker.outstanding_a == 0
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-A-CAPACITY-EMPTY")
async def test_api_a_capacity_empty(env):
    for _ in range(3):
        await env.wait_cycles(1)
        _assert_empty_levels(env)

    request = _a_request(0)
    await env.send_a(request, timeout_cycles=20)
    accept_cycle = env.cycle_count
    snapshot = env.checker.last_snapshot
    assert int(snapshot["a_in_valid"]) == 1
    assert int(snapshot["a_in_ready"]) == 1
    assert int(snapshot["a_out_valid"]) == 0
    await env.wait_cycles(1)
    assert int(env.checker.last_snapshot["a_out_valid"]) == 0
    delivery = await env.wait_delivery_a(timeout_cycles=20)
    assert delivery.cycle - accept_cycle >= 2
    assert dict(delivery.expected_fields) == request.visible_values()
    assert dict(delivery.observed_fields) == request.visible_values()
    delivery.assert_matches()
    await env.wait_cycles(2)
    _assert_empty_levels(env)
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-A-CAPACITY-FULL")
async def test_api_a_capacity_full(env):
    await env.set_a_out_ready(False)
    requests = [_a_request(i) for i in range(5)]
    for request in requests[:4]:
        await env.send_a(request, timeout_cycles=20)
    handle5 = env.submit_a(requests[4])
    snapshot = await _wait_for_snapshot_value(env, "a_in_valid", 1)
    assert int(snapshot["a_in_ready"]) == 0
    assert int(snapshot["a_out_valid"]) == 1
    assert env.checker.accepted_a == 4
    assert env.checker.outstanding_a == 4
    assert env.checker.delivered_a == 0
    assert not handle5.done()
    await env.wait_cycles(2)
    assert env.checker.accepted_a == 4
    assert not handle5.done()
    await env.set_a_out_ready(True)
    await env.await_submit(handle5, timeout_cycles=20)
    assert env.checker.accepted_a == 5
    await env.wait_for_deliveries(a=5, timeout_cycles=40)
    await _collect(env, "A", requests)
    await env.wait_cycles(1)
    _assert_empty_levels(env)
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-A-BACKPRESSURE-HOLD")
async def test_api_a_backpressure_hold(env):
    await env.set_a_out_ready(False)
    first = _a_request(0)
    await env.send_a(first, timeout_cycles=20)
    await env.wait_cycles(3)
    snapshot = env.checker.last_snapshot
    assert int(snapshot["a_out_valid"]) == 1
    assert int(snapshot["a_out_ready"]) == 0
    held = _output_fields(snapshot, "A")
    assert held == first.visible_values()

    second = _a_request(1)
    handle2 = env.submit_a(second)
    for _ in range(4):
        await env.wait_cycles(1)
        _assert_output_held(env, "A", held)
    await env.await_submit(handle2, timeout_cycles=20)
    assert env.checker.accepted_a == 2
    assert env.checker.delivered_a == 0
    await env.set_a_out_ready(True)
    await _collect(env, "A", [first, second])
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-A-BACKPRESSURE-LIMIT")
async def test_api_a_backpressure_limit(env):
    await env.set_a_out_ready(False)
    requests = [_a_request(i) for i in range(5)]
    for occupancy in (1, 2, 3):
        await env.send_a(requests[occupancy - 1], timeout_cycles=20)
        await env.wait_cycles(1)
        assert env.checker.accepted_a == occupancy
        assert env.checker.outstanding_a == occupancy
        assert int(env.checker.last_snapshot["a_in_ready"]) == 1

    await env.send_a(requests[3], timeout_cycles=20)
    await env.wait_cycles(1)
    assert env.checker.accepted_a == 4
    assert env.checker.outstanding_a == 4
    assert int(env.checker.last_snapshot["a_in_ready"]) == 0

    handle5 = env.submit_a(requests[4])
    snapshot = await _wait_for_snapshot_value(env, "a_in_valid", 1)
    assert int(snapshot["a_in_ready"]) == 0
    await env.wait_cycles(2)
    assert env.checker.accepted_a == 4
    assert not handle5.done()

    await env.set_a_out_ready(True)
    await env.await_submit(handle5, timeout_cycles=20)
    await env.wait_for_deliveries(a=5, timeout_cycles=40)
    await _collect(env, "A", requests)
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-A-NO-BYPASS-EMPTY")
async def test_api_a_no_bypass_empty(env):
    await env.set_a_out_ready(True)
    await env.wait_cycles(1)
    _assert_empty_levels(env)

    request = _a_request(0)
    await env.send_a(request, timeout_cycles=20)
    accept_cycle = env.cycle_count
    snapshot = env.checker.last_snapshot
    assert int(snapshot["a_in_valid"]) == 1
    assert int(snapshot["a_in_ready"]) == 1
    assert int(snapshot["a_out_valid"]) == 0
    assert int(snapshot["a_out_ready"]) == 1
    await env.wait_cycles(1)
    assert int(env.checker.last_snapshot["a_out_valid"]) == 0
    delivery = await env.wait_delivery_a(timeout_cycles=20)
    assert delivery.cycle - accept_cycle >= 2
    assert dict(delivery.expected_fields) == request.visible_values()
    assert dict(delivery.observed_fields) == request.visible_values()
    delivery.assert_matches()
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-A-NO-BYPASS-FULL")
async def test_api_a_no_bypass_full(env):
    await env.set_a_out_ready(False)
    requests = [_a_request(i) for i in range(5)]
    for request in requests[:4]:
        await env.send_a(request, timeout_cycles=20)
    handle5 = env.submit_a(requests[4])
    snapshot = await _wait_for_snapshot_value(env, "a_in_valid", 1)
    assert int(snapshot["a_in_ready"]) == 0
    assert int(snapshot["a_out_valid"]) == 1
    assert env.checker.accepted_a == 4

    await env.set_a_out_ready(True)
    await env.wait_cycles(1)
    snapshot = env.checker.last_snapshot
    assert int(snapshot["a_out_ready"]) == 1
    assert int(snapshot["a_in_valid"]) == 1
    assert int(snapshot["a_in_ready"]) == 0
    assert int(snapshot["a_out_valid"]) == 1
    assert env.checker.accepted_a == 4
    assert not handle5.done()

    await env.await_submit(handle5, timeout_cycles=20)
    await env.wait_for_deliveries(a=5, timeout_cycles=40)
    await _collect(env, "A", requests)
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-A-ORDER-BACKPRESSURE")
async def test_api_a_order_backpressure(env):
    await env.set_a_out_ready(False)
    requests = [_a_request(i) for i in range(4)]
    for request in requests:
        await env.send_a(request, timeout_cycles=20)
    await env.wait_cycles(1)
    assert int(env.checker.last_snapshot["a_out_valid"]) == 1

    await env.set_a_out_ready(True)
    await env.wait_cycles(1)
    assert env.checker.delivered_a == 1
    await env.set_a_out_ready(False)
    await env.wait_cycles(2)
    assert env.checker.delivered_a == 1
    await env.set_a_out_ready(True)
    await env.wait_cycles(1)
    assert env.checker.delivered_a == 2
    await env.set_a_out_ready(False)
    await env.wait_cycles(1)
    assert env.checker.delivered_a == 2
    await env.set_a_out_ready(True)

    deliveries = await _collect(env, "A", requests)
    assert [d.sequence for d in deliveries] == [0, 1, 2, 3]
    assert env.checker.accepted_a == env.checker.delivered_a == 4
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-A-POINTER-WRAP")
async def test_api_a_pointer_wrap(env):
    requests = [_a_request(i) for i in range(10)]
    handles = [env.submit_a(request) for request in requests]
    pattern = [True, False, True, True, False, True, False, False, True, True]
    for value in pattern:
        await env.set_a_out_ready(value)
        await env.wait_cycles(1)
    await env.set_a_out_ready(True)
    for handle in handles:
        await env.await_submit(handle, timeout_cycles=40)
    assert env.checker.accepted_a == 10
    await env.wait_for_deliveries(a=10, timeout_cycles=60)
    deliveries = await _collect(env, "A", requests)
    assert [d.sequence for d in deliveries] == list(range(10))
    assert env.checker.delivered_a == 10
    assert env.checker.outstanding_a == 0
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-A-FIELDS-PATTERNS")
async def test_api_a_fields_patterns(env):
    requests = _a_field_pattern_requests()
    await env.set_a_out_ready(True)
    handles = [env.submit_a(request) for request in requests]
    for handle in handles:
        await env.await_submit(handle, timeout_cycles=40)
    assert env.checker.accepted_a == len(requests)
    await env.wait_for_deliveries(a=len(requests), timeout_cycles=60)
    await _collect(env, "A", requests)
    assert env.checker.delivered_a == len(requests)
    assert env.checker.outstanding_a == 0
    await env.finish(timeout_cycles=30, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-A-SIMUL-STEADY")
async def test_api_a_simul_steady(env):
    await env.set_a_out_ready(False)
    prefill = [_a_request(0), _a_request(1)]
    for request in prefill:
        await env.send_a(request, timeout_cycles=20)
    await env.wait_cycles(1)
    snapshot = env.checker.last_snapshot
    assert int(snapshot["a_out_valid"]) == 1
    assert env.checker.outstanding_a == 2

    await env.set_a_out_ready(True)
    extra = [_a_request(i) for i in range(2, 6)]
    handles = [env.submit_a(request) for request in extra]
    simultaneous = 0
    for _ in range(10):
        await env.wait_cycles(1)
        in_fire, out_fire = _simultaneous(env.checker.last_snapshot, "A")
        if in_fire and out_fire:
            simultaneous += 1
    for handle in handles:
        await env.await_submit(handle, timeout_cycles=30)
    await env.wait_for_deliveries(a=len(prefill) + len(extra), timeout_cycles=40)
    await _collect(env, "A", prefill + extra)
    assert simultaneous >= 2
    assert env.checker.accepted_a == env.checker.delivered_a == 6
    await env.finish(timeout_cycles=30, observe_cycles=4)


# ---------------------------------------------------------------------------
# D channel scenarios
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-D-ORDER-BASIC")
async def test_api_d_order_basic(env):
    single = _d_response(0)
    _, _ = await _send_one_and_check(env, "D", single)
    assert env.checker.accepted_d == env.checker.delivered_d == 1
    assert env.checker.outstanding_d == 0
    snapshot = env.checker.last_snapshot
    assert int(snapshot["a_out_valid"]) == 0
    assert int(snapshot["a_in_ready"]) == 1

    requests = [_d_response(i) for i in range(1, 5)]
    handles = [env.submit_d(request) for request in requests]
    for handle in handles:
        await env.await_submit(handle, timeout_cycles=20)
    assert env.checker.accepted_d == 5
    await env.wait_for_deliveries(d=5, timeout_cycles=30)
    await _collect(env, "D", requests, first_sequence=1)
    assert env.checker.delivered_d == 5
    assert env.checker.outstanding_d == 0
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-D-CAPACITY-EMPTY")
async def test_api_d_capacity_empty(env):
    for _ in range(3):
        await env.wait_cycles(1)
        _assert_empty_levels(env)

    response = _d_response(0)
    await env.send_d(response, timeout_cycles=20)
    accept_cycle = env.cycle_count
    snapshot = env.checker.last_snapshot
    assert int(snapshot["d_out_valid"]) == 1
    assert int(snapshot["d_out_ready"]) == 1
    assert int(snapshot["d_in_valid"]) == 0
    await env.wait_cycles(1)
    assert int(env.checker.last_snapshot["d_in_valid"]) == 0
    delivery = await env.wait_delivery_d(timeout_cycles=20)
    assert delivery.cycle - accept_cycle >= 2
    assert dict(delivery.expected_fields) == response.visible_values()
    assert dict(delivery.observed_fields) == response.visible_values()
    delivery.assert_matches()
    await env.wait_cycles(2)
    _assert_empty_levels(env)
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-D-CAPACITY-FULL")
async def test_api_d_capacity_full(env):
    await env.set_d_in_ready(False)
    requests = [_d_response(i) for i in range(5)]
    for request in requests[:4]:
        await env.send_d(request, timeout_cycles=20)
    handle5 = env.submit_d(requests[4])
    snapshot = await _wait_for_snapshot_value(env, "d_out_valid", 1)
    assert int(snapshot["d_out_ready"]) == 0
    assert int(snapshot["d_in_valid"]) == 1
    assert env.checker.accepted_d == 4
    assert env.checker.outstanding_d == 4
    assert env.checker.delivered_d == 0
    assert not handle5.done()
    await env.wait_cycles(2)
    assert env.checker.accepted_d == 4
    assert not handle5.done()
    await env.set_d_in_ready(True)
    await env.await_submit(handle5, timeout_cycles=20)
    assert env.checker.accepted_d == 5
    await env.wait_for_deliveries(d=5, timeout_cycles=40)
    await _collect(env, "D", requests)
    await env.wait_cycles(1)
    _assert_empty_levels(env)
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-D-BACKPRESSURE-HOLD")
async def test_api_d_backpressure_hold(env):
    await env.set_d_in_ready(False)
    first = _d_response(0)
    await env.send_d(first, timeout_cycles=20)
    await env.wait_cycles(3)
    snapshot = env.checker.last_snapshot
    assert int(snapshot["d_in_valid"]) == 1
    assert int(snapshot["d_in_ready"]) == 0
    held = _output_fields(snapshot, "D")
    assert held == first.visible_values()

    second = _d_response(1)
    handle2 = env.submit_d(second)
    for _ in range(4):
        await env.wait_cycles(1)
        _assert_output_held(env, "D", held)
    await env.await_submit(handle2, timeout_cycles=20)
    assert env.checker.accepted_d == 2
    assert env.checker.delivered_d == 0
    await env.set_d_in_ready(True)
    await _collect(env, "D", [first, second])
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-D-BACKPRESSURE-LIMIT")
async def test_api_d_backpressure_limit(env):
    await env.set_d_in_ready(False)
    requests = [_d_response(i) for i in range(5)]
    for occupancy in (1, 2, 3):
        await env.send_d(requests[occupancy - 1], timeout_cycles=20)
        await env.wait_cycles(1)
        assert env.checker.accepted_d == occupancy
        assert env.checker.outstanding_d == occupancy
        assert int(env.checker.last_snapshot["d_out_ready"]) == 1

    await env.send_d(requests[3], timeout_cycles=20)
    await env.wait_cycles(1)
    assert env.checker.accepted_d == 4
    assert env.checker.outstanding_d == 4
    assert int(env.checker.last_snapshot["d_out_ready"]) == 0

    handle5 = env.submit_d(requests[4])
    snapshot = await _wait_for_snapshot_value(env, "d_out_valid", 1)
    assert int(snapshot["d_out_ready"]) == 0
    await env.wait_cycles(2)
    assert env.checker.accepted_d == 4
    assert not handle5.done()

    await env.set_d_in_ready(True)
    await env.await_submit(handle5, timeout_cycles=20)
    await env.wait_for_deliveries(d=5, timeout_cycles=40)
    await _collect(env, "D", requests)
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-D-NO-BYPASS-EMPTY")
async def test_api_d_no_bypass_empty(env):
    await env.set_d_in_ready(True)
    await env.wait_cycles(1)
    _assert_empty_levels(env)

    response = _d_response(0)
    await env.send_d(response, timeout_cycles=20)
    accept_cycle = env.cycle_count
    snapshot = env.checker.last_snapshot
    assert int(snapshot["d_out_valid"]) == 1
    assert int(snapshot["d_out_ready"]) == 1
    assert int(snapshot["d_in_valid"]) == 0
    assert int(snapshot["d_in_ready"]) == 1
    await env.wait_cycles(1)
    assert int(env.checker.last_snapshot["d_in_valid"]) == 0
    delivery = await env.wait_delivery_d(timeout_cycles=20)
    assert delivery.cycle - accept_cycle >= 2
    assert dict(delivery.expected_fields) == response.visible_values()
    assert dict(delivery.observed_fields) == response.visible_values()
    delivery.assert_matches()
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-D-NO-BYPASS-FULL")
async def test_api_d_no_bypass_full(env):
    await env.set_d_in_ready(False)
    requests = [_d_response(i) for i in range(5)]
    for request in requests[:4]:
        await env.send_d(request, timeout_cycles=20)
    handle5 = env.submit_d(requests[4])
    snapshot = await _wait_for_snapshot_value(env, "d_out_valid", 1)
    assert int(snapshot["d_out_ready"]) == 0
    assert int(snapshot["d_in_valid"]) == 1
    assert env.checker.accepted_d == 4

    await env.set_d_in_ready(True)
    await env.wait_cycles(1)
    snapshot = env.checker.last_snapshot
    assert int(snapshot["d_in_ready"]) == 1
    assert int(snapshot["d_out_valid"]) == 1
    assert int(snapshot["d_out_ready"]) == 0
    assert int(snapshot["d_in_valid"]) == 1
    assert env.checker.accepted_d == 4
    assert not handle5.done()

    await env.await_submit(handle5, timeout_cycles=20)
    await env.wait_for_deliveries(d=5, timeout_cycles=40)
    await _collect(env, "D", requests)
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-D-ORDER-BACKPRESSURE")
async def test_api_d_order_backpressure(env):
    await env.set_d_in_ready(False)
    requests = [_d_response(i) for i in range(4)]
    for request in requests:
        await env.send_d(request, timeout_cycles=20)
    await env.wait_cycles(1)
    assert int(env.checker.last_snapshot["d_in_valid"]) == 1

    await env.set_d_in_ready(True)
    await env.wait_cycles(1)
    assert env.checker.delivered_d == 1
    await env.set_d_in_ready(False)
    await env.wait_cycles(2)
    assert env.checker.delivered_d == 1
    await env.set_d_in_ready(True)
    await env.wait_cycles(1)
    assert env.checker.delivered_d == 2
    await env.set_d_in_ready(False)
    await env.wait_cycles(1)
    assert env.checker.delivered_d == 2
    await env.set_d_in_ready(True)

    deliveries = await _collect(env, "D", requests)
    assert [d.sequence for d in deliveries] == [0, 1, 2, 3]
    assert env.checker.accepted_d == env.checker.delivered_d == 4
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-D-POINTER-WRAP")
async def test_api_d_pointer_wrap(env):
    requests = [_d_response(i) for i in range(10)]
    handles = [env.submit_d(request) for request in requests]
    pattern = [True, False, True, True, False, True, False, False, True, True]
    for value in pattern:
        await env.set_d_in_ready(value)
        await env.wait_cycles(1)
    await env.set_d_in_ready(True)
    for handle in handles:
        await env.await_submit(handle, timeout_cycles=40)
    assert env.checker.accepted_d == 10
    await env.wait_for_deliveries(d=10, timeout_cycles=60)
    deliveries = await _collect(env, "D", requests)
    assert [d.sequence for d in deliveries] == list(range(10))
    assert env.checker.delivered_d == 10
    assert env.checker.outstanding_d == 0
    await env.finish(timeout_cycles=20, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-D-FIELDS-PATTERNS")
async def test_api_d_fields_patterns(env):
    requests = _d_field_pattern_requests()
    await env.set_d_in_ready(True)
    handles = [env.submit_d(request) for request in requests]
    for handle in handles:
        await env.await_submit(handle, timeout_cycles=40)
    assert env.checker.accepted_d == len(requests)
    await env.wait_for_deliveries(d=len(requests), timeout_cycles=60)
    await _collect(env, "D", requests)
    assert env.checker.delivered_d == len(requests)
    assert env.checker.outstanding_d == 0
    await env.finish(timeout_cycles=30, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-D-SIMUL-STEADY")
async def test_api_d_simul_steady(env):
    await env.set_d_in_ready(False)
    prefill = [_d_response(0), _d_response(1)]
    for response in prefill:
        await env.send_d(response, timeout_cycles=20)
    await env.wait_cycles(1)
    snapshot = env.checker.last_snapshot
    assert int(snapshot["d_in_valid"]) == 1
    assert env.checker.outstanding_d == 2

    await env.set_d_in_ready(True)
    extra = [_d_response(i) for i in range(2, 6)]
    handles = [env.submit_d(response) for response in extra]
    simultaneous = 0
    for _ in range(10):
        await env.wait_cycles(1)
        in_fire, out_fire = _simultaneous(env.checker.last_snapshot, "D")
        if in_fire and out_fire:
            simultaneous += 1
    for handle in handles:
        await env.await_submit(handle, timeout_cycles=30)
    await env.wait_for_deliveries(d=len(prefill) + len(extra), timeout_cycles=40)
    await _collect(env, "D", prefill + extra)
    assert simultaneous >= 2
    assert env.checker.accepted_d == env.checker.delivered_d == 6
    await env.finish(timeout_cycles=30, observe_cycles=4)


# ---------------------------------------------------------------------------
# Cross-channel independence scenarios
# ---------------------------------------------------------------------------


@pytest.mark.api
@pytest.mark.scenario("S-INDEP-A-STALL-D-FLOW")
async def test_api_indep_a_stall_d_flow(env):
    await env.set_a_out_ready(False)
    a_requests = [_a_request(i) for i in range(4)]
    for request in a_requests:
        await env.send_a(request, timeout_cycles=20)
    await env.wait_cycles(1)
    assert env.checker.accepted_a == 4
    assert env.checker.outstanding_a == 4
    assert int(env.checker.last_snapshot["a_in_ready"]) == 0

    d_requests = [_d_response(i) for i in range(3)]
    for response in d_requests:
        await env.send_d(response, timeout_cycles=20)
    await env.wait_for_deliveries(d=3, timeout_cycles=30)
    await _collect(env, "D", d_requests)
    assert env.checker.delivered_d == 3
    assert env.checker.delivered_a == 0

    await env.set_a_out_ready(True)
    await env.wait_for_deliveries(a=4, timeout_cycles=40)
    await _collect(env, "A", a_requests)
    assert env.checker.delivered_a == 4
    assert env.checker.accepted_d == env.checker.delivered_d == 3
    await env.finish(timeout_cycles=30, observe_cycles=4)


@pytest.mark.api
@pytest.mark.scenario("S-INDEP-D-STALL-A-FLOW")
async def test_api_indep_d_stall_a_flow(env):
    await env.set_d_in_ready(False)
    d_requests = [_d_response(i) for i in range(4)]
    for response in d_requests:
        await env.send_d(response, timeout_cycles=20)
    await env.wait_cycles(1)
    assert env.checker.accepted_d == 4
    assert env.checker.outstanding_d == 4
    assert int(env.checker.last_snapshot["d_out_ready"]) == 0

    a_requests = [_a_request(i) for i in range(3)]
    for request in a_requests:
        await env.send_a(request, timeout_cycles=20)
    await env.wait_for_deliveries(a=3, timeout_cycles=30)
    await _collect(env, "A", a_requests)
    assert env.checker.delivered_a == 3
    assert env.checker.delivered_d == 0

    await env.set_d_in_ready(True)
    await env.wait_for_deliveries(d=4, timeout_cycles=40)
    await _collect(env, "D", d_requests)
    assert env.checker.delivered_d == 4
    assert env.checker.accepted_a == env.checker.delivered_a == 3
    await env.finish(timeout_cycles=30, observe_cycles=4)



# ---------------------------------------------------------------------------
# Reset observable-boundary coverage (partial; system cancellation is open O-3)
# ---------------------------------------------------------------------------


@pytest.mark.api
async def test_api_reset_observable_recovery(env):
    """Observe reset with in-flight entries, then verify a fresh post-reset flow.

    REQ-RESET / C-RESET observable part only: reset is asserted while accepted
    entries are outstanding (so the reset observation bin is exercised), the
    post-release empty levels are checked, and new legal transactions after
    reset are compared field-by-field against the independent input history and
    two-stage FIFO model.  This test does NOT claim the still-open O-3 system
    semantics for in-flight cancellation, partial-write terminal state, RAM
    uninitialized visibility, or post-release admission timing; those remain
    deferred in S-RESET-BOUNDARY.
    """

    await env.set_a_out_ready(False)
    await env.set_d_in_ready(False)
    a_inflight = [_a_request(0), _a_request(1)]
    d_inflight = [_d_response(0), _d_response(1)]
    for request in a_inflight:
        await env.send_a(request, timeout_cycles=20)
    for response in d_inflight:
        await env.send_d(response, timeout_cycles=20)
    await env.wait_cycles(1)
    assert env.checker.accepted_a == 2
    assert env.checker.delivered_a == 0
    assert env.checker.outstanding_a == 2
    assert env.checker.accepted_d == 2
    assert env.checker.delivered_d == 0
    assert env.checker.outstanding_d == 2

    await env.reset(cycles=4)
    _assert_empty_levels(env)

    await env.set_a_out_ready(True)
    await env.set_d_in_ready(True)
    fresh_a = _a_request(5)
    fresh_d = _d_response(5)
    await env.send_a(fresh_a, timeout_cycles=20)
    a_accept_cycle = env.cycle_count
    await env.send_d(fresh_d, timeout_cycles=20)
    d_accept_cycle = env.cycle_count

    await env.wait_for_deliveries(a=1, d=1, timeout_cycles=30)
    delivery_a = await env.wait_delivery_a(timeout_cycles=20)
    delivery_d = await env.wait_delivery_d(timeout_cycles=20)
    assert delivery_a.channel == "A"
    assert delivery_a.sequence == 0
    assert delivery_a.cycle - a_accept_cycle >= 2
    assert dict(delivery_a.expected_fields) == fresh_a.visible_values()
    assert dict(delivery_a.observed_fields) == fresh_a.visible_values()
    delivery_a.assert_matches()
    assert delivery_d.channel == "D"
    assert delivery_d.sequence == 0
    assert delivery_d.cycle - d_accept_cycle >= 2
    assert dict(delivery_d.expected_fields) == fresh_d.visible_values()
    assert dict(delivery_d.observed_fields) == fresh_d.visible_values()
    delivery_d.assert_matches()
    assert env.checker.accepted_a == env.checker.delivered_a == 1
    assert env.checker.accepted_d == env.checker.delivered_d == 1
    assert env.checker.outstanding_a == env.checker.outstanding_d == 0
    await env.finish(timeout_cycles=20, observe_cycles=4)
