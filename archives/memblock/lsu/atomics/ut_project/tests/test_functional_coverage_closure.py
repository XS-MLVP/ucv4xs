"""Functional-coverage closure tests for AtomicsUnit.

Each case drives legal stimulus through the real DUT, compares independent
expected values with ut_check, and checks the per-transaction completion
obligations.  The root fixture attaches the runtime coverage observer so these
observations count in the formal functional coverage report.
"""

import pytest

from ut_project.coverage import sample_wb
from ut_project.env import (
    AMO_OPCODE_ADD,
    AMO_OPCODE_CAS,
    AMO_OPCODE_LR,
    AMO_OPCODE_SC,
    SIZE_D,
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
    oracle_vaddr,
    oracle_word_idx,
    program_trigger,
    pulse_redirect,
    result_events,
    set_controls,
    standard_tx,
)

MINU_OPCODE = 8


def _proj(events, keys):
    return [{k: e.get(k) for k in keys} for e in events]


@pytest.mark.asyncio
@pytest.mark.scenario("S-TLB-REQ-FILTER")
async def test_closure_tlb_filter_pure_paths(env, ut_check):
    """Pure first-response-ignored and miss-polled TLB paths, LR and non-LR."""

    exp_first, act_first = [], []
    exp_miss, act_miss = [], []
    for op, op_label in ((AMO_OPCODE_LR, "lr"), (AMO_OPCODE_ADD, "amo_add")):
        for path in ("first_ignored", "miss_polled"):
            idx = len(exp_first) + len(exp_miss)
            src0 = 0x31004 + idx * 0x100
            paddr = 0x41004 + idx * 0x100
            std_val = 0x1122334455667788 + idx
            data = ((0x89ABCDEF01234567 ^ idx) << 64) | (
                0xFEDCBA9876543210 ^ (idx * 0x0101010101010101))
            rob = (idx & 1, 0x25 + idx, idx & 1)
            pdest = 0x40 + idx
            sta = StaRequest(
                fu_op_type=encode_fu_op_type(op, SIZE_W), src0=src0,
                rob_idx_flag=rob[0], rob_idx_value=rob[1],
                rob_idx_is_former=rob[2], pdest=pdest,
            )
            trace = Trace(env)
            total = 10
            for cycle in range(1, total + 1):
                upd = {}
                if cycle == 1:
                    upd.update({
                        "in_valid": 1, "in_fuOpType": sta.fu_op_type,
                        "in_src0": sta.src0,
                        "in_robIdx_flag": sta.rob_idx_flag,
                        "in_robIdx_value": sta.rob_idx_value,
                        "in_robIdx_isFormer": sta.rob_idx_is_former,
                        "in_pdest": sta.pdest,
                    })
                if cycle == 2:
                    upd.update({
                        "store0_valid": 1,
                        "store0_fuOpType": encode_std_fu_op_type(0),
                        "store0_src0": std_val,
                    })
                if path == "first_ignored":
                    if cycle == 2:
                        upd.update({
                            "dtlb_resp_valid": 1, "dtlb_resp_paddr": 0x1DEAD0,
                            "dtlb_resp_fullva": 0x11110000 | (src0 & 0xFFFF),
                            "dtlb_resp_miss": 0, "dtlb_resp_pbmt": 0,
                        })
                    if cycle == 3:
                        upd.update({
                            "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                            "dtlb_resp_fullva": src0, "dtlb_resp_miss": 0,
                            "dtlb_resp_pbmt": 0,
                        })
                    hs_cycle, resp_cycle, finish_cycle = 5, 6, 8
                    req_cycles = [2, 3]
                else:
                    if cycle == 3:
                        upd.update({
                            "dtlb_resp_valid": 1, "dtlb_resp_paddr": 0x2DEAD0,
                            "dtlb_resp_fullva": 0x22220000 | (src0 & 0xFFFF),
                            "dtlb_resp_miss": 1, "dtlb_resp_pbmt": 1,
                        })
                    if cycle == 4:
                        upd.update({
                            "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                            "dtlb_resp_fullva": src0, "dtlb_resp_miss": 0,
                            "dtlb_resp_pbmt": 0,
                        })
                    hs_cycle, resp_cycle, finish_cycle = 6, 7, 9
                    req_cycles = [2, 3, 4]
                if cycle == resp_cycle:
                    upd.update({
                        "dcache_resp_valid": 1, "dcache_resp_data": data,
                        "dcache_resp_id": 0,
                    })
                await trace.step(**upd)
            h = trace.harvest()
            hs = h["dcache_hs"][0] if h["dcache_hs"] else {}
            rob_ev = h["to_rob"][0] if h["to_rob"] else {}
            int_ev = h["to_int_rf"][0] if h["to_int_rf"] else {}
            label = f"{op_label},{path}"
            exp_bucket = exp_first if path == "first_ignored" else exp_miss
            act_bucket = act_first if path == "first_ignored" else act_miss
            exp_bucket.append({
                "case": label,
                "dtlb_req_cycles": req_cycles,
                "dcache_hs_cycles": [hs_cycle],
                "dcache_req": {
                    "cmd": oracle_cmd(op, SIZE_W),
                    "vaddr": oracle_vaddr(src0),
                    "addr": oracle_addr(paddr),
                    "word_idx": oracle_word_idx(paddr),
                    "amo_data": oracle_broadcast(std_val, SIZE_W),
                    "amo_mask": oracle_mask(paddr, SIZE_W),
                    "amo_cmp": oracle_broadcast(std_val, SIZE_W),
                },
                "to_rob_cycles": [finish_cycle],
                "to_int_cycles": [finish_cycle],
                "to_rob_bits": [0 for _ in EXCEPTION_BITS],
                "to_int_data": oracle_to_int_data(data, SIZE_W, paddr, False),
                "completed": True,
            })
            act_bucket.append({
                "case": label,
                "dtlb_req_cycles": [e["cycle"] for e in h["dtlb_req"]],
                "dcache_hs_cycles": [e["cycle"] for e in h["dcache_hs"]],
                "dcache_req": {
                    "cmd": hs.get("cmd"),
                    "vaddr": hs.get("vaddr"),
                    "addr": hs.get("addr"),
                    "word_idx": hs.get("word_idx"),
                    "amo_data": hs.get("amo_data"),
                    "amo_mask": hs.get("amo_mask"),
                    "amo_cmp": hs.get("amo_cmp"),
                },
                "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
                "to_int_cycles": [e["cycle"] for e in h["to_int_rf"]],
                "to_rob_bits": [
                    rob_ev.get(f"exceptionVec_{b}") for b in EXCEPTION_BITS
                ],
                "to_int_data": int_ev.get("data"),
                "completed": h["ready_by_cycle"][total] == 1,
            })
    ut_check("M-TLB-REQ-FIRST", expected=exp_first, actual=act_first)
    ut_check("M-TLB-REQ-MISS", expected=exp_miss, actual=act_miss)


