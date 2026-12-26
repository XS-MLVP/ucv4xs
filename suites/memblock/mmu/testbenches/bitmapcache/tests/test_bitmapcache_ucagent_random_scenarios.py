"""Constrained-random scenario tests with replayable task seed."""

import random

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
ARRAY_IDS = (0x28, 0x29, 0x2A, 0x2B)
HOLD_PORTS = (
    "sigFromSrams_bore_ram_hold",
    "sigFromSrams_bore_1_ram_hold",
    "sigFromSrams_bore_2_ram_hold",
    "sigFromSrams_bore_3_ram_hold",
)


def reply_tuple(snap):
    return (
        snap.reply.hit,
        snap.reply.cfs,
        snap.reply.order,
    )


def apply_sections(old, new, be):
    val = old
    if be & 1:
        val = (val & HIGH_MASK) | (new & MASK45)
    if be & 2:
        val = (val & MASK45) | (new & HIGH_MASK)
    return val


async def run_bist_cmd(
    env,
    *,
    array,
    all_=0,
    req=1,
    readen=0,
    writeen=0,
    be=0,
    addr=0,
    addr_rd=0,
    indata=0,
):
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(
            array=array,
            all_=all_,
            req=req,
            readen=readen,
            writeen=writeen,
            be=be,
            addr=addr,
            addr_rd=addr_rd,
            indata=indata,
        ),
    )
    s0 = await env.cycle()
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(
            array=array,
            all_=all_,
            req=0,
            be=be,
            addr=addr,
            addr_rd=addr_rd,
            indata=indata,
        ),
    )
    s1 = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    s2 = await env.cycle()
    return s0, s1, s2


async def run_bist_read_traj(env, array, addr_rd, *, all_=0):
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(array=array, all_=all_, req=1, readen=1, addr_rd=addr_rd),
    )
    s0 = await env.cycle()
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(array=array, all_=all_, req=0, addr_rd=addr_rd),
    )
    s1 = await env.cycle()
    s2 = await env.cycle()
    s3 = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    return s0, s1, s2, s3


async def random_fill_group(env, ref, rng, group):
    for _ in range(4):
        tag = make_tag(
            rng.randrange(1, 1 << 25),
            group,
            byte_sel=rng.randrange(8),
            low3=rng.randrange(8),
        )
        data = rng.getrandbits(64)
        await env.fill(tag, data)
        ref.fill(tag, data)


@pytest.mark.random
@pytest.mark.scenario("S-LOOKUP-MATCH")
async def test_random_lookup_match(uca_bitmapcache_env, ut_check, uca_bitmapcache_ut_seed):
    """Random fill histories with hit, miss and multi-hit queries."""
    env = uca_bitmapcache_env
    ut_seed = uca_bitmapcache_ut_seed
    rng = random.Random(ut_seed)
    await env.reset()
    ref = RefCache()
    groups = rng.sample(range(32), 4)
    for g in groups:
        await random_fill_group(env, ref, rng, g)
    for _ in range(10):
        g = rng.choice(groups)
        if rng.random() < 0.35:
            lanes = [l for l in range(4) if ref.valid[g][l]]
            t25 = ref.tag[g][rng.choice(lanes)] if lanes else rng.randrange(1, 1 << 25)
        else:
            t25 = rng.randrange(1, 1 << 25)
        tag = make_tag(t25, g, byte_sel=rng.randrange(8), low3=rng.randrange(8))
        data = rng.getrandbits(64)
        await env.fill(tag, data)
        ref.fill(tag, data)
    buckets = {
        "M-MATCH-HIT": ([], []),
        "M-MATCH-MISS": ([], []),
        "M-MATCH-MULTI": ([], []),
    }
    for _ in range(28):
        g = rng.choice(groups)
        if rng.random() < 0.55:
            lanes = [l for l in range(4) if ref.valid[g][l]]
            t25 = ref.tag[g][rng.choice(lanes)]
        else:
            t25 = rng.randrange(1, 1 << 25)
        order = rng.randrange(256)
        tag = make_tag(t25, g, byte_sel=rng.randrange(8), low3=rng.randrange(8))
        expected = ref.expected_reply(order, tag)
        snap = await query_once(env, order, tag)
        actual = reply_tuple(snap)
        matches = sum(
            1 for l in range(4) if ref.valid[g][l] and ref.tag[g][l] == t25
        )
        if matches == 0:
            mid = "M-MATCH-MISS"
        elif matches == 1:
            mid = "M-MATCH-HIT"
        else:
            mid = "M-MATCH-MULTI"
        buckets[mid][0].append(expected)
        buckets[mid][1].append(actual)
    for mid, (exp, act) in buckets.items():
        if exp:
            ut_check(mid, expected=exp, actual=act)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-LOOKUP-BYTESEL")
