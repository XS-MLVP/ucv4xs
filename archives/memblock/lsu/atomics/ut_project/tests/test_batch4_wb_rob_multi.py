"""Batch 4 scenario: AMOCAS multi-beat ROB writeback counts, fields and idle."""

import pytest

from ut_project.env import (
    AMO_OPCODE_CAS,
    SIZE_B,
    SIZE_D,
    SIZE_H,
    SIZE_Q,
    SIZE_W,
    StaRequest,
    StdRequest,
    encode_fu_op_type,
    encode_std_fu_op_type,
    logic_int,
)
from ut_project.tests.scenario_helpers import (
    EXCEPTION_BITS,
    Trace,
    dcache_resp,
    dtlb_resp,
    program_trigger,
    pulse_redirect,
    result_events,
    run_checks,
    set_controls,
    standard_tx,
)

ROB_KEYS = (
    "robIdx_flag", "robIdx_value", "robIdx_isFormer", "trigger", "isMMIO",
    *[f"exceptionVec_{b}" for b in EXCEPTION_BITS],
)


def _rob_proj(event):
    return {k: event.get(k) for k in ROB_KEYS}


def _expected_fields(rob, trigger_val, is_mmio, bits):
    return {
        "robIdx_flag": rob[0],
        "robIdx_value": rob[1],
        "robIdx_isFormer": rob[2],
        "trigger": trigger_val,
        "isMMIO": is_mmio,
        **{f"exceptionVec_{b}": bits.get(b, 0) for b in EXCEPTION_BITS},
    }


def _result_cycle_maps(result):
    ready = {}
    rob_valid = {}
    for rec in result.cycles:
        ready[rec.cycle] = logic_int(rec.outputs["in_ready"], "in_ready")
        rob_valid[rec.cycle] = logic_int(
            rec.outputs["toRob_valid"], "toRob_valid",
        )
    return ready, rob_valid


async def _run_cas_nonq(env, *, label, size, src0, paddr, data, rob, pdest,
                        normal, pbmt=0, exc=None, trigger=False,
                        bits=None, is_mmio=0, trigger_val=0xF, seed=0):
    exc = exc or {}
    bits = bits or {}
    if trigger:
        set_controls(env, trigger_enable_0=1)
        await program_trigger(
            env, 0, match_type=0, select=0, action=1, chain=0,
            store=1, load=1, tdata2=src0,
        )
    else:
        set_controls(env)
    await pulse_redirect(env)
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, size), src0=src0,
        rob_idx_flag=rob[0], rob_idx_value=rob[1],
        rob_idx_is_former=rob[2], pdest=pdest,
    )
    rd_l = 0x0F1E2D3C4B5A6978 ^ (seed * 0x0101010101010101)
    rs2_l = 0x8796A5B4C3D2E1F0 ^ (seed * 0x1111111111111111)
    result = await standard_tx(
        env, sta,
        stds=[
            StdRequest(lane=0, uop_idx=0, src0=rd_l, delay_cycles=0),
            StdRequest(lane=1, uop_idx=1, src0=rs2_l, delay_cycles=0),
        ],
        dtlb=[dtlb_resp(paddr=paddr, fullva=src0, pbmt=pbmt, **exc)],
        dcache=[dcache_resp(data=data, id=0)],
    )
    ev = result_events(result)
    ready, rob_valid = _result_cycle_maps(result)
    expected_cycles = [8, 9] if normal else [5, 6]
    exp_fields = _expected_fields(rob, trigger_val, is_mmio, bits)
    return {
        "label": label,
        "normal": normal,
        "exp_count": 2,
        "exp_cycles": expected_cycles,
        "exp_to_int_count": 1,
        "exp_dcache_hs": 1 if normal else 0,
        "exp_fields": exp_fields,
        "act_events": [e for e in ev["to_rob"]],
        "act_cycles": [e["cycle"] for e in ev["to_rob"]],
        "act_to_int_count": len(ev["to_int_rf"]),
        "act_dcache_hs": len(ev["dcache_hs"]),
        "act_completed": ev["completed"],
        "ready": ready,
        "rob_valid": rob_valid,
    }


