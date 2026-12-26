"""Scenario tests for MissTrack on the real public-9b0eeb0a5 DUT.

Every expected value comes from ut_project/model.py (independent software model),
and every comparison goes through ut_check with the planned behavior-matrix id.
"""
from __future__ import annotations

import pytest

from suites.memblock.dcache.testbenches.miss_track.model.ucagent import index_of
from suites.memblock.dcache.testbenches.miss_track.transactions.ucagent import CycleRequest, Install, Invalidate, LaneInput, S2Train


def vaddr_for_idx(idx: int, salt: int = 0) -> int:
    """Build a 50-bit vaddr whose index is idx<<6 | low (low=idx&63, hi=idx>>6)."""
    if not 0 <= idx < 256:
        raise ValueError(idx)
    low = idx & 0x3F
    hi = (idx >> 6) & 0x3
    # hi is XOR of 2-bit pairs; use the lowest pair at bits [13:12].
    return (hi << 12) | (low << 6) | (salt & 0x3F)


def same_idx_other_vline(vaddr: int, salt: int = 1) -> int:
    """Return a different vline that has the same 8-bit index as vaddr."""
    # Toggle two 2-bit pairs in vaddr[47:12] so their XOR contribution cancels.
    return vaddr ^ (salt << 12) ^ (salt << 14)


async def install(uca_miss_track_env, va: int, way: int = 0x1) -> None:
    await uca_miss_track_env.install_event(va, way=way, context=f"install {va:#x}/{way:#x}")


async def query(uca_miss_track_env, va: int, lane: int = 0, *, clear: bool = False, context: str = "query"):
    return await uca_miss_track_env.query(va, lane=lane, clear=clear, context=context)


def check_outcome(uca_miss_track_env, ids, outcome):
    if isinstance(ids, str):
        ids = [ids]
    uca_miss_track_env.check(ids, expected=outcome.expected, actual=outcome.actual)


@pytest.mark.asyncio
@pytest.mark.scenario("S-INDEX")
async def test_index(uca_miss_track_env, ut_check):
    # low-only address: vaddr[11:6] != 0, high XOR == 0
    va_low = vaddr_for_idx(0x05)
    await install(uca_miss_track_env, va_low, 0x1)
    hit = await query(uca_miss_track_env, va_low, context="index low hit")
    check_outcome(uca_miss_track_env, "M-INDEX-LOW", hit)
    await uca_miss_track_env.invalidate_event(index_of(va_low), way=0x1, context="index low invalidate")
    miss = await query(uca_miss_track_env, va_low, context="index low cleared")
    check_outcome(uca_miss_track_env, "M-INDEX-LOW", miss)

    # high XOR pair address: hi != 0, low identical to a different index target
    va_xor = (0x1 << 12) | (0x05 << 6)
    await install(uca_miss_track_env, va_xor, 0x2)
    hit = await query(uca_miss_track_env, va_xor, context="index xor hit")
    check_outcome(uca_miss_track_env, "M-INDEX-XOR", hit)
    await uca_miss_track_env.invalidate_event(index_of(va_xor), way=0x2, context="index xor invalidate")
    miss = await query(uca_miss_track_env, va_xor, context="index xor cleared")
    check_outcome(uca_miss_track_env, "M-INDEX-XOR", miss)


@pytest.mark.asyncio
@pytest.mark.scenario("S-RESET")
async def test_reset(uca_miss_track_env, ut_check):
    va = vaddr_for_idx(0x0A)
    await install(uca_miss_track_env, va, 0x1)
    hit = await query(uca_miss_track_env, va, context="pre-reset hit")
    check_outcome(uca_miss_track_env, "M-RESET-SPEC", hit)
    got = await uca_miss_track_env.reset(record_coverage=True)
    miss = await query(uca_miss_track_env, va, context="post-reset query")
    check_outcome(uca_miss_track_env, "M-RESET-SPEC", miss)
    check_outcome(uca_miss_track_env, "M-RESET-TABLE", miss)
    uca_miss_track_env.check("M-RESET-SPEC", expected=(0, 0, 0), actual=got)


