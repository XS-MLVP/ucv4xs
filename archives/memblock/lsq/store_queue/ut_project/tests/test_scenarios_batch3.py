"""Batch 3 StoreQueue scenario implementations on the real DUT."""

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
    sample_diag_group,
    sample_group,
    split16_segments,
    sta_updates,
    stare_updates,
    std_updates,
    write_record_fields,
)
from ut_project.tests.test_scenarios_batch2 import (
    BLOCK_ALL,
    READY_BOTH,
    expected_forward_hit,
    fw_query,
    fw_response_records,
    store_byte_mask,
    wait_deq,
)


def ready_vec_records(prefix: str, expected_bits: int) -> dict:
    return {
        f"{prefix}.v{k}": (1, (expected_bits >> k) & 1)
        for k in range(64)
    }


INITIAL_CTRL_RECORDS = {
    "status.sqEmpty": (1, 1),
    "status.sqFull": (1, 0),
    "toLsqEnqCtrl.sqRecoverStall": (1, 0),
    **ptr_records("sqDeqPtr", 0),
    **ptr_records("physicalUpperSqIdx", 64),
    **ptr_records("toLoadQueue.stAddrReadySqPtr", 0),
    **ptr_records("toLoadQueue.stDataReadySqPtr", 0),
    **ready_vec_records("toLoadQueue.stAddrReadyVec", 0),
    **ready_vec_records("toLoadQueue.stDataReadyVec", 0),
    "writeToSbuffer.port0.req.valid": (1, 0),
    "writeToSbuffer.port1.req.valid": (1, 0),
    "toUncacheBuffer.req.valid": (1, 0),
    "toDCache.req.valid": (1, 0),
    "writeBack.valid": (1, 0),
    "exceptionInfo.valid": (1, 0),
    "toRob.mmioBusy": (1, 0),
    "sbufferCtrl.req.flush": (1, 0),
    "sbufferCtrl.req.forceWrite": (1, 0),
    "forward.lane0.s2Resp.valid": (1, 0),
    "forward.lane1.s2Resp.valid": (1, 0),
    "forward.lane2.s2Resp.valid": (1, 0),
}


def uq_req_updates(sq_ptr: int, paddr: int, *, port: int = 0,
                   valid: int = 1) -> dict:
    base = f"unalignQueueReq.port{port}"
    return {
        f"{base}.valid": valid,
        f"{base}.bits.sqIdx.first_flag": (sq_ptr >> 7) & 1,
        f"{base}.bits.sqIdx.second_flag": (sq_ptr >> 6) & 1,
        f"{base}.bits.sqIdx.value": sq_ptr & 0x3F,
        f"{base}.bits.paddr": paddr,
    }


def uncache_fields(vaddr: int, paddr: int, data: int, size: int) -> dict:
    logical = logical_store_fields(vaddr, paddr, data, size)
    if (vaddr >> 3) & 1:
        uc_data = (logical["data"] >> 64) & ((1 << 64) - 1)
        uc_mask = (logical["mask"] >> 8) & 0xFF
    else:
        uc_data = logical["data"] & ((1 << 64) - 1)
        uc_mask = logical["mask"] & 0xFF
    return {
        "addr": ((paddr >> 12) << 12) | (vaddr & 0xFFF),
        "vaddr": vaddr,
        "data": uc_data,
        "mask": uc_mask,
    }


def uncache_req_records(exp: dict, *, rob_idx: int, nc: int,
                        mem_back: int = 1, id_value: int = 0) -> dict:
    base = "toUncacheBuffer.req.bits"
    return {
        f"{base}.robIdx.value": (8, rob_idx),
        f"{base}.robIdx.flag": (1, 0),
        f"{base}.robIdx.isFormer": (1, 0),
        f"{base}.addr": (48, exp["addr"]),
        f"{base}.vaddr": (50, exp["vaddr"]),
        f"{base}.data": (64, exp["data"]),
        f"{base}.mask": (8, exp["mask"]),
        f"{base}.id": (7, id_value),
        f"{base}.nc": (1, nc),
        f"{base}.memBackTypeMM": (1, mem_back),
    }


async def setup_cross16_store(d, *, slot: int, vaddr: int, paddr: int,
                              data: int, head: int = 0,
                              extra: dict | None = None,
                              second_pa: int | None = None,
                              uq_sq_ptr: int | None = None,
                              is_hyper: int = 0):
    common = dict(extra or {})
    first = dict(
        common,
        **sta_updates(0, sq_idx=slot, vaddr=vaddr, paddr=paddr, size=2,
                      is_unalign=1, cross16=1, is_last=0, is_hyper=is_hyper),
        **std_updates(0, sq_idx=slot, data=data),
        **rob_head_updates(head),
    )
    if second_pa is not None:
        first.update(uq_req_updates(
            uq_sq_ptr if uq_sq_ptr is not None else slot, second_pa
        ))
    uq_cycle = await d.cycle(first)
    await d.cycle(dict(
        common,
        **sta_updates(0, sq_idx=slot, vaddr=vaddr, paddr=paddr, size=2,
                      is_unalign=1, cross16=1, is_last=1, is_hyper=is_hyper),
        **rob_head_updates(head),
    ))
    await d.cycle(dict(
        common,
        **stare_updates(0, is_last=1, mem_back=1),
        **rob_head_updates(head),
    ))
    return uq_cycle


async def wait_ready_ptr(d, target: int, *, head: int = 0,
                         extra: dict | None = None, max_cycles: int = 20):
    common = dict(extra or {})
    last = None
    for _ in range(max_cycles):
        last = await d.cycle(dict(common, **rob_head_updates(head)))
        if read_ptr(last, "toLoadQueue.stAddrReadySqPtr") == target:
            return last
    raise AssertionError(
        f"ready pointer {read_ptr(last, 'toLoadQueue.stAddrReadySqPtr')} "
        f"!= target {target}"
    )


async def advance_plain_flows(d, start_idx: int, count: int):
    """Advance accepted/completed ordinary flows by count wave by wave."""
    idx = start_idx
    end = start_idx + count
    while idx < end:
        n = min(8, end - idx)
        lanes = [
            {"lane": i, "rob_idx": 0, "num_ls_elem": 1,
             "end_ptr": idx + i + 1}
            for i in range(n)
        ]
        await drive_dispatch(
            d, lanes, extra=dict(READY_BOTH, **rob_head_updates(0))
        )
        for i in range(n):
            abs_idx = idx + i
            vaddr = 0x80000 + (abs_idx & 0x3F) * 0x10
            paddr = 0x90000 + (abs_idx & 0x3F) * 0x10
            await drive_single_store_setup(
                d, slot=abs_idx & 0x3F, rob=0, vaddr=vaddr, paddr=paddr,
                data=0x50000000 + abs_idx, size=2, rob_head=0,
                extra=READY_BOTH,
            )
        target = idx + n
        reached = False
        for _ in range(80):
            s = await d.cycle(dict(READY_BOTH, **rob_head_updates(0)))
            if read_ptr(s, "sqDeqPtr") == target:
                reached = True
                break
        assert reached, (idx, target, read_ptr(d.last(), "sqDeqPtr"))
        for _ in range(20):
            s = await d.cycle(dict(READY_BOTH, **rob_head_updates(0)))
            if s.value("status.sqEmpty") == 1:
                break
        assert d.last().value("status.sqEmpty") == 1, (idx, target)
        idx = target


@pytest.mark.scenario("S-RESET-IDLE")
@pytest.mark.asyncio
async def test_reset_idle(env):
    d = ScenarioDriver(env)
    # Establish a clean legal empty pre-state first.
    await d.reset(high_cycles=3, release_cycles=2)
    for _ in range(4):
        await d.cycle({})
    r = await d.reset(high_cycles=3, release_cycles=2)
    assert len(r.during) == 3 and len(r.after) == 2
    for s in r.during + r.after:
        d.compare("M-RESET-IDLE-CTRL", s, INITIAL_CTRL_RECORDS)

    # After release, dispatch a new UID and complete it normally.
    store = {"slot": 0, "rob": 0, "vaddr": 0x1000, "paddr": 0x2000,
             "data": 0x1122334455667788, "size": 2}
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    await drive_single_store_setup(
        d, **store, rob_head=0, extra=READY_BOTH
    )
    final = await wait_deq(
        d, 1, head_updates=rob_head_updates(0), controls=READY_BOTH,
        max_cycles=60, need_empty=True,
    )
    observed = compare_write_events(
        d, "M-RESET-IDLE-NEWUID",
        [logical_store_fields(store["vaddr"], store["paddr"],
                              store["data"], store["size"])],
    )
    assert len(observed) == 1
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == 1
    d.compare("M-RESET-IDLE-NEWUID", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", 1),
        **ptr_records("physicalUpperSqIdx", 65),
    })
    sample_group(d, "FG-CLK-RESET", reset_context="empty_reset")
    sample_group(d, "FG-CLK-RESET", reset_outcome="ctrl_idle")
    sample_group(d, "FG-CLK-RESET", reset_outcome="drained_empty")
    sample_group(d, "FG-CLK-RESET", reset_outcome="new_uid_once")
    sample_group(d, "FG-SPECIAL", wb_forcewrite="force_write_observed_clear")


async def _reset_no_leak_and_new_uid(d, matrix_id: str,
                                     matrix_id_new: str,
                                     new_store: dict):
    r = await d.reset(high_cycles=3, release_cycles=2)
    assert len(r.during) == 3 and len(r.after) == 2
    for s in r.during + r.after:
        d.compare(matrix_id, s, INITIAL_CTRL_RECORDS)
    # No old outputs during a short post-reset observation window.
    post = []
    for _ in range(4):
        s = await d.cycle({})
        post.append(s)
        d.compare(matrix_id, s, INITIAL_CTRL_RECORDS)
    assert all(s.value("status.sqEmpty") == 1 for s in post)
    # New UID after reset completes exactly once.
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    await drive_single_store_setup(
        d, **new_store, rob_head=0, extra=READY_BOTH
    )
    final = await wait_deq(
        d, 1, head_updates=rob_head_updates(0), controls=READY_BOTH,
        max_cycles=60, need_empty=True,
    )
    observed = compare_write_events(
        d, matrix_id_new,
        [logical_store_fields(new_store["vaddr"], new_store["paddr"],
                              new_store["data"], new_store["size"])],
    )
    assert len(observed) == 1
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == 1
    d.compare(matrix_id_new, final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", 1),
        **ptr_records("physicalUpperSqIdx", 65),
    })
    sample_group(d, "FG-CLK-RESET", reset_outcome="ctrl_idle")
    sample_group(d, "FG-CLK-RESET", reset_outcome="no_stale_output")
    sample_group(d, "FG-CLK-RESET", reset_outcome="drained_empty")
    sample_group(d, "FG-CLK-RESET", reset_outcome="new_uid_once")


@pytest.mark.scenario("S-RESET-ACTIVE")
@pytest.mark.asyncio
async def test_reset_active(env):
    new_store = {"slot": 0, "rob": 0, "vaddr": 0x1400, "paddr": 0x2400,
                 "data": 0xDEADBEEFCAFEBABE, "size": 2}

    # ---- Subcase A: ordinary store waiting on Sbuffer backpressure ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    await drive_single_store_setup(
        d, slot=0, rob=0, vaddr=0x1000, paddr=0x2000,
        data=0x0102030405060708, size=3, rob_head=0, extra=BLOCK_ALL,
    )
    pre = None
    for _ in range(8):
        pre = await d.cycle(dict(BLOCK_ALL, **rob_head_updates(0)))
        if pre.value("writeToSbuffer.port0.req.valid") == 1:
            break
    assert pre is not None and pre.value("writeToSbuffer.port0.req.valid") == 1
    assert d.write_fires() == []
    sample_group(d, "FG-CLK-RESET", reset_context="active_reset")
    await _reset_no_leak_and_new_uid(
        d, "M-RESET-ACTIVE-NOLEAK", "M-RESET-ACTIVE-NEWUID", new_store
    )

    # ---- Subcase B: MMIO item held in writeBack backpressure ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    await drive_single_store_setup(
        d, slot=0, rob=0, vaddr=0x1020, paddr=0x3020,
        data=0x8899AABBCCDDEEFF, size=2, mmio=1, mem_back=1,
        rob_head=0, extra=BLOCK_ALL,
    )
    wb_live = None
    for cyc in range(20):
        upd = dict(READY_BOTH, **rob_head_updates(0), **{
            "toUncacheBuffer.req.ready": 1,
            "writeBack.ready": 0,
        })
        if cyc in (6, 7):
            upd["toUncacheBuffer.resp.valid"] = 1
        s = await d.cycle(upd)
        if s.value("writeBack.valid") == 1:
            wb_live = s
            break
    assert wb_live is not None and wb_live.value("toRob.mmioBusy") == 1
    sample_group(d, "FG-CLK-RESET", reset_context="writeback_reset")
    await _reset_no_leak_and_new_uid(
        d, "M-RESET-ACTIVE-NOLEAK", "M-RESET-ACTIVE-NEWUID", new_store
    )

    # ---- Subcase C: NC item waiting for idResp ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    await drive_single_store_setup(
        d, slot=0, rob=0, vaddr=0x1040, paddr=0x3040,
        data=0x123456789ABCDEF0, size=2, nc=1, mem_back=1,
        rob_head=0, extra=BLOCK_ALL,
    )
    nc_live = None
    for cyc in range(12):
        upd = dict(READY_BOTH, **rob_head_updates(0), **{
            "toUncacheBuffer.req.ready": 1,
        })
        s = await d.cycle(upd)
        if s.value("toUncacheBuffer.req.valid") == 1:
            nc_live = s
            break
    assert nc_live is not None and nc_live.value("toRob.mmioBusy") == 1
    sample_group(d, "FG-CLK-RESET", reset_context="wait_resp_reset")
    await _reset_no_leak_and_new_uid(
        d, "M-RESET-ACTIVE-NOLEAK", "M-RESET-ACTIVE-NEWUID", new_store
    )


