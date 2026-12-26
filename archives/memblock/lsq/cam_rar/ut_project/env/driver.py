"""Single-owner drivers for the LqPAddrModule input channels.

The write channel is a 3-port synchronous input accepted on the rising clock
edge.  A thin SignalDriver subclass is used instead of SyncSingleCycleDriver
because timing checks need an explicit pre-edge snapshot between staging the
write payload and the accepting edge; the driver still owns only the nine
write input pins and uses Toffee's ClockCycles trigger for the accepting edge.
The query-key channel is combinational level input with no handshake; its
SignalDriver owns the four query pins and returns after a CombStable trigger.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import ClockCycles, CombStable, SignalDriver
from toffee.data import drive_data

from transactions import ProtocolError, QueryKeys, WriteCycle


class LqPAddrWriteDriver(SignalDriver[WriteCycle]):
    """Own the 3x3 write inputs and stage/accept/idle one write cycle."""

    def __init__(
        self,
        clock: Any,
        bits: Any,
        *,
        idle: Mapping[str, int],
        name: str = "lq_paddr_write_driver",
    ) -> None:
        self.clock = clock
        self.bits = bits
        self.idle = dict(idle)
        self._staged = False
        super().__init__([signal for _, signal in bits.leaves()], name=name)

    def _values(self, cycle: WriteCycle) -> dict[str, int]:
        if not isinstance(cycle, WriteCycle):
            raise TypeError(f"expected WriteCycle, got {type(cycle).__name__}")
        return cycle.as_field_values()

    def _drive(self, values: Mapping[str, int]) -> None:
        drive_data(self.bits, dict(values), self.name)

    def _drive_idle(self) -> None:
        self._drive(self.idle)

    async def __aenter__(self) -> "LqPAddrWriteDriver":
        await super().__aenter__()
        try:
            self._drive_idle()
        except BaseException:
            self.close()
            raise
        return self

    def stage(self, cycle: WriteCycle) -> None:
        """Drive a write cycle onto the pins without advancing the clock."""
        if self._staged:
            raise ProtocolError(
                "write driver already holds a staged cycle; accept or quiesce it first"
            )
        self._claim()
        self._drive(self._values(cycle))
        self._staged = True

    async def accept(self) -> Any:
        """Await one rising clock edge, then return the channel to idle."""
        try:
            return await ClockCycles(self.clock, 1)
        finally:
            self._drive_idle()
            self._staged = False

    async def send(self, cycle: WriteCycle) -> Any:
        """Stage one cycle and await its accepting rising edge."""
        self.stage(cycle)
        return await self.accept()

    def quiesce(self) -> None:
        """Drop an unaccepted staged payload and drive the idle write pattern."""
        self._drive_idle()
        self._staged = False

    def is_staged(self) -> bool:
        return self._staged


class LqPAddrQueryDriver(SignalDriver[QueryKeys]):
    """Own the four combinational query-key inputs."""

    def __init__(
        self,
        bits: Any,
        *,
        idle: Mapping[str, int],
        name: str = "lq_paddr_query_driver",
    ) -> None:
        self.bits = bits
        self.idle = dict(idle)
        super().__init__([signal for _, signal in bits.leaves()], name=name)

    def _values(self, keys: QueryKeys) -> dict[str, int]:
        if not isinstance(keys, QueryKeys):
            raise TypeError(f"expected QueryKeys, got {type(keys).__name__}")
        return keys.as_field_values()

    async def __aenter__(self) -> "LqPAddrQueryDriver":
        await super().__aenter__()
        try:
            drive_data(self.bits, dict(self.idle), self.name)
        except BaseException:
            self.close()
            raise
        return self

    def drive(self, keys: QueryKeys) -> None:
        """Apply the query keys immediately (pins are configured immediate)."""
        self._claim()
        drive_data(self.bits, self._values(keys), self.name)

    async def send(self, keys: QueryKeys) -> Any:
        """Drive keys and request one combinational-stable evaluation."""
        self.drive(keys)
        return await CombStable()

    def quiesce(self) -> None:
        drive_data(self.bits, dict(self.idle), self.name)
