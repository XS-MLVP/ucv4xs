"""Source-pinned, reset-low, immediate leaf Puts with independent Get readback."""

from dataclasses import replace

import pytest

from .test_scenario_templates import ADDRESSES, FULL, SOURCES, WINDOWS, Scenario, _snapshot
from ..transactions import Event, Frame, Offer, Request, Slot


class FixedHistory:
    """Compare the planned facts, not predictions returned by State or the DUT."""

    def __init__(self, bench):
        self.bench = bench
        self.progress = None

    async def start(self):
        setup = Scenario(self.bench)
        await setup.reset()
        self.progress = setup.ledger

    async def edge(self, slot, before, *, after=None, put=None, get=False, event=None,
                   irq=(0, 0), irq_after=None, known=0x3f, known_after=None, readbacks=None, control=None):
        prior = self.progress
        valid = int(get or put is not None)
        seq = len(prior.offered) + 1 if valid else None
        source = (0x1B if put is not None else 0x05) if valid else 0
        if put is None:
            a = (4, 3, source, ADDRESSES[slot], 0xff, 0)
            request = Request(slot, source) if get else None
        else:
            mask, value = put
            a = (0 if mask == 0xff else 1, 3, source, ADDRESSES[slot], mask, value)
            request = Request(slot, source, value, put_mask=mask)
        frame = Frame(request, ready=bool(valid), event=Event(*event) if event else None, select=slot)
        edge = prior.edge + 1
        report_pins = tuple((1, event[1]) if event and event[0] == name else (0, 0) for name in SOURCES)
        known_after = known if known_after is None else known_after
        delivery = (prior.epoch, edge, seq) if valid else None
        post_irq = irq if irq_after is None else irq_after
        reads = () if readbacks is None else tuple(readbacks)
        trace = await self.bench.cycle(frame, readbacks=reads, control=control)
        for snapshot, phase, data, irqs, lanes, fire in (
            (trace.target, "E-", before, irq, known, bool(valid)),
            (trace.after, "E+", before if after is None else after, post_irq, known_after, False),
        ):
            context = f"fixed-source {slot.name} {phase} epoch={prior.epoch} edge={edge} seq={seq}"
            assert (snapshot.phase.value, snapshot.epoch, snapshot.edge, snapshot.request, snapshot.reset) == (
                phase, prior.epoch, edge, seq, 0), context
            assert snapshot.a.payload == a, f"{context}: physical A payload"
            assert (snapshot.a.valid, snapshot.a.ready, snapshot.d.valid, snapshot.d.ready) == (valid,) * 4, context
            assert (snapshot.d.opcode, snapshot.d.size, snapshot.d.source) == (int(put is None), 3, source), context
            compare = FULL if slot != Slot.VALUE else 0xffff_0000_0000_0000 | sum(
                0xff << (8 * lane) for lane in range(6) if lanes & (1 << lane))
            assert snapshot.d.data & compare == data, f"{context}: {snapshot.d.data:#018x} != {data:#018x} [{compare:#018x}]"
            assert (snapshot.irq_global, snapshot.irq_local) == irqs, context
            assert tuple((r.valid, r.bits) for r in snapshot.reports) == report_pins, context
            assert snapshot.accept is fire, f"{context}: actual A accept"
            assert snapshot.consume is fire, f"{context}: actual D consume"
            assert snapshot.uid == (delivery if fire else None), context
        assert (trace.value_known, trace.value_known_after) == (known, known_after)
        assert trace.target.tick < trace.after.tick
        expected = replace(prior, edge=edge, half_tick=prior.half_tick + 2)
        if valid:
            expected = replace(expected, offered=prior.offered + (Offer(prior.epoch, seq, a),),
                               accepted=prior.accepted + (delivery,), consumed=prior.consumed + (delivery,))
        last_tick = trace.after.tick
        for snap, selected in zip(trace.readbacks, reads, strict=True):
            assert selected != Slot.VALUE or known_after == 0x3f
            uid = len(expected.offered) + 1
            index = expected.edge + 1
            _snapshot(snap, "readback", prior.epoch, index, uid, selected, readbacks[selected],
                      ready=True, fire=True, irq=post_irq)
            assert snap.tick > last_tick
            last_tick = snap.tick
            expected = Scenario._delivery(replace(expected, edge=index, half_tick=expected.half_tick + 2),
                                          uid, selected, 0, True)
        assert self.bench.progress() == expected and not expected.outstanding
        self.progress = expected
        return trace

    async def write(self, slot, mask, value, before, after, *, irq=(0, 0), irq_after=None,
                    known=0x3f, known_after=None):
        await self.edge(slot, before, after=after, put=(mask, value), irq=irq, irq_after=irq_after,
                        known=known, known_after=known_after)
        await self.edge(slot, after, get=True, irq=irq if irq_after is None else irq_after,
                        known=known if known_after is None else known_after)

    async def finish(self, *, cause, known=0x3f, irq=(0, 0)):
        old = self.progress
        for _ in range(2):
            await self.edge(Slot.CAUSE, cause, known=known, irq=irq)
        assert self.progress == replace(old, edge=old.edge + 2, half_tick=old.half_tick + 4)
        assert self.progress.accepted == self.progress.consumed
        assert tuple((offer.epoch, offer.request) for offer in self.progress.offered) == tuple(
            (epoch, uid) for epoch, _, uid in self.progress.accepted)
        terminal = replace(self.progress, finished=True)
        assert self.bench.finish() == self.bench.progress() == terminal
        print(f"fixed-source: {len(terminal.accepted)} paired deliveries, terminal edge {terminal.edge}")


