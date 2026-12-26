"""Batch 4 StoreQueue scenario implementations on the real DUT."""

import pytest

from ut_project.env.sq_support import (
    ScenarioDriver,
    compare_write_events,
    drive_dispatch,
    drive_single_store_setup,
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
from ut_project.tests.test_scenarios_batch2 import (
    BLOCK_ALL,
    READY_BOTH,
    fw_query,
    fw_response_records,
    wait_deq,
)
from ut_project.tests.test_scenarios_batch3 import (
    advance_plain_flows,
    setup_cross16_store,
    setup_store_full,
    uq_req_updates,
    wait_ready_ptr,
)


async def _single_store_write(d, *, vaddr: int, paddr: int, data: int,
                              size: int, matrix_id: str, extra=None):
    await d.reset()
    existing = len(d.write_fires())
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(READY_BOTH, **rob_head_updates(0)),
    )
    await drive_single_store_setup(
        d, slot=0, rob=0, vaddr=vaddr, paddr=paddr, data=data, size=size,
        rob_head=0, extra=dict(extra or READY_BOTH),
    )
    final = await wait_deq(
        d, 1, head_updates=rob_head_updates(0),
        controls=dict(extra or READY_BOTH), max_cycles=60,
        need_empty=True,
    )
    fires = d.write_fires()[existing:]
    assert len(fires) == 1, len(fires)
    exp = logical_store_fields(vaddr, paddr, data, size)
    d.compare(matrix_id, fires[0]["sample"],
              write_record_fields(fires[0]["port"], exp))
    assert final.value("status.sqEmpty") == 1
    return fires[0], exp, final


@pytest.mark.scenario("S-WRITE-SBUF-BASE")
@pytest.mark.asyncio
async def test_write_sbuf_base(env):
    # ---- Data/mask/address rotation for varied sizes and offsets ----
    configs = [
        (0x000, 2, 0x11223344),
        (0x004, 2, 0x55667788),
        (0x008, 2, 0x99AABBCC),
        (0x00C, 2, 0xDDEEFF00),
        (0x000, 3, 0x0102030405060708),
        (0x008, 3, 0x1112131415161718),
        (0x006, 1, 0xABCD),
        (0x00C, 1, 0x1234),
        (0x003, 0, 0x7E),
        (0x007, 0, 0x81),
    ]
    d = ScenarioDriver(env)
    for idx, (offset, size, data) in enumerate(configs):
        vaddr = 0x10000 + idx * 0x100 + offset
        paddr = 0x30000 + idx * 0x100 + offset
        await _single_store_write(
            d, vaddr=vaddr, paddr=paddr, data=data, size=size,
            matrix_id="M-WRITE-SBUF-DATA",
        )
    sample_group(d, "FG-WRITE", write_rotate="offset_zero")
    sample_group(d, "FG-WRITE", write_rotate="offset_nonzero")
    sample_group(d, "FG-WRITE", split_case="aligned_no_split")

    # ---- Two simultaneous ports under long backpressure ----
    d = ScenarioDriver(env)
    await d.reset()
    stores = [
        {"slot": 0, "vaddr": 0x1000, "paddr": 0x2000,
         "data": 0x1111222233334444, "size": 2},
        {"slot": 1, "vaddr": 0x1020, "paddr": 0x2020,
         "data": 0x5566778899AABBCC, "size": 3},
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
    exp = [
        logical_store_fields(st["vaddr"], st["paddr"], st["data"], st["size"])
        for st in stores
    ]
    for sample in stable:
        for port in (0, 1):
            d.compare("M-WRITE-SBUF-BACKPRESSURE", sample, {
                f"writeToSbuffer.port{port}.req.valid": (1, 1),
                **write_record_fields(port, exp[port]),
            })
    assert d.write_fires() == []
    pre_fire = stable[-1]
    d.compare("M-WRITE-SBUF-FIRE-RELEASE", pre_fire, {
        **ptr_records("sqDeqPtr", 0),
        "toLsqEnqCtrl.sqDeq.valid": (1, 0),
        "writeToSbuffer.port0.req.valid": (1, 1),
        "writeToSbuffer.port1.req.valid": (1, 1),
        "status.sqEmpty": (1, 0),
    })
    deq2 = None
    final = None
    for _ in range(40):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(1)))
        if deq2 is None and read_ptr(s, "sqDeqPtr") == 2:
            deq2 = s
        if s.value("status.sqEmpty") == 1 and read_ptr(s, "sqDeqPtr") == 2:
            final = s
            break
    assert deq2 is not None and final is not None
    fires = d.write_fires()
    assert len(fires) == 2
    assert [e["port"] for e in fires] == [0, 1]
    # This passing two-port run checks fire order port0 before port1; the
    # BUG-001 single-port-ready counterexamples remain FAIL in their tests.
    sample_group(d, "FG-CONCURRENT", fault_invariant="sbuf_port_order")
    for ev, expected in zip(fires, exp):
        d.compare("M-WRITE-SBUF-DATA", ev["sample"],
                  write_record_fields(ev["port"], expected))
        d.compare("M-WRITE-SBUF-BACKPRESSURE", ev["sample"],
                  write_record_fields(ev["port"], expected))
    d.compare("M-WRITE-SBUF-FIRE-RELEASE", deq2, {
        **ptr_records("sqDeqPtr", 2),
        "toLsqEnqCtrl.sqDeq.valid": (1, 1),
        "status.sqEmpty": (1, 0),
    })
    assert deq2.value("toLsqEnqCtrl.sqDeq.bits") == 2
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == 2
    d.compare("M-WRITE-SBUF-FIRE-RELEASE", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", 2),
        **ptr_records("physicalUpperSqIdx", 66),
    })
    sample_group(d, "FG-WRITE", sbuf_req_fire="port0_fire")
    sample_group(d, "FG-WRITE", sbuf_req_fire="port1_fire")
    sample_group(d, "FG-WRITE", sbuf_req_fire="two_port_ordered")
    sample_group(d, "FG-WRITE", sbuf_backpressure="stable_payload_under_backpressure")
    sample_group(d, "FG-WRITE", sbuf_backpressure="no_loss_no_dup")
    sample_group(d, "FG-WRITE", sbuf_release="fire_advances_deq_credit")
    sample_group(d, "FG-RETIRE", completion_events="ordinary_sbuf_fire")


