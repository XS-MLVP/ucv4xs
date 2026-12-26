"""Broad legal payload/port toggle sweeps for LoadQueue native coverage closure.

Each test drives bounded legal transactions through the real LoadQueue DUT with
complementary all-zero / all-one payload patterns so stored entry payloads and
observable outputs toggle every bit.  Expected values come from the independent
input-side models in ut_project.env.scenario_support; no test reads DUT state to
build expectations.  These sweeps supplement native line/branch/toggle coverage
only; they do not claim closure of deferred contract gaps.
"""

from __future__ import annotations

import pytest

from ut_project.env.scenario_support import (
    RarLedger,
    decode,
    enq_req,
    expected_bypass_s1,
    expected_bypass_s2,
    expected_exception_info,
    expected_replay_view,
    expected_uncache_req,
    ldin_commit,
    payload,
    rar_cycle,
    rar_req,
    rar_release_step,
    raw_query,
    replay_alloc,
    replay_ldin,
    sq_state,
    uncache_ldin,
)

MASK48 = (1 << 48) - 1
MASK50 = (1 << 50) - 1
MASK64 = (1 << 64) - 1
PAT_A = 0x2AAAAAAAAAAA
PAT_B = (~PAT_A) & MASK48


def _rob_pattern(env, pattern, *, value=None):
    v = (0xFF if pattern else 0x00) if value is None else value
    return payload(
        env,
        "rob_ctrl",
        {
            "headIsLoad": 0,
            "pendingPtr_flag": pattern,
            "pendingPtr_value": v,
            "pendingPtr_isFormer": pattern,
        },
    )


def _ready_all(env, ready=1):
    return {
        f"replay_ready_{lane}": payload(env, f"replay_ready_{lane}", {"ready": ready})
        for lane in range(3)
    }


def _uncache_pattern_ldin(env, lane, *, pattern, nc, mmio, lq, rob):
    p = bool(pattern)
    lq = (lq ^ 0x7F) if p else lq
    overrides = {
        "bits_paddr": MASK48 if p else 0,
        "bits_vaddr": MASK50 if p else 0,
        "bits_fullva": MASK64 if p else 0,
        "bits_gpaddr": MASK64 if p else 0,
        "bits_mask": 0xFFFE if p else 0x0001,
        "bits_alignedType": 7 if p else 0,
        "bits_isvec": 1 if p else 0,
        "bits_isHyper": 1 if p else 0,
        "bits_isForVSnonLeafPTE": 1 if p else 0,
        "bits_memBackTypeMM": 1 if p else 0,
        "bits_isLoadReplay": 1 if p else 0,
        "bits_handledByMSHR": 1 if p else 0,
        "bits_specialModeRequest": 1 if p else 0,
        "bits_rep_info_last_beat": 1 if p else 0,
        "bits_rep_info_tlb_full": 1 if p else 0,
        "bits_rep_info_rep_from_unalign_head": 1 if p else 0,
        "bits_rep_info_mshr_id": 0xF if p else 0,
        "bits_rep_info_tlb_id": 0xF if p else 0,
        "bits_rep_info_addr_inv_sq_idx_first_flag": 1 if p else 0,
        "bits_rep_info_addr_inv_sq_idx_second_flag": 1 if p else 0,
        "bits_rep_info_addr_inv_sq_idx_value": 0x3F if p else 0,
        "bits_rep_info_data_inv_sq_idx_first_flag": 1 if p else 0,
        "bits_rep_info_data_inv_sq_idx_second_flag": 1 if p else 0,
        "bits_rep_info_data_inv_sq_idx_value": 0x3F if p else 0,
        "bits_uop_ftqPtr_flag": 1 if p else 0,
        "bits_uop_ftqPtr_value": 0x3F if p else 0,
        "bits_uop_ftqOffset": 0x1F if p else 0,
        "bits_uop_fuOpType": 0xFFF if p else 0,
        "bits_uop_isRVC": 1 if p else 0,
        "bits_uop_loadWaitBit": 1 if p else 0,
        "bits_uop_loadWaitStrict": 1 if p else 0,
        "bits_uop_lqIdx_flag": 1 if p else 0,
        "bits_uop_lqIdx_value": lq,
        "bits_uop_pdest": 0xFF if p else 0,
        "bits_uop_rfWen": 1 if p else 0,
        "bits_uop_fpWen": 1 if p else 0,
        "bits_uop_vecWen": 1 if p else 0,
        "bits_uop_v0Wen": 1 if p else 0,
        "bits_uop_storeSetHit": 1 if p else 0,
        "bits_uop_robIdx_flag": 1 if p else 0,
        "bits_uop_robIdx_isFormer": 1 if p else 0,
        "bits_uop_robIdx_value": rob,
        "bits_uop_sqIdx_first_flag": 1 if p else 0,
        "bits_uop_sqIdx_second_flag": 1 if p else 0,
        "bits_uop_sqIdx_value": 0x3F if p else 0,
        "bits_uop_waitSqIdx_first_flag": 1 if p else 0,
        "bits_uop_waitSqIdx_second_flag": 1 if p else 0,
        "bits_uop_waitSqIdx_value": 0x3F if p else 0,
    }
    # Exception vectors must be zero to pass uncache enqueue qualification; they
    # are structurally zero on every legal uncache load.
    for bit in (3, 4, 5, 6, 7, 13, 15, 19, 21, 23):
        overrides[f"bits_uop_exceptionVec_{bit}"] = 0
    return uncache_ldin(
        env,
        lane,
        lq_value=lq,
        rob_value=rob,
        paddr=0,
        nc=nc,
        mmio=mmio,
        sched_index=35,
        **overrides,
    )


