"""Stable transaction API for the RedirectGenerator unit-test environment.

Layering (never duplicate it):
* env.bundle              physical port binding, widths, single-owner claims.
* env.RedirectEnv         one Execution-owned clock backend, one input driver,
                          one whole-stage2 monitor sampled at the rising edge.
* this module             caller-facing request/emission/acceptance/response
                          API, legal-domain validation and bounded finish.

Transaction roles for this DUT (verification spec section 2):
* emit      Offer one request at exactly one clock edge (the acceptance edge).
            Records the offered UID and the complete driven payload. There is
            no ready, so emit() never claims that the DUT accepted it.
* accept    The DUT-internal selected-and-not-suppressed decision at that edge.
            Because there is no ready/ack, the only contract-visible evidence
            is the next-cycle stage2Redirect presentation. accept() advances
            exactly one idle edge and returns that immutable snapshot; the
            independent expected acceptance must come from the test/oracle,
            never from the snapshot.
* response  The stage2Redirect snapshot produced for one accepted request.
            Its payload is meaningful only when snapshot.valid == 1.
            response() consumes that obligation so finish() can prove every
            observed response was collected.
* finish    Bounded settlement. It fails on an emitted-but-not-accepted request
            or an unconsumed response, performs no reset, and never invents,
            re-sends or back-fills a response.

Callers use logical field names (pc, attribute_branchType, robIdx_value ...);
the dotted spec form (attribute.branchType) is accepted as a documented alias.
Physical io_* pin names are rejected: this module is the only place that
translates the logical request into the bundle mapping used by the single
driver. Tests never poke pins and never add a Step inside Execution; each
emit/accept advances exactly one driver edge.
"""

from __future__ import annotations

import operator
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Dict, List, Optional, Tuple

from suites.backend.ctrl.testbenches.redirect_generator.env import InputTransaction, Observation, RedirectEnv, Stage2Snapshot
from suites.backend.ctrl.testbenches.redirect_generator.env.bundle import (
    EXU_REDIRECT_PORTS,
    LOAD_REPLAY_PORTS,
    ROB_FLUSH_PORTS,
    STAGE2_REDIRECT_PORTS,
    PortMappingError,
    PortSpec,
)

__all__ = [
    "Request",
    "Emission",
    "Acceptance",
    "TransactionAPI",
    "TransactionAPIError",
    "RequestValidationError",
    "UnknownFieldError",
    "MissingFieldError",
    "IllegalFieldValueError",
    "DuplicateFieldError",
    "DuplicateDriveError",
    "RequestStateError",
    "OutstandingRequestError",
    "OutstandingResponseError",
    "ResponseNotReadyError",
    "ResponseAlreadyConsumedError",
    "EXU_TABLE",
    "REPLAY_TABLE",
    "ROB_FLUSH_TABLE",
    "STAGE2_TABLE",
    "CHANNEL_TABLES",
    "CHANNEL_ALIASES",
    "minimal_exu_payload",
    "expected_stage2_for_exu",
    "to_input_transaction",
]


# ---------------------------------------------------------------------------
# Logical field tables derived from the already-validated bundle port specs.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class _ChannelField:
    logical: str
    physical: str
    width: int

    @property
    def mask(self) -> int:
        return (1 << self.width) - 1


def _logical_name(physical: str, prefix: str) -> str:
    if physical == prefix + "valid":
        return "valid"
    if physical.startswith(prefix + "bits_"):
        return physical[len(prefix + "bits_") :]
    raise PortMappingError(
        f"physical port {physical!r} does not belong to prefix {prefix!r}"
    )


def _make_table(ports: Tuple[PortSpec, ...], prefix: str) -> Mapping[str, _ChannelField]:
    table: Dict[str, _ChannelField] = {}
    for spec in ports:
        logical = _logical_name(spec.name, prefix)
        if logical in table:  # pragma: no cover - malformed contract
            raise PortMappingError(f"duplicate logical field {logical!r}")
        table[logical] = _ChannelField(logical, spec.name, spec.width)
    return MappingProxyType(table)


