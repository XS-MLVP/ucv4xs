"""Self-checks for the public transaction API (not DUT functional credit).

These tests validate the transaction boundary only: legal-domain checks,
unknown/missing field rejection, the separation of offer/accept/observe/finish,
and width recording.  They are marked selftest + envcheck so they do not count
as scenario execution or functional coverage.
"""

from __future__ import annotations

import pytest

from ut_project.env import (
    ContractGapError,
    EnqRequest,
    MissingFieldError,
    OutOfRangeError,
    TransactionOutstandingError,
    TransactionStateError,
    TransactionTimeoutError,
    UnknownFieldError,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def _base_enq_mapping() -> dict[str, int]:
    return {
        "lane": 0,
        "valid": 1,
        "need_alloc": 0b10,  # Store-only legal encoding (SC-ENQ-GATE-STORE)
        "rob_idx_flag": 0,
        "rob_idx_value": 0x07,
        "rob_idx_is_former": 0,
        "num_ls_elem": 1,
        "req_end_sq_idx_first_flag": 0,
        "req_end_sq_idx_second_flag": 0,
        "req_end_sq_idx_value": 0,
        "req_start_lq_idx_flag": 0,
        "req_start_lq_idx_value": 0,
    }


async def test_transaction_validation_rejects_unknown_missing_range_and_gap(env):
    """The transaction boundary rejects bad payloads instead of zero-filling."""
    base = _base_enq_mapping()
    req = env.transactions.validate_enq_request(base)
    assert isinstance(req, EnqRequest)
    port_fields = req.to_port_fields()
    assert len(port_fields) == 11
    assert port_fields["enq_needAlloc_0"] == 0b10
    assert port_fields["enq_req_0_valid"] == 1
    assert port_fields["enq_req_0_bits_uop_robIdx_value"] == 0x07
    assert port_fields["enq_req_0_bits_uop_numLsElem"] == 1
    assert port_fields["enq_req_0_bits_reqStartPtr_lqIdx_value"] == 0

    with pytest.raises(UnknownFieldError, match="bogus"):
        env.transactions.validate_enq_request({**base, "bogus": 1})
    missing = dict(base)
    del missing["rob_idx_value"]
    with pytest.raises(MissingFieldError, match="rob_idx_value"):
        env.transactions.validate_enq_request(missing)

    with pytest.raises(OutOfRangeError, match="lane"):
        env.transactions.validate_enq_request({**base, "lane": 8})
    with pytest.raises(OutOfRangeError, match="need_alloc"):
        env.transactions.validate_enq_request({**base, "need_alloc": 4})
    with pytest.raises(ContractGapError, match="SC-ENQ-GATE-DUAL"):
        env.transactions.validate_enq_request({**base, "need_alloc": 3})
    with pytest.raises(OutOfRangeError, match="rob_idx_value"):
        env.transactions.validate_enq_request({**base, "rob_idx_value": 256})
    with pytest.raises(OutOfRangeError, match="valid"):
        env.transactions.validate_enq_request({**base, "valid": 2})

    with pytest.raises(UnknownFieldError, match="not_a_field"):
        env.transactions.observe("status", ["not_a_field"])
    with pytest.raises(MissingFieldError, match="at least one"):
        env.transactions.observe("status", [])
    with pytest.raises(UnknownFieldError, match="unknown channel"):
        env.transactions.observe("no_such_channel", ["sqEmpty"])


async def test_transaction_issue_accept_observe_finish_wiring(env):
    """Offer, acceptance, observation and finish are distinct API events."""
    reset = await env.transactions.reset(assert_cycles=2, release_cycles=1)
    assert env.transactions.reset_done
    post_reset = env.transactions.observe(
        "status", ["sqEmpty"], cycle=reset.last_cycle, phase="post"
    )
    assert post_reset.value("sqEmpty") == 1
    assert post_reset.width("sqEmpty") == 1
    assert post_reset.expected_widths() == {"sqEmpty": 1}

    request = EnqRequest(**_base_enq_mapping())
    pending = env.transactions.issue_enq(request)
    assert pending.request_id >= 1
    assert pending.accepted is None
    assert env.transactions.pending_count == 1
    assert env.transactions.accepted_count == 0

    # finish must not auto-accept or hide an outstanding offer.
    with pytest.raises(TransactionOutstandingError, match="unaccepted request"):
        await env.transactions.finish(observe_cycles=0)
    # reset must not clear transaction debt either.
    with pytest.raises(TransactionStateError, match="pending"):
        await env.transactions.reset()

    accepted = await env.transactions.wait_accepted(pending, timeout_cycles=4)
    assert accepted.accepted is True
    assert accepted.reason == "valid_and_need_alloc"
    assert accepted.cycle_index == reset.last_cycle.index + 1
    assert env.transactions.pending_count == 0
    assert env.transactions.accepted_count == 1

    post_enq = env.transactions.observe(
        "status", ["sqEmpty"], cycle=accepted.cycle, phase="post"
    )
    assert post_enq.value("sqEmpty") == 0
    assert post_enq.width("sqEmpty") == 1
    assert post_enq.expected_widths() == {"sqEmpty": 1}
    post_enq.check_widths(env.checker, "M-ENQ-GATE-STORE-ALLOC", fields=["sqEmpty"])

    result = await env.transactions.finish(observe_cycles=2)
    assert result.ok is True
    assert result.accepted_count == 1
    assert result.response_count == 0
    assert result.observed_cycles == 2
    assert result.cycle_index == accepted.cycle_index + 2
    assert result.width_mismatches == {}


async def test_transaction_response_validation_and_timeout(env):
    """Response helpers reject bad selections and bound their wait."""
    await env.transactions.reset()

    with pytest.raises(UnknownFieldError, match="valid_field"):
        await env.transactions.wait_response(
            "rar_query",
            valid_field="not_a_valid_field",
            fields=["ldu_rarNukeQuery_0_resp_valid"],
            timeout_cycles=1,
        )
    with pytest.raises(UnknownFieldError, match="not_an_output"):
        await env.transactions.wait_response(
            "rar_query",
            valid_field="ldu_rarNukeQuery_0_resp_valid",
            fields=["not_an_output"],
            timeout_cycles=1,
        )
    with pytest.raises(TransactionStateError, match="accepted request"):
        env.transactions.expect_response(
            99,
            channel="rar_query",
            valid_field="ldu_rarNukeQuery_0_resp_valid",
            fields=["ldu_rarNukeQuery_0_resp_valid"],
        )
    with pytest.raises(TransactionTimeoutError, match="rar_query"):
        await env.transactions.wait_response(
            "rar_query",
            valid_field="ldu_rarNukeQuery_0_resp_valid",
            fields=["ldu_rarNukeQuery_0_resp_valid"],
            timeout_cycles=1,
        )
    # A timeout does not create or satisfy any obligation.
    assert env.transactions.outstanding_obligations == {}
