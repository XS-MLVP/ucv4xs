"""Native environment controls. Mutations affect observations, never RTL inputs."""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.spec_miss_a_buffer.checker import CompletionError, StimulusError
from suites.cache.l2.testbenches.spec_miss_a_buffer.transactions import Enqueue, Offer, Payload, RemoteAccept, Reservation, RoutedCandidate, S2Allocation

pytestmark = [pytest.mark.selftest, pytest.mark.envcheck]


def candidate(uid="candidate", *, owner=1, ident=3, address=0x80000100):
    """A slice-0 load candidate from the channel-0 mapped source space."""
    payload = Payload(
        opcode=6, param=1, size=6, source=0x40 | ident, address=address,
        req_source=2, alias=0, vaddr=(address & 0xFFF) >> 6,
        need_hint=True, corrupt=False,
    )
    return Offer(uid, Enqueue(payload, True, False, Reservation(owner, ident)))


def ordinary(uid, ident, address):
    entry = candidate(uid, ident=ident, address=address).enq
    return Offer(uid, Enqueue(entry.payload, False, True, Reservation(0, 0)))


def allocation(key, address, alias, *, cancelled=False):
    return S2Allocation(
        reservation=key, address=address, alias=alias, valid=True, speculative=True,
        target_available=True, rejected=False, existing_or_merge=False, conflict_winner=True,
        wbq_blocked=False, cancelled=cancelled, wfi=False,
    )


def for_offer(offer, *, cancelled=False):
    entry = offer.enq
    slots = [None, None, None]
    slots[entry.reservation.owner] = allocation(
        entry.reservation, entry.payload.address, entry.payload.alias, cancelled=cancelled,
    )
    return tuple(slots)


def replace_cycle(transform):
    return lambda capture: replace(capture, cycle=transform(capture.cycle))


@pytest.mark.parametrize("cancelled", [False, True], ids=["grant", "cancel"])
async def test_real_uid_and_full_payload(spec_miss_a_buffer_env, cancelled):
    offer = candidate()
    n = await spec_miss_a_buffer_env.cycle(offer=offer, must_accept=True)
    assert n.accepted == offer.uid and n.delivered is None
    assert n.sample.enq == offer.enq and not any(n.sample.notice)
    assert spec_miss_a_buffer_env.status(offer.uid) == "pending"

    n1 = await spec_miss_a_buffer_env.cycle(allocations=for_offer(offer, cancelled=cancelled))
    assert n1.sample.edge == n.sample.edge + 1
    assert n1.sample.resolve[1].reservation_id == offer.enq.reservation.reservation_id
    assert n1.sample.notice == (False, not cancelled, False)
    assert n1.delivered is None
    assert n1.cancelled == (offer.uid if cancelled else None)

    if not cancelled:
        assert spec_miss_a_buffer_env.status(offer.uid) == "eligible"
        held = await spec_miss_a_buffer_env.cycle()
        assert held.sample.deq == offer.enq.payload and held.delivered is None
        delivered = await spec_miss_a_buffer_env.cycle(ready=True)
        assert delivered.sample.deq == offer.enq.payload and delivered.delivered == offer.uid
    await spec_miss_a_buffer_env.finish()
    assert spec_miss_a_buffer_env.status(offer.uid) == ("cancelled" if cancelled else "delivered")
    report = spec_miss_a_buffer_env.selftest_coverage()
    assert report["G-ADMISSION"]["samples"] > 0
    assert report["G-NOTICE"]["samples"] > 0


@pytest.mark.parametrize("field,mask", [
    ("opcode", 1), ("param", 1), ("size", 1), ("source", 0x40), ("address", 1 << 34),
    ("req_source", 1), ("alias", 2), ("vaddr", 1 << 34), ("need_hint", 1), ("corrupt", 1),
])
async def test_reject_wrong_payload_field(spec_miss_a_buffer_env, field, mask):
    offer = candidate()
    await spec_miss_a_buffer_env.cycle(offer=offer, must_accept=True)
    await spec_miss_a_buffer_env.cycle(allocations=for_offer(offer))

    def corrupt(sample):
        original = getattr(sample.deq, field)
        wrong = not original if isinstance(original, bool) else original ^ mask
        return replace(sample, deq=replace(sample.deq, **{field: wrong}))

    spec_miss_a_buffer_env.inject_capture_for_selftest(replace_cycle(corrupt))
    with pytest.raises(AssertionError, match=rf"(?s)spec_miss_a_buffer\.payload.*{field}"):
        await spec_miss_a_buffer_env.cycle(ready=True)


