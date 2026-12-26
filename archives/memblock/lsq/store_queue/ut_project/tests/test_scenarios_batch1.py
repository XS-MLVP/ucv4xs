"""Batch 1 StoreQueue scenario implementations on the real DUT."""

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


READY_BOTH = {
    "writeToSbuffer.port0.req.ready": 1,
    "writeToSbuffer.port1.req.ready": 1,
}


async def advance_rob(driver, sequence, ready=None, extra=None, tail_cycles=0):
    """Cycle through an explicit robHeadPtr sequence and settle cycles."""
    controls = dict(READY_BOTH)
    if ready:
        controls.update(ready)
    for head in sequence:
        upd = dict(controls)
        if extra:
            upd.update(extra)
        upd.update(rob_head_updates(head))
        await driver.cycle(upd)
    for _ in range(tail_cycles):
        upd = dict(controls)
        if extra:
            upd.update(extra)
        if sequence:
            upd.update(rob_head_updates(sequence[-1]))
        await driver.cycle(upd)


def assert_ptr(driver, matrix_id, sample, prefix, expected):
    driver.compare(matrix_id, sample, ptr_records(prefix, expected))


@pytest.mark.scenario("S-DISPATCH-SPARSE")
@pytest.mark.asyncio
async def test_dispatch_sparse(env):
    driver = ScenarioDriver(env)
    await driver.reset()

    # One sparse dispatch: accepted lanes are lane0 (slot 0) and lane5 (slot 1).
    # Lane1 is valid=0, lane3/lane7 are needAlloc=0 and must have no side effect.
    await drive_dispatch(
        driver,
        [
            {"lane": 0, "valid": 1, "need_alloc": 1, "rob_idx": 0,
             "num_ls_elem": 1, "end_ptr": 1},
            {"lane": 1, "valid": 0, "need_alloc": 1, "rob_idx": 5,
             "num_ls_elem": 1, "end_ptr": 5},
            {"lane": 3, "valid": 1, "need_alloc": 0, "rob_idx": 6,
             "num_ls_elem": 1, "end_ptr": 6},
            {"lane": 5, "valid": 1, "need_alloc": 1, "rob_idx": 1,
             "num_ls_elem": 1, "end_ptr": 2},
            {"lane": 7, "valid": 1, "need_alloc": 0, "rob_idx": 7,
             "num_ls_elem": 0, "end_ptr": 7},
        ],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )

    store0 = {"slot": 0, "rob": 0, "vaddr": 0x1000, "paddr": 0x2000,
              "data": 0x1111222233334444, "size": 3}
    store1 = {"slot": 1, "rob": 1, "vaddr": 0x2004, "paddr": 0x2004,
              "data": 0x5566778899AABBCC, "size": 2}
    await drive_single_store_setup(driver, **store0, rob_head=0, extra=READY_BOTH)
    await drive_single_store_setup(driver, **store1, rob_head=0, extra=READY_BOTH)

    # Keep slot0 permitted, then advance ROB head for the second accepted lane.
    await advance_rob(driver, [0, 0, 1, 1, 2, 2], tail_cycles=12)

    expected = [
        logical_store_fields(s["vaddr"], s["paddr"], s["data"], s["size"])
        for s in (store0, store1)
    ]
    observed = compare_write_events(driver, "M-DISPATCH-LANE-ORDER", expected)
    assert [e["port"] for e in observed] == [0, 0] or [e["port"] for e in observed] == [0, 1]

    # Completion and filtered lanes: exactly two flows settle, no extra output.
    assert len(observed) == 2
    assert all(e["addr"] in (0x2000, 0x2000) for e in observed)
    final = driver.last()
    assert read_ptr(final, "sqDeqPtr") == 2
    driver.compare(
        "M-DISPATCH-FILTER",
        final,
        {
            "status.sqEmpty": (1, 1),
            "status.sqFull": (1, 0),
            **ptr_records("sqDeqPtr", 2),
            **ptr_records("physicalUpperSqIdx", (2 + 64) & 0xFF),
        },
    )
    assert sum(ev["bits"] for ev in driver.sqdeq_events()) == 2
    sample_group(driver, "FG-DISPATCH", lane_pattern="sparse_multi_lane")
    sample_group(driver, "FG-DISPATCH", lane_pattern="filtered_mixed")
    sample_group(driver, "FG-DISPATCH", lane_order="compressed_in_lane_order")
    sample_group(driver, "FG-DISPATCH", lane_order="filtered_no_side_effect")


@pytest.mark.scenario("S-DISPATCH-MULTIFLOW")
@pytest.mark.asyncio
async def test_dispatch_multiflow(env):
    driver = ScenarioDriver(env)
    await driver.reset()

    # lane0: zero-flow uop rob0; lane2: two-flow uop rob1 (slots 0,1);
    # lane5: single-flow uop rob2 (slot 2).
    await drive_dispatch(
        driver,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 0, "end_ptr": 0},
            {"lane": 2, "rob_idx": 1, "num_ls_elem": 2, "end_ptr": 2},
            {"lane": 5, "rob_idx": 2, "num_ls_elem": 1, "end_ptr": 3},
        ],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )

    flow0 = {"slot": 0, "rob": 1, "vaddr": 0x1000, "paddr": 0x2000,
             "data": 0x1111222233334444, "size": 3}
    flow1 = {"slot": 1, "rob": 1, "vaddr": 0x1004, "paddr": 0x2004,
             "data": 0x5566778899AABBCC, "size": 2}
    flow2 = {"slot": 2, "rob": 2, "vaddr": 0x1008, "paddr": 0x2008,
             "data": 0xDEADBEEFCAFEBABE, "size": 2}

    await drive_single_store_setup(driver, **flow0, rob_head=0, extra=READY_BOTH)
    await drive_single_store_setup(driver, **flow2, rob_head=0, extra=READY_BOTH)
    # The zero-flow uop must not consume a physical slot: the two-flow uop
    # starts at slot0 (ready prefix advances to 1, blocked by the slot1 hole)
    # and the following single-flow uop is at slot2.
    driver.compare("M-MULTIFLOW-ZERO", driver.last(), {
        "status.sqEmpty": (1, 0),
        **ptr_records("toLoadQueue.stAddrReadySqPtr", 1),
        **ptr_records("toLoadQueue.stDataReadySqPtr", 1),
    })
    await advance_rob(driver, [0, 0, 1, 1, 2, 2], tail_cycles=6)

    # Before flow1 is even written, flow0 may complete but flow2 must wait.
    mid_writes = driver.write_fires()
    assert len(mid_writes) == 1, [(e["cycle"], hex(e["addr"])) for e in mid_writes]
    assert read_ptr(driver.last(), "sqDeqPtr") == 1
    driver.compare(
        "M-MULTIFLOW-EARLY-NO",
        mid_writes[0]["sample"],
        write_record_fields(mid_writes[0]["port"],
                            logical_store_fields(flow0["vaddr"], flow0["paddr"],
                                                 flow0["data"], flow0["size"])),
    )
    driver.compare(
        "M-MULTIFLOW-EARLY-NO",
        driver.last(),
        {
            "status.sqEmpty": (1, 0),
            **ptr_records("sqDeqPtr", 1),
        },
    )

    # Now make the last flow of the multi-flow uop ready and let both flows drain.
    await drive_single_store_setup(driver, **flow1, rob_head=2, extra=READY_BOTH)
    await advance_rob(driver, [2, 2, 3, 3], tail_cycles=16)

    expected = [
        logical_store_fields(s["vaddr"], s["paddr"], s["data"], s["size"])
        for s in (flow0, flow1, flow2)
    ]
    compare_write_events(driver, "M-MULTIFLOW-CONTIG", expected)

    final = driver.last()
    assert read_ptr(final, "sqDeqPtr") == 3
    driver.compare(
        "M-MULTIFLOW-LAST-RETIRE",
        final,
        {
            "status.sqEmpty": (1, 1),
            **ptr_records("sqDeqPtr", 3),
            **ptr_records("physicalUpperSqIdx", (3 + 64) & 0xFF),
        },
    )
    # Zero-flow uop produced no write and did not add a physical flow.
    assert all(e["addr"] != 0 for e in driver.write_fires())
    assert sum(ev["bits"] for ev in driver.sqdeq_events()) == 3
    sample_group(driver, "FG-DISPATCH", multiflow_count="zero_flow")
    sample_group(driver, "FG-DISPATCH", multiflow_count="multi_flow")
    sample_group(driver, "FG-DISPATCH", multiflow_count="single_flow")
    sample_group(driver, "FG-DISPATCH", multiflow_retire="early_flow_no_retire")
    sample_group(driver, "FG-DISPATCH", multiflow_retire="last_flow_retires_once")
    sample_group(driver, "FG-DISPATCH", multiflow_retire="next_uop_starts_after_retire")



async def run_uncache_flow(driver, *, kind, rob, slot, vaddr, paddr, data, size=2,
                           fu_op=0, base_ready=None, max_cycles=24):
    """Drive one NC or MMIO/IO store through its uncache handshake."""
    ctrl = {"toUncacheBuffer.req.ready": 1, "writeBack.ready": 1}
    if base_ready:
        ctrl.update(base_ready)
    req_seen = False
    resp_sent = False
    for _ in range(max_cycles):
        upd = dict(ctrl)
        upd.update(rob_head_updates(rob))
        if req_seen and not resp_sent:
            if kind == "nc":
                upd["toUncacheBuffer.idResp.valid"] = 1
                upd["toUncacheBuffer.idResp.bits.is2lq"] = 0
            else:
                upd["toUncacheBuffer.resp.valid"] = 1
            resp_sent = True
        s = await driver.cycle(upd)
        if (s.value("toUncacheBuffer.req.valid") == 1
                and ctrl.get("toUncacheBuffer.req.ready", 0) == 1):
            req_seen = True
        if s.value("status.sqEmpty") == 1 and _ > 3:
            break
    return driver


