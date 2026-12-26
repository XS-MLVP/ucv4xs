"""Positive and negative self-checks for the LoadUnitS0 environment.

These checks verify the interaction/comparison infrastructure itself:
the legal path passes on the real DUT, and single-error controls are
rejected at the intended checker checkpoint.  They are selftests and do not
count as functional DUT coverage.
"""

from __future__ import annotations

import pytest

from checker import CheckerError, DutCycleChecker
from env.bundle import zero_bundle_payload
from env.monitor import CycleSnapshot, snapshot_value


def _synthetic_snapshot(
    *,
    tick: int = 10,
    reset: int = 0,
    valid: dict[str, int] | None = None,
    ready: dict[str, int] | None = None,
    entrance_in: dict[str, int] | None = None,
    rob_value: dict[str, int] | None = None,
    pipe_out_valid: int = 0,
    pipe_out_entrance: int = 0,
) -> CycleSnapshot:
    valid_map = {name: 0 for name in ("unalign_tail", "replay", "fast_replay", "ldin")}
    ready_map = dict(valid_map)
    entrance_map = dict(valid_map)
    rob_map = dict(valid_map)
    if valid:
        valid_map.update(valid)
    if ready:
        ready_map.update(ready)
    if entrance_in:
        entrance_map.update(entrance_in)
    if rob_value:
        rob_map.update(rob_value)

    inputs = {
        "reset": reset,
        "unalign_tail": {
            "valid": valid_map["unalign_tail"],
            "bits": {
                "entrance": entrance_map["unalign_tail"],
                "uop_robIdx_value": rob_map["unalign_tail"],
            },
        },
        "replay": {
            "valid": valid_map["replay"],
            "bits": {
                "entrance": entrance_map["replay"],
                "uop_robIdx_value": rob_map["replay"],
            },
        },
        "fast_replay": {
            "valid": valid_map["fast_replay"],
            "bits": {
                "entrance": entrance_map["fast_replay"],
                "uop_robIdx_value": rob_map["fast_replay"],
            },
        },
        "ldin": {
            "valid": valid_map["ldin"],
            "bits": {"robIdx_value": rob_map["ldin"]},
        },
    }
    outputs = {
        "ready": ready_map,
        "pipe_out": {
            "valid": pipe_out_valid,
            "bits": {"entrance": pipe_out_entrance},
        },
    }
    return CycleSnapshot(tick=tick, inputs=inputs, outputs=outputs)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_legal_path_accept_response_snapshot_and_completion(env):
    await env.reset()
    reset_snapshot = env.last_snapshot
    assert reset_snapshot is not None
    assert snapshot_value(reset_snapshot, "outputs.pipe_out.valid") == 0
    assert env.checker.last_observation is not None
    assert env.checker.last_observation.reset is True

    unalign_payload = zero_bundle_payload(env.bundle.inputs.unalign_tail.bits)
    unalign_payload["vaddr"] = 0x40
    unalign_payload["fullva"] = 0x40
    unalign_payload["mask"] = 0x0F
    unalign_payload["uop_fuOpType"] = 0x3
    event = await env.send_lane("unalign_tail", unalign_payload)
    snapshot = env.last_snapshot
    assert snapshot is not None
    assert snapshot.tick == event.tick
    assert snapshot_value(snapshot, "inputs.unalign_tail.valid") == 1
    assert snapshot_value(snapshot, "inputs.dcache_req_ready") == 1
    assert snapshot_value(snapshot, "outputs.ready.unalign_tail") == 1
    assert snapshot_value(snapshot, "outputs.pipe_out.valid") == 1
    assert snapshot_value(snapshot, "outputs.pipe_out.bits.entrance") == 0x01
    # Same-edge snapshot includes unrelated output channels too.
    assert snapshot_value(snapshot, "outputs.tlb_req.valid") == 1
    assert snapshot_value(snapshot, "outputs.dcache_req.valid") == 1
    observation = env.checker.last_observation
    assert observation is not None
    assert observation.tick == snapshot.tick
    assert [item.source for item in observation.accepted] == ["unalign_tail"]

    ldin_payload = zero_bundle_payload(env.bundle.inputs.ldin.bits)
    ldin_payload["src_0"] = 0x1000
    ldin_payload["imm"] = 0x10
    ldin_payload["fuOpType"] = 0x2
    ldin_event = await env.send_lane("ldin", ldin_payload)
    ldin_snapshot = env.last_snapshot
    assert ldin_snapshot is not None
    assert ldin_snapshot.tick == ldin_event.tick
    assert snapshot_value(ldin_snapshot, "inputs.ldin.valid") == 1
    assert snapshot_value(ldin_snapshot, "outputs.ready.ldin") == 1
    assert snapshot_value(ldin_snapshot, "outputs.pipe_out.valid") == 1
    assert snapshot_value(ldin_snapshot, "outputs.pipe_out.bits.entrance") == 0x40

    summary = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert summary["accepted"]["unalign_tail"] == 1
    assert summary["accepted"]["ldin"] == 1
    assert summary["completed"] == summary["accepted"]
    assert summary["outstanding"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_accepts_legal_identities_and_rejects_single_errors():
    checker = DutCycleChecker()
    legal_unalign = _synthetic_snapshot(
        tick=20,
        valid={"unalign_tail": 1},
        ready={"unalign_tail": 1},
        pipe_out_valid=1,
        pipe_out_entrance=0x01,
    )
    observation = checker.observe(legal_unalign)
    assert [item.source for item in observation.accepted] == ["unalign_tail"]

    legal_replay_hi = _synthetic_snapshot(
        tick=21,
        valid={"replay": 1},
        ready={"replay": 1},
        entrance_in={"replay": 0x02},
        pipe_out_valid=1,
        pipe_out_entrance=0x02,
    )
    checker.observe(legal_replay_hi)
    legal_replay_lo = _synthetic_snapshot(
        tick=22,
        valid={"replay": 1},
        ready={"replay": 1},
        entrance_in={"replay": 0x00},
        pipe_out_valid=1,
        pipe_out_entrance=0x08,
    )
    checker.observe(legal_replay_lo)
    legal_fast = _synthetic_snapshot(
        tick=23,
        valid={"fast_replay": 1},
        ready={"fast_replay": 1},
        entrance_in={"fast_replay": 0x13},
        pipe_out_valid=1,
        pipe_out_entrance=0x17,
    )
    checker.observe(legal_fast)
    checker.assert_balanced()
    assert checker.summary()["accepted"]["replay_hi"] == 1
    assert checker.summary()["accepted"]["replay_lo"] == 1
    assert checker.summary()["accepted"]["fast_replay"] == 1

    wrong_entrance = _synthetic_snapshot(
        tick=30,
        valid={"unalign_tail": 1},
        ready={"unalign_tail": 1},
        pipe_out_valid=1,
        pipe_out_entrance=0x02,
    )
    with pytest.raises(CheckerError, match=r"pipeOut\.entrance\[unalign_tail\]"):
        DutCycleChecker().observe(wrong_entrance)

    missing_response = _synthetic_snapshot(
        tick=31,
        valid={"ldin": 1},
        ready={"ldin": 1},
        pipe_out_valid=0,
    )
    with pytest.raises(CheckerError, match="pipeOut.valid_vs_acceptance"):
        DutCycleChecker().observe(missing_response)

    extra_response = _synthetic_snapshot(
        tick=32,
        pipe_out_valid=1,
        pipe_out_entrance=0x01,
    )
    with pytest.raises(CheckerError, match="pipeOut.valid_vs_acceptance"):
        DutCycleChecker().observe(extra_response)

    reset_with_valid = _synthetic_snapshot(
        tick=33,
        reset=1,
        pipe_out_valid=1,
        pipe_out_entrance=0x01,
    )
    with pytest.raises(CheckerError, match="reset.pipeOut_valid"):
        DutCycleChecker().observe(reset_with_valid)

    multiple_accepted = _synthetic_snapshot(
        tick=34,
        valid={"unalign_tail": 1, "ldin": 1},
        ready={"unalign_tail": 1, "ldin": 1},
        pipe_out_valid=1,
        pipe_out_entrance=0x01,
    )
    with pytest.raises(CheckerError, match="multiple input lanes accepted"):
        DutCycleChecker().observe(multiple_accepted)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_driver_rejects_incomplete_payload_without_advancing_clock(env):
    await env.reset()
    snapshots_before = env.snapshot_count
    tick_before = env.processed_tick

    with pytest.raises(ValueError, match="payload shape mismatch"):
        await env.send_lane("unalign_tail", {"vaddr": 0x10})

    payload = zero_bundle_payload(env.bundle.inputs.unalign_tail.bits)
    payload["vaddr"] = 1 << 50
    with pytest.raises(ValueError, match="does not fit"):
        await env.send_lane("unalign_tail", payload)

    assert env.snapshot_count == snapshots_before
    assert env.processed_tick == tick_before
    summary = await env.finish(timeout_cycles=2)
    assert summary["outstanding"] == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_checker_failure_is_reported_once_and_cleaned_up(env, monkeypatch):
    await env.reset()
    original_observe = env.checker.observe

    def failing_observe(snapshot):
        raise CheckerError(
            f"tick {snapshot.tick}: injected single checker failure"
        )

    monkeypatch.setattr(env.checker, "observe", failing_observe)
    payload = zero_bundle_payload(env.bundle.inputs.ldin.bits)
    with pytest.raises(CheckerError, match="injected single checker failure"):
        await env.send_lane("ldin", payload)
    # Restore original checker for any teardown introspection.
    monkeypatch.setattr(env.checker, "observe", original_observe)
