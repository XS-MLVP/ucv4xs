"""Seeded refill comparisons and leaf-only characterization.

Only the complete two-beat line has a producer-backed data ledger, conditional
on a live ID. These transactions cannot prove allocation or consumption.
"""

from dataclasses import replace
from random import Random

import pytest

from suites.cache.l2.testbenches.mshr_buffer.checker import ResponseMismatch
from suites.cache.l2.testbenches.mshr_buffer.env.transactions import (
    HALF_MASK, HALF_WIDTH, LINE_MASK, SLOT_COUNT, CycleRequest, FullWrite,
    MaskedWrite, Phase, ReadRequest, ResponseBasis,
)


@pytest.fixture
def rng(mshr_buffer_native_seed, request):
    # Include parametrization and avoid Python's process-specific hash().
    key = f"{mshr_buffer_native_seed}/{request.node.name}"
    print(f"MSHRBuffer random stream {key}")
    return Random(key)


def _lines(rng, count):
    """Every high, low, old and new half must distinguish its source."""
    halves = set()
    words = []
    while len(words) < count:
        high, low = rng.getrandbits(HALF_WIDTH), rng.getrandbits(HALF_WIDTH)
        if high and low and high != low and halves.isdisjoint((high, low)):
            halves.update((high, low))
            words.append((high << HALF_WIDTH) | low)
    return words


async def _edge(agent, request, value, mask=LINE_MASK):
    result = await agent.transact(request)
    assert result.snapshot.phase is Phase.EDGE_SETTLED
    assert result.snapshot.inputs == request and result.response_sampled
    assert result.known_mask == mask and result.compared_bits == mask.bit_count()
    if mask:
        assert result.expected == value & mask and result.comparison_passed is True
        agent.check_response(result, expected=value)
    else:
        assert value is None and result.expected is None and result.comparison_passed is None
    return result


async def _read(agent, slot, value, mask=LINE_MASK):
    result = await _edge(agent, CycleRequest(read=ReadRequest(True, slot)), value, mask)
    assert result.basis is ResponseBasis.PRE_EDGE_SLOT and result.accepted is None
    return result


