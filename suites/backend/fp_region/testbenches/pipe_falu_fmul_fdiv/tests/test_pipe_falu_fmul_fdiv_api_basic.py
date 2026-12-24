"""Basic transaction-API functional tests against the real native DUT.

These are the stage-12 ``@pytest.mark.api`` scenarios.  Every test drives the
DUT only through the environment's transaction API (``request`` / ``idle`` /
``finish`` plus the declared flush / ldCancel input helpers) and compares
against an independent input history or a confirmed boolean contract:

* entry acceptance and is0->is1->ex0 progress (S-ENTRY-SINGLE, S-PIPE-ADVANCE);
* response success/failure/exclusivity and the constant-zero is0/is1 success
  bits (S-RESP-SUCCESS0, S-RESP-EXCL);
* source cancel on the is1 stage with the confirmed lane mapping
  (S-CANCEL-LD-MATCH);
* FDIV busy replay and FALU/FMUL isolation (S-FDIV-BUSY-WAIT);
* entry flush rejection (S-ENTRY-FLUSH-SAME).

Confirmed scope and residuals (from docs/spec/verification):

* ``fuType[14]`` selects the FDIV path; ``fuType[14]=0`` is the non-FDIV path.
  The finer FALU/FMUL ``fuType``/``opcode`` sub-encoding is inferred
  (OPEN-ENV-01), so no writeback identity/order obligation is charged for those
  paths and no specific writeback is demanded.
* FDIV exact completion latency is not fixed (OPEN-FDIV-LAT-01).  Completion is
  only checked as a *conditional* identity match: if a matching ``wb.robOut``
  event is observed in the bounded window, it must carry the launched identity.
  Absence of a completion in the window is a documented gap, not a failure here.

No numeric FP data/fflags oracle is used (OPEN-FP-DATA-01).
"""

import pytest

from suites.backend.fp_region.testbenches.pipe_falu_fmul_fdiv.env import build_request

pytestmark = pytest.mark.api

EX0_IDENTITY_FIELDS = (
    ("ex0_observe.ctrl.robIdx_flag", "robIdx_flag"),
    ("ex0_observe.ctrl.robIdx_value", "robIdx_value"),
    ("ex0_observe.ctrl.robIdx_isFormer", "robIdx_isFormer"),
    ("ex0_observe.ctrl.uopIdx", "uopIdx"),
)


def _ex0_events(snapshots):
    """Yield ``(index, snapshot)`` for every cycle with a valid ex0 mirror."""

    for index, snapshot in enumerate(snapshots):
        if snapshot.get("ex0_observe.valid"):
            yield index, snapshot


def _assert_identity_matches(snapshot, request):
    for flat_key, field_name in EX0_IDENTITY_FIELDS:
        want = int(getattr(request, field_name))
        got = int(snapshot.get(flat_key, 0))
        assert got == want, f"ex0 identity {field_name}: expected={want} observed={got}"


def _wb_events(snapshots):
    """Yield ``(index, snapshot)`` for every cycle with a valid ROB writeback."""

    for index, snapshot in enumerate(snapshots):
        if snapshot.get("wb.rob.valid"):
            yield index, snapshot


def _assert_no_stage_collision(snapshots):
    for snapshot in snapshots:
        for stage in ("is0", "is1", "ex0", "ex1"):
            fail = int(snapshot.get(f"response.{stage}.fail", 0))
            success = int(snapshot.get(f"response.{stage}.success", 0))
            cancel = any(
                int(snapshot.get(f"response.{stage}.srcCancel_{lane}", 0))
                for lane in range(3)
            )
            assert not (fail and success), f"{stage}: fail and success both asserted"
            assert not (success and cancel), f"{stage}: success with srcCancel"


