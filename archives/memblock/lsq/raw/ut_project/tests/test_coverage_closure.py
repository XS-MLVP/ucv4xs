"""Coverage-closure directed tests for the real LoadQueueRAW native DUT.

These tests are added for the native line/branch/toggle coverage review in
stage 18.  They only drive legal public transaction API stimulus and compare
every observed valid output with the independent input-history oracle in
`expectations.py`.  Expected values never read DUT internals or outputs.

Coverage targets:
- Per-slot datavalid/uop write branches for every query lane and every one of
  the 56 CAM slots, with complementary payload patterns so per-slot stored
  data bits toggle.
- Selection-tree group branches for all 56 slots with matching loads and
  stores on both rollback ports, under several ROB-age permutations.
- FreeList refill selection of specific slots after simultaneous multi-lane
  revokes, plus per-slot revoke pulses for the slots not yet toggled.
"""

from __future__ import annotations

import asyncio

import pytest

from scenario_helpers import (
    allocate_queries_sequential,
    check_quiet_snapshots,
    fill_slots_sequential,
    make_load_query,
    probe_store,
    probe_store_quiet,
    reset_env,
)
from transactions import (
    FtqPtr,
    RedirectRequest,
    RobIdx,
    SqPtr,
    minimal_query,
    minimal_store,
)


def _lane_pass_query(cfg):
    return minimal_query(
        rob_idx=cfg["rob_idx"],
        paddr=cfg["paddr"],
        sq_idx=cfg["sq_idx"],
        data_valid=cfg["data_valid"],
        mask=cfg["mask"],
        is_rvc=cfg["is_rvc"],
        ftq_ptr=cfg["ftq_ptr"],
        ftq_offset=cfg["ftq_offset"],
    )


# Four full-pool fill passes.  Each pass writes every slot through one lane
# and uses payloads that are complementary across passes, toggling every
# stored field bit and exercising all lane x slot write branches.
LANE_PASSES = [
    {
        "lane": 0,
        "rob_idx": RobIdx(1, 0xFF, 1),
        "paddr": 0x0FFFFFF0,
        "mask": 0xFFFF,
        "data_valid": 1,
        "is_rvc": 1,
        "ftq_ptr": FtqPtr(1, 0x3F),
        "ftq_offset": 31,
        "sq_idx": SqPtr(0, 1, 63),
        "store_rob_idx": RobIdx(1, 0x00, 0),
        "probe_positive": True,
    },
    {
        "lane": 1,
        "rob_idx": RobIdx(0, 0x00, 0),
        "paddr": 0x00000020,
        "mask": 0x0002,
        "data_valid": 0,
        "is_rvc": 0,
        "ftq_ptr": FtqPtr(0, 0x00),
        "ftq_offset": 0,
        "sq_idx": SqPtr(1, 0, 0),
        "store_rob_idx": RobIdx(0, 0x00, 1),
        "probe_positive": False,
    },
    {
        "lane": 2,
        "rob_idx": RobIdx(0, 0xAA, 0),
        "paddr": 0x0AAAAAA0,
        "mask": 0xAAAA,
        "data_valid": 1,
        "is_rvc": 1,
        "ftq_ptr": FtqPtr(1, 0x2A),
        "ftq_offset": 0x15,
        "sq_idx": SqPtr(0, 1, 62),
        "store_rob_idx": RobIdx(0, 0x00, 0),
        "probe_positive": True,
    },
    {
        "lane": 0,
        "rob_idx": RobIdx(1, 0x55, 0),
        "paddr": 0x05555550,
        "mask": 0x5555,
        "data_valid": 0,
        "is_rvc": 0,
        "ftq_ptr": FtqPtr(0, 0x15),
        "ftq_offset": 0x0A,
        "sq_idx": SqPtr(1, 0, 63),
        "store_rob_idx": RobIdx(1, 0x00, 0),
        "probe_positive": False,
    },
]


