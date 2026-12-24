"""Independent behavioural model for the LsqEnqCtrl environment.

Every function here is derived from the delivered design specification
(ut_project/docs/spec/design/LsqEnqCtrl.md) and from the documented external
port behaviour.  It never reads the live DUT and it never uses an observed
output as an input to an expectation.  The model covers only the fields this
unit actually exports:

* one-cycle registered enq acceptance/payload and unconditional needAlloc
  forwarding;
* LQ/SQ tail advance with 120/64 rings, redirectPtr override and redirect
  freeze;
* Rename start/end pointer preview as a prefix sum of same-type allocations;
* two-edge head advance from the registered deq count;
* the recovery stall window (state) and its registered recoverStall output.

Open items stay open: the model is not used to claim SQ-full thresholds
(OPEN-SQFULL-01), reset first-edge register values (OPEN-RESET-01/02), a
complete payload contract (OPEN-PAYLOAD-01) or any DUT functional PASS.
"""

from __future__ import annotations

import suites.backend.ctrl.testbenches.lsq_enq_ctrl.transactions as tx


def advance_lq(ptr: tx.LqPtr, count: int) -> tx.LqPtr:
    """Advance an LQ pointer by count entries modulo the 120-entry ring."""
    if count < 0:
        raise ValueError("LQ advance count must be non-negative")
    total = ptr.state + int(count)
    return tx.LqPtr((total // tx.LQ_RING) & 1, total % tx.LQ_RING)


def advance_sq(ptr: tx.SqPtr, count: int) -> tx.SqPtr:
    """Advance an SQ pointer by count on the 8-bit flag/value encoding."""
    if count < 0:
        raise ValueError("SQ advance count must be non-negative")
    raw = (ptr.raw + int(count)) & 0xFF
    return tx.SqPtr((raw >> 7) & 1, (raw >> 6) & 1, raw & 0x3F)


def load_count(rename) -> int:
    return sum(1 for lane in rename if lane.allocates_load)


def store_count(rename) -> int:
    return sum(1 for lane in rename if lane.allocates_store)


def tail_after(prev_lq: tx.LqPtr, prev_sq: tx.SqPtr,
               drive: tx.CycleDrive) -> tuple:
    """Return the LQ/SQ tail registers after the current drive is clocked.

    redirectPtr wins over allocation and redirect; redirect alone freezes the
    matching tail; otherwise the tail advances by the same-type alloc count.
    The preview at the same edge still shows the pre-override trajectory.
    """
    if drive.lq_redirect_ptr.valid:
        next_lq = tx.LqPtr(
            drive.lq_redirect_ptr.flag, drive.lq_redirect_ptr.value)
    elif drive.redirect:
        next_lq = prev_lq
    else:
        next_lq = advance_lq(prev_lq, load_count(drive.rename))

    if drive.sq_redirect_ptr.valid:
        next_sq = tx.SqPtr(
            drive.sq_redirect_ptr.first_flag,
            drive.sq_redirect_ptr.second_flag,
            drive.sq_redirect_ptr.value,
        )
    elif drive.redirect:
        next_sq = prev_sq
    else:
        next_sq = advance_sq(prev_sq, store_count(drive.rename))
    return next_lq, next_sq


def preview(tail_lq: tx.LqPtr, tail_sq: tx.SqPtr, rename) -> tuple:
    """Return the expected per-lane start/end preview from the tail registers.

    lane i start = tail plus the same-type allocation count of lanes 0..i-1;
    lane i end = start plus this lane's own same-type allocation.  LQ and SQ
    rings advance independently.  The tail argument is the register value
    visible at the sampling edge, before that edge advances it.
    """
    current_lq = tail_lq
    current_sq = tail_sq
    result = []
    for lane in rename:
        start = tx.LanePtrs(lq=current_lq, sq=current_sq)
        if lane.allocates_load:
            current_lq = advance_lq(current_lq, 1)
        if lane.allocates_store:
            current_sq = advance_sq(current_sq, 1)
        end = tx.LanePtrs(lq=current_lq, sq=current_sq)
        result.append(tx.RenamePreviewLane(start=start, end=end))
    return tuple(result)


def redirect_update(drive: tx.CycleDrive) -> int:
    """redirectUpdate = lq.redirectPtr.valid | sq.redirectPtr.valid."""
    return int(bool(drive.lq_redirect_ptr.valid) or bool(drive.sq_redirect_ptr.valid))


def do_enq(lane: tx.DispatchLane, redirect: int, recover_stall_reg: int) -> bool:
    """The spec acceptance predicate for one dispatch lane.

    valid & ~redirect & ~recoverStall_REG & iqAccept & (|needAlloc), where
    recoverStall_REG is the registered output value visible at this edge.
    """
    return bool(
        lane.valid
        and not redirect
        and not recover_stall_reg
        and lane.iq_accept
        and lane.need_alloc
    )


def state_after(prev_state: int, prev_redirect: int,
                lq_recover: int, sq_recover: int) -> int:
    """Recovery-window state after the current edge is clocked.

    RTL 982-985: state=1 keeps the window while either recoverStall is high and
    re-arms on the *registered* (previous-cycle) redirect; state=0 takes that
    registered redirect.  So state_next = prev_redirect |
    (prev_state & (lq_recover | sq_recover)).
    """
    held = int(prev_state) and (bool(lq_recover) or bool(sq_recover))
    return 1 if (int(prev_redirect) or held) else 0


def recover_stall_after(prev_state: int, drive: tx.CycleDrive) -> int:
    """The registered dispatch.recoverStall output after this edge.

    RTL 1182: recoverStall_REG <= state | redirectUpdate.  state is the
    pre-edge register, redirectUpdate is combinational from the current drive.
    """
    return 1 if (int(prev_state) or redirect_update(drive)) else 0


def head_after(prev_lq: tx.LqPtr, prev_sq: tx.SqPtr,
               deq_lq_reg: int, deq_sq_reg: int) -> tx.LanePtrs:
    """Head registers after clocking: they consume the registered deq counts.

    lqDeq/sqDeq are themselves registered one edge before they move the head,
    so the deq input reaches the head after two edges (RTL 732-761).
    """
    return tx.LanePtrs(
        lq=advance_lq(prev_lq, deq_lq_reg),
        sq=advance_sq(prev_sq, deq_sq_reg),
    )