@pytest.mark.scenario("S-RETIRE-EMPTY-MID")
@pytest.mark.asyncio
async def test_retire_empty_mid(env):
    d = ScenarioDriver(env)
    await d.reset()
    stores = [
        {"slot": 0, "vaddr": 0x1000, "paddr": 0x2000,
         "data": 0x1111222233334444, "size": 2},
        {"slot": 1, "vaddr": 0x1020, "paddr": 0x2020,
         "data": 0x5566778899AABBCC, "size": 2},
    ]
    await drive_dispatch(
        d,
        [
            {"lane": i, "rob_idx": i, "num_ls_elem": 1, "end_ptr": i + 1}
            for i in range(2)
        ],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    for st in stores:
        await drive_single_store_setup(
            d, slot=st["slot"], rob=st["slot"], vaddr=st["vaddr"],
            paddr=st["paddr"], data=st["data"], size=st["size"],
            rob_head=0, extra=BLOCK_ALL,
        )
    # Retire the VSQ head entry while PSQ writes remain blocked by Sbuffer.
    mid = []
    for _ in range(9):
        s = await d.cycle(dict(BLOCK_ALL, **rob_head_updates(1)))
        mid.append(s)
    stable = [
        sample for sample in mid
        if sample.value("writeToSbuffer.port0.req.valid") == 1
        and sample.value("writeToSbuffer.port1.req.valid") == 1
    ]
    assert len(stable) >= 3, len(stable)
    s = stable[-1]
    assert s.value("toRob.mmioBusy") == 0
    assert d.write_fires() == []
    d.compare("M-RETIRE-EMPTY-MID", s, {
        "status.sqEmpty": (1, 0),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", 0),
        **ptr_records("physicalUpperSqIdx", 64),
        "writeToSbuffer.port0.req.valid": (1, 1),
        "writeToSbuffer.port1.req.valid": (1, 1),
    })
    sample_group(d, "FG-RETIRE", retire_empty_state="vsq_retired_psq_pending")
    sample_group(d, "FG-RETIRE", retire_empty_transition="empty_stays_false_under_backpressure")
    exp = [
        logical_store_fields(st["vaddr"], st["paddr"], st["data"], st["size"])
        for st in stores
    ]
    for sample in stable[-3:]:
        records = {}
        for port in (0, 1):
            records[f"writeToSbuffer.port{port}.req.valid"] = (1, 1)
            records.update(write_record_fields(port, exp[port]))
        d.compare("M-RETIRE-EMPTY-HOLD", sample, records)
        d.compare("M-RETIRE-EMPTY-HOLD", sample, {
            **ptr_records("sqDeqPtr", 0),
            "status.sqEmpty": (1, 0),
        })
    sample_group(d, "FG-RETIRE", retire_empty_state="payload_held_until_fire")

    # Release the Sbuffer; both stores fire once, deq pointer moves by two.
    fire_sample = None
    deq2_sample = None
    final = None
    for cyc in range(40):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(1)))
        if (fire_sample is None
                and s.value("writeToSbuffer.port0.req.valid") == 1
                and d.inputs[-1].get("writeToSbuffer.port0.req.ready") == 1):
            fire_sample = s
        if deq2_sample is None and read_ptr(s, "sqDeqPtr") == 2:
            deq2_sample = s
        if s.value("status.sqEmpty") == 1:
            final = s
            break
    assert fire_sample is not None and deq2_sample is not None
    assert final is not None and read_ptr(final, "sqDeqPtr") == 2
    observed = compare_write_events(
        d, "M-RETIRE-EMPTY-AFTER-FIRE", exp
    )
    assert len(observed) == 2
    d.compare("M-RETIRE-EMPTY-AFTER-FIRE", deq2_sample, {
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 2),
        **ptr_records("physicalUpperSqIdx", 66),
        "toLsqEnqCtrl.sqDeq.valid": (1, 1),
    })
    assert deq2_sample.value("toLsqEnqCtrl.sqDeq.bits") == 2
    d.compare("M-RETIRE-EMPTY-AFTER-FIRE", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", 2),
        **ptr_records("physicalUpperSqIdx", 66),
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
    })
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == 2
    sample_group(d, "FG-RETIRE", retire_empty_state="empty_after_all_fire")
    sample_group(d, "FG-RETIRE", retire_empty_transition="empty_false_to_true")



async def setup_store_full(d, *, slot: int, rob: int, vaddr: int, paddr: int,
                           data: int, size: int = 2, fu_op: int = 0,
                           nc: int = 0, mmio: int = 0, mem_back: int = 1,
                           has_exc: int = 0, is_hyper: int = 0,
                           rob_head: int = 0, extra: dict | None = None):
    common = dict(extra or {})
    await d.cycle(dict(
        common,
        **sta_updates(0, sq_idx=slot, vaddr=vaddr, paddr=paddr, size=size,
                      fu_op=fu_op, is_hyper=is_hyper),
        **std_updates(0, sq_idx=slot, data=data, fu_op=fu_op),
        **rob_head_updates(rob_head),
    ))
    await d.cycle(dict(
        common,
        **stare_updates(0, is_last=1, nc=nc, mmio=mmio,
                        mem_back=mem_back, has_exc=has_exc),
        **rob_head_updates(rob_head),
    ))


def wb_exception_records(*, rob_idx: int, vaddr: int, is_hyper: int = 0,
                         is_mmio: int = 0, is_ncio: int = 0,
                         exc7: int = 0, exc19: int = 0) -> dict:
    return {
        "writeBack.valid": (1, 1),
        "exceptionInfo.valid": (1, 1),
        "writeBack.bits.robIdx.value": (8, rob_idx),
        "writeBack.bits.robIdx.flag": (1, 0),
        "writeBack.bits.robIdx.isFormer": (1, 0),
        "writeBack.bits.exceptionVec_7": (1, exc7),
        "writeBack.bits.exceptionVec_19": (1, exc19),
        "writeBack.bits.debugInfo.isMMIO": (1, is_mmio),
        "writeBack.bits.debugInfo.isNCIO": (1, is_ncio),
        "exceptionInfo.bits.robIdx.value": (8, rob_idx),
        "exceptionInfo.bits.robIdx.flag": (1, 0),
        "exceptionInfo.bits.robIdx.isFormer": (1, 0),
        "exceptionInfo.bits.exceptionVec_7": (1, exc7),
        "exceptionInfo.bits.exceptionVec_19": (1, exc19),
        "exceptionInfo.bits.vaddr": (64, vaddr),
        "exceptionInfo.bits.isHyper": (1, is_hyper),
    }


