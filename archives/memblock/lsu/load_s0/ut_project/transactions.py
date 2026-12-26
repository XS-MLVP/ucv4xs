"""Transaction identity, payload validation and acceptance/response records.

This module owns the transaction data layer for LoadUnitS0.  A request carries
the complete per-lane payload that will be driven to the DUT; construction
rejects missing or unknown fields, non-integer values and values that do not
fit the exported port width.  No missing field is silently filled with zero.

The minimal legal payload helper builds an explicit complete candidate
transaction for basic API tests.  It is a test-construction helper only:
LaneRequest.from_mapping still rejects incomplete payloads, and the candidate
values remain inferred because R-LEGAL-DOMAIN is not confirmed by an
independent producer contract.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from env.bundle import INPUT_SCHEMA, OUTPUT_SCHEMA

LANE_NAMES = ("unalign_tail", "replay", "fast_replay", "ldin")
SOURCES = ("unalign_tail", "replay_hi", "replay_lo", "fast_replay", "ldin")


class TransactionError(ValueError):
    """Base error for transaction construction and lifecycle violations."""


class UnknownLaneError(TransactionError):
    """The lane name is not one of the four exported input lanes."""


class PayloadShapeError(TransactionError):
    """A lane payload has missing or unknown fields."""


class PayloadTypeError(TransactionError):
    """A lane payload field is not an integer/bool."""


class PayloadRangeError(TransactionError):
    """A lane payload field does not fit its exported bit width."""


class ResponseError(TransactionError):
    """A response cannot be obtained for the requested transaction."""


def _lane_bits_schema(lane: str) -> Mapping[str, Any]:
    if not isinstance(lane, str) or lane not in LANE_NAMES:
        raise UnknownLaneError(
            f"unknown lane {lane!r}; expected one of {LANE_NAMES}"
        )
    return INPUT_SCHEMA[lane]["bits"]


def lane_field_widths(lane: str) -> Mapping[str, int]:
    """Return the exported bit width of every field of one input lane."""
    return MappingProxyType(
        {
            name: int(field.width if field.width is not None else 1)
            for name, field in _lane_bits_schema(lane).items()
        }
    )


LANE_FIELD_WIDTHS: Mapping[str, Mapping[str, int]] = MappingProxyType(
    {lane: lane_field_widths(lane) for lane in LANE_NAMES}
)

PIPE_OUT_FIELD_WIDTHS: Mapping[str, int] = MappingProxyType(
    {
        name: int(field.width if field.width is not None else 1)
        for name, field in OUTPUT_SCHEMA["pipe_out"]["bits"].items()
    }
)
PIPE_OUT_FIELDS = tuple(PIPE_OUT_FIELD_WIDTHS)


@dataclass(frozen=True, slots=True)
class LaneRequest:
    """One validated input-lane transaction (identity plus exact payload)."""

    lane: str
    payload: Mapping[str, int]
    uid: int | None = None

    @property
    def source(self) -> str:
        if self.lane != "replay":
            return self.lane
        return "replay_hi" if (self.payload["entrance"] & 0x02) else "replay_lo"

    @property
    def entrance_in(self) -> int:
        return self.payload["entrance"] if "entrance" in self.payload else 0

    def value(self, name: str) -> int:
        if name not in self.payload:
            raise KeyError(f"lane {self.lane} has no field {name!r}")
        return self.payload[name]

    def as_dict(self) -> dict[str, int]:
        return dict(self.payload)

    @classmethod
    def from_mapping(
        cls,
        lane: str,
        payload: Mapping[str, Any],
        *,
        uid: int | None = None,
    ) -> "LaneRequest":
        widths = lane_field_widths(lane)
        if not isinstance(payload, Mapping):
            raise PayloadTypeError(
                f"lane {lane} payload must be a mapping, got {type(payload).__name__}"
            )
        missing = [name for name in widths if name not in payload]
        extra = [name for name in payload if name not in widths]
        if missing or extra:
            raise PayloadShapeError(
                f"lane {lane} payload shape mismatch: missing={missing}, extra={extra}"
            )
        normalized: dict[str, int] = {}
        for name in widths:
            raw = payload[name]
            if isinstance(raw, bool):
                value = int(raw)
            elif isinstance(raw, int):
                value = raw
            else:
                raise PayloadTypeError(
                    f"lane {lane} field {name} must be an integer, "
                    f"got {type(raw).__name__}"
                )
            width = widths[name]
            if value < 0 or value >= (1 << width):
                raise PayloadRangeError(
                    f"lane {lane} field {name}={value} does not fit in {width} bits"
                )
            normalized[name] = value
        if uid is not None and (isinstance(uid, bool) or not isinstance(uid, int)):
            raise PayloadTypeError(f"uid must be an integer, got {type(uid).__name__}")
        return cls(lane=lane, payload=MappingProxyType(normalized), uid=uid)

    @classmethod
    def minimal(
        cls,
        lane: str,
        *,
        uid: int | None = None,
        **overrides: int,
    ) -> "LaneRequest":
        return cls.from_mapping(lane, minimal_payload(lane, **overrides), uid=uid)


def minimal_payload(lane: str, **overrides: int) -> dict[str, int]:
    """Build an explicit complete minimal candidate payload for one lane.

    Every field is set explicitly (zero baseline, then overrides); unknown
    override keys are rejected.  This is not a substitute for validation:
    callers that construct a mapping directly still get missing/unknown field
    errors from LaneRequest.from_mapping.
    """
    widths = lane_field_widths(lane)
    unknown = sorted(set(overrides) - set(widths))
    if unknown:
        raise PayloadShapeError(
            f"lane {lane} minimal_payload unknown override fields: {unknown}"
        )
    payload = {name: 0 for name in widths}
    payload.update(overrides)
    return payload


@dataclass(frozen=True, slots=True)
class AcceptedTransaction:
    """A request that was accepted at a rising edge (valid&&ready).

    Acceptance is not the same as response consumption or completion: the
    immutable edge snapshot is retained here, and env.receive(handle) exposes
    the pipeOut response record for comparison.
    """

    request: LaneRequest
    tick: int
    snapshot: Any
    accepted: bool = True

    @property
    def lane(self) -> str:
        return self.request.lane

    @property
    def source(self) -> str:
        return self.request.source

    @property
    def uid(self) -> int | None:
        return self.request.uid

    @property
    def payload(self) -> Mapping[str, int]:
        return self.request.payload


@dataclass(frozen=True, slots=True)
class PipeOutResponse:
    """Immutable response record observed at io_pipeOut in its valid phase."""

    tick: int
    lane: str
    source: str
    valid: int
    bits: Mapping[str, int]

    def value(self, name: str) -> int:
        if name not in self.bits:
            raise KeyError(f"pipeOut response has no field {name!r}")
        return self.bits[name]

    @property
    def entrance(self) -> int:
        return self.bits["entrance"]

    def as_dict(self) -> dict[str, int]:
        return dict(self.bits)
