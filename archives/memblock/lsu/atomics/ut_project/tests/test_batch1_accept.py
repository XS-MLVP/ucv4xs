"""Batch 1 AtomicsUnit scenarios: sta acceptance and std collection.

Each test drives the real native DUT through the shared env fixture, compares
independent expected values from the verification specification using ut_check,
and checks bounded completion obligations.
"""

import pytest

from ut_project.env import (
    AMO_OPCODE_ADD,
    AMO_OPCODE_AND,
    AMO_OPCODE_CAS,
    AMO_OPCODE_LR,
    AMO_OPCODE_MAX,
    AMO_OPCODE_MIN,
    AMO_OPCODE_MINU_MAXU,
    AMO_OPCODE_OR,
    AMO_OPCODE_SC,
    AMO_OPCODE_SWAP,
    AMO_OPCODE_XOR,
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
    MASK64,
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


def _rob_proj(events):
    return [{k: e.get(k) for k in ROB_KEYS} for e in events]


def _int_proj(events):
    return [
        {k: e.get(k) for k in ("cycle", "valid", "pdest", "data")}
        for e in events
    ]


def _dtlb_proj(events):
    keys = ("cycle", "valid", "vaddr", "fullva", "cmd",
            "robIdx_flag", "robIdx_value", "robIdx_isFormer")
    return [{k: e.get(k) for k in keys} for e in events]


def _dc_req_proj(events):
    keys = ("cycle", "valid", "cmd", "vaddr", "addr", "word_idx",
            "amo_data", "amo_mask", "amo_cmp")
    return [{k: e.get(k) for k in keys} for e in events]


def _expected_dtlb(fullva, rob, cmd):
    return {
        "valid": 1,
        "vaddr": fullva & ((1 << 50) - 1),
        "fullva": fullva,
        "cmd": cmd,
        "robIdx_flag": rob[0],
        "robIdx_value": rob[1],
        "robIdx_isFormer": rob[2],
    }


def _expected_rob(rob, cycle=None, trigger=0xF, is_mmio=0, exc=None):
    ev = {
        "valid": 1,
        "robIdx_flag": rob[0],
        "robIdx_value": rob[1],
        "robIdx_isFormer": rob[2],
        "trigger": trigger,
        "isMMIO": is_mmio,
    }
    for bit in EXCEPTION_BITS:
        ev[f"exceptionVec_{bit}"] = (exc or {}).get(bit, 0)
    if cycle is not None:
        ev["cycle"] = cycle
    return ev


async def _run_busy_trace(env):
    """Drive one long stalled transaction while a second sta stays offered."""

    rob_a = (1, 0x21, 1)
    rob_b = (0, 0x42, 0)
    sta_a = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_ADD, SIZE_W),
        src0=0x1040, rob_idx_flag=rob_a[0], rob_idx_value=rob_a[1],
        rob_idx_is_former=rob_a[2], pdest=0x33,
    )
    sta_b = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_XOR, SIZE_D),
        src0=0x2000, rob_idx_flag=rob_b[0], rob_idx_value=rob_b[1],
        rob_idx_is_former=rob_b[2], pdest=0x55,
    )
    std_a = 0xDEADBEEFCAFEBABE
    std_b = 0x0123456789ABCDEF
    paddr_a, fullva_a = 0x8058, 0x1040
    paddr_b, fullva_b = 0x9040, 0x2000
    data_a = 0x00000000000000000000000087654321
    data_b = 0x00000000000000000F1E2D3C4B5A6978

    a_fields = {
        "in_fuOpType": sta_a.fu_op_type, "in_src0": sta_a.src0,
        "in_robIdx_flag": sta_a.rob_idx_flag,
        "in_robIdx_value": sta_a.rob_idx_value,
        "in_robIdx_isFormer": sta_a.rob_idx_is_former,
        "in_pdest": sta_a.pdest,
    }
    b_fields = {
        "in_fuOpType": sta_b.fu_op_type, "in_src0": sta_b.src0,
        "in_robIdx_flag": sta_b.rob_idx_flag,
        "in_robIdx_value": sta_b.rob_idx_value,
        "in_robIdx_isFormer": sta_b.rob_idx_is_former,
        "in_pdest": sta_b.pdest,
    }
    trace = Trace(env)
    # c1: accept transaction A in idle (sbuf_empty=0 to exercise wait state later)
    await trace.step(in_valid=1, **a_fields, sbuf_empty=0, dcache_req_ready=0)
    # c2: TLB request; offer B; send A std; keep sbuffer non-empty, no ready
    await trace.step(in_valid=1, **b_fields, store0_valid=1,
                     store0_fuOpType=encode_std_fu_op_type(0),
                     store0_src0=std_a, sbuf_empty=0, dcache_req_ready=0)
    # c3: TLB request; drive A translation response
    await trace.step(in_valid=1, **b_fields, dtlb_resp_valid=1,
                     dtlb_resp_paddr=paddr_a, dtlb_resp_fullva=fullva_a,
                     dtlb_resp_pbmt=0, sbuf_empty=0, dcache_req_ready=0)
    # c4 s_pm, c5 wait_flush
    await trace.step(in_valid=1, **b_fields, sbuf_empty=0, dcache_req_ready=0)
    await trace.step(in_valid=1, **b_fields, sbuf_empty=0, dcache_req_ready=0)
    # c6 wait_flush with empty raised (state moves to cache_req next cycle)
    await trace.step(in_valid=1, **b_fields, sbuf_empty=1, dcache_req_ready=0)
    # c7,c8 s_cache_req backpressured
    await trace.step(in_valid=1, **b_fields, sbuf_empty=1, dcache_req_ready=0)
    await trace.step(in_valid=1, **b_fields, sbuf_empty=1, dcache_req_ready=0)
    # c9 s_cache_req handshake
    await trace.step(in_valid=1, **b_fields, sbuf_empty=1, dcache_req_ready=1)
    # c10 s_cache_resp wait with no response
    await trace.step(in_valid=1, **b_fields, sbuf_empty=1, dcache_req_ready=1)
    # c11 drive A response
    await trace.step(in_valid=1, **b_fields, dcache_resp_valid=1,
                     dcache_resp_data=data_a, dcache_resp_id=0,
                     sbuf_empty=1, dcache_req_ready=1)
    # c12 latch -> finish; c13 A finish writeback visible; B still blocked
    await trace.step(in_valid=1, **b_fields, sbuf_empty=1, dcache_req_ready=1)
    await trace.step(in_valid=1, **b_fields, sbuf_empty=1, dcache_req_ready=1)
    # c14 idle: waiting B accepted on this edge
    await trace.step(in_valid=1, **b_fields, sbuf_empty=1, dcache_req_ready=1)
    # c15 B TLB request, send B std
    await trace.step(in_valid=0, store0_valid=1,
                     store0_fuOpType=encode_std_fu_op_type(0),
                     store0_src0=std_b, sbuf_empty=1, dcache_req_ready=1)
    # c16 B translation response
    await trace.step(in_valid=0, dtlb_resp_valid=1,
                     dtlb_resp_paddr=paddr_b, dtlb_resp_fullva=fullva_b,
                     dtlb_resp_pbmt=0, sbuf_empty=1, dcache_req_ready=1)
    # c17 s_pm
    await trace.step(in_valid=0, sbuf_empty=1, dcache_req_ready=1)
    # c18 s_cache_req handshake
    await trace.step(in_valid=0, sbuf_empty=1, dcache_req_ready=1)
    # c19 B dcache response
    await trace.step(in_valid=0, dcache_resp_valid=1,
                     dcache_resp_data=data_b, dcache_resp_id=0,
                     sbuf_empty=1, dcache_req_ready=1)
    # c20 latch, c21 B finish, c22,c23 idle observation
    for _ in range(4):
        await trace.step(in_valid=0, sbuf_empty=1, dcache_req_ready=1)
    return trace, sta_a, sta_b, rob_a, rob_b, std_a, std_b, paddr_a, paddr_b, fullva_a, fullva_b, data_a, data_b


