"""Filter training and shared query templates using the native env fixture.

Build filter history with public Training frames and sending history with
Detection plus TLB/PMP peer frames. The monitor must expose the indicated
branch handshakes and bank operations on the same clock. Capture every
edge around overlaps. Advance past setup only after confirming its events.
"""

import pytest

from suites.cache.l2.testbenches.cdp_prefetcher.checker import FilterHistory
from suites.cache.l2.testbenches.cdp_prefetcher.env.traffic import (
    PHYSICAL_PAGE, accept_candidate, close_filter, expect_candidate_handoffs, filter_edge,
    filter_training, send_filter_training, start_filter, train_hot_vpn,
)
from suites.cache.l2.testbenches.cdp_prefetcher.transactions import CycleInputs, TlbResponse


@pytest.mark.scenario("SC-CDP-FILTER-TRAIN")
async def test_filter_training_uses_target_key_and_saturates_counter(cdp_prefetcher_env):
    """Compare demand and eviction keys, allocation, and boundary updates.

    Stimulus and history
    After sweep, use distinct demand/eviction tag and set fields
    in filtering Training. Establish visible hot/cold histories. Pair
    hit/miss with eviction/non-eviction and exercise a single increment or
    decrement at counts 0, 1, 2 and 3. Keep wrong-tag and wrong-group controls.

    Expected behavior and basis
    O-CDP-HISTORY/BITS/ISOLATION associate the update with the
    original fields and preserve unaffected word slices. Allocation rules,
    counter seeds and saturation are CP-CDP-FILTER-TRAIN candidates. Independent
    filter key, counting and victim policy are still missing.

    First valid observation and binding
    Capture FtTrainPipeline dequeue and shared query
    handshake, then S3 proposal, filterTable.trainFire and actual three-bank
    addresses/masks/write words. Confirm updates with subsequent valid reads.

    Completion budget
    Allow 256 driven edges per history and 128 drain edges.
    Reconcile each no-write, actual write or blocked identity without
    duplicating a consumer or confusing an unselected way with a victim.
    """
    history = await start_filter(cdp_prefetcher_env)
    tag, index = 0xCAFE, 0xC1
    items = [filter_training("allocate", tag, index, evict=True)]
    items.extend(filter_training(f"decrement-{i}", tag, index) for i in range(2))
    items.extend(filter_training(f"increment-{i}", tag, index, evict=True, used=False) for i in range(4))
    items.append(filter_training("decrement-from-three", tag, index))
    items.extend((filter_training("wrong-tag", tag ^ 0x100, index),
                  filter_training("wrong-group", tag ^ 0x4, index),
                  filter_training("neighbor-offset", tag, index + 64)))
    await send_filter_training(cdp_prefetcher_env, history, *items)
    await close_filter(cdp_prefetcher_env, history)
    assert [item.uid for _, item in history.ingress.taken] == [item.uid for item in items]
    count_writes = [(uid, (word >> (2 * (offset % 32))) % 4)
                    for _, uid, bank, _, _, offset, word in history.writes
                    if bank == 1 + offset // 32]
    assert count_writes[:8] == list(zip((item.uid for item in items[:8]), (1, 0, 0, 1, 2, 3, 3, 2)))
    assert not any(uid in ("wrong-tag", "wrong-group") for _, uid, *_ in history.writes)


@pytest.mark.scenario("SC-CDP-FILTER-QUERY-OWNER")
async def test_shared_filter_response_follows_previous_accepted_owner(cdp_prefetcher_env):
    """Exercise each query alone and consecutive changes of ownership.

    Stimulus and history
    After all banks initialize, prepare two distinct nonzero group
    words via controlled Training. Drive FtTrainPipeline and SentUnit queries
    singly, then both orders of back-to-back accepts, contention and bubbles.
    Arrange SentUnit through detection, a real TLB handshake and clean response.

    Expected behavior and basis
    O-CDP-EVENT/HISTORY/BITS use actual accept owner and known group
    data for exclusive routing. CP-CDP-FILTER-QUERY sets candidate n+1 consume
    and branch masking. First contender preference and fairness are unconfirmed.

    First valid observation and binding
    At n bind ftQueryArb branch valid/ready, shared set and
    accept, chosen and registered ftQueryChosen. At n+1 compare table valid,
    four tags/valids/counter words, both masked branches and actual consumers.

    Completion budget
    Within 256 edges reach both owner changes. Close each accept
    on its own consumer edge and check two idle edges for phantom responses.
    Current chosen and old table data without acceptance create no new UID.
    """
    history = await start_filter(cdp_prefetcher_env)
    await train_hot_vpn(cdp_prefetcher_env, initialize=False)
    await send_filter_training(cdp_prefetcher_env, history, filter_training("row-before", 0xCAFE, 0xC1, evict=True),
                               filter_training("other-row-before", 0xCAFA, 0xC1, evict=True))
    uid, _ = await accept_candidate(cdp_prefetcher_env, history=history)
    response = TlbResponse(uid.uid, PHYSICAL_PAGE)
    expect_candidate_handoffs(cdp_prefetcher_env, uid.uid, response, (0x3040, 0x3080, 0x30C0))
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(translation=response, l2_ready=True))
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(enable=True, l2_ready=True,
                      filtering=filter_training("owner-overlap-a", 0xCAFA, 0x81)))
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(enable=True, l2_ready=True,
                      filtering=filter_training("owner-overlap-b", 0xCAFE, 0x81)))
    await close_filter(cdp_prefetcher_env, history, l2_ready=True)
    owners = [owner for _, owner, _, _ in history.accepted]
    assert owners.count("send") == 3 and owners.count("train") == 4, owners
    assert any(first != second for first, second in zip(owners, owners[1:]))
    assert all(result[3] and result[4] for result in history.results)


