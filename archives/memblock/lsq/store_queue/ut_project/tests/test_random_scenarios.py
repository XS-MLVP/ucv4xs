"""Replayable constrained-random StoreQueue scenarios on the real DUT.

Every node reads the task seed from the pytest option wired by conftest.py into
the native DUT constructor and uses a local Random(seed) for its producer
choices, so targeted and full runs replay the same legal input history.
Expected values come from independent byte/mask/pointer/ledger models in
env/sq_support.py and the scenario helpers, never from DUT internal state.
"""

import random

import pytest

from ut_project.env.sq_support import (
    ScenarioDriver,
    drive_dispatch,
    drive_single_store_setup,
    logical_store_fields,
    ptr_records,
    read_ptr,
    rob_head_updates,
    split16_segments,
    sta_updates,
    stare_updates,
    std_updates,
    write_record_fields,
)
from ut_project.tests.test_scenarios_batch1 import (
    compare_forward_response,
    forward_query_response,
)
from ut_project.tests.test_scenarios_batch2 import (
    BLOCK_ALL,
    READY_BOTH,
    expected_forward_hit,
    ready_vec_records,
    store_byte_mask,
    wait_deq,
)
from ut_project.tests.test_scenarios_batch3 import (
    setup_store_full,
    uncache_fields,
    uncache_req_records,
    uq_req_updates,
    wb_exception_records,
)


def _task_seed(request) -> int:
    return int(request.config.getoption("toffee_ut_seed"))


def _rand_non_cross_store(rng: random.Random) -> dict:
    """Legal aligned non-cross-16B ordinary store input from the producer."""
    size = rng.randrange(0, 4)
    nbytes = 1 << size
    offset = rng.choice(list(range(0, 17 - nbytes, nbytes)))
    page = rng.randrange(0, 1 << 16) << 12
    block = rng.randrange(0, 256) << 4
    vaddr = page | block | offset
    paddr = (rng.randrange(0, 1 << 16) << 12) | offset
    data = rng.getrandbits(8 * nbytes)
    return {
        "vaddr": vaddr,
        "paddr": paddr,
        "data": data,
        "size": size,
    }


async def _setup_cross16_size(
    d,
    *,
    slot: int,
    vaddr: int,
    paddr: int,
    data: int,
    size: int,
    head: int,
    extra: dict | None,
    second_pa: int | None = None,
    uq_sq_ptr: int | None = None,
):
    """Cross-16B STA/STD sequence with an explicit size and optional UQ entry."""
    common = dict(extra or {})
    first = dict(
        common,
        **sta_updates(
            0, sq_idx=slot, vaddr=vaddr, paddr=paddr, size=size,
            is_unalign=1, cross16=1, is_last=0,
        ),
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
        **sta_updates(
            0, sq_idx=slot, vaddr=vaddr, paddr=paddr, size=size,
            is_unalign=1, cross16=1, is_last=1,
        ),
        **rob_head_updates(head),
    ))
    await d.cycle(dict(
        common,
        **stare_updates(0, is_last=1, mem_back=1),
        **rob_head_updates(head),
    ))
    return uq_cycle


