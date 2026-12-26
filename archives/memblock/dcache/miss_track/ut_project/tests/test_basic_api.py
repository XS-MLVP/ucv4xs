"""Basic transaction API functional scenarios against the real MissTrack DUT.

Every test uses the strict transaction API on MissTrackEnv, is marked
`api` and linked to a declared verification scenario.  Cycle-by-cycle
io_spec comparison is performed by the independent reference model in
checker.py; each test additionally asserts the first contract response for
every accepted query and closes all obligations with a bounded finish.
"""

import pytest

from transactions import CycleInput, dcache_idx, source_vline

# 64-byte aligned base inside the 50-bit virtual address space.
BASE = 0x001234540


def addr(i: int) -> int:
    """Return an aligned address whose dcache index is distinct for small i."""
    return BASE + (i << 6)


def same_slot_variant(vaddr: int, pair: int) -> int:
    """Return a different vaddr in the same (idx, way_index) slot.

    Toggling bit 0 of two distinct 2-bit XOR-folded pairs preserves the
    folded index while changing the full src_vline (MT-REQ-001).
    """
    assert 1 <= pair <= 17
    variant = vaddr ^ (1 << 12) ^ (1 << (12 + 2 * pair))
    assert dcache_idx(variant) == dcache_idx(vaddr)
    assert source_vline(variant) != source_vline(vaddr)
    return variant


def spec(lane: int, miss: int) -> tuple[int, int, int]:
    bits = [0, 0, 0]
    bits[lane] = miss
    return tuple(bits)


async def expect_query(env, lane: int, vaddr: int, *, miss: int):
    accepted = await env.query(lane, vaddr)
    assert accepted.accepted == accepted.offered
    assert accepted.accepted_query_lanes == (lane,)
    assert accepted.settled_lanes == ()
    observed = await env.receive(expect_lanes=(lane,))
    assert observed.settled_lanes == (lane,)
    assert observed.response == spec(lane, miss)
    return observed


async def expect_parallel_queries(env, vaddrs, miss_flags):
    valid = tuple(1 if v is not None else 0 for v in vaddrs)
    vaddr_tuple = tuple(0 if v is None else v for v in vaddrs)
    lanes = tuple(i for i, v in enumerate(vaddrs) if v is not None)
    await env.step(CycleInput(s0_valid=valid, s0_vaddr=vaddr_tuple))
    observed = await env.receive(expect_lanes=lanes)
    expected = tuple(1 if flag else 0 for flag in miss_flags)
    assert observed.settled_lanes == lanes
    assert observed.response == expected
    return observed


async def query_response(env, lane: int, vaddr: int):
    accepted = await env.query(lane, vaddr)
    assert accepted.accepted_query_lanes == (lane,)
    observed = await env.receive(expect_lanes=(lane,))
    assert observed.settled_lanes == (lane,)
    return observed.response


async def finish(env, *, min_completed: int = 1):
    summary = await env.finish(timeout_cycles=100, observe_cycles=0)
    assert summary["pending_queries"] == ()
    assert summary["completed_queries"] >= min_completed
    return summary


@pytest.mark.api
@pytest.mark.scenario("MT-SC-001")
async def test_mt_sc_001_address_fields_ways_and_lanes(env):
    await env.reset()
    a = addr(0)
    await env.install(a, 0b0001)
    # Only [5:0] differs: same src_vline, must hit.
    await expect_query(env, 0, a | 0x3F, miss=0)
    # [11:6], [47:12] fold-only and [49:6] changes give a different
    # src_vline -> miss.  Toggling bit0 of two folded pairs preserves idx
    # while changing the full virtual line.
    await expect_query(env, 1, a ^ (1 << 6), miss=1)
    await expect_query(env, 2, a ^ (1 << 12) ^ (1 << 14), miss=1)
    await expect_query(env, 2, a ^ (1 << 49), miss=1)

    # Four one-hot ways each install and hit in their own slot.
    for way_idx in range(4):
        await env.clear()
        await env.idle(1)
        way_addr = addr(4 + way_idx)
        await env.install(way_addr, 1 << way_idx)
        await expect_query(env, way_idx % 3, way_addr, miss=0)

    # Index encoding and invalidate targeting.
    await env.clear()
    await env.idle(1)
    await env.install(a, 0b0001)
    idx_a = dcache_idx(a)
    await env.invalidate(idx_a ^ 0x40, 0b0001)
    await expect_query(env, 0, a, miss=0)
    await env.invalidate(idx_a, 0b0001)
    await expect_query(env, 0, a, miss=1)

    # All three lanes respond to the same query history in one cycle.
    await env.install(a, 0b0001)
    await expect_parallel_queries(env, [a, a, a], [False, False, False])
    await expect_parallel_queries(
        env, [a, addr(9), a], [False, True, False]
    )
    await finish(env)