@pytest.mark.scenario("SC-CDP-FILTER-QUERY-WRITE")
async def test_filter_training_write_blocks_only_new_query(cdp_prefetcher_env):
    """Compare simultaneous training write and returned older query.

    Stimulus and history
    After initialization, arrange an accepted query followed by a
    distinguishable sending query racing a valid S3 training write. Repeat
    the newer query in a bank-ready, no-write window using the same group.

    Expected behavior and basis
    O-CDP-EVENT/HISTORY keep the previous consumer obligation.
    Blocking by write valid and array readiness are CP-CDP-FILTER-QUERY
    candidates. Train valid and real writing may differ. No independent
    peer priority or progress rule is available.

    First valid observation and binding
    At n bind shared/branch valid and ready, all three
    bank read ready signals, io_trainReq_valid, trainFire and actual bank
    strobes. Tie any n+1 consumer to its real previous accept.

    Completion budget
    Find the overlap within 256 edges. Check no extra response for
    the blocked request at n+1, and close it once after actual acceptance in
    a further 128-edge retry window. The earlier response must still arrive.
    """
    history = await start_filter(cdp_prefetcher_env)
    first = filter_training("write-first", 0xCAFE, 0xC1, evict=True)
    later = [filter_training(f"query-{i}", 0xCAFA - i * 4, 0xC1, evict=True) for i in range(5)]
    blocked_writes = []
    for item in (first, *later, *(None for _ in range(24))):
        sample = await filter_edge(cdp_prefetcher_env, history, CycleInputs(enable=item is not None, filtering=item))
        pre = sample.internal_before
        if pre["query"]["valid"] and pre["table"]["train_write"]:
            assert not pre["query"]["ready"]
            assert all(not pre[f"bank{i}_read"]["ready"] for i in range(3))
            assert all(pre[f"bank{i}"]["en"] and pre[f"bank{i}"]["write"] and pre[f"bank{i}"]["mask"]
                       for i in range(3))
            blocked_writes.append(sample.edge)
    assert blocked_writes
    await close_filter(cdp_prefetcher_env, history)
    assert len(history.accepted) == 6
    assert len(history.writes) == 18
    assert any(proposal and not sweep for _, proposal, sweep, _ in history.blocks), history.blocks
    assert all(any(accepted > edge for accepted, _, _, _ in history.accepted)
               for edge, proposal, sweep, _ in history.blocks if proposal and not sweep)


