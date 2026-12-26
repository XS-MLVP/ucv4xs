"""Basic transaction API contract self-checks for the ICacheBuffer environment.

These nodes are `selftest`/`envcheck` evidence for the reusable transaction API
implemented in `transactions.py` and `env/__init__.py`.  They check field
validation, phase separation (emission vs acceptance vs completion vs finish
and cleanup), and the minimal legal transactions with independent expected
values required by the basic API tests.  They never count as DUT functional
coverage or as a PASS for any verification scenario.
"""

from __future__ import annotations

import asyncio

import pytest

from checker import CheckerError
from env import ICacheBufferEnv
from transactions import (
    A_EXPECTED_CONSTANTS,
    A_OUTPUT_FIELDS,
    A_REQUEST_FIELDS,
    D_EXPORTED_FIELDS,
    D_RESPONSE_FIELDS,
    ARequest,
    ADelivery,
    DDelivery,
    DResponse,
    expected_a_output,
)

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def test_transaction_fields_validate_missing_unknown_and_range():
    """Required/unknown fields and unsigned widths are rejected, never zero-filled."""
    assert A_REQUEST_FIELDS == ("source", "address", "user_alias")
    assert D_RESPONSE_FIELDS == (
        "opcode",
        "param",
        "size",
        "source",
        "sink",
        "denied",
        "data",
        "corrupt",
    )

    request = ARequest(source=0xF, address=(1 << 48) - 1, user_alias=0x3)
    assert request.as_dict() == {
        "source": 0xF,
        "address": (1 << 48) - 1,
        "user_alias": 0x3,
    }
    with pytest.raises(TypeError):
        ARequest(source=1, address=2)  # missing user_alias
    with pytest.raises(TypeError):
        ARequest(source=1, address=2, user_alias=0, extra=1)  # unknown field
    with pytest.raises(TypeError, match="integer"):
        ARequest(source=True, address=0, user_alias=0)  # bool is not a bit field
    with pytest.raises(ValueError, match="4-bit"):
        ARequest(source=0x10, address=0, user_alias=0)
    with pytest.raises(ValueError, match="48-bit"):
        ARequest(source=0, address=1 << 48, user_alias=0)
    with pytest.raises(ValueError, match="2-bit"):
        ARequest(source=0, address=0, user_alias=-1)

    response = DResponse(
        opcode=0xF,
        param=0x3,
        size=0x7,
        source=0x5,
        sink=0x3FF,
        denied=1,
        data=(1 << 256) - 1,
        corrupt=1,
    )
    assert response.as_dict()["data"] == (1 << 256) - 1
    for missing in D_RESPONSE_FIELDS:
        fields = response.as_dict()
        fields.pop(missing)
        with pytest.raises(TypeError):
            DResponse(**fields)
    fields = response.as_dict()
    fields["extra"] = 1
    with pytest.raises(TypeError):
        DResponse(**fields)
    with pytest.raises(TypeError, match="integer"):
        DResponse(**{**response.as_dict(), "denied": False})
    for name, width, bad in (
        ("opcode", 4, 0x10),
        ("param", 2, 0x4),
        ("size", 3, 0x8),
        ("source", 4, 0x10),
        ("sink", 10, 1 << 10),
        ("denied", 1, 2),
        ("data", 256, 1 << 256),
        ("corrupt", 1, 2),
    ):
        with pytest.raises(ValueError, match=f"{width}-bit"):
            DResponse(**{**response.as_dict(), name: bad})

    # Exact mappings: missing and unknown keys are both explicit errors.
    assert ARequest.from_mapping(request.as_dict()) == request
    with pytest.raises(ValueError, match="missing field"):
        ARequest.from_mapping({"source": 1, "address": 2})
    with pytest.raises(ValueError, match="unknown field"):
        ARequest.from_mapping(
            {"source": 1, "address": 2, "user_alias": 0, "bogus": 9}
        )
    with pytest.raises(TypeError, match="keys must be strings"):
        ARequest.from_mapping({1: 2, "address": 0, "user_alias": 0})
    with pytest.raises(TypeError, match="must be a Mapping"):
        ARequest.from_mapping([1, 2, 3])
    assert DResponse.from_mapping(response.as_dict()) == response
    with pytest.raises(ValueError, match="missing field"):
        DResponse.from_mapping({"opcode": 0, "param": 0})
    with pytest.raises(ValueError, match="unknown field"):
        DResponse.from_mapping({**response.as_dict(), "bogus": 1})


