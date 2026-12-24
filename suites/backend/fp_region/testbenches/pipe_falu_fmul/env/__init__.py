"""Transaction environment for the IssuePipeFaluFmul native DUT.

Responsibilities are split so the tests only speak transactions:

* :mod:`env.bundle` binds and validates the real port surface.
* :mod:`env.driver` is the *single* writer of the input channels.
* :mod:`env.monitor` samples every output channel on each edge.
* :mod:`checker` compares an independent expected against the sampled values.
* this class owns the clock/time advance and exposes ``emit`` / ``accept`` /
  ``response`` / ``complete`` / ``finish``.  There is exactly one time advancer;
  tests never call ``dut.Step`` themselves.

The four events are distinct:

* **emit**  - write the request levels; no time passes, nothing is accepted yet.
* **accept** - advance one rising edge with ``in_is0Next_valid`` high; because the
  DUT has no ready/ack this is the single acceptance edge for the uop.
* **response** - the sampled output snapshot at/after an edge; a response is not
  the same thing as acceptance.
* **finish/complete** - mark per-identity obligations settled and release the
  DUT; ``finish`` never resets the DUT nor fabricates responses to clear debts.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from suites.backend.fp_region.testbenches.pipe_falu_fmul.checker import IssueChecker
from suites.backend.fp_region.testbenches.pipe_falu_fmul.coverage import CoverageSampler, Snapshot
from suites.backend.fp_region.testbenches.pipe_falu_fmul.env.bundle import build_bundles
from suites.backend.fp_region.testbenches.pipe_falu_fmul.env.driver import IssueDriver
from suites.backend.fp_region.testbenches.pipe_falu_fmul.env.monitor import OutSnapshot, OutputMonitor, dispatch_identity
from suites.backend.fp_region.testbenches.pipe_falu_fmul.transactions import Flush, M2Writeback, Uop


@dataclass(frozen=True)
class Acceptance:
    """Outcome of one entry-channel acceptance edge."""

    cycle: int
    uop: Uop
    accepted: bool
    cancelled_by_flush: bool


class IssuePipeFaluFmulEnv:
    def __init__(self, dut):
        self.dut = dut
        self.bundles = build_bundles(dut)
        self.driver = IssueDriver(self.bundles)
        self.monitor = OutputMonitor(self.bundles)
        self.checker = IssueChecker("falu.issue")
        self.frm = 0
        self.cycle = 0
        self._started = False
        self._reset_done = False
        self._finished = False
        self._emitted: List[Uop] = []
        self._acceptances: List[Acceptance] = []
        # A one-deep model of the is0 register: the uop accepted on the last edge
        # and the uop driven on in_is0Next for the upcoming edge.  It lets the
        # raw FP-read data follow the actual is1 stage instead of the emitter.
        self._is0_uop: Optional[Uop] = None
        self._pending_accept: Optional[Uop] = None
        # Functional-coverage instrumentation: official cover groups are
        # instantiated here (capture=True) and sampled on the same per-edge
        # monitor snapshot the checker consumes.  A bin being hit is never an
        # assertion that a field was compared or the behaviour is correct.
        self.coverage = CoverageSampler()
        self._uops = {}
        self._prev_accepted = False
        self._prev_reset = False
        self._saw_reset = False
        self._driven_uop: Optional[Uop] = None
        self._last_disp: Optional[Uop] = None

    # -- lifecycle -------------------------------------------------------------
    def start(self) -> "IssuePipeFaluFmulEnv":
        if not self._started:
            self.dut.InitClock("clock")
            self._started = True
        return self

    def __enter__(self) -> "IssuePipeFaluFmulEnv":
        return self.start()

    def __exit__(self, exc_type, exc, tb) -> None:
        self.finish()

    async def __aenter__(self) -> "IssuePipeFaluFmulEnv":
        return self.start()

    async def __aexit__(self, exc_type, exc, tb) -> None:
        self.finish()

    def finish(self) -> None:
        """Release the DUT without resetting it or inventing completions."""
        if self._finished:
            return
        try:
            self.driver.reset_inputs()
        finally:
            self.dut.Finish()
            self._finished = True

    # -- reset and time --------------------------------------------------------
    def reset(self, cycles: int = 4) -> None:
        self.start()
        self.dut.reset.value = 1
        self.driver.reset_inputs()
        self.dut.Step(cycles)
        self.dut.reset.value = 0
        self.dut.Step(1)
        self._is0_uop = None
        self._pending_accept = None
        self.cycle += cycles + 1
        self._reset_done = True

    def tick(self) -> OutSnapshot:
        if not self._reset_done:
            raise RuntimeError("env.reset() must run before advancing time")
        iso = self._is0_uop
        offered = self._pending_accept
        valid_driven = int(self.driver.issue["in_is0Next_valid"].value)
        offered_cov = self._driven_uop if valid_driven else None
        self.dut.Step(1)
        # After the edge the is1 stage holds the uop that was in is0, so its raw
        # FP-read data must be present for this cycle.  The uop entering is0 on
        # this edge is whatever was driven on in_is0Next.
        if self._is0_uop is not None:
            self.driver.drive_side_data(self._is0_uop)
        else:
            self.driver.clear_side_data()
        self._is0_uop = self._pending_accept
        self._pending_accept = None
        self.cycle += 1
        snapshot = self.monitor.capture(self.cycle)
        self._sample_coverage(iso, offered, offered_cov, snapshot)
        flush = self._flush_valid()
        self._prev_accepted = offered is not None and not flush
        self._prev_reset = bool(int(self.dut.reset.value))
        if self._prev_reset:
            self._saw_reset = True
        elif self._prev_accepted:
            self._saw_reset = False
        return snapshot

    # -- functional-coverage sampling (observational, not an oracle) -----------
    @staticmethod
    def _bval(bundle, name: str) -> int:
        return int(bundle[name].value)

    def _flush_valid(self) -> bool:
        return bool(self._bval(self.driver.flush, "in_flush_valid"))

    def _m2_match(self, uop: Optional[Uop]) -> bool:
        if uop is None:
            return True
        psrc2 = int(uop.psrc[2])
        side = self.driver.side
        for slot in range(7):
            if self._bval(side, "in_fpWbM2Vec_%d_wen" % slot) and \
                    self._bval(side, "in_fpWbM2Vec_%d_pdest" % slot) == psrc2:
                return True
        return False

    def _sample_coverage(self, iso: Optional[Uop], offered: Optional[Uop],
                         offered_cov: Optional[Uop], post: OutSnapshot) -> None:
        """Normalise the real per-edge observations for the declared cover bins.

        ``offered`` is the acceptance candidate consumed on this edge (None when
        a same-cycle flush drops it before the edge); ``offered_cov`` is the uop
        whose ``in_is0Next_valid`` level is actually driven, so a same-cycle
        flush and a held wait both remain observable.
        """
        side = self.driver.side
        flush = self._flush_valid()
        accepted = offered is not None and not flush
        reset = bool(int(self.dut.reset.value))

        disp = None
        if post.ex0["out_ex0_valid"]:
            disp = self._uops.get(dispatch_identity(post.ex0))
            if disp is not None:
                self._last_disp = disp
        last = disp if disp is not None else self._last_disp

        if offered_cov is not None and offered_cov.fmaSrc3Wait == 1:
            fma_wait = 1
            m2_match = self._m2_match(offered_cov)
        elif iso is not None and iso.fmaSrc3Wait == 2:
            fma_wait = 2
            m2_match = self._m2_match(iso)
        else:
            fma_wait = 0
            m2_match = True

        ex0_fail = [False, False, False]
        ld_cancel = [False, False, False]
        if iso is not None:
            for source in range(3):
                index = int(iso.bypassSource[source])
                if int(iso.bypassDelay[source]) == 0 and 0 <= index <= 3 and \
                        self._bval(side, "in_ex0RespFailLat1_%d" % index):
                    ex0_fail[source] = True
                if index in (4, 5, 6) and int(iso.bypassDelay[source]) == 2 and \
                        self._bval(side, "in_ldCancel_%d_ld2Cancel" % (index - 4)):
                    ld_cancel[source] = True

        resp = post.response
        src_cancel_is0 = any(int(resp["out_is0Resp_srcCancel_%d" % s]) for s in range(3))
        src_cancel_is1 = any(int(resp["out_is1Resp_srcCancel_%d" % s]) for s in range(3))
        load_wait2 = bool(
            disp is not None and disp.fmaSrc3LoadM4 and int(disp.fmaSrc3Wait) == 2
            and post.ex0["out_ex0_valid"]
        )
        raw_observed = False
        if post.ex0["out_ex0_valid"]:
            raw_observed = any(
                int(post.ex0["out_ex0_bits_data_src_%d" % s]) != 0 for s in range(3)
            )
        young = False
        if flush and iso is not None:
            young = (
                self._bval(self.driver.flush, "in_flush_bits_robIdx_value") == int(iso.robIdx_value)
                and self._bval(self.driver.flush, "in_flush_bits_robIdx_flag") == int(iso.robIdx_flag)
                and self._bval(self.driver.flush, "in_flush_bits_robIdx_isFormer") == int(iso.robIdx_isFormer)
            )

        fu = int(last.fuType) if last is not None else 0
        common = Snapshot(
            is0_valid=offered_cov is not None,
            flush_valid=flush,
            accepted=accepted,
            back_to_back=accepted and self._prev_accepted,
            bubble=offered_cov is None,
            wait_level=fma_wait,
            m2_match=m2_match,
            advanced_to_ex0=bool(post.ex0["out_ex0_valid"]),
            stalled=(offered_cov is not None and not accepted and not flush),
            flush_cancelled=(flush and offered_cov is not None and not accepted),
            rd_fail=bool(self._bval(side, "in_is0RdFail")),
            src_cancel_is0=src_cancel_is0,
            src_cancel_is1=src_cancel_is1,
            fma_src3_wait=fma_wait,
            frm_all_ones=bool(last is not None and int(last.frm) == 7),
            ex0_next_entry=bool(post.ex0["out_ex0_valid"]),
            raw_rddata_observed=raw_observed,
            fu_type=(fu & 0xFFFF, (fu >> 16) & 0xFFFF),
            latency=int(last.latency) if last is not None else 0,
            fp_wen=bool(int(last.fpWen)) if last is not None else False,
            fp_wb_seen=bool(post.writeback["out_fpWbNext_wen"]),
            rob_wb_seen=bool(post.writeback["out_robWbNext_valid"]),
            m2_wen=bool(post.wakeup["out_fpWbM2Wakeup_wen"]),
            m4_wen=bool(post.wakeup["out_fpWbM4Wakeup_wen"]),
            is_load_m4=bool(int(disp.fmaSrc3LoadM4)) if disp is not None else False,
            ex1_load_m4_cancel=any(
                self._bval(side, "in_ldCancel_%d_ld2Cancel" % b) for b in range(3)
            ),
            ex0_fail_lat1=tuple(ex0_fail),
            ld_cancel=tuple(ld_cancel),
            ex0_success=bool(resp["out_ex0Resp_success"]),
            ex0_success_excluded=bool(resp["out_ex0Resp_fail"]) or load_wait2,
            ex1_success=bool(resp["out_ex1Resp_success"]),
            flush_young_cancelled=young,
            flush_older_survive=(flush and not young),
            reset_active=reset,
            reset_release_accept=(self._saw_reset and not reset and accepted),
        )
        self.coverage.sample(
            common, ("G-ACCEPT", "G-PIPE", "G-DISPATCH", "G-EXEC", "G-RECOVERY")
        )

        if iso is not None:
            self.coverage.sample(
                Snapshot(
                    fp_ren=tuple(bool(x) for x in iso.fpRen),
                    bypass_delay=tuple(int(x) for x in iso.bypassDelay),
                    fma_src3_wait=int(iso.fmaSrc3Wait),
                ),
                ("G-FPREAD",),
            )

        if post.ex0["out_ex0_valid"] and last is not None:
            self.coverage.sample(
                Snapshot(
                    fp_ren=tuple(bool(x) for x in last.fpRen),
                    bypass_delay=tuple(int(x) for x in last.bypassDelay),
                    bypass_source=tuple(int(x) for x in last.bypassSource),
                ),
                ("G-BYPASS",),
            )

    def step(self, cycles: int = 1) -> OutputMonitor:
        for _ in range(cycles):
            self.tick()
        return self.monitor

    # -- transaction API -------------------------------------------------------
    def set_frm(self, frm: int) -> None:
        self.frm = int(frm) & 0b111
        self.driver.drive_frm(self.frm)

    def emit(self, uop: Uop) -> Uop:
        """Emit one uop on the entry channel without advancing time.

        The offer is recorded in the checker ledger before driving, so a
        duplicate identity is rejected at the boundary instead of being merged.
        """
        if not self._reset_done:
            raise RuntimeError("env.reset() must run before emitting a uop")
        self.checker.observe_offer(uop)
        self.driver.drive_uop(uop, self.frm, drive_side_data=False)
        self._pending_accept = uop
        self._driven_uop = uop
        self._emitted.append(uop)
        self._uops[uop.identity()] = uop
        return uop

    def accept(self, uop: Uop) -> Acceptance:
        """Emit ``uop`` and advance exactly one acceptance edge.

        The DUT has no ready/ack: holding one uop valid for more edges would
        offer it more than once, so a single transaction advances one edge.  A
        same-cycle flush suppresses acceptance; the age-based young/old decision
        is a scenario-level check, not something this API infers.
        """
        emitted = self.emit(uop)
        cancelled = self.driver.flush_asserted()
        if cancelled:
            self._pending_accept = None
        self.tick()
        self.driver.clear_issue()
        acceptance = Acceptance(
            cycle=self.cycle,
            uop=emitted,
            accepted=not cancelled,
            cancelled_by_flush=cancelled,
        )
        self._acceptances.append(acceptance)
        return acceptance

    def offer(self, uop: Uop, hold_cycles: int = 1) -> Acceptance:
        """Backwards-compatible alias for one acceptance edge.

        ``hold_cycles`` must be 1: without a ready/ack there is no legal reason
        to keep the same uop asserted for additional edges.
        """
        if hold_cycles != 1:
            raise ValueError(
                "hold_cycles must be 1 (DUT has no ready/ack); got %r" % (hold_cycles,)
            )
        return self.accept(uop)

    def flush(self, flush: Flush) -> None:
        self.driver.drive_flush(flush)

    def clear_flush(self) -> None:
        self.driver.clear_flush()

    def writeback_m2(self, slot: int, writeback: M2Writeback) -> None:
        self.driver.drive_m2_slot(slot, writeback)

    @property
    def emitted(self) -> Tuple[Uop, ...]:
        return tuple(self._emitted)

    @property
    def acceptances(self) -> Tuple[Acceptance, ...]:
        return tuple(self._acceptances)

    @property
    def response(self):
        """Latest sampled response channel (not the same as acceptance)."""
        return self.monitor.latest().response

    def find_dispatch(self, identity, max_cycles: int = 24) -> Optional[OutSnapshot]:
        """Read the first ``out_ex0_valid`` matching ``identity`` within a bound."""
        for _ in range(max_cycles):
            snapshot = self.tick()
            ex0 = snapshot.ex0
            if ex0["out_ex0_valid"] and dispatch_identity(ex0) == tuple(identity):
                return snapshot
        return None

    def run(self, max_cycles: int = 16) -> List[OutSnapshot]:
        return [self.tick() for _ in range(max_cycles)]

    def settle(self, identity, max_cycles: int = 24) -> OutSnapshot:
        """Return the dispatch snapshot or fail an explicit completion error."""
        snapshot = self.find_dispatch(identity, max_cycles=max_cycles)
        if snapshot is None:
            raise AssertionError(
                "no out_ex0 dispatch for identity %r within %d cycles"
                % (tuple(identity), max_cycles)
            )
        return snapshot

    def complete(self, identity) -> None:
        """Mark one accepted/offered identity as observed completing once."""
        self.checker.mark_completed(tuple(identity))

    def check_complete(self, identities=()) -> None:
        """Fail if offered identities still lack a completion (end obligation)."""
        self.checker.finish(identities)


__all__ = ["Acceptance", "IssuePipeFaluFmulEnv"]
