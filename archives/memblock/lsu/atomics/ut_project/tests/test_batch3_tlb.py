"""Batch 3 scenarios: TLB request fields/filter and response alignment/fields/PF."""

import pytest

from ut_project.env import (
    AMO_OPCODE_ADD,
    AMO_OPCODE_CAS,
    AMO_OPCODE_LR,
    AMO_OPCODE_SC,
    SIZE_B,
    SIZE_D,
    SIZE_H,
    SIZE_Q,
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
    oracle_addr,
    oracle_to_int_data,
    oracle_vaddr,
    oracle_word_idx,
    pulse_redirect,
    result_events,
    run_checks,
    set_controls,
    standard_tx,
)

DTLB_KEYS = ("cycle", "valid", "vaddr", "fullva", "cmd",
             "robIdx_flag", "robIdx_value", "robIdx_isFormer")


def _proj(events, keys):
    return [{k: e.get(k) for k in keys} for e in events]


def _offset_for(size, idx):
    if size == SIZE_B:
        return idx % 8
    if size == SIZE_H:
        return (idx % 4) * 2
    if size == SIZE_W:
        return (idx % 2) * 4
    return 0


@pytest.mark.asyncio
@pytest.mark.scenario("S-TLB-REQ-FIELDS")
async def test_scenario_tlb_req_fields(env, ut_check):
    """S-TLB-REQ-FIELDS (FIELDS, STATE)."""

    exp_fields, act_fields = [], []
    exp_state, act_state = [], []
    idx = 0
    for op in (AMO_OPCODE_LR, AMO_OPCODE_SC, AMO_OPCODE_ADD, AMO_OPCODE_CAS):
        for size in (SIZE_B, SIZE_H, SIZE_W, SIZE_D):
            ofs = _offset_for(size, idx)
            src0 = 0x30000 + idx * 0x100 + ofs
            paddr = 0x40000 + idx * 0x100 + ofs
            rob = (idx & 1, (0x20 + idx) & 0xFF, (idx >> 1) & 1)
            sta = StaRequest(
                fu_op_type=encode_fu_op_type(op, size), src0=src0,
                rob_idx_flag=rob[0], rob_idx_value=rob[1],
                rob_idx_is_former=rob[2], pdest=(0x30 + idx) & 0xFF,
            )
            if op == AMO_OPCODE_CAS:
                stds = [
                    StdRequest(lane=0, uop_idx=0, src0=0x1100 + idx, delay_cycles=0),
                    StdRequest(lane=1, uop_idx=1, src0=0x2200 + idx, delay_cycles=0),
                ]
            else:
                stds = [StdRequest(lane=0, uop_idx=0, src0=0x1100 + idx,
                                   delay_cycles=0)]
            result = await standard_tx(
                env, sta, stds=stds,
                dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
                dcache=[dcache_resp(data=0x112233445566778899AABBCCDDEEFF00)],
            )
            ev = result_events(result)
            label = f"op={op},size={size}"
            cmd = 4 if op == AMO_OPCODE_LR else 5
            req = {
                "valid": 1, "vaddr": src0 & ((1 << 50) - 1),
                "fullva": src0, "cmd": cmd,
                "robIdx_flag": rob[0], "robIdx_value": rob[1],
                "robIdx_isFormer": rob[2],
            }
            exp_fields.append({
                "case": label,
                "dtlb_req": [
                    {**req, "cycle": 2},
                    {**req, "cycle": 3},
                ],
            })
            act_fields.append({
                "case": label,
                "dtlb_req": _proj(ev["dtlb_req"], DTLB_KEYS),
            })
            exp_rob = 2 if op == AMO_OPCODE_CAS else 1
            exp_state.append({
                "case": label,
                "dtlb_req_cycles": [2, 3],
                "only_request_state": True,
                "after_final_resp_no_req": True,
                "to_rob_count": exp_rob, "to_int_rf_count": 1,
                "completed": True,
            })
            act_state.append({
                "case": label,
                "dtlb_req_cycles": [e["cycle"] for e in ev["dtlb_req"]],
                "only_request_state": all(
                    e["cycle"] in (2, 3) for e in ev["dtlb_req"]
                ),
                "after_final_resp_no_req": all(
                    e["cycle"] < 4 for e in ev["dtlb_req"]
                ),
                "to_rob_count": len(ev["to_rob"]),
                "to_int_rf_count": len(ev["to_int_rf"]),
                "completed": ev["completed"],
            })
            idx += 1
    ut_check("M-TLB-REQ-FIELDS", expected=exp_fields, actual=act_fields)
    ut_check("M-TLB-REQ-STATE", expected=exp_state, actual=act_state)


