"""Seeded leaf histories constrained by the locked DefaultConfig producers.

MissQueue.scala:302–341,1316–1342,1640–1718 and SpecMissReservation.scala:28–94
supply the modeled free ranks and S2 facts. CustomL1L2Fabric.scala:137–159,
175–218 and the bound parent RTL:715–726,777–786 supply the route and packing.
Each epoch has an independent pool and distinct free blocks. The two-candidate
case uses the first two free IDs in owner order when no ordinary query reserves
a rank. Sequential candidates take the next free ID, leaving the prior ID in
use. The routed pairs below separately exercise both endpoints of the
four-bit reservation space with a specified free pool.

The tests use normal loads on modeled cacheable DRAM pages with equal physical
and virtual page offsets. The virtual addresses are within the first mapped
4 KiB page, so DCacheWrapper.scala:308–318 yields alias zero. Use the existing
NtoB read and NtoT permission histories and one prefetch policy per epoch.
The address, virtual address, hint and full source vary inside this domain.
"""

from itertools import product
from random import Random

import pytest

from suites.cache.l2.testbenches.spec_miss_a_buffer.transactions import (
    NO_RESOLVES, Enqueue, Offer, Payload, RemoteAccept, Reservation, Resolve,
    RoutedCandidate, S2Allocation, candidate_channel, candidate_slice, candidate_source,
)


DELIVERY_BUDGET = 8
QUIET_WINDOW = 3


@pytest.fixture
def sampler(request, spec_miss_a_buffer_specmiss_seed):
    print(f"{request.node.name}: Python random.Random seed={spec_miss_a_buffer_specmiss_seed}")
    return Random(spec_miss_a_buffer_specmiss_seed)


def _load(rng, page, uid, key, slice_id, *, store_only, speculative=True):
    # Bits 7:6 select the slice and producer channel, within a legal 4 KiB
    # mapping. Offset bits 5:0 are zero for the A address and added at S2.
    vaddr = (rng.randrange(16) << 8) | (slice_id << 6)
    address = (page << 12) | vaddr
    channel = candidate_channel(address)
    assert candidate_slice(channel, address) == slice_id
    payload = Payload(
        opcode=6, param=rng.choice((0, 1)), size=6,
        source=candidate_source(channel, key.reservation_id),
        address=address, req_source=2, alias=0, vaddr=vaddr >> 6,
        need_hint=not store_only, corrupt=False,
    )
    return Offer(uid, Enqueue(
        payload, speculative, not speculative, key if speculative else Reservation(0, 0),
    ))


def _pages(rng, count):
    # Model a subset of cacheable DRAM starting at the directed 0x80000000 base.
    return iter(rng.sample(range(0x80000, 0x81000), count))


async def _accept(spec_miss_a_buffer_env, offer, *, ready=False, remote_accepts=()):
    result = await spec_miss_a_buffer_env.cycle(offer=offer, ready=ready, must_accept=True,
                             remote_accepts=remote_accepts)
    assert result.sample.enq_fire and result.accepted == offer.uid
    assert result.sample.enq == offer.enq
    return result.sample.edge


async def _decide(spec_miss_a_buffer_env, accepted_edge, local, *, cancel, ready, offset,
                  remote=None, cancel_remote=False, new=None):
    allocations = [None] * 3
    expected_slots = list(NO_RESOLVES)
    expected_notice = [False] * 3
    for producer, cancelled in ((local, cancel), (remote, cancel_remote)):
        if producer is None:
            continue
        entry = producer.enq
        key = entry.reservation
        allocations[key.owner] = S2Allocation(
            reservation=key, address=entry.payload.address + offset, alias=entry.payload.alias,
            valid=True, speculative=True, target_available=True, rejected=False,
            existing_or_merge=False, conflict_winner=True, wbq_blocked=False,
            cancelled=cancelled, wfi=False,
        )
        expected_slots[key.owner] = Resolve(True, key.reservation_id, not cancelled)
        expected_notice[key.owner] = producer is local and not cancelled

    result = await spec_miss_a_buffer_env.cycle(
        allocations=allocations, ready=ready, offer=new, sustained=new is not None,
    )
    assert result.sample.edge == accepted_edge + 1
    assert result.sample.resolve == tuple(expected_slots)
    assert result.sample.notice == tuple(expected_notice)
    assert result.cancelled == (local.uid if cancel else None)
    return result


