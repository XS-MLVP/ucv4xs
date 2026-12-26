"""Observation classifiers derived from actual LoadUnitS2 port snapshots.

These helpers compute coverage field categories from observed inputs/outputs.
They are not expected-value checkers: correctness stays with the independent
model/checker used by the environment stage.
"""

from __future__ import annotations

_OUT_EXCEPTION_BITS = (3, 4, 5, 6, 7, 13, 15, 19, 21, 23)
_OUT_CAUSE_BITS = (0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11)


def exc_any(exc: dict) -> int:
    return int(any(int(value) for value in exc.values()))


def kill_model(inp: dict, redirect: dict) -> int:
    same_flag = int(inp["rob"]["flag"]) == int(redirect["flag"])
    same_value = int(inp["rob"]["value"]) == int(redirect["value"])
    same_entry = same_flag and same_value
    older = int(bool(inp["rob"]["flag"]) ^ bool(redirect["flag"]) ^ (int(inp["rob"]["value"]) > int(redirect["value"])))
    level_term = int(bool(redirect["level"]) and same_entry and int(inp["rob"]["isFormer"]) == int(redirect["isFormer"]))
    former_term = int(same_entry and not int(inp["rob"]["isFormer"]) and bool(redirect["isFormer"]))
    return int(bool(redirect["valid"]) and bool(level_term or older or former_term))


def class_model(inp: dict, pmp_mmio: int) -> tuple:
    tlb_hit = (int(inp["tlb"]) >> 1) & 1
    fault = bool(int(inp["exc"]["5"]) or int(inp["exc"]["13"]) or int(inp["exc"]["21"]))
    mmio_base = int(bool(tlb_hit) and not fault)
    is_nc = int(mmio_base and int(inp["pbmt"]) == 1)
    is_mmio = int(mmio_base and (int(inp["pbmt"]) == 2 or (int(inp["pbmt"]) == 0 and bool(pmp_mmio))))
    is_uncache = int(is_nc or is_mmio)
    return is_nc, is_mmio, is_uncache, mmio_base


def pmp_hlvx_code(inp: dict) -> int:
    fu = int(inp["fuOpType"])
    return int(((fu >> 5) & 0x3) == 0x3 and (fu & 1) == 0)


def pmp_unaccessable(inp: dict, pmp: dict) -> int:
    hit = (int(inp["tlb"]) >> 1) & 1
    hlvx = pmp_hlvx_code(inp)
    term = int(bool(pmp["ld"]) or (bool(pmp["instr"]) and bool(hlvx)))
    return int(bool(hit) and term)


def forward_model(inp: dict, fwd: dict) -> dict:
    mask = int(inp["mask"])
    sq_mask = int(fwd["sq"]["forwardMask"])
    sb_mask = int(fwd["sbuffer"]["forwardMask"])
    unc_mask = int(fwd["uncache"]["forwardMask"])
    mshr_mask = int(fwd["mshr"]["forwardMask"])
    sq_data_invalid = int(bool(fwd["sq"]["valid"]) and bool(fwd["sq"]["dataInvalid_valid"]))
    store_covers = int((((~(sq_mask | sb_mask | unc_mask)) & mask) == 0) and not bool(sq_data_invalid))
    mshr_covers = int(((~mshr_mask) & mask) == 0)
    tld_covers = int(bool(fwd["tld"]["valid"]))
    full = int(bool(store_covers or mshr_covers or tld_covers))
    return {
        "full": full,
        "store_covers": store_covers,
        "mshr_covers": mshr_covers,
        "tld_covers": tld_covers,
        "sq_data_invalid": sq_data_invalid,
        "mask": mask,
    }


def nuke_match(req: dict, inp: dict) -> int:
    if not int(req["valid"]):
        return 0
    if int(req["matchType"]) == 2:
        addr_match = (int(req["paddr"]) >> 6) == (int(inp["paddr"]) >> 6)
    else:
        addr_match = (int(req["paddr"]) >> 4) == (int(inp["paddr"]) >> 4)
    ir = inp["rob"]
    qr = req["rob"]
    same = int(ir["flag"]) == int(qr["flag"]) and int(ir["value"]) == int(qr["value"])
    older = int(bool(ir["flag"]) ^ bool(qr["flag"]) ^ (int(ir["value"]) > int(qr["value"])))
    former_term = int(same and not int(ir["isFormer"]) and bool(qr["isFormer"]))
    age_ok = bool(older or former_term)
    mask_overlap = bool(int(req["mask"]) & int(inp["mask"]))
    return int(bool(addr_match) and age_ok and mask_overlap)


def age_case(in_rob: dict, req_rob: dict) -> str:
    same = int(in_rob["flag"]) == int(req_rob["flag"]) and int(in_rob["value"]) == int(req_rob["value"])
    if same:
        if not int(in_rob["isFormer"]) and int(req_rob["isFormer"]):
            return "same_idx_isformer_older"
        if int(in_rob["isFormer"]) and not int(req_rob["isFormer"]):
            return "same_idx_reverse_not_older"
        return "same_idx_same_former"
    flag_xor = int(bool(in_rob["flag"]) ^ bool(req_rob["flag"]))
    value_gt = int(in_rob["value"]) > int(req_rob["value"])
    older = bool(flag_xor ^ value_gt)
    vals = (int(in_rob["value"]), int(req_rob["value"]))
    if vals in ((7, 0), (0, 7)) and flag_xor:
        return "wrap_value_boundary_older" if older else "wrap_value_boundary_not_older"
    return "flag_value_older" if older else "flag_value_not_older"


