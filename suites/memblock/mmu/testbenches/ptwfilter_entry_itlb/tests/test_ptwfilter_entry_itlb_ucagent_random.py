"""Reproducible constraint-random scenarios for PTWFilterEntry.

Every test is marked ``@pytest.mark.random`` and drives the real DUT through
the public environment transaction API.  Random inputs come from
``random.Random(seed)`` seeded with the task seed (``toffee_ut_seed``), and
the native fixture in ``conftest.py`` passes the same seed to Verilator.
Expectations are computed before each rising edge from the independent
port-history model in ``ut_project/model.py`` (derived from
``PTWFilterEntry/component_spec.md`` P-ALLOC/P-ISSUE/P-MATCH/P-CLEAR), never
from DUT outputs or internal state.
"""

from __future__ import annotations

import random

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_entry_itlb.env.ucagent.transactions import Context, LookupRequest, ReplyResponse

MASK35 = (1 << 35) - 1
MASK38 = (1 << 38) - 1
ZERO_CTX = Context(satp_asid=0, vsatp_asid=0, hgatp_vmid=0)


def _rng(request) -> random.Random:
    return random.Random(request.config.getoption("toffee_ut_seed"))


def _req(vpn: int, mode: int, get_gpa: int) -> LookupRequest:
    return LookupRequest(vpn=vpn, s2xlate=mode, get_gpa=get_gpa)


def _rand_req(
    rng: random.Random,
    prefix: int | None = None,
    mode: int | None = None,
) -> LookupRequest:
    if prefix is None:
        vpn = rng.randrange(0, 1 << 38)
    else:
        vpn = ((prefix & 0x1F) << 33) | rng.randrange(0, 1 << 33)
    return LookupRequest(
        vpn=vpn,
        s2xlate=rng.randrange(0, 4) if mode is None else mode,
        get_gpa=rng.randrange(0, 2),
    )


def _rand_ctx(rng: random.Random) -> Context:
    return Context(
        satp_asid=rng.randrange(0, 1 << 16),
        vsatp_asid=rng.randrange(0, 1 << 16),
        hgatp_vmid=rng.randrange(0, 1 << 16),
    )


def _reply(
    mode: int,
    word: int = 0,
    *,
    level: int = 3,
    n: int = 0,
    s1_level: int | None = None,
    s2_level: int | None = None,
    s1_n: int | None = None,
    s2_n: int | None = None,
    asid: int = 0,
    vmid: int = 0,
    s2_vmid: int = 0,
    perm_g: int = 0,
    valididx: int = 0,
) -> ReplyResponse:
    s1_l = level if s1_level is None else s1_level
    s2_l = s1_l if s2_level is None else s2_level
    s1_nn = n if s1_n is None else s1_n
    s2_nn = (n if mode == 2 else 0) if s2_n is None else s2_n
    if mode == 2:
        return ReplyResponse(
            s2xlate=2,
            s1_entry_tag=0,
            s1_entry_asid=asid,
            s1_entry_vmid=vmid,
            s1_entry_n=s1_nn,
            s1_entry_perm_g=perm_g,
            s1_entry_level=s1_l,
            s1_addr_low=0,
            s1_valididx=valididx,
            s2_entry_tag=word & MASK38,
            s2_entry_vmid=s2_vmid,
            s2_entry_n=s2_nn,
            s2_entry_level=s2_l,
        )
    return ReplyResponse(
        s2xlate=mode,
        s1_entry_tag=(word >> 3) & MASK35,
        s1_entry_asid=asid,
        s1_entry_vmid=vmid,
        s1_entry_n=s1_nn,
        s1_entry_perm_g=perm_g,
        s1_entry_level=s1_l,
        s1_addr_low=word & 0x7,
        s1_valididx=valididx,
        s2_entry_tag=word & MASK38,
        s2_entry_vmid=s2_vmid,
        s2_entry_n=s2_nn,
        s2_entry_level=s2_l,
    )


async def _step(env, **kwargs):
    """Step one edge and return observation plus independent pre-edge predictions."""
    ctx = kwargs.get("context")
    if ctx is None:
        ctx = env.context
    lookup = kwargs.get("lookup")
    reply = kwargs.get("reply")
    if not kwargs.get("lookup_valid", True):
        lookup = None
    if not kwargs.get("reply_valid", True):
        reply = None
    exp_walk = env.model.walk_output()
    exp_notice = env.model.predict_notice(reply, ctx)
    exp_alloc = env.model.allocation(lookup, reply, ctx)
    obs = await env.step(**kwargs)
    return obs, exp_walk, exp_notice, exp_alloc


async def _drain(env, limit: int = 16):
    emitted = []
    for _ in range(limit):
        exp_walk = env.model.walk_output()
        obs = await env.step(ready=1)
        if obs.handshake:
            emitted.append((obs.walk.vpn, obs.walk.s2xlate))
        if not exp_walk["valid"] and not obs.walk.valid:
            break
    return emitted


