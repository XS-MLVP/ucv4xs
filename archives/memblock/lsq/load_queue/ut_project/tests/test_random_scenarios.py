"""Replayable constrained-random LoadQueue scenario checks on the real DUT.

Each node reads the task seed from pytest configuration, prints the seed and the
chosen stimulus parameters, drives legal transactions into the native DUT, and
compares actual outputs against the independent input-side ledgers/models in
ut_project.env.scenario_support. Every comparison uses ut_check with the
scenario's existing behavior-matrix identifiers.
"""

from __future__ import annotations

from random import Random

import pytest

from ut_project.env.scenario_support import (
    RarLedger,
    check_cr_new_completion,
    choose_paddrs,
    decode,
    enq_req,
    expected_bypass_s1,
    expected_bypass_s2,
    expected_exception_info,
    expected_mdp_train,
    expected_replay_view,
    expected_rollback,
    expected_uncache_req,
    ldin_commit,
    payload,
    rar_cycle,
    rar_observe_no_extra,
    rar_req,
    rar_release_step,
    raw_observe_no_pulse,
    raw_query,
    raw_valid_fields,
    raw_wait_pulse,
    replay_alloc,
    replay_ldin,
    store_addr,
    uncache_ldin,
    wait_lq_ptr,
)


def _seed(request) -> int:
    seed = int(request.config.getoption("toffee_ut_seed"))
    print(f"seed={seed}")
    return seed


def _ready_all(env, ready: int = 1) -> dict[str, dict[str, int]]:
    return {
        f"replay_ready_{lane}": payload(env, f"replay_ready_{lane}", {"ready": ready})
        for lane in range(3)
    }


def _rob(env, *, head: int = 0, pending: int = 0xFF) -> dict[str, int]:
    return payload(env, "rob_ctrl", {"headIsLoad": head, "pendingPtr_value": pending})


def _uready(env, ready: int = 1) -> dict[str, dict[str, int]]:
    return {"uncache_req_ready": payload(env, "uncache_req_ready", {"ready": ready})}


def _id_resp(env, *, mid: int, sid: int) -> dict[str, int]:
    return payload(env, "uncache_idResp", {"valid": 1, "bits_mid": mid, "bits_sid": sid})


def _resp(env, *, sid: int, data: int, error: int = 0, nderr: int = 0) -> dict[str, int]:
    return payload(
        env,
        "uncache_resp",
        {"valid": 1, "bits_id": sid, "bits_data": data, "bits_error": error, "bits_nderr": nderr},
    )


def _bypass(env, lane: int, *, lq: int, nc: int = 0, mmio: int = 0) -> dict[str, int]:
    return payload(
        env,
        f"bypass_req_{lane}",
        {"valid": 1, "bits_lqIdx_value": lq, "bits_isNCReplay": nc, "bits_isMMIOReplay": mmio},
    )


def _vlq_commit(env, lane: int, lq: int, flag: int = 0) -> dict[str, int]:
    return ldin_commit(
        env,
        lane,
        bits_uop_lqIdx_value=lq,
        bits_uop_lqIdx_flag=flag,
        bits_schedIndex=63,
    )


def _check_ptr_sequence(beats, start_ptr=0, start_flag=0):
    prev, flag = start_ptr, start_flag
    consistent = True
    bits = 0
    zero_bits = 0
    for _snap, lq, ptr in beats:
        if lq["bits"] == 0:
            zero_bits += 1
        nxt = prev + lq["bits"]
        nf = flag
        if nxt >= 120:
            nxt -= 120
            nf ^= 1
        if ptr["value"] != nxt or ptr["flag"] != nf:
            consistent = False
        prev, flag = nxt, nf
        bits += lq["bits"]
    return bits, prev, flag, consistent, zero_bits


def _random_replay_ldin(
    env,
    lane,
    rng,
    *,
    sched_index,
    lq_value,
    rob_value,
    cause=5,
    handled_by_mshr=1,
    mshr_id=None,
    tlb_id=None,
    nc=0,
    mmio=0,
    paddr=0,
    vaddr=None,
    update_addr_valid=0,
    need_rep=1,
):
    if vaddr is None:
        vaddr = rng.randrange(0, 0x1000)
    if mshr_id is None:
        mshr_id = rng.randrange(0, 16)
    if tlb_id is None:
        tlb_id = rng.randrange(0, 16)
    overrides = {
        "bits_uop_ftqPtr_value": rng.randint(0, 63),
        "bits_uop_ftqPtr_flag": rng.randint(0, 1),
        "bits_uop_ftqOffset": rng.randint(0, 31),
        "bits_uop_isRVC": rng.randint(0, 1),
        "bits_uop_pdest": rng.randint(0, 255),
        "bits_uop_lqIdx_value": lq_value,
        "bits_uop_lqIdx_flag": 0,
        "bits_uop_robIdx_value": rob_value,
        "bits_uop_robIdx_flag": 0,
        "bits_uop_robIdx_isFormer": 0,
        "bits_paddr": paddr,
        "bits_fullva": vaddr,
        "bits_mmio": mmio,
        "bits_updateAddrValid": update_addr_valid,
    }
    return replay_ldin(
        env,
        lane,
        sched_index=sched_index,
        lq_value=lq_value,
        rob_value=rob_value,
        need_rep=need_rep,
        cause=cause,
        nc=nc,
        vaddr=vaddr,
        mask=0x0F,
        fu_op=0,
        mshr_id=mshr_id,
        handled_by_mshr=handled_by_mshr,
        tlb_id=tlb_id,
        **overrides,
    )


@pytest.mark.random
@pytest.mark.scenario("S-VLQ-MULTI8")
@pytest.mark.asyncio
async def test_random_vlq_multi8(env, ut_check, request):
    """Random same-cycle valid subset, lqIdx assignment and commit order."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    k = rng.randint(1, 8)
    lanes = rng.sample(range(8), k)
    lqs = list(range(k))
    rng.shuffle(lqs)
    mapping = {lane: lqs[i] for i, lane in enumerate(lanes)}
    updates = {}
    for lane in range(8):
        if lane in mapping:
            updates[f"enq_req_{lane}"] = enq_req(
                env,
                lane,
                bits_lqIdx_value=mapping[lane],
                bits_robIdx_value=rng.randint(0, 255),
            )
        else:
            updates[f"enq_req_{lane}"] = enq_req(
                env,
                lane,
                bits_lqIdx_value=lane,
                bits_robIdx_value=rng.randint(0, 255),
                valid=0,
            )
    print(f"vlq_multi8 k={k} lanes={lanes} mapping={mapping}")
    await env.step(updates)
    order = list(range(k))
    rng.shuffle(order)
    beats = []
    redirects = 0
    stalls = 0
    last = None

    def record(s):
        nonlocal redirects, stalls, last
        last = s
        lq = decode(env, s, "lqDeq")
        ptr = decode(env, s, "lqDeqPtr")
        if lq["valid"] == 1:
            beats.append((s, lq, ptr))
        redirects += decode(env, s, "lqRedirect")["valid"]
        stalls += decode(env, s, "lqRecoverStall")["recoverStall"]

    for start in range(0, k, 3):
        chunk = order[start : start + 3]
        upd = {
            f"ldin_{lane}": _vlq_commit(env, lane, lq)
            for lane, lq in enumerate(chunk)
        }
        record(await env.step(upd))
        for _ in range(rng.randint(0, 2)):
            record(await env.step({}))
    for _ in range(12):
        record(await env.step({}))
    bits, prev, flag, consistent, zero_bits = _check_ptr_sequence(beats)
    final_ptr = decode(env, last, "lqDeqPtr")
    env.checker.check_value(
        ut_check,
        "M-VLQ-MULTI8-ALL",
        expected={
            "accepted": k,
            "completed_bits": k,
            "final_ptr_value": k,
            "final_ptr_flag": 0,
            "ptr_consistent": 1,
            "zero_bits": 0,
            "redirects": 0,
            "stalls": 0,
        },
        actual={
            "accepted": k,
            "completed_bits": bits,
            "final_ptr_value": final_ptr["value"],
            "final_ptr_flag": final_ptr["flag"],
            "ptr_consistent": int(consistent and prev == k and flag == 0),
            "zero_bits": zero_bits,
            "redirects": redirects,
            "stalls": stalls,
        },
    )
    env.checker.check_value(
        ut_check,
        "M-VLQ-MULTI8-SUBSET",
        expected={"invalid_lanes": 8 - k, "completed_bits": k, "invalid_completions": 0},
        actual={
            "invalid_lanes": 8 - k,
            "completed_bits": bits,
            "invalid_completions": max(0, bits - k),
        },
    )


@pytest.mark.random
@pytest.mark.scenario("S-VLQ-CONTIG")
@pytest.mark.asyncio
async def test_random_vlq_contig(env, ut_check, request):
    """Random gap position and commit order: stall at gap then advance after fill."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    total = rng.randint(4, 8)
    gap = rng.randint(1, total - 1)
    present = [i for i in range(total) if i != gap]
    rng.shuffle(present)
    print(f"vlq_contig total={total} gap={gap} enq_order={present}")
    for lq in present:
        await env.step(
            {
                "enq_req_0": enq_req(
                    env, 0, bits_lqIdx_value=lq, bits_robIdx_value=rng.randint(0, 255)
                )
            }
        )
    order = present[:]
    rng.shuffle(order)
    beats1 = []
    redirects1 = 0
    stalls1 = 0
    last1 = None

    def record1(s):
        nonlocal redirects1, stalls1, last1
        last1 = s
        lq = decode(env, s, "lqDeq")
        ptr = decode(env, s, "lqDeqPtr")
        if lq["valid"] == 1:
            beats1.append((s, lq, ptr))
        redirects1 += decode(env, s, "lqRedirect")["valid"]
        stalls1 += decode(env, s, "lqRecoverStall")["recoverStall"]

    for start in range(0, len(order), 3):
        chunk = order[start : start + 3]
        upd = {
            f"ldin_{lane}": _vlq_commit(env, lane, lq)
            for lane, lq in enumerate(chunk)
        }
        record1(await env.step(upd))
        for _ in range(rng.randint(0, 2)):
            record1(await env.step({}))
    for _ in range(8):
        record1(await env.step({}))
    bits1, prev1, flag1, consistent1, zero1 = _check_ptr_sequence(beats1)
    ptr1 = decode(env, last1, "lqDeqPtr")
    env.checker.check_value(
        ut_check,
        "M-VLQ-CONTIG-STALL",
        expected={
            "stall_bits": gap,
            "final_ptr_value": gap,
            "final_ptr_flag": 0,
            "ptr_consistent": 1,
            "zero_bits": 0,
            "redirects": 0,
            "stalls": 0,
        },
        actual={
            "stall_bits": bits1,
            "final_ptr_value": ptr1["value"],
            "final_ptr_flag": ptr1["flag"],
            "ptr_consistent": int(consistent1 and prev1 == gap and flag1 == 0),
            "zero_bits": zero1,
            "redirects": redirects1,
            "stalls": stalls1,
        },
    )
    await env.step(
        {
            "enq_req_0": enq_req(
                env, 0, bits_lqIdx_value=gap, bits_robIdx_value=rng.randint(0, 255)
            )
        }
    )
    await env.step({"ldin_0": _vlq_commit(env, 0, gap)})
    beats2 = []
    redirects2 = 0
    stalls2 = 0
    last2 = None

    def record2(s):
        nonlocal redirects2, stalls2, last2
        last2 = s
        lq = decode(env, s, "lqDeq")
        ptr = decode(env, s, "lqDeqPtr")
        if lq["valid"] == 1:
            beats2.append((s, lq, ptr))
        redirects2 += decode(env, s, "lqRedirect")["valid"]
        stalls2 += decode(env, s, "lqRecoverStall")["recoverStall"]

    for _ in range(10):
        record2(await env.step({}))
    bits2, prev2, flag2, consistent2, zero2 = _check_ptr_sequence(
        beats2, start_ptr=prev1, start_flag=flag1
    )
    ptr2 = decode(env, last2, "lqDeqPtr")
    env.checker.check_value(
        ut_check,
        "M-VLQ-CONTIG-ADVANCE",
        expected={
            "advance_bits": total - gap,
            "final_ptr_value": total,
            "final_ptr_flag": 0,
            "ptr_consistent": 1,
            "zero_bits": 0,
            "redirects": 0,
            "stalls": 0,
        },
        actual={
            "advance_bits": bits2,
            "final_ptr_value": ptr2["value"],
            "final_ptr_flag": ptr2["flag"],
            "ptr_consistent": int(consistent2 and prev2 == total and flag2 == 0),
            "zero_bits": zero2,
            "redirects": redirects2,
            "stalls": stalls2,
        },
    )


