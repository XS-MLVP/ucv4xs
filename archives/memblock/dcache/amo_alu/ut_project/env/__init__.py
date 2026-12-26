"""AMOALU environment package.

This module is the declared environment entry point for the AMOALU Toffee UT
project.  It binds the interaction layer to the real native AMOALU DUT and
re-exports the port Bundle contract from `env.bundle`.

AMOALU is a purely combinational byte-masked ALU with ports
`io_mask[7:0]`, `io_cmd[4:0]`, `io_lhs[63:0]`, `io_rhs[63:0]` and
`io_out[63:0]`; there is no clock, reset, valid/ready handshake, backpressure
or state.  The environment owns one Toffee `Execution` with an
`XCommClockBackend` on the real native `XClock`, one `AmoaluInputDriver`,
one `AmoaluOutputMonitor` sampling at `COMB_STABLE`, one `AmoaluAgent`,
and one direct-mode `AmoaluChecker`.  The Execution pump is the only
advancement owner; the environment never calls `Step()` and never resets or
fabricates responses during `finish()`.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any, Mapping

from toffee import Execution, XCommClockBackend

from dut.AMOALU import DUTAMOALU

from .agent import AmoaluAgent
from .bundle import (
    AMOALU_ALL_PORTS,
    AMOALU_INPUT_PORTS,
    AMOALU_OUTPUT_PORTS,
    AMOALU_PORT_SPECS,
    AMOALU_PORT_SPEC_BY_NAME,
    AMOALU_UNEXPORTED_FIELDS,
    AmoaluBundle,
    BundleBindingError,
    DirectionMismatchError,
    MissingPortError,
    PortOwnership,
    PortOwnershipError,
    PortSpec,
    WidthMismatchError,
    port_schema,
    validate_dut_ports,
)
from .driver import AmoaluInputDriver
from .monitor import AmoaluOutputMonitor
from checker import AmoaluChecker, AmoaluCheckResult
from transactions import (
    AmoaluExchange,
    AmoaluObservation,
    AmoaluOffer,
    AmoaluRequest,
)

_PROJECT_COVERAGE_MODULE = "amoalu_coverage_model"


def _load_project_coverage():
    """Load the project `coverage.py` explicitly (avoid third-party shadowing)."""

    module = sys.modules.get(_PROJECT_COVERAGE_MODULE)
    if module is not None:
        return module
    path = Path(__file__).resolve().parents[1] / "coverage.py"
    spec = importlib.util.spec_from_file_location(_PROJECT_COVERAGE_MODULE, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load project coverage module from {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[_PROJECT_COVERAGE_MODULE] = module
    spec.loader.exec_module(module)
    return module


class AmoaluEnv:
    """Combinational transaction environment bound to one real AMOALU DUT.

    One `Execution` owns the driver, monitor and agent.  `transact()`
    applies one input vector, waits for the COMB_STABLE evaluation, receives
    the same-phase five-port snapshot from the single monitor consumer,
    compares it with the independent candidate expected value, and samples the
    formal functional coverage groups only after that comparison succeeds.
    `finish()` verifies transaction conservation without resetting the DUT or
    generating missing observations.
    """

    def __init__(
        self,
        dut: DUTAMOALU,
        *,
        coverage_groups: Mapping[str, Any] | None = None,
        coverage_capture: bool = True,
    ) -> None:
        if not isinstance(dut, DUTAMOALU):
            raise TypeError("AmoaluEnv requires a real DUTAMOALU native instance")
        self._dut = dut
        self.bundle = AmoaluBundle.bind_dut(dut)
        self.driver = AmoaluInputDriver(self.bundle)
        self.monitor = AmoaluOutputMonitor(self.bundle)
        self.agent = AmoaluAgent(driver=self.driver, monitor=self.monitor)
        self.checker = AmoaluChecker()
        self.backend = XCommClockBackend(dut.GetXClock())
        self.execution = Execution(self.backend, agents=[self.agent])
        self._coverage = _load_project_coverage()
        if coverage_groups is None:
            coverage_groups = self._coverage.instantiate_amoalu_groups(
                capture=coverage_capture
            )
        self.coverage_groups = coverage_groups
        self._entered = False
        self._exited = False
        self._offered = 0
        self._drive_completed = 0
        self._observed = 0
        self._checked = 0
        self._sampled = 0

    @property
    def dut(self) -> DUTAMOALU:
        return self._dut

    @property
    def pending(self) -> int:
        return self._offered - self._observed

    async def __aenter__(self) -> "AmoaluEnv":
        if self._entered:
            raise RuntimeError("AmoaluEnv execution is already entered")
        if self._exited:
            raise RuntimeError("AmoaluEnv execution is closed")
        await self.execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        try:
            await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._entered = False
            self._exited = True

    def _require_active(self) -> None:
        if not self._entered or self.execution.reactor is None:
            raise RuntimeError("AmoaluEnv requires its active Execution context")

    async def reset(self) -> None:
        """Establish a fresh combinational test start without touching state.

        AMOALU has no reset port and no state; a new fixture already starts a
        fresh native DUT.  Reset therefore only verifies that no obligation is
        outstanding and does not drive, step or reset the DUT.
        """

        self._require_active()
        if self.pending or self.monitor.pending_count:
            raise RuntimeError(
                "cannot reset with outstanding AMOALU observations: "
                f"pending={self.pending}, monitor_pending={self.monitor.pending_count}"
            )

    def _sample_observation(self, observation: AmoaluObservation) -> None:
        self._coverage.sample_amoalu_transaction(
            self.coverage_groups,
            observation.as_port_mapping(),
            compared=True,
            metadata={
                "tick": observation.tick,
                "phase": str(observation.phase),
                "kind": str(observation.kind),
            },
        )

    async def offer(self, request: AmoaluRequest) -> AmoaluOffer:
        """Emit one request and await its combinational acceptance.

        Emission applies the complete input vector through the driver/Bundle;
        acceptance is the COMB_STABLE event returned by the driver for the
        same combinational phase.  No clock wait or handshake is invented.
        This step does not consume the response or run the checker.
        """

        self._require_active()
        if not isinstance(request, AmoaluRequest):
            raise TypeError("offer requires an AmoaluRequest")
        self._offered += 1
        offer = await self.agent.offer(request)
        self._drive_completed += 1
        return offer

    async def respond(self, offer: AmoaluOffer | None = None) -> AmoaluObservation:
        """Receive the same-phase response snapshot from the single monitor."""

        self._require_active()
        if offer is not None and not isinstance(offer, AmoaluOffer):
            raise TypeError("respond offer must be an AmoaluOffer or None")
        observation = await self.agent.response()
        self._observed += 1
        return observation

    def complete(
        self,
        request: AmoaluRequest,
        observation: AmoaluObservation,
        *,
        expected_out: int | None = None,
    ) -> AmoaluCheckResult:
        """Compare the response with independent expected and sample coverage.

        `expected_out` may carry a fixed hand-computed answer; otherwise the
        candidate oracle is used.  Completion is only recorded after the
        comparison succeeds, and `finish()` later verifies conservation.
        """

        self._require_active()
        result = self.checker.check(
            request, observation, expected_out=expected_out
        )
        self._checked += 1
        self._sample_observation(observation)
        self._sampled += 1
        return result

    async def transact(self, request: AmoaluRequest) -> AmoaluObservation:
        """Apply one request, check the same-phase snapshot, then sample coverage."""

        self._require_active()
        if not isinstance(request, AmoaluRequest):
            raise TypeError("transact requires an AmoaluRequest")
        offer = await self.offer(request)
        observation = await self.respond(offer)
        self.complete(offer.request, observation)
        return observation

    async def exchange(self, request: AmoaluRequest) -> AmoaluExchange:
        """Run one transaction and return its structured lifecycle record."""

        self._require_active()
        if not isinstance(request, AmoaluRequest):
            raise TypeError("exchange requires an AmoaluRequest")
        offer = await self.offer(request)
        observation = await self.respond(offer)
        result = self.complete(offer.request, observation)
        return AmoaluExchange(
            offer=offer,
            observation=observation,
            checked=True,
            expected_out=result.expected_out,
            actual_out=result.actual_out,
        )

    async def apply(self, request: AmoaluRequest) -> AmoaluObservation:
        """Alias for `transact` used by transaction-level tests."""

        return await self.transact(request)

    async def evaluate(
        self, *, mask: int, cmd: int, lhs: int, rhs: int
    ) -> AmoaluObservation:
        """Convenience wrapper building an AmoaluRequest and transacting it."""

        return await self.transact(
            AmoaluRequest(mask=mask, cmd=cmd, lhs=lhs, rhs=rhs)
        )

    async def finish(
        self,
        *,
        timeout_cycles: int | None = None,
        observe_cycles: int = 0,
    ) -> dict[str, Any]:
        """Verify transaction conservation; never reset or fabricate responses.

        AMOALU has no clock, so `timeout_cycles` and `observe_cycles` are
        accepted for API uniformity only and do not advance the DUT.  Every
        offered request must have completed its COMB_STABLE drive, been
        observed once from the single monitor consumer, passed the checker,
        and been sampled once; no extra observation may remain pending.
        """

        self._require_active()
        if timeout_cycles is not None and timeout_cycles < 0:
            raise ValueError("timeout_cycles must be non-negative")
        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        status = self.checker.status
        issues: list[str] = []
        if self.pending != 0:
            issues.append(f"pending observations={self.pending}")
        if self._drive_completed != self._offered:
            issues.append(
                f"drive completions={self._drive_completed} offered={self._offered}"
            )
        if self._observed != self._offered:
            issues.append(
                f"observed={self._observed} offered={self._offered}"
            )
        if self._checked != self._observed:
            issues.append(
                f"checked={self._checked} observed={self._observed}"
            )
        if self._sampled != self._checked:
            issues.append(f"sampled={self._sampled} checked={self._checked}")
        if self.monitor.pending_count != 0:
            issues.append(
                f"unconsumed monitor observations={self.monitor.pending_count}"
            )
        if self.monitor.captured != self._observed:
            issues.append(
                f"monitor captured={self.monitor.captured} observed={self._observed}"
            )
        if status.checked != self._checked or status.failed != 0:
            issues.append(
                f"scoreboard checked={status.checked} failed={status.failed}"
            )
        if status.passed != self._checked or status.pending != 0:
            issues.append(
                f"scoreboard passed={status.passed} pending={status.pending}"
            )
        if issues:
            raise AssertionError(
                "AMOALU transaction conservation failed: " + "; ".join(issues)
            )
        return {
            "offered": self._offered,
            "drive_completed": self._drive_completed,
            "observed": self._observed,
            "checked": self._checked,
            "sampled": self._sampled,
            "pending": self.pending,
        }


__all__ = [
    "AMOALU_ALL_PORTS",
    "AMOALU_INPUT_PORTS",
    "AMOALU_OUTPUT_PORTS",
    "AMOALU_PORT_SPECS",
    "AMOALU_PORT_SPEC_BY_NAME",
    "AMOALU_UNEXPORTED_FIELDS",
    "AMOALUEnv",
    "AmoaluAgent",
    "AmoaluBundle",
    "AmoaluCheckResult",
    "AmoaluChecker",
    "AmoaluExchange",
    "AmoaluInputDriver",
    "AmoaluObservation",
    "AmoaluOffer",
    "AmoaluOutputMonitor",
    "AmoaluRequest",
    "BundleBindingError",
    "DirectionMismatchError",
    "MissingPortError",
    "PortOwnership",
    "PortOwnershipError",
    "PortSpec",
    "WidthMismatchError",
    "port_schema",
    "validate_dut_ports",
];
