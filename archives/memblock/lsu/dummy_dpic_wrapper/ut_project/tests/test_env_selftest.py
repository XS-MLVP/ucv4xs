"""Environment fixture positive and single-error self-checks.

These tests verify the environment interaction chain (bundle binding, unique
driver, rising-edge full-input snapshot, Scoreboard comparison, obligation
accounting and observation-boundary errors). They are @pytest.mark.envcheck +
selftest and do not count as DUT functional coverage or DPI-call proof.
"""

from dataclasses import replace
from types import SimpleNamespace

import pytest
from toffee import Bundle, Execution, ScoreboardMismatch, XCommClockBackend

from checker import EnvironmentChainChecker
from env import (
    DpiObservationUnavailable,
    EnvironmentObligationError,
    LrScEventEnv,
)
from env.bundle import bind_dut_ports
from env.driver import REQUEST_PORT_NAMES, LrScRequestDriver
from env.monitor import observation_from_transfer
from transactions import InputEdgeObservation, LrScRequest


def _good_observation(**overrides):
    values = dict(
        tick=2,
        phase="RISING_STABLE",
        clock=1,
        reset=0,
        io_valid=1,
        io_bits_valid=1,
        io_bits_success=1,
        io_bits_coreid=0x01,
    )
    values.update(overrides)
    return InputEdgeObservation(**values)


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_fixture_positive_sequence(env):
    """Legal sequence: drive, snapshot each rising edge, compare and finish."""
    first = await env.offer(
        io_valid=1, io_bits_valid=1, io_bits_success=1, io_bits_coreid=0x01
    )
    second = await env.offer(
        io_valid=1,
        io_bits_valid=0,
        io_bits_success=0,
        io_bits_coreid=0xFF,
        reset=1,
    )
    third = await env.offer(
        io_valid=0, io_bits_valid=0, io_bits_success=0, io_bits_coreid=0x00
    )
    assert first.tick < second.tick < third.tick
    assert [edge.tick for edge in env.history] == [
        first.tick,
        second.tick,
        third.tick,
    ]
    for edge in env.history:
        assert edge.phase == "RISING_STABLE"
        assert edge.clock == 1
    assert first.pin_values() == {
        "clock": 1,
        "reset": 0,
        "io_valid": 1,
        "io_bits_valid": 1,
        "io_bits_success": 1,
        "io_bits_coreid": 0x01,
    }
    assert second.pin_values() == {
        "clock": 1,
        "reset": 1,
        "io_valid": 1,
        "io_bits_valid": 0,
        "io_bits_success": 0,
        "io_bits_coreid": 0xFF,
    }
    assert third.pin_values() == {
        "clock": 1,
        "reset": 1,
        "io_valid": 0,
        "io_bits_valid": 0,
        "io_bits_success": 0,
        "io_bits_coreid": 0x00,
    }
    summary = await env.finish()
    assert summary["submitted"] == 3
    assert summary["observed"] == 3
    assert summary["checked"] == 3
    assert summary["dpi_observation_available"] is False


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_positive_payload_boundaries(env):
    """All success/coreid boundary pins round-trip through driver and monitor."""
    coreids = (0x00, 0x01, 0x7F, 0x80, 0xFF)
    count = 0
    for success in (0, 1):
        for coreid in coreids:
            request = LrScRequest(
                io_valid=1,
                io_bits_valid=1,
                io_bits_success=success,
                io_bits_coreid=coreid,
            )
            observation = await env.offer(request)
            assert observation.phase == "RISING_STABLE"
            assert observation.clock == 1
            assert observation.io_valid == 1
            assert observation.io_bits_valid == 1
            assert observation.io_bits_success == success
            assert observation.io_bits_coreid == coreid
            count += 1
    assert count == 10
    assert len(env.history) == 10
    summary = await env.finish()
    assert summary["submitted"] == 10
    assert summary["observed"] == 10
    assert summary["checked"] == 10


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_dpi_observation_boundary_is_explicit(env):
    """The unavailable DPI observation path raises, never reports fake zero."""
    assert env.dpi_observation_available is False
    with pytest.raises(DpiObservationUnavailable, match="DIFFTEST"):
        env.require_dpi_observation()
    summary = await env.finish()
    assert summary["submitted"] == 0
    assert summary["observed"] == 0
    assert summary["dpi_observation_available"] is False


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_manual_lifecycle_releases_cleanly(native_dut):
    """Explicit env start/close releases components and rejects reuse."""
    sim = LrScEventEnv(native_dut)
    await sim.start()
    observation = await sim.offer(
        io_valid=1, io_bits_valid=1, io_bits_success=0, io_bits_coreid=0x42
    )
    assert observation.io_bits_coreid == 0x42
    summary = await sim.finish()
    assert summary["checked"] == 1
    await sim.aclose()
    await sim.aclose()
    with pytest.raises(RuntimeError, match="closed"):
        await sim.start()


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_lost_observation_is_reported_without_clearing(env, monkeypatch):
    """A missing monitor observation must fail finish, not silently clear debt."""

    async def lost_observation():
        raise RuntimeError("simulated lost observation")

    monkeypatch.setattr(env.monitor, "recv_edge", lost_observation)
    with pytest.raises(RuntimeError, match="simulated lost observation"):
        await env.offer(
            io_valid=1, io_bits_valid=1, io_bits_success=1, io_bits_coreid=0x09
        )
    with pytest.raises(EnvironmentObligationError, match="remain"):
        await env.finish()
    assert env.history == ()


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_single_error_controls():
    """Checker must accept the legal edge and reject one-error variants."""
    good = _good_observation()
    expected = good.pin_values()

    positive = EnvironmentChainChecker()
    positive.check_edge(expected, good)
    assert positive.checked == 1
    assert positive.scoreboard.status.passed == 1
    assert positive.scoreboard.status.failed == 0

    wrong_value = EnvironmentChainChecker()
    with pytest.raises(ScoreboardMismatch):
        wrong_value.check_edge(expected, replace(good, io_bits_coreid=0x02))
    assert wrong_value.scoreboard.status.failed == 1
    assert wrong_value.checked == 0

    wrong_phase = EnvironmentChainChecker()
    with pytest.raises(AssertionError, match="RISING_STABLE"):
        wrong_phase.check_edge(expected, replace(good, phase="FALLING_STABLE"))
    assert wrong_phase.scoreboard.status.checked == 0
    assert wrong_phase.checked == 0

    wrong_clock = EnvironmentChainChecker()
    with pytest.raises(AssertionError, match="clock=1"):
        wrong_clock.check_edge({**expected, "clock": 0}, replace(good, clock=0))

    stale_tick = EnvironmentChainChecker()
    stale_tick.check_edge(expected, good)
    with pytest.raises(AssertionError, match="strictly increase"):
        stale_tick.check_edge(expected, replace(good, tick=good.tick))
    assert stale_tick.checked == 1

    bad_shape = EnvironmentChainChecker()
    with pytest.raises(ValueError, match="expected edge shape"):
        bad_shape.check_edge(
            {key: value for key, value in expected.items() if key != "clock"},
            good,
        )


