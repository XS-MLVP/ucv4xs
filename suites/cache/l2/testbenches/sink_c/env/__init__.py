"""SinkC environment bootstrap for a quiet, per-case native reset."""

from contextlib import asynccontextmanager
from toffee import Execution, Scoreboard, XCommClockBackend

from .agent import SinkCEnv
from .bundle import SinkCPorts
from ..coverage import CoverageSampler
from .driver import SinkCDriver
from .monitor import SinkCMonitor, Slot2Observer

def initialize_native_dut(dut) -> None:
    """Install the clock and hold active-high reset across quiet rising edges."""
    dut.InitClock("clock")
    dut.reset.value = 1
    dut.io_task_ready.value = 0
    for field in (
        "valid",
        "bits_opcode",
        "bits_param",
        "bits_size",
        "bits_source",
        "bits_address",
        "bits_data",
        "bits_corrupt",
    ):
        getattr(dut, f"io_c_{field}").value = 0
    for index in range(16):
        for field in ("valid", "bits_set", "bits_reqTag", "bits_blockRefill"):
            getattr(dut, f"io_msInfo_{index}_{field}").value = 0
    dut.Step(2)
    dut.reset.value = 0
    dut.Step(1)


class SinkCEnvironment(SinkCEnv):
    """Bind the driver and monitor to one native clock and own their lifetime."""

    def __init__(self, dut, *, observe_slot2=False):
        self._clock = dut.GetXClock()
        ports = SinkCPorts(dut)
        observer = Slot2Observer(dut) if observe_slot2 else None
        monitor = SinkCMonitor(ports, self._clock, observer)
        super().__init__(SinkCDriver(ports), monitor, Scoreboard("sink_c"))
        self._started = False
        self._body_failure = None

    def record_body_failure(self, error):
        """Record a pytest call failure already emitted by the runner."""
        self._body_failure = error

    @asynccontextmanager
    async def session(self, *, capture=True):
        """Enter and exit Execution in the same ContextVar context."""
        if self._started:
            raise RuntimeError("use a fresh SinkC fixture for each session")
        self._started = True
        self._coverage = CoverageSampler(capture=capture)
        backend = XCommClockBackend(self._clock)
        primary = None
        try:
            async with Execution(backend, drivers=[self._driver], monitors=[self._monitor]):
                self._active = True
                yield self
                if self._failure is not None and self._failure is not self._body_failure:
                    raise self._failure
                if self._body_failure is None and not self._finished:
                    self.finish()
        except BaseException as error:
            primary = error
            raise
        finally:
            try:
                backend.close()
            except BaseException as cleanup:
                if primary is None:
                    raise
                primary.add_note(f"SinkC backend cleanup also failed: {cleanup!r}")
            else:
                self._active = False
