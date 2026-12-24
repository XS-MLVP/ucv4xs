"""IssueQueueFaluFmulFdiv transaction environment.

The environment owns the real native DUT and the single timing ``Execution``
(``XCommClockBackend`` over ``dut.GetXClock()``).  Tests use transaction
methods only: ``reset``, ``offer``, ``flush``, ``wait`` and the sampled
``take_issues`` list.  Port binding, direction and unique ownership are checked
by :mod:`env.bundle`; the driver and monitor never expose raw pins.

Clock contract: rising-edge sampling, high-active asynchronous ``reset``
(design spec "时钟与复位契约").  The reference model and checker build expected
values only from the driver's accepted input history.
"""

from __future__ import annotations

from toffee import Bundle, ClockCycles, Execution, Field, RisingEdge
from toffee.backend import XCommClockBackend

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.coverage import Coverage, OpenCharacterization

from .bundle import (INPUT_GROUPS, ISSUE_BIT_SUFFIXES, OUTPUT_GROUPS, PortOwnership,
                     port_width)
from .checker import IssueChecker
from .driver import EnqDriver, StaticInputBank
from .mock import UpstreamDispatcherMock
from .model import HistoryModel
from .monitor import IssueMonitor
from .transactions import (EnqRequest, IllegalDispatchError, IssueSample,
                           RequestOutcome, ResponseOutcome, ResponseRequest)

__all__ = [
    "Env",
    "EnqRequest",
    "IllegalDispatchError",
    "IssueSample",
    "RequestOutcome",
    "ResponseOutcome",
    "ResponseRequest",
    "UpstreamDispatcherMock",
]


COVERAGE = Coverage()
OPEN_COVERAGE = OpenCharacterization()


def _issue_bundle(dut) -> Bundle:
    schema = {"valid": Field(getattr(dut, "out_deq_0_valid"), 1)}
    for suffix in ISSUE_BIT_SUFFIXES:
        name = f"out_deq_0_bits_{suffix}"
        schema[suffix] = Field(getattr(dut, name), port_width(name))
    schema["busy_valid"] = Field(
        getattr(dut, "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid"), 1)
    schema["busy_bits"] = Field(
        getattr(dut, "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_bits"), 4)
    schema["non_fixed_lat"] = Field(
        getattr(dut,
                "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueueNonFixedLatFu_0"), 1)
    return Bundle.bind(dut, schema, path="issue")


