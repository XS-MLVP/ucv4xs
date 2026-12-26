"""API boundary and transaction-phase self-checks for DuplicatedTagArray.

These checks verify request-domain validation, emission/acceptance/response/
completion distinction and independent expected helpers.  They are marked
selftest+envcheck and do not count as DUT functional-scenario credit.
"""

from __future__ import annotations

import pytest

from checker import CheckerIncompleteError
from model import encode_tag
from transactions import (
    MbistRequest,
    ReadNotAcceptedError,
    ReadRequest,
    WriteRequest,
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_api_request_domain_and_field_validation():
    with pytest.raises(ValueError, match="read port"):
        ReadRequest(port=4, idx=0)
    with pytest.raises(ValueError, match="read idx"):
        ReadRequest(port=0, idx=256)
    with pytest.raises(TypeError):
        ReadRequest(port=0)  # missing required field
    with pytest.raises(TypeError):
        ReadRequest(port=0, idx=0, extra_field=1)  # unknown field
    with pytest.raises(ValueError, match="write way_en"):
        WriteRequest(idx=0, way_en=16, tag=0)
    with pytest.raises(ValueError, match="write tag"):
        WriteRequest(idx=0, way_en=0xF, tag=1 << 36)
    with pytest.raises(TypeError):
        WriteRequest(idx=0, way_en=0xF)  # missing tag
    with pytest.raises(ValueError, match="mbist array"):
        MbistRequest(
            array=0x28,
            all=False,
            writeen=False,
            readen=True,
            be=0,
            addr=0,
            addr_rd=0,
            indata=0,
        )
    with pytest.raises(TypeError):
        MbistRequest(
            array=0x20,
            all=False,
            writeen=False,
            readen=True,
            be=0,
            addr=0,
            addr_rd=0,
        )  # missing indata


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_step_rejects_invalid_combinations(env):
    with pytest.raises(TypeError, match="write must be WriteRequest"):
        await env.step(write="not-a-write")
    with pytest.raises(TypeError):
        await env.step(unknown_field=1)
    with pytest.raises(ValueError, match="duplicate read request"):
        await env.step(
            read_requests=[
                ReadRequest(port=0, idx=1),
                ReadRequest(port=0, idx=2),
            ]
        )
    with pytest.raises(ValueError, match="reset assertion"):
        await env.step(reset=True, read_requests=[ReadRequest(port=0, idx=0)])
    with pytest.raises(TypeError, match="reset must be bool"):
        await env.step(reset=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_emission_acceptance_response_and_completion(env):
    # Minimal legal transaction: independent expected for tag=0 is all zero.
    zero_receipt = await env.write(idx=0x00, way_en=0xF, tag=0)
    assert zero_receipt.committed is True
    assert zero_receipt.request == WriteRequest(idx=0x00, way_en=0xF, tag=0)
    zero_response = await env.read(port=0, idx=0x00)
    assert zero_response.codewords == (0, 0, 0, 0)

    # Nonzero tag: independent linear ECC expectation, not DUT readback.
    tag = 0x123456789
    expected = encode_tag(tag)
    receipt = await env.write(idx=0x2A, way_en=0xF, tag=tag)
    assert receipt.committed is True
    response = await env.read(port=3, idx=0x2A)
    assert response.port == 3
    assert response.idx == 0x2A
    assert response.codewords == (expected, expected, expected, expected)

    # Emission, acceptance and response are distinct phases.
    attempts = await env.emit_reads([ReadRequest(port=1, idx=0x2A)])
    assert len(attempts) == 1
    assert attempts[0].accepted is True
    assert isinstance(attempts[0].issue_cycle, int)
    responses = await env.receive_reads(attempts)
    assert responses[1].codewords == (expected, expected, expected, expected)
    await env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_rejected_read_and_pending_response_obligation(env):
    # During the post-reset scan phase a read is not accepted.
    await env.step(reset=True)
    with pytest.raises(ReadNotAcceptedError, match="not accepted"):
        await env.read(port=0, idx=0x00)
    await env.idle(258)
    await env.finish(observe_cycles=1)

    # An accepted read leaves a next-edge response obligation until collected.
    attempt = (await env.emit_reads([ReadRequest(port=2, idx=0x00)]))[0]
    assert attempt.accepted is True
    with pytest.raises(CheckerIncompleteError, match="pending"):
        await env.finish()
    await env.idle(1)
    await env.finish(observe_cycles=1)