async def test_random_lookup_byteselect(uca_bitmapcache_env, ut_check, uca_bitmapcache_ut_seed):
    """Random bitmaps across all byte selects and ignored tag[2:0] values."""
    env = uca_bitmapcache_env
    ut_seed = uca_bitmapcache_ut_seed
    rng = random.Random(ut_seed)
    await env.reset()
    ref = RefCache()
    groups = rng.sample(range(32), 2)
    for g in groups:
        await random_fill_group(env, ref, rng, g)
    bs_exp, bs_act = [], []
    for _ in range(16):
        g = rng.choice(groups)
        lane = rng.randrange(4)
        t25 = ref.tag[g][lane]
        tag = make_tag(t25, g, byte_sel=rng.randrange(8), low3=rng.randrange(8))
        order = rng.randrange(256)
        bs_exp.append(ref.expected_reply(order, tag))
        bs_act.append(reply_tuple(await query_once(env, order, tag)))
    ut_check("M-BS-ALL8", expected=bs_exp, actual=bs_act)
    low3_exp, low3_act = [], []
    for _ in range(8):
        g = rng.choice(groups)
        lane = rng.randrange(4)
        t25 = ref.tag[g][lane]
        byte_sel = rng.randrange(8)
        order = rng.randrange(256)
        a = rng.randrange(8)
        b = (a + rng.randrange(1, 8)) % 8
        tag_a = make_tag(t25, g, byte_sel=byte_sel, low3=a)
        tag_b = make_tag(t25, g, byte_sel=byte_sel, low3=b)
        low3_exp.append(ref.expected_reply(order, tag_a))
        low3_act.append(reply_tuple(await query_once(env, order, tag_a)))
        low3_exp.append(ref.expected_reply(order, tag_b))
        low3_act.append(reply_tuple(await query_once(env, order, tag_b)))
    ut_check("M-BS-TAG2-0", expected=low3_exp, actual=low3_act)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-LOOKUP-MULTIHIT")
async def test_random_lookup_multihit(uca_bitmapcache_env, ut_check, uca_bitmapcache_ut_seed):
    """Random duplicate-way counts and lowest-way priority queries."""
    env = uca_bitmapcache_env
    ut_seed = uca_bitmapcache_ut_seed
    rng = random.Random(ut_seed)
    await env.reset()
    ref = RefCache()
    groups = rng.sample(range(32), 3)
    for g in groups:
        dup_count = rng.randint(2, 4)
        dup_t25 = rng.randrange(1, 1 << 25)
        for lane in range(4):
            if lane < dup_count:
                t25 = dup_t25
            else:
                t25 = rng.randrange(1, 1 << 25)
                while t25 == dup_t25:
                    t25 = rng.randrange(1, 1 << 25)
            tag = make_tag(t25, g, byte_sel=rng.randrange(8), low3=rng.randrange(8))
            data = rng.getrandbits(64)
            await env.fill(tag, data)
            ref.fill(tag, data)
        words = await read_slices(env, g)
        ut_check(
            "M-MULTIHIT-DUP",
            expected=[ref.expected_bist_word(g, i) for i in range(4)],
            actual=words,
        )
        for _ in range(4):
            qtag = make_tag(
                dup_t25,
                g,
                byte_sel=rng.randrange(8),
                low3=rng.randrange(8),
            )
            order = rng.randrange(256)
            snap = await query_once(env, order, qtag)
            ut_check(
                "M-MULTIHIT-PRIO",
                expected=ref.expected_reply(order, qtag),
                actual=reply_tuple(snap),
            )
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-LOOKUP-PIPELINE")
async def test_random_lookup_pipeline(uca_bitmapcache_env, ut_check, uca_bitmapcache_ut_seed):
    """Random legal query/backpressure/fill interleavings against a cycle model."""
    env = uca_bitmapcache_env
    ut_seed = uca_bitmapcache_ut_seed
    rng = random.Random(ut_seed)
    await env.reset()
    ref = RefCache()
    groups = [2, 6]
    tag_pool = []
    for g in groups:
        for _ in range(4):
            tag = make_tag(
                rng.randrange(1, 1 << 25),
                g,
                byte_sel=rng.randrange(8),
                low3=rng.randrange(8),
            )
            data = rng.getrandbits(64)
            await env.fill(tag, data)
            ref.fill(tag, data)
            tag_pool.append(tag)
    fill_tags = [
        make_tag(
            rng.randrange(1, 1 << 25),
            rng.choice(groups),
            byte_sel=rng.randrange(8),
            low3=rng.randrange(8),
        )
        for _ in range(4)
    ]
    stage_req = None
    stage_resp = None
    last_reply = None
    prev_consumed = False
    presented = None
    lat_exp, lat_act = [], []
    bp_exp, bp_act = [], []
    fs_exp, fs_act = [], []
    total_cycles = 40
    drain_started = False
    for idx in range(total_cycles + 40):
        if idx == total_cycles:
            drain_started = True
        if drain_started:
            resp_ready = 1
            refill_valid = 0
        else:
            if presented is None and rng.random() < 0.7:
                if rng.random() < 0.55:
                    tag = rng.choice(tag_pool)
                else:
                    g = rng.choice(groups)
                    tag = make_tag(
                        rng.randrange(1, 1 << 25),
                        g,
                        byte_sel=rng.randrange(8),
                        low3=rng.randrange(8),
                    )
                presented = (rng.randrange(256), tag)
            resp_ready = 1 if rng.random() < 0.65 else 0
            refill_valid = 1 if rng.random() < 0.25 else 0
        fill_tag = rng.choice(fill_tags) if refill_valid else 0
        fill_data = rng.getrandbits(64) if refill_valid else 0
        req_valid = 1 if presented is not None else 0
        order_in, tag_in = presented if presented is not None else (0, 0)
        exp_resp_valid = 1 if stage_resp is not None else 0
        exp_ready = (
            1
            if (not refill_valid and (not exp_resp_valid or resp_ready))
            else 0
        )
        env.set_inputs(
            io_req_valid=req_valid,
            io_req_bits_order=order_in,
            io_req_bits_tag=tag_in,
            io_resp_ready=resp_ready,
            io_refill_valid=refill_valid,
            io_refill_bits_tag=fill_tag,
            io_refill_bits_data=fill_data,
        )
        snap = await env.cycle()
        exp_payload = stage_resp[:3] if exp_resp_valid else None
        act_payload = reply_tuple(snap) if snap.response_valid else None
        lat_exp.append((exp_ready, exp_resp_valid, exp_payload))
        lat_act.append((snap.request_ready, snap.response_valid, act_payload))
        if exp_resp_valid:
            bp_exp.append((exp_ready, resp_ready, exp_payload))
            bp_act.append((snap.request_ready, resp_ready, act_payload))
        if refill_valid:
            fs_exp.append((exp_ready, exp_resp_valid, exp_payload))
            fs_act.append((snap.request_ready, snap.response_valid, act_payload))
        current_saved = stage_resp if stage_resp is not None else last_reply
        hit_update = (
            current_saved
            if prev_consumed and current_saved is not None and current_saved[0] == 1
            else None
        )
        accept = presented is not None and exp_ready == 1
        consume = exp_resp_valid == 1 and resp_ready == 1
        new_expected = None
        if accept:
            hit, cfs, lane = ref.lookup(presented[1])
            new_expected = (hit, cfs, presented[0], lane, (presented[1] >> 6) & 0x1F)
        if refill_valid:
            fill_group = (fill_tag >> 6) & 0x1F
            if hit_update is not None and fill_group == hit_update[4]:
                ref.fill(fill_tag, fill_data, same_edge_priority=True)
            else:
                if hit_update is not None:
                    ref.hit_update(hit_update[4], hit_update[3])
                ref.fill(fill_tag, fill_data)
        elif hit_update is not None:
            ref.hit_update(hit_update[4], hit_update[3])
        if consume:
            stage_resp = None
        if stage_resp is None and stage_req is not None:
            stage_resp = stage_req
            stage_req = None
            last_reply = stage_resp
        if accept:
            stage_req = new_expected
            presented = None
        prev_consumed = consume
        if drain_started and presented is None and stage_req is None and stage_resp is None:
            break
    ut_check("M-PIPE-LATENCY", expected=lat_exp, actual=lat_act)
    if bp_exp:
        ut_check("M-PIPE-BACKPRESSURE", expected=bp_exp, actual=bp_act)
    if fs_exp:
        ut_check("M-PIPE-FILL-SNAPSHOT", expected=fs_exp, actual=fs_act)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-FILL-ALLOC")
