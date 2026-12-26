"""Batch 2 scenarios: PM/PMP/PBMT classification, trigger priority and breakpoints."""

import pytest

from ut_project.env import (
    AMO_OPCODE_ADD,
    AMO_OPCODE_LR,
    SIZE_W,
    StaRequest,
    StdRequest,
    encode_fu_op_type,
)
from ut_project.tests.scenario_helpers import (
    EXCEPTION_BITS,
    dcache_resp,
    dtlb_resp,
    oracle_to_int_data,
    pulse_redirect,
    program_trigger,
    result_events,
    set_controls,
    standard_tx,
)


def _pm_bits(op, pbmt, pmp_ld, pmp_st, pmp_mmio):
    is_lr = op == AMO_OPCODE_LR
    epa = bool(pmp_mmio or pbmt in (1, 2))
    is_mmio = int(pbmt == 2 or (pbmt == 0 and pmp_mmio))
    skip = bool(pmp_ld or pmp_st or epa)
    acc = bool(pmp_ld or epa)
    bit5 = int(acc and is_lr)
    bit7 = int(bool(pmp_st) or (acc and not is_lr))
    return is_mmio, skip, bit5, bit7


async def _run_pm_case(env, *, op, pbmt, pmp_ld, pmp_st, pmp_mmio, src0,
                       paddr, data, idx):
    set_controls(env, pmp_ld=pmp_ld, pmp_st=pmp_st, pmp_mmio=pmp_mmio)
    await pulse_redirect(env)
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(op, SIZE_W), src0=src0,
        rob_idx_value=(0x10 + idx) & 0xFF, rob_idx_flag=idx & 1,
        rob_idx_is_former=0, pdest=(0x20 + idx) & 0xFF,
    )
    stds = []
    if op != AMO_OPCODE_LR:
        stds = [StdRequest(lane=0, uop_idx=0, src0=0xCAFEBABE12345678,
                           delay_cycles=0)]
    result = await standard_tx(
        env, sta, stds=stds,
        dtlb=[dtlb_resp(paddr=paddr, fullva=src0, pbmt=pbmt)],
        dcache=[dcache_resp(data=data)],
    )
    return result_events(result), sta, data, paddr