@pytest.mark.asyncio
@pytest.mark.scenario("S-LANES")
async def test_lanes(uca_miss_track_env, ut_check):
    va_hit = vaddr_for_idx(0x10)
    await install(uca_miss_track_env, va_hit, 0x1)
    lanes = (
        LaneInput(s0_valid=True, s0_vaddr=va_hit),
        LaneInput(s0_valid=True, s0_vaddr=vaddr_for_idx(0x11)),
        LaneInput(s0_valid=True, s0_vaddr=vaddr_for_idx(0x12)),
    )
    await uca_miss_track_env.cycle(CycleRequest(lanes=lanes), context="lanes s0")
    obs = await uca_miss_track_env.idle(context="lanes observe")
    check_outcome(uca_miss_track_env, "M-LANES-OUT", obs)

    va_shared = vaddr_for_idx(0x13)
    await uca_miss_track_env.train_event(2, va_shared, way=0x4, context="lane2 train shared")
    q = await query(uca_miss_track_env, va_shared, lane=0, context="lane0 query shared entry")
    check_outcome(uca_miss_track_env, "M-LANES-SHARED", q)


@pytest.mark.asyncio
@pytest.mark.scenario("S-INSTALL")
async def test_install(uca_miss_track_env, ut_check):
    for bit in range(4):
        va = vaddr_for_idx(0x20 + bit)
        await install(uca_miss_track_env, va, 1 << bit)
        q = await query(uca_miss_track_env, va, context=f"install single way {bit}")
        check_outcome(uca_miss_track_env, "M-INSTALL-SINGLE", q)

    # Same-cycle S0 must see the old table (install takes effect at this edge).
    va_same = vaddr_for_idx(0x2A)
    await uca_miss_track_env.cycle(
        CycleRequest(
            install=Install(valid=True, vaddr=va_same, way=0x1),
            lanes=(
                LaneInput(s0_valid=True, s0_vaddr=va_same),
                LaneInput(), LaneInput(),
            ),
        ),
        context="install same cycle s0",
    )
    obs = await uca_miss_track_env.idle(context="observe same cycle old table")
    check_outcome(uca_miss_track_env, "M-INSTALL-SINGLE", obs)
    hit = await query(uca_miss_track_env, va_same, context="next cycle sees install")
    check_outcome(uca_miss_track_env, "M-INSTALL-SINGLE", hit)

    for way in (0x0, 0x3, 0xF):
        va = vaddr_for_idx(0x2B) | (way << 16)
        await install(uca_miss_track_env, va, way)
        q = await query(uca_miss_track_env, va, context=f"install ignored way {way:#x}")
        check_outcome(uca_miss_track_env, "M-INSTALL-MULTI", q)


@pytest.mark.asyncio
@pytest.mark.scenario("S-INSTALL-INV")
async def test_install_invalidate(uca_miss_track_env, ut_check):
    va_old = vaddr_for_idx(0x30)
    await install(uca_miss_track_env, va_old, 0x1)
    va_new = vaddr_for_idx(0x31, salt=1)
    # Ensure a same-idx existing entry gets invalidated; install same idx overlaps.
    inv_idx = index_of(va_new)
    # use a second existing entry with same idx/way via alternate vline
    va_existing = va_new
    # Prefer fresh table state: install existing at key (idx, way0).
    await uca_miss_track_env.cycle(CycleRequest(), context="settle")
    # Same idx, overlapping way: install suppressed while existing entry cleared.
    await uca_miss_track_env.cycle(
        CycleRequest(
            install=Install(valid=True, vaddr=va_new, way=0x1),
            invalidate=Invalidate(valid=True, idx=index_of(va_new), way=0x1),
        ),
        context="install+invalidate suppress",
    )
    q_new = await query(uca_miss_track_env, va_new, context="suppressed install query")
    check_outcome(uca_miss_track_env, "M-INSTALL-INV-SUPP", q_new)

    # Same idx, non-overlapping way: install allowed.
    va_allow = vaddr_for_idx(0x32)
    await uca_miss_track_env.cycle(
        CycleRequest(
            install=Install(valid=True, vaddr=va_allow, way=0x2),
            invalidate=Invalidate(valid=True, idx=index_of(va_allow), way=0x1),
        ),
        context="install+invalidate overlap way",
    )
    q_allow = await query(uca_miss_track_env, va_allow, context="allowed install query")
    check_outcome(uca_miss_track_env, "M-INSTALL-INV-OTHER", q_allow)

    # Different idx invalidate does not suppress install.
    va_other = vaddr_for_idx(0x33)
    await uca_miss_track_env.cycle(
        CycleRequest(
            install=Install(valid=True, vaddr=va_other, way=0x1),
            invalidate=Invalidate(valid=True, idx=(index_of(va_other) + 1) & 0xFF, way=0x1),
        ),
        context="install+invalidate different idx",
    )
    q_other = await query(uca_miss_track_env, va_other, context="allowed install different idx")
    check_outcome(uca_miss_track_env, "M-INSTALL-INV-OTHER", q_other)


