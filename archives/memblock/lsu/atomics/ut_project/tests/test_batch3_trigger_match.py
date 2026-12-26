"""Batch 3 scenarios: trigger comparison/gating and chained action priority."""

import pytest

from ut_project.env import (
    AMO_OPCODE_ADD,
    AMO_OPCODE_LR,
    AMO_OPCODE_SC,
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
    program_trigger,
    pulse_redirect,
    result_events,
    run_checks,
    set_controls,
    standard_tx,
)
from ut_project.tests.trigger_model import (
    make_cfg,
    trigger_outcome,
)

ZERO_CFG = make_cfg(tdata2=0, match_type=0, select=0, action=5, chain=0,
                    store=0, load=0)


def _std_list(op, src0):
    if op == AMO_OPCODE_LR:
        return []
    return [StdRequest(lane=0, uop_idx=0,
                       src0=0x5A5A5A5A5A5A5A5A ^ src0, delay_cycles=0)]


def _make_data(seed):
    return (
        ((0x0F1E2D3C4B5A6978 ^ (seed * 0x0101010101010101)) << 64)
        | (0x8796A5B4C3D2E1F0 ^ (seed * 0x1111111111111111))
    ) & ((1 << 128) - 1)


async def _run_single(env, *, label, op, addr, tdata2, match_type=0,
                      select=0, action=1, store=1, load=1,
                      enable=1, debug=0, can_raise=0, seed=0):
    set_controls(env)
    await program_trigger(
        env, 0, match_type=match_type, select=select, action=action,
        chain=0, store=store, load=load, tdata2=tdata2,
    )
    set_controls(
        env,
        trigger_enable_0=enable,
        trigger_enable_1=0, trigger_enable_2=0, trigger_enable_3=0,
        trigger_debug_mode=debug,
        trigger_can_raise_bp_exp=can_raise,
    )
    await pulse_redirect(env)
    paddr = addr + 0x20000
    data = _make_data(seed)
    rob = (seed & 1, (0x20 + seed) & 0xFF, (seed >> 1) & 1)
    pdest = (0x40 + seed) & 0xFF
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(op, SIZE_W), src0=addr,
        rob_idx_flag=rob[0], rob_idx_value=rob[1],
        rob_idx_is_former=rob[2], pdest=pdest,
    )
    result = await standard_tx(
        env, sta, stds=_std_list(op, addr),
        dtlb=[dtlb_resp(paddr=paddr, fullva=addr)],
        dcache=[dcache_resp(data=data, id=0)],
    )
    ev = result_events(result)
    cfg0 = make_cfg(
        tdata2=tdata2, match_type=match_type, select=select,
        action=action, chain=0, store=store, load=load,
    )
    configs = [cfg0, ZERO_CFG, ZERO_CFG, ZERO_CFG]
    enables = [enable, 0, 0, 0]
    out = trigger_outcome(
        configs, enables, addr, op, debug_mode=debug,
        can_raise=can_raise,
    )
    rob_ev = ev["to_rob"][0] if ev["to_rob"] else {}
    bp = out["breakpoint"]
    exp = {
        "case": label,
        "hit": int(out["hits"][0]),
        "trigger": out["trigger"],
        "breakPoint": bp,
        "dcache_hs_cycles": [] if bp else [5],
        "to_rob_cycles": [5 if bp else 8],
        "to_int_rf_cycles": [5 if bp else 8],
        "to_rob_count": 1,
        "to_int_rf_count": 1,
        "completed": True,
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
    return exp, act, ev, paddr, data


async def _program_all(env, configs):
    set_controls(env)
    for j, cfg in enumerate(configs):
        await program_trigger(
            env, j,
            match_type=cfg["match_type"], select=cfg["select"],
            action=cfg["action"], chain=cfg["chain"],
            store=cfg["store"], load=cfg["load"], tdata2=cfg["tdata2"],
        )


async def _run_multi(env, *, label, configs, enables, can_raise,
                     op=AMO_OPCODE_ADD, addr=0x56040, seed=0):
    await _program_all(env, configs)
    set_controls(
        env,
        trigger_enable_0=enables[0],
        trigger_enable_1=enables[1],
        trigger_enable_2=enables[2],
        trigger_enable_3=enables[3],
        trigger_debug_mode=0,
        trigger_can_raise_bp_exp=can_raise,
    )
    await pulse_redirect(env)
    paddr = addr + 0x20000
    data = _make_data(seed)
    rob = (seed & 1, (0x30 + seed) & 0xFF, (seed >> 1) & 1)
    pdest = (0x60 + seed) & 0xFF
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(op, SIZE_W), src0=addr,
        rob_idx_flag=rob[0], rob_idx_value=rob[1],
        rob_idx_is_former=rob[2], pdest=pdest,
    )
    result = await standard_tx(
        env, sta, stds=_std_list(op, addr),
        dtlb=[dtlb_resp(paddr=paddr, fullva=addr)],
        dcache=[dcache_resp(data=data, id=0)],
    )
    ev = result_events(result)
    out = trigger_outcome(
        configs, enables, addr, op, debug_mode=0, can_raise=can_raise,
    )
    return ev, out, paddr, data


