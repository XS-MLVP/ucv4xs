"""Complete, two-state arbiter stimulus and leaf-transfer records."""

from dataclasses import dataclass
from enum import Enum


FIELD_WIDTHS = (
    ("tgtID", 11), ("txnID", 12), ("respErr", 2), ("ccID", 2),
    ("dataID", 2), ("traceTag", 1), ("be", 32), ("data", 256),
    ("dataCheck", 32), ("poison", 4),
)
FIELD_INDEX = {name: index for index, (name, _) in enumerate(FIELD_WIDTHS)}
LANES = range(16)
Payload = tuple[int, ...]  # In FIELD_WIDTHS order.


class SampleKind(Enum):
    SNAPSHOT = "independent snapshot"
    MASK_SWEEP = "independent eligibility sweep"
    HISTORY = "designated history sample"


def lanes_in(mask: int) -> tuple[int, ...]:
    """Decode the bit positions of a lane mask in port index order."""
    return tuple(lane for lane in LANES if mask & (1 << lane))


@dataclass(frozen=True, slots=True)
class InputFrame:
    """Fully assigned two-state input, not a claim of a production-legal CHI DAT.

    All three arguments are required. Supply the 16 lanes in index order and
    each lane's ten values in FIELD_WIDTHS order, even when that lane is invalid.
    Ordered tuples/lists are copied into immutable tuples; mappings, text and
    implicit zero fill are not accepted.
    """

    valid_mask: int
    ready: int
    lane_payloads: tuple[Payload, ...]

    def __post_init__(self):
        if type(self.valid_mask) is not int or not 0 <= self.valid_mask < 1 << len(LANES):
            raise ValueError("valid_mask must be a 16-bit unsigned integer")
        if type(self.ready) is not int or self.ready not in (0, 1):
            raise ValueError("ready must be a one-bit integer")
        if not isinstance(self.lane_payloads, (tuple, list)):
            raise TypeError("lane_payloads must be an ordered tuple or list")
        if len(self.lane_payloads) != len(LANES):
            raise ValueError("a frame requires all 16 lane payloads")
        payloads = []
        for lane, payload in enumerate(self.lane_payloads):
            if not isinstance(payload, (tuple, list)):
                raise TypeError(f"lane {lane} payload must be an ordered tuple or list")
            payload = tuple(payload)
            if len(payload) != len(FIELD_WIDTHS):
                raise ValueError(f"lane {lane} requires exactly ten payload fields")
            for (field, width), value in zip(FIELD_WIDTHS, payload, strict=True):
                if type(value) is not int or not 0 <= value < 1 << width:
                    raise ValueError(f"lane {lane} {field} must be a {width}-bit unsigned integer")
            payloads.append(payload)
        object.__setattr__(self, "lane_payloads", tuple(payloads))


UID = int | str


@dataclass(frozen=True, slots=True)
class Transfer:
    """Leaf handoff, with identity attributed by the producer history."""

    lane: int
    uid: UID
    payload: Payload
