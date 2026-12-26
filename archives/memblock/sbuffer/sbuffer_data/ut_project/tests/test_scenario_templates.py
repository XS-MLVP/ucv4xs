"""Executable scenario tests for SbufferData (batch 1: write/flush/data scenarios).

Each active scenario from ut_project/docs/spec/verification/SbufferData.md is
driven on the real native DUT through the public transaction/environment API.
Stimulus is legal per the declared domain, expected values come only from the
input-history model (ut_project/model.py, inferred requirements), and every
planned matrix cell is compared with ut_check at the real comparison point.

Batch 1 covers S-BYTE-MASK-WRITE (multi/all/unselected cells), S-INVALID-WRITE,
S-DUAL-PORT-MERGE, S-FLUSH-LINE, S-FLUSH-WVEC, S-FLUSH-WRITE-SAME,
S-FLUSH-WRITE-DIFF, S-FLUSH-INVALID, S-IDLE-STABLE and S-DATA-UNINIT.
The remaining active scenario templates stay as explicit placeholders until
their batch is implemented.
"""

from __future__ import annotations

import pytest

from ut_project.transactions import FlushRequest, WriteRequest

ROWS = 16
LANES = 4
BYTES = 16


def _idx(line: int, lane: int, byte: int) -> int:
    return (line * LANES + lane) * BYTES + byte


def _pattern(seed: int) -> int:
    value = 0
    for byte in range(BYTES):
        value |= ((seed + byte * 17) & 0xFF) << (8 * byte)
    return value


def _byte(value: int, byte: int) -> int:
    return (value >> (8 * byte)) & 0xFF


def _snapshot_vector(snapshot):
    """Extract actual readable data/mask leaves for hold/unchanged checks."""
    data = []
    mask = []
    for line in range(ROWS):
        for lane in range(LANES):
            for byte in range(BYTES):
                d_leaf = snapshot["data"][f"d_{line}_{lane}_{byte}"]
                m_leaf = snapshot["mask"][f"m_{line}_{lane}_{byte}"]
                data.append(
                    int(d_leaf.as_int()) if getattr(d_leaf, "is_known", True) else None
                )
                mask.append(
                    int(m_leaf.as_int()) if getattr(m_leaf, "is_known", True) else None
                )
    return tuple(data), tuple(mask)


def _assert_lane_data(actual, line: int, lane: int, payload: int) -> None:
    for byte in range(BYTES):
        assert actual["data"][_idx(line, lane, byte)] == _byte(payload, byte), (
            line,
            lane,
            byte,
        )


def _assert_lane_mask(actual, line: int, lane: int, value: int) -> None:
    for byte in range(BYTES):
        assert actual["mask"][_idx(line, lane, byte)] == value, (line, lane, byte)


async def _write_cycle(
    env,
    request: WriteRequest,
    *,
    capture_id: str | None = None,
    commit_id: str | None = None,
    port: int = 0,
):
    if port == 0:
        capture = await env.cycle(write0=request, check_id=capture_id)
    else:
        capture = await env.cycle(write1=request, check_id=capture_id)
    commit = (await env.idle(1, check_id=commit_id))[-1]
    return capture, commit


