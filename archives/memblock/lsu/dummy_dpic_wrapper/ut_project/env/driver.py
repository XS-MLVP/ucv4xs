"""Toffee drivers that own the DUT input ports."""

from __future__ import annotations

from toffee import SignalDriver, SyncSingleCycleDriver
from toffee.signals import write_signal

from transactions import LrScRequest

REQUEST_PORT_NAMES = (
    "io_valid",
    "io_bits_valid",
    "io_bits_success",
    "io_bits_coreid",
)
IDLE_REQUEST = {name: 0 for name in REQUEST_PORT_NAMES}


class LrScRequestDriver(SyncSingleCycleDriver[LrScRequest]):
    """Single driver for the request ports; drives one cycle then restores idle."""

    def __init__(self, clock, request_bundle):
        super().__init__(
            clock,
            request_bundle,
            idle=dict(IDLE_REQUEST),
            name="lrsc_request_driver",
            encoder=lambda request: request.pin_values(),
        )

    async def __aenter__(self):
        await super().__aenter__()
        try:
            # Establish the declared idle state through the owning driver.
            self.bits.drive(self.idle)
        except BaseException:
            self.close()
            raise
        return self


class ResetDriver(SignalDriver[int]):
    """Single owner for reset level; setting it does not advance the clock."""

    def __init__(self, signal):
        super().__init__([signal], name="lrsc_reset_driver")
        self._signal = signal
        self._level = 0

    @property
    def level(self) -> int:
        return self._level

    def set(self, level) -> int:
        if isinstance(level, bool):
            value = int(level)
        elif isinstance(level, int) and level in (0, 1):
            value = level
        else:
            raise ValueError(f"reset must be 0/1, got {level!r}")
        write_signal(self._signal, value, "reset")
        self._level = value
        return value

    async def __aenter__(self):
        await super().__aenter__()
        try:
            self.set(0)
        except BaseException:
            self.close()
            raise
        return self

    async def send(self, level) -> int:
        return self.set(level)
