"""Coverage field derivation for cause, fast-replay, query, status, train, combinational and perf groups.

All categories are resolved for request prev1 (inputs/combinational outputs from
snapshot t-1 and registered outputs from snapshot t), while perf alignment
compares snapshot t perf outputs with the two-stage events of request prev2.
"""

from __future__ import annotations

from .model import (
    age_case,
    class_model,
    exc_any,
    exception_model,
    forward_model,
    is_hw_prefetch,
    kill_model,
    nuke_match,
    perf_events_input,
)

NA = "not_applicable"


def _align_case(observed: int, expected_event: int) -> str:
    if expected_event:
        return "pulse_on_event" if observed else "missing_on_event"
    return "pulse_without_event" if observed else "quiet"


def _sentinel_control() -> dict:
    return {
        "G-CAUSE": {
            "trouble_maker_observed": -1,
            "gating_combo": NA,
            "cause_or_observed": -1,
            "cause3_combo": NA,
            "store_cause_bits": -1,
            "store_trigger_case": NA,
            "mem_cause_bits": -1,
            "need_dcache": -1,
            "mem_trigger_case": NA,
            "nuke_match_case": NA,
            "nuke_age_case": NA,
            "nack_cause_observed": -1,
            "nack_trigger_case": NA,
        },
        "G-FAST": {
            "fast_elig_case": NA,
            "fast_nuke_first_case": NA,
            "fast_std_write_case": NA,
            "fast_path_case": NA,
            "fast_exception_combo": NA,
            "rrbank_case": NA,
            "rrbank_reg_combo": -1,
            "rrbank_dcache_rr_in": -1,
        },
        "G-QUERY": {
            "query_valid_case": NA,
            "query_data_valid_combo": -1,
            "query_data_source_case": NA,
            "query_payload_nonzero": -1,
            "query_rar_nc_observed": -1,
            "query_nack_handshake": NA,
            "query_nack_cause_observed": -1,
        },
        "G-STATUS": {
            "wake_case": NA,
            "wake_observed": -1,
            "writeback_observed": -1,
            "wake_conflict_case": NA,
            "match_invalid_case": NA,
            "match_invalid_observed": -1,
            "status_ids_nonzero": -1,
            "status_sqidx_nonzero": -1,
            "status_tlb_full": -1,
            "status_replay_flags": -1,
        },
        "G-TRAIN": {
            "train_valid_case": NA,
            "train_addr_nonzero": -1,
            "train_miss": -1,
            "train_meta_source": -1,
            "train_first_issue": -1,
            "train_hw_prefetch": -1,
        },
        "G-COMB": {
            "unalign_tail_combo": -1,
            "dcache_kill_source": NA,
            "dcache_kill_observed": -1,
        },
        "G-PERF": {
            "perf_0_observed": -1,
            "perf_1_observed": -1,
            "perf_2_observed": -1,
            "perf_3_observed": -1,
            "perf_0_alignment": NA,
            "perf_1_alignment": NA,
            "perf_2_alignment": NA,
            "perf_3_alignment": NA,
            "perf3_candidate_case": NA,
        },
    }


