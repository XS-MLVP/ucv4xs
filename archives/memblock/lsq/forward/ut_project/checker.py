"""Independent obligation tracking and response checker for ForwardModule.

This is the environment's checker skeleton (stage 8.6) and the comparison path
used by facility self-checks. It never derives expected values from DUT
outputs: every accepted load query must be planned with an explicit
ExpectedResponse whose source label identifies the independent oracle.

Contract phase semantics (verified on the real DUT and from
docs/spec/design/ForwardModule.md):
- S0 request is sampled on a rising edge (s0_valid=1 accepted with no ready).
- s1Kill on the following edge cancels that accepted UID; no response appears.
- s2Resp appears exactly two rising edges after S0 (fixed 2-stage pipeline).
- A due response missing valid, an unexpected/duplicate valid response, a
  planned query with zero accept, wrong field, wrong SqPtr identity or
  outstanding obligations all fail at the declared checkpoint with explicit
  error codes. Invalid payload is not compared when s2Resp.valid=0.
- finish() checks conservation (accepted == completed + cancelled) and never
  injects, resets or fabricates responses to clear obligations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping

from toffee import Scoreboard

try:  # ScoreboardMismatch is exported in current toffee; keep import defensive.
    from toffee import ScoreboardMismatch
except Exception:  # pragma: no cover
    class ScoreboardMismatch(AssertionError):
        pass

from transactions import (
    FORWARD_BYTES,
    LANE_COUNT,
    TRANSACTION_ACCEPTED,
    TRANSACTION_CANCELLED,
    TRANSACTION_COMPLETED,
    TRANSACTION_OFFERED,
    CycleSnapshot,
    ExpectedResponse,
    LaneResponse,
)

# Sentinel used for a cycle plan that expects no S0 request on that lane.
IDLE: Any = object()


class ForwardCheckError(AssertionError):
    """Base error for promised checker checkpoints."""

    error_code = "FORWARD_CHECK_ERROR"

    def __init__(
        self,
        message: str,
        *,
        lane: int | None = None,
        cycle: int | None = None,
        details: Any = None,
        error_code: str | None = None,
    ) -> None:
        if error_code is not None:
            self.error_code = error_code
        self.lane = lane
        self.cycle = cycle
        self.details = details
        prefix = f"[{self.error_code}]"
        if lane is not None:
            prefix += f" lane={lane}"
        if cycle is not None:
            prefix += f" cycle={cycle}"
        super().__init__(f"{prefix} {message}" + (f" details={details}" if details else ""))


class MissingResponseError(ForwardCheckError):
    error_code = "MISSING_RESPONSE"


class UnexpectedResponseError(ForwardCheckError):
    error_code = "UNEXPECTED_RESPONSE"


class FieldMismatchError(ForwardCheckError):
    error_code = "FIELD_MISMATCH"


class ZeroAcceptError(ForwardCheckError):
    error_code = "ZERO_ACCEPT"


class UnexpectedAcceptError(ForwardCheckError):
    error_code = "UNEXPECTED_ACCEPT"


class IncompleteObligationError(ForwardCheckError):
    error_code = "INCOMPLETE_OBLIGATION"


class PlanConflictError(ForwardCheckError):
    error_code = "PLAN_CONFLICT"


@dataclass(frozen=True)
class _Plan:
    expected: Any
    uid: int | None = None


@dataclass(frozen=True)
class _InFlight:
    expected: ExpectedResponse | None
    accepted_cycle: int
    uid: int | None = None


@dataclass(frozen=True)
class UidStatus:
    """Per-UID lifecycle record maintained by the obligation checker."""

    uid: int
    lane: int
    state: str
    expected_source: str | None
    offered_cycle: int | None = None
    accepted_cycle: int | None = None
    completed_cycle: int | None = None
    cancelled_cycle: int | None = None


@dataclass(frozen=True)
class LaneCheckEvent:
    lane: int
    accepted: bool = False
    accepted_uid: int | None = None
    accepted_expected: ExpectedResponse | None = None
    accepted_cycle: int | None = None
    completed: bool = False
    completed_uid: int | None = None
    completed_expected: ExpectedResponse | None = None
    completed_actual: LaneResponse | None = None
    completed_cycle: int | None = None
    cancelled: bool = False
    cancelled_uid: int | None = None
    cancelled_expected: ExpectedResponse | None = None
    cancelled_cycle: int | None = None
    idle: bool = False


@dataclass(frozen=True)
class CycleCheckResult:
    cycle: int
    lanes: tuple[LaneCheckEvent, ...]


@dataclass(frozen=True)
class LaneStatus:
    lane: int
    offered: int = 0
    accepted: int = 0
    completed: int = 0
    cancelled: int = 0
    outstanding: int = 0


@dataclass(frozen=True)
class CheckerStatus:
    cycle: int
    offered: int
    accepted: int
    completed: int
    cancelled: int
    outstanding: int
    field_checks: int
    response_checks: int
    failures: int
    checks_by_lane: tuple[LaneStatus, ...]
    first_failure: str | None = None


class ForwardChecker:
    """Per-lane S0/S1/S2 obligation checker with independent expected values."""

    def __init__(self) -> None:
        self._scoreboard = Scoreboard("forward.response")
        self.cycle_index = -1
        self._plans: dict[int, _Plan] = {}
        self._s1: dict[int, _InFlight | None] = {lane: None for lane in range(LANE_COUNT)}
        self._s2_due: dict[int, _InFlight | None] = {
            lane: None for lane in range(LANE_COUNT)
        }
        # A cancelled UID still needs its would-be S2 edge observed so a
        # spurious/duplicate valid response is caught instead of ignored.
        self._cancel_due: dict[int, int] = {}
        self._per_lane = {
            lane: {
                "offered": 0,
                "accepted": 0,
                "completed": 0,
                "cancelled": 0,
                "outstanding": 0,
            }
            for lane in range(LANE_COUNT)
        }
        self._uids: dict[int, dict[str, Any]] = {}
        self._next_uid = 0
        self._field_checks = 0
        self._response_checks = 0
        self._failures = 0
        self._first_failure: str | None = None

    # ------------------------------------------------------------------
    # Planning
    # ------------------------------------------------------------------
    def plan_s0(
        self,
        lane: int,
        expected: ExpectedResponse | Any,
        *,
        uid: int | None = None,
    ) -> int | None:
        """Plan the S0 accept for one lane at the next observed rising edge.

        ``expected`` is ExpectedResponse for a normal query, ``None`` for an
        accepted query whose due response is explicitly expected to be absent,
        or the IDLE sentinel / no call for a cycle that must keep s0_valid=0.

        Returns the assigned transaction uid (or None for an idle plan).
        Duplicate per-lane plans and duplicate/conflicting uid claims raise
        PlanConflictError instead of overwriting state.
        """
        if isinstance(lane, bool) or not isinstance(lane, int) or lane < 0 or lane >= LANE_COUNT:
            raise ValueError(f"lane={lane!r} out of range")
        if lane in self._plans:
            raise PlanConflictError(
                f"lane {lane} already has a plan for the next cycle "
                f"(existing uid={self._plans[lane].uid!r}, new uid={uid!r})",
                lane=lane,
                cycle=self.cycle_index,
            )
        if expected is not IDLE and expected is not None and not isinstance(
            expected, ExpectedResponse
        ):
            raise TypeError("plan must be ExpectedResponse, None, or IDLE sentinel")
        if expected is IDLE:
            if uid is not None:
                raise PlanConflictError(
                    "idle plan must not claim a transaction uid",
                    lane=lane,
                    cycle=self.cycle_index,
                )
            self._plans[lane] = _Plan(IDLE, None)
            return None
        if uid is None:
            uid = self._next_uid
            self._next_uid += 1
        else:
            if isinstance(uid, bool) or not isinstance(uid, int) or uid < 0:
                raise ValueError(f"uid={uid!r} must be a non-negative integer")
            if uid in self._uids:
                existing = self._uids[uid]
                raise PlanConflictError(
                    f"duplicate uid claim {uid}: already owned by lane "
                    f"{existing['lane']} in state {existing['state']}",
                    lane=lane,
                    cycle=self.cycle_index,
                )
            if uid >= self._next_uid:
                self._next_uid = uid + 1
        self._uids[uid] = {
            "lane": lane,
            "state": TRANSACTION_OFFERED,
            "expected_source": None if expected is None else expected.source,
            "offered_cycle": self.cycle_index + 1,
            "accepted_cycle": None,
            "completed_cycle": None,
            "cancelled_cycle": None,
        }
        self._per_lane[lane]["offered"] += 1
        self._plans[lane] = _Plan(expected, uid)
        return uid

    def plan_idle(self, lane: int) -> None:
        self.plan_s0(lane, IDLE)

    # ------------------------------------------------------------------
    # Observation / comparison
    # ------------------------------------------------------------------
    def observe(self, snapshot: CycleSnapshot) -> CycleCheckResult:
        if not isinstance(snapshot, CycleSnapshot):
            raise TypeError("observe requires a CycleSnapshot")
        if len(snapshot.responses) != LANE_COUNT:
            raise ValueError(
                f"snapshot has {len(snapshot.responses)} lane responses, expected {LANE_COUNT}"
            )
        self.cycle_index += 1
        cycle = self.cycle_index
        try:
            return self._observe_cycle(cycle, snapshot)
        except ForwardCheckError as error:
            self._failures += 1
            if self._first_failure is None:
                self._first_failure = f"{error.error_code}: {error}"
            raise

    def _observe_cycle(self, cycle: int, snapshot: CycleSnapshot) -> CycleCheckResult:
        # Capture all lane inputs/responses before mutating any state: same-edge
        # events on all lanes are accounted from one immutable snapshot.
        responses = {lane: snapshot.responses[lane] for lane in range(LANE_COUNT)}
        s0_valid = {lane: int(snapshot.s0_valid[lane]) for lane in range(LANE_COUNT)}
        s1_kill = {lane: int(snapshot.s1_kill[lane]) for lane in range(LANE_COUNT)}
        plans = {
            lane: self._plans.pop(lane, _Plan(IDLE, None))
            for lane in range(LANE_COUNT)
        }

        events: list[LaneCheckEvent] = []
        for lane in range(LANE_COUNT):
            resp = responses[lane]
            plan = plans[lane]
            plan_expected = plan.expected
            plan_uid = plan.uid
            old_s1 = self._s1[lane]
            old_due = self._s2_due[lane]

            accepted = False
            accepted_uid: int | None = None
            accepted_expected: ExpectedResponse | None = None
            completed = False
            completed_uid: int | None = None
            completed_expected: ExpectedResponse | None = None
            completed_actual: LaneResponse | None = None
            cancelled = False
            cancelled_uid: int | None = None
            cancelled_expected: ExpectedResponse | None = None
            accepted_cycle = None
            completed_cycle = None
            idle = False

            # 1. Check the response due from the query accepted two cycles ago.
            if old_due is None:
                if resp.valid == 1:
                    raise UnexpectedResponseError(
                        "s2Resp.valid=1 with no outstanding/due query "
                        "(unexpected or duplicate response)",
                        lane=lane,
                        cycle=cycle,
                        details=resp.as_dict(),
                    )
            else:
                exp = old_due.expected
                if exp is None:
                    if resp.valid == 1:
                        raise UnexpectedResponseError(
                            "s2Resp.valid=1 but planned expectation was no response",
                            lane=lane,
                            cycle=cycle,
                            details=resp.as_dict(),
                        )
                    completed = True
                    completed_uid = old_due.uid
                    completed_expected = None
                    completed_actual = resp
                    completed_cycle = cycle
                    self._mark_uid(old_due.uid, TRANSACTION_COMPLETED, cycle)
                    self._per_lane[lane]["completed"] += 1
                    self._per_lane[lane]["outstanding"] -= 1
                    self._response_checks += 1
                elif exp.valid == 0:
                    if resp.valid != 0:
                        raise UnexpectedResponseError(
                            "expected no response (valid=0) but s2Resp.valid=1",
                            lane=lane,
                            cycle=cycle,
                            details=resp.as_dict(),
                        )
                    completed = True
                    completed_uid = old_due.uid
                    completed_expected = exp
                    completed_actual = resp
                    completed_cycle = cycle
                    self._mark_uid(old_due.uid, TRANSACTION_COMPLETED, cycle)
                    self._per_lane[lane]["completed"] += 1
                    self._per_lane[lane]["outstanding"] -= 1
                    self._response_checks += 1
                else:
                    if resp.valid != 1:
                        raise MissingResponseError(
                            "query accepted at cycle "
                            f"{old_due.accepted_cycle} did not produce s2Resp.valid=1 at "
                            f"cycle {cycle} (expected latency 2 edges)",
                            lane=lane,
                            cycle=cycle,
                            details={
                                "accepted_cycle": old_due.accepted_cycle,
                                "actual_valid": resp.valid,
                                "expected_source": exp.source,
                            },
                        )
                    self._compare_fields(lane, cycle, exp, resp)
                    self._response_checks += 1
                    completed = True
                    completed_uid = old_due.uid
                    completed_expected = exp
                    completed_actual = resp
                    completed_cycle = cycle
                    self._mark_uid(old_due.uid, TRANSACTION_COMPLETED, cycle)
                    self._per_lane[lane]["completed"] += 1
                    self._per_lane[lane]["outstanding"] -= 1

            # The would-be S2 edge of a previously cancelled UID is now observed;
            # a spurious valid response was already rejected above by old_due=None.
            if lane in self._cancel_due and cycle >= self._cancel_due[lane]:
                del self._cancel_due[lane]

            # 2. s1Kill applies to the query accepted on the previous edge (S1).
            kill_now = s1_kill[lane] == 1
            if old_s1 is not None and kill_now:
                cancelled = True
                cancelled_uid = old_s1.uid
                cancelled_expected = old_s1.expected
                self._mark_uid(old_s1.uid, TRANSACTION_CANCELLED, cycle)
                self._cancel_due[lane] = cycle + 1
                self._per_lane[lane]["cancelled"] += 1
                self._per_lane[lane]["outstanding"] -= 1
                next_due: _InFlight | None = None
            else:
                next_due = old_s1

            # 3. Accept the new S0 request according to the cycle plan.
            if plan_expected is IDLE:
                if s0_valid[lane] == 1:
                    raise UnexpectedAcceptError(
                        "s0Req.valid=1 observed with no planned/authorized query",
                        lane=lane,
                        cycle=cycle,
                    )
                idle = True
                next_s1: _InFlight | None = None
            else:
                if s0_valid[lane] != 1:
                    raise ZeroAcceptError(
                        "planned query was not accepted on this edge "
                        "(observed s0Req.valid=0)",
                        lane=lane,
                        cycle=cycle,
                        details={
                            "expected_source": getattr(plan_expected, "source", None)
                        },
                    )
                accepted = True
                accepted_uid = plan_uid
                accepted_expected = plan_expected
                accepted_cycle = cycle
                self._mark_uid(plan_uid, TRANSACTION_ACCEPTED, cycle)
                self._per_lane[lane]["accepted"] += 1
                self._per_lane[lane]["outstanding"] += 1
                next_s1 = _InFlight(plan_expected, cycle, plan_uid)

            self._s1[lane] = next_s1
            self._s2_due[lane] = next_due
            events.append(
                LaneCheckEvent(
                    lane=lane,
                    accepted=accepted,
                    accepted_uid=accepted_uid,
                    accepted_expected=accepted_expected,
                    accepted_cycle=accepted_cycle,
                    completed=completed,
                    completed_uid=completed_uid,
                    completed_expected=completed_expected,
                    completed_actual=completed_actual,
                    completed_cycle=completed_cycle,
                    cancelled=cancelled,
                    cancelled_uid=cancelled_uid,
                    cancelled_expected=cancelled_expected,
                    cancelled_cycle=cycle if cancelled else None,
                    idle=idle,
                )
            )
        return CycleCheckResult(cycle=cycle, lanes=tuple(events))

    def _compare_fields(
        self,
        lane: int,
        cycle: int,
        expected: ExpectedResponse,
        actual: LaneResponse,
    ) -> None:
        if actual.valid != 1:
            raise MissingResponseError(
                "s2Resp.valid=0 when a response was due", lane=lane, cycle=cycle
            )
        exp_dict: dict[str, Any] = {
            "forward_mask": expected.forward_mask,
            "forward_invalid": expected.forward_invalid,
            "match_invalid": expected.match_invalid,
            "addr_invalid_valid": expected.addr_invalid_valid,
            "data_invalid_valid": expected.data_invalid_valid,
        }
        act_dict: dict[str, Any] = {
            "forward_mask": actual.forward_mask,
            "forward_invalid": actual.forward_invalid,
            "match_invalid": actual.match_invalid,
            "addr_invalid_valid": actual.addr_invalid_valid,
            "data_invalid_valid": actual.data_invalid_valid,
        }
        # The 16-bit forward_mask is compared in full. Data bytes are compared
        # only where the independent expected mask marks the byte valid
        # (C-BYTE-ROTATE/FWD-BYTE-ROTATE: invalid bytes are not correctness
        # evidence and are not used to declare a mismatch).
        for index in range(FORWARD_BYTES):
            if (expected.forward_mask >> index) & 1:
                exp_dict[f"forward_data[{index}]"] = expected.forward_data[index]
                act_dict[f"forward_data[{index}]"] = actual.forward_data[index]
        # Identity bits are compared only when the corresponding valid flag is
        # asserted. If valid differs, the valid-key mismatch already fails.
        if expected.addr_invalid_valid == 1 and actual.addr_invalid_valid == 1:
            exp_dict["addr_invalid"] = expected.addr_invalid.as_tuple()
            act_dict["addr_invalid"] = actual.addr_invalid.as_tuple()
        if expected.data_invalid_valid == 1 and actual.data_invalid_valid == 1:
            exp_dict["data_invalid"] = expected.data_invalid.as_tuple()
            act_dict["data_invalid"] = actual.data_invalid.as_tuple()

        self._field_checks += len(exp_dict)
        try:
            self._scoreboard.check(expected=exp_dict, actual=act_dict)
        except (ScoreboardMismatch, AssertionError) as error:
            raise FieldMismatchError(
                "response field mismatch",
                lane=lane,
                cycle=cycle,
                details={
                    "expected_source": expected.source,
                    "expected": exp_dict,
                    "actual": act_dict,
                    "scoreboard_error": str(error),
                },
            ) from error

    # ------------------------------------------------------------------
    # Completion / status
    # ------------------------------------------------------------------
    @property
    def scoreboard(self) -> Scoreboard:
        return self._scoreboard

    def has_inflight(self) -> bool:
        return (
            bool(self._plans)
            or any(item is not None for item in self._s1.values())
            or any(item is not None for item in self._s2_due.values())
            or any(due > self.cycle_index for due in self._cancel_due.values())
        )

    def _mark_uid(self, uid: int | None, state: str, cycle: int) -> None:
        if uid is None:
            return
        record = self._uids.get(uid)
        if record is None:
            raise ForwardCheckError(
                f"checker event references unknown transaction uid {uid}",
                cycle=cycle,
            )
        record["state"] = state
        if state == TRANSACTION_ACCEPTED:
            record["accepted_cycle"] = cycle
        elif state == TRANSACTION_COMPLETED:
            record["completed_cycle"] = cycle
        elif state == TRANSACTION_CANCELLED:
            record["cancelled_cycle"] = cycle
        else:
            raise ValueError(f"unknown transaction state {state!r}")

    def uid_status(self, uid: int) -> UidStatus:
        """Return the immutable lifecycle record for one transaction uid."""
        try:
            record = self._uids[uid]
        except KeyError as error:
            raise KeyError(f"unknown transaction uid {uid}") from error
        return UidStatus(
            uid=uid,
            lane=record["lane"],
            state=record["state"],
            expected_source=record["expected_source"],
            offered_cycle=record["offered_cycle"],
            accepted_cycle=record["accepted_cycle"],
            completed_cycle=record["completed_cycle"],
            cancelled_cycle=record["cancelled_cycle"],
        )

    def records(self) -> tuple[UidStatus, ...]:
        """Return all per-UID lifecycle records in ascending uid order."""
        return tuple(self.uid_status(uid) for uid in sorted(self._uids))

    def pending_uids(self) -> tuple[int, ...]:
        """Return uids not yet completed or cancelled (offered/accepted)."""
        return tuple(
            uid
            for uid, record in sorted(self._uids.items())
            if record["state"] not in (TRANSACTION_COMPLETED, TRANSACTION_CANCELLED)
        )

    def outstanding(self) -> int:
        return sum(item["outstanding"] for item in self._per_lane.values())

    def status(self) -> CheckerStatus:
        per_lane = tuple(
            LaneStatus(
                lane=lane,
                offered=self._per_lane[lane]["offered"],
                accepted=self._per_lane[lane]["accepted"],
                completed=self._per_lane[lane]["completed"],
                cancelled=self._per_lane[lane]["cancelled"],
                outstanding=self._per_lane[lane]["outstanding"],
            )
            for lane in range(LANE_COUNT)
        )
        return CheckerStatus(
            cycle=self.cycle_index,
            offered=sum(item.offered for item in per_lane),
            accepted=sum(item.accepted for item in per_lane),
            completed=sum(item.completed for item in per_lane),
            cancelled=sum(item.cancelled for item in per_lane),
            outstanding=sum(item.outstanding for item in per_lane),
            field_checks=self._field_checks,
            response_checks=self._response_checks,
            failures=self._failures,
            checks_by_lane=per_lane,
            first_failure=self._first_failure,
        )

    def finalize(self) -> CheckerStatus:
        """Conservation/finish check; never clears or fabricates responses."""
        status = self.status()
        if status.outstanding != 0:
            raise IncompleteObligationError(
                f"outstanding queries remain at finish: {status.outstanding}",
                cycle=self.cycle_index,
                details=status,
            )
        if self.has_inflight():
            raise IncompleteObligationError(
                "in-flight pipeline entries or unconsumed plans remain at finish",
                cycle=self.cycle_index,
                details={
                    "plans": {k: repr(v) for k, v in self._plans.items()},
                    "s1": {k: repr(v) for k, v in self._s1.items()},
                    "s2_due": {k: repr(v) for k, v in self._s2_due.items()},
                    "cancel_due": dict(self._cancel_due),
                },
            )
        if status.accepted != status.completed + status.cancelled:
            raise IncompleteObligationError(
                "accepted != completed + cancelled at finish",
                cycle=self.cycle_index,
                details=status,
            )
        unsettled = [
            (uid, record["lane"], record["state"])
            for uid, record in sorted(self._uids.items())
            if record["state"] not in (TRANSACTION_COMPLETED, TRANSACTION_CANCELLED)
        ]
        if unsettled:
            raise IncompleteObligationError(
                "unsettled transaction uids remain at finish",
                cycle=self.cycle_index,
                details={"unsettled": unsettled},
            )
        return status


__all__ = [
    "IDLE",
    "ForwardCheckError",
    "MissingResponseError",
    "UnexpectedResponseError",
    "FieldMismatchError",
    "ZeroAcceptError",
    "UnexpectedAcceptError",
    "IncompleteObligationError",
    "PlanConflictError",
    "UidStatus",
    "LaneCheckEvent",
    "CycleCheckResult",
    "LaneStatus",
    "CheckerStatus",
    "ForwardChecker",
]
