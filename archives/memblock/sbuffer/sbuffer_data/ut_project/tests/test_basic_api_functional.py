"""Basic API functional test for SbufferData (scenario S-BYTE-MASK-WRITE).

One active scenario from ut_project/docs/spec/verification/SbufferData.md is
executed on the real native DUT through the public transaction API handed over
by stage 9.  The test checks matrix cell M-BYTE-SINGLE: capture-edge output is
unchanged and the commit edge updates only the selected byte's data/mask.
"""

from __future__ import annotations

import pytest


@pytest.mark.api
@pytest.mark.scenario("S-BYTE-MASK-WRITE")
@pytest.mark.asyncio
async def test_basic_api_byte_mask_write(env, ut_check):
    """M-BYTE-SINGLE: capture edge stable, commit edge updates one byte/mask."""
    await env.reset(cycles=2)

    ticket = await env.send_write(
        valid=1,
        wvec=0x0001,
        mask=0x0001,
        data=0xAB,
        vword_offset=0,
        wline=0,
    )
    assert ticket.accepted is True
    assert ticket.channels == ("write0",)
    assert ticket.commit_cycle == ticket.issued_cycle + 1

    # Capture edge: accepted, but the write has not committed yet.
    capture = ticket.issue_result
    assert capture.expected.mask[0] == 0
    assert capture.expected.known[0] is False
    ut_check(
        "M-BYTE-SINGLE",
        expected=capture.comparison.expected,
        actual=capture.comparison.actual,
    )

    acceptance = await env.wait_accepted(ticket)
    assert acceptance.accepted is True
    assert acceptance.cycle == ticket.issued_cycle
    assert acceptance.channels == ("write0",)

    # First contract response is sampled at the fixed commit edge (T+1).
    response = await env.wait_response(ticket)
    assert response.uid == ticket.uid
    assert response.cycle == ticket.issued_cycle + 1
    assert response.width_gaps == ()
    assert response.sampled_widths["io_dataOut_0_0_0"] == 8
    assert response.sampled_widths["io_maskOut_0_0_0"] == 1
    assert response.expected.data_at(0, 0, 0) == (0xAB, True)
    assert response.expected.mask_at(0, 0, 0) == 1
    assert response.expected.mask_at(0, 0, 1) == 0
    assert response.expected.known[1] is False
    ut_check(
        "M-BYTE-SINGLE",
        expected=response.comparison.expected,
        actual=response.comparison.actual,
    )

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0
    assert completion.observed_cycles == 1