async def test_closure_lane_slot_write_patterns(env):
    """Fill all 56 slots from each lane with complementary payloads.

    Legal stimulus: after reset with SqPtr=(0,1,0), offer 56 legal queries on
    one lane so every CAM slot is allocated and written through that lane; the
    four passes use complementary all-ones/zero/0xAA/0x55 field patterns and
    different packed sqIdx values.  A matching store is then sent to check the
    independent expected rollback (dataValid=1 passes) or quiet negative result
    (dataValid=0 passes).  In the lane-2 pass an extra query is offered while
    the pool is full and reclaimed through a legal older redirect, covering
    lane-2 ready deassertion and recovery.
    """

    expected_rollbacks = 0
    for cfg in LANE_PASSES:
        await reset_env(env, SqPtr(0, 1, 0))
        query = _lane_pass_query(cfg)
        await fill_slots_sequential(env, 56, lambda _i, q=query: q, lane=cfg["lane"])
        assert env.latest_snapshot().lq_full == 1

        store = minimal_store(
            rob_idx=cfg["store_rob_idx"],
            ftq_ptr=FtqPtr(0, 0x2B),
            ftq_offset=0x16,
            is_rvc=1,
            tlb_miss=0,
            paddr=cfg["paddr"],
            mask=cfg["mask"],
            wlineflag=0,
        )
        if cfg["probe_positive"]:
            await probe_store(env, 0, store, expected_query=query)
            expected_rollbacks += 1
        else:
            await probe_store_quiet(env, 0, store)

        if cfg["lane"] == 2:
            blocked = minimal_query(
                rob_idx=RobIdx(0, 0xAB, 0),
                paddr=0x0BBBBBB0,
                sq_idx=SqPtr(0, 1, 63),
                data_valid=1,
                mask=0x000F,
                is_rvc=1,
                ftq_ptr=FtqPtr(1, 0x2B),
                ftq_offset=0x17,
            )
            start = len(env.history)
            blocked_task = asyncio.create_task(env.offer_query(2, blocked))
            await env.wait_cycles(4)
            waiting = env.history[start:]
            assert any(s.query[2].req_valid == 1 for s in waiting)
            assert any(
                s.query[2].req_valid == 1 and s.query[2].req_ready == 0
                for s in waiting
            )
            for snapshot in waiting:
                assert not (
                    snapshot.query[2].req_valid == 1
                    and snapshot.query[2].req_ready == 1
                ), f"lane-2 accept occurred while full at tick {snapshot.tick}"
            check_quiet_snapshots(env, waiting)

            await env.set_st_addr_ready_sq_ptr(SqPtr(0, 1, 62))
            for _ in range(20):
                if blocked_task.done():
                    break
                await env.wait_cycles(1)
            assert blocked_task.done(), "blocked lane-2 query was not accepted after reclaim"
            offer = await blocked_task
            assert offer.accepted is True
            await env.wait_cycles(4)
            check_quiet_snapshots(env, env.history[start:])

            await probe_store(
                env,
                0,
                minimal_store(
                    rob_idx=RobIdx(0, 0, 0),
                    paddr=blocked.paddr,
                    mask=blocked.mask,
                    wlineflag=0,
                ),
                expected_query=blocked,
            )
            expected_rollbacks += 1

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == expected_rollbacks
    assert completion.checked_rollbacks == expected_rollbacks
    assert completion.observed_mdp_train == expected_rollbacks
    assert completion.checked_mdp_train == expected_rollbacks
    assert completion.scoreboard.failed == 0


def _selection_queries(order):
    queries = []
    for index, rob_value in enumerate(order):
        queries.append(
            minimal_query(
                rob_idx=RobIdx(0, rob_value, 0),
                paddr=0x2000,
                sq_idx=SqPtr(0, 0, 63),
                data_valid=1,
                mask=0x000F,
                is_rvc=index & 1,
                ftq_ptr=FtqPtr(index & 1, index % 64),
                ftq_offset=index % 32,
            )
        )
    return queries


SELECTION_ORDERS = [
    list(range(1, 57)),
    list(range(56, 0, -1)),
    [((index * 23) % 56) + 1 for index in range(56)],
]


@pytest.mark.parametrize("order", SELECTION_ORDERS, ids=["asc", "desc", "interleaved"])
async def test_closure_all_slot_selection_groups(env, order):
    """Exercise all selection-tree slot groups with matching loads.

    Legal stimulus: fill all 56 slots with dataValid=1 loads that share one
    word address/mask and carry distinct ROB ages in the given permutation,
    then send one matching older store on each rollback port.  Independent
    expected: the oldest matching load (minimum ROB value) is output once on
    the store port with the store metadata; the other port stays quiet.
    """

    await reset_env(env, SqPtr(0, 0, 0))
    queries = _selection_queries(order)
    await fill_slots_sequential(env, 56, lambda index, qs=queries: qs[index], lane=0)
    assert env.latest_snapshot().lq_full == 1
    oldest = min(queries, key=lambda q: q.rob_idx.value)

    expected_rollbacks = 0
    for port in (0, 1):
        store = minimal_store(
            rob_idx=RobIdx(0, 0, 0),
            ftq_ptr=FtqPtr(1, 10 + port),
            ftq_offset=20 + port,
            is_rvc=port,
            tlb_miss=0,
            paddr=0x2000,
            mask=0x000F,
            wlineflag=0,
        )
        await probe_store(env, port, store, expected_query=oldest)
        expected_rollbacks += 1

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == expected_rollbacks
    assert completion.checked_rollbacks == expected_rollbacks
    assert completion.observed_mdp_train == expected_rollbacks
    assert completion.checked_mdp_train == expected_rollbacks
    assert completion.scoreboard.failed == 0