@pytest.mark.parametrize("field", ["reservation_id", "owner"], ids=["resolve-id", "notice-owner"])
async def test_reject_wrong_identity(spec_miss_a_buffer_env, field):
    offer = candidate()
    await spec_miss_a_buffer_env.cycle(offer=offer, must_accept=True)
    if field == "reservation_id":
        def wrong_id(sample):
            slots = list(sample.resolve)
            slots[1] = replace(slots[1], reservation_id=slots[1].reservation_id ^ 1)
            return replace(sample, resolve=tuple(slots))

        spec_miss_a_buffer_env.inject_capture_for_selftest(replace_cycle(wrong_id))
        comparison = "drive"
    else:
        spec_miss_a_buffer_env.inject_capture_for_selftest(
            replace_cycle(lambda sample: replace(sample, notice=(True, False, False)))
        )
        comparison = "notice"
    with pytest.raises(AssertionError, match=rf"spec_miss_a_buffer\.{comparison}"):
        await spec_miss_a_buffer_env.cycle(allocations=for_offer(offer))


async def test_local_and_external_decisions_on_one_edge(spec_miss_a_buffer_env):
    offer = candidate()
    n = spec_miss_a_buffer_env.next_edge
    same_channel = RoutedCandidate(
        n, Reservation(2, 7), 0, 0x80000280, 2, "modeled conflicting channel-0 accepts",
    )
    with pytest.raises(StimulusError, match="one accepted candidate per producer channel"):
        await spec_miss_a_buffer_env.cycle(offer=offer, remote_accepts=(RemoteAccept(same_channel, 0),))
    assert spec_miss_a_buffer_env.next_edge == n

    peer = RoutedCandidate(
        n, Reservation(2, 7), 1, 0x800002C0, 3,
        "modeled producer history: channel 1 accepted the distinct candidate at slice 3",
    )
    sampled = await spec_miss_a_buffer_env.cycle(offer=offer, must_accept=True, remote_accepts=(RemoteAccept(peer, 0),))
    assert sampled.accepted == offer.uid
    local = for_offer(offer)[1]
    # The S2 byte address is inside the reserved physical block.
    remote = allocation(peer.reservation, peer.address + 0x18, 0)
    combined = await spec_miss_a_buffer_env.cycle(allocations=(None, local, remote))
    assert combined.sample.resolve[2].commit
    assert tuple(slot.valid for slot in combined.sample.resolve) == (False, True, True)
    assert combined.sample.notice == (False, True, False)
    assert combined.delivered is None
    assert (await spec_miss_a_buffer_env.cycle(ready=True)).delivered == offer.uid
    await spec_miss_a_buffer_env.finish()


async def test_reject_resolution_without_routed_history(spec_miss_a_buffer_env):
    invalid = allocation(Reservation(2, 7), 0x80000280, 0)
    with pytest.raises(StimulusError, match="S2 evidence must match a prior-edge accept"):
        await spec_miss_a_buffer_env.cycle(allocations=(None, None, invalid))
    offer = candidate()
    truncated = replace(offer, enq=replace(offer.enq, payload=replace(offer.enq.payload, source=3)))
    with pytest.raises(StimulusError, match="candidate source/address"):
        await spec_miss_a_buffer_env.cycle(offer=truncated)
    with pytest.raises(StimulusError, match="ready and sustained"):
        await spec_miss_a_buffer_env.cycle(offer=offer, sustained=1)
    assert spec_miss_a_buffer_env.next_edge == 1
    assert (await spec_miss_a_buffer_env.cycle(offer=offer)).accepted == offer.uid
    with pytest.raises(StimulusError, match="UID reused"):
        await spec_miss_a_buffer_env.cycle(offer=offer, allocations=for_offer(offer))
    with pytest.raises(StimulusError, match="S2Allocation for this owner"):
        await spec_miss_a_buffer_env.cycle(allocations=(None, invalid, None))
    assert spec_miss_a_buffer_env.next_edge == 2 and spec_miss_a_buffer_env.status(offer.uid) == "pending"
    assert (await spec_miss_a_buffer_env.cycle(allocations=for_offer(offer, cancelled=True))).cancelled == offer.uid
    await spec_miss_a_buffer_env.finish()


async def test_reject_lost_response_at_timeout(spec_miss_a_buffer_env):
    offer = candidate()
    await spec_miss_a_buffer_env.cycle(offer=offer, must_accept=True)
    await spec_miss_a_buffer_env.cycle(allocations=for_offer(offer))

    def drop(sample):
        assert sample.deq_fire and sample.deq == offer.enq.payload
        return replace(sample, deq=None)

    spec_miss_a_buffer_env.inject_capture_for_selftest(replace_cycle(drop))
    with pytest.raises(CompletionError, match=r"unsettled UIDs: .*candidate.*eligible"):
        await spec_miss_a_buffer_env.finish(timeout_cycles=1)
    assert spec_miss_a_buffer_env.status(offer.uid) == "eligible"


async def test_reject_duplicate_after_actual_response(spec_miss_a_buffer_env):
    offer = candidate()
    await spec_miss_a_buffer_env.cycle(offer=offer, must_accept=True)
    await spec_miss_a_buffer_env.cycle(allocations=for_offer(offer))
    delivered = await spec_miss_a_buffer_env.cycle(ready=True)
    assert delivered.delivered == offer.uid and delivered.sample.deq == offer.enq.payload
    spec_miss_a_buffer_env.inject_capture_for_selftest(replace_cycle(lambda sample: replace(sample, deq=delivered.sample.deq)))
    with pytest.raises(AssertionError, match=r"spec_miss_a_buffer\.delivery"):
        await spec_miss_a_buffer_env.finish()


