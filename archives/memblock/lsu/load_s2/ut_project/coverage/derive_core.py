"""Cycle-pair coverage field derivation for pipeline, payload, reset, forward, class and exception groups.

Sampling convention (matches env/monitor.py and model.py):
* snapshot t carries request_t inputs and its combinational outputs;
* registered pipeOut outputs in snapshot t are the result of request_{t-1};
* therefore every point is classified for the *resolved* request prev1 using
  prev1 inputs/combinational outputs together with curr registered outputs.
"""

from __future__ import annotations

from .model import (
    class_model,
    exc_any,
    exception_model,
    forward_model,
    is_hw_prefetch,
    kill_model,
    payload_nonzero,
    payload_signature,
    pmp_hlvx_code,
    pmp_unaccessable,
)

NA = "not_applicable"


def _sentinel_core(reset_fields=None) -> dict:
    fields = {
        "G-PIPE": {
            "advance_case": NA,
            "advance_exception_case": NA,
            "kill_case": NA,
            "kill_dcache_kill": NA,
            "hwpref_case": NA,
        },
        "G-PAYLOAD": {
            "payload_load_case": NA,
            "payload_out_exception_nonzero": -1,
            "payload_out_cause_nonzero": -1,
            "payload_out_addr_nonzero": -1,
            "payload_out_mask_nonzero": -1,
            "payload_out_identity_nonzero": -1,
            "payload_out_sideband_nonzero": -1,
            "payload_out_control_nonzero": -1,
            "payload_hold_case": NA,
            "payload_idle_valid": NA,
            "payload_kill_case": NA,
            "payload_kill_valid": NA,
        },
        "G-RESET": {
            "reset_valid_case": NA,
            "reset_payload_case": NA,
        },
        "G-FWD": {
            "fwd_full_forward": -1,
            "fwd_need_dcache": -1,
            "fwd_mask_class": NA,
            "fwd_cover_terms": -1,
            "fwd_store_union": -1,
            "fwd_mshr_cover": -1,
            "fwd_tld_cover": -1,
            "fwd_cover_origin": NA,
            "fwd_sqinvalid_case": NA,
        },
        "G-CLASS": {
            "class_outcome": NA,
            "class_fault_block": NA,
            "class_pbmt": -1,
            "class_pmp_mmio": -1,
            "class_observed_bits": -1,
            "class_replay_combo": -1,
            "class_replay_out_combo": -1,
            "class_cause0_observed": -1,
        },
        "G-EXC": {
            "af_source_case": NA,
            "af_observed": -1,
            "pmp_access_case": NA,
            "am_block_case": NA,
            "am_observed": -1,
            "hwe_source_case": NA,
            "hwe_observed": -1,
        },
    }
    if reset_fields:
        fields["G-RESET"].update(reset_fields)
    return fields


