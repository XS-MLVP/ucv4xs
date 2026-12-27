"""Public transactions, observations and validation for CoupledL2."""

from collections.abc import Mapping
from dataclasses import dataclass


def _require_uint(name, value, width):
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(f"{name}: expected unsigned {width}-bit integer, got {value!r}")


def _require_exact_fields(kind, values, expected):
    if not isinstance(values, Mapping):
        raise TypeError(f"{kind}: fields must be a mapping")
    expected_keys = frozenset(expected)
    actual_keys = frozenset(values)
    missing = sorted(expected_keys - actual_keys)
    unknown = sorted(actual_keys - expected_keys)
    if missing or unknown:
        parts = []
        if missing:
            parts.append(f"missing={missing}")
        if unknown:
            parts.append(f"unknown={unknown}")
        raise ValueError(f"{kind}: " + ", ".join(parts))


def _validate_sampled_payload(kind, payload, widths, expected):
    for label, pairs in (("payload", payload), ("widths", widths)):
        names = [name for name, _ in pairs]
        if len(names) != len(set(names)):
            raise ValueError(f"{kind} {label}: duplicate field name")
    _require_exact_fields(f"{kind} payload", dict(payload), [name for name, _ in expected])
    _require_exact_fields(f"{kind} widths", dict(widths), [name for name, _ in expected])
    width_map = dict(widths)
    for name, width in widths:
        if type(width) is not int or width <= 0:
            raise ValueError(f"{kind} {name}: sampled width requires a positive integer")
    for name, value in payload:
        if value is None:
            continue
        _require_uint(f"{kind} {name}", value, width_map[name])



@dataclass(frozen=True)
class ReadyMarkers:
    """Two independent L1 consumer levels used by SC-SAMPLE-IDLE."""

    lane0_probe: int
    lane3_response: int

    def __post_init__(self):
        for level in (self.lane0_probe, self.lane3_response):
            if type(level) is not int or level not in (0, 1):
                raise ValueError("ready markers require unsigned binary levels")


@dataclass(frozen=True)
class IdleCycle:
    """Drive a quiescent functional cycle and optionally change ready after rise."""

    reset: int
    ready: ReadyMarkers
    after_rise: ReadyMarkers | None = None

    def __post_init__(self):
        if type(self.reset) is not int or self.reset not in (0, 1):
            raise ValueError("reset requires an unsigned binary level")
        if not isinstance(self.ready, ReadyMarkers):
            raise TypeError("ready requires ReadyMarkers")
        if self.after_rise is not None and not isinstance(self.after_rise, ReadyMarkers):
            raise TypeError("after_rise requires ReadyMarkers")


@dataclass(frozen=True)
class IdlePlan:
    """A finite sequence of local reset and consumer-ready controls."""

    cycles: tuple[IdleCycle, ...]

    def __post_init__(self):
        if not isinstance(self.cycles, tuple):
            raise TypeError("cycles requires a tuple of IdleCycle entries")
        if not self.cycles or any(not isinstance(cycle, IdleCycle) for cycle in self.cycles):
            raise ValueError("an idle schedule requires one or more IdleCycle entries")


@dataclass(frozen=True)
class ChannelSample:
    """A ready/valid transfer or a public valid-only event on one edge."""

    name: str
    valid: int
    ready: int | None
    payload: tuple[tuple[str, int | None], ...]
    payload_widths: tuple[tuple[str, int], ...] = ()

    @property
    def occurred(self):
        return self.valid == 1 and self.ready in (None, 1)

    @property
    def widths(self):
        return dict(self.payload_widths)


@dataclass(frozen=True)
class CreditSample:
    """Independent CHI flit, pending hint and link-credit lines."""

    name: str
    pending: int
    valid: int
    flit: int | None
    credit: int


@dataclass(frozen=True)
class EdgeSnapshot:
    cycle: int
    reset: int
    ready: ReadyMarkers
    tl: tuple[ChannelSample, ...]
    chi: tuple[CreditSample, ...]
    notices: tuple[ChannelSample, ...]
    levels: tuple[tuple[str, int | None], ...]

    @property
    def tl_input_offers(self):
        """Active L1/MMIO inputs, including stalled and valid-only channels."""
        return tuple(
            channel for channel in self.tl
            if channel.name.rsplit(".", 1)[1] in ("a", "c", "e") and channel.valid == 1
        )

    @property
    def tl_input_handshakes(self):
        """Accepted A/C beats. E has a public valid-only event."""
        return tuple(channel for channel in self.tl_input_offers if channel.ready == 1)

    @property
    def input_events(self):
        return tuple(channel.name for channel in self.tl_input_offers if channel.occurred)

    @property
    def tl_d_responses(self):
        """Observed D offers, including stalls. Each sample retains its ready and payload."""
        return tuple(
            channel for channel in self.tl
            if channel.name.endswith(".d") and channel.valid == 1
        )


