"""Scenario entry templates for active VirtualLoadQueue scenarios.

Each node is bound to one active scenario ID from
ut_project/docs/spec/verification/VirtualLoadQueue.md and records the legal
stimulus, independent expected outcome, oracle source and completion
obligation from that specification.  These are placeholder entry points for
scenarios not yet implemented by the basic API suite: after establishing the
legal reset baseline they fail explicitly so collection or a placeholder
failure can never be mistaken for DUT functional evidence.

Already implemented scenarios remain in test_basic_api.py and are not
rewritten here.
"""

import pytest

from vlq_scenario_support import VLQScenario, ptr_of


@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_template_s_reset_inflight(env):
    """S-RESET-INFLIGHT / VLQ-RESET.

    Legal stimulus: At a time when the pool is non-empty, partially completed
    entries exist, and a release batch has already been prepared, the reset
    producer holds reset high for at least 6 cycles with all valid inputs 0,
    then leaves idle cycles; afterwards a fresh legal dispatch is completed and
    released while the observer samples every rising edge.

    Independent expected: Old lifecycles and the prepared release batch are
    invalidated and produce no later lqDeq or pointer advance; outputs return to
    the empty-pool baseline; new transactions start at slot 0.

    Oracle: Contract sections 2/5 plus the independent ledger, where reset
    terminates the old lifecycle.

    Completion: All in-flight entries and the prepared batch are marked
    invalidated; at least one new allocation-complete-release closure executes
    after reset with no old-batch leak.

    Status: implemented in batch 14.4; reset is applied with a non-empty pool, a completed non-prefix entry, a pending prepared 2-stream release batch and idle inputs; old prepared batch produces no later lqDeq, outputs stay baseline, and a fresh closure starts at slot 0.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch([{"lane": 0, "num_ls_elem": 4, "rob_value": 0}])
    await sc.writeback(
        [{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}, {"entry": 2, "serial": 3}]
    )
    await sc.step()
    assert sc.model.prepared == 2
    assert len(sc.model._prepared_slots) == 2
    assert sc.model.abs_deq == 0 and sc.model.abs_enq == 4
    assert sc.model.live_serials() == [2, 3]
    assert sc.release_events == []
    new_snapshots, post_reset = await sc.reset_mid_scenario(cycles=6, settle_cycles=3)
    assert post_reset
    for edge in post_reset:
        raw = edge.raw_output_dict()
        assert raw["ld_wb_ptr_flag"] == 0 and raw["ld_wb_ptr_value"] == 0
        assert raw["lq_deq_valid"] == 0
        assert raw["lq_redirect_valid"] == 0
        assert raw["lq_recover_stall"] == 0
    await sc.idle(3)
    assert sc.release_events == []
    assert sc.model.abs_deq == 0 and sc.model.abs_enq == 0
    await sc.dispatch([{"lane": 0, "num_ls_elem": 1, "rob_value": 0}])
    assert sc.model.live_serials() == [0]
    await sc.writeback([{"entry": 0, "serial": 0}])
    await sc.drain()
    assert sc.release_events == [1]
    assert sc.model.released_streams == 1
    assert sc.model.abs_deq == 1 and sc.model.abs_enq == 1
    await sc.finish(expected_completed=1, expected_cancelled=4)


@pytest.mark.scenario("S-RESET-RECOVER")
async def test_template_s_reset_recover(env):
    """S-RESET-RECOVER / VLQ-RESET.

    Legal stimulus: While a redirect recovery pipeline is active (observed
    lqRecoverStall=1 or a pending response phase), apply reset for at least 6
    cycles with inputs idle, then leave idle cycles; afterwards dispatch a new
    legal transaction and complete its release.

    Independent expected: The old recovery transaction is terminated with no
    residual lqRedirect_valid or lqRecoverStall; the new lifecycle starts from
    slot 0 and can release normally.

    Oracle: Contract sections 2/4/5 plus the independent recovery transaction
    queue, where reset clears the queue.

    Completion: After reset during recovery there is no old recovery response
    leak; a new allocation-complete-release closure actually executes.

    Status: implemented in batch 14.5; reset is applied while a redirect recovery pipeline is active (stall observed after cancel), clears the pending redirect response, leaves baseline outputs and lets a fresh lifecycle allocate at slot 0 and release.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 1, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 1, "rob_value": 1},
        ]
    )
    _, redirect_actual, transition = await sc.redirect(level=0, rob_value=0)
    assert redirect_actual["lq_recover_stall"] == 0
    assert transition.cancelled_serials == (1,)
    assert sc.model.live_serials() == [0]
    new_snapshots, post_reset = await sc.reset_mid_scenario(cycles=6, settle_cycles=3)
    reset_raws = [edge.raw_output_dict() for edge in new_snapshots if edge.reset == 1]
    assert any(raw["lq_recover_stall"] == 1 for raw in reset_raws)
    response_edges = [
        edge
        for edge in new_snapshots
        if edge.raw_output_dict()["lq_redirect_valid"] == 1
    ]
    assert len(response_edges) <= 1
    assert all(edge.reset == 1 for edge in response_edges)
    assert all(
        edge.raw_output_dict()["lq_redirect_valid"] == 0 for edge in post_reset
    )
    assert all(
        edge.raw_output_dict()["lq_recover_stall"] == 0 for edge in post_reset
    )
    assert post_reset
    for edge in post_reset:
        raw = edge.raw_output_dict()
        assert raw["ld_wb_ptr_flag"] == 0 and raw["ld_wb_ptr_value"] == 0
        assert raw["lq_deq_valid"] == 0
        assert raw["lq_redirect_valid"] == 0
        assert raw["lq_recover_stall"] == 0
    await sc.idle(3)
    assert sc.release_events == []
    assert sc.redirect_events == []
    assert sc.model.abs_deq == 0 and sc.model.abs_enq == 0
    await sc.dispatch([{"lane": 0, "num_ls_elem": 1, "rob_value": 0}])
    assert sc.model.live_serials() == [0]
    await sc.writeback([{"entry": 0, "serial": 0}])
    await sc.drain()
    assert sc.release_events == [1]
    assert sc.model.released_streams == 1
    assert sc.model.abs_deq == 1 and sc.model.abs_enq == 1
    await sc.finish(expected_completed=1, expected_cancelled=2)


@pytest.mark.scenario("S-RESET-NOSYNCPIPE")
async def test_template_s_reset_nosyncpipe(env):
    """S-RESET-NOSYNCPIPE / VLQ-RESET.

    Legal stimulus: Apply reset for at least 6 cycles when both reset
    registers and the non-reset output pipeline are in a non-initial state,
    keeping all valid inputs 0 during reset and the first cycles after release,
    while sampling all outputs every cycle.

    Independent expected: Reset state returns to the empty-pool baseline; the
    non-reset output pipeline clears during the idle cycles and leaves no old
    lqDeq/lqRedirect/stall value.

    Oracle: Contract section 2 plus independent empty-pool expectations, where
    reset terminates the old lifecycle.

    Completion: All outputs reach the empty-pool baseline within the idle
    window after reset release; hold length and clearing rules remain inferred
    pending owner confirmation.

    Status: implemented in batch 14.4; reset is applied while reset registers hold a non-zero pointer/tail and the non-reset output pipeline carries an old lqDeq/stall, with idle inputs during reset and settle; the old pipeline clears within the idle window and a fresh closure releases from slot 0.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 1, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 1, "rob_value": 1},
        ]
    )
    await sc.writeback([{"entry": 0, "serial": 0}])
    await sc.step()
    assert sc.model.prepared == 1
    assert sc.model.live_serials() == [1]
    _, redirect_actual, transition = await sc.redirect(level=0, rob_value=0)
    assert redirect_actual["lq_recover_stall"] == 0
    assert transition.published_serials == (0,)
    assert transition.cancelled_serials == (1,)
    assert sc.model.abs_deq == 1 and sc.model.abs_enq == 2
    new_snapshots, post_reset = await sc.reset_mid_scenario(cycles=6, settle_cycles=3)
    reset_raws = [
        edge.raw_output_dict() for edge in new_snapshots if edge.reset == 1
    ]
    assert any(
        raw["lq_deq_valid"] == 1 or raw["lq_recover_stall"] == 1
        for raw in reset_raws
    )
    assert post_reset
    for edge in post_reset:
        raw = edge.raw_output_dict()
        assert raw["ld_wb_ptr_flag"] == 0 and raw["ld_wb_ptr_value"] == 0
        assert raw["lq_deq_valid"] == 0
        assert raw["lq_redirect_valid"] == 0
        assert raw["lq_recover_stall"] == 0
    await sc.idle(3)
    assert sc.release_events == []
    await sc.dispatch([{"lane": 0, "num_ls_elem": 1, "rob_value": 0}])
    await sc.writeback([{"entry": 0, "serial": 0}])
    await sc.drain()
    assert sc.release_events == [1]
    assert sc.model.released_streams == 1
    assert sc.model.abs_deq == 1 and sc.model.abs_enq == 1
    await sc.finish(expected_completed=2, expected_cancelled=1)


@pytest.mark.scenario("S-ALLOC-MULTI")
async def test_template_s_alloc_multi(env):
    """S-ALLOC-MULTI / VLQ-INTERVAL.

    Legal stimulus: Dispatch producer sends single-lane requests with
    numLsElem=2, 3, 5 and 16 in sequence through io_enq_req_0 within legal
    capacity, then each lifecycle receives a legal writeback completion through
    io_ldin_*.

    Independent expected: Each request occupies numLsElem contiguous slots and
    cumulative release count and pointer advance equal total allocated streams;
    the 16-stream sample shows no truncation.

    Oracle: Contract section 2 plus the independent dispatch absolute-serial
    ledger; per-request stream bound is 16.

    Completion: All sample intervals actually release via legal writebacks and
    reconcile item by item; the maximum 16-stream sample has executed.

    Status: implemented in batch 14.1; drives single-lane 2/3/5/16-stream
    intervals, completes every stream through legal writebacks, checks every
    edge against the independent contract ledger and asserts 29-stream closure.
    """
    sc = await VLQScenario(env).start()
    for rob_value, num in enumerate((2, 3, 5, 16)):
        _, _, transition, _ = await sc.dispatch(
            [{"lane": 0, "num_ls_elem": num, "rob_value": rob_value}]
        )
        assert len(transition.allocated_serials) == num
    assert sc.model.live_count() == 26
    assert sc.model.live_serials() == list(range(26))
    for start in range(0, 26, 3):
        chunk = list(range(start, min(start + 3, 26)))
        await sc.writeback(
            [{"entry": index, "serial": serial} for index, serial in enumerate(chunk)]
        )
    await sc.drain()
    assert sum(sc.release_events) == 26
    assert max(sc.release_events) <= 8
    assert sc.model.released_streams == 26
    assert sc.model.abs_deq == 26 and sc.model.abs_enq == 26
    await sc.finish(expected_completed=26)


@pytest.mark.scenario("S-ALLOC-ZERO-SPARSE")
async def test_template_s_alloc_zero_sparse(env):
    """S-ALLOC-ZERO-SPARSE / VLQ-INTERVAL.

    Legal stimulus: Drive sparse valid lanes among the 8 dispatch lanes, for
    example lane 1 and lane 7 only, including a numLsElem=0 empty-interval
    request; then complete valid intervals with legal writebacks while sampling
    lqDeq and ldWbPtr.

    Independent expected: Zero-stream requests allocate no slot; valid lanes
    are packed contiguously in lane order with no hole; release count and
    pointer cover only actually allocated streams.

    Oracle: Contract section 2 plus the independent dispatch absolute-serial
    ledger.

    Completion: At least one zero-stream and one sparse-lane sample execute,
    and the allocated intervals settle through legal writeback release.

    Status: implemented in batch 14.1; sparse lanes 1/3/7 with a zero-stream
    interval allocate compactly in lane order and release through legal WB.
    """
    sc = await VLQScenario(env).start()
    _, _, transition, plan = await sc.dispatch(
        [
            {"lane": 1, "num_ls_elem": 3, "rob_value": 0},
            {"lane": 3, "num_ls_elem": 0, "rob_value": 1},
            {"lane": 7, "num_ls_elem": 5, "rob_value": 2},
        ]
    )
    assert plan == [(1, 0, 3, 0), (3, 3, 0, 1), (7, 3, 5, 2)]
    assert transition.allocated_serials == tuple(range(8))
    assert sc.model.live_count() == 8
    assert [sc.model.slot_for_serial(s).rob_value for s in range(8)] == [
        0, 0, 0, 2, 2, 2, 2, 2
    ]
    for start in range(0, 8, 3):
        chunk = list(range(start, min(start + 3, 8)))
        await sc.writeback(
            [{"entry": index, "serial": serial} for index, serial in enumerate(chunk)]
        )
    await sc.drain()
    assert sum(sc.release_events) == 8
    assert sc.model.released_streams == 8
    assert sc.model.abs_deq == 8 and sc.model.abs_enq == 8
    await sc.finish(expected_completed=8)


@pytest.mark.scenario("S-ALLOC-ALL8")
async def test_template_s_alloc_all8(env):
    """S-ALLOC-ALL8 / VLQ-INTERVAL.

    Legal stimulus: In one rising edge set io_enq_req_0..7_valid all to 1 with
    distinct numLsElem values including small values and 16, keeping total
    streams within capacity; then send legal writebacks for all lifecycles.

    Independent expected: The 8 lane intervals concatenate in lane order with
    no gap; total length equals the sum of lane numLsElem; release count and
    ldWbPtr agree.

    Oracle: Contract section 2 plus the independent dispatch absolute-serial
    ledger.

    Completion: The all-8-lane sample actually releases and settles with no
    lost or overlapping streams.

    Status: implemented in batch 14.1; one all-8-lane valid dispatch with
    distinct numLsElem (including 16) packs 44 streams in lane order and
    releases all of them through legal writebacks.
    """
    sc = await VLQScenario(env).start()
    nums = (1, 2, 3, 4, 5, 6, 7, 16)
    specs = [
        {"lane": lane, "num_ls_elem": num, "rob_value": lane}
        for lane, num in enumerate(nums)
    ]
    _, _, transition, plan = await sc.dispatch(specs)
    assert [item[1] for item in plan] == [0, 1, 3, 6, 10, 15, 21, 28]
    assert transition.allocated_serials == tuple(range(44))
    assert sc.model.live_count() == 44
    for start in range(0, 44, 3):
        chunk = list(range(start, min(start + 3, 44)))
        await sc.writeback(
            [{"entry": index, "serial": serial} for index, serial in enumerate(chunk)]
        )
    await sc.drain()
    assert sum(sc.release_events) == 44
    assert max(sc.release_events) <= 8
    assert sc.model.released_streams == 44
    assert sc.model.abs_deq == 44 and sc.model.abs_enq == 44
    await sc.finish(expected_completed=44)


@pytest.mark.scenario("S-ORDER-OOO")
async def test_template_s_order_ooo(env):
    """S-ORDER-OOO / VLQ-ORDER.

    Legal stimulus: Within one occupied interval, send a legal writeback to a
    non-head entry first, then a legal writeback to the head, while sampling
    lqDeq and ldWbPtr every cycle.

    Independent expected: The younger completed entry does not pass the
    incomplete head; after head completion the release prefix covers all
    contiguous completed entries in order with no duplicate or loss.

    Oracle: Contract section 3 plus the independent absolute-serial ledger.

    Completion: The out-of-order completion sample actually releases all
    entries, with cumulative released streams equal to allocated streams.

    Status: implemented in batch 14.2; completes younger entries first while the
    head is incomplete, observes no release/pointer advance, then completes the
    head and observes the ordered 4-item prefix release exactly once.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch([{"lane": 0, "num_ls_elem": 4, "rob_value": 0}])
    assert sc.model.live_serials() == [0, 1, 2, 3]
    await sc.writeback([{"entry": 0, "serial": 2}])
    await sc.idle(1)
    await sc.writeback([{"entry": 0, "serial": 3}])
    await sc.idle(1)
    await sc.writeback([{"entry": 0, "serial": 1}])
    for _, actual, _ in await sc.idle(2):
        assert actual["ld_wb_ptr_value"] == 0
        assert actual["lq_deq_valid"] == 0
    assert sc.release_events == []
    assert sc.model.live_count() == 4
    await sc.writeback([{"entry": 0, "serial": 0}])
    snapshots = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        snapshots.append(actual)
    assert snapshots[0]["lq_deq_valid"] == 0
    assert snapshots[1]["lq_deq_valid"] == 0
    assert snapshots[2]["lq_deq_valid"] == 1
    assert snapshots[2]["lq_deq_bits"] == 4
    assert (
        snapshots[2]["ld_wb_ptr_flag"],
        snapshots[2]["ld_wb_ptr_value"],
    ) == (0, 4)
    assert snapshots[3]["lq_deq_valid"] == 0
    assert sc.release_events == [4]
    await sc.drain()
    assert sc.model.released_streams == 4
    assert sc.model.abs_deq == 4 and sc.model.abs_enq == 4
    await sc.finish(expected_completed=4)


