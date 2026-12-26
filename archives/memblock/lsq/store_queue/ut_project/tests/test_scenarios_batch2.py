"""Batch 2 StoreQueue scenario implementations on the real DUT."""

import pytest

from ut_project.env.sq_support import (
    ScenarioDriver,
    compare_write_events,
    drive_dispatch,
    drive_single_store_setup,
    forward_s0_updates,
    forward_s1_updates,
    logical_store_fields,
    ptr_records,
    read_ptr,
    redirect_updates,
    rob_head_updates,
    sample_group,
    split16_segments,
    sta_updates,
    stare_updates,
    std_updates,
    write_record_fields,
)


READY_BOTH = {
    "writeToSbuffer.port0.req.ready": 1,
    "writeToSbuffer.port1.req.ready": 1,
}

BLOCK_ALL = {
    "writeToSbuffer.port0.req.ready": 0,
    "writeToSbuffer.port1.req.ready": 0,
    "toUncacheBuffer.req.ready": 0,
    "writeBack.ready": 0,
    "toDCache.req.ready": 0,
    "sbufferCtrl.resp.empty": 0,
}


def store_byte_mask(vaddr: int, size: int) -> int:
    nbytes = 1 << size
    return (((1 << nbytes) - 1) << (vaddr & 0xF)) & 0xFFFF


def expected_forward_hit(store_vaddr: int, store_data: int, store_size: int,
                         load_vaddr: int, load_size: int):
    """Independent byte model including cross-16B next-block loads."""
    store_start = store_vaddr & 0xF
    store_nbytes = 1 << store_size
    load_start = load_vaddr & 0xF
    load_nbytes = 1 << load_size
    delta = (load_vaddr & ~0xF) - (store_vaddr & ~0xF)
    mask = 0
    data_bytes = bytearray(16)
    for lane_byte in range(16):
        if not (load_start <= lane_byte < load_start + load_nbytes):
            continue
        pos = delta + lane_byte
        if store_start <= pos < store_start + store_nbytes:
            idx = pos - store_start
            mask |= 1 << lane_byte
            data_bytes[lane_byte] = (store_data >> (8 * idx)) & 0xFF
    return mask, int.from_bytes(data_bytes, "little")


def fw_mask_records(lane: int, mask16: int) -> dict:
    return {
        f"forward.lane{lane}.s2Resp.bits.forwardMask.byte{b}": (
            1, (mask16 >> b) & 1
        )
        for b in range(16)
    }


def fw_data_records(lane: int, data128: int, mask16: int) -> dict:
    return {
        f"forward.lane{lane}.s2Resp.bits.forwardData.byte{b}": (
            8, (data128 >> (8 * b)) & 0xFF
        )
        for b in range(16)
        if (mask16 >> b) & 1
    }


def fw_flag_records(lane: int, *, forward_invalid=0, match_invalid=0,
                    data_invalid=0, addr_invalid=0) -> dict:
    base = f"forward.lane{lane}.s2Resp.bits"
    return {
        f"{base}.forwardInvalid": (1, forward_invalid),
        f"{base}.matchInvalid": (1, match_invalid),
        f"{base}.dataInvalid.valid": (1, data_invalid),
        f"{base}.addrInvalid.valid": (1, addr_invalid),
    }


def fw_response_records(lane: int, mask16: int, data128: int, *,
                        forward_invalid=0, match_invalid=0,
                        data_invalid=0, data_ptr=None,
                        addr_invalid=0, addr_ptr=None,
                        include_valid=True) -> dict:
    rec = {}
    if include_valid:
        rec[f"forward.lane{lane}.s2Resp.valid"] = (1, 1)
    rec.update(fw_mask_records(lane, mask16))
    # Data bytes are not promised when the selected entry lacks dataValid.
    if not data_invalid:
        rec.update(fw_data_records(lane, data128, mask16))
    rec.update(fw_flag_records(
        lane,
        forward_invalid=forward_invalid,
        match_invalid=match_invalid,
        data_invalid=data_invalid,
        addr_invalid=addr_invalid,
    ))
    if data_invalid:
        assert data_ptr is not None
        rec.update(ptr_records(
            f"forward.lane{lane}.s2Resp.bits.dataInvalid.bits", data_ptr
        ))
    if addr_invalid:
        assert addr_ptr is not None
        rec.update(ptr_records(
            f"forward.lane{lane}.s2Resp.bits.addrInvalid.bits", addr_ptr
        ))
    return rec


async def fw_query(driver, *, lane=0, vaddr, paddr, sq_idx, size=2,
                   sq_first=0, sq_second=0, wait_bit=0, wait_strict=0,
                   wait_sq=0, wait_first=0, wait_second=0, base=None):
    base = dict(base or {})
    await driver.cycle(dict(base, **forward_s0_updates(
        lane, vaddr=vaddr, sq_idx=sq_idx, size=size,
        sq_first=sq_first, sq_second=sq_second,
        load_wait_bit=wait_bit, load_wait_strict=wait_strict,
        wait_sq_idx=wait_sq, wait_first=wait_first, wait_second=wait_second,
    )))
    await driver.cycle(dict(base, **forward_s1_updates(lane, paddr=paddr)))
    resp = await driver.cycle(dict(base, **forward_s1_updates(lane, paddr=paddr)))
    tail = await driver.cycle(dict(base))
    assert resp.value(f"forward.lane{lane}.s2Resp.valid") == 1
    assert tail.value(f"forward.lane{lane}.s2Resp.valid") == 0
    return resp


async def wait_deq(driver, target, *, head_updates=None, controls=None,
                   max_cycles=200, need_empty=False):
    ctrl = dict(controls or {})
    last = None
    for _ in range(max_cycles):
        upd = dict(ctrl)
        if head_updates:
            upd.update(head_updates)
        last = await driver.cycle(upd)
        if read_ptr(last, "sqDeqPtr") == target:
            if not need_empty or last.value("status.sqEmpty") == 1:
                return last
    raise AssertionError(
        f"deq target {target} not reached: deq={read_ptr(driver.last(), 'sqDeqPtr')} "
        f"empty={driver.last().value('status.sqEmpty')}"
    )


