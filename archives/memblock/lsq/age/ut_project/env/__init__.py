"""AgeDetector_36 verification environment package.

Owns the typed public-port Bundle, single input driver ownership, passive
DriveStable/RisingEdge SamplingMonitors, independent ordered-arrival checker and
manual functional-coverage consumption path.  The root `conftest.py` registers
the single `env` fixture that enters one Execution per test.

The environment exposes an explicit transaction lifecycle:

1. `launch(request)` validates the legal input domain before any pin moves,
   drives the held input levels after FallingEdge and stops at DriveStable.
2. `accept(transaction)` waits for the rising clock edge that samples the held
   levels.  The DUT has no upstream ready/valid acceptance signal; acceptance
   is that single-cycle sampling event.
3. `observe(transaction)` consumes the DriveStable pre-edge and RisingEdge
   post-edge snapshots and compares them with the independent arrival-order
   model; stale-ready post-edge snapshots remain documented out-of-domain.
4. `complete(transaction)` verifies that the compared phases are settled and
   clears the outstanding obligation.  `finish()` refuses to finish while a
   transaction is outstanding.

`apply()`/`transact()` compose the four steps for ordinary test code.  Tests
use these environment methods only; they never write physical pins or call
Step inside the Execution.
"""

from __future__ import annotations

from typing import Any, Iterable, Optional, Tuple

from toffee import Execution, RisingEdge, XCommClockBackend

from checker import AgeChecker
from coverage import AgeCoverage, BeatObservation, create_coverage
from transactions import (
    BeatRequest,
    BeatTransaction,
    FacilityError,
    IllegalStimulusError,
    TransactionPhase,
)

from .bundle import (
    BoundAgeDetectorPorts,
    BundleBindingError,
    INPUT_OWNER_FIELDS,
    INTERFACE_ROLES,
    OUTPUT_FIELDS,
    PORT_SPECS,
    PORT_SPECS_BY_NAME,
    PortOwnership,
    PortSpec,
    build_bundle,
    validate_port_schema,
)
from .driver import DRIVER_FIELDS, AgeDetectorDriver
from .monitor import create_sampling_monitors


