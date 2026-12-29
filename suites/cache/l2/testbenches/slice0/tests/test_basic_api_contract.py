"""Focused self-checks for the public Stage 9 transaction API."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.slice0.env import (
    CHANNEL_SPECS,
    LedgerNotClosedError,
    ResponseTimeoutError,
    SampledResponse,
    expectation_from_accepted,
    minimal_a_request,
)


class _FakeLogic:
    def __init__(self, value: int, width: int, *, unknown: bool = False) -> None:
        self._value = value
        self.width = width
        self._unknown = unknown

    def as_int(self) -> int:
        if self._unknown:
            raise ValueError("unknown logic value")
        return self._value


def _d_snapshot(
    *,
    source: int = 0x2A,
    width_override: dict[str, int] | None = None,
    unknown_source: bool = False,
) -> dict[str, _FakeLogic]:
    values = {name: 0 for name in CHANNEL_SPECS["d_output"]}
    values["valid"] = 1
    values["bits_source"] = source
    overrides = width_override or {}
    return {
        name: _FakeLogic(
            value,
            overrides.get(name, CHANNEL_SPECS["d_output"][name].width),
            unknown=unknown_source and name == "bits_source",
        )
        for name, value in values.items()
    }


def _rxdat_compdata_payload(
    tx_req,
    *,
    data_id: int,
    data: int,
) -> dict[str, int]:
    """Build candidate CompData beats for the observed TXREQ identity.

    CHI request/response encodings are OPEN in derive mode.  0xAA and 0x55
    bytes have even parity, so dataCheck=0xffffffff clears each byte check
    while still keeping the two beats distinguishable.
    """
    return {
        "bits_txnID": tx_req["bits_txnID"].as_int(),
        "bits_homeNID": tx_req["bits_returnNID"].as_int(),
        "bits_opcode": 4,
        "bits_respErr": 0,
        "bits_resp": 2,
        "bits_dbID": tx_req["bits_returnTxnID"].as_int(),
        "bits_dataID": data_id,
        "bits_traceTag": 0,
        "bits_data": data,
        "bits_dataCheck": 0xFFFFFFFF,
        "bits_poison": 0,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_public_api_rejects_unknown_missing_and_out_of_range(slice0_env):
    """Public validation is exact and does not create offered work on errors."""
    request = minimal_a_request(uid="api-validation")
    valid = request.payload()

    validated = slice0_env.validate_request("a", valid, uid="api-mapping")
    assert validated.channel == "a_input"
    assert validated.uid == "api-mapping"
    assert dict(validated.payload()) == valid
    assert dict(slice0_env.validate_fields("a_input", valid)) == valid

    unknown = dict(valid)
    unknown["bits_unknown"] = 0
    with pytest.raises(KeyError, match="unknown fields"):
        slice0_env.emit_a(unknown, uid="api-unknown")
    assert slice0_env.model.status().offered == 0

    missing = dict(valid)
    missing.pop("bits_address")
    with pytest.raises(KeyError, match="missing fields"):
        slice0_env.emit_a(missing, uid="api-missing")
    assert slice0_env.model.status().offered == 0

    out_of_range = dict(valid)
    out_of_range["bits_address"] = 1 << 48
    with pytest.raises(ValueError, match="does not fit 48 bits"):
        slice0_env.emit_a(out_of_range, uid="api-range")
    assert slice0_env.model.status().offered == 0

    wrong_type = dict(valid)
    wrong_type["bits_source"] = True
    with pytest.raises(ValueError, match="does not fit 8 bits"):
        slice0_env.validate_request("a", wrong_type)
    assert slice0_env.model.status().offered == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_public_api_response_expectation_separates_sampled_and_spec_widths():
    """The independent criterion accepts the control and rejects one-field faults."""
    accepted = SimpleNamespace(
        record=SimpleNamespace(
            uid="api-response",
            route="d",
            source=0x2A,
        )
    )
    expectation = expectation_from_accepted(accepted)

    response = SampledResponse.from_snapshot(
        uid="api-response",
        channel="a",
        response_channel="d_output",
        completion_tick=7,
        snapshot=_d_snapshot(),
    )
    expectation.verify(response)
    assert dict(response.observed_widths) == dict(response.spec_widths)
    assert not response.width_violations

    wrong_source = SampledResponse.from_snapshot(
        uid="api-response",
        channel="a",
        response_channel="d_output",
        completion_tick=7,
        snapshot=_d_snapshot(source=0x2B),
    )
    with pytest.raises(ScoreboardMismatch, match="M-API-D-IDENTITY"):
        expectation.verify(wrong_source)

    truncated = SampledResponse.from_snapshot(
        uid="api-response",
        channel="a",
        response_channel="d_output",
        completion_tick=7,
        snapshot=_d_snapshot(width_override={"bits_data": 128}),
    )
    assert truncated.width_violations == {"bits_data": (128, 256)}
    with pytest.raises(ScoreboardMismatch, match="M-API-D-IDENTITY"):
        expectation.verify(truncated)

    unknown = SampledResponse.from_snapshot(
        uid="api-response",
        channel="a",
        response_channel="d_output",
        completion_tick=7,
        snapshot=_d_snapshot(unknown_source=True),
    )
    assert "bits_source" in unknown.unknown_fields
    with pytest.raises(ScoreboardMismatch, match="M-API-D-IDENTITY"):
        expectation.verify(unknown)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_public_api_distinguishes_emission_acceptance_response_and_closure(slice0_env):
    """The real DUT API keeps all four lifecycle states distinct."""
    request = minimal_a_request(uid="api-lifecycle")
    emission = slice0_env.emit_a(request)
    assert emission.emitted
    assert emission.state == "emitted"
    assert slice0_env.model.status().offered == 1
    assert slice0_env.model.status().accepted == 0

    accepted = await slice0_env.wait_accepted(emission)
    assert emission.state == "accepted"
    assert accepted.uid == request.uid
    assert accepted.record.accepted_tick is not None
    assert slice0_env.model.status().accepted == 1

    with pytest.raises(ResponseTimeoutError, match="M-API-TIMEOUT"):
        await slice0_env.wait_response(accepted, timeout_cycles=1)
    with pytest.raises(LedgerNotClosedError, match="M-ENV-LEDGER"):
        await slice0_env.finish(timeout_cycles=0, observe_cycles=0)

    slice0_env.release_inputs()


@pytest.mark.api
@pytest.mark.scenario("S-A-MAP-BASIC")
async def test_public_api_completes_first_d_response_and_closes(slice0_env, ut_check):
    """Exercise one real A request through first D response and closure.

    The 96-cycle response budget is a finite allowance derived from the
    16-entry response capacity plus pipeline and handshake slack; it is a
    candidate bound, not a claimed architecture latency.
    """
    slice0_env.set_ready("d", True)
    slice0_env.set_ready("tx_req", True)
    # pCrd grants are returned only after the DUT issues a query. Preasserting
    # all 16 grant inputs would invent a credit history that never occurred.

    request = minimal_a_request(
        uid="api-first-d",
        source=0x2A,
        address=0x40,
    )
    emission = slice0_env.emit_a(request)
    assert emission.emitted
    assert emission.state == "emitted"
    assert emission.request.payload() == request.payload()
    assert emission.offered_tick is not None
    status = slice0_env.model.status()
    assert (status.offered, status.accepted, status.outstanding) == (1, 0, 0)

    accepted = await slice0_env.wait_accepted(emission)
    assert emission.state == "accepted"
    assert accepted.uid == request.uid
    assert accepted.channel == "a"
    assert accepted.record.source == request.source
    assert accepted.record.accepted_tick is not None
    assert accepted.record.accepted_tick >= emission.offered_tick
    status = slice0_env.model.status()
    assert (status.accepted, status.completed, status.outstanding) == (1, 0, 1)
    ut_check(
        "M-A-ACCEPT-FIELDS",
        expected={
            "uid": request.uid,
            "channel": "a",
            "source": request.source,
            "accepted_after_offer": True,
        },
        actual={
            "uid": accepted.uid,
            "channel": accepted.channel,
            "source": accepted.record.source,
            "accepted_after_offer": (
                accepted.record.accepted_tick >= emission.offered_tick
            ),
        },
    )

    tx_req_cycle = await slice0_env.wait_for_fire(
        "tx_req",
        timeout_cycles=32,
        after_tick=accepted.record.accepted_tick,
    )
    assert tx_req_cycle.tick > accepted.record.accepted_tick
    assert "tx_req" in tx_req_cycle.fires
    tx_req = tx_req_cycle.channel("tx_req")
    await slice0_env.send_rxdat(
        _rxdat_compdata_payload(
            tx_req,
            data_id=0,
            data=int.from_bytes(b"\xAA" * 32, "little"),
        )
    )
    await slice0_env.send_rxdat(
        _rxdat_compdata_payload(
            tx_req,
            data_id=2,
            data=int.from_bytes(b"\x55" * 32, "little"),
        )
    )

    expectation = expectation_from_accepted(accepted)
    response = await slice0_env.wait_response(
        accepted,
        timeout_cycles=96,
        expectation=expectation,
    )
    assert response.uid == request.uid
    assert response.channel == "a"
    assert response.response_channel == "d_output"
    assert response.completion_tick >= accepted.record.accepted_tick
    assert not response.unknown_fields
    assert not response.width_violations
    assert dict(response.observed_widths) == dict(response.spec_widths)
    assert slice0_env.latest_d_response(source=request.source) is not None
    ut_check(
        "M-A-ACCEPT-FIELDS",
        expected={
            "uid": request.uid,
            "response_channel": "d_output",
            "valid": 1,
            "bits_source": request.source,
            "completion_after_accept": True,
            "widths_match_spec": True,
        },
        actual={
            "uid": response.uid,
            "response_channel": response.response_channel,
            "valid": response.observed("valid"),
            "bits_source": response.observed("bits_source"),
            "completion_after_accept": (
                response.completion_tick >= accepted.record.accepted_tick
            ),
            "widths_match_spec": not response.width_violations,
        },
    )

    # The first D response is sampled and checked above. Close its ready input
    # so the bounded tail observation cannot invent another D handshake.
    slice0_env.set_ready("d", False)

    closed = await slice0_env.finish(timeout_cycles=4, observe_cycles=2)
    assert closed.closed
    assert (closed.accepted, closed.completed, closed.outstanding) == (1, 1, 0)
    assert (
        closed.responses,
        closed.rx_events,
        closed.cancelled,
        closed.unaccepted,
    ) == (1, 2, 0, 0)
    ut_check(
        "M-A-ACCEPT-FIELDS",
        expected={
            "accepted": 1,
            "completed": 1,
            "outstanding": 0,
            "responses": 1,
            "rx_events": 2,
        },
        actual={
            "accepted": closed.accepted,
            "completed": closed.completed,
            "outstanding": closed.outstanding,
            "responses": closed.responses,
            "rx_events": closed.rx_events,
        },
    )
