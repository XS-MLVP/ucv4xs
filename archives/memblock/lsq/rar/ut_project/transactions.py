"""Transaction types and legal-domain validation for LoadQueueRAR.

The legal ranges are inferred from the design specification
`docs/spec/design/LoadQueueRAR.md` (96 RAR entries, 3 query lanes, 120-entry
LQ ring, 160-entry ROB ring, 48-bit physical address).  Invalid encodings raise
`TransactionError` at the transaction boundary instead of being silently
truncated or padded.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Optional


LANE_COUNT = 3
RAR_ENTRIES = 96
LQ_ENTRIES = 120
ROB_ENTRIES = 160
PADDR_BITS = 48
MAX_PADDR = (1 << PADDR_BITS) - 1


class TransactionError(ValueError):
    """Raised when a transaction violates the declared legal input domain."""


class MissingFieldError(TransactionError):
    """A required transaction field was omitted from a mapping payload."""


class UnknownFieldError(TransactionError):
    """A transaction mapping payload contains an undeclared field."""


def _require_exact_fields(
    name: str,
    payload: Any,
    required: tuple[str, ...],
    optional: tuple[str, ...] = (),
) -> Mapping[str, Any]:
    """Validate mapping keys without ignoring unknowns or padding missing fields."""
    if not isinstance(payload, Mapping):
        raise TransactionError(
            f"{name} payload must be a mapping, got {type(payload).__name__}"
        )
    keys = set(payload.keys())
    if any(not isinstance(key, str) for key in keys):
        raise TransactionError(f"{name} field names must be strings")
    required_set = set(required)
    allowed = required_set | set(optional)
    missing = sorted(required_set - keys)
    if missing:
        raise MissingFieldError(
            f"{name} missing required field(s): {', '.join(missing)}"
        )
    unknown = sorted(keys - allowed)
    if unknown:
        raise UnknownFieldError(
            f"{name} has unknown field(s): {', '.join(unknown)}"
        )
    return payload


def _as_bit(name: str, value: Any) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return value
    raise TransactionError(f"{name} must be a 0/1 bit, got {value!r}")


def _as_uint(name: str, value: Any, *, bits: int, limit: Optional[int] = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TransactionError(f"{name} must be an integer, got {value!r}")
    maximum = (1 << bits) - 1 if limit is None else limit
    if value < 0 or value > maximum:
        raise TransactionError(
            f"{name}={value} is outside the legal range 0..{maximum}"
        )
    return value


@dataclass(frozen=True)
class RobPtr:
    """ROB pointer identity: flag, 8-bit value, and former/latter slot."""

    flag: int
    value: int
    is_former: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "flag", _as_bit("robIdx.flag", self.flag))
        object.__setattr__(
            self, "value", _as_uint("robIdx.value", self.value, bits=8, limit=ROB_ENTRIES - 1)
        )
        object.__setattr__(
            self, "is_former", _as_bit("robIdx.isFormer", self.is_former)
        )

    @classmethod
    def from_mapping(cls, payload: Any) -> "RobPtr":
        """Build a ROB pointer from an exact mapping payload."""
        fields = _require_exact_fields(
            "robIdx", payload, ("flag", "value", "is_former")
        )
        return cls(
            flag=fields["flag"],
            value=fields["value"],
            is_former=fields["is_former"],
        )


@dataclass(frozen=True)
class LqPtr:
    """LQ pointer identity: flag and 7-bit value inside the 120-entry ring."""

    flag: int
    value: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "flag", _as_bit("lqIdx.flag", self.flag))
        object.__setattr__(
            self, "value", _as_uint("lqIdx.value", self.value, bits=7, limit=LQ_ENTRIES - 1)
        )

    @classmethod
    def from_mapping(cls, payload: Any) -> "LqPtr":
        """Build an LQ pointer from an exact mapping payload."""
        fields = _require_exact_fields("lqIdx", payload, ("flag", "value"))
        return cls(flag=fields["flag"], value=fields["value"])


@dataclass(frozen=True)
class QueryRequest:
    """One asserted query-lane request payload (req.valid is implied)."""

    rob: RobPtr
    lq: LqPtr
    paddr: int
    data_valid: int = 0
    nc: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.rob, RobPtr):
            raise TransactionError("QueryRequest.rob must be a RobPtr")
        if not isinstance(self.lq, LqPtr):
            raise TransactionError("QueryRequest.lq must be an LqPtr")
        object.__setattr__(
            self, "paddr", _as_uint("paddr", self.paddr, bits=PADDR_BITS)
        )
        object.__setattr__(
            self, "data_valid", _as_bit("dataValid", self.data_valid)
        )
        object.__setattr__(self, "nc", _as_bit("nc", self.nc))

    @classmethod
    def from_mapping(cls, payload: Any) -> "QueryRequest":
        """Build a query request from an exact mapping payload."""
        fields = _require_exact_fields(
            "query", payload, ("rob", "lq", "paddr", "data_valid", "nc")
        )
        rob = fields["rob"]
        if not isinstance(rob, RobPtr):
            rob = RobPtr.from_mapping(rob)
        lq = fields["lq"]
        if not isinstance(lq, LqPtr):
            lq = LqPtr.from_mapping(lq)
        return cls(
            rob=rob,
            lq=lq,
            paddr=fields["paddr"],
            data_valid=fields["data_valid"],
            nc=fields["nc"],
        )


@dataclass(frozen=True)
class Redirect:
    """Redirect/cancel input event (redirect.valid is implied)."""

    level: int
    rob: RobPtr

    def __post_init__(self) -> None:
        object.__setattr__(self, "level", _as_bit("redirect.level", self.level))
        if not isinstance(self.rob, RobPtr):
            raise TransactionError("Redirect.rob must be a RobPtr")

    @classmethod
    def from_mapping(cls, payload: Any) -> "Redirect":
        """Build a redirect event from an exact mapping payload."""
        fields = _require_exact_fields("redirect", payload, ("level", "rob"))
        rob = fields["rob"]
        if not isinstance(rob, RobPtr):
            rob = RobPtr.from_mapping(rob)
        return cls(level=fields["level"], rob=rob)


@dataclass(frozen=True)
class Release:
    """Cacheline release input event (release.valid is implied)."""

    paddr: int

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "paddr", _as_uint("release.paddr", self.paddr, bits=PADDR_BITS)
        )

    @classmethod
    def from_mapping(cls, payload: Any) -> "Release":
        """Build a release event from an exact mapping payload."""
        fields = _require_exact_fields("release", payload, ("paddr",))
        return cls(paddr=fields["paddr"])


def _normalize_lane_tuple(name: str, values: Any) -> tuple[int, int, int]:
    if not isinstance(values, (tuple, list)) or len(values) != LANE_COUNT:
        raise TransactionError(f"{name} must contain exactly {LANE_COUNT} bits")
    return tuple(_as_bit(f"{name}[{index}]", value) for index, value in enumerate(values))


@dataclass(frozen=True)
class CycleInputs:
    """All DUT inputs for one sampled clock cycle.

    `queries[i] is None` drives `io_query_i_req_valid = 0` and idle payload
    fields.  The default instance is a fully idle, non-reset cycle.
    """

    queries: tuple[Optional[QueryRequest], Optional[QueryRequest], Optional[QueryRequest]] = (
        None,
        None,
        None,
    )
    revoke_last: tuple[int, int, int] = (0, 0, 0)
    revoke_last_last: tuple[int, int, int] = (0, 0, 0)
    redirect: Optional[Redirect] = None
    release: Optional[Release] = None
    ld_wb_ptr: LqPtr = field(default_factory=lambda: LqPtr(0, 0))
    reset: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.queries, (tuple, list)) or len(self.queries) != LANE_COUNT:
            raise TransactionError(
                f"queries must contain exactly {LANE_COUNT} entries"
            )
        for index, query in enumerate(self.queries):
            if query is not None and not isinstance(query, QueryRequest):
                raise TransactionError(
                    f"queries[{index}] must be a QueryRequest or None"
                )
        object.__setattr__(self, "queries", tuple(self.queries))
        object.__setattr__(
            self, "revoke_last", _normalize_lane_tuple("revoke_last", self.revoke_last)
        )
        object.__setattr__(
            self,
            "revoke_last_last",
            _normalize_lane_tuple("revoke_last_last", self.revoke_last_last),
        )
        if self.redirect is not None and not isinstance(self.redirect, Redirect):
            raise TransactionError("redirect must be a Redirect or None")
        if self.release is not None and not isinstance(self.release, Release):
            raise TransactionError("release must be a Release or None")
        if not isinstance(self.ld_wb_ptr, LqPtr):
            raise TransactionError("ld_wb_ptr must be an LqPtr")
        object.__setattr__(self, "reset", _as_bit("reset", self.reset))
        if self.reset and (
            any(query is not None for query in self.queries)
            or any(self.revoke_last)
            or any(self.revoke_last_last)
            or self.redirect is not None
            or self.release is not None
        ):
            raise TransactionError(
                "reset cycle requires idle query/revoke/redirect/release inputs"
            )

    @classmethod
    def from_mapping(cls, payload: Any) -> "CycleInputs":
        """Build a full cycle transaction from an exact mapping payload."""
        fields = _require_exact_fields(
            "cycle",
            payload,
            (
                "queries",
                "revoke_last",
                "revoke_last_last",
                "redirect",
                "release",
                "ld_wb_ptr",
                "reset",
            ),
        )
        raw_queries = fields["queries"]
        if not isinstance(raw_queries, (tuple, list)) or len(raw_queries) != LANE_COUNT:
            raise TransactionError(
                f"queries must contain exactly {LANE_COUNT} entries"
            )
        queries = []
        for index, item in enumerate(raw_queries):
            if item is None or isinstance(item, QueryRequest):
                queries.append(item)
            elif isinstance(item, Mapping):
                queries.append(QueryRequest.from_mapping(item))
            else:
                raise TransactionError(
                    f"queries[{index}] must be a QueryRequest, mapping or None"
                )
        redirect = fields["redirect"]
        if redirect is not None and not isinstance(redirect, Redirect):
            redirect = Redirect.from_mapping(redirect)
        release = fields["release"]
        if release is not None and not isinstance(release, Release):
            release = Release.from_mapping(release)
        ld_wb_ptr = fields["ld_wb_ptr"]
        if not isinstance(ld_wb_ptr, LqPtr):
            ld_wb_ptr = LqPtr.from_mapping(ld_wb_ptr)
        return cls(
            queries=tuple(queries),
            revoke_last=fields["revoke_last"],
            revoke_last_last=fields["revoke_last_last"],
            redirect=redirect,
            release=release,
            ld_wb_ptr=ld_wb_ptr,
            reset=fields["reset"],
        )

    @classmethod
    def idle(cls, *, reset: int = 0, ld_wb_ptr: Optional[LqPtr] = None) -> "CycleInputs":
        """Return an all-idle cycle, optionally holding reset or an ldWbPtr."""
        return cls(reset=reset, ld_wb_ptr=ld_wb_ptr or LqPtr(0, 0))

    def query_valid(self) -> tuple[int, int, int]:
        return tuple(1 if query is not None else 0 for query in self.queries)
