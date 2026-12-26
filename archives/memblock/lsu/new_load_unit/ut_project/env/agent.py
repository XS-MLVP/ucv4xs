"""Transaction-level environment for the real NewLoadUnit DUT.

One Execution owns the XCommClockBackend(dut.GetXClock()), every input driver,
the single rising-edge snapshot monitor and the formal coverage groups.
Tests call the transaction API here; they never drive or poll physical pins.
"""

from __future__ import annotations

from collections import deque
from typing import Any, Mapping

from toffee import (
    Bundle as ToffeeBundle,
    ClockCycles,
    Execution,
    XCommClockBackend,
)

from checker import (
    CheckerError,
    IDENTITY_ORACLE,
    TransactionLedger,
    UnexpectedResponseError,
    UnknownTransactionError,
    WritebackChecker,
)
from env.bundle import (
    GROUP_PORTS,
    OWNER_PORTS,
    PORT_SPECS,
    NewLoadUnitBundle,
)
from env.coverage_adapter import CoverageAdapter
from env.driver import LevelInputDriver, LdinDriver, ResetDriver
from env.monitor import build_output_monitor, decode_writeback
from transactions import (
    LDIN_PAYLOAD_FIELDS,
    CycleSnapshot,
    LdinRequest,
    PendingRequest,
    WritebackEvent,
)


class ResponseTimeoutError(CheckerError):
    """No writeback response arrived within the bounded cycle budget."""


_LEVEL_OWNERS: tuple[str, ...] = (
    "replay_driver",
    "redirect_driver",
    "context_driver",
    "tlb_driver",
    "pmp_driver",
    "dcache_driver",
    "forward_driver",
    "nuke_driver",
    "csr_driver",
)

_IDLE_OVERRIDES: dict[str, dict[str, int]] = {
    "dcache_driver": {"io_dcache_req_ready": 1},
}


