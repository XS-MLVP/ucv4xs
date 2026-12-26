"""Batch 4 scenario: toIntRf counts, fields, timing and AMOCAS.Q halves."""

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
    Trace,
    dcache_resp,
    dtlb_resp,
    oracle_to_int_data,
    oracle_to_int_q_halves,
    pulse_redirect,
    result_events,
    run_checks,
    set_controls,
    standard_tx,
)


async def _run_ordinary(env, *, op, size, src0, paddr, data, rob, pdest,
                        is_sc):
    set_controls(env)
    await pulse_redirect(env)
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(op, size), src0=src0,
        rob_idx_flag=rob[0], rob_idx_value=rob[1],
        rob_idx_is_former=rob[2], pdest=pdest,
    )
    stds = []
    if op != AMO_OPCODE_LR:
        stds = [StdRequest(lane=0, uop_idx=0,
                           src0=0x13572468ACE0BDF1 ^ src0,
                           delay_cycles=0)]
    result = await standard_tx(
        env, sta, stds=stds,
        dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
        dcache=[dcache_resp(data=data, id=0)],
    )
    ev = result_events(result)
    expected_data = oracle_to_int_data(data, size, paddr, is_sc)
    return ev, expected_data, [8], [8]


async def _run_cas_nonq_int(env, *, size, src0, paddr, data, rob, pdest):
    set_controls(env)
    await pulse_redirect(env)
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, size), src0=src0,
        rob_idx_flag=rob[0], rob_idx_value=rob[1],
        rob_idx_is_former=rob[2], pdest=pdest,
    )
    result = await standard_tx(
        env, sta,
        stds=[
            StdRequest(lane=0, uop_idx=0, src0=0x1111222233334444,
                       delay_cycles=0),
            StdRequest(lane=1, uop_idx=1, src0=0x5555666677778888,
                       delay_cycles=0),
        ],
        dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
        dcache=[dcache_resp(data=data, id=0)],
    )
    ev = result_events(result)
    expected_data = oracle_to_int_data(data, size, paddr, False)
    return ev, expected_data, [8, 9], [8]


async def _run_casq_int(env, *, src0, paddr, data, rob, pdest1, pdest2,
                        total_cycles=15):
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
        0x0A1B2C3D4E5F6071, 0x18293A4B5C6D7E8F,
        0x90A1B2C3D4E5F607, 0x8899AABBCCDDEEFF,
    )
    trace = Trace(env)
    for cycle in range(1, total_cycles + 1):
        upd = {}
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
                "dtlb_resp_fullva": src0, "dtlb_resp_pbmt": 0,
            })
        if cycle == 6:
            upd.update({
                "dcache_resp_valid": 1, "dcache_resp_data": data,
                "dcache_resp_id": 0,
            })
        await trace.step(**upd)
    h = trace.harvest()
    ev = {
        "to_rob": list(h["to_rob"]),
        "to_int_rf": list(h["to_int_rf"]),
        "completed": (
            h["ready_by_cycle"][total_cycles] == 1 and
            len(h["to_rob"]) == 4 and len(h["to_int_rf"]) == 2
        ),
    }
    low, high = oracle_to_int_q_halves(data, paddr)
    return ev, [low, high], [8, 9, 10, 11], [8, 9]


