"""Smoke the public history API using the contract's literal lane-15 answer."""

from ..transactions import SampleKind
from .test_basic_api import PLAN


async def test_smoke(arbiter_env):
    async with arbiter_env(sample_budget=4) as agent:
        for frame, offers, expected in PLAN:
            checked = await agent.evaluate(frame, kind=SampleKind.HISTORY, offers=offers)
            sample = checked.observation
            accepts = tuple(lane for lane in range(16)
                            if sample.valid_mask & sample.ingress_ready_mask & (1 << lane))
            assert (sample.ingress_ready_mask, sample.out_valid, sample.out_payload,
                    accepts, bool(sample.out_valid and sample.ready), checked.accepted_uid) == expected
        agent.finish()
