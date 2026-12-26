"""Constrained-random VirtualStoreQueue scenarios over the real native DUT.

Every test here is classified with @pytest.mark.random and bound to one active
scenario from docs/spec/verification/VirtualStoreQueue.md. Stimulus is drawn
from a Python random.Random seeded with the exact requested --toffee-ut-seed
value declared by the native_dut fixture; no unseeded randomness is used.
Expected public outputs come only from the independent input-history ledger in
lifecycle.py, never from DUT internal registers or observed outputs. All
judgments remain inferred/open candidates under derive mode because no
confirmed independent input document exists.
"""

import random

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


def _seed(request) -> int:
    """Read the requested seed and verify the fixture's declared seed matches."""

    declared = None
    for name, value in request.node.user_properties:
        if name == "toffee_ut_seed":
            declared = int(value)
            break
    assert declared is not None, "native_dut fixture must declare toffee_ut_seed"
    requested = request.config.getoption("toffee_ut_seed")
    assert requested is not None, "RunToffee must supply --toffee-ut-seed"
    assert declared == int(requested), (
        f"fixture declared seed {declared} != requested seed {requested}"
    )
    return declared


def _rng(seed: int, salt: int) -> random.Random:
    return random.Random(seed * 1000003 + salt)


def _make_entries(
    rng: random.Random,
    count: int,
    *,
    allow_former: bool = True,
    num_ls_choices=(1, 2),
    end_random: bool = False,
):
    """Generate legal program-order uop entries with unique end pointers."""

    # Legal producer history: ROB identities are ahead of the reset head
    # (flag=0, increasing values) and end pointers stay in the 1..0x7D domain
    # where a stationary deqPtr=0 has not yet released them.
    flag = 0
    value = rng.randint(1, 0x40)
    if end_random:
        end = 1 + rng.randrange(0, 0x7D)
    else:
        end = rng.randint(1, 0x40)
    entries = []
    while len(entries) < count:
        paired = (
            allow_former
            and count - len(entries) >= 2
            and rng.random() < 0.35
        )
        if paired:
            for former in (1, 0):
                end = 1 + ((end - 1 + rng.randint(1, 5)) % 0x7D)
                entries.append(
                    _lane(
                        rob_value=value,
                        rob_flag=flag,
                        rob_is_former=former,
                        num_ls_elem=rng.choice(num_ls_choices),
                        end=end,
                    )
                )
            value += 1
        else:
            end = 1 + ((end - 1 + rng.randint(1, 5)) % 0x7D)
            entries.append(
                _lane(
                    rob_value=value,
                    rob_flag=flag,
                    rob_is_former=rng.choice((0, 0, 1)),
                    num_ls_elem=rng.choice(num_ls_choices),
                    end=end,
                )
            )
            value += 1
    return entries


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

    async def dispatch_entries(
        self,
        entries,
        rng,
        *,
        checkpoint="C-ADMIT-ORDER",
        fields=("empty", "enq_ptr", "sq_recover_stall", "redirect_ptr_valid"),
    ):
        index = 0
        outcomes = []
        while index < len(entries):
            take = rng.randint(1, min(8, len(entries) - index))
            active = {
                lane_index: entries[index + lane_index]
                for lane_index in range(take)
            }
            outcome = await self.dispatch(
                _request(active), checkpoint=checkpoint, fields=fields
            )
            outcomes.append(outcome)
            index += take
        return outcomes

    async def set_rob_head(self, rob_idx, fields, checkpoint):
        snapshot = await self.env.set_rob_head(rob_idx)
        exp = self.ledger.tick(rob_head=rob_idx)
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


_ADMIT_FIELDS = ("empty", "enq_ptr", "sq_recover_stall", "redirect_ptr_valid")
_STATUS_FIELDS = (
    "empty",
    "retired_ptr",
    "precommit_ptr_valid",
    "precommit_ptr",
    "head_rob_idx",
    "sq_recover_stall",
    "redirect_ptr_valid",
)


