"""LoadUnitS4 verification environment package.

The environment binds the real generated DUT through a strict Toffee Bundle
(88 real ports, unique ownership), owns one Toffee Execution with a
combinational backend, a single input SyncDriver and a sampling monitor over
the output bundle.  The public transaction API validates complete input
vectors, drives them through the single driver, consumes the first same-event
output snapshot and compares it with the independent checker; tests never
touch raw pins or advance simulation directly.

Lifecycle vocabulary used by the API (all stages are distinct):

* offered   - a validated immutable transaction was created and emission was
              attempted (before/inside `driver.send`);
* accepted  - the complete input vector was written and the explicit
              `CombStable` evaluation event was requested.  LoadUnitS4 has no
              ready pin, so acceptance is *not* a ready/valid handshake;
* responded - the first output snapshot for that same CombStable event was
              consumed from the lossless monitor;
* completed - the independent checker finished comparing the response against
              the input snapshot (terminal completion).

`finish()` only audits that every emitted transaction reached one completion
and that monitor captures match completions; it never resets the DUT, emits
extra events or fabricates responses.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from toffee import CombStable, Execution, SamplingMonitor, XCommClockBackend

from dut.LoadUnitS4 import DUTLoadUnitS4

from .bundle import (
    BundleBindingError,
    LoadUnitS4Bundle,
    MissingPortError,
    PAYLOAD_FIELDS,
    PAYLOAD_FIELD_NAMES,
    PortDirectionError,
    PortExpectation,
    PortOwnershipError,
    PortWidthError,
    UnexpectedPortError,
)
from .checker import (
    CheckerCompletionError,
    CheckerError,
    CheckerInputError,
    CheckerOutputError,
    LoadUnitS4Checker,
    LoadUnitS4CheckResult,
    normalize_input_snapshot,
    normalize_output_snapshot,
)
from .driver import LoadUnitS4InputDriver

from coverage import (
    LoadUnitS4Coverage,
    PAYLOAD_CLASSES,
    classify_payload,
)


PORT_PRESSURE_CLASSIFICATION = "port-pressure"
KNOWN_INPUT_CLASSIFICATIONS = (PORT_PRESSURE_CLASSIFICATION,)
KNOWN_PAYLOAD_CLASSES = PAYLOAD_CLASSES


@dataclass(frozen=True, slots=True)
class LoadUnitS4Transaction:
    """Validated immutable request snapshot for one combinational transfer.

    The default classification is `port-pressure`: the DUT has no state or
    gating, so any width-valid port pattern is admitted at the port boundary.
    Producer-reachable legality is an open contract item (REQ-LEGAL) and must
    not be claimed through this classification.
    """

    transaction_id: int
    valid: int
    payload: Mapping[str, int]
    classification: str = PORT_PRESSURE_CLASSIFICATION
    payload_class: str | None = None

    def as_driver_request(self) -> dict[str, Any]:
        """Return the exact complete shape expected by the input driver."""
        return {"valid": self.valid, "bits": dict(self.payload)}


@dataclass(frozen=True, slots=True)
class LoadUnitS4TransactionRecord:
    """Per-transaction lifecycle flags for auditing emission through completion."""

    transaction_id: int
    classification: str
    offered: bool
    accepted: bool
    responded: bool
    completed: bool
    driver_event: Any
    monitor_event: Any
    result: LoadUnitS4CheckResult | None


def make_transaction(
    *,
    valid: int,
    payload: Mapping[str, int],
    transaction_id: int = 0,
    classification: str = PORT_PRESSURE_CLASSIFICATION,
    payload_class: str | None = None,
) -> LoadUnitS4Transaction:
    """Validate and freeze one request vector before any pin write.

    Missing or extra payload keys, non-integer or out-of-range values, invalid
    valid values and unknown classifications all raise `CheckerInputError`
    without touching the DUT.  The legal-domain admission here is the port
    pressure domain (all 43 exported fields within their declared widths and
    valid in {0, 1}); producer reachability remains open.
    """
    if (
        not isinstance(classification, str)
        or classification not in KNOWN_INPUT_CLASSIFICATIONS
    ):
        raise CheckerInputError(
            f"unknown input classification {classification!r}; "
            f"allowed={KNOWN_INPUT_CLASSIFICATIONS}"
        )
    if payload_class is not None and payload_class not in KNOWN_PAYLOAD_CLASSES:
        raise CheckerInputError(
            f"unknown payload_class {payload_class!r}; "
            f"allowed={KNOWN_PAYLOAD_CLASSES}"
        )
    normalized = normalize_input_snapshot(valid, payload, PAYLOAD_FIELDS)
    return LoadUnitS4Transaction(
        transaction_id=transaction_id,
        valid=normalized["valid"],
        payload=MappingProxyType(dict(normalized["bits"])),
        classification=classification,
        payload_class=payload_class,
    )


class LoadUnitS4Env:
    """Async context environment bound to one real LoadUnitS4 native DUT."""

    def __init__(self, dut: DUTLoadUnitS4, *, response_timeout: float = 5.0):
        if not isinstance(dut, DUTLoadUnitS4):
            raise TypeError("LoadUnitS4Env requires a native DUTLoadUnitS4 instance")
        if response_timeout <= 0:
            raise ValueError("response_timeout must be positive")
        self.dut = dut
        self.bundle = LoadUnitS4Bundle.bind(dut)
        self.checker = LoadUnitS4Checker()
        self.response_timeout = response_timeout
        self._backend = None
        self._driver = None
        self._monitor = None
        self._execution = None
        self._entered = False
        self._closed = False
        self._api_lock = asyncio.Lock()
        self.offered = 0
        self.accepted = 0
        self.observed = 0
        self.completed = 0
        self.monitor_captures = 0
        self.transactions: list[LoadUnitS4TransactionRecord] = []
        self.coverage = LoadUnitS4Coverage()
        self._last_valid: int | None = None
        self._next_transaction_id = 1
        self._failure: BaseException | None = None

    async def __aenter__(self) -> "LoadUnitS4Env":
        if self._entered or self._closed:
            raise RuntimeError("LoadUnitS4Env cannot be entered more than once")
        self._backend = XCommClockBackend(self.dut.GetXClock())
        self._driver = LoadUnitS4InputDriver(self.bundle)
        self._monitor = SamplingMonitor(
            CombStable(),
            capture=self._capture_output,
            delivery="lossless",
            capacity=256,
        )
        self._execution = Execution(
            self._backend,
            drivers=[self._driver],
            monitors=[self._monitor],
        )
        await self._execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        if not self._entered:
            return
        self._entered = False
        self._closed = True
        execution = self._execution
        try:
            if execution is not None:
                await execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._execution = None
            self._monitor = None
            self._driver = None
            self._backend = None

    def _capture_output(self, event: Any):
        """Synchronous immutable output snapshot at the CombStable event."""
        self.monitor_captures += 1
        return self.bundle.unalign_concat.sample()

    def _require_active(self) -> None:
        if not self._entered or self._closed:
            raise RuntimeError("LoadUnitS4Env is not in an active async context")

    @property
    def outstanding(self) -> int:
        """Emitted transactions that have not yet reached terminal completion."""
        return self.offered - self.completed

    def lifecycle_snapshot(self) -> dict[str, int]:
        """Return the current emission/acceptance/response/completion counts."""
        self._require_active()
        return {
            "offered": self.offered,
            "accepted": self.accepted,
            "observed": self.observed,
            "completed": self.completed,
            "outstanding": self.outstanding,
            "monitor_captures": self.monitor_captures,
        }

    def build_transaction(
        self,
        *,
        valid: int,
        payload: Mapping[str, int],
        classification: str = PORT_PRESSURE_CLASSIFICATION,
        payload_class: str | None = None,
    ) -> LoadUnitS4Transaction:
        """Validate and assign an identity to one transaction without driving."""
        self._require_active()
        transaction = make_transaction(
            valid=valid,
            payload=payload,
            transaction_id=self._next_transaction_id,
            classification=classification,
            payload_class=payload_class,
        )
        self._next_transaction_id += 1
        return transaction

    async def execute(
        self, transaction: LoadUnitS4Transaction
    ) -> LoadUnitS4CheckResult:
        """Run one already validated transaction through the full lifecycle."""
        self._require_active()
        if not isinstance(transaction, LoadUnitS4Transaction):
            raise TypeError("execute requires a validated LoadUnitS4Transaction")
        async with self._api_lock:
            return await self._execute_locked(transaction)

    async def apply(
        self,
        *,
        valid: int,
        payload: Mapping[str, int],
        classification: str = PORT_PRESSURE_CLASSIFICATION,
        payload_class: str | None = None,
    ) -> LoadUnitS4CheckResult:
        """Validate, emit, observe and compare one complete input vector.

        No polling for a favourable sample: after the driver's explicit
        `CombStable` event the first queued monitor snapshot is consumed and
        compared against the independent input snapshot.  Sequential calls are
        serialized so one outstanding combinational vector has one response.
        """
        self._require_active()
        async with self._api_lock:
            transaction = self.build_transaction(
                valid=valid,
                payload=payload,
                classification=classification,
                payload_class=payload_class,
            )
            return await self._execute_locked(transaction)

    async def _execute_locked(
        self, transaction: LoadUnitS4Transaction
    ) -> LoadUnitS4CheckResult:
        """Emission -> acceptance -> response -> completion for one transaction."""
        self.offered += 1
        accepted = False
        responded = False
        completed = False
        driver_event = None
        monitor_event = None
        result: LoadUnitS4CheckResult | None = None
        try:
            driver_event = await self._driver.send(transaction.as_driver_request())
            accepted = True
            self.accepted += 1
            try:
                transfer = await asyncio.wait_for(
                    self._monitor.recv(),
                    timeout=self.response_timeout,
                )
            except asyncio.TimeoutError as error:
                raise CheckerCompletionError(
                    "no combinational response observed after input drive"
                ) from error
            responded = True
            self.observed += 1
            monitor_event = transfer.event
            if (
                transfer.event.phase is not driver_event.phase
                or transfer.event.kind is not driver_event.kind
                or transfer.event.tick != driver_event.tick
            ):
                raise CheckerCompletionError(
                    "monitor response event does not match driven CombStable event: "
                    f"driver={driver_event}, monitor={transfer.event}"
                )
            result = self.checker.check(
                valid=transaction.valid,
                payload=dict(transaction.payload),
                output=transfer.value,
            )
            self._sample_functional_coverage(transaction, result)
            completed = True
            self.completed += 1
            return result
        except BaseException as error:
            self._failure = error
            raise
        finally:
            self.transactions.append(
                LoadUnitS4TransactionRecord(
                    transaction_id=transaction.transaction_id,
                    classification=transaction.classification,
                    offered=True,
                    accepted=accepted,
                    responded=responded,
                    completed=completed,
                    driver_event=driver_event,
                    monitor_event=monitor_event,
                    result=result,
                )
            )

    def _sample_functional_coverage(
        self, transaction: LoadUnitS4Transaction, result: LoadUnitS4CheckResult
    ) -> None:
        """Sample formal covergroups in the same consumption path as compare.

        Sampling runs only after the independent checker accepted the response
        snapshot for this event.  Valid transitions are derived from the
        previous compared vector of this environment; payload field bins are
        sampled only for fields the checker actually compared (valid=1).
        """
        valid = result.expected_input["valid"]
        payload = result.expected_input["bits"]
        widths = {field.name: field.width for field in PAYLOAD_FIELDS}
        all_zero = all(value == 0 for value in payload.values())
        all_one = all(
            payload[field.name] == (1 << field.width) - 1
            for field in PAYLOAD_FIELDS
        )
        transition = None
        if self._last_valid is not None and self._last_valid != valid:
            transition = f"{self._last_valid}->{valid}"
        independence = None
        if valid == 0 and all_one:
            independence = "valid0_all_ones"
        elif valid == 1 and all_zero:
            independence = "valid1_all_zeros"
        self.coverage.sample_valid(
            valid, transition=transition, independence=independence
        )
        input_class = (
            "port_pressure"
            if transaction.classification == PORT_PRESSURE_CLASSIFICATION
            else transaction.classification
        )
        self.coverage.sample_legal(input_class)
        if result.payload_compared:
            payload_class = transaction.payload_class or classify_payload(
                payload, widths
            )
            compared_fields = tuple(
                f"bits_{name}" for name in result.payload_fields_compared
            )
            self.coverage.sample_payload(payload_class, compared_fields)
            self.coverage.sample_obs_boundary(("valid",) + compared_fields)
        else:
            self.coverage.sample_obs_boundary(("valid",))
        self._last_valid = valid

    async def finish(self) -> dict[str, Any]:
        """Verify every driven vector completed exactly one comparison.

        This only audits accounting; it never resets the DUT, emits extra
        CombStable requests, or fabricates responses to clear obligations.
        """
        self._require_active()
        if self._failure is not None:
            raise CheckerCompletionError(
                f"previous failure is unresolved: {self._failure}"
            ) from self._failure
        outstanding = self.offered - self.completed
        if outstanding != 0 or self.accepted != self.offered or self.observed != self.completed:
            raise CheckerCompletionError(
                "unsettled transactions: "
                f"offered={self.offered}, accepted={self.accepted}, "
                f"observed={self.observed}, completed={self.completed}, "
                f"outstanding={outstanding}"
            )
        if self.monitor_captures != self.completed:
            raise CheckerCompletionError(
                "response count mismatch: "
                f"monitor_captures={self.monitor_captures}, completed={self.completed}"
            )
        if len(self.transactions) != self.offered:
            raise CheckerCompletionError(
                "transaction record count mismatch: "
                f"records={len(self.transactions)}, offered={self.offered}"
            )
        incomplete_records = [
            record.transaction_id
            for record in self.transactions
            if not (record.offered and record.accepted and record.responded and record.completed)
        ]
        if incomplete_records:
            raise CheckerCompletionError(
                f"transaction records did not complete: ids={incomplete_records}"
            )
        return {
            "offered": self.offered,
            "accepted": self.accepted,
            "observed": self.observed,
            "completed": self.completed,
            "outstanding": outstanding,
            "monitor_captures": self.monitor_captures,
            "checker": self.checker.summary(),
        }

    @property
    def pipe_in(self):
        return self.bundle.pipe_in

    @property
    def unalign_concat(self):
        return self.bundle.unalign_concat
