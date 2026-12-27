"""Immutable transaction and observation values at the SinkA cut point."""

from dataclasses import dataclass
from typing import Generic, TypeVar


@dataclass(frozen=True)
class APayload:
    opcode: int
    param: int
    size: int
    source: int
    address: int
    user_reqSource: int
    user_alias: int
    user_vaddr: int
    user_needHint: int
    echo_isKeyword: int
    corrupt: int

    def __post_init__(self):
        _validate_payload(self)


@dataclass(frozen=True)
class PrefetchPayload:
    tag: int
    set: int
    vaddr: int
    needT: int
    source: int
    pfSource: int
    cdpPfDepth: int

    def __post_init__(self):
        _validate_payload(self)


@dataclass(frozen=True)
class TaskPayload:
    set: int
    tag: int
    off: int
    alias: int
    vaddr: int
    isKeyword: int
    opcode: int
    param: int
    size: int
    sourceId: int
    corrupt: int
    fromL2pft: int
    needHint: int
    cdpPfDepth: int
    reqSource: int

    def __post_init__(self):
        _validate_payload(self)

    @property
    def signature(self):
        """The visible source and preserved address/virtual address fields."""
        return self.sourceId, self.vaddr, self.tag, self.set, self.off


_PAYLOAD_WIDTHS = {
    APayload: {
        "opcode": 4, "param": 3, "size": 3, "source": 8, "address": 48,
        "user_reqSource": 5, "user_alias": 2, "user_vaddr": 44,
        "user_needHint": 1, "echo_isKeyword": 1, "corrupt": 1,
    },
    PrefetchPayload: {
        "tag": 32, "set": 10, "vaddr": 44, "needT": 1, "source": 8,
        "pfSource": 5, "cdpPfDepth": 2,
    },
    TaskPayload: {
        "set": 10, "tag": 30, "off": 6, "alias": 2, "vaddr": 44,
        "isKeyword": 1, "opcode": 4, "param": 3, "size": 3,
        "sourceId": 8, "corrupt": 1, "fromL2pft": 1, "needHint": 1,
        "cdpPfDepth": 2, "reqSource": 5,
    },
}


def _validate_payload(payload):
    """Reject malformed or clipped values before a physical drive is prepared."""
    widths = _PAYLOAD_WIDTHS.get(type(payload))
    if widths is None:
        raise TypeError("payload must be an APayload, PrefetchPayload, or TaskPayload")
    for field, width in widths.items():
        value = getattr(payload, field)
        if type(value) is not int:
            raise TypeError(f"{type(payload).__name__}.{field} must be an int")
        if not 0 <= value < (1 << width):
            raise ValueError(
                f"{type(payload).__name__}.{field}={value} does not fit {width} bits"
            )


# Exact SinkA pin projections from operator_inputs/icache-to-sinka-20261211/
# review.md:30-41 and run.log. Both are single A beat Gets in Slice 0. The
# historical capture predates echo_isKeyword; the explicit zero preserves its
# legacy structural vector without claiming a current producer value.
ICACHE_GET_X = APayload(
    opcode=4, param=0, size=6, source=0x90, address=0x80000000,
    user_reqSource=1, user_alias=0, user_vaddr=0, user_needHint=0,
    echo_isKeyword=0, corrupt=0,
)
ICACHE_GET_Y = APayload(
    opcode=4, param=0, size=6, source=0x91, address=0x80000100,
    user_reqSource=1, user_alias=0, user_vaddr=0, user_needHint=0,
    echo_isKeyword=0, corrupt=0,
)


Payload = TypeVar("Payload", APayload, PrefetchPayload, TaskPayload)


@dataclass(frozen=True)
class Offer(Generic[Payload]):
    """A test identity on one ingress, with a fixed bit-level description."""

    uid: str
    payload: Payload

    def __post_init__(self):
        if not isinstance(self.uid, str) or not self.uid.strip():
            raise ValueError("offer UID must be a nonempty string")
        if type(self.payload) not in _PAYLOAD_WIDTHS:
            raise TypeError("offer payload must be an APayload, PrefetchPayload, or TaskPayload")


@dataclass(frozen=True)
class Window:
    """Producer offers and consumer ready fixed before one combinational evaluation."""

    a: Offer[APayload] | None = None
    prefetch: Offer[PrefetchPayload] | None = None
    task_ready: bool = False
    inactive_prefetch: PrefetchPayload | None = None

    def __post_init__(self):
        if self.a is not None and (type(self.a) is not Offer or type(self.a.payload) is not APayload):
            raise TypeError("A requires Offer[APayload]")
        if self.prefetch is not None and (
            type(self.prefetch) is not Offer or type(self.prefetch.payload) is not PrefetchPayload
        ):
            raise TypeError("prefetch requires Offer[PrefetchPayload]")
        if type(self.task_ready) is not bool:
            raise TypeError("task_ready must be bool")
        if self.inactive_prefetch is not None:
            if type(self.inactive_prefetch) is not PrefetchPayload:
                raise TypeError("inactive prefetch pins require a PrefetchPayload")
            if self.prefetch is not None:
                raise ValueError("inactive prefetch pins require prefetch valid low")

    @property
    def empty(self):
        return self.a is None and self.prefetch is None


@dataclass(frozen=True)
class ChannelSample(Generic[Payload]):
    valid: bool
    ready: bool
    payload: Payload

    @property
    def fire(self):
        return self.valid and self.ready


@dataclass(frozen=True)
class WindowSample:
    """All three channels copied at one stable window, with no live pins."""

    number: int
    a: ChannelSample[APayload]
    prefetch: ChannelSample[PrefetchPayload]
    task: ChannelSample[TaskPayload]

    @property
    def handshakes(self):
        return self.a.fire, self.prefetch.fire, self.task.fire