async def _run_casq(env, *, label, src0, paddr, data, rob, pdest1, pdest2,
                    normal, pbmt=0, exc=None, trigger=False,
                    trigger_action=1, can_raise=0, bits=None, is_mmio=0,
                    trigger_val=0xF, total_cycles=15):
    exc = exc or {}
    bits = bits or {}
    if trigger:
        set_controls(
            env, trigger_enable_0=1,
            trigger_can_raise_bp_exp=can_raise,
        )
        await program_trigger(
            env, 0, match_type=0, select=0, action=trigger_action, chain=0,
            store=1, load=1, tdata2=src0,
        )
    else:
        set_controls(env)
    await pulse_redirect(env)
    sta1 = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, SIZE_Q, uop_idx=0),
        src0=src0, rob_idx_flag=rob[0], rob_idx_value=rob[1],
        rob_idx_is_former=rob[2], pdest=pdest1,
    )
    sta2 = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, SIZE_Q, uop_idx=2),
        src0=0x7777, rob_idx_flag=1 ^ rob[0],
        rob_idx_value=(rob[1] + 1) & 0xFF,
        rob_idx_is_former=1 ^ rob[2], pdest=pdest2,
    )

    def _sta_upd(sta):
        return {
            "in_valid": 1, "in_fuOpType": sta.fu_op_type,
            "in_src0": sta.src0, "in_robIdx_flag": sta.rob_idx_flag,
            "in_robIdx_value": sta.rob_idx_value,
            "in_robIdx_isFormer": sta.rob_idx_is_former,
            "in_pdest": sta.pdest,
        }

    std_vals = (
        (0x1111111111111111, 0x2222222222222222,
         0x3333333333333333, 0x4444444444444444)
    )
    trace = Trace(env)
    for cycle in range(1, total_cycles + 1):
        upd = {}
        if trigger:
            upd.update({
                "trigger_enable_0": 1,
                "trigger_enable_1": 0,
                "trigger_enable_2": 0,
                "trigger_enable_3": 0,
                "trigger_can_raise_bp_exp": can_raise,
                "trigger_debug_mode": 0,
            })
        if cycle == 1:
            upd.update(_sta_upd(sta1))
        if cycle == 2:
            upd.update(_sta_upd(sta2))
            for lane, uop_idx in ((0, 0), (1, 1)):
                upd.update({
                    f"store{lane}_valid": 1,
                    f"store{lane}_fuOpType": encode_std_fu_op_type(uop_idx),
                    f"store{lane}_src0": std_vals[uop_idx],
                })
        if cycle == 3:
            for lane, uop_idx in ((0, 2), (1, 3)):
                upd.update({
                    f"store{lane}_valid": 1,
                    f"store{lane}_fuOpType": encode_std_fu_op_type(uop_idx),
                    f"store{lane}_src0": std_vals[uop_idx],
                })
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                "dtlb_resp_fullva": src0, "dtlb_resp_pbmt": pbmt, **exc,
            })
        if normal and cycle == 6:
            upd.update({
                "dcache_resp_valid": 1, "dcache_resp_data": data,
                "dcache_resp_id": 0,
            })
        await trace.step(**upd)
    h = trace.harvest()
    by_cycle = {o["cycle"]: o for o in h["outputs"]}
    expected_cycles = [8, 9, 10, 11] if normal else [5, 6, 7, 8]
    exp_fields = _expected_fields(rob, trigger_val, is_mmio, bits)
    return {
        "label": label,
        "normal": normal,
        "exp_count": 4,
        "exp_cycles": expected_cycles,
        "exp_to_int_count": 2,
        "exp_dcache_hs": 1 if normal else 0,
        "exp_fields": exp_fields,
        "act_events": list(h["to_rob"]),
        "act_cycles": [e["cycle"] for e in h["to_rob"]],
        "act_to_int_count": len(h["to_int_rf"]),
        "act_dcache_hs": len(h["dcache_hs"]),
        "act_completed": (
            h["ready_by_cycle"][total_cycles] == 1 and
            len(h["to_rob"]) == 4
        ),
        "ready": h["ready_by_cycle"],
        "rob_valid": {
            c: by_cycle[c]["toRob_valid"] for c in by_cycle
        },
        "total": total_cycles,
    }