@pytest.mark.scenario("S-WRITE-SBUF-BASE")
@pytest.mark.asyncio
async def test_write_sbuf_port_order(env):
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
    for _ in range(9):
        await d.cycle(dict(BLOCK_ALL, **rob_head_updates(1)))
    # Single-port ready: port0 held unready while port1 is ready.
    # Under the ready-prefix contract port1 must not valid/fire before port0.
    early_port1 = None
    for _ in range(12):
        upd = dict(rob_head_updates(1), **{
            "writeToSbuffer.port0.req.ready": 0,
            "writeToSbuffer.port1.req.ready": 1,
            "toUncacheBuffer.req.ready": 0,
            "writeBack.ready": 0,
            "toDCache.req.ready": 0,
            "sbufferCtrl.resp.empty": 0,
        })
        await d.cycle(upd)
        early = [e for e in d.write_fires() if e["port"] == 1]
        if early:
            early_port1 = early[0]
            break
    order_sample = early_port1["sample"] if early_port1 else d.last()
    d.compare("M-WRITE-SBUF-PORT-ORDER", order_sample, {
        "writeToSbuffer.port0.req.valid": (1, 1),
        "writeToSbuffer.port1.req.valid": (1, 0),
    })


@pytest.mark.scenario("S-WRITE-SPLIT-BOUNDARY")
@pytest.mark.asyncio
async def test_write_split_boundary(env):
    # ---- Rotation for within-16B stores ----
    d = ScenarioDriver(env)
    configs = [
        (0x000, 2, 0x11223344),
        (0x004, 2, 0x55667788),
        (0x008, 2, 0x99AABBCC),
        (0x00C, 2, 0xDDEEFF00),
        (0x002, 1, 0xABCD),
        (0x00A, 1, 0x1234),
        (0x008, 3, 0x0102030405060708),
    ]
    for idx, (offset, size, data) in enumerate(configs):
        vaddr = 0x10000 + idx * 0x100 + offset
        paddr = 0x30000 + idx * 0x100 + offset
        await _single_store_write(
            d, vaddr=vaddr, paddr=paddr, data=data, size=size,
            matrix_id="M-WRITE-SPLIT-ROTATE",
        )

    # ---- Cross-16B two segments + single credit, default second page ----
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
    assert d.write_fires() == []
    final = await wait_deq(
        d, 1, head_updates=rob_head_updates(0), controls=READY_BOTH,
        max_cycles=60, need_empty=True,
    )
    fires = d.write_fires()
    assert len(fires) == 2
    segs = split16_segments(vaddr, paddr, data, size)
    for ev, exp in zip(fires, segs):
        d.compare("M-WRITE-SPLIT-16B", ev["sample"], {
            **write_record_fields(ev["port"], exp),
        })
        d.compare("M-WRITE-SPLIT-PAGE", ev["sample"], {
            **write_record_fields(ev["port"], exp),
        })
        d.compare("M-WRITE-SPLIT-WLINE", ev["sample"], {
            **write_record_fields(ev["port"], exp),
        })
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == 1
    d.compare("M-WRITE-SPLIT-16B", final, {
        "status.sqEmpty": (1, 1),
        **ptr_records("sqDeqPtr", 1),
        **ptr_records("physicalUpperSqIdx", 65),
    })
    sample_group(d, "FG-WRITE", split_case="cross16_two_segments")
    sample_group(d, "FG-WRITE", split_case="cross16_pa_high_plus16")
    sample_group(d, "FG-WRITE", split_case="wline_clear_cross16")
    sample_group(d, "FG-WRITE", split_credit="single_credit_for_split")
    sample_group(d, "FG-WRITE", sbuf_req_fire="port0_fire")
    sample_group(d, "FG-WRITE", sbuf_req_fire="port1_fire")
    sample_group(d, "FG-WRITE", sbuf_req_fire="two_port_ordered")
    sample_group(d, "FG-RETIRE", completion_events="cross16_tail_fire")

    # ---- Cross-page second page PA from matching UQ entry ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    vaddr, paddr, data = 0x1FFE, 0x2FFE, 0x11223344
    uq = await setup_cross16_store(
        d, slot=0, vaddr=vaddr, paddr=paddr, data=data, head=0,
        extra=BLOCK_ALL, second_pa=0x5000, uq_sq_ptr=0,
    )
    assert uq.value("unalignQueueReq.port0.ready") == 1
    final = await wait_deq(
        d, 1, head_updates=rob_head_updates(0), controls=READY_BOTH,
        max_cycles=60, need_empty=True,
    )
    fires = d.write_fires()
    assert len(fires) == 2
    segs = split16_segments(
        vaddr, paddr, data, 2, second_page_paddr=0x5000
    )
    assert segs[1]["addr"] == 0x5000
    for ev, exp in zip(fires, segs):
        d.compare("M-WRITE-SPLIT-PAGE", ev["sample"], {
            **write_record_fields(ev["port"], exp),
        })
    sample_group(d, "FG-WRITE", split_case="cross_page_uq_pa")

    # ---- wline only for non-cross-16B CBO.zero ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    zv, zp = 0x2040, 0x3040
    await setup_store_full(
        d, slot=0, rob=0, vaddr=zv, paddr=zp, data=0, size=2,
        fu_op=7, rob_head=0, extra=BLOCK_ALL,
    )
    ctrl = dict(READY_BOTH, **rob_head_updates(0), **{
        "toDCache.req.ready": 1,
        "writeBack.ready": 1,
        "sbufferCtrl.resp.empty": 1,
    })
    final = None
    for _ in range(20):
        s = await d.cycle(ctrl)
        if read_ptr(s, "sqDeqPtr") == 1 and s.value("status.sqEmpty") == 1:
            final = s
            break
    assert final is not None
    fires = d.write_fires()
    assert len(fires) == 1
    zero_exp = logical_store_fields(zv, zp, 0, 2)
    zero_exp["wline"] = 1
    d.compare("M-WRITE-SPLIT-WLINE", fires[0]["sample"], {
        **write_record_fields(fires[0]["port"], zero_exp),
    })
    assert d.dcache_req_fires() == []
    sample_group(d, "FG-WRITE", split_case="wline_zero_non_cross16")



