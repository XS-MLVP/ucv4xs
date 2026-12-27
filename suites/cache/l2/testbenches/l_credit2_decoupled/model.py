"""Independent input-history model for the LCredit2Decoupled leaf.

The verification specification records these rules as inferred from the
current leaf and keeps their external protocol basis open.  This model is an
independent integer/FIFO calculation over caller-supplied history; it never
reads DUT output or internal state to produce an expectation.
"""

from dataclasses import dataclass

from suites.cache.l2.testbenches.l_credit2_decoupled.transactions import Flit


CAPACITY = 4


@dataclass(frozen=True, order=True)
class UID:
    epoch: int
    ordinal: int


@dataclass(frozen=True)
class Offer:
    uid: UID
    flit: Flit
    no_credit_probe: bool = False


@dataclass(frozen=True)
class Prediction:
    credits: int
    queue: tuple[Offer, ...]
    issued: bool
    accepted: Offer | None = None
    removed: Offer | None = None

    @property
    def head(self) -> Offer | None:
        return self.queue[0] if self.queue else None


class ResourceModel:
    """Count unused credits and a logical FIFO of offered identities."""

    def __init__(self):
        self.epoch = 0
        self.state = Prediction(0, (), False)
        self._ordinal = 0

    def offer(self, flit: Flit, *, probe: bool) -> Offer:
        if probe != (self.state.credits == 0):
            raise ValueError("flit needs a previously issued credit or an explicit zero-credit probe")
        self._ordinal += 1
        return Offer(UID(self.epoch, self._ordinal), flit, probe)

    def predict(self, offer: Offer | None, *, ready: bool, link_state: int) -> Prediction:
        current = self.state
        vacancies = CAPACITY - len(current.queue) - current.credits
        issued = link_state == 2 and vacancies > 0
        accepted = offer if current.credits else None
        head = current.head
        removed = head if head is not None and (ready or head.flit.opcode == 0) else None
        waiting = current.queue[1:] if removed is not None else current.queue
        if accepted is not None:
            waiting += (accepted,)
        return Prediction(
            current.credits + int(issued) - int(accepted is not None),
            waiting,
            issued,
            accepted,
            removed,
        )

    def reset(self) -> None:
        self.epoch += 1
        self._ordinal = 0
        self.state = Prediction(0, (), False)
