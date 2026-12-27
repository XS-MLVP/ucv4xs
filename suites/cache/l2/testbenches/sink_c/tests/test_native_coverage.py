"""Checked native coverage contrasts restricted to established SinkC leaf histories."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.sink_c.env.transactions import MshrLevel
from .sink_c_schedule import Schedule, beats, read_is, task


# Complementary nonzero coordinates within the already-tested aligned 40-bit key.
KEYS = ((0x15555555, 0x155), (0x2AAAAAAA, 0x2AA))
MASK256 = (1 << 256) - 1
STRIPES = int("a5" * 32, 16)


def pair(uid, opcode, tag, set_, source, halves, *, corrupt=0):
    image = beats(opcode, 0, address=(tag * 1024 + set_) * 256,
                  source=source, corrupt=corrupt)
    return uid, tuple(replace(beat, data=data) for beat, data in zip(image, halves, strict=True))


def coverage_pair(uid, opcode, number, *, data, off, param, size=6,
                  tag=None, set_=None, source=None):
    """Build a fixed ledger entry with explicit full-width field extremes."""
    tag = 0x120 + number if tag is None else tag
    set_ = 0x150 + number if set_ is None else set_
    source = 0x80 + number if source is None else source
    address = (tag << 18) | (set_ << 8) | off
    image = beats(opcode, number, address=address, source=source, param=param, size=size)
    return uid, tuple(replace(beat, data=value) for beat, value in zip(image, data, strict=True))


@pytest.mark.scenario("S-SC-REFILL-QUAL", "S-SC-READ-PIPE")
async def test_single_lane_key_contrasts(sink_c_env):
    """For each lane, compare full-width keys plus each single-field near miss."""
    s = Schedule(sink_c_env, 257)
    for lane in range(16):
        for sample, (tag, set_) in enumerate(KEYS):
            high = (lane * 2 + sample) & 31
            data = (STRIPES ^ (1 << high), (MASK256 ^ STRIPES) ^ (1 << (255 - high)))
            hit = MshrLevel(lane, 1, 1, set_, tag)
            levels = (hit, replace(hit, set=set_ ^ 0x200), replace(hit, tag=tag ^ (1 << 29)))
            for kind, level in enumerate(levels if sample else levels[:1]):
                tx = pair(f"lane{lane}-key{sample}-case{kind}", 7, tag, set_,
                          4 * lane + 2 * sample + kind, data)
                await s.send(tx)
                await s.take(task(tx, 0), mshr=level, lane=lane if kind == 0 else None)
                read_is(await s.edge(), tx)
    await s.tail()
    s.finish()


@pytest.mark.scenario("S-SC-STORE-HALVES", "S-SC-SELECT-GLOBAL", "S-SC-REFILL-STREAM", "S-SC-RELEASE-PAIR")
async def test_slot_payload_complements(sink_c_env):
    """Fill/drain two fixed four-slot histories with complementary halves and keys."""
    s = Schedule(sink_c_env, 41)
    for complement in (False, True):
        if complement:
            await s.reset()
        payload_mask = MASK256 if complement else 0
        entries = []
        for slot in range(4):
            tag = (0x15555555 ^ (1 << slot)) ^ (0x3FFFFFFF if complement else 0)
            set_ = (0x155 ^ (1 << slot)) ^ (0x3FF if complement else 0)
            source = (0x65 ^ (1 << slot)) ^ (0xFF if complement else 0)
            # Distinct low/upper planes and markers discriminate slots, halves and generations.
            halves = ((STRIPES ^ (1 << slot)) ^ payload_mask,
                      ((MASK256 ^ STRIPES) ^ (1 << (255 - slot))) ^ payload_mask)
            tx = pair(f"slot-{slot}", 7, tag, set_, source, halves, corrupt=int(complement))
            selected = task(entries[2][0], 2) if slot == 3 else task(entries[0][0], 0) if slot else None
            await s.send(tx, selected=selected)
            entries.append((tx, MshrLevel(3 * slot, 1, 1, set_, tag)))

        previous = None
        for slot in (2, 0, 3, 1):
            tx, level = entries[slot]
            fire = await s.take(task(tx, slot), mshr=level, lane=level.lane)
            if previous is not None:
                read_is(fire, previous)
            previous = tx
        read_is(await s.edge(), previous)

        # Independent release packing control: no T/refill due, and payload never shares the task slots.
        tag, set_ = KEYS[int(complement)]
        release = pair("release", 5, tag, set_, 0x54 ^ (0xFF if complement else 0),
                       (payload_mask ^ STRIPES, payload_mask ^ (MASK256 ^ STRIPES)),
                       corrupt=int(complement))
        await s.send(release)
    await s.tail()
    s.finish()




@pytest.mark.scenario("S-SC-RESET-QUEUE", "S-SC-FORM-HANDOFF")
async def test_quiet_start_then_reset(sink_c_quiet_start_dut):
    """Check post-reset recovery after a quiet startup evaluation."""
    from suites.cache.l2.testbenches.sink_c.env import SinkCEnvironment

    async with SinkCEnvironment(sink_c_quiet_start_dut).session() as sink_c_env:
        s = Schedule(sink_c_env, 6)
        await s.tail()
        tx = ("after-reset", beats(6, 1))
        await s.send(tx)
        await s.take(task(tx, 0))
        await s.tail()
        s.finish()


@pytest.mark.scenario("S-SC-FIELDS-PROJECTION", "S-SC-SELECT-GLOBAL")
async def test_slot_field_projection(sink_c_env):
    """Compare the established leaf offset and parameter vectors through each slot."""
    s = Schedule(sink_c_env, 22)
    for sample, (offset, param) in enumerate(((0, 1), (0x3F, 2))):
        entries = []
        for slot in range(4):
            address = 0x48D5500 + (slot << 8) + offset
            tx = (f"fields-{sample}-{slot}", beats(6, slot, address=address, param=param))
            selected = task(entries[2], 2) if slot == 3 else task(entries[0], 0) if slot else None
            await s.send(tx, selected=selected)
            entries.append(tx)
        for slot in (2, 0, 3, 1):
            fire = await s.take(task(entries[slot], slot))
            observed = fire.pre.task
            assert (observed("tag"), observed("set"), observed("off"), observed("param"),
                    observed("bufIdx")) == (0x123, 0x155 + slot, offset, param, slot)
        if sample == 0:
            await s.reset()
    await s.tail()
    s.finish()


@pytest.mark.scenario("S-SC-STORE-HALVES", "S-SC-FIELDS-PROJECTION",
                      "S-SC-READ-PIPE", "S-SC-RELEASE-PAIR")
async def test_toggle_residuals(sink_c_env):
    """Cover full-width data, probe storage, read pipeline, and dynamic field transitions."""
    s = Schedule(sink_c_env, 50)
    for number, (first, last) in enumerate(((MASK256, 0), (0, MASK256)), start=8):
        await s.send(coverage_pair(f"probe-toggle-{number}", 5, number,
                                   data=(first, last), off=0, param=0))
    phases = (
        dict(opcode=7, data=(MASK256, MASK256), off=0x3F, param=7, size=6,
             tag=(1 << 30) - 1, set_=(1 << 10) - 1, source=0xFF, read_due=True),
        dict(opcode=7, data=(0, 0), off=0, param=0, size=6,
             tag=0, set_=0, source=0, read_due=True),
        dict(opcode=6, data=(0,), off=0, param=0, size=5,
             tag=0, set_=0, source=0, read_due=False),
        dict(opcode=6, data=(0,), off=0, param=0, size=6,
             tag=0, set_=0, source=0, read_due=False),
    )
    for phase, spec in enumerate(phases):
        entries = []
        fill_selected = (None, 0, 0, 2) if phase % 2 == 0 else (None, 0, 0, 0)
        drain_order = (2, 0, 3, 1) if phase % 2 == 0 else (0, 2, 1, 3)
        for slot in range(4):
            number = 10 + phase * 4 + slot
            tx = coverage_pair(f"toggle-{phase}-{slot}", spec["opcode"], number,
                               data=spec["data"], off=spec["off"], param=spec["param"],
                               size=spec["size"], tag=spec["tag"], set_=spec["set_"],
                               source=spec["source"])
            selected_slot = fill_selected[slot]
            selected = None if selected_slot is None else task(entries[selected_slot], selected_slot)
            await s.send(tx, selected=selected)
            entries.append(tx)
        previous = None
        for slot in drain_order:
            tx = entries[slot]
            fire = await s.take(task(tx, slot))
            if previous is not None and spec["read_due"]:
                read_is(fire, previous)
            previous = tx
        if spec["read_due"]:
            read_is(await s.edge(), previous)
    await s.tail()
    s.finish()
