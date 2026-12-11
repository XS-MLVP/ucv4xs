"""Properties of a bounded, already observed transaction window."""

from ..checker import CheckFailure
from .ledger import cov


def require_window(trace, tail, *, target_uid, budget):
    """Return measured UIDs or reject incorrect identity, isolation or timing.

    ``target_uid=None`` means the target was required to deliver nothing.
    The caller separately checks that both real ledgers settled at finish.
    """
    s, p = trace.target, trace.after
    if s.uid != target_uid or s.accept != (target_uid is not None) or s.consume != s.accept:
        raise CheckFailure("completion_uid", s)
    edge = s.edge_input
    if s.half_tick is None or not ((edge and p is not None and p.phase is cov.Phase.E_PLUS
             and p.half_tick == s.half_tick + 1) or
            (not edge and p is not None and s.phase is cov.Phase.COMB
             and p.phase is cov.Phase.NO_EDGE and p.half_tick == s.half_tick)):
        raise CheckFailure("completion_window", s, detail="no measured target phase pair")
    if p.accept or p.consume or p.uid is not None:
        raise CheckFailure("completion_window", p, detail="delivery outside E-")
    if type(budget) is not int or not 1 <= budget <= 12 or len(tail) != 2:
        raise CheckFailure("completion_window", s, detail="invalid budget or tail length")
    reads = trace.readbacks
    if len({r.slot for r in reads}) != len(reads) or any(r.slot not in cov.SLOTS for r in reads):
        raise CheckFailure("completion_window", s, detail="readbacks must select distinct named slots")
    if len(reads) + 2 + edge > budget or s.half_tick is None:
        raise CheckFailure("completion_window", s, detail="outside target budget")
    for index, snap in enumerate((*reads, *tail), 1):
        if ((snap.epoch, snap.edge, snap.half_tick) !=
                (p.epoch, s.edge + index, s.half_tick + 2 * (index - int(not edge)))
                or snap.raw or snap.reset and reads):
            raise CheckFailure("completion_window", snap, detail="not contiguous isolated tail/readbacks")
    for snap in reads:
        if (snap.phase is not cov.Phase.READBACK or not snap.delivered or snap.reset or
                snap.a.size != 3 or snap.a.mask != 0xff):
            raise CheckFailure("completion_window", snap, detail="not an isolated delivered word Get")
    for snap in tail:
        if (snap.phase is not cov.Phase.E_MINUS or snap.reset != p.reset or snap.a.valid or snap.d.valid
                or snap.d.ready or snap.a.ready or snap.accept or snap.consume or snap.request is not None):
            raise CheckFailure("completion_window", snap, detail="tail is not a checked silent edge")
    uids = ((s.uid,) if target_uid is not None else ()) + tuple(r.uid for r in reads)
    if len(set(uids)) != len(uids):
        raise CheckFailure("completion_uid", s, detail="reused delivery")
    return uids