async def test_random_fill_alloc(uca_bitmapcache_env, ut_check, uca_bitmapcache_ut_seed):
    """Random group/lane allocation histories, BIST readback and zero-mask fill."""
    env = uca_bitmapcache_env
    ut_seed = uca_bitmapcache_ut_seed
    rng = random.Random(ut_seed)
    await env.reset()
    ref = RefCache()
    groups = rng.sample(range(32), 3)
    saw_victim = {g: False for g in groups}
    for g in groups:
        await random_fill_group(env, ref, rng, g)
    for _ in range(16):
        g = rng.choice(groups)
        if sum(ref.valid[g]) == 4:
            saw_victim[g] = True
        if rng.random() < 0.3:
            lanes = [l for l in range(4) if ref.valid[g][l]]
            t25 = ref.tag[g][rng.choice(lanes)] if lanes else rng.randrange(1, 1 << 25)
        else:
            t25 = rng.randrange(1, 1 << 25)
        tag = make_tag(t25, g, byte_sel=rng.randrange(8), low3=rng.randrange(8))
        data = rng.getrandbits(64)
        await env.fill(tag, data)
        ref.fill(tag, data)
    group_exp, group_act = [], []
    victim_exp, victim_act = [], []
    for g in groups:
        words = await read_slices(env, g)
        exp = [ref.expected_bist_word(g, i) for i in range(4)]
        group_exp.append(exp)
        group_act.append(words)
        if saw_victim[g]:
            victim_exp.append(exp)
            victim_act.append(words)
    q_exp, q_act = [], []
    for _ in range(10):
        g = rng.choice(groups)
        if rng.random() < 0.6:
            lanes = [l for l in range(4) if ref.valid[g][l]]
            t25 = ref.tag[g][rng.choice(lanes)]
        else:
            t25 = rng.randrange(1, 1 << 25)
        qtag = make_tag(t25, g, byte_sel=rng.randrange(8), low3=rng.randrange(8))
        order = rng.randrange(256)
        snap = await query_once(env, order, qtag)
        q_exp.append(ref.expected_reply(order, qtag))
        q_act.append(reply_tuple(snap))
    ut_check(
        "M-FA-GROUP-WAY",
        expected={"bist": group_exp, "queries": q_exp},
        actual={"bist": group_act, "queries": q_act},
    )
    ut_check("M-FA-BCV", expected=q_exp, actual=q_act)
    if victim_exp:
        ut_check("M-FA-FULL-VICTIM", expected=victim_exp, actual=victim_act)
    zm_g = rng.choice([g for g in range(32) if g not in groups])
    raw = [rng.getrandbits(90) for _ in range(4)]
    for s, arr in enumerate(ARRAY_IDS):
        await bist_write_raw(env, arr, zm_g, raw[s], be=3, cg=1)
    tag25_z = rng.randrange(1, 1 << 25)
    data_z = rng.getrandbits(64)
    tag_z = make_tag(
        tag25_z, zm_g, byte_sel=rng.randrange(8), low3=rng.randrange(8)
    )
    await env.fill(tag_z, data_z)
    low45 = ((data_z & ((1 << 44) - 1)) << 1) | 1
    high45 = ((tag25_z & ((1 << 25) - 1)) << 20) | (
        (data_z >> 44) & ((1 << 20) - 1)
    )
    zm_expected = [
        (raw[0] & HIGH_MASK) | low45,
        (raw[1] & HIGH_MASK) | high45,
        raw[2],
        raw[3],
    ]
    zm_actual = await read_slices(env, zm_g)
    ut_check("M-FA-ZERO-MASK", expected=zm_expected, actual=zm_actual)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-FILL-TREE")