@pytest.mark.asyncio
async def test_all_input_ports_toggle_sweep(env):
    """Toggle every top-level input port bit with legal idle (valid=0) payloads.

    Payload fields are don't-care while valid=0, so all-ones and all-zeros
    patterns are legal and toggle every input port bit both directions.  Reset
    and clock stay idle; ready-only inputs are driven 0/1.
    """
    await env.reset()
    views = [v for v in env.ports.input_view_names if v not in ("clock", "reset")]
    for pattern in (1, 0):
        for view in views:
            schema = env.ports.view_schema(view)
            upd = {}
            for field, width in schema.items():
                if field == "valid":
                    upd[field] = 0
                elif field == "ready":
                    upd[field] = pattern
                else:
                    upd[field] = ((1 << width) - 1) if pattern else 0
            await env.step({view: upd})
    await env.step({})




async def _uncache_mmio_phase(env, ut_check, pattern):
    """Exercise all 16 uncache entry instances through the MMIO path.

    MMIO entries arbitrate one in-flight entry at a time (priority over
    mmioSelect), so entries are advanced one-by-one via ordered robIdx values
    against a rising pending pointer.  Each entry is requested, acknowledged,
    responded and released through the MMIO bypass match with independent
    input-side expected values.
    """
    uready0 = {"uncache_req_ready": payload(env, "uncache_req_ready", {"ready": 0})}
    uready1 = {"uncache_req_ready": payload(env, "uncache_req_ready", {"ready": 1})}
    lq_values = [(i * 7) % 120 for i in range(16)]
    base = 0xC0 if pattern else 0x00
    offset = 1 if pattern else 2
    fl = 1 if pattern else 0
    hold = payload(
        env,
        "rob_ctrl",
        {
            "headIsLoad": 0,
            "pendingPtr_flag": fl,
            "pendingPtr_value": base,
            "pendingPtr_isFormer": fl,
        },
    )
    await env.reset()
    ldins = {}
    for idx in range(16):
        ldins[idx] = _uncache_pattern_ldin(
            env,
            idx % 3,
            pattern=pattern,
            nc=0,
            mmio=1,
            lq=lq_values[idx],
            rob=base + offset + 2 * idx,
        )
    for start in range(0, 16, 3):
        upd = {"rob_ctrl": hold, **uready0}
        for lane in range(3):
            idx = start + lane
            if idx < 16:
                upd[f"ldin_{lane}"] = ldins[idx]
        await env.step(upd)
    for _ in range(2):
        await env.step({"rob_ctrl": hold, **uready0})
    data = MASK64 if pattern else 0
    paddr = MASK48 if pattern else 0
    for k in range(16):
        pend_val = base + offset + 2 * k + 1
        rob = payload(
            env,
            "rob_ctrl",
            {
                "headIsLoad": 0,
                "pendingPtr_flag": fl,
                "pendingPtr_value": pend_val,
                "pendingPtr_isFormer": fl,
            },
        )
        # Hold ready low long enough for the entry to reach state1 and stall.
        for _ in range(15):
            await env.step({"rob_ctrl": rob, **uready0})
        req = None
        for _ in range(40):
            s = await env.step({"rob_ctrl": rob, **uready1})
            u = decode(env, s, "uncache_req")
            if u["valid"]:
                req = u
                break
        assert req is not None, (
            f"pattern={pattern} mmio slot {k} produced no uncache request"
        )
        req_id = req["bits_id"]
        idx = (req["bits_robIdx_value"] - base - offset) // 2
        assert 0 <= idx < 16, (
            f"pattern={pattern} mmio step {k} unexpected robIdx {req['bits_robIdx_value']}"
        )
        ldin = ldins[idx]
        env.checker.check_value(
            ut_check,
            "M-UNCACHE-REQ-FIELDS",
            expected=expected_uncache_req(ldin, slot_id=req_id),
            actual=req,
        )
        sid = req_id & 0xF
        await env.step(
            {
                "rob_ctrl": rob,
                **uready1,
                "uncache_idResp": payload(
                    env,
                    "uncache_idResp",
                    {"valid": 1, "bits_mid": req_id, "bits_sid": sid},
                ),
            }
        )
        await env.step(
            {
                "rob_ctrl": rob,
                **uready1,
                "uncache_resp": payload(
                    env,
                    "uncache_resp",
                    {
                        "valid": 1,
                        "bits_id": sid,
                        "bits_data": data,
                        "bits_error": pattern,
                        "bits_nderr": pattern,
                    },
                ),
            }
        )
        for _ in range(2):
            await env.step({"rob_ctrl": rob, **uready1})
        byp = payload(
            env,
            "bypass_req_0",
            {
                "valid": 1,
                "bits_lqIdx_flag": int(ldin["bits_uop_lqIdx_flag"]),
                "bits_lqIdx_value": int(ldin["bits_uop_lqIdx_value"]),
                "bits_isNCReplay": 0,
                "bits_isMMIOReplay": 1,
            },
        )
        s0 = await env.step({"rob_ctrl": rob, **uready1, "bypass_req_0": byp})
        s1 = await env.step({"rob_ctrl": rob, **uready1})
        s2 = await env.step({"rob_ctrl": rob, **uready1})
        env.check_output_view(
            ut_check,
            "M-UNCACHE-BYPASS-MATCH",
            "bypass_s1_0",
            expected_bypass_s1(int(ldin["bits_paddr"])),
            s1,
        )
        env.check_output_view(
            ut_check,
            "M-UNCACHE-BYPASS-MATCH",
            "bypass_s2_0",
            expected_bypass_s2(data, derr=pattern, nderr=pattern),
            s2,
        )
        exp_exc = expected_exception_info(
            ldin, derr=pattern, nderr=pattern
        )
        saw_exc = False
        for snap in (s0, s1, s2):
            if decode(env, snap, "exceptionInfo")["valid"]:
                saw_exc = True
                env.check_output_view(
                    ut_check,
                    "M-UNCACHE-ERROR-HOLD",
                    "exceptionInfo",
                    exp_exc,
                    snap,
                )
        assert saw_exc, f"pattern={pattern} mmio step {k} did not write back"
    for _ in range(2):
        await env.step({"rob_ctrl": hold, **uready1})


