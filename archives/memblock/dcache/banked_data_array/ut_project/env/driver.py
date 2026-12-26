"""Unique-owner drivers for the BankedDataArray transaction environment.

Each driver subclasses Toffee `SignalDriver`, which claims its driven XData
leaves in the active Execution reactor: a second driver attempting to claim the
same pin fails at the boundary instead of silently double-driving.  Drivers
only touch the transaction fields they own; outputs are read only by the
monitor/checker path (the read driver reads the protocol ready output to decide
acceptance, which is permitted by the protocol).
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from toffee import ClockCycles, SignalDriver

from transactions import (
    NUM_BANKS,
    NUM_READ_PORTS,
    ReadlineControl,
    ReadlineRequest,
    ReadRequest,
    WriteRequest,
)


class DriverTimeoutError(RuntimeError):
    """Raised when a bounded acceptance wait expires without the contract edge."""


def _input_leaves(node: Any) -> list[Any]:
    leaves = []
    for _path, signal in node.leaves():
        is_out = getattr(signal, "IsOutIO", None)
        if callable(is_out) and is_out():
            continue
        leaves.append(signal)
    return leaves


class WriteDriver(SignalDriver):
    """Owns the main write port and all 32 write_dup input ports."""

    def __init__(self, bundle: Any, clock: Any, *, name: str = "write_driver") -> None:
        self.bundle = bundle
        self.clock = clock
        leaves = _input_leaves(bundle.write)
        for dup in bundle.write_dup:
            leaves.extend(_input_leaves(dup))
        super().__init__(leaves, name=name)

    def drive(self, request: Optional[WriteRequest]) -> None:
        write = self.bundle.write
        if request is None:
            write.valid.Set(0)
            write.wmask.Set(0)
            for bank in range(NUM_BANKS):
                write.data[bank].Set(0)
                dup = self.bundle.write_dup[bank]
                dup.valid.Set(0)
                dup.way_en.Set(0)
                dup.addr.Set(0)
            return
        write.valid.Set(1 if request.valid else 0)
        write.wmask.Set(request.wmask)
        for bank in range(NUM_BANKS):
            write.data[bank].Set(request.data[bank])
            dup = self.bundle.write_dup[bank]
            dup.valid.Set((request.dup_valid >> bank) & 1)
            dup.way_en.Set(request.way_en[bank])
            dup.addr.Set(request.addr[bank])

    async def send(self, request: Optional[WriteRequest]) -> None:
        """Drive one write beat and await its sampling rising edge."""
        self._claim()
        self.drive(request)
        try:
            await ClockCycles(self.clock, 1)
        finally:
            self.drive(None)


class ReadDriver(SignalDriver):
    """Owns the three load read-port request inputs."""

    def __init__(self, bundle: Any, clock: Any, *, name: str = "read_driver") -> None:
        self.bundle = bundle
        self.clock = clock
        leaves: list[Any] = []
        for port in range(NUM_READ_PORTS):
            leaves.extend(_input_leaves(bundle.read[port]))
        super().__init__(leaves, name=name)

    def drive_port(self, port: int, request: Optional[ReadRequest]) -> None:
        p = self.bundle.read[port]
        if request is None:
            p.valid.Set(0)
            p.way_en.Set(0)
            p.addr.Set(0)
            p.addr_dup.Set(0)
            p.bank_mask.Set(0)
            p.lqidx_flag.Set(0)
            p.lqidx_value.Set(0)
            return
        if request.port != port:
            raise ValueError(f"request port {request.port} does not match driver port {port}")
        p.valid.Set(1)
        p.way_en.Set(request.way_en)
        p.addr.Set(request.addr)
        p.addr_dup.Set(request.addr_dup)
        p.bank_mask.Set(request.bank_mask)
        p.lqidx_flag.Set(request.lqidx_flag)
        p.lqidx_value.Set(request.lqidx_value)

    def drive_batch(self, requests: Iterable[Optional[ReadRequest]]) -> None:
        reqs = list(requests)
        if len(reqs) != NUM_READ_PORTS:
            raise ValueError(f"read batch requires {NUM_READ_PORTS} entries")
        # Validate every active request before touching any pin so a mismatched
        # or misspelled entry cannot leave the interface half-driven.
        for port, request in enumerate(reqs):
            if request is None:
                continue
            if not isinstance(request, ReadRequest):
                raise TypeError(
                    f"requests[{port}] must be ReadRequest or None, "
                    f"got {type(request).__name__}"
                )
            if request.port != port:
                raise ValueError(
                    f"request port {request.port} does not match driver port {port}"
                )
        for port, request in enumerate(reqs):
            self.drive_port(port, request)

    async def send_batch(
        self,
        requests: Iterable[Optional[ReadRequest]],
        *,
        max_cycles: int = 64,
    ) -> list[bool]:
        """Drive all active ports and hold valid until each is accepted.

        Returns per-port acceptance flags.  Accepted ports drop valid on the
        next beat while still-blocked ports keep their request stable.
        """
        self._claim()
        reqs = list(requests)
        self.drive_batch(reqs)
        accepted = [req is None for req in reqs]
        cycles = 0
        try:
            while not all(accepted):
                if cycles >= max_cycles:
                    raise DriverTimeoutError(
                        f"read request not accepted within {max_cycles} cycles: "
                        f"pending={[i for i, ok in enumerate(accepted) if not ok]}"
                    )
                await ClockCycles(self.clock, 1)
                cycles += 1
                for port, request in enumerate(reqs):
                    if accepted[port] or request is None:
                        continue
                    if int(self.bundle.read[port].ready.U()) == 1:
                        accepted[port] = True
                        self.drive_port(port, None)
        finally:
            for port in range(NUM_READ_PORTS):
                if reqs[port] is not None:
                    self.drive_port(port, None)
        return accepted

    async def send(self, request: ReadRequest, *, max_cycles: int = 64) -> bool:
        """Send one port request and report real valid&&ready acceptance."""
        if not isinstance(request, ReadRequest):
            raise TypeError(f"request must be ReadRequest, got {type(request).__name__}")
        reqs: list[Optional[ReadRequest]] = [None] * NUM_READ_PORTS
        reqs[request.port] = request
        accepted = await self.send_batch(reqs, max_cycles=max_cycles)
        return bool(accepted[request.port])

    async def cycle_batch(self, requests: Iterable[Optional[ReadRequest]]) -> list[bool]:
        """Drive one beat and return observed ready for each active request.

        Used for timing/blocking checks that need to observe a blocked beat
        instead of retrying until accepted.
        """
        self._claim()
        reqs = list(requests)
        self.drive_batch(reqs)
        await ClockCycles(self.clock, 1)
        ready = [
            reqs[port] is not None and int(self.bundle.read[port].ready.U()) == 1
            for port in range(NUM_READ_PORTS)
        ]
        for port in range(NUM_READ_PORTS):
            if reqs[port] is not None:
                self.drive_port(port, None)
        return ready


class ReadlineDriver(SignalDriver):
    """Owns the whole-line read request and control inputs."""

    def __init__(self, bundle: Any, clock: Any, *, name: str = "readline_driver") -> None:
        self.bundle = bundle
        self.clock = clock
        super().__init__(_input_leaves(bundle.readline), name=name)

    def drive(
        self,
        request: Optional[ReadlineRequest],
        control: Optional[ReadlineControl] = None,
    ) -> None:
        rl = self.bundle.readline
        ctrl = control or ReadlineControl()
        if request is None:
            rl.valid.Set(0)
            rl.addr.Set(0)
            rl.rmask.Set(0)
            rl.way.Set(0)
        else:
            rl.valid.Set(1)
            rl.addr.Set(request.addr)
            rl.rmask.Set(request.rmask)
            rl.way.Set(request.way)
        rl.can_go.Set(1 if ctrl.can_go else 0)
        rl.stall.Set(1 if ctrl.stall else 0)
        rl.can_resp.Set(1 if ctrl.can_resp else 0)

    async def send_accept(self, request: ReadlineRequest, *, max_cycles: int = 64) -> int:
        """Hold valid until readline ready accepts; return cycles waited."""
        self._claim()
        self.drive(request, ReadlineControl())
        cycles = 0
        try:
            while True:
                if cycles >= max_cycles:
                    raise DriverTimeoutError(
                        f"readline request not accepted within {max_cycles} cycles"
                    )
                await ClockCycles(self.clock, 1)
                cycles += 1
                if int(self.bundle.readline.ready.U()) == 1:
                    return cycles
        finally:
            self.drive(None, ReadlineControl())

    async def cycle(self, control: ReadlineControl) -> None:
        """Drive one control beat and await its sampling rising edge."""
        self._claim()
        self.drive(None, control)
        try:
            await ClockCycles(self.clock, 1)
        finally:
            self.drive(None, ReadlineControl())

    async def send(self, request: ReadlineRequest, *, max_cycles: int = 64) -> int:
        return await self.send_accept(request, max_cycles=max_cycles)


class SidebandDriver(SignalDriver):
    """Owns MBIST/DFT and SRAM sideband inputs and holds them inactive."""

    def __init__(self, bundle: Any, *, name: str = "sideband_driver") -> None:
        self.bundle = bundle
        leaves = _input_leaves(bundle.mbist)
        for bank in range(NUM_BANKS):
            leaves.extend(_input_leaves(bundle.sram_sideband[bank]))
        super().__init__(leaves, name=name)
        self._leaves = leaves

    def drive_inactive(self) -> None:
        for signal in self._leaves:
            signal.Set(0)

    async def send(self, request: Any = None) -> None:
        """Hold the sideband inactive for this transaction-less control path."""
        self._claim()
        self.drive_inactive()

    async def __aenter__(self) -> "SidebandDriver":
        await super().__aenter__()
        self.drive_inactive()
        return self
