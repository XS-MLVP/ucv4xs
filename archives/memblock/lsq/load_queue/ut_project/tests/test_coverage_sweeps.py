"""Directed coverage sweeps for LoadQueue line/branch/toggle closure.

Each test drives legal multi-lane / multi-entry transactions into the real
LoadQueue DUT and compares observed outputs against the independent input-side
ledgers/models in ut_project.env.scenario_support.  These tests exist to close
reachable native coverage gaps (lane1/lane2 entry paths, multi-refill paths,
multi-lane uncache sorting and per-entry payload toggles); they do not change
the verification specification or claim coverage of deferred contract gaps.
"""

from __future__ import annotations

import pytest

from ut_project.env.scenario_support import (
    RarLedger,
    decode,
    enq_req,
    expected_bypass_s1,
    expected_bypass_s2,
    expected_mdp_train,
    expected_replay_view,
    expected_rollback,
    expected_uncache_req,
    payload,
    rar_cycle,
    rar_req,
    raw_query,
    raw_wait_pulse,
    raw_valid_fields,
    replay_alloc,
    replay_ldin,
    sq_state,
    store_addr,
    uncache_ldin,
)

MASK48 = (1 << 48) - 1
PAT_A = 0x2AAAAAAAAAAA
PAT_B = (~PAT_A) & MASK48


def _rob_lo(env):
    return payload(env, "rob_ctrl", {"headIsLoad": 0, "pendingPtr_value": 0xFF})


def _ready_all(env, ready=1):
    return {
        f"replay_ready_{lane}": payload(env, f"replay_ready_{lane}", {"ready": ready})
        for lane in range(3)
    }


def _uready(env, ready=1):
    return {"uncache_req_ready": payload(env, "uncache_req_ready", {"ready": ready})}


def _id_resp(env, *, mid, sid):
    return payload(env, "uncache_idResp", {"valid": 1, "bits_mid": mid, "bits_sid": sid})


def _resp(env, *, sid, data, error=0, nderr=0):
    return payload(
        env,
        "uncache_resp",
        {"valid": 1, "bits_id": sid, "bits_data": data, "bits_error": error, "bits_nderr": nderr},
    )


def _bypass(env, lane, *, lq, nc=0, mmio=0):
    return payload(
        env,
        f"bypass_req_{lane}",
        {"valid": 1, "bits_lqIdx_value": lq, "bits_isNCReplay": nc, "bits_isMMIOReplay": mmio},
    )


