"""Batch 4 scenario: ordinary ROB writeback counts, fields, exception and next txn."""

import pytest

from ut_project.env import (
    AMO_OPCODE_ADD,
    AMO_OPCODE_LR,
    AMO_OPCODE_OR,
    AMO_OPCODE_SC,
    AMO_OPCODE_SWAP,
    AMO_OPCODE_XOR,
    SIZE_B,
    SIZE_D,
    SIZE_H,
    SIZE_W,
    StaRequest,
    StdRequest,
    encode_fu_op_type,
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


def _bits_list(bits):
    return [bits.get(b, 0) for b in EXCEPTION_BITS]


async def _run_rob_case(env, *, label, op, size, src0, paddr, data, rob,
                        pdest, pbmt=0, exc=None, trigger=False, bits=None,
                        is_mmio=0, trigger_val=0xF, seed=0):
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
        fu_op_type=encode_fu_op_type(op, size), src0=src0,
        rob_idx_flag=rob[0], rob_idx_value=rob[1],
        rob_idx_is_former=rob[2], pdest=pdest,
    )
    stds = []
    if op != AMO_OPCODE_LR:
        stds = [StdRequest(
            lane=0, uop_idx=0, src0=0x13579BDF2468ACE0 ^ (seed * 0x11),
            delay_cycles=0,
        )]
    result = await standard_tx(
        env, sta, stds=stds,
        dtlb=[dtlb_resp(
            paddr=paddr, fullva=src0, pbmt=pbmt, **exc,
        )],
        dcache=[dcache_resp(data=data, id=0)],
    )
    ev = result_events(result)
    exception_path = bool(bits)
    exp_cycle = 5 if exception_path else 8
    exp_fields = {
        "robIdx_flag": rob[0],
        "robIdx_value": rob[1],
        "robIdx_isFormer": rob[2],
        "trigger": trigger_val,
        "isMMIO": is_mmio,
        **{f"exceptionVec_{b}": bits.get(b, 0) for b in EXCEPTION_BITS},
    }
    exp_event = {"cycle": exp_cycle, **exp_fields}
    act_events = [
        {"cycle": e["cycle"], **_rob_proj(e)} for e in ev["to_rob"]
    ]
    return {
        "exception_path": exception_path,
        "exp_cycle": exp_cycle,
        "exp_bits": _bits_list(bits),
        "exp_trigger": trigger_val,
        "exp_is_mmio": is_mmio,
        "exp_rob_events": [exp_event],
        "act_rob_events": act_events,
        "to_rob_count_act": len(ev["to_rob"]),
        "to_int_rf_count_act": len(ev["to_int_rf"]),
        "dcache_hs_count_act": len(ev["dcache_hs"]),
        "completed_act": ev["completed"],
        "rob_second_bits": (
            _bits_list({3: ev["to_rob"][0].get("exceptionVec_3", 0)})
            if ev["to_rob"] else None
        ),
        "ev": ev,
    }


