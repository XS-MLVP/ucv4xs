"""Trace transaction environment bound to the real native DUT.

The environment owns exactly one ``Execution`` with an
``XCommClockBackend(dut.GetXClock())``.  The clock pin is advanced only through
Execution waits; scenarios call transaction methods and never touch physical
pins or call ``dut.Step`` directly.  Release order is
components/Execution -> Backend -> DUT.

Inputs are driven by one ``SyncSingleCycleDriver`` on the encoder controls and
ROB block bundle.  Outputs are captured by one ``SamplingMonitor`` at the
rising edge; the checker compares the immutable snapshot with the independent
reference model and records per-identity obligations.
"""

from __future__ import annotations

from toffee import (
    ClockCycles,
    Execution,
    RisingEdge,
    SamplingMonitor,
    SyncSingleCycleDriver,
    XCommClockBackend,
)

from suites.backend.ctrl.testbenches.trace.coverage import (
    HOLD_HELD,
    HOLD_NEW_ACCEPT,
    HOLD_RELEASED,
    RESET_ASSERTED,
    RESET_RELEASE_FIRST_EDGE,
    RESET_RUNNING,
    SAME_CYCLE_BOTH,
    SAME_CYCLE_DEQUEUE_ONLY,
    SAME_CYCLE_ENQUEUE_ONLY,
    SAME_CYCLE_NONE,
    bind_direct_coverage,
    create_manual_groups,
    sample_backpressure,
    sample_buffer,
    sample_dequeue,
    sample_group_form_cycle,
    sample_group_form_group,
    sample_ingress_capture,
    sample_output_mapping,
    sample_reset_recovery,
)

from .bundle import build_drive_bundle, build_trace_bundles
from .checker import TraceChecker, TraceCheckerError, TraceIncompleteError
from .model import TraceReferenceModel
from .transactions import (
    BLOCK_COUNT,
    InputRequest,
    OfferReceipt,
    OutputCycle,
    RobBlock,
    TraceGroup,
    idle_block,
    idle_request,
    request_with_blocks,
    valid_block,
)

DEFAULT_FINISH_TIMEOUT_CYCLES = 40
DEFAULT_OBSERVE_CYCLES = 2


