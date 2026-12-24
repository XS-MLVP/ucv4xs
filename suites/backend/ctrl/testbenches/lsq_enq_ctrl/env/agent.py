"""Root environment lifecycle and stable transaction API for LsqEnqCtrl.

The environment owns exactly one Execution, one aggregate input driver and one
output SamplingMonitor.  Clock advance is owned by that single Execution; tests
call the transaction methods below and never drive or poll a physical pin
directly.  reset establishes the known post-reset baseline and arms the checker;
finish only checks the ledger and never resets the DUT or injects a replacement
response.

Four concepts are deliberately kept separate:

* offered: the request lanes the caller drove (RenameExchange.offered_lanes /
  DispatchExchange.offered_lanes);
* registered acceptance: the Dispatch acceptance predicate result that becomes
  visible on enqLsq.req on the following edge
  (DispatchExchange.accepted_lanes);
* forwarded response: the actual enqLsq.req output observed later
  (ForwardedBatch.forwarded_lanes);
* finish: ledger conservation after all registered acceptances have been
  observed (finish()).

dispatch.canAccept is never reported as acceptance.  It is only the registered
readiness indicator (DispatchExchange.accept_ready).

Sampling phase is the Toffee rising-edge pre-edge view: the snapshot returned by
step(drive) shows registers written by the previous drive plus the combinational
outputs of drive.  The independent checker models that register file explicitly
(see checker.py).
"""

from __future__ import annotations

from toffee import ClockCycles, CombStable, Execution, XCommClockBackend

from suites.backend.ctrl.testbenches.lsq_enq_ctrl import model
import suites.backend.ctrl.testbenches.lsq_enq_ctrl.transactions as tx
from suites.backend.ctrl.testbenches.lsq_enq_ctrl.env.bundle import EnvBundle
from suites.backend.ctrl.testbenches.lsq_enq_ctrl.env.driver import idle_values, make_driver
from suites.backend.ctrl.testbenches.lsq_enq_ctrl.env.monitor import make_monitor


