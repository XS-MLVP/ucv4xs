"""Pin ownership follows Picker's generated In/Out declarations."""

from toffee import Bundle, Execution, RisingEdge, XCommClockBackend


INPUTS = {"word": "io_hpm_event", **{
    f"event{i}": f"io_events_sets_{i}_value" for i in range(1, 27)
}}
OUTPUTS = {"result": "io_perf_0_value"}


class Ports:
    def __init__(self, dut):
        self.clock = dut.clock
        self.inputs = Bundle.bind(dut, INPUTS)
        self.outputs = Bundle.bind(dut, OUTPUTS)
        pins = [self.clock, *(getattr(dut, p) for p in INPUTS.values()),
                dut.io_perf_0_value]
        if len(set(map(id, pins))) != len(pins):
            raise ValueError("Aliased clock, event or result binding")


class Environment:
    def __init__(self, dut, check):
        self.ports = Ports(dut)
        dut.InitClock("clock")
        # Commit data before the rising edge, not at its callback.
        for name in INPUTS.values():
            getattr(dut, name).AsImmWrite()
        self.dut = dut
        self.check = check

    async def run(self, events, matrix=None):
        """One uninterrupted trace per instance. No handshake or idle cycles."""
        from itertools import chain, repeat
        from ..checker import Pending
        from ..coverage import EventCoverage
        from ..transactions import Event, Response

        events = tuple(events)
        assert events
        pending = Pending()
        coverage = EventCoverage()
        results = []
        backend = XCommClockBackend(self.dut.GetXClock())
        try:
            async with Execution(backend):
                # Fixed-rate protocol requires one joint snapshot per edge.
                trace = chain(events, repeat(Event(), 3))
                for edge, event in enumerate(trace, 1):
                    pins = event.pins()
                    self.ports.inputs.drive(pins)
                    await RisingEdge(self.ports.clock)
                    accepted = self.ports.inputs.sample()
                    response = self.ports.outputs.sample()
                    for name, value in pins.items():
                        assert accepted[name].as_int() == value, (edge, name)
                    if edge <= len(events):
                        pending.accept(edge, event)
                    if edge >= 4:
                        actual = response["result"].as_int()
                        pending.compare(edge, actual, self.check, matrix, coverage)
                        results.append(Response(edge - 3, edge, actual, response["result"].width))
                pending.finish(len(events))
        finally:
            backend.close()
        return results
