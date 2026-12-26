"""Batch 2 scenarios: sbuffer flush/empty, cache miss handling and LR/SC base."""

import pytest

from ut_project.env import (
    AMO_OPCODE_ADD,
    AMO_OPCODE_CAS,
    AMO_OPCODE_LR,
    AMO_OPCODE_SC,
    AMO_OPCODE_XOR,
    SIZE_B,
    SIZE_D,
    SIZE_H,
    SIZE_Q,
    SIZE_W,
    StaRequest,
    StdRequest,
    DcacheResponse,
    encode_fu_op_type,
    encode_std_fu_op_type,
)
from ut_project.tests.scenario_helpers import (
    MASK64,
    Trace,
    dcache_resp,
    dtlb_resp,
    oracle_addr,
    oracle_broadcast,
    oracle_cmd,
    oracle_mask,
    oracle_to_int_data,
    oracle_vaddr,
    oracle_word_idx,
    result_events,
    standard_tx,
)

DC_KEYS = ("cycle", "valid", "cmd", "vaddr", "addr", "word_idx",
           "amo_data", "amo_mask", "amo_cmp")


def _proj(events, keys):
    return [{k: e.get(k) for k in keys} for e in events]


@pytest.mark.asyncio
@pytest.mark.scenario("S-SBUF-EMPTY")
async def test_scenario_sbuf_empty(env, ut_check):
    """S-SBUF-EMPTY (NOFLUSH, COMPLETE)."""

    cases = [
        ("lr,w", AMO_OPCODE_LR, SIZE_W, []),
        ("sc,w", AMO_OPCODE_SC, SIZE_W,
         [StdRequest(lane=0, uop_idx=0, src0=0x1122334455667788, delay_cycles=0)]),
        ("amo_add,w", AMO_OPCODE_ADD, SIZE_W,
         [StdRequest(lane=0, uop_idx=0, src0=0xAABBCCDDEEFF0011, delay_cycles=0)]),
        ("cas,d", AMO_OPCODE_CAS, SIZE_D,
         [StdRequest(lane=0, uop_idx=0, src0=0x80FF7F00A55A1234, delay_cycles=0),
          StdRequest(lane=1, uop_idx=1, src0=0x7F0080FF5AA5EDC0, delay_cycles=0)]),
    ]
    exp_nf, act_nf, exp_cmp, act_cmp = [], [], [], []
    for idx, (label, op, size, stds) in enumerate(cases):
        ofs = 4 if size == SIZE_W else 0
        src0 = 0x30000 + idx * 0x100 + ofs
        paddr = 0x40000 + idx * 0x100 + ofs
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, size), src0=src0,
            rob_idx_value=0x10 + idx, rob_idx_flag=idx & 1,
            rob_idx_is_former=0, pdest=0x50 + idx,
        )
        result = await standard_tx(
            env, sta, stds=stds,
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=0x0123456789ABCDEF)],
        )
        ev = result_events(result)
        exp_nf.append({
            "case": label, "flush_cycles": [],
            "dtlb_req_cycles": [2, 3], "first_req_cycle": 5,
        })
        act_nf.append({
            "case": label, "flush_cycles": ev["flush_cycles"],
            "dtlb_req_cycles": [e["cycle"] for e in ev["dtlb_req"]],
            "first_req_cycle": ev["dcache_obs"][0]["cycle"] if ev["dcache_obs"] else None,
        })
        exp_rob = 2 if op == AMO_OPCODE_CAS else 1
        exp_cmp.append({
            "case": label, "handshake_cycles": [5],
            "to_rob_count": exp_rob, "to_int_rf_count": 1,
            "completed": True,
        })
        act_cmp.append({
            "case": label,
            "handshake_cycles": [e["cycle"] for e in ev["dcache_hs"]],
            "to_rob_count": len(ev["to_rob"]),
            "to_int_rf_count": len(ev["to_int_rf"]),
            "completed": ev["completed"],
        })
    ut_check("M-SBUF-EMPTY-NOFLUSH", expected=exp_nf, actual=act_nf)
    ut_check("M-SBUF-EMPTY-COMPLETE", expected=exp_cmp, actual=act_cmp)