async def test_random_fill_tree(uca_bitmapcache_env, ut_check, uca_bitmapcache_ut_seed):
    """Random full-group replacements and isolated hit updates against tree model."""
    env = uca_bitmapcache_env
    ut_seed = uca_bitmapcache_ut_seed
    rng = random.Random(ut_seed)
    await env.reset()
    ref = RefCache()
    group = rng.randrange(32)
    await fill_group_full(
        env,
        ref,
        group,
        rng.randrange(1, 1 << 25),
        rng.getrandbits(64),
    )
    select_exp, select_act = [], []
    for _ in range(8):
        tag = make_tag(
            rng.randrange(1, 1 << 25),
            group,
            byte_sel=rng.randrange(8),
            low3=rng.randrange(8),
        )
        data = rng.getrandbits(64)
        await env.fill(tag, data)
        ref.fill(tag, data)
        select_exp.append([ref.expected_bist_word(group, i) for i in range(4)])
        select_act.append(await read_slices(env, group))
    ut_check("M-FT-SELECT", expected=select_exp, actual=select_act)
    update_exp, update_act = [], []
    for _ in range(6):
        if rng.random() < 0.75:
            lanes = [l for l in range(4) if ref.valid[group][l]]
            t25 = ref.tag[group][rng.choice(lanes)]
        else:
            t25 = rng.randrange(1, 1 << 25)
        qtag = make_tag(t25, group, byte_sel=rng.randrange(8), low3=rng.randrange(8))
        order = rng.randrange(256)
        exp_hit, exp_cfs, lane = ref.lookup(qtag)
        snap = await query_once(env, order, qtag)
        ut_check(
            "M-FT-UPDATE",
            expected=ref.expected_reply(order, qtag),
            actual=reply_tuple(snap),
        )
        await env.cycle()
        if exp_hit:
            ref.hit_update(group, lane)
        tag = make_tag(
            rng.randrange(1, 1 << 25),
            group,
            byte_sel=rng.randrange(8),
            low3=rng.randrange(8),
        )
        data = rng.getrandbits(64)
        await env.fill(tag, data)
        ref.fill(tag, data)
        update_exp.append([ref.expected_bist_word(group, i) for i in range(4)])
        update_act.append(await read_slices(env, group))
    ut_check("M-FT-UPDATE", expected=update_exp, actual=update_act)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-FILL-HIT-UPDATE")
