from toffee import Bundle, ClockCycles, CombStable, SyncDriver
from toffee.data import drive_data
from toffee.signals import sample_signal, signal_width

from .checker import check_reset
from .coverage import checked_transitions, transition
from .model import ReleaseTimer
from .transactions import ResetLevels, ResetObservation


class ResetDriver(SyncDriver):
    def __init__(self, dut):
        self.dut = dut
        self.inputs = Bundle(system=dut.reset, logic_n=dut.dft_lgc_rst_n,
                             use_logic=dut.dft_mode, scan=dut.dft_scan_mode)
        for pin in (*self.inputs.values(), dut.clock, dut.o_reset):
            if signal_width(pin) != 1:
                raise ValueError("ResetGen requires single-bit pins")
        for pin in self.inputs.values():
            pin.AsImmWrite()
        super().__init__(self.inputs.values(), name="reset_gen.levels")

    async def settle(self, levels):
        drive_data(self.inputs, dict(system=int(levels.system), logic_n=int(not levels.logic),
                                     use_logic=int(levels.use_logic), scan=int(levels.scan)), self.name)
        await CombStable()
        return self.observe()

    def observe(self):
        return sample_signal(self.dut.o_reset).as_int()

    async def _drive_one(self, levels):
        self.before = await self.settle(levels)
        return await ClockCycles(self.dut.clock, 1)


class Environment:
    def __init__(self, driver: ResetDriver):
        self._driver = driver
        self._timer = ReleaseTimer()
        self._coverage = checked_transitions()

    async def cycle(self, levels: ResetLevels) -> ResetObservation:
        remaining = self._timer.remaining
        expected = self._timer.cycle(levels)
        await self._driver.send(levels)
        actual = ResetObservation(self._driver.before, self._driver.observe())
        check_reset(levels, expected, actual)
        if remaining is not None:
            self._coverage.sample({"transition": transition(remaining, levels)})
        return actual

    async def pulse(self, levels: ResetLevels):
        expected = self._timer.settle(levels)
        actual = await self._driver.settle(levels)
        assert actual == expected, f"between edges: {levels}, expected {expected}, got {actual}"

    def require_all_transitions(self):
        self._coverage.assert_coverage(100)