class AgeDetectorEnv:
    """Transaction-level environment around the real native AgeDetector_36 DUT."""

    def __init__(
        self,
        dut: Any,
        *,
        coverage: Optional[AgeCoverage] = None,
        scenario: str = "",
    ) -> None:
        self.dut = dut
        self.scenario = scenario
        self.ports = BoundAgeDetectorPorts(dut)
        self.coverage = coverage if coverage is not None else create_coverage("agedetector36")
        self.checker = AgeChecker(self.coverage)
        self.backend = XCommClockBackend(dut.GetXClock())
        self.driver = AgeDetectorDriver(self.ports, dut.clock)
        self.pre_monitor, self.post_monitor = create_sampling_monitors(
            self.ports, dut.clock
        )
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.pre_monitor, self.post_monitor],
        )
        self._entered = False
        self._active: Optional[BeatTransaction] = None
        self.offered_beats = 0
        self.launched_beats = 0
        self.accepted_beats = 0
        self.observed_beats = 0
        self.completed_beats = 0
        self.failed_beats = 0
        self.rejected_requests = 0
        self.cancelled_lifecycles = 0

    async def __aenter__(self) -> "AgeDetectorEnv":
        if self._entered:
            raise RuntimeError("AgeDetectorEnv is already entered")
        await self.execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any):
        self._entered = False
        return await self.execution.__aexit__(exc_type, exc, traceback)

    def _require_entered(self) -> None:
        if not self._entered:
            raise RuntimeError("AgeDetectorEnv must be entered before using its API")

    @property
    def active_transaction(self) -> Optional[BeatTransaction]:
        """The single in-flight transaction, if any."""
        return self._active

    @property
    def outstanding(self) -> int:
        """Number of launched transactions not yet completed."""
        return 1 if self._active is not None else 0

    def _resolve_active(self, transaction: Optional[BeatTransaction]) -> BeatTransaction:
        self._require_entered()
        if self._active is None:
            raise FacilityError("no active transaction; call launch() first")
        if transaction is not None and transaction is not self._active:
            raise FacilityError(
                "supplied transaction is not the environment's active transaction"
            )
        return self._active

    async def launch(
        self,
        request: BeatRequest,
        *,
        scenario: Optional[str] = None,
    ) -> BeatTransaction:
        """Validate and drive one beat, stopping at DriveStable before the edge."""
        self._require_entered()
        if self._active is not None:
            raise FacilityError(
                f"transaction already active in phase {self._active.phase.value}; "
                "complete it before launching another beat"
            )
        if not isinstance(request, BeatRequest):
            self.rejected_requests += 1
            raise IllegalStimulusError(
                f"launch requires a BeatRequest, got {type(request).__name__}"
            )
        # Reject illegal input-domain beats before any pin is driven.
        try:
            self.checker.model.validate_request(request)
        except IllegalStimulusError:
            self.rejected_requests += 1
            raise
        scenario_name = self.scenario if scenario is None else scenario
        txn = BeatTransaction(request=request, scenario=scenario_name)
        self.offered_beats += 1
        try:
            await self.driver.send(request)
            pre_transfer = await self.pre_monitor.recv()
        except BaseException as exc:
            txn.phase = TransactionPhase.FAILED
            txn.error = f"{type(exc).__name__}: {exc}"
            self.failed_beats += 1
            raise
        txn.pre_snapshot = pre_transfer.value
        txn.phase = TransactionPhase.LAUNCHED
        self.launched_beats += 1
        self._active = txn
        return txn

    async def accept(self, transaction: Optional[BeatTransaction] = None) -> BeatTransaction:
        """Sample the held levels at the rising edge (the DUT's accept event)."""
        txn = self._resolve_active(transaction)
        if txn.phase is not TransactionPhase.LAUNCHED:
            raise FacilityError(
                f"cannot accept transaction in phase {txn.phase.value}; expected launched"
            )
        try:
            await RisingEdge(self.dut.clock)
        except BaseException as exc:
            txn.phase = TransactionPhase.FAILED
            txn.error = f"{type(exc).__name__}: {exc}"
            self.failed_beats += 1
            self._active = None
            raise
        txn.phase = TransactionPhase.ACCEPTED
        self.accepted_beats += 1
        return txn

    async def observe(
        self, transaction: Optional[BeatTransaction] = None
    ) -> BeatObservation:
        """Compare pre/post public outputs with the independent arrival model."""
        txn = self._resolve_active(transaction)
        if txn.phase is not TransactionPhase.ACCEPTED:
            raise FacilityError(
                f"cannot observe transaction in phase {txn.phase.value}; expected accepted"
            )
        try:
            post_transfer = await self.post_monitor.recv()
            txn.post_snapshot = post_transfer.value
            obs = self.checker.observe(
                txn.request,
                txn.pre_snapshot,
                txn.post_snapshot,
                scenario=txn.scenario,
            )
        except BaseException as exc:
            txn.phase = TransactionPhase.FAILED
            txn.error = f"{type(exc).__name__}: {exc}"
            self.failed_beats += 1
            self._active = None
            raise
        txn.observation = obs
        txn.phase = TransactionPhase.OBSERVED
        self.observed_beats += 1
        if txn.request.reset:
            # Reset cancels old lifecycle obligations; reset-time zero output
            # alone does not prove any old entry, so count cancellations only.
            self.cancelled_lifecycles += len(obs.pre_order)
        return obs

    async def complete(
        self, transaction: Optional[BeatTransaction] = None
    ) -> BeatTransaction:
        """Settle compared phases and clear the outstanding transaction."""
        txn = self._resolve_active(transaction)
        if txn.phase is not TransactionPhase.OBSERVED or txn.observation is None:
            raise FacilityError(
                f"cannot complete transaction in phase {txn.phase.value}; expected observed"
            )
        obs = txn.observation
        if not obs.pre_compared:
            raise FacilityError("transaction observation has no compared pre-edge phase")
        if obs.post_legal and not obs.post_compared:
            raise FacilityError("legal post-edge phase was not compared")
        txn.phase = TransactionPhase.COMPLETED
        self.completed_beats += 1
        self._active = None
        return txn

    async def transact(
        self,
        request: BeatRequest,
        *,
        scenario: Optional[str] = None,
    ) -> BeatTransaction:
        """Run launch -> accept -> observe -> complete for one beat."""
        txn = await self.launch(request, scenario=scenario)
        await self.accept(txn)
        await self.observe(txn)
        await self.complete(txn)
        return txn

    async def apply(
        self,
        request: BeatRequest,
        *,
        scenario: Optional[str] = None,
    ) -> BeatObservation:
        """Drive one legal beat, sample pre/post and compare with the oracle."""
        txn = await self.transact(request, scenario=scenario)
        return txn.observation

    async def apply_many(
        self,
        requests: Iterable[BeatRequest],
        *,
        scenario: Optional[str] = None,
    ) -> Tuple[BeatObservation, ...]:
        results = []
        for request in requests:
            results.append(await self.apply(request, scenario=scenario))
        return tuple(results)

    async def reset(self, *, scenario: Optional[str] = None):
        """Apply one legal reset beat followed by one release beat."""
        reset_obs = await self.apply(BeatRequest.reset_beat(), scenario=scenario)
        release_obs = await self.apply(BeatRequest.idle(), scenario=scenario)
        return reset_obs, release_obs

    async def idle(self, ready: int = 0, *, scenario: Optional[str] = None):
        """Apply one legal idle beat with the supplied ready subset."""
        return await self.apply(BeatRequest.idle(ready=ready), scenario=scenario)

    def summary(self) -> dict:
        data = self.checker.summary()
        data.update(
            {
                "offered_beats": self.offered_beats,
                "launched_beats": self.launched_beats,
                "accepted_beats": self.accepted_beats,
                "observed_beats": self.observed_beats,
                "completed_beats": self.completed_beats,
                "failed_beats": self.failed_beats,
                "rejected_requests": self.rejected_requests,
                "cancelled_lifecycles": self.cancelled_lifecycles,
                "outstanding": self.outstanding,
                "active_phase": (
                    self._active.phase.value if self._active is not None else None
                ),
                "conservation_ok": (
                    self.outstanding == 0
                    and self.failed_beats == 0
                    and self.completed_beats == self.offered_beats
                ),
            }
        )
        return data

    async def finish(self) -> dict:
        """Return conservation summary; refuse to finish with outstanding beats."""
        self._require_entered()
        if self._active is not None:
            raise FacilityError(
                f"outstanding transaction in phase {self._active.phase.value}; "
                "complete it before finish()"
            )
        return self.summary()


__all__ = [
    "AgeDetectorEnv",
    "BeatRequest",
    "BeatTransaction",
    "BoundAgeDetectorPorts",
    "BundleBindingError",
    "DRIVER_FIELDS",
    "FacilityError",
    "IllegalStimulusError",
    "INPUT_OWNER_FIELDS",
    "INTERFACE_ROLES",
    "OUTPUT_FIELDS",
    "PORT_SPECS",
    "PORT_SPECS_BY_NAME",
    "PortOwnership",
    "PortSpec",
    "TransactionPhase",
    "build_bundle",
    "validate_port_schema",
]
