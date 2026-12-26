"""Batch-1 fill allocation, replacement-tree and hit-update scenario tests."""

import pytest

from suites.memblock.mmu.testbenches.bitmapcache.env.ucagent.refmodel import (
    MASK64,
    RefCache,
    bist_write_raw,
    fill_group_full,
    make_tag,
    query_once,
    read_slices,
)


@pytest.mark.scenario("S-FILL-ALLOC")
async def test_scenario_fill_alloc(uca_bitmapcache_env, ut_check):
    """Group/lane allocation, full victim, bcv set/retain and zero masks."""
    env = uca_bitmapcache_env
    await env.reset()
    ref = RefCache()

    # --- M-FA-GROUP-WAY: empty/partial lanes and no dedup ---
    group = 9
    fills = [
        (make_tag(0x10001, group), 0x1111111111111111),
        (make_tag(0x10002, group), 0x2222222222222222),
        (make_tag(0x10003, group), 0x3333333333333333),
        (make_tag(0x10004, group), 0x4444444444444444),
    ]
    for tag, data in fills:
        await env.fill(tag, data)
        ref.fill(tag, data)
    dup_group = 10
    dup_tag = make_tag(0x30001, dup_group)
    for tag, data in (
        (dup_tag, 0xAAAAAAAAAAAAAAAA),
        (dup_tag, 0xBBBBBBBBBBBBBBBB),
        (make_tag(0x30002, dup_group), 0xCCCCCCCCCCCCCCCC),
        (make_tag(0x30003, dup_group), 0xDDDDDDDDDDDDDDDD),
    ):
        await env.fill(tag, data)
        ref.fill(tag, data)
    other_tag = make_tag(0x20001, 12)
    other_data = 0xAAAABBBBCCCCDDDD
    await env.fill(other_tag, other_data)
    ref.fill(other_tag, other_data)

    words_g = await read_slices(env, group)
    words_dup = await read_slices(env, dup_group)
    ut_check(
        "M-FA-GROUP-WAY",
        expected={
            "group": [ref.expected_bist_word(group, i) for i in range(4)],
            "dup": [ref.expected_bist_word(dup_group, i) for i in range(4)],
        },
        actual={"group": words_g, "dup": words_dup},
    )
    snap = await query_once(env, 0x10, make_tag(0x20001, 12, byte_sel=0))
    ut_check(
        "M-FA-GROUP-WAY",
        expected=ref.expected_reply(0x10, make_tag(0x20001, 12, byte_sel=0)),
        actual=(
            snap.reply.hit,
            snap.reply.cfs,
            snap.reply.order,
        ),
    )

    # --- M-FA-FULL-VICTIM: full group replaces the tree-selected victim ---
    tag5 = make_tag(0x10005, group)
    data5 = 0x5555555555555555
    await env.fill(tag5, data5)
    ref.fill(tag5, data5)
    words_full = await read_slices(env, group)
    ut_check(
        "M-FA-FULL-VICTIM",
        expected=[ref.expected_bist_word(group, i) for i in range(4)],
        actual=words_full,
    )
    full_expected = []
    full_actual = []
    for order, tag in (
        (0x20, make_tag(0x10005, group, byte_sel=0)),
        (0x21, make_tag(0x10001, group, byte_sel=0)),
        (0x22, make_tag(0x10002, group, byte_sel=0)),
    ):
        snap = await query_once(env, order, tag)
        full_expected.append(ref.expected_reply(order, tag))
        full_actual.append(
            (snap.reply.hit, snap.reply.cfs, snap.reply.order)
        )
    ut_check("M-FA-FULL-VICTIM", expected=full_expected, actual=full_actual)

    # --- M-FA-BCV: valid bits set for filled entries, retained for other groups ---
    bcv_expected = []
    bcv_actual = []
    for order, tag in (
        (0x30, make_tag(0x10002, group, byte_sel=0)),
        (0x31, make_tag(0x10005, group, byte_sel=0)),
        (0x32, make_tag(0x1FFFF, group, byte_sel=0)),
        (0x33, make_tag(0x20001, 12, byte_sel=0)),
        (0x34, make_tag(0x30001, dup_group, byte_sel=0)),
    ):
        snap = await query_once(env, order, tag)
        bcv_expected.append(ref.expected_reply(order, tag))
        bcv_actual.append(
            (snap.reply.hit, snap.reply.cfs, snap.reply.order)
        )
    ut_check("M-FA-BCV", expected=bcv_expected, actual=bcv_actual)

    # --- M-FA-ZERO-MASK: fill writes only its one-hot slice section ---
    zm_group = 11
    raw = [
        ((0x123456789AB + s) << 45) | (0x0FEDCBA9876 + s)
        for s in range(4)
    ]
    for s, array_id in enumerate((0x28, 0x29, 0x2A, 0x2B)):
        await bist_write_raw(env, array_id, zm_group, raw[s], be=3, cg=1)
    tag_z = make_tag(0x60001, zm_group)
    data_z = 0x0123456789ABCDEF
    await env.fill(tag_z, data_z)
    ref.fill(tag_z, data_z)
    low45, high45 = ref.pack_lane(zm_group, 0)
    high_section_mask = ((1 << 45) - 1) << 45
    expected_zm = [
        (raw[0] & high_section_mask) | low45,
        (raw[1] & high_section_mask) | high45,
        raw[2],
        raw[3],
    ]
    words_zm = await read_slices(env, zm_group)
    ut_check("M-FA-ZERO-MASK", expected=expected_zm, actual=words_zm)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.scenario("S-FILL-TREE")
