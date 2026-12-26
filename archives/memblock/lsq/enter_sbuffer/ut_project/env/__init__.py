"""Transaction environment for EnterSbufferQueue.

One EnterSbufferEnv owns the real DUT binding, one Execution with
XCommClockBackend(dut.GetXClock()), the single input driver, the per-cycle
SamplingMonitor, the independent checker and the formal coverage holder.
Tests talk to env methods/transactions only; tests never drive or poll physical
pins or advance the clock directly.
"""

from __future__ import annotations

from typing import Any

from toffee import Execution, XCommClockBackend, DriveStable, RisingEdge
from toffee.events import LogicValue

from coverage import create_formal_coverage
from dut.EnterSbufferQueue import DUTEnterSbufferQueue

from .bundle import (
    EnterSbufferPorts,
    PortBindingError,
    PortOwnershipError,
    PortSpec,
    bind_dut_ports,
    build_schema,
    build_specs,
)
from .driver import DriverTimeoutError, EnterSbufferDriver
from .monitor import EnterSbufferCycleMonitor

from checker import EnterSbufferChecker
from transactions import (
    CompletedTransfer,
    CycleSnapshot,
    EnvironmentProtocolError,
    InputOffer,
    LegalDomainError,
    OfferResult,
    Payload,
    Request,
)


def _to_int(value: Any) -> int:
    if isinstance(value, LogicValue):
        return value.as_int()
    return int(value)


