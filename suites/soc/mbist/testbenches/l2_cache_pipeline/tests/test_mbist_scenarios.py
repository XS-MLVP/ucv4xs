"""Native tests for the active L2Cache pipeline scenarios.

Each scenario marker refers to the active entry in
docs/spec/verification/l2_cache_pipeline.md. The native API node
test_api_single_request.py::test_sample_single_request_native already compares
the first local read for S-INGRESS-HIT, S-PAYLOAD-SINGLE and S-DISPATCH-EDGE.
The corresponding tests here compare the remaining histories.

Use the registered env fixture and its command, feedback, clock and reset
operations. Start with its known reset ingress and quiet peers unless a
scenario explicitly establishes another history. Drive complete, width-valid
commands and all five feedbacks. Here "A" is the local capture qualification
defined by the verification spec; "t+" means stable on the same positive tick.
Supply fixed expectations to the phase checker before sampling. At each
planned rise compare its local UID and finish with no pending comparisons.
For an interedge action check the clock stays at its scripted level.

"Design" below is the accepted input
inputs/rtl2spec/L2Cache_design_document_zh.md. Its RTL-derived port relations
are inferred. Expected vectors come from scripted inputs and history,
independent of DUT observations and coverage decoding. Keep stimulus within
the specified local port domain. The marked probes have no production
authorization. OPEN-DOMAIN-01 and OPEN-BINDING-01 still govern production
mapping and reachability; OPEN-VERIFY-01 still governs hardware signoff.
"""

from dataclasses import replace

import pytest

from ..transactions import Command, Expectation, Feedback, IDLE, PortsExpected


_SOURCE = 'inputs/rtl2spec/L2Cache_design_document_zh.md (inferred local port relations)'
_ALL_LANES = (0, 1, 2, 3, 4)
_IDLE_PORTS = PortsExpected((IDLE,) * 5, ack=0, data=None)
_QUIET = (Feedback(0, 0),) * 5


def _command(array, signature, *, req=1, broadcast=0, read=1, write=0):
    """Complete stimulus with distinct addresses and visible high/low bits."""
    return Command(
        array=array, all=broadcast, req=req, readen=read, writeen=write,
        be=(1 << 63) | 0x180 | signature,
        addr=0x1800 | 0x300 | signature,
        indata=(1 << 255) | (1 << 148) | (1 << 147) | signature,
        addr_rd=0x1000 | 0x300 | (0x40 + signature),
    )


def _ports(captured, lanes, data, *, ack=0):
    """Project a scripted capture onto the declared visible port widths.

    Each scenario specifies the captured fields, selected lanes and return
    value up front. This projection has no input qualification or lane decode.
    """
    outputs = []
    for lane, array_mask in enumerate((0x1F, 0x3F, 0x3F, 0x7F, 0x7F)):
        selected = lane in lanes
        addr_mask = 0x1FF if lane == 0 else 0x1FFF
        be_mask = (1 << 64) - 1 if lane == 0 else 0xFF
        data_mask = (1 << 256) - 1 if lane == 0 else (1 << 148) - 1
        outputs.append(Command(
            array=captured.array & array_mask if selected else 0,
            all=captured.all if selected else 0,
            req=captured.req,
            writeen=captured.writeen if selected else 0,
            readen=captured.readen if selected else 0,
            be=captured.be & be_mask,
            addr=captured.addr & addr_mask if selected else 0,
            indata=captured.indata & data_mask,
            addr_rd=captured.addr_rd & addr_mask if selected else 0,
        ))
    return PortsExpected(tuple(outputs), ack=ack, data=data)


def _with_ack(data, high=()):
    return tuple(Feedback(int(lane in high), value) for lane, value in enumerate(data))