@pytest.mark.random
@pytest.mark.scenario("S-DISPATCH-SPARSE")
@pytest.mark.asyncio
async def test_dispatch_sparse_random(env, request):
    seed = _task_seed(request)
    rng = random.Random(seed)
    d = ScenarioDriver(env)
    await d.reset()
    next_rob = 0
    next_slot = 0
    write_cursor = 0
    deq_cursor = 0
    rounds = 4
    for rnd in range(rounds):
        roles = [
            rng.choice(["accepted", "accepted", "invalid", "noalloc", "idle"])
            for _ in range(8)
        ]
        accepted = [i for i, role in enumerate(roles) if role == "accepted"]
        if not accepted:
            lane = rng.randrange(8)
            roles[lane] = "accepted"
            accepted = [lane]
        accepted = accepted[:4]
        lanes = []
        for order, lane in enumerate(accepted):
            rob_idx = next_rob + order
            lanes.append({
                "lane": lane, "valid": 1, "need_alloc": 1,
                "rob_idx": rob_idx, "num_ls_elem": 1,
                "end_ptr": next_slot + order + 1,
            })
        for lane in range(8):
            if lane in accepted:
                continue
            role = roles[lane]
            if role == "invalid":
                lanes.append({
                    "lane": lane, "valid": 0, "need_alloc": 1,
                    "rob_idx": rng.randrange(0, 64), "num_ls_elem": 1,
                    "end_ptr": rng.randrange(0, 64),
                })
            elif role == "noalloc":
                lanes.append({
                    "lane": lane, "valid": 1, "need_alloc": 0,
                    "rob_idx": rng.randrange(0, 64), "num_ls_elem": 1,
                    "end_ptr": rng.randrange(0, 64),
                })
        await drive_dispatch(
            d, lanes, extra=dict(READY_BOTH, **rob_head_updates(next_rob))
        )
        stores = []
        for order in range(len(accepted)):
            st = _rand_non_cross_store(rng)
            st["slot"] = next_slot + order
            st["rob_idx"] = next_rob + order
            stores.append(st)
        for st in stores:
            await drive_single_store_setup(
                d, slot=st["slot"], rob=st["rob_idx"],
                vaddr=st["vaddr"], paddr=st["paddr"],
                data=st["data"], size=st["size"],
                rob_head=next_rob, extra=READY_BOTH,
            )
        for i in range(len(stores)):
            for _ in range(4):
                await d.cycle(dict(
                    READY_BOTH, **rob_head_updates(next_rob + i)
                ))
        final = None
        for _ in range(120):
            s = await d.cycle(dict(
                READY_BOTH, **rob_head_updates(next_rob + len(stores))
            ))
            if (s.value("status.sqEmpty") == 1
                    and read_ptr(s, "sqDeqPtr") == next_slot + len(stores)):
                final = s
                break
        assert final is not None, (rnd, roles, accepted)
        expected = [
            logical_store_fields(st["vaddr"], st["paddr"], st["data"], st["size"])
            for st in stores
        ]
        all_fires = d.write_fires()
        obs = all_fires[write_cursor:]
        write_cursor = len(all_fires)
        assert len(obs) == len(stores), (rnd, len(obs), len(stores))
        for ev, exp in zip(obs, expected):
            d.compare("M-DISPATCH-LANE-ORDER", ev["sample"],
                      write_record_fields(ev["port"], exp))
        deq_now = sum(ev["bits"] for ev in d.sqdeq_events())
        assert deq_now - deq_cursor == len(stores), (
            rnd, deq_now, deq_cursor, len(stores)
        )
        deq_cursor = deq_now
        next_rob += len(stores)
        next_slot += len(stores)
        d.compare("M-DISPATCH-FILTER", final, {
            "status.sqEmpty": (1, 1),
            "status.sqFull": (1, 0),
            **ptr_records("sqDeqPtr", next_slot),
            **ptr_records("physicalUpperSqIdx", (64 + next_slot) & 0xFF),
        })


@pytest.mark.random
@pytest.mark.scenario("S-WRITE-SBUF-BASE")
@pytest.mark.asyncio
async def test_write_sbuf_random(env, request):
    seed = _task_seed(request)
    rng = random.Random(seed)
    d = ScenarioDriver(env)
    await d.reset()
    for idx in range(12):
        st = _rand_non_cross_store(rng)
        exp = logical_store_fields(
            st["vaddr"], st["paddr"], st["data"], st["size"]
        )
        existing = len(d.write_fires())
        await drive_dispatch(
            d,
            [{"lane": 0, "rob_idx": idx, "num_ls_elem": 1, "end_ptr": idx + 1}],
            extra=dict(READY_BOTH, **rob_head_updates(idx)),
        )
        await drive_single_store_setup(
            d, slot=idx & 0x3F, rob=idx,
            vaddr=st["vaddr"], paddr=st["paddr"],
            data=st["data"], size=st["size"],
            rob_head=idx, extra=READY_BOTH,
        )
        for _ in range(rng.randrange(0, 3)):
            hold_s = await d.cycle(dict(
                rob_head_updates(idx),
                **{"writeToSbuffer.port0.req.ready": 0,
                   "writeToSbuffer.port1.req.ready": 0},
            ))
            if hold_s.value("writeToSbuffer.port0.req.valid") == 1:
                d.compare("M-WRITE-SBUF-BACKPRESSURE", hold_s,
                          write_record_fields(0, exp))
        final = await wait_deq(
            d, idx + 1, head_updates=rob_head_updates(idx),
            controls=READY_BOTH, max_cycles=80, need_empty=True,
        )
        fires = d.write_fires()[existing:]
        assert len(fires) == 1, (idx, len(fires))
        d.compare("M-WRITE-SBUF-DATA", fires[0]["sample"],
                  write_record_fields(fires[0]["port"], exp))
        assert final.value("status.sqEmpty") == 1
        assert read_ptr(final, "sqDeqPtr") == idx + 1


