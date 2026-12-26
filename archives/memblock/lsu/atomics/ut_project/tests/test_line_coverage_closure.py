"""Directed native-coverage closure scenarios for AtomicsUnit.

These cases provide legal stimulus for RTL branches and input/data-path bits that
were never exercised by the earlier directed and random suites.  Every case still
compares real DUT outputs against the independent port-history oracles in
scenario_helpers and checks bounded completion.
"""

import pytest

from ut_project.env import (
    AMO_OPCODE_ADD,
    AMO_OPCODE_CAS,
    SIZE_Q,
    SIZE_W,
    StaRequest,
    StdRequest,
    encode_fu_op_type,
    encode_std_fu_op_type,
)
from ut_project.tests.scenario_helpers import (
    Trace,
    dcache_resp,
    dtlb_resp,
    drive_control_cycle,
    oracle_addr,
    oracle_broadcast,
    oracle_cmd,
    oracle_mask,
    oracle_to_int_data,
    oracle_vaddr,
    oracle_word_idx,
    program_trigger,
    result_events,
    set_controls,
    standard_tx,
)

MASK64 = (1 << 64) - 1
DC_REQ_KEYS = ("valid", "cmd", "vaddr", "addr", "word_idx",
               "amo_data", "amo_mask", "amo_cmp")
INT_KEYS = ("valid", "pdest", "data")
DC_REQ_KEYS_CYCLE = ("cycle", "valid", "cmd", "vaddr", "addr", "word_idx",
                     "amo_data", "amo_mask", "amo_cmp")
INT_KEYS_CYCLE = ("cycle", "valid", "pdest", "data")


def _proj(events, keys):
    return [{k: e.get(k) for k in keys} for e in events]


async def _checked_add(env, *, label, addr, paddr, rs2, resp_data, rob, pdest):
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_ADD, SIZE_W),
        src0=addr, rob_idx_flag=rob[0], rob_idx_value=rob[1],
        rob_idx_is_former=rob[2], pdest=pdest,
    )
    result = await standard_tx(
        env, sta,
        stds=[StdRequest(lane=0, uop_idx=0, src0=rs2, delay_cycles=0)],
        dtlb=[dtlb_resp(paddr=paddr, fullva=addr)],
        dcache=[dcache_resp(data=resp_data, id=0)],
    )
    ev = result_events(result)
    expected = {
        "case": label,
        "dcache_req": [{
            "valid": 1,
            "cmd": oracle_cmd(AMO_OPCODE_ADD, SIZE_W),
            "vaddr": oracle_vaddr(addr),
            "addr": oracle_addr(paddr),
            "word_idx": oracle_word_idx(paddr),
            "amo_data": oracle_broadcast(rs2, SIZE_W),
            "amo_mask": oracle_mask(paddr, SIZE_W),
            "amo_cmp": oracle_broadcast(rs2, SIZE_W),
        }],
        "to_int_rf": [{
            "valid": 1,
            "pdest": pdest,
            "data": oracle_to_int_data(resp_data, SIZE_W, paddr, False),
        }],
        "counts": {"to_rob": 1, "to_int_rf": 1, "dcache_hs": 1},
        "breakpoint": 0,
        "trigger": 0xF,
        "completed": True,
    }
    actual = {
        "case": label,
        "dcache_req": _proj(ev["dcache_hs"], DC_REQ_KEYS),
        "to_int_rf": _proj(ev["to_int_rf"], INT_KEYS),
        "counts": {
            "to_rob": len(ev["to_rob"]),
            "to_int_rf": len(ev["to_int_rf"]),
            "dcache_hs": len(ev["dcache_hs"]),
        },
        "breakpoint": ev["to_rob"][0].get("exceptionVec_3") if ev["to_rob"] else None,
        "trigger": ev["to_rob"][0].get("trigger") if ev["to_rob"] else None,
        "completed": ev["completed"],
    }
    return expected, actual


@pytest.mark.asyncio
@pytest.mark.scenario("S-TRIGGER-CFG-WRITE")
async def test_native_trigger_cfg_all_bit_toggle(env, ut_check):
    """Legal CSR writes exercise all tdata2/action/select bits in every group."""

    set_controls(env)
    exp, act = [], []

    for j in range(4):
        await program_trigger(
            env, j, match_type=3, select=1, action=0xF, chain=1,
            store=1, load=1, tdata2=MASK64,
        )
    e, a = await _checked_add(
        env, label="cfg_all_ones", addr=0x1000, paddr=0x2000,
        rs2=0x0123456789ABCDEF, resp_data=0xFEDCBA9876543210,
        rob=(1, 0x31, 0), pdest=0x61,
    )
    exp.append(e); act.append(a)

    for j in range(4):
        await program_trigger(
            env, j, match_type=0, select=0, action=0, chain=0,
            store=0, load=0, tdata2=0,
        )
    e, a = await _checked_add(
        env, label="cfg_all_zero", addr=0x1040, paddr=0x2040,
        rs2=0xAAAAAAAAAAAAAAAA, resp_data=0x5555555555555555,
        rob=(0, 0x32, 1), pdest=0x62,
    )
    exp.append(e); act.append(a)

    ut_check("M-NATIVE-TRIGGER-CFG-TOGGLE", expected=exp, actual=act)