@pytest.mark.asyncio
@pytest.mark.scenario("S-SBUF-WAIT")
async def test_closure_sbuf_flush_site_masks(env, ut_check):
    """Observe tlb_only, pm_only and wait_only sbuffer flush site masks."""

    exp_records, act_records = [], []

    async def run_case(label, op, src0, paddr, exc, schedule, total,
                       exp_flush, exp_hs, exp_finish, exp_bits, exp_data):
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, SIZE_W), src0=src0,
            rob_idx_flag=0, rob_idx_value=0x31, rob_idx_is_former=1,
            pdest=0x55,
        )
        trace = Trace(env)
        for cycle in range(1, total + 1):
            upd = {"sbuf_empty": schedule.get(cycle, 1)}
            if cycle == 1:
                upd.update({
                    "in_valid": 1, "in_fuOpType": sta.fu_op_type,
                    "in_src0": sta.src0,
                    "in_robIdx_flag": sta.rob_idx_flag,
                    "in_robIdx_value": sta.rob_idx_value,
                    "in_robIdx_isFormer": sta.rob_idx_is_former,
                    "in_pdest": sta.pdest,
                })
            if cycle == 3:
                upd.update({
                    "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                    "dtlb_resp_fullva": src0, "dtlb_resp_pbmt": 0,
                    **exc,
                })
            if exp_hs and cycle == exp_hs[0] + 1:
                upd.update({
                    "dcache_resp_valid": 1, "dcache_resp_data": exp_data,
                    "dcache_resp_id": 0,
                })
            await trace.step(**upd)
        h = trace.harvest()
        rob_ev = h["to_rob"][0] if h["to_rob"] else {}
        int_ev = h["to_int_rf"][0] if h["to_int_rf"] else {}
        exp_records.append({
            "case": label,
            "flush_cycles": exp_flush,
            "dcache_hs_cycles": exp_hs,
            "to_rob_cycles": [exp_finish],
            "to_int_cycles": [exp_finish],
            "to_rob_count": 1,
            "to_int_count": 1,
            "to_rob_bits": [exp_bits.get(b, 0) for b in EXCEPTION_BITS],
            "to_int_data": (
                "unspecified_on_exception" if exp_bits
                else oracle_to_int_data(exp_data, SIZE_W, paddr, False)
            ),
            "idle_after": 1,
        })
        act_records.append({
            "case": label,
            "flush_cycles": [
                o["cycle"] for o in h["outputs"] if o["flush_valid"] == 1
            ],
            "dcache_hs_cycles": [e["cycle"] for e in h["dcache_hs"]],
            "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
            "to_int_cycles": [e["cycle"] for e in h["to_int_rf"]],
            "to_rob_count": len(h["to_rob"]),
            "to_int_count": len(h["to_int_rf"]),
            "to_rob_bits": [
                rob_ev.get(f"exceptionVec_{b}") for b in EXCEPTION_BITS
            ],
            "to_int_data": (
                "unspecified_on_exception" if exp_bits
                else int_ev.get("data")
            ),
            "idle_after": h["ready_by_cycle"][total],
        })

    await run_case(
        "tlb_only", AMO_OPCODE_LR, 0x70004, 0x90004, {},
        {1: 0}, 10, [2], [5], 8, {}, 0x1122334455667788,
    )
    await run_case(
        "pm_only", AMO_OPCODE_LR, 0x71004, 0x91004, {"dtlb_resp_pf_ld": 1},
        {3: 0}, 8, [4], [], 5, {13: 1}, 0x1122334455667788,
    )
    await run_case(
        "wait_only", AMO_OPCODE_LR, 0x72004, 0x92004, {},
        {4: 0}, 12, [5], [6], 9, {}, 0x99AABBCCDDEEFF00,
    )
    ut_check("M-SBUF-FLUSH-VALID", expected=exp_records, actual=act_records)

