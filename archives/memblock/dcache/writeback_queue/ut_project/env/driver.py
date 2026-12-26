"""Toffee SignalDrivers for the WritebackQueue channels.

Each driver claims exactly the DUT input leaves of its channel through the
Bundle ownership registry.  Input values are driven with the generated pin's
write mode committed (Rise-written pins are committed with ImmSet), held
stable while ready is low, and withdrawn as a whole payload after the
accepting rising edge.  The environment supplies the single cycle stepper so
every handshake is sampled at the pre-edge DriveStable phase before the edge.
"""

from __future__ import annotations

from typing import Dict, Mapping, Tuple

from toffee import SignalDriver
from toffee.signals import write_signal

from transactions import WritebackRequest, validate_payload

from .bundle import PORT_SPECS


class DriverTimeoutError(TimeoutError):
    """Raised when an input handshake was not accepted within the cycle budget."""


def commit_level(signal, value: int) -> None:
    """Write a level input and commit a Rise-staged write immediately."""

    int_value = int(value)
    write_signal(signal, int_value)
    rise_check = getattr(signal, "IsRiseWrite", None)
    if callable(rise_check) and rise_check():
        signal.ImmSet(int_value)


def _input_names(owner: str) -> Tuple[str, ...]:
    return tuple(
        spec.name
        for spec in PORT_SPECS.values()
        if spec.owner == owner and spec.direction == "in"
    )


class ResetDriver(SignalDriver):
    """Owns the async reset input and drives a bounded pulse via env cycles."""

    def __init__(self, bundle):
        self.bundle = bundle
        super().__init__((bundle.reset,), name="reset_driver")
        bundle.ownership.claim_drive("clock_reset", ("reset",), token=self)

    async def send(self, cycles: int = 4, *, env=None):
        return await self.pulse(cycles=cycles, env=env)

    async def pulse(self, cycles: int = 4, *, env=None):
        if env is None:
            raise RuntimeError("ResetDriver requires the shared environment stepper")
        commit_level(self.bundle.reset, 1)
        for _ in range(max(1, int(cycles))):
            await env.step_cycle()
        commit_level(self.bundle.reset, 0)
        await env.step_cycle()


class RequestDriver(SignalDriver):
    """Unique driver for the upstream io_req valid/ready channel."""

    def __init__(self, bundle):
        self.bundle = bundle
        req = bundle.req
        self.bits = req.bits
        self.valid = req.valid
        self.ready = req.ready
        leaves = [req.valid] + [signal for _, signal in req.bits.leaves()]
        super().__init__(leaves, name="io_req_driver")
        bundle.ownership.claim_drive(
            "req_upstream", _input_names("req_upstream"), token=self
        )
        self._idle: Dict[str, int] = {
            "param": 0,
            "voluntary": 0,
            "hasData": 0,
            "corrupt": 0,
            "addr": 0,
            "data": 0,
        }

    def start(self, request: WritebackRequest | Mapping[str, int]) -> WritebackRequest:
        if isinstance(request, WritebackRequest):
            validated = request
        else:
            validated = validate_payload(dict(request))
        payload = validated.to_payload()
        for field in ("param", "voluntary", "hasData", "corrupt", "addr", "data"):
            commit_level(self.bits[field], payload[field])
        commit_level(self.valid, 1)
        return validated

    def withdraw(self) -> None:
        # Remove valid first, then withdraw the complete payload to idle.
        commit_level(self.valid, 0)
        for field, value in self._idle.items():
            commit_level(self.bits[field], value)

    async def send(
        self,
        request: WritebackRequest | Mapping[str, int],
        *,
        env,
        timeout_cycles: int = 20,
    ):
        validated = self.start(request)
        try:
            for _ in range(max(1, int(timeout_cycles))):
                snapshot = await env.step_cycle()
                if snapshot.req_fire:
                    return snapshot
            raise DriverTimeoutError(
                f"io_req request addr=0x{validated.addr:x} was not accepted "
                f"within {timeout_cycles} cycles"
            )
        finally:
            self.withdraw()


class DownstreamDriver(SignalDriver):
    """Peer driver for one symmetric C/D channel (release ready + grant)."""

    def __init__(self, bundle, channel: int):
        if channel not in (0, 1):
            raise ValueError(f"channel must be 0 or 1: {channel}")
        self.bundle = bundle
        self.channel = channel
        self.release = bundle.release[channel]
        self.grant = bundle.grant[channel]
        self.owner = f"channel_{channel}"
        signals = [self.release.ready, self.grant.valid, self.grant.bits.source]
        super().__init__(signals, name=f"channel_{channel}_driver")
        bundle.ownership.claim_drive(
            self.owner, _input_names(self.owner), token=self
        )

    def set_release_ready(self, ready: int) -> None:
        commit_level(self.release.ready, 1 if ready else 0)

    def set_grant_inputs(self, valid: int, source: int) -> None:
        source = int(source)
        if not 0 <= source < (1 << 6):
            raise ValueError(f"grant source out of 6-bit range: {source}")
        commit_level(self.grant.bits.source, source)
        commit_level(self.grant.valid, 1 if valid else 0)

    def start_grant(self, source: int) -> int:
        source = int(source)
        if not 0 <= source < (1 << 6):
            raise ValueError(f"grant source out of 6-bit range: {source}")
        commit_level(self.grant.bits.source, source)
        commit_level(self.grant.valid, 1)
        return source

    def withdraw_grant(self) -> None:
        commit_level(self.grant.valid, 0)
        commit_level(self.grant.bits.source, 0)

    async def send(self, source: int, *, env, timeout_cycles: int = 20):
        source = self.start_grant(source)
        try:
            for _ in range(max(1, int(timeout_cycles))):
                snapshot = await env.step_cycle()
                if snapshot.grant[self.channel].fire:
                    return snapshot
            raise DriverTimeoutError(
                f"channel_{self.channel} grant source=0x{source:x} was not "
                f"accepted within {timeout_cycles} cycles"
            )
        finally:
            self.withdraw_grant()


class MissCheckDriver(SignalDriver):
    """Driver for the four combinational miss-conflict check inputs."""

    def __init__(self, bundle):
        self.bundle = bundle
        self.channels = tuple(bundle.miss_conflict_check)
        signals = []
        for entry in self.channels:
            signals.extend((entry.valid, entry.bits))
        super().__init__(signals, name="miss_conflict_check_driver")
        for index in range(4):
            owner = f"miss_check_{index}"
            bundle.ownership.claim_drive(
                owner, _input_names(owner), token=self
            )

    def drive_check(self, channel: int, valid: int, bits: int) -> None:
        if not 0 <= channel < 4:
            raise ValueError(f"miss check channel must be 0..3: {channel}")
        bits = int(bits)
        if not 0 <= bits < (1 << 48):
            raise ValueError(f"miss check address out of 48-bit range: {bits}")
        entry = self.channels[channel]
        commit_level(entry.bits, bits)
        commit_level(entry.valid, 1 if valid else 0)

    async def send(self, request) -> None:
        channel, valid, bits = request
        self.drive_check(int(channel), int(valid), int(bits))


__all__ = [
    "DownstreamDriver",
    "DriverTimeoutError",
    "MissCheckDriver",
    "RequestDriver",
    "ResetDriver",
    "commit_level",
]
