"""Constrained-random real-DUT scenarios for PTWFilter_1.

Each case derives its deterministic random program from the task seed
(``toffee_ut_seed``), drives legal transactions through the public
environment and compares every sampled edge with the independent model in
``suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.oracle`` through the ``ut_check`` Scoreboard path.
"""

import random

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_dtlb.checker import PTWFilterChecker
from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.oracle import LIVE_CTX, OracleHarness, ctx_with, make_reply, submit
from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.transactions import CtxInput, CycleInputs

GROUP_LANES = {"A": (0, 1, 2, 3), "B": (4, 5), "C": (6, 7, 8)}
EVENT_FIELDS = (
    "sfence_valid",
    "satp_changed",
    "vsatp_changed",
    "hgatp_changed",
    "priv_virt_changed",
)


def cyc(*, submits=(), reply=None, ctx=LIVE_CTX, walk_ready=0, reset=0):
    return CycleInputs(
        submits=tuple(submits),
        reply=reply,
        ctx=ctx,
        walk_ready=walk_ready,
        reset=reset,
    )


def _seed(request):
    return int(request.config.getoption("toffee_ut_seed"))


def _rng(request, salt):
    return random.Random(_seed(request) * 1000003 + salt)


def _random_ctx(rng):
    return CtxInput(
        satp_asid=rng.getrandbits(16),
        vsatp_asid=rng.getrandbits(16),
        hgatp_vmid=rng.getrandbits(16),
    )


def _reply_mode(
    mode,
    key,
    ctx,
    *,
    s1_level=3,
    s2_level=3,
    s1_n=0,
    s2_n=0,
    s1_tag=None,
    s2_tag=None,
    s1_asid=None,
    s1_vmid=None,
    s2_vmid=None,
    perm_g=0,
    valididx=0xFF,
    addr_low=None,
    extra=None,
):
    if mode == 0:
        ctx_kw = {"s1_asid": ctx.satp_asid if s1_asid is None else s1_asid}
    elif mode == 2:
        if s2_vmid is None:
            s2_vmid = ctx.hgatp_vmid & 0x3FFF
        ctx_kw = {"s2_vmid": s2_vmid}
    else:
        if s1_vmid is None:
            s1_vmid = ctx.hgatp_vmid & 0x3FFF
        ctx_kw = {
            "s1_asid": ctx.vsatp_asid if s1_asid is None else s1_asid,
            "s1_vmid": s1_vmid,
        }
    return make_reply(
        mode,
        key,
        s1_level=s1_level,
        s2_level=s2_level,
        s1_n=s1_n,
        s2_n=s2_n,
        s1_tag=s1_tag,
        s2_tag=s2_tag,
        perm_g=perm_g,
        valididx=valididx,
        addr_low=addr_low,
        extra=extra,
        **ctx_kw,
    )


def _matching_reply(rng, key, mode, ctx):
    level = rng.randrange(4)
    return _reply_mode(
        mode,
        key,
        ctx,
        s1_level=level,
        s2_level=level,
        s1_n=rng.getrandbits(1),
        s2_n=rng.getrandbits(1),
        perm_g=rng.getrandbits(1),
        valididx=0xFF,
    )


def _miss_reply(rng, key, mode, ctx):
    level = rng.randrange(4)
    if mode == 2:
        s2_tag = key ^ (1 << rng.randrange(27, 38))
        return _reply_mode(
            mode,
            key,
            ctx,
            s1_level=level,
            s2_level=level,
            s2_tag=s2_tag,
            valididx=rng.getrandbits(8),
        )
    s1_tag = ((key >> 3) & ((1 << 35) - 1)) ^ (1 << rng.randrange(24, 35))
    return _reply_mode(
        mode,
        key,
        ctx,
        s1_level=level,
        s2_level=level,
        s1_tag=s1_tag,
        valididx=rng.getrandbits(8),
    )