@pytest.mark.asyncio
@pytest.mark.scenario("S-PM-MMIO")
async def test_scenario_pm_mmio(env, ut_check):
    """S-PM-MMIO (MMIO-FLAG, PA-SKIP, NORMAL)."""

    exp_flag, act_flag = [], []
    exp_skip, act_skip = [], []
    exp_norm, act_norm = [], []
    idx = 0
    for op in (AMO_OPCODE_LR, AMO_OPCODE_ADD):
        for pbmt in (0, 1, 2, 3):
            for pmp in range(8):
                pmp_ld = pmp & 1
                pmp_st = (pmp >> 1) & 1
                pmp_mmio = (pmp >> 2) & 1
                cur = idx
                idx += 1
                src0 = 0x10000 + cur * 0x10 + 4
                paddr = 0x20000 + cur * 0x10 + 4
                data = ((0x89ABCDEF01234567 ^ cur) << 64) | (
                    0xFEDCBA9876543210 ^ (cur * 0x0101010101010101))
                ev, sta, data, paddr = await _run_pm_case(
                    env, op=op, pbmt=pbmt, pmp_ld=pmp_ld, pmp_st=pmp_st,
                    pmp_mmio=pmp_mmio, src0=src0, paddr=paddr, data=data,
                    idx=cur,
                )
                is_mmio, skip, bit5, bit7 = _pm_bits(
                    op, pbmt, pmp_ld, pmp_st, pmp_mmio)
                label = f"op={op},pbmt={pbmt},ld={pmp_ld},st={pmp_st},mmio={pmp_mmio}"
                rob = ev["to_rob"][0] if ev["to_rob"] else {}
                exp_flag.append({"case": label, "isMMIO": is_mmio})
                act_flag.append({"case": label, "isMMIO": rob.get("isMMIO")})
                exc_count = 1 if skip else 0
                exp_skip.append({
                    "case": label, "exception_path": skip,
                    "dcache_hs_count": 0 if skip else 1,
                    "to_rob_count": 1, "to_int_rf_count": 1,
                    "to_rob_cycle": 5 if skip else 8,
                    "excinfo_present": bool(skip),
                })
                act_skip.append({
                    "case": label, "exception_path": len(ev["excinfo"]) > 0,
                    "dcache_hs_count": len(ev["dcache_hs"]),
                    "to_rob_count": len(ev["to_rob"]),
                    "to_int_rf_count": len(ev["to_int_rf"]),
                    "to_rob_cycle": (
                        ev["to_rob"][0]["cycle"] if ev["to_rob"] else None
                    ),
                    "excinfo_present": len(ev["excinfo"]) > 0,
                })
                if not skip:
                    exp_norm.append({
                        "case": label, "handshake_cycle": 5,
                        "to_rob_cycle": 8, "to_int_rf_cycle": 8,
                        "exc5": bit5, "exc7": bit7,
                        "writeback_data": oracle_to_int_data(
                            data, SIZE_W, paddr, False),
                        "completed": True,
                    })
                    act_norm.append({
                        "case": label,
                        "handshake_cycle": (
                            ev["dcache_hs"][0]["cycle"] if ev["dcache_hs"] else None
                        ),
                        "to_rob_cycle": (
                            ev["to_rob"][0]["cycle"] if ev["to_rob"] else None
                        ),
                        "to_int_rf_cycle": (
                            ev["to_int_rf"][0]["cycle"] if ev["to_int_rf"] else None
                        ),
                        "exc5": rob.get("exceptionVec_5"),
                        "exc7": rob.get("exceptionVec_7"),
                        "writeback_data": (
                            ev["to_int_rf"][0]["data"] if ev["to_int_rf"] else None
                        ),
                        "completed": ev["completed"],
                    })
    ut_check("M-PM-MMIO-FLAG", expected=exp_flag, actual=act_flag)
    ut_check("M-PM-PA-SKIP", expected=exp_skip, actual=act_skip)
    ut_check("M-PM-NORMAL", expected=exp_norm, actual=act_norm)


@pytest.mark.asyncio
@pytest.mark.scenario("S-PM-AFATTR")
async def test_scenario_pm_afattr(env, ut_check):
    """S-PM-AFATTR (AFATTR-LR, AFATTR-ST, AFATTR-SIDE)."""

    stimuli = [
        ("pmp_ld", 0, 1, 0, 0),
        ("pmp_st", 0, 0, 1, 0),
        ("pmp_mmio", 0, 0, 0, 1),
        ("pbmt_nc", 1, 0, 0, 0),
        ("pbmt_io", 2, 0, 0, 0),
    ]
    exp_lr, act_lr = [], []
    exp_st, act_st = [], []
    exp_side, act_side = [], []
    idx = 0
    for op in (AMO_OPCODE_LR, AMO_OPCODE_ADD):
        for label0, pbmt, pmp_ld, pmp_st, pmp_mmio in stimuli:
            cur = idx
            idx += 1
            src0 = 0x14000 + cur * 0x10 + 4
            paddr = 0x24000 + cur * 0x10 + 4
            data = ((0x80FF7F0089ABCDEF ^ cur) << 64) | (
                0x1234567890FEDCBA ^ cur)
            ev, sta, data, paddr = await _run_pm_case(
                env, op=op, pbmt=pbmt, pmp_ld=pmp_ld, pmp_st=pmp_st,
                pmp_mmio=pmp_mmio, src0=src0, paddr=paddr, data=data, idx=cur,
            )
            is_mmio, skip, bit5, bit7 = _pm_bits(
                op, pbmt, pmp_ld, pmp_st, pmp_mmio)
            label = f"{label0},lr={op == AMO_OPCODE_LR}"
            rob = ev["to_rob"][0] if ev["to_rob"] else {}
            rec_exp = {
                "case": label, "exc5": bit5, "exc7": bit7,
                "dcache_hs_count": 0, "excinfo_present": True,
                "to_rob_count": 1,
            }
            rec_act = {
                "case": label,
                "exc5": rob.get("exceptionVec_5"),
                "exc7": rob.get("exceptionVec_7"),
                "dcache_hs_count": len(ev["dcache_hs"]),
                "excinfo_present": len(ev["excinfo"]) > 0,
                "to_rob_count": len(ev["to_rob"]),
            }
            if op == AMO_OPCODE_LR:
                exp_lr.append(rec_exp)
                act_lr.append(rec_act)
            else:
                exp_st.append(rec_exp)
                act_st.append(rec_act)
            side_exp = "store" if bit7 else ("load" if bit5 else "none")
            side_act = (
                "store" if rob.get("exceptionVec_7") else
                ("load" if rob.get("exceptionVec_5") else "none")
            )
            exp_side.append({
                "case": label, "bits": [bit5, bit7], "side": side_exp,
                "pmp_st_does_not_set_lr_load": not (
                    pmp_st and op == AMO_OPCODE_LR and bit5),
            })
            act_side.append({
                "case": label,
                "bits": [rob.get("exceptionVec_5"), rob.get("exceptionVec_7")],
                "side": side_act,
                "pmp_st_does_not_set_lr_load": not (
                    pmp_st and op == AMO_OPCODE_LR and
                    rob.get("exceptionVec_5") == 1),
            })
    ut_check("M-PM-AFATTR-LR", expected=exp_lr, actual=act_lr)
    ut_check("M-PM-AFATTR-ST", expected=exp_st, actual=act_st)
    ut_check("M-PM-AFATTR-SIDE", expected=exp_side, actual=act_side)


