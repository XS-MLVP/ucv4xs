"""Replayable constrained-random scenarios for AtomicsUnit.

Every sample is generated from the task seed (`toffee_ut_seed`) so that a
failing node can be reproduced with the same inputs.  Expected values come from
the same independent port-history oracles used by the directed scenarios and
never from DUT internal state.
"""

from random import Random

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
    oracle_to_int_data,
    oracle_vaddr,
    oracle_word_idx,
    program_trigger,
    pulse_redirect,
    result_events,
    run_checks,
    set_controls,
    standard_tx,
)
from ut_project.tests.trigger_model import make_cfg, trigger_outcome

MASK50 = (1 << 50) - 1
MASK48 = (1 << 48) - 1
MASK128 = (1 << 128) - 1

NONCAS_OPS = (
    AMO_OPCODE_LR, AMO_OPCODE_SC, AMO_OPCODE_SWAP, AMO_OPCODE_ADD,
    AMO_OPCODE_AND, AMO_OPCODE_XOR, AMO_OPCODE_OR, AMO_OPCODE_MIN,
    AMO_OPCODE_MAX, AMO_OPCODE_MINU_MAXU,
)
SIZES_4 = (SIZE_B, SIZE_H, SIZE_W, SIZE_D)
ALL_SIZES = (SIZE_B, SIZE_H, SIZE_W, SIZE_D, SIZE_Q)
ALIGN_BYTES = {SIZE_B: 1, SIZE_H: 2, SIZE_W: 4, SIZE_D: 8, SIZE_Q: 16}
DC_REQ_KEYS = ("cycle", "valid", "cmd", "vaddr", "addr", "word_idx",
               "amo_data", "amo_mask", "amo_cmp")
DTLB_KEYS = ("cycle", "valid", "vaddr", "fullva", "cmd",
             "robIdx_flag", "robIdx_value", "robIdx_isFormer")
PF_FIELDS = (
    ("pf_ld", 13), ("pf_st", 15), ("af_ld", 5),
    ("af_st", 7), ("gpf_ld", 21), ("gpf_st", 23),
)
ZERO_CFG = make_cfg(tdata2=0, match_type=0, select=0, action=5, chain=0,
                    store=0, load=0)


def _seed(request):
    return request.config.getoption("toffee_ut_seed")


def _addr_for(rng, size, width):
    """Return a random address of `width` bits aligned to `size`."""

    align = ALIGN_BYTES[size]
    mask = (1 << width) - 1
    block = rng.getrandbits(width) & ~0x3F & mask
    offset = rng.randrange(0, 64, align)
    return (block | offset) & mask


def _rand_rob(rng):
    return (rng.randrange(2), rng.randrange(256), rng.randrange(2))


def _dc_req_proj(events):
    return [{k: e.get(k) for k in DC_REQ_KEYS} for e in events]


def _dtlb_proj(events):
    return [{k: e.get(k) for k in DTLB_KEYS} for e in events]


def _bits_list(one_bits):
    return [1 if b in one_bits else 0 for b in EXCEPTION_BITS]


