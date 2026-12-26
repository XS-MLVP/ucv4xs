"""Batch 3 scenarios: TLB response alignment, fields and page-fault mapping."""

import pytest

from ut_project.env import (
    AMO_OPCODE_ADD,
    AMO_OPCODE_LR,
    SIZE_B,
    SIZE_D,
    SIZE_H,
    SIZE_Q,
    SIZE_W,
    StaRequest,
    StdRequest,
    encode_fu_op_type,
)
from ut_project.tests.scenario_helpers import (
    EXCEPTION_BITS,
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

ALIGN_MASK = {SIZE_B: 0, SIZE_H: 1, SIZE_W: 3, SIZE_D: 7, SIZE_Q: 15}
MISALIGN_OFFSET = {SIZE_H: 1, SIZE_W: 2, SIZE_D: 4, SIZE_Q: 8}
SIZE_ORDER = (SIZE_B, SIZE_H, SIZE_W, SIZE_D, SIZE_Q)


def _bits_list(one_bits):
    return [1 if b in one_bits else 0 for b in EXCEPTION_BITS]


def _rob_bits(rob):
    return [rob.get(f"exceptionVec_{b}") for b in EXCEPTION_BITS]


async def _run_case(env, *, op, size, src0, resp_fullva, paddr, data,
                    gpaddr, is_vs_nonleaf, exc, rob, pdest):
    set_controls(env)
    await pulse_redirect(env)
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(op, size), src0=src0,
        rob_idx_flag=rob[0], rob_idx_value=rob[1],
        rob_idx_is_former=rob[2], pdest=pdest,
    )
    stds = []
    if op != AMO_OPCODE_LR:
        stds = [StdRequest(lane=0, uop_idx=0, src0=0x55AA55AA55AA55AA ^ src0,
                           delay_cycles=0)]
    result = await standard_tx(
        env, sta, stds=stds,
        dtlb=[dtlb_resp(
            paddr=paddr, fullva=resp_fullva, gpaddr=gpaddr,
            is_vs_nonleaf=is_vs_nonleaf, **exc,
        )],
        dcache=[dcache_resp(data=data, id=0)],
    )
    return result_events(result)


