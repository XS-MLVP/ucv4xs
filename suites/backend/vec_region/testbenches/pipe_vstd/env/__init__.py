"""Transaction environment for the IssuePipeVstd native DUT.

Ownership / lifecycle:

* one ``XCommClockBackend(dut.GetXClock())`` and one ``Execution`` are the sole
  clock advancer; the env never calls ``dut.Step`` directly while the Execution
  is active;
* one ``InputDriver`` owns every input transaction leaf (bundle port map);
* ``EdgeMonitor`` samples all output bundles immutably at each awaited posedge;
* ``ReferenceModel`` builds the independent expected ``ex0.uop`` from offered
  requests, and ``IssuePipeChecker`` compares / enforces exactly-once delivery;
* functional coverage groups from ``coverage.py`` are attached to the same
  ``Execution`` so checkpoint/scenario sampling shares the real DUT run.

The DUT has no ready/valid handshake, so ``send`` holds the whole payload for
one sampling edge and then drops ``valid``.
"""

import importlib.util
import pathlib

from toffee import Execution, RisingEdge, XCommClockBackend

from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssuePipeVstd = _ucv_load_dut_class('pipe_vstd')
from suites.backend.vec_region.testbenches.pipe_vstd.env.bundle import build_port_map
from suites.backend.vec_region.testbenches.pipe_vstd.env.driver import InputDriver
from suites.backend.vec_region.testbenches.pipe_vstd.env.monitor import EdgeMonitor
from suites.backend.vec_region.testbenches.pipe_vstd.checker import IssuePipeChecker
from suites.backend.vec_region.testbenches.pipe_vstd.model import ReferenceModel
from suites.backend.vec_region.testbenches.pipe_vstd.transactions import Acceptance, FlushRequest, IssueRequest, IssueStatus

__all__ = ["IssuePipeVstdEnv"]

_COVERAGE_MODULE = None


