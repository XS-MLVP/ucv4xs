"""Transaction API validation and lifecycle self-checks.

Marked selftest/envcheck: these checks validate the environment transaction
interface itself and do not count as DUT functional scenario credit.
"""

from __future__ import annotations

import pytest

from env import (
    DownstreamControl,
    ForwardStage1Txn,
    StoreAddressAttrTxn,
    StoreAddressTxn,
    StoreDataTxn,
    TransactionFieldError,
    TransactionSequenceError,
    TransactionTimeoutError,
    UnalignQueueRequestTxn,
    SqPtr,
)
from transactions import (
    LegalDomainError,
    IllegalValueError,
    expected_addr_valid_bit,
    expected_data_valid_bit,
    expected_forward_no_match_fields,
    expected_raw_input_bytes,
    expected_single_slot_release_fields,
    minimal_forward_query,
    minimal_legal_store,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_transaction_unknown_and_missing_fields_rejected():
    base = dict(
        lane=0,
        sq_idx=0,
        fu_op_type=0,
        tlb_miss=0,
        vaddr=0x1000,
        paddr=0x81000,
        size=3,
        is_hyper=0,
        is_unalign=0,
        cross16_byte=0,
        is_last_request=1,
    )
    with pytest.raises(TransactionFieldError) as missing:
        StoreAddressTxn.from_mapping({k: v for k, v in base.items() if k != "paddr"})
    assert missing.value.missing == ("paddr",)
    assert missing.value.unknown == ()
    with pytest.raises(TransactionFieldError) as unknown:
        StoreAddressTxn.from_mapping({**base, "extra_field": 1})
    assert unknown.value.unknown == ("extra_field",)
    assert unknown.value.missing == ()
    txn = StoreAddressTxn.from_mapping(base)
    assert txn.size_bytes == 8
    assert txn.channel == "store_addr_0"


def test_transaction_legal_domain_and_width_validation():
    with pytest.raises(LegalDomainError):
        StoreAddressTxn(
            lane=0, sq_idx=0, fu_op_type=0, tlb_miss=0, vaddr=0x1000,
            paddr=0x81000, size=5, is_hyper=0, is_unalign=0,
            cross16_byte=0, is_last_request=1,
        )
    with pytest.raises(IllegalValueError):
        StoreDataTxn(lane=0, sq_idx=0, fu_op_type=0, data=1 << 128)
    with pytest.raises(IllegalValueError):
        SqPtr(first_flag=0, second_flag=2, value=0)
    with pytest.raises(LegalDomainError):
        StoreAddressAttrTxn(
            lane=0, nc=1, mmio=1, mem_back_type_mm=1,
            has_exception=0, is_last_request=1,
        )
    device_nc = StoreAddressAttrTxn(
        lane=0, nc=1, mmio=0, mem_back_type_mm=0,
        has_exception=0, is_last_request=1,
    )
    assert device_nc.memory_type_candidate == 5
    assert device_nc.memory_type_open is True


def test_minimal_transaction_factories_and_independent_criteria():
    case = minimal_legal_store()
    assert case.address.sq_idx == 0
    assert case.address.lane == 0
    assert case.attributes.memory_type_candidate == 0
    assert case.vsq.retired_ptr.value == 1
    assert expected_addr_valid_bit(case.address) == 1
    assert expected_addr_valid_bit(case.address, cancelled=True) == 0
    assert expected_data_valid_bit(case.data) == 1
    assert expected_raw_input_bytes(case.data, count=8)[0] == (
        case.data.data & 0xFF
    )
    release = expected_single_slot_release_fields(0)
    assert release == {
        "valid": 1,
        "bits": 1,
        "ptr_first_flag": 0,
        "ptr_second_flag": 0,
        "ptr_value": 1,
    }
    forward = minimal_forward_query(slot=1)
    assert forward.query.lane == 0
    assert forward.stage1.kill == 0
    no_match = expected_forward_no_match_fields()
    assert no_match["s2Resp_valid"] == 1
    assert no_match["s2Resp_forwardMask_0"] == 0
    assert len(no_match) == 5 + 32


async def test_env_transaction_sequence_rejections_and_lifecycle(env):
    await env.reset(cycles=2)
    case = minimal_legal_store()
    await env.offer_store_addr(case.address)
    await env.offer_store_addr_attr(case.attributes)
    await env.offer_store_data(case.data)

    summary = env.transaction_summary()
    assert summary["counts"]["offered"] == 3
    assert summary["counts"]["accepted"] == 3

    # same-cycle same-slot dual lane STA and unpaired S2 are rejected before drive
    txn0 = StoreAddressTxn(
        lane=0, sq_idx=2, fu_op_type=0, tlb_miss=0, vaddr=0x2000,
        paddr=0x82000, size=3, is_hyper=0, is_unalign=0,
        cross16_byte=0, is_last_request=1,
    )
    txn1 = StoreAddressTxn(
        lane=1, sq_idx=2, fu_op_type=0, tlb_miss=0, vaddr=0x2000,
        paddr=0x82000, size=3, is_hyper=0, is_unalign=0,
        cross16_byte=0, is_last_request=1,
    )
    with pytest.raises(TransactionSequenceError, match="same sq_idx"):
        await env.offer_store_addr(txn0, txn1)

    attr = StoreAddressAttrTxn(
        lane=0, nc=0, mmio=0, mem_back_type_mm=1,
        has_exception=0, is_last_request=1,
    )
    with pytest.raises(TransactionSequenceError, match="requires previous-cycle"):
        await env.offer_store_addr_attr(attr)
    probe = await env.offer_store_addr_attr(attr, require_pairing=False)
    assert probe[0].accepted is False
    assert probe[0].reason == "unpaired_s2_no_previous_sta"
    env.cancel_transaction(probe.ticket, reason="unpaired_probe_withdrawn")

    # settle the accepted store tickets explicitly after observing the ready bit
    snapshot = await env.wait_cycles(1)
    assert snapshot.output("load_queue", "stAddrReadyVec_0").value == 1
    assert snapshot.output("load_queue", "stDataReadyVec_0").value == 1
    for ticket in env.transaction_summary()["tickets"]:
        if ticket["status"] == "accepted":
            env.complete_transaction(ticket["uid"], reason="selftest_ready_observed")
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=0)
    assert status["transactions"]["counts"]["outstanding"] == 0


