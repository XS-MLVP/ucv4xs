"""Replayable constrained-random histories for SbufferData active scenarios.

Every test in this module drives the real native SbufferData through the public
transaction environment, derives its pseudo-random history from the configured
task seed (the same seed handed to the native constructor by the root
`native_dut` fixture), compares every post-edge snapshot with the independent
input-history model, and finishes with the bounded completion check.

Only active scenarios and their declared legal input domain are exercised:
wline=1 uses the parent-reachable zero payload, vwordOffset high bits stay zero
for lane tests, dual-port writes never overlap on a byte, and reset is applied
only after in-flight work has drained.  Deferred/gap scenarios remain untested.
"""

from __future__ import annotations

import random

import pytest

from ut_project.transactions import FlushRequest, WriteRequest

ROWS = 16
LANES = 4
BYTES = 16
FULL_MASK = (1 << 16) - 1


def _require_seed(request, salt: int):
    """Bind the Python history RNG to the same task seed as the native DUT."""
    seed = request.config.getoption("toffee_ut_seed")
    assert seed is not None, "random scenario requires a configured task seed"
    seed = int(seed)
    assert ("toffee_ut_seed", seed) in request.node.user_properties, (
        "native_dut fixture must declare the seed used for this random history"
    )
    print("RANDOM_HISTORY_SEED", seed)
    return seed, random.Random((seed ^ salt) & ((1 << 64) - 1))


def _mask_for_kind(rng: random.Random, kind: int) -> int:
    if kind == 0:
        return 0
    if kind == 1:
        return 1 << rng.randrange(BYTES)
    if kind == 2:
        while True:
            value = rng.getrandbits(BYTES)
            if value not in (0, FULL_MASK) and value & (value - 1):
                return value
    return FULL_MASK


def _stratified_mask_kinds(rng: random.Random, count: int) -> list[int]:
    """Guarantee each mask equivalence class appears in every history."""
    kinds = [0, 1, 2, 3]
    while len(kinds) < count:
        kinds.append(rng.randrange(4))
    rng.shuffle(kinds)
    return kinds


def _byte_mask_id(mask: int) -> str:
    if mask == 0:
        return "M-BYTE-ZERO"
    if mask == FULL_MASK:
        return "M-BYTE-ALL"
    if mask & (mask - 1) == 0:
        return "M-BYTE-SINGLE"
    return "M-BYTE-MULTI"


def _wvec_with_count(rng: random.Random, count: int) -> int:
    rows = rng.sample(range(ROWS), count)
    result = 0
    for row in rows:
        result |= 1 << row
    return result


def _disjoint_nonempty_masks(rng: random.Random) -> tuple[int, int]:
    while True:
        bits = [bit for bit in range(BYTES) if rng.random() < 0.5]
        if len(bits) < 2:
            continue
        rng.shuffle(bits)
        cut = rng.randint(1, len(bits) - 1)
        mask0 = 0
        for bit in bits[:cut]:
            mask0 |= 1 << bit
        mask1 = 0
        for bit in bits[cut:]:
            mask1 |= 1 << bit
        if mask0 and mask1 and not (mask0 & mask1):
            return mask0, mask1


@pytest.mark.random
@pytest.mark.scenario("S-BYTE-MASK-WRITE")
@pytest.mark.asyncio
async def test_random_byte_mask_write(env, request):
    """Random byte-mask writes stratified over zero/single/multi/all masks."""
    _seed, rng = _require_seed(request, 0xB17E)
    await env.reset(cycles=2)
    kinds = _stratified_mask_kinds(rng, 20)
    last_id = "M-BYTE-MULTI"
    for index, kind in enumerate(kinds):
        if index and rng.random() < 0.15:
            await env.idle(1, check_id=last_id)
        mask = _mask_for_kind(rng, kind)
        last_id = _byte_mask_id(mask)
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=1 << rng.randrange(ROWS),
                mask=mask,
                data=rng.getrandbits(128),
                vword_offset=rng.randrange(LANES),
                wline=0,
            ),
            check_id=last_id,
        )
    if env.model.pending_count:
        await env.idle(1, check_id=last_id)
    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-WLINE-ZERO")