@pytest.mark.scenario("S-CREDIT-MULTI-FLOW")
@pytest.mark.asyncio
async def test_credit_multiflow(env):
    driver = ScenarioDriver(env)
    await driver.reset()
    await drive_dispatch(
        driver,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 2, "end_ptr": 2},
            {"lane": 3, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 3},
        ],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    flow0 = {"slot": 0, "rob": 0, "vaddr": 0x1000, "paddr": 0x2000,
             "data": 0x1111222233334444, "size": 3}
    flow1 = {"slot": 1, "rob": 0, "vaddr": 0x1004, "paddr": 0x2004,
             "data": 0x5566778899AABBCC, "size": 2}
    next_flow = {"slot": 2, "rob": 1, "vaddr": 0x1008, "paddr": 0x2008,
                 "data": 0xDEADBEEFCAFEBABE, "size": 2}

    await drive_single_store_setup(driver, **flow0, rob_head=0, extra=READY_BOTH)
    await drive_single_store_setup(driver, **next_flow, rob_head=0, extra=READY_BOTH)
    await advance_rob(driver, [0, 0, 0, 0], tail_cycles=4)

    mid_writes = driver.write_fires()
    # Only the first flow of the multi-flow uop may release.
    assert len(mid_writes) == 1, [(e["cycle"], e["port"], hex(e["addr"]))
                                  for e in mid_writes]
    assert read_ptr(driver.last(), "sqDeqPtr") == 1
    mid = driver.last()
    driver.compare(
        "M-CREDIT-MULTI-NOEARLY",
        mid,
        {
            "status.sqEmpty": (1, 0),
            **ptr_records("sqDeqPtr", 1),
        },
    )
    assert sum(ev["bits"] for ev in driver.sqdeq_events()) == 1

    # Complete the last physical flow: the virtual uop may retire now.
    await drive_single_store_setup(driver, **flow1, rob_head=0, extra=READY_BOTH)
    await advance_rob(driver, [0, 0, 1, 1, 2, 2], tail_cycles=16)

    expected = [
        logical_store_fields(s["vaddr"], s["paddr"], s["data"], s["size"])
        for s in (flow0, flow1, next_flow)
    ]
    observed = compare_write_events(driver, "M-CREDIT-MULTI-NEXT", expected)
    assert len(observed) == 3
    # The next virtual uop's write must not appear before the second flow's write.
    assert observed[2]["cycle"] >= observed[1]["cycle"]

    final = driver.last()
    assert read_ptr(final, "sqDeqPtr") == 3
    driver.compare(
        "M-CREDIT-MULTI-RETIRE",
        final,
        {
            "status.sqEmpty": (1, 1),
            "status.sqFull": (1, 0),
            **ptr_records("sqDeqPtr", 3),
            **ptr_records("physicalUpperSqIdx", (3 + 64) & 0xFF),
        },
    )
    assert sum(ev["bits"] for ev in driver.sqdeq_events()) == 3
    sample_group(driver, "FG-CREDIT", multi_flow_feedback="early_flow_no_vsq_release")
    sample_group(driver, "FG-CREDIT", multi_flow_feedback="last_flow_vsq_retire")
    sample_group(driver, "FG-CREDIT", multi_flow_feedback="next_uop_after_retire")


@pytest.mark.scenario("S-CREDIT-PREFIX-MIXED")
@pytest.mark.asyncio
async def test_credit_prefix_mixed(env):
    # ---- ordinary cacheable store: real fire -> credit -> T+1 dequeue ----
    driver = ScenarioDriver(env)
    await driver.reset()
    await drive_dispatch(
        driver,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(rob_head_updates(0)),
    )
    store = {"slot": 0, "rob": 0, "vaddr": 0x1000, "paddr": 0x2000,
             "data": 0x1111222233334444, "size": 3}
    await drive_single_store_setup(
        driver, **store, rob_head=0,
        extra={"writeToSbuffer.port0.req.ready": 0,
               "writeToSbuffer.port1.req.ready": 0},
    )
    # Hold backpressure until the write request is visible; no credit/dequeue yet.
    await advance_rob(driver, [0], ready={"writeToSbuffer.port0.req.ready": 0,
                                         "writeToSbuffer.port1.req.ready": 0},
                      tail_cycles=5)
    hold = driver.last()
    assert hold.value("writeToSbuffer.port0.req.valid") == 1
    driver.compare(
        "M-CREDIT-ORDINARY",
        hold,
        {
            "toLsqEnqCtrl.sqDeq.valid": (1, 0),
            **ptr_records("sqDeqPtr", 0),
            "writeToSbuffer.port0.req.valid": (1, 1),
        },
    )
    # Release real fire at cycle T; dequeue/credit must appear at T+1 availability
    # (the dequeued pointer is observable two sampled edges later).
    fire_index = None
    for _ in range(8):
        s = await driver.cycle(dict(READY_BOTH, **rob_head_updates(0)))
        if (s.value("writeToSbuffer.port0.req.valid") == 1 and fire_index is None):
            fire_index = len(driver.history) - 1
            break
    assert fire_index is not None
    after_fire_1 = await driver.cycle(dict(READY_BOTH, **rob_head_updates(0)))
    after_fire_2 = await driver.cycle(dict(READY_BOTH, **rob_head_updates(0)))
    driver.compare(
        "M-CREDIT-PHASE-T1",
        after_fire_1,
        {**ptr_records("sqDeqPtr", 0)},
    )
    driver.compare(
        "M-CREDIT-PHASE-T1",
        after_fire_2,
        {
            "toLsqEnqCtrl.sqDeq.valid": (1, 1),
            "toLsqEnqCtrl.sqDeq.bits": (2, 1),
            **ptr_records("sqDeqPtr", 1),
        },
    )
    for _ in range(8):
        await driver.cycle(dict(READY_BOTH, **rob_head_updates(0)))
    final = driver.last()
    assert final.value("status.sqEmpty") == 1
    assert sum(ev["bits"] for ev in driver.sqdeq_events()) == 1
    sample_group(driver, "FG-DISPATCH", lane_pattern="single_lane")
    sample_group(driver, "FG-CREDIT", credit_source="ordinary_single_credit")
    sample_group(driver, "FG-CREDIT", credit_phase="t_plus_1_available")
    sample_group(driver, "FG-CREDIT", credit_safety="no_overflow")
    sample_group(driver, "FG-RETIRE", completion_events="ordinary_sbuf_fire")

    # ---- special NC/MMIO entries dequeue without consuming Sbuffer credit ----
    for kind, rob, slot, mmio, nc in (
        ("nc", 0, 0, 0, 1),
        ("mmio", 0, 0, 1, 0),
    ):
        d = ScenarioDriver(env)
        await d.reset()
        await drive_dispatch(
            d,
            [{"lane": 0, "rob_idx": rob, "num_ls_elem": 1, "end_ptr": 1}],
            extra=dict(rob_head_updates(rob)),
        )
        await drive_single_store_setup(
            d, slot=slot, rob=rob, vaddr=0x1004, paddr=0x3004,
            data=0xAABBCCDD, size=2, nc=nc, mmio=mmio, mem_back=1,
            rob_head=rob,
            extra={"toUncacheBuffer.req.ready": 1, "writeBack.ready": 1},
        )
        await run_uncache_flow(
            d, kind=kind, rob=rob, slot=slot, vaddr=0x1004,
            paddr=0x3004, data=0xAABBCCDD, size=2,
        )
        assert d.write_fires() == []
        reqs = d.uncache_req_fires()
        assert len(reqs) >= 1
        expected_fields = {
            "toUncacheBuffer.req.bits.addr": (48, 0x3004),
            "toUncacheBuffer.req.bits.vaddr": (50, 0x1004),
            "toUncacheBuffer.req.bits.data": (64, 0xAABBCCDD << 32),
            "toUncacheBuffer.req.bits.mask": (8, 0xF0),
            "toUncacheBuffer.req.bits.nc": (1, 1 if kind == "nc" else 0),
            "toUncacheBuffer.req.bits.memBackTypeMM": (1, 1),
        }
        d.compare("M-CREDIT-SPECIAL-NOCONSUME", reqs[0]["sample"], expected_fields)
        final = d.last()
        assert final.value("status.sqEmpty") == 1
        d.compare(
            "M-CREDIT-SPECIAL-NOCONSUME",
            final,
            {
                "status.sqEmpty": (1, 1),
                **ptr_records("sqDeqPtr", 1),
            },
        )
        sample_group(d, "FG-CREDIT", credit_source="special_no_credit")

    # ---- cross-16B store: low segment fires first, only tail gives 1 credit ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(rob_head_updates(0)),
    )
    vaddr, paddr, data, size = 0x100E, 0x200E, 0xAABBCCDD, 2
    common = dict(rob_head_updates(0))
    await d.cycle(
        sta_updates(0, sq_idx=0, vaddr=vaddr, paddr=paddr, size=size,
                    fu_op=0, is_unalign=1, cross16=1, is_last=0),
        std_updates(0, sq_idx=0, data=data, fu_op=0),
        common,
        {"writeToSbuffer.port0.req.ready": 1,
         "writeToSbuffer.port1.req.ready": 0},
    )
    await d.cycle(
        sta_updates(0, sq_idx=0, vaddr=vaddr, paddr=paddr, size=size,
                    fu_op=0, is_unalign=1, cross16=1, is_last=1),
        common,
        {"writeToSbuffer.port0.req.ready": 1,
         "writeToSbuffer.port1.req.ready": 0},
    )
    await d.cycle(
        stare_updates(0, is_last=1, mem_back=1),
        common,
        {"writeToSbuffer.port0.req.ready": 1,
         "writeToSbuffer.port1.req.ready": 0},
    )
    # Wait for the low segment request while port1 is blocked.
    low_seen = False
    for i in range(12):
        s = await d.cycle(common, {"writeToSbuffer.port0.req.ready": 1,
                                   "writeToSbuffer.port1.req.ready": 0})
        if s.value("writeToSbuffer.port0.req.valid") == 1:
            low_seen = True
            break
    assert low_seen
    # Low segment fire only: block both Sbuffer ports so the remaining tail
    # segment stays queued; dequeue must not advance before the tail fires.
    for _ in range(3):
        s = await d.cycle(common, {"writeToSbuffer.port0.req.ready": 0,
                                   "writeToSbuffer.port1.req.ready": 0})
        assert s.value("toLsqEnqCtrl.sqDeq.valid") == 0
        assert read_ptr(s, "sqDeqPtr") == 0
    # Now allow tail segment to fire.
    for _ in range(12):
        s = await d.cycle(dict(READY_BOTH, **common))
        if s.value("status.sqEmpty") == 1:
            break
    segs = split16_segments(vaddr, paddr, data, size)
    observed = compare_write_events(d, "M-CREDIT-CROSS16-TAIL", segs)
    assert len(observed) == 2
    final = d.last()
    assert read_ptr(final, "sqDeqPtr") == 1
    assert final.value("status.sqEmpty") == 1
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == 1
    sample_group(d, "FG-CREDIT", credit_source="cross16_tail_credit")

    # ---- only contiguous ready prefix dequeues under prefix-ready backpressure ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1},
            {"lane": 1, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2},
        ],
        extra=dict(rob_head_updates(0)),
    )
    s0 = {"slot": 0, "rob": 0, "vaddr": 0x1000, "paddr": 0x2000,
          "data": 0x0102030405060708, "size": 3}
    s1 = {"slot": 1, "rob": 1, "vaddr": 0x1008, "paddr": 0x2008,
          "data": 0x1112131415161718, "size": 3}
    await drive_single_store_setup(
        d, **s0, rob_head=0,
        extra={"writeToSbuffer.port0.req.ready": 0,
               "writeToSbuffer.port1.req.ready": 0},
    )
    await drive_single_store_setup(
        d, **s1, rob_head=1,
        extra={"writeToSbuffer.port0.req.ready": 0,
               "writeToSbuffer.port1.req.ready": 0},
    )
    await advance_rob(d, [0, 1], ready={"writeToSbuffer.port0.req.ready": 0,
                                        "writeToSbuffer.port1.req.ready": 0},
                      tail_cycles=4)
    # Prefix ready: only port0 ready lets only the head fire.
    prefix_fires = []
    for _ in range(10):
        s = await d.cycle(dict(rob_head_updates(1),
                               **{"writeToSbuffer.port0.req.ready": 1,
                                  "writeToSbuffer.port1.req.ready": 0}))
        prefix_fires = d.write_fires()
        if len(prefix_fires) >= 1:
            break
    assert len(prefix_fires) == 1
    assert prefix_fires[0]["port"] == 0
    assert read_ptr(d.last(), "sqDeqPtr") == 0
    # Release port1 ready: remaining entry fires in order.
    for _ in range(14):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(1)))
        if s.value("status.sqEmpty") == 1:
            break
    expected = [logical_store_fields(s0["vaddr"], s0["paddr"], s0["data"], s0["size"]),
                logical_store_fields(s1["vaddr"], s1["paddr"], s1["data"], s1["size"])]
    observed = compare_write_events(d, "M-CREDIT-PREFIX-ONLY", expected)
    assert len(observed) == 2
    assert d.last().value("status.sqEmpty") == 1
    assert read_ptr(d.last(), "sqDeqPtr") == 2
    sample_group(d, "FG-CREDIT", credit_phase="prefix_deq_only")



