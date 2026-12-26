"""Scenario test for LoadUnitS2 asynchronous reset behavior."""

import pytest

from transactions import LoadUnitS2Request


@pytest.mark.scenario("S-RESET-ASYNC-CLEAR")
async def test_reset_asynchronously_clears_pipe_out_valid(env):
    """Reset clears pipeOutValid without a clock and first post-release load works."""
    request = LoadUnitS2Request.minimal_load(bits_paddr=0x2468, bits_uop_pdest=0x5A)
    assert request.pipe_in["valid"] == 1
    outcome = await env.offer(request)
    assert outcome.accepted is True and outcome.uid == 0
    response = await env.receive(timeout_cycles=1)
    assert response.uid == 0 and response.cycle_index == 1
    assert response.valid == 1
    assert response.pipe_out["bits_paddr"] == 0x2468
    assert response.pipe_out["bits_uop_pdest"] == 0x5A
    assert env.dut.io_pipeOut_valid.value == 1

    # Phase 1: asynchronous reset assertion between clock edges must clear
    # pipeOutValid immediately without waiting for a clock edge, and it stays 0
    # after release until a new clocked valid input arrives.
    env.dut.reset.ImmSet(1)
    env.backend.refresh_comb()
    assert env.dut.io_pipeOut_valid.value == 0
    env.dut.reset.ImmSet(0)
    env.backend.refresh_comb()
    assert env.dut.io_pipeOut_valid.value == 0

    # Phase 2: hold reset across two rising edges (clocked observation of
    # reset=1 and valid=0) then release with an idle cycle; the idle cycle after
    # release must not produce a new valid.
    await env.reset(cycles=2)
    assert env.dut.io_pipeOut_valid.value == 0
    assert env.last_outcome.sample.field("pipe_out", "valid") == 0
    # Payload/perf initial window after reset is uninitialised by contract
    # (S-RESET-PAYLOAD-PERF deferred/open) and is not asserted here.

    first = LoadUnitS2Request.minimal_load(bits_paddr=0x1357, bits_uop_pdest=0x6B)
    first_outcome = await env.offer(first)
    assert first_outcome.accepted is True and first_outcome.uid == 1
    first_response = await env.receive(timeout_cycles=1)
    assert first_response.uid == 1 and first_response.cycle_index == 6
    assert first_response.valid == 1
    assert first_response.completed is True and first_response.cancelled is False
    assert first_response.pipe_out["bits_paddr"] == 0x1357
    assert first_response.pipe_out["bits_uop_pdest"] == 0x6B

    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 2,
        "accepted": 2,
        "completed": 2,
        "cancelled": 0,
        "outstanding": 0,
    }
    assert result["cycles"] == 7
    assert result["scoreboard"].failed == 0
