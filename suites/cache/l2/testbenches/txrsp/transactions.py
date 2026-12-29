"""Immutable TXRSP leaf transactions and stable, all-channel observations."""

from dataclasses import asdict, dataclass, fields
from typing import ClassVar, Hashable


@dataclass(frozen=True)
class _Payload:
    widths: ClassVar[tuple[int, ...]]

    def __post_init__(self):
        for field, width in zip(fields(self), self.widths, strict=True):
            value = getattr(self, field.name)
            if not isinstance(value, int) or not 0 <= value < 2**width:
                raise ValueError(f"{field.name}={value!r} must fit {width} unsigned bits")

    def items(self):
        return tuple(asdict(self).items())


@dataclass(frozen=True)
class PipePayload(_Payload):
    denied: int
    tgtID: int
    srcID: int
    txnID: int
    dbID: int
    chiOpcode: int
    resp: int
    fwdState: int
    pCrdType: int
    traceTag: int

    widths = (1, 11, 11, 12, 12, 7, 3, 3, 4, 1)


@dataclass(frozen=True)
class MshrPayload(_Payload):
    tgtID: int
    txnID: int
    opcode: int
    traceTag: int

    widths = (11, 12, 5, 1)


@dataclass(frozen=True)
class Response(_Payload):
    qos: int
    tgtID: int
    txnID: int
    opcode: int
    respErr: int
    resp: int
    fwdState: int
    cBusy: int
    dbID: int
    pCrdType: int
    tagOp: int
    traceTag: int

    widths = (4, 11, 12, 5, 2, 3, 3, 3, 12, 4, 2, 1)

    @property
    def wire_identity(self):
        return self.tgtID, self.txnID


@dataclass(frozen=True)
class ExpectedResponse:
    """An authored response and its explicitly applicable comparison fields."""

    response: Response
    basis: str
    checked_fields: frozenset[str] = frozenset(field.name for field in fields(Response))

    def __post_init__(self):
        if not isinstance(self.response, Response) or not self.basis.strip():
            raise ValueError("supply an authored expected response and its basis")
        if not isinstance(self.checked_fields, frozenset) or not (
            {"tgtID", "txnID"} <= self.checked_fields <= {field.name for field in fields(Response)}
        ):
            raise ValueError("checked response fields must include both wire identity fields")

    def project(self, response: Response) -> dict[str, int]:
        return {field: value for field, value in response.items() if field in self.checked_fields}


@dataclass(frozen=True)
class PipeStatus(_Payload):
    valid: int
    channel: int
    tx_channel: int
    mshr_task: int

    widths = (1, 3, 3, 1)


IDLE_STATUS = (PipeStatus(0, 0, 0, 0),) * 4


def require_uid(uid):
    """Validate an input-history key before using it in a transaction ledger."""
    if uid is None:
        raise ValueError("an offer requires a UID")
    try:
        hash(uid)
    except TypeError as error:
        raise TypeError("a TXRSP UID must be hashable") from error
    if uid != uid:
        raise ValueError("a TXRSP UID must compare equal to itself")


@dataclass(frozen=True)
class Offer:
    """A caller-assigned history identity and a complete source payload."""

    uid: Hashable
    payload: PipePayload | MshrPayload

    def __post_init__(self):
        require_uid(self.uid)
        if not isinstance(self.payload, (PipePayload, MshrPayload)):
            raise TypeError("an offer requires a complete TXRSP source payload")

    @property
    def wire_identity(self):
        return self.payload.tgtID, self.payload.txnID


@dataclass(frozen=True)
class Drive:
    """Complete stimulus for one edge or an explicit between-edge probe."""

    pipe: Offer | None = None
    mshr: Offer | None = None
    out_ready: bool = False
    status: tuple[PipeStatus, ...] = IDLE_STATUS
    reset: bool = False
    invalid_pipe_payload: PipePayload | None = None
    invalid_mshr_payload: MshrPayload | None = None

    def __post_init__(self):
        for offer, payload, payload_type in (
            (self.pipe, self.invalid_pipe_payload, PipePayload),
            (self.mshr, self.invalid_mshr_payload, MshrPayload),
        ):
            if payload is not None and (offer is not None or not isinstance(payload, payload_type)):
                raise ValueError("an invalid-lane payload requires low valid and the matching type")
        if self.pipe is not None and (
            not isinstance(self.pipe, Offer) or not isinstance(self.pipe.payload, PipePayload)
        ):
            raise TypeError("Pipe requires a PipePayload offer")
        if self.mshr is not None and (
            not isinstance(self.mshr, Offer) or not isinstance(self.mshr.payload, MshrPayload)
        ):
            raise TypeError("MSHR requires an MshrPayload offer")
        if self.pipe is not None and self.mshr is not None:
            if self.pipe.uid == self.mshr.uid:
                raise ValueError("simultaneous sources require distinct UIDs")
            if self.pipe.wire_identity == self.mshr.wire_identity:
                raise ValueError("simultaneous sources require distinct wire identities")
        if not isinstance(self.status, tuple) or len(self.status) != 4 or not all(
            isinstance(slot, PipeStatus) for slot in self.status
        ):
            raise ValueError("supply four immutable pipeline status entries")
        if type(self.out_ready) is not bool or type(self.reset) is not bool:
            raise TypeError("out_ready and reset must be boolean")


@dataclass(frozen=True)
class Edge:
    cycle: int
    native_tick: int
    epoch: int
    phase: str
    reset: bool
    pipe_valid: bool
    pipe_payload: PipePayload
    pipe_uid: Hashable | None
    mshr_valid: bool
    mshr_payload: MshrPayload
    mshr_uid: Hashable | None
    mshr_ready: bool
    out_valid: bool
    out_ready: bool
    out_payload: Response
    status: tuple[PipeStatus, ...]
    block_mshr: bool
    block_sink_b: bool

    @property
    def normal_edge(self):
        return self.phase == "pre" and not self.reset

    @property
    def accepts_mshr(self):
        return self.normal_edge and self.mshr_valid and self.mshr_ready

    @property
    def consumes(self):
        return self.normal_edge and self.out_valid and self.out_ready

    def coverage_snapshot(self, snapshot_type, status_type, *, occupancy):
        """Adapt this edge to coverage.Snapshot using independently supplied history."""
        return snapshot_type(
            cycle=self.cycle, epoch=self.epoch, phase=self.phase, occupancy=occupancy,
            reset=self.reset, pipe_uid=self.pipe_uid, mshr_uid=self.mshr_uid,
            pipe_valid=self.pipe_valid, mshr_valid=self.mshr_valid, mshr_ready=self.mshr_ready,
            out_valid=self.out_valid, out_ready=self.out_ready, block_mshr=self.block_mshr,
            block_sink_b=self.block_sink_b, status=tuple(
                status_type(bool(s.valid), s.channel, s.tx_channel, bool(s.mshr_task))
                for s in self.status
            ),
            pipe_payload=self.pipe_payload.items(), out_payload=self.out_payload.items(),
        )
