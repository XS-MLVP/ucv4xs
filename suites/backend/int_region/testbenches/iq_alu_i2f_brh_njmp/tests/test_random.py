"""Replayable constrained-random tests for IssueQueueAluI2fBrhNjmp."""
import os

import random

import pytest

from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.tests._helpers import (
    blocked_req,
    complete_port,
    identity,
    make_req,
    wait_for_deq_logs,
)
from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.checker import expected_deq_fields, expected_og1_fields
from suites.backend.int_region.testbenches.iq_alu_i2f_brh_njmp.transactions import (
    FU_ALU,
    FU_BRH,
    FU_I2F,
    FU_NJMP,
    SRC_STATE_RDY,
    SRC_TYPE_IMM,
)


FU_TYPES = (FU_ALU, FU_I2F, FU_BRH, FU_NJMP)


def _rng(request) -> random.Random:
    seed = int(int(os.environ.get("UCV_SEED", "1")))
    return random.Random(seed)


def _ensure_mixed_types(rng: random.Random, count: int):
    futs = [rng.choice(FU_TYPES) for _ in range(count)]
    if not any(fu in (FU_ALU, FU_I2F) for fu in futs):
        futs[0] = rng.choice((FU_ALU, FU_I2F))
    if not any(fu in (FU_BRH, FU_NJMP) for fu in futs):
        futs[-1] = rng.choice((FU_BRH, FU_NJMP))
    return futs


def _expected_mixed_issue_order(requests):
    """Model complex>simple>enq priority with FC-BUSYTABLE's internal mask."""
    pools = [list(requests[:10]), list(requests[10:16]), list(requests[16:])]

    def pick(port: int, busy_table: int):
        for pool in pools:
            for index, req in enumerate(pool):
                if req.deq_port != port:
                    continue
                if busy_table & 0b0001 and req.fu_type == FU_ALU:
                    continue
                if busy_table & 0b1000 and req.fu_type == FU_I2F:
                    continue
                return pool.pop(index)
        return None

    issued0 = []
    issued1 = []
    busy_table = 0
    while any(pools):
        chosen0 = pick(0, busy_table)
        chosen1 = pick(1, busy_table)
        if chosen0 is not None:
            issued0.append(identity(chosen0))
        if chosen1 is not None:
            issued1.append(identity(chosen1))
        busy_table >>= 1
        if chosen0 is not None and chosen0.fu_type == FU_I2F:
            busy_table |= 0b0100
    return issued0, issued1


@pytest.mark.random
@pytest.mark.scenario("S-ENQ-TRANSITION")
@pytest.mark.scenario("S-ISSUE-PRIORITY-AGE")
@pytest.mark.scenario("S-VALIDCNT")
@pytest.mark.asyncio
async def test_random_mixed_priority_transition(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check, request):
    """Seeded randomized FuType assignment across all 17 blocked entries."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    rng = _rng(request)
    count = 17
    futs = _ensure_mixed_types(rng, count)
    requests = [
        blocked_req(
            0x10 + offset,
            futs[offset],
            psrc_0=0x20,
            psrc_1=0x20,
        )
        for offset in range(count)
    ]
    for req in requests:
        await env.send(req)
    await env.idle(2)

    expected_counts = tuple(
        sum(1 for req in requests if req.deq_port == port) for port in (0, 1)
    )
    ut_check(
        "M-VALIDCNT-TYPE",
        expected={"deq0": expected_counts[0], "deq1": expected_counts[1]},
        actual={
            "deq0": env.history[-1].valid_cnt_0,
            "deq1": env.history[-1].valid_cnt_1,
        },
    )

    await env.pulse_wakeup_iq(0, 0x20, rf_wen=1, fields={"is0Lat": 0})
    await wait_for_deq_logs(
        env,
        {0: expected_counts[0], 1: expected_counts[1]},
        timeout_cycles=50,
    )
    await env.idle(2)
    observed0 = [identity(obs) for obs in env.deq_log[0]]
    observed1 = [identity(obs) for obs in env.deq_log[1]]
    expected0, expected1 = _expected_mixed_issue_order(requests)
    ut_check(
        "M-PRIORITY-PORT-FILTER",
        expected={"deq0": expected0, "deq1": expected1},
        actual={"deq0": observed0, "deq1": observed1},
    )
    ut_check(
        "M-ENQ-TRANS-NO-LOSS",
        expected={
            "accepted": count,
            "issued_sorted": sorted(identity(req) for req in requests),
        },
        actual={
            "accepted": count,
            "issued_sorted": sorted(observed0 + observed1),
        },
    )

    for _ in range(20):
        await env.step(
            responses={
                "og1Resp_0_finalSuccess": 1,
                "og1Resp_1_finalSuccess": 1,
            }
        )
    env.finish(expected_outstanding=0)


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH")
@pytest.mark.scenario("S-VALIDCNT")
@pytest.mark.asyncio
async def test_random_flush_and_valid_count(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check, request):
    """Seeded randomized entry mix, flush pointer and flush level."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    rng = _rng(request)
    count = rng.randint(3, 7)
    futs = _ensure_mixed_types(rng, count)
    rob_values = sorted(rng.sample(range(1, 200), count))
    requests = [
        blocked_req(
            rob_values[offset],
            futs[offset],
            psrc_0=0x20,
            psrc_1=0x20,
        )
        for offset in range(count)
    ]
    for req in requests:
        await env.send(req)
    await env.idle(2)

    initial_counts = tuple(
        sum(1 for req in requests if req.deq_port == port) for port in (0, 1)
    )
    ut_check(
        "M-VALIDCNT-TYPE",
        expected={"deq0": initial_counts[0], "deq1": initial_counts[1]},
        actual={
            "deq0": env.history[-1].valid_cnt_0,
            "deq1": env.history[-1].valid_cnt_1,
        },
    )

    flush_rob = rng.choice(rob_values)
    level = rng.randint(0, 1)
    await env.pulse_flush(
        flush_rob,
        rob_flag=0,
        rob_is_former=0,
        level=level,
    )
    await env.idle(1)
    if level:
        kept = [req for req in requests if req.rob_idx < flush_rob]
    else:
        kept = [req for req in requests if req.rob_idx <= flush_rob]
    post_counts = tuple(
        sum(1 for req in kept if req.deq_port == port) for port in (0, 1)
    )
    ut_check(
        "M-VALIDCNT-TYPE",
        expected={"deq0": post_counts[0], "deq1": post_counts[1]},
        actual={
            "deq0": env.history[-1].valid_cnt_0,
            "deq1": env.history[-1].valid_cnt_1,
        },
    )

    await env.pulse_wakeup_iq(0, 0x20, rf_wen=1, fields={"is0Lat": 0})
    if kept:
        await wait_for_deq_logs(
            env,
            {0: post_counts[0], 1: post_counts[1]},
            timeout_cycles=30,
        )
    await env.idle(2)
    observed = [
        identity(obs) for port in (0, 1) for obs in env.deq_log[port]
    ]
    check_id = "M-FLUSH-LEVEL" if level else "M-FLUSH-ORDER"
    ut_check(
        check_id,
        expected=sorted(identity(req) for req in kept),
        actual=sorted(observed),
    )

    for _ in range(count + 4):
        await env.step(
            responses={
                "og1Resp_0_finalSuccess": 1,
                "og1Resp_1_finalSuccess": 1,
            }
        )
    env.finish(expected_outstanding=0)