@pytest.mark.random
@pytest.mark.scenario("SC-SEND-ALLOC")
async def test_random_send_alloc_dedup_parallel_props(uca_ptwfilter_dtlb_env, ut_check, request):
    env = uca_ptwfilter_dtlb_env
    rng = _rng(request, 101)
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    for _round in range(3):
        await h.reset()
        keys = []
        prev_a = ()
        for _step in range(14):
            submits_list = []
            if rng.random() < 0.8:
                count = rng.choice((1, 1, 2, 2, 3, 4))
                lanes = rng.sample(range(9), count)
                if rng.random() < 0.45:
                    if keys and rng.random() < 0.5:
                        shared_key, shared_mode = rng.choice(keys)
                    else:
                        shared_key, shared_mode = rng.getrandbits(38), rng.randrange(4)
                    keys.append((shared_key, shared_mode))
                    for lane in lanes:
                        submits_list.append(
                            submit(
                                lane,
                                shared_key,
                                shared_mode,
                                rng.getrandbits(1),
                                rng.getrandbits(1),
                            )
                        )
                else:
                    for lane in lanes:
                        if keys and rng.random() < 0.3:
                            key, mode = rng.choice(keys)
                        else:
                            key, mode = rng.getrandbits(38), rng.randrange(4)
                            keys.append((key, mode))
                        submits_list.append(
                            submit(
                                lane,
                                key,
                                mode,
                                rng.getrandbits(1),
                                rng.getrandbits(1),
                            )
                        )
            reply = None
            if keys and rng.random() < 0.35:
                key, mode = rng.choice(keys)
                if rng.random() < 0.7:
                    reply = _matching_reply(rng, key, mode, LIVE_CTX)
                else:
                    reply = _miss_reply(rng, key, mode, LIVE_CTX)
            walk_ready = 1 if rng.random() < 0.3 else 0
            checks = [("walk", "M-SEND-SLOTMAP")]
            if prev_a:
                checks.append(("hint_req", "M-SEND-SLOTMAP", prev_a))
            checks.extend(
                (
                    ("fill", "M-SEND-PROPS"),
                    ("fill_attrs", "M-SEND-PROPS"),
                    ("fill_payload", "M-SEND-PROPS"),
                )
            )
            await h.step(
                cyc(
                    submits=tuple(submits_list),
                    reply=reply,
                    ctx=LIVE_CTX,
                    walk_ready=walk_ready,
                ),
                checks,
            )
            prev_a = tuple(sorted(r.lane for r in submits_list if r.lane < 3))
        for _step in range(2):
            checks = [("walk", "M-SEND-SLOTMAP")]
            if prev_a:
                checks.append(("hint_req", "M-SEND-SLOTMAP", prev_a))
            checks.extend(
                (
                    ("fill", "M-SEND-PROPS"),
                    ("fill_attrs", "M-SEND-PROPS"),
                    ("fill_payload", "M-SEND-PROPS"),
                )
            )
            await h.step(cyc(ctx=LIVE_CTX), checks)
            prev_a = ()


@pytest.mark.random
@pytest.mark.scenario("SC-SEND-ARB")
async def test_random_send_arb_round_robin(uca_ptwfilter_dtlb_env, ut_check, request):
    env = uca_ptwfilter_dtlb_env
    rng = _rng(request, 102)
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    for _round in range(3):
        await h.reset()
        prev_a = ()
        for _step in range(14):
            submits_list = []
            if rng.random() < 0.75:
                chosen = [g for g in ("A", "B", "C") if rng.random() < 0.65]
                if not chosen and rng.random() < 0.5:
                    chosen = [rng.choice(("A", "B", "C"))]
                for g in chosen:
                    lane = rng.choice(GROUP_LANES[g])
                    submits_list.append(
                        submit(
                            lane,
                            rng.getrandbits(38),
                            rng.randrange(4),
                            rng.getrandbits(1),
                            rng.getrandbits(1),
                        )
                    )
            walk_ready = 1 if rng.random() < 0.45 else 0
            checks = [("walk", "M-SEND-GROUP-LOWEST")]
            if prev_a:
                checks.append(("hint_req", "M-HINT-REQ-ID", prev_a))
            if walk_ready:
                checks.append(("accept", "M-SEND-HANDSHAKE"))
            await h.step(
                cyc(
                    submits=tuple(submits_list),
                    ctx=LIVE_CTX,
                    walk_ready=walk_ready,
                ),
                checks,
            )
            prev_a = tuple(sorted(r.lane for r in submits_list if r.lane < 3))
        for _step in range(4):
            checks = [("walk", "M-SEND-GROUP-LOWEST"), ("accept", "M-SEND-HANDSHAKE")]
            if prev_a:
                checks.append(("hint_req", "M-HINT-REQ-ID", prev_a))
            await h.step(cyc(ctx=LIVE_CTX, walk_ready=1), checks)
            prev_a = ()


