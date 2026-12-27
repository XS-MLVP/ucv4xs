"""Seeded samples of wide values and bounded histories, not new protocol rules."""

from dataclasses import replace
from random import Random

import pytest

from suites.cache.l2.testbenches.sink_c.env.transactions import MshrLevel
from .sink_c_schedule import IDLE_IMAGE, Schedule, beats, read_is, task

pytestmark = pytest.mark.random


def vectors(rng, *specs):
    """O1: distinct address keys, sources and data, all independent of actuals."""
    result = []
    tags = rng.sample(range(1 << 30), len(specs))
    sets = rng.sample(range(1 << 10), len(specs))
    sources = rng.sample(range(256), len(specs))
    for index, ((uid, op, error), tag, set_, source) in enumerate(zip(specs, tags, sets, sources)):
        address = (tag * 1024 + set_) * 256
        pair = beats(op, index, source=source, address=address, corrupt=error)
        if op & 1:
            # Preserve distinct per-UID halves even if random portions collide.
            pair = tuple(replace(beat, data=(rng.getrandbits(248) << 8) | (2 * index + pos))
                         for pos, beat in enumerate(pair))
        result.append(((uid, pair), (tag, set_)))
        data = ','.join(f'{beat.data:064x}' for beat in pair)
        print(f"draw {uid}: op={op} corrupt={error} source={source:#04x} "
              f"tag={tag:#010x} set={set_:#05x} addr={address:#014x} data={data}")
    return result


def row(lane, key):
    """O3: explicitly assigned lane and key; neither comes from a task output."""
    tag, set_ = key
    return MshrLevel(lane, 1, 1, set_, tag)


@pytest.mark.scenario("S-SC-BEAT-HISTORY", "S-SC-PROBE-PROJECTION", "S-SC-RELEASE-PAIR")
async def test_release_gaps(sink_c_env, sink_c_native_seed):
    rng = Random(f"sink_c:{sink_c_native_seed}:release-gaps")
    (a, _), (b, _) = vectors(rng, ("release-a", 5, 0), ("release-b", 5, 1))
    gaps = rng.sample(range(2, 7), 2)
    s = Schedule(sink_c_env, 17)
    # Fixed empty-queue release class. Keep corrupt controls paired across beats;
    # two successive transactions distinguish stale low-half reuse from packing.
    for tx, gap in zip((a, b), gaps):
        print(f"draw {tx[0]}: bubbles={gap}")
        await s.edge(tx=tx)
        for _ in range(gap):
            await s.edge(idle_c=replace(IDLE_IMAGE, data=rng.getrandbits(256)))
        await s.edge(tx=tx, pos=1)
    await s.tail()
    s.finish()


@pytest.mark.scenario("S-SC-FIELDS-PROJECTION")
async def test_task_live_input_changes(sink_c_env, sink_c_native_seed):
    rng = Random(f"sink_c:{sink_c_native_seed}:task-fields")
    (old, old_key), (new, new_key) = vectors(rng, ("old-pair", 7, 1), ("new-single", 6, 1))
    s = Schedule(sink_c_env, 6)
    await s.send(old)
    old_fire = await s.take(task(old, 0), tx=new)
    new_fire = await s.take(task(new, 1))
    read_is(new_fire, old)
    for edge, tx, (tag, set_), err in ((old_fire, old, old_key, (0, 1)),
                                        (new_fire, new, new_key, (1, 0))):
        t = edge.pre.task
        assert (t("tag"), t("set"), t("off"), t("sourceId"), t("denied"), t("corrupt")) == (
            tag, set_, 0, tx[1][-1].source, *err,
        )
    await s.tail()
    s.finish()


@pytest.mark.scenario("S-SC-WAIT-HISTORY")
async def test_nonaccepting_wait_duration(sink_c_env, sink_c_native_seed):
    # Retain the earlier leaf-port projection probe.
    await check_nonaccepting_wait_duration(sink_c_env, sink_c_native_seed, opcode=2)


