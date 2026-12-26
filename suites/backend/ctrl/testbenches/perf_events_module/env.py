from toffee import Bundle, ClockCycles, CombStable, SyncDriver
from toffee.data import drive_data
from toffee.signals import sample_signal, signal_width

from .checker import check_readback
from .coverage import checked_writes, transitions
from .model import update
from .transactions import Access, Readback


class Driver(SyncDriver):
    def __init__(self, dut):
        self.dut = dut
        self.inputs = Bundle(reset=dut.reset, write=dut.w_wen, data=dut.w_wdata)
        if signal_width(dut.w_wdata) != 64 or signal_width(dut.rdata) != 64:
            raise ValueError("expected a 64-bit CSR")
        for pin in self.inputs.values():
            pin.AsImmWrite()
        super().__init__(self.inputs.values(), name="perf_events_module.access")

    def read(self):
        return sample_signal(self.dut.rdata).as_int()

    async def _drive_one(self, access):
        drive_data(self.inputs, dict(reset=int(access.reset), write=int(access.write), data=access.data), self.name)
        await CombStable()
        self.before = self.read()
        return await ClockCycles(self.dut.clock, 1)


class Environment:
    def __init__(self, driver: Driver):
        self._driver = driver
        self._state = None
        self._coverage = checked_writes()

    async def cycle(self, access: Access) -> Readback:
        if self._state is None and not access.reset:
            raise ValueError("reset before first access")
        expected = update(self._state, access)
        await self._driver.send(access)
        actual = Readback(self._driver.before, self._driver.read())
        check_readback(access, expected, actual)
        if access.write and not access.reset:
            self._coverage.sample(transitions(expected.before, access.data))
        self._state = expected.after
        return actual

    def require_all_transitions(self):
        self._coverage.assert_coverage(100)