@pytest.mark.random
@pytest.mark.scenario("SC-SEND-WAIT")
async def test_random_send_wait_backpressure_reselect(uca_ptwfilter_dtlb_env, ut_check, request):
    env = uca_ptwfilter_dtlb_env
    rng = _rng(request, 103)
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    for _round in range(3):
        await h.reset()
        await h.step(cyc(ctx=LIVE_CTX), [("walk", "M-WAIT-EMPTY")])
        keys = []
        prev_a = ()
        for _step in range(16):
            submits_list = []
            if rng.random() < 0.75:
                lanes = rng.sample(range(9), rng.randint(1, 3))
                for lane in lanes:
                    if keys and rng.random() < 0.35:
                        key, mode = rng.choice(keys)
                    else:
                        key, mode = rng.getrandbits(38), rng.randrange(4)
                        keys.append((key, mode))
                    submits_list.append(
                        submit(
                            lane,
                            key,
                            mode,
                            rng.getrandbits(1),
                            rng.getrandbits(1),
                        )
                    )
            reply = None
            if keys and rng.random() < 0.25:
                key, mode = rng.choice(keys)
                reply = _matching_reply(rng, key, mode, LIVE_CTX)
            walk_ready = 1 if rng.random() < 0.25 else 0
            checks = [("walk", "M-WAIT-RESELECT")]
            if prev_a:
                checks.append(("hint_req", "M-WAIT-FULL", prev_a))
            if walk_ready:
                checks.append(("accept", "M-WAIT-RECOVER"))
            await h.step(
                cyc(
                    submits=tuple(submits_list),
                    reply=reply,
                    ctx=LIVE_CTX,
                    walk_ready=walk_ready,
                ),
                checks,
            )
            prev_a = tuple(sorted(r.lane for r in submits_list if r.lane < 3))
        for _step in range(3):
            checks = [("walk", "M-WAIT-RESELECT"), ("accept", "M-WAIT-RECOVER")]
            if prev_a:
                checks.append(("hint_req", "M-WAIT-FULL", prev_a))
            await h.step(cyc(ctx=LIVE_CTX, walk_ready=1), checks)
            prev_a = ()


@pytest.mark.random
@pytest.mark.scenario("SC-FILL-MATCH")
async def test_random_fill_match_modes_levels_live_ctx(uca_ptwfilter_dtlb_env, ut_check, request):
    env = uca_ptwfilter_dtlb_env
    rng = _rng(request, 104)
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    for _iter in range(24):
        await h.reset()
        mode = rng.randrange(4)
        key = rng.getrandbits(38)
        lane = rng.randrange(9)
        ctx0 = _random_ctx(rng)
        live_change = rng.random() < 0.35
        ctx1 = _random_ctx(rng) if live_change else ctx0
        handshake = rng.random() < 0.45
        await h.step(
            cyc(
                submits=(
                    submit(
                        lane,
                        key,
                        mode,
                        rng.getrandbits(1),
                        rng.getrandbits(1),
                    ),
                ),
                ctx=ctx0,
            )
        )
        if handshake:
            await h.step(cyc(walk_ready=1, ctx=ctx0))
        mismatch = rng.random() < 0.15
        reply_mode = (mode + 1 + rng.randrange(3)) % 4 if mismatch else mode
        level = rng.randrange(4)
        s1_tag = ((key >> 3) & ((1 << 35) - 1)) ^ (
            (1 << rng.randrange(35)) if rng.random() < 0.5 else 0
        )
        s2_tag = key ^ ((1 << rng.randrange(38)) if rng.random() < 0.5 else 0)
        addr_low = (key & 7) ^ (rng.randrange(8) if rng.random() < 0.5 else 0)
        valididx = rng.getrandbits(8)
        perm_g = rng.getrandbits(1)
        s1_asid = None
        s1_vmid = None
        s2_vmid = None
        if rng.random() < 0.25:
            if reply_mode == 2:
                s2_vmid = (ctx1.hgatp_vmid & 0x3FFF) ^ 0x3FFF
            elif reply_mode == 0:
                s1_asid = ctx1.satp_asid ^ 0xFFFF
            else:
                if rng.getrandbits(1):
                    s1_asid = ctx1.vsatp_asid ^ 0xFFFF
                else:
                    s1_vmid = (ctx1.hgatp_vmid & 0x3FFF) ^ 0x3FFF
        reply = _reply_mode(
            reply_mode,
            key,
            ctx1,
            s1_level=level,
            s2_level=level,
            s1_n=rng.getrandbits(1),
            s2_n=rng.getrandbits(1),
            s1_tag=s1_tag,
            s2_tag=s2_tag,
            s1_asid=s1_asid,
            s1_vmid=s1_vmid,
            s2_vmid=s2_vmid,
            perm_g=perm_g,
            valididx=valididx,
            addr_low=addr_low,
        )
        if mismatch:
            mid = "M-FILL-MODE-MISMATCH"
        elif live_change:
            mid = "M-FILL-LIVE-CTX"
        elif not handshake:
            mid = "M-FILL-NOSENT"
        elif mode == 0:
            mid = "M-FILL-MODE0"
        elif mode == 2:
            mid = "M-FILL-MODE2"
        elif mode == 3 and level == 0:
            mid = "M-FILL-MODE3-LEVEL0"
        else:
            mid = "M-FILL-MODE13"
        await h.step(cyc(reply=reply, ctx=ctx1))
        await h.step(cyc(ctx=ctx1), [("fill", mid)])
        await h.step(cyc(ctx=ctx1), [("fill", mid)])