async def _hold_target(spec_miss_a_buffer_env, cycles):
    for _ in range(cycles):
        result = await spec_miss_a_buffer_env.cycle(ready=False)
        assert not result.sample.deq_fire and result.delivered is None


async def _settle(spec_miss_a_buffer_env, *, granted, cancelled=()):
    # Retire only through real target fire, including any earlier fire on the
    # decision edge. The environment compares all ten fields on every valid
    # sample and rejects any stale, wrong, remote or duplicate output.
    for _ in range(DELIVERY_BUDGET):
        if all(spec_miss_a_buffer_env.status(offer.uid) == "delivered" for offer in granted):
            break
        await spec_miss_a_buffer_env.cycle(ready=True)
    for offer in granted:
        assert spec_miss_a_buffer_env.status(offer.uid) == "delivered", offer.uid
    for _ in range(QUIET_WINDOW):
        result = await spec_miss_a_buffer_env.cycle(ready=True)
        assert result.sample.deq is None and result.delivered is None
    for offer in cancelled:
        assert spec_miss_a_buffer_env.status(offer.uid) == "cancelled", offer.uid


@pytest.mark.random
@pytest.mark.parametrize('spec_miss_a_buffer_env', [0, 1], indirect=True, ids=["slice-0", "slice-1"])
@pytest.mark.scenario(
    "S-CANDIDATE-ACCEPT", "S-WINNER", "S-CANDIDATE-PAYLOAD", "S-PRODUCER-RESOLVE",
    "S-RESOLVE", "S-CROSS-SLICE", "S-COMMIT-BACKPRESSURE", "S-COMMIT-NOTIFY",
)
async def test_seeded_local_and_remote_decisions(spec_miss_a_buffer_env, sampler, request):
    local_slice = request.node.callspec.params['spec_miss_a_buffer_env']
    choices = list(product((False, True), repeat=3)) * 2
    sampler.shuffle(choices)
    pages = _pages(sampler, 2 * len(choices))
    for epoch, (cancel, cancel_remote, ready) in enumerate(choices):
        await spec_miss_a_buffer_env.reset()
        owners = sorted(sampler.sample(range(3), 2))
        ids = sorted(sampler.sample(range(1, 15), 2))
        keys = [Reservation(owner, ident) for owner, ident in zip(owners, ids)]
        sampler.shuffle(keys)
        local_key, remote_key = keys
        remote_slice = (1 - local_slice) + 2 * sampler.randrange(2)
        store_only = bool(sampler.randrange(2))
        local = _load(sampler, next(pages), f"local-{epoch}", local_key, local_slice,
                      store_only=store_only)
        remote = _load(sampler, next(pages), f"remote-{epoch}", remote_key, remote_slice,
                       store_only=store_only)
        peer = RemoteAccept(RoutedCandidate(
            spec_miss_a_buffer_env.next_edge, remote_key, candidate_channel(remote.enq.payload.address),
            remote.enq.payload.address, remote_slice,
            "Modeled other-channel fire at N from the same pool of distinct free ranks",
        ), remote.enq.payload.alias)
        edge = await _accept(spec_miss_a_buffer_env, local, ready=ready, remote_accepts=(peer,))
        result = await _decide(
            spec_miss_a_buffer_env, edge, local, cancel=cancel, ready=ready, offset=sampler.randrange(64),
            remote=remote, cancel_remote=cancel_remote,
        )
        if cancel:
            assert result.sample.deq is None
            await _settle(spec_miss_a_buffer_env, granted=(), cancelled=(local,))
        else:
            if not ready:
                assert not result.sample.deq_fire and spec_miss_a_buffer_env.status(local.uid) == "eligible"
                await _hold_target(spec_miss_a_buffer_env, sampler.randint(1, 6))
            await _settle(spec_miss_a_buffer_env, granted=(local,))

    print(f"slice {local_slice}: {len(choices)} checked local/remote/ready histories")
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=QUIET_WINDOW)


