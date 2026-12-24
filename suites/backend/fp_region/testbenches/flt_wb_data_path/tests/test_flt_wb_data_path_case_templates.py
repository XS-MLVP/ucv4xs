"""Per-scenario real-DUT cases for the FltWbDataPath verification spec.

Each test is bound to one active scenario from
``docs/spec/verification/FltWbDataPath.md`` with
``@pytest.mark.scenario(...)``. The stimulus is driven only through the
transaction API (``env.emit``/``env.emit_all`` + ``env.accept``), the
expectation is independently derived from the input history plus the declared
map/merge/register/bypass/reset contract (never from DUT internals), and the
same-cycle bypass / one-cycle registered fields are compared field by field.

The environment monitor also checks every falling-edge snapshot itself; the
assertions here make the scenario obligation explicit and stop the test at the
first field that differs, so a coverage bin can never stand in for a comparison.

The already-implemented basic cases (S-MAP-DIRECT, S-MAP-MERGE0-EU0/EU1,
S-MAP-MERGE6-EU0/EU2, S-BOUNDARY) live in ``test_api_functional.py``.
Deferred scenarios (S-MERGE-EXCL-CONFLICT, S-BYPASS-CONSUMER-VALID,
S-RESET-PAYLOAD-UNDEF) stay out of the active set while their contracts are
open and get no entry here.
"""

import pytest

from suites.backend.fp_region.testbenches.flt_wb_data_path.env.bundle import DATA_WIDTH, PDEST_WIDTH, SOURCE_PORTS
from suites.backend.fp_region.testbenches.flt_wb_data_path.env.transaction import (
    MERGE_SOURCES,
    SLOT_SOURCES,
    SOURCE_TO_SLOT,
    SourceRequest,
)

DATA_MASK = (1 << DATA_WIDTH) - 1
PDEST_MASK = (1 << PDEST_WIDTH) - 1
NUM_SLOTS = 7

ALL_SOURCES = (
    "eu0_2",
    "eu1_0",
    "eu1_1",
    "eu1_2",
    "eu1_3",
    "eu0_6",
    "eu0_7",
    "eu0_8",
    "eu2_0",
)

BYPASS_BOUNDARY_VALUES = (
    0,
    DATA_MASK,
    0x5555_5555_5555_5555,
    0xAAAA_AAAA_AAAA_AAAA,
    1 << 0,
    1 << 32,
    1 << 63,
)


def _state_from_requests(requests):
    """Return the nine-source state produced by clearing then emitting."""
    state = {source: (0, 0, 0) for source in SOURCE_PORTS}
    for request in requests:
        state[request.source] = (request.wen, request.pdest, request.data)
    return state


def _expected_registered(state, slot):
    """Independent one-cycle writeback prediction for one slot."""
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
    """Independent same-cycle bypass prediction for one slot.

    Direct slots present their source data regardless of ``wen``; merge slots
    present the ``(wen ? payload : 0)`` bitwise OR of their two sources.
    """
    if len(SLOT_SOURCES[slot]) == 1:
        return int(state[SLOT_SOURCES[slot][0]][2]) & DATA_MASK
    data = 0
    for source in SLOT_SOURCES[slot]:
        wen, _pdest, src_data = state[source]
        if wen:
            data |= src_data
    return data & DATA_MASK


def _merge_idle(source):
    """Build a wen=0 idle request for the other source of a merge slot."""
    slot = SOURCE_TO_SLOT[source]
    other = [src for src in MERGE_SOURCES[slot] if src != source][0]
    return SourceRequest(other, 0, 0x7E, 0xF0F0_F0F0_F0F0_F0F0)


async def _drive(env, requests=()):
    """Clear the pins, emit one frame and advance two falling-edge samples.

    The second sample is the one at which the environment's one-cycle
    registered comparison sees the frame's writeback (the same pattern used by
    the existing basic transaction cases). The very first drive in each test
    runs the environment reset owner once so the driver writes are flushed
    against a settled clock phase before the first frame is observed.
    """
    if not getattr(env, "_case_clock_primer", False):
        env.clear_inputs()
        await env.reset()
        env._case_clock_primer = True
    env.clear_inputs()
    requests = list(requests)
    if requests:
        env.emit_all(requests)
    samples = await env.accept(2)
    return samples[-1]


def _check_frame(sample, requests):
    """Compare one full frame's nine inputs, seven registers and seven bypasses."""
    state = _state_from_requests(requests)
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
    return state


async def _drive_and_check(env, requests=()):
    sample = await _drive(env, requests)
    _check_frame(sample, requests)
    return sample


