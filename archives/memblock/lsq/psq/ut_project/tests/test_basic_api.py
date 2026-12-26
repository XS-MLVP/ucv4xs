"""Basic real-DUT transaction API functional tests for PhysicalStoreQueue.

Every case here drives only the environment transaction API against the real
native DUT fixture and derives its expected values from the public input
history and the independent criteria in transactions.py.  Each accepted
transaction is tracked in the ledger and explicitly completed or cancelled
after its public effect or cancellation is observed; finish_obligations is
called before the test exits so completion obligations are bounded and closed.
"""

from __future__ import annotations

import pytest

from env import (
    DownstreamControl,
    SqPtr,
    StoreAddressAttrTxn,
    StoreAddressTxn,
    StoreDataTxn,
    UnalignQueueRequestTxn,
    VsqPointerState,
)
from transactions import (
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

pytestmark = pytest.mark.api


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


async def _reset_env(env, *, cycles: int = 2, check_idle: bool = False):
    """Assert reset through the driver, optionally check reset idle fields."""
    env.drive("reset", {"reset": 1})
    reset_snapshot = await env.wait_cycles(cycles)
    if check_idle:
        expected = expected_reset_idle_fields()
        for channel, fields in expected.items():
            actual = {field: _int_out(reset_snapshot, channel, field) for field in fields}
            env.checker.compare_values(
                f"reset_idle.{channel}", fields, actual
            )
    env.drive("reset", {"reset": 0})
    post_reset = await env.wait_cycles(1)
    return post_reset


async def _wait_until(env, predicate, *, max_cycles: int, label: str):
    last = env.last_snapshot
    for _ in range(max_cycles):
        snapshot = await env.wait_cycles(1)
        last = snapshot
        if predicate(snapshot):
            return snapshot
    raise AssertionError(f"{label} was not observed within {max_cycles} cycles")


def _complete_tickets(env, receipt, reason: str) -> None:
    for item in receipt.receipts:
        if item.accepted:
            env.complete_transaction(item.ticket, reason=reason)


def _ticket_by_uid(env, uid: int) -> dict:
    for ticket in env.transaction_summary()["tickets"]:
        if ticket["uid"] == uid:
            return ticket
    raise AssertionError(f"ticket uid={uid} not found in ledger")


def _no_permission_vsq(enq_value: int) -> VsqPointerState:
    """VSQ pointers with no preCommit/retired permission so stores stay queued."""
    return VsqPointerState(
        redirect_ptr=SqPtr(0, 0, 0),
        redirect_valid=0,
        pre_commit_ptr=SqPtr(0, 0, 0),
        pre_commit_valid=0,
        retired_ptr=SqPtr(0, 0, 0),
        physical_queue_enq_ptr=SqPtr(0, 0, enq_value),
        head_rob_idx_flag=0,
        head_rob_idx_value=0,
        head_rob_idx_is_former=0,
    )


@pytest.mark.scenario("PSQ-RESET-IDLE")
@pytest.mark.scenario("PSQ-STAGE-S2-PAIR")
@pytest.mark.scenario("PSQ-READY-VEC")
@pytest.mark.scenario("PSQ-PERMIT-GATE")
@pytest.mark.scenario("PSQ-BYTE-SIZE-OFFSET")
@pytest.mark.scenario("PSQ-DEQ-ORDINARY")
async def test_reset_idle_and_minimal_aligned_store_completes(env):
    post_reset = await _reset_env(env, cycles=2, check_idle=True)
    assert _int_out(post_reset, "queue_status", "empty") == 1
    assert _int_out(post_reset, "sq_deq", "valid") == 0
    assert _int_out(post_reset, "writeback", "valid") == 0

    case = minimal_legal_store()
    env.set_vsq_pointers(case.vsq)
    env.configure_downstream(case.downstream)

    addr_receipt = await env.offer_store_addr(case.address)
    assert addr_receipt.accepted
    attr_receipt = await env.offer_store_addr_attr(case.attributes)
    assert attr_receipt.accepted
    data_receipt = await env.offer_store_data(case.data)
    assert data_receipt.accepted

    ready_snapshot = await _wait_until(
        env,
        lambda snap: _int_out(snap, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(snap, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=4,
        label="stAddrReadyVec_0/stDataReadyVec_0",
    )
    # Independent addrValid/dataValid predicates from the public input history.
    assert expected_addr_valid_bit(case.address) == 1
    assert expected_data_valid_bit(case.data) == 1
    for index in range(1, 64):
        assert _int_out(ready_snapshot, "load_queue", f"stAddrReadyVec_{index}") == 0
        assert _int_out(ready_snapshot, "load_queue", f"stDataReadyVec_{index}") == 0
    env.complete_transaction(addr_receipt.ticket, reason="addrReadyVec_0 observed")
    env.complete_transaction(attr_receipt.ticket, reason="paired S2 attributes applied")
    env.complete_transaction(data_receipt.ticket, reason="dataReadyVec_0 observed")

    fire_snapshot = await _wait_until(
        env,
        lambda snap: _int_out(snap, "sbuffer_req_0", "valid") == 1,
        max_cycles=12,
        label="sbuffer_req_0 first valid response",
    )
    expected_sbuf = expected_aligned_store_sbuffer_fields(case.address, case.data)
    actual_fire = {
        "vaddr": _int_out(fire_snapshot, "sbuffer_req_0", "vaddr"),
        "data": _int_out(fire_snapshot, "sbuffer_req_0", "data"),
        "mask": _int_out(fire_snapshot, "sbuffer_req_0", "mask"),
        "addr": _int_out(fire_snapshot, "sbuffer_req_0", "addr"),
        "wline": _int_out(fire_snapshot, "sbuffer_req_0", "wline"),
    }
    expected_fire = {
        "vaddr": case.address.vaddr,
        "data": expected_sbuf["data"],
        "mask": expected_sbuf["mask"],
        "addr": expected_sbuf["addr"],
        "wline": expected_sbuf["wline"],
    }
    env.checker.compare_values("sbuffer_req_0.first_fire", expected_fire, actual_fire)
    observed_bytes = {
        index: (actual_fire["data"] >> (8 * index)) & 0xFF
        for index in expected_sbuf["active_byte_values"]
    }
    env.checker.compare_values(
        "sbuffer_req_0.active_bytes",
        expected_sbuf["active_byte_values"],
        observed_bytes,
    )
    assert _int_out(fire_snapshot, "sbuffer_req_1", "valid") == 0

    release_snapshot = await _wait_until(
        env,
        lambda snap: _int_out(snap, "sq_deq", "valid") == 1,
        max_cycles=3,
        label="sq_deq release after Sbuffer credit",
    )
    expected_release = expected_single_slot_release_fields(0)
    actual_release = {
        name: _int_out(release_snapshot, "sq_deq", name)
        for name in expected_release
    }
    env.checker.compare_values("sq_deq.release", expected_release, actual_release)

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-WRITE-STA-LANE")
@pytest.mark.scenario("PSQ-WRITE-STD-LANE")
@pytest.mark.scenario("PSQ-READY-VEC")
async def test_dual_lane_write_ready_vectors_and_prefix(env):
    await _reset_env(env)
    env.set_vsq_pointers(_no_permission_vsq(2))
    env.configure_downstream(DownstreamControl.accepting())

    sta0 = StoreAddressTxn(
        lane=0, sq_idx=0, fu_op_type=0, tlb_miss=0, vaddr=0x1000,
        paddr=0x81000, size=3, is_hyper=0, is_unalign=0,
        cross16_byte=0, is_last_request=1,
    )
    sta1 = StoreAddressTxn(
        lane=1, sq_idx=1, fu_op_type=0, tlb_miss=0, vaddr=0x2010,
        paddr=0x82010, size=2, is_hyper=0, is_unalign=0,
        cross16_byte=0, is_last_request=1,
    )
    addr_receipt = await env.offer_store_addr(sta0, sta1)
    assert addr_receipt.accepted

    attr0 = StoreAddressAttrTxn(
        lane=0, nc=0, mmio=0, mem_back_type_mm=1,
        has_exception=0, is_last_request=1,
    )
    attr1 = StoreAddressAttrTxn(
        lane=1, nc=0, mmio=0, mem_back_type_mm=1,
        has_exception=0, is_last_request=1,
    )
    attr_receipt = await env.offer_store_addr_attr(attr0, attr1)
    assert attr_receipt.accepted

    std0 = StoreDataTxn(
        lane=0, sq_idx=0, fu_op_type=0,
        data=0x0123456789ABCDEF_FEDCBA9876543210,
    )
    std1 = StoreDataTxn(
        lane=1, sq_idx=1, fu_op_type=0,
        data=0xAAAAAAAAAAAAAAAA_5555555555555555,
    )
    data_receipt = await env.offer_store_data(std0, std1)
    assert data_receipt.accepted

    ready_snapshot = await _wait_until(
        env,
        lambda snap: _int_out(snap, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(snap, "load_queue", "stAddrReadyVec_1") == 1
        and _int_out(snap, "load_queue", "stDataReadyVec_0") == 1
        and _int_out(snap, "load_queue", "stDataReadyVec_1") == 1,
        max_cycles=4,
        label="dual-lane ready vector bits",
    )
    assert expected_addr_valid_bit(sta0) == 1
    assert expected_addr_valid_bit(sta1) == 1
    assert expected_data_valid_bit(std0) == 1
    assert expected_data_valid_bit(std1) == 1
    for index in range(2, 64):
        assert _int_out(ready_snapshot, "load_queue", f"stAddrReadyVec_{index}") == 0
        assert _int_out(ready_snapshot, "load_queue", f"stDataReadyVec_{index}") == 0

    # The contiguous prefix may cross at most 4 entries per cycle; after the
    # two ready slots 0 and 1 it must settle at value 2 with zero flags.
    prefix_snapshot = await _wait_until(
        env,
        lambda snap: _int_out(snap, "load_queue", "stAddrReadySqPtr_value") == 2,
        max_cycles=3,
        label="stAddrReadySqPtr prefix 2",
    )
    assert _int_out(prefix_snapshot, "load_queue", "stAddrReadySqPtr_first_flag") == 0
    assert _int_out(prefix_snapshot, "load_queue", "stAddrReadySqPtr_second_flag") == 0
    assert _int_out(prefix_snapshot, "load_queue", "stDataReadySqPtr_value") == 2

    _complete_tickets(env, addr_receipt, "dual-lane STA ready bits observed")
    _complete_tickets(env, attr_receipt, "dual-lane paired S2 attributes applied")
    _complete_tickets(env, data_receipt, "dual-lane STD data ready bits observed")

    # Without preCommit/retired permission the slots must not be written out.
    for _ in range(3):
        snapshot = await env.wait_cycles(1)
        assert _int_out(snapshot, "sbuffer_req_0", "valid") == 0
        assert _int_out(snapshot, "sbuffer_req_1", "valid") == 0
        assert _int_out(snapshot, "sq_deq", "valid") == 0

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-WRITE-STA-LANE")
@pytest.mark.scenario("PSQ-STAGE-TLB-RETRY")
async def test_sta_first_last_request_and_tlb_miss_retry(env):
    await _reset_env(env)
    env.set_vsq_pointers(_no_permission_vsq(2))
    env.configure_downstream(DownstreamControl.accepting())

    first = StoreAddressTxn(
        lane=0, sq_idx=0, fu_op_type=0, tlb_miss=0, vaddr=0x100C,
        paddr=0x8100C, size=3, is_hyper=0, is_unalign=1,
        cross16_byte=1, is_last_request=0,
    )
    first_receipt = await env.offer_store_addr(first)
    assert first_receipt.accepted
    first_attr = StoreAddressAttrTxn(
        lane=0, nc=0, mmio=0, mem_back_type_mm=1,
        has_exception=0, is_last_request=0,
    )
    first_attr_receipt = await env.offer_store_addr_attr(first_attr)
    assert first_attr_receipt.accepted
    after_first = await env.wait_cycles(1)
    assert expected_addr_valid_bit(first) == 0
    assert _int_out(after_first, "load_queue", "stAddrReadyVec_0") == 0
    env.complete_transaction(first_receipt.ticket, reason="first split request saved without addrValid")
    env.complete_transaction(first_attr_receipt.ticket, reason="paired S2 attributes applied for first request")

    last = StoreAddressTxn(
        lane=0, sq_idx=0, fu_op_type=0, tlb_miss=0, vaddr=0x100C,
        paddr=0x8100C, size=3, is_hyper=0, is_unalign=1,
        cross16_byte=1, is_last_request=1,
    )
    last_receipt = await env.offer_store_addr(last)
    assert last_receipt.accepted
    last_attr = StoreAddressAttrTxn(
        lane=0, nc=0, mmio=0, mem_back_type_mm=1,
        has_exception=0, is_last_request=1,
    )
    last_attr_receipt = await env.offer_store_addr_attr(last_attr)
    assert last_attr_receipt.accepted
    ready_snapshot = await _wait_until(
        env,
        lambda snap: _int_out(snap, "load_queue", "stAddrReadyVec_0") == 1,
        max_cycles=4,
        label="stAddrReadyVec_0 after last request",
    )
    assert expected_addr_valid_bit(last) == 1
    assert _int_out(ready_snapshot, "load_queue", "stAddrReadyVec_0") == 1
    env.complete_transaction(last_receipt.ticket, reason="last request sets addrValid")
    env.complete_transaction(last_attr_receipt.ticket, reason="paired S2 attributes applied for last request")

    miss = StoreAddressTxn(
        lane=1, sq_idx=1, fu_op_type=0, tlb_miss=1, vaddr=0x2000,
        paddr=0x82000, size=2, is_hyper=0, is_unalign=0,
        cross16_byte=0, is_last_request=1,
    )
    miss_receipt = await env.offer_store_addr(miss)
    assert miss_receipt.accepted
    after_miss = await env.wait_cycles(1)
    assert expected_addr_valid_bit(miss) == 0
    assert _int_out(after_miss, "load_queue", "stAddrReadyVec_1") == 0
    env.complete_transaction(miss_receipt.ticket, reason="tlbMiss suppresses addrValid")

    retry = StoreAddressTxn(
        lane=1, sq_idx=1, fu_op_type=0, tlb_miss=0, vaddr=0x2000,
        paddr=0x82000, size=2, is_hyper=0, is_unalign=0,
        cross16_byte=0, is_last_request=1,
    )
    retry_receipt = await env.offer_store_addr(retry)
    assert retry_receipt.accepted
    retry_attr = StoreAddressAttrTxn(
        lane=1, nc=0, mmio=0, mem_back_type_mm=1,
        has_exception=0, is_last_request=1,
    )
    retry_attr_receipt = await env.offer_store_addr_attr(retry_attr)
    assert retry_attr_receipt.accepted
    retry_ready = await _wait_until(
        env,
        lambda snap: _int_out(snap, "load_queue", "stAddrReadyVec_1") == 1,
        max_cycles=4,
        label="stAddrReadyVec_1 after TLB retry success",
    )
    assert expected_addr_valid_bit(retry) == 1
    assert _int_out(retry_ready, "load_queue", "stAddrReadyVec_1") == 1
    env.complete_transaction(retry_receipt.ticket, reason="TLB retry sets addrValid")
    env.complete_transaction(retry_attr_receipt.ticket, reason="paired S2 attributes applied after retry")

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-FORWARD-PIPE")
@pytest.mark.scenario("PSQ-STAGE-S2-PAIR")
async def test_forward_pipeline_no_match_kill_and_store_match(env):
    await _reset_env(env)
    env.set_vsq_pointers(_no_permission_vsq(1))
    env.configure_downstream(DownstreamControl.accepting())

    # 1) In-range forward query with no stored match: fixed-answer response.
    no_match = minimal_forward_query(lane=0, slot=1, vaddr=0x3000, size=3, paddr=0x83000)
    query_receipt = await env.offer_forward_query(no_match.query)
    assert query_receipt.accepted
    stage1_receipt = await env.offer_forward_stage1(no_match.stage1)
    assert stage1_receipt.accepted
    no_match_snapshot = await env.wait_cycles(1)
    expected_no_match = expected_forward_no_match_fields()
    actual_no_match = {
        field: _int_out(no_match_snapshot, "forward_0", field)
        for field in expected_no_match
    }
    env.checker.compare_values(
        "forward_0.no_match", expected_no_match, actual_no_match
    )

    # 2) s1Kill cancels the paired query: no S2 response on the due cycle.
    killed = minimal_forward_query(
        lane=1, slot=1, vaddr=0x3000, size=3, paddr=0x83000, kill=1
    )
    killed_query = await env.offer_forward_query(killed.query)
    assert killed_query.accepted
    killed_stage1 = await env.offer_forward_stage1(killed.stage1)
    assert killed_stage1.accepted
    killed_snapshot = await env.wait_cycles(1)
    assert _int_out(killed_snapshot, "forward_1", "s2Resp_valid") == 0
    killed_ticket = _ticket_by_uid(env, killed_query.ticket.uid)
    assert killed_ticket["status"] == "cancelled"
    assert killed_ticket["cancel_reason"] == "s1Kill"

    # 3) Store a known cacheable slot in the queried age window without
    #    permission to dequeue, then check the independent byte oracle on S2.
    store_addr = StoreAddressTxn(
        lane=0, sq_idx=0, fu_op_type=0, tlb_miss=0, vaddr=0x1000,
        paddr=0x81000, size=3, is_hyper=0, is_unalign=0,
        cross16_byte=0, is_last_request=1,
    )
    store_attr = StoreAddressAttrTxn(
        lane=0, nc=0, mmio=0, mem_back_type_mm=1,
        has_exception=0, is_last_request=1,
    )
    store_data = StoreDataTxn(
        lane=0, sq_idx=0, fu_op_type=0,
        data=0x0011223344556677_8899AABBCCDDEEFF,
    )
    addr_receipt = await env.offer_store_addr(store_addr)
    assert addr_receipt.accepted
    attr_receipt = await env.offer_store_addr_attr(store_attr)
    assert attr_receipt.accepted
    data_receipt = await env.offer_store_data(store_data)
    assert data_receipt.accepted
    await _wait_until(
        env,
        lambda snap: _int_out(snap, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(snap, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=4,
        label="stored slot ready before forward query",
    )
    _complete_tickets(env, addr_receipt, "stored slot addr ready observed")
    _complete_tickets(env, attr_receipt, "stored slot paired S2 attributes applied")
    _complete_tickets(env, data_receipt, "stored slot data ready observed")

    match = minimal_forward_query(
        lane=2, slot=1, vaddr=store_addr.vaddr, size=store_addr.size,
        paddr=store_addr.paddr,
    )
    match_query = await env.offer_forward_query(match.query)
    assert match_query.accepted
    match_stage1 = await env.offer_forward_stage1(match.stage1)
    assert match_stage1.accepted
    match_snapshot = await env.wait_cycles(1)
    assert _int_out(match_snapshot, "forward_2", "s2Resp_valid") == 1
    assert _int_out(match_snapshot, "forward_2", "s2Resp_forwardInvalid") == 0
    assert _int_out(match_snapshot, "forward_2", "s2Resp_matchInvalid") == 0
    assert _int_out(match_snapshot, "forward_2", "s2Resp_addrInvalid_valid") == 0
    assert _int_out(match_snapshot, "forward_2", "s2Resp_dataInvalid_valid") == 0
    expected_bytes = expected_raw_input_bytes(store_data, count=store_addr.size_bytes)
    expected_mask = (1 << store_addr.size_bytes) - 1
    actual_mask = 0
    for index in range(16):
        if _int_out(match_snapshot, "forward_2", f"s2Resp_forwardMask_{index}") == 1:
            actual_mask |= 1 << index
    env.checker.compare_values("forward_2.match_mask", expected_mask, actual_mask)
    for index, expected_byte in expected_bytes.items():
        actual_byte = _int_out(match_snapshot, "forward_2", f"s2Resp_forwardData_{index}")
        env.checker.compare_values(
            f"forward_2.match_data_{index}", expected_byte, actual_byte
        )
    match_ticket = _ticket_by_uid(env, match_query.ticket.uid)
    assert match_ticket["status"] == "completed"

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-STAGE-S2-PAIR")
@pytest.mark.scenario("PSQ-PERMIT-EXCEPTION")
async def test_s2_exception_blocks_write_and_unpaired_probe_is_ignored(env):
    await _reset_env(env)

    # Negative pairing probe: an S2 attribute with no previous-cycle same-lane
    # STA must not be accepted and must not alter any slot.
    probe_attr = StoreAddressAttrTxn(
        lane=0, nc=0, mmio=0, mem_back_type_mm=1,
        has_exception=1, is_last_request=1,
    )
    probe = await env.offer_store_addr_attr(probe_attr, require_pairing=False)
    assert probe.accepted is False
    assert probe[0].reason == "unpaired_s2_no_previous_sta"
    env.cancel_transaction(probe.ticket, reason="unpaired S2 probe with no previous STA")

    case = minimal_legal_store()
    env.set_vsq_pointers(case.vsq)
    env.configure_downstream(case.downstream)

    exception_attr = StoreAddressAttrTxn(
        lane=0, nc=0, mmio=0, mem_back_type_mm=1,
        has_exception=1, is_last_request=1,
    )
    addr_receipt = await env.offer_store_addr(case.address)
    assert addr_receipt.accepted
    attr_receipt = await env.offer_store_addr_attr(exception_attr)
    assert attr_receipt.accepted
    data_receipt = await env.offer_store_data(case.data)
    assert data_receipt.accepted

    ready_snapshot = await _wait_until(
        env,
        lambda snap: _int_out(snap, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(snap, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=4,
        label="exception slot ready bits",
    )
    assert _int_out(ready_snapshot, "load_queue", "stAddrReadyVec_0") == 1
    assert _int_out(ready_snapshot, "load_queue", "stDataReadyVec_0") == 1
    _complete_tickets(env, addr_receipt, "exception slot addr ready observed")
    _complete_tickets(env, attr_receipt, "exception S2 attribute paired and applied")
    _complete_tickets(env, data_receipt, "exception slot data ready observed")

    quiet_channels = (
        ("sbuffer_req_0", "valid"),
        ("sbuffer_req_1", "valid"),
        ("dcache", "req_valid"),
        ("uncache", "req_valid"),
        ("writeback", "valid"),
        ("sq_deq", "valid"),
    )
    for _ in range(6):
        snapshot = await env.wait_cycles(1)
        for channel, field in quiet_channels:
            value = _int_out(snapshot, channel, field)
            assert value == 0, (
                f"hasException slot must not write out: {channel}.{field}={value}"
            )

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-IFACE-DECOUPLED")
@pytest.mark.scenario("PSQ-DEQ-ESB")
@pytest.mark.scenario("PSQ-DEQ-ORDINARY")
async def test_sbuffer_backpressure_holds_request_then_fires(env):
    await _reset_env(env)
    case = minimal_legal_store()
    env.set_vsq_pointers(case.vsq)
    env.configure_downstream(
        DownstreamControl.accepting(sbuffer_ready_0=0, sbuffer_ready_1=0)
    )

    addr_receipt = await env.offer_store_addr(case.address)
    assert addr_receipt.accepted
    attr_receipt = await env.offer_store_addr_attr(case.attributes)
    assert attr_receipt.accepted
    data_receipt = await env.offer_store_data(case.data)
    assert data_receipt.accepted
    await _wait_until(
        env,
        lambda snap: _int_out(snap, "load_queue", "stAddrReadyVec_0") == 1
        and _int_out(snap, "load_queue", "stDataReadyVec_0") == 1,
        max_cycles=4,
        label="ready bits before backpressure hold",
    )
    env.complete_transaction(addr_receipt.ticket, reason="addrReadyVec_0 observed")
    env.complete_transaction(attr_receipt.ticket, reason="paired S2 attributes applied")
    env.complete_transaction(data_receipt.ticket, reason="dataReadyVec_0 observed")

    hold_snapshot = await _wait_until(
        env,
        lambda snap: _int_out(snap, "sbuffer_req_0", "valid") == 1,
        max_cycles=12,
        label="sbuffer_req_0 valid under backpressure",
    )
    assert _int_in(hold_snapshot, "sbuffer_req_0", "ready") == 0
    expected_sbuf = expected_aligned_store_sbuffer_fields(case.address, case.data)
    hold_payload = {
        "vaddr": _int_out(hold_snapshot, "sbuffer_req_0", "vaddr"),
        "data": _int_out(hold_snapshot, "sbuffer_req_0", "data"),
        "mask": _int_out(hold_snapshot, "sbuffer_req_0", "mask"),
        "addr": _int_out(hold_snapshot, "sbuffer_req_0", "addr"),
        "wline": _int_out(hold_snapshot, "sbuffer_req_0", "wline"),
    }
    for _ in range(2):
        held = await env.wait_cycles(1)
        assert _int_out(held, "sbuffer_req_0", "valid") == 1
        assert _int_in(held, "sbuffer_req_0", "ready") == 0
        actual_held = {
            "vaddr": _int_out(held, "sbuffer_req_0", "vaddr"),
            "data": _int_out(held, "sbuffer_req_0", "data"),
            "mask": _int_out(held, "sbuffer_req_0", "mask"),
            "addr": _int_out(held, "sbuffer_req_0", "addr"),
            "wline": _int_out(held, "sbuffer_req_0", "wline"),
        }
        env.checker.compare_values("sbuffer_req_0.hold_payload", hold_payload, actual_held)

    env.configure_downstream(DownstreamControl.accepting())
    fire_snapshot = await env.wait_cycles(1)
    assert _int_out(fire_snapshot, "sbuffer_req_0", "valid") == 1
    assert _int_in(fire_snapshot, "sbuffer_req_0", "ready") == 1
    actual_fire = {
        "vaddr": _int_out(fire_snapshot, "sbuffer_req_0", "vaddr"),
        "data": _int_out(fire_snapshot, "sbuffer_req_0", "data"),
        "mask": _int_out(fire_snapshot, "sbuffer_req_0", "mask"),
        "addr": _int_out(fire_snapshot, "sbuffer_req_0", "addr"),
        "wline": _int_out(fire_snapshot, "sbuffer_req_0", "wline"),
    }
    expected_fire = {
        "vaddr": case.address.vaddr,
        "data": expected_sbuf["data"],
        "mask": expected_sbuf["mask"],
        "addr": expected_sbuf["addr"],
        "wline": expected_sbuf["wline"],
    }
    env.checker.compare_values("sbuffer_req_0.fire_payload", expected_fire, actual_fire)

    release_snapshot = await _wait_until(
        env,
        lambda snap: _int_out(snap, "sq_deq", "valid") == 1,
        max_cycles=3,
        label="sq_deq release after Sbuffer credit",
    )
    expected_release = expected_single_slot_release_fields(0)
    actual_release = {
        name: _int_out(release_snapshot, "sq_deq", name)
        for name in expected_release
    }
    env.checker.compare_values("sq_deq.release_after_hold", expected_release, actual_release)

    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0


@pytest.mark.scenario("PSQ-STAGE-UQ-READY")
async def test_unalign_queue_ready_refusal_and_matching_acceptance(env):
    await _reset_env(env)
    env.configure_downstream(DownstreamControl.accepting())

    refused = UnalignQueueRequestTxn(
        lane=0, sq_idx=SqPtr(0, 0, 1), paddr=0x82000
    )
    refused_receipt = await env.offer_unalign_queue_req(
        refused, wait_for_ready=False
    )
    assert refused_receipt.accepted is False
    assert refused_receipt[0].reason == "ready=0"
    assert _int_out(refused_receipt.snapshot, "unalign_queue_req_0", "ready") == 0
    env.cancel_transaction(
        refused_receipt.ticket, reason="ready=0 negative UQ pointer probe"
    )

    accepted = UnalignQueueRequestTxn(
        lane=0, sq_idx=SqPtr(0, 0, 0), paddr=0x82000
    )
    accepted_receipt = await env.offer_unalign_queue_req(
        accepted, wait_for_ready=True, max_wait_cycles=4
    )
    assert accepted_receipt.accepted is True
    assert _int_out(accepted_receipt.snapshot, "unalign_queue_req_0", "ready") == 1
    accepted_uid = accepted_receipt.ticket.uid

    # Reset cancels the accepted UQ entry and clears its outstanding obligation.
    await env.reset(cycles=2)
    ticket = _ticket_by_uid(env, accepted_uid)
    assert ticket["status"] == "cancelled"
    assert ticket["cancel_reason"] == "reset"
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=2)
    assert status["transactions"]["counts"]["outstanding"] == 0
