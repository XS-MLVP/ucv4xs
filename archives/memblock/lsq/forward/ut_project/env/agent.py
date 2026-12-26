"""ForwardModule transaction environment (agent/env layer).

Wires the real DUT Bundle, single-owner input driver, immutable cycle monitor,
independent obligation checker, Toffee Execution/XCommClockBackend and the
formal functional coverage groups into one environment. Tests call only the
public transaction API on this object; they never touch physical pins or poll
DUT state directly.

Baseline protocol (contract has no reset/ready):
- Drive all non-clock inputs to zero and advance rising edges until the
  uninitialized S1/S2 valid pipeline drains (observed all s2Resp.valid=0 on
  consecutive edges after at least two idle edges).
- Every accepted query carries an explicit independent ExpectedResponse; the
  checker verifies S0 accept, S1 kill cancellation, exact 2-edge S2 response,
  payload/identity fields and obligation conservation.
- finish() only advances idle cycles (never resets or fabricates responses)
  and fails if any obligation remains or an extra response appears.
"""

from __future__ import annotations

import asyncio
from collections import deque
from typing import Any, Callable, Mapping

from toffee import Agent, Execution, RisingEdge, XCommClockBackend

import coverage as forward_coverage
from checker import (
    IDLE,
    CheckerStatus,
    CycleCheckResult,
    ForwardCheckError,
    ForwardChecker,
    IncompleteObligationError,
)
from env.bundle import ForwardModuleBundle, BundlePortError
from env.coverage_sampler import ForwardCoverageSampler
from env.driver import ForwardInputDriver
from env.monitor import ForwardCycleMonitor
from transactions import (
    LANE_COUNT,
    TRANSACTION_ACCEPTED,
    TRANSACTION_CANCELLED,
    TRANSACTION_COMPLETED,
    TRANSACTION_OFFERED,
    CtrlInfo,
    CycleSnapshot,
    ExpectedResponse,
    LaneResponse,
    LoadQuery,
    StoreEntry,
    TransactionHandle,
    UnalignEntry,
    build_cycle_snapshot,
)


class EnvironmentStateError(RuntimeError):
    """Environment misuse or lifecycle error (not a DUT verdict)."""


class BaselineNotDrainedError(AssertionError):
    """The public S1/S2 valid baseline could not be drained with idle inputs."""


class TransactionTimeoutError(EnvironmentStateError):
    """A bounded wait for S0 acceptance or S2 response delivery timed out."""


def classify_pipe_outcome(response: LaneResponse) -> int:
    """Map an observed S2 response into the declared G-PIPE outcome domain.

    Priority follows the response reason flags: explicit forwardInvalid replay,
    matchInvalid replay, addrInvalid wait, dataInvalid unknown, otherwise the
    normal forward result domain. The classification only labels an observed
    response after its independent expected comparison has passed.
    """
    if response.valid != 1:
        raise ValueError("cannot classify a non-valid response")
    if response.forward_invalid:
        return forward_coverage.PIPE_OUT_FORWARD_INVALID_REPLAY
    if response.match_invalid:
        return forward_coverage.PIPE_OUT_MATCH_INVALID_REPLAY
    if response.addr_invalid_valid:
        return forward_coverage.PIPE_OUT_ADDR_INVALID_WAIT
    if response.data_invalid_valid:
        return forward_coverage.PIPE_OUT_DATA_INVALID_UNKNOWN
    return forward_coverage.PIPE_OUT_FORWARD


