"""Immutable transactions and observations for EnterSbufferQueue.

The DUT interface has two legal prefix input lanes from DeqModule and two prefix
output lanes to Sbuffer.  Requests carry an explicit UID allocated by the
environment so accepted/completed obligations are tracked independently of the
DUT's physical entry slots.  The generated RTL has no UID pin; the UID never
crosses the DUT boundary and is only used by the environment ledger.
"""

from __future__ import annotations

from dataclasses import dataclass


PAYLOAD_WIDTHS = {
    "addr": 48,
    "vaddr": 50,
    "data": 128,
    "mask": 16,
    "wline": 1,
}


class LegalDomainError(ValueError):
    """Stimulus or observation violates the declared legal input/interface domain."""


class EnvironmentProtocolError(RuntimeError):
    """Driver/monitor metadata does not match the observed physical interface."""


def _check_field(name: str, value: int) -> None:
    width = PAYLOAD_WIDTHS[name]
    if isinstance(value, bool) or not isinstance(value, int):
        raise LegalDomainError(f"{name} must be an integer, got {value!r}")
    if value < 0 or value >= (1 << width):
        raise LegalDomainError(
            f"{name}={value!r} does not fit in {width} bits"
        )


@dataclass(frozen=True)
class Payload:
    """The five payload fields shared by both input and both output lanes.

    All five fields are required with no silent defaults; unknown or missing
    fields raise TypeError from the dataclass constructor, and out-of-domain
    values raise LegalDomainError.
    """

    addr: int
    vaddr: int
    data: int
    mask: int
    wline: int

    def __post_init__(self) -> None:
        for name in PAYLOAD_WIDTHS:
            _check_field(name, getattr(self, name))

    def drive_dict(self) -> dict[str, int]:
        return {
            "addr": self.addr,
            "wline": self.wline,
            "vaddr": self.vaddr,
            "data": self.data,
            "mask": self.mask,
        }


@dataclass(frozen=True)
class Request:
    """One upstream write request with an environment-assigned UID and credit.

    All three fields are required: credit has no default so a missing credit
    is reported instead of silently assuming true.  Lane 1 requests must still
    pass credit=True; lane 0 carries the explicit value of
    io_fromDeqModule_0_bits_deqPtrMove.
    """

    uid: int
    payload: Payload
    credit: bool

    def __post_init__(self) -> None:
        if isinstance(self.uid, bool) or not isinstance(self.uid, int) or self.uid < 0:
            raise LegalDomainError(f"request uid must be a non-negative integer: {self.uid!r}")
        if not isinstance(self.payload, Payload):
            raise TypeError("request payload must be a Payload")
        if not isinstance(self.credit, bool):
            raise LegalDomainError("credit must be a bool")


@dataclass(frozen=True)
class InputOffer:
    """A legal prefix input offer: any lane1 implies lane0 is present.

    Lane 1 has no bits_deqPtrMove pin in this DUT; its saved credit is fixed
    true by contract.  Passing credit=False for lane1 is rejected statically.
    """

    lane0: Request | None = None
    lane1: Request | None = None

    def __post_init__(self) -> None:
        if self.lane0 is None and self.lane1 is None:
            raise LegalDomainError(
                "InputOffer must offer lane0; use None for an idle cycle"
            )
        for lane, request in (("lane0", self.lane0), ("lane1", self.lane1)):
            if request is not None and not isinstance(request, Request):
                raise TypeError(
                    f"{lane} must be a Request or None, got {type(request).__name__}"
                )
        if self.lane1 is not None and self.lane0 is None:
            raise LegalDomainError(
                "illegal input prefix: lane1 valid requires lane0 valid"
            )
        if self.lane1 is not None and self.lane1.credit is not True:
            raise LegalDomainError(
                "lane1 has no credit input pin; its credit is fixed true"
            )
        uids = [req.uid for req in (self.lane0, self.lane1) if req is not None]
        if len(uids) != len(set(uids)):
            raise LegalDomainError(f"duplicate UID in one offer: {uids}")

    @property
    def lanes(self) -> tuple[tuple[int, Request], ...]:
        lanes = []
        if self.lane0 is not None:
            lanes.append((0, self.lane0))
        if self.lane1 is not None:
            lanes.append((1, self.lane1))
        return tuple(lanes)

    def request_for_lane(self, lane: int) -> Request | None:
        if lane == 0:
            return self.lane0
        if lane == 1:
            return self.lane1
        raise ValueError(f"invalid lane {lane}")


@dataclass(frozen=True)
class OfferResult:
    """Result of driving one legal input offer for one or more cycles."""

    tick: int
    cycles: int
    accepted: tuple[Request, ...]
    rejected: tuple[Request, ...]
    accepted_lanes: tuple[int, ...]
    rejected_lanes: tuple[int, ...]

    @property
    def accepted_any(self) -> bool:
        return bool(self.accepted)


@dataclass(frozen=True)
class CycleSnapshot:
    """Immutable pre-edge snapshot of every public DUT interface signal.

    Captured synchronously at the DriveStable phase before each rising edge.
    That phase holds the driven inputs, the combinational ready/valid/payload
    outputs and the combinational io_deqPtrMove pulses that are sampled at the
    upcoming rising edge.  Invalid output lane payload is retained in the raw
    snapshot for evidence but is not compared by the checker.
    """

    tick: int
    reset: int
    in_valid: tuple[int, int]
    in_ready: tuple[int, int]
    in_payload: tuple[Payload, Payload]
    in_credit: tuple[int, int]
    out_ready: tuple[int, int]
    out_valid: tuple[int, int]
    out_payload: tuple[Payload, Payload]
    deq_ptr_move: tuple[int, int]
    empty: int


@dataclass(frozen=True)
class CompletedTransfer:
    """One request physically consumed on an output lane at a rising edge."""

    tick: int
    lane: int
    request: Request
    payload: Payload

    def __post_init__(self) -> None:
        if self.lane not in (0, 1):
            raise LegalDomainError(f"output lane must be 0 or 1, got {self.lane!r}")
        if not isinstance(self.request, Request):
            raise TypeError("completed transfer request must be a Request")
        if not isinstance(self.payload, Payload):
            raise TypeError("completed transfer payload must be a Payload")
        if self.payload != self.request.payload:
            raise EnvironmentProtocolError(
                f"tick {self.tick} lane {self.lane} completed payload does not "
                f"match request UID {self.request.uid} payload"
            )