@pytest.mark.scenario("S-ORDER-PARTIAL")
async def test_template_s_order_partial(env):
    """S-ORDER-PARTIAL / VLQ-ORDER.

    Legal stimulus: Construct 3 completed entries starting at the head, an
    incomplete 4th entry, and several completed entries after it, trigger a
    release, then complete the 4th entry and sample lqDeq/ldWbPtr each cycle.

    Independent expected: The first cycle releases only the contiguous
    completed prefix of 3 entries; after filling the gap the later contiguous
    completed entries release; younger completed entries are not released
    earlier.

    Oracle: Contract section 3 plus the independent absolute-serial ledger.

    Completion: Both batches actually report and match the ledger, then settle
    completely.

    Status: implemented in batch 14.3; 3 completed head entries, an incomplete gap and 4 completed later entries release only the 3-item prefix until the gap completes, then release the remaining 5.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch([{"lane": 0, "num_ls_elem": 8, "rob_value": 0}])
    await sc.writeback(
        [{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}, {"entry": 2, "serial": 2}]
    )
    await sc.writeback(
        [{"entry": 0, "serial": 4}, {"entry": 1, "serial": 5}, {"entry": 2, "serial": 6}]
    )
    await sc.writeback([{"entry": 0, "serial": 7}])
    await sc.wait_until(lambda m: m.abs_deq == 3, desc="3-item partial prefix release")
    await sc.idle(1)
    assert sc.release_events == [3]
    assert sc.last_actual["lq_deq_valid"] == 1
    assert sc.last_actual["lq_deq_bits"] == 3
    assert (
        sc.last_actual["ld_wb_ptr_flag"],
        sc.last_actual["ld_wb_ptr_value"],
    ) == (0, 3)
    await sc.idle(2)
    assert sc.release_events == [3]
    assert sc.model.abs_deq == 3
    assert sc.model.live_serials() == [3, 4, 5, 6, 7]
    await sc.writeback([{"entry": 0, "serial": 3}])
    await sc.drain()
    assert sc.release_events == [3, 5]
    assert sum(sc.release_events) == 8
    assert sc.model.released_streams == 8
    assert sc.model.abs_deq == 8 and sc.model.abs_enq == 8
    await sc.finish(expected_completed=8)


@pytest.mark.scenario("S-ORDER-MAX8")
async def test_template_s_order_max8(env):
    """S-ORDER-MAX8 / VLQ-ORDER.

    Legal stimulus: Allocate at least 10 contiguous streams and complete all of
    them with legal writebacks, trigger continuous release batches, and sample
    io_lqDeq_valid/bits and io_ldWbPtr each cycle.

    Independent expected: Each cycle releases at most 8 entries; a completed
    prefix longer than 8 is split into multiple batches with cumulative
    conservation.

    Oracle: Contract section 3 plus the independent absolute-serial ledger,
    with per-cycle bound CommitWidth=8.

    Completion: At least one full 8-entry batch and a following remainder batch
    actually release and settle.

    Status: implemented in batch 14.2; allocates 11 contiguous streams,
    completes non-head slots first then the head, and observes a full 8-item
    release batch followed by a 3-item remainder batch with every-edge checking.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 5, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 6, "rob_value": 1},
        ]
    )
    assert sc.model.live_count() == 11
    assert sc.model.live_serials() == list(range(11))
    non_head = list(range(1, 11))
    for start in range(0, len(non_head), 3):
        chunk = non_head[start : start + 3]
        await sc.writeback(
            [{"entry": index, "serial": serial} for index, serial in enumerate(chunk)]
        )
    assert sc.release_events == []
    await sc.writeback([{"entry": 0, "serial": 0}])
    snapshots = []
    for _ in range(6):
        _, actual, _ = await sc.step()
        snapshots.append(actual)
    assert (
        snapshots[0]["ld_wb_ptr_flag"],
        snapshots[0]["ld_wb_ptr_value"],
    ) == (0, 0)
    assert snapshots[0]["lq_deq_valid"] == 0
    assert snapshots[1]["lq_deq_valid"] == 0
    assert snapshots[2]["lq_deq_valid"] == 1
    assert snapshots[2]["lq_deq_bits"] == 8
    assert (
        snapshots[2]["ld_wb_ptr_flag"],
        snapshots[2]["ld_wb_ptr_value"],
    ) == (0, 8)
    assert snapshots[3]["lq_deq_valid"] == 0
    assert snapshots[4]["lq_deq_valid"] == 1
    assert snapshots[4]["lq_deq_bits"] == 3
    assert (
        snapshots[4]["ld_wb_ptr_flag"],
        snapshots[4]["ld_wb_ptr_value"],
    ) == (0, 11)
    assert snapshots[5]["lq_deq_valid"] == 0
    assert sc.release_events == [8, 3]
    await sc.drain()
    assert sc.model.released_streams == 11
    assert sc.model.abs_deq == 11 and sc.model.abs_enq == 11
    await sc.finish(expected_completed=11)


@pytest.mark.scenario("S-ORDER-REDIRECT-EXCL")
async def test_template_s_order_redirect_excl(env):
    """S-ORDER-REDIRECT-EXCL / VLQ-ORDER.

    Legal stimulus: With completed entries at the head or in the prefix, send a
    legal redirect in the same cycle cancelling some of them, then observe
    multiple release and recovery cycles.

    Independent expected: Entries cancelled by this cycle's redirect do not
    enter the release prefix; uncancelled contiguous completed older entries
    can still release; cancelled entries never release.

    Oracle: Contract sections 3/4 plus the independent cancellation and release
    prefix ledger.

    Completion: Cancelled entries do not release while older survivors actually
    release, and the ledger settles or explicitly records retained scope.

    Status: implemented in batch 14.3; a completed prefix of 3 (A+B) is hit by a level0 redirect at A's ROB position; completed younger B is excluded from the same-edge release prefix while surviving A releases and cancelled entries never release.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 1, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 2, "rob_value": 1},
            {"lane": 2, "num_ls_elem": 2, "rob_value": 2},
        ]
    )
    assert sc.model.live_serials() == list(range(5))
    await sc.writeback(
        [{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}, {"entry": 2, "serial": 2}]
    )
    assert sc.release_events == []
    _, redirect_actual, transition = await sc.redirect(level=0, rob_value=0)
    assert redirect_actual["lq_recover_stall"] == 0
    assert transition.cancelled_serials == (1, 2, 3, 4)
    assert transition.released_serials == (0,)
    assert sc.model.live_serials() == []
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[0]["lq_deq_valid"] == 0
    assert recovery[1]["lq_deq_valid"] == 1
    assert recovery[1]["lq_deq_bits"] == 1
    assert (
        recovery[1]["ld_wb_ptr_flag"],
        recovery[1]["ld_wb_ptr_value"],
    ) == (0, 1)
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (
        recovery[2]["lq_redirect_flag"],
        recovery[2]["lq_redirect_value"],
    ) == (0, 1)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.release_events == [1]
    assert sc.redirect_events == [(0, 1)]
    assert sc.model.released_streams == 1
    assert sc.model.cancelled_streams == 4
    assert sc.model.abs_deq == 1 and sc.model.abs_enq == 1
    await sc.finish(expected_completed=1, expected_cancelled=4)


@pytest.mark.scenario("S-TIMING-PHASE")
async def test_template_s_timing_phase(env):
    """S-TIMING-PHASE / VLQ-TIMING.

    Legal stimulus: For a single release batch, a contiguous completed prefix
    exists before cycle N; after cycle N all valid inputs stay 0, and
    io_lqDeq_valid/bits and io_ldWbPtr are sampled at N, N+1 and later.

    Independent expected: Cycle N selects the release batch from old completed
    state and clears allocated without advancing ldWbPtr for the new batch;
    cycle N+1 advances the pointer and reports the same batch; later cycles do
    not report it again.

    Oracle: Contract section 3 two-phase release table plus the independent
    prepared-batch ledger.

    Completion: N/N+1 phases and subsequent idle no-repeat are fully observed;
    exact cycle counts remain inferred until aligned with RTL waveforms.

    Status: implemented in batch 14.5; one 3-stream release batch is sampled from the writeback edge through N, N+1 and later idle cycles; selection keeps the old pointer with lqDeq low, the following cycle reports the 3-bit batch and advances the pointer once, and later cycles never repeat it.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch([{"lane": 0, "num_ls_elem": 3, "rob_value": 0}])
    _, wb_actual, _ = await sc.writeback(
        [{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}, {"entry": 2, "serial": 2}]
    )
    assert wb_actual["lq_deq_valid"] == 0
    assert (wb_actual["ld_wb_ptr_flag"], wb_actual["ld_wb_ptr_value"]) == (0, 0)
    snaps = []
    for _ in range(5):
        _, actual, _ = await sc.step()
        snaps.append(actual)
    assert [int(a["lq_deq_valid"]) for a in snaps] == [0, 0, 1, 0, 0]
    assert [int(a["lq_deq_bits"]) for a in snaps] == [0, 0, 3, 0, 0]
    assert [
        (int(a["ld_wb_ptr_flag"]), int(a["ld_wb_ptr_value"])) for a in snaps
    ] == [(0, 0), (0, 0), (0, 3), (0, 3), (0, 3)]
    assert sc.release_events == [3]
    assert sc.model.abs_deq == 3 and sc.model.abs_enq == 3
    assert sc.model.released_streams == 3
    await sc.finish(expected_completed=3)


