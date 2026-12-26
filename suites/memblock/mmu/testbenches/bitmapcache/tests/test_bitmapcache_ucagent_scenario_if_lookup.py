"""Batch-1 interface and lookup scenario tests (real DUT, independent oracle)."""

import pytest

from suites.memblock.mmu.testbenches.bitmapcache.env.ucagent.refmodel import (
    RefCache,
    bist_inputs,
    bist_read_raw,
    bist_write_raw,
    fill_group_full,
    make_tag,
    query_once,
)


async def read_slices(env, group):
    """Read back the four raw 90-bit slice words at cache group ``group``."""
    words = []
    for array_id in (0x28, 0x29, 0x2A, 0x2B):
        _, snap = await bist_read_raw(env, array_id, group)
        words.append(snap.bore_outdata)
    return words


@pytest.mark.scenario("S-IF-CLOCK-RESET")
async def test_scenario_if_clock_reset(uca_bitmapcache_env, ut_check):
    """Reset clears slots/bcv, retains array and ready; gate sources; inert DFT."""
    env = uca_bitmapcache_env
    ref = RefCache()
    await env.reset(hold_cycles=2, release_cycles=1)
    group = 4
    tags = [make_tag(0x100 + i, group, byte_sel=1) for i in range(4)]
    datas = [0x1122334455667788 + i for i in range(4)]
    for tag, data in zip(tags, datas):
        await env.fill(tag, data)
        ref.fill(tag, data)

    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x21,
        io_req_bits_tag=tags[0],
        io_resp_ready=0,
    )
    for _ in range(12):
        snap = await env.cycle()
        if snap.request_ready:
            break
    env.set_inputs(io_req_valid=0)
    presented = None
    for _ in range(12):
        snap = await env.cycle()
        if snap.response_valid:
            presented = snap
            break
    assert presented is not None and presented.response_valid == 1

    env.set_inputs(reset=1)
    reset_snap = await env.cycle()
    ut_check(
        "M-IF-ASYNC-RESET",
        expected=(0, 1),
        actual=(reset_snap.response_valid, reset_snap.request_ready),
    )
    env.set_inputs(reset=0)
    ref.reset()

    reply = await query_once(env, 0x22, tags[0])
    ut_check(
        "M-IF-ASYNC-RESET",
        expected=ref.expected_reply(0x22, tags[0]),
        actual=(
            reply.reply.hit,
            reply.reply.cfs,
            reply.reply.order,
        ),
    )
    words = await read_slices(env, group)
    ut_check(
        "M-IF-ASYNC-RESET",
        expected=[ref.expected_bist_word(group, i) for i in range(4)],
        actual=words,
    )
    env.cov_sample(
        "cancel.reset",
        reset_context=2,
        reset_clear=4,
        post_reset=1,
    )

    # --- M-IF-GATE-LATCH: normal read, fill, test request, cg_bore_cgen ---
    await env.reset()
    ref = RefCache()
    tag_a = make_tag(0x111, group=5, byte_sel=2)
    data_a = 0x0807060504030201
    await env.fill(tag_a, data_a)
    ref.fill(tag_a, data_a)
    normal_read = await query_once(env, 0x31, tag_a)
    normal_read_obs = (
        normal_read.reply.hit,
        normal_read.reply.cfs,
        normal_read.reply.order,
    )
    tag_b = make_tag(0x222, group=6, byte_sel=3)
    data_b = 0x1122334455667788
    await env.fill(tag_b, data_b)
    ref.fill(tag_b, data_b)
    fill_read = await query_once(env, 0x32, tag_b)
    fill_read_obs = (
        fill_read.reply.hit,
        fill_read.reply.cfs,
        fill_read.reply.order,
    )

    row = 30
    req_word = (0x123456789AB << 45) | 0x0FEDCBA9876
    env.set_inputs(
        cg_bore_cgen=0,
        **bist_inputs(
            array=0x28,
            req=1,
            writeen=1,
            be=3,
            addr_rd=row,
            indata=req_word,
        ),
    )
    await env.cycle()
    await env.cycle()
    env.set_inputs(**bist_inputs())
    _, req_readback = await bist_read_raw(env, 0x28, row)

    old_word = (0x11111111111 << 45) | 0x02222222222
    new_word = (0x33333333333 << 45) | 0x04444444444
    await bist_write_raw(env, 0x28, row, old_word, be=3, cg=1)
    env.set_inputs(
        cg_bore_cgen=0,
        **bist_inputs(
            array=0x28, req=1, writeen=1, be=3, addr_rd=row, indata=new_word
        ),
    )
    await env.cycle()
    env.set_inputs(
        **bist_inputs(
            array=0x28, req=0, writeen=0, be=3, addr_rd=row, indata=new_word
        )
    )
    await env.cycle()
    env.set_inputs(**bist_inputs())
    await env.cycle()
    _, blocked_readback = await bist_read_raw(env, 0x28, row)

    env.set_inputs(
        cg_bore_cgen=0,
        **bist_inputs(
            array=0x28, req=1, writeen=1, be=3, addr_rd=row, indata=new_word
        ),
    )
    await env.cycle()
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(
            array=0x28, req=0, writeen=0, be=3, addr_rd=row, indata=new_word
        ),
    )
    await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    await env.cycle()
    _, enabled_readback = await bist_read_raw(env, 0x28, row)

    ut_check(
        "M-IF-GATE-LATCH",
        expected={
            "normal_read": ref.expected_reply(0x31, tag_a),
            "fill_source": ref.expected_reply(0x32, tag_b),
            "test_req_write": req_word,
            "cg_blocked": old_word,
            "cg_enabled": new_word,
        },
        actual={
            "normal_read": normal_read_obs,
            "fill_source": fill_read_obs,
            "test_req_write": req_readback.bore_outdata,
            "cg_blocked": blocked_readback.bore_outdata,
            "cg_enabled": enabled_readback.bore_outdata,
        },
    )
    env.cov_sample("if.clock_reset", clock_phase=0, gate_source_mask=1)
    env.cov_sample("if.clock_reset", clock_phase=1, gate_source_mask=2)
    env.cov_sample("if.clock_reset", clock_phase=1, gate_source_mask=4)
    env.cov_sample("if.clock_reset", clock_phase=1, gate_source_mask=8)

    # --- M-IF-DFT-INERT: inert DFT bits do not alter data/clock; hold blocks write ---
    await env.reset()
    ref = RefCache()
    tag_x = make_tag(0x333, group=7, byte_sel=1)
    data_x = 0x0102030405060708
    tag_y = make_tag(0x444, group=8, byte_sel=4)
    data_y = 0x8877665544332211
    await env.fill(tag_x, data_x)
    ref.fill(tag_x, data_x)
    reply_x0 = await query_once(env, 0x41, tag_x)
    x0_obs = (
        reply_x0.reply.hit,
        reply_x0.reply.cfs,
        reply_x0.reply.order,
    )
    inert = {}
    for slice_idx in range(4):
        prefix = (
            "sigFromSrams_bore"
            if slice_idx == 0
            else f"sigFromSrams_bore_{slice_idx}"
        )
        inert[f"{prefix}_ram_bypass"] = 1
        inert[f"{prefix}_ram_bp_clken"] = 1
        inert[f"{prefix}_ram_aux_clk"] = 1
        inert[f"{prefix}_ram_aux_ckbp"] = 1
        inert[f"{prefix}_ram_mcp_hold"] = 1
        inert[f"{prefix}_cgen"] = 1
    env.set_inputs(**inert)
    await env.fill(tag_y, data_y)
    ref.fill(tag_y, data_y)
    reply_y = await query_once(env, 0x42, tag_y)
    y_obs = (
        reply_y.reply.hit,
        reply_y.reply.cfs,
        reply_y.reply.order,
    )
    reply_x1 = await query_once(env, 0x43, tag_x)
    x1_obs = (
        reply_x1.reply.hit,
        reply_x1.reply.cfs,
        reply_x1.reply.order,
    )
    env.clear_inputs()

    hold_group = 9
    await fill_group_full(env, ref, hold_group, 0x555, 0x123456789ABCDEF0)
    baseline_expected = [ref.expected_bist_word(hold_group, i) for i in range(4)]
    raw_new = (0x2AAAAAAAAAA << 45) | 0x15555555555
    env.set_inputs(
        sigFromSrams_bore_ram_hold=1,
        sigFromSrams_bore_1_ram_hold=1,
    )
    await bist_write_raw(env, 0x28, hold_group, raw_new, be=3, cg=1)
    _, held_slice0 = await bist_read_raw(env, 0x28, hold_group)
    env.set_inputs(sigFromSrams_bore_ram_hold=0, sigFromSrams_bore_1_ram_hold=0)

    ut_check(
        "M-IF-DFT-INERT",
        expected={
            "reply_x_before": ref.expected_reply(0x41, tag_x),
            "reply_y_with_inert": ref.expected_reply(0x42, tag_y),
            "reply_x_with_inert": ref.expected_reply(0x43, tag_x),
            "hold_blocked_slice0": baseline_expected[0],
        },
        actual={
            "reply_x_before": x0_obs,
            "reply_y_with_inert": y_obs,
            "reply_x_with_inert": x1_obs,
            "hold_blocked_slice0": held_slice0.bore_outdata,
        },
    )
    for inert_bin in (2, 3, 4, 5, 6, 7):
        env.cov_sample("if.clock_reset", dft_control=inert_bin)
    env.cov_sample("if.clock_reset", dft_control=0)