class _Scenario:
    """Drive a finite script through the existing native phase checker."""

    def __init__(self, agent, checkpoint, source_lines):
        self.agent = agent
        self.checked = frozenset({checkpoint})
        self.source = f'{_SOURCE}, lines {source_lines}'
        self.outputs = _IDLE_PORTS
        self.clock = 0
        self.rises = 0
        self.tick = 0

    def _expect(self, outputs, credit):
        checked = self.checked if credit and self.outputs.data is not None else frozenset()
        return Expectation(outputs, self.source, checked)

    async def settle(self, *, command=None, feedback=None, outputs=None, credit=False):
        if outputs is None:
            outputs = self.outputs
        boundary = await self.agent.settle(
            self._expect(outputs, credit), command=command, feedback=feedback,
        )
        assert (boundary.phase, boundary.tick, boundary.snapshot.clock, boundary.uid) == (
            'interedge', self.tick, self.clock, None,
        )
        self.outputs = outputs

    async def fall(self, *, credit=False):
        boundary = await self.agent.fall(self._expect(self.outputs, credit))
        self.tick += 1
        assert (boundary.phase, boundary.tick, boundary.snapshot.clock, boundary.uid) == (
            'fall', self.tick, 0, None,
        )
        self.clock = 0

    async def reset(self, asserted, outputs):
        boundary = await self.agent.reset(asserted, self._expect(outputs, True))
        phase = 'assert' if asserted else 'release'
        assert (boundary.phase, boundary.tick, boundary.snapshot.clock, boundary.uid) == (
            phase, self.tick, self.clock, None,
        )
        self.outputs = outputs

    async def cycle(self, command, outputs, *, feedback=_QUIET, pre=None, credit=True):
        if self.clock:
            await self.fall()
        await self.settle(command=command, feedback=feedback, outputs=pre)
        boundary = await self.agent.rise(self._expect(outputs, credit))
        self.tick += 1 if self.rises else 2  # Initial native low-to-low barrier.
        self.rises += 1
        assert (boundary.phase, boundary.tick, boundary.snapshot.clock, boundary.uid) == (
            'rise', self.tick, 1, self.rises,
        )
        self.clock = 1
        self.outputs = outputs

    def finish(self, rises):
        assert self.rises == rises
        self.agent.finish()
        print(f'Compared {rises} planned local rises through tick {self.tick}.')


@pytest.mark.scenario("S-CLOCK-PHASE")
async def test_clock_phase_capture(env):
    """After reset, seed a hit, nonzero payload and a known nonzero return.
    Drive different width-valid commands, payload and feedback between edges.
    Design 127–157, 199–213, 277 and fixed signatures predict the old fields
    until the next positive edge, then new dispatch and return from the
    scripted old group. Compare all downstream fields and 256-bit return at
    interedge, fall and the next t−/t+; finish after seed and update rises.
    Production setup/hold and response consumption remain open.
    """
    seed = _command(0x11, 1)
    updated = _command(0x47, 2, read=0, write=1)
    first_feedback = _with_ack((1 << 205, 0x21, 0x31, 0x41, 0x51))
    next_feedback = _with_ack((0x12, 0x22, 0x32, 0x42, 0x52))
    old = _ports(seed, (1,), 1 << 205)
    new = _ports(updated, (4,), 0x22)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-INPUT-KNOWN', '127–157, 199–213, 277')
        await scenario.cycle(seed, old, feedback=first_feedback)
        await scenario.settle(command=updated, feedback=next_feedback, credit=True)
        await scenario.fall(credit=True)
        await scenario.cycle(updated, new, feedback=next_feedback)
        scenario.finish(2)


@pytest.mark.scenario("S-INGRESS-HIT")
async def test_ingress_hit_and_idle_hold(env):
    """Seed a different group with reset low. With all=0, offer a hit with
    req=1, then a different hit with req=0 and a different enable signature.
    Design 127–141, 278 and the fixed sequence predict captured hit control,
    then held control with all five req copies low; changed pins alone have
    no bypass. Compare all 25 control fields at the two target t+ samples
    and at an interedge check. Finish after three rises including the seed.
    This exercises the hit/idle sequence beyond the accepted first read.
    Acceptance and release remain OPEN-HANDSHAKE-01.
    """
    seed = _command(0x23, 22)
    hit = _command(0x35, 23, read=0, write=1)
    idle = _command(0x47, 24, req=0)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-INGRESS', '127–141, 278')
        await scenario.cycle(seed, _ports(seed, (2,), 0))
        await scenario.cycle(hit, _ports(hit, (3,), 0))
        await scenario.settle(command=idle)
        await scenario.cycle(idle, _ports(replace(hit, req=0), (3,), 0))
        scenario.finish(3)


@pytest.mark.scenario("S-INGRESS-MISS")
async def test_ingress_miss_samples_req_only(env):
    """With reset low, seed a single group and sample req low on an idle
    edge. Probe all=0, array=0x59, req=1 and a different enable signature.
    Design 127–141, 278 and the known history predict five high req copies
    after the probe while the other controls still describe the seeded group.
    Compare controls at all three t+ samples and check interedge hold before
    the final rise. Finish after that comparison. Production treatment of
    the miss code remains OPEN-DOMAIN-01.
    """
    seed = _command(0x22, 25)
    idle = _command(0x10, 26, req=0)
    miss = _command(0x59, 27, read=0, write=1)
    held = _ports(replace(seed, req=0), (1,), 0)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-INGRESS', '127–141, 278')
        await scenario.cycle(seed, _ports(seed, (1,), 0))
        await scenario.cycle(idle, held)
        await scenario.settle(command=miss)
        await scenario.cycle(miss, _ports(seed, (1,), 0))
        scenario.finish(3)