async def _run_sbuf_wait(env, *, op, size, release_cycle, src0, paddr, data):
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(op, size), src0=src0,
        rob_idx_value=0x20, rob_idx_flag=0, rob_idx_is_former=0, pdest=0x60,
    )
    trace = Trace(env)
    trace.base["sbuf_empty"] = 0
    total = release_cycle + 6
    resp_cycle = release_cycle + 2
    for cycle in range(1, total + 1):
        upd = {}
        if cycle >= release_cycle:
            upd["sbuf_empty"] = 1
        if cycle == 1:
            upd.update({
                "in_valid": 1, "in_fuOpType": sta.fu_op_type,
                "in_src0": sta.src0, "in_robIdx_flag": sta.rob_idx_flag,
                "in_robIdx_value": sta.rob_idx_value,
                "in_robIdx_isFormer": sta.rob_idx_is_former,
                "in_pdest": sta.pdest,
            })
        if cycle == 2 and op != AMO_OPCODE_LR:
            upd.update({
                "store0_valid": 1, "store0_fuOpType": encode_std_fu_op_type(0),
                "store0_src0": 0xDEADBEEFCAFEBABE,
            })
        if cycle == 3:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                "dtlb_resp_fullva": src0, "dtlb_resp_pbmt": 0,
            })
        if cycle == resp_cycle:
            upd.update({"dcache_resp_valid": 1, "dcache_resp_data": data,
                        "dcache_resp_id": 0})
        await trace.step(**upd)
    return trace.harvest(), sta, total


@pytest.mark.asyncio
@pytest.mark.scenario("S-SBUF-WAIT")
async def test_scenario_sbuf_wait(env, ut_check):
    """S-SBUF-WAIT (FLUSH-VALID, WAIT-GATE, WAIT-DONE)."""

    cases = [
        ("lr,d,release4", AMO_OPCODE_LR, SIZE_D, 4, 0x50008, 0x60000),
        ("lr,w,release5", AMO_OPCODE_LR, SIZE_W, 5, 0x50004, 0x60004),
        ("amo_add,w,release8", AMO_OPCODE_ADD, SIZE_W, 8, 0x50004, 0x60004),
    ]
    exp_valid, act_valid = [], []
    exp_gate, act_gate = [], []
    exp_done, act_done = [], []
    for idx, (label, op, size, release, src0, paddr) in enumerate(cases):
        data = (0x89ABCDEF01234567 << 64) | (0xFEDCBA9876543210 ^ idx)
        h, sta, total = await _run_sbuf_wait(
            env, op=op, size=size, release_cycle=release,
            src0=src0, paddr=paddr, data=data,
        )
        expected_flush = {
            str(c): (1 if 2 <= c <= release else 0) for c in range(1, total + 1)
        }
        actual_flush = {
            str(o["cycle"]): o["flush_valid"] for o in h["outputs"]
        }
        exp_valid.append({"case": label, "flush_valid_by_cycle": expected_flush})
        act_valid.append({"case": label, "flush_valid_by_cycle": actual_flush})
        exp_gate.append({
            "case": label,
            "first_req_cycle": release + 1,
            "handshake_cycles": [release + 1],
            "no_req_during_wait": True,
        })
        act_gate.append({
            "case": label,
            "first_req_cycle": h["dcache_obs"][0]["cycle"] if h["dcache_obs"] else None,
            "handshake_cycles": [e["cycle"] for e in h["dcache_hs"]],
            "no_req_during_wait": all(
                e["cycle"] > release for e in h["dcache_obs"]
            ),
        })
        exp_done.append({
            "case": label,
            "to_rob_count": 1, "to_int_rf_count": 1,
            "to_rob_cycles": [release + 4],
            "to_int_rf_cycles": [release + 4],
            "writeback_data": oracle_to_int_data(data, size, paddr, False),
            "idle_after": 1,
        })
        act_done.append({
            "case": label,
            "to_rob_count": len(h["to_rob"]),
            "to_int_rf_count": len(h["to_int_rf"]),
            "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
            "to_int_rf_cycles": [e["cycle"] for e in h["to_int_rf"]],
            "writeback_data": (
                h["to_int_rf"][0]["data"] if h["to_int_rf"] else None
            ),
            "idle_after": h["ready_by_cycle"][total],
        })
    ut_check("M-SBUF-FLUSH-VALID", expected=exp_valid, actual=act_valid)
    ut_check("M-SBUF-WAIT-GATE", expected=exp_gate, actual=act_gate)
    ut_check("M-SBUF-WAIT-DONE", expected=exp_done, actual=act_done)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CACHE-RESP-MISS")