@pytest.mark.scenario("S-CREDIT-SPECIAL-ORDER")
@pytest.mark.asyncio
async def test_credit_special_order(env):
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1},
            {"lane": 1, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2},
        ],
        extra=dict(rob_head_updates(0)),
    )
    old_store = {"slot": 0, "rob": 0, "vaddr": 0x1000, "paddr": 0x2000,
                 "data": 0x1111222233334444, "size": 3}
    nc_store = {"slot": 1, "rob": 1, "vaddr": 0x1004, "paddr": 0x3004,
                "data": 0xAABBCCDD, "size": 2}
    blocked = {"writeToSbuffer.port0.req.ready": 0,
               "writeToSbuffer.port1.req.ready": 0}
    await drive_single_store_setup(
        d, **old_store, rob_head=0, nc=0, mmio=0, extra=dict(blocked)
    )
    await drive_single_store_setup(
        d, **nc_store, rob_head=0, nc=1, mmio=0, extra=dict(blocked)
    )
    # Advance ROB head so both entries commit while Sbuffer is blocked.
    await advance_rob(d, [0, 0, 1], ready=blocked, tail_cycles=3)

    # Process the younger NC while the older ordinary write is fully blocked.
    req_seen = False
    id_sent = False
    busy_low_after_id = False
    for _ in range(40):
        upd = dict(blocked)
        upd.update(rob_head_updates(1))
        upd["toUncacheBuffer.req.ready"] = 1
        if req_seen and not id_sent:
            upd["toUncacheBuffer.idResp.valid"] = 1
            upd["toUncacheBuffer.idResp.bits.is2lq"] = 0
            id_sent = True
        s = await d.cycle(upd)
        if s.value("toUncacheBuffer.req.valid") == 1:
            req_seen = True
        if id_sent and s.value("toRob.mmioBusy") == 0:
            busy_low_after_id = True
            break
    assert req_seen
    assert id_sent
    assert busy_low_after_id

    # Observe a few cycles in the dangerous window: NC completed while old
    # ordinary request consumed 0 and remains backpressured.
    for _ in range(4):
        s = await d.cycle(dict(blocked, **rob_head_updates(1)))
    assert d.write_fires() == []
    last = d.last()

    # M-CREDIT-ORDER-BLOCKED: old ordinary must not release / sqDeqPtr advance.
    d.compare(
        "M-CREDIT-ORDER-BLOCKED",
        last,
        {
            "toLsqEnqCtrl.sqDeq.valid": (1, 0),
            "writeToSbuffer.port0.req.valid": (1, 1),
            **ptr_records("sqDeqPtr", 0),
            "status.sqEmpty": (1, 0),
        },
    )

    # M-CREDIT-ORDER-HOLD: old request payload stays stable until real fire.
    hold_expected = write_record_fields(0, logical_store_fields(
        old_store["vaddr"], old_store["paddr"], old_store["data"], old_store["size"]
    ))
    hold_expected["writeToSbuffer.port0.req.valid"] = (1, 1)
    d.compare("M-CREDIT-ORDER-HOLD", last, hold_expected)
    # Compare a second sample several cycles earlier to prove stability.
    earlier = d.history[-3]
    d.compare("M-CREDIT-ORDER-HOLD", earlier, hold_expected)

    # Release Sbuffer backpressure: the old ordinary request must fire once,
    # then the prefix advances in order and the queue drains.
    for _ in range(20):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(1)))
        if s.value("status.sqEmpty") == 1:
            break
    fires = d.write_fires()
    assert len(fires) == 1, [(e["cycle"], e["port"], hex(e["addr"])) for e in fires]
    d.compare(
        "M-CREDIT-ORDER-HOLD",
        fires[0]["sample"],
        write_record_fields(0, logical_store_fields(
            old_store["vaddr"], old_store["paddr"],
            old_store["data"], old_store["size"]
        )),
    )
    final = d.last()
    assert read_ptr(final, "sqDeqPtr") == 2
    assert final.value("status.sqEmpty") == 1
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == 2
    sample_group(d, "FG-CREDIT", credit_phase="special_order_blocked")



def fw_mask_records(lane: int, mask16: int) -> dict:
    return {
        f"forward.lane{lane}.s2Resp.bits.forwardMask.byte{b}": (1, (mask16 >> b) & 1)
        for b in range(16)
    }


def fw_data_records(lane: int, data128: int, mask16: int) -> dict:
    # Only masked byte lanes have promised data.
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


def store_byte_mask(vaddr: int, size: int) -> int:
    nbytes = 1 << size
    return (((1 << nbytes) - 1) << (vaddr & 0xF)) & 0xFFFF


def expected_forward_hit(store_vaddr: int, store_data: int, store_size: int,
                         load_vaddr: int, load_size: int):
    store_start = store_vaddr & 0xF
    load_start = load_vaddr & 0xF
    store_mask = store_byte_mask(store_vaddr, store_size)
    load_mask = store_byte_mask(load_vaddr, load_size)
    mask = store_mask & load_mask
    data_bytes = bytearray(16)
    for lane_byte in range(16):
        if (mask >> lane_byte) & 1:
            idx = lane_byte - store_start
            if 0 <= idx < 16:
                data_bytes[lane_byte] = (store_data >> (8 * idx)) & 0xFF
    data = int.from_bytes(data_bytes, "little")
    return mask, data


async def forward_query_response(driver, *, lane=0, vaddr, sq_idx, paddr,
                                 size=2, sq_first=0, sq_second=0,
                                 load_wait_bit=0, load_wait_strict=0,
                                 wait_sq_idx=0, wait_first=0, wait_second=0):
    base = {"fromRob.robHeadPtr.flag": 0, "fromRob.robHeadPtr.value": 0,
            "fromRob.robHeadPtr.isFormer": 0}
    await driver.cycle(dict(base, **forward_s0_updates(
        lane, vaddr=vaddr, sq_idx=sq_idx, size=size,
        sq_first=sq_first, sq_second=sq_second,
        load_wait_bit=load_wait_bit, load_wait_strict=load_wait_strict,
        wait_sq_idx=wait_sq_idx, wait_first=wait_first, wait_second=wait_second,
    )))
    await driver.cycle(dict(base, **forward_s1_updates(lane, paddr=paddr, s1_kill=0)))
    resp = await driver.cycle(dict(base, **forward_s1_updates(lane, paddr=paddr, s1_kill=0)))
    # One trailing cycle checks no repeated response.
    tail = await driver.cycle(dict(base))
    return resp, tail


