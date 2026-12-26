"""Constrained-random real-DUT scenarios for LqPAddrModule_1.

The random stimulus is reproducible from the task-requested native seed
(--toffee-ut-seed).  Each expected mask is computed by an independent
56 x 24 storage model maintained from accepted legal writes; no DUT internal
state is read and no expected value is derived from observed outputs.
"""

from __future__ import annotations

import random

import pytest

from transactions import QueryRequest, WriteBatch, WritePortCommand

ALL_SLOTS = 56
KEY_MASK = (1 << 24) - 1
ALL_SLOTS_MASK = (1 << ALL_SLOTS) - 1


def _task_seed(request) -> int:
    seed = int(request.config.getoption("toffee_ut_seed"))
    declared = dict(request.node.user_properties).get("toffee_ut_seed")
    assert declared == seed, (
        f"native fixture declared seed {declared!r} differs from requested seed {seed}"
    )
    assert 1 <= seed <= (1 << 31) - 1
    return seed


class TimelineCamModel:
    """Independent 56 x 24-bit CAM model keyed by accepted edge history.

    A write accepted at rising edge N becomes visible only after edge N+1,
    matching the candidate numWDelay=2 contract.  Consecutive accepted writes
    are queued by their own visibility edge so adjacent-cycle rewrites are
    modeled from the actual acceptance snapshots.
    """

    def __init__(self) -> None:
        self._visible: dict[int, int] = {}
        self._pending: dict[int, list[tuple[int, int]]] = {}

    @property
    def initialized_mask(self) -> int:
        mask = 0
        for slot in self._visible:
            mask |= 1 << slot
        return mask

    def visible_keys(self) -> list[int]:
        return list(self._visible.values())

    def key_of(self, slot: int) -> int:
        return self._visible[slot]

    def accept(self, acceptance, batch: WriteBatch) -> None:
        visible_edge = acceptance.edge.tick // 2 + 1
        for _port, slot, key in batch.enabled_writes:
            self._pending.setdefault(visible_edge, []).append((slot, key))

    def advance_to(self, edge: int) -> None:
        for pending_edge in sorted(e for e in self._pending if e <= edge):
            for slot, key in self._pending.pop(pending_edge):
                self._visible[slot] = key

    def expected_mask(self, query_key: int, check_line: int) -> int:
        if check_line == 0:
            hit = lambda stored: stored == query_key
        elif check_line == 1:
            hit = lambda stored: (stored >> 2) == (query_key >> 2)
        else:
            raise ValueError("check_line must be 0 or 1")
        mask = 0
        for slot, stored in self._visible.items():
            if hit(stored):
                mask |= 1 << slot
        return mask


def _batch(enabled_by_port, *, poison_addr, poison_data):
    ports = []
    for port in range(3):
        if port in enabled_by_port:
            slot, key = enabled_by_port[port]
            ports.append(WritePortCommand(True, slot, key))
        else:
            ports.append(WritePortCommand(False, poison_addr, poison_data))
    return WriteBatch.from_ports(ports)