@pytest.mark.scenario("SC-CDP-FILTER-QUERY-SWEEP")
async def test_metadata_sweep_blocks_filter_query_without_train_write(cdp_prefetcher_env):
    """Separate bank-not-ready blocking from explicit training-write blocking.

    Stimulus and history
    Reset with MBIST and hold inactive. Compare quiet sweep with
    an early local Training probe timed to present a query before the last
    metadata write while S3 write valid is low. Continue through read recovery.

    Expected behavior and basis
    O-CDP-EVENT/HISTORY track actual accepts. CP-CDP-FILTER-QUERY
    and CP-CDP-RESET-LOCAL predict metadata bank blocks query during sweep.
    Early production legality and release guarantees remain OPEN-RESET.

    First valid observation and binding
    On the offered query edge at sweep tail bind metadata
    and both count-bank ready, S3 train valid and branch/shared valid/ready.
    Capture registered ownership and confirm the actual first post-sweep accept.

    Completion budget
    Observe 64 sweep edges and up to 32 after them. Demand one
    exclusive consumer for each real accept and no response for unaccepted
    edges, accounting for an earlier accept. Mark an unreached offer as a gap.
    """
    history = await start_filter(cdp_prefetcher_env, sweep_edges=58)
    local = filter_training("sweep-tail", 0xC012, 0x81, evict=True)
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(enable=True, filtering=local))
    await close_filter(cdp_prefetcher_env, history)
    assert [row for _, row in history.sweep] == list(range(64))
    assert any(sweep and not proposal for _, proposal, sweep, _ in history.blocks), history.blocks
    assert len(history.accepted) == 1
    assert history.accepted[0][0] > history.sweep[-1][0]
    assert history.accepted[0][3] == local


