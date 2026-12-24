"""Real-DUT scenario cases for the remaining active Trace verification scenarios.

Every case drives only the transaction API (``offer``/``offer_blocks``/``idle``/
``reset``/``finish``); it never writes physical pins or calls ``dut.Step``.  The
independent expected values come from the applied ROB block history and the
accepted ``Trace_RTL/Trace.md`` rules (ingress capture, group merge, ring buffer,
dequeue window, registered commit, reset), never from DUT internals.  The
environment's reference model and scoreboard compare every cycle; these cases
additionally assert the scenario-specific observable consequences.

Scenarios already implemented in ``tests/test_basic_api.py`` are not duplicated
here:

* S-GROUP-SINGLE, S-OUTPUT-MAPPING
* S-GROUP-EMPTY, S-BUFFER-EMPTY
* S-GROUP-MULTI
* S-GROUP-MULTI-PER-CYCLE, S-DEQUEUE-SLOTS
* S-BUFFER-PARTIAL, S-DEQUEUE-SLOTS
* S-BP-FORMULA
"""

import pytest

from suites.backend.ctrl.testbenches.trace.env.bundle import TRACE_PORT_CATALOG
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


def _group_fields(group):
    return (
        group.ftqIdx,
        group.ftqOffset,
        group.itype,
        group.iretire,
        group.ilastsize,
    )


@pytest.mark.scenario("S-INGRESS-CAPTURE")
async def test_api_ingress_capture_prefix_lengths(trace__env):
    """Legal ROB prefixes of length 1/4/8 are captured and merged as one group.

    Expected is derived only from the applied prefix: the group FTQ index and
    offset come from the first valid block, the boundary itype/ilastsize from
    the last valid block, and iretire is the 5->8 zero-extended sum.  A shorter
    prefix must not pull in the unapplied invalid tail, so the group iretire is
    the sum of exactly the applied blocks.
    """
    env = trace__env
    for length in range(1, 9):
        await env.reset()
        blocks = tuple(
            valid_block(
                ftqIdx=8 + length + index,
                ftqOffset=index,
                itype=0,
                iretire=index + 1,
                ilastsize=0,
            )
            for index in range(length)
        )

        capture = await env.offer_blocks(blocks)
        assert capture.offered_blocks == length
        assert capture.captured_blocks == length
        assert capture.accepted_ids == ()
        assert capture.snapshot.pcMem == _zero_pc_slots()
        assert capture.snapshot.encoder == _zero_encoder_slots()
        assert capture.snapshot.commit == 0

        formed = await env.idle()
        assert len(formed.accepted_groups) == 1
        group = formed.accepted_groups[0]
        expected_iretire = sum(index + 1 for index in range(length))
        assert _group_fields(group) == (
            8 + length,
            0,
            0,
            expected_iretire,
            0,
        )

        pc_cycle = await env.idle()
        assert pc_cycle.snapshot.pcMem == (
            _pc_slot(1, 8 + length),
            dict(ZERO_PC_SLOT),
            dict(ZERO_PC_SLOT),
        )

        encoder_cycle = await env.idle()
        assert encoder_cycle.snapshot.encoder == (
            _encoder_slot(1, 0, 0, expected_iretire, 0),
            dict(ZERO_ENCODER_SLOT),
            dict(ZERO_ENCODER_SLOT),
        )

    await env.finish()


