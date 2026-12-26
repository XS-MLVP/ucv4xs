"""Transactional test environment for the real combinational DCacheEccDetect_160.

The environment owns one validated Toffee Bundle, one exclusive input driver,
one CombStable SamplingMonitor, one Execution (XCommClockBackend), an
independent candidate SECDED oracle, a Toffee Scoreboard comparison chain and
the functional coverage sampler. All managed components belong to the same
Execution; Execution is the sole progress owner (no extra Step calls).

The combinational contract has no clock/reset/handshake. The transaction API
separates four phases explicitly:

1. offer/emission: validate EccRequest, record offered/pending, drive the real
   io_valid/io_encoded ports through the sole input driver and await one
   CombStable evaluation event. Returning EccEvaluation means the input was
   accepted by the combinational evaluation; the response is not consumed yet.
2. receive/response: capture the same-evaluation five-port snapshot from the
   monitor, require the same tick as the evaluation event, verify the observed
   input equals the emitted request, compare all three outputs against the
   independent model on that exact snapshot, sample coverage from the same
   snapshot, and settle the pending obligation.
3. transact: atomic offer+receive convenience with identical semantics.
4. finish: conservation check only (no driving, reset, response patching or
   extra stepping): offered == accepted == observed == checked, no pending
   obligations and no recorded comparison failures.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from toffee import CombStable, Execution, XCommClockBackend, XEventKind, XPhase

from checker import EccChecker
from coverage import CoverageSampler, CoverageSnapshot
from model import predict_response
from transactions import EccRequest, EccResponse

from .bundle import (
    DCacheEccBundle,
    INPUT_PORT_NAMES,
    OUTPUT_PORT_NAMES,
    PORT_NAMES,
    PortOwnership,
    exported_port_names,
)
from .driver import EccInputDriver
from .monitor import EccPortSnapshot, make_ecc_monitor


class EnvironmentProtocolError(RuntimeError):
    """Raised when observed events violate the combinational environment protocol."""


@dataclass(frozen=True, slots=True)
class EccEvaluation:
    """Immutable handle for one emitted and accepted combinational request."""

    sequence: int
    request: EccRequest
    evaluation_event: Any


@dataclass(frozen=True, slots=True)
class EccTransactionResult:
    """Immutable record of one evaluated request, observation and expected answer."""

    sequence: int
    request: EccRequest
    observation: EccPortSnapshot
    expected: EccResponse
    actual: EccResponse


class DCacheEccDetect160Env:
    """Environment facade exposing only transaction-level methods to tests."""

    def __init__(
        self,
        dut: Any = None,
        *,
        ownership: PortOwnership | None = None,
    ) -> None:
        if dut is None:
            from dut.DCacheEccDetect_160 import DUTDCacheEccDetect_160

            dut = DUTDCacheEccDetect_160()
            self._owns_dut = True
        else:
            self._owns_dut = False
        self.dut = dut
        self.bundle = DCacheEccBundle(dut, ownership=ownership)
        self.port_audit_ok = self._audit_ports()
        self.checker = EccChecker()
        self.coverage = CoverageSampler()
        self.driver = EccInputDriver(self.bundle)
        self.monitor = make_ecc_monitor(self.bundle)
        self.execution: Execution | None = None
        self.backend: XCommClockBackend | None = None
        self._lock = asyncio.Lock()
        self._next_sequence = 1
        self._offered = 0
        self._accepted = 0
        self._observed = 0
        self._checked = 0
        self._pending: list[int] = []
        self._failure: BaseException | None = None

    def _audit_ports(self) -> bool:
        """Audit the real exported port list for the combinational-only contract."""
        names = exported_port_names(self.dut)
        if names is None:
            return False
        if set(names) != set(PORT_NAMES):
            return False
        lowered = [name.lower() for name in names]
        forbidden = ("clk", "clock", "rst", "reset", "ready")
        return not any(token in name for name in lowered for token in forbidden)

    async def __aenter__(self) -> "DCacheEccDetect160Env":
        if self.execution is not None:
            raise RuntimeError("environment Execution is already active")
        self.backend = XCommClockBackend(self.dut.GetXClock())
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        await self.execution.__aenter__()
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        errors: list[BaseException] = []
        # pytest-asyncio does not throw body exceptions into an async generator
        # fixture; track a failed transact so finish cannot mask the primary
        # failure with a secondary balance error during teardown.
        if exc_type is None and self._failure is None:
            try:
                await self.finish()
            except BaseException as error:
                errors.append(error)
        execution = self.execution
        self.execution = None
        try:
            if execution is not None:
                await execution.__aexit__(
                    exc_type,
                    exc if exc_type is not None else (errors[0] if errors else None),
                    traceback if exc_type is not None else None,
                )
        except BaseException as error:
            errors.append(error)
        finally:
            backend = self.backend
            self.backend = None
            if backend is not None:
                try:
                    backend.close()
                except BaseException as error:
                    errors.append(error)
            if self._owns_dut:
                self.dut.Finish()
        if exc_type is not None:
            return
        if errors:
            raise errors[0]

    async def offer(self, request: EccRequest) -> EccEvaluation:
        """Emit one request and return its accepted combinational evaluation.

        Emission validates the transaction type, records the offered/pending
        obligation and drives io_valid/io_encoded. Acceptance is the single
        CombStable evaluation event returned by the sole driver; this method
        neither consumes nor compares the response yet.
        """
        if not isinstance(request, EccRequest):
            raise TypeError(
                f"env.offer requires EccRequest, got {type(request).__name__}"
            )
        if self.execution is None or self.execution.reactor is None:
            raise RuntimeError("env.offer requires an active Execution")
        async with self._lock:
            return await self._offer_locked(request)

    async def _offer_locked(self, request: EccRequest) -> EccEvaluation:
        sequence = self._next_sequence
        self._next_sequence += 1
        self._offered += 1
        self._pending.append(sequence)
        try:
            evaluation_event = await self.driver.send(request)
        except BaseException as error:
            if self._failure is None:
                self._failure = error
            raise
        self._accepted += 1
        return EccEvaluation(
            sequence=sequence,
            request=request,
            evaluation_event=evaluation_event,
        )

    async def receive(self, evaluation: EccEvaluation) -> EccTransactionResult:
        """Capture, compare and settle the response for one accepted evaluation.

        The response is the same-evaluation five-port snapshot from the
        monitor. It must share the evaluation tick, match the emitted input on
        io_valid/io_encoded, and all three outputs are compared with the
        independent candidate oracle. Coverage consumes the same snapshot
        before the pending obligation is removed.
        """
        if not isinstance(evaluation, EccEvaluation):
            raise TypeError(
                "env.receive requires EccEvaluation, "
                f"got {type(evaluation).__name__}"
            )
        if self.execution is None or self.execution.reactor is None:
            raise RuntimeError("env.receive requires an active Execution")
        async with self._lock:
            return await self._receive_locked(evaluation)

    async def _receive_locked(self, evaluation: EccEvaluation) -> EccTransactionResult:
        sequence = evaluation.sequence
        if not self._pending or self._pending[0] != sequence:
            expected = self._pending[:1]
            raise EnvironmentProtocolError(
                "receive must settle the oldest outstanding request "
                f"{expected}, got sequence {sequence}"
            )
        try:
            transfer = await self.monitor.recv()
            observation: EccPortSnapshot = transfer.value
            self._observed += 1
            self._check_event_pairing(evaluation.evaluation_event, transfer.event)

            request = evaluation.request
            self.checker.check_emitted_input(request=request, observation=observation)
            expected = predict_response(request.valid, request.encoded)
            actual = EccResponse(
                observation.error_mask,
                observation.correctable,
                observation.uncorrectable,
            )
            self.checker.check(expected=expected, actual=actual)

            self.coverage.sample(
                CoverageSnapshot(
                    valid=observation.valid,
                    encoded=observation.encoded,
                    error_mask=observation.error_mask,
                    correctable=observation.correctable,
                    uncorrectable=observation.uncorrectable,
                    error_vector=request.error_vector,
                    port_audit_ok=self.port_audit_ok,
                )
            )

            self._checked += 1
            self._pending.remove(sequence)
            return EccTransactionResult(
                sequence=sequence,
                request=request,
                observation=observation,
                expected=expected,
                actual=actual,
            )
        except BaseException as error:
            if self._failure is None:
                self._failure = error
            raise

    async def transact(self, request: EccRequest) -> EccTransactionResult:
        """Offer one legal request and receive/compare/settle it atomically."""
        if not isinstance(request, EccRequest):
            raise TypeError(
                f"env.transact requires EccRequest, got {type(request).__name__}"
            )
        if self.execution is None or self.execution.reactor is None:
            raise RuntimeError("env.transact requires an active Execution")
        async with self._lock:
            evaluation = await self._offer_locked(request)
            return await self._receive_locked(evaluation)

    def _check_event_pairing(self, evaluation_event: Any, sample_event: Any) -> None:
        if evaluation_event is None or sample_event is None:
            raise EnvironmentProtocolError("missing CombStable evaluation or sample event")
        phase = getattr(evaluation_event, "phase", None)
        if phase is not None and phase is not XPhase.COMB_STABLE:
            raise EnvironmentProtocolError(
                f"evaluation event phase must be COMB_STABLE, got {phase!r}"
            )
        kind = getattr(evaluation_event, "kind", None)
        if kind is not None and kind is not XEventKind.COMB_STABLE:
            raise EnvironmentProtocolError(
                f"evaluation event kind must be COMB_STABLE, got {kind!r}"
            )
        if getattr(evaluation_event, "tick", None) != getattr(sample_event, "tick", None):
            raise EnvironmentProtocolError(
                "driver evaluation event and monitor sample event come from "
                f"different ticks: {getattr(evaluation_event, 'tick', None)} vs "
                f"{getattr(sample_event, 'tick', None)}"
            )

    def counts(self) -> dict[str, int]:
        return {
            "offered": self._offered,
            "accepted": self._accepted,
            "observed": self._observed,
            "checked": self._checked,
            "pending": len(self._pending),
        }

    async def finish(self) -> dict[str, int]:
        """Verify one-response-per-request conservation without driving or resetting."""
        counts = self.counts()
        if self._pending or not (
            counts["offered"]
            == counts["accepted"]
            == counts["observed"]
            == counts["checked"]
        ):
            raise AssertionError(
                "outstanding combinational obligations remain: "
                f"counts={counts}, pending={list(self._pending)}"
            )
        status = self.checker.status
        if status.failed:
            raise AssertionError(
                f"scoreboard recorded {status.failed} comparison failure(s)"
            )
        return counts


def create_env(dut: Any = None, *, ownership: PortOwnership | None = None) -> DCacheEccDetect160Env:
    """Construct the transactional environment for the real DUT."""
    return DCacheEccDetect160Env(dut, ownership=ownership)


__all__ = [
    "DCacheEccDetect160Env",
    "EccEvaluation",
    "EccTransactionResult",
    "EnvironmentProtocolError",
    "create_env",
]