@pytest.mark.api
@pytest.mark.scenario("MT-SC-002")
async def test_mt_sc_002_mixed_history_against_independent_model(env):
    await env.reset()
    a, b, c = addr(0), addr(1), addr(2)
    await env.install(a, 0b0001)
    await expect_query(env, 0, a, miss=0)
    await env.train(1, b, 0b0010)
    await expect_query(env, 1, b, miss=0)
    await env.invalidate(dcache_idx(a), 0b0001)
    await expect_query(env, 0, a, miss=1)
    await env.clear()
    await env.idle(1)
    await expect_query(env, 2, b, miss=1)
    await env.install(c, 0b0100)
    snapshot = await env.async_reset_pulse()
    assert snapshot.spec == (0, 0, 0)
    await expect_query(env, 1, c, miss=1)
    await expect_query(env, 2, a, miss=1)
    summary = await finish(env)
    assert summary["async_reset_checks"] == 1


@pytest.mark.api
@pytest.mark.scenario("MT-SC-003")
async def test_mt_sc_003_hit_miss_clear_and_lane_isolation(env):
    await env.reset()
    a, miss_addr = addr(0), addr(3)
    await env.install(a, 0b0001)
    for lane in range(3):
        await expect_query(env, lane, a, miss=0)
    for lane in range(3):
        await expect_query(env, lane, miss_addr, miss=1)
    await expect_parallel_queries(
        env, [a, miss_addr, a], [False, True, False]
    )
    # io_clear on the response edge combinationally forces io_spec=0 for
    # both a miss and a hit query response, on all three lanes.
    for lane in range(3):
        await env.query(lane, miss_addr)
        cleared = await env.clear()
        assert cleared.accepted == cleared.offered
        assert cleared.settled_lanes == (lane,)
        assert cleared.response == (0, 0, 0)
        await env.idle(1)
    for lane in range(3):
        await env.install(a, 0b0001)
        await env.query(lane, a)
        cleared_hit = await env.clear()
        assert cleared_hit.accepted == cleared_hit.offered
        assert cleared_hit.settled_lanes == (lane,)
        assert cleared_hit.response == (0, 0, 0)
        await env.idle(1)
    await finish(env)


@pytest.mark.api
@pytest.mark.scenario("MT-SC-004")
async def test_mt_sc_004_multi_match_observation(env):
    """MT-SC-004: two same-src_vline entries installed in different one-hot ways.

    Legal stimulus: after reset, install the same vaddr with two different
    one-hot ways (0b0001 and 0b0010) on separate !io_clear cycles, then issue
    an s0 query for that src_vline on each lane and observe the t+1
    io_spec_0..2 response (posedge single-cycle valid, no handshake).

    Independent expected: OPEN (MT-REQ-004). The RTL candidate reports
    io_spec=1 for match_count>=2 while old MT-FP-005 says valid=0; neither
    side is a confirmed oracle until the design owner decides. This test
    records the actual observation on all three lanes and only checks the
    documented dual-domain relation; the verification matrix keeps MT-SC-004
    as gap until owner confirmation.

    Completion: every lane query is compared at t+1 and settled; invalidating
    one way leaves the surviving single entry hitting (io_spec=0), and
    invalidating the other returns the table to empty-table miss (io_spec=1).
    """
    await env.reset()
    a = addr(0)
    # Two legal one-hot installs with identical vaddr but distinct ways produce
    # two valid entries sharing src_vline in two different slots.
    await env.install(a, 0b0001)
    await env.install(a, 0b0010)
    for lane in range(3):
        accepted = await env.query(lane, a)
        assert accepted.accepted == accepted.offered
        assert accepted.accepted_query_lanes == (lane,)
        observed = await env.receive(expect_lanes=(lane,))
        assert observed.settled_lanes == (lane,)
        assert observed.response in (spec(lane, 0), spec(lane, 1))
        print(
            "MT-SC-004 observation: "
            f"lane={lane} vaddr={a:#x} io_spec_{lane}={observed.response[lane]} "
            "(candidate_rtl=1, old_MT-FP-005=0, open MT-REQ-004)"
        )
    # Confirm the two-entry history: one invalidated way still leaves the
    # other entry as a unique hit; removing both returns to empty-table miss.
    await env.invalidate(dcache_idx(a), 0b0001)
    await expect_query(env, 0, a, miss=0)
    await env.invalidate(dcache_idx(a), 0b0010)
    await expect_query(env, 1, a, miss=1)
    summary = await finish(env)
    assert summary["pending_queries"] == ()


