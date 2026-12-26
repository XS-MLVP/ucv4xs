"""MissReadyGen transaction environment package.

The environment facade binds the real native MissReadyGen DUT instance and
owns the single Execution that drives and samples its combinational pins:

* :mod:`env.bundle` - validated Toffee Bundle port mapping and unique pin
  ownership (channel 0 has 19 payload fields, channels 1..3 have 12 fields);
* :mod:`env.driver` - the only input-pin driver (AsImmWrite + CombStable);
* :mod:`env.monitor` - SamplingMonitor capturing all output channels at the
  same CombStable evaluation point;
* :class:`MissReadyGenEnv` - transaction-level APIs (`evaluate`/`apply`),
  independent checker wiring, coverage sampling after a passing comparison and
  `finish` completion checks.

There is no clock, reset or handshake state in this DUT; every test creates a
fresh native DUT instance through conftest.py and evaluates complete vectors.

Transaction stages are kept distinct in the API:

* emission - `apply`/`evaluate` accept a validated :class:`StimulusVector`
  (producer valid/payload plus MissQueue query_ready) and the driver writes all
  input pins once before a single `CombStable` evaluation;
* acceptance - not modeled: the combinational DUT has no clock edge, state or
  handshake consumption, so emission never implies an accepted transaction;
* response - `evaluate` returns an :class:`ObservationVector` whose output
  snapshot is captured at the same evaluation point and compared against the
  independent `model.predict` expectation;
* completion - `finish` checks that every captured observation was consumed,
  pin ownership is unique, the traceability ledger is consistent and no
  comparison failed; it never fabricates responses or resets the DUT.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from toffee import Execution, XCommClockBackend

from checker import CheckReport, MissReadyGenChecker, compare_expected_observation
from coverage import CoverageRecorder, traceability_errors
from env.bundle import (
    CHANNEL0_FIELDS,
    CHANNEL1_3_FIELDS,
    CHANNEL_COUNT,
    CHANNEL_FIELDS,
    FIELD_WIDTHS,
    PORT_SPECS,
    PORT_SPECS_BY_NAME,
    ClaimConflictError,
    ChannelPorts,
    DutBinding,
    PayloadShapeError,
    PinClaims,
    PortBindingError,
    PortDirectionError,
    PortSpec,
    PortWidthError,
    bind_dut,
    channel_fields,
    observed_pins,
    producer_pins,
    query_ready_pins,
    validate_dut_ports,
    validate_payload,
)
from env.driver import MissReadyGenInputDriver
from env.monitor import MissReadyGenOutputMonitor
from model import ChannelExpectation, ExpectedVector, predict
from transactions import (
    ChannelObservation,
    ChannelRequest,
    ObservationVector,
    OutputSnapshot,
    StimulusVector,
    make_stimulus,
    minimal_stimulus,
    zero_payload,
)


class EnvironmentStateError(RuntimeError):
    """Raised when a transaction API is used outside its fixture lifecycle."""


@dataclass(frozen=True)
class EnvironmentSummary:
    """Counters recorded by one active environment instance."""

    evaluations: int
    compared_channels: int
    compared_fields: int
    compared_bits: int
    checker_checked: int
    checker_passed: int
    checker_failed: int


class MissReadyGenEnv:
    """Transaction-level environment over one real native MissReadyGen DUT."""

    def __init__(self, dut, *, coverage_capture: bool = True) -> None:
        self.dut = dut
        self.binding: DutBinding = bind_dut(dut)
        self.driver = MissReadyGenInputDriver(self.binding)
        self.monitor = MissReadyGenOutputMonitor(self.binding)
        self.checker = MissReadyGenChecker()
        self.coverage = CoverageRecorder(capture=coverage_capture)
        self._execution: Execution | None = None
        self._lock: asyncio.Lock | None = None
        self._last_event = None
        self.evaluations = 0
        self.compared_channels = 0
        self.compared_fields = 0
        self.compared_bits = 0

    async def __aenter__(self) -> "MissReadyGenEnv":
        if self._execution is not None:
            raise EnvironmentStateError("environment is already active")
        backend = XCommClockBackend(self.dut.GetXClock())
        execution = Execution(
            backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        try:
            await execution.__aenter__()
        except BaseException:
            self.binding.claims.release(self.driver)
            self.binding.claims.release(self.monitor)
            raise
        self._execution = execution
        self._lock = asyncio.Lock()
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        execution = self._execution
        self._execution = None
        self._lock = None
        try:
            if execution is not None:
                await execution.__aexit__(exc_type, exc, traceback)
        finally:
            self.binding.claims.release(self.driver)
            self.binding.claims.release(self.monitor)

    def _require_active(self) -> Execution:
        if self._execution is None or self._lock is None:
            raise EnvironmentStateError(
                "environment is not active; use 'async with MissReadyGenEnv(...)'"
            )
        return self._execution

    async def evaluate(
        self,
        stimulus: StimulusVector,
        *,
        sample_coverage: bool = True,
    ) -> ObservationVector:
        """Emit one complete request vector and return its response snapshot.

        Steps: the unique driver writes all input pins with AsImmWrite and
        awaits one CombStable evaluation (request emission); the output
        sampling monitor captures the same evaluation point (response); the
        independent checker compares all channels and fields against
        `model.predict`; coverage is sampled only after that comparison
        passes.  No clock-edge acceptance is inferred.  Completion is checked
        separately by :meth:`finish`.
        """

        self._require_active()
        if not isinstance(stimulus, StimulusVector):
            raise TypeError(
                f"evaluate expects StimulusVector, got {type(stimulus).__name__}"
            )
        async with self._lock:
            event = await self.driver.send(stimulus)
            transfer = await self.monitor.recv()
            snapshot = transfer.value
            if not isinstance(snapshot, OutputSnapshot):
                raise EnvironmentStateError(
                    f"monitor delivered unexpected snapshot type {type(snapshot).__name__}"
                )
            event_tick = int(getattr(event, "tick", snapshot.tick))
            event_delta = int(getattr(event, "delta", snapshot.delta))
            if snapshot.tick != event_tick or snapshot.delta != event_delta:
                raise EnvironmentStateError(
                    "driver completion event and monitor snapshot are not from the "
                    f"same evaluation point: event=({event_tick},{event_delta}), "
                    f"snapshot=({snapshot.tick},{snapshot.delta})"
                )
            observation = ObservationVector(stimulus=stimulus, snapshot=snapshot)
            expected = predict(stimulus)
            report: CheckReport = self.checker.check(observation, expected)
            if sample_coverage:
                self.coverage.sample_verified_vector(observation.as_coverage_snapshot())
            self.evaluations += 1
            self.compared_channels += report.compared_channels
            self.compared_fields += report.compared_fields
            self.compared_bits += report.compared_bits
            self._last_event = event
            return observation

    async def apply(
        self,
        valid: int = 0,
        payloads=None,
        *,
        query_ready: int = 0,
        tag: str = "",
        sample_coverage: bool = True,
    ) -> ObservationVector:
        """Emit a transaction from explicit per-channel payloads.

        This is the stable basic-API entry for tests: validation happens in
        `make_stimulus` before any pin write, and the returned observation is
        the response at the same evaluation point (no acceptance stage).
        """

        stimulus = make_stimulus(
            valid=valid,
            payloads=payloads,
            query_ready=query_ready,
            tag=tag,
        )
        return await self.evaluate(stimulus, sample_coverage=sample_coverage)

    async def finish(self) -> EnvironmentSummary:
        """Check completion obligations without inventing responses or resets.

        This is the completion stage, separate from emission and response:
        all pending captured observations must already be consumed, every
        exported pin must still have exactly one owner, and the coverage
        traceability ledger must be consistent.  No DUT state is flushed,
        reset or zero-filled here.
        """

        self._require_active()
        pending = self.monitor.pending()
        if pending:
            raise EnvironmentStateError(
                f"finish with {pending} unconsumed monitor observation(s); "
                "every captured evaluation must be consumed exactly once"
            )
        self.binding.claims.verify_complete_ownership()
        ledger_errors = traceability_errors()
        if ledger_errors:
            raise EnvironmentStateError(
                "coverage traceability ledger is inconsistent: "
                + "; ".join(ledger_errors)
            )
        if self.checker.failed:
            raise EnvironmentStateError(
                f"finish after {self.checker.failed} failed comparison(s); "
                "failures must be attributed instead of cleared"
            )
        return self.summary()

    def summary(self) -> EnvironmentSummary:
        return EnvironmentSummary(
            evaluations=self.evaluations,
            compared_channels=self.compared_channels,
            compared_fields=self.compared_fields,
            compared_bits=self.compared_bits,
            checker_checked=self.checker.checked,
            checker_passed=self.checker.passed,
            checker_failed=self.checker.failed,
        )


__all__ = [
    "CHANNEL0_FIELDS",
    "CHANNEL1_3_FIELDS",
    "CHANNEL_COUNT",
    "CHANNEL_FIELDS",
    "FIELD_WIDTHS",
    "PORT_SPECS",
    "PORT_SPECS_BY_NAME",
    "ChannelExpectation",
    "ChannelObservation",
    "ChannelPorts",
    "ChannelRequest",
    "CheckReport",
    "ClaimConflictError",
    "DutBinding",
    "EnvironmentStateError",
    "EnvironmentSummary",
    "ExpectedVector",
    "MissReadyGenChecker",
    "MissReadyGenEnv",
    "MissReadyGenInputDriver",
    "MissReadyGenOutputMonitor",
    "ObservationVector",
    "OutputSnapshot",
    "PayloadShapeError",
    "PinClaims",
    "PortBindingError",
    "PortDirectionError",
    "PortSpec",
    "PortWidthError",
    "StimulusVector",
    "bind_dut",
    "channel_fields",
    "compare_expected_observation",
    "make_stimulus",
    "minimal_stimulus",
    "observed_pins",
    "predict",
    "producer_pins",
    "query_ready_pins",
    "validate_dut_ports",
    "validate_payload",
    "zero_payload",
]
