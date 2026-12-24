"""Environment entry for the IssueQueueVialu_1 native DUT.

The public surface used by tests is transactional.  Tests never read or write
physical pins and never call ``Step`` themselves; they offer requests, deliver
responses/flushes, observe the same-cycle snapshot, and settle obligations.
The four lifecycle stages are kept separate on the checker ledger:
``offered`` -> ``accepted`` -> ``issued`` -> ``completed``/``cancelled``.
"""

from suites.backend.vec_region.testbenches.iq_vialu_1.coverage import FunctionalCoverage
from suites.backend.vec_region.testbenches.shared.env.native import lazy_dut_class as _ucv_load_dut_class
DUTIssueQueueVialu_1 = _ucv_load_dut_class('iq_vialu_1')

from suites.backend.vec_region.testbenches.iq_vialu_1.checker import CheckerError, IssueQueueChecker
from suites.backend.vec_region.testbenches.iq_vialu_1.transactions import (
    BusyRead,
    EnqUop,
    FlushRequest,
    Wakeup,
    WritebackResponse,
)

from .bundle import IssueQueueVialuBundles
from .driver import IssueQueueDriver
from .monitor import IssueQueueMonitor

__all__ = ["IssueQueueVialuEnv"]


class IssueQueueVialuEnv:
    """Own one native DUT, its single driver, monitor and obligations ledger."""

    def __init__(self, dut: DUTIssueQueueVialu_1):
        self.dut = dut
        self.ports = IssueQueueVialuBundles(dut)
        self.ports.clock_reset.reset.AsImmWrite()
        self.driver = IssueQueueDriver(self.ports)
        self.monitor = IssueQueueMonitor(self.ports)
        self.checker = IssueQueueChecker()
        self.coverage = FunctionalCoverage()
        self._coverage_cycle = None

    # -- reset / lifecycle -----------------------------------------------------
    def reset(self, cycles=2):
        """Apply an asynchronous reset before any scenario drives the queue."""
        if cycles < 1:
            raise ValueError("reset must be asserted for at least one cycle")
        self.driver.idle()
        self.ports.clock_reset.reset.value = 1
        for _ in range(cycles):
            self.dut.Step(1)
            self.dut.RefreshComb()
            self.coverage.record_reset(asserted=True, post=self.observe())
        self.ports.clock_reset.reset.value = 0
        self.dut.Step(1)
        self.dut.RefreshComb()
        self.coverage.record_reset(asserted=False, post=self.observe())
        self.checker.reset_ledger()

    def close(self):
        self.dut.Finish()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.finish()
        return False

    # -- driving ---------------------------------------------------------------
    def drive_cycle(
        self,
        *,
        enq0: EnqUop | None = None,
        enq1: EnqUop | None = None,
        flush: FlushRequest | None = None,
        response: WritebackResponse | None = None,
        wakeups: tuple[Wakeup, ...] = (),
        busy_read: BusyRead | None = None,
        _coverage_meta: dict | None = None,
    ):
        """Drive one cycle of inputs and return the pre-edge snapshot."""
        self.driver.idle()
        if enq0 is not None:
            self.driver.drive_enq(0, enq0)
        if enq1 is not None:
            self.driver.drive_enq(1, enq1)
        if flush is not None:
            self.driver.drive_flush(flush)
        if response is not None:
            self.driver.drive_response(response)
        if busy_read is not None:
            self.driver.drive_busy_read(busy_read)
        if wakeups:
            self.driver.drive_wakeup(wakeups)
        self.dut.RefreshComb()
        pre = self.observe()
        self._coverage_cycle = {
            "enq0_valid": enq0 is not None,
            "enq1_valid": enq1 is not None,
            "flush_level": None if flush is None else flush.level,
            "response": response,
            "wakeups": tuple(wakeups),
            "pre": pre,
            "meta": _coverage_meta,
        }
        return pre

    def observe(self):
        """Sample every output channel at the current combinational point."""
        return self.monitor.sample()

    def commit(self):
        """Advance exactly one rising clock edge and return the new snapshot."""
        self.dut.Step(1)
        post = self.observe()
        cycle = self._coverage_cycle
        if cycle is not None:
            self.coverage.record_cycle(post=post, **cycle)
            self._coverage_cycle = None
        return post

    def step_cycle(self, **inputs):
        """Drive, sample the pre-edge view, commit, and sample the post-edge view."""
        meta = inputs.pop("_coverage_meta", None)
        pre = self.drive_cycle(_coverage_meta=meta, **inputs)
        post = self.commit()
        return pre, post

    # -- transaction API -------------------------------------------------------
    def offer(
        self,
        port: int,
        uid: str,
        uop: EnqUop,
        *,
        flush: FlushRequest | None = None,
        accepted: bool | None = None,
        **inputs,
    ):
        """Present one enqueue request and record its lifecycle.

        The request is always recorded as *offered*.  ``accepted`` is the
        independent-model verdict on whether the DUT samples it: it must be
        supplied whenever the queue may be full or the protocol is ambiguous.
        The default ``flush is None`` is only legal when the caller has already
        established free stash capacity; holding/overwrite semantics stay in
        the deferred OPEN-ENV-01 contract.
        """
        if port not in (0, 1):
            raise ValueError(f"invalid enqueue port {port}")
        if not isinstance(uid, str) or not uid:
            raise ValueError("enqueue identity must be a non-empty string")
        if not isinstance(uop, EnqUop):
            raise TypeError(f"uop must be EnqUop, got {type(uop).__name__}")
        self.checker.record_offer(uid, uop)
        if port == 0:
            inputs["enq0"] = uop
        else:
            inputs["enq1"] = uop
        inputs["flush"] = flush
        pre, post = self.step_cycle(**inputs)
        if accepted is None:
            accepted = flush is None
        if not isinstance(accepted, bool):
            raise TypeError("accepted must be bool or None")
        if accepted:
            self.checker.record_accept(uid)
        return pre, post

    def respond(
        self,
        uid: str,
        *,
        slot: int = 0,
        success: bool = True,
        consumed: bool | None = None,
        **inputs,
    ):
        """Deliver one writeback response for an already-issued identity.

        ``consumed`` is the independent-model verdict: ``True`` books a
        completion or re-arm, ``False`` records that the response must be
        ignored (for example an out-of-window timer), and ``None`` leaves the
        obligation to the caller.  The DUT pins never decide the ledger.
        """
        if slot not in (0, 1):
            raise ValueError(f"invalid response slot {slot}")
        if uid not in self.checker.issued:
            raise CheckerError(
                f"response for identity {uid} in state "
                f"{self.checker.lifecycle(uid)!r}, expected 'issued'"
            )
        values = {"is0_fail": 0, "is0_success": 0, "is1_fail": 0, "is1_success": 0}
        key = f"is{slot}_{'success' if success else 'fail'}"
        values[key] = 1
        inputs["response"] = WritebackResponse(**values)
        pre, post = self.step_cycle(
            _coverage_meta={
                "response_consumed": consumed,
                "response_success": success,
                "response_slot": slot,
            },
            **inputs,
        )
        if consumed is True:
            self.checker.record_response(uid, success=success)
        elif consumed is False:
            pass
        elif consumed is not None:
            raise TypeError("consumed must be bool or None")
        return pre, post

    def flush(self, request: FlushRequest, cancelled: tuple[str, ...] | list[str] = ()):
        """Drive a flush and book the identities the model says it cancelled."""
        if not isinstance(request, FlushRequest):
            raise TypeError("flush requires a FlushRequest")
        pre, post = self.step_cycle(flush=request)
        if cancelled:
            self.checker.record_flush(cancelled)
        return pre, post

    # -- introspection ---------------------------------------------------------
    def lifecycle(self, uid: str) -> str:
        return self.checker.lifecycle(uid)

    def summary(self) -> dict[str, tuple[str, ...]]:
        return self.checker.summary()

    def finish(self):
        """Require every accepted identity to be completed or explicitly flushed."""
        self.checker.finish()
