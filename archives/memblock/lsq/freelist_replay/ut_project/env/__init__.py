"""BitMapFreeList_2 verification environment package.

Responsibilities:
- bundle.py: exact Toffee Bundle port map, direction/width audit and unique
  driver/observer ownership claims over the real exported DUT pins.
- BitMapFreeList2Env: owns one Toffee Execution with
  XCommClockBackend(dut.GetXClock()), a SyncSingleCycleDriver driving
  reset/io_freeBitmap/io_allocateCount and a SamplingMonitor capturing an
  immutable CycleSnapshot of all real pins at the pre-edge DriveStable phase.
- Independent expected values and completion checks live in model.py and
  checker.py; this environment never reads DUT internal registers as oracle.
"""

from __future__ import annotations

from typing import Any, Iterable

from toffee import (
    ClockCycles,
    DriveStable,
    Execution,
    SamplingMonitor,
    SyncSingleCycleDriver,
    XCommClockBackend,
)
from toffee.data import drive_data

from checker import CheckerStateError, FreeListChecker
from coverage import CoverageMonitor
from model import FreeListModel, IllegalStimulusError
from transactions import (
    CycleOutcome,
    CycleRequest,
    CycleSnapshot,
    FULL_MASK,
    OfferResponse,
    POOL_SIZE,
)

from .bundle import (
    CONTROL_PORTS,
    DATA_INPUT_PORTS,
    DRIVEN_PORTS,
    DUT_NAME,
    INPUT_PORTS,
    OUTPUT_PORTS,
    PORT_NAMES,
    PORT_SPECS,
    PORTS_BY_NAME,
    BitMapFreeList2Ports,
    PortClaims,
    PortMappingError,
    PortOwnershipError,
    PortSpec,
    audit_dut_ports,
    bind_dut,
)

__all__ = [
    "BitMapFreeList2Env",
    "CycleOutcome",
    "CycleRequest",
    "CycleSnapshot",
    "EnvironmentStateError",
    "OfferResponse",
    "CheckerStateError",
    "CONTROL_PORTS",
    "DATA_INPUT_PORTS",
    "DRIVEN_PORTS",
    "DUT_NAME",
    "FreeListChecker",
    "FreeListModel",
    "INPUT_PORTS",
    "IllegalStimulusError",
    "OUTPUT_PORTS",
    "PORT_NAMES",
    "PORT_SPECS",
    "PORTS_BY_NAME",
    "BitMapFreeList2Ports",
    "PortClaims",
    "PortMappingError",
    "PortOwnershipError",
    "PortSpec",
    "audit_dut_ports",
    "bind_dut",
]


class EnvironmentStateError(RuntimeError):
    """Environment lifecycle, wiring or completion obligation failure."""


class HoldingCycleDriver(SyncSingleCycleDriver):
    """SyncSingleCycleDriver variant that holds level inputs through the edge.

    Difference from the generic driver: SyncSingleCycleDriver withdraws inputs
    to idle in its finally block as soon as the acceptance event fires. For
    this DUT the level inputs (io_freeBitmap/io_allocateCount/reset) must stay
    stable through the rising edge that samples them; withdrawing them at the
    event phase lets the idle value be sampled instead. This subclass drives
    the request bundle and awaits one rising edge without withdrawing it; the
    next request overwrites the inputs before the next edge.
    """

    async def _drive_one(self, request):
        values = request if self.encoder is None else self.encoder(request)
        drive_data(self.bits, values, self.name)
        return await ClockCycles(self.clock, 1)