@pytest.mark.asyncio
@pytest.mark.scenario("S-WB-ROB-MULTI")
async def test_scenario_wb_rob_multi(env, ut_check):
    """S-WB-ROB-MULTI (COUNT, STABLE, IDLE)."""

    nonq_specs = [
        dict(label="cas_b_normal", size=SIZE_B, src0=0x59005,
             paddr=0x69003, rob=(1, 0x21, 0), pdest=0x21, normal=True),
        dict(label="cas_b_exc_trigger", size=SIZE_B, src0=0x59015,
             paddr=0x69015, rob=(0, 0x22, 1), pdest=0x22, normal=False,
             trigger=True, bits={3: 1}, trigger_val=1, is_mmio=0),
        dict(label="cas_h_normal", size=SIZE_H, src0=0x59102,
             paddr=0x69102, rob=(1, 0x23, 1), pdest=0x23, normal=True),
        dict(label="cas_h_exc_tlb_pf", size=SIZE_H, src0=0x59202,
             paddr=0x69202, rob=(0, 0x24, 0), pdest=0x24, normal=False,
             exc={"pf_st": 1}, bits={15: 1}, trigger_val=0xF, is_mmio=0),
        dict(label="cas_w_normal", size=SIZE_W, src0=0x59304,
             paddr=0x69304, rob=(1, 0x25, 0), pdest=0x25, normal=True),
        dict(label="cas_w_exc_misalign", size=SIZE_W, src0=0x59402,
             paddr=0x69402, rob=(0, 0x26, 1), pdest=0x26, normal=False,
             bits={6: 1}, trigger_val=0xF, is_mmio=0),
        dict(label="cas_d_normal", size=SIZE_D, src0=0x59508,
             paddr=0x69508, rob=(1, 0x27, 0), pdest=0x27, normal=True),
        dict(label="cas_d_exc_pbmt2", size=SIZE_D, src0=0x59608,
             paddr=0x69608, rob=(0, 0x28, 1), pdest=0x28, normal=False,
             pbmt=2, bits={7: 1}, trigger_val=0xF, is_mmio=1),
    ]
    records = []
    for idx, spec in enumerate(nonq_specs):
        data = (
            ((0x1122334455667788 ^ (idx * 0x0101010101010101)) << 64)
            | (0x99AABBCCDDEEFF00 ^ (idx * 0x1111111111111111))
        ) & ((1 << 128) - 1)
        rec = await _run_cas_nonq(
            env, label=spec["label"], size=spec["size"],
            src0=spec["src0"], paddr=spec["paddr"], data=data,
            rob=spec["rob"], pdest=spec["pdest"], normal=spec["normal"],
            pbmt=spec.get("pbmt", 0), exc=spec.get("exc"),
            trigger=spec.get("trigger", False), bits=spec.get("bits"),
            is_mmio=spec.get("is_mmio", 0),
            trigger_val=spec.get("trigger_val", 0xF), seed=idx,
        )
        records.append(rec)

    q_specs = [
        dict(label="cas_q_normal", src0=0x59700, paddr=0x69700,
             rob=(1, 0x31, 0), pdest1=0x41, pdest2=0x42, normal=True,
             bits={}, trigger_val=0xF, is_mmio=0, total_cycles=15),
        dict(label="cas_q_exc_pbmt2", src0=0x59800, paddr=0x69800,
             rob=(0, 0x32, 1), pdest1=0x43, pdest2=0x44, normal=False,
             pbmt=2, bits={7: 1}, trigger_val=0xF, is_mmio=1,
             total_cycles=13),
        dict(label="cas_q_exc_trigger", src0=0x59900, paddr=0x69900,
             rob=(1, 0x33, 1), pdest1=0x45, pdest2=0x46, normal=False,
             trigger=True, trigger_action=0, can_raise=1,
             bits={3: 1}, trigger_val=0xA, is_mmio=0, total_cycles=13),
    ]
    for idx, spec in enumerate(q_specs):
        data = (
            ((0xCAFEBABE01234567 ^ (idx * 0x0101010101010101)) << 64)
            | (0x8BADF00D89ABCDEF ^ (idx * 0x1111111111111111))
        ) & ((1 << 128) - 1)
        rec = await _run_casq(
            env, label=spec["label"], src0=spec["src0"],
            paddr=spec["paddr"], data=data, rob=spec["rob"],
            pdest1=spec["pdest1"], pdest2=spec["pdest2"],
            normal=spec["normal"], pbmt=spec.get("pbmt", 0),
            trigger=spec.get("trigger", False),
            trigger_action=spec.get("trigger_action", 1),
            can_raise=spec.get("can_raise", 0),
            bits=spec.get("bits"), is_mmio=spec.get("is_mmio", 0),
            trigger_val=spec["trigger_val"],
            total_cycles=spec["total_cycles"],
        )
        records.append(rec)

    exp_count, act_count = [], []
    exp_stable, act_stable = [], []
    exp_idle, act_idle = [], []
    for rec in records:
        label = rec["label"]
        exp_count.append({
            "case": label,
            "to_rob_count": rec["exp_count"],
            "to_rob_cycles": rec["exp_cycles"],
            "to_int_rf_count": rec["exp_to_int_count"],
            "dcache_hs_count": rec["exp_dcache_hs"],
            "completed": True,
        })
        act_count.append({
            "case": label,
            "to_rob_count": len(rec["act_events"]),
            "to_rob_cycles": rec["act_cycles"],
            "to_int_rf_count": rec["act_to_int_count"],
            "dcache_hs_count": rec["act_dcache_hs"],
            "completed": rec["act_completed"],
        })
        exp_beats = [dict(rec["exp_fields"]) for _ in range(rec["exp_count"])]
        act_beats = [_rob_proj(e) for e in rec["act_events"]]
        exp_stable.append({
            "case": label,
            "rob_beats": exp_beats,
            "all_beats_equal": True,
        })
        act_stable.append({
            "case": label,
            "rob_beats": act_beats,
            "all_beats_equal": (
                bool(act_beats) and all(b == act_beats[0] for b in act_beats)
            ),
        })
        last = rec["exp_cycles"][-1]
        if "total" in rec:
            ready_after = rec["ready"].get(last + 1)
            rob_after = rec["rob_valid"].get(last + 1)
            no_extra = (
                len(rec["act_events"]) == rec["exp_count"] and
                rec["act_cycles"] == rec["exp_cycles"] and
                all(
                    rec["rob_valid"].get(c, 0) == 0
                    for c in rec["rob_valid"]
                    if c not in rec["exp_cycles"]
                )
            )
        else:
            ready_after = rec["ready"].get(last + 1)
            rob_after = rec["rob_valid"].get(last + 1)
            no_extra = (
                len(rec["act_events"]) == rec["exp_count"] and
                rec["act_cycles"] == rec["exp_cycles"]
            )
        exp_idle.append({
            "case": label,
            "last_to_rob_cycle": last,
            "ready_after_last": 1,
            "to_rob_valid_after_last": 0,
            "no_extra_to_rob": True,
        })
        act_idle.append({
            "case": label,
            "last_to_rob_cycle": (
                rec["act_cycles"][-1] if rec["act_cycles"] else None
            ),
            "ready_after_last": ready_after,
            "to_rob_valid_after_last": rob_after,
            "no_extra_to_rob": no_extra,
        })
    run_checks(ut_check, [
        ("M-WB-ROB-MULTI-COUNT", exp_count, act_count),
        ("M-WB-ROB-MULTI-STABLE", exp_stable, act_stable),
        ("M-WB-ROB-MULTI-IDLE", exp_idle, act_idle),
    ])