@pytest.mark.scenario("S-INGRESS-ALL")
async def test_ingress_all_qualifies_without_req(env):
    """After a known single-group rise with reset low, probe array=0x59,
    all=1, req=0 with enables distinct from the seed. Design 127–141, 278
    and fixed old/new vectors predict broadcast controls and five low req
    copies only after the second rise. Compare all 25 control fields at t+
    and check interedge stability, then finish. Production broadcast
    permission and target acceptance remain OPEN-DOMAIN-01 and
    OPEN-HANDSHAKE-01.
    """
    seed = _command(0x11, 3)
    broadcast = _command(0x59, 4, req=0, broadcast=1, read=0, write=1)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-INGRESS', '127–141, 278')
        await scenario.cycle(seed, _ports(seed, (1,), 0))
        await scenario.settle(command=broadcast)
        await scenario.cycle(broadcast, _ports(broadcast, _ALL_LANES, 0))
        await scenario.settle()
        scenario.finish(2)


@pytest.mark.scenario("S-PAYLOAD-SINGLE")
async def test_payload_single_enables_capture_both_sides(env):
    """With reset low and known lane-0 payload, drive adjacent lane-0 hits
    with req=1 and all=0, read-only then write-only. Change visible bits of
    BE, data and both distinct addresses on each rise. Design 143–157, 279
    and fixed four-field inputs predict the whole new payload each time:
    write-side fields change on the read and read address on the write.
    Compare five lanes' payload and address gates at both t+ samples and
    interedge hold; finish after those two rises and the setup rise. This
    adds cross-side and write comparisons beyond the accepted first read.
    Physical units and consumption remain OPEN-DOMAIN-01/OPEN-RESPONSE-01.
    """
    seed = _command(0x08, 28)
    read = _command(0x09, 29)
    write = _command(0x0A, 30, read=0, write=1)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-PAYLOAD', '143–157, 279')
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        await scenario.cycle(read, _ports(read, (0,), 0))
        await scenario.settle(command=write)
        await scenario.cycle(write, _ports(write, (0,), 0))
        await scenario.settle()
        scenario.finish(3)


@pytest.mark.scenario("S-PAYLOAD-DOUBLE")
async def test_payload_double_enable_and_next_capture(env):
    """With reset low, start with a single-enable capture on a hit. On two
    adjacent qualified rises drive both enables then one, changing every
    visible payload field. Design 143–157, 279, 292 and the fixed vectors
    predict two distinct whole payload captures, so XOR qualification and
    a frozen second capture both differ. Check five lanes' payload and
    gating at each t+ and finish after the three rises. Double-enable
    stimulus is a port probe; production permission is OPEN-DOMAIN-01.
    """
    seed = _command(0x0B, 31)
    both = _command(0x0C, 32, write=1)
    single = _command(0x0D, 33, read=0, write=1)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-PAYLOAD', '143–157, 279, 292')
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        await scenario.cycle(both, _ports(both, (0,), 0))
        await scenario.cycle(single, _ports(single, (0,), 0))
        scenario.finish(3)


@pytest.mark.scenario("S-PAYLOAD-HOLD")
async def test_payload_holds_when_either_capture_condition_fails(env):
    """Seed nonzero lane-0 payload with reset low. Keep the lane selected
    but change array and payload with A=1 and both enables low, then probe
    A=0 with array=0x59, req=1, all=0, both enables high and new payload.
    Design 143–157, 279, 560 and the seed predict control update then hold,
    while BE, both visible addresses and write data hold on both rises.
    Compare all control and payload fields at the two t+ samples and finish
    after three rises including the seed. The miss/double-enable probe has
    no production permission under OPEN-DOMAIN-01.
    """
    seed = _command(0x0E, 34)
    idle = _command(0x0F, 35, read=0)
    miss = _command(0x59, 36, write=1)
    held = _ports(replace(seed, array=idle.array, readen=0), (0,), 0)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-PAYLOAD', '143–157, 279, 560')
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        await scenario.cycle(idle, held)
        await scenario.cycle(miss, held)
        scenario.finish(3)