@pytest.mark.scenario("S-LOOKUP-HANDSHAKE")
async def test_scenario_lookup_handshake(uca_bitmapcache_env, ut_check):
    """Ready boolean, handshake acceptance, latched key and takeover invariance."""
    env = uca_bitmapcache_env
    await env.reset()
    ref = RefCache()
    tag_a = make_tag(0x11111, group=5, byte_sel=2)
    data_a = 0x8877665544332211
    tag_b = make_tag(0x22222, group=6, byte_sel=3)
    data_b = 0x0102030405060708
    await env.fill(tag_a, data_a)
    ref.fill(tag_a, data_a)
    await env.fill(tag_b, data_b)
    ref.fill(tag_b, data_b)

    # --- M-HS-READY: four combinations of refill/resp_valid/resp_ready ---
    env.clear_inputs()
    s1 = await env.cycle()
    obs = [(0, 0, 0, s1.request_ready)]

    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x41,
        io_req_bits_tag=tag_a,
        io_resp_ready=0,
    )
    for _ in range(12):
        snap = await env.cycle()
        if snap.request_ready:
            break
    env.set_inputs(io_req_valid=0)
    valid_snap = None
    for _ in range(12):
        snap = await env.cycle()
        if snap.response_valid:
            valid_snap = snap
            break
    assert valid_snap is not None
    obs.append((0, valid_snap.response_valid, 0, valid_snap.request_ready))

    env.set_inputs(io_resp_ready=1)
    s3 = await env.cycle()
    obs.append((0, s3.response_valid, 1, s3.request_ready))
    env.set_inputs(io_resp_ready=0)

    tag_dummy = make_tag(0x77777, group=10)
    env.set_inputs(
        io_refill_valid=1,
        io_refill_bits_tag=tag_dummy,
        io_refill_bits_data=0x5555555555555555,
    )
    s4 = await env.cycle()
    obs.append((1, s4.response_valid, 0, s4.request_ready))
    env.set_inputs(io_refill_valid=0)
    ref.fill(tag_dummy, 0x5555555555555555)

    expected = [
        (refill, rv, rr, int((not refill) and ((not rv) or rr)))
        for refill, rv, rr, _ in obs
    ]
    ut_check("M-HS-READY", expected=expected, actual=obs)

    # --- M-HS-READY: all eight (refill, resp_valid, resp_ready) combinations ---
    env.clear_inputs()
    fill_tag = make_tag(0x7770A, group=9)
    fill_data = 0x1122334455667788
    ready_cases = []
    for rr in (0, 1):
        env.set_inputs(
            io_refill_valid=1,
            io_refill_bits_tag=fill_tag,
            io_refill_bits_data=fill_data,
            io_resp_ready=rr,
        )
        s = await env.cycle()
        ready_cases.append((1, s.response_valid, rr, s.request_ready))
        env.set_inputs(io_refill_valid=0)
        ref.fill(fill_tag, fill_data)
    for rr in (0, 1):
        env.clear_inputs()
        env.set_inputs(io_resp_ready=rr)
        s = await env.cycle()
        ready_cases.append((0, s.response_valid, rr, s.request_ready))
    for refill in (0, 1):
        for rr in (0, 1):
            env.clear_inputs()
            env.set_inputs(
                io_req_valid=1,
                io_req_bits_order=0x48,
                io_req_bits_tag=tag_a,
                io_resp_ready=0,
            )
            acc = None
            for _ in range(12):
                s = await env.cycle()
                if s.request_ready:
                    acc = s
                    break
            assert acc is not None
            env.set_inputs(io_req_valid=0)
            held = None
            for _ in range(12):
                s = await env.cycle()
                if s.response_valid:
                    held = s
                    break
            assert held is not None and held.response_valid == 1
            env.set_inputs(
                io_refill_valid=refill,
                io_refill_bits_tag=fill_tag,
                io_refill_bits_data=fill_data,
                io_resp_ready=rr,
            )
            obs_snap = await env.cycle()
            ready_cases.append(
                (refill, obs_snap.response_valid, rr, obs_snap.request_ready)
            )
            if refill:
                ref.fill(fill_tag, fill_data)
            if rr == 0:
                env.set_inputs(io_resp_ready=1, io_refill_valid=0)
                await env.cycle()
    expected_cases = [
        (r, rv, rr, int((not r) and ((not rv) or rr)))
        for r, rv, rr, _ in ready_cases
    ]
    ut_check("M-HS-READY", expected=expected_cases, actual=ready_cases)
    for r, rv, rr, rdy in ready_cases:
        env.cov_sample(
            "lookup.handshake",
            ready_inputs=(r << 2) | (rv << 1) | rr,
            accept_handshake=rdy,
            takeover_ready=0,
        )
    env.clear_inputs()

    # --- M-HS-ACCEPT: latched key after post-accept change ---
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x42,
        io_req_bits_tag=tag_a,
        io_resp_ready=0,
    )
    acc = None
    for _ in range(12):
        snap = await env.cycle()
        if snap.request_ready:
            acc = snap
            break
    assert acc is not None
    env.set_inputs(io_req_valid=0, io_req_bits_tag=tag_b, io_resp_ready=1)
    reply = None
    for _ in range(12):
        snap = await env.cycle()
        if snap.response_valid:
            reply = snap
            break
    assert reply is not None
    env.set_inputs(io_resp_ready=0)
    ut_check(
        "M-HS-ACCEPT",
        expected=ref.expected_reply(0x42, tag_a),
        actual=(
            reply.reply.hit,
            reply.reply.cfs,
            reply.reply.order,
        ),
    )
    env.cov_sample(
        "lookup.handshake",
        accept_handshake=3,
        post_accept_change=1,
    )

    # --- M-HS-ACCEPT: non-accepted valid while reply blocked is not accepted ---
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x43,
        io_req_bits_tag=tag_a,
        io_resp_ready=0,
    )
    for _ in range(12):
        snap = await env.cycle()
        if snap.request_ready:
            break
    env.set_inputs(io_req_valid=0)
    blocked = None
    for _ in range(12):
        snap = await env.cycle()
        if snap.response_valid:
            blocked = snap
            break
    assert blocked is not None
    ready_while_blocked = []
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=0x44,
        io_req_bits_tag=tag_b,
    )
    for _ in range(2):
        snap = await env.cycle()
        ready_while_blocked.append(snap.request_ready)
    env.set_inputs(io_req_valid=0, io_resp_ready=1)
    consumed = await env.cycle()
    assert consumed.response_valid == 1
    env.set_inputs(io_resp_ready=0)
    extra_valid = []
    for _ in range(3):
        snap = await env.cycle()
        extra_valid.append(snap.response_valid)
    ut_check(
        "M-HS-ACCEPT",
        expected={
            "blocked_reply": ref.expected_reply(0x43, tag_a),
            "ready_blocked": [0, 0],
            "extra_valid": [0, 0, 0],
        },
        actual={
            "blocked_reply": (
                blocked.reply.hit,
                blocked.reply.cfs,
                blocked.reply.order,
            ),
            "ready_blocked": ready_while_blocked,
            "extra_valid": extra_valid,
        },
    )
    env.cov_sample(
        "lookup.handshake",
        accept_handshake=2,
        post_accept_change=0,
    )

    # --- M-HS-ACCEPT: test takeover does not feed back into ready ---
    env.clear_inputs()
    env.set_inputs(boreChildrenBd_bore_all=1, boreChildrenBd_bore_array=0x28)
    s_take = await env.cycle()
    env.set_inputs(boreChildrenBd_bore_all=0, boreChildrenBd_bore_array=0)
    tag_t = make_tag(0x88888, group=11)
    env.set_inputs(
        boreChildrenBd_bore_all=1,
        boreChildrenBd_bore_array=0x28,
        io_refill_valid=1,
        io_refill_bits_tag=tag_t,
        io_refill_bits_data=0x6666666666666666,
    )
    s_take_fill = await env.cycle()
    env.set_inputs(
        boreChildrenBd_bore_all=0,
        boreChildrenBd_bore_array=0,
        io_refill_valid=0,
    )
    ref.fill(tag_t, 0x6666666666666666)
    ut_check(
        "M-HS-ACCEPT",
        expected={"takeover_idle_ready": 1, "takeover_fill_ready": 0},
        actual={
            "takeover_idle_ready": s_take.request_ready,
            "takeover_fill_ready": s_take_fill.request_ready,
        },
    )
    env.cov_sample("lookup.handshake", takeover_ready=1)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.scenario("S-LOOKUP-BYTESEL")
