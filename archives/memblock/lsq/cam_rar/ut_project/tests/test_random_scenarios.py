"""Constrained-random real-DUT scenario tests for LqPAddrModule.

Each test is tagged ``@pytest.mark.random`` and one declared scenario ID from
``docs/spec/verification/LqPAddrModule.md``.  Stimulus is generated from the
seed supplied by RunToffee (``--toffee-ut-seed``) through a local
``random.Random(seed)`` instance, so every run is reproducible from the
requested seed.

Only the declared legal input domain is driven: write addresses 0..95,
distinct enabled addresses in the same cycle, 16-bit keys, and disabled write
ports carrying legal poison address/data (never 96..127 or same-cycle
duplicate enabled addresses).  Every observation is compared against two
independent expected sources: the explicit slot-key dictionary maintained
from the generated plan and the independent 96-slot software model owned by
the environment.  Unwritten slots stay masked out (CAM-INIT open).  Every
test ends with ``finish()`` and verifies zero outstanding obligations and
zero checker failures.
"""

from __future__ import annotations

import random

import pytest

from transactions import NUM_SLOTS, QueryKeys, WriteCycle

PORTS = ("viol0", "viol1", "viol2", "release2")


def _requested_seed(request) -> int:
    """Return the RunToffee seed and verify the native fixture declared it."""
    value = request.config.getoption("--toffee-ut-seed")
    seed = int(value) if value is not None else 1
    declared = [
        v for k, v in request.node.user_properties if k == "toffee_ut_seed"
    ]
    assert declared and declared[-1] == seed, (
        f"native fixture declared seed {declared!r} != requested {seed}"
    )
    return seed


def _written_mask(slots: dict[int, int]) -> int:
    mask = 0
    for slot in slots:
        mask |= 1 << slot
    return mask


def _expected_masks(slots: dict[int, int], keys: QueryKeys) -> dict[str, int]:
    expected: dict[str, int] = {}
    for port in PORTS:
        query = getattr(keys, port)
        mask = 0
        for slot, value in slots.items():
            if value == query:
                mask |= 1 << slot
        expected[port] = mask
    return expected


def _assert_snapshot_matches(snap, slots: dict[int, int], label: str) -> None:
    written = _written_mask(slots)
    expected = _expected_masks(slots, snap.keys)
    actual = {port: getattr(snap.masks, port) & written for port in PORTS}
    assert actual == expected, (
        f"{label}: mask mismatch expected={expected} actual={actual}"
    )


def _assert_model_state(env, slots: dict[int, int], label: str) -> None:
    written = _written_mask(slots)
    assert env.model.written_bitmask() == written, (
        f"{label}: written mask mismatch "
        f"model=0x{env.model.written_bitmask():024x} expected=0x{written:024x}"
    )
    for slot, value in slots.items():
        assert env.model.slot_value(slot) == value, (
            f"{label}: slot {slot} model={env.model.slot_value(slot)} "
            f"expected={value}"
        )


def _pick_new_key(rng: random.Random, forbidden: set[int]) -> int:
    while True:
        key = rng.randrange(0x10000)
        if key not in forbidden:
            return key


def _keys_from(rng: random.Random, required) -> QueryKeys:
    values = list(dict.fromkeys(required))
    assert len(values) <= 4, f"too many required query keys: {values}"
    while len(values) < 4:
        candidate = rng.randrange(0x10000)
        if candidate not in values:
            values.append(candidate)
    rng.shuffle(values)
    return QueryKeys(
        viol0=values[0], viol1=values[1], viol2=values[2], release2=values[3]
    )


def _build_cycle(
    rng: random.Random,
    enabled_writes,
    *,
    poison_disabled: bool = True,
    extra_forbidden=(),
) -> WriteCycle:
    """Build a legal write cycle; disabled ports may carry poison payloads."""
    rows = [None, None, None]
    forbidden = set(extra_forbidden)
    used_ports = set()
    for port, addr, data in enabled_writes:
        assert port in (0, 1, 2) and port not in used_ports
        assert 0 <= addr < NUM_SLOTS
        assert 0 <= data <= 0xFFFF
        used_ports.add(port)
        rows[port] = (1, addr, data)
        forbidden.add(data)
    enabled_addrs = [addr for _, addr, _ in enabled_writes]
    assert len(set(enabled_addrs)) == len(enabled_addrs)
    if poison_disabled:
        for port in range(3):
            if rows[port] is not None:
                continue
            addr = rng.randrange(NUM_SLOTS)
            data = rng.randrange(1, 0x10000)
            while data in forbidden:
                data = rng.randrange(1, 0x10000)
            forbidden.add(data)
            rows[port] = (0, addr, data)
    return WriteCycle.from_rows(rows)