@pytest.mark.scenario("S-LINK-FLOW", "S-WRITE-SLOTS", "S-CAUSE-SW", "S-CAUSE-MASK", "S-VALUE-BYTES")
async def test_cause_and_value_bytes(bus_error_env):
    async def scenario(bench):
        h = FixedHistory(bench)
        await h.start()
        # A sparse first write establishes only bytes 0, 2, 4. Full replacement
        # and a second sparse patch distinguish overwritten from untouched bytes.
        await h.write(Slot.VALUE, 0x15, 0x12_34_56_78_9a_bc, 0, 0x00_34_00_78_00_bc,
                      known=0, known_after=0x15)
        await h.write(Slot.VALUE, 0xff, 0xffff_ffff_ffff, 0x00_34_00_78_00_bc, 0xffff_ffff_ffff,
                      known=0x15, known_after=0x3f)
        await h.write(Slot.VALUE, 0xff, 0x11_22_33_44_55_66, 0xffff_ffff_ffff, 0x11_22_33_44_55_66)
        await h.write(Slot.VALUE, 0x15, 0xf1_e2_d3_c4_b5_a6, 0x11_22_33_44_55_66, 0x11_e2_33_c4_55_a6)
        await h.write(Slot.CAUSE, 0xff, 2, 0, 2)
        # Legal PutPartial with byte zero omitted vs. included, same payload.
        await h.write(Slot.CAUSE, 0x02, 1, 2, 2)
        await h.write(Slot.CAUSE, 0x01, 1, 2, 1)
        await h.edge(Slot.VALUE, 0x11_e2_33_c4_55_a6, get=True)
        await h.finish(cause=1)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-LINK-FLOW", "S-WRITE-SLOTS", "S-CAP-SINGLE", "S-ACC-RAW")
async def test_enable_blocks_then_restores_isolated_report(bus_error_env):
    async def scenario(bench):
        h = FixedHistory(bench)
        await h.start()
        await h.write(Slot.VALUE, 0xff, 0x10_20_30_40_50_60, 0, 0x10_20_30_40_50_60,
                      known=0, known_after=0x3f)
        await h.write(Slot.ENABLE, 0xff, 0xd, 0xf, 0xd)
        payload = 0xab_cd_ef_98_76_54
        await h.edge(Slot.VALUE, 0x10_20_30_40_50_60, event=("dcache", payload))
        await h.edge(Slot.CAUSE, 0, get=True)
        await h.edge(Slot.VALUE, 0x10_20_30_40_50_60, get=True)
        await h.edge(Slot.ACCRUED, 2, get=True)  # disabled capture must not suppress raw accrual
        await h.write(Slot.ENABLE, 0xff, 0xf, 0xd, 0xf)
        await h.edge(Slot.VALUE, 0x10_20_30_40_50_60, after=payload, event=("dcache", payload))
        await h.edge(Slot.CAUSE, 1, get=True)
        await h.edge(Slot.VALUE, payload, get=True)
        await h.edge(Slot.ACCRUED, 2, get=True)
        await h.finish(cause=1)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-LINK-FLOW", "S-WRITE-SLOTS", "S-ACC-WRITE", "S-IRQ-LEVEL")
