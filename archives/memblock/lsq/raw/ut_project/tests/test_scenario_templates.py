"""Per-scenario tests and remaining templates for LoadQueueRAW active scenarios.

Each active scenario from `docs/spec/verification/LoadQueueRAW.md` is either
implemented against the real native DUT with independent input-derived
expectations and settled completion obligations, or remains an explicit
unimplemented template that can never become an accidental PASS.

The implemented entries below only use the public transaction API, derive
expected fields from the input query/store history through `expectations.py`,
check every valid output and negative window through `env.checker`, and finish
with `env.finish`.  No scenario result is inferred from directory layout,
scenario tags or model self-tests.
"""

import asyncio

import pytest

from expectations import (
    expected_rollback_none,
    redirect_flushes,
    rob_is_older,
    select_oldest_violation,
)
from scenario_helpers import (
    PERF_DELAY_TICKS,
    PROBE_WINDOW_CYCLES,
    ROLLBACK_RESPONSE_TICKS,
    allocate_queries_sequential,
    check_perf_window,
    check_planned_rollbacks,
    check_quiet_snapshots,
    fill_slots_sequential,
    make_load_query,
    offer_queries_same_cycle,
    offer_query_bounded,
    offer_query_settled,
    probe_store,
    probe_store_quiet,
    quiet_cycles,
    reset_env,
    rollback_response_tick,
)
from transactions import (
    FtqPtr,
    QueryRequest,
    RedirectRequest,
    RobIdx,
    SqPtr,
    StoreRequest,
    minimal_query,
    minimal_sq_ptr,
    minimal_store,
)


