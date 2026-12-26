"""Scenario test for LoadUnitS2 killed-cycle payload write.

S-PAYLOAD-PASS-THROUGH and S-PAYLOAD-HOLD-IDLE are already implemented in
test_api_functional.py; this file holds the remaining active payload scenario.
"""

import pytest

from transactions import LoadUnitS2Request


@pytest.mark.scenario("S-PAYLOAD-KILL-WRITE")
async def test_payload_written_on_killed_valid_cycle(env):
    """Killed valid cycle still writes payload, then a live cycle updates again."""
    first = LoadUnitS2Request.minimal_load(bits_paddr=0x1234, bits_uop_pdest=0x77)
    killed = LoadUnitS2Request.minimal_load(
        bits_paddr=0x2468, bits_uop_pdest=0x5A
    ).update_fields(
        "redirect",
        valid=1,
        bits_level=1,
        bits_robIdx_flag=0,
        bits_robIdx_value=0x11,
        bits_robIdx_isFormer=0,
    )
    follow = LoadUnitS2Request.minimal_load(bits_paddr=0x3A5C, bits_uop_pdest=0x6B)
    assert first.pipe_in["bits_paddr"] != killed.pipe_in["bits_paddr"]
    assert killed.pipe_in["bits_paddr"] != follow.pipe_in["bits_paddr"]

    first_outcome = await env.offer(first)
    assert first_outcome.accepted is True and first_outcome.uid == 0
    assert first_outcome.sample.field("comb", "dcacheKill") == 0
    first_response = await env.receive(timeout_cycles=1)
    assert first_response.uid == 0 and first_response.cycle_index == 1
    assert first_response.valid == 1
    assert first_response.completed is True and first_response.cancelled is False
    assert first_response.pipe_out["bits_paddr"] == 0x1234
    assert first_response.pipe_out["bits_uop_pdest"] == 0x77

    killed_outcome = await env.offer(killed)
    assert killed_outcome.accepted is True and killed_outcome.uid == 1
    assert killed_outcome.sample.field("comb", "dcacheKill") == 1
    # Before the live edge the held payload is still the first transaction.
    assert killed_outcome.sample.field("pipe_out", "bits_paddr") == 0x1234
    assert killed_outcome.sample.field("pipe_out", "bits_uop_pdest") == 0x77
    killed_response = await env.receive(timeout_cycles=1)
    assert killed_response.uid == 1 and killed_response.cycle_index == 3
    assert killed_response.valid == 0
    assert killed_response.expected_valid == 0
    assert killed_response.completed is False
    assert killed_response.cancelled is True
    assert killed_response.pipe_out["bits_paddr"] == 0x2468
    assert killed_response.pipe_out["bits_uop_pdest"] == 0x5A
    assert killed_response.pipe_out["bits_paddr"] != first_response.pipe_out["bits_paddr"]
    # Inferred owner-confirmable intent: a killed valid cycle still writes the
    # new payload (design/LoadUnitS2.md S2-PIPE-PAYLOAD and RTL registers).
    assert killed_response.pipe_out["bits_uop_robIdx_value"] == 0x11

    follow_outcome = await env.offer(follow)
    assert follow_outcome.accepted is True and follow_outcome.uid == 2
    assert follow_outcome.sample.field("comb", "dcacheKill") == 0
    follow_response = await env.receive(timeout_cycles=1)
    assert follow_response.uid == 2 and follow_response.cycle_index == 5
    assert follow_response.valid == 1
    assert follow_response.completed is True and follow_response.cancelled is False
    assert follow_response.pipe_out["bits_paddr"] == 0x3A5C
    assert follow_response.pipe_out["bits_uop_pdest"] == 0x6B

    result = await env.finish(timeout_cycles=4)
    assert result["ledger"] == {
        "offered": 3,
        "accepted": 3,
        "completed": 2,
        "cancelled": 1,
        "outstanding": 0,
    }
    assert result["cycles"] == 6
    assert result["scoreboard"].failed == 0