def test_independent_expected_answers_and_passthrough_properties():
    """Expected values come from the fixed answer table plus the input history."""
    request = ARequest(source=0xA, address=0x0000_0000_00A5, user_alias=0x2)
    expected = expected_a_output(request)
    assert expected == {
        "opcode": 0x4,
        "param": 0x0,
        "size": 0x6,
        "source": 0xA,
        "address": 0x0000_0000_00A5,
        "user_alias": 0x2,
        "user_reqSource": 0x1,
        "corrupt": 0x0,
    }
    assert set(expected) == set(A_OUTPUT_FIELDS)
    assert expected["opcode"] == A_EXPECTED_CONSTANTS["opcode"]
    # Independent of the actual DUT output: changing the request changes only
    # the passthrough fields and leaves the constants fixed.
    other = expected_a_output(ARequest(source=0x0, address=0, user_alias=0x0))
    assert other["source"] == 0 and other["address"] == 0 and other["user_alias"] == 0
    for name in ("opcode", "param", "size", "user_reqSource", "corrupt"):
        assert other[name] == expected[name]
    assert ADelivery.expected_for(request) == ADelivery(
        opcode=4,
        param=0,
        size=6,
        source=0xA,
        address=0x00A5,
        user_alias=2,
        user_reqSource=1,
        corrupt=0,
    )

    response = DResponse(
        opcode=0xF,
        param=0x3,
        size=0x7,
        source=0x5,
        sink=0x3FF,
        denied=1,
        data=(1 << 256) - 1,
        corrupt=1,
    )
    expected_d = response.expected_output()
    assert set(expected_d) == set(D_EXPORTED_FIELDS)
    assert "param" not in expected_d and "size" not in expected_d
    assert "sink" not in expected_d
    assert DDelivery.expected_for(response) == DDelivery(
        opcode=0xF,
        source=0x5,
        denied=1,
        data=(1 << 256) - 1,
        corrupt=1,
    )


async def test_api_separates_emission_acceptance_completion_and_finish(env):
    """Real DUT: emission, acceptance, completion, finish and cleanup are distinct."""
    assert not env.closed
    assert env.execution is not None
    assert env.monitor is not None
    await env.reset()
    assert env.counts() == {
        "a_accepted": 0,
        "a_delivered": 0,
        "a_outstanding": 0,
        "d_accepted": 0,
        "d_delivered": 0,
        "d_outstanding": 0,
    }
    assert env.a_emitted == 0 and env.d_emitted == 0

    # Invalid/unknown/missing fields are rejected before any emission happens.
    with pytest.raises(ValueError, match="missing field"):
        env.submit_a({"source": 1, "address": 2})
    with pytest.raises(ValueError, match="unknown field"):
        env.submit_a({"source": 1, "address": 2, "user_alias": 0, "bogus": 9})
    with pytest.raises(TypeError, match="missing: user_alias"):
        await env.offer_a(source=1, address=2)
    with pytest.raises(ValueError, match="missing field"):
        env.submit_d({"opcode": 0, "param": 0})
    with pytest.raises(ValueError, match="unknown field"):
        env.submit_d(
            {
                "opcode": 0,
                "param": 0,
                "size": 0,
                "source": 0,
                "sink": 0,
                "denied": 0,
                "data": 0,
                "corrupt": 0,
                "bogus": 1,
            }
        )
    with pytest.raises(ValueError, match="4-bit"):
        env.submit_a({"source": 0x10, "address": 0, "user_alias": 0})
    assert env.a_emitted == 0 and env.d_emitted == 0
    assert env.outstanding == 0

    # A channel: emission -> acceptance (valid&&ready) -> delivery (valid&&ready).
    request = ARequest(source=0xA, address=0x0000_0000_00A5, user_alias=0x2)
    await env.set_a_ready(0)
    handle = env.submit_a(request)
    await env.wait_cycles(1)
    assert env.a_emitted == 1
    assert env.last_a_emitted == request
    assert env.a_accepted == 1
    assert env.a_outstanding == 1
    assert env.a_delivered == 0  # accepted is not completed
    event = await handle
    assert event.tick is not None
    await env.wait_cycles(2)
    assert env.a_delivered == 0  # downstream ready=0 holds the delivery
    await env.set_a_ready(1)
    delivery = await env.receive_a(timeout_cycles=20)
    assert delivery == ADelivery.expected_for(request)
    assert env.a_delivered == 1
    assert env.a_outstanding == 0

    # D channel: emission -> acceptance -> per-beat in.d completion (no ready).
    response = DResponse(
        opcode=0xF,
        param=0x3,
        size=0x7,
        source=0x5,
        sink=0x3FF,
        denied=1,
        data=(1 << 256) - 1,
        corrupt=1,
    )
    d_handle = env.submit_d(response)
    await env.wait_cycles(1)
    assert env.d_emitted == 1
    assert env.last_d_emitted == response
    assert env.d_accepted == 1
    assert env.d_outstanding == 1
    await d_handle
    assert env.d_delivered == 0  # accepted at out.d is not an in.d beat yet
    d_output = await env.receive_d(timeout_cycles=20)
    assert d_output == DDelivery.expected_for(response)
    assert env.d_delivered == 1
    assert env.d_outstanding == 0

    await env.finish(timeout_cycles=20, observe_cycles=2)
    assert env.counts() == {
        "a_accepted": 1,
        "a_delivered": 1,
        "a_outstanding": 0,
        "d_accepted": 1,
        "d_delivered": 1,
        "d_outstanding": 0,
    }


