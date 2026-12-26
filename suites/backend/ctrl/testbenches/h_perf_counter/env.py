from collections import deque

from toffee import ClockCycles, CombStable, SyncDriver
from toffee.signals import sample_signal, signal_width

from .checker import check_result
from .coverage import checked_events, encoding
from .transactions import Events


class Driver(SyncDriver):
    def __init__(self, dut):
        self.dut = dut
        self.sources = tuple(getattr(dut, f"io_events_sets_{index}_value") for index in range(1, 27))
        if signal_width(dut.io_hpm_event) != 64 or any(
            signal_width(pin) != 6 for pin in (*self.sources, dut.io_perf_0_value)
        ):
            raise ValueError("unexpected frontend counter port width")
        inputs = (dut.io_hpm_event, *self.sources)
        for pin in inputs:
            pin.AsImmWrite()
        super().__init__(inputs, name="h_perf_counter.events")

    async def _drive_one(self, events):
        word = events.flags << 58
        for index, selector in enumerate(events.selectors):
            word |= selector << (10 * index)
        for index, code in enumerate(events.operators):
            word |= code << (40 + 5 * index)
        self.dut.io_hpm_event.value = word
        for pin, value in zip(self.sources, events.values, strict=True):
            pin.value = value
        await CombStable()
        return await ClockCycles(self.dut.clock, 1)

    def read(self):
        return sample_signal(self.dut.io_perf_0_value).as_int()


class Environment:
    def __init__(self, driver: Driver):
        self._driver = driver
        self._pending = deque()
        self._coverage = checked_events()

    async def cycle(self, events: Events):
        self._pending.append(events)
        await self._driver.send(events)
        if len(self._pending) < 4:
            return None
        issued = self._pending.popleft()
        result = self._driver.read()
        check_result(issued, result)
        slots = {f"slot{slot}": index for slot, index in enumerate(issued.selectors)}
        self._coverage.sample(dict(slots, operators=encoding(issued.operators)))
        return result

    async def drain(self):
        return [await self.cycle(Events()) for _ in range(3)]

    def require_matrix(self):
        self._coverage.assert_coverage(100)