@dataclass(frozen=True)
class IdleObservation:
    rise: EdgeSnapshot
    after_rise: ReadyMarkers | None
    rise_tick: int | None = None


@dataclass(frozen=True)
class IdleResult:
    """Checked observations through the final falling edge of an idle plan."""

    plan: IdlePlan
    observations: tuple[IdleObservation, ...]
    finish_tick: int


@dataclass(frozen=True)
class MshrCapacitySample:
    """Slice-0 admission observations from one pre-rise snapshot."""

    edge: int
    pipeline: tuple[int, int]
    blocked: tuple[int, int]
    slots: tuple[tuple[int, ...], ...]
    allocation: tuple[int, ...] | None
    accepted_a: tuple[int, ...] | None
    accepted_b: tuple[int, ...] | None


# Public request/response schema. Widths come from the staged RTL and the
# accepted native bundle; protocol-level opcode meanings remain inferred.
L1_REQUEST_FIELDS = (
    ("opcode", 4),
    ("param", 3),
    ("size", 3),
    ("source", 8),
    ("address", 48),
    ("user_reqSource", 5),
    ("user_alias", 2),
    ("user_vaddr", 44),
    ("user_needHint", 1),
    ("echo_isKeyword", 1),
    ("corrupt", 1),
)

MMIO_REQUEST_FIELDS = (
    ("opcode", 4),
    ("param", 3),
    ("size", 2),
    ("source", 5),
    ("address", 48),
    ("user_memBackType_MM", 1),
    ("user_memPageType_NC", 1),
    ("mask", 8),
    ("data", 64),
    ("corrupt", 1),
)

L1_RESPONSE_FIELDS = (
    ("opcode", 4),
    ("param", 2),
    ("source", 8),
    ("sink", 8),
    ("denied", 1),
    ("data", 256),
    ("echo_isKeyword", 1),
    ("corrupt", 1),
)

MMIO_RESPONSE_FIELDS = (
    ("opcode", 4),
    ("param", 2),
    ("size", 2),
    ("source", 5),
    ("sink", 1),
    ("denied", 1),
    ("data", 64),
    ("corrupt", 1),
)


def _validate_request_fields(kind, values, fields):
    for name, width in fields:
        _require_uint(f"{kind}.{name}", getattr(values, name), width)


