"""Independent candidate model for LoadPipe UT.

Every formula here is derived from the candidate requirements in
`ut_project/docs/spec/design/LoadPipe.md` (LP-REQ-001..008, all inferred) and
never reads DUT state, DUT outputs or DUT internal registers. Inputs to the
model are the accepted request history and the actual driven producer inputs
(tag/meta arrays, bank data, MissQueue/WBQ controls, grants and delays).

Unconfirmed domains (permission/coherence transition table, grow encoding,
tag ECC error injection, S2 kill/cancel and reset) raise
`ModelUnconfirmedError` instead of being silently approximated.
"""

from transactions import (
    BankDataResponse,
    LoadRequest,
    MissControl,
    S1Response,
    S2Response,
    S3Delayed,
    TagMetaResponse,
    encode_tag_ecc,
    tag_ecc_flags,
)


class ModelError(RuntimeError):
    """Base model error."""


class ModelUnconfirmedError(ModelError):
    """The requested input belongs to an open/gap domain (OBS-xxx)."""


class ModelIllegalInputError(ModelError):
    """The producer input violates the stated legal input domain."""


def hash_pairs(vaddr: int) -> int:
    """Candidate get_dcache_idx(modeId=1) hash: xor of vaddr[47:12] pairs."""
    value = vaddr & ((1 << 50) - 1)
    h = 0
    for shift in range(12, 48, 2):
        h ^= (value >> shift) & 0x3
    return h & 0x3


def dcache_idx(vaddr: int) -> int:
    """Candidate 8-bit tag/meta index from LP-REQ-002 (modeId=1)."""
    value = vaddr & ((1 << 50) - 1)
    return ((hash_pairs(value) << 6) | ((value >> 6) & 0x3F)) & 0xFF


def alias_field(vaddr: int) -> int:
    return hash_pairs(vaddr)


def s0_vaddr(req: LoadRequest) -> int:
    return req.s0_vaddr()


def bank_mask(req: LoadRequest) -> int:
    """LP-REQ-007 normal pair-OR/shift and load128 contiguous 8-bank mask."""
    if req.load128Req:
        base = 1 << ((s0_vaddr(req) >> 1) & 0x1F)
        result = 0
        for shift in range(8):
            result |= (base << shift) & 0xFFFFFFFF
        return result
    pair_or = 0
    for bank in range(8):
        if (req.mask >> (2 * bank)) & 0x3:
            pair_or |= 1 << bank
    return (pair_or << (((req.vaddr >> 4) & 0x3) * 8)) & 0xFFFFFFFF


def s1_vaddr(req: LoadRequest, paddr_dup_lsu: int) -> int:
    if req.load128Req:
        low6 = ((paddr_dup_lsu >> 4) & 0x3) << 4
    else:
        low6 = paddr_dup_lsu & 0x3F
    return ((req.s0_vaddr() >> 6) << 6) | low6


def bank_read_fields(req: LoadRequest) -> dict:
    if req.load128Req:
        low_lsu = ((req.paddr_dup_lsu >> 4) & 0x3) << 4
        low_dc = ((req.paddr_dup_dcache >> 4) & 0x3) << 4
    else:
        low_lsu = req.paddr_dup_lsu & 0x3F
        low_dc = req.paddr_dup_dcache & 0x3F
    return {
        "bank_read_valid": 0 if req.instrtype == 3 else 1,
        "lqIdx_flag": req.lqIdx_flag,
        "lqIdx_value": req.lqIdx_value,
        "addr": ((req.s0_vaddr() >> 6) << 6) | low_lsu,
        "addr_dup": ((req.vaddr_dup >> 6) << 6) | low_dc,
        "bankMask": bank_mask(req),
    }


def match_ways(req: LoadRequest, tag_meta: TagMetaResponse) -> int:
    """Return one-hot matching way mask (legal at-most-one-way domain)."""
    ptag = (req.paddr_dup_dcache >> 12) & ((1 << 36) - 1)
    mask = 0
    for way in range(4):
        encoded = tag_meta.tag_resp[way]
        correctable, uncorrectable = tag_ecc_flags(encoded)
        if correctable or uncorrectable:
            raise ModelUnconfirmedError(
                "tag ECC error-injection domain is OBS-010 open"
            )
        if (
            (encoded & ((1 << 36) - 1)) == ptag
            and tag_meta.coh_state[way] != 0
        ):
            mask |= 1 << way
    count = bin(mask).count("1")
    if count > 1:
        raise ModelIllegalInputError(
            "multiple ways match the same tag (violates legal cache premise)"
        )
    return mask


def hit_coh_state(tag_meta: TagMetaResponse, mask: int) -> int:
    if mask == 0:
        return 0
    way = mask.bit_length() - 1
    return tag_meta.coh_state[way]


def meta_prefetch(tag_meta: TagMetaResponse, mask: int) -> int:
    if mask == 0:
        return 0
    way = mask.bit_length() - 1
    return tag_meta.prefetch[way]


