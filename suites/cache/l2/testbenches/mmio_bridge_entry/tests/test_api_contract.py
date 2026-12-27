"""Self-checks for the semantic transaction API, without DUT feature credit."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.mmio_bridge_entry.checker import ObligationError
from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import (
    Completion,
    EdgeExpectation,
    Handshake,
    Outputs,
    Request,
    Response,
    RxData,
    RxResponse,
    TxRequest,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

IDLE = Outputs(request_ready=True)
READ_RELEASED = Outputs(request_ready=True, is_read=True)
READ_WAIT = Outputs(
    request_ready=False,
    rx_data_ready=True,
    waiting_for_receipt=True,
    is_read=True,
)

REQUEST = Request(
    uid=91,
    opcode=4,
    size=3,
    source=0x15,
    address=0x123456780010,
    mm=False,
    nc=False,
    mask=0xFF,
    data=0,
    corrupt=False,
)
COMPLETION = Completion(
    tx_requests=1,
    rx_data=1,
    tx_data=0,
    read_receipt=True,
    budget=12,
)
TX_REQUEST = TxRequest(
    txn_id=1,
    opcode=4,
    size=3,
    address=REQUEST.address,
    allow_retry=True,
    order=3,
    credit_type=0,
    device=True,
    ewa=False,
)
PRESENTED = Outputs(
    request_ready=False,
    is_read=True,
    tx_request=TX_REQUEST,
)

READ_BLOCK = bytes((
    *range(0x10, 0x18),
    *range(0x20, 0x28),
    *range(0x30, 0x38),
    *range(0x40, 0x48),
))
READ_DATA = RxData(
    error=0,
    data=int.from_bytes(READ_BLOCK, "little"),
    data_check=0x96699696,
    poison=0,
)
READ_LANE = 0x3736353433323130
RECEIPT = RxResponse(
    source=0x132,
    opcode=8,
    error=0,
    dbid=0,
    credit_type=0,
    trace=False,
)
RESPONSE = Response(
    opcode=1,
    size=REQUEST.size,
    source=REQUEST.source,
    denied=False,
    data=READ_LANE,
    corrupt=False,
)
PRESENTED_RESULT = Outputs(
    request_ready=False,
    is_read=True,
    response=RESPONSE,
)

OFFER_EXPECTED = EdgeExpectation(
    IDLE,
    PRESENTED,
    owner_uid=REQUEST.uid,
    fires=frozenset({Handshake.REQUEST}),
)
TX_REQUEST_EXPECTED = EdgeExpectation(
    PRESENTED,
    READ_WAIT,
    owner_uid=REQUEST.uid,
    fires=frozenset({Handshake.TX_REQUEST}),
)
RESULT_EXPECTED = EdgeExpectation(
    READ_WAIT,
    PRESENTED_RESULT,
    owner_uid=REQUEST.uid,
    fires=frozenset({Handshake.RX_DATA}),
)
CONSUME_EXPECTED = EdgeExpectation(
    PRESENTED_RESULT,
    READ_RELEASED,
    owner_uid=REQUEST.uid,
    fires=frozenset({Handshake.RESPONSE}),
)


def test_transaction_fields_reject_missing_and_unknown_values():
    with pytest.raises(TypeError, match=r"missing .*corrupt"):
        Request(
            91,
            4,
            3,
            0x15,
            0x123456780010,
            False,
            False,
            0xFF,
            0,
        )
    with pytest.raises(
        TypeError,
        match="unexpected keyword argument 'unexpected'",
    ):
        Request(
            **{
                **REQUEST.__dict__,
                "unexpected": True,
            }
        )
    with pytest.raises(TypeError, match=r"missing .*read_receipt"):
        Completion(
            tx_requests=1,
            rx_data=1,
            tx_data=0,
        )
    with pytest.raises(
        TypeError,
        match="unexpected keyword argument 'unexpected'",
    ):
        Completion(
            tx_requests=1,
            rx_data=1,
            tx_data=0,
            read_receipt=True,
            unexpected=True,
        )


async def test_api_rejects_missing_identity_and_invalid_domain(mmio_bridge_entry_env):
    with pytest.raises(ValueError, match="entry_id is required"):
        await mmio_bridge_entry_env.offer(REQUEST, COMPLETION, OFFER_EXPECTED)
    with pytest.raises(KeyError):
        mmio_bridge_entry_env.progress(REQUEST.uid)

    with pytest.raises(
        TypeError,
        match="unexpected keyword argument 'unexpected'",
    ):
        await mmio_bridge_entry_env.offer(
            REQUEST,
            COMPLETION,
            OFFER_EXPECTED,
            entry_id=1,
            unexpected=True,
        )
    with pytest.raises(ValueError, match="uid is required"):
        await mmio_bridge_entry_env.exchange(IDLE, consume_response=True)
    with pytest.raises(ValueError, match="no transaction"):
        await mmio_bridge_entry_env.exchange(
            IDLE,
            uid=404,
            consume_response=True,
        )

    invalid = replace(REQUEST, opcode=0xF)
    with pytest.raises(ValueError, match="request.opcode"):
        await mmio_bridge_entry_env.offer(
            invalid,
            COMPLETION,
            EdgeExpectation(IDLE, IDLE),
            entry_id=1,
        )
    with pytest.raises(KeyError):
        mmio_bridge_entry_env.progress(invalid.uid)
    await mmio_bridge_entry_env.finish()


async def test_minimal_read_api_distinguishes_lifecycle(mmio_bridge_entry_env):
    offered = await mmio_bridge_entry_env.offer(
        REQUEST,
        COMPLETION,
        OFFER_EXPECTED,
        entry_id=1,
    )
    assert offered.request_emitted
    assert offered.request_accepted
    assert not offered.response_returned
    assert not offered.response_consumed
    assert not offered.finished
    accepted = mmio_bridge_entry_env.require_accepted(REQUEST.uid)
    assert accepted.accepted_at == accepted.offered_at
    with pytest.raises(ObligationError, match="not finished"):
        mmio_bridge_entry_env.require_finished(REQUEST.uid)

    with pytest.raises(ValueError, match="entry_id changed"):
        await mmio_bridge_entry_env.exchange(
            TX_REQUEST_EXPECTED,
            uid=REQUEST.uid,
            entry_id=0,
            accept_tx_request=True,
        )

    sent = await mmio_bridge_entry_env.exchange(
        TX_REQUEST_EXPECTED,
        uid=REQUEST.uid,
        accept_tx_request=True,
    )
    assert not sent.request_emitted
    assert not sent.request_accepted
    assert not sent.response_returned
    assert not sent.finished
    assert sent.outputs == READ_WAIT

    returned = await mmio_bridge_entry_env.exchange(
        RESULT_EXPECTED,
        uid=REQUEST.uid,
        return_rx_data=READ_DATA,
        return_rx_response=RECEIPT,
        consume_response=True,
    )
    assert returned.response_returned
    assert not returned.response_consumed
    assert not returned.finished
    assert returned.outputs.response == RESPONSE
    assert mmio_bridge_entry_env.require_response_returned(REQUEST.uid).response_observed_at == 6
    with pytest.raises(ObligationError, match="not been consumed"):
        mmio_bridge_entry_env.require_response_consumed(REQUEST.uid)

    consumed = await mmio_bridge_entry_env.exchange(
        CONSUME_EXPECTED,
        uid=REQUEST.uid,
        consume_response=True,
    )
    assert consumed.response_returned
    assert consumed.response_consumed
    assert consumed.finished
    assert consumed.progress.response_consumed_at == 7
    assert consumed.progress.released_at == 7
    finished = await mmio_bridge_entry_env.finish_transaction(REQUEST.uid)
    assert finished.cancelled_at is None
    assert (finished.tx_requests, finished.rx_data, finished.tx_data) == (
        1,
        1,
        0,
    )
    assert finished.receipt_effects == 1