@pytest.mark.scenario("S-FWD-PIPE-TIMING")
@pytest.mark.asyncio
async def test_fwd_pipe_timing(env):
    # ---- M-FWD-PIPE-PHASE: fixed two-cycle response phase ----
    d = ScenarioDriver(env)
    await d.reset()
    base = dict(rob_head_updates(0))
    s0 = await d.cycle(dict(
        base,
        **forward_s0_updates(0, vaddr=0x1000, sq_idx=0, size=2),
    ))
    s1 = await d.cycle(dict(
        base,
        **forward_s1_updates(0, paddr=0x1000),
    ))
    s2 = await d.cycle(dict(
        base,
        **forward_s1_updates(0, paddr=0x1000),
    ))
    tail = await d.cycle(dict(base))
    assert s0.value("forward.lane0.s2Resp.valid") == 0
    assert s1.value("forward.lane0.s2Resp.valid") == 0
    assert s2.value("forward.lane0.s2Resp.valid") == 1
    assert tail.value("forward.lane0.s2Resp.valid") == 0
    d.compare("M-FWD-PIPE-PHASE", s0, {"forward.lane0.s2Resp.valid": (1, 0)})
    d.compare("M-FWD-PIPE-PHASE", s1, {"forward.lane0.s2Resp.valid": (1, 0)})
    d.compare("M-FWD-PIPE-PHASE", s2, fw_response_records(0, 0, 0))
    d.compare("M-FWD-PIPE-PHASE", tail, {"forward.lane0.s2Resp.valid": (1, 0)})
    sample_group(d, "FG-FORWARD",
                 fwd_pipe_timing="two_cycle_response",
                 fwd_pipe_kill="no_s1resp")

    # ---- M-FWD-PIPE-KILL: s1Kill cancels only that query/lane ----
    d = ScenarioDriver(env)
    await d.reset()
    base = dict(rob_head_updates(0))
    s0 = await d.cycle(dict(
        base,
        **forward_s0_updates(0, vaddr=0x1000, sq_idx=0, size=2),
        **forward_s0_updates(1, vaddr=0x1004, sq_idx=0, size=2),
    ))
    s1 = await d.cycle(dict(
        base,
        **forward_s1_updates(0, paddr=0x1000, s1_kill=1),
        **forward_s1_updates(1, paddr=0x1004, s1_kill=0),
    ))
    s2 = await d.cycle(dict(
        base,
        **forward_s1_updates(0, paddr=0x1000, s1_kill=0),
        **forward_s1_updates(1, paddr=0x1004, s1_kill=0),
    ))
    tail = await d.cycle(dict(base))
    assert s2.value("forward.lane0.s2Resp.valid") == 0
    assert s2.value("forward.lane1.s2Resp.valid") == 1
    assert tail.value("forward.lane0.s2Resp.valid") == 0
    assert tail.value("forward.lane1.s2Resp.valid") == 0
    d.compare("M-FWD-PIPE-KILL", s2, {
        "forward.lane0.s2Resp.valid": (1, 0),
        **fw_response_records(1, 0, 0),
    })
    d.compare("M-FWD-PIPE-KILL", tail, {
        "forward.lane0.s2Resp.valid": (1, 0),
        "forward.lane1.s2Resp.valid": (1, 0),
    })
    sample_group(d, "FG-FORWARD",
                 fwd_pipe_timing="two_cycle_response",
                 fwd_pipe_kill="s1kill_suppresses")

    # ---- M-FWD-PIPE-BACK2BACK: consecutive queries plus a gap ----
    d = ScenarioDriver(env)
    await d.reset()
    base = dict(rob_head_updates(0))
    c0 = await d.cycle(dict(
        base, **forward_s0_updates(0, vaddr=0x1000, sq_idx=0, size=2),
    ))
    c1 = await d.cycle(dict(
        base,
        **forward_s0_updates(0, vaddr=0x1010, sq_idx=0, size=2),
        **forward_s1_updates(0, paddr=0x1000),
    ))
    c2 = await d.cycle(dict(
        base,
        **forward_s0_updates(0, vaddr=0x1020, sq_idx=0, size=2),
        **forward_s1_updates(0, paddr=0x1010),
    ))
    c3 = await d.cycle(dict(
        base,
        **forward_s1_updates(0, paddr=0x1020),
    ))
    c4 = await d.cycle(dict(
        base,
        **forward_s1_updates(0, paddr=0x0),
    ))
    c5 = await d.cycle(dict(base))
    assert [c0.value("forward.lane0.s2Resp.valid"),
            c1.value("forward.lane0.s2Resp.valid"),
            c2.value("forward.lane0.s2Resp.valid"),
            c3.value("forward.lane0.s2Resp.valid"),
            c4.value("forward.lane0.s2Resp.valid"),
            c5.value("forward.lane0.s2Resp.valid")] == [0, 0, 1, 1, 1, 0]
    d.compare("M-FWD-PIPE-BACK2BACK", c1, {"forward.lane0.s2Resp.valid": (1, 0)})
    for sample in (c2, c3, c4):
        d.compare("M-FWD-PIPE-BACK2BACK", sample,
                  fw_response_records(0, 0, 0))
    d.compare("M-FWD-PIPE-BACK2BACK", c5, {"forward.lane0.s2Resp.valid": (1, 0)})
    sample_group(d, "FG-FORWARD",
                 fwd_pipe_timing="back_to_back_queries",
                 fwd_pipe_kill="no_s1resp")

    # ---- back-to-back queries with s1Kill on one query ----
    d = ScenarioDriver(env)
    await d.reset()
    base = dict(rob_head_updates(0))
    k0 = await d.cycle(dict(
        base, **forward_s0_updates(0, vaddr=0x1000, sq_idx=0, size=2),
    ))
    k1 = await d.cycle(dict(
        base,
        **forward_s0_updates(0, vaddr=0x1010, sq_idx=0, size=2),
        **forward_s1_updates(0, paddr=0x1000, s1_kill=1),
    ))
    k2 = await d.cycle(dict(
        base,
        **forward_s0_updates(0, vaddr=0x1020, sq_idx=0, size=2),
        **forward_s1_updates(0, paddr=0x1010, s1_kill=0),
    ))
    k3 = await d.cycle(dict(
        base,
        **forward_s1_updates(0, paddr=0x1020, s1_kill=0),
    ))
    k4 = await d.cycle(dict(
        base,
        **forward_s1_updates(0, paddr=0x0),
    ))
    k5 = await d.cycle(dict(base))
    assert [k0.value("forward.lane0.s2Resp.valid"),
            k1.value("forward.lane0.s2Resp.valid"),
            k2.value("forward.lane0.s2Resp.valid"),
            k3.value("forward.lane0.s2Resp.valid"),
            k4.value("forward.lane0.s2Resp.valid"),
            k5.value("forward.lane0.s2Resp.valid")] == [0, 0, 0, 1, 1, 0]
    d.compare("M-FWD-PIPE-KILL", k2, {"forward.lane0.s2Resp.valid": (1, 0)})
    d.compare("M-FWD-PIPE-BACK2BACK", k3, fw_response_records(0, 0, 0))
    d.compare("M-FWD-PIPE-BACK2BACK", k4, fw_response_records(0, 0, 0))
    d.compare("M-FWD-PIPE-BACK2BACK", k5, {"forward.lane0.s2Resp.valid": (1, 0)})
    sample_group(d, "FG-FORWARD",
                 fwd_pipe_timing="back_to_back_queries",
                 fwd_pipe_kill="s1kill_suppresses")


