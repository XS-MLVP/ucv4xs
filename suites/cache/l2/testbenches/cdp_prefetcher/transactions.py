"""CDP peer transactions, addresses in bytes unless the field says otherwise."""

from collections.abc import Mapping
from dataclasses import dataclass, fields, replace

LINE_BYTES = 64
PAGE_BYTES = 4096
BANK_WIDTHS = (100, 256, 256)


def uint(value, width, field):
    if (not isinstance(value, int) or (width != 1 and isinstance(value, bool))
            or not 0 <= value < 1 << width):
        raise ValueError(f"{field}: expected an unsigned {width}-bit value")
    return value


def peer_uid(value, channel):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{channel} requires a nonempty peer UID")
    return value


@dataclass(frozen=True, slots=True)
class Detection:
    uid: str
    lane: int
    line: bytes
    depth: int
    pf_source: int
    hit: bool

    def __post_init__(self):
        peer_uid(self.uid, "detection")
        uint(self.lane, 2, "detection lane")
        uint(self.depth, 2, "detection depth")
        uint(self.pf_source, 4, "detection pf_source")
        uint(self.hit, 1, "detection hit")
        if type(self.line) is not bytes or len(self.line) != LINE_BYTES:
            raise ValueError("detection requires exactly 64 immutable bytes")


@dataclass(frozen=True, slots=True)
class Training:
    """The exported training vaddr is a 44-bit virtual line index."""

    uid: str
    tag: int
    set: int
    vaddr: int
    need_t: bool
    source: int
    hit: bool
    prefetched: bool
    pf_source: int
    req_source: int
    evict_tag: int
    evict_set: int
    vpn_valid: bool
    filter_hit: bool
    filter_evict: bool
    is_cdp: bool
    is_other: bool

    def __post_init__(self):
        peer_uid(self.uid, "training")
        widths = (32, 10, 44, 1, 8, 1, 1, 4, 5, 32, 10, 1, 1, 1, 1, 1)
        for field, width in zip(fields(self)[1:], widths, strict=True):
            uint(getattr(self, field.name), width, field.name)


@dataclass(frozen=True, slots=True)
class TlbRequest:
    vaddr: int
    prefetch: bool = True

    def __post_init__(self):
        uint(self.vaddr, 50, "TLB vaddr")
        uint(self.prefetch, 1, "TLB prefetch")


@dataclass(frozen=True, slots=True)
class TlbResponse:
    """The peer UID identifies the accepted attempt. The PA is a 48-bit byte address."""

    uid: str
    paddr: int
    pbmt: int = 0
    miss: bool = False
    gpf: bool = False
    pf: bool = False
    af: bool = False

    def __post_init__(self):
        peer_uid(self.uid, "TLB response")
        uint(self.paddr, 48, "TLB paddr")
        uint(self.pbmt, 2, "TLB pbmt")
        for field in ("miss", "gpf", "pf", "af"):
            uint(getattr(self, field), 1, field)


@dataclass(frozen=True, slots=True)
class PmpResponse:
    ld: bool = False
    mmio: bool = False

    def __post_init__(self):
        uint(self.ld, 1, "PMP ld")
        uint(self.mmio, 1, "PMP mmio")


@dataclass(frozen=True, slots=True)
class L2Request:
    tag: int
    set: int
    vaddr: int
    need_t: bool
    source: int
    pf_source: int
    depth: int

    def __post_init__(self):
        for field, width in zip(fields(self), (32, 10, 44, 1, 8, 5, 2), strict=True):
            uint(getattr(self, field.name), width, field.name)

    @property
    def physical_line(self):
        return self.tag * 1024 + self.set


