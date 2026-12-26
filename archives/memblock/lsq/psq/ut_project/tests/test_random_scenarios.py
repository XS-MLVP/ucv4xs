"""Constrained-random PhysicalStoreQueue scenarios with requested-seed wiring.

Each test is tagged with @pytest.mark.random and derives its stimulus from the
requested RunToffee seed via the root requested_seed fixture.  Expected values
come from the public input history, the declared transaction legal domain and
the independent byte/attribute criteria in transactions.py and the verification
specification; no DUT internal array is read.
"""

from __future__ import annotations

import random

import pytest

from env import (
    DownstreamControl,
    ForwardQueryTxn,
    ForwardStage1Txn,
    SqPtr,
    StoreAddressAttrTxn,
    StoreAddressTxn,
    StoreDataTxn,
)
from transactions import (
    SIZE_TO_BYTES,
    expected_forward_no_match_fields,
)


def _int_out(snapshot, channel: str, field: str) -> int:
    value = snapshot.output(channel, field)
    assert value.is_known, (
        f"sampled output {channel}.{field} is unknown: "
        f"value={value.value} x_mask={value.x_mask}"
    )
    return int(value.value)


def _int_in(snapshot, channel: str, field: str) -> int:
    value = snapshot.input(channel, field)
    assert value.is_known, (
        f"sampled input {channel}.{field} is unknown: "
        f"value={value.value} x_mask={value.x_mask}"
    )
    return int(value.value)


def _ptr(linear: int) -> SqPtr:
    linear &= 0xFF
    return SqPtr((linear >> 7) & 1, (linear >> 6) & 1, linear & 0x3F)


def _ptr_linear(first: int, second: int, value: int) -> int:
    return ((first & 1) << 7) | ((second & 1) << 6) | (value & 0x3F)


def _read_ready_ptr(snapshot, prefix: str) -> int:
    return _ptr_linear(
        _int_out(snapshot, "load_queue", f"{prefix}_first_flag"),
        _int_out(snapshot, "load_queue", f"{prefix}_second_flag"),
        _int_out(snapshot, "load_queue", f"{prefix}_value"),
    )


def _read_sqdeq_ptr(snapshot) -> int:
    return _ptr_linear(
        _int_out(snapshot, "sq_deq", "ptr_first_flag"),
        _int_out(snapshot, "sq_deq", "ptr_second_flag"),
        _int_out(snapshot, "sq_deq", "ptr_value"),
    )


async def _reset_env(env, *, cycles: int = 2):
    env.drive("reset", {"reset": 1})
    await env.wait_cycles(cycles)
    env.drive("reset", {"reset": 0})
    return await env.wait_cycles(1)


async def _wait_until(env, predicate, *, max_cycles: int, label: str):
    last = env.last_snapshot
    for _ in range(max_cycles):
        snapshot = await env.wait_cycles(1)
        last = snapshot
        if predicate(snapshot):
            return snapshot
    raise AssertionError(f"{label} was not observed within {max_cycles} cycles")


def _complete_receipts(env, batches, reason: str) -> None:
    for batch in batches:
        items = getattr(batch, "receipts", None)
        if items is None:
            items = (batch,)
        for item in items:
            if item.accepted:
                env.complete_transaction(item.ticket, reason=reason)


def _vsq(
    pre_ptr: int,
    *,
    pre_valid: int = 0,
    retired_ptr: int | None = None,
    enq_ptr: int | None = None,
    head_flag: int = 0,
    head_value: int = 0,
    head_former: int = 0,
):
    return _vsq_state(
        pre_ptr,
        pre_valid=pre_valid,
        retired_ptr=retired_ptr,
        enq_ptr=enq_ptr,
        head_flag=head_flag,
        head_value=head_value,
        head_former=head_former,
    )


