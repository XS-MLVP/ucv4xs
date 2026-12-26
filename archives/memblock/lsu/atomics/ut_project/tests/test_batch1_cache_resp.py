"""Batch 1 AtomicsUnit cache response scenario: data shift, sign extension,
SC data selection, AMOCAS.Q halves and bounded completion.
"""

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
    MASK64,
    Trace,
    dcache_resp,
    dtlb_resp,
    oracle_to_int_data,
    oracle_to_int_q_halves,
    result_events,
    standard_tx,
)

D0 = int.from_bytes(bytes([
    0x80, 0x7F, 0x81, 0x7E, 0x01, 0xFF, 0x12, 0x34,
    0x99, 0x66, 0xAA, 0x55, 0xDE, 0xAD, 0xBE, 0xEF,
]), "little")
D1 = int.from_bytes(bytes([
    0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x88,
    0x89, 0x9A, 0xAB, 0xBC, 0xCD, 0xDE, 0xEF, 0xF0,
]), "little")
QDATA = (
    (int.from_bytes(bytes([0x11, 0x22, 0x33, 0x44, 0x55, 0x66, 0x77, 0x88]), "little") << 64)
    | int.from_bytes(bytes([0x80, 0x7F, 0x81, 0x7E, 0x01, 0xFF, 0x12, 0x34]), "little")
)


async def _run_casq_resp(env):
    rob_a = (1, 0x11, 0)
    rob_b = (0, 0x22, 1)
    src0, paddr = 0x16000, 0x26000
    sta1 = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, SIZE_Q, uop_idx=0),
        src0=src0, rob_idx_flag=rob_a[0], rob_idx_value=rob_a[1],
        rob_idx_is_former=rob_a[2], pdest=0x21,
    )
    sta2 = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, SIZE_Q, uop_idx=2),
        src0=0x7777, rob_idx_flag=rob_b[0], rob_idx_value=rob_b[1],
        rob_idx_is_former=rob_b[2], pdest=0x42,
    )
    s1 = {"in_valid": 1, "in_fuOpType": sta1.fu_op_type, "in_src0": sta1.src0,
          "in_robIdx_flag": rob_a[0], "in_robIdx_value": rob_a[1],
          "in_robIdx_isFormer": rob_a[2], "in_pdest": sta1.pdest}
    s2 = {"in_valid": 1, "in_fuOpType": sta2.fu_op_type, "in_src0": sta2.src0,
          "in_robIdx_flag": rob_b[0], "in_robIdx_value": rob_b[1],
          "in_robIdx_isFormer": rob_b[2], "in_pdest": sta2.pdest}
    trace = Trace(env)
    for cycle in range(1, 15):
        upd = {}
        if cycle == 1:
            upd.update(s1)
        if cycle == 2:
            upd.update(s2)
            upd.update({
                "store0_valid": 1, "store0_fuOpType": encode_std_fu_op_type(0),
                "store0_src0": 0x0102030405060708,
                "store1_valid": 1, "store1_fuOpType": encode_std_fu_op_type(1),
                "store1_src0": 0x1112131415161718,
            })
        if cycle == 3:
            upd.update({
                "store0_valid": 1, "store0_fuOpType": encode_std_fu_op_type(2),
                "store0_src0": 0x2122232425262728,
                "store1_valid": 1, "store1_fuOpType": encode_std_fu_op_type(3),
                "store1_src0": 0x3132333435363738,
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                "dtlb_resp_fullva": src0, "dtlb_resp_pbmt": 0,
            })
        if cycle == 6:
            upd.update({"dcache_resp_valid": 1, "dcache_resp_data": QDATA,
                        "dcache_resp_id": 1})
        await trace.step(**upd)
    return trace.harvest(), sta1, sta2