@pytest.mark.asyncio
async def test_random_wline_zero_broadcast(env, request):
    """Random wline=1 zero-payload broadcasts with arbitrary ignored masks."""
    _seed, rng = _require_seed(request, 0x5A1E)
    await env.reset(cycles=2)
    for _ in range(4):
        row = rng.randrange(ROWS)
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=1 << row,
                mask=FULL_MASK,
                data=rng.getrandbits(128),
                vword_offset=rng.randrange(LANES),
                wline=0,
            )
        )
    await env.idle(1)
    kinds = _stratified_mask_kinds(rng, 12)
    ids = ("M-WLINE-ZERO", "M-WLINE-IGNORE-MASK", "M-WLINE-OTHER-ROWS")
    for index, kind in enumerate(kinds):
        mask = _mask_for_kind(rng, kind)
        if index < 6:
            check_id = ids[index % len(ids)]
        elif mask == 0:
            check_id = "M-WLINE-ZERO"
        else:
            check_id = "M-WLINE-IGNORE-MASK"
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=1 << rng.randrange(ROWS),
                mask=mask,
                data=0,
                vword_offset=rng.randrange(LANES),
                wline=1,
            ),
            check_id=check_id,
        )
        if rng.random() < 0.3:
            await env.idle(1, check_id="M-WLINE-OTHER-ROWS")
    if env.model.pending_count:
        await env.idle(1, check_id="M-WLINE-OTHER-ROWS")
    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-WVEC-MULTILINE")
@pytest.mark.asyncio
async def test_random_wvec_multiline(env, request):
    """Random multi-row wvec bitmaps across two/many/all-16 row classes."""
    _seed, rng = _require_seed(request, 0x3EC7)
    await env.reset(cycles=2)
    bitmaps = [
        _wvec_with_count(rng, 2),
        _wvec_with_count(rng, 2),
        _wvec_with_count(rng, rng.randint(3, 15)),
        FULL_MASK,
    ]
    while len(bitmaps) < 16:
        bitmaps.append(_wvec_with_count(rng, rng.randint(2, ROWS)))
    rng.shuffle(bitmaps)
    last_id = "M-WVEC-TWO"
    for bitmap in bitmaps:
        count = bitmap.bit_count()
        last_id = "M-WVEC-TWO" if count == 2 else "M-WVEC-MANY"
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=bitmap,
                mask=FULL_MASK,
                data=rng.getrandbits(128),
                vword_offset=0,
                wline=0,
            ),
            check_id=last_id,
        )
        if rng.random() < 0.2:
            await env.idle(1, check_id=last_id)
    if env.model.pending_count:
        await env.idle(1, check_id=last_id)
    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-DUAL-PORT-MERGE")
