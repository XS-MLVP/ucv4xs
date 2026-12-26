"""Comparison helpers shared by functional tests and environment self-checks."""
from __future__ import annotations


def check_snapshot(ut_check, matrix_id: str, expected, actual) -> None:
    ut_check(matrix_id, expected=expected, actual=actual)


def pick_fields(snapshot: dict, fields: tuple[str, ...]) -> dict:
    return {name: snapshot[name] for name in fields}


def compare_phases(ut_check, matrix_id: str, tx: dict, phases: dict) -> None:
    expected = {}
    actual = {}
    for phase, fields in phases.items():
        expected[phase] = {name: tx["expected"][phase][name] for name in fields}
        actual[phase] = {name: tx[phase][name] for name in fields}
    check_snapshot(ut_check, matrix_id, expected, actual)


def mask_class(mask: int, load128: bool) -> str:
    if load128:
        return "load128"
    if mask == 0xFFFF:
        return "full"
    if mask.bit_count() == 1:
        return "single_byte"
    low = (mask & -mask).bit_length() - 1
    shifted = mask >> low
    if shifted & (shifted + 1) == 0:
        return "byte_range"
    return "byte_range"


def cmd_class(cmd: int) -> str:
    return {0: "load", 1: "load_fp", 3: "lr"}.get(cmd, "other")


def way_class(way_mask: int) -> str:
    return {0: "none", 1: "way0", 2: "way1", 4: "way2", 8: "way3"}.get(way_mask, "none")


def sample_tx_coverage(env, tx: dict) -> None:
    cov = env.coverage
    if cov is None:
        return
    stim = tx["stim"]
    exp = tx["expected"]
    d = exp["derived"]
    s0 = tx["s0"]
    s2 = tx["s2"]
    s3 = tx["s3"]
    way_mask = d["way_mask"]
    if way_mask == 0:
        outcome = "miss"
    elif d["s3_hit"]:
        outcome = "hit"
    else:
        outcome = "upgrade"
    conflict = "bank" if stim["bank_conflict"] else "rr" if stim["rr_bank_conflict"] else "none"
    cov.sample_transaction(
        outcome=outcome,
        way=way_class(way_mask),
        mask=mask_class(stim["mask"], stim["load128"]),
        conflict=conflict,
        address="miss" if way_mask == 0 else "hit",
        cmd=cmd_class(stim["cmd"]),
    )

    if stim["mshr_full"]:
        suppression = "mshr_full"
    elif stim["wbq_block"]:
        suppression = "wbq_block"
    elif stim["specmiss"] and not stim["grant_valid"]:
        suppression = "spec_unconfirmed"
    else:
        suppression = "none"
    if stim["s1_kill"]:
        kill = "s1_kill"
    elif stim["s2_kill"]:
        kill = "s2_kill"
    else:
        kill = "none"
    btot = (
        "btot_occupy_fail"
        if (s2["miss_btot"] == 1 and stim["occupy_fail"])
        else "btot_ok" if s2["miss_btot"] == 1 else "none"
    )
    if stim["s2_kill"]:
        cancel = "kill"
    elif d["tag_error"]:
        cancel = "tag_error"
    elif s2["miss_btot"] == 1 and stim["occupy_fail"]:
        cancel = "btot_occupy_fail"
    else:
        cancel = "none"
    cov.sample_miss(
        suppression=suppression,
        handled="accepted" if s2["resp_handled"] == 1 else "not_handled",
        specmiss="spec_confirmed" if s2["miss_is_spec"] == 1 else "normal",
        kill=kill,
        btot=btot,
        cancel=cancel,
        query_grow="grow1" if tx["s1"]["spec_query_grow"] == 1 else "grow0",
    )

    ecc_classes = d["ecc_class"]
    if any(x == "correctable" for x in ecc_classes):
        tag_ecc = "correctable"
    elif any(x == "uncorrectable" for x in ecc_classes):
        tag_ecc = "uncorrectable"
    else:
        tag_ecc = "clean"
    tag_corr = any(
        (stim["meta_coh"][i] != 0 and ecc_classes[i] == "correctable") for i in range(4)
    )
    tag_uncorr = any(
        (stim["meta_coh"][i] != 0 and ecc_classes[i] == "uncorrectable") for i in range(4)
    )
    data_corr = bool(stim["read_correctable"] and d["s3_hit"])
    data_uncorr = bool(stim["read_uncorrectable"] and d["s3_hit"])
    clean_uec = bool(d["clean_uec"])
    if s3["resp_tl_denied"]:
        delayed = "tl_denied"
    elif s3["resp_tl_corrupt"]:
        delayed = "tl_corrupt"
    elif s3["resp_error_delayed"] and tag_uncorr:
        delayed = "tag_uncorrectable"
    elif s3["resp_error_delayed"] and data_uncorr:
        delayed = "data_uncorrectable_dirty"
    elif s3["resp_ecc_replay_delayed"] and tag_corr:
        delayed = "tag_correctable"
    elif s3["resp_ecc_replay_delayed"] and data_corr:
        delayed = "data_correctable"
    elif s3["resp_ecc_replay_delayed"] and clean_uec:
        delayed = "data_uncorrectable_clean"
    else:
        delayed = "none"
    if s2["tag_evict_valid"]:
        evict = "tag_evict"
    elif s3["data_evict_valid"] and s3["data_evict_clean_only"]:
        evict = "data_evict_clean_only"
    elif s3["data_evict_valid"]:
        evict = "data_evict"
    else:
        evict = "none"
    cov.sample_ecc(tag_ecc=tag_ecc, delayed_error=delayed, evict=evict)

    if s2["mtrack_s2_valid"]:
        mtrack = "s0_s2"
    elif s0["mtrack_s0_valid"]:
        mtrack = "s0_only_excluded"
    else:
        mtrack = "none"
    if stim["load128"]:
        addr_case = "load128"
    elif stim["vaddr_dup"] != stim["vaddr"]:
        addr_case = "dup_diff"
    else:
        addr_case = "normal"
    if stim["s2_kill"] and d["s3_hit"]:
        flags = "kill_suppressed"
    elif d["s3_hit"] and stim["instrtype"] == 3:
        flags = "instrtype3_suppressed"
    elif d["pf_active"] and stim["cf_query_resp"]:
        flags = "query_resp_suppressed"
    elif d["pf_active"]:
        flags = "prefetch_active"
    elif d["s3_hit"] and s3["access_flag_valid"]:
        flags = "access_hit"
    else:
        flags = "none"
    cov.sample_side(mtrack=mtrack, addr_case=addr_case, flags=flags)


def sample_perf_coverage(env, tx: dict) -> None:
    cov = env.coverage
    if cov is None:
        return
    if tx["s2"]["perf_0"] == 1:
        cov.sample_perf("p0")
    for i in range(1, 7):
        if tx["s4"][f"perf_{i}"] == 1:
            cov.sample_perf(f"p{i}")
