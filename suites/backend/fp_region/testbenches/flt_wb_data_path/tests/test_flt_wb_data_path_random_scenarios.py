"""Constrained-random real-DUT scenarios for the FltWbDataPath contract.

Random frames are only a way to widen the legal input/history space of the
already-declared scenarios; they are not a substitute for the independent
expectation. Every round emits a legal nine-source frame through the
transaction API, and the expected registered/bypass fields are derived from the
emitted input history plus the declared map/merge/register/bypass/reset
contract (never from the DUT outputs).

The PRNG is seeded from the native DUT seed that the root fixture actually
handed to the constructor, so a ``RunToffee(seed=...)`` run is reproducible and
the declared seed is bound to the exact nodeid by the ToffeeUT evidence plugin.

Legal domain: a merge slot is either idle, has exactly one valid source, or
both sources carry the same destination and data (the compatible
same-destination frame). The OPEN-ENV-01 conflicting double-source frame stays
out of domain and is not generated.
"""

import random

import pytest

from suites.backend.fp_region.testbenches.flt_wb_data_path.env.bundle import DATA_WIDTH, PDEST_WIDTH, SOURCE_PORTS
from suites.backend.fp_region.testbenches.flt_wb_data_path.env.transaction import MERGE_SOURCES, SLOT_SOURCES, SourceRequest

DATA_MASK = (1 << DATA_WIDTH) - 1
PDEST_MASK = (1 << PDEST_WIDTH) - 1
NUM_SLOTS = 7


def _rng(env, salt):
    seed = getattr(getattr(env, "dut"), "seed", None)
    assert seed is not None, "random case requires a wired native seed"
    return random.Random((int(seed) * 1000003) ^ salt)


def _payload(rng):
    return rng.getrandbits(PDEST_WIDTH), rng.getrandbits(DATA_WIDTH)


def _state(requests):
    state = {source: (0, 0, 0) for source in SOURCE_PORTS}
    for request in requests:
        state[request.source] = (request.wen, request.pdest, request.data)
    return state


def _expected_registered(state, slot):
    wen = 0
    pdest = 0
    data = 0
    for source in SLOT_SOURCES[slot]:
        src_wen, src_pdest, src_data = state[source]
        if src_wen:
            wen = 1
            pdest |= src_pdest
            data |= src_data
    return wen, pdest & PDEST_MASK, data & DATA_MASK


def _expected_bypass(state, slot):
    sources = SLOT_SOURCES[slot]
    if len(sources) == 1:
        return int(state[sources[0]][2]) & DATA_MASK
    data = 0
    for source in sources:
        wen, _pdest, src_data = state[source]
        if wen:
            data |= src_data
    return data & DATA_MASK


def _merge_requests(rng, slot):
    source_a, source_b = MERGE_SOURCES[slot]
    mode = rng.choice(("idle", "a", "b", "both", "a", "b"))
    if mode == "idle":
        requests = []
        for source in (source_a, source_b):
            pdest, data = _payload(rng)
            requests.append(SourceRequest(source, 0, pdest, data))
        return requests
    if mode == "both":
        pdest, data = _payload(rng)
        return [
            SourceRequest(source_a, 1, pdest, data),
            SourceRequest(source_b, 1, pdest, data),
        ]
    active = source_a if mode == "a" else source_b
    idle = source_b if mode == "a" else source_a
    active_pdest, active_data = _payload(rng)
    idle_pdest, idle_data = _payload(rng)
    return [
        SourceRequest(active, 1, active_pdest, active_data),
        SourceRequest(idle, 0, idle_pdest, idle_data),
    ]


def _random_frame(rng):
    requests = []
    for slot in range(NUM_SLOTS):
        if slot in MERGE_SOURCES:
            requests.extend(_merge_requests(rng, slot))
            continue
        source = SLOT_SOURCES[slot][0]
        pdest, data = _payload(rng)
        wen = 1 if rng.random() < 0.6 else 0
        requests.append(SourceRequest(source, wen, pdest, data))
    return requests


