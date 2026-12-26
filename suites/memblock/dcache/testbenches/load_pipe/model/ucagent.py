"""Independent oracle for LoadPipe transactions.

The model computes expected snapshots from the driven inputs and the published
address/ECC/permission contracts; it never reads DUT outputs to form expected.
"""
from __future__ import annotations

VADDR_BITS = 50
PADDR_BITS = 48
MASK36 = (1 << 36) - 1

SYNDROME_EQS = (
    (0, 0x1556AAAD5B, 37),
    (0, 0x299B33366D, 38),
    (1, 0x20F1E1E3C7, 38),
    (4, 0x8E03FC07F, 36),
    (11, 0x20007FFF, 30),
    (26, 0x83FF, 16),
)

CMD_CAT3 = {0x1, 0x11, 0x7, 0x4, 0x9, 0xA, 0xB, 0x8, 0xC, 0xD, 0xE, 0xF,
            0x1D, 0x1C, 0x1A, 0x1B, 0x18}
CMD_CAT1 = {0x3, 0x6}
PERMISSION = {1, 2, 3, 6, 7, 14, 15}
NEXT_STATE = (0, 1, 2, 3, 1, 2, 2, 3, 0, 0, 0, 0, 1, 2, 3, 3)


def dcache_index(vaddr: int) -> int:
    v = vaddr & ((1 << VADDR_BITS) - 1)
    hi = 0
    for bit in range(12, 48, 2):
        hi ^= (v >> bit) & 0x3
    return ((hi & 0x3) << 6) | ((v >> 6) & 0x3F)


def vaddr_alias(vaddr: int) -> int:
    return (dcache_index(vaddr) >> 6) & 0x3


def block_addr(paddr: int) -> int:
    return (paddr & ~0x3F) & ((1 << PADDR_BITS) - 1)


def bank_mask(mask: int, vaddr: int, load128: bool) -> int:
    s0_vaddr = (vaddr & ~0xF) if load128 else vaddr
    if load128:
        base = (s0_vaddr >> 1) & 0x1F
        out = 0
        for i in range(8):
            bit = base + i
            if bit < 32:
                out |= 1 << bit
        return out & 0xFFFFFFFF
    bits = 0
    for i in range(8):
        if (mask >> (2 * i)) & 0x3:
            bits |= 1 << i
    shift = ((s0_vaddr >> 4) & 0x3) * 8
    return (bits << shift) & 0xFFFFFFFF


def way_encoding(way_mask: int) -> int:
    m3 = (way_mask >> 3) & 1
    m2 = (way_mask >> 2) & 1
    m1 = (way_mask >> 1) & 1
    return ((1 if (m3 or m2) else 0) << 1) | (1 if (m3 or m1) else 0)


def _eq_coeff(eq: int, enc_pos: int) -> int:
    if eq == 6:
        return 1
    off, mask, width = SYNDROME_EQS[eq]
    j = enc_pos - off
    if 0 <= j < width:
        return (mask >> j) & 1
    return 0


def syndrome(enc: int) -> int:
    out = 0
    for i, (off, mask, width) in enumerate(SYNDROME_EQS):
        val = (enc >> off) & mask
        out |= (val.bit_count() & 1) << i
    return out


def parity(enc: int) -> int:
    return enc.bit_count() & 1


def ecc_class(enc: int) -> str:
    odd = parity(enc)
    syn = syndrome(enc)
    if odd:
        return "correctable"
    if syn != 0:
        return "uncorrectable"
    return "clean"


def encode_tag(tag: int) -> int:
    data = tag & MASK36
    aug = []
    for eq in range(7):
        rhs = 0
        for i in range(36):
            if _eq_coeff(eq, i):
                rhs ^= (data >> i) & 1
        row = [_eq_coeff(eq, 36 + p) for p in range(7)]
        aug.append(row + [rhs])
    for col in range(7):
        piv = None
        for r in range(col, 7):
            if aug[r][col]:
                piv = r
                break
        if piv is None:
            raise ValueError("singular SECDED parity matrix")
        aug[col], aug[piv] = aug[piv], aug[col]
        for r in range(7):
            if r != col and aug[r][col]:
                aug[r] = [aug[r][k] ^ aug[col][k] for k in range(8)]
    enc = data
    for i in range(7):
        if aug[i][7]:
            enc |= 1 << (36 + i)
    if syndrome(enc) != 0 or parity(enc) != 0:
        raise ValueError("encoder failed SECDED check")
    return enc


def _cmd_cat(cmd: int) -> int:
    if cmd in CMD_CAT3:
        return 3
    if cmd in CMD_CAT1:
        return 1
    return 0


