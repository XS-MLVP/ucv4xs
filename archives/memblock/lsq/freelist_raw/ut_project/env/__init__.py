"""Environment package and single-Execution fixture for BitMapFreeList_1."""

from __future__ import annotations

from typing import Any

from toffee import Bundle, Execution, XCommClockBackend

from dut.BitMapFreeList_1 import DUTBitMapFreeList_1

from .bundle import (
    EXPORTED_PORT_SPECS,
    EXPORTED_PORTS,
    INPUT_PORTS,
    OUTPUT_PORTS,
    BitMapFreeListBundle,
    BundleContractError,
    PortOwnership,
    PortSpec,
    bind_port_bundle,
)
from .coverage_adapter import coverage_pin_map, load_project_coverage
from .driver import BitMapCycleDriver
from .monitor import PostEdgeCycleMonitor, PreEdgeCycleMonitor

from checker import BitMapChecker
from model import BitMapWindowModel
from transactions import (
    ALL_FREE_BITMAP,
    RESERVED_ONLY_BITMAP,
    BitMapCycleRequest,
    CycleReceipt,
    CycleSnapshot,
    TransactionError,
)

DUT_CLASS = DUTBitMapFreeList_1


class EnvironmentError(RuntimeError):
    """Raised when environment lifecycle or alignment preconditions fail."""