@pytest.mark.random
@pytest.mark.scenario("S-RAR-RECORD-QUERY-HIT")
@pytest.mark.asyncio
async def test_random_rar_record_query_hit(env, ut_check, request):
    """Random record/query identities exercise hit and miss response domains."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    ledger = RarLedger()
    start = rng.randrange(0x100, 0x2000) * 0x40
    rec_p, miss_p = choose_paddrs(2, start=start)
    rec_rob = rng.randint(10, 240)
    rec_lq = rng.randint(1, 20)
    alloc = rar_req(
        env,
        0,
        req_bits_lqIdx_value=rec_lq,
        req_bits_robIdx_value=rec_rob,
        req_bits_paddr=rec_p,
        req_bits_dataValid=0,
        req_bits_nc=0,
    )
    _, _, exp = await rar_cycle(env, ledger, {0: alloc})
    assert exp[0]["observed_ready"] == 1
    await rar_release_step(env, ledger, rec_p)
    hit_lane = rng.randint(0, 2)
    q_rob = rng.randint(0, rec_rob - 1)
    q_hit = rar_req(
        env,
        hit_lane,
        req_bits_robIdx_value=q_rob,
        req_bits_robIdx_isFormer=rng.randint(0, 1),
        req_bits_paddr=rec_p,
        req_bits_lqIdx_value=0,
    )
    _, resp_snap, exp = await rar_cycle(env, ledger, {hit_lane: q_hit})
    assert exp[hit_lane]["observed_ready"] == 1
    assert exp[hit_lane]["resp_bits_nuke"] == 1
    env.check_output_view(
        ut_check,
        "M-RAR-HIT-NUKE",
        f"rarNukeQuery_resp_{hit_lane}",
        {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": 1},
        resp_snap,
    )
    await rar_observe_no_extra(env, [hit_lane], cycles=2)
    miss_mode = rng.choice(["paddr", "age"])
    miss_lane = rng.randint(0, 2)
    if miss_mode == "paddr":
        q_miss = rar_req(
            env,
            miss_lane,
            req_bits_robIdx_value=q_rob,
            req_bits_robIdx_isFormer=rng.randint(0, 1),
            req_bits_paddr=miss_p,
            req_bits_lqIdx_value=0,
        )
    else:
        newer = rng.randint(rec_rob + 1, 255)
        q_miss = rar_req(
            env,
            miss_lane,
            req_bits_robIdx_value=newer,
            req_bits_robIdx_isFormer=rng.randint(0, 1),
            req_bits_paddr=rec_p,
            req_bits_lqIdx_value=0,
        )
    print(
        f"rar_hit rec_p={rec_p:#x} rec_rob={rec_rob} rec_lq={rec_lq} "
        f"hit_lane={hit_lane} q_rob={q_rob} miss_mode={miss_mode} miss_lane={miss_lane}"
    )
    _, resp_snap2, exp2 = await rar_cycle(env, ledger, {miss_lane: q_miss})
    assert exp2[miss_lane]["observed_ready"] == 1
    assert exp2[miss_lane]["resp_bits_nuke"] == 0
    env.check_output_view(
        ut_check,
        "M-RAR-MISS-NONUKE",
        f"rarNukeQuery_resp_{miss_lane}",
        {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": 0},
        resp_snap2,
    )
    await rar_observe_no_extra(env, [miss_lane], cycles=2)


@pytest.mark.random
@pytest.mark.scenario("S-RAR-MULTIQUERY")
@pytest.mark.asyncio
async def test_random_rar_multiquery(env, ut_check, request):
    """Random three-lane query payloads preserve per-lane isolation."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    ledger = RarLedger()
    start = rng.randrange(0x100, 0x2000) * 0x40
    rec_p, miss_p = choose_paddrs(2, start=start)
    rec_rob = rng.randint(10, 240)
    alloc = rar_req(
        env,
        0,
        req_bits_lqIdx_value=rng.randint(1, 20),
        req_bits_robIdx_value=rec_rob,
        req_bits_paddr=rec_p,
    )
    _, _, exp = await rar_cycle(env, ledger, {0: alloc})
    assert exp[0]["observed_ready"] == 1
    await rar_release_step(env, ledger, rec_p)
    hit_lane = rng.randint(0, 2)
    others = [lane for lane in range(3) if lane != hit_lane]
    q_rob = rng.randint(0, rec_rob - 1)
    q_hit = rar_req(
        env,
        hit_lane,
        req_bits_robIdx_value=q_rob,
        req_bits_robIdx_isFormer=rng.randint(0, 1),
        req_bits_paddr=rec_p,
        req_bits_lqIdx_value=0,
    )
    q_miss = rar_req(
        env,
        others[0],
        req_bits_robIdx_value=q_rob,
        req_bits_robIdx_isFormer=rng.randint(0, 1),
        req_bits_paddr=miss_p,
        req_bits_lqIdx_value=0,
    )
    q_rand = rar_req(
        env,
        others[1],
        req_bits_robIdx_flag=rng.randint(0, 1),
        req_bits_robIdx_value=rng.randint(0, 255),
        req_bits_robIdx_isFormer=rng.randint(0, 1),
        req_bits_paddr=rng.choice([rec_p, miss_p]),
        req_bits_lqIdx_value=0,
    )
    payloads = {hit_lane: q_hit, others[0]: q_miss, others[1]: q_rand}
    print(
        f"rar_multiquery rec_p={rec_p:#x} rec_rob={rec_rob} hit_lane={hit_lane} "
        f"miss_lane={others[0]} rand_lane={others[1]}"
    )
    _, resp_snap, exp = await rar_cycle(env, ledger, payloads)
    assert exp[hit_lane]["resp_bits_nuke"] == 1
    assert exp[others[0]]["resp_bits_nuke"] == 0
    for lane in range(3):
        assert exp[lane]["observed_ready"] == 1
        env.check_output_view(
            ut_check,
            "M-RAR-3WAY-ISOLATION",
            f"rarNukeQuery_resp_{lane}",
            {
                "req_ready": 1,
                "resp_valid": 1,
                "resp_bits_nuke": exp[lane]["resp_bits_nuke"],
            },
            resp_snap,
        )
    await rar_observe_no_extra(env, [0, 1, 2], cycles=2)