@pytest.mark.scenario("S-FWD-MATCH-SPECIAL")
@pytest.mark.asyncio
async def test_fwd_match_special(env):
    # ---- M-FWD-MATCH-CBO: CBO.zero forwards zeros, non-zero CBO replays ----
    for fu_op, is_zero in ((7, True), (1, False)):
        d = ScenarioDriver(env)
        await d.reset()
        await drive_dispatch(
            d,
            [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
            extra=dict(BLOCK_ALL, **rob_head_updates(0)),
        )
        await drive_single_store_setup(
            d, slot=0, rob=0, vaddr=0x1000, paddr=0x2000,
            data=0, size=2, fu_op=fu_op, rob_head=0, extra=BLOCK_ALL,
        )
        resp = await fw_query(
            d, vaddr=0x1000, paddr=0x2000, sq_idx=1, size=2,
            base=dict(BLOCK_ALL, **rob_head_updates(0)),
        )
        mask, data = expected_forward_hit(0x1000, 0, 2, 0x1000, 2)
        assert mask == 0x000F and data == 0
        if is_zero:
            d.compare("M-FWD-MATCH-CBO", resp, fw_response_records(
                0, mask, data,
                forward_invalid=0, match_invalid=0,
                data_invalid=0, addr_invalid=0,
            ))
        else:
            d.compare("M-FWD-MATCH-CBO", resp, fw_response_records(
                0, mask, data,
                forward_invalid=1, match_invalid=0,
                data_invalid=1, data_ptr=0, addr_invalid=0,
            ))
        sample_group(d, "FG-FORWARD", fwd_match_special=(
            "cbo_zero_forward" if is_zero else "cbo_nonzero_no_data"
        ))

    # ---- M-FWD-MATCH-CROSS16: same-16B low and next-16B high matching ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    vaddr, paddr, data, size = 0x100E, 0x200E, 0xAABBCCDD, 2
    base = dict(BLOCK_ALL, **rob_head_updates(0))
    await d.cycle(
        sta_updates(0, sq_idx=0, vaddr=vaddr, paddr=paddr, size=size,
                    is_unalign=1, cross16=1, is_last=0),
        std_updates(0, sq_idx=0, data=data), base,
    )
    await d.cycle(
        sta_updates(0, sq_idx=0, vaddr=vaddr, paddr=paddr, size=size,
                    is_unalign=1, cross16=1, is_last=1),
        base,
    )
    await d.cycle(stare_updates(0, is_last=1, mem_back=1), base)
    for load_v, load_p in ((0x100E, 0x200E), (0x1010, 0x2010)):
        resp = await fw_query(
            d, vaddr=load_v, paddr=load_p, sq_idx=1, size=2, base=base,
        )
        mask, exp_data = expected_forward_hit(
            vaddr, data, size, load_v, 2
        )
        d.compare("M-FWD-MATCH-CROSS16", resp, fw_response_records(
            0, mask, exp_data,
            forward_invalid=0, match_invalid=0,
            data_invalid=0, addr_invalid=0,
        ))
    sample_group(d, "FG-FORWARD", fwd_match_special="cross16_match")

    # ---- M-FWD-MATCH-UQ-SECOND: valid UQ second page matches, cancel clears ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    # Enqueue a second-page PA for slot0 while addrReadyPtr is still 0.
    uq_cycle = await d.cycle(dict(
        BLOCK_ALL, **rob_head_updates(0),
        **{
            "unalignQueueReq.port0.valid": 1,
            "unalignQueueReq.port0.bits.sqIdx.first_flag": 0,
            "unalignQueueReq.port0.bits.sqIdx.second_flag": 0,
            "unalignQueueReq.port0.bits.sqIdx.value": 0,
            "unalignQueueReq.port0.bits.paddr": 0x2000,
        },
    ))
    assert uq_cycle.value("unalignQueueReq.port0.ready") == 1
    resp = await fw_query(
        d, vaddr=0x3000, paddr=0x2000, sq_idx=1, size=2,
        base=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    d.compare("M-FWD-MATCH-UQ-SECOND", resp, fw_response_records(
        0, 0, 0,
        forward_invalid=1, match_invalid=0,
        data_invalid=0, addr_invalid=0,
    ))
    sample_group(d, "FG-FORWARD", fwd_match_special="uq_second_page_match")
    # Redirect level=1 to rob0 cancels the entry and the UQ entry.
    await d.cycle(dict(
        BLOCK_ALL, **rob_head_updates(0),
        **redirect_updates(level=1, rob_idx=0),
    ))
    saw_stall = False
    saw_ptr = False
    recovered = False
    for _ in range(12):
        s = await d.cycle(dict(BLOCK_ALL, **rob_head_updates(0)))
        stall = s.value("toLsqEnqCtrl.sqRecoverStall")
        ptr_v = s.value("toLsqEnqCtrl.sqRedirectPtr.valid")
        if stall == 1:
            saw_stall = True
        if ptr_v == 1:
            saw_ptr = True
            assert stall == 1
            assert read_ptr(s, "toLsqEnqCtrl.sqRedirectPtr.bits") == 0
        if saw_stall and stall == 0 and ptr_v == 0:
            recovered = True
            break
    assert recovered and saw_stall and saw_ptr
    resp = await fw_query(
        d, vaddr=0x3000, paddr=0x2000, sq_idx=1, size=2,
        base=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    d.compare("M-FWD-MATCH-UQ-SECOND", resp, fw_response_records(
        0, 0, 0,
        forward_invalid=0, match_invalid=0,
        data_invalid=0, addr_invalid=0,
    ))
    sample_group(d, "FG-FORWARD", fwd_match_special="uq_cancelled_no_match")


@pytest.mark.scenario("S-FWD-OUT-PA-DATA")
@pytest.mark.asyncio
async def test_fwd_out_pa_data(env):
    # ---- M-FWD-OUT-BYTES: byte rotation/extraction by offset and size ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    store = {"vaddr": 0x1004, "paddr": 0x2004,
             "data": 0x1122334455667788, "size": 3}
    await drive_single_store_setup(
        d, slot=0, rob=0, **store, rob_head=0, extra=BLOCK_ALL,
    )
    base = dict(BLOCK_ALL, **rob_head_updates(0))
    for load_v, load_s in ((0x1004, 2), (0x1006, 2), (0x100C, 2), (0x1000, 2)):
        load_p = (store["paddr"] & ~0xF) | (load_v & 0xF)
        resp = await fw_query(
            d, vaddr=load_v, paddr=load_p, sq_idx=1, size=load_s, base=base,
        )
        mask, exp_data = expected_forward_hit(
            store["vaddr"], store["data"], store["size"], load_v, load_s
        )
        d.compare("M-FWD-OUT-BYTES", resp, fw_response_records(
            0, mask, exp_data,
            forward_invalid=0, match_invalid=0,
            data_invalid=0, addr_invalid=0,
        ))
    sample_group(d, "FG-FORWARD", fwd_out_bytes="forward_data_returned")
    sample_group(d, "FG-FORWARD", fwd_out_bytes="forward_mask_exact")

    # ---- M-FWD-OUT-DATAINV: STA-only entry reports dataInvalid SqPtr ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1},
            {"lane": 1, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2},
        ],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    # Slot1 has valid address but no STD data.
    await d.cycle(
        sta_updates(0, sq_idx=1, vaddr=0x1014, paddr=0x2014, size=2, is_last=1),
        rob_head_updates(0), BLOCK_ALL,
    )
    await d.cycle(
        stare_updates(0, is_last=1, mem_back=1),
        rob_head_updates(0), BLOCK_ALL,
    )
    resp = await fw_query(
        d, vaddr=0x1014, paddr=0x2014, sq_idx=2, size=2,
        base=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    exp_mask = store_byte_mask(0x1014, 2)
    d.compare("M-FWD-OUT-DATAINV", resp, fw_response_records(
        0, exp_mask, 0,
        forward_invalid=0, match_invalid=0,
        data_invalid=1, data_ptr=1, addr_invalid=0,
    ))
    sample_group(d, "FG-FORWARD", fwd_out_invalid="data_invalid_reported")

    # ---- M-FWD-OUT-ADDRINV: strict / precise / out-of-range wait pointers ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    base = dict(BLOCK_ALL, **rob_head_updates(0))
    resp = await fw_query(
        d, vaddr=0x1000, paddr=0x1000, sq_idx=1, size=2,
        wait_strict=1, base=base,
    )
    d.compare("M-FWD-OUT-ADDRINV", resp, fw_response_records(
        0, 0, 0,
        forward_invalid=0, match_invalid=0,
        data_invalid=0, addr_invalid=1, addr_ptr=0,
    ))
    sample_group(d, "FG-FORWARD", fwd_out_invalid="addr_invalid_strict_wait")
    resp = await fw_query(
        d, vaddr=0x1000, paddr=0x1000, sq_idx=1, size=2,
        wait_bit=1, wait_sq=0, base=base,
    )
    d.compare("M-FWD-OUT-ADDRINV", resp, fw_response_records(
        0, 0, 0,
        forward_invalid=0, match_invalid=0,
        data_invalid=0, addr_invalid=1, addr_ptr=0,
    ))
    resp = await fw_query(
        d, vaddr=0x1000, paddr=0x1000, sq_idx=1, size=2,
        wait_bit=1, wait_sq=36, wait_second=1, base=base,
    )
    d.compare("M-FWD-OUT-ADDRINV", resp, fw_response_records(
        0, 0, 0,
        forward_invalid=0, match_invalid=0,
        data_invalid=0, addr_invalid=1, addr_ptr=(1 << 6) | 36,
    ))
    sample_group(d, "FG-FORWARD", fwd_out_invalid="addr_invalid_wait_sqidx")
    # Retired waitSqIdx (before deqPtr) must not report addrInvalid.
    d2 = ScenarioDriver(env)
    await d2.reset()
    await drive_dispatch(
        d2,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    await drive_single_store_setup(
        d2, slot=0, rob=0, vaddr=0x1000, paddr=0x2000,
        data=0x0102030405060708, size=3, rob_head=0, extra=READY_BOTH,
    )
    await wait_deq(d2, 1, head_updates=rob_head_updates(0),
                   controls=READY_BOTH, need_empty=True)
    await drive_dispatch(
        d2,
        [{"lane": 0, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    resp = await fw_query(
        d2, vaddr=0x2000, paddr=0x2000, sq_idx=2, size=2,
        wait_bit=1, wait_sq=0, base=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    d2.compare("M-FWD-OUT-ADDRINV", resp, fw_response_records(
        0, 0, 0,
        forward_invalid=0, match_invalid=0,
        data_invalid=0, addr_invalid=0,
    ))

    # ---- M-FWD-OUT-PA-MISMATCH: VA/PA candidate disagreement replays ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    store = {"vaddr": 0x1004, "paddr": 0x2004,
             "data": 0xAABBCCDD, "size": 2}
    await drive_single_store_setup(
        d, slot=0, rob=0, **store, rob_head=0, extra=BLOCK_ALL,
    )
    base = dict(BLOCK_ALL, **rob_head_updates(0))
    # Same VA, different PA: virtual match but physical mismatch.
    resp = await fw_query(
        d, vaddr=0x1004, paddr=0x3004, sq_idx=1, size=2, base=base,
    )
    mask, exp_data = expected_forward_hit(
        store["vaddr"], store["data"], store["size"], 0x1004, 2
    )
    d.compare("M-FWD-OUT-PA-MISMATCH", resp, fw_response_records(
        0, mask, exp_data,
        forward_invalid=0, match_invalid=1,
        data_invalid=0, addr_invalid=0,
    ))
    # Same PA, different VA: physical match but no virtual forward.
    resp = await fw_query(
        d, vaddr=0x9004, paddr=0x2004, sq_idx=1, size=2, base=base,
    )
    d.compare("M-FWD-OUT-PA-MISMATCH", resp, fw_response_records(
        0, 0, 0,
        forward_invalid=0, match_invalid=1,
        data_invalid=0, addr_invalid=0,
    ))
    sample_group(d, "FG-FORWARD", fwd_out_invalid="va_pa_mismatch_replay")



@pytest.mark.scenario("S-LEGAL-HISTORY")
@pytest.mark.asyncio
async def test_legal_history(env):
    d = ScenarioDriver(env)
    await d.reset()
    kinds_pattern = ["ord", "nc", "ord", "mmio", "ord", "zero", "ord", "cbo"]
    flows = []
    for wave_idx in range(2):
        for local, kind in enumerate(kinds_pattern):
            idx = wave_idx * 8 + local
            if kind == "ord":
                size = 3 if idx % 2 == 0 else 2
                offset = 0
                data = 0x1000000000000000 + idx * 0x111111
                fu_op = 0
            elif kind == "zero":
                size, offset, data, fu_op = 2, 0, 0, 7
            elif kind == "cbo":
                size, offset, data, fu_op = 2, 0, 0, 1
            else:
                size, offset = 2, 0
                data = 0x2000000000000000 + idx * 0x1010101
                fu_op = 0
            if kind in ("zero", "cbo"):
                vaddr = 0x200000 + idx * 0x20 + offset
                paddr = 0x300000 + idx * 0x20 + offset
            else:
                vaddr = 0x10000 + idx * 0x20 + offset
                paddr = 0x200000 + idx * 0x20 + offset
            flows.append({
                "idx": idx, "slot": idx, "rob_idx": idx, "kind": kind,
                "vaddr": vaddr, "paddr": paddr, "data": data,
                "size": size, "fu_op": fu_op,
                "nc": 1 if kind == "nc" else 0,
                "mmio": 1 if kind == "mmio" else 0,
            })
    assert {f["kind"] for f in flows} == {"ord", "nc", "mmio", "zero", "cbo"}
    cursors = {"write": 0, "uncache": 0, "dcache": 0, "wb": 0, "deq_bits": 0}
    for wave_idx in range(2):
        base = wave_idx * 8
        n = 8
        wave = flows[base:base + n]
        target_end = base + n
        hold_head = base - 1 if base > 0 else 0
        hold = dict(BLOCK_ALL, **rob_head_updates(hold_head))
        await drive_dispatch(
            d,
            [{"lane": i, "rob_idx": f["rob_idx"], "num_ls_elem": 1,
              "end_ptr": f["idx"] + 1} for i, f in enumerate(wave)],
            extra=hold,
        )
        for f in wave:
            await drive_single_store_setup(
                d, slot=f["slot"], rob=f["rob_idx"], vaddr=f["vaddr"],
                paddr=f["paddr"], data=f["data"], size=f["size"],
                fu_op=f["fu_op"], nc=f["nc"], mmio=f["mmio"],
                mem_back=1, rob_head=hold_head, extra=BLOCK_ALL,
            )
        pending_nc = pending_mmio = pending_dcache = False
        completed = 0
        wave_done = False
        for cyc in range(600):
            head = base + min(completed, n - 1)
            upd = dict(rob_head_updates(head))
            upd["writeToSbuffer.port0.req.ready"] = 0 if cyc % 5 == 0 else 1
            upd["writeToSbuffer.port1.req.ready"] = 0 if cyc % 4 == 0 else 1
            upd["toUncacheBuffer.req.ready"] = 0 if cyc % 4 == 0 else 1
            upd["writeBack.ready"] = 0 if cyc % 5 == 2 else 1
            upd["toDCache.req.ready"] = 0 if cyc % 3 == 0 else 1
            upd["sbufferCtrl.resp.empty"] = 0 if cyc % 7 == 0 else 1
            if pending_nc:
                upd["toUncacheBuffer.idResp.valid"] = 1
                upd["toUncacheBuffer.idResp.bits.is2lq"] = 0
            elif pending_mmio:
                upd["toUncacheBuffer.resp.valid"] = 1
            if pending_dcache:
                upd["toDCache.resp.valid"] = 1
            s = await d.cycle(upd)
            if pending_nc:
                pending_nc = False
            if pending_mmio:
                pending_mmio = False
            if pending_dcache and s.value("toDCache.resp.ready") == 1:
                pending_dcache = False
            if (s.value("toUncacheBuffer.req.valid") == 1
                    and upd["toUncacheBuffer.req.ready"] == 1):
                if s.value("toUncacheBuffer.req.bits.nc") == 1:
                    pending_nc, pending_mmio = True, False
                else:
                    pending_mmio, pending_nc = True, False
            if (s.value("toDCache.req.valid") == 1
                    and upd["toDCache.req.ready"] == 1):
                pending_dcache = True
            deq_now = read_ptr(s, "sqDeqPtr")
            if deq_now >= base:
                completed = min(deq_now - base, n)
            if (deq_now == target_end and s.value("status.sqEmpty") == 1
                    and not pending_nc and not pending_mmio
                    and not pending_dcache):
                wave_done = True
                break
        assert wave_done, (wave_idx, read_ptr(d.last(), "sqDeqPtr"),
                           d.last().value("status.sqEmpty"))
        expected_writes, expected_uncache, expected_dcache, expected_wb = [], [], [], []
        for f in wave:
            if f["kind"] == "ord":
                expected_writes.append(logical_store_fields(
                    f["vaddr"], f["paddr"], f["data"], f["size"]
                ))
            elif f["kind"] == "zero":
                lf = logical_store_fields(f["vaddr"], f["paddr"], 0, f["size"])
                lf["wline"] = 1
                expected_writes.append(lf)
                expected_wb.append(f["rob_idx"])
            elif f["kind"] in ("nc", "mmio"):
                lf = logical_store_fields(
                    f["vaddr"], f["paddr"], f["data"], f["size"]
                )
                expected_uncache.append({
                    "addr": lf["addr"], "vaddr": f["vaddr"],
                    "mask": lf["mask"] & 0xFF,
                    "data": lf["data"] & ((1 << 64) - 1),
                    "nc": 1 if f["kind"] == "nc" else 0,
                })
                if f["kind"] == "mmio":
                    expected_wb.append(f["rob_idx"])
            else:
                expected_dcache.append({
                    "opcode": (f["fu_op"] >> 1) & 3,
                    "address": f["paddr"],
                })
                expected_wb.append(f["rob_idx"])
        all_w = d.write_fires()
        obs_w = all_w[cursors["write"]:]
        cursors["write"] = len(all_w)
        assert len(obs_w) == len(expected_writes), (wave_idx, len(obs_w), len(expected_writes))
        for ev, exp in zip(obs_w, expected_writes):
            d.compare("M-LEGAL-HISTORY-SETTLE", ev["sample"],
                      write_record_fields(ev["port"], exp))
        all_u = d.uncache_req_fires()
        obs_u = all_u[cursors["uncache"]:]
        cursors["uncache"] = len(all_u)
        assert len(obs_u) == len(expected_uncache)
        for req, exp in zip(obs_u, expected_uncache):
            d.compare("M-LEGAL-HISTORY-SETTLE", req["sample"], {
                "toUncacheBuffer.req.bits.addr": (48, exp["addr"]),
                "toUncacheBuffer.req.bits.vaddr": (50, exp["vaddr"]),
                "toUncacheBuffer.req.bits.mask": (8, exp["mask"]),
                "toUncacheBuffer.req.bits.data": (64, exp["data"]),
                "toUncacheBuffer.req.bits.nc": (1, exp["nc"]),
                "toUncacheBuffer.req.bits.memBackTypeMM": (1, 1),
            })
        all_dc = d.dcache_req_fires()
        obs_dc = all_dc[cursors["dcache"]:]
        cursors["dcache"] = len(all_dc)
        assert len(obs_dc) == len(expected_dcache)
        for req, exp in zip(obs_dc, expected_dcache):
            d.compare("M-LEGAL-HISTORY-SETTLE", req["sample"], {
                "toDCache.req.bits.opcode": (3, exp["opcode"]),
                "toDCache.req.bits.address": (64, exp["address"]),
            })
        all_wb = d.wb_fires()
        obs_wb = all_wb[cursors["wb"]:]
        cursors["wb"] = len(all_wb)
        assert len(obs_wb) == len(expected_wb)
        for ev, exp_rob in zip(obs_wb, expected_wb):
            d.compare("M-LEGAL-HISTORY-SETTLE", ev["sample"], {
                "writeBack.bits.robIdx.value": (8, exp_rob),
            })
        deq_bits_now = sum(ev["bits"] for ev in d.sqdeq_events())
        assert deq_bits_now - cursors["deq_bits"] == n
        cursors["deq_bits"] = deq_bits_now
    settle = {
        "writeToSbuffer.port0.req.ready": 1,
        "writeToSbuffer.port1.req.ready": 1,
        "toUncacheBuffer.req.ready": 1,
        "writeBack.ready": 1,
        "toDCache.req.ready": 1,
        "sbufferCtrl.resp.empty": 1,
    }
    for _ in range(3):
        s = await d.cycle(dict(settle, **rob_head_updates(15)))
    final = d.last()
    assert final.value("status.sqEmpty") == 1
    assert len(d.write_fires()) == 10
    assert len(d.uncache_req_fires()) == 4
    assert len(d.dcache_req_fires()) == 2
    assert len(d.wb_fires()) == 6
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == 16
    d.compare("M-LEGAL-HISTORY-SETTLE", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", 16),
        **ptr_records("physicalUpperSqIdx", (64 + 16) & 0xFF),
    })
    sample_group(d, "FG-CLK-RESET", legal_domain_outcome="settled_once")
    sample_group(d, "FG-CLK-RESET", legal_domain_outcome="outstanding_zero")


@pytest.mark.scenario("S-PERMIT-COMMIT-BOUNDARY")
@pytest.mark.asyncio
async def test_permit_commit_boundary(env):
    d = ScenarioDriver(env)
    await d.reset()
    stores = [
        {"slot": 0, "rob": 1, "vaddr": 0x1000, "paddr": 0x2000,
         "data": 0x1111222233334444, "size": 3},
        {"slot": 1, "rob": 2, "vaddr": 0x1004, "paddr": 0x2004,
         "data": 0x5566778899AABBCC, "size": 2},
        {"slot": 2, "rob": 3, "vaddr": 0x1008, "paddr": 0x2008,
         "data": 0xDEADBEEFCAFEBABE, "size": 2},
        {"slot": 3, "rob": 4, "vaddr": 0x100C, "paddr": 0x200C,
         "data": 0x0102030405060708, "size": 2},
    ]
    await drive_dispatch(
        d,
        [{"lane": i, "rob_idx": s["rob"], "num_ls_elem": 1,
          "end_ptr": i + 1} for i, s in enumerate(stores)],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    for st in stores[:3]:
        await drive_single_store_setup(
            d, **st, rob_head=0, extra=READY_BOTH,
        )
    # Slot3 has address/attributes but no STD data yet.
    await d.cycle(
        sta_updates(0, sq_idx=3, vaddr=stores[3]["vaddr"],
                    paddr=stores[3]["paddr"], size=stores[3]["size"],
                    is_last=1),
        rob_head_updates(0), READY_BOTH,
    )
    await d.cycle(stare_updates(0, is_last=1, mem_back=1),
                  rob_head_updates(0), READY_BOTH)
    for _ in range(6):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(0)))
    # No entry has ROB head permission (head=0 while entries are rob1..4).
    assert d.write_fires() == []
    assert read_ptr(s, "sqDeqPtr") == 0
    d.compare("M-PERMIT-NOWRITE", s, {
        "status.sqEmpty": (1, 0),
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
        "toUncacheBuffer.req.valid": (1, 0),
        **ptr_records("sqDeqPtr", 0),
        **ptr_records("toLoadQueue.stAddrReadySqPtr", 4),
        **ptr_records("toLoadQueue.stDataReadySqPtr", 3),
    })
    # Permit one entry at a time; only the permitted prefix may write.
    for head, expected_count in ((1, 1), (2, 2), (3, 3)):
        s = await wait_deq(
            d, head, head_updates=rob_head_updates(head),
            controls=READY_BOTH, max_cycles=40,
        )
        assert len(d.write_fires()) == expected_count
        s_hold = await d.cycle(dict(READY_BOTH, **rob_head_updates(head)))
        assert len(d.write_fires()) == expected_count
        if head < 3:
            d.compare("M-PERMIT-NOWRITE", s_hold, {
                "status.sqEmpty": (1, 0),
                "writeToSbuffer.port0.req.valid": (1, 0),
                "writeToSbuffer.port1.req.valid": (1, 0),
                **ptr_records("sqDeqPtr", head),
            })
    # Head=4 permits slot3, but it still lacks dataValid and must not write.
    for _ in range(8):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(4)))
    assert len(d.write_fires()) == 3
    assert read_ptr(s, "sqDeqPtr") == 3
    d.compare("M-PERMIT-NOWRITE", s, {
        "status.sqEmpty": (1, 0),
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
        **ptr_records("sqDeqPtr", 3),
    })
    # Supply the missing data: slot3 now writes and releases once.
    await d.cycle(
        std_updates(0, sq_idx=3, data=stores[3]["data"]),
        rob_head_updates(4), READY_BOTH,
    )
    final = await wait_deq(
        d, 4, head_updates=rob_head_updates(4),
        controls=READY_BOTH, max_cycles=40, need_empty=True,
    )
    expected = [
        logical_store_fields(s["vaddr"], s["paddr"], s["data"], s["size"])
        for s in stores
    ]
    observed = compare_write_events(
        d, "M-PERMIT-PREFIX-COMPLETE", expected
    )
    assert len(observed) == 4
    d.compare("M-PERMIT-PREFIX-COMPLETE", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", 4),
        **ptr_records("physicalUpperSqIdx", (64 + 4) & 0xFF),
    })
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == 4
    sample_group(d, "FG-PERMIT", permit_boundary="no_permit_no_write")
    sample_group(d, "FG-PERMIT", permit_boundary="permit_prefix_writes")
    sample_group(d, "FG-PERMIT", permit_commit_outcome="ordered_once")
    sample_group(d, "FG-PERMIT", permit_commit_outcome="no_early_release")


@pytest.mark.scenario("S-PERMIT-SPECIAL")
@pytest.mark.asyncio
async def test_permit_special(env):
    d = ScenarioDriver(env)
    await d.reset()
    special_ctrl = {
        "writeToSbuffer.port0.req.ready": 1,
        "writeToSbuffer.port1.req.ready": 1,
        "toUncacheBuffer.req.ready": 0,
        "writeBack.ready": 0,
        "toDCache.req.ready": 0,
        "sbufferCtrl.resp.empty": 0,
    }
    await drive_dispatch(
        d,
        [{"lane": i, "rob_idx": i, "num_ls_elem": 1, "end_ptr": i + 1}
         for i in range(4)],
        extra=dict(special_ctrl, **rob_head_updates(0)),
    )
    ord_st = {"slot": 0, "rob": 0, "vaddr": 0x1000, "paddr": 0x2000,
              "data": 0x1111222233334444, "size": 3}
    nc_st = {"slot": 1, "rob": 1, "vaddr": 0x1004, "paddr": 0x3004,
             "data": 0xAABBCCDD, "size": 2}
    mmio_st = {"slot": 2, "rob": 2, "vaddr": 0x1008, "paddr": 0x3008,
               "data": 0x55667788, "size": 2}
    cbo_st = {"slot": 3, "rob": 3, "vaddr": 0x100C, "paddr": 0x300C,
              "data": 0, "size": 2}
    await drive_single_store_setup(
        d, **ord_st, rob_head=0, extra=special_ctrl,
    )
    await drive_single_store_setup(
        d, **nc_st, nc=1, mem_back=1, rob_head=0, extra=special_ctrl,
    )
    await drive_single_store_setup(
        d, **mmio_st, mmio=1, mem_back=1, rob_head=0, extra=special_ctrl,
    )
    await drive_single_store_setup(
        d, **cbo_st, fu_op=1, mem_back=1, rob_head=0, extra=special_ctrl,
    )
    # Ordinary slot0 retires/writes while specials are not permitted.
    s = await wait_deq(
        d, 1, head_updates=rob_head_updates(0),
        controls=special_ctrl, max_cycles=40,
    )
    assert len(d.write_fires()) == 1
    assert d.uncache_req_fires() == []
    assert d.dcache_req_fires() == []
    assert d.wb_fires() == []
    d.compare("M-PERMIT-SPECIAL-COMPLETE", d.write_fires()[0]["sample"],
              write_record_fields(d.write_fires()[0]["port"],
                                  logical_store_fields(
                                      ord_st["vaddr"], ord_st["paddr"],
                                      ord_st["data"], ord_st["size"])))
    d.compare("M-PERMIT-SPECIAL-NOEARLY", s, {
        "status.sqEmpty": (1, 0),
        "toUncacheBuffer.req.valid": (1, 0),
        "toDCache.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
        **ptr_records("sqDeqPtr", 1),
    })
    # Permit NC: it may issue its request, but no WB before idResp.
    ctrl_nc = dict(special_ctrl, **{"toUncacheBuffer.req.ready": 1})
    nc_fire = None
    for _ in range(30):
        s = await d.cycle(dict(ctrl_nc, **rob_head_updates(1)))
        if (s.value("toUncacheBuffer.req.valid") == 1
                and ctrl_nc["toUncacheBuffer.req.ready"] == 1):
            nc_fire = s
            break
    assert nc_fire is not None
    assert d.wb_fires() == []
    assert d.dcache_req_fires() == []
    d.compare("M-PERMIT-SPECIAL-WB", nc_fire, {
        "writeBack.valid": (1, 0),
        "toDCache.req.valid": (1, 0),
        "toUncacheBuffer.req.bits.addr": (48, 0x3004),
        "toUncacheBuffer.req.bits.vaddr": (50, 0x1004),
        "toUncacheBuffer.req.bits.nc": (1, 1),
        "toUncacheBuffer.req.bits.memBackTypeMM": (1, 1),
    })
    await d.cycle(dict(
        ctrl_nc, **rob_head_updates(1),
        **{"toUncacheBuffer.idResp.valid": 1,
           "toUncacheBuffer.idResp.bits.is2lq": 0},
    ))
    s = await wait_deq(
        d, 2, head_updates=rob_head_updates(1),
        controls=ctrl_nc, max_cycles=30,
    )
    assert d.wb_fires() == []
    d.compare("M-PERMIT-SPECIAL-NOEARLY", s, {
        "status.sqEmpty": (1, 0),
        "toDCache.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
        **ptr_records("sqDeqPtr", 2),
    })
    # Permit MMIO: request fires, then resp, then held WB, then fire.
    ctrl_mmio = dict(special_ctrl, **{"toUncacheBuffer.req.ready": 1})
    mmio_fire = None
    for _ in range(30):
        s = await d.cycle(dict(ctrl_mmio, **rob_head_updates(2)))
        if (s.value("toUncacheBuffer.req.valid") == 1
                and ctrl_mmio["toUncacheBuffer.req.ready"] == 1):
            mmio_fire = s
            break
    assert mmio_fire is not None
    d.compare("M-PERMIT-SPECIAL-WB", mmio_fire, {
        "writeBack.valid": (1, 0),
        "toDCache.req.valid": (1, 0),
        "toUncacheBuffer.req.bits.addr": (48, 0x3008),
        "toUncacheBuffer.req.bits.vaddr": (50, 0x1008),
        "toUncacheBuffer.req.bits.nc": (1, 0),
        "toUncacheBuffer.req.bits.memBackTypeMM": (1, 1),
    })
    await d.cycle(dict(
        ctrl_mmio, **rob_head_updates(2),
        **{"toUncacheBuffer.resp.valid": 1},
    ))
    wb_held = None
    for _ in range(20):
        s = await d.cycle(dict(ctrl_mmio, **rob_head_updates(2)))
        if s.value("writeBack.valid") == 1:
            wb_held = s
            break
    assert wb_held is not None
    assert d.wb_fires() == []
    d.compare("M-PERMIT-SPECIAL-WB", wb_held, {
        "writeBack.valid": (1, 1),
        "writeBack.bits.robIdx.value": (8, 2),
        "writeBack.bits.exceptionVec_7": (1, 0),
        "writeBack.bits.exceptionVec_19": (1, 0),
    })
    ctrl_mmio_ready = dict(ctrl_mmio, **{"writeBack.ready": 1})
    s = await wait_deq(
        d, 3, head_updates=rob_head_updates(2),
        controls=ctrl_mmio_ready, max_cycles=30,
    )
    wbs = d.wb_fires()
    assert len(wbs) == 1 and wbs[0]["rob_value"] == 2
    d.compare("M-PERMIT-SPECIAL-WB", wbs[0]["sample"], {
        "writeBack.valid": (1, 1),
        "writeBack.bits.robIdx.value": (8, 2),
    })
    # Permit CBO: flush/DCache req/resp/WB; no WB before DCache resp.
    ctrl_cbo = dict(special_ctrl, **{
        "sbufferCtrl.resp.empty": 1,
        "toDCache.req.ready": 1,
        "writeBack.ready": 0,
    })
    dc_fire = None
    for _ in range(30):
        s = await d.cycle(dict(ctrl_cbo, **rob_head_updates(3)))
        if (s.value("toDCache.req.valid") == 1
                and ctrl_cbo["toDCache.req.ready"] == 1):
            dc_fire = s
            break
    assert dc_fire is not None
    assert len(d.wb_fires()) == 1
    d.compare("M-PERMIT-SPECIAL-WB", dc_fire, {
        "writeBack.valid": (1, 0),
        "toDCache.req.bits.opcode": (3, 0),
        "toDCache.req.bits.address": (64, 0x300C),
    })
    await d.cycle(dict(
        ctrl_cbo, **rob_head_updates(3),
        **{"toDCache.resp.valid": 1},
    ))
    wb_cbo = None
    for _ in range(20):
        s = await d.cycle(dict(ctrl_cbo, **rob_head_updates(3)))
        if s.value("writeBack.valid") == 1:
            wb_cbo = s
            break
    assert wb_cbo is not None
    assert len(d.wb_fires()) == 1
    d.compare("M-PERMIT-SPECIAL-WB", wb_cbo, {
        "writeBack.valid": (1, 1),
        "writeBack.bits.robIdx.value": (8, 3),
        "writeBack.bits.exceptionVec_7": (1, 0),
        "writeBack.bits.exceptionVec_19": (1, 0),
    })
    ctrl_cbo_ready = dict(ctrl_cbo, **{"writeBack.ready": 1})
    final = await wait_deq(
        d, 4, head_updates=rob_head_updates(3),
        controls=ctrl_cbo_ready, max_cycles=30, need_empty=True,
    )
    wbs = d.wb_fires()
    assert len(wbs) == 2 and [w["rob_value"] for w in wbs] == [2, 3]
    d.compare("M-PERMIT-SPECIAL-WB", wbs[1]["sample"], {
        "writeBack.valid": (1, 1),
        "writeBack.bits.robIdx.value": (8, 3),
    })
    assert len(d.write_fires()) == 1
    assert len(d.uncache_req_fires()) == 2
    assert len(d.dcache_req_fires()) == 1
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == 4
    d.compare("M-PERMIT-SPECIAL-COMPLETE", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", 4),
        **ptr_records("physicalUpperSqIdx", (64 + 4) & 0xFF),
    })
    sample_group(d, "FG-PERMIT", special_permit_order="ordinary_writes_under_permit")
    sample_group(d, "FG-PERMIT", special_permit_order="special_waits_head_permit")
    sample_group(d, "FG-PERMIT", special_permit_order="special_wb_after_response")
    sample_group(d, "FG-PERMIT", special_complete="mixed_complete_once")