@pytest.mark.api
@pytest.mark.scenario("MT-SC-005")
async def test_mt_sc_005_bubble_then_recovery_query(env):
    await env.reset()
    a, miss_addr = addr(0), addr(1)
    await env.install(a, 0b0001)
    await env.query(0, a)
    bubble = (await env.idle(1))[0]
    assert bubble.settled_lanes == (0,)
    resume = await env.query(0, a)
    assert resume.response == (0, 0, 0)  # bubble edge yields no retained spec
    recovered_hit = await env.receive(expect_lanes=(0,))
    assert recovered_hit.response == (0, 0, 0)
    await env.query(1, miss_addr)
    recovered_miss = await env.receive(expect_lanes=(1,))
    assert recovered_miss.response == (0, 1, 0)
    # Cover the same 1->0->1 s0_valid sequence on lanes 1 and 2.
    for lane, target, miss in ((1, a, 0), (2, miss_addr, 1)):
        await env.query(lane, target)
        await env.idle(1)
        resumed = await env.query(lane, target)
        assert resumed.response == (0, 0, 0)
        recovered = await env.receive(expect_lanes=(lane,))
        assert recovered.response == spec(lane, miss)
    await finish(env)


@pytest.mark.api
@pytest.mark.scenario("MT-SC-006")
async def test_mt_sc_006_install_accept_filter_and_clear(env):
    await env.reset()
    a, b, c, d = addr(0), addr(1), addr(2), addr(3)
    # Legal one-hot install is accepted and visible to the next query.
    await env.install(a, 0b0010)
    await expect_query(env, 0, a, miss=0)
    # Non-one-hot install boundary probes are ignored with no side effects.
    bad_multi, bad_zero = addr(4), addr(5)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=bad_multi,
            install_way=0b0011,
        )
    )
    await expect_query(env, 0, bad_multi, miss=1)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=bad_zero,
            install_way=0b0000,
        )
    )
    await expect_query(env, 1, bad_zero, miss=1)
    await expect_query(env, 2, a, miss=0)
    # Same-cycle overlapping invalidate filters the install.
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=b,
            install_way=0b0100,
            invalidate_valid=1,
            invalidate_idx=dcache_idx(b),
            invalidate_way=0b0100,
        )
    )
    await expect_query(env, 1, b, miss=1)
    # Same-cycle clear blocks insertion and clears the table.
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=c,
            install_way=0b1000,
            clear=1,
        )
    )
    await expect_query(env, 2, c, miss=1)
    await expect_query(env, 0, a, miss=1)
    # Install after clear works from the empty table.
    await env.install(d, 0b0001)
    await expect_query(env, 2, d, miss=0)
    await finish(env)


@pytest.mark.api
@pytest.mark.scenario("MT-SC-007")
async def test_mt_sc_007_s2_training_suppression_and_priority(env):
    await env.reset()
    for lane in range(3):
        a = addr(lane)
        await env.train(lane, a, 1 << lane)
        await expect_query(env, lane, a, miss=0)
    # Previous-cycle clear suppresses next-cycle training.
    await env.clear()
    suppressed = addr(10)
    await env.train(0, suppressed, 0b0001)
    await expect_query(env, 0, suppressed, miss=1)
    # Same-cycle overlapping invalidate suppresses training.
    same_cycle = addr(11)
    await env.step(
        CycleInput(
            s2_valid=(1, 0, 0),
            s2_vaddr=(same_cycle, 0, 0),
            s2_way=(0b0010, 0, 0),
            invalidate_valid=1,
            invalidate_idx=dcache_idx(same_cycle),
            invalidate_way=0b0010,
        )
    )
    await expect_query(env, 0, same_cycle, miss=1)
    # Previous-cycle overlapping invalidate suppresses next-cycle training.
    prev_inv = addr(12)
    await env.invalidate(dcache_idx(prev_inv), 0b0100)
    await env.train(2, prev_inv, 0b0100)
    await expect_query(env, 2, prev_inv, miss=1)
    # Non-overlapping invalidate does not suppress training.
    non_overlap = addr(13)
    await env.invalidate(dcache_idx(non_overlap), 0b0001)
    await env.train(0, non_overlap, 0b0010)
    await expect_query(env, 0, non_overlap, miss=0)
    # s2 and install on the same slot: install wins canonical priority.
    p = addr(14)
    q = same_slot_variant(p, 1)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=p,
            install_way=0b0001,
            s2_valid=(1, 0, 0),
            s2_vaddr=(q, 0, 0),
            s2_way=(0b0001, 0, 0),
        )
    )
    await expect_query(env, 0, p, miss=0)
    await expect_query(env, 1, q, miss=1)
    # Non-one-hot s2 training boundary probes are ignored with no side effect.
    illegal_multi, illegal_zero = addr(15), addr(16)
    await env.step(
        CycleInput(
            s2_valid=(1, 0, 0),
            s2_vaddr=(illegal_multi, 0, 0),
            s2_way=(0b0011, 0, 0),
        )
    )
    await expect_query(env, 0, illegal_multi, miss=1)
    await env.step(
        CycleInput(
            s2_valid=(0, 1, 0),
            s2_vaddr=(0, illegal_zero, 0),
            s2_way=(0, 0b0000, 0),
        )
    )
    await expect_query(env, 1, illegal_zero, miss=1)
    # Same-cycle clear blocks and suppresses an s2 training event.
    clear_s2 = addr(17)
    await env.step(
        CycleInput(
            clear=1,
            s2_valid=(1, 0, 0),
            s2_vaddr=(clear_s2, 0, 0),
            s2_way=(0b0001, 0, 0),
        )
    )
    await expect_query(env, 2, clear_s2, miss=1)
    await finish(env)