class BitMapFreeList2Env:
    """Cycle-accurate transaction environment for the real BitMapFreeList_2 DUT.

    Sampling contract: at every clock rising edge the caller inputs
    (reset, io_freeBitmap, io_allocateCount) are driven before the edge; the
    monitor captures all real pins at DriveStable (pre-edge); the checker
    compares only model-valid output ranks (rank < windowCount) through a
    Toffee Scoreboard, then commits the edge transition into the independent
    ledger. The Execution pump is the only clock advancer; tests never call
    Step or write raw pins.
    """

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.ports: BitMapFreeList2Ports | None = None
        self.model = FreeListModel()
        self.checker = FreeListChecker(model=self.model)
        self.coverage = CoverageMonitor()
        self._driver: SyncSingleCycleDriver | None = None
        self._monitor: SamplingMonitor | None = None
        self._backend: XCommClockBackend | None = None
        self._execution: Execution | None = None
        self._entered = False
        self._captured = 0
        self._consumed = 0
        self._cycles = 0
        self._offered = 0
        self._accepted = 0
        self._completed = 0
        self._cancelled = 0
        self._last_request: CycleRequest | None = None
        self._last_outcome: CycleOutcome | None = None

    # -- lifecycle ---------------------------------------------------------
    async def __aenter__(self) -> "BitMapFreeList2Env":
        if self._entered:
            raise EnvironmentStateError("environment cannot be entered twice")
        self.ports = bind_dut(self.dut)

        # The generated Picker wrapper defaults data inputs to RiseWrite, which
        # makes Set() take effect only after the sampling edge and would add a
        # hidden one-cycle delay. Configure the driven level inputs as immediate
        # writes so the value driven for a cycle is stable at that rising edge.
        for name in DRIVEN_PORTS:
            pin = self.ports.full[name]
            imm = getattr(pin, "AsImmWrite", None)
            if callable(imm):
                imm()
            else:
                raise EnvironmentStateError(
                    f"{name}: generated DUT pin has no AsImmWrite() configuration"
                )

        # Unique ownership manifest: Execution backend owns clock; one cycle
        # driver owns all three driven pins; monitor observes outputs.
        self.ports.claim_driver("clock_backend", ("clock",))
        self.ports.claim_driver("caller_cycle_driver", DRIVEN_PORTS)
        self.ports.claim_observer("sampling_monitor", OUTPUT_PORTS)

        self._driver = HoldingCycleDriver(
            clock=self.dut.clock,
            bits=self.ports.drive_inputs,
            idle={
                "reset": 0,
                "io_freeBitmap": FULL_MASK,
                "io_allocateCount": 0,
            },
            name="caller_cycle_driver",
            encoder=lambda request: {
                "reset": request.reset,
                "io_freeBitmap": request.free_bitmap,
                "io_allocateCount": request.allocate_count,
            },
        )
        self._monitor = SamplingMonitor(
            DriveStable(self.dut.clock),
            capture=self._capture,
            delivery="lossless",
            capacity=8,
        )
        self._backend = XCommClockBackend(self.dut.GetXClock())
        self._execution = Execution(
            self._backend,
            drivers=[self._driver],
            monitors=[self._monitor],
        )
        await self._execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        self._entered = False
        execution, self._execution = self._execution, None
        try:
            if execution is not None:
                await execution.__aexit__(exc_type, exc, tb)
        finally:
            if exc_type is None:
                self._assert_balanced()
                if self.checker.pending is not None:
                    raise CheckerStateError(
                        "pending pre-edge cycle was not committed before env exit"
                    )

    def _capture(self, event: Any) -> CycleSnapshot:
        assert self.ports is not None
        snapshot = CycleSnapshot.from_ports(self.ports.sample())
        self._captured += 1
        return snapshot

    def _assert_balanced(self) -> None:
        if self._captured != self._consumed:
            raise EnvironmentStateError(
                "pre-edge snapshot count is not balanced: "
                f"captured={self._captured}, consumed={self._consumed}"
            )

    # -- transaction API ---------------------------------------------------
    @property
    def cycles_executed(self) -> int:
        return self._cycles

    @property
    def captured_snapshots(self) -> int:
        return self._captured

    def phase_counters(self) -> dict[str, int]:
        """Return offered/accepted/completed/cancelled/outstanding counts.

        Request emission is counted when a legal request enters emit;
        acceptance is counted when the driver returns after the rising edge
        (this DUT has no handshake refusal); completion is counted after the
        pre-edge comparison and edge commit both succeed. Cancelled stays zero
        because the DUT exposes no cancellation channel; outstanding is
        offered - completed - cancelled.
        """
        outstanding = self._offered - self._completed - self._cancelled
        return {
            "offered": self._offered,
            "accepted": self._accepted,
            "completed": self._completed,
            "cancelled": self._cancelled,
            "outstanding": outstanding,
        }

    def legal_free_bitmap(self, release: Iterable[int] = ()) -> int:
        """Return a legal level freeBitmap for the current held ledger."""
        free_bitmap = FULL_MASK & ~self.model.held_mask & FULL_MASK
        seen: set[int] = set()
        for slot in release:
            if isinstance(slot, bool) or not isinstance(slot, int):
                raise ValueError(f"release slot must be int, got {type(slot).__name__}")
            if not 0 <= slot < POOL_SIZE:
                raise ValueError(f"release slot {slot} outside 0..{POOL_SIZE - 1}")
            if slot in seen:
                raise ValueError(f"release slot {slot} listed more than once")
            seen.add(slot)
            if not (self.model.held_mask >> slot) & 1:
                raise IllegalStimulusError(
                    f"cannot release slot {slot}: caller does not hold it"
                )
            free_bitmap |= 1 << slot
        return free_bitmap

    def build_request(
        self,
        *,
        reset: int,
        allocate_count: int,
        free_bitmap: int | None = None,
        release: Iterable[int] = (),
    ) -> CycleRequest:
        """Validate fields and legal domain, returning an immutable request.

        Required fields are keyword-only without zero defaults. Unknown keys
        raise TypeError; missing required keys raise TypeError. Omitting
        free_bitmap derives the legal level bitmap from the independent held
        ledger (optionally releasing held slots); it is never zero-filled.
        Illegal legal-domain requests raise IllegalStimulusError before any
        pin is driven or any clock edge is advanced.
        """
        release_slots = tuple(release)
        if free_bitmap is not None and release_slots:
            raise ValueError("pass either free_bitmap or release, not both")
        if reset and release_slots:
            raise IllegalStimulusError(
                f"release cannot be requested during reset: release={release_slots}"
            )
        if free_bitmap is None:
            free_bitmap = self.legal_free_bitmap(release_slots)
        request = CycleRequest(
            reset=reset,
            free_bitmap=free_bitmap,
            allocate_count=allocate_count,
        )
        self.model.validate_request(request)
        return request

    async def emit(self, request: CycleRequest) -> CycleOutcome:
        """Emit one complete request and settle its cycle obligations.

        Phases are explicit: the request is emitted to the unique driver,
        accepted at the rising edge (no ready/valid handshake exists on this
        DUT), the pre-edge combinational response is captured and compared,
        and the edge transition is committed into the independent ledger.
        Completion of the whole run is checked by finish.
        """
        if not self._entered or self._driver is None or self._monitor is None:
            raise EnvironmentStateError("environment is not entered")
        if not isinstance(request, CycleRequest):
            raise TypeError(
                f"emit expects CycleRequest, got {type(request).__name__}"
            )
        self.model.validate_request(request)
        self._offered += 1
        captured_before = self._captured
        await self._driver.send(request)
        self._accepted += 1
        if self._captured != captured_before + 1:
            raise EnvironmentStateError(
                "expected exactly one pre-edge snapshot for one cycle: "
                f"captured {self._captured - captured_before}"
            )
        try:
            transfer = await self._monitor.recv()
        except BaseException:
            # The monitor reports capture/delivery failures immediately; keep
            # snapshot accounting explicit so cleanup does not hide that error.
            raise
        self._consumed += 1
        snapshot = transfer.value
        if not isinstance(snapshot, CycleSnapshot):
            raise EnvironmentStateError(
                f"monitor value must be CycleSnapshot, got {type(snapshot).__name__}"
            )
        if (
            snapshot.reset != request.reset
            or snapshot.io_freeBitmap != request.free_bitmap
            or snapshot.io_allocateCount != request.allocate_count
        ):
            raise EnvironmentStateError(
                "real pre-edge input snapshot differs from driven request: "
                f"request={request}, snapshot_inputs="
                f"(reset={snapshot.reset}, free_bitmap={snapshot.io_freeBitmap:#x}, "
                f"allocate_count={snapshot.io_allocateCount})"
            )

        pending = self.checker.pre_edge(snapshot)
        step = self.checker.post_edge()
        self.coverage.observe_cycle(
            snapshot=snapshot,
            request=request,
            expected_prefix=pending.expected_prefix,
            step=step,
            is_reset=pending.is_reset,
        )
        self._completed += 1
        self._cycles += 1
        self._last_request = request
        outcome = CycleOutcome(
            request=request,
            snapshot=snapshot,
            expected_valid_prefix=pending.expected_prefix,
            step=step,
            kind="reset" if request.reset else "normal",
        )
        self._last_outcome = outcome
        return outcome

    async def cycle(
        self,
        *,
        reset: int,
        allocate_count: int,
        free_bitmap: int | None = None,
        release: Iterable[int] = (),
    ) -> CycleOutcome:
        """Build a strict request and emit it for one full clock cycle."""
        request = self.build_request(
            reset=reset,
            allocate_count=allocate_count,
            free_bitmap=free_bitmap,
            release=release,
        )
        return await self.emit(request)

    async def reset(self, *, hold_cycles: int = 2, free_bitmap: int = FULL_MASK) -> CycleOutcome:
        """Apply asynchronous active-high reset for hold cycles, then release.

        free_bitmap is the level driven during the reset-hold cycles; the
        release cycle drives FULL_MASK because reset clears all old ownership
        so every non-reserved slot is free again.
        """
        if isinstance(hold_cycles, bool) or not isinstance(hold_cycles, int) or hold_cycles < 1:
            raise ValueError(f"hold_cycles must be a positive int, got {hold_cycles!r}")
        for _ in range(hold_cycles):
            await self.cycle(reset=1, free_bitmap=free_bitmap, allocate_count=0)
        return await self.cycle(reset=0, free_bitmap=FULL_MASK, allocate_count=0)

    async def allocate(self, count: int = 1) -> CycleOutcome:
        """Confirm count prefix allocations with the current legal freeBitmap."""
        return await self.cycle(reset=0, allocate_count=count)

    async def release_slots(self, slots: Iterable[int]) -> CycleOutcome:
        """Return held slots by setting their real freeBitmap bits to 1."""
        return await self.cycle(reset=0, allocate_count=0, release=tuple(slots))

    async def finish(self, *, timeout_cycles: int = 1, observe_cycles: int = 0) -> dict[str, Any]:
        """Settle all obligations and return bounded completion evidence.

        There is no asynchronous response stream for this DUT: the completion
        obligation is that every captured pre-edge snapshot was consumed, no
        pending pre-edge cycle remains, and the independent ledger is
        consistent. observe_cycles optionally re-drives the last observed input
        level for that many cycles (no reset, no newly authorized allocation)
        to confirm the bounded tail stays compared and consistent.
        """
        if isinstance(timeout_cycles, bool) or not isinstance(timeout_cycles, int) or timeout_cycles < 1:
            raise ValueError(f"timeout_cycles must be positive int, got {timeout_cycles!r}")
        if isinstance(observe_cycles, bool) or not isinstance(observe_cycles, int) or observe_cycles < 0:
            raise ValueError(f"observe_cycles must be non-negative int, got {observe_cycles!r}")
        if self.checker.pending is not None:
            raise CheckerStateError(
                "pending pre-edge cycle remains before finish"
            )
        counters = self.phase_counters()
        if counters["outstanding"] != 0:
            raise CheckerStateError(
                f"outstanding request obligations remain before finish: {counters}"
            )
        tail_free = (
            self._last_request.free_bitmap if self._last_request is not None else FULL_MASK
        )
        for _ in range(observe_cycles):
            await self.cycle(reset=0, free_bitmap=tail_free, allocate_count=0)
        counters = self.phase_counters()
        if counters["outstanding"] != 0:
            raise CheckerStateError(
                f"outstanding request obligations remain after observe: {counters}"
            )
        summary = self.checker.assert_settled()
        self._assert_balanced()
        summary.update(
            {
                "cycles_executed": self._cycles,
                "pre_edge_captured": self._captured,
                "pre_edge_consumed": self._consumed,
                "cycles_with_valid_offer": self.checker.comparison_cycles,
                "offered": counters["offered"],
                "accepted": counters["accepted"],
                "completed": counters["completed"],
                "cancelled": counters["cancelled"],
                "outstanding": counters["outstanding"],
            }
        )
        return summary
