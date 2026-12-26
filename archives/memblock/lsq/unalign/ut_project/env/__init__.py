"""UnalignQueue transaction environment, root agent API and fixture lifecycle.

Architecture (single time owner, single snapshot consumer):
* `conftest.py` owns the real native DUT fixture and registers this environment
  as the root `env` fixture; the environment exposes one Toffee `Execution`
  holding `XCommClockBackend(dut.GetXClock())`.
* `UnalignQueueDriver` is the unique driver of every controllable input pin
  (bound through `env/bundle.py` port mapping and ownership checks).
* One `SamplingMonitor` captures an immutable DriveStable snapshot of all
  channels each cycle; `UnalignQueueChecker` is its only consumer (comparison,
  independent ledger update, coverage sampling from the same path).
* Pulses (lane valid, redirect, reset) are held for exactly the requested
  rising edge(s) by the driver itself and released at the following falling
  phase, so a Python-side consumer lag can never duplicate an accepted request.
* Tests only use the transaction API below; there is no direct `dut.Step` or
  `RefreshComb` in conftest/tests and no direct pin access.
"""

from __future__ import annotations

import asyncio
import importlib.util
import sys
from contextlib import suppress
from dataclasses import replace
from pathlib import Path
from typing import Optional

from toffee import DriveStable, Execution, SamplingMonitor, XCommClockBackend, XPhase
from toffee._reactor_context import bind_reactor, reset_reactor

from .bundle import (
    LEAF_SPECS,
    PortClaimRegistry,
    bind_unalignqueue_bundle,
    bundle_leaf_map,
)
from .checker import UnalignQueueChecker
from .driver import DRIVEN_LEAF_PATHS, UnalignQueueDriver
from .transactions import (
    AttemptOutcome,
    CycleEvents,
    CycleSnapshot,
    DualAttemptOutcome,
    EnvTimeoutError,
    FinishSummary,
    IDLE_LANE,
    IllegalStimulusError,
    InputState,
    LaneSample,
    OfferOutcome,
    PADDR_MASK,
    RedirectOutcome,
    ResetOutcome,
    SqPtr,
    ZERO_SQ,
)


def _load_coverage_class():
    """Load the project's top-level coverage.py even if pytest plugins import
    the third-party `coverage` package under the same module name."""

    existing = sys.modules.get("coverage")
    if existing is not None and hasattr(existing, "UnalignQueueCoverage"):
        return existing.UnalignQueueCoverage
    path = Path(__file__).resolve().parent.parent / "coverage.py"
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location(
        "ut_project_coverage_model", path
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load coverage model from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "UnalignQueueCoverage"):
        raise RuntimeError(f"coverage model {path} lacks UnalignQueueCoverage")
    return module.UnalignQueueCoverage


def _idle_lane(lane: LaneSample) -> LaneSample:
    return LaneSample(valid=0, sq=lane.sq, paddr=lane.paddr, uid=None)


def _idle_pulses(state: InputState) -> InputState:
    """Return state with all one-cycle pulse fields deasserted."""

    return replace(
        state,
        reset=0,
        redirect_valid=0,
        redirect_sq=ZERO_SQ,
        lane0=_idle_lane(state.lane0),
        lane1=_idle_lane(state.lane1),
    )


def _require_positive_int(name: str, value) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(
            f"{name} must be an int, got {type(value).__name__}: {value!r}"
        )
    if value <= 0:
        raise ValueError(f"{name} must be positive, got {value!r}")
    return value


def _require_nonnegative_int(name: str, value) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(
            f"{name} must be an int, got {type(value).__name__}: {value!r}"
        )
    if value < 0:
        raise ValueError(f"{name} must be non-negative, got {value!r}")
    return value


def _require_lane(lane) -> int:
    if isinstance(lane, bool) or not isinstance(lane, int):
        raise TypeError(
            f"lane must be int 0/1, got {type(lane).__name__}: {lane!r}"
        )
    if lane not in (0, 1):
        raise ValueError(f"lane must be 0/1, got {lane!r}")
    return lane