def is_hw_prefetch(inp: dict) -> int:
    return int(bool((int(inp["instrType"]) >> 2) & 1) and not bool((int(inp["pftType"]) >> 1) & 1))


def perf_events(snap: dict) -> tuple:
    inp = snap["in"]
    out = snap["out"]
    kill = kill_model(inp, snap["redirect"])
    hw = is_hw_prefetch(inp)
    cause6 = bool(out["cause"][6])
    ev0 = int(bool(inp["valid"]))
    ev1 = int(bool(inp["valid"]) and not kill and cause6)
    ev2 = int(bool(inp["valid"]) and bool(hw))
    ev3 = int(bool(inp["valid"]) and bool(hw) and not kill and cause6)
    return ev0, ev1, ev2, ev3


def exception_model(inp: dict, fwd: dict, pmp: dict) -> int:
    """Input-derived exception summary for one request (matches the port-level OR)."""
    is_nc, is_mmio, is_uncache, _ = class_model(inp, pmp["mmio"])
    pmp_un = pmp_unaccessable(inp, pmp)
    instr = int(inp["instrType"])
    af = bool(
        int(inp["exc"]["5"]) or pmp_un
        or (((instr >> 1) & 1) and is_uncache)
        or (not int(inp["align"]) and is_mmio)
        or (int(fwd["mshr"]["valid"]) and int(fwd["mshr"]["denied"]))
        or (int(fwd["tld"]["valid"]) and int(fwd["tld"]["denied"]))
        or (int(fwd["bypass"]["valid"]) and int(fwd["bypass"]["nderr"]))
    )
    am = bool(
        not int(inp["align"]) and (instr & 1) and is_nc and not pmp_un
    )
    hwe = bool(
        int(inp["exc"]["19"])
        or (int(fwd["mshr"]["valid"]) and int(fwd["mshr"]["corrupt"])
            and not int(fwd["mshr"]["denied"]))
        or (int(fwd["tld"]["valid"]) and int(fwd["tld"]["corrupt"])
            and not int(fwd["tld"]["denied"]))
        or (int(fwd["bypass"]["valid"]) and int(fwd["bypass"]["derr"]))
    )
    return int(bool(exc_any(inp["exc"]) or af or am or hwe))


def perf_events_input(inp: dict, redirect: dict, pmp: dict, fwd: dict, dcache: dict) -> tuple:
    """Compute the four two-stage perf event pulses from one request's inputs only."""
    kill = kill_model(inp, redirect)
    _is_nc, _is_mmio, is_uncache, _ = class_model(inp, pmp["mmio"])
    fm = forward_model(inp, fwd)
    exc = exception_model(inp, fwd, pmp)
    it2 = (int(inp["instrType"]) >> 2) & 1
    uncache_replay = int(bool(inp["uncacheReplay"]))
    nc_replay = int(bool(inp["ncReplay"]))
    is_mmio_replay = int(bool(uncache_replay) and not bool(nc_replay))
    trouble_maker = int(not it2 and not (exc or is_mmio_replay))
    need_dcache = int(not fm["full"] and not is_uncache and not uncache_replay)
    cause6 = int(bool(trouble_maker) and bool(need_dcache) and bool(int(dcache["miss"])))
    hw = is_hw_prefetch(inp)
    valid = int(bool(inp["valid"]))
    return (
        valid,
        int(bool(valid and not kill and cause6)),
        int(bool(valid and hw)),
        int(bool(valid and hw and not kill and cause6)),
    )


def payload_signature(out: dict) -> tuple:
    return (
        out["rob"]["flag"], out["rob"]["value"], out["rob"]["isFormer"],
        out["lqIdx"]["flag"], out["lqIdx"]["value"],
        out["sqIdx"]["first_flag"], out["sqIdx"]["second_flag"], out["sqIdx"]["value"],
        out["paddr"], out["vaddr"], out["fullva"], out["mask"], out["size"],
        out["entrance"], out["instrType"], out["pftType"], out["trigger"], out["replayQueueIdx"],
        out["pmp_mmio"], out["nc"], out["mmio"], out["mshrId"], out["tlbId"], out["tlbFull"],
        out["handledByMSHR"], out["dataInvalidSqIdx"], out["addrInvalidSqIdx"],
        tuple(out["exc"][str(i)] for i in _OUT_EXCEPTION_BITS),
        tuple(out["cause"][i] for i in _OUT_CAUSE_BITS),
        out["causeOrR"], out["troubleMaker"], out["shouldFastReplay"], out["shouldWakeup"],
        out["shouldWriteback"], out["matchInvalid"], out["uncacheReplay"], out["ncReplay"],
        out["specialModeReplay"], out["rrBankConflictFastReplay"],
        out["rrBankConflictFastReplayGrant"],
    )


def payload_nonzero(out: dict) -> int:
    fields = (
        out["rob"]["value"], out["lqIdx"]["value"], out["sqIdx"]["value"],
        out["paddr"], out["vaddr"], out["fullva"], out["mask"], out["size"],
        out["entrance"], out["instrType"], out["pftType"], out["trigger"],
        out["replayQueueIdx"], out["mshrId"], out["tlbId"], out["dataInvalidSqIdx"],
        out["addrInvalidSqIdx"], out["nc"], out["mmio"], out["pmp_mmio"],
        out["causeOrR"], out["troubleMaker"], out["shouldWakeup"], out["shouldWriteback"],
        out["matchInvalid"],
    )
    return int(any(int(value) for value in fields) or exc_any(out["exc"]) or any(out["cause"].values()))
