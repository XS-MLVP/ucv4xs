"""Reusable stimulus and observation helpers for batch-1 scenario tests.

All helpers build legal-shaped single-cycle payloads from the independently
documented port contracts.  They never inspect DUT internals to choose expected
values; expected values in the tests are built from the independent queue /
transaction ledger and compared through the environment checker (ut_check).
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from ut_project.env import EnqRequest


EXC_VISIBLE_BITS = (23, 21, 19, 15, 13, 7, 6, 5, 4, 3)
EXC_VISIBLE_MASK = sum(1 << bit for bit in EXC_VISIBLE_BITS)

# Public status / pointer fields named by FC-ALLOC-STATUS.
STATUS_FIELDS = (
    "sqEmpty",
    "sqFull",
    "lqDeqPtr_flag",
    "lqDeqPtr_value",
    "sqDeqPtr_first_flag",
    "sqDeqPtr_second_flag",
    "sqDeqPtr_value",
    "issuePtrExt_first_flag",
    "issuePtrExt_second_flag",
    "issuePtrExt_value",
    "toLsqEnqCtrl_lqDeq_valid",
    "toLsqEnqCtrl_sqDeq_valid",
    "toLsqEnqCtrl_lqRedirectPtr_valid",
    "toLsqEnqCtrl_sqRedirectPtr_valid",
    "toLsqEnqCtrl_lqRecoverStall",
    "toLsqEnqCtrl_sqRecoverStall",
)

WATCH_RESPONSE_CHANNELS = (
    ("uncache", "uncache_req_valid"),
    ("mmio", "mmioStout_valid"),
    ("cmo", "cmoOpReq_valid"),
    ("sbuffer", "sbuffer_req_0_valid"),
    ("sbuffer", "sbuffer_req_1_valid"),
    ("exception", "ldExceptionInfo_valid"),
    ("exception", "stExceptionInfo_valid"),
    ("mdp", "mdpTrain_valid"),
    ("rollback", "nuke_rollback_0_valid"),
    ("rollback", "nack_rollback_0_valid"),
)


def enq_request(
    *,
    need_alloc: int,
    rob: int,
    lq: int = 0,
    sq_end: int = 0,
    lane: int = 0,
    valid: int = 1,
    num_ls_elem: int = 1,
    sq_first: int = 0,
    sq_second: int = 0,
    rob_flag: int = 0,
    rob_is_former: int = 0,
    lq_flag: int = 0,
) -> EnqRequest:
    return EnqRequest(
        lane=lane,
        valid=valid,
        need_alloc=need_alloc,
        rob_idx_flag=rob_flag,
        rob_idx_value=rob,
        rob_idx_is_former=rob_is_former,
        num_ls_elem=num_ls_elem,
        req_end_sq_idx_first_flag=sq_first,
        req_end_sq_idx_second_flag=sq_second,
        req_end_sq_idx_value=sq_end,
        req_start_lq_idx_flag=lq_flag,
        req_start_lq_idx_value=lq,
    )


def ldin_fields(
    lane: int,
    rob: int,
    lq: int,
    paddr: int,
    *,
    nc: int = 0,
    mmio: int = 0,
    cause0: int = 1,
    cause_mask: int = 0,
    update: int = 1,
    need_rep: int = 0,
    exc: int = 0,
    fullva: int | None = None,
    gpaddr: int = 0,
    ishyper: int = 0,
    pte: int = 0,
    vaddr: int | None = None,
    mask: int = 0xFF,
    mem_back: int = 0,
    rob_flag: int = 0,
    rob_is_former: int = 0,
    lq_flag: int = 0,
    sched_index: int = 0,
    is_load_replay: int = 0,
    handled_by_mshr: int = 0,
    mshr_id: int = 0,
    last_beat: int = 0,
    tlb_id: int = 0,
    tlb_full: int = 0,
    rep_from_unalign_head: int = 0,
    wait_sq_idx: int = 0,
    wait_sq_first: int = 0,
    wait_sq_second: int = 0,
    load_wait_bit: int = 0,
    load_wait_strict: int = 0,
    sq_idx: int = 0,
    sq_first: int = 0,
    sq_second: int = 0,
) -> dict[str, int]:
    base = f"ldu_ldin_{lane}_bits_"
    va50 = paddr & ((1 << 50) - 1) if vaddr is None else vaddr
    fields: dict[str, int] = {
        f"ldu_ldin_{lane}_valid": 1,
        base + "rep_info_cause_0": cause0,
        base + "rep_info_need_rep": need_rep,
        base + "rep_info_mshr_id": mshr_id,
        base + "rep_info_last_beat": last_beat,
        base + "rep_info_tlb_id": tlb_id,
        base + "rep_info_tlb_full": tlb_full,
        base + "rep_info_rep_from_unalign_head": rep_from_unalign_head,
        base + "uop_robIdx_flag": rob_flag,
        base + "uop_robIdx_value": rob,
        base + "uop_robIdx_isFormer": rob_is_former,
        base + "uop_lqIdx_flag": lq_flag,
        base + "uop_lqIdx_value": lq,
        base + "uop_sqIdx_first_flag": sq_first,
        base + "uop_sqIdx_second_flag": sq_second,
        base + "uop_sqIdx_value": sq_idx,
        base + "uop_waitSqIdx_first_flag": wait_sq_first,
        base + "uop_waitSqIdx_second_flag": wait_sq_second,
        base + "uop_waitSqIdx_value": wait_sq_idx,
        base + "uop_loadWaitBit": load_wait_bit,
        base + "uop_loadWaitStrict": load_wait_strict,
        base + "schedIndex": sched_index,
        base + "isLoadReplay": is_load_replay,
        base + "handledByMSHR": handled_by_mshr,
        base + "vaddr": va50,
        base + "fullva": (paddr & ((1 << 64) - 1)) if fullva is None else fullva,
        base + "paddr": paddr & ((1 << 48) - 1),
        base + "gpaddr": gpaddr & ((1 << 64) - 1),
        base + "mask": mask,
        base + "nc": nc,
        base + "mmio": mmio,
        base + "memBackTypeMM": mem_back,
        base + "isHyper": ishyper,
        base + "isForVSnonLeafPTE": pte,
        base + "updateAddrValid": update,
    }
    for bit in range(1, 13):
        fields[base + f"rep_info_cause_{bit}"] = (cause_mask >> bit) & 1
    for bit in EXC_VISIBLE_BITS:
        fields[base + f"uop_exceptionVec_{bit}"] = (exc >> bit) & 1
    return fields


def sta_fields(
    lane: int,
    sq_idx: int,
    rob: int,
    paddr: int,
    *,
    mask: int = 0xFF,
    size: int = 0,
    fu_op: int = 0,
    vaddr: int | None = None,
    cross16: int = 0,
    unalign: int = 0,
    tlb_miss: int = 0,
    ishyper: int = 0,
    is_last: int = 1,
    rob_flag: int = 0,
    rob_is_former: int = 0,
) -> dict[str, int]:
    p = f"sta_storeAddrIn_{lane}_bits_"
    u = p + "uop_"
    return {
        f"sta_storeAddrIn_{lane}_valid": 1,
        u + "sqIdx_value": sq_idx,
        u + "fuOpType": fu_op,
        u + "robIdx_flag": rob_flag,
        u + "robIdx_value": rob,
        u + "robIdx_isFormer": rob_is_former,
        u + "ftqPtr_flag": 0,
        u + "ftqPtr_value": 0,
        u + "ftqOffset": 0,
        u + "isRVC": 0,
        p + "tlbMiss": tlb_miss,
        p + "vaddr": (paddr & ((1 << 50) - 1)) if vaddr is None else vaddr,
        p + "paddr": paddr & ((1 << 48) - 1),
        p + "mask": mask,
        p + "size": size,
        p + "isHyper": ishyper,
        p + "wlineflag": 0,
        p + "isUnalign": unalign,
        p + "cross16Byte": cross16,
        p + "isLastRequest": is_last,
    }


def sta_re_fields(
    lane: int,
    *,
    nc: int = 0,
    mmio: int = 0,
    mem_back: int = 1,
    has_exc: int = 0,
    is_last: int = 1,
) -> dict[str, int]:
    p = f"sta_storeAddrInRe_{lane}_"
    return {
        p + "nc": nc,
        p + "mmio": mmio,
        p + "memBackTypeMM": mem_back,
        p + "hasException": has_exc,
        p + "isLastRequest": is_last,
    }


def std_fields(
    lane: int,
    sq_idx: int,
    data: int,
    *,
    fu_op: int = 0,
    sq_first: int = 0,
    sq_second: int = 0,
) -> dict[str, int]:
    p = f"std_storeDataIn_{lane}_"
    return {
        p + "valid": 1,
        p + "bits_fuOpType": fu_op,
        p + "bits_data": data & ((1 << 128) - 1),
        p + "bits_sqIdx_first_flag": sq_first,
        p + "bits_sqIdx_second_flag": sq_second,
        p + "bits_sqIdx_value": sq_idx,
    }


def post_fields(rec: Any, fields: Iterable[str]) -> dict[str, int]:
    return {field: rec.post_int(field) for field in fields}


def pre_fields(rec: Any, fields: Iterable[str]) -> dict[str, int]:
    return {field: rec.pre_int(field) for field in fields}


def status_snapshot(rec: Any, phase: str = "post") -> dict[str, int]:
    fn = rec.post_int if phase == "post" else rec.pre_int
    return {field: fn(field) for field in STATUS_FIELDS}


def check_status(
    env: Any,
    matrix_id: str,
    expected: Mapping[str, int],
    *,
    rec: Any = None,
    snapshot: Mapping[str, int] | None = None,
    phase: str = "post",
) -> dict[str, int]:
    if snapshot is None:
        snapshot = status_snapshot(rec, phase)
    actual = {field: snapshot[field] for field in expected}
    env.checker.check_fields(matrix_id, expected=dict(expected), actual=actual)
    return actual


def count_pulses(records: Iterable[Any], field: str, *, phase: str = "post") -> int:
    attr = "post_int" if phase == "post" else "pre_int"
    return sum(1 for rec in records if getattr(rec, attr)(field) == 1)


def duplicated_data(data: int) -> int:
    d = data & ((1 << 64) - 1)
    return (d << 64) | d


async def setup_store_entry(
    env: Any,
    *,
    sq_idx: int,
    rob: int,
    paddr: int,
    data: int,
    lane: int = 0,
    mem_back: int = 1,
    sta_size: int = 0,
    fu_op: int = 0,
    ishyper: int = 0,
    vaddr: int | None = None,
    with_std: bool = True,
) -> Any:
    """Drive one legal STA -> STA_RE -> STD sequence for one allocated Store."""
    await env.pulse(
        sta_fields(
            lane,
            sq_idx,
            rob,
            paddr,
            size=sta_size,
            fu_op=fu_op,
            ishyper=ishyper,
            vaddr=vaddr,
        ),
        settle_cycles=0,
    )
    sta_re = sta_re_fields(lane, mem_back=mem_back)
    rec = await env.step(sta_re)
    env.driver.clear_subset(sta_re)
    if with_std:
        await env.pulse(std_fields(lane, sq_idx, data), settle_cycles=0)
    return rec


async def uncache_ldin(
    env: Any,
    *,
    rob: int,
    lq: int,
    paddr: int,
    nc: int,
    mmio: int,
    data: int,
    sid: int,
    rob_head: int,
    slot: int = 0,
    timeout_cycles: int = 16,
    settle_cycles: int = 5,
) -> Any:
    """Run one legal NC/MMIO ldin -> uncache request -> idResp -> resp flow.

    Returns the uncache request handshake record.  The slot index selects the
    uncache buffer entry that receives idResp; it is the independent allocation
    order used by the test ledger.
    """
    env.driver.use(
        {
            "rob_pendingPtr_flag": 0,
            "rob_pendingPtr_value": rob_head,
            "rob_pendingPtr_isFormer": 0,
        }
    )
    await env.pulse(
        ldin_fields(0, rob, lq, paddr, nc=nc, mmio=mmio, cause0=1, update=1),
        settle_cycles=0,
    )
    handshake = await env.accept_output(
        valid_field="uncache_req_valid",
        ready_field="uncache_req_ready",
        timeout_cycles=timeout_cycles,
    )
    await env.pulse(
        {
            "uncache_idResp_valid": 1,
            "uncache_idResp_bits_is2lq": 1,
            "uncache_idResp_bits_mid": slot,
            "uncache_idResp_bits_sid": sid,
        },
        settle_cycles=0,
    )
    await env.step()
    await env.pulse(
        {
            "uncache_resp_valid": 1,
            "uncache_resp_bits_is2lq": 1,
            "uncache_resp_bits_id": sid,
            "uncache_resp_bits_data": data,
            "uncache_resp_bits_error": 0,
            "uncache_resp_bits_nderr": 0,
        },
        settle_cycles=0,
    )
    if settle_cycles:
        await env.steps(settle_cycles)
    return handshake


def forward_s0_fields(
    lane: int,
    sq_idx: int,
    vaddr: int,
    *,
    size: int = 3,
    load_wait_bit: int = 0,
    load_wait_strict: int = 0,
    wait_sq_idx: int = 0,
    wait_sq_first: int = 0,
    wait_sq_second: int = 0,
    sq_first: int = 0,
    sq_second: int = 0,
) -> dict[str, int]:
    p = f"forward_{lane}_s0Req_"
    return {
        p + "valid": 1,
        p + "bits_vaddr": vaddr,
        p + "bits_sqIdx_first_flag": sq_first,
        p + "bits_sqIdx_second_flag": sq_second,
        p + "bits_sqIdx_value": sq_idx,
        p + "bits_size": size,
        p + "bits_loadWaitBit": load_wait_bit,
        p + "bits_loadWaitStrict": load_wait_strict,
        p + "bits_waitSqIdx_first_flag": wait_sq_first,
        p + "bits_waitSqIdx_second_flag": wait_sq_second,
        p + "bits_waitSqIdx_value": wait_sq_idx,
    }


def rar_query_fields(
    lane: int,
    rob: int,
    lq: int,
    paddr: int,
    *,
    data_valid: int = 1,
    nc: int = 0,
    rob_flag: int = 0,
    lq_flag: int = 0,
    rob_is_former: int = 0,
) -> dict[str, int]:
    p = f"ldu_rarNukeQuery_{lane}_req_"
    return {
        p + "valid": 1,
        p + "bits_robIdx_flag": rob_flag,
        p + "bits_robIdx_value": rob,
        p + "bits_robIdx_isFormer": rob_is_former,
        p + "bits_paddr": paddr & ((1 << 48) - 1),
        p + "bits_lqIdx_flag": lq_flag,
        p + "bits_lqIdx_value": lq,
        p + "bits_dataValid": data_valid,
        p + "bits_nc": nc,
    }


def replay_alloc_fields(
    rob: int,
    lq: int,
    *,
    lane: int = 0,
    rob_flag: int = 0,
    rob_is_former: int = 0,
    lq_flag: int = 0,
) -> dict[str, int]:
    p = f"lrqAlloc_{lane}_"
    return {
        p + "valid": 1,
        p + "bits_robIdx_flag": rob_flag,
        p + "bits_robIdx_value": rob,
        p + "bits_robIdx_isFormer": rob_is_former,
        p + "bits_lqIdx_flag": lq_flag,
        p + "bits_lqIdx_value": lq,
    }