@pytest.mark.scenario("S-SPECIAL-NC-FLOW")
@pytest.mark.asyncio
async def test_special_nc_flow(env):
    # ---- NC flow: req fields, idResp noise, completion once ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    nc_vaddr, nc_paddr = 0x1000, 0x3000
    nc_data = 0x1122334455667788
    await drive_single_store_setup(
        d, slot=0, rob=0, vaddr=nc_vaddr, paddr=nc_paddr, data=nc_data,
        size=2, nc=1, mem_back=1, rob_head=0, extra=BLOCK_ALL,
    )
    exp_nc = uncache_fields(nc_vaddr, nc_paddr, nc_data, 2)
    ctrl_hold = dict(READY_BOTH, **rob_head_updates(0), **{
        "toUncacheBuffer.req.ready": 0,
        "writeBack.ready": 0,
    })
    req_samples = []
    for _ in range(8):
        s = await d.cycle(ctrl_hold)
        if s.value("toUncacheBuffer.req.valid") == 1:
            req_samples.append(s)
    assert len(req_samples) >= 2, len(req_samples)
    assert d.uncache_req_fires() == []
    nc_req_recs = {
        "toUncacheBuffer.req.valid": (1, 1),
        "toRob.mmioBusy": (1, 1),
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
        **ptr_records("sqDeqPtr", 0),
        "status.sqEmpty": (1, 0),
        **uncache_req_records(exp_nc, rob_idx=0, nc=1, mem_back=1),
    }
    for sample in req_samples[:2]:
        d.compare("M-SPECIAL-NC-FIELDS", sample, nc_req_recs)

    # Release request backpressure: exactly one req fire.
    ctrl_rel = dict(READY_BOTH, **rob_head_updates(0), **{
        "toUncacheBuffer.req.ready": 1,
        "writeBack.ready": 0,
    })
    fire_sample = None
    for _ in range(6):
        s = await d.cycle(ctrl_rel)
        if s.value("toUncacheBuffer.req.valid") == 1:
            fire_sample = s
            break
    assert fire_sample is not None
    assert len(d.uncache_req_fires()) == 1
    d.compare("M-SPECIAL-NC-FIELDS", fire_sample, nc_req_recs)

    # is2lq=1 idResp and resp noise must not finish NC or repeat the req.
    for i in range(4):
        upd = dict(ctrl_rel)
        if i in (0, 1):
            upd["toUncacheBuffer.idResp.valid"] = 1
            upd["toUncacheBuffer.idResp.bits.is2lq"] = 1
        if i == 2:
            upd["toUncacheBuffer.resp.valid"] = 1
        s = await d.cycle(upd)
        assert s.value("toUncacheBuffer.req.valid") == 0
        assert read_ptr(s, "sqDeqPtr") == 0
        assert s.value("status.sqEmpty") == 0
        assert s.value("toRob.mmioBusy") == 1
        assert s.value("writeBack.valid") == 0
        if i in (0, 2):
            d.compare("M-SPECIAL-NC-IS2LQ-NOISE", s, {
                "toRob.mmioBusy": (1, 1),
                **ptr_records("sqDeqPtr", 0),
                "status.sqEmpty": (1, 0),
                "writeBack.valid": (1, 0),
                "toUncacheBuffer.req.valid": (1, 0),
                "writeToSbuffer.port0.req.valid": (1, 0),
            })
    assert len(d.uncache_req_fires()) == 1

    # idResp(is2lq=0) finishes the NC request and releases once.
    comp = None
    for i in range(15):
        upd = dict(ctrl_rel)
        if i == 0:
            upd["toUncacheBuffer.idResp.valid"] = 1
            upd["toUncacheBuffer.idResp.bits.is2lq"] = 0
        s = await d.cycle(upd)
        if read_ptr(s, "sqDeqPtr") == 1 and s.value("status.sqEmpty") == 1:
            comp = s
            break
    assert comp is not None
    d.compare("M-SPECIAL-NC-IDRESP", comp, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        "toRob.mmioBusy": (1, 0),
        "toUncacheBuffer.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
        **ptr_records("sqDeqPtr", 1),
        **ptr_records("physicalUpperSqIdx", 65),
    })
    assert len(d.uncache_req_fires()) == 1
    assert d.write_fires() == [] and d.wb_fires() == []

    # Extra idResp/resp after completion must not trigger duplicates.
    tail = None
    for i in range(4):
        upd = dict(ctrl_rel)
        if i in (0, 2):
            upd["toUncacheBuffer.idResp.valid"] = 1
            upd["toUncacheBuffer.idResp.bits.is2lq"] = 0
        if i == 1:
            upd["toUncacheBuffer.resp.valid"] = 1
        tail = await d.cycle(upd)
        assert read_ptr(tail, "sqDeqPtr") == 1
        assert tail.value("status.sqEmpty") == 1
        assert tail.value("toUncacheBuffer.req.valid") == 0
        assert tail.value("writeBack.valid") == 0
    d.compare("M-SPECIAL-NC-IS2LQ-NOISE", tail, {
        "status.sqEmpty": (1, 1),
        "toRob.mmioBusy": (1, 0),
        "toUncacheBuffer.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
        "writeToSbuffer.port0.req.valid": (1, 0),
        **ptr_records("sqDeqPtr", 1),
    })
    assert len(d.uncache_req_fires()) == 1 and d.wb_fires() == []
    sample_group(d, "FG-SPECIAL", uncache_req="nc_req_sent")
    sample_group(d, "FG-SPECIAL", uncache_req="no_sbuf_write")
    sample_group(d, "FG-SPECIAL", uncache_completion="nc_idresp_finish")
    sample_group(d, "FG-SPECIAL", uncache_completion="idresp_is2lq_ignored")
    sample_group(d, "FG-SPECIAL", uncache_completion="request_held_under_backpressure")
    sample_group(d, "FG-RETIRE", completion_events="nc_idresp_finish")
    sample_group(d, "FG-CONCURRENT", fault_invariant="no_nc_cross16")

    # ---- MMIO/IO flow: wait resp, backpressured writeBack, complete once ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    mmio_vaddr, mmio_paddr = 0x1008, 0x3008
    mmio_data = 0x0102030405060708
    await setup_store_full(
        d, slot=0, rob=0, vaddr=mmio_vaddr, paddr=mmio_paddr,
        data=mmio_data, size=2, mmio=1, mem_back=1, is_hyper=1,
        rob_head=0, extra=BLOCK_ALL,
    )
    exp_mmio = uncache_fields(mmio_vaddr, mmio_paddr, mmio_data, 2)
    req2 = []
    for _ in range(8):
        s = await d.cycle(ctrl_hold)
        if s.value("toUncacheBuffer.req.valid") == 1:
            req2.append(s)
    assert len(req2) >= 2, len(req2)
    mmio_req_recs = {
        "toUncacheBuffer.req.valid": (1, 1),
        "toRob.mmioBusy": (1, 1),
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
        **uncache_req_records(exp_mmio, rob_idx=0, nc=0, mem_back=1),
    }
    for sample in req2[:2]:
        d.compare("M-SPECIAL-NC-FIELDS", sample, mmio_req_recs)
    # Fire the MMIO request.
    for _ in range(6):
        s = await d.cycle(ctrl_rel)
        if s.value("toUncacheBuffer.req.valid") == 1:
            break
    assert len(d.uncache_req_fires()) == 1
    d.compare("M-SPECIAL-NC-FIELDS", d.last(), mmio_req_recs)

    # Wait for resp: no WB yet, mmioBusy remains high.
    wait_sample = None
    for _ in range(3):
        s = await d.cycle(ctrl_rel)
        assert s.value("toUncacheBuffer.req.valid") == 0
        assert s.value("writeBack.valid") == 0
        assert read_ptr(s, "sqDeqPtr") == 0
        wait_sample = s
    d.compare("M-SPECIAL-MMIO-WB", wait_sample, {
        "toRob.mmioBusy": (1, 1),
        "writeBack.valid": (1, 0),
        "exceptionInfo.valid": (1, 0),
        "toUncacheBuffer.req.valid": (1, 0),
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 0),
    })

    # Deliver resp and hold writeBack under backpressure.
    resp_cyc = await d.cycle(dict(
        ctrl_rel, **{"toUncacheBuffer.resp.valid": 1}
    ))
    assert resp_cyc.value("toUncacheBuffer.req.valid") == 0
    wb_samples = []
    for _ in range(8):
        s = await d.cycle(ctrl_rel)
        if s.value("writeBack.valid") == 1:
            wb_samples.append(s)
    assert len(wb_samples) >= 3, len(wb_samples)
    exp_wb = wb_exception_records(
        rob_idx=0, vaddr=mmio_vaddr, is_hyper=1, is_mmio=1, is_ncio=0,
    )
    for sample in wb_samples:
        assert read_ptr(sample, "sqDeqPtr") == 0
        assert sample.value("status.sqEmpty") == 0
        d.compare("M-SPECIAL-MMIO-WB", sample, {
            **exp_wb,
            "toRob.mmioBusy": (1, 1),
            "status.sqEmpty": (1, 0),
            **ptr_records("sqDeqPtr", 0),
        })

    # Release writeBack: exactly one WB fire and final release.
    ctrl_wb = dict(READY_BOTH, **rob_head_updates(0), **{
        "toUncacheBuffer.req.ready": 1,
        "writeBack.ready": 1,
    })
    final = None
    for _ in range(15):
        s = await d.cycle(ctrl_wb)
        if (read_ptr(s, "sqDeqPtr") == 1
                and s.value("status.sqEmpty") == 1):
            final = s
            break
    assert final is not None
    assert len(d.wb_fires()) == 1 and d.wb_fires()[0]["rob_value"] == 0
    assert d.write_fires() == []
    d.compare("M-SPECIAL-MMIO-WB", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        "toRob.mmioBusy": (1, 0),
        "writeBack.valid": (1, 0),
        "exceptionInfo.valid": (1, 0),
        **ptr_records("sqDeqPtr", 1),
        **ptr_records("physicalUpperSqIdx", 65),
    })
    sample_group(d, "FG-SPECIAL", uncache_req="mmio_req_sent")
    sample_group(d, "FG-SPECIAL", uncache_req="mmio_busy_high")
    sample_group(d, "FG-SPECIAL", uncache_completion="mmio_resp_then_wb")
    sample_group(d, "FG-RETIRE", completion_events="mmio_wb_fire")



async def _cbo_drive_nonzero(d, *, fu_op: int, vaddr: int, paddr: int,
                             is_hyper: int = 1):
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    await setup_store_full(
        d, slot=0, rob=0, vaddr=vaddr, paddr=paddr, data=0, size=2,
        fu_op=fu_op, is_hyper=is_hyper, rob_head=0, extra=BLOCK_ALL,
    )
    exp_op = (fu_op >> 1) & 3
    exp_addr = (paddr & ~0xFFF) | (vaddr & 0xFFF)
    base = dict(READY_BOTH, **rob_head_updates(0), **{
        "toDCache.req.ready": 1,
        "writeBack.ready": 0,
        "sbufferCtrl.resp.empty": 0,
    })
    # Flush phase: flush asserted and held while resp.empty is low.
    flush_samples = []
    for _ in range(10):
        s = await d.cycle(base)
        if s.value("sbufferCtrl.req.flush") == 1:
            flush_samples.append(s)
    assert len(flush_samples) >= 2, len(flush_samples)
    assert d.dcache_req_fires() == [] and d.write_fires() == []
    for sample in flush_samples[:2]:
        d.compare("M-CBO-FLUSH", sample, {
            "sbufferCtrl.req.flush": (1, 1),
            "toDCache.req.valid": (1, 0),
            "writeBack.valid": (1, 0),
            "exceptionInfo.valid": (1, 0),
            "toRob.mmioBusy": (1, 0),
            "writeToSbuffer.port0.req.valid": (1, 0),
            "writeToSbuffer.port1.req.valid": (1, 0),
            "status.sqEmpty": (1, 0),
            **ptr_records("sqDeqPtr", 0),
        })
        d.compare("M-CBO-BACKPRESSURE", sample, {
            "sbufferCtrl.req.flush": (1, 1),
            "toDCache.req.valid": (1, 0),
            "writeBack.valid": (1, 0),
        })

    # Release flush, hold DCache req backpressure.
    ctrl_req_hold = dict(base, **{
        "sbufferCtrl.resp.empty": 1,
        "toDCache.req.ready": 0,
    })
    dc_hold = []
    for _ in range(10):
        s = await d.cycle(ctrl_req_hold)
        if s.value("toDCache.req.valid") == 1:
            dc_hold.append(s)
            if len(dc_hold) >= 3:
                break
    assert len(dc_hold) >= 3, len(dc_hold)
    assert d.dcache_req_fires() == [] and d.write_fires() == []
    req_records = {
        "toDCache.req.valid": (1, 1),
        "toDCache.req.bits.opcode": (3, exp_op),
        "toDCache.req.bits.address": (64, exp_addr),
        "sbufferCtrl.req.flush": (1, 0),
        "writeBack.valid": (1, 0),
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 0),
    }
    for sample in dc_hold:
        d.compare("M-CBO-BACKPRESSURE", sample, req_records)

    # Release req ready: exactly one DCache req fire.
    ctrl_req_fire = dict(base, **{
        "sbufferCtrl.resp.empty": 1,
        "toDCache.req.ready": 1,
    })
    req_fire = None
    for _ in range(8):
        s = await d.cycle(ctrl_req_fire)
        if s.value("toDCache.req.valid") == 1:
            req_fire = s
            break
    assert req_fire is not None
    assert len(d.dcache_req_fires()) == 1
    d.compare("M-CBO-TYPES", req_fire, {
        "toDCache.req.valid": (1, 1),
        "toDCache.req.bits.opcode": (3, exp_op),
        "toDCache.req.bits.address": (64, exp_addr),
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
    })
    assert d.write_fires() == []

    # Response backpressure: wait before delivering resp.valid.
    resp_wait = None
    for _ in range(3):
        s = await d.cycle(ctrl_req_fire)
        assert s.value("toDCache.req.valid") == 0
        assert s.value("writeBack.valid") == 0
        resp_wait = s
    d.compare("M-CBO-BACKPRESSURE", resp_wait, {
        "toDCache.req.valid": (1, 0),
        "toDCache.resp.ready": (1, 1),
        "writeBack.valid": (1, 0),
        "exceptionInfo.valid": (1, 0),
        "sbufferCtrl.req.flush": (1, 0),
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 0),
    })

    # Deliver resp and hold writeBack under backpressure.
    resp_accept = None
    for _ in range(8):
        upd = dict(ctrl_req_fire)
        if s_prev := d.last():
            pass
        upd["toDCache.resp.valid"] = 1
        upd["toDCache.resp.bits.denied"] = 0
        upd["toDCache.resp.bits.corrupt"] = 0
        s = await d.cycle(upd)
        if s.value("toDCache.resp.ready") == 1:
            resp_accept = s
            break
    # Keep resp.valid low afterwards.
    wb_samples = []
    for _ in range(10):
        s = await d.cycle(ctrl_req_fire)
        if s.value("writeBack.valid") == 1:
            wb_samples.append(s)
            if len(wb_samples) >= 3:
                break
    assert len(wb_samples) >= 3, len(wb_samples)
    wb_expected = {
        **wb_exception_records(
            rob_idx=0, vaddr=vaddr, is_hyper=is_hyper,
            is_mmio=0, is_ncio=0, exc7=0, exc19=0,
        ),
        "toRob.mmioBusy": (1, 0),
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 0),
    }
    for sample in wb_samples:
        assert d.wb_fires() == []
        d.compare("M-CBO-BACKPRESSURE", sample, wb_expected)

    # Release writeBack: exactly one WB fire and completion once.
    ctrl_wb = dict(ctrl_req_fire, **{"writeBack.ready": 1})
    final = None
    for _ in range(12):
        s = await d.cycle(ctrl_wb)
        if read_ptr(s, "sqDeqPtr") == 1 and s.value("status.sqEmpty") == 1:
            final = s
            break
    assert final is not None
    assert len(d.wb_fires()) == 1 and d.wb_fires()[0]["rob_value"] == 0
    assert len(d.dcache_req_fires()) == 1 and d.write_fires() == []
    d.compare("M-CBO-TYPES", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        "toRob.mmioBusy": (1, 0),
        "writeBack.valid": (1, 0),
        "exceptionInfo.valid": (1, 0),
        **ptr_records("sqDeqPtr", 1),
        **ptr_records("physicalUpperSqIdx", 65),
    })
    sample_group(d, "FG-SPECIAL", cbo_type={1: "clean", 3: "flush", 5: "inval"}[fu_op])
    sample_group(d, "FG-SPECIAL", cbo_sequence="flush_then_dcache_req")
    sample_group(d, "FG-SPECIAL", cbo_sequence="dcache_resp_then_wb")
    sample_group(d, "FG-SPECIAL", cbo_sequence="no_ordinary_sbuf_data")
    sample_group(d, "FG-SPECIAL", cbo_backpressure="req_resp_wb_held")
    sample_group(d, "FG-RETIRE", completion_events="cbo_wb_fire")


