"""Batch 2 scenarios: redirect exception info, reset idle and reset clear."""

import pytest

from ut_project.env import (
    AMO_OPCODE_ADD,
    AMO_OPCODE_LR,
    SIZE_W,
    StaRequest,
    StdRequest,
    encode_fu_op_type,
    encode_std_fu_op_type,
)
from ut_project.tests.scenario_helpers import (
    EXCEPTION_BITS,
    Trace,
    dcache_resp,
    dtlb_resp,
    oracle_to_int_data,
    result_events,
    set_controls,
    standard_tx,
)


def _excinfo_proj(event):
    keys = ("robIdx_flag", "robIdx_value", "robIdx_isFormer",
            "vaddr", "gpaddr", "is_vs_nonleaf",
            *[f"exceptionVec_{b}" for b in EXCEPTION_BITS])
    return {k: event.get(k) for k in keys}


async def _run_redirect_case(env, *, op, src0, paddr, rob, pdest, exc,
                             gpaddr, is_vs_nonleaf, redirect_cycle,
                             total_cycles, with_std=False):
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(op, SIZE_W), src0=src0,
        rob_idx_flag=rob[0], rob_idx_value=rob[1], rob_idx_is_former=rob[2],
        pdest=pdest,
    )
    trace = Trace(env)
    for cycle in range(1, total_cycles + 1):
        upd = {}
        if cycle == 1:
            upd.update({
                "in_valid": 1, "in_fuOpType": sta.fu_op_type,
                "in_src0": sta.src0, "in_robIdx_flag": sta.rob_idx_flag,
                "in_robIdx_value": sta.rob_idx_value,
                "in_robIdx_isFormer": sta.rob_idx_is_former,
                "in_pdest": sta.pdest,
            })
        if cycle == 2 and with_std:
            upd.update({
                "store0_valid": 1, "store0_fuOpType": encode_std_fu_op_type(0),
                "store0_src0": 0x1122334455667788,
            })
        if cycle == 3:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                "dtlb_resp_fullva": src0, "dtlb_resp_gpaddr": gpaddr,
                "dtlb_resp_is_vs_nonleaf": is_vs_nonleaf,
                "dtlb_resp_pbmt": 0,
                **{f"dtlb_resp_{k}": v for k, v in exc.items()},
            })
        if cycle == redirect_cycle:
            upd["redirect_valid"] = 1
        await trace.step(**upd)
    return trace.harvest(), sta


