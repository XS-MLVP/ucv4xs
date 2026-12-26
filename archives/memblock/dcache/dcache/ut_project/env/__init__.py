"""DCache transaction environment bound to one real native DUT.

Responsibilities:
* `env.bundle`: full real-port Bundle, direction/width validation and static
  unique ownership manifest.
* `env.drivers`: one SignalDriver per owner group; Toffee claims each pin
  once through `Reactor.claim_driver`.
* `env.monitor`: single SamplingMonitor capturing all exported pins on each
  rising edge into an immutable `Snapshot`.
* `checker.DCacheChecker`: independent byte oracle, direct Scoreboard
  comparisons and per-UID completion obligations.

The root `conftest.py` registers this environment through the `env` fixture;
tests call only the public transaction methods below and never drive raw pins
or advance the Execution directly.  Request semantics are split into four
observable stages: offered (request driven), accepted (valid&&ready rising
edge), responded (response observed/compared) and completed/finished (bounded
obligation ledger settled; `finish` never fabricates responses).
"""

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass
from typing import Any

from toffee import ClockCycles, Execution

from coverage import bind_raw_signal_group
from checker import CheckerError, DCacheChecker
from transactions import (
    AtomicRequest,
    CMORequest,
    L2Grant,
    L2GrantData,
    L2ReleaseAck,
    LoadRequest,
    PrefetchRequest,
    ProbeRequest,
    StoreRequest,
)

from .bundle import (
    DCacheBundle,
    INPUT_OWNERS,
    OwnershipError,
    validate_ownership,
)
from .drivers import build_drivers
from .monitor import DCacheSamplingMonitor, Snapshot

__all__ = [
    "DCacheEnv",
    "ApiTimeoutError",
    "RequestReceipt",
    "L2ARequestObservation",
]


class ApiTimeoutError(TimeoutError):
    """A bounded transaction API wait did not observe the expected event."""


@dataclass(frozen=True)
class RequestReceipt:
    """Actual offer/accept record returned by a request transaction API.

    The receipt is produced only after the monitor observed the request pins
    on real rising edges: first valid snapshot = offered cycle, valid&&ready
    snapshot = accepted cycle.  It says nothing about response completion.
    """

    kind: str
    uid: int
    lane: int | None
    offered_cycle: int
    accepted_cycle: int
    wait_cycles: int
    accepted_valid: bool
    accepted_ready: bool

    @property
    def obligation(self) -> tuple[str, int]:
        return (self.kind, self.uid)

    @property
    def accepted(self) -> bool:
        return (
            self.accepted_valid
            and self.accepted_ready
            and self.offered_cycle <= self.accepted_cycle
        )


@dataclass(frozen=True)
class L2ARequestObservation:
    """Actual A-channel request handshake observed from immutable snapshots."""

    channel: int
    cycle: int
    opcode: int
    param: int
    size: int
    address: int
    source: int
    snapshot: Snapshot


