"""Toffee drivers for DCacheWrapper ready/valid and level interfaces.

The generic Toffee SyncSingleCycleDriver drives a fixed one-cycle payload and
cannot express a ready/valid hold-until-accepted request or persistent ready
level.  These drivers reuse Toffee's drive_ready_valid helper, SignalDriver
ownership claims and Execution scheduling, and add only the protocol-specific
payload shapes and cleanup needed by this DUT.  Every driver clears the full
payload it asserted, not only valid.
"""

from __future__ import annotations

from typing import Any, Callable, Mapping

from toffee import ClockCycles, ReadyValid, Role, SignalDriver, SyncDriver, as_xdata
from toffee import drive_ready_valid
from toffee.data import drive_data, iter_data_leaves, write_signal

from transactions import validate_payload_mapping


def zero_payload(node: Any) -> Any:
    """Build a full zero payload with the exact shape of a Bundle/DataNode."""
    fields = getattr(node, "fields", None)
    if fields is not None:
        return {name: zero_payload(child) for name, child in fields.items()}
    return 0


def _leaf_width(node: Any) -> int | None:
    width = getattr(node, "width", None)
    if isinstance(width, int) and width > 0:
        return width
    field = getattr(node, "field", None)
    width = getattr(field, "width", None)
    if isinstance(width, int) and width > 0:
        return width
    width_fn = getattr(node, "W", None)
    if callable(width_fn):
        try:
            width = int(width_fn())
        except Exception:
            width = 0
        if width > 0:
            return width
    return None


def _validate_leaf_widths(node: Any, payload: Any, name: str) -> None:
    fields = getattr(node, "fields", None)
    if fields is not None:
        for key, child in fields.items():
            _validate_leaf_widths(child, payload[key], f"{name}.{key}")
        return
    width = _leaf_width(node)
    if width is not None and not (0 <= payload < (1 << width)):
        raise ValueError(f"{name}={payload} is outside the {width}-bit range")


def _validate_payload(node: Any, payload: Any, name: str) -> None:
    """Validate exact keys, missing/unknown fields and leaf widths before driving."""
    validate_payload_mapping(payload, zero_payload(node), name)
    _validate_leaf_widths(node, payload, name)


def _require_producer(interface: ReadyValid, name: str) -> None:
    if interface.role is not Role.PRODUCER:
        raise ValueError(f"{name} requires a PRODUCER ReadyValid interface")


class ReadyValidProducerDriver(SyncDriver):
    """Drive one ready/valid request and return its acceptance event."""

    def __init__(
        self,
        interface: ReadyValid,
        *,
        name: str,
        encoder: Callable[[Any], Mapping[str, Any]] | None = None,
        max_active: int = 1,
    ) -> None:
        _require_producer(interface, name)
        self.interface = interface
        self.clock = interface.clock
        if encoder is None:
            encoder = lambda request: (
                request.to_bits() if hasattr(request, "to_bits") else request
            )
        self.encoder = encoder
        signals = [interface.valid]
        signals.extend(sig for _, sig in iter_data_leaves(interface.bits, name))
        super().__init__(signals, name=name, max_active=max_active)

    async def _drive_one(self, request: Any):
        payload = self.encoder(request)
        _validate_payload(self.interface.bits, payload, self.name)

        def drive() -> None:
            drive_data(self.interface.bits, payload, self.name)

        try:
            return await drive_ready_valid(
                self.clock,
                self.interface.valid,
                self.interface.ready,
                drive,
                bits=self.interface.bits,
            )
        finally:
            drive_data(self.interface.bits, zero_payload(self.interface.bits), self.name)


class LoadRequestDriver(SyncDriver):
    """Drive one LSU load request including its sideband inputs."""

    def __init__(
        self,
        lane: int,
        interface: ReadyValid,
        side_fields: Mapping[str, Any],
        *,
        name: str,
        max_active: int = 1,
    ) -> None:
        if lane not in (0, 1, 2):
            raise ValueError(f"load lane must be 0, 1 or 2, got {lane}")
        _require_producer(interface, name)
        self.lane = lane
        self.interface = interface
        self.clock = interface.clock
        self.side_fields = dict(side_fields)
        signals = [interface.valid]
        signals.extend(sig for _, sig in iter_data_leaves(interface.bits, name))
        signals.extend(self.side_fields.values())
        super().__init__(signals, name=name, max_active=max_active)

    async def _drive_one(self, request: Any):
        if getattr(request, "lane", None) != self.lane:
            raise ValueError(
                f"{self.name} is bound to lane {self.lane}, got {getattr(request, 'lane', None)}"
            )
        payload = request.to_bits()
        side = request.side_fields()
        _validate_payload(self.interface.bits, payload, self.name)

        def drive() -> None:
            drive_data(self.interface.bits, payload, self.name)
            for field_name, signal in self.side_fields.items():
                write_signal(signal, side[field_name], f"{self.name}.{field_name}")

        try:
            return await drive_ready_valid(
                self.clock,
                self.interface.valid,
                self.interface.ready,
                drive,
                bits=self.interface.bits,
            )
        finally:
            drive_data(self.interface.bits, zero_payload(self.interface.bits), self.name)
            for field_name, signal in self.side_fields.items():
                write_signal(signal, 0, f"{self.name}.{field_name}")


