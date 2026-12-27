"""Immutable stimulus and expected observation at the leaf's public boundary."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal


# Design spec, public field table. Order matches the monitor snapshot.
REQUEST_FIELDS = (
    ("qos", 4), ("tgtID", 11), ("srcID", 11), ("txnID", 12),
    ("returnNID", 11), ("stashNIDValid", 1), ("returnTxnID", 12),
    ("opcode", 7), ("size", 3), ("addr", 48), ("ns", 1),
    ("likelyshared", 1), ("allowRetry", 1), ("order", 2), ("pCrdType", 4),
    ("memAttr_allocate", 1), ("memAttr_cacheable", 1), ("memAttr_device", 1),
    ("memAttr_ewa", 1), ("snpAttr", 1), ("lpIDWithPadding", 8),
    ("snoopMe", 1), ("expCompAck", 1), ("tagOp", 2), ("traceTag", 1),
    ("mpam_perfMonGroup", 1), ("mpam_partID", 9), ("mpam_mpamNS", 1),
    ("rsvdc", 4),
)


@dataclass(frozen=True)
class Request:
    """Producer UID and the complete request fields in design-table order."""

    uid: int
    fields: tuple[int, ...]

    @classmethod
    def from_mapping(cls, uid: int, fields: Mapping[str, int]) -> "Request":
        """Build a complete request from named public fields in design-table order."""
        if not isinstance(fields, Mapping):
            raise TypeError("request fields must be a mapping")
        names = {name for name, _ in REQUEST_FIELDS}
        unknown = fields.keys() - names
        missing = names - fields.keys()
        if unknown or missing:
            details = []
            if unknown:
                details.append(f"unknown fields: {sorted(unknown, key=repr)}")
            if missing:
                details.append(f"missing fields: {sorted(missing)}")
            raise ValueError("; ".join(details))
        return cls(uid, tuple(fields[name] for name, _ in REQUEST_FIELDS))

    def __post_init__(self):
        if type(self.uid) is not int or self.uid < 0:
            raise ValueError("request UID must be a nonnegative integer")
        fields = tuple(self.fields)
        if len(fields) != len(REQUEST_FIELDS):
            raise ValueError("request must contain all 29 fields")
        for (name, width), value in zip(REQUEST_FIELDS, fields, strict=True):
            if type(value) is not int or not 0 <= value < 1 << width:
                raise ValueError(f"{name} must fit {width} unsigned bits")
        object.__setattr__(self, "fields", fields)


@dataclass(frozen=True)
class CycleStimulus:
    """One rising-edge input plan. State and credit are leaf port encodings."""

    state: int = 0
    credit: bool = False
    request: Request | None = None

    def __post_init__(self):
        if type(self.state) is not int or not 0 <= self.state <= 3:
            raise ValueError("state must be a two-bit encoding")
        if type(self.credit) is not bool:
            raise ValueError("credit must be boolean")
        if self.request is not None and not isinstance(self.request, Request):
            raise TypeError("request must be a Request")


@dataclass(frozen=True)
class RequestLedger:
    """Producer-UID obligations after local reconciliation.

    ``offered`` records requests actually presented on active edges,
    ``accepted`` those meeting pre-edge ready, ``completed`` those whose
    accepted request also matched the full local flit, and ``cancelled`` held
    offers explicitly closed by reset assertion.  These are local leaf events:
    this DUT exposes no response or remote-completion channel.
    """

    offered: frozenset[int]
    accepted: frozenset[int]
    completed: frozenset[int]
    cancelled: frozenset[int]

    def __post_init__(self) -> None:
        for name in ("offered", "accepted", "completed", "cancelled"):
            values = getattr(self, name)
            if not isinstance(values, frozenset):
                raise TypeError(f"{name} must be a frozenset of UIDs")
            if any(type(uid) is not int or uid < 0 for uid in values):
                raise ValueError(f"{name} UIDs must be nonnegative integers")
        if not self.accepted <= self.offered:
            raise ValueError("accepted UIDs must have been offered")
        if not self.completed <= self.accepted:
            raise ValueError("completed UIDs must have been accepted")
        if not self.cancelled <= self.offered:
            raise ValueError("cancelled UIDs must have been offered")
        if self.cancelled & self.accepted:
            raise ValueError("an accepted UID cannot also be cancelled locally")

    @property
    def outstanding(self) -> frozenset[int]:
        """Offered UIDs not yet locally completed or cancelled."""
        return self.offered - self.completed - self.cancelled


@dataclass(frozen=True)
class WindowExpectation:
    """Caller-supplied comparison for one window.

    ready is pre-edge for a cycle and post-transition for asynchronous reset.
    flit=None skips the payload comparison in an invalid window. An integer
    compares all 162 bits, including when checking invalid-bus retention.
    """

    ready: bool
    pending: bool
    valid: bool
    flit: int | None = None

    def __post_init__(self):
        if any(type(value) is not bool for value in (self.ready, self.pending, self.valid)):
            raise ValueError("expected controls must be boolean")
        if self.flit is None:
            if self.valid:
                raise ValueError("a valid observation requires a full expected flit")
        elif type(self.flit) is not int or not 0 <= self.flit < 1 << 162:
            raise ValueError("expected flit must fit 162 unsigned bits")


@dataclass(frozen=True)
class PortSnapshot:
    """Stable pin reads. Supply all 29 valid fields in design port-table order."""

    reset: bool
    state: int
    valid: bool
    ready: bool
    lcrdv: bool
    flitpend: bool
    flitv: bool
    flit: int
    fields: tuple[int, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "fields", tuple(self.fields))
        if self.state not in range(4) or not 0 <= self.flit < 1 << 162:
            raise ValueError("state and flit must be the full two-bit and 162-bit pin reads")
        controls = (self.reset, self.valid, self.ready, self.lcrdv, self.flitpend, self.flitv)
        if any(value not in (0, 1) for value in controls):
            raise ValueError("capture binary values for all local control pins")


@dataclass(frozen=True)
class Observation:
    """One observed window, with a producer-issued request UID.

    Edge records pair a stable pre-rise read with the settled post-rise read,
    before the driver changes inputs. Capture every edge. For assert/release
    use stable reads before and after the reset transition between clock edges,
    with the last edge number. Begin with an observed reset to establish history.

    The local lifecycle stays explicit: ``offered`` is a request present on an
    active edge, ``accepted`` additionally requires pre-edge ready, and
    ``registered`` is the post-edge local flit emission.  Completion is not an
    observation property because it is recorded only after a full-flit
    comparison; ``CreditChecker`` owns that ledger.  This leaf has no response
    port, so this type intentionally makes no response claim.
    """

    phase: Literal["edge", "assert", "release"]
    edge: int
    before: PortSnapshot
    after: PortSnapshot
    request_uid: int | None = None

    def __post_init__(self) -> None:
        if self.phase not in ("edge", "assert", "release"):
            raise ValueError("phase must be edge, assert, or release")
        if type(self.edge) is not int or self.edge < 0:
            raise ValueError("edge must be a nonnegative integer")
        if not isinstance(self.before, PortSnapshot) or not isinstance(self.after, PortSnapshot):
            raise TypeError("before and after must be full PortSnapshot reads")
        if self.request_uid is not None and (
            type(self.request_uid) is not int or self.request_uid < 0
        ):
            raise ValueError("request_uid must be a nonnegative integer or None")

    @property
    def offered(self) -> bool:
        """A valid request was driven and observed on this active edge."""
        return self.phase == "edge" and not self.before.reset and self.before.valid

    @property
    def accepted(self) -> bool:
        """The observed offer met stable pre-edge ready."""
        return self.offered and self.before.ready

    @property
    def registered(self) -> bool:
        """The settled sample contains a local valid flit on this edge."""
        return self.phase == "edge" and self.after.flitv

    @property
    def send(self) -> str:
        if not self.after.flitv:
            return "none"
        if self.accepted:
            return "ordinary"
        if not self.before.valid and self.before.state == 3:
            return "empty"
        return "unexpected"

    def same_request(self, previous: "Observation") -> bool:
        return (
            self.request_uid is not None
            and self.request_uid == previous.request_uid
            and self.before.fields == previous.before.fields
        )
