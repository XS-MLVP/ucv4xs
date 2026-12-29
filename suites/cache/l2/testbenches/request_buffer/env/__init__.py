"""Native reset and transaction environment for RequestBuffer."""

from contextlib import AsyncExitStack
from weakref import WeakSet

from suites.cache.l2.dut.request_buffer import DUTRequestBufferDut
from toffee import Agent, Execution, RisingEdge, SamplingMonitor

from .backend import RequestBufferClockBackend


class RequestBufferEnvironment:
    """Own the input claim and the sole clock execution after native reset."""

    _active_duts = WeakSet()

    def __init__(self, dut, *, capture):
        self._dut = dut
        self._capture = capture
        self._resources = None

    async def __aenter__(self):
        from .agent import RequestBufferAgent

        dut = self._dut
        if dut in self._active_duts:
            raise RuntimeError("RequestBuffer DUT already has an active environment")

        resources = AsyncExitStack()
        self._active_duts.add(dut)
        resources.callback(self._active_duts.remove, dut)
        try:
            agent = RequestBufferAgent(dut, capture=self._capture)
            resources.callback(agent.driver.close)
            agent.monitor.stream = SamplingMonitor(
                RisingEdge(dut.clock), capture=agent.monitor.capture_settled
            )
            backend = RequestBufferClockBackend(dut.GetXClock())
            execution = Execution(backend, agents=[Agent("request_buffer", monitors={"cycle": agent.monitor.stream})])
            # Register shutdown before starting the monitor and clock pump.
            resources.push_async_exit(execution)
            await execution.__aenter__()
        except BaseException as error:
            await resources.__aexit__(type(error), error, error.__traceback__)
            raise

        self._resources = resources
        return agent

    async def __aexit__(self, exc_type, exc, traceback):
        resources = self._resources
        try:
            await resources.__aexit__(exc_type, exc, traceback)
        finally:
            self._resources = None


def reset_native_dut(dut: DUTRequestBufferDut) -> None:
    """Start a fresh DUT and leave it idle before handing off its clock."""
    ports = dut.GetXPort()
    if not dut.clock.IsInIO() or not dut.reset.IsInIO():
        raise ValueError("RequestBuffer requires clock and reset input pins")

    # Clear input payloads and sideband controls as well as their valid bits.
    # Immediate writes place these values on the pins before the first edge.
    for name in ports.GetKeys():
        pin = ports[name]
        if name != "reset" and pin.IsInIO():
            pin.ImmSet(0)

    dut.InitClock("clock")
    dut.reset.ImmSet(1)
    dut.Step(2)
    dut.reset.ImmSet(0)
    dut.Step(1)
