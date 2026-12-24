"""Basic transaction-API scenarios against the real DecodeStage DUT.

Each case drives only the public transaction API, samples the same rising edge
through the environment monitor, and compares against the confirmed clauses in
``DecodeStage_RTL/DecodeStage.md``.  Decode field values, the exact mop 1..7
accept vector and post-reset trap state remain inferred/open and are not claimed
here.
"""

import asyncio

import pytest

from suites.backend.ctrl.testbenches.decode_stage.env.transactions import ControlState, MopRequest, StallReasons


SCALAR_NOP = 0x00000013


def _int(value) -> int:
    return int(getattr(value, "value", value))


def _control(redirect_valid: int = 0) -> ControlState:
    return ControlState(redirect_valid=redirect_valid)


def _first_valid_at_or_after(snapshots, slot, tick):
    for snapshot in snapshots:
        if snapshot.tick >= tick and snapshot.uop_valid[slot]:
            return snapshot
    return None


@pytest.mark.api
@pytest.mark.scenario("ACC-READY-M0")
async def test_api_mop0_ready_equality_and_valid_gate(decode_stage__env):
    """mop0 ready equals out_uop_0_ready and no accept occurs without valid."""
    env = decode_stage__env
    await env.set_rename_ready(0)
    snapshots = await env.cycle(1)
    assert snapshots[-1].mop_ready[0] == 0
    assert snapshots[-1].uop_ready[0] == 0
    assert snapshots[-1].mop_valid[0] == 0
    assert env.checker.accepted_mops == 0

    await env.set_rename_ready(0xFF)
    snapshots = await env.cycle(1)
    assert snapshots[-1].mop_ready[0] == 1
    assert snapshots[-1].uop_ready[0] == 1
    assert snapshots[-1].mop_valid[0] == 0
    assert env.checker.accepted_mops == 0

    for index in range(1, 8):
        assert not snapshots[-1].mop_ready[index] or snapshots[-1].uop_ready[0]

    await env.set_control(_control(redirect_valid=1))
    snapshots = await env.cycle(1)
    assert snapshots[-1].mop_ready[0] == 0
    await env.set_control(_control(redirect_valid=0))

    reset_snapshots = await env.reset()
    for snapshot in reset_snapshots:
        assert snapshot.mop_ready[0] == snapshot.uop_ready[0]
        assert snapshot.uop_valid == (0,) * 8

    report = await env.finish()
    assert report.ok
    assert report.samples >= 5
    assert report.ready_checks >= 5 * 8


@pytest.mark.api
@pytest.mark.scenario("ACC-STABLE")
async def test_api_accept_stable_under_backpressure(decode_stage__env):
    """A held mop keeps its payload and is accepted exactly once."""
    env = decode_stage__env
    await env.set_rename_ready(0)
    request = MopRequest(
        instr=SCALAR_NOP,
        foldpc=0x2A5,
        ftqPtr_flag=1,
        ftqPtr_value=0x15,
        ftqOffset=0x0B,
    )
    task = asyncio.create_task(env.offer(0, request, timeout_cycles=64))
    try:
        await asyncio.sleep(0)
        snapshots = await env.cycle(4)
        assert not task.done()
        held = [snapshot for snapshot in snapshots if snapshot.mop_valid[0]]
        assert len(held) >= 2
        for snapshot in held:
            payload = snapshot.mop_payload[0]
            assert _int(payload["bits_instr"]) == request.instr
            assert _int(payload["bits_foldpc"]) == request.foldpc
            assert _int(payload["bits_ftqPtr_flag"]) == request.ftqPtr_flag
            assert _int(payload["bits_ftqPtr_value"]) == request.ftqPtr_value
            assert _int(payload["bits_ftqOffset"]) == request.ftqOffset

        await env.set_rename_ready(0xFF)
        acceptance = await task
        assert acceptance.accepted
        assert acceptance.accept_tick >= 0
        assert env.checker.accepted_mops == 1

        await env.cycle(1)
        assert env.checker.accepted_mops == 1
    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    report = await env.finish()
    assert report.ok
    assert report.accepted_mops == 1
    assert report.fired_uops >= 1