EXU_TABLE = _make_table(EXU_REDIRECT_PORTS, "io_oldestExuRedirect_")
REPLAY_TABLE = _make_table(LOAD_REPLAY_PORTS, "io_loadReplay_")
ROB_FLUSH_TABLE = _make_table(ROB_FLUSH_PORTS, "io_robFlush_")
STAGE2_TABLE = _make_table(STAGE2_REDIRECT_PORTS, "io_stage2Redirect_")

CHANNEL_TABLES: Mapping[str, Mapping[str, _ChannelField]] = MappingProxyType(
    {
        "exu": EXU_TABLE,
        "replay": REPLAY_TABLE,
        "rob_flush": ROB_FLUSH_TABLE,
        "stage2": STAGE2_TABLE,
    }
)

# The design spec gives the authoritative fields with dots for hierarchy
# (ftqIdx.flag, attribute.branchType ...).  The flattened bundle name is the
# canonical form here; the dotted form is an accepted alias only.
_ALIAS_PREFIXES = ("attribute_", "ftqIdx_", "stFtqIdx_", "robIdx_")


def _make_aliases(table: Mapping[str, _ChannelField]) -> Mapping[str, str]:
    aliases: Dict[str, str] = {}
    for logical in table:
        for prefix in _ALIAS_PREFIXES:
            if logical.startswith(prefix):
                aliases[prefix[:-1] + "." + logical[len(prefix) :]] = logical
                break
    return MappingProxyType(aliases)


CHANNEL_ALIASES: Mapping[str, Mapping[str, str]] = MappingProxyType(
    {
        name: _make_aliases(table)
        for name, table in CHANNEL_TABLES.items()
    }
)


# ---------------------------------------------------------------------------
# Errors: every legal-domain violation is explicit and names the field.
# ---------------------------------------------------------------------------

class TransactionAPIError(RuntimeError):
    """Base class for transaction API state/contract errors."""


class RequestValidationError(TransactionAPIError, ValueError):
    """A request mapping violates the declared channel contract."""


class UnknownFieldError(RequestValidationError):
    """The request contains a field this channel does not export."""


class MissingFieldError(RequestValidationError):
    """An active channel mapping omits a declared field (no zero-fill)."""


class IllegalFieldValueError(RequestValidationError):
    """A field value is not an integer inside its declared bit width."""


class DuplicateFieldError(RequestValidationError):
    """One field was supplied twice (canonical name plus dotted alias)."""


class DuplicateDriveError(TransactionAPIError):
    """A second request was emitted before the previous one was accepted."""


class RequestStateError(TransactionAPIError):
    """The request/response lifecycle call is out of order."""


class OutstandingRequestError(TransactionAPIError):
    """finish() found an emitted request that was never accepted."""


class OutstandingResponseError(TransactionAPIError):
    """finish() found an observed response that was never consumed."""


class ResponseNotReadyError(RequestStateError):
    """response() was called before the corresponding accept()."""


class ResponseAlreadyConsumedError(RequestStateError):
    """response() was called twice for the same accepted request."""


# ---------------------------------------------------------------------------
# Request construction and legal-domain validation.
# ---------------------------------------------------------------------------

def _coerce_field(name: str, field: _ChannelField, value: Any) -> int:
    if isinstance(value, bool):
        ivalue = int(value)
    elif isinstance(value, int):
        ivalue = value
    else:
        try:
            ivalue = operator.index(value)
        except TypeError as error:
            raise IllegalFieldValueError(
                f"{name}.{field.logical}: expected an integer in "
                f"[0, {field.mask}], got {type(value).__name__} {value!r}"
            ) from error
    ivalue = int(ivalue)
    if ivalue < 0 or ivalue > field.mask:
        raise IllegalFieldValueError(
            f"{name}.{field.logical}: value {ivalue} is outside the declared "
            f"{field.width}-bit range [0, {field.mask}]; not truncated"
        )
    return ivalue


