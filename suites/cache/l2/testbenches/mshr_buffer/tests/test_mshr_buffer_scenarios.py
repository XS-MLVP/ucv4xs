"""Monitored MSHRBuffer leaf scenarios with fixed input-history controls.

Parent contracts and independent acceptance remain bounded by the four
OPEN entries in the verification specification.
"""

from dataclasses import replace

from suites.cache.l2.testbenches.mshr_buffer import coverage as cov
import pytest

from suites.cache.l2.testbenches.mshr_buffer.checker import ResponseMismatch
from suites.cache.l2.testbenches.mshr_buffer.env.transactions import (
    HALF_MASK, LINE_MASK, CycleRequest, FullWrite, MaskedWrite, ReadRequest,
    Phase,
)

MASK_CASES = [
    pytest.param(0b00, id="mask_00"),
    pytest.param(0b01, id="mask_01"),
    pytest.param(0b10, id="mask_10"),
    pytest.param(0b11, id="mask_11"),
]

ADDRESS_CASES = [
    pytest.param("w0", 0x00, id="w0_id00"),
    pytest.param("w0", 0x0F, id="w0_id0f"),
    pytest.param("w1", 0x00, id="w1_id00"),
    pytest.param("w1", 0x0F, id="w1_id0f"),
]

MISS_CASES = [
    pytest.param("w0", 0x10, id="w0_id10"),
    pytest.param("w0", 0x20, id="w0_id20"),
    pytest.param("w0", 0x40, id="w0_id40"),
    pytest.param("w0", 0x80, id="w0_id80"),
    pytest.param("w0", 0xFF, id="w0_idff"),
    pytest.param("w1", 0x10, id="w1_id10"),
    pytest.param("w1", 0x20, id="w1_id20"),
    pytest.param("w1", 0x40, id="w1_id40"),
    pytest.param("w1", 0x80, id="w1_id80"),
    pytest.param("w1", 0xFF, id="w1_idff"),
]

OLD_READ_CASES = [
    pytest.param("w0_same_01", id="overlap_w0_mask01"),
    pytest.param("w1_same_full", id="overlap_w1_full"),
    pytest.param("both_same_w0_mask10", id="overlap_collision_mask10"),
    pytest.param("w1_other_slot", id="control_w1_slot4"),
    pytest.param("w0_same_mask00", id="control_w0_mask00"),
    pytest.param("no_write", id="control_no_write"),
]


H = int("935AC60F" * 8, 16)
L = int("28D74BE1" * 8, 16)
J = int("760B91DE" * 8, 16)
I = int("D32CA578" * 8, 16)
K = int("5AF068B3" * 8, 16)
G = int("B714D926" * 8, 16)
A = int("E5A3248D" * 8, 16)
B = int("4C1FB769" * 8, 16)
C = int("1739F4B6" * 8, 16)
D = int("ADC83652" * 8, 16)
E = int("E50F6071" * 8, 16)
F = int("F6107182" * 8, 16)
ZERO = 0
FULL = LINE_MASK


def _line(high, low):
    return (high << 256) | low


def _w0(raw_id, data, mask=0b11, valid=True):
    return MaskedWrite(valid=valid, raw_id=raw_id, data=data, beat_mask=mask)


def _w1(raw_id, data, valid=True):
    return FullWrite(valid=valid, raw_id=raw_id, data=data)


def _read(raw_id, valid=True):
    return ReadRequest(valid=valid, raw_id=raw_id)


def _port_write(port, raw_id, data):
    if port == "w0":
        return CycleRequest(w0=_w0(raw_id, data))
    return CycleRequest(w1=_w1(raw_id, data))


async def _send(agent, request, expected=None, known_mask=FULL):
    observation = await agent.transact(request)
    snapshot = observation.snapshot
    assert snapshot.phase is Phase.EDGE_SETTLED
    assert snapshot.inputs == request
    assert observation.response_sampled
    if known_mask:
        assert observation.known_mask == known_mask
        assert observation.compared_bits == known_mask.bit_count()
        assert observation.expected == (expected & known_mask)
        assert observation.comparison_passed is True
        agent.check_response(observation, expected=expected)
    else:
        assert observation.known_mask == 0
        assert observation.compared_bits == 0
        assert observation.expected is None
        assert observation.comparison_passed is None
    return observation


async def _write(agent, request):
    observation = await agent.transact(request)
    assert observation.snapshot.phase is Phase.EDGE_SETTLED
    assert observation.snapshot.inputs == request
    assert observation.response_sampled
    assert observation.request_offered
    assert observation.accepted is None
    return observation


async def _read_fixed(agent, raw_id, expected, known_mask=FULL):
    observation = await _send(
        agent, CycleRequest(read=_read(raw_id)), expected, known_mask,
    )
    assert observation.request_offered
    assert observation.accepted is None
    return observation


def _response_copy(observation, data):
    """Isolate comparator controls from DUT history and coverage samples."""
    return replace(observation, snapshot=replace(observation.snapshot, response=data))


def _reject_response_copy(agent, observation, data):
    assert observation.comparison_passed is True
    probe = _response_copy(observation, data)
    with pytest.raises(ResponseMismatch) as caught:
        agent.check_response(probe, expected=observation.expected)
    assert caught.value.snapshot is probe.snapshot
    assert caught.value.known_mask == observation.known_mask


def _wrong_known_bit_control(agent, observation):
    assert observation.known_mask
    wrong = observation.expected ^ (observation.known_mask & -observation.known_mask)
    with pytest.raises(ResponseMismatch):
        agent.check_response(observation, expected=wrong)


