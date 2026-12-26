"""Single-owner cycle driver for the LoadUnitS1 input interface.

LoadUnitS1 has no ready handshake: every rising edge consumes all current
inputs.  This driver owns every non-clock input pin through the channel
Bundles, rejects incomplete or out-of-range input maps, and advances exactly
one cycle per send().  The clock pin itself is registered with the native
XClock and driven only by the XCommClockBackend; the driver never steps the
DUT directly.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from toffee import ClockCycles, CombStable, SignalDriver


class InputShapeError(ValueError):
    """Raised when a cycle input map is missing, extra, or out of range."""


class LoadUnitS1InputDriver(SignalDriver[Mapping[str, int]]):
    """Own all input ports and drive one full cycle per send()."""

    def __init__(self, dut: Any, bundles: Any) -> None:
        self.dut = dut
        self.bundles = bundles
        self._clock = dut.clock
        input_ports: list[str] = []
        port_width: dict[str, int] = {}
        for channel in bundles.channels:
            if channel == "clock":
                continue
            if bundles.direction(channel) != "in":
                continue
            for spec in bundles.specs(channel):
                input_ports.append(spec.port)
                port_width[spec.port] = spec.width
        self._input_ports = tuple(input_ports)
        self._port_width = port_width
        signals = tuple(getattr(dut, port) for port in self._input_ports)
        super().__init__(signals, name="loadunits1.input_driver")
        # The generated wrapper defaults input pins to WriteOnRise, which
        # applies a written value at the rising edge after register sampling
        # and creates a one-cycle skew between combinational and registered
        # outputs (observed in diagnostic run results/20261226T050419Z-86598f66).
        # Immediate writes make one cycle: drive -> CombStable -> rising edge.
        for signal in self._driven_signals:
            setter = getattr(signal, "AsImmWrite", None)
            if callable(setter):
                setter()

    def _validate(self, values: Mapping[str, int]) -> None:
        if not isinstance(values, Mapping):
            raise InputShapeError(
                "cycle inputs must be a mapping of port name to integer"
            )
        required = set(self._input_ports)
        provided = set(values)
        missing = sorted(required - provided)
        extra = sorted(provided - required)
        if missing or extra:
            raise InputShapeError(
                f"cycle input shape mismatch: missing={missing}, extra={extra}"
            )
        for port in self._input_ports:
            value = values[port]
            if isinstance(value, bool):
                value = int(value)
            if not isinstance(value, int):
                raise InputShapeError(
                    f"input {port!r} must be an integer, got {type(value).__name__}"
                )
            width = self._port_width[port]
            if value < 0 or value >= (1 << width):
                raise InputShapeError(
                    f"input {port!r} value {value} does not fit {width} bit(s)"
                )

    async def drive_inputs(self, values: Mapping[str, int]) -> None:
        """Validate and write all input channels, then settle combinational logic."""

        self._validate(values)
        for channel in self.bundles.channels:
            if channel == "clock" or self.bundles.direction(channel) != "in":
                continue
            ports = self.bundles.ports(channel)
            self.bundles[channel].drive(
                {port: int(values[port]) for port in ports}
            )
        await CombStable()

    async def send(self, values: Mapping[str, int]):
        """Drive one cycle's complete inputs and await the consuming edge."""

        await self.drive_inputs(values)
        return await ClockCycles(self._clock, 1)
