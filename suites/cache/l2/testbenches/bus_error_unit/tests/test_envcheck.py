"""Real native environment controls; faults affect only an immutable sample."""

from dataclasses import replace

import pytest

from ..checker import CheckFailure
from ..env.monitor import PortMonitor
from ..transactions import Event, Frame, Request, Slot


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_environment_accepts_and_observes(bus_error_env):
    async def scenario(bench):
        request = Request(Slot.ENABLE, source=7)
        held = [await bench.cycle(Frame(request)) for _ in range(2)]
        released = await bench.cycle(Frame(request, ready=True))
        next_read = await bench.cycle(Frame(request, ready=True))
        assert len({t.target.request for t in (*held, released)}) == 1
        assert next_read.target.request != released.target.request
        assert all(not t.target.accept and not t.target.consume for t in held)
        for trace in (released, next_read):
            assert trace.target.accept and trace.target.consume
            assert trace.target.d.source == 7 and trace.target.d.data == 15
        assert next_read.target.edge == released.target.edge + 1

        payload = 0xFEDC_7654_3210
        event = await bench.cycle(Frame(event=Event("dcache", payload)),
                                  readbacks=(Slot.CAUSE, Slot.VALUE, Slot.ACCRUED))
        assert event.target.d.data == 0 and event.after.d.data == 1
        assert event.value_known == 0 and event.value_known_after == 0x3F
        assert [s.d.data for s in event.readbacks] == [1, payload, 2]
        assert all(s.accept and s.consume for s in event.readbacks)
        assert len({s.request for s in event.readbacks}) == 3
        assert not event.after.irq_global and not event.after.irq_local

        reset = await bench.reset_level(True)
        assert reset.after.edge == reset.target.edge and reset.after.d.data == 0
        await bench.cycle(Frame(reset=True))
        release = await bench.reset_level(False)
        assert release.after.edge == release.target.edge
        recovery = await bench.cycle(Frame(Request(Slot.VALUE), ready=True))
        assert recovery.target.consume and recovery.target.d.data == payload

    await bus_error_env.run(scenario)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.parametrize(("fault", "code", "field"), [
    ("source", "field_mismatch", "d.source"),
    ("data", "field_mismatch", "d.data"),
    ("identity", "identity", "request"),
    ("no_accept", "zero_accept", "accept"),
    ("no_response", "missing_consume", "consume"),
])
async def test_environment_rejects_sample(bus_error_env, monkeypatch, fault, code, field):
    capture = PortMonitor.capture
    injected = []

    def capture_once(monitor, *args, **kwargs):
        sample = capture(monitor, *args, **kwargs)
        if not sample.edge_input or not sample.accept or not sample.consume or injected:
            return sample
        injected.append(sample)
        if fault == "source":
            return replace(sample, d=replace(sample.d, source=sample.d.source ^ 1))
        if fault == "data":
            return replace(sample, d=replace(sample.d, data=sample.d.data ^ 1))
        if fault == "identity":
            return replace(sample, request=sample.request + 1)
        if fault == "no_accept":
            return replace(sample, a=replace(sample.a, ready=0))
        return replace(sample, d=replace(sample.d, valid=0))

    monkeypatch.setattr(PortMonitor, "capture", capture_once)

    async def scenario(bench):
        await bench.cycle(Frame(Request(Slot.ENABLE, source=7), ready=True))

    with pytest.raises(CheckFailure) as observed:
        await bus_error_env.run(scenario)
    assert len(injected) == 1
    failure = observed.value
    assert (failure.code, failure.field) == (code, field)
    assert failure.snapshot.phase is injected[0].phase
    assert failure.snapshot.edge == injected[0].edge == 1


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_environment_finish_rejects_live_offer(bus_error_env):
    async def scenario(bench):
        held = await bench.cycle(Frame(Request(Slot.ENABLE)))
        assert held.target.d.valid and not held.target.accept and not held.target.consume

    with pytest.raises(CheckFailure, match=r"unaccepted_offer accept request=1"):
        await bus_error_env.run(scenario)