@dataclass(frozen=True)
class L1Request:
    """One complete L1 A-channel request with no implicit zero defaults."""

    lane: int
    opcode: int
    param: int
    size: int
    source: int
    address: int
    user_reqSource: int
    user_alias: int
    user_vaddr: int
    user_needHint: int
    corrupt: int
    echo_isKeyword: int = 0

    def __post_init__(self):
        _require_uint("L1Request.lane", self.lane, 2)
        _validate_request_fields("L1Request", self, L1_REQUEST_FIELDS)
        if self.size > 6:
            raise ValueError("L1Request.size must fit the 64-byte cache line")
        alignment = 1 << self.size
        if self.address & (alignment - 1):
            raise ValueError(
                f"L1Request.address must be {alignment}-byte aligned for size {self.size}"
            )

    @classmethod
    def from_mapping(cls, values):
        values = {"echo_isKeyword": 0, **values}
        expected = ["lane", *(name for name, _ in L1_REQUEST_FIELDS)]
        _require_exact_fields(cls.__name__, values, expected)
        return cls(**dict(values))

    @classmethod
    def get(cls, *, lane, source, address, user_reqSource, user_alias, user_vaddr,
            user_needHint=0, echo_isKeyword=0):
        """Build the minimal clean 64-byte Get used by S-L1A-SINGLE."""
        return cls(
            lane=lane, opcode=4, param=0, size=6, source=source, address=address,
            user_reqSource=user_reqSource, user_alias=user_alias,
            user_vaddr=user_vaddr, user_needHint=user_needHint, echo_isKeyword=echo_isKeyword, corrupt=0,
        )

    @property
    def response_beats(self):
        """Inferred D beat count from the 32-byte public response width."""
        return max(1, ((1 << self.size) + 31) // 32)


@dataclass(frozen=True)
class MMIORequest:
    """One complete dedicated MMIO A-channel request."""

    opcode: int
    param: int
    size: int
    source: int
    address: int
    user_memBackType_MM: int
    user_memPageType_NC: int
    mask: int
    data: int
    corrupt: int

    def __post_init__(self):
        _validate_request_fields("MMIORequest", self, MMIO_REQUEST_FIELDS)
        alignment = 1 << self.size
        if self.address & (alignment - 1):
            raise ValueError(
                f"MMIORequest.address must be {alignment}-byte aligned for size {self.size}"
            )
        if self.mask >= 1 << (1 << self.size):
            raise ValueError(
                f"MMIORequest.mask does not fit size {self.size} byte enables"
            )

    @classmethod
    def from_mapping(cls, values):
        _require_exact_fields(cls.__name__, values, [name for name, _ in MMIO_REQUEST_FIELDS])
        return cls(**dict(values))

    @classmethod
    def read(cls, *, source, address, size, user_memBackType_MM=0,
             user_memPageType_NC=1):
        """Build the minimal clean MMIO read shape without assigning protocol meaning."""
        return cls(
            opcode=4, param=0, size=size, source=source, address=address,
            user_memBackType_MM=user_memBackType_MM,
            user_memPageType_NC=user_memPageType_NC,
            mask=0, data=0, corrupt=0,
        )


class _SampledResponse:
    def value(self, name):
        return dict(self.payload)[name]

    def width(self, name):
        return dict(self.sampled_widths)[name]

    @property
    def values(self):
        return dict(self.payload)

    @property
    def widths(self):
        return dict(self.sampled_widths)

    @property
    def all_known(self):
        return all(value is not None for _, value in self.payload)


@dataclass(frozen=True)
class L1Response(_SampledResponse):
    """A sampled L1 D handshake retaining the width observed this run."""

    uid: int
    lane: int
    cycle: int
    rise_tick: int
    payload: tuple[tuple[str, int | None], ...]
    sampled_widths: tuple[tuple[str, int], ...]
    beat_index: int = 0

    def __post_init__(self):
        _require_uint("L1Response.uid", self.uid, 32)
        _require_uint("L1Response.lane", self.lane, 2)
        _require_uint("L1Response.cycle", self.cycle, 32)
        _require_uint("L1Response.rise_tick", self.rise_tick, 64)
        _require_uint("L1Response.beat_index", self.beat_index, 16)
        _validate_sampled_payload("L1Response", self.payload, self.sampled_widths,
                                  L1_RESPONSE_FIELDS)

    @property
    def opcode(self):
        return self.value("opcode")

    @property
    def param(self):
        return self.value("param")

    @property
    def source(self):
        return self.value("source")

    @property
    def sink(self):
        return self.value("sink")

    @property
    def denied(self):
        return self.value("denied")

    @property
    def data(self):
        return self.value("data")

    @property
    def echo_isKeyword(self):
        return self.value("echo_isKeyword")

    @property
    def corrupt(self):
        return self.value("corrupt")


@dataclass(frozen=True)
class MMIOResponse(_SampledResponse):
    """A sampled MMIO D handshake retaining the width observed this run."""

    uid: int
    cycle: int
    rise_tick: int
    payload: tuple[tuple[str, int | None], ...]
    sampled_widths: tuple[tuple[str, int], ...]
    beat_index: int = 0

    def __post_init__(self):
        _require_uint("MMIOResponse.uid", self.uid, 32)
        _require_uint("MMIOResponse.cycle", self.cycle, 32)
        _require_uint("MMIOResponse.rise_tick", self.rise_tick, 64)
        _require_uint("MMIOResponse.beat_index", self.beat_index, 16)
        _validate_sampled_payload("MMIOResponse", self.payload, self.sampled_widths,
                                  MMIO_RESPONSE_FIELDS)

    @property
    def opcode(self):
        return self.value("opcode")

    @property
    def param(self):
        return self.value("param")

    @property
    def size(self):
        return self.value("size")

    @property
    def source(self):
        return self.value("source")

    @property
    def sink(self):
        return self.value("sink")

    @property
    def denied(self):
        return self.value("denied")

    @property
    def data(self):
        return self.value("data")

    @property
    def corrupt(self):
        return self.value("corrupt")


@dataclass(frozen=True)
class RequestOffer:
    """A request driven and sampled before its first candidate rising edge."""

    uid: int
    request: L1Request | MMIORequest
    cycle: int
    low_tick: int
    ready: int
    pre_edge: EdgeSnapshot


@dataclass(frozen=True)
class RequestAcceptance:
    """A request accepted on the recorded rising edge, not yet completed."""

    uid: int
    request: L1Request | MMIORequest
    offered_cycle: int
    accepted_cycle: int
    rise_tick: int


@dataclass(frozen=True)
class FinishResult:
    """Conservation result after all responses and quiet observations finish."""

    offered: int
    accepted: int
    responded: int
    response_beats: int
    observe_cycles: int
    finish_tick: int


@dataclass(frozen=True)
class L1ResponseExpectation:
    """Independent S-L1A-SINGLE identity, clean-state and width predicate."""

    uid: int
    lane: int
    source: int
    clean: bool = True
    required_widths: tuple[tuple[str, int], ...] = L1_RESPONSE_FIELDS

    @classmethod
    def from_offer(cls, offer, *, clean=True):
        if not isinstance(offer, RequestOffer) or not isinstance(offer.request, L1Request):
            raise TypeError("L1ResponseExpectation.from_offer requires an L1 RequestOffer")
        return cls(offer.uid, offer.request.lane, offer.request.source, clean=clean)

    def check(self, actual):
        if not isinstance(actual, L1Response):
            raise TypeError("L1ResponseExpectation requires an L1Response")
        errors = []
        if actual.uid != self.uid:
            errors.append(f"uid observed={actual.uid}, expected={self.uid}")
        if actual.lane != self.lane:
            errors.append(f"lane observed={actual.lane}, expected={self.lane}")
        if actual.source != self.source:
            errors.append(f"source observed={actual.source}, expected={self.source}")
        for name, required in self.required_widths:
            observed = actual.width(name)
            if observed < required:
                errors.append(
                    f"width[{name}] observed={observed}, spec_required={required}"
                )
        if not actual.all_known:
            unknown = tuple(name for name, value in actual.payload if value is None)
            errors.append(f"unknown sampled fields={unknown}")
        if self.clean:
            if actual.denied != 0:
                errors.append(f"denied observed={actual.denied}, expected=0")
            if actual.corrupt != 0:
                errors.append(f"corrupt observed={actual.corrupt}, expected=0")
        if errors:
            raise AssertionError("L1 response expectation failed: " + "; ".join(errors))


@dataclass(frozen=True)
class MMIOResponseExpectation:
    """Independent clean MMIO source, clean-state and width predicate."""

    uid: int
    source: int
    clean: bool = True
    required_widths: tuple[tuple[str, int], ...] = MMIO_RESPONSE_FIELDS

    @classmethod
    def from_offer(cls, offer, *, clean=True):
        if not isinstance(offer, RequestOffer) or not isinstance(offer.request, MMIORequest):
            raise TypeError("MMIOResponseExpectation.from_offer requires an MMIO RequestOffer")
        return cls(offer.uid, offer.request.source, clean=clean)

    def check(self, actual):
        if not isinstance(actual, MMIOResponse):
            raise TypeError("MMIOResponseExpectation requires an MMIOResponse")
        errors = []
        if actual.uid != self.uid:
            errors.append(f"uid observed={actual.uid}, expected={self.uid}")
        if actual.source != self.source:
            errors.append(f"source observed={actual.source}, expected={self.source}")
        for name, required in self.required_widths:
            observed = actual.width(name)
            if observed < required:
                errors.append(
                    f"width[{name}] observed={observed}, spec_required={required}"
                )
        if not actual.all_known:
            unknown = tuple(name for name, value in actual.payload if value is None)
            errors.append(f"unknown sampled fields={unknown}")
        if self.clean:
            if actual.denied != 0:
                errors.append(f"denied observed={actual.denied}, expected=0")
            if actual.corrupt != 0:
                errors.append(f"corrupt observed={actual.corrupt}, expected=0")
        if errors:
            raise AssertionError("MMIO response expectation failed: " + "; ".join(errors))
