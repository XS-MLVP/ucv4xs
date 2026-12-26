"""Batch-1 slice packing/hold/desync and same-edge priority scenario tests."""

import pytest

from suites.memblock.mmu.testbenches.bitmapcache.env.ucagent.refmodel import (
    RefCache,
    bist_inputs,
    bist_read_raw,
    bist_write_raw,
    fill_group_full,
    make_tag,
    query_once,
    read_slices,
)


@pytest.mark.scenario("S-FILL-SLICE")
async def test_scenario_fill_slice(uca_bitmapcache_env, ut_check):
    """Slice packing, live hold write blocking and metadata/physical desync."""
    env = uca_bitmapcache_env
    await env.reset()
    ref = RefCache()
    group = 22
    await fill_group_full(env, ref, group, 0x80000, 0x0F1E2D3C4B5A6978)
    words = await read_slices(env, group)
    ut_check(
        "M-FS-PACK",
        expected=[ref.expected_bist_word(group, i) for i in range(4)],
        actual=words,
    )
    for slice_idx in range(4):
        env.cov_sample(
            "fill.slice",
            slice_index=slice_idx,
            slice_pack=0 if slice_idx % 2 == 0 else 1,
        )
    replies_expected = []
    replies_actual = []
    for lane in range(4):
        tag = make_tag(0x80000 + lane, group, byte_sel=3)
        snap = await query_once(env, 0x90 + lane, tag)
        replies_expected.append(ref.expected_reply(0x90 + lane, tag))
        replies_actual.append(
            (snap.reply.hit, snap.reply.cfs, snap.reply.order)
        )
    ut_check("M-FS-PACK", expected=replies_expected, actual=replies_actual)

    # --- M-FS-HOLD: hold blocks writes live, not reads ---
    hold_group = 23
    await fill_group_full(env, ref, hold_group, 0x81000, 0x0123456789ABCDEF)
    base_expected = [ref.expected_bist_word(hold_group, i) for i in range(4)]
    raw_new0 = (0x2AAAAAAAAAA << 45) | 0x15555555555
    raw_new1 = (0x2BBBBBBBBBB << 45) | 0x16666666666
    env.set_inputs(
        sigFromSrams_bore_ram_hold=1,
        sigFromSrams_bore_1_ram_hold=1,
    )
    await bist_write_raw(env, 0x28, hold_group, raw_new0, be=3, cg=1)
    await bist_write_raw(env, 0x29, hold_group, raw_new1, be=3, cg=1)
    _, held0 = await bist_read_raw(env, 0x28, hold_group)
    _, held1 = await bist_read_raw(env, 0x29, hold_group)
    hold_query_tag = make_tag(0x81000, hold_group, byte_sel=2)
    hold_query = await query_once(env, 0x95, hold_query_tag)
    ut_check(
        "M-FS-HOLD",
        expected=ref.expected_reply(0x95, hold_query_tag),
        actual=(
            hold_query.reply.hit,
            hold_query.reply.cfs,
            hold_query.reply.order,
        ),
    )
    env.cov_sample("fill.slice", hold_effect=2)
    env.set_inputs(sigFromSrams_bore_ram_hold=0, sigFromSrams_bore_1_ram_hold=0)
    await bist_write_raw(env, 0x28, hold_group, raw_new0, be=3, cg=1)
    await bist_write_raw(env, 0x29, hold_group, raw_new1, be=3, cg=1)
    _, post0 = await bist_read_raw(env, 0x28, hold_group)
    _, post1 = await bist_read_raw(env, 0x29, hold_group)
    ut_check(
        "M-FS-HOLD",
        expected={
            "blocked": [base_expected[0], base_expected[1]],
            "enabled": [raw_new0, raw_new1],
        },
        actual={
            "blocked": [held0.bore_outdata, held1.bore_outdata],
            "enabled": [post0.bore_outdata, post1.bore_outdata],
        },
    )
    env.cov_sample("fill.slice", hold_effect=1)

    # --- M-FS-DESYNC case 1: slice hold blocks physical normal write ---
    await env.reset()
    ref = RefCache()
    des_group = 24
    await fill_group_full(env, ref, des_group, 0x90000, 0x0A0B0C0D0E0F1011)
    baseline = [ref.expected_bist_word(des_group, i) for i in range(4)]
    env.set_inputs(
        sigFromSrams_bore_ram_hold=1,
        sigFromSrams_bore_1_ram_hold=1,
    )
    tag_new = make_tag(0x90010, des_group)
    data_new = 0x1F2E3D4C5B6A7988
    await env.fill(tag_new, data_new)
    ref.fill_blocked(tag_new, data_new)
    env.set_inputs(sigFromSrams_bore_ram_hold=0, sigFromSrams_bore_1_ram_hold=0)
    words_after_hold = await read_slices(env, des_group)
    q_new_tag = make_tag(0x90010, des_group, byte_sel=0)
    q_old_tag = make_tag(0x90000, des_group, byte_sel=0)
    q_new = await query_once(env, 0xB1, q_new_tag)
    q_old = await query_once(env, 0xB2, q_old_tag)

    # --- M-FS-DESYNC case 2: test takeover ack suppresses physical normal write ---
    await env.reset()
    ref2 = RefCache()
    tk_group = 25
    await fill_group_full(env, ref2, tk_group, 0xA0000, 0x0C0D0E0F10111213)
    tk_baseline = [ref2.expected_bist_word(tk_group, i) for i in range(4)]
    env.set_inputs(
        cg_bore_cgen=0,
        **bist_inputs(array=0x28, req=1, readen=1, addr_rd=0),
    )
    await env.cycle()
    tk_tag = make_tag(0xA0010, tk_group)
    tk_data = 0x2E3D4C5B6A798807
    env.set_inputs(
        cg_bore_cgen=1,
        io_refill_valid=1,
        io_refill_bits_tag=tk_tag,
        io_refill_bits_data=tk_data,
        **bist_inputs(array=0x28, req=0, readen=0, addr_rd=0),
    )
    await env.cycle()
    env.set_inputs(cg_bore_cgen=0, io_refill_valid=0, **bist_inputs())
    await env.cycle()
    ref2.fill_blocked(tk_tag, tk_data)
    words_after_takeover = await read_slices(env, tk_group)
    q_tk_new_tag = make_tag(0xA0010, tk_group, byte_sel=0)
    q_tk_old_tag = make_tag(0xA0000, tk_group, byte_sel=0)
    q_tk_new = await query_once(env, 0xB3, q_tk_new_tag)
    q_tk_old = await query_once(env, 0xB4, q_tk_old_tag)

    ut_check(
        "M-FS-DESYNC",
        expected={
            "hold_words": baseline,
            "takeover_words": tk_baseline,
            "hold_new_reply": ref.expected_reply(0xB1, q_new_tag),
            "hold_old_reply": ref.expected_reply(0xB2, q_old_tag),
            "takeover_new_reply": ref2.expected_reply(0xB3, q_tk_new_tag),
            "takeover_old_reply": ref2.expected_reply(0xB4, q_tk_old_tag),
        },
        actual={
            "hold_words": words_after_hold,
            "takeover_words": words_after_takeover,
            "hold_new_reply": (
                q_new.reply.hit,
                q_new.reply.cfs,
                q_new.reply.order,
            ),
            "hold_old_reply": (
                q_old.reply.hit,
                q_old.reply.cfs,
                q_old.reply.order,
            ),
            "takeover_new_reply": (
                q_tk_new.reply.hit,
                q_tk_new.reply.cfs,
                q_tk_new.reply.order,
            ),
            "takeover_old_reply": (
                q_tk_old.reply.hit,
                q_tk_old.reply.cfs,
                q_tk_old.reply.order,
            ),
        },
    )
    env.cov_sample("fill.slice", hold_effect=0, desync=1)
    env.cov_sample("fill.slice", desync=0)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.scenario("S-FILL-PRIORITY")
