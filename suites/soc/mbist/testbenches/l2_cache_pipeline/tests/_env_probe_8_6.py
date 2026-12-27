"""Opt-in implementation smoke for the stage 8.6 environment lifecycle."""

import pytest

from suites.soc.mbist.testbenches.l2_cache_pipeline.env.transactions import Expectation, IDLE, PortsExpected


pytestmark = pytest.mark.selftest


async def test_env_opens_and_closes_on_real_dut(l2_cache_pipeline_env):
    source = "current L2Cache reset/idle baseline; implementation smoke only"
    baseline = Expectation(PortsExpected((IDLE,) * 5, 0, None), source)
    async with l2_cache_pipeline_env(capture=False, startup_expect=None) as agent:
        boundary = await agent.settle(baseline)
        assert boundary.sequence == 1
        assert boundary.phase == "interedge"
        assert boundary.tick == 0
        assert boundary.snapshot.clock == 0
        assert boundary.snapshot.reset == 0
        assert boundary.snapshot.incoming == IDLE
        assert boundary.snapshot.lanes == (IDLE,) * 5
        assert boundary.snapshot.feedback_ack == (0,) * 5
        assert boundary.snapshot.feedback_data == (0,) * 5
        assert boundary.snapshot.ack == 0
        agent.finish()
