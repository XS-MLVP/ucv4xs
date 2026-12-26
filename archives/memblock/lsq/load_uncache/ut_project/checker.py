"""Independent comparison and protocol-obligation checker for LoadQueueUncache.

This module owns:
* direct expected/actual comparison through Toffee's Scoreboard (never reads
  live DUT state to build expected);
* per-identity lifecycle obligations (offered -> accepted -> completed or
  cancelled) so an unfinished item cannot silently pass completion;
* the observed bus-hold invariant from verification spec section 4: while
  io_uncache_req_valid=1 and io_uncache_req_ready=0, the request payload must
  remain unchanged on the next rising edge (unless reset is asserted).

Full independent expected-value model for every behavior family is added in a
later stage; this module provides the comparison and obligation facilities the
environment monitor path consumes.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Hashable, Mapping

from toffee import Scoreboard

from transactions import (
    BypassS0ReqPayload,
    RedirectPayload,
    ReqLanePayload,
    UncacheIdRespPayload,
    UncacheRespPayload,
    parse_req_lane,
    parse_redirect,
    parse_uncache_id_resp,
    parse_uncache_resp,
)

__all__ = [
    "CheckerError",
    "ProtocolViolation",
    "ObligationError",
    "CheckerIncompleteError",
    "LedgerCounts",
    "ObligationLedger",
    "ProtocolChecker",
    "UNCACHE_REQ_PAYLOAD_FIELDS",
    "EXCEPTION_VEC_FIELDS",
    "ORACLE_UNVERIFIED_FIELDS",
    "FilterDecision",
    "redirect_covers_request",
    "classify_request",
    "expected_uncache_req_fields",
    "expected_bypass_fields",
    "expected_exception_fields",
    "expected_mmio_busy",
    "IndependentOracle",
    "AgentLedgerError",
    "AgentBinding",
    "AgentLedger",
    "RequestLifecycle",
    "TransactionTimeout",
    "AcceptanceTimeout",
    "WakeupTimeout",
    "BypassTimeout",
    "CompletionTimeout",
]

UNCACHE_REQ_PAYLOAD_FIELDS = (
    "bits_robIdx_flag",
    "bits_robIdx_value",
    "bits_robIdx_isFormer",
    "bits_cmd",
    "bits_addr",
    "bits_vaddr",
    "bits_data",
    "bits_mask",
    "bits_id",
    "bits_nc",
    "bits_memBackTypeMM",
)


class CheckerError(AssertionError):
    """Base failure for environment comparison/obligation checks."""


class ProtocolViolation(CheckerError):
    """Observed channel behavior violates the protocol contract."""


class ObligationError(CheckerError):
    """An identity lifecycle transition is invalid or incomplete."""


class CheckerIncompleteError(CheckerError):
    """finish() was called while accepted/offered obligations remain open."""


class TransactionTimeout(CheckerError):
    """A bounded lifecycle wait expired before the required event was observed."""


class AcceptanceTimeout(TransactionTimeout):
    """No io_uncache_req handshake was observed for an offered request."""


class WakeupTimeout(TransactionTimeout):
    """No matching wakeup valid event was observed for a responded entry."""


class BypassTimeout(TransactionTimeout):
    """No matching bypass s1/s2 response was observed after s0Req."""


class CompletionTimeout(TransactionTimeout):
    """No exceptionInfo event closed the consumed transaction obligation."""


@dataclass(frozen=True)
class LedgerCounts:
    offered: int
    accepted: int
    responded: int
    consumed: int
    completed: int
    cancelled: int
    outstanding: int


class ObligationLedger:
    """Per-identity lifecycle ledger.

    States distinguish request launch (offered), external request acceptance
    (accepted), agent response (responded), bypass consumption (consumed) and
    closed completion/cancellation.  Existing direct accepted->complete calls
    remain legal for checker self-checks.
    """

    _TERMINAL = ("completed", "cancelled")

    def __init__(self) -> None:
        self._states: dict[Hashable, str] = {}

    def _require_state(self, identity: Hashable, allowed: tuple[str, ...], action: str) -> str:
        state = self._states.get(identity)
        if state is None:
            raise ObligationError(f"cannot {action} unknown identity {identity!r}")
        if state not in allowed:
            raise ObligationError(
                f"cannot {action} identity {identity!r} from state {state!r}; allowed {allowed}"
            )
        return state

    def offer(self, identity: Hashable) -> None:
        if identity in self._states:
            raise ObligationError(
                f"duplicate offer for identity {identity!r} in state {self._states[identity]!r}"
            )
        self._states[identity] = "offered"

    def accept(self, identity: Hashable) -> None:
        self._require_state(identity, ("offered",), "accept")
        self._states[identity] = "accepted"

    def respond(self, identity: Hashable) -> None:
        self._require_state(identity, ("accepted",), "respond")
        self._states[identity] = "responded"

    def consume(self, identity: Hashable) -> None:
        self._require_state(identity, ("responded",), "consume")
        self._states[identity] = "consumed"

    def complete(self, identity: Hashable) -> None:
        self._require_state(identity, ("accepted", "responded", "consumed"), "complete")
        self._states[identity] = "completed"

    def cancel(self, identity: Hashable) -> None:
        self._require_state(
            identity,
            ("offered", "accepted", "responded", "consumed"),
            "cancel",
        )
        self._states[identity] = "cancelled"

    def state_of(self, identity: Hashable) -> str | None:
        return self._states.get(identity)

    def outstanding(self) -> tuple[Hashable, ...]:
        return tuple(
            identity
            for identity, state in self._states.items()
            if state not in self._TERMINAL
        )

    def counts(self) -> LedgerCounts:
        values = list(self._states.values())
        return LedgerCounts(
            offered=sum(1 for state in values if state == "offered"),
            accepted=sum(1 for state in values if state == "accepted"),
            responded=sum(1 for state in values if state == "responded"),
            consumed=sum(1 for state in values if state == "consumed"),
            completed=sum(1 for state in values if state == "completed"),
            cancelled=sum(1 for state in values if state == "cancelled"),
            outstanding=len(self.outstanding()),
        )

    def assert_settled(self) -> None:
        pending = self.outstanding()
        if pending:
            raise ObligationError(
                f"unsettled obligations remain for identities: {pending!r}"
            )


# ---------------------------------------------------------------------------
# Independent expected values for the minimal legal transaction (stage 9).
# Sources: design spec LQU-FILTER/SORT/ARB/ID/BYPASS/EXCEPTION and verification
# spec sections 2-5.  Every rule here is inferred/open as documented; none of
# these helpers reads DUT state or copies an RTL expression.
# ---------------------------------------------------------------------------

EXCEPTION_VEC_FIELDS: tuple[tuple[str, str], ...] = (
    ("bits_uop_exceptionVec_23", "bits_exceptionVec_23"),
    ("bits_uop_exceptionVec_21", "bits_exceptionVec_21"),
    ("bits_uop_exceptionVec_19", "bits_exceptionVec_19"),
    ("bits_uop_exceptionVec_15", "bits_exceptionVec_15"),
    ("bits_uop_exceptionVec_13", "bits_exceptionVec_13"),
    ("bits_uop_exceptionVec_7", "bits_exceptionVec_7"),
    ("bits_uop_exceptionVec_6", "bits_exceptionVec_6"),
    ("bits_uop_exceptionVec_5", "bits_exceptionVec_5"),
    ("bits_uop_exceptionVec_4", "bits_exceptionVec_4"),
    ("bits_uop_exceptionVec_3", "bits_exceptionVec_3"),
)

# Request output fields intentionally not compared as oracle:
# * bits_mask: 16-bit input -> 8-bit output mapping is open (ARB-MASK-MAP).
# * bits_data: Chisel DontCare / generated constant 0 consumer need open
#   (OBS-REQDATA); not a valid store-data expectation.
# * bits_id: legal range 0..15 and identity binding are checked, but the exact
#   slot number is chosen by the DUT freelist (internal slot observation gap).
ORACLE_UNVERIFIED_FIELDS: tuple[str, ...] = (
    "bits_mask",
    "bits_data",
    "bits_id",
)

# Response error/nderr -> exported exceptionVec_5/exceptionVec_19 mapping is
# not stated in the provided design/verification docs (only "including
# response error mapping bits").  For non-clean responses these two vector
# bits are excluded from the minimal oracle and recorded as residual rather
# than inferred from RTL.
ORACLE_ERROR_VECTOR_BITS: tuple[str, ...] = (
    "bits_exceptionVec_5",
    "bits_exceptionVec_19",
)


@dataclass(frozen=True)
class FilterDecision:
    """Independent admission/filter predicate outcome for one request lane."""

    admitted: bool
    reason: str
    detail: str = ""


def redirect_covers_request(
    redirect: RedirectPayload | Mapping[str, Any],
    request: ReqLanePayload | Mapping[str, Any],
    *,
    relation: str = "exact",
) -> bool:
    """Candidate current-pipe redirect cover relation (inferred).

    Only exact ROB identity match is defined for the minimal legal API.  The
    older-identity relation and the 1/2-cycle history window remain open in
    verification spec FILTER-REDIRECT-WINDOW / RB-REDIRECT-WINDOW.
    """
    redir = parse_redirect(redirect)
    req = parse_req_lane(request)
    if not redir.valid or not req.valid:
        return False
    if relation != "exact":
        raise ValueError(f"unsupported redirect cover relation {relation!r}; only exact")
    return (
        redir.bits_robIdx_flag == req.bits_uop_robIdx_flag
        and redir.bits_robIdx_value == req.bits_uop_robIdx_value
        and redir.bits_robIdx_isFormer == req.bits_uop_robIdx_isFormer
    )


def classify_request(
    request: ReqLanePayload | Mapping[str, Any],
    *,
    redirect: RedirectPayload | Mapping[str, Any] | None = None,
) -> FilterDecision:
    """Independent filter predicate from design spec LQU-FILTER (inferred)."""
    req = parse_req_lane(request)
    if not req.valid:
        return FilterDecision(False, "invalid_lane", "valid=0 lane is ignored")
    if any(getattr(req, field_name) for field_name in EXCEPTION_VEC_FIELDS_SOURCE):
        return FilterDecision(False, "filter_exception", "exported exception bit set")
    if req.bits_rep_info_need_rep and not req.bits_rep_info_cause_0:
        return FilterDecision(False, "filter_need_rep", "need_rep=1 and cause_0=0")
    if not req.bits_nc and not req.bits_mmio:
        return FilterDecision(False, "filter_no_nc_mmio", "neither NC nor MMIO")
    if req.bits_nc and req.bits_mmio:
        return FilterDecision(
            False,
            "deferred_nc_mmio_both",
            "nc=1&mmio=1 legal domain unconfirmed (FILTER-NC-MMIO-BOTH)",
        )
    if redirect is not None and redirect_covers_request(redirect, req):
        return FilterDecision(False, "filter_redirect", "current-pipe redirect covers robIdx")
    return FilterDecision(True, "admit", "candidate legal admitted request")


EXCEPTION_VEC_FIELDS_SOURCE: tuple[str, ...] = tuple(src for src, _ in EXCEPTION_VEC_FIELDS)


def expected_uncache_req_fields(request: ReqLanePayload | Mapping[str, Any]) -> dict[str, int]:
    """Expected io_uncache_req payload fields from the input request only.

    Source: design spec LQU-ARB/ARB-REQ-FIELDS (inferred): robIdx comes from
    uop_robIdx, addr=paddr, vaddr=vaddr, cmd=M_XRD=0, nc/mmio attributes kept.
    mask/data/id are listed in ORACLE_UNVERIFIED_FIELDS and excluded here.
    """
    req = parse_req_lane(request)
    return {
        "bits_robIdx_flag": req.bits_uop_robIdx_flag,
        "bits_robIdx_value": req.bits_uop_robIdx_value,
        "bits_robIdx_isFormer": req.bits_uop_robIdx_isFormer,
        "bits_cmd": 0,
        "bits_addr": req.bits_paddr,
        "bits_vaddr": req.bits_vaddr,
        "bits_nc": req.bits_nc,
        "bits_memBackTypeMM": req.bits_memBackTypeMM,
    }


def expected_bypass_fields(
    request: ReqLanePayload | Mapping[str, Any],
    *,
    data: int,
    error: int,
    nderr: int,
) -> dict[str, int]:
    """Expected bypass s1/s2 fields from request + external response ledger.

    Source: design spec LQU-BYPASS/BYP-RESP-FIELDS (inferred): s1 paddr is the
    request paddr, s2 data replicates the 64-bit response into both 128-bit
    halves, nderr follows response nderr and derr follows response error.
    """
    req = parse_req_lane(request)
    if isinstance(data, bool) or not isinstance(data, int) or not 0 <= data < (1 << 64):
        raise ObligationError(f"response data must fit 64 bits, got {data!r}")
    if error not in (0, 1) or nderr not in (0, 1):
        raise ObligationError(f"error/nderr must be 0 or 1, got error={error!r} nderr={nderr!r}")
    data64 = data & ((1 << 64) - 1)
    return {
        "s1_paddr": req.bits_paddr & ((1 << 48) - 1),
        "s2_data": data64 | (data64 << 64),
        "s2_nderr": nderr,
        "s2_derr": error,
    }


def expected_exception_fields(request: ReqLanePayload | Mapping[str, Any]) -> dict[str, int]:
    """Expected io_exceptionInfo fields from the original request metadata.

    Source: design spec LQU-EXCEPTION/EXC-META (inferred): vaddr is the 64-bit
    fullva (not the 50-bit request vaddr), gpaddr is compared on the actual
    64-bit port while the 50-bit documentation conflict stays open, and the
    exported exception vector plus robIdx/isHyper/VSnonLeaf come from the
    original uop.  Error-response -> exception vector mapping is not defined
    for non-clean responses and remains for the model stage; this minimal
    oracle assumes a clean response (error=0, nderr=0).
    """
    req = parse_req_lane(request)
    fields: dict[str, int] = {
        "bits_robIdx_flag": req.bits_uop_robIdx_flag,
        "bits_robIdx_value": req.bits_uop_robIdx_value,
        "bits_robIdx_isFormer": req.bits_uop_robIdx_isFormer,
        "bits_vaddr": req.bits_fullva,
        "bits_gpaddr": req.bits_gpaddr,
        "bits_isHyper": req.bits_isHyper,
        "bits_isForVSnonLeafPTE": req.bits_isForVSnonLeafPTE,
    }
    for source_field, output_field in EXCEPTION_VEC_FIELDS:
        fields[output_field] = getattr(req, source_field)
    return fields


def expected_mmio_busy(active_mmio_entries: int) -> int:
    """Stable-interval mmioBusy property: high iff an MMIO entry is active.

    Exact transition-cycle latency remains open (IDLE-MMIO-BUSY gap); this
    property is only valid on stable intervals, not transition beats.
    """
    if isinstance(active_mmio_entries, bool) or not isinstance(active_mmio_entries, int):
        raise ValueError("active_mmio_entries must be an integer")
    if active_mmio_entries < 0:
        raise ValueError("active_mmio_entries must be non-negative")
    return 1 if active_mmio_entries else 0


class IndependentOracle:
    """Bundle of independent minimal-legal expected-value helpers."""

    unverified_fields = ORACLE_UNVERIFIED_FIELDS

    @staticmethod
    def classify(request: Any, *, redirect: Any = None) -> FilterDecision:
        return classify_request(request, redirect=redirect)

    @staticmethod
    def expected_request(request: Any) -> dict[str, int]:
        return expected_uncache_req_fields(request)

    @staticmethod
    def expected_bypass(request: Any, *, data: int, error: int, nderr: int) -> dict[str, int]:
        return expected_bypass_fields(request, data=data, error=error, nderr=nderr)

    @staticmethod
    def expected_exception(request: Any) -> dict[str, int]:
        return expected_exception_fields(request)

    @staticmethod
    def expected_exception_for_response(
        request: Any, *, error: int = 0, nderr: int = 0
    ) -> tuple[dict[str, int], tuple[str, ...]]:
        fields = expected_exception_fields(request)
        unverified: list[str] = []
        if error or nderr:
            for bit in ORACLE_ERROR_VECTOR_BITS:
                fields.pop(bit, None)
                unverified.append(bit)
        return fields, tuple(unverified)

    @staticmethod
    def expected_mmio_busy(active_mmio_entries: int) -> int:
        return expected_mmio_busy(active_mmio_entries)


class AgentLedgerError(CheckerError):
    """External uncache agent ledger transition is invalid."""


@dataclass
class AgentBinding:
    """One independent external-agent mid->sid binding and returned response."""

    mid: int
    sid: int
    bound_tick: int
    data: int | None = None
    error: int = 0
    nderr: int = 0
    responded_tick: int | None = None
    released_tick: int | None = None


class AgentLedger:
    """Independent external uncache agent ledger (mid->sid, resp by sid).

    Source: design spec LQU-ID and verification spec section 5.  Only mid
    0..15 map to real entries; 16..127 are recorded as ignored protocol-domain
    values and never bound.  Multiple mids may share one sid (merge); a
    responded active binding blocks overlapping sid reuse until released
    because REUSE-OVERLAP is open/deferred.
    """

    LEGAL_MID_MAX = 15
    LEGAL_SID_MAX = 15

    def __init__(self) -> None:
        self._active: dict[int, AgentBinding] = {}
        self.history: list[AgentBinding] = []
        self.ignored_out_of_range: list[tuple[int, int, int]] = []
        self.unmatched_responses: list[tuple[int, int]] = []

    def validate_bind(
        self, mid: int, sid: int, *, allow_overlap: bool = False
    ) -> None:
        if isinstance(mid, bool) or not isinstance(mid, int) or not 0 <= mid < (1 << 7):
            raise AgentLedgerError(f"idResp mid must fit 7 bits, got {mid!r}")
        if isinstance(sid, bool) or not isinstance(sid, int) or not 0 <= sid <= self.LEGAL_SID_MAX:
            raise AgentLedgerError(f"idResp sid must fit 4 bits, got {sid!r}")
        if mid > self.LEGAL_MID_MAX:
            return
        if mid in self._active:
            raise AgentLedgerError(
                f"mid {mid} already has an active binding to sid {self._active[mid].sid}"
            )
        same_sid = [binding for binding in self._active.values() if binding.sid == sid]
        if same_sid and any(binding.responded_tick is not None for binding in same_sid):
            if not allow_overlap:
                raise AgentLedgerError(
                    f"sid {sid} reuse overlaps responded active binding(s) "
                    f"mid {[binding.mid for binding in same_sid]}; "
                    "REUSE-OVERLAP contract is open"
                )

    def bind(
        self, mid: int, sid: int, tick: int = -1, *, allow_overlap: bool = False
    ) -> AgentBinding | None:
        self.validate_bind(mid, sid, allow_overlap=allow_overlap)
        if mid > self.LEGAL_MID_MAX:
            self.ignored_out_of_range.append((mid, sid, tick))
            return None
        binding = AgentBinding(mid=mid, sid=sid, bound_tick=tick)
        self._active[mid] = binding
        self.history.append(binding)
        return binding

    def binding_for_mid(self, mid: int) -> AgentBinding | None:
        return self._active.get(mid)

    def bindings_for_sid(self, sid: int) -> tuple[AgentBinding, ...]:
        return tuple(
            sorted(
                (binding for binding in self._active.values() if binding.sid == sid),
                key=lambda binding: binding.mid,
            )
        )

    def validate_response(self, sid: int, data: int, error: int, nderr: int) -> None:
        if isinstance(sid, bool) or not isinstance(sid, int) or not 0 <= sid <= self.LEGAL_SID_MAX:
            raise AgentLedgerError(f"resp sid must fit 4 bits, got {sid!r}")
        if isinstance(data, bool) or not isinstance(data, int) or not 0 <= data < (1 << 64):
            raise AgentLedgerError(f"resp data must fit 64 bits, got {data!r}")
        if error not in (0, 1) or nderr not in (0, 1):
            raise AgentLedgerError(
                f"resp error/nderr must be 0 or 1, got error={error!r} nderr={nderr!r}"
            )
        targets = self.bindings_for_sid(sid)
        if targets and any(binding.responded_tick is not None for binding in targets):
            raise AgentLedgerError(
                f"duplicate response for sid {sid}; protocol out-of-domain (ID-PROTOCOL-DUP)"
            )

    def respond(
        self, sid: int, data: int, error: int, nderr: int, tick: int = -1
    ) -> tuple[AgentBinding, ...]:
        self.validate_response(sid, data, error, nderr)
        targets = self.bindings_for_sid(sid)
        if not targets:
            self.unmatched_responses.append((sid, tick))
            return ()
        for binding in targets:
            binding.data = data
            binding.error = error
            binding.nderr = nderr
            binding.responded_tick = tick
        return targets

    def release_mid(self, mid: int, tick: int = -1) -> AgentBinding | None:
        binding = self._active.pop(mid, None)
        if binding is not None:
            binding.released_tick = tick
        return binding

    def active_bindings(self) -> tuple[AgentBinding, ...]:
        return tuple(sorted(self._active.values(), key=lambda binding: binding.mid))


@dataclass
class RequestLifecycle:
    """Observed lifecycle of one offered request identity."""

    uid: Hashable
    lane: int
    request: ReqLanePayload
    offered_tick: int = -1
    state: str = "offered"
    accepted_tick: int | None = None
    accepted_payload: dict[str, int] | None = None
    mid: int | None = None
    bound_tick: int | None = None
    responded_tick: int | None = None
    wakeup_tick: int | None = None
    consumed_tick: int | None = None
    exception_tick: int | None = None
    completed_tick: int | None = None
    cancelled_tick: int | None = None


def request_match_key(request: ReqLanePayload) -> tuple[int, ...]:
    """Fields identifying an offered request in the observed uncache_req output."""
    return (
        request.bits_uop_robIdx_flag,
        request.bits_uop_robIdx_value,
        request.bits_uop_robIdx_isFormer,
        request.bits_paddr,
        request.bits_vaddr,
        request.bits_nc,
        request.bits_memBackTypeMM,
    )


class ProtocolChecker:
    """Scoreboard comparison plus protocol invariants on immutable snapshots.

    observe() is the single consumption path for every same-edge snapshot:
    it enforces the uncache_req valid&&!ready hold invariant, advances the
    independent agent ledger and per-identity request lifecycles, and compares
    observed request/response/exception payloads against independent expected
    values computed only from the offered request and agent ledger.
    """

    def __init__(self, name: str = "loadqueueuncache") -> None:
        self.name = name
        self.scoreboard = Scoreboard(name)
        self.ledger = ObligationLedger()
        self.oracle = IndependentOracle()
        self.agent = AgentLedger()
        self.requests: dict[Hashable, RequestLifecycle] = {}
        self._match_index: dict[tuple[int, ...], Hashable] = {}
        self.events: deque[dict[str, Any]] = deque(maxlen=512)
        self.unexpected_events: list[dict[str, Any]] = []
        self._pending_bypass: dict[int, dict[str, Any]] = {}
        self.mmio_busy_history: deque[tuple[int, int]] = deque(maxlen=256)
        self.observed_cycles = 0
        self.last_tick = -1
        self._previous: Mapping[str, Any] | None = None

    # -- comparison helpers -------------------------------------------------

    def check(self, expected: Any, actual: Any, *, context: Any = None) -> None:
        """Compare one expected/actual pair using the Toffee Scoreboard."""
        self.scoreboard.check(expected=expected, actual=actual, context=context)

    def _check_fields(self, label: str, expected: Mapping[str, int], actual: Mapping[str, Any]) -> None:
        actual_subset = {field: actual.get(field) for field in expected}
        try:
            self.scoreboard.check(expected=dict(expected), actual=actual_subset)
        except AssertionError as error:
            raise ProtocolViolation(f"{label}: {error}") from error

    def _record_event(self, kind: str, tick: int, **fields: Any) -> dict[str, Any]:
        event = {"kind": kind, "tick": tick}
        event.update(fields)
        self.events.append(event)
        return event

    # -- lifecycle registration --------------------------------------------

    def register_offer(
        self,
        uid: Hashable,
        lane: int,
        request: ReqLanePayload | Mapping[str, Any],
        offered_tick: int = -1,
    ) -> RequestLifecycle:
        """Register one request launch/offer (distinct from acceptance)."""
        req = parse_req_lane(request)
        if isinstance(lane, bool) or not isinstance(lane, int) or lane not in (0, 1, 2):
            raise ObligationError(f"request lane must be 0..2, got {lane!r}")
        if uid in self.requests:
            raise ObligationError(f"duplicate request uid {uid!r}")
        key = request_match_key(req)
        for existing in self.requests.values():
            if existing.state not in ("completed", "cancelled") and request_match_key(existing.request) == key:
                raise ObligationError(
                    f"offered request identity {key!r} duplicates active uid {existing.uid!r}"
                )
        self.ledger.offer(uid)
        lifecycle = RequestLifecycle(
            uid=uid, lane=lane, request=req, offered_tick=offered_tick
        )
        self.requests[uid] = lifecycle
        self._match_index[key] = uid
        return lifecycle

    def set_offered_tick(self, uid: Hashable, tick: int) -> None:
        lifecycle = self.requests.get(uid)
        if lifecycle is None:
            raise ObligationError(f"unknown request uid {uid!r}")
        lifecycle.offered_tick = tick

    def register_bypass(
        self,
        uid: Hashable,
        lane: int,
        request: ReqLanePayload | Mapping[str, Any],
        *,
        data: int,
        error: int,
        nderr: int,
    ) -> dict[str, Any]:
        """Register an expected bypass s1/s2 response before driving s0Req."""
        lifecycle = self.requests.get(uid)
        if lifecycle is None:
            raise ObligationError(f"unknown request uid {uid!r}")
        if lifecycle.state != "responded":
            raise ObligationError(
                f"cannot consume uid {uid!r} from state {lifecycle.state!r}; "
                "agent response must be returned first"
            )
        if isinstance(lane, bool) or not isinstance(lane, int) or lane not in (0, 1, 2):
            raise ObligationError(f"bypass lane must be 0..2, got {lane!r}")
        if lane in self._pending_bypass:
            raise ObligationError(f"bypass lane {lane} already has a pending request")
        expected = expected_bypass_fields(request, data=data, error=error, nderr=nderr)
        pending = {
            "uid": uid,
            "lane": lane,
            "expected": expected,
            "s0_tick": None,
            "s1_tick": None,
            "s2_tick": None,
            "s1_seen": False,
            "s2_seen": False,
            "paddr": None,
            "data": None,
            "nderr": None,
            "derr": None,
        }
        self._pending_bypass[lane] = pending
        return pending

    def finish_bypass(self, lane: int) -> dict[str, Any]:
        pending = self._pending_bypass.pop(lane, None)
        if pending is None:
            raise ObligationError(f"no pending bypass on lane {lane}")
        return pending

    # -- snapshot observation ----------------------------------------------

    def _on_id_resp(self, tick: int, payload: Mapping[str, Any]) -> None:
        mid = int(payload["bits_mid"])
        sid = int(payload["bits_sid"])
        binding = self.agent.bind(mid, sid, tick)
        if binding is not None:
            for lifecycle in self.requests.values():
                if lifecycle.mid == mid and lifecycle.state == "accepted":
                    lifecycle.bound_tick = tick
        self._record_event("id_resp", tick, mid=mid, sid=sid, bound=binding is not None)

    def _on_resp(self, tick: int, payload: Mapping[str, Any]) -> None:
        sid = int(payload["bits_id"])
        data = int(payload["bits_data"])
        error = int(payload["bits_error"])
        nderr = int(payload["bits_nderr"])
        bindings = self.agent.respond(sid, data, error, nderr, tick)
        mids = [binding.mid for binding in bindings]
        for binding in bindings:
            for lifecycle in self.requests.values():
                if (
                    lifecycle.mid == binding.mid
                    and lifecycle.state == "accepted"
                    and lifecycle.responded_tick is None
                ):
                    self.ledger.respond(lifecycle.uid)
                    lifecycle.state = "responded"
                    lifecycle.responded_tick = tick
        self._record_event(
            "resp", tick, sid=sid, data=data, error=error, nderr=nderr, mids=mids
        )

    def _on_uncache_req_fire(self, tick: int, payload: Mapping[str, Any]) -> None:
        key = (
            int(payload["bits_robIdx_flag"]),
            int(payload["bits_robIdx_value"]),
            int(payload["bits_robIdx_isFormer"]),
            int(payload["bits_addr"]),
            int(payload["bits_vaddr"]),
            int(payload["bits_nc"]),
            int(payload["bits_memBackTypeMM"]),
        )
        uid = self._match_index.get(key)
        lifecycle = self.requests.get(uid) if uid is not None else None
        if lifecycle is None or lifecycle.state != "offered":
            event = self._record_event(
                "unexpected_uncache_req_fire", tick, payload=dict(payload)
            )
            self.unexpected_events.append(event)
            raise ProtocolViolation(
                f"tick {tick}: io_uncache_req handshake does not match any offered "
                f"request in state offered (key={key!r}, payload={dict(payload)!r})"
            )
        expected = expected_uncache_req_fields(lifecycle.request)
        self._check_fields(
            f"tick {tick} uid {uid!r} io_uncache_req", expected, payload
        )
        mid = int(payload["bits_id"])
        if not 0 <= mid <= AgentLedger.LEGAL_MID_MAX:
            raise ProtocolViolation(
                f"tick {tick}: io_uncache_req bits_id {mid} outside legal mid range 0..15"
            )
        for other in self.requests.values():
            if (
                other.uid != uid
                and other.state not in ("completed", "cancelled")
                and other.mid == mid
            ):
                raise ProtocolViolation(
                    f"tick {tick}: io_uncache_req bits_id {mid} duplicates active "
                    f"uid {other.uid!r}"
                )
        self.ledger.accept(uid)
        lifecycle.state = "accepted"
        lifecycle.accepted_tick = tick
        lifecycle.accepted_payload = {str(k): int(v) for k, v in payload.items()}
        lifecycle.mid = mid
        self._record_event(
            "uncache_req_fire", tick, uid=uid, mid=mid, payload=dict(payload)
        )

    def _on_wakeup(self, tick: int, kind: str, payload: Mapping[str, Any]) -> None:
        flag = int(payload["bits_flag"])
        value = int(payload["bits_value"])
        matched_uid: Hashable | None = None
        for lifecycle in self.requests.values():
            req = lifecycle.request
            type_ok = bool(req.bits_mmio) if kind == "mmio" else bool(req.bits_nc)
            if (
                lifecycle.state == "responded"
                and type_ok
                and req.bits_uop_lqIdx_flag == flag
                and req.bits_uop_lqIdx_value == value
            ):
                matched_uid = lifecycle.uid
                if lifecycle.wakeup_tick is None:
                    lifecycle.wakeup_tick = tick
                break
        self._record_event(
            f"{kind}_wakeup", tick, uid=matched_uid, flag=flag, value=value
        )

    def _on_bypass_s1(self, tick: int, lane: int, payload: Mapping[str, Any]) -> None:
        paddr = int(payload["bits_paddr"])
        pending = self._pending_bypass.get(lane)
        if pending is None:
            self._record_event("bypass_s1", tick, lane=lane, paddr=paddr, uid=None)
            return
        if pending["s1_seen"]:
            self._record_event(
                "bypass_s1_extra", tick, lane=lane, paddr=paddr, uid=pending["uid"]
            )
            return
        self._check_fields(
            f"tick {tick} lane {lane} bypass s1 paddr",
            {"bits_paddr": pending["expected"]["s1_paddr"]},
            payload,
        )
        pending["s1_seen"] = True
        pending["s1_tick"] = tick
        pending["paddr"] = paddr
        self._record_event(
            "bypass_s1", tick, lane=lane, paddr=paddr, uid=pending["uid"]
        )

    def _on_bypass_s2(self, tick: int, lane: int, payload: Mapping[str, Any]) -> None:
        data = int(payload["bits_data"])
        nderr = int(payload["bits_nderr"])
        derr = int(payload["bits_derr"])
        pending = self._pending_bypass.get(lane)
        if pending is None:
            self._record_event(
                "bypass_s2", tick, lane=lane, data=data, nderr=nderr, derr=derr, uid=None
            )
            return
        if pending["s2_seen"]:
            self._record_event(
                "bypass_s2_extra",
                tick,
                lane=lane,
                data=data,
                nderr=nderr,
                derr=derr,
                uid=pending["uid"],
            )
            return
        self._check_fields(
            f"tick {tick} lane {lane} bypass s2",
            {
                "bits_data": pending["expected"]["s2_data"],
                "bits_nderr": pending["expected"]["s2_nderr"],
                "bits_derr": pending["expected"]["s2_derr"],
            },
            payload,
        )
        pending["s2_seen"] = True
        pending["s2_tick"] = tick
        pending["data"] = data
        pending["nderr"] = nderr
        pending["derr"] = derr
        uid = pending["uid"]
        lifecycle = self.requests.get(uid)
        if lifecycle is not None and lifecycle.state == "responded":
            self.ledger.consume(uid)
            lifecycle.state = "consumed"
            lifecycle.consumed_tick = tick
        self._record_event(
            "bypass_s2",
            tick,
            lane=lane,
            data=data,
            nderr=nderr,
            derr=derr,
            uid=uid,
        )

    def _on_exception_info(self, tick: int, payload: Mapping[str, Any]) -> None:
        rob_flag = int(payload["bits_robIdx_flag"])
        rob_value = int(payload["bits_robIdx_value"])
        rob_former = int(payload["bits_robIdx_isFormer"])
        matched = None
        bypass_started = {
            pending["uid"]
            for pending in self._pending_bypass.values()
            if pending.get("s0_tick") is not None
        }
        for lifecycle in self.requests.values():
            req = lifecycle.request
            consumption_started = (
                lifecycle.state == "consumed" or lifecycle.uid in bypass_started
            )
            if (
                lifecycle.state in ("responded", "consumed")
                and consumption_started
                and lifecycle.exception_tick is None
                and req.bits_uop_robIdx_flag == rob_flag
                and req.bits_uop_robIdx_value == rob_value
                and req.bits_uop_robIdx_isFormer == rob_former
            ):
                matched = lifecycle
                break
        if matched is None:
            event = self._record_event(
                "unexpected_exception_info", tick, payload=dict(payload)
            )
            self.unexpected_events.append(event)
            return
        error = nderr = 0
        if matched.mid is not None:
            binding = self.agent.binding_for_mid(matched.mid)
            if binding is not None:
                error, nderr = binding.error, binding.nderr
        expected, unverified = self.oracle.expected_exception_for_response(
            matched.request, error=error, nderr=nderr
        )
        self._check_fields(
            f"tick {tick} uid {matched.uid!r} exceptionInfo", expected, payload
        )
        matched.exception_tick = tick
        self._record_event(
            "exception_info",
            tick,
            uid=matched.uid,
            payload=dict(payload),
            unverified_vector_bits=unverified,
        )

    def observe(self, tick: int, plain: Mapping[str, Any]) -> None:
        """Consume one same-edge all-channel snapshot and enforce bus hold."""
        self.observed_cycles += 1
        self.last_tick = tick
        previous = self._previous
        if previous is not None:
            prev_reset = bool(previous.get("reset", 0))
            cur_reset = bool(plain.get("reset", 0))
            if not prev_reset and not cur_reset:
                prev_req = previous.get("uncache_req")
                prev_ready = previous.get("uncache_req_ready")
                cur_req = plain.get("uncache_req")
                if (
                    isinstance(prev_req, Mapping)
                    and prev_req.get("valid") == 1
                    and prev_ready == 0
                ):
                    if not isinstance(cur_req, Mapping) or cur_req.get("valid") != 1:
                        raise ProtocolViolation(
                            f"tick {tick}: io_uncache_req_valid dropped while ready=0 "
                            f"(previous payload={dict(prev_req)!r})"
                        )
                    changed = [
                        field
                        for field in UNCACHE_REQ_PAYLOAD_FIELDS
                        if cur_req.get(field) != prev_req.get(field)
                    ]
                    if changed:
                        raise ProtocolViolation(
                            f"tick {tick}: io_uncache_req payload changed while ready=0: "
                            + ", ".join(
                                f"{field} {prev_req.get(field)!r}->{cur_req.get(field)!r}"
                                for field in changed
                            )
                        )

        id_resp = plain.get("uncache_id_resp")
        if isinstance(id_resp, Mapping) and id_resp.get("valid") == 1:
            self._on_id_resp(tick, id_resp)

        resp = plain.get("uncache_resp")
        if isinstance(resp, Mapping) and resp.get("valid") == 1:
            self._on_resp(tick, resp)

        uncache_req = plain.get("uncache_req")
        if (
            isinstance(uncache_req, Mapping)
            and uncache_req.get("valid") == 1
            and plain.get("uncache_req_ready") == 1
        ):
            self._on_uncache_req_fire(tick, uncache_req)

        mmio_wakeup = plain.get("mmio_wakeup")
        if isinstance(mmio_wakeup, Mapping) and mmio_wakeup.get("valid") == 1:
            self._on_wakeup(tick, "mmio", mmio_wakeup)

        nc_wakeup = plain.get("nc_wakeup")
        if isinstance(nc_wakeup, Mapping) and nc_wakeup.get("valid") == 1:
            self._on_wakeup(tick, "nc", nc_wakeup)

        for lane in range(3):
            s0 = plain.get(f"bypass_{lane}_s0req")
            if isinstance(s0, Mapping) and s0.get("valid") == 1:
                pending = self._pending_bypass.get(lane)
                if pending is not None and pending["s0_tick"] is None:
                    pending["s0_tick"] = tick
                self._record_event(
                    "bypass_s0", tick, lane=lane, payload=dict(s0)
                )
            s1 = plain.get(f"bypass_{lane}_s1resp")
            if isinstance(s1, Mapping) and s1.get("valid") == 1:
                self._on_bypass_s1(tick, lane, s1)
            s2 = plain.get(f"bypass_{lane}_s2resp")
            if isinstance(s2, Mapping) and s2.get("valid") == 1:
                self._on_bypass_s2(tick, lane, s2)

        rollback = plain.get("rollback")
        if isinstance(rollback, Mapping) and rollback.get("valid") == 1:
            self._record_event("rollback", tick, payload=dict(rollback))

        exception_info = plain.get("exception_info")
        if isinstance(exception_info, Mapping) and exception_info.get("valid") == 1:
            self._on_exception_info(tick, exception_info)

        mmio_busy = plain.get("mmio_busy")
        if isinstance(mmio_busy, int) and not isinstance(mmio_busy, bool):
            self.mmio_busy_history.append((tick, mmio_busy))

        self._previous = plain

    def status(self) -> dict[str, Any]:
        board = self.scoreboard.status
        ledger = self.ledger.counts()
        return {
            "name": self.name,
            "observed_cycles": self.observed_cycles,
            "last_tick": self.last_tick,
            "scoreboard": {
                "checked": board.checked,
                "passed": board.passed,
                "failed": board.failed,
            },
            "ledger": {
                "offered": ledger.offered,
                "accepted": ledger.accepted,
                "responded": ledger.responded,
                "consumed": ledger.consumed,
                "completed": ledger.completed,
                "cancelled": ledger.cancelled,
                "outstanding": ledger.outstanding,
            },
            "requests": {
                str(uid): {
                    "state": lifecycle.state,
                    "mid": lifecycle.mid,
                    "offered_tick": lifecycle.offered_tick,
                    "accepted_tick": lifecycle.accepted_tick,
                    "bound_tick": lifecycle.bound_tick,
                    "responded_tick": lifecycle.responded_tick,
                    "wakeup_tick": lifecycle.wakeup_tick,
                    "consumed_tick": lifecycle.consumed_tick,
                    "exception_tick": lifecycle.exception_tick,
                    "completed_tick": lifecycle.completed_tick,
                }
                for uid, lifecycle in self.requests.items()
            },
            "agent": {
                "active_bindings": len(self.agent.active_bindings()),
                "ignored_out_of_range_mid": len(self.agent.ignored_out_of_range),
                "unmatched_responses": len(self.agent.unmatched_responses),
            },
            "events": len(self.events),
            "unexpected_events": len(self.unexpected_events),
        }
