"""Real-RTL controls for the fixture, not DUT feature or coverage credit."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.mmio_bridge_entry.checker import ObligationError
from suites.cache.l2.testbenches.mmio_bridge_entry.model import clean_read_response, clean_rx_data
from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import (
    Completion, EdgeExpectation, Handshake, Outputs, Request, Response,
    RxData, RxResponse, Stimulus, TxData, TxRequest,
)


pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]

IDLE = Outputs(request_ready=True)
READ_RELEASED = Outputs(request_ready=True, is_read=True)
READ_WAIT = Outputs(
    request_ready=False, rx_data_ready=True, waiting_for_receipt=True, is_read=True,
)
READ_BLOCK = bytes.fromhex(
    "0011223344556677 de00ad02be03ef04 9382f170a6b5c4d3 1032547698badcfe"
)
RECEIPT = RxResponse(source=0x132, opcode=8, error=0, dbid=0, credit_type=0, trace=False)


def edge(before, after, request, *fires, checkpoints=()):
    return EdgeExpectation(
        before, after, owner_uid=request.uid, fires=frozenset(fires),
        checkpoints=frozenset(checkpoints),
    )


async def begin_read(mmio_env, *, source=0x15, idle=IDLE):
    request = Request(
        uid=91, opcode=4, size=3, source=source, address=0x123456780010,
        mm=False, nc=False, mask=0xFF, data=0, corrupt=False,
    )
    # Fixed inferred transport vector. The payload oracle works from READ_BLOCK.
    tx = TxRequest(1, 4, 3, request.address, True, 3, 0, True, False)
    presented = Outputs(request_ready=False, is_read=True, tx_request=tx)
    await mmio_env.cycle(
        Stimulus(request=request, entry_id=1, tx_request_ready=True),
        edge(idle, presented, request, Handshake.REQUEST, checkpoints=("C-ENTRY",)),
        completion=Completion(tx_requests=1, rx_data=1, tx_data=0, read_receipt=True),
    )
    await mmio_env.cycle(
        Stimulus(entry_id=1),
        edge(presented, presented, request, checkpoints=("C-TXREQ-EDGE",)),
    )
    await mmio_env.cycle(
        Stimulus(entry_id=1, tx_request_ready=True),
        edge(presented, READ_WAIT, request, Handshake.TX_REQUEST,
             checkpoints=("C-TXREQ-FIELDS", "C-TXREQ-EDGE")),
    )
    return request


def read_result_edge(request):
    response = clean_read_response(request, READ_BLOCK)
    presented = Outputs(request_ready=False, is_read=True, response=response)
    # RXDAT and ReadReceipt arrive together. Upstream ready is already high,
    # so prematurely counting the new N^+ response as consumed is detectable.
    stimulus = Stimulus(
        entry_id=1, rx_data=clean_rx_data(READ_BLOCK), rx_response=RECEIPT, response_ready=True,
    )
    return stimulus, edge(
        READ_WAIT, presented, request, Handshake.RX_DATA,
        checkpoints=("C-RSP-RECEIPT", "C-RXDAT-EDGE", "C-RXDAT-LANE", "C-UPSTREAM-PRESENT"),
    )


async def consume_read(mmio_env, request, presented):
    await mmio_env.cycle(
        Stimulus(entry_id=1), edge(presented, presented, request),
    )
    await mmio_env.cycle(
        Stimulus(entry_id=1, response_ready=True),
        edge(presented, READ_RELEASED, request, Handshake.RESPONSE),
    )
    await mmio_env.finish()


async def test_read_receipt_and_data_same_edge(mmio_env):
    request = await begin_read(mmio_env)
    stimulus, expected = read_result_edge(request)
    observed = await mmio_env.cycle(stimulus, expected)
    assert observed.response.data == 0xD3C4B5A670F18293
    assert observed.response.source == request.source
    await consume_read(mmio_env, request, expected.after)


@pytest.mark.parametrize("bad_field", ("payload", "source", "uid", "handshake"))
async def test_bad_comparison_is_rejected_at_first_response(mmio_env, bad_field):
    request = await begin_read(mmio_env)
    stimulus, expected = read_result_edge(request)
    response = expected.after.response
    if bad_field == "payload":
        mismatched = replace(expected, after=replace(expected.after, response=replace(
            response, data=response.data ^ 1,
        )))
        location, label = "N^+ outputs", "data"
    elif bad_field == "source":
        mismatched = replace(expected, after=replace(expected.after, response=replace(
            response, source=response.source ^ 1,
        )))
        location, label = "N^+ outputs", "source"
    elif bad_field == "uid":
        mismatched = replace(expected, owner_uid=request.uid + 1)
        location, label = "edge owner UID", str(request.uid)
    else:
        mismatched = replace(expected, fires=expected.fires | {Handshake.RESPONSE})
        location, label = "N^- handshakes", "response"

    with pytest.raises(AssertionError) as caught:
        await mmio_env.cycle(stimulus, mismatched)
    assert label.lower() in str(caught.value).lower()
    assert any(f"edge 7, {location}" in note for note in caught.value.__notes__)


async def test_finish_rejects_outstanding_read(mmio_env):
    request = await begin_read(mmio_env)
    with pytest.raises(ObligationError, match=r"outstanding .* obligations") as caught:
        await mmio_env.finish()
    diagnostic = str(caught.value)
    assert f"uid={request.uid}" in diagnostic
    assert all(name in diagnostic for name in ("rx_data", "receipt_effect", "response", "release"))


async def test_reset_cancels_pending_response_and_allows_uid_reuse(mmio_env):
    old = await begin_read(mmio_env)
    stimulus, expected = read_result_edge(old)
    await mmio_env.cycle(stimulus, expected)
    # The old result is valid and still owed when reset takes effect.
    before_reset = mmio_env.progress(old.uid)
    await mmio_env.reset()
    cancelled = mmio_env.progress(old.uid, epoch=before_reset.epoch)
    assert cancelled.cancelled_at == before_reset.response_observed_at + 1
    assert cancelled.response_consumed_at is None and cancelled.released_at is None

    new = await begin_read(mmio_env, source=3)
    assert new.uid == old.uid and new.source != old.source
    assert mmio_env.progress(new.uid).epoch == before_reset.epoch + 1
    stimulus, expected = read_result_edge(new)
    observed = await mmio_env.cycle(stimulus, expected)
    assert observed.response.source == new.source
    await consume_read(mmio_env, new, expected.after)


async def test_write_data_handoff_and_release(mmio_env):
    request = Request(
        uid=7, opcode=0, size=3, source=9, address=0x2028,
        mm=True, nc=False, mask=0xFF, data=0x8877665544332211, corrupt=False,
    )
    outgoing = TxRequest(0, 0x1C, 3, 0x2028, True, 2, 0, False, True)
    tx_request = Outputs(request_ready=False, tx_request=outgoing)
    waiting = Outputs(request_ready=False)
    credit = RxResponse(source=0x25B, opcode=5, error=0, dbid=0x564, credit_type=0, trace=True)
    tx_data = Outputs(request_ready=False, tx_data=TxData(
        target=0x25B, txn_id=0x564, error=0, cc_id=2, data_id=2, trace=True,
        byte_enable=0x0000FF00, data=0x88776655443322110000000000000000,
        data_check=0xFFFFFFFF, poison=0,
    ))
    response = Outputs(request_ready=False, response=Response(0, 3, 9, False, None, False))

    await mmio_env.cycle(
        Stimulus(request=request), edge(IDLE, tx_request, request, Handshake.REQUEST),
        completion=Completion(tx_requests=1, rx_data=0, tx_data=1, read_receipt=False),
    )
    await mmio_env.cycle(
        Stimulus(tx_request_ready=True),
        edge(tx_request, waiting, request, Handshake.TX_REQUEST),
    )
    await mmio_env.cycle(
        Stimulus(rx_response=credit, tx_data_ready=True),
        edge(waiting, tx_data, request),
    )
    await mmio_env.cycle(
        Stimulus(tx_data_ready=True, response_ready=True),
        edge(tx_data, response, request, Handshake.TX_DATA),
    )
    presented = mmio_env.progress(request.uid)
    assert presented.response_observed_at == presented.accepted_at + 3
    assert presented.tx_requests == presented.tx_data == 1 and presented.rx_data == 0
    assert presented.response_consumed_at is None and presented.released_at is None
    await mmio_env.cycle(
        Stimulus(response_ready=True), edge(response, IDLE, request, Handshake.RESPONSE),
    )
    released = mmio_env.progress(request.uid)
    assert released.response_consumed_at == released.released_at == presented.response_observed_at + 1
    await mmio_env.finish()



@pytest.mark.parametrize(
    ("change", "error", "message"),
    (
        ({"opcode": 0xF}, ValueError, r"request.opcode"),
        ({"address": 0x123456780011}, ValueError, r"request.address"),
        ({"mask": 0x7F}, ValueError, r"request.mask"),
        ({"source": 32}, ValueError, r"io_req_bits_source.*5-bit"),
        ({"mm": 1}, TypeError, r"request.mm"),
        ({"uid": -1}, ValueError, r"request.uid"),
    ),
)
async def test_candidate_admission_rejects_malformed_request(mmio_env, change, error, message):
    request = Request(91, 4, 3, 0x15, 0x123456780010, False, False, 0xFF, 0, False)
    with pytest.raises(error, match=message):
        await mmio_env.cycle(
            Stimulus(request=replace(request, **change)), EdgeExpectation(IDLE, IDLE),
            completion=Completion(1, 1, 0, True),
        )
    with pytest.raises(KeyError):
        mmio_env.progress(request.uid)
    accepted = await begin_read(mmio_env)
    assert mmio_env.progress(accepted.uid).accepted_at == 4
    stimulus, expected = read_result_edge(accepted)
    await mmio_env.cycle(stimulus, expected)
    await consume_read(mmio_env, accepted, expected.after)


def test_transaction_fields_are_explicit():
    with pytest.raises(TypeError, match="required positional argument: 'poison'"):
        RxData(error=0, data=0, data_check=0)
    with pytest.raises(TypeError, match="unexpected keyword argument 'txn_id'"):
        RxResponse(source=1, opcode=8, error=0, dbid=0, credit_type=0, trace=False, txn_id=0)


async def test_late_receipt_and_waiting_offer_have_distinct_edges(mmio_env):
    request = await begin_read(mmio_env)
    following = replace(request, uid=92, source=2)
    offered = Stimulus(request=following, entry_id=1, response_ready=True)
    on_data = replace(READ_WAIT, rx_data_ready=False, response=clean_read_response(request, READ_BLOCK))
    sent_data = replace(offered, rx_data=clean_rx_data(READ_BLOCK))
    observed = await mmio_env.cycle(
        sent_data, edge(READ_WAIT, on_data, request, Handshake.RX_DATA),
        completion=Completion(1, 1, 0, True),
    )
    response = mmio_env.progress(request.uid)
    waiting = mmio_env.progress(following.uid)
    assert observed.response.data == 0xD3C4B5A670F18293
    assert response.response_observed_at == waiting.offered_at
    assert response.response_consumed_at is None and response.released_at is None
    assert waiting.accepted_at is None

    waiting_receipt = replace(on_data, response=None)
    consume = edge(on_data, waiting_receipt, request, Handshake.RESPONSE)
    with pytest.raises(ObligationError, match="offer changed before acceptance"):
        await mmio_env.cycle(replace(offered, request=replace(following, source=3)), consume)
    with pytest.raises(ValueError, match="entry_id changed"):
        await mmio_env.cycle(replace(offered, entry_id=0), consume)
    with pytest.raises(ValueError, match="outstanding read data beat"):
        await mmio_env.cycle(sent_data, consume)
    await mmio_env.cycle(offered, consume)
    consumed = mmio_env.progress(request.uid)
    assert consumed.response_consumed_at == response.response_observed_at + 1
    assert consumed.released_at is None and consumed.receipt_effects == 0

    await mmio_env.cycle(
        replace(offered, rx_response=RECEIPT),
        edge(waiting_receipt, READ_RELEASED, request),
    )
    released = mmio_env.progress(request.uid)
    assert released.released_at == consumed.response_consumed_at + 1
    assert released.receipt_effects == 1
    assert mmio_env.progress(following.uid).accepted_at is None

    outgoing = TxRequest(1, 4, 3, following.address, True, 3, 0, True, False)
    await mmio_env.cycle(offered, edge(
        READ_RELEASED, Outputs(request_ready=False, is_read=True, tx_request=outgoing),
        following, Handshake.REQUEST,
    ))
    accepted = mmio_env.progress(following.uid)
    assert accepted.offered_at == waiting.offered_at
    assert accepted.accepted_at == released.released_at + 1
    await mmio_env.reset()
    cancelled = mmio_env.progress(following.uid, epoch=accepted.epoch)
    assert cancelled.cancelled_at == accepted.accepted_at + 1
    assert cancelled.response_observed_at is None and cancelled.released_at is None
    await mmio_env.finish()


async def test_peer_cannot_return_on_first_send_edge(mmio_env):
    request = Request(91, 4, 3, 0x15, 0x123456780010, False, False, 0xFF, 0, False)
    tx = TxRequest(1, 4, 3, request.address, True, 3, 0, True, False)
    presented = Outputs(request_ready=False, is_read=True, tx_request=tx)
    await mmio_env.cycle(
        Stimulus(request=request, entry_id=1), edge(IDLE, presented, request, Handshake.REQUEST),
        completion=Completion(1, 1, 0, True),
    )
    send = Stimulus(entry_id=1, tx_request_ready=True)
    expected = edge(presented, READ_WAIT, request, Handshake.TX_REQUEST)
    for early in (replace(send, rx_response=RECEIPT), replace(send, rx_data=clean_rx_data(READ_BLOCK))):
        with pytest.raises(ValueError, match="TXREQ acceptance on an earlier edge"):
            await mmio_env.cycle(early, expected)
    with pytest.raises(ValueError, match="unmatched RetryAck"):
        await mmio_env.cycle(replace(send, credit_grant=True), expected)
    await mmio_env.cycle(send, expected)
    assert mmio_env.progress(request.uid).tx_requests == 1
    stimulus, expected = read_result_edge(request)
    await mmio_env.cycle(stimulus, expected)
    assert mmio_env.progress(request.uid).response_observed_at == 6
    await consume_read(mmio_env, request, expected.after)