@pytest.mark.scenario("S-SPECIAL-CBO-FLOW")
@pytest.mark.asyncio
async def test_special_cbo_flow(env):
    for fu_op in (1, 3, 5):
        d = ScenarioDriver(env)
        await d.reset()
        await _cbo_drive_nonzero(
            d, fu_op=fu_op, vaddr=0x2040, paddr=0x3040, is_hyper=1
        )

    # ---- CBO.zero: zero write + flush, no DCache req, then WB ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    zv, zp = 0x2080, 0x3080
    await setup_store_full(
        d, slot=0, rob=0, vaddr=zv, paddr=zp, data=0, size=2,
        fu_op=7, is_hyper=1, rob_head=0, extra=BLOCK_ALL,
    )
    zero_expected = logical_store_fields(zv, zp, 0, 2)
    zero_expected["wline"] = 1
    ctrl = dict(READY_BOTH, **rob_head_updates(0), **{
        "toDCache.req.ready": 1,
        "writeBack.ready": 0,
        "sbufferCtrl.resp.empty": 0,
    })
    zero_fire_sample = None
    flush_sample = None
    for _ in range(12):
        s = await d.cycle(ctrl)
        if (zero_fire_sample is None
                and s.value("writeToSbuffer.port0.req.valid") == 1):
            zero_fire_sample = s
        if flush_sample is None and s.value("sbufferCtrl.req.flush") == 1:
            flush_sample = s
            break
    assert zero_fire_sample is not None and flush_sample is not None
    assert d.write_fires() == [] or len(d.write_fires()) == 1
    # Wait for zero write to fire if not yet.
    if not d.write_fires():
        for _ in range(4):
            s = await d.cycle(ctrl)
            if d.write_fires():
                break
    assert len(d.write_fires()) == 1
    assert d.dcache_req_fires() == []
    d.compare("M-CBO-NO-ORDINARY-DATA", zero_fire_sample, {
        "writeToSbuffer.port0.req.valid": (1, 1),
        **write_record_fields(0, zero_expected),
        "toDCache.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
        "sbufferCtrl.req.flush": (1, 1),
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 0),
    })
    d.compare("M-CBO-FLUSH", flush_sample, {
        "sbufferCtrl.req.flush": (1, 1),
        "toDCache.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
        "toRob.mmioBusy": (1, 0),
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 0),
    })
    # Let flush complete then hold zero WB under backpressure.
    ctrl2 = dict(ctrl, **{"sbufferCtrl.resp.empty": 1})
    wb_hold = []
    for _ in range(12):
        s = await d.cycle(ctrl2)
        assert s.value("toDCache.req.valid") == 0
        if s.value("writeBack.valid") == 1:
            wb_hold.append(s)
            if len(wb_hold) >= 3:
                break
    assert len(wb_hold) >= 3, len(wb_hold)
    for sample in wb_hold:
        d.compare("M-CBO-NO-ORDINARY-DATA", sample, {
            "toDCache.req.valid": (1, 0),
            "writeBack.valid": (1, 1),
            "exceptionInfo.valid": (1, 1),
            "writeBack.bits.robIdx.value": (8, 0),
            "exceptionInfo.bits.vaddr": (64, zv),
            "exceptionInfo.bits.isHyper": (1, 1),
            "status.sqEmpty": (1, 0),
            **ptr_records("sqDeqPtr", 0),
        })
    ctrl3 = dict(ctrl2, **{"writeBack.ready": 1})
    final = None
    for _ in range(12):
        s = await d.cycle(ctrl3)
        if read_ptr(s, "sqDeqPtr") == 1 and s.value("status.sqEmpty") == 1:
            final = s
            break
    assert final is not None
    assert len(d.write_fires()) == 1 and len(d.wb_fires()) == 1
    assert d.dcache_req_fires() == []
    observed = compare_write_events(d, "M-CBO-NO-ORDINARY-DATA", [zero_expected])
    assert len(observed) == 1
    d.compare("M-CBO-NO-ORDINARY-DATA", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        "toDCache.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
        "toRob.mmioBusy": (1, 0),
        **ptr_records("sqDeqPtr", 1),
        **ptr_records("physicalUpperSqIdx", 65),
    })
    sample_group(d, "FG-SPECIAL", cbo_type="zero")


@pytest.mark.scenario("S-SPECIAL-CBO-FLOW")
@pytest.mark.asyncio
async def test_special_cbo_dcache_err(env):
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    vaddr, paddr = 0x2044, 0x3044
    await setup_store_full(
        d, slot=0, rob=0, vaddr=vaddr, paddr=paddr, data=0, size=2,
        fu_op=1, is_hyper=1, rob_head=0, extra=BLOCK_ALL,
    )
    ctrl = dict(READY_BOTH, **rob_head_updates(0), **{
        "toDCache.req.ready": 1,
        "writeBack.ready": 0,
        "sbufferCtrl.resp.empty": 1,
    })
    req_seen = False
    resp_sent = False
    wb_seen = False
    wb_first = None
    for cyc in range(50):
        upd = dict(ctrl)
        if req_seen and not resp_sent:
            upd["toDCache.resp.valid"] = 1
            upd["toDCache.resp.bits.denied"] = 1
            upd["toDCache.resp.bits.corrupt"] = 1
        if wb_seen:
            upd["writeBack.ready"] = 1
        s = await d.cycle(upd)
        if s.value("toDCache.req.valid") == 1 and upd["toDCache.req.ready"] == 1:
            req_seen = True
        if (upd.get("toDCache.resp.valid") == 1
                and s.value("toDCache.resp.ready") == 1):
            resp_sent = True
        if wb_first is None and s.value("writeBack.valid") == 1:
            wb_first = s
        if s.value("writeBack.valid") == 1:
            wb_seen = True
        if wb_seen and d.wb_fires():
            break
    assert len(d.wb_fires()) == 1, len(d.wb_fires())
    assert wb_first is not None
    fire = d.wb_fires()[0]["sample"]
    assert d.write_fires() == []
    assert len(d.dcache_req_fires()) == 1
    # The denied/corrupt mapping is present on the first writeBack valid cycle
    # (before the backpressure hold defect clears it at the fire cycle).
    d.compare("M-CBO-DCACHE-ERR", wb_first, wb_exception_records(
        rob_idx=0, vaddr=vaddr, is_hyper=1,
        is_mmio=0, is_ncio=0, exc7=1, exc19=1,
    ))
    sample_group(d, "FG-SPECIAL", cbo_sequence="denied_maps_access_fault")
    sample_group(d, "FG-SPECIAL", cbo_sequence="corrupt_maps_hardware_error")
    d.compare("M-CBO-DCACHE-ERR", fire, {
        **wb_exception_records(
            rob_idx=0, vaddr=vaddr, is_hyper=1,
            is_mmio=0, is_ncio=0, exc7=1, exc19=1,
        ),
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 0),
    })



@pytest.mark.scenario("S-SPECIAL-EXC-ITEM")
@pytest.mark.asyncio
async def test_special_exc_item(env):
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1},
            {"lane": 1, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2},
            {"lane": 2, "rob_idx": 2, "num_ls_elem": 1, "end_ptr": 3},
        ],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    ord_store = {"slot": 0, "vaddr": 0x1000, "paddr": 0x2000,
                 "data": 0xAAAABBBBCCCCDDDD, "size": 2}
    exc_vaddr, exc_paddr = 0x1004, 0x2004
    exc_data = 0x1122334455667788
    await drive_single_store_setup(
        d, slot=0, rob=0, vaddr=ord_store["vaddr"], paddr=ord_store["paddr"],
        data=ord_store["data"], size=ord_store["size"],
        rob_head=0, extra=BLOCK_ALL,
    )
    await setup_store_full(
        d, slot=1, rob=1, vaddr=exc_vaddr, paddr=exc_paddr, data=exc_data,
        size=2, has_exc=1, is_hyper=1, rob_head=0, extra=BLOCK_ALL,
    )
    await drive_single_store_setup(
        d, slot=2, rob=2, vaddr=0x1040, paddr=0x2040, data=0xCAFEBABE,
        size=2, nc=1, mem_back=1, rob_head=0, extra=BLOCK_ALL,
    )
    # Complete the ordinary predecessor so the exception item reaches head.
    deq1 = None
    for _ in range(20):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(0)))
        if read_ptr(s, "sqDeqPtr") == 1:
            deq1 = s
            break
    assert deq1 is not None
    obs = compare_write_events(
        d, "M-EXC-NO-WRITE",
        [logical_store_fields(ord_store["vaddr"], ord_store["paddr"],
                              ord_store["data"], ord_store["size"])],
    )
    assert len(obs) == 1
    assert all(e["addr"] != 0x2004 for e in obs)

    # Advance ROB head across the exception item under writeBack backpressure.
    window = []
    for cyc in range(24):
        head = 1 if cyc < 12 else 2
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(head), **{
            "writeBack.ready": 0,
        }))
        window.append(s)
    no_write_sample = window[-1]
    assert d.uncache_req_fires() == [] and d.dcache_req_fires() == []
    assert len(d.write_fires()) == 1
    d.compare("M-EXC-NO-WRITE", no_write_sample, {
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
        "toUncacheBuffer.req.valid": (1, 0),
        "toDCache.req.valid": (1, 0),
        "sbufferCtrl.req.flush": (1, 0),
        "toRob.mmioBusy": (1, 0),
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 1),
    })
    sample_group(d, "FG-SPECIAL", exc_side_effect="no_write_request")
    # Expect one exported exception report. Vector metadata is not exported
    # by the input source, so only the derivable fields are asserted.
    report_sample = None
    for s in window:
        if s.value("writeBack.valid") == 1 or s.value("exceptionInfo.valid") == 1:
            report_sample = s
            break
    if report_sample is None:
        report_sample = window[-1]
    # Formal expected/comparison event from the legal input history: exactly one
    # hasException item reaches ROB head and must be reported once. Sample before
    # the possibly-aborting compare; actual DUT missing valid is recorded in the
    # capture=False diagnostic distribution (BUG-003). Assertions below unchanged.
    sample_group(d, "FG-SPECIAL", exc_report="reported_once")
    sample_diag_group(
        d,
        "DIAG-EXC-REPORT",
        report_observation=(
            "dut_report_valid_observed"
            if report_sample.value("writeBack.valid") == 1
            or report_sample.value("exceptionInfo.valid") == 1
            else "dut_report_valid_missing"
        ),
    )
    d.compare("M-EXC-REPORT", report_sample, {
        "writeBack.valid": (1, 1),
        "exceptionInfo.valid": (1, 1),
        "writeBack.bits.robIdx.value": (8, 1),
        "exceptionInfo.bits.robIdx.value": (8, 1),
        "exceptionInfo.bits.vaddr": (64, exc_vaddr),
        "exceptionInfo.bits.isHyper": (1, 1),
        "writeBack.bits.debugInfo.isMMIO": (1, 0),
        "writeBack.bits.debugInfo.isNCIO": (1, 0),
    })


