"""Public transaction API self-checks (stage 9: basic_api_implementation).

These tests prove the public API contract delivered in ``ut_project/env``:

* strict request validation rejects unknown keys, missing required keys,
  wrong types and out-of-range values before touching any pin;
* the four stages (offered, accepted, response, completion) are distinct
  objects/observations, not aliases of one call;
* a response records the sampled width of this build while the independent
  expected result keeps specification precision and is derived from the
  request/spec only;
* empty/blocked cases are bounded with explicit timeouts, never unbounded
  waits or "wait until equal to expected" polling;
* the two minimal legal transactions from the verification specification
  (T-MIN-WRITE, T-MIN-READ) run end to end on the real DUT.

They are API/environment self-checks (``@pytest.mark.selftest`` and
``@pytest.mark.envcheck``), not DUT functional scenario coverage.
"""

from dataclasses import replace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.llc.testbenches.response_unit.env import (
    Completion,
    CompletionTimeout,
    IllegalValueError,
    MissingFieldError,
    OfferReceipt,
    Request,
    ResponseRecord,
    ResponseTimeout,
    UnknownFieldError,
    expected_respinfo_after_alloc,
    expected_txdat,
    expected_txrsp,
    minimal_read_requests,
    minimal_response_request,
    txrsp_chi_opcode,
)


# ---------------------------------------------------------------------------
# Request validation (no DUT)
# ---------------------------------------------------------------------------


def test_request_rejects_unknown_keys_missing_keys_and_bad_ranges(response_unit_native_dut):
    """Validation fails at construction, before any pin is driven."""
    base = minimal_response_request()
    fields = dict(base.fields)

    # unknown top-level key
    with pytest.raises(UnknownFieldError, match="unknown"):
        Request.build("alloc_s4", **{**fields, "unexpected": 1})

    # missing top-level required key
    without_state = dict(fields)
    without_state.pop("state_w_comp")
    with pytest.raises(MissingFieldError, match="state_w_comp"):
        Request.build("alloc_s4", **without_state)

    # unknown nested task key and missing nested task key
    bad_task = dict(fields["task"])
    bad_task["bogusTaskField"] = 0
    with pytest.raises(UnknownFieldError, match="bogusTaskField"):
        Request.build("alloc_s4", **{**fields, "task": bad_task})

    short_task = dict(fields["task"])
    short_task.pop("reqID")
    with pytest.raises(MissingFieldError, match="reqID"):
        Request.build("alloc_s4", **{**fields, "task": short_task})

    # out-of-range width, including the first illegal value past the width
    wide_task = dict(fields["task"])
    wide_task["txnID"] = 1 << 12
    with pytest.raises(IllegalValueError, match="txnID"):
        Request.build("alloc_s4", **{**fields, "task": wide_task})

    wide_task["txnID"] = -1
    with pytest.raises(IllegalValueError, match="txnID"):
        Request.build("alloc_s4", **{**fields, "task": wide_task})

    # non-integer values (bool is rejected too because type(value) is not int)
    with pytest.raises(IllegalValueError, match="int"):
        Request.build("bypass0", txnID="0x833", opcode=0x4, data=0)
    with pytest.raises(IllegalValueError, match="int"):
        Request.build("bypass0", txnID=True, opcode=0x4, data=0)

    # unknown kind and illegal read opcode for the write-response builder
    with pytest.raises(IllegalValueError, match="unknown request kind"):
        Request.build("nonsense")
    with pytest.raises(IllegalValueError, match="read opcode"):
        minimal_response_request(chi_opcode=0x07)