@pytest.mark.asyncio
@pytest.mark.scenario("S-TLB-RESP-ALIGN")
async def test_scenario_tlb_resp_align(env, ut_check):
    """S-TLB-RESP-ALIGN (LR, ST, OK)."""

    exp_lr, act_lr = [], []
    exp_st, act_st = [], []
    exp_ok, act_ok = [], []
    idx = 0
    for op in (AMO_OPCODE_LR, AMO_OPCODE_ADD):
        for size in SIZE_ORDER:
            offsets = [(0, True)]
            if size == SIZE_B:
                offsets.append((7, True))
            else:
                offsets.append((MISALIGN_OFFSET[size], False))
            for offset, _ in offsets:
                cur = idx
                idx += 1
                base = 0x38000 + cur * 0x40
                src0 = base | offset
                paddr = (0x48000 + cur * 0x40) | offset
                data = (
                    ((0x89ABCDEF01234567 ^ (cur * 0x0101010101010101)) << 64)
                    | (0xFEDCBA9876543210 ^ (cur * 0x1111111111111111))
                ) & ((1 << 128) - 1)
                aligned = (src0 & ALIGN_MASK[size]) == 0
                rob = (cur & 1, (0x30 + cur) & 0xFF, (cur >> 1) & 1)
                pdest = (0x70 + cur) & 0xFF
                label = f"op={op},size={size},ofs={offset}"
                ev = await _run_case(
                    env, op=op, size=size, src0=src0, resp_fullva=src0,
                    paddr=paddr, data=data, gpaddr=0,
                    is_vs_nonleaf=0, exc={}, rob=rob, pdest=pdest,
                )
                rob_ev = ev["to_rob"][0] if ev["to_rob"] else {}
                if aligned:
                    exp_ok.append({
                        "case": label,
                        "exception_bits": [0 for _ in EXCEPTION_BITS],
                        "dcache_hs_cycles": [5],
                        "to_rob_cycles": [8],
                        "to_int_rf_cycles": [8],
                        "writeback_data": oracle_to_int_data(
                            data, size, paddr, False),
                        "completed": True,
                    })
                    act_ok.append({
                        "case": label,
                        "exception_bits": _rob_bits(rob_ev),
                        "dcache_hs_cycles": [
                            e["cycle"] for e in ev["dcache_hs"]
                        ],
                        "to_rob_cycles": [
                            e["cycle"] for e in ev["to_rob"]
                        ],
                        "to_int_rf_cycles": [
                            e["cycle"] for e in ev["to_int_rf"]
                        ],
                        "writeback_data": (
                            ev["to_int_rf"][0]["data"]
                            if ev["to_int_rf"] else None
                        ),
                        "completed": ev["completed"],
                    })
                else:
                    one_bit = 4 if op == AMO_OPCODE_LR else 6
                    rec_exp = {
                        "case": label,
                        "exception_bits": _bits_list({one_bit}),
                        "dcache_hs_count": 0,
                        "to_rob_count": 1,
                        "to_int_rf_count": 1,
                        "to_rob_cycle": 5,
                        "excinfo_present": True,
                        "completed": True,
                    }
                    rec_act = {
                        "case": label,
                        "exception_bits": _rob_bits(rob_ev),
                        "dcache_hs_count": len(ev["dcache_hs"]),
                        "to_rob_count": len(ev["to_rob"]),
                        "to_int_rf_count": len(ev["to_int_rf"]),
                        "to_rob_cycle": (
                            ev["to_rob"][0]["cycle"] if ev["to_rob"] else None
                        ),
                        "excinfo_present": len(ev["excinfo"]) > 0,
                        "completed": ev["completed"],
                    }
                    if op == AMO_OPCODE_LR:
                        exp_lr.append(rec_exp)
                        act_lr.append(rec_act)
                    else:
                        exp_st.append(rec_exp)
                        act_st.append(rec_act)
    run_checks(ut_check, [
        ("M-TLB-RESP-ALIGN-LR", exp_lr, act_lr),
        ("M-TLB-RESP-ALIGN-ST", exp_st, act_st),
        ("M-TLB-RESP-ALIGN-OK", exp_ok, act_ok),
    ])


PF_FIELDS = (
    ("pf_ld", 13), ("pf_st", 15), ("af_ld", 5),
    ("af_st", 7), ("gpf_ld", 21), ("gpf_st", 23),
)
PF_SUBSETS = (
    (),
    ("pf_ld",), ("pf_st",), ("af_ld",), ("af_st",),
    ("gpf_ld",), ("gpf_st",),
    ("pf_ld", "pf_st"), ("af_ld", "af_st"), ("gpf_ld", "gpf_st"),
    ("pf_ld", "af_st", "gpf_ld"), ("pf_st", "af_ld", "gpf_st"),
    tuple(name for name, _ in PF_FIELDS),
)