@pytest.mark.scenario("S-INGRESS-HOLD")
async def test_api_ingress_hold_during_registered_commit(trace__env):
    """Registered commit freezes ingress valid; release samples the new prefix.

    A two-block prefix is captured while ``stall`` asserts commit.  While commit
    is registered high a longer prefix (same frozen payload on the old indices,
    plus one new block) is presented: no group may be consumed.  On the release
    edge the frozen old prefix forms exactly once; the newly sampled prefix then
    forms its own groups.  No payload is consumed during the hold and the new
    submission is fully observed afterwards.
    """
    env = trace__env
    await env.reset()

    old_blocks = (
        valid_block(ftqIdx=10, ftqOffset=1, itype=0, iretire=3, ilastsize=0),
        valid_block(ftqIdx=11, ftqOffset=2, itype=1, iretire=4, ilastsize=1),
    )
    new_blocks = (
        valid_block(ftqIdx=10, ftqOffset=1, itype=0, iretire=3, ilastsize=0),
        valid_block(ftqIdx=11, ftqOffset=2, itype=1, iretire=4, ilastsize=1),
        valid_block(ftqIdx=12, ftqOffset=3, itype=1, iretire=5, ilastsize=0),
    )

    e0 = await env.offer_blocks(old_blocks, enable=1, stall=1)
    assert e0.accepted_ids == ()
    assert e0.snapshot.commit == 0

    e1 = await env.offer_blocks(new_blocks, enable=1, stall=1)
    assert e1.accepted_ids == ()
    assert e1.snapshot.commit == 1
    assert e1.snapshot.pcMem == _zero_pc_slots()

    e2 = await env.offer_blocks(new_blocks, enable=1, stall=0)
    assert e2.accepted_ids == ()
    assert e2.snapshot.commit == 1
    assert e2.snapshot.pcMem == _zero_pc_slots()

    e3 = await env.offer_blocks(new_blocks, enable=1, stall=0)
    assert e3.snapshot.commit == 0
    assert len(e3.accepted_groups) == 1
    assert _group_fields(e3.accepted_groups[0]) == (10, 1, 1, 7, 1)
    assert e3.snapshot.pcMem == _zero_pc_slots()

    e4 = await env.idle()
    assert len(e4.accepted_groups) == 2
    assert [_group_fields(group) for group in e4.accepted_groups] == [
        (10, 1, 1, 7, 1),
        (12, 3, 1, 5, 0),
    ]
    assert e4.snapshot.pcMem == (
        _pc_slot(1, 10),
        dict(ZERO_PC_SLOT),
        dict(ZERO_PC_SLOT),
    )
    assert e4.snapshot.encoder == _zero_encoder_slots()

    e5 = await env.idle()
    assert e5.snapshot.pcMem == (
        _pc_slot(1, 10),
        _pc_slot(1, 12),
        dict(ZERO_PC_SLOT),
    )
    assert e5.snapshot.encoder == (
        _encoder_slot(1, 1, 1, 7, 1),
        dict(ZERO_ENCODER_SLOT),
        dict(ZERO_ENCODER_SLOT),
    )

    e6 = await env.idle()
    assert e6.snapshot.pcMem == _zero_pc_slots()
    assert e6.snapshot.encoder == (
        _encoder_slot(1, 1, 1, 7, 1),
        _encoder_slot(1, 3, 1, 5, 0),
        dict(ZERO_ENCODER_SLOT),
    )

    await env.finish()


@pytest.mark.scenario("S-BUFFER-FULL")
async def test_api_buffer_full_eight_groups_drain_332(trace__env):
    """Eight groups fill the ring buffer and drain in order as 3, 3, 2."""
    env = trace__env
    await env.reset()

    blocks = tuple(
        valid_block(ftqIdx=index, ftqOffset=index, itype=1, iretire=1, ilastsize=0)
        for index in range(8)
    )

    capture = await env.offer_blocks(blocks)
    assert capture.accepted_ids == ()
    assert capture.snapshot.pcMem == _zero_pc_slots()
    assert capture.snapshot.commit == 0

    formed = await env.idle()
    assert len(formed.accepted_groups) == 8
    assert [group.ftqIdx for group in formed.accepted_groups] == list(range(8))
    assert formed.snapshot.pcMem == _zero_pc_slots()
    assert formed.snapshot.commit == 0

    win1 = await env.idle()
    assert win1.snapshot.pcMem == (
        _pc_slot(1, 0),
        _pc_slot(1, 1),
        _pc_slot(1, 2),
    )
    assert win1.snapshot.encoder == _zero_encoder_slots()
    assert win1.snapshot.commit == 1

    win2 = await env.idle()
    assert win2.snapshot.pcMem == (
        _pc_slot(1, 3),
        _pc_slot(1, 4),
        _pc_slot(1, 5),
    )
    assert win2.snapshot.encoder == (
        _encoder_slot(1, 0, 1, 1, 0),
        _encoder_slot(1, 1, 1, 1, 0),
        _encoder_slot(1, 2, 1, 1, 0),
    )
    assert win2.snapshot.commit == 1

    win3 = await env.idle()
    assert win3.snapshot.pcMem == (
        _pc_slot(1, 6),
        _pc_slot(1, 7),
        dict(ZERO_PC_SLOT),
    )
    assert win3.snapshot.encoder == (
        _encoder_slot(1, 3, 1, 1, 0),
        _encoder_slot(1, 4, 1, 1, 0),
        _encoder_slot(1, 5, 1, 1, 0),
    )
    assert win3.snapshot.commit == 0

    win4 = await env.idle()
    assert win4.snapshot.pcMem == _zero_pc_slots()
    assert win4.snapshot.encoder == (
        _encoder_slot(1, 6, 1, 1, 0),
        _encoder_slot(1, 7, 1, 1, 0),
        dict(ZERO_ENCODER_SLOT),
    )
    assert win4.snapshot.commit == 0

    win5 = await env.idle()
    assert win5.snapshot.encoder == _zero_encoder_slots()

    await env.finish()
    assert env.completed_ids == set(group.group_id for group in formed.accepted_groups)
    assert env.outstanding_ids == set()