@pytest.mark.asyncio
@pytest.mark.scenario("S-REDIRECT-EXINFO")
async def test_closure_redirect_clears_all_exception_kinds(env, ut_check):
    """Redirect while exceptionInfo is valid clears it for every kind."""

    exp_records, act_records = [], []
    kinds = [
        ("page_fault", {"dtlb_resp_pf_ld": 1}, 13, 0),
        ("access_fault", {"dtlb_resp_af_ld": 1}, 5, 0),
        ("guest_page_fault", {"dtlb_resp_gpf_ld": 1}, 21, 0),
        ("misaligned", {}, 4, 2),
        ("breakpoint", {}, 3, 0),
    ]
    for idx, (kind, exc, bit, ofs) in enumerate(kinds):
        base = 0x38000 + idx * 0x200
        src0 = base | ofs
        paddr = (base + 0x10000) | ofs
        pdest = 0x60 + idx
        rob = (idx & 1, 0x50 + idx, 1 if idx & 2 else 0)
        if kind == "breakpoint":
            set_controls(env, trigger_enable_0=1,
                         trigger_can_raise_bp_exp=1,
                         trigger_debug_mode=0)
            await program_trigger(
                env, 0, match_type=0, select=0, action=1, chain=0,
                store=1, load=1, tdata2=src0,
            )
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, SIZE_W), src0=src0,
            rob_idx_flag=rob[0], rob_idx_value=rob[1],
            rob_idx_is_former=rob[2], pdest=pdest,
        )
        trace = Trace(env)
        for cycle in range(1, 9):
            upd = {}
            if kind == "breakpoint":
                upd.update({
                    "trigger_enable_0": 1, "trigger_can_raise_bp_exp": 1,
                    "trigger_debug_mode": 0,
                })
            if cycle == 1:
                upd.update({
                    "in_valid": 1, "in_fuOpType": sta.fu_op_type,
                    "in_src0": sta.src0,
                    "in_robIdx_flag": sta.rob_idx_flag,
                    "in_robIdx_value": sta.rob_idx_value,
                    "in_robIdx_isFormer": sta.rob_idx_is_former,
                    "in_pdest": sta.pdest,
                })
            if cycle == 3:
                upd.update({
                    "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                    "dtlb_resp_fullva": src0, "dtlb_resp_pbmt": 0,
                    **exc,
                })
            if cycle == 5:
                upd["redirect_valid"] = 1
            await trace.step(**upd)
        h = trace.harvest()
        rob_ev = h["to_rob"][0] if h["to_rob"] else {}
        exp_records.append({
            "case": kind,
            "excinfo_valid_cycles": [5],
            "to_rob_cycles": [5],
            "to_int_cycles": [5],
            "to_rob_count": 1,
            "to_int_count": 1,
            "dcache_hs_count": 0,
            "exception_bits": [
                1 if b == bit else 0 for b in EXCEPTION_BITS
            ],
            "trigger": 1 if kind == "breakpoint" else 0xF,
            "idle_after": 1,
        })
        act_records.append({
            "case": kind,
            "excinfo_valid_cycles": [e["cycle"] for e in h["excinfo"]],
            "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
            "to_int_cycles": [e["cycle"] for e in h["to_int_rf"]],
            "to_rob_count": len(h["to_rob"]),
            "to_int_count": len(h["to_int_rf"]),
            "dcache_hs_count": len(h["dcache_hs"]),
            "exception_bits": [
                rob_ev.get(f"exceptionVec_{b}") for b in EXCEPTION_BITS
            ],
            "trigger": rob_ev.get("trigger"),
            "idle_after": h["ready_by_cycle"][8],
        })
    ut_check("M-REDIRECT-CLEAR",
             expected=exp_records, actual=act_records)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CACHE-REQ-OP")
