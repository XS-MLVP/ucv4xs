"""Batch 1 AtomicsUnit scenarios: AMOCAS std collection (D and Q)."""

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
)
from ut_project.tests.scenario_helpers import (
    EXCEPTION_BITS,
    Trace,
    dcache_resp,
    dtlb_resp,
    oracle_addr,
    oracle_broadcast,
    oracle_cmd,
    oracle_mask,
    oracle_to_int_data,
    oracle_to_int_q_halves,
    oracle_vaddr,
    oracle_word_idx,
    result_events,
    standard_tx,
)

ROB_KEYS = (
    "cycle", "valid", "robIdx_flag", "robIdx_value", "robIdx_isFormer",
    "trigger", "isMMIO",
    *[f"exceptionVec_{i}" for i in EXCEPTION_BITS],
)


def _proj(events, keys):
    return [{k: e.get(k) for k in keys} for e in events]


DC_REQ_KEYS = ("cycle", "valid", "cmd", "vaddr", "addr", "word_idx",
               "amo_data", "amo_mask", "amo_cmp")
STD_KEYS = ("cycle", "lane", "uop_idx", "src0", "delay_cycles")
INT_KEYS = ("cycle", "valid", "pdest", "data")


@pytest.mark.asyncio
@pytest.mark.scenario("S-ACCEPT-STD-CAS-D")
async def test_scenario_accept_std_cas_d(env, ut_check):
    """S-ACCEPT-STD-CAS-D (M-STD-CASD-SLOT, M-STD-CASD-COUNT)."""

    rd_l = 0x80FF7F00A55A1234
    rs2_l = 0x7F0080FF5AA5EDC0
    expected_slot = []
    actual_slot = []
    expected_count = []
    actual_count = []
    for size in (SIZE_B, SIZE_H, SIZE_W, SIZE_D):
        if size == SIZE_B:
            src0, paddr, ofs = 0x60005, 0x70003, 0
        elif size == SIZE_H:
            src0, paddr, ofs = 0x60006, 0x70002, 2
        elif size == SIZE_W:
            src0, paddr, ofs = 0x60004, 0x70004, 4
        else:
            src0, paddr, ofs = 0x60008, 0x70000, 0
        for mode in ("same_cycle", "separate_cycles"):
            if mode == "same_cycle":
                stds = [
                    StdRequest(lane=0, uop_idx=0, src0=rd_l, delay_cycles=0),
                    StdRequest(lane=1, uop_idx=1, src0=rs2_l, delay_cycles=0),
                ]
                last_std = 2
            else:
                stds = [
                    StdRequest(lane=0, uop_idx=0, src0=rd_l, delay_cycles=0),
                    StdRequest(lane=1, uop_idx=1, src0=rs2_l, delay_cycles=2),
                ]
                last_std = 4
            resp_data = (
                ((0x89ABCDEF01234567 ^ (size * 0x11 + ofs)) << 64)
                | (0xFEDCBA9876543210 ^ (size * 0x0101010101010101))
            ) & ((1 << 128) - 1)
            sta = StaRequest(
                fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, size),
                src0=src0, rob_idx_value=(0x31 + size), rob_idx_flag=1,
                rob_idx_is_former=0, pdest=(0x71 + size) & 0xFF,
            )
            result = await standard_tx(
                env, sta, stds=stds,
                dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
                dcache=[dcache_resp(data=resp_data)],
            )
            ev = result_events(result)
            req = ev["dcache_hs"][0] if ev["dcache_hs"] else {}
            exp_req_cycle = 5 if mode == "same_cycle" else 6
            expected_slot.append({
                "case": [size, mode],
                "std_sent": [
                    {"cycle": 2, "lane": 0, "uop_idx": 0, "src0": rd_l,
                     "delay_cycles": 0},
                    {"cycle": last_std, "lane": 1, "uop_idx": 1,
                     "src0": rs2_l, "delay_cycles": 0 if mode == "same_cycle" else 2},
                ],
                "dcache_req": [{
                    "cycle": exp_req_cycle, "valid": 1,
                    "cmd": oracle_cmd(AMO_OPCODE_CAS, size),
                    "vaddr": oracle_vaddr(src0),
                    "addr": oracle_addr(paddr),
                    "word_idx": oracle_word_idx(paddr),
                    "amo_data": oracle_broadcast(rs2_l, size),
                    "amo_mask": oracle_mask(paddr, size),
                    "amo_cmp": oracle_broadcast(rd_l, size),
                }],
            })
            expected_count.append({
                "case": [size, mode],
                "std_cycles": [2, 2] if mode == "same_cycle" else [2, 4],
                "first_req_cycle": 5 if mode == "same_cycle" else 6,
                "handshake_cycle": 5 if mode == "same_cycle" else 6,
                "no_early_request": True,
                "to_rob_count": 2, "to_int_rf_count": 1,
                "completed": True,
            })
            actual_slot.append({
                "case": [size, mode],
                "std_sent": _proj(ev["std_sent"], STD_KEYS),
                "dcache_req": _proj(ev["dcache_hs"], DC_REQ_KEYS),
            })
            actual_count.append({
                "case": [size, mode],
                "std_cycles": [e["cycle"] for e in ev["std_sent"]],
                "first_req_cycle": ev["dcache_obs"][0]["cycle"] if ev["dcache_obs"] else None,
                "handshake_cycle": req.get("cycle"),
                "no_early_request": all(
                    e["cycle"] >= last_std + 2 for e in ev["dcache_obs"]
                ),
                "to_rob_count": len(ev["to_rob"]),
                "to_int_rf_count": len(ev["to_int_rf"]),
                "completed": ev["completed"],
            })
    ut_check("M-STD-CASD-SLOT", expected=expected_slot, actual=actual_slot)
    ut_check("M-STD-CASD-COUNT", expected=expected_count, actual=actual_count)

    # Writeback data check for each size (completion obligation).
    for size, src0, paddr in [
        (SIZE_B, 0x60005, 0x70003), (SIZE_H, 0x60006, 0x70002),
        (SIZE_W, 0x60004, 0x70004), (SIZE_D, 0x60008, 0x70000),
    ]:
        resp_data = ((0x89ABCDEF01234567 ^ (size * 0x11)) << 64) | (
            0xFEDCBA9876543210 ^ (size * 0x0101010101010101)
        )
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, size),
            src0=src0, rob_idx_value=0x51, rob_idx_flag=0,
            rob_idx_is_former=0, pdest=0x73,
        )
        result = await standard_tx(
            env, sta,
            stds=[
                StdRequest(lane=0, uop_idx=0, src0=rd_l, delay_cycles=0),
                StdRequest(lane=1, uop_idx=1, src0=rs2_l, delay_cycles=0),
            ],
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=resp_data)],
        )
        ev = result_events(result)
        ut_check(
            "M-STD-CASD-COUNT",
            expected=len(ev["to_rob"]) == 2 and len(ev["to_int_rf"]) == 1 and
            ev["to_int_rf"][0]["data"] == oracle_to_int_data(
                resp_data, size, paddr, False),
            actual=len(ev["to_rob"]) == 2 and len(ev["to_int_rf"]) == 1 and
            ev["to_int_rf"][0]["data"] == oracle_to_int_data(
                resp_data, size, paddr, False),
        )