@pytest.mark.asyncio
async def test_random_dual_port_merge(env, request):
    """Random dual-port same-cycle writes with guaranteed disjoint bytes."""
    _seed, rng = _require_seed(request, 0xD0A1)
    await env.reset(cycles=2)
    categories = [0, 1, 2, 3, 0, 1, 2, 3]
    categories.extend(rng.randrange(4) for _ in range(8))
    rng.shuffle(categories)
    last_id = "M-DUAL-DIFFLINE"
    for cat in categories:
        if rng.random() < 0.12:
            await env.idle(1, check_id=last_id)
        if cat == 3:
            rows = list(range(ROWS))
            rng.shuffle(rows)
            cut = rng.randint(1, ROWS - 1)
            wvec0 = 0
            for row in rows[:cut]:
                wvec0 |= 1 << row
            wvec1 = 0
            for row in rows[cut:]:
                wvec1 |= 1 << row
        elif cat == 0:
            row0, row1 = rng.sample(range(ROWS), 2)
            wvec0, wvec1 = 1 << row0, 1 << row1
        else:
            row = rng.randrange(ROWS)
            wvec0 = wvec1 = 1 << row

        if cat == 1:
            lane0 = rng.randrange(LANES)
            lane1 = rng.choice([lane for lane in range(LANES) if lane != lane0])
            mask0 = _mask_for_kind(rng, rng.randrange(4))
            mask1 = _mask_for_kind(rng, rng.randrange(4))
            last_id = "M-DUAL-DIFFLANE"
        elif cat == 2:
            lane0 = lane1 = rng.randrange(LANES)
            mask0, mask1 = _disjoint_nonempty_masks(rng)
            last_id = "M-DUAL-DISJOINT"
        else:
            lane0 = rng.randrange(LANES)
            lane1 = rng.randrange(LANES)
            mask0 = _mask_for_kind(rng, rng.randrange(4))
            mask1 = _mask_for_kind(rng, rng.randrange(4))
            last_id = "M-DUAL-DIFFLINE"

        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=wvec0,
                mask=mask0,
                data=rng.getrandbits(128),
                vword_offset=lane0,
                wline=0,
            ),
            write1=WriteRequest(
                valid=1,
                wvec=wvec1,
                mask=mask1,
                data=rng.getrandbits(128),
                vword_offset=lane1,
                wline=0,
            ),
            check_id=last_id,
        )
    if env.model.pending_count:
        await env.idle(1, check_id=last_id)
    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-WRITE-ACCUM")
@pytest.mark.asyncio
async def test_random_write_accum(env, request):
    """Random back-to-back multi-lane accumulation and subset overwrite."""
    _seed, rng = _require_seed(request, 0xACC0)
    await env.reset(cycles=2)
    kinds = _stratified_mask_kinds(rng, 20)
    row_pool = (0, 0, 1, 2, 3)
    last_id = "M-ACCUM-MASK"
    for index, kind in enumerate(kinds):
        if index and rng.random() < 0.1:
            await env.idle(1, check_id=last_id)
        row = rng.choice(row_pool)
        lane = rng.randrange(LANES)
        mask = _mask_for_kind(rng, kind)
        if env.model.row_mask(row) != 0 and (mask & env.model.lane_mask(row, lane)):
            last_id = "M-ACCUM-OVERWRITE"
        else:
            last_id = "M-ACCUM-MASK"
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=1 << row,
                mask=mask,
                data=rng.getrandbits(128),
                vword_offset=lane,
                wline=0,
            ),
            check_id=last_id,
        )
    if env.model.pending_count:
        await env.idle(1, check_id=last_id)
    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH-LINE")
@pytest.mark.asyncio
async def test_random_flush_line(env, request):
    """Random single-line flushes over random prior row state."""
    _seed, rng = _require_seed(request, 0xF1A5)
    await env.reset(cycles=2)
    for _ in range(10):
        for _ in range(rng.randint(1, 2)):
            row = rng.randrange(ROWS)
            await env.cycle(
                write0=WriteRequest(
                    valid=1,
                    wvec=1 << row,
                    mask=_mask_for_kind(rng, rng.choice((1, 2, 3))),
                    data=rng.getrandbits(128),
                    vword_offset=rng.randrange(LANES),
                    wline=0,
                )
            )
        await env.cycle(
            flush=FlushRequest(valid=1, wvec=1 << rng.randrange(ROWS)),
            check_id="M-FLUSH-LINE-CLEAR",
        )
        await env.idle(1, check_id="M-FLUSH-LINE-OTHER")
    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH-WVEC")
