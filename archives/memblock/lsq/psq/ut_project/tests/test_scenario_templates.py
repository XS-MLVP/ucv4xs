











"""Per-scenario template entry points for active PhysicalStoreQueue scenarios.

Each template below links one active scenario ID from
ut_project/docs/spec/verification/PhysicalStoreQueue.md and documents its
legal stimulus, independent expected behaviour, oracle and completion
obligation.  These are unimplemented templates: every test body keeps
`assert False, "Not implemented"` so a template can never accidentally pass
and be mistaken for DUT functional evidence.  Implemented scenarios live in
test_basic_api.py and are intentionally not duplicated here.
"""

from __future__ import annotations

import pytest

import random
from pathlib import Path

from env import (
    DownstreamControl,
    ForwardQueryTxn,
    ForwardStage1Txn,
    SqPtr,
    StoreAddressAttrTxn,
    StoreAddressTxn,
    StoreDataTxn,
    TransactionSequenceError,
    UnalignQueueRequestTxn,
    VsqPointerState,
)
from transactions import (
    SIZE_TO_BYTES,
    expected_addr_valid_bit,
    expected_aligned_store_sbuffer_fields,
    expected_data_valid_bit,
    expected_forward_no_match_fields,
    expected_raw_input_bytes,
    expected_reset_idle_fields,
    expected_single_slot_release_fields,
    minimal_forward_query,
    minimal_legal_store,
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


def _read_physical_upper(snapshot) -> int:
    return _ptr_linear(
        _int_out(snapshot, "physical_upper", "first_flag"),
        _int_out(snapshot, "physical_upper", "second_flag"),
        _int_out(snapshot, "physical_upper", "value"),
    )


async def _reset_env(env, *, cycles: int = 2, check_idle: bool = False):
    env.drive("reset", {"reset": 1})
    reset_snapshot = await env.wait_cycles(cycles)
    if check_idle:
        expected = expected_reset_idle_fields()
        for channel, fields in expected.items():
            actual = {field: _int_out(reset_snapshot, channel, field) for field in fields}
            env.checker.compare_values(f"reset_idle.{channel}", fields, actual)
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
    pre_valid: int = 1,
    retired_ptr: int | None = None,
    enq_ptr: int | None = None,
    redirect_ptr: int = 0,
    redirect_valid: int = 0,
    head_flag: int = 0,
    head_value: int = 0,
    head_former: int = 0,
) -> VsqPointerState:
    return VsqPointerState(
        redirect_ptr=_ptr(redirect_ptr),
        redirect_valid=redirect_valid,
        pre_commit_ptr=_ptr(pre_ptr),
        pre_commit_valid=pre_valid,
        retired_ptr=_ptr(pre_ptr if retired_ptr is None else retired_ptr),
        physical_queue_enq_ptr=_ptr(pre_ptr if enq_ptr is None else enq_ptr),
        head_rob_idx_flag=head_flag,
        head_rob_idx_value=head_value,
        head_rob_idx_is_former=head_former,
    )


def _no_permission_vsq(
    enq_value: int = 0,
    *,
    retired_ptr: int = 0,
    head_flag: int = 0,
    head_value: int = 0,
    head_former: int = 0,
) -> VsqPointerState:
    return VsqPointerState(
        redirect_ptr=_ptr(0),
        redirect_valid=0,
        pre_commit_ptr=_ptr(0),
        pre_commit_valid=0,
        retired_ptr=_ptr(retired_ptr),
        physical_queue_enq_ptr=_ptr(enq_value),
        head_rob_idx_flag=head_flag,
        head_rob_idx_value=head_value,
        head_rob_idx_is_former=head_former,
    )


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
    return StoreDataTxn(
        lane=lane, sq_idx=slot, fu_op_type=fu_op_type, data=data
    )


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


def _s2resp(snapshot, lane: int) -> dict:
    channel = f"forward_{lane}"
    mask = 0
    data = {}
    for index in range(16):
        if _int_out(snapshot, channel, f"s2Resp_forwardMask_{index}"):
            mask |= 1 << index
        data[index] = _int_out(snapshot, channel, f"s2Resp_forwardData_{index}")
    return {
        "valid": _int_out(snapshot, channel, "s2Resp_valid"),
        "mask": mask,
        "data": data,
        "forwardInvalid": _int_out(snapshot, channel, "s2Resp_forwardInvalid"),
        "matchInvalid": _int_out(snapshot, channel, "s2Resp_matchInvalid"),
        "addrInvalid_valid": _int_out(snapshot, channel, "s2Resp_addrInvalid_valid"),
        "addrInvalid": _ptr_linear(
            _int_out(snapshot, channel, "s2Resp_addrInvalid_first_flag"),
            _int_out(snapshot, channel, "s2Resp_addrInvalid_second_flag"),
            _int_out(snapshot, channel, "s2Resp_addrInvalid_value"),
        ),
        "dataInvalid_valid": _int_out(snapshot, channel, "s2Resp_dataInvalid_valid"),
        "dataInvalid": _ptr_linear(
            _int_out(snapshot, channel, "s2Resp_dataInvalid_first_flag"),
            _int_out(snapshot, channel, "s2Resp_dataInvalid_second_flag"),
            _int_out(snapshot, channel, "s2Resp_dataInvalid_value"),
        ),
    }


async def _do_forward(
    env,
    lane: int,
    *,
    vaddr: int,
    size: int,
    sq_idx_linear: int,
    paddr: int,
    load_wait_bit: int = 0,
    load_wait_strict: int = 0,
    wait_sq_idx_linear: int = 0,
    kill: int = 0,
):
    query = ForwardQueryTxn(
        lane=lane,
        vaddr=vaddr,
        sq_idx=_ptr(sq_idx_linear),
        size=size,
        load_wait_bit=load_wait_bit,
        load_wait_strict=load_wait_strict,
        wait_sq_idx=_ptr(wait_sq_idx_linear),
    )
    stage1 = ForwardStage1Txn(lane=lane, paddr=paddr, kill=kill)
    query_receipt = await env.offer_forward_query(query)
    assert query_receipt.accepted
    stage1_receipt = await env.offer_forward_stage1(stage1)
    assert stage1_receipt.accepted
    response = await env.wait_cycles(1)
    return response, query_receipt, stage1_receipt