@pytest.mark.random
@pytest.mark.scenario("S-WRITE-SPLIT-BOUNDARY")
@pytest.mark.asyncio
async def test_write_split_random(env, request):
    seed = _task_seed(request)
    rng = random.Random(seed)
    d = ScenarioDriver(env)
    await d.reset()
    for idx in range(6):
        size = rng.choice([1, 2, 3])
        nbytes = 1 << size
        offset = rng.randrange(max(0, 17 - nbytes), 16)
        data = rng.getrandbits(8 * nbytes)
        use_uq = rng.random() < 0.5
        # UQ second-page entries are only addressed for page-crossing stores
        # (block 0xFF + offset > 0xFFF); non-UQ cross-16B stays in one page.
        block = 0xFF if use_uq else rng.randrange(0, 0xFF)
        vaddr = (rng.randrange(0, 1 << 16) << 12) | (block << 4) | offset
        paddr = (rng.randrange(0, 1 << 16) << 12) | offset
        second_pa = (
            ((rng.randrange(0x100, 0x10000) << 4) & ((1 << 48) - 1))
            if use_uq else None
        )
        slot = idx & 0x3F
        await drive_dispatch(
            d,
            [{"lane": 0, "rob_idx": idx, "num_ls_elem": 1, "end_ptr": idx + 1}],
            extra=dict(BLOCK_ALL, **rob_head_updates(idx)),
        )
        for _ in range(20):
            s = await d.cycle(dict(BLOCK_ALL, **rob_head_updates(idx)))
            if read_ptr(s, "toLoadQueue.stAddrReadySqPtr") == idx:
                break
        assert read_ptr(d.last(), "toLoadQueue.stAddrReadySqPtr") == idx
        uq = await _setup_cross16_size(
            d, slot=slot, vaddr=vaddr, paddr=paddr, data=data, size=size,
            head=idx, extra=BLOCK_ALL,
            second_pa=second_pa, uq_sq_ptr=(idx if use_uq else None),
        )
        if use_uq:
            assert uq.value("unalignQueueReq.port0.ready") == 1
        segs = split16_segments(
            vaddr, paddr, data, size, second_page_paddr=second_pa
        )
        existing = len(d.write_fires())
        deq_before = sum(ev["bits"] for ev in d.sqdeq_events())
        for _ in range(rng.randrange(0, 3)):
            hold_s = await d.cycle(dict(
                BLOCK_ALL, **rob_head_updates(idx),
                **{"writeToSbuffer.port0.req.ready": 0,
                   "writeToSbuffer.port1.req.ready": 0},
            ))
            if hold_s.value("writeToSbuffer.port0.req.valid") == 1:
                d.compare("M-WRITE-SPLIT-16B", hold_s,
                          write_record_fields(0, segs[0]))
            if hold_s.value("writeToSbuffer.port1.req.valid") == 1:
                d.compare("M-WRITE-SPLIT-16B", hold_s,
                          write_record_fields(1, segs[1]))
        final = await wait_deq(
            d, idx + 1, head_updates=rob_head_updates(idx),
            controls=READY_BOTH, max_cycles=100, need_empty=True,
        )
        fires = d.write_fires()[existing:]
        assert len(fires) == 2, (idx, size, offset, use_uq, len(fires))
        for ev, exp in zip(fires, segs):
            d.compare("M-WRITE-SPLIT-16B", ev["sample"],
                      write_record_fields(ev["port"], exp))
            d.compare("M-WRITE-SPLIT-PAGE", ev["sample"],
                      write_record_fields(ev["port"], exp))
            d.compare("M-WRITE-SPLIT-WLINE", ev["sample"],
                      write_record_fields(ev["port"], exp))
        assert fires[0]["port"] == 0 and fires[0]["addr"] == segs[0]["addr"]
        assert fires[1]["port"] == 1 and fires[1]["addr"] == segs[1]["addr"]
        deq_after = sum(ev["bits"] for ev in d.sqdeq_events())
        assert deq_after - deq_before == 1, (idx, deq_after, deq_before)
        assert final.value("status.sqEmpty") == 1
        assert read_ptr(final, "sqDeqPtr") == idx + 1


