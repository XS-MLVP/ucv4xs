"""Constrained-random scenario tests for BankedDataArray on the real native DUT.

Every node derives legal low-address stimulus from the pytest fixture seed,
keeps the same independent row/conflict expected values and completion
obligations as the directed scenarios, and relies on the single checker
consumer for comparison and settlement.  Randomness is only used where it
expands input/history/combination space beyond the exhaustive directed
samples; the per-scenario disposition is recorded in
docs/reviews/BankedDataArray-stage-evidence.md.
"""

from __future__ import annotations

import random

import pytest

from transactions import (
    BANK_MASK_ALL,
    ReadlineControl,
    ReadlineRequest,
    ReadRequest,
    WriteRequest,
    low_addr,
    way_en_for,
)

SET_CHOICES = tuple(range(0, 64))
WINDOW_BASES = (0, 8, 16, 24)


def _read_req(
    port: int,
    *,
    set_index: int,
    base: int,
    way: int,
    bank_mask: int,
    byte_sel: int = 0,
    lqidx_flag: int = 0,
    lqidx_value: int = 0,
) -> ReadRequest:
    addr = low_addr(set_index, byte_sel) | ((base // 8) << 4)
    return ReadRequest(
        port=port,
        addr=addr,
        addr_dup=addr,
        way_en=way_en_for(way),
        bank_mask=bank_mask,
        lqidx_flag=lqidx_flag,
        lqidx_value=lqidx_value,
    )


def _need_row(rows: dict[tuple[int, int, int], int], key, rng: random.Random) -> int:
    if key not in rows:
        rows[key] = rng.randrange(1 << 16)
    return rows[key]


async def _prime_rows(env, rows: dict[tuple[int, int, int], int]) -> None:
    grouped: dict[tuple[int, int], dict[int, int]] = {}
    for (set_index, way, bank), data in rows.items():
        grouped.setdefault((set_index, way), {})[bank] = data
    for (set_index, way), bank_data in sorted(grouped.items()):
        banks = sorted(bank_data)
        for start in range(0, len(banks), 8):
            chunk = banks[start : start + 8]
            entries = {
                bank: (low_addr(set_index), way, bank_data[bank])
                for bank in chunk
            }
            out = await env.write(WriteRequest.multi_bank(entries))
            assert out.valid is True
            assert out.committed is True
            assert out.selected_banks == tuple(chunk)


async def _load_read(env, request: ReadRequest):
    out = await env.read(request)
    expected_flags = [False, False, False]
    expected_flags[request.port] = True
    assert out.accepted == tuple(expected_flags)
    resp = env.read_response(request.port)
    assert resp is not None
    return resp


async def _readline_capture(env, request: ReadlineRequest):
    await env.readline(request)
    resp = env.readline_response()
    assert resp is not None
    return resp


@pytest.mark.random
@pytest.mark.scenario("S-ECC-ROUNDTRIP-PATTERN")
async def test_random_ecc_roundtrip_patterns(env, seed):
    rng = random.Random(seed)
    await env.idle(1)
    set_index = rng.randrange(0, 64)
    pairs = []
    seen = set()
    while len(pairs) < 8:
        key = (rng.randrange(0, 4), rng.randrange(0, 32))
        if key not in seen:
            seen.add(key)
            pairs.append(key)
    patterns = rng.sample(range(0, 1 << 16), len(pairs))
    rows = {}
    for (way, bank), pattern in zip(pairs, patterns):
        rows[(set_index, way, bank)] = pattern
    await _prime_rows(env, rows)
    await env.idle(1)

    for (way, bank), pattern in zip(pairs, patterns):
        base = (bank // 8) * 8
        slot = bank - base
        port = rng.randrange(3)
        resp = await _load_read(
            env,
            _read_req(
                port,
                set_index=set_index,
                base=base,
                way=way,
                bank_mask=1 << bank,
            ),
        )
        assert resp.slots[slot] == pattern
        line = await _readline_capture(
            env,
            ReadlineRequest(addr=low_addr(set_index), rmask=1 << bank, way=way),
        )
        assert line.raw_data[bank] == pattern
        assert line.error_mask[bank] == 0
        assert line.correctable[bank] == 0
        assert line.uncorrectable[bank] == 0

    await env.finish()
    counts = env.checker.counts
    assert counts["write_commits"] >= len(pairs)
    assert counts["read_slots_compared"] >= len(pairs)
    assert counts["line_compared_banks"] >= len(pairs)
    assert counts["line_ecc_checks"] >= len(pairs)


@pytest.mark.random
@pytest.mark.scenario("S-ECC-ROUNDTRIP-ALL-ROWS")
async def test_random_ecc_roundtrip_all_rows(env, seed):
    rng = random.Random(seed)
    await env.idle(1)
    sets = rng.sample(SET_CHOICES, 2)
    values = rng.sample(range(0, 1 << 16), len(sets) * 128)
    rows = {}
    index = 0
    for set_index in sets:
        for way in range(4):
            for bank in range(32):
                rows[(set_index, way, bank)] = values[index]
                index += 1
    await _prime_rows(env, rows)
    await env.idle(1)

    load_covered = set()
    line_covered = set()
    for set_index in sets:
        for way in range(4):
            for base in WINDOW_BASES:
                port = rng.randrange(3)
                resp = await _load_read(
                    env,
                    _read_req(
                        port,
                        set_index=set_index,
                        base=base,
                        way=way,
                        bank_mask=0xFF << base,
                    ),
                )
                for slot in range(8):
                    bank = base + slot
                    assert resp.slots[slot] == rows[(set_index, way, bank)]
                    load_covered.add((set_index, way, bank))
        for way in rng.sample(range(4), 4):
            resp = await _readline_capture(
                env,
                ReadlineRequest(
                    addr=low_addr(set_index),
                    rmask=BANK_MASK_ALL,
                    way=way,
                ),
            )
            for bank in range(32):
                assert resp.raw_data[bank] == rows[(set_index, way, bank)]
                assert resp.error_mask[bank] == 0
                assert resp.correctable[bank] == 0
                assert resp.uncorrectable[bank] == 0
                line_covered.add((set_index, way, bank))
    assert len(load_covered) == len(sets) * 128
    assert len(line_covered) == len(sets) * 128
    assert load_covered == line_covered

    await env.finish()
    counts = env.checker.counts
    assert counts["write_commits"] >= len(sets) * 128
    assert counts["read_slots_compared"] >= len(sets) * 128
    assert counts["line_compared_banks"] >= len(sets) * 128
    assert counts["line_ecc_checks"] >= len(sets) * 128


@pytest.mark.random
@pytest.mark.scenario("S-READ-WINDOW-BASE")
async def test_random_read_window_base(env, seed):
    rng = random.Random(seed)
    await env.idle(1)
    sets = rng.sample(SET_CHOICES, 4)
    rows = {}
    reads = []
    for i in range(24):
        port = rng.randrange(3)
        set_index = rng.choice(sets)
        base = WINDOW_BASES[i % 4]
        way = rng.randrange(4)
        byte_sel = rng.randrange(2)
        kind = (i // 4) % 4
        if kind == 0:
            mask = 0
        elif kind == 1:
            mask = 1 << rng.randrange(32)
        elif kind == 2:
            mask = rng.randrange(1, 1 << 32)
        else:
            in_window = rng.randrange(0, 256) << base
            out_window = (
                rng.randrange(0, 1 << 32) & ~(0xFF << base) & BANK_MASK_ALL
            )
            mask = in_window | out_window
        # bankMask bits enable absolute banks even outside the 8-slot window;
        # prime every mask-selected row so delayed ECC flags stay clean.
        for bank in range(32):
            if mask & (1 << bank):
                _need_row(rows, (set_index, way, bank), rng)
        reads.append((port, set_index, base, way, byte_sel, mask))
    await _prime_rows(env, rows)
    await env.idle(1)

    expected_compares = 0
    for port, set_index, base, way, byte_sel, mask in reads:
        resp = await _load_read(
            env,
            _read_req(
                port,
                set_index=set_index,
                base=base,
                way=way,
                bank_mask=mask,
                byte_sel=byte_sel,
            ),
        )
        for slot in range(8):
            bank = base + slot
            if mask & (1 << bank):
                assert resp.slots[slot] == rows[(set_index, way, bank)]
                expected_compares += 1
    await env.finish()
    counts = env.checker.counts
    assert counts["read_slots_compared"] >= expected_compares
    assert counts["read_accepts"] >= len(reads)


@pytest.mark.random
@pytest.mark.scenario("S-READ-WINDOW-PARALLEL")
async def test_random_read_window_parallel(env, seed):
    rng = random.Random(seed)
    await env.idle(1)
    sets = rng.sample(SET_CHOICES, 4)
    rows = {}
    batches = []
    for trial in range(10):
        if trial % 2 == 0:
            bases = rng.sample(WINDOW_BASES, 3)
            masks = [rng.randrange(1, 256) << base for base in bases]
        else:
            base = rng.choice(WINDOW_BASES)
            slots = rng.sample(range(8), 3)
            bases = [base, base, base]
            masks = [1 << (base + slot) for slot in slots]
        ways = [rng.randrange(4) for _ in range(3)]
        set_idx = [rng.choice(sets) for _ in range(3)]
        reqs = []
        for port in range(3):
            base = bases[port]
            mask = masks[port]
            for slot in range(8):
                bank = base + slot
                if mask & (1 << bank):
                    _need_row(rows, (set_idx[port], ways[port], bank), rng)
            reqs.append(
                _read_req(
                    port,
                    set_index=set_idx[port],
                    base=base,
                    way=ways[port],
                    bank_mask=mask,
                )
            )
        batches.append((reqs, bases, masks, ways, set_idx))
    await _prime_rows(env, rows)
    await env.idle(1)

    for reqs, bases, masks, ways, set_idx in batches:
        out = await env.read_batch(reqs)
        assert out.accepted == (True, True, True)
        assert env.checker.last_slow_bank == [False, False, False]
        assert env.checker.last_slow_rr == [False, False, False]
        for port in range(3):
            resp = env.read_response(port)
            assert resp is not None
            base = bases[port]
            mask = masks[port]
            for slot in range(8):
                bank = base + slot
                if mask & (1 << bank):
                    assert resp.slots[slot] == rows[
                        (set_idx[port], ways[port], bank)
                    ]
    await env.finish()
    counts = env.checker.counts
    assert counts["read_accepts"] >= len(batches) * 3
    assert counts["read_slots_compared"] >= len(batches) * 3


@pytest.mark.random
@pytest.mark.scenario("S-LINE-DATA-RMASK")
async def test_random_line_data_rmask(env, seed):
    rng = random.Random(seed)
    await env.idle(1)
    sets = rng.sample(SET_CHOICES, 2)
    rows = {}
    requests = []
    for i in range(10):
        set_index = rng.choice(sets)
        way = rng.randrange(4)
        kind = i % 3
        if kind == 0:
            rmask = BANK_MASK_ALL
        elif kind == 1:
            rmask = 1 << rng.randrange(32)
        else:
            rmask = rng.randrange(1, 1 << 32)
        for bank in range(32):
            if rmask & (1 << bank):
                _need_row(rows, (set_index, way, bank), rng)
        requests.append((set_index, way, rmask))
    await _prime_rows(env, rows)
    await env.idle(1)

    compared = 0
    for set_index, way, rmask in requests:
        resp = await _readline_capture(
            env,
            ReadlineRequest(
                addr=low_addr(set_index),
                rmask=rmask,
                way=way,
            ),
        )
        for bank in range(32):
            if rmask & (1 << bank):
                assert resp.raw_data[bank] == rows[(set_index, way, bank)]
                assert resp.error_mask[bank] == 0
                assert resp.correctable[bank] == 0
                assert resp.uncorrectable[bank] == 0
                compared += 1
    await env.finish()
    counts = env.checker.counts
    assert counts["line_accepts"] >= len(requests)
    assert counts["line_compared_banks"] >= compared
    assert counts["line_ecc_checks"] >= compared


@pytest.mark.random
@pytest.mark.scenario("S-CONFLICT-RR-DETECT")
async def test_random_conflict_rr_detect(env, seed):
    rng = random.Random(seed)
    await env.idle(1)
    set_pool = rng.sample(SET_CHOICES, 4)
    rows = {}
    trials = []
    for trial in range(8):
        active_count = 2 if trial % 2 == 0 else 3
        ports = sorted(rng.sample(range(3), active_count))
        bank = rng.randrange(32)
        base = (bank // 8) * 8
        sets = rng.sample(set_pool, active_count)
        ways = [rng.randrange(4) for _ in range(active_count)]
        values = rng.sample(range(128), active_count)
        reqs = [None, None, None]
        for idx, port in enumerate(ports):
            set_index = sets[idx]
            way = ways[idx]
            _need_row(rows, (set_index, way, bank), rng)
            reqs[port] = _read_req(
                port,
                set_index=set_index,
                base=base,
                way=way,
                bank_mask=1 << bank,
                lqidx_flag=0,
                lqidx_value=values[idx],
            )
        trials.append((reqs, ports, bank, base, sets, ways, values))
    await _prime_rows(env, rows)
    await env.idle(1)

    skipped_expected = 0
    for reqs, ports, bank, base, sets, ways, values in trials:
        out = await env.read_batch(reqs)
        assert out.accepted == tuple(req is not None for req in reqs)
        winner_index = values.index(min(values))
        winner_port = ports[winner_index]
        expected_losers = [
            port in ports and port != winner_port for port in range(3)
        ]
        assert env.checker.last_slow_bank == expected_losers
        assert env.checker.last_slow_rr == expected_losers
        resp = env.read_response(winner_port)
        assert resp is not None
        assert resp.slots[bank - base] == rows[
            (sets[winner_index], ways[winner_index], bank)
        ]
        skipped_expected += sum(expected_losers)
    await env.finish()
    counts = env.checker.counts
    assert counts["read_slots_skipped_slow"] >= skipped_expected
    assert counts["read_slots_compared"] >= len(trials)
    assert counts["slow_checks"] >= len(trials) * 3


@pytest.mark.random
@pytest.mark.scenario("S-CONFLICT-RR-NOCONFLICT")
async def test_random_conflict_rr_noconflict(env, seed):
    rng = random.Random(seed)
    await env.idle(1)
    set_pool = rng.sample(SET_CHOICES, 4)
    rows = {}
    trials = []
    for trial in range(9):
        mode = trial % 3
        reqs = [None, None, None]
        expected_rows = []
        if mode == 0:
            active_count = rng.choice((2, 3))
            ports = sorted(rng.sample(range(3), active_count))
            banks = rng.sample(range(32), active_count)
            for idx, port in enumerate(ports):
                bank = banks[idx]
                base = (bank // 8) * 8
                set_index = rng.choice(set_pool)
                way = rng.randrange(4)
                _need_row(rows, (set_index, way, bank), rng)
                reqs[port] = _read_req(
                    port,
                    set_index=set_index,
                    base=base,
                    way=way,
                    bank_mask=1 << bank,
                    lqidx_value=rng.randrange(128),
                )
                expected_rows.append((port, bank, base, set_index, way))
        elif mode == 1:
            active_count = rng.choice((2, 3))
            ports = sorted(rng.sample(range(3), active_count))
            set_index = rng.choice(set_pool)
            bank = rng.randrange(32)
            base = (bank // 8) * 8
            for port in ports:
                way = rng.randrange(4)
                _need_row(rows, (set_index, way, bank), rng)
                reqs[port] = _read_req(
                    port,
                    set_index=set_index,
                    base=base,
                    way=way,
                    bank_mask=1 << bank,
                    lqidx_value=rng.randrange(128),
                )
                expected_rows.append((port, bank, base, set_index, way))
        else:
            port = rng.randrange(3)
            bank = rng.randrange(32)
            base = (bank // 8) * 8
            set_index = rng.choice(set_pool)
            way = rng.randrange(4)
            _need_row(rows, (set_index, way, bank), rng)
            reqs[port] = _read_req(
                port,
                set_index=set_index,
                base=base,
                way=way,
                bank_mask=1 << bank,
                lqidx_value=rng.randrange(128),
            )
            expected_rows.append((port, bank, base, set_index, way))
        trials.append((reqs, expected_rows))
    await _prime_rows(env, rows)
    await env.idle(1)

    for reqs, expected_rows in trials:
        out = await env.read_batch(reqs)
        assert out.accepted == tuple(req is not None for req in reqs)
        assert env.checker.last_slow_bank == [False, False, False]
        assert env.checker.last_slow_rr == [False, False, False]
        for port, bank, base, set_index, way in expected_rows:
            resp = env.read_response(port)
            assert resp is not None
            assert resp.slots[bank - base] == rows[(set_index, way, bank)]
    await env.finish()
    counts = env.checker.counts
    assert counts["read_slots_skipped_slow"] == 0
    assert counts["read_slots_compared"] >= len(trials)


@pytest.mark.random
@pytest.mark.scenario("S-CONFLICT-LINE-DETECT")
async def test_random_conflict_line_detect(env, seed):
    rng = random.Random(seed)
    await env.idle(1)
    set_pool = rng.sample(SET_CHOICES, 5)
    rows = {}
    trials = []
    for _ in range(6):
        port = rng.randrange(3)
        line_set, read_set = rng.sample(set_pool, 2)
        bank = rng.randrange(32)
        base = (bank // 8) * 8
        line_way = rng.randrange(4)
        read_way = rng.randrange(4)
        _need_row(rows, (line_set, line_way, bank), rng)
        _need_row(rows, (read_set, read_way, bank), rng)
        trials.append((port, line_set, read_set, bank, base, line_way, read_way))
    await _prime_rows(env, rows)
    await env.idle(1)

    for port, line_set, read_set, bank, base, line_way, read_way in trials:
        line_req = ReadlineRequest(
            addr=low_addr(line_set), rmask=1 << bank, way=line_way
        )
        read_req = _read_req(
            port,
            set_index=read_set,
            base=base,
            way=read_way,
            bank_mask=1 << bank,
        )
        line_ready, out = await env.read_with_readline_same_cycle(line_req, read_req)
        assert line_ready is True
        expected_accepted = [False, False, False]
        expected_accepted[port] = True
        assert out.accepted == tuple(expected_accepted)
        expected_slow = [False, False, False]
        expected_slow[port] = True
        assert env.checker.last_slow_bank == expected_slow
        assert env.checker.last_slow_rr == [False, False, False]

        await env.readline_control(ReadlineControl(can_go=True, can_resp=True))
        await env.idle(1)
        line_resp = env.readline_response()
        assert line_resp is not None
        assert line_resp.raw_data[bank] == rows[(line_set, line_way, bank)]
        assert line_resp.error_mask[bank] == 0
        assert line_resp.correctable[bank] == 0
        assert line_resp.uncorrectable[bank] == 0
    await env.finish()
    counts = env.checker.counts
    assert counts["line_accepts"] >= len(trials)
    assert counts["read_slots_skipped_slow"] >= len(trials)
    assert counts["slow_checks"] >= len(trials) * 3


@pytest.mark.random
@pytest.mark.scenario("S-CONFLICT-LINE-NOCONFLICT")
async def test_random_conflict_line_noconflict(env, seed):
    rng = random.Random(seed)
    await env.idle(1)
    set_pool = rng.sample(SET_CHOICES, 4)
    rows = {}
    trials = []
    for trial in range(9):
        mode = trial % 3
        if mode in (0, 1):
            port = rng.randrange(3)
            if mode == 0:
                line_bank, read_bank = rng.sample(range(32), 2)
                line_set = rng.choice(set_pool)
                read_set = rng.choice(set_pool)
            else:
                line_bank = read_bank = rng.randrange(32)
                line_set = read_set = rng.choice(set_pool)
            line_way = rng.randrange(4)
            read_way = rng.randrange(4)
            base = (read_bank // 8) * 8
            _need_row(rows, (line_set, line_way, line_bank), rng)
            _need_row(rows, (read_set, read_way, read_bank), rng)
            trials.append(
                (
                    "line",
                    port,
                    line_set,
                    line_bank,
                    line_way,
                    read_set,
                    read_bank,
                    read_way,
                    base,
                )
            )
        else:
            port = rng.randrange(3)
            bank = rng.randrange(32)
            base = (bank // 8) * 8
            set_index = rng.choice(set_pool)
            way = rng.randrange(4)
            _need_row(rows, (set_index, way, bank), rng)
            trials.append(
                ("read", port, set_index, bank, way, None, None, None, base)
            )
    await _prime_rows(env, rows)
    await env.idle(1)

    for trial in trials:
        if trial[0] == "line":
            (
                _,
                port,
                line_set,
                line_bank,
                line_way,
                read_set,
                read_bank,
                read_way,
                base,
            ) = trial
            line_req = ReadlineRequest(
                addr=low_addr(line_set), rmask=1 << line_bank, way=line_way
            )
            read_req = _read_req(
                port,
                set_index=read_set,
                base=base,
                way=read_way,
                bank_mask=1 << read_bank,
            )
            line_ready, out = await env.read_with_readline_same_cycle(
                line_req, read_req
            )
            assert line_ready is True
            expected_accepted = [False, False, False]
            expected_accepted[port] = True
            assert out.accepted == tuple(expected_accepted)
            assert env.checker.last_slow_bank == [False, False, False]
            assert env.checker.last_slow_rr == [False, False, False]
            resp = env.read_response(port)
            assert resp is not None
            assert resp.slots[read_bank - base] == rows[
                (read_set, read_way, read_bank)
            ]

            await env.readline_control(ReadlineControl(can_go=True, can_resp=True))
            await env.idle(1)
            line_resp = env.readline_response()
            assert line_resp is not None
            assert line_resp.raw_data[line_bank] == rows[
                (line_set, line_way, line_bank)
            ]
            assert line_resp.error_mask[line_bank] == 0
        else:
            _, port, set_index, bank, way, _, _, _, base = trial
            resp = await _load_read(
                env,
                _read_req(
                    port,
                    set_index=set_index,
                    base=base,
                    way=way,
                    bank_mask=1 << bank,
                ),
            )
            assert env.checker.last_slow_bank == [False, False, False]
            assert env.checker.last_slow_rr == [False, False, False]
            assert resp.slots[bank - base] == rows[(set_index, way, bank)]
    await env.finish()
    counts = env.checker.counts
    assert counts["read_slots_skipped_slow"] == 0
    assert counts["line_accepts"] >= sum(1 for t in trials if t[0] == "line")


@pytest.mark.random
@pytest.mark.scenario("S-CONFLICT-WR-READ")
async def test_random_conflict_wr_read(env, seed):
    rng = random.Random(seed)
    await env.idle(1)
    set_pool = rng.sample(SET_CHOICES, 5)
    rows = {}
    plans = []
    for trial in range(6):
        mode = trial % 3
        bank = rng.randrange(32)
        base = (bank // 8) * 8
        port = rng.randrange(3)
        way = rng.randrange(4)
        set_index = rng.choice(set_pool)
        _need_row(rows, (set_index, way, bank), rng)
        new_data = rng.randrange(1 << 16)
        if mode == 0:
            plans.append((mode, bank, base, port, way, set_index, new_data))
        elif mode == 1:
            same_row = rng.randrange(2) == 0
            if same_row:
                read_set, read_way = set_index, way
            else:
                read_set = rng.choice(set_pool)
                read_way = rng.randrange(4)
                _need_row(rows, (read_set, read_way, bank), rng)
            plans.append(
                (
                    mode,
                    bank,
                    base,
                    port,
                    way,
                    set_index,
                    new_data,
                    read_set,
                    read_way,
                )
            )
        else:
            read_bank = rng.choice([b for b in range(32) if b != bank])
            read_base = (read_bank // 8) * 8
            read_set = rng.choice(set_pool)
            read_way = rng.randrange(4)
            _need_row(rows, (read_set, read_way, read_bank), rng)
            plans.append(
                (
                    mode,
                    bank,
                    base,
                    port,
                    way,
                    set_index,
                    new_data,
                    read_bank,
                    read_base,
                    read_set,
                    read_way,
                )
            )
    await _prime_rows(env, rows)
    await env.idle(1)

    for plan in plans:
        mode = plan[0]
        if mode == 0:
            _, bank, base, port, way, set_index, new_data = plan
            old = rows[(set_index, way, bank)]
            write_req = WriteRequest.single_bank(
                bank, low_addr(set_index), way, new_data
            )
            read_req = _read_req(
                port,
                set_index=set_index,
                base=base,
                way=way,
                bank_mask=1 << bank,
            )
            write_out, read_out = await env.write_read_same_cycle(
                write_req, read_req
            )
            assert write_out.valid is True
            assert write_out.committed is True
            assert write_out.selected_banks == (bank,)
            expected_accepted = [False, False, False]
            expected_accepted[port] = True
            assert read_out.accepted == tuple(expected_accepted)
            resp = env.read_response(port)
            assert resp is not None
            assert resp.slots[bank - base] == old
            rows[(set_index, way, bank)] = new_data
            new_resp = await _load_read(env, read_req)
            assert new_resp.slots[bank - base] == new_data
        elif mode == 1:
            (
                _,
                bank,
                base,
                port,
                way,
                set_index,
                new_data,
                read_set,
                read_way,
            ) = plan
            write_req = WriteRequest.single_bank(
                bank, low_addr(set_index), way, new_data
            )
            pending = await env.write(write_req, wait_commit=False)
            assert pending.valid is True
            assert pending.committed is False
            blocked_req = _read_req(
                port,
                set_index=read_set,
                base=base,
                way=read_way,
                bank_mask=1 << bank,
            )
            ready = await env.read_cycle(
                [blocked_req if p == port else None for p in range(3)]
            )
            assert ready == [False, False, False]
            rows[(set_index, way, bank)] = new_data
            after_req = _read_req(
                port,
                set_index=read_set,
                base=base,
                way=read_way,
                bank_mask=1 << bank,
            )
            after_resp = await _load_read(env, after_req)
            assert after_resp.slots[bank - base] == rows[
                (read_set, read_way, bank)
            ]
        else:
            (
                _,
                bank,
                base,
                port,
                way,
                set_index,
                new_data,
                read_bank,
                read_base,
                read_set,
                read_way,
            ) = plan
            write_req = WriteRequest.single_bank(
                bank, low_addr(set_index), way, new_data
            )
            pending = await env.write(write_req, wait_commit=False)
            assert pending.valid is True
            assert pending.committed is False
            read_req = _read_req(
                port,
                set_index=read_set,
                base=read_base,
                way=read_way,
                bank_mask=1 << read_bank,
            )
            ready = await env.read_cycle(
                [read_req if p == port else None for p in range(3)]
            )
            expected_ready = [False, False, False]
            expected_ready[port] = True
            assert ready == expected_ready
            rows[(set_index, way, bank)] = new_data
            await env.idle(1)
            resp = env.read_response(port)
            assert resp is not None
            assert resp.slots[read_bank - read_base] == rows[
                (read_set, read_way, read_bank)
            ]
    await env.finish()
    counts = env.checker.counts
    assert counts["write_commits"] >= len(plans) + 1
    assert counts["read_slots_compared"] >= len(plans)


@pytest.mark.random
@pytest.mark.scenario("S-CONFLICT-WR-LINE")
async def test_random_conflict_wr_line(env, seed):
    rng = random.Random(seed)
    await env.idle(1)
    set_pool = rng.sample(SET_CHOICES, 5)
    rows = {}
    plans = []
    for trial in range(6):
        mode = trial % 2
        bank = rng.randrange(32)
        write_set = rng.choice(set_pool)
        write_way = rng.randrange(4)
        _need_row(rows, (write_set, write_way, bank), rng)
        new_data = rng.randrange(1 << 16)
        if mode == 0:
            line_bank = bank
        else:
            line_bank = rng.choice([b for b in range(32) if b != bank])
        line_set = rng.choice(set_pool)
        line_way = rng.randrange(4)
        _need_row(rows, (line_set, line_way, line_bank), rng)
        plans.append(
            (
                mode,
                bank,
                write_set,
                write_way,
                new_data,
                line_bank,
                line_set,
                line_way,
            )
        )
    await _prime_rows(env, rows)
    await env.idle(1)

    for (
        mode,
        bank,
        write_set,
        write_way,
        new_data,
        line_bank,
        line_set,
        line_way,
    ) in plans:
        pending = await env.write(
            WriteRequest.single_bank(
                bank, low_addr(write_set), write_way, new_data
            ),
            wait_commit=False,
        )
        assert pending.valid is True
        assert pending.committed is False
        line_req = ReadlineRequest(
            addr=low_addr(line_set), rmask=1 << line_bank, way=line_way
        )
        cycles = await env.readline_accept(line_req)
        assert cycles == (2 if mode == 0 else 1)
        rows[(write_set, write_way, bank)] = new_data
        await env.readline_control(ReadlineControl(can_go=True, can_resp=True))
        await env.idle(1)
        resp = env.readline_response()
        assert resp is not None
        assert resp.raw_data[line_bank] == rows[(line_set, line_way, line_bank)]
        assert resp.error_mask[line_bank] == 0
        assert resp.correctable[line_bank] == 0
        assert resp.uncorrectable[line_bank] == 0
    await env.finish()
    counts = env.checker.counts
    assert counts["line_accepts"] >= len(plans)
    assert counts["line_compared_banks"] >= len(plans)
    assert counts["ready_checks"] >= len(plans) * 2
