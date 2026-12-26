"""Directed native-coverage sweep for active SbufferData scenarios.

These tests close the native line/branch/toggle zeros found in the published
full run without leaving the active, independently modelled legal domain:

* all 16 rows via multi-line wvec=0xFFFF (S-WVEC-MULTILINE);
* all 4 lanes and all 16 bytes via byte-mask writes on both ports
  (S-BYTE-MASK-WRITE, S-LANE-SELECT);
* zero-payload wline broadcasts across all rows (S-WLINE-ZERO);
* all-row mask flush (S-FLUSH-WVEC);
* invalid (valid=0) requests with arbitrary high vwordOffset bits
  (S-INVALID-WRITE), which must produce no state update and legally toggle
  those input bits without probing the deferred lane-alias domain.

Expected values come only from the independent input-history model
(ut_project/model.py) through the normal env comparison path.  Completion is
verified with env.finish(observe_cycles=1).  Deferred/gap scenarios remain
untouched: active writes keep vwordOffset[43:2] zero, dual-port writes never
share a byte, wline payload stays zero and reset is never applied in flight.
"""

from __future__ import annotations

import pytest

from ut_project.transactions import FlushRequest, WriteRequest

ALL_ROWS = (1 << 16) - 1
ALL_BYTES = (1 << 16) - 1
ALL_OFFSET_BITS = (1 << 44) - 1
ONES_DATA = (1 << 128) - 1


async def _write_cycle(env, *, port: int, request: WriteRequest, check_id: str):
    if port == 0:
        return await env.cycle(write0=request, check_id=check_id)
    return await env.cycle(write1=request, check_id=check_id)


@pytest.mark.scenario("S-BYTE-MASK-WRITE", "S-LANE-SELECT", "S-WVEC-MULTILINE")
@pytest.mark.api
@pytest.mark.asyncio
async def test_native_coverage_write_all_rows_lanes_ports(env):
    """Sweep all rows/lanes/bytes through both ports with 0->1->0 payloads."""
    await env.reset(cycles=2, check_id="M-BYTE-ALL")
    for data in (0, ONES_DATA, 0):
        for port in (0, 1):
            for lane in range(4):
                request = WriteRequest(
                    valid=1,
                    wvec=ALL_ROWS,
                    mask=ALL_BYTES,
                    data=data,
                    vword_offset=lane,
                    wline=0,
                )
                await _write_cycle(env, port=port, request=request, check_id="M-BYTE-ALL")
    if env.model.pending_count:
        await env.idle(1, check_id="M-BYTE-ALL")
    completion = await env.finish(observe_cycles=1, check_id="M-BYTE-ALL")
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-BYTE-MASK-WRITE", "S-WLINE-ZERO", "S-FLUSH-WVEC", "S-WVEC-MULTILINE", "S-INVALID-WRITE")
@pytest.mark.api
@pytest.mark.asyncio
async def test_native_coverage_wline_flush_sweep(env):
    """Exercise wline buffers on both ports and all-row mask flush."""
    # Setup reset to establish a clean pre-state; mask is already zero here,
    # so this is not the S-RESET-IDLE nonzero-mask reset scenario and is not
    # attributed to the M-RESET-MASK-CLEAR matrix cell.
    await env.reset(cycles=2)
    for lane in range(4):
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=ALL_ROWS,
                mask=ALL_BYTES,
                data=0,
                vword_offset=lane,
                wline=0,
            ),
            check_id="M-BYTE-ALL",
        )
    for port in (0, 1):
        await _write_cycle(
            env,
            port=port,
            request=WriteRequest(
                valid=1,
                wvec=ALL_ROWS,
                mask=0,
                data=0,
                vword_offset=0,
                wline=1,
            ),
            check_id="M-WLINE-ZERO",
        )
    # Capture wline=0 again on both ports so the line-buffer wline bits toggle
    # back from 1 to 0; mask=0 is a legal zero-mask write.
    for port in (0, 1):
        await _write_cycle(
            env,
            port=port,
            request=WriteRequest(
                valid=1,
                wvec=ALL_ROWS,
                mask=0,
                data=0,
                vword_offset=0,
                wline=0,
            ),
            check_id="M-BYTE-ZERO",
        )
    await env.cycle(
        flush=FlushRequest(valid=1, wvec=ALL_ROWS),
        check_id="M-FLUSH-WVEC-MULTI",
    )
    if env.model.pending_count:
        await env.idle(1, check_id="M-FLUSH-WVEC-MULTI")
    # valid=0 makes the request a legal no-op regardless of payload; driving
    # the full 44-bit vwordOffset toggles the high input bits without probing
    # the deferred lane-alias behavior.  The following idle cycle returns them
    # to zero so both toggle directions are covered.
    await env.cycle(
        write0=WriteRequest(
            valid=0,
            wvec=ALL_ROWS,
            mask=ALL_BYTES,
            data=ONES_DATA,
            vword_offset=ALL_OFFSET_BITS,
            wline=0,
        ),
        write1=WriteRequest(
            valid=0,
            wvec=ALL_ROWS,
            mask=ALL_BYTES,
            data=ONES_DATA,
            vword_offset=ALL_OFFSET_BITS,
            wline=0,
        ),
        check_id="M-INVALID-WRITE",
    )
    completion = await env.finish(observe_cycles=1, check_id="M-INVALID-WRITE")
    assert completion.completed is True
    assert completion.outstanding == 0
