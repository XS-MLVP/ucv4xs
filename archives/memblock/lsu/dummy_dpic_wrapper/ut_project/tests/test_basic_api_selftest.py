"""Transaction API admission, one-edge semantics and obligation self-checks.

These tests validate the stable transaction API contract from verification
spec section 8: exact field admission, out-of-domain rejection, one rising
edge per request issue, immutable input snapshot observation, and bounded
edge reconciliation. They are @pytest.mark.selftest + envcheck self-checks
only: they do not count as DUT functional credit and do not observe DPI calls
(the current build has no DIFFTEST branch and the DUT has no output ports).
"""

from dataclasses import FrozenInstanceError

import pytest

from env import (
    DpiObservationUnavailable,
    HANDSHAKE_SUPPORTED,
    RESPONSE_CHANNEL_AVAILABLE,
    TRANSACTION_API_SEMANTICS,
)
from transactions import EdgeExchange, LRSC_REQUEST_FIELDS, LrScRequest

LEGAL_FIELDS = {
    "io_valid": 1,
    "io_bits_valid": 1,
    "io_bits_success": 1,
    "io_bits_coreid": 0x01,
}


def _edge(io_valid, io_bits_valid, io_bits_success, io_bits_coreid, reset=0):
    return {
        "reset": reset,
        "io_valid": io_valid,
        "io_bits_valid": io_bits_valid,
        "io_bits_success": io_bits_success,
        "io_bits_coreid": io_bits_coreid,
    }


async def _check_sequence(env, edges, expected_enables):
    observations = []
    for edge in edges:
        observation = await env.offer(**edge)
        expected_pins = {"clock": 1}
        expected_pins.update(edge)
        assert observation.phase == "RISING_STABLE"
        assert observation.clock == 1
        assert observation.pin_values() == expected_pins
        observations.append(observation)

    enables = [int(o.io_valid == 1 and o.reset == 0) for o in observations]
    assert enables == expected_enables
    assert len(env.history) == len(edges)
    for previous, current in zip(observations, observations[1:]):
        assert current.tick > previous.tick

    summary = await env.finish()
    assert summary["submitted"] == len(edges)
    assert summary["observed"] == len(edges)
    assert summary["checked"] == len(edges)
    assert summary["dpi_observation_available"] is False
    return observations


@pytest.mark.selftest
@pytest.mark.envcheck
def test_request_from_mapping_exact_fields_and_errors():
    """Exact field mapping is accepted; unknown/missing fields are rejected."""

    assert LRSC_REQUEST_FIELDS == (
        "io_valid",
        "io_bits_valid",
        "io_bits_success",
        "io_bits_coreid",
    )
    request = LrScRequest.from_mapping(LEGAL_FIELDS)
    assert request.pin_values() == LEGAL_FIELDS

    with pytest.raises(ValueError) as unknown_error:
        LrScRequest.from_mapping({**LEGAL_FIELDS, "bogus": 1, "clock": 1})
    message = str(unknown_error.value)
    assert "unknown" in message
    assert "bogus" in message and "clock" in message

    missing = {
        key: value for key, value in LEGAL_FIELDS.items() if key != "io_bits_coreid"
    }
    with pytest.raises(ValueError) as missing_error:
        LrScRequest.from_mapping(missing)
    message = str(missing_error.value)
    assert "missing" in message and "io_bits_coreid" in message

    with pytest.raises(ValueError) as both_error:
        LrScRequest.from_mapping(
            {
                "io_valid": 1,
                "io_bits_valid": 1,
                "io_bits_success": 1,
                "extra": 0,
            }
        )
    message = str(both_error.value)
    assert "extra" in message and "io_bits_coreid" in message

    with pytest.raises(TypeError, match="mapping"):
        LrScRequest.from_mapping([("io_valid", 1)])