async def test_accrued_rw_and_asymmetric_leaf_irqs(bus_error_env):
    async def scenario(bench):
        h = FixedHistory(bench)
        await h.start()
        # Both nonzero masks, no overlap with accrued: neither IRQ asserts.
        await h.write(Slot.GLOBAL_MASK, 0xff, 1, 0, 1, known=0)
        await h.write(Slot.LOCAL_MASK, 0xff, 2, 0, 2, known=0)
        await h.edge(Slot.ACCRUED, 0, after=4, event=("uncache", 0x88_77_66_55_44_33),
                     known=0, known_after=0x3f)
        await h.edge(Slot.ACCRUED, 4, get=True)
        # Ordinary replacement sets previously clear bits and clears unselected old
        # bits in the register value. W1C would keep 4 and could not set 1 or 2.
        await h.write(Slot.ACCRUED, 0xff, 1, 4, 1, irq_after=(1, 0))
        await h.write(Slot.ACCRUED, 0xff, 2, 1, 2, irq=(1, 0), irq_after=(0, 1))
        await h.write(Slot.ACCRUED, 0xff, 3, 2, 3, irq=(0, 1), irq_after=(1, 1))
        await h.write(Slot.LOCAL_MASK, 0xff, 0, 2, 0, irq=(1, 1), irq_after=(1, 0))
        await h.write(Slot.GLOBAL_MASK, 0xff, 0, 1, 0, irq=(1, 0), irq_after=(0, 0))
        await h.edge(Slot.ACCRUED, 3, get=True)  # masking neither acknowledges nor clears
        await h.write(Slot.ACCRUED, 0xff, 0, 3, 0)
        await h.edge(Slot.CAUSE, 2, get=True)
        await h.edge(Slot.VALUE, 0x88_77_66_55_44_33, get=True)
        await h.finish(cause=2)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-LINK-FLOW")
@pytest.mark.selftest
async def test_put_admission_rejects_before_drive(bus_error_env, monkeypatch):
    original = bus_error_env._driver.drive  # Observe the existing sole writer; do not write pins.
    drives = []

    def observe(frame):
        drives.append(frame)
        return original(frame)

    monkeypatch.setattr(bus_error_env._driver, "drive", observe)

    async def scenario(bench):
        h = FixedHistory(bench)
        await h.start()
        before = bench.progress(), len(drives)
        legal = Request(Slot.ENABLE, write_data=0xa, put_mask=0xff)
        for call, error, match in (
            (lambda: Request(0x11, write_data=1, put_mask=0xff), ValueError, "named local slot"),
            (lambda: Request(0x30, write_data=1, put_mask=0xff), ValueError, "named local slot"),
            (lambda: Request(Slot.CAUSE, write_data=1, opcode=2), TypeError, "opcode"),
            (lambda: Request(Slot.CAUSE, write_data=1, size=0), TypeError, "size"),
            (lambda: Request(Slot.VALUE, write_data=1, put_mask=0), ValueError, "reviewed slot/byte"),
            (lambda: Request(Slot.VALUE, write_data=1, put_mask=0x80), ValueError, "reviewed slot/byte"),
            (lambda: Request(Slot.VALUE, write_data=1 << 48, put_mask=0xff), ValueError, "48-bit"),
            (lambda: Request(Slot.ENABLE, put_mask=0xff), ValueError, "requires write_data"),
            (lambda: Frame(legal, ready=True, reset=True), ValueError, "reset window"),
            (lambda: Frame(legal, ready=True, event=Event("dcache", 1)), ValueError, "simultaneous write"),
        ):
            with pytest.raises(error, match=match):
                call()
            assert (bench.progress(), len(drives)) == before
        for frame, match in (
            (Frame(Request(Slot.ENABLE, write_data=0xa), ready=True), "physical write requires"),
            (Frame(legal), "immediate delivery"),
        ):
            with pytest.raises(ValueError, match=match):
                await bench.cycle(frame)
            assert (bench.progress(), len(drives)) == before
        await h.edge(Slot.ENABLE, 0xf, get=True, known=0)
        await h.write(Slot.ENABLE, 0xff, 0xa, 0xf, 0xa, known=0)
        await h.finish(cause=0, known=0)

    await bus_error_env.run(scenario)


