"""Unique Toffee drivers for TL requests, reset, and error-source inputs."""

from __future__ import annotations

from typing import Any, Iterable

from toffee.data import Bundle
from toffee.signals import signal_width
from toffee.sync_drivers import ClockCycles, SyncDriver
from toffee.sync_drivers import SignalDriver

from suites.cache.l2.testbenches.reri_error_adapter.env.bundle import (
    DRIVER_PORT_GROUPS,
    INPUT_SCHEMA,
    PortClaims,
    ReriErrorAdapterBundle,
)
from suites.cache.l2.testbenches.reri_error_adapter.transactions import ErrorEvent, TlRequest


def _leaves(bundle: Bundle):
    return tuple(signal for _, signal in bundle.leaves())


class ResetDriver(SignalDriver[bool]):
    """The sole driver of the asynchronous active-high reset input."""

    def __init__(
        self,
        dut: Any,
        bundle: ReriErrorAdapterBundle,
        claims: PortClaims,
    ) -> None:
        self.bits = Bundle.bind(
            dut,
            {"reset": INPUT_SCHEMA["reset"]},
            path="reri_error_adapter.reset",
        )
        self.claims = claims
        super().__init__(_leaves(self.bits), name="reset_driver")
        claims.claim("environment", DRIVER_PORT_GROUPS["environment"])

    def drive(self, value: int) -> None:
        self.bits.drive({"reset": int(bool(value))})

    async def send(self, value: bool) -> None:
        """Apply a reset level without advancing time."""

        self.drive(int(bool(value)))

    async def __aenter__(self) -> "ResetDriver":
        await super().__aenter__()
        self.drive(0)
        return self

    def close(self) -> None:
        self.drive(0)
        super().close()
        self.claims.release("environment")


class TlTransactionDriver(SyncDriver[TlRequest]):
    """Drive one complete A offer and the paired D-ready value for one cycle."""

    _idle = {
        "a": {
            "valid": 0,
            "bits": {
                "opcode": 0,
                "size": 0,
                "source": 0,
                "address": 0,
                "mask": 0,
                "data": 0,
            },
        },
        "d": {"ready": 0},
    }

    def __init__(
        self,
        dut: Any,
        bundle: ReriErrorAdapterBundle,
        claims: PortClaims,
    ) -> None:
        self.clock = bundle.ports["clock"]
        self.bits = Bundle.bind(
            dut,
            {"a": INPUT_SCHEMA["a"], "d": INPUT_SCHEMA["d"]},
            path="reri_error_adapter.tl_driver",
        )
        self.claims = claims
        super().__init__(_leaves(self.bits), name="tl_driver", max_active=1)
        claims.claim("tl_driver", DRIVER_PORT_GROUPS["tl_driver"])

    @staticmethod
    def _encode_fields(
        *,
        a_valid: int,
        d_ready: int,
        opcode: int,
        size: int,
        source: int,
        address: int,
        mask: int,
        data: int,
    ) -> dict[str, Any]:
        return {
            "a": {
                "valid": int(bool(a_valid)),
                "bits": {
                    "opcode": opcode,
                    "size": size,
                    "source": source,
                    "address": address,
                    "mask": mask,
                    "data": data,
                },
            },
            "d": {"ready": int(bool(d_ready))},
        }

    @classmethod
    def _encode(cls, request: TlRequest) -> dict[str, Any]:
        return cls._encode_fields(
            a_valid=1,
            d_ready=request.d_ready,
            opcode=request.opcode,
            size=request.size,
            source=request.source,
            address=request.address,
            mask=request.mask,
            data=request.data,
        )

    def drive_now(
        self,
        *,
        a_valid: int,
        d_ready: int,
        opcode: int = 0,
        size: int = 0,
        source: int = 0,
        address: int = 0,
        mask: int = 0,
        data: int = 0,
    ) -> None:
        """Validate and write one raw TL channel state without advancing time."""

        fields = {
            "a_valid": (a_valid, 1),
            "d_ready": (d_ready, 1),
            "opcode": (opcode, 4),
            "size": (size, 2),
            "source": (source, 5),
            "address": (address, 30),
            "mask": (mask, 8),
            "data": (data, 64),
        }
        for name, (value, width) in fields.items():
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} must be an integer")
            if not 0 <= value < (1 << width):
                raise ValueError(f"{name}={value} exceeds {width}-bit range")
        self.bits.drive(
            self._encode_fields(
                a_valid=a_valid,
                d_ready=d_ready,
                opcode=opcode,
                size=size,
                source=source,
                address=address,
                mask=mask,
                data=data,
            )
        )

    async def drive_channel(
        self,
        *,
        a_valid: int,
        d_ready: int,
        opcode: int = 0,
        size: int = 0,
        source: int = 0,
        address: int = 0,
        mask: int = 0,
        data: int = 0,
    ) -> None:
        """Drive one raw, width-checked TL channel state for an open-domain probe."""

        self.drive_now(
            a_valid=a_valid,
            d_ready=d_ready,
            opcode=opcode,
            size=size,
            source=source,
            address=address,
            mask=mask,
            data=data,
        )
        await ClockCycles(self.clock, 1)

    async def __aenter__(self) -> "TlTransactionDriver":
        await super().__aenter__()
        self.bits.drive(self._idle)
        return self

    async def _drive_one(self, request: TlRequest):
        self.bits.drive(self._encode(request))
        return await ClockCycles(self.clock, 1)

    def idle(self) -> None:
        """Deassert the full A payload and D-ready after the snapshot is consumed."""

        self.bits.drive(self._idle)

    def close(self) -> None:
        self.idle()
        super().close()
        self.claims.release("tl_driver")