@pytest.mark.random
@pytest.mark.scenario("S-RAR-RELEASE-RECLAIM")
@pytest.mark.asyncio
async def test_random_rar_release_reclaim(env, ut_check, request):
    """Random release subset, wb-pointer advance and post-release queries."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    ledger = RarLedger()
    n = rng.randint(3, 4)
    start = rng.randrange(0x100, 0x2000) * 0x40
    paddrs = choose_paddrs(n, start=start)
    robs = [rng.randint(10, 240) for _ in range(n)]
    for i in range(n):
        alloc = rar_req(
            env,
            0,
            req_bits_lqIdx_value=i + 1,
            req_bits_robIdx_value=robs[i],
            req_bits_paddr=paddrs[i],
        )
        _, _, exp = await rar_cycle(env, ledger, {0: alloc})
        assert exp[0]["observed_ready"] == 1
    wb_advance = rng.randint(0, min(2, n - 1))
    release_indices = set()
    if wb_advance >= 1:
        release_indices.add(0)
    candidates = [i for i in range(n) if (i + 1) > wb_advance]
    release_indices.add(rng.choice(candidates))
    for i in range(n):
        if rng.random() < 0.5:
            release_indices.add(i)
    for i in sorted(release_indices):
        await rar_release_step(env, ledger, paddrs[i])
    if wb_advance > 0:
        for lq in range(wb_advance):
            await env.step(
                {
                    "enq_req_0": enq_req(
                        env, 0, bits_lqIdx_value=lq, bits_robIdx_value=rng.randint(0, 255)
                    )
                }
            )
        for start_lq in range(0, wb_advance, 3):
            chunk = list(range(start_lq, min(start_lq + 3, wb_advance)))
            upd = {
                f"ldin_{lane}": _vlq_commit(env, lane, lq)
                for lane, lq in enumerate(chunk)
            }
            await env.step(upd)
        await wait_lq_ptr(env, 0, wb_advance, max_cycles=20)
        await env.step({})
        await env.step({})
        ledger.advance_wb(0, wb_advance)
    query_lanes = min(n, 3)
    payloads = {
        lane: rar_req(
            env,
            lane,
            req_bits_robIdx_value=0,
            req_bits_robIdx_isFormer=rng.randint(0, 1),
            req_bits_paddr=paddrs[lane],
            req_bits_lqIdx_value=0,
        )
        for lane in range(query_lanes)
    }
    print(
        f"rar_release n={n} wb_advance={wb_advance} "
        f"release_indices={sorted(release_indices)} query_lanes={query_lanes}"
    )
    _, resp_snap, exp = await rar_cycle(env, ledger, payloads)
    for lane in range(query_lanes):
        assert exp[lane]["observed_ready"] == 1
        expected_nuke = exp[lane]["resp_bits_nuke"]
        flushed = (lane + 1) <= wb_advance and lane in release_indices
        if flushed:
            assert expected_nuke == 0
            matrix_id = "M-RAR-RELEASED-NOHIT"
        else:
            matrix_id = "M-RAR-KEEP-UNRELEASED"
        env.check_output_view(
            ut_check,
            matrix_id,
            f"rarNukeQuery_resp_{lane}",
            {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": expected_nuke},
            resp_snap,
        )
    await rar_observe_no_extra(env, list(range(query_lanes)), cycles=2)


@pytest.mark.random
@pytest.mark.scenario("S-RAW-CONFLICT-ROLLBACK")
@pytest.mark.asyncio
async def test_random_raw_conflict_rollback(env, ut_check, request):
    """Random overlapping paddr/mask, age and FTQ fields produce one rollback/mdpTrain."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    await env.step({})
    await env.step({})
    paddr = rng.randrange(0x1000, 0x100000) * 0x40
    query_bytes = rng.sample([0, 1, 2, 3], k=rng.randint(1, 3))
    query_mask = sum(0xF << (4 * b) for b in query_bytes)
    store_bytes = rng.sample(query_bytes, k=rng.randint(1, len(query_bytes)))
    store_mask = sum(0xF << (4 * b) for b in store_bytes)
    rec_rob = rng.randint(20, 240)
    store_rob = rng.randint(0, rec_rob - 1)
    record = {
        "ftq_flag": rng.randint(0, 1),
        "ftq_value": rng.randint(0, 63),
        "ftq_offset": rng.randint(0, 31),
        "isRVC": rng.randint(0, 1),
        "rob_flag": 0,
        "rob_value": rec_rob,
        "rob_isFormer": 0,
    }
    query = raw_query(
        env,
        0,
        req_bits_robIdx_value=rec_rob,
        req_bits_paddr=paddr,
        req_bits_sqIdx_value=rng.randint(1, 10),
        req_bits_dataValid=1,
        req_bits_mask=query_mask,
        req_bits_isRVC=record["isRVC"],
        req_bits_ftqPtr_flag=record["ftq_flag"],
        req_bits_ftqPtr_value=record["ftq_value"],
        req_bits_ftqOffset=record["ftq_offset"],
    )
    snap_req = await env.step({"rawNukeQuery_req_0": query})
    assert decode(env, snap_req, "rawNukeQuery_resp_0")["req_ready"] == 1
    st = store_addr(
        env,
        0,
        bits_paddr=paddr,
        bits_mask=store_mask,
        bits_tlbMiss=0,
        bits_wlineflag=0,
        bits_uop_robIdx_value=store_rob,
        bits_uop_ftqPtr_flag=rng.randint(0, 1),
        bits_uop_ftqPtr_value=rng.randint(0, 63),
        bits_uop_ftqOffset=rng.randint(0, 31),
        bits_uop_isRVC=rng.randint(0, 1),
    )
    print(
        f"raw_conflict paddr={paddr:#x} qmask={query_mask:#06x} smask={store_mask:#06x} "
        f"rec_rob={rec_rob} store_rob={store_rob} record={record}"
    )
    await env.step({"storeAddrIn_0": st})
    snap, found = await raw_wait_pulse(env, view="nuke_rollback_0", max_cycles=12)
    exp_rb = expected_rollback(record, st)
    exp_md = expected_mdp_train(record, st)
    if not found:
        errors = []
        for mid, view, expected in (
            ("M-RAW-CONFLICT-ROLLBACK", "nuke_rollback_0", exp_rb),
            ("M-RAW-CONFLICT-MDPTRAIN", "mdpTrain", exp_md),
        ):
            try:
                env.check_output_view(ut_check, mid, view, expected, snap)
            except Exception as exc:
                errors.append(exc)
        raise errors[0]
    env.check_output_view(
        ut_check, "M-RAW-CONFLICT-ROLLBACK", "nuke_rollback_0", exp_rb, snap
    )
    env.check_output_view(
        ut_check, "M-RAW-CONFLICT-MDPTRAIN", "mdpTrain", exp_md, snap
    )
    await raw_observe_no_pulse(env, cycles=5)


@pytest.mark.random
@pytest.mark.scenario("S-RAW-NONCONFLICT")
@pytest.mark.asyncio
async def test_random_raw_nonconflict(env, ut_check, request):
    """Random legal non-conflict controls (line, byte mask, age) stay pulse-free."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    await env.step({})
    await env.step({})
    control = rng.choice(["diff_line", "disjoint_mask", "nonqual_age"])
    paddr = rng.randrange(0x1000, 0x100000) * 0x40
    rec_rob = rng.randint(20, 240)
    if control == "diff_line":
        query_mask = store_mask = 0x000F
        store_paddr = paddr + rng.randrange(1, 0x20) * 0x40
        store_rob = rng.randint(0, rec_rob - 1)
    elif control == "disjoint_mask":
        query_mask = 0x000F
        store_mask = 0x00F0
        store_paddr = paddr
        store_rob = rng.randint(0, rec_rob - 1)
    else:
        query_mask = store_mask = 0x000F
        store_paddr = paddr
        store_rob = rng.randint(rec_rob + 1, 255)
    record = {
        "ftq_flag": rng.randint(0, 1),
        "ftq_value": rng.randint(0, 63),
        "ftq_offset": rng.randint(0, 31),
        "isRVC": rng.randint(0, 1),
        "rob_flag": 0,
        "rob_value": rec_rob,
        "rob_isFormer": 0,
    }
    query = raw_query(
        env,
        0,
        req_bits_robIdx_value=rec_rob,
        req_bits_paddr=paddr,
        req_bits_sqIdx_value=rng.randint(1, 10),
        req_bits_dataValid=1,
        req_bits_mask=query_mask,
        req_bits_isRVC=record["isRVC"],
        req_bits_ftqPtr_flag=record["ftq_flag"],
        req_bits_ftqPtr_value=record["ftq_value"],
        req_bits_ftqOffset=record["ftq_offset"],
    )
    snap_req = await env.step({"rawNukeQuery_req_0": query})
    assert decode(env, snap_req, "rawNukeQuery_resp_0")["req_ready"] == 1
    st = store_addr(
        env,
        0,
        bits_paddr=store_paddr,
        bits_mask=store_mask,
        bits_tlbMiss=0,
        bits_wlineflag=0,
        bits_uop_robIdx_value=store_rob,
        bits_uop_ftqPtr_flag=rng.randint(0, 1),
        bits_uop_ftqPtr_value=rng.randint(0, 63),
        bits_uop_ftqOffset=rng.randint(0, 31),
        bits_uop_isRVC=rng.randint(0, 1),
    )
    print(
        f"raw_nonconflict control={control} paddr={paddr:#x} store_paddr={store_paddr:#x} "
        f"qmask={query_mask:#06x} smask={store_mask:#06x} "
        f"rec_rob={rec_rob} store_rob={store_rob}"
    )
    await env.step({"storeAddrIn_0": st})
    zeros = {"rollback_0_valid": 0, "rollback_1_valid": 0, "mdpTrain_valid": 0}
    bad_snapshot = None
    last = None
    for _ in range(6):
        snap = await env.step({})
        last = snap
        fields = raw_valid_fields(env, snap)
        if fields != zeros and bad_snapshot is None:
            bad_snapshot = snap
    target = bad_snapshot if bad_snapshot is not None else last
    env.checker.check_value(
        ut_check,
        "M-RAW-NOCONFLICT-NOROLLBACK",
        expected=zeros,
        actual=raw_valid_fields(env, target),
    )
    assert bad_snapshot is None, (
        f"unexpected rollback/mdpTrain pulse in control window: "
        f"{raw_valid_fields(env, bad_snapshot)}"
    )


@pytest.mark.random
@pytest.mark.scenario("S-REPLAY-ALLOC-EMIT")
@pytest.mark.asyncio
async def test_random_replay_alloc_emit(env, ut_check, request):
    """Random allocation identities and ldin payload fields, checked by expected_replay_view."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    rob_lo = _rob(env, head=0, pending=0xFF)
    ready = _ready_all(env, 1)
    lqs = rng.sample(range(1, 120), 3)
    robs = rng.sample(range(1, 250), 3)
    alloc_updates = {
        f"lrqAlloc_{lane}": replay_alloc(
            env, lane, lq_value=lqs[lane], rob_value=robs[lane]
        )
        for lane in range(3)
    }
    s = await env.step(alloc_updates)
    actual_indices = {
        f"index_{lane}": decode(env, s, f"lrqAllocIndex_{lane}")["index"]
        for lane in range(3)
    }
    env.checker.check_value(
        ut_check,
        "M-REPLAY-ALLOC-INDEX",
        expected={"index_0": 0, "index_1": 1, "index_2": 2},
        actual=actual_indices,
    )
    s = await env.step({"rob_ctrl": rob_lo})
    credit = decode(env, s, "lrqCreditUpdate")
    env.checker.check_value(
        ut_check,
        "M-REPLAY-ALLOC-INDEX",
        expected={"alloc": 1, "borrowAllowed": 0, "returned": 0, "snapshot_valid": 0},
        actual={
            "alloc": decode(env, s, "replayAllocate")["valid"],
            "borrowAllowed": credit["borrowAllowed"],
            "returned": credit["returned"],
            "snapshot_valid": credit["snapshot_valid"],
        },
    )
    ldins = []
    enq_updates = {"rob_ctrl": rob_lo, **ready}
    for lane in range(3):
        ldin = _random_replay_ldin(
            env,
            lane,
            rng,
            sched_index=lane,
            lq_value=lqs[lane],
            rob_value=robs[lane],
        )
        ldins.append(ldin)
        enq_updates[f"ldin_{lane}"] = ldin
    print(f"replay_alloc lqs={lqs} robs={robs} vaddrs={[l['bits_vaddr'] for l in ldins]}")
    await env.step(enq_updates)
    seen = set()
    for _ in range(12):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"] != 1:
                continue
            item = r["bits_uop_lqIdx_value"]
            assert item in lqs, f"unexpected replay identity: {r}"
            slot = lqs.index(item)
            assert item not in seen, f"duplicate replay output for lq={item}"
            seen.add(item)
            env.check_output_view(
                ut_check,
                "M-REPLAY-OUTPUT-IDENTITY",
                f"replay_{lane}",
                expected_replay_view(ldins[slot], slot=slot),
                s,
            )
        if len(seen) == 3:
            break
    assert seen == set(lqs), f"missing replay outputs: seen={seen}"
    fb_updates = {"rob_ctrl": rob_lo, **ready}
    for lane in range(3):
        fb_updates[f"ldin_{lane}"] = replay_ldin(
            env,
            lane,
            sched_index=lane,
            lq_value=lqs[lane],
            rob_value=robs[lane],
            need_rep=0,
            **{"bits_updateAddrValid": 0},
        )
    await env.step(fb_updates)
    returned = 0
    alloc_after = 1
    for _ in range(6):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        returned = decode(env, s, "lrqCreditUpdate")["returned"]
        alloc_after = decode(env, s, "replayAllocate")["valid"]
        if returned == 3:
            break
    extra_outputs = 0
    for _ in range(3):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            extra_outputs += decode(env, s, f"replay_{lane}")["valid"]
    env.checker.check_value(
        ut_check,
        "M-REPLAY-ALLOC-INDEX",
        expected={"returned": 3, "alloc_after": 0, "extra_outputs": 0},
        actual={
            "returned": returned,
            "alloc_after": alloc_after,
            "extra_outputs": extra_outputs,
        },
    )