class Env:
    """Real-DUT transaction environment with an explicit reset boundary."""

    def __init__(self, dut) -> None:
        self.dut = dut
        self.clock = dut.clock
        self.ownership = PortOwnership(dut, INPUT_GROUPS, OUTPUT_GROUPS)
        self.issue_bundle = _issue_bundle(dut)
        self.enq = (EnqDriver(self, 0), EnqDriver(self, 1))
        for driver in self.enq:
            driver.initialize_idle()
        self.pin_bank = StaticInputBank(self)
        self.issue_monitor = IssueMonitor(self)
        self.model = HistoryModel()
        self.checker = IssueChecker()
        self.reset_active = True
        self._backend = None
        self._execution = None
        self._entered = False
        self._mock = UpstreamDispatcherMock(self)
        self.coverage = COVERAGE
        self.open_coverage = OPEN_COVERAGE

    # ------------------------------------------------------------------ life
    async def _ensure_started(self) -> None:
        """Create the Execution in the caller's task so clock waits bind here."""
        if self._execution is not None:
            return
        backend = XCommClockBackend(self.dut.GetXClock())
        execution = Execution(
            backend,
            drivers=tuple(self.enq),
            monitors=[self.issue_monitor.monitor],
            default_sample=RisingEdge(self.clock),
        )
        await execution.__aenter__()
        self._backend = backend
        self._execution = execution

    async def start(self) -> "Env":
        await self._ensure_started()
        self._entered = True
        await self.reset()
        return self

    async def stop(self) -> None:
        execution, self._execution = self._execution, None
        if execution is not None:
            await execution.__aexit__(None, None, None)
        self._backend = None

    def _require_entered(self) -> None:
        if not self._entered or self._execution is None:
            raise RuntimeError("use 'async with env:' before driving the DUT")

    async def __aenter__(self) -> "Env":
        await self._ensure_started()
        self._entered = True
        try:
            await self.reset()
        except BaseException:
            self._entered = False
            raise
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        self._entered = False
        await self.stop()

    # --------------------------------------------------------------- stimulus
    async def reset(self, cycles: int = 2) -> None:
        """Apply high-active asynchronous reset, then release and settle."""
        self._require_entered()
        before = self.model.occupancy()
        self.issue_monitor.enabled = False
        self.reset_active = True
        self.dut.reset.value = 1
        for _ in range(max(1, int(cycles))):
            await ClockCycles(self.clock, 1)
        busy_valid = int(getattr(
            self.dut,
            "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid").value)
        self.coverage.sample_reset({
            "reset_active": 1,
            "entries_before": 0 if before == 0 else (1 if before == 1 else 2),
            "deq_valid_during_reset": int(self.dut.out_deq_0_valid.value),
            "can_accept_during_reset": int(self.dut.out_canAccept.value),
            "valid_num_during_reset": 0 if int(self.dut.out_validNum.value) == 0 else 1,
            "busy_valid_during_reset": busy_valid,
            "post_reset_accept": 0,
        })
        self.dut.reset.value = 0
        self.pin_bank.clear()
        for driver in self.enq:
            driver.initialize_idle()
        await ClockCycles(self.clock, 1)
        self.coverage.sample_reset({
            "reset_active": 0,
            "entries_before": 0 if before == 0 else (1 if before == 1 else 2),
            "deq_valid_during_reset": int(self.dut.out_deq_0_valid.value),
            "can_accept_during_reset": int(self.dut.out_canAccept.value),
            "valid_num_during_reset": 0 if int(self.dut.out_validNum.value) == 0 else 1,
            "busy_valid_during_reset": int(getattr(
                self.dut,
                "out_toWbFuBusyTable_fpWbFuBusyTableIn_fromIssueQueue_0_valid").value),
            "post_reset_accept": 0,
        })
        self.model.reset()
        self.issue_monitor.clear()
        self.reset_active = False
        self.issue_monitor.enabled = True

    async def wait(self, cycles: int = 1) -> None:
        self._require_entered()
        await ClockCycles(self.clock, max(0, int(cycles)))

    async def request(self, request: EnqRequest, slot: int = 0, *, flush: bool = False,
                      flush_level: int = 0,
                      enforce_capacity: bool = True) -> RequestOutcome:
        """Emit one producer request and report the accept/mask event.

        The returned :class:`RequestOutcome` separates the three distinct
        facts a test must not conflate:

        * the request was *offered* on ``in_enq_<slot>_*``;
        * the DUT *accepted* it on the rising edge (``accepted`` and the model
          entry, occupancy +1) or *masked* it because ``in_flush_valid`` was
          asserted in the same cycle (``masked``, not added to the history);
        * acceptance is neither an issue (``take_issues``) nor the end of the
          entry; those are separate later events.

        ``flush=True`` drives ``in_flush_valid`` for the same edge to exercise
        the documented same-cycle enqueue masking.  ``enforce_capacity=True``
        rejects an offer while ``out_canAccept=0`` per the dispatch-level
        contract; an explicit ``False`` is only for documented out-of-domain
        pressure, never a normal functional stimulus.
        """
        if slot not in (0, 1):
            raise ValueError(f"enqueue slot must be 0 or 1, got {slot!r}")
        if not isinstance(request, EnqRequest):
            raise TypeError("request expects an EnqRequest")
        self._require_entered()
        if not flush and enforce_capacity and not self.can_accept():
            raise IllegalDispatchError(
                "enqueue offered while out_canAccept=0; a slot-needing request "
                "must wait for the dispatch-level capacity contract")
        if flush:
            self.pin_bank.set_flush(
                valid=1, level=flush_level,
                rob_flag=request.robIdx_flag, rob_value=request.robIdx_value,
                rob_is_former=request.robIdx_isFormer)
        entry = None if flush else self.model.enqueue(request)
        try:
            await self.enq[slot].send(request)
        except BaseException:
            if flush:
                self.pin_bank.clear_flush()
            if entry is not None:
                self.model.release(entry)
            raise
        # The same-cycle flush assertion is only for the acceptance edge; drop
        # it before the observation edge so no later cycle is spuriously flushed.
        if flush:
            self.pin_bank.clear_flush()
        # ``send`` advances the acceptance edge but registered outputs settle on
        # the following edge, so observe the accept event only after it.
        await ClockCycles(self.clock, 1)
        return RequestOutcome(
            request=request, slot=slot, accepted=entry is not None,
            masked=bool(flush), occupancy=self.current_occupancy(), entry=entry)

    async def offer(self, request: EnqRequest, slot: int = 0, *, flush: bool = False,
                    flush_level: int = 0,
                    enforce_capacity: bool = True) -> object | None:
        """Compatibility wrapper: return the accepted model entry (or ``None``).

        A masked flush offer returns ``None``; use :meth:`request` when the
        test needs the explicit accept/mask distinction.
        """
        outcome = await self.request(request, slot=slot, flush=flush,
                                     flush_level=flush_level,
                                     enforce_capacity=enforce_capacity)
        return outcome.entry

    async def flush(self, *, level: int = 0, rob_flag: int = 0, rob_value: int = 0,
                    rob_is_former: int = 0, cycles: int = 1) -> None:
        self._require_entered()
        self.pin_bank.set_flush(valid=1, level=level, rob_flag=rob_flag,
                                rob_value=rob_value, rob_is_former=rob_is_former)
        try:
            await ClockCycles(self.clock, max(1, int(cycles)))
        finally:
            self.pin_bank.clear_flush()

    async def respond(self, response: ResponseRequest, *, cycles: int = 1) -> ResponseOutcome:
        """Drive one writeback response and report the observed occupancy.

        A response is a *completion input*, distinct from the accepted request
        and from the egress issue.  This method only drives the addressed
        channel and reports the occupancy before/after so a scenario can tell a
        real release (``ended``) from a non-target or un-issued response, which
        must not change the live set (``S-RESP-03``).  It does not mutate the
        independent history: the scenario owns the channel-to-target contract,
        and the ``issuedTimer``->channel mapping remains ``OPEN-RESP-01``.
        """
        if not isinstance(response, ResponseRequest):
            raise TypeError("respond expects a ResponseRequest")
        self._require_entered()
        before = self.current_occupancy()
        self.pin_bank.set_response(
            response.channel, fail=response.fail, success=response.success,
            src_cancel=response.src_cancel)
        try:
            await ClockCycles(self.clock, max(1, int(cycles)))
        finally:
            self.pin_bank.clear_response(response.channel)
        # Settle one idle edge so the registered occupancy reflects the response.
        await ClockCycles(self.clock, 1)
        return ResponseOutcome(
            channel=response.channel, request=response,
            tick=self.issue_monitor.tick, occupancy_before=before,
            occupancy_after=self.current_occupancy())

    def is_live(self, entry) -> bool:
        """Return whether an accepted entry is still in the live set."""
        if entry is None:
            return False
        return entry in self.model.entries and not entry.released

    @property
    def mock(self) -> UpstreamDispatcherMock:
        return self._mock

    # ------------------------------------------------------------- observation
    def current_occupancy(self) -> int:
        return int(self.dut.out_validNum.value)

    def can_accept(self) -> bool:
        return int(self.dut.out_canAccept.value) == 1

    def take_issues(self) -> list[IssueSample]:
        return self.issue_monitor.take()

    def valid_issues(self) -> list[IssueSample]:
        return self.issue_monitor.valid_samples()

    async def offer_and_check(self, request: EnqRequest, slot: int = 0) -> IssueSample:
        """Offer a ready request, then compare the same-edge issue and occupancy."""
        self.issue_monitor.clear()
        entry = await self.offer(request, slot=slot)
        await self.wait(1)
        self.checker.check_occupancy(self.model.occupancy(), self.current_occupancy())
        if entry is None:
            raise AssertionError("ready request was not added to the accepted history")
        fired = [sample for sample in self.take_issues() if sample.valid]
        if not fired:
            raise AssertionError(
                f"ready request {request.tag or request.rob_tag()!r} did not issue")
        sample = min(fired, key=lambda item: item.tick)
        self.checker.check_issue(request, sample)
        self.model.mark_issued(entry)
        return sample