@pytest.mark.scenario("S-UNCACHE-REQ-RESP")
@pytest.mark.scenario("S-UNCACHE-BYPASS")
@pytest.mark.scenario("S-UNCACHE-ERROR")
@pytest.mark.asyncio
async def test_uncache_payload_toggle_sweep(env, ut_check):
    """Fill all 16 uncache entries with complementary payloads and drain them.

    Two payload patterns (all-zero / all-one) and both nc/mmio routing modes are
    exercised.  Request fields, bypass s1/s2 responses and exceptionInfo are
    compared with independent input-side expected models.
    """
    uready0 = {"uncache_req_ready": payload(env, "uncache_req_ready", {"ready": 0})}
    uready1 = {"uncache_req_ready": payload(env, "uncache_req_ready", {"ready": 1})}
    lq_values = [(i * 7) % 120 for i in range(16)]
    for pattern in (0, 1):
        for mode in ("nc", "mmio"):
            if mode == "mmio":
                await _uncache_mmio_phase(env, ut_check, pattern)
                continue
            await env.reset()
            nc = 1
            mmio = 0
            rob_val = 0xFF if pattern else 0x00
            rob = _rob_pattern(env, pattern, value=rob_val)
            ldins = {
                idx: _uncache_pattern_ldin(
                    env,
                    idx % 3,
                    pattern=pattern,
                    nc=nc,
                    mmio=mmio,
                    lq=lq_values[idx],
                    rob=rob_val,
                )
                for idx in range(16)
            }
            for start in range(0, 16, 3):
                upd = {"rob_ctrl": rob, **uready0}
                for lane in range(3):
                    idx = start + lane
                    if idx < 16:
                        upd[f"ldin_{lane}"] = ldins[idx]
                await env.step(upd)
            for _ in range(40):
                await env.step({"rob_ctrl": rob, **uready0})
            reqs = {}
            for _ in range(80):
                s = await env.step({"rob_ctrl": rob, **uready1})
                u = decode(env, s, "uncache_req")
                if u["valid"]:
                    reqs[u["bits_id"]] = u
                if len(reqs) == 16:
                    break
            assert len(reqs) == 16, (
                f"pattern={pattern} mode={mode} got {len(reqs)} uncache requests"
            )
            for req_id, u in reqs.items():
                exp = expected_uncache_req(ldins[req_id], slot_id=req_id)
                env.checker.check_value(
                    ut_check, "M-UNCACHE-REQ-FIELDS", expected=exp, actual=u
                )
            for req_id in sorted(reqs):
                sid = req_id & 0xF
                await env.step(
                    {
                        "rob_ctrl": rob,
                        **uready1,
                        "uncache_idResp": payload(
                            env,
                            "uncache_idResp",
                            {"valid": 1, "bits_mid": req_id, "bits_sid": sid},
                        ),
                    }
                )
            data = MASK64 if pattern else 0
            for req_id in sorted(reqs):
                sid = req_id & 0xF
                await env.step(
                    {
                        "rob_ctrl": rob,
                        **uready1,
                        "uncache_resp": payload(
                            env,
                            "uncache_resp",
                            {
                                "valid": 1,
                                "bits_id": sid,
                                "bits_data": data,
                                "bits_error": pattern,
                                "bits_nderr": pattern,
                            },
                        ),
                    }
                )
            for _ in range(4):
                await env.step({"rob_ctrl": rob, **uready1})
            exp_exc = expected_exception_info(
                ldins[0], derr=pattern, nderr=pattern
            )
            for start in range(0, 16, 3):
                upd = {"rob_ctrl": rob, **uready1}
                for lane in range(3):
                    idx = start + lane
                    if idx < 16:
                        upd[f"bypass_req_{lane}"] = payload(
                            env,
                            f"bypass_req_{lane}",
                            {
                                "valid": 1,
                                "bits_lqIdx_flag": pattern,
                                "bits_lqIdx_value": int(ldins[idx]["bits_uop_lqIdx_value"]),
                                "bits_isNCReplay": 1 if mode == "nc" else 0,
                                "bits_isMMIOReplay": 1 if mode == "mmio" else 0,
                            },
                        )
                await env.step(upd)
                s1 = await env.step({"rob_ctrl": rob, **uready1})
                for lane in range(3):
                    idx = start + lane
                    if idx < 16:
                        env.check_output_view(
                            ut_check,
                            "M-UNCACHE-BYPASS-MATCH",
                            f"bypass_s1_{lane}",
                            expected_bypass_s1(MASK48 if pattern else 0),
                            s1,
                        )
                s2 = await env.step({"rob_ctrl": rob, **uready1})
                for lane in range(3):
                    idx = start + lane
                    if idx < 16:
                        env.check_output_view(
                            ut_check,
                            "M-UNCACHE-BYPASS-MATCH",
                            f"bypass_s2_{lane}",
                            expected_bypass_s2(
                                data, derr=pattern, nderr=pattern
                            ),
                            s2,
                        )
                for snap in (s1, s2):
                    if decode(env, snap, "exceptionInfo")["valid"]:
                        env.check_output_view(
                            ut_check,
                            "M-UNCACHE-ERROR-HOLD",
                            "exceptionInfo",
                            exp_exc,
                            snap,
                        )
            for _ in range(4):
                await env.step({"rob_ctrl": rob, **uready1})


