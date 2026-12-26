"""Immutable transaction records for the ICacheBuffer verification environment.

The fields and widths come from the signed design specification
(`docs/spec/design/ICacheBuffer.md`) and the real generated DUT port list.
Values are validated here so an out-of-range transaction is rejected instead of
being silently truncated or padded before it reaches the DUT.

The checks below enforce only the *port-shape* legal domain (required fields,
rejected unknown fields, exact unsigned widths).  The semantic producer
contract (TL encoding, alignment, source uniqueness, ...) remains `open` in the
signed verification specification and is deliberately not invented here.
"""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Mapping

# Widths are the real top-level port widths from ICacheBuffer.sv.
A_SOURCE_WIDTH = 4
A_ADDRESS_WIDTH = 48
A_USER_ALIAS_WIDTH = 2

D_OPCODE_WIDTH = 4
D_PARAM_WIDTH = 2
D_SIZE_WIDTH = 3
D_SOURCE_WIDTH = 4
D_SINK_WIDTH = 10
D_DENIED_WIDTH = 1
D_DATA_WIDTH = 256
D_CORRUPT_WIDTH = 1

# A-channel exported constants (design specification R-A-CONST).  The internal
# mask/data fields are intentionally absent: they have no top-level port.
A_EXPECTED_CONSTANTS = {
    "opcode": 0x4,
    "param": 0x0,
    "size": 0x6,
    "user_reqSource": 0x1,
    "corrupt": 0x0,
}
A_PASSTHROUGH_FIELDS = ("source", "address", "user_alias")
A_OUTPUT_FIELDS = (
    "opcode",
    "param",
    "size",
    "source",
    "address",
    "user_alias",
    "user_reqSource",
    "corrupt",
)

# D-channel exported fields (design specification R-D-FIELDS).  param/size/sink
# are driven into the DUT but have no top-level output port, so they are not
# part of the observable D response.
D_EXPORTED_FIELDS = ("opcode", "source", "denied", "data", "corrupt")

# Exact accepted field sets.  Unknown or missing fields are rejected instead of
# being ignored or defaulted to zero (guide_doc/ut_environment.md).
A_REQUEST_FIELDS = ("source", "address", "user_alias")
D_RESPONSE_FIELDS = (
    "opcode",
    "param",
    "size",
    "source",
    "sink",
    "denied",
    "data",
    "corrupt",
)