def compare_forward_response(driver, matrix_id, lane, resp, mask, data,
                             **flags):
    assert resp.value(f"forward.lane{lane}.s2Resp.valid") == 1
    driver.compare(
        matrix_id,
        resp,
        {
            f"forward.lane{lane}.s2Resp.valid": (1, 1),
            **fw_mask_records(lane, mask),
            **fw_data_records(lane, data, mask),
            **fw_flag_records(lane, **flags),
        },
    )


@pytest.mark.scenario("S-FWD-MATCH-ORDER")
@pytest.mark.asyncio
async def test_fwd_match_order(env):
    # ---- youngest older candidate and no-overlap / same-index no-hit ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1},
            {"lane": 1, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 2},
        ],
        extra=dict(rob_head_updates(0)),
    )
    store_a = {"slot": 0, "rob": 0, "vaddr": 0x1000, "paddr": 0x2000,
               "data": 0x1122334455667788, "size": 3}
    store_b = {"slot": 1, "rob": 0, "vaddr": 0x1004, "paddr": 0x2004,
               "data": 0xAABBCCDD, "size": 2}
    await drive_single_store_setup(d, **store_a, rob_head=0)
    await drive_single_store_setup(d, **store_b, rob_head=0)

    # Both slots 0 and 1 are older than sqIdx=2 and overlap bytes 4..7;
    # youngest slot1 (storeB) must be selected and covers the full load.
    exp_mask, exp_data = expected_forward_hit(
        store_b["vaddr"], store_b["data"], store_b["size"], 0x1004, 2
    )
    resp, tail = await forward_query_response(
        d, vaddr=0x1004, sq_idx=2, paddr=0x2004, size=2
    )
    compare_forward_response(d, "M-FWD-MATCH-YOUNGEST", 0, resp,
                             exp_mask, exp_data)
    assert tail.value("forward.lane0.s2Resp.valid") == 0
    sample_group(d, "FG-FORWARD", fwd_match_select="youngest_older_selected")

    # Multi-hit whose selected youngest store does not fully cover the load
    # must request replay via forwardInvalid (load bytes 0..7 vs storeB 4..7).
    resp, tail = await forward_query_response(
        d, vaddr=0x1000, sq_idx=2, paddr=0x2000, size=3
    )
    d.compare(
        "M-FWD-MATCH-MULTI-REPLAY",
        resp,
        {
            "forward.lane0.s2Resp.valid": (1, 1),
            **fw_flag_records(0, forward_invalid=1, match_invalid=0),
        },
    )
    assert tail.value("forward.lane0.s2Resp.valid") == 0
    sample_group(d, "FG-FORWARD", fwd_match_select="multi_hit_incomplete_replay")

    # Non-overlapping address returns no hit and no invalid flags.
    resp, tail = await forward_query_response(
        d, vaddr=0x5000, sq_idx=2, paddr=0x9000, size=2
    )
    compare_forward_response(d, "M-FWD-MATCH-NOHIT", 0, resp, 0, 0)
    assert tail.value("forward.lane0.s2Resp.valid") == 0

    # Load sqIdx=0 has no older entry (same entry is not older).
    resp, tail = await forward_query_response(
        d, vaddr=0x1004, sq_idx=0, paddr=0x2004, size=2
    )
    compare_forward_response(d, "M-FWD-MATCH-NOHIT", 0, resp, 0, 0)

    # Invalid address entry (tlbMiss prevented addrValid) must not match.
    d2 = ScenarioDriver(env)
    await d2.reset()
    await drive_dispatch(
        d2,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(rob_head_updates(0)),
    )
    await drive_single_store_setup(
        d2, slot=0, rob=0, vaddr=0x1004, paddr=0x2004,
        data=0xAABBCCDD, size=2, tlb_miss=1, rob_head=0,
    )
    resp, tail = await forward_query_response(
        d2, vaddr=0x1004, sq_idx=1, paddr=0x2004, size=2
    )
    compare_forward_response(d2, "M-FWD-MATCH-NOHIT", 0, resp, 0, 0)
    sample_group(d, "FG-FORWARD", fwd_match_select="no_match_no_hit")
    sample_group(d2, "FG-FORWARD", fwd_match_select="no_match_no_hit")

    # ---- wrap-around: advance physical pointer through 64 completed flows ----
    dw = ScenarioDriver(env)
    await dw.reset()
    for i in range(64):
        slot = i & 0x3F
        await drive_dispatch(
            dw,
            [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": i + 1}],
            extra=dict(READY_BOTH, **rob_head_updates(0)),
        )
        await drive_single_store_setup(
            dw, slot=slot, rob=0, vaddr=0x1000 + slot * 0x10,
            paddr=0x2000 + slot * 0x10, data=0x01020304,
            size=2, rob_head=0, extra=READY_BOTH,
        )
        reached = False
        for _ in range(14):
            s = await dw.cycle(dict(READY_BOTH, **rob_head_updates(0)))
            if read_ptr(s, "sqDeqPtr") == i + 1:
                reached = True
                break
        assert reached, f"flow {i} did not dequeue"
    assert read_ptr(dw.last(), "sqDeqPtr") == 64
    for _ in range(24):
        s = await dw.cycle(dict(READY_BOTH, **rob_head_updates(0)))
        if s.value("status.sqEmpty") == 1:
            break
    assert dw.last().value("status.sqEmpty") == 1

    # New store after wrap reuses physical slot0 while deqPtr has flag bits.
    wrap_store = {"slot": 0, "rob": 0, "vaddr": 0x1100, "paddr": 0x2100,
                  "data": 0xDEADBEEF, "size": 2}
    blocked = {"writeToSbuffer.port0.req.ready": 0,
               "writeToSbuffer.port1.req.ready": 0}
    await drive_dispatch(
        dw,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 65}],
        extra=dict(blocked, **rob_head_updates(0)),
    )
    await drive_single_store_setup(dw, **wrap_store, rob_head=0, extra=blocked)
    await dw.cycle(dict(blocked, **rob_head_updates(0)))
    assert read_ptr(dw.last(), "sqDeqPtr") == 64
    exp_mask, exp_data = expected_forward_hit(
        wrap_store["vaddr"], wrap_store["data"], wrap_store["size"], 0x1100, 2
    )
    # sqIdx=65 = second_flag=1, value=1 (first_flag=0)
    resp, tail = await forward_query_response(
        dw, vaddr=0x1100, sq_idx=1, sq_second=1, paddr=0x2100, size=2
    )
    compare_forward_response(dw, "M-FWD-MATCH-WRAP", 0, resp,
                             exp_mask, exp_data)
    assert tail.value("forward.lane0.s2Resp.valid") == 0
    sample_group(dw, "FG-FORWARD", fwd_match_special="wrap_flag_match")



@pytest.mark.scenario("S-CAP-FULL-BOUNDARY")
@pytest.mark.asyncio
async def test_cap_full_boundary(env):
    d = ScenarioDriver(env)
    await d.reset()
    blocked = {"writeToSbuffer.port0.req.ready": 0,
               "writeToSbuffer.port1.req.ready": 0}

    stores = []
    # Fill the 64-slot physical window: 8 waves of 8 lanes, one flow each.
    for wave in range(8):
        lanes = []
        for lane in range(8):
            slot = wave * 8 + lane
            stores.append({
                "slot": slot,
                "vaddr": 0x10000 + slot * 0x10,
                "paddr": 0x20000 + slot * 0x10,
                "data": (0x10000000 * (slot + 1) + 0x0000000102030405) & ((1 << 128) - 1),
                "size": 2,
            })
            lanes.append({
                "lane": lane, "rob_idx": 0, "num_ls_elem": 1,
                "end_ptr": slot + 1,
            })
        await drive_dispatch(d, lanes, extra=dict(blocked, **rob_head_updates(0)))
    sample_group(d, "FG-DISPATCH", lane_pattern="all_lanes")

    for st in stores:
        await drive_single_store_setup(
            d, slot=st["slot"], rob=0, vaddr=st["vaddr"],
            paddr=st["paddr"], data=st["data"], size=st["size"],
            rob_head=0, extra=blocked,
        )

    # Let commit/precommit settle; nothing may drain while blocked.
    await advance_rob(d, [0], ready=blocked, tail_cycles=8)
    assert d.write_fires() == []
    mid = d.last()
    assert read_ptr(mid, "sqDeqPtr") == 0
    d.compare(
        "M-CAP-FULL-EMPTY-REL",
        mid,
        {
            "status.sqEmpty": (1, 0),
            **ptr_records("sqDeqPtr", 0),
            **ptr_records("physicalUpperSqIdx", 64),
        },
    )
    sample_group(d, "FG-CAPACITY", capacity_boundary="empty_and_upper_constraint")
    # FC-CAP-FULL basis=open: record the measured io_sqFull at the legal 64-slot
    # physical window in the capture=False diagnostic group; this is not a formal
    # hit claim and full_asserted_observed is unreachable on this RTL.
    sample_diag_group(
        d,
        "DIAG-CAPACITY-OPEN",
        full_boundary_observation=(
            "full_asserted_observed"
            if mid.value("status.sqFull") == 1
            else "full_not_asserted_at_64_slot_window"
        ),
        open_basis="threshold_parameters_missing",
    )
    assert len(d.history) > 0
    accepted = mid.value("toLoadQueue.stAddrReadySqPtr.value")
    assert 0 <= accepted <= 0x3F

    # Release the downstream: all 64 accepted flows must complete once.
    for _ in range(240):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(0)))
        if s.value("status.sqEmpty") == 1:
            break
    expected = [
        logical_store_fields(st["vaddr"], st["paddr"], st["data"], st["size"])
        for st in stores
    ]
    observed = compare_write_events(d, "M-CAP-ACCEPTED-SETTLE", expected)
    assert len(observed) == 64
    final = d.last()
    assert read_ptr(final, "sqDeqPtr") == 64
    assert final.value("status.sqEmpty") == 1
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == 64
    d.compare(
        "M-CAP-FULL-EMPTY-REL",
        final,
        {
            "status.sqEmpty": (1, 1),
            "status.sqFull": (1, 0),
            **ptr_records("sqDeqPtr", 64),
            **ptr_records("physicalUpperSqIdx", 128),
        },
    )
    sample_group(d, "FG-CAPACITY", capacity_boundary="accepted_within_capacity")

    # After full release a new UID allocates and completes.
    new_store = {"slot": 0, "rob": 0, "vaddr": 0x12000, "paddr": 0x22000,
                 "data": 0xFEDCBA9876543210, "size": 3}
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 65}],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    await drive_single_store_setup(d, **new_store, rob_head=0, extra=READY_BOTH)
    for _ in range(32):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(0)))
        if s.value("status.sqEmpty") == 1 and len(d.write_fires()) >= 65:
            break
    fires = d.write_fires()
    assert len(fires) == 65
    d.compare(
        "M-CAP-FULL-RELEASE-NEW",
        fires[-1]["sample"],
        write_record_fields(fires[-1]["port"], logical_store_fields(
            new_store["vaddr"], new_store["paddr"],
            new_store["data"], new_store["size"]
        )),
    )
    after_new = d.last()
    assert read_ptr(after_new, "sqDeqPtr") == 65
    d.compare(
        "M-CAP-FULL-RELEASE-NEW",
        after_new,
        {
            "status.sqEmpty": (1, 1),
            **ptr_records("sqDeqPtr", 65),
        },
    )
    sample_group(d, "FG-CAPACITY", capacity_boundary="full_released_new_uid_completed")
    sample_group(d, "FG-CAPACITY", drain_outcome="full_release_new_alloc")