async def _run_tlb_filter_trace(env, *, op, size, src0, paddr_final, data,
                                rob, pdest):
    early_fullva = 0x11110000 | (src0 & 0xFFFF)
    miss_fullva = 0x22220000 | (src0 & 0xFFFF)
    trace = Trace(env)
    for cycle in range(1, 13):
        upd = {}
        if cycle == 1:
            upd.update({
                "in_valid": 1, "in_fuOpType": encode_fu_op_type(op, size),
                "in_src0": src0, "in_robIdx_flag": rob[0],
                "in_robIdx_value": rob[1], "in_robIdx_isFormer": rob[2],
                "in_pdest": pdest,
            })
        if cycle == 2:
            upd.update({
                "store0_valid": 1, "store0_fuOpType": encode_std_fu_op_type(0),
                "store0_src0": 0x55AA55AA55AA55AA,
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": 0x1DEAD0,
                "dtlb_resp_fullva": early_fullva, "dtlb_resp_miss": 0,
                "dtlb_resp_gpaddr": 0xAAAA0000AAAA0000,
                "dtlb_resp_pf_ld": 1, "dtlb_resp_pbmt": 0,
            })
        if cycle == 3:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": 0x2DEAD0,
                "dtlb_resp_fullva": miss_fullva, "dtlb_resp_miss": 1,
                "dtlb_resp_gpaddr": 0xBBBB0000BBBB0000,
                "dtlb_resp_gpf_ld": 1, "dtlb_resp_pbmt": 1,
            })
        if cycle == 4:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": 0x3DEAD0,
                "dtlb_resp_fullva": 0x33330000 | (src0 & 0xFFFF), "dtlb_resp_miss": 1,
                "dtlb_resp_gpaddr": 0xCCCC0000CCCC0000,
                "dtlb_resp_af_ld": 1, "dtlb_resp_pbmt": 2,
            })
        if cycle == 5:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr_final,
                "dtlb_resp_fullva": src0, "dtlb_resp_miss": 0,
                "dtlb_resp_gpaddr": 0xDDDD0000DDDD0000,
                "dtlb_resp_is_vs_nonleaf": 1, "dtlb_resp_pbmt": 0,
            })
        if cycle == 8:
            upd.update({"dcache_resp_valid": 1, "dcache_resp_data": data,
                        "dcache_resp_id": 0})
        await trace.step(**upd)
    return trace.harvest()


@pytest.mark.asyncio
@pytest.mark.scenario("S-TLB-REQ-FILTER")
async def test_scenario_tlb_req_filter(env, ut_check):
    """S-TLB-REQ-FILTER (FIRST, MISS)."""

    cases = [
        ("lr,w", AMO_OPCODE_LR, SIZE_W, 0x31004, 0x41004, (1, 0x25, 0)),
        ("sc,w", AMO_OPCODE_SC, SIZE_W, 0x32004, 0x42004, (0, 0x26, 1)),
        ("amo_add_d", AMO_OPCODE_ADD, SIZE_D, 0x33000, 0x43000, (1, 0x27, 0)),
    ]
    exp_first, act_first = [], []
    exp_miss, act_miss = [], []
    for idx, (label, op, size, src0, paddr, rob) in enumerate(cases):
        data = ((0x89ABCDEF01234567 ^ idx) << 64) | (
            0xFEDCBA9876543210 ^ (idx * 0x0101010101010101))
        h = await _run_tlb_filter_trace(
            env, op=op, size=size, src0=src0, paddr_final=paddr, data=data,
            rob=rob, pdest=0x40 + idx,
        )
        cmd = 4 if op == AMO_OPCODE_LR else 5
        req = {
            "valid": 1, "vaddr": src0 & ((1 << 50) - 1), "fullva": src0,
            "cmd": cmd, "robIdx_flag": rob[0], "robIdx_value": rob[1],
            "robIdx_isFormer": rob[2],
        }
        rob_ev = h["to_rob"][0] if h["to_rob"] else {}
        exc_bits = [rob_ev.get(f"exceptionVec_{b}") for b in EXCEPTION_BITS]
        hs = h["dcache_hs"][0] if h["dcache_hs"] else {}
        early_fullva = 0x11110000 | (src0 & 0xFFFF)
        exp_first.append({
            "case": label,
            "dtlb_req_cycles": [2, 3, 4, 5],
            "dtlb_req_first_fields": [
                {**req, "cycle": c} for c in (2, 3)
            ],
            "first_resp_not_reflected": True,
            "to_rob_exception_bits": [0 for _ in EXCEPTION_BITS],
            "cache_req_vaddr": oracle_vaddr(src0),
            "cache_req_addr": oracle_addr(paddr),
            "writeback_data": oracle_to_int_data(
                data, size, paddr, op == AMO_OPCODE_SC),
            "excinfo_count": 0,
            "idle_after": 1,
        })
        act_first.append({
            "case": label,
            "dtlb_req_cycles": [e["cycle"] for e in h["dtlb_req"]],
            "dtlb_req_first_fields": [
                e for e in _proj(h["dtlb_req"], DTLB_KEYS)
                if e["cycle"] in (2, 3)
            ],
            "first_resp_not_reflected": all(
                e["fullva"] != early_fullva for e in h["dtlb_req"]
            ),
            "to_rob_exception_bits": exc_bits,
            "cache_req_vaddr": hs.get("vaddr"),
            "cache_req_addr": hs.get("addr"),
            "writeback_data": (
                h["to_int_rf"][0]["data"] if h["to_int_rf"] else None
            ),
            "excinfo_count": len(h["excinfo"]),
            "idle_after": h["ready_by_cycle"][12],
        })
        exp_miss.append({
            "case": label,
            "dcache_hs_cycles": [7],
            "to_rob_cycles": [10], "to_int_rf_cycles": [10],
            "to_rob_count": 1, "to_int_rf_count": 1,
            "no_early_completion": True,
            "completed": True,
        })
        act_miss.append({
            "case": label,
            "dcache_hs_cycles": [e["cycle"] for e in h["dcache_hs"]],
            "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
            "to_int_rf_cycles": [e["cycle"] for e in h["to_int_rf"]],
            "to_rob_count": len(h["to_rob"]),
            "to_int_rf_count": len(h["to_int_rf"]),
            "no_early_completion": all(
                e["cycle"] > 5 for e in h["to_rob"] + h["to_int_rf"] + h["dcache_hs"]
            ),
            "completed": h["ready_by_cycle"][12] == 1,
        })
    run_checks(ut_check, [
        ("M-TLB-REQ-FIRST", exp_first, act_first),
        ("M-TLB-REQ-MISS", exp_miss, act_miss),
    ])