def _load_coverage_module():
    """Load the project ``coverage.py`` by path (never the third-party package)."""
    global _COVERAGE_MODULE
    if _COVERAGE_MODULE is None:
        root = pathlib.Path(__file__).resolve().parents[1]
        path = root / "coverage.py"
        spec = importlib.util.spec_from_file_location("issuepipe_project_coverage", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _COVERAGE_MODULE = module
    return _COVERAGE_MODULE


class IssuePipeVstdEnv:
    """Own the native DUT and expose transaction-level clock/reset/send/finish."""

    def __init__(self, dut):
        if not isinstance(dut, DUTIssuePipeVstd):
            raise TypeError(
                "IssuePipeVstdEnv requires the native DUTIssuePipeVstd instance, "
                f"got {type(dut).__name__}"
            )
        self.dut = dut
        self.ports = build_port_map(dut)
        self.backend = XCommClockBackend(dut.GetXClock())
        self.coverage_groups = _load_coverage_module().instantiate_groups(dut)
        self.execution = Execution(
            self.backend, coverage=list(self.coverage_groups.values())
        )
        self.driver = InputDriver(self.ports)
        self.monitor = EdgeMonitor(self.ports)
        self.model = ReferenceModel()
        self.checker = IssuePipeChecker(self.model)
        self.cycle = 0
        self.raw_vp_data = 0
        self._pending = None
        self._reset_active = False

    # -- lifecycle ---------------------------------------------------------
    async def __aenter__(self):
        await self.execution.__aenter__()
        try:
            self.driver.claim()
            self.driver.reset_idle()
            await self.reset()
        except BaseException:
            self.driver.release()
            await self.execution.__aexit__(None, None, None)
            raise
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        self.driver.release()
        try:
            await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            self.backend.close()

    # -- clock / reset -----------------------------------------------------
    async def _edge(self, cycles: int = 1) -> None:
        for _ in range(cycles):
            await RisingEdge(self.dut.clock)
            self.cycle += 1
            snapshot = self.monitor.capture()
            self.checker.observe(snapshot)

    async def reset(self, cycles: int = 2) -> None:
        """Async active-high reset followed by one release edge."""
        if self._pending is not None:
            raise RuntimeError("reset called while an emitted request is unsampled")
        if self.model.outstanding:
            raise RuntimeError("reset called with unsettled accepted obligations")
        self.driver.reset_idle()
        self._reset_active = True
        self.dut.reset.value = 1
        await self._edge(cycles)
        self.dut.reset.value = 0
        self._reset_active = False
        await self._edge(1)

    def set_raw_vp_data(self, value: int) -> None:
        """Hold vp.readData at ``value`` (raw operand forwarded to ex0)."""
        self.raw_vp_data = int(value)
        self.driver.set_vp_read_data(self.raw_vp_data)

    def set_writeback_lane(self, channel: str, lane: int, value: int) -> None:
        """Drive one vector writeback lane (``vp_wb_m1``/``vp_wb0``/``vp_wb1``)."""
        self.driver.set_writeback_lane(channel, lane, value)

    # -- cancellation / failure helpers -----------------------------------
    def cancel_pending(self, predicate) -> tuple[int, ...]:
        """Remove independently-matched accepted obligations (flush cancel)."""
        return self.model.cancel_where(predicate)

    def note_entry_cancel(self, request: IssueRequest) -> None:
        """Record a same-cycle flush entry cancellation for accounting."""
        self.checker.note_entry_cancel(request)

    async def flush_edge(self, flush: FlushRequest) -> None:
        """Drive one cancellation request for a single posedge, then drop it."""
        if self._pending is not None:
            raise RuntimeError("flush_edge called while an offer is unsampled")
        self.driver.apply_flush(flush)
        await self._edge(1)
        self.driver.clear_flush()

    async def suppress_edge(self, status: IssueStatus) -> None:
        """Hold an entry-failure status across the next posedge.

        The failed transaction sits in the entry stage for one cycle; applying
        the failure status on the following edge blocks its second-stage
        advance.  The status is deasserted afterwards.
        """
        self.driver.apply_status(status)
        await self._edge(1)
        self.driver.clear_status()

    async def pulse_reset_cycles(self, cycles: int = 2) -> list[dict]:
        """Drive asynchronous reset high for ``cycles`` edges, then release.

        Returns the post-edge snapshots captured while reset was high so the
        caller can compare every observed valid.  Accepted obligations still in
        flight are the caller's responsibility to cancel first; a reset is a
        legitimate cancellation, not a DUT delivery.
        """
        if self._pending is not None:
            raise RuntimeError("pulse_reset_cycles called with an unsampled offer")
        self.driver.reset_idle()
        self._reset_active = True
        self.dut.reset.value = 1
        snapshots = []
        try:
            for _ in range(cycles):
                await self._edge(1)
                snapshots.append(self.monitor.latest)
        finally:
            self.dut.reset.value = 0
            self._reset_active = False
        await self._edge(1)
        return snapshots

    # -- transactions ------------------------------------------------------
    def offer(
        self,
        request: IssueRequest,
        *,
        status: IssueStatus | None = None,
        flush: FlushRequest | None = None,
    ) -> Acceptance:
        """Drive (emit) one request; the DUT has not sampled it yet.

        Driving the payload is emission only.  ``accepted`` stays ``None`` until
        ``accept_edge`` samples the entry condition at a posedge.
        """
        if not isinstance(request, IssueRequest):
            raise TypeError(
                "offer requires a validated IssueRequest, "
                f"got {type(request).__name__}"
            )
        if status is not None and not isinstance(status, IssueStatus):
            raise TypeError("status must be a validated IssueStatus")
        if flush is not None and not isinstance(flush, FlushRequest):
            raise TypeError("flush must be a validated FlushRequest")
        if self._pending is not None:
            raise RuntimeError("offer called while a previous offer is unsampled")
        if int(request.valid) != 1:
            raise ValueError("offer requires an offered transaction with valid=1")
        self.driver.apply_issue(request)
        if status is not None:
            self.driver.apply_status(status)
        else:
            self.driver.clear_status()
        if flush is not None:
            self.driver.apply_flush(flush)
        else:
            self.driver.clear_flush()
        self._pending = (request, status, flush, self.raw_vp_data)
        self.checker.note_emission(request)
        return Acceptance(
            uid=request.uid,
            emitted=True,
            accepted=None,
            cycle=self.cycle,
            reason="driven; awaiting the sampling posedge",
        )

    async def accept_edge(self, *, flush_deferred: bool = True) -> Acceptance:
        """Advance one posedge and report the DUT entry-valid acceptance.

        Acceptance is the documented entry condition (``issue.request.valid``
        sampled with reset inactive), not the driver return value.  A same-cycle
        flush makes the entry outcome part of R-FLUSH, so ``accepted`` is left
        ``None`` instead of being claimed here.
        """
        if self._pending is None:
            raise RuntimeError("accept_edge called without an emitted offer")
        request, status, flush, raw_data = self._pending
        reset_active = self._reset_active
        await self._edge(1)
        self.driver.clear_issue()
        self.driver.clear_status()
        self.driver.clear_flush()
        self._pending = None

        if reset_active:
            accepted: bool | None = False
            reason = "reset was active during the sampling edge"
        elif flush is not None and int(flush.valid) == 1:
            if not flush_deferred:
                accepted = False
                reason = "same-cycle flush treated as entry cancellation"
            else:
                accepted = None
                reason = "same-cycle flush cancellation is R-FLUSH, not settled by the basic API"
        else:
            accepted = int(request.valid) == 1
            reason = "issue.request.valid sampled at posedge; no ready handshake"

        if accepted:
            self.checker.note_accept(request)
            entry_failed = (
                status is not None
                and int(status.is0RdFail) == 1
                and int(status.is0LdCancel) == 1
            )
            if not entry_failed:
                self.checker.submit(request, raw_data=raw_data)
        return Acceptance(
            uid=request.uid,
            emitted=True,
            accepted=accepted,
            cycle=self.cycle,
            reason=reason,
        )

    async def send(
        self,
        request: IssueRequest,
        *,
        status: IssueStatus | None = None,
        flush: FlushRequest | None = None,
    ) -> Acceptance:
        """Emit one request, sample one posedge, and deassert valid."""
        self.offer(request, status=status, flush=flush)
        return await self.accept_edge()

    async def idle(self, cycles: int = 1) -> None:
        await self._edge(cycles)

    async def receive_ex0(self, timeout_cycles: int = 20) -> dict:
        """Advance until an execution-level valid uop is observed and returned."""
        for _ in range(timeout_cycles):
            await self._edge(1)
            if int(self.monitor.channel("ex0_uop")["valid"]):
                return self.monitor.latest
        raise AssertionError(
            f"receive_ex0: no ex0.uop.valid within {timeout_cycles} cycles"
        )

    async def finish(self, timeout_cycles: int = 20, observe_cycles: int = 2) -> dict:
        """Settle all accepted obligations, observe a bounded tail, check balance."""
        if self._pending is not None:
            raise RuntimeError(
                "finish called while an emitted request is still unsampled"
            )
        budget = timeout_cycles
        while self.model.outstanding > 0 and budget > 0:
            await self._edge(1)
            budget -= 1
        for _ in range(observe_cycles):
            await self._edge(1)
        self.checker.finish()
        return self.checker.summary()

    # -- introspection -----------------------------------------------------
    def summary(self) -> dict:
        return {
            "ports": self.ports.summary(),
            "cycles": self.cycle,
            "coverage_groups": sorted(self.coverage_groups),
            "checker": self.checker.summary(),
        }