async def _finish_ok(env):
    status = await env.finish()
    assert status.failed == 0, f"direct comparison failed: {status!r}"
    return status


@pytest.mark.scenario("S-PORTS")
async def test_ports_static_contract(flt_wb_data_path__env):
    """S-PORTS: real top-level port name/direction/width contract.

    The bundle binds all 29 inputs (clock, reset, nine sources each with
    wen/pdest/data) and all 28 outputs (seven slots each with wen/pdest/data
    plus seven 64-bit bypass words); a missing port, wrong direction or trimmed
    width raises before any comparison. The audit result is recorded for
    C-PORTS.
    """
    env = flt_wb_data_path__env
    report = env.record_port_contract()
    assert report["input_count"] == 29
    assert report["output_count"] == 28
    assert report["duplicates"] == ()
    await _finish_ok(env)


@pytest.mark.scenario("S-MAP-OVERALL")
async def test_overall_slot_mapping(flt_wb_data_path__env):
    """S-MAP-OVERALL: whole seven-slot mapping.

    Every one of the nine sources is valid at least once (merge slots keep the
    other source wen=0 with a distinguishable payload), then one concurrent
    frame drives all seven slots with a legal writeback. The independent model
    derives each slot from the declared map, so an undeclared slot activation
    or a merge that leaks the idle source is caught.
    """
    env = flt_wb_data_path__env
    seen_slots = set()
    for index, source in enumerate(ALL_SOURCES):
        requests = [
            SourceRequest(
                source,
                1,
                (0x10 + index) & PDEST_MASK,
                0x0102_0304_0506_0700 + index,
            )
        ]
        slot = SOURCE_TO_SLOT[source]
        if slot in MERGE_SOURCES:
            requests.append(_merge_idle(source))
        sample = await _drive_and_check(env, requests)
        assert sample.registered[slot].wen == 1
        seen_slots.add(slot)

    concurrent = [
        SourceRequest("eu0_2", 1, 0x01, 0x1111_1111_1111_1111),
        SourceRequest("eu1_0", 0, 0x7E, 0xDEAD_BEEF_DEAD_BEEF),
        SourceRequest("eu1_1", 1, 0x02, 0x2222_2222_2222_2222),
        SourceRequest("eu1_2", 1, 0x03, 0x3333_3333_3333_3333),
        SourceRequest("eu1_3", 1, 0x04, 0x4444_4444_4444_4444),
        SourceRequest("eu0_6", 1, 0x05, 0x5555_5555_5555_5555),
        SourceRequest("eu0_7", 1, 0x06, 0x6666_6666_6666_6666),
        SourceRequest("eu0_8", 1, 0x07, 0x7777_7777_7777_7777),
        SourceRequest("eu2_0", 0, 0x3C, 0xAAAA_AAAA_AAAA_AAAA),
    ]
    sample = await _drive_and_check(env, concurrent)
    assert all(sample.registered[slot].wen == 1 for slot in range(NUM_SLOTS))
    assert seen_slots == set(range(NUM_SLOTS))
    await _finish_ok(env)


@pytest.mark.scenario("S-REG-WEN")
async def test_registered_wen_one_cycle_relation(flt_wb_data_path__env):
    """S-REG-WEN: registered wen is one cycle behind the accepted source.

    A bounded nine-frame window covers a single slot toggling, a multi-slot
    frame, an all-zero frame, an all-valid frame and both merge sources alone.
    Every frame's seven registered wen values must equal the independent
    previous-frame source prediction (slot0/slot6 use the OR).
    """
    env = flt_wb_data_path__env
    frames = [
        [SourceRequest("eu1_1", 1, 0x21, 0x1000_0000_0000_0001)],
        [],
        [
            SourceRequest("eu1_2", 1, 0x22, 0x2000_0000_0000_0002),
            SourceRequest("eu1_3", 1, 0x23, 0x3000_0000_0000_0003),
            SourceRequest("eu0_6", 1, 0x24, 0x4000_0000_0000_0004),
        ],
        [],
        [
            SourceRequest("eu0_2", 1, 0x31, 0xAAAA_0000_0000_0001),
            SourceRequest("eu1_1", 1, 0x32, 0xAAAA_0000_0000_0002),
            SourceRequest("eu1_2", 1, 0x33, 0xAAAA_0000_0000_0003),
            SourceRequest("eu1_3", 1, 0x34, 0xAAAA_0000_0000_0004),
            SourceRequest("eu0_6", 1, 0x35, 0xAAAA_0000_0000_0005),
            SourceRequest("eu0_7", 1, 0x36, 0xAAAA_0000_0000_0006),
            SourceRequest("eu0_8", 1, 0x37, 0xAAAA_0000_0000_0007),
        ],
        [SourceRequest("eu1_0", 1, 0x41, 0x5000_0000_0000_0005)],
        [SourceRequest("eu2_0", 1, 0x61, 0x6000_0000_0000_0006)],
        [SourceRequest("eu0_7", 1, 0x51, 0x7000_0000_0000_0007)],
        [],
    ]
    assert len(frames) >= 8
    for requests in frames:
        sample = await _drive_and_check(env, requests)
        state = _state_from_requests(requests)
        for slot in range(NUM_SLOTS):
            exp_wen, _p, _d = _expected_registered(state, slot)
            assert sample.registered[slot].wen == exp_wen
    await _finish_ok(env)