def _revoke_carrier(lane, revoke_last_cycle=1, revoke_last_last_cycle=0):
    return minimal_query(
        rob_idx=RobIdx(0, 0xFE, 0),
        paddr=0x8000,
        sq_idx=SqPtr(0, 0, 0),
        mask=0x000F,
        is_rvc=0,
        ftq_ptr=FtqPtr(0, 40 + lane),
        ftq_offset=10 + lane,
        revoke_last_cycle=revoke_last_cycle,
        revoke_last_last_cycle=revoke_last_last_cycle,
    )


async def _revoke_after_alloc(env, lane, allocation_tick):
    carrier = _revoke_carrier(lane)
    offer = await env.offer_query(lane, carrier)
    assert offer.accepted is True
    assert offer.accepted_tick == allocation_tick + 2, (
        f"lane {lane} carrier tick {offer.accepted_tick} is not one edge after "
        f"allocation tick {allocation_tick}"
    )
    snapshot = next(s for s in env.history if s.tick == offer.accepted_tick)
    assert snapshot.query[lane].revoke_last_cycle == 1
    return offer


async def test_closure_refill_and_revoke_sweep(env):
    """Target FreeList refill selection and per-slot revoke pulses.

    Legal stimulus: fill a few low slots, allocate specific slots on one or
    three lanes, then issue legal one-cycle-history revoke carriers on the next
    edge so the freed slots are refilled together.  A second loop fills up to
    each previously unrevoked slot, allocates that slot, and revokes it with a
    legal next-edge carrier.  No store is sent, so every window must stay quiet
    and the obligation ledger must settle with zero rollbacks.
    """

    # Segments A-D: free slots 4; 4+5; 4+5+6; 5+6+7 in one cycle.
    for prefill, lanes in ((4, (0,)), (4, (1, 2)), (4, (0, 1, 2)), (5, (0, 1, 2))):
        await reset_env(env, SqPtr(0, 0, 0))
        await allocate_queries_sequential(
            env, [make_load_query(i) for i in range(prefill)], lane=0
        )
        alloc_queries = [make_load_query(prefill + offset) for offset in range(len(lanes))]
        start = len(env.history)
        alloc_offers = await asyncio.gather(
            *(env.offer_query(lane, q) for lane, q in zip(lanes, alloc_queries))
        )
        alloc_ticks = {offer.accepted_tick for offer in alloc_offers}
        assert len(alloc_ticks) == 1
        alloc_tick = alloc_ticks.pop()
        await asyncio.gather(
            *(_revoke_after_alloc(env, lane, alloc_tick) for lane in lanes)
        )
        await env.wait_cycles(4)
        check_quiet_snapshots(env, env.history[start:])

    # Segment E: full pool, then three-lane allocation and simultaneous revoke.
    await reset_env(env, SqPtr(0, 0, 0))
    await allocate_queries_sequential(
        env, [make_load_query(i) for i in range(53)], lane=0
    )
    start = len(env.history)
    alloc_queries = [make_load_query(53 + lane) for lane in range(3)]
    alloc_offers = await asyncio.gather(
        *(env.offer_query(lane, q) for lane, q in enumerate(alloc_queries))
    )
    alloc_ticks = {offer.accepted_tick for offer in alloc_offers}
    assert len(alloc_ticks) == 1
    alloc_tick = alloc_ticks.pop()
    await asyncio.gather(*(_revoke_after_alloc(env, lane, alloc_tick) for lane in range(3)))
    await env.wait_cycles(4)
    check_quiet_snapshots(env, env.history[start:])

    # Segment F: drive the third-refill write port (tailPtr wrap into
    # allocateWindow_2) with three simultaneous frees while windowCount < 4.
    await reset_env(env, SqPtr(0, 0, 0))
    await allocate_queries_sequential(
        env, [make_load_query(i) for i in range(56)], lane=0
    )
    start = len(env.history)
    for step in range(4):
        await env.send_redirect(RedirectRequest(level=0, rob_idx=RobIdx(0, 55 - step, 0)))
        await env.wait_cycles(3)
    q_refill = make_load_query(56, rob_idx=RobIdx(0, 53, 0))
    offer_refill = await env.offer_query(0, q_refill)
    assert offer_refill.accepted is True
    await env.wait_cycles(1)
    await env.send_redirect(RedirectRequest(level=0, rob_idx=RobIdx(0, 50, 0)))
    await env.wait_cycles(4)
    check_quiet_snapshots(env, env.history[start:])

    # Per-slot revoke sweep for the slots whose willRevoke pulse was not yet
    # toggled by the full-run baseline (derived from the native toggle report).
    missing_revoke_slots = (
        4, 5, 6, 7, 8, 9, 10, 12, 13, 14, 16, 19, 22, 23, 24,
        30, 31, 32, 33, 37, 38, 39, 45, 46, 49, 52, 53,
    )
    for slot in missing_revoke_slots:
        await reset_env(env, SqPtr(0, 0, 0))
        if slot:
            await allocate_queries_sequential(
                env, [make_load_query(i) for i in range(slot)], lane=0
            )
        target = make_load_query(slot)
        quiet_start = len(env.history)
        target_offer = await env.offer_query(0, target)
        assert target_offer.accepted is True
        await _revoke_after_alloc(env, 0, target_offer.accepted_tick)
        await env.wait_cycles(2)
        check_quiet_snapshots(env, env.history[quiet_start:])

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 0
    assert completion.checked_rollbacks == 0
    assert completion.observed_mdp_train == 0
    assert completion.checked_mdp_train == 0
    assert completion.scoreboard.failed == 0



