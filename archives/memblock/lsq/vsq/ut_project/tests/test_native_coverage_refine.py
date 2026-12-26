"""Targeted native coverage refinement scenarios for VirtualStoreQueue.

These tests add legal transaction histories whose only purpose is to exercise
reachable datapath, lane-alignment, cancellation, retirement-flow and public
identity paths that were still zero in the signed native coverage report.
Every expected output still comes from the independent input-history ledger in
lifecycle.py (or fixed input-derived pointers); no DUT internal register is
read as an oracle and all judgments remain inferred/open under derive mode.
"""

import pytest

from lifecycle import LifecycleLedger
from transactions import (
    DispatchLane,
    DispatchRequest,
    PhysicalPtr,
    RedirectRequest,
    RobIdx,
)


def _lane(
    *,
    valid: int = 1,
    need_alloc: int = 1,
    rob_value: int = 0,
    rob_flag: int = 0,
    rob_is_former: int = 0,
    num_ls_elem: int = 1,
    end: int = 0,
) -> DispatchLane:
    return DispatchLane(
        valid=valid,
        need_alloc=need_alloc,
        rob_idx=RobIdx(rob_flag, rob_value, rob_is_former),
        num_ls_elem=num_ls_elem,
        req_end_ptr=PhysicalPtr.from_int(end),
    )


def _request(active_lanes: dict) -> DispatchRequest:
    lanes = [DispatchLane.idle() for _ in range(8)]
    for lane_index, lane in active_lanes.items():
        if not 0 <= lane_index <= 7:
            raise ValueError(f"lane index out of range: {lane_index}")
        lanes[lane_index] = lane
    return DispatchRequest.from_lanes(lanes)


class _Harness:
    """Drive the environment and compare snapshots with the independent ledger."""

    def __init__(self, env) -> None:
        self.env = env
        self.ledger = LifecycleLedger()

    def _check(self, checkpoint, exp_outputs, names, snapshot) -> None:
        filtered = {}
        for name in names:
            if name == "redirect_ptr" and not exp_outputs["redirect_ptr_valid"]:
                continue
            if name in ("precommit_ptr", "head_rob_idx") and not exp_outputs[
                "precommit_ptr_valid"
            ]:
                continue
            filtered[name] = exp_outputs[name]
        if not filtered:
            return
        self.env.check_outputs(checkpoint, filtered, snapshot)

    async def reset(self):
        snapshot = await self.env.reset()
        self.ledger.reset()
        self._check(
            "C-RESET-ASYNC",
            self.ledger.outputs().output_fields(),
            ("empty", "sq_recover_stall", "redirect_ptr_valid", "enq_ptr"),
            snapshot,
        )
        snapshot = await self.env.set_rob_head(RobIdx(0, 0, 0))
        exp = self.ledger.tick(rob_head=RobIdx(0, 0, 0))
        self.ledger.tick()
        self._check(
            "C-RESET-ASYNC",
            exp.output_fields(),
            (
                "empty",
                "sq_recover_stall",
                "redirect_ptr_valid",
                "enq_ptr",
                "precommit_ptr_valid",
                "retired_ptr",
            ),
            snapshot,
        )
        return snapshot

    async def dispatch(
        self,
        request,
        *,
        checkpoint="C-ADMIT-ORDER",
        fields=("empty", "enq_ptr", "sq_recover_stall", "redirect_ptr_valid"),
    ):
        outcome = await self.env.dispatch_with_outcome(request)
        exp = self.ledger.tick(dispatch=request)
        self.ledger.tick()
        self._check(checkpoint, exp.output_fields(), fields, outcome.response)
        return outcome

    async def set_rob_head(self, rob_idx, fields, checkpoint):
        snapshot = await self.env.set_rob_head(rob_idx)
        exp = self.ledger.tick(rob_head=rob_idx)
        self.ledger.tick()
        self._check(checkpoint, exp.output_fields(), fields, snapshot)
        return snapshot

    async def set_deq_ptr(self, ptr, fields, checkpoint):
        snapshot = await self.env.set_deq_ptr(ptr)
        exp = self.ledger.tick(deq_ptr=ptr)
        self.ledger.tick()
        self._check(checkpoint, exp.output_fields(), fields, snapshot)
        return snapshot

    async def redirect(self, request, fields, checkpoint):
        snapshot = await self.env.redirect(request)
        exp = self.ledger.tick(redirect=request)
        self.ledger.tick()
        self._check(checkpoint, exp.output_fields(), fields, snapshot)
        return snapshot

    async def advance(self, fields, checkpoint):
        snapshot = (await self.env.advance(1))[0]
        exp = self.ledger.outputs()
        self._check(checkpoint, exp.output_fields(), fields, snapshot)
        self.ledger.tick()
        return snapshot


