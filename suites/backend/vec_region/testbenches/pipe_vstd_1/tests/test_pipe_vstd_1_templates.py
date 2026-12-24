"""Real-DUT tests for the two remaining active flow-control scenarios.

The verification specification
(``ut_project/docs/spec/verification/IssuePipeVstd_1.md``) declares 23 ``active``
scenarios.  ``tests/test_api_functional.py`` provides the real entry point for 21
of them; this module implements the last two, which exercise the confirmed
cancel paths:

* ``S-FLUSH-SAME``  (requirement ``R-FLUSH-FILTER``, checkpoint ``CK-FLUSH``)
* ``S-RESP-IS0FAIL`` (requirement ``R-RESP-IS0FAIL``, checkpoint ``CK-RESP-FAIL``)

The expected survive/discard outcome is derived from the confirmed P-PIPE /
P-RESP text, never from the DUT outputs or the RTL body:

* flush same-entry: ``valid & level & same robIdx flag/value & matching
  isFormer`` discards exactly the matching in-flight item; callers here keep
  every non-target item older than the flush point so the deferred ROB-wrap
  branch (O-FLUSH-WRAP) cannot decide the result.
* is0 read-fail: ``RdFail & LdCancel`` (``WtFail`` has no fan-out) drives the
  combinational failure response and suppresses that item's is0->is1 advance;
  the three paired controls (only RdFail, only LdCancel, neither) must not fail.

Every test runs the compiled native DUT through the environment transaction
chain (single driver, same-edge monitor, independent checker).  Deferred
scenarios (``S-FLUSH-WRAP``, ``S-BYPASS-ALIAS``) and out-of-domain scenarios
(``S-OOD-*``) intentionally get no test here.
"""

import pytest

from suites.backend.vec_region.testbenches.pipe_vstd_1.env import (
    FlushSpec,
    IDLE_FRAME,
    InputFrame,
    Is0Ctrl,
    flush_same_entry_hit,
    is0_failure,
    minimal_legal_uop,
)

TEMPLATE_TRACEABILITY = {
    "S-FLUSH-SAME": {
        "requirement": "R-FLUSH-FILTER",
        "checkpoint": "CK-FLUSH",
        "status": "implemented",
    },
    "S-RESP-IS0FAIL": {
        "requirement": "R-RESP-IS0FAIL",
        "checkpoint": "CK-RESP-FAIL",
        "status": "implemented",
    },
}


def _uop(value, **overrides):
    overrides.setdefault("robIdx_flag", 0)
    overrides.setdefault("robIdx_isFormer", 0)
    overrides.setdefault("fuType", 0x00020000)
    overrides.setdefault("latency", 0)
    return minimal_legal_uop(robIdx_value=value, **overrides)


# ---------------------------------------------------------------------------
# S-FLUSH-SAME: same-entry hit is discarded, older different items survive
# ---------------------------------------------------------------------------
FLUSH_TARGET_VALUE = 0x40
FLUSH_LEVEL = 1
FLUSH_EDGE = 5
KEEPER_LOW_VALUE = 0x30
KEEPER_HIGH_VALUE = 0x31

FLUSH_BOUNDARY_PLAN = {
    "ingress": {"target_edge": 5, "keeper_edges": (3, 4)},
    "is0_to_is1": {"target_edge": 4, "keeper_edges": (2, 3)},
    "is1_to_is2": {"target_edge": 3, "keeper_edges": (2, 4)},
    "is2_to_ex0": {"target_edge": 2, "keeper_edges": (3, 4)},
}


def _same_entry_flush(target):
    return FlushSpec(
        valid=1,
        level=FLUSH_LEVEL,
        robIdx_flag=target.robIdx_flag,
        robIdx_value=target.robIdx_value,
        robIdx_isFormer=target.robIdx_isFormer,
    )


def _flush_experiment(boundary):
    plan = FLUSH_BOUNDARY_PLAN[boundary]
    target = _uop(FLUSH_TARGET_VALUE, opcode=0x540)
    keepers = [
        _uop(KEEPER_LOW_VALUE, opcode=0x530),
        _uop(KEEPER_HIGH_VALUE, opcode=0x531),
    ]
    offers = {
        plan["keeper_edges"][0]: InputFrame(uop=keepers[0]),
        plan["keeper_edges"][1]: InputFrame(uop=keepers[1]),
        plan["target_edge"]: InputFrame(uop=target),
    }
    flush = _same_entry_flush(target)
    frames = []
    for edge in range(FLUSH_EDGE + 1):
        frame = offers.get(edge, IDLE_FRAME)
        if edge == FLUSH_EDGE:
            frame = frame.with_context(flush=flush)
        frames.append(frame)
    return frames, target, keepers, flush


def _assert_target_stage(env, boundary, target):
    stage = {
        "ingress": None,
        "is0_to_is1": "is0",
        "is1_to_is2": "is1",
        "is2_to_ex0": "is2",
    }[boundary]
    for name in ("is0", "is1", "is2"):
        entry = getattr(env.checker, name)
        actual = None if entry is None else entry.uop.uid
        if name == stage:
            assert actual == target.uid, (
                f"{boundary}: flush-edge stage {name} held {actual} but expected {target.uid}"
            )
        else:
            assert actual != target.uid, (
                f"{boundary}: target unexpectedly also present in {name}"
            )