def expected(stim: dict) -> dict:
    vaddr = stim["vaddr"] & ((1 << VADDR_BITS) - 1)
    vaddr_dup = stim.get("vaddr_dup", vaddr) & ((1 << VADDR_BITS) - 1)
    paddr_lsu = stim["paddr_lsu"] & ((1 << PADDR_BITS) - 1)
    paddr_dc = stim["paddr_dc"] & ((1 << PADDR_BITS) - 1)
    mask = stim.get("mask", 0xFF)
    cmd = stim.get("cmd", 0)
    instrtype = stim.get("instrtype", 0)
    lqidx_flag = stim.get("lqidx_flag", 0)
    lqidx_value = stim.get("lqidx_value", 1)
    load128 = bool(stim.get("load128", False))
    tag_resp = stim["tag_resp"]
    coh = stim["meta_coh"]
    extra = stim.get("extra_meta", [{"denied": 0, "corrupt": 0, "prefetch": 0}] * 4)
    banks = stim.get("banks", [0x100 + i for i in range(8)])
    tag_ready = stim.get("tag_ready", True)
    banked_ready = stim.get("banked_ready", True)
    s1_kill = bool(stim.get("s1_kill", False))
    s2_kill = bool(stim.get("s2_kill", False))
    specmiss = bool(stim.get("specmiss", False))
    mshr_full = bool(stim.get("mshr_full", False))
    grant_valid = bool(stim.get("grant_valid", False))
    grant_bits = stim.get("grant_bits", 0) & 0xF
    occupy_fail = bool(stim.get("occupy_fail", False))
    wbq_block = bool(stim.get("wbq_block", False))
    miss_req_ready = stim.get("miss_req_ready", True)
    miss_resp_id = stim.get("miss_resp_id", 0) & 0xF
    miss_resp_handled = stim.get("miss_resp_handled", True)
    bank_conflict = bool(stim.get("bank_conflict", False))
    rr_bank_conflict = bool(stim.get("rr_bank_conflict", False))
    read_correctable = bool(stim.get("read_correctable", False))
    read_uncorrectable = bool(stim.get("read_uncorrectable", False))
    cf_query_resp = bool(stim.get("cf_query_resp", False))

    ecc_cls = [ecc_class(x) for x in tag_resp]
    ptag_dc = (paddr_dc >> 12) & MASK36
    ptag_lsu = (paddr_lsu >> 12) & MASK36

    s0_valid = bool(tag_ready)
    idx = dcache_index(vaddr)
    s0_vaddr = (vaddr & ~0xF) if load128 else vaddr
    bmask = bank_mask(mask, vaddr, load128)
    mtrack_s0_valid = s0_valid and (not load128) and cmd == 0 and instrtype == 0
    s0 = {
        "req_ready": int(bool(tag_ready)),
        "tag_read_valid": int(s0_valid),
        "tag_read_idx": idx,
        "meta_read_valid": int(s0_valid),
        "meta_read_idx": idx,
        "mtrack_s0_valid": int(mtrack_s0_valid),
        "mtrack_s0_vaddr": s0_vaddr,
    }

    s1_valid = s0_valid
    low6 = (paddr_lsu & 0x30) if load128 else (paddr_lsu & 0x3F)
    s1_vaddr = (vaddr & ~0x3F) | low6
    match = []
    for i in range(4):
        ok = ((tag_resp[i] & MASK36) == ptag_dc) and (coh[i] != 0) and (ecc_cls[i] == "clean")
        match.append(ok)
    way_mask = sum(1 << i for i in range(4) if match[i])
    tag_match_any = way_mask != 0
    hit_coh = 0
    hit_prefetch = 0
    tl_denied = False
    tl_corrupt = False
    for i in range(4):
        if match[i]:
            hit_coh |= coh[i] & 0x3
            hit_prefetch |= extra[i].get("prefetch", 0) & 0x7
            tl_denied = tl_denied or bool(extra[i].get("denied", 0))
            tl_corrupt = tl_corrupt or bool(extra[i].get("corrupt", 0))
    lsu_match = any(
        ((tag_resp[i] & MASK36) == ptag_lsu) and (coh[i] != 0) and (ecc_cls[i] == "clean")
        for i in range(4)
    )
    cat = _cmd_cat(cmd)
    r = (cat << 2) | hit_coh
    has_permission = r in PERMISSION
    next_state = NEXT_STATE[r]
    grow_btot = (next_state == 2) and (not has_permission) and lsu_match
    will_send_miss = s1_valid and not (tag_match_any and has_permission and hit_coh == next_state)
    spec_query_valid = specmiss and (not mshr_full) and s1_valid and (not s1_kill)
    grow = 1 if (cmd in CMD_CAT3 or cmd in CMD_CAT1) else 0
    s1 = {
        "bdata_read_valid": int(s1_valid and instrtype != 3),
        "bdata_way_en": way_mask,
        "bdata_addr": s1_vaddr & ((1 << PADDR_BITS) - 1),
        "bdata_addr_dup": ((vaddr_dup & ~0x3F) & ((1 << PADDR_BITS) - 1))
        | ((paddr_dc & 0x30) if load128 else (paddr_dc & 0x3F)),
        "bdata_bank_mask": bmask,
        "bdata_lqidx_flag": lqidx_flag & 1,
        "bdata_lqidx_value": lqidx_value & 0x7F,
        "spec_query_valid": int(spec_query_valid),
        "spec_query_vaddr": s1_vaddr,
        "spec_query_paddr": paddr_dc,
        "spec_query_grow": grow,
    }

    s2_valid = s1_valid and not s1_kill
    err_bits = [i for i in range(4) if coh[i] != 0 and ecc_cls[i] != "clean"]
    corr_mask = sum(1 << i for i in range(4) if coh[i] != 0 and ecc_cls[i] == "correctable")
    uncorr_mask = sum(1 << i for i in range(4) if coh[i] != 0 and ecc_cls[i] == "uncorrectable")
    tag_error = s2_valid and (corr_mask | uncorr_mask) != 0
    btot_occupy_fail = occupy_fail and grow_btot
    cancel = s2_kill or tag_error or btot_occupy_fail
    miss_valid = s2_valid and will_send_miss
    real_miss = way_mask == 0
    resp_data = 0
    for i in range(8):
        resp_data |= (banks[i] & 0xFFFF) << (16 * i)
    nack_no_mshr = miss_valid and (not miss_req_ready)
    handled = bool(miss_req_ready and miss_valid and (not cancel) and (not wbq_block) and miss_resp_handled)
    mq_nack = (real_miss and (nack_no_mshr or cancel or wbq_block)) or btot_occupy_fail
    mtrack_s2_valid = (
        s2_valid and (not s2_kill) and (not tag_error)
        and (not tl_denied) and (not tl_corrupt)
        and (not load128) and cmd == 0 and instrtype == 0
        and tag_match_any and has_permission and hit_coh == next_state
    )
    tag_evict_valid = s2_valid and (corr_mask != 0) and (uncorr_mask == 0) and (not s2_kill)
    tag_evict_way = 0
    for i in range(4):
        if (corr_mask >> i) & 1:
            tag_evict_way = 1 << i
            break
    hit_now = tag_match_any and has_permission and hit_coh == next_state
    s2 = {
        "resp_data": resp_data,
        "prefetch_stat_total": int(s2_valid and instrtype == 3),
        "prefetch_stat_late": int(s2_valid and hit_now and instrtype == 3),
        "resp_miss": int(real_miss),
        "resp_mshr_id": miss_resp_id,
        "resp_meta_prefetch": hit_prefetch,
        "resp_handled": int(handled),
        "s2_bank_conflict": int(bank_conflict),
        "s2_rr_bank_conflict": int(rr_bank_conflict),
        "s2_mq_nack": int(mq_nack),
        "miss_valid": int(miss_valid),
        "miss_source": instrtype & 0xF,
        "miss_cmd": cmd & 0x1F,
        "miss_addr": block_addr(paddr_dc),
        "miss_vaddr": s1_vaddr,
        "miss_vaddr_alias": vaddr_alias(vaddr),
        "miss_vaddr_set": dcache_index(vaddr),
        "miss_coh": hit_coh,
        "miss_id": grant_bits,
        "miss_btot": int(grow_btot),
        "miss_occupy_way": way_mask,
        "miss_cancel": int(cancel),
        "miss_is_spec": int(
            s2_valid and grant_valid and (not tag_match_any)
            and (not tl_denied) and (not tl_corrupt) and (not tag_error)
            and (not btot_occupy_fail) and (not s2_kill)
        ),
        "mtrack_s2_valid": int(mtrack_s2_valid),
        "mtrack_s2_vaddr": s1_vaddr,
        "mtrack_s2_way": way_mask,
        "tag_evict_valid": int(tag_evict_valid),
        "tag_evict_addr": block_addr(paddr_dc),
        "tag_evict_vaddr": s1_vaddr & ~0x3F,
        "tag_evict_way": tag_evict_way,
        "wbq_conflict_valid": int(miss_valid),
        "wbq_conflict_bits": block_addr(paddr_dc),
        "occupy_set": dcache_index(s1_vaddr),
    }

    s3_valid = s2_valid
    s3_hit = tag_match_any and has_permission and hit_coh == next_state
    s3_tag_error = tag_error
    s3_tag_correctable = corr_mask != 0
    s3_tag_uncorrectable = uncorr_mask != 0
    s3_data_correctable = read_correctable and s3_hit
    s3_data_uncorrectable = read_uncorrectable and s3_hit
    tl_any = tl_denied or tl_corrupt
    data_ce_permission = (not s3_tag_uncorrectable) and (not tl_any)
    clean_uec_permission = (hit_coh != 3) and (not tag_error) and (not tl_any)
    clean_uec = s3_data_uncorrectable and clean_uec_permission
    error_delayed = (
        (((s3_tag_uncorrectable or s3_data_uncorrectable) and (not clean_uec))
         or tl_denied or tl_corrupt)
        and (s3_hit or s3_tag_error) and s3_valid
    )
    ecc_replay = (
        ((s3_tag_correctable or s3_data_correctable) and (not s3_data_uncorrectable) and data_ce_permission)
        or clean_uec
    ) and s3_valid
    pf_active = (
        s3_valid and s3_hit and instrtype != 3 and (not s2_kill)
        and ((hit_prefetch >> 1) & 0x3) != 0
    )
    cf_way = way_encoding(way_mask)
    s3_idx = dcache_index(s1_vaddr)
    s3 = {
        "resp_error_delayed": int(error_delayed),
        "resp_ecc_replay_delayed": int(ecc_replay),
        "resp_tl_denied": int(tl_denied and s3_valid),
        "resp_tl_corrupt": int(tl_corrupt and s3_valid),
        "access_flag_valid": int(s3_valid and s3_hit and instrtype != 3 and (not s2_kill)),
        "access_flag_idx": s3_idx,
        "access_flag_way": way_mask,
        "prefetch_flag_valid": int(pf_active and (not cf_query_resp)),
        "prefetch_flag_idx": s3_idx,
        "prefetch_flag_way": way_mask,
        "latency_flag_valid": int(pf_active and (not cf_query_resp)),
        "latency_flag_idx": s3_idx,
        "latency_flag_way": way_mask,
        "cf_query_valid": int(pf_active),
        "cf_query_idx": s3_idx,
        "cf_query_way": cf_way,
        "cf_enq_valid": int(pf_active and (not cf_query_resp)),
        "cf_enq_idx": s3_idx,
        "cf_enq_way": cf_way,
        "prefetch_stat_hit_pf": int(pf_active and (not cf_query_resp)),
        "prefetch_stat_hit_source": hit_prefetch,
        "replace_valid": int(s3_valid and s3_hit and (not s2_kill)),
        "replace_set": dcache_index(vaddr),
        "replace_way": way_encoding(way_mask),
        "data_evict_valid": int(
            s3_valid and (
                (s3_data_correctable and (not s3_data_uncorrectable) and (not s3_tag_correctable) and data_ce_permission)
                or clean_uec
            )
        ),
        "data_evict_addr": block_addr(paddr_dc),
        "data_evict_vaddr": s1_vaddr & ~0x3F,
        "data_evict_way": way_mask,
        "data_evict_clean_only": int(clean_uec),
    }

    nack_data = not bool(banked_ready)
    replay = (
        (real_miss and (nack_no_mshr or nack_data or (miss_valid and wbq_block) or cancel))
        or bank_conflict or btot_occupy_fail
    )
    s2_events = {
        "perf_0": int(s0_valid),
    }
    s4 = {
        "perf_1": int(s2_valid and replay),
        "perf_2": int(s2_valid and replay and nack_data),
        "perf_3": int(s2_valid and replay and nack_no_mshr),
        "perf_4": int(s2_valid and replay and bank_conflict),
        "perf_5": int(s2_valid and instrtype != 3),
        "perf_6": int(s2_valid and instrtype != 3 and real_miss),
    }
    btot_occupy_fail_s5 = occupy_fail and grow_btot
    cancel_s5 = s2_kill or btot_occupy_fail_s5
    s5 = {
        "miss_valid": 0,
        "resp_handled": 0,
        "mtrack_s2_valid": 0,
        "access_flag_valid": 0,
        "replace_valid": 0,
        "data_evict_valid": 0,
        "tag_evict_valid": 0,
        "bdata_read_valid": 0,
        "spec_query_valid": 0,
        "mtrack_s0_valid": 0,
        "s2_mq_nack": int(
            (real_miss and (cancel_s5 or wbq_block)) or btot_occupy_fail_s5
        ),
    }
    return {
        "s0": s0,
        "s1": s1,
        "s2": s2,
        "s3": s3,
        "s4": s4,
        "s5": s5,
        "perf0": s2_events,
        "derived": {
            "ecc_class": ecc_cls,
            "way_mask": way_mask,
            "hit_coh": hit_coh,
            "has_permission": has_permission,
            "next_state": next_state,
            "grow_btot": grow_btot,
            "tag_error": tag_error,
            "cancel": cancel,
            "handled": handled,
            "miss_valid": miss_valid,
            "s3_hit": s3_hit,
            "clean_uec": clean_uec,
            "pf_active": pf_active,
            "nack_data": nack_data,
            "nack_no_mshr": nack_no_mshr,
            "replay": replay,
        },
    }