async def test_scenario_fill_priority(uca_bitmapcache_env, ut_check):
    """Same-edge BCLEAR+fill, flush+hit update and fill+query priorities."""
    env = uca_bitmapcache_env
    await env.reset()
    ref = RefCache()
    group = 26
    await fill_group_full(env, ref, group, 0xB0000, 0x0B0B0B0B0B0B0B0B)
    g2 = 27
    await fill_group_full(env, ref, g2, 0xB1000, 0x1B1B1B1B1B1B1B1B)

    # --- M-FP-BCLEAR: BCLEAR wins bcv but physical write/tree still apply ---
    tag_new = make_tag(0xB0010, group)
    data_new = 0x2C2C2C2C2C2C2C2C
    env.set_inputs(
        io_csr_mbmc_BCLEAR=1,
        io_refill_valid=1,
        io_refill_bits_tag=tag_new,
        io_refill_bits_data=data_new,
    )
    await env.cycle()
    env.set_inputs(io_csr_mbmc_BCLEAR=0, io_refill_valid=0)
    ref.bclear_fill(tag_new, data_new)
    bclear_expected = []
    bclear_actual = []
    for order, tag in (
        (0xC1, make_tag(0xB0010, group, byte_sel=0)),
        (0xC2, make_tag(0xB0000, group, byte_sel=0)),
        (0xC3, make_tag(0xB1000, g2, byte_sel=0)),
    ):
        snap = await query_once(env, order, tag)
        bclear_expected.append(ref.expected_reply(order, tag))
        bclear_actual.append(
            (snap.reply.hit, snap.reply.cfs, snap.reply.order)
        )
    words_bclear = await read_slices(env, group)
    ut_check(
        "M-FP-BCLEAR",
        expected={
            "queries": bclear_expected,
            "words": [ref.expected_bist_word(group, i) for i in range(4)],
        },
        actual={"queries": bclear_actual, "words": words_bclear},
    )
    env.cov_sample(
        "fill.priority",
        race_kind=0,
        bclear_fill_effect=0,
    )
    env.cov_sample("cancel.bclear", bclear_effect=6)
    # Second clear+fill on a full group: physical write is preserved.
    g3 = 30
    await fill_group_full(env, ref, g3, 0xB2000, 0x3D3D3D3D3D3D3D3D)
    tag3 = make_tag(0xB2010, g3)
    data3 = 0x4E4E4E4E4E4E4E4E
    env.set_inputs(
        io_csr_mbmc_BCLEAR=1,
        io_refill_valid=1,
        io_refill_bits_tag=tag3,
        io_refill_bits_data=data3,
    )
    await env.cycle()
    env.set_inputs(io_csr_mbmc_BCLEAR=0, io_refill_valid=0)
    ref.bclear_fill(tag3, data3)
    words3 = await read_slices(env, g3)
    ut_check(
        "M-FP-BCLEAR",
        expected=[ref.expected_bist_word(g3, i) for i in range(4)],
        actual=words3,
    )
    env.cov_sample(
        "fill.priority",
        race_kind=0,
        bclear_fill_effect=1,
    )
    # Third clear+fill observes the tree-update side of the same-edge fill.
    g4 = 31
    await fill_group_full(env, ref, g4, 0xB3000, 0x5F5F5F5F5F5F5F5F)
    tag4 = make_tag(0xB3010, g4)
    data4 = 0x6A6A6A6A6A6A6A6A
    env.set_inputs(
        io_csr_mbmc_BCLEAR=1,
        io_refill_valid=1,
        io_refill_bits_tag=tag4,
        io_refill_bits_data=data4,
    )
    await env.cycle()
    env.set_inputs(io_csr_mbmc_BCLEAR=0, io_refill_valid=0)
    ref.bclear_fill(tag4, data4)
    words4 = await read_slices(env, g4)
    ut_check(
        "M-FP-BCLEAR",
        expected=[ref.expected_bist_word(g4, i) for i in range(4)],
        actual=words4,
    )
    env.cov_sample(
        "fill.priority",
        race_kind=0,
        bclear_fill_effect=2,
    )

    # --- M-FP-FLUSH: flush does not mask the tree update due on that edge ---
    await env.reset()
    ref = RefCache()
    fg = 28
    await fill_group_full(env, ref, fg, 0xC0000, 0x0D0D0D0D0D0D0D0D)
    hit_tag = make_tag(0xC0000, fg)
    snap = await query_once(env, 0xC4, hit_tag)
    assert snap.reply.hit == 1
    env.set_inputs(io_sfence_valid=1)
    await env.cycle()
    env.set_inputs(io_sfence_valid=0)
    ref.hit_update(fg, 0)
    fill_after = make_tag(0xC0010, fg)
    await env.fill(fill_after, 0x3E3E3E3E3E3E3E3E)
    ref.fill(fill_after, 0x3E3E3E3E3E3E3E3E)
    ut_check(
        "M-FP-FLUSH",
        expected=[ref.expected_bist_word(fg, i) for i in range(4)],
        actual=await read_slices(env, fg),
    )
    env.cov_sample(
        "fill.priority",
        race_kind=1,
        flush_effect=0,
    )

    # --- M-FP-FILL-STALL: fill blocks new query but not existing read handover ---
    await env.reset()
    ref = RefCache()
    sg = 29
    tag_a = make_tag(0xD0000, sg, byte_sel=1)
    data_a = 0x0E0F101112131415
    await env.fill(tag_a, data_a)
    ref.fill(tag_a, data_a)
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0xD1,
        io_req_bits_tag=tag_a,
        io_resp_ready=0,
    )
    s_acc = await env.cycle()
    assert s_acc.request_ready == 1
    tag_b = make_tag(0xD1000, 30)
    data_b = 0x4F4F4F4F4F4F4F4F
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0xD2,
        io_req_bits_tag=tag_b,
        io_refill_valid=1,
        io_refill_bits_tag=tag_b,
        io_refill_bits_data=data_b,
    )
    s_stall = await env.cycle()
    env.set_inputs(io_req_valid=0, io_refill_valid=0, io_resp_ready=1)
    ref.fill(tag_b, data_b)
    s_reply_a = await env.cycle()
    assert s_reply_a.response_valid == 1
    env.set_inputs(io_resp_ready=0)
    reply_b = await query_once(env, 0xD3, make_tag(0xD1000, 30, byte_sel=0))
    ut_check(
        "M-FP-FILL-STALL",
        expected={
            "ready_during_fill": 0,
            "reply_a": ref.expected_reply(0xD1, tag_a),
            "reply_fill": ref.expected_reply(
                0xD3, make_tag(0xD1000, 30, byte_sel=0)
            ),
        },
        actual={
            "ready_during_fill": s_stall.request_ready,
            "reply_a": (
                s_reply_a.reply.hit,
                s_reply_a.reply.cfs,
                s_reply_a.reply.order,
            ),
            "reply_fill": (
                reply_b.reply.hit,
                reply_b.reply.cfs,
                reply_b.reply.order,
            ),
        },
    )
    env.cov_sample(
        "fill.priority",
        race_kind=2,
        fill_query_effect=0,
    )
    # Fill active while an already-accepted read hands over its reply.
    await env.reset()
    ref = RefCache()
    hg = 30
    htag = make_tag(0xD2000, hg, byte_sel=2)
    hdata = 0x13579BDF2468ACE0
    await env.fill(htag, hdata)
    ref.fill(htag, hdata)
    hfill_tag = make_tag(0xD3000, 31, byte_sel=0)
    hfill_data = 0x2468ACE013579BDF
    exp_hand = ref.expected_reply(0xD4, htag)
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0xD4,
        io_req_bits_tag=htag,
        io_resp_ready=0,
    )
    ha = await env.cycle()
    assert ha.request_ready == 1
    env.set_inputs(io_req_valid=0, io_resp_ready=0)
    await env.cycle()
    env.set_inputs(
        io_refill_valid=1,
        io_refill_bits_tag=hfill_tag,
        io_refill_bits_data=hfill_data,
        io_resp_ready=1,
    )
    hc = await env.cycle()
    env.set_inputs(io_refill_valid=0, io_resp_ready=0)
    ref.fill(hfill_tag, hfill_data)
    ut_check(
        "M-FP-FILL-STALL",
        expected={"handover_valid": 1, "handover_reply": exp_hand},
        actual={
            "handover_valid": hc.response_valid,
            "handover_reply": (
                hc.reply.hit,
                hc.reply.cfs,
                hc.reply.order,
            ),
        },
    )
    env.cov_sample("fill.priority", fill_query_effect=1)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0