async def test_scenario_fill_tree(uca_bitmapcache_env, ut_check):
    """Three-bit victim selection, update and same-edge fill priority."""
    env = uca_bitmapcache_env
    await env.reset()
    ref = RefCache()
    group = 13
    await fill_group_full(env, ref, group, 0x40000, 0x0101010101010101)

    # --- M-FT-SELECT: consecutive full fills exercise all four victims ---
    select_expected = []
    select_actual = []
    for offset, data in (
        (0x40010, 0x1010101010101010),
        (0x40011, 0x2020202020202020),
        (0x40012, 0x3030303030303030),
        (0x40013, 0x4040404040404040),
    ):
        tag = make_tag(offset, group)
        await env.fill(tag, data)
        ref.fill(tag, data)
        select_expected.append([ref.expected_bist_word(group, i) for i in range(4)])
        select_actual.append(await read_slices(env, group))
    ut_check("M-FT-SELECT", expected=select_expected, actual=select_actual)

    # --- M-FT-UPDATE: hit update then consecutive fill updates ---
    hit_tag = make_tag(0x40012, group)
    snap = await query_once(env, 0x51, hit_tag)
    assert snap.reply.hit == 1
    await env.cycle()
    ref.hit_update(group, 1)
    update_expected = []
    update_actual = []
    for offset, data in (
        (0x40020, 0x5151515151515151),
        (0x40021, 0x6262626262626262),
        (0x40022, 0x7373737373737373),
    ):
        tag = make_tag(offset, group)
        await env.fill(tag, data)
        ref.fill(tag, data)
        update_expected.append([ref.expected_bist_word(group, i) for i in range(4)])
        update_actual.append(await read_slices(env, group))
    ut_check("M-FT-UPDATE", expected=update_expected, actual=update_actual)

    # --- M-FT-FILL-PRIO: same-edge same-group fill beats hit tree update ---
    prio_group = 14
    await fill_group_full(env, ref, prio_group, 0x50000, 0x0202020202020202)
    hit2 = make_tag(0x50002, prio_group)
    snap = await query_once(env, 0x52, hit2)
    assert snap.reply.hit == 1
    new_tag = make_tag(0x50010, prio_group)
    new_data = 0x9999999999999999
    await env.fill(new_tag, new_data)
    ref.fill(new_tag, new_data, same_edge_priority=True)
    prio_expected = [[ref.expected_bist_word(prio_group, i) for i in range(4)]]
    prio_actual = [await read_slices(env, prio_group)]
    next_tag = make_tag(0x50011, prio_group)
    next_data = 0xAAAAAAAAAAAAAAAA
    await env.fill(next_tag, next_data)
    ref.fill(next_tag, next_data)
    prio_expected.append([ref.expected_bist_word(prio_group, i) for i in range(4)])
    prio_actual.append(await read_slices(env, prio_group))
    ut_check("M-FT-FILL-PRIO", expected=prio_expected, actual=prio_actual)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.scenario("S-FILL-HIT-UPDATE")