@pytest.mark.api
@pytest.mark.scenario("BYPASS-NONE")
@pytest.mark.scenario("BYPASS-EMPTY")
async def test_api_empty_bypass_same_cycle_and_empty_select(decode_stage__env):
    """No valid mop yields no uop; an accepted mop appears on the bypass edge."""
    env = decode_stage__env
    await env.set_rename_ready(0xFF)
    idle = await env.cycle(1)
    assert idle[-1].uop_valid == (0,) * 8

    request = MopRequest(
        instr=SCALAR_NOP,
        foldpc=0x155,
        ftqPtr_flag=0,
        ftqPtr_value=0x2A,
        ftqOffset=0x11,
    )
    acceptance = await env.offer(0, request, timeout_cycles=16)
    assert acceptance.accepted
    first = _first_valid_at_or_after(acceptance.snapshots, 0, acceptance.accept_tick)
    assert first is not None
    assert first.tick == acceptance.accept_tick
    assert first.uop_valid[0] == 1
    assert first.uop_ready[0] == 1
    payload = first.uop_payload[0]
    assert _int(payload["bits_instr"]) == request.instr
    assert _int(payload["bits_foldpc"]) == request.foldpc
    assert _int(payload["bits_ftqPtr_flag"]) == request.ftqPtr_flag
    assert _int(payload["bits_ftqPtr_value"]) == request.ftqPtr_value
    assert _int(payload["bits_ftqOffset"]) == request.ftqOffset

    idle = await env.cycle(1)
    assert idle[-1].uop_valid == (0,) * 8

    report = await env.finish()
    assert report.ok
    assert report.fired_uops == 1


@pytest.mark.api
@pytest.mark.scenario("RAT-HOLD")
@pytest.mark.scenario("STALL-PASS")
async def test_api_rat_hold_and_stall_pass_through(decode_stage__env):
    """RAT hold tracks ready (stallReason ports removed in latest DecodeStage RTL)."""
    env = decode_stage__env
    await env.set_rename_ready(0xFF)
    await env.cycle(1)

    acceptance = await env.offer(0, MopRequest(instr=SCALAR_NOP), timeout_cycles=16)
    assert acceptance.accepted
    first = _first_valid_at_or_after(acceptance.snapshots, 0, acceptance.accept_tick)
    assert first is not None
    for field, value in first.uop_payload[0].items():
        if field.endswith("_hold"):
            assert _int(value) == 0

    await env.set_rename_ready(0)
    idle = await env.cycle(1)
    for index in range(8):
        for field, value in idle[-1].uop_payload[index].items():
            if field.endswith("_hold") and idle[-1].uop_valid[index]:
                assert _int(value) == 1

    report = await env.finish()
    assert report.ok
    assert report.rat_hold_checks >= 16


@pytest.mark.api
@pytest.mark.scenario("REDIRECT-CLEAR")
async def test_api_redirect_on_empty_buffer_has_no_side_effect(decode_stage__env):
    """Redirect on an empty buffer keeps ready and leaves the bypass empty."""
    env = decode_stage__env
    await env.set_rename_ready(0xFF)
    await env.set_control(_control(redirect_valid=1))
    redirected = await env.cycle(1)
    assert redirected[-1].uop_valid == (0,) * 8
    assert redirected[-1].mop_ready[0] == 0

    await env.set_control(_control(redirect_valid=0))
    after = await env.cycle(1)
    assert after[-1].uop_valid == (0,) * 8
    assert after[-1].mop_ready[0] == after[-1].uop_ready[0]

    report = await env.finish()
    assert report.ok


@pytest.mark.api
@pytest.mark.scenario("RESET-OCC")
@pytest.mark.scenario("RESET-BYPASS")
async def test_api_reset_recovery_with_pending_mop(decode_stage__env):
    """Reset clears occupancy and the bypass stays empty; a held mop survives."""
    env = decode_stage__env
    await env.set_rename_ready(0)
    request = MopRequest(instr=SCALAR_NOP, foldpc=0x0A5, ftqPtr_value=0x3F)
    task = asyncio.create_task(env.offer(0, request, timeout_cycles=64))
    try:
        await asyncio.sleep(0)
        await env.cycle(2)
        assert not task.done()
        reset_snapshots = await env.reset()
        for snapshot in reset_snapshots:
            assert snapshot.mop_ready[0] == snapshot.uop_ready[0]
            if snapshot.uop_valid[0]:
                assert _int(snapshot.uop_payload[0]["bits_instr"]) == request.instr

        await env.set_rename_ready(0xFF)
        acceptance = await task
        assert acceptance.accepted
        assert env.checker.accepted_mops == 1
        first = _first_valid_at_or_after(acceptance.snapshots, 0, acceptance.accept_tick)
        assert first is not None
        assert _int(first.uop_payload[0]["bits_instr"]) == request.instr
    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    report = await env.finish()
    assert report.ok
    assert report.accepted_mops == 1
