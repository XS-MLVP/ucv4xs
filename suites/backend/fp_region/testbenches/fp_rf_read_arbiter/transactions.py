"""Transaction payload and channel field contracts for FpRFReadArbiter.

Sources (requirements, not verified behaviour):

* ``docs/spec/design/FpRFReadArbiter.md`` - port table, channel map and the
  payload widths ``addr[7:0]``, ``robIdx_flag``, ``robIdx_value[7:0]``,
  ``robIdx_isFormer``, ``chanelIdx[2:0]``, ``issueValid``.
* ``docs/spec/verification/FpRFReadArbiter.md`` - observation and sampling
  conventions.

A transaction is one read-request channel payload (``valid`` plus the six
payload fields).  This module only declares field names, widths and the legal
value domain; it never reads the DUT to build an expected answer and it never
advances the simulation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional, Tuple

# Transaction payload fields in declaration order.  These are the field names
# exposed by the environment and the checker; the RTL pin name for each field is
# given by ``PIN_FIELD_SUFFIX`` below.
PAYLOAD_FIELDS: Tuple[str, ...] = (
    "valid",
    "addr",
    "robIdx_flag",
    "robIdx_value",
    "robIdx_isFormer",
    "chanelIdx",
    "issueValid",
)

# Transaction field -> RTL pin-name suffix (``<channel>_<suffix>``).
PIN_FIELD_SUFFIX: Mapping[str, str] = {
    "valid": "valid",
    "addr": "bits_addr",
    "robIdx_flag": "bits_robIdx_flag",
    "robIdx_value": "bits_robIdx_value",
    "robIdx_isFormer": "bits_robIdx_isFormer",
    "chanelIdx": "bits_chanelIdx",
    "issueValid": "bits_issueValid",
}

# Bit width of each payload field, taken from the independent design spec.
PAYLOAD_WIDTHS: Mapping[str, int] = {
    "valid": 1,
    "addr": 8,
    "robIdx_flag": 1,
    "robIdx_value": 8,
    "robIdx_isFormer": 1,
    "chanelIdx": 3,
    "issueValid": 1,
}

# Input-side acceptance indicator; not part of the payload.
READY_FIELD = "ready"
READY_WIDTH = 1

# Ordered pin-name suffixes for leaf discovery: longest first so that
# ``bits_robIdx_value`` wins over ``robIdx_value`` style prefixes.
PIN_SUFFIX_TO_FIELD: Tuple[Tuple[str, str], ...] = tuple(
    sorted(
        [(suffix, field) for field, suffix in PIN_FIELD_SUFFIX.items()]
        + [(READY_FIELD, READY_FIELD)],
        key=lambda item: len(item[0]),
        reverse=True,
    )
)


@dataclass(frozen=True)
class ReadRequest:
    """One legal read-request payload for the 51 input channels.

    ``valid=0`` represents an idle channel.  Every field must fit in its
    declared hardware width; out-of-range or negative values are rejected at
    construction time instead of being silently truncated or zero-filled.
    """

    valid: int = 0
    addr: int = 0
    robIdx_flag: int = 0
    robIdx_value: int = 0
    robIdx_isFormer: int = 0
    chanelIdx: int = 0
    issueValid: int = 0

    def __post_init__(self) -> None:
        for field, width in PAYLOAD_WIDTHS.items():
            value = getattr(self, field)
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError(
                    f"ReadRequest.{field} must be an int, got {type(value).__name__}"
                )
            limit = 1 << width
            if not 0 <= value < limit:
                raise ValueError(
                    f"ReadRequest.{field}={value} outside legal domain [0, {limit - 1}]"
                )

    def as_fields(self) -> dict[str, int]:
        """Return the payload as a field mapping keyed by transaction name."""
        return {field: getattr(self, field) for field in PAYLOAD_FIELDS}

    @classmethod
    def from_fields(cls, fields: Mapping[str, Any]) -> "ReadRequest":
        """Build a request from a field mapping, rejecting missing/extra keys."""
        missing = set(PAYLOAD_FIELDS) - set(fields)
        extra = set(fields) - set(PAYLOAD_FIELDS)
        if missing or extra:
            raise KeyError(
                f"ReadRequest field mismatch: missing={sorted(missing)} "
                f"extra={sorted(extra)}"
            )
        return cls(**{field: fields[field] for field in PAYLOAD_FIELDS})

    @property
    def is_valid(self) -> bool:
        return bool(self.valid)


class TransactionObligationError(AssertionError):
    """An emitted request was still unsettled when settlement was required."""


def normalize_request(value: "ReadRequest | Mapping[str, Any]") -> ReadRequest:
    """Validate one offer and return an immutable :class:`ReadRequest`.

    Missing fields, unknown fields, non-integer values and values outside the
    declared hardware width all raise here.  Nothing is zero-filled or
    truncated; the same validator is used by the driver and by tests.
    """
    if isinstance(value, ReadRequest):
        return value
    if not isinstance(value, Mapping):
        raise TypeError(
            f"request must be ReadRequest or mapping, got {type(value).__name__}"
        )
    return ReadRequest.from_fields(value)


@dataclass(frozen=True)
class AcceptedRequest:
    """One actual accept: ``valid=1 && ready=1`` at a sampled rising edge."""

    channel: str
    uid: int
    request: ReadRequest
    repeat: bool = False


@dataclass(frozen=True)
class OutputTransaction:
    """One observed output sample on a ``valid=1`` edge (output has no ready)."""

    channel: str
    tick: int
    request: ReadRequest


@dataclass(frozen=True)
class CycleResult:
    """Transaction view of one sampled rising edge.

    ``offered`` is the request state driven for every input channel at the
    edge, ``accepted`` records only inputs that actually fired
    (``valid=1 && ready=1``) and ``outputs`` records every output channel whose
    ``valid`` is asserted.  Emission, acceptance and output are deliberately
    separate: an offer is not an accept and an output is not a response
    handshake.
    """

    tick: int
    offered: Mapping[str, ReadRequest]
    accepted: Tuple[AcceptedRequest, ...]
    outputs: Tuple[OutputTransaction, ...]
    snapshot: Any = None

    def accepted_on(self, channel: str) -> Optional[AcceptedRequest]:
        for event in self.accepted:
            if event.channel == channel:
                return event
        return None

    def output_of(self, channel: str) -> Optional[OutputTransaction]:
        for event in self.outputs:
            if event.channel == channel:
                return event
        return None

    @property
    def accepted_channels(self) -> Tuple[str, ...]:
        return tuple(event.channel for event in self.accepted)


# ---------------------------------------------------------------------------
# Minimal independent criteria for later basic-API tests.
#
# These helpers are computed only from the spec rules and the request payloads
# that were already driven.  They never read a DUT output or internal state, so
# closing the optional reference-model stage cannot remove the independent
# expectation for the basic API path.
# ---------------------------------------------------------------------------


def expected_pass_output(request: ReadRequest) -> Dict[str, int]:
    """``#P-PASS``: a pass-through output equals the same-cycle input payload."""
    return request.as_fields()