def _broadcast_reply(rng, key, mode, ctx, hit):
    level = rng.randrange(4)
    extra = {}
    for name in ("s1_pf", "s1_af", "s2_gpf", "s2_gaf"):
        if rng.random() < 0.25:
            extra[name] = 1
    if hit:
        return _reply_mode(
            mode,
            key,
            ctx,
            s1_level=level,
            s2_level=level,
            s1_n=rng.getrandbits(1),
            s2_n=rng.getrandbits(1),
            perm_g=rng.getrandbits(1),
            valididx=0xFF,
            extra=extra,
        )
    if mode == 2:
        s2_tag = key ^ (1 << rng.randrange(27, 38))
        return _reply_mode(
            mode,
            key,
            ctx,
            s1_level=level,
            s2_level=level,
            s2_tag=s2_tag,
            extra=extra,
        )
    s1_tag = ((key >> 3) & ((1 << 35) - 1)) ^ (1 << rng.randrange(24, 35))
    return _reply_mode(
        mode,
        key,
        ctx,
        s1_level=level,
        s2_level=level,
        s1_tag=s1_tag,
        extra=extra,
    )


@pytest.mark.random
@pytest.mark.scenario("SC-FILL-BROADCAST")
async def test_random_fill_broadcast_groups_attrs(uca_ptwfilter_dtlb_env, ut_check, request):
    env = uca_ptwfilter_dtlb_env
    rng = _rng(request, 105)
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)

    def checks_for(is_hit):
        if is_hit:
            return [
                ("fill", "M-FILL-HIT-VECTOR"),
                ("fill_attrs", "M-FILL-ATTRIB-GPA"),
                ("fill_prefetch", "M-FILL-ATTRIB-PREFETCH"),
                ("fill_payload", "M-FILL-PAYLOAD"),
            ]
        return [("fill", "M-FILL-MISS")]

    for _iter in range(20):
        await h.reset()
        mode = rng.randrange(4)
        key = rng.getrandbits(38)
        ctx = LIVE_CTX
        chosen_groups = [g for g in ("A", "B", "C") if rng.random() < 0.6]
        if not chosen_groups:
            chosen_groups = [rng.choice(("A", "B", "C"))]
        submits_list = []
        used_lanes = set()
        for g in chosen_groups:
            lanes = GROUP_LANES[g]
            count = rng.randint(1, min(2, len(lanes)))
            for lane in rng.sample(lanes, count):
                submits_list.append(
                    submit(lane, key, mode, rng.getrandbits(1), rng.getrandbits(1))
                )
                used_lanes.add(lane)
        for _ in range(rng.randint(0, 3)):
            free = [lane for lane in range(9) if lane not in used_lanes]
            if not free:
                break
            lane = rng.choice(free)
            used_lanes.add(lane)
            other_key = rng.getrandbits(38)
            while other_key == key:
                other_key = rng.getrandbits(38)
            submits_list.append(
                submit(
                    lane,
                    other_key,
                    rng.randrange(4),
                    rng.getrandbits(1),
                    rng.getrandbits(1),
                )
            )
        await h.step(cyc(submits=tuple(submits_list), ctx=ctx))
        for _ in range(rng.randint(0, 2)):
            await h.step(cyc(walk_ready=1, ctx=ctx))
        hit = rng.random() < 0.75
        reply_plan = [(_broadcast_reply(rng, key, mode, ctx, hit), hit)]
        if rng.random() < 0.4:
            if not hit:
                second_key, second_mode, second_hit = key, mode, True
            else:
                second_key = rng.getrandbits(38)
                while second_key == key:
                    second_key = rng.getrandbits(38)
                second_mode = rng.randrange(4)
                second_hit = False
            reply_plan.append(
                (
                    _broadcast_reply(rng, second_key, second_mode, ctx, second_hit),
                    second_hit,
                )
            )
        await h.step(cyc(reply=reply_plan[0][0], ctx=ctx))
        pending = checks_for(reply_plan[0][1])
        for reply, reply_hit in reply_plan[1:]:
            await h.step(cyc(reply=reply, ctx=ctx), pending)
            pending = checks_for(reply_hit)
        await h.step(cyc(ctx=ctx), pending)
        await h.step(cyc(ctx=ctx), [("fill", "M-FILL-CONTINUOUS")])
        if any(hit_flag for _reply, hit_flag in reply_plan):
            re_lane = rng.randrange(9)
            await h.step(
                cyc(
                    submits=(
                        submit(
                            re_lane,
                            key,
                            mode,
                            rng.getrandbits(1),
                            rng.getrandbits(1),
                        ),
                    ),
                    ctx=ctx,
                )
            )
            release_checks = [("walk", "M-FILL-RELEASE")]
            if re_lane < 3:
                release_checks.append(("hint_req", "M-FILL-RELEASE", (re_lane,)))
            await h.step(cyc(ctx=ctx), release_checks)


