"""Stage 13 scenario templates for DeqModule active scenarios.

Each test entry below is an explicitly failing template for an active scenario
from ut_project/docs/spec/verification/DeqModule.md that does not yet have an
implemented entry in test_basic_api.py.  The marker records the real scenario
ID, and the docstring records the legal stimulus, independent expected values
and completion obligation from the verification specification (all bases are
inferred/open because no independent input contract is registered).

Each entry drives real legal stimulus through the real native DeqModule DUT
env, compares fields against independent candidate formulas (scenario_helpers),
and settles obligations with env.finish().  All oracle bases remain
inferred/open because no independent input contract is registered.
"""

import pytest

from scenario_helpers import (
    DATA_PATTERN,
    RDATA_IDLE,
    assert_fields,
    assert_no_requests,
    lane0_payload,
    lane1_payload,
    rdata_lane0,
    rdata_lane1,
    split_payload,
    uncache_payload,
)
from transactions import DeqLane, DeqTransaction


@pytest.mark.scenario("S-CACHE-LANE0-GATE-IGNORE")
async def test_template_cache_lane0_gate_ignore(env):
    """S-CACHE-LANE0-GATE-IGNORE (R-CACHE): candidate lane0 gate ignore.

    Legal stimulus: cacheable committed lane0 item with memoryType_0[1:0]=00,
    committed_0=1, vecInactive_0=0, isCbo_0=0, cross16Byte_0=0, cboStall_0=0
    and Sbuffer ready=1; separately drive dataValid_0=0, addrValid_0=0,
    hasException_0=1 and their combinations while keeping the cacheable lane0
    fields unchanged.

    Independent expected: per the R-CACHE candidate gating, these rdata control
    bits do not block the Sbuffer path; the next cycle still produces the same
    io_writeToSbuffer_req_0 payload (addr/vaddr/data/mask/wline=0) as the
    corresponding legal input and accepts it on the handshake.  A missing
    request or payload difference is a candidate failure.  hasException with
    cacheable committed is itself an open legal-domain boundary, so results are
    diagnostic only.

    Completion obligation: compare all fields on the Sbuffer handshake, record
    the actual response for every dataValid/addrValid/hasException combination,
    and retain the legal-domain gap without claiming confirmed status.
    """
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    observations = []
    for idx in range(8):
        dv = idx & 1
        av = (idx >> 1) & 1
        he = (idx >> 2) & 1
        await env.reset()
        vaddr = 0x1000 + (idx % 16)
        paddr_high = 0x12 + idx
        byte_mask = 0xFFFF
        data = DATA_PATTERN ^ (idx * 0x01010101010101010101010101010101)
        fields = rdata_lane0(
            vaddr=vaddr, paddr_high=paddr_high, byte_mask=byte_mask, data=data,
            data_valid=dv, addr_valid=av, has_exception=he,
        )
        await env.drive_and_step(env.inputs.updated(**fields), 1)
        enq = env.last_snapshot
        assert enq.outputs["sbuffer_req0"]["valid"] == 0, f"no flow-through idx={idx}"
        assert enq.outputs["sbuffer_req1"]["valid"] == 0
        assert enq.outputs["counts"]["rdata_move_cnt"] == 1
        await env.update_inputs(1, **RDATA_IDLE)
        fire = env.last_snapshot
        req0 = fire.outputs["sbuffer_req0"]
        assert req0["valid"] == 1, f"gate ignore accept idx={idx}"
        assert fire.outputs["sbuffer_req1"]["valid"] == 0
        assert_fields(
            req0, lane0_payload(vaddr, paddr_high, byte_mask, data),
            f"gate-ignore[dv={dv},av={av},he={he}]",
        )
        assert fire.outputs["counts"]["rdata_move_cnt"] == 0
        await env.step(1)
        assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0
        observations.append({
            "data_valid": dv, "addr_valid": av, "has_exception": he,
            "sbuffer_req": 1, "payload": "candidate-match",
        })
    print("S-CACHE-LANE0-GATE-IGNORE observations:", observations)
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    assert counts["completed"] >= 8