@pytest.mark.scenario("S-ENTRY-SINGLE")
async def test_single_entry_accepted_then_ex0_identity_once(pipe_falu_fmul_fdiv__env):
    """One valid uop is accepted once and appears exactly once at ex0."""

    env = pipe_falu_fmul_fdiv__env
    request = build_request(
        robIdx_value=0x21, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=3
    )
    tx = await env.request(request)
    assert env.accept(tx) is True

    snapshots = [env.last_snapshot]
    snapshots += await env.idle(8)
    _assert_no_stage_collision(snapshots)
    # is0 success is a constant 0 and a clean entry must not raise is0 fail.
    for snapshot in snapshots:
        assert snapshot.get("response.is0.success", 0) == 0
        assert snapshot.get("response.is0.fail", 0) == 0

    events = list(_ex0_events(snapshots))
    assert len(events) == 1, f"expected one ex0 mirror, saw {len(events)}"
    _, ex0 = events[0]
    _assert_identity_matches(ex0, request)
    assert ex0["ex0_observe.ctrl.fuType"] == 1
    assert ex0["ex0_observe.ctrl.opcode"] == 1
    assert ex0["response.ex0.success"] == 1
    assert ex0["response.ex0.fail"] == 0
    assert all(
        int(ex0.get(f"response.ex0.srcCancel_{lane}", 0)) == 0 for lane in range(3)
    )

    env.finish(require_complete=True)


@pytest.mark.scenario("S-ENTRY-CONT")
async def test_consecutive_entries_reach_ex0_in_issue_order(pipe_falu_fmul_fdiv__env):
    """Two back-to-back uops each reach ex0 once, in emission order."""

    env = pipe_falu_fmul_fdiv__env
    first = build_request(
        robIdx_value=0x31, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=1
    )
    second = build_request(
        robIdx_value=0x32, uopIdx=1, fuType=1, opcode=1, fpWen=1, pdest=2
    )
    await env.request(first)
    snapshots = [env.last_snapshot]
    await env.request(second)
    snapshots.append(env.last_snapshot)
    snapshots += await env.idle(10)
    _assert_no_stage_collision(snapshots)

    events = list(_ex0_events(snapshots))
    assert len(events) == 2, f"expected two ex0 mirrors, saw {len(events)}"
    _assert_identity_matches(events[0][1], first)
    _assert_identity_matches(events[1][1], second)
    assert [int(events[0][1].get("ex0_observe.ctrl.robIdx_value", 0)),
            int(events[1][1].get("ex0_observe.ctrl.robIdx_value", 0))] == [0x31, 0x32]
    assert events[0][1]["response.ex0.success"] == 1
    assert events[1][1]["response.ex0.success"] == 1

    env.finish(require_complete=True)


@pytest.mark.scenario("S-RESP-SUCCESS0")
async def test_clean_transaction_success_bits_and_ex0_success(pipe_falu_fmul_fdiv__env):
    """is0/is1 success is always 0 and a clean ex0 completion asserts success."""

    env = pipe_falu_fmul_fdiv__env
    request = build_request(
        robIdx_value=0x35, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=4
    )
    await env.request(request)
    snapshots = [env.last_snapshot]
    snapshots += await env.idle(8)
    _assert_no_stage_collision(snapshots)

    for snapshot in snapshots:
        assert snapshot.get("response.is0.success", 0) == 0
        assert snapshot.get("response.is1.success", 0) == 0

    events = list(_ex0_events(snapshots))
    assert len(events) == 1
    _, ex0 = events[0]
    assert ex0["response.ex0.fail"] == 0
    assert ex0["response.ex0.success"] == 1
    assert all(
        int(ex0.get(f"response.ex0.srcCancel_{lane}", 0)) == 0 for lane in range(3)
    )

    env.finish(require_complete=True)