@pytest.mark.random
@pytest.mark.scenario("SC-FILL-HINT")
async def test_random_fill_hint_fast_normal(uca_ptwfilter_dtlb_env, ut_check, request):
    env = uca_ptwfilter_dtlb_env
    rng = _rng(request, 106)
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    for _iter in range(24):
        await h.reset()
        mode = rng.randrange(4)
        key = rng.getrandbits(38)
        slot_group = rng.choice(("A", "A", "B", "C"))
        lane = rng.choice(GROUP_LANES[slot_group])
        submits_list = [
            submit(lane, key, mode, rng.getrandbits(1), rng.getrandbits(1))
        ]
        used = {lane}
        if rng.random() < 0.5:
            other = rng.choice([item for item in range(9) if item not in used])
            dkey = rng.getrandbits(38)
            while dkey == key:
                dkey = rng.getrandbits(38)
            submits_list.append(
                submit(
                    other,
                    dkey,
                    rng.randrange(4),
                    rng.getrandbits(1),
                    rng.getrandbits(1),
                )
            )
        await h.step(cyc(submits=tuple(submits_list), ctx=LIVE_CTX))
        if rng.random() < 0.4:
            await h.step(cyc(walk_ready=1, ctx=LIVE_CTX))
        variant = rng.choice(("agree_hit", "agree_hit", "fast_only", "slow_only", "miss"))
        level = rng.randrange(4)
        s1_n = rng.getrandbits(1)
        s2_n = rng.getrandbits(1)
        perm_g = rng.getrandbits(1)
        s1_tag = None
        s2_tag = None
        addr_low = key & 7
        s1_asid = None
        s1_vmid = None
        s2_vmid = None
        if variant == "fast_only":
            if mode == 2:
                s2_vmid = (LIVE_CTX.hgatp_vmid & 0x3FFF) ^ 0x3FFF
            elif mode == 0:
                s1_asid = LIVE_CTX.satp_asid ^ 0xFFFF
                perm_g = 0
            else:
                s1_asid = LIVE_CTX.vsatp_asid ^ 0xFFFF
                perm_g = 0
        elif variant == "slow_only":
            level = 3
            if mode == 2:
                s2_tag = key ^ 1
            else:
                addr_low = (key & 7) ^ 1
        elif variant == "miss":
            if mode == 2:
                s2_tag = key ^ (1 << rng.randrange(27, 38))
            else:
                s1_tag = ((key >> 3) & ((1 << 35) - 1)) ^ (
                    1 << rng.randrange(24, 35)
                )
        reply = _reply_mode(
            mode,
            key,
            LIVE_CTX,
            s1_level=level,
            s2_level=level,
            s1_n=s1_n,
            s2_n=s2_n,
            s1_tag=s1_tag,
            s2_tag=s2_tag,
            s1_asid=s1_asid,
            s1_vmid=s1_vmid,
            s2_vmid=s2_vmid,
            perm_g=perm_g,
            valididx=0xFF,
            addr_low=addr_low,
        )
        pre_event = rng.choice((0, 0, 0, 1, 2))
        if pre_event == 2:
            await h.step(cyc(ctx=ctx_with(LIVE_CTX, sfence_valid=1)))
            await h.step(cyc(ctx=LIVE_CTX), [("fill", "M-FASTHINT-SCOPE")])
        elif pre_event == 1:
            await h.step(cyc(ctx=ctx_with(LIVE_CTX, satp_changed=1)))
        await h.step(cyc(reply=reply, ctx=LIVE_CTX))
        await h.step(
            cyc(ctx=LIVE_CTX),
            [
                ("fill", "M-FASTHINT-SCOPE"),
                ("fast", "M-FASTHINT-VALID"),
                ("fast", "M-FASTHINT-KEY"),
                ("fast", "M-FASTHINT-SCOPE"),
            ],
        )
        await h.step(
            cyc(ctx=LIVE_CTX),
            [
                ("fill", "M-FASTHINT-SCOPE"),
                ("hint_resp", "M-HINT-RESP"),
                ("hint_resp", "M-HINT-REPLAY"),
                ("fast", "M-FASTHINT-VALID"),
            ],
        )