def _replay_pattern_ldin(env, lane, *, slot, pattern):
    p = bool(pattern)
    lq = (((~slot) & 0x7F) if p else (slot & 0x7F))
    rob = (((~slot) & 0xFF) if p else (slot & 0xFF))
    overrides = {
        "bits_vaddr": MASK50 if p else 0,
        "bits_mask": 0xFFFE if p else 0x0001,
        "bits_alignedType": 7 if p else 0,
        "bits_isvec": 1 if p else 0,
        "bits_rep_info_mshr_id": 0xF if p else 0,
        "bits_rep_info_last_beat": 1 if p else 0,
        "bits_rep_info_tlb_id": 0xF if p else 0,
        "bits_rep_info_tlb_full": 1 if p else 0,
        "bits_specialModeRequest": 1 if p else 0,
        "bits_nc": 1 if p else 0,
        "bits_isLoadReplay": 1 if p else 0,
        "bits_rep_info_rep_from_unalign_head": 1 if p else 0,
        "bits_rep_info_addr_inv_sq_idx_first_flag": 1 if p else 0,
        "bits_rep_info_addr_inv_sq_idx_second_flag": 1 if p else 0,
        "bits_rep_info_addr_inv_sq_idx_value": 0x3F if p else 0,
        "bits_rep_info_data_inv_sq_idx_first_flag": 1 if p else 0,
        "bits_rep_info_data_inv_sq_idx_second_flag": 1 if p else 0,
        "bits_rep_info_data_inv_sq_idx_value": 0x3F if p else 0,
        "bits_uop_fuOpType": 0xFFF if p else 0,
        "bits_uop_robIdx_value": rob,
        "bits_uop_robIdx_flag": 1 if p else 0,
        "bits_uop_robIdx_isFormer": 1 if p else 0,
        "bits_uop_lqIdx_value": lq,
        "bits_uop_lqIdx_flag": 1 if p else 0,
        "bits_uop_sqIdx_value": 0x3F if p else 0,
        "bits_uop_sqIdx_first_flag": 1 if p else 0,
        "bits_uop_sqIdx_second_flag": 1 if p else 0,
        "bits_uop_waitSqIdx_value": 0x3F if p else 0,
        "bits_uop_waitSqIdx_first_flag": 1 if p else 0,
        "bits_uop_waitSqIdx_second_flag": 1 if p else 0,
        "bits_uop_ftqPtr_value": 0x3F if p else 0,
        "bits_uop_ftqPtr_flag": 1 if p else 0,
        "bits_uop_ftqOffset": 0x1F if p else 0,
        "bits_uop_pdest": 0xFF if p else 0,
        "bits_uop_isRVC": 1 if p else 0,
        "bits_uop_rfWen": 1 if p else 0,
        "bits_uop_fpWen": 1 if p else 0,
        "bits_uop_vecWen": 1 if p else 0,
        "bits_uop_v0Wen": 1 if p else 0,
        "bits_uop_storeSetHit": 1 if p else 0,
        "bits_uop_loadWaitBit": 1 if p else 0,
        "bits_uop_loadWaitStrict": 1 if p else 0,
    }
    # Replay entries structurally force these exception bits to zero on enqueue.
    for bit in (3, 4, 5, 6, 7, 13, 15, 19, 21, 23):
        overrides[f"bits_uop_exceptionVec_{bit}"] = 0
    for cause in range(13):
        # cause_5 is a legal immediate-replay trigger; setting it in both
        # patterns lets every entry emit while the other cause bits toggle.
        overrides[f"bits_rep_info_cause_{cause}"] = (
            1 if (cause == 5 or p) else 0
        )
    return replay_ldin(
        env,
        lane,
        sched_index=slot,
        lq_value=lq,
        rob_value=rob,
        need_rep=1,
        vaddr=overrides["bits_vaddr"],
        mask=overrides["bits_mask"],
        fu_op=overrides["bits_uop_fuOpType"],
        aligned_type=overrides["bits_alignedType"],
        isvec=overrides["bits_isvec"],
        mshr_id=overrides["bits_rep_info_mshr_id"],
        handled_by_mshr=1,
        last_beat=overrides["bits_rep_info_last_beat"],
        tlb_id=overrides["bits_rep_info_tlb_id"],
        tlb_full=overrides["bits_rep_info_tlb_full"],
        special_mode_request=overrides["bits_specialModeRequest"],
        nc=overrides["bits_nc"],
        **overrides,
    )