async def test_closure_cache_backpressure_one_cycle(env, ut_check):
    """One-cycle dcache request backpressure delays handshake by one cycle."""

    src0, paddr = 0x70004, 0x90004
    std_val = 0x1122334455667788
    data = 0x0123456789ABCDEF
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_ADD, SIZE_W), src0=src0,
        rob_idx_flag=1, rob_idx_value=0x71, rob_idx_is_former=0, pdest=0x91,
    )
    trace = Trace(env)
    for cycle in range(1, 12):
        upd = {}
        if cycle == 1:
            upd.update({
                "in_valid": 1, "in_fuOpType": sta.fu_op_type,
                "in_src0": sta.src0,
                "in_robIdx_flag": sta.rob_idx_flag,
                "in_robIdx_value": sta.rob_idx_value,
                "in_robIdx_isFormer": sta.rob_idx_is_former,
                "in_pdest": sta.pdest,
            })
        if cycle == 2:
            upd.update({
                "store0_valid": 1, "store0_fuOpType": encode_std_fu_op_type(0),
                "store0_src0": std_val,
            })
        if cycle == 3:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                "dtlb_resp_fullva": src0, "dtlb_resp_pbmt": 0,
            })
        if cycle == 5:
            upd["dcache_req_ready"] = 0
        if cycle == 6:
            upd["dcache_req_ready"] = 1
        if cycle == 7:
            upd.update({
                "dcache_resp_valid": 1, "dcache_resp_data": data,
                "dcache_resp_id": 0,
            })
        await trace.step(**upd)
    h = trace.harvest()
    fields = ("cmd", "vaddr", "addr", "word_idx",
              "amo_data", "amo_mask", "amo_cmp")
    exp_req = {
        "cmd": oracle_cmd(AMO_OPCODE_ADD, SIZE_W),
        "vaddr": oracle_vaddr(src0), "addr": oracle_addr(paddr),
        "word_idx": oracle_word_idx(paddr),
        "amo_data": oracle_broadcast(std_val, SIZE_W),
        "amo_mask": oracle_mask(paddr, SIZE_W),
        "amo_cmp": oracle_broadcast(std_val, SIZE_W),
    }
    exp = {
        "obs_cycles": [5, 6], "hs_cycles": [6],
        "stable_fields": True, "fields": exp_req,
        "to_rob_cycles": [9], "to_int_cycles": [9],
        "to_rob_count": 1, "to_int_count": 1,
        "data": oracle_to_int_data(data, SIZE_W, paddr, False),
        "idle_after": 1,
    }
    obs = h["dcache_obs"]
    act = {
        "obs_cycles": [e["cycle"] for e in obs],
        "hs_cycles": [e["cycle"] for e in h["dcache_hs"]],
        "stable_fields": bool(obs) and all(
            all(obs[0][k] == e[k] for k in fields) for e in obs),
        "fields": ({k: h["dcache_hs"][0].get(k) for k in fields}
                   if h["dcache_hs"] else {}),
        "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
        "to_int_cycles": [e["cycle"] for e in h["to_int_rf"]],
        "to_rob_count": len(h["to_rob"]),
        "to_int_count": len(h["to_int_rf"]),
        "data": h["to_int_rf"][0]["data"] if h["to_int_rf"] else None,
        "idle_after": h["ready_by_cycle"][11],
    }
    ut_check("M-CACHE-REQ-BP", expected=exp, actual=act)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CACHE-RESP-MISS")