@pytest.mark.scenario("S-BUFFER-WRAP")
async def test_api_buffer_wrap_overwrites_drained_entry(trace__env):
    """A wrap write reuses a drained entry; the old group never reappears."""
    env = trace__env
    await env.reset()

    old_blocks = tuple(
        valid_block(ftqIdx=index, ftqOffset=index, itype=1, iretire=1, ilastsize=0)
        for index in range(8)
    )
    await env.offer_blocks(old_blocks)
    formed = await env.idle()
    assert len(formed.accepted_groups) == 8

    # Drain the whole ring: E2 advances read pointer to 6, E3 to 8 (commit drops).
    await env.idle()
    await env.idle()

    new_block = valid_block(ftqIdx=60, ftqOffset=5, itype=2, iretire=9, ilastsize=1)
    wrap_capture = await env.offer_blocks((new_block,))
    assert wrap_capture.accepted_ids == ()
    assert wrap_capture.snapshot.commit == 0
    assert wrap_capture.snapshot.pcMem == (
        _pc_slot(1, 6),
        _pc_slot(1, 7),
        dict(ZERO_PC_SLOT),
    )

    wrap_form = await env.idle()
    assert len(wrap_form.accepted_groups) == 1
    assert _group_fields(wrap_form.accepted_groups[0]) == (60, 5, 2, 9, 1)
    assert wrap_form.snapshot.pcMem == _zero_pc_slots()

    wrap_pc = await env.idle()
    assert wrap_pc.snapshot.pcMem == (
        _pc_slot(1, 60),
        dict(ZERO_PC_SLOT),
        dict(ZERO_PC_SLOT),
    )
    assert wrap_pc.snapshot.encoder == _zero_encoder_slots()

    wrap_encoder = await env.idle()
    assert wrap_encoder.snapshot.pcMem == _zero_pc_slots()
    assert wrap_encoder.snapshot.encoder == (
        _encoder_slot(1, 5, 2, 9, 1),
        dict(ZERO_ENCODER_SLOT),
        dict(ZERO_ENCODER_SLOT),
    )

    await env.finish()


@pytest.mark.scenario("S-BUFFER-FULL")
@pytest.mark.scenario("S-BUFFER-WRAP")
@pytest.mark.parametrize("base", list(range(8)))
async def test_api_buffer_rotating_enqueue_base(trace__env, base):
    """A full 8-group enqueue from every write-pointer base fills all entries.

    The pre-fill and drain establish an empty buffer with the write pointer at
    ``base`` (the ring advanced by the pre-fill count).  The subsequent legal
    8-block prefix is then written starting at that base, so across the eight
    parametrized bases every physical entry is written from every input block
    position.  Expected order/count comes only from the applied prefix.
    """
    env = trace__env
    await env.reset()

    if base:
        pre = tuple(
            valid_block(
                ftqIdx=50 + index,
                ftqOffset=index,
                itype=1,
                iretire=1,
                ilastsize=0,
            )
            for index in range(base)
        )
        await env.offer_blocks(pre)
        pre_formed = await env.idle()
        assert len(pre_formed.accepted_groups) == base
        await env.finish()

    blocks = tuple(
        valid_block(ftqIdx=index, ftqOffset=index, itype=1, iretire=1, ilastsize=0)
        for index in range(8)
    )
    await env.offer_blocks(blocks)
    formed = await env.idle()
    assert len(formed.accepted_groups) == 8
    assert [group.ftqIdx for group in formed.accepted_groups] == list(range(8))

    await env.finish()
    assert env.outstanding_ids == set()