async def test_scenario_fill_hit_update(uca_bitmapcache_env, ut_check):
    """Two-stage hit-update timing: isolated, consecutive and parallel groups."""
    env = uca_bitmapcache_env
    await env.reset()
    ref = RefCache()

    # --- M-FHU-ISOLATED: fill on the update edge suppresses same-group hit update ---
    g_a = 15
    await fill_group_full(env, ref, g_a, 0x60000, 0x0303030303030303)
    hit_a = make_tag(0x60000, g_a)
    snap = await query_once(env, 0x61, hit_a)
    assert snap.reply.hit == 1
    new_a = make_tag(0x60010, g_a)
    new_a_data = 0x1111111111111111
    await env.fill(new_a, new_a_data)
    ref.fill(new_a, new_a_data)
    iso_a_expected = [ref.expected_bist_word(g_a, i) for i in range(4)]
    iso_a_actual = await read_slices(env, g_a)

    # --- M-FHU-ISOLATED: isolated consume updates on the following edge with residual ---
    g_b = 16
    await fill_group_full(env, ref, g_b, 0x61000, 0x0404040404040404)
    hit_b = make_tag(0x61000, g_b)
    snap = await query_once(env, 0x62, hit_b)
    assert snap.reply.hit == 1
    await env.cycle()
    ref.hit_update(g_b, 0)
    new_b = make_tag(0x61010, g_b)
    new_b_data = 0x2222222222222222
    await env.fill(new_b, new_b_data)
    ref.fill(new_b, new_b_data)
    iso_b_expected = [ref.expected_bist_word(g_b, i) for i in range(4)]
    iso_b_actual = await read_slices(env, g_b)

    # --- M-FHU-ISOLATED: miss consume keeps saved hit false -> no update ---
    g_c = 17
    await fill_group_full(env, ref, g_c, 0x62000, 0x0505050505050505)
    miss_tag = make_tag(0x6FFFF, g_c)
    snap = await query_once(env, 0x63, miss_tag)
    assert snap.reply.hit == 0
    await env.cycle()
    new_c = make_tag(0x62010, g_c)
    new_c_data = 0x3333333333333333
    await env.fill(new_c, new_c_data)
    ref.fill(new_c, new_c_data)
    iso_c_expected = [ref.expected_bist_word(g_c, i) for i in range(4)]
    iso_c_actual = await read_slices(env, g_c)
    ut_check(
        "M-FHU-ISOLATED",
        expected={
            "fill_priority": iso_a_expected,
            "residual": iso_b_expected,
            "miss": iso_c_expected,
        },
        actual={
            "fill_priority": iso_a_actual,
            "residual": iso_b_actual,
            "miss": iso_c_actual,
        },
    )
    env.cov_sample("fill.hit_update", update_case=0, update_condition=1)

    # --- M-FHU-CONSECUTIVE: two back-to-back replies take the later payload ---
    g_d = 18
    g_e = 19
    await fill_group_full(env, ref, g_d, 0x70000, 0x0606060606060606)
    await fill_group_full(env, ref, g_e, 0x71000, 0x0707070707070707)
    tag_d0 = make_tag(0x70000, g_d)
    tag_e0 = make_tag(0x71000, g_e)
    expected_rep_d = ref.expected_reply(0xA1, tag_d0)
    expected_rep_e = ref.expected_reply(0xA2, tag_e0)
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0xA1,
        io_req_bits_tag=tag_d0,
        io_resp_ready=0,
    )
    s_acc_d = await env.cycle()
    assert s_acc_d.request_ready == 1
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0xA2,
        io_req_bits_tag=tag_e0,
    )
    s_acc_e = await env.cycle()
    assert s_acc_e.request_ready == 1
    env.set_inputs(io_req_valid=0, io_resp_ready=1)
    s_rep_d = await env.cycle()
    assert s_rep_d.response_valid == 1
    s_rep_e = await env.cycle()
    assert s_rep_e.response_valid == 1
    env.set_inputs(io_resp_ready=0)
    await env.cycle()
    ref.hit_update(g_e, 0)
    ref.hit_update(g_e, 0)
    new_d = make_tag(0x70010, g_d)
    new_d_data = 0x4444444444444444
    await env.fill(new_d, new_d_data)
    ref.fill(new_d, new_d_data)
    new_e = make_tag(0x71010, g_e)
    new_e_data = 0x5555555555555555
    await env.fill(new_e, new_e_data)
    ref.fill(new_e, new_e_data)
    ut_check(
        "M-FHU-CONSECUTIVE",
        expected={
            "reply_d": expected_rep_d,
            "reply_e": expected_rep_e,
            "group_d": [ref.expected_bist_word(g_d, i) for i in range(4)],
            "group_e": [ref.expected_bist_word(g_e, i) for i in range(4)],
        },
        actual={
            "reply_d": (
                s_rep_d.reply.hit,
                s_rep_d.reply.cfs,
                s_rep_d.reply.order,
            ),
            "reply_e": (
                s_rep_e.reply.hit,
                s_rep_e.reply.cfs,
                s_rep_e.reply.order,
            ),
            "group_d": await read_slices(env, g_d),
            "group_e": await read_slices(env, g_e),
        },
    )
    env.cov_sample(
        "fill.hit_update",
        update_case=1,
        update_condition=2,
        distinguish_same_edge=0,
    )

    # --- M-FHU-CONSECUTIVE: hit then miss takes the later miss payload ---
    g_h = 22
    g_i = 23
    await fill_group_full(env, ref, g_h, 0x74000, 0x0A0A0A0A0A0A0A0A)
    await fill_group_full(env, ref, g_i, 0x75000, 0x0B0B0B0B0B0B0B0B)
    hit_h_tag = make_tag(0x74000, g_h)
    miss_i_tag = make_tag(0x75FFF, g_i)
    expected_rep_h = ref.expected_reply(0xB5, hit_h_tag)
    expected_rep_i = ref.expected_reply(0xB6, miss_i_tag)
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0xB5,
        io_req_bits_tag=hit_h_tag,
        io_resp_ready=0,
    )
    s_acc_h = await env.cycle()
    assert s_acc_h.request_ready == 1
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0xB6,
        io_req_bits_tag=miss_i_tag,
    )
    s_acc_i = await env.cycle()
    assert s_acc_i.request_ready == 1
    env.set_inputs(io_req_valid=0, io_resp_ready=1)
    s_rep_h = await env.cycle()
    assert s_rep_h.response_valid == 1
    s_rep_i = await env.cycle()
    assert s_rep_i.response_valid == 1
    env.set_inputs(io_resp_ready=0)
    await env.cycle()
    # Confirmed two-stage payload timing: the hit update pulse from consuming the
    # hit query sees the later miss payload (hit=0), so neither group tree changes.
    new_h = make_tag(0x74010, g_h)
    new_h_data = 0x6B6B6B6B6B6B6B6B
    await env.fill(new_h, new_h_data)
    ref.fill(new_h, new_h_data)
    new_i = make_tag(0x75010, g_i)
    new_i_data = 0x7C7C7C7C7C7C7C7C
    await env.fill(new_i, new_i_data)
    ref.fill(new_i, new_i_data)
    ut_check(
        "M-FHU-CONSECUTIVE",
        expected={
            "reply_h": expected_rep_h,
            "reply_i": expected_rep_i,
            "group_h": [ref.expected_bist_word(g_h, i) for i in range(4)],
            "group_i": [ref.expected_bist_word(g_i, i) for i in range(4)],
        },
        actual={
            "reply_h": (
                s_rep_h.reply.hit,
                s_rep_h.reply.cfs,
                s_rep_h.reply.order,
            ),
            "reply_i": (
                s_rep_i.reply.hit,
                s_rep_i.reply.cfs,
                s_rep_i.reply.order,
            ),
            "group_h": await read_slices(env, g_h),
            "group_i": await read_slices(env, g_i),
        },
    )

    # --- M-FHU-PARALLEL: different-group fill and hit update both apply ---
    g_f = 20
    g_g = 21
    await fill_group_full(env, ref, g_f, 0x72000, 0x0808080808080808)
    await fill_group_full(env, ref, g_g, 0x73000, 0x0909090909090909)
    hit_f = make_tag(0x72000, g_f)
    snap = await query_once(env, 0xA3, hit_f)
    assert snap.reply.hit == 1
    fill_g = make_tag(0x73010, g_g)
    fill_g_data = 0x6666666666666666
    await env.fill(fill_g, fill_g_data)
    ref.hit_update(g_f, 0)
    ref.fill(fill_g, fill_g_data)
    probe_f = make_tag(0x72010, g_f)
    probe_f_data = 0x7777777777777777
    await env.fill(probe_f, probe_f_data)
    ref.fill(probe_f, probe_f_data)
    probe_g = make_tag(0x73011, g_g)
    probe_g_data = 0x8888888888888888
    await env.fill(probe_g, probe_g_data)
    ref.fill(probe_g, probe_g_data)
    ut_check(
        "M-FHU-PARALLEL",
        expected={
            "group_f": [ref.expected_bist_word(g_f, i) for i in range(4)],
            "group_g": [ref.expected_bist_word(g_g, i) for i in range(4)],
        },
        actual={
            "group_f": await read_slices(env, g_f),
            "group_g": await read_slices(env, g_g),
        },
    )
    env.cov_sample("fill.hit_update", update_case=2, update_condition=0)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.scenario("S-FILL-HIT-UPDATE", "S-CANCEL-BCLEAR")