@pytest.mark.scenario("S-RAR-MULTIQUERY")
@pytest.mark.scenario("S-RAR-RECORD-QUERY-HIT")
@pytest.mark.asyncio
async def test_rar_lane_entry_sweep(env, ut_check):
    """S-RAR-MULTIQUERY: all 96 RAR entries allocated through each query lane.

    Pass 1 drives three simultaneous query lanes for 32 cycles to exercise
    multi-refill and 3-way isolation; passes 2 and 3 allocate all 96 slots
    sequentially through lane 1 and lane 2 with complementary paddr/robIdx
    payloads.  Independent RarLedger predicts req_ready=1 and nuke=0 for every
    allocation query; response views are compared via ut_check.
    """
    # Phase 1: 3-lane simultaneous allocation (multi-refill + isolation).
    await env.reset()
    ledger = RarLedger()
    for cyc in range(32):
        lanes = {}
        for lane in range(3):
            idx = cyc * 3 + lane + 1
            paddr = (((0x4000 + idx) << 6) ^ (PAT_A if (idx & 1) else PAT_B)) & MASK48
            lanes[lane] = rar_req(
                env,
                lane,
                req_bits_lqIdx_value=idx & 0x7F,
                req_bits_robIdx_value=(idx * 29) & 0xFF,
                req_bits_paddr=paddr,
                req_bits_dataValid=idx & 1,
                req_bits_nc=(idx >> 1) & 1,
            )
        _req_snap, resp_snap, exp = await rar_cycle(env, ledger, lanes)
        for lane in range(3):
            assert exp[lane]["observed_ready"] == 1, (
                f"3-lane RAR allocation cycle {cyc} lane {lane} not accepted"
            )
            env.check_output_view(
                ut_check,
                "M-RAR-3WAY-ISOLATION",
                f"rarNukeQuery_resp_{lane}",
                {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": 0},
                resp_snap,
            )

    # Phase 2/3: every entry allocated once through lane1 and once through lane2
    # with complementary values so per-entry paddr/uop bits toggle.
    for lane in (1, 2):
        await env.reset()
        ledger = RarLedger()
        pat = PAT_A if lane == 1 else PAT_B
        for idx in range(1, 97):
            paddr = (((0x8000 + idx) << 6) ^ pat) & MASK48
            rob = ((idx * 37) & 0xFF) if lane == 1 else ((~(idx * 37)) & 0xFF)
            lq = idx if lane == 1 else (idx ^ 0x7F)
            req = rar_req(
                env,
                lane,
                req_bits_lqIdx_value=lq & 0x7F,
                req_bits_robIdx_value=rob,
                req_bits_robIdx_flag=idx & 1,
                req_bits_robIdx_isFormer=(idx >> 1) & 1,
                req_bits_paddr=paddr,
                req_bits_dataValid=idx & 1,
                req_bits_nc=(idx >> 2) & 1,
            )
            _req_snap, resp_snap, exp = await rar_cycle(env, ledger, {lane: req})
            assert exp[lane]["observed_ready"] == 1, (
                f"RAR lane {lane} allocation idx {idx} not accepted"
            )
            env.check_output_view(
                ut_check,
                "M-RAR-MISS-NONUKE",
                f"rarNukeQuery_resp_{lane}",
                {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": 0},
                resp_snap,
            )
        # Drive release paddr patterns through both complementary values.
        for paddr in (0x1000 ^ PAT_A, 0x1000 ^ PAT_B):
            await env.step(
                {
                    "release": payload(
                        env, "release", {"valid": 1, "bits_paddr": paddr & MASK48}
                    )
                }
            )
            await env.step({})


@pytest.mark.scenario("S-RAW-WRAP56")
@pytest.mark.scenario("S-RAW-CONFLICT-ROLLBACK")
@pytest.mark.asyncio
async def test_raw_lane_entry_sweep(env, ut_check):
    """S-RAW-WRAP56: all 56 RAW entries allocated via lane1/lane2 plus lane1 store conflicts.

    Lane1 and lane2 each allocate all 56 RAW entries with complementary
    paddr/mask/robIdx/ftq payloads; then storeAddrIn_0 and storeAddrIn_1 each
    match one record in every 8-entry selection group so all rollback selection
    groups are exercised.  Independent address/mask/age model predicts rollback
    and mdpTrain payloads on the first valid beat.
    """
    for lane in (1, 2):
        await env.reset()
        await env.step({})
        await env.step({})
        pat = PAT_A if lane == 1 else PAT_B
        records = {}
        for k in range(56):
            idx = k + 1
            paddr = (((0x8000 + idx) << 6) ^ pat) & MASK48
            mask = 0xAAAA if lane == 1 else 0x5555
            rob = (0x20 + k * 3) & 0xFF
            ftq_v = (k * 5) & 0x3F if lane == 1 else (~(k * 5)) & 0x3F
            ftq_o = k & 0x1F if lane == 1 else (~k) & 0x1F
            sq = idx if lane == 1 else (idx + 7)
            q = raw_query(
                env,
                lane,
                req_bits_sqIdx_value=sq,
                req_bits_robIdx_value=rob,
                req_bits_paddr=paddr,
                req_bits_mask=mask,
                req_bits_dataValid=1,
                req_bits_ftqPtr_flag=k & 1,
                req_bits_ftqPtr_value=ftq_v,
                req_bits_ftqOffset=ftq_o,
                req_bits_isRVC=k & 1,
            )
            snap = await env.step(
                {f"rawNukeQuery_req_{lane}": q, "sq": sq_state(env, st_ptr_value=0)}
            )
            ready = decode(env, snap, f"rawNukeQuery_resp_{lane}")["req_ready"]
            assert ready == 1, f"RAW lane {lane} slot {k} allocation not accepted"
            records[k] = {
                "ftq_flag": k & 1,
                "ftq_value": ftq_v,
                "ftq_offset": ftq_o,
                "isRVC": k & 1,
                "rob_flag": 0,
                "rob_value": rob,
                "rob_isFormer": 0,
                "paddr": paddr,
                "mask": mask,
            }
        # Conflict checks on each 8-entry selection group, store lane 0 and 1.
        for store_lane in (0, 1):
            for g in range(7):
                k = g * 8
                rec = records[k]
                st = store_addr(
                    env,
                    store_lane,
                    bits_paddr=rec["paddr"],
                    bits_mask=0x000F,
                    bits_tlbMiss=0,
                    bits_wlineflag=0,
                    bits_uop_robIdx_value=0x05,
                    bits_uop_ftqPtr_flag=g & 1,
                    bits_uop_ftqPtr_value=(g * 7) & 0x3F,
                    bits_uop_ftqOffset=(g * 3) & 0x1F,
                    bits_uop_isRVC=g & 1,
                )
                await env.step({f"storeAddrIn_{store_lane}": st})
                view = f"nuke_rollback_{store_lane}"
                snap, found = await raw_wait_pulse(env, view=view, max_cycles=12)
                exp_rb = expected_rollback(rec, st)
                exp_md = expected_mdp_train(rec, st)
                if not found:
                    # Compare against the last beat so the failure names the field.
                    env.check_output_view(
                        ut_check, "M-RAW-CONFLICT-ROLLBACK", view, exp_rb, snap
                    )
                env.check_output_view(
                    ut_check, "M-RAW-CONFLICT-ROLLBACK", view, exp_rb, snap
                )
                env.check_output_view(
                    ut_check, "M-RAW-CONFLICT-MDPTRAIN", "mdpTrain", exp_md, snap
                )
                for _ in range(2):
                    await env.step({})


@pytest.mark.scenario("S-REPLAY-ALLOC-EMIT")
@pytest.mark.scenario("S-REPLAY-FEEDBACK-RELEASE")
@pytest.mark.asyncio
async def test_replay_lane_entry_sweep(env, ut_check):
    """S-REPLAY-ALLOC-EMIT: all 36 Replay slots allocated/enqueued/released per lane.

    For each of the three alloc/enq lanes: reset, allocate all 36 slots through
    that lrqAlloc lane, enqueue every slot through the matching ldin lane with
    complementary vaddr/uop payloads, compare every emitted replay view against
    the independent input-side expected_replay_view, then release all 36 slots
    through feedback and check returned credit and no extra outputs.
    """
    for p in range(3):
      for cause in (5, 1, 2, 3, 4, 10):
        await env.reset()
        rob_lo = _rob_lo(env)
        ready = _ready_all(env, 1)
        await env.step({"rob_ctrl": rob_lo, **ready})
        indices = []
        for slot in range(36):
            s = await env.step(
                {
                    "rob_ctrl": rob_lo,
                    **ready,
                    f"lrqAlloc_{p}": replay_alloc(
                        env, p, lq_value=slot, rob_value=slot
                    ),
                }
            )
            indices.append(decode(env, s, f"lrqAllocIndex_{p}")["index"])
        assert sorted(indices) == list(range(36)), f"alloc lane {p} indices={indices}"
        env.checker.check_value(
            ut_check,
            "M-REPLAY-ALLOC-INDEX",
            expected={"count": 36, "unique": 36, "range_ok": 1},
            actual={
                "count": len(indices),
                "unique": len(set(indices)),
                "range_ok": int(all(0 <= i < 36 for i in indices)),
            },
        )
        pat = PAT_A if (p + cause) % 2 == 0 else PAT_B
        ldin_by_slot = {}
        seen = set()
        extra_outputs = 0

        def check_outputs(snapshot):
            nonlocal extra_outputs
            for lane in range(3):
                out = decode(env, snapshot, f"replay_{lane}")
                if out["valid"] != 1:
                    continue
                slot = out["bits_replayQueueIdx"]
                assert slot in ldin_by_slot, f"unexpected replay slot {slot}"
                assert slot not in seen, f"duplicate replay output for slot {slot}"
                seen.add(slot)
                env.check_output_view(
                    ut_check,
                    "M-REPLAY-OUTPUT-IDENTITY",
                    f"replay_{lane}",
                    expected_replay_view(ldin_by_slot[slot], slot=slot),
                    snapshot,
                )

        for slot in range(36):
            vaddr = (((0x2000 + slot) << 4) ^ pat) & ((1 << 50) - 1)
            mask = (0xAAAA if (p + cause) % 2 == 0 else 0x5555) & 0xFFFF
            extra_sq = {}
            if cause == 2:
                extra_sq = {
                    "bits_rep_info_addr_inv_sq_idx_value": (slot * 7 + 3) & 0x3F,
                    "bits_rep_info_addr_inv_sq_idx_first_flag": slot & 1,
                    "bits_rep_info_addr_inv_sq_idx_second_flag": (slot >> 1) & 1,
                }
            elif cause == 4:
                extra_sq = {
                    "bits_rep_info_data_inv_sq_idx_value": (slot * 5 + 11) & 0x3F,
                    "bits_rep_info_data_inv_sq_idx_first_flag": (slot >> 2) & 1,
                    "bits_rep_info_data_inv_sq_idx_second_flag": (slot >> 3) & 1,
                }
            ldin = replay_ldin(
                env,
                p,
                sched_index=slot,
                lq_value=slot,
                rob_value=slot,
                need_rep=1,
                cause=cause,
                vaddr=vaddr,
                mask=mask,
                fu_op=(slot * 3) & 0xFFF,
                aligned_type=slot & 0x7,
                isvec=slot & 1,
                mshr_id=slot & 0xF,
                handled_by_mshr=1,
                last_beat=(slot >> 1) & 1,
                tlb_id=(slot >> 2) & 0xF,
                tlb_full=(slot >> 3) & 1,
                special_mode_request=(slot >> 4) & 1,
                nc=slot & 1,
                **{
                    "bits_uop_ftqPtr_value": ((slot * 5) & 0x3F)
                    if p % 2 == 0
                    else ((~(slot * 5)) & 0x3F),
                    "bits_uop_ftqPtr_flag": slot & 1,
                    "bits_uop_ftqOffset": slot & 0x1F,
                    "bits_uop_isRVC": (slot >> 1) & 1,
                    "bits_uop_pdest": ((slot * 7) & 0xFF)
                    if p % 2 == 0
                    else ((~(slot * 7)) & 0xFF),
                    "bits_uop_robIdx_value": slot,
                    "bits_uop_robIdx_flag": (slot >> 2) & 1,
                    "bits_uop_robIdx_isFormer": (slot >> 3) & 1,
                    "bits_uop_lqIdx_value": slot,
                    "bits_uop_lqIdx_flag": (slot >> 4) & 1,
                    "bits_uop_sqIdx_value": (slot * 3) & 0x3F,
                    "bits_uop_sqIdx_first_flag": slot & 1,
                    "bits_uop_sqIdx_second_flag": (slot >> 1) & 1,
                    "bits_uop_waitSqIdx_value": (slot * 5) & 0x3F,
                    "bits_uop_waitSqIdx_first_flag": (slot >> 2) & 1,
                    "bits_uop_waitSqIdx_second_flag": (slot >> 3) & 1,
                    "bits_uop_storeSetHit": slot & 1,
                    "bits_uop_loadWaitBit": (slot >> 1) & 1,
                    "bits_uop_loadWaitStrict": (slot >> 2) & 1,
                    "bits_uop_rfWen": slot & 1,
                    "bits_uop_fpWen": (slot >> 1) & 1,
                    "bits_uop_vecWen": (slot >> 2) & 1,
                    "bits_uop_v0Wen": (slot >> 3) & 1,
                },
                **extra_sq,
            )
            ldin_by_slot[slot] = ldin
            s = await env.step({"rob_ctrl": rob_lo, **ready, f"ldin_{p}": ldin})
            check_outputs(s)
        for _ in range(80):
            if len(seen) == 36:
                break
            s = await env.step({"rob_ctrl": rob_lo, **ready})
            check_outputs(s)
        if cause == 5:
            assert seen == set(range(36)), f"lane {p} missing replay outputs: {sorted(set(range(36)) - seen)}"
        # Release all 36 slots through the same lane's feedback path.
        returned_sum = 0
        for slot in range(36):
            fb = replay_ldin(
                env,
                p,
                sched_index=slot,
                lq_value=slot,
                rob_value=slot,
                need_rep=0,
                **{"bits_updateAddrValid": 0},
            )
            s = await env.step({"rob_ctrl": rob_lo, **ready, f"ldin_{p}": fb})
            returned_sum += decode(env, s, "lrqCreditUpdate")["returned"]
            check_outputs(s)
        for idx in range(6):
            idle = {"rob_ctrl": rob_lo, **ready}
            if idx % 2 == 0:
                idle.update(
                    {
                        "wakeupToLRQ_3": payload(
                            env,
                            "wakeupToLRQ_3",
                            {
                                "valid": 1,
                                "bits_sqIdx_first_flag": idx & 1,
                                "bits_sqIdx_second_flag": 1,
                                "bits_sqIdx_value": (p * 11 + idx * 5) & 0x3F,
                            },
                        ),
                        "loadWakeup_1": payload(
                            env,
                            "loadWakeup_1",
                            {
                                "valid": 1,
                                "bits_mshrId": (cause + idx) & 0xF,
                            },
                        ),
                    }
                )
            s = await env.step(idle)
            check_outputs(s)
            returned_sum += decode(env, s, "lrqCreditUpdate")["returned"]
        env.checker.check_value(
            ut_check,
            "M-REPLAY-RELEASE-ONCE",
            expected={"returned_sum": 36, "extra_outputs": 0, "final_alloc": 0},
            actual={
                "returned_sum": returned_sum,
                "extra_outputs": extra_outputs,
                "final_alloc": decode(env, s, "replayAllocate")["valid"],
            },
        )


def _rob_pending(env, value, flag=0, is_former=0):
    return payload(
        env,
        "rob_ctrl",
        {
            "headIsLoad": 0,
            "pendingPtr_flag": flag,
            "pendingPtr_isFormer": is_former,
            "pendingPtr_value": value,
        },
    )


@pytest.mark.asyncio
async def test_vlq_replay_redirect_idle_sweep(env):
    """Exercise idle redirect register-update paths without claiming FC-REDIR semantics.

    No transaction is in flight.  A matching idle enq is cancelled by the
    redirect edge, then the pipeline is kept idle for four cycles; only the
    absence of ghost completions/replay outputs is asserted (FC-REDIR contract
    remains open in the verification spec).
    """
    await env.reset()
    rob = _rob_lo(env)
    ready = _ready_all(env, 1)
    uready = _uready(env, 1)
    red = payload(
        env,
        "redirect",
        {
            "valid": 1,
            "bits_level": 1,
            "bits_robIdx_flag": 0,
            "bits_robIdx_isFormer": 0,
            "bits_robIdx_value": 0,
        },
    )
    await env.step(
        {
            "redirect": red,
            "enq_req_0": enq_req(env, 0, bits_robIdx_value=0, bits_numLsElem=1),
            "rob_ctrl": rob,
            **ready,
            **uready,
        }
    )
    ghost_deq = 0
    ghost_rep = 0
    for _ in range(4):
        s = await env.step({"rob_ctrl": rob, **ready, **uready})
        ghost_deq += decode(env, s, "lqDeq")["valid"]
        for lane in range(3):
            ghost_rep += decode(env, s, f"replay_{lane}")["valid"]
    assert ghost_deq == 0, "idle redirect produced ghost lqDeq"
    assert ghost_rep == 0, "idle redirect produced ghost replay output"


@pytest.mark.scenario("S-UNCACHE-BYPASS")
@pytest.mark.scenario("S-UNCACHE-REQ-RESP")
@pytest.mark.asyncio
async def test_uncache_multilane_sweep(env, ut_check):
    """Three simultaneous cause_0 lanes plus matching bypass on lane 2."""
    await env.reset()
    rob = _rob_pending(env, 0xFF)
    uready = _uready(env, 1)
    ldins = []
    for lane in range(3):
        ldins.append(
            uncache_ldin(
                env,
                lane,
                lq_value=20 + lane,
                rob_value=10 + lane,
                paddr=0x5000 + lane * 0x40,
                nc=1,
                mmio=0,
                mask=0x000F,
            )
        )
    await env.step(
        {
            "ldin_0": ldins[0],
            "ldin_1": ldins[1],
            "ldin_2": ldins[2],
            "rob_ctrl": rob,
            **uready,
        }
    )
    reqs = []
    for _ in range(32):
        s = await env.step({"rob_ctrl": rob, **uready})
        u = decode(env, s, "uncache_req")
        if u["valid"]:
            reqs.append(u)
        if len(reqs) == 3:
            break
    assert len(reqs) == 3, f"expected 3 uncache requests, got {len(reqs)}: {reqs}"
    ldin_by_addr = {int(li["bits_paddr"]): li for li in ldins}
    req_by_addr = {}
    for u in reqs:
        addr = u["bits_addr"]
        assert addr in ldin_by_addr, f"unexpected req addr {addr:#x}"
        assert addr not in req_by_addr, f"duplicate req addr {addr:#x}"
        req_by_addr[addr] = u
        exp = expected_uncache_req(ldin_by_addr[addr], slot_id=u["bits_id"])
        env.checker.check_value(
            ut_check,
            "M-UNCACHE-REQ-FIELDS",
            expected=exp,
            actual=u,
        )
    datas = (0x1111222233334444, 0x5555666677778888, 0x9999AAAABBBBCCCC)
    for idx, u in enumerate(reqs):
        await env.step(
            {
                "uncache_idResp": _id_resp(env, mid=u["bits_id"], sid=idx + 1),
                "rob_ctrl": rob,
                **uready,
            }
        )
    for idx, u in enumerate(reqs):
        await env.step(
            {
                "uncache_resp": _resp(
                    env, sid=idx + 1, data=datas[idx], error=idx == 1, nderr=idx == 2
                ),
                "rob_ctrl": rob,
                **uready,
            }
        )
    for _ in range(6):
        await env.step({"rob_ctrl": rob, **uready})
    by_addr = {u["bits_addr"]: (idx, u) for idx, u in enumerate(reqs)}
    await env.step(
        {
            "bypass_req_0": _bypass(env, 0, lq=20, nc=1),
            "bypass_req_1": _bypass(env, 1, lq=21, nc=1),
            "bypass_req_2": _bypass(env, 2, lq=22, nc=1),
            "rob_ctrl": rob,
            **uready,
        }
    )
    s1 = await env.step({"rob_ctrl": rob, **uready})
    for lane, addr in ((0, 0x5000), (1, 0x5040), (2, 0x5080)):
        env.check_output_view(
            ut_check,
            "M-UNCACHE-BYPASS-MATCH",
            f"bypass_s1_{lane}",
            expected_bypass_s1(addr),
            s1,
        )
    s2 = await env.step({"rob_ctrl": rob, **uready})
    for lane, addr in ((0, 0x5000), (1, 0x5040), (2, 0x5080)):
        idx, _u = by_addr[addr]
        env.check_output_view(
            ut_check,
            "M-UNCACHE-BYPASS-MATCH",
            f"bypass_s2_{lane}",
            expected_bypass_s2(
                datas[idx], derr=idx == 1, nderr=idx == 2
            ),
            s2,
        )
    extra = 0
    for _ in range(3):
        s = await env.step({"rob_ctrl": rob, **uready})
        for lane in range(3):
            extra += decode(env, s, f"bypass_s1_{lane}")["valid"]
            extra += decode(env, s, f"bypass_s2_{lane}")["valid"]
    assert extra == 0, "extra bypass valid after matching cycle"


async def _step_uncache_block(
    env,
    *,
    count,
    rob_value,
    pending,
    nc=1,
    mmio=0,
    lq_base=40,
    paddr_base=0x6000,
    ftq_base=0,
    ready=1,
    issue_idle=0,
):
    rob = _rob_pending(env, pending)
    for cyc in range((count + 2) // 3):
        upd = {
            "rob_ctrl": rob,
            "uncache_req_ready": payload(env, "uncache_req_ready", {"ready": ready}),
        }
        for lane in range(3):
            idx = cyc * 3 + lane
            if idx >= count:
                break
            upd[f"ldin_{lane}"] = uncache_ldin(
                env,
                lane,
                lq_value=(lq_base + idx) & 0x7F,
                rob_value=rob_value,
                paddr=paddr_base + idx * 0x40,
                vaddr=paddr_base + 0x1000 + idx * 0x40,
                fullva=paddr_base + 0x2000 + idx * 0x40,
                nc=nc,
                mmio=mmio,
                mask=0xAAAA if idx & 1 else 0x5555,
                **{
                    "bits_uop_ftqPtr_value": (ftq_base + idx) & 0x3F,
                    "bits_uop_ftqPtr_flag": idx & 1,
                    "bits_uop_ftqOffset": idx & 0x1F,
                },
            )
        await env.step(upd)
    for _ in range(issue_idle):
        await env.step(
            {
                "rob_ctrl": rob,
                "uncache_req_ready": payload(env, "uncache_req_ready", {"ready": ready}),
            }
        )
    return rob


@pytest.mark.asyncio
async def test_uncache_redirect_state_sweep(env):
    """Exercise per-entry uncache needFlush arms and wakeup-arbiter contention.

    These drive the module-level flush/state transitions with bounded idle
    resets; no deferred FC-REDIR cross-block contract is claimed as PASS.
    """
    # Wave A: all 16 entries held in state 0 (pendingPtr=0, robIdx>0, nc=0)
    await env.reset()
    rob = await _step_uncache_block(
        env,
        count=16,
        rob_value=20,
        pending=0,
        nc=0,
        mmio=1,
        lq_base=10,
        paddr_base=0x6000,
        ready=0,
        issue_idle=1,
    )
    red = payload(
        env,
        "redirect",
        {
            "valid": 1,
            "bits_level": 1,
            "bits_robIdx_flag": 0,
            "bits_robIdx_isFormer": 0,
            "bits_robIdx_value": 20,
        },
    )
    await env.step({"redirect": red, "rob_ctrl": rob})
    await env.step({"rob_ctrl": rob})

    # Wave B: all 16 entries in state 1 with req_ready=0 (covers else arm and flush)
    await env.reset()
    rob = await _step_uncache_block(
        env,
        count=16,
        rob_value=21,
        pending=0xFF,
        nc=1,
        mmio=0,
        lq_base=10,
        paddr_base=0x6800,
        ready=0,
        issue_idle=3,
    )
    red = payload(
        env,
        "redirect",
        {
            "valid": 1,
            "bits_level": 1,
            "bits_robIdx_flag": 0,
            "bits_robIdx_isFormer": 0,
            "bits_robIdx_value": 21,
        },
    )
    await env.step({"redirect": red, "rob_ctrl": rob})
    await env.step({"rob_ctrl": rob})

    # Wave C: all 16 entries synchronized into state 3 then flushed by redirect
    await env.reset()
    rob = await _step_uncache_block(
        env,
        count=16,
        rob_value=22,
        pending=0xFF,
        nc=0,
        mmio=1,
        lq_base=10,
        paddr_base=0x7000,
        ready=0,
        issue_idle=2,
    )
    for _ in range(24):
        await env.step(
            {
                "rob_ctrl": rob,
                "uncache_req_ready": payload(env, "uncache_req_ready", {"ready": 1}),
            }
        )
    for idx in range(16):
        await env.step(
            {
                "rob_ctrl": rob,
                "uncache_req_ready": payload(env, "uncache_req_ready", {"ready": 1}),
                "uncache_idResp": _id_resp(env, mid=idx, sid=1),
            }
        )
    await env.step(
        {
            "rob_ctrl": rob,
            "uncache_req_ready": payload(env, "uncache_req_ready", {"ready": 1}),
            "uncache_resp": _resp(env, sid=1, data=0x123456789ABCDEF0),
        }
    )
    red = payload(
        env,
        "redirect",
        {
            "valid": 1,
            "bits_level": 1,
            "bits_robIdx_flag": 0,
            "bits_robIdx_isFormer": 0,
            "bits_robIdx_value": 22,
        },
    )
    await env.step({"redirect": red, "rob_ctrl": rob})
    await env.step({"rob_ctrl": rob})

    # Wave D: all 16 entries in state 3 simultaneously -> wakeup arbiter denies 1..15
    await env.reset()
    rob = await _step_uncache_block(
        env,
        count=16,
        rob_value=23,
        pending=0xFF,
        nc=1,
        mmio=0,
        lq_base=10,
        paddr_base=0x7800,
        ready=1,
        issue_idle=0,
    )
    for _ in range(40):
        await env.step(
            {
                "rob_ctrl": rob,
                "uncache_req_ready": payload(env, "uncache_req_ready", {"ready": 1}),
            }
        )
    for idx in range(16):
        await env.step(
            {
                "rob_ctrl": rob,
                "uncache_req_ready": payload(env, "uncache_req_ready", {"ready": 1}),
                "uncache_idResp": _id_resp(env, mid=idx, sid=1),
            }
        )
    await env.step(
        {
            "rob_ctrl": rob,
            "uncache_req_ready": payload(env, "uncache_req_ready", {"ready": 1}),
            "uncache_resp": _resp(env, sid=1, data=0x0F1E2D3C4B5A6978),
        }
    )
    for _ in range(6):
        await env.step(
            {
                "rob_ctrl": rob,
                "uncache_req_ready": payload(env, "uncache_req_ready", {"ready": 1}),
            }
        )
