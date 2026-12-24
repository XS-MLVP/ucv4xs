"""Environment fixture smoke self-check (8.6).

Verifies the single-Execution wiring really advances the clock, the input driver
drives one full vector per cycle, and the monitor captures one immutable
multi-channel snapshot per rising edge. This is infrastructure evidence only; it
does not assert DUT functional behaviour (that belongs to later stages).
"""

import pytest

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


async def test_env_idle_cycle_snapshots(pipe_falu_fmul_fdiv_1__env):
    env = pipe_falu_fmul_fdiv_1__env
    snapshot = await env.idle_cycle()
    # All observed channels are present with the declared pin count.
    assert set(snapshot.channels) == {
        "response", "readaddr", "wakeup", "ex0", "writeback", "unused"
    }
    for values in snapshot.channels.values():
        assert values, "observed channel captured no pins"
    # With an idle vector the execute-entry mirror must be invalid.
    assert snapshot.ex0_valid() == 0
    assert await env.finish() is True


async def test_env_reset_sequence(pipe_falu_fmul_fdiv_1__env):
    env = pipe_falu_fmul_fdiv_1__env
    snapshot = await env.reset(cycles=1)
    assert snapshot.ex0_valid() == 0
    # Reset must quiesce the staged response registers.
    assert snapshot.resp("out_is0Resp").fail == 0
    assert snapshot.resp("out_is0Resp").success == 0
    assert snapshot.writeback().rob_valid == 0
    assert await env.finish() is True


async def test_env_multiple_cycles_are_independent(pipe_falu_fmul_fdiv_1__env):
    env = pipe_falu_fmul_fdiv_1__env
    first = await env.cycle({"in_is0Next_valid": 0})
    second = await env.cycle({"in_is0Next_valid": 0})
    assert first is not second
    assert first.channels.keys() == second.channels.keys()
    # A snapshot is immutable: re-using it never observes later pin changes.
    frozen = dict(first.channels["ex0"])
    await env.cycle({"in_is0Next_valid": 1, "in_is0Next_bits_robIdx_value": 3})
    assert dict(first.channels["ex0"]) == frozen
