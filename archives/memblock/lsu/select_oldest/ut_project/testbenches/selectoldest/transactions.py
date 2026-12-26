"""Transaction types for the SelectOldest combinational interface.

The exported SelectOldest interface has four input lanes (valid + 151 exported
payload bits each) and one output (valid + 151 exported payload bits).  These
immutable records validate the documented port-syntax domain before any pin
write:

* unknown or missing fields are rejected (never padded with zero);
* field values must fit their exported bit width;
* `valid` must be 0 or 1;
* a full request always contains all four lanes.

Producer reachability (robIdx window/uniqueness, isFormer conditions, invalid
lane payload constraints) is not defined by the available inputs and remains
open (R-LEGAL-DOMAIN); these records therefore validate the port-syntax domain
only and never claim production reachability.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Dict, Iterable, Mapping, Optional, Tuple

try:
    from env.bundle import (
        Bundle,
        LANE_COUNT,
        PAYLOAD_FIELDS,
        PAYLOAD_WIDTH,
        PayloadEncodingError,
    )
except ImportError:  # pragma: no cover
    from .env.bundle import (
        Bundle,
        LANE_COUNT,
        PAYLOAD_FIELDS,
        PAYLOAD_WIDTH,
        PayloadEncodingError,
    )


def _validated_payload(payload: Mapping[str, int]) -> Mapping[str, int]:
    return MappingProxyType(Bundle.validate_lane_payload(payload))


@dataclass(frozen=True)
class LaneRequest:
    """One input lane transaction (valid + all 151 exported payload bits)."""

    valid: int
    payload: Mapping[str, int]

    def __post_init__(self):
        valid = Bundle.validate_valid(self.valid)
        payload = _validated_payload(self.payload)
        object.__setattr__(self, "valid", valid)
        object.__setattr__(self, "payload", payload)

    @property
    def width(self) -> int:
        return 1 + PAYLOAD_WIDTH

    def as_mapping(self) -> Dict[str, int]:
        mapping = {"valid": int(self.valid)}
        mapping.update({field: int(self.payload[field]) for field in PAYLOAD_FIELDS})
        return mapping

    @classmethod
    def from_mapping(cls, lane: Mapping[str, int]) -> "LaneRequest":
        if not isinstance(lane, Mapping):
            raise PayloadEncodingError(
                "lane must be a mapping with 'valid' and all exported payload fields"
            )
        expected = {"valid", *PAYLOAD_FIELDS}
        keys = set(lane.keys())
        missing = sorted(expected - keys)
        unknown = sorted(keys - expected)
        if missing:
            raise PayloadEncodingError("lane is missing fields: " + ", ".join(missing))
        if unknown:
            raise PayloadEncodingError("lane contains unknown fields: " + ", ".join(unknown))
        return cls(
            valid=lane["valid"],
            payload={field: lane[field] for field in PAYLOAD_FIELDS},
        )


@dataclass(frozen=True)
class SelectVector:
    """One complete combinational request: four validated input lanes."""

    lanes: Tuple[LaneRequest, ...]

    def __post_init__(self):
        raw = tuple(self.lanes)
        if len(raw) != LANE_COUNT:
            raise PayloadEncodingError(f"expected {LANE_COUNT} lanes, got {len(raw)}")
        normalized = []
        for index, lane in enumerate(raw):
            if isinstance(lane, LaneRequest):
                normalized.append(lane)
            elif isinstance(lane, Mapping):
                normalized.append(LaneRequest.from_mapping(lane))
            else:
                raise PayloadEncodingError(
                    f"lane {index} must be a LaneRequest or mapping, "
                    f"got {type(lane).__name__}"
                )
        object.__setattr__(self, "lanes", tuple(normalized))

    @classmethod
    def from_lanes(cls, lanes: Iterable) -> "SelectVector":
        return cls(tuple(lanes))

    def as_mappings(self):
        return [lane.as_mapping() for lane in self.lanes]

    def snapshot(self) -> Dict[str, object]:
        return {"inputs": self.as_mappings()}


@dataclass(frozen=True)
class SelectResponse:
    """Observed combinational response snapshot for one request."""

    valid: int
    payload: Mapping[str, int]

    def __post_init__(self):
        valid = Bundle.validate_valid(self.valid)
        payload = _validated_payload(self.payload)
        object.__setattr__(self, "valid", valid)
        object.__setattr__(self, "payload", payload)

    def as_bits(self) -> Mapping[str, int]:
        return self.payload

    def to_dict(self) -> Dict[str, object]:
        return {"out_valid": int(self.valid), "out_bits": dict(self.payload)}


@dataclass
class SelectTransaction:
    """Lifecycle handle distinguishing emit, accept, response and completion.

    For the purely combinational SelectOldest there is no clock edge or
    ready/valid handshake.  The lifecycle is still explicit:

    * emitted: all four lanes were validated and driven through the unique
      driver; the combinational output has not been settled or captured yet;
    * accepted: `RefreshComb` settled the emitted vector (immediate
      combinational acceptance, no queue and no handshake);
    * responded: the immutable output snapshot was captured into
      `SelectResponse` after acceptance;
    * completed: the response was compared with the independent expected and
      the completion obligation for this request was discharged.
    """

    transaction_id: int
    request: SelectVector
    emitted: bool = False
    accepted: bool = False
    responded: bool = False
    completed: bool = False
    checked: bool = False
    response: Optional[SelectResponse] = None
    expected: Optional[Mapping[str, object]] = None
    acceptance_note: str = (
        "combinational: accepted when the full 4-lane vector is emitted and "
        "RefreshComb settles; no clock/reset/ready handshake"
    )

    @property
    def phase(self) -> str:
        if self.completed:
            return "completed"
        if self.responded:
            return "responded"
        if self.accepted:
            return "accepted"
        if self.emitted:
            return "emitted"
        return "created"

    @property
    def outstanding(self) -> bool:
        return not self.completed


__all__ = [
    "LaneRequest",
    "SelectResponse",
    "SelectTransaction",
    "SelectVector",
]