def _canonicalize_channel(name: str, mapping: Mapping[str, Any]) -> Dict[str, int]:
    if not isinstance(mapping, Mapping):
        raise RequestValidationError(
            f"{name}: expected a complete mapping of logical field names, got "
            f"{type(mapping).__name__}"
        )
    table = CHANNEL_TABLES[name]
    aliases = CHANNEL_ALIASES[name]
    canonical: Dict[str, int] = {}
    unknown: List[str] = []
    for raw_key, raw_value in mapping.items():
        if not isinstance(raw_key, str):
            raise UnknownFieldError(
                f"{name}: field names must be strings, got {type(raw_key).__name__}"
            )
        if raw_key in table:
            logical = raw_key
        elif raw_key in aliases:
            logical = aliases[raw_key]
        else:
            unknown.append(raw_key)
            continue
        if logical in canonical:
            raise DuplicateFieldError(
                f"{name}.{logical}: field supplied twice (canonical name and "
                f"alias {raw_key!r})"
            )
        canonical[logical] = _coerce_field(name, table[logical], raw_value)
    if unknown:
        hint = ""
        if any(key.startswith("io_") for key in unknown):
            hint = "; physical io_* pin names are not accepted, use logical field names"
        raise UnknownFieldError(
            f"{name}: unknown field(s): {', '.join(sorted(unknown))}{hint}"
        )
    missing = [logical for logical in table if logical not in canonical]
    if missing:
        raise MissingFieldError(
            f"{name}: missing declared field(s): {', '.join(sorted(missing))}; "
            "an active channel must be complete, no implicit zero-fill"
        )
    return canonical


@dataclass(frozen=True)
class Request:
    """A validated, immutable one-cycle request for the three input channels.

    A channel passed as None is deliberately inactive for that cycle.  A
    supplied channel must be complete (including valid); unknown fields,
    missing fields, duplicate aliases and out-of-width values raise before any
    clock edge is advanced.
    """

    exu: Optional[Mapping[str, int]] = None
    replay: Optional[Mapping[str, int]] = None
    rob_flush: Optional[Mapping[str, int]] = None

    def __post_init__(self) -> None:
        for name in ("exu", "replay", "rob_flush"):
            raw = getattr(self, name)
            if raw is None:
                continue
            canonical = _canonicalize_channel(name, raw)
            object.__setattr__(self, name, MappingProxyType(canonical))

    def channel(self, name: str) -> Optional[Mapping[str, int]]:
        if name not in ("exu", "replay", "rob_flush"):
            raise KeyError(name)
        return getattr(self, name)

    @property
    def active_sources(self) -> Tuple[str, ...]:
        active = []
        for name in ("exu", "replay"):
            mapping = getattr(self, name)
            if mapping is not None and int(mapping["valid"]) == 1:
                active.append(name)
        return tuple(active)

    @property
    def has_rob_flush(self) -> bool:
        return (
            self.rob_flush is not None
            and int(self.rob_flush["valid"]) == 1
        )

    def is_idle(self) -> bool:
        return not self.active_sources and not self.has_rob_flush

    def logical(self) -> Dict[str, Dict[str, int]]:
        """Return only the supplied channels as plain logical dictionaries."""
        out: Dict[str, Dict[str, int]] = {}
        for name in ("exu", "replay", "rob_flush"):
            mapping = getattr(self, name)
            if mapping is not None:
                out[name] = dict(mapping)
        return out


def to_input_transaction(request: Request) -> InputTransaction:
    """Translate a validated Request into the driver's physical mapping."""
    if not isinstance(request, Request):
        raise TypeError(f"expected Request, got {type(request).__name__}")
    physical: Dict[str, Optional[Dict[str, int]]] = {}
    for name in ("exu", "replay", "rob_flush"):
        mapping = getattr(request, name)
        if mapping is None:
            physical[name] = None
            continue
        table = CHANNEL_TABLES[name]
        physical[name] = {
            table[logical].physical: int(mapping[logical]) for logical in table
        }
    return InputTransaction(
        exu=physical["exu"],
        replay=physical["replay"],
        rob_flush=physical["rob_flush"],
    )


