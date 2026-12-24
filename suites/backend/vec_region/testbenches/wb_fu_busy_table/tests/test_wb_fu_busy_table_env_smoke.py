"""Environment plumbing smoke check on the real native DUT (not a functional case)."""

import pytest


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_plumbing_smoke(wb_fu_busy_table__env):
    env = wb_fu_busy_table__env
    await env.reset()
    snapshot = await env.offer(3, 0)
    assert snapshot["busy3"] == 0x001
    assert snapshot["busy4"] == 0x000
    snapshot = await env.idle(1)
    assert snapshot["busy3"] == 0x000

    snapshot = await env.offer(3, 3)
    assert snapshot["busy3"] == 0x008
    await env.reset()
    snapshot = await env.offer(3, 0)
    assert snapshot["busy3"] == 0x001
    assert snapshot["busy4"] == 0x000

    result = await env.finish()
    assert result["checked_edges"] >= 6
    assert result["captured_edges"] == result["checked_edges"]
    assert result["release_pending"] is False