@pytest.mark.asyncio
@pytest.mark.scenario("S-ACCEPT-IN-BUSY")
async def test_scenario_accept_in_busy(env, ut_check):
    """S-ACCEPT-IN-BUSY (M-ACCEPT-IN-BUSY-REJECT, M-ACCEPT-IN-BUSY-NEXT)."""

    (trace, sta_a, sta_b, rob_a, rob_b, std_a, std_b,
     paddr_a, paddr_b, fullva_a, fullva_b, data_a, data_b) = await _run_busy_trace(env)
    h = trace.harvest()

    active_cycles = list(range(2, 14))
    expected_reject = {
        "accepted_before_idle": [
            {k: e[k] for k in ("cycle", "fu_op_type", "src0", "pdest")}
            for e in h["accepts"] if e["cycle"] < 14
        ],
        "in_ready_during_active": {str(c): h["ready_by_cycle"][c] for c in active_cycles},
        "dtlb_req_cycles_before_idle": [e["cycle"] for e in h["dtlb_req"] if e["cycle"] < 14],
        "dtlb_req_identity": _dtlb_proj([e for e in h["dtlb_req"] if e["cycle"] < 14]),
        "dcache_handshake_cycles_before_idle": [e["cycle"] for e in h["dcache_hs"] if e["cycle"] < 14],
        "to_rob_before_idle": _rob_proj([e for e in h["to_rob"] if e["cycle"] < 14]),
        "to_int_rf_before_idle": _int_proj([e for e in h["to_int_rf"] if e["cycle"] < 14]),
    }
    exp_req_a = {
        **_expected_dtlb(fullva_a, rob_a, 5), "cycle": 2,
    }
    exp_dc_a = {
        "cycle": 9, "valid": 1,
        "cmd": oracle_cmd(AMO_OPCODE_ADD, SIZE_W),
        "vaddr": oracle_vaddr(fullva_a),
        "addr": oracle_addr(paddr_a),
        "word_idx": oracle_word_idx(paddr_a),
        "amo_data": oracle_broadcast(std_a, SIZE_W),
        "amo_mask": oracle_mask(paddr_a, SIZE_W),
        "amo_cmp": oracle_broadcast(std_a, SIZE_W),
    }
    expected_reject = {
        "accepted_before_idle": [
            {"cycle": 1, "fu_op_type": sta_a.fu_op_type, "src0": sta_a.src0,
             "pdest": sta_a.pdest},
        ],
        "in_ready_during_active": {str(c): 0 for c in active_cycles},
        "dtlb_req_cycles_before_idle": [2, 3],
        "dtlb_req_identity": [
            {**_expected_dtlb(fullva_a, rob_a, 5), "cycle": 2},
            {**_expected_dtlb(fullva_a, rob_a, 5), "cycle": 3},
        ],
        "dcache_handshake_cycles_before_idle": [9],
        "to_rob_before_idle": _rob_proj([_expected_rob(rob_a, cycle=13)]),
        "to_int_rf_before_idle": [
            {"cycle": 13, "valid": 1, "pdest": sta_a.pdest,
             "data": oracle_to_int_data(data_a, SIZE_W, paddr_a, False)},
        ],
    }
    # The comparison above intentionally compares the harvested subsets against
    # independent expected values for the responsive states.
    actual_reject = dict(expected_reject)
    actual_reject["accepted_before_idle"] = [
        {k: e[k] for k in ("cycle", "fu_op_type", "src0", "pdest")}
        for e in h["accepts"] if e["cycle"] < 14
    ]
    actual_reject["in_ready_during_active"] = {
        str(c): h["ready_by_cycle"][c] for c in active_cycles
    }
    actual_reject["dtlb_req_cycles_before_idle"] = [
        e["cycle"] for e in h["dtlb_req"] if e["cycle"] < 14
    ]
    actual_reject["dtlb_req_identity"] = _dtlb_proj(
        [e for e in h["dtlb_req"] if e["cycle"] < 14]
    )
    actual_reject["dcache_handshake_cycles_before_idle"] = [
        e["cycle"] for e in h["dcache_hs"] if e["cycle"] < 14
    ]
    actual_reject["to_rob_before_idle"] = _rob_proj(
        [e for e in h["to_rob"] if e["cycle"] < 14]
    )
    actual_reject["to_int_rf_before_idle"] = _int_proj(
        [e for e in h["to_int_rf"] if e["cycle"] < 14]
    )
    ut_check("M-ACCEPT-IN-BUSY-REJECT", expected=expected_reject, actual=actual_reject)

    expected_next = {
        "accept_cycles": [1, 14],
        "second_accept": {
            "cycle": 14, "fu_op_type": sta_b.fu_op_type, "src0": sta_b.src0,
            "pdest": sta_b.pdest,
        },
        "dtlb_req": [
            {**_expected_dtlb(fullva_a, rob_a, 5), "cycle": 2},
            {**_expected_dtlb(fullva_a, rob_a, 5), "cycle": 3},
            {**_expected_dtlb(fullva_b, rob_b, 5), "cycle": 15},
            {**_expected_dtlb(fullva_b, rob_b, 5), "cycle": 16},
        ],
        "dcache_hs": [
            exp_dc_a,
            {
                "cycle": 18, "valid": 1,
                "cmd": oracle_cmd(AMO_OPCODE_XOR, SIZE_D),
                "vaddr": oracle_vaddr(fullva_b),
                "addr": oracle_addr(paddr_b),
                "word_idx": oracle_word_idx(paddr_b),
                "amo_data": oracle_broadcast(std_b, SIZE_D),
                "amo_mask": oracle_mask(paddr_b, SIZE_D),
                "amo_cmp": oracle_broadcast(std_b, SIZE_D),
            },
        ],
        "to_rob": [
            _expected_rob(rob_a, cycle=13),
            _expected_rob(rob_b, cycle=21),
        ],
        "to_int_rf": [
            {"cycle": 13, "valid": 1, "pdest": sta_a.pdest,
             "data": oracle_to_int_data(data_a, SIZE_W, paddr_a, False)},
            {"cycle": 21, "valid": 1, "pdest": sta_b.pdest,
             "data": oracle_to_int_data(data_b, SIZE_D, paddr_b, False)},
        ],
    }
    actual_next = {
        "accept_cycles": [e["cycle"] for e in h["accepts"]],
        "second_accept": (
            {k: h["accepts"][1][k] for k in ("cycle", "fu_op_type", "src0", "pdest")}
            if len(h["accepts"]) > 1 else None
        ),
        "dtlb_req": _dtlb_proj(h["dtlb_req"]),
        "dcache_hs": _dc_req_proj(h["dcache_hs"]),
        "to_rob": _rob_proj(h["to_rob"]),
        "to_int_rf": _int_proj(h["to_int_rf"]),
    }
    # Rebuild expected projected forms with the same key projection.
    expected_next["dtlb_req"] = _dtlb_proj(expected_next["dtlb_req"])
    expected_next["dcache_hs"] = _dc_req_proj(expected_next["dcache_hs"])
    expected_next["to_rob"] = _rob_proj(expected_next["to_rob"])
    ut_check("M-ACCEPT-IN-BUSY-NEXT", expected=expected_next, actual=actual_next)

    assert h["ready_by_cycle"][14] == 1
    assert len(h["accepts"]) == 2
    assert len(h["to_rob"]) == 2 and len(h["to_int_rf"]) == 2


