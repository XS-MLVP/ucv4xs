"""Batch-2 test command and test access scenario tests."""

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

MASK45 = (1 << 45) - 1
HIGH_MASK = MASK45 << 45


def apply_sections(old, new, be):
    val = old
    if be & 1:
        val = (val & HIGH_MASK) | (new & MASK45)
    if be & 2:
        val = (val & MASK45) | (new & HIGH_MASK)
    return val


async def bist_read_cmd(env, array_id, addr_rd, *, readen=1, all_=0, cg=1):
    """Drive a bist read command and return the trajectory of key snapshots."""
    env.set_inputs(
        cg_bore_cgen=cg,
        **bist_inputs(
            array=array_id, all_=all_, req=1, readen=readen, addr_rd=addr_rd
        ),
    )
    s0 = await env.cycle()
    env.set_inputs(
        **bist_inputs(
            array=array_id, all_=all_, req=0, readen=0, addr_rd=addr_rd
        )
    )
    s1 = await env.cycle()
    s2 = await env.cycle()
    s3 = await env.cycle()
    return s0, s1, s2, s3


@pytest.mark.scenario("S-TEST-CMD")
async def test_scenario_test_cmd(uca_bitmapcache_env, ut_check):
    """Activated condition, command latching and read-address-low-5 rule."""
    env = uca_bitmapcache_env
    await env.reset()

    # --- M-TC-ACTIVATE: legal/illegal ack delay and selection/broadcast ---
    env.set_inputs(cg_bore_cgen=1, **bist_inputs(array=0x28, req=1))
    a0 = await env.cycle()
    env.set_inputs(**bist_inputs(array=0x28, req=0))
    a1 = await env.cycle()
    a2 = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    legal_ack = [a0.bore_ack, a1.bore_ack, a2.bore_ack]

    env.set_inputs(cg_bore_cgen=1, **bist_inputs(array=0x20, req=1))
    b0 = await env.cycle()
    env.set_inputs(**bist_inputs(array=0x20, req=0))
    b1 = await env.cycle()
    b2 = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    illegal_ack = [b0.bore_ack, b1.bore_ack, b2.bore_ack]

    row = 5
    base = [
        ((0x10000000000 + s) << 45) | (0x0101010101 + s)
        for s in range(4)
    ]
    for s, array_id in enumerate((0x28, 0x29, 0x2A, 0x2B)):
        await bist_write_raw(env, array_id, row, base[s], be=3, cg=1)
    word_s1 = (0x2AAAAAAAAAA << 45) | 0x05555555555
    await bist_write_raw(env, 0x29, row, word_s1, be=3, cg=1)
    after_slice1 = await read_slices(env, row)
    word_b = (0x3BBBBBBBBBB << 45) | 0x06666666666
    await bist_write_raw(env, 0x28, row, word_b, be=3, all_=1, cg=1)
    after_bcast = await read_slices(env, row)
    ut_check(
        "M-TC-ACTIVATE",
        expected={
            "legal_ack": [0, 1, 0],
            "illegal_ack": [0, 1, 0],
            "after_slice1": [base[0], word_s1, base[2], base[3]],
            "after_bcast": [word_b, word_b, word_b, word_b],
        },
        actual={
            "legal_ack": legal_ack,
            "illegal_ack": illegal_ack,
            "after_slice1": after_slice1,
            "after_bcast": after_bcast,
        },
    )
    env.cov_sample("test.cmd", activated_source=1, ack_delay=0)
    env.cov_sample("test.cmd", activated_source=2)
    env.cov_sample("test.cmd", activated_source=3)
    env.cov_sample("test.cmd", activated_source=4)
    env.cov_sample(
        "test.cmd",
        activated_source=0,
        enable_update=0,
    )
    env.cov_sample(
        "test.cmd",
        activated_source=5,
        ack_delay=1,
        enable_update=2,
    )

    # --- M-TC-LATCH: independent per-edge latch of addr_rd/be/indata ---
    r1 = 10
    r2 = 11
    base1 = (0x01111111111 << 45) | 0x02222222222
    base2 = (0x03333333333 << 45) | 0x04444444444
    await bist_write_raw(env, 0x28, r1, base1, be=3, cg=1)
    await bist_write_raw(env, 0x28, r2, base2, be=3, cg=1)
    word_a = (0x0AAAAAAAAAA << 45) | 0x0BBBBBBBBBB
    word_b = (0x0CCCCCCCCC << 45) | 0x0DDDDDDDDDD
    await bist_write_raw(env, 0x28, r1, word_a, be=3, cg=1)
    await bist_write_raw(env, 0x28, r2, word_b, be=1, cg=1)
    _, rb1 = await bist_read_raw(env, 0x28, r1)
    _, rb2 = await bist_read_raw(env, 0x28, r2)
    # Activated command with no read/write enable must not write.
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(
            array=0x28, req=1, writeen=0, readen=0, be=2, addr_rd=r2, indata=word_a
        ),
    )
    await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs(array=0x28, req=0))
    await env.cycle()
    await env.cycle()
    _, rb2_after_noenable = await bist_read_raw(env, 0x28, r2)
    ut_check(
        "M-TC-LATCH",
        expected={
            "r1": word_a,
            "r2_masked": (base2 & HIGH_MASK) | (word_b & MASK45),
            "r2_noenable": (base2 & HIGH_MASK) | (word_b & MASK45),
        },
        actual={
            "r1": rb1.bore_outdata,
            "r2_masked": rb2.bore_outdata,
            "r2_noenable": rb2_after_noenable.bore_outdata,
        },
    )
    env.cov_sample(
        "test.cmd",
        cmd_latch=0,
        enable_update=0,
    )
    env.cov_sample(
        "test.cmd",
        cmd_latch=1,
        enable_update=2,
    )
    env.cov_sample(
        "test.cmd",
        cmd_latch=2,
        enable_update=0,
    )

    # --- M-TC-ADDR: ordinary address latched but unused; low 5 bits of addr_rd ---
    r_ord = 12
    r_rd = 13
    base_ord = (0x05555555555 << 45) | 0x06666666666
    base_rd = (0x07777777777 << 45) | 0x08888888888
    await bist_write_raw(env, 0x28, r_ord, base_ord, be=3, cg=1)
    await bist_write_raw(env, 0x28, r_rd, base_rd, be=3, cg=1)
    word_new = (0x09999999999 << 45) | 0x0AAAAAAAAAA
    # Ordinary addr differs from read addr; both latched only when enabled.
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(
            array=0x28,
            req=1,
            writeen=1,
            addr=r_ord,
            addr_rd=r_rd,
            be=3,
            indata=word_new,
        ),
    )
    await env.cycle()
    env.set_inputs(cg_bore_cgen=1, **bist_inputs(array=0x28, req=0))
    await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    await env.cycle()
    _, rb_ord = await bist_read_raw(env, 0x28, r_ord)
    _, rb_rd = await bist_read_raw(env, 0x28, r_rd)
    # addr_rd with bit 5 set still uses low five bits for read and write.
    word_hi = (0x0BBBBBBBBBB << 45) | 0x0CCCCCCCCCC
    await bist_write_raw(env, 0x28, r_rd + 32, word_hi, be=3, cg=1)
    _, rb_rd_hi = await bist_read_raw(env, 0x28, r_rd + 32)
    _, rb_ord2 = await bist_read_raw(env, 0x28, r_ord)
    ut_check(
        "M-TC-ADDR",
        expected={
            "ordinary_row": base_ord,
            "read_row_after_write": word_new,
            "low5_readback": word_hi,
            "ordinary_after_hi": base_ord,
        },
        actual={
            "ordinary_row": rb_ord.bore_outdata,
            "read_row_after_write": rb_rd.bore_outdata,
            "low5_readback": rb_rd_hi.bore_outdata,
            "ordinary_after_hi": rb_ord2.bore_outdata,
        },
    )
    env.cov_sample(
        "test.cmd",
        addr_rule=0,
        enable_update=1,
    )
    env.cov_sample(
        "test.cmd",
        addr_rule=1,
        enable_update=0,
    )
    env.cov_sample("test.cmd", addr_rule=2)
    env.cov_sample("test.cmd", addr_rule=3)


