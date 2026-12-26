"""Positive and single-error self-checks for the LoadUnitS1 environment.

Every test is marked selftest + envcheck: these checks exercise the sampling,
comparison and completion chain itself and never grant DUT functional credit.
Negative controls must fail at the intended check point (ScoreboardMismatch,
InputShapeError, duplicate-uid error, outstanding-obligation finish error)
rather than being masked by a setup error.
"""

from __future__ import annotations

from types import MappingProxyType

import pytest
from toffee import ScoreboardMismatch

from checker import CycleExpectation, LoadUnitS1Checker
from env.driver import InputShapeError
from env.monitor import PortSnapshot


def _legal_inputs(env):
    values = env.idle_inputs()
    values["io_pipeIn_valid"] = 1
    values["io_pipeIn_bits_noQuery"] = 1
    values["io_pipeIn_bits_vaddr"] = 0x1000
    values["io_pipeIn_bits_paddr"] = 0xAB000
    values["io_tlbResp_valid"] = 1
    return values


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_and_single_cycle_sampling(env):
    """Positive control: reset, one legal cycle, snapshot and checker pass."""

    reset = await env.reset()
    assert reset["asserted"]["reset"] == 1
    assert reset["released"]["reset"] == 0
    assert reset["asserted"]["io_pipeOut_valid"] == 0
    assert reset["released"]["io_pipeOut_valid"] == 0
    assert len(reset["edges"]) == 1

    snapshot = await env.step(_legal_inputs(env))
    assert snapshot.phase == "RISING_STABLE"
    assert snapshot.kind == "CLOCK_RISE"
    assert len(snapshot) == 267
    assert snapshot.has_unknown is False
    assert snapshot["io_pipeOut_valid"] == 1
    assert snapshot["io_pipeOut_bits_paddr"] == 0xAB000
    assert snapshot["io_pipeOut_bits_vaddr"] == 0x1000
    assert snapshot["io_dataPathMeta_valid"] == 1
    assert snapshot["io_uncacheForwardKill"] == 0
    assert snapshot["io_dcacheKill"] == 0

    # Snapshot is immutable: callers cannot mutate the captured view.
    with pytest.raises(TypeError):
        snapshot.ports["io_pipeOut_valid"] = 0

    env.check_cycle(
        CycleExpectation(
            uid=0,
            ports={
                "io_pipeOut_valid": 1,
                "io_pipeOut_bits_paddr": 0xAB000,
                "io_dataPathMeta_valid": 1,
                "io_uncacheForwardKill": 0,
            },
            offered=True,
            cancelled=False,
            completed=True,
        ),
        snapshot,
    )
    tick_before_finish = env.backend.tick
    status = await env.finish()
    assert status.cycles_checked == 1
    assert status.offered == 1
    assert status.accepted == 1
    assert status.completed == 1
    assert status.cancelled == 0
    assert status.outstanding == ()
    assert env.backend.tick == tick_before_finish


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_idle_hold_and_cancelled_obligation(env):
    """Positive control: idle payload hold and a redirect-killed cycle."""

    await env.reset()
    first = await env.step(_legal_inputs(env))
    assert first["io_pipeOut_valid"] == 1
    assert first["io_pipeOut_bits_paddr"] == 0xAB000
    env.check_cycle(
        CycleExpectation(
            uid=10,
            ports={
                "io_pipeOut_valid": 1,
                "io_pipeOut_bits_paddr": 0xAB000,
            },
            offered=True,
            completed=True,
        ),
        first,
    )

    idle = env.idle_inputs()
    second = await env.step(idle)
    assert second["io_pipeOut_valid"] == 0
    assert second["io_pipeOut_bits_paddr"] == 0xAB000
    assert second["io_dataPathMeta_valid"] == 0
    assert second["io_uncacheForwardKill"] == 1
    env.check_cycle(
        CycleExpectation(
            uid=11,
            ports={
                "io_pipeOut_valid": 0,
                "io_pipeOut_bits_paddr": 0xAB000,
                "io_dataPathMeta_valid": 0,
                "io_uncacheForwardKill": 1,
            },
            offered=False,
            completed=False,
        ),
        second,
    )

    killed = env.idle_inputs()
    killed["io_pipeIn_valid"] = 1
    killed["io_pipeIn_bits_noQuery"] = 1
    killed["io_redirect_valid"] = 1
    killed["io_redirect_bits_level"] = 1
    killed["io_redirect_bits_robIdx_flag"] = 0
    killed["io_redirect_bits_robIdx_value"] = 0
    killed["io_redirect_bits_robIdx_isFormer"] = 0
    killed["io_pipeIn_bits_uop_robIdx_flag"] = 0
    killed["io_pipeIn_bits_uop_robIdx_value"] = 0
    killed["io_pipeIn_bits_uop_robIdx_isFormer"] = 0
    killed["io_tlbResp_valid"] = 1
    third = await env.step(killed)
    assert third["io_pipeOut_valid"] == 0
    assert third["io_dataPathMeta_valid"] == 0
    assert third["io_uncacheForwardKill"] == 1
    assert third["io_dcacheKill"] == 1
    env.check_cycle(
        CycleExpectation(
            uid=12,
            ports={
                "io_pipeOut_valid": 0,
                "io_dataPathMeta_valid": 0,
                "io_uncacheForwardKill": 1,
                "io_dcacheKill": 1,
            },
            offered=True,
            cancelled=True,
            completed=False,
        ),
        third,
    )
    status = await env.finish()
    assert status.offered == 2
    assert status.accepted == 1
    assert status.cancelled == 1
    assert status.completed == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_checker_detects_wrong_expected_field(env):
    """Single-error control: one wrong expected field fails at check_cycle."""

    await env.reset()
    snapshot = await env.step(_legal_inputs(env))
    wrong = CycleExpectation(
        uid=20,
        ports={
            "io_pipeOut_valid": 1,
            "io_pipeOut_bits_paddr": 0xAB001,
        },
        offered=True,
        completed=True,
    )
    with pytest.raises(ScoreboardMismatch) as excinfo:
        env.check_cycle(wrong, snapshot)
    message = str(excinfo.value)
    assert "io_pipeOut_bits_paddr" in message
    # The failed comparison did not advance the obligation ledger.
    status = await env.finish()
    assert status.cycles_checked == 0
    assert status.accepted == 0


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_checker_rejects_duplicate_uid_and_unexpected_response(env):
    """Single-error controls: duplicate identity and phantom completion."""

    await env.reset()
    snapshot = await env.step(_legal_inputs(env))
    ok = CycleExpectation(
        uid=30,
        ports={"io_pipeOut_valid": 1},
        offered=True,
        completed=True,
    )
    env.check_cycle(ok, snapshot)
    with pytest.raises(ValueError, match="duplicate cycle uid 30"):
        env.check_cycle(ok, snapshot)

    # Actual snapshot has pipeOutValid=1, but this expectation claims no offer
    # and no completion: the unexpected response is rejected at check_cycle.
    phantom = CycleExpectation(uid=31, ports={}, offered=False, completed=False)
    with pytest.raises(ScoreboardMismatch) as excinfo:
        env.check_cycle(phantom, snapshot)
    assert "io_pipeOut_valid" in str(excinfo.value)

    with pytest.raises(ValueError, match="completion requires an offered cycle"):
        CycleExpectation(uid=32, ports={}, offered=False, completed=True)
    with pytest.raises(ValueError, match="cancelled cycle cannot complete"):
        CycleExpectation(
            uid=33, ports={}, offered=True, cancelled=True, completed=True
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_checker_finish_rejects_outstanding_obligation():
    """Single-error control: accepted-but-not-completed blocks finish."""

    checker = LoadUnitS1Checker("standalone.checker")
    snapshot = PortSnapshot(
        tick=7,
        phase="RISING_STABLE",
        kind="CLOCK_RISE",
        ports=MappingProxyType({"io_pipeOut_valid": 0}),
    )
    checker.check_cycle(
        CycleExpectation(
            uid=40,
            ports={"io_pipeOut_valid": 0},
            offered=True,
            cancelled=False,
            completed=False,
        ),
        snapshot,
    )
    with pytest.raises(AssertionError) as excinfo:
        checker.finish()
    message = str(excinfo.value)
    assert "outstanding accepted cycles" in message
    assert "accepted=1 != completed=0" in message


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_driver_rejects_bad_shapes_and_output_drive(env):
    """Single-error controls: missing/extra/out-of-range inputs and output drive."""

    await env.reset()
    before = env.sample_now()
    missing = env.idle_inputs()
    missing.pop("io_pipeIn_valid")
    with pytest.raises(InputShapeError, match="missing="):
        await env.step(missing)
    extra = env.idle_inputs()
    extra["io_bogus_port"] = 0
    with pytest.raises(InputShapeError, match="extra="):
        await env.step(extra)
    wide = env.idle_inputs()
    wide["io_pipeIn_bits_vaddr"] = 1 << 50
    with pytest.raises(InputShapeError, match="does not fit"):
        await env.step(wide)
    wrong_type = env.idle_inputs()
    wrong_type["io_pipeIn_valid"] = "1"
    with pytest.raises(InputShapeError, match="must be an integer"):
        await env.step(wrong_type)
    after = env.sample_now()
    assert after.tick == before.tick
    assert dict(after.ports) == dict(before.ports)

    output_ports = {port: 0 for port in env.bundles.ports("pipe_out")}
    with pytest.raises(ValueError, match="DUT output"):
        env.bundles["pipe_out"].drive(output_ports)

    ownership = env.bundles.ownership
    assert ownership.owner_of("clock") == env.CLOCK_OWNER
    assert ownership.owner_of("io_pipeIn_valid") == env.DRIVER_OWNER
    assert ownership.owner_of("io_pipeOut_valid") == env.MONITOR_OWNER


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_finish_never_advances_or_clears_debt(env):
    """Finish only checks obligations; it must not advance or reset the DUT."""

    await env.reset()
    tick = env.backend.tick
    before = env.sample_now()
    status = await env.finish()
    assert status.cycles_checked == 0
    assert env.backend.tick == tick
    after = env.sample_now()
    assert dict(after.ports) == dict(before.ports)
    with pytest.raises(ValueError, match="never advances"):
        await env.finish(observe_cycles=2)
