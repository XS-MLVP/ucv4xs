"""Transaction and legal-domain definitions for ExceptionInfoGen.

These classes describe what the environment drives and observes.  They do not
compute expected DUT results; independent behavior lives in model.py.

Validation rejects illegal value ranges and explicit unknown/missing fields
(direct dataclass construction raises TypeError on unknown keys; ``from_mapping``
reports unknown and missing keys by name).  The four transaction events are
represented separately: RequestHandle (issued), AcceptanceRecord (accepted),
ResponseRecord (response sampled at actual width with full-precision expected),
and the environment ``finish`` completion summary.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional

from .ports import (
    EXPORTED_EXCEPTION_VEC_BITS,
    OPTIONAL_REQUEST_FIELDS,
    PORT_CONSTANT_FIELDS,
    REQUEST_PORT_COUNT,
)

MASK64 = (1 << 64) - 1


def _check_bit(value: Any, name: str) -> int:
    if type(value) is not int or value not in (0, 1):
        raise ValueError(f"{name} must be 0 or 1, got {value!r}")
    return value


def _check_uint(value: Any, width: int, name: str) -> int:
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(f"{name} must be an unsigned {width}-bit integer, got {value!r}")
    return value


def _validate_mapping_fields(
    kind: str,
    data: Any,
    *,
    allowed: Iterable[str],
    required: Iterable[str] = (),
) -> Mapping[str, Any]:
    """Reject unknown keys and missing required keys instead of filling defaults."""
    if not isinstance(data, Mapping):
        raise TypeError(f"{kind} expects a mapping, got {type(data).__name__}")
    allowed_set = set(allowed)
    unknown = sorted(set(data) - allowed_set)
    if unknown:
        raise ValueError(f"{kind}: unknown field(s): {', '.join(unknown)}")
    missing = sorted(set(required) - set(data))
    if missing:
        raise ValueError(f"{kind}: missing required field(s): {', '.join(missing)}")
    return data


@dataclass(frozen=True)
class RobPtr:
    flag: int = 0
    value: int = 0
    isFormer: int = 0

    def __post_init__(self):
        object.__setattr__(self, "flag", _check_bit(self.flag, "robIdx.flag"))
        object.__setattr__(self, "value", _check_uint(self.value, 8, "robIdx.value"))
        object.__setattr__(self, "isFormer", _check_bit(self.isFormer, "robIdx.isFormer"))

    def as_tuple(self) -> tuple[int, int, int]:
        return (self.flag, self.value, self.isFormer)

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "RobPtr":
        data = _validate_mapping_fields("robIdx", data, allowed=("flag", "value", "isFormer"))
        return cls(**data)


@dataclass(frozen=True)
class Redirect:
    valid: int = 0
    level: int = 0
    robIdx: RobPtr = field(default_factory=RobPtr)

    def __post_init__(self):
        object.__setattr__(self, "valid", _check_bit(self.valid, "redirect.valid"))
        object.__setattr__(self, "level", _check_bit(self.level, "redirect.level"))
        if not isinstance(self.robIdx, RobPtr):
            raise TypeError("redirect.robIdx must be a RobPtr")

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "Redirect":
        data = _validate_mapping_fields(
            "redirect", data, allowed=("valid", "level", "robIdx")
        )
        payload = dict(data)
        if "robIdx" in payload and isinstance(payload["robIdx"], Mapping):
            payload["robIdx"] = RobPtr.from_mapping(payload["robIdx"])
        return cls(**payload)


@dataclass(frozen=True)
class Csr:
    satp_mode: int = 0
    vsatp_mode: int = 0
    hgatp_mode: int = 0
    priv_virt: int = 0
    priv_dmode: int = 0

    def __post_init__(self):
        object.__setattr__(self, "satp_mode", _check_uint(self.satp_mode, 4, "csr.satp_mode"))
        object.__setattr__(self, "vsatp_mode", _check_uint(self.vsatp_mode, 4, "csr.vsatp_mode"))
        object.__setattr__(self, "hgatp_mode", _check_uint(self.hgatp_mode, 4, "csr.hgatp_mode"))
        object.__setattr__(self, "priv_virt", _check_bit(self.priv_virt, "csr.priv_virt"))
        object.__setattr__(self, "priv_dmode", _check_uint(self.priv_dmode, 2, "csr.priv_dmode"))

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "Csr":
        data = _validate_mapping_fields(
            "csr",
            data,
            allowed=("satp_mode", "vsatp_mode", "hgatp_mode", "priv_virt", "priv_dmode"),
        )
        return cls(**data)


@dataclass(frozen=True)
class Request:
    port: int
    robIdx: RobPtr = field(default_factory=RobPtr)
    exceptionVec: int = 0
    vaddr: int = 0
    vaNeedExt: Optional[int] = None
    isHyper: Optional[int] = None
    gpaddr: Optional[int] = None
    isForVSnonLeafPTE: Optional[int] = None
    valid: int = 1

    def __post_init__(self):
        if type(self.port) is not int or not 0 <= self.port < REQUEST_PORT_COUNT:
            raise ValueError(f"request port must be 0..{REQUEST_PORT_COUNT - 1}, got {self.port!r}")
        if not isinstance(self.robIdx, RobPtr):
            raise TypeError("request.robIdx must be a RobPtr")
        object.__setattr__(self, "valid", _check_bit(self.valid, "request.valid"))
        exc = _check_uint(self.exceptionVec, 24, "request.exceptionVec")
        allowed = 0
        for bit in EXPORTED_EXCEPTION_VEC_BITS[self.port]:
            allowed |= 1 << bit
        if exc & ~allowed:
            raise ValueError(
                f"request port {self.port} exceptionVec {exc:#x} uses unexported bits "
                f"{exc & ~allowed:#x}; exported mask is {allowed:#x}"
            )
        object.__setattr__(self, "exceptionVec", exc)
        object.__setattr__(self, "vaddr", _check_uint(self.vaddr, 64, "request.vaddr"))
        for field_name, width in (("gpaddr", 64),):
            value = getattr(self, field_name)
            if value is not None:
                value = _check_uint(value, width, f"request.{field_name}")
                constant = PORT_CONSTANT_FIELDS[self.port].get(field_name)
                if constant is not None and value != constant:
                    raise ValueError(
                        f"request port {self.port} field {field_name} is tied to constant {constant}, "
                        f"cannot drive {value}"
                    )
                object.__setattr__(self, field_name, value)
        for field_name in ("vaNeedExt", "isHyper", "isForVSnonLeafPTE"):
            value = getattr(self, field_name)
            if value is not None:
                value = _check_bit(value, f"request.{field_name}")
                constant = PORT_CONSTANT_FIELDS[self.port].get(field_name)
                if constant is not None and value != constant:
                    raise ValueError(
                        f"request port {self.port} field {field_name} is tied to constant {constant}, "
                        f"cannot drive {value}"
                    )
                object.__setattr__(self, field_name, value)
        if self.valid == 1:
            missing = [
                field_name
                for field_name in OPTIONAL_REQUEST_FIELDS
                if getattr(self, field_name) is None
                and field_name not in PORT_CONSTANT_FIELDS[self.port]
            ]
            if missing:
                raise ValueError(
                    f"request port {self.port}: missing required field(s) {missing} for valid=1; "
                    "provide them explicitly instead of relying on implicit zero fill"
                )

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "Request":
        allowed = (
            "port",
            "robIdx",
            "exceptionVec",
            "vaddr",
            "vaNeedExt",
            "isHyper",
            "gpaddr",
            "isForVSnonLeafPTE",
            "valid",
        )
        data = _validate_mapping_fields("request", data, allowed=allowed, required=("port",))
        payload = dict(data)
        if "robIdx" in payload and isinstance(payload["robIdx"], Mapping):
            payload["robIdx"] = RobPtr.from_mapping(payload["robIdx"])
        return cls(**payload)

    def effective_field(self, name: str) -> int:
        value = getattr(self, name)
        if value is not None:
            return value
        if name in PORT_CONSTANT_FIELDS[self.port]:
            return PORT_CONSTANT_FIELDS[self.port][name]
        return 0


@dataclass(frozen=True)
class CycleInput:
    requests: tuple[Request, ...] = ()
    redirect: Redirect = field(default_factory=Redirect)
    csr: Csr = field(default_factory=Csr)
    reset: int = 0

    def __post_init__(self):
        object.__setattr__(self, "reset", _check_bit(self.reset, "cycle.reset"))
        if not isinstance(self.redirect, Redirect):
            raise TypeError("cycle.redirect must be a Redirect")
        if not isinstance(self.csr, Csr):
            raise TypeError("cycle.csr must be a Csr")
        reqs = tuple(self.requests)
        seen: set[int] = set()
        for req in reqs:
            if not isinstance(req, Request):
                raise TypeError("cycle.requests must contain Request objects")
            if req.port in seen:
                raise ValueError(f"duplicate request port {req.port} in one cycle")
            seen.add(req.port)
        object.__setattr__(self, "requests", reqs)

    def normalized_requests(self) -> tuple[Request, ...]:
        by_port = {req.port: req for req in self.requests}
        return tuple(
            by_port.get(port, Request(port=port, valid=0))
            for port in range(REQUEST_PORT_COUNT)
        )

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "CycleInput":
        data = _validate_mapping_fields(
            "cycle_input", data, allowed=("requests", "redirect", "csr", "reset")
        )
        payload = dict(data)
        if "requests" in payload:
            payload["requests"] = tuple(
                Request.from_mapping(item) if isinstance(item, Mapping) else item
                for item in payload["requests"]
            )
        if "redirect" in payload and isinstance(payload["redirect"], Mapping):
            payload["redirect"] = Redirect.from_mapping(payload["redirect"])
        if "csr" in payload and isinstance(payload["csr"], Mapping):
            payload["csr"] = Csr.from_mapping(payload["csr"])
        return cls(**payload)


@dataclass(frozen=True)
class OutputSnapshot:
    vaddr: int
    gpaddr: int
    isForVSnonLeafPTE: int
    widths: dict[str, int] = field(default_factory=dict)
    tick: Any = None
    phase: Any = None
    raw: Any = None

    def as_tuple(self) -> tuple[int, int, int]:
        return (self.vaddr, self.gpaddr, self.isForVSnonLeafPTE)


@dataclass(frozen=True)
class ExpectedOutput:
    vaddr: int
    gpaddr: int
    isForVSnonLeafPTE: int

    def as_tuple(self) -> tuple[int, int, int]:
        return (self.vaddr, self.gpaddr, self.isForVSnonLeafPTE)


@dataclass(frozen=True)
class RequestHandle:
    """Event 1 (request issued): validated transaction queued by the environment.

    Issuing does not advance the clock.  The environment drives the request on
    the next rising edge when ``wait_accepted`` is awaited.
    """

    transaction_id: int
    request: Request
    issued_cycle: int

    @property
    def port(self) -> int:
        return self.request.port


@dataclass(frozen=True)
class AcceptanceRecord:
    """Event 2 (request accepted/rejected): result of the s0 rising-edge sample."""

    transaction_id: int
    port: int
    accepted: bool
    reason: str
    edge_cycle: int
    accepted_cycle: Optional[int]
    tick: Any = None
    valid: bool = False
    has_exception: bool = False
    flushed: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "transaction_id": self.transaction_id,
            "port": self.port,
            "accepted": self.accepted,
            "reason": self.reason,
            "edge_cycle": self.edge_cycle,
            "accepted_cycle": self.accepted_cycle,
            "valid": self.valid,
            "has_exception": self.has_exception,
            "flushed": self.flushed,
        }


@dataclass(frozen=True)
class ResponseRecord:
    """Event 3 (response returned): sampled output at the contract response edge.

    ``actual`` and ``sampled_widths`` keep the widths actually sampled from the
    DUT binding; ``expected`` and ``spec_widths`` keep full specification
    precision independently of what the binding happens to export.
    """

    transaction_id: int
    port: int
    actual: OutputSnapshot
    expected: Optional[ExpectedOutput]
    sampled_widths: dict[str, int]
    spec_widths: dict[str, int]
    accepted_cycle: int
    response_cycle: int
    latency_cycles: int
    matrix_id: Optional[str] = None
    observed: tuple[OutputSnapshot, ...] = ()
    observed_stable: Optional[bool] = None


__all__ = [
    "MASK64",
    "RobPtr",
    "Redirect",
    "Csr",
    "Request",
    "CycleInput",
    "OutputSnapshot",
    "ExpectedOutput",
    "RequestHandle",
    "AcceptanceRecord",
    "ResponseRecord",
]