from ut_project.tests.test_scenarios_batch3 import fw_query_ptr


@pytest.mark.scenario("S-WRITE-UQ-FIFO")
@pytest.mark.asyncio
async def test_write_uq_fifo(env):
    head0 = dict(BLOCK_ALL, **rob_head_updates(0))

    # ---- Subcase A: ready conditions and 2-entry order/deq release ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1},
            {"lane": 1, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2},
        ],
        extra=head0,
    )
    # Mismatched sqIdx must not be ready.
    s = await d.cycle(dict(head0, **uq_req_updates(1, 0x4000)))
    assert s.value("unalignQueueReq.port0.ready") == 0
    d.compare("M-WRITE-UQ-READY", s, {
        "unalignQueueReq.port0.ready": (1, 0),
    })
    v0, p0, d0 = 0x1FFE, 0x2FFE, 0xAABB0001
    v1, p1, d1 = 0x2FFE, 0x3FFE, 0x11220002
    uq0 = await setup_cross16_store(
        d, slot=0, vaddr=v0, paddr=p0, data=d0, head=0,
        extra=BLOCK_ALL, second_pa=0x3000, uq_sq_ptr=0,
    )
    assert uq0.value("unalignQueueReq.port0.ready") == 1
    d.compare("M-WRITE-UQ-READY", uq0, {
        "unalignQueueReq.port0.ready": (1, 1),
    })
    await wait_ready_ptr(d, 1, head=0, extra=BLOCK_ALL)
    uq1 = await setup_cross16_store(
        d, slot=1, vaddr=v1, paddr=p1, data=d1, head=0,
        extra=BLOCK_ALL, second_pa=0x4000, uq_sq_ptr=1,
    )
    assert uq1.value("unalignQueueReq.port0.ready") == 1
    d.compare("M-WRITE-UQ-READY", uq1, {
        "unalignQueueReq.port0.ready": (1, 1),
    })
    # Full queue: matching next sqIdx still sees ready=0.
    await wait_ready_ptr(d, 2, head=0, extra=BLOCK_ALL)
    s = await d.cycle(dict(head0, **uq_req_updates(2, 0x5000)))
    assert s.value("unalignQueueReq.port0.ready") == 0
    d.compare("M-WRITE-UQ-READY", s, {
        "unalignQueueReq.port0.ready": (1, 0),
    })

    deq1 = None
    final = None
    for _ in range(70):
        prev_deq = read_ptr(d.last(), "sqDeqPtr")
        head = 0 if prev_deq == 0 else 1
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(head)))
        if deq1 is None and read_ptr(s, "sqDeqPtr") == 1:
            deq1 = s
        if read_ptr(s, "sqDeqPtr") == 2 and s.value("status.sqEmpty") == 1:
            final = s
            break
    assert deq1 is not None and final is not None
    fires = d.write_fires()
    assert len(fires) == 4, [(e["cycle"], e["port"], hex(e["addr"])) for e in fires]
    segs0 = split16_segments(v0, p0, d0, 2, second_page_paddr=0x3000)
    segs1 = split16_segments(v1, p1, d1, 2, second_page_paddr=0x4000)
    for ev, exp in zip(fires, segs0 + segs1):
        d.compare("M-WRITE-UQ-ORDER", ev["sample"], {
            **write_record_fields(ev["port"], exp),
        })
    d.compare("M-WRITE-UQ-ORDER", deq1, {
        "toLsqEnqCtrl.sqDeq.valid": (1, 1),
        **ptr_records("sqDeqPtr", 1),
    })
    d.compare("M-WRITE-UQ-ORDER", final, {
        "status.sqEmpty": (1, 1),
        **ptr_records("sqDeqPtr", 2),
        **ptr_records("physicalUpperSqIdx", 66),
    })
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == 2

    # ---- Subcase B: 2-entry tail cancel, survivor order, slot reuse ----
    async def cancel_reuse_phase(d, *, base: int, pa0: int, pa1: int,
                                 pa_reuse: int):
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
        va = 0x10000 + base * 0x10 + 0xE
        pa_base0 = 0x20000 + base * 0x10 + 0xE
        da = (0x90000000 + base) & 0xFFFFFFFF
        vb = 0x10000 + (base + 1) * 0x10 + 0xE
        pb_base = 0x20000 + (base + 1) * 0x10 + 0xE
        db = (0x91000000 + base) & 0xFFFFFFFF
        uqa = await setup_cross16_store(
            d, slot=0, vaddr=va, paddr=pa_base0, data=da, head=0,
            extra=BLOCK_ALL, second_pa=pa0, uq_sq_ptr=base,
        )
        assert uqa.value("unalignQueueReq.port0.ready") == 1
        d.compare("M-WRITE-UQ-READY", uqa, {
            "unalignQueueReq.port0.ready": (1, 1),
        })
        await wait_ready_ptr(d, base + 1, head=0, extra=BLOCK_ALL)
        uqb = await setup_cross16_store(
            d, slot=1, vaddr=vb, paddr=pb_base, data=db, head=0,
            extra=BLOCK_ALL, second_pa=pa1, uq_sq_ptr=base + 1,
        )
        assert uqb.value("unalignQueueReq.port0.ready") == 1
        load_ptr = base + 2
        for pa in (pa0, pa1):
            resp = await fw_query_ptr(
                d, load_ptr=load_ptr, vaddr=0x50000, paddr=pa,
                size=2, base=head0,
            )
            d.compare("M-WRITE-UQ-CANCEL", resp, fw_response_records(
                0, 0, 0, forward_invalid=1, match_invalid=0,
                data_invalid=0, addr_invalid=0,
            ))
        red = await d.cycle(dict(
            head0, **redirect_updates(level=0, rob_idx=0),
            **uq_req_updates(base + 1, 0x9999, valid=1),
        ))
        assert red.value("unalignQueueReq.port0.ready") == 0
        d.compare("M-WRITE-UQ-REDIRECT-READY0", red, {
            "unalignQueueReq.port0.ready": (1, 0),
        })
        saw_stall = saw_ptr = recovered = False
        ptr_seen = None
        for _ in range(20):
            s = await d.cycle(dict(head0))
            stall = s.value("toLsqEnqCtrl.sqRecoverStall")
            ptr_v = s.value("toLsqEnqCtrl.sqRedirectPtr.valid")
            if stall == 1:
                saw_stall = True
            if ptr_v == 1:
                saw_ptr = True
                ptr_seen = s
            if saw_stall and stall == 0 and ptr_v == 0:
                recovered = True
                break
        assert recovered and saw_stall and saw_ptr and ptr_seen is not None
        d.compare("M-WRITE-UQ-CANCEL", ptr_seen, {
            "toLsqEnqCtrl.sqRecoverStall": (1, 1),
            "toLsqEnqCtrl.sqRedirectPtr.valid": (1, 1),
            **ptr_records("toLsqEnqCtrl.sqRedirectPtr.bits", base + 1),
        })
        resp = await fw_query_ptr(
            d, load_ptr=load_ptr, vaddr=0x50000, paddr=pa0,
            size=2, base=head0,
        )
        d.compare("M-WRITE-UQ-CANCEL", resp, fw_response_records(
            0, 0, 0, forward_invalid=1, match_invalid=0,
            data_invalid=0, addr_invalid=0,
        ))
        resp = await fw_query_ptr(
            d, load_ptr=load_ptr, vaddr=0x50000, paddr=pa1,
            size=2, base=head0,
        )
        d.compare("M-WRITE-UQ-CANCEL", resp, fw_response_records(
            0, 0, 0, forward_invalid=0, match_invalid=0,
            data_invalid=0, addr_invalid=0,
        ))
        wbase = len(d.write_fires())
        for _ in range(40):
            s = await d.cycle(dict(READY_BOTH, **rob_head_updates(0)))
            if read_ptr(s, "sqDeqPtr") == base + 1:
                break
        assert read_ptr(d.last(), "sqDeqPtr") == base + 1
        fires = d.write_fires()[wbase:]
        segsa = split16_segments(va, pa_base0, da, 2, second_page_paddr=pa0)
        assert len(fires) == 2
        for ev, exp in zip(fires, segsa):
            d.compare("M-WRITE-UQ-ORDER", ev["sample"], {
                **write_record_fields(ev["port"], exp),
            })
        await d.cycle(dict(head0))
        await wait_ready_ptr(d, base + 1, head=0, extra=BLOCK_ALL)
        await drive_dispatch(
            d,
            [{"lane": 0, "rob_idx": 1, "num_ls_elem": 1,
              "end_ptr": base + 2}],
            extra=head0,
        )
        vc = 0x10000 + (base + 1) * 0x10 + 0xE + 0x100
        pc_base = 0x20000 + (base + 1) * 0x10 + 0xE + 0x100
        dc = (0x92000000 + base) & 0xFFFFFFFF
        uqc = await setup_cross16_store(
            d, slot=1, vaddr=vc, paddr=pc_base, data=dc, head=0,
            extra=BLOCK_ALL, second_pa=pa_reuse, uq_sq_ptr=base + 1,
        )
        assert uqc.value("unalignQueueReq.port0.ready") == 1
        d.compare("M-WRITE-UQ-REUSE", uqc, {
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
        assert len(fires) == 4
        segsc = split16_segments(vc, pc_base, dc, 2, second_page_paddr=pa_reuse)
        for ev, exp in zip(fires[2:], segsc):
            d.compare("M-WRITE-UQ-REUSE", ev["sample"], {
                **write_record_fields(ev["port"], exp),
            })
        assert all(e["addr"] != (pa1 & ~0xF) for e in fires)
        d.compare("M-WRITE-UQ-REUSE", final, {
            "status.sqEmpty": (1, 1),
            **ptr_records("sqDeqPtr", base + 2),
            **ptr_records("physicalUpperSqIdx", (64 + base + 2) & 0xFF),
        })

    d = ScenarioDriver(env)
    await d.reset()
    await cancel_reuse_phase(d, base=0, pa0=0x7000, pa1=0x8000,
                             pa_reuse=0x9000)

    # ---- Subcase C: single-entry head cancellation via level=1 ----
    d = ScenarioDriver(env)
    await d.reset()
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=head0,
    )
    uq = await setup_cross16_store(
        d, slot=0, vaddr=0x100E, paddr=0x200E, data=0x12345678, head=0,
        extra=BLOCK_ALL, second_pa=0x6000, uq_sq_ptr=0,
    )
    assert uq.value("unalignQueueReq.port0.ready") == 1
    resp = await fw_query_ptr(
        d, load_ptr=1, vaddr=0x50000, paddr=0x6000, size=2, base=head0,
    )
    d.compare("M-WRITE-UQ-CANCEL", resp, fw_response_records(
        0, 0, 0, forward_invalid=1, match_invalid=0,
        data_invalid=0, addr_invalid=0,
    ))
    red = await d.cycle(dict(
        head0, **redirect_updates(level=1, rob_idx=0),
        **uq_req_updates(0, 0x6004, valid=1),
    ))
    assert red.value("unalignQueueReq.port0.ready") == 0
    d.compare("M-WRITE-UQ-REDIRECT-READY0", red, {
        "unalignQueueReq.port0.ready": (1, 0),
    })
    saw_stall = recovered = False
    for _ in range(16):
        s = await d.cycle(dict(head0))
        stall = s.value("toLsqEnqCtrl.sqRecoverStall")
        ptr_v = s.value("toLsqEnqCtrl.sqRedirectPtr.valid")
        if stall == 1:
            saw_stall = True
        if saw_stall and stall == 0 and ptr_v == 0:
            recovered = True
            break
    assert recovered
    resp = await fw_query_ptr(
        d, load_ptr=1, vaddr=0x50000, paddr=0x6000, size=2, base=head0,
    )
    d.compare("M-WRITE-UQ-CANCEL", resp, fw_response_records(
        0, 0, 0, forward_invalid=0, match_invalid=0,
        data_invalid=0, addr_invalid=0,
    ))
    assert d.write_fires() == []

    # ---- Subcase D: second_flag boundary cancel/reuse phase ----
    d = ScenarioDriver(env)
    await d.reset()
    await advance_plain_flows(d, 0, 64)
    await cancel_reuse_phase(d, base=64, pa0=0xA000, pa1=0xB000,
                             pa_reuse=0xC000)
    sample_group(d, "FG-WRITE", uq_ready_condition="ready_when_match_not_full")
    sample_group(d, "FG-WRITE", uq_ready_condition="not_ready_when_full")
    sample_group(d, "FG-WRITE", uq_ready_condition="not_ready_on_redirect")
    sample_group(d, "FG-WRITE", uq_order="two_entries_fifo_order")
    sample_group(d, "FG-WRITE", uq_order="deq_fire_releases_head")
    sample_group(d, "FG-WRITE", uq_cancel_reuse="redirect_cancels_tail")
    sample_group(d, "FG-WRITE", uq_cancel_reuse="redirect_keeps_survivor")
    sample_group(d, "FG-WRITE", uq_cancel_reuse="reused_slot_correct_pa")



@pytest.mark.scenario("S-ZERO-ORDER")
@pytest.mark.asyncio
async def test_zero_order(env):
    d = ScenarioDriver(env)
    await d.reset()
    old = {"slot": 0, "rob": 0, "vaddr": 0x1000, "paddr": 0x2000,
           "data": 0x1111222233334444, "size": 2}
    zv, zp = 0x2040, 0x3040
    await drive_dispatch(
        d,
        [
            {"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1},
            {"lane": 1, "rob_idx": 1, "num_ls_elem": 1, "end_ptr": 2},
        ],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    await drive_single_store_setup(
        d, slot=0, rob=0, vaddr=old["vaddr"], paddr=old["paddr"],
        data=old["data"], size=old["size"], rob_head=0, extra=BLOCK_ALL,
    )
    await setup_store_full(
        d, slot=1, rob=1, vaddr=zv, paddr=zp, data=0, size=2,
        fu_op=7, rob_head=0, extra=BLOCK_ALL,
    )
    old_exp = logical_store_fields(
        old["vaddr"], old["paddr"], old["data"], old["size"]
    )
    zero_exp = logical_store_fields(zv, zp, 0, 2)
    zero_exp["wline"] = 1

    # Old ordinary store is accepted by Sbuffer while resp.empty stays low.
    ctrl_old = dict(READY_BOTH, **rob_head_updates(0), **{
        "sbufferCtrl.resp.empty": 0,
        "toDCache.req.ready": 1,
        "writeBack.ready": 0,
    })
    for _ in range(20):
        s = await d.cycle(ctrl_old)
        if len(d.write_fires()) == 1:
            break
    assert len(d.write_fires()) == 1
    assert d.write_fires()[0]["addr"] == old_exp["addr"]
    for _ in range(10):
        s = await d.cycle(ctrl_old)
        if read_ptr(s, "sqDeqPtr") == 1:
            break
    assert read_ptr(s, "sqDeqPtr") == 1

    # Commit CBO.zero behind it; block external zero-write acceptance.
    ctrl_zero_hold = dict(rob_head_updates(1), **{
        "writeToSbuffer.port0.req.ready": 0,
        "writeToSbuffer.port1.req.ready": 0,
        "sbufferCtrl.resp.empty": 0,
        "toDCache.req.ready": 1,
        "writeBack.ready": 0,
        "toUncacheBuffer.req.ready": 0,
    })
    timeline = []
    zero_valid = None
    for _ in range(20):
        s = await d.cycle(ctrl_zero_hold)
        timeline.append(s)
        if s.value("writeToSbuffer.port0.req.valid") == 1:
            zero_valid = s
            break
    assert zero_valid is not None
    assert all(t.value("sbufferCtrl.req.flush") == 0 for t in timeline[:-1])
    assert all(t.value("writeToSbuffer.port0.req.valid") == 0 for t in timeline[:-1])
    d.compare("M-ZERO-WLINE", zero_valid, {
        **write_record_fields(0, zero_exp),
        "toDCache.req.valid": (1, 0),
        "writeBack.valid": (1, 0),
    })
    d.compare("M-ZERO-WRITE-FIRST", zero_valid, {
        "writeToSbuffer.port0.req.valid": (1, 1),
        **write_record_fields(0, zero_exp),
        "writeBack.valid": (1, 0),
        "toDCache.req.valid": (1, 0),
        "status.sqEmpty": (1, 0),
        **ptr_records("sqDeqPtr", 1),
    })
    assert d.write_fires()[0]["addr"] == old_exp["addr"]

    # Set resp.empty=1 while zero write is still pending in the queue:
    # flush must remain pending and WB must not appear until old zero drains.
    ctrl_zero_wait = dict(ctrl_zero_hold, **{
        "sbufferCtrl.resp.empty": 1,
    })
    flush_samples = []
    for _ in range(4):
        s = await d.cycle(ctrl_zero_wait)
        flush_samples.append(s)
        assert s.value("writeToSbuffer.port0.req.valid") == 1
        assert s.value("sbufferCtrl.req.flush") == 1
        assert s.value("writeBack.valid") == 0
        assert read_ptr(s, "sqDeqPtr") == 1
    for s in flush_samples:
        d.compare("M-ZERO-FLUSH-THEN-WB", s, {
            "sbufferCtrl.req.flush": (1, 1),
            "writeBack.valid": (1, 0),
            "exceptionInfo.valid": (1, 0),
            "writeToSbuffer.port0.req.valid": (1, 1),
            "status.sqEmpty": (1, 0),
            **ptr_records("sqDeqPtr", 1),
        })
        d.compare("M-ZERO-NOCREDIT", s, {
            **ptr_records("sqDeqPtr", 1),
            "toLsqEnqCtrl.sqDeq.valid": (1, 0),
            "writeBack.valid": (1, 0),
            "status.sqEmpty": (1, 0),
        })

    # Accept the zero write; then WB appears once and stays under backpressure.
    ctrl_release = dict(ctrl_zero_wait, **{
        "writeToSbuffer.port0.req.ready": 1,
    })
    zero_fire_sample = None
    wb_hold = []
    for _ in range(25):
        s = await d.cycle(ctrl_release)
        if zero_fire_sample is None and len(d.write_fires()) >= 2:
            zero_fire_sample = s
        if zero_fire_sample is not None and s.value("writeBack.valid") == 1:
            wb_hold.append(s)
            if len(wb_hold) >= 3:
                break
    assert zero_fire_sample is not None
    fires = d.write_fires()
    assert len(fires) == 2
    assert fires[0]["addr"] == old_exp["addr"]
    assert fires[1]["addr"] == zero_exp["addr"]
    d.compare("M-ZERO-WLINE", fires[1]["sample"], {
        **write_record_fields(fires[1]["port"], zero_exp),
    })
    d.compare("M-ZERO-WRITE-FIRST", fires[1]["sample"], {
        **write_record_fields(fires[1]["port"], zero_exp),
        "writeBack.valid": (1, 0),
    })
    d.compare("M-ZERO-OLD-RESIDENT", fires[0]["sample"], {
        **write_record_fields(fires[0]["port"], old_exp),
    })
    d.compare("M-ZERO-OLD-RESIDENT", fires[1]["sample"], {
        **write_record_fields(fires[1]["port"], zero_exp),
    })
    assert len(wb_hold) >= 3, len(wb_hold)
    for s in wb_hold:
        assert read_ptr(s, "sqDeqPtr") == 1
        d.compare("M-ZERO-FLUSH-THEN-WB", s, {
            "writeBack.valid": (1, 1),
            "exceptionInfo.valid": (1, 1),
            "sbufferCtrl.req.flush": (1, 0),
            "writeBack.bits.robIdx.value": (8, 1),
            "status.sqEmpty": (1, 0),
            **ptr_records("sqDeqPtr", 1),
        })
        d.compare("M-ZERO-NOCREDIT", s, {
            **ptr_records("sqDeqPtr", 1),
            "writeBack.valid": (1, 1),
            "status.sqEmpty": (1, 0),
        })

    ctrl_wb = dict(ctrl_release, **{"writeBack.ready": 1})
    final = None
    for _ in range(20):
        s = await d.cycle(ctrl_wb)
        if read_ptr(s, "sqDeqPtr") == 2 and s.value("status.sqEmpty") == 1:
            final = s
            break
    assert final is not None
    assert len(d.wb_fires()) == 1 and d.wb_fires()[0]["rob_value"] == 1
    assert d.dcache_req_fires() == []
    d.compare("M-ZERO-FLUSH-THEN-WB", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        "sbufferCtrl.req.flush": (1, 0),
        "writeBack.valid": (1, 0),
        **ptr_records("sqDeqPtr", 2),
        **ptr_records("physicalUpperSqIdx", 66),
    })
    d.compare("M-ZERO-NOCREDIT", final, {
        "status.sqEmpty": (1, 1),
        **ptr_records("sqDeqPtr", 2),
        **ptr_records("physicalUpperSqIdx", 66),
    })
    sample_group(d, "FG-ZERO", zero_write="zero_write_first")
    sample_group(d, "FG-ZERO", zero_write="wline_set_non_cross16")
    sample_group(d, "FG-ZERO", zero_write="zero_data_mask_all_zero")
    sample_group(d, "FG-ZERO", zero_write="old_ordinary_resident_order")
    sample_group(d, "FG-ZERO", zero_sequence="flush_after_zero_write")
    sample_group(d, "FG-ZERO", zero_sequence="no_ordinary_credit")
    sample_group(d, "FG-ZERO", zero_sequence="wb_after_drain")
    sample_group(d, "FG-RETIRE", completion_events="zero_wb_fire")
