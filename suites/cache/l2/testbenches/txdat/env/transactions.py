"""Immutable known-bit TXDAT drive plans for the local port contract."""

from dataclasses import dataclass, field
from enum import StrEnum

from suites.cache.l2.testbenches.txdat.coverage import Ingress, Snapshot, Status, Terminal
from .bundle import STATUS_WIDTHS, TASK_WIDTHS


# The entire retained TaskBundle, on both the RAM and empty bypass paths.
# See Queue16_TaskBundle.sv and the verification spec's local API profile.
LOCAL_REQUIRED_FIELDS = frozenset({
    'off', 'corrupt', 'tgtID', 'txnID', 'homeNID', 'dbID', 'chiOpcode', 'resp',
    'fwdState', 'traceTag',
})
IDLE = Ingress(None, tuple((name, 0) for name in TASK_WIDTHS), 0)
NO_STATUS = (Status(0, 0, 0, 0),) * 4


def _check_bits(name, value, width):
    if not isinstance(value, int) or not 0 <= value < (1 << width):
        raise ValueError(f'{name}: expected unsigned {width}-bit value, got {value!r}')


def _task_bits(task, block):
    task = tuple((name, value) for name, value in task)
    if tuple(name for name, _ in task) != tuple(TASK_WIDTHS):
        raise ValueError('ingress requires all task fields in binding order')
    for name, value in task:
        _check_bits(name, value, TASK_WIDTHS[name])
    _check_bits('block', block, 512)
    return task


def invalid_payload(block, **fields):
    """Known-bit ingress with valid low and no transaction UID."""
    unknown = fields.keys() - TASK_WIDTHS.keys()
    if unknown:
        raise ValueError(f'unknown TXDAT task fields {sorted(unknown)}')
    task = _task_bits(((name, fields.get(name, 0)) for name in TASK_WIDTHS), block)
    return Ingress(None, task, block)


@dataclass(frozen=True, slots=True)
class Offer:
    uid: str
    task: tuple[tuple[str, int], ...]
    block: int

    @classmethod
    def local(cls, uid, block, **fields):
        """Require every retained field for a local transaction, even when zero."""
        return cls._from_fields(uid, block, fields, required=LOCAL_REQUIRED_FIELDS)

    @classmethod
    def known_bits(cls, uid, block, **fields):
        """Port characterization shorthand with zero for every omitted field."""
        return cls._from_fields(uid, block, fields, required=frozenset())

    @classmethod
    def _from_fields(cls, uid, block, fields, *, required):
        unknown = fields.keys() - TASK_WIDTHS.keys()
        if unknown:
            raise ValueError(f'unknown TXDAT task fields {sorted(unknown)}')
        missing = required - fields.keys()
        if missing:
            raise ValueError(f'missing required TXDAT task fields {sorted(missing)}')
        return cls(uid, tuple((name, fields.get(name, 0)) for name in TASK_WIDTHS), block)

    def __post_init__(self):
        if not isinstance(self.uid, str) or not self.uid:
            raise ValueError('offer requires a nonempty UID')
        object.__setattr__(self, 'task', _task_bits(self.task, self.block))

    @property
    def ingress(self):
        return Ingress(self.uid, self.task, self.block)


@dataclass(frozen=True, slots=True)
class DrivePlan:
    offer: Offer | None = None
    ready: bool = False
    status: tuple[Status, Status, Status, Status] = NO_STATUS
    reset: bool = False
    inactive: Ingress | None = field(default=None, kw_only=True)
    ingress: Ingress = field(init=False)

    def __post_init__(self):
        if type(self.ready) is not bool or type(self.reset) is not bool:
            raise ValueError('ready and reset require booleans')
        if self.offer is not None and not isinstance(self.offer, Offer):
            raise ValueError('drive plan requires an Offer or None')
        if self.reset and self.offer is not None:
            raise ValueError('no new offer is permitted in reset')
        status = tuple(self.status)
        if len(status) != 4 or not all(isinstance(lane, Status) for lane in status):
            raise ValueError('four full status lanes are required')
        for lane in status:
            for field_name, value in zip(STATUS_WIDTHS, (lane.valid, lane.channel, lane.tx_channel,
                                                        lane.mshr_task), strict=True):
                _check_bits(field_name, value, STATUS_WIDTHS[field_name])
        object.__setattr__(self, 'status', status)
        ingress = self.offer.ingress if self.offer is not None else IDLE
        if self.inactive is not None:
            payload = self.inactive
            if self.offer is not None or self.reset or not isinstance(payload, Ingress) or payload.uid is not None:
                raise ValueError('inactive payload requires no offer, no reset and no UID')
            ingress = Ingress(None, _task_bits(payload.task, payload.data), payload.data)
        object.__setattr__(self, 'ingress', ingress)