@pytest.mark.scenario("S-READY-STA-WRITE")
@pytest.mark.asyncio
async def test_ready_sta_write(env):
    d = ScenarioDriver(env)
    await d.reset()
    data_a = 0x1111222233334444
    data_b = 0x5566778899AABBCC
    data_c = 0xDEADBEEFCAFEBABE
    data_d = 0x1234567890ABCDEF
    await drive_dispatch(
        d,
        [{"lane": i, "rob_idx": i, "num_ls_elem": 1, "end_ptr": i + 1}
         for i in range(4)],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    # Cycle A: port0 normal slot0, port1 tlbMiss slot1.
    await d.cycle(
        sta_updates(0, sq_idx=0, vaddr=0x1000, paddr=0x2000, size=3,
                    is_last=1, tlb_miss=0),
        std_updates(0, sq_idx=0, data=data_a),
        sta_updates(1, sq_idx=1, vaddr=0x1004, paddr=0x2004, size=2,
                    is_last=1, tlb_miss=1),
        std_updates(1, sq_idx=1, data=data_b),
        rob_head_updates(0), READY_BOTH,
    )
    # Cycle B: port0 slot2 isLastRequest=0, port1 slot3 CBO.zero;
    # storeAddrInRe pairs with cycle A (slots0/1).
    await d.cycle(
        sta_updates(0, sq_idx=2, vaddr=0x1008, paddr=0x2008, size=2,
                    is_last=0, tlb_miss=0),
        std_updates(0, sq_idx=2, data=data_c),
        sta_updates(1, sq_idx=3, vaddr=0x100C, paddr=0x200C, size=2,
                    is_last=1, tlb_miss=0, fu_op=7),
        # Legal CBO.zero producer supplies zero data for the zero store.
        std_updates(1, sq_idx=3, data=0),
        stare_updates(0, is_last=1, mem_back=1),
        stare_updates(1, is_last=1, mem_back=1),
        rob_head_updates(0), READY_BOTH,
    )
    # Cycle C: storeAddrInRe pairs with cycle B.
    await d.cycle(
        stare_updates(0, is_last=0, mem_back=1),
        stare_updates(1, is_last=1, mem_back=1),
        rob_head_updates(0), READY_BOTH,
    )
    await wait_deq(d, 1, head_updates=rob_head_updates(0),
                   controls=READY_BOTH, max_cycles=40)
    assert len(d.write_fires()) == 1
    # Head=1 commits slot1 but tlbMiss kept addrValid low: no write.
    for _ in range(6):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(1)))
    assert len(d.write_fires()) == 1
    assert read_ptr(s, "sqDeqPtr") == 1
    d.compare("M-READY-STA-TLBMISS", s, {
        "status.sqEmpty": (1, 0),
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
        **ptr_records("sqDeqPtr", 1),
        **ptr_records("toLoadQueue.stAddrReadySqPtr", 1),
    })
    # Retry slot1 with tlbMiss=0: now ready and writes once.
    await d.cycle(
        sta_updates(1, sq_idx=1, vaddr=0x1004, paddr=0x2004, size=2,
                    is_last=1, tlb_miss=0),
        rob_head_updates(1), READY_BOTH,
    )
    await d.cycle(stare_updates(1, is_last=1, mem_back=1),
                  rob_head_updates(1), READY_BOTH)
    await wait_deq(d, 2, head_updates=rob_head_updates(1),
                   controls=READY_BOTH, max_cycles=40)
    assert len(d.write_fires()) == 2
    # Head=2 commits slot2 but isLastRequest=0 kept addrValid low.
    for _ in range(6):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(2)))
    assert len(d.write_fires()) == 2
    assert read_ptr(s, "sqDeqPtr") == 2
    d.compare("M-READY-STA-TLBMISS", s, {
        "status.sqEmpty": (1, 0),
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
        **ptr_records("sqDeqPtr", 2),
        **ptr_records("toLoadQueue.stAddrReadySqPtr", 2),
    })
    # Retry slot2 with isLastRequest=1: now ready and writes once.
    await d.cycle(
        sta_updates(0, sq_idx=2, vaddr=0x1008, paddr=0x2008, size=2,
                    is_last=1, tlb_miss=0),
        rob_head_updates(2), READY_BOTH,
    )
    await d.cycle(stare_updates(0, is_last=1, mem_back=1),
                  rob_head_updates(2), READY_BOTH)
    await wait_deq(d, 3, head_updates=rob_head_updates(2),
                   controls=READY_BOTH, max_cycles=40)
    assert len(d.write_fires()) == 3
    # Head=3 commits slot3 CBO.zero; flush/WB controls let it complete.
    ctrl_zero = dict(READY_BOTH, **{
        "sbufferCtrl.resp.empty": 1,
        "writeBack.ready": 1,
        "toDCache.req.ready": 0,
    })
    final = await wait_deq(
        d, 4, head_updates=rob_head_updates(3),
        controls=ctrl_zero, max_cycles=80, need_empty=True,
    )
    assert len(d.dcache_req_fires()) == 0
    expected = [
        logical_store_fields(0x1000, 0x2000, data_a, 3),
        logical_store_fields(0x1004, 0x2004, data_b, 2),
        logical_store_fields(0x1008, 0x2008, data_c, 2),
        logical_store_fields(0x100C, 0x200C, 0, 2),
    ]
    expected[3]["wline"] = 1
    observed = compare_write_events(d, "M-READY-STA-DATA", expected)
    assert len(observed) == 4
    d.compare("M-READY-STA-DATA", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", 4),
        **ptr_records("physicalUpperSqIdx", (64 + 4) & 0xFF),
    })
    sample_group(d, "FG-READY", sta_outcome="addr_valid_set")
    sample_group(d, "FG-READY", sta_outcome="tlb_miss_no_addr_valid")
    sample_group(d, "FG-READY", sta_outcome="last_request_zero_no_addr_valid")
    sample_group(d, "FG-READY", sta_write="std_data_written")
    sample_group(d, "FG-READY", sta_write="cbo_zero_all_zero")