@pytest.mark.scenario("S-NOACK-OVERWRITE")
async def test_noack_first_and_consecutive_overwrite(env):
    """With reset low, seed lane 0 and then drive qualified hits on lanes 1
    and 2 on consecutive rises. Keep req=1 and all five acks low throughout;
    vary the controls and visible payload in each step. Design 143–157, 285,
    298, 558–562 and fixed signatures predict new control and payload on
    each t+, with ack low even between edges. Compare all fields on both
    overwrites before crediting their local order; finish after three rises.
    Overwrite under zero ack is a port probe. Per-operation progress and
    release remain OPEN-HANDSHAKE-01.
    """
    seed = _command(0x10, 37)
    first = _command(0x11, 38, read=0, write=1)
    second = _command(0x23, 39)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-NOACK', '143–157, 285, 298, 558–562')
        await scenario.cycle(seed, _ports(seed, (0,), 0), credit=False)
        await scenario.cycle(first, _ports(first, (1,), 0))
        await scenario.cycle(second, _ports(second, (2,), 0))
        await scenario.settle()
        scenario.finish(3)


@pytest.mark.scenario("S-NOACK-BREAK")
async def test_noack_ineligible_edge_breaks_overwrite_sequence(env):
    """Build a hit and the first qualified overwrite with reset low, req=1
    and five low acks. Insert an all=0, array=0x59 rise with new controls
    and payload, then drive another hit with new signatures. Design 298, 560
    and the fixed sequence predict overwrite, hold, then a fresh first
    overwrite. Compare D.ctrl/pay at the three t+ samples after the seed
    with ack checked throughout. Finish after the fourth rise. The miss
    is a port probe and local counting implies no system timeout, acceptance
    or cancellation under OPEN-HANDSHAKE-01/OPEN-RESET-01.
    """
    seed = _command(0x10, 40)
    first = _command(0x22, 41, read=0, write=1)
    miss = _command(0x59, 42)
    restart = _command(0x34, 43)
    first_ports = _ports(first, (1,), 0)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-NOACK', '298, 560')
        await scenario.cycle(seed, _ports(seed, (0,), 0), credit=False)
        await scenario.cycle(first, first_ports)
        await scenario.cycle(miss, first_ports)
        await scenario.cycle(restart, _ports(restart, (2,), 0))
        scenario.finish(4)


@pytest.mark.scenario("S-DISPATCH-EDGE")
async def test_dispatch_group_boundaries_and_unselected_fields(env):
    """With reset low, drive req=1, all=0 and one enable at each boundary:
    00/10, 11/22, 23/34, 35/46, 47/58 hex, plus a discriminating 11/51 pair.
    Use distinct nonzero addresses (also at 00) and high/low payload bits.
    Design 159–181, 280, 572 and the fixed endpoint-to-lane table predict
    full-width selection before slicing. Unselected addresses, enables and
    array are zero while req, BE and data remain visible. Per vector compare
    inputs at t− and all 45 outputs at t+ and an interedge point. Finish
    after the 12 vectors. This extends the accepted 0x10 read to the full
    endpoint and field checks; physical routing remains OPEN-DOMAIN-01.
    """
    endpoints = (
        (0x00, 0), (0x10, 0), (0x11, 1), (0x22, 1), (0x23, 2),
        (0x34, 2), (0x35, 3), (0x46, 3), (0x47, 4), (0x58, 4),
    )
    seed = _command(0x01, 1)
    alias = _command(0x11, 20)
    vectors = [
        (_command(code, index), lane)
        for index, (code, lane) in enumerate(endpoints, 2)
    ] + [(alias, 1), (replace(alias, array=0x51), 4)]
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-DISPATCH', '159–181, 280, 572')
        # Establish known return before comparing all endpoint coverage pairs.
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        for command, lane in vectors:
            await scenario.cycle(command, _ports(command, (lane,), 0))
            await scenario.settle()
        scenario.finish(1 + len(vectors))


@pytest.mark.scenario("S-DISPATCH-59")
async def test_dispatch_59_single_hold_then_broadcast(env):
    """With reset low, use all=0, req=1 and write-only 0x10 to seed lane 0.
    Probe 0x59 with req=0, first with all=0 and changed inputs, then with
    all=1, read-only and a new high/low payload signature. Design 159–181,
    280, 573 and the seeded/broadcast vectors predict held selection and
    payload with req low, then all-lane capture with width-specific slices.
    Compare 45 downstream fields at t+ and interedge after each of three
    rises, then finish. Production miss/broadcast permission and acceptance
    remain OPEN-DOMAIN-01/OPEN-HANDSHAKE-01.
    """
    seed = _command(0x10, 5, read=0, write=1)
    miss = _command(0x59, 6, req=0)
    broadcast = _command(0x59, 7, req=0, broadcast=1)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-DISPATCH', '159–181, 280, 573')
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        await scenario.settle()
        await scenario.cycle(miss, _ports(replace(seed, req=0), (0,), 0))
        await scenario.settle()
        await scenario.cycle(broadcast, _ports(broadcast, _ALL_LANES, 0))
        await scenario.settle()
        scenario.finish(3)