async def _commit_normal(env, model, batch):
    acceptance = await env.write(batch)
    assert acceptance.accepted is True
    assert acceptance.edge.write == batch
    model.accept(acceptance, batch)
    snapshot = await env.wait_edges(1)
    model.advance_to(snapshot.tick // 2)
    assert env.outstanding_writes == 0
    return acceptance


async def _query_check(env, model, key0, line0, key1, line1, context):
    request = QueryRequest((key0, key1), (line0, line1))
    response = await env.query(request)
    assert response.request == request
    expected = (
        model.expected_mask(key0, line0),
        model.expected_mask(key1, line1),
    )
    env.checker.check(expected, response.masks, context=context)
    assert response.port_masks == expected
    return response, expected


def _random_key(rng: random.Random, model: TimelineCamModel) -> int:
    choice = rng.randrange(5)
    if choice == 0:
        return rng.getrandbits(24)
    if choice == 1:
        return rng.choice(model.visible_keys())
    if choice == 2:
        return rng.choice(model.visible_keys()) ^ (1 << rng.randrange(24))
    if choice == 3:
        return rng.choice((0, KEY_MASK))
    return rng.getrandbits(24)


def _random_query_key(rng: random.Random, model: TimelineCamModel):
    keys = model.visible_keys()
    kind = rng.randrange(6)
    if kind == 0:
        return rng.choice(keys), "exact"
    if kind == 1:
        return rng.choice(keys) ^ (1 << rng.randrange(24)), "bit_flip"
    if kind == 2:
        return rng.choice(keys) ^ rng.randrange(1, 4), "same_line_word"
    if kind == 3:
        return rng.getrandbits(24), "random"
    if kind == 4:
        return 0, "zero"
    return KEY_MASK, "ones"


async def _init_pool(env, model, rng):
    """Initialize all 56 slots with random legal multi-port writes."""
    slots = list(range(ALL_SLOTS))
    rng.shuffle(slots)
    shared = [rng.getrandbits(24) for _ in range(10)]
    keys = {}
    for index, slot in enumerate(slots):
        keys[slot] = shared[index % len(shared)] if index % 5 == 0 else rng.getrandbits(24)
    last_port: dict[int, int] = {}
    index = 0
    while index < len(slots):
        width = rng.choice((1, 2, 3))
        chunk = slots[index:index + width]
        index += len(chunk)
        port_ids = rng.sample(range(3), len(chunk))
        enabled = {port: (slot, keys[slot]) for port, slot in zip(port_ids, chunk)}
        batch = _batch(
            enabled,
            poison_addr=rng.randrange(64),
            poison_data=rng.getrandbits(24),
        )
        await _commit_normal(env, model, batch)
        for port, slot in zip(port_ids, chunk):
            last_port[slot] = port
    assert model.initialized_mask == ALL_SLOTS_MASK
    return keys, last_port


@pytest.mark.random
@pytest.mark.scenario("S-WRITE-MULTIPORT", "S-HOLD-DISABLED", "S-REUSE-ORDER")
async def test_random_multiport_hold_and_reuse_history(env, request):
    seed = _task_seed(request)
    rng = random.Random(seed ^ 0x5A17C0DE)
    model = TimelineCamModel()
    await env.reset()
    _keys, last_port = await _init_pool(env, model, rng)

    stats = {
        "two_port": 0,
        "three_port": 0,
        "poison_only": 0,
        "poison_oob": 0,
        "rewrites": 0,
        "adjacent_pairs": 0,
        "cross_port_rewrites": 0,
    }

    for step in range(24):
        if step % 7 == 3:
            # Disabled-only poison cycle, including an out-of-range poison address.
            if stats["poison_only"] == 0:
                poison_addr = 56 + rng.randrange(8)
            else:
                poison_addr = rng.choice((rng.randrange(56), 56 + rng.randrange(8)))
            poison_data = rng.getrandbits(24)
            batch = _batch({}, poison_addr=poison_addr, poison_data=poison_data)
            await _commit_normal(env, model, batch)
            stats["poison_only"] += 1
            if poison_addr >= 56:
                stats["poison_oob"] += 1
        elif step % 7 == 5:
            # Adjacent-cycle rewrite pair on consecutive rising edges.
            target = rng.randrange(56)
            prev_port = rng.randrange(3)
            new_port = rng.choice([p for p in range(3) if p != prev_port])
            old_key = model.key_of(target)
            new_key = rng.getrandbits(24)
            while new_key == old_key:
                new_key = rng.getrandbits(24)
            enabled1 = {prev_port: (target, old_key)}
            enabled2 = {new_port: (target, new_key)}
            third_ports = [p for p in range(3) if p not in (prev_port, new_port)]
            if third_ports and rng.random() < 0.5:
                extra_slot = rng.choice([s for s in range(56) if s != target])
                enabled1[third_ports[0]] = (extra_slot, rng.getrandbits(24))
            if third_ports and rng.random() < 0.5:
                extra_slot = rng.choice([s for s in range(56) if s != target])
                enabled2[third_ports[0]] = (extra_slot, rng.getrandbits(24))
            batch1 = _batch(
                enabled1,
                poison_addr=rng.randrange(64),
                poison_data=rng.getrandbits(24),
            )
            batch2 = _batch(
                enabled2,
                poison_addr=rng.randrange(64),
                poison_data=rng.getrandbits(24),
            )
            acceptances = await env.write_consecutive((batch1, batch2))
            assert len(acceptances) == 2
            assert acceptances[0].accepted is True
            assert acceptances[1].accepted is True
            assert acceptances[1].tick - acceptances[0].tick == 2
            for acceptance, batch in zip(acceptances, (batch1, batch2)):
                model.accept(acceptance, batch)
            last_edge = acceptances[-1].edge.tick // 2
            model.advance_to(last_edge)
            snapshot = await env.wait_edges(1)
            model.advance_to(snapshot.tick // 2)
            assert env.outstanding_writes == 0
            stats["adjacent_pairs"] += 1
            stats["rewrites"] += 1
            stats["cross_port_rewrites"] += 1
            for port, slot in (
                (prev_port, target),
                (new_port, target),
            ):
                last_port[slot] = port
        else:
            if step % 5 == 0:
                width = 3
            elif step % 5 == 1:
                width = 2
            else:
                width = rng.choice((1, 2, 3))
            slots = rng.sample(range(56), width)
            port_ids = rng.sample(range(3), width)
            enabled = {}
            for port, slot in zip(port_ids, slots):
                enabled[port] = (slot, _random_key(rng, model))
                stats["rewrites"] += 1
                if slot in last_port and last_port[slot] != port:
                    stats["cross_port_rewrites"] += 1
                last_port[slot] = port
            batch = _batch(
                enabled,
                poison_addr=rng.randrange(64),
                poison_data=rng.getrandbits(24),
            )
            await _commit_normal(env, model, batch)
            if width == 2:
                stats["two_port"] += 1
            elif width == 3:
                stats["three_port"] += 1

        key0, _label0 = _random_query_key(rng, model)
        key1, _label1 = _random_query_key(rng, model)
        await _query_check(
            env,
            model,
            key0,
            rng.randrange(2),
            key1,
            rng.randrange(2),
            f"random_history_step{step}",
        )

    finish = await env.finish(drain_cycles=2)
    assert finish.complete is True
    assert finish.drained is True
    assert finish.outstanding_writes == 0
    assert finish.idle_inputs_confirmed is True
    model.advance_to(finish.edge.tick // 2)
    snapshot = await env.wait_edges(1)
    model.advance_to(snapshot.tick // 2)
    await _query_check(
        env,
        model,
        model.key_of(rng.randrange(56)),
        0,
        model.key_of(rng.randrange(56)),
        1,
        "random_history_after_finish",
    )

    assert stats["three_port"] >= 1
    assert stats["two_port"] >= 1
    assert stats["poison_only"] >= 2
    assert stats["poison_oob"] >= 1
    assert stats["adjacent_pairs"] >= 2
    assert stats["cross_port_rewrites"] >= 1
    assert stats["rewrites"] >= 10


@pytest.mark.random
@pytest.mark.scenario("S-MATCH-SET", "S-PORTS-INDEPENDENT", "S-SCOPE-LINE")
async def test_random_match_sets_and_query_port_relations(env, request):
    seed = _task_seed(request)
    rng = random.Random(seed ^ 0x0BADC0DE)
    model = TimelineCamModel()
    await env.reset()
    await _init_pool(env, model, rng)

    shared_base = rng.getrandbits(24) & ~0x3
    chosen = [0, 55] + rng.sample(range(1, 55), 6)
    forced = [
        {
            0: (chosen[0], shared_base),
            1: (chosen[1], shared_base),
            2: (chosen[2], shared_base | 1),
        },
        {
            0: (chosen[3], shared_base | 2),
            1: (chosen[5], shared_base),
            2: (chosen[6], shared_base),
        },
    ]
    for enabled in forced:
        await _commit_normal(
            env,
            model,
            _batch(
                enabled,
                poison_addr=rng.randrange(64),
                poison_data=rng.getrandbits(24),
            ),
        )

    unique_slot = chosen[7]
    unique_key = rng.getrandbits(24)
    while (
        model.expected_mask(unique_key, 0) != 0
        or model.expected_mask(unique_key, 1) != 0
    ):
        unique_key = rng.getrandbits(24)
    await _commit_normal(
        env,
        model,
        _batch({0: (unique_slot, unique_key)}, poison_addr=0, poison_data=0),
    )
    miss_key = rng.getrandbits(24)
    while (
        model.expected_mask(miss_key, 0) != 0
        or model.expected_mask(miss_key, 1) != 0
    ):
        miss_key = rng.getrandbits(24)

    cross_bank_mask = (1 << chosen[0]) | (1 << chosen[1])
    candidates = [
        ("shared_key", shared_base),
        ("shared_word1", shared_base | 1),
        ("shared_word2", shared_base | 2),
        ("shared_word3", shared_base | 3),
        ("unique_key", unique_key),
        ("miss_key", miss_key),
        ("zero", 0),
        ("ones", KEY_MASK),
    ]
    stats = {
        "mode0": 0,
        "mode1": 0,
        "multi_exact": 0,
        "same_line_hit": 0,
        "same_line_miss": 0,
        "single_hit": 0,
        "zero_hit": 0,
        "cross_bank_hit": 0,
        "ports_differ": 0,
    }

    for step in range(48):
        if step < 8:
            label0, key0 = candidates[step]
            label1, key1 = candidates[(step + 4) % 8]
            line0, line1 = 0, 1
        elif step < 16:
            label0, key0 = candidates[step - 8]
            label1, key1 = candidates[(step - 8 + 4) % 8]
            line0, line1 = 1, 0
        else:
            key0, label0 = _random_query_key(rng, model)
            key1, label1 = _random_query_key(rng, model)
            line0, line1 = rng.randrange(2), rng.randrange(2)
        response, expected = await _query_check(
            env,
            model,
            key0,
            line0,
            key1,
            line1,
            f"random_query_step{step}_{label0}_{label1}",
        )
        for port, label, line, mask in (
            (0, label0, line0, response.port_masks[0]),
            (1, label1, line1, response.port_masks[1]),
        ):
            stats["mode0" if line == 0 else "mode1"] += 1
            if label == "shared_key" and line == 0:
                assert mask.bit_count() == 4
                stats["multi_exact"] += 1
            if label == "shared_word3":
                if line == 0:
                    assert mask == 0
                    stats["same_line_miss"] += 1
                else:
                    assert mask.bit_count() == 6
                    stats["same_line_hit"] += 1
            if label == "unique_key":
                assert mask == (1 << unique_slot)
                stats["single_hit"] += 1
            if label == "miss_key":
                assert mask == 0
                stats["zero_hit"] += 1
            if mask & cross_bank_mask == cross_bank_mask:
                stats["cross_bank_hit"] += 1
        if expected[0] != expected[1]:
            stats["ports_differ"] += 1

    finish = await env.finish(drain_cycles=2)
    assert finish.complete is True
    assert finish.drained is True
    assert finish.outstanding_writes == 0
    assert finish.idle_inputs_confirmed is True
    model.advance_to(finish.edge.tick // 2)
    snapshot = await env.wait_edges(1)
    model.advance_to(snapshot.tick // 2)
    await _query_check(
        env,
        model,
        shared_base,
        0,
        shared_base | 3,
        1,
        "random_query_after_finish",
    )

    assert stats["mode0"] > 0 and stats["mode1"] > 0
    assert stats["multi_exact"] >= 1
    assert stats["same_line_hit"] >= 1
    assert stats["same_line_miss"] >= 1
    assert stats["single_hit"] >= 1
    assert stats["zero_hit"] >= 1
    assert stats["cross_bank_hit"] >= 1
    assert stats["ports_differ"] >= 1