async def test_closure_cache_miss_replay_then_wait(env, ut_check):
    """A replay miss followed by a wait miss then the final response."""

    src0, paddr = 0x74004, 0x94004
    std_val = 0x1122334455667788
    good = 0x89ABCDEF01234567
    bad1 = 0xBADBADBADBADBAD0
    bad2 = 0x0BADF00D00000000
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_ADD, SIZE_W), src0=src0,
        rob_idx_value=0x73, rob_idx_flag=0, rob_idx_is_former=0,
        pdest=0x93,
    )
    result = await standard_tx(
        env, sta,
        stds=[StdRequest(lane=0, uop_idx=0, src0=std_val, delay_cycles=0)],
        dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
        dcache=[
            dcache_resp(data=bad1, id=63, miss=1, replay=1),
            dcache_resp(data=bad2, id=62, miss=1, replay=0),
            dcache_resp(data=good, id=0),
        ],
    )
    ev = result_events(result)
    exp_req = {
        "cmd": oracle_cmd(AMO_OPCODE_ADD, SIZE_W),
        "vaddr": oracle_vaddr(src0), "addr": oracle_addr(paddr),
        "word_idx": oracle_word_idx(paddr),
        "amo_data": oracle_broadcast(std_val, SIZE_W),
        "amo_mask": oracle_mask(paddr, SIZE_W),
        "amo_cmp": oracle_broadcast(std_val, SIZE_W),
    }
    fields = ("cmd", "vaddr", "addr", "word_idx",
              "amo_data", "amo_mask", "amo_cmp")
    obs = ev["dcache_obs"]
    exp = {
        "obs_cycles": [5, 7], "hs_cycles": [5, 7],
        "identical_requests": True, "fields": exp_req,
        "to_rob_cycles": [11], "to_int_cycles": [11],
        "to_rob_count": 1, "to_int_count": 1,
        "data": oracle_to_int_data(good, SIZE_W, paddr, False),
        "completed": True,
    }
    act = {
        "obs_cycles": [e["cycle"] for e in obs],
        "hs_cycles": [e["cycle"] for e in ev["dcache_hs"]],
        "identical_requests": (
            len(obs) == 2 and all(
                all(obs[0][k] == e[k] for k in fields) for e in obs)
        ),
        "fields": ({k: ev["dcache_hs"][0].get(k) for k in fields}
                   if ev["dcache_hs"] else {}),
        "to_rob_cycles": [e["cycle"] for e in ev["to_rob"]],
        "to_int_cycles": [e["cycle"] for e in ev["to_int_rf"]],
        "to_rob_count": len(ev["to_rob"]),
        "to_int_count": len(ev["to_int_rf"]),
        "data": (ev["to_int_rf"][0]["data"]
                 if ev["to_int_rf"] else None),
        "completed": ev["completed"],
    }
    ut_check("M-CACHE-RESP-REPLAY", expected=exp, actual=act)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CACHE-REQ-OP")
async def test_closure_cache_minu_request(env, ut_check):
    """Legal MINU opcode maps to the xa_minu command."""

    src0, paddr = 0x76004, 0x96004
    std_val = 0x13579BDF2468ACE0
    data = 0x1122334455667788
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(MINU_OPCODE, SIZE_W), src0=src0,
        rob_idx_value=0x75, rob_idx_flag=1, rob_idx_is_former=0,
        pdest=0x95,
    )
    result = await standard_tx(
        env, sta,
        stds=[StdRequest(lane=0, uop_idx=0, src0=std_val, delay_cycles=0)],
        dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
        dcache=[dcache_resp(data=data, id=0)],
    )
    ev = result_events(result)
    hs = ev["dcache_hs"][0] if ev["dcache_hs"] else {}
    exp = {
        "hs_cycles": [5],
        "cmd": 4,
        "vaddr": oracle_vaddr(src0), "addr": oracle_addr(paddr),
        "word_idx": oracle_word_idx(paddr),
        "amo_data": oracle_broadcast(std_val, SIZE_W),
        "amo_mask": oracle_mask(paddr, SIZE_W),
        "amo_cmp": oracle_broadcast(std_val, SIZE_W),
        "to_rob_count": 1, "to_int_count": 1,
        "data": oracle_to_int_data(data, SIZE_W, paddr, False),
        "completed": True,
    }
    act = {
        "hs_cycles": [e["cycle"] for e in ev["dcache_hs"]],
        "cmd": hs.get("cmd"),
        "vaddr": hs.get("vaddr"), "addr": hs.get("addr"),
        "word_idx": hs.get("word_idx"),
        "amo_data": hs.get("amo_data"), "amo_mask": hs.get("amo_mask"),
        "amo_cmp": hs.get("amo_cmp"),
        "to_rob_count": len(ev["to_rob"]),
        "to_int_count": len(ev["to_int_rf"]),
        "data": (ev["to_int_rf"][0]["data"]
                 if ev["to_int_rf"] else None),
        "completed": ev["completed"],
    }
    ut_check("M-CACHE-REQ-CMD", expected=exp, actual=act)


