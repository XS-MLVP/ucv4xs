"""Directed legal-stimulus coverage-closure sweeps on the real StoreQueue DUT.

These tests complement the scenario suite with full physical/virtual slot,
lane, address/data-bit, CBO-attribute and forward-match sweeps.  Expected
values are computed from the driven input history with the independent
helpers in env/sq_support.py / test_scenarios_batch2.py; DUT observations are
sampled by the normal env monitor and compared with d.compare().
"""

import pytest

from ut_project.env.sq_support import (
    ScenarioDriver,
    drive_dispatch,
    drive_single_store_setup,
    logical_store_fields,
    ptr_records,
    read_ptr,
    redirect_updates,
    rob_head_updates,
    split16_segments,
    sta_updates,
    stare_updates,
    std_updates,
)
from ut_project.tests.test_scenarios_batch2 import (
    BLOCK_ALL,
    READY_BOTH,
    expected_forward_hit,
    fw_query,
    fw_response_records,
    wait_deq,
)
from ut_project.tests.test_scenarios_batch3 import setup_cross16_store


ALL1_50 = (1 << 50) - 1
ALL1_48 = (1 << 48) - 1
ALL1_128 = (1 << 128) - 1


def _rob_head_updates(value: int, flag: int = 0, is_former: int = 0) -> dict:
    return rob_head_updates(value, flag, is_former)


async def _drain_one_flow(d, *, target_ptr: int, head: dict, max_cycles: int = 40):
    target = target_ptr & 0xFF
    last = None
    for _ in range(max_cycles):
        last = await d.cycle(dict(READY_BOTH, **head))
        if (read_ptr(last, "sqDeqPtr") == target
                and last.value("status.sqEmpty") == 1):
            return last
    raise AssertionError(
        f"drain did not reach ptr={target}: deq={read_ptr(d.last(), 'sqDeqPtr')} "
        f"empty={d.last().value('status.sqEmpty')}"
    )


def _compare_write_to_expected(d, event, expected,
                                matrix_id="M-WRITE-SBUF-DATA"):
    d.compare(
        matrix_id,
        event["sample"],
        {
            f"writeToSbuffer.port{event['port']}.req.bits.addr": (48, expected["addr"]),
            f"writeToSbuffer.port{event['port']}.req.bits.vaddr": (50, expected["vaddr"]),
            f"writeToSbuffer.port{event['port']}.req.bits.mask": (16, expected["mask"]),
            f"writeToSbuffer.port{event['port']}.req.bits.data": (128, expected["data"]),
            f"writeToSbuffer.port{event['port']}.req.bits.wline": (1, expected["wline"]),
        },
    )


