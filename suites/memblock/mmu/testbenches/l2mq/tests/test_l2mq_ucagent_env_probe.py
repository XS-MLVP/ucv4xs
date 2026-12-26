"""Environment smoke self-checks for the L2TlbMissQueue transaction environment."""

import pytest

from suites.memblock.mmu.testbenches.l2mq.env.ucagent import Request


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_fixture_basic(uca_l2mq_env):
    env = uca_l2mq_env
    env.check_widths()
    env.check_spec_widths()
    first = Request(vpn=0x123, s2xlate=1, source=2, is_llptw=1)
    second = Request(vpn=0, s2xlate=0, source=0, is_llptw=0)
    r1 = await env.offer(first, out_ready=0)
    assert r1.accepted and not r1.delivered
    r2 = await env.offer(second, out_ready=0)
    assert r2.accepted and not r2.delivered
    held = await env.backpressure(2)
    assert all(not r.delivered for r in held)
    d1 = await env.receive()
    assert d1.delivered_request.vpn == first.vpn
    d2 = await env.receive()
    assert d2.delivered_request.vpn == second.vpn
    await env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_fixture_flush(uca_l2mq_env):
    env = uca_l2mq_env
    await env.offer(Request(vpn=1, s2xlate=0, source=0, is_llptw=0), out_ready=0)
    await env.offer(Request(vpn=2, s2xlate=0, source=0, is_llptw=0), out_ready=0)
    flushed = await env.cycle(in_valid=0, out_ready=1, flush={"sfence": 1})
    assert flushed.flush_active
    assert flushed.delivered_request.vpn == 1
    assert len(env.model) == 0
    after = await env.cycle(in_valid=0, out_ready=1)
    assert after.out_valid == 0
    accepted = await env.offer(
        Request(vpn=3, s2xlate=0, source=0, is_llptw=0), out_ready=1
    )
    assert accepted.accepted
    delivered = await env.receive()
    assert delivered.delivered_request.vpn == 3
    await env.finish()


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_fixture_async_reset(uca_l2mq_env):
    env = uca_l2mq_env
    await env.offer(
        Request(vpn=0x11, s2xlate=0, source=0, is_llptw=0), out_ready=0
    )
    assert len(env.model) == 1
    results = await env.reset(
        hold_cycles=2,
        in_valid=1,
        req=Request(vpn=0x22, s2xlate=0, source=0, is_llptw=0),
    )
    first = results[0]
    assert first.reset_active
    assert first.clock_level == 0
    assert first.out_valid == 0
    assert len(env.model) == 0
    await env.finish()