@pytest.mark.asyncio
@pytest.mark.scenario("S-CACHE-RESP-DATA")
async def test_scenario_cache_resp_data(env, ut_check):
    """S-CACHE-RESP-DATA (SHIFT, SEXT, FINISH)."""

    # Explicit legal cases: (label, op, size, ofs, data, id, send_std)
    cases = []
    for ofs in range(8):
        cases.append((f"b,ofs{ofs},id{ofs & 1}", AMO_OPCODE_LR, SIZE_B,
                      ofs, D0, ofs & 1, False))
    cases.append(("b,ofs0,id1", AMO_OPCODE_LR, SIZE_B, 0, D0, 1, False))
    for ofs in (0, 2, 4, 6):
        cases.append((f"h,ofs{ofs},id{(ofs // 2) & 1}", AMO_OPCODE_LR, SIZE_H,
                      ofs, D0, (ofs // 2) & 1, False))
    cases.append(("w,ofs0,id0", AMO_OPCODE_LR, SIZE_W, 0, D0, 0, False))
    cases.append(("w,ofs4,id1", AMO_OPCODE_LR, SIZE_W, 4, D1, 1, False))
    cases.append(("d,ofs0,id0", AMO_OPCODE_LR, SIZE_D, 0, D0, 0, False))
    cases.append(("d,ofs0,id1", AMO_OPCODE_LR, SIZE_D, 0, D1, 1, False))
    cases.append(("amo_add_w,ofs4,id1", AMO_OPCODE_ADD, SIZE_W, 4, D1, 1, True))
    cases.append(("sc,w,ofs4,id0", AMO_OPCODE_SC, SIZE_W, 4, D0, 0, True))
    cases.append(("sc,d,ofs0,id1", AMO_OPCODE_SC, SIZE_D, 0, D1, 1, True))
    cases.append(("sc,w,ofs4,id1", AMO_OPCODE_SC, SIZE_W, 4, D0, 1, True))

    expected_shift = []
    actual_shift = []
    expected_sext = []
    actual_sext = []
    expected_finish = []
    actual_finish = []
    case_results = {}

    for idx, (label, op, size, ofs, data, dc_id, send_std) in enumerate(cases):
        src0 = 0x10000 + idx * 0x100 + ofs
        paddr = 0x20000 + idx * 0x100 + ofs
        pdest = (0x30 + idx) & 0xFF
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, size), src0=src0,
            rob_idx_value=(0x40 + idx) & 0xFF, rob_idx_flag=idx & 1,
            rob_idx_is_former=0, pdest=pdest,
        )
        stds = []
        if send_std:
            stds = [StdRequest(lane=0, uop_idx=0,
                               src0=(0x90A0B0C0D0E0F001 + idx) & MASK64,
                               delay_cycles=0)]
        result = await standard_tx(
            env, sta, stds=stds,
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=data, id=dc_id)],
        )
        ev = result_events(result)
        exp_data = oracle_to_int_data(
            data, size, paddr, op == AMO_OPCODE_SC)
        actual_data = ev["to_int_rf"][0]["data"] if ev["to_int_rf"] else None
        case_results[label] = (ev, exp_data, paddr, pdest)
        is_sc = op == AMO_OPCODE_SC
        if not is_sc:
            expected_shift.append({
                "case": label, "paddr_low3": paddr & 7, "data": exp_data,
            })
            actual_shift.append({
                "case": label, "paddr_low3": paddr & 7,
                "data": actual_data,
            })
        expected_sext.append({
            "case": label, "writebacks": [exp_data],
        })
        actual_sext.append({
            "case": label,
            "writebacks": [e["data"] for e in ev["to_int_rf"]],
        })
        expected_finish.append({
            "case": label,
            "to_rob_count": 1, "to_int_rf_count": 1,
            "to_rob_cycles": [8], "to_int_cycles": [8],
            "pdests": [pdest], "completed": True,
        })
        actual_finish.append({
            "case": label,
            "to_rob_count": len(ev["to_rob"]),
            "to_int_rf_count": len(ev["to_int_rf"]),
            "to_rob_cycles": [e["cycle"] for e in ev["to_rob"]],
            "to_int_cycles": [e["cycle"] for e in ev["to_int_rf"]],
            "pdests": [e["pdest"] for e in ev["to_int_rf"]],
            "completed": ev["completed"],
        })

    # AMOCAS.Q: both 64-bit halves must come from response[63:0] and [127:64].
    h, sta1, sta2 = await _run_casq_resp(env)
    q_low, q_high = oracle_to_int_q_halves(QDATA, 0x26000)
    q_ev = {
        "to_rob": h["to_rob"], "to_int_rf": h["to_int_rf"],
    }
    expected_sext.append({
        "case": "cas,q,ofs0",
        "writebacks": [q_low, q_high],
    })
    actual_sext.append({
        "case": "cas,q,ofs0",
        "writebacks": [e["data"] for e in h["to_int_rf"]],
    })
    expected_finish.append({
        "case": "cas,q,ofs0",
        "to_rob_count": 4, "to_int_rf_count": 2,
        "to_rob_cycles": [8, 9, 10, 11], "to_int_cycles": [8, 9],
        "pdests": [sta1.pdest, sta2.pdest], "completed": True,
    })
    actual_finish.append({
        "case": "cas,q,ofs0",
        "to_rob_count": len(h["to_rob"]),
        "to_int_rf_count": len(h["to_int_rf"]),
        "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
        "to_int_cycles": [e["cycle"] for e in h["to_int_rf"]],
        "pdests": [e["pdest"] for e in h["to_int_rf"]],
        "completed": True,
    })

    ut_check("M-CACHE-RESP-SHIFT", expected=expected_shift, actual=actual_shift)
    ut_check("M-CACHE-RESP-SEXT", expected=expected_sext, actual=actual_sext)
    ut_check("M-CACHE-RESP-FINISH", expected=expected_finish, actual=actual_finish)

    # Same data/offset with id[0]=0 and id[0]=1 must have identical writeback.
    ev0, exp0, _, _ = case_results["b,ofs0,id0"]
    ev1, exp1, _, _ = case_results["b,ofs0,id1"]
    assert exp0 == exp1
    ut_check(
        "M-CACHE-RESP-SEXT",
        expected={"case": "id0/id1 pair", "data": [exp0, exp1]},
        actual={"case": "id0/id1 pair",
                "data": [ev0["to_int_rf"][0]["data"],
                         ev1["to_int_rf"][0]["data"]]},
    )
