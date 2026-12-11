"""Leaf-local transactions admitted by the facility contract."""

from dataclasses import dataclass
from enum import IntEnum


class Slot(IntEnum):
    CAUSE = 0x00
    VALUE = 0x08
    ENABLE = 0x10
    GLOBAL_MASK = 0x18
    ACCRUED = 0x20
    LOCAL_MASK = 0x28


SOURCES = ("icache", "dcache", "uncache", "l2")


def uint(name, value, width):
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(f"{name} must be an unsigned {width}-bit integer")


@dataclass(frozen=True, slots=True)
class Request:
    """Aligned named-slot Get, model-only write, or explicitly masked source-backed Put."""

    slot: Slot
    source: int = 0
    write_data: int | None = None
    put_mask: int | None = None

    def __post_init__(self):
        if not isinstance(self.slot, Slot):
            raise ValueError("request requires a named local slot")
        uint("source", self.source, 5)
        if self.write_data is not None:
            uint("write_data", self.write_data, 64)
        if self.put_mask is not None:
            uint("put_mask", self.put_mask, 8)
            if self.write_data is None:
                raise ValueError("put_mask requires write_data")
            width = {Slot.CAUSE: 2, Slot.VALUE: 48}.get(self.slot, 4)
            uint("source-backed write_data", self.write_data, width)
            if self.put_mask != 0xFF and not (
                (self.slot is Slot.CAUSE and self.put_mask in (0x01, 0x02))
                or (self.slot is Slot.VALUE and 0 < self.put_mask <= 0x3F)
            ):
                raise ValueError("put_mask outside the reviewed slot/byte domain")

    @property
    def source_put(self):
        return self.put_mask is not None

    @property
    def payload(self):
        # The named byte offset is the leaf-local image of system base + offset.
        # No arbitrary address/opcode/size is exposed by this constructor.
        mask = self.put_mask if self.source_put else 0xFF
        opcode = 4 if self.write_data is None else int(mask != 0xFF)
        return opcode, 3, self.source, int(self.slot), mask, self.write_data or 0


@dataclass(frozen=True, slots=True)
class Event:
    """One physical source's entire valid report for one sampled edge."""

    source: str
    bits: int

    def __post_init__(self):
        if type(self.source) is not str or self.source not in SOURCES:
            raise ValueError("unknown report source")
        uint("report bits", self.bits, 48)


@dataclass(frozen=True, slots=True)
class Frame:
    """Intent for one edge; no request/event means intentionally inactive valid."""

    request: Request | None = None
    ready: bool = False
    event: Event | None = None
    reset: bool = False
    select: Slot = Slot.CAUSE

    def __post_init__(self):
        if self.request is not None and type(self.request) is not Request:
            raise TypeError("request must be a Request")
        if self.event is not None and type(self.event) is not Event:
            raise TypeError("event must be an Event")
        if not isinstance(self.select, Slot) or any(type(x) is not bool for x in (self.ready, self.reset)):
            raise ValueError("invalid selection or control level")
        if self.reset and (self.request is not None or self.ready or self.event is not None):
            raise ValueError("reset window permits only inactive bus and reports")
        if self.event is not None and self.request is not None and self.request.write_data is not None:
            raise ValueError("simultaneous write and report requires admission evidence")

    @property
    def payload(self):
        return self.request.payload if self.request is not None else Request(self.select).payload

    @property
    def slot(self):
        return self.request.slot if self.request is not None else self.select

    @property
    def reports(self):
        return tuple((1, self.event.bits) if self.event is not None and self.event.source == s else (0, 0)
                     for s in SOURCES)


@dataclass(frozen=True, slots=True)
class InactiveA:
    """One ordinary payload variation; this type cannot represent an A offer."""

    frame: Frame
    field: str
    value: int

    def __post_init__(self):
        widths = {"opcode": 4, "size": 2, "source": 5, "mask": 8, "data": 64}
        if (type(self.frame) is not Frame or self.frame.request is not None
                or self.frame.reset or self.frame.event is not None or self.field not in widths):
            raise ValueError("inactive payload probe requires a quiet unissued A")
        uint(self.field, self.value, widths[self.field])
        if self.field == "opcode" and self.value not in (0, 1, 4):
            raise ValueError("inactive payload probe uses ordinary opcode only")

    @property
    def payload(self):
        result = list(self.frame.payload)
        fields = ("opcode", "size", "source", "address", "mask", "data")
        result[fields.index(self.field)] = self.value
        return tuple(result)

    request = None
    reset = False

    @property
    def ready(self):
        return self.frame.ready

    @property
    def reports(self):
        return self.frame.reports