@pytest.mark.asyncio
@pytest.mark.scenario("S-LRSC-BASE")
async def test_closure_lrsc_sc_block_lr_ignored(env, ut_check):
    """SC request is issued even while dcache_block_lr is high."""

    src0, paddr = 0x78004, 0x98004
    std_val = 0x55AA55AA55AA55AA
    data = 0x1122334455667788
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_SC, SIZE_W), src0=src0,
        rob_idx_flag=0, rob_idx_value=0x77, rob_idx_is_former=1,
        pdest=0x97,
    )
    trace = Trace(env)
    trace.base["dcache_block_lr"] = 1
    for cycle in range(1, 11):
        upd = {}
        if cycle == 1:
            upd.update({
                "in_valid": 1, "in_fuOpType": sta.fu_op_type,
                "in_src0": sta.src0,
                "in_robIdx_flag": sta.rob_idx_flag,
                "in_robIdx_value": sta.rob_idx_value,
                "in_robIdx_isFormer": sta.rob_idx_is_former,
                "in_pdest": sta.pdest,
            })
        if cycle == 2:
            upd.update({
                "store0_valid": 1, "store0_fuOpType": encode_std_fu_op_type(0),
                "store0_src0": std_val,
            })
        if cycle == 3:
            upd.update({
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                "dtlb_resp_fullva": src0, "dtlb_resp_pbmt": 0,
            })
        if cycle == 6:
            upd.update({
                "dcache_resp_valid": 1, "dcache_resp_data": data,
                "dcache_resp_id": 1,
            })
        await trace.step(**upd)
    h = trace.harvest()
    hs = h["dcache_hs"][0] if h["dcache_hs"] else {}
    exp = {
        "hs_cycles": [5], "cmd": oracle_cmd(AMO_OPCODE_SC, SIZE_W),
        "vaddr": oracle_vaddr(src0), "addr": oracle_addr(paddr),
        "word_idx": oracle_word_idx(paddr),
        "amo_data": oracle_broadcast(std_val, SIZE_W),
        "amo_mask": oracle_mask(paddr, SIZE_W),
        "amo_cmp": oracle_broadcast(std_val, SIZE_W),
        "to_rob_cycles": [8], "to_int_cycles": [8],
        "to_rob_count": 1, "to_int_count": 1,
        "data": data & ((1 << 64) - 1),
        "idle_after": 1,
    }
    act = {
        "hs_cycles": [e["cycle"] for e in h["dcache_hs"]],
        "cmd": hs.get("cmd"), "vaddr": hs.get("vaddr"),
        "addr": hs.get("addr"), "word_idx": hs.get("word_idx"),
        "amo_data": hs.get("amo_data"), "amo_mask": hs.get("amo_mask"),
        "amo_cmp": hs.get("amo_cmp"),
        "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
        "to_int_cycles": [e["cycle"] for e in h["to_int_rf"]],
        "to_rob_count": len(h["to_rob"]),
        "to_int_count": len(h["to_int_rf"]),
        "data": (h["to_int_rf"][0]["data"]
                 if h["to_int_rf"] else None),
        "idle_after": h["ready_by_cycle"][10],
    }
    ut_check("M-LRSC-SC-REQ", expected=exp, actual=act)


