#coding=utf8
"""Transaction environment facade for the real GPAMem DUT.

Responsibilities owned by this module
-------------------------------------
1. Physical ownership: the validated GPAMemBundle is claimed once per owner so
   the clock, reset, write subset, read subset and response observer cannot
   alias one another.
2. One Execution: a single toffee.Execution owns the two request drivers, the
   reset controller, the all-pin SamplingMonitor and the accepted coverage
   groups.  No test creates a second Execution or steps the DUT directly.
3. One advancing path: callers only await driver handles, Toffee triggers or
   environment methods.  The Execution pump is the only code that advances the
   backend.
4. One monitor consumer: exactly one external task calls monitor.recv().  That
   task resolves the per-identity ledger, runs the DIRECT response checker and
   feeds the same immutable snapshot to the coverage context.
5. Same-edge snapshot first: every sample is captured before any state update,
   so a read response, a write commit/cancel and a new acceptance on one edge
   are all judged from the same physical pins.
6. Bounded finish: finish() advances only idle clock edges, never fabricates a
   request or a response, never resets, and reports unresolved obligations
   instead of clearing them.

Timing contract
---------------
The monitor captures the pins at a rising edge before the edge's register
updates.  Therefore at sample edge t:

* the input pins are the request accepted at t;
* the output pins are the response to the read accepted at t-1;
* a write captured at t-1 commits at t when the held commit enable survives.

A write offered at T is accepted at T, commits at T+1 and is normally readable
from T+2.  A read offered at T is accepted at T and returns at T+1.  A
same-edge write and read to the same full 6-bit address returns the held write
data through the bypass path at T+1 and the committed array value at T+2.

The reference model is a register-level contract mirror, never a reader of DUT
output, so expected values are independent of the observed response.
"""

from __future__ import annotations

import asyncio
import sys
from collections import deque
from typing import Any, Callable, Deque, Dict, Optional, Tuple

from toffee import ClockCycles, Execution

import suites.backend.ctrl.testbenches.gpa_mem.coverage as coverage_defs

from .bundle import (
    CLOCK_PIN,
    GPAMemBundle,
    READ_PINS,
    RESET_PIN,
    RESPONSE_PINS,
    WRITE_PINS,
)
from .checker import GPAMemChecker
from .driver import GPAMemReadDriver, GPAMemResetController, GPAMemWriteDriver
from .model import GPAMemReferenceModel
from .monitor import GPAMemMonitor, GPAMemRawSample
from .transactions import (
    EnvironmentProtocolError,
    EnvironmentTimeoutError,
    IncompleteTransactionError,
    READ,
    ReadObservation,
    ReadRequest,
    STATUS_ACCEPTED,
    STATUS_CANCELLED,
    STATUS_COMMITTED,
    STATUS_OFFERED,
    STATUS_OPEN,
    TransactionLedger,
    TransactionRecord,
    WRITE,
    WriteRequest,
)

#: Default number of sampled edges allowed for a single acceptance/completion
#: obligation.  It is a sampled-edge budget, not a wall-clock timeout.
DEFAULT_TIMEOUT_CYCLES = 32

#: Extra idle edges advanced by finish() so the last response and the last
#: coverage sample are consumed before the ledger is declared conserved.
DEFAULT_OBSERVE_CYCLES = 2

#: Upper bound on cooperative event-loop turns used while waiting for the single
#: consumer to drain an already-captured sample.  It prevents a silent hang if
#: the consumer task has failed without publishing an error.
MAX_WAIT_SPINS = 200000


