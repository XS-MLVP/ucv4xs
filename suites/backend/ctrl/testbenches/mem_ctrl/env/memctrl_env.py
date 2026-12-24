"""Root MemCtrl transaction environment.

One native DUT is bound once.  The environment owns:

* the single clock advancer: one Toffee `Execution` over
  `XCommClockBackend(dut.GetXClock())`;
* one `MemCtrlDriver` that writes the complete 88-pin input image and awaits
  the edge that samples it;
* one `MemCtrlMonitor` that captures all 153 pins on that rising edge into an
  immutable snapshot;
* one consumer path: the `MemCtrlChecker` and the coverage sampler run on the
  same snapshot, so no second reader can steal an observation;
* the instantiated formal coverage groups passed to the same `Execution`.

There is no `Step` call and no second stepping path anywhere in this module.
`finish()` only verifies recorded samples; it never resets the DUT, injects a
response or advances the clock.

Reuse vs. custom: Toffee provides `SyncDriver`, `SamplingMonitor`,
`Scoreboard` (inside the checker) and `Execution`/`XCommClockBackend`.
MemCtrl has no ready/valid handshake and its inputs are 88 heterogeneous pins,
so only the protocol-specific encode/snapshot/contract layers are custom.
"""

from __future__ import annotations

from typing import Any, Optional, Tuple

from toffee import XCommClockBackend

from suites.backend.ctrl.testbenches.mem_ctrl.coverage import (
    coverage_execution,
    instantiate_formal_groups,
    sample_group_snapshot,
    sampling_plan,
)

from .api import MemCtrlApiMixin
from .bundle import MemCtrlBundle, PortOwnership, output_specs, validate_export
from .checker import CSR_FIELDS, CheckerStatus, MemCtrlChecker
from .driver import DRIVER_OWNED_NAMES, MemCtrlDriver
from .monitor import MemCtrlMonitor
from .transactions import CsrConfig, MemCtrlDrive, MemCtrlSnapshot

_INIT_FLAG = "_memctrl_clock_initialized"


def _ensure_dut_clock(dut: object) -> bool:
    """Bind the generated clock generator to its real pin exactly once.

    The generated wrapper needs `InitClock("clock")` before `xclock` toggles
    the exported `clock` pin.  Calling it twice would add the same pin twice,
    so a per-instance guard records that it already happened.
    """

    if getattr(dut, _INIT_FLAG, False):
        return False
    dut.InitClock("clock")
    try:
        setattr(dut, _INIT_FLAG, True)
    except Exception:
        # A DUT that refuses extra attributes still must not be re-initialised;
        # record the fact on the environment side below.
        pass
    return True


def _resolve_clock_source(dut: object, xclock: object) -> object:
    """Prefer the real exported clock pin for edge triggers and cycle waits."""

    pin = getattr(dut, "clock", None)
    if pin is not None and callable(getattr(pin, "W", None)):
        return pin
    return xclock