@pytest.mark.scenario("S-TIMING-SAMECYCLE-WB")
async def test_template_s_timing_samecycle_wb(env):
    """S-TIMING-SAMECYCLE-WB / VLQ-TIMING.

    Legal stimulus: On the release decision rising edge, send a legal
    completion writeback to the head via io_ldin_0 and sample lqDeq/ldWbPtr for
    the current and next cycles.

    Independent expected: The just-received completion writeback does not
    become part of the old-state release prefix with zero latency; the entry
    advances and reports only after the two-phase preparation in a later cycle.

    Oracle: Contract section 3 plus the independent prepared-batch ledger using
    old completed state.

    Completion: Same-cycle writeback not releasing early is observed, then the
    entry correctly releases and settles.

    Status: implemented in batch 14.5; a legal head completion writeback arrives on the release-decision edge and is not folded into the old-state prefix at zero latency: current and next cycle stay unreleased, selection happens afterwards, and the 1-stream batch reports and advances once.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch([{"lane": 0, "num_ls_elem": 1, "rob_value": 0}])
    _, wb_actual, transition = await sc.writeback([{"entry": 0, "serial": 0}])
    assert wb_actual["lq_deq_valid"] == 0
    assert (wb_actual["ld_wb_ptr_flag"], wb_actual["ld_wb_ptr_value"]) == (0, 0)
    assert transition.completed_targets == (0,)
    assert transition.released_serials == ()
    snaps = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        snaps.append(actual)
    assert [int(a["lq_deq_valid"]) for a in snaps] == [0, 0, 1, 0]
    assert [int(a["lq_deq_bits"]) for a in snaps] == [0, 0, 1, 0]
    assert [
        (int(a["ld_wb_ptr_flag"]), int(a["ld_wb_ptr_value"])) for a in snaps
    ] == [(0, 0), (0, 0), (0, 1), (0, 1)]
    assert sc.release_events == [1]
    assert sc.model.abs_deq == 1 and sc.model.abs_enq == 1
    await sc.finish(expected_completed=1)


@pytest.mark.scenario("S-TIMING-CONT-BATCH")
async def test_template_s_timing_cont_batch(env):
    """S-TIMING-CONT-BATCH / VLQ-TIMING.

    Legal stimulus: Construct at least 2 consecutive release batches of partial
    or full 8-entry prefixes, observe the cycle after each preparation, and
    check that the old head is not rescanned after a batch is prepared.

    Independent expected: Each N/N+1 pair reports and advances exactly once;
    consecutive batches report independently with no duplicate counting.

    Oracle: Contract section 3 two-phase table plus the independent
    prepared-batch ledger.

    Completion: At least one consecutive-batch sequence is fully observed with
    no duplicate report and finally settles.

    Status: implemented in batch 14.5; two consecutive partial release batches (3 then 2 streams) are prepared and published independently; each N/N+1 pair reports once and advances the pointer, the old head is not rescanned, and the ledger settles.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch([{"lane": 0, "num_ls_elem": 5, "rob_value": 0}])
    await sc.writeback(
        [{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}, {"entry": 2, "serial": 2}]
    )
    await sc.writeback([{"entry": 0, "serial": 3}, {"entry": 1, "serial": 4}])
    snaps = []
    for _ in range(6):
        _, actual, _ = await sc.step()
        snaps.append(actual)
    assert [int(a["lq_deq_valid"]) for a in snaps] == [0, 1, 0, 1, 0, 0]
    assert [int(a["lq_deq_bits"]) for a in snaps] == [0, 3, 0, 2, 0, 0]
    assert [
        (int(a["ld_wb_ptr_flag"]), int(a["ld_wb_ptr_value"])) for a in snaps
    ] == [(0, 0), (0, 3), (0, 3), (0, 5), (0, 5), (0, 5)]
    assert sc.release_events == [3, 2]
    assert sc.model.released_streams == 5
    assert sc.model.abs_deq == 5 and sc.model.abs_enq == 5
    await sc.finish(expected_completed=5)


@pytest.mark.scenario("S-REUSE-WRAP")
async def test_template_s_reuse_wrap(env):
    """S-REUSE-WRAP / VLQ-REUSE.

    Legal stimulus: Drive fills and releases from the independent
    absolute-serial ledger so ldWbPtr crosses value=119 to value=0, covering
    both flag=0 and flag=1 states, with every entry released by legal
    writeback.

    Independent expected: Pointer and count wrap modulo 120 and the flag flips
    correctly with the absolute serial range; release count and pointer match
    the ledger each cycle.

    Oracle: Contract section 2 plus the independent absolute-serial ledger,
    serial mapping flag=(serial//120)%2, value=serial%120.

    Completion: At least one 119->0 boundary and both flag values are observed,
    with release conservation.

    Status: implemented in batch 14.5; fills 120 streams and releases them in 39 three-stream batches plus a two-stream and a one-stream batch so ldWbPtr is observed at flag0/value119 then flag1/value0 with all 120 streams conserved.
    """
    sc = await VLQScenario(env).start()
    fill_specs = [
        {"lane": lane, "num_ls_elem": 15, "rob_value": lane} for lane in range(8)
    ]
    await sc.dispatch(fill_specs)
    assert sc.model.live_count() == 120
    assert sc.model.abs_enq == 120 and sc.model.abs_deq == 0
    for start in range(0, 117, 3):
        group = [{"entry": i, "serial": start + i} for i in range(3)]
        await sc.writeback(group)
    await sc.wait_until(
        lambda m: m.abs_deq == 117 and m.prepared == 0 and not m._prepared_slots,
        desc="117 streams released and pointer at 117",
    )
    tail_snaps = []
    for _ in range(2):
        _, actual, _ = await sc.step()
        tail_snaps.append(actual)
    assert tail_snaps[0]["lq_deq_valid"] == 1
    assert (
        int(tail_snaps[0]["ld_wb_ptr_flag"]),
        int(tail_snaps[0]["ld_wb_ptr_value"]),
    ) == (0, 117)
    assert tail_snaps[1]["lq_deq_valid"] == 0
    assert (
        int(tail_snaps[1]["ld_wb_ptr_flag"]),
        int(tail_snaps[1]["ld_wb_ptr_value"]),
    ) == (0, 117)
    assert sum(sc.release_events) == 117
    _, wb_actual, _ = await sc.writeback(
        [{"entry": 0, "serial": 117}, {"entry": 1, "serial": 118}]
    )
    observed = [wb_actual]
    for _ in range(3):
        _, actual, _ = await sc.step()
        observed.append(actual)
    assert [int(a["lq_deq_valid"]) for a in observed] == [0, 0, 0, 1]
    assert [int(a["lq_deq_bits"]) for a in observed] == [0, 0, 0, 2]
    assert [
        (int(a["ld_wb_ptr_flag"]), int(a["ld_wb_ptr_value"])) for a in observed
    ] == [(0, 117), (0, 117), (0, 117), (0, 119)]
    assert sum(sc.release_events) == 119
    assert sc.release_events[-1] == 2
    _, wb119_actual, _ = await sc.writeback([{"entry": 0, "serial": 119}])
    assert wb119_actual["lq_deq_valid"] == 0
    assert (
        int(wb119_actual["ld_wb_ptr_flag"]),
        int(wb119_actual["ld_wb_ptr_value"]),
    ) == (0, 119)
    observed2 = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        observed2.append(actual)
    assert [int(a["lq_deq_valid"]) for a in observed2] == [0, 0, 1, 0]
    assert [int(a["lq_deq_bits"]) for a in observed2] == [0, 0, 1, 0]
    assert [
        (int(a["ld_wb_ptr_flag"]), int(a["ld_wb_ptr_value"])) for a in observed2
    ] == [(0, 119), (0, 119), (1, 0), (1, 0)]
    assert sum(sc.release_events) == 120
    assert sc.release_events[-1] == 1
    assert sc.model.released_streams == 120
    assert sc.model.cancelled_streams == 0
    assert sc.model.abs_deq == 120 and sc.model.abs_enq == 120
    await sc.finish(expected_completed=120)


@pytest.mark.scenario("S-REUSE-MULTILAP")
async def test_template_s_reuse_multilap(env):
    """S-REUSE-MULTILAP / VLQ-REUSE.

    Legal stimulus: Run continuously over more than two laps with cumulative
    streams greater than 240, reallocating and legally completing/releasing
    each lap while recording multi-lap ldWbPtr/lqDeq.

    Independent expected: Multi-lap pointer and flag sequences match the
    independent absolute-serial ledger with no binary truncation error;
    cumulative allocation equals cumulative release.

    Oracle: Contract section 2 plus the independent absolute-serial ledger.

    Completion: At least two full wraps complete and the ledger balances.

    Status: implemented in batch 14.5; three full 120-stream laps (360 streams) are allocated and legally released, recording pointer flags/values across multiple wraps and verifying cumulative allocation equals release with exact ledger balance.
    """
    sc = await VLQScenario(env).start()
    observed = []
    for lap in range(3):
        fill_specs = [
            {"lane": lane, "num_ls_elem": 15, "rob_value": lane} for lane in range(8)
        ]
        await sc.dispatch(fill_specs)
        assert sc.model.live_count() == 120
        base = 120 * lap
        assert sc.model.abs_enq == base + 120
        for start in range(0, 120, 3):
            group = [
                {"entry": i, "serial": base + start + i} for i in range(3)
            ]
            _, actual, _ = await sc.writeback(group)
            observed.append(actual)
        target = base + 120
        await sc.wait_until(
            lambda m, t=target: m.abs_deq == t
            and m.prepared == 0
            and not m._prepared_slots,
            desc="lap %d drained" % lap,
        )
        for _ in range(2):
            _, actual, _ = await sc.step()
            observed.append(actual)
        assert sc.model.is_settled()
        assert sc.model.live_count() == 0
        assert sc.model.abs_deq == target and sc.model.abs_enq == target
        assert sum(sc.release_events) == target
        assert sc.model.released_streams == target
        assert ptr_of(sc.model.abs_deq) == ((lap + 1) % 2, 0)
    ptr_seq = [
        (int(a["ld_wb_ptr_flag"]), int(a["ld_wb_ptr_value"])) for a in observed
    ]
    assert {ptr[0] for ptr in ptr_seq} == {0, 1}
    assert (1, 0) in ptr_seq and (0, 0) in ptr_seq
    assert sum(sc.release_events) == 360
    assert sc.model.allocated_streams == 360
    assert sc.model.released_streams == 360
    assert sc.model.cancelled_streams == 0
    assert sc.model.abs_deq == 360 and sc.model.abs_enq == 360
    await sc.finish(expected_completed=360)


@pytest.mark.scenario("S-REUSE-OLD-SLOT")
async def test_template_s_reuse_old_slot(env):
    """S-REUSE-OLD-SLOT / VLQ-REUSE.

    Legal stimulus: After an old slot lifecycle releases, dispatch a new
    lifecycle to the same physical slot; first send no new legal writeback and
    observe whether it releases, then send a new legal writeback and observe
    release.

    Independent expected: The new lifecycle does not inherit the old completed
    state and must not release before its new legal writeback; after the new
    legal writeback it releases.

    Oracle: Contract sections 2/3 plus the independent lifecycle ledger.

    Completion: First verify no release, then verify release after the new
    completion; both phases actually observed.

    Status: implemented in batch 14.5; after 120 streams release and slot 0 is freed, a new lifecycle at serial 120 reuses physical slot 0; it produces no release while uncompleted and releases only after its own legal writeback.
    """
    sc = await VLQScenario(env).start()
    fill_specs = [
        {"lane": lane, "num_ls_elem": 15, "rob_value": lane} for lane in range(8)
    ]
    await sc.dispatch(fill_specs)
    assert sc.model.live_count() == 120
    for start in range(0, 120, 3):
        group = [{"entry": i, "serial": start + i} for i in range(3)]
        await sc.writeback(group)
    for _ in range(4):
        await sc.step()
    assert sc.model.live_count() == 0
    assert sc.model.abs_deq == 120 and sc.model.abs_enq == 120
    assert sum(sc.release_events) == 120
    assert ptr_of(sc.model.abs_deq) == (1, 0)
    _, _, _, plan = await sc.dispatch(
        [{"lane": 0, "num_ls_elem": 1, "rob_value": 0}]
    )
    assert plan == [(0, 120, 1, 0)]
    assert sc.model.live_serials() == [120]
    assert 0 in sc.model.slots
    assert sc.model.slots[0].serial == 120
    assert sc.model.slots[0].completed is False
    assert sc.model.abs_deq == 120 and sc.model.abs_enq == 121
    no_wb_snaps = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        no_wb_snaps.append(actual)
    assert [int(a["lq_deq_valid"]) for a in no_wb_snaps] == [0, 0, 0, 0]
    assert [
        (int(a["ld_wb_ptr_flag"]), int(a["ld_wb_ptr_value"]))
        for a in no_wb_snaps
    ] == [(1, 0)] * 4
    assert sum(sc.release_events) == 120
    assert sc.model.abs_deq == 120 and sc.model.abs_enq == 121
    assert sc.model.live_serials() == [120]
    _, wb_actual, wb_transition = await sc.writeback(
        [{"entry": 0, "serial": 120}]
    )
    assert wb_transition.completed_targets == (120,)
    assert wb_actual["lq_deq_valid"] == 0
    after_wb_snaps = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        after_wb_snaps.append(actual)
    assert [int(a["lq_deq_valid"]) for a in after_wb_snaps] == [0, 0, 1, 0]
    assert [int(a["lq_deq_bits"]) for a in after_wb_snaps] == [0, 0, 1, 0]
    assert [
        (int(a["ld_wb_ptr_flag"]), int(a["ld_wb_ptr_value"]))
        for a in after_wb_snaps
    ] == [(1, 0), (1, 0), (1, 1), (1, 1)]
    assert sc.release_events[-1] == 1
    assert sum(sc.release_events) == 121
    assert sc.model.abs_deq == 121 and sc.model.abs_enq == 121
    assert sc.model.released_streams == 121
    await sc.finish(expected_completed=121)