class _History:
    """Keep actual checked windows separate from the planned obligations."""

    def __init__(self, *required):
        self.required = frozenset((*required, "finish"))
        self.observed = {}
        self.settled = set()

    def add(self, name, result):
        assert name not in self.settled and "finish" not in self.settled
        self.observed[name] = cov.from_checked(result)
        self.settled.add(name)
        return result

    async def edge(self, agent, name, request, expected, mask=FULL):
        return self.add(name, await _send(agent, request, expected, mask))

    async def read(self, agent, name, slot, expected, mask=FULL):
        return self.add(name, await _read_fixed(agent, slot, expected, mask))

    async def between(self, agent, name, request, expected):
        result = await agent.between_edges(request)
        assert result.snapshot.phase is Phase.BETWEEN_EDGES
        assert result.snapshot.inputs == request
        assert result.known_mask == FULL and result.expected == expected
        agent.check_response(result, expected=expected)
        return self.add(name, result)

    def reject(self, agent, name, result, wrong):
        assert name not in self.settled
        with pytest.raises(ResponseMismatch) as caught:
            agent.check_response(result, expected=wrong)
        assert caught.value.snapshot is result.snapshot
        self.settled.add(name)

    def window(self, origin):
        window = cov.CompletedWindow(
            self.observed[origin], tuple(self.observed.values()),
            self.required, frozenset(self.settled),
        )
        assert window.closed, (self.required - self.settled, self.settled - self.required)
        return window


async def _finish(agent, *histories):
    await agent.finish(timeout_cycles=1)
    for history in histories:
        history.settled.add("finish")
        assert history.settled == history.required


async def _seed_three(agent):
    await _write(agent, CycleRequest(w1=_w1(3, _line(H, L))))
    await _read_fixed(agent, 3, _line(H, L))
    await _write(agent, CycleRequest(w1=_w1(4, _line(J, I))))
    await _read_fixed(agent, 4, _line(J, I))
    await _write(agent, CycleRequest(w1=_w1(5, _line(K, G))))
    await _read_fixed(agent, 5, _line(K, G))


def _sentinel(slot):
    high = int(f"{0x6E310000 + slot:08X}" * 8, 16)
    low = int(f"{0xB4CA0100 + slot:08X}" * 8, 16)
    return _line(high, low)


async def _seed_sixteen(agent):
    for slot in range(16):
        expected = _sentinel(slot)
        await _write(agent, CycleRequest(w1=_w1(slot, expected)))
        await _read_fixed(agent, slot, expected)


async def _three_reads(agent, trace, target, other, prefix=""):
    await trace.read(agent, prefix + "target", 3, target)
    await trace.read(agent, prefix + "other", 4, other)
    await trace.read(agent, prefix + "guard", 5, _line(K, G))


@pytest.mark.scenario("S-W-MASK")
@pytest.mark.parametrize("mask", MASK_CASES)
@pytest.mark.asyncio
async def test_s_w_mask_per_mask_characterization(mshr_buffer_env, mask):
    """Use CycleRequest/FullWrite after known slot 3/4/5 setup. On N issue
    only w0 to ID 3 with {B,A} and the selected 00/01/10/11 mask. On the
    settled N+1 and later read edges compare slot 3 against the fixed
    {H,L}/{H,A}/{B,L}/{B,A} table, then read slots 4 and 5 against their
    fixed setup writes. Use the actual captured pre-write history and the
    same full-field comparison path for an expected-data error control that
    swaps mask bits or changes one target/guard slot. Keep reset low and
    valid fields stable through each edge. Require all writes and reads to
    be sampled, compare every known bit, verify no unintended slot or held
    response change, and finish with no pending comparison obligation.
    Candidate mask behavior remains characterization under OPEN-DOMAIN-01.
    """
    capture = cov.MSHRBufferCoverage()
    required = frozenset({"origin", "target", "wrong-data-control", "repeat", "guard4", "guard5", "finish"})
    settled = set()
    async with mshr_buffer_env as agent:
        await _seed_three(agent)
        updated = {0: _line(H, L), 1: _line(H, A), 2: _line(B, L), 3: _line(B, A)}[mask]
        origin = await _write(agent, CycleRequest(w0=_w0(3, _line(B, A), mask)))
        assert origin.comparison_passed is True and origin.known_mask == FULL
        agent.check_response(origin, expected=_line(K, G))
        settled.add("origin")
        first_read = await _read_fixed(agent, 3, updated)
        settled.add("target")
        _wrong_known_bit_control(agent, first_read)
        # Zero-mask overwrite, swapped half selects and a dropped high half.
        wrong = {0: _line(B, A), 1: _line(B, L), 2: _line(H, A), 3: _line(H, A)}
        _reject_response_copy(agent, first_read, wrong[mask])
        settled.add("wrong-data-control")
        repeat = await _read_fixed(agent, 3, updated)
        settled.add("repeat")
        guard4 = await _read_fixed(agent, 4, _line(J, I))
        _reject_response_copy(agent, guard4, _line(J, A))
        settled.add("guard4")
        guard5 = await _read_fixed(agent, 5, _line(K, G))
        settled.add("guard5")
        await agent.finish(timeout_cycles=1)
        settled.add("finish")
    observed = tuple(cov.from_checked(item) for item in (origin, first_read, repeat, guard4, guard5))
    window = cov.CompletedWindow(observed[0], observed, required, frozenset(settled))
    assert window.closed
    capture.sample_write(window)


