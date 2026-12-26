"""Cycle-level input drivers for the LoadQueueReplay environment.

The DUT has no enqueue ready handshake and exposes 414 scalar input ports.
`LqrCycleDriver` owns every non-reset input port through one Toffee
`SyncSingleCycleDriver` and drives one complete input state per clock cycle.
`LqrResetDriver` exclusively owns the asynchronous active-high `reset` port.
Both drivers claim their signals through Toffee's Reactor, so a second driver
claiming the same port fails with a claim conflict instead of silently
overwriting it.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import SignalDriver, SyncSingleCycleDriver, as_xdata

from .bundle import driver_port_specs


class LqrCycleDriver(SyncSingleCycleDriver):
    """Drive one complete cycle-accurate input state per clock.

    The request is a mapping from every driver-owned port name to an integer
    value. Missing or extra keys and out-of-range values are rejected before any
    pin is written; no field is silently zero-filled.
    """

    def __init__(self, clock: Any, bits: Any, *, name: str = "lqr_cycle_driver"):
        self.port_widths = {spec.port: spec.width for spec in driver_port_specs()}
        if not self.port_widths:
            raise ValueError("cycle driver has no input ports")
        self.idle = {port: 0 for port in self.port_widths}
        super().__init__(clock, bits, idle=self.idle, name=name)

    def normalize_state(self, state: Mapping[str, Any]) -> dict[str, int]:
        if not isinstance(state, Mapping):
            raise TypeError("cycle driver state must be a mapping")
        missing = sorted(set(self.port_widths) - set(state))
        extra = sorted(set(state) - set(self.port_widths))
        if missing or extra:
            raise ValueError(
                f"cycle driver state shape mismatch: missing={missing}, extra={extra}"
            )
        normalized: dict[str, int] = {}
        for port, width in self.port_widths.items():
            value = state[port]
            if isinstance(value, bool):
                value = int(value)
            if not isinstance(value, int):
                raise TypeError(f"cycle driver value for {port!r} must be int")
            if value < 0 or value >= (1 << width):
                raise ValueError(
                    f"cycle driver value for {port!r} out of range: "
                    f"value={value}, width={width}"
                )
            normalized[port] = value
        return normalized

    async def send(self, state: Mapping[str, Any]):
        return await super().send(self.normalize_state(state))


class LqrResetDriver(SignalDriver):
    """Exclusively own and write the asynchronous active-high reset pin."""

    def __init__(self, reset: Any, *, name: str = "lqr_reset_driver"):
        super().__init__([reset], name=name)
        self.reset = as_xdata(reset)

    def set_level(self, level: int) -> None:
        if level not in (0, 1):
            raise ValueError(f"reset level must be 0 or 1, got {level!r}")
        self.reset.Set(int(level))

    async def send(self, level: int = 0):
        self.set_level(level)
