"""Typed RXREQ leaf traffic and immutable monitor snapshots."""

from dataclasses import dataclass, field, fields
from types import MappingProxyType
from typing import ClassVar, Mapping


PAYLOAD_WIDTHS = MappingProxyType({
    "tgtID": 11, "srcID": 11, "txnID": 12, "opcode": 7, "size": 3,
    "addr": 48, "allowRetry": 1, "order": 2, "pCrdType": 4,
    "memAttr_allocate": 1, "memAttr_cacheable": 1, "memAttr_device": 1,
    "memAttr_ewa": 1, "snpAttr": 1, "expCompAck": 1,
})


@dataclass(frozen=True)
class RequestPayload:
    tgtID: int
    srcID: int
    txnID: int
    opcode: int
    size: int
    addr: int
    allowRetry: int
    order: int
    pCrdType: int
    memAttr_allocate: int
    memAttr_cacheable: int
    memAttr_device: int
    memAttr_ewa: int
    snpAttr: int
    expCompAck: int

    def __post_init__(self):
        for field in fields(self):
            value = getattr(self, field.name)
            width = PAYLOAD_WIDTHS[field.name]
            if type(value) is not int or not 0 <= value < 1 << width:
                raise ValueError(f"RXREQ {field.name} must be an unsigned {width}-bit integer")

    def values(self) -> dict[str, int]:
        return {field.name: getattr(self, field.name) for field in fields(self)}


@dataclass(frozen=True)
class Request:
    """Caller-assigned UID for an RXREQ payload.

    The flags let isolated checker tests exercise qualification gates. The
    live agent requires a source-bound witness to grant either qualification.
    """

    uid: int
    payload: RequestPayload
    production_supported: bool = False
    txn_id_applicable: bool = False

    def __post_init__(self):
        if type(self.uid) is not int or self.uid < 0:
            raise ValueError("RXREQ UID must be a nonnegative integer")
        if not isinstance(self.payload, RequestPayload):
            raise TypeError("RXREQ requires a complete RequestPayload")
        if type(self.production_supported) is not bool or type(self.txn_id_applicable) is not bool:
            raise TypeError("RXREQ source qualifications must be booleans")
        if self.txn_id_applicable and not self.production_supported:
            raise ValueError("CHI identity credit requires a supported production request")


@dataclass(frozen=True)
class ReadNotSharedDirtyWitness(Request):
    """The first newly allocated request in the CK-CHI-IDENTITY witness."""

    baseline: ClassVar[str] = "public-292ba8ef6"
    config: ClassVar[str] = "DefaultConfig"
    slice_id: ClassVar[int] = 0
    bank: ClassVar[int] = 0
    source: ClassVar[str] = "operator_inputs/ordinary-chi-private-cache-20261211/review.md"

    # The complete post-route RXREQ input in replay-run.log, lines 2–16.
    payload: RequestPayload = field(
        init=False,
        default=RequestPayload(
            tgtID=0x002,
            srcID=0x000,
            txnID=0x000,
            opcode=0x26,
            size=6,
            addr=0x000080000000,
            allowRetry=1,
            order=0,
            pCrdType=0,
            memAttr_allocate=1,
            memAttr_cacheable=1,
            memAttr_device=0,
            memAttr_ewa=1,
            snpAttr=1,
            expCompAck=1,
        ),
    )
    production_supported: bool = field(default=True, init=False)
    txn_id_applicable: bool = field(default=True, init=False)


@dataclass(frozen=True)
class OrdinaryStreamFirstWitness(Request):
    """First fixed request in the adjacent ordinary CHI stream witness."""

    baseline: ClassVar[str] = "public-292ba8ef6"
    config: ClassVar[str] = "DefaultConfig"
    slice_id: ClassVar[int] = 0
    bank: ClassVar[int] = 0
    source: ClassVar[str] = "operator_inputs/ordinary-chi-stream-20261211/review.md"

    payload: RequestPayload = field(
        init=False,
        default=RequestPayload(
            tgtID=0x002,
            srcID=0x000,
            txnID=0x000,
            opcode=0x26,
            size=6,
            addr=0x000080000000,
            allowRetry=1,
            order=0,
            pCrdType=0,
            memAttr_allocate=1,
            memAttr_cacheable=1,
            memAttr_device=0,
            memAttr_ewa=1,
            snpAttr=1,
            expCompAck=1,
        ),
    )
    production_supported: bool = field(default=True, init=False)
    txn_id_applicable: bool = field(default=True, init=False)


