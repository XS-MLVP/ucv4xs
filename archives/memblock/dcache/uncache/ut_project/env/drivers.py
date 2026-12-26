"""Unique-ownership drivers for the Uncache environment.

Each driver claims only the DUT input signals assigned to it by env/bundle.py.
The clock is owned by the single Toffee Execution backend; every other input
port has exactly one driver owner.  Drivers never write DUT outputs.

All writes go through helper functions that commit picker Rise-written pins
and refresh combinational outputs, so the DUT and the cycle monitor observe the
same driven values at the next stable phase.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import (
    AnyOf,
    ClockCycles,
    FallingEdge,
    RisingEdge,
    SignalDriver,
    SimTimeout,
    XEventKind,
    drive_ready_valid,
)
from toffee.protocols import _commit_rise_write, _refresh_comb
from toffee.signals import write_signal

from transactions import ForwardReq, LsqReq, TlDResp


class EnvTimeout(RuntimeError):
    """Raised when a transaction is not accepted within its cycle budget."""


def _drive_value(signal: Any, value: int, name: str) -> None:
    write_signal(signal, int(value), name)
    if callable(getattr(signal, "IsFallWrite", None)) and signal.IsFallWrite():
        signal.WriteOnFall()
    else:
        _commit_rise_write(signal)


def _clear_valid(signal: Any, name: str = "valid") -> None:
    write_signal(signal, 0, name)
    if callable(getattr(signal, "IsRiseWrite", None)) and signal.IsRiseWrite():
        signal.ImmSet(0)
    elif callable(getattr(signal, "IsFallWrite", None)) and signal.IsFallWrite():
        signal.WriteOnFall()


class ResetDriver(SignalDriver):
    """Owns the asynchronous active-high reset input."""

    def __init__(self, clock: Any, reset: Any) -> None:
        super().__init__([reset], name="reset")
        self.clock = clock
        self.reset = reset

    async def send(self, cycles: int = 2):
        self._claim()
        await FallingEdge(self.clock)
        _drive_value(self.reset, 1, "reset")
        _refresh_comb()
        await ClockCycles(self.clock, max(1, int(cycles)))
        await FallingEdge(self.clock)
        _drive_value(self.reset, 0, "reset")
        _refresh_comb()
        return await ClockCycles(self.clock, 1)


class LevelDriver(SignalDriver):
    """Owns level-sensitive input pins and writes complete levels synchronously."""

    def __init__(self, signals: Mapping[str, Any], *, name: str) -> None:
        self.signals = dict(signals)
        super().__init__(self.signals.values(), name=name)

    def apply(self, values: Mapping[str, int]) -> None:
        self._claim()
        unknown = set(values) - set(self.signals)
        if unknown:
            raise KeyError(f"{self.name} has no level signal(s): {sorted(unknown)}")
        for key, value in values.items():
            if value not in (0, 1):
                raise ValueError(f"{self.name}.{key} level must be 0 or 1, got {value}")
            _drive_value(self.signals[key], int(value), f"{self.name}.{key}")
        _refresh_comb()

    async def send(self, request: Mapping[str, int]):
        self.apply(request)
        return None


class LsqReqDriver(SignalDriver):
    """Drives one LSQ request with valid/ready hold until acceptance."""

    def __init__(
        self,
        clock: Any,
        valid: Any,
        ready: Any,
        payload: Mapping[str, Any],
        *,
        name: str = "lsq_req",
    ) -> None:
        self.clock = clock
        self.valid = valid
        self.ready = ready
        self.payload = dict(payload)
        super().__init__([valid, *self.payload.values()], name=name)

    def clear(self) -> None:
        """Drive valid low for the idle state."""
        self._claim()
        _clear_valid(self.valid, f"{self.name}.valid")
        _refresh_comb()

    @staticmethod
    def encode(request: LsqReq) -> dict[str, int]:
        return {
            "cmd": request.cmd,
            "addr": request.addr,
            "vaddr": request.vaddr,
            "data": request.data,
            "mask": request.mask,
            "id": request.id,
            "nc": request.nc,
            "mm": request.memBackTypeMM,
        }

    async def send(self, request: LsqReq, *, timeout_cycles: int | None = None):
        self._claim()
        values = self.encode(request)

        def drive() -> None:
            for key, signal in self.payload.items():
                _drive_value(signal, values[key], f"{self.name}.{key}")
            _refresh_comb()

        trigger = drive_ready_valid(
            self.clock,
            self.valid,
            self.ready,
            drive,
        )
        if timeout_cycles is None:
            return await trigger
        event = await AnyOf(trigger, SimTimeout(int(timeout_cycles), self.clock))
        if event.kind is XEventKind.TIMEOUT:
            raise EnvTimeout(
                f"LSQ request id={request.id} was not accepted within "
                f"{timeout_cycles} cycles"
            )
        return event


class TlDDriver(SignalDriver):
    """Drives one single-cycle TL D response; d_ready is fixed to 1 in the DUT."""

    def __init__(
        self,
        clock: Any,
        valid: Any,
        payload: Mapping[str, Any],
        *,
        name: str = "tl_d",
    ) -> None:
        self.clock = clock
        self.valid = valid
        self.payload = dict(payload)
        super().__init__([valid, *self.payload.values()], name=name)

    def clear(self) -> None:
        """Drive valid low for the idle state."""
        self._claim()
        _clear_valid(self.valid, f"{self.name}.valid")
        _refresh_comb()

    async def send(self, response: TlDResp):
        self._claim()
        await FallingEdge(self.clock)
        _drive_value(self.payload["source"], response.source, f"{self.name}.source")
        _drive_value(self.payload["denied"], response.denied, f"{self.name}.denied")
        _drive_value(self.payload["data"], response.data, f"{self.name}.data")
        _drive_value(self.payload["corrupt"], response.corrupt, f"{self.name}.corrupt")
        _drive_value(self.valid, 1, f"{self.name}.valid")
        _refresh_comb()
        try:
            return await RisingEdge(self.clock)
        finally:
            _clear_valid(self.valid, f"{self.name}.valid")
            _refresh_comb()


class ForwardDriver(SignalDriver):
    """Drives the two-stage s0/s1 forward pipeline for one port."""

    def __init__(
        self,
        clock: Any,
        s0_valid: Any,
        s0_vaddr: Any,
        s1_paddr: Any,
        s1_kill: Any,
        *,
        port: int,
    ) -> None:
        self.clock = clock
        self.s0_valid = s0_valid
        self.s0_vaddr = s0_vaddr
        self.s1_paddr = s1_paddr
        self.s1_kill = s1_kill
        self.port = port
        super().__init__(
            [s0_valid, s0_vaddr, s1_paddr, s1_kill],
            name=f"forward_{port}",
        )

    def clear(self) -> None:
        """Drive the idle zero state for this forward port."""
        self._claim()
        _drive_value(self.s0_valid, 0, f"forward_{self.port}.s0_valid")
        _drive_value(self.s0_vaddr, 0, f"forward_{self.port}.s0_vaddr")
        _drive_value(self.s1_paddr, 0, f"forward_{self.port}.s1_paddr")
        _drive_value(self.s1_kill, 0, f"forward_{self.port}.s1_kill")
        _refresh_comb()

    async def send(self, request: ForwardReq):
        if request.port != self.port:
            raise ValueError(
                f"forward driver port {self.port} cannot send request for port {request.port}"
            )
        self._claim()
        await FallingEdge(self.clock)
        _drive_value(self.s0_valid, 1, f"forward_{self.port}.s0_valid")
        _drive_value(self.s0_vaddr, request.vaddr, f"forward_{self.port}.s0_vaddr")
        _refresh_comb()
        await RisingEdge(self.clock)
        await FallingEdge(self.clock)
        _drive_value(self.s0_valid, 0, f"forward_{self.port}.s0_valid")
        _drive_value(self.s1_paddr, request.paddr, f"forward_{self.port}.s1_paddr")
        _drive_value(self.s1_kill, request.kill, f"forward_{self.port}.s1_kill")
        _refresh_comb()
        event = await RisingEdge(self.clock)
        await FallingEdge(self.clock)
        _drive_value(self.s1_kill, 0, f"forward_{self.port}.s1_kill")
        _drive_value(self.s1_paddr, 0, f"forward_{self.port}.s1_paddr")
        _drive_value(self.s0_vaddr, 0, f"forward_{self.port}.s0_vaddr")
        _refresh_comb()
        return event