@pytest.mark.asyncio
async def test_random_flush_wvec(env, request):
    """Random two/many/all-16 row flush bitmaps over populated rows."""
    _seed, rng = _require_seed(request, 0xF0EC)
    await env.reset(cycles=2)
    for index in range(10):
        for _ in range(rng.randint(1, 2)):
            if rng.random() < 0.5:
                wvec = 1 << rng.randrange(ROWS)
            else:
                wvec = _wvec_with_count(rng, rng.randint(2, ROWS))
            await env.cycle(
                write0=WriteRequest(
                    valid=1,
                    wvec=wvec,
                    mask=_mask_for_kind(rng, rng.choice((1, 2, 3))),
                    data=rng.getrandbits(128),
                    vword_offset=rng.randrange(LANES),
                    wline=0,
                )
            )
        category = (index % 3) if index < 6 else rng.randrange(3)
        if category == 0:
            fvec = _wvec_with_count(rng, 2)
        elif category == 1:
            fvec = _wvec_with_count(rng, rng.randint(3, 15))
        else:
            fvec = FULL_MASK
        await env.cycle(
            flush=FlushRequest(valid=1, wvec=fvec),
            check_id="M-FLUSH-WVEC-MULTI",
        )
        await env.idle(1, check_id="M-FLUSH-WVEC-UNSET")
    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH-WRITE-SAME")
@pytest.mark.asyncio
async def test_random_flush_write_same(env, request):
    """Random same-line same-cycle flush plus partial-mask or wline write."""
    _seed, rng = _require_seed(request, 0xF5A3)
    await env.reset(cycles=2)
    for _ in range(10):
        row = rng.randrange(ROWS)
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=1 << row,
                mask=FULL_MASK,
                data=rng.getrandbits(128),
                vword_offset=rng.randrange(LANES),
                wline=0,
            )
        )
        if rng.random() < 0.3:
            wline = 1
            mask = _mask_for_kind(rng, rng.randrange(4))
            data = 0
            check_id = "M-FLUSH-WRITE-SAME-WLINE"
        else:
            wline = 0
            mask = _mask_for_kind(rng, rng.randrange(4))
            data = rng.getrandbits(128)
            check_id = "M-FLUSH-WRITE-SAME-MASK"
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=1 << row,
                mask=mask,
                data=data,
                vword_offset=rng.randrange(LANES),
                wline=wline,
            ),
            flush=FlushRequest(valid=1, wvec=1 << row),
            check_id=check_id,
        )
        await env.idle(1, check_id=check_id)
    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-FLUSH-WRITE-DIFF")
@pytest.mark.asyncio
async def test_random_flush_write_diff(env, request):
    """Random different-row same-cycle flush and write over populated rows."""
    _seed, rng = _require_seed(request, 0xF5D1)
    await env.reset(cycles=2)
    for _ in range(10):
        flush_row, write_row = rng.sample(range(ROWS), 2)
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=1 << flush_row,
                mask=FULL_MASK,
                data=rng.getrandbits(128),
                vword_offset=rng.randrange(LANES),
                wline=0,
            )
        )
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=1 << write_row,
                mask=FULL_MASK,
                data=rng.getrandbits(128),
                vword_offset=rng.randrange(LANES),
                wline=0,
            )
        )
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=1 << write_row,
                mask=_mask_for_kind(rng, rng.randrange(4)),
                data=rng.getrandbits(128),
                vword_offset=rng.randrange(LANES),
                wline=0,
            ),
            flush=FlushRequest(valid=1, wvec=1 << flush_row),
            check_id="M-FLUSH-WRITE-DIFF",
        )
        await env.idle(1, check_id="M-FLUSH-WRITE-DIFF")
    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-RESET-IDLE")
