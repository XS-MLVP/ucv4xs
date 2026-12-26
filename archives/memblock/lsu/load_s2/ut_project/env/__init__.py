"""LoadUnitS2 transaction environment bound to the registered native DUT.

One Toffee Execution owns the XComm clock backend, a single-cycle input Driver
and a passive rising-edge SamplingMonitor.  The Driver exclusively claims all
203 non-clock/reset input leaves through the verified Bundle; the Monitor
samples all 331 real ports once per edge and feeds both the independent model
checker and the existing functional coverage snapshot interface from the same
immutable CycleSample.  No test drives or polls raw pins through this API.

Sampled cycle convention (also used by model.py):
* the current request's inputs and combinational outputs (comb, rar/raw
  queries, prefetchTrain) are visible in sample t;
* registered pipeOut fields in sample t answer request t-1 (one cycle S2
  latency), so offer() only records acceptance and receive() returns the
  queued response for the oldest accepted transaction in order;
* perf outputs in sample t answer request t-2 (two register stages).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Mapping

from toffee import Bundle, Execution, SyncSingleCycleDriver, XCommClockBackend

from checker import LoadUnitS2Checker
from env.bundle import bind_loadunits2
from env.monitor import CycleSample, create_cycle_monitor
from model import ExpectedOutputs, LoadUnitS2Model
from transactions import (
    TRANSACTION_INPUT_CHANNELS,
    LoadUnitS2Request,
    LoadUnitS2Response,
)


@dataclass(frozen=True, slots=True)
class CycleOutcome:
    """One checked rising-edge outcome."""

    cycle_index: int
    sample: CycleSample
    expected: ExpectedOutputs
    response: LoadUnitS2Response | None
    accepted: bool
    uid: int | None


@dataclass(frozen=True, slots=True)
class _PendingTransaction:
    uid: int
    identity: Mapping[str, int]


class LoadUnitS2Env:
    """Own the real DUT, Bundle binding, Driver, Monitor, model and checker."""

    def __init__(self, dut: Any):
        self.dut = dut
        self.bundles = bind_loadunits2(dut)
        self.model = LoadUnitS2Model()
        self.checker = LoadUnitS2Checker()
        self.clock = dut.clock
        self.backend: XCommClockBackend | None = None
        self.execution: Execution | None = None
        self.driver: SyncSingleCycleDriver | None = None
        self.monitor: Any = None
        self._active = False
        self._expected_reset = int(getattr(dut.reset, "value", 0))
        self._cycle_index = 0
        self._next_uid = 0
        self._responses: deque[LoadUnitS2Response] = deque()
        self._pending_transaction: _PendingTransaction | None = None
        self._last_outcome: CycleOutcome | None = None
        self._ledger = {
            "offered": 0,
            "accepted": 0,
            "completed": 0,
            "cancelled": 0,
            "outstanding": 0,
        }

    @property
    def active(self) -> bool:
        return self._active

    @property
    def ledger(self) -> Mapping[str, int]:
        return dict(self._ledger)

    @property
    def pending_response_count(self) -> int:
        return len(self._responses)

    @property
    def last_outcome(self) -> CycleOutcome | None:
        return self._last_outcome

    async def __aenter__(self) -> "LoadUnitS2Env":
        if self._active:
            raise RuntimeError("LoadUnitS2Env session is already active")
        input_bundle = Bundle(
            {
                channel: self.bundles.channel(channel)
                for channel in TRANSACTION_INPUT_CHANNELS
            },
            path="LoadUnitS2.tx_inputs",
        )
        idle_values = LoadUnitS2Request.idle().to_bundle_values()
        driver = SyncSingleCycleDriver(
            self.dut.clock,
            input_bundle,
            idle=idle_values,
            name="loadunits2_input",
            encoder=lambda request: request.to_bundle_values(),
        )
        monitor = create_cycle_monitor(self.dut.clock, self.bundles)
        backend = XCommClockBackend(self.dut.GetXClock())
        execution = Execution(backend, drivers=[driver], monitors=[monitor])
        try:
            await execution.__aenter__()
        except BaseException:
            self.driver = None
            self.monitor = None
            self.backend = None
            self.execution = None
            raise
        # Each test owns a fresh native DUT instance, so cross-snapshot
        # coverage history from a previous session is not valid here.
        from coverage import get_coverage
        get_coverage().reset_history()
        self.driver = driver
        self.monitor = monitor
        self.backend = backend
        self.execution = execution
        self._active = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        execution = self.execution
        self._active = False
        try:
            if execution is not None:
                await execution.__aexit__(exc_type, exc, traceback)
        finally:
            self.execution = None
            self.driver = None
            self.monitor = None
            self.backend = None

    def _require_active(self) -> None:
        if not self._active or self.execution is None or self.driver is None or self.monitor is None:
            raise RuntimeError("LoadUnitS2Env must be used inside its async context")

    async def _drive(self, request: LoadUnitS2Request) -> CycleOutcome:
        self._require_active()
        if not isinstance(request, LoadUnitS2Request):
            raise TypeError("env.drive requires a LoadUnitS2Request")
        cycle_index = self._cycle_index
        emitted = bool(request.pipe_in["valid"])
        uid: int | None = None
        new_pending: _PendingTransaction | None = None
        if emitted:
            uid = self._next_uid
            self._next_uid += 1
            self._ledger["offered"] += 1
            new_pending = _PendingTransaction(uid, request.pipe_identity())

        await self.driver.send(request)
        transfer = await self.monitor.recv()
        sample = transfer.value
        if sample.index != cycle_index:
            raise RuntimeError(
                f"unexpected monitor sample index {sample.index}, expected {cycle_index}; "
                "an extra clock edge occurred outside the environment driver"
            )
        self.checker.check_input_delivery(
            request, sample, expected_reset=self._expected_reset
        )
        # Acceptance is a DUT-side fact, not merely a queued driver intent:
        # without a ready port a confirmed pipe_in.valid=1 sample is accepted
        # on this edge; record it only after input delivery has been checked.
        accepted = emitted
        if accepted:
            self._ledger["accepted"] += 1
            self._ledger["outstanding"] += 1

        expected = self.model.next(request, reset=self._expected_reset)
        actual_outputs = sample.output_channels()
        self.checker.check_cycle(expected, actual_outputs, cycle_index=cycle_index)

        response: LoadUnitS2Response | None = None
        if self._pending_transaction is not None:
            pending = self._pending_transaction
            actual_valid = int(actual_outputs["pipe_out"]["valid"])
            completed = bool(actual_valid == 1)
            cancelled = bool(actual_valid == 0)
            response = LoadUnitS2Response(
                uid=pending.uid,
                cycle_index=cycle_index,
                channels=actual_outputs,
                expected_valid=int(expected.channels["pipe_out"]["valid"]),
                accepted=True,
                completed=completed,
                cancelled=cancelled,
                input_identity=pending.identity,
            )
            self._ledger["outstanding"] -= 1
            if completed:
                self._ledger["completed"] += 1
            if cancelled:
                self._ledger["cancelled"] += 1
            self._responses.append(response)

        self._pending_transaction = new_pending if accepted else None
        self._cycle_index += 1
        outcome = CycleOutcome(
            cycle_index=cycle_index,
            sample=sample,
            expected=expected,
            response=response,
            accepted=accepted,
            uid=uid if accepted else None,
        )
        self._last_outcome = outcome
        return outcome

    async def drive(self, request: LoadUnitS2Request) -> CycleOutcome:
        """Drive one complete cycle and check its inputs and outputs.

        Emission (offered ledger) happens when a pipe_in.valid=1 request is
        submitted; acceptance (accepted/outstanding ledger and uid) is recorded
        only after the sampled DUT inputs confirm the request was delivered.
        Because the DUT has no ready port, a confirmed valid=1 sample is
        accepted on this edge and its response is delivered by the next sampled
        cycle.  A valid=0 request checks empty-cycle valid/payload/perf hold and
        can flush the outstanding response of the previous cycle.
        """
        return await self._drive(request)

    async def offer(self, request: LoadUnitS2Request) -> CycleOutcome:
        """Offer one valid transaction; acceptance is confirmed after delivery.

        The response is not available on this call (accepted != responded); it
        is queued only when the next sampled cycle settles the pending uid.
        """
        if not isinstance(request, LoadUnitS2Request):
            raise TypeError("env.offer requires a LoadUnitS2Request")
        if int(request.pipe_in["valid"]) != 1:
            raise ValueError("env.offer requires pipe_in.valid=1; use env.idle() for empty cycles")
        return await self._drive(request)

    async def idle(self, cycles: int = 1) -> tuple[CycleOutcome, ...]:
        """Drive explicit inactive cycles; no new transaction is created."""
        if cycles < 0:
            raise ValueError("idle cycles must be nonnegative")
        outcomes = []
        idle_request = LoadUnitS2Request.idle()
        for _ in range(cycles):
            outcomes.append(await self._drive(idle_request))
        return tuple(outcomes)

    async def reset(
        self,
        cycles: int = 1,
        *,
        release_request: LoadUnitS2Request | None = None,
    ) -> None:
        """Assert environment-owned reset asynchronously, clock idle, then release.

        The release cycle drives an explicit idle request by default; callers
        that need to observe the first transaction after reset can pass a
        validated request as release_request.
        """
        self._require_active()
        if cycles < 1:
            raise ValueError("reset requires at least one clock cycle")
        if release_request is not None and not isinstance(release_request, LoadUnitS2Request):
            raise TypeError("release_request must be a LoadUnitS2Request or None")
        idle_request = LoadUnitS2Request.idle()
        try:
            self.dut.reset.value = 1
            self._expected_reset = 1
            for _ in range(cycles):
                await self._drive(idle_request)
        finally:
            self.dut.reset.value = 0
            self._expected_reset = 0
        await self._drive(idle_request if release_request is None else release_request)

    async def receive(self, timeout_cycles: int = 0) -> LoadUnitS2Response:
        """Return the oldest response in order, advancing idle cycles only for a pending one.

        It never waits for a favorable value: the response is bound to the
        contractually pending accepted transaction and sampled at the first
        possible cycle.  With no queued response and no pending transaction it
        raises TimeoutError without fabricating work.
        """
        if self._responses:
            return self._responses.popleft()
        if self._pending_transaction is not None and timeout_cycles > 0:
            spent = 0
            while (
                not self._responses
                and self._pending_transaction is not None
                and spent < timeout_cycles
            ):
                await self._drive(LoadUnitS2Request.idle())
                spent += 1
            if self._responses:
                return self._responses.popleft()
        raise TimeoutError(
            f"no pending LoadUnitS2 response (timeout_cycles={timeout_cycles})"
        )

    async def finish(self, *, timeout_cycles: int = 40, observe_cycles: int = 0) -> dict[str, Any]:
        """Check transaction conservation; never resets or fabricates responses."""
        self._require_active()
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be nonnegative")
        if observe_cycles:
            await self.idle(observe_cycles)
        if self._responses:
            raise AssertionError(
                f"{len(self._responses)} unconsumed LoadUnitS2 response(s) remain at finish"
            )
        if self._pending_transaction is not None:
            raise AssertionError(
                f"LoadUnitS2 transaction uid={self._pending_transaction.uid} still awaits response"
            )
        if self._ledger["outstanding"] != 0:
            raise AssertionError(
                f"LoadUnitS2 has {self._ledger['outstanding']} outstanding obligation(s) at finish"
            )
        accepted = self._ledger["accepted"]
        if accepted != self._ledger["completed"] + self._ledger["cancelled"]:
            raise AssertionError(
                "LoadUnitS2 ledger conservation failed: "
                f"accepted={accepted}, completed={self._ledger['completed']}, "
                f"cancelled={self._ledger['cancelled']}"
            )
        status = self.checker.status
        if status.failed or status.first_failure is not None:
            raise AssertionError(
                f"LoadUnitS2 scoreboard recorded {status.failed} failure(s): "
                f"{status.first_failure}"
            )
        if self.checker.cycles == 0:
            raise AssertionError("LoadUnitS2 finished without checking any cycle")
        return {
            "ledger": dict(self._ledger),
            "cycles": self.checker.cycles,
            "checked_fields": self.checker.checked_fields,
            "unchecked_fields": self.checker.unchecked_fields,
            "scoreboard": status,
        }