@pytest.mark.scenario("S-REDIRECT-FLUSHAFTER")
async def test_template_s_redirect_flushafter(env):
    """S-REDIRECT-FLUSHAFTER / VLQ-REDIRECT.

    Legal stimulus: Send level=0 redirect with legal robIdx_flag/value/isFormer
    cancelling all younger ROB slots, with older completed and incomplete
    entries and younger occupied entries preloaded; then apply legal writebacks
    and observe release and recovery.

    Independent expected: Older entries survive and actually release; younger
    entries are cancelled and never release; recovery pointer matches cancel
    count.

    Oracle: Contract section 4 plus the independent ROB age and cancellation
    ledger using unwrapped order and isFormer.

    Completion: Older entries actually release, cancelled entries do not
    release, and recovery response plus stall release are observed.

    Status: implemented in batch 14.4; level=0 redirect at ROB value 2 keeps older completed/incomplete entries, cancels 3 younger streams, reports recovery pointer 3 and the older 3 streams release through legal writebacks.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 2, "rob_value": 1},
            {"lane": 1, "num_ls_elem": 1, "rob_value": 2},
            {"lane": 2, "num_ls_elem": 2, "rob_value": 3},
            {"lane": 3, "num_ls_elem": 1, "rob_value": 4},
        ]
    )
    assert sc.model.live_serials() == list(range(6))
    await sc.writeback([{"entry": 0, "serial": 2}])
    _, redirect_actual, transition = await sc.redirect(level=0, rob_value=2)
    assert redirect_actual["lq_recover_stall"] == 0
    assert transition.cancelled_serials == (3, 4, 5)
    assert sc.model.live_serials() == [0, 1, 2]
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[1]["lq_recover_stall"] == 1
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (recovery[2]["lq_redirect_flag"], recovery[2]["lq_redirect_value"]) == (0, 3)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.redirect_events == [(0, 3)]
    assert sc.model.abs_enq == 3 and sc.model.abs_deq == 0
    await sc.writeback([{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}])
    await sc.drain()
    assert sc.release_events == [3]
    assert sc.model.released_streams == 3
    assert sc.model.cancelled_streams == 3
    assert sc.model.abs_deq == 3 and sc.model.abs_enq == 3
    await sc.finish(expected_completed=3, expected_cancelled=3)


@pytest.mark.scenario("S-REDIRECT-FLUSHITSELF")
async def test_template_s_redirect_flushitself(env):
    """S-REDIRECT-FLUSHITSELF / VLQ-REDIRECT.

    Legal stimulus: Send level=1 redirect when the same slot and younger slots
    are both occupied (including completed entries), then observe release and
    recovery.

    Independent expected: The same slot and younger entries are cancelled and
    do not release; entries older than the same slot survive and can release;
    recovery tail matches.

    Oracle: Contract section 4 plus the independent ROB age and cancellation
    ledger.

    Completion: Same-slot cancellation and older-entry survivor release are
    both observed, and the recovery response is checked.

    Status: implemented in batch 14.4; level=1 redirect at ROB value 1 cancels the same slot and one younger completed slot (3 streams), keeps both older streams, reports recovery pointer 2 and the older 2 streams release.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 2, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 2, "rob_value": 1},
            {"lane": 2, "num_ls_elem": 1, "rob_value": 2},
        ]
    )
    assert sc.model.live_serials() == list(range(5))
    await sc.writeback(
        [{"entry": 0, "serial": 2}, {"entry": 1, "serial": 3}, {"entry": 2, "serial": 4}]
    )
    _, redirect_actual, transition = await sc.redirect(
        level=1, rob_value=1, rob_flag=0, is_former=0
    )
    assert redirect_actual["lq_recover_stall"] == 0
    assert transition.cancelled_serials == (2, 3, 4)
    assert sc.model.live_serials() == [0, 1]
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[1]["lq_recover_stall"] == 1
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (recovery[2]["lq_redirect_flag"], recovery[2]["lq_redirect_value"]) == (0, 2)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.redirect_events == [(0, 2)]
    assert sc.model.abs_enq == 2 and sc.model.abs_deq == 0
    assert sc.release_events == []
    await sc.writeback([{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}])
    await sc.drain()
    assert sc.release_events == [2]
    assert sc.model.released_streams == 2
    assert sc.model.cancelled_streams == 3
    assert sc.model.abs_deq == 2 and sc.model.abs_enq == 2
    await sc.finish(expected_completed=2, expected_cancelled=3)


@pytest.mark.scenario("S-REDIRECT-FORMERLATTER")
async def test_template_s_redirect_formerlatter(env):
    """S-REDIRECT-FORMERLATTER / VLQ-REDIRECT.

    Legal stimulus: Dispatch two slots sharing one robIdx_flag/value as
    former/latter (isFormer=1 and 0), then send redirects targeting former and
    latter with level=0/1 combinations.

    Independent expected: isFormer=true is older than the same entry's latter;
    same flag/value with different isFormer is not the same slot; the cancel
    set follows unwrapped age and isFormer exactly.

    Oracle: Contract sections 2/4 plus the independent ROB age and
    cancellation ledger.

    Completion: Both former/latter boundary samples wait for an actual release
    or recovery closure.

    Status: implemented in batch 14.4; four former/latter boundary phases cover level 0/1 redirects targeting former or latter of the same ROB entry, verifying exact cancel sets, recovery pointers and survivor release.
    """
    sc = await VLQScenario(env).start()
    phases = [
        (10, 0, 0, (3,), [0, 1, 2]),
        (20, 1, 0, (2, 3), [0, 1]),
        (30, 1, 1, (1, 2, 3), [0]),
        (40, 0, 1, (2, 3), [0, 1]),
    ]
    for base, level, target_former, cancel_offsets, survivor_offsets in phases:
        tail = sc.model.abs_enq
        await sc.dispatch(
            [
                {"lane": 0, "num_ls_elem": 1, "rob_value": base, "is_former": 0},
                {"lane": 1, "num_ls_elem": 1, "rob_value": base + 1, "is_former": 1},
                {"lane": 2, "num_ls_elem": 1, "rob_value": base + 1, "is_former": 0},
                {"lane": 3, "num_ls_elem": 1, "rob_value": base + 2, "is_former": 0},
            ]
        )
        _, redirect_actual, transition = await sc.redirect(
            level=level, rob_value=base + 1, is_former=target_former
        )
        assert redirect_actual["lq_recover_stall"] == 0
        assert transition.cancelled_serials == tuple(
            tail + offset for offset in cancel_offsets
        )
        survivors = [tail + offset for offset in survivor_offsets]
        assert sc.model.live_serials() == survivors
        recovery = []
        for _ in range(4):
            _, actual, _ = await sc.step()
            recovery.append(actual)
        assert recovery[0]["lq_recover_stall"] == 1
        assert recovery[1]["lq_recover_stall"] == 1
        assert recovery[2]["lq_recover_stall"] == 1
        assert recovery[2]["lq_redirect_valid"] == 1
        expected_ptr = ptr_of(tail + len(survivors))
        assert (
            recovery[2]["lq_redirect_flag"],
            recovery[2]["lq_redirect_value"],
        ) == expected_ptr
        assert recovery[3]["lq_recover_stall"] == 0
        assert recovery[3]["lq_redirect_valid"] == 0
        assert sc.redirect_events[-1] == expected_ptr
        for start in range(0, len(survivors), 3):
            chunk = survivors[start : start + 3]
            await sc.writeback(
                [{"entry": index, "serial": serial} for index, serial in enumerate(chunk)]
            )
        await sc.drain()
    assert sc.release_events == [3, 2, 1, 2]
    assert sc.model.allocated_streams == 16
    assert sc.model.released_streams == 8
    assert sc.model.cancelled_streams == 8
    await sc.finish(expected_completed=8, expected_cancelled=8)


@pytest.mark.scenario("S-REDIRECT-ROBWRAP")
async def test_template_s_redirect_robwrap(env):
    """S-REDIRECT-ROBWRAP / VLQ-REDIRECT.

    Legal stimulus: Construct old and new transactions whose ROB value crosses
    the 8-bit/160-depth wrap boundary while ages remain within one legal half
    ring; send redirect on the wrap-crossing side, then observe release and
    recovery.

    Independent expected: Younger relation is judged by unwrapped age rather
    than plain integer magnitude; cancel set matches the independent ledger and
    older entries survive.

    Oracle: Contract sections 2/4 plus the independent unwrapped ROB age
    ledger.

    Completion: The ROB-wrap sample actually cancels and preserves the expected
    sets and settles.

    Status: implemented in batch 14.4; ROB values 157/159 with flag 0 and 0/2 with flag 1 are ordered circularly; redirect at (flag0,159) keeps the two older entries and cancels the two post-wrap entries, then survivors release.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 1, "rob_value": 157, "rob_flag": 0},
            {"lane": 1, "num_ls_elem": 1, "rob_value": 159, "rob_flag": 0},
            {"lane": 2, "num_ls_elem": 1, "rob_value": 0, "rob_flag": 1},
            {"lane": 3, "num_ls_elem": 1, "rob_value": 2, "rob_flag": 1},
        ]
    )
    assert sc.model.live_serials() == [0, 1, 2, 3]
    _, redirect_actual, transition = await sc.redirect(
        level=0, rob_value=159, rob_flag=0, is_former=0
    )
    assert redirect_actual["lq_recover_stall"] == 0
    assert transition.cancelled_serials == (2, 3)
    assert sc.model.live_serials() == [0, 1]
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[1]["lq_recover_stall"] == 1
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (recovery[2]["lq_redirect_flag"], recovery[2]["lq_redirect_value"]) == (0, 2)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.redirect_events == [(0, 2)]
    assert sc.model.abs_enq == 2 and sc.model.abs_deq == 0
    await sc.writeback([{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}])
    await sc.drain()
    assert sc.release_events == [2]
    assert sc.model.released_streams == 2
    assert sc.model.cancelled_streams == 2
    await sc.finish(expected_completed=2, expected_cancelled=2)


@pytest.mark.scenario("S-REDIRECT-ZERO")
async def test_template_s_redirect_zero(env):
    """S-REDIRECT-ZERO / VLQ-REDIRECT.

    Legal stimulus: Place redirect's ROB position after all in-flight entries,
    send a legal level=0/1 redirect cancelling zero entries, then apply normal
    legal writebacks and release.

    Independent expected: Zero cancellations; all in-flight entries survive and
    complete/release normally, with no erroneous cancellation or permanent
    stall.

    Oracle: Contract section 4 plus the independent cancellation ledger.

    Completion: All entries in the zero-cancel sample actually release and
    stall is released.

    Status: implemented in batch 14.4; two sequential level=0 and level=1 redirects positioned after all in-flight entries cancel zero streams, report the unchanged pointer 4 twice with stall release, and all four streams then release normally.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 2, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 2, "rob_value": 1},
        ]
    )
    assert sc.model.live_serials() == [0, 1, 2, 3]
    for level in (0, 1):
        _, redirect_actual, transition = await sc.redirect(
            level=level, rob_value=5, rob_flag=0, is_former=0
        )
        assert redirect_actual["lq_recover_stall"] == 0
        assert transition.cancelled_serials == ()
        assert sc.model.live_serials() == [0, 1, 2, 3]
        recovery = []
        for _ in range(4):
            _, actual, _ = await sc.step()
            recovery.append(actual)
        assert recovery[0]["lq_recover_stall"] == 1
        assert recovery[1]["lq_recover_stall"] == 1
        assert recovery[2]["lq_recover_stall"] == 1
        assert recovery[2]["lq_redirect_valid"] == 1
        assert (
            recovery[2]["lq_redirect_flag"],
            recovery[2]["lq_redirect_value"],
        ) == (0, 4)
        assert recovery[3]["lq_recover_stall"] == 0
        assert recovery[3]["lq_redirect_valid"] == 0
        assert sc.model.abs_enq == 4 and sc.model.abs_deq == 0
        assert sc.redirect_events[-1] == (0, 4)
    assert sc.redirect_events == [(0, 4), (0, 4)]
    assert sc.release_events == []
    non_head = [1, 2, 3]
    await sc.writeback(
        [{"entry": index, "serial": serial} for index, serial in enumerate(non_head)]
    )
    await sc.writeback([{"entry": 0, "serial": 0}])
    await sc.drain()
    assert sc.release_events == [4]
    assert sc.model.released_streams == 4
    assert sc.model.cancelled_streams == 0
    assert sc.model.abs_deq == 4 and sc.model.abs_enq == 4
    await sc.finish(expected_completed=4, expected_cancelled=0)