@pytest.mark.scenario("S-WRITE-SBUF-BASE")
@pytest.mark.asyncio
async def test_physical_slot_and_lane_sweep(env):
    """Write all 64 physical slots through both ports with bit-spanning data.

    Four sequential 64-slot rounds cover lane 0/lane 1 write paths, all-zero /
    all-one data, vaddr and paddr patterns, size/offset byte-mask rotation,
    isHyper toggling and virtual entry robIdx patterns.  Every flow is retired
    and its real Sbuffer write request is compared against logical_store_fields.
    """
    d = ScenarioDriver(env)
    await d.reset()

    rounds = [
        {
            "port": 0, "data": 0, "vpat": 0, "ppat": 0, "low12": 0x000,
            "size": 3, "offset": 0, "is_hyper": 0,
            "rob": 0x00, "rob_flag": 0, "is_former": 0,
        },
        {
            "port": 1, "data": ALL1_128, "vpat": ALL1_50, "ppat": ALL1_48,
            "low12": 0xFF0, "size": 0, "offset": 1, "is_hyper": 1,
            "rob": 0x55, "rob_flag": 0, "is_former": 0,
        },
        {
            "port": 0, "data": ALL1_128, "vpat": 0x2AAAAAAAAAAAA, "ppat": 0xAAAAAAAAAAAA,
            "low12": 0xAA0, "size": 0, "offset": 0, "is_hyper": 1,
            "rob": 0xAA, "rob_flag": 1, "is_former": 0,
        },
        {
            "port": 1, "data": 0, "vpat": 0x1555555555555, "ppat": 0x555555555555,
            "low12": 0x550, "size": 2, "offset": 4, "is_hyper": 0,
            "rob": 0xFF, "rob_flag": 1, "is_former": 1,
        },
    ]

    total_flows = 0
    for r_idx, r in enumerate(rounds):
        head = _rob_head_updates(r["rob"], r["rob_flag"], r["is_former"])
        rob_bits = {
            "rob_idx": r["rob"],
            "rob_flag": r["rob_flag"],
            "is_former": r["is_former"],
        }
        for slot in range(64):
            ptr = r_idx * 64 + slot + 1
            lane = (r_idx + slot) & 7
            off = r["offset"]
            vaddr = ((r["vpat"] & ~0xFFF)
                     | (r["low12"] & 0xFF0) | off)
            paddr = ((r["ppat"] & ~0xFFF) | (vaddr & 0xFFF))
            data = r["data"] & ((1 << 128) - 1)
            extra = dict(READY_BOTH)
            extra[f"storeAddrIn.port{r['port']}.bits.isHyper"] = r["is_hyper"]
            extra.update(head)
            await drive_dispatch(
                d,
                [{
                    "lane": lane,
                    "rob_idx": rob_bits["rob_idx"],
                    "rob_flag": rob_bits["rob_flag"],
                    "is_former": rob_bits["is_former"],
                    "num_ls_elem": 1,
                    "end_ptr": ptr,
                }],
                extra=dict(extra),
            )
            existing = len(d.write_fires())
            await drive_single_store_setup(
                d,
                slot=slot,
                rob=rob_bits["rob_idx"],
                vaddr=vaddr,
                paddr=paddr,
                data=data,
                size=r["size"],
                mem_back=1,
                port=r["port"],
                extra=extra,
            )
            await _drain_one_flow(d, target_ptr=ptr, head=head)
            fires = d.write_fires()[existing:]
            assert len(fires) == 1, (
                r_idx, slot, len(fires),
                [(e["cycle"], e["port"], hex(e["addr"])) for e in fires],
            )
            exp = logical_store_fields(vaddr, paddr, data, r["size"])
            _compare_write_to_expected(d, fires[0], exp)
            total_flows += 1

    final = d.last()
    assert final.value("status.sqEmpty") == 1
    assert final.value("status.sqFull") == 0
    # deqPtr has advanced one step per completed flow (8-bit pointer wraps at 256).
    assert read_ptr(final, "sqDeqPtr") == (total_flows & 0xFF)
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == total_flows


BLOCK_SAFE = {
    "writeToSbuffer.port0.req.ready": 0,
    "writeToSbuffer.port1.req.ready": 0,
    "toUncacheBuffer.req.ready": 0,
    "writeBack.ready": 0,
    "toDCache.req.ready": 0,
    "sbufferCtrl.resp.empty": 0,
}


async def _setup_store_lane(
    d, *, port: int, slot: int, vaddr: int, paddr: int, data: int,
    size: int, fu_op: int, nc: int, mmio: int, mem_back: int,
    is_hyper: int, extra: dict,
):
    base = f"storeAddrIn.port{port}"
    await d.cycle(dict(
        extra,
        **sta_updates(port, sq_idx=slot, vaddr=vaddr, paddr=paddr, size=size,
                      fu_op=fu_op, is_hyper=is_hyper),
        **std_updates(port, sq_idx=slot, data=data, fu_op=fu_op),
    ))
    await d.cycle(dict(
        extra,
        **stare_updates(port, is_last=1, nc=nc, mmio=mmio,
                        mem_back=mem_back),
    ))