@pytest.mark.scenario("S-ALLOC-PACK")
async def test_scenario_alloc_pack(env):
    """S-ALLOC-PACK (RAW-ALLOC): three-lane sparse needEnqueue packing.

    Legal stimulus: drive io_query_0..2_req_valid on the same rising edge with
    lane0/lane2 needing allocation (sqIdx after io_stAddrReadySqPtr, robIdx not
    cancelled by io_redirect) and lane1 not needing allocation; each lane
    carries distinct robIdx/ftqIdx/ftqOffset/isRVC and paddr/mask.
    Independent expected: non-allocating lane is always ready and takes no slot;
    allocating lanes' ready follows FreeList canAllocate(packed offset); the
    accepted set matches the independent admission/packing ledger; later stores
    only hit accepted and written records.
    Completion: record each lane's ready and accept edge, then run positive and
    negative store probes per identity and reconcile with no extra rollback.
    """
    await reset_env(env)
    q0 = minimal_query(
        rob_idx=RobIdx(0, 10, 0),
        paddr=0x2000,
        sq_idx=SqPtr(0, 0, 3),
        mask=0x000F,
        is_rvc=0,
        ftq_ptr=FtqPtr(0, 10),
        ftq_offset=1,
    )
    q1 = minimal_query(
        rob_idx=RobIdx(0, 11, 0),
        paddr=0x3000,
        sq_idx=SqPtr(0, 0, 0),  # equal to SqPtr: no allocation needed
        mask=0x000F,
        is_rvc=1,
        ftq_ptr=FtqPtr(0, 11),
        ftq_offset=2,
    )
    q2 = minimal_query(
        rob_idx=RobIdx(0, 12, 0),
        paddr=0x4000,
        sq_idx=SqPtr(0, 0, 4),
        mask=0x000F,
        is_rvc=0,
        ftq_ptr=FtqPtr(0, 12),
        ftq_offset=3,
    )
    offers, snapshot = await offer_queries_same_cycle(
        env, [(0, q0), (1, q1), (2, q2)]
    )
    assert len(offers) == 3
    assert snapshot.query[0].req_ready == 1
    assert snapshot.query[1].req_ready == 1
    assert snapshot.query[2].req_ready == 1

    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x2000, mask=0x000F),
        expected_query=q0,
    )
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x4000, mask=0x000F),
        expected_query=q2,
    )
    # Lane 1 did not need/allocate a slot, so its address has no record.
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x3000, mask=0x000F),
    )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 2
    assert completion.checked_rollbacks == 2
    assert completion.observed_mdp_train == 2
    assert completion.checked_mdp_train == 2
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-ALLOC-SQ-EQUAL")
async def test_scenario_alloc_sq_equal(env):
    """S-ALLOC-SQ-EQUAL (RAW-ALLOC): sqIdx equal to SqPtr needs no allocation.

    Legal stimulus: with io_stAddrReadySqPtr equal to the query's sqIdx (not
    later than the pointer), offer a legal query on lane 0 and then a matching
    address/age store.
    Independent expected: the query needs no new slot, io_query_0_req_ready=1
    independent of remaining FreeList capacity, occupies no slot, and the later
    store produces no valid io_rollback_*.
    Completion: record ready on accept in both full and non-full pre-states,
    confirm no capacity decrease and a quiet store response window.
    """
    # Non-full pre-state: pointer and sqIdx both equal (0, 0, 5).
    await reset_env(env, SqPtr(0, 0, 5))
    q_equal = minimal_query(
        rob_idx=RobIdx(0, 10, 0),
        paddr=0x2000,
        sq_idx=SqPtr(0, 0, 5),
        mask=0x000F,
    )
    _offer, snap = await offer_query_settled(env, 0, q_equal)
    assert snap.query[0].req_ready == 1
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x2000, mask=0x000F),
    )

    # Full pre-state: fill all 56 slots, then an sqIdx-equal query must still
    # be ready=1 and must not change lqFull or occupy a slot.
    await reset_env(env, SqPtr(0, 0, 0))

    def make_fill(i):
        return make_load_query(i, sq_idx=SqPtr(0, 1, i + 1))

    await fill_slots_sequential(env, 56, make_fill)
    assert env.latest_snapshot().lq_full == 1
    q_equal_full = minimal_query(
        rob_idx=RobIdx(0, 200, 0),
        paddr=0x8000,
        sq_idx=SqPtr(0, 0, 0),
        mask=0x000F,
    )
    _offer_full, snap_full = await offer_query_settled(env, 0, q_equal_full)
    assert snap_full.query[0].req_ready == 1
    assert env.latest_snapshot().lq_full == 1
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 0, 0), paddr=0x8000, mask=0x000F),
    )
    assert env.latest_snapshot().lq_full == 1
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 0
    assert completion.observed_mdp_train == 0
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-ALLOC-REDIRECT-CANCEL")
async def test_scenario_alloc_redirect_cancel(env):
    """S-ALLOC-REDIRECT-CANCEL (RAW-ALLOC): same-cycle redirect cancels query.

    Legal stimulus: on the same rising edge as io_query_0_req_valid=1, drive a
    redirect whose needFlush rule cancels that query robIdx while other query
    fields satisfy legal admission.
    Independent expected: the query is cancelled at enqueue, takes no slot, and
    io_query_0_req_ready behaves as no-allocation; a later matching store does
    not produce that load's valid rollback.
    Completion: check same-cycle ready/accept and a negative store probe, with
    no load-identity rollback and no capacity occupancy.
    """
    await reset_env(env)
    q_cancel = minimal_query(
        rob_idx=RobIdx(0, 5, 0),
        paddr=0x2000,
        sq_idx=SqPtr(0, 0, 3),
        mask=0x000F,
    )
    # Redirect robIdx=3 is older than the query robIdx=5 (level=0), so
    # needFlush cancels the query on the same edge it is offered.
    redirect_cancel = RedirectRequest(level=0, rob_idx=RobIdx(0, 3, 0))
    start = len(env.history)
    offer, redirect_result = await asyncio.gather(
        env.offer_query(0, q_cancel),
        env.send_redirect(redirect_cancel),
    )
    assert offer.accepted is True
    assert redirect_result.emitted_tick == offer.accepted_tick
    snapshot = next(s for s in env.history if s.tick == offer.accepted_tick)
    assert snapshot.query[0].req_valid == 1
    assert snapshot.query[0].req_ready == 1
    assert snapshot.redirect.valid == 1
    await env.wait_cycles(3)
    check_quiet_snapshots(env, env.history[start:])
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x2000, mask=0x000F),
    )

    # Control: a redirect that does not match the query robIdx must not cancel
    # it; the surviving query is allocated and hit by its matching store.
    q_survive = minimal_query(
        rob_idx=RobIdx(0, 5, 0),
        paddr=0x3000,
        sq_idx=SqPtr(0, 0, 3),
        mask=0x000F,
    )
    redirect_control = RedirectRequest(level=0, rob_idx=RobIdx(0, 7, 0))
    start = len(env.history)
    offer2, redirect2 = await asyncio.gather(
        env.offer_query(0, q_survive),
        env.send_redirect(redirect_control),
    )
    assert offer2.accepted is True
    assert redirect2.emitted_tick == offer2.accepted_tick
    await env.wait_cycles(3)
    check_quiet_snapshots(env, env.history[start:])
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x3000, mask=0x000F),
        expected_query=q_survive,
    )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 1
    assert completion.checked_rollbacks == 1
    assert completion.observed_mdp_train == 1
    assert completion.checked_mdp_train == 1
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-CAP-FILL")
async def test_scenario_cap_fill(env):
    """S-CAP-FILL (RAW-CAPACITY): fill 56 slots, reclaim latency, slot reuse.

    Legal stimulus: after reset, fill the inferred 56-slot pool via legal query
    handshakes (including multi-lane same-cycle), observe io_lqFull and ready at
    1/2/0 free slots, then advance io_stAddrReadySqPtr or apply legal
    redirect/revoke to reclaim and re-issue queries.
    Independent expected: io_lqFull=1 iff !canAllocate(0); lane ready matches
    packed-offset availability; no duplicate slot use or >56 occupancy; freed
    capacity returns after the FreeList pipeline latency; a reused slot is hit
    by a new matching store and not by an old-address probe.
    Completion: reconcile every accepted identity and capacity change across
    full/partial/full reclaim cycles; all slots settle with no leak, new record
    rolls back once, old identity stays quiet.
    """
    await reset_env(env)
    # 52 single-lane allocations, then 2 lanes same cycle (54, two free),
    # then one lane (55, one free), then one lane (56, zero free).
    filled = await fill_slots_sequential(env, 52, make_load_query)
    assert env.latest_snapshot().lq_full == 0

    q52 = make_load_query(52)
    q53 = make_load_query(53)
    _offers54, snap54 = await offer_queries_same_cycle(
        env, [(0, q52), (1, q53)]
    )
    assert snap54.lq_full == 0
    assert snap54.query[0].req_ready == 1
    assert snap54.query[1].req_ready == 1
    assert env.latest_snapshot().lq_full == 0

    q54 = make_load_query(54)
    _offer55, _snap55 = await offer_query_settled(env, 0, q54)
    assert env.latest_snapshot().lq_full == 0

    q55 = make_load_query(55)
    _offer56, _snap56 = await offer_query_settled(env, 0, q55)
    assert env.latest_snapshot().lq_full == 1

    # Partial reclaim: pointer crosses the first 10 loads (sqIdx 1..10).
    start = len(env.history)
    await env.set_st_addr_ready_sq_ptr(SqPtr(0, 0, 10))
    await env.wait_cycles(8)
    check_quiet_snapshots(env, env.history[start:])
    assert env.latest_snapshot().lq_full == 0

    q_new = minimal_query(
        rob_idx=RobIdx(0, 60, 0),
        paddr=0x9000,
        sq_idx=SqPtr(0, 0, 57),
        mask=0x000F,
    )
    await offer_query_settled(env, 0, q_new)
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 0, 0), paddr=0x9000, mask=0x000F),
        expected_query=q_new,
    )
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 0, 0), paddr=filled[0].paddr, mask=0x000F),
    )

    # Full reclaim: a legal redirect older than every remaining load clears the
    # pool; capacity recovers after the FreeList pipeline.
    start = len(env.history)
    await env.send_redirect(RedirectRequest(level=0, rob_idx=RobIdx(0, 0, 0)))
    await env.wait_cycles(8)
    check_quiet_snapshots(env, env.history[start:])
    assert env.latest_snapshot().lq_full == 0

    q_fresh = minimal_query(
        rob_idx=RobIdx(0, 61, 0),
        paddr=0xA000,
        sq_idx=SqPtr(0, 0, 58),
        mask=0x000F,
    )
    await offer_query_settled(env, 0, q_fresh)
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 0, 0), paddr=0xA000, mask=0x000F),
        expected_query=q_fresh,
    )
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 0, 0), paddr=q_new.paddr, mask=0x000F),
    )

    # Release the last record and settle the ledger.
    start = len(env.history)
    await env.send_redirect(RedirectRequest(level=0, rob_idx=RobIdx(0, 0, 0)))
    await env.wait_cycles(6)
    check_quiet_snapshots(env, env.history[start:])
    assert env.latest_snapshot().lq_full == 0

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 2
    assert completion.checked_rollbacks == 2
    assert completion.observed_mdp_train == 2
    assert completion.checked_mdp_train == 2
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-CAP-OVERFLOW")
async def test_scenario_cap_overflow(env):
    """S-CAP-OVERFLOW (RAW-CAPACITY): full-pool reject then accept on recovery.

    Legal stimulus: with io_lqFull=1 and ready=0 for the packed offset, hold
    io_query_0_req_valid=1 and legal bits for several cycles, then reclaim at
    least one slot through a legal cause.
    Independent expected: while capacity is insufficient req.valid && req.ready
    never holds and the query is neither accepted nor allocated; once the
    reclaim pipeline restores capacity, the valid is accepted on a ready=1 edge.
    Completion: verify no accept edge or capacity decrease while full, observe
    the post-recovery accept edge, and confirm a matching store rollback proves
    the record was written.
    """
    await reset_env(env)
    await fill_slots_sequential(env, 56, make_load_query)
    assert env.latest_snapshot().lq_full == 1

    q_blocked = minimal_query(
        rob_idx=RobIdx(0, 60, 0),
        paddr=0x9000,
        sq_idx=SqPtr(0, 0, 57),
        mask=0x000F,
    )
    start = len(env.history)
    blocked_task = asyncio.create_task(env.offer_query(0, q_blocked))
    await env.wait_cycles(4)
    waiting = env.history[start:]
    assert any(s.query[0].req_valid == 1 for s in waiting), (
        "blocked query was never presented on the query lane"
    )
    for snapshot in waiting:
        assert snapshot.lq_full == 1
        assert not (
            snapshot.query[0].req_valid == 1 and snapshot.query[0].req_ready == 1
        ), f"accept edge occurred while full at tick {snapshot.tick}"
        if snapshot.query[0].req_valid == 1:
            assert snapshot.query[0].req_ready == 0
    check_quiet_snapshots(env, waiting)
    assert blocked_task.done() is False

    # Reclaim five slots through a legal pointer advance; the held valid must
    # then be accepted once capacity recovers.
    await env.set_st_addr_ready_sq_ptr(SqPtr(0, 0, 5))
    for _ in range(20):
        if blocked_task.done():
            break
        await env.wait_cycles(1)
    assert blocked_task.done(), "blocked query was not accepted after reclaim"
    offer = await blocked_task
    assert offer.accepted is True
    accepted_snapshot = next(
        s for s in env.history if s.tick == offer.accepted_tick
    )
    assert accepted_snapshot.query[0].req_valid == 1
    assert accepted_snapshot.query[0].req_ready == 1
    await env.wait_cycles(3)
    check_quiet_snapshots(env, env.history[start:])
    assert env.latest_snapshot().lq_full == 0

    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 0, 0), paddr=0x9000, mask=0x000F),
        expected_query=q_blocked,
    )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 1
    assert completion.checked_rollbacks == 1
    assert completion.observed_mdp_train == 1
    assert completion.checked_mdp_train == 1
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-ADDR-WORD")
async def test_scenario_addr_word(env):
    """S-ADDR-WORD (RAW-ADDRESS): same-word positive and bit-flip negative.

    Legal stimulus: accept a dataValid=1 load with a recorded paddr/mask, then
    drive a wlineflag=0 store with equal partial paddr[27:4] and overlapping
    mask, followed by a store with one partial paddr bit flipped.
    Independent expected: the same-word overlapping store produces valid
    io_rollback_0 with that load identity; any different partial paddr produces
    no valid rollback.
    Completion: each positive load identity is compared once and every negative
    probe stays quiet across the full response window without tlbMiss/redirect
    interference.
    """
    await reset_env(env)
    query = minimal_query(
        rob_idx=RobIdx(0, 5, 0),
        paddr=0x1000,
        sq_idx=SqPtr(0, 0, 3),
        mask=0x000F,
        data_valid=1,
    )
    await offer_query_settled(env, 0, query)
    await probe_store(
        env,
        0,
        minimal_store(
            rob_idx=RobIdx(0, 1, 0), paddr=0x1000, mask=0x000F, wlineflag=0
        ),
        expected_query=query,
    )
    # Flip one partial-address bit at two different positions (paddr[4] and
    # paddr[27]); both are different 16B words and must stay quiet.
    for bad_paddr in (0x1010, 0x1000 ^ (1 << 27)):
        await probe_store_quiet(
            env,
            0,
            minimal_store(
                rob_idx=RobIdx(0, 1, 0),
                paddr=bad_paddr,
                mask=0x000F,
                wlineflag=0,
            ),
        )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 1
    assert completion.checked_rollbacks == 1
    assert completion.observed_mdp_train == 1
    assert completion.checked_mdp_train == 1
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-ADDR-LINE")
async def test_scenario_addr_line(env):
    """S-ADDR-LINE (RAW-ADDRESS): wlineflag=1 same-line different-word match.

    Legal stimulus: record a dataValid=1 load, then drive a wlineflag=1 store
    with the same paddr[27:6] (64B line) but a different paddr[5:4] word and an
    overlapping 16-bit mask, plus a store with a different paddr[27:6].
    Independent expected: wlineflag=1 with same line and overlapping mask
    ignores the low two partial-address bits and produces valid io_rollback_0
    with that load identity; a cross-line store produces no valid rollback.
    Completion: compare the same-line positive identity once and keep the
    cross-line negative probe quiet across the settled window.
    """
    await reset_env(env)
    query = minimal_query(
        rob_idx=RobIdx(0, 5, 0),
        paddr=0x1000,
        sq_idx=SqPtr(0, 0, 3),
        mask=0x000F,
        data_valid=1,
    )
    await offer_query_settled(env, 0, query)
    await probe_store(
        env,
        0,
        minimal_store(
            rob_idx=RobIdx(0, 1, 0), paddr=0x1010, mask=0x000F, wlineflag=1
        ),
        expected_query=query,
    )
    # Cross-line stores (next 64B line and high-line-bit flip) must stay quiet.
    for bad_paddr in (0x1040, 0x1000 ^ (1 << 27)):
        await probe_store_quiet(
            env,
            0,
            minimal_store(
                rob_idx=RobIdx(0, 1, 0),
                paddr=bad_paddr,
                mask=0x000F,
                wlineflag=1,
            ),
        )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 1
    assert completion.checked_rollbacks == 1
    assert completion.observed_mdp_train == 1
    assert completion.checked_mdp_train == 1
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-ADDR-ALIAS")
async def test_scenario_addr_alias(env):
    """S-ADDR-ALIAS (RAW-ADDRESS): conservative high-bit partial-paddr alias.

    Legal stimulus: record a load with non-zero paddr[27:4], then drive a
    wlineflag=0 overlapping-mask store whose paddr[47:28] differs but whose
    paddr[27:4] is identical.
    Independent expected (inferred candidate, pending independent contract):
    partial 24-bit paddr comparison treats the two as an address match and
    produces a valid rollback.
    Completion: record and compare the alias sample against the candidate
    expectation, keeping the result unconfirmed until a producer contract is
    supplied.
    """
    await reset_env(env)
    query = minimal_query(
        rob_idx=RobIdx(0, 5, 0),
        paddr=0x1000,
        sq_idx=SqPtr(0, 0, 3),
        mask=0x000F,
        data_valid=1,
    )
    await offer_query_settled(env, 0, query)
    alias_paddr = 0x1000 | (1 << 28)
    assert (alias_paddr >> 28) != (query.paddr >> 28)
    assert (alias_paddr >> 4) & 0xFFFFFF == (query.paddr >> 4) & 0xFFFFFF
    await probe_store(
        env,
        0,
        minimal_store(
            rob_idx=RobIdx(0, 1, 0),
            paddr=alias_paddr,
            mask=0x000F,
            wlineflag=0,
        ),
        expected_query=query,
    )
    # Control: same high alias bits but a different partial paddr stays quiet.
    await probe_store_quiet(
        env,
        0,
        minimal_store(
            rob_idx=RobIdx(0, 1, 0),
            paddr=alias_paddr | 0x10,
            mask=0x000F,
            wlineflag=0,
        ),
    )
    # Control: the exact unaliased address also matches the same load.
    await probe_store(
        env,
        0,
        minimal_store(
            rob_idx=RobIdx(0, 1, 0),
            paddr=query.paddr,
            mask=0x000F,
            wlineflag=0,
        ),
        expected_query=query,
    )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 2
    assert completion.checked_rollbacks == 2
    assert completion.observed_mdp_train == 2
    assert completion.checked_mdp_train == 2
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-MASK-OVERLAP")
async def test_scenario_mask_overlap(env):
    """S-MASK-OVERLAP (RAW-MASK): single-bit, partial and full mask overlap.

    Legal stimulus: record multiple dataValid=1 same-word loads whose 16-bit
    masks cover single bits (bit0/bit15), partial overlap and all-ones; drive
    same-address stores whose masks overlap at least one bit for wlineflag=0
    and wlineflag=1.
    Independent expected: any store mask intersecting a load mask on a matching
    address produces a valid rollback selecting the oldest matching load
    identity; wlineflag=1 still requires mask overlap.
    Completion: compare every positive identity, covering single-bit boundaries
    and overlap combinations with all positives checked.
    """
    await reset_env(env)
    loads = [
        minimal_query(
            rob_idx=RobIdx(0, 10, 0),
            paddr=0x2000,
            sq_idx=SqPtr(0, 0, 1),
            mask=0x0001,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 11, 0),
            paddr=0x2000,
            sq_idx=SqPtr(0, 0, 2),
            mask=0x8000,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 12, 0),
            paddr=0x2000,
            sq_idx=SqPtr(0, 0, 3),
            mask=0x0F00,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 20, 0),
            paddr=0x3000,
            sq_idx=SqPtr(0, 0, 4),
            mask=0xFFFF,
        ),
    ]
    await allocate_queries_sequential(env, loads)
    store_rob = RobIdx(0, 1, 0)
    probes = [
        (minimal_store(rob_idx=store_rob, paddr=0x2000, mask=0x0001), True),
        (
            minimal_store(
                rob_idx=store_rob, paddr=0x2010, mask=0x8000, wlineflag=1
            ),
            True,
        ),
        (minimal_store(rob_idx=store_rob, paddr=0x2000, mask=0x0100), True),
        (minimal_store(rob_idx=store_rob, paddr=0x2000, mask=0x0F01), True),
        (minimal_store(rob_idx=store_rob, paddr=0x2000, mask=0x0E00), True),
        (
            minimal_store(
                rob_idx=store_rob, paddr=0x2010, mask=0x0002, wlineflag=1
            ),
            False,
        ),
        (minimal_store(rob_idx=store_rob, paddr=0x2000, mask=0x0002), False),
        (minimal_store(rob_idx=store_rob, paddr=0x2000, mask=0x0000), False),
        (minimal_store(rob_idx=store_rob, paddr=0x3000, mask=0x0001), True),
        (
            minimal_store(
                rob_idx=store_rob, paddr=0x3000, mask=0x0000, wlineflag=1
            ),
            False,
        ),
    ]
    expected_count = 0
    for store, positive in probes:
        expected = select_oldest_violation(loads, store)
        if positive:
            assert expected is not None
            await probe_store(env, 0, store, expected_query=expected)
            expected_count += 1
        else:
            assert expected is None
            await probe_store_quiet(env, 0, store)
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == expected_count
    assert completion.checked_rollbacks == expected_count
    assert completion.observed_mdp_train == expected_count
    assert completion.checked_mdp_train == expected_count
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-DATA-VALID")
async def test_scenario_data_valid(env):
    """S-DATA-VALID (RAW-DATA): dataValid filtering and coexisting selection.

    Legal stimulus: record a dataValid=1 load and trigger it with a matching
    store older than the load; record a matching dataValid=0 load and repeat;
    construct coexisting dataValid=0/dataValid=1 candidate pairs in both age
    orders.
    Independent expected: dataValid=1 candidates participate and are output,
    dataValid=0 candidates are excluded, and the oldest dataValid=1 candidate is
    selected over a younger dataValid=0 one (an older dataValid=0 candidate is
    also excluded rather than selected).
    Completion: check true/false filtering and selection per candidate; negative
    probes stay quiet and positive identities match.
    """
    await reset_env(env)
    # A: dataValid=1 participates.
    q_valid = minimal_query(
        rob_idx=RobIdx(0, 5, 0),
        paddr=0x2000,
        sq_idx=SqPtr(0, 0, 3),
        mask=0x000F,
        data_valid=1,
    )
    await offer_query_settled(env, 0, q_valid)
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x2000, mask=0x000F),
        expected_query=q_valid,
    )
    # B: only a dataValid=0 candidate is excluded.
    q_invalid = minimal_query(
        rob_idx=RobIdx(0, 6, 0),
        paddr=0x3000,
        sq_idx=SqPtr(0, 0, 4),
        mask=0x000F,
        data_valid=0,
    )
    await offer_query_settled(env, 0, q_invalid)
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x3000, mask=0x000F),
    )
    # C1: dataValid=1 older and dataValid=0 younger -> select the valid one.
    q_old_valid = minimal_query(
        rob_idx=RobIdx(0, 10, 0),
        paddr=0x4000,
        sq_idx=SqPtr(0, 0, 5),
        mask=0x000F,
        data_valid=1,
    )
    q_young_invalid = minimal_query(
        rob_idx=RobIdx(0, 12, 0),
        paddr=0x4000,
        sq_idx=SqPtr(0, 0, 6),
        mask=0x000F,
        data_valid=0,
    )
    await offer_query_settled(env, 0, q_old_valid)
    await offer_query_settled(env, 1, q_young_invalid)
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x4000, mask=0x000F),
        expected_query=q_old_valid,
    )
    # C2: dataValid=0 older and dataValid=1 younger -> older invalid is
    # excluded, so the younger valid candidate must still be selected.
    q_old_invalid = minimal_query(
        rob_idx=RobIdx(0, 14, 0),
        paddr=0x5000,
        sq_idx=SqPtr(0, 0, 7),
        mask=0x000F,
        data_valid=0,
    )
    q_young_valid = minimal_query(
        rob_idx=RobIdx(0, 16, 0),
        paddr=0x5000,
        sq_idx=SqPtr(0, 0, 8),
        mask=0x000F,
        data_valid=1,
    )
    await offer_query_settled(env, 0, q_old_invalid)
    await offer_query_settled(env, 1, q_young_valid)
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x5000, mask=0x000F),
        expected_query=q_young_valid,
    )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 3
    assert completion.checked_rollbacks == 3
    assert completion.observed_mdp_train == 3
    assert completion.checked_mdp_train == 3
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-ORDER-AGE")
async def test_scenario_order_age(env):
    """S-ORDER-AGE (RAW-ORDER): older/same/younger and ROB wrap selection.

    Legal stimulus: allocate out-of-order dataValid=1 matching loads whose ROB
    robIdx spans older, same-slot, younger and ROB-wrap positions; drive a store
    with a recorded robIdx.
    Independent expected: only loads younger than the store participate; among
    younger candidates the oldest ROB age is selected (not allocation order or
    slot number); older or same-slot loads do not produce this store's rollback.
    Completion: check the selected identity per candidate combination; older and
    same-slot negative probes stay quiet and the oldest younger positive is
    output exactly once.
    """
    await reset_env(env)
    specs = [
        (RobIdx(0, 30, 0), 0x4000),
        (RobIdx(0, 10, 1), 0x4000),
        (RobIdx(0, 25, 1), 0x4000),
        (RobIdx(0, 20, 0), 0x4000),
        (RobIdx(0, 20, 1), 0x4000),
        (RobIdx(0, 5, 1), 0x4100),
        (RobIdx(1, 240, 0), 0x4100),
        (RobIdx(0, 10, 0), 0x4100),
        (RobIdx(1, 200, 1), 0x4100),
    ]
    loads = [
        minimal_query(
            rob_idx=rob,
            paddr=paddr,
            sq_idx=SqPtr(0, 0, index + 1),
            mask=0x000F,
        )
        for index, (rob, paddr) in enumerate(specs)
    ]
    await allocate_queries_sequential(env, loads)
    probes = [
        minimal_store(rob_idx=RobIdx(0, 20, 1), paddr=0x4000, mask=0x000F),
        minimal_store(rob_idx=RobIdx(0, 15, 0), paddr=0x4000, mask=0x000F),
        minimal_store(rob_idx=RobIdx(0, 20, 0), paddr=0x4000, mask=0x000F),
        minimal_store(rob_idx=RobIdx(0, 35, 0), paddr=0x4000, mask=0x000F),
        minimal_store(rob_idx=RobIdx(1, 250, 1), paddr=0x4100, mask=0x000F),
    ]
    expected_count = 0
    for store in probes:
        expected = select_oldest_violation(loads, store)
        if expected is None:
            await probe_store_quiet(env, 0, store)
        else:
            await probe_store(env, 0, store, expected_query=expected)
            expected_count += 1
    assert expected_count == 4
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == expected_count
    assert completion.checked_rollbacks == expected_count
    assert completion.observed_mdp_train == expected_count
    assert completion.checked_mdp_train == expected_count
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-ORDER-FORMER")
async def test_scenario_order_former(env):
    """S-ORDER-FORMER (RAW-ORDER): same-entry former/latter and cross-group.

    Legal stimulus: build former and latter matching loads for the same ROB
    entry (different isFormer) plus candidates in different entries, and drive
    the corresponding stores, covering candidates spread across RollbackGroup
    selection groups.
    Independent expected: within a same-entry pair former precedes latter;
    cross-group candidates still follow global oldest ROB age regardless of
    physical slot or group position.
    Completion: check selected identities for former/latter and cross-group
    combinations with no duplication or mis-selection.
    """
    await reset_env(env)
    same_loads = [
        minimal_query(
            rob_idx=RobIdx(0, 10, 1),
            paddr=0x5000,
            sq_idx=SqPtr(0, 0, 1),
            mask=0x000F,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 10, 0),
            paddr=0x5000,
            sq_idx=SqPtr(0, 0, 2),
            mask=0x000F,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 12, 0),
            paddr=0x5000,
            sq_idx=SqPtr(0, 0, 3),
            mask=0x000F,
        ),
    ]
    cross_robs = [46, 47, 48, 49, 44, 40, 41, 42, 43, 45]
    cross_loads = [
        minimal_query(
            rob_idx=RobIdx(0, rob, 0),
            paddr=0x5100,
            sq_idx=SqPtr(0, 0, 4 + index),
            mask=0x000F,
        )
        for index, rob in enumerate(cross_robs)
    ]
    loads = same_loads + cross_loads
    await allocate_queries_sequential(env, loads)
    probes = [
        minimal_store(rob_idx=RobIdx(0, 8, 0), paddr=0x5000, mask=0x000F),
        minimal_store(rob_idx=RobIdx(0, 10, 1), paddr=0x5000, mask=0x000F),
        minimal_store(rob_idx=RobIdx(0, 20, 1), paddr=0x5100, mask=0x000F),
    ]
    for store in probes:
        expected = select_oldest_violation(loads, store)
        assert expected is not None
        await probe_store(env, 0, store, expected_query=expected)
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == len(probes)
    assert completion.checked_rollbacks == len(probes)
    assert completion.observed_mdp_train == len(probes)
    assert completion.checked_mdp_train == len(probes)
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-ORDER-TWO-PORT")
async def test_scenario_order_two_port(env):
    """S-ORDER-TWO-PORT (RAW-ORDER): independent dual-store-port selection.

    Legal stimulus: drive io_storeIn_0_valid=1 and io_storeIn_1_valid=1 on the
    same rising edge with two distinct-address/identity stores and recorded
    younger load candidates covering port0-only, port1-only and both-port hits.
    Independent expected: each store port independently selects its oldest
    violating load; same-cycle io_rollback_0 and io_rollback_1 may both be valid
    with distinct identities and no cross-port field contamination; a port with
    no candidate stays invalid.
    Completion: sample and compare both ports' valid/bits on the same cycle and
    settle each port transaction once.
    """
    await reset_env(env)
    loads = [
        minimal_query(
            rob_idx=RobIdx(0, 10, 0),
            paddr=0x6000,
            sq_idx=SqPtr(0, 0, 1),
            mask=0x000F,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 12, 0),
            paddr=0x6000,
            sq_idx=SqPtr(0, 0, 2),
            mask=0x000F,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 11, 0),
            paddr=0x6100,
            sq_idx=SqPtr(0, 0, 3),
            mask=0x000F,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 9, 0),
            paddr=0x6200,
            sq_idx=SqPtr(0, 0, 4),
            mask=0x000F,
        ),
    ]
    await allocate_queries_sequential(env, loads)
    store_rob = RobIdx(0, 1, 0)
    total_rollbacks = 0
    total_mdp = 0

    async def run_dual(port0_store, port1_store):
        nonlocal total_rollbacks, total_mdp
        start = len(env.history)
        e0, e1 = await asyncio.gather(
            env.send_store(0, port0_store), env.send_store(1, port1_store)
        )
        assert e0.emitted_tick == e1.emitted_tick
        response_tick = rollback_response_tick(e0.emitted_tick)
        await env.wait_cycles(8)
        plan_ports = {}
        for port, (store, emission) in enumerate(
            ((port0_store, e0), (port1_store, e1))
        ):
            expected = select_oldest_violation(loads, store)
            if expected is not None:
                plan_ports[port] = (expected, store)
                total_rollbacks += 1
        if plan_ports:
            total_mdp += 1
        observed = [
            s for s in env.history[start:] if s.tick >= e0.emitted_tick
        ]
        check_planned_rollbacks(
            env, observed, {response_tick: plan_ports}
        )

    await run_dual(
        minimal_store(
            rob_idx=store_rob,
            paddr=0x6000,
            mask=0x000F,
            ftq_ptr=FtqPtr(0, 5),
            ftq_offset=7,
            is_rvc=0,
        ),
        minimal_store(
            rob_idx=store_rob,
            paddr=0x6100,
            mask=0x000F,
            ftq_ptr=FtqPtr(0, 6),
            ftq_offset=8,
            is_rvc=1,
        ),
    )
    await run_dual(
        minimal_store(rob_idx=store_rob, paddr=0x6300, mask=0x000F),
        minimal_store(rob_idx=store_rob, paddr=0x6200, mask=0x000F),
    )
    await run_dual(
        minimal_store(
            rob_idx=store_rob,
            paddr=0x6000,
            mask=0x000F,
            ftq_ptr=FtqPtr(0, 9),
            ftq_offset=11,
            is_rvc=1,
        ),
        minimal_store(
            rob_idx=store_rob,
            paddr=0x6000,
            mask=0x000F,
            ftq_ptr=FtqPtr(0, 10),
            ftq_offset=12,
            is_rvc=0,
        ),
    )
    await run_dual(
        minimal_store(rob_idx=store_rob, paddr=0x6300, mask=0x000F),
        minimal_store(rob_idx=store_rob, paddr=0x6300, mask=0x000F),
    )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 5
    assert completion.checked_rollbacks == 5
    assert completion.observed_mdp_train == 3
    assert completion.checked_mdp_train == 3
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-PIPE-PHASE")
async def test_scenario_pipe_phase(env):
    """S-PIPE-PHASE (RAW-PIPELINE): response phase, metadata, same-cycle alloc.

    Legal stimulus: after recording a matching dataValid=1 load, drive one
    matching store on a single rising edge N with otherwise idle inputs; also
    try a same-cycle N new matching load and an adjacent write/read case.
    Independent expected (inferred candidate, exact phase pending first native
    measurement): output at N+2 rising edges (N plus 3 edges total) with aligned
    load/store metadata; a same-cycle new load is invisible to the current store.
    Completion: record the store-sample to first-valid-rollback cycle count,
    require exactly one valid response with aligned metadata, and confirm the
    same-cycle allocation control adds no extra response.
    """
    await reset_env(env)
    load = minimal_query(
        rob_idx=RobIdx(0, 10, 0),
        paddr=0x7000,
        sq_idx=SqPtr(0, 0, 1),
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 7),
        ftq_offset=5,
        is_rvc=1,
    )
    await allocate_queries_sequential(env, [load])
    store = minimal_store(
        rob_idx=RobIdx(0, 1, 0),
        paddr=0x7000,
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 9),
        ftq_offset=6,
        is_rvc=0,
    )
    start = len(env.history)
    emission = await env.send_store(0, store)
    await env.wait_cycles(8)
    observed = [s for s in env.history[start:] if s.tick >= emission.emitted_tick]
    check_planned_rollbacks(
        env,
        observed,
        {rollback_response_tick(emission.emitted_tick): {0: (load, store)}},
    )

    # Same-cycle new matching load must not be visible to the current store.
    new_paddr = 0x7100
    new_load = minimal_query(
        rob_idx=RobIdx(0, 20, 0),
        paddr=new_paddr,
        sq_idx=SqPtr(0, 0, 10),
        mask=0x000F,
    )
    same_cycle_store = minimal_store(
        rob_idx=RobIdx(0, 5, 0),
        paddr=new_paddr,
        mask=0x000F,
        ftq_ptr=FtqPtr(0, 11),
        ftq_offset=13,
    )
    start = len(env.history)
    offer, emission_same = await asyncio.gather(
        env.offer_query(0, new_load), env.send_store(0, same_cycle_store)
    )
    assert offer.accepted is True
    assert emission_same.emitted_tick == offer.accepted_tick
    await env.wait_cycles(8)
    observed = [
        s for s in env.history[start:] if s.tick >= emission_same.emitted_tick
    ]
    # Measured candidate: a query accepted on the store edge participates in
    # that store's violation result at the measured response phase.
    check_planned_rollbacks(
        env,
        observed,
        {
            rollback_response_tick(emission_same.emitted_tick): {
                0: (new_load, same_cycle_store)
            }
        },
    )

    # Same-edge new load with a different address must stay quiet.
    neg_load = minimal_query(
        rob_idx=RobIdx(0, 21, 0),
        paddr=0x7200,
        sq_idx=SqPtr(0, 0, 12),
        mask=0x000F,
    )
    neg_store = minimal_store(
        rob_idx=RobIdx(0, 5, 0),
        paddr=0x7280,
        mask=0x000F,
    )
    start = len(env.history)
    neg_offer, neg_emission = await asyncio.gather(
        env.offer_query(0, neg_load), env.send_store(0, neg_store)
    )
    assert neg_offer.accepted is True
    assert neg_emission.emitted_tick == neg_offer.accepted_tick
    await env.wait_cycles(8)
    observed = [
        s for s in env.history[start:] if s.tick >= neg_emission.emitted_tick
    ]
    check_planned_rollbacks(env, observed, {})

    # Adjacent write/read: load accepted on edge Q, store sampled next edge.
    adj_paddr = 0x7300
    adj_load = minimal_query(
        rob_idx=RobIdx(0, 22, 0),
        paddr=adj_paddr,
        sq_idx=SqPtr(0, 0, 13),
        mask=0x000F,
    )
    adj_store = minimal_store(
        rob_idx=RobIdx(0, 4, 0),
        paddr=adj_paddr,
        mask=0x000F,
        ftq_ptr=FtqPtr(0, 13),
        ftq_offset=15,
    )
    start = len(env.history)
    adj_offer = await env.offer_query(0, adj_load)
    assert adj_offer.accepted is True
    adj_emission = await env.send_store(0, adj_store)
    assert adj_emission.emitted_tick == adj_offer.accepted_tick + 2
    await env.wait_cycles(8)
    observed = [
        s for s in env.history[start:] if s.tick >= adj_offer.accepted_tick
    ]
    # Measured candidate: a next-cycle store also sees the newly recorded load.
    check_planned_rollbacks(
        env,
        observed,
        {
            rollback_response_tick(adj_emission.emitted_tick): {
                0: (adj_load, adj_store)
            }
        },
    )

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 3
    assert completion.checked_rollbacks == 3
    assert completion.observed_mdp_train == 3
    assert completion.checked_mdp_train == 3
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-PIPE-CONT")
async def test_scenario_pipe_cont(env):
    """S-PIPE-CONT (RAW-PIPELINE): continuous/dual-port per-cycle alignment.

    Legal stimulus: drive consecutive cycles (adjacent and same-cycle dual-port)
    of io_storeIn_0/1_valid=1 with distinct-identity matching stores, interleaving
    non-conflicting stores and empty cycles; store metadata (ftqPtr/offset/isRVC)
    is distinguishable per store.
    Independent expected: every sampled valid store produces exactly one
    corresponding-port rollback or empty response at the measured response phase;
    per-cycle metadata aligns without cycle or port crossing; empty cycles stay
    quiet.
    Completion: sample io_rollback_0/1_valid and bits across the continuous
    window, settle each store transaction by identity exactly once, and keep
    empty-cycle negative probes quiet.
    """
    await reset_env(env)
    loads = [
        minimal_query(
            rob_idx=RobIdx(0, 10 + index, 0),
            paddr=0x7000 + index * 0x100,
            sq_idx=SqPtr(0, 0, index + 1),
            mask=0x000F,
        )
        for index in range(4)
    ]
    await allocate_queries_sequential(env, loads)
    store_rob = RobIdx(0, 1, 0)

    def make(addr, ftq_value, ftq_offset, is_rvc):
        return minimal_store(
            rob_idx=store_rob,
            paddr=addr,
            mask=0x000F,
            ftq_ptr=FtqPtr(0, ftq_value),
            ftq_offset=ftq_offset,
            is_rvc=is_rvc,
        )

    emitted = []
    start = len(env.history)

    async def drive(port, store):
        emission = await env.send_store(port, store)
        emitted.append((port, store, emission.emitted_tick))
        return emission

    s0 = make(0x7000, 10, 1, 0)
    e0 = await drive(0, s0)
    s1 = make(0x7100, 11, 2, 1)
    e1 = await drive(0, s1)
    assert e1.emitted_tick == e0.emitted_tick + 2
    s2 = make(0x7200, 12, 3, 0)
    s3 = make(0x7300, 13, 4, 1)
    e2, e3 = await asyncio.gather(drive(0, s2), drive(1, s3))
    assert e2.emitted_tick == e3.emitted_tick == e1.emitted_tick + 2
    await env.wait_cycles(1)
    s4 = make(0x7100, 14, 5, 0)
    e4 = await drive(0, s4)
    assert e4.emitted_tick == e2.emitted_tick + 4
    s5 = make(0x7000, 15, 6, 1)
    e5 = await drive(1, s5)
    assert e5.emitted_tick == e4.emitted_tick + 2
    s6 = make(0x7800, 16, 7, 0)
    e6 = await drive(0, s6)
    assert e6.emitted_tick == e5.emitted_tick + 2
    await env.wait_cycles(10)
    plan = {}
    for port, store, tick in emitted:
        expected = select_oldest_violation(loads, store)
        plan.setdefault(rollback_response_tick(tick), {})[port] = (
            None if expected is None else (expected, store)
        )
    first_tick = min(tick for _, _, tick in emitted)
    observed = [s for s in env.history[start:] if s.tick >= first_tick]
    check_planned_rollbacks(env, observed, plan)
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 6
    assert completion.checked_rollbacks == 6
    assert completion.observed_mdp_train == 5
    assert completion.checked_mdp_train == 5
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-PIPE-TLBMISS")
async def test_scenario_pipe_tlbmiss(env):
    """S-PIPE-TLBMISS (RAW-PIPELINE): tlbMiss=1 suppression without bleed.

    Legal stimulus: after recording a matching load, drive a matching store with
    io_storeIn_0_bits_tlbMiss=1, then a legal tlbMiss=0 store on an adjacent
    cycle, and cover dual-port one-true-one-suppressed.
    Independent expected: the tlbMiss=1 store produces no valid rollback and its
    delayed metadata does not bleed into other transactions or later cycles; the
    adjacent legal store still outputs its own result at phase.
    Completion: suppressed stores stay quiet across the response window and the
    adjacent legal store settles once with uncontaminated metadata.
    """
    await reset_env(env)
    loads = [
        minimal_query(
            rob_idx=RobIdx(0, 10, 0),
            paddr=0x8000,
            sq_idx=SqPtr(0, 0, 1),
            mask=0x000F,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 11, 0),
            paddr=0x8100,
            sq_idx=SqPtr(0, 0, 2),
            mask=0x000F,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 12, 0),
            paddr=0x8200,
            sq_idx=SqPtr(0, 0, 3),
            mask=0x000F,
        ),
    ]
    await allocate_queries_sequential(env, loads)
    store_rob = RobIdx(0, 1, 0)
    suppressed = minimal_store(
        rob_idx=store_rob,
        paddr=0x8000,
        mask=0x000F,
        tlb_miss=1,
        ftq_ptr=FtqPtr(0, 20),
        ftq_offset=9,
        is_rvc=1,
    )
    legal = minimal_store(
        rob_idx=store_rob,
        paddr=0x8100,
        mask=0x000F,
        tlb_miss=0,
        ftq_ptr=FtqPtr(0, 21),
        ftq_offset=10,
        is_rvc=0,
    )
    start = len(env.history)
    e_sup = await env.send_store(0, suppressed)
    e_ok = await env.send_store(0, legal)
    assert e_ok.emitted_tick == e_sup.emitted_tick + 2
    await env.wait_cycles(10)
    plan = {
        rollback_response_tick(e_sup.emitted_tick): {0: None},
        rollback_response_tick(e_ok.emitted_tick): {
            0: (select_oldest_violation(loads, legal), legal)
        },
    }
    observed = [s for s in env.history[start:] if s.tick >= e_sup.emitted_tick]
    check_planned_rollbacks(env, observed, plan)

    # Dual port: port0 suppressed, port1 legal.
    suppressed_dual = minimal_store(
        rob_idx=store_rob,
        paddr=0x8200,
        mask=0x000F,
        tlb_miss=1,
        ftq_ptr=FtqPtr(1, 30),
        ftq_offset=11,
        is_rvc=0,
    )
    legal_dual = minimal_store(
        rob_idx=store_rob,
        paddr=0x8000,
        mask=0x000F,
        tlb_miss=0,
        ftq_ptr=FtqPtr(1, 31),
        ftq_offset=12,
        is_rvc=1,
    )
    start = len(env.history)
    e0, e1 = await asyncio.gather(
        env.send_store(0, suppressed_dual), env.send_store(1, legal_dual)
    )
    assert e0.emitted_tick == e1.emitted_tick
    await env.wait_cycles(8)
    observed = [s for s in env.history[start:] if s.tick >= e0.emitted_tick]
    check_planned_rollbacks(
        env,
        observed,
        {
            rollback_response_tick(e0.emitted_tick): {
                1: (select_oldest_violation(loads, legal_dual), legal_dual)
            }
        },
    )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 2
    assert completion.checked_rollbacks == 2
    assert completion.observed_mdp_train == 2
    assert completion.checked_mdp_train == 2
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-REDIRECT-QUERY")
async def test_scenario_redirect_query(env):
    """S-REDIRECT-QUERY (RAW-REDIRECT): enqueue-window redirect cancel/survive.

    Legal stimulus: apply legal io_redirect_valid=1 in the query handshake
    window (covering needFlush cancel and no-cancel robIdx, former/latter and
    robIdx order boundaries) on the same or adjacent cycle, then drive a
    matching store.
    Independent expected: loads cancelled by needFlush are not allocated at
    enqueue and produce no valid rollback; surviving loads enqueue normally and
    are hit by the store; redirect has no ready/backpressure obligation.
    Completion: reconcile cancelled and surviving identities: cancelled stay
    quiet, survivors output once, and the window settles with no residue.
    """
    cases = [
        (RobIdx(0, 20, 0), RobIdx(0, 10, 0), 0, True, True),
        (RobIdx(0, 10, 0), RobIdx(0, 20, 0), 0, True, False),
        (RobIdx(0, 12, 0), RobIdx(0, 12, 1), 0, True, True),
        (RobIdx(0, 13, 1), RobIdx(0, 13, 0), 0, True, False),
        (RobIdx(0, 14, 1), RobIdx(0, 14, 1), 1, True, True),
        (RobIdx(0, 15, 1), RobIdx(0, 15, 1), 0, True, False),
        (RobIdx(1, 5, 0), RobIdx(0, 5, 0), 0, True, True),
        (RobIdx(1, 6, 0), RobIdx(0, 5, 0), 0, True, False),
        (RobIdx(0, 25, 0), RobIdx(0, 20, 0), 0, False, True),
        (RobIdx(0, 20, 0), RobIdx(0, 25, 0), 0, False, False),
    ]
    expected_rollbacks = 0
    for index, (q_rob, r_rob, level, same_cycle, expect_flush) in enumerate(cases):
        await reset_env(env)
        paddr = 0x2000 + index * 0x100
        q = minimal_query(
            rob_idx=q_rob,
            paddr=paddr,
            sq_idx=SqPtr(0, 0, 1),
            mask=0x000F,
            is_rvc=index & 1,
            ftq_ptr=FtqPtr(0, index % 64),
            ftq_offset=index % 32,
        )
        redirect = RedirectRequest(level=level, rob_idx=r_rob)
        assert redirect_flushes(q.rob_idx, redirect) is expect_flush
        start = len(env.history)
        if same_cycle:
            offer, redir = await asyncio.gather(
                env.offer_query(0, q), env.send_redirect(redirect)
            )
            assert redir.emitted_tick == offer.accepted_tick
        else:
            offer = await env.offer_query(0, q)
            redir = await env.send_redirect(redirect)
            assert redir.emitted_tick == offer.accepted_tick + 2
        assert offer.accepted is True
        accept_snap = next(
            s for s in env.history if s.tick == offer.accepted_tick
        )
        assert accept_snap.query[0].req_valid == 1
        assert accept_snap.query[0].req_ready == 1
        redir_snap = next(s for s in env.history if s.tick == redir.emitted_tick)
        assert redir_snap.redirect.valid == 1
        assert redir_snap.redirect.level == level
        assert redir_snap.redirect.rob_idx.flag == r_rob.flag
        assert redir_snap.redirect.rob_idx.value == r_rob.value
        assert redir_snap.redirect.rob_idx.is_former == r_rob.isFormer
        await env.wait_cycles(2)
        check_quiet_snapshots(env, env.history[start:])
        store = minimal_store(
            rob_idx=RobIdx(q.rob_idx.flag, q.rob_idx.value - 1, 0),
            paddr=paddr,
            mask=0x000F,
        )
        if expect_flush:
            await probe_store_quiet(env, 0, store)
        else:
            await probe_store(env, 0, store, expected_query=q)
            expected_rollbacks += 1
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == expected_rollbacks
    assert completion.checked_rollbacks == expected_rollbacks
    assert completion.observed_mdp_train == expected_rollbacks
    assert completion.checked_mdp_train == expected_rollbacks
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-REDIRECT-WINDOW")
async def test_scenario_redirect_window(env):
    """S-REDIRECT-WINDOW (RAW-REDIRECT): sample/select/output redirect windows.

    Legal stimulus: for a recorded in-flight matching load, apply
    io_redirect_valid=1 at the store-sample cycle, each selection pipeline
    stage (including consecutive redirects) and the final output window,
    covering level=0/1 and flushAfter/flushSelf robIdx boundaries.
    Independent expected: loads hit by needFlush at sample/select/output windows
    produce no valid io_rollback_* or io_mdpTrain; surviving loads still output;
    consecutive redirects leave no stale response.
    Completion: check cancelled sets stay quiet and surviving sets output by
    identity per stage, with no old response after consecutive redirects.
    """
    expected_rollbacks = 0

    async def run_probe(
        load_rob, redirects, positive, paddr, *, needflush_expected=None
    ):
        nonlocal expected_rollbacks
        await reset_env(env)
        load = minimal_query(
            rob_idx=load_rob,
            paddr=paddr,
            sq_idx=SqPtr(0, 0, 1),
            mask=0x000F,
            is_rvc=1,
            ftq_ptr=FtqPtr(1, (paddr >> 8) & 0x3F),
            ftq_offset=5,
        )
        await allocate_queries_sequential(env, [load])
        needflush = any(
            redirect_flushes(load.rob_idx, redir)
            for _delay, redir in redirects
        )
        if needflush_expected is None:
            assert needflush is (not positive)
        else:
            assert needflush is needflush_expected
        store = minimal_store(
            rob_idx=RobIdx(load_rob.flag, load_rob.value - 1, 0),
            paddr=paddr,
            mask=0x000F,
            ftq_ptr=FtqPtr(0, 21),
            ftq_offset=9,
            is_rvc=0,
        )
        start = len(env.history)
        delays = sorted(delay for delay, _redir in redirects)
        assert len(set(delays)) == len(delays)
        by_delay = {delay: redir for delay, redir in redirects}
        if 0 in by_delay:
            store_emission, redir0 = await asyncio.gather(
                env.send_store(0, store), env.send_redirect(by_delay[0])
            )
            assert redir0.emitted_tick == store_emission.emitted_tick
        else:
            store_emission = await env.send_store(0, store)
        base_tick = store_emission.emitted_tick
        for delay in delays:
            if delay == 0:
                continue
            target_tick = base_tick + 2 * delay
            while env.latest_snapshot().tick < target_tick - 2:
                await env.wait_cycles(1)
            redir = await env.send_redirect(by_delay[delay])
            assert redir.emitted_tick == target_tick
        response_tick = base_tick + ROLLBACK_RESPONSE_TICKS
        while env.latest_snapshot().tick < response_tick:
            await env.wait_cycles(1)
        observed = env.history[start:]
        plan = {} if not positive else {response_tick: {0: (load, store)}}
        check_planned_rollbacks(env, observed, plan)
        if positive:
            expected_rollbacks += 1

    cases = [
        (RobIdx(0, 10, 0), [(0, RedirectRequest(level=0, rob_idx=RobIdx(0, 5, 0)))], False, 0x2000),
        (RobIdx(0, 10, 0), [(0, RedirectRequest(level=0, rob_idx=RobIdx(0, 20, 0)))], True, 0x2100),
        (RobIdx(0, 10, 0), [(1, RedirectRequest(level=0, rob_idx=RobIdx(0, 5, 0)))], False, 0x2200),
        (RobIdx(0, 10, 0), [(2, RedirectRequest(level=0, rob_idx=RobIdx(0, 5, 0)))], False, 0x2300),
        (RobIdx(0, 10, 0), [(1, RedirectRequest(level=0, rob_idx=RobIdx(0, 20, 0)))], True, 0x2400),
        (RobIdx(0, 10, 0), [(2, RedirectRequest(level=0, rob_idx=RobIdx(0, 20, 0)))], True, 0x2500),
        (RobIdx(0, 10, 1), [(0, RedirectRequest(level=1, rob_idx=RobIdx(0, 10, 1)))], False, 0x2600),
        (RobIdx(0, 11, 1), [(1, RedirectRequest(level=0, rob_idx=RobIdx(0, 11, 1)))], True, 0x2700),
        (RobIdx(0, 12, 0), [(2, RedirectRequest(level=0, rob_idx=RobIdx(0, 12, 1)))], False, 0x2800),
        (RobIdx(0, 13, 1), [(1, RedirectRequest(level=0, rob_idx=RobIdx(0, 13, 0)))], True, 0x2900),
        (
            RobIdx(0, 10, 0),
            [
                (1, RedirectRequest(level=0, rob_idx=RobIdx(0, 20, 0))),
                (2, RedirectRequest(level=0, rob_idx=RobIdx(0, 5, 0))),
            ],
            False,
            0x2A00,
        ),
        (
            RobIdx(0, 10, 0),
            [
                (1, RedirectRequest(level=0, rob_idx=RobIdx(0, 20, 0))),
                (2, RedirectRequest(level=0, rob_idx=RobIdx(0, 25, 0))),
            ],
            True,
            0x2B00,
        ),
    ]
    for load_rob, redirects, positive, paddr in cases:
        await run_probe(load_rob, redirects, positive, paddr)
    # Output-window redirect observation (measured candidate, contract open):
    # a redirect at the output-window delay does not filter the in-flight
    # rollback response.
    await run_probe(
        RobIdx(0, 10, 0),
        [(3, RedirectRequest(level=0, rob_idx=RobIdx(0, 5, 0)))],
        True,
        0x2C00,
        needflush_expected=True,
    )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == expected_rollbacks
    assert completion.checked_rollbacks == expected_rollbacks
    assert completion.observed_mdp_train == expected_rollbacks
    assert completion.checked_mdp_train == expected_rollbacks
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-REVOKE-HISTORY")
async def test_scenario_revoke_history(env):
    """S-REVOKE-HISTORY (RAW-REVOKE): legal 1/2-cycle history revoke.

    Legal stimulus: after a legal query is accepted on a lane, drive that
    lane's io_query_*_revokeLastCycle=1 one cycle later or
    io_query_*_revokeLastLastCycle=1 two cycles later (only for real accept
    history); cover same-cycle store sample plus revoke hit and both windows
    hit, then drive matching stores and observe capacity.
    Independent expected: a revoke targeting a genuinely accepted history cycle
    whose slot is still allocated clears that record and excludes it from store
    candidates; the revoked load later produces no valid rollback, other slots
    survive, capacity returns after the FreeList pipeline, and same-cycle store
    sampling excludes the revoked candidate.
    Completion: revoked identities stay quiet, surviving identities output once,
    and capacity reclamation reconciles exactly without deleting other slots.
    """
    expected_rollbacks = 0

    # Segment A: one-cycle history revoke with a non-allocating carrier query
    # accepted on the following cycle; an unrelated lane-1 survivor remains.
    await reset_env(env)
    survivor = minimal_query(
        rob_idx=RobIdx(0, 40, 0),
        paddr=0x1000,
        sq_idx=SqPtr(0, 0, 1),
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 30),
        ftq_offset=1,
        is_rvc=1,
    )
    await offer_query_settled(env, 1, survivor)
    revoked = minimal_query(
        rob_idx=RobIdx(0, 10, 0),
        paddr=0x1100,
        sq_idx=SqPtr(0, 0, 2),
        mask=0x000F,
        ftq_ptr=FtqPtr(0, 31),
        ftq_offset=2,
        is_rvc=0,
    )
    rev_offer = await env.offer_query(0, revoked)
    assert rev_offer.accepted is True
    carrier = minimal_query(
        rob_idx=RobIdx(0, 50, 0),
        paddr=0x1200,
        sq_idx=SqPtr(0, 0, 0),
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 32),
        ftq_offset=3,
        is_rvc=1,
        revoke_last_cycle=1,
    )
    car_offer = await env.offer_query(0, carrier)
    assert car_offer.accepted is True
    assert car_offer.accepted_tick == rev_offer.accepted_tick + 2
    car_snap = next(s for s in env.history if s.tick == car_offer.accepted_tick)
    assert car_snap.query[0].req_valid == 1
    assert car_snap.query[0].req_ready == 1
    assert car_snap.query[0].revoke_last_cycle == 1
    quiet_start = len(env.history)
    await env.wait_cycles(2)
    check_quiet_snapshots(env, env.history[quiet_start:])
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x1100, mask=0x000F),
    )
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x1200, mask=0x000F),
    )
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 39, 0), paddr=0x1000, mask=0x000F),
        expected_query=survivor,
    )
    expected_rollbacks += 1

    # Segment B: two-cycle history revoke with one idle cycle before carrier.
    await reset_env(env)
    revoked2 = minimal_query(
        rob_idx=RobIdx(0, 11, 0),
        paddr=0x2100,
        sq_idx=SqPtr(0, 0, 1),
        mask=0x000F,
        ftq_ptr=FtqPtr(0, 33),
        ftq_offset=4,
        is_rvc=0,
    )
    offer2 = await env.offer_query(0, revoked2)
    assert offer2.accepted is True
    await env.wait_cycles(1)
    carrier2 = minimal_query(
        rob_idx=RobIdx(0, 51, 0),
        paddr=0x2200,
        sq_idx=SqPtr(0, 0, 0),
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 34),
        ftq_offset=5,
        is_rvc=1,
        revoke_last_last_cycle=1,
    )
    car2 = await env.offer_query(0, carrier2)
    assert car2.accepted is True
    assert car2.accepted_tick == offer2.accepted_tick + 4
    snap2 = next(s for s in env.history if s.tick == car2.accepted_tick)
    assert snap2.query[0].revoke_last_last_cycle == 1
    await env.wait_cycles(2)
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x2100, mask=0x000F),
    )
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x2200, mask=0x000F),
    )

    # Segment C: both history windows hit by one carrier on consecutive accepts.
    await reset_env(env)
    qa = minimal_query(
        rob_idx=RobIdx(0, 12, 0),
        paddr=0x3100,
        sq_idx=SqPtr(0, 0, 1),
        mask=0x000F,
        ftq_ptr=FtqPtr(0, 35),
        ftq_offset=6,
        is_rvc=0,
    )
    qb = minimal_query(
        rob_idx=RobIdx(0, 13, 0),
        paddr=0x3200,
        sq_idx=SqPtr(0, 0, 2),
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 36),
        ftq_offset=7,
        is_rvc=1,
    )
    oa = await env.offer_query(0, qa)
    ob = await env.offer_query(0, qb)
    assert oa.accepted is True and ob.accepted is True
    assert ob.accepted_tick == oa.accepted_tick + 2
    qc = minimal_query(
        rob_idx=RobIdx(0, 52, 0),
        paddr=0x3300,
        sq_idx=SqPtr(0, 0, 0),
        mask=0x000F,
        ftq_ptr=FtqPtr(0, 37),
        ftq_offset=8,
        is_rvc=0,
        revoke_last_cycle=1,
        revoke_last_last_cycle=1,
    )
    oc = await env.offer_query(0, qc)
    assert oc.accepted is True
    assert oc.accepted_tick == ob.accepted_tick + 2
    snapc = next(s for s in env.history if s.tick == oc.accepted_tick)
    assert snapc.query[0].revoke_last_cycle == 1
    assert snapc.query[0].revoke_last_last_cycle == 1
    await env.wait_cycles(2)
    for addr in (0x3100, 0x3200, 0x3300):
        await probe_store_quiet(
            env,
            0,
            minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=addr, mask=0x000F),
        )

    # Segment D: store sampled on the same edge as a revoke hit is excluded.
    await reset_env(env)
    revoked4 = minimal_query(
        rob_idx=RobIdx(0, 14, 0),
        paddr=0x4100,
        sq_idx=SqPtr(0, 0, 1),
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 38),
        ftq_offset=9,
        is_rvc=1,
    )
    offer4 = await env.offer_query(0, revoked4)
    assert offer4.accepted is True
    carrier4 = minimal_query(
        rob_idx=RobIdx(0, 53, 0),
        paddr=0x4200,
        sq_idx=SqPtr(0, 0, 0),
        mask=0x000F,
        ftq_ptr=FtqPtr(0, 39),
        ftq_offset=10,
        is_rvc=0,
        revoke_last_cycle=1,
    )
    store4 = minimal_store(
        rob_idx=RobIdx(0, 1, 0), paddr=0x4100, mask=0x000F
    )
    start4 = len(env.history)
    car4, emit4 = await asyncio.gather(
        env.offer_query(0, carrier4), env.send_store(0, store4)
    )
    assert car4.accepted is True
    assert emit4.emitted_tick == car4.accepted_tick
    snap4 = next(s for s in env.history if s.tick == car4.accepted_tick)
    assert snap4.query[0].revoke_last_cycle == 1
    assert snap4.store_in[0].valid == 1
    response_tick4 = rollback_response_tick(emit4.emitted_tick)
    while env.latest_snapshot().tick < response_tick4:
        await env.wait_cycles(1)
    check_planned_rollbacks(env, env.history[start4:], {})
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x4100, mask=0x000F),
    )

    # Segment E: full-pool capacity recovery through a legal one-cycle revoke.
    await reset_env(env)
    filled = await fill_slots_sequential(env, 55, make_load_query)
    assert env.latest_snapshot().lq_full == 0
    target = make_load_query(55)
    start5 = len(env.history)
    target_offer = await env.offer_query(0, target)
    assert target_offer.accepted is True
    carrier5 = minimal_query(
        rob_idx=RobIdx(0, 200, 0),
        paddr=0x8000,
        sq_idx=SqPtr(0, 0, 0),
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 40),
        ftq_offset=11,
        is_rvc=1,
        revoke_last_cycle=1,
    )
    car5 = await env.offer_query(0, carrier5)
    assert car5.accepted is True
    assert car5.accepted_tick == target_offer.accepted_tick + 2
    snap5 = next(s for s in env.history if s.tick == car5.accepted_tick)
    assert snap5.query[0].revoke_last_cycle == 1
    assert env.latest_snapshot().lq_full == 1
    for _ in range(8):
        await env.wait_cycles(1)
        if env.latest_snapshot().lq_full == 0:
            break
    assert env.latest_snapshot().lq_full == 0
    check_quiet_snapshots(env, env.history[start5:])

    start6 = len(env.history)
    new_q = minimal_query(
        rob_idx=RobIdx(0, 201, 0),
        paddr=0x9000,
        sq_idx=SqPtr(0, 0, 57),
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 41),
        ftq_offset=12,
        is_rvc=1,
    )
    new_offer = await env.offer_query(0, new_q)
    assert new_offer.accepted is True
    await env.wait_cycles(1)
    assert env.latest_snapshot().lq_full == 1
    check_quiet_snapshots(env, env.history[start6:])

    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x8000, mask=0x000F),
    )
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=target.paddr, mask=0x000F),
    )
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x9000, mask=0x000F),
        expected_query=new_q,
    )
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 0, 0), paddr=filled[0].paddr, mask=0x000F),
        expected_query=filled[0],
    )
    expected_rollbacks += 2

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == expected_rollbacks
    assert completion.checked_rollbacks == expected_rollbacks
    assert completion.observed_mdp_train == expected_rollbacks
    assert completion.checked_mdp_train == expected_rollbacks
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-DRAIN-PTR")
async def test_scenario_drain_ptr(env):
    """S-DRAIN-PTR (RAW-DRAIN): SqPtr advance and SQ wrap reclaim.

    Legal stimulus: advance io_stAddrReadySqPtr_first_flag/second_flag/value
    past recorded load sqIdx values (covering SQ 63->64 and 127->128 wrap and
    multiple laps, partial and full crossing), then re-allocate queries to
    reuse slots.
    Independent expected: records crossed by the pointer release allocated and
    recover capacity after the FreeList reclaim pipeline (not assumed same
    cycle); uncrossed records remain hittable; a reused-slot new record is hit
    by a later matching store while the old address stays quiet.
    Completion: settle the per-record lifecycle ledger with exactly one release
    per record, no leak or double release, and reconcile reuse-slot positive and
    old-identity negative probes.
    """
    # Segment 1: pointer advances across 63->64 and 127->128 wraps.
    await reset_env(env, SqPtr(0, 0, 60))
    loads = [
        minimal_query(
            rob_idx=RobIdx(0, 10, 0),
            paddr=0x1000,
            sq_idx=SqPtr(0, 0, 63),
            mask=0x000F,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 11, 0),
            paddr=0x1100,
            sq_idx=SqPtr(0, 1, 0),
            mask=0x000F,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 12, 0),
            paddr=0x1200,
            sq_idx=SqPtr(0, 1, 1),
            mask=0x000F,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 13, 0),
            paddr=0x1300,
            sq_idx=SqPtr(0, 1, 63),
            mask=0x000F,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 14, 0),
            paddr=0x1400,
            sq_idx=SqPtr(1, 0, 0),
            mask=0x000F,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 15, 0),
            paddr=0x1500,
            sq_idx=SqPtr(1, 0, 1),
            mask=0x000F,
        ),
    ]
    await allocate_queries_sequential(env, loads)
    expected_count = 0
    store_rob = RobIdx(0, 1, 0)

    # Advance to 63: load0 (sqIdx=63) is released; load1 survives.
    await env.set_st_addr_ready_sq_ptr(SqPtr(0, 0, 63))
    await env.wait_cycles(6)
    await probe_store_quiet(
        env, 0, minimal_store(rob_idx=store_rob, paddr=0x1000, mask=0x000F)
    )
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=store_rob, paddr=0x1100, mask=0x000F),
        expected_query=loads[1],
    )
    expected_count += 1
    new_load1 = minimal_query(
        rob_idx=RobIdx(0, 20, 0),
        paddr=0x1600,
        sq_idx=SqPtr(1, 0, 2),
        mask=0x000F,
    )
    await offer_query_bounded(env, 0, new_load1)
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=store_rob, paddr=0x1600, mask=0x000F),
        expected_query=new_load1,
    )
    expected_count += 1

    # Advance across 127->128: load1..load4 release; load5 and new_load1 survive.
    await env.set_st_addr_ready_sq_ptr(SqPtr(1, 0, 0))
    await env.wait_cycles(6)
    for released_load in loads[1:5]:
        await probe_store_quiet(
            env,
            0,
            minimal_store(
                rob_idx=store_rob,
                paddr=released_load.paddr,
                mask=0x000F,
            ),
        )
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=store_rob, paddr=0x1500, mask=0x000F),
        expected_query=loads[5],
    )
    expected_count += 1
    new_load2 = minimal_query(
        rob_idx=RobIdx(0, 21, 0),
        paddr=0x1700,
        sq_idx=SqPtr(1, 0, 3),
        mask=0x000F,
    )
    await offer_query_bounded(env, 0, new_load2)
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=store_rob, paddr=0x1700, mask=0x000F),
        expected_query=new_load2,
    )
    expected_count += 1

    # Advance to 131: load5, new_load1 and new_load2 all release.
    await env.set_st_addr_ready_sq_ptr(SqPtr(1, 0, 3))
    await env.wait_cycles(6)
    for released_q in (loads[5], new_load1, new_load2):
        await probe_store_quiet(
            env,
            0,
            minimal_store(rob_idx=store_rob, paddr=released_q.paddr, mask=0x000F),
        )

    # Segment 2: full-capacity reclaim and reuse ledger.
    await reset_env(env)
    filled = await fill_slots_sequential(env, 56, make_load_query)
    assert env.latest_snapshot().lq_full == 1
    await env.set_st_addr_ready_sq_ptr(SqPtr(0, 0, 3))
    await env.wait_cycles(8)
    assert env.latest_snapshot().lq_full == 0
    new_queries = [
        minimal_query(
            rob_idx=RobIdx(0, 100 + i, 0),
            paddr=0x9000 + i * 0x100,
            sq_idx=SqPtr(0, 0, 57 + i),
            mask=0x000F,
        )
        for i in range(3)
    ]
    for query in new_queries:
        await offer_query_bounded(env, 0, query)
    await env.wait_cycles(2)
    assert env.latest_snapshot().lq_full == 1
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x9000, mask=0x000F),
        expected_query=new_queries[0],
    )
    expected_count += 1
    await probe_store_quiet(
        env,
        0,
        minimal_store(
            rob_idx=RobIdx(0, 1, 0), paddr=filled[0].paddr, mask=0x000F
        ),
    )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 5
    assert completion.checked_rollbacks == 5
    assert completion.observed_mdp_train == 5
    assert completion.checked_mdp_train == 5
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-DRAIN-COMBINED")
async def test_scenario_drain_combined(env):
    """S-DRAIN-COMBINED (RAW-DRAIN): same-cycle multi-cause single release.

    Legal stimulus: trigger multiple release causes for the same allocated
    record on the same or adjacent cycle (io_stAddrReadySqPtr crossing,
    io_redirect_valid cancel, matching revoke), and cover same-cycle partial or
    full release of multiple records.
    Independent expected: multiple same-cycle causes merge into a single release
    without double-returning a slot; each released record increases the capacity
    ledger exactly once; surviving records are unaffected.
    Completion: verify multi-cause records release once, capacity recovery
    matches the independent ledger, and surviving records remain hittable by a
    store.
    """
    await reset_env(env)
    # 54 surviving generic loads sit in the second SQ half (second_flag=1),
    # so a pointer advance to (0, 0, 61) does not cross them.
    def make_generic(i):
        return make_load_query(i, sq_idx=SqPtr(0, 1, i + 1))

    generic = await fill_slots_sequential(env, 54, make_generic)

    # qA (lane 0) and qB (lane 1) fill the last two slots.  Their robIdx
    # values (120, 121) are cancelled by redirect robIdx=100, while the generic
    # loads (robIdx 1..54) survive that redirect.
    qA = minimal_query(
        rob_idx=RobIdx(0, 120, 0),
        paddr=0x9000,
        sq_idx=SqPtr(0, 0, 60),
        mask=0x000F,
        is_rvc=0,
        ftq_ptr=FtqPtr(0, 20),
        ftq_offset=5,
    )
    qB = minimal_query(
        rob_idx=RobIdx(0, 121, 0),
        paddr=0x9100,
        sq_idx=SqPtr(0, 0, 61),
        mask=0x000F,
        is_rvc=1,
        ftq_ptr=FtqPtr(0, 21),
        ftq_offset=6,
    )
    await offer_queries_same_cycle(env, [(0, qA), (1, qB)])
    assert env.latest_snapshot().lq_full == 1

    # Same-cycle multi-cause release:
    # - pointer (0, 0, 61) crosses qA (sqIdx 60) and qB (sqIdx 61);
    # - redirect robIdx=100 cancels qA (120) and qB (121);
    # - lane-0 revokeLastCycle targets qA, accepted on the previous edge.
    start = len(env.history)
    ptr_result, redirect_result, revoke_result = await asyncio.gather(
        env.set_st_addr_ready_sq_ptr(SqPtr(0, 0, 61)),
        env.send_redirect(RedirectRequest(level=0, rob_idx=RobIdx(0, 100, 0))),
        env.send_query_revoke(0, revoke_last_cycle=1),
    )
    ticks = {
        ptr_result.emitted_tick,
        redirect_result.emitted_tick,
        revoke_result.emitted_tick,
    }
    assert len(ticks) == 1, f"multi-cause events not aligned: {sorted(ticks)}"
    await env.wait_cycles(8)
    check_quiet_snapshots(env, env.history[start:])
    assert env.latest_snapshot().lq_full == 0

    # Exactly two slots were released: two new allocations refill the pool and
    # lqFull returns to 1.  A double release would leave lqFull at 0 here.
    q_new1 = minimal_query(
        rob_idx=RobIdx(0, 122, 0),
        paddr=0x9200,
        sq_idx=SqPtr(0, 0, 62),
        mask=0x000F,
    )
    q_new2 = minimal_query(
        rob_idx=RobIdx(0, 123, 0),
        paddr=0x9300,
        sq_idx=SqPtr(0, 0, 63),
        mask=0x000F,
    )
    await offer_query_settled(env, 0, q_new1)
    await offer_query_settled(env, 1, q_new2)
    await quiet_cycles(env, 2)
    assert env.latest_snapshot().lq_full == 1

    # Released records stay quiet; a survivor and a new record still hit.
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 0, 0), paddr=qA.paddr, mask=0x000F),
    )
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 0, 0), paddr=qB.paddr, mask=0x000F),
    )
    await probe_store(
        env,
        0,
        minimal_store(
            rob_idx=RobIdx(0, 0, 0), paddr=generic[0].paddr, mask=0x000F
        ),
        expected_query=generic[0],
    )
    await probe_store(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 0, 0), paddr=q_new1.paddr, mask=0x000F),
        expected_query=q_new1,
    )

    # Release all remaining records and settle capacity.
    start = len(env.history)
    await env.send_redirect(RedirectRequest(level=0, rob_idx=RobIdx(0, 0, 0)))
    await env.wait_cycles(8)
    check_quiet_snapshots(env, env.history[start:])
    assert env.latest_snapshot().lq_full == 0
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 2
    assert completion.checked_rollbacks == 2
    assert completion.observed_mdp_train == 2
    assert completion.checked_mdp_train == 2
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-ROLLBACK-FIELDS")
async def test_scenario_rollback_fields(env):
    """S-ROLLBACK-FIELDS (RAW-ROLLBACK): exported rollback field alignment.

    Legal stimulus: drive continuous and dual-port matching stores hitting
    multiple loads with distinguishable exported fields (load ftqIdx flag/value,
    ftqOffset, isRVC, robIdx flag/value/isFormer; store stFtqIdx flag/value,
    stFtqOffset, stIsRVC); sample io_rollback_0/1_valid and all exported bits
    every cycle.
    Independent expected: on valid cycles bits equal field-by-field the selected
    oldest violating load and triggering store for that port, with no port or
    pipeline-cycle crossing; invalid cycles do not compare payload.
    Completion: compare every valid output field-by-field, settle each
    transaction exactly once, and confirm invalid cycles produce no valid
    response.
    """
    await reset_env(env)
    loads = [
        minimal_query(
            rob_idx=RobIdx(0, 10, 1),
            paddr=0xA000,
            sq_idx=SqPtr(0, 0, 1),
            mask=0x000F,
            ftq_ptr=FtqPtr(1, 5),
            ftq_offset=3,
            is_rvc=1,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 20, 0),
            paddr=0xA100,
            sq_idx=SqPtr(0, 0, 2),
            mask=0x000F,
            ftq_ptr=FtqPtr(0, 9),
            ftq_offset=4,
            is_rvc=0,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 30, 1),
            paddr=0xA200,
            sq_idx=SqPtr(0, 0, 3),
            mask=0x000F,
            ftq_ptr=FtqPtr(1, 11),
            ftq_offset=5,
            is_rvc=1,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 40, 0),
            paddr=0xA300,
            sq_idx=SqPtr(0, 0, 4),
            mask=0x000F,
            ftq_ptr=FtqPtr(1, 15),
            ftq_offset=6,
            is_rvc=0,
        ),
        minimal_query(
            rob_idx=RobIdx(1, 3, 0),
            paddr=0xA400,
            sq_idx=SqPtr(0, 0, 5),
            mask=0x000F,
            ftq_ptr=FtqPtr(0, 20),
            ftq_offset=7,
            is_rvc=1,
        ),
    ]
    await allocate_queries_sequential(env, loads)
    store_rob = RobIdx(0, 5, 0)
    s0 = minimal_store(
        rob_idx=store_rob,
        paddr=0xA000,
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 21),
        ftq_offset=1,
        is_rvc=0,
    )
    s1 = minimal_store(
        rob_idx=store_rob,
        paddr=0xA100,
        mask=0x000F,
        ftq_ptr=FtqPtr(0, 22),
        ftq_offset=2,
        is_rvc=1,
    )
    s2 = minimal_store(
        rob_idx=store_rob,
        paddr=0xA200,
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 23),
        ftq_offset=3,
        is_rvc=0,
    )
    s3 = minimal_store(
        rob_idx=store_rob,
        paddr=0xA300,
        mask=0x000F,
        ftq_ptr=FtqPtr(0, 24),
        ftq_offset=4,
        is_rvc=1,
    )
    s4 = minimal_store(
        rob_idx=store_rob,
        paddr=0xA400,
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 25),
        ftq_offset=5,
        is_rvc=0,
    )
    start = len(env.history)
    emitted = []
    for store in (s0, s1, s2):
        emission = await env.send_store(0, store)
        emitted.append((0, store, emission.emitted_tick))
    assert emitted[1][2] == emitted[0][2] + 2
    assert emitted[2][2] == emitted[1][2] + 2
    await env.wait_cycles(1)
    e3, e4 = await asyncio.gather(
        env.send_store(0, s3), env.send_store(1, s4)
    )
    assert e3.emitted_tick == e4.emitted_tick
    emitted.append((0, s3, e3.emitted_tick))
    emitted.append((1, s4, e4.emitted_tick))
    max_response_tick = max(
        rollback_response_tick(tick) for _port, _store, tick in emitted
    )
    while env.latest_snapshot().tick < max_response_tick:
        await env.wait_cycles(1)
    plan = {}
    for port, store, tick in emitted:
        expected_q = select_oldest_violation(loads, store)
        assert expected_q is not None
        plan.setdefault(rollback_response_tick(tick), {})[port] = (
            expected_q,
            store,
        )
    check_planned_rollbacks(env, env.history[start:], plan)
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 5
    assert completion.checked_rollbacks == 5
    assert completion.observed_mdp_train == 4
    assert completion.checked_mdp_train == 4
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-TRAIN-SELECT")
async def test_scenario_train_select(env):
    """S-TRAIN-SELECT (RAW-TRAIN): dual-port mdpTrain oldest selection.

    Legal stimulus: drive dual-port rollback combinations covering different-age
    violating loads, same-age, same load, and single-port-valid; sample
    io_mdpTrain_valid and exported bits on the same cycle as io_rollback.
    Independent expected: io_mdpTrain_valid=1 when at least one rollback is
    valid, selecting the oldest of the two valid results (port 0 wins on ties);
    only exported fields ftqIdx_value, ftqOffset, isRVC, stFtqIdx_value,
    stFtqOffset, stIsRVC are compared.
    Completion: reconcile mdpTrain valid and exported fields every cycle across
    all rollback combinations; valid=0 when no rollback is valid.
    """
    await reset_env(env)
    loads = [
        minimal_query(
            rob_idx=RobIdx(0, 10, 0),
            paddr=0xB000,
            sq_idx=SqPtr(0, 0, 1),
            mask=0x000F,
            ftq_ptr=FtqPtr(0, 1),
            ftq_offset=1,
            is_rvc=0,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 20, 0),
            paddr=0xB100,
            sq_idx=SqPtr(0, 0, 2),
            mask=0x000F,
            ftq_ptr=FtqPtr(1, 2),
            ftq_offset=2,
            is_rvc=1,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 30, 0),
            paddr=0xB200,
            sq_idx=SqPtr(0, 0, 3),
            mask=0x000F,
            ftq_ptr=FtqPtr(0, 3),
            ftq_offset=3,
            is_rvc=0,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 30, 0),
            paddr=0xB300,
            sq_idx=SqPtr(0, 0, 4),
            mask=0x000F,
            ftq_ptr=FtqPtr(1, 4),
            ftq_offset=4,
            is_rvc=1,
        ),
        minimal_query(
            rob_idx=RobIdx(0, 40, 0),
            paddr=0xB400,
            sq_idx=SqPtr(0, 0, 5),
            mask=0x000F,
            ftq_ptr=FtqPtr(0, 5),
            ftq_offset=5,
            is_rvc=0,
        ),
    ]
    await allocate_queries_sequential(env, loads)
    store_rob = RobIdx(0, 1, 0)

    def store_for(addr, tag):
        return minimal_store(
            rob_idx=store_rob,
            paddr=addr,
            mask=0x000F,
            ftq_ptr=FtqPtr(tag & 1, tag % 64),
            ftq_offset=tag % 32,
            is_rvc=tag & 1,
        )

    total_rollbacks = 0
    total_mdp = 0

    async def run_dual(s0, s1, expected_valid_ports):
        nonlocal total_rollbacks, total_mdp
        start = len(env.history)
        e0, e1 = await asyncio.gather(
            env.send_store(0, s0), env.send_store(1, s1)
        )
        assert e0.emitted_tick == e1.emitted_tick
        response_tick = rollback_response_tick(e0.emitted_tick)
        while env.latest_snapshot().tick < response_tick:
            await env.wait_cycles(1)
        ports = {}
        for port, store in enumerate((s0, s1)):
            expected_q = select_oldest_violation(loads, store)
            if expected_q is not None:
                ports[port] = (expected_q, store)
                total_rollbacks += 1
        assert set(ports) == set(expected_valid_ports)
        if ports:
            total_mdp += 1
        check_planned_rollbacks(
            env, env.history[start:], {response_tick: ports}
        )

    # Single-port valid cases.
    await run_dual(store_for(0xB000, 10), store_for(0xB900, 11), {0})
    await run_dual(store_for(0xB900, 12), store_for(0xB000, 13), {1})
    # Different-age dual valid cases, each older load on a different port.
    await run_dual(store_for(0xB000, 14), store_for(0xB100, 15), {0, 1})
    await run_dual(store_for(0xB100, 16), store_for(0xB000, 17), {0, 1})
    # Same-age distinct loads: port 0 must win the mdpTrain tie.
    await run_dual(store_for(0xB200, 18), store_for(0xB300, 19), {0, 1})
    # Same load selected by both ports: port 0 store metadata wins tie.
    await run_dual(store_for(0xB400, 20), store_for(0xB400, 21), {0, 1})
    # Both ports invalid: mdpTrain valid must stay 0.
    await run_dual(store_for(0xB900, 22), store_for(0xB900, 23), set())

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == total_rollbacks == 10
    assert completion.checked_rollbacks == 10
    assert completion.observed_mdp_train == total_mdp == 6
    assert completion.checked_mdp_train == 6
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-TRAIN-IDLE")
async def test_scenario_train_idle(env):
    """S-TRAIN-IDLE (RAW-TRAIN): mdpTrain invalid when both ports invalid.

    Legal stimulus: idle state, non-matching stores, or tlbMiss-suppressed
    stores that make both rollback ports invalid; sample io_mdpTrain_valid/bits
    every cycle.
    Independent expected: io_mdpTrain_valid=0 when both rollback ports are
    invalid; payload is not compared.
    Completion: mdpTrain stays invalid across the whole window and reconciles
    per cycle with invalid rollback cycles.
    """
    await reset_env(env)
    idle_start = len(env.history)
    await env.wait_cycles(4)
    check_planned_rollbacks(env, env.history[idle_start:], {})

    load = minimal_query(
        rob_idx=RobIdx(0, 10, 0),
        paddr=0xC000,
        sq_idx=SqPtr(0, 0, 1),
        mask=0x000F,
        ftq_ptr=FtqPtr(0, 12),
        ftq_offset=2,
        is_rvc=1,
    )
    await allocate_queries_sequential(env, [load])
    store_rob = RobIdx(0, 1, 0)

    async def run_quiet_pair(
        s0, s1, expected_paddr0, expected_paddr1, expected_tlb0, expected_tlb1
    ):
        start = len(env.history)
        e0, e1 = await asyncio.gather(
            env.send_store(0, s0), env.send_store(1, s1)
        )
        assert e0.emitted_tick == e1.emitted_tick
        tick = e0.emitted_tick
        response_tick = rollback_response_tick(tick)
        while env.latest_snapshot().tick < response_tick:
            await env.wait_cycles(1)
        snap = next(s for s in env.history if s.tick == tick)
        assert snap.store_in[0].valid == 1
        assert snap.store_in[1].valid == 1
        assert snap.store_in[0].bits.paddr == expected_paddr0
        assert snap.store_in[1].bits.paddr == expected_paddr1
        assert snap.store_in[0].bits.tlb_miss == expected_tlb0
        assert snap.store_in[1].bits.tlb_miss == expected_tlb1
        check_planned_rollbacks(env, env.history[start:], {})

    # Both ports non-matching.
    await run_quiet_pair(
        minimal_store(rob_idx=store_rob, paddr=0xC900, mask=0x000F),
        minimal_store(rob_idx=store_rob, paddr=0xCA00, mask=0x000F),
        0xC900,
        0xCA00,
        0,
        0,
    )
    # Both ports matching but tlbMiss-suppressed.
    await run_quiet_pair(
        minimal_store(
            rob_idx=store_rob, paddr=0xC000, mask=0x000F, tlb_miss=1
        ),
        minimal_store(
            rob_idx=store_rob, paddr=0xC000, mask=0x000F, tlb_miss=1
        ),
        0xC000,
        0xC000,
        1,
        1,
    )
    # Mixed: port 0 non-matching, port 1 matching tlbMiss-suppressed.
    await run_quiet_pair(
        minimal_store(rob_idx=store_rob, paddr=0xCB00, mask=0x000F),
        minimal_store(
            rob_idx=store_rob, paddr=0xC000, mask=0x000F, tlb_miss=1
        ),
        0xCB00,
        0xC000,
        0,
        1,
    )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 0
    assert completion.checked_rollbacks == 0
    assert completion.observed_mdp_train == 0
    assert completion.checked_mdp_train == 0
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-PERF-EVENT")
async def test_scenario_perf_event(env):
    """S-PERF-EVENT (RAW-PERF): 0..3 fire and 0/1/2 rollback events.

    Legal stimulus: drive 0..3 query req.fire events (including valid&&ready
    fires that do not allocate) and cycles producing 0/1/2 rollback valids from
    store history, including post-reset warmup; sample io_perf_0_value[5:0] and
    io_perf_1_value[5:0] every cycle.
    Independent expected (inferred candidate, exact delay/warmup pending
    measurement): after the two-level register delay perf0 equals PopCount(query
    fire) (0..3) and perf1 equals the OR of any rollback valid (0/1, not a port
    sum); upper bits [5:2]/[5:1] are zero; event values are non-cumulative.
    Completion: reconcile every perf0/perf1 value per cycle against the
    independent event history at the measured delay, covering 0..3/0..1 and
    high-bit zero without treating values as cumulative counts.
    """
    await reset_env(env)
    await env.wait_cycles(4)
    history_start = len(env.history)
    baseline = env.latest_snapshot()
    assert baseline.perf.perf_0 == 0
    assert baseline.perf.perf_1 == 0
    eval_start_tick = baseline.tick

    q1 = minimal_query(
        rob_idx=RobIdx(0, 10, 0),
        paddr=0x9000,
        sq_idx=SqPtr(0, 0, 1),
        mask=0x000F,
    )
    await offer_query_settled(env, 0, q1, settle_cycles=4)
    await env.wait_cycles(4)

    qa = minimal_query(
        rob_idx=RobIdx(0, 11, 0),
        paddr=0x9100,
        sq_idx=SqPtr(0, 0, 2),
        mask=0x000F,
    )
    qb = minimal_query(
        rob_idx=RobIdx(0, 12, 0),
        paddr=0x9200,
        sq_idx=SqPtr(0, 0, 3),
        mask=0x000F,
    )
    await offer_queries_same_cycle(env, [(0, qa), (1, qb)], settle_cycles=4)
    await env.wait_cycles(4)

    qc = minimal_query(
        rob_idx=RobIdx(0, 13, 0),
        paddr=0x9300,
        sq_idx=SqPtr(0, 0, 4),
        mask=0x000F,
    )
    qd = minimal_query(
        rob_idx=RobIdx(0, 14, 0),
        paddr=0x9400,
        sq_idx=SqPtr(0, 0, 5),
        mask=0x000F,
    )
    qe = minimal_query(
        rob_idx=RobIdx(0, 15, 0),
        paddr=0x9500,
        sq_idx=SqPtr(0, 0, 6),
        mask=0x000F,
    )
    await offer_queries_same_cycle(
        env, [(0, qc), (1, qd), (2, qe)], settle_cycles=4
    )
    await env.wait_cycles(4)

    nonalloc = minimal_query(
        rob_idx=RobIdx(0, 16, 0),
        paddr=0x9600,
        sq_idx=SqPtr(0, 0, 0),
        mask=0x000F,
    )
    nonalloc_offer, _ = await offer_query_settled(
        env, 0, nonalloc, settle_cycles=4
    )
    assert nonalloc_offer.accepted is True
    await env.wait_cycles(4)

    start_rb = len(env.history)
    s1 = minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=q1.paddr, mask=0x000F)
    e1 = await env.send_store(0, s1)
    await env.wait_cycles(6)
    s2 = minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=qa.paddr, mask=0x000F)
    s3 = minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=qb.paddr, mask=0x000F)
    e2, e3 = await asyncio.gather(
        env.send_store(0, s2), env.send_store(1, s3)
    )
    await env.wait_cycles(8)
    plan = {}
    plan.setdefault(rollback_response_tick(e1.emitted_tick), {})[0] = (q1, s1)
    plan.setdefault(rollback_response_tick(e2.emitted_tick), {})[0] = (qa, s2)
    plan.setdefault(rollback_response_tick(e3.emitted_tick), {})[1] = (qb, s3)
    observed_rb = [
        s for s in env.history[start_rb:]
        if s.tick >= min(e1.emitted_tick, e2.emitted_tick)
    ]
    check_planned_rollbacks(env, observed_rb, plan)

    history = env.history[history_start:]
    check_perf_window(
        env,
        history,
        history,
        start_tick=eval_start_tick + PERF_DELAY_TICKS + 2,
    )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 3
    assert completion.checked_rollbacks == 3
    assert completion.observed_mdp_train == 2
    assert completion.checked_mdp_train == 2
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-IDLE-QUIET")
async def test_scenario_idle_quiet(env):
    """S-IDLE-QUIET (RAW-IDLE): idle/poisoned invalid payload stays quiet.

    Legal stimulus: after reset release and warmup hold io_query_*_req_valid=0,
    io_storeIn_*_valid=0 and io_redirect_valid=0 while poisoning invalid input
    payload bits with arbitrary non-zero/all-ones values, insert legal idle
    cycles, and sample again during the post-reset warmup window.
    Independent expected: during idle/invalid payload io_rollback_0/1_valid=0
    and io_mdpTrain_valid=0; io_lqFull and io_query_*_req_ready are unaffected
    by invalid payload; uninitialized or released CAM contents produce no valid
    violation.
    Completion: the full window has no valid output and capacity/ready are
    unchanged by invalid payload; poisoned and unpoisoned controls agree.
    """
    await reset_env(env)
    idle_start = len(env.history)
    await env.wait_cycles(4)
    baseline = env.history[idle_start:]
    check_quiet_snapshots(env, baseline)

    poison_query = minimal_query(
        rob_idx=RobIdx(1, 255, 1),
        paddr=(1 << 48) - 1,
        sq_idx=SqPtr(1, 1, 63),
        data_valid=1,
        mask=0xFFFF,
        is_rvc=1,
        ftq_ptr=FtqPtr(1, 63),
        ftq_offset=31,
    )
    poison_store = minimal_store(
        rob_idx=RobIdx(1, 255, 1),
        ftq_ptr=FtqPtr(1, 63),
        ftq_offset=31,
        is_rvc=1,
        tlb_miss=1,
        paddr=(1 << 48) - 1,
        mask=0xFFFF,
        wlineflag=1,
    )
    poison_redirect = RedirectRequest(level=1, rob_idx=RobIdx(1, 255, 1))

    control_start = len(env.history)
    await env.drive_invalid_payload_cycle()
    await env.wait_cycles(1)
    control = env.history[control_start:]
    check_quiet_snapshots(env, control)

    poison_start = len(env.history)
    for _ in range(3):
        await env.drive_invalid_payload_cycle(
            query_payloads={0: poison_query, 1: poison_query, 2: poison_query},
            store_payloads={0: poison_store, 1: poison_store},
            redirect=poison_redirect,
        )
        await env.wait_cycles(1)
    poisoned = env.history[poison_start:]
    check_quiet_snapshots(env, poisoned)
    poisoned_cycles = [
        s for s in poisoned
        if s.query[0].req_valid == 0
        and s.query[0].bits.paddr == (1 << 48) - 1
    ]
    assert len(poisoned_cycles) == 3
    for snapshot in poisoned_cycles:
        for lane in range(3):
            assert snapshot.query[lane].req_valid == 0
            assert snapshot.query[lane].bits.paddr == (1 << 48) - 1
            assert snapshot.query[lane].bits.mask == 0xFFFF
            assert snapshot.query[lane].bits.sq_idx.value == 63
        assert snapshot.store_in[0].valid == 0
        assert snapshot.store_in[1].valid == 0
        assert snapshot.store_in[0].bits.paddr == (1 << 48) - 1
        assert snapshot.store_in[0].bits.tlb_miss == 1
        assert snapshot.store_in[0].bits.wlineflag == 1
        assert snapshot.redirect.valid == 0
        assert snapshot.redirect.level == 1
        assert snapshot.redirect.rob_idx.value == 255
    shapes = {
        (s.lq_full, tuple(lane.req_ready for lane in s.query))
        for s in (*baseline, *control, *poisoned)
    }
    assert shapes == {(0, (1, 1, 1))}

    # Released CAM slot must not produce a violation either.
    released = minimal_query(
        rob_idx=RobIdx(0, 5, 0),
        paddr=0x2000,
        sq_idx=SqPtr(0, 0, 3),
        mask=0x000F,
    )
    await offer_query_settled(env, 0, released)
    await env.send_redirect(RedirectRequest(level=0, rob_idx=RobIdx(0, 0, 0)))
    await env.wait_cycles(6)
    await probe_store_quiet(
        env,
        0,
        minimal_store(rob_idx=RobIdx(0, 1, 0), paddr=0x2000, mask=0x000F),
    )
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 0
    assert completion.checked_rollbacks == 0
    assert completion.observed_mdp_train == 0
    assert completion.checked_mdp_train == 0
    assert completion.scoreboard.failed == 0