async def _dense_fill(
    h: _Harness,
    *,
    offset: int,
    flag: int,
    is_former: int,
    num_ls_elem: int,
    end_add: int = 0,
) -> None:
    """Fill all 128 virtual slots with monotonic unique identities/end pointers."""

    for batch in range(16):
        lanes = {}
        for lane_index in range(8):
            slot = batch * 8 + lane_index
            value = (offset + slot) & 0xFF
            lanes[lane_index] = _lane(
                rob_value=value,
                rob_flag=flag,
                rob_is_former=is_former,
                num_ls_elem=num_ls_elem,
                end=(value + end_add) & 0xFF,
            )
        await h.dispatch(_request(lanes))


async def test_native_toggle_datapath_patterns(env):
    """Complementary full-queue writes toggle every data/snapshot register bit."""

    h = _Harness(env)
    offsets = (0, 1, 2, 4, 8, 16, 32, 64, 128)
    num_values = (0, 15, 16, 0, 15, 16, 0, 15, 16)
    flags = (0, 0, 0, 0, 1, 1, 1, 1, 0)
    formers = (0, 0, 0, 0, 1, 1, 1, 1, 0)
    for offset, num, flag, former in zip(offsets, num_values, flags, formers):
        await h.reset()
        await _dense_fill(
            h,
            offset=offset,
            flag=flag,
            is_former=former,
            num_ls_elem=num,
        )

    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


async def test_native_toggle_enq_lane_slot_sweep(env):
    """Rotate lane-to-slot assignment over 8 full-queue phases (all 1024 pairs)."""

    h = _Harness(env)
    for phase in range(8):
        await h.reset()
        slot = 0
        while slot < 128:
            chunk = []
            last_lane = -1
            while slot < 128:
                wanted = (slot + phase) % 8
                if wanted <= last_lane or len(chunk) == 8:
                    break
                chunk.append((wanted, slot))
                last_lane = wanted
                slot += 1
            lanes = {
                lane_index: _lane(
                    rob_value=slot_index & 0xFF,
                    num_ls_elem=1,
                    end=(slot_index + 1) & 0xFF,
                )
                for lane_index, slot_index in chunk
            }
            outcome = await h.dispatch(_request(lanes))
            assert len(outcome.accepted_lanes) == len(chunk)

    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


async def test_native_toggle_full_queue_redirect_cancel(env):
    """Redirects cancel 16 suffix slots and all 128 slots (cancelCount bits)."""

    h = _Harness(env)
    # Sub-scenario A: cancel exactly 16 suffix entries (cancelCount bit 4).
    await h.reset()
    for batch in range(2):
        lanes = {}
        for lane_index in range(8):
            slot = batch * 8 + lane_index
            lanes[lane_index] = _lane(
                rob_value=0x10 + slot,
                num_ls_elem=1,
                end=0x10 + slot,
            )
        await h.dispatch(_request(lanes))
    await h.dispatch(
        _request(
            {
                lane_index: _lane(
                    rob_value=0x20 + lane_index,
                    num_ls_elem=1,
                    end=0x20 + lane_index,
                )
                for lane_index in range(4)
            }
        )
    )
    await h.redirect(
        RedirectRequest(valid=1, level=0, rob_idx=RobIdx(0, 0x13, 0)),
        ("sq_recover_stall", "redirect_ptr_valid", "enq_ptr", "empty"),
        "C-REDIRECT-CAPTURE",
    )
    saw_valid = False
    for _ in range(10):
        snap = await h.advance(
            (
                "sq_recover_stall",
                "redirect_ptr_valid",
                "redirect_ptr",
                "enq_ptr",
                "empty",
                "retired_ptr",
            ),
            "C-REDIRECT-RECOVER",
        )
        if snap.redirect_ptr_valid == 1:
            saw_valid = True
        if saw_valid and snap.sq_recover_stall == 0:
            break
    assert saw_valid

    # Sub-scenario B: redirect from the next ROB flag cancels all 128 slots
    # (cancelCount bit 7 and every needCancel/needCancelReg slot).
    await h.reset()
    # end_add=1 keeps every end pointer strictly past the idle deqPtr=0 so no
    # slot is released before the all-slot redirect.
    await _dense_fill(
        h, offset=0, flag=0, is_former=0, num_ls_elem=1, end_add=1
    )
    await h.redirect(
        RedirectRequest(valid=1, level=0, rob_idx=RobIdx(1, 0xFF, 0)),
        ("sq_recover_stall", "redirect_ptr_valid", "enq_ptr", "empty"),
        "C-REDIRECT-CAPTURE",
    )
    saw_valid = False
    for _ in range(12):
        snap = await h.advance(
            (
                "sq_recover_stall",
                "redirect_ptr_valid",
                "redirect_ptr",
                "enq_ptr",
                "empty",
                "retired_ptr",
            ),
            "C-REDIRECT-RECOVER",
        )
        if snap.redirect_ptr_valid == 1:
            saw_valid = True
        if saw_valid and snap.sq_recover_stall == 0:
            break
    assert saw_valid

    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