def _check_unsigned(name: str, value: int, width: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    upper = (1 << width) - 1
    if value < 0 or value > upper:
        raise ValueError(
            f"{name}={value} is outside the {width}-bit unsigned range 0..{upper}"
        )
    return value


def _require_exact_mapping(
    owner: str, data: Mapping, required: tuple[str, ...]
) -> dict[str, int]:
    """Return the exact required fields or raise on missing/unknown keys."""
    if not isinstance(data, Mapping):
        raise TypeError(
            f"{owner} mapping must be a Mapping, got {type(data).__name__}"
        )
    keys = list(data.keys())
    bad_types = [key for key in keys if not isinstance(key, str)]
    if bad_types:
        raise TypeError(f"{owner} mapping keys must be strings, got {bad_types!r}")
    present = set(keys)
    missing = [name for name in required if name not in present]
    unknown = sorted(present - set(required))
    if missing or unknown:
        details = []
        if missing:
            details.append(f"missing field(s): {', '.join(missing)}")
        if unknown:
            details.append(f"unknown field(s): {', '.join(unknown)}")
        raise ValueError(f"{owner} mapping invalid: " + "; ".join(details))
    return {name: data[name] for name in required}


@dataclass(frozen=True, slots=True)
class ARequest:
    """One accepted auto_in_a request identity (source/address/user_alias)."""

    source: int
    address: int
    user_alias: int

    def __post_init__(self) -> None:
        _check_unsigned("ARequest.source", self.source, A_SOURCE_WIDTH)
        _check_unsigned("ARequest.address", self.address, A_ADDRESS_WIDTH)
        _check_unsigned("ARequest.user_alias", self.user_alias, A_USER_ALIAS_WIDTH)

    @classmethod
    def from_mapping(cls, data: Mapping) -> "ARequest":
        """Build an ARequest from an exact field mapping (no extra/defaults)."""
        return cls(**_require_exact_mapping(cls.__name__, data, A_REQUEST_FIELDS))

    def as_dict(self) -> dict[str, int]:
        return {
            "source": self.source,
            "address": self.address,
            "user_alias": self.user_alias,
        }


@dataclass(frozen=True, slots=True)
class DResponse:
    """One accepted auto_out_d response, including fields not exported by in.d."""

    opcode: int
    param: int
    size: int
    source: int
    sink: int
    denied: int
    data: int
    corrupt: int

    def __post_init__(self) -> None:
        _check_unsigned("DResponse.opcode", self.opcode, D_OPCODE_WIDTH)
        _check_unsigned("DResponse.param", self.param, D_PARAM_WIDTH)
        _check_unsigned("DResponse.size", self.size, D_SIZE_WIDTH)
        _check_unsigned("DResponse.source", self.source, D_SOURCE_WIDTH)
        _check_unsigned("DResponse.sink", self.sink, D_SINK_WIDTH)
        _check_unsigned("DResponse.denied", self.denied, D_DENIED_WIDTH)
        _check_unsigned("DResponse.data", self.data, D_DATA_WIDTH)
        _check_unsigned("DResponse.corrupt", self.corrupt, D_CORRUPT_WIDTH)

    @classmethod
    def from_mapping(cls, data: Mapping) -> "DResponse":
        """Build a DResponse from an exact field mapping (no extra/defaults)."""
        return cls(**_require_exact_mapping(cls.__name__, data, D_RESPONSE_FIELDS))

    def as_dict(self) -> dict[str, int]:
        return {
            "opcode": self.opcode,
            "param": self.param,
            "size": self.size,
            "source": self.source,
            "sink": self.sink,
            "denied": self.denied,
            "data": self.data,
            "corrupt": self.corrupt,
        }

    def expected_output(self) -> dict[str, int]:
        """Return the five exported fields expected on auto_in_d."""
        return {name: getattr(self, name) for name in D_EXPORTED_FIELDS}


@dataclass(frozen=True, slots=True)
class ADelivery:
    """Snapshot of the exported auto_out_a fields at a delivery handshake."""

    opcode: int
    param: int
    size: int
    source: int
    address: int
    user_alias: int
    user_reqSource: int
    corrupt: int

    @classmethod
    def from_snapshot(cls, bits: Mapping[str, int]) -> "ADelivery":
        return cls(
            opcode=int(bits["opcode"]),
            param=int(bits["param"]),
            size=int(bits["size"]),
            source=int(bits["source"]),
            address=int(bits["address"]),
            user_alias=int(bits["user_alias"]),
            user_reqSource=int(bits["user_reqSource"]),
            corrupt=int(bits["corrupt"]),
        )

    @classmethod
    def expected_for(cls, request: ARequest) -> "ADelivery":
        """Independent expected delivery for one accepted request."""
        return cls(**expected_a_output(request))

    def as_dict(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in A_OUTPUT_FIELDS}


@dataclass(frozen=True, slots=True)
class DDelivery:
    """Snapshot of the exported auto_in_d fields at one valid output beat."""

    opcode: int
    source: int
    denied: int
    data: int
    corrupt: int

    @classmethod
    def from_snapshot(cls, bits: Mapping[str, int]) -> "DDelivery":
        return cls(
            opcode=int(bits["opcode"]),
            source=int(bits["source"]),
            denied=int(bits["denied"]),
            data=int(bits["data"]),
            corrupt=int(bits["corrupt"]),
        )

    @classmethod
    def expected_for(cls, response: DResponse) -> "DDelivery":
        """Independent expected output beat for one accepted response."""
        return cls(**response.expected_output())

    def as_dict(self) -> dict[str, int]:
        return {name: getattr(self, name) for name in D_EXPORTED_FIELDS}


def expected_a_output(request: ARequest) -> dict[str, int]:
    """Independent expected auto_out_a fields for one accepted request.

    Constant fields come from the design specification answer table; the
    passthrough fields come only from the accepted input history.
    """
    expected = dict(A_EXPECTED_CONSTANTS)
    expected.update(request.as_dict())
    return {name: expected[name] for name in A_OUTPUT_FIELDS}