@pytest.mark.random
@pytest.mark.scenario("SC-CLEAR-EVENT")
async def test_random_clear_event_sequences(uca_ptwfilter_dtlb_env, ut_check, request):
    env = uca_ptwfilter_dtlb_env
    rng = _rng(request, 107)
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    for i in range(20):
        await h.reset()
        keys = []
        id_only = i % 4 == 3
        if id_only:
            mid = "M-CLEAR-IDONLY"
        elif i % 5 == 2:
            mid = "M-CLEAR-CONT"
        elif i % 5 == 4:
            mid = "M-CLEAR-RRHIST"
        else:
            mid = "M-CLEAR-FIVE"
        prev_a = ()
        for _ in range(2):
            submits_list = []
            if rng.random() < 0.85:
                lanes = rng.sample(range(9), rng.randint(1, 3))
                for lane in lanes:
                    key, mode = rng.getrandbits(38), rng.randrange(4)
                    keys.append((key, mode))
                    submits_list.append(
                        submit(
                            lane,
                            key,
                            mode,
                            rng.getrandbits(1),
                            rng.getrandbits(1),
                        )
                    )
            walk_ready = 1 if rng.random() < 0.4 else 0
            checks = [("walk", mid), ("fill", mid)]
            if prev_a:
                checks.append(("hint_req", mid, prev_a))
            if walk_ready:
                checks.append(("accept", mid))
            await h.step(
                cyc(
                    submits=tuple(submits_list),
                    ctx=LIVE_CTX,
                    walk_ready=walk_ready,
                ),
                checks,
            )
            prev_a = tuple(sorted(r.lane for r in submits_list if r.lane < 3))
        if id_only:
            new_ctx = _random_ctx(rng)
            checks = [("walk", mid), ("fill", mid)]
            if prev_a:
                checks.append(("hint_req", mid, prev_a))
            await h.step(cyc(ctx=new_ctx), checks)
            prev_a = ()
            new_key, new_mode = rng.getrandbits(38), rng.randrange(4)
            await h.step(
                cyc(
                    submits=(submit(rng.randrange(9), new_key, new_mode),),
                    ctx=new_ctx,
                )
            )
            await h.step(
                cyc(reply=_matching_reply(rng, new_key, new_mode, new_ctx), ctx=new_ctx)
            )
            await h.step(cyc(ctx=new_ctx), [("fill", mid), ("walk", mid)])
            continue
        ev_count = 2 if (i % 5 == 2 or rng.random() < 0.45) else 1
        for ev_index in range(ev_count):
            ev = {}
            if ev_index == 0:
                ev[EVENT_FIELDS[i % 5]] = 1
            for field in EVENT_FIELDS:
                if field not in ev and rng.random() < 0.25:
                    ev[field] = 1
            ev_ctx = ctx_with(LIVE_CTX, **ev)
            checks = [("walk", mid), ("fill", mid)]
            if prev_a:
                checks.append(("hint_req", mid, prev_a))
            await h.step(cyc(ctx=ev_ctx), checks)
            prev_a = ()
            if rng.random() < 0.5:
                submits_list = []
                for lane in rng.sample(range(9), rng.randint(1, 2)):
                    key, mode = rng.getrandbits(38), rng.randrange(4)
                    keys.append((key, mode))
                    submits_list.append(
                        submit(
                            lane,
                            key,
                            mode,
                            rng.getrandbits(1),
                            rng.getrandbits(1),
                        )
                    )
                await h.step(
                    cyc(submits=tuple(submits_list), ctx=ev_ctx),
                    [("walk", mid), ("fill", mid)],
                )
        for _ in range(3):
            walk_ready = 1 if rng.random() < 0.4 else 0
            checks = [("walk", mid), ("fill", mid)]
            if walk_ready:
                checks.append(("accept", mid))
            await h.step(cyc(ctx=LIVE_CTX, walk_ready=walk_ready), checks)
        await h.step(cyc(ctx=LIVE_CTX), [("walk", mid), ("fill", mid)])
        old_key, old_mode = (
            rng.choice(keys) if keys else (rng.getrandbits(38), rng.randrange(4))
        )
        new_key = rng.getrandbits(38)
        while new_key == old_key:
            new_key = rng.getrandbits(38)
        new_mode = rng.randrange(4)
        new_lane = rng.randrange(9)
        await h.step(
            cyc(
                submits=(submit(new_lane, new_key, new_mode),),
                reply=_matching_reply(rng, old_key, old_mode, LIVE_CTX),
                ctx=LIVE_CTX,
            )
        )
        resend_checks = [
            ("fill", "M-CLEAR-RESEND"),
            ("walk", "M-CLEAR-RESEND"),
        ]
        if new_lane < 3:
            resend_checks.append(("hint_req", "M-CLEAR-RESEND", (new_lane,)))
        await h.step(cyc(ctx=LIVE_CTX), resend_checks)
        await h.step(
            cyc(reply=_matching_reply(rng, new_key, new_mode, LIVE_CTX), ctx=LIVE_CTX)
        )
        await h.step(
            cyc(ctx=LIVE_CTX),
            [("fill", "M-CLEAR-RESEND"), ("walk", "M-CLEAR-RESEND")],
        )


