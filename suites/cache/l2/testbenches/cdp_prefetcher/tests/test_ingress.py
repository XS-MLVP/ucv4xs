"""Detection and training ingress scenarios for the native CDP fixture.

Use env.reset() and env.cycle(CycleInputs(...)) with tagged Detection and
Training inputs. The public snapshot records offers. Bind queue events
read-only in the same monitor before using them for commit/consume checks.
Budgets below are per replay after initialization.
"""

from dataclasses import replace

import pytest

from suites.cache.l2.testbenches.cdp_prefetcher.checker import DetectionHistory, TrainingHistory
from suites.cache.l2.testbenches.cdp_prefetcher.env.traffic import (
    detect_edge, detection, drain_detection, filter_training, select_detection, select_internal, training,
)
from suites.cache.l2.testbenches.cdp_prefetcher.transactions import CycleInputs, Detection


@pytest.mark.scenario("SC-CDP-DETECT-GATE")
async def test_detection_qualification_and_enable_preserve_backlog(cdp_prefetcher_env):
    """Compare single-edge detection qualification and withdrawal of enable.

    Stimulus and history
    After startup, leave at least two slots free. Tag both halves of
    each 64-byte line. Pair hit/source 9/depth 1 or 3 with a single changed
    field, and miss/depth 0 with miss/nonzero depth. Withdraw enable with old
    halves queued and a distinguishable new attempt.

    Expected behavior and basis
    O-CDP-BITS/HISTORY compare committed halves to the raw input in
    lane order. Qualification and old/new gating are CP-CDP-DETECT-ADMIT
    candidates. OPEN-INGRESS and OPEN-ENCODING still lack producer rules.

    First valid observation and binding
    On the offer edge sample lane writes and logical tail
    advance in detectTrigQueueSeq_0..3, then the actual DetectPipeline grant.

    Completion budget
    Drain within 128 edges, then check two quiet arbitration edges.
    Every committed half is consumed once. A rejected UID must never dequeue.
    """
    history = select_detection(cdp_prefetcher_env)
    await cdp_prefetcher_env.reset()
    await cdp_prefetcher_env.advance(64)
    cases = (
        (detection("hit-d1", 0, 1, depth=1, source=9, hit=True), True, True),
        (detection("disabled-miss", 0, 2), False, False),
        (detection("wrong-source", 0, 3, depth=1, source=8, hit=True), True, False),
        (detection("wrong-hit-depth", 0, 4, depth=2, source=9, hit=True), True, False),
        (detection("hit-d3", 0, 5, depth=3, source=9, hit=True), True, True),
        (detection("wrong-miss-depth", 0, 6, depth=1), True, False),
        (detection("miss-d0", 0, 7), True, True),
    )
    for item, enable, expected in cases:
        await detect_edge(cdp_prefetcher_env, history, item, enable=enable)
        assert history.writes[-1][1:] == (item.uid, (int(expected),) * 2, 2 * expected)
    await drain_detection(cdp_prefetcher_env, history, 12)
    assert [half.uid for _, half in history.consumed] == [
        item.uid for item, _, expected in cases if expected for _ in range(2)
    ]
    print("DETECT-GATE physical writes/commit", history.writes,
          "dequeue", [(edge, half.uid, half.half) for edge, half in history.consumed])


@pytest.mark.scenario("SC-CDP-DETECT-CAPACITY")
async def test_detection_partial_write_and_full_with_dequeue(cdp_prefetcher_env):
    """Distinguish physical half writes from logical queue submission.

    Stimulus and history
    Use repeated tagged Detection pulses and four-lane contention
    to reach empty and 0/1/2 free slots. Replay the same packet with a full
    queue with and without real dequeue. Include empty-to-nonempty transfer.

    Expected behavior and basis
    O-CDP-BITS/HISTORY track the old head and submitted half IDs.
    CP-CDP-DETECT-ADMIT predicts no commit after a low-half-only write and no
    new write at pre-edge full even with dequeue. Production loss rules are open.

    First valid observation and binding
    Sample each targeted queue's pre-edge occupancy, two
    write enables and granted dequeue, then its post-edge pointer movement.

    Completion budget
    Reach each state within 128 edges and drain within another 128.
    Compare old head/order and reject extra partial or full-attempt identities.
    A state never reached through traffic remains an explicit precondition gap.
    """
    history = select_detection(cdp_prefetcher_env)
    await cdp_prefetcher_env.reset()
    await cdp_prefetcher_env.advance(64)
    for pulse in range(18):
        packets = tuple(detection(f"burst{pulse}/lane{lane}", lane, 100 + pulse * 4 + lane)
                        for lane in range(4))
        await detect_edge(cdp_prefetcher_env, history, *packets)
    await drain_detection(cdp_prefetcher_env, history, 40)
    assert (8, False, (1, 1), 2) in history.boundaries
    assert any(free == 1 and writes == (1, 0) and commit == 0
               for free, _, writes, commit in history.boundaries), history.boundaries
    for takes_head in (False, True):
        assert (0, takes_head, (0, 0), 0) in history.boundaries, history.boundaries
    assert len(history.committed) >= 32
    print("DETECT-CAPACITY boundaries", sorted(history.boundaries),
          "physical writes/commit", history.writes,
          "dequeue", [(edge, half.uid, half.half) for edge, half in history.consumed])


