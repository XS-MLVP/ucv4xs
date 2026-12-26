"""Closure cases for remaining active functional coverage outcome classes.

Every case drives the registered native DUT through the transaction
environment, checks the contract-defined same-edge acceptance and one-cycle
response window, relies on the independent model comparison for every sampled
cycle, and settles all response obligations with bounded idle observation.
"""

from __future__ import annotations

import pytest

from model import partial_paddr_hash
from transactions import CycleInputs, LqPtr, QueryRequest, RobPtr


pytestmark = pytest.mark.api


def _q(
    lq_value: int,
    paddr: int,
    rob_value: int,
    *,
    lq_flag: int = 0,
    rob_flag: int = 0,
    data_valid: int = 1,
    nc: int = 0,
    is_former: int = 0,
) -> QueryRequest:
    return QueryRequest(
        rob=RobPtr(flag=rob_flag, value=rob_value, is_former=is_former),
        lq=LqPtr(flag=lq_flag, value=lq_value),
        paddr=paddr,
        data_valid=data_valid,
        nc=nc,
    )


def _probe(
    paddr: int,
    *,
    rob_value: int,
    lq_value: int = 0,
    lq_flag: int = 0,
    rob_flag: int = 0,
    is_former: int = 0,
) -> QueryRequest:
    return QueryRequest(
        rob=RobPtr(flag=rob_flag, value=rob_value, is_former=is_former),
        lq=LqPtr(flag=lq_flag, value=lq_value),
        paddr=paddr,
        data_valid=0,
        nc=0,
    )


def _distinct_paddrs(count: int, start: int = 0x100040) -> list[int]:
    result: list[int] = []
    seen: set[int] = set()
    candidate = start
    while len(result) < count:
        h = partial_paddr_hash(candidate)
        if h not in seen:
            seen.add(h)
            result.append(candidate)
        candidate += 0x40
    return result


async def _finish(env):
    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0
    assert summary.failed == 0
    assert summary.passed > 0
    return summary


