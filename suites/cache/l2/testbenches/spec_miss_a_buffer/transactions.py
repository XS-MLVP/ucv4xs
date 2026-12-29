"""Immutable SpecMissABuffer transactions and interface observations."""

from dataclasses import dataclass


PAYLOAD_WIDTHS = {
    "opcode": 4, "param": 3, "size": 3, "source": 8, "address": 48,
    "req_source": 5, "alias": 2, "vaddr": 44, "need_hint": 1, "corrupt": 1,
}


def _uint(name, value, width):
    if type(value) is not int:
        raise TypeError(f"{name} must be an integer")
    if not 0 <= value < (1 << width):
        raise ValueError(f"{name} must fit an unsigned {width}-bit field")


def _boolean(name, value):
    if type(value) is not bool:
        raise TypeError(f"{name} must be a boolean")


def candidate_source(channel, reservation_id):
    """Encode the eight-bit candidate source in the locked parent fabric."""
    return (0x40 if channel == 0 else 0) | reservation_id


def candidate_channel(address):
    """Select the DCache channel by block address in the dual-channel history."""
    return (address >> 6) & 1


def candidate_slice(channel, address):
    """Select the parent output for a candidate on the given DCache channel."""
    return channel + 2 * ((address >> 7) & 1)


@dataclass(frozen=True)
class Payload:
    opcode: int
    param: int
    size: int
    source: int
    address: int
    req_source: int
    alias: int
    vaddr: int
    need_hint: bool
    corrupt: bool

    def __post_init__(self):
        for field, width in PAYLOAD_WIDTHS.items():
            value = getattr(self, field)
            if width == 1:
                _boolean(field, value)
            else:
                _uint(field, value, width)

    def check_candidate_encoding(self):
        if (self.opcode != 6 or self.param not in (0, 1, 2) or self.size != 6
                or self.address % 64 or self.req_source != 2 or self.corrupt):
            raise ValueError("offer is outside the locked candidate payload domain")


@dataclass(frozen=True)
class Reservation:
    owner: int
    reservation_id: int

    def __post_init__(self):
        _uint("owner", self.owner, 2)
        _uint("reservation_id", self.reservation_id, 4)


@dataclass(frozen=True)
class Enqueue:
    payload: Payload
    speculative: bool
    committed: bool
    reservation: Reservation

    def __post_init__(self):
        if not isinstance(self.payload, Payload) or not isinstance(self.reservation, Reservation):
            raise TypeError("enqueue requires a complete Payload and Reservation")
        _boolean("speculative", self.speculative)
        _boolean("committed", self.committed)


@dataclass(frozen=True)
class Resolve:
    valid: bool
    reservation_id: int
    commit: bool

    def __post_init__(self):
        _boolean("resolve.valid", self.valid)
        _uint("resolve.reservation_id", self.reservation_id, 4)
        _boolean("resolve.commit", self.commit)


@dataclass(frozen=True)
class CycleSample:
    """Monitor capture after settling and before a normal rising edge.

    None for enq/deq corresponds to valid low. The capture reads both ready
    signals, all valid payload fields and every resolve/notification slot.
    Resolve bits are retained when valid is low for the invalid-data contrast.
    """

    edge: int
    enq: Enqueue | None
    enq_ready: bool
    resolve: tuple[Resolve, Resolve, Resolve]
    notice: tuple[bool, bool, bool]
    deq: Payload | None
    deq_ready: bool

    @property
    def enq_fire(self):
        return self.enq is not None and self.enq_ready

    @property
    def deq_fire(self):
        return self.deq is not None and self.deq_ready


@dataclass(frozen=True)
class Accepted:
    """Copy of the enq at an observed real accept, ordered by rising edge."""

    edge: int
    enq: Enqueue

    @classmethod
    def from_sample(cls, sample: CycleSample):
        if not sample.enq_fire:
            raise ValueError("local accepted history requires an observed enqueue handshake")
        return cls(sample.edge, sample.enq)