async def test_native_toggle_retire_flow_sums(env):
    """Retire 8-slot batches with varied numLsElem to toggle flow-sum bits."""

    h = _Harness(env)
    await h.reset()

    async def retire_until_empty(expected_retired: int) -> None:
        for _ in range(12):
            snap = await h.advance(
                (
                    "retired_ptr",
                    "empty",
                    "sq_recover_stall",
                    "redirect_ptr_valid",
                ),
                "C-RETIRE-ADVANCE",
            )
            if snap.empty == 1:
                break
        assert snap.empty == 1
        assert snap.retired_ptr.as_int() == expected_retired

    # Batch A: zero-flow entries clear retireReqNumVec/Reg bit history.
    await h.dispatch(
        _request(
            {
                lane_index: _lane(
                    rob_value=0x10 + lane_index,
                    num_ls_elem=0,
                    end=0x10 + lane_index,
                )
                for lane_index in range(8)
            }
        )
    )
    await h.set_rob_head(
        RobIdx(0, 0x18, 0), ("retired_ptr", "empty"), "C-RETIRE-PREFIX"
    )
    await retire_until_empty(0)

    # Batch B: slot-relative flow values set r_1[2], r_2[4], r_3[2],
    # r_4[3], r_7[3] and total 72 (retireReqNumReg bit 6).
    values_b = (16, 4, 16, 4, 8, 8, 8, 8)
    await h.dispatch(
        _request(
            {
                lane_index: _lane(
                    rob_value=0x18 + lane_index,
                    num_ls_elem=values_b[lane_index],
                    end=0x20 + lane_index,
                )
                for lane_index in range(8)
            }
        )
    )
    await h.set_rob_head(
        RobIdx(0, 0x20, 0), ("retired_ptr", "empty"), "C-RETIRE-PREFIX"
    )
    await retire_until_empty(72)

    # Batch C: eight 16-flow uops sum to 128 (retireReqNumReg bit 7).
    await h.dispatch(
        _request(
            {
                lane_index: _lane(
                    rob_value=0x20 + lane_index,
                    num_ls_elem=16,
                    end=0x30 + lane_index,
                )
                for lane_index in range(8)
            }
        )
    )
    await h.set_rob_head(
        RobIdx(0, 0x28, 0), ("retired_ptr", "empty"), "C-RETIRE-PREFIX"
    )
    await retire_until_empty(200)

    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


async def test_native_toggle_precommit_headflag_and_deq_bits(env):
    """Precommit flag=0 then flag=1 head identity and deqPtr bit toggles."""

    h = _Harness(env)
    await h.reset()
    # PSQ deqPtr level bits 1 and 4 toggle through legal pointer progressions
    # while no entry is allocated (no release side effects).
    for ptr_value in (0x02, 0x04, 0x10, 0x20, 0x40, 0x80, 0x00):
        await h.set_deq_ptr(
            PhysicalPtr.from_int(ptr_value),
            ("retired_ptr", "empty"),
            "C-RELEASE",
        )
    await h.dispatch(
        _request({0: _lane(rob_value=0x22, rob_flag=0, end=0x30)})
    )
    await h.set_rob_head(
        RobIdx(0, 0x22, 0),
        ("precommit_ptr_valid", "empty"),
        "C-PRECOMMIT-MATCH",
    )
    seen = False
    for _ in range(4):
        snap = await h.advance(
            (
                "precommit_ptr_valid",
                "precommit_ptr",
                "head_rob_idx",
                "empty",
                "retired_ptr",
            ),
            "C-PRECOMMIT-STATE",
        )
        if snap.precommit_ptr_valid == 1:
            assert snap.precommit_ptr.as_int() == 0x30
            assert snap.head_rob_idx.as_key() == (0, 0x22, 0)
            seen = True
    assert seen

    await h.reset()
    # Establish the flag=1 ROB head while idle so the new entry is not
    # interpreted as older than the previous flag=0 head.
    await h.set_rob_head(
        RobIdx(1, 0x22, 0),
        ("precommit_ptr_valid", "empty"),
        "C-PRECOMMIT-MATCH",
    )
    await h.dispatch(
        _request(
            {0: _lane(rob_value=0x22, rob_flag=1, end=0x40)},
        ),
        checkpoint="C-ADMIT-SNAPSHOT",
    )
    seen = False
    for _ in range(4):
        snap = await h.advance(
            (
                "precommit_ptr_valid",
                "precommit_ptr",
                "head_rob_idx",
                "empty",
                "retired_ptr",
            ),
            "C-PRECOMMIT-STATE",
        )
        if snap.precommit_ptr_valid == 1:
            assert snap.precommit_ptr.as_int() == 0x40
            assert snap.head_rob_idx.as_key() == (1, 0x22, 0)
            seen = True
    assert seen

    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