@pytest.mark.random
@pytest.mark.scenario("S-IDENTITY")
async def test_seeded_identity_in_independent_histories(spec_miss_a_buffer_env, sampler):
    pages = _pages(sampler, 16)
    for pair, ident in enumerate(sampler.sample(range(1, 15), 8)):
        for owner in sampler.sample(range(3), 2):
            # Start each history with a new modeled pool where this ID is the
            # first free rank, and isolate it from the prior leaf generation.
            await spec_miss_a_buffer_env.reset()
            local = _load(sampler, next(pages), f"pair-{pair}-owner-{owner}",
                          Reservation(owner, ident), 0, store_only=bool(sampler.randrange(2)))
            edge = await _accept(spec_miss_a_buffer_env, local)
            await _decide(spec_miss_a_buffer_env, edge, local, cancel=False, ready=False, offset=sampler.randrange(64))
            await _hold_target(spec_miss_a_buffer_env, sampler.randint(1, 6))
            await _settle(spec_miss_a_buffer_env, granted=(local,))

    print("checked 8 same-number/different-owner pairs in 16 separate histories")
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=QUIET_WINDOW)


@pytest.mark.random
@pytest.mark.scenario("S-COMPACT", "S-RESOLVE", "S-HEAD")
async def test_seeded_tail_decision_and_same_edge_ingress(spec_miss_a_buffer_env, sampler):
    choices = list(product((False, True), repeat=3))
    sampler.shuffle(choices)
    pages = _pages(sampler, 2 * len(choices))
    old_fires = 0
    new_accepts = 0
    for epoch, (has_tail, cancel, ready) in enumerate(choices):
        await spec_miss_a_buffer_env.reset()
        owners = sampler.sample(range(3), 2)
        ids = sorted(sampler.sample(range(1, 15), 2))
        store_only = bool(sampler.randrange(2))
        head = _load(sampler, next(pages), f"head-{epoch}", Reservation(owners[0], ids[0]), 0,
                     store_only=store_only)
        incoming = _load(sampler, next(pages), f"next-{epoch}", Reservation(owners[1], ids[1]), 0,
                         store_only=store_only, speculative=has_tail)
        edge = await _accept(spec_miss_a_buffer_env, head)
        if has_tail:
            await _decide(spec_miss_a_buffer_env, edge, head, cancel=False, ready=False, offset=sampler.randrange(64))
            await _hold_target(spec_miss_a_buffer_env, sampler.randint(1, 6))
            edge = await _accept(spec_miss_a_buffer_env, incoming)
            result = await _decide(
                spec_miss_a_buffer_env, edge, incoming, cancel=cancel, ready=ready, offset=sampler.randrange(64),
            )
            old_fires += result.delivered == head.uid
            await _settle(spec_miss_a_buffer_env, granted=(head,) if cancel else (head, incoming),
                          cancelled=(incoming,) if cancel else ())
        else:
            result = await _decide(
                spec_miss_a_buffer_env, edge, head, cancel=cancel, ready=ready, offset=sampler.randrange(64),
                new=incoming,
            )
            if cancel:
                assert result.sample.deq is None
            else:
                old_fires += result.delivered == head.uid
            new_accepts += result.accepted == incoming.uid
            if result.accepted is None:
                await _resume(spec_miss_a_buffer_env, incoming)
            await _settle(spec_miss_a_buffer_env, granted=(incoming,) if cancel else (head, incoming),
                          cancelled=(head,) if cancel else ())

    print(f"{len(choices)} histories: decision-edge old fires={old_fires}; "
          f"decision-edge new ordinary accepts={new_accepts}")
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=QUIET_WINDOW)