@pytest.mark.scenario("S-READY-STA-ATTR")
@pytest.mark.asyncio
async def test_ready_sta_attr(env):
    # ---- M-READY-STA-RE-PAIR: nc/mmio/memBackTypeMM paired attrs ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1},
            {"lane": 1, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2},
        ],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    ctrl_uc = {
        "writeToSbuffer.port0.req.ready": 1,
        "writeToSbuffer.port1.req.ready": 1,
        "toUncacheBuffer.req.ready": 1,
        "writeBack.ready": 1,
        "toDCache.req.ready": 0,
        "sbufferCtrl.resp.empty": 0,
    }
    # Slot0 NC pair.
    await d.cycle(
        sta_updates(0, sq_idx=0, vaddr=0x1000, paddr=0x3000, size=2,
                    is_last=1, tlb_miss=0),
        std_updates(0, sq_idx=0, data=0xAABBCCDD),
        rob_head_updates(0), READY_BOTH,
    )
    await d.cycle(stare_updates(0, is_last=1, nc=1, mmio=0, mem_back=1),
                  rob_head_updates(0), READY_BOTH)
    nc_req = None
    for _ in range(30):
        s = await d.cycle(dict(ctrl_uc, **rob_head_updates(0)))
        if s.value("toUncacheBuffer.req.valid") == 1:
            nc_req = s
            break
    assert nc_req is not None
    d.compare("M-READY-STA-RE-PAIR", nc_req, {
        "toUncacheBuffer.req.bits.addr": (48, 0x3000),
        "toUncacheBuffer.req.bits.vaddr": (50, 0x1000),
        "toUncacheBuffer.req.bits.nc": (1, 1),
        "toUncacheBuffer.req.bits.memBackTypeMM": (1, 1),
    })
    await d.cycle(dict(
        ctrl_uc, **rob_head_updates(0),
        **{"toUncacheBuffer.idResp.valid": 1,
           "toUncacheBuffer.idResp.bits.is2lq": 0},
    ))
    await wait_deq(d, 1, head_updates=rob_head_updates(0),
                   controls=ctrl_uc, max_cycles=30)
    # Slot1 MMIO pair.
    await d.cycle(
        sta_updates(0, sq_idx=1, vaddr=0x1004, paddr=0x3004, size=2,
                    is_last=1, tlb_miss=0),
        std_updates(0, sq_idx=1, data=0x55667788),
        rob_head_updates(0), READY_BOTH,
    )
    await d.cycle(stare_updates(0, is_last=1, nc=0, mmio=1, mem_back=1),
                  rob_head_updates(0), READY_BOTH)
    mmio_req = None
    for _ in range(30):
        s = await d.cycle(dict(ctrl_uc, **rob_head_updates(1)))
        if s.value("toUncacheBuffer.req.valid") == 1:
            mmio_req = s
            break
    assert mmio_req is not None
    d.compare("M-READY-STA-RE-PAIR", mmio_req, {
        "toUncacheBuffer.req.bits.addr": (48, 0x3004),
        "toUncacheBuffer.req.bits.vaddr": (50, 0x1004),
        "toUncacheBuffer.req.bits.nc": (1, 0),
        "toUncacheBuffer.req.bits.memBackTypeMM": (1, 1),
    })
    await d.cycle(dict(
        ctrl_uc, **rob_head_updates(1),
        **{"toUncacheBuffer.resp.valid": 1},
    ))
    final = await wait_deq(d, 2, head_updates=rob_head_updates(1),
                           controls=ctrl_uc, max_cycles=40,
                           need_empty=True)
    wbs = d.wb_fires()
    assert len(wbs) == 1 and wbs[0]["rob_value"] == 1
    d.compare("M-READY-STA-RE-PAIR", wbs[0]["sample"], {
        "writeBack.valid": (1, 1),
        "writeBack.bits.robIdx.value": (8, 1),
    })
    assert d.write_fires() == []
    sample_group(d, "FG-READY", sta_write="re_attr_paired")

    # hasException=1 suppresses side effects.
    d2 = ScenarioDriver(env)
    await d2.reset()
    await drive_dispatch(
        d2,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    await drive_single_store_setup(
        d2, slot=0, rob=0, vaddr=0x1000, paddr=0x2000,
        data=0xAABBCCDD, size=2, has_exc=1, rob_head=0, extra=READY_BOTH,
    )
    for _ in range(10):
        s = await d2.cycle(dict(READY_BOTH, **rob_head_updates(0)))
    assert d2.write_fires() == []
    # A compliant DUT reports a hasException item through writeBack/
    # exceptionInfo (CK-SPECIAL-EXC); absence of that report is the subject of
    # the dedicated S-SPECIAL-EXC-ITEM tests, so this attribute check only
    # asserts the required absence of write side effects.
    d2.compare("M-READY-STA-RE-PAIR", s, {
        "status.sqEmpty": (1, 0),
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
        "toUncacheBuffer.req.valid": (1, 0),
        "toDCache.req.valid": (1, 0),
        **ptr_records("sqDeqPtr", 0),
    })
    # storeAddrInRe.isLastRequest=0 does not complete pairing.
    d3 = ScenarioDriver(env)
    await d3.reset()
    await drive_dispatch(
        d3,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    await d3.cycle(
        sta_updates(0, sq_idx=0, vaddr=0x1000, paddr=0x2000, size=2,
                    is_last=1, tlb_miss=0),
        std_updates(0, sq_idx=0, data=0x11223344),
        rob_head_updates(0), READY_BOTH,
    )
    await d3.cycle(stare_updates(0, is_last=0, nc=1, mmio=0, mem_back=1),
                   rob_head_updates(0), READY_BOTH)
    for _ in range(10):
        s = await d3.cycle(dict(
            READY_BOTH, **rob_head_updates(0),
            **{"toUncacheBuffer.req.ready": 1},
        ))
    assert d3.write_fires() == []
    assert d3.uncache_req_fires() == []
    d3.compare("M-READY-STA-RE-PAIR", s, {
        "status.sqEmpty": (1, 0),
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
        "toUncacheBuffer.req.valid": (1, 0),
        **ptr_records("sqDeqPtr", 0),
    })

    # ---- M-READY-STA-ATTR: cross16Byte in forward and write ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    vaddr, paddr, data, size = 0x100E, 0x200E, 0xAABBCCDD, 2
    base = dict(BLOCK_ALL, **rob_head_updates(0))
    await d.cycle(
        sta_updates(0, sq_idx=0, vaddr=vaddr, paddr=paddr, size=size,
                    is_unalign=1, cross16=1, is_last=0),
        std_updates(0, sq_idx=0, data=data), base,
    )
    await d.cycle(
        sta_updates(0, sq_idx=0, vaddr=vaddr, paddr=paddr, size=size,
                    is_unalign=1, cross16=1, is_last=1),
        base,
    )
    await d.cycle(stare_updates(0, is_last=1, mem_back=1), base)
    for load_v, load_p in ((0x100E, 0x200E), (0x1010, 0x2010)):
        resp = await fw_query(
            d, vaddr=load_v, paddr=load_p, sq_idx=1, size=2, base=base,
        )
        mask, exp_data = expected_forward_hit(vaddr, data, size, load_v, 2)
        d.compare("M-READY-STA-ATTR", resp, fw_response_records(
            0, mask, exp_data,
            forward_invalid=0, match_invalid=0,
            data_invalid=0, addr_invalid=0,
        ))
    final = await wait_deq(d, 1, head_updates=rob_head_updates(0),
                           controls=READY_BOTH, max_cycles=60,
                           need_empty=True)
    segs = split16_segments(vaddr, paddr, data, size)
    observed = compare_write_events(d, "M-READY-STA-ATTR", segs)
    assert len(observed) == 2
    assert final.value("status.sqEmpty") == 1
    sample_group(d, "FG-READY", sta_attr="cross16_attr")

    # ---- M-READY-STA-ATTR: CBO zero vs clean category attrs ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1},
            {"lane": 1, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2},
        ],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    ctrl_cbo = dict(READY_BOTH, **{
        "sbufferCtrl.resp.empty": 1,
        "toDCache.req.ready": 1,
        "writeBack.ready": 1,
    })
    await drive_single_store_setup(
        d, slot=0, rob=0, vaddr=0x1000, paddr=0x2000, data=0,
        size=2, fu_op=7, rob_head=0, extra=ctrl_cbo,
    )
    await drive_single_store_setup(
        d, slot=1, rob=1, vaddr=0x1010, paddr=0x2010, data=0,
        size=2, fu_op=1, rob_head=0, extra=ctrl_cbo,
    )
    await wait_deq(d, 1, head_updates=rob_head_updates(0),
                   controls=ctrl_cbo, max_cycles=60)
    assert len(d.dcache_req_fires()) == 0
    dc_req = None
    for _ in range(40):
        s = await d.cycle(dict(ctrl_cbo, **rob_head_updates(1)))
        if s.value("toDCache.req.valid") == 1:
            dc_req = s
            break
    assert dc_req is not None
    d.compare("M-READY-STA-ATTR", dc_req, {
        "toDCache.req.bits.opcode": (3, 0),
        "toDCache.req.bits.address": (64, 0x2010),
    })
    await d.cycle(dict(
        ctrl_cbo, **rob_head_updates(1),
        **{"toDCache.resp.valid": 1},
    ))
    await wait_deq(d, 2, head_updates=rob_head_updates(1),
                   controls=ctrl_cbo, max_cycles=40, need_empty=True)
    zero_expected = logical_store_fields(0x1000, 0x2000, 0, 2)
    zero_expected["wline"] = 1
    observed = compare_write_events(
        d, "M-READY-STA-ATTR", [zero_expected]
    )
    assert len(observed) == 1
    assert len(d.wb_fires()) == 2
    sample_group(d, "FG-READY", sta_attr="is_cbo_attr")

    # ---- M-READY-STA-ATTR: same-slot retry keeps state and completes once ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    await d.cycle(
        sta_updates(0, sq_idx=0, vaddr=0x1000, paddr=0x2000, size=2,
                    is_last=1, tlb_miss=1),
        std_updates(0, sq_idx=0, data=0xCAFEBABE),
        rob_head_updates(0), READY_BOTH,
    )
    await d.cycle(stare_updates(0, is_last=1, mem_back=1),
                  rob_head_updates(0), READY_BOTH)
    for _ in range(5):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(0)))
    assert d.write_fires() == []
    assert read_ptr(s, "sqDeqPtr") == 0
    await d.cycle(
        sta_updates(0, sq_idx=0, vaddr=0x1000, paddr=0x2000, size=2,
                    is_last=1, tlb_miss=0),
        std_updates(0, sq_idx=0, data=0xCAFEBABE),
        rob_head_updates(0), READY_BOTH,
    )
    await d.cycle(stare_updates(0, is_last=1, mem_back=1),
                  rob_head_updates(0), READY_BOTH)
    await wait_deq(d, 1, head_updates=rob_head_updates(0),
                   controls=READY_BOTH, max_cycles=40, need_empty=True)
    observed = compare_write_events(d, "M-READY-STA-ATTR", [
        logical_store_fields(0x1000, 0x2000, 0xCAFEBABE, 2)
    ])
    assert len(observed) == 1
    sample_group(d, "FG-READY", sta_attr="retry_same_slot")


