"""Registered DataStorage environment entry and native setup."""

from contextlib import AsyncExitStack

from toffee import Agent, Execution

from suites.cache.l2.testbenches.data_storage.checker import DataStorageChecker
from suites.cache.l2.testbenches.data_storage.coverage import DataStorageCoverage
from suites.cache.l2.testbenches.data_storage.env.agent import DataStorageAgent
from suites.cache.l2.testbenches.data_storage.env.backend import DataStorageClockBackend
from suites.cache.l2.testbenches.data_storage.env.bundle import DataStorageBundle
from suites.cache.l2.testbenches.data_storage.env.driver import DataStorageDriver
from suites.cache.l2.testbenches.data_storage.env.monitor import DataStorageMonitor, NativeObservation

_FUNCTIONAL_INPUTS = (
    "io_en",
    "io_req_valid",
    "io_req_bits_way",
    "io_req_bits_set",
    "io_req_bits_wen",
    "io_wdata_data",
)

_MBIST_INPUTS = (
    "array",
    "all",
    "req",
    "writeen",
    "be",
    "addr",
    "indata",
    "readen",
    "addr_rd",
)

_DFT_INPUTS = (
    "ram_hold",
    "ram_bypass",
    "ram_bp_clken",
    "ram_aux_clk",
    "ram_aux_ckbp",
    "ram_mcp_hold",
    "cgen",
)


def _write_now(pin, value):
    mode = pin.GetWriteMode()
    pin.AsImmWrite()
    try:
        pin.value = value
    finally:
        pin.SetWriteMode(mode)


def reset_to_idle(dut):
    """Initialize idle inputs and reset before handing the clock to the backend."""
    _write_now(dut.clock, 0)
    for name in _FUNCTIONAL_INPUTS:
        _write_now(getattr(dut, name), 0)
    for name in _MBIST_INPUTS:
        _write_now(getattr(dut, f"boreChildrenBd_bore_{name}"), 0)
    for index in range(8):
        prefix = "sigFromSrams_bore_" if index == 0 else f"sigFromSrams_bore_{index}_"
        for name in _DFT_INPUTS:
            _write_now(getattr(dut, f"{prefix}{name}"), 0)

    _write_now(dut.reset, 1)
    dut.RefreshComb()
    dut.Step(2)
    _write_now(dut.reset, 0)
    dut.RefreshComb()


class DataStorageEnv:
    """Bind the native DUT's driver, edge monitors, checker and clock backend."""

    def __init__(self, dut):
        self.dut = dut
        bundle = DataStorageBundle(dut)
        coverage = DataStorageCoverage(capture=True)
        self.observation = NativeObservation(dut)
        monitor = DataStorageMonitor(bundle, coverage, self.observation)
        driver = DataStorageDriver(bundle, monitor.prepare_edge)
        checker = DataStorageChecker(coverage)
        self.agent = DataStorageAgent(driver, monitor, checker)
        self._interface = Agent(
            "data_storage", driver=driver,
            monitors={"rising": monitor.rising, "falling": monitor.falling},
        )
        self._stack = None

    async def __aenter__(self):
        if self._stack is not None:
            raise RuntimeError("DataStorageEnv can only be entered once")
        self._stack = AsyncExitStack()
        try:
            backend = DataStorageClockBackend(self.dut.GetXClock())
            self.observation.settle = backend.settle
            # LIFO cleanup stops Execution before releasing the native clock.
            self._stack.callback(backend.close)
            await self._stack.enter_async_context(
                Execution(backend, agents=[self._interface])
            )
        except BaseException as error:
            await self.__aexit__(type(error), error, error.__traceback__)
            raise
        return self.agent

    async def __aexit__(self, exc_type, exc, traceback):
        try:
            await self._stack.__aexit__(exc_type, exc, traceback)
        except BaseException as cleanup_error:
            if exc is None:
                raise
            if cleanup_error is not exc:
                exc.add_note(f"DataStorage environment cleanup also failed: {cleanup_error!r}")
        return False
