"""Transactions for the leaf TXREQ port domain and its local obligations."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Literal

from suites.cache.l2.testbenches.txreq.coverage import Observation, Slot, Source
from suites.cache.l2.testbenches.txreq.env.bundle import MSHR_FIELDS, OUT_FIELDS, PIPE_FIELDS


def checked_fields(
    values: Mapping[str, int], fields: Mapping[str, int]
) -> Mapping[str, int]:
    if not isinstance(values, Mapping):
        raise TypeError("TXREQ payload must be a field mapping")
    values = dict(values)
    missing = fields.keys() - values.keys()
    extra = values.keys() - fields.keys()
    if missing or extra:
        raise ValueError(
            f"TXREQ field mismatch: missing={sorted(missing)}, extra={sorted(extra, key=repr)}"
        )
    for name, width in fields.items():
        value = values[name]
        if type(value) is not int or not 0 <= value < 1 << width:
            raise ValueError(f"TXREQ field {name}={value!r} does not fit {width} bits")
    return MappingProxyType(values)


@dataclass(frozen=True)
class Uid:
    """A test-side identity, independent of the 12-bit on-wire txnID."""

    generation: int
    source: Source
    sequence: int

    def __post_init__(self):
        if not isinstance(self.source, Source):
            raise ValueError("TXREQ UID requires a pipe or MSHR source")
        if type(self.generation) is not int or type(self.sequence) is not int:
            raise ValueError("TXREQ UID generation and sequence must be integers")
        if min(self.generation, self.sequence) < 0:
            raise ValueError("TXREQ UID generation and sequence must be nonnegative")


@dataclass(frozen=True)
class Expected:
    """Caller-owned answer evaluated using the driven slice configuration."""

    basis: str
    payload: Callable[[int], Mapping[str, int]]

    def __post_init__(self):
        if not isinstance(self.basis, str) or not self.basis.strip() or not callable(self.payload):
            raise ValueError("TXREQ expected needs a basis and a payload function")

    def at_slice(self, slice_id: int) -> Mapping[str, int]:
        if type(slice_id) is not int or not 0 <= slice_id < 4:
            raise ValueError("TXREQ slice_id must fit two bits")
        return checked_fields(self.payload(slice_id), OUT_FIELDS)


@dataclass(frozen=True)
class Request:
    """All fields of the selected export. Protocol and producer permission are separate."""

    uid: Uid
    bits: Mapping[str, int]
    expected: Expected | None

    def __post_init__(self):
        if not isinstance(self.uid, Uid):
            raise TypeError("TXREQ request requires a Uid")
        widths = PIPE_FIELDS if self.uid.source is Source.PIPE else MSHR_FIELDS
        object.__setattr__(self, "bits", checked_fields(self.bits, widths))
        if self.expected is not None and not isinstance(self.expected, Expected):
            raise TypeError("TXREQ request expected must be an Expected")


def first_read_unique(bits: Mapping[str, int], *, expected: Expected) -> Request:
    """Build the fixed Slice 0, first-issue candidate for a fresh session.

    This narrow test profile checks consistency, not MSHR allocation or
    permission. Supply an independently reviewed 26-field answer. See
    TXREQ-S-RESET-CONVERGENCE for the required producer history.
    """
    raw = Request(Uid(0, Source.MSHR, 0), bits, expected)
    if expected is None:
        raise ValueError("TXREQ first issue requires an independent expected payload")
    profile = {
        "opcode": 0x07, "size": 6, "allowRetry": 1, "pCrdType": 0,
        "order": 0, "snpAttr": 1, "expCompAck": 1,
        "memAttr_cacheable": 1, "memAttr_device": 0,
    }
    for name, value in profile.items():
        if raw.bits[name] != value:
            raise ValueError(f"TXREQ first ReadUnique requires {name}={value}")
    if raw.bits["addr"] % 64:
        raise ValueError("TXREQ first ReadUnique requires a 64-byte aligned line")
    answer = expected.at_slice(0)
    for name in sorted((raw.bits.keys() & answer.keys()) - {"addr"}):
        if raw.bits[name] != answer[name]:
            raise ValueError(f"TXREQ first ReadUnique input/answer mismatch for {name}")

    def frozen(slice_id):
        if slice_id != 0:
            raise ValueError("TXREQ first ReadUnique requires fixed Slice 0")
        return answer

    return Request(raw.uid, raw.bits, Expected(expected.basis, frozen))


IDLE_SLOTS = (Slot(False, False, 0),) * 4


@dataclass(frozen=True)
class Cycle:
    """Persistent levels for one interval and the caller's predicted ingress events.

    A pipe offer is visible without a write acknowledgment. pipe_enqueue is
    caller-supplied candidate qualification from the known pre-state.
    """

    pipe: Request | None = None
    mshr: Request | None = None
    ready: bool = False
    slots: tuple[Slot, Slot, Slot, Slot] = IDLE_SLOTS
    slice_id: int = 0
    reset: bool = False
    pipe_enqueue: bool = False
    mshr_accept: bool = False
    expected_block: bool | None = None
    expected_mshr_ready: bool | None = None
    invalid_pipe_bits: Mapping[str, int] | None = None
    invalid_mshr_bits: Mapping[str, int] | None = None

    def __post_init__(self):
        for value in (self.ready, self.reset, self.pipe_enqueue, self.mshr_accept):
            if type(value) is not bool:
                raise ValueError("TXREQ cycle levels and event predictions must be Boolean")
        for value in (self.expected_block, self.expected_mshr_ready):
            if value is not None and type(value) is not bool:
                raise ValueError("TXREQ optional level expectations must be Boolean or None")
        if type(self.slice_id) is not int or not 0 <= self.slice_id < 4:
            raise ValueError("TXREQ slice_id must fit two bits")
        slots = tuple(self.slots)
        if len(slots) != 4 or any(
            not isinstance(slot, Slot) or type(slot.valid) is not bool
            or type(slot.mshr_task) is not bool or type(slot.channel) is not int
            or not 0 <= slot.channel < 8 for slot in slots
        ):
            raise ValueError("TXREQ requires four well-formed status slots")
        object.__setattr__(self, "slots", slots)

        for request, source in ((self.pipe, Source.PIPE), (self.mshr, Source.MSHR)):
            if request is not None:
                if not isinstance(request, Request):
                    raise TypeError(f"TXREQ {source.value} offer requires a Request")
                if request.uid.source is not source:
                    raise ValueError(f"TXREQ {source.value} request has wrong source")
                if request.expected is None:
                    raise ValueError("TXREQ offer requires an expected payload")
                # Includes waiting offers and settle-only windows before any drive.
                request.expected.at_slice(self.slice_id)
        if self.reset and (self.pipe or self.mshr or any(slot.valid for slot in slots)):
            raise ValueError("TXREQ reset frames require silent producers and slots")
        for name, request, widths in (
            ("invalid_pipe_bits", self.pipe, PIPE_FIELDS),
            ("invalid_mshr_bits", self.mshr, MSHR_FIELDS),
        ):
            bits = getattr(self, name)
            if bits is not None:
                if request is not None or self.reset:
                    raise ValueError(f"TXREQ {name} requires an invalid non-reset input")
                object.__setattr__(self, name, checked_fields(bits, widths))
        for event, request in ((self.pipe_enqueue, self.pipe), (self.mshr_accept, self.mshr)):
            if event and (request is None or request.expected is None or self.reset):
                raise ValueError("TXREQ enqueue expectation requires a non-reset offer and expected payload")
        if self.mshr_accept and (
            self.pipe is not None or self.expected_mshr_ready is False
            or self.expected_block is True
        ):
            raise ValueError("TXREQ MSHR acceptance conflicts with pipe priority or backpressure")
        if self.expected_mshr_ready and (self.pipe is not None or self.expected_block):
            raise ValueError("TXREQ MSHR ready conflicts with pipe priority or backpressure")
        if self.mshr and self.expected_mshr_ready and not self.mshr_accept:
            raise ValueError("TXREQ valid and predicted ready require MSHR acceptance")


@dataclass(frozen=True)
class Delivery:
    """One checked local output handshake with its input UID and actual payload."""

    uid: Uid
    edge: int
    payload: Mapping[str, int]


@dataclass(frozen=True)
class CycleResult:
    """Checked ingress and egress events at one rising edge.

    Only the before snapshot qualifies events on this edge. The after
    snapshot shows the next presentation, including its first valid payload.
    """

    before: Observation
    after: Observation
    pipe_emitted: Uid | None
    pipe_candidate: Uid | None
    mshr_offered: Uid | None
    mshr_accepted: Uid | None
    delivery: Delivery | None


@dataclass(frozen=True)
class Cancellation:
    """Local withdrawal in the reset window preceding the indicated edge."""

    kind: Literal["local", "unaccepted"]
    before_edge: int


@dataclass(frozen=True)
class RequestStatus:
    """Snapshot of the UID ledger. An unknown UID has no recorded events."""

    offered_edge: int | None
    pipe_candidate_edge: int | None
    accepted_edge: int | None
    delivered_edge: int | None
    cancellation: Cancellation | None
    unqualified_edge: int | None