async def test_random_fill_hit_update(uca_bitmapcache_env, ut_check, uca_bitmapcache_ut_seed):
    """Random isolated, consecutive and parallel hit-update histories."""
    env = uca_bitmapcache_env
    ut_seed = uca_bitmapcache_ut_seed
    rng = random.Random(ut_seed)
    await env.reset()
    ref = RefCache()
    groups = rng.sample(range(32), 2)
    for g in groups:
        await random_fill_group(env, ref, rng, g)
    iso_exp, iso_act = [], []
    par_exp, par_act = [], []
    con_exp, con_act = [], []
    for _ in range(4):
        g = rng.choice(groups)
        if rng.random() < 0.6:
            lanes = [l for l in range(4) if ref.valid[g][l]]
            t25 = ref.tag[g][rng.choice(lanes)]
        else:
            t25 = rng.randrange(1, 1 << 25)
        qtag = make_tag(t25, g, byte_sel=rng.randrange(8), low3=rng.randrange(8))
        order = rng.randrange(256)
        exp_hit, exp_cfs, lane = ref.lookup(qtag)
        snap = await query_once(env, order, qtag)
        ut_check(
            "M-FHU-ISOLATED",
            expected=ref.expected_reply(order, qtag),
            actual=reply_tuple(snap),
        )
        fill_g = rng.choice(groups)
        ftag = make_tag(
            rng.randrange(1, 1 << 25),
            fill_g,
            byte_sel=rng.randrange(8),
            low3=rng.randrange(8),
        )
        fdata = rng.getrandbits(64)
        immediate = rng.random() < 0.5
        if immediate:
            await env.fill(ftag, fdata)
            if exp_hit and fill_g == g:
                ref.fill(ftag, fdata, same_edge_priority=True)
            else:
                if exp_hit:
                    ref.hit_update(g, lane)
                ref.fill(ftag, fdata)
        else:
            await env.cycle()
            if exp_hit:
                ref.hit_update(g, lane)
            await env.fill(ftag, fdata)
            ref.fill(ftag, fdata)
        touched = sorted({g, fill_g})
        exp_bist = [
            [ref.expected_bist_word(tg, i) for i in range(4)] for tg in touched
        ]
        act_bist = [await read_slices(env, tg) for tg in touched]
        if immediate and exp_hit and fill_g != g:
            par_exp.append(exp_bist)
            par_act.append(act_bist)
        else:
            iso_exp.append(exp_bist)
            iso_act.append(act_bist)
    for _ in range(2):
        g1, g2 = rng.sample(groups, 2)

        def pick_tag(group):
            if rng.random() < 0.6:
                lanes = [l for l in range(4) if ref.valid[group][l]]
                t25 = ref.tag[group][rng.choice(lanes)]
            else:
                t25 = rng.randrange(1, 1 << 25)
            return make_tag(
                t25, group, byte_sel=rng.randrange(8), low3=rng.randrange(8)
            )

        q1 = pick_tag(g1)
        q2 = pick_tag(g2)
        o1, o2 = rng.randrange(256), rng.randrange(256)
        exp1 = ref.expected_reply(o1, q1)
        exp2 = ref.expected_reply(o2, q2)
        hit2, cfs2, lane2 = ref.lookup(q2)
        env.set_inputs(
            io_req_valid=1,
            io_req_bits_order=o1,
            io_req_bits_tag=q1,
            io_resp_ready=0,
        )
        s_a1 = await env.cycle()
        assert s_a1.request_ready == 1
        env.set_inputs(io_req_valid=1, io_req_bits_order=o2, io_req_bits_tag=q2)
        s_a2 = await env.cycle()
        assert s_a2.request_ready == 1
        env.set_inputs(io_req_valid=0, io_resp_ready=1)
        s_r1 = await env.cycle()
        assert s_r1.response_valid == 1
        s_r2 = await env.cycle()
        assert s_r2.response_valid == 1
        env.set_inputs(io_resp_ready=0)
        await env.cycle()
        if hit2:
            ref.hit_update(g2, lane2)
            ref.hit_update(g2, lane2)
        for g in (g1, g2):
            ftag = make_tag(
                rng.randrange(1, 1 << 25),
                g,
                byte_sel=rng.randrange(8),
                low3=rng.randrange(8),
            )
            fdata = rng.getrandbits(64)
            await env.fill(ftag, fdata)
            ref.fill(ftag, fdata)
        con_exp.append(
            {
                "replies": [exp1, exp2],
                "bist": [
                    [ref.expected_bist_word(g, i) for i in range(4)]
                    for g in sorted({g1, g2})
                ],
            }
        )
        con_act.append(
            {
                "replies": [reply_tuple(s_r1), reply_tuple(s_r2)],
                "bist": [await read_slices(env, g) for g in sorted({g1, g2})],
            }
        )
    if iso_exp:
        ut_check("M-FHU-ISOLATED", expected=iso_exp, actual=iso_act)
    if par_exp:
        ut_check("M-FHU-PARALLEL", expected=par_exp, actual=par_act)
    ut_check("M-FHU-CONSECUTIVE", expected=con_exp, actual=con_act)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-FILL-SLICE")
