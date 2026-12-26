"""Single-owner input driver for LqMaskModule.

The driver claims the 11 data input leaves through Toffee's ``SignalDriver``
(unique-ownership claim enforced by the Execution reactor).  The clock pin is
owned by ``XCommClockBackend``; outputs are never driven by this driver.

Input timing: inputs are applied after a falling edge and held stable through
the next rising edge.  The native package's XData inputs default to rise
writes; the driver configures all claimed input leaves with ``AsImmWrite()``
before applying values so the driven values reach the DUT during the low
phase and are sampled at the next rising edge N.  Writes then become visible
at N+1 per the design specification; no extra implicit cycle is introduced.
"""

from __future__ import annotations

from typing import Tuple

from toffee import CombStable, FallingEdge, RisingEdge, SignalDriver

from transactions import CycleInput, TransactionError


class LqMaskDriver(SignalDriver):
    """Drive full legal CycleInput vectors onto the real DUT input ports."""

    def __init__(self, clock, ports) -> None:
        self.clock = clock
        self.ports = ports
        super().__init__(ports.input_signals(), name="lqmask_driver")
        self._immediate_configured = False
        self._phase = None  # None (unknown), "low" or "high" per tracking

    async def __aenter__(self):
        await super().__aenter__()
        try:
            self._configure_immediate_writes()
            self.apply_cycle(CycleInput.idle())
        except BaseException:
            self.close()
            raise
        return self

    def _configure_immediate_writes(self) -> None:
        if self._immediate_configured:
            return
        for signal in self.ports.input_signals():
            setter = getattr(signal, "AsImmWrite", None)
            if callable(setter):
                setter()
            elif not callable(getattr(signal, "ImmSet", None)):
                raise RuntimeError(
                    f"input signal {signal!r} supports neither AsImmWrite nor ImmSet"
                )
        self._immediate_configured = True

    def _set_input(self, signal, value: int) -> None:
        imm = getattr(signal, "ImmSet", None)
        if callable(imm):
            imm(int(value))
        else:
            signal.Set(int(value))

    def apply_cycle(self, cycle: CycleInput) -> None:
        """Apply all write-port and query-mask fields of a validated cycle."""
        if not isinstance(cycle, CycleInput):
            raise TransactionError("driver requires a CycleInput transaction")
        for port in range(3):
            write = cycle.writes[port]
            self._set_input(self.ports.write.wen[port], 1 if write.enabled else 0)
            self._set_input(self.ports.write.waddr[port], write.slot)
            self._set_input(self.ports.write.wdata[port], write.data)
        for port in range(2):
            self._set_input(self.ports.query.data[port], cycle.query_masks[port])

    def apply_query_masks(self, masks: Tuple[int, int]) -> None:
        """Change only the two combinational query masks; no clock edge."""
        if not isinstance(masks, tuple) or len(masks) != 2:
            raise TransactionError("query masks must be a tuple of two ints")
        for index, mask in enumerate(masks):
            if isinstance(mask, bool) or not isinstance(mask, int) or not 0 <= mask <= 0xFFFF:
                raise TransactionError(
                    f"query mask {index} must be a 16-bit integer, got {mask!r}"
                )
        for port in range(2):
            self._set_input(self.ports.query.data[port], masks[port])

    async def _ensure_low_phase(self) -> None:
        """Reach the low phase only when not already aligned there.

        respond() leaves the clock in the low phase after its falling edge.
        Waiting on another FallingEdge trigger from the already-low phase
        would advance a full clock period and let an unobserved rising edge
        sample stale pins. Track the phase reached by this driver so repeated
        combinational query updates and the next transaction share one low
        phase.
        """
        if self._phase == "low":
            return
        await FallingEdge(self.clock)
        self._phase = "low"

    async def drive(self, cycle: CycleInput) -> None:
        """Align to a falling edge, drive inputs and settle combinational logic."""
        self._claim()
        await self._ensure_low_phase()
        self.apply_cycle(cycle)
        await CombStable()

    async def accept(self):
        """Advance to the next rising sampling edge N."""
        self._claim()
        result = await RisingEdge(self.clock)
        self._phase = "high"
        return result

    async def send(self, cycle: CycleInput):
        """Drive one cycle and await its sampling rising edge."""
        await self.drive(cycle)
        return await self.accept()

    async def drive_query_only(self, masks: Tuple[int, int]) -> None:
        """Drive query masks after a falling edge without a clock edge."""
        self._claim()
        await self._ensure_low_phase()
        self.apply_query_masks(masks)
        await CombStable()