@pytest.mark.api
@pytest.mark.scenario("MT-SC-008")
async def test_mt_sc_008_same_slot_priority_and_distinct_slots(env):
    await env.reset()
    p0 = addr(0)
    p1 = same_slot_variant(p0, 1)
    p2 = same_slot_variant(p0, 2)
    p3 = same_slot_variant(p0, 3)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=p0,
            install_way=0b0001,
            s2_valid=(1, 1, 1),
            s2_vaddr=(p1, p2, p3),
            s2_way=(0b0001, 0b0001, 0b0001),
        )
    )
    await expect_query(env, 0, p0, miss=0)
    for i, v in enumerate((p1, p2, p3)):
        await expect_query(env, (i + 1) % 3, v, miss=1)
    # Without install, lane0 beats lane1/lane2 on the same slot.
    await env.clear()
    await env.idle(1)
    q0 = addr(1)
    q1 = same_slot_variant(q0, 1)
    q2 = same_slot_variant(q0, 2)
    await env.step(
        CycleInput(
            s2_valid=(1, 1, 1),
            s2_vaddr=(q0, q1, q2),
            s2_way=(0b0010, 0b0010, 0b0010),
        )
    )
    await expect_query(env, 0, q0, miss=0)
    await expect_query(env, 1, q1, miss=1)
    await expect_query(env, 2, q2, miss=1)
    # Different slots in one cycle: single port, lane0 wins, others dropped.
    await env.clear()
    await env.idle(1)
    await env.install(addr(2), 0b0001)  # single request fixes lastGrant=0
    r0, r1, r2 = addr(3), addr(4), addr(5)
    await env.step(
        CycleInput(
            s2_valid=(1, 1, 1),
            s2_vaddr=(r0, r1, r2),
            s2_way=(0b0010, 0b0100, 0b1000),
        )
    )
    await expect_query(env, 0, r0, miss=0)
    await expect_query(env, 1, r1, miss=1)
    await expect_query(env, 2, r2, miss=1)
    # Losers are dropped, not queued on later cycles.
    await env.idle(2)
    await expect_query(env, 0, r1, miss=1)
    await expect_query(env, 1, r2, miss=1)
    # lane1 beats lane2 on the same slot when no earlier channel competes.
    await env.clear()
    await env.idle(1)
    u0 = addr(6)
    u1 = same_slot_variant(u0, 1)
    await env.step(
        CycleInput(
            s2_valid=(0, 1, 1),
            s2_vaddr=(0, u0, u1),
            s2_way=(0, 0b0010, 0b0010),
        )
    )
    await expect_query(env, 0, u0, miss=0)
    await expect_query(env, 1, u1, miss=1)
    await finish(env)


