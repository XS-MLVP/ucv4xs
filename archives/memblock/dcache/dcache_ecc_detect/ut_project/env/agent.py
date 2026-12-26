"""Root environment/agent for the combinational DCacheEccDetect DUT.

The environment binds the verified Bundle to the real native DUT pins, owns
one unique input driver and one unique output monitor, checks every response
against the independent SECDED model and samples functional coverage from the
same immutable snapshot.

The DUT has no clock, reset, handshake or state, so one transaction is one
combinational evaluation window.  The basic transaction API keeps the four
lifecycle stages explicit:

* `build_request(...)` / `DetectRequest.from_mapping(...)`: validate fields,
  reject missing/unknown/out-of-range values without masking or zero fill;
* `emit(request)` / `submit(request)`: register request emission (offered)
  without touching any physical pin;
* `accept(handle)`: apply the legal input vector to the real io_encoded and
  io_valid pins; there is no ready/backpressure, so acceptance is synchronous
  and only one accepted/responded transaction may be in flight;
* `respond(handle)` / `receive(handle)`: settle the real combinational DUT
  and capture one immutable snapshot of all three output pins;
* `complete(handle, mode=...)`: compare that snapshot with the independent
  model expectation, account the obligation and return the immutable sample;
* `finish()`: reconcile emitted == accepted == responded == completed, all
  driven == captured == evaluated == checked, and zero checker failures.  It
  never fabricates a response, never resets and never clears obligations.

`transact(request)`, `evaluate(request)`, `apply(...)` and `offer(...)`
are one-call convenience compositions of those same stages; tests still
interact only through this API and never write pins or call Step directly.
"""

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional

from checker import DetectChecker
from coverage import instantiate_groups
from env.bundle import DCacheEccDetectBundle
from env.driver import DCacheEccDetectDriver
from env.monitor import DCacheEccDetectMonitor
from model import SECDEDModel
from transactions import (
    MULTI_NOT_APPLICABLE,
    NO_SINGLE_ERROR,
    NOT_HISTORY_SAMPLE,
    CheckOutcome,
    DetectRequest,
    EvaluationSample,
    TransactionHandle,
    TransactionLifecycleError,
    TransactionStage,
    TransactionValidationError,
)


@dataclass
class EnvStats:
    evaluations: int = 0
    full_checks: int = 0
    mutex_checks: int = 0
    open_observations: int = 0
    emitted: int = 0
    accepted: int = 0
    responded: int = 0
    completed: int = 0
    cancelled: int = 0
    max_in_flight: int = 0