def will_send_miss(req: LoadRequest, tag_meta: TagMetaResponse, mask: int) -> bool:
    """Candidate miss-send condition restricted to the confirmed legal domain."""
    if mask == 0:
        return True
    coh = hit_coh_state(tag_meta, mask)
    if req.cmd != 0:
        raise ModelUnconfirmedError(
            "permission/coherence transition for non-zero cmd is unconfirmed"
        )
    if coh not in (1, 2, 3):
        raise ModelUnconfirmedError(
            f"coherence transition for hit coh_state={coh} is unconfirmed"
        )
    return False


def grow_value(req: LoadRequest) -> int:
    if req.cmd != 0:
        raise ModelUnconfirmedError("grow encoding for non-zero cmd is OBS-011 open")
    return 0


def expected_s0(req: LoadRequest, req_valid: int, tag_read_ready: int) -> dict:
    s0_valid = 1 if (req_valid & tag_read_ready) else 0
    idx = dcache_idx(req.vaddr)
    return {
        "s0_ready": tag_read_ready,
        "meta_read_valid": s0_valid,
        "meta_read_idx": idx,
        "tag_read_valid": s0_valid,
        "tag_read_idx": idx,
        "mtrack_s0_valid": 1
        if (
            s0_valid
            and not req.load128Req
            and req.cmd == 0
            and req.instrtype == 0
        )
        else 0,
        "mtrack_s0_vaddr": s0_vaddr(req),
    }


def expected_s1(req: LoadRequest, s1: S1Response) -> dict:
    fields = bank_read_fields(req)
    mask = match_ways(req, s1.tag_meta)
    query_valid = (
        1 if (s1.specmiss and not s1.mshr_full and not s1.s1_kill) else 0
    )
    out = {
        "bank_read_valid": fields["bank_read_valid"],
        "way_en": mask,
        "addr": fields["addr"],
        "addr_dup": fields["addr_dup"],
        "bankMask": fields["bankMask"],
        "lqIdx_flag": fields["lqIdx_flag"],
        "lqIdx_value": fields["lqIdx_value"],
        "query_valid": query_valid,
        "query_vaddr": s1_vaddr(req, req.paddr_dup_lsu),
        "query_paddr": req.paddr_dup_dcache,
    }
    if query_valid:
        out["query_grow"] = grow_value(req)
    return out


def expected_s2(
    req: LoadRequest,
    tag_meta: TagMetaResponse,
    s2: S2Response,
) -> dict:
    if s2.s2_kill:
        raise ModelUnconfirmedError(
            "s2_kill/cancel semantics are LP-REQ-010/OBS-008 open"
        )
    mask = match_ways(req, tag_meta)
    coh = hit_coh_state(tag_meta, mask)
    send = will_send_miss(req, tag_meta, mask)
    idx = dcache_idx(req.vaddr)
    s1v = s1_vaddr(req, req.paddr_dup_lsu)
    aligned_addr = req.paddr_dup_dcache & ~0x3F
    prefetch = meta_prefetch(tag_meta, mask)
    handled = (
        1
        if (
            s2.miss.miss_req_ready
            and send
            and not s2.miss.wbq_block_miss_req
            and s2.miss.miss_resp_handled
        )
        else 0
    )
    mq_nack = (
        1
        if (
            mask == 0
            and ((not s2.miss.miss_req_ready) or s2.miss.wbq_block_miss_req)
        )
        else 0
    )
    is_spec = 1 if (s2.grant_valid and mask == 0) else 0
    mtrack = (
        1
        if (
            not req.load128Req
            and req.cmd == 0
            and req.instrtype == 0
            and mask != 0
        )
        else 0
    )
    return {
        "resp_data": s2.bank_data.packed_128(),
        "resp_miss": 1 if mask == 0 else 0,
        "resp_mshr_id": s2.miss.miss_resp_id,
        "resp_meta_prefetch": prefetch,
        "resp_handled": handled,
        "miss_req_valid": 1 if send else 0,
        "miss_source": req.instrtype,
        "miss_cmd": req.cmd,
        "miss_addr": aligned_addr,
        "miss_vaddr": s1v,
        "miss_vaddrAlias": alias_field(req.vaddr),
        "miss_vaddrSet": idx,
        "miss_req_coh_state": coh,
        "miss_id": s2.grant_bits & 0x3F,
        "miss_isBtoT": 0,
        "miss_occupy_way": mask,
        "miss_cancel": 0,
        "miss_isSpecMiss": is_spec,
        "s2_bank_conflict": s2.bank_conflict_slow,
        "s2_rr_bank_conflict": s2.rr_bank_conflict_slow,
        "s2_mq_nack": mq_nack,
        "wbq_conflict_check_valid": 1 if send else 0,
        "wbq_conflict_check_bits": aligned_addr,
        "mtrack_s2_valid": mtrack,
        "mtrack_s2_vaddr": s1v,
        "mtrack_s2_way": mask,
        "tag_evict_valid": 0,
    }


def expected_s3(req: LoadRequest, delayed: S3Delayed) -> dict:
    if delayed.read_correctable_delayed or delayed.read_uncorrectable_delayed:
        raise ModelUnconfirmedError(
            "read delayed error injection is outside confirmed active domain"
        )
    # Legal no-error request: tag/data error delayed fields are all zero.
    return {
        "error_delayed": 0,
        "ecc_replay_delayed": 0,
        "tl_denied_delayed": 0,
        "tl_corrupt_delayed": 0,
        "data_evict_valid": 0,
    }