async def test_random_fill_slice(uca_bitmapcache_env, ut_check, uca_bitmapcache_ut_seed):
    """Random slice packing readback and random hold/be masking."""
    env = uca_bitmapcache_env
    ut_seed = uca_bitmapcache_ut_seed
    rng = random.Random(ut_seed)
    await env.reset()
    ref = RefCache()
    groups = rng.sample(range(32), 2)
    for g in groups:
        await random_fill_group(env, ref, rng, g)
        words = await read_slices(env, g)
        ut_check(
            "M-FS-PACK",
            expected=[ref.expected_bist_word(g, i) for i in range(4)],
            actual=words,
        )
    hg = rng.choice([g for g in range(32) if g not in groups])
    base = [rng.getrandbits(90) for _ in range(4)]
    for s, arr in enumerate(ARRAY_IDS):
        await bist_write_raw(env, arr, hg, base[s], be=3, cg=1)
    slice_idx = rng.randrange(4)
    be = rng.randrange(4)
    new_word = rng.getrandbits(90)
    hold_port = HOLD_PORTS[slice_idx]
    env.set_inputs(**{hold_port: 1})
    await bist_write_raw(env, ARRAY_IDS[slice_idx], hg, new_word, be=be, cg=1)
    _, held_snap = await bist_read_raw(env, ARRAY_IDS[slice_idx], hg)
    env.set_inputs(**{hold_port: 0})
    await bist_write_raw(env, ARRAY_IDS[slice_idx], hg, new_word, be=be, cg=1)
    _, freed_snap = await bist_read_raw(env, ARRAY_IDS[slice_idx], hg)
    ut_check(
        "M-FS-HOLD",
        expected={
            "held": base[slice_idx],
            "freed": apply_sections(base[slice_idx], new_word, be),
        },
        actual={
            "held": held_snap.bore_outdata,
            "freed": freed_snap.bore_outdata,
        },
    )
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-CANCEL-RESET")
async def test_random_cancel_reset(uca_bitmapcache_env, ut_check, uca_bitmapcache_ut_seed):
    """Random pre-reset state, reset hold length and retained array readback."""
    env = uca_bitmapcache_env
    ut_seed = uca_bitmapcache_ut_seed
    rng = random.Random(ut_seed)
    await env.reset()
    ref = RefCache()
    groups = rng.sample(range(32), 2)
    for g in groups:
        await random_fill_group(env, ref, rng, g)
    nq = rng.randint(0, 2)
    for _ in range(nq):
        g = rng.choice(groups)
        lane = rng.randrange(4)
        tag = make_tag(ref.tag[g][lane], g, byte_sel=rng.randrange(8))
        order = rng.randrange(256)
        env.set_inputs(
            io_req_valid=1,
            io_req_bits_order=order,
            io_req_bits_tag=tag,
            io_resp_ready=0,
        )
        s = await env.cycle()
        assert s.request_ready == 1
    env.set_inputs(io_req_valid=0)
    env.set_inputs(reset=1)
    reset_exp, reset_act = [], []
    for _ in range(rng.randint(1, 3)):
        s = await env.cycle()
        reset_exp.append((0, 1))
        reset_act.append((s.response_valid, s.request_ready))
    ref.reset()
    g = rng.choice(groups)
    lane = rng.randrange(4)
    qtag = make_tag(
        ref.tag[g][lane], g, byte_sel=rng.randrange(8), low3=rng.randrange(8)
    )
    order = rng.randrange(256)
    env.set_inputs(
        reset=0,
        io_req_valid=1,
        io_req_bits_order=order,
        io_req_bits_tag=qtag,
        io_resp_ready=0,
    )
    acc = await env.cycle()
    env.set_inputs(io_req_valid=0, io_resp_ready=1)
    rep = None
    for _ in range(8):
        s = await env.cycle()
        if s.response_valid:
            rep = s
            break
    env.set_inputs(io_resp_ready=0)
    assert rep is not None
    ut_check(
        "M-CR-ACCEPT",
        expected={"reset": reset_exp, "accept_ready": 1},
        actual={"reset": reset_act, "accept_ready": acc.request_ready},
    )
    ut_check(
        "M-CR-CLEAR",
        expected=ref.expected_reply(order, qtag),
        actual=reply_tuple(rep),
    )
    for g in groups:
        words = await read_slices(env, g)
        ut_check(
            "M-CR-CLEAR",
            expected=[ref.expected_bist_word(g, i) for i in range(4)],
            actual=words,
        )
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-CANCEL-FLUSH")
async def test_random_cancel_flush(uca_bitmapcache_env, ut_check, uca_bitmapcache_ut_seed):
    """Random flush source subsets, in-flight depths and same-edge entry."""
    env = uca_bitmapcache_env
    ut_seed = uca_bitmapcache_ut_seed
    rng = random.Random(ut_seed)
    await env.reset()
    ref = RefCache()
    groups = rng.sample(range(32), 3)
    for g in groups:
        for _ in range(rng.randint(1, 4)):
            tag = make_tag(
                rng.randrange(1, 1 << 25),
                g,
                byte_sel=rng.randrange(8),
                low3=rng.randrange(8),
            )
            data = rng.getrandbits(64)
            await env.fill(tag, data)
            ref.fill(tag, data)
    sources = [
        "io_sfence_valid",
        "io_csr_satp_changed",
        "io_csr_vsatp_changed",
        "io_csr_hgatp_changed",
        "io_csr_priv_virtChanged",
    ]
    edge_exp, edge_act = [], []
    retain_exp, retain_act = [], []
    for _ in range(5):
        depth = rng.randint(0, 2)
        for _ in range(depth):
            g = rng.choice(groups)
            lanes = [l for l in range(4) if ref.valid[g][l]]
            lane = rng.choice(lanes)
            tag = make_tag(
                ref.tag[g][lane], g, byte_sel=rng.randrange(8), low3=rng.randrange(8)
            )
            order = rng.randrange(256)
            env.set_inputs(
                io_req_valid=1,
                io_req_bits_order=order,
                io_req_bits_tag=tag,
                io_resp_ready=0,
            )
            s = await env.cycle()
            assert s.request_ready == 1
        env.set_inputs(io_req_valid=0)
        chosen = rng.sample(sources, rng.randint(1, 2))
        same_edge = depth < 2 and rng.random() < 0.5
        if same_edge:
            g = rng.choice(groups)
            lanes = [l for l in range(4) if ref.valid[g][l]]
            lane = rng.choice(lanes)
            qtag = make_tag(
                ref.tag[g][lane], g, byte_sel=rng.randrange(8), low3=rng.randrange(8)
            )
            order = rng.randrange(256)
            env.set_inputs(
                io_req_valid=1, io_req_bits_order=order, io_req_bits_tag=qtag
            )
        env.set_inputs(**{src: 1 for src in chosen})
        flush_snap = await env.cycle()
        exp_ready = 0 if depth == 2 else 1
        env.set_inputs(io_req_valid=0, **{src: 0 for src in sources})
        valid_after = []
        for _ in range(3):
            s = await env.cycle()
            valid_after.append(s.response_valid)
        edge_exp.append((exp_ready, [0, 0, 0]))
        edge_act.append((flush_snap.request_ready, valid_after))
        for _ in range(2):
            g = rng.choice(groups)
            lanes = [l for l in range(4) if ref.valid[g][l]]
            lane = rng.choice(lanes)
            qtag = make_tag(
                ref.tag[g][lane], g, byte_sel=rng.randrange(8), low3=rng.randrange(8)
            )
            order = rng.randrange(256)
            snap = await query_once(env, order, qtag)
            retain_exp.append(ref.expected_reply(order, qtag))
            retain_act.append(reply_tuple(snap))
    ut_check("M-CF-EDGE", expected=edge_exp, actual=edge_act)
    ut_check("M-CF-SOURCE", expected=edge_exp, actual=edge_act)
    ut_check("M-CF-RETAIN", expected=retain_exp, actual=retain_act)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-CANCEL-BCLEAR")