@pytest.mark.scenario("S-REPLAY-ALLOC-EMIT")
@pytest.mark.scenario("S-REPLAY-FEEDBACK-RELEASE")
@pytest.mark.asyncio
async def test_replay_payload_toggle_sweep(env, ut_check):
    """Fill all 36 replay slots with complementary uop/cause payloads and emit."""
    for pattern in (0, 1):
        await env.reset()
        rob = payload(env, "rob_ctrl", {"headIsLoad": 0, "pendingPtr_value": 0xFF})
        ready = _ready_all(env, 1)
        await env.step({"rob_ctrl": rob, **ready})
        indices = []
        for slot in range(36):
            lane = slot % 3
            s = await env.step(
                {
                    "rob_ctrl": rob,
                    **ready,
                    f"lrqAlloc_{lane}": replay_alloc(
                        env,
                        lane,
                        lq_value=(((~slot) & 0x7F) if pattern else (slot & 0x7F)),
                        rob_value=(((~slot) & 0xFF) if pattern else (slot & 0xFF)),
                        lq_flag=pattern,
                        rob_flag=pattern,
                        rob_is_former=pattern,
                    ),
                }
            )
            indices.append(decode(env, s, f"lrqAllocIndex_{lane}")["index"])
        assert sorted(indices) == list(range(36)), f"alloc indices={indices}"
        ldin_by_slot = {}
        seen = set()
        extra = 0
        samples = []

        def check_outputs(snapshot):
            nonlocal extra
            for lane in range(3):
                out = decode(env, snapshot, f"replay_{lane}")
                if out["valid"] != 1:
                    continue
                slot = out["bits_replayQueueIdx"]
                if len(samples) < 6:
                    samples.append(
                        (slot, out["bits_uop_lqIdx_value"], out["bits_entrance"])
                    )
                if slot not in ldin_by_slot:
                    extra += 1
                    continue
                if slot in seen:
                    extra += 1
                    continue
                seen.add(slot)
                env.check_output_view(
                    ut_check,
                    "M-REPLAY-OUTPUT-IDENTITY",
                    f"replay_{lane}",
                    expected_replay_view(ldin_by_slot[slot], slot=slot),
                    snapshot,
                )

        for slot in range(36):
            lane = slot % 3
            ldin = _replay_pattern_ldin(env, lane, slot=slot, pattern=pattern)
            ldin_by_slot[slot] = ldin
            s = await env.step(
                {"rob_ctrl": rob, **ready, f"ldin_{lane}": ldin}
            )
            check_outputs(s)
        for _ in range(100):
            if len(seen) == 36:
                break
            s = await env.step({"rob_ctrl": rob, **ready})
            check_outputs(s)
        assert seen == set(range(36)), (
            f"pattern={pattern} missing replay outputs: "
            f"{sorted(set(range(36)) - seen)} extra={extra} samples={samples}"
        )
        returned_sum = 0
        for slot in range(36):
            lane = slot % 3
            ldin = ldin_by_slot[slot]
            fb = replay_ldin(
                env,
                lane,
                sched_index=slot,
                lq_value=ldin["bits_uop_lqIdx_value"],
                rob_value=ldin["bits_uop_robIdx_value"],
                need_rep=0,
                **{"bits_updateAddrValid": 0},
            )
            s = await env.step(
                {"rob_ctrl": rob, **ready, f"ldin_{lane}": fb}
            )
            returned_sum += decode(env, s, "lrqCreditUpdate")["returned"]
        for _ in range(4):
            s = await env.step({"rob_ctrl": rob, **ready})
            returned_sum += decode(env, s, "lrqCreditUpdate")["returned"]
            check_outputs(s)
        env.checker.check_value(
            ut_check,
            "M-REPLAY-RELEASE-ONCE",
            expected={"returned_sum": 36, "extra_outputs": 0},
            actual={"returned_sum": returned_sum, "extra_outputs": extra},
        )




