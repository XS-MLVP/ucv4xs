"""Unissued A and raw-report phase controls against the native BusErrorUnit."""

import pytest

from .test_native_put import FixedHistory
from .test_refine_witnesses import OLD, REPORT, check_accounting, setup, vector, window
from ..transactions import Event, Frame, InactiveA, SOURCES, Slot


def readback(trace, expected):
    assert [(s.slot, s.d.data) for s in trace.readbacks] == [
        (slot.name.lower(), value) for slot, value in expected.items()]
    assert all(s.delivered for s in trace.readbacks)


@pytest.mark.scenario("S-READ-SLOTS")
@pytest.mark.parametrize("field,value", [("opcode", 0), ("size", 0), ("source", 23),
                                         ("mask", 0x40), ("data", 0xF1A2B3C455667788)],
                         ids=("opcode", "size", "source", "mask", "data"))
async def test_unissued_a_single_field(bus_error_env, field, value):
    async def scenario(bench):
        h = FixedHistory(bench)
        before = await setup(h, Slot.ENABLE, 15)
        idle = Frame(select=Slot.VALUE)
        start = bench.progress()
        with pytest.raises(ValueError, match="requires a change"):
            await bench.probe_inactive(InactiveA(idle, "opcode", 4))
        assert bench.progress() == start
        trace = await bench.probe_inactive(InactiveA(idle, field, value))
        for snap in (trace.target, trace.after):
            assert (snap.half_tick, snap.edge, snap.d.data) == (start.half_tick, start.edge, OLD)
            assert not (snap.a.valid or snap.a.ready or snap.d.valid or snap.d.ready or snap.delivered)
        readback(trace, before)
        h.progress = bench.progress()
        await window(h, trace, None, before, "C-READ")
        assert bench.finish().outstanding == ()
        check_accounting(bench, (("COV-DECODE", "unrelated_field", field),), finished=True)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-WRITE-SLOTS")
@pytest.mark.parametrize("slot", [s for s in Slot if s is not Slot.VALUE], ids=lambda s: s.name.lower())
async def test_inactive_write_edge(bus_error_env, slot):
    async def scenario(bench):
        h = FixedHistory(bench)
        # Put all one bits in the chosen narrow slot so the inactive write's
        # zero A.data cannot be mistaken for a write that leaves it unchanged.
        old = 3 if slot is Slot.CAUSE else 15
        before = await setup(h, slot, old)
        trace = await bench.probe_inactive(InactiveA(Frame(select=slot, ready=True), "opcode", 0), clocked=True)
        for snap in (trace.target, trace.after):
            assert (snap.a.opcode, snap.a.mask, snap.a.data, snap.d.data) == (0, 0xff, 0, old)
            assert (snap.a.valid, snap.d.ready, snap.d.valid, snap.a.ready) == (0, 1, 0, 1)
            assert not (snap.accept or snap.consume)
        readback(trace, before)
        # Accrued and both masks cannot be set simultaneously by this setup.
        h.progress = bench.progress()
        await window(h, trace, None, before, "C-WRITE")
        assert bench.finish().outstanding == ()
        check_accounting(bench, (("COV-DECODE", "narrow_access", f"{slot.name.lower()}__invalid"),), finished=True)

    await bus_error_env.run(scenario)


@pytest.mark.scenario("S-IRQ-LEVEL")
@pytest.mark.parametrize("source", SOURCES, ids=("i", "d", "u", "l2"))
async def test_raw_level_before_report_edge(bus_error_env, source):
    async def scenario(bench):
        h = FixedHistory(bench)
        code = SOURCES.index(source)
        bit = 1 << code
        before = await setup(h, Slot.GLOBAL_MASK, bit)
        start = bench.progress()
        trace = await bench.probe_raw(Event(source, REPORT))
        for snap in (trace.target, trace.after):
            assert (snap.edge, snap.half_tick, snap.d.data) == (start.edge, start.half_tick, 0)
            assert (snap.irq_global, snap.irq_local) == (0, 0)
            assert not (snap.a.valid or snap.d.ready or snap.uid)
        assert (trace.target.raw, trace.after.raw) == (0, bit)
        readback(trace, before)
        h.progress = bench.progress()
        await window(h, trace, None, before, "C-IRQ")

        # Separate edge and independent expected image: the identical raw
        # report now legitimately commits and asserts only the selected IRQ.
        after = vector(cause=code, value=REPORT, global_mask=bit, accrued=bit)
        delivered_edge = await h.edge(Slot.ACCRUED, 0, after=bit, event=(source, REPORT),
                                      irq_after=(1, 0), readbacks=after)
        readback(delivered_edge, after)
        await window(h, delivered_edge, None, after, "C-IRQ", (1, 0))
        assert bench.finish().outstanding == ()
        check_accounting(bench, (("COV-IRQ", "raw_no_edge", ("i", "d", "u", "l2")[code]),), finished=True)

    await bus_error_env.run(scenario)
