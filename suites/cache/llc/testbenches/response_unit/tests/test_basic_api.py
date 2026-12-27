"""Real-DUT basic transaction API functional tests (stage 12).

Each case is a functional scenario test for the public transaction API on the
real ResponseUnit DUT and links to an existing verification-spec scenario.  It
drives one minimal legal transaction end to end and checks:

* actual acceptance: a previously free slot holds the request identity;
* the contract-defined first response on the expected output channel;
* independent spec-precision expectations compared through ``ut_check``;
* bounded completion: the accepted slot is observed released and no obligation
  remains outstanding.

They are not environment self-checks (``@pytest.mark.selftest`` is absent).
"""

import pytest

from suites.cache.llc.testbenches.response_unit.coverage import sample_matrix_outcome
from suites.cache.llc.testbenches.response_unit.env import (
    expected_respinfo_after_alloc,
    expected_txdat,
    expected_txrsp,
    minimal_read_requests,
    minimal_response_request,
)


@pytest.mark.api
@pytest.mark.scenario("S-TX-RSP")
async def test_minimal_write_transaction_txrsp_first_response(response_unit_env):
    """T-MIN-WRITE: accepted s4 write -> first txrsp handshake -> release."""
    await response_unit_env.reset()
    request = response_unit_env.request("alloc_s4", **dict(minimal_response_request().fields))

    # Stage 1: the request is driven; nothing is visible before the edge.
    receipt = await response_unit_env.offer(request)
    assert receipt.snapshot.respinfo.valid_mask == 0

    # Stage 2: the DUT accepted it into the lowest free slot (slot 0).
    acceptance = await response_unit_env.await_accept(receipt)
    assert acceptance.accepted
    assert acceptance.slot == 0
    assert acceptance.snapshot.respinfo.valid_mask == 0x1

    expected_slot = expected_respinfo_after_alloc(request)
    actual_slot = acceptance.snapshot.respinfo.slot(acceptance.slot)
    assert {
        name: getattr(actual_slot, name) for name in expected_slot.as_dict()
    } == expected_slot.as_dict()

    # The contract-defined first response is presented on the cycle right
    # after acceptance: the slot is txrsp-eligible while s_comp == 0 and the
    # txdat channel stays idle.
    assert acceptance.snapshot.txrsp.valid == 1
    assert acceptance.snapshot.txrsp.txnID == request.fields["task"]["txnID"]
    assert acceptance.snapshot.txdat.valid == 0
    response_unit_env.compare(
        "M-TXRSP-MAP",
        expected={"chiOpcode": 0x04},
        actual={"chiOpcode": acceptance.snapshot.txrsp.chiOpcode},
    )
    sample_matrix_outcome(response_unit_env.coverage, "M-TXRSP-MAP", "other")

    # Stage 3: the first ready/valid handshake on txrsp is the first cycle
    # ready is driven, and its fields are compared independently.
    response_unit_env.add_obligation("txrsp:0x833", "write response for txn 0x833")
    response = await response_unit_env.await_response(
        "txrsp", timeout_cycles=4, obligation="txrsp:0x833"
    )
    assert response.cycle == acceptance.cycle + 1
    assert response.width_gaps == ()
    expected_response = expected_txrsp(
        request.fields["task"], is_miss=request.fields["is_miss"]
    )
    response_unit_env.check_response("M-TXRSP-FIELDS", expected=expected_response, record=response)
    sample_matrix_outcome(response_unit_env.coverage, "M-TXRSP-FIELDS")

    # Only txrsp fired; no spurious txdat or urgentRead handshake appeared.
    assert [channel for _, channel, _ in response_unit_env.fires()] == ["txrsp"]

    # Stage 4: bounded completion observes the slot released and no obligation.
    completion = await response_unit_env.await_completion([acceptance.slot], timeout_cycles=4)
    assert completion.completed
    assert completion.outstanding == ()
    assert completion.snapshot.respinfo.valid_mask == 0
    final = await response_unit_env.finish(timeout_cycles=2, observe_cycles=1)
    assert final.respinfo.valid_mask == 0


@pytest.mark.api
@pytest.mark.scenario("S-TX-DAT")
async def test_minimal_read_transaction_txdat_first_response(response_unit_env):
    """T-MIN-READ: accepted s4 read + bypass data -> first txdat handshake -> release."""
    await response_unit_env.reset()
    data_value = (1 << 255) | 0xD00D
    alloc, bypass = minimal_read_requests(data_0=data_value)

    alloc_receipt = await response_unit_env.offer(alloc)
    assert alloc_receipt.snapshot.respinfo.valid_mask == 0
    alloc_acceptance = await response_unit_env.await_accept(alloc_receipt)
    assert alloc_acceptance.accepted
    assert alloc_acceptance.slot == 0
    assert alloc_acceptance.snapshot.respinfo.valid_mask == 0x1

    expected_slot = expected_respinfo_after_alloc(alloc)
    actual_slot = alloc_acceptance.snapshot.respinfo.slot(alloc_acceptance.slot)
    assert {
        name: getattr(actual_slot, name) for name in expected_slot.as_dict()
    } == expected_slot.as_dict()
    # s4 forces w_datRsp=0, so the read slot is not txdat-eligible yet.
    assert alloc_acceptance.snapshot.txdat.valid == 0

    data_receipt = await response_unit_env.offer(bypass)
    data_acceptance = await response_unit_env.await_accept(data_receipt)
    assert data_acceptance.accepted
    assert data_acceptance.slot == alloc_acceptance.slot
    assert data_acceptance.snapshot.txdat.valid == 1
    response_unit_env.compare(
        "M-TXDAT-QUALIFY",
        expected={"valid": 1},
        actual={"valid": data_acceptance.snapshot.txdat.valid},
    )
    sample_matrix_outcome(response_unit_env.coverage, "M-TXDAT-QUALIFY", "0x7")

    # Stage 3: the first txdat handshake is the first cycle ready is driven
    # after the data beat made the slot eligible.
    response = await response_unit_env.await_response("txdat", timeout_cycles=4)
    assert response.cycle == data_acceptance.cycle + 1
    assert response.width_gaps == ()
    expected_response = expected_txdat(
        alloc.fields["task"],
        data_0=bypass.fields["data"],
        data_1=0,
    )
    response_unit_env.check_response("M-TXDAT-FIELDS", expected=expected_response, record=response)
    sample_matrix_outcome(response_unit_env.coverage, "M-TXDAT-FIELDS")

    assert [channel for _, channel, _ in response_unit_env.fires()] == ["txdat"]

    completion = await response_unit_env.await_completion([alloc_acceptance.slot], timeout_cycles=4)
    assert completion.completed
    assert completion.outstanding == ()
    assert completion.snapshot.respinfo.valid_mask == 0
    final = await response_unit_env.finish(timeout_cycles=2, observe_cycles=1)
    assert final.respinfo.valid_mask == 0