class LsqEnqCtrlEnv:
    """Transaction-level environment around one real native LsqEnqCtrl."""

    def __init__(self, dut) -> None:
        # Imported here, not at module scope: env.bundle is also imported by
        # checker.py, so a top-level checker import would form an import cycle
        # (checker -> env.bundle -> env/__init__ -> env.agent -> checker).
        from suites.backend.ctrl.testbenches.lsq_enq_ctrl.checker import EnvChecker

        self.dut = dut
        self.bundle = EnvBundle.bind(dut)
        self.backend = XCommClockBackend(dut)
        self.clock = self.backend.clock
        self.driver = make_driver(dut, self.clock)
        self.monitor = make_monitor(self.clock, self.bundle.outputs)
        self.execution = Execution(
            self.backend,
            drivers=[self.driver],
            monitors=[self.monitor],
        )
        self.checker = EnvChecker()
        self.prev: tx.OutputSnapshot | None = None
        self._entered = False

    async def __aenter__(self) -> "LsqEnqCtrlEnv":
        await self.execution.__aenter__()
        self._entered = True
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        try:
            await self.execution.__aexit__(exc_type, exc, traceback)
        finally:
            self._entered = False
            close = getattr(self.backend, "close", None)
            if callable(close):
                close()

    # -- clock/observation helpers ------------------------------------
    async def _recv(self) -> tx.OutputSnapshot:
        transfer = await self.monitor.recv()
        return transfer.value

    async def _advance(self, cycles: int):
        if cycles <= 0:
            raise ValueError("cycles must be positive")
        await ClockCycles(self.clock, cycles)
        return [await self._recv() for _ in range(cycles)]

    # -- transaction API ----------------------------------------------
    async def reset(self) -> tx.OutputSnapshot:
        """Apply the real reset sequence and arm a fresh checker baseline."""
        if not self._entered:
            raise RuntimeError("environment is not entered")
        await self.driver.send(idle_values())
        await self._recv()
        self.bundle.drive("clock_reset", {"reset": 1})
        await self._advance(2)
        self.bundle.drive("clock_reset", {"reset": 0})
        snapshots = await self._advance(1)
        baseline = snapshots[-1]
        from suites.backend.ctrl.testbenches.lsq_enq_ctrl.checker import EnvChecker

        self.checker = EnvChecker()
        self.checker.arm(baseline)
        self.prev = baseline
        return baseline

    async def offer_rename(self, lanes, *, redirect=0,
                           lq_redirect_ptr=None, sq_redirect_ptr=None,
                           lq_recover_stall=0, sq_recover_stall=0
                           ) -> tx.RenameExchange:
        """Offer one Rename request cycle and return its same-cycle response.

        Validates the whole legal domain before a pin is driven.  Rename has no
        registered acceptance: can_accept is the combinational indicator and
        preview is the same-cycle start/end response.  A later cycle is observed
        with idle() or drain() if the caller needs the advanced tail preview.
        """
        if not self._entered:
            raise RuntimeError("environment is not entered")
        drive = tx.CycleDrive(
            redirect=redirect,
            rename=tx.coerce_rename_lanes(lanes),
            lq_redirect_ptr=tx.RedirectPtrLq.coerce(lq_redirect_ptr),
            sq_redirect_ptr=tx.RedirectPtrSq.coerce(sq_redirect_ptr),
            lq_recover_stall=lq_recover_stall,
            sq_recover_stall=sq_recover_stall,
        )
        snapshot = await self.step(drive)
        return tx.RenameExchange(
            offered_lanes=tuple(
                lane for lane, item in enumerate(drive.rename) if item.valid),
            can_accept=snapshot.can_accept,
            preview=snapshot.rename,
        )

    async def offer_dispatch(self, lanes, *, redirect=0,
                             lq_redirect_ptr=None, sq_redirect_ptr=None,
                             lq_recover_stall=0, sq_recover_stall=0
                             ) -> tx.DispatchExchange:
        """Offer one Dispatch request cycle and report its two phases.

        accepted_lanes is computed by the independent acceptance predicate for
        this drive.  It is the registered acceptance that must appear on
        enqLsq.req on the following edge; it is never derived from
        dispatch.canAccept.  Use collect_forwarded() or settle_dispatch() to
        observe the actual forwarded response.
        """
        if not self._entered:
            raise RuntimeError("environment is not entered")
        if not self.checker.armed:
            raise RuntimeError("reset() must arm the checker before dispatch")
        drive = tx.CycleDrive(
            redirect=redirect,
            dispatch=tx.coerce_dispatch_lanes(lanes),
            lq_redirect_ptr=tx.RedirectPtrLq.coerce(lq_redirect_ptr),
            sq_redirect_ptr=tx.RedirectPtrSq.coerce(sq_redirect_ptr),
            lq_recover_stall=lq_recover_stall,
            sq_recover_stall=sq_recover_stall,
        )
        recover_stall_reg = self.checker.recover_stall
        accepted = tuple(
            lane for lane, item in enumerate(drive.dispatch)
            if model.do_enq(item, drive.redirect, recover_stall_reg))
        snapshot = await self.step(drive)
        return tx.DispatchExchange(
            offered_lanes=tuple(
                lane for lane, item in enumerate(drive.dispatch) if item.valid),
            accept_ready=snapshot.dispatch_can_accept,
            accepted_lanes=accepted,
            accepted_payloads=tuple(
                drive.dispatch[lane].payload() for lane in accepted),
        )

    async def collect_forwarded(self) -> tx.ForwardedBatch:
        """Advance one idle edge and return the actual enqLsq response.

        The extra cycle is the documented registered-response phase, not an
        unrelated test step: a Dispatch acceptance at edge N is observable on
        enqLsq.req at edge N+1.  The driven idle cycle is checked by the same
        checker so the ledger is updated exactly once.
        """
        if not self._entered:
            raise RuntimeError("environment is not entered")
        snapshot = (await self.idle(1))[0]
        return tx.ForwardedBatch.from_snapshot(snapshot)

    async def settle_dispatch(self, lanes, **kwargs) -> tx.DispatchSettlement:
        """Offer one Dispatch cycle, then observe its forwarded response.

        This convenience method keeps both halves of the transaction in one
        typed result while preserving the offered/accepted/forwarded phases in
        the returned fields.  It advances exactly one idle cycle after the
        offer; callers that need independent control should use
        offer_dispatch() and collect_forwarded() directly.
        """
        offer = await self.offer_dispatch(lanes, **kwargs)
        forwarded = await self.collect_forwarded()
        return tx.DispatchSettlement(offer=offer, forwarded=forwarded)

    async def step(self, drive: tx.CycleDrive, *, check: bool = True) -> tx.OutputSnapshot:
        """Drive one legal cycle, sample the same edge, and check it."""
        if not isinstance(drive, tx.CycleDrive):
            raise TypeError("step requires a transactions.CycleDrive")
        if not self._entered:
            raise RuntimeError("environment is not entered")
        await self.driver.send(drive.leaf_values())
        snapshot = await self._recv()
        if check:
            self.checker.step(drive, snapshot)
        self.prev = snapshot
        return snapshot

    async def idle(self, cycles: int = 1, *, check: bool = True):
        """Drive zero requests for a known number of checked cycles."""
        if cycles <= 0:
            raise ValueError("cycles must be positive")
        return [await self.step(tx.CycleDrive(), check=check)
                for _ in range(cycles)]

    async def drain(self, cycles: int = 1):
        """Observe one forwarded response per idle edge.

        Each returned ForwardedBatch is the registered enqLsq response visible
        on that edge.  This never invents a response or clears an obligation.
        """
        return tuple([await self.collect_forwarded() for _ in range(cycles)])

    def finish(self) -> dict:
        """Verify the enq ledger and label the completion phase.

        Acceptance is registered, so the last real drive's enqLsq request only
        becomes observable on the following edge.  A test must therefore drain
        at least one idle cycle (await env.idle(1)) after its last real drive
        before calling finish().  finish never resets the DUT, re-drives an
        input, or fabricates a response to satisfy the ledger; a mismatch is
        reported as an undrained obligation.
        """
        report = dict(self.checker.finish())
        report["drained"] = report["accepted"] == report["forwarded"]
        report["phase"] = "ledger_drain"
        return report

    # -- asynchronous-reset observation helpers ----------------------
    async def sample(self) -> tx.OutputSnapshot:
        """Sample every output leaf after an Execution-owned combinational settle.

        This is the observation path for the asynchronous reset scenarios.
        `CombStable()` asks the owning Execution to re-evaluate the native
        combinational cone on the clock it controls; it never issues a manual
        `XClock.RefreshComb()` (rejected while an XEngine owns the clock) and
        never advances a clock edge, so the caller observes the reset-driven
        clear between edges.  The same-edge monitor remains the only path for
        clocked cycles.
        """
        await CombStable()
        return tx.OutputSnapshot.from_bundle(self.bundle.outputs.sample())

    async def assert_reset(self) -> tx.OutputSnapshot:
        """Raise the asynchronous reset pin and sample it without a clock edge."""
        self.bundle.drive("clock_reset", {"reset": 1})
        return await self.sample()

    async def release_reset(self) -> tx.OutputSnapshot:
        """Lower the asynchronous reset pin and sample it without a clock edge."""
        self.bundle.drive("clock_reset", {"reset": 0})
        return await self.sample()

    async def hold_reset(self, cycles: int = 1):
        """Keep reset high for real checked-off clock cycles.

        The checker is not armed for reset semantics (OPEN-RESET-01/02 remain
        open), so these edges only advance the native DUT and the monitor.
        """
        if cycles <= 0:
            raise ValueError("cycles must be positive")
        return [await self.step(tx.CycleDrive(), check=False)
                for _ in range(cycles)]
