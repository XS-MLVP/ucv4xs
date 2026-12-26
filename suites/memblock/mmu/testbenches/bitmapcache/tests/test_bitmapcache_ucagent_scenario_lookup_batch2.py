"""Batch-2 lookup, pipeline, multihit and reset scenario tests."""

import pytest

from suites.memblock.mmu.testbenches.bitmapcache.env.ucagent.refmodel import (
    RefCache,
    fill_group_full,
    make_tag,
    query_once,
    read_slices,
)


def reply_tuple(snap):
    return (
        snap.reply.hit,
        snap.reply.cfs,
        snap.reply.order,
    )


@pytest.mark.scenario("S-LOOKUP-MATCH")
async def test_scenario_lookup_match(uca_bitmapcache_env, ut_check):
    """Single hit, full miss (way-3 byte) and multi-hit lane priority."""
    env = uca_bitmapcache_env
    await env.reset()
    ref = RefCache()

    # --- M-MATCH-HIT: single valid matching lane ---
    group = 1
    tag25 = 0x12345
    data = 0x8877665544332211
    tag_hit = make_tag(tag25, group, byte_sel=2)
    await env.fill(tag_hit, data)
    ref.fill(tag_hit, data)
    hit_expected = []
    hit_actual = []
    for order, byte_sel in ((0x11, 2), (0x12, 5), (0x13, 0)):
        tag = make_tag(tag25, group, byte_sel=byte_sel)
        snap = await query_once(env, order, tag)
        hit_expected.append(ref.expected_reply(order, tag))
        hit_actual.append(reply_tuple(snap))
    ut_check("M-MATCH-HIT", expected=hit_expected, actual=hit_actual)
    env.cov_sample("lookup.match", outcome=1, hit_way=0)

    # --- M-MATCH-MISS: full group, unmatched tag -> way-3 byte ---
    miss_group = 2
    await fill_group_full(env, ref, miss_group, 0x10000, 0x1111111111111111)
    miss_tag = make_tag(0x1FFFF, miss_group, byte_sel=5)
    snap = await query_once(env, 0x21, miss_tag)
    ut_check(
        "M-MATCH-MISS",
        expected=ref.expected_reply(0x21, miss_tag),
        actual=reply_tuple(snap),
    )
    env.cov_sample(
        "lookup.match",
        outcome=0,
        hit_way=4,
        miss_class=1,
        miss_reply_shape=0,
    )
    # Miss with no valid way in the group: clear valid bits after a known fill.
    ng = 13
    await fill_group_full(env, ref, ng, 0x12000, 0x2121212121212121)
    env.set_inputs(io_csr_mbmc_BCLEAR=1)
    await env.cycle()
    env.set_inputs(io_csr_mbmc_BCLEAR=0)
    ref.bclear()
    no_valid_tag = make_tag(0x12000, ng, byte_sel=2)
    snap_nv = await query_once(env, 0x22, no_valid_tag)
    ut_check(
        "M-MATCH-MISS",
        expected=ref.expected_reply(0x22, no_valid_tag),
        actual=reply_tuple(snap_nv),
    )
    env.cov_sample(
        "lookup.match",
        outcome=0,
        hit_way=4,
        miss_class=0,
        miss_reply_shape=0,
    )

    # --- M-MATCH-MULTI: multi-hit returns lowest matching lane ---
    # Fresh group with way1 and way2 sharing one tag25:
    mg = 4
    fills = [
        (make_tag(0x30000, mg), 0x00000000000000F1),
        (make_tag(0x30001, mg), 0x11111111111111F2),
        (make_tag(0x30001, mg), 0x22222222222222F3),
        (make_tag(0x30003, mg), 0x33333333333333F4),
    ]
    for tag, data_lane in fills:
        await env.fill(tag, data_lane)
        ref.fill(tag, data_lane)
    q_multi = make_tag(0x30001, mg, byte_sel=0)
    snap = await query_once(env, 0x31, q_multi)
    ut_check(
        "M-MATCH-MULTI",
        expected=ref.expected_reply(0x31, q_multi),
        actual=reply_tuple(snap),
    )
    # Another group with matches in way2 and way3 -> returns way2.
    mg2 = 5
    fills2 = [
        (make_tag(0x31000, mg2), 0x00000000000000E1),
        (make_tag(0x31001, mg2), 0x11111111111111E2),
        (make_tag(0x31002, mg2), 0x22222222222222E3),
        (make_tag(0x31002, mg2), 0x33333333333333E4),
    ]
    for tag, data_lane in fills2:
        await env.fill(tag, data_lane)
        ref.fill(tag, data_lane)
    q_multi2 = make_tag(0x31002, mg2, byte_sel=1)
    snap = await query_once(env, 0x32, q_multi2)
    ut_check(
        "M-MATCH-MULTI",
        expected=ref.expected_reply(0x32, q_multi2),
        actual=reply_tuple(snap),
    )
    env.cov_sample("lookup.match", outcome=2, hit_way=1)
    env.cov_sample("lookup.match", outcome=2, hit_way=2)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.scenario("S-LOOKUP-MULTIHIT")