@pytest.mark.scenario("S-OUTPUT-MAPPING")
async def test_api_payload_bit_transitions(trace__env):
    """Alternate all-zero and all-ones payloads to toggle every output bit.

    One zero payload group is followed by eight maximal payload groups and then
    another zero payload group.  Both the input payload bits and the registered
    pcMem/encoder output bits therefore see 0->1 and 1->0 transitions on every
    field bit, including the 8-bit iretire sum bit above the 5-bit input field.
    Expected values come only from the applied blocks and the accepted merge
    rules; the environment model/scoreboard still compares every cycle.
    """
    env = trace__env
    zero_prefix = tuple(
        valid_block(ftqIdx=0, ftqOffset=0, itype=0, iretire=0, ilastsize=0)
        for _ in range(8)
    )
    max_prefix = tuple(
        valid_block(ftqIdx=63, ftqOffset=31, itype=15, iretire=31, ilastsize=1)
        for _ in range(8)
    )

    await env.reset()
    await env.offer_blocks(zero_prefix)
    await env.finish()
    await env.offer_blocks(max_prefix)
    await env.finish()
    await env.offer_blocks(zero_prefix)
    await env.finish()
    assert env.outstanding_ids == set()


@pytest.mark.scenario("S-GROUP-MULTI")
async def test_api_encoder_slot1_high_iretire_bits(trace__env):
    """A legal 2+4 split makes the second encoder slot reach iretire bit 6.

    Blocks 0..1 merge into the first group (iretire 62); blocks 2..5 merge into
    the second group (iretire 124).  Slot 1 therefore carries a payload above
    the 5-bit input field and toggles encoder iretire bit 6 both ways when the
    following zero-payload submission is drained.  Expected values come only
    from the applied prefix and the accepted merge rules.
    """
    env = trace__env
    blocks = tuple(
        valid_block(
            ftqIdx=index,
            ftqOffset=index,
            itype=1 if index == 1 else 0,
            iretire=31,
            ilastsize=0,
        )
        for index in range(6)
    )
    zero_prefix = tuple(
        valid_block(ftqIdx=0, ftqOffset=0, itype=0, iretire=0, ilastsize=0)
        for _ in range(8)
    )

    await env.reset()
    await env.offer_blocks(blocks)
    formed = await env.idle()
    assert [_group_fields(group) for group in formed.accepted_groups] == [
        (0, 0, 1, 62, 0),
        (2, 2, 0, 124, 0),
    ]

    await env.idle()
    encoder = await env.idle()
    assert encoder.snapshot.encoder[0]["iretire"] == 62
    assert encoder.snapshot.encoder[1]["iretire"] == 124

    await env.finish()
    await env.offer_blocks(zero_prefix)
    await env.finish()
    assert env.outstanding_ids == set()


@pytest.mark.scenario("S-DEQUEUE-NO-BYPASS")
async def test_api_dequeue_no_bypass_same_cycle_write(trace__env):
    """A group written this cycle is absent from this cycle's dequeue window."""
    env = trace__env
    await env.reset()

    old_blocks = tuple(
        valid_block(ftqIdx=index, ftqOffset=index, itype=1, iretire=1, ilastsize=0)
        for index in range(3)
    )
    new_block = valid_block(ftqIdx=50, ftqOffset=6, itype=1, iretire=2, ilastsize=1)

    await env.offer_blocks(old_blocks)
    capture = await env.offer_blocks((new_block,))
    assert len(capture.accepted_groups) == 3
    assert capture.snapshot.pcMem == _zero_pc_slots()

    write_cycle = await env.idle()
    assert len(write_cycle.accepted_groups) == 1
    assert _group_fields(write_cycle.accepted_groups[0]) == (50, 6, 1, 2, 1)
    # The dequeue window this cycle contains only the previously written entries.
    assert write_cycle.snapshot.pcMem == (
        _pc_slot(1, 0),
        _pc_slot(1, 1),
        _pc_slot(1, 2),
    )
    assert all(slot["ftqIdx"] != 50 for slot in write_cycle.snapshot.pcMem if slot["valid"])

    next_cycle = await env.idle()
    assert next_cycle.snapshot.pcMem == (
        _pc_slot(1, 50),
        dict(ZERO_PC_SLOT),
        dict(ZERO_PC_SLOT),
    )
    assert next_cycle.snapshot.encoder == (
        _encoder_slot(1, 0, 1, 1, 0),
        _encoder_slot(1, 1, 1, 1, 0),
        _encoder_slot(1, 2, 1, 1, 0),
    )

    encoder_cycle = await env.idle()
    assert encoder_cycle.snapshot.pcMem == _zero_pc_slots()
    assert encoder_cycle.snapshot.encoder == (
        _encoder_slot(1, 6, 1, 2, 1),
        dict(ZERO_ENCODER_SLOT),
        dict(ZERO_ENCODER_SLOT),
    )

    await env.finish()