@pytest.mark.api
@pytest.mark.scenario("MT-SC-009")
async def test_mt_sc_009_refresh_invalidate_priority_and_insert_port(env):
    await env.reset()
    a = addr(0)
    b = same_slot_variant(a, 1)
    await env.install(a, 0b0010)
    await env.install(b, 0b0010)
    await expect_query(env, 0, a, miss=1)
    await expect_query(env, 1, b, miss=0)
    # Same-cycle invalidate wins over refresh.
    c = same_slot_variant(a, 2)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=c,
            install_way=0b0010,
            invalidate_valid=1,
            invalidate_idx=dcache_idx(b),
            invalidate_way=0b0010,
        )
    )
    await expect_query(env, 2, c, miss=1)
    await expect_query(env, 0, b, miss=1)
    # Refresh does not consume the single insert port.
    await env.clear()
    await env.idle(1)
    d = addr(1)
    e = same_slot_variant(d, 1)
    x = addr(2)
    await env.install(d, 0b0001)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=e,
            install_way=0b0001,
            s2_valid=(1, 0, 0),
            s2_vaddr=(x, 0, 0),
            s2_way=(0b0010, 0, 0),
        )
    )
    await expect_query(env, 0, d, miss=1)
    await expect_query(env, 1, e, miss=0)
    await expect_query(env, 2, x, miss=0)
    # Refresh and invalidate in the same cycle on different ways of the same
    # idx: the refresh updates its own slot while invalidate clears the other.
    await env.clear()
    await env.idle(1)
    f = addr(6)
    g = same_slot_variant(f, 1)
    h = same_slot_variant(f, 2)
    await env.install(f, 0b0001)
    await env.install(g, 0b0010)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=h,
            install_way=0b0001,
            invalidate_valid=1,
            invalidate_idx=dcache_idx(f),
            invalidate_way=0b0010,
        )
    )
    await expect_query(env, 0, f, miss=1)
    await expect_query(env, 1, g, miss=1)
    await expect_query(env, 2, h, miss=0)
    # Refresh upper table slots 8..15 while the table is full: a same-slot
    # install/s2 event must update the existing entry src_vline in place
    # without inserting, so the old line misses and the new line hits.
    await env.clear()
    await env.idle(1)
    slots = [addr(i) for i in range(16)]
    for a in slots:
        await env.install(a, 0b0001)
    for slot in range(8, 16):
        old = slots[slot]
        new = same_slot_variant(old, 1)
        assert dcache_idx(new) == dcache_idx(old)
        if slot % 2 == 0:
            await env.install(new, 0b0001)
        else:
            await env.train(slot % 3, new, 0b0001)
        await expect_query(env, slot % 3, old, miss=1)
        await expect_query(env, (slot + 1) % 3, new, miss=0)
    await finish(env)


@pytest.mark.api
@pytest.mark.scenario("MT-SC-010")
async def test_mt_sc_010_single_port_drop_and_clear(env):
    await env.reset()
    a = addr(0)
    await env.install(a, 0b0001)
    await expect_query(env, 0, a, miss=0)
    # Single install fixed lastGrant=0; four new slots race, lane0 wins.
    b, c, d, e = addr(1), addr(2), addr(3), addr(4)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=b,
            install_way=0b0001,
            s2_valid=(1, 1, 1),
            s2_vaddr=(c, d, e),
            s2_way=(0b0010, 0b0100, 0b1000),
        )
    )
    await expect_query(env, 0, c, miss=0)
    await expect_query(env, 1, b, miss=1)
    await expect_query(env, 2, d, miss=1)
    await expect_query(env, 0, e, miss=1)
    await env.idle(2)
    await expect_query(env, 1, b, miss=1)
    await expect_query(env, 2, e, miss=1)
    # Clear blocks same-cycle new-slot insertion.
    await env.clear()
    f = addr(5)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=f,
            install_way=0b0001,
            clear=1,
        )
    )
    await expect_query(env, 0, f, miss=1)
    await finish(env)


@pytest.mark.api
@pytest.mark.scenario("MT-SC-011")
async def test_mt_sc_011_post_reset_multi_candidate_open_set(env):
    await env.reset()
    candidates = [addr(i) for i in range(4)]
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=candidates[0],
            install_way=0b0001,
            s2_valid=(1, 1, 1),
            s2_vaddr=(candidates[1], candidates[2], candidates[3]),
            s2_way=(0b0010, 0b0100, 0b1000),
        )
    )
    hits = []
    for i, v in enumerate(candidates):
        lane = i % 3
        response = await query_response(env, lane, v)
        assert response in (spec(lane, 0), spec(lane, 1))
        if response[lane] == 0:
            hits.append(v)
    assert len(hits) == 1, (
        f"expected exactly one winner among {candidates}, got {hits}"
    )
    await finish(env)


