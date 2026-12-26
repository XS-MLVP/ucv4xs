"""Toffee-based drivers for the LoadUnitS0 verification environment.

The four input lanes are independent decoupled sources.  Each lane driver
owns only its lane valid/bits leaves and uses Toffee's drive_ready_valid
protocol helper to hold payload and valid until the accepting rising edge.
The control driver owns reset, lrqAllocIndex and dcacheReq_ready levels.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from toffee import SyncDriver
from toffee._reactor_context import current_reactor
from toffee.protocols import drive_ready_valid
from toffee.signals import as_xdata, signal_width, write_signal
from toffee.triggers import FallingEdge, RisingEdge

from .bundle import zero_bundle_payload


def _commit_rise_write(signal: Any) -> None:
    is_rise = getattr(signal, "IsRiseWrite", None)
    if callable(is_rise) and is_rise():
        signal.WriteOnRise()


def _refresh_comb() -> None:
    backend = current_reactor().backend
    refresh = getattr(backend, "refresh_comb", None)
    if refresh is not None:
        refresh()


def _drive_bits_now(bits: Any, values: Mapping[str, Any]) -> None:
    bits.drive(values)
    for _, signal in bits.leaves():
        _commit_rise_write(signal)
    _refresh_comb()


class LaneDriver(SyncDriver[Mapping[str, Any]]):
    """Drive one LoadUnitS0 input lane and wait for its accepting edge."""

    def __init__(
        self,
        lane_name: str,
        clock: Any,
        valid: Any,
        ready: Any,
        bits: Any,
    ) -> None:
        self.lane_name = lane_name
        self.clock = as_xdata(clock)
        self.valid = as_xdata(valid)
        self.ready = as_xdata(ready)
        self.bits = bits
        self._idle_payload = zero_bundle_payload(bits)
        self._bits_keys = tuple(bits.keys())
        self._bits_widths = {
            name: signal_width(bits[name]) for name in self._bits_keys
        }
        signals = [self.valid, *(signal for _, signal in bits.leaves())]
        super().__init__(signals, name=f"lane_driver_{lane_name}", max_active=1)

    def validate_payload(self, request: Mapping[str, Any]) -> None:
        if not isinstance(request, Mapping):
            raise TypeError(
                f"lane {self.lane_name} payload must be a mapping, got {type(request).__name__}"
            )
        missing = [name for name in self._bits_keys if name not in request]
        extra = [name for name in request if name not in self._bits_keys]
        if missing or extra:
            raise ValueError(
                f"lane {self.lane_name} payload shape mismatch: "
                f"missing={missing}, extra={extra}"
            )
        for name, value in request.items():
            if isinstance(value, bool):
                value = int(value)
            if not isinstance(value, int):
                raise TypeError(
                    f"lane {self.lane_name} field {name} must be an integer, "
                    f"got {type(value).__name__}"
                )
            width = self._bits_widths[name]
            if value < 0 or value >= (1 << width):
                raise ValueError(
                    f"lane {self.lane_name} field {name}={value} does not fit "
                    f"in {width} bits"
                )

    async def _drive_one(self, request: Mapping[str, Any]) -> Any:
        self.validate_payload(request)
        try:
            return await drive_ready_valid(
                self.clock,
                self.valid,
                self.ready,
                drive=lambda: self.bits.drive(request),
                bits=self.bits,
            )
        finally:
            # Restore idle payload after acceptance or cancellation so a
            # previous request cannot leak into later combinational outputs.
            _drive_bits_now(self.bits, self._idle_payload)


class ControlDriver(SyncDriver[Mapping[str, Any]]):
    """Drive reset and non-lane control inputs at the stable drive phase."""

    _WIDTHS = {
        "reset": 1,
        "lrq_alloc_index": 6,
        "dcache_req_ready": 1,
    }

    def __init__(
        self,
        clock: Any,
        *,
        reset: Any,
        lrq_alloc_index: Any,
        dcache_req_ready: Any,
    ) -> None:
        self.clock = as_xdata(clock)
        self._signals = {
            "reset": as_xdata(reset),
            "lrq_alloc_index": as_xdata(lrq_alloc_index),
            "dcache_req_ready": as_xdata(dcache_req_ready),
        }
        super().__init__(
            tuple(self._signals.values()),
            name="control_driver",
            max_active=1,
        )

    def _validate_values(self, values: Mapping[str, Any]) -> None:
        if not isinstance(values, Mapping):
            raise TypeError("control values must be a mapping")
        if not values:
            raise ValueError("control values cannot be empty")
        extra = [name for name in values if name not in self._signals]
        if extra:
            raise ValueError(f"unknown control fields: {extra}")
        for name, value in values.items():
            if isinstance(value, bool):
                value = int(value)
            if not isinstance(value, int):
                raise TypeError(
                    f"control field {name} must be an integer, got {type(value).__name__}"
                )
            width = self._WIDTHS[name]
            if value < 0 or value >= (1 << width):
                raise ValueError(
                    f"control field {name}={value} does not fit in {width} bits"
                )

    def _write_now(self, values: Mapping[str, Any]) -> None:
        self._validate_values(values)
        for name, value in values.items():
            signal = self._signals[name]
            write_signal(signal, int(value), name)
            _commit_rise_write(signal)
        _refresh_comb()

    async def _drive_one(self, request: Mapping[str, Any]) -> Any:
        self._validate_values(request)
        event = await FallingEdge(self.clock)
        self._write_now(request)
        return event

    async def set_dcache_req_ready(self, value: int) -> Any:
        return await self.send({"dcache_req_ready": int(bool(value))})

    async def set_lrq_alloc_index(self, value: int) -> Any:
        return await self.send({"lrq_alloc_index": int(value)})

    async def set_control(
        self,
        *,
        reset: int | None = None,
        lrq_alloc_index: int | None = None,
        dcache_req_ready: int | None = None,
    ) -> Any:
        values: dict[str, int] = {}
        if reset is not None:
            values["reset"] = int(bool(reset))
        if lrq_alloc_index is not None:
            values["lrq_alloc_index"] = int(lrq_alloc_index)
        if dcache_req_ready is not None:
            values["dcache_req_ready"] = int(bool(dcache_req_ready))
        return await self.send(values)

    async def pulse_reset(
        self,
        *,
        hold_cycles: int = 1,
        dcache_req_ready: int = 1,
        lrq_alloc_index: int = 0,
    ) -> Any:
        """Assert asynchronous reset for the requested rising edges and release."""
        if not isinstance(hold_cycles, int) or hold_cycles < 1:
            raise ValueError("hold_cycles must be a positive integer")
        self._claim()
        await FallingEdge(self.clock)
        self._write_now(
            {
                "reset": 1,
                "dcache_req_ready": int(bool(dcache_req_ready)),
                "lrq_alloc_index": int(lrq_alloc_index),
            }
        )
        rising_event = await RisingEdge(self.clock)
        for _ in range(hold_cycles - 1):
            rising_event = await RisingEdge(self.clock)
        await FallingEdge(self.clock)
        self._write_now({"reset": 0})
        return rising_event