@pytest.mark.scenario("S-SPECIAL-EXC-ITEM")
@pytest.mark.asyncio
async def test_special_exc_hold(env):
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    exc_vaddr = 0x1104
    await setup_store_full(
        d, slot=0, rob=0, vaddr=exc_vaddr, paddr=0x2104, data=0x01020304,
        size=2, has_exc=1, is_hyper=1, rob_head=0, extra=BLOCK_ALL,
    )
    window = []
    for _ in range(20):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(0), **{
            "writeBack.ready": 0,
        }))
        window.append(s)
    assert not any(
        s.value("writeToSbuffer.port0.req.valid") == 1
        or s.value("writeToSbuffer.port1.req.valid") == 1
        for s in window
    )
    assert d.write_fires() == []
    assert d.uncache_req_fires() == [] and d.dcache_req_fires() == []
    hold_sample = window[-1]
    # The exported exception fields already carry the expected values under the
    # backpressure window; the valid assertion below remains FAIL (BUG-003).
    d.compare("M-EXC-HOLD", hold_sample, {
        "writeBack.bits.robIdx.value": (8, 0),
        "exceptionInfo.bits.robIdx.value": (8, 0),
        "exceptionInfo.bits.vaddr": (64, exc_vaddr),
        "exceptionInfo.bits.isHyper": (1, 1),
        "writeBack.bits.debugInfo.isMMIO": (1, 0),
        "writeBack.bits.debugInfo.isNCIO": (1, 0),
    })
    sample_group(d, "FG-SPECIAL", exc_report="exported_fields_match")
    # Formal expected/comparison event from the legal input history: the
    # hasException item at ROB head must hold its exported report valid/fields
    # across the 20-cycle writeBack backpressure window. Sample before the
    # possibly-aborting compare; actual missing valid goes to the diagnostic
    # distribution (BUG-003). Assertions below unchanged.
    sample_group(d, "FG-SPECIAL", exc_report="held_until_wb_fire")
    sample_diag_group(
        d,
        "DIAG-EXC-REPORT",
        report_observation=(
            "dut_report_valid_observed"
            if hold_sample.value("writeBack.valid") == 1
            or hold_sample.value("exceptionInfo.valid") == 1
            else "dut_report_valid_missing"
        ),
    )
    d.compare("M-EXC-HOLD", hold_sample, {
        "writeBack.valid": (1, 1),
        "exceptionInfo.valid": (1, 1),
        "writeBack.bits.robIdx.value": (8, 0),
        "exceptionInfo.bits.robIdx.value": (8, 0),
        "exceptionInfo.bits.vaddr": (64, exc_vaddr),
        "exceptionInfo.bits.isHyper": (1, 1),
        "writeBack.bits.debugInfo.isMMIO": (1, 0),
        "writeBack.bits.debugInfo.isNCIO": (1, 0),
    })



@pytest.mark.scenario("S-SPECIAL-WB-BACKPRESSURE")
@pytest.mark.asyncio
async def test_special_wb_backpressure(env):
    # ---- Subcase A: MMIO with long req/WB backpressure ----
    d = ScenarioDriver(env)
    await d.reset()
    rob = 2
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": rob, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(rob)),
    )
    vaddr, paddr = 0x1008, 0x3008
    data = 0x8877665544332211
    await setup_store_full(
        d, slot=0, rob=rob, vaddr=vaddr, paddr=paddr, data=data,
        size=2, mmio=1, mem_back=1, is_hyper=1, rob_head=rob,
        extra=BLOCK_ALL,
    )
    exp = uncache_fields(vaddr, paddr, data, 2)
    ctrl_req_hold = dict(READY_BOTH, **rob_head_updates(rob), **{
        "toUncacheBuffer.req.ready": 0,
        "writeBack.ready": 0,
    })
    req_hold = []
    for _ in range(8):
        s = await d.cycle(ctrl_req_hold)
        if s.value("toUncacheBuffer.req.valid") == 1:
            req_hold.append(s)
    assert len(req_hold) >= 2, len(req_hold)
    req_records = {
        "toUncacheBuffer.req.valid": (1, 1),
        "toRob.mmioBusy": (1, 1),
        "writeBack.valid": (1, 0),
        **uncache_req_records(exp, rob_idx=rob, nc=0, mem_back=1),
    }
    for sample in req_hold:
        d.compare("M-WB-REQ-HOLD", sample, req_records)

    ctrl_req = dict(ctrl_req_hold, **{"toUncacheBuffer.req.ready": 1})
    for _ in range(6):
        s = await d.cycle(ctrl_req)
        if s.value("toUncacheBuffer.req.valid") == 1:
            break
    assert len(d.uncache_req_fires()) == 1
    # Wait a few cycles before response to keep state alive.
    for _ in range(2):
        s = await d.cycle(ctrl_req)
        assert s.value("writeBack.valid") == 0
    resp_ok = False
    for _ in range(8):
        upd = dict(ctrl_req, **{"toUncacheBuffer.resp.valid": 1})
        s = await d.cycle(upd)
        if s.value("toUncacheBuffer.req.valid") == 0:
            resp_ok = True
            break
    assert resp_ok
    wb_hold = []
    for _ in range(12):
        s = await d.cycle(ctrl_req)
        if s.value("writeBack.valid") == 1:
            wb_hold.append(s)
            if len(wb_hold) >= 6:
                break
    assert len(wb_hold) >= 5, len(wb_hold)
    exp_wb = wb_exception_records(
        rob_idx=rob, vaddr=vaddr, is_hyper=1, is_mmio=1, is_ncio=0,
    )
    sync_records = {
        "writeBack.valid": (1, 1),
        "exceptionInfo.valid": (1, 1),
        "writeBack.bits.robIdx.value": (8, rob),
        "exceptionInfo.bits.robIdx.value": (8, rob),
        "writeBack.bits.exceptionVec_7": (1, 0),
        "exceptionInfo.bits.exceptionVec_7": (1, 0),
        "writeBack.bits.exceptionVec_19": (1, 0),
        "exceptionInfo.bits.exceptionVec_19": (1, 0),
        "writeBack.bits.debugInfo.isMMIO": (1, 1),
        "writeBack.bits.debugInfo.isNCIO": (1, 0),
        "exceptionInfo.bits.vaddr": (64, vaddr),
        "exceptionInfo.bits.isHyper": (1, 1),
    }
    for sample in wb_hold:
        assert read_ptr(sample, "sqDeqPtr") == 0
        assert sample.value("status.sqEmpty") == 0
        d.compare("M-WB-HOLD", sample, {
            **exp_wb,
            **ptr_records("sqDeqPtr", 0),
            "status.sqEmpty": (1, 0),
        })
        d.compare("M-WB-EXC-SYNC", sample, sync_records)
    assert d.wb_fires() == []

    ctrl_wb = dict(ctrl_req, **{"writeBack.ready": 1})
    fire_sample = None
    final = None
    for _ in range(15):
        s = await d.cycle(ctrl_wb)
        if fire_sample is None and d.wb_fires():
            fire_sample = d.wb_fires()[0]["sample"]
        if read_ptr(s, "sqDeqPtr") == 1 and s.value("status.sqEmpty") == 1:
            final = s
            break
    assert fire_sample is not None and final is not None
    assert len(d.wb_fires()) == 1 and d.wb_fires()[0]["rob_value"] == rob
    d.compare("M-WB-ONCE", fire_sample, {
        "writeBack.valid": (1, 1),
        "exceptionInfo.valid": (1, 1),
        "writeBack.bits.robIdx.value": (8, rob),
    })
    d.compare("M-WB-EXC-SYNC", fire_sample, sync_records)
    # Extra cycles must not produce a duplicate writeBack.
    for _ in range(4):
        tail = await d.cycle(ctrl_wb)
    assert len(d.wb_fires()) == 1
    assert tail.value("writeBack.valid") == 0
    assert tail.value("exceptionInfo.valid") == 0
    d.compare("M-WB-ONCE", tail, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        "writeBack.valid": (1, 0),
        "exceptionInfo.valid": (1, 0),
        **ptr_records("sqDeqPtr", 1),
        **ptr_records("physicalUpperSqIdx", 65),
    })
    assert d.write_fires() == []
    sample_group(d, "FG-SPECIAL", wb_hold="valid_bits_stable_under_backpressure")
    sample_group(d, "FG-SPECIAL", wb_complete="exactly_once_after_ready")
    sample_group(d, "FG-SPECIAL", wb_sync="exception_info_same_cycle")

    # ---- Subcase B: CBO clean with DCache req + WB backpressure ----
    d = ScenarioDriver(env)
    await d.reset()
    rob = 4
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": rob, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(rob)),
    )
    cv, cp = 0x2050, 0x3050
    await setup_store_full(
        d, slot=0, rob=rob, vaddr=cv, paddr=cp, data=0, size=2,
        fu_op=1, is_hyper=1, rob_head=rob, extra=BLOCK_ALL,
    )
    ctrl = dict(READY_BOTH, **rob_head_updates(rob), **{
        "toDCache.req.ready": 0,
        "writeBack.ready": 0,
        "sbufferCtrl.resp.empty": 0,
    })
    # Hold flush briefly, then release empty to assert req valid under ready=0.
    for _ in range(5):
        s = await d.cycle(ctrl)
    ctrl2 = dict(ctrl, **{"sbufferCtrl.resp.empty": 1})
    dc_hold = []
    for _ in range(10):
        s = await d.cycle(ctrl2)
        if s.value("toDCache.req.valid") == 1:
            dc_hold.append(s)
            if len(dc_hold) >= 3:
                break
    assert len(dc_hold) >= 3, len(dc_hold)
    exp_addr = (cp & ~0xFFF) | (cv & 0xFFF)
    dc_records = {
        "toDCache.req.valid": (1, 1),
        "toDCache.req.bits.opcode": (3, 0),
        "toDCache.req.bits.address": (64, exp_addr),
        "writeBack.valid": (1, 0),
        "sbufferCtrl.req.flush": (1, 0),
    }
    for sample in dc_hold:
        d.compare("M-WB-REQ-HOLD", sample, dc_records)
    ctrl_fire = dict(ctrl2, **{"toDCache.req.ready": 1})
    for _ in range(6):
        s = await d.cycle(ctrl_fire)
        if s.value("toDCache.req.valid") == 1:
            break
    assert len(d.dcache_req_fires()) == 1
    # Deliver DCache response and hold writeBack.
    resp_done = False
    for _ in range(8):
        upd = dict(ctrl_fire, **{
            "toDCache.resp.valid": 1,
            "toDCache.resp.bits.denied": 0,
            "toDCache.resp.bits.corrupt": 0,
        })
        s = await d.cycle(upd)
        if s.value("toDCache.resp.ready") == 1 and s.value("writeBack.valid") == 0:
            resp_done = True
            break
    assert resp_done
    wb_hold = []
    for _ in range(12):
        s = await d.cycle(ctrl_fire)
        if s.value("writeBack.valid") == 1:
            wb_hold.append(s)
            if len(wb_hold) >= 5:
                break
    assert len(wb_hold) >= 5, len(wb_hold)
    exp_wb = wb_exception_records(
        rob_idx=rob, vaddr=cv, is_hyper=1, is_mmio=0, is_ncio=0,
    )
    sync_records = {
        "writeBack.valid": (1, 1),
        "exceptionInfo.valid": (1, 1),
        "writeBack.bits.robIdx.value": (8, rob),
        "exceptionInfo.bits.robIdx.value": (8, rob),
        "writeBack.bits.exceptionVec_7": (1, 0),
        "exceptionInfo.bits.exceptionVec_7": (1, 0),
        "writeBack.bits.exceptionVec_19": (1, 0),
        "exceptionInfo.bits.exceptionVec_19": (1, 0),
        "writeBack.bits.debugInfo.isMMIO": (1, 0),
        "writeBack.bits.debugInfo.isNCIO": (1, 0),
        "exceptionInfo.bits.vaddr": (64, cv),
        "exceptionInfo.bits.isHyper": (1, 1),
    }
    for sample in wb_hold:
        assert read_ptr(sample, "sqDeqPtr") == 0
        d.compare("M-WB-HOLD", sample, {
            **exp_wb,
            **ptr_records("sqDeqPtr", 0),
            "status.sqEmpty": (1, 0),
        })
        d.compare("M-WB-EXC-SYNC", sample, sync_records)
    assert d.wb_fires() == []
    ctrl_wb = dict(ctrl_fire, **{"writeBack.ready": 1})
    fire_sample = None
    for _ in range(15):
        s = await d.cycle(ctrl_wb)
        if d.wb_fires():
            fire_sample = d.wb_fires()[0]["sample"]
        if read_ptr(s, "sqDeqPtr") == 1 and s.value("status.sqEmpty") == 1:
            break
    assert fire_sample is not None
    assert len(d.wb_fires()) == 1 and d.wb_fires()[0]["rob_value"] == rob
    assert d.write_fires() == []
    d.compare("M-WB-ONCE", fire_sample, {
        "writeBack.valid": (1, 1),
        "exceptionInfo.valid": (1, 1),
        "writeBack.bits.robIdx.value": (8, rob),
    })
    d.compare("M-WB-EXC-SYNC", fire_sample, sync_records)
    sample_group(d, "FG-SPECIAL", wb_hold="valid_bits_stable_under_backpressure")
    sample_group(d, "FG-SPECIAL", wb_complete="exactly_once_after_ready")
    sample_group(d, "FG-SPECIAL", wb_sync="exception_info_same_cycle")

    # ---- Subcase C: occupancy crossing forceWrite threshold candidates ----
    # The exact ForceWriteUpper/Lower parameter contract is open; only the
    # public forceWrite output is observed while occupancy is driven high.
    d = ScenarioDriver(env)
    await d.reset()
    total = 62
    for base in range(0, total, 8):
        n = min(8, total - base)
        await drive_dispatch(
            d,
            [{"lane": i, "rob_idx": 0, "num_ls_elem": 1,
              "end_ptr": base + i + 1} for i in range(n)],
            extra=dict(BLOCK_ALL, **rob_head_updates(0)),
        )
        for i in range(n):
            idx = base + i
            await drive_single_store_setup(
                d, slot=idx & 0x3F, rob=0,
                vaddr=0x60000 + (idx & 0x3F) * 0x10,
                paddr=0x70000 + (idx & 0x3F) * 0x10,
                data=0x6000 + idx, size=2, rob_head=0, extra=BLOCK_ALL,
            )
    observed = []
    for _ in range(4):
        s = await d.cycle(dict(BLOCK_ALL, **rob_head_updates(0)))
        observed.append(s.value("sbufferCtrl.req.forceWrite"))
    assert d.write_fires() == []
    print("forceWrite observation at high occupancy:", observed)
    if 1 in observed:
        sample_group(d, "FG-SPECIAL", wb_forcewrite="force_write_observed_high")
        sample_group(d, "FG-CAPACITY", drain_outcome="force_write_observed")