async def _resume(spec_miss_a_buffer_env, offer):
    for _ in range(DELIVERY_BUDGET):
        if (await spec_miss_a_buffer_env.cycle(offer=offer, ready=True, sustained=True)).accepted == offer.uid:
            return
    pytest.fail(f"{offer.uid}: sustained input did not accept within the test budget")


@pytest.mark.random
@pytest.mark.scenario("S-ENQUEUE", "S-INPUT-STABILITY")
async def test_seeded_sustained_input_after_two_accepts(spec_miss_a_buffer_env, sampler):
    pages = _pages(sampler, 18)
    stalls = 0
    release_fires = 0
    for epoch in range(6):
        await spec_miss_a_buffer_env.reset()
        ids = sorted(sampler.sample(range(1, 15), 3))
        store_only = bool(sampler.randrange(2))
        offers = tuple(
            _load(sampler, next(pages), f"offer-{epoch}-{index}", Reservation(0, ident), 0,
                  store_only=store_only, speculative=False)
            for index, ident in enumerate(ids)
        )
        for offer in offers[:2]:
            await _accept(spec_miss_a_buffer_env, offer)
        held = offers[2]
        for _ in range(sampler.randint(2, 6)):
            result = await spec_miss_a_buffer_env.cycle(offer=held, sustained=True)
            assert result.sample.enq.payload == held.enq.payload
            assert not result.sample.deq_fire
            if result.accepted == held.uid:
                break
            stalls += 1
        else:
            result = await spec_miss_a_buffer_env.cycle(offer=held, ready=True, sustained=True)
            release_fires += result.sample.deq_fire
            if result.accepted is None:
                await _resume(spec_miss_a_buffer_env, held)
        await _settle(spec_miss_a_buffer_env, granted=offers)

    print(f"6 sustained histories: stopped ingress stalls={stalls}; "
          f"old fires on the first ready edge={release_fires}")
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=QUIET_WINDOW)


def _mapped_offer(slice_id, page, line, ident, *, owner=None, grow, full_write=False, source_kind=2):
    """Build a request from a mapped block and an independently allocated MSHR.

    The page is in the same modeled DRAM region as _pages. The byte virtual
    address is in page zero, so both index modes give alias zero. The ordinary
    request follows MissQueue.scala:302–341 with store-only policy disabled.
    A candidate uses the same block mapping and the winner metadata instead.
    """
    offset = (line << 8) | (slice_id << 6)
    address = (page << 12) | offset
    channel = candidate_channel(address)
    assert candidate_slice(channel, address) == slice_id
    payload = Payload(
        opcode=7 if full_write else 6, param=grow, size=6,
        source=candidate_source(channel, ident), address=address,
        req_source=source_kind, alias=0, vaddr=offset >> 6,
        need_hint=True, corrupt=False,
    )
    key = Reservation(owner, ident) if owner is not None else Reservation(0, 0)
    return Offer(f"page-{page:x}", Enqueue(payload, owner is not None, owner is None, key))