@pytest.mark.scenario("S-SC-WAIT-HISTORY")
async def test_nonaccepting_release_wait_duration(sink_c_env, sink_c_native_seed):
    await check_nonaccepting_wait_duration(sink_c_env, sink_c_native_seed, opcode=6)


async def check_nonaccepting_wait_duration(sink_c_env, sink_c_native_seed, *, opcode):
    rng = Random(f"sink_c:{sink_c_native_seed}:wait")
    waits = rng.sample(range(2, 8), 3)
    print(f"draw quiet durations: opcode={opcode} local={waits[0]} "
          f"global={waits[1]} empty={waits[2]}")
    s = Schedule(sink_c_env, 42)
    for mode, count, duration, order in (
        ("local", 2, waits[0], (0, 1)),
        ("global", 3, waits[1], (2, 0, 1)),
        ("empty", 3, waits[2], (0, 2, 1)),
    ):
        await s.reset()
        # O2: preserve directed discriminating orders; add only non-handshake edges.
        if mode == "empty":
            seed_tx = ("accepted-low", beats(opcode, 8))
            await s.send(seed_tx)
            await s.take(task(seed_tx, 0))
            for _ in range(duration):
                await s.edge(ready=True)
        queued = await s.fill(count, opcodes=(opcode,) * count, prefer_high=mode != "empty")
        if mode != "empty":
            for _ in range(duration):
                await s.edge(selected=queued[order[0]])
        await s.drain(queued, order)
    await s.tail()
    s.finish()


@pytest.mark.scenario("S-SC-REFILL-QUAL")
async def test_refill_key_controls(sink_c_env, sink_c_native_seed):
    rng = Random(f"sink_c:{sink_c_native_seed}:refill-keys")
    (template, key), = vectors(rng, ("qual", 7, 0))
    lane = rng.randrange(16)
    set_bit, tag_bit = rng.randrange(10), rng.randrange(30)
    print(f"draw qualification: lane={lane} set_bit={set_bit} tag_bit={tag_bit}")
    hit = row(lane, key)
    s = Schedule(sink_c_env, 15)
    # Replay the same accepted transaction and lane; vary only one key bit.
    # Correct behavior writes once on the hit and never on either near miss.
    for mode, level, expected_lane in (
        ("hit", hit, lane),
        ("set-miss", replace(hit, set=hit.set ^ (1 << set_bit)), None),
        ("tag-miss", replace(hit, tag=hit.tag ^ (1 << tag_bit)), None),
    ):
        tx = (mode, template[1])
        await s.send(tx)
        await s.take(task(tx, 0), mshr=level, lane=expected_lane)
        read_is(await s.edge(), tx)
    await s.tail()
    s.finish()


@pytest.mark.scenario("S-SC-REFILL-STREAM", "S-SC-READ-PIPE")
async def test_adjacent_refills_and_reads(sink_c_env, sink_c_native_seed):
    rng = Random(f"sink_c:{sink_c_native_seed}:refill-stream")
    (x, _), (a, a_key), (b, b_key) = vectors(rng, ("old-read", 7, 0), ("A", 7, 0), ("B", 7, 0))
    a_lane, b_lane = rng.sample(range(16), 2)
    print(f"draw adjacent single matches: A.lane={a_lane} B.lane={b_lane}")
    s = Schedule(sink_c_env, 12)
    await s.send(x)
    await s.take(task(x, 0))
    read_is(await s.edge(), x)
    await s.send(a)
    await s.send(b, selected=task(a, 0))
    # E+ still belongs to X on the read interface but to A on refill.
    read_is(await s.take(task(a, 0), mshr=row(a_lane, a_key), lane=a_lane), x)
    read_is(await s.take(task(b, 1), mshr=row(b_lane, b_key), lane=b_lane), a)
    read_is(await s.edge(), b)
    await s.tail()
    s.finish()