@pytest.mark.scenario("S-RESP-EXCL")
async def test_is0_rd_fail_asserts_is0_fail_without_success(pipe_falu_fmul_fdiv__env):
    """A driven ``in_is0RdFail`` raises is0 fail and never is0 success."""

    env = pipe_falu_fmul_fdiv__env
    request = build_request(
        robIdx_value=0x37, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=5
    )
    env.drive_is0_rd_fail(1)
    try:
        await env.request(request)
        snapshots = [env.last_snapshot]
        # Hold the fail level across the is0 contract window, then release it.
        snapshots += await env.idle(2)
    finally:
        env.drive_is0_rd_fail(0)
    snapshots += await env.idle(6)

    _assert_no_stage_collision(snapshots)
    is0_fail_cycles = [
        snapshot for snapshot in snapshots if snapshot.get("response.is0.fail")
    ]
    assert is0_fail_cycles, "is0 fail was not asserted for in_is0RdFail"
    for snapshot in is0_fail_cycles:
        assert snapshot["response.is0.success"] == 0
        assert all(
            int(snapshot.get(f"response.is0.srcCancel_{lane}", 0)) == 0
            for lane in range(3)
        )
    # A failing is0 attempt is terminated before ex0 and must not write back.
    assert not any(
        int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0x37
        for snapshot in _ex0_only(snapshots)
    ), "failed is0 attempt unexpectedly advanced to ex0"
    assert not any(
        int(snapshot.get("wb.rob.robIdx_value", 0)) == 0x37
        for _, snapshot in _wb_events(snapshots)
    )

    env.finish(require_complete=True)


@pytest.mark.scenario("S-CANCEL-LD-MATCH")
async def test_source_cancel_is1_lane0_terminates_without_writeback(pipe_falu_fmul_fdiv__env):
    """ldCancel on a load-source lane cancels the is1 transaction, no writeback."""

    env = pipe_falu_fmul_fdiv__env
    request = build_request(
        robIdx_value=0x60,
        uopIdx=0,
        fuType=1,
        opcode=1,
        fpWen=1,
        pdest=8,
        bypassSource=(4, 0, 0),
        bypassDelay=(1, 0, 0),
    )
    await env.request(request)
    snapshots = [env.last_snapshot]

    env.drive_ld_cancel(0, "ld2Cancel", 1)
    try:
        snapshots += await env.idle(4)
    finally:
        env.clear_ld_cancel(0)
    snapshots += await env.idle(6)
    _assert_no_stage_collision(snapshots)

    cancel_cycles = [
        snapshot
        for snapshot in snapshots
        if snapshot.get("response.is1.fail")
        or any(snapshot.get(f"response.is1.srcCancel_{lane}") for lane in range(3))
    ]
    assert len(cancel_cycles) == 1, (
        f"expected one is1 cancel assertion, saw {len(cancel_cycles)}"
    )
    cancel = cancel_cycles[0]
    assert cancel["response.is1.srcCancel_0"] == 1
    assert cancel.get("response.is1.srcCancel_1", 0) == 0
    assert cancel.get("response.is1.srcCancel_2", 0) == 0
    assert cancel["response.is1.fail"] == 1
    assert cancel["response.is1.success"] == 0

    # A cancelled uop must not appear at ex0 nor write back with its identity.
    assert not any(
        int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0x60
        for snapshot in _ex0_only(snapshots)
    )
    assert not any(
        int(snapshot.get("wb.rob.robIdx_value", 0)) == 0x60 for _, snapshot in _wb_events(snapshots)
    )

    env.finish(require_complete=True)


def _ex0_only(snapshots):
    return [snapshot for _, snapshot in _ex0_events(snapshots)]