def _check_frame(sample, requests):
    state = _state(requests)
    for source in SOURCE_PORTS:
        assert sample.inputs[source] == state[source], (
            f"input snapshot mismatch for {source}: "
            f"expected {state[source]} observed {sample.inputs[source]}"
        )
    for slot in range(NUM_SLOTS):
        exp_wen, exp_pdest, exp_data = _expected_registered(state, slot)
        got = sample.registered[slot]
        assert got.wen == exp_wen, (
            f"slot{slot} registered wen: expected {exp_wen} observed {got.wen}"
        )
        if exp_wen:
            assert (got.pdest, got.data) == (exp_pdest, exp_data), (
                f"slot{slot} registered payload: expected "
                f"(0x{exp_pdest:02x}, 0x{exp_data:016x}) observed "
                f"(0x{got.pdest:02x}, 0x{got.data:016x})"
            )
        exp_bypass = _expected_bypass(state, slot)
        assert sample.bypass[slot] == exp_bypass, (
            f"slot{slot} bypass: expected 0x{exp_bypass:016x} "
            f"observed 0x{sample.bypass[slot]:016x}"
        )


async def _drive(env, requests):
    if not getattr(env, "_random_primed", False):
        env.clear_inputs()
        await env.reset()
        env._random_primed = True
    env.clear_inputs()
    env.emit_all(requests)
    return (await env.accept(2))[-1]


async def _finish_ok(env):
    status = await env.finish()
    assert status.failed == 0, f"direct comparison failed: {status!r}"
    assert status.checked > 0, "no comparison was performed"


@pytest.mark.random
@pytest.mark.scenario(
    "S-MAP-DIRECT",
    "S-MAP-MERGE0-EU0",
    "S-MAP-MERGE0-EU1",
    "S-MAP-MERGE6-EU0",
    "S-MAP-MERGE6-EU2",
    "S-MAP-OVERALL",
)
async def test_random_slot_mapping(flt_wb_data_path__env):
    """Random legal frames exercise all direct/merge slot mappings together."""
    env = flt_wb_data_path__env
    rng = _rng(env, 0x51)
    seen = set()
    for _ in range(20):
        requests = _random_frame(rng)
        sample = await _drive(env, requests)
        _check_frame(sample, requests)
        for slot in range(NUM_SLOTS):
            if sample.registered[slot].wen:
                seen.add(slot)
    assert seen == set(range(NUM_SLOTS)), f"random frames missed slots: {sorted(seen)}"
    await _finish_ok(env)


@pytest.mark.random
@pytest.mark.scenario("S-REG-WEN", "S-BOUNDARY")
async def test_random_registered_wen_stream(flt_wb_data_path__env):
    """A bounded random frame stream keeps the one-cycle wen relation and counts."""
    env = flt_wb_data_path__env
    rng = _rng(env, 0x7E)
    expected_writes = [0] * NUM_SLOTS
    observed_writes = [0] * NUM_SLOTS
    for _ in range(24):
        requests = _random_frame(rng)
        sample = await _drive(env, requests)
        _check_frame(sample, requests)
        state = _state(requests)
        for slot in range(NUM_SLOTS):
            exp_wen = _expected_registered(state, slot)[0]
            if exp_wen:
                expected_writes[slot] += 1
            if sample.registered[slot].wen:
                observed_writes[slot] += 1
    assert observed_writes == expected_writes, (
        f"per-slot writeback count mismatch: expected {expected_writes} "
        f"observed {observed_writes}"
    )
    await _finish_ok(env)