@pytest.mark.random
@pytest.mark.scenario("S-W-STREAM")
async def test_refill_lines(mshr_buffer_env, rng):
    """Check complete lines from distinct duplicated beats, then reread guards."""
    slots = rng.sample(range(SLOT_COUNT), SLOT_COUNT)
    ledger = dict(zip(slots, _lines(rng, len(slots)), strict=True))
    held = 0
    async with mshr_buffer_env as agent:
        for slot, line in ledger.items():
            low, high = line & HALF_MASK, line >> HALF_WIDTH
            start = await _edge(agent, CycleRequest(
                w0=MaskedWrite(True, slot, low | (low << HALF_WIDTH), 1),
            ), held)
            end = await _edge(agent, CycleRequest(
                w0=MaskedWrite(True, slot, high | (high << HALF_WIDTH), 2),
            ), held)
            assert end.snapshot.edge == start.snapshot.edge + 1
            gap = rng.randrange(4)
            for _ in range(gap):
                await _edge(agent, CycleRequest(), held)
            response = await _read(agent, slot, line)
            assert response.snapshot.edge == end.snapshot.edge + gap + 1
            with pytest.raises(ResponseMismatch):
                agent.check_response(response, expected=(low << HALF_WIDTH) | high)
            held = line
        rng.shuffle(slots)
        for slot in slots:
            await _read(agent, slot, ledger[slot])

        # Establish both values through the two-beat producer path so every
        # stored bit receives an observed one-to-zero transition.
        for index, slot in enumerate(slots):
            guard = slots[(index + 1) % len(slots)]
            for replacement in (LINE_MASK, 0):
                low, high = replacement & HALF_MASK, replacement >> HALF_WIDTH
                await _read(agent, guard, ledger[guard])
                await _edge(agent, CycleRequest(
                    w0=MaskedWrite(True, slot, low | (low << HALF_WIDTH), 1),
                ), ledger[guard])
                await _edge(agent, CycleRequest(
                    w0=MaskedWrite(True, slot, high | (high << HALF_WIDTH), 2),
                ), ledger[guard])
                ledger[slot] = replacement
                result = await _read(agent, slot, replacement)
                with pytest.raises(ResponseMismatch):
                    agent.check_response(result, expected=replacement ^ LINE_MASK)
        await agent.finish(timeout_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-R-KNOWN")
async def test_known_halves(mshr_buffer_env, rng):
    """Partition fresh slots by history. Unknown bits never enter the ledger."""
    slots = rng.sample(range(SLOT_COUNT), SLOT_COUNT)
    words = _lines(rng, SLOT_COUNT)
    high_mask = HALF_MASK << HALF_WIDTH
    async with mshr_buffer_env as agent:
        for i in range(0, SLOT_COUNT, 4):
            empty, low, high, full = slots[i:i + 4]
            a, b, c, d = words[i:i + 4]
            first = CycleRequest(read=ReadRequest(True, empty),
                                 w0=MaskedWrite(True, empty, a, 1))
            await _edge(agent, first, None, 0)
            await _read(agent, empty, a, HALF_MASK)
            await _edge(agent, CycleRequest(w0=MaskedWrite(True, low, b, 1)), a, HALF_MASK)
            await _edge(agent, CycleRequest(w0=MaskedWrite(True, high, c, 2)), a, HALF_MASK)
            await _edge(agent, CycleRequest(w1=FullWrite(True, full, d)), a, HALF_MASK)
            checks = [(low, b, HALF_MASK), (high, c, high_mask), (full, d, LINE_MASK)]
            rng.shuffle(checks)
            for slot, word, mask in checks:
                result = await _read(agent, slot, word, mask)
                bit = 1 << rng.randrange(HALF_WIDTH)
                if mask == high_mask:
                    bit <<= HALF_WIDTH
                with pytest.raises(ResponseMismatch):
                    agent.check_response(result, expected=word ^ bit)
                if mask != LINE_MASK:
                    changed = replace(
                        result.snapshot, response=result.snapshot.response ^ (LINE_MASK ^ mask),
                    )
                    agent.check_response(replace(result, snapshot=changed), expected=word)
            await _read(agent, empty, a, HALF_MASK)
        await agent.finish(timeout_cycles=1)


async def _populate(agent, rng):
    slots = rng.sample(range(SLOT_COUNT), SLOT_COUNT)
    ledger = dict(zip(slots, _lines(rng, SLOT_COUNT), strict=True))
    for slot, line in ledger.items():
        await _edge(agent, CycleRequest(w1=FullWrite(True, slot, line)), 0)
    return ledger


async def _sweep(agent, rng, ledger):
    for slot in rng.sample(list(ledger), len(ledger)):
        await _read(agent, slot, ledger[slot])


@pytest.mark.random
@pytest.mark.scenario("S-R-STREAM", "S-R-HOLD", "S-W-INVALID")
async def test_read_gaps(mshr_buffer_env, rng):
    """Replay each changing triplet with and without the middle capture."""
    async with mshr_buffer_env as agent:
        ledger = await _populate(agent, rng)
        await _sweep(agent, rng, ledger)
        for first in ledger:
            middle, guard = rng.sample([s for s in ledger if s != first], 2)
            for enabled in (True, False):
                await _read(agent, guard, ledger[guard])
                await _read(agent, first, ledger[first])
                result = await _edge(agent, CycleRequest(
                    read=ReadRequest(enabled, middle),
                ), ledger[middle if enabled else first])
                assert result.basis is (ResponseBasis.PRE_EDGE_SLOT if enabled
                                        else ResponseBasis.HELD_RESPONSE)
                await _read(agent, first, ledger[first])
            # Neither an off-edge pulse nor changing invalid inputs may commit.
            x, y = _lines(rng, 2)
            pulse = CycleRequest(read=ReadRequest(True, guard),
                                 w0=MaskedWrite(True, first, x, 3),
                                 w1=FullWrite(True, middle, y))
            await _between(agent, pulse, ledger[first])
            for _ in range(rng.randint(1, 5)):
                a, b = rng.sample(list(ledger), 2)
                await _edge(agent, CycleRequest(
                    read=ReadRequest(False, guard),
                    w0=MaskedWrite(False, a, rng.getrandbits(512), rng.randrange(4)),
                    w1=FullWrite(False, b, rng.getrandbits(512)),
                ), ledger[first])
            for slot in (middle, first, guard):
                await _read(agent, slot, ledger[slot])
        await _sweep(agent, rng, ledger)
        await agent.finish(timeout_cycles=1)


async def _between(agent, request, value):
    result = await agent.between_edges(request)
    assert result.snapshot.phase is Phase.BETWEEN_EDGES
    assert result.snapshot.inputs == request and result.known_mask == LINE_MASK
    assert result.expected == value and result.comparison_passed is True
    agent.check_response(result, expected=value)


def _masked(old, new, mask):
    """Four explicit input combinations from S-W-MASK."""
    return (
        old,
        (old & ~HALF_MASK) | (new & HALF_MASK),
        (new & ~HALF_MASK) | (old & HALF_MASK),
        new,
    )[mask]


@pytest.mark.random
@pytest.mark.scenario("S-W-MASK", "S-C-SAME", "S-C-DISTINCT", "S-R-OLD")
async def test_slot_pairs(mshr_buffer_env, rng):
    """Pair single, same-slot and different-slot trials on identical data."""
    async with mshr_buffer_env as agent:
        ledger = await _populate(agent, rng)
        await _sweep(agent, rng, ledger)
        masks = [0, 1, 2, 3] * 4
        rng.shuffle(masks)
        for target, mask in zip(ledger, masks, strict=True):
            other, guard = rng.sample([s for s in ledger if s != target], 2)
            old, neighbor = ledger[target], ledger[other]
            new, rival = _lines(rng, 2)
            updated = _masked(old, new, mask)
            assert rival != neighbor and (updated != old) == bool(mask)
            for competitor in (None, target, other):
                await _read(agent, guard, ledger[guard])
                request = CycleRequest(
                    read=ReadRequest(True, target),
                    w0=MaskedWrite(True, target, new, mask),
                    w1=FullWrite(competitor is not None,
                                 other if competitor is None else competitor, rival),
                )
                overlap = await _edge(agent, request, old)
                if mask:
                    with pytest.raises(ResponseMismatch):
                        agent.check_response(overlap, expected=updated)
                expected_other = rival if competitor == other else neighbor
                await _read(agent, target, updated)
                await _read(agent, other, expected_other)
                await _read(agent, guard, ledger[guard])
                await _edge(agent, CycleRequest(), ledger[guard])
                await _read(agent, target, updated)
                await _read(agent, other, expected_other)
                # Restore and verify both targets before changing the contender.
                for slot in (target, other):
                    await _edge(agent, CycleRequest(
                        w1=FullWrite(True, slot, ledger[slot]),
                    ), expected_other)
                await _read(agent, target, old)
                await _read(agent, other, neighbor)
        await _sweep(agent, rng, ledger)
        await agent.finish(timeout_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-A-HIT", "S-A-MISS", "S-A-ALIAS")
async def test_address_pairs(mshr_buffer_env, rng):
    """Pair an explicit slot with nonzero upper nibbles on the same leaf."""
    async with mshr_buffer_env as agent:
        ledger = await _populate(agent, rng)
        await _sweep(agent, rng, ledger)
        for slot in ledger:
            guard = rng.choice([s for s in ledger if s != slot])
            for port, upper in enumerate(rng.sample(range(1, 16), 2)):
                probe = (upper << 4) | slot
                line = _lines(rng, 1)[0]
                assert line not in ledger.values()
                for raw_id in (probe, slot):
                    await _read(agent, guard, ledger[guard])
                    write = (CycleRequest(w0=MaskedWrite(True, raw_id, line, 3))
                             if port == 0 else CycleRequest(w1=FullWrite(True, raw_id, line)))
                    await _edge(agent, write, ledger[guard])
                    if raw_id == slot:
                        ledger[slot] = line
                    await _read(agent, slot, ledger[slot])
                    await _read(agent, guard, ledger[guard])
                    await _read(agent, probe, ledger[slot])
                    await _sweep(agent, rng, ledger)
        await agent.finish(timeout_cycles=1)


@pytest.mark.random
@pytest.mark.scenario("S-Z-RESPONSE", "S-Z-STORAGE")
async def test_reset_windows(mshr_buffer_env, rng):
    """Vary high time and the position of one masked write under reset."""
    async with mshr_buffer_env as agent:
        ledger = await _populate(agent, rng)
        await _sweep(agent, rng, ledger)
        masks = [0, 1, 2, 3] * 4
        rng.shuffle(masks)
        for slot, mask in zip(ledger, masks, strict=True):
            guard = rng.choice([s for s in ledger if s != slot])
            await _read(agent, slot, ledger[slot])
            read_guard = CycleRequest(read=ReadRequest(True, guard))
            high = replace(read_guard, reset=True)
            await _between(agent, high, 0)
            duration = rng.randint(1, 6)
            position = rng.randrange(duration)
            line = _lines(rng, 1)[0]
            for index in range(duration):
                request = high
                if index == position:
                    request = replace(high, w0=MaskedWrite(True, slot, line, mask))
                await _edge(agent, request, 0)
            ledger[slot] = _masked(ledger[slot], line, mask)
            await _between(agent, read_guard, 0)
            await _edge(agent, CycleRequest(), 0)
            await _read(agent, guard, ledger[guard])
            await _read(agent, slot, ledger[slot])
            await _sweep(agent, rng, ledger)
        await agent.finish(timeout_cycles=1)
