"""Real-DUT basic API transaction for Slice_3.

The test drives the public transaction API, supplies the downstream CHI data
response required by the clean cold miss, and compares the first D handshake
against an independent input-history model.
"""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.slice3.env import DExpectation, TransactionState, minimal_legal_get
from suites.cache.l2.testbenches.slice3.model import compute_chi_data_check


def _rx_dat_beat(*, txn_id: int, data_id: int, data: int) -> dict[str, int]:
    return {
        "valid": 1,
        "txnID": txn_id,
        "homeNID": 0,
        "opcode": 0x4,
        "respErr": 0,
        "resp": 0,
        "dbID": 0,
        "dataID": data_id,
        "traceTag": 0,
        "data": data,
        "dataCheck": compute_chi_data_check(data),
        "poison": 0,
    }


@pytest.mark.asyncio
@pytest.mark.api
@pytest.mark.scenario("S-A-ACCEPT")
async def test_minimal_get_round_trip_on_real_dut(slice3_env, slice3_reference_model):
    """Complete one accepted cold Get and compare its first D response."""
    await slice3_env.reset()
    request = minimal_legal_get().to_mapping()
    mapped = slice3_reference_model.accept_a(request)

    # Hold the CHI request so its real payload can be checked before acceptance.
    slice3_env.set_ready("tx_req_in", 0)
    offered = slice3_env.offer_a(request)
    assert offered.state is TransactionState.OFFERED
    assert slice3_env.transaction_counts()["outstanding"] == 1

    accepted = await slice3_env.accept_a(offered, timeout_seconds=10.0)
    assert accepted is offered
    assert accepted.state is TransactionState.ACCEPTED
    assert accepted.accepted_tick is not None

    tx_req = await slice3_env.wait_for_output(
        "tx_req_out",
        field="valid",
        expected=1,
        timeout_cycles=64,
    )
    tx_addr = tx_req["addr"].as_int()
    tx_txn_id = tx_req["txnID"].as_int()
    slice3_env.check(
        "M-A-ACCEPT-ADDR",
        expected=mapped.coordinates.chi_request_address(3),
        actual=tx_addr,
    )
    assert 0 <= tx_txn_id < 16, (
        f"Get allocated an out-of-range MSHR identity in TXREQ: {tx_txn_id:#x}"
    )

    # The request must remain stable until the downstream ready handshake.
    await slice3_env.step_cycles()
    held_tx_req = slice3_env.sample_outputs("tx_req_out")
    assert held_tx_req["valid"].as_int() == 1
    assert held_tx_req["addr"].as_int() == tx_addr
    assert held_tx_req["txnID"].as_int() == tx_txn_id

    slice3_env.set_ready("tx_req_in", 1)
    await slice3_env.step_cycles()

    low_data = int.from_bytes(
        bytes(range(0x80, 0xA0)),
        "little",
    )
    high_data = int.from_bytes(
        bytes(range(0xC0, 0xE0)),
        "little",
    )
    first_beat = _rx_dat_beat(txn_id=tx_txn_id, data_id=0, data=low_data)
    last_beat = _rx_dat_beat(txn_id=tx_txn_id, data_id=2, data=high_data)

    first_update = slice3_reference_model.ingest_refill_beat(
        valid=1,
        txn_id=tx_txn_id,
        data_id=0,
        data=low_data,
        data_check=first_beat["dataCheck"],
        resp_err=0,
        poison=0,
    )
    assert first_update.matched
    assert first_update.slot == tx_txn_id
    assert first_update.effect.first == 1
    assert first_update.effect.completes_mshr == 0

    await slice3_env.pulse_input("rx_dat_in", first_beat)

    last_update = slice3_reference_model.ingest_refill_beat(
        valid=1,
        txn_id=tx_txn_id,
        data_id=2,
        data=high_data,
        data_check=last_beat["dataCheck"],
        resp_err=0,
        poison=0,
    )
    assert last_update.matched
    assert last_update.slot == tx_txn_id
    assert last_update.effect.last == 1
    assert last_update.effect.completes_mshr == 1

    await slice3_env.pulse_input("rx_dat_in", last_beat)

    # Consume the first D handshake after both refill beats, not a later
    # response selected to match the expectation.
    response = await slice3_env.recv_d(accepted, timeout_seconds=10.0)
    assert accepted.state is TransactionState.RESPONDED
    assert response.tick is not None

    expected_line = slice3_reference_model.expected_refill_line(tx_txn_id)
    expected_data = expected_line & ((1 << 256) - 1)
    expected_fields = {
        "opcode": 0x1,
        "param": 0,
        "source": request["source"],
        "sink": 0,
        "denied": 0,
        "echo_isKeyword": 0,
        "data": expected_data,
        "corrupt": 0,
    }

    slice3_env.finish_a(
        accepted,
        expected=DExpectation.from_fields(expected_fields),
        checkpoint="M-A-ACCEPT-ONCE",
    )
    assert accepted.state is TransactionState.COMPLETED
    assert slice3_env.finish() == {
        "offered": 1,
        "accepted": 1,
        "responded": 1,
        "completed": 1,
        "cancelled": 0,
        "outstanding": 0,
        "unmatched_responses": 0,
    }

    # After the sole response handshake, the bounded idle window has no extra D.
    await slice3_env.step_cycles(2)
    assert slice3_env.sample_outputs("d_out")["valid"].as_int() == 0