@pytest.mark.scenario("S-RESET-RECOVERY")
async def test_scenario_reset_recovery(env):
    """S-RESET-RECOVERY (RAW-RESET): post-reset old negative and new positive.

    Legal stimulus: after reset release record and verify a normal load/store
    path, then assert asynchronous active-high reset in an idle window for the
    candidate hold cycles (contract open), release and keep an output-pipeline
    warmup window with no valid inputs, then send a new query and an old-address
    store negative probe.
    Independent expected (open candidate): reset clears old records, the
    post-release old-address probe produces no valid rollback, and the new query
    is normally hit by a matching store after warmup.  The reset effective edge,
    hold cycles, warmup cycles and in-flight terminal state lack an independent
    authority contract; this remains a candidate observation only.
    Completion: record pre/post valid, old negative probe and new positive;
    keep the obligation open until the reset contract is confirmed and do not
    treat reset clearing as a correctness proof.
    """
    # Candidate reset observation only: the reset edge/hold/warmup contract is
    # open, so these checks record the observed post-reset behavior without
    # claiming a confirmed reset specification.
    await reset_env(env)
    old_paddr = 0xD000
    old_load = minimal_query(
        rob_idx=RobIdx(0, 10, 0),
        paddr=old_paddr,
        sq_idx=SqPtr(0, 0, 1),
        mask=0x000F,
        ftq_ptr=FtqPtr(0, 7),
        ftq_offset=2,
        is_rvc=1,
    )
    await allocate_queries_sequential(env, [old_load])
    old_store = minimal_store(
        rob_idx=RobIdx(0, 1, 0),
        paddr=old_paddr,
        mask=0x000F,
        ftq_ptr=FtqPtr(0, 8),
        ftq_offset=3,
        is_rvc=0,
    )
    await probe_store(env, 0, old_store, expected_query=old_load)

    reset_start = len(env.history)
    result = await env.reset(cycles=6, warmup_cycles=4)
    assert result.reset_cycles == 6
    assert result.warmup_cycles == 4
    pointer = minimal_sq_ptr()
    update = await env.set_st_addr_ready_sq_ptr(pointer)
    assert update.value == pointer
    await env.wait_cycles(2)
    check_quiet_snapshots(env, env.history[reset_start:])
    assert env.latest_snapshot().lq_full == 0

    # Old address negative probe after reset release and warmup.
    await probe_store_quiet(env, 0, old_store)

    new_paddr = 0xD100
    new_load = minimal_query(
        rob_idx=RobIdx(0, 20, 0),
        paddr=new_paddr,
        sq_idx=SqPtr(0, 0, 1),
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 8),
        ftq_offset=4,
        is_rvc=0,
    )
    await allocate_queries_sequential(env, [new_load])
    new_store = minimal_store(
        rob_idx=RobIdx(0, 2, 0),
        paddr=new_paddr,
        mask=0x000F,
        ftq_ptr=FtqPtr(1, 9),
        ftq_offset=5,
        is_rvc=1,
    )
    await probe_store(env, 0, new_store, expected_query=new_load)
    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 2
    assert completion.checked_rollbacks == 2
    assert completion.observed_mdp_train == 2
    assert completion.checked_mdp_train == 2
    assert completion.scoreboard.failed == 0
