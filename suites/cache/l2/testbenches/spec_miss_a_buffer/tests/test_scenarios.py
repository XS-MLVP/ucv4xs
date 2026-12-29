"""Directed transaction templates for the remaining verification matrix cells.

Use the native env fixture and the semantic Offer, Enqueue, S2Allocation and
RoutedCandidate API. N is the sampled ingress fire. In the normal domain every
accepted candidate has exactly one decision at N+1 in its owner slot. Observe
all three Resolve and notice slots together with both handshakes. Compare every
valid egress payload against a fixed producer-side expectation, including when
ready is low. Only target fire retires an eligible UID. Use env.finish with a
bounded drain and a positive quiet window after accounting for every accepted,
cancelled or withdrawn UID. These budgets do not define OPEN-WAIT-01.

The fixed load from the API tests comes from MissQueue.scala:302–341, 1700–1708
and CustomL1L2Fabric.scala:137–159. Additional ordinary load offers can retain
that AcquireBlock permission history at distinct slice-0 blocks 0x80000200 and
0x80000300 with distinct free MSHRs 4 and 5 and byte virtual addresses 0x200 and
0x300. Their source values are 0x44 and 0x45, and their block vaddrs are 8 and
12. Reserve separate free IDs and nonconflicting blocks for live requests.
S2Allocation supplies independent S2 facts. For an exact new assignment use
a valid speculative request with a matching key, block and alias, an available
target and first place in its conflict group. Exclude rejection, an existing
block or merge, WBQ block, cancel and WFI. Flip cancel for the paired valid
cancellation.

test_basic_api.py supplies the existing fixed-load, authorized-and-stopped,
cancelled-head and simultaneous local/remote controls. The templates below add
distinguishable histories to those controls. Integration, exact leaf timing
and diagnostic-only histories keep their dispositions in the verification spec.
"""

import pytest


from suites.cache.l2.testbenches.spec_miss_a_buffer.transactions import (
    NO_RESOLVES, Enqueue, Offer, Payload, RemoteAccept, Reservation,
    Resolve, RoutedCandidate, S2Allocation,
)

# Fixed producer vectors from the histories above. The alternate read has
# NtoB and store-only prefetch policy. Low virtual addresses give alias zero.
LOAD = Payload(6, 1, 6, 0x43, 0x80000100, 2, 0, 4, True, False)
OLDER = Payload(6, 1, 6, 0x44, 0x80000200, 2, 0, 8, True, False)
THIRD = Payload(6, 1, 6, 0x45, 0x80000300, 2, 0, 12, True, False)
READ = Payload(6, 0, 6, 0x45, 0x80000200, 2, 0, 8, False, False)
ZERO = (False, False, False)


def ordinary(uid, payload):
    return Offer(uid, Enqueue(payload, False, True, Reservation(0, 0)))


def candidate(uid, owner=1, payload=LOAD):
    return Offer(uid, Enqueue(payload, True, False, Reservation(owner, payload.source & 15)))


def slots(owner, value, default=None):
    return tuple(value if lane == owner else default for lane in range(3))


async def accept(spec_miss_a_buffer_env, offer, **history):
    result = await spec_miss_a_buffer_env.cycle(offer=offer, must_accept=True, **history)
    assert result.sample.enq_fire and result.accepted == offer.uid
    assert result.sample.enq == offer.enq
    assert result.sample.resolve == NO_RESOLVES and result.sample.notice == ZERO
    assert spec_miss_a_buffer_env.status(offer.uid) == ("pending" if offer.enq.speculative else "eligible")
    return result.sample.edge


async def decide(spec_miss_a_buffer_env, edge, offer, *, cancel=False, ready=False, new=None,
                 remote=None, inactive=NO_RESOLVES):
    entry = offer.enq
    key = entry.reservation
    allocation = S2Allocation(
        reservation=key, address=entry.payload.address, alias=entry.payload.alias,
        valid=True, speculative=True, target_available=True, rejected=False,
        existing_or_merge=False, conflict_winner=True, wbq_blocked=False,
        cancelled=cancel, wfi=False,
    )
    result = await spec_miss_a_buffer_env.cycle(
        ready=ready, offer=new, must_accept=True if new else None,
        allocations=slots(key.owner, allocation), inactive=inactive,
    )
    expected = list(inactive)
    expected[key.owner] = Resolve(True, key.reservation_id, not cancel)
    assert result.sample.edge == edge + 1
    assert result.sample.resolve == tuple(expected)
    assert result.sample.notice == (ZERO if cancel or remote else slots(key.owner, True, False))
    assert result.cancelled == (offer.uid if cancel else None)
    assert result.sample.deq_ready == ready
    if new:
        assert result.sample.enq_fire and result.sample.enq == new.enq
        assert result.accepted == new.uid
    return result