class ForwardModuleEnvironment:
    """Transaction environment over one real native ForwardModule DUT."""

    def __init__(self, dut: Any, *, path: str = "forward") -> None:
        self.dut = dut
        self.bundle = ForwardModuleBundle.bind(dut, path=path)
        self.checker = ForwardChecker()
        self.coverage_recorder = forward_coverage.CoverageRecorder()
        self._coverage_observers: list[
            Callable[[CycleSnapshot, CycleCheckResult], None]
        ] = []
        # Derived transaction coverage shares the same recorder and is fed the
        # immutable monitor snapshot after independent checker comparison.
        self.coverage_sampler = ForwardCoverageSampler(
            recorder=self.coverage_recorder
        )
        self.add_coverage_observer(self._observe_derived_coverage)
        clock_getter = getattr(dut, "GetXClock", None)
        if not callable(clock_getter):
            raise EnvironmentStateError(
                "DUT must expose GetXClock() for XCommClockBackend timing"
            )
        self._xclock = clock_getter()
        self.driver = ForwardInputDriver(self.bundle, self._xclock)
        self.monitor = ForwardCycleMonitor(self.bundle, self._xclock)
        self.agent = Agent(
            "forward",
            driver=self.driver,
            monitors={"cycle": self.monitor},
        )
        self.driver.attach_env(self)
        self.backend: XCommClockBackend | None = None
        self.execution: Execution | None = None
        self.direct_coverage_groups: tuple[Any, ...] = ()
        self._started = False
        self._clock_initialized = False
        self._queues: dict[int, deque[TransactionHandle]] = {
            lane: deque() for lane in range(LANE_COUNT)
        }
        self._s1_active: dict[int, TransactionHandle | None] = {
            lane: None for lane in range(LANE_COUNT)
        }
        self._handles: dict[int, TransactionHandle] = {}
        self._next_uid = 0
        self._baseline_done = False

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def start(self, *, baseline: bool = True) -> "ForwardModuleEnvironment":
        if self._started:
            raise EnvironmentStateError("environment already started")
        if not self._clock_initialized:
            # Register the real clock port with the DUT's XClock so the
            # unified Execution/backend owns advancing it.
            self.dut.InitClock("clock")
            self._clock_initialized = True
        self.backend = XCommClockBackend(self._xclock)
        self.direct_coverage_groups = tuple(
            forward_coverage.build_direct_groups(self.dut)
        )
        self.execution = Execution(
            self.backend,
            agents=[self.agent],
            coverage=self.direct_coverage_groups,
        )
        try:
            await self.execution.__aenter__()
            self._started = True
            # Claim every declared port for its unique declared owner in the
            # strict ownership registry; duplicate/foreign claims now fail.
            for owner in self.bundle.owners():
                self.bundle.claim(owner)
            if baseline:
                await self.baseline()
        except BaseException:
            await self.close()
            raise
        return self

    async def close(self) -> None:
        execution = self.execution
        backend = self.backend
        self.execution = None
        self.backend = None
        self._started = False
        errors: list[BaseException] = []
        if execution is not None:
            try:
                await execution.__aexit__(None, None, None)
            except BaseException as error:  # preserve cleanup error
                errors.append(error)
        if backend is not None:
            try:
                backend.close()
            except BaseException as error:
                errors.append(error)
        if errors:
            if len(errors) == 1:
                raise errors[0]
            raise RuntimeError(f"multiple cleanup errors: {errors!r}")

    async def __aenter__(self) -> "ForwardModuleEnvironment":
        return await self.start()

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.close()

    # ------------------------------------------------------------------
    # Coverage integration (same snapshot consumption path)
    # ------------------------------------------------------------------
    @property
    def coverage(self) -> forward_coverage.CoverageRecorder:
        return self.coverage_recorder

    def add_coverage_observer(
        self, observer: Callable[[CycleSnapshot, CycleCheckResult], None]
    ) -> None:
        """Register a synchronous coverage sampler fed the same snapshot."""
        if not callable(observer):
            raise TypeError("coverage observer must be callable")
        self._coverage_observers.append(observer)

    def _observe_derived_coverage(
        self, snapshot: CycleSnapshot, result: CycleCheckResult
    ) -> None:
        self.coverage_sampler.observe(
            snapshot,
            result,
            handles=self._handles,
            checker=self.checker,
        )

    def sample_coverage(self, method_name: str, *args: Any, **kwargs: Any) -> Any:
        """Dispatch to CoverageRecorder on the environment consumption path."""
        method = getattr(self.coverage_recorder, method_name, None)
        if not callable(method):
            raise AttributeError(
                f"coverage recorder has no sampling method {method_name!r}"
            )
        return method(*args, **kwargs)

    def _consume_result(
        self, snapshot: CycleSnapshot, result: CycleCheckResult
    ) -> None:
        # Formal transaction coverage is sampled here from the same immutable
        # snapshot and after the independent comparison, never from tests.
        for event in result.lanes:
            if (
                event.completed
                and event.completed_actual is not None
                and event.completed_actual.valid == 1
            ):
                outcome = classify_pipe_outcome(event.completed_actual)
                self.coverage_recorder.sample_pipe(outcome, 2, event.lane)
        for observer in self._coverage_observers:
            observer(snapshot, result)

    def _apply_checker_events(
        self, snapshot: CycleSnapshot, result: CycleCheckResult
    ) -> None:
        """Advance per-UID handles from the checker's same-edge event record."""
        for event in result.lanes:
            if event.accepted and event.accepted_uid is not None:
                handle = self._handles.get(event.accepted_uid)
                if handle is None:
                    raise EnvironmentStateError(
                        f"checker accepted unknown transaction uid {event.accepted_uid}"
                    )
                handle.state = TRANSACTION_ACCEPTED
                handle.accepted_cycle = event.accepted_cycle
            if event.completed and event.completed_uid is not None:
                handle = self._handles.get(event.completed_uid)
                if handle is None:
                    raise EnvironmentStateError(
                        f"checker completed unknown transaction uid {event.completed_uid}"
                    )
                handle.state = TRANSACTION_COMPLETED
                handle.completed_cycle = event.completed_cycle
                handle.response = event.completed_actual
                handle.response_cycle = event.completed_cycle
            if event.cancelled and event.cancelled_uid is not None:
                handle = self._handles.get(event.cancelled_uid)
                if handle is None:
                    raise EnvironmentStateError(
                        f"checker cancelled unknown transaction uid {event.cancelled_uid}"
                    )
                handle.state = TRANSACTION_CANCELLED
                handle.cancelled_cycle = event.cancelled_cycle
        # Capture the actual would-be S2 edge observation (valid=0) for a
        # cancelled UID so receive() returns the checked pipeline result.
        for handle in self._handles.values():
            if (
                handle.state == TRANSACTION_CANCELLED
                and handle.response is None
                and handle.accepted_cycle is not None
                and self.checker.cycle_index == handle.accepted_cycle + 2
            ):
                handle.response = snapshot.response(handle.lane)
                handle.response_cycle = self.checker.cycle_index

    # ------------------------------------------------------------------
    # Input configuration (transaction-level, driver owns pins)
    # ------------------------------------------------------------------
    def _require_started(self) -> None:
        if not self._started or self.execution is None:
            raise EnvironmentStateError("environment is not started")

    def set_store(self, entry: StoreEntry) -> None:
        self._require_started()
        if not isinstance(entry, StoreEntry):
            raise TypeError("set_store requires a StoreEntry")
        self.driver.drive_store(entry)

    def clear_store_bank(self) -> None:
        self._require_started()
        self.driver.clear_store_bank()

    def set_unalign(self, entry: UnalignEntry) -> None:
        self._require_started()
        if not isinstance(entry, UnalignEntry):
            raise TypeError("set_unalign requires an UnalignEntry")
        self.driver.drive_unalign(entry)

    def set_ctrl_info(self, info: CtrlInfo) -> None:
        self._require_started()
        if not isinstance(info, CtrlInfo):
            raise TypeError("set_ctrl_info requires a CtrlInfo")
        self.driver.drive_ctrl_info(info)

    # ------------------------------------------------------------------
    # Baseline / stepping
    # ------------------------------------------------------------------
    def _drain_monitor_backlog(self) -> int:
        """Drop already-delivered startup snapshots without yielding to the loop."""
        queue = getattr(self.monitor, "_queue", None)
        if queue is None or not hasattr(queue, "get_nowait"):
            return 0
        dropped = 0
        while not queue.empty():
            try:
                queue.get_nowait()
                task_done = getattr(queue, "task_done", None)
                if callable(task_done):
                    task_done()
            except Exception:
                break
            dropped += 1
        return dropped

    async def _advance_edge_raw(self) -> CycleSnapshot:
        # Use the clock's input port for user waits (the XClock object itself is
        # held by XCommClockBackend/coverage sampling triggers). Align the
        # monitor snapshot with this edge's tick; discard any older queued
        # startup snapshots so each step consumes exactly its own edge.
        event = await RisingEdge(self.dut.clock)
        event_tick = int(getattr(event, "tick", -1))
        for _ in range(64):
            transfer = await self.monitor.recv()
            snapshot = transfer.value
            if not isinstance(snapshot, CycleSnapshot):
                raise EnvironmentStateError("cycle monitor delivered a non-snapshot value")
            if event_tick < 0 or snapshot.tick >= event_tick:
                return snapshot
        raise EnvironmentStateError(
            "monitor snapshot stream did not reach awaited rising-edge tick"
        )

    async def baseline(self) -> CycleSnapshot:
        """Drive idle inputs and drain the uninitialized two-stage valid pipeline."""
        self._require_started()
        if any(self._queues.values()):
            raise IncompleteObligationError(
                "baseline requires no queued/offered queries"
            )
        if self.checker.has_inflight() or self.checker.outstanding() != 0:
            raise IncompleteObligationError(
                "baseline cannot clear existing obligations",
                details=self.checker.status(),
            )
        self.driver.drive_all_zero_inputs()
        self._s1_active = {lane: None for lane in range(LANE_COUNT)}
        snapshots: list[CycleSnapshot] = []
        # At least two idle rising edges drain s1Valid/s2Valid; use consecutive
        # drained checks to cover the uninitialized register value.
        for _ in range(4):
            snapshots.append(await self._advance_edge_raw())
        drained = [
            all(resp.valid == 0 for resp in snap.responses) for snap in snapshots[-2:]
        ]
        if not all(drained):
            stalled = [
                {
                    "lane": lane,
                    "valid": snap.responses[lane].valid,
                }
                for snap in snapshots[-2:]
                for lane in range(LANE_COUNT)
                if snap.responses[lane].valid == 1
            ]
            raise BaselineNotDrainedError(
                "S1/S2 valid pipeline did not drain after idle rising edges: "
                f"{stalled}"
            )
        self._drain_monitor_backlog()
        self._baseline_done = True
        return snapshots[-1]

    def _validate_submission(
        self, query: LoadQuery, expected: ExpectedResponse | None
    ) -> None:
        if not isinstance(query, LoadQuery):
            raise TypeError("submit requires a LoadQuery")
        if expected is None:
            if not query.s1_kill:
                raise ValueError(
                    "missing independent ExpectedResponse for non-killed query "
                    f"(lane={query.lane}); pass ExpectedResponse(source=...) "
                    "or a LoadRequest"
                )
        elif not isinstance(expected, ExpectedResponse):
            raise TypeError(
                "expected must be an ExpectedResponse or None for a killed query"
            )

    def _resolve_handle(self, handle: TransactionHandle | int) -> TransactionHandle:
        if isinstance(handle, TransactionHandle):
            known = self._handles.get(handle.uid)
            if known is not handle:
                raise EnvironmentStateError(
                    f"transaction handle uid={handle.uid} does not belong to this environment"
                )
            return handle
        if isinstance(handle, bool) or not isinstance(handle, int):
            raise TypeError("handle must be a TransactionHandle or transaction uid")
        try:
            return self._handles[handle]
        except KeyError as error:
            raise EnvironmentStateError(f"unknown transaction uid {handle}") from error

    def _lane_has_unsettled(self, lane: int) -> bool:
        if self._queues[lane] or self._s1_active[lane] is not None:
            return True
        for handle in self._handles.values():
            if handle.lane != lane:
                continue
            if handle.state in (TRANSACTION_OFFERED, TRANSACTION_ACCEPTED):
                return True
            if handle.state == TRANSACTION_CANCELLED and handle.response is None:
                return True
        return False

    def _drive_cycle(self) -> None:
        for lane in range(LANE_COUNT):
            handle = self._queues[lane].popleft() if self._queues[lane] else None
            if handle is not None:
                self.checker.plan_s0(lane, handle.expected, uid=handle.uid)
                handle.offered_cycle = self.checker.cycle_index + 1
            s1_handle = self._s1_active[lane]
            self.driver.drive_query_cycle(
                lane,
                None if handle is None else handle.query,
                None if s1_handle is None else s1_handle.query,
            )
            self._s1_active[lane] = handle

    def submit(
        self,
        query: LoadQuery,
        expected: ExpectedResponse | None = None,
    ) -> TransactionHandle:
        """Emit one query (with its independent expected) into the lane queue.

        Emission is not pipeline acceptance and not response delivery: the
        returned TransactionHandle starts in the offered state and is updated
        only when the checker observes S0 acceptance, S1 cancellation or the
        S2 response.
        """
        self._require_started()
        self._validate_submission(query, expected)
        uid = self._next_uid
        self._next_uid += 1
        handle = TransactionHandle(
            uid=uid,
            lane=query.lane,
            query=query,
            expected=expected,
            state=TRANSACTION_OFFERED,
        )
        self._handles[uid] = handle
        self._queues[query.lane].append(handle)
        return handle

    def enqueue(
        self,
        query: LoadQuery,
        expected: ExpectedResponse | None = None,
    ) -> TransactionHandle:
        """Alias of submit() kept for existing callers; returns the handle."""
        return self.submit(query, expected)

    async def step(self, cycles: int = 1) -> CycleSnapshot | list[CycleSnapshot]:
        """Advance the unified Execution by cycles rising edges and consume snapshots."""
        self._require_started()
        if not isinstance(cycles, int) or cycles <= 0:
            raise ValueError("cycles must be a positive integer")
        snapshots: list[CycleSnapshot] = []
        for _ in range(cycles):
            self._drive_cycle()
            snapshot = await self._advance_edge_raw()
            result = self.checker.observe(snapshot)
            self._apply_checker_events(snapshot, result)
            self._consume_result(snapshot, result)
            snapshots.append(snapshot)
        return snapshots[0] if cycles == 1 else snapshots

    async def accept(
        self,
        handle: TransactionHandle | int,
        *,
        timeout_cycles: int = 8,
    ) -> TransactionHandle:
        """Advance until S0 acceptance is observed (not response completion)."""
        self._require_started()
        target = self._resolve_handle(handle)
        if not isinstance(timeout_cycles, int) or timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be a positive integer")
        if target.state != TRANSACTION_OFFERED:
            return target
        for _ in range(timeout_cycles):
            await self.step()
            if target.state != TRANSACTION_OFFERED:
                return target
        raise TransactionTimeoutError(
            f"query uid={target.uid} lane={target.lane} was not accepted within "
            f"timeout_cycles={timeout_cycles} (state={target.state})"
        )

    async def receive(
        self,
        handle: TransactionHandle | int,
        *,
        timeout_cycles: int = 20,
    ) -> LaneResponse:
        """Advance until this UID's S2 response or kill due edge is delivered."""
        self._require_started()
        target = self._resolve_handle(handle)
        if not isinstance(timeout_cycles, int) or timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be a positive integer")

        def _delivered() -> bool:
            if target.state == TRANSACTION_COMPLETED:
                return True
            return target.state == TRANSACTION_CANCELLED and target.response is not None

        for _ in range(timeout_cycles):
            if _delivered():
                if target.response is None:
                    raise EnvironmentStateError(
                        f"settled uid={target.uid} has no recorded response"
                    )
                return target.response
            await self.step()
        if _delivered():
            if target.response is None:
                raise EnvironmentStateError(
                    f"settled uid={target.uid} has no recorded response"
                )
            return target.response
        raise TransactionTimeoutError(
            f"query uid={target.uid} lane={target.lane} did not deliver a response "
            f"within timeout_cycles={timeout_cycles} (state={target.state})"
        )

    async def offer(
        self, query: LoadQuery, expected: ExpectedResponse | None = None
    ) -> LaneResponse:
        """Emit one isolated query and wait for its response/cancellation edge."""
        self._require_started()
        if not isinstance(query, LoadQuery):
            raise TypeError("offer requires a LoadQuery")
        lane = query.lane
        if self._lane_has_unsettled(lane):
            raise EnvironmentStateError(
                f"lane {lane} has queued/in-flight queries; use submit()/receive() "
                "for overlapping traffic"
            )
        handle = self.submit(query, expected)
        return await self.receive(handle, timeout_cycles=3)

    async def _send_from_driver(
        self, query: LoadQuery, expected: ExpectedResponse | None
    ) -> TransactionHandle:
        """Driver.send path: submit and wait only for S0 acceptance."""
        self._require_started()
        handle = self.submit(query, expected)
        return await self.accept(handle, timeout_cycles=8)

    async def finish(
        self,
        *,
        timeout_cycles: int = 20,
        observe_cycles: int = 1,
    ) -> CheckerStatus:
        """Drain authorized obligations within a bound and verify no extras."""
        self._require_started()
        if not isinstance(timeout_cycles, int) or timeout_cycles <= 0:
            raise ValueError("timeout_cycles must be a positive integer")
        if not isinstance(observe_cycles, int) or observe_cycles < 0:
            raise ValueError("observe_cycles must be a non-negative integer")
        if any(self._queues.values()):
            raise IncompleteObligationError(
                "queued queries were never issued; finish does not emit new plans",
                details={
                    "queued": {
                        lane: len(queue) for lane, queue in self._queues.items() if queue
                    }
                },
            )
        used = 0
        while (
            self.checker.outstanding() != 0
            or self.checker.has_inflight()
            or any(item is not None for item in self._s1_active.values())
        ):
            if used >= timeout_cycles:
                raise IncompleteObligationError(
                    f"obligations did not settle within timeout_cycles={timeout_cycles}",
                    cycle=self.checker.cycle_index,
                    details=self.checker.status(),
                )
            await self.step()
            used += 1
        for _ in range(observe_cycles):
            await self.step()
        return self.checker.finalize()


__all__ = [
    "EnvironmentStateError",
    "BaselineNotDrainedError",
    "TransactionTimeoutError",
    "classify_pipe_outcome",
    "ForwardModuleEnvironment",
]
