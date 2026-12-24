"""Stable, validated transaction API for the MemCtrl environment.

The environment has exactly one clock advancer (the Toffee `Execution` over
`XCommClockBackend(dut.GetXClock())`).  This module never calls `Step` and
never writes a physical pin itself; every method funnels through the existing
single driver and therefore through that one advancer.

Transaction boundaries
----------------------

* **issue** -- build and validate the complete transaction, then record the
  exact input image that will be written.  Nothing has been sampled yet.
* **accept** -- the input image has been present at a rising edge, so the DUT
  has sampled it.  MemCtrl has no `ready` signal: acceptance is the sampling
  edge itself, not a handshake grant.
* **response** -- the first same-contract snapshot after acceptance that
  carries the result.  A combinational `dispatch` response is the accepting
  snapshot; an SSIT `read` response is the next rising edge.  The API never
  polls until a value matches an expectation.
* **end** -- `finish()` / `end()` seals the run, checking outstanding read
  obligations, the idle tail and all recorded contract comparisons.  It does
  not advance the clock, reset the DUT or inject a response.

All inputs are validated before a pin is written.  Unknown keys, missing
required keys, out-of-range lanes and out-of-width values raise a
`MemCtrlApiError` subclass; nothing is silently zero-filled or ignored.
"""

from __future__ import annotations

from collections.abc import Mapping as MappingABC
from dataclasses import dataclass
from types import MappingProxyType
from typing import Optional, Tuple

from .transactions import (
    CsrConfig,
    DispatchReq,
    MemCtrlDrive,
    MemCtrlSnapshot,
    MemPredUpdate,
    ReadLane,
    RedirectPtr,
    SqIdx,
    StoreIssue,
)

#: Sentinel used by the typed convenience methods to report a missing field
#: instead of accepting a dataclass default.
_MISSING = object()

#: Exact required field set for each transaction kind.  A field outside this
#: set is rejected; a field inside it must be supplied explicitly.
FIELD_SPECS = {
    "csr": (
        "lvpred_disable",
        "no_spec_load",
        "storeset_wait_store",
        "lvpred_timeout",
    ),
    "update": ("valid", "ldpc", "stpc"),
    "redirect": ("valid", "first_flag", "second_flag", "value"),
    "store": (
        "lane",
        "valid",
        "ssid",
        "first_flag",
        "second_flag",
        "value",
        "store_set_hit",
    ),
    "dispatch": (
        "lane",
        "valid",
        "isstore",
        "ssid",
        "first_flag",
        "second_flag",
        "value",
    ),
    "read": ("lane", "ren", "raddr"),
}

LANE_KINDS = frozenset({"store", "dispatch", "read"})
LANE_LIMITS = {"store": 2, "dispatch": 8, "read": 8}

#: Minimum idle edges after acceptance before the transaction's effect can be
#: observed through a result port.  These are contract facts, not sleeps: the
#: caller still drives every edge through `advance()`.
EFFECT_AFTER_EDGES = {
    "csr": 1,
    "update": 5,
    "store": 2,
    "redirect": 1,
    "dispatch": 1,
    "read": 0,
}

EFFECT_NOTES = {
    "csr": "registered top-level CSR slice: effect visible after one idle edge",
    "update": "SSIT write reaches the data array: read back after at least five idle edges",
    "store": "registered store issue reaches LFST: query after at least two idle edges",
    "redirect": "LFST redirect clear acts on the accepting edge: query next edge",
    "dispatch": "combinational resp is valid with the request; allocation is visible next edge",
    "read": "SSIT result is captured one edge after the ren edge",
}


class MemCtrlApiError(ValueError):
    """Base class for a stable-API transaction error."""


class UnknownFieldError(MemCtrlApiError):
    """A transaction named a field that its contract does not accept."""

    def __init__(self, kind: str, unknown) -> None:
        self.kind = kind
        self.unknown = tuple(unknown)
        super().__init__(
            "%s transaction does not accept field(s): %s"
            % (kind, ", ".join(str(item) for item in self.unknown))
        )