@pytest.mark.random
@pytest.mark.scenario("S-REPLAY-BACKPRESSURE")
@pytest.mark.asyncio
async def test_random_replay_backpressure(env, ut_check, request):
    """Random payload identity and random backpressure duration."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    rob_lo = _rob(env, head=0, pending=0xFF)
    lq = rng.randint(1, 120)
    rob = rng.randint(1, 250)
    await env.step(
        {
            "lrqAlloc_0": replay_alloc(env, 0, lq_value=lq, rob_value=rob),
            "rob_ctrl": rob_lo,
        }
    )
    ldin = _random_replay_ldin(
        env, 0, rng, sched_index=0, lq_value=lq, rob_value=rob
    )
    await env.step({"ldin_0": ldin, "rob_ctrl": rob_lo})
    lane_found = None
    s = None
    for _ in range(10):
        s = await env.step({"rob_ctrl": rob_lo})
        lanes = [
            lane
            for lane in range(3)
            if decode(env, s, f"replay_{lane}")["valid"] == 1
        ]
        if lanes:
            assert len(lanes) == 1, f"multiple replay lanes valid: {lanes}"
            lane_found = lanes[0]
            break
    assert lane_found is not None, "replay valid did not assert under backpressure"
    exp = expected_replay_view(ldin, slot=0)
    env.check_output_view(
        ut_check, "M-REPLAY-BACKPRESSURE-HOLD", f"replay_{lane_found}", exp, s
    )
    extra_hold = rng.randint(1, 7)
    held_cycles = 1
    for _ in range(extra_hold):
        s = await env.step({"rob_ctrl": rob_lo})
        lanes = [
            lane
            for lane in range(3)
            if decode(env, s, f"replay_{lane}")["valid"] == 1
        ]
        assert lanes == [lane_found], f"backpressure valid changed: {lanes}"
        env.check_output_view(
            ut_check, "M-REPLAY-BACKPRESSURE-HOLD", f"replay_{lane_found}", exp, s
        )
        held_cycles += 1
    print(
        f"replay_bp lq={lq} rob={rob} vaddr={ldin['bits_vaddr']} "
        f"lane={lane_found} held={held_cycles}"
    )
    ready = _ready_all(env, 1)
    handshakes = 0
    for step_index in range(5):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        lanes = [
            lane
            for lane in range(3)
            if decode(env, s, f"replay_{lane}")["valid"] == 1
        ]
        if step_index == 0:
            assert lanes == [lane_found], f"release edge lost valid: {lanes}"
            env.check_output_view(
                ut_check,
                "M-REPLAY-BACKPRESSURE-HOLD",
                f"replay_{lane_found}",
                exp,
                s,
            )
            handshakes += 1
        else:
            assert lanes == [], f"extra valid after release: {lanes}"
    env.checker.check_value(
        ut_check,
        "M-REPLAY-BACKPRESSURE-HOLD",
        expected={"held_cycles": 1 + extra_hold, "handshakes": 1, "extra_valid": 0},
        actual={"held_cycles": held_cycles, "handshakes": handshakes, "extra_valid": 0},
    )
    fb = replay_ldin(
        env,
        0,
        sched_index=0,
        lq_value=lq,
        rob_value=rob,
        need_rep=0,
        **{"bits_updateAddrValid": 0},
    )
    await env.step({"ldin_0": fb, "rob_ctrl": rob_lo, **ready})
    for _ in range(5):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        if decode(env, s, "replayAllocate")["valid"] == 0:
            break
    assert decode(env, s, "replayAllocate")["valid"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-REPLAY-FEEDBACK-RELEASE")
@pytest.mark.asyncio
async def test_random_replay_feedback_release(env, ut_check, request):
    """Random item count, identities and feedback order; no early release, reuse once."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    rob_lo = _rob(env, head=0, pending=0xFF)
    ready = _ready_all(env, 1)
    n = rng.randint(2, 3)
    lqs = rng.sample(range(1, 120), n)
    robs = rng.sample(range(1, 250), n)
    alloc_updates = {
        f"lrqAlloc_{lane}": replay_alloc(
            env, lane, lq_value=lqs[lane], rob_value=robs[lane]
        )
        for lane in range(n)
    }
    await env.step({**alloc_updates, "rob_ctrl": rob_lo})
    ldins = []
    ldin_updates = {"rob_ctrl": rob_lo, **ready}
    for lane in range(n):
        ldin = _random_replay_ldin(
            env, lane, rng, sched_index=lane, lq_value=lqs[lane], rob_value=robs[lane]
        )
        ldins.append(ldin)
        ldin_updates[f"ldin_{lane}"] = ldin
    print(f"replay_fb n={n} lqs={lqs} robs={robs}")
    await env.step(ldin_updates)
    seen = set()
    for _ in range(12):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"] != 1:
                continue
            item = r["bits_uop_lqIdx_value"]
            assert item in lqs and item not in seen
            seen.add(item)
            slot = lqs.index(item)
            env.check_output_view(
                ut_check,
                "M-REPLAY-NO-EARLY-RELEASE",
                f"replay_{lane}",
                expected_replay_view(ldins[slot], slot=slot),
                s,
            )
        if len(seen) == n:
            break
    assert seen == set(lqs), f"missing replay outputs: {seen}"
    returned_seen = 0
    extra_outputs = 0
    alloc_level = 1
    for _ in range(5):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        returned_seen = max(
            returned_seen, decode(env, s, "lrqCreditUpdate")["returned"]
        )
        alloc_level = decode(env, s, "replayAllocate")["valid"]
        for lane in range(3):
            extra_outputs += decode(env, s, f"replay_{lane}")["valid"]
    env.checker.check_value(
        ut_check,
        "M-REPLAY-NO-EARLY-RELEASE",
        expected={"returned": 0, "alloc": 1, "extra_outputs": 0},
        actual={
            "returned": returned_seen,
            "alloc": alloc_level,
            "extra_outputs": extra_outputs,
        },
    )
    assert returned_seen == 0 and alloc_level == 1 and extra_outputs == 0
    bad_slot = rng.randrange(0, n)
    wrong_sched = (bad_slot + rng.randint(1, 35)) % 36
    bad_fb = replay_ldin(
        env,
        0,
        sched_index=wrong_sched,
        lq_value=lqs[bad_slot],
        rob_value=robs[bad_slot],
        need_rep=0,
        **{"bits_updateAddrValid": 0},
    )
    await env.step({"ldin_0": bad_fb, "rob_ctrl": rob_lo, **ready})
    s = await env.step({"rob_ctrl": rob_lo, **ready})
    assert decode(env, s, "lrqCreditUpdate")["returned"] == 0
    assert decode(env, s, "replayAllocate")["valid"] == 1
    order = list(range(n))
    rng.shuffle(order)
    for slot in order:
        fb = replay_ldin(
            env,
            0,
            sched_index=slot,
            lq_value=lqs[slot],
            rob_value=robs[slot],
            need_rep=0,
            **{"bits_updateAddrValid": 0},
        )
        await env.step({"ldin_0": fb, "rob_ctrl": rob_lo, **ready})
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        cr = decode(env, s, "lrqCreditUpdate")
        env.checker.check_value(
            ut_check,
            "M-REPLAY-RELEASE-ONCE",
            expected={"returned": 1},
            actual={"returned": cr["returned"]},
        )
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        assert decode(env, s, "lrqCreditUpdate")["returned"] == 0
    for _ in range(6):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        if decode(env, s, "replayAllocate")["valid"] == 0:
            break
    assert decode(env, s, "replayAllocate")["valid"] == 0
    lq_new = rng.randint(1, 120)
    rob_new = rng.randint(1, 250)
    s = await env.step(
        {
            "lrqAlloc_0": replay_alloc(env, 0, lq_value=lq_new, rob_value=rob_new),
            "rob_ctrl": rob_lo,
        }
    )
    new_idx = decode(env, s, "lrqAllocIndex_0")["index"]
    l2 = _random_replay_ldin(
        env, 0, rng, sched_index=new_idx, lq_value=lq_new, rob_value=rob_new
    )
    await env.step({"ldin_0": l2, "rob_ctrl": rob_lo, **ready})
    reuse_seen = False
    for _ in range(12):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"] != 1:
                continue
            env.check_output_view(
                ut_check,
                "M-REPLAY-RELEASE-ONCE",
                f"replay_{lane}",
                expected_replay_view(l2, slot=new_idx),
                s,
            )
            reuse_seen = True
        if reuse_seen:
            break
    assert reuse_seen, "released capacity was not reusable"
    fb2 = replay_ldin(
        env,
        0,
        sched_index=new_idx,
        lq_value=lq_new,
        rob_value=rob_new,
        need_rep=0,
        **{"bits_updateAddrValid": 0},
    )
    await env.step({"ldin_0": fb2, "rob_ctrl": rob_lo, **ready})
    for _ in range(5):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        if decode(env, s, "replayAllocate")["valid"] == 0:
            break
    assert decode(env, s, "replayAllocate")["valid"] == 0
    for _ in range(4):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            assert decode(env, s, f"replay_{lane}")["valid"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-REPLAY-HINT-WAKEUP")
@pytest.mark.asyncio
async def test_random_replay_hint_wakeup(env, ut_check, request):
    """Random TLB/MSHR ids and unrelated hints; only matching hints wake targets."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    rob_lo = _rob(env, head=0, pending=0xFF)
    ready = _ready_all(env, 1)
    lqs = rng.sample(range(1, 120), 2)
    robs = rng.sample(range(1, 250), 2)
    tlb_id = rng.randrange(0, 16)
    mshr_id = rng.randrange(0, 16)
    unrelated_tlb = (tlb_id + rng.randint(1, 15)) % 16
    unrelated_mshr = (mshr_id + rng.randint(1, 15)) % 16
    await env.step(
        {
            "lrqAlloc_0": replay_alloc(env, 0, lq_value=lqs[0], rob_value=robs[0]),
            "lrqAlloc_1": replay_alloc(env, 1, lq_value=lqs[1], rob_value=robs[1]),
            "rob_ctrl": rob_lo,
            **ready,
        }
    )
    item_a = _random_replay_ldin(
        env,
        0,
        rng,
        sched_index=0,
        lq_value=lqs[0],
        rob_value=robs[0],
        cause=3,
        handled_by_mshr=0,
        mshr_id=0,
        tlb_id=tlb_id,
    )
    item_b = _random_replay_ldin(
        env,
        1,
        rng,
        sched_index=1,
        lq_value=lqs[1],
        rob_value=robs[1],
        cause=6,
        handled_by_mshr=1,
        mshr_id=mshr_id,
    )
    await env.step({"ldin_0": item_a, "ldin_1": item_b, "rob_ctrl": rob_lo, **ready})
    unrelated = {
        "fast_tlb_hint": payload(
            env, "fast_tlb_hint", {"valid": 1, "bits_id": unrelated_tlb}
        ),
        "tlb_hint_resp": payload(
            env,
            "tlb_hint_resp",
            {"valid": 1, "bits_id": unrelated_tlb, "bits_replay_all": 0},
        ),
        "loadWakeup_0": payload(
            env, "loadWakeup_0", {"valid": 1, "bits_mshrId": unrelated_mshr}
        ),
        "l2_hint_0": payload(
            env,
            "l2_hint_0",
            {"valid": 1, "bits_sourceId": unrelated_mshr, "bits_isKeyword": 1},
        ),
        "wakeupToLRQ_0": payload(
            env, "wakeupToLRQ_0", {"valid": 1, "bits_sqIdx_value": rng.randint(0, 63)}
        ),
    }
    unrelated_outputs = 0
    s = None
    for cycle in range(5):
        updates = {"rob_ctrl": rob_lo, **ready}
        if cycle == 0:
            updates.update(unrelated)
        s = await env.step(updates)
        for lane in range(3):
            unrelated_outputs += decode(env, s, f"replay_{lane}")["valid"]
    assert unrelated_outputs == 0, "unrelated hints woke a replay item"
    print(
        f"replay_hint lqs={lqs} robs={robs} tlb_id={tlb_id} mshr_id={mshr_id} "
        f"unrelated_tlb={unrelated_tlb} unrelated_mshr={unrelated_mshr}"
    )
    s = await env.step(
        {
            "rob_ctrl": rob_lo,
            **ready,
            "fast_tlb_hint": payload(env, "fast_tlb_hint", {"valid": 1, "bits_id": tlb_id}),
        }
    )
    a_seen = False
    for cycle in range(7):
        if cycle > 0:
            s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"] != 1:
                continue
            assert r["bits_uop_lqIdx_value"] == lqs[0], f"wrong item woken: {r}"
            env.check_output_view(
                ut_check,
                "M-REPLAY-HINT-EFFECT",
                f"replay_{lane}",
                expected_replay_view(item_a, slot=0),
                s,
            )
            a_seen = True
        if a_seen:
            break
    assert a_seen, "matching fast_tlb_hint did not wake item A"
    premature_b = 0
    for _ in range(3):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            if decode(env, s, f"replay_{lane}")["valid"]:
                premature_b += 1
    assert premature_b == 0, "item B woke before matching loadWakeup"
    s = await env.step(
        {
            "rob_ctrl": rob_lo,
            **ready,
            "loadWakeup_0": payload(
                env, "loadWakeup_0", {"valid": 1, "bits_mshrId": mshr_id}
            ),
        }
    )
    b_seen = False
    for cycle in range(7):
        if cycle > 0:
            s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            r = decode(env, s, f"replay_{lane}")
            if r["valid"] != 1:
                continue
            assert r["bits_uop_lqIdx_value"] == lqs[1], f"wrong item woken: {r}"
            env.check_output_view(
                ut_check,
                "M-REPLAY-HINT-EFFECT",
                f"replay_{lane}",
                expected_replay_view(item_b, slot=1),
                s,
            )
            b_seen = True
        if b_seen:
            break
    assert b_seen, "matching loadWakeup did not wake item B"
    env.checker.check_value(
        ut_check,
        "M-REPLAY-HINT-EFFECT",
        expected={"unrelated_outputs": 0, "premature_b": 0, "a_woken": 1, "b_woken": 1},
        actual={
            "unrelated_outputs": unrelated_outputs,
            "premature_b": premature_b,
            "a_woken": int(a_seen),
            "b_woken": int(b_seen),
        },
    )
    fb_updates = {"rob_ctrl": rob_lo, **ready}
    for lane in range(2):
        fb_updates[f"ldin_{lane}"] = replay_ldin(
            env,
            lane,
            sched_index=lane,
            lq_value=lqs[lane],
            rob_value=robs[lane],
            need_rep=0,
            **{"bits_updateAddrValid": 0},
        )
    await env.step(fb_updates)
    for _ in range(6):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        if decode(env, s, "replayAllocate")["valid"] == 0:
            break
    assert decode(env, s, "replayAllocate")["valid"] == 0
    for _ in range(4):
        s = await env.step({"rob_ctrl": rob_lo, **ready})
        for lane in range(3):
            assert decode(env, s, f"replay_{lane}")["valid"] == 0


@pytest.mark.random
@pytest.mark.scenario("S-UNCACHE-REQ-RESP")
@pytest.mark.asyncio
async def test_random_uncache_req_resp(env, ut_check, request):
    """Random MMIO/NC request fields, ready stall, response data/error and bypass."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    rob = _rob(env, head=0, pending=0xFF)
    uready = _uready(env, 1)
    uready0 = _uready(env, 0)
    await env.step({**uready, "rob_ctrl": rob})
    print(f"uncache_req_resp seed={seed}")
    for trial in range(2):
        mmio = 1 if trial == 0 else 0
        nc = 0 if trial == 0 else 1
        lq = rng.randint(1, 100)
        robv = rng.randint(1, 250)
        paddr = rng.randrange(0x100, 0x10000) * 0x40
        vaddr = paddr + rng.randrange(0, 0x40)
        ldin = uncache_ldin(
            env,
            0,
            lq_value=lq,
            rob_value=robv,
            paddr=paddr,
            vaddr=vaddr,
            fullva=vaddr,
            nc=nc,
            mmio=mmio,
            mask=0x0F,
            **{
                "bits_memBackTypeMM": 1 if mmio else 0,
                "bits_uop_ftqPtr_value": rng.randint(0, 63),
                "bits_uop_ftqOffset": rng.randint(0, 31),
                "bits_uop_isRVC": rng.randint(0, 1),
            },
        )
        await env.step({"ldin_0": ldin, **uready0, "rob_ctrl": rob})
        stall_req = None
        stall_snap = None
        for _ in range(8):
            stall_snap = await env.step({**uready0, "rob_ctrl": rob})
            u = decode(env, stall_snap, "uncache_req")
            if u["valid"] == 1:
                stall_req = dict(u)
                break
        assert stall_req is not None, "uncache request valid missing under ready=0"
        hold_cycles = rng.randint(1, 3)
        for _ in range(hold_cycles):
            hold_snap = await env.step({**uready0, "rob_ctrl": rob})
            assert decode(env, hold_snap, "uncache_req") == stall_req, (
                "uncache_req payload changed while ready=0"
            )
        req = None
        for _ in range(3):
            s = await env.step({**uready, "rob_ctrl": rob})
            u = decode(env, s, "uncache_req")
            if u["valid"] == 1:
                assert u == stall_req
                req = u
                break
        assert req is not None, "uncache request handshake missing after ready=1"
        exp = expected_uncache_req(ldin, slot_id=req["bits_id"])
        exp_wo_id = {k: v for k, v in exp.items() if k != "bits_id"}
        env.checker.check_value(
            ut_check,
            "M-UNCACHE-REQ-FIELDS",
            expected=exp_wo_id,
            actual={k: req[k] for k in exp_wo_id},
        )
        sid = rng.randint(1, 15)
        data = rng.getrandbits(64)
        error = rng.randint(0, 1)
        nderr = rng.randint(0, 1)
        print(
            f"uncache_req_resp trial={trial} mmio={mmio} nc={nc} lq={lq} rob={robv} "
            f"paddr={paddr:#x} req_id={req['bits_id']} sid={sid} "
            f"data={data:#x} error={error} nderr={nderr} hold={hold_cycles}"
        )
        await env.step(
            {"uncache_idResp": _id_resp(env, mid=req["bits_id"], sid=sid), **uready, "rob_ctrl": rob}
        )
        await env.step(
            {"uncache_resp": _resp(env, sid=sid, data=data, error=error, nderr=nderr), **uready, "rob_ctrl": rob}
        )
        for _ in range(6):
            s = await env.step({**uready, "rob_ctrl": rob})
        await env.step(
            {"bypass_req_0": _bypass(env, 0, lq=lq, nc=nc, mmio=mmio), **uready, "rob_ctrl": rob}
        )
        s1 = await env.step({**uready, "rob_ctrl": rob})
        s2 = await env.step({**uready, "rob_ctrl": rob})
        env.check_output_view(
            ut_check, "M-UNCACHE-RESP-MATCH", "bypass_s1_0", expected_bypass_s1(paddr), s1
        )
        env.check_output_view(
            ut_check,
            "M-UNCACHE-RESP-MATCH",
            "bypass_s2_0",
            expected_bypass_s2(data, derr=error, nderr=nderr),
            s2,
        )
    extra_req = extra_s1 = extra_s2 = 0
    for _ in range(4):
        s = await env.step({**uready, "rob_ctrl": rob})
        extra_req += decode(env, s, "uncache_req")["valid"]
        for lane in range(3):
            extra_s1 += decode(env, s, f"bypass_s1_{lane}")["valid"]
            extra_s2 += decode(env, s, f"bypass_s2_{lane}")["valid"]
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-RESP-MATCH",
        expected={"extra_req": 0, "extra_s1": 0, "extra_s2": 0},
        actual={"extra_req": extra_req, "extra_s1": extra_s1, "extra_s2": extra_s2},
    )