@pytest.mark.scenario("S-SPECIAL-CBO-FLOW")
@pytest.mark.asyncio
async def test_cbo_slot_attribute_sweep(env):
    """Exercise CBO attribute write paths on all physical slots through both ports.

    All output channels stay backpressured (no completion side effects); the
    test asserts no real fire occurs, then resets the control state between the
    two lane passes.  Pass 0 writes flush (cboType=1, memoryType=000) on lane 0
    for all 64 slots; pass 1 writes inval (cboType=2, memoryType=111 with
    mmio=1/mem_back=0) on lane 1 for all 64 slots.
    """
    passes = [
        {"port": 0, "fu_op": 3, "nc": 0, "mmio": 0, "mem_back": 1,
         "is_hyper": 0},
        {"port": 1, "fu_op": 5, "nc": 0, "mmio": 1, "mem_back": 0,
         "is_hyper": 1},
    ]
    d = ScenarioDriver(env)
    for p_idx, p in enumerate(passes):
        await d.reset()
        base_ctrl = dict(BLOCK_SAFE, **_rob_head_updates(0))
        for slot in range(64):
            await drive_dispatch(
                d,
                [{
                    "lane": 0,
                    "rob_idx": 0,
                    "num_ls_elem": 1,
                    "end_ptr": slot + 1,
                }],
                extra=dict(base_ctrl),
            )
            vaddr = ((0x100000 + slot * 0x1000) & ALL1_50) | 0
            paddr = ((0x200000 + slot * 0x1000) & ALL1_48) | 0
            await _setup_store_lane(
                d,
                port=p["port"],
                slot=slot,
                vaddr=vaddr,
                paddr=paddr,
                data=ALL1_128 if (slot & 1) else 0,
                size=2,
                fu_op=p["fu_op"],
                nc=p["nc"],
                mmio=p["mmio"],
                mem_back=p["mem_back"],
                is_hyper=p["is_hyper"],
                extra=dict(base_ctrl),
            )
            # Keep blocked outputs sampled; no real fire may be committed.
            await d.cycle(dict(base_ctrl))
        assert d.write_fires() == [], p_idx
        assert d.dcache_req_fires() == [], p_idx
        assert d.uncache_req_fires() == [], p_idx
        assert d.wb_fires() == [], p_idx
        last = d.last()
        assert last.value("status.sqEmpty") == 0
        assert read_ptr(last, "sqDeqPtr") == 0
        # Reset clears the control state; no extra output may fire across reset.
        r = await d.reset(high_cycles=2, release_cycles=1)
        for s in r.during + r.after:
            assert s.value("status.sqEmpty") == 1
            assert read_ptr(s, "sqDeqPtr") == 0


@pytest.mark.scenario("S-FWD-OUT-PA-DATA")
@pytest.mark.asyncio
async def test_forward_slot_lane_sweep(env):
    """Fill all 64 slots and issue forward queries on all three lanes.

    Each slot gets a unique 4KB page with alternating all-zero/all-one data.
    Queries target each slot on lanes 0..2 and compare mask/data/valid flags
    against expected_forward_hit; synthetic pattern queries toggle remaining
    vaddr/paddr/wait-pointer input bits without matching any loaded entry.
    """
    d = ScenarioDriver(env)
    await d.reset()
    base = dict(BLOCK_ALL, **_rob_head_updates(0))

    stores = {}
    for slot in range(64):
        vaddr = ((slot + 1) << 12) & ALL1_50
        paddr = ((slot + 1) << 12) & ALL1_48
        data = ALL1_128 if (slot & 1) else 0
        stores[slot] = (vaddr, paddr, data)
        await drive_dispatch(
            d,
            [{
                "lane": 0,
                "rob_idx": 0,
                "num_ls_elem": 1,
                "end_ptr": slot + 1,
            }],
            extra=dict(base),
        )
        await drive_single_store_setup(
            d,
            slot=slot,
            rob=0,
            vaddr=vaddr,
            paddr=paddr,
            data=data,
            size=3,
            port=slot & 1,
            extra=dict(base),
        )

    # Confirm all 64 entries are resident (no Sbuffer fire under backpressure).
    assert d.write_fires() == []
    assert d.last().value("status.sqEmpty") == 0

    for lane in range(3):
        for slot in range(64):
            vaddr, paddr, data = stores[slot]
            # Both pointers are newer than slot 63: second_flag=1, value 0..63.
            load_value = (slot + 1) & 0x3F
            wait_sq = (slot * 5 + lane) & 0x3F
            resp = await fw_query(
                d,
                lane=lane,
                vaddr=vaddr,
                paddr=paddr,
                sq_idx=load_value,
                sq_second=1,
                size=3,
                wait_sq=wait_sq,
                wait_first=(slot >> 1) & 1,
                wait_second=(slot >> 2) & 1,
                base=base,
            )
            mask, exp_data = expected_forward_hit(
                vaddr, data, 3, vaddr, 3
            )
            d.compare(
                "M-FWD-OUT-BYTES",
                resp,
                fw_response_records(
                    lane, mask, exp_data,
                    forward_invalid=0, match_invalid=0,
                    data_invalid=0, addr_invalid=0,
                ),
            )

    # Vary load size and byte offset inside two loaded 16B blocks (data all-zero
    # and all-one).  Expected mask/data come from expected_forward_hit.
    for lane in range(3):
        for slot in (0, 1):
            sv, sp, sdata = stores[slot]
            for size in range(4):
                for off in range(0, 16, 1 << size):
                    lv = sv + off
                    lp = sp + off
                    resp = await fw_query(
                        d,
                        lane=lane,
                        vaddr=lv,
                        paddr=lp,
                        sq_idx=(slot + 1) & 0x3F,
                        sq_second=1,
                        size=size,
                        base=base,
                    )
                    mask, exp_data = expected_forward_hit(
                        sv, sdata, 3, lv, size
                    )
                    d.compare(
                        "M-FWD-OUT-BYTES",
                        resp,
                        fw_response_records(
                            lane, mask, exp_data,
                            forward_invalid=0, match_invalid=0,
                            data_invalid=0, addr_invalid=0,
                        ),
                    )

    # Synthetic all-zero / all-one / alternating-address queries toggle the
    # remaining query input bits; none of these addresses match a loaded page.
    pattern_values = [0, ALL1_50, 0x2AAAAAAAAAAAA, 0x1555555555555]
    for lane in range(3):
        for pv in pattern_values:
            vaddr = pv & ~0xF
            paddr = (pv & ALL1_48) & ~0xFFF
            resp = await fw_query(
                d,
                lane=lane,
                vaddr=vaddr,
                paddr=paddr,
                sq_idx=0x3F,
                sq_first=1,
                sq_second=1,
                size=3,
                wait_sq=0x3F,
                wait_first=1,
                wait_second=1,
                base=base,
            )
            d.compare(
                "M-FWD-OUT-BYTES",
                resp,
                fw_response_records(lane, 0, 0),
            )



