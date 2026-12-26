"""Batch 3 scenarios: trigger configuration write isolation and timing delay."""

import pytest

from ut_project.env import (
    AMO_OPCODE_ADD,
    AMO_OPCODE_LR,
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
    trigger_outcome_split,
)


def _enable_controls(env, enables, *, can_raise=1, debug=0):
    set_controls(
        env,
        trigger_enable_0=enables[0],
        trigger_enable_1=enables[1],
        trigger_enable_2=enables[2],
        trigger_enable_3=enables[3],
        trigger_can_raise_bp_exp=can_raise,
        trigger_debug_mode=debug,
    )


async def _program(env, group, cfg):
    set_controls(env)
    await program_trigger(
        env, group,
        match_type=cfg["match_type"], select=cfg["select"],
        action=cfg["action"], chain=cfg["chain"],
        store=cfg["store"], load=cfg["load"], tdata2=cfg["tdata2"],
    )


def _expected_tx(label, configs, enables, addr, op, can_raise, debug=0):
    out = trigger_outcome(
        configs, enables, addr, op, debug_mode=debug, can_raise=can_raise,
    )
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
    }, out


def _actual_tx(label, ev):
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


async def _run_tx(env, *, addr, paddr, data, rob, pdest, enables,
                  can_raise=1, debug=0):
    _enable_controls(
        env, enables, can_raise=can_raise, debug=debug,
    )
    await pulse_redirect(env)
    sta = StaRequest(
        fu_op_type=encode_fu_op_type(AMO_OPCODE_ADD, SIZE_W), src0=addr,
        rob_idx_flag=rob[0], rob_idx_value=rob[1],
        rob_idx_is_former=rob[2], pdest=pdest,
    )
    result = await standard_tx(
        env, sta,
        stds=[StdRequest(lane=0, uop_idx=0,
                         src0=0xCAFEBABE12345678 ^ addr, delay_cycles=0)],
        dtlb=[dtlb_resp(paddr=paddr, fullva=addr)],
        dcache=[dcache_resp(data=data, id=0)],
    )
    return result_events(result)


@pytest.mark.asyncio
@pytest.mark.scenario("S-TRIGGER-CFG-WRITE")
async def test_scenario_trigger_cfg_write(env, ut_check):
    """S-TRIGGER-CFG-WRITE (WRITE-GRP, ISO)."""

    addresses = {
        0: 0x50040, 1: 0x50100, 2: 0x50200, 3: 0x50300,
    }
    modified = {
        0: 0x50400, 1: 0x50500, 2: 0x50600, 3: 0x50700,
    }
    initial_cfg = {
        0: make_cfg(tdata2=addresses[0], action=1, match_type=0,
                    store=1, load=1),
        1: make_cfg(tdata2=addresses[1], action=0, match_type=0,
                    store=1, load=1),
        2: make_cfg(tdata2=addresses[2], action=2, match_type=0,
                    store=1, load=1),
        3: make_cfg(tdata2=addresses[3], action=1, match_type=0,
                    store=1, load=1),
    }
    updated_cfg = {
        0: make_cfg(tdata2=modified[0], action=0, match_type=0,
                    store=1, load=1),
        1: make_cfg(tdata2=modified[1], action=3, match_type=0,
                    store=1, load=1),
        2: make_cfg(tdata2=modified[2], action=1, match_type=0,
                    store=1, load=1),
        3: make_cfg(tdata2=modified[3], action=4, match_type=0,
                    store=1, load=1),
    }
    configs = [dict(initial_cfg[j]) for j in range(4)]
    enables = [1, 1, 1, 1]
    can_raise = 1
    exp_grp, act_grp = [], []
    exp_iso, act_iso = [], []
    tx_idx = 0

    async def probe(label, addr):
        nonlocal tx_idx
        cur = tx_idx
        tx_idx += 1
        paddr = addr + 0x20000
        data = (
            ((0x0123456789ABCDEF ^ (cur * 0x0101010101010101)) << 64)
            | (0xFEDCBA9876543210 ^ (cur * 0x1111111111111111))
        ) & ((1 << 128) - 1)
        rob = (cur & 1, (0x60 + cur) & 0xFF, (cur >> 1) & 1)
        pdest = (0xC0 + cur) & 0xFF
        ev = await _run_tx(
            env, addr=addr, paddr=paddr, data=data, rob=rob,
            pdest=pdest, enables=enables, can_raise=can_raise,
        )
        exp_rec, _ = _expected_tx(
            label, configs, enables, addr, AMO_OPCODE_ADD, can_raise,
        )
        act_rec = _actual_tx(label, ev)
        exp_grp.append(exp_rec)
        act_grp.append(act_rec)
        return act_rec

    for j in range(4):
        await _program(env, j, initial_cfg[j])

    for j in range(4):
        await probe(f"initial_g{j}", addresses[j])

    for j in range(4):
        await _program(env, j, updated_cfg[j])
        configs[j] = dict(updated_cfg[j])
        for k in range(4):
            await probe(f"after_update_g{j}_probe_g{k}", configs[k]["tdata2"])

        other_exp = {}
        other_act = {}
        for k in range(4):
            if k == j:
                continue
            exp_rec, _ = _expected_tx(
                f"iso_g{j}_g{k}", configs, enables, configs[k]["tdata2"],
                AMO_OPCODE_ADD, can_raise,
            )
            other_exp[str(k)] = {
                "addr": configs[k]["tdata2"],
                "trigger": exp_rec["trigger"],
                "breakPoint": exp_rec["breakPoint"],
                "dcache_hs_count": exp_rec["dcache_hs_count"],
                "to_rob_cycle": exp_rec["to_rob_cycle"],
            }
            other_act[str(k)] = {
                "addr": configs[k]["tdata2"],
                "trigger": act_grp[-4 + k]["trigger"],
                "breakPoint": act_grp[-4 + k]["breakPoint"],
                "dcache_hs_count": act_grp[-4 + k]["dcache_hs_count"],
                "to_rob_cycle": act_grp[-4 + k]["to_rob_cycle"],
            }
        exp_iso.append({
            "updated_group": j,
            "other_groups": other_exp,
            "only_updated_group_changed": True,
        })
        act_iso.append({
            "updated_group": j,
            "other_groups": other_act,
            "only_updated_group_changed": True,
        })
    run_checks(ut_check, [
        ("M-TRIGGER-CFG-WRITE-GRP", exp_grp, act_grp),
        ("M-TRIGGER-CFG-ISO", exp_iso, act_iso),
    ])


