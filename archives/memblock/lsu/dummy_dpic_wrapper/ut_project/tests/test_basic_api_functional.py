"""Real-DUT basic transaction API scenarios for DummyDPICWrapper_LrScEvent.

These are @pytest.mark.api cases that execute the real native DUT through the
stable env transaction API and are associated with the declared scenarios in
verification spec section 8.2. They preserve the observable-domain contract of
the current build:

- request issue: exact LrScRequest fields are validated and driven once before
  the rising edge through the single request driver;
- acceptance/sampling: no ready/valid handshake exists; "accepted" only means
  the rising edge was sampled into an immutable six-pin snapshot;
- response: the DUT has no output port and the DPI function returns void; the
  current build has no DIFFTEST DPI branch and no test-side stub, so the first
  contractual response is always None and DPI observation is explicitly
  unavailable rather than a fabricated zero-call result;
- completion: env.finish() reconciles offered/observed/checked edge obligations
  without extra cycles, reset, or fabricated responses.

The independent expected values come only from the driven input history and the
candidate enable rule enable = io_valid & ~reset (inferred, Q1/Q3/Q4/Q5 open).
These tests do NOT claim DPI call counts/arguments or hardware acceptance;
those obligations remain unverified until an independent contract and an
observable DIFFTEST build/stub exist.
"""

import pytest

from env import (
    DpiObservationUnavailable,
    HANDSHAKE_SUPPORTED,
    RESPONSE_CHANNEL_AVAILABLE,
)
from transactions import LRSC_REQUEST_FIELDS, LrScRequest

LEGAL_FIELDS = {
    "io_valid": 1,
    "io_bits_valid": 1,
    "io_bits_success": 1,
    "io_bits_coreid": 0x01,
}


def _edge(reset, io_valid, io_bits_valid, io_bits_success, io_bits_coreid):
    return {
        "reset": reset,
        "io_valid": io_valid,
        "io_bits_valid": io_bits_valid,
        "io_bits_success": io_bits_success,
        "io_bits_coreid": io_bits_coreid,
    }


def _expected_enables_from_input_history(edges):
    """Derive candidate enable per edge from driven fields only (inferred)."""

    return [int(edge["io_valid"] == 1 and edge["reset"] == 0) for edge in edges]


async def _run_observable_sequence(env, edges):
    """Drive real DUT edges via env.exchange and check the observable domain."""

    assert env.dpi_observation_available is False
    assert HANDSHAKE_SUPPORTED is False
    assert RESPONSE_CHANNEL_AVAILABLE is False
    with pytest.raises(DpiObservationUnavailable):
        env.require_dpi_observation()

    expected_enables = _expected_enables_from_input_history(edges)
    observations = []
    for edge in edges:
        exchange = await env.exchange(**edge)

        # Issue / acceptance / response / settlement semantics are explicit.
        assert exchange.issued is True
        assert exchange.accepted is True
        assert exchange.response is None
        assert exchange.settled is True
        assert exchange.request.pin_values() == {
            name: edge[name] for name in LRSC_REQUEST_FIELDS
        }
        assert exchange.reset == edge["reset"]

        observation = exchange.observation
        assert observation.phase == "RISING_STABLE"
        assert observation.clock == 1
        # Independent expected pins come from the driven input history.
        expected_pins = {"clock": 1, **edge}
        assert observation.pin_values() == expected_pins
        observations.append(observation)

    # Check the candidate enable property on the sampled input snapshots.
    observed_enables = [
        int(observation.io_valid == 1 and observation.reset == 0)
        for observation in observations
    ]
    assert observed_enables == expected_enables

    assert len(env.history) == len(edges)
    assert env.history == tuple(observations)
    for previous, current in zip(observations, observations[1:]):
        assert current.tick > previous.tick

    summary = await env.finish()
    assert summary["submitted"] == len(edges)
    assert summary["observed"] == len(edges)
    assert summary["checked"] == len(edges)
    assert summary["dpi_observation_available"] is False
    # finish() must not fabricate extra edges, reset, or responses.
    assert len(env.history) == len(edges)
    return observations


@pytest.mark.api
@pytest.mark.scenario("S-LRSC-CALL-ON")
async def test_api_call_on_observable_sequence(env):
    """API-LEGAL-MIN/API-LEGAL-REJECT boundary and S-LRSC-CALL-ON enable [1,0].

    Observed domain only: real DUT input issue/sampling and enable property.
    DPI call count/args remain unverified in this build (Q1/Q6 open).
    """

    edges = [
        _edge(0, 1, 1, 1, 0x01),
        _edge(0, 0, 1, 1, 0x01),
    ]
    observations = await _run_observable_sequence(env, edges)
    assert [o.io_bits_coreid for o in observations] == [0x01, 0x01]
    assert [o.io_bits_success for o in observations] == [1, 1]


@pytest.mark.api
@pytest.mark.scenario("S-LRSC-CALL-CONTINUOUS")
async def test_api_call_continuous_observable_sequence(env):
    """S-LRSC-CALL-CONTINUOUS: four enabled edges then withdrawal, [1,1,1,1,0]."""

    edges = [
        _edge(0, 1, 1, 0, 0x00),
        _edge(0, 1, 1, 1, 0x01),
        _edge(0, 1, 1, 0, 0x7F),
        _edge(0, 1, 1, 1, 0x80),
        _edge(0, 0, 1, 1, 0x80),
    ]
    observations = await _run_observable_sequence(env, edges)
    assert [o.io_bits_success for o in observations] == [0, 1, 0, 1, 1]
    assert [o.io_bits_coreid for o in observations] == [0x00, 0x01, 0x7F, 0x80, 0x80]


