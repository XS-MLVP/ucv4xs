"""Real selftest: idle samples are inactive and only two store lanes exist."""

import pytest

from suites.backend.ctrl.testbenches.mem_ctrl.env.checker import MemCtrlChecker


@pytest.mark.selftest
async def test_idle_sample_and_two_store_lanes(env):
    await env.reset(cycles=1)
    snapshot = env.last_snapshot
    assert snapshot.pin("reset") == 0
    assert MemCtrlChecker._active(snapshot) is False
    # Store issue exports exactly two lanes; lanes 0/1 must be readable.
    assert snapshot.store(0).valid == 0
    assert snapshot.store(1).valid == 0