@pytest.mark.scenario("S-W-INVALID")
@pytest.mark.asyncio
async def test_s_w_invalid_off_edge_and_invalid_write_characterization(mshr_buffer_env):
    """Build fixed sentinels in slots 3/4/5 and first capture slot 5's known
    response. Use CycleRequest windows with both write valids low while
    changing IDs, masks, and payloads, plus separate between_edges valid
    pulses that return low before the next rising edge. Then present each
    port's positive control as its own valid CycleRequest edge. At settled
    response windows compare the held slot-5 value, and after an idle edge
    read all three slots against the input-write ledger. Pair each rejected
    off-edge/invalid history with its actual-edge write control so a
    valid-gating or spurious-pulse error changes the same comparison.
    Require no delayed write, response update, extra event, or uncleared
    sample obligation. These are leaf characterization inputs; producer
    legality remains OPEN-DOMAIN-01.
    """
    coverage = cov.MSHRBufferCoverage()
    trace = _History("invalid", "pulse0", "idle0", "pulse1", "idle1",
                     "target", "other", "guard")
    async with mshr_buffer_env as agent:
        await _seed_three(agent)
        held = _line(K, G)
        invalid = CycleRequest(
            read=_read(4, False), w0=_w0(3, _line(B, A), 3, False),
            w1=_w1(4, _line(D, C), False),
        )
        await trace.edge(agent, "invalid", invalid, held)
        for index, pulse in enumerate((
            CycleRequest(w0=_w0(3, _line(B, A))),
            CycleRequest(w1=_w1(4, _line(D, C))),
        )):
            await trace.between(agent, f"pulse{index}", pulse, held)
            await trace.edge(agent, f"idle{index}", CycleRequest(), held)
        await _three_reads(agent, trace, _line(H, L), _line(J, I))
        await _send(agent, CycleRequest(w0=_w0(3, _line(B, A))), held)
        await _send(agent, CycleRequest(w1=_w1(4, _line(D, C))), held)
        await _read_fixed(agent, 3, _line(B, A))
        await _read_fixed(agent, 4, _line(D, C))
        await _read_fixed(agent, 5, held)
        await _finish(agent, trace)
    for key in ("invalid", "pulse0", "pulse1"):
        coverage.sample_write(trace.window(key))


@pytest.mark.scenario("S-W-MASK")
@pytest.mark.asyncio
async def test_s_w_mask_full_port_control(mshr_buffer_env):
    """Check the full-port control with the same payload and guards as w0."""
    coverage = cov.MSHRBufferCoverage()
    trace = _History("write", "target", "other", "guard", "reject")
    async with mshr_buffer_env as agent:
        await _seed_three(agent)
        await trace.edge(agent, "write", CycleRequest(w1=_w1(3, _line(B, A))), _line(K, G))
        await _three_reads(agent, trace, _line(B, A), _line(J, I))
        trace.reject(agent, "reject", await _read_fixed(agent, 3, _line(B, A)), _line(H, A))
        await _finish(agent, trace)
    coverage.sample_write(trace.window("write"))


@pytest.mark.scenario("S-W-STREAM")
@pytest.mark.parametrize("first_mask,second_mask", [(0b01, 0b10)])
@pytest.mark.asyncio
async def test_s_w_stream_consecutive_edges_and_read_after_write(mshr_buffer_env, first_mask, second_mask):
    """Preload known slots 3/4/5. On consecutive stable rising-edge
    CycleRequest transactions, drive only w0 to ID 3 with {B,A}/01 then
    {D,C}/10, while the second edge also reads ID 3. At N+1's settled
    response compare the pre-edge first-write value {H,A}; on the next
    write-idle read compare {D,A}, then compare untouched slots 4/5.
    A paired second-edge-valid-low control must leave {H,A}; wrong-mask,
    stale-data, and same-edge write-through values must fail the identical
    full-line comparison. Track both write snapshots separately and bound
    completion by these reads and a no-pending-obligation finish.
    For a producer-backed refill variant, follow the pinned refillBuf route:
    use one allocated live MSHR ID, supply both distinct RXDAT half-beats in
    order before reading that same ID, then compare the complete line from
    the two driven halves. This is only a narrow line-level ledger and does
    not establish early half-line readability, concurrency, ownership, or
    reset rules. The raw leaf stream remains characterization.
    """
    coverage = cov.MSHRBufferCoverage()
    trace = _History("first", "second", "target", "other", "guard", "through", "stale")
    async with mshr_buffer_env as agent:
        await _seed_three(agent)
        await trace.edge(agent, "first", CycleRequest(w0=_w0(3, _line(B, A), first_mask)), _line(K, G))
        second = await trace.edge(
            agent, "second", CycleRequest(read=_read(3), w0=_w0(3, _line(D, C), second_mask)),
            _line(H, A),
        )
        trace.reject(agent, "through", second, _line(D, A))
        trace.reject(agent, "stale", second, _line(H, L))
        await _three_reads(agent, trace, _line(D, A), _line(J, I))
        await _seed_three(agent)
        await _write(agent, CycleRequest(w0=_w0(3, _line(B, A), first_mask)))
        await _send(agent, CycleRequest(
            read=_read(3), w0=_w0(3, _line(D, C), second_mask, False),
        ), _line(H, A))
        await _read_fixed(agent, 3, _line(H, A))
        await _read_fixed(agent, 4, _line(J, I))
        await _read_fixed(agent, 5, _line(K, G))

        first_half = int("0123456789ABCDEF" * 4, 16)
        second_half = int("FEDCBA9876543210" * 4, 16)
        refill_id = 6
        first_data = _line(first_half, first_half)
        second_data = _line(second_half, second_half)
        first_observation = await _write(
            agent, CycleRequest(w0=_w0(refill_id, first_data, 0b01)),
        )
        second_observation = await _write(
            agent, CycleRequest(w0=_w0(refill_id, second_data, 0b10)),
        )
        first_snapshot = first_observation.snapshot.inputs
        second_snapshot = second_observation.snapshot.inputs
        assert first_snapshot.w0.raw_id == second_snapshot.w0.raw_id == refill_id
        assert first_snapshot.w0.beat_mask == 0b01
        assert second_snapshot.w0.beat_mask == 0b10
        assert first_snapshot.w0.data == first_data
        assert second_snapshot.w0.data == second_data
        refill = await _read_fixed(agent, refill_id, _line(second_half, first_half))
        assert first_observation.snapshot.edge + 1 == second_observation.snapshot.edge
        assert second_observation.snapshot.edge + 1 == refill.snapshot.edge
        with pytest.raises(ResponseMismatch):
            agent.check_response(refill, expected=_line(first_half, second_half))
        await _finish(agent, trace)
    coverage.sample_write(trace.window("second"))


