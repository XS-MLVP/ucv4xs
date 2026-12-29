"""Native Directory leaf scenarios on public-292ba8ef6 / DefaultConfig.

The verification spec separates the checked leaf response from OPEN producer,
consumer and array-access obligations. Expected payloads below come from the
explicit initialization and subsequent writes.
"""

from dataclasses import asdict, replace
from random import Random

import pytest

from suites.cache.l2.testbenches.directory.coverage import ReleaseDataHistory, WriteReadback
from suites.cache.l2.testbenches.directory.env.refill_phase_source import source8_first_lookup
from suites.cache.l2.testbenches.directory.env.release_data_source import load_release_data_readbacks
from suites.cache.l2.testbenches.directory.transactions import (
    ACQUIRE_BLOCK, PREFETCH_SOURCE8_LOOKUP, RELEASE, RELEASE_DATA,
    Metadata, MetaWrite, Read, TagWrite,
)


def _check_offer(offer, read, *, valid=True):
    e0 = offer.edge
    assert not e0.reset and e0.ordinary_request
    assert e0.read_valid == valid and e0.read_payload == read.identity
    if valid:
        assert e0.read_ready and offer.accepted_uid == (e0.epoch, e0.cycle)
    else:
        assert offer.accepted_uid is None


async def _finish(directory_env, start, *reads):
    """Match each monitored E1 and its receipt to the intended E0 through E3."""
    window = await directory_env.finish(start=start)
    assert tuple(window.reads()) == tuple(offer.edge.cycle for offer, *_ in reads)
    assert window.edges[-1].cycle == reads[-1][0].edge.cycle + 3
    assert all(not edge.replacement_valid for edge in window.edges)
    for offer, read, way, metadata in reads:
        _check_offer(offer, read)
        uid = offer.accepted_uid
        response = directory_env.response(uid)
        assert (response.edge.epoch, response.edge.cycle) == (uid[0], uid[1] + 1)
        assert (response.comparison.epoch, response.comparison.accepted_cycle) == uid
        expected = {"set": read.set_index, "replacer_info": read.replacer_info, "hit": way is not None}
        if way is not None:
            expected.update(tag=read.tag, way=way, way_oh=1 << way, meta=asdict(metadata))
        assert response.comparison.fields == expected.keys()
        assert {field: response.payload[field] for field in expected} == expected
    return window


async def _readback(directory_env, *entries, gap=0):
    """Offer known hits or misses in order, then drain the whole window."""
    start = directory_env.position
    reads = []
    for read, way, meta in entries:
        if reads and gap:
            await directory_env.idle(gap)
        reads.append((await directory_env.offer(read), read, way, meta))
    return await _finish(directory_env, start, *reads), tuple(offer.accepted_uid for offer, *_ in reads)


@pytest.mark.scenario("S-RESET-EPOCH")
async def test_first_ordinary_response_after_idle_reset(directory_env):
    prior = Read(13, 0xAF31)
    first = Read(12, 0x2155)
    meta = Metadata(state=1, accessed=1, alias=1)
    await directory_env.initialize_set(prior.set_index, {7: (prior.tag, meta)})
    _, (prior_uid,) = await _readback(directory_env, (prior, 7, meta))

    control_start = directory_env.position
    await directory_env.idle(516)
    await directory_env.initialize_set(first.set_index, {0: (first.tag, meta)})
    control_offer = await directory_env.offer(first)
    control = await _finish(directory_env, control_start, (control_offer, first, 0, meta))
    assert control_offer.accepted_uid[0] == prior_uid[0]
    assert all(not edge.reset for edge in control.edges)

    await _readback(directory_env, (prior, 7, meta))
    reset_start = directory_env.position
    await directory_env.reset()
    await directory_env.initialize_set(first.set_index, {0: (first.tag, meta)})
    first_offer = await directory_env.offer(first)
    reset = await _finish(directory_env, reset_start, (first_offer, first, 0, meta))
    assert first_offer.accepted_uid[0] == control_offer.accepted_uid[0] + 1
    assert [edge.reset for edge in reset.edges[:3]] == [True, True, False]
    for window in (control, reset):
        quiet = window.edges[:516]
        assert len(quiet) == 516
        assert all(not edge.read_valid and not edge.writes and edge.ordinary is None for edge in quiet)
    directory_env.coverage.sample_reset(reset, no_reset=control)


@pytest.mark.scenario("S-INGRESS-ACCEPT")
async def test_valid_low_payload_does_not_create_read_obligation(directory_env):
    read = Read(12, 0x2155)
    meta = Metadata(state=1, accessed=1)
    await directory_env.initialize_set(read.set_index, {0: (read.tag, meta)})

    start = directory_env.position
    quiet = await directory_env.offer(read, valid=False)
    _check_offer(quiet, read, valid=False)
    await directory_env.idle()
    accepted = await directory_env.offer(read)
    window = await _finish(directory_env, start, (accepted, read, 0, meta))
    assert accepted.edge.cycle == quiet.edge.cycle + 2
    assert window.edges[1].ordinary is None