def test_request_accepts_width_boundaries_and_encodes_to_cycle_inputs(response_unit_native_dut):
    """Full-width boundary values are accepted and encoded without truncation."""
    top_txn = (1 << 12) - 1
    full_data = (1 << 256) - 1
    data_event = Request.build(
        "bypass0", txnID=top_txn, opcode=0x4, data=full_data
    )
    assert data_event.identity == top_txn
    cycle = data_event.to_cycle_inputs()
    assert cycle.bypass0 is not None
    assert cycle.bypass0.txnID == top_txn
    assert cycle.bypass0.data == full_data

    alloc_event = Request.build(
        "alloc_s4",
        state_w_datRsp=1,
        state_w_snpRsp=1,
        state_w_compack=1,
        state_w_comp=1,
        is_miss=0,
        task=minimal_response_request().fields["task"],
    )
    assert alloc_event.identity == 0x833
    assert alloc_event.to_cycle_inputs().s4 is not None


# ---------------------------------------------------------------------------
# Independent expectations (no DUT reads)
# ---------------------------------------------------------------------------


def test_independent_respinfo_and_txrsp_expectations_keep_spec_precision(response_unit_native_dut):
    """Expected values are derived from the request/spec at full width."""
    request = minimal_response_request()
    slot = expected_respinfo_after_alloc(request)
    assert (
        slot.valid,
        slot.set,
        slot.tag,
        slot.opcode,
        slot.reqID,
    ) == (1, 0x123, 0x456, 0x00, 0x833)
    assert (slot.w_snpRsp, slot.w_compdata, slot.w_compack, slot.is_miss) == (
        1,
        1,
        1,
        0,
    )

    expected = expected_txrsp(request.fields["task"], is_miss=request.fields["is_miss"])
    assert expected.channel == "txrsp"
    assert expected.fields["valid"] == 1
    assert expected.fields["txnID"] == 0x833  # bit 11 of the 12-bit txnID is kept
    assert expected.fields["tgtID"] == 0x111
    assert expected.fields["srcID"] == 0x222
    assert expected.fields["dbID"] == 0x444
    assert expected.fields["resp"] == 0b011
    assert expected.fields["fwdState"] == 0b101
    assert expected.fields["pCrdType"] == 0xA
    assert expected.fields["chiOpcode"] == 0x04

    # staged RTL ResponseUnit.sv:8346-8349 computes {6'h2, cond}:
    # cond=1 -> 7'h05, cond=0 -> 7'h04.
    assert txrsp_chi_opcode(0x1B, 0) == 0x05
    assert txrsp_chi_opcode(0x17, 0) == 0x05
    assert txrsp_chi_opcode(0x42, 1) == 0x05
    assert txrsp_chi_opcode(0x42, 0) == 0x04
    assert txrsp_chi_opcode(0x00, 0) == 0x04


def test_independent_read_expectation_and_alloc_s6_forced_fields(response_unit_native_dut):
    """The read txdat expectation keeps 256-bit data precision and identity."""
    alloc, bypass = minimal_read_requests(data_0=(1 << 255) | 0xD00D)
    assert alloc.fields["task"]["chiOpcode"] == 0x07
    assert alloc.fields["state_w_datRsp"] == 0
    assert bypass.fields["txnID"] == alloc.fields["task"]["reqID"]

    expected = expected_txdat(
        alloc.fields["task"],
        data_0=bypass.fields["data"],
        data_1=0,
    )
    assert expected.fields["valid"] == 1
    assert expected.fields["txnID"] == 0x833
    assert expected.fields["homeNID"] == 0x333
    assert expected.fields["data_0"].bit_length() == 256
    assert expected.fields["data_1"] == 0

    s6_request = Request.build(
        "alloc_s6",
        state_w_snpRsp=0,
        data_0=1,
        data_1=2,
        task=minimal_response_request().fields["task"],
    )
    s6_slot = expected_respinfo_after_alloc(s6_request)
    assert (s6_slot.w_snpRsp, s6_slot.w_compdata, s6_slot.w_compack, s6_slot.is_miss) == (
        0,
        1,
        0,
        0,
    )