@pytest.mark.random
@pytest.mark.scenario("SC-CLEAR-OVERLAP")
async def test_random_clear_overlap_edges(uca_ptwfilter_dtlb_env, ut_check, request):
    env = uca_ptwfilter_dtlb_env
    rng = _rng(request, 108)
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    for _iter in range(16):
        await h.reset()
        keys = []
        plan_submits = {}
        for alloc_cycle in (0, 1):
            if alloc_cycle == 1 and rng.random() < 0.4:
                continue
            submits_list = []
            for lane in rng.sample(range(9), rng.randint(1, 3)):
                key, mode = rng.getrandbits(38), rng.randrange(4)
                keys.append((key, mode))
                submits_list.append(
                    submit(
                        lane,
                        key,
                        mode,
                        rng.getrandbits(1),
                        rng.getrandbits(1),
                    )
                )
            plan_submits[alloc_cycle] = submits_list
        event_cycle = rng.choice((2, 3))
        reply_cycle = event_cycle + rng.choice((-1, 0, 1, 2))
        total_cycles = max(event_cycle + 4, reply_cycle + 3)
        reply_key, reply_mode = rng.choice(keys)
        reply = _matching_reply(rng, reply_key, reply_mode, LIVE_CTX)
        event_kw = {}
        for field in EVENT_FIELDS:
            if rng.random() < 0.4:
                event_kw[field] = 1
        if not event_kw:
            event_kw[rng.choice(EVENT_FIELDS)] = 1
        for cycle_index in range(total_cycles):
            ctx = (
                ctx_with(LIVE_CTX, **event_kw)
                if cycle_index == event_cycle
                else LIVE_CTX
            )
            drive_reply = reply if cycle_index == reply_cycle else None
            walk_ready = 1 if rng.random() < 0.5 else 0
            if cycle_index == event_cycle + 2 and rng.random() < 0.7:
                walk_ready = 1
            checks = [
                ("walk", "M-CLEAR-PREPOST"),
                ("fill", "M-CLEAR-SAMEFILL"),
                ("fast", "M-CLEAR-SAMEFILL"),
            ]
            if cycle_index >= event_cycle + 3:
                checks.append(("walk", "M-CLEAR-NOABORT"))
            if walk_ready:
                checks.append(("accept", "M-CLEAR-PREPOST"))
            await h.step(
                cyc(
                    submits=tuple(plan_submits.get(cycle_index, ())),
                    reply=drive_reply,
                    ctx=ctx,
                    walk_ready=walk_ready,
                ),
                checks,
            )