async def test_scenario_cache_resp_miss(env, ut_check):
    """S-CACHE-RESP-MISS (REPLAY, WAIT)."""

    exp_replay, act_replay = [], []
    replay_cases = [
        ("lr,w", AMO_OPCODE_LR, SIZE_W, 0x20004, 0x30004,
         [StdRequest(lane=0, uop_idx=0, src0=0x0123456789ABCDEF, delay_cycles=0)],
         0xF1E2D3C4B5A69788),
        ("amo_add,d", AMO_OPCODE_ADD, SIZE_D, 0x21000, 0x31000,
         [StdRequest(lane=0, uop_idx=0, src0=0x0123456789ABCDEF, delay_cycles=0)],
         0x89ABCDEF01234567),
        ("cas,w", AMO_OPCODE_CAS, SIZE_W, 0x22004, 0x32004,
         [StdRequest(lane=0, uop_idx=0, src0=0x80FF7F00A55A1234, delay_cycles=0),
          StdRequest(lane=1, uop_idx=1, src0=0x7F0080FF5AA5EDC0, delay_cycles=0)],
         0x1122334455667788),
    ]
    for label, op, size, src0, paddr, stds, good in replay_cases:
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, size), src0=src0,
            rob_idx_value=0x31, rob_idx_flag=0, rob_idx_is_former=0,
            pdest=0x71,
        )
        result = await standard_tx(
            env, sta, stds=stds,
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[
                DcacheResponse(data=0xBADBADBADBADBAD0, id=63,
                               miss=1, replay=1),
                DcacheResponse(data=good, id=0, miss=0, replay=0),
            ],
        )
        ev = result_events(result)
        if op == AMO_OPCODE_CAS:
            exp_data = oracle_broadcast(0x7F0080FF5AA5EDC0, size)
            exp_cmp = oracle_broadcast(0x80FF7F00A55A1234, size)
        else:
            val = 0x0123456789ABCDEF
            exp_data = oracle_broadcast(val, size)
            exp_cmp = oracle_broadcast(val, size)
        exp_fields = {
            "cmd": oracle_cmd(op, size),
            "vaddr": oracle_vaddr(src0),
            "addr": oracle_addr(paddr),
            "word_idx": oracle_word_idx(paddr),
            "amo_data": exp_data,
            "amo_mask": oracle_mask(paddr, size),
            "amo_cmp": exp_cmp,
        }
        obs_fields = ("cmd", "vaddr", "addr", "word_idx",
                      "amo_data", "amo_mask", "amo_cmp")
        fields_identical = (
            len(ev["dcache_obs"]) == 2 and
            all(ev["dcache_obs"][0][k] == ev["dcache_obs"][1][k]
                for k in obs_fields)
        )
        exp_rob = 2 if op == AMO_OPCODE_CAS else 1
        exp_replay.append({
            "case": label,
            "observed_cycles": [5, 7],
            "handshake_cycles": [5, 7],
            "fields_identical": True,
            "request_fields": exp_fields,
            "writeback_data": oracle_to_int_data(good, size, paddr, False),
            "to_rob_count": exp_rob, "to_int_rf_count": 1,
            "completed": True,
        })
        act_replay.append({
            "case": label,
            "observed_cycles": [e["cycle"] for e in ev["dcache_obs"]],
            "handshake_cycles": [e["cycle"] for e in ev["dcache_hs"]],
            "fields_identical": fields_identical,
            "request_fields": (
                {k: ev["dcache_hs"][0].get(k) for k in obs_fields}
                if ev["dcache_hs"] else {}
            ),
            "writeback_data": (
                ev["to_int_rf"][0]["data"] if ev["to_int_rf"] else None
            ),
            "to_rob_count": len(ev["to_rob"]),
            "to_int_rf_count": len(ev["to_int_rf"]),
            "completed": ev["completed"],
        })
    ut_check("M-CACHE-RESP-REPLAY", expected=exp_replay, actual=act_replay)

    exp_wait, act_wait = [], []
    wait_cases = [
        ("lr,w", AMO_OPCODE_LR, SIZE_W, 0x24004, 0x34004, [],
         0xF1E2D3C4B5A69788, 2),
        ("amo_xor,h", AMO_OPCODE_XOR, SIZE_H, 0x25002, 0x35002,
         [StdRequest(lane=0, uop_idx=0, src0=0x1122334455667788, delay_cycles=0)],
         0x89ABCDEF01234567, 3),
    ]
    for label, op, size, src0, paddr, stds, good, misses in wait_cases:
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, size), src0=src0,
            rob_idx_value=0x32, rob_idx_flag=1, rob_idx_is_former=0,
            pdest=0x72,
        )
        responses = [
            DcacheResponse(data=0x0BADF00D00000000 + i, id=i,
                           miss=1, replay=0)
            for i in range(misses)
        ] + [DcacheResponse(data=good, id=0, miss=0, replay=0)]
        result = await standard_tx(
            env, sta, stds=stds,
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=responses,
        )
        ev = result_events(result)
        finish_cycle = 8 + misses
        exp_wait.append({
            "case": label,
            "observed_cycles": [5],
            "handshake_cycles": [5],
            "no_repeat_request": True,
            "no_early_writeback": True,
            "finish_cycle": finish_cycle,
            "writeback_data": oracle_to_int_data(good, size, paddr, False),
            "to_rob_count": 1, "to_int_rf_count": 1,
            "completed": True,
        })
        act_wait.append({
            "case": label,
            "observed_cycles": [e["cycle"] for e in ev["dcache_obs"]],
            "handshake_cycles": [e["cycle"] for e in ev["dcache_hs"]],
            "no_repeat_request": len(ev["dcache_obs"]) == 1,
            "no_early_writeback": all(
                e["cycle"] >= finish_cycle for e in ev["to_rob"]
            ) and all(e["cycle"] >= finish_cycle for e in ev["to_int_rf"]),
            "finish_cycle": (
                ev["to_rob"][0]["cycle"] if ev["to_rob"] else None
            ),
            "writeback_data": (
                ev["to_int_rf"][0]["data"] if ev["to_int_rf"] else None
            ),
            "to_rob_count": len(ev["to_rob"]),
            "to_int_rf_count": len(ev["to_int_rf"]),
            "completed": ev["completed"],
        })
    ut_check("M-CACHE-RESP-WAIT", expected=exp_wait, actual=act_wait)