class TransactionPhase(StrEnum):
    """Externally visible lifecycle states for one offered request."""

    EMITTED = 'emitted'
    OFFERED = 'offered'
    ACCEPTED = 'accepted'
    PRESENTED = 'presented'
    PARTIAL = 'partial'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'
    WITHDRAWN = 'withdrawn'


@dataclass(frozen=True, slots=True)
class TransactionTrace:
    """Immutable evidence for one UID, from API emission through resolution.

    ``emitted`` is the validated request submitted by the caller. ``offered``
    is the first actual stable snapshot carrying that request, so a failed
    drive cannot be mistaken for an observed offer. Acceptance, completion,
    cancellation and reset remain separate events and may coexist with a
    partial delivery history.
    """

    epoch: int
    uid: str
    emitted: Offer
    offered: Snapshot | None
    accepted: Snapshot | None
    sequence: int | None
    first_presentation: Snapshot | None
    deliveries: tuple[Snapshot, ...]  # Actual compared F, in order, each from N-minus.
    terminal: Terminal | None
    reset: Snapshot | None = None

    def __post_init__(self):
        if not isinstance(self.epoch, int) or self.epoch < 0:
            raise ValueError(f'epoch requires a nonnegative integer, got {self.epoch!r}')
        if not isinstance(self.uid, str) or not self.uid:
            raise ValueError('transaction trace requires a nonempty UID')
        if not isinstance(self.emitted, Offer) or self.emitted.uid != self.uid:
            raise ValueError('transaction trace emission must match its UID')
        if self.offered is not None and self.offered.ingress.uid != self.uid:
            raise ValueError('transaction trace offered snapshot must match its UID')
        if self.accepted is not None:
            if self.offered is None or self.accepted.ingress.uid != self.uid:
                raise ValueError('transaction trace acceptance requires the matching offer')
        if (self.accepted is None) != (self.sequence is None):
            raise ValueError('transaction trace sequence is defined exactly when accepted')
        if self.reset is not None and (self.terminal is None or
                                       self.terminal.reset_at != self.reset.key):
            raise ValueError('transaction trace reset must reference its terminal reset')
        positions = tuple(sample.dat.dataID if sample.dat is not None else None
                          for sample in self.deliveries)
        if positions not in ((), (0,), (0, 2)):
            raise ValueError(f'transaction trace deliveries require low then high F, got {positions!r}')
        if self.completed and positions != (0, 2):
            raise ValueError('completed transaction trace requires both ordered deliveries')

    @property
    def request(self):
        """Alias for the immutable emitted request."""
        return self.emitted

    @property
    def cancelled(self):
        """Positions cancelled by reset, empty before terminal or for withdrawal."""
        return () if self.terminal is None else self.terminal.cancelled

    @property
    def withdrawn(self):
        """Whether reset withdrew an offer before acceptance."""
        return False if self.terminal is None else self.terminal.withdrawn

    @property
    def completed(self):
        """True only after two ordered deliveries without cancellation or reset."""
        terminal = self.terminal
        return bool(terminal is not None and not terminal.withdrawn and not terminal.cancelled
                    and terminal.consumed == (0, 2) and terminal.reset_at is None)

    @property
    def completion(self):
        """The immutable N-minus high-beat snapshot for normal completion."""
        return self.deliveries[-1] if self.completed else None

    @property
    def outstanding(self):
        """Accepted positions still owed while no terminal has resolved the UID."""
        if self.accepted is None or self.terminal is not None:
            return ()
        consumed = {sample.dat.dataID for sample in self.deliveries}
        return tuple(position for position in (0, 2) if position not in consumed)

    @property
    def reset_at(self):
        """Observation key of the reset that resolved this UID, if any."""
        return None if self.reset is None else self.reset.key

    @property
    def phase(self):
        """Collapse immutable events into the current API lifecycle state."""
        if self.completed:
            return TransactionPhase.COMPLETED
        if self.terminal is not None:
            return TransactionPhase.WITHDRAWN if self.withdrawn else TransactionPhase.CANCELLED
        if self.deliveries:
            return TransactionPhase.PARTIAL
        if self.first_presentation is not None:
            return TransactionPhase.PRESENTED
        if self.accepted is not None:
            return TransactionPhase.ACCEPTED
        if self.offered is not None:
            return TransactionPhase.OFFERED
        return TransactionPhase.EMITTED
