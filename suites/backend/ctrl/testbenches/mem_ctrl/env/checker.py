"""Independent same-edge contract checker for the MemCtrl environment.

The checker consumes one immutable snapshot per rising edge from the single
monitor consumer.  Every comparison uses pins captured in that same snapshot;
no expected value is read from a DUT output, and no DUT state is written,
reset or stepped here.

Reuse vs. custom: Toffee's `Scoreboard.check(expected=..., actual=...)`
provides the direct value comparison and the `ScoreboardMismatch` failure
type.  The contract equations themselves are MemCtrl-specific, so they live in
this module.

Closed-form obligations checked in every defined, non-reset sample
(LFST.sv: shouldWait = gen[ssid] & req.valid & (~isstore | storeset_wait_store)
& ~lvpred_disable | no_spec_load):

* req.valid=0        => shouldWait == no_spec_load
* req.valid=0        => strictShouldWait == 0
* no_spec_load=1     => shouldWait == 1
* lvpred_disable=1 and no_spec_load=0 => shouldWait == 0
* req.valid=1, isstore=1, storeset_wait_store=0, lvpred_disable=0
                     => shouldWait == no_spec_load

deliberately not judged at this stage:

* sqIdx when shouldWait is low (OD-02) and any X-encoded pin (OD-05); X is
  recorded, never compared.
* the gen[ssid]/notIssuedStoreCount terms need the independent LFST/SSIT
  models that arrive in a later stage; only the parts that are valid for every
  sample are checked here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

from toffee import Scoreboard, ScoreboardMismatch

from .transactions import CsrView, MemCtrlSnapshot

CSR_FIELDS = (
    "lvpred_disable",
    "no_spec_load",
    "storeset_wait_store",
    "lvpred_timeout",
)


@dataclass(frozen=True)
class ContractViolation:
    """One failed contract comparison, kept so capture() never raises."""

    rule: str
    sample_index: int
    tick: int
    lane: int
    expected: object
    actual: object
    detail: str


@dataclass(frozen=True)
class CheckerStatus:
    samples: int
    comparisons: int
    passed: int
    failed: int
    violations: Tuple[ContractViolation, ...]
    x_observations: int
    pending_reads: int
    read_requests: int
    last_tick: int
    last_active_tick: int
    sampling_stride: int


class MemCtrlCheckerError(AssertionError):
    """A stored contract comparison failed."""


class MemCtrlIncompleteError(MemCtrlCheckerError):
    """A read obligation or idle observation was still outstanding."""


class MemCtrlTimeoutError(MemCtrlCheckerError):
    """The environment did not become idle inside the requested budget."""


@dataclass
class _ReadObligation:
    lane: int
    raddr: int
    issue_index: int
    issue_tick: int
    due_tick: int


class MemCtrlChecker:
    """Collect same-edge snapshots and compare the closed-form contract."""

    def __init__(
        self,
        *,
        read_latency: int = 1,
        name: str = "memctrl_contract",
        max_differences: int = 20,
    ) -> None:
        if read_latency < 0:
            raise ValueError("read_latency must be nonnegative")
        self.name = name
        self.read_latency = read_latency
        #: Toffee Scoreboard owns checked/passed/failed accounting and the
        #: comparison failure type; it is not a second data consumer.
        self.board = Scoreboard(name, max_differences=max_differences, capacity=256)
        self.samples = 0
        self.violations: List[ContractViolation] = []
        self._history: List[MemCtrlSnapshot] = []
        self._x_observations = 0
        self._read_requests = 0
        self._pending: List[_ReadObligation] = []
        self._last_tick = -1
        self._stride: Optional[int] = None
        self._last_active_tick = -1
        self._gap_reported = False
        # Independent shadow of the registered CSR input.  A sample is taken
        # at the accepting edge, so the DUT outputs in that sample still
        # reflect the value captured at the preceding edge.
        self._csr_state: Optional[Tuple[int, int, int, int]] = None

    # ------------------------------------------------------------------
    # Consumption
    # ------------------------------------------------------------------
    def observe(self, snapshot: MemCtrlSnapshot) -> None:
        """Check one immutable same-edge snapshot. Never advances the clock."""

        self.samples += 1
        self._history.append(snapshot)

        tick = snapshot.tick
        if self._last_tick >= 0:
            delta = tick - self._last_tick
            if delta <= 0:
                self._record(
                    "monotonic_tick", snapshot, -1, self._last_tick + 1, tick,
                    "snapshot tick did not increase",
                )
            elif self._stride is None:
                self._stride = delta
            elif delta > self._stride and not self._gap_reported:
                # A skipped edge means the single consumer missed a sample.
                self._record(
                    "sampling_continuity", snapshot, -1,
                    self._last_tick + self._stride, tick,
                    "sampling tick stride changed from %d to %d"
                    % (self._stride, delta),
                )
                self._gap_reported = True
            elif delta < self._stride:
                self._record(
                    "sampling_continuity", snapshot, -1,
                    self._stride, delta,
                    "sampling tick stride shrank unexpectedly",
                )
        self._last_tick = tick

        self._retire_reads(snapshot)
        self._track_reads(snapshot)

        if self._active(snapshot):
            self._last_active_tick = tick

        # The snapshot is taken at the edge that accepts the current input
        # pins: the DUT outputs in it reflect the register state from *before*
        # this edge.  The contract is therefore judged against the checker's
        # own shadow of the last accepted CSR input image, never against the
        # current input pin or an output value.
        if snapshot.pin("reset") != 1:
            self._check_contract(snapshot)
        self._update_registered_csr(snapshot)

    # ------------------------------------------------------------------
    # Read ledger: one ren at tick k is retired exactly once at k+latency.
    # No SSIT result is judged without the independent shadow model.
    # ------------------------------------------------------------------
    def _retire_reads(self, snapshot: MemCtrlSnapshot) -> None:
        tick = snapshot.tick
        pending: List[_ReadObligation] = []
        for obligation in self._pending:
            if obligation.due_tick <= tick:
                # Consumed exactly once.  A missed edge is reported once by
                # the sampling_continuity check, not repeated per read.
                continue
            pending.append(obligation)
        self._pending = pending

    def _track_reads(self, snapshot: MemCtrlSnapshot) -> None:
        stride = self._stride or 1
        for lane in range(8):
            view = snapshot.read_lane(lane)
            if view.ren != 1:
                continue
            self._read_requests += 1
            raddr = -1 if view.raddr is None else int(view.raddr)
            self._pending.append(
                _ReadObligation(
                    lane=lane,
                    raddr=raddr,
                    issue_index=snapshot.index,
                    issue_tick=snapshot.tick,
                    due_tick=snapshot.tick + self.read_latency * stride,
                )
            )

    # ------------------------------------------------------------------
    # Contract equations
    # ------------------------------------------------------------------
    def _update_registered_csr(self, snapshot: MemCtrlSnapshot) -> None:
        """Capture the input image that this edge loads into the CSR register."""

        csr = snapshot.csr()
        values = (
            csr.lvpred_disable,
            csr.no_spec_load,
            csr.storeset_wait_store,
            csr.lvpred_timeout,
        )
        self._csr_state = values if all(value is not None for value in values) else None

    def _check_contract(self, snapshot: MemCtrlSnapshot) -> None:
        state = self._csr_state
        if state is None:
            self._x_observations += 1
            return
        csr = CsrView(*state)
        for lane in range(8):
            req = snapshot.dispatch_req(lane)
            resp = snapshot.dispatch_resp(lane)

            if req.valid is None or req.isstore is None:
                self._x_observations += 1
                continue

            if req.valid == 0:
                self._compare(
                    "OD01_RESP_NOREQ", csr.no_spec_load, resp.should_wait,
                    snapshot, lane,
                )
                self._compare(
                    "STRICT_NOREQ", 0, resp.strict_should_wait, snapshot, lane,
                )

            if csr.no_spec_load == 1:
                self._compare(
                    "NOSPEC_FORCES_WAIT", 1, resp.should_wait, snapshot, lane,
                )

            if csr.lvpred_disable == 1 and csr.no_spec_load == 0:
                self._compare(
                    "DISABLE_SUPPRESSES_WAIT", 0, resp.should_wait,
                    snapshot, lane,
                )

            if (
                req.valid == 1
                and req.isstore == 1
                and csr.storeset_wait_store == 0
                and csr.lvpred_disable == 0
            ):
                self._compare(
                    "STORE_NO_STORESET_WAIT", csr.no_spec_load,
                    resp.should_wait, snapshot, lane,
                )

    def _compare(
        self,
        rule: str,
        expected: Optional[int],
        actual: Optional[int],
        snapshot: MemCtrlSnapshot,
        lane: int,
    ) -> None:
        if expected is None or actual is None:
            self._x_observations += 1
            return
        try:
            self.board.check(
                expected=(rule, int(expected)),
                actual=(rule, int(actual)),
            )
        except ScoreboardMismatch as error:
            self.violations.append(
                ContractViolation(
                    rule=rule,
                    sample_index=snapshot.index,
                    tick=snapshot.tick,
                    lane=lane,
                    expected=int(expected),
                    actual=int(actual),
                    detail=str(error),
                )
            )

    def _record(
        self,
        rule: str,
        snapshot: MemCtrlSnapshot,
        lane: int,
        expected: object,
        actual: object,
        detail: str,
    ) -> None:
        self.violations.append(
            ContractViolation(
                rule=rule,
                sample_index=snapshot.index,
                tick=snapshot.tick,
                lane=lane,
                expected=expected,
                actual=actual,
                detail=detail,
            )
        )

    # ------------------------------------------------------------------
    # Helpers and completion
    # ------------------------------------------------------------------
    @staticmethod
    def _active(snapshot: MemCtrlSnapshot) -> bool:
        if snapshot.pin("reset") == 1:
            return True
        if snapshot.update().valid == 1 or snapshot.redirect().valid == 1:
            return True
        for lane in range(8):
            if snapshot.dispatch_req(lane).valid == 1:
                return True
            if snapshot.read_lane(lane).ren == 1:
                return True
        # Store issue exports only two lanes (io_stIn_0/1); reading lane 2..7
        # would address a non-existent physical port.
        for lane in range(2):
            if snapshot.store(lane).valid == 1:
                return True
        return False

    @property
    def status(self) -> CheckerStatus:
        board = self.board.status
        return CheckerStatus(
            samples=self.samples,
            comparisons=board.checked,
            passed=board.passed,
            failed=board.failed,
            violations=tuple(self.violations),
            x_observations=self._x_observations,
            pending_reads=len(self._pending),
            read_requests=self._read_requests,
            last_tick=self._last_tick,
            last_active_tick=self._last_active_tick,
            sampling_stride=self._stride or 0,
        )

    def raise_first(self) -> None:
        """Raise the first stored comparison failure, if any."""

        if self.violations:
            first = self.violations[0]
            raise MemCtrlCheckerError(
                "contract violation %s at sample %d tick %d lane %d: "
                "expected %r, actual %r"
                % (
                    first.rule,
                    first.sample_index,
                    first.tick,
                    first.lane,
                    first.expected,
                    first.actual,
                )
            )

    def finish(self, *, timeout_cycles: int, observe_cycles: int = 0) -> CheckerStatus:
        """Seal the check without stepping, resetting or injecting a response.

        The caller must already have returned the environment to idle.  This
        method only verifies the recorded samples: every accepted read retired,
        the tail window idle, the last activity inside the cycle budget, and no
        stored comparison failure.
        """

        if timeout_cycles < 0 or observe_cycles < 0:
            raise ValueError("timeout_cycles and observe_cycles must be nonnegative")
        if self.samples == 0:
            raise MemCtrlIncompleteError("no edge samples were observed")
        last = self._history[-1]
        stride = self._stride or 1

        if self.violations:
            first = self.violations[0]
            raise MemCtrlCheckerError(
                "contract violation %s at sample %d tick %d lane %d: "
                "expected %r, actual %r"
                % (
                    first.rule,
                    first.sample_index,
                    first.tick,
                    first.lane,
                    first.expected,
                    first.actual,
                )
            )

        pending = [item for item in self._pending if item.due_tick > last.tick]
        if pending:
            raise MemCtrlIncompleteError(
                "%d read obligation(s) outstanding at finish: %r"
                % (
                    len(pending),
                    [
                        (item.lane, item.raddr, item.issue_tick, item.due_tick)
                        for item in pending[:8]
                    ],
                )
            )

        if observe_cycles:
            tail = self._history[-observe_cycles:]
            if len(tail) < observe_cycles:
                raise MemCtrlIncompleteError(
                    "only %d sample(s) available for an observe_cycles=%d window"
                    % (len(tail), observe_cycles)
                )
            busy = [item for item in tail if self._active(item)]
            if busy:
                raise MemCtrlTimeoutError(
                    "the last %d sample(s) were not idle; last active sample "
                    "index=%d tick=%d"
                    % (observe_cycles, busy[-1].index, busy[-1].tick)
                )

        if self._last_active_tick >= 0:
            idle_ticks = last.tick - self._last_active_tick
            idle_cycles = idle_ticks // stride
            if idle_cycles > timeout_cycles:
                raise MemCtrlTimeoutError(
                    "last activity at tick %d is %d cycle(s) before finish, "
                    "exceeding timeout_cycles=%d"
                    % (self._last_active_tick, idle_cycles, timeout_cycles)
                )

        return self.status


__all__ = [
    "CSR_FIELDS",
    "CheckerStatus",
    "ContractViolation",
    "MemCtrlChecker",
    "MemCtrlCheckerError",
    "MemCtrlIncompleteError",
    "MemCtrlTimeoutError",
]
