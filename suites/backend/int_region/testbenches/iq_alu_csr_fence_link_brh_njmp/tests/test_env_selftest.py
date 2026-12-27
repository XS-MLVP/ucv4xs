"""Environment and comparator self-checks (not DUT functional coverage)."""

import copy

import pytest
from toffee import ScoreboardMismatch

from suites.backend.int_region.testbenches.iq_alu_csr_fence_link_brh_njmp.transactions import EnqTransaction


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_sampling_and_comparison_control(iq_alu_csr_fence_link_brh_njmp_env):
    """Sample a real post-reset edge and reject one controlled field change."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    async with env:
        snapshot = await env.reset()
        actual = {
            "ready": snapshot.post_enq_ready,
            "deq0_valid": snapshot.deq_valid(0),
            "deq1_valid": snapshot.deq_valid(1),
            "wakeup_valid": snapshot.wakeup_valid,
        }
        expected = {
            "ready": 1,
            "deq0_valid": 0,
            "deq1_valid": 0,
            "wakeup_valid": 0,
        }
        env.compare(expected=expected, actual=actual)

        wrong = copy.deepcopy(actual)
        wrong["ready"] ^= 1
        with pytest.raises(ScoreboardMismatch):
            env.compare(expected=expected, actual=wrong)


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_enqueue_driver_acceptance(iq_alu_csr_fence_link_brh_njmp_env):
    """Verify the single input driver records a real shared-ready acceptance."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    tx = EnqTransaction(
        uid=1,
        fu_type=1 << 6,
        rob_value=0x12,
        ftq_value=3,
        fu_op_type=0x2A,
        imm=0x55AA,
        pdest=7,
        rf_wen=True,
    )
    async with env:
        await env.reset()
        snapshot = await env.enqueue(tx, lane=0, timeout_cycles=8)
        assert snapshot.enq_ready == 1
        assert (snapshot.cycle, (0,)) in env.accepted_events