@pytest.mark.api
@pytest.mark.scenario("MT-SC-012")
async def test_mt_sc_012_victim_selection_and_wraparound(env):
    await env.reset()
    addrs = [addr(i) for i in range(16)]
    for a in addrs:
        await env.install(a, 0b0001)
    # Table full, nextVictim=0: first replacement evicts slot0.
    n0 = addr(16)
    await env.install(n0, 0b0001)
    await expect_query(env, 0, addrs[0], miss=1)
    await expect_query(env, 1, addrs[15], miss=0)
    await expect_query(env, 2, n0, miss=0)
    # nextVictim advanced to 1: next replacement evicts slot1.
    n1 = addr(17)
    await env.install(n1, 0b0001)
    await expect_query(env, 0, addrs[1], miss=1)
    await expect_query(env, 1, addrs[2], miss=0)
    await expect_query(env, 2, n1, miss=0)
    # Lowest-index invalid slots are chosen first.
    await env.invalidate(dcache_idx(addrs[5]), 0b0001)
    await env.invalidate(dcache_idx(addrs[3]), 0b0001)
    m = addr(18)
    k = addr(19)
    await env.install(m, 0b0001)
    await env.install(k, 0b0001)
    await expect_query(env, 0, m, miss=0)
    await expect_query(env, 1, k, miss=0)
    # Table full again; nextVictim must be 6 (slot 3 then 5 were filled).
    l = addr(20)
    await env.install(l, 0b0001)
    await expect_query(env, 2, addrs[6], miss=1)
    await expect_query(env, 0, addrs[7], miss=0)
    await expect_query(env, 1, l, miss=0)
    await expect_query(env, 2, addrs[3], miss=1)
    await expect_query(env, 0, addrs[5], miss=1)
    # Clear empties the table; fresh fills and wrap behave from empty.
    await env.clear()
    await env.idle(1)
    for i in range(16):
        await env.install(addr(30 + i), 0b0001)
    n2 = addr(50)
    await env.install(n2, 0b0001)
    await expect_query(env, 0, addr(30), miss=1)
    await expect_query(env, 1, addr(45), miss=0)
    await expect_query(env, 2, n2, miss=0)
    # Advance nextVictim from 1 to 15, then confirm the 15->0 wrap.
    for j in range(14):
        await env.install(addr(60 + j), 0b0001)
    wrap_new = addr(80)
    await env.install(wrap_new, 0b0001)  # victim 15, nextVictim wraps to 0
    await expect_query(env, 0, addr(45), miss=1)
    await expect_query(env, 1, wrap_new, miss=0)
    after_wrap = addr(81)
    await env.install(after_wrap, 0b0001)  # victim 0
    await expect_query(env, 2, n2, miss=1)
    await expect_query(env, 0, after_wrap, miss=0)
    await finish(env)


@pytest.mark.api
@pytest.mark.scenario("MT-SC-013")
async def test_mt_sc_013_invalidate_masks_and_training_suppression(env):
    await env.reset()
    a = addr(0)
    b = same_slot_variant(a, 1)
    c = addr(2)
    await env.install(a, 0b0001)
    await env.install(b, 0b0010)
    await env.install(c, 0b0001)
    # Multi-bit way mask clears both entries at the shared idx.
    await env.invalidate(dcache_idx(a), 0b0011)
    await expect_query(env, 0, a, miss=1)
    await expect_query(env, 1, b, miss=1)
    await expect_query(env, 2, c, miss=0)
    # Wrong idx does not clear the other entry.
    await env.invalidate(dcache_idx(c) ^ 0x40, 0b0001)
    await expect_query(env, 0, c, miss=0)
    # Same idx with a non-matching way mask clears nothing.
    await env.invalidate(dcache_idx(c), 0b1110)
    await expect_query(env, 1, c, miss=0)
    # Single-bit mask clears only the matching way at that idx.
    d = addr(3)
    e = same_slot_variant(d, 1)
    await env.install(d, 0b0100)
    await env.install(e, 0b1000)
    await env.invalidate(dcache_idx(d), 0b0100)
    await expect_query(env, 1, d, miss=1)
    await expect_query(env, 2, e, miss=0)
    await env.invalidate(dcache_idx(e), 0b0011)
    await expect_query(env, 0, e, miss=0)
    # Same-cycle overlapping training is suppressed.
    f = addr(4)
    await env.step(
        CycleInput(
            s2_valid=(1, 0, 0),
            s2_vaddr=(f, 0, 0),
            s2_way=(0b0001, 0, 0),
            invalidate_valid=1,
            invalidate_idx=dcache_idx(f),
            invalidate_way=0b0001,
        )
    )
    await expect_query(env, 0, f, miss=1)
    # Previous-cycle overlapping training is suppressed.
    g = addr(5)
    await env.invalidate(dcache_idx(g), 0b0010)
    await env.train(1, g, 0b0010)
    await expect_query(env, 1, g, miss=1)
    # Previous-cycle non-overlapping invalidate allows training.
    h = addr(6)
    await env.invalidate(dcache_idx(h), 0b0001)
    await env.train(2, h, 0b0100)
    await expect_query(env, 2, h, miss=0)
    await finish(env)