async def test_random_cancel_bclear(uca_bitmapcache_env, ut_check, uca_bitmapcache_ut_seed):
    """Random clear-table histories with in-flight replies and same-edge races."""
    env = uca_bitmapcache_env
    ut_seed = uca_bitmapcache_ut_seed
    rng = random.Random(ut_seed)
    await env.reset()
    ref = RefCache()
    groups = rng.sample(range(32), 2)
    for g in groups:
        await random_fill_group(env, ref, rng, g)
    reply_exp, reply_act = [], []
    clear_exp, clear_act = [], []
    fill_exp, fill_act = [], []
    for _ in range(4):
        for _ in range(rng.randint(1, 4)):
            g = rng.choice(groups)
            tag = make_tag(
                rng.randrange(1, 1 << 25),
                g,
                byte_sel=rng.randrange(8),
                low3=rng.randrange(8),
            )
            data = rng.getrandbits(64)
            await env.fill(tag, data)
            ref.fill(tag, data)
        pending = []
        valid_pairs = [
            (g, l)
            for g in groups
            for l in range(4)
            if ref.valid[g][l]
        ]
        nq = rng.randint(0, 2)
        for _ in range(nq):
            g, lane = rng.choice(valid_pairs)
            qtag = make_tag(
                ref.tag[g][lane], g, byte_sel=rng.randrange(8), low3=rng.randrange(8)
            )
            order = rng.randrange(256)
            pending.append(ref.expected_reply(order, qtag))
            env.set_inputs(
                io_req_valid=1,
                io_req_bits_order=order,
                io_req_bits_tag=qtag,
                io_resp_ready=0,
            )
            s = await env.cycle()
            assert s.request_ready == 1
        env.set_inputs(io_req_valid=0)
        same_fill = rng.random() < 0.4
        same_query = (not same_fill) and nq < 2 and rng.random() < 0.4
        fg = ftag = fdata = None
        if same_query:
            g, lane = rng.choice(valid_pairs)
            qtag = make_tag(
                ref.tag[g][lane], g, byte_sel=rng.randrange(8), low3=rng.randrange(8)
            )
            order = rng.randrange(256)
            pending.append(ref.expected_reply(order, qtag))
            env.set_inputs(
                io_req_valid=1, io_req_bits_order=order, io_req_bits_tag=qtag
            )
        if same_fill:
            fg = rng.choice(groups)
            ftag = make_tag(
                rng.randrange(1, 1 << 25),
                fg,
                byte_sel=rng.randrange(8),
                low3=rng.randrange(8),
            )
            fdata = rng.getrandbits(64)
            env.set_inputs(
                io_refill_valid=1,
                io_refill_bits_tag=ftag,
                io_refill_bits_data=fdata,
            )
        env.set_inputs(io_csr_mbmc_BCLEAR=1)
        await env.cycle()
        env.set_inputs(io_csr_mbmc_BCLEAR=0, io_req_valid=0, io_refill_valid=0)
        if same_fill:
            ref.bclear_fill(ftag, fdata)
        else:
            ref.bclear()
        env.set_inputs(io_resp_ready=1)
        got = []
        for _ in range(12):
            if len(got) >= len(pending):
                break
            s = await env.cycle()
            if s.response_valid:
                got.append(reply_tuple(s))
        env.set_inputs(io_resp_ready=0)
        reply_exp.extend(pending)
        reply_act.extend(got)
        for _ in range(2):
            g = rng.choice(groups)
            lane = rng.randrange(4)
            qtag = make_tag(
                ref.tag[g][lane], g, byte_sel=rng.randrange(8), low3=rng.randrange(8)
            )
            order = rng.randrange(256)
            snap = await query_once(env, order, qtag)
            clear_exp.append(ref.expected_reply(order, qtag))
            clear_act.append(reply_tuple(snap))
        if same_fill:
            words = await read_slices(env, fg)
            fill_exp.append([ref.expected_bist_word(fg, i) for i in range(4)])
            fill_act.append(words)
    ut_check("M-CB-REPLY", expected=reply_exp, actual=reply_act)
    ut_check("M-CB-CLEAR", expected=clear_exp, actual=clear_act)
    if fill_exp:
        ut_check("M-CB-FILL", expected=fill_exp, actual=fill_act)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-TEST-CMD")