# ---------------------------------------------------------------------------
# Offered / accepted / response records.
# ---------------------------------------------------------------------------

@dataclass
class Emission:
    """One request driven at one acceptance edge; not yet acceptance evidence."""

    uid: int
    request: Request
    accept_cycle: int
    pre_sample: Stage2Snapshot
    physical: Mapping[str, Optional[Mapping[str, int]]]
    settled: bool = False

    def __repr__(self) -> str:  # keep evidence compact
        return (
            f"Emission(uid={self.uid}, accept_cycle={self.accept_cycle}, "
            f"sources={self.request.active_sources!r}, "
            f"rob_flush={self.request.has_rob_flush}, settled={self.settled})"
        )


@dataclass(frozen=True)
class Acceptance:
    """The next-cycle stage2 snapshot for one emitted request.

    presented is observation only: it is the value of the sampled
    stage2Redirect.valid, not an oracle.  output_flush records whether the
    response cycle itself carried flush.rob.valid=1 (which combinationally
    masks an accepted in-flight transaction).
    """

    emission: Emission
    accept_cycle: int
    response_cycle: int
    stage2: Stage2Snapshot
    response_inputs: Request

    @property
    def uid(self) -> int:
        return self.emission.uid

    @property
    def request(self) -> Request:
        return self.emission.request

    @property
    def presented(self) -> bool:
        return self.stage2.valid == 1

    @property
    def output_flush(self) -> bool:
        return self.response_inputs.has_rob_flush

    @property
    def logical(self) -> Dict[str, int]:
        return self.stage2.as_logical()


# ---------------------------------------------------------------------------
# The stable transaction API itself.
# ---------------------------------------------------------------------------