def expected_arb_valid(request0: ReadRequest, request1: ReadRequest) -> int:
    """``#P-ARB``: arbitration output valid is the logical OR of the inputs."""
    return int(request0.valid) | int(request1.valid)


def expected_arb_single(
    request0: ReadRequest, request1: ReadRequest
) -> Optional[ReadRequest]:
    """``#P-ARB`` single-valid selection; dual-valid needs an age oracle.

    Returns the sole valid request, ``None`` for the idle case, and raises for a
    dual-valid pair because choosing the older request requires the independent
    age key from the reference-model stage.
    """
    if request0.valid and not request1.valid:
        return request0
    if request1.valid and not request0.valid:
        return request1
    if not request0.valid and not request1.valid:
        return None
    raise ValueError("dual-valid arbitration needs an independent age oracle")


def age_key_older(request0: ReadRequest, request1: ReadRequest) -> Optional[bool]:
    """Return ``True`` when ``request0`` is older than ``request1``.

    Independent age key from the confirmed two-input oldest-first rule
    (``docs/spec/design/FpRFReadArbiter.md#P-ARB`` and
    ``docs/spec/verification/FpRFReadArbiter.md`` ``S-AGE-*``): compare the
    ``robIdx`` wrap relation first, then ``isFormer``, then ``chanelIdx``.

    * different ``robIdx_flag``: the wrap relation reverses the value compare, so
      the request with the larger ``robIdx_value`` is older;
    * equal ``robIdx_flag`` and different values: the smaller value is older;
    * equal flag/value and different ``robIdx_isFormer``: ``isFormer=1`` is older;
    * equal flag/value/``isFormer`` and different ``chanelIdx``: the smaller
      channel index is older.

    ``None`` means the pair is indistinguishable (the open ``OPEN-TIE-01`` case);
    callers must not treat that as a unique-selection pass.  This function is a
    pure function of the offered payloads and never reads DUT state or output.
    """
    if request0.robIdx_flag != request1.robIdx_flag:
        return request0.robIdx_value > request1.robIdx_value
    if request0.robIdx_value != request1.robIdx_value:
        return request0.robIdx_value < request1.robIdx_value
    if request0.robIdx_isFormer != request1.robIdx_isFormer:
        return request0.robIdx_isFormer == 1
    if request0.chanelIdx != request1.chanelIdx:
        return request0.chanelIdx < request1.chanelIdx
    return None