@pytest.mark.scenario("S-REG-PAYLOAD-LATCH")
async def test_registered_payload_latch(flt_wb_data_path__env):
    """S-REG-PAYLOAD-LATCH: a wen=1 source latches its merged/selected payload.

    Each of the seven slots is first driven idle (wen=0) and then with one
    source wen=1 and a fresh pdest/data; the next sampled writeback must equal
    that fresh payload.
    """
    env = flt_wb_data_path__env
    for slot in range(NUM_SLOTS):
        source = SLOT_SOURCES[slot][0]
        pdest = (0x20 + slot) & PDEST_MASK
        data = 0x1000_0000_0000_0000 + slot
        requests = [SourceRequest(source, 1, pdest, data)]
        if slot in MERGE_SOURCES:
            requests.append(_merge_idle(source))
        sample = await _drive(env, requests)
        _check_frame(sample, requests)
        wb = sample.registered[slot]
        assert (wb.wen, wb.pdest, wb.data) == (1, pdest, data)
    await _finish_ok(env)


@pytest.mark.scenario("S-REG-PAYLOAD-HOLD")
async def test_registered_payload_hold(flt_wb_data_path__env):
    """S-REG-PAYLOAD-HOLD: wen=0 keeps the previously latched payload.

    Each slot gets a known wen=1 value, then two idle frames change the owning
    source data/pdest with wen=0. The registered payload must stay at the old
    value; only the wen=1 transition establishes the expectation.
    """
    env = flt_wb_data_path__env
    for slot in range(NUM_SLOTS):
        source = SLOT_SOURCES[slot][0]
        old_pdest = (0x30 + slot) & PDEST_MASK
        old_data = 0x2000_0000_0000_0000 + slot
        requests = [SourceRequest(source, 1, old_pdest, old_data)]
        if slot in MERGE_SOURCES:
            requests.append(_merge_idle(source))
        sample = await _drive(env, requests)
        _check_frame(sample, requests)
        assert (sample.registered[slot].wen, sample.registered[slot].data) == (
            1,
            old_data,
        )

        for step in (1, 2):
            idle = [
                SourceRequest(
                    source,
                    0,
                    (old_pdest ^ (0x5A * step)) & PDEST_MASK,
                    (old_data ^ (0xA5A5_A5A5 * step)) & DATA_MASK,
                )
            ]
            sample = await _drive(env, idle)
            held = sample.registered[slot]
            assert held.wen == 0, f"slot{slot} wen must stay 0 while idle"
            assert (held.pdest, held.data) == (old_pdest, old_data), (
                f"slot{slot} payload changed while wen=0: "
                f"expected (0x{old_pdest:02x}, 0x{old_data:016x}) "
                f"observed (0x{held.pdest:02x}, 0x{held.data:016x})"
            )
    await _finish_ok(env)


@pytest.mark.scenario("S-BYPASS-DIRECT")
async def test_bypass_direct_slots(flt_wb_data_path__env):
    """S-BYPASS-DIRECT: same-cycle combinational bypass of the direct slots.

    Each direct slot drives its source data through 0, all-ones, 0x55, 0xaa and
    single-bit walking values with wen=0, and the same-sample bypass must equal
    that source data with no one-cycle delay.
    """
    env = flt_wb_data_path__env
    for slot in range(1, 6):
        source = SLOT_SOURCES[slot][0]
        for value in BYPASS_BOUNDARY_VALUES:
            requests = [SourceRequest(source, 0, 0x33, value)]
            sample = await _drive_and_check(env, requests)
            assert sample.bypass[slot] == value
            assert env.bypass_response(slot) == value
    await _finish_ok(env)