def _require_uid(uid) -> int:
    if isinstance(uid, bool) or not isinstance(uid, int):
        raise TypeError(
            f"uid must be an int, got {type(uid).__name__}: {uid!r}"
        )
    if uid < 0:
        raise ValueError(f"uid must be non-negative, got {uid!r}")
    return uid


def _require_sq(name: str, sq) -> SqPtr:
    if not isinstance(sq, SqPtr):
        raise TypeError(f"{name} must be SqPtr, got {type(sq).__name__}")
    return sq


def _require_paddr(name: str, paddr) -> int:
    if isinstance(paddr, bool) or not isinstance(paddr, int):
        raise TypeError(
            f"{name} must be an int, got {type(paddr).__name__}: {paddr!r}"
        )
    if not 0 <= paddr <= PADDR_MASK:
        raise ValueError(f"{name} must fit 48 bits, got {paddr!r}")
    return paddr


class UnalignQueueEnv:
    """Owner of the Execution, driver, monitor, checker and agent API."""

    def __init__(self, dut, seed, *, coverage_enabled: bool = True) -> None:
        self.dut = dut
        self.seed = int(seed)
        self.coverage_enabled = bool(coverage_enabled)
        self.bundle = bind_unalignqueue_bundle(dut)
        self._leaves = bundle_leaf_map(self.bundle)
        self._verify_ownership()

        coverage_class = _load_coverage_class() if self.coverage_enabled else None
        if self.coverage_enabled and coverage_class is None:
            raise RuntimeError("coverage model coverage.py was not found")
        self.coverage = coverage_class() if coverage_class is not None else None

        self._backend = XCommClockBackend(dut.GetXClock())
        self._driver = UnalignQueueDriver(self._leaves, self._backend)
        self._monitor = SamplingMonitor(
            DriveStable(self._leaves["clock"]),
            capture=self._capture,
            delivery="lossless",
            capacity=256,
        )
        self._checker = UnalignQueueChecker(coverage=self.coverage)
        self._execution = Execution(
            self._backend,
            drivers=[self._driver],
            monitors=[self._monitor],
        )

        self._capture_seq = 0
        self._committed_prefix_override: Optional[int] = None
        self._started = False
        self._finished = False
        self._manager_task: Optional[asyncio.Task] = None
        self._checker_task: Optional[asyncio.Task] = None
        self._close_event: Optional[asyncio.Event] = None
        self._entered: Optional[asyncio.Event] = None
        self._exited: Optional[asyncio.Event] = None
        self._manager_error: Optional[BaseException] = None

    # ------------------------------------------------------------------
    # Port ownership / mapping contract (reuses env/bundle.py)
    # ------------------------------------------------------------------
    def _verify_ownership(self) -> None:
        registry = PortClaimRegistry(self.bundle)
        # The real clock pin is owned by the harness XClock, never by a driver.
        registry.claim("harness", ["clock"])
        controllable = [
            path
            for path, spec in LEAF_SPECS.items()
            if spec.direction == "in" and path != "clock"
        ]
        registry.claim("env_driver", controllable)
        registry.require_all_inputs_claimed()
        expected_driver_paths = set(controllable)
        if set(DRIVEN_LEAF_PATHS) != expected_driver_paths:
            raise AssertionError(
                "driver leaf paths disagree with bundle input ownership: "
                f"{sorted(expected_driver_paths ^ set(DRIVEN_LEAF_PATHS))}"
            )

    # ------------------------------------------------------------------
    # Snapshot capture (runs synchronously inside the native DriveStable hit)
    # ------------------------------------------------------------------
    def _capture(self, event) -> CycleSnapshot:
        leaves = self._leaves
        ints = {path: int(leaves[path].value) for path in leaves if path != "clock"}

        def sq(prefix: str) -> SqPtr:
            return SqPtr(
                ints[f"{prefix}.first_flag"],
                ints[f"{prefix}.second_flag"],
                ints[f"{prefix}.value"],
            )

        self._capture_seq += 1
        state = self._driver.state
        lane0_uid = state.lane0.uid if state.lane0.valid else None
        lane1_uid = state.lane1.uid if state.lane1.valid else None
        lane0 = LaneSample(
            valid=ints["fromStaS1[0].valid"],
            sq=SqPtr(
                ints["fromStaS1[0].bits.sqIdx.first_flag"],
                ints["fromStaS1[0].bits.sqIdx.second_flag"],
                ints["fromStaS1[0].bits.sqIdx.value"],
            ),
            paddr=ints["fromStaS1[0].bits.paddr"],
            uid=lane0_uid,
        )
        lane1 = LaneSample(
            valid=ints["fromStaS1[1].valid"],
            sq=SqPtr(
                ints["fromStaS1[1].bits.sqIdx.first_flag"],
                ints["fromStaS1[1].bits.sqIdx.second_flag"],
                ints["fromStaS1[1].bits.sqIdx.value"],
            ),
            paddr=ints["fromStaS1[1].bits.paddr"],
            uid=lane1_uid,
        )
        return CycleSnapshot(
            tick=int(getattr(event, "tick", 0)),
            reset=ints["reset"],
            redirect_valid=ints["redirect.valid"],
            redirect_sq=sq("redirect.bits"),
            lane0=lane0,
            lane1=lane1,
            addr_ready_ptr=sq("fromSQ.addrReadyPtr"),
            deq_ready=ints["toDeqModule.ready"],
            fromStaS1_0_ready=ints["fromStaS1[0].ready"],
            fromStaS1_1_ready=ints["fromStaS1[1].ready"],
            toDeqModule_valid=ints["toDeqModule.valid"],
            toDeqModule_paddr=ints["toDeqModule.bits.paddr"],
            toDeqModule_sq=sq("toDeqModule.bits.sqIdx"),
            forwardValid_0=ints["forwardValid[0]"],
            forwardValid_1=ints["forwardValid[1]"],
            forwardEntries_0_paddr=ints["forwardEntries[0].paddr"],
            forwardEntries_0_sq=sq("forwardEntries[0].sqIdx"),
            forwardEntries_1_paddr=ints["forwardEntries[1].paddr"],
            forwardEntries_1_sq=sq("forwardEntries[1].sqIdx"),
            seq=self._capture_seq,
            committed_prefix=self._committed_prefix_override,
        )

    # ------------------------------------------------------------------
    # Lifecycle: Execution + backend owned by a manager task so that the
    # Toffee reactor context token is entered and released in one context.
    # ------------------------------------------------------------------
    async def _start(self) -> None:
        self._close_event = asyncio.Event()
        self._entered = asyncio.Event()
        self._exited = asyncio.Event()
        self._manager_error = None

        async def manager() -> None:
            try:
                async with self._execution:
                    self._entered.set()
                    await self._close_event.wait()
            except BaseException as exc:
                self._manager_error = exc
                self._entered.set()
            finally:
                self._exited.set()

        self._manager_task = asyncio.create_task(
            manager(), name="unalignqueue-execution-manager"
        )
        await self._entered.wait()
        if self._manager_error is not None:
            await self._exited.wait()
            raise self._manager_error
        self._started = True
        self._checker_task = asyncio.create_task(
            self._checker.run(self._monitor), name="unalignqueue-checker"
        )
        try:
            await self.reset()
        except BaseException as exc:
            await self._shutdown(exc)
            raise

    async def _shutdown(self, primary: Optional[BaseException] = None) -> None:
        if not self._started and self._manager_task is None:
            return
        checker_error = None
        if self._checker is not None:
            checker_error = self._checker.has_unconsumed_failure()

        if self._checker_task is not None:
            task = self._checker_task
            self._checker_task = None
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except BaseException as exc:
                if checker_error is None:
                    checker_error = exc

        close_error: Optional[BaseException] = None
        if self._manager_task is not None:
            self._started = False
            if self._close_event is not None:
                self._close_event.set()
            try:
                await self._manager_task
            except BaseException as exc:
                close_error = exc
            self._manager_task = None
            if self._manager_error is not None and close_error is None:
                close_error = self._manager_error
        try:
            self._backend.close()
        except BaseException as exc:
            if close_error is None:
                close_error = exc

        if primary is not None:
            if close_error is not None and close_error is not primary:
                raise close_error from primary
            if checker_error is not None and checker_error is not primary:
                with suppress(Exception):
                    primary.add_note(f"additional checker failure: {checker_error}")
            return
        if close_error is not None:
            if checker_error is not None and checker_error is not close_error:
                raise close_error from checker_error
            raise close_error
        if checker_error is not None:
            raise checker_error

    async def __aenter__(self) -> "UnalignQueueEnv":
        try:
            await self._start()
        except BaseException:
            raise
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self._shutdown(exc)

    # Each public API call binds the same reactor context locally in the caller
    # task and resets it in finally; the Execution manager task keeps its own
    # enter/exit context consistent.
    async def _bound(self, impl, *args, **kwargs):
        if not self._started or self._execution.reactor is None:
            raise RuntimeError("environment is not started")
        token = bind_reactor(self._execution.reactor)
        try:
            return await impl(*args, **kwargs)
        finally:
            reset_reactor(token)

    def _require_open(self) -> None:
        if self._finished:
            raise RuntimeError("environment already finished; no more driving allowed")
        self._checker.raise_if_failed()

    def _events_in_seq_window(
        self, first_seq: int, last_seq: int
    ) -> tuple[CycleEvents, ...]:
        return tuple(
            event
            for event in self._checker.cycle_events
            if first_seq <= event.snapshot_seq <= last_seq
        )

    # ------------------------------------------------------------------
    # Cycle primitives
    # ------------------------------------------------------------------
    async def _pulse(
        self,
        pulse_state: InputState,
        *,
        cycles: int = 1,
        handshake_lane: Optional[int] = None,
        timeout_cycles: Optional[int] = None,
        description: str = "pulse",
    ) -> tuple[int, int]:
        """Apply a pulse at falling, hold it for exact rising edge(s), restore.

        Returns `(base_seq, elapsed_cycles)` where the pulse snapshots have
        sequence numbers `base_seq + 1 .. base_seq + elapsed_cycles`.
        """

        await self._driver.apply_at_falling(pulse_state)
        base_seq = self._capture_seq
        elapsed = 0
        try:
            if handshake_lane is not None:
                while True:
                    self._backend.refresh_comb()
                    ready = self._driver.read_ready(handshake_lane)
                    await self._driver.advance_one_cycle()
                    elapsed += 1
                    if ready:
                        break
                    if timeout_cycles is not None and elapsed >= timeout_cycles:
                        raise EnvTimeoutError(
                            f"timeout after {timeout_cycles} cycles waiting for "
                            f"{description}; obligations={self.obligations()}"
                        )
                    self._checker.raise_if_failed()
            else:
                for _ in range(cycles):
                    await self._driver.advance_one_cycle()
                    elapsed += 1
        finally:
            try:
                if self._backend.phase is XPhase.FALLING_STABLE:
                    self._driver.write_state_now(_idle_pulses(self._driver.state))
            except BaseException:
                if sys.exc_info()[0] is None:
                    raise
        if elapsed <= 0:
            raise AssertionError("pulse elapsed no cycle")
        await self._checker.wait_until(
            lambda: self._checker.last_snapshot_seq >= base_seq + elapsed,
            elapsed + 8,
            f"{description} snapshot settlement",
        )
        return base_seq, elapsed

    # ------------------------------------------------------------------
    # Agent transaction API
    # ------------------------------------------------------------------
    async def reset(self) -> ResetOutcome:
        return await self._bound(self._reset_impl)

    async def _reset_impl(self) -> ResetOutcome:
        self._checker.raise_if_failed()
        state = _idle_pulses(self._driver.state)
        pulse = replace(state, reset=1)
        before_count = self._checker.reset_count
        base_seq, elapsed = await self._pulse(
            pulse, cycles=1, description="reset event"
        )
        await self._checker.wait_until(
            lambda: self._checker.reset_count > before_count,
            8,
            "reset ledger abort event",
        )
        record = self._checker.reset_records[-1]
        return ResetOutcome(
            cycle=record.cycle,
            aborted_uids=record.aborted_uids,
            occupancy_before=record.occupancy_before,
        )

    async def set_deq_ready(self, ready: bool) -> None:
        await self._bound(self._set_deq_ready_impl, ready)

    async def _set_deq_ready_impl(self, ready: bool) -> None:
        self._require_open()
        if isinstance(ready, bool):
            value = int(ready)
        elif isinstance(ready, int):
            if ready not in (0, 1):
                raise ValueError(f"deq_ready must be 0/1, got {ready!r}")
            value = ready
        else:
            raise TypeError(
                "deq_ready must be bool or 0/1 int, "
                f"got {type(ready).__name__}"
            )
        state = replace(self._driver.state, deq_ready=value)
        await self._driver.apply_at_falling(state)

    async def set_addr_ready_ptr(self, sq: SqPtr) -> None:
        await self._bound(self._set_addr_ready_ptr_impl, sq)

    async def _set_addr_ready_ptr_impl(self, sq: SqPtr) -> None:
        self._require_open()
        if not isinstance(sq, SqPtr):
            raise TypeError(f"addrReadyPtr must be SqPtr, got {type(sq).__name__}")
        state = replace(self._driver.state, addr_ready_ptr=sq)
        await self._driver.apply_at_falling(state)

    async def set_disabled_lane(
        self,
        lane: int,
        *,
        sq: Optional[SqPtr] = None,
        paddr: Optional[int] = None,
    ) -> None:
        await self._bound(self._set_disabled_lane_impl, lane, sq, paddr)

    async def _set_disabled_lane_impl(
        self, lane: int, sq: Optional[SqPtr], paddr: Optional[int]
    ) -> None:
        self._require_open()
        lane = _require_lane(lane)
        if sq is not None:
            sq = _require_sq("sq", sq)
        if paddr is not None:
            paddr = _require_paddr("paddr", paddr)
        current = self._driver.state.lane0 if lane == 0 else self._driver.state.lane1
        if current.valid:
            raise IllegalStimulusError("cannot mutate payload of an enabled lane")
        new_lane = LaneSample(
            valid=0,
            sq=current.sq if sq is None else sq,
            paddr=current.paddr if paddr is None else paddr,
            uid=None,
        )
        state = self._driver.state.with_lane(lane, new_lane)
        await self._driver.apply_at_falling(state)

    async def offer(
        self,
        *,
        uid: int,
        lane: int,
        sq: SqPtr,
        paddr: int,
        timeout_cycles: int = 32,
    ) -> OfferOutcome:
        return await self._bound(
            self._offer_impl, uid, lane, sq, paddr, timeout_cycles
        )

    def _require_new_sq(self, sq: SqPtr, *, state: InputState) -> None:
        """Reject re-allocating an SQ that is still active when it would fire."""

        model = self._checker.model
        would_accept = (
            len(model.queue) < 2
            and not state.redirect_valid
            and sq == state.addr_ready_ptr
        )
        if would_accept and any(entry.sq == sq for entry in model.queue):
            raise IllegalStimulusError(
                f"SQ {sq} duplicates an already active request "
                "(outside legal producer domain)"
            )

    async def _offer_impl(
        self, uid: int, lane: int, sq: SqPtr, paddr: int, timeout_cycles: int
    ) -> OfferOutcome:
        self._require_open()
        lane = _require_lane(lane)
        uid = _require_uid(uid)
        sq = _require_sq("sq", sq)
        paddr = _require_paddr("paddr", paddr)
        _require_positive_int("timeout_cycles", timeout_cycles)
        if self._checker.accepted_cycle_for(uid) is not None:
            raise IllegalStimulusError(f"UID {uid} already accepted")
        state = self._driver.state
        other = state.lane1 if lane == 0 else state.lane0
        if other.valid:
            raise IllegalStimulusError(
                "offer() needs the other fromStaS1 lane idle; use dual_attempt()"
            )
        self._require_new_sq(sq, state=state)
        pulse = state.with_lane(lane, LaneSample(1, sq, paddr, uid))
        base_seq, elapsed = await self._pulse(
            pulse,
            handshake_lane=lane,
            timeout_cycles=timeout_cycles,
            description=f"offer UID {uid} lane {lane}",
        )
        events = self._events_in_seq_window(base_seq + 1, base_seq + elapsed)
        accepted_cycle = self._checker.accepted_cycle_for(uid)
        if accepted_cycle is None:
            raise AssertionError(
                f"offer UID {uid} handshake not recorded by checker; "
                f"events={events}"
            )
        return OfferOutcome(
            uid=uid,
            lane=lane,
            accepted=True,
            accepted_cycle=accepted_cycle,
            sq=sq,
            paddr=int(paddr),
        )

    async def attempt(
        self,
        *,
        uid: int,
        lane: int,
        sq: SqPtr,
        paddr: int,
        cycles: int = 1,
    ) -> AttemptOutcome:
        return await self._bound(
            self._attempt_impl, uid, lane, sq, paddr, cycles
        )

    async def _attempt_impl(
        self, uid: int, lane: int, sq: SqPtr, paddr: int, cycles: int
    ) -> AttemptOutcome:
        self._require_open()
        lane = _require_lane(lane)
        uid = _require_uid(uid)
        sq = _require_sq("sq", sq)
        paddr = _require_paddr("paddr", paddr)
        _require_positive_int("cycles", cycles)
        if self._checker.accepted_cycle_for(uid) is not None:
            raise IllegalStimulusError(f"UID {uid} already accepted")
        state = self._driver.state
        other = state.lane1 if lane == 0 else state.lane0
        if other.valid:
            raise IllegalStimulusError("attempt() needs the other lane idle")
        self._require_new_sq(sq, state=state)
        pulse = state.with_lane(lane, LaneSample(1, sq, paddr, uid))
        base_seq, elapsed = await self._pulse(
            pulse, cycles=cycles, description=f"attempt UID {uid} lane {lane}"
        )
        accepted_cycle = self._checker.accepted_cycle_for(uid)
        return AttemptOutcome(
            uid=uid,
            lane=lane,
            accepted=accepted_cycle is not None,
            accepted_cycle=accepted_cycle,
            cycles=elapsed,
        )

    async def dual_attempt(
        self,
        *,
        uid0: int,
        sq0: SqPtr,
        paddr0: int,
        uid1: int,
        sq1: SqPtr,
        paddr1: int,
        cycles: int = 1,
    ) -> DualAttemptOutcome:
        return await self._bound(
            self._dual_attempt_impl, uid0, sq0, paddr0, uid1, sq1, paddr1, cycles
        )

    async def _dual_attempt_impl(
        self,
        uid0: int,
        sq0: SqPtr,
        paddr0: int,
        uid1: int,
        sq1: SqPtr,
        paddr1: int,
        cycles: int,
    ) -> DualAttemptOutcome:
        self._require_open()
        uid0 = _require_uid(uid0)
        uid1 = _require_uid(uid1)
        sq0 = _require_sq("sq0", sq0)
        sq1 = _require_sq("sq1", sq1)
        paddr0 = _require_paddr("paddr0", paddr0)
        paddr1 = _require_paddr("paddr1", paddr1)
        _require_positive_int("cycles", cycles)
        if uid0 == uid1:
            raise IllegalStimulusError("dual lane attempts need distinct UIDs")
        if sq0 == sq1:
            raise IllegalStimulusError(
                "two valid fromStaS1 lanes with identical SQ are outside the "
                "legal one-hot input domain (static rejection)"
            )
        if self._checker.accepted_cycle_for(uid0) is not None:
            raise IllegalStimulusError(f"UID {uid0} already accepted")
        if self._checker.accepted_cycle_for(uid1) is not None:
            raise IllegalStimulusError(f"UID {uid1} already accepted")
        state = self._driver.state
        if state.lane0.valid or state.lane1.valid:
            raise IllegalStimulusError("dual_attempt() requires both lanes idle")
        self._require_new_sq(sq0, state=state)
        self._require_new_sq(sq1, state=state)
        pulse = replace(
            state,
            lane0=LaneSample(1, sq0, paddr0, uid0),
            lane1=LaneSample(1, sq1, paddr1, uid1),
        )
        base_seq, elapsed = await self._pulse(
            pulse, cycles=cycles, description="dual lane attempt"
        )
        acc0 = self._checker.accepted_cycle_for(uid0)
        acc1 = self._checker.accepted_cycle_for(uid1)
        return DualAttemptOutcome(
            lane0=AttemptOutcome(uid0, 0, acc0 is not None, acc0, elapsed),
            lane1=AttemptOutcome(uid1, 1, acc1 is not None, acc1, elapsed),
        )

    async def redirect(
        self,
        cutoff: SqPtr,
        *,
        cycles: int = 1,
        lane0: Optional[LaneSample] = None,
        lane1: Optional[LaneSample] = None,
        head_committed: bool = True,
    ) -> RedirectOutcome:
        return await self._bound(
            self._redirect_impl, cutoff, cycles, lane0, lane1, head_committed
        )

    async def _redirect_impl(
        self,
        cutoff: SqPtr,
        cycles: int,
        lane0: Optional[LaneSample],
        lane1: Optional[LaneSample],
        head_committed: bool,
    ) -> RedirectOutcome:
        self._require_open()
        cutoff = _require_sq("cutoff", cutoff)
        _require_positive_int("cycles", cycles)
        if not isinstance(head_committed, bool):
            raise TypeError("head_committed must be a bool")
        for name, sample in (("lane0", lane0), ("lane1", lane1)):
            if sample is None:
                continue
            if not isinstance(sample, LaneSample):
                raise TypeError(
                    f"{name} must be LaneSample or None, "
                    f"got {type(sample).__name__}"
                )
            if sample.valid != 1:
                raise ValueError(
                    f"{name} must be an enabled LaneSample with valid=1"
                )
        if lane0 is not None and lane1 is not None:
            if lane0.uid == lane1.uid:
                raise IllegalStimulusError(
                    "redirect concurrent lane requests need distinct UIDs"
                )
            if lane0.sq == lane1.sq:
                raise IllegalStimulusError(
                    "two valid fromStaS1 lanes with identical SQ are outside "
                    "the legal one-hot input domain"
                )
        for sample in (lane0, lane1):
            if (
                sample is not None
                and self._checker.accepted_cycle_for(sample.uid) is not None
            ):
                raise IllegalStimulusError(f"UID {sample.uid} already accepted")
        model = self._checker.model
        if (
            head_committed
            and model.queue
            and model.queue[0].sq.is_not_before(cutoff)
        ):
            raise IllegalStimulusError(
                "redirect cutoff would cancel the committed head "
                "(DeqModule committed-prefix legal domain)"
            )
        state = _idle_pulses(self._driver.state)
        if state.lane0.valid or state.lane1.valid:
            raise IllegalStimulusError("redirect() requires both lanes idle")
        if lane0 is not None:
            state = state.with_lane(0, lane0)
        if lane1 is not None:
            state = state.with_lane(1, lane1)
        pulse = replace(state, redirect_valid=1, redirect_sq=cutoff)
        previous_override = self._committed_prefix_override
        self._committed_prefix_override = None if head_committed else 0
        try:
            base_seq, elapsed = await self._pulse(
                pulse, cycles=cycles, description=f"redirect cutoff {cutoff}"
            )
        finally:
            self._committed_prefix_override = previous_override
        events = self._events_in_seq_window(base_seq + 1, base_seq + elapsed)
        redirects = [event.redirect for event in events if event.redirect is not None]
        if not redirects:
            raise AssertionError(
                f"redirect pulse produced no ledger event; events={events}"
            )
        cancelled = [
            item.uid for event in events for item in event.cancelled
        ]
        consumed = [item.uid for event in events for item in event.consumed]
        return RedirectOutcome(
            cycle=redirects[0].cycle,
            cutoff=cutoff,
            cancel_uids=tuple(cancelled),
            consumed_uids=tuple(consumed),
            cancel_count=len(cancelled),
        )

    async def wait_consume(self, timeout_cycles: int = 32):
        return await self._bound(self._wait_consume_impl, timeout_cycles)

    async def _wait_consume_impl(self, timeout_cycles: int):
        _require_positive_int("timeout_cycles", timeout_cycles)
        self._checker.raise_if_failed()
        return await self._checker.wait_consume(timeout_cycles)

    async def step(self, cycles: int = 1) -> None:
        await self._bound(self._step_impl, cycles)

    async def _step_impl(self, cycles: int) -> None:
        self._require_open()
        cycles = _require_positive_int("cycles", cycles)
        start_seq = self._capture_seq
        await self._checker.wait_until(
            lambda: self._checker.last_snapshot_seq >= start_seq + cycles,
            cycles + 8,
            f"{cycles} observed cycle(s)",
        )

    async def finish(
        self, *, timeout_cycles: int = 64, observe_cycles: int = 2
    ) -> FinishSummary:
        return await self._bound(
            self._finish_impl, timeout_cycles, observe_cycles
        )

    async def _finish_impl(
        self, timeout_cycles: int, observe_cycles: int
    ) -> FinishSummary:
        self._require_open()
        timeout_cycles = _require_positive_int("timeout_cycles", timeout_cycles)
        observe_cycles = _require_nonnegative_int(
            "observe_cycles", observe_cycles
        )
        # Release only pulse inputs; never reset, flush or fabricate a ready
        # response to clear outstanding obligations.
        state = _idle_pulses(self._driver.state)
        await self._driver.apply_at_falling(state)
        try:
            await self._checker.wait_until(
                lambda: self._checker.model.all_settled(),
                timeout_cycles,
                "all accepted UIDs settled and cancelled slots witnessed",
            )
        except EnvTimeoutError as exc:
            summary = self.obligations()
            raise AssertionError(
                f"finish did not settle within {timeout_cycles} cycles: "
                f"active={summary['active_uids']} slots={summary['active_slots']} "
                f"pending_cancel={summary['pending_cancel_uids']}"
            ) from exc
        observed = 0
        if observe_cycles:
            start_seq = self._capture_seq
            await self._checker.wait_until(
                lambda: self._checker.last_snapshot_seq
                >= start_seq + observe_cycles,
                observe_cycles + 8,
                f"{observe_cycles} post-settle observation cycle(s)",
            )
            observed = observe_cycles
        self._checker.raise_if_failed()
        self._finished = True
        model = self._checker.model
        return FinishSummary(
            cycles=timeout_cycles,
            observe_cycles=observed,
            accepted=model.accepted_count,
            consumed=model.consumed_count,
            cancelled=model.cancelled_count,
            reset_aborted=model.reset_aborted_count,
            pending_cancel_uids=model.pending_witness_uids(),
            active_uids=model.active_uids,
            total_cycles=self._checker.cycle_index,
        )

    # ------------------------------------------------------------------
    # Read-only ledger views for scenarios and assertions
    # ------------------------------------------------------------------
    @property
    def cycle(self) -> int:
        return self._checker.cycle_index

    @property
    def model(self):
        return self._checker.model

    def obligations(self) -> dict:
        return self._checker.model.obligations()

    def offer_records(self):
        return self._checker.offer_records()


__all__ = [
    "UnalignQueueEnv",
    "IllegalStimulusError",
    "EnvTimeoutError",
]