@pytest.mark.asyncio
@pytest.mark.scenario("S-TLB-RESP-PF")
async def test_scenario_tlb_resp_pf(env, ut_check):
    """S-TLB-RESP-PF (MAP, DONE)."""

    exp_map, act_map = [], []
    exp_done, act_done = [], []
    idx = 0
    for op in (AMO_OPCODE_LR, AMO_OPCODE_ADD):
        for subset in PF_SUBSETS:
            cur = idx
            idx += 1
            base = 0x3A000 + cur * 0x40
            src0 = base
            paddr = 0x4A000 + cur * 0x40
            gpaddr = (0x8000000000000000 | (cur * 0x0101010101010101))
            is_vs_nonleaf = cur & 1
            exc = {name: 1 for name in subset}
            rob = (cur & 1, (0x40 + cur) & 0xFF, (cur >> 1) & 1)
            pdest = (0xA0 + cur) & 0xFF
            data = (
                ((0x13579BDF2468ACE0 ^ (cur * 0x0101010101010101)) << 64)
                | (0x0FEDCBA987654321 ^ (cur * 0x1111111111111111))
            ) & ((1 << 128) - 1)
            label = f"op={op},exc={'+'.join(subset) if subset else 'none'}"
            ev = await _run_case(
                env, op=op, size=SIZE_W, src0=src0, resp_fullva=src0,
                paddr=paddr, data=data, gpaddr=gpaddr,
                is_vs_nonleaf=is_vs_nonleaf, exc=exc, rob=rob, pdest=pdest,
            )
            bits_expected = set()
            for name, bit in PF_FIELDS:
                if name in subset:
                    bits_expected.add(bit)
            rob_ev = ev["to_rob"][0] if ev["to_rob"] else {}
            exp_map.append({
                "case": label,
                "exception_bits": _bits_list(bits_expected),
                "unset_bits_zero": True,
            })
            rob_bits = _rob_bits(rob_ev)
            exp_bits = _bits_list(bits_expected)
            act_map.append({
                "case": label,
                "exception_bits": rob_bits,
                "unset_bits_zero": all(
                    rob_bits[i] == 0
                    for i, bit in enumerate(EXCEPTION_BITS)
                    if bit not in bits_expected
                ),
            })
            if subset:
                to_rob_cycle = (
                    ev["to_rob"][0]["cycle"] if ev["to_rob"] else None
                )
                exc_at = next(
                    (e for e in ev["excinfo"] if e["cycle"] == to_rob_cycle),
                    ev["excinfo"][0] if ev["excinfo"] else {},
                )
                exc_bits = [
                    exc_at.get(f"exceptionVec_{b}") for b in EXCEPTION_BITS
                ]
                exp_done.append({
                    "case": label,
                    "exception_path": True,
                    "dcache_hs_count": 0,
                    "to_rob_count": 1,
                    "to_int_rf_count": 1,
                    "to_rob_cycle": 5,
                    "completed": True,
                    "excinfo_present": True,
                    "excinfo_bits": exp_bits,
                    "to_rob_bits": exp_bits,
                    "excinfo_matches_to_rob": True,
                    "exc_robIdx": list(rob),
                    "exc_vaddr": src0,
                    "exc_gpaddr": gpaddr,
                    "exc_is_vs_nonleaf": is_vs_nonleaf,
                })
                act_done.append({
                    "case": label,
                    "exception_path": len(ev["excinfo"]) > 0,
                    "dcache_hs_count": len(ev["dcache_hs"]),
                    "to_rob_count": len(ev["to_rob"]),
                    "to_int_rf_count": len(ev["to_int_rf"]),
                    "to_rob_cycle": to_rob_cycle,
                    "completed": ev["completed"],
                    "excinfo_present": len(ev["excinfo"]) > 0,
                    "excinfo_bits": exc_bits,
                    "to_rob_bits": rob_bits,
                    "excinfo_matches_to_rob": exc_bits == rob_bits,
                    "exc_robIdx": [
                        exc_at.get("robIdx_flag"),
                        exc_at.get("robIdx_value"),
                        exc_at.get("robIdx_isFormer"),
                    ],
                    "exc_vaddr": exc_at.get("vaddr"),
                    "exc_gpaddr": exc_at.get("gpaddr"),
                    "exc_is_vs_nonleaf": exc_at.get("is_vs_nonleaf"),
                })
            else:
                exp_done.append({
                    "case": label,
                    "exception_path": False,
                    "dcache_hs_cycles": [5],
                    "to_rob_count": 1,
                    "to_int_rf_count": 1,
                    "to_rob_cycle": 8,
                    "to_int_rf_cycle": 8,
                    "excinfo_present": False,
                    "writeback_data": oracle_to_int_data(data, 2, paddr, False),
                    "completed": True,
                })
                act_done.append({
                    "case": label,
                    "exception_path": len(ev["excinfo"]) > 0,
                    "dcache_hs_cycles": [
                        e["cycle"] for e in ev["dcache_hs"]
                    ],
                    "to_rob_count": len(ev["to_rob"]),
                    "to_int_rf_count": len(ev["to_int_rf"]),
                    "to_rob_cycle": (
                        ev["to_rob"][0]["cycle"] if ev["to_rob"] else None
                    ),
                    "to_int_rf_cycle": (
                        ev["to_int_rf"][0]["cycle"] if ev["to_int_rf"] else None
                    ),
                    "excinfo_present": len(ev["excinfo"]) > 0,
                    "writeback_data": (
                        ev["to_int_rf"][0]["data"] if ev["to_int_rf"] else None
                    ),
                    "completed": ev["completed"],
                })
    run_checks(ut_check, [
        ("M-TLB-RESP-PF-MAP", exp_map, act_map),
        ("M-TLB-RESP-PF-DONE", exp_done, act_done),
    ])


