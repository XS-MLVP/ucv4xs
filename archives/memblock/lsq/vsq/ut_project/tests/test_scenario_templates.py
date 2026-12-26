"""Implemented per-scenario tests for active VirtualStoreQueue scenarios.

Each test is bound to the exact scenario id from
ut_project/docs/spec/verification/VirtualStoreQueue.md. Stimulus uses only the
declared public transaction API; expected values come from the independent
input-history ledger in lifecycle.py (never from DUT internal registers or
outputs). All judgments remain inferred candidates under derive mode because
no confirmed independent input document exists.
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


def _batch(start_rob: int, count: int, start_end: int, num: int = 1):
    lanes = {}
    for k in range(count):
        end = 0x01 + ((start_end + k) % 0x7F)
        lanes[k] = _lane(
            rob_value=(start_rob + k) & 0xFF,
            num_ls_elem=num,
            end=end,
        )
    return _request(lanes)


class _Harness:
    """Drive the environment and compare snapshots with the independent ledger."""

    def __init__(self, env) -> None:
        self.env = env
        self.ledger = LifecycleLedger()

    def _check(self, checkpoint, exp_outputs, names, snapshot) -> None:
        # Valid=0 phases keep payload/headRobIdx don't-care (spec section 7.1):
        # never compare redirect_ptr unless redirectPtr.valid=1, nor
        # precommit_ptr/head_rob_idx unless preCommitPtr.valid=1.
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
        # Level drivers persist across reset; re-establish the declared zero
        # ROB head input so reset-released histories start from a known idle.
        snapshot = await self.env.set_rob_head(RobIdx(0, 0, 0))
        exp = self.ledger.tick(rob_head=RobIdx(0, 0, 0))
        self.ledger.tick()
        self._check(
            "C-RESET-ASYNC",
            exp.output_fields(),
            ("empty", "sq_recover_stall", "redirect_ptr_valid", "enq_ptr", "precommit_ptr_valid", "retired_ptr"),
            snapshot,
        )
        # Post-reset idle convergence compared above: retiredPtr=0 and
        # preCommitPtr.valid=0 are observed against the independent ledger.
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
        self.ledger.tick()  # extra env clock edge after acceptance
        self._check(checkpoint, exp.output_fields(), fields, outcome.response)
        return outcome

    async def set_rob_head(
        self,
        rob_idx,
        fields,
        checkpoint,
    ):
        snapshot = await self.env.set_rob_head(rob_idx)
        exp = self.ledger.tick(rob_head=rob_idx)
        self.ledger.tick()  # extra env clock edge in set_rob_head
        self._check(checkpoint, exp.output_fields(), fields, snapshot)
        return snapshot

    async def redirect(
        self,
        request,
        fields,
        checkpoint,
    ):
        snapshot = await self.env.redirect(request)
        exp = self.ledger.tick(redirect=request)
        self.ledger.tick()  # extra env clock edge in redirect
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


@pytest.mark.scenario("S-ADMIT-SNAPSHOT-IDENTITY")
async def test_template_s_admit_snapshot_identity(env):
    """Accepted ROB identity, numLsElem and end snapshots exposed publicly."""

    h = _Harness(env)
    await h.reset()
    request = _request(
        {
            0: _lane(rob_value=0x20, rob_is_former=0, num_ls_elem=0, end=0x30),
            1: _lane(rob_value=0x20, rob_is_former=1, num_ls_elem=1, end=0x31),
            2: _lane(rob_value=0x21, rob_is_former=0, num_ls_elem=2, end=0x32),
            3: _lane(rob_value=0x22, rob_is_former=0, num_ls_elem=1, end=0x33),
        }
    )
    outcome = await h.dispatch(request)
    assert [i for i, _ in outcome.accepted_lanes] == [0, 1, 2, 3]
    assert outcome.response.enq_ptr.as_int() == 0x33
    assert outcome.response.empty == 0

    # Precommit exposure of u0 identity/end snapshot.
    await h.set_rob_head(
        RobIdx(0, 0x20, 0),
        ("precommit_ptr_valid", "empty"),
        "C-PRECOMMIT-STATE",
    )
    snap = await h.advance(
        ("precommit_ptr_valid", "precommit_ptr", "head_rob_idx", "empty", "retired_ptr"),
        "C-ADMIT-SNAPSHOT",
    )
    assert snap.precommit_ptr_valid == 1
    assert snap.precommit_ptr.as_int() == 0x30
    assert snap.head_rob_idx.as_key() == (0, 0x20, 0)
    h.sample(
        {
            "G-ADMIT": {"snapshot_exposure": 1},
            "G-ENDPTR": {"end_exposure": 0},
            "G-PRECOMMIT": {"precommit_match_kind": 0, "precommit_state_kind": 2},
        }
    )

    # Retire u0..u2 prefix; u3 is exactly at ROB head and stays allocated.
    await h.set_rob_head(
        RobIdx(0, 0x22, 0),
        ("retired_ptr", "empty"),
        "C-RETIRE-PREFIX",
    )
    for _ in range(4):
        await h.advance(
            ("retired_ptr", "empty", "sq_recover_stall", "redirect_ptr_valid"),
            "C-ADMIT-SNAPSHOT",
        )
    assert h.ledger.outputs().retired_ptr == 3
    assert h.ledger.outputs().empty == 0
    h.sample({"G-ADMIT": {"snapshot_exposure": 3, "num_ls_elem": 0}})
    # retiredPtr flow sum (numLsElem 0+1+2=3) was compared above.
    h.sample({"G-ADMIT": {"snapshot_exposure": 4}})

    # Redirect with u3 as survivor exposes u3 end 0x33 via redirectPtr.bits.
    await h.redirect(
        RedirectRequest(valid=1, level=0, rob_idx=RobIdx(0, 0x22, 0)),
        ("sq_recover_stall", "redirect_ptr_valid", "empty"),
        "C-REDIRECT-CAPTURE",
    )
    got_redirect = False
    for _ in range(4):
        snap = await h.advance(
            ("sq_recover_stall", "redirect_ptr_valid", "redirect_ptr", "enq_ptr", "empty"),
            "C-REDIRECT-RECOVER",
        )
        if snap.redirect_ptr_valid == 1:
            assert snap.redirect_ptr.as_int() == 0x33
            got_redirect = True
    assert got_redirect
    snap = await h.advance(
        ("enq_ptr", "sq_recover_stall", "redirect_ptr_valid"),
        "C-ENDPTR-TAIL",
    )
    assert snap.enq_ptr.as_int() == 0x33
    h.sample(
        {
            "G-ADMIT": {"snapshot_exposure": 2},
            "G-ENDPTR": {"end_exposure": 1},
            "G-REDIRECT": {"redirect_capture_kind": 0, "redirect_recover_kind": 0},
        }
    )

    # Multi-flow numLsElem=4 candidate value: retiredPtr advances by the flow
    # sum 4 (not the uop count 1) against the independent flow ledger.
    await h.reset()
    outcome = await h.dispatch(
        _request({0: _lane(rob_value=0x30, num_ls_elem=4, end=0x55)}),
        checkpoint="C-ADMIT-SNAPSHOT",
        fields=("empty", "enq_ptr", "sq_recover_stall", "redirect_ptr_valid"),
    )
    assert [i for i, _ in outcome.accepted_lanes] == [0]
    await h.set_rob_head(
        RobIdx(0, 0x31, 0), ("retired_ptr", "empty"), "C-RETIRE-ADVANCE"
    )
    for _ in range(4):
        snap = await h.advance(("retired_ptr", "empty"), "C-RETIRE-ADVANCE")
    assert snap.retired_ptr.as_int() == 4
    assert snap.empty == 1
    h.sample({"G-ADMIT": {"num_ls_elem": 4, "snapshot_exposure": 4}})

    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.scenario("S-ENDPTR-SNAPSHOT-EXPOSE")
async def test_template_s_endptr_snapshot_expose(env):
    """End snapshots exposed by preCommitPtr.bits and redirectPtr.bits."""

    h = _Harness(env)
    await h.reset()
    request = _request(
        {
            0: _lane(rob_value=0x30, num_ls_elem=1, end=0x3E),
            1: _lane(rob_value=0x31, num_ls_elem=2, end=0x3F),
            2: _lane(rob_value=0x32, num_ls_elem=1, end=0x40),
        }
    )
    await h.dispatch(request)

    await h.set_rob_head(RobIdx(0, 0x30, 0), ("precommit_ptr_valid", "empty"), "C-PRECOMMIT-STATE")
    snap = await h.advance(("precommit_ptr_valid", "precommit_ptr", "head_rob_idx"), "C-ENDPTR-SNAPSHOT")
    assert snap.precommit_ptr_valid == 1 and snap.precommit_ptr.as_int() == 0x3E

    await h.set_rob_head(RobIdx(0, 0x31, 0), ("retired_ptr", "empty"), "C-RETIRE-PREFIX")
    seen = []
    for _ in range(4):
        snap = await h.advance(
            ("precommit_ptr_valid", "precommit_ptr", "head_rob_idx", "retired_ptr", "empty"),
            "C-ENDPTR-SNAPSHOT",
        )
        if snap.precommit_ptr_valid == 1 and snap.precommit_ptr.as_int() == 0x3F:
            assert snap.head_rob_idx.as_key() == (0, 0x31, 0)
            seen.append(0x3F)
    assert 0x3F in seen

    await h.set_rob_head(RobIdx(0, 0x32, 0), ("retired_ptr", "empty"), "C-RETIRE-PREFIX")
    for _ in range(4):
        snap = await h.advance(
            ("precommit_ptr_valid", "precommit_ptr", "head_rob_idx", "retired_ptr", "empty"),
            "C-ENDPTR-SNAPSHOT",
        )
        if snap.precommit_ptr_valid == 1 and snap.precommit_ptr.as_int() == 0x40:
            assert snap.head_rob_idx.as_key() == (0, 0x32, 0)
            seen.append(0x40)
    assert 0x40 in seen

    await h.redirect(
        RedirectRequest(valid=1, level=0, rob_idx=RobIdx(0, 0x32, 0)),
        ("sq_recover_stall", "redirect_ptr_valid"),
        "C-REDIRECT-CAPTURE",
    )
    redirected = False
    for _ in range(4):
        snap = await h.advance(
            ("redirect_ptr_valid", "redirect_ptr", "enq_ptr", "empty", "sq_recover_stall"),
            "C-ENDPTR-SNAPSHOT",
        )
        if snap.redirect_ptr_valid == 1:
            assert snap.redirect_ptr.as_int() == 0x40
            redirected = True
    assert redirected
    h.sample({"G-ENDPTR": {"end_exposure": 0}})
    h.sample({"G-ENDPTR": {"end_exposure": 1}})


@pytest.mark.scenario("S-ENDPTR-SNAPSHOT-WRAP")
async def test_template_s_endptr_snapshot_wrap(env):
    """8-bit physical end snapshot preserves flag bits across wrap boundaries."""

    h = _Harness(env)
    await h.reset()
    ends = (0x3F, 0x40, 0x7F, 0x80)
    request = _request(
        {
            k: _lane(rob_value=0x40 + k, num_ls_elem=1, end=ends[k])
            for k in range(4)
        }
    )
    await h.dispatch(request)

    seen_values = []
    for k, expected_end in enumerate(ends):
        await h.set_rob_head(
            RobIdx(0, 0x40 + k, 0),
            ("precommit_ptr_valid", "empty"),
            "C-PRECOMMIT-STATE",
        )
        for _ in range(4):
            snap = await h.advance(
                ("precommit_ptr_valid", "precommit_ptr", "head_rob_idx", "empty"),
                "C-ENDPTR-SNAPSHOT",
            )
            if snap.precommit_ptr_valid == 1 and snap.head_rob_idx.as_key() == (0, 0x40 + k, 0):
                assert snap.precommit_ptr.as_int() == expected_end
                seen_values.append(expected_end)
                break
    assert seen_values == list(ends)

    # Redirect survivor exposes the 0x80 end through redirectPtr.bits (all 8 bits).
    await h.redirect(
        RedirectRequest(valid=1, level=0, rob_idx=RobIdx(0, 0x43, 0)),
        ("sq_recover_stall", "redirect_ptr_valid"),
        "C-REDIRECT-CAPTURE",
    )
    got = False
    for _ in range(4):
        snap = await h.advance(
            ("redirect_ptr_valid", "redirect_ptr", "enq_ptr", "empty", "sq_recover_stall"),
            "C-ENDPTR-SNAPSHOT",
        )
        if snap.redirect_ptr_valid == 1:
            assert snap.redirect_ptr.as_int() == 0x80
            got = True
    assert got
    h.sample({"G-ENDPTR": {"end_exposure": 2}})
    h.sample({"G-ENDPTR": {"end_exposure": 3}})


@pytest.mark.scenario("S-ENDPTR-TAIL-REDIRECT")
async def test_template_s_endptr_tail_redirect(env):
    """redirectPtr.valid priority recovers physicalQueueEnqPtr over dispatch."""

    h = _Harness(env)
    await h.reset()
    request = _request(
        {
            0: _lane(rob_value=0x50, num_ls_elem=1, end=0x11),
            1: _lane(rob_value=0x51, num_ls_elem=1, end=0x12),
            2: _lane(rob_value=0x52, num_ls_elem=1, end=0x13),
        }
    )
    await h.dispatch(request)

    # Normal dispatch control path: tail follows last accepted lane end.
    outcome = await h.dispatch(
        _request({0: _lane(rob_value=0x53, num_ls_elem=1, end=0x14)}),
        checkpoint="C-ENDPTR-TAIL",
        fields=("enq_ptr", "empty"),
    )
    assert outcome.response.enq_ptr.as_int() == 0x14

    # Redirect to ROB 0x51 cancels younger 0x52/0x53; survivors end at 0x12.
    await h.redirect(
        RedirectRequest(valid=1, level=0, rob_idx=RobIdx(0, 0x51, 0)),
        ("sq_recover_stall", "redirect_ptr_valid", "enq_ptr"),
        "C-REDIRECT-CAPTURE",
    )
    seen_valid = False
    followed = False
    seen_stall = False
    for _ in range(5):
        snap = await h.advance(
            ("redirect_ptr_valid", "redirect_ptr", "enq_ptr", "sq_recover_stall", "empty"),
            "C-ENDPTR-TAIL",
        )
        if snap.sq_recover_stall == 1 or snap.redirect_ptr_valid == 1:
            if snap.sq_recover_stall == 1:
                seen_stall = True
                h.sample({"G-CAPACITY": {"capacity_domain_kind": 2}})
                h.sample({"G-REDIRECT": {"redirect_recover_kind": 3}})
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
            assert snap.redirect_ptr.as_int() == 0x12
            seen_valid = True
        elif seen_valid and snap.sq_recover_stall == 0:
            assert snap.enq_ptr.as_int() == 0x12
            followed = True
            break
    assert seen_valid and followed and seen_stall
    h.sample({"G-ENDPTR": {"tail_event": 3, "end_exposure": 1}})
    h.sample({"G-REDIRECT": {"redirect_recover_kind": 4}})
    # Survivors 0x50/0x51 remain while younger 0x52/0x53 are cancelled.
    h.sample({"G-REDIRECT": {"redirect_capture_kind": 1}})


@pytest.mark.scenario("S-RETIRE-PREFIX-PARTIAL")
async def test_template_s_retire_prefix_partial(env):
    """Partial prefix, head boundary, isFormer and unallocated-hole retirement."""

    h = _Harness(env)
    await h.reset()
    request = _request(
        {
            0: _lane(rob_value=0x10, num_ls_elem=1, end=0x21),
            1: _lane(rob_value=0x11, num_ls_elem=2, end=0x22),
            2: _lane(rob_value=0x12, num_ls_elem=1, end=0x23),
            3: _lane(rob_value=0x13, num_ls_elem=2, end=0x24),
            4: _lane(rob_value=0x14, num_ls_elem=1, end=0x25),
        }
    )
    await h.dispatch(request)

    # Head exactly at e2: e0/e1 retire, e2 stays allocated (head boundary).
    await h.set_rob_head(RobIdx(0, 0x12, 0), ("retired_ptr", "empty"), "C-RETIRE-PREFIX")
    for _ in range(4):
        snap = await h.advance(("retired_ptr", "empty", "sq_recover_stall"), "C-RETIRE-PREFIX")
    assert h.ledger.outputs().retired_ptr == 3
    assert snap.empty == 0

    # Move head beyond all entries: remaining e2..e4 retire; empty becomes 1.
    await h.set_rob_head(RobIdx(0, 0x15, 0), ("retired_ptr", "empty"), "C-RETIRE-PREFIX")
    for _ in range(4):
        snap = await h.advance(("retired_ptr", "empty"), "C-RETIRE-ADVANCE")
    assert snap.retired_ptr.as_int() == 7
    assert snap.empty == 1

    # isFormer same-slot ordering: former slot retires before hitting latter head.
    await h.reset()
    await h.dispatch(
        _request(
            {
                0: _lane(rob_value=0x20, rob_is_former=1, num_ls_elem=1, end=0x31),
                1: _lane(rob_value=0x20, rob_is_former=0, num_ls_elem=1, end=0x32),
                2: _lane(rob_value=0x21, rob_is_former=0, num_ls_elem=1, end=0x33),
            }
        )
    )
    await h.set_rob_head(RobIdx(0, 0x20, 0), ("retired_ptr", "empty"), "C-RETIRE-PREFIX")
    for _ in range(4):
        snap = await h.advance(("retired_ptr", "empty"), "C-RETIRE-PREFIX")
    assert h.ledger.outputs().retired_ptr == 1
    assert snap.empty == 0

    # Unallocated hole: redirect cancels trailing suffix, retirement stops at hole.
    await h.reset()
    await h.dispatch(
        _request(
            {
                0: _lane(rob_value=0x30, num_ls_elem=1, end=0x41),
                1: _lane(rob_value=0x31, num_ls_elem=2, end=0x42),
                2: _lane(rob_value=0x32, num_ls_elem=1, end=0x43),
                3: _lane(rob_value=0x33, num_ls_elem=1, end=0x44),
            }
        )
    )
    await h.redirect(
        RedirectRequest(valid=1, level=0, rob_idx=RobIdx(0, 0x31, 0)),
        ("sq_recover_stall", "empty"),
        "C-REDIRECT-CAPTURE",
    )
    for _ in range(4):
        await h.advance(("sq_recover_stall", "empty", "enq_ptr"), "C-REDIRECT-RECOVER")
    await h.set_rob_head(RobIdx(0, 0x40, 0), ("retired_ptr", "empty"), "C-RETIRE-PREFIX")
    for _ in range(4):
        snap = await h.advance(("retired_ptr", "empty"), "C-RETIRE-PREFIX")
    assert snap.retired_ptr.as_int() == 3
    assert snap.empty == 1
    # Idle cycle with no retirement: retiredPtr delta is zero (compared).
    snap = await h.advance(("retired_ptr", "empty"), "C-RETIRE-ADVANCE")
    assert snap.retired_ptr.as_int() == 3
    assert snap.empty == 1
    h.sample({"G-RETIRE": {"retire_advance_kind": 0}})
    h.sample(
        {
            "G-RETIRE": {
                "retire_prefix_kind": 0,
                "retire_advance_kind": 1,
            }
        }
    )
    h.sample({"G-RETIRE": {"retire_prefix_kind": 2}})
    h.sample({"G-RETIRE": {"retire_prefix_kind": 3}})
    h.sample({"G-RETIRE": {"retire_prefix_kind": 4}})


@pytest.mark.scenario("S-RETIRE-PREFIX-FULL8")
async def test_template_s_retire_prefix_full8(env):
    """Per-cycle 8-slot retirement cap with carry loses no retirement."""

    h = _Harness(env)
    await h.reset()
    await h.dispatch(_batch(start_rob=0x30, count=8, start_end=0x10, num=2))
    await h.dispatch(_request({0: _lane(rob_value=0x38, num_ls_elem=2, end=0x20)}))

    # Move head beyond all 9 entries: first batch is capped at 8 slots, carry
    # retires the 9th; retiredPtr advances by total flow sum 18.
    await h.set_rob_head(RobIdx(0, 0x40, 0), ("retired_ptr", "empty"), "C-RETIRE-PREFIX")
    cycles = 0
    for _ in range(8):
        snap = await h.advance(("retired_ptr", "empty"), "C-RETIRE-PREFIX")
        cycles += 1
        if snap.empty == 1:
            break
    assert snap.retired_ptr.as_int() == 18
    assert snap.empty == 1
    assert cycles >= 2
    h.sample({"G-RETIRE": {"retire_prefix_kind": 1, "retire_advance_kind": 1}})


@pytest.mark.scenario("S-RETIRE-ADVANCE-WRAP")
async def test_template_s_retire_advance_wrap(env):
    """Retired pointer and virtual queue wrap across 128-slot/8-bit boundaries."""

    h = _Harness(env)
    await h.reset()
    for batch in range(16):
        await h.dispatch(
            _batch(start_rob=1 + batch * 8, count=8, start_end=batch * 8, num=1),
            checkpoint="C-CAPACITY-BOUNDS",
            fields=("empty", "enq_ptr", "sq_recover_stall", "redirect_ptr_valid"),
        )
        await h.set_rob_head(
            RobIdx(0, 1 + 8 * (batch + 1), 0),
            ("retired_ptr", "empty"),
            "C-RETIRE-PREFIX",
        )
        for _ in range(3):
            await h.advance(
                ("retired_ptr", "empty", "sq_recover_stall", "redirect_ptr_valid"),
                "C-RETIRE-ADVANCE",
            )
    snap = await h.advance(
        ("retired_ptr", "empty", "enq_ptr", "sq_recover_stall"),
        "C-RETIRE-ADVANCE",
    )
    assert snap.retired_ptr.as_int() == 0x80
    assert snap.empty == 1
    h.sample({"G-RETIRE": {"retire_advance_kind": 2}})
    h.sample({"G-RETIRE": {"retire_advance_kind": 3}})


@pytest.mark.scenario("S-PRECOMMIT-MATCH-EQUAL")
async def test_template_s_precommit_match_equal(env):
    """Full ROB identity match with allocated entry advances precommit."""

    h = _Harness(env)
    await h.reset()
    request = _request(
        {
            0: _lane(rob_value=0x60, num_ls_elem=1, end=0x20),
            1: _lane(rob_value=0x61, num_ls_elem=2, end=0x21),
            2: _lane(rob_value=0x62, num_ls_elem=1, end=0x22),
        }
    )
    await h.dispatch(request)
    snap = await h.advance(("precommit_ptr_valid", "retired_ptr", "empty"), "C-PRECOMMIT-MATCH")
    assert snap.precommit_ptr_valid == 0

    await h.set_rob_head(
        RobIdx(0, 0x60, 0),
        ("precommit_ptr_valid", "retired_ptr", "empty"),
        "C-PRECOMMIT-MATCH",
    )
    matched = 0
    for _ in range(2):
        snap = await h.advance(
            ("precommit_ptr_valid", "precommit_ptr", "head_rob_idx", "retired_ptr", "empty"),
            "C-PRECOMMIT-MATCH",
        )
        if snap.precommit_ptr_valid == 1:
            assert snap.precommit_ptr.as_int() == 0x20
            assert snap.head_rob_idx.as_key() == (0, 0x60, 0)
            matched += 1
    assert matched >= 1

    # Non-matching next entry does not advance the precommit pointer payload.
    snap = await h.advance(
        ("precommit_ptr_valid", "precommit_ptr", "head_rob_idx"),
        "C-PRECOMMIT-MATCH",
    )
    assert snap.precommit_ptr.as_int() == 0x20
    assert snap.head_rob_idx.as_key() == (0, 0x60, 0)
    h.sample({"G-PRECOMMIT": {"precommit_match_kind": 0}})


@pytest.mark.scenario("S-PRECOMMIT-MATCH-MISMATCH")
async def test_template_s_precommit_match_mismatch(env):
    """Any flag/value/isFormer mismatch or unallocated slot holds precommit."""

    h = _Harness(env)

    async def mismatch_case(entry, head):
        await h.reset()
        if entry is not None:
            await h.dispatch(
                _request(
                    {
                        0: _lane(
                            rob_value=entry.value,
                            rob_flag=entry.flag,
                            rob_is_former=entry.is_former,
                            num_ls_elem=1,
                            end=0x30,
                        )
                    }
                )
            )
        await h.set_rob_head(head, ("precommit_ptr_valid", "empty"), "C-PRECOMMIT-MATCH")
        snap = await h.advance(
            ("precommit_ptr_valid", "precommit_ptr", "head_rob_idx", "retired_ptr", "empty"),
            "C-PRECOMMIT-MATCH",
        )
        assert snap.precommit_ptr_valid == 0
        snap = await h.advance(
            ("precommit_ptr_valid", "precommit_ptr", "retired_ptr", "empty"),
            "C-PRECOMMIT-MATCH",
        )
        assert snap.precommit_ptr_valid == 0
        return snap

    # flag mismatch only (no retire side effect).
    await mismatch_case(RobIdx(0, 0x10, 0), RobIdx(1, 0x70, 0))
    # value mismatch only (entry value greater than head so no retire).
    await mismatch_case(RobIdx(0, 0x20, 0), RobIdx(0, 0x10, 0))
    # isFormer mismatch only.
    await mismatch_case(RobIdx(0, 0x10, 0), RobIdx(0, 0x10, 1))
    # unallocated slot with no valid entry.
    await mismatch_case(None, RobIdx(0, 0x30, 0))

    # Exact-match control still advances normally.
    await h.reset()
    await h.dispatch(
        _request({0: _lane(rob_value=0x10, num_ls_elem=1, end=0x30)})
    )
    await h.set_rob_head(RobIdx(0, 0x10, 0), ("precommit_ptr_valid", "empty"), "C-PRECOMMIT-MATCH")
    snap = await h.advance(
        ("precommit_ptr_valid", "precommit_ptr", "head_rob_idx"),
        "C-PRECOMMIT-MATCH",
    )
    assert snap.precommit_ptr_valid == 1
    assert snap.precommit_ptr.as_int() == 0x30
    assert snap.head_rob_idx.as_key() == (0, 0x10, 0)
    h.sample({"G-PRECOMMIT": {"precommit_match_kind": 1}})
    h.sample({"G-PRECOMMIT": {"precommit_match_kind": 2}})
    h.sample({"G-PRECOMMIT": {"precommit_match_kind": 3}})
    h.sample({"G-PRECOMMIT": {"precommit_match_kind": 4}})


@pytest.mark.scenario("S-PRECOMMIT-STATE-HEAD-NO-RETIRE")
async def test_template_s_precommit_state_head_no_retire(env):
    """Entry exactly at ROB head is precommitted but not auto-retired."""

    h = _Harness(env)
    await h.reset()
    request = _request(
        {
            0: _lane(rob_value=0x80, num_ls_elem=1, end=0x50),
            1: _lane(rob_value=0x81, num_ls_elem=2, end=0x51),
        }
    )
    await h.dispatch(request)

    await h.set_rob_head(
        RobIdx(0, 0x80, 0),
        ("precommit_ptr_valid", "retired_ptr", "empty"),
        "C-PRECOMMIT-STATE",
    )
    seen = False
    for _ in range(3):
        snap = await h.advance(
            ("precommit_ptr_valid", "precommit_ptr", "head_rob_idx", "retired_ptr", "empty", "sq_recover_stall"),
            "C-PRECOMMIT-STATE",
        )
        if snap.precommit_ptr_valid == 1:
            assert snap.precommit_ptr.as_int() == 0x50
            assert snap.head_rob_idx.as_key() == (0, 0x80, 0)
            assert snap.retired_ptr.as_int() == 0
            assert snap.empty == 0
            seen = True
    assert seen

    # Catch-up control: head moves past both entries, precommit valid drops.
    await h.set_rob_head(
        RobIdx(0, 0x82, 0),
        ("precommit_ptr_valid", "retired_ptr", "empty"),
        "C-RETIRE-ADVANCE",
    )
    for _ in range(5):
        snap = await h.advance(
            ("precommit_ptr_valid", "retired_ptr", "empty"),
            "C-PRECOMMIT-STATE",
        )
    assert snap.retired_ptr.as_int() == 3
    assert snap.empty == 1
    assert snap.precommit_ptr_valid == 0
    h.sample({"G-PRECOMMIT": {"precommit_state_kind": 0}})
    h.sample({"G-PRECOMMIT": {"precommit_state_kind": 1}})
    h.sample({"G-PRECOMMIT": {"precommit_state_kind": 2}})
    h.sample({"G-PRECOMMIT": {"precommit_state_kind": 4}})


@pytest.mark.scenario("S-CAPACITY-BOUNDS-VIRTUAL")
async def test_template_s_capacity_bounds_virtual(env):
    """128-slot virtual boundary and 0x7F->0x80 wrap; full occupancy not public."""

    h = _Harness(env)
    await h.reset()
    for batch in range(16):
        outcome = await h.dispatch(
            _batch(start_rob=1 + batch * 8, count=8, start_end=batch * 8, num=1),
            checkpoint="C-CAPACITY-BOUNDS",
            fields=("empty", "enq_ptr", "sq_recover_stall", "redirect_ptr_valid"),
        )
        assert [i for i, _ in outcome.accepted_lanes] == list(range(8))

    # 128 accepted fills the virtual queue: tail value[6:0]=0 with flag=1 vs
    # head value[6:0]=0 flag=0; full 8-bit comparison keeps empty=0.
    snap = await h.advance(
        ("empty", "enq_ptr", "sq_recover_stall", "redirect_ptr_valid"),
        "C-CAPACITY-BOUNDS",
    )
    assert snap.empty == 0

    # Retire all 128 slots: virtual tail crosses 0x7F->0x80 and equals head.
    await h.set_rob_head(RobIdx(0, 129, 0), ("empty", "retired_ptr"), "C-CAPACITY-BOUNDS")
    for _ in range(50):
        snap = await h.advance(
            ("empty", "retired_ptr", "sq_recover_stall", "redirect_ptr_valid"),
            "C-CAPACITY-BOUNDS",
        )
        if snap.empty == 1:
            break
    assert snap.empty == 1
    assert snap.retired_ptr.as_int() == 0x80
    # Blind spot retained in the spec: full/stall blocking has no public
    # occupancy/ready port and is only observed through empty/pointer wraps.
    h.sample(
        {
            "G-CAPACITY": {
                "capacity_kind": 0,
                "capacity_domain_kind": 1,
            }
        }
    )
    h.sample({"G-CAPACITY": {"capacity_kind": 2}})


@pytest.mark.scenario("S-EMPTY-WRAP")
async def test_template_s_empty_wrap(env):
    """Empty reflects full 8-bit head/tail wrap, not equal low value bits."""

    h = _Harness(env)
    await h.reset()
    for batch in range(16):
        outcome = await h.dispatch(
            _batch(start_rob=1 + batch * 8, count=8, start_end=batch * 8, num=1),
            checkpoint="C-EMPTY",
            fields=("empty", "enq_ptr", "sq_recover_stall", "redirect_ptr_valid"),
        )
        assert outcome.response.empty == 0

    # After 128 accepted, tail is 0x80 and head 0x00: equal value[6:0] but
    # different flag bits must not be reported empty.
    snap = await h.advance(
        ("empty", "enq_ptr", "sq_recover_stall", "redirect_ptr_valid"),
        "C-EMPTY",
    )
    assert snap.empty == 0

    await h.set_rob_head(RobIdx(0, 129, 0), ("empty", "retired_ptr"), "C-EMPTY")
    saw_non_empty = False
    for _ in range(50):
        snap = await h.advance(("empty", "retired_ptr"), "C-EMPTY")
        if snap.empty == 0:
            saw_non_empty = True
        if snap.empty == 1:
            break
    assert saw_non_empty
    assert snap.empty == 1
    assert snap.retired_ptr.as_int() == 0x80
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
