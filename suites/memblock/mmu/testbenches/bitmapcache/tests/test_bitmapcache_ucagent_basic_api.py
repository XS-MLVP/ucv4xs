"""Basic real-DUT API transactions: issue, accept, first response, compare, finish."""

import pytest

from suites.memblock.mmu.testbenches.bitmapcache.env.ucagent import SPEC_REPLY_WIDTHS, ExpectedReply


def make_tag(tag25, group, byte_sel=0, low3=0):
    """Build a 36-bit query/fill tag: [35:11]=tag25, [10:6]=group, [5:3]=byte."""
    return (tag25 << 11) | (group << 6) | (byte_sel << 3) | low3


@pytest.mark.api
@pytest.mark.scenario("S-LOOKUP-MATCH")
async def test_api_fill_query_hit_first_response(uca_bitmapcache_env):
    """Fill one entry, accept a matching query, check first response and compare."""
    env = uca_bitmapcache_env
    await env.reset()
    tag25 = 0x12345
    group = 0
    byte_sel = 2
    tag = make_tag(tag25, group, byte_sel=byte_sel)
    data = 0x0807060504030201
    await env.fill(tag, data)

    request = env.send_query(0x5A, tag)
    acceptance = await env.wait_accept(request, timeout_cycles=8)
    assert acceptance.request == request
    assert acceptance.snapshot.request_ready == 1

    early = await env.cycle()
    assert early.tick == acceptance.tick + 1
    assert early.response_valid == 0

    env.set_inputs(io_resp_ready=1)
    presented = await env.cycle()
    assert presented.tick == acceptance.tick + 2
    assert presented.response_valid == 1
    assert presented.reply.order == 0x5A

    expected = ExpectedReply(
        hit=1,
        cfs=(data >> (8 * byte_sel)) & 0xFF,
        order=0x5A,
    )
    reply = env.check_reply("M-MATCH-HIT", expected=expected, snapshot=presented)
    assert reply.widths == SPEC_REPLY_WIDTHS

    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["accepted"] == 1
    assert result["consumed"] == 1
    assert result["inflight"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-LOOKUP-MATCH")
async def test_api_query_miss_full_compare(uca_bitmapcache_env):
    """A filled group queried with an unmatched tag misses and returns lane-3 byte."""
    env = uca_bitmapcache_env
    await env.reset()
    group = 2
    fills = [
        (0x10000, 0x1111111111111111),
        (0x10001, 0x2222222222222222),
        (0x10002, 0x3333333333333333),
        (0x10003, 0x4444444444444444),
    ]
    for tag25, data in fills:
        await env.fill(make_tag(tag25, group), data)

    byte_sel = 5
    miss_tag = make_tag(0x10004, group, byte_sel=byte_sel)
    await env.offer_query(0x33, miss_tag, timeout_cycles=8)
    reply = await env.receive_reply(timeout_cycles=8)

    expected = ExpectedReply(
        hit=0,
        cfs=(fills[-1][1] >> (8 * byte_sel)) & 0xFF,
        order=0x33,
    )
    env.check_reply("M-MATCH-MISS", expected=expected, snapshot=reply)

    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-CANCEL-RESET")
async def test_api_async_reset_clears_reply_and_reaccepts(uca_bitmapcache_env):
    """Reset clears a valid reply asynchronously, keeps ready high, and first query misses."""
    env = uca_bitmapcache_env
    await env.reset()
    tag = make_tag(0x0CAFE, group=7, byte_sel=0)
    await env.fill(tag, 0x0102030405060708)
    await env.offer_query(0x77, tag, timeout_cycles=8)
    assert env.inflight == 1

    early = await env.cycle()
    assert early.response_valid == 0
    presented = await env.cycle()
    assert presented.response_valid == 1

    reset_snapshots = await env.reset(hold_cycles=1, release_cycles=0)
    reset_snap = reset_snapshots[0]
    env.check(
        "M-CR-CLEAR",
        expected=(0, 1),
        actual=(reset_snap.response_valid, reset_snap.request_ready),
    )
    assert env.inflight == 0

    request = env.send_query(0x66, tag)
    tick_before = env.tick
    acceptance = await env.wait_accept(request, timeout_cycles=8)
    assert acceptance.tick == tick_before
    assert acceptance.snapshot.request_ready == 1
    reply = await env.receive_reply(timeout_cycles=8)
    env.check(
        "M-CR-ACCEPT",
        expected=(0, 0x66),
        actual=(reply.hit, reply.order),
    )

    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.api
@pytest.mark.scenario("S-LOOKUP-MATCH")
async def test_api_finish_requires_real_consumption(uca_bitmapcache_env):
    """finish never clears an accepted obligation; a real consumed reply settles it."""
    env = uca_bitmapcache_env
    await env.reset()
    tag = make_tag(0x1BEEF, group=3, byte_sel=1)
    data = 0x1122334455667788
    await env.fill(tag, data)
    await env.offer_query(0x44, tag, timeout_cycles=8)
    assert env.inflight == 1

    with pytest.raises(TimeoutError, match="accepted obligation"):
        await env.finish(timeout_cycles=0, observe_cycles=0)
    assert env.inflight == 1

    reply = await env.receive_reply(timeout_cycles=8)
    env.check_reply(
        "M-MATCH-HIT",
        expected=ExpectedReply(hit=1, cfs=(data >> 8) & 0xFF, order=0x44),
        snapshot=reply,
    )

    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["issued"] == 1
    assert result["accepted"] == 1
    assert result["consumed"] == 1
    assert result["inflight"] == 0
