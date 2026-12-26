"""Batch 1 AtomicsUnit cache scenarios: cache error classification,
request field generation/backpressure and request gating.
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
    SIZE_B,
    SIZE_D,
    SIZE_H,
    SIZE_Q,
    SIZE_W,
    StaRequest,
    StdRequest,
    encode_fu_op_type,
    encode_std_fu_op_type,
    logic_int,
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
    oracle_vaddr,
    oracle_word_idx,
    result_events,
    standard_tx,
)

DC_REQ_KEYS = ("cycle", "valid", "cmd", "vaddr", "addr", "word_idx",
               "amo_data", "amo_mask", "amo_cmp")
STD_KEYS = ("cycle", "lane", "uop_idx", "src0")


def _proj(events, keys):
    return [{k: e.get(k) for k in keys} for e in events]


@pytest.mark.asyncio
@pytest.mark.scenario("S-CACHE-EXC")
async def test_scenario_cache_exc(env, ut_check):
    """S-CACHE-EXC (OFF, DENIED, CORRUPT, DENIED-PRIO)."""

    buckets = {"OFF": ([], []), "DENIED": ([], []),
               "CORRUPT": ([], []), "DENIED-PRIO": ([], [])}
    for enable in (0, 1):
        env.set_static(csr_cache_error_enable=enable)
        for op in (AMO_OPCODE_LR, AMO_OPCODE_ADD):
            for pattern in range(8):
                error = (pattern >> 0) & 1
                denied = (pattern >> 1) & 1
                corrupt = (pattern >> 2) & 1
                idx = pattern + (0 if op == AMO_OPCODE_LR else 8) + enable * 16
                src0 = 0x11000 + idx * 4
                paddr = 0x21000 + idx * 8
                sta = StaRequest(
                    fu_op_type=encode_fu_op_type(op, SIZE_W),
                    src0=src0, rob_idx_value=(0x20 + idx) & 0xFF,
                    rob_idx_flag=idx & 1, rob_idx_is_former=0,
                    pdest=(0x30 + idx) & 0xFF,
                )
                stds = []
                if op == AMO_OPCODE_ADD:
                    stds = [StdRequest(lane=0, uop_idx=0, src0=0xCAFEBABE12345678,
                                       delay_cycles=0)]
                result = await standard_tx(
                    env, sta, stds=stds,
                    dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
                    dcache=[dcache_resp(data=0x0123456789ABCDEF, id=0,
                                        error=error, tl_denied=denied,
                                        tl_corrupt=corrupt)],
                )
                ev = result_events(result)
                can = bool(enable and (error or denied or corrupt))
                bit5 = bit7 = bit19 = 0
                if can:
                    if denied:
                        if op == AMO_OPCODE_LR:
                            bit5 = 1
                        else:
                            bit7 = 1
                    elif error or corrupt:
                        bit19 = 1
                rob = ev["to_rob"][0]
                label = f"en={enable},lr={op == AMO_OPCODE_LR},e={error},d={denied},c={corrupt}"
                exp_rec = {
                    "case": label, "exc5": bit5, "exc7": bit7, "exc19": bit19,
                    "to_rob": 1, "to_int_rf": 1, "dcache_hs": 1,
                    "completed": True,
                }
                act_rec = {
                    "case": label,
                    "exc5": rob.get("exceptionVec_5"),
                    "exc7": rob.get("exceptionVec_7"),
                    "exc19": rob.get("exceptionVec_19"),
                    "to_rob": len(ev["to_rob"]),
                    "to_int_rf": len(ev["to_int_rf"]),
                    "dcache_hs": len(ev["dcache_hs"]),
                    "completed": ev["completed"],
                }
                if enable == 0:
                    bucket = "OFF"
                elif denied == 0 and (error or corrupt):
                    bucket = "CORRUPT"
                elif denied == 1 and not error and not corrupt:
                    bucket = "DENIED"
                elif denied == 1 and (error or corrupt):
                    bucket = "DENIED-PRIO"
                else:
                    continue
                buckets[bucket][0].append(exp_rec)
                buckets[bucket][1].append(act_rec)
    for cell, bucket in [
        ("M-CACHE-EXC-OFF", "OFF"),
        ("M-CACHE-EXC-DENIED", "DENIED"),
        ("M-CACHE-EXC-CORRUPT", "CORRUPT"),
        ("M-CACHE-EXC-DENIED-PRIO", "DENIED-PRIO"),
    ]:
        ut_check(cell, expected=buckets[bucket][0], actual=buckets[bucket][1])


async def _run_casq_req(env, *, src0, paddr, rd_l, rs2_l, rd_h, rs2_h, data):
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
                "store0_src0": rd_l,
                "store1_valid": 1, "store1_fuOpType": encode_std_fu_op_type(1),
                "store1_src0": rs2_l,
            })
        if cycle == 3:
            upd.update({
                "store0_valid": 1, "store0_fuOpType": encode_std_fu_op_type(2),
                "store0_src0": rd_h,
                "store1_valid": 1, "store1_fuOpType": encode_std_fu_op_type(3),
                "store1_src0": rs2_h,
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                "dtlb_resp_fullva": src0, "dtlb_resp_pbmt": 0,
            })
        if cycle == 6:
            upd.update({"dcache_resp_valid": 1, "dcache_resp_data": data})
        await trace.step(**upd)
    return trace.harvest()


@pytest.mark.asyncio
@pytest.mark.scenario("S-CACHE-REQ-OP")
async def test_scenario_cache_req_op(env, ut_check):
    """S-CACHE-REQ-OP (CMD, ADDR, DATA, MASK, BP)."""

    ops = [
        AMO_OPCODE_LR, AMO_OPCODE_SC, AMO_OPCODE_SWAP, AMO_OPCODE_ADD,
        AMO_OPCODE_AND, AMO_OPCODE_XOR, AMO_OPCODE_OR, AMO_OPCODE_MIN,
        AMO_OPCODE_MAX, AMO_OPCODE_MINU_MAXU,
    ]
    sizes = [SIZE_B, SIZE_H, SIZE_W, SIZE_D]
    expected = {cell: [] for cell in
                ("M-CACHE-REQ-CMD", "M-CACHE-REQ-ADDR",
                 "M-CACHE-REQ-DATA", "M-CACHE-REQ-MASK")}
    actual = {cell: [] for cell in expected}
    idx = 0
    for op in ops:
        for size in sizes:
            case_idx = idx
            idx += 1
            if size == SIZE_B:
                ofs = case_idx % 8
            elif size == SIZE_H:
                ofs = (case_idx % 4) * 2
            elif size == SIZE_W:
                ofs = (case_idx % 2) * 4
            else:
                ofs = 0
            src0 = 0x400000 + op * 0x1000 + (case_idx % 8) * 8 + ofs
            paddr = 0x800000 + op * 0x1000 + (case_idx % 8) * 8 + ofs
            value = (0x1020304050607080 + case_idx * 0x1111111111111111) & MASK64
            resp_data = (
                ((0x89ABCDEF01234567 ^ case_idx) << 64)
                | (0xFEDCBA9876543210 ^ (case_idx * 0x0101010101010101))
            ) & ((1 << 128) - 1)
            sta = StaRequest(
                fu_op_type=encode_fu_op_type(op, size), src0=src0,
                rob_idx_value=0x11, rob_idx_flag=0, rob_idx_is_former=0,
                pdest=0x21,
            )
            result = await standard_tx(
                env, sta,
                stds=[StdRequest(lane=0, uop_idx=0, src0=value, delay_cycles=0)],
                dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
                dcache=[dcache_resp(data=resp_data)],
            )
            ev = result_events(result)
            label = f"op={op},size={size}"
            exp_req = {
                "cmd": oracle_cmd(op, size),
                "vaddr": oracle_vaddr(src0),
                "addr": oracle_addr(paddr),
                "word_idx": oracle_word_idx(paddr),
                "amo_data": oracle_broadcast(value, size),
                "amo_mask": oracle_mask(paddr, size),
                "amo_cmp": oracle_broadcast(value, size),
            }
            actual_hs = ev["dcache_hs"][0] if ev["dcache_hs"] else {}
            expected["M-CACHE-REQ-CMD"].append({
                "case": label, "cmd": exp_req["cmd"],
                "completed": True,
            })
            actual["M-CACHE-REQ-CMD"].append({
                "case": label, "cmd": actual_hs.get("cmd"),
                "completed": ev["completed"],
            })
            expected["M-CACHE-REQ-ADDR"].append({
                "case": label, "vaddr": exp_req["vaddr"],
                "addr": exp_req["addr"], "word_idx": exp_req["word_idx"],
                "completed": True,
            })
            actual["M-CACHE-REQ-ADDR"].append({
                "case": label, "vaddr": actual_hs.get("vaddr"),
                "addr": actual_hs.get("addr"),
                "word_idx": actual_hs.get("word_idx"),
                "completed": ev["completed"],
            })
            expected["M-CACHE-REQ-DATA"].append({
                "case": label, "amo_data": exp_req["amo_data"],
                "amo_cmp": exp_req["amo_cmp"], "completed": True,
            })
            actual["M-CACHE-REQ-DATA"].append({
                "case": label, "amo_data": actual_hs.get("amo_data"),
                "amo_cmp": actual_hs.get("amo_cmp"),
                "completed": ev["completed"],
            })
            expected["M-CACHE-REQ-MASK"].append({
                "case": label, "amo_mask": exp_req["amo_mask"],
                "completed": True,
            })
            actual["M-CACHE-REQ-MASK"].append({
                "case": label, "amo_mask": actual_hs.get("amo_mask"),
                "completed": ev["completed"],
            })

    # AMOCAS.B/H/W/D with two std operands.
    for size in (SIZE_B, SIZE_H, SIZE_W, SIZE_D):
        case_idx = idx
        idx += 1
        ofs = {SIZE_B: 5, SIZE_H: 2, SIZE_W: 4, SIZE_D: 0}[size]
        src0 = 0x600000 + (case_idx % 8) * 8 + ofs
        paddr = 0xA00000 + (case_idx % 8) * 8 + ofs
        rd_l = (0x80FF7F00A55A1234 + case_idx) & MASK64
        rs2_l = (0x7F0080FF5AA5EDC0 + case_idx) & MASK64
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, size), src0=src0,
            rob_idx_value=0x12, rob_idx_flag=1, rob_idx_is_former=0,
            pdest=0x22,
        )
        result = await standard_tx(
            env, sta,
            stds=[
                StdRequest(lane=0, uop_idx=0, src0=rd_l, delay_cycles=0),
                StdRequest(lane=1, uop_idx=1, src0=rs2_l, delay_cycles=0),
            ],
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=0x112233445566778899AABBCCDDEEFF00)],
        )
        ev = result_events(result)
        label = f"cas,size={size}"
        exp_req = {
            "cmd": oracle_cmd(AMO_OPCODE_CAS, size),
            "vaddr": oracle_vaddr(src0),
            "addr": oracle_addr(paddr),
            "word_idx": oracle_word_idx(paddr),
            "amo_data": oracle_broadcast(rs2_l, size),
            "amo_mask": oracle_mask(paddr, size),
            "amo_cmp": oracle_broadcast(rd_l, size),
        }
        actual_hs = ev["dcache_hs"][0] if ev["dcache_hs"] else {}
        expected["M-CACHE-REQ-CMD"].append({"case": label, "cmd": exp_req["cmd"],
                                            "completed": True})
        actual["M-CACHE-REQ-CMD"].append({"case": label,
                                          "cmd": actual_hs.get("cmd"),
                                          "completed": ev["completed"]})
        expected["M-CACHE-REQ-ADDR"].append({
            "case": label, "vaddr": exp_req["vaddr"], "addr": exp_req["addr"],
            "word_idx": exp_req["word_idx"], "completed": True})
        actual["M-CACHE-REQ-ADDR"].append({
            "case": label, "vaddr": actual_hs.get("vaddr"),
            "addr": actual_hs.get("addr"),
            "word_idx": actual_hs.get("word_idx"),
            "completed": ev["completed"]})
        expected["M-CACHE-REQ-DATA"].append({
            "case": label, "amo_data": exp_req["amo_data"],
            "amo_cmp": exp_req["amo_cmp"], "completed": True})
        actual["M-CACHE-REQ-DATA"].append({
            "case": label, "amo_data": actual_hs.get("amo_data"),
            "amo_cmp": actual_hs.get("amo_cmp"),
            "completed": ev["completed"]})
        expected["M-CACHE-REQ-MASK"].append({
            "case": label, "amo_mask": exp_req["amo_mask"], "completed": True})
        actual["M-CACHE-REQ-MASK"].append({
            "case": label, "amo_mask": actual_hs.get("amo_mask"),
            "completed": ev["completed"]})

    # AMOCAS.Q with two sta and four std uops (dual-lane on two cycles).
    q_src0, q_paddr = 0xC000, 0xD000
    rd_l, rs2_l = 0x0102030405060708, 0x1112131415161718
    rd_h, rs2_h = 0x2122232425262728, 0x3132333435363738
    h = await _run_casq_req(
        env, src0=q_src0, paddr=q_paddr, rd_l=rd_l, rs2_l=rs2_l,
        rd_h=rd_h, rs2_h=rs2_h,
        data=(0x1122334455667788 << 64) | 0x99AABBCCDDEEFF00,
    )
    q_hs = h["dcache_hs"][0] if h["dcache_hs"] else {}
    label = "cas,size=Q"
    exp_req = {
        "cmd": oracle_cmd(AMO_OPCODE_CAS, SIZE_Q),
        "vaddr": oracle_vaddr(q_src0),
        "addr": oracle_addr(q_paddr),
        "word_idx": oracle_word_idx(q_paddr),
        "amo_data": (rs2_h << 64) | rs2_l,
        "amo_mask": 0xFFFF,
        "amo_cmp": (rd_h << 64) | rd_l,
    }
    q_ok = len(h["to_rob"]) == 4 and len(h["to_int_rf"]) == 2
    expected["M-CACHE-REQ-CMD"].append({"case": label, "cmd": exp_req["cmd"],
                                        "completed": True})
    actual["M-CACHE-REQ-CMD"].append({"case": label, "cmd": q_hs.get("cmd"),
                                      "completed": q_ok})
    expected["M-CACHE-REQ-ADDR"].append({
        "case": label, "vaddr": exp_req["vaddr"], "addr": exp_req["addr"],
        "word_idx": exp_req["word_idx"], "completed": True})
    actual["M-CACHE-REQ-ADDR"].append({
        "case": label, "vaddr": q_hs.get("vaddr"), "addr": q_hs.get("addr"),
        "word_idx": q_hs.get("word_idx"), "completed": q_ok})
    expected["M-CACHE-REQ-DATA"].append({
        "case": label, "amo_data": exp_req["amo_data"],
        "amo_cmp": exp_req["amo_cmp"], "completed": True})
    actual["M-CACHE-REQ-DATA"].append({
        "case": label, "amo_data": q_hs.get("amo_data"),
        "amo_cmp": q_hs.get("amo_cmp"), "completed": q_ok})
    expected["M-CACHE-REQ-MASK"].append({
        "case": label, "amo_mask": exp_req["amo_mask"], "completed": True})
    actual["M-CACHE-REQ-MASK"].append({
        "case": label, "amo_mask": q_hs.get("amo_mask"), "completed": q_ok})

    for cell in expected:
        ut_check(cell, expected=expected[cell], actual=actual[cell])

    # M-CACHE-REQ-BP: request fields stable under multi-cycle ready backpressure.
    bp_expected = []
    bp_actual = []
    for label, op, size in [
        ("lr,w", AMO_OPCODE_LR, SIZE_W),
        ("sc,w", AMO_OPCODE_SC, SIZE_W),
        ("add,w", AMO_OPCODE_ADD, SIZE_W),
        ("cas,d", AMO_OPCODE_CAS, SIZE_D),
    ]:
        src0 = 0x700000 + op * 8 + (4 if size == SIZE_W else 0)
        paddr = 0xB00000 + op * 8 + (4 if size == SIZE_W else 0)
        value = 0x1122334455667788
        state = {"seen": 0}

        def ready(step, snapshot, state=state):
            if logic_int(snapshot["dcache_req_valid"], "dcache_req_valid") == 1:
                state["seen"] += 1
                return 1 if state["seen"] > 3 else 0
            return 1

        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, size), src0=src0,
            rob_idx_value=0x13, rob_idx_flag=0, rob_idx_is_former=0,
            pdest=0x23,
        )
        if op == AMO_OPCODE_CAS:
            stds = [
                StdRequest(lane=0, uop_idx=0, src0=0x80FF7F00A55A1234,
                           delay_cycles=0),
                StdRequest(lane=1, uop_idx=1, src0=0x7F0080FF5AA5EDC0,
                           delay_cycles=0),
            ]
            exp_data = oracle_broadcast(0x7F0080FF5AA5EDC0, size)
            exp_cmp = oracle_broadcast(0x80FF7F00A55A1234, size)
        else:
            stds = [StdRequest(lane=0, uop_idx=0, src0=value, delay_cycles=0)]
            exp_data = oracle_broadcast(value, size)
            exp_cmp = oracle_broadcast(value, size)
        result = await standard_tx(
            env, sta, stds=stds,
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=0x0123456789ABCDEF)],
            dcache_ready=ready,
        )
        ev = result_events(result)
        obs = ev["dcache_obs"]
        fields = ("cmd", "vaddr", "addr", "word_idx",
                  "amo_data", "amo_mask", "amo_cmp")
        stable = bool(obs) and all(
            all(obs[0][k] == e[k] for k in fields) for e in obs
        )
        exp_fields = {
            "cmd": oracle_cmd(op, size),
            "vaddr": oracle_vaddr(src0),
            "addr": oracle_addr(paddr),
            "word_idx": oracle_word_idx(paddr),
            "amo_data": exp_data,
            "amo_mask": oracle_mask(paddr, size),
            "amo_cmp": exp_cmp,
        }
        bp_expected.append({
            "case": label,
            "observed_cycles": [5, 6, 7, 8],
            "handshake_cycles": [8],
            "stable_fields": True,
            "fields": exp_fields,
            "completed": True,
        })
        bp_actual.append({
            "case": label,
            "observed_cycles": [e["cycle"] for e in obs],
            "handshake_cycles": [e["cycle"] for e in ev["dcache_hs"]],
            "stable_fields": stable,
            "fields": ({k: ev["dcache_hs"][0].get(k) for k in fields}
                       if ev["dcache_hs"] else {}),
            "completed": ev["completed"],
        })
    ut_check("M-CACHE-REQ-BP", expected=bp_expected, actual=bp_actual)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CACHE-REQ-GATE")
async def test_scenario_cache_req_gate(env, ut_check):
    """S-CACHE-REQ-GATE (LR-GATE, DV-GATE)."""

    # LR: hold block_lr=1 through several s_cache_req cycles, then clear it.
    src0, paddr = 0x70004, 0x90004
    std_val = 0xAABBCCDDEEFF0011
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, SIZE_W),
        src0=src0, rob_idx_flag=1, rob_idx_value=0x61,
        rob_idx_is_former=0, pdest=0x81,
    )
    trace = Trace(env)
    trace.base["dcache_block_lr"] = 1
    s = {"in_valid": 1, "in_fuOpType": sta.fu_op_type, "in_src0": sta.src0,
         "in_robIdx_flag": sta.rob_idx_flag,
         "in_robIdx_value": sta.rob_idx_value,
         "in_robIdx_isFormer": sta.rob_idx_is_former, "in_pdest": sta.pdest}
    await trace.step(**s)  # c1 accept
    await trace.step(store0_valid=1, store0_fuOpType=encode_std_fu_op_type(0),
                     store0_src0=std_val)  # c2 TLB req, std
    await trace.step(dtlb_resp_valid=1, dtlb_resp_paddr=paddr,
                     dtlb_resp_fullva=src0, dtlb_resp_pbmt=0)  # c3 TLB resp
    await trace.step()  # c4 s_pm
    await trace.step()  # c5 s_cache_req block_lr=1
    await trace.step()  # c6
    await trace.step()  # c7
    await trace.step(dcache_block_lr=0, dcache_req_ready=0)  # c8 clear, no handshake
    await trace.step(dcache_block_lr=0, dcache_req_ready=1)  # c9 valid+handshake
    await trace.step(dcache_block_lr=0, dcache_resp_valid=1,
                     dcache_resp_data=0x1122334455667788)  # c10 response
    await trace.step(dcache_block_lr=0)  # c11 latch
    await trace.step(dcache_block_lr=0)  # c12 finish
    await trace.step(dcache_block_lr=0)  # c13 idle
    await trace.step(dcache_block_lr=0)  # c14 observe
    h = trace.harvest()
    valid_while_high = [
        o["dcache_req_valid"] for o in h["outputs"] if o["cycle"] in (5, 6, 7)
    ]
    exp_req = {
        "cycle": 9, "valid": 1,
        "cmd": oracle_cmd(AMO_OPCODE_LR, SIZE_W),
        "vaddr": oracle_vaddr(src0),
        "addr": oracle_addr(paddr),
        "word_idx": oracle_word_idx(paddr),
        "amo_data": oracle_broadcast(std_val, SIZE_W),
        "amo_mask": oracle_mask(paddr, SIZE_W),
        "amo_cmp": oracle_broadcast(std_val, SIZE_W),
    }
    expected_lr = {
        "valid_while_block_lr_high": [0, 0, 0],
        "first_valid_cycle": 9,
        "handshake_cycles": [9],
        "request": _proj([exp_req], DC_REQ_KEYS),
        "to_rob": 1, "to_int_rf": 1, "idle_after": 1,
    }
    actual_lr = {
        "valid_while_block_lr_high": valid_while_high,
        "first_valid_cycle": h["dcache_obs"][0]["cycle"] if h["dcache_obs"] else None,
        "handshake_cycles": [e["cycle"] for e in h["dcache_hs"]],
        "request": _proj(h["dcache_hs"], DC_REQ_KEYS),
        "to_rob": len(h["to_rob"]), "to_int_rf": len(h["to_int_rf"]),
        "idle_after": h["ready_by_cycle"][14],
    }
    ut_check("M-CACHE-REQ-LR-GATE", expected=expected_lr, actual=actual_lr)

    # Non-LR: data_valid gating and delay after last std arrives.
    dv_cases = [
        ("sc,b,delay4", AMO_OPCODE_SC, SIZE_B,
         [StdRequest(lane=0, uop_idx=0, src0=0x211, delay_cycles=4)], 6, 8, 1, 1),
        ("add,w,delay4", AMO_OPCODE_ADD, SIZE_W,
         [StdRequest(lane=0, uop_idx=0, src0=0x212, delay_cycles=4)], 6, 8, 1, 1),
        ("cas,w,d1+d3", AMO_OPCODE_CAS, SIZE_W,
         [StdRequest(lane=0, uop_idx=0, src0=0x213, delay_cycles=1),
          StdRequest(lane=1, uop_idx=1, src0=0x214, delay_cycles=3)],
         5, 7, 2, 1),
        ("cas,d,d0+d2", AMO_OPCODE_CAS, SIZE_D,
         [StdRequest(lane=0, uop_idx=0, src0=0x215, delay_cycles=0),
          StdRequest(lane=1, uop_idx=1, src0=0x216, delay_cycles=2)],
         4, 6, 2, 1),
    ]
    expected_dv = []
    actual_dv = []
    for label, op, size, stds, last_std, first_req, exp_rob, exp_int in dv_cases:
        src0 = 0x71000 + op * 8 + (4 if size == SIZE_W else 0)
        paddr = 0x91000 + op * 8 + (4 if size == SIZE_W else 0)
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, size), src0=src0,
            rob_idx_value=0x62, rob_idx_flag=0, rob_idx_is_former=0,
            pdest=0x82,
        )
        result = await standard_tx(
            env, sta, stds=stds,
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=0x0123456789ABCDEF)],
        )
        ev = result_events(result)
        expected_dv.append({
            "case": label,
            "std_cycles": [e["cycle"] for e in stds and [] or []],
            "last_std_cycle": last_std,
            "first_req_cycle": first_req,
            "handshake_cycle": first_req,
            "no_early_request": True,
            "to_rob": exp_rob, "to_int_rf": exp_int,
            "completed": True,
        })
        # Independent expected std cycle list: accepted at 1, delay d -> 2+d.
        expected_dv[-1]["std_cycles"] = [2 + s.delay_cycles for s in stds]
        actual_dv.append({
            "case": label,
            "std_cycles": [e["cycle"] for e in ev["std_sent"]],
            "last_std_cycle": ev["std_sent"][-1]["cycle"] if ev["std_sent"] else None,
            "first_req_cycle": ev["dcache_obs"][0]["cycle"] if ev["dcache_obs"] else None,
            "handshake_cycle": ev["dcache_hs"][0]["cycle"] if ev["dcache_hs"] else None,
            "no_early_request": all(
                e["cycle"] >= (ev["std_sent"][-1]["cycle"] + 2)
                for e in ev["dcache_obs"]
            ) if ev["std_sent"] else False,
            "to_rob": len(ev["to_rob"]),
            "to_int_rf": len(ev["to_int_rf"]),
            "completed": ev["completed"],
        })
    ut_check("M-CACHE-REQ-DV-GATE", expected=expected_dv, actual=actual_dv)
