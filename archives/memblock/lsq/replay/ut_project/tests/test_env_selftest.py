"""Positive and negative self-checks for the LoadQueueReplay environment.

These tests exercise the real environment fixture, cycle driver, rising-edge
monitor and protocol checker. They are marked `selftest` and `envcheck` and do
not count as DUT functional verification credit.
"""

from __future__ import annotations

from types import MappingProxyType

import pytest

from checker import LqrCheckerError, LqrEnvironmentChecker
from env.bundle import CHANNELS
from env.monitor import CycleSample


def _base_sample(env, *, cycle=0):
    """Build a synthetic CycleSample with real port sets from the environment."""
    sample = env.latest_sample
    if sample is None:
        raise AssertionError("environment has no captured sample yet")
    return sample, cycle


def _with_replay(
    sample: CycleSample,
    *,
    cycle: int,
    lane: int = 0,
    valid: int = 0,
    ready: int = 0,
    payload_overrides: dict[str, int] | None = None,
    input_overrides: dict[str, int] | None = None,
    output_overrides: dict[str, int] | None = None,
) -> CycleSample:
    inputs = dict(sample.inputs)
    outputs = dict(sample.outputs)
    inputs[f"io_replay_{lane}_ready"] = ready
    outputs[f"io_replay_{lane}_valid"] = valid
    for name, value in (payload_overrides or {}).items():
        outputs[name] = value
    for name, value in (input_overrides or {}).items():
        inputs[name] = value
    for name, value in (output_overrides or {}).items():
        outputs[name] = value
    return CycleSample(
        cycle=cycle,
        inputs=MappingProxyType(inputs),
        outputs=MappingProxyType(outputs),
    )


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_env_fixture_lifecycle_and_cycle_sampling(env):
    assert env.cycle == 0
    assert env.latest_sample is None
    assert env.execution.reactor is not None
    assert env.monitor._subscription is not None
    assert len(env.bound.discovered) == 560
    assert len(env.checker.samples) == 0

    reset_sample = await env.reset(high_cycles=2, low_cycles=1)
    assert reset_sample is not None
    assert reset_sample.cycle == 2
    assert env.cycle == 3
    assert len(env.checker.samples) == 3
    assert env.checker.finish().reset_cycles == 2
    assert reset_sample.input("reset") == 0
    assert reset_sample.inputs["reset"] == 0
    assert reset_sample.outputs["io_replay_0_valid"] == 0
    assert reset_sample.outputs["io_replay_1_valid"] == 0
    assert reset_sample.outputs["io_replay_2_valid"] == 0
    assert reset_sample.outputs["io_lqFull"] == 0
    assert len(reset_sample.inputs) == 414
    assert len(reset_sample.outputs) == 146

    env.set_inputs(
        io_alloc_0_valid=1,
        io_alloc_0_bits_robIdx_value=0x12,
        io_alloc_0_bits_lqIdx_value=0x05,
    )
    step_sample = await env.step(1)
    assert step_sample is not None
    assert step_sample.cycle == 3
    assert step_sample.input("io_alloc_0_valid") == 1
    assert step_sample.input("io_alloc_0_bits_robIdx_value") == 0x12
    assert step_sample.input("io_alloc_0_bits_lqIdx_value") == 0x05
    assert len(env.checker.samples) == 4

    # finish only advances the explicitly requested observation window and does
    # not assert reset, synthesize responses or clear obligations.
    env.clear_inputs()
    summary = await env.finish(observe_cycles=2)
    assert summary["observation_cycles"] == 2
    assert summary["cycles"] == 6
    assert summary["reset_cycles"] == 2
    assert env.latest_sample.input("reset") == 0
    assert env.latest_sample.cycle == 5


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_env_driver_state_and_ownership_controls(env):
    await env.reset(high_cycles=1, low_cycles=1)
    valid_state = dict(env.state())
    assert len(valid_state) == 412

    # Missing and extra keys are rejected before any pin write.
    partial = dict(valid_state)
    partial.pop("io_enq_0_valid")
    with pytest.raises(ValueError, match="shape mismatch"):
        env.cycle_driver.normalize_state(partial)
    extra = dict(valid_state)
    extra["io_lqFull"] = 1
    with pytest.raises(ValueError, match="shape mismatch"):
        env.cycle_driver.normalize_state(extra)

    # Width/range validation rejects an out-of-range value.
    out_of_range = dict(valid_state)
    out_of_range["io_alloc_0_bits_robIdx_value"] = 1 << 8
    with pytest.raises(ValueError, match="out of range"):
        env.cycle_driver.normalize_state(out_of_range)

    # Unknown, non-driver and monitor-owned ports are rejected by the env API.
    with pytest.raises(KeyError):
        env.set_inputs(io_lqFull=1)
    with pytest.raises(KeyError):
        env.set_inputs(no_such_port=1)
    with pytest.raises(ValueError):
        env.set_channel("replay_0", {"io_replay_0_valid": 1})
    with pytest.raises(ValueError):
        env.set_channel("clock", {"clock": 1})
    with pytest.raises(ValueError):
        env.set_channel("enq_0", {"io_enq_0_valid": 1})
    with pytest.raises(KeyError):
        env.set_channel("enq_0", {"io_lqFull": 1})

    # A complete legal channel mapping is accepted and reaches the snapshot.
    enq_ports = next(c for c in CHANNELS if c.name == "enq_0").ports
    mapping = {spec.port: 0 for spec in enq_ports}
    mapping["io_enq_0_valid"] = 1
    mapping["io_enq_0_bits_vaddr"] = 0x1234
    env.set_channel("enq_0", mapping)
    sample = await env.step(1)
    assert sample.input("io_enq_0_valid") == 1
    assert sample.input("io_enq_0_bits_vaddr") == 0x1234

    # A failed set_inputs leaves the previous state untouched.
    before = dict(env.state())
    with pytest.raises(ValueError, match="out of range"):
        env.set_inputs(io_enq_0_bits_vaddr=1 << 50)
    assert dict(env.state()) == before


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_checker_positive_controls_hold_fire_and_redirect_exemption(env):
    await env.reset(high_cycles=1, low_cycles=1)
    base = env.latest_sample
    checker = LqrEnvironmentChecker(check_hold=True)

    first = _with_replay(
        base,
        cycle=0,
        lane=0,
        valid=1,
        ready=0,
        payload_overrides={
            "io_replay_0_bits_vaddr": 0x55,
            "io_replay_0_bits_replayQueueIdx": 7,
        },
    )
    second = _with_replay(
        first,
        cycle=1,
        lane=0,
        valid=1,
        ready=0,
        payload_overrides={
            "io_replay_0_bits_vaddr": 0x55,
            "io_replay_0_bits_replayQueueIdx": 7,
        },
    )
    checker.observe(first)
    checker.observe(second)
    assert checker.finish().cycles == 2
    assert checker.finish().fires == 0

    fired = _with_replay(second, cycle=2, lane=0, valid=1, ready=1)
    checker.observe(fired)
    assert checker.finish().fires == 1
    assert checker.finish().fires_by_lane[0] == 1
    assert checker.latest().fires() == (0,)

    # Redirect cancels s1 and is an allowed reason for valid/payload change.
    redirected = _with_replay(
        fired,
        cycle=3,
        lane=0,
        valid=0,
        ready=0,
        input_overrides={"io_redirect_valid": 1},
    )
    checker.observe(redirected)
    assert checker.finish().cycles == 4


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_checker_detects_payload_change_under_backpressure(env):
    await env.reset(high_cycles=1, low_cycles=1)
    base = env.latest_sample
    checker = LqrEnvironmentChecker(check_hold=True)
    first = _with_replay(
        base,
        cycle=0,
        lane=1,
        valid=1,
        ready=0,
        payload_overrides={"io_replay_1_bits_vaddr": 0xAA},
    )
    checker.observe(first)
    changed = _with_replay(
        first,
        cycle=1,
        lane=1,
        valid=1,
        ready=0,
        payload_overrides={"io_replay_1_bits_vaddr": 0xAB},
    )
    with pytest.raises(LqrCheckerError, match="changed under backpressure"):
        checker.observe(changed)


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_checker_detects_dropped_valid_under_backpressure(env):
    await env.reset(high_cycles=1, low_cycles=1)
    base = env.latest_sample
    checker = LqrEnvironmentChecker(check_hold=True)
    first = _with_replay(base, cycle=0, lane=2, valid=1, ready=0)
    checker.observe(first)
    dropped = _with_replay(first, cycle=1, lane=2, valid=0, ready=0)
    with pytest.raises(LqrCheckerError, match="dropped valid under backpressure"):
        checker.observe(dropped)