async def drain(spec_miss_a_buffer_env, *offers, finish=True):
    # CycleChecker compares even the first valid stalled sample. Only an
    # observed fire discharges a UID, including fires before this helper.
    pending = {o.uid: o.enq.payload for o in offers if spec_miss_a_buffer_env.status(o.uid) != "delivered"}
    for _ in range(8):
        if not pending:
            break
        result = await spec_miss_a_buffer_env.cycle(ready=True)
        assert result.sample.notice == ZERO and result.sample.resolve == NO_RESOLVES
        if result.sample.deq is not None:
            assert result.sample.deq_fire and result.delivered in pending
            assert result.sample.deq == pending.pop(result.delivered)
    assert not pending
    assert all(spec_miss_a_buffer_env.status(o.uid) == "delivered" for o in offers)
    if finish:
        await spec_miss_a_buffer_env.finish(timeout_cycles=0, observe_cycles=3)
    else:
        assert (await spec_miss_a_buffer_env.cycle(ready=True)).sample.deq is None


async def fill(spec_miss_a_buffer_env):
    first = ordinary("first", OLDER)
    second = ordinary("second", THIRD)
    await accept(spec_miss_a_buffer_env, first)
    await accept(spec_miss_a_buffer_env, second)
    return first, second


async def resume(spec_miss_a_buffer_env, offer):
    for _ in range(8):
        result = await spec_miss_a_buffer_env.cycle(offer=offer, ready=True, sustained=True)
        assert result.sample.enq == offer.enq
        if result.sample.enq_fire:
            assert result.accepted == offer.uid
            return
    pytest.fail(f"{offer.uid} still blocked after eight ready cycles")


@pytest.mark.scenario("S-CANDIDATE-ACCEPT", "S-WINNER", "S-PRODUCER-RESOLVE")
async def test_candidate_loses_to_distinct_ordinary_load(spec_miss_a_buffer_env):
    """Model a valid, unaccepted candidate on channel 0 and slice 0.

    At env.next_edge create a RoutedCandidate for owner 1, free ID 3 and block
    0x80000100, and record its loss to ordinary load arbitration in the witness
    evidence. Pass it as attempt to env.cycle with an ordinary Offer for ID 4
    and block 0x80000200, zero winner key and flags (0, 1). Confirm at N that
    exactly the ordinary UID fires with the expected ten fields and metadata.
    At N+1 demand no decision or notice for the losing candidate. Require just
    the ordinary payload to fire once and finish with no candidate delivery.
    This uses modeled arbitration from the locked fabric producer contract.
    """
    load = ordinary("ordinary", OLDER)
    lost = RoutedCandidate(spec_miss_a_buffer_env.next_edge, Reservation(1, 3), 0, LOAD.address, 0,
                           "Modeled ordinary priority on channel 0 over a distinct candidate")
    assert await accept(spec_miss_a_buffer_env, load, attempt=lost) == lost.edge
    after = await spec_miss_a_buffer_env.cycle(ready=True)
    assert after.sample.resolve == NO_RESOLVES and after.sample.notice == ZERO
    await drain(spec_miss_a_buffer_env, load)