class TraceEnv:
    """Transaction-level API over one real Trace native instance."""

    def __init__(self, dut) -> None:
        self.dut = dut
        self.bundles = build_trace_bundles(dut)
        self.drive_bundle = build_drive_bundle(dut)
        self.backend = XCommClockBackend(dut.GetXClock())
        self.model = TraceReferenceModel()
        self.checker = TraceChecker()
        self.driver = SyncSingleCycleDriver(
            dut.clock,
            self.drive_bundle,
            idle=idle_request().as_drive_value(),
            name="trace_input",
        )
        self.monitor = SamplingMonitor(
            RisingEdge(dut.clock), capture=self._capture
        )
        self._coverage = bind_direct_coverage(self.backend.clock, dut)
        self.manual_coverage = create_manual_groups()
        self._prev_enable = 1
        self.execution: Execution | None = None
        self._baseline_tick: int | None = None

    def _capture(self, event) -> OutputCycle:
        """Capture all relevant output channels synchronously as one snapshot."""
        pc_blocks = self.bundles.outputs.get("pcMem").get("blocks")
        enc_blocks = self.bundles.outputs.get("encoder").get("blocks")
        return OutputCycle(
            tick=self.backend.tick,
            reset=int(self.dut.reset.value),
            pcMem=tuple(pc_blocks[index].sample().as_dict() for index in range(3)),
            encoder=tuple(enc_blocks[index].sample().as_dict() for index in range(3)),
            commit=int(self.bundles.outputs.get("rob").get("commit").value),
        )

    async def __aenter__(self) -> "TraceEnv":
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
            coverage=self._coverage,
        )
        await self.execution.__aenter__()
        self._baseline_tick = self.backend.tick
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        try:
            if self.execution is not None:
                await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            self.backend.close()
            self.execution = None

    async def _next_snapshot(self) -> OutputCycle:
        """Return the next non-reset snapshot after the current baseline edge."""
        while True:
            transfer = await self.monitor.recv()
            snapshot = transfer.value
            if snapshot.reset:
                continue
            if (
                self._baseline_tick is not None
                and snapshot.tick <= self._baseline_tick
            ):
                continue
            return snapshot

    async def reset(self) -> None:
        """Assert reset across at least one rising edge, release, and rebase."""
        self.dut.reset.value = 1
        await ClockCycles(self.dut.clock, 2)
        sample_reset_recovery(
            self.manual_coverage["reset_recovery"], reset_phase=RESET_ASSERTED
        )
        self.dut.reset.value = 0
        await ClockCycles(self.dut.clock, 1)
        sample_reset_recovery(
            self.manual_coverage["reset_recovery"], reset_phase=RESET_RELEASE_FIRST_EDGE
        )
        self.model.reset()
        self.checker.ledger.reset()
        self._prev_enable = 1
        self._baseline_tick = self.backend.tick

    async def _offer_cycle(self, request: InputRequest) -> OfferReceipt:
        """Emit one request into the Execution and observe the next snapshot.

        The Execution owns the clock; this method never calls ``dut.Step`` and
        never writes physical pins outside the registered driver.  The receipt
        keeps the states distinct:

        * ``offered_blocks`` is the emitted request intent;
        * ``accepted_groups``/``accepted_ids`` are the independent model's
          group obligations at this edge, not proof of completion;
        * ``snapshot`` is the actual pcMem/encoder/commit observation;
        * ``responded_ids``/``completed_ids``/``outstanding_ids`` are the
          ledger state after the snapshot comparison.

        A driver return or a queued intent is never reported as accepted or
        completed.
        """
        await self.driver.send(request.as_drive_value())
        self.checker.ledger.record_offered(request.blocks)

        actual = await self._next_snapshot()
        expected = self.model.current_expected(actual.tick)
        self.checker.check_cycle(expected, actual)

        formed = self.model.step(request)
        self.checker.ledger.record_accepted(formed)
        self._sample_cycle_coverage(request, formed, actual, expected.commit)

        return OfferReceipt(
            request=request,
            offered_blocks=sum(1 for block in request.blocks if block.valid),
            captured_blocks=sum(1 for block in request.blocks if block.valid),
            accepted_groups=tuple(formed),
            accepted_ids=tuple(group.group_id for group in formed),
            snapshot=actual,
            responded_ids=tuple(sorted(self.checker.ledger.responded_ids())),
            completed_ids=tuple(sorted(self.checker.ledger.completed_ids())),
            outstanding_ids=tuple(sorted(self.checker.ledger.outstanding_ids())),
        )

    def _sample_cycle_coverage(
        self, request: InputRequest, formed, actual: OutputCycle, previous_commit: int
    ) -> None:
        """Sample the derived transaction groups on the checked consumption path.

        The bins are classified from the applied request, the independent model
        state that was just compared against the DUT, and the immutable actual
        snapshot.  They never read DUT internals, so they are a classification
        of real, checked stimulus/response rather than a second oracle.
        """
        groups = self.manual_coverage

        valid_prefix_len = sum(1 for block in request.blocks if block.valid)
        if previous_commit == 0:
            hold_transition = HOLD_NEW_ACCEPT
        elif self.model.block_commit == 0:
            hold_transition = HOLD_RELEASED
        else:
            hold_transition = HOLD_HELD
        sample_ingress_capture(
            groups["ingress_capture"],
            valid_prefix_len=valid_prefix_len,
            commit_hold=previous_commit,
            hold_transition=hold_transition,
        )

        sample_group_form_cycle(
            groups["group_form_cycle"], groups_per_cycle=len(formed)
        )
        for meta in self.model.last_group_meta:
            sample_group_form_group(
                groups["group_form_group"],
                group_block_count=meta["group_block_count"],
                boundary_reason=meta["boundary_reason"],
                group_itype=meta["group_itype"],
                group_ilastsize=meta["group_ilastsize"],
                iretire_sum=meta["iretire_sum"],
            )

        enqueue_count = len(formed)
        dequeue_count = sum(1 for slot in actual.pcMem if slot["valid"])
        if enqueue_count and dequeue_count:
            same_cycle = SAME_CYCLE_BOTH
        elif enqueue_count:
            same_cycle = SAME_CYCLE_ENQUEUE_ONLY
        elif dequeue_count:
            same_cycle = SAME_CYCLE_DEQUEUE_ONLY
        else:
            same_cycle = SAME_CYCLE_NONE
        sample_buffer(
            groups["buffer"],
            occupancy_after=self.model.last_occupancy_predequeue,
            enqueue_count=enqueue_count,
            dequeue_count=dequeue_count,
            same_cycle=same_cycle,
            wrap=self.model.last_wrap,
        )

        sample_dequeue(
            groups["dequeue"],
            valid_slots=dequeue_count,
            compete_class=1 if enqueue_count and dequeue_count else 0,
        )
        encoder_slots = sum(1 for slot in actual.encoder if slot["valid"])
        sample_output_mapping(
            groups["output_mapping"],
            pc_slot_class=dequeue_count,
            encoder_slot_class=encoder_slots,
        )

        sample_backpressure(
            groups["backpressure"],
            enable=request.enable,
            stall=request.stall,
            occupancy_nonempty=int(self.model.last_occupancy_after != 0),
            enable_fall=1 if (self._prev_enable == 1 and request.enable == 0) else 0,
        )
        sample_reset_recovery(
            groups["reset_recovery"], reset_phase=RESET_RUNNING
        )
        self._prev_enable = request.enable

    async def offer(self, request: InputRequest) -> OfferReceipt:
        """Submit one already-built legal request for exactly one cycle.

        There is no asynchronous submit queue: the DUT has no ready/accept
        handshake, so every offer is a single Execution-managed rising edge.
        """
        if not isinstance(request, InputRequest):
            raise TypeError("offer expects an InputRequest built at the boundary")
        return await self._offer_cycle(request)

    async def step(self, request: InputRequest) -> OfferReceipt:
        """Backward-compatible alias for :meth:`offer`; not a raw DUT Step."""
        return await self.offer(request)

    async def offer_blocks(
        self, blocks, enable: int = 1, stall: int = 0
    ) -> OfferReceipt:
        """Offer a legal ROB block prefix for one cycle."""
        return await self.offer(
            request_with_blocks(blocks, enable=enable, stall=stall)
        )

    async def offer_block(
        self,
        ftqIdx: int,
        ftqOffset: int,
        itype: int,
        iretire: int,
        ilastsize: int,
        enable: int = 1,
        stall: int = 0,
    ) -> OfferReceipt:
        """Offer a single-block group boundary for one cycle."""
        block = valid_block(ftqIdx, ftqOffset, itype, iretire, ilastsize)
        return await self.offer_blocks((block,), enable=enable, stall=stall)

    async def idle(self, enable: int = 1, stall: int = 0) -> OfferReceipt:
        """Offer an empty ROB cycle with no new block."""
        return await self.offer(idle_request(enable=enable, stall=stall))

    async def finish(
        self,
        timeout_cycles: int = DEFAULT_FINISH_TIMEOUT_CYCLES,
        observe_cycles: int = DEFAULT_OBSERVE_CYCLES,
    ) -> None:
        """Drain planned idle cycles and settle every accepted group obligation.

        ``finish`` never resets the DUT, never injects responses, and never
        sends an unoffered group.  It only advances empty ROB cycles until the
        model's captured ingress is empty and the ledger has no outstanding
        identity, then observes a bounded quiet window for extra responses.
        """
        if timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be positive")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be nonnegative")

        cycles = 0
        while (
            self.checker.ledger.outstanding_ids()
            or self.model.has_valid_ingress
        ):
            if cycles >= timeout_cycles:
                outstanding = sorted(self.checker.ledger.outstanding_ids())
                raise TraceIncompleteError(
                    "Trace finish timeout with outstanding groups: "
                    + ", ".join(str(group_id) for group_id in outstanding)
                )
            await self.idle()
            cycles += 1

        self.checker.finish_check()

        for _ in range(observe_cycles):
            receipt = await self.idle()
            if receipt.accepted_groups:
                raise TraceCheckerError(
                    "unexpected group formed during the idle observe window"
                )
        self.checker.finish_check()

    @property
    def offered_block_count(self) -> int:
        """Valid blocks emitted so far; not proof of DUT acceptance."""
        return self.checker.ledger.offered_blocks

    @property
    def accepted_ids(self) -> set[int]:
        """Independent model obligations; not driver return or completion."""
        return self.checker.ledger.accepted_ids()

    @property
    def responded_ids(self) -> set[int]:
        """Identities actually observed on at least one output side."""
        return self.checker.ledger.responded_ids()

    @property
    def completed_ids(self) -> set[int]:
        """Identities observed on both pcMem and encoder."""
        return self.checker.ledger.completed_ids()

    @property
    def outstanding_ids(self) -> set[int]:
        """Accepted identities not yet completed or cancelled."""
        return self.checker.ledger.outstanding_ids()


__all__ = [
    "TraceEnv",
    "TraceChecker",
    "TraceCheckerError",
    "TraceIncompleteError",
    "TraceReferenceModel",
    "RobBlock",
    "TraceGroup",
    "InputRequest",
    "OfferReceipt",
    "OutputCycle",
    "idle_block",
    "idle_request",
    "request_with_blocks",
    "valid_block",
    "BLOCK_COUNT",
    "DEFAULT_FINISH_TIMEOUT_CYCLES",
    "DEFAULT_OBSERVE_CYCLES",
]