@pytest.mark.scenario("SC-CDP-FILTER-TRAIN", "SC-CDP-FILTER-QUERY-OWNER")
async def test_functional_sram_boundary_rows_and_both_counter_halves(cdp_prefetcher_env):
    """Check real three-bank writes and reads with distinct row, way and counter histories."""
    history = await start_filter(cdp_prefetcher_env)
    tags = (0x13579B, 0xACE864, 0x55AAAA, 0xAA5555)
    counts = {}
    known_ways = {}

    def item(uid, row, tag, offset, *, increment):
        physical_tag = (tag << 8) | (row << 2) | (offset // 16)
        set_index = (offset % 16) * 64 + 1
        return filter_training(uid, physical_tag, set_index, evict=increment, used=not increment)

    def check_way(bank, row, tag, data):
        if bank == 0:
            assert data == (1 << 24) | tag, (row, tag, data)
            return
        half = (bank - 1) * 32
        for pos, expected in enumerate(counts[row, tag][half:half + 32]):
            if expected is not None:
                assert (data >> (pos * 2)) % 4 == expected, (row, tag, half + pos, data, expected)

    def check_readback(row, observed):
        for tag, way in known_ways.get(row, {}).items():
            for bank, (word, width) in enumerate(zip(observed, (25, 64, 64), strict=True)):
                check_way(bank, row, tag, (word >> (width * way)) % (1 << width))

    async def update(row, tag, offset, increment, serial, expected_count=None):
        key = (row, tag)
        already_live = key in counts
        training = item(f"bank-update-{serial}", row, tag, offset, increment=increment)
        first = len(history.writes)
        first_read = len(history.readbacks)
        await send_filter_training(cdp_prefetcher_env, history, training)
        new = history.writes[first:]
        readbacks = history.readbacks[first_read:]
        assert len(readbacks) == 1 and readbacks[0][1] == row
        check_readback(row, readbacks[0][2])

        # The independent saturation bound establishes 3 after three increments.
        # Leave allocation-time counter seeds outside this oracle.
        row_counts = counts.setdefault(key, [None] * 64)
        row_counts[offset] = expected_count
        assert new and all(uid == training.uid and actual_row == row and actual_offset == offset
                           for _, uid, _, actual_row, _, actual_offset, _ in new)
        ways = {way for _, _, _, _, way, _, _ in new}
        assert len(ways) == 1
        way, = ways
        owners = known_ways.setdefault(row, {})
        if already_live:
            assert way == owners[tag]
            assert 1 + offset // 32 in {bank for _, _, bank, *_ in new}
        else:
            assert way not in owners.values()
            owners[tag] = way
            assert {bank for _, _, bank, *_ in new} == {0, 1, 2}
        for _, _, bank, _, _, _, data in new:
            check_way(bank, row, tag, data)

    serial = 0
    for row in range(64):
        placements = zip(tags, (0, 31, 32, 63), strict=True) if row in (0, 63) else ((tags[0], row),)
        for tag, offset in placements:
            await update(row, tag, offset, True, serial)
            serial += 1
    for offset in range(64):
        row = 0 if offset % 2 == 0 else 63
        tag = tags[offset % len(tags)]
        # Decrement again at zero to prove the saturating no-op branch for every offset.
        for increment, value in ((True, None), (True, None), (True, 3), (False, 2),
                                 (False, 1), (False, 0), (False, 0)):
            await update(row, tag, offset, increment, serial, value)
            serial += 1

    for row in (0, 63):
        probe_tag = 0x112233
        await send_filter_training(cdp_prefetcher_env, history, item(f"row-final-{row}", row, probe_tag, 0, increment=False))
        _, observed_row, observed = history.readbacks[-1]
        assert observed_row == row
        check_readback(row, observed)
    for _ in range(2):
        await filter_edge(cdp_prefetcher_env, history)
    history.require_complete()
    assert len(history.ingress.accepted) == len(history.consumed) == serial + 2
    assert not history.ingress.rejected
    print("functional SRAM rows, boundary ways, compared updates",
          len(known_ways), [known_ways[row] for row in (0, 63)], serial)

    # Start with empty metadata again. Distinguish neighboring rows even
    # at the same offset, without choosing the DUT's way or a fifth victim.
    history = FilterHistory()
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(reset=True))
    for _ in range(66):
        await filter_edge(cdp_prefetcher_env, history)
    counts.clear()
    known_ways.clear()
    first_serial = serial
    for row in range(64):
        for index, tag in enumerate(tags):
            await update(row, tag ^ row, (0, 31, 32, 63)[index], True, serial)
            serial += 1
        assert set(known_ways[row].values()) == set(range(4))

    # Each new read checks every known slice from the previous sweep.
    # Three increments on a live cell establish saturation from any seed.
    for turn, (increment, expected) in enumerate((
        (True, None), (True, None), (True, 3), (False, 2),
        (False, 1), (False, 0), (False, 0), (True, 1),
    )):
        for row in (range(63, -1, -1) if turn % 2 else range(64)):
            for index in (2, 0, 3, 1):
                await update(row, tags[index] ^ row, (0, 31, 32, 63)[index],
                             increment, serial, expected)
                serial += 1

    await close_filter(cdp_prefetcher_env, history, budget=2)
    assert len(history.ingress.accepted) == len(history.consumed) == serial - first_serial
    assert not history.ingress.rejected
    assert len(counts) == 64 * 4