@pytest.mark.scenario("S-DISPATCH-7F")
async def test_dispatch_7f_single_hold_then_broadcast(env):
    """With reset low, freshly seed lane 4 with all=0, req=1, array=0x47,
    read-only and a unique payload. Probe 0x7f first with all=0 and req=0
    and then with all=1, req=1, write-only and a fresh signature. Design
    159–181, 280, 573 and the scripted vectors predict lane-4 hold with req
    low, then sliced broadcast with req high. Compare all 45 downstream
    fields at each t+ and interedge point; finish after three rises.
    Production permission and acceptance remain OPEN-DOMAIN-01 and
    OPEN-HANDSHAKE-01.
    """
    seed = _command(0x47, 8)
    miss = _command(0x7F, 9, req=0, read=0, write=1)
    broadcast = _command(0x7F, 10, broadcast=1, read=0, write=1)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-DISPATCH', '159–181, 280, 573')
        await scenario.cycle(seed, _ports(seed, (4,), 0))
        await scenario.settle()
        await scenario.cycle(miss, _ports(replace(seed, req=0), (4,), 0))
        await scenario.settle()
        await scenario.cycle(broadcast, _ports(broadcast, _ALL_LANES, 0))
        await scenario.settle()
        scenario.finish(3)


@pytest.mark.scenario("S-DISPATCH-ALL")
async def test_dispatch_all_preserves_per_lane_precision(env):
    """With reset low and a single-select seed, use a hit and all=1 with
    one enable high. Compare req=0/1, a pair changing both address bit 9,
    BE bit 8 and data bit 148, and a pair using 0x11/0x51 with equal low
    six array bits. Design 159–181, 293, 574 and fixed slices distinguish
    five-lane broadcast, narrow versus wide fields and independent req.
    Use six broadcast rises (two per pair) after the seed. Compare all 45
    fields at every t+ and interedge point, then finish. The probe checks
    visible precision; mask meaning, high-bit reconstruction and target
    acceptance are OPEN-DOMAIN-01/OPEN-HANDSHAKE-01.
    """
    seed = _command(0x10, 11)
    base = _command(0x11, 12, broadcast=1)
    high = replace(
        base, addr=base.addr ^ (1 << 9), addr_rd=base.addr_rd ^ (1 << 9),
        be=base.be ^ (1 << 8), indata=base.indata ^ (1 << 148),
    )
    low = replace(
        base, addr=base.addr ^ (1 << 8), addr_rd=base.addr_rd ^ (1 << 8),
        be=base.be ^ (1 << 7), indata=base.indata ^ (1 << 147),
    )
    vectors = (
        replace(base, req=0), base,
        base, high,
        base, replace(base, array=0x51),
        base, low,
    )
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-DISPATCH', '159–181, 293, 574')
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        # Supplement the upper-bit cuts with the last visible bit in each field.
        for command in vectors:
            await scenario.cycle(command, _ports(command, _ALL_LANES, 0))
            await scenario.settle()
        scenario.finish(1 + len(vectors))


@pytest.mark.scenario("S-ACK-OR")
async def test_ack_or_uses_all_lanes_and_sampled_req(env):
    """With reset low sample req=0, then req=1, using width-valid commands.
    For each history, drive all-low, five different one-hot vectors, a
    multi-hot vector, all-high and all-low again without toggling clock.
    Design 183–197, 281, 294 and the scripted sets predict U.ack high
    only for sampled req=1 with a nonempty set. Compare five req copies
    and U.ack at each of the nine interedge points per req value; finish
    after two req samples and both sweeps. Feedback here checks levels;
    permitted responders and accepting events remain OPEN-HANDSHAKE-01.
    """
    patterns = ((), (0,), (1,), (2,), (3,), (4,), (1, 3), _ALL_LANES, ())
    idle_req = _command(0x10, 13, req=0, broadcast=1)
    active_req = _command(0x10, 14)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-ACK', '183–197, 281, 294')
        for req, command, lanes in ((0, idle_req, _ALL_LANES), (1, active_req, (0,))):
            await scenario.cycle(command, _ports(command, lanes, 0))
            for high in patterns:
                peers = _with_ack((0, 0, 0, 0, 0), high)
                expected = _ports(command, lanes, 0, ack=int(bool(req and high)))
                await scenario.settle(feedback=peers, outputs=expected, credit=True)
        scenario.finish(2)


