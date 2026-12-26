"""Transaction types, legal-input checks and lifecycle phases for AgeDetector_36.

A beat is a single held input level sampled on the rising clock edge.  There is
no ready/valid handshake: the upstream producer roles drive io_enq_0/1/2,
io_deq and io_ready after the falling edge and hold them stable until the
rising edge.  Tests describe beats through `BeatRequest`; they never drive or
poll physical pins directly.

Every `BeatRequest` field is required.  Missing or unknown fields are rejected
at construction time instead of being silently filled with zero.
`BeatTransaction` records the four distinct lifecycle points of one beat:
request launch (inputs driven and held), acceptance (held levels sampled at the
rising edge; the DUT exports no upstream accept signal), response/observation
(pre-edge and post-edge io_out snapshots compared with the independent model),
and completion (compared obligations settled and outstanding cleared).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional, Tuple

from coverage import ALL_SLOTS_MASK, NUM_ENQ, NUM_ENTRIES, onehot_index


class IllegalStimulusError(ValueError):
    """Raised when a beat violates the documented legal input domain."""


class FacilityError(RuntimeError):
    """Raised when the verification facility disagrees with its own drive."""


BEAT_FIELDS: Tuple[str, ...] = ("enq_ports", "deq", "ready", "reset")
REQUIRED_FIELDS: Tuple[str, ...] = BEAT_FIELDS


def _as_int(name: str, value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise IllegalStimulusError(f"{name} must be an integer, got {value!r}")
    return value


def onehot(uid: int) -> int:
    """Return the 12-bit one-hot mask for an entry ID."""
    if not isinstance(uid, int) or isinstance(uid, bool) or not 0 <= uid < NUM_ENTRIES:
        raise IllegalStimulusError(
            f"entry ID must be an integer in 0..{NUM_ENTRIES - 1}, got {uid!r}"
        )
    return 1 << uid


def bitmask(*uids: int) -> int:
    """Return the bitmap with every supplied entry ID set."""
    mask = 0
    for uid in uids:
        mask |= onehot(uid)
    return mask


@dataclass(frozen=True, init=False)
class BeatRequest:
    """One cycle of legal held input levels for the DUT.

    All four fields are mandatory.  Unknown keys and missing fields raise
    `IllegalStimulusError`; nothing is defaulted to zero.  `reset_beat()` and
    `idle()` are explicit complete-beat factories, and `from_mapping()` builds
    a beat from a field mapping with the same exact-key contract.
    """

    enq_ports: Tuple[int, int, int]
    deq: int
    ready: int
    reset: int

    def __init__(self, **fields: Any) -> None:
        unknown = sorted(set(fields) - set(BEAT_FIELDS))
        if unknown:
            raise IllegalStimulusError(
                f"unknown BeatRequest field(s): {unknown}; "
                f"legal fields are {list(BEAT_FIELDS)}"
            )
        missing = [name for name in BEAT_FIELDS if name not in fields]
        if missing:
            raise IllegalStimulusError(
                f"missing BeatRequest field(s): {missing}; every beat must state "
                f"all of {list(BEAT_FIELDS)} explicitly"
            )
        raw_ports = fields["enq_ports"]
        if isinstance(raw_ports, (str, bytes)) or not isinstance(raw_ports, Iterable):
            raise IllegalStimulusError(
                f"enq_ports must be an iterable of {NUM_ENQ} masks, got {raw_ports!r}"
            )
        ports = tuple(raw_ports)
        if len(ports) != NUM_ENQ:
            raise IllegalStimulusError(
                f"enq_ports must contain exactly {NUM_ENQ} masks, got {len(ports)}"
            )
        normalized_ports = tuple(
            _as_int(f"enq_ports[{index}]", value) for index, value in enumerate(ports)
        )
        deq = _as_int("deq", fields["deq"])
        ready = _as_int("ready", fields["ready"])
        reset = _as_int("reset", fields["reset"])
        object.__setattr__(self, "enq_ports", normalized_ports)
        object.__setattr__(self, "deq", deq)
        object.__setattr__(self, "ready", ready)
        object.__setattr__(self, "reset", reset)
        self.validate_static()

    @property
    def enq_0(self) -> int:
        return self.enq_ports[0]

    @property
    def enq_1(self) -> int:
        return self.enq_ports[1]

    @property
    def enq_2(self) -> int:
        return self.enq_ports[2]

    def enq_ids(self) -> Tuple[int, ...]:
        ids = []
        for mask in self.enq_ports:
            idx = onehot_index(mask)
            if idx >= 0:
                ids.append(idx)
        return tuple(ids)

    def validate_static(self) -> None:
        """Check per-beat encoding and reset-input constraints."""
        if self.reset not in (0, 1):
            raise IllegalStimulusError(f"reset must be 0 or 1, got {self.reset}")
        for index, mask in enumerate(self.enq_ports):
            if not 0 <= mask <= ALL_SLOTS_MASK:
                raise IllegalStimulusError(
                    f"io_enq_{index} out of 12-bit range: {mask:#x}"
                )
            if mask != 0 and onehot_index(mask) < 0:
                raise IllegalStimulusError(
                    f"io_enq_{index} must be 0 or one-hot, got {mask:#x}"
                )
        for name, value in (("io_deq", self.deq), ("io_ready", self.ready)):
            if not 0 <= value <= ALL_SLOTS_MASK:
                raise IllegalStimulusError(f"{name} out of 12-bit range: {value:#x}")
        ids = self.enq_ids()
        if len(set(ids)) != len(ids):
            raise IllegalStimulusError(
                f"non-empty enq ports must have distinct IDs, got {ids}"
            )
        if self.reset and (any(self.enq_ports) or self.deq != 0 or self.ready != 0):
            raise IllegalStimulusError(
                "reset=1 requires io_enq_0/1/2=0, io_deq=0 and io_ready=0"
            )

    def as_drive_values(self) -> Dict[str, int]:
        """Map the request to the exact public driver fields (clock excluded)."""
        return {
            "reset": self.reset,
            "io_enq_0": self.enq_0,
            "io_enq_1": self.enq_1,
            "io_enq_2": self.enq_2,
            "io_deq": self.deq,
            "io_ready": self.ready,
        }

    def as_fields(self) -> Dict[str, Any]:
        """Return the explicit transaction fields (all mandatory)."""
        return {
            "enq_ports": self.enq_ports,
            "deq": self.deq,
            "ready": self.ready,
            "reset": self.reset,
        }

    @classmethod
    def from_mapping(cls, fields: Mapping[str, Any]) -> "BeatRequest":
        """Build a complete beat from a mapping, rejecting missing/unknown keys."""
        if not isinstance(fields, Mapping):
            raise IllegalStimulusError(
                f"BeatRequest.from_mapping requires a mapping, got {type(fields)!r}"
            )
        if any(not isinstance(key, str) for key in fields):
            raise IllegalStimulusError("BeatRequest field names must be strings")
        return cls(**dict(fields))

    @classmethod
    def reset_beat(cls) -> "BeatRequest":
        return cls(enq_ports=(0, 0, 0), deq=0, ready=0, reset=1)

    @classmethod
    def idle(cls, ready: int = 0) -> "BeatRequest":
        return cls(enq_ports=(0, 0, 0), deq=0, ready=ready, reset=0)

    @classmethod
    def enqueue(
        cls,
        uids: Iterable[int],
        *,
        ready: int = 0,
        deq: int = 0,
        reset: int = 0,
    ) -> "BeatRequest":
        """Build a beat that enqueues up to three IDs on ports 0 -> 1 -> 2."""
        ids = list(uids)
        if len(ids) > NUM_ENQ:
            raise IllegalStimulusError(
                f"at most {NUM_ENQ} enq IDs can be supplied, got {len(ids)}"
            )
        ports = tuple(onehot(uid) for uid in ids) + (0,) * (NUM_ENQ - len(ids))
        return cls(enq_ports=ports, deq=deq, ready=ready, reset=reset)


class TransactionPhase(str, Enum):
    """Distinct lifecycle points of one hardware beat."""

    OFFERED = "offered"
    LAUNCHED = "launched"
    ACCEPTED = "accepted"
    OBSERVED = "observed"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class BeatTransaction:
    """Lifecycle record for one beat, separate from raw pin manipulation."""

    request: BeatRequest
    scenario: str = ""
    phase: TransactionPhase = TransactionPhase.OFFERED
    pre_snapshot: Any = None
    post_snapshot: Any = None
    observation: Any = None
    error: Optional[str] = None

    @property
    def launched(self) -> bool:
        return self.phase in {
            TransactionPhase.LAUNCHED,
            TransactionPhase.ACCEPTED,
            TransactionPhase.OBSERVED,
            TransactionPhase.COMPLETED,
        }

    @property
    def accepted(self) -> bool:
        return self.phase in {
            TransactionPhase.ACCEPTED,
            TransactionPhase.OBSERVED,
            TransactionPhase.COMPLETED,
        }

    @property
    def completed(self) -> bool:
        return self.phase is TransactionPhase.COMPLETED
