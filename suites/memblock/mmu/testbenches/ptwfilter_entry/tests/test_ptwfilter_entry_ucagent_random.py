"""Replayable constrained-random tests on the real PTWFilterEntry_1 DUT.

Each test derives its Python RNG from the task seed (``toffee_ut_seed``) that
the native fixture also passes to the simulator, drives only legal hardware
transactions through the public API, and compares the full sampled output set
against the independent ``RefModel`` on every cycle via ``ut_check``.
"""

import random

import pytest

from suites.memblock.mmu.testbenches.ptwfilter_entry.env.ucagent.transactions import ContextSelection
from suites.memblock.mmu.testbenches.ptwfilter_entry.tests.test_ptwfilter_entry_ucagent_scenarios import Harness, early_for, ing, reply_for


def _task_seed(request):
    seed = request.config.getoption("toffee_ut_seed")
    print(f"random task seed={seed}")
    return seed


def _random_context(rng):
    return ContextSelection(
        satp_asid=rng.randint(0, 7),
        vsatp_asid=rng.randint(0, 7),
        hgatp_vmid=rng.randint(0, 7),
    )


def _random_ingress(rng, key_pool):
    count = rng.randint(0, 4)
    lanes = rng.sample(range(4), count)
    requests = []
    for lane in lanes:
        if requests and rng.random() < 0.2:
            earlier = rng.choice(requests)
            vpn = earlier.vpn
            mode = earlier.s2xlate
        else:
            vpn = rng.choice(key_pool)
            mode = rng.randint(0, 3)
        valid = 0 if rng.random() < 0.12 else 1
        requests.append(
            ing(lane, vpn, mode, rng.randint(0, 1), rng.randint(0, 1), valid=valid)
        )
    return tuple(requests)


def _reply_matching(rng, vpn, mode, ctx, *, level=0, n=1):
    if mode == 0:
        asid = ctx.satp_asid
    else:
        asid = ctx.vsatp_asid
    vmid = ctx.hgatp_vmid
    perm_g = 1 if rng.random() < 0.15 else 0
    valididx = 0xFF if rng.random() < 0.7 else rng.randint(0, 0xFF)
    valid = 0 if rng.random() < 0.1 else 1
    return reply_for(
        vpn,
        mode,
        level=level,
        n=n,
        asid=asid,
        vmid=vmid,
        perm_g=perm_g,
        valididx=valididx,
        valid=valid,
    )


def _check_acceptance(expected, exchange, issue_ready):
    accepted = expected["io_ptw_req_0_valid"] == 1 and issue_ready == 1
    assert exchange.issue.accepted is accepted
    if accepted:
        assert exchange.issue.valid == 1 and exchange.issue.ready == 1
        assert len(exchange.handshake_acceptances) == 1
    else:
        assert len(exchange.handshake_acceptances) == 0


def _alloc_matrix_id(diag):
    lanes = diag["lanes"]
    outcomes = [lane["outcome"] for lane in lanes]
    if "resp_suppressed" in outcomes:
        return "M-ALLOC-SUPPRESS-01"
    if "dup_same_cycle" in outcomes:
        return "M-ALLOC-DEDUP-02"
    if "dup_existing" in outcomes:
        return "M-ALLOC-DEDUP-01"
    if "full_reject" in outcomes:
        return "M-ALLOC-FULL-01"
    if any(lane["lane"] == 3 and lane["outcome"] == "new_alloc" for lane in lanes):
        return "M-ALLOC-LANE3-01"
    if "new_alloc" in outcomes:
        return "M-ALLOC-BASIC-01"
    if "invalid_lane" in outcomes:
        return "M-ALLOC-BASIC-02"
    return "M-ALLOC-BASIC-03"