@pytest.mark.scenario("S-CANDIDATE-ACCEPT", "S-WINNER", "S-PRODUCER-RESOLVE")
async def test_blocked_candidate_creates_no_reservation(spec_miss_a_buffer_env):
    """Fill using two distinct ordinary load handshakes with target stopped.

    At N use env.cycle with the candidate for owner 1, ID 3 and block 0x80000100
    as a same-address RoutedCandidate attempt and an Offer carrying its payload
    with no-winner metadata. Check valid with ready low and no acceptance. Keep
    the target stopped for N+1 and compare all decisions and notices against
    zero. Use env.withdraw for the non-sustained blocked UID. Drain both older
    UIDs once with their independent payloads, and check that the withdrawn UID
    has no delivery. The observed full-state timing is local characterization.
    """
    first, second = await fill(spec_miss_a_buffer_env)
    blocked = ordinary("blocked", LOAD)
    attempt = RoutedCandidate(spec_miss_a_buffer_env.next_edge, Reservation(1, 3), 0, LOAD.address, 0,
                              "Modeled selected candidate blocked on slice 0 before fire")
    result = await spec_miss_a_buffer_env.cycle(offer=blocked, attempt=attempt)
    assert result.sample.enq == blocked.enq and not result.sample.enq_ready
    assert result.accepted is None
    spec_miss_a_buffer_env.withdraw(blocked.uid)
    after = await spec_miss_a_buffer_env.cycle()
    assert after.sample.resolve == NO_RESOLVES and after.sample.notice == ZERO
    await drain(spec_miss_a_buffer_env, first, second)
    assert spec_miss_a_buffer_env.status(blocked.uid) == "withdrawn"


@pytest.mark.scenario("S-ENQUEUE", "S-INPUT-STABILITY")
async def test_sustained_ordinary_load_resumes_after_full_history(spec_miss_a_buffer_env):
    """Build empty, single-entry and two-entry histories by actual acceptance.

    With target stopped, accept two distinct ordinary loads, then call
    env.cycle with the third ordinary Offer and sustained=True for at least
    two blocked edges. Observe real valid/ready and compare all ten offered
    fields to the fixed third payload at each attempted and accepted edge.
    Keep offering the same UID and payload when raising target ready. Record
    actual ingress/egress fires at release and the first resumed acceptance.
    Stop presenting the offer after its one real acceptance. Settle all three
    UIDs by independently matched target fires, with no extra delivery.
    Record any same-edge refill without enforcing a precise OPEN-INTENT-01
    policy. The changed-field pair is the existing isolated
    test_environment.py::test_reject_changed_input_under_backpressure
    selftest. It exercises the same hold comparison before an edge advances.
    The original parent's hold contract remains OPEN-PARENT-01.
    """
    first, second = await fill(spec_miss_a_buffer_env)
    held = ordinary("held", LOAD)
    for _ in range(2):
        result = await spec_miss_a_buffer_env.cycle(offer=held, sustained=True)
        assert result.sample.enq == held.enq and not result.sample.enq_ready
        assert result.accepted is None and result.delivered is None
    await resume(spec_miss_a_buffer_env, held)
    await drain(spec_miss_a_buffer_env, first, second, held)


@pytest.mark.parametrize("owner", [0, 1, 2])
@pytest.mark.parametrize("ready", [True, False], ids=["ready", "stopped"])
@pytest.mark.scenario("S-WINNER", "S-COMMIT-NOTIFY", "S-COMMIT-BACKPRESSURE")
async def test_owner_notification_with_and_without_target_ready(spec_miss_a_buffer_env, owner, ready):
    """Accept a real candidate for the selected owner in a fresh local history.

    Use free ID 3, channel 0 and the fixed slice-0 load. Drive the selected
    ready from N. Check the N winner tuple (1, 0, owner, 3), then use
    env.cycle at N+1 with the exact allocation in that owner slot. Expect the fixed same-owner
    Resolve(True, 3, True) and a one-hot notice even when stopped. Remove the
    decision at N+2 and require all notices low. A valid stopped snapshot
    must carry the original payload and have no fire. With ready high use the
    first actual fire to retire this UID, including any fire at N+1. Restore
    ready after at least one quiet decision-free stopped cycle in the other
    group. Check exactly one target fire, recording the first valid/fire
    edges as characterization for OPEN-INTENT-01. The source requester and
    parent notice OR remain OPEN-NOTICE-01.
    """
    offer = candidate("winner", owner)
    edge = await accept(spec_miss_a_buffer_env, offer, ready=ready)
    result = await decide(spec_miss_a_buffer_env, edge, offer, ready=ready)
    assert result.cancelled is None
    quiet = await spec_miss_a_buffer_env.cycle(ready=ready)
    assert quiet.sample.notice == ZERO and quiet.sample.resolve == NO_RESOLVES
    if not ready:
        assert not result.sample.deq_fire and not quiet.sample.deq_fire
        assert spec_miss_a_buffer_env.status(offer.uid) == "eligible"
    await drain(spec_miss_a_buffer_env, offer)