class MissingFieldError(MemCtrlApiError):
    """A transaction omitted a required field."""

    def __init__(self, kind: str, missing) -> None:
        self.kind = kind
        self.missing = tuple(missing)
        super().__init__(
            "%s transaction is missing required field(s): %s"
            % (kind, ", ".join(str(item) for item in self.missing))
        )


class IllegalEncodingError(MemCtrlApiError):
    """A field value or lane is outside the transaction contract."""


@dataclass(frozen=True)
class ValidatedTransaction:
    """One fully validated transaction (still before any pin write)."""

    kind: str
    lane: Optional[int]
    fields: MappingABC
    pins: MappingABC


@dataclass(frozen=True)
class IssueReceipt:
    """The request-issued boundary: exactly what will be driven."""

    kind: str
    transactions: Tuple[ValidatedTransaction, ...]
    image: MappingABC


@dataclass(frozen=True)
class AcceptReceipt:
    """The acceptance boundary: the edge that sampled the input image."""

    issue: IssueReceipt
    edge_index: int
    tick: int
    snapshot: MemCtrlSnapshot


@dataclass(frozen=True)
class ResponseReceipt:
    """The first contract snapshot that carries a result."""

    snapshot: MemCtrlSnapshot
    latency_edges: int
    results: MappingABC


@dataclass(frozen=True)
class TransactionReceipt:
    """Issue, accept, optional response and the effect window of one call."""

    issue: IssueReceipt
    accept: AcceptReceipt
    response: Optional[ResponseReceipt]
    effect_after_edges: int
    effect: str


@dataclass(frozen=True)
class CompositeReceipt:
    """Issue/accept of a same-edge multi-kind bundle and optional response.

    The composite keeps the same issue/accept/response boundaries as a single
    transaction: one complete input image is sampled by the single clock
    backend, and an optional response must come from a later contract snapshot,
    never from a poll for a matching value.
    """

    issue: IssueReceipt
    accept: AcceptReceipt
    response: Optional[ResponseReceipt]


# ---------------------------------------------------------------------------
# Pure validation.  These helpers never touch the DUT.
# ---------------------------------------------------------------------------


def _require_mapping(kind: str, fields) -> MappingABC:
    if not isinstance(fields, MappingABC):
        raise IllegalEncodingError(
            "%s transaction fields must be a mapping, got %r"
            % (kind, type(fields).__name__)
        )
    return fields


def _exact_fields(kind: str, fields) -> dict:
    if kind not in FIELD_SPECS:
        raise IllegalEncodingError(
            "unknown transaction kind %r; supported kinds: %s"
            % (kind, ", ".join(sorted(FIELD_SPECS)))
        )
    mapping = _require_mapping(kind, fields)
    allowed = FIELD_SPECS[kind]
    unknown = sorted(set(mapping) - set(allowed))
    if unknown:
        raise UnknownFieldError(kind, unknown)
    missing = [name for name in allowed if name not in mapping]
    if missing:
        raise MissingFieldError(kind, missing)
    return {name: mapping[name] for name in allowed}


def _lane(kind: str, value) -> int:
    limit = LANE_LIMITS[kind]
    if not isinstance(value, int) or isinstance(value, bool):
        raise IllegalEncodingError(
            "%s lane must be an int, got %r" % (kind, value)
        )
    if value < 0 or value >= limit:
        raise IllegalEncodingError(
            "%s lane must be in [0, %d), got %d"
            % (kind, limit, value)
        )
    return value