@pytest.mark.asyncio
@pytest.mark.scenario("S-S2TRAIN")
async def test_s2train(uca_miss_track_env, ut_check):
    for lane in range(3):
        va = vaddr_for_idx(0x38 + lane)
        await uca_miss_track_env.train_event(lane, va, way=1 << lane, context=f"s2 basic lane {lane}")
        q = await query(uca_miss_track_env, va, context=f"s2 basic query lane {lane}")
        check_outcome(uca_miss_track_env, "M-TRAIN-BASIC", q)

    va_multi = vaddr_for_idx(0x3C)
    await uca_miss_track_env.train_event(0, va_multi, way=0x3, context="s2 multi way")
    q = await query(uca_miss_track_env, va_multi, context="s2 multi ignored query")
    check_outcome(uca_miss_track_env, "M-TRAIN-MULTI", q)

    # current-cycle invalidate suppresses training
    va_supp = vaddr_for_idx(0x3D)
    idx = index_of(va_supp)
    await uca_miss_track_env.cycle(
        CycleRequest(
            lanes=(LaneInput(s2_valid=True, s2_vaddr=va_supp, s2_way=0x1), LaneInput(), LaneInput()),
            invalidate=Invalidate(valid=True, idx=idx, way=0x1),
        ),
        context="s2 current invalidate suppress",
    )
    q = await query(uca_miss_track_env, va_supp, context="s2 current inv suppressed query")
    check_outcome(uca_miss_track_env, "M-TRAIN-SUPP", q)

    # previous-cycle invalidate suppresses next-cycle training
    va_prev = vaddr_for_idx(0x3E)
    idx_prev = index_of(va_prev)
    await uca_miss_track_env.invalidate_event(idx_prev, way=0x1, context="s2 prev inv seed")
    await uca_miss_track_env.train_event(0, va_prev, way=0x1, context="s2 prev inv suppressed")
    q = await query(uca_miss_track_env, va_prev, context="s2 prev inv suppressed query")
    check_outcome(uca_miss_track_env, "M-TRAIN-SUPP", q)

    # previous-cycle clear suppresses next-cycle training
    await uca_miss_track_env.clear_event(context="s2 prev clear seed")
    va_clear = vaddr_for_idx(0x3F)
    await uca_miss_track_env.train_event(0, va_clear, way=0x1, context="s2 prev clear suppressed")
    q = await query(uca_miss_track_env, va_clear, context="s2 prev clear suppressed query")
    check_outcome(uca_miss_track_env, "M-TRAIN-SUPP", q)


@pytest.mark.asyncio
@pytest.mark.scenario("S-QUERY-UNIQUE")
async def test_query_unique(uca_miss_track_env, ut_check):
    va = vaddr_for_idx(0x40)
    await install(uca_miss_track_env, va, 0x1)
    hit = await query(uca_miss_track_env, va, context="unique install hit")
    check_outcome(uca_miss_track_env, "M-QUERY-UNIQUE-HIT", hit)

    va2 = vaddr_for_idx(0x41)
    await uca_miss_track_env.train_event(1, va2, way=0x2, context="unique train")
    hit2 = await query(uca_miss_track_env, va2, lane=1, context="unique train hit")
    check_outcome(uca_miss_track_env, "M-QUERY-UNIQUE-HIT", hit2)

    ctrl = await query(uca_miss_track_env, vaddr_for_idx(0x42), context="unique different vline control")
    check_outcome(uca_miss_track_env, "M-QUERY-UNIQUE-CONTROL", ctrl)
    ctrl_clear = await query(uca_miss_track_env, vaddr_for_idx(0x43), clear=True, context="unique clear control")
    check_outcome(uca_miss_track_env, "M-QUERY-UNIQUE-CONTROL", ctrl_clear)