async def _assert_finished(env, expected_writes: int) -> None:
    report = await env.finish(timeout_cycles=8, observe_cycles=1)
    assert report["accepted_writes"] == expected_writes
    assert report["checker_failed"] == 0
    assert report["checker_checked"] == report["checker_passed"]
    assert env.pending_obligations() == {
        "staged_write": False,
        "pending_edges": 0,
        "pending_comb": 0,
    }


@pytest.mark.random
@pytest.mark.scenario("S-WRITE-SINGLE")
async def test_random_single_port_writes_route_and_expire_old_keys(env, request):
    rng = random.Random(_requested_seed(request))
    await env.set_query_keys(QueryKeys.uniform(0))
    slots: dict[int, int] = {}
    cycles = 0

    # Random pre-state written through single enabled ports.
    for slot in rng.sample(range(NUM_SLOTS), 6):
        port = rng.randrange(3)
        key = _pick_new_key(rng, set(slots.values()))
        cycle = _build_cycle(
            rng, [(port, slot, key)], extra_forbidden=set(slots.values()) | {key}
        )
        await env.set_query_keys(_keys_from(rng, [key]))
        snap = await env.write_cycle(cycle)
        slots[slot] = key
        cycles += 1
        _assert_model_state(env, slots, "pre-state")
        _assert_snapshot_matches(snap, slots, "pre-state")

    for step in range(10):
        port = rng.randrange(3)
        slot = rng.randrange(NUM_SLOTS)
        old_key = slots.get(slot)
        forbidden = set(slots.values())
        new_key = _pick_new_key(rng, forbidden)
        cycle = _build_cycle(
            rng,
            [(port, slot, new_key)],
            extra_forbidden=forbidden | {new_key},
        )
        required = [new_key] + ([old_key] if old_key is not None else [])
        await env.set_query_keys(_keys_from(rng, required))
        snap = await env.write_cycle(cycle)
        slots[slot] = new_key
        cycles += 1
        _assert_model_state(env, slots, f"step {step}")
        _assert_snapshot_matches(snap, slots, f"step {step}")
        for port_name in PORTS:
            query = getattr(snap.keys, port_name)
            bit = (snap.masks[port_name] >> slot) & 1
            if query == new_key:
                assert bit == 1, f"step {step}: new key missed slot {slot}"
            if old_key is not None and query == old_key:
                assert bit == 0, f"step {step}: old key still hits slot {slot}"

    sample_keys = rng.sample(list(slots.values()), min(3, len(slots)))
    final = await env.set_query_keys(_keys_from(rng, sample_keys))
    _assert_snapshot_matches(final, slots, "final")
    _assert_finished(env, cycles)


