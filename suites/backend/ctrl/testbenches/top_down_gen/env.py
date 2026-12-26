from collections import deque

from toffee import Bundle, ClockCycles, CombStable, SyncDriver
from toffee.data import drive_data
from toffee.signals import sample_signal, signal_width

from .checker import check_window
from .coverage import checked_windows, label
from .transactions import Cycle


class Driver(SyncDriver):
    def __init__(self, dut):
        self.clock = dut.clock
        self.inputs = Bundle(
            integer=dut.io_intTopDown_uopsIssuedCnt, floating=dut.io_fpTopDown_uopsIssuedCnt,
            int_valid=dut.io_intTopDown_uopsIssued, fp_valid=dut.io_fpTopDown_uopsIssued,
            no_store=dut.io_intTopDown_noStoreIssued, replay=dut.io_topDownInfo_replayAllocate,
            sq_full=dut.io_topDownInfo_sqFull, sb_full=dut.io_topDownInfo_sbFull,
            l1_miss=dut.io_topDownInfo_l1Miss, l2_miss=dut.io_topDownInfo_l2TopMiss_l2Miss,
            l3_miss=dut.io_topDownInfo_l2TopMiss_l3Miss,
        )
        self.outputs = tuple(getattr(dut, f"io_perf_{slot}_value") for slot in range(6))
        if any(signal_width(pin) != 6 for pin in self.outputs):
            raise ValueError("expected six-bit performance increments")
        for pin in self.inputs.values():
            pin.AsImmWrite()
        super().__init__(self.inputs.values(), name="top_down_gen.issue")

    async def _drive_one(self, cycle):
        data = {key: int(value) for key, value in vars(cycle.memory).items()}
        data.update(integer=cycle.integer, floating=cycle.floating, int_valid=int(cycle.integer != 0),
                    fp_valid=int(cycle.floating != 0), no_store=int(not cycle.store_now))
        drive_data(self.inputs, data, self.name)
        await CombStable()
        return await ClockCycles(self.clock, 1)

    def read(self):
        return tuple(sample_signal(pin).as_int() for pin in self.outputs)


class Environment:
    def __init__(self, driver: Driver):
        self._driver = driver
        self._history = deque(maxlen=3)
        self._coverage = checked_windows()

    async def cycle(self, cycle: Cycle):
        if self._history and self._history[-1].store_now and not cycle.integer:
            raise ValueError("store fire must contribute to the next integer count")
        await self._driver.send(cycle)
        result = self._driver.read()
        if len(self._history) == 3:
            window = tuple(self._history)
            check_window(window, result)
            self._coverage.sample({"window": label(*window)})
        self._history.append(cycle)
        return result

    def require_matrix(self):
        self._coverage.assert_coverage(100)