class NewLoadUnitEnv:
    """Validated Bundle, unique drivers, monitor, checker and transaction API."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.bundle = NewLoadUnitBundle(dut)
        self.clock = dut.clock
        self.ledger = TransactionLedger()
        self.checker = WritebackChecker(self.ledger)
        self.backend: XCommClockBackend | None = None
        self.execution: Execution | None = None
        self.coverage_adapter: CoverageAdapter | None = None
        self.output_monitor: Any = None
        self.drivers: dict[str, Any] = {}
        self._owned_claims: dict[str, tuple[str, ...]] = {}
        self._response_queue: deque[WritebackEvent] = deque()
        self._events: list[WritebackEvent] = []
        self._snapshots: list[CycleSnapshot] = []
        self._last_snapshot: CycleSnapshot | None = None
        self._opened = False

    @property
    def last_snapshot(self) -> CycleSnapshot | None:
        return self._last_snapshot

    @property
    def snapshot_count(self) -> int:
        return len(self._snapshots)

    @property
    def events(self) -> tuple[WritebackEvent, ...]:
        return tuple(self._events)

    def _claim_ownership(self) -> None:
        claims: dict[str, tuple[str, ...]] = {}
        reset_names = ("reset",)
        ldin_names = tuple(
            name
            for name in OWNER_PORTS["ldin_driver"]
            if PORT_SPECS[name].direction == "input"
        )
        claims["clock_reset"] = reset_names
        claims["ldin_driver"] = ldin_names
        for owner in _LEVEL_OWNERS:
            names = tuple(
                name
                for name in OWNER_PORTS[owner]
                if PORT_SPECS[name].direction == "input"
            )
            if not names:
                raise CheckerError(f"owner {owner} has no input ports")
            claims[owner] = names
        all_inputs = {
            name
            for name, spec in PORT_SPECS.items()
            if spec.direction == "input" and name != "clock"
        }
        assigned: list[str] = []
        for owner, names in claims.items():
            assigned.extend(names)
        if len(assigned) != len(set(assigned)):
            raise CheckerError("input port assigned to more than one driver")
        if set(assigned) != all_inputs:
            missing = sorted(all_inputs - set(assigned))
            extra = sorted(set(assigned) - all_inputs)
            raise CheckerError(
                f"driver ownership mismatch: missing={missing[:20]}, extra={extra[:20]}"
            )
        for owner, names in claims.items():
            self.bundle.claim(owner, names)
            self._owned_claims[owner] = names

    def _release_claims(self) -> None:
        for owner in tuple(self._owned_claims):
            self.bundle.release(owner)
        self._owned_claims.clear()

    async def open(self) -> "NewLoadUnitEnv":
        if self._opened:
            raise RuntimeError("environment is already open")
        self.dut.InitClock("clock")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        # XCommClockBackend owns the XClock trigger source; use that exact
        # object for every phase trigger so Execution/coverage bindings match.
        self.clock = self.backend.clock

        ldin_payload = ToffeeBundle(
            {
                f"io_ldin_bits_{field}": self.bundle.bundle[f"io_ldin_bits_{field}"]
                for field in LDIN_PAYLOAD_FIELDS
            },
            path="NewLoadUnit.ldin_bits",
        )
        self.drivers = {
            "reset_driver": ResetDriver(
                clock=self.clock,
                reset=self.bundle.bundle["reset"],
                name="reset_driver",
            ),
            "ldin_driver": LdinDriver(
                clock=self.clock,
                valid=self.bundle.bundle["io_ldin_valid"],
                ready=self.bundle.bundle["io_ldin_ready"],
                payload_bundle=ldin_payload,
                name="ldin_driver",
            ),
        }
        for owner in _LEVEL_OWNERS:
            names = tuple(
                name
                for name in OWNER_PORTS[owner]
                if PORT_SPECS[name].direction == "input"
            )
            self.drivers[owner] = LevelInputDriver(
                clock=self.clock,
                names=names,
                signals=[self.bundle.bundle[name] for name in names],
                idle_values=_IDLE_OVERRIDES.get(owner),
                name=owner,
            )

        self._claim_ownership()
        self.coverage_adapter = CoverageAdapter(self.dut, self.clock)
        self.output_monitor = build_output_monitor(
            clock=self.clock,
            bound_bundle=self.bundle.bundle,
        )
        self.execution = Execution(
            self.backend,
            drivers=list(self.drivers.values()),
            monitors=[self.output_monitor],
            coverage=self.coverage_adapter.execution_coverage,
        )
        await self.execution.__aenter__()
        self._opened = True
        return self

    async def close(self) -> None:
        errors: list[BaseException] = []
        if self.execution is not None:
            try:
                await self.execution.__aexit__(None, None, None)
            except BaseException as error:
                errors.append(error)
            self.execution = None
        if self.backend is not None:
            try:
                self.backend.close()
            except BaseException as error:
                errors.append(error)
            self.backend = None
        self._release_claims()
        self._opened = False
        if errors:
            raise errors[0]

    async def __aenter__(self) -> "NewLoadUnitEnv":
        return await self.open()

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.close()

    async def _drain_snapshots(self) -> None:
        monitor = self.output_monitor
        if monitor is None:
            return
        while not monitor._queue.empty():
            transfer = await monitor.recv()
            self._on_snapshot(transfer.value)

    def _on_snapshot(self, snapshot: CycleSnapshot) -> None:
        self._last_snapshot = snapshot
        self._snapshots.append(snapshot)
        if len(self._snapshots) > 8192:
            del self._snapshots[:4096]
        if self.coverage_adapter is not None:
            self.coverage_adapter.sample_all_snapshots(snapshot)
        event = decode_writeback(snapshot)
        if event.has_any_event:
            self._events.append(event)
        uid = self.checker.on_event(event)
        if uid is not None:
            self._response_queue.append(event)

    async def reset(self, cycles: int = 2) -> Any:
        """Apply an explicit reset pulse through the reset driver."""
        event = await self.drivers["reset_driver"].pulse(cycles)
        await self._drain_snapshots()
        return event

    def emit(
        self,
        request: LdinRequest,
        *,
        expected_fields: Mapping[str, int] | None = None,
        oracle: str = IDENTITY_ORACLE,
    ) -> PendingRequest:
        """Emit one ldin request into the environment (offered, not accepted).

        This first transaction stage validates the request type/fields and
        records transaction intent plus its independent expected criteria.  It
        does not drive physical pins or advance the clock; call :meth:`accept`
        to drive the request and await the accepting handshake edge.
        """
        if not isinstance(request, LdinRequest):
            raise TypeError(f"emit requires LdinRequest, got {type(request).__name__}")
        if not self._opened:
            raise RuntimeError("environment is not open")
        self.ledger.record_offered(request)
        self.checker.register_request(
            request, expected_fields=expected_fields, oracle=oracle
        )
        return PendingRequest(
            request=request,
            emission_index=len(self.ledger.offered_uids()) - 1,
        )

    async def accept(self, handle: PendingRequest) -> Any:
        """Drive an emitted request and return its accepting rising edge.

        Acceptance is the actual ``io_ldin_valid && io_ldin_ready`` handshake
        edge; it is distinct from emission, response completion and finish.
        """
        if not isinstance(handle, PendingRequest):
            raise TypeError(f"accept requires PendingRequest, got {type(handle).__name__}")
        if handle.accepted:
            raise UnknownTransactionError(
                f"request uid {handle.request.uid} accepted more than once"
            )
        if self.ledger.entry(handle.request.uid).accepted:
            raise UnknownTransactionError(
                f"request uid {handle.request.uid} accepted more than once"
            )
        event = await self.drivers["ldin_driver"].send(handle.request)
        await self._drain_snapshots()
        self.ledger.record_accepted(handle.request.uid, event.tick)
        handle.accepted = True
        return event

    async def offer(
        self,
        request: LdinRequest,
        *,
        expected_fields: Mapping[str, int] | None = None,
        oracle: str = IDENTITY_ORACLE,
    ) -> Any:
        """Emit one request and await its accepting rising edge."""
        handle = self.emit(
            request, expected_fields=expected_fields, oracle=oracle
        )
        return await self.accept(handle)

    async def step(self, cycles: int = 1) -> CycleSnapshot | None:
        """Advance clock cycles through the Execution and drain snapshots."""
        if type(cycles) is not int or cycles < 0:
            raise ValueError("step cycles must be a non-negative int")
        for _ in range(cycles):
            await ClockCycles(self.clock, 1)
            await self._drain_snapshots()
        return self._last_snapshot

    async def receive(self, timeout_cycles: int = 20) -> WritebackEvent:
        """Return the first observed writeback event within a cycle budget."""
        if type(timeout_cycles) is not int or timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be a positive int")
        for _ in range(timeout_cycles):
            if self._response_queue:
                return self._response_queue.popleft()
            await ClockCycles(self.clock, 1)
            await self._drain_snapshots()
        if self._response_queue:
            return self._response_queue.popleft()
        raise ResponseTimeoutError(
            f"no writeback response within {timeout_cycles} cycles"
        )

    async def finish(
        self, timeout_cycles: int = 40, observe_cycles: int = 2
    ) -> dict[str, int]:
        """Settle accepted obligations without resetting or adding responses."""
        if type(timeout_cycles) is not int or timeout_cycles < 0:
            raise ValueError("timeout_cycles must be a non-negative int")
        if type(observe_cycles) is not int or observe_cycles < 0:
            raise ValueError("observe_cycles must be a non-negative int")
        remaining = timeout_cycles
        while self.ledger.outstanding_uids() and remaining > 0:
            await ClockCycles(self.clock, 1)
            await self._drain_snapshots()
            remaining -= 1
        summary = self.checker.validate_conservation()
        # Observe the contract tail; any extra or duplicate writeback is
        # rejected by the checker on the same consumption path.
        for _ in range(observe_cycles):
            await ClockCycles(self.clock, 1)
            await self._drain_snapshots()
        return summary

    def audit_static_coverage(self) -> None:
        """Sample the static observation-precision coverage group once."""
        if self.coverage_adapter is None:
            raise RuntimeError("environment is not open")
        self.coverage_adapter.sample_static_audit()

    def claim_inputs(self, owner: str, names) -> tuple[str, ...]:
        """Expose ownership claims for environment/checker self-checks."""
        return self.bundle.claim(owner, names)

    def release_inputs(self, owner: str) -> None:
        self.bundle.release(owner)


__all__ = ["NewLoadUnitEnv", "ResponseTimeoutError"]