def _build_pins(kind: str, fields: dict) -> dict:
    try:
        if kind == "csr":
            return CsrConfig(
                lvpred_disable=fields["lvpred_disable"],
                no_spec_load=fields["no_spec_load"],
                storeset_wait_store=fields["storeset_wait_store"],
                lvpred_timeout=fields["lvpred_timeout"],
            ).pins()
        if kind == "update":
            return MemPredUpdate(
                valid=fields["valid"],
                ldpc=fields["ldpc"],
                stpc=fields["stpc"],
            ).pins()
        if kind == "redirect":
            return RedirectPtr(
                valid=fields["valid"],
                sqidx=SqIdx(
                    first_flag=fields["first_flag"],
                    second_flag=fields["second_flag"],
                    value=fields["value"],
                ),
            ).pins()
        if kind == "store":
            return StoreIssue(
                valid=fields["valid"],
                ssid=fields["ssid"],
                sqidx=SqIdx(
                    first_flag=fields["first_flag"],
                    second_flag=fields["second_flag"],
                    value=fields["value"],
                ),
                store_set_hit=fields["store_set_hit"],
            ).pins(fields["lane"])
        if kind == "dispatch":
            return DispatchReq(
                valid=fields["valid"],
                isstore=fields["isstore"],
                ssid=fields["ssid"],
                sqidx=SqIdx(
                    first_flag=fields["first_flag"],
                    second_flag=fields["second_flag"],
                    value=fields["value"],
                ),
            ).pins(fields["lane"])
        if kind == "read":
            return ReadLane(
                ren=fields["ren"],
                raddr=fields["raddr"],
            ).pins(fields["lane"])
    except (TypeError, ValueError) as error:
        raise IllegalEncodingError(
            "%s field encoding rejected: %s" % (kind, error)
        ) from error
    raise IllegalEncodingError("unknown transaction kind %r" % (kind,))


def validate_transaction(kind: str, fields) -> ValidatedTransaction:
    """Validate one transaction without driving anything."""

    normalized = _exact_fields(kind, fields)
    lane = None
    if kind in LANE_KINDS:
        lane = _lane(kind, normalized["lane"])
        normalized["lane"] = lane
    pins = _build_pins(kind, normalized)
    return ValidatedTransaction(
        kind=kind,
        lane=lane,
        fields=MappingProxyType(dict(normalized)),
        pins=MappingProxyType(dict(pins)),
    )


def validate_many(kind: str, ops) -> Tuple[Tuple[ValidatedTransaction, ...], dict]:
    """Validate a same-edge set of lane transactions and merge their pins."""

    if kind not in LANE_KINDS:
        raise IllegalEncodingError(
            "multi-lane issue is only defined for %s"
            % ", ".join(sorted(LANE_KINDS))
        )
    if isinstance(ops, MappingABC):
        items = [ops]
    else:
        try:
            items = list(ops)
        except TypeError as error:
            raise IllegalEncodingError(
                "%s ops must be a mapping or a sequence of mappings" % kind
            ) from error
    if not items:
        raise IllegalEncodingError("%s needs at least one lane" % kind)

    transactions = []
    merged = {}
    seen = set()
    for item in items:
        transaction = validate_transaction(kind, item)
        lane = transaction.lane
        if lane in seen:
            raise IllegalEncodingError(
                "%s lane %d appears more than once in one same-edge issue"
                % (kind, lane)
            )
        seen.add(lane)
        for name, value in transaction.pins.items():
            if name in merged:
                raise IllegalEncodingError(
                    "%s pin %s is driven by more than one lane" % (kind, name)
                )
            merged[name] = value
        transactions.append(transaction)

    if kind == "read" and not any(
        transaction.fields["ren"] == 1 for transaction in transactions
    ):
        raise IllegalEncodingError(
            "read requires at least one lane with ren=1 to issue a request"
        )
    if kind == "dispatch" and not any(
        transaction.fields["valid"] == 1 for transaction in transactions
    ):
        raise IllegalEncodingError(
            "dispatch requires at least one lane with valid=1 to issue a request"
        )
    return tuple(transactions), merged


def _typed_fields(kind: str, fields: dict) -> dict:
    missing = [
        name for name in FIELD_SPECS[kind] if fields.get(name) is _MISSING
    ]
    if missing:
        raise MissingFieldError(kind, missing)
    return fields


# ---------------------------------------------------------------------------
# Environment mixin.  Uses only the existing single driver / monitor.
# ---------------------------------------------------------------------------