@pytest.mark.asyncio
@pytest.mark.scenario("S-REDIRECT-EXINFO")
async def test_scenario_redirect_exinfo(env, ut_check):
    """S-REDIRECT-EXINFO (SET, CLEAR, BITS)."""

    cases = [
        dict(name="tlb_pf_lr", op=AMO_OPCODE_LR, src0=0x20004, paddr=0x30004,
             rob=(1, 0x31, 0), pdest=0x61, exc={"pf_ld": 1},
             gpaddr=0x123456789ABCDEF0, is_vs_nonleaf=1,
             redirect_cycle=8, total_cycles=12, with_std=False,
             bits={13: 1}),
        dict(name="align_nonlr", op=AMO_OPCODE_ADD, src0=0x21002, paddr=0x31000,
             rob=(0, 0x32, 1), pdest=0x62, exc={},
             gpaddr=0x0102030405060708, is_vs_nonleaf=0,
             redirect_cycle=5, total_cycles=10, with_std=True,
             bits={6: 1}),
    ]
    exp_set, act_set = [], []
    exp_clear, act_clear = [], []
    exp_bits, act_bits = [], []
    for case in cases:
        h, sta = await _run_redirect_case(
            env, op=case["op"], src0=case["src0"], paddr=case["paddr"],
            rob=case["rob"], pdest=case["pdest"], exc=case["exc"],
            gpaddr=case["gpaddr"], is_vs_nonleaf=case["is_vs_nonleaf"],
            redirect_cycle=case["redirect_cycle"],
            total_cycles=case["total_cycles"], with_std=case["with_std"],
        )
        valid_cycles = list(range(5, case["redirect_cycle"] + 1))
        exc_cycles = [e["cycle"] for e in h["excinfo"]]
        label = case["name"]
        exp_set.append({
            "case": label,
            "excinfo_valid_cycles": valid_cycles,
            "to_rob_cycles": [5], "to_int_rf_cycles": [5],
            "idle_after": 1,
        })
        act_set.append({
            "case": label,
            "excinfo_valid_cycles": exc_cycles,
            "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
            "to_int_rf_cycles": [e["cycle"] for e in h["to_int_rf"]],
            "idle_after": h["ready_by_cycle"][case["total_cycles"]],
        })
        by_cycle = {o["cycle"]: o["excinfo_valid"] for o in h["outputs"]}
        r = case["redirect_cycle"]
        exp_clear.append({
            "case": label,
            "redirect_cycle": r,
            "valid_at_redirect_cycle": 1,
            "valid_at_next_cycle": 0,
            "valid_after_all_zero": True,
        })
        act_clear.append({
            "case": label,
            "redirect_cycle": r,
            "valid_at_redirect_cycle": by_cycle[r],
            "valid_at_next_cycle": by_cycle.get(r + 1),
            "valid_after_all_zero": all(
                by_cycle[c] == 0 for c in range(r + 1, case["total_cycles"] + 1)
            ),
        })
        exp_bits.append({
            "case": label,
            "robIdx_flag": case["rob"][0],
            "robIdx_value": case["rob"][1],
            "robIdx_isFormer": case["rob"][2],
            "vaddr": case["src0"],
            "gpaddr": case["gpaddr"],
            "is_vs_nonleaf": case["is_vs_nonleaf"],
            **{f"exceptionVec_{b}": case["bits"].get(b, 0)
               for b in EXCEPTION_BITS},
            "stable_while_valid": True,
        })
        first = _excinfo_proj(h["excinfo"][0]) if h["excinfo"] else {}
        stable = bool(h["excinfo"]) and all(
            _excinfo_proj(e) == first for e in h["excinfo"]
        )
        act_bits.append({
            "case": label,
            "robIdx_flag": first.get("robIdx_flag"),
            "robIdx_value": first.get("robIdx_value"),
            "robIdx_isFormer": first.get("robIdx_isFormer"),
            "vaddr": first.get("vaddr"),
            "gpaddr": first.get("gpaddr"),
            "is_vs_nonleaf": first.get("is_vs_nonleaf"),
            **{f"exceptionVec_{b}": first.get(f"exceptionVec_{b}")
               for b in EXCEPTION_BITS},
            "stable_while_valid": stable,
        })

    # Post-redirect normal transaction must complete with no stale exception.
    set_controls(env)
    norm_sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, SIZE_W),
        src0=0x22004, rob_idx_flag=0, rob_idx_value=0x33,
        rob_idx_is_former=0, pdest=0x63,
    )
    result = await standard_tx(
        env, norm_sta,
        dtlb=[dtlb_resp(paddr=0x32004, fullva=0x22004)],
        dcache=[dcache_resp(data=0x1122334455667788)],
    )
    ev = result_events(result)
    exp_clear.append({
        "case": "normal_after_redirect",
        "completed": True, "to_rob": 1, "to_int_rf": 1,
        "excinfo_count": 0,
    })
    act_clear.append({
        "case": "normal_after_redirect",
        "completed": ev["completed"],
        "to_rob": len(ev["to_rob"]),
        "to_int_rf": len(ev["to_int_rf"]),
        "excinfo_count": len(ev["excinfo"]),
    })
    ut_check("M-REDIRECT-SET", expected=exp_set, actual=act_set)
    ut_check("M-REDIRECT-CLEAR", expected=exp_clear, actual=act_clear)
    ut_check("M-REDIRECT-BITS", expected=exp_bits, actual=act_bits)


