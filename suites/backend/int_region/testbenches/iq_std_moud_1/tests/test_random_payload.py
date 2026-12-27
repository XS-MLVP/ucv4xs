"""Replayable constrained-random payload checks on the real DUT."""

from __future__ import annotations
import os

import random

import pytest

from suites.backend.int_region.testbenches.iq_std_moud_1.checker import check_issue_payload
from suites.backend.int_region.testbenches.iq_std_moud_1.transactions import FU_MOU, FU_STU, MicroOp


@pytest.mark.random
@pytest.mark.scenario("S-PAYLOAD")
async def test_random_legal_payload(iq_std_moud_1_env, iq_std_moud_1_check, request):
    env = iq_std_moud_1_env
    ut_check = iq_std_moud_1_check
    seed = int(os.environ.get("UCV_SEED", "1"))
    rng = random.Random(seed)
    await env.reset()

    for index in range(8):
        op = MicroOp(
            rob_idx=0xA0 + index,
            rob_flag=rng.randrange(2),
            rob_is_former=rng.randrange(2),
            channel=rng.randrange(8),
            fu_type=rng.choice((FU_STU, FU_MOU)),
            fu_op_type=rng.randrange(0x1000),
            psrc=rng.randrange(32),
            src_type=rng.randrange(2),
            src_state=1,
            reg_cache_idx=rng.randrange(64),
            is_rvc=rng.randrange(2),
            sq_idx_first=rng.randrange(2),
            sq_idx_second=rng.randrange(2),
            sq_idx=rng.randrange(64),
        )
        offered = await env.send(op)
        assert offered.accepted_0
        issue = await env.receive(timeout_cycles=8)
        assert issue.op == op
        check_issue_payload(ut_check, op, issue)
        env.coverage.sample_payload(
            fu_kind=env.observed_fu_kind(issue),
            rob_flag=issue.rob_flag,
            sqidx_flags=op.sq_idx_first | (op.sq_idx_second << 1),
            lrq_wakeup=issue.lrq_wakeup,
        )

    before = len(env.issues)
    tail = await env.finish(observe_cycles=2)
    assert not any(event.deq_valid for event in tail)
    assert len(env.issues) == before