async def test_env_forward_minimal_no_match_lifecycle(env):
    await env.reset(cycles=2)
    case = minimal_forward_query(slot=1)
    query_receipt = await env.offer_forward_query(case.query)
    assert query_receipt.accepted
    stage1_receipt = await env.offer_forward_stage1(case.stage1)
    assert stage1_receipt.accepted
    snapshot = await env.wait_cycles(1)
    expected = expected_forward_no_match_fields()
    for field_name, expected_value in expected.items():
        actual = snapshot.output("forward_0", field_name)
        assert actual.is_known and actual.value == expected_value, (
            f"forward_0.{field_name} expected {expected_value} actual {actual.value}"
        )
    summary = env.transaction_summary()
    assert summary["counts"]["completed"] >= 2
    assert summary["counts"]["outstanding"] == 0
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=0)
    assert status["outstanding"]["forward_due"] == {}


async def test_env_unalign_queue_req_offered_not_accepted(env):
    await env.reset(cycles=2)
    # After reset addrReadyPtr=0; sqIdx=1 is not the addrReady pointer, so
    # UnalignQueue ready must be 0 and the offer stays offered-not-accepted.
    req = UnalignQueueRequestTxn(
        lane=0, sq_idx=SqPtr(0, 0, 1), paddr=0x82000
    )
    receipt = await env.offer_unalign_queue_req(
        req, wait_for_ready=False
    )
    assert receipt[0].accepted is False
    assert receipt[0].reason == "ready=0"
    summary = env.transaction_summary()
    assert summary["counts"]["offered"] == 1
    assert summary["counts"]["accepted"] == 0
    assert summary["counts"]["outstanding"] == 1
    env.cancel_transaction(receipt.ticket, reason="selftest_refused_probe")
    status = env.finish_obligations(timeout_cycles=4, observe_cycles=0)
    assert status["transactions"]["counts"]["outstanding"] == 0
