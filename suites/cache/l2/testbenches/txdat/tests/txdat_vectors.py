"""Reusable TXDAT scenario helpers.

All expected DAT values come from the immutable accepted input through the
production O-FIFO/O-FMT oracle.  Helpers only assemble legal public-pin drive
histories and check the resulting transaction ledger; they never read DUT
internal state or derive expected output from actual DAT.
"""

from suites.cache.l2.testbenches.txdat.coverage import Status
from suites.cache.l2.testbenches.txdat.env.transactions import NO_STATUS, Offer
from suites.cache.l2.testbenches.txdat.model import format_beat


def vector(index, *, prefix='T', block=None, **fields):
    """Return a local offer with asymmetric low/high markers and reused txnID."""
    if block is None:
        block = ((0x80 + index) << 40) | 1 | ((0x40 + index) << (256 + 168)) | (1 << 511)
    header = dict(off=0x20, corrupt=0, tgtID=0x420 + index, txnID=0xB19,
                  homeNID=0x435, dbID=0x810 + index, chiOpcode=3, resp=1,
                  fwdState=5, traceTag=1)
    return Offer.local(f'{prefix}{index}', block, **(header | fields))


def beat(offer, position=0):
    """Independent O-FMT answer for the selected half."""
    return format_beat(offer.ingress, position)


def check_edge(edge, af, *, before=None, after=None, in_ready=(True, True),
               out_ready=True, offer=None, hints=None):
    """Add scenario-specific control/DAT checks to the checker's full checks."""
    assert (edge.a, edge.f) == af, edge.before.key
    for sample, dat, ready in zip((edge.before, edge.after), (before, after),
                                  in_ready, strict=True):
        assert (sample.in_ready, sample.out_ready, sample.out_valid) == (
            ready, out_ready, dat is not None), sample.key
        assert sample.dat == dat, sample.key
        assert sample.in_valid is (offer is not None), sample.key
        if offer is not None:
            assert sample.ingress == offer.ingress, sample.key
    if hints is not None:
        assert (edge.before.hints, edge.after.hints) == hints, edge.before.key


async def enqueue(txdat_env, q, *, start=0):
    """Direct-load one task, then store ``q`` more while holding the slot."""
    items = tuple(vector(i) for i in range(start, start + q + 1))
    fixed_low = beat(items[0])
    for i, item in enumerate(items):
        edge = await txdat_env.cycle(item)
        check_edge(edge, (True, False), before=fixed_low if i else None,
                   after=fixed_low, in_ready=(True, i < 16), out_ready=False,
                   offer=item)
        trace = txdat_env.transaction(item.uid)
        assert trace.accepted is edge.before and not trace.deliveries
        assert trace.terminal is None
        assert trace.first_presentation is (None if i else edge.after)
    return items


async def serve_first(txdat_env, first, *, ready=True):
    """Consume the two beats of the currently presented task."""
    low = await txdat_env.cycle(ready=True)
    check_edge(low, (False, True), before=beat(first), after=beat(first, 2),
               in_ready=(ready, ready))
    high = await txdat_env.cycle(ready=True)
    check_edge(high, (False, True), before=beat(first, 2),
               in_ready=(ready, ready))
    return low, high


async def wait_full(txdat_env, first, candidate):
    """Hold a legal candidate unchanged through two blocked full edges."""
    waits = []
    for _ in range(2):
        edge = await txdat_env.cycle(candidate)
        check_edge(edge, (False, False), before=beat(first), after=beat(first),
                   offer=candidate, in_ready=(False, False), out_ready=False,
                   hints=(3, 3))
        waits.append(edge)
    trace = txdat_env.transaction(candidate.uid)
    assert trace.offered is waits[0].before
    assert trace.accepted is None and trace.terminal is None
    return tuple(waits)


async def release_full(txdat_env, items, candidate, waits):
    """Release the full history and check the H/H+1/H+2 admission windows."""
    first, head = items[:2]
    windows = (
        ((False, True), beat(first), beat(first, 2), (False, False)),
        ((False, True), beat(first, 2), None, (False, False)),
        ((False, False), None, beat(head), (False, True)),
        ((True, True), beat(head), beat(head, 2), (True, False)),
    )
    released = []
    for offset, (af, old, new, ready) in enumerate(windows, start=1):
        edge = await txdat_env.cycle(candidate, ready=True)
        check_edge(edge, af, before=old, after=new, in_ready=ready,
                   offer=candidate)
        assert edge.tick == waits[-1].tick + 2 * offset
        assert edge.before.ingress == waits[0].before.ingress
        released.append(edge)
    trace = txdat_env.transaction(candidate.uid)
    assert trace.offered is waits[0].before
    assert trace.accepted is released[-1].before
    assert trace.first_presentation is None and not trace.deliveries
    return tuple(released)


def match_subset(mask):
    """Tuple 101 on every lane; only selected lanes assert valid."""
    return tuple(Status((mask >> i) & 1, 1, 0, 4) for i in range(4))


async def check_comb(txdat_env, status, hint, *, dat=None, in_ready=True, label=''):
    """Check a stable combinational status window without advancing the clock."""
    tick = txdat_env.clock.GetHalfTick()
    edges = len(txdat_env.checker.edges)
    sample = await txdat_env.status(status)
    assert txdat_env.clock.GetHalfTick() == tick and len(txdat_env.checker.edges) == edges, label
    assert (sample.status, sample.in_ready, sample.out_valid, sample.hints) == (
        status, in_ready, dat is not None, hint), (label, sample.key)
    assert not (sample.reset or sample.in_valid or sample.out_ready), (label, sample.key)
    assert sample.dat == dat, (label, sample.key)
    return sample


async def drain_checked(txdat_env, items, *, start=0, pending=None, seq_start=1, epoch=1):
    """Require ordered two-beat completion, the 3*U bound, and a quiet tail."""
    begin = len(txdat_env.checker.edges)
    terminals = await txdat_env.drain()
    drained = txdat_env.checker.edges[begin:]
    assert 2 <= len(drained) <= 3 * (len(items) if pending is None else pending) + 2
    for edge in drained[-2:]:
        check_edge(edge, (False, False))
    edges = txdat_env.checker.edges[start:]
    accepts = [edge.before for edge in edges if edge.a]
    fires = [(edge.previous_uid, edge.before) for edge in edges if edge.f]
    assert [sample.ingress for sample in accepts] == [item.ingress for item in items]
    assert [(uid, sample.dat) for uid, sample in fires] == [
        (item.uid, beat(item, pos)) for item in items for pos in (0, 2)]
    for i, (item, accepted) in enumerate(zip(items, accepts, strict=True)):
        trace = txdat_env.transaction(item.uid)
        low, high = fires[2 * i][1], fires[2 * i + 1][1]
        assert (trace.epoch, trace.sequence) == (epoch, seq_start + i)
        assert trace.accepted is accepted
        assert trace.first_presentation.dat == beat(item)
        assert trace.deliveries == (low, high)
        terminal = trace.terminal
        assert terminal in terminals and (terminal.uid, terminal.epoch) == (item.uid, epoch)
        assert (terminal.accepted_at, terminal.key, terminal.consumed) == (
            accepted.key, high.key, (0, 2))
        assert not (terminal.cancelled or terminal.withdrawn or terminal.reset_at)
    assert txdat_env.finish(min_accepted=seq_start + len(items) - 1) == terminals
    return terminals