@pytest.mark.asyncio
@pytest.mark.scenario("S-CACHE-RESP-DATA")
async def test_closure_cache_resp_q_high_zero(env, ut_check):
    """AMOCAS.Q second writeback carries a zero high 64-bit half."""

    rd_l, rs2_l = 0x0102030405060708, 0x1112131415161718
    rd_h, rs2_h = 0x2122232425262728, 0x3132333435363738
    paddr, fullva = 0x5000, 0x4000
    dl = 0x99AABBCCDDEEFF00
    data = dl
    sta1 = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, 4, uop_idx=0),
        src0=fullva, rob_idx_flag=1, rob_idx_value=0x11,
        rob_idx_is_former=0, pdest=0x21,
    )
    sta2 = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, 4, uop_idx=2),
        src0=0x8888, rob_idx_flag=0, rob_idx_value=0x22,
        rob_idx_is_former=1, pdest=0x42,
    )
    s1 = {"in_valid": 1, "in_fuOpType": sta1.fu_op_type, "in_src0": sta1.src0,
          "in_robIdx_flag": 1, "in_robIdx_value": 0x11,
          "in_robIdx_isFormer": 0, "in_pdest": 0x21}
    s2 = {"in_valid": 1, "in_fuOpType": sta2.fu_op_type, "in_src0": sta2.src0,
          "in_robIdx_flag": 0, "in_robIdx_value": 0x22,
          "in_robIdx_isFormer": 1, "in_pdest": 0x42}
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
                "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                "dtlb_resp_fullva": fullva, "dtlb_resp_pbmt": 0,
            })
        if cycle == 4:
            upd.update({
                "store1_valid": 1, "store1_fuOpType": encode_std_fu_op_type(3),
                "store1_src0": rs2_h,
            })
        if cycle == 8:
            upd.update({
                "dcache_resp_valid": 1, "dcache_resp_data": data,
                "dcache_resp_id": 0,
            })
        await trace.step(**upd)
    h = trace.harvest()
    exp = {
        "accept_cycles": [1, 2], "hs_cycles": [6],
        "to_rob_cycles": [10, 11, 12, 13],
        "to_int_cycles": [10, 11],
        "to_rob_count": 4, "to_int_count": 2,
        "to_int_data": [dl, 0],
        "to_int_pdest": [0x21, 0x42],
        "idle_after": 1,
    }
    act = {
        "accept_cycles": [e["cycle"] for e in h["accepts"]],
        "hs_cycles": [e["cycle"] for e in h["dcache_hs"]],
        "to_rob_cycles": [e["cycle"] for e in h["to_rob"]],
        "to_int_cycles": [e["cycle"] for e in h["to_int_rf"]],
        "to_rob_count": len(h["to_rob"]),
        "to_int_count": len(h["to_int_rf"]),
        "to_int_data": [e["data"] for e in h["to_int_rf"]],
        "to_int_pdest": [e["pdest"] for e in h["to_int_rf"]],
        "idle_after": h["ready_by_cycle"][14],
    }
    ut_check("M-CACHE-RESP-FINISH", expected=exp, actual=act)

@pytest.mark.asyncio
@pytest.mark.scenario("S-TRIGGER-MATCH-CMP")
async def test_closure_trigger_amocas_hit_branches(env, ut_check):
    """AMOCAS trigger store-only, load-only and both hit branches."""

    exp_records, act_records = [], []
    cases = [
        ("store_hit_only", 1, 0),
        ("load_hit_only", 0, 1),
        ("both_hit", 1, 1),
    ]
    for idx, (label, store, load) in enumerate(cases):
        set_controls(env)
        addr = 0x58000 + idx * 0x100
        await program_trigger(
            env, 0, match_type=0, select=0, action=1, chain=0,
            store=store, load=load, tdata2=addr,
        )
        set_controls(
            env, trigger_enable_0=1, trigger_can_raise_bp_exp=1,
            trigger_debug_mode=0,
        )
        await pulse_redirect(env)
        paddr = addr + 0x20000
        data = ((0x0F1E2D3C4B5A6978 ^ idx) << 64) | (
            0x8796A5B4C3D2E1F0 ^ (idx * 0x1111111111111111))
        rob = (idx & 1, 0x60 + idx, idx & 1)
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(AMO_OPCODE_CAS, SIZE_D),
            src0=addr, rob_idx_flag=rob[0], rob_idx_value=rob[1],
            rob_idx_is_former=rob[2], pdest=0x70 + idx,
        )
        result = await standard_tx(
            env, sta,
            stds=[
                StdRequest(lane=0, uop_idx=0, src0=0x80FF7F00A55A1234,
                           delay_cycles=0),
                StdRequest(lane=1, uop_idx=1, src0=0x7F0080FF5AA5EDC0,
                           delay_cycles=0),
            ],
            dtlb=[dtlb_resp(paddr=paddr, fullva=addr)],
            dcache=[dcache_resp(data=data, id=0)],
        )
        ev = result_events(result)
        rob_ev = ev["to_rob"][0] if ev["to_rob"] else {}
        exp_records.append({
            "case": label,
            "to_rob_cycles": [5, 6],
            "to_int_cycles": [5],
            "to_rob_count": 2,
            "to_int_count": 1,
            "dcache_hs_count": 0,
            "trigger": 1,
            "breakPoint": 1,
            "completed": True,
        })
        act_records.append({
            "case": label,
            "to_rob_cycles": [e["cycle"] for e in ev["to_rob"]],
            "to_int_cycles": [e["cycle"] for e in ev["to_int_rf"]],
            "to_rob_count": len(ev["to_rob"]),
            "to_int_count": len(ev["to_int_rf"]),
            "dcache_hs_count": len(ev["dcache_hs"]),
            "trigger": rob_ev.get("trigger"),
            "breakPoint": rob_ev.get("exceptionVec_3"),
            "completed": ev["completed"],
        })
    ut_check("M-TRIGGER-MATCH-LDST",
             expected=exp_records, actual=act_records)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WB-ROB-NORMAL")