@pytest.mark.scenario("SC-CDP-TRAIN-FIFO")
async def test_vpn_and_filter_training_keep_separate_ordered_histories(cdp_prefetcher_env):
    """Compare both training FIFO streams from actual commit to consumer.

    Stimulus and history
    After sweep, send tagged Training through vpn and filtering
    separately from empty, then with nonfull simultaneous enqueue/dequeue.
    Pair both ports in one local frame and withdraw enable with work queued.

    Expected behavior and basis
    O-CDP-EVENT/HISTORY/BITS compare actual commits in branch order.
    VPN consumes vaddr/hit/pf_source. Filter consumes demand/evict tag and set
    plus filter_hit/filter_evict. No bypass and the 135-bit packing are local
    candidates. OPEN-INGRESS needs the simultaneous production rule and
    OPEN-ENCODING needs the contract for cropped fields.

    First valid observation and binding
    On each offer edge sample vpnTrainReqBuf and
    filterTrainReqBuf do_enq/do_deq and the valid consumer fields.

    Completion budget
    Within 128 more edges compare each committed entry exactly
    once and check two empty edges for duplicate or cross-branch consumption.
    """
    select_internal(cdp_prefetcher_env, "vpn", "filter", "vpn_storage", "filter_storage")
    await exercise_training_fifo_history(cdp_prefetcher_env, set_control=False)
    await exercise_training_fifo_history(cdp_prefetcher_env, set_control=True)

    # Known line addresses preserve the low 14 bits of each VA/PA pair.
    # Compare FIFO storage at dequeue, independent of downstream use.
    await cdp_prefetcher_env.reset()
    await cdp_prefetcher_env.advance(64)
    vpn, filtering = TrainingHistory("vpn"), TrainingHistory("filter")
    for index, (tag, row) in enumerate(((0x8000, 0), (0x19000, 0x208), (0x8000, 0))):
        vpn_item = training(f"vpn-pa-{index}", tag=tag, set_index=row,
                            address=0x4000 + (row % 256) * 64)
        filter_row = 0x22 if index == 1 else 0
        filter_item = replace(filter_training(f"filter-va-{index}", 0x8001, filter_row),
                              vaddr=0x8000 // 64 + filter_row)
        for cycle in range(8):
            frame = (CycleInputs(enable=True, vpn=vpn_item, filtering=filter_item)
                     if cycle == 0 else CycleInputs())
            sample = await cdp_prefetcher_env.cycle(frame)
            vpn.observe(sample, frame.vpn)
            filtering.observe(sample, frame.filtering)
            assert not sample.before.tlb_request and not sample.before.l2_request
    for history in (vpn, filtering):
        history.require_complete()
        assert len(history.taken) == 3 and not history.rejected
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)