DeliveryID = tuple[int, int, int]  # epoch, measured rising edge, request sequence


@dataclass(frozen=True, slots=True)
class Offer:
    """Registered drive intent, not evidence of acceptance or consumption."""

    epoch: int
    request: int
    payload: tuple[int, int, int, int, int, int]


@dataclass(frozen=True, slots=True)
class Progress:
    """Read-only projection of the current clock position and existing link ledger."""

    epoch: int
    edge: int
    half_tick: int
    finished: bool
    offered: tuple[Offer, ...]
    accepted: tuple[DeliveryID, ...]
    consumed: tuple[DeliveryID, ...]
    outstanding: tuple[int, ...]  # request sequences without paired physical delivery


# Exact fixed-manager admission; broader software and system policy stays OPEN.
REGISTER_BASE = 0x38010000
REGISTER_FULL = (1 << 64) - 1
REGISTER_VALUE_BITS = 48
REGISTER_UPPER_TEST_BITS = sum(1 << bit for bit in (48, 49, 50, 51, 55, 60, 61, 63))
REGISTER_EMPTY_OFFSETS = (0x30, 0x38)
REGISTER_NAMED_AND_EMPTY = (*Slot, *REGISTER_EMPTY_OFFSETS)
REGISTER_SLOT_OFFSETS = tuple(int(slot) for slot in Slot)


REPORT_VALUE_MASKS = {"full": 0x3f, **{f"lane{i}": 1 << i for i in range(6)}, "partial": 0x12}


@dataclass(frozen=True, slots=True)
class DPublication:
    """Bounded upstream assumptions at the D-cache publication boundary."""

    bits: int
    pipe_valid: bool
    cache_error_enable: bool
    report_to_beu: bool

    def __post_init__(self):
        uint("qualified D-cache payload", self.bits, 48)
        if not all(v is True for v in (self.pipe_valid, self.cache_error_enable, self.report_to_beu)):
            raise ValueError("D-cache publication requires every producer prerequisite")



@dataclass(frozen=True, slots=True)
class RegisterAccess:
    """Absolute addresses in the reviewed fixed-manager test families."""

    opcode: int
    size: int
    source: int
    address: int
    mask: int
    data: int = 0
    empty_scope: bool = False
    boundary_scope: bool = False
    report_scope: bool = False

    def __post_init__(self):
        for name, width in zip(("opcode", "size", "source", "address", "mask", "data"),
                               (4, 2, 5, 30, 8, 64), strict=True):
            uint(name, getattr(self, name), width)
        offset = self.address - REGISTER_BASE
        length = 1 << self.size
        lane = self.address % 8
        lanes = ((1 << length) - 1) << lane
        mask_ok = self.mask == lanes
        if (self.boundary_scope or self.report_scope) and self.opcode == 1:
            mask_ok = self.mask != 0 and self.mask & ~lanes == 0
        if not (0 <= offset <= 4096 - length and not self.address % length
                and lane + length <= 8 and mask_ok):
            raise ValueError("invalid manager range, alignment or lane mask")
        if self.report_scope:
            masks = {Slot.CAUSE: (1, 2), Slot.VALUE: (*REPORT_VALUE_MASKS.values(), 0x80),
                     Slot.ENABLE: (1,), Slot.ACCRUED: (1, 2)}
            if (not (self.boundary_scope or self.empty_scope) and self.size == 3 and
                    self.opcode == 1 and self.mask in masks.get(offset, ())):
                return
            raise ValueError("outside pinned report register scope")
        if self.boundary_scope:
            if not self.empty_scope and self.size == 3:
                if offset == 0x40 and (self.opcode == 0 or self.opcode == 4 and self.data == 0):
                    return
                if offset in REGISTER_SLOT_OFFSETS:
                    if self.opcode == 4 and self.data == 0 or self.opcode == 0:
                        return
                    if self.opcode == 1 and (self.mask in (1, 0x80) or
                                            self.mask == 2 and offset != Slot.VALUE):
                        return
            if (not self.empty_scope and offset == Slot.VALUE and self.opcode == 1
                    and self.size == 0 and self.mask == 1):
                return
            raise ValueError("outside pinned boundary target/setup scope")
        if self.empty_scope:
            if (self.size == 3 and self.mask == 0xff and
                    (self.opcode == 4 and self.data == 0 and offset in REGISTER_NAMED_AND_EMPTY
                     or self.opcode == 0 and offset in REGISTER_EMPTY_OFFSETS
                     or self.opcode == 0 and offset == Slot.LOCAL_MASK and 0 <= self.data <= 15)):
                return
            raise ValueError("outside pinned empty-word target/setup scope")
        if self.opcode == 4 and self.data == 0:
            if self.size == 3 and offset in (Slot.CAUSE, Slot.VALUE, Slot.ENABLE, 0x40):
                return
            if self.size == 0 and offset in (Slot.VALUE, Slot.VALUE + 1):
                return
        if (self.opcode == 0 and self.size == 3 and offset == Slot.VALUE
                and self.data & ~(REGISTER_UPPER_TEST_BITS | ((1 << REGISTER_VALUE_BITS) - 1)) == 0):
            return
        raise ValueError("outside the Stage 35 register-path sample domain")

    @property
    def payload(self):
        return self.opcode, self.size, self.source, self.address, self.mask, self.data