@pytest.mark.asyncio
@pytest.mark.scenario("S-QUERY-MISS")
async def test_query_miss(uca_miss_track_env, ut_check):
    empty = await query(uca_miss_track_env, vaddr_for_idx(0x44), context="miss empty")
    check_outcome(uca_miss_track_env, "M-QUERY-MISS-EMPTY", empty)
    va = vaddr_for_idx(0x45)
    await install(uca_miss_track_env, va, 0x1)
    other = await query(uca_miss_track_env, vaddr_for_idx(0x46), context="miss other line")
    check_outcome(uca_miss_track_env, "M-QUERY-MISS-OTHER", other)
    await uca_miss_track_env.invalidate_event(index_of(va), way=0x1, context="miss old invalidate")
    old = await query(uca_miss_track_env, va, context="miss old cleared")
    check_outcome(uca_miss_track_env, "M-QUERY-MISS-OTHER", old)


@pytest.mark.asyncio
@pytest.mark.scenario("S-QUERY-MULTI")
async def test_query_multi(uca_miss_track_env, ut_check):
    va = vaddr_for_idx(0x48)
    await install(uca_miss_track_env, va, 0x1)
    await install(uca_miss_track_env, va, 0x2)
    multi = await query(uca_miss_track_env, va, context="multi same vline")
    check_outcome(uca_miss_track_env, "M-QUERY-MULTI-SAMEVLINE", multi)
    await uca_miss_track_env.invalidate_event(index_of(va), way=0x1, context="multi remove one")
    single = await query(uca_miss_track_env, va, context="multi removed one")
    check_outcome(uca_miss_track_env, "M-QUERY-MULTI-REMOVE", single)


@pytest.mark.asyncio
@pytest.mark.scenario("S-QUERY-BUBBLE")
async def test_query_bubble(uca_miss_track_env, ut_check):
    va = vaddr_for_idx(0x4C)
    await install(uca_miss_track_env, va, 0x1)
    hit = await query(uca_miss_track_env, va, context="bubble seed hit")
    check_outcome(uca_miss_track_env, "M-QUERY-BUBBLE-RESUME", hit)
    bubble = await uca_miss_track_env.idle(context="bubble idle")
    check_outcome(uca_miss_track_env, "M-QUERY-BUBBLE-IDLE", bubble)
    resume = await query(uca_miss_track_env, va, context="bubble resume")
    check_outcome(uca_miss_track_env, "M-QUERY-BUBBLE-RESUME", resume)


@pytest.mark.asyncio
@pytest.mark.scenario("S-INVALIDATE")
async def test_invalidate(uca_miss_track_env, ut_check):
    va1 = vaddr_for_idx(0x50)
    va2 = vaddr_for_idx(0x51)
    await install(uca_miss_track_env, va1, 0x1)
    await install(uca_miss_track_env, va2, 0x2)
    await uca_miss_track_env.invalidate_event(index_of(va1), way=0x1, context="invalidate hit")
    hit = await query(uca_miss_track_env, va1, context="invalidate cleared query")
    check_outcome(uca_miss_track_env, "M-INVALIDATE-HIT", hit)
    keep = await query(uca_miss_track_env, va2, context="invalidate non-overlap keep")
    check_outcome(uca_miss_track_env, "M-INVALIDATE-MISS", keep)
    await uca_miss_track_env.invalidate_event(index_of(va2), way=0x1, context="invalidate way miss")
    keep2 = await query(uca_miss_track_env, va2, context="invalidate way mismatch keep")
    check_outcome(uca_miss_track_env, "M-INVALIDATE-MISS", keep2)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR")
async def test_clear(uca_miss_track_env, ut_check):
    va = vaddr_for_idx(0x54)
    await install(uca_miss_track_env, va, 0x1)
    # Build a candidate output (unmatched vline), then observe it suppressed by clear.
    suppressed = await uca_miss_track_env.query(vaddr_for_idx(0x55), clear=True, context="clear suppress")
    check_outcome(uca_miss_track_env, "M-CLEAR-SUPPRESS", suppressed)
    empty = await query(uca_miss_track_env, va, context="clear emptied old entry")
    check_outcome(uca_miss_track_env, "M-CLEAR-EMPTY", empty)
    va_new = vaddr_for_idx(0x56)
    await uca_miss_track_env.cycle(
        CycleRequest(
            install=Install(valid=True, vaddr=va_new, way=0x1),
            clear=True,
        ),
        context="clear blocks install",
    )
    noinsert = await query(uca_miss_track_env, va_new, context="clear noinsert query")
    check_outcome(uca_miss_track_env, "M-CLEAR-NOINSERT", noinsert)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CLEAR-SUPP")