def _rob_bits(rob):
    return [rob.get(f"exceptionVec_{b}") for b in EXCEPTION_BITS]


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-ACCEPT-STD-NONCAS")
async def test_random_accept_std_noncas(env, ut_check, request):
    """Random legal op/size/address/operand/std-delay combinations."""

    seed = _seed(request)
    rng = Random(seed)
    print(f"[random] seed={seed} test_random_accept_std_noncas")
    set_controls(env)
    cases = []
    for _ in range(4):
        cases.append(("lr_nowait", AMO_OPCODE_LR, rng.choice(SIZES_4), 4))
    for _ in range(4):
        cases.append(("lr_slot", AMO_OPCODE_LR, rng.choice(SIZES_4),
                      rng.randrange(0, 3)))
    non_lr_ops = tuple(op for op in NONCAS_OPS if op != AMO_OPCODE_LR)
    for _ in range(6):
        cases.append(("non_lr", rng.choice(non_lr_ops), rng.choice(SIZES_4),
                      rng.randrange(0, 5)))

    exp_slot, act_slot = [], []
    exp_wait, act_wait = [], []
    exp_lr, act_lr = [], []
    for kind, op, size, delay in cases:
        src0 = _addr_for(rng, size, 64)
        paddr = _addr_for(rng, size, 48)
        value = rng.getrandbits(64)
        data = rng.getrandbits(128)
        lane = rng.randrange(2)
        dc_id = rng.randrange(2)
        rob = _rand_rob(rng)
        pdest = rng.randrange(256)
        label = (f"{kind},op={op},size={size},delay={delay},lane={lane},"
                 f"src0={src0:#x},paddr={paddr:#x}")
        print(f"[random] {label}")
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, size), src0=src0,
            rob_idx_flag=rob[0], rob_idx_value=rob[1],
            rob_idx_is_former=rob[2], pdest=pdest,
        )
        std = StdRequest(lane=lane, uop_idx=0, src0=value,
                         delay_cycles=delay)
        result = await standard_tx(
            env, sta, stds=[std],
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=data, id=dc_id)],
        )
        ev = result_events(result)
        std_cycle = 2 + delay
        if kind == "non_lr":
            first_req = max(5, std_cycle + 2)
        else:
            first_req = 5

        if kind == "lr_nowait":
            exp_lr.append({
                "case": label, "std_cycle": 6, "req_cycle": 5,
                "request_before_std": True, "completed": True,
            })
            act_lr.append({
                "case": label,
                "std_cycle": ev["std_sent"][0]["cycle"] if ev["std_sent"] else None,
                "req_cycle": ev["dcache_hs"][0]["cycle"] if ev["dcache_hs"] else None,
                "request_before_std": bool(
                    ev["dcache_hs"] and ev["std_sent"]
                    and ev["dcache_hs"][0]["cycle"] < ev["std_sent"][0]["cycle"]
                ),
                "completed": ev["completed"],
            })
        else:
            exp_std = [{
                "cycle": std_cycle, "lane": lane, "uop_idx": 0,
                "src0": value, "delay_cycles": delay,
            }]
            exp_req = [{
                "cycle": first_req, "valid": 1,
                "cmd": oracle_cmd(op, size),
                "vaddr": oracle_vaddr(src0),
                "addr": oracle_addr(paddr),
                "word_idx": oracle_word_idx(paddr),
                "amo_data": oracle_broadcast(value, size),
                "amo_mask": oracle_mask(paddr, size),
                "amo_cmp": oracle_broadcast(value, size),
            }]
            exp_slot.append({
                "case": label, "std_sent": exp_std,
                "dcache_req": _dc_req_proj(exp_req), "completed": True,
            })
            act_slot.append({
                "case": label,
                "std_sent": [
                    {k: e[k] for k in
                     ("cycle", "lane", "uop_idx", "src0", "delay_cycles")}
                    for e in ev["std_sent"]
                ],
                "dcache_req": _dc_req_proj(ev["dcache_hs"]),
                "completed": ev["completed"],
            })
        if kind == "non_lr":
            exp_wait.append({
                "case": label, "std_cycle": std_cycle,
                "first_req_cycle": first_req,
                "handshake_cycle": first_req,
                "no_early_request": True, "completed": True,
            })
            actual_std_cycle = (ev["std_sent"][0]["cycle"]
                                if ev["std_sent"] else None)
            act_wait.append({
                "case": label, "std_cycle": actual_std_cycle,
                "first_req_cycle": (ev["dcache_obs"][0]["cycle"]
                                    if ev["dcache_obs"] else None),
                "handshake_cycle": (ev["dcache_hs"][0]["cycle"]
                                    if ev["dcache_hs"] else None),
                "no_early_request": (
                    actual_std_cycle is not None and all(
                        e["cycle"] >= actual_std_cycle + 2
                        for e in ev["dcache_obs"]
                    )
                ),
                "completed": ev["completed"],
            })

    run_checks(ut_check, [
        ("M-STD-NONCAS-SLOT", exp_slot, act_slot),
        ("M-STD-NONCAS-WAIT", exp_wait, act_wait),
        ("M-STD-LR-NOWAIT", exp_lr, act_lr),
    ])


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-TLB-REQ-FIELDS")
async def test_random_tlb_req_fields(env, ut_check, request):
    """Random 64-bit source addresses, 48-bit PA and robIdx fields."""

    seed = _seed(request)
    rng = Random(seed)
    print(f"[random] seed={seed} test_random_tlb_req_fields")
    set_controls(env)
    exp_fields, act_fields = [], []
    exp_state, act_state = [], []
    for _ in range(8):
        op = rng.choice((AMO_OPCODE_LR, AMO_OPCODE_SC,
                         AMO_OPCODE_ADD, AMO_OPCODE_CAS))
        size = rng.choice(SIZES_4)
        src0 = _addr_for(rng, size, 64)
        paddr = _addr_for(rng, size, 48)
        rob = _rand_rob(rng)
        pdest = rng.randrange(256)
        if op == AMO_OPCODE_LR:
            stds = []
        elif op == AMO_OPCODE_CAS:
            stds = [
                StdRequest(lane=0, uop_idx=0, src0=rng.getrandbits(64),
                           delay_cycles=rng.randrange(3)),
                StdRequest(lane=1, uop_idx=1, src0=rng.getrandbits(64),
                           delay_cycles=rng.randrange(3)),
            ]
        else:
            stds = [StdRequest(lane=rng.randrange(2), uop_idx=0,
                               src0=rng.getrandbits(64),
                               delay_cycles=rng.randrange(3))]
        label = (f"op={op},size={size},src0={src0:#x},paddr={paddr:#x},"
                 f"rob={rob}")
        print(f"[random] {label}")
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, size), src0=src0,
            rob_idx_flag=rob[0], rob_idx_value=rob[1],
            rob_idx_is_former=rob[2], pdest=pdest,
        )
        result = await standard_tx(
            env, sta, stds=stds,
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=rng.getrandbits(128), id=rng.randrange(2))],
        )
        ev = result_events(result)
        cmd = 4 if op == AMO_OPCODE_LR else 5
        req = {
            "valid": 1, "vaddr": src0 & MASK50, "fullva": src0,
            "cmd": cmd, "robIdx_flag": rob[0],
            "robIdx_value": rob[1], "robIdx_isFormer": rob[2],
        }
        exp_fields.append({
            "case": label,
            "dtlb_req": [{**req, "cycle": 2}, {**req, "cycle": 3}],
        })
        act_fields.append({
            "case": label,
            "dtlb_req": _dtlb_proj(ev["dtlb_req"]),
        })
        exp_rob = 2 if op == AMO_OPCODE_CAS else 1
        exp_state.append({
            "case": label, "dtlb_req_cycles": [2, 3],
            "only_request_state": True,
            "after_final_resp_no_req": True,
            "to_rob_count": exp_rob, "to_int_rf_count": 1,
            "completed": True,
        })
        act_state.append({
            "case": label,
            "dtlb_req_cycles": [e["cycle"] for e in ev["dtlb_req"]],
            "only_request_state": all(e["cycle"] in (2, 3)
                                      for e in ev["dtlb_req"]),
            "after_final_resp_no_req": all(e["cycle"] < 4
                                           for e in ev["dtlb_req"]),
            "to_rob_count": len(ev["to_rob"]),
            "to_int_rf_count": len(ev["to_int_rf"]),
            "completed": ev["completed"],
        })
    run_checks(ut_check, [
        ("M-TLB-REQ-FIELDS", exp_fields, act_fields),
        ("M-TLB-REQ-STATE", exp_state, act_state),
    ])


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-TLB-RESP-PF")
async def test_random_tlb_resp_pf(env, ut_check, request):
    """Random combinations of the six page/access/guest fault inputs."""

    seed = _seed(request)
    rng = Random(seed)
    print(f"[random] seed={seed} test_random_tlb_resp_pf")
    exp_map, act_map = [], []
    exp_done, act_done = [], []
    for i in range(10):
        op = rng.choice((AMO_OPCODE_LR, AMO_OPCODE_ADD))
        subset_bits = 0 if i == 0 else (63 if i == 1 else rng.randrange(64))
        exc = {name: (subset_bits >> j) & 1
               for j, (name, _) in enumerate(PF_FIELDS)}
        src0 = _addr_for(rng, SIZE_W, 64)
        paddr = _addr_for(rng, SIZE_W, 48)
        gpaddr = rng.getrandbits(64)
        is_vs_nonleaf = rng.randrange(2)
        rob = _rand_rob(rng)
        pdest = rng.randrange(256)
        data = rng.getrandbits(128)
        label = (f"op={op},exc={subset_bits:#x},src0={src0:#x},"
                 f"paddr={paddr:#x},gpaddr={gpaddr:#x},"
                 f"vs={is_vs_nonleaf},rob={rob}")
        print(f"[random] {label}")
        set_controls(env)
        await pulse_redirect(env)
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, SIZE_W), src0=src0,
            rob_idx_flag=rob[0], rob_idx_value=rob[1],
            rob_idx_is_former=rob[2], pdest=pdest,
        )
        stds = [] if op == AMO_OPCODE_LR else [
            StdRequest(lane=0, uop_idx=0, src0=rng.getrandbits(64),
                       delay_cycles=0),
        ]
        result = await standard_tx(
            env, sta, stds=stds,
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0, gpaddr=gpaddr,
                            is_vs_nonleaf=is_vs_nonleaf, **exc)],
            dcache=[dcache_resp(data=data, id=0)],
        )
        ev = result_events(result)
        bits_expected = {bit for name, bit in PF_FIELDS if exc[name]}
        exp_bits = _bits_list(bits_expected)
        rob_ev = ev["to_rob"][0] if ev["to_rob"] else {}
        rob_bits = _rob_bits(rob_ev)
        exp_map.append({
            "case": label, "exception_bits": exp_bits,
            "unset_bits_zero": True,
        })
        act_map.append({
            "case": label, "exception_bits": rob_bits,
            "unset_bits_zero": all(
                rob_bits[j] == 0
                for j, bit in enumerate(EXCEPTION_BITS)
                if bit not in bits_expected
            ),
        })
        if bits_expected:
            to_rob_cycle = rob_ev.get("cycle")
            exc_at = next(
                (e for e in ev["excinfo"] if e["cycle"] == to_rob_cycle),
                ev["excinfo"][0] if ev["excinfo"] else {},
            )
            exc_bits = [exc_at.get(f"exceptionVec_{b}")
                        for b in EXCEPTION_BITS]
            exp_done.append({
                "case": label, "exception_path": True,
                "dcache_hs_count": 0,
                "to_rob_count": 1, "to_int_rf_count": 1,
                "to_rob_cycle": 5, "completed": True,
                "excinfo_present": True, "excinfo_bits": exp_bits,
                "to_rob_bits": exp_bits, "excinfo_matches_to_rob": True,
                "exc_robIdx": list(rob), "exc_vaddr": src0,
                "exc_gpaddr": gpaddr, "exc_is_vs_nonleaf": is_vs_nonleaf,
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
                "excinfo_bits": exc_bits, "to_rob_bits": rob_bits,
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
                "case": label, "exception_path": False,
                "dcache_hs_cycles": [5],
                "to_rob_count": 1, "to_int_rf_count": 1,
                "to_rob_cycle": 8, "to_int_rf_cycle": 8,
                "excinfo_present": False,
                "writeback_data": oracle_to_int_data(
                    data, SIZE_W, paddr, False),
                "completed": True,
            })
            act_done.append({
                "case": label,
                "exception_path": len(ev["excinfo"]) > 0,
                "dcache_hs_cycles": [e["cycle"] for e in ev["dcache_hs"]],
                "to_rob_count": len(ev["to_rob"]),
                "to_int_rf_count": len(ev["to_int_rf"]),
                "to_rob_cycle": rob_ev.get("cycle"),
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


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-CACHE-REQ-OP")
async def test_random_cache_req_op(env, ut_check, request):
    """Random op/size/aligned offset/operand/backpressure combinations."""

    seed = _seed(request)
    rng = Random(seed)
    print(f"[random] seed={seed} test_random_cache_req_op")
    set_controls(env)
    ops = NONCAS_OPS + (AMO_OPCODE_CAS,)
    exp_cmd, act_cmd = [], []
    exp_addr, act_addr = [], []
    exp_data, act_data = [], []
    exp_mask, act_mask = [], []
    exp_bp, act_bp = [], []
    req_keys = ("cmd", "vaddr", "addr", "word_idx",
                "amo_data", "amo_mask", "amo_cmp")
    for _ in range(10):
        op = rng.choice(ops)
        size = rng.choice(SIZES_4)
        src0 = _addr_for(rng, size, 64)
        paddr = _addr_for(rng, size, 48)
        bp = rng.randrange(0, 4)
        rob = _rand_rob(rng)
        pdest = rng.randrange(256)
        if op == AMO_OPCODE_CAS:
            rd = rng.getrandbits(64)
            rs2 = rng.getrandbits(64)
            if rd == rs2:
                rs2 ^= 1
            d0, d1 = rng.randrange(3), rng.randrange(3)
            stds = [
                StdRequest(lane=0, uop_idx=0, src0=rd, delay_cycles=d0),
                StdRequest(lane=1, uop_idx=1, src0=rs2, delay_cycles=d1),
            ]
            delays = [d0, d1]
            exp_data_val = oracle_broadcast(rs2, size)
            exp_cmp_val = oracle_broadcast(rd, size)
        else:
            value = rng.getrandbits(64)
            d0 = rng.randrange(3)
            stds = [StdRequest(lane=rng.randrange(2), uop_idx=0,
                               src0=value, delay_cycles=d0)]
            delays = [d0]
            exp_data_val = oracle_broadcast(value, size)
            exp_cmp_val = exp_data_val
        if op == AMO_OPCODE_LR:
            first_req = 5
        else:
            first_req = max(5, 4 + max(delays))
        label = (f"op={op},size={size},bp={bp},src0={src0:#x},"
                 f"paddr={paddr:#x},delays={delays}")
        print(f"[random] {label}")
        state = {"seen": 0}

        def ready(step, snapshot, state=state, bp=bp):
            if logic_int(snapshot["dcache_req_valid"],
                         "dcache_req_valid") == 1:
                state["seen"] += 1
                return 1 if state["seen"] > bp else 0
            return 1

        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, size), src0=src0,
            rob_idx_flag=rob[0], rob_idx_value=rob[1],
            rob_idx_is_former=rob[2], pdest=pdest,
        )
        result = await standard_tx(
            env, sta, stds=stds,
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=rng.getrandbits(128),
                                id=rng.randrange(2))],
            dcache_ready=ready,
        )
        ev = result_events(result)
        obs = ev["dcache_obs"]
        hs = ev["dcache_hs"]
        exp_fields = {
            "cmd": oracle_cmd(op, size),
            "vaddr": oracle_vaddr(src0),
            "addr": oracle_addr(paddr),
            "word_idx": oracle_word_idx(paddr),
            "amo_data": exp_data_val,
            "amo_mask": oracle_mask(paddr, size),
            "amo_cmp": exp_cmp_val,
        }
        actual_hs = hs[0] if hs else {}
        exp_cmd.append({"case": label, "cmd": exp_fields["cmd"],
                        "completed": True})
        act_cmd.append({"case": label, "cmd": actual_hs.get("cmd"),
                        "completed": ev["completed"]})
        exp_addr.append({
            "case": label, "vaddr": exp_fields["vaddr"],
            "addr": exp_fields["addr"],
            "word_idx": exp_fields["word_idx"], "completed": True,
        })
        act_addr.append({
            "case": label, "vaddr": actual_hs.get("vaddr"),
            "addr": actual_hs.get("addr"),
            "word_idx": actual_hs.get("word_idx"),
            "completed": ev["completed"],
        })
        exp_data.append({
            "case": label, "amo_data": exp_fields["amo_data"],
            "amo_cmp": exp_fields["amo_cmp"], "completed": True,
        })
        act_data.append({
            "case": label, "amo_data": actual_hs.get("amo_data"),
            "amo_cmp": actual_hs.get("amo_cmp"),
            "completed": ev["completed"],
        })
        exp_mask.append({"case": label, "amo_mask": exp_fields["amo_mask"],
                         "completed": True})
        act_mask.append({"case": label, "amo_mask": actual_hs.get("amo_mask"),
                         "completed": ev["completed"]})
        exp_obs_cycles = list(range(first_req, first_req + bp + 1))
        stable = bool(obs) and all(
            all(obs[0][k] == e[k] for k in req_keys) for e in obs
        )
        exp_bp.append({
            "case": label, "observed_cycles": exp_obs_cycles,
            "handshake_cycles": [first_req + bp],
            "stable_fields": True, "fields": exp_fields,
            "completed": True,
        })
        act_bp.append({
            "case": label,
            "observed_cycles": [e["cycle"] for e in obs],
            "handshake_cycles": [e["cycle"] for e in hs],
            "stable_fields": stable,
            "fields": ({k: actual_hs.get(k) for k in req_keys}
                       if hs else {}),
            "completed": ev["completed"],
        })
    run_checks(ut_check, [
        ("M-CACHE-REQ-CMD", exp_cmd, act_cmd),
        ("M-CACHE-REQ-ADDR", exp_addr, act_addr),
        ("M-CACHE-REQ-DATA", exp_data, act_data),
        ("M-CACHE-REQ-MASK", exp_mask, act_mask),
        ("M-CACHE-REQ-BP", exp_bp, act_bp),
    ])


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-CACHE-RESP-MISS")
async def test_random_cache_resp_miss(env, ut_check, request):
    """Random replay/wait miss sequences before the final non-miss response."""

    seed = _seed(request)
    rng = Random(seed)
    print(f"[random] seed={seed} test_random_cache_resp_miss")
    set_controls(env)
    combos = ([(rng.randrange(1, 3), rng.randrange(0, 3)) for _ in range(4)]
              + [(rng.randrange(0, 3), rng.randrange(1, 3)) for _ in range(4)])
    ops = (AMO_OPCODE_LR, AMO_OPCODE_SC, AMO_OPCODE_ADD, AMO_OPCODE_XOR)
    exp_replay, act_replay = [], []
    exp_wait, act_wait = [], []
    req_keys = ("cmd", "vaddr", "addr", "word_idx",
                "amo_data", "amo_mask", "amo_cmp")
    for r, w in combos:
        op = rng.choice(ops)
        size = rng.choice(SIZES_4)
        src0 = _addr_for(rng, size, 64)
        paddr = _addr_for(rng, size, 48)
        value = rng.getrandbits(64)
        good = rng.getrandbits(128)
        delay = rng.randrange(0, 3)
        rob = _rand_rob(rng)
        pdest = rng.randrange(256)
        first_hs = 5 if op == AMO_OPCODE_LR else max(5, 4 + delay)
        hs_cycles = [first_hs + 2 * i for i in range(r + 1)]
        finish_cycle = first_hs + 3 + 2 * r + w
        label = (f"op={op},size={size},r={r},w={w},delay={delay},"
                 f"src0={src0:#x},paddr={paddr:#x}")
        print(f"[random] {label}")
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, size), src0=src0,
            rob_idx_flag=rob[0], rob_idx_value=rob[1],
            rob_idx_is_former=rob[2], pdest=pdest,
        )
        stds = [StdRequest(lane=rng.randrange(2), uop_idx=0, src0=value,
                           delay_cycles=delay)]
        responses = (
            [dcache_resp(data=rng.getrandbits(128), id=rng.randrange(64),
                         miss=1, replay=1) for _ in range(r)]
            + [dcache_resp(data=rng.getrandbits(128), id=rng.randrange(64),
                           miss=1, replay=0) for _ in range(w)]
            + [dcache_resp(data=good, id=rng.randrange(64), miss=0, replay=0)]
        )
        result = await standard_tx(
            env, sta, stds=stds,
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=responses,
        )
        ev = result_events(result)
        exp_fields = {
            "cmd": oracle_cmd(op, size),
            "vaddr": oracle_vaddr(src0),
            "addr": oracle_addr(paddr),
            "word_idx": oracle_word_idx(paddr),
            "amo_data": oracle_broadcast(value, size),
            "amo_mask": oracle_mask(paddr, size),
            "amo_cmp": oracle_broadcast(value, size),
        }
        obs = ev["dcache_obs"]
        hs = ev["dcache_hs"]
        fields_identical = bool(obs) and all(
            all(obs[0][k] == e[k] for k in req_keys) for e in obs
        )
        exp_data = oracle_to_int_data(good, size, paddr, op == AMO_OPCODE_SC)
        if r > 0:
            exp_replay.append({
                "case": label, "observed_cycles": hs_cycles,
                "handshake_cycles": hs_cycles, "fields_identical": True,
                "request_fields": exp_fields, "writeback_data": exp_data,
                "to_rob_count": 1, "to_int_rf_count": 1, "completed": True,
            })
            act_replay.append({
                "case": label,
                "observed_cycles": [e["cycle"] for e in obs],
                "handshake_cycles": [e["cycle"] for e in hs],
                "fields_identical": fields_identical,
                "request_fields": ({k: hs[0].get(k) for k in req_keys}
                                   if hs else {}),
                "writeback_data": (ev["to_int_rf"][0]["data"]
                                   if ev["to_int_rf"] else None),
                "to_rob_count": len(ev["to_rob"]),
                "to_int_rf_count": len(ev["to_int_rf"]),
                "completed": ev["completed"],
            })
        if w > 0:
            exp_wait.append({
                "case": label, "handshake_cycles": hs_cycles,
                "no_early_writeback": True, "finish_cycle": finish_cycle,
                "writeback_data": exp_data,
                "to_rob_count": 1, "to_int_rf_count": 1, "completed": True,
            })
            act_wait.append({
                "case": label,
                "handshake_cycles": [e["cycle"] for e in hs],
                "no_early_writeback": (
                    all(e["cycle"] >= finish_cycle for e in ev["to_rob"])
                    and all(e["cycle"] >= finish_cycle
                            for e in ev["to_int_rf"])
                ),
                "finish_cycle": (ev["to_rob"][0]["cycle"]
                                 if ev["to_rob"] else None),
                "writeback_data": (ev["to_int_rf"][0]["data"]
                                   if ev["to_int_rf"] else None),
                "to_rob_count": len(ev["to_rob"]),
                "to_int_rf_count": len(ev["to_int_rf"]),
                "completed": ev["completed"],
            })
    run_checks(ut_check, [
        ("M-CACHE-RESP-REPLAY", exp_replay, act_replay),
        ("M-CACHE-RESP-WAIT", exp_wait, act_wait),
    ])


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-CACHE-RESP-DATA")
async def test_random_cache_resp_data(env, ut_check, request):
    """Random 128-bit response data, aligned offset, size and sign bits."""

    seed = _seed(request)
    rng = Random(seed)
    print(f"[random] seed={seed} test_random_cache_resp_data")
    set_controls(env)
    exp_shift, act_shift = [], []
    exp_sext, act_sext = [], []
    exp_finish, act_finish = [], []
    for _ in range(10):
        op = rng.choice((AMO_OPCODE_LR, AMO_OPCODE_SC, AMO_OPCODE_ADD))
        size = rng.choice(SIZES_4)
        src0 = _addr_for(rng, size, 64)
        paddr = _addr_for(rng, size, 48)
        data = rng.getrandbits(128)
        dc_id = rng.randrange(2)
        delay = rng.randrange(0, 3)
        rob = _rand_rob(rng)
        pdest = rng.randrange(256)
        first_hs = 5 if op == AMO_OPCODE_LR else max(5, 4 + delay)
        finish_cycle = first_hs + 3
        label = (f"op={op},size={size},src0={src0:#x},paddr={paddr:#x},"
                 f"data={data:#034x},id={dc_id},delay={delay}")
        print(f"[random] {label}")
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, size), src0=src0,
            rob_idx_flag=rob[0], rob_idx_value=rob[1],
            rob_idx_is_former=rob[2], pdest=pdest,
        )
        stds = [] if op == AMO_OPCODE_LR else [
            StdRequest(lane=rng.randrange(2), uop_idx=0,
                       src0=rng.getrandbits(64), delay_cycles=delay),
        ]
        result = await standard_tx(
            env, sta, stds=stds,
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=data, id=dc_id)],
        )
        ev = result_events(result)
        exp_data = oracle_to_int_data(data, size, paddr, op == AMO_OPCODE_SC)
        actual_data = (ev["to_int_rf"][0]["data"]
                       if ev["to_int_rf"] else None)
        if op != AMO_OPCODE_SC:
            exp_shift.append({
                "case": label, "paddr_low3": paddr & 7, "data": exp_data,
            })
            act_shift.append({
                "case": label, "paddr_low3": paddr & 7, "data": actual_data,
            })
        exp_sext.append({
            "case": label, "writebacks": [exp_data],
        })
        act_sext.append({
            "case": label,
            "writebacks": [e["data"] for e in ev["to_int_rf"]],
        })
        exp_finish.append({
            "case": label, "to_rob_count": 1, "to_int_rf_count": 1,
            "to_rob_cycles": [finish_cycle],
            "to_int_cycles": [finish_cycle],
            "pdests": [pdest], "completed": True,
        })
        act_finish.append({
            "case": label,
            "to_rob_count": len(ev["to_rob"]),
            "to_int_rf_count": len(ev["to_int_rf"]),
            "to_rob_cycles": [e["cycle"] for e in ev["to_rob"]],
            "to_int_cycles": [e["cycle"] for e in ev["to_int_rf"]],
            "pdests": [e["pdest"] for e in ev["to_int_rf"]],
            "completed": ev["completed"],
        })
    run_checks(ut_check, [
        ("M-CACHE-RESP-SHIFT", exp_shift, act_shift),
        ("M-CACHE-RESP-SEXT", exp_sext, act_sext),
        ("M-CACHE-RESP-FINISH", exp_finish, act_finish),
    ])


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-LRSC-BASE")
async def test_random_lrsc_base(env, ut_check, request):
    """Random LR block_lr release timing and SC std arrival timing."""

    seed = _seed(request)
    rng = Random(seed)
    print(f"[random] seed={seed} test_random_lrsc_base")
    set_controls(env)
    exp_lr_cmd, act_lr_cmd = [], []
    exp_lr_data, act_lr_data = [], []
    exp_sc_req, act_sc_req = [], []
    exp_sc_data, act_sc_data = [], []

    for _ in range(6):
        size = rng.choice(ALL_SIZES)
        release = rng.randrange(5, 8)
        src0 = _addr_for(rng, size, 64)
        paddr = _addr_for(rng, size, 48)
        data = rng.getrandbits(128)
        dc_id = rng.randrange(2)
        rob = _rand_rob(rng)
        pdest = rng.randrange(256)
        label = (f"lr,size={size},release={release},src0={src0:#x},"
                 f"paddr={paddr:#x},data={data:#034x}")
        print(f"[random] {label}")
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(AMO_OPCODE_LR, size), src0=src0,
            rob_idx_flag=rob[0], rob_idx_value=rob[1],
            rob_idx_is_former=rob[2], pdest=pdest,
        )
        trace = Trace(env)
        trace.base["dcache_block_lr"] = 1
        total = release + 6
        for cycle in range(1, total + 1):
            upd = {}
            if cycle == 1:
                upd.update(sta.to_inputs())
            if cycle == 3:
                upd.update({
                    "dtlb_resp_valid": 1, "dtlb_resp_paddr": paddr,
                    "dtlb_resp_fullva": src0, "dtlb_resp_pbmt": 0,
                })
            if cycle == release:
                upd.update({"dcache_block_lr": 0, "dcache_req_ready": 0})
            elif cycle >= release + 1:
                upd.update({"dcache_block_lr": 0, "dcache_req_ready": 1})
            if cycle == release + 2:
                upd.update({"dcache_resp_valid": 1,
                            "dcache_resp_data": data,
                            "dcache_resp_id": dc_id})
            await trace.step(**upd)
        h = trace.harvest()
        valid_high = [
            o["dcache_req_valid"] for o in h["outputs"]
            if 5 <= o["cycle"] <= release
        ]
        exp_lr_cmd.append({
            "case": label,
            "valid_while_block_lr_high": [0] * (release - 4),
            "first_req_cycle": release + 1,
            "handshake_cycles": [release + 1],
            "cmd": oracle_cmd(AMO_OPCODE_LR, size),
            "completed": True,
        })
        act_lr_cmd.append({
            "case": label,
            "valid_while_block_lr_high": valid_high,
            "first_req_cycle": (h["dcache_obs"][0]["cycle"]
                                if h["dcache_obs"] else None),
            "handshake_cycles": [e["cycle"] for e in h["dcache_hs"]],
            "cmd": h["dcache_hs"][0]["cmd"] if h["dcache_hs"] else None,
            "completed": h["ready_by_cycle"][total] == 1,
        })
        exp_lr_data.append({
            "case": label, "pdest": pdest,
            "data": oracle_to_int_data(data, size, paddr, False),
            "to_rob_count": 1, "to_int_rf_count": 1,
            "to_int_rf_cycle": release + 4, "completed": True,
        })
        act_lr_data.append({
            "case": label,
            "pdest": h["to_int_rf"][0]["pdest"] if h["to_int_rf"] else None,
            "data": h["to_int_rf"][0]["data"] if h["to_int_rf"] else None,
            "to_rob_count": len(h["to_rob"]),
            "to_int_rf_count": len(h["to_int_rf"]),
            "to_int_rf_cycle": (h["to_int_rf"][0]["cycle"]
                                if h["to_int_rf"] else None),
            "completed": h["ready_by_cycle"][total] == 1,
        })

    for _ in range(6):
        size = rng.choice(ALL_SIZES)
        delay = rng.randrange(0, 4)
        src0 = _addr_for(rng, size, 64)
        paddr = _addr_for(rng, size, 48)
        data = rng.getrandbits(128)
        dc_id = rng.randrange(2)
        rob = _rand_rob(rng)
        pdest = rng.randrange(256)
        std_value = rng.getrandbits(64)
        label = (f"sc,size={size},delay={delay},src0={src0:#x},"
                 f"paddr={paddr:#x},data={data:#034x}")
        print(f"[random] {label}")
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(AMO_OPCODE_SC, size), src0=src0,
            rob_idx_flag=rob[0], rob_idx_value=rob[1],
            rob_idx_is_former=rob[2], pdest=pdest,
        )
        result = await standard_tx(
            env, sta,
            stds=[StdRequest(lane=rng.randrange(2), uop_idx=0,
                             src0=std_value, delay_cycles=delay)],
            dtlb=[dtlb_resp(paddr=paddr, fullva=src0)],
            dcache=[dcache_resp(data=data, id=dc_id)],
        )
        ev = result_events(result)
        std_cycle = 2 + delay
        first_req = max(5, std_cycle + 2)
        exp_sc_req.append({
            "case": label, "std_cycle": std_cycle,
            "first_req_cycle": first_req,
            "handshake_cycles": [first_req],
            "cmd": oracle_cmd(AMO_OPCODE_SC, size),
            "no_early_request": True, "completed": True,
        })
        act_sc_req.append({
            "case": label,
            "std_cycle": (ev["std_sent"][0]["cycle"]
                          if ev["std_sent"] else None),
            "first_req_cycle": (ev["dcache_obs"][0]["cycle"]
                                if ev["dcache_obs"] else None),
            "handshake_cycles": [e["cycle"] for e in ev["dcache_hs"]],
            "cmd": (ev["dcache_hs"][0]["cmd"]
                    if ev["dcache_hs"] else None),
            "no_early_request": (
                bool(ev["std_sent"]) and all(
                    e["cycle"] >= ev["std_sent"][0]["cycle"] + 2
                    for e in ev["dcache_obs"]
                )
            ),
            "completed": ev["completed"],
        })
        exp_sc_data.append({
            "case": label, "pdest": pdest, "data": data & MASK64,
            "to_rob_count": 1, "to_int_rf_count": 1,
            "to_int_rf_cycle": first_req + 3, "completed": True,
        })
        act_sc_data.append({
            "case": label,
            "pdest": ev["to_int_rf"][0]["pdest"] if ev["to_int_rf"] else None,
            "data": ev["to_int_rf"][0]["data"] if ev["to_int_rf"] else None,
            "to_rob_count": len(ev["to_rob"]),
            "to_int_rf_count": len(ev["to_int_rf"]),
            "to_int_rf_cycle": (ev["to_int_rf"][0]["cycle"]
                                if ev["to_int_rf"] else None),
            "completed": ev["completed"],
        })
    run_checks(ut_check, [
        ("M-LRSC-LR-CMD", exp_lr_cmd, act_lr_cmd),
        ("M-LRSC-LR-DATA", exp_lr_data, act_lr_data),
        ("M-LRSC-SC-REQ", exp_sc_req, act_sc_req),
        ("M-LRSC-SC-DATA", exp_sc_data, act_sc_data),
    ])


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-TRIGGER-MATCH-CMP")
async def test_random_trigger_match_cmp(env, ut_check, request):
    """Random 50-bit trigger comparisons, store/load gating and masks."""

    seed = _seed(request)
    rng = Random(seed)
    print(f"[random] seed={seed} test_random_trigger_match_cmp")
    exp_mt = {0: [], 2: [], 3: []}
    act_mt = {0: [], 2: [], 3: []}
    exp_ldst, act_ldst = [], []
    exp_mask, act_mask = [], []
    modes = ("baseline", "select", "debug", "disable")
    for i in range(12):
        match_type = rng.choice((0, 2, 3))
        base = rng.randrange(0x20000, (1 << 50) - 0x100000) & ~0x3
        delta = rng.randrange(1, 0x4000) * 4
        relation = rng.choice(("equal", "less", "greater", "far"))
        if relation == "equal":
            addr, tdata2 = base, base
        elif relation == "less":
            addr, tdata2 = base, base + delta
        elif relation == "greater":
            addr, tdata2 = base, base - delta
        else:
            addr, tdata2 = base, rng.getrandbits(50)
        op = rng.choice((AMO_OPCODE_LR, AMO_OPCODE_SC, AMO_OPCODE_ADD))
        store = rng.randrange(2)
        load = rng.randrange(2)
        mode = modes[i % len(modes)]
        select = 1 if mode == "select" else 0
        debug = 1 if mode == "debug" else 0
        enable = 0 if mode == "disable" else 1
        paddr = (addr + 0x20000) & MASK48
        data = rng.getrandbits(128)
        rob = _rand_rob(rng)
        pdest = rng.randrange(256)
        std_value = rng.getrandbits(64)
        label = (f"mt={match_type},rel={relation},op={op},store={store},"
                 f"load={load},mode={mode},addr={addr:#x},"
                 f"tdata2={tdata2:#x}")
        print(f"[random] {label}")
        set_controls(env)
        await program_trigger(
            env, 0, match_type=match_type, select=select, action=1,
            chain=0, store=store, load=load, tdata2=tdata2,
        )
        set_controls(
            env, trigger_enable_0=enable,
            trigger_enable_1=0, trigger_enable_2=0, trigger_enable_3=0,
            trigger_debug_mode=debug, trigger_can_raise_bp_exp=0,
        )
        await pulse_redirect(env)
        sta = StaRequest(
            fu_op_type=encode_fu_op_type(op, SIZE_W), src0=addr,
            rob_idx_flag=rob[0], rob_idx_value=rob[1],
            rob_idx_is_former=rob[2], pdest=pdest,
        )
        stds = [] if op == AMO_OPCODE_LR else [
            StdRequest(lane=0, uop_idx=0, src0=std_value, delay_cycles=0),
        ]
        result = await standard_tx(
            env, sta, stds=stds,
            dtlb=[dtlb_resp(paddr=paddr, fullva=addr)],
            dcache=[dcache_resp(data=data, id=0)],
        )
        ev = result_events(result)
        cfg0 = make_cfg(
            tdata2=tdata2, match_type=match_type, select=select,
            action=1, chain=0, store=store, load=load,
        )
        out = trigger_outcome(
            [cfg0, ZERO_CFG, ZERO_CFG, ZERO_CFG], [enable, 0, 0, 0],
            addr, op, debug_mode=debug, can_raise=0,
        )
        rob_ev = ev["to_rob"][0] if ev["to_rob"] else {}
        bp = out["breakpoint"]
        exp = {
            "case": label, "hit": int(out["hits"][0]),
            "trigger": out["trigger"], "breakPoint": bp,
            "dcache_hs_cycles": [] if bp else [5],
            "to_rob_cycles": [5 if bp else 8],
            "to_int_rf_cycles": [5 if bp else 8],
            "to_rob_count": 1, "to_int_rf_count": 1, "completed": True,
        }
        act = {
            "case": label,
            "hit": int(rob_ev.get("trigger") == 1),
            "trigger": rob_ev.get("trigger"),
            "breakPoint": rob_ev.get("exceptionVec_3"),
            "dcache_hs_cycles": [e["cycle"] for e in ev["dcache_hs"]],
            "to_rob_cycles": [e["cycle"] for e in ev["to_rob"]],
            "to_int_rf_cycles": [e["cycle"] for e in ev["to_int_rf"]],
            "to_rob_count": len(ev["to_rob"]),
            "to_int_rf_count": len(ev["to_int_rf"]),
            "completed": ev["completed"],
        }
        exp_mt[match_type].append(exp)
        act_mt[match_type].append(act)
        exp_ldst.append(exp)
        act_ldst.append(act)
        exp_mask.append(exp)
        act_mask.append(act)
    run_checks(ut_check, [
        ("M-TRIGGER-MATCH-MT0", exp_mt[0], act_mt[0]),
        ("M-TRIGGER-MATCH-MT2", exp_mt[2], act_mt[2]),
        ("M-TRIGGER-MATCH-MT3", exp_mt[3], act_mt[3]),
        ("M-TRIGGER-MATCH-LDST", exp_ldst, act_ldst),
        ("M-TRIGGER-MATCH-MASK", exp_mask, act_mask),
    ])


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("S-WB-FEEDBACK-VALID")
async def test_random_wb_feedback_valid(env, ut_check, request):
    """Random valid/reset sequences checked against the two-stage model."""

    seed = _seed(request)
    rng = Random(seed)
    print(f"[random] seed={seed} test_random_wb_feedback_valid")
    schedule = [(1, 0), (1, 0)]
    for cycle in range(3, 37):
        reset = 1 if rng.random() < 0.08 else 0
        if cycle == 20:
            reset = 1
        if cycle == 19:
            valid = 1
        elif reset:
            valid = 0
        else:
            valid = 1 if rng.random() < 0.55 else 0
        schedule.append((reset, valid))
    print(f"[random] schedule={schedule}")
    sta_fields = {
        "in_fuOpType": encode_fu_op_type(AMO_OPCODE_ADD, SIZE_W),
        "in_src0": 0x58040,
        "in_robIdx_flag": 1,
        "in_robIdx_value": 0x5A,
        "in_robIdx_isFormer": 0,
        "in_pdest": 0xBA,
    }
    trace = Trace(env)
    for reset, valid in schedule:
        upd = {"reset": reset, "in_valid": valid}
        if valid:
            upd.update(sta_fields)
        await trace.step(**upd)

    exp_cycles = []
    r1 = r2 = 0
    idle = True
    for cyc, (reset, valid) in enumerate(schedule, start=1):
        exp_fb = r2
        exp_ready = 1 if idle else 0
        exp_cycles.append({
            "cycle": cyc, "reset": reset, "in_valid": valid,
            "in_ready": exp_ready, "feedback_valid": exp_fb,
        })
        if reset:
            r1_next, r2_next, idle_next = 0, 0, True
        else:
            r1_next, r2_next = valid, r1
            idle_next = idle and not (valid == 1)
        r1, r2, idle = r1_next, r2_next, idle_next

    act_cycles = []
    for idx, rec in enumerate(trace.records, start=1):
        snap = rec.outputs
        inp = rec.inputs
        act_cycles.append({
            "cycle": idx,
            "reset": inp.get("reset", 0),
            "in_valid": inp.get("in_valid", 0),
            "in_ready": logic_int(snap["in_ready"], "in_ready"),
            "feedback_valid": logic_int(
                snap["feedback_slow_valid"], "feedback_slow_valid"),
        })
    run_checks(ut_check, [
        ("M-WB-FEEDBACK-DELAY", exp_cycles, act_cycles),
        ("M-WB-FEEDBACK-RESET", exp_cycles, act_cycles),
    ])