class BitMapFreeListEnv:
    """Bound real-DUT environment owned by one Execution and one Backend."""

    def __init__(self, dut: Any) -> None:
        if not getattr(dut, "_bitmapfreelist_clock_registered", False):
            dut.InitClock("clock")
            setattr(dut, "_bitmapfreelist_clock_registered", True)
        self.dut = dut
        self.ports = bind_port_bundle(dut)

        # XData inputs default to Rise write mode, which delays writes until
        # the rising edge and shifts acceptance by one cycle. Make inputs
        # immediate so a request is stable before its sampling rising edge.
        for name in ("reset", "io_freeBitmap", "io_allocateCount"):
            self.ports[name].AsImmWrite()

        self.inputs = Bundle(
            {
                "reset": self.ports.reset,
                "io_freeBitmap": self.ports.io_freeBitmap,
                "io_allocateCount": self.ports.io_allocateCount,
            },
            path="bitmapfreelist_1.inputs",
        )
        self.driver = BitMapCycleDriver(self.ports.clock, self.inputs)
        self.pre_monitor = PreEdgeCycleMonitor(self.ports)
        self.post_monitor = PostEdgeCycleMonitor(self.ports)

        self.backend = XCommClockBackend(dut.GetXClock())

        coverage_module = load_project_coverage()
        self.coverage = coverage_module.create_coverage_set()
        self.coverage.bind_direct(coverage_pin_map(self.ports, clock=self.backend.clock))
        direct_groups = [
            self.coverage.formal[definition.name]
            for definition in coverage_module.DIRECT_PIN_GROUPS
        ]

        self.model = BitMapWindowModel()
        self.checker = BitMapChecker(self.model, self.coverage)
        self.ownership = PortOwnership(self.ports)
        self.ownership.claim_driver("clock", self.backend)
        for port in ("reset", "io_freeBitmap", "io_allocateCount"):
            self.ownership.claim_driver(port, self.driver)
        for port in EXPORTED_PORTS:
            self.ownership.claim_monitor(port, "bitmapfreelist_1_observation")

        self._execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.pre_monitor, self.post_monitor],
            coverage=direct_groups,
        )
        self._active = False

    async def __aenter__(self) -> "BitMapFreeListEnv":
        await self._execution.__aenter__()
        self._active = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self._active = False
        await self._execution.__aexit__(exc_type, exc, traceback)

    def _require_active(self) -> None:
        if not self._active:
            raise EnvironmentError("environment is not active; enter it with async with")

    @property
    def obligations(self) -> dict[str, int]:
        """Current offered/accepted/completed/outstanding obligation counts."""
        return {
            "offered": self.checker.offered,
            "accepted": self.checker.accepted,
            "completed": self.checker.completed,
            "outstanding": self.checker.offered - self.checker.completed,
        }

    async def offer(self, request: BitMapCycleRequest) -> CycleReceipt:
        """Emit one request, await rising-edge acceptance, compare and complete.

        The request is validated against the legal domain before any pin is
        driven; rejection leaves backend ticks and obligation counts unchanged.
        Acceptance is the rising edge that samples the request inputs; the
        same-edge post-edge all-channel snapshot is the response, which is
        compared against the independent model before completion.
        """
        self._require_active()
        if not isinstance(request, BitMapCycleRequest):
            raise TransactionError(
                "environment expects BitMapCycleRequest, "
                f"got {type(request).__name__}"
            )
        transition = self.checker.prepare(request)
        offered_index = self.checker.offered
        event = await self.driver.send(request)
        accepted_tick = int(event.tick)
        pre_transfer = await self.pre_monitor.recv()
        post_transfer = await self.post_monitor.recv()
        pre_snapshot = pre_transfer.value
        post_snapshot = post_transfer.value
        self.checker.check_cycle(
            transition,
            pre_snapshot=pre_snapshot,
            post_snapshot=post_snapshot,
            acceptance_tick=accepted_tick,
        )
        return CycleReceipt(
            request=request,
            offered_index=offered_index,
            accepted=True,
            accepted_tick=accepted_tick,
            pre_snapshot=pre_snapshot,
            response=post_snapshot,
            completed=True,
            outstanding=self.checker.offered - self.checker.completed,
        )

    async def send(self, request: BitMapCycleRequest) -> CycleSnapshot:
        """Drive one request and return its compared post-edge response."""
        receipt = await self.offer(request)
        return receipt.response

    def _drive_pins_immediate(self, request: BitMapCycleRequest) -> None:
        """Write the legal request inputs immediately without advancing time."""
        if not isinstance(request, BitMapCycleRequest):
            raise TransactionError(
                "environment expects BitMapCycleRequest, "
                f"got {type(request).__name__}"
            )
        # Validate legal domain against the independent model without applying.
        self.model.preview(request)
        self.ports.reset.Set(request.reset)
        self.ports.io_freeBitmap.Set(request.free_bitmap)
        self.ports.io_allocateCount.Set(request.allocate_count)

    def drive_immediate(self, request: BitMapCycleRequest) -> None:
        """Drive legal inputs between clock edges without a rising-edge accept.

        Used for same-cycle input-change sampling: the legal domain is checked
        against the independent model, the pins are written immediately, and no
        obligation or model transition is opened or advanced.
        """
        self._require_active()
        self._drive_pins_immediate(request)

    def sample_comb(self, *, phase: str = "COMB_STABLE") -> CycleSnapshot:
        """Sample all channels after combinational evaluation, without an edge."""
        self._require_active()
        # The owning Execution backend owns the XClock; ask it to propagate
        # writes made at the current stable phase instead of calling XClock
        # directly, then sample all channels.
        self.backend.refresh_comb()
        value = self.ports.sample()
        return CycleSnapshot.from_bundle_value(
            value,
            tick=int(self.backend.tick),
            phase=phase,
        )

    def drive_async_reset(self, free_bitmap: int) -> CycleSnapshot:
        """Assert asynchronous reset between edges and sample without a clock edge.

        The reset request is validated against the legal domain before driving;
        only the DUT combinational/async evaluation runs, so backend tick and
        obligation counters remain unchanged. A caller that must hold reset for
        a clock edge follows this with a normal env.offer(reset request).
        """
        self._require_active()
        request = BitMapCycleRequest(
            reset=1,
            free_bitmap=free_bitmap,
            allocate_count=0,
        )
        self._drive_pins_immediate(request)
        return self.sample_comb(phase="ASYNC_RESET")

    async def cycle(
        self,
        free_bitmap: int,
        allocate_count: int,
        *,
        reset: int = 0,
    ) -> CycleSnapshot:
        """Drive one legal clock cycle and return the post-edge snapshot."""
        return await self.send(
            BitMapCycleRequest(
                reset=reset,
                free_bitmap=free_bitmap,
                allocate_count=allocate_count,
            )
        )

    async def reset(
        self,
        free_bitmap: int,
        *,
        cycles: int = 1,
    ) -> CycleSnapshot:
        """Assert asynchronous reset for at least one accepted rising edge."""
        if cycles < 1:
            raise EnvironmentError(f"reset cycles must be >= 1, got {cycles}")
        request = BitMapCycleRequest(
            reset=1,
            free_bitmap=free_bitmap,
            allocate_count=0,
        )
        snapshot = None
        for _ in range(cycles):
            snapshot = await self.send(request)
        assert snapshot is not None
        return snapshot

    async def finish(
        self,
        *,
        timeout_cycles: int = 1,
        observe_cycles: int = 0,
    ) -> dict[str, Any]:
        """Check obligation balance without clearing debt or issuing extra cycles.

        Responses are same-edge on this DUT, so no passive observation tail is
        needed; observe_cycles is validated but does not drive new cycles.
        """
        self._require_active()
        if timeout_cycles <= 0:
            raise EnvironmentError("timeout_cycles must be positive")
        if observe_cycles < 0:
            raise EnvironmentError("observe_cycles must be non-negative")
        summary = self.checker.finish()
        summary["observe_cycles"] = observe_cycles
        return summary


__all__ = [
    "DUT_CLASS",
    "BitMapFreeListEnv",
    "BitMapFreeListBundle",
    "BundleContractError",
    "EnvironmentError",
    "EXPORTED_PORT_SPECS",
    "EXPORTED_PORTS",
    "INPUT_PORTS",
    "OUTPUT_PORTS",
    "PortOwnership",
    "PortSpec",
    "bind_port_bundle",
]