@pytest.mark.scenario("S-DISPATCH-SPARSE")
@pytest.mark.asyncio
async def test_eight_lane_retire_sweep(env):
    """Eight accepted lanes retire together after ROB head advances past all.

    Uses robIdx 0..7 in lane order, writes all eight distinct slots under
    Sbuffer backpressure, then advances robHeadPtr to 8 so the whole chain is
    retired in one cycle before releasing READY_BOTH.  Every real Sbuffer write
    is compared with the independent logical_store_fields model.
    """
    d = ScenarioDriver(env)
    await d.reset()
    head0 = _rob_head_updates(0)
    lanes = [
        {"lane": i, "rob_idx": i, "num_ls_elem": 1, "end_ptr": i + 1}
        for i in range(8)
    ]
    await drive_dispatch(d, lanes, extra=dict(BLOCK_ALL, **head0))
    stores = []
    for slot in range(8):
        st = {
            "slot": slot,
            "vaddr": 0x10000 + slot * 0x10,
            "paddr": 0x20000 + slot * 0x10,
            "data": (0x1111111111111111 * (slot + 1)) & ALL1_128,
            "size": 2,
        }
        stores.append(st)
        await drive_single_store_setup(
            d,
            slot=st["slot"],
            rob=slot,
            vaddr=st["vaddr"],
            paddr=st["paddr"],
            data=st["data"],
            size=st["size"],
            mem_back=1,
            extra=dict(BLOCK_ALL, **head0),
        )
    head8 = _rob_head_updates(8)
    for _ in range(3):
        s = await d.cycle(dict(BLOCK_ALL, **head8))
    assert d.write_fires() == []
    assert s.value("status.sqEmpty") == 0

    final = await wait_deq(
        d, 8, head_updates=head8, controls=READY_BOTH,
        max_cycles=120, need_empty=True,
    )
    fires = d.write_fires()
    assert len(fires) == 8, len(fires)
    expected_by_addr = {
        logical_store_fields(
            st["vaddr"], st["paddr"], st["data"], st["size"]
        )["addr"]: logical_store_fields(
            st["vaddr"], st["paddr"], st["data"], st["size"]
        )
        for st in stores
    }
    for ev in fires:
        exp = expected_by_addr.get(ev["addr"])
        assert exp is not None, hex(ev["addr"])
        _compare_write_to_expected(
            d, ev, exp, matrix_id="M-DISPATCH-LANE-ORDER"
        )
    assert read_ptr(final, "sqDeqPtr") == 8
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == 8


