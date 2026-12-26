"""Additional functional-point tests for VirtualStoreQueue coverage refinement.

Each test exercises a legal transaction scenario whose functional coverage
point was not hit by the initial scenario set. Expected values come only from
the independent input-history ledger in lifecycle.py (never from DUT internal
registers or observed outputs). All expectations remain inferred/open candidates
under derive mode because no confirmed independent input document exists.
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
        self.sample({"G-RESET": {"converge_kind": 1}})
        self.sample({"G-RESET": {"converge_kind": 2}})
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

    def sample(self, payloads) -> None:
        self.env.sample_coverage(payloads)


@pytest.mark.scenario("S-PRECOMMIT-STATE-MASK")
async def test_refine_precommit_state_mask_redirect(env):
    """redirectReg.valid masks preCommitPtr.valid on the redirect cycle."""

    h = _Harness(env)
    await h.reset()
    await h.dispatch(
        _request(
            {
                0: _lane(rob_value=0x60, num_ls_elem=1, end=0x20),
                1: _lane(rob_value=0x61, num_ls_elem=2, end=0x21),
            }
        )
    )
    await h.set_rob_head(
        RobIdx(0, 0x60, 0),
        ("precommit_ptr_valid", "empty"),
        "C-PRECOMMIT-MATCH",
    )
    snap = await h.advance(
        ("precommit_ptr_valid", "precommit_ptr", "head_rob_idx", "empty"),
        "C-PRECOMMIT-STATE",
    )
    assert snap.precommit_ptr_valid == 1
    assert snap.precommit_ptr.as_int() == 0x20
    assert snap.head_rob_idx.as_key() == (0, 0x60, 0)

    # Paired control: redirect on a different cycle from dispatch masks the
    # previously valid precommit pointer output to 0 in the same snapshot.
    snap = await h.redirect(
        RedirectRequest(valid=1, level=0, rob_idx=RobIdx(0, 0x60, 0)),
        ("precommit_ptr_valid", "sq_recover_stall", "empty", "redirect_ptr_valid"),
        "C-PRECOMMIT-STATE",
    )
    assert snap.precommit_ptr_valid == 0
    h.sample({"G-PRECOMMIT": {"precommit_state_kind": 3}})

    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.scenario("S-RELEASE-DEQ-REACHES-END")
async def test_refine_release_deq_ptr_boundaries(env):
    """deqPtr below/reaching/beyond entry end and 8-slot release window."""

    h = _Harness(env)
    await h.reset()
    ends = (0x08, 0x10, 0x18, 0x20, 0x28, 0x30, 0x38, 0x40)
    await h.dispatch(
        _request(
            {
                k: _lane(rob_value=0x10 + k, num_ls_elem=1, end=ends[k])
                for k in range(8)
            }
        )
    )
    await h.dispatch(_request({0: _lane(rob_value=0x18, num_ls_elem=1, end=0x48)}))

    # deqPtr below first entry end: no release and no public change.
    snap = await h.set_deq_ptr(
        PhysicalPtr.from_int(0x04),
        ("retired_ptr", "empty"),
        "C-RELEASE",
    )
    assert snap.retired_ptr.as_int() == 0
    assert snap.empty == 0
    h.sample({"G-RELEASE": {"release_kind": 0}})

    # deqPtr reaches end of the 8th entry: all 8 slots in the release window
    # release in one batch; the 9th entry (end 0x48) stays allocated.
    await h.set_deq_ptr(
        PhysicalPtr.from_int(0x40),
        ("retired_ptr", "empty"),
        "C-RELEASE",
    )
    for _ in range(3):
        snap = await h.advance(("retired_ptr", "empty"), "C-RELEASE")
    assert snap.retired_ptr.as_int() == 8
    assert snap.empty == 0
    h.sample({"G-RELEASE": {"release_kind": 3}})

    # deqPtr reaches the last entry end 0x48: release completes and empty=1.
    await h.set_deq_ptr(
        PhysicalPtr.from_int(0x48),
        ("retired_ptr", "empty"),
        "C-RELEASE",
    )
    for _ in range(3):
        snap = await h.advance(("retired_ptr", "empty"), "C-RELEASE")
    assert snap.retired_ptr.as_int() == 9
    assert snap.empty == 1
    h.sample({"G-RELEASE": {"release_kind": 1}})

    # Paired subcase: deqPtr strictly beyond an entry end (0x09 > 0x08)
    # releases that entry while the next entry end (0x10) is still ahead.
    await h.reset()
    await h.set_deq_ptr(
        PhysicalPtr.from_int(0x00),
        ("retired_ptr", "empty"),
        "C-RELEASE",
    )
    await h.dispatch(
        _request(
            {
                0: _lane(rob_value=0x20, num_ls_elem=1, end=0x08),
                1: _lane(rob_value=0x21, num_ls_elem=1, end=0x10),
            }
        )
    )
    await h.set_deq_ptr(
        PhysicalPtr.from_int(0x09),
        ("retired_ptr", "empty"),
        "C-RELEASE",
    )
    for _ in range(3):
        snap = await h.advance(("retired_ptr", "empty"), "C-RELEASE")
    assert snap.retired_ptr.as_int() == 1
    assert snap.empty == 0
    h.sample({"G-RELEASE": {"release_kind": 2}})

    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.scenario("S-REDIRECT-CAPTURE-SUFFIX")
async def test_refine_redirect_capture_level_boundaries(env):
    """level=0 keeps the boundary entry; level=1 cancels it; partial suffix."""

    h = _Harness(env)

    async def run_redirect(level, expected_end):
        await h.reset()
        await h.dispatch(
            _request(
                {
                    0: _lane(rob_value=0x10, num_ls_elem=1, end=0x20),
                    1: _lane(rob_value=0x11, num_ls_elem=1, end=0x21),
                    2: _lane(rob_value=0x12, num_ls_elem=1, end=0x22),
                }
            )
        )
        await h.redirect(
            RedirectRequest(valid=1, level=level, rob_idx=RobIdx(0, 0x11, 0)),
            ("sq_recover_stall", "redirect_ptr_valid", "enq_ptr", "empty"),
            "C-REDIRECT-CAPTURE",
        )
        got_valid = False
        saw_stall = False
        for _ in range(8):
            snap = await h.advance(
                (
                    "sq_recover_stall",
                    "redirect_ptr_valid",
                    "redirect_ptr",
                    "enq_ptr",
                    "empty",
                ),
                "C-REDIRECT-RECOVER",
            )
            if snap.sq_recover_stall == 1 or snap.redirect_ptr_valid == 1:
                if snap.sq_recover_stall == 1:
                    saw_stall = True
                h.sample(
                    {
                        "G-EMPTY": {
                            "empty_state": snap.empty,
                            "recover_stall": snap.sq_recover_stall,
                            "redirect_valid": snap.redirect_ptr_valid,
                        }
                    }
                )
            if snap.redirect_ptr_valid == 1:
                assert snap.redirect_ptr.as_int() == expected_end
                got_valid = True
            if got_valid and snap.sq_recover_stall == 0:
                assert snap.enq_ptr.as_int() == expected_end
                assert snap.empty == 0
                break
        assert got_valid and saw_stall

    # level=0: boundary entry 0x11 is kept; younger 0x12 is cancelled.
    await run_redirect(0, 0x21)
    h.sample({"G-REDIRECT": {"redirect_capture_kind": 3}})
    h.sample({"G-REDIRECT": {"redirect_recover_kind": 3}})
    h.sample({"G-REDIRECT": {"redirect_recover_kind": 0}})
    h.sample({"G-REDIRECT": {"redirect_capture_kind": 1}})

    # level=1: boundary entry 0x11 itself is cancelled; only 0x10 survives.
    await run_redirect(1, 0x20)
    h.sample({"G-REDIRECT": {"redirect_capture_kind": 4}})

    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.scenario("S-REDIRECT-RECOVER-EMPTY")
async def test_refine_redirect_recover_empty_all_suffix(env):
    """All suffix entries cancelled: empty recovery selects retired pointer."""

    h = _Harness(env)
    await h.reset()
    await h.dispatch(
        _request(
            {
                0: _lane(rob_value=0x10, num_ls_elem=1, end=0x20),
                1: _lane(rob_value=0x11, num_ls_elem=1, end=0x21),
                2: _lane(rob_value=0x12, num_ls_elem=1, end=0x22),
            }
        )
    )
    await h.redirect(
        RedirectRequest(valid=1, level=0, rob_idx=RobIdx(0, 0x0F, 0)),
        ("sq_recover_stall", "redirect_ptr_valid", "enq_ptr", "empty"),
        "C-REDIRECT-CAPTURE",
    )
    got_valid = False
    saw_empty = False
    saw_stall = False
    for _ in range(10):
        snap = await h.advance(
            (
                "sq_recover_stall",
                "redirect_ptr_valid",
                "redirect_ptr",
                "enq_ptr",
                "empty",
            ),
            "C-REDIRECT-RECOVER",
        )
        if snap.sq_recover_stall == 1 or snap.redirect_ptr_valid == 1:
            if snap.sq_recover_stall == 1:
                saw_stall = True
            h.sample(
                {
                    "G-EMPTY": {
                        "empty_state": snap.empty,
                        "recover_stall": snap.sq_recover_stall,
                        "redirect_valid": snap.redirect_ptr_valid,
                    }
                }
            )
        if snap.empty == 1:
            saw_empty = True
        if snap.redirect_ptr_valid == 1:
            assert snap.redirect_ptr.as_int() == 0
            got_valid = True
        if got_valid and snap.sq_recover_stall == 0:
            assert snap.enq_ptr.as_int() == 0
            break
    assert saw_empty and got_valid and saw_stall
    h.sample({"G-REDIRECT": {"redirect_capture_kind": 2}})
    h.sample({"G-REDIRECT": {"redirect_recover_kind": 1}})
    h.sample({"G-REDIRECT": {"redirect_recover_kind": 3}})

    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.scenario("S-REDIRECT-RECOVER-HEAD-RETIRED")
async def test_refine_redirect_recover_head_retired(env):
    """Redirect with a retired-but-allocated head walks release->walk."""

    h = _Harness(env)
    await h.reset()
    await h.dispatch(
        _request(
            {
                k: _lane(rob_value=0x10 + k, num_ls_elem=1, end=0x21 + k)
                for k in range(8)
            }
        )
    )
    await h.dispatch(_request({0: _lane(rob_value=0x18, num_ls_elem=1, end=0x29)}))
    await h.set_rob_head(
        RobIdx(0, 0x40, 0),
        ("retired_ptr", "empty"),
        "C-RETIRE-PREFIX",
    )
    await h.advance(
        ("retired_ptr", "empty", "sq_recover_stall", "redirect_ptr_valid"),
        "C-RETIRE-ADVANCE",
    )
    assert h.ledger.outputs().retired_ptr == 8
    assert h.ledger.outputs().empty == 0

    snap = await h.redirect(
        RedirectRequest(valid=1, level=0, rob_idx=RobIdx(0, 0x18, 0)),
        ("retired_ptr", "sq_recover_stall", "redirect_ptr_valid", "enq_ptr", "empty"),
        "C-REDIRECT-RECOVER",
    )
    assert snap.retired_ptr.as_int() == 8
    assert snap.sq_recover_stall == 1
    saw_stall = False
    got_valid = False
    saw_empty = False
    for _ in range(10):
        snap = await h.advance(
            (
                "retired_ptr",
                "sq_recover_stall",
                "redirect_ptr_valid",
                "redirect_ptr",
                "enq_ptr",
                "empty",
            ),
            "C-REDIRECT-RECOVER",
        )
        if snap.sq_recover_stall == 1 or snap.redirect_ptr_valid == 1:
            if snap.sq_recover_stall == 1:
                saw_stall = True
            h.sample(
                {
                    "G-EMPTY": {
                        "empty_state": snap.empty,
                        "recover_stall": snap.sq_recover_stall,
                        "redirect_valid": snap.redirect_ptr_valid,
                    }
                }
            )
        if snap.empty == 1:
            saw_empty = True
        if snap.redirect_ptr_valid == 1:
            assert snap.redirect_ptr.as_int() == 9
            got_valid = True
        if got_valid and snap.sq_recover_stall == 0:
            assert snap.enq_ptr.as_int() == 9
            break
    assert saw_stall and saw_empty and got_valid
    h.sample({"G-REDIRECT": {"redirect_capture_kind": 0}})
    h.sample({"G-REDIRECT": {"redirect_recover_kind": 2}})
    h.sample({"G-REDIRECT": {"redirect_recover_kind": 1}})
    h.sample({"G-REDIRECT": {"redirect_recover_kind": 3}})

    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.scenario("S-RESET-ASYNC-ACTIVE")
async def test_refine_reset_async_recovering_and_new_txn(env):
    """Async reset during recovery clears outputs; post-reset txn is clean."""

    h = _Harness(env)
    await h.reset()
    await h.dispatch(
        _request(
            {
                0: _lane(rob_value=0x10, num_ls_elem=1, end=0x20),
                1: _lane(rob_value=0x11, num_ls_elem=1, end=0x21),
                2: _lane(rob_value=0x12, num_ls_elem=1, end=0x22),
            }
        )
    )
    await h.redirect(
        RedirectRequest(valid=1, level=0, rob_idx=RobIdx(0, 0x11, 0)),
        ("sq_recover_stall", "redirect_ptr_valid", "empty"),
        "C-REDIRECT-CAPTURE",
    )
    snap = await h.advance(
        ("sq_recover_stall", "redirect_ptr_valid", "empty", "enq_ptr"),
        "C-REDIRECT-RECOVER",
    )
    assert snap.sq_recover_stall == 1

    # Assert async reset while the recovery pipeline is active.
    snap = await h.reset()
    assert snap.empty == 1
    assert snap.sq_recover_stall == 0
    assert snap.redirect_ptr_valid == 0
    assert snap.enq_ptr.as_int() == 0

    # Fresh post-reset transaction compared against the reset ledger.
    outcome = await h.dispatch(
        _request({0: _lane(rob_value=0x70, num_ls_elem=1, end=0x33)}),
        checkpoint="C-ADMIT-ORDER",
        fields=("empty", "enq_ptr", "sq_recover_stall", "redirect_ptr_valid"),
    )
    assert [i for i, _ in outcome.accepted_lanes] == [0]
    assert outcome.response.empty == 0
    assert outcome.response.enq_ptr.as_int() == 0x33
    h.sample({"G-RESET": {"reset_kind": 3}})
    h.sample({"G-RESET": {"converge_kind": 3}})

    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