@pytest.mark.random
@pytest.mark.scenario("SC-ALLOC-BASIC")
@pytest.mark.scenario("SC-ALLOC-DEDUP")
@pytest.mark.scenario("SC-ALLOC-FULL")
@pytest.mark.scenario("SC-ALLOC-RESP-SUPPRESS")
@pytest.mark.scenario("SC-ALLOC-REUSE")
@pytest.mark.scenario("SC-ALLOC-LANE3")
@pytest.mark.asyncio
async def test_random_alloc_dedup_full_suppress_reuse(uca_ptwfilter_entry_env, ut_check, request):
    """Random legal ingress/reply/context mixes exercise allocation outcomes."""
    env = uca_ptwfilter_entry_env
    seed = _task_seed(request)
    rng = random.Random(seed * 1009 + 17)
    h = Harness(env.transactions, ut_check)
    await h.reset()
    base = (rng.getrandbits(30) << 8) & ((1 << 38) - 1)
    key_pool = [base | (index * 0x11) for index in range(6)]
    key_pool.extend(rng.getrandbits(38) for _ in range(2))
    counts = {}
    for _ in range(110):
        ctx = _random_context(rng)
        requests = _random_ingress(rng, key_pool)
        reply = None
        if requests and rng.random() < 0.3:
            chosen = rng.choice(requests)
            reply = _reply_matching(rng, chosen.vpn, chosen.s2xlate, ctx)
        elif rng.random() < 0.3:
            occupied = [slot for slot in h.model.slots if slot is not None]
            if occupied:
                slot = rng.choice(occupied)
                vpn = slot["vpn"]
                if rng.random() < 0.2:
                    vpn ^= 1 << rng.randint(0, 37)
                mode = slot["s2xlate"]
                if rng.random() < 0.15:
                    mode = (mode + rng.randint(1, 3)) % 4
                reply = _reply_matching(
                    rng,
                    vpn,
                    mode,
                    ctx,
                    level=rng.randint(0, 3),
                    n=rng.randint(0, 1),
                )
        issue_ready = 1 if rng.random() < 0.5 else 0
        ever_used_before = set(h.cov.ever_used)
        e, x = await h.cycle(
            ingress=requests,
            reply=reply,
            issue_ready=issue_ready,
            context=ctx,
        )
        diag = h.model.last_diag
        for lane in diag["lanes"]:
            counts[lane["outcome"]] = counts.get(lane["outcome"], 0) + 1
        reused = any(
            lane["outcome"] == "new_alloc" and lane["idx"] in ever_used_before
            for lane in diag["lanes"]
        )
        if reused:
            counts["slot_reuse"] = counts.get("slot_reuse", 0) + 1
        matrix_id = _alloc_matrix_id(diag)
        if reused and matrix_id in ("M-ALLOC-BASIC-01", "M-ALLOC-LANE3-01"):
            matrix_id = "M-ALLOC-REUSE-01"
        h.check(matrix_id, e, x)
        _check_acceptance(e, x, issue_ready)
    print(f"alloc outcome counts={sorted(counts.items())}")
    await h.close()