@pytest.mark.random
@pytest.mark.scenario("S-ADMIT-ORDER-DENSE")
async def test_random_dense_lanes_compact_and_hold(env, request):
    """Random dense lane counts/identities/ends compact and hold the tail."""

    rng = _rng(_seed(request), 1)
    h = _Harness(env)
    await h.reset()
    end = 1 + rng.randrange(0, 0x7D)
    rob_value = rng.randint(1, 0x30)
    total = 0
    for _ in range(6):
        count = rng.randint(1, 8)
        active = {}
        for lane_index in range(count):
            end = 1 + ((end - 1 + rng.randint(1, 4)) % 0x7D)
            rob_value += 1
            active[lane_index] = _lane(
                rob_value=rob_value,
                rob_flag=0,
                rob_is_former=rng.randint(0, 1),
                num_ls_elem=rng.choice((0, 1, 2)),
                end=end,
            )
        outcome = await h.dispatch(_request(active), checkpoint="C-ADMIT-ORDER")
        assert [i for i, _ in outcome.accepted_lanes] == list(range(count))
        assert outcome.response.enq_ptr.as_int() == end
        assert outcome.response.empty == 0
        total += count
        assert total <= 128
        if rng.random() < 0.5:
            snap = await h.advance(
                ("enq_ptr", "empty", "sq_recover_stall", "redirect_ptr_valid"),
                "C-ADMIT-ORDER",
            )
            assert snap.enq_ptr.as_int() == end
            assert snap.empty == 0
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
    assert summary["model"]["accepted"] == total
    assert summary["model"]["outstanding_entries"] == total


@pytest.mark.random
@pytest.mark.scenario("S-ADMIT-ORDER-SPARSE")
async def test_random_sparse_lanes_gating_and_hold(env, request):
    """Random valid/needAlloc masks gate lanes and preserve tail/empty holds."""

    rng = _rng(_seed(request), 2)
    h = _Harness(env)
    await h.reset()
    end = 1 + rng.randrange(0, 0x7D)
    rob_value = rng.randint(1, 0x20)
    total = 0
    last_end = 0
    for beat in range(8):
        lanes = []
        force_idle = beat in (2, 5)
        for lane_index in range(8):
            end = 1 + ((end - 1 + rng.randint(1, 3)) % 0x7D)
            rob_value += 1
            if force_idle:
                valid, need_alloc = 0, rng.randint(0, 1)
            else:
                valid = rng.randint(0, 1)
                need_alloc = rng.randint(0, 1)
            lanes.append(
                _lane(
                    valid=valid,
                    need_alloc=need_alloc,
                    rob_value=rob_value,
                    rob_flag=0,
                    rob_is_former=rng.randint(0, 1),
                    num_ls_elem=rng.choice((0, 1, 2)),
                    end=end,
                )
            )
        req = DispatchRequest.from_lanes(lanes)
        expected = [
            i for i, lane in enumerate(lanes) if lane.valid and lane.need_alloc
        ]
        outcome = await h.dispatch(req, checkpoint="C-ADMIT-ORDER")
        assert [i for i, _ in outcome.accepted_lanes] == expected
        if expected:
            last_end = lanes[expected[-1]].req_end_ptr.as_int()
            total += len(expected)
        assert outcome.response.enq_ptr.as_int() == last_end
        assert outcome.response.empty == (1 if total == 0 else 0)
        assert outcome.response.sq_recover_stall == 0
        assert outcome.response.redirect_ptr_valid == 0
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
    assert summary["model"]["accepted"] == total