@pytest.mark.scenario("S-FDIV-BUSY-WAIT")
async def test_second_fdiv_while_busy_fails_and_is_isolated(pipe_falu_fmul_fdiv__env):
    """Two back-to-back FDIVs: the second sees busy fail; FALU stays clean.

    The first FDIV is a confirmed ``fuType[14]=1`` launch.  Its exact completion
    latency is OPEN-FDIV-LAT-01: a matching writeback, if observed, must carry
    the launch identity, but no writeback is required in this window.
    """

    env = pipe_falu_fmul_fdiv__env
    fdiv_a = build_request(
        robIdx_value=0x40, uopIdx=0, fuType=1 << 14, opcode=1, fpWen=1, pdest=4
    )
    fdiv_b = build_request(
        robIdx_value=0x41, uopIdx=0, fuType=1 << 14, opcode=1, fpWen=1, pdest=5
    )
    falu = build_request(
        robIdx_value=0x42, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=6
    )

    await env.request(fdiv_a)
    snapshots = [env.last_snapshot]
    await env.request(fdiv_b)
    snapshots.append(env.last_snapshot)
    await env.request(falu)
    snapshots.append(env.last_snapshot)
    snapshots += await env.idle(40)
    _assert_no_stage_collision(snapshots)

    ex0_by_rob = {
        int(snapshot["ex0_observe.ctrl.robIdx_value"]): snapshot
        for _, snapshot in _ex0_events(snapshots)
    }
    assert set(ex0_by_rob) == {0x40, 0x41, 0x42}, (
        f"expected ex0 for the three emitted uops, saw {sorted(ex0_by_rob)}"
    )

    assert ex0_by_rob[0x40]["response.ex0.success"] == 1
    assert ex0_by_rob[0x40]["response.ex0.fail"] == 0
    # Second FDIV launched into a busy divider: fail, success masked.
    assert ex0_by_rob[0x41]["response.ex0.fail"] == 1
    assert ex0_by_rob[0x41]["response.ex0.success"] == 0
    # The non-FDIV path is isolated from the FDIV busy signal.
    assert ex0_by_rob[0x42]["response.ex0.fail"] == 0
    assert ex0_by_rob[0x42]["response.ex0.success"] == 1

    # No writeback may be attributed to the busy-rejected second FDIV.
    assert not any(
        int(snapshot.get("wb.rob.robIdx_value", 0)) == 0x41
        for _, snapshot in _wb_events(snapshots)
    )
    # Conditional completion identity for the accepted launch (not required).
    for _, wb in _wb_events(snapshots):
        if int(wb.get("wb.rob.robIdx_value", 0)) == 0x40:
            assert wb["wb.fp.wen"] == 1
            assert wb["wb.fp.pdest"] == 4

    env.finish(require_complete=True)


@pytest.mark.scenario("S-ENTRY-FLUSH-SAME")
async def test_entry_flush_same_robidx_rejects_victim_and_keeps_control(pipe_falu_fmul_fdiv__env):
    """A confirmed level=1 same-robIdx flush drops the entry uop; control passes."""

    env = pipe_falu_fmul_fdiv__env
    victim = build_request(
        robIdx_value=0x50, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=6
    )
    control = build_request(
        robIdx_value=0x51, uopIdx=0, fuType=1, opcode=1, fpWen=1, pdest=7
    )

    env.drive_flush(level=1, robIdx_flag=0, robIdx_value=0x50)
    try:
        victim_tx = await env.request(victim)
        entry = env.last_snapshot
    finally:
        env.clear_flush()

    assert env.accept(victim_tx) is False
    assert env.checker.rejected == 1
    assert entry["flush.valid"] == 1
    assert entry["flush.bits.level"] == 1

    snapshots = [entry]
    snapshots += await env.idle(8)
    assert not any(
        int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0x50
        for snapshot in _ex0_only(snapshots)
    ), "flush-hit victim unexpectedly reached ex0"

    # Different robIdx control is not covered by the flush and must survive.
    control_tx = await env.request(control)
    assert env.accept(control_tx) is True
    snapshots.append(env.last_snapshot)
    snapshots += await env.idle(8)
    _assert_no_stage_collision(snapshots)

    events = list(_ex0_events(snapshots))
    control_events = [
        snapshot
        for _, snapshot in events
        if int(snapshot.get("ex0_observe.ctrl.robIdx_value", 0)) == 0x51
    ]
    assert len(control_events) == 1
    _assert_identity_matches(control_events[0], control)
    assert control_events[0]["response.ex0.success"] == 1

    env.finish(require_complete=True)