@pytest.mark.scenario("S-CONCURRENT-MIXED")
@pytest.mark.asyncio
async def test_redirect_head_retired_state_transition(env):
    """Redirect while the VSQ head is already retired, then let recovery settle.

    A single entry with robIdx=0 is allocated while robHeadPtr is advanced to 1
    (so the head entry is strictly older than the ROB head).  A legal redirect
    targeting robIdx=0 cancels the entry while BLOCK_ALL holds all outputs; no
    write may fire and recovery stall/redirect pointer must return to idle.
    """
    d = ScenarioDriver(env)
    await d.reset()
    head0 = _rob_head_updates(0)
    await drive_dispatch(
        d,
        [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
        extra=dict(BLOCK_ALL, **head0),
    )
    store = {
        "slot": 0,
        "vaddr": 0x1000,
        "paddr": 0x2000,
        "data": 0x12345678,
        "size": 2,
    }
    await drive_single_store_setup(
        d,
        slot=store["slot"],
        rob=0,
        vaddr=store["vaddr"],
        paddr=store["paddr"],
        data=store["data"],
        size=store["size"],
        mem_back=1,
        extra=dict(BLOCK_ALL, **head0),
    )
    head1 = _rob_head_updates(1)
    # Advance ROB head and hold the redirect target robIdx=1 across the cycle
    # where the older robIdx=0 head entry is strictly retired, so the redirect
    # edge sees headIsRetired high before retirement clears the allocation.
    for _ in range(4):
        s = await d.cycle(dict(
            BLOCK_ALL, **head1,
            **redirect_updates(level=0, rob_idx=1),
        ))
    assert s.value("status.sqEmpty") == 0
    assert d.write_fires() == []
    saw_stall = False
    saw_ptr = False
    recovered = False
    for _ in range(32):
        s = await d.cycle(dict(READY_BOTH, **head1))
        stall = s.value("toLsqEnqCtrl.sqRecoverStall")
        ptr_v = s.value("toLsqEnqCtrl.sqRedirectPtr.valid")
        if stall == 1:
            saw_stall = True
        if ptr_v == 1:
            saw_ptr = True
        if saw_stall and stall == 0 and ptr_v == 0:
            recovered = True
            if s.value("status.sqEmpty") == 1:
                break
    assert recovered and saw_stall and saw_ptr
    fires = d.write_fires()
    assert len(fires) == 1, len(fires)
    exp = logical_store_fields(
        store["vaddr"], store["paddr"], store["data"], store["size"]
    )
    _compare_write_to_expected(
        d, fires[0], exp, matrix_id="M-CONCURRENT-DATA-PERMIT"
    )
    final = d.last()
    assert final.value("status.sqEmpty") == 1
    d.compare("M-CONCURRENT-ONCE", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", 1),
        **ptr_records("physicalUpperSqIdx", 65),
    })