def ready_vec_records(prefix: str, expected_bits: int) -> dict:
    return {
        f"toLoadQueue.{prefix}.v{k}": (1, (expected_bits >> k) & 1)
        for k in range(64)
    }


@pytest.mark.scenario("S-READY-VEC-HOLE")
@pytest.mark.asyncio
async def test_ready_vec_hole(env):
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": i, "rob_idx": i, "num_ls_elem": 1, "end_ptr": i + 1}
         for i in range(4)],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    hold = dict(BLOCK_ALL, **rob_head_updates(0))
    # Slot0 STA/STD at T; ready vec/ptr reflect it two cycles later.
    await d.cycle(
        sta_updates(0, sq_idx=0, vaddr=0x1000, paddr=0x2000, size=2),
        std_updates(0, sq_idx=0, data=0x1111),
        hold,
    )
    p1 = await d.cycle(hold)
    p2 = await d.cycle(hold)
    assert read_ptr(p1, "toLoadQueue.stAddrReadySqPtr") == 0
    assert read_ptr(p2, "toLoadQueue.stAddrReadySqPtr") == 1
    d.compare("M-READY-VEC-BITMAP-PHASE", p1, {
        **ready_vec_records("stAddrReadyVec", 0),
        **ready_vec_records("stDataReadyVec", 0),
        **ptr_records("toLoadQueue.stAddrReadySqPtr", 0),
        **ptr_records("toLoadQueue.stDataReadySqPtr", 0),
    })
    d.compare("M-READY-VEC-BITMAP-PHASE", p2, {
        **ready_vec_records("stAddrReadyVec", 0b0001),
        **ready_vec_records("stDataReadyVec", 0b0001),
        **ptr_records("toLoadQueue.stAddrReadySqPtr", 1),
        **ptr_records("toLoadQueue.stDataReadySqPtr", 1),
    })
    sample_group(d, "FG-READY", ready_bitmap_phase="bitmap_one_cycle_phase")
    # Slots2 and3 ready; slot1 remains a hole.
    for slot in (2, 3):
        await drive_single_store_setup(
            d, slot=slot, rob=slot, vaddr=0x1000 + slot * 0x10,
            paddr=0x2000 + slot * 0x10, data=0x1111 * (slot + 1),
            size=2, rob_head=0, extra=BLOCK_ALL,
        )
    for _ in range(2):
        s_hole = await d.cycle(hold)
    d.compare("M-READY-VEC-HOLE", s_hole, {
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 0),
        **ptr_records("toLoadQueue.stAddrReadySqPtr", 1),
        **ptr_records("toLoadQueue.stDataReadySqPtr", 1),
        **ready_vec_records("stAddrReadyVec", 0b1101),
        **ready_vec_records("stDataReadyVec", 0b1101),
    })
    sample_group(d, "FG-READY", ready_hole="hole_blocks_prefix")
    # Fill the hole: phase sample keeps old bitmap, next sample advances to 4.
    await d.cycle(
        sta_updates(0, sq_idx=1, vaddr=0x1010, paddr=0x2010, size=2),
        std_updates(0, sq_idx=1, data=0x2222),
        hold,
    )
    u1 = await d.cycle(hold)
    u2 = await d.cycle(hold)
    d.compare("M-READY-VEC-BITMAP-PHASE", u1, {
        **ready_vec_records("stAddrReadyVec", 0b1101),
        **ready_vec_records("stDataReadyVec", 0b1101),
        **ptr_records("toLoadQueue.stAddrReadySqPtr", 1),
        **ptr_records("toLoadQueue.stDataReadySqPtr", 1),
    })
    d.compare("M-READY-VEC-HOLE", u2, {
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 0),
        **ptr_records("toLoadQueue.stAddrReadySqPtr", 4),
        **ptr_records("toLoadQueue.stDataReadySqPtr", 4),
        **ready_vec_records("stAddrReadyVec", 0b1111),
        **ready_vec_records("stDataReadyVec", 0b1111),
    })
    sample_group(d, "FG-READY", ready_hole="fill_hole_advances")

    # ---- M-READY-VEC-WRAP: 64-slot window wrap and new generation ----
    d2 = ScenarioDriver(env)
    await d2.reset()
    for wave in range(8):
        lanes = [
            {"lane": lane, "rob_idx": 0, "num_ls_elem": 1,
             "end_ptr": wave * 8 + lane + 1}
            for lane in range(8)
        ]
        await drive_dispatch(
            d2, lanes, extra=dict(BLOCK_ALL, **rob_head_updates(0)),
        )
    for slot in range(64):
        await drive_single_store_setup(
            d2, slot=slot, rob=0, vaddr=0x10000 + slot * 0x10,
            paddr=0x20000 + slot * 0x10, data=0x1000 + slot, size=2,
            rob_head=0, extra=BLOCK_ALL,
        )
    for _ in range(2):
        s = await d2.cycle(dict(BLOCK_ALL, **rob_head_updates(0)))
    assert read_ptr(s, "toLoadQueue.stAddrReadySqPtr") == 64
    assert read_ptr(s, "toLoadQueue.stDataReadySqPtr") == 64
    for _ in range(300):
        s = await d2.cycle(dict(READY_BOTH, **rob_head_updates(0)))
        if read_ptr(s, "sqDeqPtr") == 64 and s.value("status.sqEmpty") == 1:
            break
    assert read_ptr(s, "sqDeqPtr") == 64
    assert s.value("status.sqEmpty") == 1
    await drive_dispatch(
        d2,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 65},
            {"lane": 1, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 66},
        ],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    await drive_single_store_setup(
        d2, slot=0, rob=0, vaddr=0x11000, paddr=0x21000,
        data=0xAAAA, size=2, rob_head=0, extra=BLOCK_ALL,
    )
    await drive_single_store_setup(
        d2, slot=1, rob=0, vaddr=0x11010, paddr=0x21010,
        data=0xBBBB, size=2, rob_head=0, extra=BLOCK_ALL,
    )
    for _ in range(2):
        s = await d2.cycle(dict(BLOCK_ALL, **rob_head_updates(0)))
    addr_rdy = read_ptr(s, "toLoadQueue.stAddrReadySqPtr")
    data_rdy = read_ptr(s, "toLoadQueue.stDataReadySqPtr")
    deq = read_ptr(s, "sqDeqPtr")
    upper = read_ptr(s, "physicalUpperSqIdx")
    assert addr_rdy == 66 and data_rdy == 66
    assert deq == 64 and upper == 128
    assert deq <= addr_rdy <= upper
    assert deq <= data_rdy <= upper
    d2.compare("M-READY-VEC-WRAP", s, {
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 64),
        **ptr_records("physicalUpperSqIdx", 128),
        **ptr_records("toLoadQueue.stAddrReadySqPtr", 66),
        **ptr_records("toLoadQueue.stDataReadySqPtr", 66),
    })
    sample_group(d2, "FG-READY", ready_hole="wrap_physical_window")
    sample_group(d2, "FG-READY", ready_ptr_bounds="not_above_upper")
    sample_group(d2, "FG-READY", ready_ptr_bounds="not_below_deq")