@pytest.mark.scenario("S-FLUSH-SAME")
@pytest.mark.parametrize("boundary", sorted(FLUSH_BOUNDARY_PLAN))
async def test_flush_same_target_dropped_others_survive(pipe_vstd_1__env, boundary):
    env = pipe_vstd_1__env
    frames, target, keepers, flush = _flush_experiment(boundary)

    assert flush_same_entry_hit(flush, target) is True
    for keeper in keepers:
        assert flush_same_entry_hit(flush, keeper) is False

    snapshots = []
    for edge, frame in enumerate(frames):
        if edge == FLUSH_EDGE:
            _assert_target_stage(env, boundary, target)
        snapshots.append(await env.step(frame))
    assert snapshots[FLUSH_EDGE].ex0_valid == 0, (
        f"{boundary}: target flush must not allow an ex0 completion on the flush edge"
    )

    for _ in range(12):
        if not env.pending:
            break
        snapshots.append(await env.step(IDLE_FRAME))
    for _ in range(3):
        snapshots.append(await env.step(IDLE_FRAME))

    completed = [snapshot.ex0_uid for snapshot in snapshots if snapshot.ex0_valid]
    assert target.uid not in completed, f"{boundary}: flushed target reappeared at ex0"
    for keeper in keepers:
        assert completed.count(keeper.uid) == 1, (
            f"{boundary}: keeper robIdx_value=0x{keeper.robIdx_value:x} did not survive exactly once"
        )

    counts = env.finish()
    assert counts["offered"] == 3
    assert counts["completed"] == 2
    expected_accepted = 2 if boundary == "ingress" else 3
    assert counts["accepted"] == expected_accepted, (
        f"{boundary}: accepted={counts['accepted']} expected={expected_accepted}"
    )
    dropped = [entry.uop.uid for entry in env.checker.dropped]
    assert dropped == [target.uid], f"{boundary}: dropped={dropped} expected=[{target.uid}]"


# ---------------------------------------------------------------------------
# S-RESP-IS0FAIL: only the RdFail & LdCancel pair fails and suppresses advance
# ---------------------------------------------------------------------------
FAIL_VICTIM_VALUE = 0x50
FAIL_FOLLOWER_VALUE = 0x51

FAIL_GROUPS = {
    "both": Is0Ctrl(rd_fail=1, ld_cancel=1),
    "only_rd": Is0Ctrl(rd_fail=1, ld_cancel=0),
    "only_cancel": Is0Ctrl(rd_fail=0, ld_cancel=1),
    "neither": Is0Ctrl(rd_fail=0, ld_cancel=0),
}


@pytest.mark.scenario("S-RESP-IS0FAIL")
@pytest.mark.parametrize("group", sorted(FAIL_GROUPS))
async def test_is0_readfail_and_ldcancel_fail_suppresses_advance(pipe_vstd_1__env, group):
    env = pipe_vstd_1__env
    ctrl = FAIL_GROUPS[group]
    expected_fail = 1 if is0_failure(ctrl) else 0
    victim = _uop(FAIL_VICTIM_VALUE, opcode=0x501)
    follower = _uop(FAIL_FOLLOWER_VALUE, opcode=0x502)

    await env.offer(victim)
    snapshots = [await env.step(InputFrame(uop=follower, is0_ctrl=ctrl))]
    assert snapshots[-1].is0_resp["fail"] == expected_fail, (
        f"{group}: out_is0Resp_fail={snapshots[-1].is0_resp['fail']} expected={expected_fail}"
    )
    assert snapshots[-1].is0_resp["success"] == 0

    for _ in range(12):
        if not env.pending:
            break
        snapshots.append(await env.step(IDLE_FRAME))
    for _ in range(3):
        snapshots.append(await env.step(IDLE_FRAME))

    assert sum(snapshot.is0_resp["fail"] for snapshot in snapshots) == expected_fail, (
        f"{group}: unexpected extra is0 failure pulse"
    )
    for snapshot in snapshots:
        assert snapshot.is0_resp["success"] == 0
        assert snapshot.is1_resp["fail"] == 0

    completed = [snapshot.ex0_uid for snapshot in snapshots if snapshot.ex0_valid]
    counts = env.finish()
    if expected_fail:
        assert victim.uid not in completed, f"{group}: failed is0 item reappeared at ex0"
        assert completed.count(follower.uid) == 1
        assert counts == {"offered": 2, "accepted": 2, "completed": 1}
        assert [entry.uop.uid for entry in env.checker.dropped] == [victim.uid]
    else:
        assert completed.count(victim.uid) == 1
        assert completed.count(follower.uid) == 1
        assert counts == {"offered": 2, "accepted": 2, "completed": 2}
        assert env.checker.dropped == []