@pytest.mark.scenario("S-LANE1-NORMAL-PAIR")
async def test_template_lane1_normal_pair(env):
    """S-LANE1-NORMAL-PAIR (R-LANE1): dual-lane normal cacheable pair.

    Legal stimulus: drive lane0 and lane1 normal cacheable items together:
    memoryType_0[1:0]=memoryType_1[1:0]=00, committed_0=committed_1=1,
    vecInactive_0=vecInactive_1=0, isCbo_0=isCbo_1=0, cboStall_0=0,
    cross16Byte_0=cross16Byte_1=0, unalignStall_1=0; lane1 vaddr_1[3:0]
    covers 0..15 with distinguishable byteMask_1/data_1, lane0 satisfies the
    legal lane0 store conditions, and both Sbuffer port ready=1.

    Independent expected: both requests appear from registered entries on the
    next cycle in enqueue order; lane1 addr={paddrHigh_1,vaddr_1[11:4],4b0000},
    vaddr={vaddr_1[49:4],4b0000}, data is data_1 rotated left by
    vaddr_1[3:0], mask is rotated byteMask_1 WITHOUT AND with unalignMask, and
    wline=0; lane1 appears only when lane0 toSbufferValid_0 is valid and its own
    conditions hold.

    Completion obligation: compare both payloads and order on req_0/req_1
    valid && ready handshakes, cover all 16 lane1 offsets and mask/data
    boundaries, and verify there is no ghost lane1 request independent of lane0.
    """
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    lane0_vaddr, lane0_ph = 0x1000, 0x12
    lane0_mask, lane0_data = 0xFFFF, DATA_PATTERN
    for off in range(16):
        mask1 = (0xFFFF, 0x00FF, 0xFF00)[off % 3]
        data1 = DATA_PATTERN ^ ((off + 1) * 0x01010101010101010101010101010101)
        vaddr1 = 0x2000 + off
        ph1 = 0x34 + off
        fields = rdata_lane0(
            vaddr=lane0_vaddr, paddr_high=lane0_ph, byte_mask=lane0_mask,
            data=lane0_data,
        )
        fields.update(rdata_lane1(
            vaddr=vaddr1, paddr_high=ph1, byte_mask=mask1, data=data1,
            committed=1,
        ))
        await env.drive_and_step(env.inputs.updated(**fields), 1)
        enq = env.last_snapshot
        assert enq.outputs["sbuffer_req0"]["valid"] == 0
        assert enq.outputs["sbuffer_req1"]["valid"] == 0
        assert enq.outputs["counts"]["rdata_move_cnt"] == 2, f"dual P off={off}"
        await env.update_inputs(1, **RDATA_IDLE)
        fire = env.last_snapshot
        req0 = fire.outputs["sbuffer_req0"]
        req1 = fire.outputs["sbuffer_req1"]
        assert req0["valid"] == 1 and req1["valid"] == 1, f"dual fire off={off}"
        assert_fields(
            req0, lane0_payload(lane0_vaddr, lane0_ph, lane0_mask, lane0_data),
            f"dual req0 off={off}",
        )
        assert_fields(
            req1, lane1_payload(vaddr1, ph1, mask1, data1),
            f"dual req1 off={off}",
        )
        assert req1["wline"] == 0
        assert fire.outputs["counts"]["rdata_move_cnt"] == 0
        await env.step(1)
        after = env.last_snapshot
        assert after.outputs["sbuffer_req0"]["valid"] == 0
        assert after.outputs["sbuffer_req1"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    assert counts["completed"] >= 32


@pytest.mark.scenario("S-LANE1-STALL-AND-ORDER")
async def test_template_lane1_stall_and_order(env):
    """S-LANE1-STALL-AND-ORDER (R-LANE1): lane1 stall and strict order.

    Legal stimulus: construct three pre-states: (1) lane1 cross16Byte_1=1 with
    lane0 cross16Byte_0=0 (unalignStall_1=1); (2) lane0 disabled by
    committed_0=0, vecInactive_0=1 or cboStall_0=1 while lane1 conditions are
    satisfied; (3) both lanes valid; Sbuffer ready starts at 0 then releases.

    Independent expected: class 1 unalignStall_1 disables the lane1 normal path
    and produces no req_1; class 2 lane1 does not bypass an invalid lane0 and
    produces no req_1; class 3 both lanes output in enqueue order on later
    cycles with lane1 never earlier than lane0.  unalignStall_1 blocking and UQ
    address replacement over all lane1 paths remain unconfirmed candidates.

    Completion obligation: check consecutive posedges and req_0/req_1 handshake
    edges for no lane1 request while blocked and correct order/payload after
    release; record the unalignStall_1 and UQ lane1-path gaps.
    """
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    l0 = dict(vaddr=0x1000, paddr_high=0x12, byte_mask=0xFFFF, data=DATA_PATTERN)
    l1 = dict(
        vaddr=0x2004, paddr_high=0x34, byte_mask=0x0F0F,
        data=DATA_PATTERN ^ 0x11111111111111111111111111111111, committed=1,
    )
    # Class 1: lane1 cross16Byte_1=1 with lane0 cross16Byte_0=0.
    fields = rdata_lane0(**l0)
    fields.update(rdata_lane1(cross16_byte=1, **l1))
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    fire = env.last_snapshot
    assert fire.outputs["sbuffer_req0"]["valid"] == 1
    assert_fields(fire.outputs["sbuffer_req0"], lane0_payload(**l0), "class1 req0")
    assert fire.outputs["sbuffer_req1"]["valid"] == 0, "unalignStall_1 blocked lane1"
    await env.step(1)

    # Class 2a: committed_0=0 blocks lane1 bypass.
    await env.reset()
    fields = rdata_lane0(committed=0, **l0)
    fields.update(rdata_lane1(**l1))
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    assert_no_requests(env.last_snapshot, "class2a committed0=0")
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 0
    await env.update_inputs(1, **RDATA_IDLE)
    assert_no_requests(env.last_snapshot, "class2a next")

    # Class 2b: vecInactive_0=1 blocks lane1 bypass (lane0 prefix C=1).
    await env.reset()
    fields = rdata_lane0(vec_inactive=1, **l0)
    fields.update(rdata_lane1(**l1))
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    snap = env.last_snapshot
    assert snap.outputs["sbuffer_req0"]["valid"] == 0
    assert snap.outputs["sbuffer_req1"]["valid"] == 0, "vecInactive lane0 blocks lane1"
    assert snap.outputs["uncache_req"]["valid"] == 0
    assert snap.outputs["dcache"]["req_valid"] == 0
    assert snap.outputs["counts"]["rdata_move_cnt"] == 1, "inactive prefix C"
    await env.update_inputs(1, **RDATA_IDLE)
    assert_no_requests(env.last_snapshot, "class2b next")

    # Class 2c: cboStall_0=1 (isCbo_0=1 outside cboState1/empty) blocks lane1.
    await env.reset()
    fields = rdata_lane0(is_cbo=1, data_valid=0, cbo_type=0, **l0)
    fields.update(rdata_lane1(**l1))
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    snap = env.last_snapshot
    assert snap.outputs["sbuffer_req0"]["valid"] == 0
    assert snap.outputs["sbuffer_req1"]["valid"] == 0, "cboStall blocks lane1"
    assert snap.outputs["sbuffer_ctrl"]["flush"] == 0
    assert snap.outputs["counts"]["rdata_move_cnt"] == 0
    await env.update_inputs(1, **RDATA_IDLE)
    assert_no_requests(env.last_snapshot, "class2c next")

    # Class 3: both lanes valid; ready=0 first then release.
    await env.reset()
    env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=0)
    fields = rdata_lane0(**l0)
    fields.update(rdata_lane1(**l1))
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 2
    await env.update_inputs(1, **RDATA_IDLE)
    for cycle in range(2):
        held = env.last_snapshot
        assert held.outputs["sbuffer_req0"]["valid"] == 1
        assert held.outputs["sbuffer_req1"]["valid"] == 1
        assert not (
            held.outputs["sbuffer_req1"]["valid"] == 1
            and held.outputs["sbuffer_req0"]["valid"] == 0
        ), "lane1 must not precede lane0"
        assert_fields(held.outputs["sbuffer_req0"], lane0_payload(**l0), "class3 req0")
        assert_fields(held.outputs["sbuffer_req1"], lane1_payload(**l1), "class3 req1")
        if cycle == 0:
            await env.step(1)
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    await env.step(1)
    fire = env.last_snapshot
    assert fire.outputs["sbuffer_req0"]["valid"] == 1
    assert fire.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(fire.outputs["sbuffer_req0"], lane0_payload(**l0), "class3 fire req0")
    assert_fields(fire.outputs["sbuffer_req1"], lane1_payload(**l1), "class3 fire req1")
    await env.step(1)
    after = env.last_snapshot
    assert after.outputs["sbuffer_req0"]["valid"] == 0
    assert after.outputs["sbuffer_req1"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("candidate gaps retained: unalignStall_1 blocking and UQ lane1-path priority are inferred/open")


@pytest.mark.scenario("S-LANE1-UQ-ADDR-REPLACE")
async def test_template_lane1_uq_addr_replace(env):
    """S-LANE1-UQ-ADDR-REPLACE (R-LANE1): UQ complete 8-bit match replaces addr.

    Legal stimulus: drive legal dual-lane cacheable normal items (lane0 meets
    R-CACHE); UQ provides complete 8-bit {first_flag,second_flag,value[5:0]}
    equal to io_rdataPtrExt_0_* with valid=1, same value with different flags
    and valid=1, full mismatch and valid=1, and match with valid=0; UQ paddr is
    distinguishable from lane1 own address; cover lane0 cross16Byte_0=0 and 1.

    Independent expected: only when the complete 8-bit SqPtr is equal AND
    io_fromUnalignQueue_valid=1 is lane1 addr replaced at the outermost mux by
    io_fromUnalignQueue_bits_paddr (regardless of cross16Byte_0); otherwise
    lane1 uses its own aligned address or the split second-segment default.
    Same value with different flags must not match; valid=0 must not replace.

    Completion obligation: compare addr and vaddr/data/mask correspondence on
    the req_1 handshake over match/mismatch/valid=0/1 and cross16Byte_0=0/1;
    record the full-flag match and outermost-priority behavior plus the gap.
    """
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    uq_paddr = 0xAA55AA55AA55
    l0 = dict(vaddr=0x1004, paddr_high=0x12, byte_mask=0xFFFF, data=DATA_PATTERN)
    l1 = dict(
        vaddr=0x2008, paddr_high=0x34, byte_mask=0xFF00,
        data=DATA_PATTERN ^ 0x22222222222222222222222222222222, committed=1,
    )
    cases = {
        "match": (1, 0, 0x2A, 1),
        "flags": (0, 1, 0x2A, 1),
        "mismatch": (1, 0, 0x2B, 1),
        "valid0": (1, 0, 0x2A, 0),
    }
    for cross16 in (0, 1):
        for kind, (uf, us, uv, uvalid) in cases.items():
            env.set_controls(
                rdata_ptr0_first_flag=1, rdata_ptr0_second_flag=0,
                rdata_ptr0_value=0x2A,
                uq_sq_idx_first_flag=uf, uq_sq_idx_second_flag=us,
                uq_sq_idx_value=uv, uq_valid=uvalid, uq_paddr=uq_paddr,
            )
            match = kind == "match"
            fields = rdata_lane0(cross16_byte=cross16, **l0)
            if cross16 == 0:
                fields.update(rdata_lane1(**l1))
            await env.drive_and_step(env.inputs.updated(**fields), 1)
            enq = env.last_snapshot
            assert enq.outputs["sbuffer_req0"]["valid"] == 0
            assert enq.outputs["sbuffer_req1"]["valid"] == 0
            assert enq.outputs["counts"]["rdata_move_cnt"] == (2 if cross16 == 0 else 1)
            await env.update_inputs(1, **RDATA_IDLE)
            fire = env.last_snapshot
            req0 = fire.outputs["sbuffer_req0"]
            req1 = fire.outputs["sbuffer_req1"]
            assert req0["valid"] == 1 and req1["valid"] == 1, f"{kind} cross16={cross16}"
            if cross16 == 0:
                exp0 = lane0_payload(**l0)
                exp1 = lane1_payload(**l1)
                if match:
                    exp1 = dict(exp1, addr=uq_paddr)
            else:
                exp0, exp1 = split_payload(
                    l0["vaddr"], l0["paddr_high"], l0["byte_mask"], l0["data"],
                    uq_paddr=uq_paddr, uq_match=match,
                )
            assert_fields(req0, exp0, f"uq-replace req0 {kind} cross16={cross16}")
            assert_fields(req1, exp1, f"uq-replace req1 {kind} cross16={cross16}")
            await env.step(1)
            after = env.last_snapshot
            assert after.outputs["sbuffer_req0"]["valid"] == 0
            assert after.outputs["sbuffer_req1"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("candidate gap retained: UQ address replacement on all lane1 paths is inferred/open")


@pytest.mark.scenario("S-SPLIT-SAME-PAGE")
async def test_template_split_same_page(env):
    """S-SPLIT-SAME-PAGE (R-SPLIT): cross16 lane0 split into two same-page segments.

    Legal stimulus: drive lane0 committed=1, memoryType_0[1:0]=00,
    vecInactive_0=0, isCbo_0=0, cboStall_0=0, cross16Byte_0=1 with
    vaddr_0[3:0]=1..15; UQ is mismatched on the complete 8-bit SqPtr or
    valid=0; both Sbuffer port ready=1 after starting from an empty queue.

    Independent expected: both segments are accepted by EnterSbufferQueue on
    the same posedge and then output separately: first segment (lane0)
    addr={paddrHigh_0,vaddr_0[11:4],4b0000}, vaddr={vaddr_0[49:4],4b0000},
    data=outData_0, mask=outMask_0 & (16bFFFF << vaddr_0[3:0]), deqPtrMove=0;
    second segment (lane1) addr=first addr+0x10, vaddr=first vaddr+0x10,
    data=outData_0, mask=outMask_0 & ~(16bFFFF << vaddr_0[3:0]),
    deqPtrMove=1; rdata move counts only 1.

    Completion obligation: compare fields on both req handshakes, verify
    same-cycle acceptance, lane0 deqPtrMove=0/lane1=1, io_rdataPtrMoveCnt +1
    only and downstream fire credit replenished by 1 only; record the UQ
    mismatch same-page fallback gap.
    """
    uq_paddr = 0xBB66BB66BB66
    deq_txn = DeqTransaction(lane0=DeqLane(committed=1, memory_type=0))
    for off in range(1, 16):
        await env.reset()
        env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
        mismatch = off % 2 == 0
        env.set_controls(
            rdata_ptr0_first_flag=0, rdata_ptr0_second_flag=1,
            rdata_ptr0_value=0x15,
            uq_sq_idx_first_flag=0, uq_sq_idx_second_flag=1,
            uq_sq_idx_value=(0x2A if mismatch else 0x15),
            uq_valid=(1 if mismatch else 0), uq_paddr=uq_paddr,
        )
        vaddr = 0x1000 + off
        ph, mask = 0x12, 0xFFFF
        data = DATA_PATTERN
        fields = rdata_lane0(
            vaddr=vaddr, paddr_high=ph, byte_mask=mask, data=data,
            cross16_byte=1,
        )
        await env.drive_and_step(env.inputs.updated(**fields), 1)
        enq = env.last_snapshot
        assert enq.outputs["sbuffer_req0"]["valid"] == 0
        assert enq.outputs["sbuffer_req1"]["valid"] == 0
        assert enq.outputs["counts"]["rdata_move_cnt"] == 1, f"split P off={off}"
        await env.update_inputs(1, **RDATA_IDLE)
        fire = env.last_snapshot
        seg0, seg1 = split_payload(
            vaddr, ph, mask, data, uq_paddr=uq_paddr, uq_match=False
        )
        assert fire.outputs["sbuffer_req0"]["valid"] == 1
        assert fire.outputs["sbuffer_req1"]["valid"] == 1
        assert_fields(fire.outputs["sbuffer_req0"], seg0, f"split req0 off={off}")
        assert_fields(fire.outputs["sbuffer_req1"], seg1, f"split req1 off={off}")
        assert fire.outputs["counts"]["rdata_move_cnt"] == 0
        # Split credit replenishment: lane0 deqPtrMove=0, lane1=1 -> credit +1 only.
        env.set_controls(
            deq_ptr0_first_flag=0, deq_ptr0_second_flag=0, deq_ptr0_value=0x10,
            deq_ptr1_first_flag=0, deq_ptr1_second_flag=0, deq_ptr1_value=0x20,
        )
        snap1 = await env.apply_deq(deq_txn)
        assert snap1.outputs["counts"]["sq_deq_cnt"] == 1, (
            f"split credit replenished by 1 only off={off}"
        )
        snap0 = await env.apply_deq(deq_txn)
        assert snap0.outputs["counts"]["sq_deq_cnt"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("candidate gap retained: UQ mismatch same-page +0x10 fallback is inferred/open")


@pytest.mark.scenario("S-SPLIT-UQ-CROSS-PAGE")
async def test_template_split_uq_cross_page(env):
    """S-SPLIT-UQ-CROSS-PAGE (R-SPLIT): UQ match supplies cross-page second segment.

    Legal stimulus: drive cross16Byte_0=1 legal lane0 item as in
    S-SPLIT-SAME-PAGE; UQ provides complete 8-bit sqIdx equal to
    io_rdataPtrExt_0_* with valid=1 and a 48-bit paddr distinguishable from
    first-segment addr+0x10; also cover flags-different/value-same and valid=0
    mismatch boundaries.

    Independent expected: on complete 8-bit match with valid=1 the second
    segment addr is io_fromUnalignQueue_bits_paddr (outermost priority) while
    vaddr is still first vaddr+0x10 and data/mask reuse the first outData_0 /
    outMask_0 split expressions; flags-different or valid=0 does not replace
    and falls back to first-segment addr+0x10.

    Completion obligation: at req_0/req_1 handshakes verify second-segment
    addr/vaddr/data/mask and same-cycle enqueue order over match/mismatch and
    valid combinations; record the cross-page identity contract gap.
    """
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    uq_paddr = 0xCC77CC77CC77
    vaddr, ph, mask, data = 0x1004, 0x12, 0xFFFF, DATA_PATTERN
    cases = {
        "match": (0, 1, 0x15, 1, True),
        "flags": (1, 0, 0x15, 1, False),
        "value": (0, 1, 0x16, 1, False),
        "valid0": (0, 1, 0x15, 0, False),
    }
    for kind, (uf, us, uv, uvalid, match) in cases.items():
        await env.reset()
        env.set_controls(
            sbuffer_req0_ready=1, sbuffer_req1_ready=1,
            rdata_ptr0_first_flag=0, rdata_ptr0_second_flag=1,
            rdata_ptr0_value=0x15,
            uq_sq_idx_first_flag=uf, uq_sq_idx_second_flag=us,
            uq_sq_idx_value=uv, uq_valid=uvalid, uq_paddr=uq_paddr,
        )
        fields = rdata_lane0(
            vaddr=vaddr, paddr_high=ph, byte_mask=mask, data=data,
            cross16_byte=1,
        )
        await env.drive_and_step(env.inputs.updated(**fields), 1)
        enq = env.last_snapshot
        assert enq.outputs["sbuffer_req0"]["valid"] == 0
        assert enq.outputs["sbuffer_req1"]["valid"] == 0
        assert enq.outputs["counts"]["rdata_move_cnt"] == 1
        await env.update_inputs(1, **RDATA_IDLE)
        fire = env.last_snapshot
        seg0, seg1 = split_payload(
            vaddr, ph, mask, data, uq_paddr=uq_paddr, uq_match=match
        )
        assert fire.outputs["sbuffer_req0"]["valid"] == 1
        assert fire.outputs["sbuffer_req1"]["valid"] == 1
        assert_fields(fire.outputs["sbuffer_req0"], seg0, f"cross-page req0 {kind}")
        assert_fields(fire.outputs["sbuffer_req1"], seg1, f"cross-page req1 {kind}")
        assert fire.outputs["counts"]["rdata_move_cnt"] == 0
        await env.step(1)
        after = env.last_snapshot
        assert after.outputs["sbuffer_req0"]["valid"] == 0
        assert after.outputs["sbuffer_req1"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("candidate gap retained: cross-page second-segment identity contract is inferred/open")


@pytest.mark.scenario("S-SPLIT-CAPACITY-ATOMIC")
async def test_template_split_capacity_atomic(env):
    """S-SPLIT-CAPACITY-ATOMIC (R-SPLIT): split acceptance is all-or-nothing.

    Legal stimulus: send one cacheable item with both Sbuffer ready=0 so
    EnterSbufferQueue occupies 1 or 2 slots; then send a cross16Byte_0=1 legal
    item; then switch req_0/req_1 ready from only one fireable to both
    fireable and observe req valid and subsequent handshakes.

    Independent expected: with cross16Byte_0=1, toSbufferValid_0 requires both
    dataQueue entry readies simultaneously 1: if either is unavailable lane0
    valid=0 and neither the first nor second segment may be accepted alone;
    when both are available both segments enqueue on the same cycle in atomic
    order.  No partial split, lost segment or duplicate segment may occur when
    the queue is empty, half-full or full.

    Completion obligation: cover empty/half-full/full and one-ready/both-ready
    pre-states; at each posedge verify no partial segment output, same-cycle
    acceptance of both segments and complete final delivery of both; internal
    dataQueue ready has no top-level port (OBS-10) and is inferred from
    handshake consequences only.
    """
    split_vaddr, ph, mask = 0x1004, 0x12, 0x00FF
    split_data = DATA_PATTERN
    split_fields = rdata_lane0(
        vaddr=split_vaddr, paddr_high=ph, byte_mask=mask, data=split_data,
        cross16_byte=1,
    )
    seg0, seg1 = split_payload(split_vaddr, ph, mask, split_data)
    A = dict(vaddr=0x2000, paddr_high=0x34, byte_mask=0xFFFF,
             data=DATA_PATTERN ^ 0x11111111111111111111111111111111)
    B = dict(vaddr=0x3000, paddr_high=0x56, byte_mask=0xFFFF,
             data=DATA_PATTERN ^ 0x22222222222222222222222222222222)

    async def drive_fields(env, fields):
        return await env.drive_and_step(env.inputs.updated(**fields), 1)

    # Phase A: empty queue accepts both segments atomically.
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    await drive_fields(env, split_fields)
    enq = env.last_snapshot
    assert enq.outputs["sbuffer_req0"]["valid"] == 0
    assert enq.outputs["sbuffer_req1"]["valid"] == 0
    assert enq.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    fire = env.last_snapshot
    assert fire.outputs["sbuffer_req0"]["valid"] == 1
    assert fire.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(fire.outputs["sbuffer_req0"], seg0, "atomic empty seg0")
    assert_fields(fire.outputs["sbuffer_req1"], seg1, "atomic empty seg1")
    await env.step(1)
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0
    assert env.last_snapshot.outputs["sbuffer_req1"]["valid"] == 0

    # Phase B: half-full (1 occupied slot); cross16 waits until both entries ready.
    await env.reset()
    env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=1)
    await drive_fields(env, rdata_lane0(**A))
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    held = env.last_snapshot
    assert held.outputs["sbuffer_req0"]["valid"] == 1
    assert_fields(held.outputs["sbuffer_req0"], lane0_payload(**A), "half-fill A")
    assert held.outputs["sbuffer_req1"]["valid"] == 0
    await drive_fields(env, split_fields)
    blocked = env.last_snapshot
    assert blocked.outputs["sbuffer_req0"]["valid"] == 1
    assert_fields(blocked.outputs["sbuffer_req0"], lane0_payload(**A), "half held A")
    assert blocked.outputs["sbuffer_req1"]["valid"] == 0, "no partial split segment"
    assert blocked.outputs["counts"]["rdata_move_cnt"] == 0, "split blocked atomic"
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    await env.step(1)
    reuse = env.last_snapshot
    assert reuse.outputs["sbuffer_req0"]["valid"] == 1
    assert_fields(reuse.outputs["sbuffer_req0"], lane0_payload(**A), "half reuse A")
    assert reuse.outputs["sbuffer_req1"]["valid"] == 0
    assert reuse.outputs["counts"]["rdata_move_cnt"] == 1, "atomic split accept"
    await env.update_inputs(1, **RDATA_IDLE)
    both = env.last_snapshot
    assert both.outputs["sbuffer_req0"]["valid"] == 1
    assert both.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(both.outputs["sbuffer_req0"], seg0, "half seg0")
    assert_fields(both.outputs["sbuffer_req1"], seg1, "half seg1")
    await env.step(1)
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0
    assert env.last_snapshot.outputs["sbuffer_req1"]["valid"] == 0

    # Phase C: full queue; one-ready keeps split blocked, both-ready accepts atomically.
    await env.reset()
    env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=0)
    await drive_fields(env, rdata_lane0(**A))
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    await drive_fields(env, rdata_lane0(**B))
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    full = env.last_snapshot
    assert full.outputs["sbuffer_req0"]["valid"] == 1
    assert full.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(full.outputs["sbuffer_req0"], lane0_payload(**A), "full A")
    assert_fields(full.outputs["sbuffer_req1"], lane0_payload(**B), "full B")
    await drive_fields(env, split_fields)
    blocked_full = env.last_snapshot
    assert blocked_full.outputs["sbuffer_req0"]["valid"] == 1
    assert blocked_full.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(blocked_full.outputs["sbuffer_req0"], lane0_payload(**A), "full held A")
    assert_fields(blocked_full.outputs["sbuffer_req1"], lane0_payload(**B), "full held B")
    assert blocked_full.outputs["counts"]["rdata_move_cnt"] == 0
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=0)
    await env.step(1)
    one_ready = env.last_snapshot
    assert one_ready.outputs["sbuffer_req0"]["valid"] == 1
    assert_fields(one_ready.outputs["sbuffer_req0"], lane0_payload(**A), "one-ready A")
    assert one_ready.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(one_ready.outputs["sbuffer_req1"], lane0_payload(**B), "one-ready B held")
    assert one_ready.outputs["counts"]["rdata_move_cnt"] == 0, "still blocked"
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    await env.step(1)
    accept = env.last_snapshot
    assert accept.outputs["sbuffer_req0"]["valid"] == 1
    assert_fields(accept.outputs["sbuffer_req0"], lane0_payload(**B), "accept edge B")
    assert accept.outputs["sbuffer_req1"]["valid"] == 0
    assert accept.outputs["counts"]["rdata_move_cnt"] == 1, "atomic accept both-ready"
    await env.update_inputs(1, **RDATA_IDLE)
    final0 = env.last_snapshot
    assert final0.outputs["sbuffer_req0"]["valid"] == 1
    assert final0.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(final0.outputs["sbuffer_req0"], seg0, "full final seg0")
    assert_fields(final0.outputs["sbuffer_req1"], seg1, "full final seg1")
    await env.step(1)
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0
    assert env.last_snapshot.outputs["sbuffer_req1"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("observation limit OBS-10: internal dataQueue ready inferred from handshakes only")


@pytest.mark.scenario("S-WLINE-STORE")
async def test_template_wline_store(env):
    """S-WLINE-STORE (R-WLINE): ordinary stores keep wline=0.

    Legal stimulus: drive ordinary committed cacheable store with isCbo_0=0,
    cboType_0 taking 0..3, cross16Byte_0=0; also drive a lane0+lane1 normal
    store with isCbo_1=0; both Sbuffer ports ready=1.

    Independent expected: ordinary store io_writeToSbuffer_req_0_bits_wline=0;
    lane1 normal item io_writeToSbuffer_req_1_bits_wline=0; requests appear
    from registered entries on the next cycle after enqueue and wline does not
    change with downstream ready.

    Completion obligation: check wline=0 and the remaining payload fields on
    req_0/req_1 valid && ready handshakes, covering cboType 0..3 ordinary
    stores and lane1 isCbo_1=0.
    """
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    for cbo_type in range(4):
        vaddr = 0x1000 + cbo_type
        ph = 0x20 + cbo_type
        mask = 0xFFFF if cbo_type % 2 == 0 else 0xFF00
        data = DATA_PATTERN ^ (cbo_type * 0x01010101010101010101010101010101)
        fields = rdata_lane0(
            vaddr=vaddr, paddr_high=ph, byte_mask=mask, data=data,
            cbo_type=cbo_type, is_cbo=0,
        )
        await env.drive_and_step(env.inputs.updated(**fields), 1)
        assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
        await env.update_inputs(1, **RDATA_IDLE)
        req0 = env.last_snapshot.outputs["sbuffer_req0"]
        assert req0["valid"] == 1
        assert_fields(
            req0, lane0_payload(vaddr, ph, mask, data, wline=0),
            f"wline-store cboType={cbo_type}",
        )
        await env.step(1)
        assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0

    # Backpressure: wline=0 stays stable while the registered entry is held.
    vaddr, ph, mask, data = 0x1804, 0x28, 0x00FF, DATA_PATTERN
    env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=0)
    fields = rdata_lane0(
        vaddr=vaddr, paddr_high=ph, byte_mask=mask, data=data,
        cbo_type=1, is_cbo=0,
    )
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    await env.update_inputs(1, **RDATA_IDLE)
    for _ in range(2):
        held = env.last_snapshot.outputs["sbuffer_req0"]
        assert held["valid"] == 1
        assert held["wline"] == 0
        assert_fields(
            held, lane0_payload(vaddr, ph, mask, data, wline=0), "wline held"
        )
        await env.step(1)
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    await env.step(1)
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 1
    await env.step(1)
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0

    # Dual lane normal store with lane1 isCbo=0 (cboType=3 still wline=0).
    l0 = dict(vaddr=0x1000, paddr_high=0x12, byte_mask=0xFFFF, data=DATA_PATTERN)
    l1 = dict(
        vaddr=0x2008, paddr_high=0x34, byte_mask=0xFF00,
        data=DATA_PATTERN ^ 0x33333333333333333333333333333333,
        committed=1, cbo_type=3, is_cbo=0,
    )
    fields = rdata_lane0(**l0)
    fields.update(rdata_lane1(**l1))
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    await env.update_inputs(1, **RDATA_IDLE)
    fire = env.last_snapshot
    assert fire.outputs["sbuffer_req0"]["valid"] == 1
    assert fire.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(fire.outputs["sbuffer_req0"], lane0_payload(**l0), "wline dual req0")
    assert_fields(fire.outputs["sbuffer_req1"], lane1_payload(**l1), "wline dual req1")
    assert fire.outputs["sbuffer_req1"]["wline"] == 0
    await env.step(1)
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0


@pytest.mark.scenario("S-WLINE-CBO-NONZERO")
async def test_template_wline_cbo_nonzero(env):
    """S-WLINE-CBO-NONZERO (R-WLINE): non-zero CBO bypasses Sbuffer wline path.

    Legal stimulus: drive isCbo_0=1 with cboType_0=0/1/2, dataValid_0=addrValid_0=1,
    hasException_0=0, committed_0=1; Sbuffer ready=1; observe whether any
    writeToSbuffer request and wline are produced.

    Independent expected: CBO non-zero goes from state0 to state2 flush and
    does not satisfy the Sbuffer path (cboStall_0=1), so no
    io_writeToSbuffer_req_0_valid and no wline request are produced; then
    io_sbufferCtrl_req_flush=1 and the DCache req/resp flow follows.

    Completion obligation: check over multiple posedges that req_0/req_1 valid
    stays 0 and that flush and subsequent DCache req appear; record that wline
    is not applicable on the non-zero CBO path and do not claim the wline
    expression is verified by this scenario.
    """
    from transactions import CboRequestTxn

    vaddr, ph, mask = 0x4004, 0x78, 0x5A5A
    data = DATA_PATTERN
    for cbo_type in (0, 1, 2):
        await env.reset()
        env.set_controls(
            sbuffer_req0_ready=1, sbuffer_req1_ready=1,
            sbuffer_resp_empty=0, dcache_req_ready=0, writeback_ready=1,
            head_rob_flag=1, head_rob_value=0x44, head_rob_is_former=0,
        )
        txn = CboRequestTxn(
            vaddr=vaddr, paddr_high=ph, byte_mask=mask, data=data,
            cbo_type=cbo_type, memory_type=0,
        )
        handle = await env.offer(txn)
        snap = env.last_snapshot
        assert snap.outputs["sbuffer_req0"]["valid"] == 0
        assert snap.outputs["sbuffer_req1"]["valid"] == 0
        assert snap.outputs["sbuffer_ctrl"]["flush"] == 0
        assert snap.outputs["dcache"]["req_valid"] == 0

        await env.step(1)
        snap = env.last_snapshot
        assert snap.outputs["sbuffer_req0"]["valid"] == 0
        assert snap.outputs["sbuffer_req1"]["valid"] == 0
        assert snap.outputs["sbuffer_ctrl"]["flush"] == 1, f"flush cbo={cbo_type}"

        env.set_controls(sbuffer_resp_empty=1)
        await env.step(1)
        snap = env.last_snapshot
        assert snap.outputs["sbuffer_req0"]["valid"] == 0
        assert snap.outputs["sbuffer_req1"]["valid"] == 0
        assert snap.outputs["dcache"]["req_valid"] == 0

        await env.step(1)
        held = env.last_snapshot
        assert held.outputs["dcache"]["req_valid"] == 1
        assert held.outputs["sbuffer_req0"]["valid"] == 0
        assert held.outputs["sbuffer_req1"]["valid"] == 0
        expected_addr = (((ph & 0xFFFFFFFFF) << 12) | (vaddr & 0xFFF)) & ((1 << 64) - 1)
        assert held.outputs["dcache"]["req_opcode"] == cbo_type & 0x3
        assert held.outputs["dcache"]["req_address"] == expected_addr
        assert held.outputs["counts"]["rdata_move_cnt"] == 0

        env.set_controls(dcache_req_ready=1)
        await env.step(1)
        acc = env.last_snapshot
        assert acc.outputs["dcache"]["req_valid"] == 1
        assert acc.outputs["sbuffer_req0"]["valid"] == 0
        assert acc.outputs["sbuffer_req1"]["valid"] == 0
        assert handle.accepted

        env.set_controls(dcache_resp_valid=1)
        await env.step(1)
        resp = env.last_snapshot
        assert resp.outputs["dcache"]["resp_ready"] == 1
        assert resp.outputs["sbuffer_req0"]["valid"] == 0
        assert resp.outputs["sbuffer_req1"]["valid"] == 0
        env.set_controls(dcache_resp_valid=0)

        await env.step(1)
        wb = env.last_snapshot
        assert wb.outputs["writeback"]["valid"] == 1
        assert wb.outputs["sbuffer_req0"]["valid"] == 0
        assert wb.outputs["sbuffer_req1"]["valid"] == 0
        assert wb.outputs["counts"]["rdata_move_cnt"] == 1
        assert handle.completed
        await env.step(1)
        assert env.last_snapshot.outputs["writeback"]["valid"] == 0
        counts = await env.finish(
            timeout_cycles=4, observe_cycles=1,
            require_offer=True, require_accept=True,
        )
        assert counts["outstanding"] == 0
    print("observation: non-zero CBO has no Sbuffer write; wline not applicable here")


@pytest.mark.scenario("S-RDATAMOVE-SBUF-ENQ")
async def test_template_rdatamove_sbuf_enq(env):
    """S-RDATAMOVE-SBUF-ENQ (R-RDATAMOVE): P counts enqueue acceptance only.

    Legal stimulus: drive legal cacheable committed rdata items: single lane0,
    dual lane normal, cross16Byte_0=1 split and CBO.zero (headIsCboZero=1);
    Sbuffer both ports ready start 0 then 1; record the enqueue acceptance edge
    where EnterSbufferQueue accepts toSbufferValid and the downstream req fire
    edge separately.

    Independent expected: combinational io_rdataPtrMoveCnt P term counts
    acceptance events entering EnterSbufferQueue: single lane0 counts 1, dual
    lane normal at most 2, cross16Byte split counts only lane0 once (1), and
    headIsCboZero gives pipelineConnectFireNum=0 (0); downstream req fire is
    not counted in P in the same cycle and only replenishes credit through
    deqPtrMove on a later cycle; A and C/B/P are mutually exclusive in the
    legal domain.

    Completion obligation: compare io_rdataPtrMoveCnt every posedge across
    single/dual/split/CBO.zero and downstream-fire timing; verify split counts
    once and no duplicate counting; record enqueue-acceptance vs fire timing.
    """
    from transactions import CboRequestTxn

    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    l0 = dict(vaddr=0x1004, paddr_high=0x12, byte_mask=0xFFFF, data=DATA_PATTERN)
    l1 = dict(
        vaddr=0x2008, paddr_high=0x34, byte_mask=0x0F0F,
        data=DATA_PATTERN ^ 0x55555555555555555555555555555555, committed=1,
    )
    # Single lane0: P=1 at acceptance, downstream fire is not counted as P.
    await env.drive_and_step(env.inputs.updated(**rdata_lane0(**l0)), 1)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 0
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 1
    await env.step(1)

    # Dual lane normal: P=2 at acceptance.
    fields = rdata_lane0(**l0)
    fields.update(rdata_lane1(**l1))
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 2
    await env.update_inputs(1, **RDATA_IDLE)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 0
    assert env.last_snapshot.outputs["sbuffer_req1"]["valid"] == 1
    await env.step(1)

    # Cross16 split: P counts lane0 once (1), not 2; downstream fire adds none.
    await env.drive_and_step(
        env.inputs.updated(**rdata_lane0(cross16_byte=1, **l0)), 1
    )
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 0
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 1
    assert env.last_snapshot.outputs["sbuffer_req1"]["valid"] == 1
    await env.step(1)

    # CBO.zero: headIsCboZero forces pipelineConnectFireNum=0 (P=0).
    await env.reset()
    env.set_controls(
        sbuffer_req0_ready=1, sbuffer_req1_ready=1,
        sbuffer_resp_empty=0, writeback_ready=1,
    )
    txn = CboRequestTxn(
        vaddr=0x5004, paddr_high=0x22, byte_mask=0xFFFF, data=DATA_PATTERN,
        cbo_type=0b11, memory_type=0,
    )
    handle = await env.offer(txn)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 0
    await env.step(1)  # state1 enq edge: wline=1 entry accepted, P=0
    enq = env.last_snapshot
    assert enq.outputs["sbuffer_req0"]["valid"] == 0
    assert enq.outputs["counts"]["rdata_move_cnt"] == 0
    await env.step(1)  # req fire edge: wline=1, P not counted
    fire = env.last_snapshot
    assert fire.outputs["sbuffer_req0"]["valid"] == 1
    assert fire.outputs["sbuffer_req0"]["wline"] == 1
    assert fire.outputs["sbuffer_ctrl"]["flush"] == 1
    assert fire.outputs["counts"]["rdata_move_cnt"] == 0
    env.set_controls(sbuffer_resp_empty=1)
    await env.step(1)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 0
    await env.step(1)  # writeback fire A=1
    assert env.last_snapshot.outputs["writeback"]["valid"] == 1
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    assert handle.completed
    await env.step(1)
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("enqueue acceptance vs downstream fire timing recorded across single/dual/split/CBO.zero")


@pytest.mark.scenario("S-RDATAMOVE-INACTIVE-PREFIX")
async def test_template_rdatamove_inactive_prefix(env):
    """S-RDATAMOVE-INACTIVE-PREFIX (R-RDATAMOVE): C/B vecInactive prefix count.

    Legal stimulus: construct committed lane0-only vecInactive, lane1-only
    vecInactive and both-lanes vecInactive items, each with dataQueue empty
    (dataQueue_empty=1) and non-empty (dataQueue_empty=0) pre-states; also send
    a legal subsequent active item to observe prefix advance.

    Independent expected:
    C=rdataPtrVectorInactiveValid_0=committed_0 & dataQueue_empty & vecInactive_0;
    B=committed_1 & dataQueue_empty & vecInactive_1 & (C | pipelineConnectFireNum[0]);
    therefore lane0-only inactive in an empty queue counts 1, both inactive in
    an empty queue counts 2, lane1-only inactive without C/P counts 0, and an
    inactive prefix in a non-empty queue counts 0; no Sbuffer request is
    produced and io_sqDeqCnt follows the independent deq-side rule.

    Completion obligation: compare io_rdataPtrMoveCnt every posedge over
    single/dual/lane1-only and empty/non-empty; verify no Sbuffer request and
    no duplicate count; record the lane1 prefix dependency candidate behavior.
    """
    patterns = [
        ("lane0-only", 1, rdata_lane0(committed=1, vec_inactive=1), 1),
        ("both", 2, {**rdata_lane0(committed=1, vec_inactive=1),
                     **rdata_lane1(committed=1, vec_inactive=1)}, 2),
        ("lane1-only", 0, {**rdata_lane0(committed=0),
                           **rdata_lane1(committed=1, vec_inactive=1)}, 0),
    ]
    A = dict(vaddr=0x1800, paddr_high=0x18, byte_mask=0xFFFF,
             data=DATA_PATTERN ^ 0x77777777777777777777777777777777)
    for name, _lanes, fields, exp_empty in patterns:
        # Empty dataQueue pre-state.
        await env.reset()
        env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
        await env.drive_and_step(env.inputs.updated(**fields), 1)
        snap = env.last_snapshot
        assert snap.outputs["counts"]["rdata_move_cnt"] == exp_empty, name
        assert snap.outputs["sbuffer_req0"]["valid"] == 0, name
        assert snap.outputs["sbuffer_req1"]["valid"] == 0, name
        assert snap.outputs["uncache_req"]["valid"] == 0
        assert snap.outputs["dcache"]["req_valid"] == 0
        await env.update_inputs(1, **RDATA_IDLE)
        assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 0, name

        # Non-empty dataQueue pre-state: one active store held with ready=0.
        await env.reset()
        env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=0)
        await env.drive_and_step(env.inputs.updated(**rdata_lane0(**A)), 1)
        assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
        await env.update_inputs(1, **RDATA_IDLE)
        held = env.last_snapshot
        assert held.outputs["sbuffer_req0"]["valid"] == 1
        await env.drive_and_step(env.inputs.updated(**fields), 1)
        nonempty = env.last_snapshot
        assert nonempty.outputs["counts"]["rdata_move_cnt"] == 0, f"{name} nonempty"
        assert nonempty.outputs["sbuffer_req0"]["valid"] == 1
        assert_fields(
            nonempty.outputs["sbuffer_req0"], lane0_payload(**A), f"{name} held A"
        )
        assert nonempty.outputs["sbuffer_req1"]["valid"] == 0
        await env.update_inputs(1, **RDATA_IDLE)
        assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 0
        env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
        await env.step(1)
        assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 1
        await env.step(1)
        assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0

    # Subsequent active item advances the prefix then produces P=1 and one request.
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    await env.drive_and_step(
        env.inputs.updated(**rdata_lane0(committed=1, vec_inactive=1)), 1
    )
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    await env.drive_and_step(env.inputs.updated(**rdata_lane0(**A)), 1)
    active = env.last_snapshot
    assert active.outputs["counts"]["rdata_move_cnt"] == 1
    assert active.outputs["sbuffer_req0"]["valid"] == 0
    await env.update_inputs(1, **RDATA_IDLE)
    fire = env.last_snapshot
    assert fire.outputs["sbuffer_req0"]["valid"] == 1
    assert_fields(fire.outputs["sbuffer_req0"], lane0_payload(**A), "prefix active")
    await env.step(1)
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("candidate behavior: lane1 inactive prefix B depends on C or pipelineConnectFireNum[0]")


