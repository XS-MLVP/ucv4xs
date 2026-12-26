"""Batch-1 flush and clear-table scenario tests."""

import pytest

from suites.memblock.mmu.testbenches.bitmapcache.env.ucagent.refmodel import (
    RefCache,
    fill_group_full,
    make_tag,
    query_once,
    read_slices,
)


@pytest.mark.scenario("S-CANCEL-FLUSH")
async def test_scenario_cancel_flush(uca_bitmapcache_env, ut_check):
    """Five-source flush, pre-edge handshake, same-edge entry and retention."""
    env = uca_bitmapcache_env
    await env.reset()
    ref = RefCache()
    tag_a = make_tag(0xE0000, group=2, byte_sel=1)
    data_a = 0x1122334455667788
    await env.fill(tag_a, data_a)
    ref.fill(tag_a, data_a)
    tag_b = make_tag(0xE1000, group=3, byte_sel=2)
    data_b = 0x99AABBCCDDEEFF00
    await env.fill(tag_b, data_b)
    ref.fill(tag_b, data_b)

    sources = [
        "io_sfence_valid",
        "io_csr_satp_changed",
        "io_csr_vsatp_changed",
        "io_csr_hgatp_changed",
        "io_csr_priv_virtChanged",
    ]
    # --- M-CF-SOURCE: each source alone cancels a pending query ---
    cancel_expected = []
    cancel_actual = []
    for idx, src in enumerate(sources):
        env.clear_inputs()
        env.set_inputs(
            io_req_valid=1,
            io_req_bits_order=0x60 + idx,
            io_req_bits_tag=tag_a,
            io_resp_ready=0,
        )
        s = await env.cycle()
        assert s.request_ready == 1
        env.set_inputs(io_req_valid=0, **{src: 1})
        await env.cycle()
        env.set_inputs(**{src: 0})
        valid_list = []
        for _ in range(3):
            q = await env.cycle()
            valid_list.append(q.response_valid)
        cancel_expected.append((src, [0, 0, 0]))
        cancel_actual.append((src, valid_list))
    ut_check("M-CF-SOURCE", expected=cancel_expected, actual=cancel_actual)
    for idx in range(5):
        sample = {"flush_source": idx}
        if idx == 0:
            sample.update(flush_hold=0, inflight_depth=1, flush_edge=1)
        if idx == 4:
            sample.update(flush_edge=5)
        env.cov_sample("cancel.flush", **sample)

    env.clear_inputs()
    low_reply = await query_once(env, 0x6A, tag_a)
    ut_check(
        "M-CF-SOURCE",
        expected=ref.expected_reply(0x6A, tag_a),
        actual=(
            low_reply.reply.hit,
            low_reply.reply.cfs,
            low_reply.reply.order,
        ),
    )
    env.clear_inputs()
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x6B,
        io_req_bits_tag=tag_a,
    )
    await env.cycle()
    env.set_inputs(io_req_valid=0, io_csr_satp_changed=1)
    held_valid = []
    for _ in range(2):
        q = await env.cycle()
        held_valid.append(q.response_valid)
    env.set_inputs(io_csr_satp_changed=0)
    for _ in range(2):
        q = await env.cycle()
        held_valid.append(q.response_valid)
    ut_check(
        "M-CF-SOURCE",
        expected={"held_valid": [0, 0, 0, 0]},
        actual={"held_valid": held_valid},
    )
    env.cov_sample(
        "cancel.flush",
        flush_source=1,
        flush_hold=1,
        inflight_depth=1,
    )
    # Two flush sources asserted together still cancel the accepted query.
    env.clear_inputs()
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x6C,
        io_req_bits_tag=tag_a,
        io_resp_ready=0,
    )
    m_acc = await env.cycle()
    assert m_acc.request_ready == 1
    env.set_inputs(
        io_req_valid=0,
        io_sfence_valid=1,
        io_csr_satp_changed=1,
    )
    await env.cycle()
    env.set_inputs(io_sfence_valid=0, io_csr_satp_changed=0)
    multi_valid = []
    for _ in range(3):
        q = await env.cycle()
        multi_valid.append(q.response_valid)
    ut_check(
        "M-CF-SOURCE",
        expected={"multi_source_valid": [0, 0, 0]},
        actual={"multi_source_valid": multi_valid},
    )
    env.cov_sample(
        "cancel.flush",
        flush_source=5,
        flush_hold=0,
        inflight_depth=1,
    )
    # Flush with two accepted unconsumed queries in flight.
    env.clear_inputs()
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x72,
        io_req_bits_tag=tag_a,
        io_resp_ready=0,
    )
    d0 = await env.cycle()
    assert d0.request_ready == 1
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x73,
        io_req_bits_tag=tag_a,
    )
    d1 = await env.cycle()
    assert d1.request_ready == 1
    env.set_inputs(io_req_valid=0, io_csr_satp_changed=1)
    await env.cycle()
    env.set_inputs(io_csr_satp_changed=0)
    depth2_valid = []
    for _ in range(3):
        q = await env.cycle()
        depth2_valid.append(q.response_valid)
    ut_check(
        "M-CF-EDGE",
        expected={"depth2_valid": [0, 0, 0]},
        actual={"depth2_valid": depth2_valid},
    )
    env.cov_sample("cancel.flush", inflight_depth=2)

    # --- M-CF-EDGE: pre-edge valid/ready handshake still occurs; no reply after ---
    env.clear_inputs()
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x70,
        io_req_bits_tag=tag_a,
        io_resp_ready=0,
    )
    await env.cycle()
    env.set_inputs(io_req_valid=0)
    await env.cycle()
    await env.cycle()
    env.set_inputs(io_resp_ready=1, io_sfence_valid=1)
    edge_snap = await env.cycle()
    env.set_inputs(io_resp_ready=0, io_sfence_valid=0)
    post_snap = await env.cycle()
    ut_check(
        "M-CF-EDGE",
        expected={"pre_valid": 1, "post_valid": 0},
        actual={
            "pre_valid": edge_snap.response_valid,
            "post_valid": post_snap.response_valid,
        },
    )
    env.cov_sample("cancel.flush", flush_edge=0, inflight_depth=1)
    env.clear_inputs()
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x71,
        io_req_bits_tag=tag_a,
        io_sfence_valid=1,
        io_resp_ready=0,
    )
    same_edge = await env.cycle()
    env.set_inputs(io_req_valid=0, io_sfence_valid=0)
    after_valid = []
    for _ in range(3):
        q = await env.cycle()
        after_valid.append(q.response_valid)
    ut_check(
        "M-CF-EDGE",
        expected={"same_edge_ready": 1, "after_valid": [0, 0, 0]},
        actual={"same_edge_ready": same_edge.request_ready, "after_valid": after_valid},
    )
    env.cov_sample("cancel.flush", flush_edge=2, inflight_depth=0)

    # --- M-CF-RETAIN: flush retains resident data/valid bits and does not retry ---
    env.clear_inputs()
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x80,
        io_req_bits_tag=tag_a,
    )
    await env.cycle()
    env.set_inputs(io_req_valid=0, io_sfence_valid=1)
    await env.cycle()
    env.set_inputs(io_sfence_valid=0)
    retry_valid = []
    for _ in range(2):
        q = await env.cycle()
        retry_valid.append(q.response_valid)
    reply_a = await query_once(env, 0x81, tag_a)
    reply_b = await query_once(env, 0x82, tag_b)
    ut_check(
        "M-CF-RETAIN",
        expected={
            "retry_valid": [0, 0],
            "reply_a": ref.expected_reply(0x81, tag_a),
            "reply_b": ref.expected_reply(0x82, tag_b),
        },
        actual={
            "retry_valid": retry_valid,
            "reply_a": (
                reply_a.reply.hit,
                reply_a.reply.cfs,
                reply_a.reply.order,
            ),
            "reply_b": (
                reply_b.reply.hit,
                reply_b.reply.cfs,
                reply_b.reply.order,
            ),
        },
    )
    env.cov_sample("cancel.flush", flush_edge=4)
    # A separate idle flush still retains resident entries.
    env.clear_inputs()
    env.set_inputs(io_csr_hgatp_changed=1)
    await env.cycle()
    env.set_inputs(io_csr_hgatp_changed=0)
    reply_a2 = await query_once(env, 0x83, tag_a)
    ut_check(
        "M-CF-RETAIN",
        expected=ref.expected_reply(0x83, tag_a),
        actual=(
            reply_a2.reply.hit,
            reply_a2.reply.cfs,
            reply_a2.reply.order,
        ),
    )
    env.cov_sample("cancel.flush", flush_edge=3)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.scenario("S-CANCEL-BCLEAR")