@pytest.mark.random
@pytest.mark.scenario("S-ADMIT-SNAPSHOT-IDENTITY")
async def test_random_snapshot_identity_history(env, request):
    """Random ROB identity/numLsElem/end history exposes snapshots and flows."""

    rng = _rng(_seed(request), 3)
    h = _Harness(env)
    await h.reset()
    entries = _make_entries(
        rng, rng.randint(3, 7), allow_former=True, num_ls_choices=(0, 1, 2)
    )
    await h.dispatch_entries(entries, rng, checkpoint="C-ADMIT-SNAPSHOT")
    for entry in entries:
        await h.set_rob_head(
            entry.rob_idx,
            ("precommit_ptr_valid", "empty"),
            "C-PRECOMMIT-STATE",
        )
        exposed = False
        for _ in range(4):
            snap = await h.advance(_STATUS_FIELDS, "C-ADMIT-SNAPSHOT")
            if snap.precommit_ptr_valid == 1 and snap.head_rob_idx.as_key() == entry.rob_idx.as_key():
                assert snap.precommit_ptr.as_int() == entry.req_end_ptr.as_int()
                exposed = True
        assert exposed
    last = entries[-1].rob_idx
    beyond = RobIdx(last.flag, last.value + 1, 0)
    await h.set_rob_head(beyond, ("retired_ptr", "empty"), "C-RETIRE-PREFIX")
    for _ in range(5):
        snap = await h.advance(_STATUS_FIELDS, "C-RETIRE-ADVANCE")
    total_flows = sum(entry.num_ls_elem for entry in entries) & 0xFF
    assert snap.empty == 1
    assert snap.retired_ptr.as_int() == total_flows
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-ENDPTR-SNAPSHOT-EXPOSE")
async def test_random_endptr_snapshot_expose(env, request):
    """Random end pointers expose through preCommitPtr and redirect recovery."""

    rng = _rng(_seed(request), 4)
    h = _Harness(env)
    await h.reset()
    entries = _make_entries(
        rng,
        rng.randint(2, 6),
        allow_former=False,
        num_ls_choices=(1, 2),
        end_random=True,
    )
    await h.dispatch_entries(entries, rng, checkpoint="C-ENDPTR-SNAPSHOT")
    for entry in entries:
        await h.set_rob_head(
            entry.rob_idx,
            ("precommit_ptr_valid", "empty"),
            "C-PRECOMMIT-STATE",
        )
        exposed = False
        for _ in range(4):
            snap = await h.advance(
                (
                    "precommit_ptr_valid",
                    "precommit_ptr",
                    "head_rob_idx",
                    "retired_ptr",
                    "empty",
                ),
                "C-ENDPTR-SNAPSHOT",
            )
            if snap.precommit_ptr_valid == 1 and snap.head_rob_idx.as_key() == entry.rob_idx.as_key():
                assert snap.precommit_ptr.as_int() == entry.req_end_ptr.as_int()
                exposed = True
        assert exposed

    await h.reset()
    entries2 = _make_entries(
        rng,
        rng.randint(2, 6),
        allow_former=False,
        num_ls_choices=(1, 2),
        end_random=True,
    )
    await h.dispatch_entries(entries2, rng, checkpoint="C-ENDPTR-SNAPSHOT")
    boundary = rng.randint(0, len(entries2) - 1)
    expected_end = entries2[boundary].req_end_ptr.as_int()
    await h.redirect(
        RedirectRequest(
            valid=1, level=0, rob_idx=entries2[boundary].rob_idx
        ),
        ("sq_recover_stall", "redirect_ptr_valid", "empty"),
        "C-REDIRECT-CAPTURE",
    )
    got_valid = False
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
        if snap.redirect_ptr_valid == 1:
            assert snap.redirect_ptr.as_int() == expected_end
            got_valid = True
        if got_valid and snap.sq_recover_stall == 0:
            assert snap.enq_ptr.as_int() == expected_end
            assert snap.empty == 0
            break
    assert got_valid
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-ENDPTR-TAIL-UPDATE")
async def test_random_endptr_tail_update(env, request):
    """Random mixed beats update the tail to the last accepted lane or hold."""

    rng = _rng(_seed(request), 5)
    h = _Harness(env)
    await h.reset()
    end = 1 + rng.randrange(0, 0x7D)
    rob_value = rng.randint(1, 0x20)
    total = 0
    last_end = 0
    saw_accept = False
    saw_hold = False
    for beat in range(9):
        lanes = []
        if beat == 1:
            mode = "gated"
        elif beat == 2:
            mode = "empty"
        else:
            mode = "random"
        forced_accept_lane = None
        if beat == 0:
            forced_accept_lane = rng.randint(0, 7)
        for lane_index in range(8):
            end = 1 + ((end - 1 + rng.randint(1, 3)) % 0x7D)
            rob_value += 1
            if mode == "gated":
                valid, need_alloc = 1, 0
            elif mode == "empty":
                valid, need_alloc = 0, rng.randint(0, 1)
            elif lane_index == forced_accept_lane:
                valid, need_alloc = 1, 1
            else:
                valid = 1 if rng.random() < 0.45 else 0
                need_alloc = 1 if rng.random() < 0.55 else 0
            lanes.append(
                _lane(
                    valid=valid,
                    need_alloc=need_alloc,
                    rob_value=rob_value,
                    rob_flag=0,
                    rob_is_former=rng.randint(0, 1),
                    num_ls_elem=rng.choice((0, 1, 2)),
                    end=end,
                )
            )
        req = DispatchRequest.from_lanes(lanes)
        expected = [
            i for i, lane in enumerate(lanes) if lane.valid and lane.need_alloc
        ]
        outcome = await h.dispatch(req, checkpoint="C-ENDPTR-TAIL")
        assert [i for i, _ in outcome.accepted_lanes] == expected
        if expected:
            last_end = lanes[expected[-1]].req_end_ptr.as_int()
            total += len(expected)
            saw_accept = True
        else:
            saw_hold = True
        assert outcome.response.enq_ptr.as_int() == last_end
        assert outcome.response.empty == (1 if total == 0 else 0)
        if rng.random() < 0.35:
            snap = await h.advance(
                ("enq_ptr", "empty", "sq_recover_stall", "redirect_ptr_valid"),
                "C-ENDPTR-TAIL",
            )
            assert snap.enq_ptr.as_int() == last_end
            assert snap.empty == (1 if total == 0 else 0)
    assert saw_accept and saw_hold
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
    assert summary["model"]["accepted"] == total