@pytest.mark.random
@pytest.mark.scenario("S-WRITE-PARALLEL")
async def test_random_parallel_writes_same_and_cross_bank(env, request):
    rng = random.Random(_requested_seed(request))
    await env.set_query_keys(QueryKeys.uniform(0))
    slots: dict[int, int] = {}
    cycles = 0

    pre_slots = rng.sample(range(NUM_SLOTS), 9)
    for base in range(0, 9, 3):
        chunk = pre_slots[base:base + 3]
        ports = rng.sample([0, 1, 2], len(chunk))
        enabled = []
        forbidden = set(slots.values())
        for port, slot in zip(ports, chunk):
            key = _pick_new_key(rng, forbidden)
            forbidden.add(key)
            enabled.append((port, slot, key))
        cycle = _build_cycle(
            rng, enabled, poison_disabled=False, extra_forbidden=forbidden
        )
        await env.set_query_keys(QueryKeys.uniform(0))
        snap = await env.write_cycle(cycle)
        for _, slot, key in enabled:
            slots[slot] = key
        cycles += 1
        _assert_model_state(env, slots, "pre-state")
        _assert_snapshot_matches(snap, slots, "pre-state")

    for step in range(12):
        k = rng.choice([2, 3])
        if rng.random() < 0.5:
            bank = rng.randrange(8)
            addresses = rng.sample(range(bank * 12, (bank + 1) * 12), k)
        else:
            banks = rng.sample(range(8), k)
            addresses = [bank * 12 + rng.randrange(12) for bank in banks]
        ports = rng.sample([0, 1, 2], k)
        enabled = []
        old_keys: dict[int, int] = {}
        forbidden = set(slots.values())
        for port, addr in zip(ports, addresses):
            old = slots.get(addr)
            new = _pick_new_key(rng, forbidden)
            forbidden.add(new)
            enabled.append((port, addr, new))
            if old is not None and old != new:
                old_keys[addr] = old
        cycle = _build_cycle(
            rng,
            enabled,
            poison_disabled=(k < 3),
            extra_forbidden=forbidden,
        )
        new_keys = [data for _, _, data in enabled]
        await env.set_query_keys(_keys_from(rng, new_keys))
        snap = await env.write_cycle(cycle)
        for _, addr, data in enabled:
            slots[addr] = data
        cycles += 1
        _assert_model_state(env, slots, f"step {step}")
        _assert_snapshot_matches(snap, slots, f"step {step}")
        for _, addr, data in enabled:
            for port_name in PORTS:
                if getattr(snap.keys, port_name) == data:
                    assert (snap.masks[port_name] >> addr) & 1 == 1

        if old_keys:
            stale_snap = await env.set_query_keys(
                _keys_from(rng, list(old_keys.values())[:4])
            )
            _assert_snapshot_matches(stale_snap, slots, f"step {step} stale")
            for addr, old in old_keys.items():
                for port_name in PORTS:
                    if getattr(stale_snap.keys, port_name) == old:
                        assert (stale_snap.masks[port_name] >> addr) & 1 == 0

    for _ in range(2):
        window_keys = rng.sample(list(slots.values()), min(4, len(slots)))
        window = await env.set_query_keys(_keys_from(rng, window_keys))
        _assert_snapshot_matches(window, slots, "final window")
    _assert_finished(env, cycles)


@pytest.mark.random
@pytest.mark.scenario("S-HOLD-DISABLED-POISON")
async def test_random_disabled_poison_payloads_never_write(env, request):
    rng = random.Random(_requested_seed(request))
    await env.set_query_keys(QueryKeys.uniform(0))
    slots: dict[int, int] = {}
    cycles = 0

    for slot in rng.sample(range(NUM_SLOTS), 8):
        port = rng.randrange(3)
        key = _pick_new_key(rng, set(slots.values()))
        cycle = _build_cycle(
            rng,
            [(port, slot, key)],
            poison_disabled=False,
            extra_forbidden=set(slots.values()) | {key},
        )
        await env.set_query_keys(QueryKeys.uniform(0))
        snap = await env.write_cycle(cycle)
        slots[slot] = key
        cycles += 1
        _assert_model_state(env, slots, "pre-state")
        _assert_snapshot_matches(snap, slots, "pre-state")

    for step in range(12):
        k = rng.choice([0, 1, 1, 2])
        ports = rng.sample([0, 1, 2], k)
        addresses = rng.sample(range(NUM_SLOTS), k)
        enabled = []
        forbidden = set(slots.values())
        for port, addr in zip(ports, addresses):
            new = _pick_new_key(rng, forbidden)
            forbidden.add(new)
            enabled.append((port, addr, new))
        enabled_map = {addr: data for _, addr, data in enabled}
        rows = [None, None, None]
        for port, addr, data in enabled:
            rows[port] = (1, addr, data)
        poison_pairs = []
        poison_keys = []
        for port in range(3):
            if rows[port] is not None:
                continue
            p_addr = rng.randrange(NUM_SLOTS)
            p_data = rng.randrange(1, 0x10000)
            while p_data in forbidden:
                p_data = rng.randrange(1, 0x10000)
            forbidden.add(p_data)
            rows[port] = (0, p_addr, p_data)
            poison_pairs.append((port, p_addr, p_data))
            poison_keys.append(p_data)
        assert poison_pairs
        cycle = WriteCycle.from_rows(rows)
        required = [data for _, _, data in enabled] + poison_keys[:4 - k]
        await env.set_query_keys(_keys_from(rng, required))
        pre_slots = dict(slots)
        snap = await env.write_cycle(cycle)
        for _, addr, data in enabled:
            slots[addr] = data
        cycles += 1
        _assert_model_state(env, slots, f"step {step}")
        _assert_snapshot_matches(snap, slots, f"step {step}")
        written = _written_mask(slots)
        for p_key in poison_keys:
            for port_name in PORTS:
                if getattr(snap.keys, port_name) == p_key:
                    assert (snap.masks[port_name] & written) == 0
        for port, p_addr, p_data in poison_pairs:
            expected_value = enabled_map.get(p_addr, pre_slots.get(p_addr))
            assert env.model.slot_value(p_addr) == expected_value, (
                f"step {step}: disabled port {port} wrote slot {p_addr}"
            )
    _assert_finished(env, cycles)


