"""Directed native API histories from the accepted MMIOBridgeEntry plan."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.mmio_bridge_entry.transactions import (
    Completion, EdgeExpectation, Handshake, Outputs, Request, Response,
    RxResponse, Stimulus, TxData, TxRequest,
)


pytestmark = pytest.mark.api


def edge(before, after, owner, *fires, checkpoints=()):
    return EdgeExpectation(before, after, owner, frozenset(fires), frozenset(checkpoints))


@pytest.mark.scenario("S-RSP-RECEIPT", "S-PRESENT", "S-CONSUME")
async def test_clean_read_releases_on_late_receipt(mmio_env, mmio_reference_model):
    """A data result can be consumed while the read still owes a receipt."""
    request = Request(
        uid=91, opcode=0x4, size=3, source=0x15, address=0x123456780010,
        mm=False, nc=False, mask=0xFF, data=0, corrupt=False,
    )
    # Fixed vectors from P-TXREQ and the verification spec's clean-read row.
    txreq = TxRequest(1, 0x4, 3, 0x123456780010, True, 3, 0, True, False)
    response = Response(1, 3, 0x15, False, 0xD3C4B5A670F18293, False)
    lanes = bytes.fromhex(
        "0011223344556677 de00ad02be03ef04 9382f170a6b5c4d3 1032547698badcfe"
    )
    data = mmio_reference_model.clean_rx_data(lanes)
    receipt = RxResponse(source=0x132, opcode=0x8, error=0, dbid=0, credit_type=0, trace=False)

    idle = Outputs(request_ready=True)
    request_valid = Outputs(request_ready=False, is_read=True, tx_request=txreq)
    waiting = Outputs(
        request_ready=False, rx_data_ready=True, waiting_for_receipt=True, is_read=True,
    )
    result_valid = replace(waiting, rx_data_ready=False, response=response)
    receipt_due = replace(result_valid, response=None)
    released = Outputs(request_ready=True, is_read=True)

    await mmio_env.cycle(
        Stimulus(request=request, entry_id=1),
        edge(idle, request_valid, request.uid, Handshake.REQUEST, checkpoints=("C-ENTRY",)),
        completion=Completion(tx_requests=1, rx_data=1, tx_data=0, read_receipt=True, budget=8),
    )
    accepted = mmio_env.progress(request.uid)
    assert accepted.accepted_at == accepted.offered_at
    assert accepted.accepted_at is not None and accepted.tx_requests == 0

    await mmio_env.cycle(
        Stimulus(entry_id=1, tx_request_ready=True),
        edge(request_valid, waiting, request.uid, Handshake.TX_REQUEST,
             checkpoints=("C-TXREQ-FIELDS", "C-TXREQ-EDGE")),
    )
    # Upstream is ready on the DAT edge. The newly visible result cannot fire yet.
    first = await mmio_env.cycle(
        Stimulus(entry_id=1, rx_data=data, response_ready=True),
        edge(waiting, result_valid, request.uid, Handshake.RX_DATA,
             checkpoints=("C-RXDAT-EDGE", "C-PRESENT")),
    )
    assert first.response == response
    presented = mmio_env.progress(request.uid)
    assert presented.response_observed_at == accepted.accepted_at + 2
    assert presented.response_consumed_at is None
    assert presented.released_at is None and presented.receipt_effects == 0

    await mmio_env.cycle(
        Stimulus(entry_id=1, response_ready=True),
        edge(result_valid, receipt_due, request.uid, Handshake.RESPONSE,
             checkpoints=("C-RXDAT-LANE", "C-CONSUME", "C-PRESENT")),
    )
    consumed = mmio_env.progress(request.uid)
    assert consumed.response_consumed_at == presented.response_observed_at + 1
    assert consumed.released_at is None and consumed.receipt_effects == 0

    await mmio_env.cycle(
        Stimulus(entry_id=1, rx_response=receipt, response_ready=True),
        edge(receipt_due, released, request.uid, checkpoints=("C-RSP-RECEIPT", "C-RELEASE")),
    )
    done = mmio_env.progress(request.uid)
    assert done.released_at == consumed.response_consumed_at + 1
    assert (done.tx_requests, done.rx_data, done.tx_data, done.receipt_effects) == (1, 1, 0, 1)
    assert done.cancelled_at is None
    await mmio_env.finish()


@pytest.mark.scenario("S-RSP-WRITE", "S-TXDAT-EDGE", "S-TXDAT-BYTES", "S-CONSUME")
async def test_clean_full_write_compdbid_and_handoff(mmio_env):
    """The combined return enables a data beat, then that beat enables the result."""
    request = Request(
        uid=7, opcode=0x0, size=3, source=9, address=0x2028,
        mm=True, nc=False, mask=0xFF, data=0x8877665544332211, corrupt=False,
    )
    comp_dbid = RxResponse(source=0x25B, opcode=0x5, error=0, dbid=0x564, credit_type=0, trace=True)
    # P-TXDAT's fixed lane-1 byte map has even parity in every byte, including padding.
    txdata = TxData(
        target=0x25B, txn_id=0x564, error=0, cc_id=2, data_id=2, trace=True,
        byte_enable=0x0000FF00, data=0x88776655443322110000000000000000,
        data_check=0xFFFFFFFF, poison=0,
    )
    response = Response(0, 3, 9, False, None, False)
    idle = Outputs(request_ready=True)
    request_valid = Outputs(
        request_ready=False, tx_request=TxRequest(0, 0x1C, 3, 0x2028, True, 2, 0, False, True),
    )
    waiting = Outputs(request_ready=False)
    data_valid = replace(waiting, tx_data=txdata)
    result_valid = replace(waiting, response=response)

    await mmio_env.cycle(
        Stimulus(request=request),
        edge(idle, request_valid, request.uid, Handshake.REQUEST, checkpoints=("C-ENTRY",)),
        completion=Completion(tx_requests=1, rx_data=0, tx_data=1, read_receipt=False, budget=8),
    )
    accepted = mmio_env.progress(request.uid)
    assert accepted.accepted_at == accepted.offered_at
    assert accepted.accepted_at is not None and accepted.tx_requests == 0

    await mmio_env.cycle(
        Stimulus(tx_request_ready=True),
        edge(request_valid, waiting, request.uid, Handshake.TX_REQUEST,
             checkpoints=("C-TXREQ-FIELDS",)),
    )
    first_data = await mmio_env.cycle(
        Stimulus(rx_response=comp_dbid, tx_data_ready=True),
        edge(waiting, data_valid, request.uid, checkpoints=("C-TXDAT-EDGE",)),
    )
    assert first_data.tx_data == txdata
    assert mmio_env.progress(request.uid).tx_data == 0

    first = await mmio_env.cycle(
        Stimulus(tx_data_ready=True, response_ready=True),
        edge(data_valid, result_valid, request.uid, Handshake.TX_DATA,
             checkpoints=("C-RSP-WRITE", "C-TXDAT-EDGE", "C-TXDAT-BYTES", "C-PRESENT")),
    )
    assert first.response == response
    presented = mmio_env.progress(request.uid)
    assert presented.response_observed_at == accepted.accepted_at + 3
    assert presented.response_consumed_at is None and presented.released_at is None

    await mmio_env.cycle(
        Stimulus(),
        edge(result_valid, result_valid, request.uid, checkpoints=("C-CONSUME",)),
    )
    assert mmio_env.progress(request.uid) == presented

    await mmio_env.cycle(
        Stimulus(response_ready=True),
        edge(result_valid, idle, request.uid, Handshake.RESPONSE,
             checkpoints=("C-CONSUME", "C-RELEASE")),
    )
    done = mmio_env.progress(request.uid)
    assert done.response_consumed_at == done.released_at == presented.response_observed_at + 2
    assert (done.tx_requests, done.rx_data, done.tx_data, done.receipt_effects) == (1, 0, 1, 0)
    assert done.cancelled_at is None
    await mmio_env.finish()