@pytest.mark.scenario("S-CAP-DRAIN-MIXED")
@pytest.mark.asyncio
async def test_cap_drain_mixed(env):
    d = ScenarioDriver(env)
    await d.reset()

    # Mixed queue: 6 ordinary, 2 NC, 2 MMIO, 1 CBO.zero = 11 flows.
    entries = [
        ("ord", 0x1000, 0x2000, 0x1122334455667788, 3),
        ("ord", 0x1010, 0x2010, 0x8877665544332211, 3),
        ("nc", 0x1020, 0x3020, 0xA1B2C3D4, 2),
        ("ord", 0x1030, 0x2030, 0x0102030405060708, 3),
        ("mmio", 0x1040, 0x3040, 0xDEADBEEF, 2),
        ("ord", 0x1050, 0x2050, 0xCAFEBABE12345678, 3),
        ("zero", 0x1060, 0x2060, 0x0, 2),
        ("ord", 0x1070, 0x2070, 0x5566778811223344, 3),
        ("nc", 0x1080, 0x3080, 0x0BADF00D, 2),
        ("mmio", 0x1090, 0x3090, 0xC001D00D, 2),
        ("ord", 0x10A0, 0x20A0, 0xFFFFFFFF00000000, 3),
    ]
    blocked = {"writeToSbuffer.port0.req.ready": 0,
               "writeToSbuffer.port1.req.ready": 0}
    await drive_dispatch(
        d,
        [{"lane": e, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": e + 1}
         for e in range(8)],
        extra=dict(blocked, **rob_head_updates(0)),
    )
    await drive_dispatch(
        d,
        [{"lane": e - 8, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": e + 1}
         for e in range(8, len(entries))],
        extra=dict(blocked, **rob_head_updates(0)),
    )
    for slot, (kind, vaddr, paddr, data, size) in enumerate(entries):
        fu_op = 7 if kind == "zero" else 0
        await drive_single_store_setup(
            d, slot=slot, rob=0, vaddr=vaddr, paddr=paddr,
            data=data, size=size, fu_op=fu_op,
            nc=1 if kind == "nc" else 0,
            mmio=1 if kind == "mmio" else 0,
            mem_back=1, rob_head=0, extra=blocked,
        )
    await advance_rob(d, [0], ready=blocked, tail_cycles=8)

    # Stop dispatch and drain under deterministic fair backpressure.
    pending_resp = None
    max_cycles = 400
    for cyc in range(max_cycles):
        ready_flags = 0 if (cyc % 4 == 0) else (1 if (cyc % 4 != 1) else 3)
        upd = dict(rob_head_updates(0))
        upd["writeToSbuffer.port0.req.ready"] = 1 if ready_flags & 1 else 0
        upd["writeToSbuffer.port1.req.ready"] = 1 if ready_flags & 2 else 0
        upd["sbufferCtrl.resp.empty"] = 1
        upd["toUncacheBuffer.req.ready"] = 0 if (cyc % 3 == 0) else 1
        upd["writeBack.ready"] = 0 if (cyc % 5 == 0) else 1
        upd["toDCache.req.ready"] = 1
        if pending_resp == "nc":
            upd["toUncacheBuffer.idResp.valid"] = 1
            upd["toUncacheBuffer.idResp.bits.is2lq"] = 0
        elif pending_resp == "mmio":
            upd["toUncacheBuffer.resp.valid"] = 1
        s = await d.cycle(upd)
        if (s.value("toUncacheBuffer.req.valid") == 1
                and upd["toUncacheBuffer.req.ready"] == 1):
            pending_resp = "nc" if s.value("toUncacheBuffer.req.bits.nc") == 1 else "mmio"
        else:
            pending_resp = None
        if s.value("status.sqEmpty") == 1 and cyc > 20:
            break
    final = d.last()
    assert final.value("status.sqEmpty") == 1
    assert read_ptr(final, "sqDeqPtr") == len(entries)

    ord_writes = []
    for slot, (kind, vaddr, paddr, data, size) in enumerate(entries):
        if kind == "ord":
            ord_writes.append(logical_store_fields(vaddr, paddr, data, size))
        elif kind == "zero":
            f = logical_store_fields(vaddr, paddr, 0, size)
            f["wline"] = 1
            ord_writes.append(f)
    observed = compare_write_events(d, "M-CAP-DRAIN-ALL-ONCE", ord_writes)
    assert len(observed) == len(ord_writes)

    reqs = d.uncache_req_fires()
    expected_special = [e for e in entries if e[0] in ("nc", "mmio")]
    assert len(reqs) == len(expected_special), (len(reqs), len(expected_special))
    for req, (kind, vaddr, paddr, data, size) in zip(reqs, expected_special):
        d.compare(
            "M-CAP-DRAIN-ALL-ONCE",
            req["sample"],
            {
                "toUncacheBuffer.req.bits.vaddr": (50, vaddr),
                "toUncacheBuffer.req.bits.addr": (48, paddr),
                "toUncacheBuffer.req.bits.nc": (1, 1 if kind == "nc" else 0),
            },
        )
    # NC finishes via idResp, MMIO via writeBack; zero also uses writeBack.
    wbs = d.wb_fires()
    assert len(wbs) == sum(1 for e in entries if e[0] in ("mmio", "zero"))
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == len(entries)
    d.compare(
        "M-CAP-DRAIN-EMPTY",
        final,
        {
            "status.sqEmpty": (1, 1),
            "status.sqFull": (1, 0),
            **ptr_records("sqDeqPtr", len(entries)),
            **ptr_records("physicalUpperSqIdx", (64 + len(entries)) & 0xFF),
        },
    )

    # After full release a new UID allocates and completes.
    new_slot = len(entries)
    new_store = {"slot": new_slot, "rob": 0, "vaddr": 0x10B0,
                 "paddr": 0x20B0, "data": 0x123456789ABCDEF0, "size": 3}
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1,
          "end_ptr": len(entries) + 1}],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    await drive_single_store_setup(d, **new_store, rob_head=0, extra=READY_BOTH)
    for _ in range(32):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(0)))
        if s.value("status.sqEmpty") == 1:
            break
    fires = d.write_fires()
    assert len(fires) == len(ord_writes) + 1
    d.compare(
        "M-CAP-DRAIN-EMPTY",
        fires[-1]["sample"],
        write_record_fields(fires[-1]["port"], logical_store_fields(
            new_store["vaddr"], new_store["paddr"],
            new_store["data"], new_store["size"]
        )),
    )
    assert read_ptr(d.last(), "sqDeqPtr") == len(entries) + 1
    assert d.last().value("status.sqEmpty") == 1
    sample_group(d, "FG-CAPACITY", drain_outcome="all_uids_once")
    sample_group(d, "FG-CAPACITY", drain_outcome="empty_after_stop_issue")