@pytest.mark.scenario("S-TEST-ACCESS")
async def test_scenario_test_access(uca_bitmapcache_env, ut_check):
    """Test write masks/hold, read timing/address and output mux/ack semantics."""
    env = uca_bitmapcache_env
    await env.reset()

    # --- M-TA-WRITE: section mask 0..3, selected slice, broadcast and hold ---
    row = 6
    base = [
        ((0x10101010101 + s) << 45) | (0x20202020202 + s)
        for s in range(4)
    ]
    for s, array_id in enumerate((0x28, 0x29, 0x2A, 0x2B)):
        await bist_write_raw(env, array_id, row, base[s], be=3, cg=1)
    word = (0x30303030303 << 45) | 0x40404040404
    mask_expected = []
    mask_actual = []
    for be in range(4):
        await bist_write_raw(env, 0x28, row, base[0], be=3, cg=1)
        await bist_write_raw(env, 0x28, row, word, be=be, cg=1)
        _, snap = await bist_read_raw(env, 0x28, row)
        mask_expected.append(apply_sections(base[0], word, be))
        mask_actual.append(snap.bore_outdata)
    # Hold sweep: every byte-enable value with hold asserted leaves row intact.
    await bist_write_raw(env, 0x28, row, base[0], be=3, cg=1)
    hold_mask_expected = []
    hold_mask_actual = []
    for be in range(4):
        env.set_inputs(sigFromSrams_bore_ram_hold=1)
        await bist_write_raw(env, 0x28, row, word, be=be, cg=1)
        _, snap = await bist_read_raw(env, 0x28, row)
        env.set_inputs(sigFromSrams_bore_ram_hold=0)
        hold_mask_expected.append(base[0])
        hold_mask_actual.append(snap.bore_outdata)
    ut_check(
        "M-TA-WRITE",
        expected={"hold_mask": hold_mask_expected},
        actual={"hold_mask": hold_mask_actual},
    )
    # Selected slice write.
    await bist_write_raw(env, 0x28, row, base[0], be=3, cg=1)
    word_s2 = (0x50505050505 << 45) | 0x60606060606
    await bist_write_raw(env, 0x2A, row, word_s2, be=3, cg=1)
    selected_words = await read_slices(env, row)
    # Broadcast write.
    word_b = (0x70707070707 << 45) | 0x80808080808
    await bist_write_raw(env, 0x28, row, word_b, be=3, all_=1, cg=1)
    broadcast_words = await read_slices(env, row)
    # Hold blocks only the held slice write.
    env.set_inputs(sigFromSrams_bore_1_ram_hold=1)
    await bist_write_raw(env, 0x29, row, word_s2, be=3, cg=1)
    _, held_s1 = await bist_read_raw(env, 0x29, row)
    env.set_inputs(sigFromSrams_bore_1_ram_hold=0)
    await bist_write_raw(env, 0x29, row, word_s2, be=3, cg=1)
    _, freed_s1 = await bist_read_raw(env, 0x29, row)
    ut_check(
        "M-TA-WRITE",
        expected={
            "mask_sweep": mask_expected,
            "selected": [base[0], base[1], word_s2, base[3]],
            "broadcast": [word_b, word_b, word_b, word_b],
            "held": word_b,
            "freed": word_s2,
        },
        actual={
            "mask_sweep": mask_actual,
            "selected": selected_words,
            "broadcast": broadcast_words,
            "held": held_s1.bore_outdata,
            "freed": freed_s1.bore_outdata,
        },
    )
    for be in range(4):
        env.cov_sample(
            "test.access",
            byte_enable=be,
            hold_state=0,
        )
        env.cov_sample(
            "test.access",
            byte_enable=be,
            hold_state=1,
        )
    for slice_idx in range(4):
        env.cov_sample(
            "test.access",
            slice_select=slice_idx,
            access_op=1,
        )
    env.cov_sample(
        "test.access",
        slice_select=4,
        access_op=0,
        hold_state=0,
    )

    # --- M-TA-READ: registered address, gated save timing ---
    row_a = 7
    row_b = 8
    word_a = (0x0AAAAAAAAAA << 45) | 0x0BBBBBBBBBB
    word_b = (0x0CCCCCCCCCC << 45) | 0x0DDDDDDDDDD
    await bist_write_raw(env, 0x28, row_a, word_a, be=3, cg=1)
    await bist_write_raw(env, 0x28, row_b, word_b, be=3, cg=1)
    # Establish outdata = word_a.
    t0, t1, t2, t3 = await bist_read_cmd(env, 0x28, row_a)
    # Read row_b and record the outdata trajectory.
    u0, u1, u2, u3 = await bist_read_cmd(env, 0x28, row_b)
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    # Registered address: change live addr_rd right after the command edge.
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(array=0x28, req=1, readen=1, addr_rd=row_a),
    )
    v0 = await env.cycle()
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(array=0x28, req=0, readen=0, addr_rd=row_b),
    )
    v1 = await env.cycle()
    v2 = await env.cycle()
    v3 = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    # Save requires a second gated edge: withdraw cg_bore_cgen before save.
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(array=0x28, req=1, readen=1, addr_rd=row_b),
    )
    w0 = await env.cycle()
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(array=0x28, req=0, readen=0, addr_rd=row_b),
    )
    w1 = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    w2 = await env.cycle()  # no gated edge: save must not happen
    env.set_inputs(cg_bore_cgen=1, **bist_inputs())
    w3 = await env.cycle()  # gated edge: save occurs
    w4 = await env.cycle()  # observe saved word
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    ut_check(
        "M-TA-READ",
        expected={
            "ack_at_access": 1,
            "trajectory": [word_a, word_a, word_a, word_b],
            "registered_addr": word_a,
            "before_gated_save": word_a,
            "after_gated_save": word_b,
        },
        actual={
            "ack_at_access": u1.bore_ack,
            "trajectory": [
                u0.bore_outdata,
                u1.bore_outdata,
                u2.bore_outdata,
                u3.bore_outdata,
            ],
            "registered_addr": v3.bore_outdata,
            "before_gated_save": w2.bore_outdata,
            "after_gated_save": w4.bore_outdata,
        },
    )
    env.cov_sample(
        "test.access",
        read_timing=0,
        access_op=1,
    )
    env.cov_sample(
        "test.access",
        read_timing=1,
        access_op=1,
    )
    env.cov_sample("test.access", ack_semantics=0)

    # --- M-TA-MUX: single-select, broadcast selection, no-match zero, ack ---
    row_m = 9
    words = [
        ((0x11111111111 * (i + 1)) << 45) | (0x22222222222 + i)
        for i in range(4)
    ]
    for s, array_id in enumerate((0x28, 0x29, 0x2A, 0x2B)):
        await bist_write_raw(env, array_id, row_m, words[s], be=3, cg=1)
    single = []
    for s, array_id in enumerate((0x28, 0x29, 0x2A, 0x2B)):
        _, snap = await bist_read_raw(env, array_id, row_m)
        single.append(snap.bore_outdata)
    # Broadcast read with stored id 0x28 selects slice 0 only.
    _, bcast_snap = await bist_read_raw(env, 0x28, row_m, all_=1, cg=1)
    # Broadcast read with no matching stored id outputs zero.
    _, nomatch_snap = await bist_read_raw(env, 0x00, row_m, all_=1, cg=1)
    # ack high while write is blocked by hold: ack is not write success.
    env.set_inputs(sigFromSrams_bore_ram_hold=1)
    ack_snap = await bist_write_raw(env, 0x28, row_m, word_b, be=3, cg=1)
    _, held_snap = await bist_read_raw(env, 0x28, row_m)
    env.set_inputs(sigFromSrams_bore_ram_hold=0)
    ut_check(
        "M-TA-MUX",
        expected={
            "single": words,
            "bcast_select": words[0],
            "nomatch": 0,
            "ack": 1,
            "held_unchanged": words[0],
        },
        actual={
            "single": single,
            "bcast_select": bcast_snap.bore_outdata,
            "nomatch": nomatch_snap.bore_outdata,
            "ack": ack_snap.bore_ack,
            "held_unchanged": held_snap.bore_outdata,
        },
    )
    env.cov_sample("test.access", outdata_mux=0, access_op=1)
    env.cov_sample("test.access", outdata_mux=3, access_op=1)
    env.cov_sample("test.access", outdata_mux=1)
    env.cov_sample("test.access", outdata_mux=2)
    env.cov_sample("test.access", ack_semantics=1)