@pytest.mark.parametrize("owner", [0, 2])
@pytest.mark.scenario("S-PRODUCER-RESOLVE", "S-RESOLVE", "S-COMMIT-NOTIFY")
async def test_other_owner_cancel_has_no_notice_or_delivery(spec_miss_a_buffer_env, owner):
    """Pair each remaining owner with its grant case and the owner-1 API cancel.

    With a fresh owner reservation of free ID 3, accept the fixed candidate at
    N. At N+1 use the same S2 facts as the grant control with cancel set. The
    same owner slot must carry Resolve(True, 3, False) while all notice bits
    are low. Target ready is high and the only old entry must have no valid
    outlet. Check that the accepted UID is cancelled and never delivered,
    then observe no further decision, notice or effective response.
    """
    offer = candidate("cancel", owner)
    edge = await accept(spec_miss_a_buffer_env, offer, ready=True)
    result = await decide(spec_miss_a_buffer_env, edge, offer, cancel=True, ready=True)
    assert result.sample.deq is None and result.delivered is None
    await drain(spec_miss_a_buffer_env)
    assert spec_miss_a_buffer_env.status(offer.uid) == "cancelled"


@pytest.mark.scenario("S-CANDIDATE-PAYLOAD")
async def test_alternate_candidate_permissions_and_attributes(spec_miss_a_buffer_env):
    """Complement the NtoT, hint-enabled, backpressured API sample.

    Model an eligible read-only NtoB miss with a free ID 5, channel 0 and
    slice-0 paddr 0x80000200. Use byte vaddr 0x200 and load prefetch disabled
    by the store-only policy. Derive alias from the locked producer's
    get_alias and precompute the ten-field vector with param=0, size=6,
    source=0x45, req_source=2, vaddr=8, need_hint=False and corrupt=False.
    Add a nonzero alias sample only with a supported virtual-index history
    and its independently derived alias and S2 match. Compare the fixed
    packing at observed ingress N and each valid egress after the matching
    N+1 grant. Keep ready high through the grant and record actual stall/fire
    history. Require one target delivery of this UID and a quiet drain.
    The ordinary A field domain and reserved encodings remain OPEN-CONTRACT-01.
    """
    offer = candidate("read", payload=READ)
    edge = await accept(spec_miss_a_buffer_env, offer, ready=True)
    await decide(spec_miss_a_buffer_env, edge, offer, ready=True)
    await drain(spec_miss_a_buffer_env, offer)


@pytest.mark.scenario("S-IDENTITY")
async def test_same_reservation_number_for_distinct_owner_histories(spec_miss_a_buffer_env):
    """Use the same numeric ID 3 with owner 0 and owner 2 in separate histories.

    Each history has a distinct UID and a modeled pool in which ID 3 is free.
    Use legal channel-0 blocks and full on-wire source 0x43. Compare the fired
    N tuple, the complete N+1 three-slot decisions and one-hot notice for the
    specified owner, and the full source and ten fields on actual target fire.
    Confirm the first UID is delivered and observe a quiet edge before
    env.reset isolates the second history. Then settle the second UID and
    finish. The existing test_environment.py wrong-identity and source-bit
    observation controls distinguish wrong ID, owner and source truncation in
    the checker. System retirement and cross-generation reuse remain OPEN.
    """
    for owner in (0, 2):
        offer = candidate(f"owner-{owner}", owner)
        edge = await accept(spec_miss_a_buffer_env, offer)
        await decide(spec_miss_a_buffer_env, edge, offer, ready=True)
        await drain(spec_miss_a_buffer_env, offer, finish=owner == 2)
        if owner == 0:
            await spec_miss_a_buffer_env.reset()


@pytest.mark.scenario("S-RESOLVE", "S-HEAD")
async def test_cancel_and_distinct_ingress_with_inactive_resolve_data(spec_miss_a_buffer_env):
    """Deliver only the new UID when cancellation overlaps actual ingress.

    At N accept the fixed candidate, owner 1/ID 3, into an empty leaf. At N+1
    call env.cycle with that candidate's cancelled S2 allocation, target ready
    high and a distinct ordinary Offer (ID 4, block 0x80000200). Use inactive
    Resolve(False, 3, True) in another owner slot to test valid qualification.
    Compare real N+1 ingress to the new offer and all decisions to the fixed
    valid cancel plus inactive bits. Expect no notice or old effective output.
    Confirm separate old-cancelled and new-accepted obligations. Check the new
    UID's only target fire and no stale or additional valid output after it.
    Exact leaf compaction timing stays under OPEN-INTENT-01.
    """
    old = candidate("old")
    new = ordinary("new", OLDER)
    edge = await accept(spec_miss_a_buffer_env, old)
    result = await decide(spec_miss_a_buffer_env, edge, old, cancel=True, ready=True, new=new,
                          inactive=(Resolve(False, 3, True), *NO_RESOLVES[1:]))
    assert result.sample.deq is None and spec_miss_a_buffer_env.status(new.uid) == "eligible"
    await drain(spec_miss_a_buffer_env, new)
    assert spec_miss_a_buffer_env.status(old.uid) == "cancelled"


