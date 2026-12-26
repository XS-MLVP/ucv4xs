"""Independent trigger comparison, chaining and action model."""

from ut_project.env import AMO_OPCODE_LR, AMO_OPCODE_SC

MASK50 = (1 << 50) - 1


def trigger_cmp(fullva, tdata2, match_type):
    a = fullva & MASK50
    b = tdata2 & MASK50
    if match_type == 0:
        return a == b
    if match_type == 2:
        return a >= b
    if match_type == 3:
        return a < b
    return False


def make_cfg(*, tdata2=0, match_type=0, select=0, action=1, chain=0,
             store=1, load=1):
    return {
        "tdata2": tdata2,
        "match_type": match_type,
        "select": select,
        "action": action,
        "chain": chain,
        "store": store,
        "load": load,
    }


def trigger_hit(cfg, fullva, op, debug_mode, enable):
    is_lr = op == AMO_OPCODE_LR
    is_sc = op == AMO_OPCODE_SC
    cmp_ok = trigger_cmp(fullva, cfg["tdata2"], cfg["match_type"])
    common = (not cfg["select"]) and (not debug_mode) and cmp_ok and bool(enable)
    store_hit = common and (not is_lr) and bool(cfg["store"])
    load_hit = common and (not is_sc) and bool(cfg["load"])
    return bool(store_hit or load_hit)


def trigger_can_fire(configs, hits):
    n = len(configs)
    can = [False] * n
    for j in range(n):
        hit = bool(hits[j])
        if j == 0:
            can[j] = hit and not configs[j]["chain"]
        else:
            prev_chain = bool(configs[j - 1]["chain"])
            cur_chain = bool(configs[j]["chain"])
            prev_hit = bool(hits[j - 1])
            gate = (prev_chain and prev_hit) or (not prev_chain)
            chain_ok = (prev_chain and not cur_chain) or (not prev_chain)
            can[j] = gate and chain_ok and hit and not cur_chain
    return can


def trigger_outcome(configs, enables, fullva, op, debug_mode=0,
                    can_raise=0):
    hits = [
        trigger_hit(cfg, fullva, op, debug_mode, enables[j])
        for j, cfg in enumerate(configs)
    ]
    can = trigger_can_fire(configs, hits)
    if any(can[j] and configs[j]["action"] == 1 for j in range(len(configs))):
        action = 1
    elif (
        any(can[j] and configs[j]["action"] == 0 for j in range(len(configs)))
        and can_raise
    ):
        action = 0xA
    else:
        action = 0xF
    breakpoint = action in (0, 0xA, 1)
    return {
        "hits": [int(h) for h in hits],
        "can_fire": [int(c) for c in can],
        "trigger": action,
        "breakpoint": int(breakpoint),
    }


def trigger_outcome_split(hit_configs, action_configs, enables, fullva, op,
                          debug_mode=0, can_raise=0):
    """Two-phase model: hit/chain from response-cycle configs, action from s_pm cycle."""

    hits = [
        trigger_hit(cfg, fullva, op, debug_mode, enables[j])
        for j, cfg in enumerate(hit_configs)
    ]
    can = trigger_can_fire(hit_configs, hits)
    n = len(hit_configs)
    if any(can[j] and action_configs[j]["action"] == 1 for j in range(n)):
        action = 1
    elif (
        any(can[j] and action_configs[j]["action"] == 0 for j in range(n))
        and can_raise
    ):
        action = 0xA
    else:
        action = 0xF
    breakpoint = action in (0, 0xA, 1)
    return {
        "hits": [int(h) for h in hits],
        "can_fire": [int(c) for c in can],
        "trigger": action,
        "breakpoint": int(breakpoint),
    }