@dataclass(frozen=True, slots=True)
class ImmediateFrame:
    """Driver input for the admitted pinned register-path windows."""

    request: RegisterAccess
    ready: bool = True
    publication: DPublication | None = None
    reset = False

    def __post_init__(self):
        if type(self.request) is not RegisterAccess:
            raise TypeError("an admitted RegisterAccess is required")
        if type(self.ready) is not bool:
            raise ValueError("ready must be a boolean")
        if self.publication is not None and not (type(self.publication) is DPublication and
                                                self.request.report_scope and self.request.opcode == 1):
            raise ValueError("D-cache overlap requires a pinned named PutPartial")

    @property
    def reports(self):
        return tuple((1, self.publication.bits) if self.publication and src == "dcache" else (0, 0)
                     for src in SOURCES)

    @property
    def payload(self):
        return self.request.payload



@dataclass(frozen=True, slots=True)
class MatrixFrame:
    """Reset-low conditional leaf publication with the reviewed producer assumptions."""

    request: RegisterAccess | None
    events: tuple[tuple[int, int], ...]
    select: Slot = Slot.VALUE
    reset = False

    def __post_init__(self):
        indices = tuple(source for source, _ in self.events)
        if indices != tuple(sorted(set(indices))) or any(i not in range(4) for i in indices):
            raise ValueError('expected distinct physical report sources in pin order')
        for source, bits in self.events:
            uint('matrix payload', bits, 46 if source == 3 else 48)
            if source == 2 and bits & 0x3f:
                raise ValueError('Uncache store error must be block aligned')
        if self.request is not None and type(self.request) is not RegisterAccess:
            raise TypeError('expected an admitted absolute register access')
        if self.events and self.request is not None:
            access = self.request
            offset = access.address - REGISTER_BASE
            clear = access.report_scope and access.mask == 1 and access.data == 0
            read = access.boundary_scope and access.opcode == 4 and access.mask == 255
            if indices != (1,) or offset not in (Slot.CAUSE, Slot.VALUE, Slot.ACCRUED) or not (
                    clear and offset in (Slot.CAUSE, Slot.ACCRUED) or read and offset in (Slot.VALUE, Slot.ACCRUED)):
                raise ValueError('co-edge matrix access requires the adjacent D-cache clear/read scope')

    @property
    def ready(self):
        return self.request is not None

    @property
    def payload(self):
        return self.request.payload if self.request is not None else Frame(select=self.select).payload

    @property
    def reports(self):
        active = dict(self.events)
        return tuple((1, active[i]) if i in active else (0, 0) for i in range(4))
