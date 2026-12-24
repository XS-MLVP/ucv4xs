"""Input/clock driver for the SyncDataModuleTemplate UT environment.

The DUT has no ready/valid handshake, so Toffee's ready/valid ``Driver`` cannot
model its single-clock accept.  This custom driver is therefore the object that
owns the *only* clock advance (``dut.Step``) and writes every input leaf through
the validated :class:`env.bundle.DUTBundle`; no test or monitor calls ``Step``.
"""

from __future__ import annotations

from typing import Sequence

from .bundle import READ_PORTS, WRITE_PORT, DUTBundle


class Driver:
    """Apply one edge of read/write/reset inputs and advance the clock once."""

    def __init__(self, dut: object, bundle: DUTBundle) -> None:
        self.dut = dut
        self.bundle = bundle
        self.edges = 0
        # xspcomm only advances a clock pin that is registered with the backend
        # XClock.  Register it once here so the single advancer below actually
        # clocks the design instead of leaving it at its initial state.
        self.clock = dut.clock
        xclock = dut.GetXClock()
        if not xclock.HasClockPin(self.clock):
            xclock.AddPin(self.clock)

    def _signal(self, name: str):
        return getattr(self.dut, name)

    def set_reset(self, value: int) -> None:
        """Drive the asynchronous reset leaf (only this driver writes it)."""

        self._signal("reset").value = int(value)

    def apply(
        self,
        ren: Sequence[int],
        raddr: Sequence[int],
        wen: int,
        waddr: int,
        wdata: int,
    ) -> None:
        """Drive all read requests and the write request for the coming edge."""

        for spec, value in zip(READ_PORTS, ren):
            self._signal(spec.ren.name).value = int(value)
        for spec, value in zip(READ_PORTS, raddr):
            self._signal(spec.raddr.name).value = int(value)
        self._signal(WRITE_PORT.wen.name).value = int(wen)
        self._signal(WRITE_PORT.waddr.name).value = int(waddr)
        self._signal(WRITE_PORT.wdata.name).value = int(wdata)

    def advance(self) -> None:
        """Advance exactly one rising edge; the environment's single advancer."""

        self.dut.Step(1)
        self.edges += 1