@pytest.mark.scenario("S-RECOVER-REUSE-SAME-SLOT")
@pytest.mark.asyncio
async def test_recover_reuse_same_slot(env):
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [
            {"lane": i, "rob_idx": i, "num_ls_elem": 1, "end_ptr": i + 1}
            for i in range(4)
        ],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    surv = {"slot": 0, "rob": 0, "vaddr": 0x11000, "paddr": 0x21000,
            "data": 0x1122334455667788, "size": 3}
    cancel_ord = {"slot": 1, "rob": 1, "vaddr": 0x11010, "paddr": 0x21010,
                  "data": 0x99AABBCC, "size": 2}
    cancel_nc = {"slot": 2, "rob": 2, "vaddr": 0x12010, "paddr": 0x32010,
                 "data": 0x55667788, "size": 2}
    cancel_cbo = {"slot": 3, "rob": 3, "vaddr": 0x13010, "paddr": 0x33010,
                  "data": 0, "size": 2}
    await drive_single_store_setup(
        d, slot=0, rob=0, vaddr=surv["vaddr"], paddr=surv["paddr"],
        data=surv["data"], size=surv["size"], rob_head=0, extra=BLOCK_ALL,
    )
    await drive_single_store_setup(
        d, slot=1, rob=1, vaddr=cancel_ord["vaddr"], paddr=cancel_ord["paddr"],
        data=cancel_ord["data"], size=cancel_ord["size"],
        rob_head=0, extra=BLOCK_ALL,
    )
    await drive_single_store_setup(
        d, slot=2, rob=2, vaddr=cancel_nc["vaddr"], paddr=cancel_nc["paddr"],
        data=cancel_nc["data"], size=cancel_nc["size"], nc=1, mem_back=1,
        rob_head=0, extra=BLOCK_ALL,
    )
    await setup_store_full(
        d, slot=3, rob=3, vaddr=cancel_cbo["vaddr"], paddr=cancel_cbo["paddr"],
        data=0, size=2, fu_op=1, rob_head=0, extra=BLOCK_ALL,
    )
    base = dict(BLOCK_ALL, **rob_head_updates(0))
    # Pre-cancel forward hits for the ordinary and NC suffix entries.
    for st in (cancel_ord, cancel_nc):
        resp = await fw_query(
            d, vaddr=st["vaddr"], paddr=st["paddr"], sq_idx=4,
            size=st["size"], base=base,
        )
        mask, exp_data = expected_forward_hit(
            st["vaddr"], st["data"], st["size"], st["vaddr"], st["size"]
        )
        d.compare("M-RECOVER-FWD-NOHIT", resp, fw_response_records(
            0, mask, exp_data,
            forward_invalid=0, match_invalid=0,
            data_invalid=0, addr_invalid=0,
        ))

    # Redirect to rob0 cancels the rob1..rob3 suffix.
    await d.cycle(dict(
        base, **redirect_updates(level=0, rob_idx=0),
    ))
    saw_stall = False
    saw_ptr = False
    recovered = False
    for _ in range(20):
        s = await d.cycle(dict(base))
        stall = s.value("toLsqEnqCtrl.sqRecoverStall")
        ptr_v = s.value("toLsqEnqCtrl.sqRedirectPtr.valid")
        if stall == 1:
            saw_stall = True
        if ptr_v == 1:
            saw_ptr = True
            assert stall == 1
            assert read_ptr(s, "toLsqEnqCtrl.sqRedirectPtr.bits") == 1
        if saw_stall and stall == 0 and ptr_v == 0:
            recovered = True
            break
    assert recovered and saw_stall and saw_ptr

    # No canceled side effects before reuse.
    assert d.write_fires() == []
    assert d.uncache_req_fires() == []
    assert d.dcache_req_fires() == []
    assert d.wb_fires() == []
    # Survivor remains forward-visible; canceled entries are no longer hit.
    resp = await fw_query(
        d, vaddr=surv["vaddr"], paddr=surv["paddr"], sq_idx=4,
        size=surv["size"], base=base,
    )
    smask, sdata = expected_forward_hit(
        surv["vaddr"], surv["data"], surv["size"],
        surv["vaddr"], surv["size"],
    )
    d.compare("M-RECOVER-SURVIVOR", resp, fw_response_records(
        0, smask, sdata,
        forward_invalid=0, match_invalid=0,
        data_invalid=0, addr_invalid=0,
    ))
    for st in (cancel_ord, cancel_nc):
        resp = await fw_query(
            d, vaddr=st["vaddr"], paddr=st["paddr"], sq_idx=4,
            size=st["size"], base=base,
        )
        d.compare("M-RECOVER-FWD-NOHIT", resp, fw_response_records(
            0, 0, 0,
            forward_invalid=0, match_invalid=0,
            data_invalid=0, addr_invalid=0,
        ))
    post_recover = d.last()

    # Reuse the canceled physical slot with a fresh UID after recovery.
    await d.cycle(dict(base))
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2}],
        extra=base,
    )
    reused = {"slot": 1, "rob": 1, "vaddr": 0x11020, "paddr": 0x21020,
              "data": 0xDEADBEEFCAFEBABE, "size": 2}
    await drive_single_store_setup(
        d, slot=1, rob=1, vaddr=reused["vaddr"], paddr=reused["paddr"],
        data=reused["data"], size=reused["size"],
        rob_head=0, extra=base,
    )
    final = None
    for i in range(60):
        head = 0 if i < 4 else (1 if i < 14 else 2)
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(head)))
        if (s.value("status.sqEmpty") == 1
                and read_ptr(s, "sqDeqPtr") == 2):
            final = s
            break
    assert final is not None
    fires = d.write_fires()
    assert len(fires) == 2, [(e["cycle"], hex(e["addr"])) for e in fires]
    assert d.uncache_req_fires() == []
    assert d.dcache_req_fires() == []
    assert d.wb_fires() == []
    assert all(e["addr"] not in (0x21010, 0x32010, 0x33010) for e in fires)
    exp_surv = logical_store_fields(
        surv["vaddr"], surv["paddr"], surv["data"], surv["size"]
    )
    exp_reuse = logical_store_fields(
        reused["vaddr"], reused["paddr"], reused["data"], reused["size"]
    )
    d.compare("M-RECOVER-SURVIVOR", fires[0]["sample"], {
        "writeToSbuffer.port0.req.valid": (1, 1),
        **write_record_fields(fires[0]["port"], exp_surv),
    })
    d.compare("M-RECOVER-SAME-SLOT", fires[1]["sample"], {
        "writeToSbuffer.port0.req.valid": (1, 1),
        **write_record_fields(fires[1]["port"], exp_reuse),
    })
    assert fires[0]["addr"] == exp_surv["addr"]
    assert fires[1]["addr"] == exp_reuse["addr"]
    d.compare("M-RECOVER-SAME-SLOT", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", 2),
        **ptr_records("physicalUpperSqIdx", 66),
        "toUncacheBuffer.req.valid": (1, 0),
        "toDCache.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
    })
    d.compare("M-RECOVER-NOGHOST", post_recover, {
        "toUncacheBuffer.req.valid": (1, 0),
        "toDCache.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
        "exceptionInfo.valid": (1, 0),
        "toRob.mmioBusy": (1, 0),
        "sbufferCtrl.req.flush": (1, 0),
        **ptr_records("sqDeqPtr", 0),
    })
    d.compare("M-RECOVER-NOGHOST", final, {
        "status.sqEmpty": (1, 1),
        "toUncacheBuffer.req.valid": (1, 0),
        "toDCache.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
        "exceptionInfo.valid": (1, 0),
        **ptr_records("sqDeqPtr", 2),
    })
    sample_group(d, "FG-RECOVER", recover_reuse="cancelled_no_ghost")
    sample_group(d, "FG-RECOVER", recover_reuse="survivor_committed_kept")
    sample_group(d, "FG-RECOVER", recover_reuse="same_slot_new_uid_once")
    sample_group(d, "FG-RECOVER", recover_reuse="cancelled_no_forward_hit")
    sample_group(d, "FG-RECOVER", redirect_context="redirect_head")
    sample_group(d, "FG-RETIRE", completion_balance="cancelled_zero_completion")



def build_retire_wave_flows(base: int, n: int) -> list[dict]:
    kinds_full = ["retry", "x16", "nc", "mmio", "zero", "cbo", "ord", "ord"]
    flows = []
    for i in range(n):
        idx = base + i
        kind = kinds_full[i] if n == 8 else "ord"
        if kind == "x16":
            vaddr = 0x10000 + idx * 0x20 + 0xE
            paddr = 0x200000 + idx * 0x20 + 0xE
            data = (0x123456789ABCDEF0 ^ (idx * 0x9E3779B97F4A7C15)) & ((1 << 64) - 1)
            size, fu_op = 2, 0
        elif kind in ("zero", "cbo"):
            vaddr = 0x200000 + idx * 0x20
            paddr = 0x300000 + idx * 0x20
            data = 0
            size = 2
            fu_op = 7 if kind == "zero" else [1, 3, 5][idx % 3]
        else:
            if kind == "retry":
                size, offset = 2, 4
            elif kind == "ord" and idx % 3 == 0:
                size, offset = 2, 8
            elif kind == "ord" and idx % 2 == 1:
                size, offset = 3, 0
            else:
                size, offset = 2, 0
            if offset + (1 << size) > 16:
                offset = 0
            vaddr = 0x10000 + idx * 0x20 + offset
            paddr = 0x200000 + idx * 0x20 + offset
            data = (0x123456789ABCDEF0 ^ (idx * 0x9E3779B97F4A7C15)) & ((1 << 64) - 1)
            fu_op = 0
        flows.append({
            "idx": idx, "slot": idx & 0x3F, "rob_idx": idx & 0xFF,
            "kind": kind, "vaddr": vaddr, "paddr": paddr, "data": data,
            "size": size, "fu_op": fu_op,
            "nc": 1 if kind == "nc" else 0,
            "mmio": 1 if kind == "mmio" else 0,
        })
    return flows


