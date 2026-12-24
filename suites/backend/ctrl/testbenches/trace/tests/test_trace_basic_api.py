"""Real-DUT basic transaction API functional scenarios for Trace.

Each case uses only the environment transaction API (``offer``/``idle``/
``finish``) and the independent reference model; it never writes physical pins
or calls ``dut.Step``.  The expected group fields are derived from the applied
ROB block history and the accepted ``Trace_RTL/Trace.md`` rules, not from DUT
internals.  Cases are tagged with the existing verification scenario IDs.
"""

import pytest

from suites.backend.ctrl.testbenches.trace.env.transactions import (
    ZERO_ENCODER_SLOT,
    ZERO_PC_SLOT,
    valid_block,
)

pytestmark = pytest.mark.api


def _zero_pc_slots():
    return tuple(dict(ZERO_PC_SLOT) for _ in range(3))


def _zero_encoder_slots():
    return tuple(dict(ZERO_ENCODER_SLOT) for _ in range(3))


def _pc_slot(valid=0, ftqIdx=0):
    return {"valid": valid, "ftqIdx": ftqIdx}


def _encoder_slot(valid=0, ftqOffset=0, itype=0, iretire=0, ilastsize=0):
    return {
        "valid": valid,
        "ftqOffset": ftqOffset,
        "itype": itype,
        "iretire": iretire,
        "ilastsize": ilastsize,
    }


@pytest.mark.scenario("S-GROUP-SINGLE")
@pytest.mark.scenario("S-OUTPUT-MAPPING")
async def test_api_single_block_pc_same_cycle_encoder_next_cycle(trace__env):
    """One legal single-block group appears on pcMem then encoder one cycle later."""
    env = trace__env
    await env.reset()

    receipt = await env.offer_block(
        ftqIdx=5, ftqOffset=3, itype=1, iretire=7, ilastsize=1
    )
    assert receipt.offered_blocks == 1
    assert receipt.captured_blocks == 1
    assert receipt.accepted_ids == ()
    assert receipt.completed_ids == ()
    assert receipt.snapshot.pcMem == _zero_pc_slots()
    assert receipt.snapshot.encoder == _zero_encoder_slots()
    assert receipt.snapshot.commit == 0

    formed = await env.idle()
    assert len(formed.accepted_ids) == 1
    assert len(formed.accepted_groups) == 1
    group = formed.accepted_groups[0]
    assert (group.ftqIdx, group.ftqOffset, group.itype, group.iretire, group.ilastsize) == (
        5,
        3,
        1,
        7,
        1,
    )
    assert formed.snapshot.pcMem == _zero_pc_slots()
    assert formed.snapshot.encoder == _zero_encoder_slots()

    pc_cycle = await env.idle()
    assert pc_cycle.snapshot.pcMem == (
        _pc_slot(1, 5),
        dict(ZERO_PC_SLOT),
        dict(ZERO_PC_SLOT),
    )
    assert pc_cycle.snapshot.encoder == _zero_encoder_slots()
    assert pc_cycle.snapshot.commit == 0

    encoder_cycle = await env.idle()
    assert encoder_cycle.snapshot.pcMem == _zero_pc_slots()
    assert encoder_cycle.snapshot.encoder == (
        _encoder_slot(1, 3, 1, 7, 1),
        dict(ZERO_ENCODER_SLOT),
        dict(ZERO_ENCODER_SLOT),
    )
    assert encoder_cycle.snapshot.commit == 0

    await env.finish()
    assert env.accepted_ids == {group.group_id}
    assert env.completed_ids == {group.group_id}
    assert env.outstanding_ids == set()


@pytest.mark.scenario("S-GROUP-EMPTY")
@pytest.mark.scenario("S-BUFFER-EMPTY")
async def test_api_idle_empty_cycle_no_group(trace__env):
    """An all-invalid ROB cycle forms no group and leaves no outstanding work."""
    env = trace__env
    await env.reset()

    receipt = await env.idle()
    assert receipt.offered_blocks == 0
    assert receipt.captured_blocks == 0
    assert receipt.accepted_ids == ()
    assert receipt.snapshot.pcMem == _zero_pc_slots()
    assert receipt.snapshot.encoder == _zero_encoder_slots()
    assert receipt.snapshot.commit == 0

    quiet = await env.idle()
    assert quiet.accepted_ids == ()
    assert quiet.snapshot.pcMem == _zero_pc_slots()
    assert quiet.snapshot.encoder == _zero_encoder_slots()
    assert quiet.snapshot.commit == 0

    await env.finish()
    assert env.accepted_ids == set()
    assert env.offered_block_count == 0
    assert env.outstanding_ids == set()


@pytest.mark.scenario("S-GROUP-MULTI")
async def test_api_merged_group_fields_from_input_history(trace__env):
    """Two contiguous blocks merge into one group with boundary and sum fields."""
    env = trace__env
    await env.reset()

    blocks = (
        valid_block(ftqIdx=1, ftqOffset=0, itype=0, iretire=3, ilastsize=0),
        valid_block(ftqIdx=2, ftqOffset=1, itype=1, iretire=4, ilastsize=1),
    )
    receipt = await env.offer_blocks(blocks)
    assert receipt.offered_blocks == 2
    assert receipt.captured_blocks == 2
    assert receipt.accepted_ids == ()

    formed = await env.idle()
    assert len(formed.accepted_ids) == 1
    group = formed.accepted_groups[0]
    assert (group.ftqIdx, group.ftqOffset, group.itype, group.iretire, group.ilastsize) == (
        1,
        0,
        1,
        7,
        1,
    )

    pc_cycle = await env.idle()
    assert pc_cycle.snapshot.pcMem == (
        _pc_slot(1, 1),
        dict(ZERO_PC_SLOT),
        dict(ZERO_PC_SLOT),
    )

    encoder_cycle = await env.idle()
    assert encoder_cycle.snapshot.encoder == (
        _encoder_slot(1, 0, 1, 7, 1),
        dict(ZERO_ENCODER_SLOT),
        dict(ZERO_ENCODER_SLOT),
    )

    await env.finish()
    assert env.accepted_ids == {group.group_id}
    assert env.completed_ids == {group.group_id}
    assert env.outstanding_ids == set()