async def test_random_test_cmd(uca_bitmapcache_env, ut_check, uca_bitmapcache_ut_seed):
    """Random legal/illegal command sequences, ack timing and address-latch rules."""
    env = uca_bitmapcache_env
    ut_seed = uca_bitmapcache_ut_seed
    rng = random.Random(ut_seed)
    await env.reset()
    rows = [0, 1, 2]
    raw = [[rng.getrandbits(90) for _ in range(4)] for _ in rows]
    for r in rows:
        for s, arr in enumerate(ARRAY_IDS):
            await bist_write_raw(env, arr, r, raw[r][s], be=3, cg=1)
    ack_exp, ack_act = [], []
    latch_exp, latch_act = [], []
    addr_exp, addr_act = [], []
    for _ in range(8):
        target_row = rng.choice(rows)
        other_row = rng.choice([r for r in rows if r != target_row])
        addr_rd = target_row | (32 if rng.random() < 0.5 else 0)
        ordinary_addr = other_row | (32 if rng.random() < 0.5 else 0)
        array_id = rng.choice(ARRAY_IDS + (0x00, 0x20, 0x2C, 0x3F))
        all_ = 1 if rng.random() < 0.3 else 0
        legal = array_id in ARRAY_IDS
        activated = bool(all_) or legal
        mode = rng.choice(("write", "write", "write", "noop", "read"))
        be = rng.randrange(4)
        word = rng.getrandbits(90)
        if mode == "read":
            array_id = rng.choice(ARRAY_IDS)
            all_ = 1 if rng.random() < 0.3 else 0
            s0, s1, s2, s3 = await run_bist_read_traj(
                env, array_id, addr_rd, all_=all_
            )
            ack_exp.append([0, 1, 0])
            ack_act.append([s0.bore_ack, s1.bore_ack, s2.bore_ack])
            selected = ARRAY_IDS.index(array_id)
            addr_exp.append(raw[target_row][selected])
            addr_act.append(s3.bore_outdata)
            continue
        writeen = 1 if mode == "write" else 0
        s0, s1, s2 = await run_bist_cmd(
            env,
            array=array_id,
            all_=all_,
            req=1,
            readen=0,
            writeen=writeen,
            be=be,
            addr=ordinary_addr,
            addr_rd=addr_rd,
            indata=word,
        )
        ack_exp.append([0, 1, 0])
        ack_act.append([s0.bore_ack, s1.bore_ack, s2.bore_ack])
        if mode == "write" and activated:
            slices = range(4) if all_ else (ARRAY_IDS.index(array_id),)
            for s in slices:
                raw[target_row][s] = apply_sections(raw[target_row][s], word, be)
        check_slice = rng.randrange(4)
        _, snap_t = await bist_read_raw(env, ARRAY_IDS[check_slice], target_row)
        _, snap_o = await bist_read_raw(env, ARRAY_IDS[check_slice], other_row)
        latch_exp.extend(
            [raw[target_row][check_slice], raw[other_row][check_slice]]
        )
        latch_act.extend([snap_t.bore_outdata, snap_o.bore_outdata])
        if mode == "write":
            addr_exp.append(raw[target_row][check_slice])
            addr_act.append(snap_t.bore_outdata)
    ut_check("M-TC-ACTIVATE", expected=ack_exp, actual=ack_act)
    ut_check("M-TC-LATCH", expected=latch_exp, actual=latch_act)
    if addr_exp:
        ut_check("M-TC-ADDR", expected=addr_exp, actual=addr_act)
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-TEST-ACCESS")
async def test_random_test_access(uca_bitmapcache_env, ut_check, uca_bitmapcache_ut_seed):
    """Random BIST masks, holds, broadcast, readback and registered address."""
    env = uca_bitmapcache_env
    ut_seed = uca_bitmapcache_ut_seed
    rng = random.Random(ut_seed)
    await env.reset()
    rows = [0, 1, 2]
    raw = [[rng.getrandbits(90) for _ in range(4)] for _ in rows]
    for r in rows:
        for s, arr in enumerate(ARRAY_IDS):
            await bist_write_raw(env, arr, r, raw[r][s], be=3, cg=1)
    write_exp, write_act = [], []
    mux_exp, mux_act = [], []
    for _ in range(8):
        row = rng.choice(rows)
        addr_rd = row | (32 if rng.random() < 0.5 else 0)
        be = rng.randrange(4)
        word = rng.getrandbits(90)
        all_ = 1 if rng.random() < 0.25 else 0
        slice_idx = rng.randrange(4)
        holds = [1 if rng.random() < 0.3 else 0 for _ in range(4)]
        env.set_inputs(**{port: h for port, h in zip(HOLD_PORTS, holds)})
        await bist_write_raw(
            env, ARRAY_IDS[slice_idx], row, word, be=be, all_=all_, cg=1
        )
        env.set_inputs(**{port: 0 for port in HOLD_PORTS})
        targets = range(4) if all_ else (slice_idx,)
        for s in targets:
            if not holds[s]:
                raw[row][s] = apply_sections(raw[row][s], word, be)
        words = await read_slices(env, row)
        write_exp.append([raw[row][s] for s in range(4)])
        write_act.append(words)
        rs = rng.randrange(4)
        rall = 1 if rng.random() < 0.25 else 0
        _, snap = await bist_read_raw(env, ARRAY_IDS[rs], row, all_=rall)
        mux_exp.append(raw[row][rs])
        mux_act.append(snap.bore_outdata)
    _, nomatch = await bist_read_raw(env, 0x00, rows[0], all_=1)
    mux_exp.append(0)
    mux_act.append(nomatch.bore_outdata)
    row_a, row_b = rng.sample(rows, 2)
    slice_idx = rng.randrange(4)
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(
            array=ARRAY_IDS[slice_idx], req=1, readen=1, addr_rd=row_a
        ),
    )
    await env.cycle()
    env.set_inputs(
        cg_bore_cgen=1,
        **bist_inputs(
            array=ARRAY_IDS[slice_idx], req=0, readen=0, addr_rd=row_b
        ),
    )
    v1 = await env.cycle()
    await env.cycle()
    v3 = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    ut_check("M-TA-WRITE", expected=write_exp, actual=write_act)
    ut_check("M-TA-MUX", expected=mux_exp, actual=mux_act)
    ut_check(
        "M-TA-READ",
        expected={"registered": raw[row_a][slice_idx], "ack": 1},
        actual={"registered": v3.bore_outdata, "ack": v1.bore_ack},
    )
    result = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert result["inflight"] == 0
