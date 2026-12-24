"""Environment self-checks for LsqEnqCtrl (infrastructure only).

These tests prove the *facilities* (same-edge sampling, field/identity compare,
ledger completion and cancellation duties) work.  They do not exercise or claim
any DUT functional behaviour and carry no DUT functional coverage credit.

For each key path there is a legal control that must pass and a single-error
control that must be recognised at the intended checkpoint:

* legal control: a mixed but legal drive is checked, the registered enqLsq
  request is observed one edge later with per-lane payload identity, and the
  ledger conserves after one drain cycle;
* compare control: exactly one output leaf is corrupted and the checker is
  required to raise its own CheckError naming that field (never a setup error);
* structure control: one leaf removed or widened past its frozen width is
  rejected before any value compare;
* completion control: finish() before the required drain is rejected with the
  undrained-obligation message, then passes after the drain.
"""

import dataclasses

import pytest

import suites.backend.ctrl.testbenches.lsq_enq_ctrl.transactions as tx
from suites.backend.ctrl.testbenches.lsq_enq_ctrl.checker import CheckError, EnvChecker
from suites.backend.ctrl.testbenches.lsq_enq_ctrl.transactions import CycleDrive, DispatchLane, RenameLane


def _mixed_drive():
    """Three valid dispatch lanes (two acceptable) plus LQ/SQ rename traffic."""
    load = 1 << tx.FU_LOAD_BIT
    store = 1 << tx.FU_STORE_BIT
    rename = [RenameLane() for _ in range(8)]
    rename[0] = RenameLane(1, load)
    rename[2] = RenameLane(1, store)
    rename[5] = RenameLane(1, load | store)
    dispatch = [DispatchLane() for _ in range(8)]
    dispatch[0] = DispatchLane(
        valid=1, rob_idx_flag=1, rob_idx_value=0x5A, rob_idx_is_former=1,
        sq_idx_first_flag=0, sq_idx_second_flag=1, sq_idx_value=7,
        lq_idx_flag=1, lq_idx_value=13, iq_accept=1, need_alloc=1)
    dispatch[2] = DispatchLane(
        valid=1, rob_idx_flag=0, rob_idx_value=0x11, rob_idx_is_former=0,
        sq_idx_first_flag=1, sq_idx_second_flag=0, sq_idx_value=3,
        lq_idx_flag=0, lq_idx_value=2, iq_accept=1, need_alloc=3)
    dispatch[3] = DispatchLane(
        valid=1, rob_idx_flag=1, rob_idx_value=0x22, rob_idx_is_former=0,
        sq_idx_first_flag=0, sq_idx_second_flag=0, sq_idx_value=9,
        lq_idx_flag=1, lq_idx_value=1, iq_accept=0, need_alloc=2)
    return CycleDrive(rename=tuple(rename), dispatch=tuple(dispatch))


def _clone_with(snapshot, **changes):
    raw = dict(snapshot.raw)
    raw.update(changes)
    return tx.OutputSnapshot.from_raw(raw)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_checked_legal_drive_passes(lsq_enq_ctrl__env):
    """Legal control: legal mixed drive is sampled and compared end to end."""
    env = lsq_enq_ctrl__env
    baseline = await env.reset()
    assert baseline.can_accept == 1
    assert baseline.to_dispatch.lq.value == 0
    assert baseline.to_dispatch.sq.raw == 0

    first = await env.step(_mixed_drive())
    # registered enqLsq answers the *previous* (idle) drive at this edge
    assert [lane.valid for lane in first.enq] == [0] * tx.LANES

    drain = await env.idle(1)
    observed = drain[0].enq
    assert observed[0].valid == 1
    assert observed[2].valid == 1
    assert observed[3].valid == 0
    assert observed[0].need_alloc == 1
    assert observed[2].need_alloc == 3
    assert observed[3].need_alloc == 2
    # per-lane payload identity (never a neighbour or zero fill)
    assert (observed[0].rob_idx_flag, observed[0].rob_idx_value,
            observed[0].rob_idx_is_former) == (1, 0x5A, 1)
    assert (observed[0].sq_idx_value, observed[0].lq_idx_value) == (7, 13)
    assert (observed[2].rob_idx_flag, observed[2].rob_idx_value,
            observed[2].rob_idx_is_former) == (0, 0x11, 0)
    assert (observed[2].sq_idx_value, observed[2].lq_idx_value) == (3, 2)

    report = env.finish()
    assert report["accepted"] == 2
    assert report["forwarded"] == 2
    assert report["offered"] == 3
    assert report["failed"] == 0
    assert report["checks"] > 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_single_field_error_is_caught_at_its_checkpoint(lsq_enq_ctrl__env):
    """Compare control: one corrupted leaf raises CheckError at that field."""
    env = lsq_enq_ctrl__env
    baseline = await env.reset()
    plain = (await env.idle(1, check=False))[0]
    idle = CycleDrive()

    cases = [
        ("lane 0 enqLsq.req.valid", "io_enqLsq_req_0_valid", 1),
        ("lane 0 rename.startPtr",
         "io_fromRename_respStartPtr_0_lqIdx_value", 1),
        ("toDispatch.headPtr", "io_toDispatch_lqIdx_value", 1),
        ("rename.canAccept", "io_fromRename_canAccept", 0),
        ("dispatch.recoverStall", "io_fromDispatch_recoverStall", 1),
    ]
    for label, leaf, bad in cases:
        checker = EnvChecker()
        checker.arm(baseline)
        corrupted = _clone_with(plain, **{leaf: bad})
        with pytest.raises(CheckError) as caught:
            checker.step(idle, corrupted)
        message = str(caught.value)
        assert label in message, (label, message)
        print("compare control %r -> %s" % (label, message))

    # structure control: a missing leaf and an over-wide leaf are both rejected
    # before any value compare, so the width contract cannot be silently shrunk.
    missing_raw = dict(baseline.raw)
    missing_raw.pop("io_enqLsq_needAlloc_0")
    missing = dataclasses.replace(baseline, raw=missing_raw)
    with pytest.raises(CheckError) as caught:
        EnvChecker().arm(missing)
    assert "output leaves mismatch" in str(caught.value)
    print("structure control missing leaf -> %s" % caught.value)

    over_raw = dict(baseline.raw)
    over_raw["io_enqLsq_needAlloc_0"] = 4  # frozen width is 2
    over = dataclasses.replace(baseline, raw=over_raw)
    with pytest.raises(CheckError) as caught:
        EnvChecker().arm(over)
    assert "does not fit frozen width" in str(caught.value)
    print("structure control over-wide leaf -> %s" % caught.value)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_completion_requires_drain(lsq_enq_ctrl__env):
    """Completion control: an undrained acceptance is an explicit obligation."""
    env = lsq_enq_ctrl__env
    await env.reset()
    await env.step(_mixed_drive())

    with pytest.raises(CheckError) as caught:
        env.finish()
    message = str(caught.value)
    assert "not drained" in message, message
    print("completion control undrained -> %s" % message)

    # The obligation is settled by observing the registered acceptance, not by
    # resetting the DUT, re-driving an input or fabricating a response.
    await env.idle(1)
    report = env.finish()
    assert report["accepted"] == report["forwarded"] == 2
    assert report["offered"] == 3