@pytest.mark.scenario("S-ACK-HISTORY")
async def test_ack_history_with_unselected_and_broadcast_peer(env):
    """Seed lane 0 and sampled req=1 with reset low. Raise only lane-4 ack.
    Change current req/all and A between edges, then sample req=1 in a
    broadcast with both enables low. Sample an A=0 miss with req=1 and then
    req=0 while the same peer stays high. Design 183–197, 281, 586–588 and
    the fixed req history predict the initial rise, high through unsampled
    changes and the probe phases, then low on req capture. Compare controls,
    acks and U.ack at interedge and t+; finish after four rises including
    the seed. Nonselected and broadcast responses are port probes.
    OPEN-HANDSHAKE-01 must define acknowledgement identity and release.
    """
    seed = _command(0x10, 15)
    broadcast = _command(0x11, 16, broadcast=1, read=0)
    miss = _command(0x59, 17, read=0, write=1)
    idle = _command(0x11, 18, req=0)
    peers = _with_ack((0, 0, 0, 0, 0), (4,))
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-ACK', '183–197, 281, 586–588')
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        await scenario.settle(feedback=peers, outputs=_ports(seed, (0,), 0, ack=1), credit=True)
        await scenario.settle(command=idle, credit=True)
        await scenario.settle(command=replace(broadcast, req=0), credit=True)
        held_payload = replace(
            seed, array=broadcast.array, all=1, writeen=0, readen=0,
        )
        await scenario.cycle(broadcast, _ports(held_payload, _ALL_LANES, 0, ack=1), feedback=peers)
        await scenario.cycle(miss, _ports(held_payload, _ALL_LANES, 0, ack=1), feedback=peers)
        await scenario.cycle(idle, _ports(replace(held_payload, req=0), _ALL_LANES, 0), feedback=peers)
        scenario.finish(4)


@pytest.mark.scenario("S-RETURN-OLD")
async def test_return_uses_old_lane_and_zero_extends_narrow_data(env, reference_model):
    """From known lane 0 after fixture reset, drive qualified single hits
    in order 1, 0, 2, 3, 4, 0. Before each rise set five distinct nonzero
    feedbacks with lane 0 above bit 147 and narrow lanes' bit 147 high.
    Design 199–213, 282, 295 and the scripted old-lane order 0,1,0,2,3,4
    predict old-lane data and zero narrow upper bits while dispatch takes
    the new lane. Compare t− inputs and stable t+ dispatch/256-bit return;
    then change feedback interedge and compare hold. Leave initial return
    unspecified before the first rise. Finish after six rises. Validity,
    response identity and consumption remain OPEN-RESPONSE-01.
    """
    seed = _command(0x10, 50)
    # Declare target and old return source independently for each edge.
    vectors = (
        (0x11, 1, 0), (0x10, 0, 1), (0x23, 2, 0),
        (0x35, 3, 2), (0x47, 4, 3), (0x10, 0, 4),
    )
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-RETURN', '199–213, 282, 295')
        await scenario.cycle(seed, _ports(seed, (0,), 0))
        for index, (array, target, previous) in enumerate(vectors, 1):
            command = _command(array, index)
            data = ((1 << 255) | index,) + tuple(
                (1 << 147) | (lane << 8) | index for lane in range(1, 5)
            )
            peers = _with_ack(data)
            expected = reference_model(previous_lane=previous, feedback=peers)
            await scenario.cycle(command, _ports(command, (target,), expected), feedback=peers)
            await scenario.settle(feedback=_with_ack(tuple(value ^ 0x80 for value in data)), credit=True)
        scenario.finish(1 + len(vectors))


@pytest.mark.scenario("S-RETURN-ALL")
async def test_return_broadcast_history_selects_one_old_lane(env, reference_model):
    """With reset low, sample a broadcast using group 2. Next use a
    different group's qualified command with readen=0, all acks low and
    mutually distinct single-bit peer signatures. Design 199–213, 282, 295
    and the scripted lane-2 input predict an updated, zero-extended lane-2
    return, distinct from the current group, all-peer OR and prior return.
    Check t− feedback and ack and compare t+ full return and new dispatch.
    Finish after two rises. This broadcast probe leaves data validity and
    consumption open under OPEN-RESPONSE-01.
    """
    broadcast = _command(0x23, 51, broadcast=1)
    next_command = _command(0x47, 52, read=0, write=1)
    peers = _with_ack((1 << 240, 1 << 7, 1 << 147, 1 << 15, 1 << 127))
    expected = reference_model(previous_lane=2, feedback=peers)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-RETURN', '199–213, 282, 295')
        await scenario.cycle(broadcast, _ports(broadcast, _ALL_LANES, 0))
        await scenario.cycle(next_command, _ports(next_command, (4,), expected), feedback=peers)
        scenario.finish(2)