async def test_reject_zero_acceptance(spec_miss_a_buffer_env):
    offer = candidate()
    spec_miss_a_buffer_env.inject_capture_for_selftest(replace_cycle(lambda sample: replace(sample, enq_ready=False)))
    with pytest.raises(AssertionError, match=r"spec_miss_a_buffer\.acceptance"):
        await spec_miss_a_buffer_env.cycle(offer=offer, must_accept=True)


async def test_reject_accepted_candidate_without_s2(spec_miss_a_buffer_env):
    offer = candidate()
    assert (await spec_miss_a_buffer_env.cycle(offer=offer, must_accept=True)).accepted == offer.uid
    with pytest.raises(CompletionError, match=r"unsettled UIDs: .*candidate.*pending"):
        await spec_miss_a_buffer_env.finish()
    await spec_miss_a_buffer_env.cycle(allocations=for_offer(offer, cancelled=True))
    await spec_miss_a_buffer_env.finish()


async def test_reject_drive_field_error(spec_miss_a_buffer_env):
    offer = candidate()

    def wrong_ingress(sample):
        enq = replace(sample.enq, payload=replace(sample.enq.payload, source=3))
        return replace(sample, enq=enq)

    spec_miss_a_buffer_env.inject_capture_for_selftest(replace_cycle(wrong_ingress))
    with pytest.raises(AssertionError, match=r"(?s)spec_miss_a_buffer\.drive.*source"):
        await spec_miss_a_buffer_env.cycle(offer=offer, must_accept=True)


async def fill_and_offer(spec_miss_a_buffer_env, *, sustained):
    for uid, ident, address in (("first", 3, 0x80000100), ("second", 4, 0x80000200)):
        result = await spec_miss_a_buffer_env.cycle(offer=ordinary(uid, ident, address), must_accept=True)
        assert result.accepted == uid
    offered = ordinary("blocked", 5, 0x80000300)
    blocked = await spec_miss_a_buffer_env.cycle(offer=offered, sustained=sustained, must_accept=False)
    assert blocked.sample.enq == offered.enq and blocked.accepted is None
    assert spec_miss_a_buffer_env.status(offered.uid) == "offered"
    return offered


async def test_reject_changed_input_under_backpressure(spec_miss_a_buffer_env):
    offered = await fill_and_offer(spec_miss_a_buffer_env, sustained=True)
    held = await spec_miss_a_buffer_env.cycle(offer=offered, sustained=True, must_accept=False)
    assert held.sample.enq == offered.enq and held.accepted is None

    changed = Offer(offered.uid, replace(offered.enq, payload=replace(offered.enq.payload, need_hint=False)))
    with pytest.raises(AssertionError, match=r"spec_miss_a_buffer\.input_stability"):
        await spec_miss_a_buffer_env.cycle(offer=changed)
    await spec_miss_a_buffer_env.cycle(offer=offered, ready=True, sustained=True)
    assert (await spec_miss_a_buffer_env.cycle(offer=offered, ready=True, must_accept=True)).accepted == offered.uid
    await spec_miss_a_buffer_env.finish()


async def test_reject_unsettled_unaccepted_offer(spec_miss_a_buffer_env):
    offered = await fill_and_offer(spec_miss_a_buffer_env, sustained=False)
    with pytest.raises(CompletionError, match=r"unsettled UIDs: .*blocked.*offered"):
        await spec_miss_a_buffer_env.finish()
    spec_miss_a_buffer_env.withdraw(offered.uid)
    await spec_miss_a_buffer_env.finish()


async def test_reject_second_driver_claim(spec_miss_a_buffer_env):
    with pytest.raises(RuntimeError, match="drive claim conflicts"):
        spec_miss_a_buffer_env.check_competing_driver_for_selftest()
    await spec_miss_a_buffer_env.finish()


async def test_runtime_reset_discards_only_local_history(spec_miss_a_buffer_env):
    old = candidate("old")
    assert (await spec_miss_a_buffer_env.cycle(offer=old, must_accept=True)).accepted == "old"
    asserted = await spec_miss_a_buffer_env.reset()
    assert asserted.reset and not asserted.enq_valid and not any(asserted.resolve_valid)
    assert not asserted.deq_valid and not any(asserted.notice)
    assert spec_miss_a_buffer_env.status("old") == "reset-discarded"
    new = ordinary("new", 7, 0x80000300)
    assert (await spec_miss_a_buffer_env.cycle(offer=new, must_accept=True)).accepted == "new"
    assert (await spec_miss_a_buffer_env.cycle(ready=True)).delivered == "new"
    await spec_miss_a_buffer_env.finish()