@pytest.mark.selftest
@pytest.mark.envcheck
def test_request_legal_domain_validation():
    """Bit fields accept 0/1; coreid accepts 0..255; others are rejected."""

    for coreid in (0x00, 0x01, 0x7F, 0x80, 0xFF):
        request = LrScRequest(
            io_valid=True,
            io_bits_valid=False,
            io_bits_success=True,
            io_bits_coreid=coreid,
        )
        assert request.pin_values() == {
            "io_valid": 1,
            "io_bits_valid": 0,
            "io_bits_success": 1,
            "io_bits_coreid": coreid,
        }

    for field in ("io_valid", "io_bits_valid", "io_bits_success"):
        for bad in (2, -1, "1", None):
            fields = dict(LEGAL_FIELDS)
            fields[field] = bad
            with pytest.raises(ValueError, match=field):
                LrScRequest.from_mapping(fields)

    for bad_coreid in (0x100, -1):
        with pytest.raises(ValueError, match="io_bits_coreid"):
            LrScRequest.from_mapping({**LEGAL_FIELDS, "io_bits_coreid": bad_coreid})
    for bad_type in (True, 1.0, "1", None):
        with pytest.raises(TypeError, match="8-bit integer"):
            LrScRequest.from_mapping({**LEGAL_FIELDS, "io_bits_coreid": bad_type})

    request = LrScRequest.from_mapping(LEGAL_FIELDS)
    with pytest.raises(FrozenInstanceError):
        request.io_bits_coreid = 0x02


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_rejects_bad_fields_before_issue(env, monkeypatch):
    """Unknown/missing/illegal fields fail before driving or clock advance."""

    sent = []
    original_send = env.request_driver.send

    async def spy_send(transaction):
        sent.append(transaction)
        return await original_send(transaction)

    monkeypatch.setattr(env.request_driver, "send", spy_send)

    with pytest.raises(ValueError, match="unknown"):
        await env.offer(**{**LEGAL_FIELDS, "bogus": 1})
    missing = {
        key: value for key, value in LEGAL_FIELDS.items() if key != "io_bits_coreid"
    }
    with pytest.raises(ValueError, match="missing"):
        await env.offer(**missing)
    with pytest.raises(ValueError, match="io_valid"):
        await env.offer(**{**LEGAL_FIELDS, "io_valid": 2})
    with pytest.raises(ValueError, match="io_bits_coreid"):
        await env.offer(**{**LEGAL_FIELDS, "io_bits_coreid": 0x100})
    with pytest.raises(TypeError, match="8-bit integer"):
        await env.offer(**{**LEGAL_FIELDS, "io_bits_coreid": True})
    with pytest.raises(ValueError, match="reset"):
        await env.offer(reset=2, **LEGAL_FIELDS)
    with pytest.raises(TypeError, match="not both"):
        await env.offer(LrScRequest.from_mapping(LEGAL_FIELDS), **LEGAL_FIELDS)
    with pytest.raises(TypeError, match="LrScRequest"):
        await env.offer(request={"io_valid": 1})

    assert sent == []
    assert env.history == ()
    assert env.reset_level == 0
    summary = await env.finish()
    assert summary["submitted"] == 0
    assert summary["observed"] == 0
    assert summary["checked"] == 0

    exchange = await env.exchange(**LEGAL_FIELDS)
    assert len(sent) == 1
    assert exchange.settled is True
    summary = await env.finish()
    assert summary["submitted"] == 1
    assert summary["observed"] == 1
    assert summary["checked"] == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_exchange_semantics_distinguish_issue_sample_response_end(env):
    """Issue/sample/response/end are explicit; no handshake or response is invented."""

    assert set(TRANSACTION_API_SEMANTICS) == {
        "request_issue",
        "acceptance",
        "response",
        "completion",
    }
    assert env.transaction_semantics == TRANSACTION_API_SEMANTICS
    assert HANDSHAKE_SUPPORTED is False
    assert RESPONSE_CHANNEL_AVAILABLE is False

    exchange = await env.exchange(**LEGAL_FIELDS)
    assert isinstance(exchange, EdgeExchange)
    assert exchange.issued is True
    assert exchange.accepted is True
    assert exchange.response is None
    assert exchange.settled is True
    assert exchange.request.pin_values() == LEGAL_FIELDS
    assert exchange.reset == 0
    expected_pins = {"clock": 1, "reset": 0, **LEGAL_FIELDS}
    assert exchange.observation.phase == "RISING_STABLE"
    assert exchange.observation.pin_values() == expected_pins
    assert len(env.history) == 1

    summary = await env.finish()
    assert summary["submitted"] == 1
    assert summary["observed"] == 1
    assert summary["checked"] == 1
    history_after = env.history
    summary_again = await env.finish()
    assert summary_again == summary
    assert env.history == history_after
    assert len(env.history) == 1

    second = await env.exchange(
        reset=1,
        io_valid=1,
        io_bits_valid=0,
        io_bits_success=0,
        io_bits_coreid=0xFF,
    )
    assert second.issued is True and second.accepted is True
    assert second.response is None and second.settled is True
    assert second.reset == 1
    assert second.observation.pin_values() == {
        "clock": 1,
        "reset": 1,
        "io_valid": 1,
        "io_bits_valid": 0,
        "io_bits_success": 0,
        "io_bits_coreid": 0xFF,
    }
    assert env.reset_level == 1
    summary = await env.finish()
    assert summary["submitted"] == 2
    assert env.reset_level == 1
    assert len(env.history) == 2

    assert env.dpi_observation_available is False
    with pytest.raises(DpiObservationUnavailable, match="DIFFTEST"):
        env.require_dpi_observation()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_minimal_legal_call_on_sequence(env):
    """S-LRSC-CALL-ON minimal legal edges observe fixed enable [1, 0]."""

    edges = [
        _edge(1, 1, 1, 0x01, reset=0),
        _edge(0, 1, 1, 0x01, reset=0),
    ]
    await _check_sequence(env, edges, [1, 0])


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_minimal_legal_call_continuous_sequence(env):
    """S-LRSC-CALL-CONTINUOUS 4 enabled edges plus withdrawal observe [1,1,1,1,0]."""

    edges = [
        _edge(1, 1, 0, 0x00, reset=0),
        _edge(1, 1, 1, 0x01, reset=0),
        _edge(1, 1, 0, 0x7F, reset=0),
        _edge(1, 1, 1, 0x80, reset=0),
        _edge(0, 1, 1, 0x80, reset=0),
    ]
    await _check_sequence(env, edges, [1, 1, 1, 1, 0])


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_minimal_legal_no_call_sequence(env):
    """S-LRSC-NO-CALL paired control/disabled edges observe fixed [1,0,1,0,1]."""

    edges = [
        _edge(1, 1, 1, 0x10, reset=0),
        _edge(0, 1, 0, 0xFF, reset=0),
        _edge(1, 1, 0, 0x01, reset=0),
        _edge(1, 1, 1, 0x80, reset=1),
        _edge(1, 1, 1, 0x02, reset=0),
    ]
    await _check_sequence(env, edges, [1, 0, 1, 0, 1])


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_minimal_legal_payload_sequence(env):
    """S-LRSC-PAYLOAD 10 enabled edges preserve success/coreid raw pin values."""

    coreids = (0x00, 0x01, 0x7F, 0x80, 0xFF)
    edges = [
        _edge(1, 1, success, coreid, reset=0)
        for success in (0, 1)
        for coreid in coreids
    ]
    observations = await _check_sequence(env, edges, [1] * 10)
    assert [o.io_bits_coreid for o in observations] == list(coreids) * 2
    assert [o.io_bits_success for o in observations] == [0] * 5 + [1] * 5


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_minimal_legal_reset_gate_sequence(env):
    """S-LRSC-RESET-GATE reset 0->1->0 observes fixed [1,0,1] without state claims."""

    edges = [
        _edge(1, 1, 1, 0x11, reset=0),
        _edge(1, 1, 0, 0x22, reset=1),
        _edge(1, 1, 1, 0x33, reset=0),
    ]
    await _check_sequence(env, edges, [1, 0, 1])
    assert env.reset_level == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_minimal_legal_valid_field_sequence(env):
    """S-LRSC-VALID-IGNORED characterization observes [1,1] with same args (Q3 open)."""

    edges = [
        _edge(1, 0, 1, 0x22, reset=0),
        _edge(1, 1, 1, 0x22, reset=0),
    ]
    observations = await _check_sequence(env, edges, [1, 1])
    assert [o.io_bits_valid for o in observations] == [0, 1]
    assert [o.io_bits_success for o in observations] == [1, 1]
    assert [o.io_bits_coreid for o in observations] == [0x22, 0x22]


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_rejects_bad_request_objects_without_issue(env):
    """Malformed request objects and positional non-request values fail cleanly."""

    with pytest.raises(TypeError, match="LrScRequest"):
        await env.exchange(request="not-a-request")
    with pytest.raises(TypeError, match="LrScRequest"):
        await env.exchange(request=LEGAL_FIELDS)
    assert env.history == ()
    summary = await env.finish()
    assert summary["submitted"] == 0
