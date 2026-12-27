"""Immutable stimulus, phase observations and transaction identities."""

from collections.abc import Mapping
from dataclasses import dataclass, field


TrainIdentity = tuple[int, str]


def unsigned(name, value, width):
    if not isinstance(value, int) or not 0 <= value < 1 << width:
        raise ValueError(f"{name} must fit in {width} unsigned bits")


@dataclass(frozen=True)
class ReqPayload:
    tag: int
    set: int
    vaddr: int
    need_t: bool
    source: int
    pf_source: int
    cdp_pf_depth: int


@dataclass(frozen=True)
class Edge:
    """One coherent, settled pre-rising-edge snapshot."""

    epoch: int
    cycle: int
    train_valid: bool
    train_ready: bool
    train_block: int | None
    req_valid: bool
    req_ready: bool
    req_payload: ReqPayload | None
    enable: bool
    feedback: int

    @property
    def train_fire(self):
        return self.train_valid and self.train_ready

    @property
    def req_fire(self):
        return self.req_valid and self.req_ready


@dataclass(frozen=True)
class TrainProgress:
    """Observed milestones for an offer, indexed by (reset epoch, UID)."""

    identity: TrainIdentity
    issued: Edge | None
    accepted: Edge | None
    first_req: Edge | None
    retired: Edge | None
    cancelled: bool


@dataclass(frozen=True)
class BoreCommand:
    """BORE inputs sampled before E. Bank 0 is RRT, banks 1..8 are student."""

    epoch: int
    cycle: int
    bank: int
    selected: bool
    read: bool
    write: bool
    hold: bool
    addr_rd: int
    addr: int
    write_word: int
    write_mask: int
    selected_bit: bool
    array: int = 0


@dataclass(frozen=True)
class BoreReturn:
    """One observed return through E+2 for an isolated command at E."""

    command: BoreCommand
    before: int
    after_e: int
    after_e1: int
    after_e2: int


@dataclass(frozen=True)
class Train:
    tag: int
    set: int
    need_t: bool
    source: int

    def __post_init__(self):
        unsigned("TRAIN tag", self.tag, 32)
        unsigned("TRAIN set", self.set, 10)
        unsigned("TRAIN need_t", self.need_t, 1)
        unsigned("TRAIN source", self.source, 8)

    @property
    def block(self):
        return (self.tag << 10) | self.set


@dataclass(frozen=True)
class Control:
    enable: bool = False
    delay: int = 0
    feedback: int = 0

    def __post_init__(self):
        unsigned("enable", self.enable, 1)
        unsigned("history delay", self.delay, 10)
        unsigned("feedback", self.feedback, 2)


@dataclass(frozen=True)
class DftAccess:
    """Isolated BORE access. Groups 0–8 are RRT, then student banks 0–7."""

    bank: int
    addr_rd: int
    addr: int
    read: bool = False
    write: bool = False
    word: int = 0
    mask: int = 0
    selected: bool = True
    hold: bool = False
    selected_oh: bool = False
    array: int = 0

    def __post_init__(self):
        if type(self.bank) is not int or not 0 <= self.bank < 9:
            raise ValueError("DFT bank must be in [0, 8]")
        for name in ("read", "write", "selected", "hold", "selected_oh"):
            unsigned(name, getattr(self, name), 1)
        if self.read == self.write:
            hold_only = (self.hold and not self.selected and not self.read and self.bank == 0
                         and not any((self.addr_rd, self.addr, self.word, self.mask,
                                      self.selected_oh, self.array)))
            if not hold_only:
                raise ValueError("DFT access requires one strobe or isolated RRT hold")

        addr, word, mask = (9, 13, 1) if self.bank == 0 else (6, 64, 64)
        unsigned("addr_rd", self.addr_rd, addr)
        unsigned("addr", self.addr, addr)
        unsigned("write word", self.word, word)
        unsigned("write mask", self.mask, mask)
        unsigned("array", self.array, (1, 1, 2, 2, 3, 3, 3, 3, 4)[self.bank])

    @property
    def hold_only(self):
        return self.hold and not (self.read or self.write)


@dataclass(frozen=True)
class RequestExpectation:
    """Caller-supplied payload and external handshake deadline after TRAIN fire."""

    payload: ReqPayload
    within: int

    def __post_init__(self):
        if not isinstance(self.payload, ReqPayload):
            raise TypeError("An independent REQ payload is required")
        for name, width in (("tag", 32), ("set", 10), ("vaddr", 44), ("need_t", 1),
                            ("source", 8), ("pf_source", 5), ("cdp_pf_depth", 2)):
            unsigned(name, getattr(self.payload, name), width)
        if type(self.within) is not int or self.within < 1:
            raise ValueError("REQ window must allow at least one edge after TRAIN")


@dataclass(frozen=True)
class TrainOffer:
    """Scenario-declared UID and obligation. A None response declares silence."""

    uid: str
    payload: Train
    response: RequestExpectation | None

    def __post_init__(self):
        if not isinstance(self.uid, str) or not self.uid:
            raise ValueError("A nonempty TRAIN UID is required")
        if not isinstance(self.payload, Train):
            raise TypeError("Expected a TRAIN payload")
        if self.response is not None and not isinstance(self.response, RequestExpectation):
            raise TypeError("Expected a REQ obligation or explicit silence")


@dataclass(frozen=True)
class CycleDrive:
    control: Control
    train: Train | None
    req_ready: bool
    reset: bool
    dft: DftAccess | None


@dataclass(frozen=True)
class Snapshot:
    edge: Edge
    train: Train | None
    delay: int
    reset: bool
    banks: tuple[BoreCommand, ...]
    read_data: tuple[int, ...]
    tick: int
    clocks: bool
    probes: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Cycle:
    before: Snapshot
    after: Snapshot
