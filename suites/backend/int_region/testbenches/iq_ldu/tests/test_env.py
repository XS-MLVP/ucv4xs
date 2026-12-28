"""Environment and comparison-chain self-checks (not DUT functional credit)."""

import pytest
from toffee import ScoreboardMismatch


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_reset_and_snapshot(iq_ldu_env):
    """The real DUT fixture, clock backend and monitor produce a clean sample."""
    env = iq_ldu_env
    async with env.execution():
        await env.reset()
        snapshot = env.sample()
        assert snapshot.enq_ready == 1
        assert snapshot.deq_valid == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_ut_check_accepts_match_and_rejects_one_field(iq_ldu_check):
    """The same comparison path passes a positive sample and rejects one edit."""
    ut_check = iq_ldu_check
    expected = {"deq_robIdx_value": 7, "deq_pdest": 7}
    actual = dict(expected)
    ut_check("M-PAYLOAD-FIELDS", expected=expected, actual=actual)

    wrong = dict(actual)
    wrong["deq_pdest"] = 8
    with pytest.raises(ScoreboardMismatch):
        ut_check("M-PAYLOAD-FIELDS", expected=expected, actual=wrong)