async def exercise_training_fifo_history(cdp_prefetcher_env, *, set_control):
    await cdp_prefetcher_env.reset()
    await cdp_prefetcher_env.advance(64)
    vpn, filtering = TrainingHistory("vpn"), TrainingHistory("filter")
    a = training("vpn-a", address=0x3040)
    b = training("vpn-b", address=0x2203040)
    c = training("vpn-c", address=0x3040)
    fa = filter_training("filter-a", 0xCAFE, 0x81, evict=True)
    fb = filter_training("filter-b", 0xCAFA, 0xC1, evict=True, used=False)
    fc = filter_training("filter-c", 0xCAF6, 0x101)
    # Keep the eviction set and all other training fields identical.
    fd = replace(fc, uid="filter-d", set=fc.set ^ (1 << 3))
    extra_frames = (CycleInputs(enable=True, filtering=fd),) if set_control else ()
    expected_filter = (fa, fb, fc, fd) if set_control else (fa, fb, fc)
    frames = (
        CycleInputs(enable=True, vpn=a),
        CycleInputs(enable=True, filtering=fa),
        CycleInputs(enable=True, vpn=b, filtering=fb),
        CycleInputs(enable=True, vpn=c, filtering=fc),
        *extra_frames,
        CycleInputs(vpn=training("disabled-vpn"), filtering=filter_training("disabled-filter", 1, 0)),
    )
    for frame in (*frames, *(CycleInputs() for _ in range(28))):
        sample = await cdp_prefetcher_env.cycle(frame)
        vpn.observe(sample, frame.vpn)
        filtering.observe(sample, frame.filtering)
    for history, expected, rejected in ((vpn, (a, b, c), "disabled-vpn"),
                                         (filtering, expected_filter, "disabled-filter")):
        history.require_complete()
        assert tuple(item for _, item in history.taken) == expected
        assert [item.uid for _, item in history.rejected] == [rejected]
        assert any(count < 8 and take and write for count, take, write, _ in history.states)
        print(history.branch, "commit", [(edge, item.uid) for edge, item in history.accepted],
              "consume", [(edge, item.uid) for edge, item in history.taken])
    for _ in range(2):
        quiet = await cdp_prefetcher_env.cycle()
        assert not quiet.before.tlb_request and not quiet.before.l2_request


@pytest.mark.scenario("SC-CDP-TRAIN-FULL")
async def test_full_training_branch_cannot_borrow_same_edge_dequeue_slot(cdp_prefetcher_env):
    """Exercise independent admission at the seven- and eight-entry boundary.

    Stimulus and history
    Create natural VPN conflict or filter-query blocking using
    distinct Training pulses. Fill only one branch. Compare eight entries
    with and without true dequeue, and seven with same-edge dequeue.

    Expected behavior and basis
    O-CDP-HISTORY compares branch-local commit and dequeue order.
    CP-CDP-TRAIN-ADMIT predicts rejection at pre-edge full and allows the
    nonfull overlap. OPEN-INGRESS still lacks production drop/retry permission.

    First valid observation and binding
    On the attempt edge capture both FIFOs' pre-edge
    counts, do_enq/do_deq and the old consumer payload.

    Completion budget
    Allow 256 edges to reach the boundary, then 128 to drain.
    Record unreached history and reconcile both branches without treating
    a dropped offer as either a commit or a later consumption.
    """
    select_internal(cdp_prefetcher_env, "vpn", "filter")
    await cdp_prefetcher_env.reset()
    await cdp_prefetcher_env.advance(64)
    vpn, filtering = TrainingHistory("vpn"), TrainingHistory("filter")
    first_full_take = None
    for edge in range(100):
        # After the full/dequeue case, leave seven entries for one conflict
        # window. The same-key control reoffers on the next eligible edge.
        gap = first_full_take is not None and first_full_take < edge < first_full_take + 5
        v = training(f"burst-{edge}", address=0x3040 + (edge % 24) * 64) if edge < 42 and not gap else None
        f = filter_training("filter-control", 0xCAFE, 0xC1) if edge == 14 else None
        sample = await cdp_prefetcher_env.cycle(CycleInputs(enable=True, vpn=v, filtering=f))
        vpn.observe(sample, v)
        filtering.observe(sample, f)
        if first_full_take is None and (8, True, False, True) in vpn.states:
            first_full_take = edge
    for history in (vpn, filtering):
        history.require_complete()
    for take in (False, True):
        assert (8, take, False, True) in vpn.states, vpn.states
    assert (7, True, True, True) in vpn.states, vpn.states
    assert len(filtering.taken) == 1 and not filtering.rejected
    assert vpn.rejected
    print("VPN FIFO boundaries", sorted(vpn.states),
          "rejected", [(edge, item.uid) for edge, item in vpn.rejected],
          "completed", [(edge, item.uid) for edge, item in vpn.taken])
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)