def derive_core(history: tuple, curr: dict) -> dict:
    prev1 = history[-1] if len(history) >= 1 else None
    prev2 = history[-2] if len(history) >= 2 else None
    out = curr["out"]
    result = _sentinel_core()

    # G-RESET is observable at the assertion/release boundary even on the first
    # sampled cycle, so it is classified from curr reset and registered payload.
    if int(curr["reset"]):
        result["G-RESET"]["reset_valid_case"] = (
            "reset_asserted_valid_high" if out["valid"] else "reset_asserted_valid_low"
        )
        result["G-RESET"]["reset_payload_case"] = (
            "reset_payload_nonzero" if payload_nonzero(out) else "reset_payload_zero"
        )
    elif prev1 is not None and int(prev1["reset"]):
        result["G-RESET"]["reset_valid_case"] = (
            "reset_released_first_valid" if int(curr["in"]["valid"]) else "reset_released_idle"
        )
        result["G-RESET"]["reset_payload_case"] = (
            "post_reset_first_payload_nonzero" if payload_nonzero(out) else "post_reset_first_payload_zero"
        )
    elif prev1 is not None:
        result["G-RESET"]["reset_valid_case"] = "running"
        result["G-RESET"]["reset_payload_case"] = "not_reset"

    if prev1 is None or int(curr["reset"]):
        return result

    inp = prev1["in"]
    redirect = prev1["redirect"]
    pmp = prev1["pmp"]
    fwd = prev1["forward"]
    comb = prev1["comb"]
    out = curr["out"]
    out_valid = int(out["valid"])

    kill = kill_model(inp, redirect)
    it2 = (int(inp["instrType"]) >> 2) & 1
    pft1 = (int(inp["pftType"]) >> 1) & 1
    in_exc = exc_any(inp["exc"])

    # G-PIPE
    if not inp["valid"]:
        advance_case = "idle"
        advance_exception_case = "idle"
        kill_case = "no_kill_transaction"
        hwpref_case = "idle"
    else:
        if kill:
            advance_case = "valid_advanced_against_kill" if out_valid else "valid_killed"
            advance_exception_case = "killed"
        else:
            if it2:
                advance_case = "valid_advanced_against_prefetch" if out_valid else "valid_prefetch_suppressed"
            else:
                advance_case = "valid_advanced" if out_valid else "valid_not_advanced"
            if in_exc:
                advance_exception_case = "exc_valid" if out_valid else "exc_not_valid"
            elif int(inp["trigger"]) != 0:
                advance_exception_case = "trigger_valid" if out_valid else "trigger_not_valid"
            else:
                advance_exception_case = "plain"
        if kill:
            kill_case = "kill_cleared" if not out_valid else "kill_not_cleared"
        else:
            kill_case = "control_advanced" if out_valid else "control_not_advanced"
        if not it2:
            hwpref_case = "normal_load_advanced" if out_valid else "normal_load_not_advanced"
        elif pft1:
            hwpref_case = "full_prefetch_suppressed" if not out_valid else "full_prefetch_advanced"
        else:
            hwpref_case = "hw_candidate_suppressed" if not out_valid else "hw_candidate_advanced"
    if kill:
        kill_dcache_kill = "kill_raises_dcache_kill" if comb["dcacheKill"] else "kill_without_dcache_kill"
    else:
        kill_dcache_kill = "no_kill"

    result["G-PIPE"].update({
        "advance_case": advance_case,
        "advance_exception_case": advance_exception_case,
        "kill_case": kill_case,
        "kill_dcache_kill": kill_dcache_kill,
        "hwpref_case": hwpref_case,
    })

    # G-PAYLOAD
    if inp["valid"] and out_valid:
        payload_load_case = "valid_with_output"
    elif inp["valid"]:
        payload_load_case = "valid_without_output"
    elif out_valid:
        payload_load_case = "output_without_input"
    else:
        payload_load_case = "idle"

    if inp["valid"]:
        payload_hold_case = "valid_transaction"
    elif prev1 is not None and int(prev1["reset"]) == 1 and int(curr["reset"]) == 0:
        payload_hold_case = "post_reset_idle" if not int(curr["in"]["valid"]) else "idle_other"
    elif prev2 is not None and int(prev2["in"]["valid"]):
        payload_hold_case = (
            "hold_after_valid"
            if payload_signature(prev1["out"]) == payload_signature(out)
            else "changed_after_valid"
        )
    else:
        payload_hold_case = "idle_other"

    if not inp["valid"]:
        payload_idle_valid = "idle_out_valid_low" if not out_valid else "idle_out_valid_high"
    else:
        payload_idle_valid = "not_idle"

    if inp["valid"] and kill:
        payload_kill_case = (
            "kill_payload_changed"
            if payload_signature(prev1["out"]) != payload_signature(out)
            else "kill_payload_unchanged"
        )
        payload_kill_valid = "kill_valid_low" if not out_valid else "kill_valid_high"
    else:
        payload_kill_case = "not_kill_valid"
        payload_kill_valid = "not_kill_valid"

    out_exc_nz = int(exc_any(out["exc"]))
    out_cause_nz = int(any(int(value) for value in out["cause"].values()))
    payload_addr_nz = int(bool(int(out["paddr"]) or int(out["vaddr"]) or int(out["fullva"])))
    payload_mask_nz = int(int(out["mask"]) != 0)
    payload_identity_nz = int(bool(
        int(out["rob"]["value"]) or int(out["lqIdx"]["value"])
        or int(out["sqIdx"]["value"]) or int(out["replayQueueIdx"])
    ))
    payload_sideband_nz = int(bool(
        int(out["mshrId"]) or int(out["tlbId"]) or int(out["dataInvalidSqIdx"])
        or int(out["addrInvalidSqIdx"]) or int(out["tlbFull"])
        or int(out["handledByMSHR"]) or int(out["nc"]) or int(out["mmio"])
        or int(out["pmp_mmio"])
    ))
    payload_control_nz = int(bool(
        int(out["entrance"]) or int(out["size"]) or int(out["instrType"])
        or int(out["trigger"]) or int(out["pftType"])
    ))

    result["G-PAYLOAD"].update({
        "payload_load_case": payload_load_case,
        "payload_out_exception_nonzero": out_exc_nz,
        "payload_out_cause_nonzero": out_cause_nz,
        "payload_out_addr_nonzero": payload_addr_nz,
        "payload_out_mask_nonzero": payload_mask_nz,
        "payload_out_identity_nonzero": payload_identity_nz,
        "payload_out_sideband_nonzero": payload_sideband_nz,
        "payload_out_control_nonzero": payload_control_nz,
        "payload_hold_case": payload_hold_case,
        "payload_idle_valid": payload_idle_valid,
        "payload_kill_case": payload_kill_case,
        "payload_kill_valid": payload_kill_valid,
    })

    # G-FWD
    is_nc, is_mmio, is_uncache, mmio_base = class_model(inp, pmp["mmio"])
    fwd_model = forward_model(inp, fwd)
    pmp_un = pmp_unaccessable(inp, pmp)
    hlvx = pmp_hlvx_code(inp)
    mask = int(inp["mask"])
    pop = bin(mask).count("1")
    if mask == 0:
        fwd_mask_class = "zero"
    elif mask == 0xFFFF:
        fwd_mask_class = "full16"
    elif pop == 1:
        fwd_mask_class = "single_byte"
    else:
        fwd_mask_class = "multi_partial"
    need_dcache = int(
        not fwd_model["full"] and not is_uncache and not int(inp["uncacheReplay"])
    )
    cover_terms = (
        int(bool(fwd_model["store_covers"]))
        + int(bool(fwd_model["mshr_covers"]))
        + int(bool(fwd_model["tld_covers"]))
    )
    if fwd_model["tld_covers"]:
        fwd_cover_origin = "tld_valid"
    elif mask == 0:
        fwd_cover_origin = "mask_zero"
    elif fwd_model["store_covers"] and fwd_model["mshr_covers"]:
        fwd_cover_origin = "store_and_mshr_full"
    elif fwd_model["store_covers"]:
        fwd_cover_origin = "store_union_full"
    elif fwd_model["mshr_covers"]:
        fwd_cover_origin = "mshr_full"
    else:
        fwd_cover_origin = "not_full"
    fwd_sqinvalid_case = "sq%d_dinv%d" % (
        int(bool(fwd["sq"]["valid"])), int(bool(fwd["sq"]["dataInvalid_valid"]))
    )
    result["G-FWD"].update({
        "fwd_full_forward": fwd_model["full"],
        "fwd_need_dcache": need_dcache,
        "fwd_mask_class": fwd_mask_class,
        "fwd_cover_terms": cover_terms,
        "fwd_store_union": int(bool(fwd_model["store_covers"])),
        "fwd_mshr_cover": int(bool(fwd_model["mshr_covers"])),
        "fwd_tld_cover": int(bool(fwd_model["tld_covers"])),
        "fwd_cover_origin": fwd_cover_origin,
        "fwd_sqinvalid_case": fwd_sqinvalid_case,
    })

    # G-CLASS
    if not mmio_base:
        class_outcome = "fault_or_miss_blocked"
    elif is_nc:
        class_outcome = "nc"
    elif is_mmio:
        class_outcome = "mmio"
    else:
        class_outcome = "normal"
    class_fault_block = "eligible" if mmio_base else "blocked_by_fault_or_miss"
    class_observed_bits = (
        int(bool(out["nc"])) | (int(bool(out["mmio"])) << 1) | (int(bool(out["pmp_mmio"])) << 2)
    )
    class_replay_combo = (int(bool(inp["uncacheReplay"])) << 1) | int(bool(inp["ncReplay"]))
    class_replay_out_combo = (int(bool(out["uncacheReplay"])) << 1) | int(bool(out["ncReplay"]))
    result["G-CLASS"].update({
        "class_outcome": class_outcome,
        "class_fault_block": class_fault_block,
        "class_pbmt": int(inp["pbmt"]),
        "class_pmp_mmio": int(pmp["mmio"]),
        "class_observed_bits": class_observed_bits,
        "class_replay_combo": class_replay_combo,
        "class_replay_out_combo": class_replay_out_combo,
        "class_cause0_observed": int(out["cause"][0]),
    })

    # G-EXC
    af_sources = []
    if int(inp["exc"]["5"]):
        af_sources.append("input_exc5")
    if int(inp["instrType"]) & 2 and is_uncache:
        af_sources.append("instr_uncache")
    if not int(inp["align"]) and is_mmio:
        af_sources.append("unalign_mmio")
    if int(fwd["mshr"]["valid"]) and int(fwd["mshr"]["denied"]):
        af_sources.append("mshr_denied")
    if int(fwd["tld"]["valid"]) and int(fwd["tld"]["denied"]):
        af_sources.append("tld_denied")
    if int(fwd["bypass"]["valid"]) and int(fwd["bypass"]["nderr"]):
        af_sources.append("bypass_nderr")
    if int(pmp["ld"]) and ((int(inp["tlb"]) >> 1) & 1):
        af_sources.append("pmp_ld_hit")
    if int(pmp["instr"]) and hlvx and ((int(inp["tlb"]) >> 1) & 1):
        af_sources.append("pmp_hlvx_hit")
    if not af_sources:
        af_source_case = "none"
    elif len(af_sources) == 1:
        af_source_case = af_sources[0]
    else:
        af_source_case = "multiple"

    hit = (int(inp["tlb"]) >> 1) & 1
    if int(pmp["ld"]):
        pmp_access_case = "ld_hit" if hit else "ld_miss"
    elif int(pmp["instr"]):
        if hlvx:
            pmp_access_case = "instr_hlvx_hit" if hit else "instr_hlvx_miss"
        else:
            pmp_access_case = "instr_nonhlvx_hit" if hit else "instr_nonhlvx_miss"
    else:
        pmp_access_case = "no_pmp"

    am_blockers = []
    if int(inp["align"]):
        am_blockers.append("blocked_align")
    if not (int(inp["instrType"]) & 1):
        am_blockers.append("blocked_instr_type0")
    if not is_nc:
        am_blockers.append("blocked_not_nc")
    if pmp_un:
        am_blockers.append("blocked_pmp_unaccessable")
    if not am_blockers:
        am_block_case = "am_condition"
    elif len(am_blockers) == 1:
        am_block_case = am_blockers[0]
    else:
        am_block_case = "blocked_multiple"

    hwe_sources = []
    blocked = []
    if int(inp["exc"]["19"]):
        hwe_sources.append("input_exc19")
    for name in ("mshr", "tld"):
        resp = fwd[name]
        if int(resp["valid"]) and int(resp["corrupt"]) and not int(resp["denied"]):
            hwe_sources.append("%s_corrupt" % name)
        if int(resp["valid"]) and int(resp["corrupt"]) and int(resp["denied"]):
            blocked.append("%s_denied_blocked" % name)
        if not int(resp["valid"]) and int(resp["corrupt"]):
            blocked.append("%s_corrupt_invalid_ignored" % name)
    if int(fwd["bypass"]["valid"]) and int(fwd["bypass"]["derr"]):
        hwe_sources.append("bypass_derr")
    if hwe_sources:
        hwe_source_case = "multiple" if len(hwe_sources) > 1 else hwe_sources[0]
    elif blocked:
        hwe_source_case = blocked[0]
    else:
        hwe_source_case = "none"

    result["G-EXC"].update({
        "af_source_case": af_source_case,
        "af_observed": int(out["exc"]["5"]),
        "pmp_access_case": pmp_access_case,
        "am_block_case": am_block_case,
        "am_observed": int(out["exc"]["4"]),
        "hwe_source_case": hwe_source_case,
        "hwe_observed": int(out["exc"]["19"]),
    })
    return result
