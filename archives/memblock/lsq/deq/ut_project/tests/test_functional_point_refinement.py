"""Functional-point refinement scenarios for DeqModule (stage 15).

Each test below adds legal candidate stimulus for a formal coverage point that
was still zero in the signed full run.  Independent expected values come from
the design/verification candidate specification and scenario_helpers; the
environment's reference model/checker still compares every posedge snapshot
and env.finish() settles all obligations.  All requirement bases remain
inferred/open because no independent input contract is registered.
"""

import pytest

from scenario_helpers import (
    DATA_PATTERN,
    RDATA_IDLE,
    assert_fields,
    lane0_payload,
    lane1_payload,
    rdata_lane0,
    rdata_lane1,
)
from transactions import (
    CacheableStoreTxn,
    CboRequestTxn,
    DeqLane,
    DeqTransaction,
    UncacheRequestTxn,
)


def _sqptr_parts(value):
    value &= 0xFF
    return (value >> 7) & 1, (value >> 6) & 1, value & 0x3F


def _uses_credit(lane):
    return (
        ((lane.memory_type & 3) == 0)
        and not bool(lane.is_cbo)
        and not bool(lane.vec_inactive)
    )


def _deq_gate_class(lane):
    if not lane.committed:
        return "blocked_uncommitted"
    if _uses_credit(lane):
        return "uses_credit"
    if lane.handle_finish:
        return "finish_release"
    if lane.vec_inactive:
        return "inactive_release"
    if lane.is_cbo:
        return "blocked_cbo"
    return "blocked_no_release"


def _expected_deq_mask(lane0, lane1, credit):
    uses0 = _uses_credit(lane0)
    uses1 = _uses_credit(lane1)
    cond0 = (credit != 0) if uses0 else bool(lane0.handle_finish or lane0.vec_inactive)
    mask0 = bool(lane0.committed) and cond0
    if uses1:
        cond1 = (credit >= 2) if uses0 else (credit != 0)
    else:
        cond1 = bool(lane1.handle_finish or lane1.vec_inactive)
    mask1 = mask0 and bool(lane1.committed) and cond1
    return int(mask0), int(mask1), int(mask0) + int(mask1)


