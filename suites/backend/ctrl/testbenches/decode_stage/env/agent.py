"""Transaction agent that assembles the DecodeStage environment components."""

from __future__ import annotations

import asyncio
import importlib.util
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

from toffee import ClockCycles, Execution

from .bundle import DecodeStageBundles, PortOwnership
from .checker import CheckerReport, DecodeChecker
from .driver import ControlDriver, CsrDriver, MopOffer, RenameDriver, StallDriver, UpstreamDriver
from .monitor import DecodeMonitor, DecodeSnapshot
from .transactions import ControlState, CsrConfig, MopIdentity, MopRequest, StallReasons


class AgentError(RuntimeError):
    """A transaction could not be completed within its bounded budget."""


def _load_coverage_groups(dut):
    path = Path(__file__).resolve().parent.parent / "coverage.py"
    spec = importlib.util.spec_from_file_location("decodestage_coverage", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.build_coverage_groups(dut)


@dataclass(frozen=True)
class MopAcceptance:
    """Result of emitting one mop request.

    ``offer`` is the emission intent.  ``accepted`` is only true when the driver
    observed a rising edge with ``valid & ready`` both high; ``accept_tick``
    binds that acceptance event.  ``snapshots`` are the same-edge samples taken
    while draining the monitor after acceptance and are not used to build the
    acceptance expected value.  ``identity`` is the stimulus-side ``MopIdentity``
    recorded for this accepted mop; it is derived from the offered request, never
    from an output slot.
    """

    channel: int
    offer: MopOffer
    accepted: bool
    accept_tick: int
    event: object
    snapshots: Tuple[DecodeSnapshot, ...]
    identity: MopIdentity

    @property
    def request(self):
        return self.offer.request


@dataclass(frozen=True)
class DecodeResponse:
    """One observed egress uop, identified by its physical slot only."""

    slot: int
    snapshot: DecodeSnapshot

    @property
    def valid(self) -> int:
        return self.snapshot.uop_valid[self.slot]

    @property
    def ready(self) -> int:
        return self.snapshot.uop_ready[self.slot]

    @property
    def fired(self) -> bool:
        return bool(self.valid and self.ready)

    @property
    def payload(self):
        return self.snapshot.uop_payload[self.slot]


class DecodeStageAgent:
    """Own the unique drivers, monitor and checker for one DecodeStage instance."""

    def __init__(self, dut, ownership: Optional[PortOwnership] = None) -> None:
        self.dut = dut
        self.bundles = DecodeStageBundles(dut, ownership)
        self.clock = dut.GetXClock()
        self.upstream = UpstreamDriver(self.clock, self.bundles)
        self.rename = RenameDriver(self.clock, self.bundles)
        self.control = ControlDriver(self.clock, self.bundles)
        self.csr = CsrDriver(self.clock, self.bundles)
        self.stall = StallDriver(self.clock, self.bundles) if self.bundles.stall_in is not None else None
        self.monitor = DecodeMonitor(self.clock, self.bundles)
        self.checker = DecodeChecker()
        self._execution: Execution | None = None

    def build_execution(self, backend, *, coverage: bool = True) -> Execution:
        groups = _load_coverage_groups(self.dut) if coverage else ()
        drivers = [self.upstream, self.rename, self.control, self.csr]
        if self.stall is not None:
            drivers.append(self.stall)
        return Execution(
            backend,
            drivers=drivers,
            monitors=[self.monitor],
            coverage=groups,
        )

    async def _drain(self) -> Tuple[DecodeSnapshot, ...]:
        transfers = await self.monitor.drain()
        snapshots = tuple(transfer.value for transfer in transfers)
        for snapshot in snapshots:
            self.checker.observe(snapshot)
        return snapshots

    async def _await_with_timeout(self, awaitable, timeout_cycles: Optional[int], what: str):
        if timeout_cycles is None:
            return await awaitable
        work = asyncio.ensure_future(awaitable)
        deadline = asyncio.ensure_future(ClockCycles(self.clock, timeout_cycles))
        try:
            done, _ = await asyncio.wait(
                {work, deadline}, return_when=asyncio.FIRST_COMPLETED
            )
        finally:
            for task in (work, deadline):
                if not task.done():
                    task.cancel()
            await asyncio.gather(work, deadline, return_exceptions=True)
        if not work.done():
            raise AgentError(f"{what} did not complete within {timeout_cycles} cycles")
        if work.cancelled():
            raise AgentError(f"{what} was cancelled before completion")
        return work.result()

    async def offer(
        self,
        channel: int,
        request: MopRequest,
        *,
        timeout_cycles: Optional[int] = 64,
    ) -> MopAcceptance:
        offer = MopOffer(channel, request)
        event = await self._await_with_timeout(
            self.upstream.send(offer), timeout_cycles, f"mop{channel} acceptance"
        )
        self.checker.record_accept(offer, event)
        snapshots = await self._drain()
        return MopAcceptance(
            channel=channel,
            offer=offer,
            accepted=event is not None,
            accept_tick=int(getattr(event, "tick", -1)),
            event=event,
            snapshots=snapshots,
            identity=MopIdentity.from_request(channel, request),
        )

    async def cycle(self, cycles: int = 1) -> Tuple[DecodeSnapshot, ...]:
        if cycles <= 0:
            raise AgentError("cycle count must be positive")
        await ClockCycles(self.clock, cycles)
        return await self._drain()

    async def receive_uop(
        self,
        slot: int,
        *,
        timeout_cycles: int = 32,
    ) -> DecodeSnapshot:
        if not 0 <= slot < 8:
            raise AgentError(f"uop slot must be 0..7, got {slot}")
        for _ in range(timeout_cycles):
            for snapshot in await self.cycle(1):
                if snapshot.uop_valid[slot]:
                    return snapshot
        raise AgentError(
            f"uop slot {slot} produced no valid response within {timeout_cycles} cycles"
        )

    async def receive_response(
        self,
        slot: int,
        *,
        timeout_cycles: int = 32,
    ) -> DecodeResponse:
        """Read the first valid response on ``slot`` without matching an expected value."""
        snapshot = await self.receive_uop(slot, timeout_cycles=timeout_cycles)
        return DecodeResponse(slot=slot, snapshot=snapshot)

    async def set_control(self, state: ControlState):
        return await self.control.send(state)

    async def set_csr(self, config: CsrConfig):
        return await self.csr.send(config)

    async def set_stall(self, reasons: StallReasons):
        if self.stall is None:
            raise AgentError("stallReason ports are not present on this DecodeStage RTL")
        return await self.stall.send(reasons)

    async def set_rename_ready(self, mask: int):
        return await self.rename.send(mask)

    async def set_rename_ready_bit(self, slot: int, value: int):
        return await self.rename.set_bit(slot, value)

    async def reset(self, cycles: int = 2) -> Tuple[DecodeSnapshot, ...]:
        await self.set_control(ControlState(reset=1))
        snapshots = await self.cycle(cycles)
        await self.set_control(ControlState(reset=0))
        snapshots += await self.cycle(1)
        return snapshots

    async def finish(self, *, observe_cycles: int = 0) -> CheckerReport:
        """Close the observation window and report checker obligations.

        ``finish`` never resets the DUT, never supplies a missing response and
        never emits an unrequested transaction; it only drains the bounded
        ``observe_cycles`` window and returns the accumulated checker counts.
        """
        if observe_cycles:
            await self.cycle(observe_cycles)
        return self.checker.finish()
