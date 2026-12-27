"""Typed transactions for the two-write, valid-only refill leaf.

The constructors validate port widths. Mapping factories additionally require the
complete schema so callers cannot silently omit fields or pass unknown names.
"""
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum

HALF_WIDTH = 256
HALF_MASK = (1 << HALF_WIDTH) - 1
LINE_MASK = (1 << (2 * HALF_WIDTH)) - 1
SLOT_COUNT = 16


def _unsigned(name: str, value: int, width: int) -> None:
    if type(value) is not int or not 0 <= value < 1 << width:
        raise ValueError(f"{name} must be an unsigned {width}-bit integer: {value!r}")


def _flag(name: str, value: bool) -> None:
    if type(value) is not bool:
        raise TypeError(f"{name} must be bool")


def _fields(name: str, value: Mapping, required: frozenset[str]) -> None:
    if not isinstance(value, Mapping):
        raise TypeError(f"{name} must be a mapping")
    missing = required - value.keys()
    unknown = value.keys() - required
    if missing or unknown:
        details = []
        if missing:
            details.append(f"missing {sorted(missing)!r}")
        if unknown:
            details.append(f"unknown {sorted(unknown)!r}")
        raise ValueError(f"{name} fields are invalid: {', '.join(details)}")


@dataclass(frozen=True)
class ReadRequest:
    valid: bool
    raw_id: int

    def __post_init__(self):
        _flag("read.valid", self.valid)
        _unsigned("read.raw_id", self.raw_id, 8)

    @classmethod
    def from_mapping(cls, value: Mapping) -> "ReadRequest":
        _fields("read", value, frozenset({"valid", "raw_id"}))
        return cls(valid=value["valid"], raw_id=value["raw_id"])


@dataclass(frozen=True)
class FullWrite:
    valid: bool
    raw_id: int
    data: int

    def __post_init__(self):
        _flag("write.valid", self.valid)
        _unsigned("write.raw_id", self.raw_id, 8)
        _unsigned("write.data", self.data, 512)

    @classmethod
    def from_mapping(cls, value: Mapping) -> "FullWrite":
        _fields("write", value, frozenset({"valid", "raw_id", "data"}))
        return cls(valid=value["valid"], raw_id=value["raw_id"], data=value["data"])


@dataclass(frozen=True)
class MaskedWrite(FullWrite):
    beat_mask: int

    def __post_init__(self):
        super().__post_init__()
        _unsigned("w0.beat_mask", self.beat_mask, 2)

    @classmethod
    def from_mapping(cls, value: Mapping) -> "MaskedWrite":
        _fields("w0", value, frozenset({"valid", "raw_id", "data", "beat_mask"}))
        return cls(
            valid=value["valid"],
            raw_id=value["raw_id"],
            data=value["data"],
            beat_mask=value["beat_mask"],
        )


@dataclass(frozen=True)
class CycleRequest:
    """One complete set of stable input levels for an edge or off-edge window.

    Full encodings are retained even while invalid. High IDs, conflicting writers,
    and requests during reset are raw leaf characterization inputs. Producer
    legality for those combinations remains covered by the OPEN contracts.
    """

    read: ReadRequest = ReadRequest(False, 0)
    w0: MaskedWrite = MaskedWrite(False, 0, 0, 0)
    w1: FullWrite = FullWrite(False, 0, 0)
    reset: bool = False

    def __post_init__(self):
        _flag("reset", self.reset)
        for field, kind in (("read", ReadRequest), ("w0", MaskedWrite), ("w1", FullWrite)):
            if type(getattr(self, field)) is not kind:
                raise TypeError(f"{field} must be {kind.__name__}")

    @classmethod
    def from_mapping(cls, value: Mapping) -> "CycleRequest":
        """Build a request from the exact four-field transaction schema."""
        required = frozenset({"read", "w0", "w1", "reset"})
        _fields("cycle", value, required)
        return cls(
            read=ReadRequest.from_mapping(value["read"]),
            w0=MaskedWrite.from_mapping(value["w0"]),
            w1=FullWrite.from_mapping(value["w1"]),
            reset=value["reset"],
        )

    @property
    def offered(self) -> bool:
        return self.read.valid or self.w0.valid or self.w1.valid


class Phase(Enum):
    EDGE_SETTLED = "edge_settled"
    BETWEEN_EDGES = "between_edges"


class ResponseBasis(Enum):
    PRE_EDGE_SLOT = "pre_edge_slot"
    HELD_RESPONSE = "held_response"
    RESET_ZERO = "reset_zero"


@dataclass(frozen=True)
class MonitorSnapshot:
    edge: int
    timestamp: int
    phase: Phase
    inputs: CycleRequest
    response: int


@dataclass(frozen=True)
class ResponseObservation:
    snapshot: MonitorSnapshot
    basis: ResponseBasis
    known_mask: int
    expected: int | None
    compared_bits: int
    comparison_passed: bool | None
    classification: str = "characterization"

    @property
    def request_offered(self) -> bool:
        """Whether any valid-only request was present in the captured window."""
        return self.snapshot.inputs.offered

    @property
    def accepted(self) -> bool | None:
        """Acceptance is unobservable because this DUT has no ready/ack port."""
        return None if self.request_offered else False

    @property
    def response_sampled(self) -> bool:
        """A response pin value was captured, regardless of its validity."""
        return True