@dataclass(frozen=True, slots=True)
class Mbist:
    """One local SRAM model access with a six-bit row and four-bit slice mask."""

    uid: str
    bank: int
    row: int
    read: bool
    data: int | None = None
    mask: int | None = None
    selected: bool = True
    hold: bool = False
    addr: int | None = None

    def __post_init__(self):
        peer_uid(self.uid, "MBIST")
        if type(self.bank) is not int or self.bank not in range(len(BANK_WIDTHS)):
            raise ValueError(f"invalid MBIST bank {self.bank}")
        uint(self.row, 6, "MBIST model row")
        if self.addr is not None:
            uint(self.addr, 6, "MBIST alternate address pin")
        for field in ("read", "selected", "hold"):
            uint(getattr(self, field), 1, field)
        if self.read:
            if self.data is None:
                object.__setattr__(self, "data", 0)
            if self.mask is None:
                object.__setattr__(self, "mask", 0)
        elif self.data is None or self.mask is None:
            raise ValueError("MBIST write requires explicit data and mask")
        uint(self.data, BANK_WIDTHS[self.bank], "MBIST data")
        uint(self.mask, 4, "MBIST mask")
        if self.read and (self.mask or self.data):
            raise ValueError("MBIST read carries no write mask or payload")


@dataclass(frozen=True, slots=True)
class CycleInputs:
    """One atomic peer frame. Absent pulses withdraw all their payload fields."""

    reset: bool = False
    enable: bool = False
    detections: tuple[Detection, ...] = ()
    vpn: Training | None = None
    filtering: Training | None = None
    tlb_ready: bool = False
    translation: TlbResponse | None = None
    pmp: PmpResponse = PmpResponse()
    l2_ready: bool = False
    mbist: tuple[Mbist, ...] = ()
    sweep_hold: bool = False

    def __post_init__(self):
        for field in ("reset", "enable", "tlb_ready", "l2_ready", "sweep_hold"):
            uint(getattr(self, field), 1, field)
        if type(self.detections) is not tuple or type(self.mbist) is not tuple:
            raise TypeError("use immutable tuples for concurrent detections and MBIST accesses")
        if not all(isinstance(item, Detection) for item in self.detections):
            raise TypeError("detections must contain Detection")
        if not all(isinstance(item, Mbist) for item in self.mbist):
            raise TypeError("mbist must contain Mbist")
        for field, expected in (("vpn", Training), ("filtering", Training),
                                ("translation", TlbResponse), ("pmp", PmpResponse)):
            value = getattr(self, field)
            if (value is not None or field == "pmp") and not isinstance(value, expected):
                raise TypeError(f"{field} must be {expected.__name__}")
        if len({d.lane for d in self.detections}) != len(self.detections):
            raise ValueError("multiple producers for one detection lane")
        if len({m.bank for m in self.mbist}) != len(self.mbist):
            raise ValueError("multiple commands for one SRAM bank on an edge")
        if self.reset and (self.detections or self.vpn or self.filtering or self.translation or self.mbist):
            raise ValueError("isolate offered traffic while reset is asserted")
        if self.sweep_hold and (self.reset or self.enable or self.detections or self.vpn or self.filtering
                                or self.tlb_ready or self.translation or self.pmp != PmpResponse()
                                or self.l2_ready or self.mbist):
            raise ValueError("metadata sweep hold requires an isolated diagnostic edge")

    def idle(self):
        """Preserve peer levels while withdrawing transaction pulses."""
        return replace(self, reset=False, detections=(), vpn=None, filtering=None,
                       translation=None, mbist=(), sweep_hold=False)


TRAIN_FIELDS = tuple(field.name for field in fields(Training) if field.name != "uid")
RESP_FIELDS = tuple(field.name for field in fields(TlbResponse) if field.name != "uid")


@dataclass(frozen=True, slots=True)
class Identity:
    epoch: int
    channel: str
    uid: str


@dataclass(frozen=True, slots=True)
class PreEdge:
    offered: tuple[tuple[str, tuple[int, ...]], ...]
    reset: bool
    enable: bool
    tlb_ready: bool
    tlb_request: TlbRequest | None
    tlb_response: tuple[int, ...] | None
    pmp: PmpResponse
    l2_ready: bool
    l2_request: L2Request | None


@dataclass(frozen=True, slots=True)
class EdgeSnapshot:
    edge: int
    native_tick: int
    before: PreEdge
    mbist_readback: tuple[int, int, int]
    internal_before: Mapping[str, Mapping[str, int]] | None = None
    internal_after: Mapping[str, Mapping[str, int]] | None = None

    @property
    def tlb_fire(self):
        return not self.before.reset and self.before.tlb_ready and self.before.tlb_request is not None

    @property
    def l2_fire(self):
        return not self.before.reset and self.before.l2_ready and self.before.l2_request is not None