@pytest.mark.random
@pytest.mark.scenario("S-FWD-MATCH-ORDER")
@pytest.mark.asyncio
async def test_fwd_match_order_random(env, request):
    seed = _task_seed(request)
    rng = random.Random(seed)
    d = ScenarioDriver(env)
    await d.reset()
    k = 4
    blocks = rng.sample(range(0x100, 0x400), k)
    stores = []
    for i in range(k):
        size = rng.randrange(0, 4)
        nbytes = 1 << size
        offset = rng.choice(list(range(0, 17 - nbytes, nbytes)))
        vaddr = (blocks[i] << 4) | offset
        paddr = ((blocks[i] + 0x800) << 4) | offset
        data = rng.getrandbits(8 * nbytes)
        stores.append({
            "slot": i, "vaddr": vaddr, "paddr": paddr,
            "data": data, "size": size,
        })
    await drive_dispatch(
        d,
        [{"lane": i, "rob_idx": 0, "num_ls_elem": 1, "end_ptr": i + 1}
         for i in range(k)],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    for st in stores:
        await drive_single_store_setup(
            d, slot=st["slot"], rob=0, vaddr=st["vaddr"],
            paddr=st["paddr"], data=st["data"], size=st["size"],
            rob_head=0, extra=BLOCK_ALL,
        )
    for _ in range(10):
        if rng.random() < 0.25:
            load_block = rng.randrange(0x1000, 0x2000)
            load_size = rng.randrange(0, 4)
            nbytes = 1 << load_size
            off = rng.choice(list(range(0, 17 - nbytes, nbytes)))
            load_v = (load_block << 4) | off
            load_p = ((load_block + 0x800) << 4) | off
            exp_mask, exp_data = 0, 0
            matrix_id = "M-FWD-MATCH-NOHIT"
        else:
            st = rng.choice(stores)
            st_mask = store_byte_mask(st["vaddr"], st["size"])
            candidates = []
            for lsize in range(0, 4):
                nbytes = 1 << lsize
                for off in range(0, 17 - nbytes, nbytes):
                    lm = (((1 << nbytes) - 1) << off) & 0xFFFF
                    if lm & st_mask:
                        candidates.append((off, lsize))
            off, load_size = rng.choice(candidates)
            load_v = (st["vaddr"] & ~0xF) | off
            load_p = (st["paddr"] & ~0xF) | off
            exp_mask, exp_data = expected_forward_hit(
                st["vaddr"], st["data"], st["size"], load_v, load_size
            )
            assert exp_mask != 0
            matrix_id = "M-FWD-MATCH-YOUNGEST"
        resp, tail = await forward_query_response(
            d, vaddr=load_v, sq_idx=k, paddr=load_p, size=load_size
        )
        compare_forward_response(
            d, matrix_id, 0, resp, exp_mask, exp_data
        )
        assert tail.value("forward.lane0.s2Resp.valid") == 0
    # Close every accepted UID's completion obligation.
    fires_before = len(d.write_fires())
    final = None
    for _ in range(120):
        s = await d.cycle(dict(READY_BOTH, **rob_head_updates(0)))
        if s.value("status.sqEmpty") == 1 and read_ptr(s, "sqDeqPtr") == k:
            final = s
            break
    assert final is not None
    assert len(d.write_fires()) - fires_before == k
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == k


@pytest.mark.random
@pytest.mark.scenario("S-READY-VEC-HOLE")
@pytest.mark.asyncio
async def test_ready_vec_hole_random(env, request):
    seed = _task_seed(request)
    rng = random.Random(seed)
    d = ScenarioDriver(env)
    await d.reset()
    n = rng.randrange(4, 9)
    stores = []
    for i in range(n):
        st = _rand_non_cross_store(rng)
        st["slot"] = i
        stores.append(st)
    await drive_dispatch(
        d,
        [{"lane": i, "rob_idx": i, "num_ls_elem": 1, "end_ptr": i + 1}
         for i in range(n)],
        extra=dict(BLOCK_ALL, **rob_head_updates(0)),
    )
    hold = dict(BLOCK_ALL, **rob_head_updates(0))
    programmed = set()

    async def program(slot):
        st = stores[slot]
        await drive_single_store_setup(
            d, slot=slot, rob=slot, vaddr=st["vaddr"], paddr=st["paddr"],
            data=st["data"], size=st["size"], rob_head=0, extra=BLOCK_ALL,
        )
        programmed.add(slot)

    async def check_settled():
        settled = None
        for _ in range(2):
            settled = await d.cycle(hold)
        exp_first = n
        for i in range(n):
            if i not in programmed:
                exp_first = i
                break
        bitmap = 0
        for i in programmed:
            bitmap |= 1 << i
        d.compare("M-READY-VEC-HOLE", settled, {
            "status.sqEmpty": (1, 0),
            **ptr_records("sqDeqPtr", 0),
            **ptr_records("toLoadQueue.stAddrReadySqPtr", exp_first),
            **ptr_records("toLoadQueue.stDataReadySqPtr", exp_first),
            **ready_vec_records("stAddrReadyVec", bitmap),
            **ready_vec_records("stDataReadyVec", bitmap),
        })
        deq = read_ptr(settled, "sqDeqPtr")
        addr_rdy = read_ptr(settled, "toLoadQueue.stAddrReadySqPtr")
        data_rdy = read_ptr(settled, "toLoadQueue.stDataReadySqPtr")
        upper = read_ptr(settled, "physicalUpperSqIdx")
        assert deq <= addr_rdy <= upper
        assert deq <= data_rdy <= upper
        return settled

    order = list(range(n))
    rng.shuffle(order)
    split = rng.randrange(1, n)
    for slot in order[:split]:
        await program(slot)
    await check_settled()
    for slot in order[split:]:
        await program(slot)
        await check_settled()
    assert len(programmed) == n
    # Drain all accepted UIDs in ROB-head order.
    fires_before = len(d.write_fires())
    final = None
    for head in range(n):
        for _ in range(12):
            s = await d.cycle(dict(READY_BOTH, **rob_head_updates(head)))
            if s.value("status.sqEmpty") == 1 and read_ptr(s, "sqDeqPtr") == n:
                final = s
                break
        if final is not None:
            break
    assert final is not None
    assert len(d.write_fires()) - fires_before == n
    assert sum(ev["bits"] for ev in d.sqdeq_events()) == n


@pytest.mark.random
@pytest.mark.scenario("S-SPECIAL-WB-BACKPRESSURE")
@pytest.mark.asyncio
async def test_special_wb_random(env, request):
    seed = _task_seed(request)
    rng = random.Random(seed)
    for _ in range(3):
        kind = rng.choice(["mmio", "cbo"])
        d = ScenarioDriver(env)
        await d.reset()
        rob = rng.randrange(0, 16)
        is_hyper = rng.randrange(0, 2)
        offset = rng.choice([0, 4, 8, 12])
        vaddr = (rng.randrange(0, 0x100) << 4) | offset
        paddr = (rng.randrange(0x300, 0x400) << 12) | (vaddr & 0xFFF)
        await drive_dispatch(
            d,
            [{"lane": 0, "rob_idx": rob, "num_ls_elem": 1, "end_ptr": 1}],
            extra=dict(BLOCK_ALL, **rob_head_updates(rob)),
        )
        if kind == "mmio":
            data = rng.getrandbits(64)
            await setup_store_full(
                d, slot=0, rob=rob, vaddr=vaddr, paddr=paddr,
                data=data, size=2, mmio=1, mem_back=1, is_hyper=is_hyper,
                rob_head=rob, extra=BLOCK_ALL,
            )
            exp = uncache_fields(vaddr, paddr, data, 2)
            ctrl_hold = dict(READY_BOTH, **rob_head_updates(rob), **{
                "toUncacheBuffer.req.ready": 0,
                "writeBack.ready": 0,
            })
            req_hold = []
            for _ in range(max(3, rng.randrange(2, 8))):
                s = await d.cycle(ctrl_hold)
                if s.value("toUncacheBuffer.req.valid") == 1:
                    req_hold.append(s)
            assert len(req_hold) >= 1
            req_records = {
                "toUncacheBuffer.req.valid": (1, 1),
                "toRob.mmioBusy": (1, 1),
                "writeBack.valid": (1, 0),
                **uncache_req_records(exp, rob_idx=rob, nc=0, mem_back=1),
            }
            for sample in req_hold:
                d.compare("M-WB-REQ-HOLD", sample, req_records)
            ctrl_req = dict(ctrl_hold, **{"toUncacheBuffer.req.ready": 1})
            for _ in range(8):
                s = await d.cycle(ctrl_req)
                if s.value("toUncacheBuffer.req.valid") == 1:
                    break
            assert len(d.uncache_req_fires()) == 1
            for _ in range(rng.randrange(0, 4)):
                s = await d.cycle(ctrl_req)
                assert s.value("writeBack.valid") == 0
            resp_ok = False
            for _ in range(10):
                s = await d.cycle(dict(ctrl_req, **{"toUncacheBuffer.resp.valid": 1}))
                if s.value("toUncacheBuffer.req.valid") == 0:
                    resp_ok = True
                    break
            assert resp_ok
            wb_hold = []
            for _ in range(max(4, rng.randrange(2, 8))):
                s = await d.cycle(ctrl_req)
                if s.value("writeBack.valid") == 1:
                    wb_hold.append(s)
            assert len(wb_hold) >= 1
            exp_wb = wb_exception_records(
                rob_idx=rob, vaddr=vaddr, is_hyper=is_hyper,
                is_mmio=1, is_ncio=0,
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
                "exceptionInfo.bits.isHyper": (1, is_hyper),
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
            assert len(d.wb_fires()) == 1
            assert d.wb_fires()[0]["rob_value"] == rob
            d.compare("M-WB-ONCE", fire_sample, {
                "writeBack.valid": (1, 1),
                "exceptionInfo.valid": (1, 1),
                "writeBack.bits.robIdx.value": (8, rob),
            })
            d.compare("M-WB-EXC-SYNC", fire_sample, sync_records)
            for _ in range(3):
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
        else:
            fu_op = rng.choice([1, 3, 5])
            await setup_store_full(
                d, slot=0, rob=rob, vaddr=vaddr, paddr=paddr,
                data=0, size=2, fu_op=fu_op, is_hyper=is_hyper,
                rob_head=rob, extra=BLOCK_ALL,
            )
            ctrl = dict(READY_BOTH, **rob_head_updates(rob), **{
                "toDCache.req.ready": 0,
                "writeBack.ready": 0,
                "sbufferCtrl.resp.empty": 0,
            })
            for _ in range(rng.randrange(1, 5)):
                await d.cycle(ctrl)
            ctrl2 = dict(ctrl, **{"sbufferCtrl.resp.empty": 1})
            dc_hold = []
            for _ in range(max(3, rng.randrange(2, 8))):
                s = await d.cycle(ctrl2)
                if s.value("toDCache.req.valid") == 1:
                    dc_hold.append(s)
            assert len(dc_hold) >= 1
            exp_addr = (paddr & ~0xFFF) | (vaddr & 0xFFF)
            dc_records = {
                "toDCache.req.valid": (1, 1),
                "toDCache.req.bits.opcode": (3, (fu_op >> 1) & 3),
                "toDCache.req.bits.address": (64, exp_addr),
                "writeBack.valid": (1, 0),
                "sbufferCtrl.req.flush": (1, 0),
            }
            for sample in dc_hold:
                d.compare("M-WB-REQ-HOLD", sample, dc_records)
            ctrl_fire = dict(ctrl2, **{"toDCache.req.ready": 1})
            for _ in range(8):
                s = await d.cycle(ctrl_fire)
                if s.value("toDCache.req.valid") == 1:
                    break
            assert len(d.dcache_req_fires()) == 1
            resp_done = False
            for _ in range(10):
                s = await d.cycle(dict(ctrl_fire, **{
                    "toDCache.resp.valid": 1,
                    "toDCache.resp.bits.denied": 0,
                    "toDCache.resp.bits.corrupt": 0,
                }))
                if s.value("toDCache.resp.ready") == 1 and s.value("writeBack.valid") == 0:
                    resp_done = True
                    break
            assert resp_done
            wb_hold = []
            for _ in range(max(4, rng.randrange(2, 8))):
                s = await d.cycle(ctrl_fire)
                if s.value("writeBack.valid") == 1:
                    wb_hold.append(s)
            assert len(wb_hold) >= 1
            exp_wb = wb_exception_records(
                rob_idx=rob, vaddr=vaddr, is_hyper=is_hyper,
                is_mmio=0, is_ncio=0,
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
                "exceptionInfo.bits.vaddr": (64, vaddr),
                "exceptionInfo.bits.isHyper": (1, is_hyper),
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
            ctrl_wb = dict(ctrl_fire, **{"writeBack.ready": 1})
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
            assert len(d.wb_fires()) == 1
            assert d.wb_fires()[0]["rob_value"] == rob
            assert d.write_fires() == []
            d.compare("M-WB-ONCE", fire_sample, {
                "writeBack.valid": (1, 1),
                "exceptionInfo.valid": (1, 1),
                "writeBack.bits.robIdx.value": (8, rob),
            })
            d.compare("M-WB-EXC-SYNC", fire_sample, sync_records)
            for _ in range(3):
                tail = await d.cycle(ctrl_wb)
            assert len(d.wb_fires()) == 1
            assert tail.value("writeBack.valid") == 0
            assert tail.value("exceptionInfo.valid") == 0