@pytest.mark.asyncio
async def test_uncache_state1_flush_sweep(env):
    """Flush uncache entries stalled in state1 through a legal redirect.

    Only negative observations are asserted after the abort (no request and no
    exception output); the open FC-UNCACHE/FC-REDIR contract is not claimed.
    """
    for pattern in (0, 1):
        await env.reset()
        uready0 = {"uncache_req_ready": payload(env, "uncache_req_ready", {"ready": 0})}
        rob_val = 0xFF if pattern else 0x00
        rob = _rob_pattern(env, pattern, value=rob_val)
        lq_values = [(i * 7) % 120 for i in range(16)]
        ldins = {
            idx: _uncache_pattern_ldin(
                env,
                idx % 3,
                pattern=pattern,
                nc=1,
                mmio=0,
                lq=lq_values[idx],
                rob=rob_val,
            )
            for idx in range(16)
        }
        for start in range(0, 16, 3):
            upd = {"rob_ctrl": rob, **uready0}
            for lane in range(3):
                idx = start + lane
                if idx < 16:
                    upd[f"ldin_{lane}"] = ldins[idx]
            await env.step(upd)
        req_seen = False
        for _ in range(60):
            s = await env.step({"rob_ctrl": rob, **uready0})
            if decode(env, s, "uncache_req")["valid"] == 1:
                req_seen = True
                break
        assert req_seen, "no state1 request appeared before redirect"
        red = payload(
            env,
            "redirect",
            {
                "valid": 1,
                "bits_level": 1,
                "bits_robIdx_flag": pattern,
                "bits_robIdx_isFormer": pattern,
                "bits_robIdx_value": rob_val,
            },
        )
        await env.step({"rob_ctrl": rob, **uready0, "redirect": red})
        for _ in range(6):
            s = await env.step({"rob_ctrl": rob, **uready0})
            assert decode(env, s, "exceptionInfo")["valid"] == 0


