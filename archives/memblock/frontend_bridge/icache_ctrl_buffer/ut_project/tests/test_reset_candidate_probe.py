"""Targeted dynamic probe for static reset candidates.

Probe (not a functional PASS claim): hold legal A/D valid with distinct payloads
while asynchronous reset is asserted and observe on the real native DUT whether
the ports present valid&&ready during reset, whether the offered entries are
accepted or delivered after reset release, and whether fresh post-reset traffic
still works.  These observations address static candidates
S-RESET-A-HANDSHAKE-1, S-RESET-D-HANDSHAKE-1 and S-RESET-RAM-1; the independent
reset contract O-3 remains open, so this test only records behavior and does not
declare the reset-period admission semantics correct or defective.
"""

import asyncio

import pytest

from transactions import ARequest, DResponse


def _probe_a() -> ARequest:
    return ARequest(
        opcode=0xA,
        param=0x5,
        size=0x2,
        source=0x11,
        address=0x2AA_1234,
        mask=0xA5,
        data=0x0BAD_F00D_CAFE_BEEF,
        corrupt=1,
    )


def _fresh_a() -> ARequest:
    return ARequest(
        opcode=0x3,
        param=0x2,
        size=0x1,
        source=0x0C,
        address=0x155_5678,
        mask=0x5A,
        data=0x1357_9BDF_2468_ACE0,
        corrupt=0,
    )


def _probe_d() -> DResponse:
    return DResponse(
        opcode=0xC,
        size=0x3,
        source=0x1A,
        data=0xDEAD_BEEF_0123_4567,
    )


def _fresh_d() -> DResponse:
    return DResponse(
        opcode=0x4,
        size=0x1,
        source=0x07,
        data=0x7654_3210_FEDC_BA98,
    )


@pytest.mark.api
async def test_reset_period_valid_handshake_probe(env):
    probe_a = _probe_a()
    probe_d = _probe_d()

    reset_task = asyncio.create_task(env.reset(cycles=8))
    saw_reset = False
    for _ in range(4):
        await env.wait_cycles(1)
        snapshot = env.checker.last_snapshot
        if snapshot is not None and int(snapshot["reset"]) == 1:
            saw_reset = True
            break
    assert saw_reset, "reset was not observed in the sampled snapshot"

    a_task = asyncio.create_task(env.send_a(probe_a, timeout_cycles=10))
    d_task = asyncio.create_task(env.send_d(probe_d, timeout_cycles=10))
    await asyncio.gather(a_task, d_task)

    snapshot = env.checker.last_snapshot
    assert snapshot is not None
    assert int(snapshot["reset"]) == 1
    assert int(snapshot["a_in_valid"]) == 1
    assert int(snapshot["a_in_ready"]) == 1
    assert int(snapshot["d_out_valid"]) == 1
    assert int(snapshot["d_out_ready"]) == 1
    # The checker/sampling contract must not count reset-period port handshakes
    # as accepted entries while reset is asserted.
    assert env.checker.accepted_a == 0
    assert env.checker.accepted_d == 0

    await reset_task
    await env.wait_cycles(3)
    snapshot = env.checker.last_snapshot
    assert int(snapshot["reset"]) == 0
    assert int(snapshot["a_out_valid"]) == 0
    assert int(snapshot["d_in_valid"]) == 0
    assert env.checker.delivered_a == 0
    assert env.checker.delivered_d == 0
    assert env.checker.accepted_a == 0
    assert env.checker.accepted_d == 0

    fresh_a = _fresh_a()
    fresh_d = _fresh_d()
    await env.send_a(fresh_a, timeout_cycles=20)
    a_accept_cycle = env.cycle_count
    await env.send_d(fresh_d, timeout_cycles=20)
    d_accept_cycle = env.cycle_count
    await env.wait_for_deliveries(a=1, d=1, timeout_cycles=30)
    delivery_a = await env.wait_delivery_a(timeout_cycles=20)
    delivery_d = await env.wait_delivery_d(timeout_cycles=20)

    assert delivery_a.channel == "A"
    assert delivery_d.channel == "D"
    assert delivery_a.cycle - a_accept_cycle >= 2
    assert delivery_d.cycle - d_accept_cycle >= 2
    assert dict(delivery_a.expected_fields) == fresh_a.visible_values()
    assert dict(delivery_a.observed_fields) == fresh_a.visible_values()
    delivery_a.assert_matches()
    assert dict(delivery_d.expected_fields) == fresh_d.visible_values()
    assert dict(delivery_d.observed_fields) == fresh_d.visible_values()
    delivery_d.assert_matches()
    assert dict(delivery_a.observed_fields) != probe_a.visible_values()
    assert dict(delivery_d.observed_fields) != probe_d.visible_values()
    assert env.checker.accepted_a == env.checker.delivered_a == 1
    assert env.checker.accepted_d == env.checker.delivered_d == 1
    assert env.checker.outstanding_a == env.checker.outstanding_d == 0
    await env.finish(timeout_cycles=20, observe_cycles=4)