@pytest.mark.scenario("S-C-SAME")
@pytest.mark.parametrize("mask", MASK_CASES)
@pytest.mark.asyncio
async def test_s_c_same_slot_collision_and_delayed_side_effect_control(mshr_buffer_env, mask):
    """For each mask, rebuild slots 3/4/5 and issue both valid writes on N
    to ID 3, w0={B,A}/mask and w1={D,C}. Read ID 3 on N+1 and N+2, replay
    it on N+3, then read guard slots 4/5. Compare each settled full line
    against the fixed table {H,L}/{H,A}/{B,L}/{B,A}; pair with a later
    single w1 write and read as the positive control. A wrong-rule control
    that applies the losing w1 half or writes it one idle edge later must
    differ in the same read path. For any producer-backed refill variant,
    preserve the same allocated live ID and provide both RXDAT half-beats
    before the full-line read. This does not prove legal same-ID collision
    or arbitration ownership, which remain OPEN-OWNER-01. Finish only after
    all N+1/N+2/N+3, guard, and new-write obligations are compared.
    """
    coverage = cov.MSHRBufferCoverage()
    trace = _History("collision", "target", "repeat", "delayed", "guard4", "guard5",
                     "loser", "new-write", "new-read")
    async with mshr_buffer_env as agent:
        await _seed_three(agent)
        await trace.edge(
            agent, "collision",
            CycleRequest(read=_read(3), w0=_w0(3, _line(B, A), mask), w1=_w1(3, _line(D, C))),
            _line(H, L),
        )
        selected = {
            0: _line(H, L),
            1: _line(H, A),
            2: _line(B, L),
            3: _line(B, A),
        }[mask]
        target = await trace.read(agent, "target", 3, selected)
        _wrong_known_bit_control(agent, target)
        trace.reject(agent, "loser", target, _line(D, C))
        if mask == 0b01:
            _reject_response_copy(agent, target, _line(D, A))
        await trace.read(agent, "repeat", 3, selected)
        await trace.read(agent, "delayed", 3, selected)
        await trace.read(agent, "guard4", 4, _line(J, I))
        await trace.read(agent, "guard5", 5, _line(K, G))
        await trace.edge(agent, "new-write", CycleRequest(w1=_w1(3, _line(D, C))), _line(K, G))
        await trace.read(agent, "new-read", 3, _line(D, C))

        # Repeat from the same precondition with only the w1 payload changed.
        # Keep one coverage origin per mask. The pair checks independence.
        await _seed_three(agent)
        alternate = _line(E, F)
        await _send(agent, CycleRequest(
            read=_read(3), w0=_w0(3, _line(B, A), mask), w1=_w1(3, alternate),
        ), _line(H, L))
        for _ in range(3):
            await _read_fixed(agent, 3, selected)
        await _read_fixed(agent, 4, _line(J, I))
        await _read_fixed(agent, 5, _line(K, G))
        await _send(agent, CycleRequest(w1=_w1(3, alternate)), _line(K, G))
        await _read_fixed(agent, 3, alternate)
        await _finish(agent, trace)
    coverage.sample_collision(trace.window("collision"))


@pytest.mark.scenario("S-C-DISTINCT")
@pytest.mark.parametrize("mask", MASK_CASES)
@pytest.mark.asyncio
async def test_s_c_distinct_slots_parallel_writes_and_same_slot_control(mshr_buffer_env, mask):
    """Rebuild fixed slots 3/4/5. On N drive w0 to ID 3 with {B,A}/mask
    and w1 to ID 4 with {D,C}; then read both targets and guard slot 5 at
    settled windows. Compare slot 3 with the mask table, slot 4 with the
    complete w1 input, and slot 5 with its original sentinel. Pair the same
    inputs with w1 changed to ID 3 and verify slot 4 stays at {J,I}. A
    global-priority or shared-mask error must change these same comparisons.
    Preserve captured raw IDs and both port snapshots. Require every target,
    guard, paired control, and bounded finish obligation. This raw
    concurrency characterization does not assert producer permission under
    OPEN-OWNER-01.
    """
    coverage = cov.MSHRBufferCoverage()
    pair = []
    async with mshr_buffer_env as agent:
        updated = {0: _line(H, L), 1: _line(H, A), 2: _line(B, L), 3: _line(B, A)}[mask]
        for second_slot, other in ((4, _line(D, C)), (3, _line(J, I))):
            await _seed_three(agent)
            trace = _History("collision", "target", "other", "guard", "repeat", "reject")
            await trace.edge(agent, "collision", CycleRequest(
                w0=_w0(3, _line(B, A), mask), w1=_w1(second_slot, _line(D, C)),
            ), _line(K, G))
            await _three_reads(agent, trace, updated, other)
            await trace.read(agent, "repeat", 3, updated)
            control = await _read_fixed(agent, 4, other)
            trace.reject(agent, "reject", control, _line(J, I) if second_slot == 4 else _line(D, C))
            pair.append(trace)
        await _finish(agent, *pair)
    coverage.sample_collision(pair[0].window("collision"))