@pytest.mark.random
@pytest.mark.scenario("SC-SEND-BASIC")
@pytest.mark.scenario("SC-SEND-WAIT")
@pytest.mark.scenario("SC-SEND-RESELECT")
@pytest.mark.scenario("SC-SEND-SAME-CYCLE")
@pytest.mark.asyncio
async def test_random_send_wait_reselect_same_cycle(uca_ptwfilter_entry_env, ut_check, request):
    """Random backpressure, low-slot inserts and concurrent replies exercise Issue selection."""
    env = uca_ptwfilter_entry_env
    seed = _task_seed(request)
    rng = random.Random(seed * 1013 + 29)
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key_pool = [rng.getrandbits(38) for _ in range(8)]
    wait_streak = 0
    for _ in range(90):
        ctx = _random_context(rng)
        requests = _random_ingress(rng, key_pool)
        if wait_streak < 2 and rng.random() < 0.25:
            issue_ready = 0
            wait_streak += 1
        else:
            issue_ready = 1 if rng.random() < 0.5 else 0
            wait_streak = 0
        reply = None
        occupied = [slot for slot in h.model.slots if slot is not None]
        if occupied and rng.random() < 0.35:
            slot = rng.choice(occupied)
            reply = _reply_matching(
                rng,
                slot["vpn"],
                slot["s2xlate"],
                ctx,
                level=rng.randint(0, 3),
                n=rng.randint(0, 1),
            )
        e, x = await h.cycle(
            ingress=requests,
            reply=reply,
            issue_ready=issue_ready,
            context=ctx,
        )
        diag = h.model.last_diag
        if reply is not None and reply.valid:
            matrix_id = "M-SEND-SAME-03"
        elif diag["issue_valid"] == 0:
            matrix_id = "M-SEND-BASIC-01"
        elif issue_ready == 0:
            matrix_id = "M-SEND-WAIT-02"
        elif e["io_ptw_req_0_valid"] == 1 and reply is not None:
            matrix_id = "M-SEND-SAME-02"
        else:
            matrix_id = "M-SEND-BASIC-02"
        h.check(matrix_id, e, x)
        _check_acceptance(e, x, issue_ready)
        if issue_ready == 0 and diag["issue_valid"] == 1:
            assert x.issue.valid == 1 and x.issue.accepted is False
        if diag["issue_valid"] == 1 and issue_ready == 1:
            assert x.issue.accepted is True
            assert x.handshake_acceptances[0].fields["vpn"] == x.issue.vpn
            assert x.handshake_acceptances[0].fields["s2xlate"] == x.issue.s2xlate
    await h.close()


@pytest.mark.random
@pytest.mark.scenario("SC-RETURN-MODE0")
@pytest.mark.scenario("SC-RETURN-MODE1")
@pytest.mark.scenario("SC-RETURN-MODE2")
@pytest.mark.scenario("SC-RETURN-MODE3")
@pytest.mark.scenario("SC-RETURN-MULTIHIT-RELEASE")
@pytest.mark.scenario("SC-RETURN-NOMATCH")
@pytest.mark.scenario("SC-RETURN-CONTEXT")
@pytest.mark.scenario("SC-RETURN-FLUSH-EDGE")
@pytest.mark.asyncio
async def test_random_return_modes_context_multihit_flush(uca_ptwfilter_entry_env, ut_check, request):
    """Random page-granular replies across modes, levels, contexts and flush edges."""
    env = uca_ptwfilter_entry_env
    seed = _task_seed(request)
    rng = random.Random(seed * 1019 + 41)
    h = Harness(env.transactions, ut_check)
    await h.reset()
    base = (rng.getrandbits(29) << 9) & ((1 << 38) - 1)
    cluster = [base | (index * 0x11) for index in range(8)]
    key_pool = cluster + [rng.getrandbits(38) for _ in range(4)]
    counts = {"hit": 0, "multihit": 0, "miss": 0, "flush_hit": 0}
    for cycle in range(110):
        ctx = _random_context(rng)
        requests = ()
        if len([s for s in h.model.slots if s is not None]) < 8:
            requests = _random_ingress(rng, key_pool)
        occupied = [slot for slot in h.model.slots if slot is not None]
        reply = None
        flush = 1 if (cycle > 5 and rng.random() < 0.08) else 0
        if occupied and rng.random() < 0.8:
            slot = rng.choice(occupied)
            vpn = slot["vpn"]
            mode = slot["s2xlate"]
            if rng.random() < 0.25:
                vpn ^= 1 << rng.randint(0, 37)
            if rng.random() < 0.15:
                mode = (mode + rng.randint(1, 3)) % 4
            if rng.random() < 0.4:
                level, n = 0, 1
            elif rng.random() < 0.2:
                level, n = 0, 0
            else:
                level, n = rng.randint(1, 3), rng.randint(0, 1)
            reply = _reply_matching(rng, vpn, mode, ctx, level=level, n=n)
            if rng.random() < 0.2:
                reply = reply_for(
                    vpn,
                    mode,
                    level=level,
                    n=n,
                    asid=rng.randint(0, 7),
                    vmid=rng.randint(0, 7),
                    perm_g=rng.randint(0, 1),
                    valididx=rng.randint(0, 0xFF),
                    valid=rng.randint(0, 1),
                )
        elif rng.random() < 0.4:
            reply = _reply_matching(
                rng,
                rng.getrandbits(38),
                rng.randint(0, 3),
                ctx,
                level=rng.randint(0, 3),
                n=rng.randint(0, 1),
            )
        issue_ready = 1 if rng.random() < 0.4 else 0
        e, x = await h.cycle(
            ingress=requests,
            reply=reply,
            issue_ready=issue_ready,
            context=ctx,
            flush=flush,
        )
        diag = h.model.last_diag
        if flush:
            matrix_id = "M-RET-FLUSH-01"
            if diag["hits"]:
                counts["flush_hit"] += 1
        elif reply is not None and reply.valid and len(diag["hits"]) >= 2:
            matrix_id = "M-RET-REL-02"
            counts["multihit"] += 1
        elif reply is not None and reply.valid and diag["hits"]:
            matrix_id = f"M-RET{reply.s2xlate}-01"
            counts["hit"] += 1
        elif reply is not None and reply.valid:
            matrix_id = "M-RET-NOM-01"
            counts["miss"] += 1
        elif reply is not None:
            matrix_id = "M-RET-NOM-04"
        else:
            matrix_id = "M-RET-CTX-01"
        h.check(matrix_id, e, x, skip_tickets=bool(flush))
        _check_acceptance(e, x, issue_ready)
    print(f"return outcome counts={sorted(counts.items())}")
    await h.close()