@pytest.mark.random
@pytest.mark.idle_startup
@pytest.mark.parametrize('spec_miss_a_buffer_env', range(4), indirect=True, ids=[f"slice-{s}" for s in range(4)])
@pytest.mark.scenario(
    "S-CANDIDATE-ACCEPT", "S-CANDIDATE-PAYLOAD", "S-WINNER", "S-PRODUCER-RESOLVE",
    "S-RESOLVE", "S-COMMIT-NOTIFY", "S-COMMIT-BACKPRESSURE", "S-HEAD", "S-COMPACT",
)
async def test_routed_payload_pairs(spec_miss_a_buffer_env, sampler, request):
    """Keep a head stalled while changing the next accepted payload.

    Each independent epoch starts with just the indicated MSHRs free, no
    outstanding query, and no block conflicts. The first assignment consumes
    the lowest free rank. In the candidate pair its S2 succeeds before the
    second request, leaving only the higher rank. The ordinary pairs model
    separate primary misses, one at a time. No MSHR is recycled in an epoch.
    """
    slice_id = request.node.callspec.params['spec_miss_a_buffer_env']
    owners = sampler.sample(range(3), 2)
    # Two cold loads, then ordinary primary misses. A full-block store takes
    # AcquirePerm, a cold AMO needs NtoT, and a partial store starting with
    # shared permission needs BtoT. BusKeyField.scala:24–32 gives 2, 3 and 4.
    pairs = (
        (
            _mapped_offer(slice_id, 0x80000, 0, 0, owner=owners[0], grow=0),
            _mapped_offer(slice_id, 0x80fff, 15, 15, owner=owners[1], grow=1),
        ),
        (
            _mapped_offer(slice_id, 0x80ffe, 15, 0, grow=1, full_write=True, source_kind=3),
            _mapped_offer(slice_id, 0x80001, 0, 1, grow=1, source_kind=4),
        ),
        (
            _mapped_offer(slice_id, 0x80002, 0, 2, grow=1, source_kind=4),
            _mapped_offer(slice_id, 0x80ffd, 15, 3, grow=1, full_write=True, source_kind=3),
        ),
        (
            _mapped_offer(slice_id, 0x80ffc, 15, 4, grow=2, source_kind=3),
            _mapped_offer(slice_id, 0x80003, 0, 5, grow=2, source_kind=3),
        ),
        (
            _mapped_offer(slice_id, 0x80004, 0, 6, grow=0),
            _mapped_offer(slice_id, 0x80ffb, 15, 7, grow=0),
        ),
    )
    # An unmerged read prefetch may use the last MSHR under the default
    # prefetch limit (MissQueue.scala:918–925, 1903). Its source kind is 6.
    prefetch = _mapped_offer(slice_id, 0x80ffa, 15, 15, grow=0, source_kind=6)
    load = _mapped_offer(slice_id, 0x80005, 0, 14, grow=0)
    for head, tail in (*pairs, (load, prefetch)):
        await spec_miss_a_buffer_env.reset()
        for offer in (head, tail):
            edge = await _accept(spec_miss_a_buffer_env, offer)
            if offer.enq.speculative:
                result = await _decide(spec_miss_a_buffer_env, edge, offer, cancel=False, ready=False,
                                       offset=sampler.randrange(64))
                assert result.delivered is None
            assert spec_miss_a_buffer_env.status(offer.uid) == "eligible"
        await _hold_target(spec_miss_a_buffer_env, 1)
        await _settle(spec_miss_a_buffer_env, granted=(head, tail))

    # A single available MSHR makes either endpoint the first free rank.
    # The physical mapping and owner are identical in the grant/cancel pair.
    for ident, cancel in product((15, 0), (False, True)):
        await spec_miss_a_buffer_env.reset()
        request_data = _mapped_offer(slice_id, 0x80006, 4, ident, owner=owners[0], grow=0)
        offer = Offer(f"endpoint-{ident}-cancel-{cancel}", request_data.enq)
        edge = await _accept(spec_miss_a_buffer_env, offer)
        result = await _decide(spec_miss_a_buffer_env, edge, offer, cancel=cancel, ready=True, offset=63)
        if cancel:
            assert result.sample.deq is None
            await _settle(spec_miss_a_buffer_env, granted=(), cancelled=(offer,))
        else:
            await _settle(spec_miss_a_buffer_env, granted=(offer,))
    await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=QUIET_WINDOW)