@pytest.mark.scenario("S-VECINACTIVE-PREFIX")
async def test_template_vecinactive_prefix(env):
    """S-VECINACTIVE-PREFIX (R-VECINACTIVE): vecInactive blocks Sbuffer and counts prefix.

    Legal stimulus: drive committed=1, vecInactive=1 lane0-only, lane1-only and
    both-lanes inactive items, alternating with active cacheable items before
    and after; cover dataQueue empty/non-empty and committed=0/1; observe
    Sbuffer request, io_toUncacheBuffer_req_valid, io_toDCache_req_valid,
    io_sbufferCtrl_req_flush, io_rdataPtrMoveCnt and io_sqDeqCnt.

    Independent expected: vecInactive prevents toSbufferValid_0 / normal lane1
    from producing any Sbuffer request; without a special-path trigger and with
    dataQueue empty, C/B prefix counts per R-RDATAMOVE (lane0-only=1, both=2,
    lane1-only=0); deq-side vecInactive makes usesCredit=0 and allows deqMask
    to be set by the vecInactive condition; overlap with non-cacheable/CBO
    entry conditions is a separate gap.

    Completion obligation: compare io_rdataPtrMoveCnt and io_sqDeqCnt every
    posedge; verify no Sbuffer request, single/dual/lane1-only counts and no
    duplicate; record the vecInactive overlap legal-domain gap.
    """
    A = dict(vaddr=0x1400, paddr_high=0x14, byte_mask=0xFFFF,
             data=DATA_PATTERN ^ 0x44444444444444444444444444444444)
    B = dict(vaddr=0x2404, paddr_high=0x24, byte_mask=0x00FF,
             data=DATA_PATTERN ^ 0x88888888888888888888888888888888)
    # Active cacheable item before and after an inactive prefix.
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    await env.drive_and_step(env.inputs.updated(**rdata_lane0(**A)), 1)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    fire = env.last_snapshot
    assert fire.outputs["sbuffer_req0"]["valid"] == 1
    assert_fields(fire.outputs["sbuffer_req0"], lane0_payload(**A), "vecinactive A")
    await env.step(1)
    await env.drive_and_step(
        env.inputs.updated(**rdata_lane0(committed=1, vec_inactive=1)), 1
    )
    snap = env.last_snapshot
    assert snap.outputs["counts"]["rdata_move_cnt"] == 1
    assert snap.outputs["sbuffer_req0"]["valid"] == 0
    assert snap.outputs["sbuffer_req1"]["valid"] == 0
    assert snap.outputs["uncache_req"]["valid"] == 0
    assert snap.outputs["dcache"]["req_valid"] == 0
    assert snap.outputs["sbuffer_ctrl"]["flush"] == 0
    await env.update_inputs(1, **RDATA_IDLE)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 0
    await env.drive_and_step(env.inputs.updated(**rdata_lane0(**B)), 1)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    fireB = env.last_snapshot
    assert fireB.outputs["sbuffer_req0"]["valid"] == 1
    assert_fields(fireB.outputs["sbuffer_req0"], lane0_payload(**B), "vecinactive B")
    await env.step(1)

    # Both-lanes inactive, empty dataQueue -> C+B=2, no request.
    await env.reset()
    fields = {**rdata_lane0(committed=1, vec_inactive=1),
              **rdata_lane1(committed=1, vec_inactive=1)}
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    snap = env.last_snapshot
    assert snap.outputs["counts"]["rdata_move_cnt"] == 2
    assert_no_requests(snap, "vecinactive both empty")
    await env.update_inputs(1, **RDATA_IDLE)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 0

    # Lane1-only inactive without C/P -> count 0, no request.
    await env.reset()
    fields = {**rdata_lane0(committed=0),
              **rdata_lane1(committed=1, vec_inactive=1)}
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    snap = env.last_snapshot
    assert snap.outputs["counts"]["rdata_move_cnt"] == 0
    assert_no_requests(snap, "vecinactive lane1-only")
    await env.update_inputs(1, **RDATA_IDLE)

    # committed=0 blocks the C prefix even with vecInactive=1.
    await env.reset()
    await env.drive_and_step(
        env.inputs.updated(**rdata_lane0(committed=0, vec_inactive=1)), 1
    )
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 0
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0
    await env.update_inputs(1, **RDATA_IDLE)

    # Inactive prefix in a non-empty dataQueue counts 0 and creates no request.
    await env.reset()
    env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=0)
    await env.drive_and_step(env.inputs.updated(**rdata_lane0(**A)), 1)
    await env.update_inputs(1, **RDATA_IDLE)
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 1
    fields = {**rdata_lane0(committed=1, vec_inactive=1),
              **rdata_lane1(committed=1, vec_inactive=1)}
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    nonempty = env.last_snapshot
    assert nonempty.outputs["counts"]["rdata_move_cnt"] == 0
    assert nonempty.outputs["sbuffer_req0"]["valid"] == 1
    assert_fields(
        nonempty.outputs["sbuffer_req0"], lane0_payload(**A), "vecinactive held A"
    )
    assert nonempty.outputs["sbuffer_req1"]["valid"] == 0
    assert nonempty.outputs["uncache_req"]["valid"] == 0
    await env.update_inputs(1, **RDATA_IDLE)
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    await env.step(1)
    await env.step(1)

    # deq-side vecInactive: usesCredit=0, deqMask follows handleFinish|vecInactive.
    await env.reset()
    env.set_controls(
        deq_ptr0_first_flag=0, deq_ptr0_second_flag=0, deq_ptr0_value=0x10,
        deq_ptr1_first_flag=0, deq_ptr1_second_flag=0, deq_ptr1_value=0x20,
    )
    deq0 = DeqTransaction(
        lane0=DeqLane(committed=1, vec_inactive=1, memory_type=0)
    )
    s0 = await env.apply_deq(deq0)
    assert s0.outputs["counts"]["sq_deq_cnt"] == 1
    assert s0.outputs["counts"]["rdata_move_cnt"] == 0
    assert s0.outputs["ptr_ext"]["deq_next0_value"] == 0x11
    assert s0.outputs["ptr_ext"]["deq_next0_first_flag"] == 0
    assert s0.outputs["ptr_ext"]["deq_next0_second_flag"] == 0
    s1 = await env.apply_deq(deq0)  # still counts: no credit was consumed/required
    assert s1.outputs["counts"]["sq_deq_cnt"] == 1
    both = DeqTransaction(
        lane0=DeqLane(committed=1, vec_inactive=1, memory_type=0),
        lane1=DeqLane(committed=1, vec_inactive=1, memory_type=0),
    )
    s2 = await env.apply_deq(both)
    assert s2.outputs["counts"]["sq_deq_cnt"] == 2
    assert s2.outputs["counts"]["rdata_move_cnt"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("candidate gap retained: vecInactive overlap with Uncache/CBO entries is open")


@pytest.mark.scenario("S-UNCACHE-ENTRY-GATE")
async def test_template_uncache_entry_gate(env):
    """S-UNCACHE-ENTRY-GATE (R-UNCACHE): entry gate conditions for Uncache/MMIO.

    Legal stimulus: individually break or satisfy the Uncache entry conditions
    while uncacheState==0: memoryType_0[1:0]!=00, isCbo_0=0,
    dataValid_0&addrValid_0, ~hasException_0, committed_0; additionally set
    vecInactive_0=1 to observe candidate un-gated behavior; UncacheBuffer
    req_ready=1.

    Independent expected: only when all above entry conditions (except
    vecInactive) hold and uncacheState==0 does the next cycle enter state1 and
    assert io_toUncacheBuffer_req_valid=1; any failed condition does not enter
    state1 or produce a request.  With vecInactive_0=1 candidate RTL may still
    enter state1, but that overlap legal domain is unconfirmed and diagnostic
    only.

    Completion obligation: check req_valid and subsequent state-visible effects
    at the posedge after entry sampling for every gating failure and the
    vecInactive candidate; record no ghost request and retain the vecInactive
    domain gap.
    """
    vaddr, ph, mask, data = 0x2004, 0x34, 0x0F0F, DATA_PATTERN
    rob = dict(head_rob_flag=1, head_rob_value=0x5A, head_rob_is_former=0)
    ptr = dict(rdata_ptr0_first_flag=1, rdata_ptr0_second_flag=0,
               rdata_ptr0_value=0x12)
    expected = uncache_payload(
        vaddr, ph, mask, data, 0b001, rob_flag=1, rob_value=0x5A,
        rob_former=0, id_value=0x12,
    )

    # Individual Uncache entry-condition failures: no state1 entry, no request.
    failures = {
        "dataValid=0": dict(data_valid=0),
        "addrValid=0": dict(addr_valid=0),
        "hasException=1": dict(has_exception=1),
        "committed=0": dict(committed=0),
    }
    for name, override in failures.items():
        await env.reset()
        env.set_controls(uncache_req_ready=0, **rob, **ptr)
        fields = rdata_lane0(
            vaddr=vaddr, paddr_high=ph, byte_mask=mask, data=data,
            memory_type=0b001, **override,
        )
        await env.drive_and_step(env.inputs.updated(**fields), 1)
        snap = env.last_snapshot
        assert snap.outputs["uncache_req"]["valid"] == 0, name
        assert snap.outputs["mmio_busy"]["mmio_busy"] == 0, name
        assert snap.outputs["sbuffer_req0"]["valid"] == 0, name
        assert snap.outputs["counts"]["rdata_move_cnt"] == 0, name
        await env.update_inputs(1, **RDATA_IDLE)
        nxt = env.last_snapshot
        assert nxt.outputs["uncache_req"]["valid"] == 0, f"{name} next"
        assert nxt.outputs["mmio_busy"]["mmio_busy"] == 0, f"{name} next"
        assert nxt.outputs["sbuffer_req0"]["valid"] == 0, f"{name} next"
        assert nxt.outputs["sbuffer_req1"]["valid"] == 0, f"{name} next"

    # memoryType=00 breaks Uncache but is a cacheable Sbuffer path; no uncache req.
    await env.reset()
    env.set_controls(uncache_req_ready=0, sbuffer_req0_ready=1,
                     sbuffer_req1_ready=1, **rob, **ptr)
    fields = rdata_lane0(
        vaddr=vaddr, paddr_high=ph, byte_mask=mask, data=data, memory_type=0,
        data_valid=0, addr_valid=1, has_exception=1,
    )
    # Keep cacheable committed gate candidate with dataValid/addrValid/hasException
    # ignored by Sbuffer path; here only assert no Uncache entry/request.
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    await env.update_inputs(1, **RDATA_IDLE)
    nxt = env.last_snapshot
    assert nxt.outputs["uncache_req"]["valid"] == 0
    assert nxt.outputs["mmio_busy"]["mmio_busy"] == 0
    await env.step(1)
    assert env.last_snapshot.outputs["uncache_req"]["valid"] == 0

    # isCbo=1 breaks Uncache (~isCbo) but satisfies CBO entry; no uncache state1.
    await env.reset()
    env.set_controls(uncache_req_ready=0, sbuffer_resp_empty=0, **rob, **ptr)
    fields = rdata_lane0(
        vaddr=vaddr, paddr_high=ph, byte_mask=mask, data=data,
        memory_type=0b001, is_cbo=1, cbo_type=0,
    )
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    assert env.last_snapshot.outputs["uncache_req"]["valid"] == 0
    await env.update_inputs(1, **RDATA_IDLE)
    nxt = env.last_snapshot
    assert nxt.outputs["uncache_req"]["valid"] == 0
    assert nxt.outputs["mmio_busy"]["mmio_busy"] == 0
    assert nxt.outputs["sbuffer_req0"]["valid"] == 0
    assert nxt.outputs["sbuffer_ctrl"]["flush"] == 1, "CBO path entered state2"
    await env.reset()  # cancel the non-zero CBO diagnostic obligation

    # vecInactive=1 candidate: entry condition does not gate vecInactive in RTL.
    await env.reset()
    env.set_controls(uncache_req_ready=0, **rob, **ptr)
    fields = rdata_lane0(
        vaddr=vaddr, paddr_high=ph, byte_mask=mask, data=data,
        memory_type=0b001, vec_inactive=1,
    )
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    assert env.last_snapshot.outputs["mmio_busy"]["mmio_busy"] == 0
    await env.step(1)
    entered = env.last_snapshot
    assert entered.outputs["uncache_req"]["valid"] == 1, "candidate vecInactive ungated"
    assert entered.outputs["mmio_busy"]["mmio_busy"] == 1
    assert_fields(entered.outputs["uncache_req"], expected, "vecInactive candidate req")
    env.set_controls(uncache_req_ready=1)
    await env.step(1)
    assert env.last_snapshot.outputs["uncache_req"]["valid"] == 1
    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
    await env.step(1)
    done = env.last_snapshot
    # Candidate overlap domain: idResp A=1 plus vecInactive C=1 -> 2 moves;
    # this overlap is unconfirmed diagnostic and not a confirmed expected rule.
    assert done.outputs["counts"]["rdata_move_cnt"] == 2
    assert done.outputs["mmio_busy"]["mmio_busy"] == 1
    env.set_controls(uncache_id_resp_valid=0)
    await env.update_inputs(1, **RDATA_IDLE)
    after = env.last_snapshot
    assert after.outputs["mmio_busy"]["mmio_busy"] == 0
    assert after.outputs["uncache_req"]["valid"] == 0

    # Positive control: all entry conditions satisfied -> state1 req_valid next.
    await env.reset()
    env.set_controls(uncache_req_ready=0, **rob, **ptr)
    fields = rdata_lane0(
        vaddr=vaddr, paddr_high=ph, byte_mask=mask, data=data,
        memory_type=0b001,
    )
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    assert env.last_snapshot.outputs["uncache_req"]["valid"] == 0
    await env.step(1)
    req = env.last_snapshot.outputs["uncache_req"]
    assert req["valid"] == 1
    assert env.last_snapshot.outputs["mmio_busy"]["mmio_busy"] == 1
    assert_fields(req, expected, "positive uncache req")
    env.set_controls(uncache_req_ready=1)
    await env.step(1)
    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
    await env.step(1)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    env.set_controls(uncache_id_resp_valid=0)
    await env.update_inputs(1, **RDATA_IDLE)
    assert env.last_snapshot.outputs["mmio_busy"]["mmio_busy"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("candidate gap retained: vecInactive=1 still enters Uncache state1 in RTL")


@pytest.mark.scenario("S-NC-WAIT-AND-STRAY-IDRESP")
async def test_template_nc_wait_and_stray_idresp(env):
    """S-NC-WAIT-AND-STRAY-IDRESP (R-NC): state2 wait and stray idResp safety.

    Legal stimulus: after the NC request is accepted in state1 hold
    io_toUncacheBuffer_idResp_valid=0 for several cycles; also inject
    io_toUncacheBuffer_idResp_valid=1 (is2lq=0/1) in state0/state1/state3/state4,
    and keep idResp_valid=1 in state2 across multiple cycles to observe the
    behavior after exit.

    Independent expected: with no idResp in state2 the FSM stays in state2:
    mmioBusy=1, req_valid=0, io_rdataPtrMoveCnt does not increase while
    waiting and there is no writeBack; idResp_valid in non-state2 states
    changes neither state nor count; after state2 receives is2lq=0 it returns
    to state0 on the next cycle and any later extra idResp has no side effect.

    Completion obligation: check every posedge that state2 wait outputs/counts
    stay stable and non-state2 idResp has no state/count/request side effect;
    cover the no-response wait and stray pulse cases.
    """
    from transactions import UncacheRequestTxn

    await env.reset()
    env.set_controls(
        uncache_req_ready=0,
        head_rob_flag=0, head_rob_value=0x11, head_rob_is_former=0,
        rdata_ptr0_first_flag=0, rdata_ptr0_second_flag=0,
        rdata_ptr0_value=0x12,
    )
    # Stray idResp in state0 has no side effect.
    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
    await env.step(1)
    s0 = env.last_snapshot
    assert s0.outputs["uncache_req"]["valid"] == 0
    assert s0.outputs["mmio_busy"]["mmio_busy"] == 0
    assert s0.outputs["counts"]["rdata_move_cnt"] == 0
    assert s0.outputs["writeback"]["valid"] == 0
    env.set_controls(uncache_id_resp_valid=0)

    txn = UncacheRequestTxn(
        vaddr=0x2004, paddr_high=0x34, byte_mask=0xFFFF, data=DATA_PATTERN,
        memory_type=0b001,
    )
    handle = await env.offer(txn)
    assert env.last_snapshot.outputs["mmio_busy"]["mmio_busy"] == 0
    # Stray idResp in state1 does not change state or count.
    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
    await env.step(1)
    s1 = env.last_snapshot
    assert s1.outputs["uncache_req"]["valid"] == 1
    assert s1.outputs["mmio_busy"]["mmio_busy"] == 1
    assert s1.outputs["counts"]["rdata_move_cnt"] == 0
    assert s1.outputs["writeback"]["valid"] == 0
    assert not handle.accepted
    env.set_controls(uncache_id_resp_valid=0)

    env.set_controls(uncache_req_ready=1)
    await env.step(1)
    assert env.last_snapshot.outputs["uncache_req"]["valid"] == 1
    assert handle.accepted and not handle.completed

    # State2 wait with no idResp stays in state2, no count, no writeBack.
    for cycle in range(3):
        await env.step(1)
        wait = env.last_snapshot
        assert wait.outputs["mmio_busy"]["mmio_busy"] == 1, f"wait {cycle}"
        assert wait.outputs["uncache_req"]["valid"] == 0, f"wait {cycle}"
        assert wait.outputs["counts"]["rdata_move_cnt"] == 0, f"wait {cycle}"
        assert wait.outputs["writeback"]["valid"] == 0, f"wait {cycle}"
        assert wait.outputs["exception_info"]["valid"] == 0, f"wait {cycle}"

    # is2lq=1 does not complete; is2lq=0 completes and adds one move.
    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=1)
    await env.step(1)
    wait2 = env.last_snapshot
    assert wait2.outputs["mmio_busy"]["mmio_busy"] == 1
    assert wait2.outputs["counts"]["rdata_move_cnt"] == 0
    assert not handle.completed
    env.set_controls(uncache_id_resp_is2lq=0)
    await env.step(1)
    done = env.last_snapshot
    assert done.outputs["counts"]["rdata_move_cnt"] == 1
    assert done.outputs["mmio_busy"]["mmio_busy"] == 1
    assert done.outputs["writeback"]["valid"] == 0
    assert handle.completed
    # Extra held idResp after exit has no side effect.
    for cycle in range(2):
        await env.step(1)
        after = env.last_snapshot
        assert after.outputs["mmio_busy"]["mmio_busy"] == 0, f"stray after {cycle}"
        assert after.outputs["uncache_req"]["valid"] == 0
        assert after.outputs["counts"]["rdata_move_cnt"] == 0
        assert after.outputs["writeback"]["valid"] == 0
    env.set_controls(uncache_id_resp_valid=0)
    await env.step(1)

    # Stray idResp in state3 and state4 has no state/count/request effect.
    mmio = UncacheRequestTxn(
        vaddr=0x3008, paddr_high=0x56, byte_mask=0x00FF, data=DATA_PATTERN,
        memory_type=0b010,
    )
    env.set_controls(uncache_req_ready=1, writeback_ready=0)
    h2 = await env.offer(mmio)
    await env.step(1)
    assert env.last_snapshot.outputs["uncache_req"]["valid"] == 1
    assert h2.accepted
    # state3: hold resp_valid=0, inject idResp_valid=1.
    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
    await env.step(1)
    s3 = env.last_snapshot
    assert s3.outputs["mmio_busy"]["mmio_busy"] == 1
    assert s3.outputs["uncache_req"]["valid"] == 0
    assert s3.outputs["counts"]["rdata_move_cnt"] == 0
    assert s3.outputs["writeback"]["valid"] == 0
    assert not h2.completed
    env.set_controls(uncache_id_resp_valid=0, uncache_resp_valid=1)
    await env.step(1)
    env.set_controls(uncache_resp_valid=0)
    # state4: writeBack valid but ready=0; inject idResp has no effect.
    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
    await env.step(1)
    s4 = env.last_snapshot
    assert s4.outputs["writeback"]["valid"] == 1
    assert s4.outputs["exception_info"]["valid"] == 1
    assert s4.outputs["mmio_busy"]["mmio_busy"] == 1
    assert s4.outputs["counts"]["rdata_move_cnt"] == 0
    assert not h2.completed
    env.set_controls(uncache_id_resp_valid=0, writeback_ready=1)
    await env.step(1)
    fire = env.last_snapshot
    assert fire.outputs["writeback"]["valid"] == 1
    assert fire.outputs["mmio_busy"]["mmio_busy"] == 1
    assert fire.outputs["counts"]["rdata_move_cnt"] == 1
    assert h2.completed
    await env.step(1)
    assert env.last_snapshot.outputs["mmio_busy"]["mmio_busy"] == 0
    assert env.last_snapshot.outputs["writeback"]["valid"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0


@pytest.mark.scenario("S-EXC-CAPTURE-MAP")
async def test_template_exc_capture_map(env):
    """S-EXC-CAPTURE-MAP (R-EXC): CBO state4 corrupt/denied capture mapping.

    Legal stimulus: reach cboState=4 through the CBO non-zero flow; DCache
    returns io_toDCache_resp_valid=1 with corrupt=1/denied=1, corrupt-only,
    denied-only and both 0 while uncacheState!=3; writeback consumer sets
    io_writeBack_ready=1; observe state5 on the next cycle and one cycle after
    leaving; also apply reset=1 to clear exception bits and use distinguishable
    rdata lane0 vaddr/isHyper and VSQ headRobIdx values.

    Independent expected: hasHardwareError/hasAccessFault are captured at the
    posedge only when cboState==4 and uncacheState!=3 according to
    resp_valid&corrupt/denied; on the next cycle state5 outputs
    io_writeBack_bits_exceptionVec_19/7 and
    io_exceptionInfo_bits_exceptionVec_19/7; exceptionInfo_valid=writeBack_valid,
    robIdx=VSQ headRobIdx, vaddr={14h0000,rdata0_vaddr[49:0]},
    isHyper=rdataDataEntries_0_isHyper; bits clear after leaving state5 or
    reset; the Uncache path has no denied/corrupt input.

    Completion obligation: at the state5 valid cycle check exceptionVec_19/7
    and all exceptionInfo fields over all four corrupt/denied combinations,
    leaving-state5 clear and reset clear; verify vaddr high 14 bits are zero
    and isHyper passthrough; record the Uncache no-error-port out-of-domain.
    """
    from transactions import CboRequestTxn

    vaddr, ph = 0x4004, 0x78
    rob = dict(head_rob_flag=1, head_rob_value=0x5A, head_rob_is_former=1)
    for corrupt, denied in ((1, 1), (1, 0), (0, 1), (0, 0)):
        await env.reset()
        env.set_controls(
            dcache_req_ready=1, sbuffer_resp_empty=1, writeback_ready=1, **rob
        )
        txn = CboRequestTxn(
            vaddr=vaddr, paddr_high=ph, byte_mask=0xFFFF, data=DATA_PATTERN,
            cbo_type=0, memory_type=0, is_hyper=1,
        )
        handle = await env.offer(txn)
        await env.step(1)  # flush
        await env.step(1)  # dcache req accepted
        env.set_controls(
            dcache_resp_valid=1, dcache_resp_corrupt=corrupt,
            dcache_resp_denied=denied,
        )
        await env.step(1)  # state4 resp capture -> state5
        env.set_controls(dcache_resp_valid=0)
        await env.step(1)  # state5 valid + writeBack fire
        wb = env.last_snapshot
        assert wb.outputs["writeback"]["valid"] == 1
        assert wb.outputs["exception_info"]["valid"] == 1
        exp_wb = {
            "valid": 1, "rob_idx_flag": 1, "rob_idx_value": 0x5A,
            "rob_idx_is_former": 1, "exc_19": corrupt, "exc_7": denied,
            "debug_is_mmio": 0, "debug_is_ncio": 0,
        }
        exp_exc = {
            "valid": 1, "rob_idx_flag": 1, "rob_idx_value": 0x5A,
            "rob_idx_is_former": 1, "exc_19": corrupt, "exc_7": denied,
            "vaddr": vaddr, "is_hyper": 1,
        }
        assert_fields(
            wb.outputs["writeback"], exp_wb, f"exc-map wb c={corrupt} d={denied}"
        )
        assert_fields(
            wb.outputs["exception_info"], exp_exc,
            f"exc-map exc c={corrupt} d={denied}",
        )
        assert (wb.outputs["exception_info"]["vaddr"] >> 50) == 0, "vaddr high 14 zero"
        assert wb.outputs["counts"]["rdata_move_cnt"] == 1
        assert handle.completed
        await env.step(1)
        after = env.last_snapshot
        assert after.outputs["writeback"]["valid"] == 0
        assert after.outputs["exception_info"]["valid"] == 0
        assert after.outputs["writeback"]["exc_19"] == 0
        assert after.outputs["writeback"]["exc_7"] == 0
        assert after.outputs["exception_info"]["exc_19"] == 0
        assert after.outputs["exception_info"]["exc_7"] == 0

    # Reset clears captured exception bits while cboState=5 writeBack is held.
    await env.reset()
    env.set_controls(
        dcache_req_ready=1, sbuffer_resp_empty=1, writeback_ready=0, **rob
    )
    txn = CboRequestTxn(
        vaddr=vaddr, paddr_high=ph, byte_mask=0xFFFF, data=DATA_PATTERN,
        cbo_type=0, memory_type=0, is_hyper=1,
    )
    handle = await env.offer(txn)
    await env.step(1)
    await env.step(1)
    env.set_controls(
        dcache_resp_valid=1, dcache_resp_corrupt=1, dcache_resp_denied=1
    )
    await env.step(1)
    env.set_controls(dcache_resp_valid=0)
    await env.step(1)
    held = env.last_snapshot
    assert held.outputs["writeback"]["valid"] == 1
    assert held.outputs["writeback"]["exc_19"] == 1
    assert held.outputs["writeback"]["exc_7"] == 1
    await env.reset()
    cleared = env.last_snapshot
    assert cleared.outputs["writeback"]["valid"] == 0
    assert cleared.outputs["exception_info"]["valid"] == 0
    assert cleared.outputs["writeback"]["exc_19"] == 0
    assert cleared.outputs["writeback"]["exc_7"] == 0
    assert cleared.outputs["exception_info"]["exc_19"] == 0
    assert cleared.outputs["exception_info"]["exc_7"] == 0
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("out-of-domain: Uncache path has no denied/corrupt input port (OBS-16)")


@pytest.mark.scenario("S-EXC-STATE3-CLEAR")
async def test_template_exc_state3_clear(env):
    """S-EXC-STATE3-CLEAR (R-EXC): uncacheState3 clears exception bits candidate.

    Legal stimulus: first capture corrupt/denied from CBO state4 so
    hasHardwareError/hasAccessFault=1; then while uncacheState=3 (MMIO waiting
    for resp) hold or concurrently drive CBO state4 resp_valid=1; observe the
    next cycle and state5 writeback exceptionVec_19/7 and
    exceptionInfo_bits_exceptionVec_19/7; include an uncacheState!=3 control.

    Independent expected: candidate RTL gates the next value of
    hasHardwareError/hasAccessFault by ~(uncacheState==3): when uncacheState==3
    the bits clear unconditionally even if cboState==4 resp_valid=1 on the same
    cycle; whether this clear priority is expected is unconfirmed and recorded
    as a gap.

    Completion obligation: at the concurrent cycle and next cycle check the
    exception bits and exceptionInfo outputs and compare against the
    uncacheState!=3 control; record the state3 clear-priority actual result and
    contract gap without marking it confirmed.
    """
    from transactions import CboRequestTxn, UncacheRequestTxn

    await env.reset()
    env.set_controls(
        uncache_req_ready=0, sbuffer_resp_empty=1, writeback_ready=0,
        dcache_req_ready=1,
        head_rob_flag=1, head_rob_value=0x5A, head_rob_is_former=0,
        rdata_ptr0_first_flag=0, rdata_ptr0_second_flag=0,
        rdata_ptr0_value=0x12,
    )
    mmio = UncacheRequestTxn(
        vaddr=0x3008, paddr_high=0x56, byte_mask=0x00FF, data=DATA_PATTERN,
        memory_type=0b010,
    )
    h_mmio = await env.offer(mmio)
    env.set_controls(uncache_req_ready=1)
    await env.step(1)  # state1 handshake -> uncacheState=3 (MMIO)
    assert h_mmio.accepted
    assert env.last_snapshot.outputs["mmio_busy"]["mmio_busy"] == 1

    # With uncacheState=3, start CBO non-zero flow directly on lane0.
    cbo_fields = rdata_lane0(
        vaddr=0x4004, paddr_high=0x78, byte_mask=0xFFFF, data=DATA_PATTERN,
        memory_type=0, is_cbo=1, cbo_type=0,
    )
    await env.drive_and_step(env.inputs.updated(**cbo_fields), 1)
    assert env.last_snapshot.outputs["mmio_busy"]["mmio_busy"] == 1
    assert env.last_snapshot.outputs["sbuffer_ctrl"]["flush"] == 0
    await env.step(1)  # state2 flush
    assert env.last_snapshot.outputs["sbuffer_ctrl"]["flush"] == 1
    await env.step(1)  # state3 dcache req accepted
    assert env.last_snapshot.outputs["dcache"]["req_valid"] == 1
    env.set_controls(
        dcache_resp_valid=1, dcache_resp_corrupt=1, dcache_resp_denied=1
    )
    await env.step(1)  # concurrent cboState=4 resp while uncacheState=3
    assert env.last_snapshot.outputs["dcache"]["resp_ready"] == 1
    env.set_controls(dcache_resp_valid=0)
    await env.step(1)  # state5 next cycle
    conc = env.last_snapshot
    assert conc.outputs["writeback"]["valid"] == 1
    assert conc.outputs["exception_info"]["valid"] == 1
    assert conc.outputs["mmio_busy"]["mmio_busy"] == 1
    conc_19 = conc.outputs["writeback"]["exc_19"]
    conc_7 = conc.outputs["writeback"]["exc_7"]
    assert (conc_19, conc_7) == (0, 0), "candidate ~(uncacheState==3) clear priority"
    assert conc.outputs["exception_info"]["exc_19"] == 0
    assert conc.outputs["exception_info"]["exc_7"] == 0

    # Settle both obligations: uncache state3 resp and writeBack fire.
    env.set_controls(uncache_resp_valid=1, writeback_ready=1)
    await env.step(1)  # state3->4 and cbo5 fire
    e8 = env.last_snapshot
    assert e8.outputs["writeback"]["valid"] == 1
    assert e8.outputs["counts"]["rdata_move_cnt"] == 1
    env.set_controls(uncache_resp_valid=0)
    await env.step(1)  # uncache4 writeBack fire
    e9 = env.last_snapshot
    assert e9.outputs["writeback"]["valid"] == 1
    assert e9.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    after = env.last_snapshot
    assert after.outputs["mmio_busy"]["mmio_busy"] == 0
    assert after.outputs["writeback"]["valid"] == 0

    # Control with uncacheState!=3 captures corrupt/denied.
    await env.reset()
    env.set_controls(
        dcache_req_ready=1, sbuffer_resp_empty=1, writeback_ready=0,
        head_rob_flag=1, head_rob_value=0x5A, head_rob_is_former=0,
    )
    txn = CboRequestTxn(
        vaddr=0x4004, paddr_high=0x78, byte_mask=0xFFFF, data=DATA_PATTERN,
        cbo_type=0, memory_type=0,
    )
    h_cbo = await env.offer(txn)
    await env.step(1)
    await env.step(1)
    env.set_controls(
        dcache_resp_valid=1, dcache_resp_corrupt=1, dcache_resp_denied=1
    )
    await env.step(1)
    env.set_controls(dcache_resp_valid=0)
    await env.step(1)
    ctl = env.last_snapshot
    assert ctl.outputs["writeback"]["valid"] == 1
    ctl_19 = ctl.outputs["writeback"]["exc_19"]
    ctl_7 = ctl.outputs["writeback"]["exc_7"]
    assert (ctl_19, ctl_7) == (1, 1), "uncacheState!=3 control captures"
    assert (conc_19, conc_7) != (ctl_19, ctl_7)
    env.set_controls(writeback_ready=1)
    await env.step(1)
    assert h_cbo.completed
    await env.step(1)
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print(
        "candidate gap retained: uncacheState=3 clear priority observed",
        (conc_19, conc_7), "vs control", (ctl_19, ctl_7),
        "is inferred/open and not confirmed",
    )


@pytest.mark.scenario("S-IDLE-PATH-GATES")
async def test_template_idle_path_gates(env):
    """S-IDLE-PATH-GATES (R-IDLE): per-path enable gates and no ghost effects.

    Legal stimulus: per path construct inputs failing enable: committed=0,
    vecInactive=1, hasException=1, dataValid/addrValid not both set,
    memoryType[1:0] classes 00/01/10/11, isCbo combinations, cross16Byte with
    missing entries, Sbuffer queue full/empty; also drive matching legal items
    as positive controls; observe all request valids, flush, writeBack_valid,
    mmioBusy, sqDeqCnt, rdataPtrMoveCnt and fromUnalignQueue_ready.

    Independent expected: each path is gated by its independent enable table:
    Sbuffer lane0 needs memoryType_0[1:0]=00, ~cboStall_0, committed_0,
    ~vecInactive_0 and both cross16 entries; lane1 needs lane1/lane0 cacheable,
    ~isCbo, ~cboStall, ~unalignStall_1, committed/vecInactive and
    toSbufferValid_0; Uncache/CBO follow their entry conditions and do not look
    at vecInactive; deqMask ignores dataValid/addrValid/hasException; on enable
    failure there is no corresponding request or ghost credit/pointer advance;
    hasException not blocking Sbuffer/deq and vecInactive not blocking
    Uncache/CBO are candidate boundaries for diagnosis only.

    Completion obligation: compare all top-level outputs every posedge against
    the independent enable table, covering per-path failure and positive
    controls; verify no ghost request/credit/pointer; record the
    hasException/vecInactive legal-domain gap.
    """
    from transactions import (
        CboRequestTxn,
        DeqLane,
        DeqTransaction,
        UncacheRequestTxn,
    )

    def quiet(snap, context, moves=0):
        assert snap.outputs["sbuffer_req0"]["valid"] == 0, f"{context} req0"
        assert snap.outputs["sbuffer_req1"]["valid"] == 0, f"{context} req1"
        assert snap.outputs["uncache_req"]["valid"] == 0, f"{context} uncache"
        assert snap.outputs["dcache"]["req_valid"] == 0, f"{context} dcache"
        assert snap.outputs["writeback"]["valid"] == 0, f"{context} wb"
        assert snap.outputs["exception_info"]["valid"] == 0, f"{context} exc"
        assert snap.outputs["sbuffer_ctrl"]["flush"] == 0, f"{context} flush"
        assert snap.outputs["mmio_busy"]["mmio_busy"] == 0, f"{context} busy"
        assert snap.outputs["counts"]["rdata_move_cnt"] == moves, f"{context} move"
        assert snap.outputs["counts"]["sq_deq_cnt"] == 0, f"{context} sqdeq"
        assert snap.outputs["unalign_queue"]["ready"] == 0, f"{context} uqready"

    base = dict(vaddr=0x1004, paddr_high=0x12, byte_mask=0xFFFF, data=DATA_PATTERN)
    failure_cases = [
        ("committed=0", dict(committed=0), 0),
        ("vecInactive=1", dict(vec_inactive=1), 1),
        ("cboStall", dict(is_cbo=1, cbo_type=0, data_valid=0), 0),
        ("dataValid=0 noncache", dict(memory_type=0b001, data_valid=0), 0),
        ("addrValid=0 noncache", dict(memory_type=0b001, addr_valid=0), 0),
        ("hasException=1 noncache", dict(memory_type=0b001, has_exception=1), 0),
        ("isCbo+hasException", dict(is_cbo=1, has_exception=1), 0),
    ]
    for name, override, moves in failure_cases:
        await env.reset()
        env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
        fields = rdata_lane0(**{**base, **override})
        await env.drive_and_step(env.inputs.updated(**fields), 1)
        quiet(env.last_snapshot, f"gate-fail {name} E1", moves)
        await env.update_inputs(1, **RDATA_IDLE)
        quiet(env.last_snapshot, f"gate-fail {name} E2", 0)

    # memoryType=000 positive Sbuffer control.
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    await env.drive_and_step(env.inputs.updated(**rdata_lane0(**base)), 1)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    req0 = env.last_snapshot.outputs["sbuffer_req0"]
    assert req0["valid"] == 1
    assert_fields(req0, lane0_payload(**base), "gate positive cacheable")
    await env.step(1)

    # memoryType=001 (isNC=1) positive Uncache control.
    await env.reset()
    env.set_controls(
        uncache_req_ready=1, head_rob_flag=1, head_rob_value=0x5A,
        head_rob_is_former=0, rdata_ptr0_first_flag=0,
        rdata_ptr0_second_flag=1, rdata_ptr0_value=0x2A,
    )
    txn = UncacheRequestTxn(
        vaddr=0x2004, paddr_high=0x34, byte_mask=0x0F0F, data=DATA_PATTERN,
        memory_type=0b001,
    )
    h = await env.offer(txn)
    await env.step(1)
    req = env.last_snapshot.outputs["uncache_req"]
    assert req["valid"] == 1 and h.accepted
    exp = uncache_payload(
        0x2004, 0x34, 0x0F0F, DATA_PATTERN, 0b001, rob_flag=1,
        rob_value=0x5A, rob_former=0, id_value=0x2A,
    )
    assert_fields(req, exp, "gate positive nc")
    assert req["nc"] == 1 and req["mem_back_type_mm"] == 1
    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
    await env.step(1)
    assert h.completed
    env.set_controls(uncache_id_resp_valid=0)
    await env.step(1)

    # memoryType=010 and 111 (isNC=0) MMIO positive controls.
    for mt in (0b010, 0b111):
        await env.reset()
        env.set_controls(
            uncache_req_ready=1, writeback_ready=0,
            head_rob_flag=1, head_rob_value=0x5A, head_rob_is_former=0,
            rdata_ptr0_first_flag=0, rdata_ptr0_second_flag=1,
            rdata_ptr0_value=0x2A,
        )
        txn = UncacheRequestTxn(
            vaddr=0x3008, paddr_high=0x56, byte_mask=0x00FF,
            data=DATA_PATTERN, memory_type=mt,
        )
        h = await env.offer(txn)
        await env.step(1)
        req = env.last_snapshot.outputs["uncache_req"]
        assert req["valid"] == 1 and h.accepted
        assert req["nc"] == 0
        assert req["mem_back_type_mm"] == int(not bool(mt & 4))
        env.set_controls(uncache_resp_valid=1)
        await env.step(1)
        env.set_controls(uncache_resp_valid=0)
        await env.step(1)
        wb = env.last_snapshot
        assert wb.outputs["writeback"]["valid"] == 1
        assert wb.outputs["writeback"]["debug_is_mmio"] == 1
        assert wb.outputs["writeback"]["debug_is_ncio"] == 0
        env.set_controls(writeback_ready=1)
        await env.step(1)
        assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
        assert h.completed
        await env.step(1)

    # cross16Byte with missing one entry: blocked; both ready accepts atomically.
    await env.reset()
    env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=1)
    await env.drive_and_step(env.inputs.updated(**rdata_lane0(**base)), 1)
    await env.update_inputs(1, **RDATA_IDLE)
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 1
    split_base = dict(vaddr=0x1004, paddr_high=0x12, byte_mask=0x00FF,
                      data=DATA_PATTERN)
    await env.drive_and_step(
        env.inputs.updated(**rdata_lane0(cross16_byte=1, **split_base)), 1
    )
    blocked = env.last_snapshot
    assert blocked.outputs["sbuffer_req1"]["valid"] == 0
    assert blocked.outputs["counts"]["rdata_move_cnt"] == 0
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    await env.step(1)
    accept = env.last_snapshot
    assert accept.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    both = env.last_snapshot
    seg0, seg1 = split_payload(**split_base)
    assert both.outputs["sbuffer_req0"]["valid"] == 1
    assert both.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(both.outputs["sbuffer_req0"], seg0, "gate split seg0")
    assert_fields(both.outputs["sbuffer_req1"], seg1, "gate split seg1")
    await env.step(1)

    # Sbuffer queue full: third item blocked with no ghost accept/credit/pointer.
    await env.reset()
    env.set_controls(sbuffer_req0_ready=0, sbuffer_req1_ready=0)
    A = dict(vaddr=0x1800, paddr_high=0x18, byte_mask=0xFFFF,
             data=DATA_PATTERN ^ 0x11111111111111111111111111111111)
    B = dict(vaddr=0x2800, paddr_high=0x28, byte_mask=0xFFFF,
             data=DATA_PATTERN ^ 0x22222222222222222222222222222222)
    C = dict(vaddr=0x3800, paddr_high=0x38, byte_mask=0xFFFF,
             data=DATA_PATTERN ^ 0x33333333333333333333333333333333)
    await env.drive_and_step(env.inputs.updated(**rdata_lane0(**A)), 1)
    await env.drive_and_step(env.inputs.updated(**rdata_lane0(**B)), 1)
    await env.update_inputs(1, **RDATA_IDLE)
    full = env.last_snapshot
    assert full.outputs["sbuffer_req0"]["valid"] == 1
    assert full.outputs["sbuffer_req1"]["valid"] == 1
    await env.drive_and_step(env.inputs.updated(**rdata_lane0(**C)), 1)
    blocked_full = env.last_snapshot
    assert blocked_full.outputs["counts"]["rdata_move_cnt"] == 0
    assert_fields(blocked_full.outputs["sbuffer_req0"], lane0_payload(**A), "full A")
    assert_fields(blocked_full.outputs["sbuffer_req1"], lane0_payload(**B), "full B")
    await env.update_inputs(1, **RDATA_IDLE)
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    await env.step(1)
    drain = env.last_snapshot
    assert drain.outputs["sbuffer_req0"]["valid"] == 1
    assert drain.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(drain.outputs["sbuffer_req0"], lane0_payload(**A), "drain A")
    assert_fields(drain.outputs["sbuffer_req1"], lane0_payload(**B), "drain B")
    await env.step(1)
    assert env.last_snapshot.outputs["sbuffer_req0"]["valid"] == 0
    assert env.last_snapshot.outputs["sbuffer_req1"]["valid"] == 0

    # Candidate boundary: hasException does not block Sbuffer lane0.
    await env.reset()
    env.set_controls(sbuffer_req0_ready=1, sbuffer_req1_ready=1)
    he_fields = rdata_lane0(data_valid=0, addr_valid=0, has_exception=1, **base)
    await env.drive_and_step(env.inputs.updated(**he_fields), 1)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    req0 = env.last_snapshot.outputs["sbuffer_req0"]
    assert req0["valid"] == 1, "candidate hasException does not block Sbuffer"
    assert_fields(req0, lane0_payload(**base), "gate hasException candidate")
    await env.step(1)

    # deqMask ignores rdata dataValid/addrValid/hasException.
    await env.reset()
    env.set_controls(
        deq_ptr0_first_flag=0, deq_ptr0_second_flag=0, deq_ptr0_value=0x10,
        uq_sq_idx_first_flag=1, uq_sq_idx_second_flag=0, uq_sq_idx_value=0x3F,
    )
    env.drive(env.inputs.updated(
        rdata0_data_valid=0, rdata0_addr_valid=0, rdata0_has_exception=0
    ))
    deq_txn = DeqTransaction(
        lane0=DeqLane(committed=1, handle_finish=1, memory_type=0b001)
    )
    s0 = await env.apply_deq(deq_txn)
    assert s0.outputs["counts"]["sq_deq_cnt"] == 1
    assert s0.outputs["counts"]["rdata_move_cnt"] == 0
    env.drive(env.inputs.updated(
        rdata0_data_valid=1, rdata0_addr_valid=1, rdata0_has_exception=1
    ))
    s1 = await env.apply_deq(deq_txn)
    assert s1.outputs["counts"]["sq_deq_cnt"] == 1
    assert s1.outputs["counts"]["rdata_move_cnt"] == 0
    for key in (
        "deq_next0_first_flag", "deq_next0_second_flag", "deq_next0_value",
        "deq_next1_first_flag", "deq_next1_second_flag", "deq_next1_value",
    ):
        assert s1.outputs["ptr_ext"][key] == s0.outputs["ptr_ext"][key]
    assert s1.outputs["unalign_queue"]["ready"] == s0.outputs["unalign_queue"]["ready"]
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print("candidate gap retained: hasException not blocking Sbuffer and vecInactive not blocking Uncache/CBO")


@pytest.mark.scenario("S-DOMAIN-CONFORMANCE")
async def test_template_domain_conformance(env):
    """S-DOMAIN-CONFORMANCE (R-DOMAIN): candidate legal-domain conformance.

    Legal stimulus: generate inputs per the candidate legal domain and record
    each field source, encoding, mutual exclusion and hold window: memoryType
    000/001/010/101/111, cboType 0..3, complete 8-bit SqPtr including both
    flags, cross16Byte items with matching UQ, validCnt 0..255 diagnostic
    range, and input hold during multi-cycle flows and backpressure; PSQ/VSQ/UQ
    agents drive fields on top ports per interface roles and downstream
    Sbuffer/UncacheBuffer/DCache/writeback consumers return ready/resp per the
    candidate contract.

    Independent expected: input fields match the candidate legal domain
    item-by-item with recorded sources; DUT acceptance and port-visible outputs
    within the candidate domain match R-DOMAIN and the corresponding behavior
    requirements; unobservable fields (OBS-02/OBS-08/OBS-09/OBS-10) are
    recorded as observation limits rather than verified.

    Completion obligation: record per-scenario input field
    source/encoding/mutex/hold evidence and compare against the candidate
    domain; independent interface contract confirmation (memoryType/cboType/
    mutual exclusion/hold/ready fairness) remains a gap closed only after the
    user provides an independent contract and the workflow restarts.
    """
    from transactions import (
        CboRequestTxn,
        DeqInputs,
        DeqLane,
        DeqTransaction,
        UncacheRequestTxn,
    )

    records = []
    legal_types = (0b000, 0b001, 0b010, 0b101, 0b111)
    for mt in legal_types:
        inp = DeqInputs(rdata0_memory_type=mt, deq0_memory_type=mt)
        inp.validate_legal_domain()
        records.append({
            "field": "memoryType", "value": format(mt, "03b"),
            "source": "PSQ/VSQ candidate producer (R-DOMAIN inferred/open)",
            "basis": "inferred/open", "mutex": "per-lane rdata/deq entry",
            "hold": "held during multi-cycle flow and backpressure",
        })
    for bad in (0b011, 0b110):
        rejected = False
        try:
            DeqInputs(rdata0_memory_type=bad).validate_legal_domain()
        except ValueError:
            rejected = True
        assert rejected, f"out-of-domain memoryType {bad:#05b} rejected at input boundary"

    # memoryType DUT behavior across legal encodings.
    for mt in legal_types:
        await env.reset()
        env.set_controls(
            sbuffer_req0_ready=1, sbuffer_req1_ready=1, uncache_req_ready=1,
            writeback_ready=0, head_rob_flag=1, head_rob_value=0x5A,
            head_rob_is_former=0, rdata_ptr0_first_flag=0,
            rdata_ptr0_second_flag=1, rdata_ptr0_value=0x2A,
        )
        if mt == 0:
            base = dict(vaddr=0x1004, paddr_high=0x12, byte_mask=0xFFFF,
                        data=DATA_PATTERN)
            await env.drive_and_step(env.inputs.updated(**rdata_lane0(**base)), 1)
            assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
            await env.update_inputs(1, **RDATA_IDLE)
            req0 = env.last_snapshot.outputs["sbuffer_req0"]
            assert req0["valid"] == 1
            assert_fields(req0, lane0_payload(**base), "domain mt=000")
            await env.step(1)
            records.append({"field": "memoryType^{-000}", "value": "sbuffer_req0 accepted"})
            continue
        txn = UncacheRequestTxn(
            vaddr=0x2004, paddr_high=0x34, byte_mask=0x0F0F,
            data=DATA_PATTERN, memory_type=mt,
        )
        h = await env.offer(txn)
        await env.step(1)
        req = env.last_snapshot.outputs["uncache_req"]
        assert req["valid"] == 1 and h.accepted, f"mt={mt:03b}"
        is_nc = bool(mt & 1) and not bool(mt & 2)
        assert req["nc"] == int(is_nc), f"mt={mt:03b} nc"
        assert req["mem_back_type_mm"] == int(not bool(mt & 4)), f"mt={mt:03b} mm"
        assert_fields(
            req,
            uncache_payload(0x2004, 0x34, 0x0F0F, DATA_PATTERN, mt,
                            rob_flag=1, rob_value=0x5A, rob_former=0,
                            id_value=0x2A),
            f"domain mt={mt:03b}",
        )
        if is_nc:
            env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
            await env.step(1)
            assert h.completed
            env.set_controls(uncache_id_resp_valid=0)
            await env.step(1)
        else:
            env.set_controls(uncache_resp_valid=1)
            await env.step(1)
            env.set_controls(uncache_resp_valid=0)
            await env.step(1)
            assert env.last_snapshot.outputs["writeback"]["valid"] == 1
            env.set_controls(writeback_ready=1)
            await env.step(1)
            assert h.completed
            assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
            await env.step(1)
        records.append({
            "field": f"memoryType-{mt:03b}",
            "value": "is_nc" if is_nc else "mmio",
            "dut": "uncache_req accepted and completed",
        })

    # cboType 0..3 candidate encodings.
    for cbo_type in (0, 1, 2, 3):
        await env.reset()
        env.set_controls(
            sbuffer_req0_ready=1, sbuffer_req1_ready=1,
            sbuffer_resp_empty=(0 if cbo_type == 3 else 1),
            dcache_req_ready=1, writeback_ready=1,
            head_rob_flag=1, head_rob_value=0x5A, head_rob_is_former=0,
        )
        txn = CboRequestTxn(
            vaddr=0x4004, paddr_high=0x78, byte_mask=0xFFFF,
            data=DATA_PATTERN, cbo_type=cbo_type, memory_type=0,
        )
        h = await env.offer(txn)
        if cbo_type == 3:
            await env.step(1)
            await env.step(1)
            req_snap = env.last_snapshot
            assert req_snap.outputs["sbuffer_req0"]["valid"] == 1
            assert req_snap.outputs["sbuffer_req0"]["wline"] == 1
            assert req_snap.outputs["sbuffer_ctrl"]["flush"] == 1
            assert req_snap.outputs["counts"]["rdata_move_cnt"] == 0
            env.set_controls(sbuffer_resp_empty=1)
            await env.step(1)
            await env.step(1)
            assert env.last_snapshot.outputs["writeback"]["valid"] == 1
            assert h.completed
            await env.step(1)
        else:
            await env.step(1)
            assert env.last_snapshot.outputs["sbuffer_ctrl"]["flush"] == 1
            await env.step(1)
            req_snap = env.last_snapshot
            assert req_snap.outputs["dcache"]["req_valid"] == 1
            assert req_snap.outputs["dcache"]["req_opcode"] == cbo_type & 3
            expected_addr = (
                (((0x78 & 0xFFFFFFFFF) << 12) | (0x4004 & 0xFFF))
                & ((1 << 64) - 1)
            )
            assert req_snap.outputs["dcache"]["req_address"] == expected_addr
            env.set_controls(
                dcache_resp_valid=1, dcache_resp_corrupt=0,
                dcache_resp_denied=0,
            )
            await env.step(1)
            env.set_controls(dcache_resp_valid=0)
            await env.step(1)
            assert env.last_snapshot.outputs["writeback"]["valid"] == 1
            assert h.completed
            await env.step(1)
        records.append({
            "field": "cboType", "value": str(cbo_type),
            "source": "PSQ/VSQ candidate cboType encoding (OBS-01 inferred/open)",
            "basis": "inferred/open",
            "mutex": "isCbo=1 with dataValid&addrValid & ~hasException & committed",
            "hold": "held through state flow",
        })

    # Complete 8-bit SqPtr incl both flags, wrap and UQ match at boundary.
    await env.reset()
    env.set_controls(
        deq_ptr0_first_flag=1, deq_ptr0_second_flag=1,
        deq_ptr0_value=0x3F,  # 0xFF
        deq_ptr1_first_flag=0, deq_ptr1_second_flag=1,
        deq_ptr1_value=0x3F,  # 0x7F
        uq_sq_idx_first_flag=1, uq_sq_idx_second_flag=1,
        uq_sq_idx_value=0x3F, uq_valid=0,
    )
    deq_txn = DeqTransaction(
        lane0=DeqLane(committed=1, handle_finish=1, memory_type=0b001)
    )
    s = await env.apply_deq(deq_txn)
    assert s.outputs["counts"]["sq_deq_cnt"] == 1
    pe = s.outputs["ptr_ext"]
    assert (pe["deq_next0_first_flag"], pe["deq_next0_second_flag"],
            pe["deq_next0_value"]) == (0, 0, 0), "0xFF+1 wraps to 0x00"
    assert (pe["deq_next1_first_flag"], pe["deq_next1_second_flag"],
            pe["deq_next1_value"]) == (1, 0, 0), "0x7F+1 -> 0x80"
    assert s.outputs["unalign_queue"]["ready"] == 1, "8-bit match with count!=0"
    env.set_controls(
        uq_sq_idx_first_flag=0, uq_sq_idx_second_flag=1,
        uq_sq_idx_value=0x3F, uq_valid=1,
    )
    sm = await env.apply_deq(deq_txn)
    assert sm.outputs["unalign_queue"]["ready"] == 0, "flag mismatch no match"
    records.append({
        "field": "SqPtr8", "value": "0xFF/0x7F + deqCount=1",
        "source": "PSQ/VSQ deqPtrExt and UQ sqIdx candidate ports",
        "basis": "inferred/open",
        "mutex": "UQ identity requires complete 8 bits incl both flags",
        "hold": "deq input driven for the sampled edge",
    })

    # cross16Byte item with matching UQ (valid=1) supplies second-segment paddr.
    uq_paddr = 0xDD88DD88DD88
    vaddr, ph, mask, data = 0x1004, 0x12, 0x00FF, DATA_PATTERN
    await env.reset()
    env.set_controls(
        sbuffer_req0_ready=1, sbuffer_req1_ready=1,
        rdata_ptr0_first_flag=0, rdata_ptr0_second_flag=1,
        rdata_ptr0_value=0x15, uq_sq_idx_first_flag=0,
        uq_sq_idx_second_flag=1, uq_sq_idx_value=0x15,
        uq_valid=1, uq_paddr=uq_paddr,
    )
    fields = rdata_lane0(
        vaddr=vaddr, paddr_high=ph, byte_mask=mask, data=data,
        cross16_byte=1,
    )
    await env.drive_and_step(env.inputs.updated(**fields), 1)
    assert env.last_snapshot.outputs["counts"]["rdata_move_cnt"] == 1
    await env.update_inputs(1, **RDATA_IDLE)
    fire = env.last_snapshot
    seg0, seg1 = split_payload(
        vaddr, ph, mask, data, uq_paddr=uq_paddr, uq_match=True
    )
    assert fire.outputs["sbuffer_req0"]["valid"] == 1
    assert fire.outputs["sbuffer_req1"]["valid"] == 1
    assert_fields(fire.outputs["sbuffer_req0"], seg0, "domain split seg0")
    assert_fields(fire.outputs["sbuffer_req1"], seg1, "domain split seg1")
    await env.step(1)
    records.append({
        "field": "cross16Byte+UQ", "value": "match valid=1",
        "source": "PSQ/VSQ + UQ candidate ports",
        "basis": "inferred/open",
        "mutex": "second segment requires matching 8-bit UQ valid=1",
        "hold": "held for the enqueue edge",
    })

    # validCnt diagnostic range 0..255 with 1-cycle registered hysteresis.
    await env.reset()
    fw = 0
    for value in (0, 53, 54, 55, 59, 60, 61, 128, 255, 53, 0):
        env.set_controls(valid_cnt=value)
        await env.step(1)
        assert env.last_snapshot.outputs["sbuffer_ctrl"]["force_write"] == fw, (
            f"validCnt={value}"
        )
        fw = int(value > 59 or (value > 54 and fw))
        assert 0 <= value <= 255
    records.append({
        "field": "validCnt", "value": "0..255 diagnostic range",
        "source": "PSQ/VSQ candidate port, OBS-13 range open",
        "basis": "open", "mutex": "n/a",
        "hold": "sampled each posedge; forceWrite registered one cycle",
    })

    # Hold window: stable inputs under state1 backpressure.
    await env.reset()
    env.set_controls(
        uncache_req_ready=0, head_rob_flag=1, head_rob_value=0x5A,
        head_rob_is_former=0, rdata_ptr0_first_flag=0,
        rdata_ptr0_second_flag=1, rdata_ptr0_value=0x2A,
    )
    txn = UncacheRequestTxn(
        vaddr=0x2004, paddr_high=0x34, byte_mask=0x0F0F,
        data=DATA_PATTERN, memory_type=0b001,
    )
    h = await env.offer(txn)
    exp = uncache_payload(
        0x2004, 0x34, 0x0F0F, DATA_PATTERN, 0b001, rob_flag=1,
        rob_value=0x5A, rob_former=0, id_value=0x2A,
    )
    for _ in range(2):
        await env.step(1)
        held = env.last_snapshot
        assert held.outputs["uncache_req"]["valid"] == 1
        assert_fields(held.outputs["uncache_req"], exp, "domain hold window")
        assert not h.accepted
    env.set_controls(uncache_req_ready=1)
    await env.step(1)
    assert h.accepted
    env.set_controls(uncache_id_resp_valid=1, uncache_id_resp_is2lq=0)
    await env.step(1)
    assert h.completed
    env.set_controls(uncache_id_resp_valid=0)
    await env.step(1)
    records.append({
        "field": "hold window", "value": "state1 req_ready=0 two cycles",
        "source": "UncacheBuffer consumer candidate contract",
        "basis": "inferred/open",
        "mutex": "stable upstream inputs while backpressured",
        "hold": "rdata/rob/ptr stable across ready=0 cycles",
    })

    for obs, note in (
        ("OBS-02", "rdataPtrExt lane1 absent; only rdataPtrExt_0 exported"),
        ("OBS-08", "lane1 dataValid/addrValid/hasException/isHyper absent"),
        ("OBS-09", "Sbuffer prefetch/vecValid and dataQueue state not exported"),
        ("OBS-10", "EnterSbufferQueue internal ready/empty/entries not exported"),
    ):
        records.append({
            "field": obs, "value": "observation limit",
            "source": "verification spec section 6.1",
            "basis": "open", "mutex": "n/a", "hold": note,
        })
    assert all(r.get("basis", "inferred/open") != "confirmed" for r in records)
    print("S-DOMAIN-CONFORMANCE records:", records)
    counts = await env.finish(
        timeout_cycles=4, observe_cycles=1, require_offer=True, require_accept=True
    )
    assert counts["outstanding"] == 0
    print(
        "gap retained: independent interface contract for memoryType/cboType/"
        "mutex/hold/ready fairness is open"
    )