@pytest.mark.asyncio
@pytest.mark.scenario("S-RESET-IDLE")
async def test_scenario_reset_idle(env, ut_check):
    """S-RESET-IDLE (IDLE-OUT, FIRST-TXN)."""

    src0, paddr = 0x26004, 0x36000
    rob = (0, 0x51, 1)
    pdest, data = 0x91, 0x112233445566778899AABBCCDDEEFF00
    std_val = 0xDEADBEEFCAFEBABE
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_ADD, SIZE_W),
        src0=src0, rob_idx_flag=rob[0], rob_idx_value=rob[1],
        rob_idx_is_former=rob[2], pdest=pdest,
    )
    trace = Trace(env)
    for cycle in range(1, 18):
        upd = {}
        if cycle == 2:
            upd["reset"] = 1
        elif cycle == 3:
            upd["reset"] = 1
        elif cycle == 4:
            upd["reset"] = 1
        if cycle == 7:
            upd.update({
                "in_valid": 1, "in_fuOpType": sta.fu_op_type,
                "in_src0": sta.src0, "in_robIdx_flag": sta.rob_idx_flag,
                "in_robIdx_value": sta.rob_idx_value,
                "in_robIdx_isFormer": sta.rob_idx_is_former,
                "in_pdest": sta.pdest,
            })
        if cycle == 8:
            upd.update({
                "store0_valid": 1, "store0_fuOpType": encode_std_fu_op_type(0),
                "store0_src0": std_val,
            })
        if cycle == 9:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                "dtlb_resp_fullva": src0, "dtlb_resp_pbmt": 0,
            })
        if cycle == 12:
            upd.update({"dcache_resp_valid": 1, "dcache_resp_data": data,
                        "dcache_resp_id": 0})
        await trace.step(**upd)
    h = trace.harvest()

    keys = ("in_ready", "dtlb_req_valid", "dcache_req_valid",
            "toRob_valid", "toIntRf_valid", "excinfo_valid", "feedback_valid")
    exp_out = {
        str(c): {
            "in_ready": 1, "dtlb_req_valid": 0, "dcache_req_valid": 0,
            "toRob_valid": 0, "toIntRf_valid": 0, "excinfo_valid": 0,
            "feedback_valid": 0,
        } for c in range(1, 7)
    }
    act_out = {
        str(o["cycle"]): {k: o[k] for k in keys}
        for o in h["outputs"] if o["cycle"] <= 6
    }
    ut_check("M-RESET-IDLE-OUT", expected=exp_out, actual=act_out)

    exp_first = {
        "accept_cycles": [7],
        "std_cycles": [8],
        "dtlb_req_cycles": [8, 9],
        "dcache_handshake_cycles": [11],
        "to_rob_cycles": [14],
        "to_int_rf_cycles": [14],
        "to_rob_count": 1, "to_int_rf_count": 1,
        "excinfo_cycles": [],
        "writeback_data": oracle_to_int_data(data, SIZE_W, paddr, False),
        "idle_after": 1,
    }
    act_first = {
        "accept_cycles": [e["cycle"] for e in h["accepts"]],
        "std_cycles": [e["cycle"] for e in h["std_sent"]],
        "dtlb_req_cycles": [e["cycle"] for e in h["dtlb_req"]],
        "dcache_handshake_cycles": [e["cycle"] for e in h["dcache_hs"]],
        "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
        "to_int_rf_cycles": [e["cycle"] for e in h["to_int_rf"]],
        "to_rob_count": len(h["to_rob"]),
        "to_int_rf_count": len(h["to_int_rf"]),
        "excinfo_cycles": [e["cycle"] for e in h["excinfo"]],
        "writeback_data": h["to_int_rf"][0]["data"] if h["to_int_rf"] else None,
        "idle_after": h["ready_by_cycle"][17],
    }
    ut_check("M-RESET-FIRST-TXN", expected=exp_first, actual=act_first)