@pytest.mark.scenario("S-DEQUEUE-COMPETE")
async def test_api_dequeue_compete_enqueue_counts(trace__env):
    """Same-edge enqueue n and dequeue min(n,3) cover 0/1/2/3 slots."""
    env = trace__env
    for count in (0, 1, 2, 3, 8):
        await env.reset()

        if count:
            blocks = tuple(
                valid_block(
                    ftqIdx=index,
                    ftqOffset=index,
                    itype=1,
                    iretire=1,
                    ilastsize=0,
                )
                for index in range(count)
            )
            capture = await env.offer_blocks(blocks)
            assert capture.accepted_ids == ()
            assert capture.snapshot.commit == 0
        else:
            capture = await env.idle()
            assert capture.accepted_ids == ()

        formed = await env.idle()
        assert len(formed.accepted_groups) == count

        window = await env.idle()
        expected_slots = min(count, 3)
        valid_slots = [slot for slot in window.snapshot.pcMem if slot["valid"]]
        assert len(valid_slots) == expected_slots
        assert [slot["ftqIdx"] for slot in valid_slots] == list(range(expected_slots))
        for slot in window.snapshot.pcMem[expected_slots:]:
            assert slot == dict(ZERO_PC_SLOT)

        await env.finish()


@pytest.mark.scenario("S-NO-HANDSHAKE")
async def test_api_no_handshake_port_inventory(trace__env):
    """The real DUT exposes no ready/flush/replay/cancel and registered commit.

    This scenario proves only the interface shape: pcMem/encoder carry valid and
    payload with no ready, the ROB input has no flush/replay/cancel, and
    rob.commit is the single registered backpressure output.  It never proves
    the correctness of the output values.
    """
    env = trace__env
    dut = getattr(env, "dut")
    forbidden = ("ready", "flush", "replay", "cancel")

    exported = sorted(
        name
        for name in dir(dut)
        if not name.startswith("_")
        and type(getattr(dut, name)).__name__ == "XData"
    )
    assert exported
    assert not [
        name for name in exported if any(token in name.lower() for token in forbidden)
    ]

    logicals = {spec.logical for spec in TRACE_PORT_CATALOG}
    assert not [
        name for name in logicals if any(token in name.lower() for token in forbidden)
    ]

    commit = env.bundles.ports["io_out_blockRobCommit"]
    assert int(commit.mIOType) == 1  # OUT: backpressure output, not a handshake input

    # A valid slot is valid without any consumer acknowledgement (no ready pin).
    await env.reset()
    await env.offer_block(ftqIdx=1, ftqOffset=0, itype=1, iretire=1, ilastsize=0)
    await env.idle()
    window = await env.idle()
    assert any(slot["valid"] for slot in window.snapshot.pcMem)

    await env.finish()


@pytest.mark.scenario("S-BP-ENABLE-FALL")
async def test_api_bp_enable_fall_uses_previous_registered_value(trace__env):
    """enable 1->0 keeps the previous registered hold, then releases next cycle."""
    env = trace__env
    await env.reset()

    first = await env.offer_block(
        ftqIdx=7, ftqOffset=2, itype=1, iretire=3, ilastsize=0, enable=1, stall=1
    )
    assert first.accepted_ids == ()
    assert first.snapshot.commit == 0

    transition = await env.offer_block(
        ftqIdx=7, ftqOffset=2, itype=1, iretire=3, ilastsize=0, enable=0, stall=0
    )
    assert transition.accepted_ids == ()
    assert transition.snapshot.commit == 1
    assert transition.snapshot.pcMem == _zero_pc_slots()

    release = await env.idle(enable=1, stall=0)
    assert release.snapshot.commit == 0
    assert len(release.accepted_groups) == 1
    assert _group_fields(release.accepted_groups[0]) == (7, 2, 1, 3, 0)

    pc_cycle = await env.idle()
    assert pc_cycle.snapshot.pcMem == (
        _pc_slot(1, 7),
        dict(ZERO_PC_SLOT),
        dict(ZERO_PC_SLOT),
    )

    encoder_cycle = await env.idle()
    assert encoder_cycle.snapshot.encoder == (
        _encoder_slot(1, 2, 1, 3, 0),
        dict(ZERO_ENCODER_SLOT),
        dict(ZERO_ENCODER_SLOT),
    )

    await env.finish()