@pytest.mark.asyncio
async def test_random_reset_idle(env, request):
    """Random populated state, idle reset hold length, and post-reset writes."""
    _seed, rng = _require_seed(request, 0x4E5E)
    await env.reset(cycles=2)
    for _ in range(8):
        if rng.random() < 0.7:
            wvec = 1 << rng.randrange(ROWS)
        else:
            wvec = _wvec_with_count(rng, rng.randint(2, ROWS))
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=wvec,
                mask=_mask_for_kind(rng, rng.randrange(4)),
                data=rng.getrandbits(128),
                vword_offset=rng.randrange(LANES),
                wline=0,
            )
        )
    if env.model.pending_count:
        await env.idle(1)
    assert env.model.pending_count == 0
    await env.idle(1)
    await env.reset(cycles=rng.randint(1, 3), check_id="M-RESET-MASK-CLEAR")
    for index in range(ROWS * LANES * BYTES):
        assert env.last_cycle.comparison.actual["mask"][index] == 0
    for _ in range(8):
        if rng.random() < 0.7:
            wvec = 1 << rng.randrange(ROWS)
        else:
            wvec = _wvec_with_count(rng, rng.randint(2, ROWS))
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=wvec,
                mask=_mask_for_kind(rng, rng.randrange(4)),
                data=rng.getrandbits(128),
                vword_offset=rng.randrange(LANES),
                wline=0,
            ),
            check_id="M-RESET-NEW-WRITE",
        )
    if env.model.pending_count:
        await env.idle(1, check_id="M-RESET-NEW-WRITE")
    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-TIMING-LATENCY")
@pytest.mark.asyncio
async def test_random_timing_latency(env, request):
    """Random mixed write/flush/idle sequences under fixed two-edge latency."""
    _seed, rng = _require_seed(request, 0x71AE)
    await env.reset(cycles=2)
    previous_request = False
    last_id = "M-LATENCY-WRITE"
    # Guarantee at least one standalone flush comparison under the task seed.
    first_flush = FlushRequest(valid=1, wvec=1 << rng.randrange(ROWS))
    await env.cycle(flush=first_flush, check_id="M-LATENCY-FLUSH")
    previous_request = True
    last_id = "M-LATENCY-FLUSH"
    for _ in range(17):
        if rng.random() < 0.2:
            check_id = "M-LATENCY-NO-EARLY" if previous_request else last_id
            await env.cycle(check_id=check_id)
            previous_request = False
            continue
        if rng.random() < 0.5:
            check_id = "M-LATENCY-NO-EARLY" if previous_request else "M-LATENCY-WRITE"
            await env.cycle(
                write0=WriteRequest(
                    valid=1,
                    wvec=1 << rng.randrange(ROWS),
                    mask=_mask_for_kind(rng, rng.randrange(4)),
                    data=rng.getrandbits(128),
                    vword_offset=rng.randrange(LANES),
                    wline=0,
                ),
                check_id=check_id,
            )
        else:
            check_id = "M-LATENCY-NO-EARLY" if previous_request else "M-LATENCY-FLUSH"
            await env.cycle(
                flush=FlushRequest(valid=1, wvec=1 << rng.randrange(ROWS)),
                check_id=check_id,
            )
        previous_request = True
        last_id = check_id
    if env.model.pending_count:
        await env.idle(1, check_id=last_id)
    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0


@pytest.mark.random
@pytest.mark.scenario("S-DATA-UNINIT")
@pytest.mark.asyncio
async def test_random_data_uninit(env, request):
    """Random partial writes leave many unknown bytes for the known ledger."""
    _seed, rng = _require_seed(request, 0xDA7A)
    await env.reset(cycles=2)
    for index in range(12):
        if index == 0 or rng.random() < 0.6:
            mask = 1 << rng.randrange(BYTES)
        else:
            mask = _mask_for_kind(rng, rng.randrange(4))
        await env.cycle(
            write0=WriteRequest(
                valid=1,
                wvec=1 << rng.randrange(ROWS),
                mask=mask,
                data=rng.getrandbits(128),
                vword_offset=rng.randrange(LANES),
                wline=0,
            ),
            check_id="M-UNINIT-KNOWN",
        )
    await env.idle(1, check_id="M-UNINIT-UNWRITTEN")
    known = sum(1 for flag in env.model.known if flag)
    assert 0 < known < ROWS * LANES * BYTES
    comparison = env.last_cycle.comparison
    for index, is_known in enumerate(env.model.known):
        if not is_known:
            assert comparison.expected["data"][index] is None
            assert comparison.actual["data"][index] is None
            assert comparison.actual["mask"][index] == 0
    completion = await env.finish(observe_cycles=1)
    assert completion.completed is True
    assert completion.outstanding == 0