@pytest.mark.scenario("S-VLQ-WRAP120")
@pytest.mark.asyncio
async def test_vlq_payload_toggle_sweep(env, ut_check):
    """Allocate/commit all 120 VLQ entries with complementary robIdx payloads."""
    for pattern in (0, 1):
        await env.reset()
        rob_val = 0xFF if pattern else 0x00
        for base in range(0, 120, 8):
            upd = {}
            for lane in range(8):
                lq = base + lane
                if lq < 120:
                    upd[f"enq_req_{lane}"] = enq_req(
                        env,
                        lane,
                        bits_lqIdx_value=lq,
                        bits_robIdx_value=rob_val,
                        bits_robIdx_flag=pattern,
                        bits_robIdx_isFormer=pattern,
                        bits_numLsElem=1,
                    )
            await env.step(upd)
        beats = []
        redirects = 0
        stalls = 0

        def record(snap):
            nonlocal redirects, stalls
            lq = decode(env, snap, "lqDeq")
            ptr = decode(env, snap, "lqDeqPtr")
            if lq["valid"] == 1:
                beats.append((snap, lq, ptr))
            redirects += decode(env, snap, "lqRedirect")["valid"]
            stalls += decode(env, snap, "lqRecoverStall")["recoverStall"]

        last = None
        for start in range(0, 120, 3):
            upd = {}
            for lane in range(3):
                lq = start + lane
                if lq < 120:
                    upd[f"ldin_{lane}"] = ldin_commit(
                        env, lane, bits_uop_lqIdx_value=lq, bits_schedIndex=63
                    )
            last = await env.step(upd)
            record(last)
            last = await env.step({})
            record(last)
        for _ in range(10):
            last = await env.step({})
            record(last)
        bits = sum(lq["bits"] for _s, lq, _p in beats)
        zero_bits = sum(1 for _s, lq, _p in beats if lq["bits"] == 0)
        final_ptr = decode(env, last, "lqDeqPtr")
        env.checker.check_value(
            ut_check,
            "M-VLQ-WRAP-CONSERVE",
            expected={
                "bits": 120,
                "zero_bits": 0,
                "final_ptr_flag": 1,
                "final_ptr_value": 0,
                "redirects": 0,
                "stalls": 0,
            },
            actual={
                "bits": bits,
                "zero_bits": zero_bits,
                "final_ptr_flag": final_ptr["flag"],
                "final_ptr_value": final_ptr["value"],
                "redirects": redirects,
                "stalls": stalls,
            },
        )


@pytest.mark.asyncio
async def test_vlq_inflight_redirect_sweep(env):
    """Cancel in-flight VLQ entries with legal redirects to hit cancel paths.

    Only conservation/no-ghost invariants are asserted; the deferred FC-REDIR
    contract is not claimed as verified.
    """
    for cut in (0x0F, 0x10, 0x11, 0x13, 0x15, 0x17):
        await env.reset()
        upd = {
            f"enq_req_{lane}": enq_req(
                env, lane, bits_lqIdx_value=lane, bits_robIdx_value=0x10 + lane
            )
            for lane in range(8)
        }
        await env.step(upd)
        red = payload(
            env,
            "redirect",
            {
                "valid": 1,
                "bits_level": 0,
                "bits_robIdx_flag": 0,
                "bits_robIdx_isFormer": 0,
                "bits_robIdx_value": cut,
            },
        )
        await env.step({"redirect": red})
        ghost = 0
        for _ in range(6):
            s = await env.step({})
            ghost += decode(env, s, "lqDeq")["valid"]
        assert ghost == 0, f"cut={cut:#x} produced ghost lqDeq"
    # Full-capacity cancel: all 120 entries with robIdx 1..120 and redirect 0
    # marks every entry cancelled for a cycle (toggles every needCancel bit).
    await env.reset()
    for base in range(0, 120, 8):
        upd = {}
        for lane in range(8):
            i = base + lane
            if i < 120:
                upd[f"enq_req_{lane}"] = enq_req(
                    env,
                    lane,
                    bits_lqIdx_value=i,
                    bits_robIdx_value=i + 1,
                )
        await env.step(upd)
    red_all = payload(
        env,
        "redirect",
        {
            "valid": 1,
            "bits_level": 0,
            "bits_robIdx_flag": 0,
            "bits_robIdx_isFormer": 0,
            "bits_robIdx_value": 0,
        },
    )
    await env.step({"redirect": red_all})
    ghost = 0
    for _ in range(8):
        s = await env.step({})
        ghost += decode(env, s, "lqDeq")["valid"]
    assert ghost == 0, "full-capacity redirect produced ghost lqDeq"