@pytest.mark.asyncio
@pytest.mark.scenario("S-TLB-RESP-FIELDS")
async def test_scenario_tlb_resp_fields(env, ut_check):
    """S-TLB-RESP-FIELDS (ADDR, EXINFO)."""

    cases = [
        dict(
            name="normal_lr_b", op=AMO_OPCODE_LR, size=SIZE_B,
            src0=0x0000000100000005, fullva=0x0000000012340005,
            paddr=0x0000000300A0000D, data=0x112233445566778899AABBCCDDEEFF00,
            gpaddr=0x1111222233334444, is_vs_nonleaf=1, exc={},
            rob=(1, 0x51, 0), pdest=0xA1, exception=False,
            writeback=0x112233445566778899AABBCCDDEEFF00,
        ),
        dict(
            name="normal_add_w", op=AMO_OPCODE_ADD, size=SIZE_W,
            src0=0x0000000100000014, fullva=0x0000000200000014,
            paddr=0x000000030000001C, data=0x8899AABBCCDDEEFF0011223344556677,
            gpaddr=0x5555666677778888, is_vs_nonleaf=0, exc={},
            rob=(0, 0x52, 1), pdest=0xA2, exception=False,
            writeback=0x11223344,
        ),
        dict(
            name="exc_lr_pf", op=AMO_OPCODE_LR, size=SIZE_W,
            src0=0x0000000400000034, fullva=0x0000000500000034,
            paddr=0x0000000600000034, data=0x00112233445566778899AABBCCDDEEFF,
            gpaddr=0x9999AAAABBBBCCCC, is_vs_nonleaf=1,
            exc={"pf_ld": 1}, rob=(1, 0x53, 0), pdest=0xA3,
            exception=True, writeback=None,
        ),
        dict(
            name="exc_add_af", op=AMO_OPCODE_ADD, size=SIZE_W,
            src0=0x0000000700000044, fullva=0x0000000800000044,
            paddr=0x0000000900000044, data=0xFFEEDDCCBBAA99887766554433221100,
            gpaddr=0xDDDDEEEEFFFF0000, is_vs_nonleaf=0,
            exc={"af_st": 1}, rob=(0, 0x54, 1), pdest=0xA4,
            exception=True, writeback=None,
        ),
    ]
    # Recompute exact writeback expectations from the documented oracle.
    cases[0]["writeback"] = oracle_to_int_data(
        cases[0]["data"], cases[0]["size"], cases[0]["paddr"], False)
    cases[1]["writeback"] = oracle_to_int_data(
        cases[1]["data"], cases[1]["size"], cases[1]["paddr"], False)
    exp_addr, act_addr = [], []
    exp_exc, act_exc = [], []
    for case in cases:
        ev = await _run_case(
            env, op=case["op"], size=case["size"], src0=case["src0"],
            resp_fullva=case["fullva"], paddr=case["paddr"],
            data=case["data"], gpaddr=case["gpaddr"],
            is_vs_nonleaf=case["is_vs_nonleaf"], exc=case["exc"],
            rob=case["rob"], pdest=case["pdest"],
        )
        rob_ev = ev["to_rob"][0] if ev["to_rob"] else {}
        hs = ev["dcache_hs"][0] if ev["dcache_hs"] else {}
        if not case["exception"]:
            exp_addr.append({
                "case": case["name"],
                "cache_req_addr": oracle_addr(case["paddr"]),
                "cache_req_vaddr": oracle_vaddr(case["fullva"]),
                "cache_req_word_idx": oracle_word_idx(case["paddr"]),
                "cache_hs_count": 1,
                "to_rob_count": 1,
                "to_int_rf_count": 1,
                "to_rob_cycle": 8,
                "writeback_data": case["writeback"],
                "completed": True,
            })
            act_addr.append({
                "case": case["name"],
                "cache_req_addr": hs.get("addr"),
                "cache_req_vaddr": hs.get("vaddr"),
                "cache_req_word_idx": hs.get("word_idx"),
                "cache_hs_count": len(ev["dcache_hs"]),
                "to_rob_count": len(ev["to_rob"]),
                "to_int_rf_count": len(ev["to_int_rf"]),
                "to_rob_cycle": (
                    ev["to_rob"][0]["cycle"] if ev["to_rob"] else None
                ),
                "writeback_data": (
                    ev["to_int_rf"][0]["data"] if ev["to_int_rf"] else None
                ),
                "completed": ev["completed"],
            })
        field_keys = ("robIdx_flag", "robIdx_value", "robIdx_isFormer",
                      "vaddr", "gpaddr", "is_vs_nonleaf")
        if case["exception"]:
            exp_exc.append({
                "case": case["name"],
                "exception_path": True,
                "robIdx_flag": case["rob"][0],
                "robIdx_value": case["rob"][1],
                "robIdx_isFormer": case["rob"][2],
                "vaddr": case["fullva"],
                "gpaddr": case["gpaddr"],
                "is_vs_nonleaf": case["is_vs_nonleaf"],
                "stable_while_valid": True,
                "dcache_hs_count": 0,
                "to_rob_count": 1,
                "to_int_rf_count": 1,
                "to_rob_cycle": 5,
                "completed": True,
            })
            first = ev["excinfo"][0] if ev["excinfo"] else {}
            stable = bool(ev["excinfo"]) and all(
                all(e.get(k) == first.get(k) for k in field_keys)
                for e in ev["excinfo"]
            )
            act_exc.append({
                "case": case["name"],
                "exception_path": len(ev["excinfo"]) > 0,
                "robIdx_flag": first.get("robIdx_flag"),
                "robIdx_value": first.get("robIdx_value"),
                "robIdx_isFormer": first.get("robIdx_isFormer"),
                "vaddr": first.get("vaddr"),
                "gpaddr": first.get("gpaddr"),
                "is_vs_nonleaf": first.get("is_vs_nonleaf"),
                "stable_while_valid": stable,
                "dcache_hs_count": len(ev["dcache_hs"]),
                "to_rob_count": len(ev["to_rob"]),
                "to_int_rf_count": len(ev["to_int_rf"]),
                "to_rob_cycle": (
                    ev["to_rob"][0]["cycle"] if ev["to_rob"] else None
                ),
                "completed": ev["completed"],
            })
        else:
            exp_exc.append({
                "case": case["name"],
                "exception_path": False,
                "robIdx_flag": None,
                "robIdx_value": None,
                "robIdx_isFormer": None,
                "vaddr": None,
                "gpaddr": None,
                "is_vs_nonleaf": None,
                "excinfo_count": 0,
            })
            act_exc.append({
                "case": case["name"],
                "exception_path": len(ev["excinfo"]) > 0,
                "robIdx_flag": (
                    ev["excinfo"][0].get("robIdx_flag") if ev["excinfo"]
                    else None
                ),
                "robIdx_value": (
                    ev["excinfo"][0].get("robIdx_value") if ev["excinfo"]
                    else None
                ),
                "robIdx_isFormer": (
                    ev["excinfo"][0].get("robIdx_isFormer") if ev["excinfo"]
                    else None
                ),
                "vaddr": ev["excinfo"][0].get("vaddr") if ev["excinfo"] else None,
                "gpaddr": (
                    ev["excinfo"][0].get("gpaddr") if ev["excinfo"] else None
                ),
                "is_vs_nonleaf": (
                    ev["excinfo"][0].get("is_vs_nonleaf") if ev["excinfo"]
                    else None
                ),
                "excinfo_count": len(ev["excinfo"]),
            })
    run_checks(ut_check, [
        ("M-TLB-RESP-ADDR", exp_addr, act_addr),
        ("M-TLB-RESP-EXINFO", exp_exc, act_exc),
    ])