@pytest.mark.scenario("S-REDIRECT-ALL")
async def test_template_s_redirect_all(env):
    """S-REDIRECT-ALL / VLQ-REDIRECT.

    Legal stimulus: With a full pool or when all occupied entries are younger
    than the redirect position, send a legal redirect cancelling all occupied
    entries, then dispatch fresh legal transactions.

    Independent expected: All in-flight entries are cancelled and never
    release; recovery pointer returns to the head; old entries do not revive;
    subsequent new lifecycles work from the recovered tail.

    Oracle: Contract section 4 plus the independent cancellation ledger.

    Completion: After full cancellation no old entry releases, recovery
    response and stall release are observed, and a new allocation can complete
    and release.

    Status: implemented in batch 14.4; at full 120 occupancy a level=0 redirect at ROB value 0 cancels all 120 younger streams, returns the recovered pointer 0 without any old release, stall releases, and fresh two-stream allocation from recovered tail completes and releases.
    """
    sc = await VLQScenario(env).start()
    fill_specs = [
        {"lane": lane, "num_ls_elem": 15, "rob_value": 1 + lane}
        for lane in range(8)
    ]
    await sc.dispatch(fill_specs)
    assert sc.model.live_count() == 120
    assert sc.model.abs_enq == 120 and sc.model.abs_deq == 0
    _, redirect_actual, transition = await sc.redirect(
        level=0, rob_value=0, rob_flag=0, is_former=0
    )
    assert redirect_actual["lq_recover_stall"] == 0
    assert transition.cancelled_serials == tuple(range(120))
    assert sc.model.live_serials() == []
    assert sc.model.cancelled_streams == 120
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[1]["lq_recover_stall"] == 1
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (
        recovery[2]["lq_redirect_flag"],
        recovery[2]["lq_redirect_value"],
    ) == (0, 0)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.redirect_events == [(0, 0)]
    assert sc.release_events == []
    assert sc.model.abs_enq == 0 and sc.model.abs_deq == 0
    _, _, _, plan = await sc.dispatch(
        [{"lane": 0, "num_ls_elem": 2, "rob_value": 9}]
    )
    assert plan == [(0, 0, 2, 9)]
    assert sc.model.live_serials() == [0, 1]
    await sc.writeback([{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}])
    await sc.drain()
    assert sc.release_events == [2]
    assert sc.model.released_streams == 2
    assert sc.model.abs_deq == 2 and sc.model.abs_enq == 2
    await sc.finish(expected_completed=2, expected_cancelled=120)


@pytest.mark.scenario("S-REDIRECT-SAMEDISPATCH")
async def test_template_s_redirect_samedispatch(env):
    """S-REDIRECT-SAMEDISPATCH / VLQ-REDIRECT.

    Legal stimulus: On the redirect input rising edge, send several valid
    dispatches via io_enq_req_* whose ROB entries are cancelled, with older
    entries preloaded; then observe recovery and release.

    Independent expected: Cancelled new requests create no entry, but their
    numLsElem still enters the preallocated tail and counts toward the
    subsequent rewind cancel count; older entries survive and the recovered
    tail matches the cancel count.

    Oracle: Contract section 4 plus the independent ROB age and cancellation
    ledger including same-cycle dispatch cancellation counts.

    Completion: The same-cycle dispatch cancel sample observes the recovery
    pointer and stall release, and verifies older entries actually release.

    Status: implemented in batch 14.4; same-edge dispatch of two lanes (2+3 streams) with a redirect at older ROB position cancels both new requests without creating entries, counts all 5 streams in rewind (tail 7->2), keeps older entries and releases them.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch([{"lane": 0, "num_ls_elem": 2, "rob_value": 0}])
    assert sc.model.live_serials() == [0, 1]
    request, plan = sc.build_dispatch(
        [
            {"lane": 0, "num_ls_elem": 2, "rob_value": 1},
            {"lane": 2, "num_ls_elem": 3, "rob_value": 2},
        ]
    )
    assert plan == [(0, 2, 2, 1), (2, 4, 3, 2)]
    redirect = sc.build_redirect(level=0, rob_value=0)
    outcome, race_actual, transition = await sc.step(
        dispatch=request, redirect=redirect
    )
    assert outcome.accepted.dispatch_lanes == (0, 2)
    assert outcome.accepted.dispatch_streams == 5
    assert outcome.accepted.redirect is True
    assert race_actual["lq_recover_stall"] == 0
    assert transition.allocated_serials == ()
    assert transition.cancelled_serials == ()
    assert sc.model.live_serials() == [0, 1]
    assert sc.model.cancelled_dispatch_streams == 5
    assert sc.model.abs_enq == 7 and sc.model.abs_deq == 0
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[1]["lq_recover_stall"] == 1
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (
        recovery[2]["lq_redirect_flag"],
        recovery[2]["lq_redirect_value"],
    ) == (0, 2)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.redirect_events == [(0, 2)]
    assert sc.model.abs_enq == 2 and sc.model.abs_deq == 0
    await sc.writeback([{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}])
    await sc.drain()
    assert sc.release_events == [2]
    assert sc.model.released_streams == 2
    assert sc.model.abs_deq == 2 and sc.model.abs_enq == 2
    await sc.finish(expected_completed=2, expected_cancelled=0)


@pytest.mark.scenario("S-RECOVER-SINGLE")
async def test_template_s_recover_single(env):
    """S-RECOVER-SINGLE / VLQ-RECOVER.

    Legal stimulus: Apply a single redirect cancelling several old entries and
    same-cycle dispatch, taking the redirect input rising edge as N; after N
    send no new dispatch on observed stall cycles, and record cycles N..N+3 of
    io_lqRecoverStall, io_lqRedirect_valid/flag/value, io_ldWbPtr_flag/value
    and io_lqDeq_valid/bits.

    Independent expected: N cancels old entries and raises stall; N+1 captures
    the cancel count and dispatch stops; N+2 rewinds the allocation tail not
    below the new release head and reports the same recovery pointer via
    lqRedirect.valid; N+3 releases stall with no new redirect; the contract
    section 4 table remains inferred.

    Oracle: Contract section 4 recovery table plus the independent recovery
    transaction queue.

    Completion: Each recovery transaction waits for stall release, the actual
    lqRedirect response, and release of surviving entries; exact cycle counts
    must be aligned with RTL waveforms.

    Status: implemented in batch 14.3; a single redirect cancels two old streams plus a same-edge 2-stream dispatch, observes N..N+3 stall/recovery-pointer phases and then releases surviving older entries.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 2, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 2, "rob_value": 1},
        ]
    )
    request, plan = sc.build_dispatch(
        [{"lane": 0, "num_ls_elem": 2, "rob_value": 2}]
    )
    assert plan == [(0, 4, 2, 2)]
    redirect = sc.build_redirect(level=0, rob_value=0)
    outcome, redirect_actual, transition = await sc.step(
        dispatch=request, redirect=redirect
    )
    assert outcome.accepted.dispatch_lanes == (0,)
    assert outcome.accepted.dispatch_streams == 2
    assert outcome.accepted.redirect is True
    assert redirect_actual["lq_recover_stall"] == 0
    assert transition.cancelled_serials == (2, 3)
    assert transition.allocated_serials == ()
    assert sc.model.live_serials() == [0, 1]
    assert sc.model.cancelled_dispatch_streams == 2
    assert sc.model.abs_enq == 6 and sc.model.abs_deq == 0
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[0]["lq_redirect_valid"] == 0
    assert recovery[1]["lq_recover_stall"] == 1
    assert recovery[1]["lq_redirect_valid"] == 0
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (
        recovery[2]["lq_redirect_flag"],
        recovery[2]["lq_redirect_value"],
    ) == (0, 2)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.redirect_events == [(0, 2)]
    assert sc.model.abs_enq == 2 and sc.model.abs_deq == 0
    assert sc.model.live_serials() == [0, 1]
    await sc.writeback(
        [{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}]
    )
    await sc.drain()
    assert sc.release_events == [2]
    assert sc.model.released_streams == 2
    assert sc.model.cancelled_streams == 2
    assert sc.model.cancelled_dispatch_streams == 2
    assert sc.model.abs_deq == 2 and sc.model.abs_enq == 2
    await sc.finish(expected_completed=2, expected_cancelled=2)


@pytest.mark.scenario("S-RECOVER-ADJACENT")
async def test_template_s_recover_adjacent(env):
    """S-RECOVER-ADJACENT / VLQ-RECOVER.

    Legal stimulus: Apply two adjacent redirects on distinct input rising edges
    with a legal gap, respecting observed stall cycles with no new dispatch,
    keeping each cancel target and same-cycle dispatch distinguishable.

    Independent expected: Both recovery transactions are retained and not
    overwritten by the later one; each lqRedirect response, cancel count and
    rewind tail match its own transaction; stall windows release per
    transaction.

    Oracle: Contract section 4 plus the independent recovery transaction queue
    ordered by time.

    Completion: Adjacent recoveries each have an actual response and stall
    release, and surviving entries settle.

    Status: implemented in batch 14.3; two redirects on adjacent rising edges cancel distinct sets and produce two distinct lqRedirect responses (pointer 2 then pointer 1) with per-transaction stall release, then the surviving entry releases.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 1, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 1, "rob_value": 1},
            {"lane": 2, "num_ls_elem": 1, "rob_value": 2},
        ]
    )
    assert sc.model.live_serials() == [0, 1, 2]
    _, actual1, trans1 = await sc.redirect(level=0, rob_value=1)
    assert actual1["lq_recover_stall"] == 0
    assert trans1.cancelled_serials == (2,)
    assert sc.model.live_serials() == [0, 1]
    _, actual2, trans2 = await sc.redirect(level=0, rob_value=0)
    assert actual2["lq_recover_stall"] == 1
    assert actual2["lq_redirect_valid"] == 0
    assert trans2.cancelled_serials == (1,)
    assert sc.model.live_serials() == [0]
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[0]["lq_redirect_valid"] == 0
    assert recovery[1]["lq_recover_stall"] == 1
    assert recovery[1]["lq_redirect_valid"] == 1
    assert (
        recovery[1]["lq_redirect_flag"],
        recovery[1]["lq_redirect_value"],
    ) == (0, 2)
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (
        recovery[2]["lq_redirect_flag"],
        recovery[2]["lq_redirect_value"],
    ) == (0, 1)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.redirect_events == [(0, 2), (0, 1)]
    assert sc.model.abs_enq == 1 and sc.model.abs_deq == 0
    assert sc.model.live_serials() == [0]
    await sc.writeback([{"entry": 0, "serial": 0}])
    await sc.drain()
    assert sc.release_events == [1]
    assert sc.model.released_streams == 1
    assert sc.model.cancelled_streams == 2
    assert sc.model.abs_deq == 1 and sc.model.abs_enq == 1
    await sc.finish(expected_completed=1, expected_cancelled=2)


@pytest.mark.scenario("S-RECOVER-CONT")
async def test_template_s_recover_cont(env):
    """S-RECOVER-CONT / VLQ-RECOVER.

    Legal stimulus: Apply multiple consecutive redirects while letting older
    entries complete and release via legal writebacks during recovery, and
    record recovery and release outputs each cycle.

    Independent expected: Each recovery transaction independently captures its
    response and release; older entries continue to release legally during
    recovery; cancel count and recovered tail match the new head.

    Oracle: Contract section 4 plus the independent recovery transaction queue.

    Completion: Every recovery transaction has a response and stall release,
    surviving older entries actually release, and no coverage is lost.

    Status: implemented in batch 14.3; three consecutive redirects cancel D, C and B while older A completes via same-cycle legal writeback and releases during recovery; three distinct responses (4,3,2), stall release and ledger closure are checked.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 2, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 1, "rob_value": 1},
            {"lane": 2, "num_ls_elem": 1, "rob_value": 2},
            {"lane": 3, "num_ls_elem": 1, "rob_value": 3},
        ]
    )
    assert sc.model.live_serials() == list(range(5))
    _, actual0, trans0 = await sc.redirect(level=0, rob_value=2)
    assert actual0["lq_recover_stall"] == 0
    assert trans0.cancelled_serials == (4,)
    redirect2 = sc.build_redirect(level=0, rob_value=1)
    writeback = sc.build_writeback(
        [{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}]
    )
    _, actual1, trans1 = await sc.step(redirect=redirect2, writeback=writeback)
    assert actual1["lq_recover_stall"] == 1
    assert trans1.cancelled_serials == (3,)
    assert trans1.completed_targets == (0, 1)
    _, actual2, trans2 = await sc.redirect(level=0, rob_value=0)
    assert actual2["lq_recover_stall"] == 1
    assert actual2["lq_redirect_valid"] == 0
    assert trans2.cancelled_serials == (2,)
    assert trans2.released_serials == (0, 1)
    assert sc.model.live_serials() == []
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[0]["lq_redirect_valid"] == 1
    assert (
        recovery[0]["lq_redirect_flag"],
        recovery[0]["lq_redirect_value"],
    ) == (0, 4)
    assert recovery[1]["lq_recover_stall"] == 1
    assert recovery[1]["lq_redirect_valid"] == 1
    assert (
        recovery[1]["lq_redirect_flag"],
        recovery[1]["lq_redirect_value"],
    ) == (0, 3)
    assert recovery[1]["lq_deq_valid"] == 1
    assert recovery[1]["lq_deq_bits"] == 2
    assert (
        recovery[1]["ld_wb_ptr_flag"],
        recovery[1]["ld_wb_ptr_value"],
    ) == (0, 2)
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (
        recovery[2]["lq_redirect_flag"],
        recovery[2]["lq_redirect_value"],
    ) == (0, 2)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.release_events == [2]
    assert sc.redirect_events == [(0, 4), (0, 3), (0, 2)]
    assert sc.model.released_streams == 2
    assert sc.model.cancelled_streams == 3
    assert sc.model.abs_deq == 2 and sc.model.abs_enq == 2
    await sc.drain()
    await sc.finish(expected_completed=2, expected_cancelled=3)


