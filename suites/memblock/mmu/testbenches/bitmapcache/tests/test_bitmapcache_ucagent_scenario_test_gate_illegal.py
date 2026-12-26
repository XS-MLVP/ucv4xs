"""Batch-2 test gating and illegal-id/reset scenario tests."""

import pytest

from suites.memblock.mmu.testbenches.bitmapcache.env.ucagent.refmodel import (
    MASK44,
    RefCache,
    bist_inputs,
    bist_read_raw,
    bist_write_raw,
    make_tag,
    query_once,
    read_slices,
)

MASK45 = (1 << 45) - 1
HIGH_MASK = MASK45 << 45


@pytest.mark.scenario("S-TEST-GATE")
async def test_scenario_test_gate(uca_bitmapcache_env, ut_check):
    """Four-source gating OR, single-cycle request, inert DFT bits and hold."""
    env = uca_bitmapcache_env
    await env.reset()
    row = 20
    baseline = (0x11111111111 << 45) | 0x02222222222
    new_word = (0x33333333333 << 45) | 0x04444444444

    async def gate_attempt(source):
        await bist_write_raw(env, 0x28, row, baseline, be=3, cg=1)
        env.set_inputs(
            cg_bore_cgen=0,
            io_refill_valid=0,
            io_req_valid=0,
            **bist_inputs(
                array=0x28,
                req=1,
                writeen=1,
                be=3,
                addr_rd=row,
                indata=new_word,
            ),
        )
        await env.cycle()
        env.set_inputs(
            cg_bore_cgen=0,
            io_refill_valid=0,
            io_req_valid=0,
            **bist_inputs(
                array=0x28,
                req=0,
                writeen=0,
                be=3,
                addr_rd=row,
                indata=new_word,
            ),
        )
        if source == "test_req":
            env.set_inputs(
                **bist_inputs(
                    array=0x28,
                    req=1,
                    writeen=1,
                    be=3,
                    addr_rd=row,
                    indata=new_word,
                )
            )
        elif source == "cg":
            env.set_inputs(cg_bore_cgen=1)
        elif source == "fill":
            env.set_inputs(
                io_refill_valid=1,
                io_refill_bits_tag=make_tag(0x7777, 31),
                io_refill_bits_data=0x123456789ABCDEF0,
            )
        elif source == "normal_read":
            env.set_inputs(
                io_req_valid=1,
                io_req_bits_order=0xE1,
                io_req_bits_tag=make_tag(0x7777, 30),
                io_resp_ready=0,
            )
        elif source == "test_req_cg":
            env.set_inputs(
                cg_bore_cgen=1,
                **bist_inputs(
                    array=0x28,
                    req=1,
                    writeen=1,
                    be=3,
                    addr_rd=row,
                    indata=new_word,
                ),
            )
        elif source == "fill_test":
            env.set_inputs(
                io_refill_valid=1,
                io_refill_bits_tag=make_tag(0x7777, 31),
                io_refill_bits_data=0x123456789ABCDEF0,
                **bist_inputs(
                    array=0x28,
                    req=1,
                    writeen=1,
                    be=3,
                    addr_rd=row,
                    indata=new_word,
                ),
            )
        elif source == "fill_cg":
            env.set_inputs(
                cg_bore_cgen=1,
                io_refill_valid=1,
                io_refill_bits_tag=make_tag(0x7777, 31),
                io_refill_bits_data=0x123456789ABCDEF0,
                **bist_inputs(
                    array=0x28,
                    req=0,
                    writeen=0,
                    be=3,
                    addr_rd=row,
                    indata=new_word,
                ),
            )
        elif source == "fill_test_cg":
            env.set_inputs(
                cg_bore_cgen=1,
                io_refill_valid=1,
                io_refill_bits_tag=make_tag(0x7777, 31),
                io_refill_bits_data=0x123456789ABCDEF0,
                **bist_inputs(
                    array=0x28,
                    req=1,
                    writeen=1,
                    be=3,
                    addr_rd=row,
                    indata=new_word,
                ),
            )
        s_b = await env.cycle()
        env.set_inputs(
            cg_bore_cgen=0,
            io_refill_valid=0,
            io_req_valid=0,
            **bist_inputs(),
        )
        if source == "normal_read":
            env.set_inputs(io_resp_ready=1)
            for _ in range(5):
                snap = await env.cycle()
                if snap.response_valid:
                    break
            env.set_inputs(io_resp_ready=0)
            await env.cycle()
        else:
            await env.cycle()
            await env.cycle()
        _, snap = await bist_read_raw(env, 0x28, row)
        return s_b.bore_ack, snap.bore_outdata

    sources = [
        "none",
        "test_req",
        "cg",
        "fill",
        "normal_read",
        "test_req_cg",
        "fill_test",
        "fill_cg",
        "fill_test_cg",
    ]
    expected_words = [
        baseline,
        new_word,
        new_word,
        new_word,
        new_word,
        new_word,
        new_word,
        new_word,
        new_word,
    ]
    acks = []
    words = []
    for src in sources:
        ack, word = await gate_attempt(src)
        acks.append(ack)
        words.append(word)

    # Request withdrawal releases takeover through the main edge; ack is delayed.
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(array=0x28, req=1, readen=0, writeen=0),
    )
    r0 = await env.cycle()
    env.set_inputs(**bist_inputs(array=0x28, req=0, readen=0, writeen=0))
    r1 = await env.cycle()
    r2 = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    ut_check(
        "M-TG-LATCH",
        expected={
            "acks": [1, 1, 1, 1, 1, 1, 1, 1, 1],
            "words": expected_words,
            "release_ack": [0, 1, 0],
        },
        actual={
            "acks": acks,
            "words": words,
            "release_ack": [r0.bore_ack, r1.bore_ack, r2.bore_ack],
        },
    )
    env.cov_sample("test.gate", gate_handover=3)
    env.cov_sample("test.gate", gate_handover=0)
    for combo_mask in (6, 10, 12, 14):
        env.cov_sample("if.clock_reset", gate_source_mask=combo_mask)

    # --- M-TG-DFT: inert DFT bits, hold and normal source after takeover ---
    await env.reset()
    row2 = 21
    word_i = (0x55555555555 << 45) | 0x06666666666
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
    await bist_write_raw(env, 0x28, row2, word_i, be=3, cg=1)
    _, inert_snap = await bist_read_raw(env, 0x28, row2)
    ref = RefCache()
    tag_i = make_tag(0x8123, 19, byte_sel=2)
    data_i = 0x8899AABBCCDDEEFF
    await env.fill(tag_i, data_i)
    ref.fill(tag_i, data_i)
    inert_reply = await query_once(env, 0xF1, tag_i)
    env.clear_inputs()

    row3 = 22
    word_h = (0x77777777777 << 45) | 0x08888888888
    new_h = (0x99999999999 << 45) | 0x0AAAAAAAAAA
    await bist_write_raw(env, 0x28, row3, word_h, be=3, cg=1)
    env.set_inputs(sigFromSrams_bore_ram_hold=1)
    await bist_write_raw(env, 0x28, row3, new_h, be=3, cg=1)
    _, held_snap = await bist_read_raw(env, 0x28, row3)
    env.set_inputs(sigFromSrams_bore_ram_hold=0)
    await bist_write_raw(env, 0x28, row3, new_h, be=3, cg=1)
    _, freed_snap = await bist_read_raw(env, 0x28, row3)

    # Single-cycle test request with no other gate source; afterwards normal
    # fill/query still uses the normal sources.
    env.set_inputs(
        **bist_inputs(array=0x28, req=1, readen=1, addr_rd=row2)
    )
    await env.cycle()
    env.set_inputs(
        **bist_inputs(array=0x28, req=0, readen=0, addr_rd=row2)
    )
    await env.cycle()
    await env.cycle()
    single_cycle_snap = await env.cycle()
    tag_n = make_tag(0x8222, 20, byte_sel=1)
    data_n = 0x1234567890ABCDEF
    await env.fill(tag_n, data_n)
    ref.fill(tag_n, data_n)
    normal_reply = await query_once(env, 0xF2, tag_n)
    ut_check(
        "M-TG-DFT",
        expected={
            "inert_readback": word_i,
            "inert_reply": ref.expected_reply(0xF1, tag_i),
            "held": word_h,
            "freed": new_h,
            "single_cycle_outdata": new_h,
            "normal_reply": ref.expected_reply(0xF2, tag_n),
        },
        actual={
            "inert_readback": inert_snap.bore_outdata,
            "inert_reply": (
                inert_reply.reply.hit,
                inert_reply.reply.cfs,
                inert_reply.reply.order,
            ),
            "held": held_snap.bore_outdata,
            "freed": freed_snap.bore_outdata,
            "single_cycle_outdata": single_cycle_snap.bore_outdata,
            "normal_reply": (
                normal_reply.reply.hit,
                normal_reply.reply.cfs,
                normal_reply.reply.order,
            ),
        },
    )
    env.cov_sample("test.gate", hold_live=0)
    env.cov_sample("test.gate", hold_live=1)
    env.cov_sample("if.clock_reset", dft_control=1)
    env.cov_sample("test.gate", gate_handover=1)
    env.cov_sample("test.gate", gate_handover=2)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.scenario("S-TEST-ILLEGAL")