@pytest.mark.random
@pytest.mark.scenario("S-UNCACHE-ERROR")
@pytest.mark.asyncio
async def test_random_uncache_error(env, ut_check, request):
    """Random error/nderr pairs on two identities, checking exceptionInfo and bypass s2."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    rob = _rob(env, head=0, pending=0xFF)
    uready = _uready(env, 1)
    await env.step({**uready, "rob_ctrl": rob})
    pairs = [(1, 0), (0, 1), (1, 1)]
    chosen = rng.sample(pairs, 2)
    ldins = []
    for i in range(2):
        ldin = uncache_ldin(
            env,
            0,
            lq_value=rng.randint(1, 100),
            rob_value=rng.randint(1, 250),
            paddr=rng.randrange(0x100, 0x10000) * 0x40,
            nc=1,
            mmio=0,
            mask=0x0F,
            **{
                "bits_uop_ftqPtr_value": rng.randint(0, 63),
                "bits_uop_ftqOffset": rng.randint(0, 31),
                "bits_uop_isRVC": rng.randint(0, 1),
            },
        )
        ldins.append(ldin)
        await env.step({"ldin_0": ldin, **uready, "rob_ctrl": rob})
    reqs = []
    for _ in range(10):
        if len(reqs) >= 2:
            break
        s = await env.step({**uready, "rob_ctrl": rob})
        u = decode(env, s, "uncache_req")
        if u["valid"] == 1:
            reqs.append(u)
    assert len(reqs) == 2, f"expected two requests, got {len(reqs)}"
    req_by_addr = {u["bits_addr"]: u for u in reqs}
    data = [rng.getrandbits(64) for _ in range(2)]
    sids = rng.sample(range(1, 16), 2)
    for i in range(2):
        req = req_by_addr[int(ldins[i]["bits_paddr"])]
        await env.step(
            {"uncache_idResp": _id_resp(env, mid=req["bits_id"], sid=sids[i]), **uready, "rob_ctrl": rob}
        )
        error, nderr = chosen[i]
        await env.step(
            {
                "uncache_resp": _resp(env, sid=sids[i], data=data[i], error=error, nderr=nderr),
                **uready,
                "rob_ctrl": rob,
            }
        )
    for _ in range(6):
        s = await env.step({**uready, "rob_ctrl": rob})
    print(
        f"uncache_error pairs={chosen} lqs={[l['bits_uop_lqIdx_value'] for l in ldins]} "
        f"paddrs={[int(l['bits_paddr']) for l in ldins]} data={[hex(d) for d in data]}"
    )
    for i in range(2):
        li = ldins[i]
        error, nderr = chosen[i]
        await env.step(
            {"bypass_req_0": _bypass(env, 0, lq=li["bits_uop_lqIdx_value"], nc=1), **uready, "rob_ctrl": rob}
        )
        s1 = await env.step({**uready, "rob_ctrl": rob})
        env.check_output_view(
            ut_check,
            "M-UNCACHE-EXCEPTION",
            "exceptionInfo",
            expected_exception_info(li, derr=error, nderr=nderr),
            s1,
        )
        s2 = await env.step({**uready, "rob_ctrl": rob})
        env.check_output_view(
            ut_check,
            "M-UNCACHE-ERROR-HOLD",
            "bypass_s2_0",
            expected_bypass_s2(data[i], derr=error, nderr=nderr),
            s2,
        )
        after = await env.step({**uready, "rob_ctrl": rob})
        assert decode(env, after, "exceptionInfo")["valid"] == 0
        for _ in range(2):
            await env.step({**uready, "rob_ctrl": rob})
    extra_exc = extra_s1 = extra_s2 = extra_req = 0
    for _ in range(4):
        s = await env.step({**uready, "rob_ctrl": rob})
        extra_exc += decode(env, s, "exceptionInfo")["valid"]
        extra_req += decode(env, s, "uncache_req")["valid"]
        for lane in range(3):
            extra_s1 += decode(env, s, f"bypass_s1_{lane}")["valid"]
            extra_s2 += decode(env, s, f"bypass_s2_{lane}")["valid"]
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-ERROR-HOLD",
        expected={"extra_exc": 0, "extra_s1": 0, "extra_s2": 0, "extra_req": 0},
        actual={"extra_exc": extra_exc, "extra_s1": extra_s1, "extra_s2": extra_s2, "extra_req": extra_req},
    )
    assert extra_exc == extra_s1 == extra_s2 == extra_req == 0


@pytest.mark.random
@pytest.mark.scenario("S-UNCACHE-BYPASS")
@pytest.mark.asyncio
async def test_random_uncache_bypass(env, ut_check, request):
    """Random match/mismatch combinations across three bypass lanes and three entries."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    rob = _rob(env, head=0, pending=0xFF)
    uready = _uready(env, 1)
    await env.step({**uready, "rob_ctrl": rob})
    lqs = rng.sample(range(1, 100), 3)
    base = rng.randrange(0x100, 0x10000) * 0x40
    paddrs = [base + i * 0x40 for i in range(3)]
    ldins = []
    for i in range(3):
        ldin = uncache_ldin(
            env,
            0,
            lq_value=lqs[i],
            rob_value=rng.randint(1, 250),
            paddr=paddrs[i],
            nc=1,
            mmio=0,
            mask=0x0F,
            **{
                "bits_uop_ftqPtr_value": rng.randint(0, 63),
                "bits_uop_ftqOffset": rng.randint(0, 31),
                "bits_uop_isRVC": rng.randint(0, 1),
            },
        )
        ldins.append(ldin)
        await env.step({"ldin_0": ldin, **uready, "rob_ctrl": rob})
    reqs = []
    for _ in range(12):
        if len(reqs) >= 3:
            break
        s = await env.step({**uready, "rob_ctrl": rob})
        u = decode(env, s, "uncache_req")
        if u["valid"] == 1:
            reqs.append(u)
    assert len(reqs) == 3, f"expected three requests, got {len(reqs)}"
    req_by_addr = {u["bits_addr"]: u for u in reqs}
    data = [rng.getrandbits(64) for _ in range(3)]
    errors = [(rng.randint(0, 1), rng.randint(0, 1)) for _ in range(3)]
    sids = rng.sample(range(1, 16), 3)
    for i in range(3):
        req = req_by_addr[paddrs[i]]
        await env.step(
            {"uncache_idResp": _id_resp(env, mid=req["bits_id"], sid=sids[i]), **uready, "rob_ctrl": rob}
        )
        error, nderr = errors[i]
        await env.step(
            {"uncache_resp": _resp(env, sid=sids[i], data=data[i], error=error, nderr=nderr), **uready, "rob_ctrl": rob}
        )
    for _ in range(6):
        s = await env.step({**uready, "rob_ctrl": rob})
    assign = {}
    used = set()
    assign[0] = rng.randrange(3)
    used.add(assign[0])
    for lane in (1, 2):
        available = [e for e in range(3) if e not in used]
        if available and rng.random() < 0.6:
            e = rng.choice(available)
            assign[lane] = e
            used.add(e)
        else:
            assign[lane] = None
    bypass_updates = {}
    for lane in range(3):
        entry = assign[lane]
        if entry is not None:
            bypass_updates[f"bypass_req_{lane}"] = _bypass(env, lane, lq=lqs[entry], nc=1)
        elif rng.random() < 0.5:
            wrong_lq = max(lqs) + 1 + rng.randint(0, 10)
            bypass_updates[f"bypass_req_{lane}"] = _bypass(env, lane, lq=wrong_lq, nc=1)
        else:
            bypass_updates[f"bypass_req_{lane}"] = _bypass(
                env, lane, lq=rng.choice(lqs), mmio=1
            )
    print(
        f"uncache_bypass lqs={lqs} paddrs={[hex(p) for p in paddrs]} "
        f"assign={assign} data={[hex(d) for d in data]} errors={errors}"
    )
    await env.step({**bypass_updates, **uready, "rob_ctrl": rob})
    s1 = await env.step({**uready, "rob_ctrl": rob})
    exp_s1 = {}
    act_s1 = {}
    for lane in range(3):
        b = decode(env, s1, f"bypass_s1_{lane}")
        entry = assign[lane]
        exp_s1[f"s1_{lane}_valid"] = 1 if entry is not None else 0
        act_s1[f"s1_{lane}_valid"] = b["valid"]
        if entry is not None:
            exp_s1[f"s1_{lane}_paddr"] = paddrs[entry]
            act_s1[f"s1_{lane}_paddr"] = b["bits_paddr"]
            env.check_output_view(
                ut_check,
                "M-UNCACHE-BYPASS-MATCH",
                f"bypass_s1_{lane}",
                expected_bypass_s1(paddrs[entry]),
                s1,
            )
    env.checker.check_value(
        ut_check, "M-UNCACHE-BYPASS-ISOLATION", expected=exp_s1, actual=act_s1
    )
    s2 = await env.step({**uready, "rob_ctrl": rob})
    exp_s2 = {}
    act_s2 = {}
    for lane in range(3):
        b = decode(env, s2, f"bypass_s2_{lane}")
        entry = assign[lane]
        exp_s2[f"s2_{lane}_valid"] = 1 if entry is not None else 0
        act_s2[f"s2_{lane}_valid"] = b["valid"]
        if entry is not None:
            error, nderr = errors[entry]
            exp_s2[f"s2_{lane}_data"] = data[entry] | (data[entry] << 64)
            exp_s2[f"s2_{lane}_derr"] = error
            exp_s2[f"s2_{lane}_nderr"] = nderr
            act_s2[f"s2_{lane}_data"] = b["bits_data"]
            act_s2[f"s2_{lane}_derr"] = b["bits_derr"]
            act_s2[f"s2_{lane}_nderr"] = b["bits_nderr"]
            env.check_output_view(
                ut_check,
                "M-UNCACHE-BYPASS-MATCH",
                f"bypass_s2_{lane}",
                expected_bypass_s2(data[entry], derr=error, nderr=nderr),
                s2,
            )
    env.checker.check_value(
        ut_check, "M-UNCACHE-BYPASS-ISOLATION", expected=exp_s2, actual=act_s2
    )
    extra = 0
    for _ in range(3):
        s = await env.step({**uready, "rob_ctrl": rob})
        for lane in range(3):
            extra += decode(env, s, f"bypass_s1_{lane}")["valid"]
            extra += decode(env, s, f"bypass_s2_{lane}")["valid"]
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-BYPASS-ISOLATION",
        expected={"extra_bypass_valid": 0},
        actual={"extra_bypass_valid": extra},
    )
    assert extra == 0