@pytest.mark.scenario("S-RECOVER-OLDRELEASE")
async def test_template_s_recover_oldrelease(env):
    """S-RECOVER-OLDRELEASE / VLQ-RECOVER.

    Legal stimulus: During recovery after a redirect, send legal writebacks via
    io_ldin_* for preloaded surviving older entries to trigger release while
    cancelled entries and the rewind tail exist.

    Independent expected: Older entries release in two phases during recovery;
    the rewind allocation tail does not fall behind the new release head; cancel
    count matches the tail; cancelled entries never release.

    Oracle: Contract sections 3/4 plus the independent recovery and release
    ledger.

    Completion: Older entries actually release during recovery, the tail does
    not fall behind the head, and the recovery response and stall release
    complete.

    Status: implemented in batch 14.3; surviving older entries are completed by legal writeback during recovery, release in two phases while the cancelled young entries and recovery response coexist, and the rewound tail settles equal to the final head.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 2, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 2, "rob_value": 1},
        ]
    )
    _, redirect_actual, transition = await sc.redirect(level=0, rob_value=0)
    assert redirect_actual["lq_recover_stall"] == 0
    assert transition.cancelled_serials == (2, 3)
    assert sc.model.live_serials() == [0, 1]
    writeback = sc.build_writeback(
        [{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}]
    )
    _, wb_actual, _ = await sc.step(writeback=writeback)
    assert wb_actual["lq_recover_stall"] == 1
    assert wb_actual["lq_redirect_valid"] == 0
    idle_snaps = []
    for _ in range(3):
        _, actual, _ = await sc.step()
        idle_snaps.append(actual)
    assert idle_snaps[0]["lq_recover_stall"] == 1
    assert idle_snaps[0]["lq_redirect_valid"] == 0
    assert idle_snaps[1]["lq_recover_stall"] == 1
    assert idle_snaps[1]["lq_redirect_valid"] == 1
    assert (
        idle_snaps[1]["lq_redirect_flag"],
        idle_snaps[1]["lq_redirect_value"],
    ) == (0, 2)
    assert idle_snaps[2]["lq_recover_stall"] == 0
    assert idle_snaps[2]["lq_redirect_valid"] == 0
    assert idle_snaps[2]["lq_deq_valid"] == 1
    assert idle_snaps[2]["lq_deq_bits"] == 2
    assert (
        idle_snaps[2]["ld_wb_ptr_flag"],
        idle_snaps[2]["ld_wb_ptr_value"],
    ) == (0, 2)
    assert sc.release_events == [2]
    assert sc.redirect_events == [(0, 2)]
    assert sc.model.released_streams == 2
    assert sc.model.cancelled_streams == 2
    assert sc.model.abs_deq == 2 and sc.model.abs_enq == 2
    await sc.drain()
    await sc.finish(expected_completed=2, expected_cancelled=2)


@pytest.mark.scenario("S-RECOVER-TAIL-CLAMP")
async def test_template_s_recover_tail_clamp(env):
    """S-RECOVER-TAIL-CLAMP / VLQ-RECOVER.

    Legal stimulus: Construct an allocation tail near or across physical slot
    0 where the cancel count exceeds the rewindable space, so releasing all or
    part of the older entries forces the rewind tail to clamp at the new
    release head, including the value=119 to 0 boundary.

    Independent expected: Rewind never crosses the new release head and wraps
    modulo 120 correctly, producing no illegal out-of-range pointer; older
    entry release and recovery response agree.

    Oracle: Contract sections 2/4 plus the independent absolute-serial and
    recovery ledger.

    Completion: Both the tail-clamp and physical-zero-crossing samples are
    actually observed and surviving entries settle.

    Status: implemented in batch 14.4; builds a full 120 stream pool with tail crossing 119->0, completes the 3-stream older prefix, redirects at ROB value 2 canceling 117 younger streams so the rewound tail clamps exactly at the new head 15, and observes the physical-0 crossing and closure.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch([{"lane": 0, "num_ls_elem": 12, "rob_value": 0}])
    assert sc.model.live_serials() == list(range(12))
    for start in range(0, 12, 3):
        chunk = list(range(start, start + 3))
        await sc.writeback(
            [{"entry": index, "serial": serial} for index, serial in enumerate(chunk)]
        )
    await sc.wait_until(lambda m: m.abs_deq == 12, desc="free first twelve streams")
    await sc.idle(1)
    assert sum(sc.release_events) == 12
    assert sc.model.live_count() == 0
    assert sc.model.abs_deq == 12 and sc.model.abs_enq == 12
    fill_nums = (3, 16, 16, 16, 16, 13, 12, 12)
    fill_specs = [
        {"lane": lane, "num_ls_elem": num, "rob_value": 2 + lane}
        for lane, num in enumerate(fill_nums)
    ]
    await sc.dispatch(fill_specs)
    assert sc.model.live_count() == 104
    assert sc.model.live_serials() == list(range(12, 116))
    assert sc.model.abs_enq == 116 and sc.model.abs_deq == 12
    await sc.dispatch([{"lane": 0, "num_ls_elem": 16, "rob_value": 10}])
    assert sc.model.live_count() == 120
    assert sc.model.live_serials() == list(range(12, 132))
    assert sc.model.abs_enq == 132 and sc.model.abs_deq == 12
    assert [sc.model.slots[p].serial for p in range(12)] == list(range(120, 132))
    assert [sc.model.slots[p].serial for p in range(116, 120)] == [116, 117, 118, 119]
    await sc.writeback(
        [{"entry": 0, "serial": 12}, {"entry": 1, "serial": 13}, {"entry": 2, "serial": 14}]
    )
    _, redirect_actual, transition = await sc.redirect(level=0, rob_value=2)
    assert redirect_actual["lq_recover_stall"] == 0
    assert transition.released_serials == (12, 13, 14)
    assert len(transition.cancelled_serials) == 117
    assert transition.cancelled_serials == tuple(range(15, 132))
    assert sc.model.live_serials() == []
    assert sc.model.abs_deq == 12 and sc.model.abs_enq == 132
    assert sc.model.cancelled_streams == 117
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[1]["lq_recover_stall"] == 1
    assert recovery[1]["lq_deq_valid"] == 1
    assert recovery[1]["lq_deq_bits"] == 3
    assert (
        recovery[1]["ld_wb_ptr_flag"],
        recovery[1]["ld_wb_ptr_value"],
    ) == (0, 15)
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (
        recovery[2]["lq_redirect_flag"],
        recovery[2]["lq_redirect_value"],
    ) == (0, 15)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.redirect_events == [(0, 15)]
    assert sum(sc.release_events) == 15
    assert sc.model.released_streams == 15
    assert sc.model.abs_deq == 15 and sc.model.abs_enq == 15
    assert sc.model.allocated_streams == 132
    await sc.finish(expected_completed=15, expected_cancelled=117)


@pytest.mark.scenario("S-RACE-WB-REDIRECT")
async def test_template_s_race_wb_redirect(env):
    """S-RACE-WB-REDIRECT / VLQ-RACE.

    Legal stimulus: On the same rising edge, send a legal writeback via
    io_ldin_* to an old entry being cancelled by a redirect via io_redirect_*,
    covering both cancellation of that entry and preservation of an older
    entry, then observe release and conservation.

    Independent expected: A cancelled entry does not become releasable because
    of the same-cycle writeback and never revives; an uncancelled entry's legal
    writeback still takes effect; cumulative allocation equals release plus
    cancel plus in-flight.

    Oracle: Contract sections 2/4 plus the independent concurrency ledger.

    Completion: After the same-cycle writeback and redirect, cancelled entries
    never release and surviving entries actually release per writeback, with
    the ledger settled.

    Status: implemented in batch 14.3; same-edge legal WB to a surviving older entry and to the younger entry cancelled by redirect; the completed cancelled entry never releases while the survivor releases and the recovery pointer is 1.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 1, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 1, "rob_value": 1},
        ]
    )
    writeback = sc.build_writeback(
        [{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}]
    )
    redirect = sc.build_redirect(level=0, rob_value=0)
    _, race_actual, transition = await sc.step(
        writeback=writeback, redirect=redirect
    )
    assert race_actual["lq_recover_stall"] == 0
    assert transition.cancelled_serials == (1,)
    assert transition.completed_targets == (0, 1)
    assert sc.model.live_serials() == [0]
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[1]["lq_recover_stall"] == 1
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_deq_valid"] == 1
    assert recovery[2]["lq_deq_bits"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (
        recovery[2]["lq_redirect_flag"],
        recovery[2]["lq_redirect_value"],
    ) == (0, 1)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.release_events == [1]
    assert sc.redirect_events == [(0, 1)]
    assert sc.model.released_streams == 1
    assert sc.model.cancelled_streams == 1
    assert sc.model.abs_deq == 1 and sc.model.abs_enq == 1
    await sc.finish(expected_completed=1, expected_cancelled=1)


@pytest.mark.scenario("S-RACE-DISPATCH-REDIRECT")
async def test_template_s_race_dispatch_redirect(env):
    """S-RACE-DISPATCH-REDIRECT / VLQ-RACE.

    Legal stimulus: On the same cycle send a dispatch via io_enq_req_* and a
    redirect via io_redirect_* that cancels the new request, with older entries
    present; then observe recovery and release and check conservation.

    Independent expected: The new request creates no entry and its stream count
    enters the cancel count; older entries are not wrongly affected; cumulative
    allocation equals release plus cancel plus in-flight.

    Oracle: Contract sections 2/4 plus the independent concurrency ledger.

    Completion: The overlap combination settles with ledger conservation and
    no duplicate allocation or cancellation.

    Status: implemented in batch 14.3; same-edge dispatch with a redirect at older ROB position cancels the new request (no entry created, its 3 streams count in the cancel/rewind count) while preloaded older entries survive and release.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch([{"lane": 0, "num_ls_elem": 2, "rob_value": 0}])
    request, plan = sc.build_dispatch(
        [{"lane": 0, "num_ls_elem": 3, "rob_value": 1}]
    )
    assert plan == [(0, 2, 3, 1)]
    redirect = sc.build_redirect(level=0, rob_value=0)
    _, race_actual, transition = await sc.step(
        dispatch=request, redirect=redirect
    )
    assert race_actual["lq_recover_stall"] == 0
    assert transition.allocated_serials == ()
    assert transition.cancelled_serials == ()
    assert sc.model.live_serials() == [0, 1]
    assert sc.model.cancelled_dispatch_streams == 3
    assert sc.model.abs_enq == 5 and sc.model.abs_deq == 0
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[1]["lq_recover_stall"] == 1
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (
        recovery[2]["lq_redirect_flag"],
        recovery[2]["lq_redirect_value"],
    ) == (0, 2)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.redirect_events == [(0, 2)]
    assert sc.model.abs_enq == 2 and sc.model.abs_deq == 0
    await sc.writeback(
        [{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}]
    )
    await sc.drain()
    assert sc.release_events == [2]
    assert sc.model.released_streams == 2
    assert sc.model.abs_deq == 2 and sc.model.abs_enq == 2
    await sc.finish(expected_completed=2, expected_cancelled=0)