@pytest.mark.asyncio
@pytest.mark.scenario("S-TRIGGER-MATCH-CMP")
async def test_scenario_trigger_match_cmp(env, ut_check):
    """S-TRIGGER-MATCH-CMP (MT0, MT2, MT3, LDST, MASK)."""

    exp_mt0, act_mt0 = [], []
    exp_mt2, act_mt2 = [], []
    exp_mt3, act_mt3 = [], []
    exp_ldst, act_ldst = [], []
    exp_mask, act_mask = [], []
    seed = 0
    threshold = 0x54080
    offsets = (
        ("less", threshold - 0x10),
        ("equal", threshold),
        ("greater", threshold + 0x10),
        ("far", 0x60080),
    )
    for mt, exp_list, act_list in (
        (0, exp_mt0, act_mt0),
        (2, exp_mt2, act_mt2),
        (3, exp_mt3, act_mt3),
    ):
        for rel, addr in offsets:
            label = f"mt{mt}_{rel}"
            exp, act, _, _, _ = await _run_single(
                env, label=label, op=AMO_OPCODE_ADD, addr=addr,
                tdata2=threshold, match_type=mt, select=0, action=1,
                store=1, load=1, enable=1, debug=0, can_raise=0, seed=seed,
            )
            seed += 1
            exp_list.append(exp)
            act_list.append(act)

    for store, load in ((1, 0), (0, 1), (1, 1), (0, 0)):
        for op in (AMO_OPCODE_LR, AMO_OPCODE_SC, AMO_OPCODE_ADD):
            label = f"ldst_op={op},store={store},load={load}"
            exp, act, _, _, _ = await _run_single(
                env, label=label, op=op, addr=threshold,
                tdata2=threshold, match_type=0, select=0, action=1,
                store=store, load=load, enable=1, debug=0, can_raise=0,
                seed=seed,
            )
            seed += 1
            exp_ldst.append(exp)
            act_ldst.append(act)

    mask_conditions = (
        ("baseline", 0, 0, 1),
        ("select1", 1, 0, 1),
        ("debug1", 0, 1, 1),
        ("enable0", 0, 0, 0),
    )
    for op in (AMO_OPCODE_ADD, AMO_OPCODE_LR):
        for name, select, debug, enable in mask_conditions:
            label = f"mask_{name},op={op}"
            exp, act, _, _, _ = await _run_single(
                env, label=label, op=op, addr=threshold,
                tdata2=threshold, match_type=0, select=select, action=1,
                store=1, load=1, enable=enable, debug=debug, can_raise=0,
                seed=seed,
            )
            seed += 1
            exp_mask.append(exp)
            act_mask.append(act)
    run_checks(ut_check, [
        ("M-TRIGGER-MATCH-MT0", exp_mt0, act_mt0),
        ("M-TRIGGER-MATCH-MT2", exp_mt2, act_mt2),
        ("M-TRIGGER-MATCH-MT3", exp_mt3, act_mt3),
        ("M-TRIGGER-MATCH-LDST", exp_ldst, act_ldst),
        ("M-TRIGGER-MATCH-MASK", exp_mask, act_mask),
    ])