@pytest.mark.api
@pytest.mark.scenario("S-LRSC-NO-CALL")
async def test_api_no_call_observable_sequence(env):
    """S-LRSC-NO-CALL: paired enabled/disabled edges observe [1,0,1,0,1]."""

    edges = [
        _edge(0, 1, 1, 1, 0x10),
        _edge(0, 0, 1, 0, 0xFF),
        _edge(0, 1, 1, 0, 0x01),
        _edge(1, 1, 1, 1, 0x80),
        _edge(0, 1, 1, 1, 0x02),
    ]
    observations = await _run_observable_sequence(env, edges)
    # Control edges carry enable=1 and disabled edges carry enable=0.
    assert [o.io_valid for o in observations] == [1, 0, 1, 1, 1]
    assert [o.reset for o in observations] == [0, 0, 0, 1, 0]


@pytest.mark.api
@pytest.mark.scenario("S-LRSC-PAYLOAD")
async def test_api_payload_observable_sequence(env):
    """S-LRSC-PAYLOAD: success 0/1 x coreid boundary values keep raw 8-bit form."""

    coreids = (0x00, 0x01, 0x7F, 0x80, 0xFF)
    edges = [
        _edge(0, 1, 1, success, coreid)
        for success in (0, 1)
        for coreid in coreids
    ]
    observations = await _run_observable_sequence(env, edges)
    assert [o.io_bits_success for o in observations] == [0] * 5 + [1] * 5
    assert [o.io_bits_coreid for o in observations] == list(coreids) * 2
    # High-bit values must stay raw 0x80/0xFF (no sign-extension substitute).
    assert [o.io_bits_coreid for o in observations if o.io_bits_coreid >= 0x80] == [
        0x80,
        0xFF,
        0x80,
        0xFF,
    ]


@pytest.mark.api
@pytest.mark.scenario("S-LRSC-RESET-GATE")
async def test_api_reset_gate_observable_sequence(env):
    """S-LRSC-RESET-GATE: reset 0->1->0 gates only the reset=1 edge, [1,0,1]."""

    edges = [
        _edge(0, 1, 1, 1, 0x11),
        _edge(1, 1, 1, 0, 0x22),
        _edge(0, 1, 1, 1, 0x33),
    ]
    observations = await _run_observable_sequence(env, edges)
    assert [o.reset for o in observations] == [0, 1, 0]
    assert [o.io_bits_success for o in observations] == [1, 0, 1]
    assert [o.io_bits_coreid for o in observations] == [0x11, 0x22, 0x33]
    assert env.reset_level == 0


@pytest.mark.api
@pytest.mark.scenario("S-LRSC-VALID-IGNORED")
async def test_api_valid_field_characterization_sequence(env):
    """S-LRSC-VALID-IGNORED: io_bits_valid 0/1 with identical args, [1,1].

    Characterization only: io_bits_valid semantics remain Q3 open; this test
    does not assert a confirmed contract for valid gating.
    """

    edges = [
        _edge(0, 1, 0, 1, 0x22),
        _edge(0, 1, 1, 1, 0x22),
    ]
    observations = await _run_observable_sequence(env, edges)
    assert [o.io_bits_valid for o in observations] == [0, 1]
    assert [o.io_bits_success for o in observations] == [1, 1]
    assert [o.io_bits_coreid for o in observations] == [0x22, 0x22]


@pytest.mark.api
async def test_api_rejects_illegal_requests_before_issue(env, monkeypatch):
    """API-LEGAL-REJECT: illegal input is rejected before driving or clocking."""

    sent = []
    original_send = env.request_driver.send

    async def spy_send(transaction):
        sent.append(transaction)
        return await original_send(transaction)

    monkeypatch.setattr(env.request_driver, "send", spy_send)

    with pytest.raises(ValueError, match="unknown"):
        await env.exchange(**{**LEGAL_FIELDS, "bogus": 1})
    with pytest.raises(ValueError, match="clock"):
        await env.exchange(**{**LEGAL_FIELDS, "clock": 1})
    missing = {
        name: value
        for name, value in LEGAL_FIELDS.items()
        if name != "io_bits_coreid"
    }
    with pytest.raises(ValueError, match="missing"):
        await env.exchange(**missing)
    with pytest.raises(ValueError, match="io_valid"):
        await env.exchange(**{**LEGAL_FIELDS, "io_valid": 2})
    with pytest.raises(ValueError, match="io_bits_coreid"):
        await env.exchange(**{**LEGAL_FIELDS, "io_bits_coreid": 0x100})
    with pytest.raises(TypeError, match="8-bit integer"):
        await env.exchange(**{**LEGAL_FIELDS, "io_bits_coreid": True})
    with pytest.raises(ValueError, match="reset"):
        await env.exchange(reset=2, **LEGAL_FIELDS)
    with pytest.raises(TypeError, match="not both"):
        await env.exchange(LrScRequest.from_mapping(LEGAL_FIELDS), **LEGAL_FIELDS)
    with pytest.raises(TypeError, match="LrScRequest"):
        await env.exchange(request="not-a-request")

    assert sent == []
    assert env.history == ()
    assert env.reset_level == 0
    summary = await env.finish()
    assert summary["submitted"] == 0
    assert summary["observed"] == 0
    assert summary["checked"] == 0

    # The fixture remains usable after rejected requests: one legal exchange.
    exchange = await env.exchange(**LEGAL_FIELDS)
    assert exchange.issued is True and exchange.accepted is True
    assert exchange.response is None and exchange.settled is True
    assert len(sent) == 1
    summary = await env.finish()
    assert summary["submitted"] == 1
    assert summary["observed"] == 1
    assert summary["checked"] == 1