def _vsq_state(
    pre_ptr: int,
    *,
    pre_valid: int = 0,
    retired_ptr: int | None = None,
    enq_ptr: int | None = None,
    head_flag: int = 0,
    head_value: int = 0,
    head_former: int = 0,
):
    from env import VsqPointerState

    return VsqPointerState(
        redirect_ptr=_ptr(0),
        redirect_valid=0,
        pre_commit_ptr=_ptr(pre_ptr),
        pre_commit_valid=pre_valid,
        retired_ptr=_ptr(pre_ptr if retired_ptr is None else retired_ptr),
        physical_queue_enq_ptr=_ptr(pre_ptr if enq_ptr is None else enq_ptr),
        head_rob_idx_flag=head_flag,
        head_rob_idx_value=head_value,
        head_rob_idx_is_former=head_former,
    )


def _no_permission_vsq(enq_value: int = 0):
    return _vsq_state(enq_value, pre_valid=0, retired_ptr=0, enq_ptr=enq_value)


def _sta(
    lane: int,
    slot: int,
    *,
    vaddr: int,
    paddr: int,
    size: int,
    fu_op_type: int = 0,
    tlb_miss: int = 0,
    is_hyper: int = 0,
    is_unalign: int = 0,
    cross16_byte: int = 0,
    is_last_request: int = 1,
) -> StoreAddressTxn:
    return StoreAddressTxn(
        lane=lane,
        sq_idx=slot,
        fu_op_type=fu_op_type,
        tlb_miss=tlb_miss,
        vaddr=vaddr,
        paddr=paddr,
        size=size,
        is_hyper=is_hyper,
        is_unalign=is_unalign,
        cross16_byte=cross16_byte,
        is_last_request=is_last_request,
    )


def _attr(
    lane: int,
    *,
    nc: int = 0,
    mmio: int = 0,
    mem_back_type_mm: int = 1,
    has_exception: int = 0,
    is_last_request: int = 1,
) -> StoreAddressAttrTxn:
    return StoreAddressAttrTxn(
        lane=lane,
        nc=nc,
        mmio=mmio,
        mem_back_type_mm=mem_back_type_mm,
        has_exception=has_exception,
        is_last_request=is_last_request,
    )


def _std(lane: int, slot: int, data: int, fu_op_type: int = 0) -> StoreDataTxn:
    return StoreDataTxn(lane=lane, sq_idx=slot, fu_op_type=fu_op_type, data=data)


async def _offer_store(
    env,
    lane: int,
    slot: int,
    vaddr: int,
    paddr: int,
    size: int,
    data: int,
    *,
    fu_op_type: int = 0,
    attr_nc: int = 0,
    attr_mmio: int = 0,
    attr_mem_back: int = 1,
    has_exception: int = 0,
    tlb_miss: int = 0,
    is_unalign: int = 0,
    cross16: int = 0,
    is_last: int = 1,
    attr_last: int = 1,
    send_attr: bool = True,
):
    address = _sta(
        lane,
        slot,
        vaddr=vaddr,
        paddr=paddr,
        size=size,
        fu_op_type=fu_op_type,
        tlb_miss=tlb_miss,
        is_unalign=is_unalign,
        cross16_byte=cross16,
        is_last_request=is_last,
    )
    receipts = []
    addr_receipt = await env.offer_store_addr(address)
    assert addr_receipt.accepted
    receipts.append(addr_receipt)
    if send_attr and tlb_miss == 0:
        attr_receipt = await env.offer_store_addr_attr(
            _attr(
                lane,
                nc=attr_nc,
                mmio=attr_mmio,
                mem_back_type_mm=attr_mem_back,
                has_exception=has_exception,
                is_last_request=attr_last,
            )
        )
        assert attr_receipt.accepted
        receipts.append(attr_receipt)
    data_receipt = await env.offer_store_data(
        _std(lane, slot, data, fu_op_type=fu_op_type)
    )
    assert data_receipt.accepted
    receipts.append(data_receipt)
    return address, receipts


def _rot_left(value: int, shift_bits: int, width_bits: int) -> int:
    shift_bits %= width_bits
    if shift_bits == 0:
        return value
    mask = (1 << width_bits) - 1
    return ((value << shift_bits) | (value >> (width_bits - shift_bits))) & mask


