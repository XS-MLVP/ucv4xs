"""Public transaction API types for TLB_1.

A query transaction has four distinct phases:

1. **issue** - the test submits a :class:`QueryRequest`;
2. **accepted** - the DUT samples ``req_valid=1`` and the request is not
   bundle-killed (:attr:`Offer.accepted`); a cancelled request is issued but
   not accepted;
3. **response** - the Result fields are sampled at the contract n+1 cycle and
   recorded together with the readable width measured at that sample
   (:class:`LaneResponse`);
4. **finish** - every accepted obligation is settled (``TLB1Env.finish``).

Validation happens at the transaction boundary.  Unknown fields, missing
required fields, out-of-range values and lane-inapplicable fields raise instead
of being silently zero-filled.  Independent expectations keep specification
precision and are never truncated to the measured readable width.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

QUERY_LANES: tuple[int, ...] = (0, 1, 2, 3)
QUERY_REQUIRED_FIELDS: tuple[str, ...] = ("lane", "vaddr", "fullva", "cmd")

# Logical query field -> (port-name suffix after ``io_requestor_<lane>_``,
# specification bit width, lanes where the port exists).
QUERY_FIELD_SPECS: dict[str, tuple[str, int, tuple[int, ...]]] = {
    "vaddr": ("req_bits_vaddr", 50, QUERY_LANES),
    "fullva": ("req_bits_fullva", 64, QUERY_LANES),
    "cmd": ("req_bits_cmd", 3, QUERY_LANES),
    "checkfullva": ("req_bits_checkfullva", 1, QUERY_LANES),
    "hyperinst": ("req_bits_hyperinst", 1, QUERY_LANES),
    "hlvx": ("req_bits_hlvx", 1, QUERY_LANES),
    "kill": ("req_bits_kill", 1, QUERY_LANES),
    "fromHwPrefetch": ("req_bits_fromHwPrefetch", 1, QUERY_LANES),
    "no_translate": ("req_bits_no_translate", 1, QUERY_LANES),
    "pmp_addr": ("req_bits_pmp_addr", 48, QUERY_LANES),
    "debug_robIdx_flag": ("req_bits_debug_robIdx_flag", 1, QUERY_LANES),
    "debug_robIdx_value": ("req_bits_debug_robIdx_value", 8, QUERY_LANES),
    "debug_robIdx_isFormer": ("req_bits_debug_robIdx_isFormer", 1, QUERY_LANES),
    "req_kill": ("req_kill", 1, (0, 1, 2)),
    "frm_mabuf": ("req_bits_frm_mabuf", 1, (3,)),
}


def _coerce_value(name: str, value: Any, width: int) -> int:
    if isinstance(value, bool):
        if width == 1:
            return int(value)
        raise TypeError(f"field {name!r} of width {width} expects int, got bool")
    if not isinstance(value, int):
        raise TypeError(f"field {name!r} expects int, got {value!r}")
    if value < 0 or value >= (1 << width):
        raise ValueError(
            f"field {name!r} value {value:#x} does not fit width {width}"
        )
    return value


@dataclass(frozen=True)
class QueryRequest:
    """Validated logical request for one Query lane.

    Required fields are ``lane``, ``vaddr``, ``fullva`` and ``cmd``.  The
    remaining producer attributes default to ``0`` (no cancellation, normal
    translation, no precheck, no late kill/prefetch).  Lane 3 has no late
    ``req_kill`` port and instead carries ``frm_mabuf``; supplying the wrong
    lane-specific field is rejected.
    """

    lane: int
    vaddr: int
    fullva: int
    cmd: int
    checkfullva: int = 0
    hyperinst: int = 0
    hlvx: int = 0
    kill: int = 0
    fromHwPrefetch: int = 0
    no_translate: int = 0
    pmp_addr: int = 0
    debug_robIdx_flag: int = 0
    debug_robIdx_value: int = 0
    debug_robIdx_isFormer: int = 0
    req_kill: int | None = None
    frm_mabuf: int | None = None

    def __post_init__(self) -> None:
        lane = self.lane
        if isinstance(lane, bool) or not isinstance(lane, int):
            raise TypeError(f"lane must be an int in {QUERY_LANES}, got {lane!r}")
        if lane not in QUERY_LANES:
            raise ValueError(f"lane must be one of {QUERY_LANES}, got {lane!r}")
        for name, (_suffix, width, allowed_lanes) in QUERY_FIELD_SPECS.items():
            value = getattr(self, name)
            if value is None:
                if lane in allowed_lanes:
                    object.__setattr__(self, name, 0)
                continue
            if lane not in allowed_lanes:
                raise ValueError(
                    f"field {name!r} is not a lane {lane} port "
                    f"(allowed lanes: {allowed_lanes})"
                )
            object.__setattr__(self, name, _coerce_value(name, value, width))
        for name in QUERY_REQUIRED_FIELDS:
            if name == "lane":
                continue
            if getattr(self, name) is None:
                raise ValueError(f"missing required query field: {name!r}")

    @classmethod
    def from_mapping(cls, fields: Mapping[str, Any]) -> "QueryRequest":
        if not isinstance(fields, Mapping):
            raise TypeError(
                f"query request expects a mapping, got {type(fields).__name__}"
            )
        allowed = set(QUERY_REQUIRED_FIELDS) | set(QUERY_FIELD_SPECS)
        unknown = sorted(set(fields) - allowed)
        if unknown:
            raise ValueError(f"unknown query request field(s): {unknown}")
        missing = [name for name in QUERY_REQUIRED_FIELDS if name not in fields]
        if missing:
            raise ValueError(f"missing required query request field(s): {missing}")
        return cls(**dict(fields))

    @property
    def expected_resp_valid(self) -> int:
        """Independent P-ISSUE expectation: valid & not bundle-killed."""
        return 0 if self.kill else 1

    def to_port_fields(self) -> dict[str, int]:
        """Map this logical request onto the DUT input port names for its lane."""
        fields = {f"io_requestor_{self.lane}_req_valid": 1}
        for name, (suffix, _width, _lanes) in QUERY_FIELD_SPECS.items():
            value = getattr(self, name)
            if value is None:
                continue
            fields[f"io_requestor_{self.lane}_{suffix}"] = int(value)
        return fields


@dataclass(frozen=True)
class Offer:
    """Result of issuing a request: issuance and acceptance are distinct."""

    request: QueryRequest
    issued: bool
    accepted: bool
    cancelled: bool
    cycle_index: int
    tick: Any
    record: Any

    @property
    def lane(self) -> int:
        return self.request.lane


@dataclass(frozen=True)
class LaneResponse:
    """Immutable n+1 Result sample with readable widths measured at sample time."""

    lane: int
    resp_valid: int
    values: Mapping[str, int]
    widths: Mapping[str, int]
    spec_widths: Mapping[str, int]
    cycle_index: int
    tick: Any

    @property
    def width_mismatches(self) -> dict[str, tuple[int, int]]:
        """Return ``{field: (spec_width, readable_width)}`` for this sample."""
        return {
            name: (self.spec_widths[name], self.widths[name])
            for name in self.values
            if self.widths[name] != self.spec_widths[name]
        }

    def normalized_expected(self, expected: Mapping[str, Any]) -> dict[str, int]:
        """Reject unknown expected fields and values outside specification width."""
        if not isinstance(expected, Mapping):
            raise TypeError(
                f"expected must be a mapping, got {type(expected).__name__}"
            )
        normalized: dict[str, int] = {}
        prefix = f"io_requestor_{self.lane}_"
        for key, value in expected.items():
            if not isinstance(key, str):
                raise TypeError(f"expected field name must be str, got {key!r}")
            short = key[len(prefix):] if key.startswith(prefix) else key
            if short not in self.values:
                raise ValueError(
                    f"lane {self.lane} has no public Result field {key!r}"
                )
            normalized[short] = _coerce_value(
                short, value, self.spec_widths[short]
            )
        return normalized