@pytest.mark.random
@pytest.mark.scenario("S-ENTRY-ALLOC")
async def test_random_entry_alloc_lowest_slot_and_ready(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    await env.reset()
    keys = []
    seen = set()
    while len(keys) < 12:
        req = _rand_req(rng)
        if (req.vpn, req.s2xlate) in seen:
            continue
        seen.add((req.vpn, req.s2xlate))
        keys.append(req)
    expected_slots = {}
    observed = []
    offered = []
    for index, req in enumerate(keys):
        ready = 0 if index < 4 else rng.randrange(0, 2)
        obs, exp_walk, _notice, exp_alloc = await _step(
            env, lookup=req, ready=ready
        )
        ut_check(
            "M-ALLOC-NO-READY-GATE",
            expected=exp_walk["valid"],
            actual=obs.walk.valid,
        )
        if exp_walk["valid"]:
            ut_check(
                "M-ALLOC-LOWEST-SLOT",
                expected=(exp_walk["vpn"], exp_walk["s2xlate"]),
                actual=(obs.walk.vpn, obs.walk.s2xlate),
            )
        if obs.handshake:
            observed.append((obs.walk.vpn, obs.walk.s2xlate))
        if exp_alloc["write_valid"]:
            expected_slots[int(exp_alloc["write_slot"])] = (
                req.vpn,
                req.s2xlate,
            )
        offered.append((req, ready))
    for _ in range(20):
        obs, exp_walk, _notice, _alloc = await _step(env, ready=1)
        ut_check(
            "M-ALLOC-NO-READY-GATE",
            expected=exp_walk["valid"],
            actual=obs.walk.valid,
        )
        if exp_walk["valid"]:
            ut_check(
                "M-ALLOC-LOWEST-SLOT",
                expected=(exp_walk["vpn"], exp_walk["s2xlate"]),
                actual=(obs.walk.vpn, obs.walk.s2xlate),
            )
        if obs.handshake:
            observed.append((obs.walk.vpn, obs.walk.s2xlate))
        if not exp_walk["valid"] and not obs.walk.valid:
            break
    expected_order = [expected_slots[s] for s in sorted(expected_slots)]
    ut_check("M-ALLOC-LOWEST-SLOT", expected=expected_order, actual=observed)
    ut_check("M-ALLOC-FIXED-8", expected=min(len(keys), 8), actual=len(observed))
    ut_check(
        "M-ALLOC-FIXED-8",
        expected=min(len(keys), 8),
        actual=len(set(observed)),
    )
    ready0_keys = {
        (req.vpn, req.s2xlate) for req, ready in offered[:8] if ready == 0
    }
    ut_check(
        "M-ALLOC-NO-READY-GATE",
        expected=True,
        actual=ready0_keys.issubset(set(observed)),
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.random
@pytest.mark.scenario("S-ENTRY-DEDUP")
async def test_random_entry_dedup_and_first_getgpa(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    await env.reset()
    base = []
    for prefix in (1, 2, 3):
        req = _rand_req(rng, prefix=prefix)
        base.append(req)
        await env.step(lookup=req, ready=0)
    dup = _req(base[0].vpn, base[0].s2xlate, 1 - base[0].get_gpa)
    await env.step(lookup=dup, context=_rand_ctx(rng), ready=0)
    same_vpn_new_mode = _req(base[1].vpn, (base[1].s2xlate + 1) % 4, 0)
    await env.step(lookup=same_vpn_new_mode, ready=0)
    diff_vpn_same_mode = _rand_req(rng, prefix=4, mode=base[2].s2xlate)
    await env.step(lookup=diff_vpn_same_mode, ready=0)
    expected_seq = [
        (slot.vpn, slot.s2xlate) for slot in env.model.slots if slot.valid
    ]
    observed = await _drain(env)
    ut_check("M-DEDUP-KEY-BOUNDARY", expected=expected_seq, actual=observed)
    ut_check(
        "M-DEDUP-NO-NEW",
        expected=1,
        actual=observed.count((base[0].vpn, base[0].s2xlate)),
    )
    ut_check(
        "M-DEDUP-KEY-BOUNDARY",
        expected=True,
        actual=(same_vpn_new_mode.vpn, same_vpn_new_mode.s2xlate) in observed,
    )
    ut_check(
        "M-DEDUP-KEY-BOUNDARY",
        expected=True,
        actual=(diff_vpn_same_mode.vpn, diff_vpn_same_mode.s2xlate)
        in observed,
    )
    reply = _reply(base[0].s2xlate, base[0].vpn, level=3)
    hit, _w, _n, _a = await _step(env, reply=reply, context=ZERO_CTX, ready=0)
    ut_check(
        "M-DEDUP-GETGPA-FIRST",
        expected=(1, base[0].get_gpa),
        actual=(hit.notice.refill, hit.notice.get_gpa),
    )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.random
@pytest.mark.scenario("S-ENTRY-FULL")
async def test_random_entry_full_reject_and_same_cycle_release(
    uca_ptwfilter_entry_itlb_env, ut_check, request
):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    await env.reset()
    keys = [_rand_req(rng, prefix=i + 1) for i in range(8)]
    for req in keys:
        await env.step(lookup=req, ready=0)
    victim_idx = rng.randrange(0, 8)
    victim = keys[victim_idx]
    new_req = _rand_req(rng, prefix=9)
    reply = _reply(victim.s2xlate, victim.vpn, level=3)
    obs, _w, _n, _a = await _step(
        env, lookup=new_req, reply=reply, context=ZERO_CTX, ready=0
    )
    ut_check(
        "M-FULL-SAME-CYCLE-RELEASE", expected=1, actual=obs.notice.refill
    )
    expected_remaining = [
        (slot.vpn, slot.s2xlate) for slot in env.model.slots if slot.valid
    ]
    emitted = await _drain(env)
    ut_check(
        "M-FULL-SAME-CYCLE-RELEASE",
        expected=expected_remaining,
        actual=emitted,
    )
    ut_check(
        "M-FULL-SAME-CYCLE-RELEASE",
        expected=False,
        actual=(new_req.vpn, new_req.s2xlate) in emitted,
    )
    fresh = _rand_req(rng, prefix=10)
    await env.step(lookup=fresh, ready=0)
    hs, _w, _n, _a = await _step(env, ready=1)
    ut_check(
        "M-FULL-SAME-CYCLE-RELEASE",
        expected=(1, fresh.vpn, fresh.s2xlate),
        actual=(hs.walk.valid, hs.walk.vpn, hs.walk.s2xlate),
    )
    ninth = _rand_req(rng, prefix=11)
    await env.step(lookup=ninth, ready=0)
    probe, _w, _n, _a = await _step(env, ready=1)
    ut_check("M-FULL-REJECT", expected=0, actual=probe.walk.valid)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.random
@pytest.mark.scenario("S-ENTRY-COVER")
async def test_random_entry_cover_suppress_and_no_refill(
    uca_ptwfilter_entry_itlb_env, ut_check, request
):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    for _ in range(2):
        await env.reset()
        cand = _rand_req(rng)
        reply = _reply(cand.s2xlate, cand.vpn, level=3)
        obs, _w, _n, _a = await _step(
            env, lookup=cand, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check("M-COVER-NO-REFILL", expected=0, actual=obs.notice.refill)
        emitted = await _drain(env)
        ut_check(
            "M-COVER-SUPPRESS",
            expected=False,
            actual=(cand.vpn, cand.s2xlate) in emitted,
        )

    for _ in range(2):
        await env.reset()
        cand = _rand_req(rng)
        old = LookupRequest(
            vpn=cand.vpn ^ 0x1,
            s2xlate=cand.s2xlate,
            get_gpa=rng.randrange(0, 2),
        )
        await env.step(lookup=old, ready=0)
        reply = _reply(cand.s2xlate, cand.vpn, level=3)
        obs, _w, _n, _a = await _step(
            env, lookup=cand, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check("M-COVER-NO-REFILL", expected=1, actual=obs.notice.refill)
        emitted = await _drain(env)
        ut_check(
            "M-COVER-SUPPRESS",
            expected=False,
            actual=(cand.vpn, cand.s2xlate) in emitted,
        )

    for _ in range(2):
        await env.reset()
        cand = _rand_req(rng)
        reply = _reply(cand.s2xlate, cand.vpn ^ (1 << 37), level=3)
        obs, _w, _n, _a = await _step(
            env, lookup=cand, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check("M-COVER-NO-REFILL", expected=0, actual=obs.notice.refill)
        emitted = await _drain(env)
        ut_check(
            "M-COVER-SUPPRESS",
            expected=True,
            actual=(cand.vpn, cand.s2xlate) in emitted,
        )

    for _ in range(2):
        await env.reset()
        cand = _rand_req(rng, prefix=1)
        old = _rand_req(rng, prefix=2, mode=cand.s2xlate)
        await env.step(lookup=old, ready=0)
        reply = _reply(cand.s2xlate, cand.vpn, level=3)
        obs, _w, _n, _a = await _step(
            env, lookup=cand, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check("M-COVER-NO-REFILL", expected=0, actual=obs.notice.refill)
        emitted = await _drain(env)
        ut_check(
            "M-COVER-SUPPRESS",
            expected=False,
            actual=(cand.vpn, cand.s2xlate) in emitted,
        )
        ut_check(
            "M-COVER-NO-REFILL",
            expected=[(old.vpn, old.s2xlate)],
            actual=emitted,
        )


@pytest.mark.random
@pytest.mark.scenario("S-ENTRY-CONTEXT")
async def test_random_entry_realtime_context_not_in_key(
    uca_ptwfilter_entry_itlb_env, ut_check, request
):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    await env.reset()
    key = _rand_req(rng, prefix=1)
    await env.step(lookup=key, context=_rand_ctx(rng), ready=0)
    dup = _req(key.vpn, key.s2xlate, 1 - key.get_gpa)
    await env.step(lookup=dup, context=_rand_ctx(rng), ready=0)
    emitted = await _drain(env)
    ut_check(
        "M-CONTEXT-ONLY-OVERWRITE",
        expected=[(key.vpn, key.s2xlate)],
        actual=emitted,
    )
    ut_check(
        "M-CONTEXT-ONLY-OVERWRITE",
        expected=1,
        actual=emitted.count((key.vpn, key.s2xlate)),
    )
    for _ in range(8):
        await env.reset()
        cand = _rand_req(rng)
        mode = cand.s2xlate
        ctx = _rand_ctx(rng)
        asid = ctx.satp_asid if rng.randrange(0, 2) else ctx.vsatp_asid
        if rng.randrange(0, 2):
            asid ^= rng.randrange(1, 1 << 16)
        vmid14 = ctx.hgatp_vmid & 0x3FFF
        if rng.randrange(0, 2):
            vmid14 ^= rng.randrange(1, 1 << 14)
        perm_g = 1 if rng.randrange(0, 4) == 0 else 0
        reply = _reply(
            mode,
            cand.vpn,
            level=3,
            asid=asid,
            vmid=vmid14,
            s2_vmid=vmid14,
            perm_g=perm_g,
        )
        obs, _w, exp_notice, exp_alloc = await _step(
            env, lookup=cand, reply=reply, context=ctx, ready=0
        )
        ut_check(
            "M-CONTEXT-ONLY-OVERWRITE",
            expected=exp_notice["refill"],
            actual=obs.notice.refill,
        )
        emitted = await _drain(env)
        covered = bool(exp_alloc["covered"])
        ut_check(
            "M-CONTEXT-ONLY-OVERWRITE",
            expected=not covered,
            actual=(cand.vpn, cand.s2xlate) in emitted,
        )


@pytest.mark.random
@pytest.mark.scenario("S-SEND-PRIORITY")
async def test_random_send_priority_and_sent_retention(
    uca_ptwfilter_entry_itlb_env, ut_check, request
):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    await env.reset()
    keys = [_rand_req(rng, prefix=i + 1) for i in range(8)]
    for req in keys:
        await env.step(lookup=req, ready=0)
    for idx in [i for i in range(8) if rng.randrange(0, 2)]:
        req = keys[idx]
        reply = _reply(req.s2xlate, req.vpn, level=3)
        exp = env.model.predict_notice(reply, ZERO_CTX)
        obs = await env.step(reply=reply, context=ZERO_CTX, ready=0)
        assert obs.notice.refill == exp["refill"]
    for _ in range(12):
        ready = rng.randrange(0, 2)
        obs, exp_walk, _n, _a = await _step(env, ready=ready)
        ut_check(
            "M-SEND-VALID-EQUIV",
            expected=exp_walk["valid"],
            actual=obs.walk.valid,
        )
        if exp_walk["valid"]:
            ut_check(
                "M-SEND-LOWEST",
                expected=(exp_walk["vpn"], exp_walk["s2xlate"]),
                actual=(obs.walk.vpn, obs.walk.s2xlate),
            )
        ut_check(
            "M-SEND-ONCE",
            expected=int(bool(exp_walk["valid"] and ready)),
            actual=obs.handshake,
        )
    await _drain(env)
    sent_slots = [
        slot for slot in env.model.slots if slot.valid and slot.sent
    ]
    if sent_slots:
        sent = sent_slots[0]
        dup = _req(sent.vpn, sent.s2xlate, 1 - sent.get_gpa)
        await env.step(lookup=dup, ready=0)
        probe, _w, _n, _a = await _step(env, ready=0)
        ut_check("M-SEND-SENT-RETAIN", expected=0, actual=probe.walk.valid)
        reply = _reply(sent.s2xlate, sent.vpn, level=3)
        hit, _w, _n, _a = await _step(
            env, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check(
            "M-SEND-SENT-RETAIN",
            expected=(1, sent.get_gpa),
            actual=(hit.notice.refill, hit.notice.get_gpa),
        )
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.random
@pytest.mark.scenario("S-WAIT-RESELECT")
async def test_random_wait_reselect_lower(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    await env.reset()
    keys = [_rand_req(rng, prefix=i + 1) for i in range(8)]
    for req in keys:
        await env.step(lookup=req, ready=0)
    release_set = {0} | set(
        rng.sample(range(1, 5), k=rng.randrange(0, 3))
    )
    for idx in sorted(release_set):
        req = keys[idx]
        reply = _reply(req.s2xlate, req.vpn, level=3)
        await env.step(reply=reply, context=ZERO_CTX, ready=0)
    reselect_seen = False
    prev_slot = None
    new_keys = []
    for cycle in range(10):
        req = None
        if cycle == 0 or rng.randrange(0, 2):
            prefix = 20 + len(new_keys)
            req = _rand_req(rng, prefix=prefix)
            new_keys.append(req)
        obs, exp_walk, _n, _a = await _step(env, lookup=req, ready=0)
        ut_check(
            "M-WAIT-RESELECT-LOW",
            expected=exp_walk["valid"],
            actual=obs.walk.valid,
        )
        if exp_walk["valid"]:
            ut_check(
                "M-WAIT-RESELECT-LOW",
                expected=(exp_walk["vpn"], exp_walk["s2xlate"]),
                actual=(obs.walk.vpn, obs.walk.s2xlate),
            )
        ut_check("M-WAIT-RESELECT-LOW", expected=0, actual=obs.handshake)
        if exp_walk["valid"]:
            if (
                prev_slot is not None
                and exp_walk["selected_slot"] < prev_slot
            ):
                reselect_seen = True
            prev_slot = exp_walk["selected_slot"]
    ut_check("M-WAIT-RESELECT-LOW", expected=True, actual=reselect_seen)
    expected_order = [
        (slot.vpn, slot.s2xlate) for slot in env.model.slots if slot.valid
    ]
    emitted = await _drain(env)
    ut_check("M-WAIT-RESELECT-LOW", expected=expected_order, actual=emitted)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.random
@pytest.mark.scenario("S-WAIT-PRIORITY")
async def test_random_wait_fixed_priority_no_lock(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    await env.reset()
    keys = [_rand_req(rng, prefix=i + 1) for i in range(8)]
    for req in keys:
        await env.step(lookup=req, ready=0)
    for cycle in range(16):
        ready = rng.randrange(0, 2)
        lookup = None
        reply = None
        if rng.randrange(0, 4) == 0:
            valid_keys = [
                (s.vpn, s.s2xlate) for s in env.model.slots if s.valid
            ]
            if valid_keys:
                vpn, mode = rng.choice(valid_keys)
                reply = _reply(mode, vpn, level=3)
        if rng.randrange(0, 3) == 0:
            lookup = _rand_req(rng, prefix=20 + (cycle % 8))
        obs, exp_walk, exp_notice, _a = await _step(
            env,
            lookup=lookup,
            reply=reply,
            context=ZERO_CTX if reply is not None else None,
            ready=ready,
        )
        ut_check(
            "M-WAIT-NO-LOCK",
            expected=exp_walk["valid"],
            actual=obs.walk.valid,
        )
        if exp_walk["valid"]:
            ut_check(
                "M-WAIT-NO-LOCK",
                expected=(exp_walk["vpn"], exp_walk["s2xlate"]),
                actual=(obs.walk.vpn, obs.walk.s2xlate),
            )
        if reply is not None:
            assert obs.notice.refill == exp_notice["refill"]
    await _drain(env)
    report = await env.finish(observe_cycles=1)
    assert report.pending == 0


@pytest.mark.random
@pytest.mark.scenario("S-HIT-MODE-CONTEXT")
async def test_random_hit_mode_context(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    matrix = {
        0: "M-HIT-MODE0",
        1: "M-HIT-MODE1",
        2: "M-HIT-MODE2",
        3: "M-HIT-MODE3",
    }
    for mode in range(4):
        await env.reset()
        vpn = ((mode + 1) << 33) | rng.randrange(0, 1 << 33)
        get_gpa = rng.randrange(0, 2)
        await env.step(lookup=_req(vpn, mode, get_gpa), ready=0)
        ctx = Context(
            satp_asid=rng.randrange(0, 1 << 16),
            vsatp_asid=rng.randrange(0, 1 << 16),
            hgatp_vmid=rng.randrange(0, 1 << 14),
        )
        asid = ctx.satp_asid if mode == 0 else ctx.vsatp_asid
        vmid14 = ctx.hgatp_vmid
        perm_g = rng.randrange(0, 2)
        reply = _reply(
            mode,
            vpn,
            level=3,
            asid=asid,
            vmid=vmid14,
            s2_vmid=vmid14,
            perm_g=perm_g,
        )
        obs, _w, _n, _a = await _step(
            env, reply=reply, context=ctx, ready=0
        )
        ut_check(matrix[mode], expected=1, actual=obs.notice.refill)
        ut_check(matrix[mode], expected=get_gpa, actual=obs.notice.get_gpa)
        probe = await env.step(ready=0)
        ut_check(matrix[mode], expected=0, actual=probe.walk.valid)

        await env.step(lookup=_req(vpn, mode, get_gpa), ready=0)
        if mode == 0:
            bad_ctx = Context(
                satp_asid=asid ^ 1,
                vsatp_asid=ctx.vsatp_asid,
                hgatp_vmid=ctx.hgatp_vmid,
            )
            bad_reply = _reply(
                mode,
                vpn,
                level=3,
                asid=asid,
                vmid=vmid14,
                s2_vmid=vmid14,
                perm_g=0,
            )
        else:
            bad_vmid = (ctx.hgatp_vmid & 0x3FFF) ^ 1
            bad_ctx = Context(
                satp_asid=ctx.satp_asid,
                vsatp_asid=ctx.vsatp_asid,
                hgatp_vmid=(ctx.hgatp_vmid & 0xC000) | bad_vmid,
            )
            bad_reply = _reply(
                mode,
                vpn,
                level=3,
                asid=asid,
                vmid=vmid14,
                s2_vmid=vmid14,
                perm_g=0,
            )
        bad_obs, _w, _n, _a = await _step(
            env, reply=bad_reply, context=bad_ctx, ready=0
        )
        ut_check(matrix[mode], expected=0, actual=bad_obs.notice.refill)
        retained = await env.step(ready=0)
        ut_check(matrix[mode], expected=1, actual=retained.walk.valid)


@pytest.mark.random
@pytest.mark.scenario("S-HIT-VMID-WIDTH")
async def test_random_hit_vmid_full_width(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    for _ in range(6):
        await env.reset()
        mode = rng.choice([1, 2, 3])
        vpn = rng.randrange(0, 1 << 38)
        await env.step(
            lookup=_req(vpn, mode, rng.randrange(0, 2)), ready=0
        )
        vmid14 = rng.randrange(0, 1 << 14)
        high2 = rng.randrange(1, 4)
        ctx_high = Context(0, 0, (high2 << 14) | vmid14)
        ctx_low = Context(0, 0, vmid14)
        reply = _reply(
            mode,
            vpn,
            level=3,
            asid=0,
            vmid=vmid14,
            s2_vmid=vmid14,
            perm_g=0,
        )
        obs_high, _w, _n, _a = await _step(
            env, reply=reply, context=ctx_high, ready=0
        )
        ut_check(
            "M-HIT-VMID-PAD", expected=0, actual=obs_high.notice.refill
        )
        obs_low, _w, _n, _a = await _step(
            env, reply=reply, context=ctx_low, ready=0
        )
        ut_check(
            "M-HIT-VMID-PAD", expected=1, actual=obs_low.notice.refill
        )


@pytest.mark.random
@pytest.mark.scenario("S-HIT-CSR-REALTIME")
async def test_random_hit_csr_realtime_and_global(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    for _ in range(4):
        await env.reset()
        mode = rng.choice([1, 3])
        vpn = rng.randrange(0, 1 << 38)
        await env.step(
            lookup=_req(vpn, mode, rng.randrange(0, 2)), ready=0
        )
        vmid14 = rng.randrange(0, 1 << 14)
        asid = rng.randrange(0, 1 << 16)
        ctx_match = Context(0, asid, vmid14)
        ctx_bad = Context(0, asid, vmid14 ^ 1)
        reply_match = _reply(
            mode, vpn, level=3, asid=asid, vmid=vmid14, perm_g=0
        )
        reply_global = _reply(
            mode,
            vpn,
            level=3,
            asid=asid ^ 0x1234,
            vmid=vmid14,
            perm_g=1,
        )
        obs, _w, _n, _a = await _step(
            env, reply=reply_match, context=ctx_match, ready=0
        )
        ut_check(
            "M-HIT-CSR-REALTIME", expected=1, actual=obs.notice.refill
        )
        await env.step(lookup=_req(vpn, mode, 1), ready=0)
        obs, _w, _n, _a = await _step(
            env, reply=reply_match, context=ctx_bad, ready=0
        )
        ut_check(
            "M-HIT-CSR-REALTIME", expected=0, actual=obs.notice.refill
        )
        obs, _w, _n, _a = await _step(
            env, reply=reply_global, context=ctx_bad, ready=0
        )
        ut_check(
            "M-HIT-GLOBAL-NO-BYPASS",
            expected=0,
            actual=obs.notice.refill,
        )
        obs, _w, _n, _a = await _step(
            env, reply=reply_global, context=ctx_match, ready=0
        )
        ut_check(
            "M-HIT-GLOBAL-NO-BYPASS",
            expected=1,
            actual=obs.notice.refill,
        )


@pytest.mark.random
@pytest.mark.scenario("S-HIT-LEVEL-MASK")
async def test_random_hit_level_masks(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    for _ in range(12):
        await env.reset()
        mode = rng.randrange(0, 4)
        level = rng.choice([1, 2, 3])
        vpn = rng.randrange(0, 1 << 38)
        await env.step(
            lookup=_req(vpn, mode, rng.randrange(0, 2)), ready=0
        )
        mask_lo = {3: 27, 2: 18, 1: 9}[level]
        if rng.randrange(0, 2):
            bit = rng.randrange(0, mask_lo)
            expect_hit = 1
        else:
            bit = rng.randrange(mask_lo, 38)
            expect_hit = 0
        word = vpn ^ (1 << bit)
        reply = _reply(
            mode,
            word,
            level=level,
            asid=0,
            vmid=0,
            s2_vmid=0,
            perm_g=0,
        )
        obs, _w, exp_notice, _a = await _step(
            env, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check(
            "M-HIT-LEVEL-L321", expected=expect_hit, actual=obs.notice.refill
        )
        ut_check(
            "M-HIT-LEVEL-L321",
            expected=exp_notice["refill"],
            actual=obs.notice.refill,
        )


@pytest.mark.random
@pytest.mark.scenario("S-HIT-L0-INDEX")
async def test_random_hit_l0_index(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    for mode in (0, 1, 2, 3):
        await env.reset()
        vpn = rng.randrange(0, 1 << 38)
        await env.step(
            lookup=_req(vpn, mode, rng.randrange(0, 2)), ready=0
        )
        if rng.randrange(0, 2):
            word = vpn ^ rng.randrange(0, 0x10)
            expect_n1 = 1
        else:
            word = vpn ^ (1 << rng.randrange(4, 38))
            expect_n1 = 0
        reply = _reply(
            mode,
            word,
            level=0,
            n=1,
            asid=0,
            vmid=0,
            s2_vmid=0,
            perm_g=0,
            valididx=rng.randrange(0, 256),
        )
        obs, _w, _n, _a = await _step(
            env, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check("M-HIT-L0-N1", expected=expect_n1, actual=obs.notice.refill)
        ut_check(
            "M-HIT-INDEX-IGNORE",
            expected=expect_n1,
            actual=obs.notice.refill,
        )

    for _ in range(4):
        await env.reset()
        vpn = rng.randrange(0, 1 << 38)
        await env.step(lookup=_req(vpn, 0, rng.randrange(0, 2)), ready=0)
        valididx = rng.randrange(0, 256)
        if rng.randrange(0, 2):
            word = (vpn & ~0x7) | rng.randrange(0, 8)
            expect = (valididx >> (vpn & 7)) & 1
        else:
            word = vpn ^ (1 << rng.randrange(3, 38))
            expect = 0
        reply = _reply(0, word, level=0, n=0, valididx=valididx)
        obs, _w, _n, _a = await _step(
            env, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check(
            "M-HIT-L0-N0-MODE0", expected=expect, actual=obs.notice.refill
        )

    for mode in (1, 2, 3):
        await env.reset()
        vpn = rng.randrange(0, 1 << 38)
        await env.step(
            lookup=_req(vpn, mode, rng.randrange(0, 2)), ready=0
        )
        if rng.randrange(0, 2):
            word = vpn
            expect = 1
        else:
            word = vpn ^ (1 << rng.randrange(0, 38))
            expect = 0
        reply = _reply(
            mode,
            word,
            level=0,
            n=0,
            asid=0,
            vmid=0,
            s2_vmid=0,
            perm_g=0,
            valididx=rng.randrange(0, 256),
        )
        obs, _w, _n, _a = await _step(
            env, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check(
            "M-HIT-L0-N0-OTHER", expected=expect, actual=obs.notice.refill
        )

    for level in (1, 2, 3):
        await env.reset()
        vpn = rng.randrange(0, 1 << 38)
        await env.step(lookup=_req(vpn, 0, rng.randrange(0, 2)), ready=0)
        reply = _reply(
            0, vpn, level=level, n=0, valididx=rng.randrange(0, 256)
        )
        obs, _w, _n, _a = await _step(
            env, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check(
            "M-HIT-INDEX-IGNORE", expected=1, actual=obs.notice.refill
        )


@pytest.mark.random
@pytest.mark.scenario("S-HIT-MODE3-MERGE")
async def test_random_hit_mode3_merge(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    for _ in range(20):
        await env.reset()
        base = rng.randrange(0, 1 << 38)
        await env.step(
            lookup=_req(base, 3, rng.randrange(0, 2)), ready=0
        )
        l1 = rng.randrange(0, 4)
        l2 = rng.randrange(0, 4)
        n1 = rng.randrange(0, 2)
        n2 = rng.randrange(0, 2)
        kind = rng.randrange(0, 3)
        if kind == 0:
            word = base
        elif kind == 1:
            word = base ^ (1 << rng.randrange(0, 9))
        else:
            word = base ^ (1 << rng.randrange(9, 38))
        reply = _reply(
            3,
            word,
            s1_level=l1,
            s2_level=l2,
            s1_n=n1,
            s2_n=n2,
            asid=0,
            vmid=0,
            perm_g=0,
        )
        obs, _w, exp_notice, _a = await _step(
            env, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check(
            "M-HIT-MODE3-LN",
            expected=exp_notice["refill"],
            actual=obs.notice.refill,
        )


@pytest.mark.random
@pytest.mark.scenario("S-HIT-REFILL")
async def test_random_hit_refill_lowest_flag(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    for _ in range(4):
        await env.reset()
        mode = rng.randrange(0, 4)
        prefix = rng.randrange(0, 1 << 11)
        k = rng.randrange(2, 9)
        seen = set()
        keys = []
        while len(keys) < k:
            vpn = (prefix << 27) | rng.randrange(0, 1 << 27)
            if vpn in seen:
                continue
            seen.add(vpn)
            keys.append(
                LookupRequest(
                    vpn=vpn,
                    s2xlate=mode,
                    get_gpa=rng.randrange(0, 2),
                )
            )
        for req in keys:
            await env.step(lookup=req, ready=0)
        word = (prefix << 27) | rng.randrange(0, 1 << 27)
        reply = _reply(
            mode,
            word,
            level=3,
            asid=0,
            vmid=0,
            s2_vmid=0,
            perm_g=0,
        )
        obs, _w, exp_notice, _a = await _step(
            env, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check(
            "M-HIT-REFILL-MULTI",
            expected=(1, keys[0].get_gpa),
            actual=(obs.notice.refill, obs.notice.get_gpa),
        )
        ut_check(
            "M-HIT-REFILL-MULTI",
            expected=(exp_notice["refill"], exp_notice["get_gpa"]),
            actual=(obs.notice.refill, obs.notice.get_gpa),
        )

    for _ in range(4):
        await env.reset()
        mode = rng.randrange(0, 4)
        prefix0 = rng.randrange(0, 1 << 11)
        prefix1 = (
            prefix0 + 1 + rng.randrange(0, (1 << 11) - 1)
        ) & 0x7FF
        req0 = LookupRequest(
            vpn=(prefix0 << 27) | rng.randrange(0, 1 << 27),
            s2xlate=mode,
            get_gpa=rng.randrange(0, 2),
        )
        req1 = LookupRequest(
            vpn=(prefix1 << 27) | rng.randrange(0, 1 << 27),
            s2xlate=mode,
            get_gpa=rng.randrange(0, 2),
        )
        await env.step(lookup=req0, ready=0)
        await env.step(lookup=req1, ready=0)
        word = (prefix1 << 27) | rng.randrange(0, 1 << 27)
        reply = _reply(
            mode,
            word,
            level=3,
            asid=0,
            vmid=0,
            s2_vmid=0,
            perm_g=0,
        )
        obs, _w, exp_notice, _a = await _step(
            env, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check(
            "M-HIT-REFILL-SINGLE",
            expected=(1, req1.get_gpa),
            actual=(obs.notice.refill, obs.notice.get_gpa),
        )
        ut_check(
            "M-HIT-REFILL-SINGLE",
            expected=(exp_notice["refill"], exp_notice["get_gpa"]),
            actual=(obs.notice.refill, obs.notice.get_gpa),
        )


@pytest.mark.random
@pytest.mark.scenario("S-HIT-RELEASE")
async def test_random_hit_release_and_keep(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    for _ in range(4):
        await env.reset()
        mode = rng.randrange(0, 4)
        n = rng.randrange(1, 4)
        m = rng.randrange(1, 8 - n + 1)
        base_prefix = rng.randrange(0, 1 << 11)
        b_keys = []
        used = {base_prefix}
        for i in range(n):
            p = (base_prefix + 1 + i) & 0x7FF
            while p in used:
                p = (p + 1) & 0x7FF
            used.add(p)
            req = LookupRequest(
                vpn=(p << 27) | rng.randrange(0, 1 << 27),
                s2xlate=mode,
                get_gpa=rng.randrange(0, 2),
            )
            b_keys.append(req)
            await env.step(lookup=req, ready=0)
        a_keys = []
        seen = set()
        while len(a_keys) < m:
            vpn = (base_prefix << 27) | rng.randrange(0, 1 << 27)
            if vpn in seen:
                continue
            seen.add(vpn)
            req = LookupRequest(
                vpn=vpn,
                s2xlate=mode,
                get_gpa=rng.randrange(0, 2),
            )
            a_keys.append(req)
            await env.step(lookup=req, ready=0)
        word = (base_prefix << 27) | rng.randrange(0, 1 << 27)
        reply = _reply(
            mode,
            word,
            level=3,
            asid=0,
            vmid=0,
            s2_vmid=0,
            perm_g=0,
        )
        obs, _w, _n, _a = await _step(
            env, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check(
            "M-HIT-RELEASE-ALL",
            expected=(1, a_keys[0].get_gpa),
            actual=(obs.notice.refill, obs.notice.get_gpa),
        )
        probe, _w, _n, _a = await _step(
            env, reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check(
            "M-HIT-RELEASE-ALL", expected=0, actual=probe.notice.refill
        )
        expected_retained = [
            (slot.vpn, slot.s2xlate)
            for slot in env.model.slots
            if slot.valid
        ]
        emitted = await _drain(env)
        ut_check(
            "M-HIT-RELEASE-KEEP-MISS",
            expected=expected_retained,
            actual=emitted,
        )
        b = b_keys[0]
        reply_b = _reply(
            mode,
            b.vpn,
            level=3,
            asid=0,
            vmid=0,
            s2_vmid=0,
            perm_g=0,
        )
        hit_b, _w, exp_notice, _a = await _step(
            env, reply=reply_b, context=ZERO_CTX, ready=0
        )
        ut_check(
            "M-HIT-RELEASE-KEEP-MISS",
            expected=(exp_notice["refill"], exp_notice["get_gpa"]),
            actual=(hit_b.notice.refill, hit_b.notice.get_gpa),
        )


@pytest.mark.random
@pytest.mark.scenario("S-HIT-CONSEC")
async def test_random_hit_consecutive_and_flush(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    for trial in range(3):
        await env.reset()
        mode = rng.randrange(0, 4)
        keys = [
            LookupRequest(
                vpn=(((trial * 10 + i + 1) & 0x1F) << 33)
                | rng.randrange(0, 1 << 33),
                s2xlate=mode,
                get_gpa=rng.randrange(0, 2),
            )
            for i in range(4)
        ]
        for req in keys:
            await env.step(lookup=req, ready=0)
        flush_cycle = rng.randrange(0, 6)
        for c in range(6):
            flush = 1 if c == flush_cycle else 0
            valid_slots = [s for s in env.model.slots if s.valid]
            if rng.randrange(0, 2) and valid_slots:
                slot = rng.choice(valid_slots)
                reply = _reply(
                    slot.s2xlate,
                    slot.vpn,
                    level=3,
                    asid=0,
                    vmid=0,
                    s2_vmid=0,
                    perm_g=0,
                )
            else:
                reply = _reply(
                    mode,
                    rng.randrange(0, 1 << 38),
                    level=3,
                    asid=0,
                    vmid=0,
                    s2_vmid=0,
                    perm_g=0,
                )
            obs, _w, exp_notice, _a = await _step(
                env,
                reply=reply,
                context=ZERO_CTX,
                flush=flush,
                ready=0,
            )
            ut_check(
                "M-HIT-CONSECUTIVE",
                expected=exp_notice["refill"],
                actual=obs.notice.refill,
            )
            if exp_notice["refill"] == 1:
                ut_check(
                    "M-HIT-CONSECUTIVE",
                    expected=exp_notice["get_gpa"],
                    actual=obs.notice.get_gpa,
                )
            if flush:
                ut_check(
                    "M-HIT-FLUSH-NOTICE",
                    expected=exp_notice["refill"],
                    actual=obs.notice.refill,
                )
                if exp_notice["refill"] == 1:
                    ut_check(
                        "M-HIT-FLUSH-NOTICE",
                        expected=exp_notice["get_gpa"],
                        actual=obs.notice.get_gpa,
                    )
                probe = await env.step(ready=0)
                ut_check(
                    "M-HIT-FLUSH-NOTICE",
                    expected=0,
                    actual=probe.walk.valid,
                )


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-RESET")
async def test_random_clear_async_reset(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    for trial in range(3):
        await env.reset()
        mode = rng.randrange(0, 4)
        n = rng.randrange(2, 6)
        keys = [
            _rand_req(rng, prefix=i + 1, mode=mode) for i in range(n)
        ]
        for req in keys:
            await env.step(lookup=req, ready=0)
        for _ in range(rng.randrange(0, n)):
            await env.step(ready=1)
        await env.set_reset(1)
        peek = await env.peek()
        ut_check("M-CLEAR-RESET-ASYNC", expected=0, actual=peek.walk.valid)
        old = keys[0]
        reply_old = _reply(old.s2xlate, old.vpn, level=3)
        obs_old = await env.step(
            reply=reply_old, context=ZERO_CTX, ready=0
        )
        ut_check(
            "M-CLEAR-RESET-ASYNC", expected=0, actual=obs_old.notice.refill
        )
        during_key = _rand_req(rng, prefix=20 + trial)
        obs_lookup = await env.step(lookup=during_key, ready=1)
        ut_check(
            "M-CLEAR-RESET-PRIORITY",
            expected=0,
            actual=obs_lookup.walk.valid,
        )
        await env.set_reset(0)
        probe = await env.step(ready=1)
        ut_check(
            "M-CLEAR-RESET-ASYNC", expected=0, actual=probe.walk.valid
        )
        post_key = _rand_req(rng, prefix=24 + trial)
        alloc = await env.step(lookup=post_key, ready=1)
        ut_check(
            "M-CLEAR-RESET-PRIORITY",
            expected=(0, 0),
            actual=(alloc.walk.valid, alloc.handshake),
        )
        hs = await env.step(ready=1)
        ut_check(
            "M-CLEAR-RESET-ASYNC",
            expected=(1, post_key.vpn, post_key.s2xlate),
            actual=(hs.walk.valid, hs.walk.vpn, hs.walk.s2xlate),
        )
        report = await env.finish(observe_cycles=1)
        assert report.pending == 0


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-FLUSH")
async def test_random_clear_sync_flush(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    for _ in range(3):
        await env.reset()
        mode = rng.randrange(0, 4)
        n = rng.randrange(2, 6)
        keys = [
            _rand_req(rng, prefix=i + 1, mode=mode) for i in range(n)
        ]
        for req in keys:
            await env.step(lookup=req, ready=0)
        for _ in range(rng.randrange(0, n)):
            await env.step(ready=1)
        for _ in range(2):
            obs, exp_walk, _n, _a = await _step(
                env, ready=0, flush=0
            )
            ut_check(
                "M-CLEAR-FLUSH-SYNC",
                expected=exp_walk["valid"],
                actual=obs.walk.valid,
            )
            if exp_walk["valid"]:
                ut_check(
                    "M-CLEAR-FLUSH-SYNC",
                    expected=(exp_walk["vpn"], exp_walk["s2xlate"]),
                    actual=(obs.walk.vpn, obs.walk.s2xlate),
                )
        valid_slots = [s for s in env.model.slots if s.valid]
        victim = rng.choice(valid_slots)
        reply = _reply(
            victim.s2xlate,
            victim.vpn,
            level=3,
            asid=0,
            vmid=0,
            s2_vmid=0,
            perm_g=0,
        )
        obs, exp_walk, exp_notice, _a = await _step(
            env, reply=reply, context=ZERO_CTX, flush=1, ready=0
        )
        ut_check(
            "M-CLEAR-FLUSH-PRECOMB",
            expected=(exp_walk["valid"], exp_notice["refill"]),
            actual=(obs.walk.valid, obs.notice.refill),
        )
        if exp_walk["valid"]:
            ut_check(
                "M-CLEAR-FLUSH-PRECOMB",
                expected=(exp_walk["vpn"], exp_walk["s2xlate"]),
                actual=(obs.walk.vpn, obs.walk.s2xlate),
            )
        post_walk = await env.step(ready=0)
        ut_check(
            "M-CLEAR-FLUSH-NOTICE",
            expected=0,
            actual=post_walk.walk.valid,
        )
        post_reply = await env.step(
            reply=reply, context=ZERO_CTX, ready=0
        )
        ut_check(
            "M-CLEAR-FLUSH-NOTICE",
            expected=0,
            actual=post_reply.notice.refill,
        )


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-COMPETE")
async def test_random_clear_flush_compete(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    for comp in ("write", "handshake", "hit"):
        for _ in range(2):
            await env.reset()
            mode = rng.randrange(0, 4)
            vpn = ((rng.randrange(1, 30)) << 33) | rng.randrange(
                0, 1 << 33
            )
            old = _req(vpn, mode, rng.randrange(0, 2))
            await env.step(lookup=old, ready=0)
            if comp == "write":
                new = LookupRequest(
                    vpn=vpn ^ (1 << 37),
                    s2xlate=rng.randrange(0, 4),
                    get_gpa=rng.randrange(0, 2),
                )
                obs, exp_walk, _n, _a = await _step(
                    env, lookup=new, flush=1, ready=0
                )
                ut_check(
                    "M-CLEAR-FLUSH-WRITE",
                    expected=(
                        exp_walk["valid"],
                        exp_walk["vpn"],
                        exp_walk["s2xlate"],
                    ),
                    actual=(obs.walk.valid, obs.walk.vpn, obs.walk.s2xlate),
                )
                probe = await env.step(ready=1)
                ut_check(
                    "M-CLEAR-FLUSH-WRITE",
                    expected=0,
                    actual=probe.walk.valid,
                )
                probe2 = await env.step(ready=1)
                ut_check(
                    "M-CLEAR-FLUSH-WRITE",
                    expected=0,
                    actual=probe2.walk.valid,
                )
            elif comp == "handshake":
                obs, _w, _n, _a = await _step(env, flush=1, ready=1)
                ut_check(
                    "M-CLEAR-FLUSH-HANDSHAKE",
                    expected=(1, old.vpn, old.s2xlate, 1),
                    actual=(
                        obs.walk.valid,
                        obs.walk.vpn,
                        obs.walk.s2xlate,
                        obs.handshake,
                    ),
                )
                probe = await env.step(ready=1)
                ut_check(
                    "M-CLEAR-FLUSH-HANDSHAKE",
                    expected=0,
                    actual=probe.walk.valid,
                )
            else:
                reply = _reply(
                    mode,
                    old.vpn,
                    level=3,
                    asid=0,
                    vmid=0,
                    s2_vmid=0,
                    perm_g=0,
                )
                obs, _w, exp_notice, _a = await _step(
                    env, reply=reply, context=ZERO_CTX, flush=1, ready=0
                )
                ut_check(
                    "M-CLEAR-FLUSH-HIT",
                    expected=(
                        exp_notice["refill"],
                        exp_notice["get_gpa"],
                    ),
                    actual=(obs.notice.refill, obs.notice.get_gpa),
                )
                probe = await env.step(ready=0)
                ut_check(
                    "M-CLEAR-FLUSH-HIT",
                    expected=0,
                    actual=probe.walk.valid,
                )
                probe_reply = await env.step(
                    reply=reply, context=ZERO_CTX, ready=0
                )
                ut_check(
                    "M-CLEAR-FLUSH-HIT",
                    expected=0,
                    actual=probe_reply.notice.refill,
                )


@pytest.mark.random
@pytest.mark.scenario("S-CLEAR-REUSE")
async def test_random_clear_reuse_sent_history(uca_ptwfilter_entry_itlb_env, ut_check, request):
    env = uca_ptwfilter_entry_itlb_env
    rng = _rng(request)
    for trial in range(4):
        await env.reset()
        mode = rng.randrange(0, 4)
        old = _rand_req(rng, prefix=trial + 1, mode=mode)
        await env.step(lookup=old, ready=0)
        await env.step(ready=1)
        kind = rng.choice(["flush", "reset"])
        if kind == "flush":
            await env.step(flush=1, ready=0)
        else:
            await env.set_reset(1)
            await env.step(ready=0)
            await env.set_reset(0)
        new = _rand_req(rng, prefix=20 + trial)
        alloc = await env.step(lookup=new, ready=1)
        ut_check(
            "M-CLEAR-REUSE-ALLOC",
            expected=(0, 0),
            actual=(alloc.walk.valid, alloc.handshake),
        )
        hs, _w, _n, _a = await _step(env, ready=1)
        ut_check(
            "M-CLEAR-REUSE-ALLOC",
            expected=(1, new.vpn, new.s2xlate, 1),
            actual=(
                hs.walk.valid,
                hs.walk.vpn,
                hs.walk.s2xlate,
                hs.handshake,
            ),
        )
        ut_check(
            "M-CLEAR-SENT-HISTORY",
            expected=(1, new.vpn, new.s2xlate),
            actual=(hs.walk.valid, hs.walk.vpn, hs.walk.s2xlate),
        )
        probe = await env.step(ready=1)
        ut_check(
            "M-CLEAR-SENT-HISTORY",
            expected=0,
            actual=probe.walk.valid,
        )
        report = await env.finish(observe_cycles=1)
        assert report.pending == 0