@pytest.mark.scenario("S-AGE-ROB")
async def test_age_rob_wrap_flag_and_former_latter_boundaries(env):
    """ROB 160-entry wrap and same-slot former/latter age boundaries."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(3)
    wb = LqPtr(0, 0)

    # Cross-flag wrap: record (flag=1, value=5) is younger than query (flag=0, value=50).
    rec_wrap = await env.issue_query(
        _q(2, P[0], 5, rob_flag=1, nc=1), lane=0, ld_wb_ptr=wb
    )
    assert rec_wrap.fired and rec_wrap.allocated
    resp_wrap = await env.receive_response(rec_wrap)
    assert resp_wrap.valid == 1 and resp_wrap.nuke == 0
    probe_wrap = await env.issue_query(
        _probe(P[0], rob_value=50, rob_flag=0), lane=1, ld_wb_ptr=wb
    )
    assert probe_wrap.fired and not probe_wrap.allocated
    probe_wrap_resp = await env.receive_response(probe_wrap)
    assert probe_wrap_resp.valid == 1 and probe_wrap_resp.nuke == 1

    # Same slot: record latter (isFormer=0) is younger than query former (isFormer=1).
    rec_latter = await env.issue_query(
        _q(3, P[1], 30, rob_flag=0, is_former=0, nc=1), lane=2, ld_wb_ptr=wb
    )
    assert rec_latter.fired and rec_latter.allocated
    await env.receive_response(rec_latter)
    probe_former = await env.issue_query(
        _probe(P[1], rob_value=30, rob_flag=0, is_former=1), lane=0, ld_wb_ptr=wb
    )
    assert probe_former.fired and not probe_former.allocated
    probe_former_resp = await env.receive_response(probe_former)
    assert probe_former_resp.valid == 1 and probe_former_resp.nuke == 1

    # Same slot: record former (isFormer=1) is not younger than query latter (isFormer=0).
    rec_former = await env.issue_query(
        _q(4, P[2], 40, rob_flag=0, is_former=1, nc=1), lane=1, ld_wb_ptr=wb
    )
    assert rec_former.fired and rec_former.allocated
    await env.receive_response(rec_former)
    probe_latter = await env.issue_query(
        _probe(P[2], rob_value=40, rob_flag=0, is_former=0), lane=2, ld_wb_ptr=wb
    )
    assert probe_latter.fired and not probe_latter.allocated
    probe_latter_resp = await env.receive_response(probe_latter)
    assert probe_latter_resp.valid == 1 and probe_latter_resp.nuke == 0

    await _finish(env)


@pytest.mark.scenario("S-PERF-1")
async def test_perf1_multi_lane_and_consecutive_nuke_counts(env):
    """perf1 counts 3 and 2 valid nukes, then consecutive response cycles."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(3)
    wb = LqPtr(0, 0)
    records = tuple(_q(1 + i, P[i], 20 + i, nc=1) for i in range(3))
    alloc = await env.step(CycleInputs(queries=records, ld_wb_ptr=wb))
    assert alloc.outputs.req_ready == (1, 1, 1)
    for _ in range(4):
        await env.step(env.idle_cycle())

    # Three matching probes in one cycle -> nuke_count 3 -> perf1 at +2.
    probes3 = tuple(_probe(P[i], rob_value=10) for i in range(3))
    q3 = await env.step(CycleInputs(queries=probes3, ld_wb_ptr=wb))
    assert q3.outputs.req_ready == (1, 1, 1)
    r3 = await env.step(env.idle_cycle())
    assert r3.outputs.resp_valid == (1, 1, 1)
    assert r3.outputs.resp_nuke == (1, 1, 1)
    p_zero = await env.step(env.idle_cycle())
    assert p_zero.outputs.perf1 == 0
    p_three = await env.step(env.idle_cycle())
    assert p_three.outputs.perf1 == 3
    assert (p_three.outputs.perf1 & 0x3C) == 0
    p_drained = await env.step(env.idle_cycle())
    assert p_drained.outputs.perf1 == 0

    # Two consecutive response cycles: cycle B has lanes 0/1 probes, B+1 lane 2.
    probes2 = tuple(_probe(P[i], rob_value=10) for i in (0, 1))
    b0 = await env.step(CycleInputs(queries=(probes2[0], probes2[1], None), ld_wb_ptr=wb))
    assert b0.outputs.req_ready == (1, 1, 1)
    b1 = await env.step(
        CycleInputs(queries=(None, None, _probe(P[2], rob_value=10)), ld_wb_ptr=wb)
    )
    assert b1.outputs.resp_valid == (1, 1, 0)
    assert b1.outputs.resp_nuke[0] == 1 and b1.outputs.resp_nuke[1] == 1
    b2 = await env.step(env.idle_cycle())
    assert b2.outputs.resp_valid == (0, 0, 1)
    assert b2.outputs.resp_nuke[2] == 1
    c1 = await env.step(env.idle_cycle())
    assert c1.outputs.perf1 == 2
    c2 = await env.step(env.idle_cycle())
    assert c2.outputs.perf1 == 1
    assert (c2.outputs.perf1 & 0x3C) == 0
    c3 = await env.step(env.idle_cycle())
    assert c3.outputs.perf1 == 0

    await _finish(env)