@pytest.mark.random
@pytest.mark.scenario("S-REG-PAYLOAD-LATCH", "S-REG-PAYLOAD-HOLD")
async def test_random_payload_latch_and_hold(flt_wb_data_path__env):
    """Each slot latches a random payload and holds it across random idle frames."""
    env = flt_wb_data_path__env
    rng = _rng(env, 0x5A)
    for slot in range(NUM_SLOTS):
        source = SLOT_SOURCES[slot][0]
        pdest, data = _payload(rng)
        establish = [SourceRequest(source, 1, pdest, data)]
        if slot in MERGE_SOURCES:
            idle_source = MERGE_SOURCES[slot][1] if source == MERGE_SOURCES[slot][0] else MERGE_SOURCES[slot][0]
            idle_pdest, idle_data = _payload(rng)
            establish.append(SourceRequest(idle_source, 0, idle_pdest, idle_data))
        sample = await _drive(env, establish)
        _check_frame(sample, establish)
        assert (sample.registered[slot].wen, sample.registered[slot].pdest, sample.registered[slot].data) == (
            1,
            pdest,
            data,
        )
        for _ in range(2):
            hold_pdest, hold_data = _payload(rng)
            hold = [SourceRequest(source, 0, hold_pdest, hold_data)]
            if slot in MERGE_SOURCES:
                idle_source = MERGE_SOURCES[slot][1] if source == MERGE_SOURCES[slot][0] else MERGE_SOURCES[slot][0]
                idle_pdest, idle_data = _payload(rng)
                hold.append(SourceRequest(idle_source, 0, idle_pdest, idle_data))
            sample = await _drive(env, hold)
            _check_frame(sample, hold)
            held = sample.registered[slot]
            assert held.wen == 0, f"slot{slot} wen must stay 0 while idle"
            assert (held.pdest, held.data) == (pdest, data), (
                f"slot{slot} payload changed while wen=0: expected "
                f"(0x{pdest:02x}, 0x{data:016x}) observed "
                f"(0x{held.pdest:02x}, 0x{held.data:016x})"
            )
    await _finish_ok(env)


@pytest.mark.random
@pytest.mark.scenario("S-BYPASS-DIRECT", "S-BYPASS-MERGE")
async def test_random_bypass_values(flt_wb_data_path__env):
    """Random source data drives the same-cycle bypass for direct and merge slots."""
    env = flt_wb_data_path__env
    rng = _rng(env, 0xB7)
    for _ in range(12):
        requests = []
        for slot in range(NUM_SLOTS):
            if slot in MERGE_SOURCES:
                requests.extend(_merge_requests(rng, slot))
                continue
            source = SLOT_SOURCES[slot][0]
            pdest, data = _payload(rng)
            wen = 1 if rng.random() < 0.5 else 0
            requests.append(SourceRequest(source, wen, pdest, data))
        sample = await _drive(env, requests)
        _check_frame(sample, requests)
        for slot in range(NUM_SLOTS):
            assert env.bypass_response(slot) == sample.bypass[slot]
    await _finish_ok(env)


@pytest.mark.random
@pytest.mark.scenario("S-RESET-WEN", "S-RESET-PAYLOAD-HOLD")
async def test_random_reset_window(flt_wb_data_path__env):
    """Random established payloads survive an asynchronous reset with wen cleared."""
    env = flt_wb_data_path__env
    rng = _rng(env, 0xC3)
    established = {}
    for _ in range(4):
        requests = _random_frame(rng)
        sample = await _drive(env, requests)
        _check_frame(sample, requests)
        for slot in range(NUM_SLOTS):
            if sample.registered[slot].wen:
                established[slot] = (
                    sample.registered[slot].pdest,
                    sample.registered[slot].data,
                )
    assert established, "random window established no payload to observe across reset"

    env.clear_inputs()
    await env.reset()
    for slot, (pdest, data) in established.items():
        wb = env.registered(slot)
        assert wb.wen == 0, f"slot{slot} wen must be cleared by reset"
        assert (wb.pdest, wb.data) == (pdest, data), (
            f"slot{slot} payload was not held across reset: expected "
            f"(0x{pdest:02x}, 0x{data:016x}) observed "
            f"(0x{wb.pdest:02x}, 0x{wb.data:016x})"
        )

    recovery = _random_frame(rng)
    sample = await _drive(env, recovery)
    _check_frame(sample, recovery)
    await _finish_ok(env)
