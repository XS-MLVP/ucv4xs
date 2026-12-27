"""Compose the Toffee environment on the registered Picker DUT."""

from contextlib import AsyncExitStack

from toffee import Bundle, Execution, Scoreboard

from suites.cache.l2.testbenches.stash_prefetcher.checker import LeafChecker
from suites.cache.l2.testbenches.stash_prefetcher.coverage import Coverage
from .agent import StashPrefetchAgent
from .backend import PickerClockBackend
from .bundle import PORTS, PortMap
from .driver import PinDriver
from .monitor import LeafMonitor


def bind_ports(dut):
    """Validate exported pins and bind their logical names in Toffee."""
    return PortMap(
        dut,
        bind=lambda: Bundle.bind(
            dut,
            {alias: descriptor.physical for alias, descriptor in PORTS.items()},
            path="stash_prefetcher",
        ),
    )


def bind_driver(dut):
    """Only the Driver claims transaction and reset signals from the Bundle."""
    ports = bind_ports(dut)
    return ports, PinDriver(ports, dut.GetXClock())


class StashPrefetchEnvironment:
    """Own one native backend, Agent, Driver, Monitor and Scoreboard."""

    def __init__(self, dut, *, capture=True, deasserted_start=False):
        self._dut = dut
        self._capture = capture
        self._deasserted_start = deasserted_start
        self._stack = None
        self._backend = None
        self._agent = None

    async def __aenter__(self):
        if self._stack is not None:
            raise RuntimeError("environment is already entered")
        stack = AsyncExitStack()
        backend = PickerClockBackend(self._dut.GetXClock())
        self._backend = backend
        self._stack = stack
        try:
            # Exit order is Scoreboard, Execution/Agent components, Backend.
            stack.callback(backend.close)
            ports, driver = bind_driver(self._dut)
            monitor = LeafMonitor(ports)
            coverage = Coverage(capture=self._capture)
            scoreboard = Scoreboard("stash_prefetcher.leaf")
            checker = LeafChecker(scoreboard, coverage)
            agent = StashPrefetchAgent(driver, monitor, checker)
            await stack.enter_async_context(Execution(backend, agents=(agent,)))
            await stack.enter_async_context(scoreboard)
            await agent.reset(deasserted_start=self._deasserted_start)
            self._agent = agent
            return agent
        except BaseException:
            await stack.aclose()
            self._stack = None
            self._backend = None
            raise

    async def __aexit__(self, exc_type, exc, traceback):
        stack, self._stack = self._stack, None
        self._backend = None
        self._agent = None
        if stack is None:
            return False
        return await stack.aclose()


def environment(dut, *, capture=True, deasserted_start=False):
    """Create one environment context for a fresh native DUT."""
    return StashPrefetchEnvironment(
        dut, capture=capture, deasserted_start=deasserted_start,
    )