# ---------------------------------------------------------------------------
# Four-stage lifecycle on the real DUT
# ---------------------------------------------------------------------------


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_minimal_write_transaction_distinguishes_four_stages(response_unit_env):
    """T-MIN-WRITE: offered -> accepted -> txrsp response -> released completion."""
    await response_unit_env.reset()
    request = response_unit_env.request(
        "alloc_s4",
        **dict(minimal_response_request().fields),
    )

    # Stage 1: offered means the request was driven, not that it was consumed.
    receipt = await response_unit_env.offer(request)
    assert isinstance(receipt, OfferReceipt)
    assert receipt.snapshot.respinfo.valid_mask == 0
    assert receipt.snapshot.txrsp.valid == 0

    # Stage 2: accepted means a previously free slot now carries the request.
    acceptance = await response_unit_env.await_accept(receipt)
    assert acceptance.accepted
    assert acceptance.slot == 0
    assert acceptance.cycle > receipt.cycle
    expected_slot = expected_respinfo_after_alloc(request)
    response_unit_env.check_respinfo_slot(
        "M-ALLOC-S4-LOAD",
        expected=expected_slot,
        snapshot=acceptance.snapshot,
        slot=acceptance.slot,
    )
    # One-field counterexample at the same comparison point is rejected.
    bad_snapshot = replace(
        acceptance.snapshot,
        respinfo=replace(
            acceptance.snapshot.respinfo,
            slots=tuple(
                replace(slot, reqID=slot.reqID ^ 0x1) if index == 0 else slot
                for index, slot in enumerate(acceptance.snapshot.respinfo.slots)
            ),
        ),
    )
    with pytest.raises(ScoreboardMismatch, match="M-ALLOC-S4-LOAD"):
        response_unit_env.check_respinfo_slot(
            "M-ALLOC-S4-LOAD",
            expected=expected_slot,
            snapshot=bad_snapshot,
            slot=0,
        )

    # Stage 3: the first ready/valid handshake records sampled widths while the
    # independent expectation keeps specification precision.
    response_unit_env.add_obligation("txrsp:0x833", "write response for txn 0x833")
    response = await response_unit_env.await_response(
        "txrsp", timeout_cycles=4, obligation="txrsp:0x833"
    )
    assert isinstance(response, ResponseRecord)
    assert response.channel == "txrsp"
    assert response.width_gaps == ()
    assert response.sampled_widths["txnID"] == 12
    assert "data_0" not in response.sampled_widths  # txrsp carries no data beat
    assert response.snapshot.txrsp.valid == 1
    expected_response = expected_txrsp(
        request.fields["task"], is_miss=request.fields["is_miss"]
    )
    response_unit_env.check_response(
        "M-TXRSP-FIELDS", expected=expected_response, record=response
    )
    bad_record = replace(
        response, payload=replace(response.payload, txnID=0x033)
    )
    with pytest.raises(ScoreboardMismatch, match="M-TXRSP-FIELDS"):
        response_unit_env.check_response(
            "M-TXRSP-FIELDS", expected=expected_response, record=bad_record
        )

    # Stage 4: completion means the accepted slot is observed released and no
    # obligation remains outstanding.
    completion = await response_unit_env.await_completion([acceptance.slot], timeout_cycles=4)
    assert isinstance(completion, Completion)
    assert completion.completed
    assert completion.slots == (0,)
    assert completion.snapshot.respinfo.slot(0).valid == 0
    assert completion.outstanding == ()
    final = await response_unit_env.finish(timeout_cycles=2, observe_cycles=1)
    assert final.respinfo.valid_mask == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_minimal_read_transaction_uses_independent_txdat_expectation(response_unit_env):
    """T-MIN-READ: s4 read + bypassData_0 -> txdat -> release."""
    await response_unit_env.reset()
    data_value = (1 << 255) | 0xD00D
    alloc, bypass = minimal_read_requests(data_0=data_value)

    alloc_receipt = await response_unit_env.offer(alloc)
    alloc_acceptance = await response_unit_env.await_accept(alloc_receipt)
    assert alloc_acceptance.accepted
    assert alloc_acceptance.slot == 0
    response_unit_env.check_respinfo_slot(
        "M-ALLOC-S4-FORCED",
        expected=expected_respinfo_after_alloc(alloc),
        snapshot=alloc_acceptance.snapshot,
        slot=alloc_acceptance.slot,
    )
    assert alloc_acceptance.snapshot.txdat.valid == 0  # w_datRsp still 0

    data_receipt = await response_unit_env.offer(bypass)
    data_acceptance = await response_unit_env.await_accept(data_receipt)
    assert data_acceptance.accepted
    assert data_acceptance.slot == 0
    assert data_acceptance.snapshot.txdat.valid == 1

    response = await response_unit_env.await_response("txdat", timeout_cycles=4)
    assert isinstance(response, ResponseRecord)
    assert response.channel == "txdat"
    assert response.width_gaps == ()
    assert response.sampled_widths["data_0"] == 256
    assert response.sampled_widths["txnID"] == 12
    expected = expected_txdat(
        alloc.fields["task"],
        data_0=bypass.fields["data"],
        data_1=0,
    )
    response_unit_env.check_response("M-TXDAT-FIELDS", expected=expected, record=response)

    completion = await response_unit_env.await_completion(
        [alloc_acceptance.slot], timeout_cycles=4
    )
    assert completion.completed
    assert completion.snapshot.respinfo.slot(0).valid == 0
    await response_unit_env.finish(timeout_cycles=2, observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_acceptance_reports_not_accepted_without_side_effects(response_unit_env):
    """An unmatched stream event is offered but not accepted and changes nothing."""
    await response_unit_env.reset()
    event = Request.build("bypass0", txnID=0xAA, opcode=0x4, data=0x1234)
    receipt = await response_unit_env.offer(event)
    acceptance = await response_unit_env.await_accept(receipt)
    assert not acceptance.accepted
    assert acceptance.slot is None
    assert "no valid slot" in acceptance.reason
    assert acceptance.snapshot.respinfo.valid_mask == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_full_slot_allocation_is_dropped_without_overwriting(response_unit_env):
    """A 17th allocation in a full table is offered but not accepted."""
    await response_unit_env.reset()
    for index in range(16):
        request = minimal_response_request(txn_id=index + 1)
        receipt = await response_unit_env.offer(request)
        acceptance = await response_unit_env.await_accept(receipt)
        assert acceptance.accepted
        assert acceptance.slot == index

    overflow = minimal_response_request(txn_id=0x999)
    receipt = await response_unit_env.offer(overflow)
    acceptance = await response_unit_env.await_accept(receipt)
    assert not acceptance.accepted
    assert acceptance.slot is None
    assert acceptance.snapshot.respinfo.valid_mask == 0xFFFF
    assert all(
        slot.reqID != 0x999 for slot in acceptance.snapshot.respinfo.slots
    )


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_bounded_response_timeout_advances_only_allowed_cycles(response_unit_env):
    """No response within the bound raises after exactly the allowed cycles."""
    await response_unit_env.reset()
    history_before = len(response_unit_env.history)
    with pytest.raises(ResponseTimeout, match="txrsp"):
        await response_unit_env.await_response("txrsp", timeout_cycles=3)
    assert len(response_unit_env.history) == history_before + 3


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_bounded_completion_timeout_for_unreleased_slot(response_unit_env):
    """A slot missing w_compack stays valid and completion times out boundedly."""
    await response_unit_env.reset()
    stalled_fields = dict(minimal_response_request().fields)
    stalled_fields["state_w_compack"] = 0
    stalled = Request.build("alloc_s4", **stalled_fields)

    receipt = await response_unit_env.offer(stalled)
    acceptance = await response_unit_env.await_accept(receipt)
    assert acceptance.accepted
    response = await response_unit_env.await_response("txrsp", timeout_cycles=4)
    assert response.payload.txnID == 0x833
    with pytest.raises(CompletionTimeout, match="not observed released"):
        await response_unit_env.await_completion([acceptance.slot], timeout_cycles=3)