@dataclass(frozen=True)
class OrdinaryStreamSecondWitness(Request):
    """Second fixed request in the adjacent ordinary CHI stream witness."""

    baseline: ClassVar[str] = "public-292ba8ef6"
    config: ClassVar[str] = "DefaultConfig"
    slice_id: ClassVar[int] = 0
    bank: ClassVar[int] = 0
    source: ClassVar[str] = "operator_inputs/ordinary-chi-stream-20261211/review.md"

    payload: RequestPayload = field(
        init=False,
        default=RequestPayload(
            tgtID=0x002,
            srcID=0x000,
            txnID=0x001,
            opcode=0x26,
            size=6,
            addr=0x000080000100,
            allowRetry=1,
            order=0,
            pCrdType=0,
            memAttr_allocate=1,
            memAttr_cacheable=1,
            memAttr_device=0,
            memAttr_ewa=1,
            snpAttr=1,
            expCompAck=1,
        ),
    )
    production_supported: bool = field(default=True, init=False)
    txn_id_applicable: bool = field(default=True, init=False)


@dataclass(frozen=True)
class AddressBit20Witness(Request):
    """First accepted bit-20 vector from the frozen RN0 replay."""

    baseline: ClassVar[str] = "public-292ba8ef6"
    config: ClassVar[str] = "DefaultConfig"
    slice_id: ClassVar[int] = 0
    bank: ClassVar[int] = 0
    source: ClassVar[str] = "operator_inputs/rxreq-address-boundaries-20261211/stream.json"

    payload: RequestPayload = field(
        init=False,
        default=RequestPayload(
            tgtID=0x002, srcID=0x000, txnID=0x000, opcode=0x26, size=6,
            addr=0x80100000, allowRetry=1, order=0, pCrdType=0,
            memAttr_allocate=1, memAttr_cacheable=1, memAttr_device=0,
            memAttr_ewa=1, snpAttr=1, expCompAck=1,
        ),
    )
    production_supported: bool = field(default=True, init=False)
    txn_id_applicable: bool = field(default=True, init=False)


@dataclass(frozen=True)
class AddressBit21Witness(Request):
    """Second accepted bit-21 vector from the frozen RN0 replay."""

    baseline: ClassVar[str] = "public-292ba8ef6"
    config: ClassVar[str] = "DefaultConfig"
    slice_id: ClassVar[int] = 0
    bank: ClassVar[int] = 0
    source: ClassVar[str] = "operator_inputs/rxreq-address-boundaries-20261211/stream.json"

    payload: RequestPayload = field(
        init=False,
        default=RequestPayload(
            tgtID=0x002, srcID=0x000, txnID=0x001, opcode=0x26, size=6,
            addr=0x80200000, allowRetry=1, order=0, pCrdType=0,
            memAttr_allocate=1, memAttr_cacheable=1, memAttr_device=0,
            memAttr_ewa=1, snpAttr=1, expCompAck=1,
        ),
    )
    production_supported: bool = field(default=True, init=False)
    txn_id_applicable: bool = field(default=True, init=False)


@dataclass(frozen=True)
class ColdGetReadNotSharedDirtyWitness(Request):
    """Cold Get source request emitted as ReadNotSharedDirty."""

    baseline: ClassVar[str] = "public-292ba8ef6"
    config: ClassVar[str] = "DefaultConfig"
    slice_id: ClassVar[int] = 0
    bank: ClassVar[int] = 0
    source: ClassVar[str] = "operator_inputs/rxreq-opcode-variation-20261211/stream.json"

    payload: RequestPayload = field(
        init=False,
        default=RequestPayload(
            tgtID=0x002, srcID=0x000, txnID=0x000, opcode=0x26, size=6,
            addr=0x80100000, allowRetry=1, order=0, pCrdType=0,
            memAttr_allocate=1, memAttr_cacheable=1, memAttr_device=0,
            memAttr_ewa=1, snpAttr=1, expCompAck=1,
        ),
    )
    production_supported: bool = field(default=True, init=False)
    txn_id_applicable: bool = field(default=True, init=False)


