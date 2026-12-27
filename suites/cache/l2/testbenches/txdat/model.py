"""Known-bit TXDAT predictions for public-9b0eeb0a5 / DefaultConfig.

The local clauses are inferred from the supplied RTL and recorded in
docs/spec/design/txdat.md because this task has no independent protocol input.
Predictions use an immutable drive plan and prior logical state. The checker
reconciles observed N-minus A/F before committing the predicted state.

OPEN-DOMAIN-01 remains open for protocol/consumer confirmation. In particular,
the current RTL sums the four lane contributions as ordinary integers 0..4;
the historical 4->0 foldback candidate is intentionally not reproduced here.
"""

from dataclasses import dataclass, replace

from suites.cache.l2.testbenches.txdat.coverage import Dat, History, Ingress, Presented
from suites.cache.l2.testbenches.txdat.env.transactions import DrivePlan


CAPACITY = 16  # Waiting transactions, excluding the one current presentation.
POSITIONS = (0, 2)  # Public dataID for the low and high 32-byte beats.
# Identity is the immutable (epoch, UID) pair; visible txnID values may repeat.
# The logical state owns ordered waiting requests and the current beat only.
# Units: one ingress is one 64-byte block; one delivery is one 32-byte DAT beat.


@dataclass(frozen=True, slots=True)
class FifoState:
    epoch: int = 0
    waiting: tuple[Ingress, ...] = ()
    slot: Presented | None = None

    @property
    def history(self):
        return History(self.epoch, len(self.waiting), self.slot,
                       self.waiting[0] if self.waiting else None)

    def after_reset(self):
        """O-RST: clear logical presentation and waiting identities asynchronously."""
        return FifoState(epoch=self.epoch + 1)


@dataclass(frozen=True, slots=True)
class EdgePrediction:
    a: bool
    f: bool
    after: FifoState


def ready_valid(history: History, plan: DrivePlan):
    """Predict logical ingress ready and current DAT valid at the plan phase."""
    if plan.reset:
        return True, False
    return history.q < CAPACITY, history.slot is not None


def predict_edge(state: FifoState, plan: DrivePlan) -> EdgePrediction:
    """O-FIFO: derive both events and next state from prior logical state and plan.

    The plan owns the immutable request and service phase. No observed output
    participates, and accepted identity remains the source-side (epoch, UID).
    """
    if plan.reset:
        # Reset-high edges are handled once at assertion; they create no A/F.
        return EdgePrediction(False, False, state)

    ready, valid = ready_valid(state.history, plan)
    a = ready and plan.offer is not None
    f = valid and plan.ready
    waiting, slot = state.waiting, state.slot
    if slot is not None:
        if f:
            slot = replace(slot, position=POSITIONS[1]) if slot.position == POSITIONS[0] else None
    elif waiting:
        head, *tail = waiting
        waiting = tuple(tail)
        slot = Presented(state.epoch, head, True, POSITIONS[0])
    elif a:
        slot = Presented(state.epoch, plan.ingress, False, POSITIONS[0])
        return EdgePrediction(a, f, FifoState(state.epoch, waiting, slot))
    if a:
        waiting += (plan.ingress,)
    return EdgePrediction(a, f, FifoState(state.epoch, waiting, slot))


_MASKED = {(2, 0)} | {(7, resp) for resp in range(8)}
# Status.code packs (mshrTask, channel[1], txChannel[2]) as (bit 2, bit 1, bit 0).
# Lanes 1/2 use m ? t : c; lanes 3/4 use t && (c || m).
_MATCHES = ({2, 3, 5, 7}, {2, 3, 5, 7}, {3, 5, 7}, {3, 5, 7})


def format_beat(ingress, position):
    """O-FMT: format one 32-byte beat from the immutable accepted 64-byte ingress.

    ``position`` is public dataID 0 (low half) or 2 (high half). The returned
    ``dataCheck`` is one bit per byte lane, not per whole beat.
    """
    task = dict(ingress.task)
    begin = {0: 0, 2: 32}[position]
    raw = ingress.data.to_bytes(64, 'little')[begin:begin + 32]
    masked = (task['chiOpcode'], task['resp']) in _MASKED
    lanes = bytes(32) if masked else raw
    parity = sum(1 << lane for lane, byte in enumerate(lanes) if byte.bit_count() % 2 == 0)
    resp_err, poison = ((0, 0), (2, 15))[task['corrupt']]
    return Dat(tgtID=task['tgtID'], txnID=task['txnID'], homeNID=task['homeNID'],
               opcode=task['chiOpcode'] % 16, respErr=resp_err, resp=task['resp'],
               dataSource=task['fwdState'], dbID=task['dbID'], ccID=task['off'] // 16,
               dataID=position, traceTag=task['traceTag'], be=0 if masked else 0xffffffff,
               data=int.from_bytes(lanes, 'little'), dataCheck=parity, poison=poison)


def hints(q, status):
    """O-HINT: combine waiting occupancy with ordinary integer lane matches 0..4."""
    matches = sum(lane.valid and lane.code in codes
                  for lane, codes in zip(status, _MATCHES, strict=True))
    total = q + matches
    return total >= 14, total >= 16