async def test_scenario_lookup_byteselect(uca_bitmapcache_env, ut_check):
    """Eight byte selections and tag[2:0] invariance."""
    env = uca_bitmapcache_env
    await env.reset()
    ref = RefCache()
    tag25 = 0x1F00D
    group = 5
    data = 0x8877665544332211
    base = make_tag(tag25, group)
    await env.fill(base, data)
    ref.fill(base, data)

    expected8 = []
    actual8 = []
    for k in range(8):
        order = 0x30 + k
        tag = make_tag(tag25, group, byte_sel=k, low3=k)
        snap = await query_once(env, order, tag)
        expected8.append(ref.expected_reply(order, tag))
        actual8.append(
            (snap.reply.hit, snap.reply.cfs, snap.reply.order)
        )
    ut_check("M-BS-ALL8", expected=expected8, actual=actual8)
    for k in range(8):
        env.cov_sample(
            "lookup.bytesel",
            hit_way=0,
            byte_sel=k,
            tag2_0=k,
            bitmap_pattern=2,
        )
        env.cov_sample(
            "lookup.match",
            outcome=1,
            hit_way=0,
        )

    expected_low3 = []
    actual_low3 = []
    for low3 in range(8):
        order = 0x50 + low3
        tag = make_tag(tag25, group, byte_sel=4, low3=low3)
        snap = await query_once(env, order, tag)
        expected_low3.append(ref.expected_reply(order, tag))
        actual_low3.append(
            (snap.reply.hit, snap.reply.cfs, snap.reply.order)
        )
    ut_check("M-BS-TAG2-0", expected=expected_low3, actual=actual_low3)
    for low3 in range(8):
        env.cov_sample(
            "lookup.bytesel",
            hit_way=0,
            byte_sel=4,
            tag2_0=low3,
            bitmap_pattern=2,
        )

    # --- hit way x byte_sel cross and four bitmap patterns ---
    cross_group = 6
    pattern_specs = [
        (0x8877665544332211, 2),
        (0x0000000000000000, 0),
        (0xFFFFFFFFFFFFFFFF, 1),
        (0x0000000000000020, 3),
    ]
    for idx, (pdata, _pattern) in enumerate(pattern_specs):
        ctag = make_tag(0x1F100 + idx, cross_group, low3=0)
        await env.fill(ctag, pdata)
        ref.fill(ctag, pdata)
    cross_expected = []
    cross_actual = []
    cross_fields = []
    for way in range(4):
        for k in range(8):
            order = 0x70 + way * 8 + k
            qtag = make_tag(0x1F100 + way, cross_group, byte_sel=k, low3=k)
            snap = await query_once(env, order, qtag)
            cross_expected.append(ref.expected_reply(order, qtag))
            cross_actual.append(
                (
                    snap.reply.hit,
                    snap.reply.cfs,
                    snap.reply.order,
                )
            )
            cross_fields.append((way, k, k, pattern_specs[way][1]))
    ut_check("M-BS-ALL8", expected=cross_expected, actual=cross_actual)
    for way, byte_sel, low3, pattern in cross_fields:
        env.cov_sample(
            "lookup.bytesel",
            hit_way=way,
            byte_sel=byte_sel,
            tag2_0=low3,
            bitmap_pattern=pattern,
        )
        env.cov_sample("lookup.match", outcome=1, hit_way=way)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0