class TransactionAPI:
    """Stable transaction entry point over the existing RedirectEnv facility.

    One TransactionAPI wraps exactly one entered RedirectEnv and adds the
    request lifecycle, legal-domain validation and the bounded finish
    obligation.  It never creates a second driver/monitor/Execution.
    """

    def __init__(self, env: RedirectEnv) -> None:
        if not isinstance(env, RedirectEnv):
            raise TypeError(f"expected RedirectEnv, got {type(env).__name__}")
        self.env = env
        self.bundles = env.bundles
        self._assert_bundle_contract()
        self._next_uid = 1
        self._outstanding: Optional[Emission] = None
        self._acceptances: Dict[int, Acceptance] = {}
        self._pending: Dict[int, Acceptance] = {}
        self._history: List[Emission] = []
        self.offered = 0
        self.accepted_count = 0
        self.presented_count = 0
        self.received_count = 0

    # -- contract/ownership checks ----------------------------------------
    def _assert_bundle_contract(self) -> None:
        """Reuse the bundle ownership table; never bypass an unclaimed port."""
        self.bundles.ownership.verify_complete()
        for channel, table in CHANNEL_TABLES.items():
            bundle = getattr(self.bundles, _BUNDLE_ATTR[channel])
            expected = {field.physical for field in table.values()}
            actual = set(bundle.keys())
            if actual != expected:
                missing = sorted(expected - actual)
                extra = sorted(actual - expected)
                raise PortMappingError(
                    f"{channel}: bundle/API field mismatch; missing={missing} "
                    f"unexpected={extra}"
                )
            for field in table.values():
                owner = self.bundles.ownership.owner_of(field.physical)
                if not owner:
                    raise PortMappingError(
                        f"{channel}: port {field.physical!r} has no owner"
                    )

    def _require_active(self) -> None:
        if not self.env.active:
            raise RequestStateError(
                "the RedirectEnv must be entered (async with env) before use"
            )

    # -- request construction ---------------------------------------------
    def request(
        self,
        *,
        exu: Optional[Mapping[str, Any]] = None,
        replay: Optional[Mapping[str, Any]] = None,
        rob_flush: Optional[Mapping[str, Any]] = None,
    ) -> Request:
        """Validate and freeze one request without advancing the clock."""
        return Request(exu=exu, replay=replay, rob_flush=rob_flush)

    def idle_request(self) -> Request:
        """A complete all-inactive request, used for response-cycle inputs."""
        return Request()

    # -- lifecycle ---------------------------------------------------------
    async def reset(self, cycles: int = 3) -> List[Observation]:
        """Drive the real asynchronous reset; responses must already be settled."""
        self._require_active()
        if self._outstanding is not None:
            raise OutstandingRequestError(
                f"request uid {self._outstanding.uid} is still in flight"
            )
        if self._pending:
            raise OutstandingResponseError(
                "consume accepted response(s) before reset: "
                + ", ".join(str(uid) for uid in sorted(self._pending))
            )
        return await self.env.reset(cycles)

    async def emit(
        self,
        request: Optional[Request] = None,
        *,
        exu: Optional[Mapping[str, Any]] = None,
        replay: Optional[Mapping[str, Any]] = None,
        rob_flush: Optional[Mapping[str, Any]] = None,
    ) -> Emission:
        """Offer one request at one clock edge and return its offered handle.

        Emission is not acceptance.  A second emit() before accept() is a
        duplicate drive and is rejected explicitly.
        """
        self._require_active()
        if request is not None and any(
            value is not None for value in (exu, replay, rob_flush)
        ):
            raise TypeError("pass either a Request or channel mappings, not both")
        if request is None:
            request = self.request(exu=exu, replay=replay, rob_flush=rob_flush)
        if not isinstance(request, Request):
            raise TypeError(f"expected Request, got {type(request).__name__}")
        if self._outstanding is not None:
            raise DuplicateDriveError(
                f"request uid {self._outstanding.uid} was emitted at edge "
                f"{self._outstanding.accept_cycle} and is not settled; "
                "accept() it before emitting another request"
            )
        if request.is_idle():
            raise RequestStateError(
                "emit() needs an active source or a flush.rob event; use "
                "observe() for an idle cycle"
            )
        transaction = to_input_transaction(request)
        event = await self.env.driver.send(transaction)
        pre_sample = self.env.monitor.capture(event, transaction).stage2
        emission = Emission(
            uid=self._next_uid,
            request=request,
            accept_cycle=int(event.tick),
            pre_sample=pre_sample,
            physical={
                name: (None if mapping is None else dict(mapping))
                for name, mapping in (
                    ("exu", transaction.exu),
                    ("replay", transaction.replay),
                    ("rob_flush", transaction.rob_flush),
                )
            },
        )
        self._next_uid += 1
        self._outstanding = emission
        self._history.append(emission)
        self.offered += 1
        return emission

    async def accept(
        self,
        emission: Emission,
        *,
        response_inputs: Optional[Request] = None,
    ) -> Acceptance:
        """Observe the acceptance edge outcome and return the next-cycle snapshot.

        The response cycle may carry a robFlush (the contract's output-mask
        event) but must not present a new source; otherwise that new source
        would be accepted invisibly.  Use emit() for the next request.
        """
        self._require_active()
        if not isinstance(emission, Emission):
            raise TypeError(f"expected Emission, got {type(emission).__name__}")
        if emission is not self._outstanding:
            if emission.settled:
                raise RequestStateError(
                    f"request uid {emission.uid} was already accepted"
                )
            raise RequestStateError(
                f"request uid {emission.uid} is not the current outstanding "
                f"request (current={self._outstanding})"
            )
        if response_inputs is None:
            response_inputs = self.idle_request()
        if not isinstance(response_inputs, Request):
            raise TypeError(
                f"response_inputs must be Request, got "
                f"{type(response_inputs).__name__}"
            )
        active = response_inputs.active_sources
        if active:
            raise RequestStateError(
                "accept() response cycle must not present a new source "
                f"({', '.join(active)}); emit() it explicitly instead"
            )
        transaction = to_input_transaction(response_inputs)
        event = await self.env.driver.send(transaction)
        snapshot = self.env.monitor.capture(event, transaction).stage2
        acceptance = Acceptance(
            emission=emission,
            accept_cycle=emission.accept_cycle,
            response_cycle=int(event.tick),
            stage2=snapshot,
            response_inputs=response_inputs,
        )
        emission.settled = True
        self._outstanding = None
        self._acceptances[emission.uid] = acceptance
        self._pending[emission.uid] = acceptance
        self.accepted_count += 1
        if snapshot.valid == 1:
            self.presented_count += 1
        return acceptance

    def response(self, emission: Emission) -> Stage2Snapshot:
        """Consume and return the stage2 snapshot for one accepted request.

        The snapshot may have valid == 0 (for example a suppressed request
        or an output-cycle robFlush drop).  The caller decides the expected
        value from its independent oracle; this method never filters favourable
        samples and never advances extra cycles.
        """
        if not isinstance(emission, Emission):
            raise TypeError(f"expected Emission, got {type(emission).__name__}")
        uid = emission.uid
        if uid not in self._acceptances:
            raise ResponseNotReadyError(
                f"request uid {uid} has not been accepted; call accept() first"
            )
        if uid not in self._pending:
            raise ResponseAlreadyConsumedError(
                f"response for request uid {uid} was already consumed"
            )
        acceptance = self._pending.pop(uid)
        self.received_count += 1
        return acceptance.stage2

    def acceptance(self, emission: Emission) -> Acceptance:
        """Return the recorded acceptance without consuming its response."""
        if not isinstance(emission, Emission):
            raise TypeError(f"expected Emission, got {type(emission).__name__}")
        try:
            return self._acceptances[emission.uid]
        except KeyError as error:
            raise ResponseNotReadyError(
                f"request uid {emission.uid} has not been accepted"
            ) from error

    async def observe(self, cycles: int = 1) -> List[Observation]:
        """Advance idle cycles and return their full stage2 snapshots."""
        self._require_active()
        if self._outstanding is not None:
            raise OutstandingRequestError(
                f"request uid {self._outstanding.uid} is still in flight"
            )
        if int(cycles) <= 0:
            raise ValueError("cycles must be positive")
        return await self.env.observe(int(cycles))

    async def finish(
        self,
        *,
        timeout_cycles: int = 8,
        observe_cycles: int = 0,
        allow_pending: int = 0,
    ) -> List[Observation]:
        """Settle obligations without reset, re-drive or fabricated responses."""
        self._require_active()
        if self._outstanding is not None:
            raise OutstandingRequestError(
                f"request uid {self._outstanding.uid} was emitted at edge "
                f"{self._outstanding.accept_cycle} but never accepted"
            )
        pending = len(self._pending)
        if pending > int(allow_pending):
            raise OutstandingResponseError(
                f"{pending} accepted response(s) were not consumed; "
                f"allow_pending={allow_pending}; uids="
                + ", ".join(str(uid) for uid in sorted(self._pending))
            )
        if int(observe_cycles) < 0:
            raise ValueError("observe_cycles must be non-negative")
        observations: List[Observation] = []
        if int(observe_cycles):
            observations = await self.env.observe(int(observe_cycles))
        await self.env.finish(
            timeout_cycles=timeout_cycles,
            observe_cycles=0,
            allow_pending=0,
        )
        return observations

    # -- evidence ----------------------------------------------------------
    @property
    def outstanding(self) -> Optional[Emission]:
        return self._outstanding

    @property
    def pending_uids(self) -> Tuple[int, ...]:
        return tuple(sorted(self._pending))

    @property
    def history(self) -> Tuple[Emission, ...]:
        return tuple(self._history)

    def counts(self) -> Dict[str, int]:
        return {
            "offered": self.offered,
            "accepted": self.accepted_count,
            "presented": self.presented_count,
            "received": self.received_count,
            "outstanding": 0 if self._outstanding is None else 1,
            "pending": len(self._pending),
        }


