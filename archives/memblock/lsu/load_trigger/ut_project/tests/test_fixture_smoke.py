"""Fixture registration smoke test for the native MemTrigger DUT."""

import pytest


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_native_dut_fixture(env):
    """The root fixtures must yield a live native DUT and tear down cleanly."""
    assert env.dut is not None
    assert env.dut.GetSimulator() == "verilator"
    result = await env.reset()
    assert result.checked is True
    assert result.expected == 0xF
    assert result.actual == 0xF
    assert env.trigger_action == 0xF
    summary = await env.finish()
    assert summary["ledger"]["checked"] == 1