class MemCtrlEnv(MemCtrlApiMixin):
    """Drive real MemCtrl transactions and check same-edge contract samples."""

    def __init__(
        self,
        dut: object,
        *,
        read_latency: int = 1,
        monitor_history: int = 8192,
    ) -> None:
        self.dut = dut
        self.clock_initialized = _ensure_dut_clock(dut)
        if not self.clock_initialized:
            # Only a fresh instance reaches __init__ without the guard, so this
            # branch is defensive: it means the DUT was already initialized by
            # another environment object.
            self.clock_initialized = False

        self.xclock = dut.GetXClock()
        self.clock_source = _resolve_clock_source(dut, self.xclock)

        # The authoritative 153-port binding; a missing/extra/width/direction
        # mismatch raises before any transaction is possible.
        self.bundle = MemCtrlBundle.from_dut(dut)

        # Independent ownership registry: one claimant per exported pin.
        self.ownership = PortOwnership()
        self.ownership.claim("clock_backend", ("clock",))

        self.checker = MemCtrlChecker(read_latency=read_latency)
        self.driver = MemCtrlDriver(dut, clock=self.clock_source)
        self.ownership.claim("memctrl_driver", DRIVER_OWNED_NAMES)

        self.monitor = MemCtrlMonitor(
            dut,
            clock=self.clock_source,
            consumer=self._consume,
            history=monitor_history,
        )
        self.ownership.claim(
            "memctrl_monitor", tuple(spec.name for spec in output_specs())
        )
        self.ownership.assert_complete()

        # One consumer path samples coverage on the same snapshot that is
        # compared.  sampling_plan() lists every formal group with its
        # readiness: memctrl.top_reg is wired now, while the other formal
        # groups stay pending_model until the later model/env stage supplies
        # their independent payload builders.  A pending group emits no bin.
        self.coverage_groups = instantiate_formal_groups()
        self.backend = XCommClockBackend(self.xclock)
        self.execution = coverage_execution(
            self.backend,
            self.coverage_groups,
            drivers=(self.driver,),
            monitors=(self.monitor,),
        )

        self._entered = False
        self._finished = False
        self.coverage_samples = 0
        self.coverage_errors: list[BaseException] = []

        # Formal-group sampling plan: a wired group with a payload builder is
        # sampled on the shared snapshot; a pending_model group is recorded
        # once in coverage_deferred and emits nothing.  Builders start empty
        # because only top_reg (dedicated CSR history) is wired, and no builder
        # may be generated from DUT outputs.
        self.coverage_plan = sampling_plan()
        self.coverage_payload_builders: dict[str, Any] = {}
        self.coverage_deferred: dict[str, str] = {}

        # Coverage classification state (tops-register observable effect only).
        self._last_csr: Optional[Tuple[int, int, int, int]] = None
        self._pending_effect: Optional[str] = None
        self._post_reset_samples = 0

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def __aenter__(self) -> "MemCtrlEnv":
        if self._entered:
            raise RuntimeError("MemCtrlEnv is already entered")
        await self.execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        try:
            if self._entered:
                await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._entered = False

    # ------------------------------------------------------------------
    # Transaction API
    # ------------------------------------------------------------------
    async def send(self, drive: MemCtrlDrive):
        """Drive one complete input image for `drive.cycles` sampling edges."""

        if not self._entered:
            raise RuntimeError("MemCtrlEnv is not entered; use 'async with env'")
        return await self.driver.send(drive)

    async def drive(self, values, *, cycles: int = 1):
        """Convenience wrapper that validates the values through MemCtrlDrive."""

        return await self.send(MemCtrlDrive(values, cycles))

    async def send_csr(self, csr: CsrConfig, *, cycles: int = 1):
        if not isinstance(csr, CsrConfig):
            raise TypeError("send_csr expects a CsrConfig, got %r" % (type(csr),))
        return await self.send(MemCtrlDrive(csr.pins(), cycles))

    async def reset(self, *, cycles: int = 2) -> None:
        """Assert reset for `cycles` edges and release it on one idle edge."""

        if cycles < 1:
            raise ValueError("reset cycles must be positive")
        await self.send(MemCtrlDrive({"reset": 1}, cycles))
        await self.send(MemCtrlDrive({}, 1))

    async def hold(self, *, cycles: int = 1):
        """Advance the single clock with the complete idle input image."""

        if cycles < 1:
            raise ValueError("hold cycles must be positive")
        return await self.send(MemCtrlDrive({}, cycles))

    async def finish(
        self, *, timeout_cycles: int, observe_cycles: int = 0
    ) -> CheckerStatus:
        """Seal the run without stepping, resetting or injecting responses."""

        if self.monitor.consumer_errors:
            raise self.monitor.consumer_errors[0]
        status = self.checker.finish(
            timeout_cycles=timeout_cycles, observe_cycles=observe_cycles
        )
        if self.coverage_errors:
            raise self.coverage_errors[0]
        if self.monitor.observations != self.driver.cycles:
            raise AssertionError(
                "single-advancer invariant broken: %d monitor sample(s) for %d "
                "driven edge(s)"
                % (self.monitor.observations, self.driver.cycles)
            )
        self._finished = True
        return status

    # ------------------------------------------------------------------
    # The one consumer path
    # ------------------------------------------------------------------
    def _consume(self, snapshot: MemCtrlSnapshot) -> None:
        """Compare and sample coverage on exactly the same immutable snapshot."""

        self.checker.observe(snapshot)
        try:
            self._sample_coverage(snapshot)
        except BaseException as error:  # recorded by the monitor, never swallowed
            self.coverage_errors.append(error)
            raise

    def _sample_coverage(self, snapshot: MemCtrlSnapshot) -> None:
        reset = snapshot.pin("reset")
        if reset == 1:
            # A reset-asserted sample is not a defined top-register observation.
            self._last_csr = None
            self._pending_effect = None
            self._post_reset_samples = 0
            return

        self._post_reset_samples += 1
        self._sample_formal_groups(snapshot)

    def _sample_formal_groups(self, snapshot: MemCtrlSnapshot) -> None:
        """Sample only formal groups whose independent model is live.

        The single consumer walks the formal sampling plan instead of a
        hard-coded list.  A group the plan marks pending_model is recorded once
        as deferred and emits no bin: classifying its bins from DUT outputs, or
        from the deliberately partial env/model.py oracle, would fabricate
        coverage.  A wired group is sampled only when its payload builder
        exists; memctrl.top_reg has a dedicated CSR-history method.  The later
        model/env stage flips a pending group by supplying a builder, without
        touching this consumer path.
        """

        for name, readiness in self.coverage_plan.items():
            if readiness["state"] != "wired":
                self.coverage_deferred.setdefault(
                    name, readiness.get("why", "pending_model")
                )
                continue
            if name == "memctrl.top_reg":
                self._sample_top_reg(snapshot)
                continue
            builder = self.coverage_payload_builders.get(name)
            if builder is None:
                self.coverage_deferred.setdefault(name, "no payload builder")
                continue
            payload = builder(snapshot)
            if payload is None:
                continue
            sample_group_snapshot(name, self.coverage_groups[name], payload)
            self.coverage_samples += 1

    def _sample_top_reg(self, snapshot: MemCtrlSnapshot) -> None:
        """Classify the CSR top-register observable effect (unchanged rules)."""

        csr = snapshot.csr()
        current = (
            csr.lvpred_disable,
            csr.no_spec_load,
            csr.storeset_wait_store,
            csr.lvpred_timeout,
        )
        requests_idle = all(
            snapshot.dispatch_req(lane).valid == 0 for lane in range(8)
        )
        all_defined = all(value is not None for value in current)

        # A CSR input change accepted at edge k is registered at the end of
        # that edge, so its observable top_reg effect only appears in the
        # snapshot of edge k+1.  Emit the pending effect now (the effect edge)
        # only when both the change edge and this effect edge were idle.
        if self._pending_effect is not None and requests_idle:
            payload = {
                "delay_class": "registered_1_cycle",
                "field_class": "csr",
                "first_cycle": (
                    "defined_sample"
                    if self._post_reset_samples > 1
                    else "skipped_undefined_first_cycle"
                ),
                "config_effect": self._pending_effect,
            }
            sample_group_snapshot(
                "memctrl.top_reg",
                self.coverage_groups["memctrl.top_reg"],
                payload,
            )
            self.coverage_samples += 1
        self._pending_effect = None

        # Detect a single-field CSR input change accepted on this edge; its
        # registered effect is deferred to the next sample.
        if self._last_csr is not None and all_defined and requests_idle:
            changed = [
                index
                for index in range(4)
                if current[index] != self._last_csr[index]
            ]
            if len(changed) == 1:
                self._pending_effect = CSR_FIELDS[changed[0]]

        self._last_csr = current if all_defined else None

    # ------------------------------------------------------------------
    # Evidence views
    # ------------------------------------------------------------------
    @property
    def last_snapshot(self) -> MemCtrlSnapshot:
        if not self.monitor.history:
            raise RuntimeError("no snapshot has been captured yet")
        return self.monitor.history[-1]

    @property
    def samples(self) -> int:
        return self.monitor.observations

    @property
    def status(self) -> CheckerStatus:
        return self.checker.status


__all__ = ["MemCtrlEnv"]