_BUNDLE_ATTR = {
    "exu": "exu_redirect",
    "replay": "load_replay",
    "rob_flush": "rob_flush",
    "stage2": "stage2_redirect",
}


# ---------------------------------------------------------------------------
# Minimal legal transaction and its independent fixed-answer property.
# ---------------------------------------------------------------------------

# Every declared EXU field is present.  Values are deliberately non-zero and
# bit-distinguishable where a field is wider than one bit, but they do not rely
# on any unstated encoding: the supplied specification declares no public enum
# for attribute.branchType / attribute.rasAction and no pc alignment rule.
_MINIMAL_EXU_VALUES: Mapping[str, int] = MappingProxyType(
    {
        "valid": 1,
        "ftqIdx_flag": 1,
        "ftqIdx_value": 0b101010,
        "canTrain": 1,
        "pc": 0x123456789,
        "taken": 1,
        "ftqOffset": 0b10101,
        "isRVC": 0,
        "attribute_branchType": 0b10,
        "attribute_rasAction": 0b01,
        "target": 0x543216789,
        "level": 1,
        "backendIGPF": 1,
        "backendIPF": 0,
        "backendIAF": 1,
        "robIdx_flag": 1,
        "robIdx_value": 0xA5,
        "robIdx_isFormer": 0,
        "interrupt": 0,
        "isMisPred": 1,
        "fullTarget": 0x0123456789ABCDEF,
        "satpFlush": 0,
        "stFtqIdx_flag": 1,
        "stFtqIdx_value": 0b010101,
        "stFtqOffset": 0b01010,
        "stIsRVC": 1,
        "debugIsCtrl": 0,
    }
)