@pytest.mark.selftest
@pytest.mark.envcheck
def test_monitor_snapshot_shape_error_control():
    """A malformed immutable monitor snapshot must be rejected at decode."""
    transfer = SimpleNamespace(
        value={"clock": object()},
        event=SimpleNamespace(phase="RISING_STABLE", tick=2),
    )
    with pytest.raises(ValueError, match="snapshot shape mismatch"):
        observation_from_transfer(transfer)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_request_validation_single_error_controls():
    """Legal encodings normalize while out-of-domain fields are rejected."""
    with pytest.raises(ValueError, match="io_bits_coreid"):
        LrScRequest(
            io_valid=1, io_bits_valid=1, io_bits_success=1, io_bits_coreid=0x100
        )
    with pytest.raises(TypeError, match="8-bit integer"):
        LrScRequest(
            io_valid=1, io_bits_valid=1, io_bits_success=1, io_bits_coreid=True
        )
    with pytest.raises(ValueError, match="io_valid"):
        LrScRequest(
            io_valid=2, io_bits_valid=1, io_bits_success=1, io_bits_coreid=0x01
        )
    request = LrScRequest(
        io_valid=True,
        io_bits_valid=False,
        io_bits_success=True,
        io_bits_coreid=0xFF,
    )
    assert request.pin_values() == {
        "io_valid": 1,
        "io_bits_valid": 0,
        "io_bits_success": 1,
        "io_bits_coreid": 0xFF,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_duplicate_driver_claim_rejected_by_execution(native_dut):
    """Two drivers claiming the same real ports fail at Execution boundary."""
    ports = bind_dut_ports(native_dut)
    request_ports = Bundle({name: ports[name] for name in REQUEST_PORT_NAMES})
    driver_a = LrScRequestDriver(ports["clock"], request_ports)
    driver_b = LrScRequestDriver(ports["clock"], request_ports)
    backend = XCommClockBackend(native_dut.GetXClock())
    execution = Execution(backend, drivers=[driver_a, driver_b])
    with pytest.raises(RuntimeError, match="already have a driver"):
        await execution.__aenter__()