@pytest.mark.asyncio
@pytest.mark.scenario("S-RESET-CLEAR")
async def test_scenario_reset_clear(env, ut_check):
    """S-RESET-CLEAR (XTVAL-CLEAR, TRIGGER-CLEAR, NO-STALE-EXC)."""

    trigger_addr = 0x1C000
    rob_pre = (1, 0x41, 0)
    rob_post = (0, 0x42, 1)
    pre_paddr, post_paddr = 0x2C000, 0x2D000
    gpaddr_pre = 0x1111222233334444
    pre_sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, SIZE_W),
        src0=trigger_addr, rob_idx_flag=rob_pre[0],
        rob_idx_value=rob_pre[1], rob_idx_is_former=rob_pre[2], pdest=0x71,
    )
    post_sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, SIZE_W),
        src0=trigger_addr, rob_idx_flag=rob_post[0],
        rob_idx_value=rob_post[1], rob_idx_is_former=rob_post[2], pdest=0x72,
    )
    post_data = 0x1122334455667788
    trace = Trace(env)
    for cycle in range(1, 22):
        upd = {}
        if cycle == 1:
            upd.update({
                "trigger_update_valid": 1, "trigger_update_addr": 0,
                "trigger_update_matchType": 0, "trigger_update_select": 0,
                "trigger_update_action": 1, "trigger_update_chain": 0,
                "trigger_update_store": 1, "trigger_update_load": 1,
                "trigger_update_tdata2": trigger_addr,
                "trigger_enable_0": 1,
            })
        elif cycle <= 8:
            upd["trigger_enable_0"] = 1
            if cycle == 2:
                upd.update({
                    "in_valid": 1, "in_fuOpType": pre_sta.fu_op_type,
                    "in_src0": pre_sta.src0,
                    "in_robIdx_flag": pre_sta.rob_idx_flag,
                    "in_robIdx_value": pre_sta.rob_idx_value,
                    "in_robIdx_isFormer": pre_sta.rob_idx_is_former,
                    "in_pdest": pre_sta.pdest,
                })
            if cycle == 4:
                upd.update({
                    "dtlb_resp_valid": 1, "dtlb_resp_paddr": pre_paddr,
                    "dtlb_resp_fullva": trigger_addr,
                    "dtlb_resp_gpaddr": gpaddr_pre,
                    "dtlb_resp_is_vs_nonleaf": 1,
                    "dtlb_resp_pf_ld": 1,
                })
        else:
            upd["trigger_enable_0"] = 0
        if cycle in (9, 10):
            upd["reset"] = 1
        if cycle == 12:
            upd.update({
                "in_valid": 1, "in_fuOpType": post_sta.fu_op_type,
                "in_src0": post_sta.src0,
                "in_robIdx_flag": post_sta.rob_idx_flag,
                "in_robIdx_value": post_sta.rob_idx_value,
                "in_robIdx_isFormer": post_sta.rob_idx_is_former,
                "in_pdest": post_sta.pdest,
            })
        if cycle == 14:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": post_paddr,
                "dtlb_resp_fullva": trigger_addr,
                "dtlb_resp_gpaddr": 0x5555666677778888,
                "dtlb_resp_is_vs_nonleaf": 1,
            })
        if cycle == 17:
            upd.update({"dcache_resp_valid": 1, "dcache_resp_data": post_data,
                        "dcache_resp_id": 0})
        await trace.step(**upd)
    h = trace.harvest()
    by_cycle = {o["cycle"]: o for o in h["outputs"]}

    exp_xtval = {
        "pre_reset_valid_cycles": [6, 7, 8, 9],
        "post_reset_valid_cycles": [],
        "valid_after_reset_all_zero": True,
    }
    act_xtval = {
        "pre_reset_valid_cycles": [
            e["cycle"] for e in h["excinfo"] if e["cycle"] < 10
        ],
        "post_reset_valid_cycles": [
            e["cycle"] for e in h["excinfo"] if e["cycle"] >= 10
        ],
        "valid_after_reset_all_zero": all(
            by_cycle[c]["excinfo_valid"] == 0 for c in range(10, 22)
        ),
    }
    ut_check("M-RESET-XTVAL-CLEAR", expected=exp_xtval, actual=act_xtval)

    pre_rob = h["to_rob"][0] if h["to_rob"] else {}
    post_rob = h["to_rob"][1] if len(h["to_rob"]) > 1 else {}
    exp_trig = {
        "pre_trigger": 1, "pre_breakPoint": 1,
        "post_trigger": 0xF, "post_breakPoint": 0,
        "pre_cache_hs_count": 0,
        "post_cache_hs_cycle": 16,
        "post_to_rob_cycle": 19,
    }
    act_trig = {
        "pre_trigger": pre_rob.get("trigger"),
        "pre_breakPoint": pre_rob.get("exceptionVec_3"),
        "post_trigger": post_rob.get("trigger"),
        "post_breakPoint": post_rob.get("exceptionVec_3"),
        "pre_cache_hs_count": len([e for e in h["dcache_hs"] if e["cycle"] < 10]),
        "post_cache_hs_cycle": (
            [e["cycle"] for e in h["dcache_hs"] if e["cycle"] >= 10][0]
            if any(e["cycle"] >= 10 for e in h["dcache_hs"]) else None
        ),
        "post_to_rob_cycle": post_rob.get("cycle"),
    }
    ut_check("M-RESET-TRIGGER-CLEAR", expected=exp_trig, actual=act_trig)

    exp_stale = {
        "post_exception_bits": {
            f"exceptionVec_{b}": 0 for b in EXCEPTION_BITS
        },
        "post_to_rob_count": 1,
        "post_to_int_rf_count": 1,
        "post_to_int_rf_cycle": 19,
        "post_writeback_data": oracle_to_int_data(
            post_data, SIZE_W, post_paddr, False),
        "post_feedback_cycles": [14],
        "post_excinfo_cycles": [],
        "idle_after": 1,
    }
    post_robs = [e for e in h["to_rob"] if e["cycle"] >= 10]
    post_ints = [e for e in h["to_int_rf"] if e["cycle"] >= 10]
    act_stale = {
        "post_exception_bits": {
            f"exceptionVec_{b}": (
                post_robs[0].get(f"exceptionVec_{b}") if post_robs else None
            ) for b in EXCEPTION_BITS
        },
        "post_to_rob_count": len(post_robs),
        "post_to_int_rf_count": len(post_ints),
        "post_to_int_rf_cycle": post_ints[0]["cycle"] if post_ints else None,
        "post_writeback_data": post_ints[0]["data"] if post_ints else None,
        "post_feedback_cycles": [
            c for c in h["feedback_cycles"] if c >= 10
        ],
        "post_excinfo_cycles": [
            e["cycle"] for e in h["excinfo"] if e["cycle"] >= 10
        ],
        "idle_after": h["ready_by_cycle"][21],
    }
    ut_check("M-RESET-NO-STALE-EXC", expected=exp_stale, actual=act_stale)