@pytest.mark.scenario("S-RETURN-HOLD")
async def test_return_holds_on_ineligible_edge_with_ack_high(env):
    """With reset low, establish sampled req=1 and a known nonzero return
    on a qualified rise. Set one peer ack high and change feedback; offer
    a hit with req=0 and all=0. Design 199–213, 282 and the scripted
    signatures predict t− U.ack=1 and an unchanged 256-bit return at t+
    even as U.ack drops when req is sampled low. Compare both boundaries,
    change feedback once more and check interedge hold; finish after two
    rises including the seed. OPEN-RESPONSE-01 owns result validity.
    """
    seed = _command(0x47, 53)
    idle = _command(0x10, 54, req=0)
    seed_data = (1 << 221) | 0x91
    seed_feedback = _with_ack((seed_data, 0x21, 0x31, 0x41, 0x51))
    changed = _with_ack((0x102, 0x104, 0x108, 0x110, 0x120), (4,))
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-RETURN', '199–213, 282')
        await scenario.cycle(seed, _ports(seed, (4,), seed_data), feedback=seed_feedback)
        await scenario.settle(feedback=changed, outputs=_ports(seed, (4,), seed_data, ack=1))
        await scenario.cycle(idle, _ports(replace(seed, req=0), (4,), seed_data), feedback=changed)
        await scenario.settle(feedback=_with_ack((0x202, 0x204, 0x208, 0x210, 0x220), (4,)), credit=True)
        scenario.finish(2)


@pytest.mark.scenario("S-EMPTY-HOLD")
async def test_empty_old_selection_holds_when_capture_disabled(env):
    """With reset low and low acks, seed a hit, then capture array=0x59
    with all=1 as a port probe and sample the old hit's nonzero feedback.
    All peer data are nonzero and distinct. Drive req=0 and all=0 for
    the third rise. Design 199–213, 283, 296 and the given signatures
    predict the same nonzero return at broadcast capture and the later
    ineligible rise despite empty old selection. Compare the 256-bit value
    and all five broadcast-control bits at both t+ points, then finish.
    This establishes local hold only; validity remains OPEN-RESPONSE-01.
    """
    seed = _command(0x11, 19)
    empty = _command(0x59, 20, req=0, broadcast=1)
    idle = _command(0x10, 21, req=0)
    peers = _with_ack((0x101, 0x102, 0x104, 0x108, 0x110))
    broadcast = _ports(empty, _ALL_LANES, 0x102)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-EMPTY', '199–213, 283, 296')
        await scenario.cycle(seed, _ports(seed, (1,), 0x101), feedback=peers)
        await scenario.cycle(empty, broadcast, feedback=peers)
        await scenario.cycle(idle, broadcast, feedback=peers)
        scenario.finish(3)


@pytest.mark.scenario("S-EMPTY-ZERO")
async def test_empty_old_selection_captures_zero_when_qualified(env):
    """Rebuild the hit and out-of-range broadcast history under reset low
    and low acks. Establish a nonzero return at broadcast capture, keep
    all peer feedback data nonzero, then offer a qualified single hit
    on the third rise. Design 199–213, 283, 296 and the fixed hit/empty
    order predict full zero on that rise despite valid local dispatch.
    Compare seeded nonzero return, then t+ zero and new dispatch; finish
    after three rises. The out-of-range broadcast is a probe and zero
    does not resolve protocol errors or validity in OPEN-RESPONSE-01.
    """
    seed = _command(0x11, 19)
    empty = _command(0x59, 20, req=0, broadcast=1)
    hit = _command(0x10, 21)
    peers = _with_ack((0x101, 0x102, 0x104, 0x108, 0x110))
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-EMPTY', '199–213, 283, 296')
        await scenario.cycle(seed, _ports(seed, (1,), 0x101), feedback=peers)
        await scenario.cycle(empty, _ports(empty, _ALL_LANES, 0x102), feedback=peers)
        await scenario.cycle(hit, _ports(hit, (0,), 0), feedback=peers)
        scenario.finish(3)