async def test_api_handles_capacity_boundary_without_loss_or_misattribution(native_dut):
    """Real DUT: a pending emission at full capacity waits for the handshake edge."""
    env = ICacheBufferEnv(native_dut, capture=False, driver_timeout_cycles=60)
    async with env:
        await env.reset()
        await env.set_a_ready(0)
        requests = [
            ARequest(source=i + 1, address=0x1000 + i * 0x111, user_alias=i % 4)
            for i in range(4)
        ]
        for request in requests:
            await env.offer_a(request)
        assert env.a_emitted == 4
        assert env.a_accepted == 4
        assert env.a_outstanding == 4
        assert env.a_delivered == 0

        fifth = ARequest(source=0xF, address=0xDEAD_BEEF, user_alias=0x3)
        handle = env.submit_a(fifth)
        await env.wait_cycles(2)
        # Emission happened, but the full buffer has not accepted it yet.
        assert env.a_emitted == 5
        assert env.a_accepted == 4
        assert env.a_outstanding == 4
        assert env.a_ready_low_seen is True
        assert env.a_in_ready_low_seen is True
        assert not handle.done()

        await env.set_a_ready(1)
        await handle
        assert env.a_accepted == 5
        # Releasing ready may already complete older deliveries in parallel;
        # accepted - delivered must equal the still-outstanding count.
        assert env.a_outstanding == 5 - env.a_delivered

        deliveries = [
            await env.receive_a(timeout_cycles=40) for _ in range(5)
        ]
        expected = [
            ADelivery.expected_for(request) for request in [*requests, fifth]
        ]
        assert deliveries == expected
        assert env.a_delivered == 5
        assert env.a_outstanding == 0
        await env.finish(timeout_cycles=40, observe_cycles=2)
        assert env.counts()["a_accepted"] == 5
        assert env.counts()["a_delivered"] == 5


async def test_env_cleanup_releases_resources_and_rejects_post_close_use(native_dut):
    """Leaving the environment releases Execution/monitor and blocks new work."""
    env = ICacheBufferEnv(native_dut, capture=False)
    async with env:
        await env.reset()
        assert env.execution is not None
        assert env.monitor is not None
    assert env.closed is True
    assert env.execution is None
    assert env.monitor is None
    with pytest.raises(RuntimeError, match="closed"):
        env.submit_a(ARequest(source=1, address=2, user_alias=0))
    with pytest.raises(RuntimeError, match="closed"):
        await env.wait_cycles(1)
    with pytest.raises(RuntimeError, match="closed"):
        await env.finish(timeout_cycles=1, observe_cycles=0)