@pytest.mark.scenario("S-BYPASS-MERGE")
async def test_bypass_merge_slots(flt_wb_data_path__env):
    """S-BYPASS-MERGE: same-cycle combinational bypass of the merge slots.

    For slot0 and slot6 the two sources are driven single-active with the other
    idle but non-zero (so an unmasked OR would leak), then as one compatible
    same-destination double-source frame. The bypass is the masked OR.
    """
    env = flt_wb_data_path__env
    single_frames = (
        (
            "eu0_2",
            "eu1_0",
            0x11,
            0xAAAA_AAAA_AAAA_AAAA,
            0x22,
            0x5555_5555_5555_5555,
        ),
        (
            "eu0_8",
            "eu2_0",
            0x13,
            0x0123_4567_89AB_CDEF,
            0x24,
            0x0F0F_0F0F_0F0F_0F0F,
        ),
    )
    for active, idle, act_pdest, act_data, idle_pdest, idle_data in single_frames:
        slot = SOURCE_TO_SLOT[active]
        requests = [
            SourceRequest(active, 1, act_pdest, act_data),
            SourceRequest(idle, 0, idle_pdest, idle_data),
        ]
        sample = await _drive_and_check(env, requests)
        assert sample.bypass[slot] == act_data
        assert env.bypass_response(slot) == act_data

        reversed_requests = [
            SourceRequest(idle, 1, idle_pdest, idle_data),
            SourceRequest(active, 0, act_pdest, act_data),
        ]
        sample = await _drive_and_check(env, reversed_requests)
        assert sample.bypass[slot] == idle_data

    for slot in MERGE_SOURCES:
        a, b = MERGE_SOURCES[slot]
        same_data = 0x1234_5678_9ABC_DEF0
        requests = [
            SourceRequest(a, 1, 0x77, same_data),
            SourceRequest(b, 1, 0x77, same_data),
        ]
        sample = await _drive_and_check(env, requests)
        assert sample.bypass[slot] == same_data
    await _finish_ok(env)


@pytest.mark.scenario("S-RESET-WEN")
async def test_reset_clears_wen_and_recovers(flt_wb_data_path__env):
    """S-RESET-WEN: asynchronous reset clears the registered wen.

    A valid writeback is established, the source pins are idled, then the
    asynchronous reset is asserted between clock edges and released. The
    environment's reset owner checks the immediate clear; this test then drives
    a fresh legal input and checks the post-release recovery.
    """
    env = flt_wb_data_path__env
    sample = await _drive_and_check(
        env, [SourceRequest("eu1_1", 1, 0x21, 0x1122_3344_5566_7788)]
    )
    assert sample.registered[1].wen == 1

    env.clear_inputs()
    await env.reset()
    assert [env.registered(slot).wen for slot in range(NUM_SLOTS)] == [0] * NUM_SLOTS

    recovered = await _drive_and_check(
        env, [SourceRequest("eu1_2", 1, 0x22, 0x8877_6655_4433_2211)]
    )
    assert (recovered.registered[2].wen, recovered.registered[2].pdest) == (1, 0x22)
    await _finish_ok(env)


@pytest.mark.scenario("S-RESET-PAYLOAD-HOLD")
async def test_reset_holds_payload(flt_wb_data_path__env):
    """S-RESET-PAYLOAD-HOLD: asynchronous reset holds the payload.

    Three slots (both merge directions and one direct slot) are given known
    wen=1 payloads; the pins are idled and reset is asserted. Across the reset
    the payload keeps the pre-reset written value while every wen is cleared.
    """
    env = flt_wb_data_path__env
    established = {}
    for source in ("eu0_2", "eu1_1", "eu0_8"):
        slot = SOURCE_TO_SLOT[source]
        pdest = (0x40 + slot) & PDEST_MASK
        data = 0x3000_0000_0000_0000 + slot
        requests = [SourceRequest(source, 1, pdest, data)]
        if slot in MERGE_SOURCES:
            requests.append(_merge_idle(source))
        sample = await _drive_and_check(env, requests)
        assert (sample.registered[slot].wen, sample.registered[slot].data) == (
            1,
            data,
        )
        established[slot] = (pdest, data)

    env.clear_inputs()
    await env.reset()
    for slot, (pdest, data) in established.items():
        wb = env.registered(slot)
        assert wb.wen == 0, f"slot{slot} wen must be cleared by reset"
        assert (wb.pdest, wb.data) == (pdest, data), (
            f"slot{slot} payload was not held across reset: "
            f"expected (0x{pdest:02x}, 0x{data:016x}) "
            f"observed (0x{wb.pdest:02x}, 0x{wb.data:016x})"
        )
    await _finish_ok(env)