@pytest.mark.asyncio
@pytest.mark.scenario("S-PM-PRIORITY")
async def test_scenario_pm_priority(env, ut_check):
    """S-PM-PRIORITY (SKIP, LATCH, FINISH)."""

    cases = [
        dict(name="no_exc_lr", op=AMO_OPCODE_LR, misalign=False,
             exc={}, trigger=False),
        dict(name="no_exc_nonlr", op=AMO_OPCODE_ADD, misalign=False,
             exc={}, trigger=False),
        dict(name="tlb_pf_lr", op=AMO_OPCODE_LR, misalign=False,
             exc={"pf_ld": 1}, trigger=False),
        dict(name="tlb_pf_nonlr", op=AMO_OPCODE_ADD, misalign=False,
             exc={"pf_st": 1}, trigger=False),
        dict(name="tlb_af_lr", op=AMO_OPCODE_LR, misalign=False,
             exc={"af_ld": 1}, trigger=False),
        dict(name="tlb_af_nonlr", op=AMO_OPCODE_ADD, misalign=False,
             exc={"af_st": 1}, trigger=False),
        dict(name="tlb_gpf_lr", op=AMO_OPCODE_LR, misalign=False,
             exc={"gpf_ld": 1}, trigger=False),
        dict(name="tlb_gpf_nonlr", op=AMO_OPCODE_ADD, misalign=False,
             exc={"gpf_st": 1}, trigger=False),
        dict(name="align_lr", op=AMO_OPCODE_LR, misalign=True,
             exc={}, trigger=False),
        dict(name="align_nonlr", op=AMO_OPCODE_ADD, misalign=True,
             exc={}, trigger=False),
        dict(name="trigger_lr", op=AMO_OPCODE_LR, misalign=False,
             exc={}, trigger=True),
        dict(name="trigger_nonlr", op=AMO_OPCODE_ADD, misalign=False,
             exc={}, trigger=True),
        dict(name="pf_plus_align_lr", op=AMO_OPCODE_LR, misalign=True,
             exc={"pf_ld": 1}, trigger=False),
        dict(name="trigger_plus_pf_lr", op=AMO_OPCODE_LR, misalign=False,
             exc={"pf_ld": 1}, trigger=True),
    ]
    exp_skip, act_skip = [], []
    exp_latch, act_latch = [], []
    exp_finish, act_finish = [], []
    for idx, case in enumerate(cases):
        op = case["op"]
        src0 = 0x16000 + idx * 0x10 + (2 if case["misalign"] else 0)
        paddr = 0x26000 + idx * 0x10
        data = 0x0123456789ABCDEF
        trig = case["trigger"]
        set_controls(
            env,
            trigger_enable_0=1 if trig else 0,
            trigger_debug_mode=0, trigger_can_raise_bp_exp=0,
        )
        if trig:
            await program_trigger(
                env, 0, match_type=0, select=0, action=1, chain=0,
                store=1, load=1, tdata2=src0,
            )
        await pulse_redirect(env)
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, SIZE_W), src0=src0,
            rob_idx_value=0x70 + idx, rob_idx_flag=idx & 1,
            rob_idx_is_former=0, pdest=0x80 + idx,
        )
        stds = []
        if op != AMO_OPCODE_LR:
            stds = [StdRequest(lane=0, uop_idx=0, src0=0x12345678,
                               delay_cycles=0)]
        result = await standard_tx(
            env, sta, stds=stds,
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0, **case["exc"])],
            dcache=[dcache_resp(data=data)],
        )
        ev = result_events(result)
        # Independent expected exception bits.
        bits = {bit: 0 for bit in EXCEPTION_BITS}
        for field, bit in (("pf_ld", 13), ("pf_st", 15), ("af_ld", 5),
                           ("af_st", 7), ("gpf_ld", 21), ("gpf_st", 23)):
            if case["exc"].get(field):
                bits[bit] = 1
        if case["misalign"]:
            bits[4 if op == AMO_OPCODE_LR else 6] = 1
        if trig:
            bits[3] = 1
        trigger_expected = 1 if trig else 0xF
        exception_path = bool(trig or case["misalign"] or case["exc"])
        label = case["name"]
        rob = ev["to_rob"][0] if ev["to_rob"] else {}
        exp_skip.append({
            "case": label, "exception_path": exception_path,
            "cache_hs_count": 0 if exception_path else 1,
            "to_rob_count": 1, "to_int_rf_count": 1,
            "to_rob_cycle": 5 if exception_path else 8,
        })
        act_skip.append({
            "case": label,
            "exception_path": len(ev["excinfo"]) > 0,
            "cache_hs_count": len(ev["dcache_hs"]),
            "to_rob_count": len(ev["to_rob"]),
            "to_int_rf_count": len(ev["to_int_rf"]),
            "to_rob_cycle": ev["to_rob"][0]["cycle"] if ev["to_rob"] else None,
        })
        exp_latch.append({
            "case": label, "trigger": trigger_expected,
            "breakPoint": bits[3],
            "exception_bits": [bits[b] for b in EXCEPTION_BITS],
        })
        act_latch.append({
            "case": label, "trigger": rob.get("trigger"),
            "breakPoint": rob.get("exceptionVec_3"),
            "exception_bits": [
                rob.get(f"exceptionVec_{b}") for b in EXCEPTION_BITS
            ],
        })
        first_exc = ev["excinfo"][0] if ev["excinfo"] else None
        exc_bits = (
            [first_exc.get(f"exceptionVec_{b}") for b in EXCEPTION_BITS]
            if first_exc else None
        )
        exp_finish.append({
            "case": label,
            "excinfo_present": exception_path,
            "excinfo_first_cycle": 5 if exception_path else None,
            "excinfo_bits": (
                [bits[b] for b in EXCEPTION_BITS] if exception_path else None
            ),
            "to_rob_count": 1, "to_int_rf_count": 1,
            "completed": True,
        })
        act_finish.append({
            "case": label,
            "excinfo_present": len(ev["excinfo"]) > 0,
            "excinfo_first_cycle": (
                ev["excinfo"][0]["cycle"] if ev["excinfo"] else None
            ),
            "excinfo_bits": exc_bits,
            "to_rob_count": len(ev["to_rob"]),
            "to_int_rf_count": len(ev["to_int_rf"]),
            "completed": ev["completed"],
        })
    ut_check("M-PM-PRIORITY-SKIP", expected=exp_skip, actual=act_skip)
    ut_check("M-PM-PRIORITY-LATCH", expected=exp_latch, actual=act_latch)
    ut_check("M-PM-PRIORITY-FINISH", expected=exp_finish, actual=act_finish)