async def _prime_silent_write_controls(history):
    """Install distinguishable slot values and require both IRQs high before the probe."""
    await history.start()
    await history.write(Slot.VALUE, 0xff, 0x12_34_56_78_9a_bc, 0, 0x12_34_56_78_9a_bc,
                        known=0, known_after=0x3f)
    await history.write(Slot.CAUSE, 0xff, 2, 0, 2)
    await history.write(Slot.ENABLE, 0xff, 0xd, 0xf, 0xd)
    await history.write(Slot.GLOBAL_MASK, 0xff, 1, 0, 1)
    await history.write(Slot.LOCAL_MASK, 0xff, 2, 0, 2)
    await history.write(Slot.ACCRUED, 0xff, 3, 0, 3, irq_after=(1, 1))
    return {
        Slot.CAUSE: 2, Slot.VALUE: 0x12_34_56_78_9a_bc, Slot.ENABLE: 0xd,
        Slot.GLOBAL_MASK: 1, Slot.ACCRUED: 3, Slot.LOCAL_MASK: 2,
    }


async def _finish_silent_write(history, expected, start_edge):
    for slot, value in expected.items():
        await history.edge(slot, value, get=True, irq=(1, 1))
    await history.finish(cause=expected[Slot.CAUSE], irq=(1, 1))
    assert history.progress.edge - start_edge == 1 + len(expected) + 2


@pytest.mark.scenario("S-VALUE-BYTES")
@pytest.mark.parametrize("lane", range(6), ids=[f"lane{i}" for i in range(6)])
async def test_value_putpartial_single_lane(bus_error_env, lane):
    async def scenario(bench):
        history = FixedHistory(bench)
        expected = await _prime_silent_write_controls(history)
        before = expected[Slot.VALUE]
        write_data = 0x9b_63_8e_12_46_a5
        merged = bytearray(before.to_bytes(6, "little"))
        merged[lane] = write_data.to_bytes(6, "little")[lane]
        expected[Slot.VALUE] = int.from_bytes(merged, "little")
        start_edge = history.progress.edge
        await history.edge(Slot.VALUE, before, after=expected[Slot.VALUE],
                           put=(1 << lane, write_data), irq=(1, 1))
        await _finish_silent_write(history, expected, start_edge)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-CAUSE-SW")
@pytest.mark.parametrize("code", [0, 3], ids=["code0", "code3"])
async def test_cause_silent_software_code(bus_error_env, code):
    async def scenario(bench):
        history = FixedHistory(bench)
        expected = await _prime_silent_write_controls(history)
        before = expected[Slot.CAUSE]
        expected[Slot.CAUSE] = code
        start_edge = history.progress.edge
        await history.edge(Slot.CAUSE, before, after=code, put=(0x01, code), irq=(1, 1))
        await _finish_silent_write(history, expected, start_edge)

    await bus_error_env.run(scenario)


DISABLED_CASES = tuple(pytest.param(src, win, id=f"{src}-{win}") for src in SOURCES for win in WINDOWS)


@pytest.mark.scenario("S-ACC-RAW", "S-CAP-HISTORY")
@pytest.mark.parametrize("source,window", DISABLED_CASES)
async def test_disabled_capture_still_accrues(bus_error_env, source, window):
    """One isolated report with only its enable bit down; no simultaneous Put."""
    async def scenario(bench):
        h = FixedHistory(bench)
        await h.start()
        old = 0x12_34_56_78_9a_bc
        payload = 0xa1_b2_c3_d4_e5_f6
        bit = 1 << SOURCES.index(source)
        enable = 0xf ^ bit
        await h.write(Slot.VALUE, 0xff, old, 0, old, known=0, known_after=0x3f)
        await h.write(Slot.ENABLE, 0xff, enable, 0xf, enable)
        s = Scenario(bench, prior=h.progress)
        expected = {Slot.CAUSE: 0, Slot.VALUE: old, Slot.ENABLE: enable,
                    Slot.GLOBAL_MASK: 0, Slot.ACCRUED: 0, Slot.LOCAL_MASK: 0}
        setup = await s.edge(Slot.CAUSE, 0, readbacks=expected)
        start = s.ledger.edge
        expected[Slot.ACCRUED] = bit
        wire_source = 0 if window == "idle" else 7
        target = await s.edge(Slot.ACCRUED, 0, after=bit, bus=window, source=wire_source,
                              event=(source, payload), readbacks=None if window == "wait" else expected)
        assert all(prior is read for prior, read in zip(target.prior, setup.readbacks, strict=True))
        if window == "wait":
            release = await s.edge(Slot.ACCRUED, bit, bus="read", source=wire_source, readbacks=expected)
            assert release.target.uid == (target.target.epoch, target.target.edge + 1, target.target.request)
        await s.finish(start=start)
        assert s.ledger.edge - start == (10 if window == "wait" else 9)

    await bus_error_env.run(scenario)