async def _address_history(agent, request, before, after):
    """Discharge one raw write before any subsequent address experiment."""
    trace = _History("origin", *(f"slot-{slot}" for slot in range(16)),
                     "idle", "late-0", "late-15", "neighbor")
    await trace.edge(agent, "origin", request, before[15])
    for slot in range(16):
        result = await trace.read(agent, f"slot-{slot}", slot, after[slot])
        if slot == 0:
            trace.reject(agent, "neighbor", result, after[1])
        for write in (request.w0, request.w1):
            if not write.valid:
                continue
            if write.raw_id == slot:
                _wrong_known_bit_control(agent, result)
            elif write.raw_id >= 16 and slot == (write.raw_id & 0x0F):
                # An erroneous truncation would have installed this payload.
                assert write.data != after[slot]
                with pytest.raises(ResponseMismatch):
                    agent.check_response(result, expected=write.data)
    await trace.edge(agent, "idle", CycleRequest(), after[15])
    for slot in (0, 15):
        await trace.read(agent, f"late-{slot}", slot, after[slot])
    return trace


@pytest.mark.scenario("S-A-HIT")
@pytest.mark.parametrize("port,raw_id", ADDRESS_CASES)
@pytest.mark.asyncio
async def test_s_a_hit_write_boundaries_with_full_slot_sentinels(mshr_buffer_env, port, raw_id):
    """Before each case write distinct fixed sentinels to all 16 physical
    slots. Send one valid full write on the selected port to raw ID 0x00 or
    0x0f at a stable reset-low edge. Pair it with the same port's 0x10 or
    0xff high-bit probe. Read every slot in settled edges and compare the
    intended anchor and all unchanged sentinels to the independent input
    table. Include a wrong-neighbor-slot comparison control. Keep original
    8-bit IDs in the monitor ledger and finish after both anchor and probe
    histories are fully read back. Nonzero-high-bit traffic is leaf port
    pressure; legal identity and encoding remain OPEN-DOMAIN-01.
    """
    coverage = cov.MSHRBufferCoverage()
    async with mshr_buffer_env as agent:
        await _seed_sixteen(agent)
        probe = 0x10 if raw_id == 0 else 0xFF
        payload = _line(B, A) if port == "w0" else _line(D, C)
        initial = {slot: _sentinel(slot) for slot in range(16)}
        updated = {**initial, raw_id: payload}
        hit = await _address_history(agent, _port_write(port, raw_id, payload), initial, updated)
        miss = await _address_history(agent, _port_write(port, probe, _line(E, F)), updated, updated)
        await _finish(agent, hit, miss)
    coverage.sample_write_address(hit.window("origin"))


@pytest.mark.scenario("S-A-MISS")
@pytest.mark.parametrize("port,raw_id", MISS_CASES)
@pytest.mark.asyncio
async def test_s_a_miss_high_bit_and_mixed_hit_characterization(mshr_buffer_env, port, raw_id):
    """Initialize all 16 slots with distinct fixed sentinels, then on a
    reset-low stable edge issue one selected-port write using the exact
    parameterized raw ID and distinct payload. Read back every physical
    slot in settled windows and compare the original table. Add paired
    legal-low-ID hit, mixed 0x00/0x10 role-swapped writes, and dual-miss
    histories as separately checked histories before finish.
    A deliberately low-four-bit-truncated expected map must be rejected
    by the same slot comparisons. Record raw IDs, port, and mask per edge,
    check slots 0/15 and all guards for delayed effects, then finish with
    every read accounted. High IDs are port-pressure probes, not claims
    about producer-valid IDs under OPEN-DOMAIN-01.
    """
    coverage = cov.MSHRBufferCoverage()
    async with mshr_buffer_env as agent:
        await _seed_sixteen(agent)
        initial = {slot: _sentinel(slot) for slot in range(16)}
        miss_data = _line(D, C) if port == "w1" else _line(B, A)
        miss = await _address_history(agent, _port_write(port, raw_id, miss_data), initial, initial)
        hit_id = 15 if raw_id == 0xFF else 0
        updated = {**initial, hit_id: _line(E, F)}
        hit = await _address_history(agent, _port_write(port, hit_id, _line(E, F)), initial, updated)
        # Each legal hit changes slot 0, so suppressing either writer is visible.
        mixed = []
        for request, expected_zero in (
            (CycleRequest(w0=_w0(0, _line(B, A)), w1=_w1(0x10, _line(D, C))), _line(B, A)),
            (CycleRequest(w0=_w0(0x10, _line(B, A)), w1=_w1(0, _line(D, C))), _line(D, C)),
            (CycleRequest(w0=_w0(0x10, _line(B, A)), w1=_w1(0xFF, _line(K, G))), _line(D, C)),
        ):
            after = {**updated, 0: expected_zero}
            mixed.append(await _address_history(agent, request, updated, after))
            updated = after
        await _finish(agent, miss, hit, *mixed)
    for trace in (miss, *mixed):
        coverage.sample_write_address(trace.window("origin"))


@pytest.mark.scenario("S-A-ALIAS")
@pytest.mark.parametrize("raw_id,neighbor", [
    (0x10, 0x01),
    (0x20, 0x01),
    (0x40, 0x01),
    (0x80, 0x01),
    (0xFF, 0x0E),
])
@pytest.mark.asyncio
async def test_s_a_alias_read_high_bits_with_neighbor_control(mshr_buffer_env, raw_id, neighbor):
    """Write distinct sentinels to all physical slots. First read the
    anchors 0x00/0x0f and the parameterized neighbor, then
    issue the high-bit raw read on its own stable reset-low CycleRequest
    rising edge. Compare each settled full response to the fixed physical
    slot ledger, preserving original IDs in observations. The different
    neighbor response is the paired control against stale or fixed-slot
    capture. Read legal low anchors afterward to prove the read probes
    caused no storage side effect. Require every input edge and response
    sample to be accounted before bounded finish. High-bit reads describe
    leaf port behavior only. Physical aliasing does not establish parent
    logical identity under OPEN-DOMAIN-01.
    """
    coverage = cov.MSHRBufferCoverage()
    trace = _History("anchor0", "anchor15", "neighbor", "alias", "reject",
                     "repeat", "check0", "check15")
    async with mshr_buffer_env as agent:
        await _seed_sixteen(agent)
        low_slot = 15 if raw_id == 0xFF else 0
        await trace.read(agent, "anchor0", 0, _sentinel(0))
        await trace.read(agent, "anchor15", 15, _sentinel(15))
        await trace.read(agent, "neighbor", neighbor, _sentinel(neighbor))
        alias = await trace.read(agent, "alias", raw_id, _sentinel(low_slot))
        trace.reject(agent, "reject", alias, _sentinel(neighbor))
        await trace.read(agent, "repeat", neighbor, _sentinel(neighbor))
        await trace.read(agent, "check0", 0, _sentinel(0))
        await trace.read(agent, "check15", 15, _sentinel(15))
        await _finish(agent, trace)
    coverage.sample_read_alias(trace.window("alias"))