class DCacheEnv:
    """Transaction environment with unique drivers, monitor and checker."""

    def __init__(self, dut: Any, backend: Any) -> None:
        validate_ownership()
        self.dut = dut
        self.backend = backend
        self.clock = dut.clock
        self.bundle = DCacheBundle.from_dut(dut)
        self.drivers = build_drivers(self.clock, self.bundle)
        self.monitor = DCacheSamplingMonitor(self.clock, self.bundle)
        self.checker = DCacheChecker()
        self.execution: Execution | None = None
        self.raw_coverage = None
        self._snapshots: deque[Snapshot] = deque(maxlen=256)
        self._consumed = 0
        self._uid_counter = 0
        self._l2_source_lines: dict[int, int] = {}
        self._drain_lock = asyncio.Lock()
        self._validate_driver_partition()

    # -- construction checks ---------------------------------------------
    def _validate_driver_partition(self) -> None:
        owned: dict[str, str] = {}
        for driver in self.drivers.values():
            for pin in driver.field_names:
                if pin in owned:
                    raise OwnershipError(
                        f"pin {pin} owned by both {owned[pin]} and {driver.owner}"
                    )
                owned[pin] = driver.owner
        expected = {
            pin: owner
            for pin, owner in INPUT_OWNERS.items()
            if owner != "xclock_backend"
        }
        missing = sorted(set(expected) - set(owned))
        extra = sorted(set(owned) - set(expected))
        wrong = sorted(
            pin for pin in set(expected) & set(owned) if expected[pin] != owned[pin]
        )
        if missing or extra or wrong:
            raise OwnershipError(
                f"driver partition mismatch: missing={missing[:6]} "
                f"extra={extra[:6]} wrong={wrong[:6]}"
            )
        if "clock" in owned:
            raise OwnershipError("clock pin must be owned by xclock_backend only")

    async def __aenter__(self) -> "DCacheEnv":
        self.raw_coverage = bind_raw_signal_group(self.backend.clock, self.dut)
        self.execution = Execution(
            self.backend,
            drivers=list(self.drivers.values()),
            monitors=[self.monitor],
            coverage=[self.raw_coverage],
        )
        await self.execution.__aenter__()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        if self.execution is not None:
            await self.execution.__aexit__(exc_type, exc, traceback)
            self.execution = None

    # -- monitor snapshot consumption ------------------------------------
    async def _drain(self) -> None:
        # Serialize snapshot consumption so concurrent multi-lane drivers do
        # not race on the same monitor transfer queue.
        async with self._drain_lock:
            while self._consumed < self.monitor.cycle:
                transfer = await self.monitor.recv()
                self._consumed += 1
                self._snapshots.append(transfer.value)

    @property
    def last_snapshot(self) -> Snapshot | None:
        return self._snapshots[-1] if self._snapshots else None

    def snapshots(self) -> tuple[Snapshot, ...]:
        return tuple(self._snapshots)

    def _pin_u(self, snapshot: Snapshot, pin: str) -> int:
        if pin not in snapshot.values:
            raise CheckerError(f"snapshot has no pin {pin!r} at cycle {snapshot.cycle}")
        if not snapshot.known(pin):
            raise CheckerError(f"pin {pin} is unknown at cycle {snapshot.cycle}")
        return snapshot.u(pin)

    async def advance(self, cycles: int = 1) -> list[Snapshot]:
        """Advance exactly `cycles` rising edges and consume their snapshots."""

        if cycles < 0:
            raise ValueError("cycle count must be nonnegative")
        produced: list[Snapshot] = []
        for _ in range(cycles):
            await ClockCycles(self.clock, 1)
            await self._drain()
            if not self._snapshots:
                raise RuntimeError("monitor produced no snapshot for a rising edge")
            produced.append(self._snapshots[-1])
        return produced

    def _next_uid(self, uid: int | None) -> int:
        if uid:
            return int(uid)
        self._uid_counter += 1
        return self._uid_counter

    # -- reset and transaction APIs --------------------------------------
    async def reset(self, cycles: int = 4, release_cycles: int = 2) -> Snapshot:
        self.checker.reset_obligations()
        self._l2_source_lines.clear()
        await self.drivers["reset"].apply_reset(cycles=cycles, release_cycles=release_cycles)
        await self._drain()
        if self.last_snapshot is None:
            raise RuntimeError("reset produced no monitor snapshot")
        return self.last_snapshot

    async def _send_request(
        self,
        *,
        kind: str,
        uid: int,
        driver_key: str,
        request: Any,
        valid_pin: str,
        ready_pin: str,
        lane: int | None = None,
    ) -> RequestReceipt:
        obligation = (kind, uid)
        self.checker.note_offered(obligation, kind)
        start_cycle = self.monitor.cycle
        await self.drivers[driver_key].send(request)
        await self._drain()
        window = [snap for snap in self.snapshots() if snap.cycle > start_cycle]
        valid_snaps = [
            snap for snap in window if self._pin_u(snap, valid_pin) == 1
        ]
        accepted_snaps = [
            snap for snap in valid_snaps if self._pin_u(snap, ready_pin) == 1
        ]
        if not valid_snaps:
            raise ApiTimeoutError(
                f"{kind} uid={uid}: offer not observed on {valid_pin}"
            )
        if not accepted_snaps:
            # The monitor samples at the rising edge after registered DUT
            # outputs update.  A single-cycle ready that drops on acceptance
            # (for example CMOUnit io_req_ready = state==0) is visible as 1 on
            # the preceding snapshot; combine that pre-edge ready with the
            # valid snapshot to recover the real handshake record.
            by_cycle = {snap.cycle: snap for snap in self.snapshots()}
            for snap in valid_snaps:
                prev = by_cycle.get(snap.cycle - 1)
                if prev is not None and self._pin_u(prev, ready_pin) == 1:
                    accepted_snaps.append(snap)
                    break
        if not accepted_snaps:
            raise ApiTimeoutError(
                f"{kind} uid={uid}: valid observed but no ready handshake on {ready_pin}"
            )
        offered_cycle = int(valid_snaps[0].cycle)
        accepted_cycle = int(accepted_snaps[-1].cycle)
        self.checker.note_accepted(obligation, accepted_cycle)
        return RequestReceipt(
            kind=kind,
            uid=uid,
            lane=lane,
            offered_cycle=offered_cycle,
            accepted_cycle=accepted_cycle,
            wait_cycles=accepted_cycle - start_cycle,
            accepted_valid=True,
            accepted_ready=True,
        )

    async def send_load(self, request: LoadRequest) -> RequestReceipt:
        if request.lane not in (0, 1, 2):
            raise ValueError(f"invalid load lane {request.lane}")
        uid = self._next_uid(request.uid or None)
        prefix = f"io_lsu_load_{request.lane}_req_"
        return await self._send_request(
            kind="load",
            uid=uid,
            driver_key=f"load{request.lane}",
            request=request,
            valid_pin=prefix + "valid",
            ready_pin=prefix + "ready",
            lane=request.lane,
        )

    async def send_store(self, request: StoreRequest) -> RequestReceipt:
        uid = self._next_uid(request.uid or None)
        receipt = await self._send_request(
            kind="store",
            uid=uid,
            driver_key="store",
            request=request,
            valid_pin="io_lsu_store_req_valid",
            ready_pin="io_lsu_store_req_ready",
        )
        self.checker.memory.apply_store(request.addr, request.data, request.mask)
        return receipt

    async def send_atomic(self, request: AtomicRequest) -> RequestReceipt:
        uid = self._next_uid(request.uid or None)
        return await self._send_request(
            kind="atomic",
            uid=uid,
            driver_key="atomic",
            request=request,
            valid_pin="io_lsu_atomics_req_valid",
            ready_pin="io_lsu_atomics_req_ready",
        )

    async def send_cmo(self, request: CMORequest) -> RequestReceipt:
        uid = self._next_uid(request.uid or None)
        return await self._send_request(
            kind="cmo",
            uid=uid,
            driver_key="cmo",
            request=request,
            valid_pin="io_cmoOpReq_valid",
            ready_pin="io_cmoOpReq_ready",
        )

    async def send_prefetch(self, request: PrefetchRequest) -> RequestReceipt:
        uid = self._next_uid(request.uid or None)
        return await self._send_request(
            kind="prefetch",
            uid=uid,
            driver_key="prefetch",
            request=request,
            valid_pin="io_prefetch_req_valid",
            ready_pin="io_prefetch_req_ready",
        )

    # -- L2 manager peer methods -----------------------------------------
    async def send_probe(self, probe: ProbeRequest):
        event = await self.drivers["l2"].send_probe(probe)
        await self._drain()
        return event

    async def send_grant_data(self, grant: L2GrantData, *, line_address: int | None = None):
        events = await self.drivers["l2"].send_grant_data(grant)
        await self._drain()
        install_line = line_address
        if install_line is None and grant.denied == 0 and grant.corrupt == 0:
            install_line = self._l2_source_lines.get(int(grant.source))
        if install_line is not None:
            self.checker.memory.write_line(install_line, grant.data)
        return events

    async def send_grant(self, grant: L2Grant):
        event = await self.drivers["l2"].send_grant(grant)
        await self._drain()
        return event

    async def send_release_ack(self, ack: L2ReleaseAck):
        event = await self.drivers["l2"].send_release_ack(ack)
        await self._drain()
        return event

    async def send_d_ack(
        self,
        *,
        channel: int,
        source: int,
        denied: int = 0,
        corrupt: int = 0,
        param: int = 0,
        size: int = 6,
        sink: int = 0,
    ):
        """Send a TileLink D Ack (opcode 8) for the CMO environment peer.

        The DCache CMO unit consumes a D response whose opcode is 8; the
        candidate response domain is inferred from the current RTL and the
        CMO request/response contract remains open in the verification spec.
        """
        event = await self.drivers["l2"].send_d_raw(
            channel,
            opcode=8,
            source=source,
            param=param,
            size=size,
            sink=sink,
            denied=denied,
            corrupt=corrupt,
            label="l2_d_ack",
        )
        await self._drain()
        return event

    def set_l2_ready(self, channel: int, **kwargs: int) -> None:
        self.drivers["l2"].set_ready(channel, **kwargs)

    def set_cmo_resp_ready(self, ready: int) -> None:
        self.drivers["cmo"].set_resp_ready(ready)

    # -- bounded observation APIs ----------------------------------------
    async def wait_for_l2_a_request(
        self, *, channel: int | None = None, timeout_cycles: int = 32
    ) -> L2ARequestObservation:
        """Wait for a real A-channel handshake on the selected/any channel."""

        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        if channel is not None and channel not in (0, 1):
            raise ValueError("channel must be 0, 1 or None")
        channels = (0, 1) if channel is None else (channel,)
        for index in range(timeout_cycles + 1):
            if index == 0 and self.last_snapshot is not None:
                snapshot = self.last_snapshot
            else:
                snapshot = (await self.advance(1))[-1]
            for ch in channels:
                prefix = f"auto_client_nodes_out_{ch}_a_"
                if self._pin_u(snapshot, prefix + "valid") and self._pin_u(
                    snapshot, prefix + "ready"
                ):
                    observation = L2ARequestObservation(
                        channel=ch,
                        cycle=snapshot.cycle,
                        opcode=self._pin_u(snapshot, prefix + "bits_opcode"),
                        param=self._pin_u(snapshot, prefix + "bits_param"),
                        size=self._pin_u(snapshot, prefix + "bits_size"),
                        address=self._pin_u(snapshot, prefix + "bits_address"),
                        source=self._pin_u(snapshot, prefix + "bits_source"),
                        snapshot=snapshot,
                    )
                    self._l2_source_lines[observation.source] = observation.address
                    return observation
        raise ApiTimeoutError(
            f"L2 A request not observed within {timeout_cycles} cycles on {channels}"
        )

    def check_l2_a_request(self, observation: L2ARequestObservation, request: Any, **kwargs: Any) -> None:
        """Compare observed A request fields against input/protocol expectation."""

        self.checker.check_l2_a_request(observation, request, **kwargs)

    def check_load_response(
        self,
        snapshot: Snapshot,
        *,
        lane: int,
        address: int,
        mask: int,
        context: str = "load-response",
    ) -> int:
        """Compare mask-selected response bytes at `snapshot` to O-BYTE."""

        if lane not in (0, 1, 2):
            raise ValueError(f"invalid load lane {lane}")
        return self.checker.check_load_window(
            snapshot,
            f"io_lsu_load_{lane}_resp_bits_data",
            address=address,
            mask16=mask,
            context=context,
        )

    # -- obligation lifecycle --------------------------------------------
    def record_response(self, uid: Any, *, cycle: int | None = None, detail: str = "") -> None:
        """Record observed/compared response distinct from completion."""

        self.checker.note_responded(
            uid, self.monitor.cycle if cycle is None else cycle, detail
        )

    def complete_obligation(self, uid: Any, cycle: int | None = None) -> None:
        self.checker.note_completed(uid, self.monitor.cycle if cycle is None else cycle)

    def cancel_obligation(self, uid: Any, detail: str = "") -> None:
        self.checker.note_cancelled(uid, self.monitor.cycle, detail)

    def obligation_status(self) -> dict[str, Any]:
        return self.checker.status()

    def outstanding_obligations(self) -> tuple[Any, ...]:
        return self.checker.outstanding()

    async def finish(self, *, timeout_cycles: int = 40, observe_cycles: int = 2) -> Snapshot:
        if observe_cycles:
            await self.advance(observe_cycles)
        self.checker.finish(
            timeout_cycles=timeout_cycles, observe_cycles=observe_cycles
        )
        if self.last_snapshot is None:
            raise RuntimeError("finish observed no monitor snapshot")
        return self.last_snapshot