@pytest.mark.random
@pytest.mark.scenario("SC-FAST-EXACT")
@pytest.mark.scenario("SC-FAST-TIMING-SHIELD")
@pytest.mark.scenario("SC-FAST-SAMPLING-EDGE")
@pytest.mark.asyncio
async def test_random_fast_path_shield_and_edges(uca_ptwfilter_entry_env, ut_check, request):
    """Random Early samples, near misses, flush/reset shields and sampling edges."""
    env = uca_ptwfilter_entry_env
    seed = _task_seed(request)
    rng = random.Random(seed * 1021 + 53)
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key_pool = [rng.getrandbits(38) for _ in range(8)]
    for _ in range(110):
        ctx = _random_context(rng)
        requests = _random_ingress(rng, key_pool) if rng.random() < 0.5 else ()
        occupied = [slot for slot in h.model.slots if slot is not None]
        early = None
        if occupied and rng.random() < 0.75:
            slot = rng.choice(occupied)
            vpn = slot["vpn"]
            mode = slot["s2xlate"]
            choice = rng.random()
            if choice < 0.2:
                vpn ^= 1 << rng.randint(0, 37)
            elif choice < 0.3:
                mode = (mode + rng.randint(1, 3)) % 4
            valid = 0 if rng.random() < 0.12 else 1
            early = early_for(vpn, mode, valid=valid)
        elif rng.random() < 0.3:
            early = early_for(
                rng.getrandbits(38), rng.randint(0, 3), valid=rng.randint(0, 1)
            )
        reply = None
        if occupied and rng.random() < 0.25:
            slot = rng.choice(occupied)
            reply = _reply_matching(
                rng,
                slot["vpn"],
                slot["s2xlate"],
                ctx,
                level=rng.randint(0, 3),
                n=rng.randint(0, 1),
            )
        reset = 1 if rng.random() < 0.05 else 0
        flush = 1 if (not reset and rng.random() < 0.08) else 0
        issue_ready = 1 if rng.random() < 0.5 else 0
        e, x = await h.cycle(
            ingress=requests,
            reply=reply,
            early=early,
            issue_ready=issue_ready,
            context=ctx,
            flush=flush,
            reset=reset,
        )
        diag = h.model.last_diag
        if reset:
            matrix_id = "M-FAST-TIME-04"
        elif flush and early is not None and early.valid:
            matrix_id = "M-FAST-TIME-02"
        elif flush:
            matrix_id = "M-FAST-TIME-03"
        elif early is not None and early.valid and (reply is not None or requests):
            matrix_id = "M-FAST-EDGE-02"
        elif early is not None and not early.valid:
            matrix_id = "M-FAST-EXACT-05"
        elif diag["raw_fast_mask"]:
            matrix_id = "M-FAST-EXACT-01"
        else:
            matrix_id = "M-FAST-EXACT-02"
        h.check(matrix_id, e, x, skip_tickets=bool(reset or flush))
        _check_acceptance(e, x, issue_ready)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-FAST-EXACT-01", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-FAST-EXACT-01", e, x)
    await h.close()


