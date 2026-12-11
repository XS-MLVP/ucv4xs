"""Compose the Toffee environment on the registered Picker DUT."""

from contextlib import asynccontextmanager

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
    return PortMap(dut, bind=lambda: Bundle.bind(
        dut, {alias: pin.physical for alias, pin in PORTS.items()},
        path="stash_prefetcher",
    ))


def bind_driver(dut):
    """Only the Driver claims transaction and reset signals from the Bundle."""
    ports = bind_ports(dut)
    return ports, PinDriver(ports, dut.GetXClock())


@asynccontextmanager
async def environment(dut, *, capture=True, deasserted_start=False):
    ports, driver = bind_driver(dut)
    monitor = LeafMonitor(ports)
    coverage = Coverage(capture=capture)
    scoreboard = Scoreboard("stash_prefetcher.leaf")
    checker = LeafChecker(scoreboard, coverage)
    clock = dut.GetXClock()
    agent = StashPrefetchAgent(driver, monitor, checker)
    backend = PickerClockBackend(clock)
    try:
        # Execution enters and closes the Agent, its Driver and its Monitor.
        async with Execution(backend, agents=(agent,)):
            async with scoreboard:
                await agent.reset(deasserted_start=deasserted_start)
                yield agent
    finally:
        backend.close()