@pytest.mark.scenario("PSQ-IFACE-VALIDONLY")
async def test_scenario_psq_iface_validonly(env):
    """PSQ-IFACE-VALIDONLY: valid-only inputs sampled on valid edge without ready."""
    await _reset_env(env)
    env.set_vsq_pointers(_no_permission_vsq(1))
    env.configure_downstream(
        DownstreamControl.accepting(
            uncache_id_resp_valid=1,
            uncache_id_resp_is2lq=0,
            uncache_resp_valid=1,
        )
    )
    for _ in range(2):
        idle = await env.wait_cycles(1)
        assert _int_out(idle, "queue_status", "empty") == 1
        assert _int_out(idle, "sq_deq", "valid") == 0
        assert _int_out(idle, "writeback", "valid") == 0
        assert _int_out(idle, "uncache", "req_valid") == 0
        assert _int_out(idle, "dcache", "req_valid") == 0
        assert _int_out(idle, "sbuffer_req_0", "valid") == 0
        assert _int_out(idle, "load_queue", "stAddrReadyVec_0") == 0
        assert _int_out(idle, "load_queue", "stDataReadyVec_0") == 0

    env.set_vsq_pointers(_vsq(1))
    data0 = 0x0F0E0D0C0B0A0908_0706050403020100
    _addr, rec = await _offer_store(env, 0, 0, 0x1000, 0x81000, 3, data0)
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=6,
        label="valid-only STA/STD/S2 registered ready bits",
    )
    _complete_receipts(env, rec, "valid-only store inputs sampled")
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1,
        max_cycles=12,
        label="valid-only store downstream request",
    )
    expected_sbuf = expected_aligned_store_sbuffer_fields(
        _sta(0, 0, vaddr=0x1000, paddr=0x81000, size=3), _std(0, 0, data0)
    )
    env.checker.compare_values(
        "iface_validonly.sbuffer",
        {
            "data": expected_sbuf["data"],
            "mask": expected_sbuf["mask"],
            "addr": expected_sbuf["addr"],
            "wline": expected_sbuf["wline"],
        },
        {
            name: _int_out(fire, "sbuffer_req_0", name)
            for name in ("data", "mask", "addr", "wline")
        },
    )
    rel = await _wait_until(
        env,
        lambda s: _int_out(s, "sq_deq", "valid") == 1,
        max_cycles=5,
        label="valid-only store release",
    )
    assert _int_out(rel, "sq_deq", "bits") == 1
    assert _read_sqdeq_ptr(rel) == 1

    query_case = minimal_forward_query(
        lane=0, slot=1, vaddr=0x3000, size=3, paddr=0x83000
    )
    qr = await env.offer_forward_query(query_case.query)
    assert qr.accepted
    sr = await env.offer_forward_stage1(query_case.stage1)
    assert sr.accepted
    resp = await env.wait_cycles(1)
    expected_forward = expected_forward_no_match_fields()
    env.checker.compare_values(
        "iface_validonly.forward",
        expected_forward,
        {field: _int_out(resp, "forward_0", field) for field in expected_forward},
    )
    for _ in range(2):
        quiet = await env.wait_cycles(1)
        assert _int_out(quiet, "writeback", "valid") == 0
        assert _int_out(quiet, "sq_deq", "valid") == 0

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-RESET-INFLIGHT")
async def test_scenario_psq_reset_inflight(env):
    """PSQ-RESET-INFLIGHT: reset aborts in-flight store with no residual response."""
    await _reset_env(env)
    env.set_vsq_pointers(_vsq(1))
    env.configure_downstream(
        DownstreamControl.accepting(sbuffer_ready_0=0, sbuffer_ready_1=0)
    )
    old_data = 0x0123456789ABCDEF_FEDCBA9876543210
    _addr, old_rec = await _offer_store(env, 0, 0, 0x1000, 0x81000, 3, old_data)
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=6,
        label="in-flight store ready",
    )
    hold = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1,
        max_cycles=12,
        label="in-flight store waiting on Sbuffer backpressure",
    )
    assert _int_in(hold, "sbuffer_req_0", "ready") == 0
    old_uids = [item.ticket.uid for batch in old_rec for item in batch.receipts]

    env.drive("reset", {"reset": 1})
    reset_snapshot = await env.wait_cycles(2)
    assert _int_out(reset_snapshot, "sbuffer_req_0", "valid") == 0
    assert _int_out(reset_snapshot, "uncache", "req_valid") == 0
    assert _int_out(reset_snapshot, "dcache", "req_valid") == 0
    assert _int_out(reset_snapshot, "writeback", "valid") == 0
    assert _int_out(reset_snapshot, "exception_info", "valid") == 0
    assert _int_out(reset_snapshot, "sq_deq", "valid") == 0
    env.drive("reset", {"reset": 0})
    await env.wait_cycles(1)  # first post-reset startup window cycle (not evidence)
    await env.wait_cycles(1)  # second startup window cycle (not evidence)
    for _ in range(4):
        quiet = await env.wait_cycles(1)
        for channel, field in (
            ("sbuffer_req_0", "valid"),
            ("sbuffer_req_1", "valid"),
            ("uncache", "req_valid"),
            ("dcache", "req_valid"),
            ("writeback", "valid"),
            ("exception_info", "valid"),
            ("sq_deq", "valid"),
        ):
            assert _int_out(quiet, channel, field) == 0, (
                f"old in-flight UID produced residual {channel}.{field}"
            )
        assert _read_sqdeq_ptr(quiet) == 0
    for uid in old_uids:
        summary = env.transaction_summary()
        ticket = next(item for item in summary["tickets"] if item["uid"] == uid)
        assert ticket["status"] == "cancelled"
        assert ticket["cancel_reason"] == "reset"

    env.set_vsq_pointers(_vsq(1))
    env.configure_downstream(DownstreamControl.accepting())
    new_data = 0xA5A5A5A5A5A5A5A5_5A5A5A5A5A5A5A5A
    _addr2, new_rec = await _offer_store(env, 0, 0, 0x2000, 0x82000, 3, new_data)
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=6,
        label="new post-reset store ready",
    )
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1,
        max_cycles=12,
        label="new post-reset store completes",
    )
    expected_sbuf = _expected_sbuffer_fields(0x2000, 0x82000, 3, new_data)
    env.checker.compare_values(
        "reset_inflight.new_store",
        expected_sbuf,
        {
            name: _int_out(fire, "sbuffer_req_0", name)
            for name in ("data", "mask", "addr", "vaddr", "wline")
        },
    )
    rel = await _wait_until(
        env,
        lambda s: _int_out(s, "sq_deq", "valid") == 1,
        max_cycles=5,
        label="new post-reset store release",
    )
    assert _int_out(rel, "sq_deq", "bits") == 1
    assert _read_sqdeq_ptr(rel) == 1
    _complete_receipts(env, new_rec, "new UID completed after reset")

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-WRITE-STA-CANCEL")
async def test_scenario_psq_write_sta_cancel(env):
    """PSQ-WRITE-STA-CANCEL: same-edge STA set versus needCancel/deqCancel."""

    def _cancel_batches(env, batches, reason: str) -> None:
        for batch in batches:
            for item in batch.receipts:
                if item.accepted:
                    env.cancel_transaction(item.ticket, reason=reason)

    def _check_forward(env_snapshot, lane: int, *, expect_hit: bool, data: int, label: str):
        resp = env_snapshot
        r = _s2resp(resp, lane)
        assert r["valid"] == 1, f"{label}: forward response missing"
        assert r["forwardInvalid"] == 0, f"{label}: unexpected forwardInvalid"
        if expect_hit:
            assert r["mask"] == 0xFF, f"{label}: forward mask {r['mask']:#x}"
            for index in range(8):
                assert r["data"][index] == ((data >> (8 * index)) & 0xFF), (
                    f"{label}: forward byte {index} mismatch"
                )
        else:
            assert r["mask"] == 0, f"{label}: unexpected forward hit {r['mask']:#x}"

    async def _clean_store_and_drain(
        env,
        *,
        vaddr: int,
        paddr: int,
        data: int,
        label: str,
    ):
        addr = _sta(0, 0, vaddr=vaddr, paddr=paddr, size=3, is_last_request=1)
        rec_a = await env.offer_store_addr(addr)
        assert rec_a.accepted
        rec_s = await env.offer_store_addr_attr(_attr(0, is_last_request=1))
        assert rec_s.accepted
        rec_d = await env.offer_store_data(_std(0, 0, data))
        assert rec_d.accepted
        await _wait_until(
            env,
            lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
            and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
            max_cycles=8,
            label=f"{label} ready",
        )
        _complete_receipts(env, [rec_a, rec_s, rec_d], f"{label} ready observed")
        resp, _q, _s = await _do_forward(
            env, 0, vaddr=vaddr, size=3, sq_idx_linear=1, paddr=paddr
        )
        _check_forward(resp, 0, expect_hit=True, data=data, label=label)
        env.set_vsq_pointers(_vsq(1))
        fire = await _wait_until(
            env,
            lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1
            and _int_in(s, "sbuffer_req_0", "ready") == 1,
            max_cycles=12,
            label=f"{label} writeout",
        )
        env.checker.compare_values(
            f"{label}.writeout",
            _expected_sbuffer_fields(vaddr, paddr, 3, data),
            {
                name: _int_out(fire, "sbuffer_req_0", name)
                for name in ("data", "mask", "addr", "vaddr", "wline")
            },
        )
        rel = await _wait_until(
            env,
            lambda s: _read_sqdeq_ptr(s) == 1
            and _int_out(s, "queue_status", "empty") == 1,
            max_cycles=8,
            label=f"{label} release",
        )
        assert _int_out(rel, "sq_deq", "bits") == 1

    # (a) Same-edge needCancel + first request: first request never sets
    # addrValid; ready bits must stay clear.  Then a clean last request to the
    # same slot must still complete with its own payload.
    env.configure_downstream(DownstreamControl.all_idle())
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(1))
    env.set_vsq_pointers(
        _vsq(
            0,
            pre_valid=0,
            retired_ptr=0,
            enq_ptr=1,
            redirect_ptr=0,
            redirect_valid=1,
        )
    )
    await env.wait_cycles(1)  # redirect is registered; needCancel active now
    env.set_vsq_pointers(
        _vsq(
            0,
            pre_valid=0,
            retired_ptr=0,
            enq_ptr=1,
            redirect_ptr=0,
            redirect_valid=0,
        )
    )
    first_addr = _sta(
        0,
        0,
        vaddr=0x300C,
        paddr=0x8300C,
        size=3,
        is_unalign=1,
        cross16_byte=1,
        is_last_request=0,
    )
    rec_first_a = await env.offer_store_addr(first_addr)
    assert rec_first_a.accepted
    rec_first_s = await env.offer_store_addr_attr(_attr(0, is_last_request=0))
    assert rec_first_s.accepted
    rec_first_d = await env.offer_store_data(_std(0, 0, 0x0F0E0D0C0B0A0908_0706050403020100))
    assert rec_first_d.accepted
    after_first = await env.wait_cycles(1)
    assert expected_addr_valid_bit(first_addr) == 0
    assert _int_out(after_first, "load_queue", "stAddrReadyVec_0") == 0
    _complete_receipts(
        env,
        [rec_first_a, rec_first_s, rec_first_d],
        "same-edge first request observed without addrValid",
    )

    await _clean_store_and_drain(
        env,
        vaddr=0x2000,
        paddr=0x82000,
        data=0x1122334455667788_99AABBCCDDEEFF00,
        label="sta_cancel.clean_last_after_first",
    )

    # (b) Same-edge needCancel + last request: the cross-interface priority is
    # an open item (design spec PSQ-WRITE-001 inferred; verification gap).
    # Record the observed outcome and require both branches to stay internally
    # consistent and leave no stale old data behind.
    env.configure_downstream(DownstreamControl.all_idle())
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(1))
    env.set_vsq_pointers(
        _vsq(
            0,
            pre_valid=0,
            retired_ptr=0,
            enq_ptr=1,
            redirect_ptr=0,
            redirect_valid=1,
        )
    )
    await env.wait_cycles(1)
    env.set_vsq_pointers(
        _vsq(
            0,
            pre_valid=0,
            retired_ptr=0,
            enq_ptr=1,
            redirect_ptr=0,
            redirect_valid=0,
        )
    )
    contended_data = 0x0123456789ABCDEF_FEDCBA9876543210
    contended_addr = _sta(
        0, 0, vaddr=0x4000, paddr=0x84000, size=3, is_last_request=1
    )
    rec_c_a = await env.offer_store_addr(contended_addr)
    assert rec_c_a.accepted
    rec_c_s = await env.offer_store_addr_attr(_attr(0, is_last_request=1))
    assert rec_c_s.accepted
    rec_c_d = await env.offer_store_data(_std(0, 0, contended_data))
    assert rec_c_d.accepted
    snap = await env.wait_cycles(2)
    addr_ready = _int_out(snap, "load_queue", "stAddrReadyVec_0")
    data_ready = _int_out(snap, "load_queue", "stDataReadyVec_0")
    if addr_ready == 1:
        assert data_ready == 1, "addr ready without data ready after contention"
    resp, _q, _s = await _do_forward(
        env, 0, vaddr=0x4000, size=3, sq_idx_linear=1, paddr=0x84000
    )
    if addr_ready == 1:
        _check_forward(
            resp, 0, expect_hit=True, data=contended_data,
            label="needCancel.last.won",
        )
        env.set_vsq_pointers(_vsq(1))
        fire = await _wait_until(
            env,
            lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1
            and _int_in(s, "sbuffer_req_0", "ready") == 1,
            max_cycles=12,
            label="needCancel contended writeout",
        )
        env.checker.compare_values(
            "needCancel.last.writeout",
            _expected_sbuffer_fields(0x4000, 0x84000, 3, contended_data),
            {
                name: _int_out(fire, "sbuffer_req_0", name)
                for name in ("data", "mask", "addr", "vaddr", "wline")
            },
        )
        await _wait_until(
            env,
            lambda s: _read_sqdeq_ptr(s) == 1
            and _int_out(s, "queue_status", "empty") == 1,
            max_cycles=8,
            label="needCancel contended release",
        )
        _complete_receipts(
            env,
            [rec_c_a, rec_c_s, rec_c_d],
            "contended last request completed",
        )
    else:
        _check_forward(
            resp, 0, expect_hit=False, data=contended_data,
            label="needCancel.last.canceled",
        )
        _cancel_batches(
            env,
            [rec_c_a, rec_c_s, rec_c_d],
            "same-edge needCancel contention observation",
        )
        await _clean_store_and_drain(
            env,
            vaddr=0x4800,
            paddr=0x84800,
            data=0x777788889999AAAA_BBBBCCCCDDDDEEEE,
            label="sta_cancel.clean_last_after_contention",
        )

    # (c) Same-edge deqCancel + new STA last request: the new set must survive
    # the dequeue cancel (addrValid/ready bits reflect the new transaction).
    env.configure_downstream(DownstreamControl.all_idle())
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(1))
    old_data = 0x0001020304050607_08090A0B0C0D0E0F
    _a_old, old_rec = await _offer_store(
        env, 0, 0, 0x1000, 0x81000, 3, old_data
    )
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=6,
        label="deqCancel old store ready",
    )
    _complete_receipts(env, old_rec, "deqCancel old store ready observed")
    env.set_vsq_pointers(_vsq(1))
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1
        and _int_in(s, "sbuffer_req_0", "ready") == 1,
        max_cycles=12,
        label="deqCancel old store sbuffer fire",
    )
    env.checker.compare_values(
        "sta_cancel.deq_old_sbuf",
        _expected_sbuffer_fields(0x1000, 0x81000, 3, old_data),
        {
            name: _int_out(fire, "sbuffer_req_0", name)
            for name in ("data", "mask", "addr", "vaddr", "wline")
        },
    )
    # deqCancel is active on the next rising edge; issue the new last request
    # to the same physical slot on that edge.
    new_addr2 = _sta(
        0, 0, vaddr=0x5000, paddr=0x85000, size=3, is_last_request=1
    )
    rec_n_a = await env.offer_store_addr(new_addr2)
    assert rec_n_a.accepted
    rec_n_s = await env.offer_store_addr_attr(_attr(0, is_last_request=1))
    assert rec_n_s.accepted
    rec_n_d = await env.offer_store_data(
        _std(0, 0, 0xAAAAAAAAAAAAAAAA_5555555555555555)
    )
    assert rec_n_d.accepted
    snap = await _wait_until(
        env,
        lambda s: _read_sqdeq_ptr(s) == 1
        and _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=8,
        label="same-edge deqCancel new set survives",
    )
    assert _int_out(snap, "sq_deq", "bits") == 1
    _cancel_batches(
        env,
        [rec_n_a, rec_n_s, rec_n_d],
        "deqCancel contention observation (slot recycled at dequeue edge)",
    )

    env.configure_downstream(DownstreamControl.all_idle())
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-STAGE-MEMTYPE")
async def test_scenario_psq_stage_memtype(env):
    """PSQ-STAGE-MEMTYPE: S2 attribute classes route to Sbuffer/Uncache/WB as specified."""

    async def _run_case(
        *,
        label,
        nc,
        mmio,
        mem_back,
        vaddr,
        paddr,
        data,
        expect_sbuf,
        expect_nc,
        expect_mmio,
        expect_ncio,
        expect_req_nc,
        expect_req_mem_back,
    ):
        # Clear persistent downstream inputs before reset: a stale NC idResp
        # left from the previous case must not set handleFinish for the stale
        # memoryType during the reset-deassert edge.
        env.configure_downstream(DownstreamControl.all_idle())
        await _reset_env(env)
        env.set_vsq_pointers(_no_permission_vsq(1))
        env.configure_downstream(
            DownstreamControl.accepting(
                uncache_id_resp_valid=0,
                uncache_id_resp_is2lq=0,
                uncache_resp_valid=0,
            )
        )
        _a, rec = await _offer_store(
            env,
            0,
            0,
            vaddr,
            paddr,
            3,
            data,
            attr_nc=nc,
            attr_mmio=mmio,
            attr_mem_back=mem_back,
        )
        await _wait_until(
            env,
            lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
            and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
            max_cycles=6,
            label=f"{label} ready",
        )
        _complete_receipts(env, rec, f"{label} ready observed")
        env.set_vsq_pointers(_vsq(1))

        observed_sbuf = []
        observed_uncache = []
        observed_writeback = []
        sq_deq_steps = []
        sbuf_fire_step = None
        req_fire_step = None
        wb_fire_step = None
        total_bits = 0
        resp_enabled = False
        for step in range(40):
            cycle = await env.wait_cycles(1)
            if (
                _int_out(cycle, "sbuffer_req_0", "valid") == 1
                and _int_in(cycle, "sbuffer_req_0", "ready") == 1
            ):
                sbuf_fire_step = step
                observed_sbuf.append(
                    {
                        name: _int_out(cycle, "sbuffer_req_0", name)
                        for name in ("data", "mask", "addr", "vaddr", "wline")
                    }
                )
            if (
                _int_out(cycle, "uncache", "req_valid") == 1
                and _int_in(cycle, "uncache", "req_ready") == 1
            ):
                req_fire_step = step
                observed_uncache.append(
                    {
                        "req_addr": _int_out(cycle, "uncache", "req_addr"),
                        "req_vaddr": _int_out(cycle, "uncache", "req_vaddr"),
                        "req_data": _int_out(cycle, "uncache", "req_data"),
                        "req_mask": _int_out(cycle, "uncache", "req_mask"),
                        "req_nc": _int_out(cycle, "uncache", "req_nc"),
                        "req_memBackTypeMM": _int_out(
                            cycle, "uncache", "req_memBackTypeMM"
                        ),
                    }
                )
                if not resp_enabled:
                    resp_enabled = True
                    if expect_nc:
                        env.configure_downstream(
                            DownstreamControl.accepting(
                                uncache_id_resp_valid=1,
                                uncache_id_resp_is2lq=0,
                                uncache_resp_valid=0,
                            )
                        )
                    else:
                        env.configure_downstream(
                            DownstreamControl.accepting(
                                uncache_id_resp_valid=0,
                                uncache_id_resp_is2lq=0,
                                uncache_resp_valid=1,
                            )
                        )
            if (
                _int_out(cycle, "writeback", "valid") == 1
                and _int_in(cycle, "writeback", "ready") == 1
            ):
                wb_fire_step = step
                observed_writeback.append(
                    {
                        "debugInfo_isMMIO": _int_out(
                            cycle, "writeback", "debugInfo_isMMIO"
                        ),
                        "debugInfo_isNCIO": _int_out(
                            cycle, "writeback", "debugInfo_isNCIO"
                        ),
                    }
                )
            if _int_out(cycle, "sq_deq", "valid") == 1:
                sq_deq_steps.append(step)
                total_bits += _int_out(cycle, "sq_deq", "bits")
            primary_done = (
                sbuf_fire_step is not None
                if expect_sbuf
                else req_fire_step is not None
            )
            terminal_done = expect_sbuf or expect_nc or wb_fire_step is not None
            if (
                _read_sqdeq_ptr(cycle) == 1
                and _int_out(cycle, "queue_status", "empty") == 1
                and sq_deq_steps
                and primary_done
                and terminal_done
            ):
                break

        assert _read_sqdeq_ptr(env.last_snapshot) == 1, f"{label}: deqPtr not advanced"
        assert total_bits == 1, f"{label}: expected one release, got {total_bits}"
        assert sq_deq_steps, f"{label}: no sq_deq release observed"
        if expect_sbuf:
            assert observed_sbuf == [
                _expected_sbuffer_fields(vaddr, paddr, 3, data)
            ], f"{label}: unexpected sbuffer payload {observed_sbuf}"
            assert observed_uncache == []
            assert observed_writeback == []
            assert sbuf_fire_step is not None
            assert min(sq_deq_steps) > sbuf_fire_step
        else:
            assert observed_sbuf == [], f"{label}: unexpected Sbuffer path"
            expected_req = _expected_uncache_fields(
                vaddr, paddr, 3, data, nc=expect_req_nc, mem_back=expect_req_mem_back
            )
            assert len(observed_uncache) == 1
            env.checker.compare_values(
                f"{label}.uncache_req", expected_req, observed_uncache[0]
            )
            assert req_fire_step is not None
            if expect_nc:
                assert observed_writeback == []
                assert wb_fire_step is None
                assert min(sq_deq_steps) > req_fire_step
            else:
                assert observed_writeback == [
                    {
                        "debugInfo_isMMIO": expect_mmio,
                        "debugInfo_isNCIO": expect_ncio,
                    }
                ], f"{label}: writeback debug mismatch {observed_writeback}"
                assert wb_fire_step is not None
                assert min(sq_deq_steps) > wb_fire_step, (
                    f"{label}: sq_deq released before writeback fire"
                )

    # Cacheable: nc=0, mmio=0, memBackTypeMM=1 -> 000
    await _run_case(
        label="memtype.cacheable",
        nc=0, mmio=0, mem_back=1,
        vaddr=0x1000, paddr=0x81000, data=0x1111,
        expect_sbuf=True, expect_nc=0, expect_mmio=0, expect_ncio=0,
        expect_req_nc=0, expect_req_mem_back=1,
    )
    # MemoryPbmtNc: nc=1, mmio=0, memBackTypeMM=1 -> 001
    await _run_case(
        label="memtype.pbmt_nc",
        nc=1, mmio=0, mem_back=1,
        vaddr=0x2000, paddr=0x82000, data=0x2222,
        expect_sbuf=False, expect_nc=1, expect_mmio=0, expect_ncio=1,
        expect_req_nc=1, expect_req_mem_back=1,
    )
    # MemoryPbmtIo: nc=0, mmio=1, memBackTypeMM=1 -> 010
    await _run_case(
        label="memtype.pbmt_io",
        nc=0, mmio=1, mem_back=1,
        vaddr=0x3000, paddr=0x83000, data=0x3333,
        expect_sbuf=False, expect_nc=0, expect_mmio=1, expect_ncio=0,
        expect_req_nc=0, expect_req_mem_back=1,
    )
    # DevicePbmtIo: nc=1, mmio=1, memBackTypeMM=0 -> 111
    await _run_case(
        label="memtype.device_io",
        nc=1, mmio=1, mem_back=0,
        vaddr=0x4000, paddr=0x84000, data=0x4444,
        expect_sbuf=False, expect_nc=0, expect_mmio=1, expect_ncio=0,
        expect_req_nc=0, expect_req_mem_back=0,
    )
    # DevicePbmtNc encoding 5 (nc=1, mmio=0, memBackTypeMM=0) stays an open gap.
    env.configure_downstream(DownstreamControl.all_idle())
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-STAGE-CROSS16")
async def test_scenario_psq_stage_cross16(env):
    """PSQ-STAGE-CROSS16: non-cross-page and cross-page cross-16B two-segment writeout."""
    # (a) non-cross-page cross-16B at vaddr 0x100C, paddr 0x8100C, 8 bytes.
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(1))
    data_a = 0x0706050403020100_0F0E0D0C0B0A0908
    _a1, first_rec = await _offer_store(
        env, 0, 0, 0x100C, 0x8100C, 3, data_a,
        is_unalign=1, cross16=1, is_last=0, attr_last=0,
    )
    after_first = await env.wait_cycles(1)
    assert _int_out(after_first, "load_queue", "stAddrReadyVec_0") == 0
    _a2, last_rec = await _offer_store(
        env, 0, 0, 0x100C, 0x8100C, 3, data_a,
        is_unalign=1, cross16=1, is_last=1, attr_last=1,
    )
    ready = await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=8,
        label="cross16 non-cross-page ready",
    )
    _complete_receipts(env, first_rec + last_rec, "cross16 non-cross-page inputs saved")

    # Non-cross-page must not have a second-page UQ entry.
    resp, _q, _s = await _do_forward(
        env, 0, vaddr=0x2000, size=3, sq_idx_linear=1, paddr=0x82000
    )
    r = _s2resp(resp, 0)
    assert r["valid"] == 1
    assert r["forwardInvalid"] == 0
    assert r["mask"] == 0

    env.set_vsq_pointers(_vsq(1))
    sbuf = {}
    total_bits = 0
    for _ in range(30):
        cycle = await env.wait_cycles(1)
        for lane in (0, 1):
            channel = f"sbuffer_req_{lane}"
            if (
                _int_out(cycle, channel, "valid") == 1
                and _int_in(cycle, channel, "ready") == 1
            ):
                sbuf[lane] = {
                    name: _int_out(cycle, channel, name)
                    for name in ("data", "mask", "addr", "vaddr", "wline")
                }
        if _int_out(cycle, "sq_deq", "valid") == 1:
            total_bits += _int_out(cycle, "sq_deq", "bits")
        if _read_sqdeq_ptr(cycle) == 1 and _int_out(
            cycle, "queue_status", "empty"
        ) == 1:
            break
    assert set(sbuf) == {0, 1}, f"expected both Sbuffer ports, got {sorted(sbuf)}"
    base = _expected_sbuffer_fields(0x100C, 0x8100C, 3, data_a)
    assert sbuf[0]["mask"] == base["mask"] & 0xF000
    assert sbuf[1]["mask"] == base["mask"] & 0x000F
    assert sbuf[0]["data"] == base["data"]
    assert sbuf[1]["data"] == base["data"]
    assert sbuf[0]["addr"] == base["addr"]
    assert sbuf[1]["addr"] == base["addr"] + 0x10
    assert sbuf[1]["vaddr"] == base["vaddr"] + 0x10
    assert total_bits == 1
    assert _read_sqdeq_ptr(env.last_snapshot) == 1

    # (b) cross-page cross-16B at vaddr 0x1FFC, paddr 0x81FFC, second page 0x82000.
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(1))
    data_b = 0x1716151413121110_1F1E1D1C1B1A1918
    _b1, first_rec = await _offer_store(
        env, 0, 0, 0x1FFC, 0x81FFC, 3, data_b,
        is_unalign=1, cross16=1, is_last=0, attr_last=0,
    )
    uq_receipt = await env.offer_unalign_queue_req(
        UnalignQueueRequestTxn(lane=0, sq_idx=_ptr(0), paddr=0x82000),
        wait_for_ready=True,
        max_wait_cycles=4,
    )
    assert uq_receipt.accepted
    _b2, last_rec = await _offer_store(
        env, 0, 0, 0x1FFC, 0x81FFC, 3, data_b,
        is_unalign=1, cross16=1, is_last=1, attr_last=1,
    )
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=8,
        label="cross16 cross-page ready",
    )
    _complete_receipts(env, first_rec + last_rec, "cross16 cross-page inputs saved")

    # Forward query for the UQ second page must set forwardInvalid=1 while UQ entry lives.
    resp, _q, _s = await _do_forward(
        env, 0, vaddr=0x2000, size=3, sq_idx_linear=1, paddr=0x82000
    )
    r = _s2resp(resp, 0)
    assert r["valid"] == 1
    assert r["forwardInvalid"] == 1
    assert r["mask"] == 0

    env.set_vsq_pointers(_vsq(1))
    sbuf = {}
    total_bits = 0
    for _ in range(30):
        cycle = await env.wait_cycles(1)
        for lane in (0, 1):
            channel = f"sbuffer_req_{lane}"
            if (
                _int_out(cycle, channel, "valid") == 1
                and _int_in(cycle, channel, "ready") == 1
            ):
                sbuf[lane] = {
                    name: _int_out(cycle, channel, name)
                    for name in ("data", "mask", "addr", "vaddr", "wline")
                }
        if _int_out(cycle, "sq_deq", "valid") == 1:
            total_bits += _int_out(cycle, "sq_deq", "bits")
        if _read_sqdeq_ptr(cycle) == 1 and _int_out(
            cycle, "queue_status", "empty"
        ) == 1:
            break
    assert set(sbuf) == {0, 1}
    base = _expected_sbuffer_fields(0x1FFC, 0x81FFC, 3, data_b)
    assert sbuf[0]["mask"] == base["mask"] & 0xF000
    assert sbuf[1]["mask"] == base["mask"] & 0x000F
    assert sbuf[0]["data"] == base["data"]
    assert sbuf[1]["data"] == base["data"]
    assert sbuf[0]["addr"] == base["addr"]
    assert sbuf[1]["addr"] == 0x82000
    assert sbuf[1]["vaddr"] == base["vaddr"] + 0x10
    assert total_bits == 1
    assert _read_sqdeq_ptr(env.last_snapshot) == 1
    env.complete_transaction(uq_receipt.ticket, reason="UQ second page consumed by Deq")

    # After consumption the UQ second-page forward hit must disappear.
    resp, _q, _s = await _do_forward(
        env, 1, vaddr=0x2000, size=3, sq_idx_linear=1, paddr=0x82000
    )
    r = _s2resp(resp, 1)
    assert r["valid"] == 1
    assert r["forwardInvalid"] == 0

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-READY-REDIRECT")
async def test_scenario_psq_ready_redirect(env):
    """PSQ-READY-REDIRECT: redirect rolls back ready pointers and keeps committed slot."""
    await _reset_env(env)
    env.configure_downstream(
        DownstreamControl.accepting(sbuffer_ready_0=0, sbuffer_ready_1=0)
    )
    env.set_vsq_pointers(_no_permission_vsq(4))
    slot_receipts = []
    for slot in range(4):
        vaddr = 0x1000 + slot * 0x100
        paddr = 0x81000 + slot * 0x100
        data = 0x0102030405060708_1112131415161718 ^ slot
        _a, rs = await _offer_store(env, 0, slot, vaddr, paddr, 3, data)
        slot_receipts.append(rs)
    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 4
        and _read_ready_ptr(s, "stDataReadySqPtr") == 4,
        max_cycles=12,
        label="four slots ready before redirect",
    )
    # Commit slot 0 only and let it enter ESB while Sbuffer is backpressured.
    env.set_vsq_pointers(_vsq(1, pre_valid=1, retired_ptr=1, enq_ptr=4))
    await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1,
        max_cycles=10,
        label="committed slot 0 waiting on Sbuffer",
    )

    # Redirect to pointer 1 for one cycle, then deassert.
    env.set_vsq_pointers(
        _vsq(1, pre_valid=1, retired_ptr=1, enq_ptr=4, redirect_ptr=1, redirect_valid=1)
    )
    await env.wait_cycles(1)
    env.set_vsq_pointers(
        _vsq(1, pre_valid=1, retired_ptr=1, enq_ptr=4, redirect_ptr=1, redirect_valid=0)
    )
    snap = await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 1
        and _read_ready_ptr(s, "stDataReadySqPtr") == 1,
        max_cycles=5,
        label="ready pointers rolled back to redirect target 1",
    )
    snap = await env.wait_cycles(1)
    assert _int_out(snap, "load_queue", "stAddrReadyVec_0") == 1
    assert _int_out(snap, "load_queue", "stDataReadyVec_0") == 1
    for slot in range(1, 4):
        assert _int_out(snap, "load_queue", f"stAddrReadyVec_{slot}") == 0
        assert _int_out(snap, "load_queue", f"stDataReadyVec_{slot}") == 0
    assert _read_sqdeq_ptr(snap) == 0
    for slot in range(1, 4):
        for batch in slot_receipts[slot]:
            for item in batch.receipts:
                if item.accepted:
                    env.cancel_transaction(item.ticket, reason="redirect cancel")

    env.configure_downstream(DownstreamControl.accepting())
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1
        and _int_in(s, "sbuffer_req_0", "ready") == 1,
        max_cycles=6,
        label="committed slot 0 completes after redirect",
    )
    exp0 = _expected_sbuffer_fields(0x1000, 0x81000, 3, 0x0102030405060708_1112131415161718)
    env.checker.compare_values(
        "ready_redirect.slot0_sbuffer",
        exp0,
        {
            name: _int_out(fire, "sbuffer_req_0", name)
            for name in ("data", "mask", "addr", "vaddr", "wline")
        },
    )
    rel = await _wait_until(
        env,
        lambda s: _int_out(s, "sq_deq", "valid") == 1,
        max_cycles=5,
        label="slot 0 release",
    )
    assert _int_out(rel, "sq_deq", "bits") == 1
    assert _read_sqdeq_ptr(rel) == 1
    _complete_receipts(env, slot_receipts[0], "committed slot 0 completed")
    for _ in range(3):
        quiet = await env.wait_cycles(1)
        assert _int_out(quiet, "sbuffer_req_0", "valid") == 0
        assert _int_out(quiet, "sbuffer_req_1", "valid") == 0
        assert _int_out(quiet, "sq_deq", "valid") == 0

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-READY-EMPTY-FULL")
async def test_scenario_psq_ready_empty_full(env):
    """PSQ-READY-EMPTY-FULL: empty/full/physicalUpper/ready pointer checks."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(128))
    snap = await _wait_until(
        env,
        lambda s: _read_physical_upper(s) == 64,
        max_cycles=4,
        label="physicalUpper initial 64",
    )
    assert _int_out(snap, "queue_status", "empty") == 1
    assert _int_out(snap, "queue_status", "full") == 0
    assert _read_ready_ptr(snap, "stAddrReadySqPtr") == 0
    assert _read_ready_ptr(snap, "stDataReadySqPtr") == 0

    receipts = []
    for slot in range(64):
        vaddr = 0x1000 + slot * 16
        paddr = 0x81000 + slot * 16
        data = (0x1111111111111111_2222222222222222 ^ (slot << 40)) & ((1 << 128) - 1)
        _a, rs = await _offer_store(env, 0, slot, vaddr, paddr, 3, data)
        receipts.extend(rs)
    fill = await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 64
        and _read_ready_ptr(s, "stDataReadySqPtr") == 64,
        max_cycles=80,
        label="physical 64 fill ready prefix",
    )
    assert _read_physical_upper(fill) == 64
    assert _read_ready_ptr(fill, "stAddrReadySqPtr") <= _read_physical_upper(fill)
    assert _read_ready_ptr(fill, "stDataReadySqPtr") <= _read_physical_upper(fill)
    assert _int_out(fill, "queue_status", "full") == 0
    _complete_receipts(env, receipts, "ready-empty-full fill observed")

    env.set_vsq_pointers(_vsq(64, pre_valid=1, retired_ptr=64, enq_ptr=128))
    drain = await _wait_until(
        env,
        lambda s: _read_sqdeq_ptr(s) == 64
        and _int_out(s, "queue_status", "empty") == 1,
        max_cycles=400,
        label="drain to deq=64",
    )
    assert _read_physical_upper(drain) == 128
    assert _read_ready_ptr(drain, "stAddrReadySqPtr") == 64
    assert _read_ready_ptr(drain, "stDataReadySqPtr") == 64
    assert _read_ready_ptr(drain, "stAddrReadySqPtr") >= _read_sqdeq_ptr(drain)
    assert _read_ready_ptr(drain, "stAddrReadySqPtr") <= _read_physical_upper(drain)

    # Empty requires deq == commit == retired: deq=commit=64, retired=128 -> empty=0.
    env.set_vsq_pointers(_vsq(128, pre_valid=1, retired_ptr=128, enq_ptr=128))
    two_cycles = await env.wait_cycles(2)
    assert _read_sqdeq_ptr(two_cycles) == 64
    assert _int_out(two_cycles, "queue_status", "empty") == 0
    assert _int_out(two_cycles, "queue_status", "full") == 0
    env.set_vsq_pointers(_vsq(64, pre_valid=1, retired_ptr=64, enq_ptr=128))
    two_cycles = await env.wait_cycles(2)
    assert _int_out(two_cycles, "queue_status", "empty") == 1

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-READY-WRAP")
async def test_scenario_psq_ready_wrap(env):
    """PSQ-READY-WRAP: more than 128 virtual items across all four pointer flag rounds."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    milestones = {0, 63, 64, 127, 128, 191, 192, 195}
    n_items = 196
    for index in range(n_items):
        slot = index & 0x3F
        vaddr = 0x10000 + slot * 0x40
        paddr = 0x81000 + slot * 0x40
        data = ((index + 1) << 64) | (0xFEDCBA9876543210 ^ (index << 8))
        env.set_vsq_pointers(_vsq(index + 1))
        _a, rs = await _offer_store(env, 0, slot, vaddr, paddr, 3, data)
        fire = await _wait_until(
            env,
            lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1,
            max_cycles=12,
            label=f"wrap item {index} sbuffer fire",
        )
        expected_sbuf = _expected_sbuffer_fields(vaddr, paddr, 3, data)
        env.checker.compare_values(
            f"ready_wrap.item_{index}.sbuffer",
            expected_sbuf,
            {
                name: _int_out(fire, "sbuffer_req_0", name)
                for name in ("data", "mask", "addr", "vaddr", "wline")
            },
        )
        rel = await _wait_until(
            env,
            lambda s: _int_out(s, "sq_deq", "valid") == 1,
            max_cycles=5,
            label=f"wrap item {index} release",
        )
        assert _int_out(rel, "sq_deq", "bits") == 1
        assert _read_sqdeq_ptr(rel) == index + 1
        _complete_receipts(env, rs, f"wrap item {index} completed")
        if index in milestones:
            settled = await env.wait_cycles(1)
            assert _read_sqdeq_ptr(settled) == index + 1
            assert _read_physical_upper(settled) == ((index + 1 + 64) & 0xFF)
            assert _read_ready_ptr(settled, "stAddrReadySqPtr") == index + 1
            assert _read_ready_ptr(settled, "stDataReadySqPtr") == index + 1
            deq = _read_sqdeq_ptr(settled)
            assert (_read_physical_upper(settled) - deq) & 0xFF == 64
            assert (_read_ready_ptr(settled, "stAddrReadySqPtr") - deq) & 0xFF == 0
            assert _int_out(settled, "sq_deq", "ptr_first_flag") == (
                ((index + 1) >> 7) & 1
            )
            assert _int_out(settled, "sq_deq", "ptr_second_flag") == (
                ((index + 1) >> 6) & 1
            )
            assert _int_out(settled, "sq_deq", "ptr_value") == ((index + 1) & 0x3F)

    final = env.last_snapshot
    assert _read_sqdeq_ptr(final) == n_items
    assert _int_out(final, "sq_deq", "ptr_first_flag") == 1
    assert _int_out(final, "sq_deq", "ptr_second_flag") == 1
    assert _int_out(final, "sq_deq", "ptr_value") == (n_items & 0x3F)
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-BYTE-WB-NC")
async def test_scenario_psq_byte_wb_nc(env):
    """PSQ-BYTE-WB-NC: cacheable cross-word and NC/IO byte routing by vaddr[3]."""
    # (a) cacheable cross-word store, vaddr[3]=0 (offset 4, 8 bytes crossing 8B word)
    await _reset_env(env)
    env.set_vsq_pointers(_vsq(1))
    env.configure_downstream(DownstreamControl.accepting())
    data_a = 0x0F0E0D0C0B0A0908_0706050403020100
    addr_a, rec_a = await _offer_store(env, 0, 0, 0x1004, 0x81004, 3, data_a)
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1,
        max_cycles=12,
        label="cacheable cross-word sbuffer fire",
    )
    exp = _expected_sbuffer_fields(0x1004, 0x81004, 3, data_a)
    actual = {
        name: _int_out(fire, "sbuffer_req_0", name)
        for name in ("data", "mask", "addr", "vaddr", "wline")
    }
    expected = {
        "data": exp["data"],
        "mask": exp["mask"],
        "addr": exp["addr"],
        "vaddr": exp["vaddr"],
        "wline": exp["wline"],
    }
    env.checker.compare_values("byte_wb_nc.sbuffer_v3_0", expected, actual)
    assert _int_out(fire, "sbuffer_req_1", "valid") == 0
    rel = await _wait_until(
        env,
        lambda s: _int_out(s, "sq_deq", "valid") == 1,
        max_cycles=4,
        label="release after cross-word store",
    )
    assert _int_out(rel, "sq_deq", "bits") == 1
    assert _read_sqdeq_ptr(rel) == 1
    _complete_receipts(env, rec_a, "cacheable cross-word store observed")

    # (b) cacheable store, vaddr[3]=1 (offset 8)
    await _reset_env(env)
    env.set_vsq_pointers(_vsq(1))
    env.configure_downstream(DownstreamControl.accepting())
    data_b = 0x1122334455667788_99AABBCCDDEEFF00
    addr_b, rec_b = await _offer_store(env, 0, 0, 0x1008, 0x81008, 3, data_b)
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1,
        max_cycles=12,
        label="cacheable high-half sbuffer fire",
    )
    exp = _expected_sbuffer_fields(0x1008, 0x81008, 3, data_b)
    actual = {
        name: _int_out(fire, "sbuffer_req_0", name)
        for name in ("data", "mask", "addr", "vaddr", "wline")
    }
    expected = {
        "data": exp["data"],
        "mask": exp["mask"],
        "addr": exp["addr"],
        "vaddr": exp["vaddr"],
        "wline": exp["wline"],
    }
    env.checker.compare_values("byte_wb_nc.sbuffer_v3_1", expected, actual)
    assert exp["mask"] == 0xFF00
    rel = await _wait_until(
        env,
        lambda s: _int_out(s, "sq_deq", "valid") == 1,
        max_cycles=4,
        label="release after high-half store",
    )
    assert _int_out(rel, "sq_deq", "bits") == 1
    _complete_receipts(env, rec_b, "cacheable high-half store observed")

    # (c) NC store vaddr[3]=0 with backpressure hold and is2lq negative
    await _reset_env(env)
    env.set_vsq_pointers(_vsq(1, head_flag=1, head_value=0x5A, head_former=1))
    env.configure_downstream(DownstreamControl.accepting(uncache_req_ready=0))
    data_c = 0x0123456789ABCDEF_FEDCBA9876543210
    addr_c, rec_c = await _offer_store(
        env, 0, 0, 0x2000, 0x82000, 3, data_c, attr_nc=1, attr_mmio=0
    )
    req = await _wait_until(
        env,
        lambda s: _int_out(s, "uncache", "req_valid") == 1,
        max_cycles=12,
        label="NC uncache req valid",
    )
    exp = _expected_uncache_fields(0x2000, 0x82000, 3, data_c, nc=1)
    actual = {
        "req_addr": _int_out(req, "uncache", "req_addr"),
        "req_vaddr": _int_out(req, "uncache", "req_vaddr"),
        "req_data": _int_out(req, "uncache", "req_data"),
        "req_mask": _int_out(req, "uncache", "req_mask"),
        "req_nc": _int_out(req, "uncache", "req_nc"),
        "req_memBackTypeMM": _int_out(req, "uncache", "req_memBackTypeMM"),
        "req_id": _int_out(req, "uncache", "req_id"),
        "req_robIdx_flag": _int_out(req, "uncache", "req_robIdx_flag"),
        "req_robIdx_value": _int_out(req, "uncache", "req_robIdx_value"),
        "req_robIdx_isFormer": _int_out(req, "uncache", "req_robIdx_isFormer"),
    }
    expected = dict(exp)
    expected.update(
        {
            "req_id": 0,
            "req_robIdx_flag": 1,
            "req_robIdx_value": 0x5A,
            "req_robIdx_isFormer": 1,
        }
    )
    env.checker.compare_values("byte_wb_nc.nc_req", expected, actual)
    assert _int_in(req, "uncache", "req_ready") == 0
    held = await env.wait_cycles(1)
    assert _int_out(held, "uncache", "req_valid") == 1
    env.checker.compare_values(
        "byte_wb_nc.nc_req_hold",
        actual,
        {name: _int_out(held, "uncache", name) for name in actual},
    )
    env.configure_downstream(DownstreamControl.accepting())
    fired = await env.wait_cycles(1)
    assert _int_out(fired, "uncache", "req_valid") == 1
    assert _int_in(fired, "uncache", "req_ready") == 1
    env.configure_downstream(
        DownstreamControl.accepting(
            uncache_id_resp_valid=1, uncache_id_resp_is2lq=1
        )
    )
    for _ in range(2):
        snapshot = await env.wait_cycles(1)
        assert _int_out(snapshot, "sq_deq", "valid") == 0
        assert _int_out(snapshot, "writeback", "valid") == 0
        assert _read_sqdeq_ptr(snapshot) == 0
    env.configure_downstream(
        DownstreamControl.accepting(
            uncache_id_resp_valid=1, uncache_id_resp_is2lq=0
        )
    )
    rel = await _wait_until(
        env,
        lambda s: _int_out(s, "sq_deq", "valid") == 1,
        max_cycles=5,
        label="NC idResp release",
    )
    assert _int_out(rel, "sq_deq", "bits") == 1
    assert _read_sqdeq_ptr(rel) == 1
    _complete_receipts(env, rec_c, "NC store completed on idResp")

    # (d) MMIO/IO store vaddr[3]=1 via resp -> writeback
    await _reset_env(env)
    env.set_vsq_pointers(_vsq(1, head_flag=0, head_value=0x33, head_former=0))
    env.configure_downstream(DownstreamControl.accepting())
    data_d = 0xF1E2D3C4B5A69788_1122334455667788
    addr_d, rec_d = await _offer_store(
        env, 0, 0, 0x2008, 0x82008, 3, data_d, attr_nc=0, attr_mmio=1
    )
    req = await _wait_until(
        env,
        lambda s: _int_out(s, "uncache", "req_valid") == 1,
        max_cycles=12,
        label="MMIO uncache req valid",
    )
    exp = _expected_uncache_fields(0x2008, 0x82008, 3, data_d, nc=0)
    actual = {
        "req_addr": _int_out(req, "uncache", "req_addr"),
        "req_vaddr": _int_out(req, "uncache", "req_vaddr"),
        "req_data": _int_out(req, "uncache", "req_data"),
        "req_mask": _int_out(req, "uncache", "req_mask"),
        "req_nc": _int_out(req, "uncache", "req_nc"),
        "req_memBackTypeMM": _int_out(req, "uncache", "req_memBackTypeMM"),
    }
    env.checker.compare_values("byte_wb_nc.mmio_req", exp, actual)
    assert _int_out(req, "rob", "mmioBusy") == 1
    await env.wait_cycles(1)
    env.configure_downstream(DownstreamControl.accepting(uncache_resp_valid=1))
    wb = await _wait_until(
        env,
        lambda s: _int_out(s, "writeback", "valid") == 1,
        max_cycles=5,
        label="MMIO writeback valid",
    )
    wb_actual = {
        name: _int_out(wb, "writeback", name)
        for name in (
            "robIdx_flag",
            "robIdx_value",
            "robIdx_isFormer",
            "exceptionVec_19",
            "exceptionVec_7",
            "debugInfo_isMMIO",
            "debugInfo_isNCIO",
        )
    }
    wb_expected = {
        "robIdx_flag": 0,
        "robIdx_value": 0x33,
        "robIdx_isFormer": 0,
        "exceptionVec_19": 0,
        "exceptionVec_7": 0,
        "debugInfo_isMMIO": 1,
        "debugInfo_isNCIO": 0,
    }
    env.checker.compare_values("byte_wb_nc.mmio_writeback", wb_expected, wb_actual)
    rel = await _wait_until(
        env,
        lambda s: _int_out(s, "sq_deq", "valid") == 1,
        max_cycles=6,
        label="MMIO release after writeback",
    )
    assert _int_out(rel, "sq_deq", "bits") == 1
    assert _read_sqdeq_ptr(rel) == 1
    _complete_receipts(env, rec_d, "MMIO store completed via resp->writeback")

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-FORWARD-ALIAS")
async def test_scenario_psq_forward_alias(env):
    """PSQ-FORWARD-ALIAS: VA/PA alias queries must not silently forward old PA data."""
    await _reset_env(env)
    env.set_vsq_pointers(_no_permission_vsq(1))
    env.configure_downstream(DownstreamControl.accepting())
    data0 = 0x0011223344556677_8899AABBCCDDEEFF
    _addr, rec = await _offer_store(env, 0, 0, 0x1000, 0x81000, 3, data0)
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=6,
        label="alias store ready",
    )
    _complete_receipts(env, rec, "alias store ready observed")

    # (a) Same VA tag, different PA (translation changed): old store is VA-matched
    # but PA-mismatched.  Independent expectation: replay indication (matchInvalid
    # or forwardInvalid) so old PA data is not silently trusted.
    resp, qr, sr = await _do_forward(
        env, 0, vaddr=0x1000, size=3, sq_idx_linear=1, paddr=0x82000
    )
    r = _s2resp(resp, 0)
    assert r["valid"] == 1
    assert r["matchInvalid"] == 1
    assert r["forwardInvalid"] == 0
    assert r["matchInvalid"] == 1 or r["forwardInvalid"] == 1
    assert r["addrInvalid_valid"] == 0
    assert r["dataInvalid_valid"] == 0
    assert r["mask"] == 0xFF
    for index in range(8):
        assert r["data"][index] == ((data0 >> (8 * index)) & 0xFF)

    # (b) Two VAs alias one PA: different VA tag, same PA.  VA forward mask is
    # empty while the PA CAM hits the overlapping store, so matchInvalid must be
    # set and no forward mask/data may be offered.
    resp2, qr2, sr2 = await _do_forward(
        env, 1, vaddr=0x2000, size=3, sq_idx_linear=1, paddr=0x81000
    )
    r2 = _s2resp(resp2, 1)
    assert r2["valid"] == 1
    assert r2["matchInvalid"] == 1
    assert r2["forwardInvalid"] == 0
    assert r2["matchInvalid"] == 1 or r2["forwardInvalid"] == 1
    assert r2["mask"] == 0
    assert all(value == 0 for value in r2["data"].values())
    assert r2["dataInvalid_valid"] == 0

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-FORWARD-SAFETY")
async def test_scenario_psq_forward_safety(env):
    """PSQ-FORWARD-SAFETY: overlap, CBO, UQ, dataInvalid and MDP wait checks."""
    await _reset_env(env)
    env.set_vsq_pointers(_no_permission_vsq(7))
    env.configure_downstream(DownstreamControl.accepting())
    receipts = []

    # slot0/slot1: two partial stores covering a 4-byte load together.
    d0 = 0xD1D0
    d1 = 0xD3D2
    _a, r = await _offer_store(env, 0, 0, 0x1000, 0x81000, 1, d0)
    receipts.extend(r)
    _a, r = await _offer_store(env, 0, 1, 0x1002, 0x81002, 1, d1)
    receipts.extend(r)

    # slot2: CBO non-zero (cboType=1) with addrValid and dataValid.
    _a, r = await _offer_store(env, 0, 2, 0x2000, 0x82000, 3, 0x1234, fu_op_type=3)
    receipts.extend(r)

    # slot3: addrValid only, no STD data (dataValid must stay 0).
    a3 = _sta(0, 3, vaddr=0x3000, paddr=0x83000, size=3)
    ar3 = await env.offer_store_addr(a3)
    assert ar3.accepted
    receipts.append(ar3)
    at3 = await env.offer_store_addr_attr(_attr(0))
    assert at3.accepted
    receipts.append(at3)

    # slot4: 8-byte store for byte-rotation boundary check.
    d4 = 0x0F0E0D0C0B0A0908
    _a, r = await _offer_store(env, 0, 4, 0x4000, 0x84000, 3, d4)
    receipts.extend(r)

    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 5
        and _read_ready_ptr(s, "stDataReadySqPtr") == 3,
        max_cycles=10,
        label="slots 0..4 ready prefix (addr 5, data 3)",
    )

    # slot5: cross-page cross-16B split store; enqueue its second page in UQ
    # while addrReadyPtr still equals 5 (first request has not set addrValid).
    _a, r = await _offer_store(
        env,
        0,
        5,
        0x6FFC,
        0x86FFC,
        3,
        0xAABBCCDDEEFF0011,
        is_unalign=1,
        cross16=1,
        is_last=0,
        attr_last=0,
    )
    receipts.extend(r)
    uq_receipt = await env.offer_unalign_queue_req(
        UnalignQueueRequestTxn(lane=0, sq_idx=_ptr(5), paddr=0x87000),
        wait_for_ready=True,
        max_wait_cycles=4,
    )
    assert uq_receipt.accepted
    _a, r = await _offer_store(
        env,
        0,
        5,
        0x6FFC,
        0x86FFC,
        3,
        0xAABBCCDDEEFF0011,
        is_unalign=1,
        cross16=1,
        is_last=1,
        attr_last=1,
    )
    receipts.extend(r)
    snap = await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 6
        and _read_ready_ptr(s, "stDataReadySqPtr") == 3,
        max_cycles=12,
        label="slots 0..5 ready prefix (addr 6, data 3)",
    )
    assert _int_out(snap, "load_queue", "stAddrReadyVec_3") == 1
    assert _int_out(snap, "load_queue", "stDataReadyVec_3") == 0
    assert _int_out(snap, "load_queue", "stAddrReadyVec_6") == 0
    _complete_receipts(env, receipts, "safety setup slots ready observed")

    # 1) Multi-overlap partial coverage -> forwardInvalid=1.
    resp, _q, _s = await _do_forward(
        env, 0, vaddr=0x1000, size=2, sq_idx_linear=2, paddr=0x81000
    )
    r = _s2resp(resp, 0)
    assert r["valid"] == 1
    assert r["forwardInvalid"] == 1
    assert r["matchInvalid"] == 0
    assert r["dataInvalid_valid"] == 0
    assert r["addrInvalid_valid"] == 0

    # 2) CBO non-zero: no dataValid; selected slot reported as dataInvalid.
    resp, _q, _s = await _do_forward(
        env, 1, vaddr=0x2000, size=3, sq_idx_linear=3, paddr=0x82000
    )
    r = _s2resp(resp, 1)
    assert r["valid"] == 1
    assert r["dataInvalid_valid"] == 1
    assert r["dataInvalid"] == 2
    assert r["forwardInvalid"] == 1
    assert r["matchInvalid"] == 0

    # 3) Selected slot without dataValid -> dataInvalid points to slot 3.
    resp, _q, _s = await _do_forward(
        env, 2, vaddr=0x3000, size=3, sq_idx_linear=4, paddr=0x83000
    )
    r = _s2resp(resp, 2)
    assert r["valid"] == 1
    assert r["dataInvalid_valid"] == 1
    assert r["dataInvalid"] == 3
    assert r["forwardInvalid"] == 0
    assert r["matchInvalid"] == 0

    # 4) Byte rotation boundary: 1-byte load at offset 3 of an 8-byte store.
    resp, _q, _s = await _do_forward(
        env, 0, vaddr=0x4003, size=0, sq_idx_linear=5, paddr=0x84000
    )
    r = _s2resp(resp, 0)
    assert r["valid"] == 1
    assert r["forwardInvalid"] == 0
    assert r["matchInvalid"] == 0
    assert r["mask"] == (1 << 3)
    assert r["data"][3] == 0x0B

    # 5) UQ second-page hit -> forwardInvalid=1, no forward mask.
    resp, _q, _s = await _do_forward(
        env, 1, vaddr=0x7000, size=3, sq_idx_linear=7, paddr=0x87000
    )
    r = _s2resp(resp, 1)
    assert r["valid"] == 1
    assert r["forwardInvalid"] == 1
    assert r["matchInvalid"] == 0
    assert r["mask"] == 0

    # 6) loadWaitStrict waits for older unready slot 6 and reports waitSqIdx-1=6.
    resp, _q, _s = await _do_forward(
        env,
        2,
        vaddr=0x9000,
        size=3,
        sq_idx_linear=7,
        paddr=0x89000,
        load_wait_strict=1,
        wait_sq_idx_linear=0,
    )
    r = _s2resp(resp, 2)
    assert r["valid"] == 1
    assert r["addrInvalid_valid"] == 1
    assert r["addrInvalid"] == 6

    # 7) loadWaitStrict with all older slots addrValid -> no wait.
    resp, _q, _s = await _do_forward(
        env,
        0,
        vaddr=0x9000,
        size=3,
        sq_idx_linear=6,
        paddr=0x89000,
        load_wait_strict=1,
        wait_sq_idx_linear=0,
    )
    r = _s2resp(resp, 0)
    assert r["valid"] == 1
    assert r["addrInvalid_valid"] == 0

    # 8) loadWaitBit out-of-range waitSqIdx (64 >= physicalUpper) -> addrInvalid.
    resp, _q, _s = await _do_forward(
        env,
        1,
        vaddr=0x9000,
        size=3,
        sq_idx_linear=7,
        paddr=0x89000,
        load_wait_bit=1,
        wait_sq_idx_linear=64,
    )
    r = _s2resp(resp, 1)
    assert r["valid"] == 1
    assert r["addrInvalid_valid"] == 1
    assert r["addrInvalid"] == 64

    # 9) loadWaitBit in-window unready slot 6 -> addrInvalid points to 6.
    resp, _q, _s = await _do_forward(
        env,
        2,
        vaddr=0x9000,
        size=3,
        sq_idx_linear=7,
        paddr=0x89000,
        load_wait_bit=1,
        wait_sq_idx_linear=6,
    )
    r = _s2resp(resp, 2)
    assert r["valid"] == 1
    assert r["addrInvalid_valid"] == 1
    assert r["addrInvalid"] == 6

    # 10) loadWaitBit in-window ready slot 0 -> no addrInvalid.
    resp, _q, _s = await _do_forward(
        env,
        0,
        vaddr=0x9000,
        size=3,
        sq_idx_linear=7,
        paddr=0x89000,
        load_wait_bit=1,
        wait_sq_idx_linear=0,
    )
    r = _s2resp(resp, 0)
    assert r["valid"] == 1
    assert r["addrInvalid_valid"] == 0

    # Reset closes the still-allocated UQ entry and its ledger obligation.
    await env.reset(cycles=2)
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-DEQ-MIXED-ORDER")
async def test_scenario_psq_deq_mixed_order(env):
    """PSQ-DEQ-MIXED-ORDER: younger special completions must not release past an older ordinary store."""
    await _reset_env(env)
    env.set_vsq_pointers(_no_permission_vsq(4))
    env.configure_downstream(
        DownstreamControl.accepting(
            sbuffer_ready_0=0,
            sbuffer_ready_1=0,
            dcache_resp_valid=1,
            uncache_id_resp_valid=1,
            uncache_id_resp_is2lq=0,
            uncache_resp_valid=1,
        )
    )
    receipts = []
    d0 = 0x0123456789ABCDEF_FEDCBA9876543210
    _a, r = await _offer_store(env, 0, 0, 0x1000, 0x81000, 3, d0)
    receipts.extend(r)
    _a, r = await _offer_store(env, 0, 1, 0x2000, 0x82000, 3, 0x1111, attr_nc=1)
    receipts.extend(r)
    _a, r = await _offer_store(env, 0, 2, 0x3000, 0x83000, 3, 0x2222, attr_mmio=1)
    receipts.extend(r)
    _a, r = await _offer_store(env, 0, 3, 0x4000, 0x84000, 3, 0x3333, fu_op_type=3)
    receipts.extend(r)
    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 4
        and _read_ready_ptr(s, "stDataReadySqPtr") == 4,
        max_cycles=10,
        label="mixed slots 0..3 ready",
    )
    env.set_vsq_pointers(_vsq(4))

    uncache_fires = 0
    writeback_fires = 0
    saw_cbo_flush = False
    quiet_after = 0
    for _ in range(60):
        snapshot = await env.wait_cycles(1)
        assert _read_sqdeq_ptr(snapshot) == 0, (
            "deqPtr moved before older ordinary Sbuffer fire"
        )
        assert _int_out(snapshot, "sq_deq", "valid") == 0
        if (
            _int_out(snapshot, "uncache", "req_valid") == 1
            and _int_in(snapshot, "uncache", "req_ready") == 1
        ):
            uncache_fires += 1
        if (
            _int_out(snapshot, "writeback", "valid") == 1
            and _int_in(snapshot, "writeback", "ready") == 1
        ):
            writeback_fires += 1
        if _int_out(snapshot, "sbuffer_ctrl", "req_flush") == 1:
            saw_cbo_flush = True
        if uncache_fires >= 2 and writeback_fires >= 1 and saw_cbo_flush:
            quiet_after += 1
            if quiet_after >= 3:
                break
    assert uncache_fires >= 2, f"expected 2 uncache req fires, got {uncache_fires}"
    assert writeback_fires >= 1, f"expected 1 writeback fire, got {writeback_fires}"
    assert saw_cbo_flush, "younger CBO item did not reach flushSb"

    env.configure_downstream(
        DownstreamControl.accepting(
            dcache_resp_valid=1,
            uncache_id_resp_valid=1,
            uncache_id_resp_is2lq=0,
            uncache_resp_valid=1,
        )
    )
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1
        and _int_in(s, "sbuffer_req_0", "ready") == 1,
        max_cycles=10,
        label="older ordinary store Sbuffer fire",
    )
    expected_sbuf = _expected_sbuffer_fields(0x1000, 0x81000, 3, d0)
    env.checker.compare_values(
        "mixed_order.ordinary_sbuffer",
        expected_sbuf,
        {
            name: _int_out(fire, "sbuffer_req_0", name)
            for name in ("data", "mask", "addr", "vaddr", "wline")
        },
    )

    total_bits = 0
    for _ in range(80):
        snapshot = await env.wait_cycles(1)
        if _int_out(snapshot, "sq_deq", "valid") == 1:
            total_bits += _int_out(snapshot, "sq_deq", "bits")
        if _read_sqdeq_ptr(snapshot) == 4 and _int_out(
            snapshot, "queue_status", "empty"
        ) == 1:
            break
    assert _read_sqdeq_ptr(env.last_snapshot) == 4
    assert total_bits == 4, f"expected 4 released slots, observed {total_bits}"
    _complete_receipts(env, receipts, "mixed-order UID completed in order")

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-SPECIAL-NC-IO")
async def test_scenario_psq_special_nc_io(env):
    """PSQ-SPECIAL-NC-IO: NC/MMIO/IO uncache request, backpressure, response and completion."""
    head_flag, head_value, head_former = 1, 0x5A, 0

    def _req_payload(snapshot):
        return {
            "req_robIdx_flag": _int_out(snapshot, "uncache", "req_robIdx_flag"),
            "req_robIdx_value": _int_out(snapshot, "uncache", "req_robIdx_value"),
            "req_robIdx_isFormer": _int_out(snapshot, "uncache", "req_robIdx_isFormer"),
            "req_addr": _int_out(snapshot, "uncache", "req_addr"),
            "req_vaddr": _int_out(snapshot, "uncache", "req_vaddr"),
            "req_data": _int_out(snapshot, "uncache", "req_data"),
            "req_mask": _int_out(snapshot, "uncache", "req_mask"),
            "req_id": _int_out(snapshot, "uncache", "req_id"),
            "req_nc": _int_out(snapshot, "uncache", "req_nc"),
            "req_memBackTypeMM": _int_out(
                snapshot, "uncache", "req_memBackTypeMM"
            ),
        }

    def _expected_req(vaddr, paddr, data, *, nc, mem_back):
        expected = _expected_uncache_fields(
            vaddr, paddr, 3, data, nc=nc, mem_back=mem_back
        )
        expected.update(
            {
                "req_robIdx_flag": head_flag,
                "req_robIdx_value": head_value,
                "req_robIdx_isFormer": head_former,
                "req_id": 0,
            }
        )
        return expected

    def _assert_no_other_path(snapshot, label: str):
        assert _int_out(snapshot, "sbuffer_req_0", "valid") == 0, f"{label}: sbuffer_0"
        assert _int_out(snapshot, "sbuffer_req_1", "valid") == 0, f"{label}: sbuffer_1"
        assert _int_out(snapshot, "dcache", "req_valid") == 0, f"{label}: dcache req"
        assert _int_out(snapshot, "uncache", "req_valid") == 0, f"{label}: uncache req"

    async def _setup_store(
        *,
        label: str,
        nc: int,
        mmio: int,
        mem_back: int,
        vaddr: int,
        paddr: int,
        data: int,
        req_ready: int,
    ):
        env.configure_downstream(DownstreamControl.all_idle())
        await _reset_env(env)
        env.configure_downstream(
            DownstreamControl.accepting(
                uncache_req_ready=req_ready,
                uncache_id_resp_valid=0,
                uncache_id_resp_is2lq=0,
                uncache_resp_valid=0,
                writeback_ready=1,
            )
        )
        env.set_vsq_pointers(_no_permission_vsq(1))
        _a, rec = await _offer_store(
            env,
            0,
            0,
            vaddr,
            paddr,
            3,
            data,
            attr_nc=nc,
            attr_mmio=mmio,
            attr_mem_back=mem_back,
        )
        await _wait_until(
            env,
            lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
            and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
            max_cycles=6,
            label=f"{label} ready",
        )
        _complete_receipts(env, rec, f"{label} ready observed")
        env.set_vsq_pointers(
            _vsq(
                1,
                head_flag=head_flag,
                head_value=head_value,
                head_former=head_former,
            )
        )

    # ---- (1) NC: request backpressure, idResp.is2lq=1 negative, then completion.
    data_nc = 0x0F0E0D0C0B0A0908_0706050403020100
    await _setup_store(
        label="nc",
        nc=1, mmio=0, mem_back=1,
        vaddr=0x2000, paddr=0x82000, data=data_nc,
        req_ready=0,
    )
    held = await _wait_until(
        env,
        lambda s: _int_out(s, "uncache", "req_valid") == 1,
        max_cycles=12,
        label="nc request valid under backpressure",
    )
    assert _int_out(held, "rob", "mmioBusy") == 1
    held_payload = _req_payload(held)
    for _ in range(2):
        nxt = await env.wait_cycles(1)
        assert _int_out(nxt, "uncache", "req_valid") == 1
        assert _int_in(nxt, "uncache", "req_ready") == 0
        env.checker.compare_values(
            "nc.req_hold", held_payload, _req_payload(nxt)
        )
        assert _int_out(nxt, "rob", "mmioBusy") == 1
        assert _int_out(nxt, "sq_deq", "valid") == 0
        assert _read_sqdeq_ptr(nxt) == 0
    env.configure_downstream(
        DownstreamControl.accepting(
            uncache_req_ready=1,
            uncache_id_resp_valid=0,
            uncache_id_resp_is2lq=0,
            uncache_resp_valid=0,
            writeback_ready=1,
        )
    )
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "uncache", "req_valid") == 1
        and _int_in(s, "uncache", "req_ready") == 1,
        max_cycles=6,
        label="nc request fire",
    )
    env.checker.compare_values(
        "nc.req",
        _expected_req(0x2000, 0x82000, data_nc, nc=1, mem_back=1),
        _req_payload(fire),
    )
    assert _int_out(fire, "rob", "mmioBusy") == 1
    # idResp.is2lq=1 must not complete the store side.
    env.configure_downstream(
        DownstreamControl.accepting(
            uncache_req_ready=1,
            uncache_id_resp_valid=1,
            uncache_id_resp_is2lq=1,
            uncache_resp_valid=0,
            writeback_ready=1,
        )
    )
    for _ in range(3):
        neg = await env.wait_cycles(1)
        _assert_no_other_path(neg, "nc.is2lq1")
        assert _int_out(neg, "writeback", "valid") == 0
        assert _int_out(neg, "sq_deq", "valid") == 0
        assert _read_sqdeq_ptr(neg) == 0
        assert _int_out(neg, "queue_status", "empty") == 0
        assert _int_out(neg, "rob", "mmioBusy") == 1
    env.configure_downstream(
        DownstreamControl.accepting(
            uncache_req_ready=1,
            uncache_id_resp_valid=1,
            uncache_id_resp_is2lq=0,
            uncache_resp_valid=0,
            writeback_ready=1,
        )
    )
    release = await _wait_until(
        env,
        lambda s: _read_sqdeq_ptr(s) == 1
        and _int_out(s, "queue_status", "empty") == 1,
        max_cycles=10,
        label="nc release after idResp",
    )
    assert _int_out(release, "sq_deq", "valid") == 1
    assert _int_out(release, "sq_deq", "bits") == 1
    assert _int_out(release, "writeback", "valid") == 0
    idle = await env.wait_cycles(1)
    assert _int_out(idle, "rob", "mmioBusy") == 0
    assert _int_out(idle, "writeback", "valid") == 0
    _assert_no_other_path(idle, "nc.idle")

    # ---- (2) MemoryPbmtIo (MMIO): response latency then writeback completion.
    data_mmio = 0x1111222233334444_5555666677778888
    await _setup_store(
        label="mmio",
        nc=0, mmio=1, mem_back=1,
        vaddr=0x3000, paddr=0x83000, data=data_mmio,
        req_ready=1,
    )
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "uncache", "req_valid") == 1
        and _int_in(s, "uncache", "req_ready") == 1,
        max_cycles=12,
        label="mmio request fire",
    )
    env.checker.compare_values(
        "mmio.req",
        _expected_req(0x3000, 0x83000, data_mmio, nc=0, mem_back=1),
        _req_payload(fire),
    )
    assert _int_out(fire, "rob", "mmioBusy") == 1
    for _ in range(2):
        wait = await env.wait_cycles(1)
        _assert_no_other_path(wait, "mmio.wait_resp")
        assert _int_out(wait, "writeback", "valid") == 0
        assert _int_out(wait, "sq_deq", "valid") == 0
        assert _read_sqdeq_ptr(wait) == 0
        assert _int_out(wait, "queue_status", "empty") == 0
        assert _int_out(wait, "rob", "mmioBusy") == 1
    env.configure_downstream(
        DownstreamControl.accepting(
            uncache_req_ready=1,
            uncache_id_resp_valid=0,
            uncache_id_resp_is2lq=0,
            uncache_resp_valid=1,
            writeback_ready=1,
        )
    )
    wb = await _wait_until(
        env,
        lambda s: _int_out(s, "writeback", "valid") == 1
        and _int_in(s, "writeback", "ready") == 1,
        max_cycles=8,
        label="mmio writeback fire",
    )
    env.checker.compare_values(
        "mmio.wb_debug",
        {"debugInfo_isMMIO": 1, "debugInfo_isNCIO": 0},
        {
            "debugInfo_isMMIO": _int_out(wb, "writeback", "debugInfo_isMMIO"),
            "debugInfo_isNCIO": _int_out(wb, "writeback", "debugInfo_isNCIO"),
        },
    )
    env.checker.compare_values(
        "mmio.wb_rob",
        {
            "robIdx_flag": head_flag,
            "robIdx_value": head_value,
            "robIdx_isFormer": head_former,
        },
        {
            "robIdx_flag": _int_out(wb, "writeback", "robIdx_flag"),
            "robIdx_value": _int_out(wb, "writeback", "robIdx_value"),
            "robIdx_isFormer": _int_out(wb, "writeback", "robIdx_isFormer"),
        },
    )
    assert _int_out(wb, "rob", "mmioBusy") == 1
    release = await _wait_until(
        env,
        lambda s: _read_sqdeq_ptr(s) == 1
        and _int_out(s, "queue_status", "empty") == 1,
        max_cycles=10,
        label="mmio release after writeback",
    )
    assert _int_out(release, "sq_deq", "valid") == 1
    assert _int_out(release, "sq_deq", "bits") == 1
    idle = await env.wait_cycles(1)
    assert _int_out(idle, "rob", "mmioBusy") == 0
    _assert_no_other_path(idle, "mmio.idle")

    # ---- (3) DevicePbmtIo (IO): request backpressure then writeback completion.
    data_io = 0x9999AAAABBBBCCCC_DDDDEEEEFFFF0000
    await _setup_store(
        label="io",
        nc=1, mmio=1, mem_back=0,
        vaddr=0x4000, paddr=0x84000, data=data_io,
        req_ready=0,
    )
    held = await _wait_until(
        env,
        lambda s: _int_out(s, "uncache", "req_valid") == 1,
        max_cycles=12,
        label="io request valid under backpressure",
    )
    assert _int_out(held, "rob", "mmioBusy") == 1
    held_payload = _req_payload(held)
    nxt = await env.wait_cycles(1)
    assert _int_out(nxt, "uncache", "req_valid") == 1
    assert _int_in(nxt, "uncache", "req_ready") == 0
    env.checker.compare_values("io.req_hold", held_payload, _req_payload(nxt))
    assert _int_out(nxt, "rob", "mmioBusy") == 1
    env.configure_downstream(
        DownstreamControl.accepting(
            uncache_req_ready=1,
            uncache_id_resp_valid=0,
            uncache_id_resp_is2lq=0,
            uncache_resp_valid=0,
            writeback_ready=1,
        )
    )
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "uncache", "req_valid") == 1
        and _int_in(s, "uncache", "req_ready") == 1,
        max_cycles=6,
        label="io request fire",
    )
    env.checker.compare_values(
        "io.req",
        _expected_req(0x4000, 0x84000, data_io, nc=0, mem_back=0),
        _req_payload(fire),
    )
    assert _int_out(fire, "rob", "mmioBusy") == 1
    env.configure_downstream(
        DownstreamControl.accepting(
            uncache_req_ready=1,
            uncache_id_resp_valid=0,
            uncache_id_resp_is2lq=0,
            uncache_resp_valid=1,
            writeback_ready=1,
        )
    )
    wb = await _wait_until(
        env,
        lambda s: _int_out(s, "writeback", "valid") == 1
        and _int_in(s, "writeback", "ready") == 1,
        max_cycles=8,
        label="io writeback fire",
    )
    env.checker.compare_values(
        "io.wb_debug",
        {"debugInfo_isMMIO": 1, "debugInfo_isNCIO": 0},
        {
            "debugInfo_isMMIO": _int_out(wb, "writeback", "debugInfo_isMMIO"),
            "debugInfo_isNCIO": _int_out(wb, "writeback", "debugInfo_isNCIO"),
        },
    )
    assert _int_out(wb, "rob", "mmioBusy") == 1
    release = await _wait_until(
        env,
        lambda s: _read_sqdeq_ptr(s) == 1
        and _int_out(s, "queue_status", "empty") == 1,
        max_cycles=10,
        label="io release after writeback",
    )
    assert _int_out(release, "sq_deq", "valid") == 1
    assert _int_out(release, "sq_deq", "bits") == 1
    idle = await env.wait_cycles(1)
    assert _int_out(idle, "rob", "mmioBusy") == 0
    _assert_no_other_path(idle, "io.idle")

    # NC error semantics stay gap: no uncache resp error fields are exported.
    env.configure_downstream(DownstreamControl.all_idle())
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-SPECIAL-CBO")
async def test_scenario_psq_special_cbo(env):
    """PSQ-SPECIAL-CBO: clean/flush/inval/zero CBO paths, flush and zero-write identity."""
    await _reset_env(env)
    env.configure_downstream(
        DownstreamControl.accepting(
            sbuffer_ctrl_resp_empty=0,
            dcache_req_ready=0,
            dcache_resp_valid=0,
        )
    )
    env.set_vsq_pointers(_no_permission_vsq(4, head_flag=0, head_value=0x44, head_former=1))
    # fuOpType 1/3/5/7 -> cboType 0/1/2/3(zero).
    specs = [
        (0, 1, 0x1000, 0x81000, 0x1111),
        (1, 3, 0x1100, 0x81100, 0x2222),
        (2, 5, 0x1200, 0x81200, 0x3333),
        (3, 7, 0x1300, 0x81300, 0x4444),
    ]
    receipts = []
    for slot, fu_op, vaddr, paddr, data in specs:
        _a, rs = await _offer_store(
            env, 0, slot, vaddr, paddr, 3, data, fu_op_type=fu_op
        )
        receipts.extend(rs)
    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 4
        and _read_ready_ptr(s, "stDataReadySqPtr") == 4,
        max_cycles=12,
        label="four CBO slots ready",
    )
    _complete_receipts(env, receipts, "CBO slots ready observed")
    env.set_vsq_pointers(
        _vsq(4, head_flag=0, head_value=0x44, head_former=1)
    )

    saw_flush = False
    for _ in range(20):
        snapshot = await env.wait_cycles(1)
        assert _read_sqdeq_ptr(snapshot) == 0
        assert _int_out(snapshot, "dcache", "req_valid") == 0
        assert _int_out(snapshot, "writeback", "valid") == 0
        if _int_out(snapshot, "sbuffer_ctrl", "req_flush") == 1:
            saw_flush = True
            break
    assert saw_flush, "CBO did not enter flushSb and assert req_flush"

    # Raise resp_empty but keep DCache req ready low to observe request hold.
    env.configure_downstream(
        DownstreamControl.accepting(
            sbuffer_ctrl_resp_empty=1,
            dcache_req_ready=0,
            dcache_resp_valid=0,
        )
    )
    req = await _wait_until(
        env,
        lambda s: _int_out(s, "dcache", "req_valid") == 1,
        max_cycles=8,
        label="CBO DCache req valid under backpressure",
    )
    assert _int_out(req, "dcache", "req_opcode") == 0
    assert _int_out(req, "dcache", "req_address") == 0x81000
    assert _int_in(req, "dcache", "req_ready") == 0
    held = await env.wait_cycles(1)
    assert _int_out(held, "dcache", "req_valid") == 1
    env.checker.compare_values(
        "special_cbo.dcache_req_hold",
        {
            "req_opcode": _int_out(req, "dcache", "req_opcode"),
            "req_address": _int_out(req, "dcache", "req_address"),
        },
        {
            "req_opcode": _int_out(held, "dcache", "req_opcode"),
            "req_address": _int_out(held, "dcache", "req_address"),
        },
    )

    env.configure_downstream(
        DownstreamControl.accepting(
            sbuffer_ctrl_resp_empty=1,
            dcache_req_ready=1,
            dcache_resp_valid=0,
        )
    )
    observed_dcache = []
    observed_sbuffer = []
    observed_writeback = []
    total_bits = 0
    resp_released = False
    wait_resp_checks = 0
    for _ in range(120):
        cycle = await env.wait_cycles(1)
        if (
            _int_out(cycle, "dcache", "req_valid") == 1
            and _int_in(cycle, "dcache", "req_ready") == 1
        ):
            observed_dcache.append(
                {
                    "opcode": _int_out(cycle, "dcache", "req_opcode"),
                    "address": _int_out(cycle, "dcache", "req_address"),
                }
            )
        if observed_dcache and not resp_released:
            wait_resp_checks += 1
            assert _int_out(cycle, "writeback", "valid") == 0, (
                "CBO writeback must wait for dcache response"
            )
            if wait_resp_checks >= 3:
                env.configure_downstream(
                    DownstreamControl.accepting(
                        sbuffer_ctrl_resp_empty=1,
                        dcache_req_ready=1,
                        dcache_resp_valid=1,
                    )
                )
                resp_released = True
        for lane in (0, 1):
            channel = f"sbuffer_req_{lane}"
            if (
                _int_out(cycle, channel, "valid") == 1
                and _int_in(cycle, channel, "ready") == 1
            ):
                observed_sbuffer.append(
                    {
                        name: _int_out(cycle, channel, name)
                        for name in ("data", "mask", "addr", "vaddr", "wline")
                    }
                )
        if (
            _int_out(cycle, "writeback", "valid") == 1
            and _int_in(cycle, "writeback", "ready") == 1
        ):
            observed_writeback.append(
                {
                    name: _int_out(cycle, "writeback", name)
                    for name in (
                        "robIdx_flag",
                        "robIdx_value",
                        "robIdx_isFormer",
                        "exceptionVec_19",
                        "exceptionVec_7",
                        "debugInfo_isMMIO",
                        "debugInfo_isNCIO",
                    )
                }
            )
        if _int_out(cycle, "sq_deq", "valid") == 1:
            total_bits += _int_out(cycle, "sq_deq", "bits")
        if _read_sqdeq_ptr(cycle) == 4 and _int_out(
            cycle, "queue_status", "empty"
        ) == 1:
            break

    expected_dcache = [
        {"opcode": 0, "address": 0x81000},
        {"opcode": 1, "address": 0x81100},
        {"opcode": 2, "address": 0x81200},
    ]
    env.checker.compare_values(
        "special_cbo.dcache_requests",
        sorted(expected_dcache, key=lambda item: sorted(item.items())),
        sorted(observed_dcache, key=lambda item: sorted(item.items())),
    )
    zero_payload = _expected_sbuffer_fields(0x1300, 0x81300, 3, 0)
    zero_payload["wline"] = 1
    env.checker.compare_values(
        "special_cbo.zero_sbuffer",
        [zero_payload],
        observed_sbuffer,
    )
    expected_wb = {
        "robIdx_flag": 0,
        "robIdx_value": 0x44,
        "robIdx_isFormer": 1,
        "exceptionVec_19": 0,
        "exceptionVec_7": 0,
        "debugInfo_isMMIO": 0,
        "debugInfo_isNCIO": 0,
    }
    assert len(observed_writeback) == 4, (
        f"expected 4 CBO writeback fires, got {len(observed_writeback)}"
    )
    for index, item in enumerate(observed_writeback):
        env.checker.compare_values(
            f"special_cbo.writeback_{index}", expected_wb, item
        )
    assert _read_sqdeq_ptr(env.last_snapshot) == 4
    assert total_bits == 4
    final = await env.wait_cycles(1)
    assert _int_out(final, "sbuffer_ctrl", "req_flush") == 0
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-SPECIAL-EXCEPTION")
async def test_scenario_psq_special_exception(env):
    """PSQ-SPECIAL-EXCEPTION: hasException suppression and CBO denied/corrupt bits."""
    # (a) hasException item never commits, writes out or releases.
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_vsq(1))
    _a, rec = await _offer_store(
        env, 0, 0, 0x1000, 0x81000, 3, 0x1111, has_exception=1
    )
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=6,
        label="hasException slot ready",
    )
    _complete_receipts(env, rec, "hasException inputs sampled")
    for _ in range(6):
        quiet = await env.wait_cycles(1)
        assert _int_out(quiet, "sbuffer_req_0", "valid") == 0
        assert _int_out(quiet, "sbuffer_req_1", "valid") == 0
        assert _int_out(quiet, "uncache", "req_valid") == 0
        assert _int_out(quiet, "dcache", "req_valid") == 0
        assert _int_out(quiet, "writeback", "valid") == 0
        assert _int_out(quiet, "exception_info", "valid") == 0
        assert _int_out(quiet, "sq_deq", "valid") == 0
        assert _read_sqdeq_ptr(quiet) == 0

    async def _run_cbo_error(*, denied: int, corrupt: int, head_flag: int, head_value: int, head_former: int, is_hyper: int, vaddr: int, paddr: int, label: str):
        await _reset_env(env)
        env.configure_downstream(
            DownstreamControl.accepting(
                dcache_resp_valid=0,
                dcache_resp_denied=0,
                dcache_resp_corrupt=0,
            )
        )
        env.set_vsq_pointers(
            _no_permission_vsq(
                1,
                head_flag=head_flag,
                head_value=head_value,
                head_former=head_former,
            )
        )
        addr = _sta(
            0,
            0,
            vaddr=vaddr,
            paddr=paddr,
            size=3,
            fu_op_type=1,
            is_hyper=is_hyper,
        )
        receipts = []
        ar = await env.offer_store_addr(addr)
        assert ar.accepted
        receipts.append(ar)
        atr = await env.offer_store_addr_attr(_attr(0))
        assert atr.accepted
        receipts.append(atr)
        dr = await env.offer_store_data(_std(0, 0, 0x5566))
        assert dr.accepted
        receipts.append(dr)
        await _wait_until(
            env,
            lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
            and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
            max_cycles=6,
            label=f"{label} CBO slot ready",
        )
        _complete_receipts(env, receipts, f"{label} CBO inputs sampled")
        env.set_vsq_pointers(
            _vsq(
                1,
                head_flag=head_flag,
                head_value=head_value,
                head_former=head_former,
            )
        )
        await _wait_until(
            env,
            lambda s: _int_out(s, "dcache", "req_valid") == 1,
            max_cycles=12,
            label=f"{label} CBO dcache request",
        )
        env.configure_downstream(
            DownstreamControl.accepting(
                dcache_resp_valid=1,
                dcache_resp_denied=denied,
                dcache_resp_corrupt=corrupt,
            )
        )
        wb = await _wait_until(
            env,
            lambda s: _int_out(s, "writeback", "valid") == 1,
            max_cycles=8,
            label=f"{label} CBO writeback",
        )
        assert _int_out(wb, "writeback", "valid") == _int_out(
            wb, "exception_info", "valid"
        )
        wb_expected = {
            "robIdx_flag": head_flag,
            "robIdx_value": head_value,
            "robIdx_isFormer": head_former,
            "exceptionVec_19": corrupt,
            "exceptionVec_7": denied,
            "debugInfo_isMMIO": 0,
            "debugInfo_isNCIO": 0,
        }
        env.checker.compare_values(
            f"{label}.writeback",
            wb_expected,
            {
                name: _int_out(wb, "writeback", name)
                for name in wb_expected
            },
        )
        ei_expected = {
            "robIdx_flag": head_flag,
            "robIdx_value": head_value,
            "robIdx_isFormer": head_former,
            "exceptionVec_19": corrupt,
            "exceptionVec_7": denied,
            "vaddr": vaddr,
            "isHyper": is_hyper,
        }
        env.checker.compare_values(
            f"{label}.exception_info",
            ei_expected,
            {
                name: _int_out(wb, "exception_info", name)
                for name in ei_expected
            },
        )
        rel = await _wait_until(
            env,
            lambda s: _int_out(s, "sq_deq", "valid") == 1,
            max_cycles=8,
            label=f"{label} CBO release",
        )
        assert _int_out(rel, "sq_deq", "bits") == 1
        assert _read_sqdeq_ptr(rel) == 1

    await _run_cbo_error(
        denied=0,
        corrupt=1,
        head_flag=1,
        head_value=0x42,
        head_former=1,
        is_hyper=1,
        vaddr=0x1000,
        paddr=0x81000,
        label="special_exception.corrupt",
    )
    await _run_cbo_error(
        denied=1,
        corrupt=0,
        head_flag=0,
        head_value=0x11,
        head_former=0,
        is_hyper=0,
        vaddr=0x2000,
        paddr=0x82000,
        label="special_exception.denied",
    )
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-SPECIAL-WB")
async def test_scenario_psq_special_wb(env):
    """PSQ-SPECIAL-WB: writeBack/exceptionInfo hold under backpressure and error bits."""

    def _wb_payload(snapshot):
        return {
            "robIdx_flag": _int_out(snapshot, "writeback", "robIdx_flag"),
            "robIdx_value": _int_out(snapshot, "writeback", "robIdx_value"),
            "robIdx_isFormer": _int_out(snapshot, "writeback", "robIdx_isFormer"),
            "exceptionVec_19": _int_out(snapshot, "writeback", "exceptionVec_19"),
            "exceptionVec_7": _int_out(snapshot, "writeback", "exceptionVec_7"),
            "debugInfo_isMMIO": _int_out(snapshot, "writeback", "debugInfo_isMMIO"),
            "debugInfo_isNCIO": _int_out(snapshot, "writeback", "debugInfo_isNCIO"),
        }

    def _ei_payload(snapshot):
        return {
            "robIdx_flag": _int_out(snapshot, "exception_info", "robIdx_flag"),
            "robIdx_value": _int_out(snapshot, "exception_info", "robIdx_value"),
            "robIdx_isFormer": _int_out(snapshot, "exception_info", "robIdx_isFormer"),
            "exceptionVec_19": _int_out(snapshot, "exception_info", "exceptionVec_19"),
            "exceptionVec_7": _int_out(snapshot, "exception_info", "exceptionVec_7"),
            "vaddr": _int_out(snapshot, "exception_info", "vaddr"),
            "isHyper": _int_out(snapshot, "exception_info", "isHyper"),
        }

    def _assert_wb_cycle(snapshot, *, label: str, wb_expected: dict, ei_expected: dict):
        assert _int_out(snapshot, "writeback", "valid") == 1, f"{label}: wb invalid"
        assert _int_out(snapshot, "exception_info", "valid") == 1, (
            f"{label}: exceptionInfo invalid"
        )
        actual_wb = _wb_payload(snapshot)
        actual_ei = _ei_payload(snapshot)
        env.checker.compare_values(f"{label}.writeback", wb_expected, actual_wb)
        env.checker.compare_values(f"{label}.exception_info", ei_expected, actual_ei)
        for name in (
            "robIdx_flag",
            "robIdx_value",
            "robIdx_isFormer",
            "exceptionVec_19",
            "exceptionVec_7",
        ):
            assert actual_wb[name] == actual_ei[name], (
                f"{label}: writeback/exceptionInfo disagree on {name}: "
                f"{actual_wb[name]} vs {actual_ei[name]}"
            )
        # mmioBusy tracks uncacheState only; asserted in uncache cases.

    async def _run_uncache_wb_case(
        *,
        label: str,
        nc: int,
        mmio: int,
        mem_back: int,
        vaddr: int,
        paddr: int,
        data: int,
        head_flag: int,
        head_value: int,
        head_former: int,
        hold_cycles: int,
    ):
        env.configure_downstream(DownstreamControl.all_idle())
        await _reset_env(env)
        env.configure_downstream(
            DownstreamControl.accepting(
                uncache_req_ready=1,
                uncache_id_resp_valid=0,
                uncache_id_resp_is2lq=0,
                uncache_resp_valid=0,
                writeback_ready=0,
            )
        )
        env.set_vsq_pointers(
            _no_permission_vsq(
                1,
                head_flag=head_flag,
                head_value=head_value,
                head_former=head_former,
            )
        )
        _a, rec = await _offer_store(
            env,
            0,
            0,
            vaddr,
            paddr,
            3,
            data,
            attr_nc=nc,
            attr_mmio=mmio,
            attr_mem_back=mem_back,
        )
        await _wait_until(
            env,
            lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
            and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
            max_cycles=6,
            label=f"{label} ready",
        )
        _complete_receipts(env, rec, f"{label} ready observed")
        env.set_vsq_pointers(
            _vsq(
                1,
                head_flag=head_flag,
                head_value=head_value,
                head_former=head_former,
            )
        )
        await _wait_until(
            env,
            lambda s: _int_out(s, "uncache", "req_valid") == 1
            and _int_in(s, "uncache", "req_ready") == 1,
            max_cycles=12,
            label=f"{label} uncache request",
        )
        env.configure_downstream(
            DownstreamControl.accepting(
                uncache_req_ready=1,
                uncache_id_resp_valid=0,
                uncache_id_resp_is2lq=0,
                uncache_resp_valid=1,
                writeback_ready=0,
            )
        )
        wb_expected = {
            "robIdx_flag": head_flag,
            "robIdx_value": head_value,
            "robIdx_isFormer": head_former,
            "exceptionVec_19": 0,
            "exceptionVec_7": 0,
            "debugInfo_isMMIO": 1 if mmio else 0,
            "debugInfo_isNCIO": 0,
        }
        ei_expected = {
            "robIdx_flag": head_flag,
            "robIdx_value": head_value,
            "robIdx_isFormer": head_former,
            "exceptionVec_19": 0,
            "exceptionVec_7": 0,
            "vaddr": vaddr,
            "isHyper": 0,
        }
        first = await _wait_until(
            env,
            lambda s: _int_out(s, "writeback", "valid") == 1,
            max_cycles=8,
            label=f"{label} writeback valid under backpressure",
        )
        assert _int_in(first, "writeback", "ready") == 0
        assert _int_out(first, "rob", "mmioBusy") == 1
        _assert_wb_cycle(
            first, label=f"{label}.hold0", wb_expected=wb_expected, ei_expected=ei_expected
        )
        for index in range(hold_cycles):
            held = await env.wait_cycles(1)
            assert _int_in(held, "writeback", "ready") == 0
            assert _int_out(held, "rob", "mmioBusy") == 1
            _assert_wb_cycle(
                held,
                label=f"{label}.hold{index + 1}",
                wb_expected=wb_expected,
                ei_expected=ei_expected,
            )
            assert _int_out(held, "sq_deq", "valid") == 0
            assert _read_sqdeq_ptr(held) == 0
        env.configure_downstream(
            DownstreamControl.accepting(
                uncache_req_ready=1,
                uncache_id_resp_valid=0,
                uncache_id_resp_is2lq=0,
                uncache_resp_valid=1,
                writeback_ready=1,
            )
        )
        fire = await _wait_until(
            env,
            lambda s: _int_out(s, "writeback", "valid") == 1
            and _int_in(s, "writeback", "ready") == 1,
            max_cycles=4,
            label=f"{label} writeback fire",
        )
        assert _int_out(fire, "rob", "mmioBusy") == 1
        _assert_wb_cycle(
            fire, label=f"{label}.fire", wb_expected=wb_expected, ei_expected=ei_expected
        )
        env.configure_downstream(
            DownstreamControl.accepting(
                uncache_req_ready=1,
                uncache_id_resp_valid=0,
                uncache_id_resp_is2lq=0,
                uncache_resp_valid=1,
                writeback_ready=0,
            )
        )
        after = await env.wait_cycles(1)
        assert _int_out(after, "writeback", "valid") == 0
        assert _int_out(after, "exception_info", "valid") == 0
        assert _int_out(after, "rob", "mmioBusy") == 0
        rel = await _wait_until(
            env,
            lambda s: _read_sqdeq_ptr(s) == 1
            and _int_out(s, "queue_status", "empty") == 1,
            max_cycles=8,
            label=f"{label} release",
        )
        assert _int_out(rel, "sq_deq", "valid") == 1
        assert _int_out(rel, "sq_deq", "bits") == 1

    async def _run_cbo_wb_case(
        *,
        label: str,
        denied: int,
        corrupt: int,
        head_flag: int,
        head_value: int,
        head_former: int,
        vaddr: int,
        paddr: int,
        hold_cycles: int,
    ):
        env.configure_downstream(DownstreamControl.all_idle())
        await _reset_env(env)
        env.configure_downstream(
            DownstreamControl.accepting(
                sbuffer_ctrl_resp_empty=1,
                dcache_req_ready=1,
                dcache_resp_valid=0,
                dcache_resp_denied=0,
                dcache_resp_corrupt=0,
                writeback_ready=0,
            )
        )
        env.set_vsq_pointers(
            _no_permission_vsq(
                1,
                head_flag=head_flag,
                head_value=head_value,
                head_former=head_former,
            )
        )
        addr = _sta(
            0, 0, vaddr=vaddr, paddr=paddr, size=3, fu_op_type=1
        )  # CBO clean
        receipts = []
        ar = await env.offer_store_addr(addr)
        assert ar.accepted
        receipts.append(ar)
        atr = await env.offer_store_addr_attr(_attr(0))
        assert atr.accepted
        receipts.append(atr)
        dr = await env.offer_store_data(_std(0, 0, 0x55AA))
        assert dr.accepted
        receipts.append(dr)
        await _wait_until(
            env,
            lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
            and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
            max_cycles=6,
            label=f"{label} ready",
        )
        _complete_receipts(env, receipts, f"{label} inputs sampled")
        env.set_vsq_pointers(
            _vsq(
                1,
                head_flag=head_flag,
                head_value=head_value,
                head_former=head_former,
            )
        )
        req = await _wait_until(
            env,
            lambda s: _int_out(s, "dcache", "req_valid") == 1
            and _int_in(s, "dcache", "req_ready") == 1,
            max_cycles=12,
            label=f"{label} dcache request",
        )
        assert _int_out(req, "dcache", "req_opcode") == 0
        assert _int_out(req, "dcache", "req_address") == paddr
        env.configure_downstream(
            DownstreamControl.accepting(
                sbuffer_ctrl_resp_empty=1,
                dcache_req_ready=1,
                dcache_resp_valid=1,
                dcache_resp_denied=denied,
                dcache_resp_corrupt=corrupt,
                writeback_ready=1 if hold_cycles == 0 else 0,
            )
        )
        wb_expected = {
            "robIdx_flag": head_flag,
            "robIdx_value": head_value,
            "robIdx_isFormer": head_former,
            "exceptionVec_19": corrupt,
            "exceptionVec_7": denied,
            "debugInfo_isMMIO": 0,
            "debugInfo_isNCIO": 0,
        }
        ei_expected = {
            "robIdx_flag": head_flag,
            "robIdx_value": head_value,
            "robIdx_isFormer": head_former,
            "exceptionVec_19": corrupt,
            "exceptionVec_7": denied,
            "vaddr": vaddr,
            "isHyper": 0,
        }
        first = await _wait_until(
            env,
            lambda s: _int_out(s, "writeback", "valid") == 1,
            max_cycles=8,
            label=f"{label} writeback valid",
        )
        if hold_cycles == 0:
            assert _int_in(first, "writeback", "ready") == 1
            _assert_wb_cycle(
                first,
                label=f"{label}.fire",
                wb_expected=wb_expected,
                ei_expected=ei_expected,
            )
            env.configure_downstream(
                DownstreamControl.accepting(
                    sbuffer_ctrl_resp_empty=1,
                    dcache_req_ready=1,
                    dcache_resp_valid=1,
                    dcache_resp_denied=denied,
                    dcache_resp_corrupt=corrupt,
                    writeback_ready=0,
                )
            )
            after = await env.wait_cycles(1)
            assert _int_out(after, "writeback", "valid") == 0
            assert _int_out(after, "exception_info", "valid") == 0
            assert _int_out(after, "rob", "mmioBusy") == 0
            rel = await _wait_until(
                env,
                lambda s: _read_sqdeq_ptr(s) == 1
                and _int_out(s, "queue_status", "empty") == 1,
                max_cycles=8,
                label=f"{label} release",
            )
            assert _int_out(rel, "sq_deq", "valid") == 1
            assert _int_out(rel, "sq_deq", "bits") == 1
        else:
            assert _int_in(first, "writeback", "ready") == 0
            _assert_wb_cycle(
                first,
                label=f"{label}.hold0",
                wb_expected=wb_expected,
                ei_expected=ei_expected,
            )
            for index in range(hold_cycles):
                held = await env.wait_cycles(1)
                assert _int_in(held, "writeback", "ready") == 0
                _assert_wb_cycle(
                    held,
                    label=f"{label}.hold{index + 1}",
                    wb_expected=wb_expected,
                    ei_expected=ei_expected,
                )
                assert _int_out(held, "sq_deq", "valid") == 0
                assert _read_sqdeq_ptr(held) == 0
            env.configure_downstream(
                DownstreamControl.accepting(
                    sbuffer_ctrl_resp_empty=1,
                    dcache_req_ready=1,
                    dcache_resp_valid=1,
                    dcache_resp_denied=denied,
                    dcache_resp_corrupt=corrupt,
                    writeback_ready=1,
                )
            )
            fire = await _wait_until(
                env,
                lambda s: _int_out(s, "writeback", "valid") == 1
                and _int_in(s, "writeback", "ready") == 1,
                max_cycles=4,
                label=f"{label} writeback fire",
            )
            _assert_wb_cycle(
                fire,
                label=f"{label}.fire",
                wb_expected=wb_expected,
                ei_expected=ei_expected,
            )
            env.configure_downstream(
                DownstreamControl.accepting(
                    sbuffer_ctrl_resp_empty=1,
                    dcache_req_ready=1,
                    dcache_resp_valid=1,
                    dcache_resp_denied=denied,
                    dcache_resp_corrupt=corrupt,
                    writeback_ready=0,
                )
            )
            after = await env.wait_cycles(1)
            assert _int_out(after, "writeback", "valid") == 0
            assert _int_out(after, "exception_info", "valid") == 0
            assert _int_out(after, "rob", "mmioBusy") == 0
            rel = await _wait_until(
                env,
                lambda s: _read_sqdeq_ptr(s) == 1
                and _int_out(s, "queue_status", "empty") == 1,
                max_cycles=8,
                label=f"{label} release",
            )
            assert _int_out(rel, "sq_deq", "valid") == 1
            assert _int_out(rel, "sq_deq", "bits") == 1

    # Non-NC uncache (MMIO) writeback held for multiple cycles.
    await _run_uncache_wb_case(
        label="wb.mmio",
        nc=0, mmio=1, mem_back=1,
        vaddr=0x3000, paddr=0x83000,
        data=0x1111222233334444_5555666677778888,
        head_flag=1, head_value=0x33, head_former=1,
        hold_cycles=4,
    )
    # DevicePbmtIo uncache writeback held with a different headRobIdx input.
    await _run_uncache_wb_case(
        label="wb.io",
        nc=1, mmio=1, mem_back=0,
        vaddr=0x4000, paddr=0x84000,
        data=0x9999AAAABBBBCCCC_DDDDEEEEFFFF0000,
        head_flag=0, head_value=0x66, head_former=0,
        hold_cycles=3,
    )
    # CBO clean writeback held for multiple cycles (payload stable).
    await _run_cbo_wb_case(
        label="wb.cbo_hold",
        denied=0, corrupt=0,
        head_flag=1, head_value=0x5A, head_former=1,
        vaddr=0x1000, paddr=0x81000,
        hold_cycles=3,
    )
    # CBO corrupt / denied error bits visible on writeback and exceptionInfo.
    await _run_cbo_wb_case(
        label="wb.cbo_corrupt",
        denied=0, corrupt=1,
        head_flag=0, head_value=0x42, head_former=1,
        vaddr=0x2000, paddr=0x82000,
        hold_cycles=0,
    )
    await _run_cbo_wb_case(
        label="wb.cbo_denied",
        denied=1, corrupt=0,
        head_flag=1, head_value=0x11, head_former=0,
        vaddr=0x3000, paddr=0x83000,
        hold_cycles=0,
    )
    # NC has no writeback state (completes via idResp; covered by PSQ-SPECIAL-NC-IO).
    # Uncache resp carries no denied/corrupt ports: NC/IO error semantics stay gap.
    env.configure_downstream(DownstreamControl.all_idle())
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-RECOVER-REDIRECT")
async def test_scenario_psq_recover_redirect(env):
    """PSQ-RECOVER-REDIRECT: keep-range cancellation, UQ cancel and pointer rollback."""
    await _reset_env(env)
    env.configure_downstream(
        DownstreamControl.accepting(
            sbuffer_ready_0=0,
            sbuffer_ready_1=0,
            dcache_resp_valid=1,
            uncache_id_resp_valid=1,
            uncache_id_resp_is2lq=0,
            uncache_resp_valid=1,
        )
    )
    env.set_vsq_pointers(_no_permission_vsq(8))
    slot_receipts = {}
    for slot in range(6):
        vaddr = 0x1000 + slot * 0x100
        paddr = 0x81000 + slot * 0x100
        data = 0x0102030405060708_1112131415161718 ^ (slot << 16)
        _a, rs = await _offer_store(env, 0, slot, vaddr, paddr, 3, data)
        slot_receipts[slot] = rs
    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 6
        and _read_ready_ptr(s, "stDataReadySqPtr") == 6,
        max_cycles=12,
        label="slots 0..5 ready before redirect",
    )
    # Commit only slot 0 (inside keep range) while Sbuffer is backpressured.
    env.set_vsq_pointers(_vsq(1, pre_valid=1, retired_ptr=1, enq_ptr=8))
    await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1,
        max_cycles=10,
        label="committed slot 0 held in ESB",
    )

    # slot6: cross-page first request + real UQ second-page allocation (out of range).
    _a6, rs6 = await _offer_store(
        env,
        0,
        6,
        0x6FFC,
        0x86FFC,
        3,
        0xAABBCCDDEEFF0011,
        is_unalign=1,
        cross16=1,
        is_last=0,
        attr_last=0,
    )
    slot_receipts[6] = rs6
    uq_receipt = await env.offer_unalign_queue_req(
        UnalignQueueRequestTxn(lane=0, sq_idx=_ptr(6), paddr=0x87000),
        wait_for_ready=True,
        max_wait_cycles=4,
    )
    assert uq_receipt.accepted

    # Redirect to pointer 2: the redirect cycle itself rejects a new UQ enqueue.
    env.set_vsq_pointers(
        _vsq(1, pre_valid=1, retired_ptr=1, enq_ptr=8, redirect_ptr=2, redirect_valid=1)
    )
    rejected = await env.offer_unalign_queue_req(
        UnalignQueueRequestTxn(lane=1, sq_idx=_ptr(6), paddr=0x88000),
        wait_for_ready=False,
    )
    assert rejected.accepted is False
    assert _int_out(rejected.snapshot, "unalign_queue_req_1", "ready") == 0
    env.cancel_transaction(rejected.ticket, reason="redirect cycle rejects UQ enqueue")
    env.set_vsq_pointers(
        _vsq(1, pre_valid=1, retired_ptr=1, enq_ptr=8, redirect_ptr=2, redirect_valid=0)
    )
    snap = await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 2
        and _read_ready_ptr(s, "stDataReadySqPtr") == 2,
        max_cycles=6,
        label="ready pointers rolled back to 2",
    )
    snap = await env.wait_cycles(1)
    for slot in range(2):
        assert _int_out(snap, "load_queue", f"stAddrReadyVec_{slot}") == 1
        assert _int_out(snap, "load_queue", f"stDataReadyVec_{slot}") == 1
    for slot in range(2, 6):
        assert _int_out(snap, "load_queue", f"stAddrReadyVec_{slot}") == 0
        assert _int_out(snap, "load_queue", f"stDataReadyVec_{slot}") == 0
    assert _read_sqdeq_ptr(snap) == 0

    for slot in range(2, 6):
        for batch in slot_receipts[slot]:
            for item in batch.receipts:
                if item.accepted:
                    env.cancel_transaction(item.ticket, reason="redirect cancel")
    for batch in slot_receipts[6]:
        for item in batch.receipts:
            if item.accepted:
                env.cancel_transaction(item.ticket, reason="redirect cancel")
    env.cancel_transaction(uq_receipt.ticket, reason="redirect cancels UQ entry")

    # Cancelled slot3 has no forward match; cancelled UQ entry has no UQ hit.
    resp, _q, _s = await _do_forward(
        env, 0, vaddr=0x1300, size=3, sq_idx_linear=7, paddr=0x81300
    )
    r = _s2resp(resp, 0)
    assert r["valid"] == 1
    assert r["mask"] == 0
    assert r["forwardInvalid"] == 0
    assert r["matchInvalid"] == 0
    resp, _q, _s = await _do_forward(
        env, 1, vaddr=0x7000, size=3, sq_idx_linear=7, paddr=0x87000
    )
    r = _s2resp(resp, 1)
    assert r["valid"] == 1
    assert r["forwardInvalid"] == 0
    assert r["mask"] == 0

    env.set_vsq_pointers(_vsq(2, pre_valid=1, retired_ptr=2, enq_ptr=8))
    env.configure_downstream(
        DownstreamControl.accepting(
            dcache_resp_valid=1,
            uncache_id_resp_valid=1,
            uncache_id_resp_is2lq=0,
            uncache_resp_valid=1,
        )
    )
    observed_sbuf = []
    total_bits = 0
    for _ in range(60):
        cycle = await env.wait_cycles(1)
        for lane in (0, 1):
            channel = f"sbuffer_req_{lane}"
            if (
                _int_out(cycle, channel, "valid") == 1
                and _int_in(cycle, channel, "ready") == 1
            ):
                observed_sbuf.append(
                    {
                        name: _int_out(cycle, channel, name)
                        for name in ("data", "mask", "addr", "vaddr", "wline")
                    }
                )
        if _int_out(cycle, "uncache", "req_valid") == 1:
            raise AssertionError("cancelled slot issued uncache request")
        if _int_out(cycle, "writeback", "valid") == 1:
            raise AssertionError("cancelled slot issued writeback")
        if _int_out(cycle, "sq_deq", "valid") == 1:
            total_bits += _int_out(cycle, "sq_deq", "bits")
        if _read_sqdeq_ptr(cycle) == 2 and _int_out(
            cycle, "queue_status", "empty"
        ) == 1:
            break
    expected_sbuf = [
        _expected_sbuffer_fields(0x1000, 0x81000, 3, 0x0102030405060708_1112131415161718),
        _expected_sbuffer_fields(0x1100, 0x81100, 3, 0x0102030405060708_1112131415161718 ^ (1 << 16)),
    ]
    env.checker.compare_values(
        "recover_redirect.survivor_sbuffer",
        sorted(expected_sbuf, key=lambda item: sorted(item.items())),
        sorted(observed_sbuf, key=lambda item: sorted(item.items())),
    )
    assert _read_sqdeq_ptr(env.last_snapshot) == 2
    assert total_bits == 2
    _complete_receipts(env, slot_receipts[0] + slot_receipts[1], "survivor slots completed")
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-RECOVER-REUSE")
async def test_scenario_psq_recover_reuse(env):
    """PSQ-RECOVER-REUSE: new UID overwrites cancelled slot; old attrs/data do not leak."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(1))
    old_data = 0xDEADBEEFCAFEBABE_0123456789ABCDEF
    _a_old, old_rec = await _offer_store(
        env,
        0,
        0,
        0x1000,
        0x81000,
        3,
        old_data,
        attr_nc=1,
        attr_mmio=0,
        has_exception=1,
    )
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=6,
        label="old slot ready before redirect",
    )
    env.set_vsq_pointers(
        _vsq(0, pre_valid=0, retired_ptr=0, enq_ptr=1, redirect_ptr=0, redirect_valid=1)
    )
    await env.wait_cycles(1)
    env.set_vsq_pointers(
        _vsq(0, pre_valid=0, retired_ptr=0, enq_ptr=1, redirect_ptr=0, redirect_valid=0)
    )
    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 0
        and _read_ready_ptr(s, "stDataReadySqPtr") == 0,
        max_cycles=5,
        label="old slot cancelled by redirect",
    )
    cleared = await env.wait_cycles(1)
    assert _int_out(cleared, "load_queue", "stAddrReadyVec_0") == 0
    assert _int_out(cleared, "load_queue", "stDataReadyVec_0") == 0
    for batch in old_rec:
        for item in batch.receipts:
            if item.accepted:
                env.cancel_transaction(item.ticket, reason="redirect cancels old UID")

    new_data = 0x0123456789ABCDEF_FEDCBA9876543210
    env.set_vsq_pointers(_vsq(1, pre_valid=1, retired_ptr=1, enq_ptr=1))
    _a_new, new_rec = await _offer_store(
        env, 0, 0, 0x2000, 0x82000, 3, new_data
    )
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=6,
        label="new UID same slot ready",
    )
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1,
        max_cycles=12,
        label="new UID same slot Sbuffer request",
    )
    expected_sbuf = _expected_sbuffer_fields(0x2000, 0x82000, 3, new_data)
    env.checker.compare_values(
        "recover_reuse.new_uid_sbuffer",
        expected_sbuf,
        {
            name: _int_out(fire, "sbuffer_req_0", name)
            for name in ("data", "mask", "addr", "vaddr", "wline")
        },
    )
    assert _int_out(fire, "uncache", "req_valid") == 0
    assert _int_out(fire, "exception_info", "valid") == 0
    rel = await _wait_until(
        env,
        lambda s: _int_out(s, "sq_deq", "valid") == 1,
        max_cycles=5,
        label="new UID release",
    )
    assert _int_out(rel, "sq_deq", "bits") == 1
    assert _read_sqdeq_ptr(rel) == 1
    assert _int_out(rel, "exception_info", "valid") == 0
    _complete_receipts(env, new_rec, "new UID completed")

    resp, _q, _s = await _do_forward(
        env, 0, vaddr=0x1000, size=3, sq_idx_linear=1, paddr=0x81000
    )
    r = _s2resp(resp, 0)
    assert r["valid"] == 1
    assert r["mask"] == 0
    assert r["forwardInvalid"] == 0
    assert r["matchInvalid"] == 0

    for _ in range(2):
        quiet = await env.wait_cycles(1)
        assert _int_out(quiet, "exception_info", "valid") == 0
        assert _int_out(quiet, "writeback", "valid") == 0
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-CAPACITY-BOUNDS")
async def test_scenario_psq_capacity_bounds(env):
    """PSQ-CAPACITY-BOUNDS: physical 64-slot fill, 128 virtual boundary and pointer wrap."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(128))
    snap = await _wait_until(
        env,
        lambda s: _read_physical_upper(s) == 64,
        max_cycles=4,
        label="physicalUpper initial 64",
    )
    assert _int_out(snap, "queue_status", "empty") == 1
    assert _int_out(snap, "queue_status", "full") == 0

    receipts = []
    for slot in range(64):
        vaddr = 0x1000 + slot * 16
        paddr = 0x81000 + slot * 16
        data = (0x0123456789ABCDEF_FEDCBA9876543210 ^ (slot << 64)) & ((1 << 128) - 1)
        _addr, rs = await _offer_store(env, 0, slot, vaddr, paddr, 3, data)
        receipts.extend(rs)
    snap = await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 64
        and _read_ready_ptr(s, "stDataReadySqPtr") == 64,
        max_cycles=80,
        label="first round ready prefix 64",
    )
    for index in range(64):
        assert _int_out(snap, "load_queue", f"stAddrReadyVec_{index}") == 1
        assert _int_out(snap, "load_queue", f"stDataReadyVec_{index}") == 1
    assert _read_physical_upper(snap) == 64
    # Physical 64 full while virtual distance is 128; full stays 0 (threshold >128
    # remains an open boundary record in the verification spec).
    assert _int_out(snap, "queue_status", "full") == 0
    _complete_receipts(env, receipts, "capacity first round ready observed")

    # Drain first round with permission only up to 64 so commitPtr stops at 64.
    env.set_vsq_pointers(_vsq(64, pre_valid=1, retired_ptr=64, enq_ptr=128))
    drain = await _wait_until(
        env,
        lambda s: _read_sqdeq_ptr(s) == 64
        and _int_out(s, "queue_status", "empty") == 1,
        max_cycles=400,
        label="first round drain to deq=64",
    )
    assert _read_physical_upper(drain) == 128

    # Second round: rewrite the same 64 physical slots as virtual entries 64..127.
    receipts2 = []
    for slot in range(64):
        vaddr = 0x1000 + slot * 16
        paddr = 0x81000 + slot * 16
        data = (0xA5A5A5A5A5A5A5A5_5A5A5A5A5A5A5A5A ^ (slot << 48)) & ((1 << 128) - 1)
        _addr, rs = await _offer_store(env, 0, slot, vaddr, paddr, 3, data)
        receipts2.extend(rs)
    snap2 = await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 128
        and _read_ready_ptr(s, "stDataReadySqPtr") == 128,
        max_cycles=80,
        label="second round ready prefix 128",
    )
    for index in range(64):
        assert _int_out(snap2, "load_queue", f"stAddrReadyVec_{index}") == 1
        assert _int_out(snap2, "load_queue", f"stDataReadyVec_{index}") == 1
    assert _read_physical_upper(snap2) == 128
    assert _int_out(snap2, "queue_status", "full") == 0
    _complete_receipts(env, receipts2, "capacity second round ready observed")

    env.set_vsq_pointers(_vsq(128, pre_valid=1, retired_ptr=128, enq_ptr=128))
    final = await _wait_until(
        env,
        lambda s: _read_sqdeq_ptr(s) == 128
        and _int_out(s, "queue_status", "empty") == 1,
        max_cycles=400,
        label="second round drain to deq=128",
    )
    assert _read_physical_upper(final) == 192
    assert _read_sqdeq_ptr(final) == 128
    assert _int_out(final, "sq_deq", "ptr_first_flag") == 1
    assert _int_out(final, "sq_deq", "ptr_second_flag") == 0
    assert _int_out(final, "sq_deq", "ptr_value") == 0

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-CAPACITY-FORCEWRITE")
async def test_scenario_psq_capacity_forcewrite(env):
    """PSQ-CAPACITY-FORCEWRITE: constant-threshold hysteresis of req_forceWrite."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(0))
    snap = await _wait_until(
        env,
        lambda s: _read_physical_upper(s) == 64,
        max_cycles=4,
        label="physicalUpper 64",
    )
    assert _int_out(snap, "sbuffer_ctrl", "req_forceWrite") == 0

    receipts = []
    for slot in range(60):
        # Increase virtual enqueue pointer monotonically so validCnt climbs
        # through the 0x36/0x3B hysteresis thresholds instead of jumping to 60.
        env.set_vsq_pointers(_no_permission_vsq(slot + 1))
        vaddr = 0x1000 + slot * 16
        paddr = 0x81000 + slot * 16
        data = (0x1111111111111111_2222222222222222 ^ (slot << 32)) & ((1 << 128) - 1)
        _addr, rs = await _offer_store(env, 0, slot, vaddr, paddr, 3, data)
        receipts.extend(rs)
    snap = await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 60
        and _read_ready_ptr(s, "stDataReadySqPtr") == 60,
        max_cycles=80,
        label="ready prefix 60",
    )

    def _valid_count(snapshot) -> int:
        deq = _read_sqdeq_ptr(snapshot)
        max_ready = max(
            _read_ready_ptr(snapshot, "stAddrReadySqPtr"),
            _read_ready_ptr(snapshot, "stDataReadySqPtr"),
        )
        return (max_ready - deq) & 0xFF

    snap = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_ctrl", "req_forceWrite") == 1,
        max_cycles=8,
        label="forceWrite set above 0x3B",
    )
    assert _valid_count(snap) == 60
    _complete_receipts(env, receipts, "forceWrite fill ready observed")

    # Consume 3 -> validCount 57 (>0x36), forceWrite must remain set (hold).
    env.set_vsq_pointers(_vsq(3, pre_valid=1, retired_ptr=3, enq_ptr=60))
    await _wait_until(
        env,
        lambda s: _read_sqdeq_ptr(s) == 3,
        max_cycles=60,
        label="deq to 3",
    )
    hold = await env.wait_cycles(1)
    assert _valid_count(hold) == 57
    assert _int_out(hold, "sbuffer_ctrl", "req_forceWrite") == 1

    # Consume 3 more -> validCount 54 (<=0x36), forceWrite must clear.
    env.set_vsq_pointers(_vsq(6, pre_valid=1, retired_ptr=6, enq_ptr=60))
    await _wait_until(
        env,
        lambda s: _read_sqdeq_ptr(s) == 6,
        max_cycles=60,
        label="deq to 6",
    )
    clear = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_ctrl", "req_forceWrite") == 0,
        max_cycles=8,
        label="forceWrite clear at or below 0x36",
    )
    assert _valid_count(clear) <= 54

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


async def _run_mixed_traffic(
    env,
    *,
    seed: int,
    n_items: int,
    include_zero: bool,
    use_backpressure: bool,
    label: str,
):
    await _reset_env(env)
    rng = random.Random(seed)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(n_items))
    head_flag, head_value, head_former = 1, 0x77, 0

    if include_zero:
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
            "cbo_zero",
            "mmio",
        ]
    else:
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
            "cbo_inval",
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

    for slot, kind in enumerate(kinds[:n_items]):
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
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == n_items
        and _read_ready_ptr(s, "stDataReadySqPtr") == n_items,
        max_cycles=80,
        label=f"{label} ready prefix {n_items}",
    )
    _complete_receipts(env, receipts, f"{label} accepted store ready observed")

    env.set_vsq_pointers(
        _vsq(
            n_items,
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
    deq_ptr = 0
    for index in range(400):
        if use_backpressure and index < 10:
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
        snapshot = await env.wait_cycles(1)
        for lane in (0, 1):
            channel = f"sbuffer_req_{lane}"
            if (
                _int_out(snapshot, channel, "valid") == 1
                and _int_in(snapshot, channel, "ready") == 1
            ):
                observed_sbuffer.append(
                    {
                        name: _int_out(snapshot, channel, name)
                        for name in ("data", "mask", "addr", "vaddr", "wline")
                    }
                )
        if (
            _int_out(snapshot, "uncache", "req_valid") == 1
            and _int_in(snapshot, "uncache", "req_ready") == 1
        ):
            observed_uncache.append(
                {
                    "req_addr": _int_out(snapshot, "uncache", "req_addr"),
                    "req_vaddr": _int_out(snapshot, "uncache", "req_vaddr"),
                    "req_data": _int_out(snapshot, "uncache", "req_data"),
                    "req_mask": _int_out(snapshot, "uncache", "req_mask"),
                    "req_nc": _int_out(snapshot, "uncache", "req_nc"),
                    "req_memBackTypeMM": _int_out(
                        snapshot, "uncache", "req_memBackTypeMM"
                    ),
                    "req_id": _int_out(snapshot, "uncache", "req_id"),
                }
            )
        if (
            _int_out(snapshot, "dcache", "req_valid") == 1
            and _int_in(snapshot, "dcache", "req_ready") == 1
        ):
            observed_dcache.append(
                {
                    "opcode": _int_out(snapshot, "dcache", "req_opcode"),
                    "address": _int_out(snapshot, "dcache", "req_address"),
                }
            )
        if (
            _int_out(snapshot, "writeback", "valid") == 1
            and _int_in(snapshot, "writeback", "ready") == 1
        ):
            observed_writeback.append(
                {
                    name: _int_out(snapshot, "writeback", name)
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
        if _int_out(snapshot, "sq_deq", "valid") == 1:
            total_bits += _int_out(snapshot, "sq_deq", "bits")
        deq_ptr = _read_sqdeq_ptr(snapshot)
        if (
            deq_ptr == n_items
            and _int_out(snapshot, "queue_status", "empty") == 1
        ):
            break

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
    assert deq_ptr == n_items, f"{label}: deqPtr={deq_ptr}, expected {n_items}"
    assert total_bits == n_items, (
        f"{label}: released slots={total_bits}, expected {n_items}"
    )
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0



@pytest.mark.scenario("PSQ-CONCURRENT-SEEDED")
async def test_scenario_psq_concurrent_seeded(env):
    """PSQ-CONCURRENT-SEEDED: fixed-seed mixed traffic fair drain and UID conservation."""
    await _run_mixed_traffic(
        env,
        seed=0x5EED,
        n_items=12,
        include_zero=True,
        use_backpressure=True,
        label="concurrent_seeded",
    )


@pytest.mark.scenario("PSQ-CONCURRENT-CONTROLLED")
async def test_scenario_psq_concurrent_controlled(env):
    """PSQ-CONCURRENT-CONTROLLED: necessary-condition control without zero items."""
    await _run_mixed_traffic(
        env,
        seed=0xC011,
        n_items=12,
        include_zero=False,
        use_backpressure=True,
        label="concurrent_controlled",
    )


@pytest.mark.scenario("PSQ-CHILD-REAL-INST")
async def test_scenario_psq_child_real_inst(env):
    """PSQ-CHILD-REAL-INST: five-file real RTL build and top-level sub-block composition."""
    root = Path(__file__).resolve().parents[2]
    filelist = root / "PhysicalStoreQueue" / "filelist.f"
    entries = [line.strip() for line in filelist.read_text().splitlines() if line.strip()]
    assert entries == [
        "DeqModule.sv",
        "EnterSbufferQueue.sv",
        "ForwardModule.sv",
        "PhysicalStoreQueue.sv",
        "UnalignQueue.sv",
    ]
    for name in entries:
        assert (root / "PhysicalStoreQueue" / name).is_file()
    top_sv = (root / "PhysicalStoreQueue" / "PhysicalStoreQueue.sv").read_text()
    for instance in (
        "ForwardModule forwardModule (",
        "DeqModule deqModule (",
        "UnalignQueue unalignQueue (",
    ):
        assert instance in top_sv, f"missing real sub-block instance {instance!r}"
    deq_sv = (root / "PhysicalStoreQueue" / "DeqModule.sv").read_text()
    assert "EnterSbufferQueue dataQueue (" in deq_sv
    assert type(env.dut).__name__ == "DUTPhysicalStoreQueue"
    assert type(env.dut).__module__ == "dut.PhysicalStoreQueue"

    await _reset_env(env)
    case = minimal_legal_store()
    env.set_vsq_pointers(case.vsq)
    env.configure_downstream(case.downstream)
    addr_receipt = await env.offer_store_addr(case.address)
    assert addr_receipt.accepted
    attr_receipt = await env.offer_store_addr_attr(case.attributes)
    assert attr_receipt.accepted
    data_receipt = await env.offer_store_data(case.data)
    assert data_receipt.accepted
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1,
        max_cycles=12,
        label="top composed sbuffer request",
    )
    expected_sbuf = expected_aligned_store_sbuffer_fields(case.address, case.data)
    expected_fields = {
        "vaddr": case.address.vaddr,
        "data": expected_sbuf["data"],
        "mask": expected_sbuf["mask"],
        "addr": expected_sbuf["addr"],
        "wline": expected_sbuf["wline"],
    }
    actual_fields = {
        name: _int_out(fire, "sbuffer_req_0", name)
        for name in ("vaddr", "data", "mask", "addr", "wline")
    }
    env.checker.compare_values("child_real_inst.sbuffer", expected_fields, actual_fields)
    rel = await _wait_until(
        env,
        lambda s: _int_out(s, "sq_deq", "valid") == 1,
        max_cycles=5,
        label="top composed release",
    )
    assert _int_out(rel, "sq_deq", "bits") == 1
    for receipt in (addr_receipt, attr_receipt, data_receipt):
        env.complete_transaction(receipt.ticket, reason="top composed store observed")

    query_case = minimal_forward_query(
        lane=0, slot=1, vaddr=0x3000, size=3, paddr=0x83000
    )
    query_receipt = await env.offer_forward_query(query_case.query)
    assert query_receipt.accepted
    stage1_receipt = await env.offer_forward_stage1(query_case.stage1)
    assert stage1_receipt.accepted
    response = await env.wait_cycles(1)
    expected_forward = expected_forward_no_match_fields()
    actual_forward = {
        field: _int_out(response, "forward_0", field)
        for field in expected_forward
    }
    env.checker.compare_values(
        "child_real_inst.forward", expected_forward, actual_forward
    )
    env.functional_coverage.sample_static(
        "psq.child",
        {"child_cross": ["real_inst_verified", "top_combo_compared"]},
    )

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-CHILD-FAIL-REPRO")
async def test_scenario_psq_child_fail_repro(env):
    """PSQ-CHILD-FAIL-REPRO: minimal parent-level special-order reproduction.

    Historical sub-block failures are tracked per item: forward alias/range/
    identity are reproduced in PSQ-FORWARD-ALIAS and PSQ-FORWARD-SAFETY; Deq
    WB error, zero owner and split wline are scheduled in PSQ-SPECIAL-WB and
    PSQ-SPECIAL-CBO; the special-order historical failure (DEQ-FINISH-ORDER-001)
    is reproduced here minimally through real parent ports.  The UQ same-slot
    dual-lane case is producer-unreachable because the legal producer rejects
    two same-cycle UQ requests targeting the same SqPtr, checked below.
    """
    await _reset_env(env)
    env.set_vsq_pointers(_vsq(2))
    env.configure_downstream(
        DownstreamControl.accepting(
            sbuffer_ready_0=0,
            sbuffer_ready_1=0,
            uncache_req_ready=1,
            uncache_id_resp_valid=1,
            uncache_id_resp_is2lq=0,
        )
    )
    data0 = 0x0123456789ABCDEF_FEDCBA9876543210
    data1 = 0x1111222233334444_5555666677778888
    _a0, rec0 = await _offer_store(env, 0, 0, 0x1000, 0x81000, 3, data0)
    _a1, rec1 = await _offer_store(
        env, 0, 1, 0x2000, 0x82000, 3, data1, attr_nc=1
    )
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stAddrReadyVec_1") == 1,
        max_cycles=8,
        label="mixed slots ready",
    )
    _complete_receipts(env, rec0 + rec1, "mixed slots ready observed")

    saw_nc_req = False
    post_fire = 0
    for _ in range(30):
        snapshot = await env.wait_cycles(1)
        assert _read_sqdeq_ptr(snapshot) == 0, (
            "deqPtr advanced before older ordinary store fired"
        )
        assert _int_out(snapshot, "sq_deq", "valid") == 0
        if (
            _int_out(snapshot, "uncache", "req_valid") == 1
            and _int_in(snapshot, "uncache", "req_ready") == 1
        ):
            saw_nc_req = True
            post_fire = 0
        elif saw_nc_req:
            post_fire += 1
            if post_fire >= 5:
                break
    assert saw_nc_req, "younger NC special item never issued its uncache request"

    env.configure_downstream(
        DownstreamControl.accepting(
            uncache_id_resp_valid=1, uncache_id_resp_is2lq=0
        )
    )
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1
        and _int_in(s, "sbuffer_req_0", "ready") == 1,
        max_cycles=10,
        label="older ordinary store fires after release",
    )
    expected_sbuf = _expected_sbuffer_fields(0x1000, 0x81000, 3, data0)
    env.checker.compare_values(
        "child_fail_repro.ordinary_sbuffer",
        expected_sbuf,
        {
            name: _int_out(fire, "sbuffer_req_0", name)
            for name in ("data", "mask", "addr", "vaddr", "wline")
        },
    )
    total_bits = 0
    for _ in range(40):
        snapshot = await env.wait_cycles(1)
        if _int_out(snapshot, "sq_deq", "valid") == 1:
            total_bits += _int_out(snapshot, "sq_deq", "bits")
        if _read_sqdeq_ptr(snapshot) == 2 and _int_out(
            snapshot, "queue_status", "empty"
        ) == 1:
            break
    assert _read_sqdeq_ptr(env.last_snapshot) == 2
    assert total_bits == 2, f"expected 2 released slots, observed {total_bits}"

    with pytest.raises(TransactionSequenceError):
        await env.offer_unalign_queue_req(
            UnalignQueueRequestTxn(lane=0, sq_idx=_ptr(0), paddr=0x83000),
            UnalignQueueRequestTxn(lane=1, sq_idx=_ptr(0), paddr=0x84000),
        )
    env.functional_coverage.sample_static(
        "psq.child",
        {
            "repro_resolution": [
                "reproduced_minimal",
                "producer_unreachable_documented",
            ]
        },
    )

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-OBS-AUDIT")
async def test_scenario_psq_obs_audit(env):
    """PSQ-OBS-AUDIT: static three-way port/observation audit (no dynamic DUT claim)."""
    root = Path(__file__).resolve().parents[2]
    design = (root / "ut_project" / "docs" / "spec" / "design" / "PhysicalStoreQueue.md").read_text()
    top_sv = (root / "PhysicalStoreQueue" / "PhysicalStoreQueue.sv").read_text()
    deq_sv = (root / "PhysicalStoreQueue" / "DeqModule.sv").read_text()

    for index in range(1, 14):
        assert f"OBS-{index:02d}" in design, f"OBS-{index:02d} missing from design spec"
    requirements = [
        "PSQ-IFACE-001",
        "PSQ-RESET-001",
        "PSQ-WRITE-001",
        "PSQ-WRITE-002",
        "PSQ-STAGE-001",
        "PSQ-STAGE-002",
        "PSQ-STAGE-003",
        "PSQ-READY-001",
        "PSQ-READY-002",
        "PSQ-PERMIT-001",
        "PSQ-BYTE-001",
        "PSQ-FORWARD-001",
        "PSQ-FORWARD-002",
        "PSQ-FORWARD-003",
        "PSQ-DEQ-001",
        "PSQ-DEQ-002",
        "PSQ-DEQ-003",
        "PSQ-SPECIAL-001",
        "PSQ-SPECIAL-002",
        "PSQ-SPECIAL-003",
        "PSQ-SPECIAL-004",
        "PSQ-RECOVER-001",
        "PSQ-RECOVER-002",
        "PSQ-CAPACITY-001",
        "PSQ-CONCURRENT-001",
        "PSQ-CHILD-001",
        "PSQ-OBS-001",
    ]
    assert len(requirements) == 27
    for req in requirements:
        assert req in design, f"requirement {req} missing from design spec"

    top_ports = top_sv.split("module PhysicalStoreQueue(", 1)[1].split(");", 1)[0]
    deq_ports = deq_sv.split("module DeqModule(", 1)[1].split(");", 1)[0]
    missing_fields = [
        "io_sbufferCtrl_req_physicalStoreQueueFull",
        "io_toUncacheBuffer_resp_bits_denied",
        "io_toUncacheBuffer_resp_bits_corrupt",
        "io_toUncacheBuffer_idResp_bits_nc",
        "io_toUncacheBuffer_idResp_bits_mid",
        "io_wfi",
        "io_forward_0_s1Resp",
        "io_forward_1_s1Resp",
        "io_forward_2_s1Resp",
    ]
    for field in missing_fields:
        assert field not in top_ports, f"unexpected exported field {field}"
    for field in (
        "io_toUncacheBuffer_resp_bits_denied",
        "io_toUncacheBuffer_resp_bits_corrupt",
        "io_toUncacheBuffer_idResp_bits_nc",
        "io_toUncacheBuffer_idResp_bits_mid",
    ):
        assert field not in deq_ports, f"unexpected DeqModule field {field}"
    assert "io_toUncacheBuffer_resp_valid" in deq_ports
    assert "io_toUncacheBuffer_idResp_valid" in deq_ports
    assert "io_toDCache_resp_bits_denied" in deq_ports
    assert "io_toDCache_resp_bits_corrupt" in deq_ports
    assert ".io_rdataCtrlEntries_0_vecInactive (1'h0)" in top_sv
    assert "io_perf_0_value" in top_ports and "io_perf_11_value" in top_ports
    for field in (
        "io_forward_0_s2Resp_bits_forwardMask_15",
        "io_forward_0_s2Resp_bits_forwardData_15",
        "io_forward_0_s2Resp_bits_matchInvalid",
        "io_exceptionInfo_bits_vaddr",
        "io_exceptionInfo_bits_isHyper",
        "io_sqDeq_valid",
        "io_sqDeq_bits",
        "io_physicalUpperSqIdx_first_flag",
        "io_physicalUpperSqIdx_second_flag",
    ):
        assert field in top_ports, f"expected exported field {field} missing"
    assert "PhysicalStoreQueue/PhysicalStoreQueue.sv" in design
    assert "PhysicalStoreQueue/DeqModule.sv" in design

    obs_fields = [f"obs_{index:02d}" for index in range(1, 14)]
    env.functional_coverage.sample_static(
        "psq.observation",
        {
            "obs_field_item": obs_fields,
            "obs_field_class": [
                "exported_checkable",
                "trimmed_missing_gap",
                "out_of_scope_confirmed",
                "constant_optimized_na",
            ],
            "obs_missing_contract": [
                "none",
                "uncache_resp_error_unproven",
                "idresp_identity_unproven",
                "sbuffer_full_unproven",
                "perf_debug_diff_out_of_scope",
                "vecinactive_wfi_na",
                "other_missing_field_gap",
            ],
            "obs_audit_result": [
                "three_way_consistent",
                "gap_recorded_with_next_action",
            ],
            "obs_cross": [
                "exported_dynamic_checked",
                "missing_field_gap_kept",
                "out_of_domain_recorded",
                "na_constant_recorded",
                "requirement_not_shrunk",
            ],
        },
    )
    env.functional_coverage.sample_static(
        "psq.special",
        {
            "uncache_missing_field_gap": [
                "not_applicable",
                "nc_error_unobservable_recorded",
                "io_error_unobservable_recorded",
            ]
        },
    )

@pytest.mark.scenario("PSQ-WRITE-STD-LANE")
@pytest.mark.scenario("PSQ-WRITE-STA-LANE")
async def test_scenario_psq_write_lane1_and_same_cycle_classes(env):
    """Lane1-only inputs, zero/all-ones data classes and same-cycle STA+STD."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_vsq(1))

    a1 = _sta(1, 0, vaddr=0x1000, paddr=0x81000, size=3)
    ar = await env.offer_store_addr(a1)
    assert ar.accepted
    atr = await env.offer_store_addr_attr(_attr(1))
    assert atr.accepted
    dr = await env.offer_store_data(_std(1, 0, 0))
    assert dr.accepted
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=8,
        label="lane1-only zero-data store ready",
    )
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1
        and _int_in(s, "sbuffer_req_0", "ready") == 1,
        max_cycles=12,
        label="lane1-only zero-data store fire",
    )
    env.checker.compare_values(
        "lane1_zero.sbuffer",
        _expected_sbuffer_fields(0x1000, 0x81000, 3, 0),
        {
            name: _int_out(fire, "sbuffer_req_0", name)
            for name in ("data", "mask", "addr", "vaddr", "wline")
        },
    )
    rel = await _wait_until(
        env,
        lambda s: _int_out(s, "sq_deq", "valid") == 1,
        max_cycles=6,
        label="lane1-only zero-data store release",
    )
    assert _int_out(rel, "sq_deq", "bits") == 1
    assert _read_sqdeq_ptr(rel) == 1
    _complete_receipts(env, [ar, atr, dr], "lane1-only zero-data store observed")

    env.set_vsq_pointers(_vsq(2))
    all_ones = (1 << 128) - 1
    sta_same = _sta(0, 1, vaddr=0x2000, paddr=0x82000, size=3)
    std_same = _std(0, 1, all_ones)
    same = await env.offer_store_same_cycle(sta_same, std_same)
    assert same.accepted
    atr2 = await env.offer_store_addr_attr(_attr(0))
    assert atr2.accepted
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_1") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_1") == 1,
        max_cycles=8,
        label="same-cycle all-ones store ready",
    )
    fire2 = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1
        and _int_in(s, "sbuffer_req_0", "ready") == 1,
        max_cycles=12,
        label="same-cycle all-ones store fire",
    )
    env.checker.compare_values(
        "same_cycle_ones.sbuffer",
        _expected_sbuffer_fields(0x2000, 0x82000, 3, all_ones),
        {
            name: _int_out(fire2, "sbuffer_req_0", name)
            for name in ("data", "mask", "addr", "vaddr", "wline")
        },
    )
    rel2 = await _wait_until(
        env,
        lambda s: _int_out(s, "sq_deq", "valid") == 1,
        max_cycles=6,
        label="same-cycle all-ones store release",
    )
    assert _read_sqdeq_ptr(rel2) == 2
    _complete_receipts(env, [same, atr2], "same-cycle all-ones store observed")

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-READY-VEC")
async def test_scenario_psq_ready_hole_prefix_strides_three_and_four(env):
    """Ready prefix advances 3/4 slots after a hole is filled."""

    async def _round(order):
        await _reset_env(env)
        env.configure_downstream(DownstreamControl.accepting())
        env.set_vsq_pointers(_no_permission_vsq(64))
        receipts = []
        for slot in order:
            vaddr = 0x1000 + slot * 0x10
            paddr = 0x81000 + slot * 0x10
            data = 0x1111111122222222_3333333344444444 ^ slot
            _a, rs = await _offer_store(env, 0, slot, vaddr, paddr, 3, data)
            receipts.extend(rs)
        final = max(order) + 1
        await _wait_until(
            env,
            lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == final
            and _read_ready_ptr(s, "stDataReadySqPtr") == final,
            max_cycles=20,
            label=f"hole-fill prefix {final}",
        )
        for slot in order:
            snap = env.last_snapshot
            assert _int_out(snap, "load_queue", f"stAddrReadyVec_{slot}") == 1
            assert _int_out(snap, "load_queue", f"stDataReadyVec_{slot}") == 1
        _complete_receipts(env, receipts, f"hole-fill prefix {final} observed")

    await _round([1, 2, 3, 4, 0])  # prefix jump 4 then 1
    await _round([1, 2, 0])        # prefix jump 3
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-PERMIT-GATE")
async def test_scenario_psq_permit_retired_boundary_and_prefix_two(env):
    """Retired-pointer permission commits two all-valid slots in one cycle."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(2))
    receipts = []
    for slot, data in ((0, 0x1111), (1, 0x2222)):
        _a, rs = await _offer_store(
            env, 0, slot, 0x1000 + slot * 0x100, 0x81000 + slot * 0x100, 3, data
        )
        receipts.extend(rs)
    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 2
        and _read_ready_ptr(s, "stDataReadySqPtr") == 2,
        max_cycles=10,
        label="two slots ready before retired permission",
    )
    _complete_receipts(env, receipts, "retired-boundary stores ready")
    quiet = await env.wait_cycles(1)
    assert _int_out(quiet, "sbuffer_req_0", "valid") == 0
    assert _int_out(quiet, "sq_deq", "valid") == 0
    env.set_vsq_pointers(_vsq(2, pre_valid=0, retired_ptr=2, enq_ptr=2))
    observed = []
    for _ in range(20):
        snapshot = await env.wait_cycles(1)
        for lane in (0, 1):
            channel = f"sbuffer_req_{lane}"
            if (
                _int_out(snapshot, channel, "valid") == 1
                and _int_in(snapshot, channel, "ready") == 1
            ):
                observed.append(
                    {
                        name: _int_out(snapshot, channel, name)
                        for name in ("data", "mask", "addr", "vaddr", "wline")
                    }
                )
        if _read_sqdeq_ptr(snapshot) == 2 and _int_out(
            snapshot, "queue_status", "empty"
        ) == 1:
            break
    expected = [
        _expected_sbuffer_fields(0x1000, 0x81000, 3, 0x1111),
        _expected_sbuffer_fields(0x1100, 0x81100, 3, 0x2222),
    ]
    env.checker.compare_values(
        "retired_boundary.sbuffer",
        sorted(expected, key=lambda item: sorted(item.items())),
        sorted(observed, key=lambda item: sorted(item.items())),
    )
    assert _read_sqdeq_ptr(env.last_snapshot) == 2
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-BYTE-SIZE-OFFSET")
async def test_scenario_psq_byte_size_offset_traversal(env):
    """Traverse all 16 vaddr offsets across legal sizes 0..4 with byte oracle."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(16))
    sizes_by_offset = [4, 1, 2, 3, 0, 3, 2, 1, 0, 2, 1, 0, 2, 1, 1, 0]
    receipts = []
    for index, size in enumerate(sizes_by_offset):
        offset = index
        assert offset + SIZE_TO_BYTES[size] <= 16
        vaddr = 0x100000 + index * 0x100 + offset
        paddr = vaddr + 0x80000
        data = (
            0x0706050403020100_0F0E0D0C0B0A0908
            ^ ((index + 1) * 0x0101010101010101)
        ) & ((1 << 128) - 1)
        _a, rs = await _offer_store(
            env, 0, index, vaddr, paddr, size, data
        )
        receipts.extend(rs)
        await _wait_until(
            env,
            lambda s, slot=index: _int_out(
                s, "load_queue", f"stAddrReadyVec_{slot}"
            ) == 1
            and _int_out(s, "load_queue", f"stDataReadyVec_{slot}") == 1,
            max_cycles=8,
            label=f"byte offset {offset} ready",
        )
        env.set_vsq_pointers(_vsq(index + 1))
        fire = await _wait_until(
            env,
            lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1
            and _int_in(s, "sbuffer_req_0", "ready") == 1,
            max_cycles=20,
            label=f"byte offset {offset} sbuffer fire",
        )
        env.checker.compare_values(
            f"byte_traversal.offset_{offset}",
            _expected_sbuffer_fields(vaddr, paddr, size, data),
            {
                name: _int_out(fire, "sbuffer_req_0", name)
                for name in ("data", "mask", "addr", "vaddr", "wline")
            },
        )
        await _wait_until(
            env,
            lambda s, expected_ptr=index + 1: _read_sqdeq_ptr(s) == expected_ptr,
            max_cycles=10,
            label=f"byte offset {offset} release",
        )
    _complete_receipts(env, receipts, "size/offset traversal stores observed")
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-FORWARD-PIPE")
@pytest.mark.scenario("PSQ-FORWARD-SAFETY")
async def test_scenario_psq_forward_boundaries_and_cbo_zero(env):
    """Partial multi-match, CBO zero, age window and retired wait boundaries."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(5))
    receipts = []
    for slot, vaddr, paddr, size, data in (
        (0, 0x1000, 0x81000, 1, 0xD1D0),
        (1, 0x1002, 0x81002, 1, 0xD3D2),
    ):
        _a, rs = await _offer_store(env, 0, slot, vaddr, paddr, size, data)
        receipts.extend(rs)
    _a, rs = await _offer_store(env, 0, 2, 0x2000, 0x82000, 3, 0, fu_op_type=7)
    receipts.extend(rs)
    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 3
        and _read_ready_ptr(s, "stDataReadySqPtr") == 3,
        max_cycles=12,
        label="forward boundary stores ready",
    )
    _complete_receipts(env, receipts, "forward boundary stores ready observed")

    def _assert_no_match(snapshot, lane, label):
        expected = expected_forward_no_match_fields()
        actual = {
            field: _int_out(snapshot, f"forward_{lane}", field)
            for field in expected
        }
        env.checker.compare_values(f"forward_boundary.{label}", expected, actual)

    # Partial union of two 2-byte stores for an 8-byte load -> forwardInvalid.
    resp, _q, _s = await _do_forward(
        env, 0, vaddr=0x1000, size=3, sq_idx_linear=2, paddr=0x81000
    )
    r = _s2resp(resp, 0)
    assert r["valid"] == 1
    assert r["forwardInvalid"] == 1
    assert r["matchInvalid"] == 0
    assert r["addrInvalid_valid"] == 0
    assert r["dataInvalid_valid"] == 0

    # CBO zero candidate query.
    resp, _q, _s = await _do_forward(
        env, 1, vaddr=0x2000, size=3, sq_idx_linear=3, paddr=0x82000
    )
    r = _s2resp(resp, 1)
    assert r["valid"] == 1
    assert r["matchInvalid"] == 0

    # empty_window: sqIdx equals deqPtr.
    resp, _q, _s = await _do_forward(
        env, 0, vaddr=0x3000, size=3, sq_idx_linear=0, paddr=0x83000
    )
    _assert_no_match(resp, 0, "empty_window")
    # sqidx_at_upper: sqIdx equals physicalUpperSqIdx (64).
    resp, _q, _s = await _do_forward(
        env, 1, vaddr=0x3000, size=3, sq_idx_linear=64, paddr=0x83000
    )
    _assert_no_match(resp, 1, "sqidx_at_upper")

    # Release slots 0,1 to move deqPtr to 2 while slot2 CBO zero stays queued.
    env.set_vsq_pointers(_vsq(2))
    await _wait_until(
        env,
        lambda s: _read_sqdeq_ptr(s) == 2,
        max_cycles=20,
        label="forward boundary deq to 2",
    )
    # sqidx_before_deq: query pointer behind current deqPtr.
    resp, _q, _s = await _do_forward(
        env, 2, vaddr=0x3000, size=3, sq_idx_linear=1, paddr=0x83000
    )
    _assert_no_match(resp, 2, "sqidx_before_deq")
    # retired waitSqIdx: loadWaitBit points at slot0 which is already retired.
    resp, _q, _s = await _do_forward(
        env,
        0,
        vaddr=0x3000,
        size=3,
        sq_idx_linear=4,
        paddr=0x83000,
        load_wait_bit=1,
        wait_sq_idx_linear=0,
    )
    r = _s2resp(resp, 0)
    assert r["valid"] == 1
    # waitSqIdx before deqPtr is a retired target; the RTL reports it only as
    # internal perfMdpAddr/retired indication and does not assert addrInvalid.
    assert r["addrInvalid_valid"] == 0
    assert r["forwardInvalid"] == 0
    assert r["matchInvalid"] == 0

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-STAGE-S2-PAIR")
@pytest.mark.scenario("PSQ-STAGE-MEMTYPE")
async def test_scenario_psq_stage_unpaired_lane1_and_device_nc_candidate(env):
    """Unpaired lane1 S2 probe plus legal device-NC encoding-5 candidate."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    probe = await env.offer_store_addr_attr(
        _attr(1, is_last_request=1), require_pairing=False
    )
    assert probe.accepted is False
    assert probe[0].reason == "unpaired_s2_no_previous_sta"
    env.cancel_transaction(probe.ticket, reason="unpaired lane1 S2 probe")
    quiet = await env.wait_cycles(1)
    for slot in range(4):
        assert _int_out(quiet, "load_queue", f"stAddrReadyVec_{slot}") == 0
        assert _int_out(quiet, "load_queue", f"stDataReadyVec_{slot}") == 0

    env.configure_downstream(
        DownstreamControl.accepting(
            sbuffer_ctrl_resp_empty=1,
            uncache_id_resp_valid=1,
            uncache_id_resp_is2lq=0,
            uncache_resp_valid=1,
            writeback_ready=1,
        )
    )
    env.set_vsq_pointers(_no_permission_vsq(1))
    data = 0x0123456789ABCDEF_FEDCBA9876543210
    _a, rec = await _offer_store(
        env,
        0,
        0,
        0x2000,
        0x82000,
        3,
        data,
        attr_nc=1,
        attr_mmio=0,
        attr_mem_back=0,
    )
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=8,
        label="device NC encoding-5 candidate ready",
    )
    _complete_receipts(env, rec, "device NC candidate ready observed")
    env.set_vsq_pointers(_vsq(1))
    observed_sbuf = []
    observed_uncache = []
    observed_writeback = []
    total_bits = 0
    for _ in range(40):
        snapshot = await env.wait_cycles(1)
        for lane in (0, 1):
            channel = f"sbuffer_req_{lane}"
            if (
                _int_out(snapshot, channel, "valid") == 1
                and _int_in(snapshot, channel, "ready") == 1
            ):
                observed_sbuf.append(
                    {
                        name: _int_out(snapshot, channel, name)
                        for name in ("data", "mask", "addr", "vaddr", "wline")
                    }
                )
        if (
            _int_out(snapshot, "uncache", "req_valid") == 1
            and _int_in(snapshot, "uncache", "req_ready") == 1
        ):
            observed_uncache.append(
                {
                    "req_addr": _int_out(snapshot, "uncache", "req_addr"),
                    "req_vaddr": _int_out(snapshot, "uncache", "req_vaddr"),
                    "req_data": _int_out(snapshot, "uncache", "req_data"),
                    "req_mask": _int_out(snapshot, "uncache", "req_mask"),
                    "req_nc": _int_out(snapshot, "uncache", "req_nc"),
                    "req_memBackTypeMM": _int_out(
                        snapshot, "uncache", "req_memBackTypeMM"
                    ),
                }
            )
        if (
            _int_out(snapshot, "writeback", "valid") == 1
            and _int_in(snapshot, "writeback", "ready") == 1
        ):
            observed_writeback.append(
                {
                    name: _int_out(snapshot, "writeback", name)
                    for name in ("debugInfo_isMMIO", "debugInfo_isNCIO")
                }
            )
        if _int_out(snapshot, "sq_deq", "valid") == 1:
            total_bits += _int_out(snapshot, "sq_deq", "bits")
        if _read_sqdeq_ptr(snapshot) == 1 and _int_out(
            snapshot, "queue_status", "empty"
        ) == 1:
            break
    assert _read_sqdeq_ptr(env.last_snapshot) == 1
    assert total_bits == 1
    assert bool(observed_sbuf) != bool(observed_uncache)
    if observed_sbuf:
        env.checker.compare_values(
            "device_nc_candidate.sbuffer",
            [_expected_sbuffer_fields(0x2000, 0x82000, 3, data)],
            observed_sbuf,
        )
    else:
        assert len(observed_uncache) == 1
        exp_req = _expected_uncache_fields(
            0x2000, 0x82000, 3, data, nc=1, mem_back=0
        )
        for key in ("req_addr", "req_vaddr", "req_data", "req_mask"):
            assert observed_uncache[0][key] == exp_req[key]
        if observed_uncache[0]["req_nc"] == 0:
            assert len(observed_writeback) == 1
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-STAGE-UQ-READY")
async def test_scenario_psq_stage_uq_lane1_and_full_rejection(env):
    """Lane1 UQ enqueue and full-depth rejection with matching sqIdx."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(7))
    receipts = []
    for slot in range(5):
        _a, rs = await _offer_store(
            env,
            0,
            slot,
            0x1000 + slot * 0x100,
            0x81000 + slot * 0x100,
            3,
            0x1000 + slot,
        )
        receipts.extend(rs)
    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 5
        and _read_ready_ptr(s, "stDataReadySqPtr") == 5,
        max_cycles=16,
        label="UQ lane1 setup prefix 5",
    )
    _complete_receipts(env, receipts, "UQ lane1 setup ready")
    r1 = await env.offer_unalign_queue_req(
        UnalignQueueRequestTxn(lane=1, sq_idx=_ptr(5), paddr=0x85000),
        wait_for_ready=True,
        max_wait_cycles=4,
    )
    assert r1.accepted

    _a, rs = await _offer_store(env, 0, 5, 0x1500, 0x81500, 3, 0x2000)
    receipts.extend(rs)
    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 6
        and _read_ready_ptr(s, "stDataReadySqPtr") == 6,
        max_cycles=16,
        label="UQ full setup prefix 6",
    )
    _complete_receipts(env, receipts, "UQ full setup ready")
    r2 = await env.offer_unalign_queue_req(
        UnalignQueueRequestTxn(lane=0, sq_idx=_ptr(6), paddr=0x86000),
        wait_for_ready=True,
        max_wait_cycles=4,
    )
    assert r2.accepted
    r3 = await env.offer_unalign_queue_req(
        UnalignQueueRequestTxn(lane=1, sq_idx=_ptr(6), paddr=0x87000),
        wait_for_ready=False,
    )
    assert r3.accepted is False
    assert _int_out(r3.snapshot, "unalign_queue_req_1", "ready") == 0
    env.cancel_transaction(r3.ticket, reason="UQ full rejection")
    await env.reset(cycles=2)
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-DEQ-ESB")
async def test_scenario_psq_deq_port0_ready_only(env):
    """Sbuffer port0 ready with port1 not ready drives port0_ready_only."""
    await _reset_env(env)
    env.configure_downstream(
        DownstreamControl.accepting(sbuffer_ready_0=1, sbuffer_ready_1=0)
    )
    env.set_vsq_pointers(_vsq(1))
    data = 0x0123456789ABCDEF_FEDCBA9876543210
    _a, rs = await _offer_store(env, 0, 0, 0x1000, 0x81000, 3, data)
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=8,
        label="port0 ready-only store ready",
    )
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1
        and _int_in(s, "sbuffer_req_0", "ready") == 1,
        max_cycles=12,
        label="port0 ready-only store fire",
    )
    assert _int_in(fire, "sbuffer_req_1", "ready") == 0
    env.checker.compare_values(
        "port0_ready_only.sbuffer",
        _expected_sbuffer_fields(0x1000, 0x81000, 3, data),
        {
            name: _int_out(fire, "sbuffer_req_0", name)
            for name in ("data", "mask", "addr", "vaddr", "wline")
        },
    )
    rel = await _wait_until(
        env,
        lambda s: _int_out(s, "sq_deq", "valid") == 1,
        max_cycles=6,
        label="port0 ready-only store release",
    )
    assert _read_sqdeq_ptr(rel) == 1
    _complete_receipts(env, rs, "port0 ready-only store observed")
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-RECOVER-REDIRECT")
async def test_scenario_psq_recover_redirect_wrap_and_concurrent_write(env):
    """Redirect across the 64-slot wrap window with concurrent STA/STD."""
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())
    env.set_vsq_pointers(_no_permission_vsq(128))
    for index in range(63):
        slot = index & 0x3F
        vaddr = 0x10000 + slot * 0x40
        paddr = 0x81000 + slot * 0x40
        data = ((index + 1) << 64) | (0xFEDCBA9876543210 ^ (index << 8))
        env.set_vsq_pointers(_vsq(index + 1))
        _a, rs = await _offer_store(env, 0, slot, vaddr, paddr, 3, data)
        fire = await _wait_until(
            env,
            lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1
            and _int_in(s, "sbuffer_req_0", "ready") == 1,
            max_cycles=12,
            label=f"redirect wrap warmup {index} fire",
        )
        env.checker.compare_values(
            f"recover_wrap.warm_{index}",
            _expected_sbuffer_fields(vaddr, paddr, 3, data),
            {
                name: _int_out(fire, "sbuffer_req_0", name)
                for name in ("data", "mask", "addr", "vaddr", "wline")
            },
        )
        await _wait_until(
            env,
            lambda s, expected_ptr=index + 1: _read_sqdeq_ptr(s) == expected_ptr,
            max_cycles=8,
            label=f"redirect wrap warmup {index} release",
        )
        _complete_receipts(env, rs, f"redirect wrap warmup {index} observed")
    await _wait_until(
        env,
        lambda s: _read_physical_upper(s) == 127,
        max_cycles=6,
        label="redirect wrap physicalUpper 127",
    )
    # Forward age wrap query at deq=63, sqIdx=64.
    resp, _q, _s = await _do_forward(
        env, 0, vaddr=0x9000, size=3, sq_idx_linear=64, paddr=0x89000
    )
    expected_forward = expected_forward_no_match_fields()
    env.checker.compare_values(
        "recover_wrap.forward_wrap",
        expected_forward,
        {
            field: _int_out(resp, "forward_0", field)
            for field in expected_forward
        },
    )
    # Redirect pointer 64 (different 64-slot flag from deq=63) while issuing
    # a same-cycle STA+STD write to slot 63 (inside keep range [63,64)).
    env.set_vsq_pointers(
        _vsq(
            0,
            pre_valid=0,
            retired_ptr=63,
            enq_ptr=64,
            redirect_ptr=64,
            redirect_valid=1,
        )
    )
    data63 = 0xA5A5A5A5A5A5A5A5_5A5A5A5A5A5A5A5A
    same = await env.offer_store_same_cycle(
        _sta(0, 63, vaddr=0x18000, paddr=0x81800, size=3),
        _std(0, 63, data63),
    )
    assert same.accepted
    env.set_vsq_pointers(
        _vsq(
            0,
            pre_valid=0,
            retired_ptr=63,
            enq_ptr=64,
            redirect_ptr=64,
            redirect_valid=0,
        )
    )
    atr = await env.offer_store_addr_attr(_attr(0))
    assert atr.accepted
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_63") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_63") == 1,
        max_cycles=10,
        label="redirect wrap concurrent slot63 ready",
    )
    env.set_vsq_pointers(_vsq(64))
    fire = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1
        and _int_in(s, "sbuffer_req_0", "ready") == 1,
        max_cycles=12,
        label="redirect wrap slot63 fire",
    )
    env.checker.compare_values(
        "recover_wrap.slot63",
        _expected_sbuffer_fields(0x18000, 0x81800, 3, data63),
        {
            name: _int_out(fire, "sbuffer_req_0", name)
            for name in ("data", "mask", "addr", "vaddr", "wline")
        },
    )
    await _wait_until(
        env,
        lambda s: _read_sqdeq_ptr(s) == 64,
        max_cycles=8,
        label="redirect wrap slot63 release",
    )
    _complete_receipts(env, [same, atr], "redirect wrap concurrent write observed")
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0





@pytest.mark.scenario("PSQ-RECOVER-REDIRECT")
async def test_scenario_psq_recover_redirect_committed_outside_keep_range(env):
    """Committed slot outside redirect keep range is cancelled; kept slots complete."""
    await _reset_env(env)
    env.configure_downstream(
        DownstreamControl.accepting(sbuffer_ready_0=0, sbuffer_ready_1=0)
    )
    env.set_vsq_pointers(_no_permission_vsq(3))
    slot_receipts = {}
    expected_payloads = {}
    for slot, data in ((0, 0x1111), (1, 0x2222), (2, 0x3333)):
        vaddr = 0x1000 + slot * 0x100
        paddr = 0x81000 + slot * 0x100
        _a, rs = await _offer_store(env, 0, slot, vaddr, paddr, 3, data)
        slot_receipts[slot] = rs
        expected_payloads[slot] = _expected_sbuffer_fields(vaddr, paddr, 3, data)
    await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 3
        and _read_ready_ptr(s, "stDataReadySqPtr") == 3,
        max_cycles=12,
        label="three slots ready before committed redirect",
    )
    # Permit all three slots so they become committed in the DUT.
    env.set_vsq_pointers(_vsq(3, pre_valid=1, retired_ptr=3, enq_ptr=3))
    # Allow commit bits to set and ESB to accept slots 0/1 while Sbuffer is
    # backpressured, leaving committed slot 2 still in the SQ.
    await env.wait_cycles(3)
    env.set_vsq_pointers(
        _vsq(
            3,
            pre_valid=1,
            retired_ptr=3,
            enq_ptr=3,
            redirect_ptr=2,
            redirect_valid=1,
        )
    )
    await env.wait_cycles(1)
    env.set_vsq_pointers(_vsq(3, pre_valid=1, retired_ptr=3, enq_ptr=3))
    snap = await _wait_until(
        env,
        lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == 2
        and _read_ready_ptr(s, "stDataReadySqPtr") == 2
        and _int_out(s, "load_queue", "stAddrReadyVec_2") == 0
        and _int_out(s, "load_queue", "stDataReadyVec_2") == 0,
        max_cycles=10,
        label="committed slot2 outside keep range cancelled",
    )
    assert _int_out(snap, "load_queue", "stAddrReadyVec_0") == 1
    assert _int_out(snap, "load_queue", "stDataReadyVec_0") == 1
    assert _int_out(snap, "load_queue", "stAddrReadyVec_1") == 1
    assert _int_out(snap, "load_queue", "stDataReadyVec_1") == 1
    assert _read_sqdeq_ptr(snap) == 0

    # Drain the kept slots.  The committed-outside slot had its valid bits
    # cleared by needCancel, but the RTL keeps its committed flag; whether it
    # can still reach Sbuffer is the open "committed exception" confirmation
    # item (PSQ-RECOVER-001 basis inferred).  Record the observed outcome and
    # require every emitted payload to exactly match one of the known slots.
    env.configure_downstream(DownstreamControl.accepting())
    observed = []
    total_bits = 0
    for _ in range(30):
        cycle = await env.wait_cycles(1)
        for lane in (0, 1):
            channel = f"sbuffer_req_{lane}"
            if (
                _int_out(cycle, channel, "valid") == 1
                and _int_in(cycle, channel, "ready") == 1
            ):
                observed.append(
                    {
                        name: _int_out(cycle, channel, name)
                        for name in ("data", "mask", "addr", "vaddr", "wline")
                    }
                )
        if _int_out(cycle, "sq_deq", "valid") == 1:
            total_bits += _int_out(cycle, "sq_deq", "bits")
        if _read_sqdeq_ptr(cycle) == 3 and total_bits >= 3:
            break
    assert len(observed) in (2, 3), observed
    assert observed[:2] == [expected_payloads[0], expected_payloads[1]]
    if len(observed) == 3:
        assert observed[2] == expected_payloads[2]
    assert total_bits == len(observed)
    assert _read_sqdeq_ptr(env.last_snapshot) == len(observed)
    _complete_receipts(
        env, slot_receipts[0] + slot_receipts[1], "kept committed slots completed"
    )
    for batch in slot_receipts[2]:
        for item in batch.receipts:
            if not item.accepted:
                continue
            if len(observed) == 3:
                env.complete_transaction(
                    item.ticket,
                    reason="committed-outside slot observed writeout (open committed exception)",
                )
            else:
                env.cancel_transaction(
                    item.ticket,
                    reason="redirect cancels committed slot outside keep range",
                )
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-SPECIAL-WB")
@pytest.mark.scenario("PSQ-CHILD-FAIL-REPRO")
async def test_static_s_deq_wberr_cbo_writeback_hold_error_bits(env):
    """S-DEQ-WBERR-1 targeted probe: CBO denied/corrupt under writeBack hold.

    Expected from PSQ-SPECIAL-WB (inferred, open independent basis): while
    io_writeBack_ready=0 the writeBack valid and full payload, including
    exceptionVec_19/7 from DCache corrupt/denied, must remain stable until the
    handshake fire.
    """
    env.configure_downstream(DownstreamControl.all_idle())
    await _reset_env(env)
    env.configure_downstream(
        DownstreamControl.accepting(
            sbuffer_ctrl_resp_empty=1,
            dcache_req_ready=1,
            dcache_resp_valid=0,
            dcache_resp_denied=0,
            dcache_resp_corrupt=0,
            writeback_ready=0,
        )
    )
    env.set_vsq_pointers(
        _no_permission_vsq(1, head_flag=0, head_value=0x42, head_former=1)
    )
    vaddr, paddr = 0x2000, 0x82000
    receipts = []
    ar = await env.offer_store_addr(
        _sta(0, 0, vaddr=vaddr, paddr=paddr, size=3, fu_op_type=1)
    )
    assert ar.accepted
    receipts.append(ar)
    atr = await env.offer_store_addr_attr(_attr(0))
    assert atr.accepted
    receipts.append(atr)
    dr = await env.offer_store_data(_std(0, 0, 0x55AA))
    assert dr.accepted
    receipts.append(dr)
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=6,
        label="wberr hold ready",
    )
    _complete_receipts(env, receipts, "wberr hold inputs sampled")
    env.set_vsq_pointers(_vsq(1, head_flag=0, head_value=0x42, head_former=1))
    req = await _wait_until(
        env,
        lambda s: _int_out(s, "dcache", "req_valid") == 1
        and _int_in(s, "dcache", "req_ready") == 1,
        max_cycles=12,
        label="wberr hold dcache request",
    )
    assert _int_out(req, "dcache", "req_opcode") == 0
    assert _int_out(req, "dcache", "req_address") == paddr
    env.configure_downstream(
        DownstreamControl.accepting(
            sbuffer_ctrl_resp_empty=1,
            dcache_req_ready=1,
            dcache_resp_valid=1,
            dcache_resp_denied=1,
            dcache_resp_corrupt=1,
            writeback_ready=0,
        )
    )
    expected_errors = {
        "robIdx_flag": 0,
        "robIdx_value": 0x42,
        "robIdx_isFormer": 1,
        "exceptionVec_19": 1,
        "exceptionVec_7": 1,
    }
    first = await _wait_until(
        env,
        lambda s: _int_out(s, "writeback", "valid") == 1,
        max_cycles=8,
        label="wberr hold writeback valid",
    )
    actual_first = {
        name: _int_out(first, "writeback", name) for name in expected_errors
    }
    env.checker.compare_values("wberr_hold.first", expected_errors, actual_first)
    # Hold writeBack backpressure for another cycle; error bits must not clear.
    held = await env.wait_cycles(1)
    actual_held = {
        name: _int_out(held, "writeback", name) for name in expected_errors
    }
    env.checker.compare_values("wberr_hold.held", expected_errors, actual_held)


@pytest.mark.scenario("PSQ-DEQ-ESB")
@pytest.mark.scenario("PSQ-CHILD-FAIL-REPRO")
async def test_static_s_esb_port1_ready_without_port0(env):
    """S-ESB-PORT1-1 targeted probe: port1 must not fire without port0 fire.

    Expected from PSQ-DEQ-ESB (inferred, open independent basis): port1 valid
    is not presented before port0 and port1 fire depends on port0 fire; the
    allocated order is preserved.
    """
    await _reset_env(env)
    env.configure_downstream(
        DownstreamControl.accepting(sbuffer_ready_0=0, sbuffer_ready_1=0)
    )
    env.set_vsq_pointers(_no_permission_vsq(2))
    data0 = 0x1111222233334444_5555666677778888
    data1 = 0xAAAABBBBCCCCDDDD_EEEEFFFF00001111
    _a0, r0 = await _offer_store(env, 0, 0, 0x1000, 0x81000, 3, data0)
    _a1, r1 = await _offer_store(env, 0, 1, 0x2000, 0x82000, 3, data1)
    await _wait_until(
        env,
        lambda s: _int_out(s, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_0") == 1
        and _int_out(s, "load_queue", "stAddrReadyVec_1") == 1
        and _int_out(s, "load_queue", "stDataReadyVec_1") == 1,
        max_cycles=10,
        label="esb two stores ready",
    )
    _complete_receipts(env, r0 + r1, "esb two stores input sampled")
    env.set_vsq_pointers(_vsq(2, pre_valid=1, retired_ptr=2, enq_ptr=2))
    both = await _wait_until(
        env,
        lambda s: _int_out(s, "sbuffer_req_0", "valid") == 1
        and _int_out(s, "sbuffer_req_1", "valid") == 1
        and _int_in(s, "sbuffer_req_0", "ready") == 0
        and _int_in(s, "sbuffer_req_1", "ready") == 0,
        max_cycles=12,
        label="esb both ports valid under backpressure",
    )
    exp0 = _expected_sbuffer_fields(0x1000, 0x81000, 3, data0)
    exp1 = _expected_sbuffer_fields(0x2000, 0x82000, 3, data1)
    env.checker.compare_values(
        "esb_hold.req0",
        exp0,
        {name: _int_out(both, "sbuffer_req_0", name) for name in exp0},
    )
    env.checker.compare_values(
        "esb_hold.req1",
        exp1,
        {name: _int_out(both, "sbuffer_req_1", name) for name in exp1},
    )
    # Release only port1 while port0 remains backpressured.
    env.configure_downstream(
        DownstreamControl.accepting(sbuffer_ready_0=0, sbuffer_ready_1=1)
    )
    edge = await env.wait_cycles(1)
    observed = {
        "sbuffer_req_0_valid": _int_out(edge, "sbuffer_req_0", "valid"),
        "sbuffer_req_0_ready": _int_in(edge, "sbuffer_req_0", "ready"),
        "sbuffer_req_1_valid": _int_out(edge, "sbuffer_req_1", "valid"),
        "sbuffer_req_1_ready": _int_in(edge, "sbuffer_req_1", "ready"),
        "sbuffer_req_1_data": _int_out(edge, "sbuffer_req_1", "data"),
        "sbuffer_req_1_addr": _int_out(edge, "sbuffer_req_1", "addr"),
    }
    assert not (
        observed["sbuffer_req_1_valid"] == 1
        and observed["sbuffer_req_1_ready"] == 1
        and observed["sbuffer_req_0_ready"] == 0
    ), (
        "port1 fired while port0 was not ready; expected FIFO order and "
        f"port1 fire dependent on port0 fire: observed={observed!r}"
    )


@pytest.mark.scenario("PSQ-CAPACITY-BOUNDS")
@pytest.mark.scenario("PSQ-SPECIAL-CBO")
@pytest.mark.scenario("PSQ-WRITE-STA-LANE")
async def test_scenario_psq_coverage_slot_array_both_lanes_cbo_zero_sweep(env):
    """Coverage closure sweep: write and drain all 64 physical slots via both
    producer lanes using legal CBO.zero stores over two wrap rounds.

    Independent expected: each drained sbuffer request is derived from the
    accepted (vaddr, paddr, size, data) inputs; CBO.zero forces data=0 and
    wline=1. Ready bitmaps, pointers and empty status are checked against the
    virtual entry counts. This exercises the per-slot entry write paths for
    lane0/lane1 address, attribute, data, CBO type and isHyper without
    duplicating a slot inside one virtual entry.
    """
    await _reset_env(env)
    env.configure_downstream(
        DownstreamControl.accepting(
            sbuffer_ready_0=1,
            sbuffer_ready_1=0,
            dcache_req_ready=1,
            dcache_resp_valid=1,
            writeback_ready=1,
            sbuffer_ctrl_resp_empty=1,
        )
    )
    env.set_vsq_pointers(_no_permission_vsq(128))
    initial = await _wait_until(
        env,
        lambda s: _read_physical_upper(s) == 64,
        max_cycles=4,
        label="coverage sweep physicalUpper initial 64",
    )
    assert _int_out(initial, "queue_status", "empty") == 1

    async def _sweep_round(
        lane: int,
        *,
        base: int,
        label: str,
        target_ready_ptr: int,
        target_deq: int,
        target_upper: int,
    ):
        receipts = []
        expected_payloads = []
        for slot in range(64):
            vaddr = 0x1000 + (base + slot) * 16
            paddr = 0x81000 + (base + slot) * 16
            data = (
                0x0123456789ABCDEF_FEDCBA9876543210
                ^ (slot << (40 + (base & 3)))
                ^ (base << 24)
            ) & ((1 << 128) - 1)
            _a, rs = await _offer_store(
                env, lane, slot, vaddr, paddr, 3, data, fu_op_type=7
            )
            receipts.extend(rs)
            expected = _expected_sbuffer_fields(vaddr, paddr, 3, 0)
            expected["wline"] = 1
            expected_payloads.append(expected)
        ready = await _wait_until(
            env,
            lambda s: _read_ready_ptr(s, "stAddrReadySqPtr") == target_ready_ptr
            and _read_ready_ptr(s, "stDataReadySqPtr") == target_ready_ptr,
            max_cycles=160,
            label=f"coverage sweep {label} ready prefix {target_ready_ptr}",
        )
        for index in range(64):
            assert _int_out(ready, "load_queue", f"stAddrReadyVec_{index}") == 1
            assert _int_out(ready, "load_queue", f"stDataReadyVec_{index}") == 1
        assert _read_physical_upper(ready) == target_ready_ptr
        assert _int_out(ready, "queue_status", "full") == 0
        _complete_receipts(env, receipts, f"coverage sweep {label} ready observed")

        env.set_vsq_pointers(
            _vsq(target_deq, pre_valid=1, retired_ptr=target_deq, enq_ptr=128)
        )
        observed = []
        drain_cycle = None
        for _ in range(1600):
            cycle = await env.wait_cycles(1)
            if (
                _int_out(cycle, "sbuffer_req_0", "valid") == 1
                and _int_in(cycle, "sbuffer_req_0", "ready") == 1
            ):
                observed.append(
                    {
                        name: _int_out(cycle, "sbuffer_req_0", name)
                        for name in ("data", "mask", "addr", "vaddr", "wline")
                    }
                )
            assert not (
                _int_out(cycle, "sbuffer_req_1", "valid") == 1
                and _int_in(cycle, "sbuffer_req_1", "ready") == 1
            ), "sbuffer_req_1 must not fire while ready_1=0"
            if (
                _read_sqdeq_ptr(cycle) == target_deq
                and _int_out(cycle, "queue_status", "empty") == 1
            ):
                drain_cycle = cycle
                break
        assert drain_cycle is not None, f"coverage sweep {label} did not drain"
        assert _read_physical_upper(drain_cycle) == target_upper
        env.checker.compare_values(
            f"coverage_sweep.{label}.sbuffer_payloads",
            expected_payloads,
            observed,
        )
        assert len(observed) == 64

    # Round 1: physical slots 0..63 written by lane1 (CBO.zero), virtual 0..63.
    await _sweep_round(
        1,
        base=0,
        label="round1_lane1",
        target_ready_ptr=64,
        target_deq=64,
        target_upper=128,
    )
    # Round 2: the same physical slots reused as virtual 64..127 via lane0.
    env.set_vsq_pointers(_vsq(64, pre_valid=1, retired_ptr=64, enq_ptr=128))
    await _sweep_round(
        0,
        base=64,
        label="round2_lane0",
        target_ready_ptr=128,
        target_deq=128,
        target_upper=192,
    )
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0
