#coding=utf8
"""Clock-driven port drivers for the GPAMem transaction environment.

The GPAMem interface has no ready/valid handshake.  A write or read request
exists as a one-cycle level assertion on a disjoint set of input pins.  Two
toffee.AsyncSingleCycleDriver subclasses own those disjoint pin sets so a
write and a read can be launched in the same cycle without either driver
touching the other's pins.  A small toffee.SignalDriver owns the
asynchronous, active-high reset level.

Ownership, width and direction were already proved by env.bundle; these
drivers only encode a validated transaction into the exact four-pin mapping
that their Bundle node requires.  No pin outside the driver's declared set is
driven and every idle value is an explicit zero, never a default-filled
mapping.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from toffee import AsyncSingleCycleDriver, Bundle, ClockCycles, SignalDriver

from .bundle import (
    GPAMemBundle,
    READ_PINS,
    WRITE_PINS,
)
from .transactions import ReadRequest, WriteRequest


# ---------------------------------------------------------------------------
# Signal writing helper.  XData exposes Set(); plain fakes expose .value.
# ---------------------------------------------------------------------------

def _write_signal(signal: Any, value: int, path: str) -> None:
    """Drive one already validated input signal to a known scalar value."""

    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int):
        raise TypeError(f"{path} drive value must be an integer")
    setter = getattr(signal, "Set", None)
    if callable(setter):
        setter(value)
        return
    if hasattr(signal, "value"):
        signal.value = value
        return
    raise TypeError(f"{path} does not expose Set() or value")


def _idle_mapping(names) -> dict[str, int]:
    return {name: 0 for name in names}


class GPAMemWriteDriver(AsyncSingleCycleDriver):
    """Drive the four gpAddrMem write pins for exactly one accepted cycle.

    send(request) returns the acceptance handle.  The pins are returned to an
    explicit zero idle value in the driver's finally path, so an accepted write
    is a single-cycle pulse and the following sample cannot accidentally repeat
    it.  Acceptance is not a commit; the environment's ledger records the T+1
    commit obligation separately.
    """

    PINS = WRITE_PINS

    def __init__(self, clock: Any, bundle: GPAMemBundle, *, capacity: int = 64) -> None:
        # Keep the same owned signal objects the one-cycle path uses.  The
        # level helpers below must never create a second owner of these pins.
        self._signals = {name: bundle[name] for name in self.PINS}
        bits = Bundle(
            {name: self._signals[name] for name in self.PINS},
            path="gpamem.write",
        )
        super().__init__(
            clock,
            bits,
            idle=_idle_mapping(self.PINS),
            encoder=self._encode,
            name="gpamem.write_driver",
            capacity=capacity,
        )

    @staticmethod
    def _encode(request: WriteRequest) -> Mapping[str, int]:
        if not isinstance(request, WriteRequest):
            raise TypeError("GPAMemWriteDriver only accepts WriteRequest")
        return {
            "io_fromIFU_gpAddrMem_wen": 1,
            "io_fromIFU_gpAddrMem_waddr": request.addr,
            "io_fromIFU_gpAddrMem_wdata_gpaddr": request.data,
            "io_fromIFU_gpAddrMem_wdata_isForVSnonLeafPTE": request.flag,
        }

    def drive_level(self, request: WriteRequest) -> None:
        """Drive the encoded write pins as a held level, not a one-shot pulse.

        This is used only for the reset-window scenarios where the producer
        keeps wen/waddr/wdata stable across more than one sampled edge.  Every
        sampled edge still needs its own offered ledger record; the level
        helper only owns the physical pins.
        """
        if not isinstance(request, WriteRequest):
            raise TypeError("GPAMemWriteDriver.drive_level expects WriteRequest")
        values = self._encode(request)
        for name in self.PINS:
            _write_signal(self._signals[name], values[name], name)

    def clear_level(self) -> None:
        """Return the four held write pins to their explicit zero level."""
        for name in self.PINS:
            _write_signal(self._signals[name], 0, name)


class GPAMemReadDriver(AsyncSingleCycleDriver):
    """Drive the four exception-read pins for exactly one accepted cycle.

    A read has no response-valid pin.  The response is the real
    io_exceptionReadData_* value sampled at the next rising edge; that is owned
    by the monitor/checker, not by this driver.
    """

    PINS = READ_PINS

    def __init__(self, clock: Any, bundle: GPAMemBundle, *, capacity: int = 64) -> None:
        bits = Bundle(
            {name: bundle[name] for name in self.PINS},
            path="gpamem.read",
        )
        super().__init__(
            clock,
            bits,
            idle=_idle_mapping(self.PINS),
            encoder=self._encode,
            name="gpamem.read_driver",
            capacity=capacity,
        )

    @staticmethod
    def _encode(request: ReadRequest) -> Mapping[str, int]:
        if not isinstance(request, ReadRequest):
            raise TypeError("GPAMemReadDriver only accepts ReadRequest")
        return {
            "io_exceptionReadAddr_valid": 1,
            "io_exceptionReadAddr_bits_ftqPtr_value": request.ptr,
            "io_exceptionReadAddr_bits_ftqOffset": request.offset,
            "io_exceptionReadAddr_bits_isRVC": request.is_rvc,
        }


@dataclass(frozen=True)
class ResetRequest:
    """One reset-level request held for a bounded number of clock cycles."""

    value: int
    cycles: int = 1

    def __post_init__(self) -> None:
        if isinstance(self.value, bool):
            object.__setattr__(self, "value", int(self.value))
        if self.value not in (0, 1):
            raise ValueError("reset value must be 0 or 1")
        if not isinstance(self.cycles, int) or isinstance(self.cycles, bool):
            raise TypeError("reset cycles must be an integer")
        if self.cycles < 1:
            raise ValueError("reset must be held across at least one rising edge")


class GPAMemResetController(SignalDriver):
    """Own the active-high asynchronous reset input.

    hold(value, cycles) drives the level and waits for the requested number of
    rising edges.  A reset pulse must span at least one rising edge because the
    monitor can only observe the level at a sampled edge; a narrower pulse is
    intentionally not representable at this layer rather than silently guessed.
    """

    def __init__(self, clock: Any, signal: Any, *, name: str = "environment.reset") -> None:
        super().__init__((signal,), name=name)
        self.clock = clock
        self.signal = signal

    def send(self, request: ResetRequest):
        if not isinstance(request, ResetRequest):
            raise TypeError("GPAMemResetController only accepts ResetRequest")
        return self.hold(request.value, request.cycles)

    def drive(self, value: int) -> None:
        if isinstance(value, bool):
            value = int(value)
        if value not in (0, 1):
            raise ValueError("reset value must be 0 or 1")
        _write_signal(self.signal, value, self.name)

    async def hold(self, value: int, cycles: int = 1):
        if not isinstance(cycles, int) or isinstance(cycles, bool):
            raise TypeError("reset cycles must be an integer")
        if cycles < 1:
            raise ValueError("reset must be held across at least one rising edge")
        self.drive(value)
        return await ClockCycles(self.clock, cycles)


__all__ = [
    "GPAMemWriteDriver",
    "GPAMemReadDriver",
    "GPAMemResetController",
    "ResetRequest",
]
