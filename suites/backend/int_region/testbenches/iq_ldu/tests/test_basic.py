"""Basic API functional test on the real IssueQueueLdu RTL."""

import pytest

from suites.backend.int_region.testbenches.iq_ldu.checker import compare_deq_fields, compare_deq_identity
from suites.backend.int_region.testbenches.iq_ldu.model import QueueOracle
from suites.backend.int_region.testbenches.iq_ldu.transactions import Uop


@pytest.mark.api
@pytest.mark.scenario("S-ENQ-BASIC")
@pytest.mark.asyncio
async def test_single_uop_roundtrip(iq_ldu_env, iq_ldu_check):
    """Accept one legal LDU uop, observe its first dequeue, and settle."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    async with env.execution():
        await env.reset()
        uop = Uop(
            uid=0x17,
            fu_op_type=0x123,
            imm=0xCAFE1234,
            pdest=0x2A,
            ftq_value=0x11,
            ftq_offset=0x0A,
            channel=3,
            rf_wen=1,
        )
        accepted = await env.send(uop, port=0)
        assert accepted.enq_ready == 1

        deq = await env.receive_deq(timeout_cycles=16)
        expected_uop = env.oracle.pop_expected()
        compare_deq_fields(
            ut_check,
            "M-ENQ-SINGLE",
            QueueOracle.expected_deq(expected_uop),
            deq,
        )

        env.coverage.sample("M-ENQ-SINGLE", uid=uop.uid)

        dual0 = Uop(uid=0x18)
        dual1 = Uop(uid=0x19)
        await env.send_dual(dual0, dual1)
        for _ in range(2):
            dual_deq = await env.receive_deq(timeout_cycles=16)
            expected_dual = env.oracle.pop_expected()
            compare_deq_identity(ut_check, "M-ENQ-DUAL", expected_dual, dual_deq)
            env.coverage.sample("M-ENQ-DUAL", uid=expected_dual.uid)
        await env.finish(observe_cycles=2)