def derive_control(history: tuple, curr: dict) -> dict:
    prev1 = history[-1] if len(history) >= 1 else None
    prev2 = history[-2] if len(history) >= 2 else None
    result = _sentinel_control()
    out = curr["out"]

    # G-PERF: perf outputs in snapshot t answer request t-2 (prev2).  The two
    # initial samples have unchecked/initial perf state and are reported as
    # first_sample without a pulse claim.
    if prev2 is not None:
        prev_events = perf_events_input(
            prev2["in"], prev2["redirect"], prev2["pmp"], prev2["forward"], prev2["dcache"]
        )
        perf_values = {str(i): int(curr["perf"][str(i)]) for i in range(4)}
        align = {str(i): _align_case(perf_values[str(i)], prev_events[i]) for i in range(4)}
        result["G-PERF"].update({
            "perf_0_observed": perf_values["0"],
            "perf_1_observed": perf_values["1"],
            "perf_2_observed": perf_values["2"],
            "perf_3_observed": perf_values["3"],
            "perf_0_alignment": align["0"],
            "perf_1_alignment": align["1"],
            "perf_2_alignment": align["2"],
            "perf_3_alignment": align["3"],
        })
    else:
        for index in range(4):
            result["G-PERF"][f"perf_{index}_alignment"] = "first_sample"

    if prev1 is None or int(curr["reset"]):
        return result

    inp = prev1["in"]
    redirect = prev1["redirect"]
    pmp = prev1["pmp"]
    fwd = prev1["forward"]
    dcache = prev1["dcache"]
    comb = prev1["comb"]
    train = prev1["train"]
    query = prev1["query"]
    ready = prev1["ready"]
    sta = prev1["sta"]
    stdw = prev1["stdDataWrite"]

    valid = bool(inp["valid"])
    kill = kill_model(inp, redirect)
    it2 = (int(inp["instrType"]) >> 2) & 1
    tlb_miss = (int(inp["tlb"]) >> 2) & 1
    tlb_hit = (int(inp["tlb"]) >> 1) & 1
    out_exc = int(exc_any(out["exc"]))
    exc_in = exception_model(inp, fwd, pmp)
    is_nc, is_mmio, is_uncache, mmio_base = class_model(inp, pmp["mmio"])
    fwd_model = forward_model(inp, fwd)
    is_mmio_replay = int(bool(inp["uncacheReplay"]) and not bool(inp["ncReplay"]))
    is_nc_replay = int(bool(inp["uncacheReplay"]) and bool(inp["ncReplay"]))
    need_dcache = int(not fwd_model["full"] and not is_uncache and not int(inp["uncacheReplay"]))
    sq_data_invalid = int(fwd_model["sq_data_invalid"])
    forward_invalid = int(bool(fwd["sq"]["valid"]) and bool(fwd["sq"]["forwardInvalid"]))
    addr_invalid_cond = int(
        bool(inp["storeSetHit"]) and bool(fwd["sq"]["valid"]) and bool(fwd["sq"]["addrInvalid_valid"])
    )
    nuke0 = nuke_match(sta[0], inp)
    nuke1 = nuke_match(sta[1], inp)
    nuke = int((bool(nuke0 or nuke1) and not bool(tlb_miss)) or bool(inp["cause11"]))
    query_valid_obs = int(bool(query["rar_valid"]))
    rar_nack = int(bool(query["rar_valid"]) and not bool(ready["rar"]))
    raw_nack = int(bool(query["raw_valid"]) and not bool(ready["raw"]))
    first_issue = int(bool(int(inp["entrance"]) & 0x60))

    # G-PERF candidate classification of prev1 (hw vs cause_6 are mutually
    # exclusive by contract; the joint bin records the known LSU-HWPF-MISS-001
    # structural zero as ignored).
    if valid:
        hw = is_hw_prefetch(inp)
        cause6 = int(out["cause"][6])
        if hw and cause6:
            candidate_case = "is_hwprefetch_and_cause6"
        elif hw:
            candidate_case = "is_hwprefetch_only"
        elif cause6:
            candidate_case = "cause6_only"
        else:
            candidate_case = "neither"
        result["G-PERF"]["perf3_candidate_case"] = candidate_case

    # G-CAUSE
    tm_observed = int(out["troubleMaker"])
    if valid:
        gating_combo = "it2%d_exc%d_mmioreplay%d" % (it2, out_exc, is_mmio_replay)
        cause3_combo = "tm%d_miss%d_special%d_cause3%d" % (
            tm_observed, tlb_miss, int(inp["specialModeReplay"]), int(out["cause"][3]),
        )
        store_cause_bits = (
            (int(out["cause"][0]) << 0) | (int(out["cause"][1]) << 1)
            | (int(out["cause"][2]) << 2) | (int(out["cause"][4]) << 3)
        )
        store_active = []
        if sq_data_invalid:
            store_active.append("data_invalid")
        if forward_invalid:
            store_active.append("forward_invalid")
        if addr_invalid_cond:
            store_active.append("addr_invalid")
        if not int(inp["uncacheReplay"]) and is_uncache:
            store_active.append("uncache_nonreplay")
        if int(inp["uncacheReplay"]) and int(inp["ncReplay"]) and (
            sq_data_invalid or forward_invalid or rar_nack or raw_nack or nuke
        ):
            store_active.append("replay_reason")
        store_trigger_case = "none" if not store_active else (
            store_active[0] if len(store_active) == 1 else "multiple"
        )
        mem_cause_bits = (
            (int(out["cause"][5]) << 0) | (int(out["cause"][6]) << 1) | (int(out["cause"][8]) << 2)
        )
        mem_active = []
        if int(dcache["mshrNack"]):
            mem_active.append("mshr_nack")
        if int(dcache["miss"]):
            mem_active.append("dcache_miss")
        if int(dcache["bankConflict"]):
            mem_active.append("bank_conflict")
        if int(inp["unalignHead"]) and int(inp["shouldFastReplay"]):
            mem_active.append("unalign_fast_path")
        mem_trigger_case = "none" if not mem_active else (
            mem_active[0] if len(mem_active) == 1 else "multiple"
        )
        if int(inp["cause11"]):
            nuke_match_case = "cause11_under_tlb_miss" if tlb_miss else "cause11_label"
        elif tlb_miss and (nuke0 or nuke1):
            nuke_match_case = "sta_masked_by_tlb_miss"
        elif nuke0 and nuke1:
            nuke_match_case = "both_match_effective"
        elif nuke0:
            nuke_match_case = "sta0_match_effective"
        elif nuke1:
            nuke_match_case = "sta1_match_effective"
        else:
            nuke_match_case = "none"
        if int(sta[0]["valid"]):
            nuke_age_case = age_case(inp["rob"], sta[0]["rob"])
        elif int(sta[1]["valid"]):
            nuke_age_case = age_case(inp["rob"], sta[1]["rob"])
        else:
            nuke_age_case = "no_sta_request"
        result["G-CAUSE"].update({
            "trouble_maker_observed": tm_observed,
            "gating_combo": gating_combo,
            "cause_or_observed": int(out["causeOrR"]),
            "cause3_combo": cause3_combo,
            "store_cause_bits": store_cause_bits,
            "store_trigger_case": store_trigger_case,
            "mem_cause_bits": mem_cause_bits,
            "need_dcache": need_dcache,
            "mem_trigger_case": mem_trigger_case,
            "nuke_match_case": nuke_match_case,
            "nuke_age_case": nuke_age_case,
            "nack_cause_observed": int(out["cause"][9]) | (int(out["cause"][10]) << 1),
        })
    if not query_valid_obs:
        nack_trigger_case = "query_invalid"
    elif bool(query["rar_valid"]) and bool(query["raw_valid"]):
        if rar_nack and raw_nack:
            nack_trigger_case = "both_nack"
        elif rar_nack:
            nack_trigger_case = "rar_nack"
        elif raw_nack:
            nack_trigger_case = "raw_nack"
        else:
            nack_trigger_case = "no_nack"
    else:
        nack_trigger_case = "no_nack"
    result["G-CAUSE"]["nack_trigger_case"] = nack_trigger_case

    # G-FAST
    elig_blockers = []
    if (int(inp["entrance"]) >> 2) & 1:
        elig_blockers.append("blocked_entrance2")
    if int(inp["unalignHead"]) or (int(inp["entrance"]) & 1):
        elig_blockers.append("blocked_unalign")
    if tlb_miss:
        elig_blockers.append("blocked_tlb_miss")
    if int(inp["specialModeReplay"]):
        elig_blockers.append("blocked_special_mode")
    fast_elig_case = "eligible" if not elig_blockers else (
        elig_blockers[0] if len(elig_blockers) == 1 else "blocked_multiple"
    )
    nuke_first_active = []
    if int(inp["storeSetHit"]):
        if int(sta[0]["valid"]) and int(sta[0]["sqIdx_value"]) == int(inp["waitSqIdx"]["value"]):
            nuke_first_active.append("sta0_sqidx_match")
        if int(sta[1]["valid"]) and int(sta[1]["sqIdx_value"]) == int(inp["waitSqIdx"]["value"]):
            nuke_first_active.append("sta1_sqidx_match")
    if int(inp["fastReplayNukeFirst"]):
        nuke_first_active.append("pipe_label")
    fast_nuke_first_case = "none" if not nuke_first_active else (
        nuke_first_active[0] if len(nuke_first_active) == 1 else "multiple"
    )
    data_invalid_idx = int(fwd["sq"]["dataInvalid_value"])
    std_active = []
    for slot_name, slot in (("current0", "current_0"), ("current1", "current_1"),
                            ("previous0", "previous_0"), ("previous1", "previous_1")):
        valid_slot, slot_value = stdw[slot]
        if valid_slot and int(slot_value) == data_invalid_idx:
            std_active.append(slot_name)
    fast_std_write_case = "none" if not std_active else (
        std_active[0] if len(std_active) == 1 else "multiple"
    )
    cause = out["cause"]
    if valid:
        if int(inp["shouldFastReplay"]):
            fast_path_case = "pipe_label_set"
        elif int(out["shouldFastReplay"]):
            if int(cause[5]) and not any(int(cause[i]) for i in (0, 1, 2, 3, 4)):
                fast_path_case = "cause5_path"
            elif int(cause[8]) and not any(int(cause[i]) for i in (0, 1, 2, 3, 4, 5, 6)):
                fast_path_case = "bank_conflict_path"
            elif int(cause[11]) and not any(int(cause[i]) for i in (0, 1, 3, 4, 5, 6, 8, 9, 10)):
                fast_path_case = "cause11_path"
            elif int(cause[4]) and not any(int(cause[i]) for i in (0, 1, 2, 3)):
                fast_path_case = "cause4_path"
            else:
                fast_path_case = "fast_replay_other"
        else:
            fast_path_case = "no_fast_replay"
        fast_exception_combo = ("exception_" if out_exc else "no_exception_") + (
            "fast_replay" if int(out["shouldFastReplay"]) else "no_fast_replay"
        )
        result["G-FAST"].update({
            "fast_elig_case": fast_elig_case,
            "fast_nuke_first_case": fast_nuke_first_case,
            "fast_std_write_case": fast_std_write_case,
            "fast_path_case": fast_path_case,
            "fast_exception_combo": fast_exception_combo,
            "rrbank_reg_combo": (
                int(out["rrBankConflictFastReplay"])
                | (int(out["rrBankConflictFastReplayGrant"]) << 1)
            ),
        })
    candidate = int(comb["rrBankCandidate"])
    grant = int(prev1["rrGrant"])
    dcache_rr = int(dcache["rrBankConflict"])
    bank_conflict = int(cause[8]) and not any(int(cause[i]) for i in (0, 1, 2, 3, 4, 5, 6))
    if grant and not candidate:
        rrbank_case = "grant_without_candidate"
    elif candidate:
        rrbank_case = "candidate_observed"
    elif not valid:
        rrbank_case = "not_valid"
    elif kill:
        rrbank_case = "blocked_by_kill"
    elif fast_elig_case != "eligible":
        rrbank_case = "blocked_by_ineligible"
    elif not bank_conflict:
        rrbank_case = "blocked_by_no_bank_conflict"
    elif not dcache_rr:
        rrbank_case = "blocked_by_no_dcache_rr"
    else:
        rrbank_case = "candidate_expected_absent"
    result["G-FAST"].update({
        "rrbank_case": rrbank_case,
        "rrbank_dcache_rr_in": dcache_rr,
    })

    # G-QUERY
    if query_valid_obs:
        query_valid_case = "issued"
    else:
        qblock = []
        if is_mmio_replay:
            qblock.append("blocked_mmio_replay")
        if it2:
            qblock.append("blocked_instr_type2")
        if int(inp["cause11"]):
            qblock.append("blocked_cause11_label")
        if not valid:
            qblock.append("blocked_pipe_invalid")
        query_valid_case = qblock[0] if len(qblock) == 1 else "blocked_multiple"
    query_data_valid_combo = int(query["rar_dataValid"]) | (int(query["raw_dataValid"]) << 1)
    data_sources = []
    if fwd_model["full"]:
        data_sources.append("full_forward")
    if is_nc_replay:
        data_sources.append("nc_replay")
    if need_dcache and not int(dcache["miss"]) and not int(dcache["bankConflict"]):
        data_sources.append("need_dcache_data_valid")
    query_data_source_case = "none" if not data_sources else (
        data_sources[0] if len(data_sources) == 1 else "multiple"
    )
    query_payload_nonzero = int(any(int(value) for value in (
        query["rar_paddr"], query["rar_rob_flag"], query["rar_rob_value"],
        query["rar_lq_flag"], query["rar_lq_value"], query["raw_paddr"],
        query["raw_sq_value"], query["raw_mask"], query["raw_isRVC"],
        query["raw_ftqPtr_flag"], query["raw_ftqPtr_value"], query["raw_ftqOffset"],
    )))
    result["G-QUERY"].update({
        "query_valid_case": query_valid_case,
        "query_data_valid_combo": query_data_valid_combo,
        "query_data_source_case": query_data_source_case,
        "query_payload_nonzero": query_payload_nonzero,
        "query_rar_nc_observed": int(query["rar_nc"]),
        "query_nack_handshake": nack_trigger_case,
        "query_nack_cause_observed": (
            int(out["cause"][9]) | (int(out["cause"][10]) << 1) if valid else -1
        ),
    })

    # G-STATUS
    if valid:
        wake_blockers = []
        if int(out["causeOrR"]):
            wake_blockers.append("blocked_cause_or_r")
        if int(inp["shouldFastReplay"]):
            wake_blockers.append("blocked_fast_replay")
        if is_uncache:
            wake_blockers.append("blocked_uncache")
        if out_exc:
            wake_blockers.append("blocked_exception")
        if it2:
            wake_blockers.append("blocked_prefetch")
        wake_case = "allowed" if not wake_blockers else (
            wake_blockers[0] if len(wake_blockers) == 1 else "blocked_multiple"
        )
        if int(inp["trigger"]) != 0:
            wake_conflict_case = "trigger_nonzero"
        elif it2:
            wake_conflict_case = "prefetch_flag_nonzero"
        else:
            wake_conflict_case = "common"
        mi_sources = []
        if int(fwd["sq"]["valid"]) and int(fwd["sq"]["matchInvalid"]):
            mi_sources.append("from_sq")
        if int(fwd["sbuffer"]["valid"]) and int(fwd["sbuffer"]["matchInvalid"]):
            mi_sources.append("from_sbuffer")
        if int(fwd["uncache"]["valid"]) and int(fwd["uncache"]["matchInvalid"]):
            mi_sources.append("from_uncache")
        if mi_sources and not tm_observed:
            match_invalid_case = "suppressed_by_tm"
        elif not mi_sources:
            match_invalid_case = "none"
        elif len(mi_sources) == 1:
            match_invalid_case = mi_sources[0]
        else:
            match_invalid_case = "multiple"
        status_ids_nonzero = int(bool(
            int(out["mshrId"]) or int(out["tlbId"]) or int(out["handledByMSHR"])
        ))
        status_sqidx_nonzero = int(bool(
            int(out["dataInvalidSqIdx"]) or int(out["addrInvalidSqIdx"])
        ))
        status_replay_flags = (
            (int(out["uncacheReplay"]) << 2)
            | (int(out["ncReplay"]) << 1)
            | int(out["specialModeReplay"])
        )
        result["G-STATUS"].update({
            "wake_case": wake_case,
            "wake_observed": int(out["shouldWakeup"]),
            "writeback_observed": int(out["shouldWriteback"]),
            "wake_conflict_case": wake_conflict_case,
            "match_invalid_case": match_invalid_case,
            "match_invalid_observed": int(out["matchInvalid"]),
            "status_ids_nonzero": status_ids_nonzero,
            "status_sqidx_nonzero": status_sqidx_nonzero,
            "status_tlb_full": int(out["tlbFull"]),
            "status_replay_flags": status_replay_flags,
        })

    # G-TRAIN
    if int(train["valid"]):
        train_valid_case = "issued"
    else:
        tblock = []
        if not valid:
            tblock.append("blocked_pipe_invalid")
        if not tlb_hit:
            tblock.append("blocked_tlb_not_hit")
        if exc_in:
            tblock.append("blocked_exception")
        if is_uncache:
            tblock.append("blocked_uncache")
        if int(inp["uncacheReplay"]):
            tblock.append("blocked_uncache_replay")
        if not first_issue:
            tblock.append("blocked_not_first_issue")
        if (int(inp["instrType"]) >> 1) & 1:
            tblock.append("blocked_instr_type1")
        train_valid_case = tblock[0] if len(tblock) == 1 else "blocked_multiple"
    result["G-TRAIN"].update({
        "train_valid_case": train_valid_case,
        "train_addr_nonzero": int(bool(
            int(train["rob_value"]) or int(train["vaddr"]) or int(train["paddr"])
        )),
        "train_miss": int(train["miss"]),
        "train_meta_source": int(train["metaSource"]),
        "train_first_issue": int(train["isFirstIssue"]),
        "train_hw_prefetch": int(train["isHwPrefetch"]),
    })

    # G-COMB
    unalign_combo = (
        (int(bool(inp["valid"])) << 2)
        | ((int(inp["entrance"]) & 1) << 1)
        | int(bool(comb["unalignTailValid"]))
    )
    dk_sources = []
    if kill:
        dk_sources.append("from_kill")
    if exc_in:
        dk_sources.append("from_exception")
    if is_uncache:
        dk_sources.append("from_uncache")
    if int(inp["uncacheReplay"]):
        dk_sources.append("from_uncache_replay")
    if int(inp["specialModeReplay"]):
        dk_sources.append("from_special_mode")
    dcache_kill_source = "none" if not dk_sources else (
        dk_sources[0] if len(dk_sources) == 1 else "multiple"
    )
    result["G-COMB"].update({
        "unalign_tail_combo": unalign_combo,
        "dcache_kill_source": dcache_kill_source,
        "dcache_kill_observed": int(comb["dcacheKill"]),
    })

    return result