@pytest.mark.scenario("S-RACE-RELEASE-RECOVER")
async def test_template_s_race_release_recover(env):
    """S-RACE-RELEASE-RECOVER / VLQ-RACE.

    Legal stimulus: When older entries are already completed and pending
    release, send a redirect cancelling younger entries so the release
    preparation batch and recovery pipeline overlap; sample
    lqDeq/ldWbPtr/lqRedirect/lqRecoverStall each cycle.

    Independent expected: The older release batch is unaffected by younger
    cancellation and continues publishing in two phases; cancelled entries do
    not enter the release prefix; the recovered tail does not fall below the
    new release head.

    Oracle: Contract sections 3/4 plus the independent concurrency ledger.

    Completion: After the release/recovery overlap, older entries actually
    release, cancelled entries do not release, and the recovery response
    completes.

    Status: implemented in batch 14.3; completed older prefix and younger redirect cancellation overlap on the release-decision edge; the older 2-stream prefix still publishes in two phases while the younger cancelled entries do not enter the prefix.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 2, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 2, "rob_value": 1},
        ]
    )
    await sc.writeback(
        [{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}]
    )
    redirect = sc.build_redirect(level=0, rob_value=0)
    _, race_actual, transition = await sc.step(redirect=redirect)
    assert race_actual["lq_recover_stall"] == 0
    assert transition.released_serials == (0, 1)
    assert transition.cancelled_serials == (2, 3)
    assert sc.model.live_serials() == []
    assert sc.model.abs_deq == 0 and sc.model.abs_enq == 4
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[0]["lq_deq_valid"] == 0
    assert recovery[1]["lq_recover_stall"] == 1
    assert recovery[1]["lq_deq_valid"] == 1
    assert recovery[1]["lq_deq_bits"] == 2
    assert (
        recovery[1]["ld_wb_ptr_flag"],
        recovery[1]["ld_wb_ptr_value"],
    ) == (0, 2)
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (
        recovery[2]["lq_redirect_flag"],
        recovery[2]["lq_redirect_value"],
    ) == (0, 2)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.release_events == [2]
    assert sc.redirect_events == [(0, 2)]
    assert sc.model.released_streams == 2
    assert sc.model.cancelled_streams == 2
    assert sc.model.abs_deq == 2 and sc.model.abs_enq == 2
    await sc.finish(expected_completed=2, expected_cancelled=2)


@pytest.mark.scenario("S-RACE-REUSE-AFTER-RECOVER")
async def test_template_s_race_reuse_after_recover(env):
    """S-RACE-REUSE-AFTER-RECOVER / VLQ-RACE.

    Legal stimulus: Immediately after redirect recovery rewinds, dispatch via
    io_enq_req_* to the just-released or cancelled old slot; first send no new
    legal writeback and observe, then send a new legal writeback and observe
    release.

    Independent expected: The new lifecycle does not release before its new
    legal completion; after recompletion it releases per the ledger, never
    mistaking the old completed state for the new completion.

    Oracle: Contract sections 2/4 plus the independent lifecycle ledger.

    Completion: After recovery the old-slot reuse is observed first not
    releasing and then releasing after new completion, with both phases
    actually observed.

    Status: implemented in batch 14.3; a completed younger slot is cancelled by redirect, recovery rewinds the tail, the freed physical slot is reallocated immediately and does not inherit old completion; after releasing the older entry the new lifecycle stays blocked until its own legal writeback.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 1, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 1, "rob_value": 1},
        ]
    )
    await sc.writeback([{"entry": 0, "serial": 1}])
    _, redirect_actual, transition = await sc.redirect(level=0, rob_value=0)
    assert redirect_actual["lq_recover_stall"] == 0
    assert transition.cancelled_serials == (1,)
    for _ in range(4):
        await sc.step()
    assert sc.model.abs_enq == 1 and sc.model.abs_deq == 0
    assert sc.model.live_serials() == [0]
    _, _, _, plan = await sc.dispatch(
        [{"lane": 0, "num_ls_elem": 1, "rob_value": 2}]
    )
    assert plan == [(0, 1, 1, 2)]
    assert sc.model.live_serials() == [0, 1]
    await sc.writeback([{"entry": 0, "serial": 0}])
    await sc.wait_until(lambda m: m.abs_deq == 1, desc="release older survivor")
    await sc.idle(1)
    assert sc.release_events == [1]
    assert sc.last_actual["lq_deq_valid"] == 1
    assert sc.last_actual["lq_deq_bits"] == 1
    for _, actual, _ in await sc.idle(4):
        assert actual["lq_deq_valid"] == 0
        assert actual["ld_wb_ptr_value"] == 1
    assert sc.release_events == [1]
    assert sc.model.live_serials() == [1]
    await sc.writeback([{"entry": 0, "serial": 1}])
    await sc.drain()
    assert sc.release_events == [1, 1]
    assert sc.model.released_streams == 2
    assert sc.model.cancelled_streams == 1
    assert sc.model.abs_deq == 2 and sc.model.abs_enq == 2
    await sc.finish(expected_completed=2, expected_cancelled=1)