@pytest.mark.scenario("S-R-OLD")
@pytest.mark.parametrize("case", OLD_READ_CASES)
@pytest.mark.asyncio
async def test_s_r_old_overlap_replay_and_paired_controls(mshr_buffer_env, case):
    """Retain the existing test_basic_api S-R-OLD node as the executed
    minimum API child. This separate template rebuilds fixed {H,L}, {J,I},
    {K,G} slots 3/4/5, captures slot 5 first, then reads ID 3 on N while
    applying the named overlap or control through CycleRequest. Cases cover
    w0 same-slot mask 01, w1 same-slot full write, same-slot dual write
    with w0 mask 10, w1 on slot 4, w0 same-slot mask 00, and no write.
    Compare N's settled response to pre-edge {H,L}; then reread ID 3 and
    guards against the fixed input-history table, including the expected
    {H,A}, {D,C}, {B,L}, or unchanged values. Include explicit replay of
    the no-write and overlap histories so late response or changed payload
    controls are distinguishable. No overlap may suppress the old-value
    read, clear storage, alter guards, or create an extra response event.
    For a producer-backed refill sample, allocate and retain the same live
    MSHR ID, deliver both distinct RXDAT half-beats before reading that ID,
    and compare only the resulting complete line from the two driven halves.
    This narrow route does not establish half-line early readability,
    concurrency, ownership, or reset behavior. The raw leaf request
    histories remain characterization under OPEN-DOMAIN-01/OWNER-01.
    Finish after N's full snapshot, old-value sample, replay, positive
    controls, and slots 3/4/5 readback are reconciled.
    """
    coverage = cov.MSHRBufferCoverage()
    trace = _History("prior", "overlap", "target", "repeat", "other", "guard", "wrong")
    async with mshr_buffer_env as agent:
        await _seed_three(agent)
        await trace.read(agent, "prior", 5, _line(K, G))
        old_value = _line(H, L)
        writes = {
            "w0_same_01": CycleRequest(w0=_w0(3, _line(B, A), 1)),
            "w1_same_full": CycleRequest(w1=_w1(3, _line(D, C))),
            "both_same_w0_mask10": CycleRequest(w0=_w0(3, _line(B, A), 2), w1=_w1(3, _line(D, C))),
            "w1_other_slot": CycleRequest(w1=_w1(4, _line(D, C))),
            "w0_same_mask00": CycleRequest(w0=_w0(3, _line(B, A), 0)),
            "no_write": CycleRequest(),
        }
        post_value = {
            "w0_same_01": _line(H, A),
            "w1_same_full": _line(D, C),
            "both_same_w0_mask10": _line(B, L),
            "w1_other_slot": old_value,
            "w0_same_mask00": old_value,
            "no_write": old_value,
        }[case]
        request = writes[case]
        overlap = await trace.edge(
            agent, "overlap", CycleRequest(read=_read(3), w0=request.w0, w1=request.w1), old_value,
        )
        trace.reject(agent, "wrong", overlap, post_value if post_value != old_value else _line(K, G))
        await trace.read(agent, "target", 3, post_value)
        await trace.read(agent, "repeat", 3, post_value)
        slot4 = _line(D, C) if case == "w1_other_slot" else _line(J, I)
        await trace.read(agent, "other", 4, slot4)
        await trace.read(agent, "guard", 5, _line(K, G))
        await _finish(agent, trace)
    coverage.sample_read_old(trace.window("overlap"))


@pytest.mark.scenario("S-R-STREAM")
@pytest.mark.asyncio
async def test_s_r_stream_continuous_reads_and_invalid_gap_control(mshr_buffer_env):
    """Preload fixed responses in slots 3/4/5 and make slot 5 the held
    response. Issue valid reads 3,4,3 on consecutive reset-low rising edges
    using CycleRequest. Compare each response in its post-edge settled
    window against {H,L}, {J,I}, {H,L}. Pair with an otherwise identical
    version whose middle valid is low and verify the held response remains
    {H,L}. A delayed or only-first-valid capture must differ in the same
    full-line checks. Reread guard slots 4/5 after the sequence, ensure no
    implicit retry, clear, or interval passthrough, and finish after all
    three samples, the gap control, and guards are reconciled. Parent
    response-consumer timing remains OPEN-OWNER-01.
    """
    coverage = cov.MSHRBufferCoverage()
    histories = []
    async with mshr_buffer_env as agent:
        await _seed_three(agent)
        for valid in (True, False):
            trace = _History("first", "middle", "third", "other", "guard", "reject")
            await trace.read(agent, "first", 3, _line(H, L))
            middle = await trace.edge(
                agent, "middle", CycleRequest(read=_read(4, valid)),
                _line(J, I) if valid else _line(H, L),
            )
            trace.reject(agent, "reject", middle, _line(H, L) if valid else _line(J, I))
            await trace.read(agent, "third", 3, _line(H, L))
            await trace.read(agent, "other", 4, _line(J, I))
            await trace.read(agent, "guard", 5, _line(K, G))
            histories.append(trace)
        await _finish(agent, *histories)
    for trace in histories:
        coverage.sample_read_stream_or_hold(trace.window("middle"))