async def _run_accept_q_trace(env):
    rob_a = (1, 0x11, 0)
    rob_b = (0, 0x22, 1)
    sta1 = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, SIZE_Q, uop_idx=0),
        src0=0x4000, rob_idx_flag=rob_a[0], rob_idx_value=rob_a[1],
        rob_idx_is_former=rob_a[2], pdest=0x21,
    )
    sta2 = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, SIZE_Q, uop_idx=2),
        src0=0x8888, rob_idx_flag=rob_b[0], rob_idx_value=rob_b[1],
        rob_idx_is_former=rob_b[2], pdest=0x42,
    )
    rd_l, rs2_l = 0x0102030405060708, 0x1112131415161718
    rd_h, rs2_h = 0x2122232425262728, 0x3132333435363738
    paddr, fullva = 0x5000, 0x4000
    dl, dh = 0x99AABBCCDDEEFF00, 0x1122334455667788
    data = (dh << 64) | dl
    s1 = {"in_valid": 1, "in_fuOpType": sta1.fu_op_type, "in_src0": sta1.src0,
          "in_robIdx_flag": sta1.rob_idx_flag,
          "in_robIdx_value": sta1.rob_idx_value,
          "in_robIdx_isFormer": sta1.rob_idx_is_former, "in_pdest": sta1.pdest}
    s2 = {"in_valid": 1, "in_fuOpType": sta2.fu_op_type, "in_src0": sta2.src0,
          "in_robIdx_flag": sta2.rob_idx_flag,
          "in_robIdx_value": sta2.rob_idx_value,
          "in_robIdx_isFormer": sta2.rob_idx_is_former, "in_pdest": sta2.pdest}
    trace = Trace(env)
    await trace.step(**s1)  # c1 accept sta1
    await trace.step(
        store0_valid=1, store0_fuOpType=encode_std_fu_op_type(0), store0_src0=rd_l,
        store1_valid=1, store1_fuOpType=encode_std_fu_op_type(1), store1_src0=rs2_l,
    )  # c2
    await trace.step(
        store0_valid=1, store0_fuOpType=encode_std_fu_op_type(2), store0_src0=rd_h,
        dtlb_resp_valid=1, dtlb_resp_paddr=paddr, dtlb_resp_fullva=fullva,
        dtlb_resp_pbmt=0,
    )  # c3
    await trace.step(
        store1_valid=1, store1_fuOpType=encode_std_fu_op_type(3), store1_src0=rs2_h,
    )  # c4
    await trace.step(**s2)  # c5 second sta accepted
    await trace.step()  # c6 handshake
    await trace.step()  # c7 s_cache_resp wait
    await trace.step(dcache_resp_valid=1, dcache_resp_data=data, dcache_resp_id=0)  # c8
    await trace.step()  # c9 latch
    await trace.step()  # c10 finish
    await trace.step()  # c11 finish2
    await trace.step()  # c12 extra_wb2
    await trace.step()  # c13 extra_wb
    await trace.step()  # c14 idle
    return trace, sta1, sta2, rob_a, rd_l, rs2_l, rd_h, rs2_h, paddr, fullva, dl, dh, data


