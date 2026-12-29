"""Active scenario entry points for the managed RequestBuffer contract.

Use the public env fixture to drive Request/Window transactions and compare
same-edge ingress, ordinary target, and merge events before updating the UID
ledger. Compare each transferred request against its 14 frozen input fields.
Internal observations require an identity-bound current-build snapshot.
The planned service windows bound these experiments only.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.request_buffer.checker import check_dependency_mask
from suites.cache.l2.testbenches.request_buffer.coverage import PipelineTask
from suites.cache.l2.testbenches.request_buffer.env.replay import parent_transaction_history, parent_windows
from suites.cache.l2.testbenches.request_buffer.model import OrdinaryFlight, address_conflicts, dependency_expectation, next_dependency_mask
from suites.cache.l2.testbenches.request_buffer.transactions import Expect, QUIET, Request, Response, Window


# Whole-block task fields follow the frozen 271-dut-0 SinkA Get and Acquire.
# Hint opcode 5 / param 0 uses the normal read-hint encoding. Its custom
# producer policy and the synthetic feedback cross-products remain open.
HINT = Request(52, 0x2080, 137, opcode=5, reqSource=13)
ACQUIRE = Request(0, 0x2004, 67, vaddr=8589950976, opcode=6, needHint=1, reqSource=2)


def get(index):
    return Request(16 + index, 0x2001 + index, 144 + index, reqSource=1)


def uid(request, epoch=0):
    return epoch, request.sourceId, 0


def row(request, **flags):
    return replace(QUIET, valid=True, set=request.set, req_tag=request.tag, channel=1, **flags)


def prefetch(request):
    return row(request, acq_or_prefetch=True, prefetch=True, param=1)


def release(value):
    return replace(value, will_free=True, grant=True, grant_last=True, need_release=False)


def feedback(*indexed):
    channels = dict(indexed)
    return tuple(channels.get(i, QUIET) for i in range(16))


def congestion(count):
    return feedback(*((i, row(Request(200 + i, 0x2100 + i, 32 + i)))
                      for i in range(count)))


async def fill(request_buffer_env, count):
    residents = set()
    for index in range(count):
        request = get(index)
        edge = await request_buffer_env.cycle(Window(request, ready=False), Expect(accept=True))
        task = request.task(uid(request))
        assert edge.accepted == task and edge.transferred is None
        residents.add(task)
    for _ in range(3):
        stalled = await request_buffer_env.cycle(Window(ready=False), Expect(accept=False))
        assert stalled.transferred is None
    assert stalled.target in residents
    return residents


async def drain(request_buffer_env, remaining, *, minimum, budget=16):
    pending = set(remaining)
    for _ in range(budget):
        if not pending:
            break
        edge = await request_buffer_env.cycle(Window(), Expect(accept=False))
        if edge.transferred is not None:
            assert edge.transferred in pending, f"unexpected retirement {edge.transferred}"
            pending.remove(edge.transferred)
    assert not pending, f"service window expired with pending UIDs: {pending}"
    await request_buffer_env.finish(minimum=minimum, observe_cycles=2)


def slot_for(state, task):
    if state.slots is None:
        return None
    slots = [slot for slot in state.slots if slot.task == task]
    assert len(slots) == 1, (task, state)
    return slots[0]


async def replay_fourth(request_buffer_env, history, *, offer_edge, dat_edges, release_edge):
    parent = parent_transaction_history(history)
    address = 0x80100000
    assert (1065, "A", "get_w", 2, 3, hex(address)) in parent
    assert (offer_edge - 1, "A", "acquire_w", 0, 3, hex(address)) in parent
    txreq = [event for event in parent if event[1] == "REQ" and int(event[2], 16) == address]
    (request_edge, _, _, _, txn_id, _), = txreq
    flight = OrdinaryFlight(txn_id, address, generation=0)
    assert request_edge == 1071 and flight.location() == (0, 1)
    actual_dat = [(cycle, data_id) for cycle, kind, *args in parent if kind == "DAT"
                  for returned_id, data_id in [args] if returned_id == txn_id]
    assert actual_dat[:2] == list(zip(dat_edges, (0, 2), strict=True))
    active = {}
    task = ACQUIRE.task(uid(ACQUIRE, epoch=1))
    accepted, retired = set(), set()
    handoff = None
    dependency = wait_mp = None
    measured = []

    for index, window in parent_windows(history):
        request = window.request
        offered_w = index == offer_edge
        if index == 1066:
            assert request is not None
            assert (request.sourceId, request.set, request.tag) == (147, 0, 0x2004)
        if index == request_edge:
            assert uid(get(3), epoch=1) in {item.uid for item in accepted}
            active[flight.location()] = flight
        if index in dat_edges:
            assert active[flight.location()] == flight
            feedback_row = window.feedback[txn_id]
            assert feedback_row.valid and feedback_row.req_tag == ACQUIRE.tag
            assert not feedback_row.will_free
        if release_edge is None and index == 1081:
            assert active.pop(flight.location()) == flight
            assert window.feedback[1].valid and window.feedback[1].will_free
        if release_edge is None and index == 1089:
            (_, _, replacement_address, _, reused_id, _), = [
                event for event in parent if event[0] == index and event[1] == "REQ"
            ]
            replacement = OrdinaryFlight(reused_id, int(replacement_address, 16), generation=1)
            assert replacement.location() == flight.location()
            assert replacement.byte_address == 0x800C0000 and not active
            active[replacement.location()] = replacement

        if offered_w:
            assert request == ACQUIRE and window.ready
            assert {item.uid[1] for item in accepted - retired} == {64, 65, 66}
            if release_edge is None:
                assert all(beat < offer_edge for beat in dat_edges)
                assert active[flight.location()].generation == 1
                assert window.feedback[1].valid and window.feedback[1].req_tag == 0x2003
                assert address_conflicts(request, window.feedback) == 0
            else:
                saved = dependency_expectation(
                    request, accepted_get_address=address, flight=flight,
                    active=active, feedback=window.feedback,
                )
                assert saved.value == 0x0002 and saved.known_bits == 0xFFFF
                with pytest.raises(AssertionError, match="observed 0x0008"):
                    check_dependency_mask(saved, 0x0008)

        if index == release_edge:
            assert max(dat_edges) < index and active[flight.location()] == flight
            row_one = window.feedback[1]
            assert row_one.valid and row_one.will_free and row_one.grant and row_one.grant_last
            if history == "269-dut-96":
                assert window.s1 == 0
        require_handoff = (
            offered_w and release_edge is None
            or history == "271-dut-0" and index == 1099
        )
        block_w = release_edge is not None and offer_edge <= index <= release_edge
        edge = await request_buffer_env.cycle(
            window,
            Expect(accept=request is not None and not window.reset,
                   target=task.uid if require_handoff else None,
                   blocked=(task.uid,) if block_w else (),
                   release=(1,) if index == release_edge else ()),
        )
        if edge.accepted is not None:
            expected_task = request.task(uid(request, epoch=1))
            assert edge.accepted == expected_task and expected_task not in accepted
            accepted.add(expected_task)
        if edge.transferred is not None:
            assert edge.transferred in accepted - retired
            retired.add(edge.transferred)
        if edge.transferred == task:
            assert handoff is None
            handoff = index
            if edge.after.slots is not None:
                assert all(slot.task != task for slot in edge.after.slots)
                measured.append(f"{index}: ordinary handshake, W absent after edge")

        same_set_event = window.s1 == task.set or (
            edge.transferred is not None and edge.transferred.set == task.set
        )
        if offered_w and edge.before.slots is not None:
            assert {slot.task.uid[1] for slot in edge.before.slots[:3]} == {64, 65, 66}
            assert edge.before.slots[3].task is None
            if release_edge is None:
                assert edge.after.slots[3].task is None
                measured.append(f"{index}: lower sources 64/65/66, slot 3 stays empty")
        if offered_w and release_edge is not None:
            dependency = saved.value
            wait_mp = (8 * same_set_event + 4 * window.blocks[0] + 2 * window.blocks[1])
            if edge.after.slots is not None:
                first = edge.after.slots[3]
                assert first.task == task and first.wait_mp == wait_mp
                check_dependency_mask(saved, first.wait_ms)
                measured.append(f"{index}: slot 3 source 67, waitMP={first.wait_mp:#x}, "
                                f"waitMS={first.wait_ms:#06x} after accept")
        elif dependency is not None and handoff is None:
            before = slot_for(edge.before, task)
            after = slot_for(edge.after, task)
            recompute = wait_mp & 3 == 1
            new_mask = next_dependency_mask(
                dependency, window.feedback, recompute_for=ACQUIRE if recompute else None,
            )
            new_wait = wait_mp >> 1 | (4 if same_set_event else 0)
            if before is not None and after is not None:
                assert (before.wait_mp, before.wait_ms) == (wait_mp, dependency)
                assert (after.wait_mp, after.wait_ms) == (new_wait, new_mask)
                if index == release_edge or recompute:
                    measured.append(f"{index}: {'recompute' if recompute else 'release'} "
                                    f"waitMP {before.wait_mp:#x}->{after.wait_mp:#x}, "
                                    f"waitMS {before.wait_ms:#06x}->{after.wait_ms:#06x}")
            dependency, wait_mp = new_mask, new_wait

        if release_edge is not None and index == release_edge + 1:
            assert not window.feedback[1].valid
            active.pop(flight.location())
            resident = slot_for(edge.before, task)
            if resident is not None:
                assert resident.wait_ms & 0x0002 == 0

    assert len(accepted) == 8 and accepted == retired
    assert handoff is not None and request_buffer_env.first_response(task.uid).payload == ACQUIRE
    if release_edge is None:
        assert handoff == offer_edge
    else:
        assert release_edge < handoff <= release_edge + 48
    await request_buffer_env.finish(minimum=8, observe_cycles=2)
    print(f"{history}: 8 accepted and transferred; W handoff at parent-aligned edge {handoff}.")
    print("Current native observations:", "; ".join(measured) or "slot state unavailable")


@pytest.mark.scenario("S-IN-CAPACITY")
async def test_full_buffer_accepts_fifth_get_after_release(request_buffer_env):
    """Fill from empty with four distinct SinkA Gets while service is held.

    CP-IN uses the accepted and retired UID ledger to establish pre-edge
    occupancy. At full occupancy keep the fifth offer stable through the
    service edge and the following window. Compare ingress, target handshake
    and merge on each edge. The four-slot candidate predicts rejection even
    on the first retirement edge and admission in the next stable window.
    Check that no same-edge capacity is borrowed, only the fifth UID is added
    on admission, each of five UIDs transfers once, and the tail is quiet.
    """
    residents = await fill(request_buffer_env, 4)
    fifth = get(4)
    blocked = await request_buffer_env.cycle(Window(fifth, ready=False), Expect(accept=False, output=True))
    assert blocked.offered == fifth.task(uid(fifth))
    assert blocked.transferred is None

    retired = await request_buffer_env.cycle(Window(fifth), Expect(accept=False, output=True))
    assert retired.transferred in residents
    retry = await request_buffer_env.cycle(Window(fifth, ready=False), Expect(accept=True))
    assert retry.accepted == blocked.offered and retry.transferred is None
    await drain(request_buffer_env, residents - {retired.transferred} | {retry.accepted}, minimum=5)


@pytest.mark.scenario("S-IN-SPECIAL")
async def test_full_buffer_distinguishes_special_and_ordinary_admission(request_buffer_env):
    """Fill with accepted distinct Gets and hold RequestArb service.

    Pair a supported same-block Hint and a supported Acquire with a unique
    live MSHRCtl prefetch target in separate histories with legal near misses.
    CP-IN, CP-DUP and CP-MERGE predict special admission without a new resident
    as characterization. Sample admission, ordinary transfer and merge on
    the same edge, compare the Acquire notice to the producer target, and
    check capacity separately for the Hint. A near miss must not bypass full
    capacity or consume an existing UID. Drain the original ordinary ledger.
    Final Hint disposition and parent merge commit remain open.
    """
    residents = await fill(request_buffer_env, 4)
    old = get(0)
    hint = replace(HINT, set=old.set, tag=old.tag)
    acquire = replace(ACQUIRE, set=42, tag=0x2005)
    target = feedback((7, prefetch(acquire)))

    for request, rows in ((replace(hint, tag=hint.tag + 1), Window().feedback),
                          (replace(acquire, tag=acquire.tag + 1), target)):
        refused = await request_buffer_env.cycle(Window(request, ready=False, feedback=rows),
                                  Expect(accept=False, output=True))
        assert refused.transferred is None

    duplicate = await request_buffer_env.cycle(Window(hint, ready=False),
                                Expect(accept=True, output=True, duplicate_hint=uid(old)))
    merged = await request_buffer_env.cycle(Window(acquire, ready=False, feedback=target),
                             Expect(accept=True, output=True, merge_mask=1 << 7))
    assert duplicate.accepted == hint.task(uid(hint)) and duplicate.transferred is None
    assert merged.accepted == acquire.task(uid(acquire)) and merged.transferred is None
    refused = await request_buffer_env.cycle(Window(get(4), ready=False), Expect(accept=False, output=True))
    assert refused.transferred is None
    await drain(request_buffer_env, residents, minimum=6)
    assert request_buffer_env.first_response(uid(hint)) is None
    assert request_buffer_env.first_response(uid(acquire)) is None


@pytest.mark.scenario("S-FLOW")
@pytest.mark.parametrize(("s1", "ready", "blocks"), [
    (None, True, (False, False)), (16, True, (False, False)), (17, True, (False, False)),
    (16, False, (False, False)), (None, False, (False, False)),
    (None, True, (True, False)), (None, True, (False, True)),
], ids=["quiet", "same-set", "different-set", "same-set-stalled", "quiet-stalled", "block-0", "block-1"])
async def test_same_set_s1_does_not_block_otherwise_eligible_direct_get(request_buffer_env, s1, ready, blocks):
    """Extend the idle and backpressure Get API checks with CP-FLOW controls.

    Start empty and freeze a supported SinkA Get. Pair a same-set RequestArb s1
    event with quiet or different-set s1 and isolate each MainPipe block input.
    Compare ingress, ordinary transfer and merge on each offer edge. The
    candidate rule permits unblocked direct transfer despite same-set s1.
    With service held or a blocking history, require retention of the accepted
    UID and compare the wait window where observable. Catch false s1 gating,
    a ghost resident after direct transfer or loss on the stored path. Drain
    the exact accepted UID once and check a quiet tail for each history.
    """
    request = get(0)
    task = request.task(uid(request))
    direct = ready and not any(blocks)
    edge = await request_buffer_env.cycle(Window(request, ready=ready, s1=s1, blocks=blocks),
                           Expect(accept=True, output=not any(blocks)))
    assert edge.accepted == task
    assert edge.transferred == (task if direct else None)
    assert edge.after.slots is not None
    if direct:
        assert edge.after.occupancy == 0
    else:
        assert slot_for(edge.after, task) is not None
    await drain(request_buffer_env, set() if direct else {task}, minimum=1)


@pytest.mark.scenario("S-STORE")
async def test_new_get_is_retained_on_old_candidates_transfer_edge(request_buffer_env):
    """Extend the single-Get recovery API check with two different UIDs.

    Build a RequestArb candidate with real SinkA accepts, leaving one or
    more slots free. Offer a new Get as service retires the old one. CP-STORE
    compares the old frozen payload at transfer and independently records
    the new accepted payload on that same edge. Match the subsequent drain
    to both UIDs and any other residents, with held-service and full-history
    controls. Detect loss, overwrite, or a second copy of either UID. Compare
    pre/post slot state if bound; exact placement and priority remain a gap.
    """
    old, new = get(0), get(1)
    await fill(request_buffer_env, 1)
    edge = await request_buffer_env.cycle(Window(new), Expect(accept=True, output=True, target=uid(old)))
    old_task, new_task = old.task(uid(old)), new.task(uid(new))
    assert edge.transferred == old_task and edge.accepted == new_task
    if edge.after.slots is not None:
        assert all(slot.task != old_task for slot in edge.after.slots)
        assert slot_for(edge.after, new_task) is not None
    await drain(request_buffer_env, {new_task}, minimum=2)


@pytest.mark.scenario("S-BYPASS")
@pytest.mark.parametrize("valid", [False, True], ids=["invalid-ingress", "valid-ingress"])
async def test_ingress_address_mirror_differs_from_transferred_candidate(request_buffer_env, valid):
    """Hold an accepted SinkA request X as a valid ordinary candidate.

    Present distinct address Y with ingress valid clear via idle_payload and
    in a paired window with valid set. In each history RequestArb permits X.
    CP-BYPASS predicts the current stable Y tag/set mirror from the input and
    predicts X's target payload from its accepted snapshot. Compare both on
    that window and count any real Y acceptance separately. Catch a mirror
    wired to stored X or delivery overwritten by Y. Drain accepted UIDs once.
    """
    old, new = get(0), get(1)
    await fill(request_buffer_env, 1)
    handoff = await request_buffer_env.cycle(
        Window(request=new if valid else None, idle_payload=None if valid else new),
        Expect(accept=valid, output=True, target=uid(old)),
    )
    assert handoff.mirror_address == (new.set, new.tag)
    assert handoff.transferred == old.task(uid(old))
    if valid:
        assert handoff.accepted == new.task(uid(new))
    await drain(request_buffer_env, {new.task(uid(new))} if valid else set(), minimum=1 + valid)


@pytest.mark.scenario("S-TARGET")
async def test_target_transfers_the_correct_payload_across_source_reuse(request_buffer_env):
    """Extend the one-Get API checks with distinct legal producer payloads.

    Use supported SinkA tasks with distinguishable addresses and metadata in
    direct and saved histories. Reuse a source with a different payload in a
    new isolated reset epoch. CP-TARGET compares same-edge ingress, target
    and merge against the frozen per-UID inputs and scripted service. A
    stalled presentation remains outstanding until the real handshake. Catch
    a stale generation, wrong field or duplicate transfer, and close each
    expected UID in its service window. Consumer-only fields remain a gap.
    """
    original = get(0)
    first = await request_buffer_env.cycle(Window(original), Expect(accept=True, target=uid(original)))
    assert first.transferred == original.task(uid(original))
    await request_buffer_env.finish(minimum=1, observe_cycles=2)

    await request_buffer_env.cycle(Window(reset=True, ready=False))
    replacement = replace(ACQUIRE, sourceId=original.sourceId)
    identity = uid(replacement, epoch=1)
    entry = await request_buffer_env.cycle(Window(replacement, ready=False), Expect(accept=True, target=identity))
    task = replacement.task(identity)
    assert entry.accepted == entry.target == task and entry.transferred is None
    expected_first = Response(identity, entry.cycle, replacement, transferred=False)
    assert request_buffer_env.first_response(identity) == expected_first
    assert request_buffer_env.first_response(uid(original)).payload == original
    await drain(request_buffer_env, {task}, minimum=2)
    assert request_buffer_env.first_response(identity) == expected_first


@pytest.mark.scenario("S-STORE", "S-WAIT", "S-TARGET")
@pytest.mark.parametrize("retain_count", [2, 3])
async def test_same_set_handoff_starts_wait_in_upper_slot(request_buffer_env, retain_count):
    """A real old-target transfer imposes the same-set window on a new resident."""
    requests = tuple(replace(get(index), set=0) for index in range(retain_count + 1))
    residents = {request.task(uid(request)) for request in requests[:-1]}
    for request in requests[:-1]:
        edge = await request_buffer_env.cycle(Window(request, ready=False), Expect(accept=True))
        assert edge.accepted == request.task(uid(request)) and edge.transferred is None
    for _ in range(2):
        held = await request_buffer_env.cycle(Window(ready=False), Expect(accept=False))
        assert held.transferred is None
    assert held.target in residents

    incoming = requests[-1]
    identity = uid(incoming)
    task = incoming.task(identity)
    handoff = await request_buffer_env.cycle(Window(incoming), Expect(accept=True, output=True))
    assert handoff.transferred == held.target and handoff.accepted == task
    slot = slot_for(handoff.after, task)
    assert slot is not None and handoff.after.slots[retain_count] == slot
    assert (slot.wait_mp, slot.wait_ms) == (8, 0)
    residents.remove(handoff.transferred)
    residents.add(task)
    for wait in (4, 2, 1, 0):
        edge = await request_buffer_env.cycle(Window(ready=False), Expect(accept=False, blocked=(identity,)))
        assert edge.transferred is None
        assert slot_for(edge.after, task).wait_mp == wait
    await drain(request_buffer_env, residents, minimum=len(requests))


@pytest.mark.scenario("S-TARGET")
async def test_whole_block_get_payload_crosses_all_source_slots(request_buffer_env):
    """Transfer four distinct, aligned slice-zero Get addresses through every slot."""
    # Reuse the ordinary Get fields and source range from 271-dut-0. Vary
    # the set within the same four DRAM regions, keeping slice and offset zero.
    requests = tuple(
        replace(get(index), set=set_index)
        for index, set_index in enumerate((0, 0x3FF, 0x155, 0x2AA))
    )
    # Repeat the first ordering with new UIDs to observe the final falling transitions.
    for generation in range(len(requests) + 1):
        pending = set()
        for index in range(len(requests)):
            request = requests[(index + generation) % len(requests)]
            identity = (0, request.sourceId, generation)
            task = request.task(identity)
            edge = await request_buffer_env.cycle(Window(request, ready=False), Expect(accept=True))
            assert edge.accepted == task and edge.transferred is None
            assert edge.mirror_address == (request.set, request.tag)
            pending.add(task)
            assert {slot.task for slot in edge.after.slots if slot.task is not None} == pending

        for _ in range(2):
            edge = await request_buffer_env.cycle(Window(ready=False), Expect(accept=False))
            assert edge.transferred is None
        assert edge.target in pending

        await drain(request_buffer_env, pending, minimum=(generation + 1) * len(requests))
        for request in requests:
            response = request_buffer_env.first_response((0, request.sourceId, generation))
            assert response is not None and response.payload == request


def slice_zero_block(address):
    """Project an aligned, controlled default-DDR physical byte address."""
    assert 0x8000_0000 <= address and address + 64 <= 0x800_0000_0000
    block, offset = divmod(address, 64)
    slice_block, bank = divmod(block, 4)
    tag, set_index = divmod(slice_block, 1024)
    assert bank == offset == 0
    return set_index, tag


def icache_alias(virtual_address):
    # ICacheMshr:68–73 and ICacheParameters:93–103.
    return (virtual_address >> 12) & 3


def dcache_alias(virtual_address):
    # L1Cache:81–92, DCacheWrapper:308–318. Count ones independently
    # in even and odd lanes of the 36-bit VA[47:12] page-number slice.
    page = (virtual_address >> 12) & ((1 << 36) - 1)
    even = (page & 0x555555555).bit_count() & 1
    odd = (page & 0xAAAAAAAAA).bit_count() & 1
    return even | (odd << 1)


def ordinary_slice_zero_get(address, source_id):
    """ICache Get with a controlled identity mapping and the actual Fabric fields."""
    assert 144 <= source_id < 160
    set_index, tag = slice_zero_block(address)
    # Fabric:728,1663–1667; ICache has no VaddrKey binding.
    return Request(set_index, tag, source_id, alias=icache_alias(address), reqSource=1)


def ordinary_slice_zero_acquire(address, source_id, *, translated_va=None):
    """Project a permitted cold DCache load as an NtoB AcquireBlock."""
    # Slice 0 uses D channel 0 (Fabric:716–719). Use the four observed
    # local MSHR IDs. A fresh generation assumes prior upstream completion.
    assert 64 <= source_id <= 67
    virtual_address = address if translated_va is None else translated_va
    assert virtual_address % 4096 == address % 4096
    set_index, tag = slice_zero_block(address)
    return Request(set_index, tag, source_id, alias=dcache_alias(virtual_address),
                   vaddr=(virtual_address & ((1 << 50) - 1)) // 64,
                   opcode=6, needHint=1, reqSource=2)


@pytest.mark.scenario("S-FLOW", "S-STORE", "S-TARGET")
@pytest.mark.parametrize("path", ["flow", "stored"])
async def test_ordinary_ddr_get_preserves_paired_byte_addresses(request_buffer_env, path):
    """Whole-block ICache Get, with explicit VA=PA and zero carried vaddr."""
    await compare_ordinary_ddr_paths(request_buffer_env, path, ordinary_slice_zero_get, 144)


@pytest.mark.scenario("S-FLOW", "S-STORE", "S-TARGET")
@pytest.mark.parametrize("path", ["flow", "stored"])
async def test_ordinary_ddr_dcache_alias(request_buffer_env, path):
    """Distinguish I and D metadata, parity cancellation and same-page offsets.

    The default DDR domain permits both addresses in each pair. The experiment
    assumes a permitted bare/identity-mapped normal load, with completed earlier
    source generations; no page-table or speculative allocation is exercised.
    """
    base = 0x8000_0000
    # Fixed independent controls: base has VA[31]=1, an odd hash lane.
    for mask, expected_i, expected_d in (
        (0, 0, 2), (1 << 8, 0, 2), (1 << 12, 1, 3),
        (1 << 13, 2, 0), (1 << 14, 0, 3),
        ((1 << 12) | (1 << 14), 1, 2),
        ((1 << 13) | (1 << 15), 2, 2),
    ):
        address = base ^ mask
        icache_task = ordinary_slice_zero_get(address, 144)
        dcache_task = ordinary_slice_zero_acquire(address, 64)
        assert (icache_task.alias, icache_task.vaddr) == (expected_i, 0)
        assert (dcache_task.alias, dcache_task.vaddr) == (expected_d, address // 64)
        assert (icache_task.tag, icache_task.set) == (dcache_task.tag, dcache_task.set)
    await compare_ordinary_ddr_paths(request_buffer_env, path, ordinary_slice_zero_acquire, 64)


async def compare_ordinary_ddr_paths(request_buffer_env, path, producer, first_source):
    """Compare a base, one-bit partners, and reversals at the leaf interface.

    The controlled identity mapping preserves the page index and offset. Each
    batch uses four distinct aligned DRAM blocks and four observed source IDs.
    The leaf does not prove the parent translation, PMP, Grant or refill history.
    """
    base_addresses = tuple(0x8000_0000 + 256 * index for index in range(4))
    masks = [0]
    for bit in range(8, 43):
        if bit != 31:
            masks.extend((1 << bit, 0))
    # PA[31] can fall when PA[32] keeps both blocks above the DDR floor.
    masks.extend((1 << 32, (1 << 32) | (1 << 31), 1 << 32))
    # Same-parity pair cancellation and its reversal; both producer rules
    # see the same physical blocks and the independent fixed controls above.
    masks.extend(((1 << 12) | (1 << 14), 0,
                  (1 << 13) | (1 << 15), 0))

    batches = (
        [producer(address ^ mask, first_source + index)
         for index, address in enumerate(base_addresses)]
        for mask in masks
    )
    await compare_ordinary_request_batches(request_buffer_env, path, batches)


@pytest.mark.scenario("S-FLOW", "S-STORE", "S-TARGET")
@pytest.mark.parametrize("path", ["flow", "stored"])
async def test_sv48_dcache_load_preserves_upper_virtual_address(request_buffer_env, path):
    """Compare cold scalar S-mode load projections at the ordinary A leaf.

    Assume V=0, satp=Sv48, effective VA unchanged by pointer masking, valid
    ancestors, readable 4 KiB S-only leaves, effective PMP and DDR PMA, and
    no fault, kill or speculative allocation. The test models translations
    and free MSHR generations at the leaf. It does not run the system MMU.
    """
    # Low/high canonical pair with the same VA[46:0] and page offsets, but
    # distinct physical pages. VA30 contributes 1. VA47 contributes 2;
    # below it the single VPN bits 43–46 alternate between the two lanes.
    # VA45 cancels VA47 in the second high page. VA16/18 cancel in the last.
    pages = (
        (0x0000_0000_4000_0000, 1, 0),
        (0xFFFF_8000_4000_0000, 3, 7),
        (0x0000_0800_4000_0000, 3, 0),
        (0x0000_1000_4000_0000, 0, 0),
        (0x0000_2000_4000_0000, 3, 0),
        (0x0000_4000_4000_0000, 0, 0),
        (0xFFFF_A000_4000_0000, 1, 7),
        (0x0000_0000_4005_0000, 1, 0),
    )
    offsets = (0, 256, 512, 768)
    # Distinct 4 KiB DDR frames, disjoint from the page-table frames under
    # the controlled allocation. Only V, R and A are set on these leaves.
    leaves = {
        va_page >> 12: (((0x8020_0000 >> 12) + index) << 10) | 0x43
        for index, (va_page, _, _) in enumerate(pages)
    }
    assert len(leaves) == len(set(leaves.values())) == len(pages)
    batches = []
    for va_page, alias, upper in pages:
        assert va_page % 4096 == 0
        assert va_page >> 48 == (0xFFFF if va_page & (1 << 47) else 0)
        requests = []
        for index, offset in enumerate(offsets):
            virtual_address = va_page + offset
            pte = leaves[virtual_address >> 12]
            assert pte & 0x3FF == 0x43
            physical_address = ((pte >> 10) << 12) + virtual_address % 4096
            source_id = 64 + index
            request = ordinary_slice_zero_acquire(
                physical_address, source_id, translated_va=virtual_address,
            )
            assert (request.alias, request.vaddr >> 41) == (alias, upper)
            assert request.vaddr & 3 == 0
            assert ((request.tag << 18) | (request.set << 8)) == physical_address
            requests.append(request)
        # All four cold misses have independent sources, blocks and sets
        # at both levels. The DCache index pairs the shared alias with the
        # varying VA[11:6]. No physical synonyms or MSHR merges are needed.
        assert len({request.set for request in requests}) == len(offsets)
        assert len({(request.alias, request.vaddr % 64) for request in requests}) == len(offsets)
        batches.append(requests)

    await compare_ordinary_request_batches(request_buffer_env, path, batches)


async def compare_ordinary_request_batches(request_buffer_env, path, batches):
    """Check ordinary A delivery with a separate UID for every source generation."""
    direct = path == "flow"
    accepted = 0
    for generation, batch in enumerate(batches):
        requests = {(0, request.sourceId, generation): request for request in batch}
        assert len(requests) == len(batch)
        pending = set()
        for identity, request in requests.items():
            task = request.task(identity)
            ingress = await request_buffer_env.cycle(
                Window(request, ready=direct),
                Expect(accept=True, output=True if direct else None,
                       target=identity if direct else None),
            )
            assert ingress.accepted == task
            assert ingress.mirror_address == (request.set, request.tag)
            if direct:
                assert ingress.transferred == task and ingress.after.occupancy == 0
                assert request_buffer_env.first_response(identity) == Response(
                    identity, ingress.cycle, request, transferred=True,
                )
            else:
                assert ingress.transferred is None
                pending.add(task)
                assert {slot.task for slot in ingress.after.slots if slot.task} == pending

        if pending:
            hold = await request_buffer_env.cycle(Window(ready=False), Expect(accept=False, output=True))
            assert hold.target in pending and hold.transferred is None
            assert hold.before.slots[hold.before.candidate].task == hold.target
            first_held = request_buffer_env.first_response(hold.target.uid)
            assert first_held.payload == requests[hold.target.uid] and not first_held.transferred
        accepted += len(requests)
        await drain(request_buffer_env, pending, minimum=accepted)
        for identity, request in requests.items():
            response = request_buffer_env.first_response(identity)
            assert response is not None and response.payload == request
        if pending:
            empty = await request_buffer_env.cycle(Window(), Expect(accept=False, output=False))
            assert empty.after.occupancy == 0 and empty.after.candidate == -1


def ptw_root_get(root_ppn, vpn):
    """Stage-one Sv48 cold root lookup, in the controlled normal DDR domain."""
    assert 0 <= vpn < 1 << 35  # lower canonical Sv48 virtual pages
    root_address = root_ppn << 12
    assert 0x8000_0000 <= root_address < 0x800_0000_0000 - 4096
    # PageTableWalker:208/318–321; MMUConst:348–350; L2TLB:469–476/558–566.
    # The scenario admits an S-mode walk with a readable root page, no cached
    # translation, no second-stage translation, PMP permission, no flush/wfi
    # and a free FSM ID. The PTE byte address is within that page.
    index = vpn >> 27
    pte_address = root_address + 8 * index
    line = pte_address - pte_address % 64
    assert root_address <= line < root_address + 4096
    set_index, tag = slice_zero_block(line)
    # FSM id=6, Fabric PTW input 3, slice 0: {4'h8, 4'h6}.
    return Request(set_index, tag, 0x86, reqSource=7)


@pytest.mark.scenario("S-FLOW", "S-STORE", "S-TARGET")
async def test_ptw_fsm_root_get_preserves_source(request_buffer_env):
    """Project a distinct root-table line with PTW ID 6 onto every leaf slot.

    Each generation assumes the previous root lookup and any remaining walk
    have completed outside the leaf. The controlled root page and PTE indices
    are disjoint from the ordinary instruction addresses.
    """
    root_ppn = 0x80400
    initial = ptw_root_get(root_ppn, 3 << 27)
    identity = (0, initial.sourceId, 0)
    direct = await request_buffer_env.cycle(Window(initial), Expect(accept=True, output=True, target=identity))
    assert direct.accepted == direct.transferred == initial.task(identity)
    assert request_buffer_env.first_response(identity) == Response(identity, direct.cycle, initial, True)
    await request_buffer_env.finish(minimum=1, observe_cycles=2)

    for slot_index in range(4):
        vpn = (32 * slot_index + 5) << 27
        ptw = ptw_root_get(root_ppn, vpn)
        assert (ptw.tag << 18) | (ptw.set << 8) == (root_ppn << 12) + 256 * slot_index
        peers = [ordinary_slice_zero_get(0x8020_0000 + 256 * i, 144 + i)
                 for i in range(3)]
        requests = peers[:slot_index] + [ptw] + peers[slot_index:]
        pending = set()
        snapshots = {}
        for request in requests:
            identity = (0, request.sourceId,
                        slot_index + 1 if request == ptw else slot_index)
            task = request.task(identity)
            edge = await request_buffer_env.cycle(Window(request, ready=False), Expect(accept=True))
            assert edge.accepted == task and edge.transferred is None
            pending.add(task)
            snapshots[identity] = request
            assert {slot.task for slot in edge.after.slots if slot.task} == pending
            if request == ptw:
                assert edge.after.slots[slot_index].task == task
        hold = await request_buffer_env.cycle(Window(ready=False), Expect(accept=False, output=True))
        assert hold.target in pending and hold.transferred is None
        assert hold.before.slots[hold.before.candidate].task == hold.target
        await drain(request_buffer_env, pending, minimum=1 + 4 * (slot_index + 1))
        for identity, request in snapshots.items():
            response = request_buffer_env.first_response(identity)
            assert response is not None and response.payload == request


def llptw_leaf_get(leaf_table_pa, vpn):
    """Project an ordinary Sv48 last-level lookup with an empty LLPTW."""
    assert 0 <= vpn < 1 << 35
    assert leaf_table_pa % 4096 == 0
    pte_address = leaf_table_pa + 8 * (vpn & 0x1FF)
    line_address = pte_address & ~63
    assert leaf_table_pa <= line_address < leaf_table_pa + 4096
    set_index, tag = slice_zero_block(line_address)
    # The only accepted LLPTW entry is 0. Its unmasked Get uses local ID 0
    # on Fabric input 3. The return strips prefix 8 and is paired with entry 0.
    return Request(set_index, tag, 0x80, reqSource=7)


@pytest.mark.scenario("S-FLOW", "S-STORE", "S-TARGET")
async def test_llptw_leaf_get_clears_reused_slot_source_bit(request_buffer_env):
    """Check source propagation for one ordinary leaf walk per producer history.

    Assume nonvirtualized S-mode Sv48, PMP/PMA read permission, and no
    flush or wfi. A warmed L1 page-walk cache entry names the leaf table
    via a valid non-leaf PTE. Each distinct leaf line misses in the walk cache
    and contains a valid, readable, accessed 4 KiB mapping. The prior walk
    has consumed its response, so the LLPTW is empty and ID 0 is unmasked.
    These are producer preconditions for the leaf projection.
    """
    root_ppn = 0x80400
    leaf_table_pa = 0x8040_3000
    vpn_prefix = (17 << 27) | (3 << 18) | (5 << 9)
    initial = llptw_leaf_get(leaf_table_pa, vpn_prefix | 135)
    identity = (0, initial.sourceId, 0)
    direct = await request_buffer_env.cycle(Window(initial), Expect(accept=True, output=True, target=identity))
    assert direct.accepted == direct.transferred == initial.task(identity)
    assert direct.after.occupancy == 0
    assert request_buffer_env.first_response(identity) == Response(identity, direct.cycle, initial, True)
    await request_buffer_env.finish(minimum=1, observe_cycles=2)

    accepted = 1
    generations = {initial.sourceId: 1}
    for slot_index in range(4):
        leaf_index = 32 * slot_index + 7
        low = llptw_leaf_get(leaf_table_pa, vpn_prefix | leaf_index)
        assert ((low.tag << 18) | (low.set << 8)) == leaf_table_pa + 256 * slot_index
        # Separate producer histories. The cold FSM control reads a root line
        # for a different VPN prefix. Both walks finish upstream before reuse.
        high = ptw_root_get(root_ppn, (32 * slot_index + 5) << 27)
        assert high.sourceId & 4 and (low.sourceId & 4) == 0
        for batch_index, walk in enumerate((high, low), start=2 * slot_index):
            peer_page = 0x8020_0000 + 4096 * batch_index
            peers = [ordinary_slice_zero_get(peer_page + 256 * i, 144 + i)
                     for i in range(slot_index)]
            pending = set()
            walk_identity = (0, walk.sourceId, generations.get(walk.sourceId, 0))
            walk_task = walk.task(walk_identity)
            for request in [*peers, walk]:
                generation = generations.get(request.sourceId, 0)
                task = request.task((0, request.sourceId, generation))
                edge = await request_buffer_env.cycle(Window(request, ready=False), Expect(accept=True))
                assert edge.accepted == task and edge.transferred is None
                generations[request.sourceId] = generation + 1
                assert edge.mirror_address == (request.set, request.tag)
                pending.add(task)
                assert {slot.task for slot in edge.after.slots if slot.task} == pending
            assert edge.after.slots[slot_index].task == walk_task
            accepted += len(pending)

            for _ in range(16):
                if not pending:
                    break
                edge = await request_buffer_env.cycle(Window(), Expect(accept=False))
                if edge.transferred is not None:
                    assert edge.transferred in pending
                    pending.remove(edge.transferred)
                if edge.transferred == walk_task:
                    assert edge.before.candidate == slot_index
                    assert edge.before.slots[slot_index].task == walk_task
            assert not pending
            response = request_buffer_env.first_response(walk_identity)
            assert response is not None and response.payload == walk
            await request_buffer_env.finish(minimum=accepted, observe_cycles=2)
            empty = await request_buffer_env.cycle(Window(), Expect(accept=False, output=False))
            assert empty.after.occupancy == 0 and empty.after.candidate == -1


@pytest.mark.scenario("S-ADDR")
@pytest.mark.parametrize(("control", "lanes"), [
    ("request", (1,)), ("multiple", (1, 3)), ("other-tag", ()), ("other-set", ()),
    ("meta-release", (3,)), ("meta-idle", ()), ("will-free", ()), ("invalid", ()),
], ids=["request", "multiple", "other-tag", "other-set", "meta-release", "meta-idle",
        "will-free", "invalid"])
async def test_address_dependencies_distinguish_request_and_replacement_tags(request_buffer_env, control, lanes):
    """Offer a supported SinkA task with one identifiable active MSHR.

    At low resource use, vary same-block reqTag, same-set other tag, other
    set, and a metaTag-only match with and without needRelease. Pair invalid
    and effective-release feedback with a live match. Under CP-ADDR, derive
    the expected index set from the frozen address and generation ledger.
    Compare acceptance and absence of an early target handshake, then compare
    the first resident mask if bound. Catch a set-only match, unconditional
    metaTag match, or wrong index. Drain once after release with a quiet tail.
    Replacement and multiple-conflict production reachability remain open.
    """
    request = get(0)
    base = row(request)
    offsets = {
        "request": ((1, base),),
        "multiple": ((1, base), (3, replace(base, req_tag=base.req_tag + 1,
                                            meta_tag=base.req_tag, need_release=True))),
        "other-tag": ((1, replace(base, req_tag=base.req_tag + 1)),),
        "other-set": ((1, replace(base, set=base.set + 1)),),
        "meta-release": ((3, replace(base, req_tag=base.req_tag + 1,
                                     meta_tag=base.req_tag, need_release=True)),),
        "meta-idle": ((3, replace(base, req_tag=base.req_tag + 1, meta_tag=base.req_tag)),),
        "will-free": ((1, release(base)),),
        "invalid": ((1, replace(base, valid=False)),),
    }
    rows = offsets[control]
    accepted = await request_buffer_env.cycle(
        Window(request, feedback=feedback(*rows)),
        Expect(accept=True, output=not lanes, target=None if lanes else uid(request)),
    )
    task = request.task(uid(request))
    assert accepted.accepted == task
    if lanes:
        assert accepted.transferred is None
        held = await request_buffer_env.cycle(Window(feedback=feedback(*rows)), Expect(output=False))
        assert held.transferred is None
        for index, lane in enumerate(lanes):
            rows = tuple((i, release(value) if i == lane else value) for i, value in rows)
            edge = await request_buffer_env.cycle(Window(feedback=feedback(*rows)),
                                   Expect(output=False, release=(lane,)))
            assert edge.transferred is None
            rows = tuple((i, value) for i, value in rows if i != lane)
            if index + 1 < len(lanes):
                for _ in range(3):
                    await request_buffer_env.cycle(Window(feedback=feedback(*rows)), Expect(output=False))
    else:
        assert accepted.transferred == task
    await drain(request_buffer_env, {task} if lanes else set(), minimum=1)


@pytest.mark.scenario("S-RESOURCE")
@pytest.mark.parametrize("control", [
    "seven", "mshr-eight", "s2", "s3", "wrong-set", "not-a", "mshr-task", "effective-will-free",
])
async def test_same_set_resource_threshold_uses_previous_s2_for_s3(request_buffer_env, control):
    """Use distinct same-set MSHR tags and RequestArb A-side pipeline history.

    Make 7/8 resource controls from live entries and accepted, non-MSHR A
    pipeline feedback. Change s2 valid, set, A-channel and mshrTask separately
    and derive s3 from the preceding edge. Keep Hint and address gating out
    of the experiment. CP-RESOURCE characterizes admission and resident
    eligibility using that input count, including an effective willFree row
    with both Grants this edge. Check same-edge ingress/target and recovery
    at 7, then drain by UID. Catch current-s2 reuse or excluding willFree
    too early. Unproven producer combinations remain leaf pressure evidence.
    """
    request = get(0)
    task = request.task(uid(request))
    base = [row(replace(request, tag=request.tag + i + 1)) for i in range(8)]
    seven = feedback(*enumerate(base[:7]))
    eight = feedback(*enumerate(base))
    same_set = PipelineTask(request.set, 1, False)
    current = {
        "s2": same_set,
        "wrong-set": replace(same_set, set=same_set.set + 1),
        "not-a": replace(same_set, channel=2),
        "mshr-task": replace(same_set, mshr_task=True),
    }.get(control)
    await request_buffer_env.cycle(Window(s2=same_set if control == "s3" else None, feedback=seven),
                    Expect(accept=False, output=False))
    rows = {
        "mshr-eight": eight,
        "effective-will-free": feedback(*enumerate([*base[:7], release(base[7])])),
    }.get(control, seven)
    waits = control in {"s2", "s3", "mshr-eight", "effective-will-free"}
    edge = await request_buffer_env.cycle(Window(request, feedback=rows, s2=current),
                           Expect(accept=True, output=not waits))
    assert edge.accepted == task
    if waits:
        assert edge.transferred is None
        stored = slot_for(edge.after, task)
        assert stored is not None
        assert (stored.eligible, stored.wait_ms, stored.wait_mp) == (False, 0, 0)
        for _ in range(3):
            held = await request_buffer_env.cycle(Window(feedback=eight), Expect(output=False))
            assert held.transferred is None
        retired = set()
        for _ in range(5):
            recovered = await request_buffer_env.cycle(Window(feedback=seven), Expect(accept=False))
            if recovered.transferred is not None:
                assert recovered.transferred == task and not retired
                retired.add(task)
        assert retired == {task}
    else:
        assert edge.transferred == task
    await request_buffer_env.finish(minimum=1, observe_cycles=2)


@pytest.mark.scenario("S-WAIT")
@pytest.mark.parametrize("control", [
    "block-0", "block-1", "same-s1", "same-target", "valid-drop", "release-plus-s1",
])
async def test_wait_mask_distinguishes_release_from_window_recomputation(request_buffer_env, control):
    """Build an accepted waiting UID using independent producer feedback.

    CP-WAIT pairs MainPipe blocks 0/1, same-set s1 and ordinary handoff for
    initial wait windows. Derive the proposed recomputation edge from those
    inputs. Compare the actual pre-edge low waitMP bits to 01 separately
    from checking the post-edge mask against current address conflicts. Use
    distinct old and new indices to distinguish recomputing from clear-only.
    On ordinary windows only valid plus willFree clears old dependencies,
    and a release with new same-set s1 also tests renewed pipeline waiting.
    Check no early transfer and exact drain after service. A valid-drop-only
    control needs producer reachability; exact wait bits need bound snapshots.
    """
    request = get(0)
    task = request.task(uid(request))
    old_index, new_index = 1, 3
    original = row(request)
    old = feedback((old_index, original))
    blocks = (control == "block-0", control == "block-1")
    s1 = request.set if control == "same-s1" else None
    minimum = 1
    initial_wait = {"block-0": 4, "block-1": 2, "same-s1": 8, "same-target": 8}.get(control, 0)
    if control == "same-target":
        companion = replace(get(1), set=request.set)
        await request_buffer_env.cycle(Window(companion, ready=False), Expect(accept=True))
        await request_buffer_env.cycle(Window(ready=False), Expect(output=False))
        minimum += 1

    arrival = await request_buffer_env.cycle(
        Window(request, feedback=old, blocks=blocks, s1=s1),
        Expect(accept=True, output=control == "same-target",
               target=uid(companion) if control == "same-target" else None),
    )
    assert arrival.accepted == task and arrival.transferred != task
    resident = slot_for(arrival.after, task)
    if resident is not None:
        assert resident.wait_mp == initial_wait and resident.wait_ms == 1 << old_index

    wait_mp = initial_wait
    while wait_mp > 1:
        held = await request_buffer_env.cycle(Window(feedback=old), Expect(output=False))
        wait_mp >>= 1
        resident = slot_for(held.after, task)
        if resident is not None:
            assert resident.wait_mp == wait_mp
    if control == "valid-drop":
        dropped = feedback((old_index, replace(original, valid=False, will_free=True)))
        for _ in range(3):
            held = await request_buffer_env.cycle(Window(feedback=dropped), Expect(output=False))
            resident = slot_for(held.after, task)
            if resident is not None:
                assert resident.wait_ms == 1 << old_index

    # Hold both old release and new conflict on the designated recompute edge.
    released_rows = [(old_index, release(original))]
    if initial_wait:
        released_rows.append((new_index, original))
    rows = feedback(*released_rows)
    renewed_s1 = request.set if control == "release-plus-s1" else None
    changed = await request_buffer_env.cycle(Window(feedback=rows, s1=renewed_s1),
                              Expect(output=False, release=(old_index,)))
    before = slot_for(changed.before, task)
    after = slot_for(changed.after, task)
    if before is not None and after is not None:
        assert before.wait_mp == wait_mp
        assert after.wait_ms == next_dependency_mask(
            1 << old_index, rows, recompute_for=request if initial_wait else None,
        )
    if initial_wait:
        new = feedback((new_index, original))
        for _ in range(3):
            await request_buffer_env.cycle(Window(feedback=new), Expect(output=False, blocked=(task.uid,)))
        await request_buffer_env.cycle(Window(feedback=feedback((new_index, release(original)))),
                        Expect(output=False, release=(new_index,)))
    await drain(request_buffer_env, {task}, minimum=minimum)


@pytest.mark.scenario("S-SLOT-FLOW")
async def test_fourth_request_transfers_directly_in_parent_history(request_buffer_env):
    """Replay the bound 251-input projection 269-dut-95 through transactions.

    Restore the reset and held fields before 1094. Establish the three
    distinct same-set resident UIDs and qualify service. Parent Get W receives
    both DAT beats at 1074/1075. The later Get Z uses entry 1 at 1089 with a
    different tag. CP-SLOT uses that input history to exclude a W conflict and
    expects the SinkA Acquire W (source 67) to be accepted and transferred
    on the same edge, with its frozen 14 fields and no fourth-slot insertion
    in the next bound snapshot. Catch stale-generation blockage, insertion
    after direct transfer or a second W transfer. Drain all accepted UIDs.
    """
    await replay_fourth(request_buffer_env, "269-dut-95", offer_edge=1094,
                        dat_edges=(1074, 1075), release_edge=None)


@pytest.mark.scenario("S-SLOT-SHORT")
async def test_fourth_request_short_residence_uses_live_mshr_entry_one(request_buffer_env):
    """Replay 271-dut-0 from reset using its bound 251-input projection.

    Associate the parent Get accepted at 1065 (byte address 0x80100000,
    set 0, tag 0x2004) with the 1071 ordinary TXREQ and the same live,
    unreused generation. Decode ordinary TxnID [11]=[8]=0, slice [10:9]=0,
    and entry [7:0]=1. MSHRCtl gives that entry feedback row 1. At 1088 the
    only valid rows are 0/1/2/3 with reqTags 0x2001/0x2004/0x2002/0x2003,
    set 0 and no needRelease. With other reqTag and metaTag conflicts excluded,
    CP-SLOT predicts 1 << 1 = 0x0002. Accept that mask and reject the
    nonzero slot-derived 0x0008 through the same comparator. If other rows
    cannot be ruled out, limit the assertion to bit 1.

    Check W source 67 is really accepted without its target transfer at
    1088 and match its fourth-slot identity and first mask at 1089. Parent
    DAT DataIDs 0 and 2 at 1089/1090 establish history. The leaf sees MSHR
    feedback: check row 1 valid, both Grants and willFree at 1096, the
    dependency update at 1097, W's actual 14-field handoff at 1099 and
    source retirement at 1100. Derive ordinary clear-only windows and the
    candidate waitMP[1:0] == 01 recompute window from the input history.
    S-WAIT supplies the control where an old bit clears and a new bit must
    appear. Catch wrong index, premature transfer and early/late retirement.
    Drain all UIDs and check capacity and no replay. Leave exact slot, wait
    and retirement findings open without bound native observations. Parent
    DAT and final consumption remain outside the leaf observation.
    """
    await replay_fourth(request_buffer_env, "271-dut-0", offer_edge=1088,
                        dat_edges=(1089, 1090), release_edge=1096)


@pytest.mark.scenario("S-SLOT-LONG")
async def test_fourth_request_long_residence_releases_with_new_s1_feedback(request_buffer_env):
    """Replay 269-dut-96, restoring the bound input history from reset.

    Use this history's accepted A address, 1071 ordinary TXREQ, slice and live
    generation to derive the MSHR dependency before 1088. Match W's true
    ingress and 1089 slot identity, and compare the mask as far as all active
    inputs allow. Parent DAT DataIDs 0 and 2 arrive at 1134/1135. Track the
    actual valid willFree plus both Grants at 1141 together with new same-set
    s1, without conflating dependency release, pipeline waiting and service.
    Catch early W delivery or loss among other UIDs. Compare one W handshake
    after eligibility and permission, then retirement, capacity and exact UID
    drain. Internal phase needs current-build observation; the history's
    timer is a locator and the product service limit remains open.
    """
    await replay_fourth(request_buffer_env, "269-dut-96", offer_edge=1088,
                        dat_edges=(1134, 1135), release_edge=1141)


async def check_resident_dependencies(request_buffer_env, history, rotation, last_index):
    """Check the live parent block-to-entry binding while permuting leaf ingress."""
    parent = parent_transaction_history(history)
    get_addresses = {int(event[-1], 16) for event in parent
                     if event[1] == "A" and event[2].startswith("get_")}
    flights = {}
    for event in parent:
        if event[1] == "REQ":
            _, _, address_text, _, txn, _ = event
            address = int(address_text, 16)
            assert address not in flights
            flights[address] = OrdinaryFlight(txn, address, generation=0)
    assert flights.keys() == get_addresses
    active = {flight.location(): flight for flight in flights.values()}
    assert set(active) == {(0, lane) for lane in range(4)}

    windows = {index: window for index, window in parent_windows(history)
               if 1085 <= index <= last_index}
    requests = [windows[index].request for index in range(1085, 1089)]
    assert all(request is not None and request.opcode == 6 for request in requests)
    requests = requests[rotation:] + requests[:rotation]

    pending = set()
    received = {}
    released = set()
    for index, window in windows.items():
        blocked = tuple(uid(request) for lane, request in received.items() if lane not in released)
        if index < 1089:
            request = requests[index - 1085]
            address = (request.tag << 18) + (request.set << 8) + request.off
            flight = flights[address]
            _, lane = flight.location()
            expected = dependency_expectation(
                request, accepted_get_address=address, flight=flight, active=active,
                feedback=window.feedback,
            )

            edge = await request_buffer_env.cycle(replace(window, request=request),
                                   Expect(accept=True, output=False, blocked=blocked))
            task = request.task(uid(request))
            assert edge.accepted == task and expected.value == 1 << lane
            slot = slot_for(edge.after, task)
            assert slot is not None and edge.after.slots[index - 1085] == slot
            check_dependency_mask(expected, slot.wait_ms)
            pending.add(task)
            received[lane] = request
            continue

        freeing = {lane for lane, row in enumerate(window.feedback) if row.valid and row.will_free}
        edge = await request_buffer_env.cycle(window, Expect(accept=False, blocked=blocked))
        if edge.transferred is not None:
            assert edge.transferred in pending
            pending.remove(edge.transferred)
        released.update(freeing)
        for lane in freeing:
            assert window.feedback[lane].grant and window.feedback[lane].grant_last
            task = received[lane].task(uid(received[lane]))
            retired_dependency = slot_for(edge.after, task)
            assert retired_dependency is not None
            assert retired_dependency.wait_ms == 0

    assert released == set(received)
    await drain(request_buffer_env, pending, minimum=len(requests))


@pytest.mark.scenario("S-ADDR", "S-WAIT", "S-TARGET")
@pytest.mark.parametrize("rotation", [1, 2, 3])
async def test_frozen_mshr_addresses_feed_every_resident_slot(request_buffer_env, rotation):
    """Rotate dependent Acquires while preserving the observed producer feedback."""
    await check_resident_dependencies(request_buffer_env, "271-dut-0", rotation, last_index=1140)


@pytest.mark.scenario("S-SLOT-LONG", "S-RELEASE", "S-TARGET")
async def test_long_resident_slots_are_reusable_after_real_transfer(request_buffer_env):
    """Reuse all four slots after the observed long dependency and service windows."""
    await check_resident_dependencies(request_buffer_env, "269-dut-96", rotation=0, last_index=1180)
    residents = await fill(request_buffer_env, count=4)
    await drain(request_buffer_env, residents, minimum=8)


@pytest.mark.scenario("S-ADDR", "S-WAIT", "S-TARGET")
@pytest.mark.parametrize("control", ["match", "other-set", "other-tag"])
async def test_projected_ordinary_txreq_addresses_in_low_four_mshr_rows(request_buffer_env, control):
    """Project the observed low-four row history onto controlled DDR blocks.

    The accepted Get, ordinary TXREQ index, DAT beats and release schedule
    come from the frozen parent history. Address variants are leaf controls.
    """
    history = "271-dut-0"
    parent = parent_transaction_history(history)
    original_blocks = [int(event[-1], 16) for event in parent
                       if event[1] == "A" and event[2].startswith("get_")]
    windows = {index: window for index, window in parent_windows(history)
               if 1085 <= index <= 1138}
    wide = ((1 << 43) - 256) ^ (1 << 31)
    difference = {"match": 0, "other-set": 1 << 17, "other-tag": 1 << 27}[control]
    for generation, address_mask in enumerate((0, wide, wide ^ (1 << 31), 0)):
        flights = {}
        for edge, _, address_text, _, txn_id, _ in (e for e in parent if e[1] == "REQ"):
            address = int(address_text, 16)
            assert address in original_blocks and edge < 1085 and address not in flights
            flights[address] = OrdinaryFlight(txn_id, address ^ address_mask, generation)
        active = {flight.location(): flight for flight in flights.values()}
        assert set(active) == {(0, lane) for lane in range(4)}
        addresses = {location[1]: ordinary_slice_zero_get(flight.byte_address, 144)
                     for location, flight in active.items()}

        pending = set()
        dependent = {}
        for index, window in windows.items():
            rows = tuple(
                replace(value, set=addresses[lane].set, req_tag=addresses[lane].tag)
                if value.valid else value
                for lane, value in enumerate(window.feedback)
            )
            releasing = tuple(lane for lane, row_value in enumerate(rows)
                              if row_value.valid and row_value.will_free)
            blocked = tuple(task.uid for lane, task in dependent.items() if (0, lane) in active)
            for lane in releasing:
                live = active[0, lane]
                assert [event[3] for event in parent
                        if event[1] == "DAT" and event[2] == live.txn_id and event[0] < index] == [0, 2]
                assert rows[lane].grant and rows[lane].grant_last and not rows[lane].need_release
            if index < 1089:
                original = original_blocks[index - 1085]
                flight = flights[original]
                _, lane = flight.location()
                original_task = window.request
                assert (original_task.tag << 18) + (original_task.set << 8) == original
                offered_address = flight.byte_address ^ difference
                # This derived experiment uses a permitted identity mapping,
                # not the frozen parent's synthetic VA page or alias metadata.
                # Preserve its DCache source and accepted acquisition class.
                request = ordinary_slice_zero_acquire(offered_address, original_task.sourceId)
                assert (request.opcode, request.param, request.size, request.reqSource, request.needHint) == (
                    original_task.opcode, original_task.param, original_task.size,
                    original_task.reqSource, original_task.needHint,
                )
                identity = (0, request.sourceId, generation)
                task = request.task(identity)
                matched = control == "match"
                arrival = await request_buffer_env.cycle(
                    Window(request, feedback=rows),
                    Expect(accept=True, output=not matched, blocked=blocked,
                           target=None if matched else identity),
                )
                assert arrival.accepted == task
                if matched:
                    expected = dependency_expectation(
                        request, accepted_get_address=flight.byte_address, flight=flight,
                        active=active, feedback=rows,
                    )
                    assert expected.value == 1 << lane and arrival.transferred is None
                    check_dependency_mask(expected, slot_for(arrival.after, task).wait_ms)
                    pending.add(task)
                    dependent[lane] = task
                else:
                    assert address_conflicts(request, rows) == 0
                    assert arrival.transferred == task and arrival.after.occupancy == 0
                continue

            # The frozen flights share a set, as do their projected partners.
            # Preserve the observed MSHR writeback sequence on s1 and s2.
            s1 = addresses[0].set if window.s1 is not None else None
            s2 = window.s2
            s2 = replace(s2, set=addresses[0].set) if s2 is not None and s2.mshr_task else None
            checked = await request_buffer_env.cycle(
                Window(feedback=rows, s1=s1, s2=s2),
                Expect(accept=False, blocked=blocked, release=releasing),
            )
            if checked.transferred is not None:
                pending.remove(checked.transferred)
            for lane in releasing:
                active.pop((0, lane))
                if lane in dependent:
                    assert slot_for(checked.after, dependent[lane]).wait_ms == 0

        assert not active
        await drain(request_buffer_env, pending, minimum=(generation + 1) * len(original_blocks))


@pytest.mark.scenario("S-RESOURCE", "S-STORE", "S-TARGET")
async def test_ordinary_a_handoff_projects_current_s2_and_registered_s3_sets(request_buffer_env):
    """Replay the ordinary A handoff-to-s2 relation at distinct slice-zero sets."""
    original = dict(parent_windows("271-dut-0"))
    first = original[1063].request
    s2_from_a = original[1064].s2
    assert s2_from_a == PipelineTask(first.set, 1, False)
    for generation, set_index in enumerate((0, 0x3FF, 0, 0x155, 0x2AA, 0)):
        address = 0x8004_0000 + 256 * set_index
        a = ordinary_slice_zero_get(address, first.sourceId)
        a_uid = (0, a.sourceId, generation)
        transferred = await request_buffer_env.cycle(Window(a), Expect(accept=True, output=True, target=a_uid))
        assert transferred.transferred == a.task(a_uid)

        pending = set()
        peers = (address + (1 << 18), address ^ (1 << 8), address + (2 << 18))
        for index, candidate_address in enumerate(peers):
            # Include a same-set different tag and a different-set same tag.
            request = ordinary_slice_zero_get(candidate_address, 145 + index)
            identity = (0, request.sourceId, generation)
            edge = await request_buffer_env.cycle(
                Window(request, ready=False,
                       s2=replace(s2_from_a, set=a.set) if index == 0 else None),
                Expect(accept=True),
            )
            assert edge.accepted == request.task(identity) and edge.transferred is None
            assert edge.before.s3_valid is (index == 1)
            assert edge.after.s3_valid is (index == 0)
            assert slot_for(edge.after, edge.accepted) is not None
            pending.add(edge.accepted)

        await drain(request_buffer_env, pending, minimum=(generation + 1) * (1 + len(peers)))


@pytest.mark.scenario("S-HINT-NEW")
@pytest.mark.parametrize(("occupancy", "congested"), [
    (1, False), (1, True), (2, False), (2, True),
], ids=["one-twelve", "one-thirteen", "two-twelve", "two-thirteen"])
async def test_new_hint_uses_occupancy_and_previous_edge_congestion(request_buffer_env, occupancy, congested):
    """Pair a supported distinct-block Hint and a comparable SinkA Get.

    Hold target service and build one or two actual resident UIDs. Use
    other-set MSHRCtl and MainPipe valid counts to take registered congestion
    across 12/13 in both directions while avoiding same-set resource gating.
    For CP-THROTTLE, score pre-edge occupancy and prior-edge congestion from
    the input ledger. Compare actual acceptance, target and merge on both
    sides of the sampling edge and after retry. Catch current-edge gating,
    a swapped threshold or throttling the demand control. Drain every
    accepted UID. Unproven thresholds or feedback histories stay conditional.
    """
    residents = await fill(request_buffer_env, occupancy)
    quiet, high = congestion(12), congestion(13)
    previous = high if congested else quiet
    current = quiet if congested else high
    await request_buffer_env.cycle(Window(ready=False, feedback=previous), Expect(output=True))
    admitted = occupancy == 1 and not congested
    # Retire the old UID on the rising-count edge to keep occupancy at one.
    # The next Hint then isolates the registered count from the depth gate.
    old = next(iter(residents)) if admitted else None
    offer = await request_buffer_env.cycle(
        Window(HINT, ready=admitted, feedback=current),
        Expect(accept=admitted, output=True, target=old.uid if old else None),
    )
    assert offer.transferred == old
    if admitted:
        residents.remove(old)
        residents.add(HINT.task(uid(HINT)))
        other_hint = replace(HINT, sourceId=HINT.sourceId + 1, tag=HINT.tag + 1)
        rejected = await request_buffer_env.cycle(Window(other_hint, ready=False, feedback=current),
                                   Expect(accept=False, output=False))
        assert rejected.before.occupancy == 1 and rejected.before.congested is True
    elif occupancy == 1:
        retry = await request_buffer_env.cycle(Window(HINT, ready=False, feedback=current), Expect(accept=True))
        assert retry.accepted == offer.offered
        residents.add(retry.accepted)
    else:
        await request_buffer_env.cycle(Window(HINT, ready=False, feedback=current), Expect(accept=False))
    demand = get(5)
    demand_edge = await request_buffer_env.cycle(Window(demand, ready=False, feedback=current), Expect(accept=True))
    assert demand_edge.accepted == demand.task(uid(demand))
    residents.add(demand_edge.accepted)
    await drain(request_buffer_env, residents, minimum=len(residents))


@pytest.mark.scenario("S-HINT-RESIDENT")
async def test_resident_hint_waits_through_congestion_then_recovers(request_buffer_env):
    """Accept a supported Hint in low occupancy and low congestion.

    Hold service until a valid Hint candidate, add a different ordinary UID
    to reach occupancy two, then sample producer congestion from 12 to 13
    and back. CP-THROTTLE predicts existing occupancy alone leaves this UID
    eligible; the registered high count can withdraw it. Check valid and
    ready together, compare bound candidate/slot state where available and
    catch reapplying the entry rule or clearing the UID on withdrawal. After
    recovery compare a single actual Hint transfer and drain other UIDs.
    Exact cancellation phase and parent service remain gaps.
    """
    task = HINT.task(uid(HINT))
    await request_buffer_env.cycle(Window(HINT, ready=False), Expect(accept=True))
    await request_buffer_env.cycle(Window(ready=False), Expect(output=False))
    ordinary = get(0)
    second = await request_buffer_env.cycle(Window(ordinary, ready=False, feedback=congestion(12)),
                             Expect(accept=True, output=True, target=task.uid))
    high = await request_buffer_env.cycle(Window(ready=False, feedback=congestion(13)),
                           Expect(output=True, target=task.uid))
    assert high.transferred is None
    assert high.before.occupancy == 2 and high.before.congested is False
    assert high.after.congested is True
    withdrew = await request_buffer_env.cycle(Window(ready=False, feedback=congestion(13)),
                                Expect(output=False))
    assert withdrew.transferred is None and withdrew.dequeued is True
    assert slot_for(withdrew.after, task) is not None
    await request_buffer_env.cycle(Window(ready=False, feedback=congestion(12)))
    await drain(request_buffer_env, {task, second.accepted}, minimum=2)


@pytest.mark.scenario("S-HINT-DUP")
@pytest.mark.parametrize("control", [
    "resident", "resident-other-tag", "resident-other-set", "mshr", "other-tag",
    "other-set", "invalid", "not-acquire",
])
async def test_duplicate_hint_matches_full_block_and_producer_qualification(request_buffer_env, control):
    """Present a supported Hint against a resident UID or live MSHRCtl row.

    Pair same-block hits with same-set other tag, same-tag other set, invalid
    feedback and lack of isAcqOrPrefetch. Run under ordinary headroom and
    under the applicable capacity/throttle boundary with target blocked.
    CP-DUP predicts special admission without new residence from frozen
    address and producer qualifications. Check ingress, ordinary and merge
    together plus occupancy/recovery where observable. Catch false coalescing
    and allocation of a repeat. Drain old and ordinary accepted UIDs; track
    any candidate duplicate separately while parent disposition stays open.
    """
    hint = HINT
    lane = 6
    if control == "resident":
        old = replace(get(0), set=hint.set, tag=hint.tag)
        await request_buffer_env.cycle(Window(old, ready=False), Expect(accept=True))
        await request_buffer_env.cycle(Window(ready=False), Expect(output=False))
        edge = await request_buffer_env.cycle(Window(hint, ready=False),
                               Expect(accept=True, duplicate_hint=uid(old)))
        assert edge.transferred is None
        await drain(request_buffer_env, {old.task(uid(old))}, minimum=2)
        assert request_buffer_env.first_response(uid(hint)) is None
        return

    if control in {"resident-other-tag", "resident-other-set"}:
        old = replace(get(0), set=hint.set + (control == "resident-other-set"),
                      tag=hint.tag + (control == "resident-other-tag"))
        await request_buffer_env.cycle(Window(old, ready=False), Expect(accept=True))
        await request_buffer_env.cycle(Window(ready=False), Expect(output=False))
        edge = await request_buffer_env.cycle(Window(hint, ready=False),
                               Expect(accept=True, output=True, target=uid(old)))
        assert edge.accepted == hint.task(uid(hint)) and edge.transferred is None
        assert slot_for(edge.after, edge.accepted) is not None
        await drain(request_buffer_env, {old.task(uid(old)), edge.accepted}, minimum=2)
        return

    base = row(hint, acq_or_prefetch=True)
    match = {
        "mshr": base,
        "other-tag": replace(base, req_tag=base.req_tag + 1),
        "other-set": replace(base, set=base.set + 1),
        "invalid": replace(base, valid=False),
        "not-acquire": replace(base, acq_or_prefetch=False),
    }[control]
    duplicate = control == "mshr"
    held = not duplicate and match.valid and match.set == hint.set and match.req_tag == hint.tag
    edge = await request_buffer_env.cycle(
        Window(hint, ready=False, feedback=feedback((lane, match))),
        Expect(accept=True, output=False if held or duplicate else True,
               duplicate_mshr=lane if duplicate else None),
    )
    assert edge.accepted == hint.task(uid(hint)) and edge.transferred is None
    if held:
        await request_buffer_env.cycle(Window(feedback=feedback((lane, release(match)))),
                        Expect(output=False, release=(lane,)))
    await drain(request_buffer_env, set() if duplicate else {edge.accepted}, minimum=1)
    if duplicate:
        assert request_buffer_env.first_response(uid(hint)) is None


@pytest.mark.scenario("S-MERGE")
@pytest.mark.parametrize(("control", "lane"), [
    ("grants-00", 0), ("grants-01", 1), ("grants-10", 15), ("grants-11", 1),
    ("invalid", 1), ("other-set", 1), ("other-tag", 1), ("not-prefetch", 1),
    ("directory-hit", 1), ("already-merged", 1), ("n-to-b", 1), ("ingress-invalid", 1),
    ("acquire-perm", 1), ("b-to-t-on-n-to-b", 1), ("keyword", 1),
], ids=["grants-00", "grants-01", "grants-10", "grants-11", "invalid", "other-set",
        "other-tag", "not-prefetch", "directory-hit", "already-merged", "n-to-b",
        "ingress-invalid", "acquire-perm", "b-to-t-on-n-to-b", "keyword"])
async def test_merge_notice_matches_unique_prefetch_entry_and_six_fields(request_buffer_env, control, lane):
    """Pair supported SinkA Acquires with one live MSHRCtl prefetch generation.

    Use independent target identities at 0, 1 and 15. Vary Grant pairs
    00/01/10/11 within their legal histories and change valid, set, reqTag,
    isPrefetch, dirHit, mergeA and NtoT versus NtoB individually. Include
    a stable payload with ingress invalid. CP-MERGE derives the one-hot from
    identity and compares off, alias, vaddr, opcode, param and sourceId from
    the same frozen input whenever the notice is valid. Catch a wrong index,
    wrong field or notice on a near miss. Track ordinary handoff and residents
    separately, drain ordinary UIDs, and retain parent commit and clipping
    gaps. Cases with unproven reachability are conditional characterization.
    """
    request = ACQUIRE
    flight = prefetch(request)
    inactive = control == "ingress-invalid"
    change = {
        "grants-00": {},
        "grants-01": {"grant": True},
        "grants-10": {"grant_last": True},
        "grants-11": {"grant": True, "grant_last": True},
        "invalid": {"valid": False},
        "other-set": {"set": flight.set + 1},
        "other-tag": {"req_tag": flight.req_tag + 1},
        "not-prefetch": {"prefetch": False},
        "directory-hit": {"directory_hit": True},
        "already-merged": {"merge_a": True},
        "n-to-b": {"param": 0},
        "ingress-invalid": {},
        "acquire-perm": {},
        "b-to-t-on-n-to-b": {"param": 0},
        "keyword": {},
    }[control]
    flight = replace(flight, **change)
    if control == "n-to-b":
        request = replace(request, param=1)
    elif control == "b-to-t-on-n-to-b":
        request = replace(request, opcode=7, param=2)
    elif control == "keyword":
        request = replace(request, isKeyword=1)
    elif control == "acquire-perm":
        request = replace(request, opcode=7, param=1)
    rows = feedback((lane, flight))
    positive = control in {"grants-00", "grants-01", "grants-10", "acquire-perm", "keyword"}
    edge = await request_buffer_env.cycle(
        Window(None if inactive else request, ready=False, feedback=rows,
               idle_payload=request if inactive else None),
        Expect(accept=not inactive, output=False if inactive or positive else None,
               merge_mask=(1 << lane) if positive else 0),
    )
    assert edge.transferred is None
    if inactive:
        await drain(request_buffer_env, set(), minimum=0)
    elif positive:
        assert edge.accepted == request.task(uid(request)) and edge.merge_valid
        await drain(request_buffer_env, set(), minimum=1)
        assert request_buffer_env.first_response(uid(request)) is None
    else:
        assert edge.accepted == request.task(uid(request))
        if flight.valid and (flight.set, flight.req_tag) == (request.set, request.tag):
            await request_buffer_env.cycle(Window(feedback=feedback((lane, release(flight)))),
                            Expect(output=False, release=(lane,)))
        await drain(request_buffer_env, {edge.accepted}, minimum=1)


@pytest.mark.scenario("S-CHOOSE")
@pytest.mark.parametrize("release_order", [
    ((0,), (1, 2, 3)), ((0, 1), (2, 3)), ((2, 3), (0, 1)), ((0, 1, 2, 3), ()),
], ids=["one", "lower-pair", "upper-pair", "both-pairs"])
async def test_candidate_arbitration_advances_on_enqueue_within_each_group(request_buffer_env, release_order):
    """Use SinkA accepts plus controlled wait and service to build contenders.

    Pair empty and single-eligible windows with contention in slots 0/1,
    2/3 and across both groups. Include no-eligible edges, target stalls and
    replacement of an old candidate as another is enqueued. CP-CHOOSE uses
    the input-derived eligibility and history to characterize local selection
    and compares bound enqueue/dequeue and external handoff as separate
    events. Catch advancing on ready or on target transfer alone. Drain all
    serviceable UIDs once. Missing candidate observation leaves phase open;
    local scheduling experiments leave product fairness open.
    """
    empty = await request_buffer_env.cycle(Window(ready=True), Expect(accept=False, output=False))
    assert (empty.before.candidate, empty.enqueued, empty.dequeued) == (-1, -1, False)
    requests = [get(index) for index in range(4)]
    lanes = [row(request) for request in requests]
    held = feedback(*enumerate(lanes))
    all_tasks = {request.task(uid(request)) for request in requests}
    for request in requests:
        await request_buffer_env.cycle(Window(request, ready=False, feedback=held),
                        Expect(accept=True, output=False))
    for _ in range(2):
        await request_buffer_env.cycle(Window(ready=True, feedback=held), Expect(output=False))

    unlocked = set(release_order[0])
    rows = feedback(*((i, release(value) if i in unlocked else value)
                       for i, value in enumerate(lanes)))
    wake = await request_buffer_env.cycle(Window(ready=False, feedback=rows),
                           Expect(output=False, release=tuple(unlocked)))
    assert wake.enqueued == -1
    rows = feedback(*((i, value) for i, value in enumerate(lanes) if i not in unlocked))
    selected = await request_buffer_env.cycle(Window(ready=False, feedback=rows), Expect(output=False))
    assert selected.enqueued in unlocked
    assert selected.after.candidate == selected.enqueued
    selected_task = requests[selected.enqueued].task(uid(requests[selected.enqueued]))
    for _ in range(2):
        candidate = await request_buffer_env.cycle(Window(ready=False, feedback=rows), Expect(output=True))
        assert candidate.target == selected_task and candidate.enqueued == -1
        assert candidate.transferred is None and candidate.dequeued is False
    first = await request_buffer_env.cycle(Window(feedback=rows), Expect(output=True))
    assert first.transferred == selected_task and first.dequeued is True
    remaining_choices = unlocked - {selected.enqueued}
    if remaining_choices:
        assert first.enqueued in remaining_choices and first.after.candidate == first.enqueued
        if release_order[0] == (0, 1, 2, 3):
            assert first.enqueued // 2 != selected.enqueued // 2
    else:
        # The source slot is still live when the enqueue decision is made.
        # A same-slot snapshot may survive that decision, but must not deliver.
        assert first.enqueued in {-1, selected.enqueued}
        assert first.after.candidate == first.enqueued
        assert first.after.occupancy == len(requests) - 1
        stale = await request_buffer_env.cycle(Window(feedback=rows), Expect(accept=False, output=False))
        assert stale.transferred is None and stale.after.occupancy == first.after.occupancy

    all_tasks.remove(first.transferred)
    locked = release_order[1]
    if locked:
        rows = feedback(*((i, release(lanes[i])) for i in locked))
        released = await request_buffer_env.cycle(Window(feedback=rows), Expect(release=locked))
        if released.transferred is not None:
            assert released.transferred in all_tasks
            all_tasks.remove(released.transferred)
    await drain(request_buffer_env, all_tasks, minimum=4)


@pytest.mark.scenario("S-WITHDRAW")
@pytest.mark.parametrize(("ready", "lose"), [
    (False, True), (True, True), (False, False), (True, False),
], ids=["withdraw-stalled", "withdraw-ready", "eligible-stalled", "eligible-ready"])
async def test_ineligible_candidate_keeps_source_uid_at_either_ready_value(request_buffer_env, ready, lose):
    """Accept a supported Hint; hold RequestArb service until it is selected.

    Drive the producer congestion history that changes qualification and
    pair ready low and high at the loss of eligibility with a still-eligible
    control. CP-WITHDRAW follows the same frozen UID. Compare target valid
    and handshake with the offered service, and compare bound pre/post
    candidate and source-slot observations separately. Catch cancellation
    counted as delivery or source release. Restore eligibility, compare one
    matching transfer and drain all UIDs. Exact internal cancellation and
    the consumer withdrawal agreement remain open without their evidence.
    """
    task = HINT.task(uid(HINT))
    await request_buffer_env.cycle(Window(HINT, ready=False), Expect(accept=True))
    await request_buffer_env.cycle(Window(ready=False), Expect(output=False))
    held = await request_buffer_env.cycle(Window(ready=False, feedback=congestion(13 if lose else 12)),
                           Expect(output=True, target=task.uid))
    assert held.transferred is None
    compared = await request_buffer_env.cycle(
        Window(ready=ready, feedback=congestion(13 if lose else 12)),
        Expect(output=not lose, target=None if lose else task.uid),
    )
    assert compared.dequeued is (lose or ready)
    if lose:
        assert compared.transferred is None
        assert slot_for(compared.after, task) is not None
    else:
        assert compared.transferred == (task if ready else None)
        assert compared.after.occupancy == (0 if ready else 1)
    await drain(request_buffer_env, set() if compared.transferred else {task}, minimum=1)


@pytest.mark.scenario("S-RELEASE")
async def test_source_slot_retires_only_after_eligible_target_transfer(request_buffer_env):
    """Build selectable and waiting slots from distinct legal SinkA UIDs.

    Pair a service stall, a loss of qualification and real RequestArb
    acceptance. Include same-slot reselection and different-slot replacement
    histories when supported. CP-RELEASE uses the acceptance ledger and the
    same-edge candidate/target identity to compare post-edge retirement
    over consecutive windows. Catch early or late retirement, retirement of
    another UID and transfer from a stale snapshot. Compare capacity, drain
    each serviceable UID once and check silence. Exact source-slot timing
    requires a bound current-build observation.
    """
    residents = await fill(request_buffer_env, 4)
    blocked = await request_buffer_env.cycle(Window(ready=False), Expect(output=True))
    assert blocked.transferred is None
    newcomer = get(4)
    rejected = await request_buffer_env.cycle(Window(newcomer, ready=False),
                               Expect(accept=False, output=True, target=blocked.target.uid))
    assert rejected.transferred is None
    retired = await request_buffer_env.cycle(Window(newcomer), Expect(accept=False, output=True,
                                                       target=blocked.target.uid))
    assert retired.transferred == blocked.target
    assert retired.dequeued is True and retired.before.occupancy == 4
    assert retired.after.occupancy == 3
    assert all(slot.task != retired.transferred for slot in retired.after.slots)
    replacement = await request_buffer_env.cycle(Window(newcomer, ready=False), Expect(accept=True))
    assert replacement.accepted == newcomer.task(uid(newcomer))
    await drain(request_buffer_env, residents - {retired.transferred} | {replacement.accepted}, minimum=5)


@pytest.mark.scenario("S-RESET")
@pytest.mark.parametrize("state", ["empty", "partial", "full", "selected"])
async def test_isolated_reset_revokes_old_uids_before_new_epoch_service(request_buffer_env, state):
    """Build empty, partial, full-waiting and selected-candidate histories.

    Isolate SinkA and RequestArb around low-phase reset assertion. Establish
    nonzero registered congestion and s3 before reset, then feed a quiet
    positive edge. CP-RESET uses the input epoch and quiet history to compare
    low-phase loss of slot/candidate qualification separately from clocked
    feedback clearing. On recovery offer a supported task with a new payload
    and, in a control, the same source. Catch old payload or UID leakage,
    a repeated epoch transition, and conflation of the two reset phases.
    Compare and drain the new UID once; keep unobserved low-phase behavior
    and parent reset/first-window semantics open.
    """
    requests = [get(i) for i in range({"empty": 0, "partial": 1, "full": 4, "selected": 1}[state])]
    rows = feedback(*((i, row(request)) for i, request in enumerate(requests)))
    if state == "selected":
        rows = Window().feedback
    for request in requests:
        await request_buffer_env.cycle(Window(request, ready=False, feedback=rows), Expect(accept=True))
    if state == "selected":
        await request_buffer_env.cycle(Window(ready=False), Expect(output=False))
    loaded = list((i, row(request)) for i, request in enumerate(requests) if state != "selected")
    loaded.extend((i, row(get(i + 20))) for i in range(len(loaded), 13))
    prepared = await request_buffer_env.cycle(Window(ready=False, feedback=feedback(*loaded),
                                      s2=PipelineTask(77, 1, False)),
                               Expect(output=state == "selected"))
    assert prepared.after.occupancy == len(requests)
    assert (prepared.after.candidate >= 0) == (state == "selected")
    reset = await request_buffer_env.cycle(Window(reset=True, ready=False))
    assert reset.before.occupancy == 0 and reset.before.candidate == -1
    assert reset.after.occupancy == 0 and reset.after.candidate == -1
    assert (reset.before.congested, reset.before.s3_valid) == (True, True)
    assert (reset.after.congested, reset.after.s3_valid) == (False, False)
    assert reset.epoch == 1 and reset.transferred is None
    repeated = await request_buffer_env.cycle(Window(reset=True, ready=False))
    assert repeated.epoch == 1
    quiet = await request_buffer_env.cycle(Window(), Expect(accept=False, output=False))
    assert quiet.transferred is None
    new = replace(ACQUIRE, sourceId=requests[0].sourceId) if requests else ACQUIRE
    transferred = await request_buffer_env.cycle(Window(new), Expect(accept=True, target=uid(new, epoch=1)))
    assert transferred.accepted == transferred.transferred == new.task(uid(new, epoch=1))
    await request_buffer_env.finish(minimum=len(requests) + 1, observe_cycles=2)