@pytest.mark.scenario("S-FAULT-INVARIANTS")
@pytest.mark.asyncio
async def test_fault_invariants(env):
    d = ScenarioDriver(env)
    await d.reset()

    # Legal mixed stream: ordinary stores plus one cross-16B store, with
    # backpressure pattern.  Check public legal-domain invariants every cycle.
    stores = [
        {"kind": "ord", "slot": 0, "rob": 0, "vaddr": 0x1000, "paddr": 0x2000,
         "data": 0x1111222233334444, "size": 3},
        {"kind": "ord", "slot": 1, "rob": 0, "vaddr": 0x1004, "paddr": 0x2004,
         "data": 0x5566778899AABBCC, "size": 2},
        {"kind": "x16", "slot": 2, "rob": 0, "vaddr": 0x100E, "paddr": 0x200E,
         "data": 0xAABBCCDD, "size": 2},
        {"kind": "ord", "slot": 3, "rob": 0, "vaddr": 0x1010, "paddr": 0x2010,
         "data": 0xDEADBEEFCAFEBABE, "size": 3},
    ]
    await drive_dispatch(
        d,
        [{"lane": s["slot"], "rob_idx": 0, "num_ls_elem": 1,
          "end_ptr": s["slot"] + 1} for s in stores],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    for st in stores:
        if st["kind"] == "x16":
            await d.cycle(
                sta_updates(0, sq_idx=st["slot"], vaddr=st["vaddr"],
                            paddr=st["paddr"], size=st["size"], fu_op=0,
                            is_unalign=1, cross16=1, is_last=0),
                std_updates(0, sq_idx=st["slot"], data=st["data"], fu_op=0),
                rob_head_updates(0), READY_BOTH,
            )
            await d.cycle(
                sta_updates(0, sq_idx=st["slot"], vaddr=st["vaddr"],
                            paddr=st["paddr"], size=st["size"], fu_op=0,
                            is_unalign=1, cross16=1, is_last=1),
                rob_head_updates(0), READY_BOTH,
            )
            await d.cycle(stare_updates(0, is_last=1, mem_back=1),
                          rob_head_updates(0), READY_BOTH)
        else:
            await drive_single_store_setup(
                d, slot=st["slot"], rob=0, vaddr=st["vaddr"],
                paddr=st["paddr"], data=st["data"], size=st["size"],
                rob_head=0, extra=READY_BOTH,
            )

    for cyc in range(80):
        upd = rob_head_updates(0)
        upd["writeToSbuffer.port0.req.ready"] = 1 if (cyc % 3 != 0) else 0
        upd["writeToSbuffer.port1.req.ready"] = 1 if (cyc % 4 == 0) else 0
        s = await d.cycle(upd)
        if s.value("status.sqEmpty") == 1 and cyc > 12:
            break

    # Check legal-domain public-output invariants over the whole run.
    prev_deq = 0
    for idx, s in enumerate(d.history):
        deq = read_ptr(s, "sqDeqPtr")
        assert deq >= prev_deq, f"sqDeqPtr decreased at cycle {idx}"
        assert deq - prev_deq <= 2, f"sqDeqPtr moved by >2 at cycle {idx}"
        prev_deq = deq
        addr_rdy = read_ptr(s, "toLoadQueue.stAddrReadySqPtr")
        data_rdy = read_ptr(s, "toLoadQueue.stDataReadySqPtr")
        assert deq <= addr_rdy <= deq + 64, (idx, deq, addr_rdy)
        assert deq <= data_rdy <= deq + 64, (idx, deq, data_rdy)
        if s.value("status.sqEmpty") == 1:
            assert s.value("writeToSbuffer.port0.req.valid") == 0
            assert s.value("writeToSbuffer.port1.req.valid") == 0
            assert s.value("writeBack.valid") == 0
            assert s.value("toUncacheBuffer.req.valid") == 0
            assert s.value("toDCache.req.valid") == 0
        for p in (0, 1):
            if s.value(f"writeToSbuffer.port{p}.req.valid") == 1:
                assert s.width(f"writeToSbuffer.port{p}.req.bits.addr") == 48
        # No credit debt for all-ordinary/cross16 stream:
        fires_so_far = len([e for e in d.write_fires() if e["cycle"] <= idx])
        # Every real fire releases at most one flow after cross-16B completes;
        # deqPtr must never run ahead of completed flow/write evidence.
        assert deq <= fires_so_far, f"credit debt at cycle {idx}: deq={deq} fires={fires_so_far}"
        # Fires only occur on handshakes, and at most two per cycle.
        cycle_fires = [e for e in d.write_fires() if e["cycle"] == idx]
        assert len(cycle_fires) <= 2
        for e in cycle_fires:
            assert d.inputs[idx].get(f"writeToSbuffer.port{e['port']}.req.ready", 0) == 1

    final = d.last()
    assert final.value("status.sqEmpty") == 1
    assert read_ptr(final, "sqDeqPtr") == len(stores)
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == len(stores)
    d.compare(
        "M-FAULT-LEGAL-INVARIANT",
        final,
        {
            "status.sqEmpty": (1, 1),
            "status.sqFull": (1, 0),
            **ptr_records("sqDeqPtr", len(stores)),
            **ptr_records("physicalUpperSqIdx", (64 + len(stores)) & 0xFF),
        },
    )
    sample_group(d, "FG-CONCURRENT", fault_invariant="invariants_hold_all_cycles")
    sample_group(d, "FG-CONCURRENT", fault_invariant="credit_no_deficit")
    sample_group(d, "FG-CONCURRENT", fault_invariant="pointer_in_bounds")
    sample_group(d, "FG-CONCURRENT", fault_invariant="no_double_deq")
    sample_group(d, "FG-CREDIT", credit_safety="no_deficit")



@pytest.mark.random
@pytest.mark.scenario("S-CONCURRENT-MIXED")
@pytest.mark.asyncio
async def test_concurrent_mixed(env, request):
    import random

    seed = int(request.config.getoption("toffee_ut_seed"))
    rng = random.Random(seed)
    total_flows = 130  # crosses both 64-entry pointer flag wraps
    wave_size = 8

    # Build the fixed-seed legal mixed producer plan (external encoding only).
    flows = []
    for wave_idx in range((total_flows + wave_size - 1) // wave_size):
        start = wave_idx * wave_size
        n = min(wave_size, total_flows - start)
        if n == wave_size:
            kinds = ["ord", "ord", "ord", "ord", "nc", "mmio", "zero", "cbo"]
            rng.shuffle(kinds)
        else:
            # Tail wave stays ordinary so the forward lanes always have two
            # independent ordinary store targets; all special kinds were
            # already exercised by the full waves.
            kinds = ["ord"] * n
        for local_i, kind in enumerate(kinds):
            idx = start + local_i
            if kind == "ord":
                size = rng.choice([2, 2, 3])
                offset = rng.choice([0, 4, 8] if size == 3 else [0, 4, 8, 12])
            else:
                size = 2
                offset = 0
            if kind in ("zero", "cbo"):
                # Keep CBO/zero stores in a separate 4KB line from the
                # ordinary forward targets: CBO entries match any address in
                # the same cache line by design.
                vaddr = 0x200000 + idx * 0x20 + offset
                paddr = 0x300000 + idx * 0x20 + offset
            else:
                vaddr = 0x10000 + idx * 0x20 + offset
                paddr = 0x200000 + idx * 0x20 + offset
            if kind in ("zero", "cbo"):
                data = 0
            else:
                data = rng.getrandbits(64)
            if kind == "zero":
                fu_op = 7
            elif kind == "cbo":
                fu_op = rng.choice([1, 3, 5])
            else:
                fu_op = 0
            flows.append({
                "idx": idx,
                "slot": idx & 0x3F,
                "rob_idx": idx,
                "kind": kind,
                "vaddr": vaddr,
                "paddr": paddr,
                "data": data,
                "size": size,
                "fu_op": fu_op,
                "nc": 1 if kind == "nc" else 0,
                "mmio": 1 if kind == "mmio" else 0,
            })
    assert len(flows) == total_flows
    assert {f["kind"] for f in flows} == {"ord", "nc", "mmio", "zero", "cbo"}
    for wave_idx in range(total_flows // wave_size):
        wave = flows[wave_idx * wave_size:(wave_idx + 1) * wave_size]
        assert sum(1 for f in wave if f["kind"] == "ord") == 4
        assert {f["kind"] for f in wave} == {"ord", "nc", "mmio", "zero", "cbo"}

    d = ScenarioDriver(env)
    await d.reset()
    rng_bp = random.Random(seed ^ 0xA5A5)
    blocked = {
        "writeToSbuffer.port0.req.ready": 0,
        "writeToSbuffer.port1.req.ready": 0,
        "toUncacheBuffer.req.ready": 0,
        "writeBack.ready": 0,
        "toDCache.req.ready": 0,
        "sbufferCtrl.resp.empty": 0,
    }
    cursors = {"write": 0, "uncache": 0, "dcache": 0, "wb": 0, "deq_bits": 0}
    layers = {
        "kinds": set(),
        "fwd_lanes": set(),
        "sbuf_bp": False,
        "uncache_bp": False,
        "wb_bp": False,
        "dcache_bp": False,
        "rob_steps": False,
    }
    wrap_sample = None
    last_wave_base = 0

    for wave_idx in range((total_flows + wave_size - 1) // wave_size):
        base = wave_idx * wave_size
        last_wave_base = base
        n = min(wave_size, total_flows - base)
        wave = flows[base:base + n]
        target_end = base + n
        # Keep the ROB head at the last retired entry of the previous wave
        # while dispatching/setting up/querying the new wave.
        hold_head = base - 1 if base > 0 else 0
        hold = dict(blocked, **rob_head_updates(hold_head))

        # Multi-lane dispatch for the whole wave.
        lanes = [
            {"lane": i, "rob_idx": f["rob_idx"], "num_ls_elem": 1,
             "end_ptr": f["idx"] + 1}
            for i, f in enumerate(wave)
        ]
        await drive_dispatch(d, lanes, extra=hold)

        # STA/STD for every flow, holding all downstream handshakes blocked.
        for f in wave:
            await drive_single_store_setup(
                d, slot=f["slot"], rob=f["rob_idx"], vaddr=f["vaddr"],
                paddr=f["paddr"], data=f["data"], size=f["size"],
                fu_op=f["fu_op"], nc=f["nc"], mmio=f["mmio"],
                mem_back=1, rob_head=hold_head, extra=blocked,
            )

        # Concurrent 3-lane forward queries against the blocked live window.
        ord_flows = [f for f in wave if f["kind"] == "ord"]
        assert len(ord_flows) >= 2
        t0, t1 = ord_flows[0], ord_flows[1]
        # lane0: full overlap of an ordinary store.
        load0_v, load0_p, load0_s = t0["vaddr"], t0["paddr"], t0["size"]
        exp0_mask, exp0_data = expected_forward_hit(
            t0["vaddr"], t0["data"], t0["size"], load0_v, load0_s
        )
        assert exp0_mask == store_byte_mask(load0_v, load0_s)
        # lane1: guaranteed partial overlap -> replay marker.
        store_mask1 = store_byte_mask(t1["vaddr"], t1["size"])
        chosen = None
        for lsize in (3, 2, 1):
            for lstart in range(0, 16):
                if lstart + (1 << lsize) > 16:
                    continue
                lm = (((1 << (1 << lsize)) - 1) << lstart) & 0xFFFF
                inter = store_mask1 & lm
                if inter and inter != lm:
                    chosen = (lstart, lsize, lm)
                    break
            if chosen:
                break
        assert chosen is not None
        l1_start, l1_size, l1_load_mask = chosen
        load1_v = (t1["vaddr"] & ~0xF) | l1_start
        load1_p = (t1["paddr"] & ~0xF) | l1_start
        exp1_mask, exp1_data = expected_forward_hit(
            t1["vaddr"], t1["data"], t1["size"], load1_v, l1_size
        )
        assert exp1_mask == (store_mask1 & l1_load_mask)
        assert exp1_mask not in (0, l1_load_mask)
        # lane2: non-overlapping block -> no hit.
        load2_v = 0x70000 + wave_idx * 0x100
        load2_p = 0x80000 + wave_idx * 0x100
        load2_s = 2

        end_first = (target_end >> 7) & 1
        end_second = (target_end >> 6) & 1
        end_value = target_end & 0x3F
        fwd_s0 = {}
        fwd_s0.update(forward_s0_updates(
            0, vaddr=load0_v, sq_idx=end_value, size=load0_s,
            sq_first=end_first, sq_second=end_second,
        ))
        fwd_s0.update(forward_s0_updates(
            1, vaddr=load1_v, sq_idx=end_value, size=l1_size,
            sq_first=end_first, sq_second=end_second,
        ))
        fwd_s0.update(forward_s0_updates(
            2, vaddr=load2_v, sq_idx=end_value, size=load2_s,
            sq_first=end_first, sq_second=end_second,
        ))
        fwd_s1 = {}
        fwd_s1.update(forward_s1_updates(0, paddr=load0_p))
        fwd_s1.update(forward_s1_updates(1, paddr=load1_p))
        fwd_s1.update(forward_s1_updates(2, paddr=load2_p))
        await d.cycle(dict(hold, **fwd_s0))
        await d.cycle(dict(hold, **fwd_s1))
        resp = await d.cycle(dict(hold, **fwd_s1))
        tail = await d.cycle(dict(hold))
        for lane in (0, 1, 2):
            assert resp.value(f"forward.lane{lane}.s2Resp.valid") == 1
            assert tail.value(f"forward.lane{lane}.s2Resp.valid") == 0
        def _fw_obs(lane):
            m = sum(
                (resp.value(f"forward.lane{lane}.s2Resp.bits.forwardMask.byte{b}") << b)
                for b in range(16)
            )
            dta = sum(
                (resp.value(f"forward.lane{lane}.s2Resp.bits.forwardData.byte{b}") << (8 * b))
                for b in range(16)
            )
            finv = resp.value(f"forward.lane{lane}.s2Resp.bits.forwardInvalid")
            keep = 0
            for b in range(16):
                if (m >> b) & 1:
                    keep |= 0xFF << (8 * b)
            return m, dta & keep, finv

        def _vis_data(data128, mask16):
            keep = 0
            for b in range(16):
                if (mask16 >> b) & 1:
                    keep |= 0xFF << (8 * b)
            return data128 & keep

        obs_fw = [_fw_obs(l) for l in (0, 1, 2)]
        exp_fw = [
            (exp0_mask, _vis_data(exp0_data, exp0_mask), 0),
            (exp1_mask, _vis_data(exp1_data, exp1_mask), 0),
            (0, 0, 0),
        ]
        if obs_fw != exp_fw:
            raise AssertionError((
                wave_idx, base, target_end,
                t0["idx"], hex(t0["vaddr"]), t0["size"],
                t1["idx"], hex(t1["vaddr"]), t1["size"],
                [hex(load0_v), hex(load1_v), hex(load2_v)],
                [(hex(a), hex(b), c) for a, b, c in obs_fw],
                [(hex(a), hex(b), c) for a, b, c in exp_fw],
            ))
        d.compare(
            "M-CONCURRENT-DATA-PERMIT",
            resp,
            {
                "forward.lane0.s2Resp.valid": (1, 1),
                **fw_mask_records(0, exp0_mask),
                **fw_data_records(0, exp0_data, exp0_mask),
                **fw_flag_records(0, forward_invalid=0, match_invalid=0,
                                  data_invalid=0, addr_invalid=0),
                "forward.lane1.s2Resp.valid": (1, 1),
                **fw_mask_records(1, exp1_mask),
                **fw_data_records(1, exp1_data, exp1_mask),
                # A single matching store with partial byte coverage is
                # safe to forward; forwardInvalid is reserved for multi-match
                # without full coverage, CBO and unaligned-queue matches.
                **fw_flag_records(1, forward_invalid=0, match_invalid=0,
                                  data_invalid=0, addr_invalid=0),
                "forward.lane2.s2Resp.valid": (1, 1),
                **fw_mask_records(2, 0),
                **fw_flag_records(2, forward_invalid=0, match_invalid=0,
                                  data_invalid=0, addr_invalid=0),
            },
        )
        layers["fwd_lanes"].update({0, 1, 2})
        layers["kinds"].update(f["kind"] for f in wave)

        # Drain this wave with fixed-seed random backpressure on Sbuffer,
        # Uncache, DCache, writeBack and paced ROB head progression.
        pending_nc = False
        pending_mmio = False
        pending_dcache = False
        wave_done = False
        completed = 0
        for cyc in range(900):
            # Legal ROB head pacing: expose each next entry's robIdx only
            # after the previous flow has actually completed (dequeued).
            head = base + min(completed, n - 1)
            if completed > 0:
                layers["rob_steps"] = True
            upd = dict(rob_head_updates(head))
            r0 = rng_bp.random()
            r1 = rng_bp.random()
            ru = rng_bp.random()
            rw = rng_bp.random()
            rd = rng_bp.random()
            rr = rng_bp.random()
            upd["writeToSbuffer.port0.req.ready"] = 0 if r0 < 0.25 else 1
            upd["writeToSbuffer.port1.req.ready"] = 0 if r1 < 0.25 else 1
            upd["toUncacheBuffer.req.ready"] = 0 if ru < 0.30 else 1
            upd["writeBack.ready"] = 0 if rw < 0.30 else 1
            upd["toDCache.req.ready"] = 0 if rd < 0.25 else 1
            upd["sbufferCtrl.resp.empty"] = 0 if rr < 0.20 else 1
            if pending_nc:
                upd["toUncacheBuffer.idResp.valid"] = 1
                upd["toUncacheBuffer.idResp.bits.is2lq"] = 0
            elif pending_mmio:
                upd["toUncacheBuffer.resp.valid"] = 1
            if pending_dcache:
                upd["toDCache.resp.valid"] = 1
            s = await d.cycle(upd)

            if (s.value("writeToSbuffer.port0.req.valid") == 1
                    and upd["writeToSbuffer.port0.req.ready"] == 0) or (
                    s.value("writeToSbuffer.port1.req.valid") == 1
                    and upd["writeToSbuffer.port1.req.ready"] == 0):
                layers["sbuf_bp"] = True
            if (s.value("toUncacheBuffer.req.valid") == 1
                    and upd["toUncacheBuffer.req.ready"] == 0):
                layers["uncache_bp"] = True
            if (s.value("writeBack.valid") == 1
                    and upd["writeBack.ready"] == 0):
                layers["wb_bp"] = True
            if (s.value("toDCache.req.valid") == 1
                    and upd["toDCache.req.ready"] == 0):
                layers["dcache_bp"] = True

            if pending_nc:
                pending_nc = False
            if pending_mmio:
                pending_mmio = False
            if pending_dcache and s.value("toDCache.resp.ready") == 1:
                pending_dcache = False
            if (s.value("toUncacheBuffer.req.valid") == 1
                    and upd["toUncacheBuffer.req.ready"] == 1):
                if s.value("toUncacheBuffer.req.bits.nc") == 1:
                    pending_nc = True
                    pending_mmio = False
                else:
                    pending_mmio = True
                    pending_nc = False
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
            f"wave {wave_idx} did not drain: deq={read_ptr(d.last(), 'sqDeqPtr')} "
            f"target={target_end} empty={d.last().value('status.sqEmpty')} "
            f"pending={(pending_nc, pending_mmio, pending_dcache)}"
        )

        # Independent expected outputs for this wave, in flow order.
        expected_writes = []
        expected_uncache = []
        expected_dcache = []
        expected_wb = []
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
                # Uncache request carries the addressed 64-bit half and its
                # 8-bit byte mask selected by vaddr[3].
                if (f["vaddr"] >> 3) & 1:
                    uc_data = (lf["data"] >> 64) & ((1 << 64) - 1)
                    uc_mask = (lf["mask"] >> 8) & 0xFF
                else:
                    uc_data = lf["data"] & ((1 << 64) - 1)
                    uc_mask = lf["mask"] & 0xFF
                expected_uncache.append({
                    "addr": lf["addr"], "vaddr": f["vaddr"],
                    "mask": uc_mask, "data": uc_data,
                    "nc": 1 if f["kind"] == "nc" else 0,
                })
                if f["kind"] == "mmio":
                    expected_wb.append(f["rob_idx"])
            elif f["kind"] == "cbo":
                expected_dcache.append({
                    "opcode": (f["fu_op"] >> 1) & 3,
                    "address": f["paddr"],
                })
                expected_wb.append(f["rob_idx"])

        all_w = d.write_fires()
        obs_w = all_w[cursors["write"]:]
        cursors["write"] = len(all_w)
        assert len(obs_w) == len(expected_writes), (
            wave_idx, len(obs_w), len(expected_writes),
            [(e["cycle"], hex(e["addr"]), hex(e["mask"]), e["wline"]) for e in obs_w],
            [(hex(e["addr"]), hex(e["mask"]), e["wline"]) for e in expected_writes],
        )
        for ev, exp in zip(obs_w, expected_writes):
            d.compare("M-CONCURRENT-DATA-PERMIT", ev["sample"],
                      write_record_fields(ev["port"], exp))

        all_u = d.uncache_req_fires()
        obs_u = all_u[cursors["uncache"]:]
        cursors["uncache"] = len(all_u)
        assert len(obs_u) == len(expected_uncache), (
            wave_idx, len(obs_u), len(expected_uncache)
        )
        for req, exp in zip(obs_u, expected_uncache):
            base_key = "toUncacheBuffer.req.bits"
            d.compare("M-CONCURRENT-DATA-PERMIT", req["sample"], {
                f"{base_key}.addr": (48, exp["addr"]),
                f"{base_key}.vaddr": (50, exp["vaddr"]),
                f"{base_key}.mask": (8, exp["mask"]),
                f"{base_key}.data": (64, exp["data"]),
                f"{base_key}.nc": (1, exp["nc"]),
                f"{base_key}.memBackTypeMM": (1, 1),
            })

        all_dc = d.dcache_req_fires()
        obs_dc = all_dc[cursors["dcache"]:]
        cursors["dcache"] = len(all_dc)
        assert len(obs_dc) == len(expected_dcache), (
            wave_idx, len(obs_dc), len(expected_dcache)
        )
        for req, exp in zip(obs_dc, expected_dcache):
            d.compare("M-CONCURRENT-DATA-PERMIT", req["sample"], {
                "toDCache.req.bits.opcode": (3, exp["opcode"]),
                "toDCache.req.bits.address": (64, exp["address"]),
            })

        all_wb = d.wb_fires()
        obs_wb = all_wb[cursors["wb"]:]
        cursors["wb"] = len(all_wb)
        assert len(obs_wb) == len(expected_wb), (
            wave_idx, len(obs_wb), len(expected_wb), obs_wb, expected_wb
        )
        obs_robs = [ev["rob_value"] for ev in obs_wb]
        if obs_robs != expected_wb:
            raise AssertionError((
                wave_idx,
                [(f["idx"], f["kind"], f["fu_op"]) for f in wave],
                obs_robs, expected_wb,
            ))
        for ev, exp_rob in zip(obs_wb, expected_wb):
            d.compare("M-CONCURRENT-DATA-PERMIT", ev["sample"], {
                "writeBack.bits.robIdx.value": (8, exp_rob),
            })

        deq_bits_now = sum(ev["bits"] for ev in d.sqdeq_events())
        assert deq_bits_now - cursors["deq_bits"] == n, (
            wave_idx, deq_bits_now, cursors["deq_bits"], n
        )
        cursors["deq_bits"] = deq_bits_now
        if base == 64:
            wrap_sample = d.last()

    assert wrap_sample is not None
    assert layers["fwd_lanes"] == {0, 1, 2}
    assert layers["kinds"] == {"ord", "nc", "mmio", "zero", "cbo"}
    assert layers["sbuf_bp"] and layers["uncache_bp"]
    assert layers["wb_bp"] and layers["dcache_bp"] and layers["rob_steps"]

    # No residual outputs after final drain.
    counts_before = (
        len(d.write_fires()), len(d.uncache_req_fires()),
        len(d.dcache_req_fires()), len(d.wb_fires()),
    )
    settle = {
        "writeToSbuffer.port0.req.ready": 1,
        "writeToSbuffer.port1.req.ready": 1,
        "toUncacheBuffer.req.ready": 1,
        "writeBack.ready": 1,
        "toDCache.req.ready": 1,
        "sbufferCtrl.resp.empty": 1,
    }
    for _ in range(4):
        s = await d.cycle(dict(settle, **rob_head_updates(last_wave_base + 1)))
    counts_after = (
        len(d.write_fires()), len(d.uncache_req_fires()),
        len(d.dcache_req_fires()), len(d.wb_fires()),
    )
    assert counts_after == counts_before
    assert s.value("status.sqEmpty") == 1
    final = d.last()

    total_writes = sum(1 for f in flows if f["kind"] in ("ord", "zero"))
    total_uncache = sum(1 for f in flows if f["kind"] in ("nc", "mmio"))
    total_dcache = sum(1 for f in flows if f["kind"] == "cbo")
    total_wb = sum(1 for f in flows if f["kind"] in ("mmio", "zero", "cbo"))
    assert counts_after == (total_writes, total_uncache, total_dcache, total_wb)
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == total_flows

    d.compare("M-CONCURRENT-ONCE", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", total_flows),
        **ptr_records("physicalUpperSqIdx", (64 + total_flows) & 0xFF),
    })
    d.compare("M-CONCURRENT-SEED", wrap_sample, {
        "status.sqEmpty": (1, 1),
        **ptr_records("sqDeqPtr", 72),
        **ptr_records("physicalUpperSqIdx", (64 + 72) & 0xFF),
    })
    d.compare("M-CONCURRENT-SEED", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", total_flows),
        **ptr_records("physicalUpperSqIdx", (64 + total_flows) & 0xFF),
    })

    # ---- redirect recovery cancels a suffix, then same-slot reuse ----
    d2 = ScenarioDriver(env)
    await d2.reset()
    blocked2 = {
        "writeToSbuffer.port0.req.ready": 0,
        "writeToSbuffer.port1.req.ready": 0,
    }
    await drive_dispatch(
        d2,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1},
            {"lane": 1, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2},
        ],
        extra=dict(blocked2, **rob_head_updates(0)),
    )
    surv = {"slot": 0, "rob": 0, "vaddr": 0x11000, "paddr": 0x21000,
            "data": 0x1122334455667788, "size": 3}
    cancel = {"slot": 1, "rob": 1, "vaddr": 0x11010, "paddr": 0x21010,
              "data": 0x99AABBCC, "size": 2}
    await drive_single_store_setup(d2, **surv, rob_head=0, extra=blocked2)
    await drive_single_store_setup(d2, **cancel, rob_head=0, extra=blocked2)
    await d2.cycle(dict(blocked2, **rob_head_updates(0)))

    # Redirect to rob0 level=0 cancels the younger rob1 suffix.
    await d2.cycle(dict(
        blocked2, **rob_head_updates(0),
        **redirect_updates(level=0, rob_idx=0),
    ))
    saw_stall = False
    saw_ptr = False
    recover_done = False
    for _ in range(20):
        s = await d2.cycle(dict(blocked2, **rob_head_updates(0)))
        stall = s.value("toLsqEnqCtrl.sqRecoverStall")
        ptr_v = s.value("toLsqEnqCtrl.sqRedirectPtr.valid")
        if stall == 1:
            saw_stall = True
        if ptr_v == 1:
            saw_ptr = True
            assert stall == 1
            assert read_ptr(s, "toLsqEnqCtrl.sqRedirectPtr.bits") == 1
            d2.compare("M-CONCURRENT-DATA-PERMIT", s, {
                "toLsqEnqCtrl.sqRecoverStall": (1, 1),
                "toLsqEnqCtrl.sqRedirectPtr.valid": (1, 1),
                **ptr_records("toLsqEnqCtrl.sqRedirectPtr.bits", 1),
            })
        if saw_stall and stall == 0 and ptr_v == 0:
            recover_done = True
            break
    assert saw_stall and saw_ptr and recover_done

    # Reuse the cancelled physical slot with a fresh UID after recovery.
    await d2.cycle(dict(blocked2, **rob_head_updates(0)))
    await drive_dispatch(
        d2,
        [{"lane": 0, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2}],
        extra=dict(blocked2, **rob_head_updates(0)),
    )
    reused = {"slot": 1, "rob": 1, "vaddr": 0x11020, "paddr": 0x21020,
              "data": 0xDEADBEEFCAFEBABE, "size": 3}
    await drive_single_store_setup(d2, **reused, rob_head=0, extra=blocked2)
    for i in range(40):
        head = 0 if i < 3 else (1 if i < 6 else 2)
        s2 = await d2.cycle(dict(READY_BOTH, **rob_head_updates(head)))
        if s2.value("status.sqEmpty") == 1 and i > 8:
            break
    expected2 = [
        logical_store_fields(surv["vaddr"], surv["paddr"], surv["data"], surv["size"]),
        logical_store_fields(reused["vaddr"], reused["paddr"], reused["data"], reused["size"]),
    ]
    obs2 = compare_write_events(d2, "M-CONCURRENT-DATA-PERMIT", expected2)
    assert len(obs2) == 2
    assert all(e["addr"] != 0x21010 for e in obs2)
    final2 = d2.last()
    assert final2.value("status.sqEmpty") == 1
    assert read_ptr(final2, "sqDeqPtr") == 2
    d2.compare("M-CONCURRENT-ONCE", final2, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", 2),
        **ptr_records("physicalUpperSqIdx", (64 + 2) & 0xFF),
    })
    sample_group(d, "FG-CONCURRENT", concurrent_stream="mixed_dispatch_sta_std")
    sample_group(d, "FG-CONCURRENT", concurrent_stream="mixed_ordinary_special")
    sample_group(d, "FG-CONCURRENT", concurrent_stream="forward_during_store")
    sample_group(d, "FG-CONCURRENT", concurrent_stream="backpressure_mix")
    sample_group(d, "FG-CONCURRENT", concurrent_stream="wrap_multiple_rounds")
    sample_group(d2, "FG-CONCURRENT", concurrent_stream="redirect_reuse_mix")
    sample_group(d, "FG-CONCURRENT", concurrent_outcome="ledger_exact_once")
    sample_group(d, "FG-CONCURRENT", concurrent_outcome="drained_empty")
    sample_group(d, "FG-CONCURRENT", concurrent_outcome="no_cross_slot_pollution")
    sample_group(d, "FG-CONCURRENT", concurrent_outcome="seed_reproducible")