class DCacheEccDetectEnv:
    """Transactional environment around one real native DUT instance."""

    EVALUATION_MODES = ("full", "mutex", "observe")

    def __init__(
        self,
        dut,
        model: Optional[SECDEDModel] = None,
        coverage_groups=None,
        driver_owner: str = "dcache_ecc_detect.driver",
        monitor_owner: str = "dcache_ecc_detect.monitor",
    ):
        self.dut = dut
        self.bundle = DCacheEccDetectBundle(dut).bind(dut)
        self.model = model if model is not None else SECDEDModel()
        self.checker = DetectChecker(self.model)
        self.coverage_groups = (
            coverage_groups if coverage_groups is not None else instantiate_groups()
        )
        self.driver = DCacheEccDetectDriver(
            self.bundle, dut, owner=driver_owner
        )
        self.monitor = DCacheEccDetectMonitor(
            self.bundle,
            coverage_groups=self.coverage_groups,
            owner=monitor_owner,
        )
        self.stats = EnvStats()
        self._transactions: Dict[int, TransactionHandle] = {}
        self._next_transaction_id = 1
        self._in_flight: Optional[TransactionHandle] = None
        self._last_sample: Optional[EvaluationSample] = None
        self._closed = False

    @property
    def last_sample(self) -> Optional[EvaluationSample]:
        return self._last_sample

    @property
    def transactions(self) -> Dict[int, TransactionHandle]:
        """Read-only view of the lifecycle ledger keyed by transaction id."""
        return dict(self._transactions)

    # ------------------------------------------------------------------
    # Basic transaction API: validation and emission
    # ------------------------------------------------------------------
    def build_request(
        self,
        fields: Optional[Mapping[str, Any]] = None,
        **kwargs: Any,
    ) -> DetectRequest:
        """Validate fields into one DetectRequest (missing/unknown rejected)."""
        if fields is not None:
            if kwargs:
                raise TransactionValidationError(
                    "cannot combine a fields mapping with keyword request fields"
                )
            return DetectRequest.from_mapping(fields)
        return DetectRequest.from_mapping(kwargs)

    def emit(self, request: DetectRequest) -> TransactionHandle:
        """Register request emission (offered) without touching physical pins."""
        if self._closed:
            raise RuntimeError("environment is closed")
        if not isinstance(request, DetectRequest):
            raise TypeError(
                f"emit expects a DetectRequest, got {type(request).__name__}"
            )
        transaction_id = self._next_transaction_id
        self._next_transaction_id += 1
        handle = TransactionHandle(
            transaction_id=transaction_id,
            request=request,
            stage=TransactionStage.EMITTED,
        )
        self._transactions[transaction_id] = handle
        self.stats.emitted += 1
        return handle

    def submit(self, request: DetectRequest) -> TransactionHandle:
        """Alias for emit(): register one offered transaction."""
        return self.emit(request)

    def _require_handle(self, handle: TransactionHandle) -> TransactionHandle:
        if not isinstance(handle, TransactionHandle):
            raise TransactionLifecycleError(
                f"expected TransactionHandle, got {type(handle).__name__}"
            )
        recorded = self._transactions.get(handle.transaction_id)
        if recorded is not handle:
            raise TransactionLifecycleError(
                f"unknown transaction handle id={handle.transaction_id}"
            )
        return recorded

    # ------------------------------------------------------------------
    # Basic transaction API: acceptance, response, completion
    # ------------------------------------------------------------------
    async def accept(self, handle: TransactionHandle) -> TransactionHandle:
        """Apply one emitted legal request to the real input pins."""
        if self._closed:
            raise RuntimeError("environment is closed")
        record = self._require_handle(handle)
        if record.stage != TransactionStage.EMITTED:
            raise TransactionLifecycleError(
                f"transaction {record.transaction_id} cannot be accepted from "
                f"stage {record.stage!r}; expected {TransactionStage.EMITTED!r}"
            )
        if self._in_flight is not None:
            raise TransactionLifecycleError(
                f"transaction {self._in_flight.transaction_id} is still in "
                f"flight at stage {self._in_flight.stage!r}; complete it "
                f"before accepting transaction {record.transaction_id}"
            )
        self.driver.drive(record.request)
        record.stage = TransactionStage.ACCEPTED
        self.stats.accepted += 1
        self._in_flight = record
        self.stats.max_in_flight = max(self.stats.max_in_flight, 1)
        return record

    async def respond(self, handle: TransactionHandle) -> TransactionHandle:
        """Settle the combinational window and capture one output snapshot."""
        if self._closed:
            raise RuntimeError("environment is closed")
        record = self._require_handle(handle)
        if record.stage != TransactionStage.ACCEPTED:
            raise TransactionLifecycleError(
                f"transaction {record.transaction_id} cannot respond from "
                f"stage {record.stage!r}; expected {TransactionStage.ACCEPTED!r}"
            )
        self.driver.settle()
        # Monitor captures one immutable snapshot and samples coverage from it.
        actual = self.monitor.capture(record.request)
        record.response = actual
        record.stage = TransactionStage.RESPONDED
        self.stats.responded += 1
        return record

    async def receive(self, handle: TransactionHandle) -> TransactionHandle:
        """Alias for respond(): settle and capture the response snapshot."""
        return await self.respond(handle)

    async def complete(
        self, handle: TransactionHandle, mode: str = "full"
    ) -> EvaluationSample:
        """Compare the captured snapshot against independent expected and settle."""
        if self._closed:
            raise RuntimeError("environment is closed")
        if mode not in self.EVALUATION_MODES:
            raise ValueError(f"unsupported evaluation mode {mode!r}")
        record = self._require_handle(handle)
        if record.stage != TransactionStage.RESPONDED:
            raise TransactionLifecycleError(
                f"transaction {record.transaction_id} cannot complete from "
                f"stage {record.stage!r}; expected {TransactionStage.RESPONDED!r}"
            )
        actual = record.response
        if actual is None:
            raise TransactionLifecycleError(
                f"transaction {record.transaction_id} has no response snapshot"
            )
        if mode == "full":
            outcome: CheckOutcome = self.checker.check(record.request, actual)
            self.stats.full_checks += 1
        elif mode == "mutex":
            outcome = self.checker.check_mutex(record.request, actual)
            self.stats.mutex_checks += 1
        else:
            outcome = self.checker.observe(record.request, actual)
            self.stats.open_observations += 1
        sample = EvaluationSample(
            request=record.request,
            actual=actual,
            expected=outcome.expected,
            outcome=outcome,
        )
        record.expected = outcome.expected
        record.outcome = outcome
        record.sample = sample
        record.stage = TransactionStage.COMPLETED
        self.stats.evaluations += 1
        self.stats.completed += 1
        if self._in_flight is record:
            self._in_flight = None
        self._last_sample = sample
        return sample

    # ------------------------------------------------------------------
    # Convenience compositions of the same stages
    # ------------------------------------------------------------------
    async def transact(
        self, request: DetectRequest, mode: str = "full"
    ) -> EvaluationSample:
        """Emit, accept, respond and complete one request through the API."""
        if mode not in self.EVALUATION_MODES:
            raise ValueError(f"unsupported evaluation mode {mode!r}")
        if not isinstance(request, DetectRequest):
            raise TypeError(
                f"transact expects a DetectRequest, got {type(request).__name__}"
            )
        handle = self.emit(request)
        await self.accept(handle)
        await self.respond(handle)
        return await self.complete(handle, mode=mode)

    async def evaluate(
        self, request: DetectRequest, mode: str = "full"
    ) -> EvaluationSample:
        """Drive one request, settle, capture/check/sample one snapshot."""
        if mode not in self.EVALUATION_MODES:
            raise ValueError(f"unsupported evaluation mode {mode!r}")
        return await self.transact(request, mode=mode)

    async def apply(
        self,
        encoded: int,
        valid: int = 1,
        *,
        mode: str = "full",
        stimulus_error_domain: int = 0,
        single_error_bit: int = NO_SINGLE_ERROR,
        history_phase: int = NOT_HISTORY_SAMPLE,
        flip_count_parity: int = MULTI_NOT_APPLICABLE,
        label: Optional[str] = None,
        context: Optional[Mapping[str, Any]] = None,
    ) -> EvaluationSample:
        """Transaction-level entry: build one legal request and evaluate it."""
        fields = {
            "encoded": encoded,
            "valid": valid,
            "stimulus_error_domain": stimulus_error_domain,
            "single_error_bit": single_error_bit,
            "history_phase": history_phase,
            "flip_count_parity": flip_count_parity,
            "label": label,
            "context": {} if context is None else context,
        }
        request = self.build_request(fields)
        return await self.evaluate(request, mode=mode)

    async def offer(
        self,
        encoded: int,
        valid: int = 1,
        **kwargs: Any,
    ) -> EvaluationSample:
        """Alias for apply() used by scenario tests."""
        return await self.apply(encoded=encoded, valid=valid, **kwargs)

    async def reset(self) -> None:
        """Set a deterministic idle input vector; DUT has no hardware reset."""
        if self._closed:
            raise RuntimeError("environment is closed")
        if self._in_flight is not None:
            raise TransactionLifecycleError(
                f"cannot reset while transaction "
                f"{self._in_flight.transaction_id} is in flight at stage "
                f"{self._in_flight.stage!r}"
            )
        # Idle initialization is not an offered transaction: write pins
        # directly through the verified Bundle and settle without counting it.
        self.bundle.write("io_encoded", 0, owner=self.driver.owner)
        self.bundle.write("io_valid", 0, owner=self.driver.owner)
        self.driver.settle()

    async def finish(
        self,
        timeout_cycles: Optional[int] = None,
        observe_cycles: Optional[int] = None,
    ) -> Dict[str, int]:
        """Reconcile all transaction obligations without resetting or extras."""
        if self._closed:
            raise RuntimeError("environment is closed")
        outstanding = [
            handle
            for handle in self._transactions.values()
            if handle.outstanding
        ]
        if outstanding:
            details = ", ".join(
                f"id={handle.transaction_id}:stage={handle.stage}"
                for handle in outstanding
            )
            raise AssertionError(
                f"unsettled transaction obligations: {details}"
            )
        emitted = self.stats.emitted
        accepted = self.stats.accepted
        responded = self.stats.responded
        completed = self.stats.completed
        evaluated = self.stats.evaluations
        if not (emitted == accepted == responded == completed == evaluated):
            raise AssertionError(
                "unsettled transaction lifecycle counts: "
                f"emitted={emitted}, accepted={accepted}, "
                f"responded={responded}, completed={completed}, "
                f"evaluations={evaluated}"
            )
        driven = self.driver.stats.driven
        captured = self.monitor.stats.captured
        checked = (
            self.stats.full_checks
            + self.stats.mutex_checks
            + self.stats.open_observations
        )
        if not (evaluated == driven == captured == checked):
            raise AssertionError(
                "unsettled combinational obligations: "
                f"evaluations={evaluated}, driven={driven}, captured={captured}, "
                f"checked={checked}"
            )
        if self.checker.stats.failures:
            raise AssertionError(
                f"checker recorded {self.checker.stats.failures} failure(s)"
            )
        return {
            "evaluations": evaluated,
            "full_checks": self.stats.full_checks,
            "mutex_checks": self.stats.mutex_checks,
            "open_observations": self.stats.open_observations,
            "emitted": emitted,
            "accepted": accepted,
            "responded": responded,
            "completed": completed,
            "outstanding": len(outstanding),
            "cancelled": self.stats.cancelled,
        }

    def close(self) -> None:
        """Release components before the native DUT fixture finishes it."""
        if self._closed:
            return
        self.monitor.close()
        self.driver.close()
        self.bundle.unbind()
        self._closed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False