def _expected_sbuffer_fields(vaddr: int, paddr: int, size: int, data: int) -> dict:
    nbytes = SIZE_TO_BYTES[size]
    offset = vaddr & 0xF
    raw_mask = (1 << nbytes) - 1
    return {
        "data": _rot_left(data, 8 * offset, 128),
        "mask": _rot_left(raw_mask, offset, 16),
        "addr": (paddr & ~0xFFF) | (vaddr & 0xFF0),
        "vaddr": vaddr & ~0xF,
        "wline": 0,
    }


def _expected_uncache_fields(
    vaddr: int, paddr: int, size: int, data: int, *, nc: int, mem_back: int = 1
) -> dict:
    sb = _expected_sbuffer_fields(vaddr, paddr, size, data)
    d_rot = sb["data"]
    m_rot = sb["mask"]
    if (vaddr >> 3) & 1:
        req_data = (d_rot >> 64) & ((1 << 64) - 1)
        req_mask = (m_rot >> 8) & 0xFF
    else:
        req_data = d_rot & ((1 << 64) - 1)
        req_mask = m_rot & 0xFF
    return {
        "req_addr": (paddr & ~0xFFF) | (vaddr & 0xFFF),
        "req_vaddr": vaddr,
        "req_data": req_data,
        "req_mask": req_mask,
        "req_nc": 1 if nc else 0,
        "req_memBackTypeMM": 1 if mem_back else 0,
    }