@pytest.mark.asyncio
@pytest.mark.scenario("S-WB-ROB-NORMAL")
async def test_scenario_wb_rob_normal(env, ut_check):
    """S-WB-ROB-NORMAL (COUNT, FIELDS, EXC-PATH, NEXT)."""

    cases = [
        dict(label="lr_w_normal", op=AMO_OPCODE_LR, size=SIZE_W,
             src0=0x58004, paddr=0x68004, rob=(1, 0x11, 0), pdest=0x11),
        dict(label="sc_w_normal", op=AMO_OPCODE_SC, size=SIZE_W,
             src0=0x58104, paddr=0x68104, rob=(0, 0x12, 1), pdest=0x12),
        dict(label="add_d_normal", op=AMO_OPCODE_ADD, size=SIZE_D,
             src0=0x58208, paddr=0x68208, rob=(1, 0x13, 0), pdest=0x13),
        dict(label="swap_b_normal", op=AMO_OPCODE_SWAP, size=SIZE_B,
             src0=0x58303, paddr=0x68303, rob=(0, 0x14, 1), pdest=0x14),
        dict(label="xor_h_normal", op=AMO_OPCODE_XOR, size=SIZE_H,
             src0=0x58402, paddr=0x68402, rob=(1, 0x15, 1), pdest=0x15),
        dict(label="or_d_normal", op=AMO_OPCODE_OR, size=SIZE_D,
             src0=0x58510, paddr=0x68510, rob=(0, 0x16, 0), pdest=0x16),
        dict(label="lr_w_tlb_pf", op=AMO_OPCODE_LR, size=SIZE_W,
             src0=0x58604, paddr=0x68604, rob=(1, 0x17, 0), pdest=0x17,
             exc={"pf_ld": 1}, bits={13: 1}),
        dict(label="add_d_tlb_af", op=AMO_OPCODE_ADD, size=SIZE_D,
             src0=0x58708, paddr=0x68708, rob=(0, 0x18, 1), pdest=0x18,
             exc={"af_st": 1}, bits={7: 1}),
        dict(label="swap_w_misalign", op=AMO_OPCODE_SWAP, size=SIZE_W,
             src0=0x58802, paddr=0x68802, rob=(1, 0x19, 1), pdest=0x19,
             bits={6: 1}),
        dict(label="lr_h_misalign", op=AMO_OPCODE_LR, size=SIZE_H,
             src0=0x58901, paddr=0x68901, rob=(0, 0x1A, 0), pdest=0x1A,
             bits={4: 1}),
        dict(label="add_w_trigger_bp", op=AMO_OPCODE_ADD, size=SIZE_W,
             src0=0x58A04, paddr=0x68A04, rob=(1, 0x1B, 0), pdest=0x1B,
             trigger=True, bits={3: 1}, trigger_val=1),
        dict(label="lr_w_pbmt_io", op=AMO_OPCODE_LR, size=SIZE_W,
             src0=0x58B04, paddr=0x68B04, rob=(0, 0x1C, 1), pdest=0x1C,
             pbmt=2, bits={5: 1}, is_mmio=1),
    ]
    exp_count, act_count = [], []
    exp_fields, act_fields = [], []
    exp_exc, act_exc = [], []
    for idx, case in enumerate(cases):
        data = (
            ((0x1020304050607080 ^ (idx * 0x0101010101010101)) << 64)
            | (0x8877665544332211 ^ (idx * 0x1111111111111111))
        ) & ((1 << 128) - 1)
        rec = await _run_rob_case(
            env, label=case["label"], op=case["op"], size=case["size"],
            src0=case["src0"], paddr=case["paddr"], data=data,
            rob=case["rob"], pdest=case["pdest"],
            pbmt=case.get("pbmt", 0), exc=case.get("exc"),
            trigger=case.get("trigger", False), bits=case.get("bits"),
            is_mmio=case.get("is_mmio", 0),
            trigger_val=case.get("trigger_val", 0xF), seed=idx,
        )
        label = case["label"]
        exp_fields.append({
            "case": label,
            "to_rob_count": 1,
            "rob_events": rec["exp_rob_events"],
        })
        act_fields.append({
            "case": label,
            "to_rob_count": rec["to_rob_count_act"],
            "rob_events": rec["act_rob_events"],
        })
        if not rec["exception_path"]:
            exp_count.append({
                "case": label,
                "to_rob_count": 1,
                "to_rob_cycle": 8,
                "to_int_rf_count": 1,
                "dcache_hs_count": 1,
                "completed": True,
            })
            act_count.append({
                "case": label,
                "to_rob_count": rec["to_rob_count_act"],
                "to_rob_cycle": (
                    rec["act_rob_events"][0]["cycle"]
                    if rec["act_rob_events"] else None
                ),
                "to_int_rf_count": rec["to_int_rf_count_act"],
                "dcache_hs_count": rec["dcache_hs_count_act"],
                "completed": rec["completed_act"],
            })
        else:
            exp_exc.append({
                "case": label,
                "to_rob_count": 1,
                "to_rob_cycle": 5,
                "dcache_hs_count": 0,
                "exception_bits": rec["exp_bits"],
                "trigger": rec["exp_trigger"],
                "isMMIO": rec["exp_is_mmio"],
                "completed": True,
            })
            rob0 = rec["act_rob_events"][0] if rec["act_rob_events"] else {}
            act_exc.append({
                "case": label,
                "to_rob_count": rec["to_rob_count_act"],
                "to_rob_cycle": rob0.get("cycle"),
                "dcache_hs_count": rec["dcache_hs_count_act"],
                "exception_bits": [
                    rob0.get(f"exceptionVec_{b}") for b in EXCEPTION_BITS
                ],
                "trigger": rob0.get("trigger"),
                "isMMIO": rob0.get("isMMIO"),
                "completed": rec["completed_act"],
            })

    # NEXT: two back-to-back LR transactions through a full Trace to observe
    # the idle cycle between them and acceptance of the next transaction.
    set_controls(env)
    await pulse_redirect(env)
    src1, paddr1, data1 = 0x5A004, 0x6A004, 0x1111222233334444
    src2, paddr2, data2 = 0x5A104, 0x6A104, 0x5555666677778888
    sta1 = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, SIZE_W), src0=src1,
        rob_idx_flag=1, rob_idx_value=0x31, rob_idx_is_former=0, pdest=0x31,
    )
    sta2 = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, SIZE_W), src0=src2,
        rob_idx_flag=0, rob_idx_value=0x32, rob_idx_is_former=1, pdest=0x32,
    )

    def _sta_upd(sta):
        return {
            "in_valid": 1, "in_fuOpType": sta.fu_op_type,
            "in_src0": sta.src0, "in_robIdx_flag": sta.rob_idx_flag,
            "in_robIdx_value": sta.rob_idx_value,
            "in_robIdx_isFormer": sta.rob_idx_is_former,
            "in_pdest": sta.pdest,
        }

    trace = Trace(env)
    for cycle in range(1, 21):
        upd = {}
        if cycle == 1:
            upd.update(_sta_upd(sta1))
        if cycle == 9:
            upd.update(_sta_upd(sta2))
        if cycle == 3:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr1,
                "dtlb_resp_fullva": src1, "dtlb_resp_pbmt": 0,
            })
        if cycle == 11:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr2,
                "dtlb_resp_fullva": src2, "dtlb_resp_pbmt": 0,
            })
        if cycle == 6:
            upd.update({
                "dcache_resp_valid": 1, "dcache_resp_data": data1,
                "dcache_resp_id": 0,
            })
        if cycle == 14:
            upd.update({
                "dcache_resp_valid": 1, "dcache_resp_data": data2,
                "dcache_resp_id": 0,
            })
        await trace.step(**upd)
    h = trace.harvest()
    by_cycle = {o["cycle"]: o for o in h["outputs"]}
    exp_next = {
        "accept_cycles": [1, 9],
        "to_rob_cycles": [8, 16],
        "idle_cycle_after_first": 1,
        "to_rob_valid_at_idle_cycle": 0,
        "no_extra_to_rob": True,
        "idle_after_second": 1,
    }
    act_next = {
        "accept_cycles": [e["cycle"] for e in h["accepts"]],
        "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
        "idle_cycle_after_first": h["ready_by_cycle"][9],
        "to_rob_valid_at_idle_cycle": by_cycle[9]["toRob_valid"],
        "no_extra_to_rob": (
            len(h["to_rob"]) == 2 and
            [e["cycle"] for e in h["to_rob"]] == [8, 16] and
            all(
                by_cycle[c]["toRob_valid"] == 0
                for c in list(range(1, 8)) + list(range(9, 16))
                + list(range(17, 21))
            )
        ),
        "idle_after_second": h["ready_by_cycle"][20],
    }
    run_checks(ut_check, [
        ("M-WB-ROB-NORMAL-COUNT", exp_count, act_count),
        ("M-WB-ROB-NORMAL-FIELDS", exp_fields, act_fields),
        ("M-WB-ROB-EXC-PATH", exp_exc, act_exc),
        ("M-WB-ROB-NEXT", exp_next, act_next),
    ])