@pytest.mark.random
@pytest.mark.scenario("S-UNCACHE-LATE-ORDER")
@pytest.mark.asyncio
async def test_random_uncache_late_order(env, ut_check, request):
    """Random response permutation, sid values, delays and error bits match by id."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    rob = _rob(env, head=0, pending=0xFF)
    uready = _uready(env, 1)
    await env.step({**uready, "rob_ctrl": rob})
    lqs = rng.sample(range(1, 100), 3)
    base = rng.randrange(0x100, 0x10000) * 0x40
    paddrs = [base + i * 0x40 for i in range(3)]
    ldins = []
    for i in range(3):
        ldin = uncache_ldin(
            env,
            0,
            lq_value=lqs[i],
            rob_value=rng.randint(1, 250),
            paddr=paddrs[i],
            nc=1,
            mmio=0,
            mask=0x0F,
            **{
                "bits_uop_ftqPtr_value": rng.randint(0, 63),
                "bits_uop_ftqOffset": rng.randint(0, 31),
                "bits_uop_isRVC": rng.randint(0, 1),
            },
        )
        ldins.append(ldin)
        await env.step({"ldin_0": ldin, **uready, "rob_ctrl": rob})
    reqs = []
    for _ in range(12):
        if len(reqs) >= 3:
            break
        s = await env.step({**uready, "rob_ctrl": rob})
        u = decode(env, s, "uncache_req")
        if u["valid"] == 1:
            reqs.append(u)
    assert len(reqs) == 3, f"expected three requests, got {len(reqs)}"
    req_by_addr = {u["bits_addr"]: u for u in reqs}
    order = list(range(3))
    rng.shuffle(order)
    sids = rng.sample(range(1, 16), 3)
    data = [rng.getrandbits(64) for _ in range(3)]
    errors = [(rng.randint(0, 1), rng.randint(0, 1)) for _ in range(3)]
    delays = [rng.randint(0, 2) for _ in range(3)]
    print(
        f"uncache_late order={order} sids={sids} delays={delays} "
        f"paddrs={[hex(p) for p in paddrs]} data={[hex(d) for d in data]} errors={errors}"
    )
    for step_idx, idx in enumerate(order):
        req = req_by_addr[paddrs[idx]]
        await env.step(
            {"uncache_idResp": _id_resp(env, mid=req["bits_id"], sid=sids[step_idx]), **uready, "rob_ctrl": rob}
        )
        for _ in range(delays[step_idx]):
            ws = await env.step({**uready, "rob_ctrl": rob})
            assert decode(env, ws, "uncache_req")["valid"] == 0
            for lane in range(3):
                assert decode(env, ws, f"bypass_s1_{lane}")["valid"] == 0
                assert decode(env, ws, f"bypass_s2_{lane}")["valid"] == 0
        error, nderr = errors[idx]
        await env.step(
            {
                "uncache_resp": _resp(
                    env, sid=sids[step_idx], data=data[idx], error=error, nderr=nderr
                ),
                **uready,
                "rob_ctrl": rob,
            }
        )
        for _ in range(6):
            s = await env.step({**uready, "rob_ctrl": rob})
        await env.step(
            {"bypass_req_0": _bypass(env, 0, lq=lqs[idx], nc=1), **uready, "rob_ctrl": rob}
        )
        s1 = await env.step({**uready, "rob_ctrl": rob})
        s2 = await env.step({**uready, "rob_ctrl": rob})
        env.check_output_view(
            ut_check,
            "M-UNCACHE-OOO-RESP",
            "bypass_s1_0",
            expected_bypass_s1(paddrs[idx]),
            s1,
        )
        env.check_output_view(
            ut_check,
            "M-UNCACHE-OOO-RESP",
            "bypass_s2_0",
            expected_bypass_s2(data[idx], derr=error, nderr=nderr),
            s2,
        )
    extra_req = extra_s1 = extra_s2 = 0
    for _ in range(5):
        s = await env.step({**uready, "rob_ctrl": rob})
        extra_req += decode(env, s, "uncache_req")["valid"]
        for lane in range(3):
            extra_s1 += decode(env, s, f"bypass_s1_{lane}")["valid"]
            extra_s2 += decode(env, s, f"bypass_s2_{lane}")["valid"]
    env.checker.check_value(
        ut_check,
        "M-UNCACHE-OOO-RESP",
        expected={"matched": 3, "extra_req": 0, "extra_s1": 0, "extra_s2": 0},
        actual={"matched": 3, "extra_req": extra_req, "extra_s1": extra_s1, "extra_s2": extra_s2},
    )


@pytest.mark.random
@pytest.mark.scenario("S-CR-RESET-IDLE")
@pytest.mark.asyncio
async def test_random_cr_reset_idle(env, ut_check, request):
    """Random idle reset pulse length and release phase, then a fresh completion."""
    seed = _seed(request)
    rng = Random(seed)
    hold = rng.randint(1, 5)
    settle = rng.randint(1, 4)
    await env.reset(hold_cycles=hold, settle_cycles=settle)
    idle = decode(env, env.last_snapshot, "lqDeq")
    assert idle == {"bits": 0, "valid": 0}, f"unexpected lqDeq after reset: {idle}"
    ptr = decode(env, env.last_snapshot, "lqDeqPtr")
    assert ptr == {"flag": 0, "value": 0}, f"unexpected lqDeqPtr after reset: {ptr}"
    rob = rng.randint(0, 255)
    print(f"cr_reset_idle hold={hold} settle={settle} fresh_rob={rob}")
    await env.step({"enq_req_0": enq_req(env, 0, bits_robIdx_value=rob)})
    await env.step({"ldin_0": ldin_commit(env, 0)})
    await check_cr_new_completion(env, ut_check, "M-CR-RESET-IDLE-NEW", cycles=10)
    env.sample_coverage("clock_reset", {"reset_scenario": "idle_new"})


@pytest.mark.random
@pytest.mark.scenario("S-CR-RESET-INFLIGHT")
@pytest.mark.asyncio
async def test_random_cr_reset_inflight(env, ut_check, request):
    """Random in-flight pre-state and reset timing, then a fresh identity completion."""
    seed = _seed(request)
    rng = Random(seed)
    await env.reset()
    variant = rng.randint(0, 1)
    rob_old = rng.randint(0, 255)
    if variant == 0:
        await env.step({"enq_req_0": enq_req(env, 0, bits_robIdx_value=rob_old)})
        for _ in range(rng.randint(0, 2)):
            await env.step({})
    else:
        await env.step({"enq_req_0": enq_req(env, 0, bits_robIdx_value=rob_old)})
        await env.step({"ldin_0": ldin_commit(env, 0)})
        for _ in range(3):
            await env.step({})
        await env.step(
            {
                "enq_req_0": enq_req(
                    env,
                    0,
                    bits_lqIdx_value=1,
                    bits_robIdx_value=rng.randint(0, 255),
                )
            }
        )
        for _ in range(rng.randint(0, 2)):
            await env.step({})
    hold = rng.randint(1, 5)
    settle = rng.randint(1, 4)
    print(f"cr_reset_inflight variant={variant} hold={hold} settle={settle}")
    await env.reset(hold_cycles=hold, settle_cycles=settle)
    assert decode(env, env.last_snapshot, "lqDeq")["valid"] == 0
    assert decode(env, env.last_snapshot, "lqDeqPtr") == {"flag": 0, "value": 0}
    rob_new = rng.randint(0, 255)
    await env.step({"enq_req_0": enq_req(env, 0, bits_robIdx_value=rob_new)})
    await env.step({"ldin_0": ldin_commit(env, 0)})
    await check_cr_new_completion(env, ut_check, "M-CR-RESET-INFLIGHT-NEW", cycles=10)
    env.sample_coverage("clock_reset", {"reset_scenario": "inflight_new"})


@pytest.mark.random
@pytest.mark.scenario("S-TOP-SHARED-LDIN")
@pytest.mark.asyncio
async def test_random_top_shared_ldin(env, ut_check, request):
    """Random shared-ldin payloads and cause_0 routing across VLQ/Replay/Uncache."""
    seed = _seed(request)
    rng = Random(seed)
    print(f"top_shared seed={seed}")
    for cause0 in (0, 1):
        await env.reset()
        rob = _rob(env, head=0, pending=0xFF)
        ready = _ready_all(env, 1)
        uready = _uready(env, 1)
        lq = rng.randint(1, 60)
        robv = rng.randint(1, 200)
        paddr = rng.randrange(0x100, 0x10000) * 0x40
        vaddr = paddr + rng.randrange(0, 0x40)
        vlq_rob = rng.randint(0, 255)
        await env.step(
            {
                "enq_req_0": enq_req(env, 0, bits_lqIdx_value=0, bits_robIdx_value=vlq_rob),
                "lrqAlloc_0": replay_alloc(env, 0, lq_value=lq, rob_value=robv),
                "rob_ctrl": rob,
                **ready,
                **uready,
            }
        )
        if cause0 == 1:
            ldin0 = _random_replay_ldin(
                env,
                0,
                rng,
                sched_index=0,
                lq_value=lq,
                rob_value=robv,
                cause=0,
                handled_by_mshr=0,
                mshr_id=0,
                nc=0,
                mmio=1,
                paddr=paddr,
                vaddr=vaddr,
                need_rep=1,
            )
        else:
            ldin0 = _random_replay_ldin(
                env,
                0,
                rng,
                sched_index=0,
                lq_value=lq,
                rob_value=robv,
                cause=5,
                handled_by_mshr=1,
                mshr_id=rng.randrange(0, 16),
                nc=rng.randint(0, 1),
                mmio=0,
                paddr=paddr,
                vaddr=vaddr,
                need_rep=1,
            )
        ldin1 = replay_ldin(
            env,
            1,
            sched_index=63,
            lq_value=0,
            rob_value=vlq_rob,
            need_rep=0,
            cause=None,
            vaddr=0x100,
            mask=0x0F,
            fu_op=0,
            handled_by_mshr=0,
            **{
                "bits_paddr": 0x100,
                "bits_fullva": 0x100,
                "bits_updateAddrValid": 1,
                "bits_uop_ftqPtr_value": rng.randint(0, 63),
                "bits_uop_ftqOffset": rng.randint(0, 31),
                "bits_uop_lqIdx_value": 0,
                "bits_uop_robIdx_value": vlq_rob,
            },
        )
        print(
            f"top_shared cause0={cause0} lq={lq} rob={robv} paddr={paddr:#x} "
            f"vaddr={vaddr:#x} vlq_rob={vlq_rob}"
        )
        await env.step(
            {"ldin_0": ldin0, "ldin_1": ldin1, "rob_ctrl": rob, **ready, **uready}
        )
        vlq_bits = 0
        vlq_beats = 0
        vlq_ptr = 0
        req_beats = []
        replay_outputs = 0
        replay_before_req = 0
        for _ in range(12):
            s = await env.step({"rob_ctrl": rob, **ready, **uready})
            lqo = decode(env, s, "lqDeq")
            ptr = decode(env, s, "lqDeqPtr")
            if lqo["valid"] == 1:
                vlq_bits += lqo["bits"]
                vlq_beats += 1
                env.check_output_view(
                    ut_check, "M-TOP-LDIN-DIST", "lqDeq", {"bits": 1, "valid": 1}, s
                )
                env.check_output_view(
                    ut_check, "M-TOP-LDIN-DIST", "lqDeqPtr", {"flag": 0, "value": 1}, s
                )
            vlq_ptr = ptr["value"]
            u = decode(env, s, "uncache_req")
            if u["valid"] == 1:
                req_beats.append(u)
            for lane in range(3):
                r = decode(env, s, f"replay_{lane}")
                if r["valid"] == 1:
                    if cause0 == 1 and not req_beats:
                        replay_before_req += 1
                    env.check_output_view(
                        ut_check,
                        "M-TOP-LDIN-DIST",
                        f"replay_{lane}",
                        expected_replay_view(ldin0, slot=0),
                        s,
                    )
                    replay_outputs += 1
            if vlq_bits >= 1 and (
                (cause0 == 0 and replay_outputs >= 1)
                or (cause0 == 1 and len(req_beats) >= 1)
            ):
                break
        assert vlq_bits == 1 and vlq_beats == 1, (
            f"VLQ completion mismatch bits={vlq_bits} beats={vlq_beats}"
        )
        assert vlq_ptr == 1, f"VLQ ptr mismatch value={vlq_ptr}"
        data = rng.getrandbits(64)
        if cause0 == 1:
            assert replay_outputs == 0 and replay_before_req == 0, (
                "cause0 replay output appeared before Uncache wakeup"
            )
            assert len(req_beats) == 1, f"expected one request, got {len(req_beats)}"
            u0 = req_beats[0]
            exp_req = expected_uncache_req(ldin0, slot_id=u0["bits_id"])
            exp_wo_id = {k: v for k, v in exp_req.items() if k != "bits_id"}
            env.checker.check_value(
                ut_check,
                "M-TOP-LDIN-FILTER",
                expected=exp_wo_id,
                actual={k: u0[k] for k in exp_wo_id},
            )
            sid = rng.randint(1, 15)
            await env.step(
                {"uncache_idResp": _id_resp(env, mid=u0["bits_id"], sid=sid), "rob_ctrl": rob, **ready, **uready}
            )
            await env.step(
                {"uncache_resp": _resp(env, sid=sid, data=data), "rob_ctrl": rob, **ready, **uready}
            )
            for _ in range(10):
                s = await env.step({"rob_ctrl": rob, **ready, **uready})
                for lane in range(3):
                    r = decode(env, s, f"replay_{lane}")
                    if r["valid"] == 1:
                        env.check_output_view(
                            ut_check,
                            "M-TOP-LDIN-DIST",
                            f"replay_{lane}",
                            expected_replay_view(ldin0, slot=0),
                            s,
                        )
                        replay_outputs += 1
                if replay_outputs >= 1:
                    break
            assert replay_outputs == 1, "cause0 replay output missing after wakeup"
            await env.step(
                {"bypass_req_0": _bypass(env, 0, lq=lq, mmio=1), "rob_ctrl": rob, **ready, **uready}
            )
            bs1 = await env.step({"rob_ctrl": rob, **ready, **uready})
            bs2 = await env.step({"rob_ctrl": rob, **ready, **uready})
            b1 = decode(env, bs1, "bypass_s1_0")
            b2 = decode(env, bs2, "bypass_s2_0")
            env.checker.check_value(
                ut_check,
                "M-TOP-LDIN-FILTER",
                expected={
                    "uncache_req_count": 1,
                    "extra_req": 0,
                    "bypass_s1_valid": 1,
                    "bypass_s1_paddr": paddr,
                    "bypass_s2_valid": 1,
                    "bypass_s2_data": data | (data << 64),
                    "bypass_s2_derr": 0,
                    "bypass_s2_nderr": 0,
                },
                actual={
                    "uncache_req_count": len(req_beats),
                    "extra_req": 0,
                    "bypass_s1_valid": b1["valid"],
                    "bypass_s1_paddr": b1["bits_paddr"],
                    "bypass_s2_valid": b2["valid"],
                    "bypass_s2_data": b2["bits_data"],
                    "bypass_s2_derr": b2["bits_derr"],
                    "bypass_s2_nderr": b2["bits_nderr"],
                },
            )
        else:
            assert len(req_beats) == 0, "cause_0=0 ldin incorrectly entered Uncache"
            assert replay_outputs == 1, "cause_0=0 ldin did not reach Replay directly"
            env.checker.check_value(
                ut_check,
                "M-TOP-LDIN-FILTER",
                expected={"uncache_req_count": 0, "extra_req": 0},
                actual={"uncache_req_count": len(req_beats), "extra_req": 0},
            )
        fb = replay_ldin(
            env,
            0,
            sched_index=0,
            lq_value=lq,
            rob_value=robv,
            need_rep=0,
            cause=None,
            **{"bits_updateAddrValid": 0},
        )
        await env.step({"ldin_0": fb, "rob_ctrl": rob, **ready, **uready})
        returned = 0
        alloc_end = 1
        for _ in range(6):
            s = await env.step({"rob_ctrl": rob, **ready, **uready})
            returned += decode(env, s, "lrqCreditUpdate")["returned"]
            alloc_end = decode(env, s, "replayAllocate")["valid"]
            if returned >= 1 and alloc_end == 0:
                break
        extra_replay = 0
        extra_req = 0
        for _ in range(4):
            s = await env.step({"rob_ctrl": rob, **ready, **uready})
            for lane in range(3):
                extra_replay += decode(env, s, f"replay_{lane}")["valid"]
            if decode(env, s, "lqDeq")["valid"]:
                extra_replay += 1
            if decode(env, s, "uncache_req")["valid"]:
                extra_req += 1
        assert returned == 1 and alloc_end == 0 and extra_replay == 0 and extra_req == 0
        env.checker.check_value(
            ut_check,
            "M-TOP-LDIN-DIST",
            expected={
                "vlq_bits": 1,
                "vlq_beats": 1,
                "vlq_ptr": 1,
                "replay_outputs": 1,
                "replay_feedback_returned": 1,
                "replay_alloc_end": 0,
                "extra_replay": 0,
            },
            actual={
                "vlq_bits": vlq_bits,
                "vlq_beats": vlq_beats,
                "vlq_ptr": vlq_ptr,
                "replay_outputs": replay_outputs,
                "replay_feedback_returned": returned,
                "replay_alloc_end": alloc_end,
                "extra_replay": extra_replay,
            },
        )