class ErrorEventDriver(SyncDriver[tuple[ErrorEvent, ...]]):
    """Sole driver of the four error-source inputs; emits bounded one-cycle pulses."""

    _idle = {
        "source0": {
            "valid": 0,
            "paddr": 0,
            "severity": 0,
            "error_source": 0,
        },
        "source1": {
            "valid": 0,
            "paddr": 0,
            "severity": 0,
            "error_source": 0,
        },
        "source2": {"valid": 0, "paddr": 0, "severity": 0},
        "source3": {
            "valid": 0,
            "paddr": 0,
            "severity": 0,
            "error_source": 0,
        },
    }

    def __init__(
        self,
        dut: Any,
        bundle: ReriErrorAdapterBundle,
        claims: PortClaims,
    ) -> None:
        self.clock = bundle.ports["clock"]
        self.bits = Bundle.bind(
            dut,
            INPUT_SCHEMA["errors"],
            path="reri_error_adapter.error_driver",
        )
        self.claims = claims
        super().__init__(_leaves(self.bits), name="error_driver", max_active=1)
        for group in (
            "error_source_0",
            "error_source_1",
            "error_source_2",
            "error_source_3",
        ):
            claims.claim("error_driver", DRIVER_PORT_GROUPS[group])

    @classmethod
    def _encode(
        cls, events: Iterable[ErrorEvent]
    ) -> dict[str, Any]:
        selected = tuple(events)
        if len({event.source for event in selected}) != len(selected):
            raise ValueError("at most one error event per source may be driven per cycle")
        encoded = {
            name: dict(values)
            for name, values in cls._idle.items()
        }
        for event in selected:
            target = encoded[f"source{event.source}"]
            target["valid"] = 1
            target["paddr"] = event.paddr
            target["severity"] = event.severity
            if event.source != 2:
                target["error_source"] = event.error_source
        return encoded

    async def __aenter__(self) -> "ErrorEventDriver":
        await super().__aenter__()
        self.bits.drive(self._idle)
        return self

    def drive_now(self, events: Iterable[ErrorEvent]) -> tuple[ErrorEvent, ...]:
        """Write one validated error-event pulse set without advancing time."""

        selected = tuple(events)
        self.bits.drive(self._encode(selected))
        return selected

    async def _drive_one(self, events: tuple[ErrorEvent, ...]):
        self.drive_now(events)
        return await ClockCycles(self.clock, 1)

    def idle(self) -> None:
        """Deassert every error-source field after its snapshot is consumed."""

        self.bits.drive(self._idle)

    def close(self) -> None:
        self.idle()
        super().close()
        for group in (
            "error_source_0",
            "error_source_1",
            "error_source_2",
            "error_source_3",
        ):
            self.claims.release("error_driver")


__all__ = [
    "ErrorEventDriver",
    "ResetDriver",
    "TlTransactionDriver",
]