@pytest.mark.scenario("S-RESET-CLEAR")
async def test_api_reset_clears_inflight_and_recovers(trace__env):
    """Reset drops in-flight groups; recovery accepts only the new submission."""
    env = trace__env
    await env.reset()

    old_blocks = tuple(
        valid_block(ftqIdx=index, ftqOffset=index, itype=1, iretire=1, ilastsize=0)
        for index in range(4)
    )
    await env.offer_blocks(old_blocks)
    formed = await env.idle()
    assert len(formed.accepted_groups) == 4

    # One dequeue window is in flight when reset is asserted; the reset API
    # covers at least one rising edge while reset is high.
    await env.idle()
    await env.reset()

    new_blocks = (
        valid_block(ftqIdx=40, ftqOffset=1, itype=1, iretire=2, ilastsize=0),
        valid_block(ftqIdx=41, ftqOffset=2, itype=1, iretire=3, ilastsize=1),
    )

    first = await env.offer_blocks(new_blocks)
    assert first.accepted_ids == ()
    assert first.snapshot.pcMem == _zero_pc_slots()
    assert first.snapshot.encoder == _zero_encoder_slots()
    assert first.snapshot.commit == 0

    recovered = await env.idle()
    assert len(recovered.accepted_groups) == 2
    assert [_group_fields(group) for group in recovered.accepted_groups] == [
        (40, 1, 1, 2, 0),
        (41, 2, 1, 3, 1),
    ]

    recovered_pc = await env.idle()
    assert recovered_pc.snapshot.pcMem == (
        _pc_slot(1, 40),
        _pc_slot(1, 41),
        dict(ZERO_PC_SLOT),
    )
    assert all(
        slot["ftqIdx"] not in (0, 1, 2, 3)
        for slot in recovered_pc.snapshot.pcMem
        if slot["valid"]
    )

    recovered_encoder = await env.idle()
    assert recovered_encoder.snapshot.pcMem == _zero_pc_slots()
    assert recovered_encoder.snapshot.encoder == (
        _encoder_slot(1, 1, 1, 2, 0),
        _encoder_slot(1, 2, 1, 3, 1),
        dict(ZERO_ENCODER_SLOT),
    )

    await env.finish()
    assert env.outstanding_ids == set()


@pytest.mark.scenario("S-GROUP-MULTI-PER-CYCLE")
@pytest.mark.scenario("S-BUFFER-PARTIAL")
@pytest.mark.parametrize("count", [5, 6, 7])
async def test_api_multi_group_counts_fill_partial(trace__env, count):
    """5/6/7 single-block groups fill the buffer and drain in ROB order.

    Every block has a nonzero itype so it forms its own group.  Expected group
    count, index order and the 3-slot window come only from the applied prefix.
    """
    env = trace__env
    await env.reset()

    blocks = tuple(
        valid_block(ftqIdx=index, ftqOffset=index, itype=1, iretire=1, ilastsize=0)
        for index in range(count)
    )
    capture = await env.offer_blocks(blocks)
    assert capture.accepted_ids == ()
    assert capture.snapshot.pcMem == _zero_pc_slots()
    assert capture.snapshot.commit == 0

    formed = await env.idle()
    assert len(formed.accepted_groups) == count
    assert [group.ftqIdx for group in formed.accepted_groups] == list(range(count))

    window = await env.idle()
    assert window.snapshot.commit == 1
    expected_slots = min(count, 3)
    assert window.snapshot.pcMem == tuple(
        _pc_slot(1, index) for index in range(expected_slots)
    ) + tuple(dict(ZERO_PC_SLOT) for _ in range(3 - expected_slots))

    await env.finish()
    assert env.completed_ids == set(group.group_id for group in formed.accepted_groups)
    assert env.outstanding_ids == set()