@pytest.mark.asyncio
@pytest.mark.scenario("S-TRIGGER-MATCH-ACT")
async def test_scenario_trigger_match_act(env, ut_check):
    """S-TRIGGER-MATCH-ACT (ACTION, CHAIN, BP, NOHIT)."""

    addr = 0x56040
    exp_action, act_action = [], []
    exp_chain, act_chain = [], []
    exp_bp, act_bp = [], []
    exp_nohit, act_nohit = [], []
    seed = 0

    def _mk_configs(chains, actions, tdata2=addr, store=1, load=1):
        return [
            make_cfg(
                tdata2=tdata2, match_type=0, select=0, action=actions[j],
                chain=chains[j], store=store, load=load,
            )
            for j in range(4)
        ]

    def _out_record(label, out):
        bp = out["breakpoint"]
        return {
            "case": label,
            "trigger": out["trigger"],
            "breakPoint": bp,
            "dcache_hs_count": 0 if bp else 1,
            "to_rob_count": 1,
            "to_int_rf_count": 1,
            "to_rob_cycle": 5 if bp else 8,
            "completed": True,
        }

    def _act_record(label, ev):
        rob = ev["to_rob"][0] if ev["to_rob"] else {}
        return {
            "case": label,
            "trigger": rob.get("trigger"),
            "breakPoint": rob.get("exceptionVec_3"),
            "dcache_hs_count": len(ev["dcache_hs"]),
            "to_rob_count": len(ev["to_rob"]),
            "to_int_rf_count": len(ev["to_int_rf"]),
            "to_rob_cycle": rob.get("cycle"),
            "completed": ev["completed"],
        }

    async def run_case(label, *, chains, actions, enables, can_raise,
                       target_cell, tdata2=addr, tx_addr=addr,
                       store=1, load=1, want_bp_record=True,
                       want_nohit_record=False):
        nonlocal seed
        configs = _mk_configs(
            chains, actions, tdata2=tdata2, store=store, load=load,
        )
        ev, out, paddr, data = await _run_multi(
            env, label=label, configs=configs, enables=enables,
            can_raise=can_raise, addr=tx_addr, seed=seed,
        )
        seed += 1
        exp_rec = _out_record(label, out)
        act_rec = _act_record(label, ev)
        target_cell[0].append(exp_rec)
        target_cell[1].append(act_rec)
        if want_bp_record and out["breakpoint"]:
            rob = ev["to_rob"][0] if ev["to_rob"] else {}
            other_exp = True
            other_act = all(
                rob.get(f"exceptionVec_{b}") == 0
                for b in EXCEPTION_BITS if b != 3
            )
            exp_bp.append({
                "case": label,
                "trigger": out["trigger"],
                "breakPoint": 1,
                "other_exception_bits_zero": other_exp,
                "dcache_hs_count": 0,
                "to_rob_count": 1,
                "to_int_rf_count": 1,
                "to_rob_cycle": 5,
                "completed": True,
            })
            act_bp.append({
                "case": label,
                "trigger": rob.get("trigger"),
                "breakPoint": rob.get("exceptionVec_3"),
                "other_exception_bits_zero": other_act,
                "dcache_hs_count": len(ev["dcache_hs"]),
                "to_rob_count": len(ev["to_rob"]),
                "to_int_rf_count": len(ev["to_int_rf"]),
                "to_rob_cycle": rob.get("cycle"),
                "completed": ev["completed"],
            })
        if want_nohit_record:
            exp_nohit.append({
                "case": label,
                "trigger": 0xF,
                "breakPoint": 0,
                "dcache_hs_cycles": [5],
                "to_rob_cycles": [8],
                "to_int_rf_cycles": [8],
                "to_rob_count": 1,
                "to_int_rf_count": 1,
                "writeback_data": oracle_to_int_data(
                    data, SIZE_W, paddr, False),
                "completed": True,
            })
            rob = ev["to_rob"][0] if ev["to_rob"] else {}
            act_nohit.append({
                "case": label,
                "trigger": rob.get("trigger"),
                "breakPoint": rob.get("exceptionVec_3"),
                "dcache_hs_cycles": [
                    e["cycle"] for e in ev["dcache_hs"]
                ],
                "to_rob_cycles": [e["cycle"] for e in ev["to_rob"]],
                "to_int_rf_cycles": [
                    e["cycle"] for e in ev["to_int_rf"]
                ],
                "to_rob_count": len(ev["to_rob"]),
                "to_int_rf_count": len(ev["to_int_rf"]),
                "writeback_data": (
                    ev["to_int_rf"][0]["data"] if ev["to_int_rf"] else None
                ),
                "completed": ev["completed"],
            })

    action_cases = [
        ("all_action1", (0, 0, 0, 0), (1, 1, 1, 1), (1, 1, 1, 1), 0),
        ("action0_raise", (0, 0, 0, 0), (0, 5, 5, 5), (1, 1, 1, 1), 1),
        ("action0_noraise", (0, 0, 0, 0), (0, 5, 5, 5), (1, 1, 1, 1), 0),
        ("priority_1_over_0", (0, 0, 0, 0), (1, 0, 5, 5), (1, 1, 1, 1), 1),
        ("priority_0_over_other", (0, 0, 0, 0), (2, 0, 5, 5), (1, 1, 1, 1), 1),
        ("action_other", (0, 0, 0, 0), (2, 3, 4, 5), (1, 1, 1, 1), 1),
        ("action0_disabled", (0, 0, 0, 0), (0, 5, 5, 5), (0, 1, 1, 1), 1),
        ("action0_two_groups", (0, 0, 0, 0), (0, 0, 0, 0), (1, 1, 0, 0), 1),
        ("action1_disabled_group1_0", (0, 0, 0, 0), (1, 0, 5, 5),
         (0, 1, 0, 0), 1),
        ("action1_group3", (0, 0, 0, 0), (5, 5, 5, 1), (1, 1, 1, 1), 0),
    ]
    for name, chains, actions, enables, can_raise in action_cases:
        await run_case(
            name, chains=chains, actions=actions, enables=enables,
            can_raise=can_raise, target_cell=(exp_action, act_action),
        )

    chain_cases = [
        ("chain0_0_target0_hit", (0, 0, 0, 0), (1, 5, 5, 5),
         (1, 0, 0, 0)),
        ("chain0_0_target0_disabled", (0, 0, 0, 0), (1, 5, 5, 5),
         (0, 1, 0, 0)),
        ("chain0_1_target0_chain_blocked", (1, 0, 0, 0), (1, 5, 5, 5),
         (1, 0, 0, 0)),
        ("chain0_1_target1_both_hit", (1, 0, 0, 0), (5, 1, 5, 5),
         (1, 1, 0, 0)),
        ("chain0_1_target1_no_hit0", (1, 0, 0, 0), (5, 1, 5, 5),
         (0, 1, 0, 0)),
        ("chain0_1_target1_no_hit1", (1, 0, 0, 0), (5, 1, 5, 5),
         (1, 0, 0, 0)),
        ("chain0_0_target1_hit1_only", (0, 0, 0, 0), (5, 1, 5, 5),
         (0, 1, 0, 0)),
        ("chain1_1_target2_both_hit", (0, 1, 0, 0), (5, 5, 1, 5),
         (0, 1, 1, 0)),
        ("chain1_1_target2_no_hit1", (0, 1, 0, 0), (5, 5, 1, 5),
         (0, 0, 1, 0)),
        ("chain1_0_target2_hit2_only", (0, 0, 0, 0), (5, 5, 1, 5),
         (0, 0, 1, 0)),
        ("chain2_1_target3_both_hit", (0, 0, 1, 0), (5, 5, 5, 1),
         (0, 0, 1, 1)),
        ("chain2_1_target3_no_hit2", (0, 0, 1, 0), (5, 5, 5, 1),
         (0, 0, 0, 1)),
        ("chain2_0_target3_hit3_only", (0, 0, 0, 0), (5, 5, 5, 1),
         (0, 0, 0, 1)),
        ("chain3_1_target3_chain_blocked", (0, 0, 0, 1), (5, 5, 5, 1),
         (0, 0, 0, 1)),
        ("chain_1_1_target2_hit1_hit2", (1, 1, 0, 0), (5, 5, 1, 5),
         (0, 1, 1, 0)),
        ("chain_0_0_target3_disabled", (0, 0, 0, 0), (5, 5, 5, 1),
         (1, 1, 1, 0)),
    ]
    for name, chains, actions, enables in chain_cases:
        await run_case(
            name, chains=chains, actions=actions, enables=enables,
            can_raise=0, target_cell=(exp_chain, act_chain),
        )

    # Explicit no-hit controls: disabled enables, address mismatch, and
    # store/load both disabled.
    await run_case(
        "nohit_all_enables_0", chains=(0, 0, 0, 0), actions=(1, 1, 1, 1),
        enables=(0, 0, 0, 0), can_raise=0,
        target_cell=(exp_chain, act_chain), want_bp_record=False,
        want_nohit_record=True,
    )
    await run_case(
        "nohit_address_mismatch", chains=(0, 0, 0, 0),
        actions=(1, 1, 1, 1), enables=(1, 1, 1, 1), can_raise=0,
        target_cell=(exp_chain, act_chain), tdata2=addr + 0x40,
        tx_addr=addr, want_bp_record=False, want_nohit_record=True,
    )
    await run_case(
        "nohit_store_load_disabled", chains=(0, 0, 0, 0),
        actions=(1, 1, 1, 1), enables=(1, 1, 1, 1), can_raise=0,
        target_cell=(exp_chain, act_chain), store=0, load=0,
        want_bp_record=False, want_nohit_record=True,
    )
    run_checks(ut_check, [
        ("M-TRIGGER-MATCH-ACTION", exp_action, act_action),
        ("M-TRIGGER-MATCH-CHAIN", exp_chain, act_chain),
        ("M-TRIGGER-MATCH-BP", exp_bp, act_bp),
        ("M-TRIGGER-MATCH-NOHIT", exp_nohit, act_nohit),
    ])