@pytest.mark.scenario("S-R-HOLD")
@pytest.mark.asyncio
async def test_s_r_hold_off_edge_pulse_invalid_edges_and_recovery(mshr_buffer_env):
    """Preload slots 3/4/5 and capture {H,L} from slot 3. Between rising
    edges pulse read valid while changing ID to 4, then clear it before the
    next edge. Across three valid-low edges apply the specified writes to
    slots 3 and 4 while varying read IDs 4/5/3. Compare every between-edge
    and edge-settled response against held {H,L}; then issue fresh reads of
    3/4/5 and compare to the input-write ledger ({D,C}, {B,A}, sentinel).
    Pair an erroneous off-edge or invalid-edge capture with those distinct
    values. Verify no read-induced storage update, no write-driven response
    replacement, and no unrelated slot change. Bound completion by all
    windows, recovery reads, and cleared checker obligations. Producer
    consumption semantics remain OPEN-OWNER-01.
    """
    coverage = cov.MSHRBufferCoverage()
    trace = _History("prior", "pulse", "full", "masked", "idle", "target", "other", "guard")
    async with mshr_buffer_env as agent:
        await _seed_three(agent)
        held = _line(H, L)
        await trace.read(agent, "prior", 3, held)
        await trace.between(agent, "pulse", CycleRequest(read=_read(4)), held)
        await trace.edge(agent, "full", CycleRequest(
            read=_read(4, False), w1=_w1(3, _line(D, C)),
        ), held)
        await trace.edge(agent, "masked", CycleRequest(
            read=_read(5, False), w0=_w0(4, _line(B, A)),
        ), held)
        await trace.edge(agent, "idle", CycleRequest(read=_read(3, False)), held)
        await _three_reads(agent, trace, _line(D, C), _line(B, A))
        await _finish(agent, trace)
    for origin in ("pulse", "full", "masked", "idle"):
        coverage.sample_read_stream_or_hold(trace.window(origin))


@pytest.mark.scenario("S-R-KNOWN")
@pytest.mark.parametrize("history,expected_bits", [
    pytest.param("none", 0, id="history_none"),
    pytest.param("low", 256, id="history_low"),
    pytest.param("high", 256, id="history_high"),
    pytest.param("both", 512, id="history_both"),
])
@pytest.mark.asyncio
async def test_s_r_known_partial_history_and_first_write_edge(mshr_buffer_env, history, expected_bits):
    """Construct slots 6/7/8/9 from fixed transaction history: unwritten,
    w0/01 low half A, w0/10 high half B, and w1 full {D,C}. Read each on a
    separate stable rising edge and compare exactly 0/256/256/512 known
    bits, never deriving unknown data from reset or the DUT response. On
    fresh slot 10, combine first w0/01 write and read at N, then read at
    N+1 and compare only newly known low half A. Use a known-bit flip and
    an unknown-bit flip of the same fixed sample as paired checker
    controls. Confirm read does not mutate write history and no known-mask
    obligation is credited twice. Finish after all six reads, the first
    write's delayed comparison, controls, and guard reread. Read qualification
    remains OPEN-DOMAIN-01/OWNER-01.
    """
    coverage = cov.MSHRBufferCoverage()
    trace = _History("none", "low", "high", "both", "first", "next", "guard", "wrong")
    async with mshr_buffer_env as agent:
        assert expected_bits == {"none": 0, "low": 256, "high": 256, "both": 512}[history]
        await _write(agent, CycleRequest(w0=_w0(7, _line(0, A), 0b01)))
        await _write(agent, CycleRequest(w0=_w0(8, _line(B, 0), 0b10)))
        await _write(agent, CycleRequest(w1=_w1(9, _line(D, C))))
        await trace.read(agent, "none", 6, 0, 0)
        low = await trace.read(agent, "low", 7, A, HALF_MASK)
        trace.reject(agent, "wrong", low, A ^ 1)
        agent.check_response(low, expected=A | (HALF_MASK << 256))
        high = await trace.read(agent, "high", 8, B << 256, HALF_MASK << 256)
        _wrong_known_bit_control(agent, high)
        agent.check_response(high, expected=(B << 256) | HALF_MASK)
        # Flip adjacent bits across the 256-bit boundary on the same read.
        for result, known_bit, unknown_bit in ((low, 255, 256), (high, 256, 255)):
            data = result.snapshot.response
            _reject_response_copy(agent, result, data ^ (1 << known_bit))
            ignored = _response_copy(result, data ^ (1 << unknown_bit))
            agent.check_response(ignored, expected=result.expected)
        await trace.read(agent, "both", 9, _line(D, C))
        await trace.edge(agent, "first", CycleRequest(
            read=_read(10), w0=_w0(10, _line(0, A), 1),
        ), 0, 0)
        await trace.read(agent, "next", 10, A, HALF_MASK)
        await trace.read(agent, "guard", 9, _line(D, C))
        assert trace.observed[history].compared_bits == expected_bits
        await _finish(agent, trace)
    for origin in ("none", "low", "high", "both", "first"):
        coverage.sample_read_history(trace.window(origin))