class EnterSbufferEnv:
    """Own one real DUT simulation and expose transaction-level operations."""

    def __init__(self, dut: DUTEnterSbufferQueue) -> None:
        self.dut = dut
        self.ports: EnterSbufferPorts = bind_dut_ports(dut)
        # The generated wrapper exposes InitClock("clock"); without this the
        # XClock half-steps do not toggle the RTL clock pin.
        dut.InitClock("clock")
        self.backend = XCommClockBackend(dut.GetXClock())
        self.clock = self.backend.clock
        self.coverage_holder = create_formal_coverage()
        self.checker = EnterSbufferChecker(coverage=self.coverage_holder)
        self.driver = EnterSbufferDriver(
            self.ports,
            self.clock,
            self.backend,
            checker=self.checker,
        )
        self.monitor = EnterSbufferCycleMonitor(
            self.clock,
            self._build_snapshot,
            observer=self.checker.observe,
        )
        # The formal coverage groups in coverage.py are transaction-sampled;
        # they are not direct signal-bound groups and therefore are not passed
        # to Execution(coverage=...).  They remain attached to this env/checker
        # and are sampled from the same immutable CycleSnapshot path.
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        self._entered = False
        self._closed = False
        self._completion_cursor = 0
        self.cleanup_errors: tuple[BaseException, ...] = ()

    async def __aenter__(self) -> "EnterSbufferEnv":
        await self.execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        cleanup_errors: list[BaseException] = []
        try:
            await self.execution.__aexit__(exc_type, exc, traceback)
        except BaseException as error:
            if error is not exc and not self._is_observed_checker_error(error):
                cleanup_errors.append(error)
        finally:
            if not self._closed:
                self._closed = True
                close = getattr(self.backend, "close", None)
                if callable(close):
                    try:
                        close()
                    except BaseException as error:
                        if not self._is_observed_checker_error(error):
                            cleanup_errors.append(error)
        self.cleanup_errors = tuple(cleanup_errors)
        if not cleanup_errors:
            return None
        if exc is not None:
            # Keep the observed body first error primary; independent cleanup
            # errors stay recorded on it and on cleanup_errors instead of
            # replacing the original failure.
            for error in cleanup_errors:
                add_note = getattr(exc, "add_note", None)
                if callable(add_note):
                    add_note(
                        f"independent cleanup error: "
                        f"{type(error).__name__}: {error}"
                    )
            return None
        primary = cleanup_errors[0]
        for error in cleanup_errors[1:]:
            add_note = getattr(primary, "add_note", None)
            if callable(add_note):
                add_note(
                    f"additional cleanup error: "
                    f"{type(error).__name__}: {error}"
                )
        raise primary

    @property
    def completed(self) -> tuple[CompletedTransfer, ...]:
        return self.checker.completed

    @property
    def queue_uids(self) -> tuple[int, ...]:
        return self.checker.queue_uids

    @property
    def offered_uids(self) -> tuple[int, ...]:
        return self.checker.offered_uids

    @property
    def accepted_uids(self) -> tuple[int, ...]:
        return self.checker.accepted_uids

    @property
    def completed_uids(self) -> tuple[int, ...]:
        return self.checker.completed_uids

    @property
    def cancelled_uids(self) -> tuple[int, ...]:
        return self.checker.cancelled_uids

    def ledger(self) -> dict[str, Any]:
        return self.checker.ledger()

    def _is_observed_checker_error(self, error: BaseException) -> bool:
        first = self.checker.first_error
        if first is None:
            return False
        seen: set[int] = set()
        cursor: BaseException | None = error
        while cursor is not None and id(cursor) not in seen:
            if cursor is first:
                return True
            seen.add(id(cursor))
            cursor = cursor.__cause__ or cursor.__context__
        return False

    def _raise_checker_error(self) -> None:
        """Propagate an observed comparison failure in the driving call."""
        error = self.checker.first_error
        if error is not None:
            raise error

    def _build_snapshot(self, event: Any) -> CycleSnapshot:
        raw = self.ports.bundle.sample().as_dict()

        def payload(channel: str) -> Payload:
            bits = raw[channel]["bits"]
            return Payload(
                addr=_to_int(bits["addr"]),
                vaddr=_to_int(bits["vaddr"]),
                data=_to_int(bits["data"]),
                mask=_to_int(bits["mask"]),
                wline=_to_int(bits["wline"]),
            )

        return CycleSnapshot(
            tick=int(event.tick),
            reset=_to_int(raw["reset"]),
            in_valid=(
                _to_int(raw["from_deq0"]["valid"]),
                _to_int(raw["from_deq1"]["valid"]),
            ),
            in_ready=(
                _to_int(raw["from_deq0"]["ready"]),
                _to_int(raw["from_deq1"]["ready"]),
            ),
            in_payload=(payload("from_deq0"), payload("from_deq1")),
            in_credit=(
                _to_int(raw["from_deq0"]["bits"]["deqPtrMove"]),
                1,
            ),
            out_ready=(
                _to_int(raw["to_sbuffer0"]["ready"]),
                _to_int(raw["to_sbuffer1"]["ready"]),
            ),
            out_valid=(
                _to_int(raw["to_sbuffer0"]["valid"]),
                _to_int(raw["to_sbuffer1"]["valid"]),
            ),
            out_payload=(payload("to_sbuffer0"), payload("to_sbuffer1")),
            deq_ptr_move=(
                _to_int(raw["deq_ptr_move_0"]),
                _to_int(raw["deq_ptr_move_1"]),
            ),
            empty=_to_int(raw["empty"]),
        )

    def set_ready(self, lane0: Any, lane1: Any) -> None:
        self.driver.set_ready(lane0, lane1)

    async def reset(self, cycles: int = 1, *, phase: str = "outside") -> None:
        """Assert async-high reset through the driver without calling Step.

        phase="outside" asserts and releases at the falling-stable phase away
        from the rising edge.  phase="near_edge" asserts reset at the stable
        phase just before a rising edge and releases it immediately after the
        held rising edge; the reset phase contract itself remains open.
        """
        if isinstance(cycles, bool) or not isinstance(cycles, int) or cycles <= 0:
            raise ValueError("reset cycles must be a positive integer")
        if phase not in ("outside", "near_edge"):
            raise ValueError(f"unsupported reset phase: {phase!r}")
        if phase == "outside":
            self.checker.record_reset_phase("outside", "outside")
            await self.driver._align_falling()
            self.driver.set_reset(1)
            for _ in range(cycles):
                await DriveStable(self.clock)
                await RisingEdge(self.clock)
            await self.driver._align_falling()
            self.driver.set_reset(0)
        else:
            self.checker.record_reset_phase("near", "near")
            await self.driver._align_falling()
            # Capture the pre-assertion cycle, then assert reset just before
            # the rising edge.
            await DriveStable(self.clock)
            self.driver.set_reset(1)
            await RisingEdge(self.clock)
            for _ in range(cycles):
                await DriveStable(self.clock)
                await RisingEdge(self.clock)
            # Release immediately after the final held rising edge.
            self.driver.set_reset(0)
            await self.driver._align_falling()
        self._raise_checker_error()

    async def cycle(
        self,
        offer: InputOffer | None = None,
        *,
        ready: tuple[Any, Any] | None = None,
    ) -> OfferResult:
        """Drive exactly one clock cycle with an optional offer/ready pair."""
        if offer is not None and not isinstance(offer, InputOffer):
            raise TypeError(
                f"offer must be an InputOffer or None, got {type(offer).__name__}"
            )
        if ready is not None:
            self.driver.set_ready(*ready)
        result = await self.driver.drive_cycle(offer)
        self._raise_checker_error()
        return result

    async def idle_noise(
        self,
        lane0_payload: Payload,
        lane1_payload: Payload,
        *,
        ready: tuple[Any, Any] | None = (0, 0),
    ) -> None:
        """Drive one disabled-input cycle with explicit payload noise."""
        if not isinstance(lane0_payload, Payload) or not isinstance(lane1_payload, Payload):
            raise TypeError("idle_noise payloads must be Payload instances")
        if ready is not None:
            self.driver.set_ready(*ready)
        await self.driver.drive_noise_cycle((lane0_payload, lane1_payload))
        self._raise_checker_error()

    def note_domain_event(self, event: str) -> None:
        """Record a static legal-domain check outcome for coverage."""
        self.checker.record_domain_event(event)

    async def send(
        self,
        offer: InputOffer,
        *,
        ready: tuple[Any, Any] | None = None,
        timeout_cycles: int = 64,
    ) -> OfferResult:
        if not isinstance(offer, InputOffer):
            raise TypeError(
                f"send requires an InputOffer, got {type(offer).__name__}"
            )
        if ready is not None:
            self.driver.set_ready(*ready)
        try:
            result = await self.driver.send(offer, timeout_cycles=timeout_cycles)
        except BaseException:
            self._raise_checker_error()
            raise
        self._raise_checker_error()
        return result

    async def receive(
        self,
        *,
        ready: tuple[Any, Any] | None = (1, 0),
        timeout_cycles: int = 64,
    ) -> CompletedTransfer:
        """Return the next output completion in FIFO order.

        Already completed but unreturned transfers are returned first in
        completion order.  Otherwise idle cycles are driven with the given
        legal ready prefix until a new real output fire creates a
        CompletedTransfer.  This method never selects a response by matching
        expected values and never alters accepted obligations.
        """
        if (
            isinstance(timeout_cycles, bool)
            or not isinstance(timeout_cycles, int)
            or timeout_cycles <= 0
        ):
            raise ValueError("timeout_cycles must be a positive integer")
        if ready is not None:
            self.driver.set_ready(*ready)
        completed = self.completed
        if len(completed) > self._completion_cursor:
            transfer = completed[self._completion_cursor]
            self._completion_cursor += 1
            return transfer
        for _ in range(timeout_cycles):
            await self.driver.drive_cycle(None)
            self._raise_checker_error()
            completed = self.completed
            if len(completed) > self._completion_cursor:
                transfer = completed[self._completion_cursor]
                self._completion_cursor += 1
                return transfer
        raise DriverTimeoutError(f"no completion within {timeout_cycles} cycles")

    async def finish(self, *, observe_cycles: int = 0) -> None:
        """Verify all accepted obligations completed; never auto-reset or drain."""
        if (
            isinstance(observe_cycles, bool)
            or not isinstance(observe_cycles, int)
            or observe_cycles < 0
        ):
            raise ValueError("observe_cycles must be a non-negative integer")
        self.checker.assert_drained()
        for _ in range(observe_cycles):
            await self.driver.drive_cycle(None)
            self._raise_checker_error()
        self.checker.assert_drained()


__all__ = [
    "CompletedTransfer",
    "CycleSnapshot",
    "DriverTimeoutError",
    "DUTEnterSbufferQueue",
    "EnterSbufferChecker",
    "EnterSbufferCycleMonitor",
    "EnterSbufferDriver",
    "EnterSbufferEnv",
    "EnterSbufferPorts",
    "EnvironmentProtocolError",
    "InputOffer",
    "LegalDomainError",
    "OfferResult",
    "Payload",
    "PortBindingError",
    "PortOwnershipError",
    "PortSpec",
    "Request",
    "bind_dut_ports",
    "build_schema",
    "build_specs",
]