if set(_MINIMAL_EXU_VALUES) != set(EXU_TABLE):  # pragma: no cover
    raise RuntimeError(
        "minimal EXU payload is incomplete: missing="
        f"{sorted(set(EXU_TABLE) - set(_MINIMAL_EXU_VALUES))} extra="
        f"{sorted(set(_MINIMAL_EXU_VALUES) - set(EXU_TABLE))}"
    )

_SCENARIO_STAGE2 = set(EXU_TABLE) | {"isFromLoad", "debugIsMemVio"}
if _SCENARIO_STAGE2 != set(STAGE2_TABLE):  # pragma: no cover
    raise RuntimeError(
        "EXU-only expected mapping does not cover stage2: missing="
        f"{sorted(set(STAGE2_TABLE) - _SCENARIO_STAGE2)} extra="
        f"{sorted(_SCENARIO_STAGE2 - set(STAGE2_TABLE))}"
    )


def minimal_exu_payload() -> Dict[str, int]:
    """Return a complete legal EXU-only payload (fresh mutable copy)."""
    return dict(_MINIMAL_EXU_VALUES)


def expected_stage2_for_exu(payload: Mapping[str, Any]) -> Dict[str, int]:
    """Independent fixed-answer property for an EXU-only accepted request.

    Source: design spec R-GATING / R-PIPELINE and verification ORACLE-GATING /
    ORACLE-PIPE: with replay inactive, no flushAfter window and no output-cycle
    robFlush, the EXU source is the only candidate, so it is accepted and next
    cycle presents valid=1, every EXU payload field bit-identical, and the two
    derived markers isFromLoad=0 / debugIsMemVio=0.

    The returned mapping is derived only from the caller's request bytes; it
    never reads a DUT snapshot.  It is intentionally limited to the minimal
    EXU-only case and is not a general selection/flush oracle.
    """
    canonical = _canonicalize_channel("exu", payload)
    if canonical["valid"] != 1:
        raise IllegalFieldValueError(
            "expected_stage2_for_exu requires exu.valid=1"
        )
    expected: Dict[str, int] = {
        logical: int(canonical[logical]) for logical in EXU_TABLE
    }
    expected["valid"] = 1
    expected["isFromLoad"] = 0
    expected["debugIsMemVio"] = 0
    if set(expected) != set(STAGE2_TABLE):  # pragma: no cover - guarded above
        raise RuntimeError("expected stage2 mapping does not match the API table")
    return expected