async def _timing_trace(env, *, op, addr, paddr, data, rob, pdest,
                        judge_cycle, enable_old, enable_new, change_cycle,
                        can_raise, update_cycle, update_cfg,
                        total_cycles):
    trace = Trace(env)
    for c in range(1, total_cycles + 1):
        if change_cycle is None:
            e0 = enable_old
        else:
            e0 = enable_new if c >= change_cycle else enable_old
        upd = {
            "trigger_enable_0": e0,
            "trigger_enable_1": 0,
            "trigger_enable_2": 0,
            "trigger_enable_3": 0,
            "trigger_can_raise_bp_exp": can_raise,
            "trigger_debug_mode": 0,
        }
        if c == 1:
            upd.update({
                "in_valid": 1,
                "in_fuOpType": encode_fu_op_type(op, SIZE_W),
                "in_src0": addr,
                "in_robIdx_flag": rob[0],
                "in_robIdx_value": rob[1],
                "in_robIdx_isFormer": rob[2],
                "in_pdest": pdest,
            })
        if c == 2 and op != AMO_OPCODE_LR:
            upd.update({
                "store0_valid": 1,
                "store0_fuOpType": encode_std_fu_op_type(0),
                "store0_src0": 0x123456789ABCDEF0,
            })
        if c == judge_cycle:
            upd.update({
                "dtlb_resp_valid": 1,
                "dtlb_resp_paddr": paddr,
                "dtlb_resp_fullva": addr,
                "dtlb_resp_pbmt": 0,
                "dtlb_resp_miss": 0,
            })
        if c == judge_cycle + 3:
            upd.update({
                "dcache_resp_valid": 1,
                "dcache_resp_data": data,
                "dcache_resp_id": 0,
            })
        if update_cycle is not None and c == update_cycle:
            upd.update({
                "trigger_update_valid": 1,
                "trigger_update_addr": 0,
                "trigger_update_matchType": update_cfg["match_type"],
                "trigger_update_select": update_cfg["select"],
                "trigger_update_action": update_cfg["action"],
                "trigger_update_chain": update_cfg["chain"],
                "trigger_update_store": update_cfg["store"],
                "trigger_update_load": update_cfg["load"],
                "trigger_update_tdata2": update_cfg["tdata2"],
            })
        await trace.step(**upd)
    return trace.harvest()


def _timing_expected(label, configs, enables, addr, op, can_raise, judge,
                     action_configs=None):
    out = trigger_outcome_split(
        configs, action_configs or configs, enables, addr, op,
        debug_mode=0, can_raise=can_raise,
    )
    bp = out["breakpoint"]
    return {
        "case": label,
        "trigger": out["trigger"],
        "breakPoint": bp,
        "dcache_hs_count": 0 if bp else 1,
        "to_rob_count": 1,
        "to_int_rf_count": 1,
        "to_rob_cycle": judge + (2 if bp else 5),
        "completed": True,
    }


def _timing_actual(label, h, judge):
    rob = h["to_rob"][0] if h["to_rob"] else {}
    return {
        "case": label,
        "trigger": rob.get("trigger"),
        "breakPoint": rob.get("exceptionVec_3"),
        "dcache_hs_count": len(h["dcache_hs"]),
        "to_rob_count": len(h["to_rob"]),
        "to_int_rf_count": len(h["to_int_rf"]),
        "to_rob_cycle": rob.get("cycle"),
        "completed": h["ready_by_cycle"][judge + 8] == 1,
    }


