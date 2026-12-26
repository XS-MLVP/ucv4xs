"""Toffee drivers for the LoadQueueRAW input channels.

Every driver owns one input-only bundle owner from `env.bundle.BundleSet`
(unique claim), is managed by the single `Execution`, and drives pins only
through the bound `Bundle`.  Drivers wait on explicit clock triggers; no
project code calls `dut.Step`.

* `SingleCycleInputDriver` drives Valid-only one-cycle events (storeIn,
  redirect) at the falling-stable phase and returns the rising sampling edge.
* `PersistentInputDriver` updates a persistent input (stAddrReadySqPtr) and
  leaves it applied.
* `ResetDriver` holds reset high for a requested number of rising edges, then
  deasserts it at a falling edge.
* `QueryHandshakeDriver` uses Toffee's `drive_ready_valid` helper to hold
  query valid/payload/revoke sideband until `ready` is sampled high at
  DriveStable, then returns the accepting rising edge.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from toffee import ClockCycles, FallingEdge, RisingEdge, SyncDriver, drive_ready_valid
from toffee.events import XEvent
from toffee.signals import as_xdata

from transactions import QueryRevokePulse

from .bundle import BundleSet


class BoundInputDriver(SyncDriver[Any]):
    """Base for a single-owner input driver bound through BundleSet."""

    def __init__(
        self,
        clock: Any,
        bound: BundleSet,
        owner: str,
        idle: Mapping[str, Any],
        *,
        name: str,
    ) -> None:
        self.clock = as_xdata(clock)
        self.bound = bound
        self.owner = owner
        self.idle = dict(idle)
        bound.claim_driver(owner)
        signals = [signal for _, signal in bound[owner].leaves()]
        super().__init__(signals, name=name)

    def close(self) -> None:
        try:
            super().close()
        finally:
            self.bound.release_driver(self.owner)


class SingleCycleInputDriver(BoundInputDriver):
    """Drive a Valid-only one-cycle input event at the falling-stable phase."""

    async def _drive_one(self, request: Mapping[str, Any]) -> XEvent:
        await FallingEdge(self.clock)
        self.bound.drive(self.owner, request)
        try:
            return await RisingEdge(self.clock)
        finally:
            self.bound.drive(self.owner, self.idle)


class PersistentInputDriver(BoundInputDriver):
    """Apply a persistent input value and leave it in effect."""

    async def _drive_one(self, request: Mapping[str, Any]) -> XEvent:
        await FallingEdge(self.clock)
        self.bound.drive(self.owner, request)
        return await RisingEdge(self.clock)


class ResetDriver(BoundInputDriver):
    """Hold reset high for `cycles` rising edges, then release at a falling edge."""

    async def _drive_one(self, cycles: int) -> XEvent:
        if type(cycles) is not int or cycles <= 0:
            raise ValueError(f"reset cycles must be a positive int, got {cycles!r}")
        await FallingEdge(self.clock)
        self.bound.drive(self.owner, {"reset": 1})
        try:
            await ClockCycles(self.clock, cycles)
            await FallingEdge(self.clock)
        finally:
            self.bound.drive(self.owner, {"reset": 0})
        return await RisingEdge(self.clock)


class QueryHandshakeDriver(BoundInputDriver):
    """Drive one query handshake on a lane, holding payload until accepted."""

    def __init__(
        self,
        clock: Any,
        bound: BundleSet,
        lane: int,
        idle: Mapping[str, Any],
    ) -> None:
        self.lane = lane
        self.valid = bound[f"query_{lane}_in"]["req_valid"]
        self.ready = bound[f"query_{lane}_out"]["req_ready"]
        self.req_bits = bound[f"query_{lane}_in"]["req_bits"]
        self.revoke_last = bound[f"query_{lane}_in"]["revokeLastCycle"]
        self.revoke_last_last = bound[f"query_{lane}_in"]["revokeLastLastCycle"]
        super().__init__(
            clock,
            bound,
            f"query_{lane}_in",
            idle,
            name=f"query_lane_{lane}",
        )

    async def _drive_one(self, request: Mapping[str, Any] | QueryRevokePulse) -> XEvent:
        if isinstance(request, QueryRevokePulse):
            payload = dict(self.idle)
            payload["req_valid"] = 0
            payload["revokeLastCycle"] = request.revoke_last_cycle
            payload["revokeLastLastCycle"] = request.revoke_last_last_cycle
            await FallingEdge(self.clock)
            self.bound.drive(self.owner, payload)
            try:
                return await RisingEdge(self.clock)
            finally:
                self.bound.drive(self.owner, self.idle)
        payload = dict(request)
        payload["req_valid"] = 0  # drive_ready_valid asserts valid itself
        try:
            return await drive_ready_valid(
                self.clock,
                self.valid,
                self.ready,
                lambda: self.bound.drive(self.owner, payload),
                bits=(self.req_bits, self.revoke_last, self.revoke_last_last),
            )
        finally:
            self.bound.drive(self.owner, self.idle)