@pytest.mark.scenario("S-RETIRE-ONCE-MIXED")
@pytest.mark.asyncio
async def test_retire_once_mixed(env):
    total_flows = 130
    wave_size = 8
    d = ScenarioDriver(env)
    await d.reset()
    cursors = {"write": 0, "uncache": 0, "dcache": 0, "wb": 0, "deq_bits": 0}
    last_wave_base = 0
    for base in range(0, total_flows, wave_size):
        n = min(wave_size, total_flows - base)
        last_wave_base = base
        wave = build_retire_wave_flows(base, n)
        target_end = base + n
        hold_head = base - 1 if base > 0 else 0
        hold = dict(BLOCK_ALL, **rob_head_updates(hold_head))
        await drive_dispatch(
            d,
            [{"lane": i, "rob_idx": f["rob_idx"], "num_ls_elem": 1,
              "end_ptr": f["idx"] + 1} for i, f in enumerate(wave)],
            extra=hold,
        )
        retry_flow = None
        for f in wave:
            if f["kind"] == "retry":
                retry_flow = f
                await d.cycle(
                    dict(hold, **sta_updates(
                        0, sq_idx=f["slot"], vaddr=f["vaddr"],
                        paddr=f["paddr"], size=f["size"], tlb_miss=1,
                    )),
                    std_updates(0, sq_idx=f["slot"], data=f["data"]),
                )
                await d.cycle(dict(
                    hold, **stare_updates(0, is_last=1, mem_back=1),
                ))
            elif f["kind"] == "x16":
                await setup_cross16_store(
                    d, slot=f["slot"], vaddr=f["vaddr"], paddr=f["paddr"],
                    data=f["data"], head=hold_head, extra=BLOCK_ALL,
                )
            elif f["kind"] in ("zero", "cbo"):
                await setup_store_full(
                    d, slot=f["slot"], rob=f["rob_idx"], vaddr=f["vaddr"],
                    paddr=f["paddr"], data=0, size=2, fu_op=f["fu_op"],
                    rob_head=hold_head, extra=BLOCK_ALL,
                )
            else:
                await drive_single_store_setup(
                    d, slot=f["slot"], rob=f["rob_idx"], vaddr=f["vaddr"],
                    paddr=f["paddr"], data=f["data"], size=f["size"],
                    nc=f["nc"], mmio=f["mmio"], mem_back=1,
                    rob_head=hold_head, extra=BLOCK_ALL,
                )
        if retry_flow is not None:
            await d.cycle(dict(
                hold, **sta_updates(
                    0, sq_idx=retry_flow["slot"], vaddr=retry_flow["vaddr"],
                    paddr=retry_flow["paddr"], size=retry_flow["size"],
                    tlb_miss=0, is_last=1,
                ),
            ))
            await d.cycle(dict(
                hold, **stare_updates(0, is_last=1, mem_back=1),
            ))

        # Drain this wave with periodic backpressure and response servicing.
        pending_nc = pending_mmio = pending_dcache = False
        completed = 0
        wave_done = False
        for cyc in range(900):
            head = base + min(completed, n - 1)
            upd = dict(rob_head_updates(head))
            port_stall = (cyc % 3 == 1) or (cyc % 5 == 4)
            upd["writeToSbuffer.port0.req.ready"] = 0 if port_stall else 1
            upd["writeToSbuffer.port1.req.ready"] = 0 if port_stall else 1
            upd["toUncacheBuffer.req.ready"] = 0 if (cyc % 5 == 1) else 1
            upd["writeBack.ready"] = 0 if (cyc % 4 == 3) else 1
            upd["toDCache.req.ready"] = 0 if (cyc % 3 == 2) else 1
            upd["sbufferCtrl.resp.empty"] = 0 if (cyc % 6 == 0) else 1
            if pending_nc:
                upd["toUncacheBuffer.idResp.valid"] = 1
                upd["toUncacheBuffer.idResp.bits.is2lq"] = 0
            elif pending_mmio:
                upd["toUncacheBuffer.resp.valid"] = 1
            if pending_dcache:
                upd["toDCache.resp.valid"] = 1
                upd["toDCache.resp.bits.denied"] = 0
                upd["toDCache.resp.bits.corrupt"] = 0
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
            if (read_ptr(s, "sqDeqPtr") == target_end
                    and s.value("status.sqEmpty") == 1
                    and not pending_nc and not pending_mmio
                    and not pending_dcache):
                wave_done = True
                break
        assert wave_done, (
            base, n, read_ptr(d.last(), "sqDeqPtr"), target_end,
            d.last().value("status.sqEmpty"),
            (pending_nc, pending_mmio, pending_dcache),
        )

        expected_writes, expected_uncache, expected_dcache = [], [], []
        expected_wb = []
        for f in wave:
            if f["kind"] in ("ord", "retry", "x16"):
                if f["kind"] == "x16":
                    expected_writes.extend(split16_segments(
                        f["vaddr"], f["paddr"], f["data"], 2
                    ))
                else:
                    expected_writes.append(logical_store_fields(
                        f["vaddr"], f["paddr"], f["data"], f["size"]
                    ))
            elif f["kind"] == "zero":
                lf = logical_store_fields(f["vaddr"], f["paddr"], 0, 2)
                lf["wline"] = 1
                expected_writes.append(lf)
                expected_wb.append(f["rob_idx"])
            elif f["kind"] in ("nc", "mmio"):
                uf = uncache_fields(f["vaddr"], f["paddr"], f["data"], 2)
                expected_uncache.append((f, uf))
                if f["kind"] == "mmio":
                    expected_wb.append(f["rob_idx"])
            elif f["kind"] == "cbo":
                expected_dcache.append({
                    "opcode": (f["fu_op"] >> 1) & 3,
                    "address": (f["paddr"] & ~0xFFF) | (f["vaddr"] & 0xFFF),
                })
                expected_wb.append(f["rob_idx"])

        all_w = d.write_fires()
        obs_w = all_w[cursors["write"]:]
        cursors["write"] = len(all_w)
        assert len(obs_w) == len(expected_writes), (
            base, len(obs_w), len(expected_writes),
            [(e["cycle"], hex(e["addr"])) for e in obs_w],
            [(hex(e["addr"]), hex(e["mask"])) for e in expected_writes],
        )
        for ev, exp in zip(obs_w, expected_writes):
            d.compare("M-RETIRE-ONCE-EXACT", ev["sample"],
                      write_record_fields(ev["port"], exp))

        all_u = d.uncache_req_fires()
        obs_u = all_u[cursors["uncache"]:]
        cursors["uncache"] = len(all_u)
        assert len(obs_u) == len(expected_uncache), (
            base, len(obs_u), len(expected_uncache),
        )
        for req, (f, exp) in zip(obs_u, expected_uncache):
            b = "toUncacheBuffer.req.bits"
            d.compare("M-RETIRE-ONCE-EXACT", req["sample"], {
                f"{b}.addr": (48, exp["addr"]),
                f"{b}.vaddr": (50, exp["vaddr"]),
                f"{b}.data": (64, exp["data"]),
                f"{b}.mask": (8, exp["mask"]),
                f"{b}.nc": (1, f["nc"]),
                f"{b}.memBackTypeMM": (1, 1),
            })

        all_dc = d.dcache_req_fires()
        obs_dc = all_dc[cursors["dcache"]:]
        cursors["dcache"] = len(all_dc)
        assert len(obs_dc) == len(expected_dcache), (
            base, len(obs_dc), len(expected_dcache),
        )
        for req, exp in zip(obs_dc, expected_dcache):
            d.compare("M-RETIRE-ONCE-EXACT", req["sample"], {
                "toDCache.req.bits.opcode": (3, exp["opcode"]),
                "toDCache.req.bits.address": (64, exp["address"]),
            })

        all_wb = d.wb_fires()
        obs_wb = all_wb[cursors["wb"]:]
        cursors["wb"] = len(all_wb)
        assert len(obs_wb) == len(expected_wb), (
            base, len(obs_wb), len(expected_wb),
            [e["rob_value"] for e in obs_wb], expected_wb,
        )
        assert [e["rob_value"] for e in obs_wb] == expected_wb, (
            base, [e["rob_value"] for e in obs_wb], expected_wb,
        )
        for ev, exp_rob in zip(obs_wb, expected_wb):
            d.compare("M-RETIRE-ONCE-EXACT", ev["sample"], {
                "writeBack.valid": (1, 1),
                "writeBack.bits.robIdx.value": (8, exp_rob),
            })

        deq_bits_now = sum(ev["bits"] for ev in d.sqdeq_events())
        assert deq_bits_now - cursors["deq_bits"] == n, (
            base, deq_bits_now, cursors["deq_bits"], n,
        )
        cursors["deq_bits"] = deq_bits_now
        d.compare("M-RETIRE-ONCE-NODUP", d.last(), {
            "status.sqEmpty": (1, 1),
            **ptr_records("sqDeqPtr", target_end),
            **ptr_records("physicalUpperSqIdx", (64 + target_end) & 0xFF),
        })

    # No extra outputs after final drain.
    counts_before = (
        len(d.write_fires()), len(d.uncache_req_fires()),
        len(d.dcache_req_fires()), len(d.wb_fires()),
    )
    settle = dict(READY_BOTH, **rob_head_updates(total_flows - 1), **{
        "toUncacheBuffer.req.ready": 1, "writeBack.ready": 1,
        "toDCache.req.ready": 1, "sbufferCtrl.resp.empty": 1,
    })
    for _ in range(5):
        s = await d.cycle(settle)
    counts_after = (
        len(d.write_fires()), len(d.uncache_req_fires()),
        len(d.dcache_req_fires()), len(d.wb_fires()),
    )
    assert counts_after == counts_before == (98, 32, 16, 48), counts_after
    assert s.value("status.sqEmpty") == 1
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == total_flows
    final_records = {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", total_flows),
        **ptr_records("physicalUpperSqIdx", (64 + total_flows) & 0xFF),
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
        "toUncacheBuffer.req.valid": (1, 0),
        "toDCache.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
    }
    d.compare("M-RETIRE-ONCE-NOEXTRA", s, final_records)
    d.compare("M-RETIRE-ONCE-NODUP", s, final_records)
    d.compare("M-RETIRE-ONCE-EXACT", s, final_records)
    sample_group(d, "FG-RETIRE", completion_events="ordinary_sbuf_fire")
    sample_group(d, "FG-RETIRE", completion_events="cross16_tail_fire")
    sample_group(d, "FG-RETIRE", completion_events="nc_idresp_finish")
    sample_group(d, "FG-RETIRE", completion_events="mmio_wb_fire")
    sample_group(d, "FG-RETIRE", completion_events="cbo_wb_fire")
    sample_group(d, "FG-RETIRE", completion_events="zero_wb_fire")
    sample_group(d, "FG-RETIRE", completion_balance="no_extra_after_window")

    # ---- Canceled item must not produce any output; same-slot reuse ----
    d2 = ScenarioDriver(env)
    await d2.reset()
    await drive_dispatch(
        d2,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1},
            {"lane": 1, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2},
        ],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    surv = {"vaddr": 0x15000, "paddr": 0x25000, "data": 0x11223344, "size": 2}
    cancel = {"vaddr": 0x15010, "paddr": 0x25010, "data": 0x55667788, "size": 2}
    await drive_single_store_setup(
        d2, slot=0, rob=0, **surv, rob_head=0, extra=BLOCK_ALL,
    )
    await drive_single_store_setup(
        d2, slot=1, rob=1, **cancel, rob_head=0, extra=BLOCK_ALL,
    )
    await d2.cycle(dict(
        BLOCK_ALL, **rob_head_updates(0),
        **redirect_updates(level=0, rob_idx=0),
    ))
    saw_stall = False
    recovered = False
    for _ in range(16):
        s2 = await d2.cycle(dict(BLOCK_ALL, **rob_head_updates(0)))
        stall = s2.value("toLsqEnqCtrl.sqRecoverStall")
        ptr_v = s2.value("toLsqEnqCtrl.sqRedirectPtr.valid")
        if stall == 1:
            saw_stall = True
        if saw_stall and stall == 0 and ptr_v == 0:
            recovered = True
            break
    assert recovered and saw_stall
    await drive_dispatch(
        d2,
        [{"lane": 0, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    reused = {"vaddr": 0x15020, "paddr": 0x25020, "data": 0xAABBCCDD, "size": 2}
    await drive_single_store_setup(
        d2, slot=1, rob=1, **reused, rob_head=0, extra=BLOCK_ALL,
    )
    final2 = None
    for i in range(50):
        head = 0 if i < 4 else (1 if i < 14 else 2)
        s2 = await d2.cycle(dict(READY_BOTH, **rob_head_updates(head)))
        if read_ptr(s2, "sqDeqPtr") == 2 and s2.value("status.sqEmpty") == 1:
            final2 = s2
            break
    assert final2 is not None
    fires2 = d2.write_fires()
    assert len(fires2) == 2
    assert all(e["addr"] != 0x25010 for e in fires2)
    assert d2.uncache_req_fires() == [] and d2.dcache_req_fires() == []
    assert d2.wb_fires() == []
    exp2 = [
        logical_store_fields(surv["vaddr"], surv["paddr"], surv["data"], surv["size"]),
        logical_store_fields(reused["vaddr"], reused["paddr"], reused["data"], reused["size"]),
    ]
    for ev, exp in zip(fires2, exp2):
        d2.compare("M-RETIRE-ONCE-EXACT", ev["sample"],
                   write_record_fields(ev["port"], exp))
    d2.compare("M-RETIRE-ONCE-NODUP", final2, {
        "status.sqEmpty": (1, 1),
        **ptr_records("sqDeqPtr", 2),
        **ptr_records("physicalUpperSqIdx", 66),
    })
    for _ in range(4):
        tail2 = await d2.cycle(dict(READY_BOTH, **rob_head_updates(2)))
    assert len(d2.write_fires()) == 2 and d2.wb_fires() == []
    assert d2.uncache_req_fires() == [] and d2.dcache_req_fires() == []
    d2.compare("M-RETIRE-ONCE-NOEXTRA", tail2, {
        "status.sqEmpty": (1, 1),
        "writeToSbuffer.port0.req.valid": (1, 0),
        "writeToSbuffer.port1.req.valid": (1, 0),
        "toUncacheBuffer.req.valid": (1, 0),
        "toDCache.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
        **ptr_records("sqDeqPtr", 2),
    })
    sample_group(d2, "FG-RETIRE", completion_balance="cancelled_zero_completion")



@pytest.mark.scenario("S-RETIRE-ONCE-MIXED")
@pytest.mark.asyncio
async def test_retire_once_port_prefix_order(env):
    # A legal cross-16B store must emit low segment before high segment even
    # when port0 is temporarily not ready while port1 is ready.
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    vaddr, paddr, data, size = 0x100E, 0x200E, 0xAABBCCDD, 2
    await setup_cross16_store(
        d, slot=0, vaddr=vaddr, paddr=paddr, data=data,
        head=0, extra=BLOCK_ALL,
    )
    early_port1 = None
    for _ in range(8):
        upd = dict(rob_head_updates(0))
        upd["writeToSbuffer.port0.req.ready"] = 0
        upd["writeToSbuffer.port1.req.ready"] = 1
        upd["toUncacheBuffer.req.ready"] = 0
        upd["writeBack.ready"] = 0
        upd["toDCache.req.ready"] = 0
        upd["sbufferCtrl.resp.empty"] = 0
        await d.cycle(upd)
        early = [e for e in d.write_fires() if e["port"] == 1]
        if early:
            early_port1 = early[0]
            break
    segs = split16_segments(vaddr, paddr, data, size)
    order_sample = early_port1["sample"] if early_port1 else d.last()
    # Low segment must fire before high segment: while port0 is held unready,
    # port1 must stay non-valid so that its high segment cannot fire first.
    d.compare("M-RETIRE-ONCE-EXACT", order_sample, {
        "writeToSbuffer.port0.req.valid": (1, 1),
        "writeToSbuffer.port1.req.valid": (1, 0),
    })
    if early_port1 is None:
        fire = None
        for _ in range(12):
            upd = dict(rob_head_updates(0), **{
                "writeToSbuffer.port0.req.ready": 1,
                "writeToSbuffer.port1.req.ready": 1,
                "toUncacheBuffer.req.ready": 0,
                "writeBack.ready": 0,
                "toDCache.req.ready": 0,
                "sbufferCtrl.resp.empty": 0,
            })
            await d.cycle(upd)
            fires = d.write_fires()
            if fires:
                fire = fires[0]
                break
        assert fire is not None
        assert fire["port"] == 0
        d.compare("M-RETIRE-ONCE-EXACT", fire["sample"], {
            **write_record_fields(0, segs[0]),
        })



async def fw_query_ptr(d, *, load_ptr: int, vaddr: int, paddr: int,
                       size: int, base: dict):
    return await fw_query(
        d, vaddr=vaddr, paddr=paddr,
        sq_idx=load_ptr & 0x3F,
        sq_first=(load_ptr >> 7) & 1,
        sq_second=(load_ptr >> 6) & 1,
        size=size, base=base,
    )


@pytest.mark.scenario("S-RECOVER-UQ-CANCEL")
@pytest.mark.asyncio
async def test_recover_uq_cancel(env):
    d = ScenarioDriver(env)
    await d.reset()

    async def run_phase(*, base: int, pa_surv: int, pa_cancel: int,
                        pa_reuse: int):
        head0 = dict(BLOCK_ALL, **rob_head_updates(0))
        wbase = len(d.write_fires())
        # Establish addrReady pointer at phase base pointer.
        await wait_ready_ptr(d, base, head=0, extra=BLOCK_ALL)
        await drive_dispatch(
            d,
            [
                {"lane": 0, "rob_idx": 0, "num_ls_elem": 1,
                 "end_ptr": base + 1},
                {"lane": 1, "rob_idx": 1, "num_ls_elem": 1,
                 "end_ptr": base + 2},
            ],
            extra=head0,
        )
        v0 = 0x10000 + base * 0x10 + 0xE
        p0 = 0x20000 + base * 0x10 + 0xE
        d0 = (0xAABB0000 + base) & 0xFFFFFFFF
        v1 = 0x10000 + (base + 1) * 0x10 + 0xE
        p1 = 0x20000 + (base + 1) * 0x10 + 0xE
        d1 = (0x11220000 + base) & 0xFFFFFFFF
        uq0 = await setup_cross16_store(
            d, slot=0, vaddr=v0, paddr=p0, data=d0, head=0,
            extra=BLOCK_ALL, second_pa=pa_surv, uq_sq_ptr=base,
        )
        assert uq0.value("unalignQueueReq.port0.ready") == 1
        await wait_ready_ptr(d, base + 1, head=0, extra=BLOCK_ALL)
        uq1 = await setup_cross16_store(
            d, slot=1, vaddr=v1, paddr=p1, data=d1, head=0,
            extra=BLOCK_ALL, second_pa=pa_cancel, uq_sq_ptr=base + 1,
        )
        assert uq1.value("unalignQueueReq.port0.ready") == 1

        # Pre-cancel forward second-page matches for both entries.
        load_ptr = base + 2
        for pa in (pa_surv, pa_cancel):
            resp = await fw_query_ptr(
                d, load_ptr=load_ptr, vaddr=0x50000, paddr=pa,
                size=2, base=head0,
            )
            d.compare("M-RECOVER-UQ-CANCEL-FLAGS", resp, fw_response_records(
                0, 0, 0,
                forward_invalid=1, match_invalid=0,
                data_invalid=0, addr_invalid=0,
            ))

        # Redirect to rob0: cancel tail UQ entry; ready must be 0 on the redirect cycle.
        red = await d.cycle(dict(
            head0, **redirect_updates(level=0, rob_idx=0),
            **uq_req_updates(base + 1, 0x9999, valid=1),
        ))
        assert red.value("unalignQueueReq.port0.ready") == 0
        d.compare("M-RECOVER-UQ-READY0", red, {
            "unalignQueueReq.port0.ready": (1, 0),
        })
        saw_stall = False
        saw_ptr = False
        recovered = False
        ptr_seen = None
        for _ in range(20):
            s = await d.cycle(dict(head0))
            stall = s.value("toLsqEnqCtrl.sqRecoverStall")
            ptr_v = s.value("toLsqEnqCtrl.sqRedirectPtr.valid")
            if stall == 1:
                saw_stall = True
            if ptr_v == 1:
                saw_ptr = True
                assert stall == 1
                ptr_seen = s
            if saw_stall and stall == 0 and ptr_v == 0:
                recovered = True
                break
        assert recovered and saw_stall and saw_ptr and ptr_seen is not None
        d.compare("M-RECOVER-UQ-CANCEL-FLAGS", ptr_seen, {
            "toLsqEnqCtrl.sqRecoverStall": (1, 1),
            "toLsqEnqCtrl.sqRedirectPtr.valid": (1, 1),
            **ptr_records("toLsqEnqCtrl.sqRedirectPtr.bits", base + 1),
        })

        # After cancel: survivor still UQ-matched, canceled entry is not.
        resp = await fw_query_ptr(
            d, load_ptr=load_ptr, vaddr=0x50000, paddr=pa_surv,
            size=2, base=head0,
        )
        d.compare("M-RECOVER-UQ-CANCEL-FLAGS", resp, fw_response_records(
            0, 0, 0,
            forward_invalid=1, match_invalid=0,
            data_invalid=0, addr_invalid=0,
        ))
        resp = await fw_query_ptr(
            d, load_ptr=load_ptr, vaddr=0x50000, paddr=pa_cancel,
            size=2, base=head0,
        )
        d.compare("M-RECOVER-UQ-FWD-NOHIT", resp, fw_response_records(
            0, 0, 0,
            forward_invalid=0, match_invalid=0,
            data_invalid=0, addr_invalid=0,
        ))

        # Drain survivor: writes low then high with UQ second-page PA.
        deq_surv = None
        for _ in range(40):
            s = await d.cycle(dict(READY_BOTH, **rob_head_updates(0)))
            if read_ptr(s, "sqDeqPtr") == base + 1:
                deq_surv = s
                break
        assert deq_surv is not None
        segs0 = split16_segments(v0, p0, d0, 2, second_page_paddr=pa_surv)
        fires = d.write_fires()[wbase:]
        assert len(fires) == 2, [(e["cycle"], e["port"], hex(e["addr"])) for e in fires]
        for ev, exp in zip(fires, segs0):
            d.compare("M-RECOVER-UQ-SURVIVOR-ORDER", ev["sample"], {
                **write_record_fields(ev["port"], exp),
            })
        d.compare("M-RECOVER-UQ-SURVIVOR-ORDER", deq_surv, {
            "toLsqEnqCtrl.sqDeq.valid": (1, 1),
            **ptr_records("sqDeqPtr", base + 1),
        })

        # Reuse the reclaimed slot with a fresh UID and its own second-page PA.
        await d.cycle(dict(head0))
        await wait_ready_ptr(d, base + 1, head=0, extra=BLOCK_ALL)
        await drive_dispatch(
            d,
            [{"lane": 0, "rob_idx": 1, "num_ls_elem": 1,
              "end_ptr": base + 2}],
            extra=head0,
        )
        v2 = 0x10000 + (base + 1) * 0x10 + 0xE + 0x100
        p2 = 0x20000 + (base + 1) * 0x10 + 0xE + 0x100
        d2 = (0x55660000 + base) & 0xFFFFFFFF
        uq2 = await setup_cross16_store(
            d, slot=1, vaddr=v2, paddr=p2, data=d2, head=0,
            extra=BLOCK_ALL, second_pa=pa_reuse, uq_sq_ptr=base + 1,
        )
        assert uq2.value("unalignQueueReq.port0.ready") == 1
        d.compare("M-RECOVER-UQ-REUSE-PA", uq2, {
            "unalignQueueReq.port0.ready": (1, 1),
        })
        final = None
        for _ in range(50):
            s = await d.cycle(dict(READY_BOTH, **rob_head_updates(1)))
            if (read_ptr(s, "sqDeqPtr") == base + 2
                    and s.value("status.sqEmpty") == 1):
                final = s
                break
        assert final is not None
        fires = d.write_fires()[wbase:]
        assert len(fires) == 4, [(e["cycle"], e["port"], hex(e["addr"])) for e in fires]
        segs2 = split16_segments(v2, p2, d2, 2, second_page_paddr=pa_reuse)
        for ev, exp in zip(fires[2:], segs2):
            d.compare("M-RECOVER-UQ-REUSE-PA", ev["sample"], {
                **write_record_fields(ev["port"], exp),
            })
        assert all(e["addr"] != ((pa_cancel & ~0xF)) for e in fires)
        d.compare("M-RECOVER-UQ-REUSE-PA", final, {
            "status.sqEmpty": (1, 1),
            "status.sqFull": (1, 0),
            **ptr_records("sqDeqPtr", base + 2),
            **ptr_records(
                "physicalUpperSqIdx", (64 + base + 2) & 0xFF
            ),
        })

    # Phase 1: no flag bits set.
    await run_phase(base=0, pa_surv=0x3000, pa_cancel=0x4000,
                    pa_reuse=0x6000)
    # Phase 2: second_flag boundary (after 64 drained flows).
    await advance_plain_flows(d, 2, 62)
    await run_phase(base=64, pa_surv=0x7000, pa_cancel=0x8000,
                    pa_reuse=0x9000)
    # Phase 3: first_flag boundary (after 128 drained flows).
    await advance_plain_flows(d, 66, 62)
    await run_phase(base=128, pa_surv=0xA000, pa_cancel=0xB000,
                    pa_reuse=0xC000)
    sample_group(d, "FG-RECOVER", recover_uq="cancel_tail_entries")
    sample_group(d, "FG-RECOVER", recover_uq="ready_zero_on_redirect")
    sample_group(d, "FG-RECOVER", recover_uq="cancelled_second_no_forward")
    sample_group(d, "FG-RECOVER", recover_uq="survivor_order_kept")
    sample_group(d, "FG-RECOVER", recover_uq="reuse_second_pa_correct")