@pytest.mark.random
@pytest.mark.scenario("PSQ-WRITE-STA-LANE")
@pytest.mark.scenario("PSQ-WRITE-STD-LANE")
@pytest.mark.scenario("PSQ-STAGE-S2-PAIR")
@pytest.mark.scenario("PSQ-READY-VEC")
async def test_random_write_ready_vectors_and_drain(env, requested_seed):
    """Seeded random slot/lane/order/size/data writes, hole prefix and drain oracle."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(64))
    rng = random.Random(int(requested_seed) ^ 0xA11CE)
    n = 8
    order = list(range(1, n))
    rng.shuffle(order)
    order.append(0)  # keep slot 0 as a ready hole until the final write

    info = {}
    receipts = []

    async def write_slot(slot: int) -> None:
        size = rng.randrange(5)
        nbytes = SIZE_TO_BYTES[size]
        offset = rng.randrange(0, 17 - nbytes)
        line = 0x100000 + slot * 0x100
        vaddr = line + offset
        paddr = vaddr + 0x80000
        data = rng.getrandbits(128)
        lane = rng.randrange(2)
        info[slot] = (vaddr, paddr, size, data)
        mode = rng.randrange(3)
        if mode == 0:
            ar = await env.offer_store_addr(
                _sta(lane, slot, vaddr=vaddr, paddr=paddr, size=size)
            )
            assert ar.accepted
            atr = await env.offer_store_addr_attr(_attr(lane))
            assert atr.accepted
            dr = await env.offer_store_data(_std(lane, slot, data))
            assert dr.accepted
            receipts.extend((ar, atr, dr))
        elif mode == 1:
            dr = await env.offer_store_data(_std(lane, slot, data))
            assert dr.accepted
            ar = await env.offer_store_addr(
                _sta(lane, slot, vaddr=vaddr, paddr=paddr, size=size)
            )
            assert ar.accepted
            atr = await env.offer_store_addr_attr(_attr(lane))
            assert atr.accepted
            receipts.extend((dr, ar, atr))
        else:
            batch = await env.offer_store_same_cycle(
                _sta(lane, slot, vaddr=vaddr, paddr=paddr, size=size),
                _std(lane, slot, data),
            )
            assert batch.accepted
            atr = await env.offer_store_addr_attr(_attr(lane))
            assert atr.accepted
            receipts.extend((batch, atr))

    for slot in order[:-1]:
        await write_slot(slot)
    hole_snapshot = await _wait_until(
        env,
        lambda s: all(
            _int_out(s, "load_queue", f"stAddrReadyVec_{slot}") == 1
            and _int_out(s, "load_queue", f"stDataReadyVec_{slot}") == 1
            for slot in range(1, n)
        ),
        max_cycles=20,
        label="random hole writes ready",
    )
    assert _read_ready_ptr(hole_snapshot, "stAddrReadySqPtr") == 0
    assert _read_ready_ptr(hole_snapshot, "stDataReadySqPtr") == 0
    assert _int_out(hole_snapshot, "load_queue", "stAddrReadyVec_0") == 0
    assert _int_out(hole_snapshot, "load_queue", "stDataReadyVec_0") == 0
    await write_slot(order[-1])
    await _wait_until(
        env,
        lambda s: all(
            _int_out(s, "load_queue", f"stAddrReadyVec_{slot}") == 1
            and _int_out(s, "load_queue", f"stDataReadyVec_{slot}") == 1
            for slot in range(n)
        ),
        max_cycles=20,
        label="random writes ready vectors",
    )
    _complete_receipts(env, receipts, "random store inputs sampled and ready observed")

    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == n
        and _read_ready_ptr(s, "stDataReadySqPtr") == n,
        max_cycles=20,
        label="random writes ready prefix",
    )
    assert _int_out(env.last_snapshot, "load_queue", "stAddrReadyVec_0") == 1

    env.set_vsq_pointers(_vsq(n, pre_valid=1))
    observed = []
    total_bits = 0
    for _ in range(160):
        snap = await env.wait_cycles(1)
        for lane in (0, 1):
            channel = f"sbuffer_req_{lane}"
            if (
                _int_out(snap, channel, "valid") == 1
                and _int_in(snap, channel, "ready") == 1
            ):
                observed.append(
                    {
                        name: _int_out(snap, channel, name)
                        for name in ("data", "mask", "addr", "vaddr", "wline")
                    }
                )
        if _int_out(snap, "sq_deq", "valid") == 1:
            total_bits += _int_out(snap, "sq_deq", "bits")
        if _read_sqdeq_ptr(snap) == n and _int_out(snap, "queue_status", "empty") == 1:
            break
    else:
        raise AssertionError("random write drain did not finish")
    expected = [
        _expected_sbuffer_fields(*info[slot]) for slot in range(n)
    ]
    env.checker.compare_values(
        "random_write.sbuffer_payloads",
        expected,
        observed,
    )
    assert total_bits == n
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("PSQ-BYTE-SIZE-OFFSET")
@pytest.mark.scenario("PSQ-DEQ-ORDINARY")
@pytest.mark.scenario("PSQ-DEQ-ESB")
@pytest.mark.scenario("PSQ-IFACE-DECOUPLED")
async def test_random_byte_alignment_under_backpressure(env, requested_seed):
    """Seeded random size/offset/data with random Sbuffer ready backpressure."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(64))
    rng = random.Random(int(requested_seed) ^ 0xB17E)
    n = 6
    receipts = []
    expected = []
    for slot in range(n):
        size = rng.randrange(5)
        nbytes = SIZE_TO_BYTES[size]
        offset = rng.randrange(0, 17 - nbytes)
        line = 0x200000 + slot * 0x100
        vaddr = line + offset
        paddr = vaddr + 0x80000
        data = rng.getrandbits(128)
        lane = rng.randrange(2)
        _addr, rs = await _offer_store(env, lane, slot, vaddr, paddr, size, data)
        receipts.extend(rs)
        expected.append(_expected_sbuffer_fields(vaddr, paddr, size, data))
    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == n
        and _read_ready_ptr(s, "stDataReadySqPtr") == n,
        max_cycles=20,
        label="random byte stores ready",
    )
    _complete_receipts(env, receipts, "random byte stores ready observed")
    env.set_vsq_pointers(_vsq(n, pre_valid=1))

    patterns = [(0, 0), (1, 0), (1, 1)]
    env.configure_downstream(
        DownstreamControl.accepting(sbuffer_ready_0=0, sbuffer_ready_1=0)
    )
    observed = []
    total_bits = 0
    for step in range(160):
        if step > 0:
            p0, p1 = rng.choice(patterns)
            env.configure_downstream(
                DownstreamControl.accepting(sbuffer_ready_0=p0, sbuffer_ready_1=p1)
            )
        snap = await env.wait_cycles(1)
        if _int_out(snap, "sbuffer_req_1", "valid") == 1:
            assert _int_out(snap, "sbuffer_req_0", "valid") == 1, (
                "port1 valid must not precede port0 valid"
            )
        for lane in (0, 1):
            channel = f"sbuffer_req_{lane}"
            if (
                _int_out(snap, channel, "valid") == 1
                and _int_in(snap, channel, "ready") == 1
            ):
                observed.append(
                    {
                        name: _int_out(snap, channel, name)
                        for name in ("data", "mask", "addr", "vaddr", "wline")
                    }
                )
        if _int_out(snap, "sq_deq", "valid") == 1:
            total_bits += _int_out(snap, "sq_deq", "bits")
        if _read_sqdeq_ptr(snap) == n and _int_out(snap, "queue_status", "empty") == 1:
            break
    else:
        raise AssertionError("random byte backpressure drain did not finish")
    env.checker.compare_values(
        "random_byte.sbuffer_payloads",
        expected,
        observed,
    )
    assert total_bits == n
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("PSQ-FORWARD-PIPE")
async def test_random_forward_lane_kill_timing(env, requested_seed):
    """Seeded random 3-lane forward queries, kill and fixed two-cycle response."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(1))
    rng = random.Random(int(requested_seed) ^ 0xF0F0)
    for round_index in range(16):
        lane = rng.randrange(3)
        slot = rng.randrange(1, 32)
        vaddr = (0x400000 + rng.randrange(0, 0x1000)) & ((1 << 50) - 1)
        size = rng.randrange(5)
        kill = rng.randrange(2)
        query = ForwardQueryTxn(
            lane=lane,
            vaddr=vaddr,
            sq_idx=SqPtr(0, 0, slot),
            size=size,
            load_wait_bit=0,
            load_wait_strict=0,
            wait_sq_idx=SqPtr(0, 0, slot),
        )
        stage1 = ForwardStage1Txn(
            lane=lane,
            paddr=0x80000 + (vaddr & 0xFFF),
            kill=kill,
        )
        qr = await env.offer_forward_query(query)
        assert qr.accepted
        sr = await env.offer_forward_stage1(stage1)
        assert sr.accepted
        snap = await env.wait_cycles(1)
        channel = f"forward_{lane}"
        if kill:
            assert _int_out(snap, channel, "s2Resp_valid") == 0
        else:
            expected = expected_forward_no_match_fields()
            actual = {
                field: _int_out(snap, channel, field) for field in expected
            }
            env.checker.compare_values(
                f"random_forward.round{round_index}.lane{lane}", expected, actual
            )
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


async def _run_random_mixed(env, *, requested_seed: int, include_zero: bool, label: str):
    await _reset_env(env)
    rng = random.Random(int(requested_seed) ^ (0x5EED if include_zero else 0xC011))
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(12))
    head_flag, head_value, head_former = 1, 0x77, 0
    kinds = [
        "ordinary",
        "nc",
        "mmio",
        "cbo_clean",
        "ordinary",
        "nc",
        "mmio",
        "cbo_inval",
        "ordinary",
        "nc",
        "cbo_zero" if include_zero else "cbo_inval",
        "mmio",
    ]
    rng.shuffle(kinds)
    patterns = [
        (0, 3),
        (4, 3),
        (8, 3),
        (12, 2),
        (0, 1),
        (4, 2),
        (8, 1),
        (0, 2),
        (12, 0),
        (8, 0),
        (4, 1),
        (0, 0),
    ]
    retry_slot = next(
        i for i, kind in enumerate(kinds) if kind in ("ordinary", "nc", "mmio")
    )
    receipts = []
    expected_sbuffer = []
    expected_uncache = []
    expected_dcache = []
    expected_writeback = []
    for slot, kind in enumerate(kinds):
        offset, size = patterns[slot % len(patterns)]
        line_base = 0x10000 + slot * 0x40
        vaddr = line_base + offset
        paddr = vaddr + 0x80000
        data = rng.getrandbits(128)
        fu_op_type = 0
        attr_nc = 0
        attr_mmio = 0
        if kind == "nc":
            attr_nc = 1
        elif kind == "mmio":
            attr_mmio = 1
        elif kind == "cbo_clean":
            fu_op_type = 3
        elif kind == "cbo_inval":
            fu_op_type = 5
        elif kind == "cbo_zero":
            fu_op_type = 7
        if slot == retry_slot:
            miss_addr = _sta(
                0,
                slot,
                vaddr=vaddr,
                paddr=paddr,
                size=size,
                fu_op_type=fu_op_type,
                tlb_miss=1,
            )
            miss_receipt = await env.offer_store_addr(miss_addr)
            assert miss_receipt.accepted
            receipts.append(miss_receipt)
        _addr, rs = await _offer_store(
            env,
            0,
            slot,
            vaddr,
            paddr,
            size,
            data,
            fu_op_type=fu_op_type,
            attr_nc=attr_nc,
            attr_mmio=attr_mmio,
        )
        receipts.extend(rs)
        if kind == "ordinary":
            expected_sbuffer.append(_expected_sbuffer_fields(vaddr, paddr, size, data))
        elif kind == "nc":
            item = _expected_uncache_fields(vaddr, paddr, size, data, nc=1)
            item["req_id"] = slot
            expected_uncache.append(item)
        elif kind == "mmio":
            item = _expected_uncache_fields(vaddr, paddr, size, data, nc=0)
            item["req_id"] = slot
            expected_uncache.append(item)
            expected_writeback.append(
                {
                    "debugInfo_isMMIO": 1,
                    "debugInfo_isNCIO": 0,
                    "robIdx_flag": head_flag,
                    "robIdx_value": head_value,
                    "robIdx_isFormer": head_former,
                    "exceptionVec_19": 0,
                    "exceptionVec_7": 0,
                }
            )
        elif kind in ("cbo_clean", "cbo_inval"):
            opcode = 1 if kind == "cbo_clean" else 2
            expected_dcache.append(
                {
                    "opcode": opcode,
                    "address": (paddr & ~0xFFF) | (vaddr & 0xFFF),
                }
            )
            expected_writeback.append(
                {
                    "debugInfo_isMMIO": 0,
                    "debugInfo_isNCIO": 0,
                    "robIdx_flag": head_flag,
                    "robIdx_value": head_value,
                    "robIdx_isFormer": head_former,
                    "exceptionVec_19": 0,
                    "exceptionVec_7": 0,
                }
            )
        elif kind == "cbo_zero":
            zero_payload = _expected_sbuffer_fields(vaddr, paddr, size, 0)
            zero_payload["wline"] = 1
            expected_sbuffer.append(zero_payload)
            expected_writeback.append(
                {
                    "debugInfo_isMMIO": 0,
                    "debugInfo_isNCIO": 0,
                    "robIdx_flag": head_flag,
                    "robIdx_value": head_value,
                    "robIdx_isFormer": head_former,
                    "exceptionVec_19": 0,
                    "exceptionVec_7": 0,
                }
            )
    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 12
        and _read_ready_ptr(s, "stDataReadySqPtr") == 12,
        max_cycles=80,
        label=f"{label} ready prefix",
    )
    _complete_receipts(env, receipts, f"{label} accepted store ready observed")
    env.set_vsq_pointers(
        _vsq_state(
            12,
            pre_valid=1,
            head_flag=head_flag,
            head_value=head_value,
            head_former=head_former,
        )
    )
    observed_sbuffer = []
    observed_uncache = []
    observed_dcache = []
    observed_writeback = []
    total_bits = 0
    for index in range(400):
        if index < 10:
            env.configure_downstream(
                DownstreamControl.accepting(
                    sbuffer_ready_0=0 if index % 3 == 0 else 1,
                    sbuffer_ready_1=1,
                    writeback_ready=0 if index % 2 == 1 else 1,
                    dcache_resp_valid=1,
                    uncache_id_resp_valid=1,
                    uncache_id_resp_is2lq=0,
                    uncache_resp_valid=1,
                )
            )
        elif index == 10:
            env.configure_downstream(
                DownstreamControl.accepting(
                    dcache_resp_valid=1,
                    uncache_id_resp_valid=1,
                    uncache_id_resp_is2lq=0,
                    uncache_resp_valid=1,
                )
            )
        snap = await env.wait_cycles(1)
        for lane in (0, 1):
            channel = f"sbuffer_req_{lane}"
            if (
                _int_out(snap, channel, "valid") == 1
                and _int_in(snap, channel, "ready") == 1
            ):
                observed_sbuffer.append(
                    {
                        name: _int_out(snap, channel, name)
                        for name in ("data", "mask", "addr", "vaddr", "wline")
                    }
                )
        if (
            _int_out(snap, "uncache", "req_valid") == 1
            and _int_in(snap, "uncache", "req_ready") == 1
        ):
            observed_uncache.append(
                {
                    "req_addr": _int_out(snap, "uncache", "req_addr"),
                    "req_vaddr": _int_out(snap, "uncache", "req_vaddr"),
                    "req_data": _int_out(snap, "uncache", "req_data"),
                    "req_mask": _int_out(snap, "uncache", "req_mask"),
                    "req_nc": _int_out(snap, "uncache", "req_nc"),
                    "req_memBackTypeMM": _int_out(snap, "uncache", "req_memBackTypeMM"),
                    "req_id": _int_out(snap, "uncache", "req_id"),
                }
            )
        if (
            _int_out(snap, "dcache", "req_valid") == 1
            and _int_in(snap, "dcache", "req_ready") == 1
        ):
            observed_dcache.append(
                {
                    "opcode": _int_out(snap, "dcache", "req_opcode"),
                    "address": _int_out(snap, "dcache", "req_address"),
                }
            )
        if (
            _int_out(snap, "writeback", "valid") == 1
            and _int_in(snap, "writeback", "ready") == 1
        ):
            observed_writeback.append(
                {
                    name: _int_out(snap, "writeback", name)
                    for name in (
                        "debugInfo_isMMIO",
                        "debugInfo_isNCIO",
                        "robIdx_flag",
                        "robIdx_value",
                        "robIdx_isFormer",
                        "exceptionVec_19",
                        "exceptionVec_7",
                    )
                }
            )
        if _int_out(snap, "sq_deq", "valid") == 1:
            total_bits += _int_out(snap, "sq_deq", "bits")
        if _read_sqdeq_ptr(snap) == 12 and _int_out(snap, "queue_status", "empty") == 1:
            break
    else:
        raise AssertionError(f"{label}: mixed traffic did not drain")
    def _sorted(items):
        return sorted(items, key=lambda item: sorted(item.items()))
    env.checker.compare_values(
        f"{label}.sbuffer_payloads",
        _sorted(expected_sbuffer),
        _sorted(observed_sbuffer),
    )
    env.checker.compare_values(
        f"{label}.uncache_requests",
        _sorted(expected_uncache),
        _sorted(observed_uncache),
    )
    env.checker.compare_values(
        f"{label}.dcache_requests",
        _sorted(expected_dcache),
        _sorted(observed_dcache),
    )
    env.checker.compare_values(
        f"{label}.writeback_payloads",
        _sorted(expected_writeback),
        _sorted(observed_writeback),
    )
    assert total_bits == 12
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.random
@pytest.mark.scenario("PSQ-CONCURRENT-SEEDED")
@pytest.mark.scenario("PSQ-STAGE-MEMTYPE")
@pytest.mark.scenario("PSQ-SPECIAL-NC-IO")
@pytest.mark.scenario("PSQ-SPECIAL-CBO")
@pytest.mark.scenario("PSQ-DEQ-ORDINARY")
@pytest.mark.scenario("PSQ-DEQ-ESB")
async def test_random_mixed_seeded_traffic(env, requested_seed):
    """Seeded mixed ordinary/NC/MMIO/CBO/zero traffic with UID conservation."""
    await _run_random_mixed(
        env, requested_seed=int(requested_seed), include_zero=True, label="random_mixed_seeded"
    )


@pytest.mark.random
@pytest.mark.scenario("PSQ-CONCURRENT-CONTROLLED")
@pytest.mark.scenario("PSQ-IFACE-DECOUPLED")
async def test_random_mixed_controlled_traffic(env, requested_seed):
    """Seeded controlled mixed traffic without zero items (necessary-condition)."""
    await _run_random_mixed(
        env,
        requested_seed=int(requested_seed),
        include_zero=False,
        label="random_mixed_controlled",
    )