async def test_clear_suppression(uca_miss_track_env, ut_check):
    va = vaddr_for_idx(0x58)
    await uca_miss_track_env.clear_event(context="clear supp seed")
    await uca_miss_track_env.train_event(0, va, way=0x1, context="clear supp train")
    supp = await query(uca_miss_track_env, va, context="clear supp query")
    check_outcome(uca_miss_track_env, "M-CLEAR-SUPP-TRAIN", supp)
    va_ctrl = vaddr_for_idx(0x59)
    await uca_miss_track_env.train_event(0, va_ctrl, way=0x1, context="clear control train")
    ctrl = await query(uca_miss_track_env, va_ctrl, context="clear control query")
    check_outcome(uca_miss_track_env, "M-CLEAR-SUPP-CONTROL", ctrl)


@pytest.mark.asyncio
@pytest.mark.scenario("S-EVENT-MERGE")
async def test_event_merge(uca_miss_track_env, ut_check):
    va_a = vaddr_for_idx(0x60)
    va_b = same_idx_other_vline(va_a, salt=1)
    assert index_of(va_a) == index_of(va_b)
    assert va_a != va_b
    # Empty table: install (event0) and lane0 training (event1) same key; install wins.
    await uca_miss_track_env.cycle(
        CycleRequest(
            install=Install(valid=True, vaddr=va_a, way=0x1),
            lanes=(LaneInput(s2_valid=True, s2_vaddr=va_b, s2_way=0x1), LaneInput(), LaneInput()),
        ),
        context="merge same key install+lane0",
    )
    qa = await query(uca_miss_track_env, va_a, context="merge same key install hit")
    qb = await query(uca_miss_track_env, va_b, context="merge same key lane0 dropped")
    check_outcome(uca_miss_track_env, "M-MERGE-SAMEKEY", qa)
    check_outcome(uca_miss_track_env, "M-MERGE-SAMEKEY", qb)

    # Existing entry with same {idx,way_index}: install of other vline updates src_vline.
    await uca_miss_track_env.cycle(
        CycleRequest(install=Install(valid=True, vaddr=va_b, way=0x1)),
        context="merge existing update",
    )
    old = await query(uca_miss_track_env, va_a, context="merge existing old vline gone")
    new = await query(uca_miss_track_env, va_b, context="merge existing new vline hit")
    check_outcome(uca_miss_track_env, "M-MERGE-EXISTING-UPDATE", old)
    check_outcome(uca_miss_track_env, "M-MERGE-EXISTING-UPDATE", new)

    # lane0 wins over lane1 for same key when no install event is present.
    va_c = vaddr_for_idx(0x61)
    va_d = same_idx_other_vline(va_c, salt=1)
    await uca_miss_track_env.cycle(
        CycleRequest(
            lanes=(
                LaneInput(s2_valid=True, s2_vaddr=va_c, s2_way=0x1),
                LaneInput(s2_valid=True, s2_vaddr=va_d, s2_way=0x1),
                LaneInput(),
            )
        ),
        context="merge same key lane0 vs lane1",
    )
    qc = await query(uca_miss_track_env, va_c, context="merge lane0 wins hit")
    qd = await query(uca_miss_track_env, va_d, context="merge lane1 dropped")
    check_outcome(uca_miss_track_env, "M-MERGE-SAMEKEY", qc)
    check_outcome(uca_miss_track_env, "M-MERGE-SAMEKEY", qd)


