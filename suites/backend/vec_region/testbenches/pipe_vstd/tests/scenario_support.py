"""Shared, non-collected helpers for the IssuePipeVstd scenario tests.

The helpers build legal ``issue.request`` transactions and compare observed
execution-level snapshots against the *independent* forwarding identity from
``transactions.IssueRequest.independent_expected`` (never a DUT output).  The
flush predicates are an independent cancellation function from the verification
spec (``P-FLUSH-CANCEL``): a flush at level 1 also matches the same entry, and
every level cancels in-flight entries whose ROB value is younger than the flush
point.  They do not read the DUT to build the expected set.
"""

from suites.backend.vec_region.testbenches.pipe_vstd.transactions import EX0_FIELDS, FlushRequest, IssueRequest


def legal_request(uid: int, **overrides) -> IssueRequest:
    """Build a distinct, fully specified legal transaction for ``uid``."""
    values = dict(
        opcode=(0x120 + uid) & 0xFFF,
        robIdx_value=(0x10 + uid) & 0xFF,
        pdest=(0x15 + uid) & 0xFF,
        psrc=(0x2A + uid) & 0xFF,
        chanelIdx=uid & 0x7,
        uopIdx=uid & 0x7,
        bypassSource_idx=(uid + 3) & 0xF,
        sqIdx_value=(uid + 5) & 0x3F,
    )
    values.update(overrides)
    return IssueRequest.minimal(uid=uid, **values)


def assert_ex0_matches(request: IssueRequest, ex0, raw_data: int) -> None:
    """Compare every execution-level field against the independent identity."""
    expected = request.independent_expected(raw_data).as_dict()
    mismatched = {
        name: (expected[name], int(ex0[name]))
        for name in EX0_FIELDS
        if int(ex0[name]) != expected[name]
    }
    assert not mismatched, f"uid={request.uid} ex0 mismatch {mismatched}"


def snapshot_matches_request(snapshot, request: IssueRequest) -> bool:
    """True when an ``ex0`` snapshot carries this request's identity fields."""
    ex0 = snapshot["ex0_uop"]
    if int(ex0["valid"]) != 1:
        return False
    fields = (
        "ctrl_robIdx_flag",
        "ctrl_robIdx_value",
        "ctrl_robIdx_isFormer",
        "ctrl_uopIdx",
        "ctrl_opcode",
        "ctrl_pdest",
        "ctrl_sqIdx_value",
    )
    return all(int(ex0[name]) == int(getattr(request, name[5:])) for name in fields)


def same_entry(flag: int, value: int, is_former: int):
    """Independent level-1 same-entry matcher over the expected identity."""

    def predicate(_uid: int, expected) -> bool:
        return (
            int(expected.ctrl_robIdx_flag) == flag
            and int(expected.ctrl_robIdx_value) == value
            and int(expected.ctrl_robIdx_isFormer) == is_former
        )

    return predicate


def younger_than(flag: int, value: int):
    """Independent 'younger than the flush point' matcher (same flag epoch)."""

    def predicate(_uid: int, expected) -> bool:
        return (
            int(expected.ctrl_robIdx_flag) == flag
            and int(expected.ctrl_robIdx_value) > value
        )

    return predicate


def flush_request_younger(level: int, flag: int, value: int, is_former: int = 0) -> FlushRequest:
    """Flush request whose independent hit set is the younger in-flight UIDs."""
    return FlushRequest.create(
        level=level,
        robIdx_flag=flag,
        robIdx_value=value,
        robIdx_isFormer=is_former,
    )


def request_cancelled_at_entry(request: IssueRequest, flush: FlushRequest) -> bool:
    """Independent entry-cancel decision for the incoming candidate."""
    if int(flush.level) == 1:
        return same_entry(
            int(flush.robIdx_flag),
            int(flush.robIdx_value),
            int(flush.robIdx_isFormer),
        )(request.uid, request.independent_expected(0))
    return younger_than(
        int(flush.robIdx_flag), int(flush.robIdx_value)
    )(request.uid, request.independent_expected(0))


def bypass_result(raw_data, wb_m1, wb0, wb1, *, gp_ren, fp_ren, vp_ren, delay, index):
    """Independent P-BYPASS operand selection result (128-bit).

    Reconstructed only from the documented rules: any read enable clears the raw
    operand, else the raw operand is kept as the base; ``vpRen`` with delay 0/1/2
    selects ``wbM1``/``wb0``/``wb1`` by ``index[2:0]``; delay 3 adds the raw
    operand back; the terms are OR-combined.  It never reads a DUT output.
    """
    mask = (1 << 128) - 1
    base = 0 if (gp_ren or fp_ren or vp_ren) else (int(raw_data) & mask)
    result = base
    if vp_ren:
        lane = int(index) & 0x7
        if lane == 7:
            lane = 0
        if delay == 0:
            result |= int(wb_m1[lane]) & mask
        elif delay == 1:
            result |= int(wb0[lane]) & mask
        elif delay == 2:
            result |= int(wb1[lane]) & mask
        else:
            result |= int(raw_data) & mask
    return result & mask


def assert_sq_wb_data(snapshot, expected, uid=None):
    """Judge ``sq.wb.data`` only while ``sq.wb.valid=1`` (OBS-SQ-DATA-HOLD)."""
    sq = snapshot["sq_wb"]
    assert int(sq["valid"]) == 1, (
        f"uid={uid}: sq.wb.valid must be 1 to judge data (OBS-SQ-DATA-HOLD)"
    )
    mask = (1 << 128) - 1
    actual = int(sq["data"]) & mask
    wanted = int(expected) & mask
    assert actual == wanted, (
        f"uid={uid}: sq.wb.data mismatch expected={wanted:#034x} actual={actual:#034x}"
    )