@pytest.mark.scenario("S-DRAIN-REUSE", "S-RELEASE-EXISTING")
async def test_reuse_released_slots_positive_and_overwrite_control(env):
    """Released slots are reused with fresh init: nc=1 positive, nc=0 negative."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(15)
    wb0 = LqPtr(0, 0)
    first = tuple(_q(1 + i, P[i], 20 + i, nc=1) for i in range(3))
    second = tuple(_q(4 + i, P[3 + i], 23 + i, nc=1) for i in range(3))
    s0 = await env.step(CycleInputs(queries=first, ld_wb_ptr=wb0))
    s1 = await env.step(CycleInputs(queries=second, ld_wb_ptr=wb0))
    assert s0.outputs.req_ready == (1, 1, 1)
    assert s1.outputs.req_ready == (1, 1, 1)
    for _ in range(3):
        await env.step(env.idle_cycle())

    # Drain all six released records (lq values 1..6 <= 6).
    drained = await env.step(CycleInputs(ld_wb_ptr=LqPtr(0, 6)))
    assert drained.outputs.lq_full == 0
    await env.step(env.idle_cycle())

    # Reuse slots 0..2 and 3..5 with alternating nc: nc=1 released, nc=0/dv=1 not.
    wb = LqPtr(0, 6)
    reuse_a = (
        _q(10, P[6], 40, nc=1),
        _q(11, P[7], 41, nc=0, data_valid=1),
        _q(12, P[8], 42, nc=1),
    )
    reuse_b = (
        _q(13, P[9], 43, nc=0, data_valid=1),
        _q(14, P[10], 44, nc=1),
        _q(15, P[11], 45, nc=0, data_valid=1),
    )
    ra = await env.step(CycleInputs(queries=reuse_a, ld_wb_ptr=wb))
    rb = await env.step(CycleInputs(queries=reuse_b, ld_wb_ptr=wb))
    assert ra.outputs.req_ready == (1, 1, 1)
    assert rb.outputs.req_ready == (1, 1, 1)
    for _ in range(3):
        await env.step(env.idle_cycle())

    # Next three allocations consume the drained slots 0..2 (second generation).
    reuse_c = (
        _q(16, P[12], 46, nc=1),
        _q(17, P[13], 47, nc=0, data_valid=1),
        _q(18, P[14], 48, nc=1),
    )
    rc = await env.step(CycleInputs(queries=reuse_c, ld_wb_ptr=wb))
    assert rc.outputs.req_ready == (1, 1, 1)
    for _ in range(3):
        await env.step(env.idle_cycle())

    expectations = [
        (6, 6, 1),
        (7, 6, 0),
        (8, 6, 1),
        (9, 6, 0),
        (10, 6, 1),
        (11, 6, 0),
        (12, 6, 1),
        (13, 6, 0),
        (14, 6, 1),
    ]
    for index, (pidx, lq_v, expected_nuke) in enumerate(expectations):
        probe = _probe(P[pidx], rob_value=5, lq_value=lq_v)
        receipt = await env.issue_query(probe, lane=index % 3, ld_wb_ptr=wb)
        assert receipt.fired and not receipt.allocated
        resp = await env.receive_response(receipt)
        assert resp.valid == 1 and resp.nuke == expected_nuke, (pidx, expected_nuke)
        # Old drained identities stay negative.
    for pidx in (0, 1, 2):
        probe = _probe(P[pidx], rob_value=5, lq_value=6)
        receipt = await env.issue_query(probe, lane=pidx, ld_wb_ptr=wb)
        resp = await env.receive_response(receipt)
        assert resp.valid == 1 and resp.nuke == 0
    await _finish(env)


@pytest.mark.scenario("S-REVOKE-HIST", "S-REVOKE-NOOP")
async def test_revoke_duplicate_noop_and_capacity_recovery(env):
    """Repeated revoke is a no-op; revoked slot capacity is recovered and reused."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    P = _distinct_paddrs(10)
    wb = LqPtr(0, 0)

    rec = await env.issue_query(_q(2, P[0], 20, nc=1), lane=0, ld_wb_ptr=wb)
    assert rec.fired and rec.allocated
    # RevokeLastCycle at N+1 cancels the accepted slot.
    rev1 = await env.step(CycleInputs(revoke_last=(1, 0, 0), ld_wb_ptr=wb))
    assert rev1.outputs.resp_valid == (1, 0, 0)
    # Duplicate revokeLastLastCycle at N+2 targets the already revoked acceptance.
    rev2 = await env.step(CycleInputs(revoke_last_last=(1, 0, 0), ld_wb_ptr=wb))
    assert rev2.outputs.resp_valid == (0, 0, 0)
    await env.step(env.idle_cycle())
    old_probe = await env.issue_query(_probe(P[0], rob_value=10), lane=0, ld_wb_ptr=wb)
    old_resp = await env.receive_response(old_probe)
    assert old_resp.valid == 1 and old_resp.nuke == 0

    # Continue allocating; the revoked slot capacity must be recovered and reused.
    for index in range(1, 9):
        alloc = await env.issue_query(
            _q(2 + index, P[index], 20 + index, nc=1), lane=index % 3, ld_wb_ptr=wb
        )
        assert alloc.fired and alloc.req_ready == 1
        assert alloc.need_enqueue and alloc.allocated
        resp = await env.receive_response(alloc)
        assert resp.valid == 1 and resp.nuke == 0
    for index in range(1, 9):
        probe = await env.issue_query(
            _probe(P[index], rob_value=5), lane=index % 3, ld_wb_ptr=wb
        )
        resp = await env.receive_response(probe)
        assert resp.valid == 1 and resp.nuke == 1, index
    await _finish(env)