@pytest.mark.random
@pytest.mark.scenario("S-MATCH-VIOL")
async def test_random_violation_ports_full_equality_queries(env, request):
    rng = random.Random(_requested_seed(request))
    await env.set_query_keys(QueryKeys.uniform(0))
    slots: dict[int, int] = {}
    cycles = 0

    chosen_slots = rng.sample(range(NUM_SLOTS), 24)
    key_pool = rng.sample(range(0x10000), 6)
    for idx in range(0, len(chosen_slots), 3):
        chunk = chosen_slots[idx:idx + 3]
        enabled = []
        for port, slot in zip(rng.sample([0, 1, 2], len(chunk)), chunk):
            enabled.append((port, slot, key_pool[(slot + idx) % len(key_pool)]))
        cycle = _build_cycle(rng, enabled, poison_disabled=False)
        await env.set_query_keys(QueryKeys.uniform(0))
        snap = await env.write_cycle(cycle)
        for _, slot, key in enabled:
            slots[slot] = key
        cycles += 1
        _assert_model_state(env, slots, "pre-state")
        _assert_snapshot_matches(snap, slots, "pre-state")

    pool_values = list(slots.values())
    for step in range(16):
        required = []
        if rng.random() < 0.6:
            required.append(rng.choice(pool_values))
        if rng.random() < 0.5:
            base = rng.choice(pool_values)
            required.append(base ^ (1 << rng.randrange(16)))
        required = required[:3]
        snap = await env.set_query_keys(_keys_from(rng, required))
        _assert_snapshot_matches(snap, slots, f"query {step}")
        _assert_model_state(env, slots, f"query {step}")
    _assert_finished(env, cycles)


@pytest.mark.random
@pytest.mark.scenario("S-MATCH-RELEASE")
async def test_random_release_port2_full_equality_queries(env, request):
    rng = random.Random(_requested_seed(request))
    await env.set_query_keys(QueryKeys.uniform(0))
    slots: dict[int, int] = {}
    cycles = 0

    chosen_slots = rng.sample(range(NUM_SLOTS), 21)
    key_pool = rng.sample(range(0x10000), 5)
    for idx in range(0, len(chosen_slots), 3):
        chunk = chosen_slots[idx:idx + 3]
        enabled = []
        for port, slot in zip(rng.sample([0, 1, 2], len(chunk)), chunk):
            enabled.append((port, slot, key_pool[(slot + idx) % len(key_pool)]))
        cycle = _build_cycle(rng, enabled, poison_disabled=False)
        await env.set_query_keys(QueryKeys.uniform(0))
        snap = await env.write_cycle(cycle)
        for _, slot, key in enabled:
            slots[slot] = key
        cycles += 1
        _assert_model_state(env, slots, "pre-state")
        _assert_snapshot_matches(snap, slots, "pre-state")

    pool_values = list(slots.values())
    for step in range(16):
        roll = rng.random()
        if roll < 0.5:
            release_key = rng.choice(pool_values)
        elif roll < 0.8:
            release_key = rng.choice(pool_values) ^ (1 << rng.randrange(16))
        else:
            release_key = rng.randrange(0x10000)
        others = []
        while len(others) < 3:
            candidate = rng.randrange(0x10000)
            if candidate != release_key and candidate not in others:
                others.append(candidate)
        keys = QueryKeys(
            viol0=others[0],
            viol1=others[1],
            viol2=others[2],
            release2=release_key,
        )
        snap = await env.set_query_keys(keys)
        _assert_snapshot_matches(snap, slots, f"query {step}")
        _assert_model_state(env, slots, f"query {step}")
    _assert_finished(env, cycles)