async def test_scenario_lookup_multihit(uca_bitmapcache_env, ut_check):
    """Duplicate allocation without dedup and lowest-lane priority."""
    env = uca_bitmapcache_env
    await env.reset()
    ref = RefCache()
    group = 6
    dup_tag25 = 0x40001
    entries = [
        (make_tag(dup_tag25, group), 0x1111111111111111),
        (make_tag(dup_tag25, group), 0x2222222222222222),
        (make_tag(0x40002, group), 0x3333333333333333),
        (make_tag(0x40003, group), 0x4444444444444444),
    ]
    for tag, data in entries:
        await env.fill(tag, data)
        ref.fill(tag, data)
    words = await read_slices(env, group)
    ut_check(
        "M-MULTIHIT-DUP",
        expected=[ref.expected_bist_word(group, i) for i in range(4)],
        actual=words,
    )
    q_tag = make_tag(dup_tag25, group, byte_sel=0)
    snap = await query_once(env, 0x41, q_tag)
    ut_check(
        "M-MULTIHIT-PRIO",
        expected=ref.expected_reply(0x41, q_tag),
        actual=reply_tuple(snap),
    )
    # Group with duplicate tag in way1 and way3 -> lowest matching lane way1.
    g2 = 7
    fills2 = [
        (make_tag(0x41000, g2), 0x00000000000000D1),
        (make_tag(0x41001, g2), 0x5555555555555555),
        (make_tag(0x41002, g2), 0x00000000000000D3),
        (make_tag(0x41001, g2), 0x6666666666666666),
    ]
    for tag, data in fills2:
        await env.fill(tag, data)
        ref.fill(tag, data)
    words2 = await read_slices(env, g2)
    ut_check(
        "M-MULTIHIT-DUP",
        expected=[ref.expected_bist_word(g2, i) for i in range(4)],
        actual=words2,
    )
    q2 = make_tag(0x41001, g2, byte_sel=0)
    snap = await query_once(env, 0x42, q2)
    ut_check(
        "M-MULTIHIT-PRIO",
        expected=ref.expected_reply(0x42, q2),
        actual=reply_tuple(snap),
    )
    env.cov_sample("lookup.multihit", dup_alloc_ways=2, priority_winner=1)

    # --- three-way duplicate, four-way duplicate and way2 priority ---
    extra_sets = [
        (
            8,
            [
                (make_tag(0x42001, 8), 0x1111111111111111),
                (make_tag(0x42001, 8), 0x2222222222222222),
                (make_tag(0x42001, 8), 0x3333333333333333),
                (make_tag(0x42002, 8), 0x4444444444444444),
            ],
            make_tag(0x42001, 8, byte_sel=0),
            3,
            0,
        ),
        (
            9,
            [
                (make_tag(0x43001, 9), 0x5555555555555555),
                (make_tag(0x43001, 9), 0x6666666666666666),
                (make_tag(0x43001, 9), 0x7777777777777777),
                (make_tag(0x43001, 9), 0x8888888888888888),
            ],
            make_tag(0x43001, 9, byte_sel=0),
            4,
            0,
        ),
        (
            10,
            [
                (make_tag(0x44000, 10), 0x00000000000000D1),
                (make_tag(0x44001, 10), 0x00000000000000D2),
                (make_tag(0x44002, 10), 0x1111222233334444),
                (make_tag(0x44002, 10), 0x5555666677778888),
            ],
            make_tag(0x44002, 10, byte_sel=2),
            2,
            2,
        ),
    ]
    for idx, (eg, entries, qtag, dup_ways, winner) in enumerate(extra_sets):
        for etag, edata in entries:
            await env.fill(etag, edata)
            ref.fill(etag, edata)
        ewords = await read_slices(env, eg)
        ut_check(
            "M-MULTIHIT-DUP",
            expected=[ref.expected_bist_word(eg, i) for i in range(4)],
            actual=ewords,
        )
        esnap = await query_once(env, 0x43 + idx, qtag)
        ut_check(
            "M-MULTIHIT-PRIO",
            expected=ref.expected_reply(0x43 + idx, qtag),
            actual=reply_tuple(esnap),
        )
        env.cov_sample(
            "lookup.multihit",
            dup_alloc_ways=dup_ways,
            priority_winner=winner,
        )
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.scenario("S-LOOKUP-PIPELINE")
async def test_scenario_lookup_pipeline(uca_bitmapcache_env, ut_check):
    """Latency/order, backpressure hold/replacement, fill snapshot and saved read."""
    env = uca_bitmapcache_env
    await env.reset()
    ref = RefCache()

    # --- M-PIPE-LATENCY: back-to-back one per cycle, in-order replies ---
    g = 8
    tags = []
    for i in range(3):
        tag = make_tag(0x50000 + i, g, byte_sel=i)
        data = 0x1000000000000000 + i * 0x0101010101010101
        await env.fill(tag, data)
        ref.fill(tag, data)
        tags.append(tag)
    expected_replies = [
        ref.expected_reply(0x01, tags[0]),
        ref.expected_reply(0x02, tags[1]),
        ref.expected_reply(0x03, tags[2]),
    ]
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x01,
        io_req_bits_tag=tags[0],
        io_resp_ready=0,
    )
    s0 = await env.cycle()
    assert s0.request_ready == 1
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x02,
        io_req_bits_tag=tags[1],
    )
    s1 = await env.cycle()
    assert s1.request_ready == 1
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x03,
        io_req_bits_tag=tags[2],
        io_resp_ready=1,
    )
    s2 = await env.cycle()
    env.set_inputs(io_req_valid=0)
    s3 = await env.cycle()
    s4 = await env.cycle()
    env.set_inputs(io_resp_ready=0)
    s5 = await env.cycle()
    ut_check(
        "M-PIPE-LATENCY",
        expected={
            "ready_traj": [1, 1, 1, 1, 1, 1],
            "valid_traj": [0, 0, 1, 1, 1, 0],
            "replies": expected_replies,
        },
        actual={
            "ready_traj": [
                s0.request_ready,
                s1.request_ready,
                s2.request_ready,
                s3.request_ready,
                s4.request_ready,
                s5.request_ready,
            ],
            "valid_traj": [
                s0.response_valid,
                s1.response_valid,
                s2.response_valid,
                s3.response_valid,
                s4.response_valid,
                s5.response_valid,
            ],
            "replies": [reply_tuple(s2), reply_tuple(s3), reply_tuple(s4)],
        },
    )
    env.cov_sample("lookup.pipeline", inflight_depth=0)
    env.cov_sample("lookup.pipeline", inflight_depth=1)
    env.cov_sample(
        "lookup.pipeline",
        inflight_depth=2,
        backpressure=0,
        pipeline_case=0,
        latency_order=0,
    )

    # --- M-PIPE-BACKPRESSURE: hold payload, stop acceptance, synchronous replacement ---
    bg = 9
    btags = []
    for i in range(3):
        tag = make_tag(0x51000 + i, bg, byte_sel=1)
        data = 0x2000000000000000 + i * 0x0202020202020202
        await env.fill(tag, data)
        ref.fill(tag, data)
        btags.append(tag)
    exp_a = ref.expected_reply(0x11, btags[0])
    exp_b = ref.expected_reply(0x12, btags[1])
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x11,
        io_req_bits_tag=btags[0],
        io_resp_ready=0,
    )
    bp0 = await env.cycle()
    assert bp0.request_ready == 1
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x12,
        io_req_bits_tag=btags[1],
    )
    bp1 = await env.cycle()
    assert bp1.request_ready == 1
    env.set_inputs(io_req_valid=0, io_resp_ready=0)
    bp2 = await env.cycle()
    assert bp2.response_valid == 1
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x13,
        io_req_bits_tag=btags[2],
    )
    bp3 = await env.cycle()
    env.set_inputs(io_req_valid=0)
    bp4 = await env.cycle()
    env.set_inputs(io_resp_ready=1)
    bp5 = await env.cycle()
    bp6 = await env.cycle()
    env.set_inputs(io_resp_ready=0)
    bp7 = await env.cycle()
    ut_check(
        "M-PIPE-BACKPRESSURE",
        expected={
            "held_valid": [1, 1, 1],
            "held_payload": [exp_a, exp_a, exp_a],
            "blocked_ready": [0, 0, 0],
            "recovery_payload": [exp_a, exp_b],
            "post_valid": 0,
        },
        actual={
            "held_valid": [bp2.response_valid, bp3.response_valid, bp4.response_valid],
            "held_payload": [
                reply_tuple(bp2),
                reply_tuple(bp3),
                reply_tuple(bp4),
            ],
            "blocked_ready": [bp2.request_ready, bp3.request_ready, bp4.request_ready],
            "recovery_payload": [reply_tuple(bp5), reply_tuple(bp6)],
            "post_valid": bp7.response_valid,
        },
    )
    env.cov_sample(
        "lookup.pipeline",
        inflight_depth=2,
        backpressure=2,
        pipeline_case=1,
        latency_order=1,
    )

    # --- M-PIPE-FILL-SNAPSHOT case 1: bypass does not forward fill data ---
    fg = 12
    await fill_group_full(env, ref, fg, 0x30000, 0x0303030303030303)
    ftag_old = make_tag(0x30000, fg, byte_sel=2)
    exp_old = ref.expected_reply(0x21, ftag_old)
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x21,
        io_req_bits_tag=ftag_old,
        io_resp_ready=0,
    )
    fs0 = await env.cycle()
    assert fs0.request_ready == 1
    fill_new = make_tag(0x30010, fg)
    fill_new_data = 0x4A4A4A4A4A4A4A4A
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x22,
        io_req_bits_tag=fill_new,
        io_refill_valid=1,
        io_refill_bits_tag=fill_new,
        io_refill_bits_data=fill_new_data,
    )
    fs1 = await env.cycle()
    env.set_inputs(
        io_req_valid=0, io_refill_valid=0, io_resp_ready=1
    )
    ref.fill(fill_new, fill_new_data)
    fs2 = await env.cycle()
    env.set_inputs(io_resp_ready=0)
    fs3 = await env.cycle()
    ut_check(
        "M-PIPE-FILL-SNAPSHOT",
        expected={
            "ready_during_fill": 0,
            "reply_old_data": exp_old,
            "post_valid": 0,
        },
        actual={
            "ready_during_fill": fs1.request_ready,
            "reply_old_data": reply_tuple(fs2),
            "post_valid": fs3.response_valid,
        },
    )
    env.cov_sample(
        "lookup.pipeline",
        inflight_depth=1,
        pipeline_case=2,
    )
    env.cov_sample(
        "lookup.pipeline",
        inflight_depth=1,
        pipeline_case=5,
    )

    # --- M-PIPE-FILL-SNAPSHOT case 2: blocked read saved and resumed after overwrite ---
    sg = 14
    await fill_group_full(env, ref, sg, 0x32000, 0x0505050505050505)
    tag_a = make_tag(0x32000, sg, byte_sel=1)
    exp_a_saved = ref.expected_reply(0x32, tag_a)
    x_group = 15
    await fill_group_full(env, ref, x_group, 0x33000, 0x0606060606060606)
    tag_x = make_tag(0x33000, x_group, byte_sel=0)
    exp_x = ref.expected_reply(0x31, tag_x)
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x31,
        io_req_bits_tag=tag_x,
        io_resp_ready=0,
    )
    ps0 = await env.cycle()
    assert ps0.request_ready == 1
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x32,
        io_req_bits_tag=tag_a,
    )
    ps1 = await env.cycle()
    assert ps1.request_ready == 1
    overwrite_tag = make_tag(0x32010, sg)
    overwrite_data = 0x7B7B7B7B7B7B7B7B
    env.set_inputs(
        io_req_valid=0,
        io_resp_ready=0,
        io_refill_valid=1,
        io_refill_bits_tag=overwrite_tag,
        io_refill_bits_data=overwrite_data,
    )
    ps2 = await env.cycle()
    env.set_inputs(io_refill_valid=0)
    ref.fill(overwrite_tag, overwrite_data)
    ps3 = await env.cycle()
    env.set_inputs(io_resp_ready=1)
    ps4 = await env.cycle()
    ps5 = await env.cycle()
    env.set_inputs(io_resp_ready=0)
    ps6 = await env.cycle()
    ut_check(
        "M-PIPE-FILL-SNAPSHOT",
        expected={
            "blocked_ready": 0,
            "reply_x": exp_x,
            "reply_a_saved": exp_a_saved,
            "post_valid": 0,
        },
        actual={
            "blocked_ready": ps2.request_ready,
            "reply_x": reply_tuple(ps4),
            "reply_a_saved": reply_tuple(ps5),
            "post_valid": ps6.response_valid,
        },
    )
    env.cov_sample(
        "lookup.pipeline",
        inflight_depth=2,
        pipeline_case=4,
        latency_order=2,
    )
    # Single-cycle backpressure and simultaneous recovery replacement.
    rg = 16
    rg2 = 17
    rtag_a = make_tag(0x52000, rg, byte_sel=0)
    rtag_b = make_tag(0x53000, rg2, byte_sel=1)
    rdata_a = 0x13579BDF2468ACE0
    rdata_b = 0xFEDCBA9876543210
    await env.fill(rtag_a, rdata_a)
    ref.fill(rtag_a, rdata_a)
    await env.fill(rtag_b, rdata_b)
    ref.fill(rtag_b, rdata_b)
    exp_ra = ref.expected_reply(0x61, rtag_a)
    exp_rb = ref.expected_reply(0x62, rtag_b)
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x61,
        io_req_bits_tag=rtag_a,
        io_resp_ready=0,
    )
    ra0 = await env.cycle()
    assert ra0.request_ready == 1
    env.set_inputs(io_req_valid=0, io_resp_ready=0)
    held_a = None
    for _ in range(12):
        s = await env.cycle()
        if s.response_valid:
            held_a = s
            break
    assert held_a is not None and held_a.response_valid == 1
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x62,
        io_req_bits_tag=rtag_b,
        io_resp_ready=1,
    )
    rec_snap = await env.cycle()
    env.set_inputs(io_req_valid=0, io_resp_ready=1)
    rep_b = None
    for _ in range(12):
        s = await env.cycle()
        if s.response_valid:
            rep_b = s
            break
    env.set_inputs(io_resp_ready=0)
    assert rep_b is not None
    ut_check(
        "M-PIPE-BACKPRESSURE",
        expected={
            "held_ready_blocked": 0,
            "held_payload": exp_ra,
            "recovery_valid": 1,
            "recovery_ready": 1,
            "replacement_payload": exp_rb,
        },
        actual={
            "held_ready_blocked": held_a.request_ready,
            "held_payload": reply_tuple(held_a),
            "recovery_valid": rec_snap.response_valid,
            "recovery_ready": rec_snap.request_ready,
            "replacement_payload": reply_tuple(rep_b),
        },
    )
    env.cov_sample(
        "lookup.pipeline",
        inflight_depth=1,
        backpressure=1,
        pipeline_case=6,
        latency_order=2,
    )

    # Fill does not block handover of an already-accepted read.
    hg = 18
    htag_x = make_tag(0x54000, hg, byte_sel=2)
    hdata_x = 0x0F1E2D3C4B5A6978
    htag_y = make_tag(0x54100, 19, byte_sel=0)
    hdata_y = 0x8899AABBCCDDEEFF
    await env.fill(htag_x, hdata_x)
    ref.fill(htag_x, hdata_x)
    exp_hx = ref.expected_reply(0x63, htag_x)
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x63,
        io_req_bits_tag=htag_x,
        io_resp_ready=0,
    )
    h0 = await env.cycle()
    assert h0.request_ready == 1
    env.set_inputs(io_req_valid=0, io_resp_ready=0)
    h1 = await env.cycle()
    env.set_inputs(
        io_refill_valid=1,
        io_refill_bits_tag=htag_y,
        io_refill_bits_data=hdata_y,
        io_resp_ready=1,
    )
    h2 = await env.cycle()
    env.set_inputs(io_refill_valid=0, io_resp_ready=0)
    ref.fill(htag_y, hdata_y)
    ut_check(
        "M-PIPE-FILL-SNAPSHOT",
        expected={"handover_valid": 1, "handover_payload": exp_hx},
        actual={
            "handover_valid": h2.response_valid,
            "handover_payload": reply_tuple(h2),
        },
    )
    env.cov_sample(
        "lookup.pipeline",
        inflight_depth=1,
        pipeline_case=3,
        latency_order=1,
    )
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.scenario("S-CANCEL-RESET")
async def test_scenario_cancel_reset(uca_bitmapcache_env, ut_check):
    """Async reset clears slots/bcv, keeps array/ready, and first query misses."""
    env = uca_bitmapcache_env
    await env.reset()
    env.cov_sample("cancel.reset", reset_context=0)
    ref = RefCache()
    group = 16
    await fill_group_full(env, ref, group, 0x60000, 0x0707070707070707)
    tag0 = make_tag(0x60000, group, byte_sel=1)
    # Two back-to-back queries so both slots hold valid state.
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x41,
        io_req_bits_tag=tag0,
        io_resp_ready=0,
    )
    r0 = await env.cycle()
    assert r0.request_ready == 1
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x42,
        io_req_bits_tag=tag0,
    )
    r1 = await env.cycle()
    assert r1.request_ready == 1
    env.set_inputs(io_req_valid=0, io_resp_ready=0)
    r2 = await env.cycle()
    assert r2.response_valid == 1
    env.set_inputs(reset=1)
    reset_snap = await env.cycle()
    env.set_inputs(reset=0)
    ref.reset()
    ut_check(
        "M-CR-CLEAR",
        expected=(0, 1),
        actual=(reset_snap.response_valid, reset_snap.request_ready),
    )
    miss_reply = await query_once(env, 0x43, tag0)
    ut_check(
        "M-CR-CLEAR",
        expected=ref.expected_reply(0x43, tag0),
        actual=reply_tuple(miss_reply),
    )
    words = await read_slices(env, group)
    ut_check(
        "M-CR-CLEAR",
        expected=[ref.expected_bist_word(group, i) for i in range(4)],
        actual=words,
    )
    env.cov_sample("cancel.reset", reset_context=2, reset_clear=0)
    # After reset the next fill allocates way 0 of a full-before-reset group.
    fill_group = 17
    await env.reset()
    ref.reset()
    await fill_group_full(env, ref, fill_group, 0x61000, 0x0808080808080808)
    await env.reset()
    ref.reset()
    new_tag = make_tag(0x61010, fill_group)
    await env.fill(new_tag, 0x9090909090909090)
    ref.fill(new_tag, 0x9090909090909090)
    words_after = await read_slices(env, fill_group)
    ut_check(
        "M-CR-CLEAR",
        expected=[ref.expected_bist_word(fill_group, i) for i in range(4)],
        actual=words_after,
    )
    env.cov_sample("cancel.reset", reset_context=3, reset_clear=2)

    # --- M-CR-ACCEPT: handshake during reset ignored; first no-fill edge accepts ---
    await env.reset()
    ref.reset()
    group2 = 18
    await fill_group_full(env, ref, group2, 0x62000, 0x0A0A0A0A0A0A0A0A)
    await env.reset()
    ref.reset()
    tag_old = make_tag(0x62000, group2, byte_sel=2)
    env.set_inputs(
        reset=1,
        io_req_valid=1,
        io_req_bits_order=0x51,
        io_req_bits_tag=tag_old,
        io_resp_ready=0,
    )
    during_reset = await env.cycle()
    env.set_inputs(reset=0, io_req_valid=0)
    after_reset_valid = []
    for _ in range(3):
        snap = await env.cycle()
        after_reset_valid.append(snap.response_valid)
    # First no-fill edge after reset accepts a new query immediately.
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x52,
        io_req_bits_tag=tag_old,
        io_resp_ready=0,
    )
    first_edge = await env.cycle()
    assert first_edge.request_ready == 1
    env.set_inputs(io_req_valid=0, io_resp_ready=1)
    first_reply = None
    for _ in range(12):
        snap = await env.cycle()
        if snap.response_valid:
            first_reply = snap
            break
    assert first_reply is not None
    env.set_inputs(io_resp_ready=0)
    ut_check(
        "M-CR-ACCEPT",
        expected={
            "during_reset_ready": 1,
            "after_reset_valid": [0, 0, 0],
            "first_edge_ready": 1,
            "first_reply": ref.expected_reply(0x52, tag_old),
        },
        actual={
            "during_reset_ready": during_reset.request_ready,
            "after_reset_valid": after_reset_valid,
            "first_edge_ready": first_edge.request_ready,
            "first_reply": reply_tuple(first_reply),
        },
    )
    env.cov_sample("cancel.reset", post_reset=0)
    env.cov_sample(
        "cancel.reset",
        reset_clear=5,
        post_reset=2,
    )

    # Query in flight when reset asserts: no read or reply survives.
    await env.reset()
    ref.reset()
    gq = 19
    await fill_group_full(env, ref, gq, 0x63000, 0x0B0B0B0B0B0B0B0B)
    qtag = make_tag(0x63000, gq, byte_sel=1)
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x61,
        io_req_bits_tag=qtag,
        io_resp_ready=0,
    )
    q_acc = await env.cycle()
    assert q_acc.request_ready == 1
    env.set_inputs(io_req_valid=0, reset=1)
    q_reset = await env.cycle()
    env.set_inputs(reset=0, io_resp_ready=1)
    ref.reset()
    stray = []
    for _ in range(3):
        s = await env.cycle()
        stray.append(s.response_valid)
    env.set_inputs(io_resp_ready=0)
    ut_check(
        "M-CR-CLEAR",
        expected={"reset_resp_valid": 0, "stray": [0, 0, 0]},
        actual={"reset_resp_valid": q_reset.response_valid, "stray": stray},
    )
    env.cov_sample("cancel.reset", reset_context=1, reset_clear=1)

    # Non-zero tree before reset is cleared with the valid bits.
    await env.reset()
    ref.reset()
    tg = 20
    await fill_group_full(env, ref, tg, 0x64000, 0x0C0C0C0C0C0C0C0C)
    extra_tag = make_tag(0x64010, tg)
    await env.fill(extra_tag, 0x0D1D2D3D4D5D6D7D)
    ref.fill(extra_tag, 0x0D1D2D3D4D5D6D7D)
    await env.reset()
    ref.reset()
    miss_t = make_tag(0x64010, tg, byte_sel=0)
    tmiss = await query_once(env, 0x62, miss_t)
    ut_check(
        "M-CR-CLEAR",
        expected=ref.expected_reply(0x62, miss_t),
        actual=reply_tuple(tmiss),
    )
    env.cov_sample("cancel.reset", reset_clear=3)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0
