"""Reproducible constrained-random scenario for the real IssueQueue DUT."""
import os

import random

import pytest

from suites.backend.int_region.testbenches.iq_alu_csr_fence_link_brh_njmp.model import (
    FU_ALU,
    FU_BRH,
    FU_CSR,
    FU_FENCE,
    FU_JMP,
    FU_LINK,
    expected_deq_port,
    expected_port0_payload,
    expected_port1_payload,
    expected_wakeup,
)
from suites.backend.int_region.testbenches.iq_alu_csr_fence_link_brh_njmp.transactions import EnqTransaction


@pytest.mark.asyncio
@pytest.mark.random
@pytest.mark.scenario("Q-DEQ-ELIGIBILITY")
@pytest.mark.scenario("Q-DEQ-PAYLOAD")
@pytest.mark.scenario("Q-WAKEUP-OUT")
async def test_random_payload_port_and_wakeup(iq_alu_csr_fence_link_brh_njmp_env, iq_alu_csr_fence_link_brh_njmp_check, request):
    """Randomize all six fuTypes and payload fields with the native seed."""
    env = iq_alu_csr_fence_link_brh_njmp_env
    ut_check = iq_alu_csr_fence_link_brh_njmp_check
    seed = int(os.environ.get("UCV_SEED", "1"))
    rng = random.Random(seed)
    fu_types = (FU_ALU, FU_CSR, FU_FENCE, FU_LINK, FU_BRH, FU_JMP)
    used_robs = set()
    transactions = []
    for uid in range(16):
        rob_value = rng.randrange(256)
        while rob_value in used_robs:
            rob_value = (rob_value + 1) & 0xFF
        used_robs.add(rob_value)
        transactions.append(
            EnqTransaction(
                uid=1000 + uid,
                fu_type=rng.choice(fu_types),
                rob_value=rob_value,
                ftq_value=rng.randrange(64),
                ftq_offset=rng.randrange(32),
                fu_op_type=rng.randrange(4096),
                imm=rng.randrange(1 << 32),
                sel_imm=rng.randrange(16),
                pdest=rng.randrange(256),
                rf_wen=bool(rng.randrange(2)),
                psrc_0=rng.randrange(256),
                psrc_1=rng.randrange(256),
                rob_flag=bool(rng.randrange(2)),
                rob_is_former=bool(rng.randrange(2)),
                ftq_flag=bool(rng.randrange(2)),
                channel_idx=rng.randrange(8),
                is_rvc=bool(rng.randrange(2)),
                pred_taken=bool(rng.randrange(2)),
                ras_action=rng.randrange(4),
            )
        )

    by_rob = {tx.rob_value: tx for tx in transactions}
    replace_rc_idx = 0x2A
    async with env:
        await env.reset()
        env.set_replace_rc_idx(replace_rc_idx)
        for transaction in transactions:
            lane = rng.randrange(2)
            await env.offer(transaction, lane=lane, timeout_cycles=20)
            event = None
            for _ in range(40):
                for dequeue in env.deq_events:
                    if dequeue.rob_value == transaction.rob_value:
                        event = dequeue
                        break
                if event is not None:
                    break
                await env.step({})

            expected_port = expected_deq_port(transaction.fu_type)
            actual_port = event.port if event is not None else None
            actual_payload = {}
            if event is not None:
                actual_payload = event.payload()
            env.coverage.sample_issue(
                eligible_port=actual_port if actual_port is not None else 0,
                mutex_ok=actual_port == expected_port,
                payload_port=actual_port if actual_port is not None else 0,
            )

            if expected_port == 0:
                ut_check(
                    "M-DEQ-ELIG-P0",
                    expected={"rob": transaction.rob_value, "port": 0},
                    actual={"rob": transaction.rob_value, "port": actual_port},
                )
                ut_check(
                    "M-PAYLOAD-0",
                    expected=expected_port0_payload(transaction),
                    actual=actual_payload,
                )
                if transaction.fu_type != FU_CSR:
                    wakeup_event = None
                    if event is not None:
                        wakeup_event = next(
                            (
                                candidate
                                for candidate in env.wakeup_events
                                if candidate.cycle == event.cycle
                            ),
                            None,
                        )
                    ut_check(
                        "M-WAKEUP-OUT-EVENT",
                        expected=expected_wakeup(
                            transaction, replace_rc_idx=replace_rc_idx
                        ),
                        actual=(
                            wakeup_event.payload()
                            if wakeup_event is not None
                            else {}
                        ),
                    )
            else:
                ut_check(
                    "M-DEQ-ELIG-P1",
                    expected={"rob": transaction.rob_value, "port": 1},
                    actual={"rob": transaction.rob_value, "port": actual_port},
                )
                ut_check(
                    "M-PAYLOAD-1",
                    expected=expected_port1_payload(transaction),
                    actual=actual_payload,
                )

            if event is not None:
                await env.idle(1)
                await env.drive_response(
                    port=expected_port,
                    final_success=True,
                )
                await env.idle(1)
        await env.idle(2)