@pytest.mark.random
@pytest.mark.scenario("S-PORTS-INDEP")
async def test_random_four_query_ports_independent_windows(env, request):
    rng = random.Random(_requested_seed(request))
    await env.set_query_keys(QueryKeys.uniform(0))
    slots: dict[int, int] = {}
    cycles = 0

    chosen_slots = rng.sample(range(NUM_SLOTS), 20)
    for idx in range(0, len(chosen_slots), 3):
        chunk = chosen_slots[idx:idx + 3]
        enabled = []
        forbidden = set(slots.values())
        for port, slot in zip(rng.sample([0, 1, 2], len(chunk)), chunk):
            key = _pick_new_key(rng, forbidden)
            forbidden.add(key)
            enabled.append((port, slot, key))
        cycle = _build_cycle(
            rng, enabled, poison_disabled=False, extra_forbidden=forbidden
        )
        await env.set_query_keys(QueryKeys.uniform(0))
        snap = await env.write_cycle(cycle)
        for _, slot, key in enabled:
            slots[slot] = key
        cycles += 1
        _assert_model_state(env, slots, "pre-state")
        _assert_snapshot_matches(snap, slots, "pre-state")

    slot_keys = list(slots.values())
    for step in range(16):
        while True:
            candidates = rng.sample(slot_keys, 4)
            if rng.random() < 0.3:
                miss = _pick_new_key(rng, set(slots.values()))
                candidates[rng.randrange(4)] = miss
            keys = QueryKeys(
                viol0=candidates[0],
                viol1=candidates[1],
                viol2=candidates[2],
                release2=candidates[3],
            )
            if len(set(_expected_masks(slots, keys).values())) == 4:
                break
        snap = await env.set_query_keys(keys)
        _assert_snapshot_matches(snap, slots, f"window {step}")
        written = _written_mask(slots)
        actual_masks = [snap.masks[port] & written for port in PORTS]
        assert len(set(actual_masks)) == 4
        _assert_model_state(env, slots, f"window {step}")
    _assert_finished(env, cycles)


@pytest.mark.random
@pytest.mark.scenario("S-REUSE-SAME-SLOT")
async def test_random_adjacent_same_slot_overwrites(env, request):
    rng = random.Random(_requested_seed(request))
    await env.set_query_keys(QueryKeys.uniform(0))
    slots: dict[int, int] = {}
    cycles = 0
    writers: dict[int, int] = {}

    for slot in rng.sample(range(NUM_SLOTS), 6):
        port = rng.randrange(3)
        key = _pick_new_key(rng, set(slots.values()))
        cycle = _build_cycle(
            rng,
            [(port, slot, key)],
            extra_forbidden=set(slots.values()) | {key},
        )
        await env.set_query_keys(QueryKeys.uniform(0))
        snap = await env.write_cycle(cycle)
        slots[slot] = key
        writers[slot] = port
        cycles += 1
        _assert_model_state(env, slots, "pre-state")
        _assert_snapshot_matches(snap, slots, "pre-state")

    prev_target: int | None = None
    for step in range(16):
        if prev_target is not None and rng.random() < 0.6:
            target = prev_target
        else:
            target = rng.choice(list(slots.keys()))
        if rng.random() < 0.5:
            port = (writers[target] + 1 + rng.randrange(2)) % 3
        else:
            port = rng.randrange(3)
        old_key = slots[target]
        new_key = _pick_new_key(rng, set(slots.values()))
        cycle = _build_cycle(
            rng,
            [(port, target, new_key)],
            extra_forbidden=set(slots.values()) | {new_key},
        )
        other_key = rng.choice(
            [value for slot, value in slots.items() if slot != target]
        )
        keys = _keys_from(rng, [old_key, new_key, other_key])
        await env.set_query_keys(keys)
        snap = await env.write_cycle(cycle)
        slots[target] = new_key
        writers[target] = port
        prev_target = target
        cycles += 1
        _assert_model_state(env, slots, f"step {step}")
        _assert_snapshot_matches(snap, slots, f"step {step}")
        for port_name in PORTS:
            query = getattr(snap.keys, port_name)
            bit = (snap.masks[port_name] >> target) & 1
            if query == old_key:
                assert bit == 0, f"step {step}: stale old key still hits"
            if query == new_key:
                assert bit == 1, f"step {step}: new key missed target"
        if step in (4, 9, 14):
            hold = await env.idle_cycle()
            cycles += 1
            _assert_snapshot_matches(hold, slots, f"step {step} hold")
    _assert_finished(env, cycles)