@pytest.mark.scenario("S-INGRESS-ACCEPT", "S-RESP-FRAMING", "S-LOOKUP-HISTORY")
async def test_parent_prefetch_source8_first_lookup(directory_env):
    read = source8_first_lookup()
    await directory_env.initialize_set(read.set_index, {})

    start = directory_env.position
    quiet = await directory_env.offer(read, valid=False)
    _check_offer(quiet, read, valid=False)
    await directory_env.idle()
    accepted = await directory_env.offer(read)
    window = await _finish(directory_env, start, (accepted, read, None, None))
    assert window.edges[1].ordinary is None
    assert accepted.edge.cycle == quiet.edge.cycle + 2

    # A separate ordinary cold lookup follows the drained source8 obligation.
    await _readback(directory_env, (Read(read.set_index, read.tag), None, None))


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_parent_prefetch_source8_rejects_wrong_echo(directory_env):
    read = Read(561, 8256, PREFETCH_SOURCE8_LOOKUP)
    await directory_env.initialize_set(read.set_index, {})

    def wrong_source(sample):
        ordinary = sample.edge.ordinary
        if ordinary is None:
            return sample
        channel, opcode, source, prefetch = ordinary["replacer_info"]
        corrupted = dict(ordinary, replacer_info=(channel, opcode, source ^ 8, prefetch))
        return replace(sample, edge=replace(sample.edge, ordinary=corrupted))

    directory_env.set_selftest_filter(wrong_source)
    accepted = await directory_env.offer(read)
    _check_offer(accepted, read)
    with pytest.raises(AssertionError, match="ordinary response replacer_info mismatch"):
        await directory_env.finish()


@pytest.mark.scenario("S-INGRESS-ACCEPT", "S-ARRAY-ISOLATION")
@pytest.mark.uncertain(
    reason="Leaf read/write overlap is checked, but parent co-issue eligibility lacks a bound trace.",
    reference="docs/spec/verification/directory.md",
)
@pytest.mark.parametrize('read_set,write_set', [(12, 13), (13, 12)], ids=["read0-write1", "read1-write0"])
async def test_cross_bank_read_and_single_way_write(directory_env, read_set, write_set):
    read = Read(read_set, 0x2155)
    target = Read(write_set, 0xA123)
    other_way = Read(write_set, 0xB312)
    other_row = Read(write_set + 2, 0xC314)
    read_meta = Metadata(state=1, alias=3)
    original = Metadata(state=1, accessed=1, alias=1)
    updated = replace(original, alias=2)
    way_meta = Metadata(state=1, accessed=1)
    row_meta = Metadata(state=1, alias=2)
    # Use the same way as the write target to expose an erroneous bank select
    # even when the write's way mask is otherwise correct.
    await directory_env.initialize_set(read.set_index, {3: (read.tag, read_meta)})
    await directory_env.initialize_set(target.set_index, {3: (target.tag, original), 4: (other_way.tag, way_meta)})
    await directory_env.initialize_set(other_row.set_index, {3: (other_row.tag, row_meta)})

    history_start = directory_env.position
    _, baseline_uids = await _readback(
        directory_env, (target, 3, original), (read, 3, read_meta),
        (other_way, 4, way_meta), (other_row, 3, row_meta),
    )

    start = directory_env.position
    concurrent = await directory_env.offer(read, write=MetaWrite(target.set_index, 3, updated))
    (intent,) = concurrent.edge.writes
    assert (intent.epoch, intent.cycle) == concurrent.accepted_uid
    assert (intent.channel, intent.set_index, intent.way_mask, intent.data) == (
        "meta", target.set_index, 1 << 3, asdict(updated),
    )
    target_offer = await directory_env.offer(target)
    way_offer = await directory_env.offer(other_way)
    row_offer = await directory_env.offer(other_row)
    # Read the original bank again after the target and other controls have
    # returned. The concurrent E1 by itself may precede a misrouted write.
    bank_offer = await directory_env.offer(read)
    await _finish(
        directory_env, start, (concurrent, read, 3, read_meta), (target_offer, target, 3, updated),
        (way_offer, other_way, 4, way_meta), (row_offer, other_row, 3, row_meta),
        (bank_offer, read, 3, read_meta),
    )
    directory_env.require_readback(intent, target_offer.accepted_uid)
    evidence = WriteReadback(
        concurrent.edge, intent, directory_env.window(history_start), target_offer.accepted_uid[1],
        tuple(offer.accepted_uid[1] for offer in (way_offer, row_offer, bank_offer)), None,
    )
    baseline_cycles = tuple(uid[1] for uid in baseline_uids)
    assert directory_env.coverage.cross_bank_checked(evidence, baseline_cycles=baseline_cycles)
    # The concurrent response is insufficient without the later bank readback.
    incomplete = replace(evidence, sentinel_cycles=evidence.sentinel_cycles[:-1])
    assert not directory_env.coverage.cross_bank_checked(incomplete, baseline_cycles=baseline_cycles)
    # Producer eligibility is still OPEN-002/003; do not sample the formal bin.