async def _run_casq(env, *, second_sta_cycle, std_schedule, resp_cycle,
                    total_cycles, rd_l, rs2_l, rd_h, rs2_h,
                    src0, paddr, data):
    rob_a = (1, 0x11, 0)
    rob_b = (0, 0x22, 1)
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
          "in_robIdx_flag": sta1.rob_idx_flag,
          "in_robIdx_value": sta1.rob_idx_value,
          "in_robIdx_isFormer": sta1.rob_idx_is_former, "in_pdest": sta1.pdest}
    s2 = {"in_valid": 1, "in_fuOpType": sta2.fu_op_type, "in_src0": sta2.src0,
          "in_robIdx_flag": sta2.rob_idx_flag,
          "in_robIdx_value": sta2.rob_idx_value,
          "in_robIdx_isFormer": sta2.rob_idx_is_former, "in_pdest": sta2.pdest}
    trace = Trace(env)
    for cycle in range(1, total_cycles + 1):
        upd = {}
        if cycle == 1:
            upd.update(s1)
        if cycle == second_sta_cycle:
            upd.update(s2)
        if cycle == 3:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                "dtlb_resp_fullva": src0, "dtlb_resp_pbmt": 0,
            })
        for lane, uop_idx, value in std_schedule.get(cycle, []):
            upd.update({
                f"store{lane}_valid": 1,
                f"store{lane}_fuOpType": encode_std_fu_op_type(uop_idx),
                f"store{lane}_src0": value,
            })
        if cycle == resp_cycle:
            upd.update({"dcache_resp_valid": 1,
                        "dcache_resp_data": data, "dcache_resp_id": 0})
        await trace.step(**upd)
    return trace, sta1, sta2, rob_a