@pytest.mark.asyncio
async def test_raw_payload_toggle_sweep(env, ut_check):
    """Fill all 56 RAW entries with complementary paddr/mask/uop payloads."""
    for pattern in (0, 1):
        await env.reset()
        await env.step({})
        await env.step({})
        paddr = MASK48 if pattern else 0
        mask = 0xFFFE if pattern else 0x0001
        rob = 0xFF if pattern else 0x00
        sq = 0x3F if pattern else 0x00
        sq_first = 0 if pattern else 1
        sq_second = 1 if pattern else 0
        ftq_v = 0x3F if pattern else 0
        ftq_o = 0x1F if pattern else 0
        for k in range(56):
            lane = k % 3
            q = raw_query(
                env,
                lane,
                req_bits_sqIdx_value=sq,
                req_bits_sqIdx_first_flag=sq_first,
                req_bits_sqIdx_second_flag=sq_second,
                req_bits_robIdx_value=rob,
                req_bits_robIdx_flag=pattern,
                req_bits_robIdx_isFormer=pattern,
                req_bits_paddr=paddr,
                req_bits_mask=mask,
                req_bits_dataValid=1,
                req_bits_ftqPtr_flag=pattern,
                req_bits_ftqPtr_value=ftq_v,
                req_bits_ftqOffset=ftq_o,
                req_bits_isRVC=pattern,
            )
            snap = await env.step(
                {f"rawNukeQuery_req_{lane}": q, "sq": sq_state(env, st_ptr_value=0)}
            )
            ready = decode(env, snap, f"rawNukeQuery_resp_{lane}")["req_ready"]
            assert ready == 1, f"pattern={pattern} RAW slot {k} not accepted"
        # Observe no unexpected rollback pulses while idle.
        for _ in range(3):
            await env.step({})


@pytest.mark.scenario("S-RAR-RECORD-QUERY-HIT")
@pytest.mark.asyncio
async def test_rar_full_toggle_sweep(env, ut_check):
    """Allocate all 96 RAR entries with complementary paddr payloads and release."""
    for pattern in (0, 1):
        await env.reset()
        ledger = RarLedger()
        pat = PAT_B if pattern else PAT_A
        for idx in range(1, 97):
            lane = idx % 3
            paddr = (((0x8000 + idx) << 6) ^ pat) & MASK48
            req = rar_req(
                env,
                lane,
                req_bits_lqIdx_value=idx,
                req_bits_lqIdx_flag=pattern,
                req_bits_robIdx_value=(0xFF if pattern else 0x00),
                req_bits_robIdx_flag=pattern,
                req_bits_robIdx_isFormer=pattern,
                req_bits_paddr=paddr,
                req_bits_dataValid=idx & 1,
                req_bits_nc=(idx >> 2) & 1,
            )
            _req_snap, resp_snap, exp = await rar_cycle(env, ledger, {lane: req})
            assert exp[lane]["observed_ready"] == 1, (
                f"pattern={pattern} RAR idx {idx} lane {lane} not accepted"
            )
            env.check_output_view(
                ut_check,
                "M-RAR-MISS-NONUKE",
                f"rarNukeQuery_resp_{lane}",
                {"req_ready": 1, "resp_valid": 1, "resp_bits_nuke": 0},
                resp_snap,
            )
        released = set()
        for rec in list(ledger.records):
            paddr = rec["paddr"]
            if paddr in released:
                continue
            released.add(paddr)
            await rar_release_step(env, ledger, paddr)