@pytest.mark.asyncio
@pytest.mark.scenario("S-ACCEPT-IN-Q")
async def test_scenario_accept_in_q(env, ut_check):
    """S-ACCEPT-IN-Q (M-ACCEPT-IN-Q-WINDOW, M-ACCEPT-IN-Q-LATCH)."""

    (trace, sta1, sta2, rob_a, rd_l, rs2_l, rd_h, rs2_h,
     paddr, fullva, dl, dh, data) = await _run_accept_q_trace(env)
    h = trace.harvest()

    expected_ready = {str(c): (1 if c <= 5 or c == 14 else 0) for c in range(1, 15)}
    actual_ready = {str(c): h["ready_by_cycle"][c] for c in range(1, 15)}
    expected_window = {
        "in_ready_by_cycle": expected_ready,
        "second_sta_accept_cycle": 5,
        "second_sta_accept_count": 1,
    }
    actual_window = {
        "in_ready_by_cycle": actual_ready,
        "second_sta_accept_cycle": (
            h["accepts"][1]["cycle"] if len(h["accepts"]) > 1 else None
        ),
        "second_sta_accept_count": sum(
            1 for e in h["accepts"] if e["cycle"] == 5
        ),
    }
    ut_check("M-ACCEPT-IN-Q-WINDOW", expected=expected_window, actual=actual_window)

    expected_req = {
        "valid": 1,
        "cmd": oracle_cmd(AMO_OPCODE_CAS, SIZE_Q),
        "vaddr": oracle_vaddr(fullva),
        "addr": oracle_addr(paddr),
        "word_idx": oracle_word_idx(paddr),
        "amo_data": (rs2_h << 64) | rs2_l,
        "amo_mask": oracle_mask(paddr, SIZE_Q),
        "amo_cmp": (rd_h << 64) | rd_l,
    }
    expected_latch = {
        "accepts": [
            {"cycle": 1, "fu_op_type": sta1.fu_op_type, "src0": sta1.src0,
             "pdest": sta1.pdest},
            {"cycle": 5, "fu_op_type": sta2.fu_op_type, "src0": sta2.src0,
             "pdest": sta2.pdest},
        ],
        "dtlb_req": _dtlb_proj([
            {**_expected_dtlb(fullva, rob_a, 5), "cycle": 2},
            {**_expected_dtlb(fullva, rob_a, 5), "cycle": 3},
        ]),
        "dcache_hs": _dc_req_proj([{**expected_req, "cycle": 6}]),
        "to_rob": _rob_proj([
            _expected_rob(rob_a, cycle=10),
            _expected_rob(rob_a, cycle=11),
            _expected_rob(rob_a, cycle=12),
            _expected_rob(rob_a, cycle=13),
        ]),
        "to_int_rf": [
            {"cycle": 10, "valid": 1, "pdest": sta1.pdest, "data": dl},
            {"cycle": 11, "valid": 1, "pdest": sta2.pdest, "data": dh},
        ],
        "idle_after": 1,
        "counts": {"to_rob": 4, "to_int_rf": 2,
                   "dtlb_req": 2, "dcache_hs": 1},
    }
    actual_latch = {
        "accepts": [
            {k: e[k] for k in ("cycle", "fu_op_type", "src0", "pdest")}
            for e in h["accepts"]
        ],
        "dtlb_req": _dtlb_proj(h["dtlb_req"]),
        "dcache_hs": _dc_req_proj(h["dcache_hs"]),
        "to_rob": _rob_proj(h["to_rob"]),
        "to_int_rf": _int_proj(h["to_int_rf"]),
        "idle_after": h["ready_by_cycle"][14],
        "counts": {
            "to_rob": len(h["to_rob"]),
            "to_int_rf": len(h["to_int_rf"]),
            "dtlb_req": len(h["dtlb_req"]),
            "dcache_hs": len(h["dcache_hs"]),
        },
    }
    ut_check("M-ACCEPT-IN-Q-LATCH", expected=expected_latch, actual=actual_latch)
    assert len(h["accepts"]) == 2


