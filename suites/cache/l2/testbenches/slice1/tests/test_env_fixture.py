"""Paired self-checks for the slice1 transaction environment."""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch, XEventKind

try:
    from suites.cache.l2.testbenches.slice1.env import ARequest, DResponse
except ImportError:
    from suites.cache.l2.testbenches.slice1.env import ARequest, DResponse


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_binding_contract(slice1_env):
    """The active binding has the expected directions, widths, and strict edges."""
    assert slice1_env.clock_owner == "Execution"
    assert slice1_env.input_widths["a_address"] == 48
    assert slice1_env.output_widths["d_data"] == 256
    assert slice1_env.output_widths["d_source"] == 8
    assert slice1_env.output_widths["error_address"] == 46
    assert slice1_env.input_widths["rx_snp_addr"] == 45

    snapshot = slice1_env.sample_outputs()
    assert snapshot["a_ready"].width == 1
    assert snapshot["d_valid"].width == 1
    assert snapshot["d_data"].width == 256

    with pytest.raises(KeyError, match="not_a_slice1_port"):
        slice1_env.drive_inputs({"not_a_slice1_port": 1})


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_scoreboard_positive_and_one_field_negative(slice1_env):
    """The same full-value comparison accepts a match and rejects one changed bit."""
    expected = DResponse(
        opcode=0,
        param=0,
        source=0x5A,
        sink=0x03,
        denied=0,
        echo_is_keyword=0,
        data=0x0123456789ABCDEF,
        corrupt=0,
    )
    actual = DResponse(**{**expected.__dict__})
    slice1_env.compare(expected, actual)

    wrong = DResponse(**{**expected.__dict__, "data": expected.data ^ (1 << 200)})
    with pytest.raises(ScoreboardMismatch) as error:
        slice1_env.compare(expected, wrong)
    assert "data" in str(error.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_request_domain_validation():
    """Out-of-range fields fail at the request boundary before reaching pins."""
    values = {
        "opcode": 0,
        "param": 0,
        "size": 6,
        "source": 1,
        "address": 0x100,
        "req_source": 0,
        "alias": 0,
        "vaddr": 0x100,
        "need_hint": 0,
        "corrupt": 0,
    }
    request = ARequest(**values)
    assert request.address == 0x100
    with pytest.raises(ValueError, match="address"):
        ARequest(**{**values, "address": 1 << 48})
    with pytest.raises(ValueError, match="source"):
        ARequest(**{**values, "source": 1 << 8})


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_idle_timeout_and_real_a_acceptance(slice1_env):
    """Idle completion is bounded, then the real A driver waits for acceptance."""
    await slice1_env.reset(cycles=2)
    with pytest.raises(TimeoutError, match="no D-channel response"):
        await slice1_env.receive_d(timeout_cycles=3)

    request = ARequest(
        opcode=0,
        param=0,
        size=6,
        source=0x5A,
        address=0x1234567800,
        req_source=1,
        alias=0,
        vaddr=0x12345678,
        need_hint=0,
        corrupt=0,
    )
    event = await slice1_env.send_a(request)
    assert event.kind is not XEventKind.TIMEOUT
    assert slice1_env.accepted_requests[-1] == request

    snapshot = await slice1_env.observe_cycles(1)
    assert snapshot["a_ready"].width == 1
    assert snapshot["d_data"].width == 256