async def test_scenario_cancel_bclear(uca_bitmapcache_env, ut_check):
    """Clear-table bcv zeroing, reply retention, query snapshot and fill priority."""
    env = uca_bitmapcache_env
    await env.reset()
    ref = RefCache()

    # --- M-CB-CLEAR: BCLEAR zeroes all bcv, retains array data ---
    group = 6
    group2 = 7
    await fill_group_full(env, ref, group, 0xF2000, 0x1010101010101010)
    await fill_group_full(env, ref, group2, 0xF3000, 0x2020202020202020)
    env.set_inputs(io_csr_mbmc_BCLEAR=1)
    await env.cycle()
    env.set_inputs(io_csr_mbmc_BCLEAR=0)
    ref.bclear()
    clear_expected = []
    clear_actual = []
    for order, tag in (
        (0xC0, make_tag(0xF2000, group, byte_sel=0)),
        (0xC1, make_tag(0xF3000, group2, byte_sel=0)),
    ):
        snap = await query_once(env, order, tag)
        clear_expected.append(ref.expected_reply(order, tag))
        clear_actual.append(
            (snap.reply.hit, snap.reply.cfs, snap.reply.order)
        )
    words_clear = await read_slices(env, group)
    ut_check(
        "M-CB-CLEAR",
        expected={
            "queries": clear_expected,
            "words": [ref.expected_bist_word(group, i) for i in range(4)],
        },
        actual={"queries": clear_actual, "words": words_clear},
    )
    env.cov_sample("cancel.bclear", bclear_effect=0)

    # --- M-CB-REPLY: BCLEAR does not drop an in-flight reply ---
    await env.reset()
    ref = RefCache()
    rg = 8
    await fill_group_full(env, ref, rg, 0xF4000, 0x3030303030303030)
    tag_r = make_tag(0xF4000, rg, byte_sel=2)
    expected_reply_r = ref.expected_reply(0x90, tag_r)
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x90,
        io_req_bits_tag=tag_r,
        io_resp_ready=0,
    )
    await env.cycle()
    env.set_inputs(io_req_valid=0)
    await env.cycle()
    presented = await env.cycle()
    assert presented.response_valid == 1
    env.set_inputs(io_csr_mbmc_BCLEAR=1)
    await env.cycle()
    env.set_inputs(io_csr_mbmc_BCLEAR=0)
    ref.bclear()
    after_clear = await env.cycle()
    env.set_inputs(io_resp_ready=1)
    consumed = await env.cycle()
    env.set_inputs(io_resp_ready=0)
    ut_check(
        "M-CB-REPLY",
        expected={
            "valid_after_clear": 1,
            "payload_after_clear": expected_reply_r,
            "consumed_payload": expected_reply_r,
        },
        actual={
            "valid_after_clear": after_clear.response_valid,
            "payload_after_clear": (
                after_clear.reply.hit,
                after_clear.reply.cfs,
                after_clear.reply.order,
            ),
            "consumed_payload": (
                consumed.reply.hit,
                consumed.reply.cfs,
                consumed.reply.order,
            ),
        },
    )
    env.cov_sample("cancel.bclear", bclear_effect=2)

    # --- M-CB-QUERY-SNAP: same-edge query samples old valid bits ---
    await env.reset()
    ref = RefCache()
    sg = 9
    await fill_group_full(env, ref, sg, 0xF5000, 0x4040404040404040)
    tag_s = make_tag(0xF5000, sg, byte_sel=1)
    expected_snap_a = ref.expected_reply(0xA0, tag_s)
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0xA0,
        io_req_bits_tag=tag_s,
        io_csr_mbmc_BCLEAR=1,
        io_resp_ready=0,
    )
    s_acc = await env.cycle()
    assert s_acc.request_ready == 1
    env.set_inputs(io_req_valid=0, io_csr_mbmc_BCLEAR=0, io_resp_ready=1)
    ref.bclear()
    reply_a = None
    for _ in range(12):
        snap = await env.cycle()
        if snap.response_valid:
            reply_a = snap
            break
    assert reply_a is not None
    env.set_inputs(io_resp_ready=0)
    reply_b = await query_once(env, 0xA1, tag_s)
    ut_check(
        "M-CB-QUERY-SNAP",
        expected={
            "same_edge_reply": expected_snap_a,
            "later_reply": ref.expected_reply(0xA1, tag_s),
        },
        actual={
            "same_edge_reply": (
                reply_a.reply.hit,
                reply_a.reply.cfs,
                reply_a.reply.order,
            ),
            "later_reply": (
                reply_b.reply.hit,
                reply_b.reply.cfs,
                reply_b.reply.order,
            ),
        },
    )
    env.cov_sample("cancel.bclear", bclear_effect=3)

    # A separate clear after a hit: later queries see the cleared state.
    await env.reset()
    ref = RefCache()
    lg = 11
    await fill_group_full(env, ref, lg, 0xF7000, 0x7172737475767778)
    ltag = make_tag(0xF7000, lg, byte_sel=0)
    lhit = await query_once(env, 0xA2, ltag)
    ut_check(
        "M-CB-CLEAR",
        expected=ref.expected_reply(0xA2, ltag),
        actual=(
            lhit.reply.hit,
            lhit.reply.cfs,
            lhit.reply.order,
        ),
    )
    env.set_inputs(io_csr_mbmc_BCLEAR=1)
    await env.cycle()
    env.set_inputs(io_csr_mbmc_BCLEAR=0)
    ref.bclear()
    lmiss = await query_once(env, 0xA3, ltag)
    ut_check(
        "M-CB-CLEAR",
        expected=ref.expected_reply(0xA3, ltag),
        actual=(
            lmiss.reply.hit,
            lmiss.reply.cfs,
            lmiss.reply.order,
        ),
    )
    env.cov_sample("cancel.bclear", bclear_effect=4)

    # Clear after a nonzero tree: valid bits clear while resident data stays.
    await env.reset()
    ref = RefCache()
    tg = 12
    await fill_group_full(env, ref, tg, 0xF8000, 0x8182838485868788)
    t_extra = make_tag(0xF8010, tg)
    t_extra_data = 0x9192939495969798
    await env.fill(t_extra, t_extra_data)
    ref.fill(t_extra, t_extra_data)
    env.set_inputs(io_csr_mbmc_BCLEAR=1)
    await env.cycle()
    env.set_inputs(io_csr_mbmc_BCLEAR=0)
    ref.bclear()
    t_miss = await query_once(env, 0xA4, make_tag(0xF8010, tg, byte_sel=0))
    ut_check(
        "M-CB-CLEAR",
        expected=ref.expected_reply(0xA4, make_tag(0xF8010, tg, byte_sel=0)),
        actual=(
            t_miss.reply.hit,
            t_miss.reply.cfs,
            t_miss.reply.order,
        ),
    )
    env.cov_sample("cancel.bclear", bclear_effect=1)

    # --- M-CB-FILL: same-edge BCLEAR+fill: clear wins bcv, write still happens ---
    await env.reset()
    ref = RefCache()
    fg = 10
    await fill_group_full(env, ref, fg, 0xF6000, 0x5050505050505050)
    tag_fill = make_tag(0xF6010, fg)
    data_fill = 0x6060606060606060
    env.set_inputs(
        io_csr_mbmc_BCLEAR=1,
        io_refill_valid=1,
        io_refill_bits_tag=tag_fill,
        io_refill_bits_data=data_fill,
    )
    await env.cycle()
    env.set_inputs(io_csr_mbmc_BCLEAR=0, io_refill_valid=0)
    ref.bclear_fill(tag_fill, data_fill)
    fill_expected = []
    fill_actual = []
    for order, tag in (
        (0xB0, make_tag(0xF6010, fg, byte_sel=0)),
        (0xB1, make_tag(0xF6000, fg, byte_sel=0)),
    ):
        snap = await query_once(env, order, tag)
        fill_expected.append(ref.expected_reply(order, tag))
        fill_actual.append(
            (snap.reply.hit, snap.reply.cfs, snap.reply.order)
        )
    words_fill = await read_slices(env, fg)
    ut_check(
        "M-CB-FILL",
        expected={
            "queries": fill_expected,
            "words": [ref.expected_bist_word(fg, i) for i in range(4)],
        },
        actual={"queries": fill_actual, "words": words_fill},
    )
    env.cov_sample("cancel.bclear", bclear_effect=5)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0