@pytest.mark.asyncio
@pytest.mark.scenario("S-TRIGGER-CFG-WRITE")
async def test_native_hartid_bit_toggle(env, ut_check):
    """Hart-id input bits are legal static configuration; toggle them both ways."""

    set_controls(env)
    for value in (0x3F, 0x00):
        env.set_static(hart_id=value)
        await drive_control_cycle(env)
    e, a = await _checked_add(
        env, label="hartid_zero", addr=0x1100, paddr=0x2100,
        rs2=0x0F0F0F0F0F0F0F0F, resp_data=0x123456789ABCDEF0,
        rob=(1, 0x33, 1), pdest=0x63,
    )
    ut_check("M-NATIVE-HARTID-TOGGLE", expected=[e], actual=[a])


async def _run_casq_lane1(env, *, rd_l, rs2_l, rd_h, rs2_h, pdest1, pdest2,
                          src0, paddr, data, resp_cycle=8, total_cycles=16):
    sta1 = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, SIZE_Q, uop_idx=0),
        src0=src0, rob_idx_flag=1, rob_idx_value=0x11,
        rob_idx_is_former=0, pdest=pdest1,
    )
    sta2 = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, SIZE_Q, uop_idx=2),
        src0=0x7777, rob_idx_flag=0, rob_idx_value=0x22,
        rob_idx_is_former=1, pdest=pdest2,
    )
    s1 = {"in_valid": 1, "in_fuOpType": sta1.fu_op_type, "in_src0": sta1.src0,
          "in_robIdx_flag": sta1.rob_idx_flag,
          "in_robIdx_value": sta1.rob_idx_value,
          "in_robIdx_isFormer": sta1.rob_idx_is_former, "in_pdest": sta1.pdest}
    s2 = {"in_valid": 1, "in_fuOpType": sta2.fu_op_type, "in_src0": sta2.src0,
          "in_robIdx_flag": sta2.rob_idx_flag,
          "in_robIdx_value": sta2.rob_idx_value,
          "in_robIdx_isFormer": sta2.rob_idx_is_former, "in_pdest": sta2.pdest}
    schedule = {
        2: [(0, 0, rd_l)],
        3: [(1, 1, rs2_l)],
        4: [(1, 2, rd_h)],
        5: [(0, 3, rs2_h)],
    }
    trace = Trace(env)
    for cycle in range(1, total_cycles + 1):
        upd = {}
        if cycle == 1:
            upd.update(s1)
        if cycle == 2:
            upd.update(s2)
        if cycle == 3:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                "dtlb_resp_fullva": src0, "dtlb_resp_pbmt": 0,
            })
        for lane, uop_idx, value in schedule.get(cycle, []):
            upd.update({
                f"store{lane}_valid": 1,
                f"store{lane}_fuOpType": encode_std_fu_op_type(uop_idx),
                f"store{lane}_src0": value,
            })
        if cycle == resp_cycle:
            upd.update({"dcache_resp_valid": 1,
                        "dcache_resp_data": data, "dcache_resp_id": 0})
        await trace.step(**upd)
    return trace.harvest()


@pytest.mark.asyncio
@pytest.mark.scenario("S-ACCEPT-STD-CAS-Q")
async def test_native_amocasq_lane1_rd_h_pdest2_toggle(env, ut_check):
    """AMOCAS.Q delivers rd_h on storeDataIn_1 and toggles pdest2[0]."""

    dl, dh = 0x99AABBCCDDEEFF00, 0x1122334455667788
    data = (dh << 64) | dl
    src0, paddr = 0x4000, 0x5000
    subcases = [
        {
            "name": "ones_pdest2_odd",
            "rd_l": 0x0102030405060708,
            "rs2_l": 0x1112131415161718,
            "rd_h": MASK64,
            "rs2_h": 0x3132333435363738,
            "pdest2": 0x43,
        },
        {
            "name": "zero_pdest2_even",
            "rd_l": 0x0102030405060708,
            "rs2_l": 0x1112131415161718,
            "rd_h": 0,
            "rs2_h": 0x3132333435363738,
            "pdest2": 0x42,
        },
    ]
    exp, act = [], []
    for sc in subcases:
        h = await _run_casq_lane1(
            env, rd_l=sc["rd_l"], rs2_l=sc["rs2_l"],
            rd_h=sc["rd_h"], rs2_h=sc["rs2_h"],
            pdest1=0x21, pdest2=sc["pdest2"],
            src0=src0, paddr=paddr, data=data,
        )
        exp.append({
            "case": sc["name"],
            "accepts_cycles": [1, 2],
            "dcache_req": [{
                "cycle": 7, "valid": 1,
                "cmd": oracle_cmd(AMO_OPCODE_CAS, SIZE_Q),
                "vaddr": oracle_vaddr(src0),
                "addr": oracle_addr(paddr),
                "word_idx": oracle_word_idx(paddr),
                "amo_data": (sc["rs2_h"] << 64) | sc["rs2_l"],
                "amo_mask": 0xFFFF,
                "amo_cmp": (sc["rd_h"] << 64) | sc["rd_l"],
            }],
            "to_int_rf": [
                {"cycle": 10, "valid": 1, "pdest": 0x21, "data": dl},
                {"cycle": 11, "valid": 1, "pdest": sc["pdest2"], "data": dh},
            ],
            "to_rob_cycles": [10, 11, 12, 13],
            "to_int_cycles": [10, 11],
            "idle_after": 1,
        })
        act.append({
            "case": sc["name"],
            "accepts_cycles": [e["cycle"] for e in h["accepts"]],
            "dcache_req": _proj(h["dcache_hs"], DC_REQ_KEYS_CYCLE),
            "to_int_rf": _proj(h["to_int_rf"], INT_KEYS_CYCLE),
            "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
            "to_int_cycles": [e["cycle"] for e in h["to_int_rf"]],
            "idle_after": h["ready_by_cycle"][16],
        })
    ut_check("M-NATIVE-CASQ-LANE1", expected=exp, actual=act)
