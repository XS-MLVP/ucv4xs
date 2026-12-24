"""Stable Dispatch transaction API: issue / accept / response / finish.

env.dispatch owns the real pins, the single Execution and the same-edge
monitor.  This module adds the caller-facing transaction surface so a test never
drives a physical pin and never advances timing inside a test body.

Each lifecycle step is a separate call with its own return value:

issue
    Request presented: validate the caller's fields, then present one legal
    uop on one lane (io_fromRename_<lane>_valid plus its fuType payload,
    mirrored on the producer-side io_renameIn_<lane> view) for one rising
    edge.  The payload stays asserted on later cycles, exactly as the confirmed
    ACC-BACKPRESSURE producer obligation requires, until accept or finish.
    issue never claims acceptance: its receipt records the presentation edge
    and whether that same edge already looked accepted, but the ledger is
    untouched.

accept
    Accepted: hold the same payload and advance cycles until the boundary
    where io_fromRename_<lane>_valid and io_fromRename_<lane>_ready are both 1
    on one edge (ACC-READY).  Only this call records offered -> accepted and
    returns the acceptance-edge snapshot.  A timeout leaves the offer recorded
    as outstanding for finish; it is never silently retired.

response
    DUT answer for an accepted uop: compare, on the acceptance snapshot, the
    confirmed ROB-VALID property io_enqRob_req_<lane>_valid == firedVec
    against an expected mapping derived only from the caller's request.  No DUT
    value participates in building the expected side; a mismatch raises at this
    comparison point.

finish
    Settlement: audit the ledger without advancing "free" cycles and without
    clearing obligations.  Any issued-but-unaccepted uid, or an inconsistent
    ledger, raises instead of being reported as a clean completion.

Legal domain (confirmed sources, not the live DUT): 8 rename lanes (0..7), a
32-bit fuType and a 12-bit fuOpType from docs/spec/design/Dispatch.md section
"方向与位宽".  uid is a test-side identity, not a DUT port, and only needs to
be a unique non-negative integer.  Unknown keys and missing keys are rejected
explicitly; nothing is padded with a default.  The real exported leaf width is
checked as well, so a request that would not fit its port fails before any pin
is written.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from .bundle import BundleDesignError
from .dispatch import (
    DispatchAcceptance,
    DispatchEnv,
    DispatchEnvError,
    DispatchOffer,
    DispatchSnapshot,
)

# Confirmed legal domain: docs/spec/design/Dispatch.md, "方向与位宽".
LANE_COUNT = 8
LANES = tuple(range(LANE_COUNT))
FU_TYPE_WIDTH = 32
FU_OP_TYPE_WIDTH = 12
UID_MAX = (1 << 63) - 1
REQUEST_FIELDS = ("uid", "lane", "fu_type")


class TransactionRequestError(DispatchEnvError):
    """A caller-supplied transaction is outside the confirmed legal domain."""


def _require_int(name: str, value: Any, minimum: int, maximum: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionRequestError(
            f"{name} must be an int, got {type(value).__name__}: {value!r}"
        )
    if value < minimum or value > maximum:
        raise TransactionRequestError(
            f"{name}={value} is outside the confirmed legal domain "
            f"[{minimum}, {maximum}]"
        )


@dataclass(frozen=True)
class TransactionRequest:
    """One legal rename offer, validated against the confirmed field domain."""

    uid: int
    lane: int
    fu_type: int

    def __post_init__(self) -> None:
        _require_int("uid", self.uid, 0, UID_MAX)
        _require_int("lane", self.lane, 0, LANE_COUNT - 1)
        _require_int("fu_type", self.fu_type, 0, (1 << FU_TYPE_WIDTH) - 1)


def build_request(fields: Mapping[str, Any]) -> TransactionRequest:
    """Build a request from an explicit mapping, rejecting unknown/missing keys.

    This is deliberately strict: a typo such as fuType or an omitted lane is a
    caller error, not an implicit zero.  Nothing is filled in.
    """

    if not isinstance(fields, Mapping):
        raise TransactionRequestError(
            "transaction fields must be a mapping, got "
            f"{type(fields).__name__}: {fields!r}"
        )
    unknown = sorted(set(fields) - set(REQUEST_FIELDS))
    missing = [name for name in REQUEST_FIELDS if name not in fields]
    problems = []
    if unknown:
        problems.append(f"unknown transaction field(s): {unknown}")
    if missing:
        problems.append(f"missing transaction field(s): {missing}")
    if problems:
        raise TransactionRequestError(
            "; ".join(problems) + f"; allowed fields are {list(REQUEST_FIELDS)}"
        )
    return TransactionRequest(**{name: fields[name] for name in REQUEST_FIELDS})


def _coerce_request(value: Any) -> TransactionRequest:
    if isinstance(value, TransactionRequest):
        return value
    if isinstance(value, Mapping):
        return build_request(value)
    raise TransactionRequestError(
        "expected TransactionRequest or a field mapping, got "
        f"{type(value).__name__}: {value!r}"
    )


@dataclass(frozen=True)
class IssueReceipt:
    """Result of issue: presented, not yet a claimed acceptance."""

    request: TransactionRequest
    tick: int
    snapshot: DispatchSnapshot
    accepted_at_issue: bool


@dataclass(frozen=True)
class AcceptReceipt:
    """Result of accept: the exact edge where valid && ready was observed."""

    request: TransactionRequest
    tick: int
    snapshot: DispatchSnapshot


@dataclass(frozen=True)
class ResponseReceipt:
    """Result of response: independent expected map and observed DUT answer."""

    request: TransactionRequest
    tick: int
    expected: Mapping[str, int]
    observed: Mapping[str, int]


@dataclass(frozen=True)
class FinishReceipt:
    """Result of finish: audited ledger, with no outstanding obligation."""

    ledger: Mapping[str, int]
    accepted_uids: tuple[int, ...]


@dataclass
class _PendingTransaction:
    request: TransactionRequest
    plan: Mapping[str, int]
    issue_receipt: IssueReceipt


class DispatchTransactionAPI:
    """Issue/accept/response/finish surface over one DispatchEnv."""

    def __init__(self, env: DispatchEnv):
        self.env = env
        self._pending: dict[int, _PendingTransaction] = {}
        self._accepts: dict[int, AcceptReceipt] = {}

    # -- field/port validation -------------------------------------------

    def _claim(self, name: str):
        claim = self.env.bundle.claims.get(name)
        if claim is None:
            raise BundleDesignError(
                f"missing field: real DUT leaf {name!r} required by the transaction API"
            )
        return claim

    def _build_plan(self, request: TransactionRequest) -> Mapping[str, int]:
        """Stage one lane's legal producer payload; other lanes explicitly idle."""

        if self.env.execution is None:
            raise DispatchEnvError(
                "issue requires an entered Execution; use the env fixture"
            )
        if request.lane not in self.env.lanes:
            raise TransactionRequestError(
                f"lane {request.lane} is not exported by this DUT; "
                f"exported lanes are {self.env.lanes}"
            )
        from_bits = self._claim(f"io_fromRename_{request.lane}_bits_fuType")
        rename_bits = self._claim(f"io_renameIn_{request.lane}_bits_fuType")
        for claim in (from_bits, rename_bits):
            if claim.direction != "in":
                raise BundleDesignError(
                    f"field {claim.name!r} is an output; the transaction API "
                    "cannot drive it"
                )
            if request.fu_type >= (1 << claim.width):
                raise TransactionRequestError(
                    f"fu_type={request.fu_type} does not fit the real "
                    f"{claim.width}-bit field {claim.name!r}"
                )
        plan = dict(self.env.driver.current())
        for other in self.env.lanes:
            plan[f"io_fromRename_{other}_valid"] = 0
            plan[f"io_renameIn_{other}_valid"] = 0
        # The uop-presented valid is what the DUT accepts; the io_renameIn view
        # is the producer-side group release preselection input.  Both are the
        # same producer's consistent view of this one lane, never two offers.
        plan[f"io_fromRename_{request.lane}_valid"] = 1
        plan[f"io_renameIn_{request.lane}_valid"] = 1
        plan[f"io_renameIn_{request.lane}_bits_fuType"] = request.fu_type
        plan[f"io_fromRename_{request.lane}_bits_fuType"] = request.fu_type
        return plan

    # -- lifecycle --------------------------------------------------------

    async def issue(self, request: TransactionRequest | Mapping[str, Any]) -> IssueReceipt:
        """Present one legal uop for one edge; return the presentation receipt."""

        req = _coerce_request(request)
        if req.uid in self.env._offered:
            raise TransactionRequestError(
                f"uid {req.uid} was already issued; a uid identifies exactly "
                "one request"
            )
        plan = self._build_plan(req)
        self.env._offered[req.uid] = DispatchOffer(
            uid=req.uid, lane=req.lane, fu_type=req.fu_type
        )
        self.env.driver.stage(plan)
        snapshot = (await self.env._advance(1))[0]
        receipt = IssueReceipt(
            request=req,
            tick=snapshot.tick,
            snapshot=snapshot,
            accepted_at_issue=snapshot.accepted_lane(req.lane),
        )
        self._pending[req.uid] = _PendingTransaction(req, plan, receipt)
        return receipt

    async def accept(self, issue_receipt: IssueReceipt,
                     max_cycles: int = 32) -> AcceptReceipt:
        """Hold the issued payload and return only on a real accept edge."""

        if not isinstance(issue_receipt, IssueReceipt):
            raise TypeError("accept expects the IssueReceipt returned by issue()")
        if max_cycles <= 0:
            raise ValueError("max_cycles must be positive")
        uid = issue_receipt.request.uid
        pending = self._pending.get(uid)
        if pending is None or pending.issue_receipt is not issue_receipt:
            raise DispatchEnvError(
                f"no outstanding issue for uid {uid}; accept must receive its own "
                "issue receipt"
            )
        req = pending.request
        snapshot = issue_receipt.snapshot
        accepted = issue_receipt.accepted_at_issue
        if not accepted:
            for _ in range(max_cycles):
                snapshot = (await self.env._advance(1))[0]
                if snapshot.accepted_lane(req.lane):
                    accepted = True
                    break
        if not accepted:
            # Return the lane to idle but keep the obligation recorded: finish()
            # must still report the unaccepted uid.
            await self.env._deassert(pending.plan)
            raise TimeoutError(
                f"lane {req.lane} uid {req.uid} was not accepted within "
                f"{max_cycles} held cycles; the offer is still recorded as "
                "outstanding"
            )
        outcome = DispatchAcceptance(
            uid=req.uid,
            lane=req.lane,
            fu_type=req.fu_type,
            accepted=True,
            tick=snapshot.tick,
            snapshot=snapshot,
        )
        self.env._accepted[req.uid] = outcome
        del self._pending[uid]
        receipt = AcceptReceipt(request=req, tick=snapshot.tick, snapshot=snapshot)
        self._accepts[uid] = receipt
        await self.env._deassert(pending.plan)
        return receipt

    def expected_response(self, request: TransactionRequest | Mapping[str, Any]
                          ) -> dict[str, int]:
        """Spec-derived expected ROB enqueue answer for one accepted uop."""

        req = _coerce_request(request)
        expected: dict[str, int] = {}
        for lane in self.env.lanes:
            # ROB-VALID: io_enqRob_req_n_valid = firedVec_n.  A single-lane
            # offer is fired on its own lane and not fired on any other lane.
            expected[f"io_enqRob_req_{lane}_valid"] = 1 if lane == req.lane else 0
        return expected

    def response(self, accept_receipt: AcceptReceipt) -> ResponseReceipt:
        """Compare the accepted uop's same-edge DUT answer with the oracle map."""

        if not isinstance(accept_receipt, AcceptReceipt):
            raise TypeError("response expects the AcceptReceipt returned by accept()")
        req = accept_receipt.request
        expected = self.expected_response(req)
        for name in expected:
            claim = self._claim(name)
            if claim.direction != "out":
                raise BundleDesignError(
                    f"field {name!r} is an input; response must compare a DUT output"
                )
        observed = {
            name: accept_receipt.snapshot.get(name) for name in expected
        }
        self.env.checker.check_fields(expected=expected, actual=observed)
        return ResponseReceipt(
            request=req,
            tick=accept_receipt.tick,
            expected=MappingProxyType(expected),
            observed=MappingProxyType(observed),
        )

    async def finish(self, observe_cycles: int = 0) -> FinishReceipt:
        """Audit settlement; refuse to clear or hide any outstanding offer."""

        if observe_cycles < 0:
            raise ValueError("observe_cycles must be non-negative")
        outstanding = sorted(self._pending)
        if outstanding:
            raise DispatchEnvError(
                f"finish: {len(outstanding)} issued transaction(s) were never "
                f"accepted: uid={outstanding}; obligations are not cleared"
            )
        ledger = await self.env.finish(observe_cycles)
        if ledger["offered_not_accepted"]:
            raise DispatchEnvError(
                "finish: ledger still reports "
                f"offered_not_accepted={ledger['offered_not_accepted']} "
                f"(offered={ledger['offered']}, accepted={ledger['accepted']})"
            )
        return FinishReceipt(
            ledger=MappingProxyType(dict(ledger)),
            accepted_uids=tuple(sorted(self._accepts)),
        )