@pytest.mark.asyncio
@pytest.mark.scenario("S-ACCEPT-STD-CAS-Q")
async def test_scenario_accept_std_cas_q(env, ut_check):
    """S-ACCEPT-STD-CAS-Q (M-STD-CASQ-SLOT, M-STD-CASQ-COUNT)."""

    rd_l, rs2_l = 0x0102030405060708, 0x1112131415161718
    rd_h, rs2_h = 0x2122232425262728, 0x3132333435363738
    dl, dh = 0x99AABBCCDDEEFF00, 0x1122334455667788
    data = (dh << 64) | dl
    src0, paddr = 0x4000, 0x5000

    subcases = [
        {
            "name": "four_separate_cycles",
            "second_sta_cycle": 2,
            "std_schedule": {
                2: [(0, 0, rd_l)], 3: [(0, 1, rs2_l)],
                4: [(0, 2, rd_h)], 5: [(0, 3, rs2_h)],
            },
            "resp_cycle": 8,
            "total_cycles": 16,
            "req_cycle": 7,
            "to_rob_cycles": [10, 11, 12, 13],
            "to_int_cycles": [10, 11],
            "std_cycles": [2, 3, 4, 5],
        },
        {
            "name": "partial_dual_lane",
            "second_sta_cycle": 2,
            "std_schedule": {
                2: [(0, 0, rd_l), (1, 1, rs2_l)],
                4: [(0, 2, rd_h), (1, 3, rs2_h)],
            },
            "resp_cycle": 7,
            "total_cycles": 15,
            "req_cycle": 6,
            "to_rob_cycles": [9, 10, 11, 12],
            "to_int_cycles": [9, 10],
            "std_cycles": [2, 2, 4, 4],
        },
    ]
    expected_slot = []
    actual_slot = []
    expected_count = []
    actual_count = []
    for sc in subcases:
        trace, sta1, sta2, rob_a = await _run_casq(
            env,
            second_sta_cycle=sc["second_sta_cycle"],
            std_schedule=sc["std_schedule"],
            resp_cycle=sc["resp_cycle"],
            total_cycles=sc["total_cycles"],
            rd_l=rd_l, rs2_l=rs2_l, rd_h=rd_h, rs2_h=rs2_h,
            src0=src0, paddr=paddr, data=data,
        )
        h = trace.harvest()
        expected_slot.append({
            "case": sc["name"],
            "dcache_req": [{
                "cycle": sc["req_cycle"], "valid": 1,
                "cmd": oracle_cmd(AMO_OPCODE_CAS, SIZE_Q),
                "vaddr": oracle_vaddr(src0),
                "addr": oracle_addr(paddr),
                "word_idx": oracle_word_idx(paddr),
                "amo_data": (rs2_h << 64) | rs2_l,
                "amo_mask": 0xFFFF,
                "amo_cmp": (rd_h << 64) | rd_l,
            }],
        })
        expected_count.append({
            "case": sc["name"],
            "std_cycles": sc["std_cycles"],
            "observed_cycles": [sc["req_cycle"]],
            "handshake_cycles": [sc["req_cycle"]],
            "no_early_request": True,
            "to_rob_cycles": sc["to_rob_cycles"],
            "to_int_cycles": sc["to_int_cycles"],
            "counts": {"to_rob": 4, "to_int_rf": 2},
            "idle_after": 1,
        })
        actual_slot.append({
            "case": sc["name"],
            "dcache_req": _proj(h["dcache_hs"], DC_REQ_KEYS),
        })
        actual_count.append({
            "case": sc["name"],
            "std_cycles": [e["cycle"] for e in h["std_sent"]],
            "observed_cycles": [e["cycle"] for e in h["dcache_obs"]],
            "handshake_cycles": [e["cycle"] for e in h["dcache_hs"]],
            "no_early_request": all(
                e["cycle"] >= max(sc["std_cycles"]) + 2
                for e in h["dcache_obs"]
            ),
            "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
            "to_int_cycles": [e["cycle"] for e in h["to_int_rf"]],
            "counts": {"to_rob": len(h["to_rob"]),
                       "to_int_rf": len(h["to_int_rf"])},
            "idle_after": h["ready_by_cycle"][sc["total_cycles"]],
        })
        # Check identity and data halves.
        expected_ints = [
            {"cycle": sc["to_int_cycles"][0], "valid": 1, "pdest": 0x21,
             "data": dl},
            {"cycle": sc["to_int_cycles"][1], "valid": 1, "pdest": 0x42,
             "data": dh},
        ]
        actual_ints = _proj(h["to_int_rf"], INT_KEYS)
        expected_slot[-1]["to_int_rf"] = expected_ints
        actual_slot[-1]["to_int_rf"] = actual_ints
        expected_slot[-1]["accepts_cycles"] = [1, 2]
        actual_slot[-1]["accepts_cycles"] = [e["cycle"] for e in h["accepts"]]

    ut_check("M-STD-CASQ-SLOT", expected=expected_slot, actual=actual_slot)
    ut_check("M-STD-CASQ-COUNT", expected=expected_count, actual=actual_count)