async def test_closure_wb_rob_fields_mask(env, ut_check):
    """Compare full ROB writeback fields, then sample the compare-event bin."""

    src0, paddr = 0x5A004, 0x6A004
    data = 0x1122334455667788
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, SIZE_W), src0=src0,
        rob_idx_flag=1, rob_idx_value=0x45, rob_idx_is_former=0,
        pdest=0x75,
    )
    result = await standard_tx(
        env, sta,
        dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
        dcache=[dcache_resp(data=data, id=0)],
    )
    ev = result_events(result)
    rob_ev = ev["to_rob"][0] if ev["to_rob"] else {}
    exp_rob = {
        "valid": 1,
        "robIdx_flag": sta.rob_idx_flag,
        "robIdx_value": sta.rob_idx_value,
        "robIdx_isFormer": sta.rob_idx_is_former,
        "trigger": 0xF,
        "isMMIO": 0,
        **{f"exceptionVec_{b}": 0 for b in EXCEPTION_BITS},
    }
    act_rob = {k: rob_ev.get(k) for k in exp_rob}
    exp_timing = {
        "to_rob_cycles": [8], "to_int_cycles": [8],
        "to_rob_count": 1, "to_int_count": 1, "completed": True,
    }
    act_timing = {
        "to_rob_cycles": [e["cycle"] for e in ev["to_rob"]],
        "to_int_cycles": [e["cycle"] for e in ev["to_int_rf"]],
        "to_rob_count": len(ev["to_rob"]),
        "to_int_count": len(ev["to_int_rf"]),
        "completed": ev["completed"],
    }
    ut_check("M-WB-ROB-NORMAL-FIELDS",
             expected=[exp_rob], actual=[act_rob])
    ut_check("M-WB-ROB-NORMAL-COUNT",
             expected=exp_timing, actual=act_timing)
    # Comparison-event bin: only recorded after the independent checks pass.
    sample_wb(rob_wb_fields_mask=15)


@pytest.mark.asyncio
@pytest.mark.scenario("S-WB-INT-BASE")
async def test_closure_wb_int_contract_mask(env, ut_check):
    """Compare full INT writeback contract, then sample the compare-event bin."""

    src0, paddr = 0x5C004, 0x6C004
    data = 0x1122334455667788
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, SIZE_W), src0=src0,
        rob_idx_flag=1, rob_idx_value=0x47, rob_idx_is_former=0,
        pdest=0x77,
    )
    result = await standard_tx(
        env, sta,
        dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
        dcache=[dcache_resp(data=data, id=0)],
    )
    ev = result_events(result)
    int_ev = ev["to_int_rf"][0] if ev["to_int_rf"] else {}
    exp_int = {
        "valid": 1,
        "pdest": sta.pdest,
        "data": oracle_to_int_data(data, SIZE_W, paddr, False),
    }
    act_int = {k: int_ev.get(k) for k in exp_int}
    exp_timing = {
        "to_rob_cycles": [8], "to_int_cycles": [8],
        "to_rob_count": 1, "to_int_count": 1, "completed": True,
    }
    act_timing = {
        "to_rob_cycles": [e["cycle"] for e in ev["to_rob"]],
        "to_int_cycles": [e["cycle"] for e in ev["to_int_rf"]],
        "to_rob_count": len(ev["to_rob"]),
        "to_int_count": len(ev["to_int_rf"]),
        "completed": ev["completed"],
    }
    ut_check("M-WB-INT-FIELDS",
             expected=[exp_int], actual=[act_int])
    ut_check("M-WB-INT-TIMING",
             expected=exp_timing, actual=act_timing)
    # Comparison-event bin: only recorded after the independent checks pass.
    sample_wb(int_wb_contract_mask=7)