async def test_scenario_fill_all_sets_hit_update_bclear(uca_bitmapcache_env, ut_check):
    """Fill, isolated hit-update and BCLEAR across every cache set."""
    env = uca_bitmapcache_env
    await env.reset()
    ref = RefCache()

    for g in range(32):
        await fill_group_full(env, ref, g, 0x100000 + g * 0x100, 0x0101010101010101)

    reply_expected = []
    reply_actual = []
    tree_expected = []
    tree_actual = []
    for g in range(32):
        order = 0x40 + g
        hit_tag = make_tag(0x100000 + g * 0x100 + 1, g, byte_sel=g & 7)
        snap = await query_once(env, order, hit_tag)
        reply_expected.append(ref.expected_reply(order, hit_tag))
        reply_actual.append(
            (snap.reply.hit, snap.reply.cfs, snap.reply.order)
        )
        await env.cycle()
        ref.hit_update(g, 1)
        new_tag = make_tag(0x200000 + g * 0x100, g)
        new_data = 0x8000000000000000 | g
        await env.fill(new_tag, new_data)
        ref.fill(new_tag, new_data)
        tree_expected.append([ref.expected_bist_word(g, i) for i in range(4)])
        tree_actual.append(await read_slices(env, g))
    ut_check(
        "M-FHU-ALLSETS",
        expected={"replies": reply_expected, "tree": tree_expected},
        actual={"replies": reply_actual, "tree": tree_actual},
    )

    await env.pulse(io_csr_mbmc_BCLEAR=1)
    ref.bclear()
    miss_expected = []
    miss_actual = []
    for g in range(32):
        order = 0x80 + g
        probe_tag = make_tag(0x100000 + g * 0x100 + 1, g)
        snap = await query_once(env, order, probe_tag)
        miss_expected.append(ref.expected_reply(order, probe_tag))
        miss_actual.append(
            (snap.reply.hit, snap.reply.cfs, snap.reply.order)
        )
    ut_check("M-CB-ALLSETS", expected=miss_expected, actual=miss_actual)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0