@pytest.mark.scenario("S-RESET-ASSERT")
async def test_reset_assertion_clears_ingress_without_clock_edge(env):
    """Seed nonzero controls, payload and return, then raise a peer ack
    while sampled req=1. With upstream and feedback stable, assert reset
    between edges. Design 215–229, 284 and the seeded vector predict all
    45 downstream fields and U.ack zero, with the nonzero return unchanged.
    Compare both stable interedge boundaries, checking no clock transition
    across reset; finish after the seed rise and assertion. System reset
    and in-flight disposition remain OPEN-RESET-01.
    """
    seed = _command(0x46, 44)
    seed_data = (1 << 203) | 0x76
    feedback_data = (seed_data, 0x21, 0x31, 0x41, 0x51)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-RESET', '215–229, 284')
        await scenario.cycle(seed, _ports(seed, (3,), seed_data), feedback=_with_ack(feedback_data))
        await scenario.settle(
            feedback=_with_ack(feedback_data, (3,)), outputs=_ports(seed, (3,), seed_data, ack=1),
        )
        await scenario.reset(1, replace(_IDLE_PORTS, data=seed_data))
        scenario.finish(1)


@pytest.mark.scenario("S-RESET-HIGH")
async def test_reset_high_preserves_or_samples_return_by_qualification(env):
    """After seeding a nonzero return, assert reset between edges and
    hold it high with ingress cleared. Probe two rises: an A=0 command,
    then a qualified hit outside lane 0. Give lane 0 a signature different
    from the old return and the new lane's peer. Design 215–229, 284 and
    reset-to-lane-0 history predict zero downstream and U.ack throughout,
    with return held then updated from lane 0. Compare all outputs across
    both t−/t+ pairs and finish. Simultaneous clock/reset, permitted reset
    traffic and old-response isolation remain OPEN-RESET-01.
    """
    seed = _command(0x47, 45)
    idle = _command(0x10, 46, req=0)
    hit = _command(0x23, 47, read=0, write=1)
    seed_data = (1 << 209) | 0x77
    next_data = (1 << 210) | 0x87
    seed_feedback = _with_ack((seed_data, 0x22, 0x32, 0x42, 0x52))
    next_feedback = _with_ack((next_data, 0x23, 0x33, 0x43, 0x53), (2,))
    cleared = replace(_IDLE_PORTS, data=seed_data)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-RESET', '215–229, 284')
        await scenario.cycle(seed, _ports(seed, (4,), seed_data), feedback=seed_feedback)
        await scenario.reset(1, cleared)
        await scenario.cycle(idle, cleared, feedback=next_feedback)
        await scenario.cycle(hit, replace(cleared, data=next_data), feedback=next_feedback)
        scenario.finish(3)


@pytest.mark.scenario("S-RESET-RELEASE")
@pytest.mark.parametrize("high", [(), (4,)], ids=["quiet", "residual-high"])
async def test_reset_release_waits_for_first_recovery_edge(env, high):
    """Seed known return, assert reset between edges, then stage a lane-1
    hit with nonzero payload and distinct lane-0/lane-1 feedback signatures.
    Release reset between edges. Compare one peer ack held high against a
    repeat with all acks low, rebuilding the prehistory for each case.
    Design 215–229, 284 and fixed vectors predict no interedge update, then
    lane-1 capture and lane-0 return on the first rise; ack follows the
    chosen feedback once req is sampled. Compare D.ctrl/pay, U.ack and
    U.data at both release boundaries and each first t−/t+; close after
    one seed and the first recovery rise in each fresh history. This checks the local stale-ack
    probe. Isolation, cancellation and first actual consumption remain
    OPEN-RESET-01/OPEN-RESPONSE-01.
    """
    seed = _command(0x34, 48)
    recovery = _command(0x11, 49, read=0, write=1)
    seed_data = (1 << 213) | 0x78
    recovery_data = (1 << 214) | 0x88
    seed_feedback = _with_ack((seed_data, 0x24, 0x34, 0x44, 0x54))
    recovery_feedback = _with_ack((recovery_data, 0x25, 0x35, 0x45, 0x55), high)
    cleared = replace(_IDLE_PORTS, data=seed_data)
    async with env() as agent:
        scenario = _Scenario(agent, 'CK-RESET', '215–229, 284')
        await scenario.cycle(seed, _ports(seed, (2,), seed_data), feedback=seed_feedback)
        await scenario.reset(1, cleared)
        await scenario.fall()
        await scenario.settle(command=recovery, feedback=recovery_feedback)
        await scenario.reset(0, cleared)
        await scenario.cycle(
            recovery, _ports(recovery, (1,), recovery_data, ack=int(bool(high))),
            feedback=recovery_feedback,
        )
        scenario.finish(2)