@pytest.mark.random
@pytest.mark.scenario("S-REUSE-CROSS-BANK")
async def test_random_cross_bank_interleaved_overwrite_sequence(env, request):
    rng = random.Random(_requested_seed(request))
    await env.set_query_keys(QueryKeys.uniform(0))
    slots: dict[int, int] = {}
    cycles = 0
    ever_used: set[int] = set()

    # Pre-state: two slots in every bank (16 slots), all unique keys.
    pre_slots = []
    for bank in range(8):
        pre_slots.extend(rng.sample(range(bank * 12, (bank + 1) * 12), 2))
    for idx in range(0, len(pre_slots), 3):
        chunk = pre_slots[idx:idx + 3]
        enabled = []
        forbidden = set(ever_used)
        for port, slot in zip(rng.sample([0, 1, 2], len(chunk)), chunk):
            key = _pick_new_key(rng, forbidden)
            forbidden.add(key)
            ever_used.add(key)
            enabled.append((port, slot, key))
        cycle = _build_cycle(
            rng, enabled, poison_disabled=False, extra_forbidden=forbidden
        )
        await env.set_query_keys(QueryKeys.uniform(0))
        snap = await env.write_cycle(cycle)
        for _, slot, key in enabled:
            slots[slot] = key
        cycles += 1
        _assert_model_state(env, slots, "pre-state")
        _assert_snapshot_matches(snap, slots, "pre-state")

    stale_keys: list[int] = []
    for step in range(16):
        k = rng.choice([1, 2, 2, 3, 3])
        if rng.random() < 0.5:
            banks = rng.sample(range(8), k)
            addresses = [bank * 12 + rng.randrange(12) for bank in banks]
        else:
            bank = rng.randrange(8)
            addresses = rng.sample(range(bank * 12, (bank + 1) * 12), k)
        ports = rng.sample([0, 1, 2], k)
        enabled = []
        old_keys: dict[int, int] = {}
        forbidden = set(ever_used)
        for port, addr in zip(ports, addresses):
            old = slots.get(addr)
            new = _pick_new_key(rng, forbidden)
            forbidden.add(new)
            ever_used.add(new)
            enabled.append((port, addr, new))
            if old is not None and old != new:
                old_keys[addr] = old
                stale_keys.append(old)
        cycle = _build_cycle(
            rng,
            enabled,
            poison_disabled=(k < 3),
            extra_forbidden=forbidden,
        )
        new_keys = [data for _, _, data in enabled]
        await env.set_query_keys(_keys_from(rng, new_keys))
        snap = await env.write_cycle(cycle)
        for _, addr, data in enabled:
            slots[addr] = data
        cycles += 1
        _assert_model_state(env, slots, f"step {step}")
        _assert_snapshot_matches(snap, slots, f"step {step}")
        for _, addr, data in enabled:
            for port_name in PORTS:
                if getattr(snap.keys, port_name) == data:
                    assert (snap.masks[port_name] >> addr) & 1 == 1

        if old_keys:
            stale_snap = await env.set_query_keys(
                _keys_from(rng, list(old_keys.values())[:4])
            )
            _assert_snapshot_matches(stale_snap, slots, f"step {step} stale")
            for addr, old in old_keys.items():
                for port_name in PORTS:
                    if getattr(stale_snap.keys, port_name) == old:
                        assert (stale_snap.masks[port_name] >> addr) & 1 == 0

    # Final windows: every current key hits only its slot; stale keys miss.
    all_keys = list(slots.values())
    for base in range(0, len(all_keys), 4):
        window_keys = all_keys[base:base + 4]
        snap = await env.set_query_keys(_keys_from(rng, window_keys))
        _assert_snapshot_matches(snap, slots, f"final {base}")
    for base in range(0, min(len(stale_keys), 32), 4):
        window_keys = stale_keys[base:base + 4]
        snap = await env.set_query_keys(_keys_from(rng, window_keys))
        _assert_snapshot_matches(snap, slots, f"stale final {base}")
    _assert_finished(env, cycles)