@pytest.mark.api
@pytest.mark.scenario("MT-SC-014")
async def test_mt_sc_014_clear_gating_blocking_and_suppression(env):
    await env.reset()
    a, miss_addr = addr(0), addr(1)
    await env.install(a, 0b0001)
    # Clear on the response edge combinationally forces io_spec=0.
    await env.query(0, miss_addr)
    cleared = await env.clear()
    assert cleared.settled_lanes == (0,)
    assert cleared.response == (0, 0, 0)
    # Clear emptied the table.
    await expect_query(env, 0, a, miss=1)
    # Clear blocks same-cycle insertion.
    c = addr(2)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=c,
            install_way=0b0001,
            clear=1,
        )
    )
    await expect_query(env, 1, c, miss=1)
    # Clear suppresses next-cycle s2 training.
    await env.clear()
    d = addr(3)
    await env.train(0, d, 0b0001)
    await expect_query(env, 2, d, miss=1)
    # Consecutive clear edges still suppress the following training edge.
    await env.clear()
    await env.clear()
    e = addr(4)
    await env.train(1, e, 0b0010)
    await expect_query(env, 0, e, miss=1)
    # Clear with s0_valid=1 captures s1_sampled while forcing s1_resident=0.
    g = addr(5)
    await env.install(g, 0b0001)
    await env.step(
        CycleInput(clear=1, s0_valid=(0, 0, 1), s0_vaddr=(0, 0, g))
    )
    captured = await env.receive(expect_lanes=(2,))
    assert captured.response == (0, 0, 1)
    await finish(env)


@pytest.mark.api
@pytest.mark.scenario("MT-SC-015")
async def test_mt_sc_015_async_reset_clears_table_and_state(env):
    await env.reset()
    a, b, c = addr(0), addr(1), addr(2)
    await env.install(a, 0b0001)
    await expect_query(env, 0, a, miss=0)
    # Asynchronous reset without a clock edge.
    snapshot = await env.async_reset_pulse()
    assert snapshot.spec == (0, 0, 0)
    await expect_query(env, 0, a, miss=1)
    # Install and query work from the empty post-reset table.
    await env.install(b, 0b0010)
    await expect_query(env, 1, b, miss=0)
    # Reset held across clock edges forces io_spec=0 and clears state.
    reset_edges = await env.reset(2)
    assert all(edge.response == (0, 0, 0) for edge in reset_edges)
    await expect_query(env, 2, b, miss=1)
    # Second asynchronous reset in the middle of active state.
    await env.install(c, 0b0100)
    snapshot2 = await env.async_reset_pulse()
    assert snapshot2.spec == (0, 0, 0)
    await expect_query(env, 0, c, miss=1)
    # Fix lastGrant=1 with a single channel-1 request, then async reset and
    # drive a two-channel race to record the lastGrant-retention observation
    # (MT-REQ-011 remains open; this is observation evidence only).
    await env.train(0, addr(20), 0b0010)
    snapshot3 = await env.async_reset_pulse()
    assert snapshot3.spec == (0, 0, 0)
    race_install, race_lane1 = addr(21), addr(22)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=race_install,
            install_way=0b0001,
            s2_valid=(0, 1, 0),
            s2_vaddr=(0, race_lane1, 0),
            s2_way=(0, 0b0010, 0),
        )
    )
    # With retained lastGrant=1 the rotation selects channel 2 (lane1).
    await expect_query(env, 0, race_lane1, miss=0)
    await expect_query(env, 1, race_install, miss=1)
    summary = await finish(env)
    assert summary["async_reset_checks"] == 3


