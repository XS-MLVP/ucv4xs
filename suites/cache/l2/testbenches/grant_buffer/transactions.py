"""Transaction intent and immutable observations for the GrantBuffer leaf."""

from dataclasses import dataclass
from enum import IntEnum


class Opcode(IntEnum):
    ACCESS_ACK = 0
    ACCESS_ACK_DATA = 1
    HINT_ACK = 2  # MainPipe local encoding, not a D message on this path.
    GRANT = 4
    GRANT_DATA = 5
    RELEASE_ACK = 6
    CBO_ACK = 8  # Kunminghu per-line cache-block operation response.


GRANTS = (Opcode.GRANT, Opcode.GRANT_DATA)
WITH_DATA = (Opcode.ACCESS_ACK_DATA, Opcode.GRANT_DATA)
HALF_BITS = 256
SLOT_COUNT = 16
H_DEPTH = 10


def unsigned(name, value, bits):
    if type(value) is not int or not 0 <= value < 1 << bits:
        raise ValueError(f"{name} must be an unsigned {bits}-bit value")


@dataclass(frozen=True)
class Address:
    set_index: int
    tag: int

    def __post_init__(self):
        unsigned("set_index", self.set_index, 10)
        unsigned("tag", self.tag, 30)


@dataclass(frozen=True)
class ResponseFields:
    opcode: Opcode
    source: int
    param: int
    keyword: bool

    def __post_init__(self):
        if not isinstance(self.opcode, Opcode):
            raise ValueError("opcode must be a supported Opcode")
        unsigned("source", self.source, 8)
        unsigned("param", self.param, 3)
        if type(self.keyword) is not bool:
            raise ValueError("keyword must be a boolean")


@dataclass(frozen=True)
class MainPipeTask:
    uid: int
    address: Address
    response: ResponseFields
    line: int
    denied: bool = False
    corrupt: bool = False
    from_local_prefetch: bool = False
    merge: ResponseFields | None = None
    req_source: int = 0

    def __post_init__(self):
        unsigned("uid", self.uid, 64)
        unsigned("req_source", self.req_source, 5)
        if not isinstance(self.address, Address) or not isinstance(self.response, ResponseFields):
            raise ValueError("task requires an Address and ResponseFields")
        if self.merge is not None and not isinstance(self.merge, ResponseFields):
            raise ValueError("merge must be ResponseFields when present")
        unsigned("line", self.line, 512)
        for name, value in (("denied", self.denied), ("corrupt", self.corrupt),
                            ("from_local_prefetch", self.from_local_prefetch)):
            if type(value) is not bool:
                raise ValueError(f"{name} must be a boolean")
        if self.from_local_prefetch and (self.response.opcode != Opcode.HINT_ACK or self.merge):
            raise ValueError("local prefetch accepts a standalone HintAck")
        if self.response.opcode == Opcode.HINT_ACK and not self.from_local_prefetch:
            raise ValueError("standalone non-local HintAck needs producer permission")
        if self.merge is not None and self.merge.opcode not in GRANTS:
            raise ValueError("the leaf merge candidate requires a Grant-class response")
        if self.fields.param > 3:
            raise ValueError("D param upper-bit legality remains OPEN")

    @property
    def fields(self):
        return self.response if self.merge is None else self.merge

    @property
    def makes_d(self):
        return not self.from_local_prefetch

    @property
    def tracks_e(self):
        return self.fields.opcode in GRANTS


@dataclass(frozen=True)
class PipeStage:
    valid: bool = False
    channel: int = 0

    def __post_init__(self):
        if type(self.valid) is not bool:
            raise ValueError("pipe.valid must be a boolean")
        unsigned("pipe.channel", self.channel, 3)


@dataclass(frozen=True)
class DeliveryToken:
    """Actual first accepted D grant, with its full sink and age provenance."""

    uid: int
    sink: int
    cycle: int
    epoch: int
    allocation: int

    def __post_init__(self):
        unsigned("delivery UID", self.uid, 64)
        unsigned("delivery sink", self.sink, 8)
        unsigned("delivery cycle", self.cycle, 64)
        unsigned("delivery epoch", self.epoch, 64)
        unsigned("delivery allocation", self.allocation, 64)


@dataclass(frozen=True)
class GrantAck:
    token: DeliveryToken
    permit_early_candidate: bool = False

    def __post_init__(self):
        if not isinstance(self.token, DeliveryToken):
            raise ValueError("E acknowledgement requires an accepted D delivery token")
        if type(self.permit_early_candidate) is not bool:
            raise ValueError("early-candidate permission must be a boolean")


@dataclass(frozen=True)
class CycleIntent:
    task: MainPipeTask | None = None
    d_ready: bool = False
    h_ready: bool = False
    ack: GrantAck | None = None
    query: Address = Address(0, 0)
    pipes: tuple[PipeStage, ...] = (PipeStage(),) * 4

    def __post_init__(self):
        if self.task is not None and not isinstance(self.task, MainPipeTask):
            raise ValueError("task intent requires a MainPipeTask")
        if self.ack is not None and not isinstance(self.ack, GrantAck):
            raise ValueError("E intent requires a GrantAck from accepted D history")
        if not isinstance(self.query, Address):
            raise ValueError("query intent requires an Address")
        if type(self.d_ready) is not bool or type(self.h_ready) is not bool:
            raise ValueError("D and H ready intents must be booleans")
        if not isinstance(self.pipes, tuple) or len(self.pipes) != 4 or any(
            not isinstance(item, PipeStage) for item in self.pipes
        ):
            raise ValueError("ReqArb requires four PipeStage values")


@dataclass(frozen=True)
class DFields:
    opcode: int
    param: int
    source: int
    sink: int
    denied: bool
    keyword: bool
    data: int
    corrupt: bool


@dataclass(frozen=True)
class SlotState:
    valid: bool
    set_index: int
    tag: int


@dataclass(frozen=True)
class Observation:
    cycle: int
    d_ready: bool
    d: DFields | None
    h_ready: bool
    h_valid: bool
    e_valid: bool
    e_sink: int
    slots: tuple[SlotState, ...]
    feedback: tuple[bool, bool, bool, bool]
    d_uid: int | None = None
    d_beat: int | None = None
    ack_uid: int | None = None
    ingress_uid: int | None = None
    ingress_accepted: bool = False

    @property
    def d_fire(self):
        return self.d_ready and self.d is not None

    @property
    def e_fire(self):
        return self.e_valid

    @property
    def h_fire(self):
        return self.h_ready and self.h_valid