@dataclass(frozen=True)
class ColdAcquireBlockNtoTReadUniqueWitness(Request):
    """AcquireBlock NtoT source request emitted as ReadUnique."""

    baseline: ClassVar[str] = "public-292ba8ef6"
    config: ClassVar[str] = "DefaultConfig"
    slice_id: ClassVar[int] = 0
    bank: ClassVar[int] = 0
    source: ClassVar[str] = "operator_inputs/rxreq-opcode-variation-20261211/stream.json"

    payload: RequestPayload = field(
        init=False,
        default=RequestPayload(
            tgtID=0x002, srcID=0x000, txnID=0x001, opcode=0x07, size=6,
            addr=0x80200000, allowRetry=1, order=0, pCrdType=0,
            memAttr_allocate=1, memAttr_cacheable=1, memAttr_device=0,
            memAttr_ewa=1, snpAttr=1, expCompAck=1,
        ),
    )
    production_supported: bool = field(default=True, init=False)
    txn_id_applicable: bool = field(default=True, init=False)


# Bit positions in the frozen 162-bit L2Top TXREQ layout. The frozen
# XSTop route replaces bits 14:4 with TgtID=2 for these two addresses.
_WRITEBACK_FIELD_LSB = MappingProxyType({
    "tgtID": 4, "srcID": 15, "txnID": 26, "opcode": 62, "size": 69,
    "addr": 72, "allowRetry": 122, "order": 123, "pCrdType": 125,
    "memAttr_ewa": 129, "memAttr_device": 130, "memAttr_cacheable": 131,
    "memAttr_allocate": 132, "snpAttr": 133, "expCompAck": 143,
})


@dataclass(frozen=True)
class WriteBackFullWitness(Request):
    """One accepted WriteBackFull from the recorded replacement/flush pair."""

    bank: ClassVar[int] = 0
    source: ClassVar[str] = "operator_inputs/wb-pair-20261216/review.md"
    source_flit: ClassVar[int]
    expected_payload: ClassVar[RequestPayload]

    payload: RequestPayload = field(init=False)
    production_supported: bool = field(default=True, init=False)
    txn_id_applicable: bool = field(default=True, init=False)

    def __post_init__(self):
        object.__setattr__(self, "payload", RequestPayload(**{
            name: self.routed_flit >> lsb & ((1 << PAYLOAD_WIDTHS[name]) - 1)
            for name, lsb in _WRITEBACK_FIELD_LSB.items()
        }))
        super().__post_init__()

    @property
    def routed_flit(self) -> int:
        return (self.source_flit & ~(0x7FF << 4)) | (2 << 4)


@dataclass(frozen=True)
class DirtyReplacementWriteBackWitness(WriteBackFullWitness):
    # events.json:615–619. Expected fields come from pinned MSHR/Common
    # semantics, the source history and frozen route (review.md:5–14).
    source_flit = 0x3A04000080200000C6C00000000000000E
    expected_payload = RequestPayload(
        tgtID=2, srcID=0, txnID=0, opcode=0x1B, size=6, addr=0x80200000,
        allowRetry=1, order=0, pCrdType=0,
        memAttr_allocate=1, memAttr_cacheable=1, memAttr_device=0, memAttr_ewa=1,
        snpAttr=1, expCompAck=0,
    )


@dataclass(frozen=True)
class DirtyFlushWriteBackWitness(WriteBackFullWitness):
    # events.json:639–643. The CBOFlush branch overrides Allocate to zero.
    source_flit = 0x2A04000080200100C6C00000000400000E
    expected_payload = RequestPayload(
        tgtID=2, srcID=0, txnID=1, opcode=0x1B, size=6, addr=0x80200100,
        allowRetry=1, order=0, pCrdType=0,
        memAttr_allocate=0, memAttr_cacheable=1, memAttr_device=0, memAttr_ewa=1,
        snpAttr=1, expCompAck=0,
    )