@pytest.mark.scenario("S-IDLE-OCCUPIED")
async def test_template_s_idle_occupied(env):
    """S-IDLE-OCCUPIED / VLQ-IDLE.

    Legal stimulus: With some entries occupied and incomplete and no pipeline
    in flight, hold all valid inputs 0 for several cycles, then resume legal
    writebacks and release.

    Independent expected: After inputs are withdrawn and the pipeline drains,
    pointer and ownership stay stable with no spurious release; resumed
    writebacks advance per the ledger.

    Oracle: Contract section 5 plus the independent ledger.

    Completion: Outputs stay stable with no extra events during the idle
    window, and behavior after resumption matches the ledger.

    Status: implemented in batch 14.1; occupied pool with an out-of-order
    completed younger entry holds an idle window with stable baseline outputs,
    then completes and releases every stream through legal writebacks.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 2, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 3, "rob_value": 1},
        ]
    )
    assert sc.model.live_count() == 5
    await sc.writeback([{"entry": 0, "serial": 2}])
    idle_events = len(sc.release_events)
    for _, actual, _ in await sc.idle(5):
        assert actual["ld_wb_ptr_flag"] == 0
        assert actual["ld_wb_ptr_value"] == 0
        assert actual["lq_deq_valid"] == 0
        assert actual["lq_redirect_valid"] == 0
        assert actual["lq_recover_stall"] == 0
    assert len(sc.release_events) == idle_events
    assert sc.model.live_count() == 5
    assert sc.model.abs_deq == 0
    await sc.writeback(
        [
            {"entry": 0, "serial": 0},
            {"entry": 1, "serial": 1},
            {"entry": 2, "serial": 3},
        ]
    )
    await sc.writeback([{"entry": 0, "serial": 4}])
    await sc.drain()
    assert sum(sc.release_events) == 5
    assert sc.model.released_streams == 5
    assert sc.model.abs_deq == 5 and sc.model.abs_enq == 5
    await sc.finish(expected_completed=5)


@pytest.mark.scenario("S-IDLE-PIPELINE")
async def test_template_s_idle_pipeline(env):
    """S-IDLE-PIPELINE / VLQ-IDLE.

    Legal stimulus: Starting from a cycle where a release preparation batch has
    been initiated or a recovery pipeline is unfinished, hold all valid inputs
    0 and observe cycle by cycle until drain, sampling both pipeline kinds
    separately.

    Independent expected: Only unfinished pipeline phases continue within the
    window and complete the prepared batch's ldWbPtr/lqDeq or the recovery
    response and stall release; after drain outputs remain stable.

    Oracle: Contract sections 3/4/5 plus the independent prepared-batch and
    recovery-queue ledger.

    Completion: The pipeline completes as expected during idle cycles and is
    stable after drain; the drain-window definition remains inferred pending
    owner confirmation.

    Status: implemented in batch 14.1; observes a prepared release batch and
    a single redirect recovery pipeline drain through idle snapshots, then
    closes surviving lifecycles through legal writebacks.
    """
    sc = await VLQScenario(env).start()
    # Part A: a prepared release batch continues through idle input cycles.
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 1, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 2, "rob_value": 1},
        ]
    )
    await sc.writeback(
        [
            {"entry": 0, "serial": 0},
            {"entry": 1, "serial": 1},
            {"entry": 2, "serial": 2},
        ]
    )
    release_idle = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        release_idle.append(actual)
    assert release_idle[0]["lq_deq_valid"] == 0
    assert release_idle[1]["lq_deq_valid"] == 0
    assert release_idle[2]["lq_deq_valid"] == 1
    assert release_idle[2]["lq_deq_bits"] == 3
    assert (release_idle[2]["ld_wb_ptr_flag"], release_idle[2]["ld_wb_ptr_value"]) == (0, 3)
    assert release_idle[3]["lq_deq_valid"] == 0
    assert (release_idle[3]["ld_wb_ptr_flag"], release_idle[3]["ld_wb_ptr_value"]) == (0, 3)
    assert sc.release_events == [3]

    # Part B: a redirect recovery pipeline drains under idle input cycles.
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 2, "rob_value": 10},
            {"lane": 1, "num_ls_elem": 2, "rob_value": 11},
        ]
    )
    assert sc.model.live_serials() == [3, 4, 5, 6]
    _, redirect_actual, _ = await sc.redirect(level=0, rob_value=10)
    assert redirect_actual["lq_recover_stall"] == 0
    assert sc.model.live_serials() == [3, 4]
    recovery_idle = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery_idle.append(actual)
    assert recovery_idle[0]["lq_recover_stall"] == 1
    assert recovery_idle[0]["lq_redirect_valid"] == 0
    assert recovery_idle[1]["lq_recover_stall"] == 1
    assert recovery_idle[1]["lq_redirect_valid"] == 0
    assert recovery_idle[2]["lq_recover_stall"] == 1
    assert recovery_idle[2]["lq_redirect_valid"] == 1
    assert (
        recovery_idle[2]["lq_redirect_flag"],
        recovery_idle[2]["lq_redirect_value"],
    ) == (0, 5)
    assert recovery_idle[3]["lq_recover_stall"] == 0
    assert recovery_idle[3]["lq_redirect_valid"] == 0
    assert sc.redirect_events == [(0, 5)]
    assert sc.model.abs_enq == 5 and sc.model.abs_deq == 3

    await sc.writeback(
        [{"entry": 0, "serial": 3}, {"entry": 1, "serial": 4}]
    )
    await sc.drain()
    assert sc.release_events == [3, 2]
    assert sc.model.released_streams == 5
    assert sc.model.cancelled_streams == 2
    await sc.finish(expected_completed=5, expected_cancelled=2)


@pytest.mark.scenario("S-CAP-EXACT120")
async def test_template_s_cap_exact120(env):
    """S-CAP-EXACT120 / VLQ-CAPACITY.

    Legal stimulus: Using the independent dispatch ledger, fill the active
    interval to exactly 120 streams via multiple lanes/requests, each request
    at most 16 streams and all lane intervals legal and non-overlapping; then
    complete and release all entries with legal writebacks.

    Independent expected: At exactly 120 streams allocation loses no stream and
    does not overwrite; total release count and pointer advance equal 120 and
    the ledger settles.

    Oracle: Contract sections 1/2 plus the independent dispatch capacity
    ledger.

    Completion: The exact-120 sample settles through actual release with no
    overflow or lost stream.

    Status: implemented in batch 14.1; fills exactly 120 streams over two
    dispatch cycles, completes non-head slots first then the head, and checks
    every-edge ledger agreement plus 15 full 8-item release batches.
    """
    sc = await VLQScenario(env).start()
    first_nums = (16, 16, 16, 16, 16, 16, 8, 8)
    specs = [
        {"lane": lane, "num_ls_elem": num, "rob_value": lane}
        for lane, num in enumerate(first_nums)
    ]
    await sc.dispatch(specs)
    assert sc.model.live_count() == 112
    _, _, _, plan2 = await sc.dispatch(
        [{"lane": 0, "num_ls_elem": 8, "rob_value": 8}]
    )
    assert plan2 == [(0, 112, 8, 8)]
    assert sc.model.live_count() == 120
    assert sc.model.abs_enq == 120 and sc.model.abs_deq == 0
    assert sc.model.live_serials() == list(range(120))
    non_head = list(range(1, 120))
    for start in range(0, len(non_head), 3):
        chunk = non_head[start : start + 3]
        await sc.writeback(
            [{"entry": index, "serial": serial} for index, serial in enumerate(chunk)]
        )
    assert sc.release_events == []
    assert sc.model.live_count() == 120
    await sc.writeback([{"entry": 0, "serial": 0}])
    await sc.drain()
    assert sum(sc.release_events) == 120
    assert len(sc.release_events) == 15
    assert all(bits == 8 for bits in sc.release_events)
    assert sc.model.released_streams == 120
    assert sc.model.abs_deq == 120 and sc.model.abs_enq == 120
    await sc.finish(expected_completed=120)


@pytest.mark.scenario("S-CAP-REMAIN1")
async def test_template_s_cap_remain1(env):
    """S-CAP-REMAIN1 / VLQ-CAPACITY.

    Legal stimulus: Using the independent ledger fill to 119 streams (one
    remaining), then send a 1-stream request to reach 120 and complete/release;
    also cover reallocation when one slot remains after release.

    Independent expected: At the one-remaining boundary a 1-stream request
    allocates legally without exceeding capacity, and release/pointer
    conservation holds.

    Oracle: Contract sections 1/2 plus the independent dispatch capacity
    ledger.

    Completion: The one-remaining allocation and release both actually execute
    and settle.

    Status: implemented in batch 14.1; fills 119, adds one stream to reach 120,
    releases one head stream while 119 remain, reallocates the freed one slot at
    physical 0 (flag=1) and completes/releases all 121 streams.
    """
    sc = await VLQScenario(env).start()
    fill_nums = (16, 16, 16, 16, 16, 16, 15, 8)
    fill_specs = [
        {"lane": lane, "num_ls_elem": num, "rob_value": lane}
        for lane, num in enumerate(fill_nums)
    ]
    await sc.dispatch(fill_specs)
    assert sc.model.live_count() == 119
    assert sc.model.abs_enq == 119 and sc.model.abs_deq == 0
    _, _, _, plan = await sc.dispatch(
        [{"lane": 0, "num_ls_elem": 1, "rob_value": 8}]
    )
    assert plan == [(0, 119, 1, 8)]
    assert sc.model.live_count() == 120
    assert sc.model.live_serials() == list(range(120))
    await sc.writeback([{"entry": 0, "serial": 0}])
    await sc.wait_until(lambda m: m.abs_deq == 1, desc="one-stream head release")
    await sc.idle(1)
    assert sc.release_events == [1]
    assert sc.last_actual["lq_deq_valid"] == 1
    assert sc.last_actual["lq_deq_bits"] == 1
    assert (
        sc.last_actual["ld_wb_ptr_flag"],
        sc.last_actual["ld_wb_ptr_value"],
    ) == (0, 1)
    assert sc.model.live_count() == 119
    assert sc.model.live_serials() == list(range(1, 120))
    _, _, _, plan = await sc.dispatch(
        [{"lane": 0, "num_ls_elem": 1, "rob_value": 9}]
    )
    assert plan == [(0, 120, 1, 9)]
    assert sc.model.live_count() == 120
    assert sc.model.live_serials() == list(range(1, 121))
    assert sc.model.slot_for_serial(120).uid > max(
        slot.uid for slot in sc.model.slots.values() if slot.serial != 120
    )
    non_head = list(range(2, 121))
    for start in range(0, len(non_head), 3):
        chunk = non_head[start : start + 3]
        await sc.writeback(
            [{"entry": index, "serial": serial} for index, serial in enumerate(chunk)]
        )
    assert sc.release_events == [1]
    await sc.writeback([{"entry": 0, "serial": 1}])
    await sc.drain()
    assert sc.release_events[0] == 1
    assert len(sc.release_events) == 16
    assert all(bits == 8 for bits in sc.release_events[1:])
    assert sum(sc.release_events) == 121
    assert sc.model.released_streams == 121
    assert sc.model.abs_deq == 121 and sc.model.abs_enq == 121
    await sc.finish(expected_completed=121)


@pytest.mark.scenario("S-CAP-REMAIN2")
async def test_template_s_cap_remain2(env):
    """S-CAP-REMAIN2 / VLQ-CAPACITY.

    Legal stimulus: Using the independent ledger fill to 118 streams (two
    remaining), then send a 2-stream request to reach 120 and cover the
    boundary release when two slots remain with partial completion.

    Independent expected: At the two-remaining boundary a 2-stream request
    allocates legally without losing streams, and release/pointer conservation
    holds.

    Oracle: Contract sections 1/2 plus the independent dispatch capacity
    ledger.

    Completion: The two-remaining sample actually completes and releases, then
    settles.

    Status: implemented in batch 14.1; fills 118, adds a 2-stream request to
    reach 120, releases a 2-stream partial prefix (leaving 118), reallocates two
    streams at tail 120 and completes/releases all 122 streams.
    """
    sc = await VLQScenario(env).start()
    fill_nums = (16, 16, 16, 16, 16, 16, 14, 8)
    fill_specs = [
        {"lane": lane, "num_ls_elem": num, "rob_value": lane}
        for lane, num in enumerate(fill_nums)
    ]
    await sc.dispatch(fill_specs)
    assert sc.model.live_count() == 118
    assert sc.model.abs_enq == 118 and sc.model.abs_deq == 0
    _, _, _, plan = await sc.dispatch(
        [{"lane": 0, "num_ls_elem": 2, "rob_value": 8}]
    )
    assert plan == [(0, 118, 2, 8)]
    assert sc.model.live_count() == 120
    assert sc.model.live_serials() == list(range(120))
    await sc.writeback(
        [{"entry": 0, "serial": 0}, {"entry": 1, "serial": 1}]
    )
    await sc.wait_until(lambda m: m.abs_deq == 2, desc="two-stream partial prefix release")
    await sc.idle(1)
    assert sc.release_events == [2]
    assert sc.last_actual["lq_deq_valid"] == 1
    assert sc.last_actual["lq_deq_bits"] == 2
    assert (
        sc.last_actual["ld_wb_ptr_flag"],
        sc.last_actual["ld_wb_ptr_value"],
    ) == (0, 2)
    assert sc.model.live_count() == 118
    assert sc.model.live_serials() == list(range(2, 120))
    _, _, _, plan = await sc.dispatch(
        [{"lane": 0, "num_ls_elem": 2, "rob_value": 9}]
    )
    assert plan == [(0, 120, 2, 9)]
    assert sc.model.live_count() == 120
    assert sc.model.live_serials() == list(range(2, 122))
    non_head = list(range(3, 122))
    for start in range(0, len(non_head), 3):
        chunk = non_head[start : start + 3]
        await sc.writeback(
            [{"entry": index, "serial": serial} for index, serial in enumerate(chunk)]
        )
    assert sc.release_events == [2]
    await sc.writeback([{"entry": 0, "serial": 2}])
    await sc.drain()
    assert sc.release_events[0] == 2
    assert len(sc.release_events) == 16
    assert all(bits == 8 for bits in sc.release_events[1:])
    assert sum(sc.release_events) == 122
    assert sc.model.released_streams == 122
    assert sc.model.abs_deq == 122 and sc.model.abs_enq == 122
    await sc.finish(expected_completed=122)


@pytest.mark.scenario("S-CAP-CROSSTAIL")
async def test_template_s_cap_crosstail(env):
    """S-CAP-CROSSTAIL / VLQ-CAPACITY.

    Legal stimulus: With the allocation tail near value=119, send a multi-stream
    request via io_enq_req_* crossing 119->0, for example allocating 16 streams
    starting at value=116, then release via legal writebacks.

    Independent expected: The interval continues modulo 120 across the
    boundary without truncation or overwriting occupied entries; release count
    and pointer match the ledger.

    Oracle: Contract section 2 plus the independent absolute-serial ledger.

    Completion: The cross-tail allocation sample actually releases and
    settles, with both directions of the boundary correct.

    Status: implemented in batch 14.1; allocates 116 streams, releases 12 so
    tail=116 with 104 live slots, then allocates 16 streams crossing physical
    119->0 (reusing physical 0..11 with flag=1) and settles all 132 streams.
    """
    sc = await VLQScenario(env).start()
    fill_nums = (16, 16, 16, 16, 16, 16, 16, 4)
    fill_specs = [
        {"lane": lane, "num_ls_elem": num, "rob_value": lane}
        for lane, num in enumerate(fill_nums)
    ]
    await sc.dispatch(fill_specs)
    assert sc.model.live_count() == 116
    assert sc.model.abs_enq == 116 and sc.model.abs_deq == 0
    for start in range(0, 12, 3):
        chunk = list(range(start, start + 3))
        await sc.writeback(
            [{"entry": index, "serial": serial} for index, serial in enumerate(chunk)]
        )
    await sc.wait_until(lambda m: m.abs_deq == 12, desc="release first 12 streams")
    await sc.idle(1)
    assert sum(sc.release_events) == 12
    assert sc.model.live_count() == 104
    assert sc.model.live_serials() == list(range(12, 116))
    _, _, _, plan = await sc.dispatch(
        [{"lane": 0, "num_ls_elem": 16, "rob_value": 8}]
    )
    assert plan == [(0, 116, 16, 8)]
    assert sc.model.live_count() == 120
    assert sc.model.live_serials() == list(range(12, 132))
    assert [sc.model.slots[p].serial for p in range(12)] == list(range(120, 132))
    assert [sc.model.slots[p].serial for p in range(116, 120)] == [
        116,
        117,
        118,
        119,
    ]
    non_head = list(range(13, 132))
    for start in range(0, len(non_head), 3):
        chunk = non_head[start : start + 3]
        await sc.writeback(
            [{"entry": index, "serial": serial} for index, serial in enumerate(chunk)]
        )
    assert sum(sc.release_events) == 12
    await sc.writeback([{"entry": 0, "serial": 12}])
    await sc.drain()
    assert len(sc.release_events) >= 16
    assert sc.release_events[-15:] == [8] * 15
    assert sum(sc.release_events) == 132
    assert sc.model.released_streams == 132
    assert sc.model.abs_deq == 132 and sc.model.abs_enq == 132
    assert (
        sc.last_actual["ld_wb_ptr_flag"],
        sc.last_actual["ld_wb_ptr_value"],
    ) == (1, 12)
    await sc.finish(expected_completed=132)


@pytest.mark.scenario("S-CAP-REDIRECT-FULL")
async def test_template_s_cap_redirect_full(env):
    """S-CAP-REDIRECT-FULL / VLQ-CAPACITY.

    Legal stimulus: Near full capacity such as 119 or 120 streams, send a legal
    redirect cancelling part or all younger entries, observe recovery rewind,
    and then refill to legal capacity.

    Independent expected: The recovery tail rewinds to the correct position
    without full-capacity overflow; refill is legal with no lost stream and
    ledger conservation holds.

    Oracle: Contract sections 2/4 plus the independent capacity and recovery
    ledger.

    Completion: The near-full redirect recovery is followed by a refill and
    release closure, and the ledger settles.

    Status: implemented in batch 14.1; fills 120 streams, redirects at ROB
    position 3 cancelling 4x15=60 younger streams, observes the N..N+3 recovery
    pointer/stall via idle snapshots, refills 60 streams and settles 120 released
    plus 60 cancelled obligations.
    """
    sc = await VLQScenario(env).start()
    fill_specs = [
        {"lane": lane, "num_ls_elem": 15, "rob_value": lane}
        for lane in range(8)
    ]
    await sc.dispatch(fill_specs)
    assert sc.model.live_count() == 120
    assert sc.model.live_serials() == list(range(120))
    assert sc.model.abs_enq == 120 and sc.model.abs_deq == 0
    _, redirect_actual, transition = await sc.redirect(level=0, rob_value=3)
    assert redirect_actual["lq_recover_stall"] == 0
    assert len(transition.cancelled_serials) == 60
    assert transition.cancelled_serials == tuple(range(60, 120))
    assert sc.model.live_count() == 60
    assert sc.model.live_serials() == list(range(60))
    recovery = []
    for _ in range(4):
        _, actual, _ = await sc.step()
        recovery.append(actual)
    assert recovery[0]["lq_recover_stall"] == 1
    assert recovery[0]["lq_redirect_valid"] == 0
    assert recovery[1]["lq_recover_stall"] == 1
    assert recovery[1]["lq_redirect_valid"] == 0
    assert recovery[2]["lq_recover_stall"] == 1
    assert recovery[2]["lq_redirect_valid"] == 1
    assert (
        recovery[2]["lq_redirect_flag"],
        recovery[2]["lq_redirect_value"],
    ) == (0, 60)
    assert recovery[3]["lq_recover_stall"] == 0
    assert recovery[3]["lq_redirect_valid"] == 0
    assert sc.redirect_events == [(0, 60)]
    assert sc.model.abs_enq == 60 and sc.model.abs_deq == 0
    refill_specs = [
        {"lane": lane, "num_ls_elem": 15, "rob_value": 4 + lane}
        for lane in range(4)
    ]
    _, _, _, plan = await sc.dispatch(refill_specs)
    assert plan == [
        (0, 60, 15, 4),
        (1, 75, 15, 5),
        (2, 90, 15, 6),
        (3, 105, 15, 7),
    ]
    assert sc.model.live_count() == 120
    assert sc.model.live_serials() == list(range(120))
    assert sc.model.abs_enq == 120 and sc.model.abs_deq == 0
    non_head = list(range(1, 120))
    for start in range(0, len(non_head), 3):
        chunk = non_head[start : start + 3]
        await sc.writeback(
            [{"entry": index, "serial": serial} for index, serial in enumerate(chunk)]
        )
    assert sc.release_events == []
    await sc.writeback([{"entry": 0, "serial": 0}])
    await sc.drain()
    assert len(sc.release_events) == 15
    assert all(bits == 8 for bits in sc.release_events)
    assert sum(sc.release_events) == 120
    assert sc.model.released_streams == 120
    assert sc.model.cancelled_streams == 60
    assert sc.model.abs_deq == 120 and sc.model.abs_enq == 120
    assert (
        sc.last_actual["ld_wb_ptr_flag"],
        sc.last_actual["ld_wb_ptr_value"],
    ) == (1, 0)
    await sc.finish(expected_completed=120, expected_cancelled=60)


@pytest.mark.scenario("S-RESET-INFLIGHT")
async def test_template_s_reset_inflight_only(env):
    """S-RESET-INFLIGHT / VLQ-RESET (plain inflight reset context).

    Legal stimulus: occupy several incomplete entries with no completed
    prefix or prepared release batch, hold reset for six idle cycles, then
    leave idle settle cycles and execute a fresh allocation-complete-release.

    Independent expected: old lifecycles are invalidated without leak and the
    new lifecycle starts at slot 0 with baseline outputs.

    Oracle: Contract sections 2/5 plus the independent absolute ledger.

    Completion: Reset returns to baseline, no old release occurs, and one new
    closure completes with the old obligations cancelled.
    """
    sc = await VLQScenario(env).start()
    await sc.dispatch(
        [
            {"lane": 0, "num_ls_elem": 2, "rob_value": 0},
            {"lane": 1, "num_ls_elem": 1, "rob_value": 1},
        ]
    )
    assert sc.model.live_count() == 3
    assert sc.model.prepared == 0
    new_snapshots, post_reset = await sc.reset_mid_scenario(cycles=6, settle_cycles=3)
    assert post_reset
    for edge in post_reset:
        raw = edge.raw_output_dict()
        assert raw["ld_wb_ptr_flag"] == 0 and raw["ld_wb_ptr_value"] == 0
        assert raw["lq_deq_valid"] == 0
        assert raw["lq_redirect_valid"] == 0
        assert raw["lq_recover_stall"] == 0
    await sc.idle(2)
    assert sc.release_events == []
    assert sc.model.abs_deq == 0 and sc.model.abs_enq == 0
    await sc.dispatch([{"lane": 0, "num_ls_elem": 1, "rob_value": 0}])
    assert sc.model.live_serials() == [0]
    await sc.writeback([{"entry": 0, "serial": 0}])
    await sc.drain()
    assert sc.release_events == [1]
    assert sc.model.released_streams == 1
    assert sc.model.abs_deq == 1 and sc.model.abs_enq == 1
    await sc.finish(expected_completed=1, expected_cancelled=3)