@pytest.mark.random
@pytest.mark.scenario("S-OUT-PAYLOAD")
@pytest.mark.asyncio
async def test_random_payload_preservation(iq_alu_i2f_brh_njmp_env, iq_alu_i2f_brh_njmp_check, request):
    """Seeded randomized payloads for all four legal FuTypes on both deq ports."""
    env = iq_alu_i2f_brh_njmp_env
    ut_check = iq_alu_i2f_brh_njmp_check
    await env.reset()
    rng = _rng(request)
    deq0_types = list((FU_ALU, FU_I2F))
    deq1_types = list((FU_BRH, FU_NJMP))
    rng.shuffle(deq0_types)
    rng.shuffle(deq1_types)
    rob_values = rng.sample(range(256), 4)
    futs = deq0_types + deq1_types
    requests = []
    for offset, (rob_idx, fu_type) in enumerate(zip(rob_values, futs)):
        requests.append(
            make_req(
                rob_idx,
                fu_type,
                fu_op_type=rng.randrange(0x1000),
                channel_idx=rng.randrange(8),
                rob_flag=rng.randrange(2),
                rob_is_former=rng.randrange(2),
                is_rvc=rng.randrange(2),
                pred_taken=rng.randrange(2),
                ftq_ptr_flag=rng.randrange(2),
                ftq_ptr_value=rng.randrange(0x40),
                ftq_offset=rng.randrange(0x20),
                psrc_0=rng.randrange(0x100),
                psrc_1=rng.randrange(0x100),
                src_type_0=SRC_TYPE_IMM,
                src_type_1=SRC_TYPE_IMM,
                src_state_0=SRC_STATE_RDY,
                src_state_1=SRC_STATE_RDY,
                pdest=rng.randrange(0x100),
                rf_wen=rng.randrange(2),
                fp_wen=rng.randrange(2),
                sel_imm=rng.randrange(0x10),
                imm=rng.getrandbits(32),
                frm=rng.randrange(8),
                fflags_wen=rng.randrange(2),
                ras_action=rng.randrange(4),
                use_reg_cache_0=rng.randrange(2),
                use_reg_cache_1=rng.randrange(2),
                reg_cache_idx_0=rng.randrange(0x40),
                reg_cache_idx_1=rng.randrange(0x40),
            )
        )

    await env.enqueue_both(requests[0], requests[1])
    await env.enqueue_both(requests[2], requests[3])
    await env.idle(10)

    expected_deq = (
        {
            identity(req): expected_deq_fields(0, req)
            for req in requests
            if req.deq_port == 0
        },
        {
            identity(req): expected_deq_fields(1, req)
            for req in requests
            if req.deq_port == 1
        },
    )
    actual_deq = ({}, {})
    for port in (0, 1):
        for obs in env.deq_log[port]:
            oid = identity(obs)
            req = next(req for req in requests if identity(req) == oid)
            fields = expected_deq_fields(req.deq_port, req)
            actual_deq[port][oid] = {
                key: int(obs["fields"].get(key, -1)) for key in fields
            }
    ut_check("M-OUT-DEQ0", expected=expected_deq[0], actual=actual_deq[0])
    ut_check("M-OUT-DEQ1", expected=expected_deq[1], actual=actual_deq[1])

    expected_og1 = {
        identity(req): expected_og1_fields(req.deq_port, req) for req in requests
    }
    actual_og1 = {}
    for port in (0, 1):
        for obs in env.deq_log[port]:
            oid = identity(obs)
            req = next(req for req in requests if identity(req) == oid)
            fields = expected_og1_fields(req.deq_port, req)
            actual_og1[oid] = {
                key: int(obs["og1"].get(key, -1)) for key in fields
            }
    ut_check("M-OUT-OG1", expected=expected_og1, actual=actual_og1)
    await complete_port(env, 0, wait_cycles=2, hold_cycles=2)
    await complete_port(env, 1, wait_cycles=2, hold_cycles=2)
    env.finish(expected_outstanding=0)
