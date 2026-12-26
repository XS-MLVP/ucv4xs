"""BitMapFreeList transaction environment.

Owns one validated Bundle, one Execution with the single XCommClockBackend
clock source, the unique driver/monitor components, the cycle checker and the
functional coverage owner.  Tests use the environment transaction methods and
never drive or poll physical pins directly.

Stable transaction API stages (no direct pin access, no extra Step):

- ``launch(request)`` validates request fields/legal domain and drives the
  request onto the caller channel for the next rising edge; this is the
  LAUNCHED stage and does not mean the DUT accepted it.
- ``await accept(transaction)`` waits for the rising edge, receives the
  same-edge observation and verifies the sampled request matches the launched
  request with reset low; this is the ACCEPTED stage.
- ``response(transaction)`` returns the immutable same-edge candidate
  snapshot; this is the RESPONDED stage.
- ``complete(transaction, expected)`` compares the response with an
  independent expected snapshot through the checker and marks COMPLETED.
- ``finish()`` settles all obligations and rejects launched-but-not-accepted
  or unchecked cycles; it never fabricates responses or clears debts.

``step``, ``idle`` and ``reset`` are convenience wrappers over the same
stages; reset remains a separate control transaction.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Execution, XCommClockBackend

from checker import BitMapFreeListChecker
from coverage import BitmapCoverage
from env.bundle import BitMapFreeListBundle
from env.driver import CallerDriver, ResetDriver, INITIAL_FREE_BITMAP
from env.monitor import CandidateMonitor
from transactions import (
    CandidateSnapshot,
    CycleObservation,
    CycleRequest,
    CycleTransaction,
    REQUEST_FIELDS,
    TransactionError,
    TransactionStage,
)


class BitMapFreeListEnv:
    """Single-Execution environment for the real BitMapFreeList DUT."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        if not getattr(dut, "_ut_clock_initialized", False):
            dut.InitClock("clock")
            dut._ut_clock_initialized = True
        self.bundle = BitMapFreeListBundle.bind(dut)
        self.bundle.claim_channel("clock", owner="execution_clock", role="execution_clock")
        self.bundle.claim_channel("control", owner="reset_driver", role="reset_driver")
        self.bundle.claim_channel("request", owner="caller_driver", role="caller_driver")
        self.bundle.claim_channel("candidate", owner="output_monitor", role="output_monitor")
        self.bundle.assert_ownership_complete()
        self.backend = XCommClockBackend(dut.GetXClock())
        self.caller_driver = CallerDriver(
            dut.clock,
            self.bundle.request_inputs,
            initial_free_bitmap=INITIAL_FREE_BITMAP,
        )
        self.reset_driver = ResetDriver(dut.clock, self.bundle["reset"])
        self.monitor = CandidateMonitor(dut.clock, self.bundle)
        self.checker = BitMapFreeListChecker()
        self.coverage = BitmapCoverage()
        self.execution = Execution(
            self.backend,
            drivers=[self.caller_driver, self.reset_driver],
            monitors=[self.monitor],
        )
        self._entered = False
        self._next_sequence = 0
        self._pending: CycleTransaction | None = None
        self._transactions: list[CycleTransaction] = []
        self._cycles_since_reset = 0

    async def __aenter__(self) -> "BitMapFreeListEnv":
        await self.execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self._entered = False
        await self.execution.__aexit__(exc_type, exc, traceback)

    def _require_active(self) -> None:
        if not self._entered:
            raise RuntimeError("BitMapFreeListEnv must be used inside its async context")

    @property
    def pending_transaction(self) -> CycleTransaction | None:
        """The currently launched transaction that has not been accepted yet."""

        return self._pending

    @property
    def transactions(self) -> tuple[CycleTransaction, ...]:
        """All transactions launched through this environment in order."""

        return tuple(self._transactions)

    def _validate_request(
        self,
        request: CycleRequest | Mapping[str, Any],
        *,
        valid_prefix_len: int | None = None,
        reserved_mask: int | None = None,
        allocated_mask: int | None = None,
    ) -> CycleRequest:
        if isinstance(request, CycleRequest):
            validated = request
        elif isinstance(request, Mapping):
            validated = CycleRequest.from_fields(request)
        else:
            raise TypeError(
                "request must be a CycleRequest or a mapping with exact fields "
                f"{list(REQUEST_FIELDS)}, got {type(request).__name__}"
            )
        return validated.validate_legal(
            valid_prefix_len=valid_prefix_len,
            reserved_mask=reserved_mask,
            allocated_mask=allocated_mask,
        )

    async def _receive_observation(self) -> CycleObservation:
        transfer = await self.monitor.recv()
        observation = transfer.value
        if not isinstance(observation, CycleObservation):
            raise TypeError(
                f"monitor produced {type(observation).__name__}, expected CycleObservation"
            )
        return observation

    def launch(
        self,
        request: CycleRequest | Mapping[str, Any],
        *,
        valid_prefix_len: int | None = None,
        reserved_mask: int | None = None,
        allocated_mask: int | None = None,
    ) -> CycleTransaction:
        """Validate and launch one request onto the caller channel (LAUNCHED).

        Unknown/missing mapping fields and legal-domain violations raise before
        any signal is driven.  Launching does not advance the clock and does not
        imply acceptance; call ``await accept(transaction)`` for that.
        """

        self._require_active()
        if self._pending is not None:
            raise RuntimeError(
                f"transaction #{self._pending.sequence} was launched but not accepted; "
                "accept it before launching another request"
            )
        validated = self._validate_request(
            request,
            valid_prefix_len=valid_prefix_len,
            reserved_mask=reserved_mask,
            allocated_mask=allocated_mask,
        )
        self.caller_driver.offer(validated)
        transaction = CycleTransaction(self._next_sequence, validated)
        self._next_sequence += 1
        self._pending = transaction
        self._transactions.append(transaction)
        return transaction

    async def accept(self, transaction: CycleTransaction) -> CycleObservation:
        """Wait for the rising edge and accept the launched request (ACCEPTED).

        Acceptance verifies that the sampled request equals the launched
        request and that reset is low.  It does not compare the response.
        """

        self._require_active()
        if not isinstance(transaction, CycleTransaction):
            raise TypeError("accept requires a CycleTransaction handle")
        if transaction is not self._pending:
            raise RuntimeError(
                "transaction was not launched by this environment or is not pending acceptance"
            )
        await self.caller_driver.accept_edge(transaction.request)
        observation = await self._receive_observation()
        try:
            transaction.mark_accepted(observation)
        finally:
            self._pending = None
        self.checker.note_accepted(observation)
        return observation

    def response(self, transaction: CycleTransaction) -> CandidateSnapshot:
        """Read the immutable same-edge candidate response (RESPONDED)."""

        self._require_active()
        if not isinstance(transaction, CycleTransaction):
            raise TypeError("response requires a CycleTransaction handle")
        return transaction.mark_responded()

    def complete(
        self,
        transaction: CycleTransaction,
        expected: CandidateSnapshot,
        *,
        coverage_context: Mapping[str, Any] | None = None,
    ) -> CycleObservation:
        """Compare the response with independent expected and mark COMPLETED."""

        self._require_active()
        if not isinstance(transaction, CycleTransaction):
            raise TypeError("complete requires a CycleTransaction handle")
        if not isinstance(expected, CandidateSnapshot):
            raise TypeError("complete requires a CandidateSnapshot expected")
        observation = transaction.observation
        if transaction.stage is TransactionStage.ACCEPTED:
            transaction.mark_responded()
        if not transaction.responded:
            raise TransactionError("cannot complete before response is read")
        self.checker.check_cycle(expected, observation)
        transaction.mark_completed(expected)
        self._record_cycle_coverage(expected, observation, coverage_context)
        self._cycles_since_reset += 1
        return observation

    def _record_cycle_coverage(
        self,
        expected: CandidateSnapshot,
        observation: CycleObservation,
        coverage_context: Mapping[str, Any] | None,
    ) -> None:
        """Sample formal coverage on the same path after a real comparison."""

        if coverage_context is None:
            return
        allocate_count = observation.request.allocate_count
        self.coverage.sample_cycle(
            allocate_count=allocate_count,
            checked_prefix_len=expected.valid_prefix_len,
            can_bits=observation.outputs.can_bits,
            window_count_before=int(coverage_context["window_count_before"]),
            newly_released_count=int(coverage_context["newly_released_count"]),
            candidate_count=int(coverage_context["candidate_count"]),
            refill_count=int(coverage_context["refill_count"]),
            space_before=int(coverage_context["space_before"]),
            head_index_before=(
                int(coverage_context["head_index_before"])
                if allocate_count > 0
                else None
            ),
        )
        for slot in expected.valid_slots[:allocate_count]:
            self.coverage.sample_delivered_slot(slot)
        completed_round = coverage_context.get("completed_round")
        if completed_round is not None:
            self.coverage.sample_completed_round(int(completed_round))

    async def step(
        self,
        request: CycleRequest | Mapping[str, Any],
        *,
        expected: CandidateSnapshot | None = None,
        valid_prefix_len: int | None = None,
        reserved_mask: int | None = None,
        allocated_mask: int | None = None,
        coverage_context: Mapping[str, Any] | None = None,
    ) -> CycleObservation:
        """Launch, accept, optionally read/compare one request cycle."""

        self._require_active()
        transaction = self.launch(
            request,
            valid_prefix_len=valid_prefix_len,
            reserved_mask=reserved_mask,
            allocated_mask=allocated_mask,
        )
        observation = await self.accept(transaction)
        if expected is not None:
            self.response(transaction)
            self.complete(transaction, expected, coverage_context=coverage_context)
        return observation

    async def reset(
        self,
        *,
        initial_free_bitmap: int = INITIAL_FREE_BITMAP,
        expected: CandidateSnapshot | None = None,
        coverage_origin: str | None = None,
    ) -> tuple[CycleObservation, CycleObservation]:
        """Assert reset for one edge, release, and observe the steady cycle.

        Returns (reset_assert_observation, post_release_observation).  The
        caller bitmap is set to the legal reset idle bitmap before asserting
        reset so no stale allocated/free pattern is sampled.
        """

        self._require_active()
        if self._pending is not None:
            raise RuntimeError(
                "cannot assert reset while a launched transaction awaits acceptance"
            )
        origin = coverage_origin
        if origin is None:
            origin = "init" if self._cycles_since_reset == 0 else "midop"
        self.caller_driver.set_idle_bitmap(initial_free_bitmap)
        await self.reset_driver.send(1)
        assert_observation = await self._receive_observation()
        self.checker.note_accepted(assert_observation)
        release_observation = await self.step(
            CycleRequest(initial_free_bitmap, 0),
            expected=expected,
        )
        if expected is not None:
            self.checker.check_cycle(expected, assert_observation)
            self.coverage.sample_reset(
                origin=origin,
                can_bits=release_observation.outputs.can_bits,
                head_slots=release_observation.outputs.allocate_slots,
            )
        self._cycles_since_reset = 0
        return assert_observation, release_observation

    async def idle(
        self,
        free_bitmap: int,
        *,
        expected: CandidateSnapshot | None = None,
        valid_prefix_len: int | None = None,
        reserved_mask: int | None = None,
        allocated_mask: int | None = None,
    ) -> CycleObservation:
        """Run one cycle with allocateCount=0 and an explicit legal bitmap."""

        return await self.step(
            CycleRequest(free_bitmap, 0),
            expected=expected,
            valid_prefix_len=valid_prefix_len,
            reserved_mask=reserved_mask,
            allocated_mask=allocated_mask,
        )

    def finish(self) -> dict[str, Any]:
        """Settle checker obligations without resetting or fabricating responses."""

        self._require_active()
        if self._pending is not None:
            raise TransactionError(
                f"transaction #{self._pending.sequence} was launched but not accepted; "
                "a launch is not acceptance or completion"
            )
        status = self.checker.finish()
        incomplete = [
            transaction.sequence
            for transaction in self._transactions
            if not transaction.completed
        ]
        if incomplete:
            raise TransactionError(
                f"launched transactions not completed: {incomplete}; "
                "every accepted response must be compared against an independent expected"
            )
        return status