@pytest.mark.scenario("S-CROSS-SLICE", "S-COMMIT-NOTIFY")
async def test_remote_only_grant_preserves_unrelated_ordinary_load(spec_miss_a_buffer_env):
    """Pair a remote owner-2 grant with the local owner-2 grant template.

    At N call env.cycle with an ordinary channel-0 slice-0 Offer and with
    RemoteAccept for owner 2/ID 3, block 0x800002C0 at channel 1 and slice 3.
    The remote witness records explicitly modeled producer fire at env.next_edge.
    Keep target stopped, check the ordinary UID's local ingress fire and supply
    the matching remote allocation at N+1. Compare all slots, including
    Resolve(True, 3, True) at owner 2, and demand all three local notices low.
    Inspect each valid local egress and drain exactly the ordinary UID by actual
    target handshake. Remote delivery is absent here. Four-slice matched counts
    and source-side OR/acceptance need separate integration evidence.
    """
    local = ordinary("local", OLDER)
    peer = RoutedCandidate(spec_miss_a_buffer_env.next_edge, Reservation(2, 3), 1, 0x800002C0, 3,
                           "Modeled channel 1 fire with free ID 3 at slice 3")
    edge = await accept(spec_miss_a_buffer_env, local, remote_accepts=(RemoteAccept(peer, 0),))
    remote = candidate("remote", 2, Payload(6, 1, 6, 3, peer.address, 2, 0, 11, True, False))
    await decide(spec_miss_a_buffer_env, edge, remote, remote=True)
    await drain(spec_miss_a_buffer_env, local)


@pytest.mark.scenario("S-HEAD")
async def test_empty_and_two_eligible_entries_under_target_backpressure(spec_miss_a_buffer_env):
    """Separate no selection from valid data that the target has not consumed.

    Call env.cycle(ready=True) on the empty leaf and compare no valid, no fire
    and no notices. Accept two ordinary UIDs with distinct fixed payloads
    while target ready is low. Sample subsequent stopped cycles. Compare all
    valid payloads to their independently eligible identities and verify zero
    target fires. Restore ready and count each UID's real fire exactly once.
    Record order and the valid sequence for OPEN-INTENT-01 without making
    exact FIFO selection or consecutive valid a confirmed contract.
    The cancelled-head contrast is already in test_basic_api.py.
    """
    empty = await spec_miss_a_buffer_env.cycle(ready=True)
    assert empty.sample.deq is None and empty.sample.notice == ZERO
    first, second = await fill(spec_miss_a_buffer_env)
    for _ in range(2):
        stopped = await spec_miss_a_buffer_env.cycle()
        assert not stopped.sample.deq_fire and stopped.delivered is None
    await drain(spec_miss_a_buffer_env, first, second)