@pytest.mark.scenario("S-CACHE-LANE0-ALIGN")
async def test_refine_lane0_single_byte_mask(env):
    """S-CACHE-LANE0-ALIGN: single-bit byteMask boundary class (C-CACHE)."""
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    cases = ((0x1000, 0x0001), (0x1003, 0x0004), (0x100F, 0x8000))
    for vaddr, byte_mask in cases:
        paddr_high = 0x12
        data = DATA_PATTERN
        txn = CacheableStoreTxn(
            vaddr=vaddr,
            paddr_high=paddr_high,
            byte_mask=byte_mask,
            data=data,
        )
        handle = await env.offer(txn)
        offer_snap = env.last_snapshot
        assert offer_snap.outputs["sbuffer_req0"]["valid"] == 0
        assert offer_snap.outputs["counts"]["rdata_move_cnt"] == 1
        acceptance = await handle.wait_accepted(timeout_cycles=4)
        assert acceptance.action in ("accept", "complete")
        snap = env.last_snapshot
        req0 = snap.outputs["sbuffer_req0"]
        assert req0["valid"] == 1
        assert_fields(
            req0,
            lane0_payload(vaddr, paddr_high, byte_mask, data),
            f"single-byte-mask req0 offset={vaddr & 0xF}",
        )
        assert req0["wline"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0


@pytest.mark.scenario("S-BP-FILL-DRAIN")
async def test_refine_asymmetric_ready_port1_fire_and_migration(env):
    """S-BP-FILL-DRAIN: port1-only fire and entry migration observation.

    Candidate boundary: downstream ready_0=0, ready_1=1 with two queued slots
    is the deferred asymmetric-ready contract.  The independent 2-slot FIFO
    model predicts the second entry fires on port1 first and the remaining
    entry migrates to port1 with req_0_valid dropping; the contract gap for
    asymmetric ready remains open and is not claimed as confirmed.
    """
    await env.reset()
    env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=0)
    s1 = dict(vaddr=0x1000, paddr_high=0x12, byte_mask=0xFFFF, data=DATA_PATTERN)
    s2 = dict(
        vaddr=0x2010,
        paddr_high=0x34,
        byte_mask=0x00FF,
        data=DATA_PATTERN ^ 0x55555555,
    )
    h1 = await env.offer(CacheableStoreTxn(**s1))
    h2 = await env.offer(CacheableStoreTxn(**s2))
    assert not h1.completed and not h2.completed
    env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=1)
    await env.step(1)
    fire1 = env.last_snapshot
    assert fire1.outputs["sbuffer_req0"]["valid"] == 1
    assert fire1.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(
        fire1.outputs["sbuffer_req0"], lane0_payload(**s1), "asym req0 s1"
    )
    assert_fields(
        fire1.outputs["sbuffer_req1"], lane0_payload(**s2), "asym req1 s2"
    )
    assert h2.completed and not h1.completed
    assert h2.completion_event.identity["port"] == 1
    await env.step(1)
    migrated = env.last_snapshot
    assert migrated.outputs["sbuffer_req0"]["valid"] == 0
    assert migrated.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(
        migrated.outputs["sbuffer_req1"], lane0_payload(**s1),
        "asym migrated req1 s1",
    )
    assert h1.completed
    assert h1.completion_event.identity["port"] == 1
    await env.step(1)
    after = env.last_snapshot
    assert after.outputs["sbuffer_req0"]["valid"] == 0
    assert after.outputs["sbuffer_req1"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("candidate gap retained: asymmetric ready migration is deferred/open")


@pytest.mark.scenario(
    "S-CREDIT-DEQ-BOUNDARY",
    "S-UQREADY-MATCH-MISMATCH",
    "S-CREDIT-DEQ-INDEPENDENCE",
)
async def test_refine_deq_gate_pair_and_pointer_boundaries(env):
    """S-CREDIT-DEQ-BOUNDARY/UQREADY: missing gate classes and SqPtr edges."""
    await env.reset()
    cases = (
        (
            DeqLane(committed=1, is_cbo=1, memory_type=0),
            DeqLane(committed=1, is_cbo=1, memory_type=0),
            "blocked_cbo+blocked_cbo",
        ),
        (
            DeqLane(committed=1, memory_type=0b001),
            DeqLane(committed=1, memory_type=0b001),
            "blocked_no_release+blocked_no_release",
        ),
        (
            DeqLane(committed=1, handle_finish=1, memory_type=0b001),
            DeqLane(committed=1, memory_type=0),
            "finish_release+uses_credit",
        ),
        (
            DeqLane(committed=1, vec_inactive=1, memory_type=0),
            DeqLane(committed=1, handle_finish=1, memory_type=0b001),
            "inactive_release+finish_release",
        ),
        (
            DeqLane(committed=1, memory_type=0),
            DeqLane(committed=1, is_cbo=1, memory_type=0),
            "uses_credit+blocked_cbo",
        ),
        (
            DeqLane(committed=1, memory_type=0),
            DeqLane(committed=1, handle_finish=1, memory_type=0b001),
            "uses_credit+finish_release",
        ),
        (
            DeqLane(committed=1, memory_type=0),
            DeqLane(committed=1, vec_inactive=1, memory_type=0),
            "uses_credit+inactive_release",
        ),
    )
    ptr_cfgs = ((0x3F, 0x40, 0x3F), (0x40, 0xFF, 0x40), (0x00, 0x3F, 0xFF))
    for index, (l0, l1, pair_name) in enumerate(cases):
        assert _deq_gate_class(l0) + "+" + _deq_gate_class(l1) == pair_name
        p0b, p1b, rdb = ptr_cfgs[index % 3]
        uqb = p0b if index % 2 == 0 else rdb
        f0, s0, v0 = _sqptr_parts(p0b)
        f1, s1, v1 = _sqptr_parts(p1b)
        fr, sr, vr = _sqptr_parts(rdb)
        fu, su, vu = _sqptr_parts(uqb)
        env.set_controls(
            deq_ptr0_first_flag=f0,
            deq_ptr0_second_flag=s0,
            deq_ptr0_value=v0,
            deq_ptr1_first_flag=f1,
            deq_ptr1_second_flag=s1,
            deq_ptr1_value=v1,
            rdata_ptr0_first_flag=fr,
            rdata_ptr0_second_flag=sr,
            rdata_ptr0_value=vr,
            uq_sq_idx_first_flag=fu,
            uq_sq_idx_second_flag=su,
            uq_sq_idx_value=vu,
            uq_valid=1 if index % 2 else 0,
        )
        txn = DeqTransaction(lane0=l0, lane1=l1)
        _m0, _m1, exp_cnt = _expected_deq_mask(l0, l1, credit=0)
        snap = await env.apply_deq(txn)
        assert snap.outputs["counts"]["sq_deq_cnt"] == exp_cnt, pair_name
        n0 = (p0b + exp_cnt) & 0xFF
        n1 = (p1b + exp_cnt) & 0xFF
        pe = snap.outputs["ptr_ext"]
        assert (
            pe["deq_next0_first_flag"],
            pe["deq_next0_second_flag"],
            pe["deq_next0_value"],
        ) == _sqptr_parts(n0), pair_name
        assert (
            pe["deq_next1_first_flag"],
            pe["deq_next1_second_flag"],
            pe["deq_next1_value"],
        ) == _sqptr_parts(n1), pair_name
        exp_ready = int((uqb == p0b) and (exp_cnt != 0))
        assert snap.outputs["unalign_queue"]["ready"] == exp_ready, pair_name
    counts = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert counts["outstanding"] == 0


@pytest.mark.scenario("S-CBO-WAIT-BOUNDARY", "S-CBO-ZERO-FLOW", "S-IDLE-PATH-GATES")
async def test_refine_cbo_entry_committed_gate_and_flush_wait_queue(env):
    """C-CBO/C-IDLE: committed=0 CBO gate and state2 flush with queued slot."""
    # Part A: committed=0 CBO item must be gated off at cboState==0.
    await env.reset()
    env.set_controls(sbuffer_resp_empty=1, dcache_req_ready=0, writeback_ready=0)
    gated = rdata_lane0(
        vaddr=0x4004,
        paddr_high=0x78,
        byte_mask=0xFFFF,
        data=DATA_PATTERN,
        memory_type=0,
        is_cbo=1,
        cbo_type=0,
        committed=0,
    )
    await env.drive_and_step(env.inputs.updated(**gated), 1)
    snap = env.last_snapshot
    assert snap.outputs["sbuffer_ctrl"]["flush"] == 0
    assert snap.outputs["dcache"]["req_valid"] == 0
    assert snap.outputs["sbuffer_req0"]["valid"] == 0
    assert snap.outputs["sbuffer_req1"]["valid"] == 0
    assert snap.outputs["mmio_busy"]["mmio_busy"] == 0
    assert snap.outputs["counts"]["rdata_move_cnt"] == 0
    await env.update_inputs(1, **RDATA_IDLE)
    nxt = env.last_snapshot
    assert nxt.outputs["sbuffer_ctrl"]["flush"] == 0
    assert nxt.outputs["dcache"]["req_valid"] == 0

    # Part B: state2 flush must wait while a queued Sbuffer slot is occupied.
    await env.reset()
    env.set_controls(
        sbuffer_req0_ready=0,
        sbuffer_req1_ready=0,
        sbuffer_resp_empty=1,
        dcache_req_ready=0,
        writeback_ready=0,
        head_rob_flag=1,
        head_rob_value=0x44,
        head_rob_is_former=0,
    )
    st = dict(vaddr=0x1800, paddr_high=0x18, byte_mask=0xFFFF, data=DATA_PATTERN)
    h_store = await env.offer(CacheableStoreTxn(**st))
    cbo_fields = rdata_lane0(
        vaddr=0x4004,
        paddr_high=0x78,
        byte_mask=0xFFFF,
        data=DATA_PATTERN,
        memory_type=0,
        is_cbo=1,
        cbo_type=0,
    )
    await env.drive_and_step(env.inputs.updated(**cbo_fields), 1)
    entry_snap = env.last_snapshot
    assert entry_snap.outputs["sbuffer_ctrl"]["flush"] == 0
    assert entry_snap.outputs["sbuffer_req0"]["valid"] == 1
    assert_fields(
        entry_snap.outputs["sbuffer_req0"], lane0_payload(**st),
        "queued store before cbo flush",
    )
    assert not h_store.completed
    await env.step(1)
    flush_wait = env.last_snapshot
    assert flush_wait.outputs["sbuffer_ctrl"]["flush"] == 1
    assert flush_wait.outputs["sbuffer_req0"]["valid"] == 1
    assert flush_wait.outputs["mmio_busy"]["mmio_busy"] == 0
    assert flush_wait.outputs["counts"]["rdata_move_cnt"] == 0

    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    await env.step(1)
    drain1 = env.last_snapshot
    assert drain1.outputs["sbuffer_ctrl"]["flush"] == 1
    assert drain1.outputs["sbuffer_req0"]["valid"] == 1
    assert_fields(
        drain1.outputs["sbuffer_req0"], lane0_payload(**st), "drain queued store"
    )
    assert h_store.completed
    await env.step(1)
    flush_ready = env.last_snapshot
    assert flush_ready.outputs["sbuffer_ctrl"]["flush"] == 1
    assert flush_ready.outputs["sbuffer_req0"]["valid"] == 0
    await env.step(1)
    req_snap = env.last_snapshot
    assert req_snap.outputs["dcache"]["req_valid"] == 1
    assert req_snap.outputs["sbuffer_ctrl"]["flush"] == 0
    assert req_snap.outputs["dcache"]["req_opcode"] == 0
    exp_addr = (
        ((0x78 & 0xFFFFFFFFF) << 12) | (0x4004 & 0xFFF)
    ) & ((1 << 64) - 1)
    assert req_snap.outputs["dcache"]["req_address"] == exp_addr

    env.set_controls(dcache_req_ready=1)
    await env.step(1)
    env.set_controls(
        dcache_resp_valid=1, dcache_resp_corrupt=0, dcache_resp_denied=0
    )
    await env.step(1)
    resp_snap = env.last_snapshot
    assert resp_snap.outputs["dcache"]["resp_ready"] == 1
    assert resp_snap.outputs["dcache"]["req_valid"] == 0
    assert resp_snap.outputs["writeback"]["valid"] == 0
    env.set_controls(dcache_resp_valid=0, writeback_ready=1)
    await env.step(1)
    wb_snap = env.last_snapshot
    assert wb_snap.outputs["writeback"]["valid"] == 1
    assert wb_snap.outputs["exception_info"]["valid"] == 1
    assert wb_snap.outputs["writeback"]["exc_19"] == 0
    assert wb_snap.outputs["writeback"]["exc_7"] == 0
    assert wb_snap.outputs["writeback"]["debug_is_mmio"] == 0
    assert wb_snap.outputs["writeback"]["debug_is_ncio"] == 0
    assert wb_snap.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    after = env.last_snapshot
    assert after.outputs["writeback"]["valid"] == 0
    assert after.outputs["sbuffer_ctrl"]["flush"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0


@pytest.mark.scenario(
    "S-NC-WAIT-AND-STRAY-IDRESP",
    "S-MMIO-RESP-WB",
    "S-EXC-STATE3-CLEAR",
)
async def test_refine_uncache_stray_and_concurrent_contexts(env):
    """G-UNCACHE: stray resp in state1 and concurrent CBO wait contexts."""
    rob = dict(head_rob_flag=1, head_rob_value=0x5A, head_rob_is_former=0)
    ptr = dict(
        rdata_ptr0_first_flag=0,
        rdata_ptr0_second_flag=0,
        rdata_ptr0_value=0x12,
    )
    # Part A: uncache resp_valid while state1 request is still pending.
    await env.reset()
    env.set_controls(
        uncache_req_ready=0, writeback_ready=0, **rob, **ptr
    )
    mmio = UncacheRequestTxn(
        vaddr=0x3008,
        paddr_high=0x56,
        byte_mask=0x00FF,
        data=DATA_PATTERN,
        memory_type=0b010,
    )
    h_mmio = await env.offer(mmio)
    env.set_controls(uncache_resp_valid=1)
    await env.step(1)
    stray_req = env.last_snapshot
    assert stray_req.outputs["uncache_req"]["valid"] == 1
    assert stray_req.outputs["mmio_busy"]["mmio_busy"] == 1
    assert stray_req.outputs["writeback"]["valid"] == 0
    assert stray_req.outputs["counts"]["rdata_move_cnt"] == 0
    assert not h_mmio.accepted
    env.set_controls(uncache_resp_valid=0, uncache_req_ready=1)
    await env.step(1)
    assert h_mmio.accepted
    env.set_controls(uncache_resp_valid=1)
    await env.step(1)
    env.set_controls(uncache_resp_valid=0, writeback_ready=1)
    await env.step(1)
    assert h_mmio.completed
    await env.update_inputs(1, **RDATA_IDLE)
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0

    # Part B: NC state2 wait concurrent with CBO flush and idResp_valid=1.
    await env.reset()
    env.set_controls(
        uncache_req_ready=1,
        sbuffer_resp_empty=1,
        dcache_req_ready=0,
        writeback_ready=0,
        **rob,
        **ptr,
    )
    nc = UncacheRequestTxn(
        vaddr=0x2004,
        paddr_high=0x34,
        byte_mask=0x0F0F,
        data=DATA_PATTERN,
        memory_type=0b001,
    )
    h_nc = await env.offer(nc)
    await env.step(1)
    assert h_nc.accepted
    assert env.last_snapshot.outputs["uncache_req"]["valid"] == 1
    cbo_fields = rdata_lane0(
        vaddr=0x4004,
        paddr_high=0x78,
        byte_mask=0xFFFF,
        data=DATA_PATTERN,
        memory_type=0,
        is_cbo=1,
        cbo_type=0,
    )
    await env.drive_and_step(env.inputs.updated(**cbo_fields), 1)
    assert env.last_snapshot.outputs["mmio_busy"]["mmio_busy"] == 1
    assert env.last_snapshot.outputs["sbuffer_ctrl"]["flush"] == 0
    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
    await env.step(1)
    conc = env.last_snapshot
    assert conc.outputs["sbuffer_ctrl"]["flush"] == 1
    assert conc.outputs["mmio_busy"]["mmio_busy"] == 1
    assert conc.outputs["uncache_req"]["valid"] == 0
    assert conc.outputs["writeback"]["valid"] == 0
    assert conc.outputs["counts"]["rdata_move_cnt"] == 1
    assert h_nc.completed
    env.set_controls(uncache_id_resp_valid=0)
    await env.reset()

    # Part C: NC state2 wait concurrent with CBO dcache req and resp_valid=1.
    h_nc2 = await env.offer(nc)
    await env.step(1)
    assert h_nc2.accepted
    assert env.last_snapshot.outputs["uncache_req"]["valid"] == 1
    await env.drive_and_step(env.inputs.updated(**cbo_fields), 1)
    await env.step(1)
    assert env.last_snapshot.outputs["sbuffer_ctrl"]["flush"] == 1
    env.set_controls(uncache_resp_valid=1)
    await env.step(1)
    stray = env.last_snapshot
    assert stray.outputs["dcache"]["req_valid"] == 1
    assert stray.outputs["mmio_busy"]["mmio_busy"] == 1
    assert stray.outputs["writeback"]["valid"] == 0
    assert stray.outputs["counts"]["rdata_move_cnt"] == 0
    env.set_controls(
        uncache_id_resp_valid=1,
        uncache_id_resp_is2lq=0,
        dcache_req_ready=1,
    )
    await env.step(1)
    settle1 = env.last_snapshot
    assert settle1.outputs["dcache"]["req_valid"] == 1
    assert settle1.outputs["counts"]["rdata_move_cnt"] == 1
    assert h_nc2.completed
    env.set_controls(
        uncache_id_resp_valid=0,
        uncache_resp_valid=0,
        dcache_resp_valid=1,
        dcache_resp_corrupt=0,
        dcache_resp_denied=0,
    )
    await env.step(1)
    assert env.last_snapshot.outputs["dcache"]["resp_ready"] == 1
    env.set_controls(dcache_resp_valid=0, writeback_ready=1)
    await env.step(1)
    wb = env.last_snapshot
    assert wb.outputs["writeback"]["valid"] == 1
    assert wb.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    assert env.last_snapshot.outputs["writeback"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0


@pytest.mark.scenario("S-WB-CBO-PAYLOAD", "S-CBO-NONZERO-FLOW")
async def test_refine_cbo_writeback_ncio_debug_decode(env):
    """S-WB-CBO-PAYLOAD: debugInfo_isNCIO=1 from CBO writeback memoryType 001.

    Candidate CBO non-zero flow with candidate-legal NC memoryType[1:0]=01;
    R-CBO does not gate memoryType and OBS-14 decode remains inferred/open.
    """
    await env.reset()
    vaddr, ph, mask, data = 0x6004, 0x9A, 0xFFFF, DATA_PATTERN
    rob_flag, rob_value, rob_former = 1, 0x6B, 1
    env.set_controls(
        dcache_req_ready=1,
        sbuffer_resp_empty=1,
        writeback_ready=1,
        head_rob_flag=rob_flag,
        head_rob_value=rob_value,
        head_rob_is_former=rob_former,
    )
    txn = CboRequestTxn(
        vaddr=vaddr,
        paddr_high=ph,
        byte_mask=mask,
        data=data,
        cbo_type=0,
        memory_type=0b001,
        is_hyper=1,
    )
    handle = await env.offer(txn)
    await env.step(1)
    flush_snap = env.last_snapshot
    assert flush_snap.outputs["sbuffer_ctrl"]["flush"] == 1
    await env.step(1)
    req_snap = env.last_snapshot
    assert req_snap.outputs["dcache"]["req_valid"] == 1
    assert handle.accepted
    exp_addr = (((ph & 0xFFFFFFFFF) << 12) | (vaddr & 0xFFF)) & ((1 << 64) - 1)
    assert req_snap.outputs["dcache"]["req_opcode"] == 0
    assert req_snap.outputs["dcache"]["req_address"] == exp_addr
    env.set_controls(
        dcache_resp_valid=1, dcache_resp_corrupt=0, dcache_resp_denied=0
    )
    await env.step(1)
    resp_snap = env.last_snapshot
    assert resp_snap.outputs["dcache"]["resp_ready"] == 1
    env.set_controls(dcache_resp_valid=0)
    await env.step(1)
    wb = env.last_snapshot
    assert wb.outputs["writeback"]["valid"] == 1
    assert wb.outputs["exception_info"]["valid"] == 1
    assert wb.outputs["writeback"]["rob_idx_flag"] == rob_flag
    assert wb.outputs["writeback"]["rob_idx_value"] == rob_value
    assert wb.outputs["writeback"]["rob_idx_is_former"] == rob_former
    assert wb.outputs["writeback"]["exc_19"] == 0
    assert wb.outputs["writeback"]["exc_7"] == 0
    assert wb.outputs["writeback"]["debug_is_mmio"] == 0
    assert wb.outputs["writeback"]["debug_is_ncio"] == 1
    assert wb.outputs["exception_info"]["vaddr"] == vaddr
    assert wb.outputs["exception_info"]["is_hyper"] == 1
    assert wb.outputs["counts"]["rdata_move_cnt"] == 1
    assert handle.completed
    await env.step(1)
    assert env.last_snapshot.outputs["writeback"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("candidate gap retained: debugInfo decode OBS-14 inferred/open")


@pytest.mark.scenario("S-IDLE-OUT-OF-STATE-HANDSHAKES")
async def test_refine_stray_dcache_resp_in_idle(env):
    """S-IDLE-OUT-OF-STATE-HANDSHAKES: isolated stray DCache resp is inert."""
    await env.reset()
    env.set_controls(
        dcache_req_ready=1,
        dcache_resp_valid=1,
        dcache_resp_denied=1,
        dcache_resp_corrupt=1,
        sbuffer_req0_ready=1,
        sbuffer_req1_ready=1,
        uncache_req_ready=1,
        writeback_ready=1,
        sbuffer_resp_empty=1,
    )
    await env.step(1)
    snap = env.last_snapshot
    assert snap.outputs["dcache"]["req_valid"] == 0
    assert snap.outputs["dcache"]["resp_ready"] == 0
    assert snap.outputs["writeback"]["valid"] == 0
    assert snap.outputs["exception_info"]["valid"] == 0
    assert snap.outputs["mmio_busy"]["mmio_busy"] == 0
    assert snap.outputs["sbuffer_ctrl"]["flush"] == 0
    assert snap.outputs["sbuffer_ctrl"]["force_write"] == 0
    assert snap.outputs["counts"]["rdata_move_cnt"] == 0
    assert snap.outputs["counts"]["sq_deq_cnt"] == 0
    await env.step(1)
    snap2 = env.last_snapshot
    assert snap2.outputs["dcache"]["resp_ready"] == 0
    assert snap2.outputs["exception_info"]["valid"] == 0
    assert snap2.outputs["writeback"]["valid"] == 0
    env.set_controls(
        dcache_resp_valid=0, dcache_resp_denied=0, dcache_resp_corrupt=0
    )
    await env.step(1)
    counts = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert counts["outstanding"] == 0


@pytest.mark.scenario("S-LANE1-STALL-AND-ORDER", "S-IDLE-PATH-GATES")
async def test_refine_lane1_non_cacheable_memorytype_gate(env):
    """R-LANE1/R-IDLE: lane1 non-cacheable memoryType must be gated off.

    Candidate legal memoryType encodings 001/010 are driven on lane1 while
    lane0 is a legal cacheable committed store.  Independent expected from
    R-LANE1/R-IDLE: lane1 normal Sbuffer validity requires lane1
    memoryType_1[1:0]==2b00, so only lane0 is accepted (rdata move 1) and no
    req_1 appears; the lane0 payload still matches the independent formula.
    """
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    l0 = dict(vaddr=0x1000, paddr_high=0x12, byte_mask=0xFFFF, data=DATA_PATTERN)
    l1 = dict(
        vaddr=0x2004,
        paddr_high=0x34,
        byte_mask=0x0F0F,
        data=DATA_PATTERN ^ 0x11111111111111111111111111111111,
        committed=1,
    )
    for mt in (0b001, 0b010):
        await env.reset()
        env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
        fields = rdata_lane0(**l0)
        fields.update(rdata_lane1(memory_type=mt, **l1))
        await env.drive_and_step(env.inputs.updated(**fields), 1)
        enq = env.last_snapshot
        assert enq.outputs["sbuffer_req0"]["valid"] == 0
        assert enq.outputs["sbuffer_req1"]["valid"] == 0
        assert enq.outputs["counts"]["rdata_move_cnt"] == 1, f"lane1 mt={mt:#05b}"
        await env.update_inputs(1, **RDATA_IDLE)
        fire = env.last_snapshot
        assert fire.outputs["sbuffer_req0"]["valid"] == 1
        assert fire.outputs["sbuffer_req1"]["valid"] == 0, (
            f"lane1 mt={mt:#05b} must not enqueue"
        )
        assert_fields(
            fire.outputs["sbuffer_req0"], lane0_payload(**l0),
            f"lane0 with blocked lane1 mt={mt:#05b}",
        )
        await env.step(1)
        after = env.last_snapshot
        assert after.outputs["sbuffer_req0"]["valid"] == 0
        assert after.outputs["sbuffer_req1"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("candidate gap retained: lane1 non-cacheable memoryType is gated (R-LANE1/R-IDLE inferred/open)")


@pytest.mark.scenario("S-LANE1-UQ-ADDR-REPLACE")
async def test_refine_slot_rotation_uq_lane1_addr_low_bits(env):
    """R-LANE1/R-SPLIT: rotated slot enqueue with UQ lane1 paddr low bits.

    After one single lane0 item rotates the 2-slot enqueue/dequeue pointers by
    one, a dual-lane normal pair stores lane0 in entries_1 and lane1 (with a
    matching UQ paddr=0x6) in entries_0.  Independent expected from
    R-LANE1/R-BACKPRESSURE: req_0 still carries the older aligned lane0 payload
    and req_1 carries lane1 payload with addr replaced by the UQ paddr; the
    FIFO order and payload fields are compared without reading DUT internals.
    """
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    l0 = dict(vaddr=0x1000, paddr_high=0x12, byte_mask=0xFFFF, data=DATA_PATTERN)
    await env.drive_and_step(env.inputs.updated(**rdata_lane0(**l0)), 1)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    first_fire = env.last_snapshot
    assert first_fire.outputs["sbuffer_req0"]["valid"] == 1
    assert_fields(
        first_fire.outputs["sbuffer_req0"], lane0_payload(**l0), "rotation first req0"
    )
    await env.step(1)
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0

    uq_paddr = 0x6
    env.set_controls(
        rdata_ptr0_first_flag=1,
        rdata_ptr0_second_flag=0,
        rdata_ptr0_value=0x2A,
        uq_sq_idx_first_flag=1,
        uq_sq_idx_second_flag=0,
        uq_sq_idx_value=0x2A,
        uq_valid=1,
        uq_paddr=uq_paddr,
    )
    l1 = dict(
        vaddr=0x2004,
        paddr_high=0x34,
        byte_mask=0x0F0F,
        data=DATA_PATTERN ^ 0x22222222222222222222222222222222,
        committed=1,
    )
    fields = rdata_lane0(**l0)
    fields.update(rdata_lane1(**l1))
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 2
    await env.update_inputs(1, **RDATA_IDLE)
    fire = env.last_snapshot
    assert fire.outputs["sbuffer_req0"]["valid"] == 1
    assert fire.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(
        fire.outputs["sbuffer_req0"], lane0_payload(**l0), "rotation req0 lane0"
    )
    exp1 = dict(lane1_payload(**l1), addr=uq_paddr)
    assert_fields(fire.outputs["sbuffer_req1"], exp1, "rotation req1 lane1 uq")
    await env.step(1)
    after = env.last_snapshot
    assert after.outputs["sbuffer_req0"]["valid"] == 0
    assert after.outputs["sbuffer_req1"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("candidate gap retained: UQ lane1 address replacement is inferred/open")