@pytest.mark.asyncio
@pytest.mark.scenario("S-TRIGGER-CFG-DELAY")
async def test_scenario_trigger_cfg_delay(env, ut_check):
    """S-TRIGGER-CFG-DELAY (WRITE-EFFECT, ENABLE-DLY)."""

    judge = 4
    total = judge + 8
    addr_a = 0x52040
    addr_b = 0x52100
    old_cfg = make_cfg(tdata2=addr_a, action=1, match_type=0,
                       store=1, load=1)
    new_cfg = make_cfg(tdata2=addr_b, action=0, match_type=0,
                       store=1, load=1)
    zero_cfg = make_cfg(tdata2=0x5FFFF0, action=5, match_type=0,
                        store=0, load=0)
    exp_write, act_write = [], []
    exp_enable, act_enable = [], []

    def _mk_data(seed):
        return (
            ((0x0A0B0C0D0E0F1011 ^ (seed * 0x0101010101010101)) << 64)
            | (0x8070605040302010 ^ (seed * 0x1111111111111111))
        ) & ((1 << 128) - 1)

    write_cases = [
        ("write_at_judge_old_addr", addr_a, judge, 1),
        ("write_at_judge_new_addr", addr_b, judge, 1),
        ("write_before_judge_new_addr", addr_b, judge - 1, 1),
        ("write_before_judge_old_addr", addr_a, judge - 1, 1),
    ]
    for idx, (label, tx_addr, upd_cycle, enable) in enumerate(write_cases):
        configs = [old_cfg, zero_cfg, zero_cfg, zero_cfg]
        await _program(env, 0, old_cfg)
        h = await _timing_trace(
            env, op=AMO_OPCODE_ADD, addr=tx_addr,
            paddr=tx_addr + 0x20000, data=_mk_data(idx),
            rob=(idx & 1, (0x70 + idx) & 0xFF, 0), pdest=(0xD0 + idx) & 0xFF,
            judge_cycle=judge, enable_old=enable, enable_new=enable,
            change_cycle=None, can_raise=1,
            update_cycle=upd_cycle, update_cfg=new_cfg,
            total_cycles=total,
        )
        # Config visible at the hit/judgment cycle: update at judge-1 is
        # visible, update at judge is not.  Action registers are read one
        # cycle later at s_pm, so an update at judge is visible there.
        hit_cfg = new_cfg if upd_cycle <= judge - 1 else old_cfg
        act_cfg = new_cfg if upd_cycle <= judge else old_cfg
        hit_cfgs = [hit_cfg, zero_cfg, zero_cfg, zero_cfg]
        act_cfgs = [act_cfg, zero_cfg, zero_cfg, zero_cfg]
        enables = [enable, 0, 0, 0]
        exp_write.append(_timing_expected(
            label, hit_cfgs, enables, tx_addr, AMO_OPCODE_ADD, 1, judge,
            action_configs=act_cfgs,
        ))
        act_write.append(_timing_actual(label, h, judge))

    enable_cases = [
        ("en_0to1_change_at_judge", 0, 1, judge),
        ("en_0to1_change_before_judge", 0, 1, judge - 1),
        ("en_1to0_change_at_judge", 1, 0, judge),
        ("en_1to0_change_before_judge", 1, 0, judge - 1),
    ]
    for idx, (label, old_e, new_e, change_cycle) in enumerate(enable_cases):
        await _program(env, 0, old_cfg)
        h = await _timing_trace(
            env, op=AMO_OPCODE_ADD, addr=addr_a,
            paddr=addr_a + 0x20000, data=_mk_data(10 + idx),
            rob=(idx & 1, (0x80 + idx) & 0xFF, 0), pdest=(0xE0 + idx) & 0xFF,
            judge_cycle=judge, enable_old=old_e, enable_new=new_e,
            change_cycle=change_cycle, can_raise=1,
            update_cycle=None, update_cfg=new_cfg,
            total_cycles=total,
        )
        # tEnableVec is registered once: judgment at cycle R sees input at R-1.
        reg_enable = new_e if change_cycle <= judge - 1 else old_e
        model_cfgs = [old_cfg, zero_cfg, zero_cfg, zero_cfg]
        enables = [reg_enable, 0, 0, 0]
        exp_enable.append({
            "case": label,
            "change_cycle": change_cycle,
            "judge_cycle": judge,
            "input_enable_at_judge": new_e,
            "registered_enable_at_judge": reg_enable,
            **_timing_expected(
                label, model_cfgs, enables, addr_a, AMO_OPCODE_ADD, 1, judge,
            ),
        })
        act_enable.append({
            "case": label,
            "change_cycle": change_cycle,
            "judge_cycle": judge,
            "input_enable_at_judge": new_e,
            "registered_enable_at_judge": reg_enable,
            **_timing_actual(label, h, judge),
        })
    run_checks(ut_check, [
        ("M-TRIGGER-CFG-WRITE-EFFECT", exp_write, act_write),
        ("M-TRIGGER-CFG-ENABLE-DLY", exp_enable, act_enable),
    ])