@pytest.mark.scenario("S-GROUP-MULTI-PER-CYCLE")
@pytest.mark.scenario("S-DEQUEUE-SLOTS")
async def test_api_multiple_groups_same_cycle_ordered(trace__env):
    """Three single-block groups formed in one cycle keep ROB index order."""
    env = trace__env
    await env.reset()

    blocks = (
        valid_block(ftqIdx=1, ftqOffset=1, itype=1, iretire=2, ilastsize=0),
        valid_block(ftqIdx=2, ftqOffset=2, itype=2, iretire=3, ilastsize=1),
        valid_block(ftqIdx=3, ftqOffset=3, itype=3, iretire=4, ilastsize=0),
    )
    receipt = await env.offer_blocks(blocks)
    assert receipt.offered_blocks == 3
    assert receipt.captured_blocks == 3
    assert receipt.accepted_ids == ()

    formed = await env.idle()
    assert len(formed.accepted_ids) == 3
    groups = formed.accepted_groups
    assert [(g.ftqIdx, g.ftqOffset, g.itype, g.iretire, g.ilastsize) for g in groups] == [
        (1, 1, 1, 2, 0),
        (2, 2, 2, 3, 1),
        (3, 3, 3, 4, 0),
    ]

    pc_cycle = await env.idle()
    assert pc_cycle.snapshot.pcMem == (
        _pc_slot(1, 1),
        _pc_slot(1, 2),
        _pc_slot(1, 3),
    )
    assert pc_cycle.snapshot.commit == 0

    encoder_cycle = await env.idle()
    assert encoder_cycle.snapshot.encoder == (
        _encoder_slot(1, 1, 1, 2, 0),
        _encoder_slot(1, 2, 2, 3, 1),
        _encoder_slot(1, 3, 3, 4, 0),
    )

    await env.finish()
    assert env.completed_ids == set(g.group_id for g in groups)
    assert env.outstanding_ids == set()


@pytest.mark.scenario("S-BUFFER-PARTIAL")
@pytest.mark.scenario("S-DEQUEUE-SLOTS")
async def test_api_partial_buffer_drains_in_order_with_commit(trace__env):
    """Four groups leave occupancy one, assert commit, and drain in order."""
    env = trace__env
    await env.reset()

    blocks = tuple(
        valid_block(ftqIdx=index, ftqOffset=index, itype=1, iretire=1, ilastsize=0)
        for index in range(4)
    )
    receipt = await env.offer_blocks(blocks)
    assert receipt.offered_blocks == 4
    assert receipt.captured_blocks == 4
    assert receipt.accepted_ids == ()

    formed = await env.idle()
    assert len(formed.accepted_ids) == 4
    groups = formed.accepted_groups
    assert [g.ftqIdx for g in groups] == [0, 1, 2, 3]

    first_window = await env.idle()
    assert first_window.snapshot.pcMem == (
        _pc_slot(1, 0),
        _pc_slot(1, 1),
        _pc_slot(1, 2),
    )
    assert first_window.snapshot.commit == 1

    second_window = await env.idle()
    assert second_window.snapshot.pcMem == (
        _pc_slot(1, 3),
        dict(ZERO_PC_SLOT),
        dict(ZERO_PC_SLOT),
    )
    assert second_window.snapshot.encoder == (
        _encoder_slot(1, 0, 1, 1, 0),
        _encoder_slot(1, 1, 1, 1, 0),
        _encoder_slot(1, 2, 1, 1, 0),
    )
    assert second_window.snapshot.commit == 0

    final_encoder = await env.idle()
    assert final_encoder.snapshot.pcMem == _zero_pc_slots()
    assert final_encoder.snapshot.encoder == (
        _encoder_slot(1, 3, 1, 1, 0),
        dict(ZERO_ENCODER_SLOT),
        dict(ZERO_ENCODER_SLOT),
    )

    await env.finish()
    assert env.completed_ids == set(g.group_id for g in groups)
    assert env.outstanding_ids == set()


@pytest.mark.scenario("S-BP-FORMULA")
async def test_api_stall_asserts_registered_commit_and_releases(trace__env):
    """Registered commit follows enable AND (occupancy OR stall) across cycles."""
    env = trace__env
    await env.reset()

    first = await env.idle(enable=1, stall=1)
    assert first.snapshot.commit == 0
    assert first.accepted_ids == ()

    held = await env.idle(enable=1, stall=1)
    assert held.snapshot.commit == 1
    assert held.accepted_ids == ()
    assert held.snapshot.pcMem == _zero_pc_slots()
    assert held.snapshot.encoder == _zero_encoder_slots()

    release = await env.idle(enable=1, stall=0)
    assert release.snapshot.commit == 1
    assert release.accepted_ids == ()

    steady = await env.idle(enable=1, stall=0)
    assert steady.snapshot.commit == 0
    assert steady.snapshot.pcMem == _zero_pc_slots()
    assert steady.snapshot.encoder == _zero_encoder_slots()

    await env.finish()
    assert env.accepted_ids == set()
    assert env.outstanding_ids == set()