@pytest.mark.api
@pytest.mark.scenario("MT-SC-016")
async def test_mt_sc_016_round_robin_known_last_grant(env):
    await env.reset()
    # Single install fixes lastGrant=0; concurrent lanes 0..2 -> lane0 wins.
    await env.install(addr(0), 0b0001)
    s = [addr(1), addr(2), addr(3)]
    await env.step(
        CycleInput(
            s2_valid=(1, 1, 1),
            s2_vaddr=tuple(s),
            s2_way=(0b0010, 0b0100, 0b1000),
        )
    )
    await expect_query(env, 0, s[0], miss=0)
    await expect_query(env, 1, s[1], miss=1)
    await expect_query(env, 2, s[2], miss=1)
    # lastGrant=1: channels 0 (install) and 2 (lane1) -> lane1 wins.
    t_inst, t_lane1 = addr(4), addr(5)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=t_inst,
            install_way=0b0001,
            s2_valid=(0, 1, 0),
            s2_vaddr=(0, t_lane1, 0),
            s2_way=(0, 0b0001, 0),
        )
    )
    await expect_query(env, 0, t_lane1, miss=0)
    await expect_query(env, 1, t_inst, miss=1)
    # lastGrant=2: channels 0 (install) and 1 (lane0) -> install wins.
    u_inst, u_lane0 = addr(6), addr(7)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=u_inst,
            install_way=0b0001,
            s2_valid=(1, 0, 0),
            s2_vaddr=(u_lane0, 0, 0),
            s2_way=(0b0001, 0, 0),
        )
    )
    await expect_query(env, 2, u_inst, miss=0)
    await expect_query(env, 0, u_lane0, miss=1)
    # lastGrant=0: channels 3 (lane2) and 0 (install) -> lane2 wins.
    await env.clear()
    await env.idle(1)
    await env.install(addr(8), 0b0001)
    v_inst, v_lane2 = addr(9), addr(10)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=v_inst,
            install_way=0b0001,
            s2_valid=(0, 0, 1),
            s2_vaddr=(0, 0, v_lane2),
            s2_way=(0, 0, 0b0001),
        )
    )
    await expect_query(env, 1, v_lane2, miss=0)
    await expect_query(env, 2, v_inst, miss=1)
    # Idle/no-grant cycles do not update lastGrant (still 3):
    # channels 0 (install) and 1 (lane0) -> wrap to install.
    await env.idle(2)
    w_inst, w_lane0 = addr(11), addr(12)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=w_inst,
            install_way=0b0001,
            s2_valid=(1, 0, 0),
            s2_vaddr=(w_lane0, 0, 0),
            s2_way=(0b0001, 0, 0),
        )
    )
    await expect_query(env, 0, w_inst, miss=0)
    await expect_query(env, 1, w_lane0, miss=1)
    # A refresh does not update lastGrant: fix lastGrant=1, refresh via
    # channel 0 (no insert request), then race channels 0 and 2 -> lane1.
    await env.train(0, addr(15), 0b0010)
    refreshed = same_slot_variant(w_inst, 1)
    await env.install(refreshed, 0b0001)
    x_inst, x_lane1 = addr(13), addr(14)
    await env.step(
        CycleInput(
            install_valid=1,
            install_vaddr=x_inst,
            install_way=0b0001,
            s2_valid=(0, 1, 0),
            s2_vaddr=(0, x_lane1, 0),
            s2_way=(0, 0b0001, 0),
        )
    )
    await expect_query(env, 2, x_lane1, miss=0)
    await expect_query(env, 0, x_inst, miss=1)

    # All-four-channel request sets with known lastGrant 1, 2 and 3.
    for lg, single_lane, single_way, single_addr in (
        (1, 0, 0b0001, addr(20)),
        (2, 1, 0b0010, addr(25)),
        (3, 2, 0b0100, addr(30)),
    ):
        await env.clear()
        await env.idle(1)
        # A single channel (lg+1 mapped to install/lane0/lane1/lane2) fixes
        # lastGrant to that channel: channel 1=lane0, 2=lane1, 3=lane2.
        await env.train(single_lane, single_addr, single_way)
        base = 40 + lg * 5
        c_inst, c_l0, c_l1, c_l2 = addr(base), addr(base + 1), addr(base + 2), addr(base + 3)
        await env.step(
            CycleInput(
                install_valid=1,
                install_vaddr=c_inst,
                install_way=0b0001,
                s2_valid=(1, 1, 1),
                s2_vaddr=(c_l0, c_l1, c_l2),
                s2_way=(0b0010, 0b0100, 0b1000),
            )
        )
        # Rotation starts after lastGrant=lg; winner channel = (lg+1) mod 4.
        expected = {1: c_l1, 2: c_l2, 3: c_inst}[lg]
        # Query every candidate: only the expected channel is visible.
        for idx, cand in enumerate((c_inst, c_l0, c_l1, c_l2)):
            await expect_query(env, idx % 3, cand, miss=0 if cand == expected else 1)
    await finish(env)