@pytest.mark.scenario("SC-CDP-FILTER-TRAIN", "SC-CDP-FILTER-QUERY-OWNER")
@pytest.mark.parametrize("second", [0xFFFFFE, 0xFFFFF7, 0xCA], ids=["even", "odd", "match"])
async def test_four_known_tags_on_send_and_training_reads(cdp_prefetcher_env, second):
    """Route four known metadata words, with and without a matching send tag."""
    history = await start_filter(cdp_prefetcher_env)
    await train_hot_vpn(cdp_prefetcher_env, initialize=False)
    row_key = 0xCAFE & 0xFF
    tags = (0xFFFFFF, second, 0xFFFFFD, 0xFFFFFB)
    for index, tag in enumerate(tags):
        # The low set bits are transported through the FIFO but select the same counter.
        index_bits = 0xCB if second == 0xCA else 0xC1
        item = filter_training(f"known-{index}", (tag << 8) | row_key, index_bits, evict=True)
        await send_filter_training(cdp_prefetcher_env, history, item)
    assert len({way for _, _, bank, _, way, _, _ in history.writes if bank == 0}) == 4
    if second == 0xCA:
        # Select the known matching line and drive its counter down to zero.
        for n in range(3):
            await send_filter_training(cdp_prefetcher_env, history, filter_training(f"cool-{n}", 0xCAFE, 0xC1))
        owner, = [way for _, uid, bank, _, way, _, _ in history.writes
                  if uid == "known-1" and bank == 0]
        assert all(way == owner for _, uid, _, _, way, _, _ in history.writes if uid.startswith("cool-"))
    start = len(history.readbacks)
    await send_filter_training(cdp_prefetcher_env, history, filter_training("train-read", 0xCAFE, 0x81))
    uid, _ = await accept_candidate(cdp_prefetcher_env, history=history)
    response = TlbResponse(uid.uid, PHYSICAL_PAGE)
    expect_candidate_handoffs(cdp_prefetcher_env, uid.uid, response, (0x3040, 0x3080, 0x30C0))
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(translation=response, l2_ready=True))
    await close_filter(cdp_prefetcher_env, history, l2_ready=True)
    assert [owner for _, owner, _, _ in history.accepted[start:]] == ["train", "send", "send", "send"]
    assert len(history.results) == 3 and all(entry[3] and entry[4] for entry in history.results)
    for _, row, words in history.readbacks[start:]:
        assert row == row_key >> 2
        if second == 0xCA:
            assert (words[0] >> (25 * owner)) & 0x1FFFFFF == 0x10000CA
            assert (words[2] >> (64 * owner + 6)) & 3 == 0
        assert {(words[0] >> (25 * way)) & 0x1FFFFFF for way in range(4)} == {
            (1 << 24) | tag for tag in tags
        }


@pytest.mark.scenario("SC-CDP-FILTER-QUERY-OWNER")
async def test_known_way1_filter_query_uses_matching_row(cdp_prefetcher_env):
    """Query a row whose real allocation landed in way 1 and compare the handoff."""
    history = await start_filter(cdp_prefetcher_env)
    await train_hot_vpn(cdp_prefetcher_env, initialize=False)
    row_key = 0xFE
    rows = (0xFFFFFF, 0xCA, 0xFFFFFD, 0xFFFFFB)
    items = tuple(
        filter_training(f"way-row-{index}", (row << 8) | row_key, 0xC1, evict=True)
        for index, row in enumerate(rows)
    )
    for item in items:
        await send_filter_training(cdp_prefetcher_env, history, item)

    ways = {uid: way for _, uid, bank, _, way, _, _ in history.writes if bank == 0}
    assert set(ways) == {item.uid for item in items}
    assert set(ways.values()) == set(range(4))
    target_uid = next(uid for uid, way in ways.items() if way == 1)
    target = next(item for item in items if item.uid == target_uid)

    uid, _ = await accept_candidate(cdp_prefetcher_env, history=history, response_uid="way1-query")
    response = TlbResponse(uid.uid, target.evict_tag << 16)
    expect_candidate_handoffs(cdp_prefetcher_env, uid.uid, response, (0x3040, 0x3080, 0x30C0))
    await filter_edge(cdp_prefetcher_env, history, CycleInputs(translation=response, l2_ready=True))
    await close_filter(cdp_prefetcher_env, history, l2_ready=True)
    assert history.results and all(result[3] and result[4] for result in history.results)
