"""Transaction API and field-validation self-checks for LoadQueueRAR.

These cases exercise the public transaction API (emission, handshake
acceptance, one-cycle response and completion) and the strict transaction
boundary.  They are marked selftest/envcheck and do not count as DUT
functional scenario credit.
"""

from __future__ import annotations

import pytest

from env import QueryReceipt, QueryResponse, ResponseContractError
from model import partial_paddr_hash
from transactions import (
    CycleInputs,
    LqPtr,
    MissingFieldError,
    QueryRequest,
    Redirect,
    Release,
    RobPtr,
    TransactionError,
    UnknownFieldError,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_transaction_field_validation_rejects_missing_and_unknown_fields():
    """Strict mapping construction rejects missing/unknown/illegal fields."""
    with pytest.raises(MissingFieldError):
        RobPtr.from_mapping({"flag": 0, "value": 1})
    with pytest.raises(UnknownFieldError):
        RobPtr.from_mapping(
            {"flag": 0, "value": 1, "is_former": 0, "extra": 1}
        )
    with pytest.raises(MissingFieldError):
        QueryRequest.from_mapping(
            {
                "rob": {"flag": 0, "value": 1, "is_former": 0},
                "lq": {"flag": 0, "value": 0},
                "paddr": 0x40,
                "data_valid": 1,
            }
        )
    with pytest.raises(UnknownFieldError):
        Release.from_mapping({"paddr": 0x40, "size": 8})
    with pytest.raises(TransactionError):
        QueryRequest.from_mapping(
            {
                "rob": {"flag": 0, "value": 160, "is_former": 0},
                "lq": {"flag": 0, "value": 0},
                "paddr": 0x40,
                "data_valid": 1,
                "nc": 1,
            }
        )
    with pytest.raises(TransactionError):
        CycleInputs(
            queries=(QueryRequest(RobPtr(0, 1, 0), LqPtr(0, 0), 0x40), None, None),
            reset=1,
        )
    with pytest.raises(TransactionError):
        Redirect.from_mapping({"level": 0, "rob": {"flag": 0, "value": 1, "is_former": 0}, "x": 0})

    query = QueryRequest.from_mapping(
        {
            "rob": {"flag": 0, "value": 3, "is_former": 1},
            "lq": {"flag": 0, "value": 2},
            "paddr": 0x100040,
            "data_valid": 1,
            "nc": 0,
        }
    )
    assert query == QueryRequest(RobPtr(0, 3, 1), LqPtr(0, 2), 0x100040, 1, 0)
    cycle = CycleInputs.from_mapping(
        {
            "queries": [query, None, None],
            "revoke_last": [0, 0, 0],
            "revoke_last_last": [0, 0, 0],
            "redirect": None,
            "release": {"paddr": 0x100040},
            "ld_wb_ptr": {"flag": 0, "value": 0},
            "reset": 0,
        }
    )
    assert cycle.queries[0] == query
    assert cycle.release == Release(0x100040)


async def test_transaction_api_emission_acceptance_response_and_finish(env):
    """Exercise emission, handshake/allocation acceptance, response and finish."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    allocate = QueryRequest(
        rob=RobPtr(flag=0, value=10, is_former=0),
        lq=LqPtr(flag=0, value=5),
        paddr=0x123450,
        data_valid=1,
        nc=1,
    )
    receipt = await env.issue_query(allocate, lane=0)
    assert isinstance(receipt, QueryReceipt)
    assert receipt.emitted and receipt.req_ready == 1
    assert receipt.fired and receipt.accepted and receipt.allocated
    assert receipt.need_enqueue
    assert env.outstanding_responses() == 1
    response = await env.receive_response(receipt)
    assert isinstance(response, QueryResponse)
    assert response.valid == 1 and response.nuke == 0
    assert response.cycle == receipt.cycle + 1

    same_hash_paddr = 0x123450 ^ 0x3F
    assert partial_paddr_hash(same_hash_paddr) == partial_paddr_hash(allocate.paddr)
    positive = QueryRequest(
        rob=RobPtr(flag=0, value=5, is_former=0),
        lq=LqPtr(flag=0, value=0),
        paddr=same_hash_paddr,
        data_valid=0,
        nc=0,
    )
    pos_receipt = await env.issue_query(positive, lane=0)
    assert pos_receipt.fired and not pos_receipt.allocated
    assert not pos_receipt.need_enqueue
    pos_response = await env.receive_response(pos_receipt)
    assert pos_response.valid == 1 and pos_response.nuke == 1

    negative = QueryRequest(
        rob=RobPtr(flag=0, value=5, is_former=0),
        lq=LqPtr(flag=0, value=0),
        paddr=0x123450 ^ (1 << 6),
        data_valid=0,
        nc=0,
    )
    neg_receipt = await env.issue_query(negative, lane=1)
    assert neg_receipt.fired and not neg_receipt.allocated
    neg_response = await env.receive_response(neg_receipt)
    assert neg_response.valid == 1 and neg_response.nuke == 0

    summary = await env.finish(timeout_cycles=4, observe_cycles=2)
    assert summary.pending_responses == 0


async def test_response_window_is_read_at_contract_cycle_not_polled(env):
    """A response window outside the retained contract cycles is rejected."""
    await env.reset(assert_cycles=2, warmup_cycles=4)
    request = QueryRequest(
        rob=RobPtr(flag=0, value=2, is_former=0),
        lq=LqPtr(flag=0, value=1),
        paddr=0x200000,
        data_valid=0,
        nc=0,
    )
    receipt = await env.issue_query(request, lane=2)
    for _ in range(5):
        await env.step(env.idle_cycle())
    with pytest.raises(ResponseContractError):
        await env.receive_response(receipt)
    summary = await env.finish(timeout_cycles=2, observe_cycles=1)
    assert summary.pending_responses == 0