async def _run_lr_block(env, *, sta, paddr, data, dc_id):
    trace = Trace(env)
    trace.base["dcache_block_lr"] = 1
    total = 13
    for cycle in range(1, total + 1):
        upd = {}
        if cycle == 1:
            upd.update({
                "in_valid": 1, "in_fuOpType": sta.fu_op_type,
                "in_src0": sta.src0, "in_robIdx_flag": sta.rob_idx_flag,
                "in_robIdx_value": sta.rob_idx_value,
                "in_robIdx_isFormer": sta.rob_idx_is_former,
                "in_pdest": sta.pdest,
            })
        if cycle == 3:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                "dtlb_resp_fullva": sta.src0, "dtlb_resp_pbmt": 0,
            })
        if cycle == 7:
            upd.update({"dcache_block_lr": 0, "dcache_req_ready": 0})
        elif cycle >= 8:
            upd.update({"dcache_block_lr": 0, "dcache_req_ready": 1})
        if cycle == 9:
            upd.update({"dcache_resp_valid": 1, "dcache_resp_data": data,
                        "dcache_resp_id": dc_id})
        await trace.step(**upd)
    return trace.harvest(), total


@pytest.mark.asyncio
@pytest.mark.scenario("S-LRSC-BASE")
async def test_scenario_lrsc_base(env, ut_check):
    """S-LRSC-BASE (LR-CMD, SC-REQ, LR-DATA, SC-DATA)."""

    sizes = [SIZE_B, SIZE_H, SIZE_W, SIZE_D, SIZE_Q]
    offsets = {SIZE_B: 3, SIZE_H: 2, SIZE_W: 4, SIZE_D: 0, SIZE_Q: 0}
    exp_lr_cmd, act_lr_cmd = [], []
    exp_lr_data, act_lr_data = [], []
    for idx, size in enumerate(sizes):
        ofs = offsets[size]
        src0 = 0x50000 + idx * 0x100 + ofs
        paddr = 0x60000 + idx * 0x100 + ofs
        if size == SIZE_Q:
            src0 = 0x50000 + idx * 0x100
            paddr = 0x60000 + idx * 0x100
        data = ((0x80A1B2C3D4E5F607 ^ idx) << 64) | (
            0xF1E2D3C4B5A69780 ^ (idx * 0x0101010101010101))
        data &= (1 << 128) - 1
        pdest = 0x80 + idx
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, size), src0=src0,
            rob_idx_value=0x40 + idx, rob_idx_flag=idx & 1,
            rob_idx_is_former=0, pdest=pdest,
        )
        h, total = await _run_lr_block(
            env, sta=sta, paddr=paddr, data=data, dc_id=idx & 1,
        )
        valid_high = [
            o["dcache_req_valid"] for o in h["outputs"]
            if o["cycle"] in (5, 6)
        ]
        exp_lr_cmd.append({
            "case": f"lr,size={size}",
            "valid_while_block_lr_high": [0, 0],
            "first_req_cycle": 8,
            "handshake_cycles": [8],
            "cmd": oracle_cmd(AMO_OPCODE_LR, size),
            "completed": True,
        })
        act_lr_cmd.append({
            "case": f"lr,size={size}",
            "valid_while_block_lr_high": valid_high,
            "first_req_cycle": h["dcache_obs"][0]["cycle"] if h["dcache_obs"] else None,
            "handshake_cycles": [e["cycle"] for e in h["dcache_hs"]],
            "cmd": h["dcache_hs"][0]["cmd"] if h["dcache_hs"] else None,
            "completed": h["ready_by_cycle"][total] == 1,
        })
        exp_lr_data.append({
            "case": f"lr,size={size}",
            "pdest": pdest,
            "data": oracle_to_int_data(data, size, paddr, False),
            "to_rob_count": 1, "to_int_rf_count": 1,
            "to_int_rf_cycle": 11,
            "completed": True,
        })
        act_lr_data.append({
            "case": f"lr,size={size}",
            "pdest": h["to_int_rf"][0]["pdest"] if h["to_int_rf"] else None,
            "data": h["to_int_rf"][0]["data"] if h["to_int_rf"] else None,
            "to_rob_count": len(h["to_rob"]),
            "to_int_rf_count": len(h["to_int_rf"]),
            "to_int_rf_cycle": (
                h["to_int_rf"][0]["cycle"] if h["to_int_rf"] else None
            ),
            "completed": h["ready_by_cycle"][total] == 1,
        })
    ut_check("M-LRSC-LR-CMD", expected=exp_lr_cmd, actual=act_lr_cmd)
    ut_check("M-LRSC-LR-DATA", expected=exp_lr_data, actual=act_lr_data)

    exp_sc_req, act_sc_req = [], []
    exp_sc_data, act_sc_data = [], []
    delays = [0, 1, 2, 0, 1]
    for idx, (size, delay) in enumerate(zip(sizes, delays)):
        ofs = offsets[size]
        src0 = 0x52000 + idx * 0x100 + ofs
        paddr = 0x62000 + idx * 0x100 + ofs
        if size == SIZE_Q:
            src0 = 0x52000 + idx * 0x100
            paddr = 0x62000 + idx * 0x100
        data = ((0x80A1B2C3D4E5F607 ^ (idx + 5)) << 64) | (
            0x123456789ABCDEF0 ^ (idx * 0x0101010101010101))
        data &= (1 << 128) - 1
        pdest = 0x90 + idx
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(AMO_OPCODE_SC, size), src0=src0,
            rob_idx_value=0x50 + idx, rob_idx_flag=idx & 1,
            rob_idx_is_former=1, pdest=pdest,
        )
        result = await standard_tx(
            env, sta,
            stds=[StdRequest(lane=0, uop_idx=0, src0=0x55AA55AA55AA55AA,
                             delay_cycles=delay)],
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=data, id=idx & 1)],
        )
        ev = result_events(result)
        std_cycle = 2 + delay
        hs_cycle = max(5, std_cycle + 2)
        exp_sc_req.append({
            "case": f"sc,size={size},delay{delay}",
            "std_cycle": std_cycle,
            "first_req_cycle": hs_cycle,
            "handshake_cycles": [hs_cycle],
            "cmd": oracle_cmd(AMO_OPCODE_SC, size),
            "no_early_request": True,
            "completed": True,
        })
        act_sc_req.append({
            "case": f"sc,size={size},delay{delay}",
            "std_cycle": ev["std_sent"][0]["cycle"] if ev["std_sent"] else None,
            "first_req_cycle": ev["dcache_obs"][0]["cycle"] if ev["dcache_obs"] else None,
            "handshake_cycles": [e["cycle"] for e in ev["dcache_hs"]],
            "cmd": ev["dcache_hs"][0]["cmd"] if ev["dcache_hs"] else None,
            "no_early_request": all(
                e["cycle"] >= ev["std_sent"][0]["cycle"] + 2
                for e in ev["dcache_obs"]
            ) if ev["std_sent"] else False,
            "completed": ev["completed"],
        })
        exp_sc_data.append({
            "case": f"sc,size={size},delay{delay}",
            "pdest": pdest,
            "data": data & MASK64,
            "to_rob_count": 1, "to_int_rf_count": 1,
            "to_int_rf_cycle": hs_cycle + 3,
            "completed": True,
        })
        act_sc_data.append({
            "case": f"sc,size={size},delay{delay}",
            "pdest": ev["to_int_rf"][0]["pdest"] if ev["to_int_rf"] else None,
            "data": ev["to_int_rf"][0]["data"] if ev["to_int_rf"] else None,
            "to_rob_count": len(ev["to_rob"]),
            "to_int_rf_count": len(ev["to_int_rf"]),
            "to_int_rf_cycle": (
                ev["to_int_rf"][0]["cycle"] if ev["to_int_rf"] else None
            ),
            "completed": ev["completed"],
        })
    ut_check("M-LRSC-SC-REQ", expected=exp_sc_req, actual=act_sc_req)
    ut_check("M-LRSC-SC-DATA", expected=exp_sc_data, actual=act_sc_data)
