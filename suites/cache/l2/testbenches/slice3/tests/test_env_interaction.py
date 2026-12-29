"""Paired self-checks for the Slice_3 transaction environment.

These nodes validate binding, sampling, driving, and comparison infrastructure.
They are intentionally marked ``selftest`` and ``envcheck`` so they do not count
as Slice_3 functional scenarios.
"""

from __future__ import annotations

import pytest
from toffee import ScoreboardMismatch


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_comparison_known_positive_and_negative(slice3_env):
    """The same comparison path accepts a known sample and rejects one-bit error."""
    known = {
        "source": 0x23,
        "data": 0x0123456789ABCDEF,
        "valid": 1,
    }
    slice3_env.check("M-ENV-SELFTEST", expected=known, actual=dict(known))
    wrong = dict(known)
    wrong["data"] ^= 1 << 63
    with pytest.raises(ScoreboardMismatch, match="M-ENV-SELFTEST"):
        slice3_env.check("M-ENV-SELFTEST", expected=known, actual=wrong)


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_samples_real_outputs_and_widths(slice3_env):
    """A real rising edge yields one immutable all-output snapshot."""
    await slice3_env.reset()
    transfer = await slice3_env.latest_cycle()
    snapshot = transfer.value
    assert set(snapshot) == set(slice3_env.outputs)
    slice3_env.check_widths("a_out", {"ready": 1}, checkpoint="M-ENV-WIDTH-A")
    slice3_env.check_widths(
        "d_out",
        {"valid": 1, "source": 8, "data": 256},
        checkpoint="M-ENV-WIDTH-D",
    )


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_a_driver_waits_for_real_ready(slice3_env):
    """A complete legal A payload is accepted by the native driver handshake."""
    await slice3_env.reset()
    request = {
        "opcode": 0,
        "param": 0,
        "size": 3,
        "source": 0x23,
        "address": 0x0000000000001000,
        "user_reqSource": 0,
        "user_alias": 0,
        "user_vaddr": 0,
        "echo_isKeyword": 0,
        "user_needHint": 0,
        "corrupt": 0,
    }
    accepted = await slice3_env.send_a(request, timeout_seconds=10.0)
    assert accepted is not None
    assert accepted.tick >= 0