@pytest.mark.scenario("S-BYTE-MASK-WRITE")
@pytest.mark.api
@pytest.mark.asyncio
async def test_byte_mask_write_multi_all_unselected(env, ut_check):
    """S-BYTE-MASK-WRITE matrix M-BYTE-ALL, M-BYTE-MULTI, M-BYTE-UNSELECTED.

    Oracle: input-history byte data/mask/known model (inferred FC-BYTE-MASK-WRITE).
    Completion: capture-edge hold and commit-edge exact updates compared, then
    finish() confirms no residual pending request.
    """
    await env.reset(cycles=2)

    lane0_base = _pattern(0x10)
    lane1_base = _pattern(0x40)
    row1_base = _pattern(0x80)
    lane0_new = _pattern(0xC0)

    # M-BYTE-ALL: full 16-bit mask writes all 16 bytes/mask bits of the target lane.
    capture, commit = await _write_cycle(
        env,
        WriteRequest(
            valid=1, wvec=0x0001, mask=0xFFFF, data=lane0_base, vword_offset=0, wline=0
        ),
        capture_id="M-BYTE-ALL",
        commit_id="M-BYTE-ALL",
    )
    assert env.model.pending_count == 0
    _assert_lane_mask(commit.comparison.actual, 0, 0, 1)
    _assert_lane_data(commit.comparison.actual, 0, 0, lane0_base)
    for lane in (1, 2, 3):
        _assert_lane_mask(commit.comparison.actual, 0, lane, 0)
    for line in range(1, ROWS):
        for lane in range(LANES):
            _assert_lane_mask(commit.comparison.actual, line, lane, 0)

    # Establish unselected-lane and unselected-row baselines.
    await _write_cycle(
        env,
        WriteRequest(
            valid=1, wvec=0x0001, mask=0xFFFF, data=lane1_base, vword_offset=1, wline=0
        ),
    )
    await _write_cycle(
        env,
        WriteRequest(
            valid=1, wvec=0x0002, mask=0xFFFF, data=row1_base, vword_offset=0, wline=0
        ),
    )
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    assert env.model.pending_count == 0

    # M-BYTE-MULTI: subset mask 0x00A5 updates only hit bytes, keeps the rest.
    subset_mask = 0x00A5
    capture, commit = await _write_cycle(
        env,
        WriteRequest(
            valid=1, wvec=0x0001, mask=subset_mask, data=lane0_new, vword_offset=0, wline=0
        ),
        capture_id="M-BYTE-MULTI",
        commit_id="M-BYTE-MULTI",
    )
    # Capture edge must not apply the request yet.
    assert _snapshot_vector(capture.snapshot) == pre_vec
    assert env.model.pending_count == 0
    ut_check(
        "M-BYTE-UNSELECTED",
        expected=commit.comparison.expected,
        actual=commit.comparison.actual,
    )
    for byte in range(BYTES):
        hit = (subset_mask >> byte) & 1
        expected_byte = _byte(lane0_new if hit else lane0_base, byte)
        assert commit.comparison.actual["data"][_idx(0, 0, byte)] == expected_byte
        assert commit.comparison.actual["mask"][_idx(0, 0, byte)] == 1
    # Unselected lane and unselected row keep their baseline data and mask.
    _assert_lane_data(commit.comparison.actual, 0, 1, lane1_base)
    _assert_lane_mask(commit.comparison.actual, 0, 1, 1)
    _assert_lane_data(commit.comparison.actual, 1, 0, row1_base)
    _assert_lane_mask(commit.comparison.actual, 1, 0, 1)

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-BYTE-MASK-WRITE")
@pytest.mark.api
@pytest.mark.asyncio
async def test_byte_mask_zero_write_no_change(env, ut_check):
    """S-BYTE-MASK-WRITE matrix M-BYTE-ZERO.

    Oracle: input-history byte data/mask/known model (inferred FC-BYTE-MASK-WRITE).
    A valid wline=0 write with mask=0 is still accepted into the fixed two-edge
    pipeline but changes no data byte and sets no mask bit. Completion: capture
    and commit snapshots compared for written and unwritten targets, then finish().
    """
    await env.reset(cycles=2)
    lane0_base = _pattern(0x1D)
    row1_base = _pattern(0x51)

    # Establish a known written lane and a separate written row baseline.
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0001, mask=0xFFFF, data=lane0_base, vword_offset=0, wline=0),
    )
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0002, mask=0xFFFF, data=row1_base, vword_offset=1, wline=0),
    )
    assert env.model.pending_count == 0

    # mask=0 write to an already-written lane: accepted, commits with no change.
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=0x0001, mask=0x0000, data=_pattern(0x95), vword_offset=0, wline=0
        ),
        check_id="M-BYTE-ZERO",
    )
    assert env.model.pending_count == 1
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-BYTE-ZERO"))[-1]
    assert env.model.pending_count == 0
    assert _snapshot_vector(commit.snapshot) == pre_vec
    ut_check(
        "M-BYTE-ZERO",
        expected=commit.comparison.expected,
        actual=commit.comparison.actual,
    )
    _assert_lane_data(commit.comparison.actual, 0, 0, lane0_base)
    _assert_lane_mask(commit.comparison.actual, 0, 0, 1)
    _assert_lane_data(commit.comparison.actual, 1, 1, row1_base)
    _assert_lane_mask(commit.comparison.actual, 1, 1, 1)

    # mask=0 write to an unwritten lane: mask stays 0 and data remains unknown.
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=0x0020, mask=0x0000, data=_pattern(0xC3), vword_offset=2, wline=0
        ),
        check_id="M-BYTE-ZERO",
    )
    assert env.model.pending_count == 1
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-BYTE-ZERO"))[-1]
    assert env.model.pending_count == 0
    assert _snapshot_vector(commit.snapshot) == pre_vec
    for byte in range(BYTES):
        idx = _idx(5, 2, byte)
        assert commit.comparison.expected["data"][idx] is None
        assert commit.comparison.actual["data"][idx] is None
        assert commit.comparison.actual["mask"][idx] == 0

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-INVALID-WRITE")
@pytest.mark.asyncio
async def test_invalid_write_no_side_effect(env, ut_check):
    """S-INVALID-WRITE matrix M-INVALID-WRITE, M-INVALID-WRITE-WLINE.

    Oracle: input-history model changes nothing when writeReq.valid=0
    (inferred FC-INVALID-WRITE). Completion: request beat plus two idle beats
    compared for both wline=0 and wline=1, then finish().
    """
    await env.reset(cycles=2)
    base0 = _pattern(0x21)
    base1 = _pattern(0x65)
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0001, mask=0xFFFF, data=base0, vword_offset=0, wline=0),
    )
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0004, mask=0xFFFF, data=base1, vword_offset=1, wline=0),
    )
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    assert env.model.pending_count == 0

    # wline=0 invalid write with arbitrary nonzero payload fields.
    beat = await env.cycle(
        write0=WriteRequest(
            valid=0,
            wvec=0xFFFF,
            mask=0xFFFF,
            data=_pattern(0x99),
            vword_offset=2,
            wline=0,
        ),
        check_id="M-INVALID-WRITE",
    )
    assert env.model.pending_count == 0
    assert _snapshot_vector(beat.snapshot) == pre_vec
    for _ in range(2):
        idle = (await env.idle(1, check_id="M-INVALID-WRITE"))[-1]
        assert env.model.pending_count == 0
        assert _snapshot_vector(idle.snapshot) == pre_vec

    # wline=1 invalid write must not broadcast a whole row.
    beat = await env.cycle(
        write0=WriteRequest(
            valid=0,
            wvec=0x0005,
            mask=0x0000,
            data=_pattern(0x33),
            vword_offset=1,
            wline=1,
        ),
        check_id="M-INVALID-WRITE-WLINE",
    )
    assert env.model.pending_count == 0
    assert _snapshot_vector(beat.snapshot) == pre_vec
    for _ in range(2):
        idle = (await env.idle(1, check_id="M-INVALID-WRITE-WLINE"))[-1]
        assert env.model.pending_count == 0
        assert _snapshot_vector(idle.snapshot) == pre_vec

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-DUAL-PORT-MERGE")
@pytest.mark.asyncio
async def test_dual_port_merge(env, ut_check):
    """S-DUAL-PORT-MERGE matrix M-DUAL-DIFFLINE, M-DUAL-DIFFLANE, M-DUAL-DISJOINT.

    Oracle: input-history model merges both ports' disjoint byte writes
    (inferred FC-DUAL-PORT non-overlapping portion). Completion: capture hold
    and commit merge compared for all three same-cycle combinations, then finish().
    """
    await env.reset(cycles=2)
    pat_a = _pattern(0x11)
    pat_b = _pattern(0x47)

    # M-DUAL-DIFFLINE: port0 row 0, port1 row 1.
    p0 = WriteRequest(valid=1, wvec=0x0001, mask=0xFFFF, data=pat_a, vword_offset=0, wline=0)
    p1 = WriteRequest(valid=1, wvec=0x0002, mask=0xFFFF, data=pat_b, vword_offset=0, wline=0)
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(write0=p0, write1=p1, check_id="M-DUAL-DIFFLINE")
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-DUAL-DIFFLINE"))[-1]
    assert env.model.pending_count == 0
    _assert_lane_data(commit.comparison.actual, 0, 0, pat_a)
    _assert_lane_mask(commit.comparison.actual, 0, 0, 1)
    _assert_lane_data(commit.comparison.actual, 1, 0, pat_b)
    _assert_lane_mask(commit.comparison.actual, 1, 0, 1)

    # M-DUAL-DIFFLANE: same row 2, lane 0 and lane 1.
    p0 = WriteRequest(valid=1, wvec=0x0004, mask=0xFFFF, data=pat_a, vword_offset=0, wline=0)
    p1 = WriteRequest(valid=1, wvec=0x0004, mask=0xFFFF, data=pat_b, vword_offset=1, wline=0)
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(write0=p0, write1=p1, check_id="M-DUAL-DIFFLANE")
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-DUAL-DIFFLANE"))[-1]
    assert env.model.pending_count == 0
    _assert_lane_data(commit.comparison.actual, 2, 0, pat_a)
    _assert_lane_mask(commit.comparison.actual, 2, 0, 1)
    _assert_lane_data(commit.comparison.actual, 2, 1, pat_b)
    _assert_lane_mask(commit.comparison.actual, 2, 1, 1)
    for lane in (2, 3):
        _assert_lane_mask(commit.comparison.actual, 2, lane, 0)

    # M-DUAL-DISJOINT: same row 3, same lane 0, disjoint masks 0x00FF / 0xFF00.
    p0 = WriteRequest(valid=1, wvec=0x0008, mask=0x00FF, data=pat_a, vword_offset=0, wline=0)
    p1 = WriteRequest(valid=1, wvec=0x0008, mask=0xFF00, data=pat_b, vword_offset=0, wline=0)
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(write0=p0, write1=p1, check_id="M-DUAL-DISJOINT")
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-DUAL-DISJOINT"))[-1]
    assert env.model.pending_count == 0
    for byte in range(BYTES):
        expected_byte = _byte(pat_a if byte < 8 else pat_b, byte)
        assert commit.comparison.actual["data"][_idx(3, 0, byte)] == expected_byte
        assert commit.comparison.actual["mask"][_idx(3, 0, byte)] == 1

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-FLUSH-LINE")
@pytest.mark.asyncio
async def test_flush_line_clears_mask_preserves_data(env, ut_check):
    """S-FLUSH-LINE matrix M-FLUSH-LINE-CLEAR, M-FLUSH-LINE-OTHER.

    Oracle: input-history model clears mask of the flushed row and preserves
    known data (inferred FC-FLUSH-LINE). Completion: capture hold and commit
    clear compared, other rows unchanged, residual idle, then finish().
    """
    await env.reset(cycles=2)
    pat_a = _pattern(0x12)
    pat_b = _pattern(0x56)
    pat_c = _pattern(0x9A)
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0008, mask=0xFFFF, data=pat_a, vword_offset=0, wline=0),
    )
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0008, mask=0xFFFF, data=pat_b, vword_offset=1, wline=0),
    )
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0004, mask=0xFFFF, data=pat_c, vword_offset=0, wline=0),
    )
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    assert env.model.pending_count == 0

    capture = await env.cycle(
        flush=FlushRequest(valid=1, wvec=0x0008), check_id="M-FLUSH-LINE-CLEAR"
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-FLUSH-LINE-CLEAR"))[-1]
    ut_check(
        "M-FLUSH-LINE-OTHER",
        expected=commit.comparison.expected,
        actual=commit.comparison.actual,
    )
    assert env.model.pending_count == 0
    for lane in range(LANES):
        _assert_lane_mask(commit.comparison.actual, 3, lane, 0)
    _assert_lane_data(commit.comparison.actual, 3, 0, pat_a)
    _assert_lane_data(commit.comparison.actual, 3, 1, pat_b)
    _assert_lane_mask(commit.comparison.actual, 2, 0, 1)
    _assert_lane_data(commit.comparison.actual, 2, 0, pat_c)

    tail = (await env.idle(1, check_id="M-FLUSH-LINE-CLEAR"))[-1]
    assert env.model.pending_count == 0
    for lane in range(LANES):
        _assert_lane_mask(tail.comparison.actual, 3, lane, 0)

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-FLUSH-WVEC")
@pytest.mark.asyncio
async def test_flush_wvec_multi(env, ut_check):
    """S-FLUSH-WVEC matrix M-FLUSH-WVEC-MULTI, M-FLUSH-WVEC-UNSET.

    Oracle: input-history model clears mask on every wvec-selected row and
    preserves data/unset rows (inferred FC-FLUSH-WVEC). Completion: two-row,
    multi-row and all-16-row bitmaps compared at capture/commit, then finish().
    """
    await env.reset(cycles=2)
    pat_a = _pattern(0x23)
    pat_b = _pattern(0x67)
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0xFFFF, mask=0xFFFF, data=pat_a, vword_offset=0, wline=0),
    )
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0001, mask=0xFFFF, data=pat_b, vword_offset=1, wline=0),
    )

    # Two-row bitmap 0x0003 clears rows 0 and 1.
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(
        flush=FlushRequest(valid=1, wvec=0x0003), check_id="M-FLUSH-WVEC-MULTI"
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-FLUSH-WVEC-MULTI"))[-1]
    ut_check(
        "M-FLUSH-WVEC-UNSET",
        expected=commit.comparison.expected,
        actual=commit.comparison.actual,
    )
    assert env.model.pending_count == 0
    for lane in range(LANES):
        _assert_lane_mask(commit.comparison.actual, 0, lane, 0)
        _assert_lane_mask(commit.comparison.actual, 1, lane, 0)
    _assert_lane_data(commit.comparison.actual, 0, 0, pat_a)
    _assert_lane_data(commit.comparison.actual, 0, 1, pat_b)
    for line in range(2, ROWS):
        _assert_lane_mask(commit.comparison.actual, line, 0, 1)
        _assert_lane_data(commit.comparison.actual, line, 0, pat_a)

    # Multi-row bitmap 0x0F0F clears rows 0..3 and 8..11.
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(
        flush=FlushRequest(valid=1, wvec=0x0F0F), check_id="M-FLUSH-WVEC-MULTI"
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-FLUSH-WVEC-MULTI"))[-1]
    ut_check(
        "M-FLUSH-WVEC-UNSET",
        expected=commit.comparison.expected,
        actual=commit.comparison.actual,
    )
    assert env.model.pending_count == 0
    for line in list(range(0, 4)) + list(range(8, 12)):
        for lane in range(LANES):
            _assert_lane_mask(commit.comparison.actual, line, lane, 0)
    for line in list(range(4, 8)) + list(range(12, 16)):
        _assert_lane_mask(commit.comparison.actual, line, 0, 1)
        _assert_lane_data(commit.comparison.actual, line, 0, pat_a)

    # All-16-row bitmap 0xFFFF clears every row.
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(
        flush=FlushRequest(valid=1, wvec=0xFFFF), check_id="M-FLUSH-WVEC-MULTI"
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-FLUSH-WVEC-MULTI"))[-1]
    assert env.model.pending_count == 0
    for line in range(ROWS):
        for lane in range(LANES):
            _assert_lane_mask(commit.comparison.actual, line, lane, 0)
    _assert_lane_data(commit.comparison.actual, 0, 0, pat_a)
    _assert_lane_data(commit.comparison.actual, 0, 1, pat_b)

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-FLUSH-WRITE-SAME")
@pytest.mark.asyncio
async def test_flush_write_same_line(env, ut_check):
    """S-FLUSH-WRITE-SAME matrix M-FLUSH-WRITE-SAME-MASK, M-FLUSH-WRITE-SAME-WLINE.

    Oracle: input-history model applies flush-first then write-set priority on
    the same row (inferred FC-FLUSH-WRITE-CONCURRENT). Completion: partial-mask
    and wline same-cycle cases compared at capture/commit, then finish().
    """
    await env.reset(cycles=2)
    pat_a = _pattern(0x34)
    pat_b = _pattern(0x78)
    pat_c = _pattern(0xBC)
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0010, mask=0xFFFF, data=pat_a, vword_offset=0, wline=0),
    )
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0010, mask=0xFFFF, data=pat_b, vword_offset=1, wline=0),
    )

    # Same-row same-cycle flush + partial-mask write (mask 0x00F0 on lane 0).
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=0x0010, mask=0x00F0, data=pat_c, vword_offset=0, wline=0
        ),
        flush=FlushRequest(valid=1, wvec=0x0010),
        check_id="M-FLUSH-WRITE-SAME-MASK",
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-FLUSH-WRITE-SAME-MASK"))[-1]
    assert env.model.pending_count == 0
    for byte in range(BYTES):
        hit = (0x00F0 >> byte) & 1
        assert commit.comparison.actual["mask"][_idx(4, 0, byte)] == hit
        expected_byte = _byte(pat_c if hit else pat_a, byte)
        assert commit.comparison.actual["data"][_idx(4, 0, byte)] == expected_byte
    for lane in (1, 2, 3):
        _assert_lane_mask(commit.comparison.actual, 4, lane, 0)
    _assert_lane_data(commit.comparison.actual, 4, 1, pat_b)

    # Re-establish nonzero row 4 mask, then same-cycle flush + wline=1 zero payload.
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0010, mask=0xFFFF, data=pat_b, vword_offset=1, wline=0),
    )
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=0x0010, mask=0x0000, data=0, vword_offset=0, wline=1
        ),
        flush=FlushRequest(valid=1, wvec=0x0010),
        check_id="M-FLUSH-WRITE-SAME-WLINE",
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-FLUSH-WRITE-SAME-WLINE"))[-1]
    assert env.model.pending_count == 0
    for lane in range(LANES):
        _assert_lane_mask(commit.comparison.actual, 4, lane, 1)
        for byte in range(BYTES):
            assert commit.comparison.actual["data"][_idx(4, lane, byte)] == 0

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-FLUSH-WRITE-DIFF")
@pytest.mark.asyncio
async def test_flush_write_different_lines(env, ut_check):
    """S-FLUSH-WRITE-DIFF matrix M-FLUSH-WRITE-DIFF.

    Oracle: input-history model applies different-row flush and write
    independently (inferred FC-FLUSH-WRITE-CONCURRENT). Completion: capture
    hold and commit independent effects compared, then finish().
    """
    await env.reset(cycles=2)
    pat_a = _pattern(0x25)
    pat_b = _pattern(0x69)
    pat_c = _pattern(0xAD)
    pat_d = _pattern(0xD1)
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0020, mask=0xFFFF, data=pat_a, vword_offset=0, wline=0),
    )
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0040, mask=0xFFFF, data=pat_b, vword_offset=0, wline=0),
    )
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0040, mask=0xFFFF, data=pat_c, vword_offset=1, wline=0),
    )
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)

    capture = await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=0x0040, mask=0x00F0, data=pat_d, vword_offset=0, wline=0
        ),
        flush=FlushRequest(valid=1, wvec=0x0020),
        check_id="M-FLUSH-WRITE-DIFF",
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-FLUSH-WRITE-DIFF"))[-1]
    assert env.model.pending_count == 0
    for lane in range(LANES):
        _assert_lane_mask(commit.comparison.actual, 5, lane, 0)
    _assert_lane_data(commit.comparison.actual, 5, 0, pat_a)
    for byte in range(BYTES):
        hit = (0x00F0 >> byte) & 1
        expected_byte = _byte(pat_d if hit else pat_b, byte)
        assert commit.comparison.actual["data"][_idx(6, 0, byte)] == expected_byte
        assert commit.comparison.actual["mask"][_idx(6, 0, byte)] == 1
    _assert_lane_data(commit.comparison.actual, 6, 1, pat_c)
    _assert_lane_mask(commit.comparison.actual, 6, 1, 1)

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-FLUSH-INVALID")
@pytest.mark.asyncio
async def test_invalid_flush_no_side_effect(env, ut_check):
    """S-FLUSH-INVALID matrix M-FLUSH-INVALID.

    Oracle: input-history model changes no mask when maskFlushReq.valid=0
    (inferred FC-FLUSH-INVALID). Completion: request beat plus two idle beats
    compared, then finish().
    """
    await env.reset(cycles=2)
    pat_a = _pattern(0x36)
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0001, mask=0xFFFF, data=pat_a, vword_offset=0, wline=0),
    )
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    assert env.model.pending_count == 0

    beat = await env.cycle(
        flush=FlushRequest(valid=0, wvec=0xFFFF), check_id="M-FLUSH-INVALID"
    )
    assert env.model.pending_count == 0
    assert _snapshot_vector(beat.snapshot) == pre_vec
    for _ in range(2):
        idle = (await env.idle(1, check_id="M-FLUSH-INVALID"))[-1]
        assert env.model.pending_count == 0
        assert _snapshot_vector(idle.snapshot) == pre_vec
    _assert_lane_mask(beat.comparison.actual, 0, 0, 1)

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-IDLE-STABLE")
@pytest.mark.asyncio
async def test_idle_outputs_stable(env, ut_check):
    """S-IDLE-STABLE matrix M-IDLE-STABLE.

    Oracle: previous real output snapshot as hold reference plus input-history
    model hold (inferred FC-IDLE-STABLE). Completion: multiple consecutive idle
    cycles compared and held, then finish().
    """
    await env.reset(cycles=2)
    pat_a = _pattern(0x14)
    pat_b = _pattern(0x58)
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0003, mask=0xFFFF, data=pat_a, vword_offset=0, wline=0),
    )
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0003, mask=0xFFFF, data=pat_b, vword_offset=1, wline=0),
    )
    await env.cycle(flush=FlushRequest(valid=1, wvec=0x0001))
    await env.idle(1)
    assert env.model.pending_count == 0

    previous_vec = _snapshot_vector(env.last_cycle.snapshot)
    for _ in range(4):
        idle = (await env.idle(1, check_id="M-IDLE-STABLE"))[-1]
        assert env.model.pending_count == 0
        current_vec = _snapshot_vector(idle.snapshot)
        assert current_vec == previous_vec
        previous_vec = current_vec

    completion = await env.finish(observe_cycles=1, check_id="M-IDLE-STABLE")
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-DATA-UNINIT")
@pytest.mark.asyncio
async def test_data_uninit_known_ledger(env, ut_check):
    """S-DATA-UNINIT matrix M-UNINIT-KNOWN, M-UNINIT-UNWRITTEN.

    Oracle: input-history known ledger compares data only for written bytes and
    mask for all 1024 bits (inferred FC-DATA-UNINIT). Completion: written bytes
    and all mask bits compared, unwritten data excluded, then finish().
    """
    await env.reset(cycles=2)
    capture, commit = await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0001, mask=0x0001, data=0xA5, vword_offset=0, wline=0),
        capture_id="M-UNINIT-KNOWN",
        commit_id="M-UNINIT-KNOWN",
    )
    capture, commit = await _write_cycle(
        env,
        WriteRequest(
            valid=1,
            wvec=0x0001,
            mask=0x0100,
            data=0x5A << (8 * 8),
            vword_offset=0,
            wline=0,
        ),
        capture_id="M-UNINIT-KNOWN",
        commit_id="M-UNINIT-KNOWN",
    )
    ut_check(
        "M-UNINIT-UNWRITTEN",
        expected=commit.comparison.expected,
        actual=commit.comparison.actual,
    )
    assert env.model.pending_count == 0
    assert commit.comparison.actual["data"][_idx(0, 0, 0)] == 0xA5
    assert commit.comparison.actual["data"][_idx(0, 0, 8)] == 0x5A
    assert commit.comparison.actual["mask"][_idx(0, 0, 0)] == 1
    assert commit.comparison.actual["mask"][_idx(0, 0, 8)] == 1
    written = {(0, 0, 0), (0, 0, 8)}
    for line in range(ROWS):
        for lane in range(LANES):
            for byte in range(BYTES):
                if (line, lane, byte) in written:
                    continue
                idx = _idx(line, lane, byte)
                assert commit.comparison.expected["data"][idx] is None
                assert commit.comparison.actual["data"][idx] is None
                assert commit.comparison.actual["mask"][idx] == 0

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-WLINE-ZERO")
@pytest.mark.asyncio
async def test_wline_zero_broadcast(env, ut_check):
    """S-WLINE-ZERO matrix M-WLINE-ZERO, M-WLINE-IGNORE-MASK, M-WLINE-OTHER-ROWS.

    Oracle: input-history model broadcasts zero payload to all 4 lanes of the
    target row, sets all 64 mask bits, ignores the original mask and leaves
    other rows unchanged (inferred FC-WLINE-BROADCAST, parent zero-payload domain).
    Completion: capture hold and commit broadcast compared for mask=0 and partial
    mask, other rows checked, then finish().
    """
    await env.reset(cycles=2)
    pat_a = _pattern(0x19)
    pat_b = _pattern(0x5D)
    # Prior nonzero target-row state and other-row baseline.
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0001, mask=0xFFFF, data=pat_a, vword_offset=0, wline=0),
    )
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0004, mask=0xFFFF, data=pat_b, vword_offset=0, wline=0),
    )
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)

    # mask=0x0000 is ignored: whole target row zeroed and all 64 mask bits set.
    capture = await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=0x0001, mask=0x0000, data=0, vword_offset=0, wline=1
        ),
        check_id="M-WLINE-ZERO",
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-WLINE-ZERO"))[-1]
    ut_check(
        "M-WLINE-IGNORE-MASK",
        expected=commit.comparison.expected,
        actual=commit.comparison.actual,
    )
    ut_check(
        "M-WLINE-OTHER-ROWS",
        expected=commit.comparison.expected,
        actual=commit.comparison.actual,
    )
    assert env.model.pending_count == 0
    for lane in range(LANES):
        _assert_lane_mask(commit.comparison.actual, 0, lane, 1)
        for byte in range(BYTES):
            assert commit.comparison.actual["data"][_idx(0, lane, byte)] == 0
    _assert_lane_mask(commit.comparison.actual, 2, 0, 1)
    _assert_lane_data(commit.comparison.actual, 2, 0, pat_b)
    for lane in (1, 2, 3):
        _assert_lane_mask(commit.comparison.actual, 2, lane, 0)

    # Partial mask 0x0001 is also ignored and still broadcasts the whole row.
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=0x0001, mask=0x0001, data=0, vword_offset=0, wline=1
        ),
        check_id="M-WLINE-IGNORE-MASK",
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-WLINE-IGNORE-MASK"))[-1]
    assert env.model.pending_count == 0
    for lane in range(LANES):
        _assert_lane_mask(commit.comparison.actual, 0, lane, 1)
        for byte in range(BYTES):
            assert commit.comparison.actual["data"][_idx(0, lane, byte)] == 0
    _assert_lane_data(commit.comparison.actual, 2, 0, pat_b)
    _assert_lane_mask(commit.comparison.actual, 2, 0, 1)

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-LANE-SELECT")
@pytest.mark.asyncio
async def test_lane_select_sweep(env, ut_check):
    """S-LANE-SELECT matrix M-LANE-EACH.

    Oracle: input-history model selects lane by vwordOffset[1:0] and tracks
    data/mask per lane (inferred FC-LANE-SELECT). Completion: sweep low 2 bits
    0..3 with capture/commit comparisons, other lanes unchanged, then finish().
    """
    await env.reset(cycles=2)
    written: dict[int, int] = {}
    for lane in range(LANES):
        payload = _pattern(0x10 + 0x30 * lane)
        pre_vec = _snapshot_vector(env.last_cycle.snapshot)
        capture = await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=0x0001,
                mask=0xFFFF,
                data=payload,
                vword_offset=lane,
                wline=0,
            ),
            check_id="M-LANE-EACH",
        )
        assert _snapshot_vector(capture.snapshot) == pre_vec
        commit = (await env.idle(1, check_id="M-LANE-EACH"))[-1]
        assert env.model.pending_count == 0
        written[lane] = payload
        for check_lane in range(LANES):
            if check_lane in written:
                _assert_lane_data(commit.comparison.actual, 0, check_lane, written[check_lane])
                _assert_lane_mask(commit.comparison.actual, 0, check_lane, 1)
            else:
                _assert_lane_mask(commit.comparison.actual, 0, check_lane, 0)

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-WVEC-MULTILINE")
@pytest.mark.asyncio
async def test_wvec_multiline(env, ut_check):
    """S-WVEC-MULTILINE matrix M-WVEC-TWO, M-WVEC-MANY.

    Oracle: input-history model applies the same write independently to every
    wvec-selected row (inferred FC-WVEC-MULTILINE). Completion: two-row,
    multi-row and all-16-row bitmaps compared at capture/commit, then finish().
    """
    await env.reset(cycles=2)
    pat_a = _pattern(0x1A)
    pat_b = _pattern(0x4E)
    pat_c = _pattern(0x82)

    # Two-row bitmap 0x0005 selects rows 0 and 2.
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=0x0005, mask=0xFFFF, data=pat_a, vword_offset=0, wline=0
        ),
        check_id="M-WVEC-TWO",
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-WVEC-TWO"))[-1]
    assert env.model.pending_count == 0
    for line in range(ROWS):
        if line in (0, 2):
            _assert_lane_data(commit.comparison.actual, line, 0, pat_a)
            _assert_lane_mask(commit.comparison.actual, line, 0, 1)
        else:
            _assert_lane_mask(commit.comparison.actual, line, 0, 0)

    # Multi-row bitmap 0xAAAA selects odd rows.
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=0xAAAA, mask=0xFFFF, data=pat_b, vword_offset=0, wline=0
        ),
        check_id="M-WVEC-MANY",
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-WVEC-MANY"))[-1]
    assert env.model.pending_count == 0
    for line in range(ROWS):
        if line in (0, 2):
            _assert_lane_data(commit.comparison.actual, line, 0, pat_a)
            _assert_lane_mask(commit.comparison.actual, line, 0, 1)
        elif line % 2 == 1:
            _assert_lane_data(commit.comparison.actual, line, 0, pat_b)
            _assert_lane_mask(commit.comparison.actual, line, 0, 1)
        else:
            _assert_lane_mask(commit.comparison.actual, line, 0, 0)

    # All-16-row bitmap 0xFFFF updates every row.
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=0xFFFF, mask=0xFFFF, data=pat_c, vword_offset=0, wline=0
        ),
        check_id="M-WVEC-MANY",
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    commit = (await env.idle(1, check_id="M-WVEC-MANY"))[-1]
    assert env.model.pending_count == 0
    for line in range(ROWS):
        _assert_lane_data(commit.comparison.actual, line, 0, pat_c)
        _assert_lane_mask(commit.comparison.actual, line, 0, 1)
        for lane in (1, 2, 3):
            _assert_lane_mask(commit.comparison.actual, line, lane, 0)

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-WRITE-ACCUM")
@pytest.mark.asyncio
async def test_write_accum_and_overwrite(env, ut_check):
    """S-WRITE-ACCUM matrix M-ACCUM-MASK, M-ACCUM-OVERWRITE.

    Oracle: input-history model maintains per-byte data/mask/known in beat
    order (inferred FC-WRITE-ACCUM). Completion: every back-to-back commit
    state compared, subset overwrite checked, then finish().
    """
    await env.reset(cycles=2)
    pat_b = _pattern(0x2B)
    pat_c = _pattern(0x6F)
    pat_d = _pattern(0xA3)

    # Beat 1: lane 0 byte 0.
    r = await env.cycle(
        write0=WriteRequest(valid=1, wvec=0x0001, mask=0x0001, data=0x11, vword_offset=0, wline=0),
        check_id="M-ACCUM-MASK",
    )
    assert env.model.pending_count == 1
    assert r.comparison.actual["mask"][_idx(0, 0, 0)] == 0

    # Beat 2: commits beat 1, captures lane 0 byte 1.
    r = await env.cycle(
        write0=WriteRequest(valid=1, wvec=0x0001, mask=0x0002, data=0x2200, vword_offset=0, wline=0),
        check_id="M-ACCUM-MASK",
    )
    assert r.comparison.actual["mask"][_idx(0, 0, 0)] == 1
    assert r.comparison.actual["data"][_idx(0, 0, 0)] == 0x11
    assert r.comparison.actual["mask"][_idx(0, 0, 1)] == 0

    # Beat 3: commits beat 2, captures lane 1 all bytes.
    r = await env.cycle(
        write0=WriteRequest(valid=1, wvec=0x0001, mask=0xFFFF, data=pat_b, vword_offset=1, wline=0),
        check_id="M-ACCUM-MASK",
    )
    assert r.comparison.actual["mask"][_idx(0, 0, 0)] == 1
    assert r.comparison.actual["mask"][_idx(0, 0, 1)] == 1
    assert r.comparison.actual["data"][_idx(0, 0, 1)] == 0x22
    assert r.comparison.actual["mask"][_idx(0, 1, 0)] == 0

    # Beat 4: commits beat 3, captures lane 2 partial mask 0x00F0.
    r = await env.cycle(
        write0=WriteRequest(valid=1, wvec=0x0001, mask=0x00F0, data=pat_c, vword_offset=2, wline=0),
        check_id="M-ACCUM-MASK",
    )
    _assert_lane_data(r.comparison.actual, 0, 1, pat_b)
    _assert_lane_mask(r.comparison.actual, 0, 1, 1)
    assert r.comparison.actual["mask"][_idx(0, 2, 0)] == 0

    # Beat 5: commits beat 4, captures lane 3 partial mask 0x0F00.
    r = await env.cycle(
        write0=WriteRequest(valid=1, wvec=0x0001, mask=0x0F00, data=pat_d, vword_offset=3, wline=0),
        check_id="M-ACCUM-MASK",
    )
    for byte in range(BYTES):
        hit = (0x00F0 >> byte) & 1
        assert r.comparison.actual["mask"][_idx(0, 2, byte)] == hit
        if hit:
            assert r.comparison.actual["data"][_idx(0, 2, byte)] == _byte(pat_c, byte)
    assert r.comparison.actual["mask"][_idx(0, 3, 0)] == 0

    # Beat 6: commits beat 5, captures lane 0 byte 0 rewrite with new payload.
    r = await env.cycle(
        write0=WriteRequest(valid=1, wvec=0x0001, mask=0x0001, data=0x99, vword_offset=0, wline=0),
        check_id="M-ACCUM-MASK",
    )
    for byte in range(BYTES):
        hit = (0x0F00 >> byte) & 1
        assert r.comparison.actual["mask"][_idx(0, 3, byte)] == hit
        if hit:
            assert r.comparison.actual["data"][_idx(0, 3, byte)] == _byte(pat_d, byte)
    # Lane 0 still holds the old byte 0 value before beat 6 commits.
    assert r.comparison.actual["data"][_idx(0, 0, 0)] == 0x11

    # Idle: commits beat 6 (subset overwrite only).
    commit = (await env.idle(1, check_id="M-ACCUM-OVERWRITE"))[-1]
    assert env.model.pending_count == 0
    assert commit.comparison.actual["data"][_idx(0, 0, 0)] == 0x99
    assert commit.comparison.actual["data"][_idx(0, 0, 1)] == 0x22
    assert commit.comparison.actual["mask"][_idx(0, 0, 0)] == 1
    assert commit.comparison.actual["mask"][_idx(0, 0, 1)] == 1
    for byte in range(2, BYTES):
        assert commit.comparison.actual["mask"][_idx(0, 0, byte)] == 0
    _assert_lane_data(commit.comparison.actual, 0, 1, pat_b)
    _assert_lane_mask(commit.comparison.actual, 0, 1, 1)

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-RESET-IDLE")
@pytest.mark.asyncio
async def test_reset_idle_clears_mask_and_allows_new_write(env, ut_check):
    """S-RESET-IDLE matrix M-RESET-MASK-CLEAR, M-RESET-NEW-WRITE.

    Oracle: input-history model clears all mask and in-flight state on reset;
    data has no reset requirement and is not compared; post-reset write follows
    fixed two-edge latency (inferred FC-RESET). Completion: mask all-zero during
    and after reset, new write appears, then finish().
    """
    await env.reset(cycles=2)
    pat_a = _pattern(0x1B)
    pat_b = _pattern(0x5F)
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0003, mask=0xFFFF, data=pat_a, vword_offset=0, wline=0),
    )
    await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0003, mask=0xFFFF, data=pat_b, vword_offset=2, wline=0),
    )
    assert env.last_cycle.comparison.actual["mask"][_idx(0, 0, 0)] == 1
    assert env.last_cycle.comparison.actual["mask"][_idx(1, 2, 0)] == 1

    await env.idle(1)
    await env.reset(cycles=2, check_id="M-RESET-MASK-CLEAR")
    for line in range(ROWS):
        for lane in range(LANES):
            _assert_lane_mask(env.last_cycle.comparison.actual, line, lane, 0)

    capture, commit = await _write_cycle(
        env,
        WriteRequest(valid=1, wvec=0x0002, mask=0x0003, data=0x1234, vword_offset=2, wline=0),
        capture_id="M-RESET-NEW-WRITE",
        commit_id="M-RESET-NEW-WRITE",
    )
    assert env.model.pending_count == 0
    assert commit.comparison.actual["data"][_idx(1, 2, 0)] == 0x34
    assert commit.comparison.actual["data"][_idx(1, 2, 1)] == 0x12
    assert commit.comparison.actual["mask"][_idx(1, 2, 0)] == 1
    assert commit.comparison.actual["mask"][_idx(1, 2, 1)] == 1
    for line in range(ROWS):
        for lane in range(LANES):
            for byte in range(BYTES):
                if (line, lane, byte) in ((1, 2, 0), (1, 2, 1)):
                    continue
                assert commit.comparison.actual["mask"][_idx(line, lane, byte)] == 0

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.scenario("S-TIMING-LATENCY")
@pytest.mark.asyncio
async def test_timing_latency_two_edges(env, ut_check):
    """S-TIMING-LATENCY matrix M-LATENCY-WRITE, M-LATENCY-FLUSH, M-LATENCY-NO-EARLY.

    Oracle: input-history model computes expectations cycle by cycle for fixed
    two-edge latency (inferred FC-TIMING-LATENCY). Completion: capture-edge
    hold and commit-edge update compared for write and flush, back-to-back
    sequence compared with no extra-beat update, then finish().
    """
    await env.reset(cycles=2)
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)

    # Write: capture edge must not update, next rising edge commits exactly.
    capture = await env.cycle(
        write0=WriteRequest(valid=1, wvec=0x0001, mask=0x0001, data=0xA5, vword_offset=0, wline=0),
        check_id="M-LATENCY-WRITE",
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    assert capture.expected.mask[_idx(0, 0, 0)] == 0
    commit = (await env.idle(1, check_id="M-LATENCY-WRITE"))[-1]
    assert commit.comparison.actual["data"][_idx(0, 0, 0)] == 0xA5
    assert commit.comparison.actual["mask"][_idx(0, 0, 0)] == 1
    assert env.model.pending_count == 0

    # Flush: capture edge must not clear, next rising edge clears mask.
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    capture = await env.cycle(
        flush=FlushRequest(valid=1, wvec=0x0001), check_id="M-LATENCY-FLUSH"
    )
    assert _snapshot_vector(capture.snapshot) == pre_vec
    assert capture.expected.mask[_idx(0, 0, 0)] == 1
    commit = (await env.idle(1, check_id="M-LATENCY-FLUSH"))[-1]
    assert commit.comparison.actual["mask"][_idx(0, 0, 0)] == 0
    assert commit.comparison.actual["data"][_idx(0, 0, 0)] == 0xA5
    assert env.model.pending_count == 0

    # Back-to-back requests: each commits on its own next rising edge.
    pre_vec = _snapshot_vector(env.last_cycle.snapshot)
    r = await env.cycle(
        write0=WriteRequest(valid=1, wvec=0x0004, mask=0x0001, data=0x11, vword_offset=0, wline=0),
        check_id="M-LATENCY-NO-EARLY",
    )
    assert _snapshot_vector(r.snapshot) == pre_vec
    assert r.comparison.actual["mask"][_idx(2, 0, 0)] == 0
    r = await env.cycle(
        write0=WriteRequest(valid=1, wvec=0x0004, mask=0x0002, data=0x2200, vword_offset=0, wline=0),
        check_id="M-LATENCY-NO-EARLY",
    )
    assert r.comparison.actual["mask"][_idx(2, 0, 0)] == 1
    assert r.comparison.actual["data"][_idx(2, 0, 0)] == 0x11
    assert r.comparison.actual["mask"][_idx(2, 0, 1)] == 0
    r = (await env.idle(1, check_id="M-LATENCY-NO-EARLY"))[-1]
    assert r.comparison.actual["mask"][_idx(2, 0, 0)] == 1
    assert r.comparison.actual["mask"][_idx(2, 0, 1)] == 1
    assert r.comparison.actual["data"][_idx(2, 0, 0)] == 0x11
    assert r.comparison.actual["data"][_idx(2, 0, 1)] == 0x22
    pre_vec = _snapshot_vector(r.snapshot)
    tail = (await env.idle(1, check_id="M-LATENCY-NO-EARLY"))[-1]
    assert _snapshot_vector(tail.snapshot) == pre_vec
    assert env.model.pending_count == 0

    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0
