"""Drivers that own slice2 input pins for each transaction channel."""

from __future__ import annotations

from toffee import (
    AsyncDriver,
    AsyncSingleCycleDriver,
    Bundle,
    ClockCycles,
    drive_ready_valid,
)

from suites.cache.l2.testbenches.slice2.transactions import ARequest, BoreRequest, ResetPulse


class ResetDriver(AsyncDriver[ResetPulse, None]):
    """Drive one bounded active-high asynchronous reset pulse."""

    def __init__(self, clock: object, reset: object) -> None:
        self.clock = clock
        self.reset = reset
        super().__init__((reset,), name="slice2-reset")

    async def _drive_one(self, request: ResetPulse):
        self.reset.value = 1
        try:
            return await ClockCycles(self.clock, request.cycles)
        finally:
            self.reset.value = 0


class ARequestDriver(AsyncDriver[ARequest, None]):
    """Hold an A request stable until valid&&ready accepts it."""

    def __init__(self, clock: object, valid: object, ready: object, bits: Bundle) -> None:
        self.clock = clock
        self.valid = valid
        self.ready = ready
        self.bits = bits
        super().__init__((valid, *bits.values()), name="slice2-a-request")

    async def _drive_one(self, request: ARequest):
        return await drive_ready_valid(
            self.clock,
            self.valid,
            self.ready,
            lambda: self.bits.drive(request.bits()),
            bits=self.bits,
        )


class BoreRequestDriver(AsyncDriver[BoreRequest, None]):
    """Drive a bore request and hold it until the DUT acknowledges it."""

    def __init__(self, clock: object, req: object, ack: object, bits: Bundle) -> None:
        self.clock = clock
        self.req = req
        self.ack = ack
        self.bits = bits
        super().__init__((req, *bits.values()), name="slice2-bore-request")

    async def _drive_one(self, request: BoreRequest):
        return await drive_ready_valid(
            self.clock,
            self.req,
            self.ack,
            lambda: self.bits.drive(request.bits()),
            bits=self.bits,
        )


def ready_level_driver(clock: object, ready_pin: object, name: str):
    """Keep one DUT ready input asserted while the Execution is active."""
    return AsyncSingleCycleDriver(
        clock,
        ready_pin,
        idle=1,
        name=f"slice2-{name}-ready",
    )