@pytest.mark.envcheck
@pytest.mark.selftest
async def test_checker_detects_incomplete_snapshot(env):
    await env.reset(high_cycles=1, low_cycles=1)
    base = env.latest_sample
    checker = LqrEnvironmentChecker()

    short_outputs = dict(base.outputs)
    short_outputs.pop("io_lqFull")
    short = CycleSample(
        cycle=0,
        inputs=base.inputs,
        outputs=MappingProxyType(short_outputs),
    )
    with pytest.raises(LqrCheckerError, match="output snapshot has 145 ports"):
        checker.observe(short)

    # Keep the port count but omit a required replay payload field.
    substituted = dict(base.outputs)
    substituted.pop("io_replay_0_bits_vaddr")
    substituted["unexpected_output"] = 0
    missing_payload = CycleSample(
        cycle=1,
        inputs=base.inputs,
        outputs=MappingProxyType(substituted),
    )
    with pytest.raises(LqrCheckerError, match="missing 'io_replay_0_bits_vaddr'"):
        checker.observe(missing_payload)

    short_inputs = dict(base.inputs)
    short_inputs.pop("io_enq_0_valid")
    missing_input = CycleSample(
        cycle=2,
        inputs=MappingProxyType(short_inputs),
        outputs=base.outputs,
    )
    with pytest.raises(LqrCheckerError, match="input snapshot has 413 ports"):
        checker.observe(missing_input)