class L2ChannelPeerDriver(SignalDriver):
    """Own all inputs of one L2 channel: B/D requests and A/C/E ready."""

    def __init__(
        self,
        channel: int,
        drive_bundle: Any,
        b_interface: ReadyValid,
        d_interface: ReadyValid,
        *,
        name: str,
    ) -> None:
        if channel not in (0, 1):
            raise ValueError(f"L2 channel must be 0 or 1, got {channel}")
        _require_producer(b_interface, name + ".b")
        _require_producer(d_interface, name + ".d")
        self.channel = channel
        self.bundle = drive_bundle
        self.clock = b_interface.clock
        self.b_interface = b_interface
        self.d_interface = d_interface
        signals = [signal for _, signal in drive_bundle.leaves()]
        super().__init__(signals, name=name)

    async def send_b(self, request: Any):
        self._claim()
        payload = request.to_bits() if hasattr(request, "to_bits") else request
        _validate_payload(self.b_interface.bits, payload, self.name + ".b")

        def drive() -> None:
            drive_data(self.b_interface.bits, payload, self.name + ".b")

        try:
            return await drive_ready_valid(
                self.clock,
                self.b_interface.valid,
                self.b_interface.ready,
                drive,
                bits=self.b_interface.bits,
            )
        finally:
            drive_data(
                self.b_interface.bits,
                zero_payload(self.b_interface.bits),
                self.name + ".b",
            )

    async def send_d(self, request: Any):
        self._claim()
        payload = request.to_bits() if hasattr(request, "to_bits") else request
        _validate_payload(self.d_interface.bits, payload, self.name + ".d")

        def drive() -> None:
            drive_data(self.d_interface.bits, payload, self.name + ".d")

        try:
            return await drive_ready_valid(
                self.clock,
                self.d_interface.valid,
                self.d_interface.ready,
                drive,
                bits=self.d_interface.bits,
            )
        finally:
            drive_data(
                self.d_interface.bits,
                zero_payload(self.d_interface.bits),
                self.name + ".d",
            )

    def set_ready(self, channel: str, level: int) -> None:
        if channel not in ("a", "c", "e"):
            raise ValueError(f"L2 ready channel must be a, c or e, got {channel!r}")
        if level not in (0, 1):
            raise ValueError(f"ready level must be 0 or 1, got {level!r}")
        self._claim()
        signal = getattr(self.bundle, channel).ready
        write_signal(signal, level, f"{self.name}.{channel}.ready")

    async def send(self, request: Any):
        """Dispatch ('b', request) or ('d', request) through Driver.send."""
        if not isinstance(request, tuple) or len(request) != 2:
            raise TypeError("L2ChannelPeerDriver.send expects ('b'|'d', request)")
        channel, payload = request
        if channel == "b":
            return await self.send_b(payload)
        if channel == "d":
            return await self.send_d(payload)
        raise ValueError(f"unsupported L2 producer channel {channel!r}")


class ResetDriver(SignalDriver):
    """Own the wrapper reset input and apply a high pulse."""

    def __init__(self, clock: Any, reset: Any, *, name: str = "reset_driver") -> None:
        self.clock = as_xdata(clock)
        self.reset = as_xdata(reset)
        super().__init__([self.reset], name=name)

    async def pulse(self, assert_cycles: int = 2, release_cycles: int = 1) -> None:
        if not isinstance(assert_cycles, int) or assert_cycles <= 0:
            raise ValueError("assert_cycles must be a positive integer")
        if not isinstance(release_cycles, int) or release_cycles <= 0:
            raise ValueError("release_cycles must be a positive integer")
        self._claim()
        write_signal(self.reset, 1, f"{self.name}.reset")
        try:
            await ClockCycles(self.clock, assert_cycles)
        finally:
            write_signal(self.reset, 0, f"{self.name}.reset")
        await ClockCycles(self.clock, release_cycles)

    async def send(self, request: Any):
        if isinstance(request, int):
            await self.pulse(request, 1)
        elif isinstance(request, tuple) and len(request) == 2:
            await self.pulse(request[0], request[1])
        else:
            raise TypeError("ResetDriver.send expects assert cycles or (assert, release)")
        return None


class ReadyLevelDriver(SignalDriver):
    """Drive a persistent ready input; generic fixed-cycle drivers do not fit."""

    def __init__(self, clock: Any, ready: Any, *, name: str) -> None:
        self.clock = as_xdata(clock)
        self.ready = as_xdata(ready)
        super().__init__([self.ready], name=name)

    async def send(self, request: Any):
        level = int(request)
        if level not in (0, 1):
            raise ValueError(f"ready level must be 0 or 1, got {request!r}")
        self._claim()
        write_signal(self.ready, level, f"{self.name}.ready")
        return None

    async def pulse(self, level: int = 1, cycles: int = 1) -> None:
        if level not in (0, 1):
            raise ValueError(f"ready level must be 0 or 1, got {level!r}")
        if not isinstance(cycles, int) or cycles <= 0:
            raise ValueError("pulse cycles must be a positive integer")
        self._claim()
        write_signal(self.ready, level, f"{self.name}.ready")
        try:
            await ClockCycles(self.clock, cycles)
        finally:
            write_signal(self.ready, 0, f"{self.name}.ready")


class BundleLevelDriver(SignalDriver):
    """Drive a whole non-handshake input Bundle with an exact full mapping."""

    def __init__(self, bundle: Any, *, name: str) -> None:
        self.bundle = bundle
        signals = [signal for _, signal in bundle.leaves()]
        super().__init__(signals, name=name)

    async def send(self, request: Any):
        if not isinstance(request, Mapping):
            raise TypeError(f"{self.name}.send expects a full field mapping")
        _validate_payload(self.bundle, request, self.name)
        self._claim()
        self.bundle.drive(request)
        return None