@pytest.mark.scenario("S-RECOVER-PROTO-TRANSITION")
@pytest.mark.asyncio
async def test_recover_proto_transition(env):
    # ---- Single redirect: winning tail after surviving prefix ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": i, "rob_idx": i, "num_ls_elem": 1, "end_ptr": i + 1}
         for i in range(4)],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    await d.cycle(dict(
        BLOCK_ALL, **rob_head_updates(0),
        **redirect_updates(level=0, rob_idx=1),
    ))
    saw_stall = False
    ptr_seen = []
    recovered = False
    final_recover = None
    for _ in range(15):
        s = await d.cycle(dict(BLOCK_ALL, **rob_head_updates(0)))
        stall = s.value("toLsqEnqCtrl.sqRecoverStall")
        ptr_v = s.value("toLsqEnqCtrl.sqRedirectPtr.valid")
        if stall == 1:
            saw_stall = True
        if ptr_v == 1:
            assert stall == 1
            val = read_ptr(s, "toLsqEnqCtrl.sqRedirectPtr.bits")
            ptr_seen.append(val)
            d.compare("M-RECOVER-STALL-PTR", s, {
                "toLsqEnqCtrl.sqRecoverStall": (1, 1),
                "toLsqEnqCtrl.sqRedirectPtr.valid": (1, 1),
                **ptr_records("toLsqEnqCtrl.sqRedirectPtr.bits", 2),
            })
            d.compare("M-RECOVER-WIN-TAIL", s, {
                "toLsqEnqCtrl.sqRecoverStall": (1, 1),
                "toLsqEnqCtrl.sqRedirectPtr.valid": (1, 1),
                **ptr_records("toLsqEnqCtrl.sqRedirectPtr.bits", 2),
            })
        if saw_stall and stall == 0 and ptr_v == 0:
            recovered = True
            final_recover = s
            break
    assert recovered and saw_stall and ptr_seen == [2]
    d.compare("M-RECOVER-WIN-TAIL", final_recover, {
        "toLsqEnqCtrl.sqRecoverStall": (1, 0),
        "toLsqEnqCtrl.sqRedirectPtr.valid": (1, 0),
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 0),
    })
    sample_group(d, "FG-RECOVER", recover_proto="redirect_ptr_valid_tail")
    sample_group(d, "FG-RECOVER", recover_proto="stall_with_redirect_ptr")
    sample_group(d, "FG-RECOVER", recover_proto="stall_drops_after_recovery")
    sample_group(d, "FG-RECOVER", redirect_context="redirect_middle")

    # ---- Consecutive redirects restart/hold recovery without losing events ----
    d2 = ScenarioDriver(env)
    await d2.reset()
    await drive_dispatch(
        d2,
        [{"lane": i, "rob_idx": i, "num_ls_elem": 1, "end_ptr": i + 1}
         for i in range(4)],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    await d2.cycle(dict(
        BLOCK_ALL, **rob_head_updates(0),
        **redirect_updates(level=0, rob_idx=2),
    ))
    await d2.cycle(dict(
        BLOCK_ALL, **rob_head_updates(0),
        **redirect_updates(level=0, rob_idx=0),
    ))
    saw_high = False
    ptr_vals = []
    recovered2 = False
    final_consec = None
    for _ in range(15):
        s = await d2.cycle(dict(BLOCK_ALL, **rob_head_updates(0)))
        stall = s.value("toLsqEnqCtrl.sqRecoverStall")
        ptr_v = s.value("toLsqEnqCtrl.sqRedirectPtr.valid")
        if stall == 1:
            saw_high = True
        if ptr_v == 1:
            assert stall == 1
            val = read_ptr(s, "toLsqEnqCtrl.sqRedirectPtr.bits")
            ptr_vals.append(val)
            d2.compare("M-RECOVER-CONSECUTIVE", s, {
                "toLsqEnqCtrl.sqRecoverStall": (1, 1),
                "toLsqEnqCtrl.sqRedirectPtr.valid": (1, 1),
                **ptr_records("toLsqEnqCtrl.sqRedirectPtr.bits", val),
            })
        if saw_high and stall == 0 and ptr_v == 0:
            recovered2 = True
            final_consec = s
            break
    assert recovered2 and saw_high and ptr_vals == [3, 1]
    d2.compare("M-RECOVER-CONSECUTIVE", final_consec, {
        "toLsqEnqCtrl.sqRecoverStall": (1, 0),
        "toLsqEnqCtrl.sqRedirectPtr.valid": (1, 0),
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 0),
    })
    sample_group(d2, "FG-RECOVER", recover_proto="consecutive_redirect")
    sample_group(d2, "FG-RECOVER", redirect_context="redirect_tail")
    sample_group(d2, "FG-RECOVER", redirect_context="redirect_head")