@pytest.mark.asyncio
@pytest.mark.scenario("S-EVENT-ARB")
async def test_event_arbitration(uca_miss_track_env, ut_check):
    # Establish known lastGrant=0 with a single install event (RRArbiter4 has no reset).
    seed_va = vaddr_for_idx(0x67)
    await install(uca_miss_track_env, seed_va, 0x1)
    vaddrs = [vaddr_for_idx(0x68 + i) for i in range(4)]
    await uca_miss_track_env.cycle(
        CycleRequest(
            install=Install(valid=True, vaddr=vaddrs[0], way=0x1),
            lanes=(
                LaneInput(s2_valid=True, s2_vaddr=vaddrs[1], s2_way=0x1),
                LaneInput(s2_valid=True, s2_vaddr=vaddrs[2], s2_way=0x1),
                LaneInput(s2_valid=True, s2_vaddr=vaddrs[3], s2_way=0x1),
            ),
        ),
        context="arb four distinct events",
    )
    expected_vals = []
    actual_vals = []
    for va in vaddrs:
        q = await query(uca_miss_track_env, va, context="arb followup query")
        expected_vals.append(q.expected[0])
        actual_vals.append(q.actual[0])
        check_outcome(uca_miss_track_env, "M-ARB-ONEINSERT", q)
    uca_miss_track_env.check("M-ARB-DROP", expected=tuple(expected_vals), actual=tuple(actual_vals))


@pytest.mark.asyncio
@pytest.mark.scenario("S-ARB-ORDER")
async def test_arbiter_order(uca_miss_track_env, ut_check):
    all_expected = []
    all_actual = []
    # Establish a known lastGrant=1 with one lane0 event (event index 1).
    va0 = vaddr_for_idx(0x00)
    await uca_miss_track_env.train_event(0, va0, way=0x1, context="arb order seed lastGrant=1")
    # Four-event cycles exercise lastGrant=1,2,3,0.
    bases = [1, 5, 9, 13]
    for base in bases:
        vaddrs = [vaddr_for_idx(base + i) for i in range(4)]
        await uca_miss_track_env.cycle(
            CycleRequest(
                install=Install(valid=True, vaddr=vaddrs[0], way=0x1),
                lanes=(
                    LaneInput(s2_valid=True, s2_vaddr=vaddrs[1], s2_way=0x1),
                    LaneInput(s2_valid=True, s2_vaddr=vaddrs[2], s2_way=0x1),
                    LaneInput(s2_valid=True, s2_vaddr=vaddrs[3], s2_way=0x1),
                ),
            ),
            context=f"arb order four events base {base}",
        )
    for idx in range(0, 17):
        q = await query(uca_miss_track_env, vaddr_for_idx(idx), context=f"arb order query idx {idx}")
        all_expected.append(q.expected[0])
        all_actual.append(q.actual[0])
    uca_miss_track_env.check("M-ARB-ROTATE", expected=tuple(all_expected), actual=tuple(all_actual))