@pytest.mark.random
@pytest.mark.scenario("SC-CLEAR-RESET")
@pytest.mark.scenario("SC-CLEAR-FLUSH")
@pytest.mark.scenario("SC-CLEAR-REUSE")
@pytest.mark.asyncio
async def test_random_clear_reset_flush_reuse(uca_ptwfilter_entry_env, ut_check, request):
    """Random reset/flush timing with concurrent ingress, reply, Early and Issue."""
    env = uca_ptwfilter_entry_env
    seed = _task_seed(request)
    rng = random.Random(seed * 1031 + 67)
    h = Harness(env.transactions, ut_check)
    await h.reset()
    key_pool = [rng.getrandbits(38) for _ in range(8)]
    counts = {"reset": 0, "flush": 0, "reuse_alloc": 0}
    for cycle in range(110):
        ctx = _random_context(rng)
        requests = _random_ingress(rng, key_pool)
        occupied = [slot for slot in h.model.slots if slot is not None]
        reply = None
        if occupied and rng.random() < 0.4:
            slot = rng.choice(occupied)
            reply = _reply_matching(
                rng,
                slot["vpn"],
                slot["s2xlate"],
                ctx,
                level=rng.randint(0, 3),
                n=rng.randint(0, 1),
            )
        early = None
        if occupied and rng.random() < 0.4:
            slot = rng.choice(occupied)
            early = early_for(slot["vpn"], slot["s2xlate"])
        reset = 1 if (cycle > 2 and rng.random() < 0.07) else 0
        flush = 1 if (cycle > 2 and rng.random() < 0.12) else 0
        issue_ready = 1 if rng.random() < 0.5 else 0
        ever_used_before = set(h.cov.ever_used)
        e, x = await h.cycle(
            ingress=requests,
            reply=reply,
            early=early,
            issue_ready=issue_ready,
            context=ctx,
            flush=flush,
            reset=reset,
        )
        diag = h.model.last_diag
        if reset:
            counts["reset"] += 1
            matrix_id = "M-CLEAR-RESET-01"
        elif flush:
            counts["flush"] += 1
            matrix_id = "M-CLEAR-FLUSH-02"
        elif any(
            lane["outcome"] == "new_alloc" and lane["idx"] in ever_used_before
            for lane in diag["lanes"]
        ):
            counts["reuse_alloc"] += 1
            matrix_id = "M-CLEAR-REUSE-01"
        elif requests:
            matrix_id = "M-CLEAR-REUSE-01"
        else:
            matrix_id = "M-CLEAR-FLUSH-04"
        h.check(matrix_id, e, x, skip_tickets=bool(reset or flush))
        _check_acceptance(e, x, issue_ready)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-CLEAR-REUSE-02", e, x)
    e, x = await h.cycle(issue_ready=1)
    h.check("M-CLEAR-REUSE-02", e, x)
    print(f"clear outcome counts={sorted(counts.items())}")
    await h.close()