@pytest.mark.asyncio
@pytest.mark.scenario("S-WB-INT-BASE")
async def test_scenario_wb_int_base(env, ut_check):
    """S-WB-INT-BASE (COUNT, FIELDS, TIMING, HALF)."""

    ordinary_specs = [
        dict(label="lr_b", op=AMO_OPCODE_LR, size=SIZE_B,
             src0=0x5B003, paddr=0x6B003, rob=(1, 0x41, 0), pdest=0x71),
        dict(label="lr_d", op=AMO_OPCODE_LR, size=SIZE_D,
             src0=0x5B108, paddr=0x6B108, rob=(0, 0x42, 1), pdest=0x72),
        dict(label="sc_b", op=AMO_OPCODE_SC, size=SIZE_B,
             src0=0x5B205, paddr=0x6B205, rob=(1, 0x43, 1), pdest=0x73),
        dict(label="sc_w", op=AMO_OPCODE_SC, size=SIZE_W,
             src0=0x5B304, paddr=0x6B304, rob=(0, 0x44, 0), pdest=0x74),
        dict(label="add_b", op=AMO_OPCODE_ADD, size=SIZE_B,
             src0=0x5B403, paddr=0x6B403, rob=(1, 0x45, 0), pdest=0x75),
        dict(label="add_h", op=AMO_OPCODE_ADD, size=SIZE_H,
             src0=0x5B502, paddr=0x6B502, rob=(0, 0x46, 1), pdest=0x76),
        dict(label="add_w", op=AMO_OPCODE_ADD, size=SIZE_W,
             src0=0x5B604, paddr=0x6B604, rob=(1, 0x47, 1), pdest=0x77),
        dict(label="add_d", op=AMO_OPCODE_ADD, size=SIZE_D,
             src0=0x5B708, paddr=0x6B708, rob=(0, 0x48, 0), pdest=0x78),
    ]
    records = []
    for idx, spec in enumerate(ordinary_specs):
        data = (
            ((0x80FF7F0081FE7E01 ^ (idx * 0x0101010101010101)) << 64)
            | (0xFEDCBA9876543210 ^ (idx * 0x1111111111111111))
        ) & ((1 << 128) - 1)
        ev, expected_data, exp_to_rob, exp_to_int = await _run_ordinary(
            env, op=spec["op"], size=spec["size"], src0=spec["src0"],
            paddr=spec["paddr"], data=data, rob=spec["rob"],
            pdest=spec["pdest"], is_sc=spec["op"] == AMO_OPCODE_SC,
        )
        records.append({
            "label": spec["label"],
            "kind": "ordinary",
            "finish_beats": 1,
            "exp_pdest": spec["pdest"],
            "exp_data": expected_data,
            "exp_to_rob": exp_to_rob,
            "exp_to_int": exp_to_int,
            "ev": ev,
            "low_high": None,
        })

    cas_specs = [
        dict(label="cas_b", size=SIZE_B, src0=0x5B805, paddr=0x6B803,
             rob=(1, 0x49, 0), pdest=0x79),
        dict(label="cas_h", size=SIZE_H, src0=0x5B902, paddr=0x6B902,
             rob=(0, 0x4A, 1), pdest=0x7A),
        dict(label="cas_w", size=SIZE_W, src0=0x5BA04, paddr=0x6BA04,
             rob=(1, 0x4B, 1), pdest=0x7B),
        dict(label="cas_d", size=SIZE_D, src0=0x5BB08, paddr=0x6BB08,
             rob=(0, 0x4C, 0), pdest=0x7C),
    ]
    for idx, spec in enumerate(cas_specs):
        data = (
            ((0x7F8001FE02FD03FC ^ (idx * 0x0101010101010101)) << 64)
            | (0xA5A5A5A55A5A5A5A ^ (idx * 0x1111111111111111))
        ) & ((1 << 128) - 1)
        ev, expected_data, exp_to_rob, exp_to_int = await _run_cas_nonq_int(
            env, size=spec["size"], src0=spec["src0"],
            paddr=spec["paddr"], data=data, rob=spec["rob"],
            pdest=spec["pdest"],
        )
        records.append({
            "label": spec["label"],
            "kind": "cas_nonq",
            "finish_beats": 1,
            "exp_pdest": spec["pdest"],
            "exp_data": expected_data,
            "exp_to_rob": exp_to_rob,
            "exp_to_int": exp_to_int,
            "ev": ev,
            "low_high": None,
        })

    q_specs = [
        dict(label="cas_q_a", src0=0x5BC00, paddr=0x6BC00,
             rob=(1, 0x51, 0), pdest1=0x81, pdest2=0x82),
        dict(label="cas_q_b", src0=0x5BD00, paddr=0x6BD00,
             rob=(0, 0x52, 1), pdest1=0x83, pdest2=0x84),
    ]
    for idx, spec in enumerate(q_specs):
        data = (
            ((0x1122334455667788 ^ (idx * 0x0101010101010101)) << 64)
            | (0x99AABBCCDDEEFF00 ^ (idx * 0x1111111111111111))
        ) & ((1 << 128) - 1)
        ev, low_high, exp_to_rob, exp_to_int = await _run_casq_int(
            env, src0=spec["src0"], paddr=spec["paddr"], data=data,
            rob=spec["rob"], pdest1=spec["pdest1"],
            pdest2=spec["pdest2"],
        )
        records.append({
            "label": spec["label"],
            "kind": "cas_q",
            "finish_beats": 2,
            "exp_pdest": [spec["pdest1"], spec["pdest2"]],
            "exp_data": low_high,
            "exp_to_rob": exp_to_rob,
            "exp_to_int": exp_to_int,
            "ev": ev,
            "low_high": low_high,
        })

    exp_count, act_count = [], []
    exp_fields, act_fields = [], []
    exp_timing, act_timing = [], []
    exp_half, act_half = [], []
    for rec in records:
        label = rec["label"]
        ev = rec["ev"]
        act_to_rob = [e["cycle"] for e in ev["to_rob"]]
        act_to_int = [e["cycle"] for e in ev["to_int_rf"]]
        exp_count.append({
            "case": label,
            "to_int_rf_count": len(rec["exp_to_int"]),
            "to_int_rf_cycles": rec["exp_to_int"],
        })
        act_count.append({
            "case": label,
            "to_int_rf_count": len(ev["to_int_rf"]),
            "to_int_rf_cycles": act_to_int,
        })
        if rec["kind"] == "cas_q":
            exp_events = [
                {"cycle": rec["exp_to_int"][0],
                 "pdest": rec["exp_pdest"][0],
                 "data": rec["exp_data"][0]},
                {"cycle": rec["exp_to_int"][1],
                 "pdest": rec["exp_pdest"][1],
                 "data": rec["exp_data"][1]},
            ]
        else:
            exp_events = [{
                "cycle": rec["exp_to_int"][0],
                "pdest": rec["exp_pdest"],
                "data": rec["exp_data"],
            }]
        exp_fields.append({
            "case": label,
            "to_int_rf": exp_events,
        })
        act_fields.append({
            "case": label,
            "to_int_rf": [
                {"cycle": e["cycle"], "pdest": e["pdest"],
                 "data": e["data"]}
                for e in ev["to_int_rf"]
            ],
        })
        finish_beats = rec["finish_beats"]
        exp_timing.append({
            "case": label,
            "to_int_rf_cycles": rec["exp_to_int"],
            "to_rob_finish_cycles": rec["exp_to_rob"][:finish_beats],
            "to_rob_extra_wb_cycles": rec["exp_to_rob"][finish_beats:],
            "to_int_on_finish_beats_only": True,
            "no_to_int_rf_on_extra_wb": True,
            "no_to_int_rf_in_idle": True,
        })
        finish_cycles = act_to_rob[:finish_beats]
        extra_cycles = act_to_rob[finish_beats:]
        act_timing.append({
            "case": label,
            "to_int_rf_cycles": act_to_int,
            "to_rob_finish_cycles": finish_cycles,
            "to_rob_extra_wb_cycles": extra_cycles,
            "to_int_on_finish_beats_only": (
                act_to_int == finish_cycles and
                act_to_int == rec["exp_to_int"]
            ),
            "no_to_int_rf_on_extra_wb": all(
                c not in extra_cycles for c in act_to_int
            ),
            "no_to_int_rf_in_idle": (
                len(act_to_int) == len(rec["exp_to_int"]) and
                all(c <= max(act_to_rob) for c in act_to_int)
            ),
        })
        if rec["kind"] == "cas_q":
            beats = ev["to_int_rf"]
            exp_half.append({
                "case": label,
                "to_int_rf_count": 2,
                "pdest_pair": rec["exp_pdest"],
                "pdest_pair_distinct": True,
                "beat_data": rec["low_high"],
                "beat0_low_half": True,
                "beat1_high_half": True,
            })
            act_half.append({
                "case": label,
                "to_int_rf_count": len(beats),
                "pdest_pair": [e["pdest"] for e in beats],
                "pdest_pair_distinct": (
                    len(beats) == 2 and beats[0]["pdest"] != beats[1]["pdest"]
                ),
                "beat_data": [e["data"] for e in beats],
                "beat0_low_half": (
                    len(beats) >= 1 and
                    beats[0]["data"] == rec["low_high"][0]
                ),
                "beat1_high_half": (
                    len(beats) >= 2 and
                    beats[1]["data"] == rec["low_high"][1]
                ),
            })
    run_checks(ut_check, [
        ("M-WB-INT-COUNT", exp_count, act_count),
        ("M-WB-INT-FIELDS", exp_fields, act_fields),
        ("M-WB-INT-TIMING", exp_timing, act_timing),
        ("M-WB-INT-HALF", exp_half, act_half),
    ])