async def test_closure_store_paddr_toggle(env):
    """Toggle the registered store paddr/mask bits on both store ports.

    Legal stimulus: with an empty pool, drive tlbMiss=1 stores (suppressed by
    the RAW-PIPELINE tlbMiss rule) on both ports with all-ones and all-zeros
    address/mask patterns.  The registered store payload bits then toggle both
    ways; every response window must stay quiet.
    """

    await reset_env(env, SqPtr(0, 0, 0))
    start = len(env.history)
    for port in (0, 1):
        for paddr, mask in ((0x0FFFFFFF, 0xFFFF), (0x00000000, 0x0000)):
            store = minimal_store(
                rob_idx=RobIdx(0, 0, 0),
                paddr=paddr,
                mask=mask,
                tlb_miss=1,
            )
            await env.send_store(port, store)
            await env.wait_cycles(8)
    check_quiet_snapshots(env, env.history[start:])

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == 0
    assert completion.checked_rollbacks == 0
    assert completion.observed_mdp_train == 0
    assert completion.checked_mdp_train == 0
    assert completion.scoreboard.failed == 0


async def test_closure_winner_slot_sweep(env):
    """Make each CAM slot the oldest matching candidate in turn.

    Legal stimulus: for every target slot index 0..55, fill slots 0..target
    with dataValid=1 matching loads whose ROB values are a contiguous window
    starting at a target-specific base; the target slot receives the base
    (oldest) ROB value and varied metadata, and all other slots receive larger
    same-flag values.  A matching store with ROB value base-1 is sent on both
    rollback ports.  Independent expected: the target slot's load identity is
    returned once per port with the store metadata.  Sweeping the target over
    all 56 slots toggles every local/global selection winner one-hot bit and
    varies the selected metadata fields.
    """

    expected_rollbacks = 0
    for target_slot in range(56):
        await reset_env(env, SqPtr(0, 0, 0))
        flag = target_slot & 1
        base = 1 + ((target_slot * 29) % (220 - target_slot))
        assert base + target_slot <= 255
        queries = []
        for index in range(target_slot + 1):
            if index == target_slot:
                rob_value = base
                is_former = (target_slot >> 2) & 1
                ftq_value = (target_slot * 11 + (target_slot // 8)) % 64
                ftq_offset = (target_slot * 13) % 32
                is_rvc = (target_slot * 5) & 1
            else:
                rob_value = base + 1 + index
                is_former = (index >> 1) & 1
                ftq_value = (index * 7) % 64
                ftq_offset = index % 32
                is_rvc = index & 1
            queries.append(
                minimal_query(
                    rob_idx=RobIdx(flag, rob_value, is_former),
                    paddr=0x2000,
                    sq_idx=SqPtr(0, 0, 63),
                    data_valid=1,
                    mask=0x000F,
                    is_rvc=is_rvc,
                    ftq_ptr=FtqPtr(flag, ftq_value),
                    ftq_offset=ftq_offset,
                )
            )
        await fill_slots_sequential(
            env, target_slot + 1, lambda index, qs=queries: qs[index], lane=0
        )
        oldest = queries[target_slot]
        for port in (0, 1):
            store = minimal_store(
                rob_idx=RobIdx(flag, base - 1, 0),
                ftq_ptr=FtqPtr(flag, (target_slot + port) % 64),
                ftq_offset=(target_slot + 7 * port) % 32,
                is_rvc=(target_slot + port) & 1,
                tlb_miss=0,
                paddr=0x2000,
                mask=0x000F,
                wlineflag=0,
            )
            await probe_store(env, port, store, expected_query=oldest)
            expected_rollbacks += 1

    completion = await env.finish(timeout_cycles=20, observe_cycles=2)
    assert completion.settled is True
    assert completion.observed_rollbacks == expected_rollbacks
    assert completion.checked_rollbacks == expected_rollbacks
    assert completion.observed_mdp_train == expected_rollbacks
    assert completion.checked_mdp_train == expected_rollbacks
    assert completion.scoreboard.failed == 0
