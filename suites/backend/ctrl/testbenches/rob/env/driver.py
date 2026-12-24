"""Single-owner input driver for the Rob environment.

``RobDriver`` claims every exported input leaf exactly once through Toffee's
``SignalDriver`` ownership mechanism.  It never drives DUT outputs and never
advances the clock on its own; the surrounding ``Execution`` owns timing.
"""

from __future__ import annotations

from typing import Any

from toffee import ClockCycles, SignalDriver

from suites.backend.ctrl.testbenches.rob.env.bundle import INPUT
from suites.backend.ctrl.testbenches.rob.transactions import (
    CsrControl,
    EnqRequest,
    Redirect,
    TraceControl,
    WfiControl,
    Writeback,
)


def _idle_values(channel) -> dict[str, int]:
    return {port: 0 for port in channel.ports if port != "clock"}


class RobDriver(SignalDriver):
    """Owns all Rob input leaves and drives idle/request/writeback values."""

    def __init__(self, dut: Any, channels: dict[str, Any], clock: Any) -> None:
        self.dut = dut
        self.channels = channels
        self.clock = clock
        signals = []
        for channel in channels.values():
            if channel.direction != INPUT:
                continue
            for port in channel.ports:
                if port == "clock":
                    continue
                signals.append(getattr(dut, port))
        super().__init__(signals, name="rob_driver")

    def idle_all(self) -> None:
        for name, channel in self.channels.items():
            if channel.direction == INPUT and name != "clock":
                channel.drive(_idle_values(channel))

    def drive_reset(self, value: int) -> None:
        self.dut.reset.value = value

    def drive_enq(self, request: EnqRequest) -> None:
        channel = self.channels[f"enq_req_{request.lane}"]
        payload = _idle_values(channel)
        payload.update(request.port_values())
        channel.drive(payload)

    def idle_enq(self, lane: int) -> None:
        channel = self.channels[f"enq_req_{lane}"]
        channel.drive(_idle_values(channel))

    def drive_writeback(self, writeback: Writeback) -> None:
        channel = self.channels[f"writeback_{writeback.lane}"]
        payload = _idle_values(channel)
        payload.update(writeback.port_values())
        channel.drive(payload)

    def idle_writeback(self, lane: int) -> None:
        channel = self.channels[f"writeback_{lane}"]
        channel.drive(_idle_values(channel))

    def _drive_channel(self, name: str, values: dict[str, int]) -> None:
        channel = self.channels[name]
        payload = _idle_values(channel)
        payload.update(values)
        channel.drive(payload)

    def idle_channel(self, name: str) -> None:
        channel = self.channels[name]
        channel.drive(_idle_values(channel))

    def drive_redirect(self, redirect: Redirect) -> None:
        self._drive_channel("redirect", redirect.port_values())

    def idle_redirect(self) -> None:
        self.idle_channel("redirect")

    def drive_csr(self, control: CsrControl) -> None:
        self._drive_channel("csr_input", control.port_values())

    def idle_csr(self) -> None:
        self.idle_channel("csr_input")

    def drive_wfi(self, control: WfiControl) -> None:
        self._drive_channel("wfi_input", control.port_values())

    def idle_wfi(self) -> None:
        self.idle_channel("wfi_input")

    def drive_trace(self, control: TraceControl) -> None:
        self._drive_channel("trace_input", control.port_values())

    def idle_trace(self) -> None:
        self.idle_channel("trace_input")

    async def send(self, request: EnqRequest):
        self.drive_enq(request)
        try:
            return await ClockCycles(self.clock, 1)
        finally:
            self.idle_enq(request.lane)


__all__ = ["RobDriver"]