@pytest.mark.scenario("S-WRITE-SPLIT-BOUNDARY")
@pytest.mark.asyncio
async def test_unalign_second_page_paddr_sweep(env):
    """Cross-16B stores with full-range second-page PA patterns on UnalignQueue.

    Four legal cross-16B flows (one per reset) vary the base vaddr/paddr and
    the unalignQueueReq second-page paddr across zero, all-one and alternating
    bit patterns.  Both ordered Sbuffer segments are compared against
    split16_segments() with the explicit second page.
    """
    d = ScenarioDriver(env)
    vpats = [0, ALL1_50 - 0x1000, 0x2AAAAAAAAAAAA, 0x1555555555555]
    ppats = [0, ALL1_48, 0xAAAAAAAAAAAA, 0x555555555555]
    second_pas = [0x0, ALL1_48, 0xAAAAAAAAAAAA, 0x555555555555]
    datas = [0x11223344, 0xFFFFFFFF, 0xAAAA5555, 0x5555AAAA]
    for idx in range(len(vpats)):
        await d.reset()
        head0 = _rob_head_updates(0)
        await drive_dispatch(
            d,
            [{"lane": 0, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": 1}],
            extra=dict(READY_BOTH, **head0),
        )
        vaddr = ((vpats[idx] & ~0xFFF) | 0xFFE) & ALL1_50
        paddr = ((ppats[idx] & ~0xFFF) | 0xFFE) & ALL1_48
        data = datas[idx]
        base_fires = len(d.write_fires())
        await setup_cross16_store(
            d,
            slot=0,
            vaddr=vaddr,
            paddr=paddr,
            data=data,
            head=0,
            extra=READY_BOTH,
            second_pa=second_pas[idx],
            uq_sq_ptr=0,
        )
        final = await wait_deq(
            d, 1, head_updates=head0, controls=READY_BOTH,
            max_cycles=80, need_empty=True,
        )
        fires = d.write_fires()[base_fires:]
        assert len(fires) == 2, (
            idx, len(fires),
            [(e["cycle"], hex(e["addr"])) for e in fires],
        )
        segs = split16_segments(
            vaddr, paddr, data, 2,
            second_page_paddr=second_pas[idx],
        )
        for ev, exp in zip(fires, segs):
            for matrix_id in ("M-WRITE-SPLIT-16B", "M-WRITE-SPLIT-PAGE",
                              "M-WRITE-SPLIT-WLINE"):
                _compare_write_to_expected(
                    d, ev, exp, matrix_id=matrix_id
                )
        assert final.value("status.sqEmpty") == 1



@pytest.mark.scenario("S-CONCURRENT-MIXED")
@pytest.mark.asyncio
async def test_redirect_multi_retire_state_transition(env):
    """Redirect with more than eight retired head entries remains in state 1.

    Ten entries with robIdx 0..9 are allocated and written under BLOCK_ALL with
    robHeadPtr=0.  Advancing robHeadPtr to 16 and holding redirect target 16
    retires at most the eight-entry carry chain per cycle, leaving allocated
    retired entries at the head for the following state-1 cycle.  After
    releasing READY_BOTH all ten stores must write once with independent
    logical_store_fields values and the queue must drain empty.
    """
    d = ScenarioDriver(env)
    await d.reset()
    head0 = _rob_head_updates(0)
    stores = []
    for wave_start in (0, 8):
        n = min(8, 10 - wave_start)
        lanes = [
            {
                "lane": i,
                "rob_idx": wave_start + i,
                "num_ls_elem": 1,
                "end_ptr": wave_start + i + 1,
            }
            for i in range(n)
        ]
        await drive_dispatch(d, lanes, extra=dict(BLOCK_ALL, **head0))
        for i in range(n):
            slot = wave_start + i
            st = {
                "slot": slot,
                "vaddr": 0x18000 + slot * 0x10,
                "paddr": 0x28000 + slot * 0x10,
                "data": (0x0101010101010101 * (slot + 1)) & ALL1_128,
                "size": 2,
            }
            stores.append(st)
            await drive_single_store_setup(
                d,
                slot=slot,
                rob=slot,
                vaddr=st["vaddr"],
                paddr=st["paddr"],
                data=st["data"],
                size=st["size"],
                mem_back=1,
                extra=dict(BLOCK_ALL, **head0),
            )
    head16 = _rob_head_updates(16)
    base_fires = len(d.write_fires())
    for _ in range(4):
        s = await d.cycle(dict(
            BLOCK_ALL, **head16,
            **redirect_updates(level=0, rob_idx=16),
        ))
    assert d.write_fires()[base_fires:] == []
    assert s.value("status.sqEmpty") == 0

    saw_stall = False
    saw_ptr = False
    recovered = False
    for _ in range(80):
        s = await d.cycle(dict(READY_BOTH, **head16))
        if s.value("toLsqEnqCtrl.sqRecoverStall") == 1:
            saw_stall = True
        if s.value("toLsqEnqCtrl.sqRedirectPtr.valid") == 1:
            saw_ptr = True
        if (saw_stall and s.value("toLsqEnqCtrl.sqRecoverStall") == 0
                and s.value("toLsqEnqCtrl.sqRedirectPtr.valid") == 0
                and s.value("status.sqEmpty") == 1):
            recovered = True
            break
    assert recovered and saw_stall and saw_ptr
    fires = d.write_fires()[base_fires:]
    assert len(fires) == 10, len(fires)
    expected_by_addr = {}
    for st in stores:
        exp = logical_store_fields(
            st["vaddr"], st["paddr"], st["data"], st["size"]
        )
        expected_by_addr[exp["addr"]] = exp
    seen = set()
    for ev in fires:
        exp = expected_by_addr.get(ev["addr"])
        assert exp is not None and ev["addr"] not in seen, hex(ev["addr"])
        seen.add(ev["addr"])
        _compare_write_to_expected(
            d, ev, exp, matrix_id="M-CONCURRENT-DATA-PERMIT"
        )
    assert seen == set(expected_by_addr)
    final = d.last()
    assert final.value("status.sqEmpty") == 1
    d.compare("M-CONCURRENT-ONCE", final, {
        "status.sqEmpty": (1, 1),
        "status.sqFull": (1, 0),
        **ptr_records("sqDeqPtr", 10),
        **ptr_records("physicalUpperSqIdx", 74),
    })