class GPAMemEnv:
    """Own one real GPAMem Execution, its drivers, monitor and checker.

    The environment has no ready/valid handshake.  A transaction is a one-cycle
    level assertion on a disjoint pin subset and its consequence is observed on
    a later sampled edge.  Identity therefore comes from the environment's own
    offering order plus the monitor capture order, not from a hardware tag.
    """

    def __init__(
        self,
        *,
        dut: Any,
        backend: Any,
        bundle: GPAMemBundle,
        clock: Any = None,
        coverage_context: Optional[coverage_defs.CoverageContext] = None,
        driver_capacity: int = 64,
        monitor_capacity: int = 256,
    ) -> None:
        if not isinstance(bundle, GPAMemBundle):
            raise TypeError("bundle must be a GPAMemBundle")
        if backend is None:
            raise ValueError("backend is required")
        self.dut = dut
        self.backend = backend
        self.bundle = bundle
        self.clock = clock if clock is not None else dut.clock

        # The bundle claim layer is the single physical ownership record.  Each
        # component owns a disjoint subset; the response observer never drives.
        bundle.claim("execution.clock", (CLOCK_PIN,))
        bundle.claim("environment.reset", (RESET_PIN,))
        bundle.claim("gpamem.write_driver", WRITE_PINS)
        bundle.claim("gpamem.read_driver", READ_PINS)
        bundle.claim("gpamem.read_response_monitor", RESPONSE_PINS)

        self.write_driver = GPAMemWriteDriver(
            self.clock, bundle, capacity=driver_capacity
        )
        self.read_driver = GPAMemReadDriver(
            self.clock, bundle, capacity=driver_capacity
        )
        self.reset_controller = GPAMemResetController(
            self.clock, bundle[RESET_PIN]
        )
        self.monitor = GPAMemMonitor(
            dut, self.clock, capacity=monitor_capacity
        )

        # Independent expected state and the per-identity obligation ledger.
        self.model = GPAMemReferenceModel()
        self.ledger = TransactionLedger()
        self.checker = GPAMemChecker()

        # Coverage is assembled through its accepted public factory.  That
        # factory returns an inert Execution; it is never entered.  Only the
        # bound groups it produced are handed to the one real Execution below,
        # so no second pump, monitor or driver exists.
        self.coverage_context = (
            coverage_context
            if coverage_context is not None
            else coverage_defs.CoverageContext()
        )
        # The coverage collector requires the sampling clock owned by the
        # Execution backend (the XClock), while the request drivers deliberately
        # use the XData clock pin for one-cycle level drives.  They are the same
        # physical clock; pass the backend-owned one to the coverage factory.
        coverage_clock = getattr(backend, "clock", self.clock)
        factory_execution = coverage_defs.build_coverage(
            backend, coverage_clock, dut, self.coverage_context
        )
        self.coverage_groups = tuple(
            getattr(factory_execution, "gpamem_coverage_groups", ())
        )
        if len(self.coverage_groups) != len(
            coverage_defs.FORMAL_GROUP_NAMES
        ):
            raise EnvironmentProtocolError(
                "coverage factory did not return all formal groups"
            )
        del factory_execution

        self.execution = Execution(
            backend,
            drivers=(
                self.write_driver,
                self.read_driver,
                self.reset_controller,
            ),
            monitors=(self.monitor,),
            coverage=self.coverage_groups,
        )

        self._entered = False
        self._stopping = False
        self._consumer_task: Optional[asyncio.Task] = None
        self._consumer_error: Optional[BaseException] = None
        self._processed_cycle = -1
        self._captured_edges = 0
        self._accepted_read_run = 0
        self._empty_run = 0
        self._prev_sample: Optional[GPAMemRawSample] = None
        # Bounded raw-pin history.  It is evidence for observation-only
        # scenarios (idle hold, write-no-response): every entry is an immutable
        # same-edge snapshot already consumed by the ledger/checker.  The ring
        # is bounded so a long run cannot grow without limit.
        self._samples: Deque[GPAMemRawSample] = deque(
            maxlen=max(256, monitor_capacity * 4)
        )

    # ------------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------------
    async def __aenter__(self) -> "GPAMemEnv":
        if self._entered:
            raise RuntimeError("environment is already entered")
        await self.execution.__aenter__()
        self._entered = True
        try:
            # Reset starts deasserted.  A reset pulse is created only by the
            # explicit reset() method and is held across a sampled edge.
            self.reset_controller.drive(0)
            self._consumer_task = self.execution.external_task(
                self._consume(), name="gpamem-single-consumer"
            )
            await asyncio.sleep(0)
            return self
        except BaseException:
            await self.execution.__aexit__(*sys.exc_info())
            self._entered = False
            raise

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        # Cleanup never invents a completion and never calls finish() again.
        # A body failure is passed through unchanged; only genuine cleanup
        # errors raised by the Execution are allowed to surface.
        if not self._entered:
            return None
        self._stopping = True
        task = self._consumer_task
        self._consumer_task = None
        if task is not None:
            if not task.done():
                task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except BaseException as error:
                if self._consumer_error is None:
                    self._consumer_error = error
        try:
            await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._entered = False
        return None

    def _require_entered(self) -> None:
        if not self._entered:
            raise RuntimeError("environment is not entered")

    @property
    def entered(self) -> bool:
        """True only between a successful __aenter__ and __aexit__."""
        return self._entered

    def _throw_if_consumer_failed(self) -> None:
        if self._consumer_error is not None:
            raise self._consumer_error

    # ------------------------------------------------------------------
    # single monitor consumer
    # ------------------------------------------------------------------
    async def _consume(self) -> None:
        """The only caller of monitor.recv() in the whole environment."""
        try:
            while True:
                transfer = await self.monitor.recv()
                self._process(transfer)
        except asyncio.CancelledError:
            raise
        except BaseException as error:
            if self._stopping:
                return
            self._consumer_error = error
            raise

    def _process(self, transfer: Any) -> None:
        """Resolve one same-edge snapshot and then advance reference state."""
        sample = transfer.value
        if not isinstance(sample, GPAMemRawSample):
            raise EnvironmentProtocolError(
                "monitor delivered a non-GPAMemRawSample snapshot"
            )
        cycle = int(sample.cycle)
        if cycle <= self._processed_cycle:
            raise EnvironmentProtocolError(
                f"monitor samples are not strictly increasing at cycle {cycle}"
            )

        # 1. Resolve the read accepted at the previous edge.  Expected is
        #    computed from the pre-edge model, never from the observed output.
        accepted_reads = self.ledger.accepted_unresolved(READ)
        if len(accepted_reads) > 1:
            raise EnvironmentProtocolError(
                "more than one accepted read is awaiting its response"
            )
        read_record = accepted_reads[0] if accepted_reads else None
        if read_record is not None:
            expected = self.model.compute_output(sample.reset)
            observed = ReadObservation(
                gpaddr=int(sample.read_gpaddr),
                flag=int(sample.read_flag),
            )
            if expected is None:
                # O-RESET-01: a never-written entry is undefined.  The read is
                # recorded as an observation only; it is neither PASS nor FAIL.
                self.ledger.observe_without_expected(
                    read_record,
                    observed,
                    cycle,
                    note=(
                        "stored entry is undefined under O-RESET-01; "
                        "observation is not a functional pass"
                    ),
                )
            else:
                self.checker.check_read(
                    expected=expected,
                    observed=observed,
                    request=read_record.request,
                    observed_event=transfer.event,
                )
                self.ledger.complete_read(
                    read_record,
                    expected,
                    observed,
                    cycle,
                    passed=True,
                )

        # 2. Resolve the write captured at the previous edge.  will_commit()
        #    uses only pre-edge state, so reset suppression and a write that
        #    was captured while reset was high are both judged correctly.
        accepted_writes = self.ledger.accepted_unresolved(WRITE)
        if len(accepted_writes) > 1:
            raise EnvironmentProtocolError(
                "more than one accepted write is awaiting commit"
            )
        write_record = accepted_writes[0] if accepted_writes else None
        if write_record is not None:
            if self.model.will_commit(sample.reset):
                self.ledger.commit(write_record, cycle)
            else:
                reason = (
                    "reset suppressed the held write commit"
                    if int(sample.reset)
                    else "held write commit enable was not retained"
                )
                self.ledger.cancel(write_record, cycle, note=reason)

        # 3. Build transaction-derived coverage facts from pre-edge state.
        coverage_sample = self._build_coverage_sample(
            sample, read_record=read_record
        )

        # 4. Advance the independent model by exactly this sampled edge.
        self.model.apply(sample)

        # 5. Accept this edge's new requests after older obligations resolved.
        if int(sample.wen):
            offer = self.ledger.pop_offer(WRITE)
            if offer is None:
                raise EnvironmentProtocolError(
                    f"wen=1 at cycle {cycle} without an offered write"
                )
            self.ledger.mark_accepted(offer, cycle)
        if int(sample.read_valid):
            offer = self.ledger.pop_offer(READ)
            if offer is None:
                raise EnvironmentProtocolError(
                    f"read_valid=1 at cycle {cycle} without an offered read"
                )
            self.ledger.mark_accepted(offer, cycle)

        # 6. The single consumer feeds coverage from this same snapshot.
        self.coverage_context.observe(coverage_sample)

        # 7. Update the transaction-derived run counters for the next sample.
        self._processed_cycle = cycle
        self._captured_edges += 1
        if int(sample.read_valid):
            self._accepted_read_run += 1
            self._empty_run = 0
        else:
            self._accepted_read_run = 0
            self._empty_run += 1
        self._prev_sample = sample
        self._samples.append(sample)

    # ------------------------------------------------------------------
    # coverage facts
    # ------------------------------------------------------------------
    def _stored_source(
        self, sample: GPAMemRawSample
    ) -> Tuple[Optional[int], Optional[int]]:
        """Return the value the current output is derived from.

        Bypass uses the held write data only while reset is low; otherwise the
        array entry is the source.  A never-written entry stays None.
        """
        raddr = self.model.raddr_dup
        if raddr is None:
            return None, None
        bypass = (
            bool(self.model.wen_last)
            and not int(sample.reset)
            and self.model.waddr_dup is not None
            and int(self.model.waddr_dup) == int(raddr)
        )
        if bypass:
            return self.model.r_gpaddr, self.model.r_flag
        return self.model.peek(int(raddr))

    def _build_coverage_sample(
        self,
        sample: GPAMemRawSample,
        *,
        read_record: Optional[TransactionRecord],
    ) -> coverage_defs.CoverageSample:
        stored_gpaddr, stored_flag = (
            self._stored_source(sample) if read_record is not None else (None, None)
        )

        notes: Dict[str, Any] = {}
        held_read = self.model.raddr_dup is not None
        if self.model.wen_last and held_read:
            if int(sample.reset):
                notes["bypass_kind"] = "reset_suppressed"
                notes["bypass_result_class"] = "suppressed_old_stored"
            elif int(self.model.waddr_dup) == int(self.model.raddr_dup):
                notes["bypass_kind"] = "hit_same_addr"
                notes["bypass_result_class"] = "uses_wdata"
            elif (int(self.model.waddr_dup) >> 4) == (
                int(self.model.raddr_dup) >> 4
            ):
                notes["bypass_kind"] = "miss_same_bank"
                notes["bypass_result_class"] = "uses_old_stored"
            else:
                notes["bypass_kind"] = "miss_diff_bank"
                notes["bypass_result_class"] = "uses_old_stored"

        if int(sample.wen) and int(sample.read_valid):
            write_bank = int(sample.waddr) >> 4
            read_bank = int(sample.ftq_ptr) >> 4
            if write_bank < read_bank:
                notes["parallel_direction"] = "write_a_read_b"
            elif write_bank > read_bank:
                notes["parallel_direction"] = "write_b_read_a"

        if int(sample.reset):
            notes["reset_window"] = (
                "sampled_uncommitted"
                if self.model.wen_last
                else "idle_cycle"
            )

        if int(sample.read_valid) == 0 and int(sample.wen):
            if (
                self.model.raddr_dup is not None
                and int(sample.waddr) == int(self.model.raddr_dup)
            ):
                notes["idle_write_same_addr"] = "same_addr_write"
            else:
                notes["idle_write_same_addr"] = "no_write"
        elif int(sample.read_valid) == 0:
            notes["idle_write_same_addr"] = "no_write"

        if int(sample.read_valid) == 0:
            previous = self._prev_sample
            if previous is None:
                notes["idle_output_class"] = "not_observed"
            elif (
                int(previous.read_gpaddr) == int(sample.read_gpaddr)
                and int(previous.read_flag) == int(sample.read_flag)
            ):
                notes["idle_output_class"] = "hold"
            elif (
                int(sample.wen)
                and self.model.raddr_dup is not None
                and int(sample.waddr) == int(self.model.raddr_dup)
            ):
                notes["idle_output_class"] = "changed_by_same_addr_write"
            else:
                notes["idle_output_class"] = "changed_by_array"

        return coverage_defs.CoverageSample(
            cycle=int(sample.cycle),
            reset=int(sample.reset),
            wen=int(sample.wen),
            waddr=int(sample.waddr),
            wdata_gpaddr=int(sample.wdata_gpaddr),
            wdata_flag=int(sample.wdata_flag),
            read_valid=int(sample.read_valid),
            ftq_ptr=int(sample.ftq_ptr),
            ftq_offset=int(sample.ftq_offset),
            is_rvc=int(sample.is_rvc),
            read_gpaddr=int(sample.read_gpaddr),
            read_flag=int(sample.read_flag),
            write_accepted=bool(int(sample.wen)),
            read_accepted=bool(int(sample.read_valid)),
            read_output_is_t1=read_record is not None,
            stored_gpaddr=None if stored_gpaddr is None else int(stored_gpaddr),
            stored_flag=None if stored_flag is None else int(stored_flag),
            accepted_read_run=(
                self._accepted_read_run + 1 if int(sample.read_valid) else 0
            ),
            empty_run_length=(
                self._empty_run + 1 if int(sample.read_valid) == 0 else 0
            ),
            notes=notes,
        )

    # ------------------------------------------------------------------
    # bounded waits and idle advancement
    # ------------------------------------------------------------------
    async def _wait_for(
        self,
        predicate: Callable[[], bool],
        *,
        timeout_cycles: int,
        what: str,
    ) -> None:
        if not isinstance(timeout_cycles, int) or isinstance(timeout_cycles, bool):
            raise TypeError("timeout_cycles must be an integer")
        if timeout_cycles < 1:
            raise ValueError("timeout_cycles must be positive")
        deadline = self.monitor.capture_count + timeout_cycles
        spins = 0
        while True:
            self._throw_if_consumer_failed()
            if predicate():
                return
            if self.monitor.capture_count > deadline:
                raise EnvironmentTimeoutError(
                    f"{what}: no resolution within {timeout_cycles} sampled cycles"
                )
            spins += 1
            if spins > MAX_WAIT_SPINS:
                raise EnvironmentTimeoutError(
                    f"{what}: consumer made no progress"
                )
            await asyncio.sleep(0)

    async def _drain_to(self, target_cycle: int) -> None:
        await self._wait_for(
            lambda: self._processed_cycle >= target_cycle,
            timeout_cycles=4,
            what=f"monitor drain to cycle {target_cycle}",
        )

    async def wait_until(
        self,
        predicate: Callable[[], bool],
        *,
        timeout_cycles: int = DEFAULT_TIMEOUT_CYCLES,
        what: str = "condition",
    ) -> None:
        """Wait for an already-driven edge to be processed by the consumer.

        This method never advances the clock and never drives a pin.  The
        caller must already have an acceptance, idle or reset path in flight
        that makes the monitor capture new samples.  It is the public bounded
        wait used by the transaction API facade.
        """
        self._require_entered()
        await self._wait_for(
            predicate, timeout_cycles=timeout_cycles, what=what
        )

    async def idle(self, cycles: int = 1) -> int:
        """Advance idle clock edges without driving a new request."""
        self._require_entered()
        if isinstance(cycles, bool) or not isinstance(cycles, int):
            raise TypeError("idle cycles must be an integer")
        if cycles < 1:
            raise ValueError("idle cycles must be positive")
        start = self.monitor.capture_count
        await ClockCycles(self.clock, cycles)
        await self._drain_to(start + cycles - 1)
        return self._processed_cycle

    async def reset(self, *, cycles: int = 2) -> Dict[str, object]:
        """Hold active-high reset across sampled edges, then release it.

        The monitor can only observe a level at a rising edge, so a pulse
        shorter than one sampled edge is not representable at this layer.  The
        reset clears only the write-commit enable; the array and the captured
        read address/offset context are intentionally preserved.
        """
        self._require_entered()
        start = self.monitor.capture_count
        await self.reset_controller.hold(1, cycles)
        self.reset_controller.drive(0)
        await self.idle(1)
        await self._drain_to(self.monitor.capture_count - 1)
        return {
            "start_cycle": start,
            "reset_edges": cycles,
            "processed_cycle": self._processed_cycle,
            "counts": self.ledger.counts(),
        }

    # ------------------------------------------------------------------
    # transaction API
    # ------------------------------------------------------------------
    async def offer_write(
        self,
        request: WriteRequest,
        *,
        timeout_cycles: int = DEFAULT_TIMEOUT_CYCLES,
    ) -> TransactionRecord:
        """Offer one write and wait only for its acceptance edge."""
        self._require_entered()
        if not isinstance(request, WriteRequest):
            raise TypeError("offer_write expects WriteRequest")
        record = self.ledger.offer_write(
            request, self.monitor.capture_count
        )
        handle = self.write_driver.send(request)
        await handle
        await self._wait_for(
            lambda: record.status != STATUS_OFFERED,
            timeout_cycles=timeout_cycles,
            what=f"write acceptance for {request.uid}",
        )
        return record

    async def write(
        self,
        request: WriteRequest,
        *,
        timeout_cycles: int = DEFAULT_TIMEOUT_CYCLES,
    ) -> TransactionRecord:
        """Offer a write, then settle its T+1 commit or reset cancellation."""
        record = await self.offer_write(
            request, timeout_cycles=timeout_cycles
        )
        await self.idle(1)
        await self._wait_for(
            lambda: record.status != STATUS_ACCEPTED,
            timeout_cycles=timeout_cycles,
            what=f"write commit for {request.uid}",
        )
        return record

    async def offer_read(
        self,
        request: ReadRequest,
        *,
        timeout_cycles: int = DEFAULT_TIMEOUT_CYCLES,
    ) -> TransactionRecord:
        """Offer one read and wait only for its acceptance edge."""
        self._require_entered()
        if not isinstance(request, ReadRequest):
            raise TypeError("offer_read expects ReadRequest")
        record = self.ledger.offer_read(
            request, self.monitor.capture_count
        )
        handle = self.read_driver.send(request)
        await handle
        await self._wait_for(
            lambda: record.status != STATUS_OFFERED,
            timeout_cycles=timeout_cycles,
            what=f"read acceptance for {request.uid}",
        )
        return record

    async def read(
        self,
        request: ReadRequest,
        *,
        timeout_cycles: int = DEFAULT_TIMEOUT_CYCLES,
    ) -> TransactionRecord:
        """Offer a read and settle its T+1 returned (or OPEN) observation."""
        record = await self.offer_read(
            request, timeout_cycles=timeout_cycles
        )
        await self.idle(1)
        await self._wait_for(
            lambda: record.status != STATUS_ACCEPTED,
            timeout_cycles=timeout_cycles,
            what=f"read return for {request.uid}",
        )
        return record

    async def write_read(
        self,
        write_request: WriteRequest,
        read_request: ReadRequest,
        *,
        settle: bool = True,
        timeout_cycles: int = DEFAULT_TIMEOUT_CYCLES,
    ) -> Tuple[TransactionRecord, TransactionRecord]:
        """Launch a write and a read on the same sampled rising edge.

        Both drivers own disjoint pin subsets.  Execution is paused while both
        workers register their one-cycle drive, so neither can be accepted one
        edge earlier than the other.

        With settle=True the returned records are settled through the shared
        T+1 edge (read response and write commit/cancel).  With settle=False
        the call returns immediately after both requests are accepted at T, so
        the caller can change the reset level before the T+1 edge (the
        reset-suppression scenario).
        """
        self._require_entered()
        if not isinstance(write_request, WriteRequest):
            raise TypeError("write_read expects a WriteRequest first")
        if not isinstance(read_request, ReadRequest):
            raise TypeError("write_read expects a ReadRequest second")
        write_record = self.ledger.offer_write(
            write_request, self.monitor.capture_count
        )
        read_record = self.ledger.offer_read(
            read_request, self.monitor.capture_count
        )
        async with self.execution.paused():
            write_handle = self.write_driver.send(write_request)
            read_handle = self.read_driver.send(read_request)
            # Let both workers reach their one-cycle drive registration while
            # the pump is paused, so both land on the same next rising edge.
            for _ in range(4):
                await asyncio.sleep(0)
        await write_handle
        await read_handle
        await self._wait_for(
            lambda: write_record.status != STATUS_OFFERED
            and read_record.status != STATUS_OFFERED,
            timeout_cycles=timeout_cycles,
            what="same-edge write/read acceptance",
        )
        if not isinstance(settle, bool):
            raise TypeError("settle must be a boolean")
        if settle:
            await self.idle(1)
            await self._wait_for(
                lambda: write_record.status != STATUS_ACCEPTED
                and read_record.status != STATUS_ACCEPTED,
                timeout_cycles=timeout_cycles,
                what="same-edge write/read completion",
            )
        return write_record, read_record

    async def hold_write_through_reset(
        self,
        request: WriteRequest,
        *,
        reset_edges: int = 2,
        revoke: bool = False,
        timeout_cycles: int = DEFAULT_TIMEOUT_CYCLES,
    ) -> Dict[str, object]:
        """Hold one stable write level across a reset window and its release.

        Legal stimulus for SC-RESET-WEN-HOLD-COMMIT and
        SC-RESET-WEN-REVOKE-NOCOMMIT.  Reset is raised, the write pins keep the
        same fixed payload, and every sampled reset edge consumes one offered
        write.  Reset clears the write-commit enable on each reset edge, so
        those capture records are cancelled; the release edge either keeps the
        same level (exactly one later commit) or revokes wen first (no commit).
        The payload never changes while reset is high, so an old and a current
        value cannot be confused.
        """
        self._require_entered()
        if not isinstance(request, WriteRequest):
            raise TypeError("hold_write_through_reset expects WriteRequest")
        if isinstance(reset_edges, bool) or not isinstance(reset_edges, int):
            raise TypeError("reset_edges must be an integer")
        if reset_edges < 1:
            raise ValueError("reset_edges must be positive")
        if not isinstance(revoke, bool):
            raise TypeError("revoke must be a boolean")
        # A held level needs every accepted edge to have its own offer, and
        # this method must not absorb an older unresolved obligation.
        self.ledger.require_no_outstanding()

        records = []
        reset_records = []
        release_record = None
        try:
            self.reset_controller.drive(1)
            self.write_driver.drive_level(request)
            for index in range(reset_edges):
                held = WriteRequest(
                    uid=request.uid + "#reset%d" % index,
                    addr=request.addr,
                    data=request.data,
                    flag=request.flag,
                )
                record = self.ledger.offer_write(
                    held, self.monitor.capture_count
                )
                records.append(record)
                reset_records.append(record)
                await self.idle(1)
                await self._wait_for(
                    lambda record=record: record.status != STATUS_OFFERED,
                    timeout_cycles=timeout_cycles,
                    what="held-write acceptance " + record.uid,
                )
            if revoke:
                # Revoke wen before the synchronized release edge; the last
                # reset-window capture must not be committed.
                self.write_driver.clear_level()
                self.reset_controller.drive(0)
                await self.idle(1)
                self._throw_if_consumer_failed()
            else:
                release_request = WriteRequest(
                    uid=request.uid + "#release",
                    addr=request.addr,
                    data=request.data,
                    flag=request.flag,
                )
                release_record = self.ledger.offer_write(
                    release_request, self.monitor.capture_count
                )
                records.append(release_record)
                self.reset_controller.drive(0)
                await self.idle(1)
                await self._wait_for(
                    lambda: release_record.status != STATUS_OFFERED,
                    timeout_cycles=timeout_cycles,
                    what="release-edge write acceptance",
                )
                # Drop the level so the next edge commits the release-edge
                # capture and does not offer another write.
                self.write_driver.clear_level()
                await self.idle(1)
                await self._wait_for(
                    lambda: release_record.status
                    in (STATUS_COMMITTED, STATUS_CANCELLED),
                    timeout_cycles=timeout_cycles,
                    what="release-edge write commit",
                )
        finally:
            self.write_driver.clear_level()
            self.reset_controller.drive(0)

        committed = [r for r in records if r.status == STATUS_COMMITTED]
        cancelled = [r for r in records if r.status == STATUS_CANCELLED]
        return {
            "reset_edges": reset_edges,
            "revoke": revoke,
            "records": tuple(records),
            "reset_records": tuple(reset_records),
            "release_record": release_record,
            "committed": tuple(committed),
            "cancelled": tuple(cancelled),
        }

    def drive_reset_level(self, value: int) -> None:
        """Drive the real asynchronous reset level without advancing time."""
        self._require_entered()
        self.reset_controller.drive(value)

    @property
    def samples(self) -> Tuple[GPAMemRawSample, ...]:
        """Bounded immutable raw-pin history already consumed by the ledger."""
        return tuple(self._samples)

    def sample_at(self, cycle: int) -> GPAMemRawSample:
        """Return the retained same-edge snapshot for one monitor cycle."""
        if isinstance(cycle, bool) or not isinstance(cycle, int):
            raise TypeError("cycle must be an integer")
        for sample in reversed(self._samples):
            if sample.cycle == cycle:
                return sample
        raise KeyError("no retained sample at cycle %d" % cycle)

    def interface_contract(self) -> Dict[str, object]:
        """Static 10-input/2-output interface facts, never a sampled response."""
        inputs = tuple(self.bundle.input_names)
        outputs = tuple(self.bundle.output_names)
        return {
            "inputs": inputs,
            "outputs": outputs,
            "pins": inputs + outputs,
            "input_count": len(inputs),
            "output_count": len(outputs),
            "write_completion_channel": None,
            "write_completion_gap": "OB-WDATA",
        }

    # ------------------------------------------------------------------
    # finish and evidence
    # ------------------------------------------------------------------
    async def finish(
        self,
        *,
        timeout_cycles: int = DEFAULT_TIMEOUT_CYCLES,
        observe_cycles: int = DEFAULT_OBSERVE_CYCLES,
    ) -> Dict[str, object]:
        """Settle every observed obligation without inventing new traffic.

        Only idle edges are advanced.  No reset, no request, no response and no
        ledger entry is fabricated.  The method raises if outstanding work
        remains after the budget, or if the single consumer failed.
        """
        self._require_entered()
        if isinstance(timeout_cycles, bool) or not isinstance(timeout_cycles, int):
            raise TypeError("timeout_cycles must be an integer")
        if isinstance(observe_cycles, bool) or not isinstance(observe_cycles, int):
            raise TypeError("observe_cycles must be an integer")
        if timeout_cycles < 0 or observe_cycles < 0:
            raise ValueError("finish budgets cannot be negative")

        remaining = timeout_cycles
        while self.ledger.counts()["outstanding"] > 0 and remaining > 0:
            await self.idle(1)
            remaining -= 1
        if observe_cycles:
            await self.idle(observe_cycles)
        await self._drain_to(self.monitor.capture_count - 1)
        self._throw_if_consumer_failed()
        self.ledger.require_no_outstanding()
        return self.summary()

    def summary(self) -> Dict[str, object]:
        return {
            "counts": self.ledger.counts(),
            "ledger": self.ledger.summary(),
            "checker": self.checker.summary(),
            "monitor_captures": self.monitor.capture_count,
            "processed_cycle": self._processed_cycle,
            "coverage_groups": list(coverage_defs.FORMAL_GROUP_NAMES),
            "model_state": self.model.state_snapshot(),
        }


__all__ = [
    "DEFAULT_TIMEOUT_CYCLES",
    "DEFAULT_OBSERVE_CYCLES",
    "GPAMemEnv",
]