@pytest.mark.random
@pytest.mark.scenario("S-ENDPTR-TAIL-REDIRECT")
async def test_random_endptr_tail_redirect(env, request):
    """Random redirect history recovers the survivor tail and follow path."""

    rng = _rng(_seed(request), 6)
    h = _Harness(env)
    await h.reset()
    entries = _make_entries(
        rng,
        rng.randint(2, 6),
        allow_former=False,
        num_ls_choices=(1, 2, 3),
        end_random=True,
    )
    await h.dispatch_entries(entries, rng, checkpoint="C-ENDPTR-TAIL")
    boundary = rng.randint(0, len(entries) - 1)
    level = rng.randint(0, 1)
    if level == 1 and boundary == 0:
        boundary = 1
    survivor = boundary if level == 0 else boundary - 1
    expected_end = entries[survivor].req_end_ptr.as_int()
    await h.redirect(
        RedirectRequest(
            valid=1, level=level, rob_idx=entries[boundary].rob_idx
        ),
        ("sq_recover_stall", "redirect_ptr_valid", "enq_ptr", "empty"),
        "C-REDIRECT-CAPTURE",
    )
    got_valid = False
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
        if snap.sq_recover_stall == 1:
            saw_stall = True
        if snap.redirect_ptr_valid == 1:
            assert snap.redirect_ptr.as_int() == expected_end
            got_valid = True
        if got_valid and snap.sq_recover_stall == 0:
            assert snap.enq_ptr.as_int() == expected_end
            assert snap.empty == 0
            break
    assert got_valid and saw_stall
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-RETIRE-PREFIX-PARTIAL")
async def test_random_retire_prefix_partial(env, request):
    """Random prefixes/head boundaries/isFormer pairs retire the right flow sum."""

    rng = _rng(_seed(request), 7)
    h = _Harness(env)
    await h.reset()
    count = rng.randint(4, 12)
    entries = _make_entries(
        rng, count, allow_former=True, num_ls_choices=(0, 1, 2)
    )
    await h.dispatch_entries(entries, rng, checkpoint="C-RETIRE-PREFIX")
    snap = await h.advance(
        ("retired_ptr", "empty", "sq_recover_stall"),
        "C-RETIRE-PREFIX",
    )
    assert snap.retired_ptr.as_int() == 0
    assert snap.empty == 0
    cuts = {rng.randint(1, count - 1), count}
    if count >= 5:
        cuts.add(rng.randint(1, count - 1))
    for k in sorted(cuts):
        head = (
            entries[k].rob_idx
            if k < count
            else RobIdx(entries[-1].rob_idx.flag, entries[-1].rob_idx.value + 1, 0)
        )
        await h.set_rob_head(head, ("retired_ptr", "empty"), "C-RETIRE-PREFIX")
        for _ in range(8):
            snap = await h.advance(_STATUS_FIELDS, "C-RETIRE-PREFIX")
        expected_flows = sum(entry.num_ls_elem for entry in entries[:k]) & 0xFF
        assert snap.retired_ptr.as_int() == expected_flows
        assert snap.empty == (1 if k == count else 0)
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-RETIRE-PREFIX-FULL8")
async def test_random_retire_prefix_full8(env, request):
    """Random >8-entry prefixes respect the 8-slot cap and carry flow sum."""

    rng = _rng(_seed(request), 8)
    h = _Harness(env)
    await h.reset()
    count = rng.randint(9, 18)
    entries = _make_entries(
        rng, count, allow_former=False, num_ls_choices=(1, 2, 3)
    )
    await h.dispatch_entries(entries, rng, checkpoint="C-RETIRE-PREFIX")
    last = entries[-1].rob_idx
    await h.set_rob_head(
        RobIdx(last.flag, last.value + 1, 0),
        ("retired_ptr", "empty"),
        "C-RETIRE-PREFIX",
    )
    cycles = 0
    snap = None
    for _ in range(16):
        snap = await h.advance(
            ("retired_ptr", "empty", "sq_recover_stall", "redirect_ptr_valid"),
            "C-RETIRE-PREFIX",
        )
        cycles += 1
        if snap.empty == 1:
            break
    assert snap is not None
    assert snap.empty == 1
    assert cycles >= 2
    expected_flows = sum(entry.num_ls_elem for entry in entries) & 0xFF
    assert snap.retired_ptr.as_int() == expected_flows
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-PRECOMMIT-MATCH-EQUAL")
async def test_random_precommit_match_equal(env, request):
    """Random identities matched exactly by ROB head advance precommit payloads."""

    rng = _rng(_seed(request), 9)
    h = _Harness(env)
    await h.reset()
    entries = _make_entries(
        rng,
        rng.randint(2, 6),
        allow_former=False,
        num_ls_choices=(1, 2, 3),
        end_random=True,
    )
    await h.dispatch_entries(entries, rng, checkpoint="C-PRECOMMIT-MATCH")
    indices = sorted(
        rng.sample(range(len(entries)), rng.randint(1, len(entries)))
    )
    for index in indices:
        entry = entries[index]
        await h.set_rob_head(
            entry.rob_idx,
            ("precommit_ptr_valid", "retired_ptr", "empty"),
            "C-PRECOMMIT-MATCH",
        )
        matched = False
        for _ in range(4):
            snap = await h.advance(
                (
                    "precommit_ptr_valid",
                    "precommit_ptr",
                    "head_rob_idx",
                    "retired_ptr",
                    "empty",
                    "sq_recover_stall",
                ),
                "C-PRECOMMIT-MATCH",
            )
            if snap.precommit_ptr_valid == 1 and snap.head_rob_idx.as_key() == entry.rob_idx.as_key():
                assert snap.precommit_ptr.as_int() == entry.req_end_ptr.as_int()
                matched = True
        assert matched
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-PRECOMMIT-MATCH-MISMATCH")
async def test_random_precommit_match_mismatch(env, request):
    """Random flag/value/isFormer/unallocated mismatches hold precommit."""

    rng = _rng(_seed(request), 10)
    h = _Harness(env)
    kinds = ["flag", "value", "is_former", "unallocated"]
    rng.shuffle(kinds)
    for kind in kinds:
        await h.reset()
        value = rng.randint(0x10, 0x50)
        end = rng.randint(1, 0x7D)
        if kind == "unallocated":
            head = RobIdx(rng.randint(0, 1), rng.randint(0, 0xFF), rng.randint(0, 1))
        elif kind == "flag":
            entry = _lane(
                rob_value=value, rob_flag=0, rob_is_former=0, num_ls_elem=1, end=end
            )
            await h.dispatch(_request({0: entry}), checkpoint="C-PRECOMMIT-MATCH")
            head = RobIdx(1, value + rng.randint(0x10, 0x30), 0)
        elif kind == "value":
            entry = _lane(
                rob_value=value, rob_flag=0, rob_is_former=0, num_ls_elem=1, end=end
            )
            await h.dispatch(_request({0: entry}), checkpoint="C-PRECOMMIT-MATCH")
            head = RobIdx(0, value - rng.randint(1, min(8, value)), 0)
        else:
            entry = _lane(
                rob_value=value, rob_flag=0, rob_is_former=0, num_ls_elem=1, end=end
            )
            await h.dispatch(_request({0: entry}), checkpoint="C-PRECOMMIT-MATCH")
            head = RobIdx(0, value, 1)
        await h.set_rob_head(
            head, ("precommit_ptr_valid", "empty"), "C-PRECOMMIT-MATCH"
        )
        for _ in range(2):
            snap = await h.advance(
                (
                    "precommit_ptr_valid",
                    "precommit_ptr",
                    "head_rob_idx",
                    "retired_ptr",
                    "empty",
                    "sq_recover_stall",
                ),
                "C-PRECOMMIT-MATCH",
            )
            assert snap.precommit_ptr_valid == 0
            assert snap.retired_ptr.as_int() == 0
            assert snap.empty == (1 if kind == "unallocated" else 0)

    await h.reset()
    match_entry = _lane(
        rob_value=rng.randint(0x20, 0x60),
        rob_flag=rng.randint(0, 1),
        rob_is_former=rng.randint(0, 1),
        num_ls_elem=rng.choice((1, 2)),
        end=rng.randint(1, 0x7D),
    )
    await h.dispatch(_request({0: match_entry}), checkpoint="C-PRECOMMIT-MATCH")
    await h.set_rob_head(
        match_entry.rob_idx,
        ("precommit_ptr_valid", "empty"),
        "C-PRECOMMIT-MATCH",
    )
    matched = False
    for _ in range(3):
        snap = await h.advance(
            (
                "precommit_ptr_valid",
                "precommit_ptr",
                "head_rob_idx",
                "empty",
            ),
            "C-PRECOMMIT-MATCH",
        )
        if snap.precommit_ptr_valid == 1:
            assert snap.precommit_ptr.as_int() == match_entry.req_end_ptr.as_int()
            assert snap.head_rob_idx.as_key() == match_entry.rob_idx.as_key()
            matched = True
    assert matched
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-PRECOMMIT-STATE-HEAD-NO-RETIRE")
async def test_random_precommit_state_head_no_retire(env, request):
    """Random histories at exact ROB head precommit without auto-retiring it."""

    rng = _rng(_seed(request), 11)
    h = _Harness(env)
    await h.reset()
    entries = _make_entries(
        rng,
        rng.randint(2, 6),
        allow_former=False,
        num_ls_choices=(1, 2, 3),
        end_random=True,
    )
    await h.dispatch_entries(entries, rng, checkpoint="C-PRECOMMIT-STATE")
    index = rng.randint(0, len(entries) - 1)
    entry = entries[index]
    await h.set_rob_head(
        entry.rob_idx,
        ("precommit_ptr_valid", "retired_ptr", "empty"),
        "C-PRECOMMIT-STATE",
    )
    seen = False
    snap = None
    for _ in range(4):
        snap = await h.advance(
            (
                "precommit_ptr_valid",
                "precommit_ptr",
                "head_rob_idx",
                "retired_ptr",
                "empty",
                "sq_recover_stall",
            ),
            "C-PRECOMMIT-STATE",
        )
        if snap.precommit_ptr_valid == 1:
            assert snap.precommit_ptr.as_int() == entry.req_end_ptr.as_int()
            assert snap.head_rob_idx.as_key() == entry.rob_idx.as_key()
            seen = True
    assert seen and snap is not None
    expected_prefix = sum(e.num_ls_elem for e in entries[:index]) & 0xFF
    assert snap.retired_ptr.as_int() == expected_prefix
    assert snap.empty == 0

    last = entries[-1].rob_idx
    await h.set_rob_head(
        RobIdx(last.flag, last.value + 1, 0),
        ("precommit_ptr_valid", "retired_ptr", "empty"),
        "C-RETIRE-ADVANCE",
    )
    for _ in range(6):
        snap = await h.advance(
            (
                "precommit_ptr_valid",
                "retired_ptr",
                "empty",
                "sq_recover_stall",
            ),
            "C-PRECOMMIT-STATE",
        )
    assert snap is not None
    assert snap.empty == 1
    assert snap.retired_ptr.as_int() == (
        sum(e.num_ls_elem for e in entries) & 0xFF
    )
    assert snap.precommit_ptr_valid == 0
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-RESET-ASYNC-ACTIVE")
async def test_random_reset_async_active_history(env, request):
    """Random active histories reset cleanly and accept fresh random dispatch."""

    rng = _rng(_seed(request), 12)
    h = _Harness(env)
    await h.reset()
    for round_index in range(3):
        count = rng.randint(1, 8)
        entries = _make_entries(
            rng,
            count,
            allow_former=False,
            num_ls_choices=(0, 1, 2),
            end_random=True,
        )
        active = {k: entries[k] for k in range(count)}
        outcome = await h.dispatch(
            _request(active), checkpoint="C-ADMIT-ORDER"
        )
        assert [i for i, _ in outcome.accepted_lanes] == list(range(count))
        assert outcome.response.enq_ptr.as_int() == entries[-1].req_end_ptr.as_int()
        assert outcome.response.empty == 0
        for _ in range(rng.randint(0, 2)):
            await h.advance(_ADMIT_FIELDS, "C-ADMIT-ORDER")
        cleared = await h.reset()
        assert cleared.empty == 1
        assert cleared.sq_recover_stall == 0
        assert cleared.redirect_ptr_valid == 0
        assert cleared.enq_ptr.as_int() == 0
        fresh_lanes = {}
        fresh_end = 1 + rng.randrange(0, 0x7D)
        fresh_rob = 1
        for lane_index in range(8):
            fresh_end = 1 + ((fresh_end - 1 + rng.randint(1, 3)) % 0x7D)
            fresh_lanes[lane_index] = _lane(
                valid=rng.randint(0, 1),
                need_alloc=rng.randint(0, 1),
                rob_value=fresh_rob,
                rob_flag=0,
                rob_is_former=rng.randint(0, 1),
                num_ls_elem=rng.choice((0, 1, 2)),
                end=fresh_end,
            )
            fresh_rob += 1
        fresh_lanes[round_index % 8] = _lane(
            rob_value=fresh_rob,
            rob_flag=0,
            num_ls_elem=rng.choice((0, 1, 2)),
            end=fresh_end,
        )
        fresh_req = DispatchRequest.from_lanes(
            [fresh_lanes[i] for i in range(8)]
        )
        expected = [
            i
            for i, lane in enumerate(fresh_req.lanes)
            if lane.valid and lane.need_alloc
        ]
        fresh = await h.dispatch(fresh_req, checkpoint="C-ADMIT-ORDER")
        assert [i for i, _ in fresh.accepted_lanes] == expected
        assert fresh.response.enq_ptr.as_int() == fresh_req.lanes[expected[-1]].req_end_ptr.as_int()
        assert fresh.response.empty == 0
        assert fresh.response.sq_recover_stall == 0
        assert fresh.response.redirect_ptr_valid == 0
    summary = await env.finish(timeout_cycles=20, observe_cycles=0)
    assert summary["checker"]["outstanding"] == 0
    assert summary["checker"]["failed"] == 0
