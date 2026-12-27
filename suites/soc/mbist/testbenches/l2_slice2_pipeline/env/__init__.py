"""Toffee execution for the fixture-owned L2Slice_2 clock."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

from toffee import Agent, Execution, RisingEdge, SamplingMonitor, Scoreboard

from suites.soc.mbist.testbenches.l2_slice2_pipeline.coverage.l2_slice2_pipeline import L2SliceCoverage
from .agent import L2SliceAgent
from .backend import SliceClockBackend
from .bundle import bind_ports, clock_pin
from .driver import InputDriver
from .monitor import WindowMonitor

if TYPE_CHECKING:
    from suites.soc.mbist.dut.l2_slice2_pipeline import DUTL2Slice_2Dut

__all__ = ["L2SliceAgent", "open_agent", "open_environment"]

_active_duts: set[DUTL2Slice_2Dut] = set()


class _NativeEnvironment:
    def __init__(
        self,
        dut: DUTL2Slice_2Dut,
        drivers: Iterable,
        agents: Iterable[Agent],
    ) -> None:
        self._dut = dut
        self._drivers = drivers
        self._agents = agents
        self._execution: Execution | None = None

    async def __aenter__(self) -> Execution:
        if self._execution is not None:
            raise RuntimeError("An L2Slice_2 environment can only be entered once")
        if self._dut in _active_duts:
            raise RuntimeError("An L2Slice_2 execution is already active for this DUT")

        _active_duts.add(self._dut)
        try:
            backend = SliceClockBackend(self._dut.GetXClock())
            inputs = [Agent(f"input_{i}", driver=driver) for i, driver in enumerate(self._drivers)]
            execution = Execution(backend, agents=[*inputs, *self._agents])
            self._execution = execution
            return await execution.__aenter__()
        except BaseException:
            _active_duts.remove(self._dut)
            raise

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        assert self._execution is not None
        try:
            await self._execution.__aexit__(exc_type, exc, traceback)
        finally:
            _active_duts.remove(self._dut)


def open_environment(
    dut: DUTL2Slice_2Dut, *, drivers: Iterable = (), agents: Iterable[Agent] = (),
) -> _NativeEnvironment:
    """Borrow a registered, reset native_dut for one Toffee execution.

    Use inside the fixture lifetime. The fixture initialized the native
    `clock` pin. The DUT samples on its rising edge. While the context is
    open, advance that clock through Toffee triggers and components.

    Execution's context closes its components and backend before the fixture
    calls Finish. Setup, body and shutdown errors propagate to the caller.
    The fixture retains ownership of the native DUT throughout.
    """
    return _NativeEnvironment(dut, drivers, agents)


@asynccontextmanager
async def open_agent(
    dut: DUTL2Slice_2Dut, *, functional_coverage: bool,
) -> AsyncIterator[L2SliceAgent]:
    """Assemble the one native environment without owning native Finish."""
    bundle = bind_ports(dut)
    drivers = {
        owner: InputDriver(bundle, owner) for owner in ("parent", "child0", "child1", "reset")
    }
    monitor = WindowMonitor(bundle, dut.GetXClock())
    rising = SamplingMonitor(RisingEdge(clock_pin(bundle)), capture=monitor.capture_post)
    observations = Agent("L2Slice_2", monitors={"post": rising})
    async with open_environment(dut, drivers=drivers.values(), agents=[observations]):
        coverage = L2SliceCoverage() if functional_coverage else None
        scoreboard = Scoreboard("L2Slice_2 known-value windows")
        agent = L2SliceAgent(drivers, monitor, observations, scoreboard, coverage)
        yield agent
        if not agent.failed:
            agent.finish()
