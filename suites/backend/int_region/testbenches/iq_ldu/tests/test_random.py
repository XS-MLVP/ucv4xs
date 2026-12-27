"""Replayable random payload/dual-enqueue coverage on the real DUT."""
import os

import random

import pytest

from suites.backend.int_region.testbenches.iq_ldu.checker import compare_deq_fields, compare_deq_identity
from suites.backend.int_region.testbenches.iq_ldu.model import QueueOracle
from suites.backend.int_region.testbenches.iq_ldu.transactions import Uop


@pytest.mark.random
@pytest.mark.api
@pytest.mark.scenario("S-PAYLOAD-MATCH")
@pytest.mark.asyncio
async def test_random_dual_payload_preservation(iq_ldu_env, iq_ldu_check, request):
    """Replay legal random payloads through two enqueue ports and compare all fields."""
    env = iq_ldu_env
    ut_check = iq_ldu_check
    seed = int(os.environ.get("UCV_SEED", "1"))
    rng = random.Random(seed)
    async with env.execution():
        await env.reset()
        for index in range(4):
            base = 0xA0 + index * 2
            uops = []
            for offset in (0, 1):
                uid = (base + offset) & 0xFF
                uops.append(
                    Uop(
                        uid=uid,
                        fu_op_type=rng.randrange(0, 1 << 12),
                        imm=rng.randrange(0, 1 << 32),
                        pdest=rng.randrange(0, 256),
                        ftq_value=rng.randrange(0, 64),
                        ftq_offset=rng.randrange(0, 32),
                        channel=rng.randrange(0, 8),
                        is_rvc=rng.randrange(0, 2),
                        rf_wen=rng.randrange(0, 2),
                        fp_wen=rng.randrange(0, 2),
                        vec_wen=rng.randrange(0, 2),
                        v0_wen=rng.randrange(0, 2),
                    )
                )
            await env.send_dual(*uops)
            for _ in range(2):
                deq = await env.receive_deq(timeout_cycles=20)
                expected_uop = env.oracle.pop_expected()
                compare_deq_fields(
                    ut_check,
                    "M-PAYLOAD-FIELDS",
                    QueueOracle.expected_deq(expected_uop),
                    deq,
                )
                compare_deq_identity(
                    ut_check, "M-PAYLOAD-IDENTITY", expected_uop, deq
                )
        await env.finish(observe_cycles=2)