class MemCtrlApiMixin:
    """Stable transaction methods added to :class:`MemCtrlEnv`."""

    # -- internal helpers -------------------------------------------------
    def _api_require_open(self) -> None:
        if not getattr(self, "_entered", False):
            raise RuntimeError("MemCtrlEnv is not entered; use 'async with env'")
        if getattr(self, "_finished", False):
            raise RuntimeError("MemCtrlEnv is already finished; create a new run")

    async def _issue_validated(
        self,
        kind: str,
        transactions: Tuple[ValidatedTransaction, ...],
        pins: dict,
    ) -> TransactionReceipt:
        self._api_require_open()
        drive = MemCtrlDrive(MappingProxyType(dict(pins)), 1)
        image = self.driver.encode(drive)
        issue = IssueReceipt(
            kind=kind,
            transactions=transactions,
            image=MappingProxyType(dict(image)),
        )

        await self.send(drive)
        accepted = self.last_snapshot
        accept = AcceptReceipt(
            issue=issue,
            edge_index=accepted.index,
            tick=accepted.tick,
            snapshot=accepted,
        )

        response = None
        if kind == "dispatch":
            response = self._build_response(
                accepted, transactions, latency_edges=0
            )
        elif kind == "read":
            # The read result is registered at the ren edge and appears on the
            # next rising edge.  This is the response boundary, not a poll for
            # a matching value.
            await self.hold(cycles=1)
            response = self._build_response(
                self.last_snapshot, transactions, latency_edges=1
            )

        return TransactionReceipt(
            issue=issue,
            accept=accept,
            response=response,
            effect_after_edges=EFFECT_AFTER_EDGES[kind],
            effect=EFFECT_NOTES[kind],
        )

    @staticmethod
    def _build_response(
        snapshot: MemCtrlSnapshot,
        transactions: Tuple[ValidatedTransaction, ...],
        *,
        latency_edges: int,
    ) -> ResponseReceipt:
        results = {}
        for transaction in transactions:
            lane = transaction.lane
            if lane is None:
                continue
            if transaction.kind == "dispatch":
                view = snapshot.dispatch_resp(lane)
                results[lane] = MappingProxyType(
                    {
                        "should_wait": view.should_wait,
                        "strict_should_wait": view.strict_should_wait,
                        "first_flag": view.sqidx.first_flag,
                        "second_flag": view.sqidx.second_flag,
                        "value": view.sqidx.value,
                    }
                )
            elif transaction.kind == "read":
                view = snapshot.ssit(lane)
                results[lane] = MappingProxyType(
                    {
                        "valid": view.valid,
                        "ssid": view.ssid,
                        "strict": view.strict,
                    }
                )
            else:
                raise IllegalEncodingError(
                    "%s has no response snapshot" % transaction.kind
                )
        return ResponseReceipt(
            snapshot=snapshot,
            latency_edges=latency_edges,
            results=MappingProxyType(dict(results)),
        )

    # -- generic issue ----------------------------------------------------
    async def issue(self, kind: str, fields) -> TransactionReceipt:
        """Issue one validated transaction and return issue/accept/response."""

        transaction = validate_transaction(kind, fields)
        return await self._issue_validated(
            kind, (transaction,), dict(transaction.pins)
        )

    async def issue_many(self, kind: str, ops) -> TransactionReceipt:
        """Issue several lanes of one kind in the same edge."""

        transactions, pins = validate_many(kind, ops)
        return await self._issue_validated(kind, transactions, pins)

    async def issue_composite(self, ops, *, settle_reads: bool = False):
        """Issue different transaction kinds on one accepting edge.

        ops is a sequence of (kind, fields) pairs or mappings that carry a
        'kind' key (an optional 'fields' mapping is honoured).  Every
        transaction is validated independently, pins must be disjoint, and the
        merged image is written and sampled exactly once by the single clock
        backend.  With settle_reads one idle edge is appended and the
        dispatch/read results of the later snapshot are returned; otherwise no
        response is built.
        """

        self._api_require_open()
        transactions = []
        merged = {}
        seen_lanes = set()
        for op in ops:
            if isinstance(op, tuple) and len(op) == 2:
                kind, fields = op
            elif isinstance(op, MappingABC):
                if "kind" not in op:
                    raise IllegalEncodingError(
                        "composite op mapping needs a 'kind' key"
                    )
                kind = op["kind"]
                if "fields" in op:
                    fields = op["fields"]
                else:
                    fields = {key: value for key, value in op.items() if key != "kind"}
            else:
                raise IllegalEncodingError(
                    "composite op must be (kind, fields) or a mapping, got %r"
                    % (op,)
                )
            transaction = validate_transaction(kind, fields)
            lane = transaction.lane
            if lane is not None:
                key = (transaction.kind, lane)
                if key in seen_lanes:
                    raise IllegalEncodingError(
                        "%s lane %d appears more than once in one composite issue"
                        % (transaction.kind, lane)
                    )
                seen_lanes.add(key)
            for name, value in transaction.pins.items():
                if name in merged:
                    raise IllegalEncodingError(
                        "composite pin %s is driven by more than one transaction"
                        % (name,)
                    )
                merged[name] = value
            transactions.append(transaction)
        if not transactions:
            raise IllegalEncodingError(
                "composite issue needs at least one transaction"
            )

        drive = MemCtrlDrive(MappingProxyType(dict(merged)), 1)
        image = self.driver.encode(drive)
        issue = IssueReceipt(
            kind="composite",
            transactions=tuple(transactions),
            image=MappingProxyType(dict(image)),
        )
        await self.send(drive)
        accepted = self.last_snapshot
        accept = AcceptReceipt(
            issue=issue,
            edge_index=accepted.index,
            tick=accepted.tick,
            snapshot=accepted,
        )

        response = None
        if settle_reads:
            await self.hold(cycles=1)
            response = self._build_composite_response(
                self.last_snapshot, tuple(transactions), latency_edges=1
            )
        return CompositeReceipt(issue=issue, accept=accept, response=response)

    @staticmethod
    def _build_composite_response(
        snapshot: MemCtrlSnapshot,
        transactions: Tuple[ValidatedTransaction, ...],
        *,
        latency_edges: int,
    ) -> ResponseReceipt:
        results = {}
        for transaction in transactions:
            lane = transaction.lane
            if lane is None:
                continue
            key = (transaction.kind, lane)
            if transaction.kind == "dispatch":
                view = snapshot.dispatch_resp(lane)
                results[key] = MappingProxyType(
                    {
                        "should_wait": view.should_wait,
                        "strict_should_wait": view.strict_should_wait,
                        "first_flag": view.sqidx.first_flag,
                        "second_flag": view.sqidx.second_flag,
                        "value": view.sqidx.value,
                    }
                )
            elif transaction.kind == "read":
                view = snapshot.ssit(lane)
                results[key] = MappingProxyType(
                    {
                        "valid": view.valid,
                        "ssid": view.ssid,
                        "strict": view.strict,
                    }
                )
        return ResponseReceipt(
            snapshot=snapshot,
            latency_edges=latency_edges,
            results=MappingProxyType(dict(results)),
        )

    # -- typed convenience entries ---------------------------------------
    async def set_csr(
        self,
        *,
        lvpred_disable=_MISSING,
        no_spec_load=_MISSING,
        storeset_wait_store=_MISSING,
        lvpred_timeout=_MISSING,
        **unknown,
    ) -> TransactionReceipt:
        if unknown:
            raise UnknownFieldError("csr", sorted(unknown))
        fields = _typed_fields(
            "csr",
            {
                "lvpred_disable": lvpred_disable,
                "no_spec_load": no_spec_load,
                "storeset_wait_store": storeset_wait_store,
                "lvpred_timeout": lvpred_timeout,
            },
        )
        return await self.issue("csr", fields)

    async def update(
        self,
        *,
        valid=_MISSING,
        ldpc=_MISSING,
        stpc=_MISSING,
        **unknown,
    ) -> TransactionReceipt:
        if unknown:
            raise UnknownFieldError("update", sorted(unknown))
        fields = _typed_fields(
            "update", {"valid": valid, "ldpc": ldpc, "stpc": stpc}
        )
        return await self.issue("update", fields)

    async def redirect(
        self,
        *,
        valid=_MISSING,
        first_flag=_MISSING,
        second_flag=_MISSING,
        value=_MISSING,
        **unknown,
    ) -> TransactionReceipt:
        if unknown:
            raise UnknownFieldError("redirect", sorted(unknown))
        fields = _typed_fields(
            "redirect",
            {
                "valid": valid,
                "first_flag": first_flag,
                "second_flag": second_flag,
                "value": value,
            },
        )
        return await self.issue("redirect", fields)

    async def store(
        self,
        *,
        lane=_MISSING,
        valid=_MISSING,
        ssid=_MISSING,
        first_flag=_MISSING,
        second_flag=_MISSING,
        value=_MISSING,
        store_set_hit=_MISSING,
        **unknown,
    ) -> TransactionReceipt:
        if unknown:
            raise UnknownFieldError("store", sorted(unknown))
        fields = _typed_fields(
            "store",
            {
                "lane": lane,
                "valid": valid,
                "ssid": ssid,
                "first_flag": first_flag,
                "second_flag": second_flag,
                "value": value,
                "store_set_hit": store_set_hit,
            },
        )
        return await self.issue("store", fields)

    async def dispatch(
        self,
        *,
        lane=_MISSING,
        valid=_MISSING,
        isstore=_MISSING,
        ssid=_MISSING,
        first_flag=_MISSING,
        second_flag=_MISSING,
        value=_MISSING,
        **unknown,
    ) -> TransactionReceipt:
        if unknown:
            raise UnknownFieldError("dispatch", sorted(unknown))
        fields = _typed_fields(
            "dispatch",
            {
                "lane": lane,
                "valid": valid,
                "isstore": isstore,
                "ssid": ssid,
                "first_flag": first_flag,
                "second_flag": second_flag,
                "value": value,
            },
        )
        return await self.issue("dispatch", fields)

    async def read(
        self,
        *,
        lane=_MISSING,
        ren=_MISSING,
        raddr=_MISSING,
        **unknown,
    ) -> TransactionReceipt:
        if unknown:
            raise UnknownFieldError("read", sorted(unknown))
        fields = _typed_fields(
            "read", {"lane": lane, "ren": ren, "raddr": raddr}
        )
        return await self.issue("read", fields)

    # -- same-edge multi-lane wrappers -----------------------------------
    async def store_many(self, ops) -> TransactionReceipt:
        return await self.issue_many("store", ops)

    async def dispatch_many(self, ops) -> TransactionReceipt:
        return await self.issue_many("dispatch", ops)

    async def read_many(self, ops) -> TransactionReceipt:
        return await self.issue_many("read", ops)

    # -- idle advance and end boundary -----------------------------------
    async def advance(self, cycles: int = 1) -> None:
        """Advance `cycles` idle edges through the single clock backend."""

        if not isinstance(cycles, int) or isinstance(cycles, bool) or cycles < 1:
            raise ValueError("advance cycles must be a positive int, got %r" % (cycles,))
        self._api_require_open()
        await self.hold(cycles=cycles)

    async def end(self, *, timeout_cycles: int, observe_cycles: int = 0):
        """End boundary: seal the run through the existing checker finish."""

        return await self.finish(
            timeout_cycles=timeout_cycles, observe_cycles=observe_cycles
        )


__all__ = [
    "AcceptReceipt",
    "CompositeReceipt",
    "EFFECT_AFTER_EDGES",
    "EFFECT_NOTES",
    "FIELD_SPECS",
    "IllegalEncodingError",
    "IssueReceipt",
    "LANE_KINDS",
    "MemCtrlApiError",
    "MemCtrlApiMixin",
    "MissingFieldError",
    "ResponseReceipt",
    "TransactionReceipt",
    "UnknownFieldError",
    "ValidatedTransaction",
    "validate_many",
    "validate_transaction",
]