@pytest.mark.scenario("S-ARRAY-ISOLATION")
async def test_endpoint_rows_keep_bank_and_row_sentinels_distinct(directory_env):
    sets = (0, 1, 2, 3, 1020, 1021, 1022, 1023)
    entries = {}
    for index, address in enumerate(sets):
        read = Read(address, 0x2135 + address)
        meta = Metadata(state=1, alias=index % 4, accessed=index // 4)
        entries[address] = read, 7, meta
        await directory_env.initialize_set(address, {7: (read.tag, meta)})

    window, uids = await _readback(directory_env, *(entries[address] for address in sets))
    cycles = {address: uid[1] for address, uid in zip(sets, uids, strict=True)}
    for target, row in ((0, 2), (1, 3), (1022, 1020), (1023, 1021)):
        directory_env.coverage.sample_array(
            window, target_cycle=cycles[target], bank_cycle=cycles[target ^ 1], row_cycle=cycles[row],
        )


@pytest.mark.scenario("S-RESP-FRAMING")
async def test_adjacent_and_bubbled_reads_conserve_accepted_uids(directory_env):
    first, second = Read(12, 0x2155), Read(13, 0x1346)
    first_meta = Metadata(state=1, alias=1)
    second_meta = Metadata(state=1, accessed=1, alias=2)
    await directory_env.initialize_set(first.set_index, {0: (first.tag, first_meta)})
    await directory_env.initialize_set(second.set_index, {7: (second.tag, second_meta)})

    for gap in (0, 1):
        start = directory_env.position
        a = await directory_env.offer(first)
        await directory_env.idle(gap)
        b = await directory_env.offer(second)
        assert b.edge.cycle == a.edge.cycle + gap + 1
        window = await _finish(directory_env, start, (a, first, 0, first_meta), (b, second, 7, second_meta))
        assert tuple(edge.cycle for edge in window.edges if edge.ordinary is not None) == (
            a.edge.cycle + 1, b.edge.cycle + 1,
        )


@pytest.mark.scenario("S-LOOKUP-HISTORY")
async def test_lookup_requires_matching_tag_and_valid_way(directory_env):
    hit0 = Read(0, 0x2155)
    hit7 = Read(1023, 0x3921)
    invalid = Read(0, 0x8123)
    different = Read(0, 0x20002155)
    other_bank, other_row = Read(1, different.tag), Read(2, different.tag)
    base = Metadata(state=1, accessed=1, alias=1)
    tail, bank_meta, row_meta = [replace(base, alias=alias) for alias in (2, 3, 0)]
    await directory_env.initialize_set(0, {0: (hit0.tag, base), 4: (invalid.tag, Metadata())})
    await directory_env.initialize_set(1023, {7: (hit7.tag, tail)})
    await directory_env.initialize_set(1, {7: (other_bank.tag, bank_meta)})
    await directory_env.initialize_set(2, {0: (other_row.tag, row_meta)})

    window, uids = await _readback(
        directory_env, (hit0, 0, base), (invalid, None, None), (different, None, None),
        (hit7, 7, tail), (other_bank, 7, bank_meta), (other_row, 0, row_meta),
    )
    assert tuple(window.reads()[uid[1]][2].lookup_history for uid in uids) == (
        "unique_hit", "invalid_same_tag", "different_tag", "unique_hit", "unique_hit", "unique_hit",
    )


async def _init_write_sentinels(directory_env, way):
    target = Read(12, 0x2155)
    original = Metadata(state=1, accessed=1, alias=1)
    other_way = 7 - way  # The way across the 3/4 boundary.
    other, bank, row = Read(12, 0x3155), Read(13, 0x4155), Read(14, 0x5155)
    way_meta = Metadata(state=1, alias=3)
    bank_meta = Metadata(state=1, accessed=1)
    row_meta = Metadata(state=1)
    await directory_env.initialize_set(12, {way: (target.tag, original), other_way: (other.tag, way_meta)})
    await directory_env.initialize_set(13, {way: (bank.tag, bank_meta)})
    await directory_env.initialize_set(14, {way: (row.tag, row_meta)})
    return target, original, ((other, other_way, way_meta), (bank, way, bank_meta), (row, way, row_meta))


@pytest.mark.scenario("S-WRITE-ISOLATION")
@pytest.mark.parametrize("way", [3, 4], ids=["way3", "way4"])
async def test_tag_only_update_preserves_metadata_and_unselected_entries(directory_env, way):
    target, original, sentinels = await _init_write_sentinels(directory_env, way)
    before, (before_uid,) = await _readback(directory_env, (target, way, original))
    new_read = replace(target, tag=0x20002155)
    edge = await directory_env.edge(write=TagWrite(target.set_index, way, new_read.tag))
    (intent,) = edge.writes

    after, (new_uid, old_uid, *sentinel_uids) = await _readback(
        directory_env, (new_read, way, original), (target, None, None), *sentinels,
    )
    directory_env.require_readback(intent, new_uid)
    directory_env.coverage.sample_write(
        WriteReadback(edge, intent, after, new_uid[1], tuple(uid[1] for uid in sentinel_uids), old_uid[1]),
        before, before_cycle=before_uid[1],
    )


@pytest.mark.scenario("S-WRITE-ISOLATION")
async def test_meta_only_update_preserves_tag_and_unselected_entries(directory_env):
    way = 3
    target, original, sentinels = await _init_write_sentinels(directory_env, way)
    before, (before_uid,) = await _readback(directory_env, (target, way, original))
    updated = replace(original, alias=2)
    edge = await directory_env.edge(write=MetaWrite(target.set_index, way, updated))
    (intent,) = edge.writes

    after, (new_uid, *sentinel_uids) = await _readback(directory_env, (target, way, updated), *sentinels)
    directory_env.require_readback(intent, new_uid)
    directory_env.coverage.sample_write(
        WriteReadback(edge, intent, after, new_uid[1], tuple(uid[1] for uid in sentinel_uids), None),
        before, before_cycle=before_uid[1],
    )


async def _random_read_window(directory_env, rng, *, hits, invalid, different):
    """Vary the order of checked reads and insert a sampled valid-low frame."""
    plans = [(hit, "unique_hit") for hit in hits]
    plans.extend([
        ((invalid, None, None), "invalid_same_tag"),
        ((different, None, None), "different_tag"),
    ])
    rng.shuffle(plans)
    # Retain adjacent accepts and vary where the bubble appears.
    bubble = rng.randrange(2, len(plans))
    start = directory_env.position
    reads = []
    for index, ((read, way, meta), _) in enumerate(plans):
        if index == bubble:
            # Present a known hit so accepting this frame would return a real response.
            quiet_read = rng.choice(hits)[0]
            _check_offer(await directory_env.offer(quiet_read, valid=False), quiet_read, valid=False)
        reads.append((await directory_env.offer(read), read, way, meta))

    window = await _finish(directory_env, start, *reads)
    assert all(edge.meta_writes == () for edge in window.edges)
    by_cycle = window.reads()
    uids = {}
    for (offer, read, _, _), (_, history) in zip(reads, plans, strict=True):
        uid = offer.accepted_uid
        assert by_cycle[uid[1]][2].lookup_history == history
        uids[read] = uid
    return uids


@pytest.mark.random
@pytest.mark.scenario(
    "S-LOOKUP-HISTORY", "S-ARRAY-ISOLATION", "S-RESP-FRAMING",
    "S-WRITE-ISOLATION", "S-INGRESS-ACCEPT",
)
@pytest.mark.parametrize("bank", (0, 1), ids=("bank0", "bank1"))
async def test_random_ordinary_history(directory_env, directory_toffee_run_seed, bank):
    """Sample the existing Get and isolated-write leaf behavior in both banks."""
    rng = Random(directory_toffee_run_seed)
    # Spaced interior targets leave each target's adjacent row independent.
    rows = [0, 511, *rng.sample(range(2, 510, 3), 6)]
    rng.shuffle(rows)
    tag_bits = [0, 1, 7, 10, 14, 20, 24, 29]
    rng.shuffle(tag_bits)
    ways = rng.sample(range(8), 8)
    directory_env.observe_meta_writes()

    for row, way, bit in zip(rows, ways, tag_bits, strict=True):
        set_index = 2 * row + bank
        neighbor_row = row - 1 if row == 511 else row + 1
        tag = rng.getrandbits(30)
        target = Read(set_index, tag)
        changed_tag = replace(target, tag=tag ^ (1 << bit))
        invalid = replace(target, tag=tag ^ (1 << ((bit + 1) % 30)))
        other = replace(target, tag=tag ^ (1 << ((bit + 2) % 30)))
        bank_peer = Read(set_index ^ 1, tag)
        row_peer = Read(2 * neighbor_row + bank, tag)
        other_way, invalid_way = rng.sample([candidate for candidate in range(8) if candidate != way], 2)
        alias, updated_alias, other_alias, row_alias = rng.sample(range(4), 4)
        original = Metadata(state=1, alias=alias, accessed=rng.randrange(2))
        updated = replace(original, alias=updated_alias)
        other_meta = replace(original, alias=other_alias)
        bank_meta = replace(original, accessed=1 - original.accessed)
        row_meta = replace(original, alias=row_alias)
        sentinels = ((other, other_way, other_meta), (bank_peer, way, bank_meta), (row_peer, way, row_meta))
        print(
            f"Directory ordinary history seed={directory_toffee_run_seed} bank={bank} row={row} "
            f"way={way} tag={tag:#010x} changed_bit={bit}"
        )

        await directory_env.initialize_set(set_index, {
            way: (target.tag, original),
            other_way: (other.tag, other_meta),
            invalid_way: (invalid.tag, Metadata()),
        })
        await directory_env.initialize_set(bank_peer.set_index, {way: (bank_peer.tag, bank_meta)})
        await directory_env.initialize_set(row_peer.set_index, {way: (row_peer.tag, row_meta)})

        await _random_read_window(
            directory_env, rng, hits=((target, way, original), *sentinels), invalid=invalid, different=changed_tag,
        )
        tag_write = TagWrite(set_index, way, changed_tag.tag)
        meta_write = MetaWrite(set_index, way, updated)
        expected_read, expected_miss, expected_meta = target, changed_tag, original
        for write in rng.sample((tag_write, meta_write), 2):
            edge = await directory_env.edge(write=write)
            (intent,) = edge.writes
            if isinstance(write, TagWrite):
                expected_read, expected_miss = changed_tag, target
                assert edge.meta_writes == ()
            else:
                expected_meta = updated
                (access,) = edge.meta_writes
                assert (access.bank, access.row, access.way_mask) == (bank, row, 1 << way)

            uids = await _random_read_window(
                directory_env, rng, hits=((expected_read, way, expected_meta), *sentinels),
                invalid=invalid, different=expected_miss,
            )
            directory_env.require_readback(intent, uids[expected_read])


@pytest.mark.scenario("S-ERROR-META")
@pytest.mark.uncertain(
    reason="Leaf error mark readback and paired error are checked, but nonzero producer domains are OPEN-005.",
    reference="docs/spec/verification/directory.md",
)
@pytest.mark.parametrize("mark", ["tag_err", "data_err"], ids=["tag-mark", "data-mark"])
async def test_metadata_marks_read_back_independently_of_ordinary_error(directory_env, mark):
    target, neighbor = Read(12, 0x2155), Read(12, 0x3155)
    original = Metadata(state=1, accessed=1, alias=1)
    other_meta = Metadata(state=1, alias=3)
    updated = replace(original, **{mark: 1})
    await directory_env.initialize_set(12, {3: (target.tag, original), 4: (neighbor.tag, other_meta)})
    start = directory_env.position
    _, (before_uid, neighbor_uid) = await _readback(directory_env, (target, 3, original), (neighbor, 4, other_meta))

    edge = await directory_env.edge(write=MetaWrite(12, 3, updated))
    (intent,) = edge.writes
    _, (after_uid, after_neighbor_uid) = await _readback(directory_env, (target, 3, updated), (neighbor, 4, other_meta))
    assert before_uid[0] == neighbor_uid[0] == intent.epoch == after_uid[0] == after_neighbor_uid[0]
    assert before_uid[1] < neighbor_uid[1] < intent.cycle < after_uid[1] < after_neighbor_uid[1]
    evidence = WriteReadback(edge, intent, directory_env.window(start), after_uid[1], (after_neighbor_uid[1],), None)
    comparison_cycles = dict(
        before_cycle=before_uid[1], before_neighbor_cycle=neighbor_uid[1], neighbor_cycle=after_neighbor_uid[1],
    )
    # Field receipts alone cannot authorize a paired error comparison.
    assert not directory_env.coverage.metadata_marks_checked(evidence, **comparison_cycles)
    directory_env.require_error_invariance(intent, before_uid, after_uid)
    for uid, peer in ((before_uid, after_uid), (after_uid, before_uid)):
        receipt = directory_env.response(uid).comparison
        assert "error" in receipt.fields and peer in receipt.error_peers
    evidence = replace(evidence, readback=directory_env.window(start))
    assert directory_env.coverage.metadata_marks_checked(evidence, **comparison_cycles)
    # Keep the producer-qualified mark coverage obligation open.


@pytest.mark.scenario("S-INGRESS-ACCEPT", "S-ARRAY-ISOLATION")
@pytest.mark.parametrize('read_set,write_set', [(13, 12), (12, 13)], ids=["edge1136", "edge1149"])
async def test_parent_release_overlaps_other_bank_acquire(directory_env, read_set, write_set):
    """Project the 1136→1149 and 1149→1161 qualified parent histories onto Directory."""
    acquired = Metadata(state=2, clients=1, accessed=1)
    released = Metadata(state=3, accessed=1)
    concurrent = Read(read_set, 8256, ACQUIRE_BLOCK)
    target = Read(write_set, 8256, ACQUIRE_BLOCK)
    release = Read(write_set, 8256, RELEASE)
    other_way, other_row = Read(write_set, 0xB312), Read(write_set + 2, 0xC314)
    way_meta, row_meta = Metadata(state=1, accessed=1), Metadata(state=1, alias=2)
    await directory_env.initialize_set(read_set, {0: (concurrent.tag, released)})
    await directory_env.initialize_set(write_set, {0: (target.tag, acquired), 1: (other_way.tag, way_meta)})
    await directory_env.initialize_set(other_row.set_index, {0: (other_row.tag, row_meta)})
    directory_env.observe_meta_writes()

    start = directory_env.position
    _, baselines = await _readback(
        directory_env, (target, 0, acquired), (concurrent, 0, released),
        (other_way, 1, way_meta), (other_row, 0, row_meta), gap=2,
    )
    overlap_start = directory_env.position
    c_offer = await directory_env.offer(release)
    await directory_env.idle()
    a_offer = await directory_env.offer(concurrent, write=MetaWrite(write_set, 0, released))
    assert a_offer.edge.cycle == c_offer.edge.cycle + 2
    (intent,) = a_offer.edge.writes
    assert (intent.epoch, intent.cycle) == a_offer.accepted_uid
    assert (intent.channel, intent.set_index, intent.way_mask, intent.data) == (
        "meta", write_set, 1, asdict(released),
    )
    await _finish(directory_env, overlap_start, (c_offer, release, 0, acquired), (a_offer, concurrent, 0, released))
    # Keep the parent readback offset. Separate the added leaf-only control
    # reads from the replacement write of the preceding AcquireBlock hit.
    readback_offset = 13 if write_set == 12 else 12
    await directory_env.idle(readback_offset - 4)
    _, (target_uid, *controls) = await _readback(
        directory_env, (target, 0, released), (other_way, 1, way_meta),
        (other_row, 0, row_meta), (concurrent, 0, released), gap=2,
    )
    assert target_uid[1] == intent.cycle + readback_offset
    directory_env.require_readback(intent, target_uid)
    evidence = WriteReadback(
        a_offer.edge, intent, directory_env.window(start), target_uid[1], tuple(uid[1] for uid in controls), None,
    )
    qualification = dict(baseline_cycles=tuple(uid[1] for uid in baselines), release_cycle=c_offer.edge.cycle)
    assert directory_env.coverage.cross_bank_checked(evidence, **qualification)
    assert not directory_env.coverage.cross_bank_checked(
        replace(evidence, sentinel_cycles=evidence.sentinel_cycles[:-1]), **qualification,
    )

    # A duplicated write to the other bank can be invisible in these readbacks.
    (access,) = a_offer.edge.meta_writes
    wrong_bank = replace(a_offer.edge, meta_writes=(access, replace(access, bank=read_set & 1)))
    tampered = replace(evidence.readback, edges=tuple(
        wrong_bank if frame.cycle == wrong_bank.cycle else frame for frame in evidence.readback.edges
    ))
    assert not directory_env.coverage.cross_bank_checked(
        replace(evidence, edge=wrong_bank, readback=tampered), **qualification,
    )
    directory_env.coverage.sample_cross_bank(evidence, **qualification)


async def _release_data_history(directory_env, bit, *, readbacks=None):
    target = Read(12, 8256, ACQUIRE_BLOCK)
    neighbor = Read(12, 8257, ACQUIRE_BLOCK)
    release = Read(12, 8256, RELEASE_DATA)
    acquired = Metadata(state=2, clients=1, accessed=1)
    cold = Metadata(state=3, accessed=1)
    released = Metadata(dirty=1, state=3, accessed=1, data_err=bit)
    await directory_env.initialize_set(12, {1: (target.tag, acquired), 0: (neighbor.tag, cold)})
    directory_env.observe_meta_writes()

    start = directory_env.position
    _, (before_uid, before_neighbor_uid) = await _readback(directory_env, (target, 1, acquired), (neighbor, 0, cold))
    release_start = directory_env.position
    c_offer = await directory_env.offer(release)
    await directory_env.idle()
    edge = await directory_env.edge(write=MetaWrite(12, 1, released))
    (intent,) = edge.writes
    assert intent.cycle == c_offer.accepted_uid[1] + 2
    assert (intent.channel, intent.set_index, intent.way_mask, intent.data) == ("meta", 12, 2, asdict(released))
    target_readback, neighbor_readback = (target, neighbor) if readbacks is None else readbacks
    await directory_env.idle(3)
    target_offer = await directory_env.offer(target_readback)
    await directory_env.idle(16)
    neighbor_offer = await directory_env.offer(neighbor_readback)
    assert target_offer.edge.cycle == intent.cycle + 4
    assert neighbor_offer.edge.cycle == intent.cycle + 21
    await _finish(
        directory_env, release_start, (c_offer, release, 1, acquired),
        (target_offer, target_readback, 1, released), (neighbor_offer, neighbor_readback, 0, cold),
    )
    target_uid, neighbor_uid = target_offer.accepted_uid, neighbor_offer.accepted_uid
    directory_env.require_readback(intent, target_uid)
    return ReleaseDataHistory(
        WriteReadback(edge, intent, directory_env.window(start), target_uid[1], (neighbor_uid[1],), None),
        before_uid[1], before_neighbor_uid[1], c_offer.accepted_uid[1],
    )


@pytest.mark.scenario("S-ERROR-META")
async def test_parent_release_data_marks_only_selected_way(directory_env):
    clean = await _release_data_history(directory_env, 0)
    await directory_env.reset()
    marked = await _release_data_history(directory_env, 1)

    assert not directory_env.coverage.release_data_pair_checked(clean, marked)
    clean, marked = directory_env.compare_release_data_errors(clean, marked)
    assert directory_env.coverage.release_data_pair_checked(clean, marked)

    def changed_history(*, edges=None, comparisons=None, **write_updates):
        window = marked.write.readback
        return replace(marked, write=replace(
            marked.write,
            readback=replace(
                window, edges=window.edges if edges is None else edges,
                comparisons=window.comparisons if comparisons is None else comparisons,
            ),
            **write_updates,
        ))

    window = marked.write.readback
    target_cycle = marked.write.target_cycle
    wrong_peer = changed_history(comparisons=tuple(
        replace(receipt, error_peers=frozenset({(clean.write.intent.epoch, clean.before_cycle)}))
        if receipt.accepted_cycle == target_cycle else receipt for receipt in window.comparisons
    ))
    assert not directory_env.coverage.release_data_pair_checked(clean, wrong_peer)
    assert not directory_env.coverage.release_data_pair_checked(clean, changed_history(sentinel_cycles=()))

    target_frame = next(frame for frame in window.edges if frame.cycle == target_cycle + 1)
    forged_meta = dict(target_frame.ordinary["meta"], dirty=0)
    assert not directory_env.coverage.release_data_pair_checked(clean, changed_history(edges=tuple(
        replace(frame, ordinary=dict(frame.ordinary, meta=forged_meta))
        if frame == target_frame else frame for frame in window.edges
    )))
    forbidden = replace(marked.write.intent, data=dict(marked.write.intent.data, tag_err=1))
    write_frame = replace(marked.write.edge, writes=(forbidden,))
    illegal_readback = replace(target_frame, ordinary=dict(target_frame.ordinary, meta=forbidden.data))
    assert not directory_env.coverage.release_data_pair_checked(clean, changed_history(
        edge=write_frame, intent=forbidden,
        edges=tuple(
            write_frame if frame.cycle == write_frame.cycle else
            illegal_readback if frame.cycle == target_frame.cycle else frame
            for frame in window.edges
        ),
    ))
    directory_env.coverage.sample_release_data_pair(clean, marked)

    # Return to the exact clean producer history after the marked epoch.
    # Every entry is explicitly initialized again; no assumption about
    # storage retention across reset enters the readback expectation.
    await directory_env.reset()
    clean_again = await _release_data_history(directory_env, 0)
    assert clean_again.write.intent.epoch == marked.write.intent.epoch + 1
    for first_cycle, repeat_cycle in zip(clean.read_cycles, clean_again.read_cycles, strict=True):
        first = directory_env.response((clean.write.intent.epoch, first_cycle))
        repeated = directory_env.response((clean_again.write.intent.epoch, repeat_cycle))
        assert repeated.payload["error"] == first.payload["error"]

    # Compare the qualified state-3 target with a separately initialized
    # ordinary state-1 entry in the same lane, then check the original
    # producer-qualified target and neighbor are still intact.
    ordinary = Read(14, 0x2155)
    ordinary_meta = Metadata(state=1, accessed=1)
    await directory_env.initialize_set(ordinary.set_index, {1: (ordinary.tag, ordinary_meta)})
    await _readback(
        directory_env, (ordinary, 1, ordinary_meta),
        (Read(12, 8256, ACQUIRE_BLOCK), 1, Metadata(dirty=1, state=3, accessed=1)),
        (Read(12, 8257, ACQUIRE_BLOCK), 0, Metadata(state=3, accessed=1)),
        gap=2,
    )


@pytest.fixture(scope="module")
def parent_release_readbacks():
    return load_release_data_readbacks()


@pytest.mark.scenario("S-ERROR-META")
async def test_parent_release_data_ordinary_readback_context(parent_release_readbacks, directory_env):
    """Check the exact A readback context after each producer-qualified C write."""
    clean = await _release_data_history(directory_env, 0, readbacks=parent_release_readbacks)
    await directory_env.reset()
    marked = await _release_data_history(directory_env, 1, readbacks=parent_release_readbacks)

    clean_cycles = (clean.write.target_cycle, *clean.write.sentinel_cycles)
    marked_cycles = (marked.write.target_cycle, *marked.write.sentinel_cycles)
    for clean_cycle, marked_cycle in zip(clean_cycles, marked_cycles, strict=True):
        first = directory_env.response((clean.write.intent.epoch, clean_cycle))
        second = directory_env.response((marked.write.intent.epoch, marked_cycle))
        assert first.payload["error"] == second.payload["error"]


@pytest.mark.selftest
@pytest.mark.envcheck
async def test_release_data_pair_rejects_changed_ordinary_error(directory_env):
    def corrupt_error(sample):
        actual = sample.edge.ordinary
        if actual is None or not actual["meta"]["data_err"]:
            return sample
        return replace(sample, edge=replace(sample.edge, ordinary=dict(actual, error=actual["error"] ^ 1)))

    directory_env.set_selftest_filter(corrupt_error)
    clean = await _release_data_history(directory_env, 0)
    await directory_env.reset()
    marked = await _release_data_history(directory_env, 1)

    with pytest.raises(AssertionError, match=r"ordinary response error \(baseline .*\) mismatch"):
        directory_env.compare_release_data_errors(clean, marked)


@pytest.mark.scenario("S-LOOKUP-HISTORY", "S-WRITE-ISOLATION", "S-ARRAY-ISOLATION")
@pytest.mark.parametrize("bank", (0, 1), ids=("bank0", "bank1"))
async def test_walk_address_and_tag_bits(directory_env, bank):
    """Distinguish every address and tag bit using ordinary single-way histories."""
    # Each row receives a distinct tag; the zero row and opposite-bank peer
    # detect address aliasing even when a misplaced write keeps the same way.
    base_set = bank
    peer_set = bank ^ 1
    base = Metadata(state=1)
    peer = Read(peer_set, 0x12345)
    peer_meta = Metadata(state=1, alias=3, accessed=1)
    await directory_env.initialize_set(peer_set, {0: (peer.tag, peer_meta)})
    entries = [
        (Read(2 * row + bank, 0x1000 + row), 0, base)
        for row in (0, *(1 << bit for bit in range(9)), 511)
    ]
    for read, way, meta in entries:
        await directory_env.initialize_set(read.set_index, {way: (read.tag, meta)})
    await _readback(directory_env, *entries, (peer, 0, peer_meta))

    directory_env.observe_meta_writes()
    for read, way, meta in entries[1:]:
        updated = replace(meta, alias=1, accessed=1)
        intent = await directory_env.write_intent(MetaWrite(read.set_index, way, updated))
        _, (uid, *_) = await _readback(
            directory_env, (read, way, updated), entries[0], (peer, 0, peer_meta),
            (Read(base_set, read.tag), None, None),
        )
        directory_env.require_readback(intent, uid)
    await _readback(directory_env, entries[0], *((read, way, replace(meta, alias=1, accessed=1))
                                      for read, way, meta in entries[1:]), (peer, 0, peer_meta))

    # All eight ways are valid and have unique tags. Each way has a distinct
    # repeated 3-bit tag pattern. Changing one selected way across the full
    # tag range cannot alias a peer: intermediate tags also remain unique.
    # Use one-bit excursions, returning to the known baseline each time.
    base_tags = [sum(way << shift for shift in range(0, 30, 3)) for way in range(8)]
    metas = [Metadata(state=1, alias=way % 4, accessed=way // 4) for way in range(8)]
    await directory_env.initialize_set(base_set, {way: (tag, metas[way]) for way, tag in enumerate(base_tags)})
    current = [(Read(base_set, tag), way, metas[way]) for way, tag in enumerate(base_tags)]
    row_read, _, row_meta = entries[1]
    row_meta = replace(row_meta, alias=1, accessed=1)
    await _readback(directory_env, *current, (peer, 0, peer_meta), (row_read, 0, row_meta))

    # A set with a sole invalid slot is a legal ordinary lookup history.
    # Check every stored tag as either a unique hit or invalid-same-tag miss.
    # The ordinary miss's victim payload remains outside the checked fields.
    for invalid_way in range(8):
        sparse_set = 2 * (100 + invalid_way) + bank
        await directory_env.initialize_set(sparse_set, {
            way: (tag, Metadata() if way == invalid_way else metas[way])
            for way, tag in enumerate(base_tags)
        })
        sparse_reads = [
            (Read(sparse_set, tag), None, None) if way == invalid_way else
            (Read(sparse_set, tag), way, metas[way])
            for way, tag in enumerate(base_tags)
        ]
        _, uids = await _readback(directory_env, *sparse_reads, *current)
        assert directory_env.response(uids[invalid_way]).comparison.lookup_history == "invalid_same_tag"

    for way in range(8):
        original, _, meta = current[way]
        # With a different valid tag in every lane, both stale reads and
        # accidental writes to another lane are distinguishable.
        other = current[(way + 1) % 8]
        for bit in range(30):
            changed = replace(original, tag=original.tag ^ (1 << bit))
            for before, after in ((original, changed), (changed, original)):
                intent = await directory_env.write_intent(TagWrite(base_set, way, after.tag))
                _, (uid, *_) = await _readback(
                    directory_env, (after, way, meta), (before, None, None), other,
                    (peer, 0, peer_meta), (row_read, 0, row_meta),
                )
                directory_env.require_readback(intent, uid)

        # Restrict metadata to the existing ordinary state/alias/accessed
        # leaf profile. Change one field bit at a time and reconnect the
        # write receipt to the selected way's independent readback.
        for updated in (replace(meta, alias=meta.alias ^ 1),
                        replace(meta, alias=meta.alias ^ 2),
                        replace(meta, accessed=1 - meta.accessed), meta):
            edge = await directory_env.edge(write=MetaWrite(base_set, way, updated))
            (intent,) = edge.writes
            (access,) = edge.meta_writes
            assert (access.bank, access.row, access.way_mask) == (bank, 0, 1 << way)
            _, (uid, *_) = await _readback(
                directory_env, (original, way, updated), other, (peer, 0, peer_meta),
                (row_read, 0, row_meta),
            )
            directory_env.require_readback(intent, uid)
        await _readback(directory_env, *current, (peer, 0, peer_meta), (row_read, 0, row_meta))