# For each fixed first request, specify the matching second request and
# the recorded count of intervening idle edges at the acceptance cut.
SPACED_WITNESS_PAIRS = MappingProxyType({
    AddressBit20Witness: (AddressBit21Witness, 6),
    ColdGetReadNotSharedDirtyWitness: (ColdAcquireBlockNtoTReadUniqueWitness, 6),
    DirtyReplacementWriteBackWitness: (DirtyFlushWriteBackWitness, 15),
})
SPACED_WITNESS_TYPES = (
    *SPACED_WITNESS_PAIRS, *(second for second, _ in SPACED_WITNESS_PAIRS.values()),
)
SOURCE_WITNESS_TYPES = (
    ReadNotSharedDirtyWitness, OrdinaryStreamFirstWitness, OrdinaryStreamSecondWitness,
    *SPACED_WITNESS_TYPES,
)


@dataclass(frozen=True)
class LeafDrive:
    """Explicit producer and consumer levels for one observation window."""

    request: Request | None
    ready: bool
    reset: bool
    diagnostic: bool = False
    diagnostic_payload: RequestPayload | None = None
    idle_payload: RequestPayload | None = None

    def __post_init__(self):
        if type(self.ready) is not bool or type(self.reset) is not bool:
            raise TypeError("RXREQ ready and reset levels must be booleans")
        if self.idle_payload is not None:
            if not isinstance(self.idle_payload, RequestPayload):
                raise TypeError("idle payload requires a complete request bit pattern")
            if self.request is not None or self.diagnostic or self.reset:
                raise ValueError("idle bits require valid low outside diagnostics and reset")
        if type(self.diagnostic) is not bool:
            raise TypeError("RXREQ diagnostic selector must be a boolean")
        if self.request is not None and not isinstance(self.request, Request):
            raise TypeError("RXREQ drive requires a Request or None")
        if self.diagnostic:
            if self.request is not None:
                raise ValueError("RXREQ diagnostic drive cannot carry a request UID")
            if self.diagnostic_payload is None:
                if not self.reset:
                    raise ValueError("RXREQ idle diagnostic requires asserted reset")
            elif not isinstance(self.diagnostic_payload, RequestPayload):
                raise TypeError("RXREQ diagnostic requires a complete diagnostic payload")
        elif self.diagnostic_payload is not None:
            raise ValueError("RXREQ ordinary drive cannot include a diagnostic payload")

    @property
    def payload(self):
        return self.diagnostic_payload if self.diagnostic else (
            self.request.payload if self.request is not None else None
        )


@dataclass(frozen=True)
class PortSnapshot:
    """Levels sampled together after settling, with immutable task payload."""

    clock: int
    reset: bool
    req_valid: bool
    req_ready: bool
    task_valid: bool
    task_ready: bool
    request: RequestPayload
    task: Mapping[str, int]

    def __post_init__(self):
        object.__setattr__(self, "task", MappingProxyType(dict(self.task)))

    @property
    def low_id(self) -> int:
        return self.task["reqID"] % 512


@dataclass(frozen=True)
class LeafEdge:
    """Checked snapshots before and after one rise in a particular reset window."""

    cycle: int
    reset_window: int
    pre: PortSnapshot
    post: PortSnapshot


@dataclass(frozen=True)
class Handoff:
    """Same-edge leaf acceptance and task handoff correlated with the offered UID."""

    uid: int
    cycle: int
    task: Mapping[str, int]


@dataclass(frozen=True)
class IsolatedOffer:
    """One unqualified bit pattern, with finite idle and hold intervals."""

    payload: RequestPayload
    idle_before: int = 0
    stalls: int = 0

    def __post_init__(self):
        if type(self.payload) is not RequestPayload:
            raise TypeError("isolated offer requires only a complete bit pattern")
        for count in (self.idle_before, self.stalls):
            if type(count) is not int or count < 0:
                raise ValueError("isolated edge counts must be nonnegative integers")