@dataclass(frozen=True)
class RoutedCandidate:
    """Independent producer-side evidence for a routed candidate at N.

    The evidence identifies the accepted remote producer transaction or the
    unaccepted local producer attempt, with channel/ID allocation and block
    route validated by the caller. A modeled upstream event on a leaf-only
    test remains a model event in its evidence source.
    """

    edge: int
    reservation: Reservation
    channel: int
    address: int
    slice_id: int
    evidence: str

    def has_bound_route(self):
        return (
            type(self.edge) is int and self.edge > 0
            and isinstance(self.evidence, str) and bool(self.evidence.strip())
            and isinstance(self.reservation, Reservation) and self.reservation.owner < 3
            and type(self.address) is int and 0 <= self.address < (1 << 48)
            and self.address % 64 == 0
            and type(self.channel) is int and self.channel == candidate_channel(self.address)
            and type(self.slice_id) is int
            and self.slice_id == candidate_slice(self.channel, self.address)
        )


@dataclass(frozen=True)
class ResetSample:
    """Settled reset assertion recorded between edges with isolated inputs."""

    reset: bool
    enq_valid: bool
    enq_ready: bool
    deq_valid: bool
    deq_ready: bool
    resolve_valid: tuple[bool, bool, bool]
    notice: tuple[bool, bool, bool]


@dataclass(frozen=True)
class Offer:
    """A producer-labelled leaf offer, with a test UID distinct from both IDs."""

    uid: str
    enq: Enqueue

    def __post_init__(self):
        if not isinstance(self.uid, str) or not self.uid.strip():
            raise ValueError("an offer requires a nonempty transaction UID")
        if not isinstance(self.enq, Enqueue):
            raise TypeError("offer requires a complete Enqueue")
        entry = self.enq
        key = entry.reservation
        if entry.speculative == entry.committed:
            raise ValueError("producer requires complementary speculative and committed flags")
        if entry.speculative:
            if key.owner >= 3:
                raise ValueError("a candidate winner requires owner 0, 1 or 2")
            entry.payload.check_candidate_encoding()
        elif key != Reservation(0, 0):
            raise ValueError("ordinary ingress requires the no-winner owner and ID")


@dataclass(frozen=True)
class S2Allocation:
    """Independent producer facts for the next edge after candidate.fire.

    Fields follow MissQueue.scala:1640–1669 and the registered key in
    SpecMissReservation.scala:102–130. A missed or cancelled allocation still
    produces a valid cancellation for the original accepted reservation.
    """

    reservation: Reservation
    address: int
    alias: int
    valid: bool
    speculative: bool
    target_available: bool
    rejected: bool
    existing_or_merge: bool
    conflict_winner: bool
    wbq_blocked: bool
    cancelled: bool
    wfi: bool

    def __post_init__(self):
        if not isinstance(self.reservation, Reservation) or self.reservation.owner >= 3:
            raise ValueError("S2 allocation requires a reservation key for owner 0, 1 or 2")
        _uint("S2 address", self.address, 48)
        _uint("S2 alias", self.alias, 2)
        for field in (
            "valid", "speculative", "target_available", "rejected", "existing_or_merge",
            "conflict_winner", "wbq_blocked", "cancelled", "wfi",
        ):
            _boolean(f"S2 {field}", getattr(self, field))

    def authorizes(self, key: Reservation, address: int, alias: int) -> bool:
        return (
            self.reservation == key and self.address >> 6 == address >> 6 and self.alias == alias
            and self.valid and self.speculative and self.target_available
            and not self.rejected and not self.existing_or_merge and self.conflict_winner
            and not self.wbq_blocked and not self.cancelled and not self.wfi
        )


@dataclass(frozen=True)
class RemoteAccept:
    """Explicit other-slice producer history, from outside this leaf monitor."""

    route: RoutedCandidate
    alias: int

    def __post_init__(self):
        if not isinstance(self.route, RoutedCandidate):
            raise TypeError("remote accept requires an external RoutedCandidate")
        _uint("remote alias", self.alias, 2)


@dataclass(frozen=True)
class EdgeResult:
    """The edge snapshot and the UIDs observed accepting or delivering there."""

    sample: CycleSample
    accepted: str | None
    delivered: str | None
    cancelled: str | None


NO_RESOLVES = (Resolve(False, 0, False),) * 3
NO_ALLOCATIONS = (None,) * 3


@dataclass(frozen=True)
class Drive:
    offer: Offer | None
    resolve: tuple[Resolve, Resolve, Resolve]
    ready: bool
    reset: bool = False
