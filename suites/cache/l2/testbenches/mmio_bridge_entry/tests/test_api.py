"""Directed native API histories for the current MMIOBridgeEntry cut."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.mmio_bridge_entry.checker import ObligationError
from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import (
    Completion,
    EdgeExpectation,
    Handshake,
    Outputs,
    Request,
    RxResponse,
)


pytestmark = pytest.mark.api


def edge(before, after, owner, *fires, checkpoints=()):
    return EdgeExpectation(
        before,
        after,
        owner_uid=owner,
        fires=frozenset(fires),
        checkpoints=frozenset(checkpoints),
    )


@pytest.mark.scenario(
    "S-TXREQ-FIELDS",
    "S-TXREQ-EDGE",
    "S-RSP-RECEIPT",
    "S-RXDAT-EDGE",
    "S-RXDAT-LANE",
    "S-PRESENT",
    "S-CONSUME",
)
async def test_clean_read_releases_on_late_receipt(mmio_bridge_entry_env, mmio_bridge_entry_reference_model):
    """Read data may be consumed before its independent receipt settles."""
    request = Request(
        uid=91,
        opcode=0x4,
        size=3,
        source=0x15,
        address=0x123456780010,
        mm=False,
        nc=False,
        mask=0xFF,
        data=0,
        corrupt=False,
    )
    tx_request = mmio_bridge_entry_reference_model.tx_request(request, live_io_id=1)
    lanes = bytes.fromhex(
        "0011223344556677 de00ad02be03ef04 9382f170a6b5c4d3 1032547698badcfe"
    )
    data = mmio_bridge_entry_reference_model.clean_rx_data(lanes)
    response = mmio_bridge_entry_reference_model.upstream_response(
        request,
        mmio_bridge_entry_reference_model.errors,
        read_data=data,
    )
    receipt = RxResponse(
        source=0x132,
        opcode=0x8,
        error=0,
        dbid=0,
        credit_type=0,
        trace=False,
    )

    idle = Outputs(request_ready=True)
    request_valid = Outputs(
        request_ready=False,
        is_read=True,
        tx_request=tx_request,
    )
    waiting = Outputs(
        request_ready=False,
        rx_data_ready=True,
        waiting_for_receipt=True,
        is_read=True,
    )
    result_valid = replace(waiting, rx_data_ready=False, response=response)
    receipt_due = replace(result_valid, response=None)
    released = Outputs(request_ready=True, is_read=True)

    offered = await mmio_bridge_entry_env.offer(
        request,
        Completion(
            tx_requests=1,
            rx_data=1,
            tx_data=0,
            read_receipt=True,
            budget=8,
        ),
        edge(
            idle,
            request_valid,
            request.uid,
            Handshake.REQUEST,
            checkpoints=("C-ENTRY",),
        ),
        entry_id=1,
    )
    assert offered.request_emitted
    assert offered.request_accepted
    assert not offered.response_returned
    assert not offered.response_consumed
    assert not offered.finished
    accepted = mmio_bridge_entry_env.require_accepted(request.uid)
    assert accepted.accepted_at == accepted.offered_at
    assert accepted.tx_requests == 0

    sent = await mmio_bridge_entry_env.exchange(
        edge(
            request_valid,
            waiting,
            request.uid,
            Handshake.TX_REQUEST,
            checkpoints=("C-TXREQ-FIELDS", "C-TXREQ-EDGE"),
        ),
        uid=request.uid,
        accept_tx_request=True,
    )
    assert not sent.request_emitted
    assert not sent.request_accepted
    assert sent.outputs == waiting
    assert mmio_bridge_entry_env.progress(request.uid).tx_requests == 1

    first = await mmio_bridge_entry_env.exchange(
        edge(
            waiting,
            result_valid,
            request.uid,
            Handshake.RX_DATA,
            checkpoints=("C-RXDAT-EDGE", "C-PRESENT"),
        ),
        uid=request.uid,
        return_rx_data=data,
        consume_response=True,
    )
    assert first.response_returned
    assert not first.response_consumed
    assert not first.finished
    assert first.outputs.response == response
    presented = mmio_bridge_entry_env.require_response_returned(request.uid)
    assert presented.response_observed_at == accepted.accepted_at + 2
    assert presented.response_consumed_at is None
    assert presented.released_at is None
    assert presented.receipt_effects == 0
    with pytest.raises(ObligationError, match="not been consumed"):
        mmio_bridge_entry_env.require_response_consumed(request.uid)

    consumed = await mmio_bridge_entry_env.exchange(
        edge(
            result_valid,
            receipt_due,
            request.uid,
            Handshake.RESPONSE,
            checkpoints=("C-RXDAT-LANE", "C-CONSUME"),
        ),
        uid=request.uid,
        consume_response=True,
    )
    assert consumed.response_returned
    assert consumed.response_consumed
    assert not consumed.finished
    checked_consumed = mmio_bridge_entry_env.require_response_consumed(request.uid)
    assert checked_consumed.response_consumed_at == (
        presented.response_observed_at + 1
    )
    assert checked_consumed.released_at is None
    assert checked_consumed.receipt_effects == 0
    with pytest.raises(ObligationError, match="not finished"):
        mmio_bridge_entry_env.require_finished(request.uid)

    released_outcome = await mmio_bridge_entry_env.exchange(
        edge(
            receipt_due,
            released,
            request.uid,
            checkpoints=("C-RSP-RECEIPT",),
        ),
        uid=request.uid,
        return_rx_response=receipt,
        consume_response=True,
    )
    assert released_outcome.finished
    done = mmio_bridge_entry_env.require_finished(request.uid)
    assert done.released_at == checked_consumed.response_consumed_at + 1
    assert (
        done.tx_requests,
        done.rx_data,
        done.tx_data,
        done.receipt_effects,
    ) == (1, 1, 0, 1)
    assert done.cancelled_at is None
    finished = await mmio_bridge_entry_env.finish_transaction(request.uid)
    assert finished == done


@pytest.mark.scenario(
    "S-TXREQ-FIELDS",
    "S-TXREQ-EDGE",
    "S-RSP-WRITE",
    "S-TXDAT-EDGE",
    "S-TXDAT-BYTES",
    "S-PRESENT",
    "S-CONSUME",
)
async def test_clean_full_write_compdbid_and_handoff(mmio_bridge_entry_env, mmio_bridge_entry_reference_model):
    """A combined return unlocks TXDAT; handshake then unlocks the result."""
    request = Request(
        uid=7,
        opcode=0x0,
        size=3,
        source=9,
        address=0x2028,
        mm=True,
        nc=False,
        mask=0xFF,
        data=0x8877665544332211,
        corrupt=False,
    )
    combined = RxResponse(
        source=0x25B,
        opcode=0x5,
        error=0,
        dbid=0x564,
        credit_type=0,
        trace=True,
    )
    tx_request = mmio_bridge_entry_reference_model.tx_request(request, live_io_id=0)
    tx_data = mmio_bridge_entry_reference_model.write_data(request, combined)
    response = mmio_bridge_entry_reference_model.upstream_response(
        request,
        mmio_bridge_entry_reference_model.errors,
    )

    idle = Outputs(request_ready=True)
    request_valid = Outputs(
        request_ready=False,
        tx_request=tx_request,
    )
    waiting = Outputs(request_ready=False)
    data_valid = replace(waiting, tx_data=tx_data)
    result_valid = replace(waiting, response=response)

    offered = await mmio_bridge_entry_env.offer(
        request,
        Completion(
            tx_requests=1,
            rx_data=0,
            tx_data=1,
            read_receipt=False,
            budget=8,
        ),
        edge(
            idle,
            request_valid,
            request.uid,
            Handshake.REQUEST,
            checkpoints=("C-ENTRY",),
        ),
        entry_id=0,
    )
    assert offered.request_emitted
    assert offered.request_accepted
    assert not offered.response_returned
    assert not offered.response_consumed
    assert not offered.finished
    accepted = mmio_bridge_entry_env.require_accepted(request.uid)
    assert accepted.accepted_at == accepted.offered_at
    assert accepted.tx_requests == 0

    sent = await mmio_bridge_entry_env.exchange(
        edge(
            request_valid,
            waiting,
            request.uid,
            Handshake.TX_REQUEST,
            checkpoints=("C-TXREQ-FIELDS", "C-TXREQ-EDGE"),
        ),
        uid=request.uid,
        accept_tx_request=True,
    )
    assert sent.outputs == waiting
    assert mmio_bridge_entry_env.progress(request.uid).tx_requests == 1

    first_data = await mmio_bridge_entry_env.exchange(
        edge(
            waiting,
            data_valid,
            request.uid,
            checkpoints=("C-TXDAT-EDGE",),
        ),
        uid=request.uid,
        return_rx_response=combined,
        accept_tx_data=True,
    )
    assert first_data.outputs.tx_data == tx_data
    assert not first_data.response_returned
    assert mmio_bridge_entry_env.progress(request.uid).tx_data == 0

    first = await mmio_bridge_entry_env.exchange(
        edge(
            data_valid,
            result_valid,
            request.uid,
            Handshake.TX_DATA,
            checkpoints=(
                "C-RSP-WRITE",
                "C-TXDAT-EDGE",
                "C-TXDAT-BYTES",
                "C-PRESENT",
            ),
        ),
        uid=request.uid,
        accept_tx_data=True,
        consume_response=True,
    )
    assert first.response_returned
    assert not first.response_consumed
    assert not first.finished
    assert first.outputs.response == response
    presented = mmio_bridge_entry_env.require_response_returned(request.uid)
    assert presented.response_observed_at == accepted.accepted_at + 3
    assert presented.response_consumed_at is None
    assert presented.released_at is None
    assert (presented.tx_requests, presented.rx_data, presented.tx_data) == (
        1,
        0,
        1,
    )

    held = await mmio_bridge_entry_env.exchange(
        edge(
            result_valid,
            result_valid,
            request.uid,
            checkpoints=("C-CONSUME",),
        ),
        uid=request.uid,
    )
    assert not held.response_consumed
    assert not held.finished
    assert mmio_bridge_entry_env.progress(request.uid) == presented

    consumed = await mmio_bridge_entry_env.exchange(
        edge(
            result_valid,
            idle,
            request.uid,
            Handshake.RESPONSE,
            checkpoints=("C-CONSUME",),
        ),
        uid=request.uid,
        consume_response=True,
    )
    assert consumed.response_returned
    assert consumed.response_consumed
    assert consumed.finished
    done = mmio_bridge_entry_env.require_finished(request.uid)
    assert done.response_consumed_at == done.released_at
    assert done.released_at == presented.response_observed_at + 2
    assert (
        done.tx_requests,
        done.rx_data,
        done.tx_data,
        done.receipt_effects,
    ) == (1, 0, 1, 0)
    assert done.cancelled_at is None
    finished = await mmio_bridge_entry_env.finish_transaction(request.uid)
    assert finished == done