IRQ_CASES = tuple(pytest.param(line, src, id=f"{line}-{src}")
                  for line in ("global", "local") for src in SOURCES)


@pytest.mark.scenario("S-IRQ-LEVEL")
@pytest.mark.parametrize("line,source", IRQ_CASES)
async def test_irq_one_hot_mask_then_unmask(bus_error_env, line, source):
    """Non-overlapping mask -> one-hot intersection -> non-overlap, opposite line stays low."""
    async def scenario(bench):
        h = FixedHistory(bench)
        await h.start()
        mask_slot = Slot.GLOBAL_MASK if line == "global" else Slot.LOCAL_MASK
        raised = (1, 0) if line == "global" else (0, 1)
        ordinal = SOURCES.index(source)
        bit = 1 << ordinal
        other_bit = 1 << ((ordinal + 1) % len(SOURCES))
        payload = 0xa1_b2_c3_d4_e5_f6
        await h.write(mask_slot, 0xff, other_bit, 0, other_bit, known=0)
        expected = {Slot.CAUSE: ordinal, Slot.VALUE: payload, Slot.ENABLE: 0xf,
                    Slot.GLOBAL_MASK: 0, Slot.ACCRUED: bit, Slot.LOCAL_MASK: 0}
        expected[mask_slot] = other_bit
        await h.edge(Slot.VALUE, 0, after=payload, event=(source, payload),
                     known=0, known_after=0x3f, readbacks=expected)
        for old, new, before, after in ((other_bit, bit, (0, 0), raised), (bit, other_bit, raised, (0, 0))):
            start = h.progress.edge
            expected[mask_slot] = new
            target = await h.edge(mask_slot, old, after=new, put=(0xff, new),
                                  irq=before, irq_after=after, readbacks=expected)
            prior_accrued = target.before("accrued")
            assert prior_accrued is not None and prior_accrued.delivered and prior_accrued.d.data == bit
            settled = h.progress
            for slot in (Slot.CAUSE, Slot.ACCRUED):
                await h.edge(slot, expected[slot], irq=after)
            assert h.progress == replace(settled, edge=settled.edge + 2, half_tick=settled.half_tick + 4)
            assert h.progress.edge - start == 9
        assert bench.finish() == replace(h.progress, finished=True)

    await bus_error_env.run(scenario)


SILENT_WRITES = (
    *(pytest.param(Slot.VALUE, 1 << lane, id=f"lane{lane}") for lane in range(6)),
    pytest.param(Slot.VALUE, 0x12, id="partial"),
    pytest.param(Slot.VALUE, 0xff, id="full"),
    pytest.param(Slot.CAUSE, 0x01, id="cause"),
)


@pytest.mark.scenario("S-VALUE-BYTES", "S-CAUSE-SW")
@pytest.mark.parametrize("slot,mask", SILENT_WRITES)
async def test_open_capture_silent_software_control(bus_error_env, slot, mask):
    """Open and enabled capture predicate, but no report on the software write."""
    async def scenario(bench):
        h = FixedHistory(bench)
        await h.start()
        old = 0x12_34_56_78_9a_bc
        patch = 0x9b_63_8e_12_46_a5
        await h.write(Slot.VALUE, 0xff, old, 0, old, known=0, known_after=0x3f)
        before = {Slot.CAUSE: 0, Slot.VALUE: old, Slot.ENABLE: 0xf,
                  Slot.GLOBAL_MASK: 0, Slot.ACCRUED: 0, Slot.LOCAL_MASK: 0}
        setup = await h.edge(Slot.CAUSE, 0, readbacks=before)
        expected = dict(before)
        if slot == Slot.VALUE:
            expected[slot] = int.from_bytes(bytes(
                new if mask & (1 << lane) else prev for lane, (prev, new) in enumerate(
                    zip(old.to_bytes(6, "little"), patch.to_bytes(6, "little"), strict=True))), "little")
        else:
            patch = 2
            expected[slot] = patch
        start = h.progress.edge
        result = await h.edge(slot, before[slot], after=expected[slot], put=(mask, patch), readbacks=expected)
        assert all(prior is read for prior, read in zip(result.prior, setup.readbacks, strict=True))
        await h.finish(cause=expected[Slot.CAUSE])
        assert h.progress.edge - start == 9

    await bus_error_env.run(scenario)