@pytest.mark.scenario("SC-CDP-TRAIN-FULL")
async def test_filter_training_full_rejects_with_and_without_dequeue(cdp_prefetcher_env):
    """Reconcile offered IDs across a saturated filter FIFO and a live VPN control."""
    select_internal(cdp_prefetcher_env, "vpn", "filter")
    await cdp_prefetcher_env.reset()
    await cdp_prefetcher_env.advance(64)
    vpn, filtering = TrainingHistory("vpn"), TrainingHistory("filter")
    flags = set()
    for edge in range(100):
        item = filter_training(f"filter-burst-{edge}", 0xCAFE, 0xC1, evict=True) if edge < 40 else None
        other = training("vpn-control") if edge == 20 else None
        sample = await cdp_prefetcher_env.cycle(CycleInputs(enable=True, vpn=other, filtering=item))
        filtering.observe(sample, item)
        vpn.observe(sample, other)
        if item is not None:
            queue = sample.internal_before["filter"]
            full = queue["head"] == queue["tail"] and queue["maybe_full"]
            if full:
                assert not queue["write"]
                flags.add(bool(queue["take"]))
    filtering.require_complete()
    vpn.require_complete()
    assert flags == {False, True} and filtering.rejected
    assert [item.uid for _, item in vpn.taken] == ["vpn-control"]
    assert not {item.uid for _, item in filtering.rejected} & {item.uid for _, item in filtering.taken}
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)


@pytest.mark.scenario("SC-CDP-DETECT-GATE", "SC-CDP-DETECT-CAPACITY")
async def test_detect_queue_preserves_complementary_halves_on_wrap(cdp_prefetcher_env):
    """Cover both directions of payload changes through each physical queue row."""
    history = select_detection(cdp_prefetcher_env, slots=True)
    await exercise_detection_wrap(cdp_prefetcher_env, history, miss_source_control=False)
    await exercise_detection_wrap(cdp_prefetcher_env, DetectionHistory(slots=True), miss_source_control=True)
    await cdp_prefetcher_env.finish(timeout_cycles=0, observe_cycles=2, require_quiet=True)


async def exercise_detection_wrap(cdp_prefetcher_env, history, *, miss_source_control):
    await cdp_prefetcher_env.reset()
    await cdp_prefetcher_env.advance(64)
    offered = {}
    for serial in range(8):
        packets = []
        for lane in range(4):
            words = tuple(
                (0xA5FF59C369963CC3 ^ (lane << (slot + 1)) ^ (slot << 53)
                 ^ (0xFFFFFFFFFFFFFFFF if serial >= 4 else 0)) | 1
                for slot in range(8)
            )
            payload = b"".join(word.to_bytes(8, "little") for word in words)
            packet = Detection(f"wrap-{lane}-{serial}", lane, payload, 1 + 2 * (serial % 2), 9, True)
            offered[packet.uid] = packet
            packets.append(packet)
        await detect_edge(cdp_prefetcher_env, history, *packets)
        for _ in range(10):
            sample = await detect_edge(cdp_prefetcher_env, history, enable=False)
            assert not sample.before.tlb_request and not sample.before.l2_request

    if miss_source_control:
        miss_pair = tuple(detection(f"wrap-miss-source-{source}", 0, 500, source=source)
                          for source in (0, 4))
        for packet in miss_pair:
            offered[packet.uid] = packet
            sample = await detect_edge(cdp_prefetcher_env, history, packet)
            assert not sample.before.tlb_request and not sample.before.l2_request
            for _ in range(10):
                sample = await detect_edge(cdp_prefetcher_env, history, enable=False)
                assert not sample.before.tlb_request and not sample.before.l2_request

    for _ in range(8):
        await detect_edge(cdp_prefetcher_env, history, enable=False)
    history.require_complete()
    for _ in range(2):
        quiet = await cdp_prefetcher_env.cycle()
        assert not quiet.before.tlb_request and not quiet.before.l2_request
    assert all(writes == (1, 1) and commit == 2 for _, _, writes, commit in history.writes)
    assert len(history.consumed) == 2 * len(offered)
    assert sorted((half.uid, half.half) for _, half in history.consumed) == sorted(
        (uid, half) for uid in offered for half in range(2)
    )
    print("checked raw payload halves through queue wrap", len(history.consumed))