async def test_scenario_test_illegal(uca_bitmapcache_env, ut_check):
    """Illegal-id ack/old-command reuse, bare broadcast load and reset clear."""
    env = uca_bitmapcache_env
    await env.reset()

    # --- M-TI-ACK: illegal id acks and reuses the retained old command ---
    row = 12
    word_base = (0x11111111111 << 45) | 0x02222222222
    word_old = (0x33333333333 << 45) | 0x04444444444
    word_illegal = (0x55555555555 << 45) | 0x06666666666
    await bist_write_raw(env, 0x28, row, word_base, be=3, cg=1)
    await bist_write_raw(env, 0x28, row, word_old, be=3, cg=1)
    tag_f = make_tag(0x9131, row, byte_sel=0)
    data_f = 0x0F0E0D0C0B0A0908
    await env.fill(tag_f, data_f)
    fill_reply = await query_once(env, 0xE0, tag_f)
    env.set_inputs(
        cg_bore_cgen=0,
        io_req_valid=0,
        io_refill_valid=0,
        **bist_inputs(
            array=0x20,
            req=1,
            all_=0,
            writeen=0,
            be=1,
            addr_rd=row + 1,
            indata=word_illegal,
        ),
    )
    c0 = await env.cycle()
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(
            array=0x20,
            req=0,
            all_=0,
            writeen=0,
            be=1,
            addr_rd=row + 1,
            indata=word_illegal,
        ),
    )
    c1 = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    c2 = await env.cycle()
    _, rb_after = await bist_read_raw(env, 0x28, row)
    ut_check(
        "M-TI-ACK",
        expected={
            "fill_reply": (1, data_f & 0xFF, 0xE0),
            "ack": [0, 1, 0],
            "reused_old_command": word_old,
        },
        actual={
            "fill_reply": (
                fill_reply.reply.hit,
                fill_reply.reply.cfs,
                fill_reply.reply.order,
            ),
            "ack": [c0.bore_ack, c1.bore_ack, c2.bore_ack],
            "reused_old_command": rb_after.bore_outdata,
        },
    )
    env.cov_sample(
        "test.illegal",
        illegal_case=0,
        illegal_effect=0,
    )
    env.cov_sample("test.illegal", illegal_effect=1)

    # --- M-TI-BCAST: bare broadcast loads without ack/write, later reuse writes ---
    await env.reset()
    row_b = 13
    base = [
        ((0x11111111111 + s) << 45) | (0x02222222222 + s)
        for s in range(4)
    ]
    for s, array_id in enumerate((0x28, 0x29, 0x2A, 0x2B)):
        await bist_write_raw(env, array_id, row_b, base[s], be=3, cg=1)
    word_b = (0x33333333333 << 45) | 0x04444444444
    env.set_inputs(
        cg_bore_cgen=0,
        io_req_valid=0,
        io_refill_valid=0,
        **bist_inputs(
            array=0x28, all_=1, req=0, writeen=1, be=3, addr_rd=row_b, indata=word_b
        ),
    )
    b0 = await env.cycle()
    env.set_inputs(
        **bist_inputs(
            array=0x28, all_=0, req=0, writeen=0, be=3, addr_rd=row_b, indata=word_b
        )
    )
    b1 = await env.cycle()
    phase1_words = await read_slices(env, row_b)

    # Reload bare broadcast, then trigger with an illegal req and cg_bore_cgen.
    env.set_inputs(
        cg_bore_cgen=0,
        io_req_valid=0,
        io_refill_valid=0,
        **bist_inputs(
            array=0x28, all_=1, req=0, writeen=1, be=3, addr_rd=row_b, indata=word_b
        ),
    )
    await env.cycle()
    env.set_inputs(
        **bist_inputs(
            array=0x28, all_=0, req=0, writeen=0, be=3, addr_rd=row_b, indata=word_b
        )
    )
    await env.cycle()
    env.set_inputs(
        cg_bore_cgen=0,
        **bist_inputs(array=0x20, req=1, all_=0, writeen=0),
    )
    d0 = await env.cycle()
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(array=0x20, req=0, all_=0, writeen=0),
    )
    d1 = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    await env.cycle()
    phase2_words = await read_slices(env, row_b)
    ut_check(
        "M-TI-BCAST",
        expected={
            "bare_ack": [0, 0],
            "phase1_words": base,
            "illegal_ack": [0, 1],
            "phase2_words": [word_b, word_b, word_b, word_b],
        },
        actual={
            "bare_ack": [b0.bore_ack, b1.bore_ack],
            "phase1_words": phase1_words,
            "illegal_ack": [d0.bore_ack, d1.bore_ack],
            "phase2_words": phase2_words,
        },
    )
    env.cov_sample(
        "test.illegal",
        illegal_case=2,
        illegal_effect=3,
    )
    env.cov_sample("test.illegal", illegal_effect=2)

    # Illegal array id together with broadcast is still activated and acks.
    row_ib = 17
    base_ib = [
        ((0x21111111111 + s) << 45) | (0x02222222222 + s)
        for s in range(4)
    ]
    for s, array_id in enumerate((0x28, 0x29, 0x2A, 0x2B)):
        await bist_write_raw(env, array_id, row_ib, base_ib[s], be=3, cg=1)
    word_ib = (0x2BBBBBBBBBB << 45) | 0x03333333333
    env.set_inputs(
        cg_bore_cgen=0,
        **bist_inputs(
            array=0x20,
            all_=1,
            req=1,
            writeen=1,
            be=3,
            addr_rd=row_ib,
            indata=word_ib,
        ),
    )
    ib0 = await env.cycle()
    ib1 = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    await env.cycle()
    words_ib = await read_slices(env, row_ib)
    ut_check(
        "M-TI-ACK",
        expected={
            "ib_ack": [0, 1],
            "ib_words": [word_ib, word_ib, word_ib, word_ib],
        },
        actual={
            "ib_ack": [ib0.bore_ack, ib1.bore_ack],
            "ib_words": words_ib,
        },
    )
    env.cov_sample("test.illegal", illegal_case=1)

    # --- M-TI-RESET: async reset clears ack, command and read history ---
    await env.reset()
    row_a = 14
    row_b2 = 15
    word_a = (0x11111111111 << 45) | 0x02222222222
    word_b2 = (0x33333333333 << 45) | 0x04444444444
    await bist_write_raw(env, 0x28, row_a, word_a, be=3, cg=1)
    await bist_write_raw(env, 0x28, row_b2, word_b2, be=3, cg=1)
    _, rb_a = await bist_read_raw(env, 0x28, row_a)
    assert rb_a.bore_outdata == word_a
    # Issue read for row_b2 and keep req high so ack=1 is pending; then assert reset.
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(array=0x28, req=1, readen=1, addr_rd=row_b2),
    )
    await env.cycle()
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(array=0x28, req=1, readen=1, addr_rd=row_b2),
    )
    await env.cycle()  # access edge reads row_b2; respReg<=1
    env.set_inputs(reset=1, cg_bore_cgen=1, **bist_inputs())
    reset_snap = await env.cycle()  # async reset clears ack/respReg
    env.set_inputs(reset=0, cg_bore_cgen=0, **bist_inputs())
    await env.cycle()
    # Re-select array 0x28 with no read/write enable, then observe outdata.
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(array=0x28, req=1, readen=0, writeen=0),
    )
    await env.cycle()
    env.set_inputs(
        cg_bore_cgen=0,
        **bist_inputs(array=0x28, req=0, readen=0, writeen=0),
    )
    await env.cycle()
    reselect_snap = await env.cycle()

    # Command clear: load a bare broadcast write, reset, then illegal req must not
    # reuse it.
    await env.reset()
    row_c = 16
    base_c = [
        ((0x21111111111 + s) << 45) | (0x02222222222 + s)
        for s in range(4)
    ]
    for s, array_id in enumerate((0x28, 0x29, 0x2A, 0x2B)):
        await bist_write_raw(env, array_id, row_c, base_c[s], be=3, cg=1)
    word_stale = (0x55555555555 << 45) | 0x06666666666
    env.set_inputs(
        cg_bore_cgen=0,
        **bist_inputs(
            array=0x28, all_=1, req=0, writeen=1, be=3, addr_rd=row_c, indata=word_stale
        ),
    )
    await env.cycle()
    env.set_inputs(
        **bist_inputs(
            array=0x28, all_=0, req=0, writeen=0, be=3, addr_rd=row_c, indata=word_stale
        )
    )
    await env.cycle()
    env.set_inputs(reset=1, cg_bore_cgen=0, **bist_inputs())
    await env.cycle()
    env.set_inputs(reset=0, **bist_inputs())
    await env.cycle()
    env.set_inputs(
        cg_bore_cgen=0,
        **bist_inputs(array=0x20, req=1, all_=0, writeen=0),
    )
    e0 = await env.cycle()
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(array=0x20, req=0, all_=0, writeen=0),
    )
    e1 = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    await env.cycle()
    words_after_reset = await read_slices(env, row_c)
    ut_check(
        "M-TI-RESET",
        expected={
            "ack_after_async_reset": 0,
            "stale_read_saved": False,
            "command_cleared_ack": [0, 1],
            "command_cleared_words": base_c,
        },
        actual={
            "ack_after_async_reset": reset_snap.bore_ack,
            "stale_read_saved": reselect_snap.bore_outdata == word_b2,
            "command_cleared_ack": [e0.bore_ack, e1.bore_ack],
            "command_cleared_words": words_after_reset,
        },
    )
    env.cov_sample(
        "test.illegal",
        illegal_case=3,
        illegal_effect=4,
    )
    if reselect_snap.bore_outdata != 0:
        env.cov_sample("test.illegal", illegal_effect=5)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0