@pytest.mark.random
@pytest.mark.scenario("SC-CLEAR-RESET")
async def test_random_clear_reset_recovery(uca_ptwfilter_dtlb_env, ut_check, request):
    env = uca_ptwfilter_dtlb_env
    rng = _rng(request, 109)
    checker = PTWFilterChecker(ut_check)
    h = OracleHarness(env, checker)
    for _iter in range(8):
        await h.reset()
        keys = []
        for _step in range(2):
            submits_list = []
            for lane in rng.sample(range(9), rng.randint(1, 3)):
                key, mode = rng.getrandbits(38), rng.randrange(4)
                keys.append((key, mode))
                submits_list.append(
                    submit(
                        lane,
                        key,
                        mode,
                        rng.getrandbits(1),
                        rng.getrandbits(1),
                    )
                )
            walk_ready = 1 if rng.random() < 0.5 else 0
            checks = [("walk", "M-RESET-ASYNC")]
            if walk_ready:
                checks.append(("accept", "M-RESET-ASYNC"))
            await h.step(
                cyc(
                    submits=tuple(submits_list),
                    ctx=LIVE_CTX,
                    walk_ready=walk_ready,
                ),
                checks,
            )
        if rng.random() < 0.6 and keys:
            key, mode = rng.choice(keys)
            await h.step(
                cyc(reply=_matching_reply(rng, key, mode, LIVE_CTX), ctx=LIVE_CTX)
            )
        if rng.random() < 0.5:
            field = rng.choice(EVENT_FIELDS)
            await h.step(cyc(ctx=ctx_with(LIVE_CTX, **{field: 1}), walk_ready=0))
        reset_snaps = [
            await env.step(cyc(reset=1, ctx=CtxInput())) for _ in range(2)
        ]
        clean_snaps = [
            await env.step(cyc(reset=0, ctx=CtxInput())) for _ in range(2)
        ]
        for snap in reset_snaps[1:] + clean_snaps:
            checker.check_quiet("M-RESET-ASYNC", snap)

        def silent(snap):
            inp = snap.inputs
            return (
                not inp.submits
                and inp.reply is None
                and not inp.ctx.has_event
                and inp.walk_ready == 0
            )

        reset_edges = sum(
            1 for snap in reset_snaps if snap.inputs.reset == 1 and silent(snap)
        )
        clean_edges = sum(
            1 for snap in clean_snaps if snap.inputs.reset == 0 and silent(snap)
        )
        checker.check(
            "M-RESET-QUIET",
            expected=(2, 2),
            actual=(reset_edges, clean_edges),
        )
        checker.check_quiet("M-RESET-NOZERO", clean_snaps[-1])
        h.model = type(h.model)()
        if h.sampler is not None:
            h.sampler.reset_state()
        rr_lanes = (
            rng.choice(GROUP_LANES["A"]),
            rng.choice(GROUP_LANES["B"]),
            rng.choice(GROUP_LANES["C"]),
        )
        rr_submits = tuple(
            submit(
                lane,
                rng.getrandbits(38),
                rng.randrange(4),
                rng.getrandbits(1),
                rng.getrandbits(1),
            )
            for lane in rr_lanes
        )
        await h.step(cyc(submits=rr_submits, ctx=LIVE_CTX))
        for _ in range(3):
            await h.step(
                cyc(ctx=LIVE_CTX, walk_ready=1),
                [("walk", "M-RESET-RR"), ("accept", "M-RESET-RR")],
            )
        await h.step(cyc(ctx=LIVE_CTX), [("walk", "M-RESET-RR")])
        rec_key, rec_mode, rec_lane = (
            rng.getrandbits(38),
            rng.randrange(4),
            rng.randrange(9),
        )
        await h.step(
            cyc(submits=(submit(rec_lane, rec_key, rec_mode),), ctx=LIVE_CTX)
        )
        for _ in range(3):
            s, _ = await h.step(cyc(ctx=LIVE_CTX), [("walk", "M-RESET-QUIET")])
            checker.check(
                "M-RESET-QUIET",
                expected=(1, rec_key),
                actual=(s.walk.valid, s.walk.vpn),
            )
        await h.step(
            cyc(ctx=LIVE_CTX, walk_ready=1),
            [("walk", "M-RESET-RECOVER"), ("accept", "M-RESET-RECOVER")],
        )
        await h.step(
            cyc(
                reply=_matching_reply(rng, rec_key, rec_mode, LIVE_CTX),
                ctx=LIVE_CTX,
            )
        )
        await h.step(cyc(ctx=LIVE_CTX), [("fill", "M-RESET-RECOVER")])