@pytest.mark.scenario("S-GROUP-SINGLE")
async def test_api_group_iretire_zero(trace__env):
    """A legal single-block group with iretire=0 keeps the zero-sum class."""
    env = trace__env
    await env.reset()

    receipt = await env.offer_block(
        ftqIdx=20, ftqOffset=4, itype=1, iretire=0, ilastsize=0
    )
    assert receipt.accepted_ids == ()

    formed = await env.idle()
    assert len(formed.accepted_groups) == 1
    assert _group_fields(formed.accepted_groups[0]) == (20, 4, 1, 0, 0)

    pc_cycle = await env.idle()
    assert pc_cycle.snapshot.pcMem == (
        _pc_slot(1, 20),
        dict(ZERO_PC_SLOT),
        dict(ZERO_PC_SLOT),
    )

    encoder_cycle = await env.idle()
    assert encoder_cycle.snapshot.encoder == (
        _encoder_slot(1, 4, 1, 0, 0),
        dict(ZERO_ENCODER_SLOT),
        dict(ZERO_ENCODER_SLOT),
    )

    await env.finish()


@pytest.mark.scenario("S-GROUP-MULTI")
async def test_api_group_iretire_max_248(trace__env):
    """Eight merged blocks with iretire=31 produce the 8-bit maximum 248."""
    env = trace__env
    await env.reset()

    blocks = tuple(
        valid_block(
            ftqIdx=30 + index,
            ftqOffset=index,
            itype=1 if index == 7 else 0,
            iretire=31,
            ilastsize=0,
        )
        for index in range(8)
    )
    receipt = await env.offer_blocks(blocks)
    assert receipt.offered_blocks == 8
    assert receipt.captured_blocks == 8

    formed = await env.idle()
    assert len(formed.accepted_groups) == 1
    assert _group_fields(formed.accepted_groups[0]) == (30, 0, 1, 248, 0)

    pc_cycle = await env.idle()
    assert pc_cycle.snapshot.pcMem == (
        _pc_slot(1, 30),
        dict(ZERO_PC_SLOT),
        dict(ZERO_PC_SLOT),
    )

    encoder_cycle = await env.idle()
    assert encoder_cycle.snapshot.encoder == (
        _encoder_slot(1, 0, 1, 248, 0),
        dict(ZERO_ENCODER_SLOT),
        dict(ZERO_ENCODER_SLOT),
    )

    await env.finish()


@pytest.mark.scenario("S-BP-FORMULA")
@pytest.mark.parametrize("enable,stall", [(1, 1), (0, 1), (0, 0)])
async def test_api_bp_nonempty_combinations(trace__env, enable, stall):
    """Exercise each enable/stall pair against a nonempty buffer."""
    env = trace__env
    await env.reset()

    blocks = tuple(
        valid_block(ftqIdx=index, ftqOffset=index, itype=1, iretire=1, ilastsize=0)
        for index in range(8)
    )
    capture = await env.offer_blocks(blocks)
    assert capture.accepted_ids == ()

    formed = await env.idle(enable=1, stall=0)
    assert len(formed.accepted_groups) == 8

    edge = await env.idle(enable=enable, stall=stall)
    # The observed commit is the registered value from the fill edge
    # (enable=1, stall=0, occupancy after update = 5 -> 1).
    assert edge.snapshot.commit == 1
    assert edge.snapshot.pcMem == (
        _pc_slot(1, 0),
        _pc_slot(1, 1),
        _pc_slot(1, 2),
    )

    await env.finish()


@pytest.mark.scenario("S-BP-FORMULA")
@pytest.mark.parametrize("enable,stall", [(1, 1), (1, 0), (0, 1), (0, 0)])
async def test_api_bp_empty_combinations(trace__env, enable, stall):
    """Exercise each enable/stall pair against an empty buffer."""
    env = trace__env
    await env.reset()

    edge = await env.idle(enable=enable, stall=stall)
    assert edge.snapshot.commit == 0
    assert edge.snapshot.pcMem == _zero_pc_slots()
    assert edge.snapshot.encoder == _zero_encoder_slots()

    await env.finish()