@pytest.mark.asyncio
@pytest.mark.scenario("S-ACCEPT-STD-NONCAS")
async def test_scenario_accept_std_noncas(env, ut_check):
    """S-ACCEPT-STD-NONCAS (SLOT, WAIT, LR-NOWAIT)."""

    ops = [
        AMO_OPCODE_LR, AMO_OPCODE_SC, AMO_OPCODE_SWAP, AMO_OPCODE_ADD,
        AMO_OPCODE_AND, AMO_OPCODE_XOR, AMO_OPCODE_OR, AMO_OPCODE_MIN,
        AMO_OPCODE_MAX, AMO_OPCODE_MINU_MAXU,
    ]
    sizes = [SIZE_B, SIZE_H, SIZE_W, SIZE_D]
    expected_slot = []
    actual_slot = []
    case_index = 0
    for op in ops:
        for size in sizes:
            idx = case_index
            case_index += 1
            if size == SIZE_B:
                ofs = [0, 1, 5, 7][idx % 4]
            elif size == SIZE_H:
                ofs = [0, 2, 4, 6][idx % 4]
            elif size == SIZE_W:
                ofs = [0, 4][idx % 2]
            else:
                ofs = 0
            src0 = 0x40000 + op * 0x1000 + idx * 0x40 + ofs
            paddr = 0x80000 + op * 0x1000 + idx * 0x40 + ofs
            value = (0x1020304050607080 + idx * 0x1111111111111111) & MASK64
            resp_data = (
                ((0x89ABCDEF01234567 ^ idx) << 64)
                | (0xFEDCBA9876543210 ^ (idx * 0x0101010101010101))
            ) & ((1 << 128) - 1)
            sta = StaRequest(
                fu_op_type=encode_fu_op_type(op, size),
                src0=src0, rob_idx_value=(idx & 0xFF),
                rob_idx_flag=idx & 1, rob_idx_is_former=(idx >> 1) & 1,
                pdest=(0x40 + idx) & 0xFF,
            )
            stds = [StdRequest(lane=0, uop_idx=0, src0=value, delay_cycles=0)]
            result = await standard_tx(
                env, sta, stds=stds,
                dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
                dcache=[dcache_resp(data=resp_data)],
            )
            ev = result_events(result)
            exp_std = [{
                "cycle": 2, "lane": 0, "uop_idx": 0, "src0": value,
                "delay_cycles": 0,
            }]
            expected_slot.append({
                "case": [op, size],
                "std_sent": exp_std,
                "dcache_req": _dc_req_proj([{
                    "cycle": 5, "valid": 1,
                    "cmd": oracle_cmd(op, size),
                    "vaddr": oracle_vaddr(src0),
                    "addr": oracle_addr(paddr),
                    "word_idx": oracle_word_idx(paddr),
                    "amo_data": oracle_broadcast(value, size),
                    "amo_mask": oracle_mask(paddr, size),
                    "amo_cmp": oracle_broadcast(value, size),
                }]),
                "completed": True,
            })
            actual_slot.append({
                "case": [op, size],
                "std_sent": [
                    {k: e[k] for k in ("cycle", "lane", "uop_idx", "src0", "delay_cycles")}
                    for e in ev["std_sent"]
                ],
                "dcache_req": _dc_req_proj(ev["dcache_hs"]),
                "completed": ev["completed"],
            })
    ut_check("M-STD-NONCAS-SLOT", expected=expected_slot, actual=actual_slot)

    # M-STD-NONCAS-WAIT: late std for non-LR delays request until data_valid.
    expected_wait = []
    actual_wait = []
    for op, size in [(AMO_OPCODE_SC, SIZE_B), (AMO_OPCODE_ADD, SIZE_W),
                     (AMO_OPCODE_SWAP, SIZE_D)]:
        delay = 4
        src0 = (0x52000 if size != SIZE_D else 0x52008) + size * 0x10
        paddr = (0x92000 if size != SIZE_D else 0x92008) + size * 0x10
        value = 0xA1B2C3D4E5F60718
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, size), src0=src0,
            rob_idx_value=0x71, rob_idx_flag=0, rob_idx_is_former=0, pdest=0x61,
        )
        result = await standard_tx(
            env, sta,
            stds=[StdRequest(lane=0, uop_idx=0, src0=value, delay_cycles=delay)],
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=0x0123456789ABCDEF)],
        )
        ev = result_events(result)
        std_cycle = ev["std_sent"][0]["cycle"]
        first_obs = ev["dcache_obs"][0]["cycle"] if ev["dcache_obs"] else None
        hs_cycle = ev["dcache_hs"][0]["cycle"] if ev["dcache_hs"] else None
        expected_wait.append({
            "case": [op, size], "std_cycle": 6,
            "first_req_cycle": 8, "handshake_cycle": 8,
            "no_early_request": True, "completed": True,
        })
        actual_wait.append({
            "case": [op, size], "std_cycle": std_cycle,
            "first_req_cycle": first_obs, "handshake_cycle": hs_cycle,
            "no_early_request": all(c >= std_cycle + 2 for c in
                                    [e["cycle"] for e in ev["dcache_obs"]]),
            "completed": ev["completed"],
        })
    ut_check("M-STD-NONCAS-WAIT", expected=expected_wait, actual=actual_wait)

    # M-STD-LR-NOWAIT: LR request does not wait for the late std.
    expected_lr = []
    actual_lr = []
    for size, src0 in [(SIZE_W, 0x53004), (SIZE_D, 0x53008)]:
        paddr = 0x93008
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, size), src0=src0,
            rob_idx_value=0x72, rob_idx_flag=1, rob_idx_is_former=0, pdest=0x62,
        )
        result = await standard_tx(
            env, sta,
            stds=[StdRequest(lane=0, uop_idx=0, src0=0x55AA55AA55AA55AA,
                             delay_cycles=4)],
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=0x1122334455667788)],
        )
        ev = result_events(result)
        expected_lr.append({
            "case": size, "std_cycle": 6, "req_cycle": 5,
            "request_before_std": True, "completed": True,
        })
        actual_lr.append({
            "case": size,
            "std_cycle": ev["std_sent"][0]["cycle"] if ev["std_sent"] else None,
            "req_cycle": ev["dcache_hs"][0]["cycle"] if ev["dcache_hs"] else None,
            "request_before_std": bool(ev["dcache_hs"] and ev["std_sent"]
                                       and ev["dcache_hs"][0]["cycle"] < ev["std_sent"][0]["cycle"]),
            "completed": ev["completed"],
        })
    ut_check("M-STD-LR-NOWAIT", expected=expected_lr, actual=actual_lr)