@pytest.mark.scenario("S-Z-RESPONSE")
@pytest.mark.parametrize("phase", ["assert", "high_edge", "release", "idle", "recover"])
@pytest.mark.asyncio
async def test_s_z_response_reset_phase_windows_and_recovery(mshr_buffer_env, phase):
    """Preload nonzero fixed slots 3/4/5 and capture slot 3's response.
    Drive reset high between edges while a read of slot 4 remains requested,
    sample the assertion window, high reset edge, release window before any
    rising edge, first idle edge, and a fresh recovery read. Use env
    between-edge and cycle transaction APIs so windows are stable and
    ordered. Compare all reset windows with the independent 512-bit zero
    reset-response value, then compare recovery to slot 5's fixed sentinel.
    Pair with the no-reset read of slot 4, which must differ from zero.
    Read slots 3/4 afterward to check storage preservation. Verify there is
    no release or idle replay, no extra read, and no reset-induced slot
    clear. Finish only after every phase sample and guard read is settled
    and accounted. Parent isolation remains OPEN-RESET-01.
    """
    coverage = cov.MSHRBufferCoverage()
    trace = _History("prior", "assert", "high_edge", "release", "idle", "recover", "guard3", "guard4")
    async with mshr_buffer_env as agent:
        await _seed_three(agent)
        normal = await _read_fixed(agent, 4, _line(J, I))
        assert normal.expected != ZERO
        await trace.read(agent, "prior", 3, _line(H, L))
        high = CycleRequest(read=_read(4), reset=True)
        await trace.between(agent, "assert", high, ZERO)
        await trace.edge(agent, "high_edge", high, ZERO)
        await trace.between(agent, "release", CycleRequest(read=_read(4)), ZERO)
        await trace.edge(agent, "idle", CycleRequest(), ZERO)
        await trace.read(agent, "recover", 5, _line(K, G))
        selected = trace.observed[phase]
        assert selected.snapshot.phase is (
            cov.Phase.BETWEEN_EDGES if phase in {"assert", "release"} else cov.Phase.EDGE_SETTLED
        )
        assert selected.snapshot.response == (_line(K, G) if phase == "recover" else ZERO)
        await trace.read(agent, "guard3", 3, _line(H, L))
        await trace.read(agent, "guard4", 4, _line(J, I))
        await _finish(agent, trace)
    coverage.sample_reset(trace.window("high_edge"))


@pytest.mark.scenario("S-Z-STORAGE")
@pytest.mark.parametrize("history", [
    "no_write",
    "w1_full",
    "w0_01",
    "same_writes_w0_00",
    "different_slots_w0_10",
    "high_id_w0_and_legal_w1",
])
@pytest.mark.asyncio
async def test_s_z_storage_reset_high_write_and_recovery_history(mshr_buffer_env, history):
    """For each specified subhistory, rebuild distinct slots 3/4/5 and a
    nonzero response. Assert reset between edges, keep it high across a
    read edge and the selected write history, then release and pass an idle
    edge before any valid recovery read. During reset compare each settled
    response with all-zero; after recovery compare slots 3/4/5 to the fixed
    pre-reset and driven-write ledger. Pair every write case with no-write,
    including zero-mask collision and the mixed 0x13/3 address case. Check
    no response clear leaks into storage, no masked/losing write commits,
    no high-ID truncation, no release-edge passthrough, and no delayed
    write. Complete only after all reset and recovery windows, paired reads,
    and bounded finish obligations. These are leaf characterizations.
    Production reset isolation and old-slot reuse remain OPEN-RESET-01.
    """
    coverage = cov.MSHRBufferCoverage()
    trace = _History("prior", "assert", "high", "release", "idle", "recover",
                     "repeat", "other", "guard", "wrong", "quiet", "late")
    async with mshr_buffer_env as agent:
        await _seed_three(agent)
        await trace.read(agent, "prior", 3, _line(H, L))
        await trace.between(agent, "assert", CycleRequest(reset=True), ZERO)
        reset_writes = {
            "no_write": CycleRequest(reset=True),
            "w1_full": CycleRequest(reset=True, w1=_w1(3, _line(D, C))),
            "w0_01": CycleRequest(reset=True, w0=_w0(3, _line(B, A), 1)),
            "same_writes_w0_00": CycleRequest(
                reset=True, w0=_w0(3, _line(B, A), 0), w1=_w1(3, _line(D, C)),
            ),
            "different_slots_w0_10": CycleRequest(
                reset=True, w0=_w0(3, _line(B, A), 2), w1=_w1(4, _line(D, C)),
            ),
            "high_id_w0_and_legal_w1": CycleRequest(
                reset=True, w0=_w0(0x13, _line(B, A), 3), w1=_w1(3, _line(D, C)),
            ),
        }
        writes = reset_writes[history]
        await trace.edge(agent, "high", CycleRequest(
            read=_read(5), reset=True, w0=writes.w0, w1=writes.w1,
        ), ZERO)
        await trace.between(agent, "release", CycleRequest(), ZERO)
        await trace.edge(agent, "idle", CycleRequest(), ZERO)
        slot3_expected = {
            "no_write": _line(H, L),
            "w1_full": _line(D, C),
            "w0_01": _line(H, A),
            "same_writes_w0_00": _line(H, L),
            "different_slots_w0_10": _line(B, L),
            "high_id_w0_and_legal_w1": _line(D, C),
        }[history]
        if history == "no_write":
            result = await trace.edge(agent, "recover", CycleRequest(
                read=_read(3), w1=_w1(3, _line(D, C)),
            ), slot3_expected)
            post = _line(D, C)
        else:
            result = await trace.read(agent, "recover", 3, slot3_expected)
            post = slot3_expected
        trace.reject(agent, "wrong", result, _line(D, C) if history == "no_write" else slot3_expected ^ 1)
        await trace.read(agent, "repeat", 3, post)
        slot4_expected = (
            _line(D, C) if history == "different_slots_w0_10" else _line(J, I)
        )
        await trace.read(agent, "other", 4, slot4_expected)
        await trace.read(agent, "guard", 5, _line(K, G))
        await trace.edge(agent, "quiet", CycleRequest(), _line(K, G))
        await trace.read(agent, "late", 3, post)
        if history == "same_writes_w0_00":
            await _write(agent, CycleRequest(w1=_w1(3, _line(D, C))))
            await _read_fixed(agent, 3, _line(D, C))
        await _finish(agent, trace)
    coverage.sample_reset(trace.window("high"))
