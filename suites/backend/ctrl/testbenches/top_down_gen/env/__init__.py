from toffee import ClockCycles, Execution, XCommClockBackend

from ..checker import compare, predict
from ..coverage import EventCoverage
from ..transactions import QUIET
from .ports import Ports


class Environment:
    """Single unconditional transfer per edge, no independent ready stream."""

    def __init__(self, dut, check, focus):
        self.focus = focus
        dut.InitClock("clock")
        self.dut = dut
        self.ports = Ports(dut)
        self.coverage = EventCoverage()
        self.check = check

    @property
    def widths(self):
        """Return the bound input and output widths for contract checks."""
        return self.ports.widths

    async def run(self, cycles):
        history, observations = [], []
        sequence = [QUIET] * 4 + list(cycles) + [QUIET] * 4
        backend = XCommClockBackend(self.dut.GetXClock())
        try:
            async with Execution(backend):
                for cycle in sequence:
                    values = cycle.pins()
                    self.ports.inputs.drive(values)
                    await ClockCycles(self.dut.clock, 1)
                    actual = self.ports.capture()
                    sampled = self.ports.inputs.sample()
                    assert values == {key: sampled[key].as_int() for key in values}
                    history.append(cycle)
                    expected, opportunity = predict(history)
                    if len(history) >= 4:
                        self.coverage.sample(actual, opportunity)
                    compare(self.check, expected, actual, self.focus)
                    observations.append(actual)
        finally:
            backend.close()
        assert len(observations) == len(sequence)
        assert observations[-1] == (0,) * 6
        return observations
