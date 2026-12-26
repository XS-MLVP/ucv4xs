"""Toffee drivers, monitors and bounded handshake helpers for MissQueue.

All simulation progress is owned by one `Execution` attached to
`XCommClockBackend(dut.GetXClock())`.  Drivers subclass Toffee `SignalDriver`
so each input bundle is claimed exactly once; monitors are Toffee
`SamplingMonitor` instances whose capture callbacks return immutable snapshots
at the contract sampling phase.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from toffee import (
    AnyOf,
    Bundle,
    ClockCycles,
    DriveStable,
    FallingEdge,
    ReadyValid,
    RisingEdge,
    Role,
    SamplingMonitor,
    SignalDriver,
    Value,
    XEventKind,
    XPhase,
)
from toffee.data import iter_data_leaves
from toffee.signals import write_signal

from .transactions import QueryRequest, snapshot_to_ints


class EnvTimeoutError(RuntimeError):
    """A bounded ready/valid wait expired before the contract handshake."""


class EnvLifecycleError(RuntimeError):
    """An environment ownership or completion obligation was violated."""


def bundle_signals(bundle: Bundle) -> tuple[Any, ...]:
    return tuple(signal for _, signal in iter_data_leaves(bundle, "bundle"))


def bundle_snapshot(bundle: Bundle) -> dict[str, int]:
    """Return a fresh immutable-by-copy snapshot of all fields as ints."""
    sample = bundle.sample()
    if hasattr(sample, "items"):
        return snapshot_to_ints(sample)
    return snapshot_to_ints(
        (name, sample[name]) for name in bundle
    )


def _commit_signal(signal: Any) -> None:
    is_rise = getattr(signal, "IsRiseWrite", None)
    if callable(is_rise) and is_rise():
        signal.WriteOnRise()


def _commit_tree(node: Bundle) -> None:
    for _, signal in iter_data_leaves(node, "bundle"):
        _commit_signal(signal)


def _deassert(valid: Any, backend: Any) -> None:
    write_signal(valid, 0, "valid")
    is_rise = getattr(valid, "IsRiseWrite", None)
    if callable(is_rise) and is_rise():
        valid.ImmSet(0)
    backend.refresh_comb()


async def ensure_falling(clock: Any, backend: Any) -> None:
    if getattr(backend, "phase", None) is not XPhase.FALLING_STABLE:
        await FallingEdge(clock)


async def drive_level(
    clock: Any,
    backend: Any,
    bundle: Bundle,
    values: Mapping[str, Any],
) -> None:
    """Drive a complete level mapping at falling-stable and refresh comb."""
    await ensure_falling(clock, backend)
    bundle.drive(dict(values))
    _commit_tree(bundle)
    backend.refresh_comb()


async def write_pin_level(
    clock: Any,
    backend: Any,
    pin: Any,
    value: int,
    name: str = "pin",
) -> None:
    await ensure_falling(clock, backend)
    write_signal(pin, value, name)
    _commit_signal(pin)
    backend.refresh_comb()


async def send_handshake(
    clock: Any,
    backend: Any,
    bundle: Bundle,
    values: Mapping[str, Any],
    *,
    ready_signal: Any,
    timeout_cycles: int,
    what: str,
) -> Any:
    """Drive one valid/payload mapping and await ready within a cycle bound.

    Returns the accepting rising-edge XEvent.  Raises EnvTimeoutError when the
    peer does not assert ready within timeout_cycles (valid is withdrawn on
    both success and timeout).  Payload/valid remain stable through
    non-accepting rising edges.
    """
    if not isinstance(timeout_cycles, int) or timeout_cycles <= 0:
        raise ValueError(f"{what}: timeout_cycles must be a positive integer")
    await ensure_falling(clock, backend)
    payload = dict(values)
    if "valid" not in payload:
        raise ValueError(f"{what}: handshake bundle has no valid field")
    payload["valid"] = 0
    bundle.drive(payload)
    _commit_tree(bundle)
    backend.refresh_comb()

    valid = bundle["valid"]
    write_signal(valid, 1, "valid")
    _commit_signal(valid)
    backend.refresh_comb()
    try:
        event = await AnyOf(
            Value(ready_signal, 1, sample=DriveStable(clock)),
            ClockCycles(clock, timeout_cycles),
        )
        if event.kind is XEventKind.CLOCK_CYCLES:
            raise EnvTimeoutError(
                f"{what}: ready not asserted within {timeout_cycles} cycles"
            )
        return await RisingEdge(clock)
    finally:
        _deassert(valid, backend)


async def pulse_input(
    clock: Any,
    backend: Any,
    bundle: Bundle,
    values: Mapping[str, Any],
    *,
    what: str,
) -> Any:
    """Hold a complete input mapping (valid=1) across one rising edge."""
    payload = dict(values)
    if payload.get("valid") != 1:
        raise ValueError(f"{what}: pulse mapping requires valid=1")
    await ensure_falling(clock, backend)
    bundle.drive(payload)
    _commit_tree(bundle)
    backend.refresh_comb()
    valid = bundle["valid"]
    try:
        return await RisingEdge(clock)
    finally:
        _deassert(valid, backend)


class InputBundleDriver(SignalDriver[Any]):
    """Single owner of one passive/responder input bundle."""

    def __init__(self, *, bundle: Bundle, clock: Any, backend: Any, name: str) -> None:
        self.bundle = bundle
        self.clock = clock
        self.backend = backend
        super().__init__(bundle_signals(bundle), name=name)

    async def send(self, values: Mapping[str, Any]) -> Any:
        await self.drive(values)
        return None

    async def drive(self, values: Mapping[str, Any]) -> None:
        self._claim()
        await drive_level(self.clock, self.backend, self.bundle, values)

    async def pulse(self, values: Mapping[str, Any], *, what: str) -> Any:
        self._claim()
        return await pulse_input(
            self.clock, self.backend, self.bundle, values, what=what
        )

    async def send_handshake(
        self,
        values: Mapping[str, Any],
        *,
        ready_signal: Any,
        timeout_cycles: int,
        what: str,
    ) -> Any:
        self._claim()
        return await send_handshake(
            self.clock,
            self.backend,
            self.bundle,
            values,
            ready_signal=ready_signal,
            timeout_cycles=timeout_cycles,
            what=what,
        )


class QueryPortDriver(SignalDriver[QueryRequest]):
    """Single driver for one queryMQ request port."""

    def __init__(
        self,
        *,
        port: int,
        clock: Any,
        backend: Any,
        request_bundle: Bundle,
        out_bundle: Bundle,
        name: str,
    ) -> None:
        self.port = port
        self.clock = clock
        self.backend = backend
        self.request_bundle = request_bundle
        self.out_bundle = out_bundle
        super().__init__(bundle_signals(request_bundle), name=name)

    async def send(self, request: QueryRequest, *, timeout_cycles: int = 32) -> Any:
        self._claim()
        if request.port != self.port:
            raise ValueError(
                f"query driver owns port {self.port}, got request for port {request.port}"
            )
        return await send_handshake(
            self.clock,
            self.backend,
            self.request_bundle,
            request.bundle_values(),
            ready_signal=self.out_bundle["ready"],
            timeout_cycles=timeout_cycles,
            what=f"query port {self.port} accept",
        )


def fire_trigger(
    *,
    clock: Any,
    valid: Any,
    ready: Any,
    payload_fields: Mapping[str, Any],
    name: str,
) -> tuple[Any, Bundle]:
    """Build a ReadyValid monitor-view fire trigger and immutable payload view."""
    bits = Bundle(dict(payload_fields))
    interface = ReadyValid(
        clock=clock,
        valid=valid,
        ready=ready,
        bits=bits,
        role=Role.MONITOR,
        name=name,
        validate_directions=False,
    )
    return interface.fire, bits


def make_fire_monitor(
    *,
    clock: Any,
    valid: Any,
    ready: Any,
    payload_fields: Mapping[str, Any],
    name: str,
    capacity: int = 256,
) -> SamplingMonitor[dict[str, int]]:
    """SamplingMonitor capturing an immutable payload snapshot at fire."""
    trigger, bits = fire_trigger(
        clock=clock,
        valid=valid,
        ready=ready,
        payload_fields=payload_fields,
        name=name,
    )

    def capture(event: Any) -> dict[str, int]:
        return bundle_snapshot(bits)

    return SamplingMonitor(
        trigger,
        capture=capture,
        delivery="lossless",
        capacity=capacity,
    )


def make_value_monitor(
    *,
    clock: Any,
    valid: Any,
    payload_fields: Mapping[str, Any],
    name: str,
    capacity: int = 256,
) -> SamplingMonitor[dict[str, int]]:
    """SamplingMonitor capturing fields at DriveStable when valid==1."""
    bits = Bundle(dict(payload_fields))
    trigger = Value(valid, 1, sample=DriveStable(clock))

    def capture(event: Any) -> dict[str, int]:
        return bundle_snapshot(bits)

    return SamplingMonitor(
        trigger,
        capture=capture,
        delivery="lossless",
        capacity=capacity,
    )