@pytest.mark.asyncio
@pytest.mark.scenario("S-REPLACE")
async def test_replace(uca_miss_track_env, ut_check):
    # Case A: clear resets nextVictim to 0; full insert 17th replaces slot 0, then slot 1.
    await uca_miss_track_env.clear_event(context="replace clear reset pointer")
    for idx in range(16):
        await install(uca_miss_track_env, vaddr_for_idx(idx), 0x1)
    await install(uca_miss_track_env, vaddr_for_idx(16), 0x1)
    ev0 = await query(uca_miss_track_env, vaddr_for_idx(0), context="replace ptr-reset evicted slot0")
    new16 = await query(uca_miss_track_env, vaddr_for_idx(16), context="replace ptr-reset inserted 16")
    keep1 = await query(uca_miss_track_env, vaddr_for_idx(1), context="replace ptr-reset keep slot1")
    check_outcome(uca_miss_track_env, "M-REPLACE-PTR-RESET", ev0)
    check_outcome(uca_miss_track_env, "M-REPLACE-PTR-RESET", new16)
    check_outcome(uca_miss_track_env, "M-REPLACE-FULL", keep1)
    await install(uca_miss_track_env, vaddr_for_idx(17), 0x1)
    ev1 = await query(uca_miss_track_env, vaddr_for_idx(1), context="replace full evicted next slot1")
    new17 = await query(uca_miss_track_env, vaddr_for_idx(17), context="replace full inserted 17")
    check_outcome(uca_miss_track_env, "M-REPLACE-FULL", ev1)
    check_outcome(uca_miss_track_env, "M-REPLACE-FULL", new17)

    # Case B: lowest invalid slot priority; two free slots 0 and 2, then full replacement
    # must land at slot 3 (proving slot0 then slot2 were used in order and pointer moved to 3).
    await uca_miss_track_env.clear_event(context="replace caseB clear")
    for idx in range(16):
        await install(uca_miss_track_env, vaddr_for_idx(idx), 0x1)
    await uca_miss_track_env.invalidate_event(index_of(vaddr_for_idx(0)), way=0x1, context="replace free slot0")
    await uca_miss_track_env.invalidate_event(index_of(vaddr_for_idx(2)), way=0x1, context="replace free slot2")
    await install(uca_miss_track_env, vaddr_for_idx(16), 0x1)
    await install(uca_miss_track_env, vaddr_for_idx(17), 0x1)
    await install(uca_miss_track_env, vaddr_for_idx(18), 0x1)
    old0 = await query(uca_miss_track_env, vaddr_for_idx(0), context="replace empty old slot0")
    old2 = await query(uca_miss_track_env, vaddr_for_idx(2), context="replace empty old slot2")
    q16 = await query(uca_miss_track_env, vaddr_for_idx(16), context="replace empty new16 hit")
    q17 = await query(uca_miss_track_env, vaddr_for_idx(17), context="replace empty new17 hit")
    old3 = await query(uca_miss_track_env, vaddr_for_idx(3), context="replace empty full victim slot3")
    keep1b = await query(uca_miss_track_env, vaddr_for_idx(1), context="replace empty keep slot1")
    for out in (old0, old2, q16, q17, old3, keep1b):
        check_outcome(uca_miss_track_env, "M-REPLACE-EMPTY", out)
    # Full replacement after the two empty-slot inserts lands on slot3.
    check_outcome(uca_miss_track_env, "M-REPLACE-FULL", old3)
    q18 = await query(uca_miss_track_env, vaddr_for_idx(18), context="replace empty new18 hit")
    check_outcome(uca_miss_track_env, "M-REPLACE-FULL", q18)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WAY-ENCODE")
async def test_way_encode(uca_miss_track_env, ut_check):
    # Four distinct vlines sharing idx=0 but with different way bits.
    vaddrs = [k << 48 for k in range(4)]
    ways = [0x1, 0x2, 0x4, 0x8]
    for va, way in zip(vaddrs, ways):
        assert index_of(va) == 0
        await install(uca_miss_track_env, va, way)
    for va in vaddrs:
        q = await query(uca_miss_track_env, va, context="way encode unique hit")
        check_outcome(uca_miss_track_env, "M-WAY-ENCODE-MAP", q)
    # Invalidate only way bit 2 (decoded way_index 2) on idx 0.
    await uca_miss_track_env.invalidate_event(0, way=0x4, context="way encode invalidate way2")
    q2 = await query(uca_miss_track_env, vaddrs[2], context="way2 cleared")
    check_outcome(uca_miss_track_env, "M-WAY-ENCODE-MAP", q2)
    for k in (0, 1, 3):
        q = await query(uca_miss_track_env, vaddrs[k], context=f"way{k} retained")
        check_outcome(uca_miss_track_env, "M-WAY-ENCODE-MAP", q)
    # Invalidate way bits 0 and 3 together.
    await uca_miss_track_env.invalidate_event(0, way=0x9, context="way encode invalidate way0+way3")
    for k in (0, 3):
        q = await query(uca_miss_track_env, vaddrs[k], context=f"way{k} cleared")
        check_outcome(uca_miss_track_env, "M-WAY-ENCODE-MAP", q)
    q1 = await query(uca_miss_track_env, vaddrs[1], context="way1 retained")
    check_outcome(uca_miss_track_env, "M-WAY-ENCODE-MAP", q1)

    # Multi-bit way negative controls for install and S2 train.
    va_multi_inst = vaddr_for_idx(0x70)
    await install(uca_miss_track_env, va_multi_inst, 0x3)
    qi = await query(uca_miss_track_env, va_multi_inst, context="multi way install ignored")
    check_outcome(uca_miss_track_env, "M-WAY-ENCODE-MULTI", qi)
    va_multi_train = vaddr_for_idx(0x71)
    await uca_miss_track_env.train_event(0, va_multi_train, way=0xF, context="multi way train ignored")
    qt = await query(uca_miss_track_env, va_multi_train, context="multi way train ignored query")
    check_outcome(uca_miss_track_env, "M-WAY-ENCODE-MULTI", qt)
