"""Run MBIST leaf transactions through one Toffee Execution and one Agent."""

import asyncio
from contextlib import ExitStack, asynccontextmanager
from dataclasses import replace

from toffee import Agent, CombStable, Execution, FallingEdge, RisingEdge

from ..checker import LeafChecker, ObservationError
from ..transactions import (
    LeafInputs,
    LeafObservation,
    ObservationId,
    Phase,
    require_leaf_inputs,
)
from .backend import LeafClockBackend
from .bundle import L2SliceBundle
from .driver import LeafDriver, encode_inputs
from .monitor import LeafMonitor


class L2SliceEnv:
    """Stable typed transaction API for one L2Slice leaf environment.

    A call launches a complete immutable frame and returns only compared local
    response levels.  The public interface has no target-accept or hardware
    completion signal; ``finish`` settles the checker ledger and never advances
    the clock or manufactures a response.
    """

    def __init__(self, agent, clock, checker, variant: str):
        self._agent = agent
        self._clock = clock
        self._checker = checker
        self._variant = variant
        self._lock = asyncio.Lock()
        self._edge = 0
        self._occurrence = 0
        self._generation = 0
        self._reset = 0

    def _identity(self, phase: Phase) -> ObservationId:
        self._occurrence += 1
        return ObservationId(
            self._variant,
            self._generation,
            self._edge,
            phase,
            self._occurrence,
        )

    async def _receive(self, event, identity):
        transfer = await self._agent.recv("leaf")
        if transfer.event != event:
            raise ObservationError(
                f"{identity!r}: monitor returned the wrong stable event"
            )
        return transfer.value

    async def window(self, frame: LeafInputs) -> LeafObservation:
        """Launch one low-phase frame and compare its first stable response.

        This is a local observation, not target acceptance.  The clock is not
        advanced and no completion pulse is inferred.
        """
        async with self._lock:
            return await self._window(frame)

    async def _window(self, frame: LeafInputs) -> LeafObservation:
        driven = encode_inputs(frame)
        if frame.reset and not self._reset:
            self._generation += 1
        identity = self._identity(Phase.WINDOW)
        self._checker.expect(identity)
        try:
            async with asyncio.timeout(5):
                event = await self._agent.send(frame)
                sample = await self._receive(event, identity)
        except TimeoutError as error:
            raise ObservationError(
                f"{identity!r}: low-window sample timed out"
            ) from error
        observation = self._checker.observe(identity, driven, sample)
        self._reset = frame.reset
        return observation

    async def edge(self, frame: LeafInputs) -> LeafObservation:
        """Launch a frame, compare E-, advance one edge, then compare E+.

        Request emission is the driver write.  The returned levels are local
        responses; no target-accept event exists on this interface.
        """
        async with self._lock:
            driven = encode_inputs(frame)
            if frame.reset != self._reset:
                raise ValueError(
                    "change reset in a low window before requesting an edge"
                )
            self._edge += 1
            before_id = self._identity(Phase.BEFORE_EDGE)
            edge_id = self._identity(Phase.EDGE)
            self._checker.expect(before_id, edge_id)
            try:
                async with asyncio.timeout(5):
                    before_event = await self._agent.send(frame)
                    before = await self._receive(before_event, before_id)
                    self._checker.observe(before_id, driven, before)
                    await RisingEdge(self._clock)
                    after_event = await CombStable()
                    after = await self._receive(after_event, edge_id)
                    result = self._checker.observe(
                        edge_id, driven, after, before=before
                    )
                    await FallingEdge(self._clock)
            except TimeoutError as error:
                raise ObservationError(
                    f"{edge_id!r}: edge observation timed out"
                ) from error
            return result

    async def reset(
        self, idle: LeafInputs = LeafInputs()
    ) -> tuple[LeafObservation, LeafObservation]:
        """Compare assertion and release at clock low, with no interleaved operation."""
        idle = require_leaf_inputs(idle)
        asserted_frame = replace(idle, reset=1)
        released_frame = replace(idle, reset=0)
        async with self._lock:
            asserted = await self._window(asserted_frame)
            released = await self._window(released_frame)
        return asserted, released

    async def finish(self) -> None:
        """Settle the observation ledger without advancing the simulator.

        This checks that every scheduled comparison was discharged.  It is not
        a target-accept, response-delivery, or hardware-completion event.
        """
        async with self._lock:
            self._checker.finish()


@asynccontextmanager
async def open_environment(dut, *, variant: str, capture: bool):
    """Take over the bootstrapped native instance and release claims on exit."""
    bundle = L2SliceBundle(dut)
    with ExitStack() as resources:
        resources.callback(bundle.release)
        bundle.claim("clock-backend", ("clock",))
        clock = dut.GetXClock()
        backend = LeafClockBackend(clock)
        resources.callback(backend.close)
        agent = Agent(
            "mbist-leaf",
            driver=LeafDriver(bundle),
            monitors={"leaf": LeafMonitor(bundle)},
        )
        checker = LeafChecker(capture=capture)
        async with Execution(backend, agents=[agent]):
            yield L2SliceEnv(agent, clock, checker, variant)


__all__ = ["L2SliceEnv", "open_environment"]