@pytest.mark.parametrize("target_ready", [True, False], ids=["head-ready", "head-stopped"])
@pytest.mark.parametrize("cancel_tail", [False, True], ids=["tail-grant", "tail-cancel"])
@pytest.mark.scenario("S-COMPACT")
async def test_old_head_during_new_tail_resolution(spec_miss_a_buffer_env, target_ready, cancel_tail):
    """Cross observed head fire/stall with the fresh tail grant/cancel.

    Accept an older candidate for owner 0/ID 4 on block 0x80000200. Grant it
    one edge later with the target stopped. With the old UID still eligible,
    accept a distinguishable tail for owner 1/ID 3 on block 0x80000100 at N.
    At N+1 call env.cycle with the chosen ready and matching tail allocation,
    varying only its cancel fact. Compare the full notice vector against tail
    grant/cancel and valid target data against the independent live UID ledger.
    Record whether the old head was actually valid and fired or remained
    stopped. Retire it only on its own fire. After release deliver the granted
    tail UID once or observe no cancelled-tail delivery. Close both UIDs and
    record the actual head/tail combination and survivor order. Missing a
    precise head-selection or launch pattern belongs to OPEN-INTENT-01.
    """
    head = candidate("head", 0, OLDER)
    tail = candidate("tail")
    edge = await accept(spec_miss_a_buffer_env, head)
    await decide(spec_miss_a_buffer_env, edge, head)
    assert spec_miss_a_buffer_env.status(head.uid) == "eligible"
    edge = await accept(spec_miss_a_buffer_env, tail)
    result = await decide(spec_miss_a_buffer_env, edge, tail, ready=target_ready, cancel=cancel_tail)
    if result.sample.deq == OLDER:
        assert result.delivered == (head.uid if target_ready else None)
    if cancel_tail:
        await drain(spec_miss_a_buffer_env, head)
        assert spec_miss_a_buffer_env.status(tail.uid) == "cancelled"
    else:
        await drain(spec_miss_a_buffer_env, head, tail)


@pytest.mark.scenario("S-COMPACT", "S-ENQUEUE")
async def test_old_head_fire_with_distinct_new_accept(spec_miss_a_buffer_env):
    """Observe both handshakes from a single older eligible-entry history.

    Keep an ordinary load stopped until its fixed payload is observed valid.
    Then call env.cycle with ready high and a different sustained ordinary Offer.
    Sample
    both handshakes and compare valid ingress to the new fixed payload and any
    outgoing valid data to the old one. A recorded new acceptance creates its
    own obligation. If blocked, keep the offered payload until it accepts and
    record the simultaneous case as unobserved. Do not infer exact refill
    priority. Retire old and new UIDs only on their own real target handshakes
    and finish without extra output.
    """
    head = ordinary("head", OLDER)
    new = ordinary("new", LOAD)
    await accept(spec_miss_a_buffer_env, head)
    for _ in range(8):
        if (await spec_miss_a_buffer_env.cycle()).sample.deq == OLDER:
            break
    else:
        pytest.fail("no stopped head within observation budget")
    await resume(spec_miss_a_buffer_env, new)
    await drain(spec_miss_a_buffer_env, head, new)


@pytest.mark.parametrize("prehistory", ["empty", "authorized-stall", "head-and-pending"])
@pytest.mark.scenario("S-RESET-LOCAL")
async def test_isolated_reset_and_first_new_delivery(spec_miss_a_buffer_env, prehistory):
    """Apply the semantic reset after independent empty/single/two-UID setups.

    For the single case accept a candidate and grant at N+1, then observe its
    valid payload under target stall. For head-and-pending add a different
    accepted candidate with a distinct owner, free ID and block, and use reset
    as the next operation before that tail's N+1 decision. env.reset records
    the settled assertion with isolated ingress/resolve and target stopped.
    Check isolation and record monitored enq_ready, deq_valid and all notice
    bits for the local reset characterization. After release verify the old
    outstanding UIDs are reset-discarded in the local ledger. Accept a new
    distinguishable ordinary load and compare every valid payload and its
    single target fire with the independent fixed expectation. Use a quiet
    window to detect stale delivery. Cross-interface rules and precise reset
    timing remain OPEN-RESET-01.
    """
    old = []
    if prehistory != "empty":
        head = candidate("head", 0, OLDER)
        old.append(head)
        edge = await accept(spec_miss_a_buffer_env, head)
        await decide(spec_miss_a_buffer_env, edge, head)
        for _ in range(8):
            if (await spec_miss_a_buffer_env.cycle()).sample.deq == OLDER:
                break
        else:
            pytest.fail("authorized head never observed before reset")
        if prehistory == "head-and-pending":
            tail = candidate("tail")
            old.append(tail)
            await accept(spec_miss_a_buffer_env, tail)
    snapshot = await spec_miss_a_buffer_env.reset()
    assert snapshot.reset and not snapshot.enq_valid and not snapshot.deq_ready
    assert snapshot.resolve_valid == ZERO
    assert all(spec_miss_a_buffer_env.status(item.uid) == "reset-discarded" for item in old)
    new = ordinary("fresh", THIRD)
    await accept(spec_miss_a_buffer_env, new)
    await drain(spec_miss_a_buffer_env, new)
