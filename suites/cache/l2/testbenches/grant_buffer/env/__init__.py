"""Native GrantBuffer setup and the transaction environment lifecycle."""

from __future__ import annotations

from typing import TYPE_CHECKING

from toffee import Agent, Execution, RisingEdge, SamplingMonitor

from suites.cache.l2.testbenches.grant_buffer.checker import GrantBufferChecker

from .agent import GrantBufferAgent
from .backend import GrantBufferClockBackend
from .bundle import GrantBufferBundle
from .driver import GrantBufferDriver
from .monitor import GrantBufferMonitor

if TYPE_CHECKING:
    from suites.cache.l2.dut.grant_buffer import DUTGrantBufferDut


def drive_idle_inputs(dut: DUTGrantBufferDut) -> None:
    """Drive the public data and control inputs to idle before clocking."""
    ports = dut.GetXPort()
    for name in ports.GetKeys():
        if name.startswith("io_"):
            pin = ports[name]
            if pin.IsInIO():
                pin.ImmSet(0)


def reset_dut(dut: DUTGrantBufferDut) -> None:
    """Reset a registered DUT with its clock bound, before starting Execution."""
    drive_idle_inputs(dut)
    dut.reset.ImmSet(1)
    dut.Step(2)
    dut.reset.ImmSet(0)
    dut.Step(1)


class GrantBufferEnvironment:
    """Own the assembled agent and its single Toffee Execution lifecycle."""

    def __init__(self, dut: DUTGrantBufferDut, *, capture: bool = True):
        bundle = GrantBufferBundle(dut)
        driver = GrantBufferDriver(bundle)
        monitor = GrantBufferMonitor(bundle)
        checker = GrantBufferChecker()
        # The agent takes the pre-edge snapshot. This monitor takes the
        # settled slot snapshot after that same edge.
        settled_slots = SamplingMonitor(
            RisingEdge(dut.clock), capture=lambda _event: monitor.slots(),
        )
        backend = GrantBufferClockBackend(dut.GetXClock())
        self._agent = GrantBufferAgent(
            driver, monitor, checker, settled_slots, capture=capture,
        )
        observer = Agent("grant_buffer", monitors={"slots": settled_slots})
        self._execution = Execution(backend, agents=[observer])

    async def __aenter__(self) -> GrantBufferAgent:
        await self._execution.__aenter__()
        return self._agent

    async def __aexit__(self, exc_type, exc_value, traceback):
        return await self._execution.__aexit__(exc_type, exc_value, traceback)
