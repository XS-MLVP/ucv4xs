"""Native bootstrap for the managed Directory environment."""

from contextlib import AsyncExitStack

from toffee import Execution
from suites.cache.l2.testbenches.shared.env import IndexedClockBackend as XCommClockBackend

from .agent import DirectoryAgent
from .bundle import INPUTS, DirectoryBundle
from .driver import DirectoryDriver
from .monitor import DirectoryMonitor


def reset_and_idle(dut, reset_cycles=2):
    """Bootstrap legacy native-only users before any Execution owns the clock."""
    ports = DirectoryBundle(dut)
    owner = object()
    ports.claim_inputs(owner, INPUTS)
    ports.initialize_inactive_inputs()
    ports.drive(owner, dict.fromkeys(INPUTS, 0) | {"reset": 1})
    dut.InitClock("clock")
    dut.Step(reset_cycles)
    ports.drive(owner, {"reset": 0})
    dut.Step(1)


class Environment:
    """Bind the native clock and keep the root fixture's execution resources."""

    def __init__(self, dut, *, capture=True):
        ports = DirectoryBundle(dut)
        ports.initialize_inactive_inputs()
        dut.InitClock("clock")
        driver = DirectoryDriver(ports)
        monitor = DirectoryMonitor(ports)
        self.agent = DirectoryAgent(driver, monitor, dut.clock, capture=capture)
        clock = dut.GetXClock()
        # Picker's two SWIG modules share the generic iterator registry. The
        # wrapper imports libUT after xspcomm, so restore xspcomm's iterator
        # proxy before Toffee iterates native trigger results.
        from suites.cache.l2.dut.directory.xspcomm import pyxspcomm
        pyxspcomm._pyxspcomm.SwigPyIterator_swigregister(pyxspcomm.SwigPyIterator)
        self.backend = XCommClockBackend(clock)
        self.execution = Execution(self.backend)
        self._stack = AsyncExitStack()

    async def __aenter__(self):
        async with AsyncExitStack() as startup:
            await startup.enter_async_context(self.execution)
            await self.agent.reset()
            self._stack = startup.pop_all()
        return self.agent

    async def __aexit__(self, exc_type, error, traceback):
        if error is None:
            async with self._stack:
                self.agent.verify_closed()
        else:
            try:
                await self._stack.__aexit__(exc_type, error, traceback)
            except BaseException as cleanup_error:
                if cleanup_error is not error:
                    error.add_note(f"Directory Execution cleanup also failed: {cleanup_error!r}")
