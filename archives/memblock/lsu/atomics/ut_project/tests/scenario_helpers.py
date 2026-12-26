"""Shared cycle driver, observation harvesting and independent oracle models.

The oracle helpers in this module are derived from the documented AtomicsUnit
port protocol (docs/spec/design/AtomicsUnit.md, docs/spec/verification/AtomicsUnit.md)
and from the input transaction history only.  They never read DUT internal state.
"""

from __future__ import annotations

from typing import Any

from ut_project.env import (
    AMO_OPCODE_ADD,
    AMO_OPCODE_AND,
    AMO_OPCODE_CAS,
    AMO_OPCODE_LR,
    AMO_OPCODE_MAX,
    AMO_OPCODE_MIN,
    AMO_OPCODE_MINU_MAXU,
    AMO_OPCODE_OR,
    AMO_OPCODE_SC,
    AMO_OPCODE_SWAP,
    AMO_OPCODE_XOR,
    INPUT_PINS,
    OUTPUT_PINS,
    SIZE_B,
    SIZE_D,
    SIZE_H,
    SIZE_Q,
    SIZE_W,
    DcacheResponse,
    DtlbsResponse,
    StaRequest,
    StdRequest,
    _DCACHE_REQ_FIELDS,
    _DTLB_REQ_FIELDS,
    _EXCINFO_FIELDS,
    _TO_INT_FIELDS,
    _TO_ROB_FIELDS,
    encode_fu_op_type,
    extract_fields,
    logic_int,
)

EXCEPTION_BITS = (23, 21, 19, 15, 13, 7, 6, 5, 4, 3)
MASK64 = (1 << 64) - 1
MASK128 = (1 << 128) - 1

# Command mapping documented in design spec FC-CACHE-REQ (AtomicWordIO opcodes).
# Non-CAS opcodes observed for legal fuOpType encodings; op 8/14 have no named
# contract in the verification specification and are intentionally not used.
NON_CAS_CMD = {
    AMO_OPCODE_LR: 6,
    AMO_OPCODE_SC: 7,
    AMO_OPCODE_SWAP: 8,
    AMO_OPCODE_ADD: 9,
    AMO_OPCODE_AND: 10,
    AMO_OPCODE_XOR: 11,
    AMO_OPCODE_OR: 12,
    AMO_OPCODE_MIN: 13,
    AMO_OPCODE_MAX: 14,
    AMO_OPCODE_MINU_MAXU: 15,
}
CAS_CMD = {SIZE_B: 29, SIZE_H: 28, SIZE_W: 26, SIZE_D: 27, SIZE_Q: 24}


def oracle_cmd(amo_opcode: int, size: int) -> int:
    if amo_opcode == AMO_OPCODE_CAS:
        return CAS_CMD[size]
    return NON_CAS_CMD[amo_opcode]


def oracle_broadcast(value: int, size: int) -> int:
    """Broadcast an operand according to size (B/H/W/D/Q)."""

    if size == SIZE_B:
        return int.from_bytes(bytes([value & 0xFF]) * 16, "little")
    if size == SIZE_H:
        chunk = value & 0xFFFF
        return sum(chunk << (16 * i) for i in range(8))
    if size == SIZE_W:
        chunk = value & 0xFFFFFFFF
        return sum(chunk << (32 * i) for i in range(4))
    if size == SIZE_D:
        chunk = value & MASK64
        return chunk | (chunk << 64)
    return value & MASK128


def oracle_mask(paddr: int, size: int) -> int:
    low = paddr & 0x7
    if size == SIZE_B:
        return (1 << low) & 0xFFFF
    if size == SIZE_H:
        return (3 << low) & 0xFFFF
    if size == SIZE_W:
        return (0xF << low) & 0xFFFF
    if size == SIZE_D:
        return 0x00FF
    return 0xFFFF


def oracle_vaddr(fullva: int) -> int:
    return (fullva & ((1 << 50) - 1)) & ~0x3F


def oracle_addr(paddr: int) -> int:
    return (paddr & ((1 << 48) - 1)) & ~0x3F


def oracle_word_idx(paddr: int) -> int:
    return (paddr >> 3) & 0x7


def oracle_rdata_sel(resp_data: int, paddr: int) -> int:
    return (resp_data >> ((paddr & 0x7) * 8)) & MASK128


def oracle_to_int_data(resp_data: int, size: int, paddr: int, is_sc: bool) -> int:
    """Writeback data [63:0] for ordinary (non-Q) operations."""

    if is_sc:
        return resp_data & MASK64
    sel = oracle_rdata_sel(resp_data, paddr)
    if size == SIZE_B:
        val, bits = sel & 0xFF, 8
    elif size == SIZE_H:
        val, bits = sel & 0xFFFF, 16
    elif size == SIZE_W:
        val, bits = sel & 0xFFFFFFFF, 32
    elif size == SIZE_D:
        val, bits = sel & MASK64, 64
    else:
        return sel & MASK64
    if bits < 64 and (val >> (bits - 1)) & 1:
        return (val | ((MASK64 ^ ((1 << bits) - 1)))) & MASK64
    return val & MASK64


def oracle_to_int_q_halves(resp_data: int, paddr: int) -> tuple[int, int]:
    sel = oracle_rdata_sel(resp_data, paddr)
    return sel & MASK64, (sel >> 64) & MASK64


def dtlb_resp(
    *,
    paddr: int,
    fullva: int,
    pbmt: int = 0,
    miss: int = 0,
    gpaddr: int = 0,
    is_vs_nonleaf: int = 0,
    **exc: int,
) -> DtlbsResponse:
    return DtlbsResponse(
        paddr=paddr,
        gpaddr=gpaddr,
        fullva=fullva,
        pbmt=pbmt,
        miss=miss,
        is_vs_nonleaf=is_vs_nonleaf,
        gpf_ld=exc.get("gpf_ld", 0),
        gpf_st=exc.get("gpf_st", 0),
        pf_ld=exc.get("pf_ld", 0),
        pf_st=exc.get("pf_st", 0),
        af_ld=exc.get("af_ld", 0),
        af_st=exc.get("af_st", 0),
    )


def dcache_resp(
    *,
    data: int = 0,
    id: int = 0,
    miss: int = 0,
    replay: int = 0,
    error: int = 0,
    tl_denied: int = 0,
    tl_corrupt: int = 0,
) -> DcacheResponse:
    return DcacheResponse(
        data=data,
        id=id,
        miss=miss,
        replay=replay,
        error=error,
        tl_denied=tl_denied,
        tl_corrupt=tl_corrupt,
    )


class Trace:
    """Deterministic cycle-level driver over the shared env fixture."""

    def __init__(self, env: Any):
        self.env = env
        self.records: list[Any] = []
        self.base: dict[str, int] = {name: 0 for name in INPUT_PINS if name != "clock"}
        self.base["sbuf_empty"] = 1
        self.base["dcache_req_ready"] = 1

    async def step(self, **updates: int) -> Any:
        values = dict(self.base)
        values.update(updates)
        rec = await self.env.step(values)
        self.records.append(rec)
        return rec

    def harvest(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "accepts": [],
            "dtlb_req": [],
            "dcache_obs": [],
            "dcache_hs": [],
            "to_rob": [],
            "to_int_rf": [],
            "excinfo": [],
            "std_sent": [],
            "feedback_cycles": [],
            "flush_cycles": [],
            "ready_by_cycle": {},
            "outputs": [],
        }
        for local_idx, rec in enumerate(self.records, start=1):
            snap = rec.outputs
            inp = rec.inputs
            cyc = local_idx
            in_ready = logic_int(snap["in_ready"], "in_ready")
            dtlb_v = logic_int(snap["dtlb_req_valid"], "dtlb_req_valid")
            dcv = logic_int(snap["dcache_req_valid"], "dcache_req_valid")
            robv = logic_int(snap["toRob_valid"], "toRob_valid")
            intv = logic_int(snap["toIntRf_valid"], "toIntRf_valid")
            exv = logic_int(snap["excinfo_valid"], "excinfo_valid")
            flv = logic_int(snap["sbuf_flush_valid"], "sbuf_flush_valid")
            fbv = logic_int(snap["feedback_slow_valid"], "feedback_slow_valid")
            out["ready_by_cycle"][cyc] = in_ready
            out["outputs"].append({
                "cycle": cyc,
                "in_ready": in_ready,
                "dtlb_req_valid": dtlb_v,
                "dcache_req_valid": dcv,
                "toRob_valid": robv,
                "toIntRf_valid": intv,
                "excinfo_valid": exv,
                "flush_valid": flv,
                "feedback_valid": fbv,
            })
            if inp.get("in_valid") == 1 and in_ready == 1:
                out["accepts"].append({
                    "cycle": cyc,
                    "fu_op_type": inp.get("in_fuOpType"),
                    "src0": inp.get("in_src0"),
                    "rob_idx_flag": inp.get("in_robIdx_flag"),
                    "rob_idx_value": inp.get("in_robIdx_value"),
                    "rob_idx_is_former": inp.get("in_robIdx_isFormer"),
                    "pdest": inp.get("in_pdest"),
                })
            for lane in (0, 1):
                if inp.get(f"store{lane}_valid") == 1:
                    fu = inp.get(f"store{lane}_fuOpType", 0)
                    out["std_sent"].append({
                        "cycle": cyc,
                        "lane": lane,
                        "uop_idx": (fu >> 7) & 0x3,
                        "src0": inp.get(f"store{lane}_src0"),
                    })
            if dtlb_v:
                ev = extract_fields(snap, _DTLB_REQ_FIELDS)
                ev["cycle"] = cyc
                out["dtlb_req"].append(ev)
            if dcv:
                ev = extract_fields(snap, _DCACHE_REQ_FIELDS)
                ev["cycle"] = cyc
                out["dcache_obs"].append(ev)
                if inp.get("dcache_req_ready") == 1:
                    out["dcache_hs"].append(dict(ev))
            if robv:
                ev = extract_fields(snap, _TO_ROB_FIELDS)
                ev["cycle"] = cyc
                out["to_rob"].append(ev)
            if intv:
                ev = extract_fields(snap, _TO_INT_FIELDS)
                ev["cycle"] = cyc
                out["to_int_rf"].append(ev)
            if exv:
                ev = extract_fields(snap, _EXCINFO_FIELDS)
                ev["cycle"] = cyc
                out["excinfo"].append(ev)
            if fbv:
                out["feedback_cycles"].append(cyc)
            if flv:
                out["flush_cycles"].append(cyc)
        return out


def standard_tx(
    env: Any,
    sta: StaRequest,
    *,
    stds: list[StdRequest] | tuple[StdRequest, ...] = (),
    dtlb: list[DtlbsResponse] | tuple[DtlbsResponse, ...] = (),
    dcache: list[DcacheResponse] | tuple[DcacheResponse, ...] = (),
    dcache_ready: Any = 1,
    max_cycles: int = 80,
):
    return env.execute_transaction(
        sta,
        stds=list(stds),
        dtlb_responses=list(dtlb),
        dcache_responses=list(dcache),
        dcache_ready=dcache_ready,
        max_cycles=max_cycles,
        observe_cycles=2,
    )


def result_events(result: Any) -> dict[str, Any]:
    """Normalise a TransactionResult into the same event vocabulary as Trace."""

    return {
        "accepts": list(result.sta_accept_events),
        "std_sent": list(result.std_sent),
        "dtlb_req": list(result.dtlb_requests),
        "dcache_obs": list(result.dcache_req_observed),
        "dcache_hs": list(result.dcache_req_handshakes),
        "to_rob": list(result.to_rob_events),
        "to_int_rf": list(result.to_int_rf_events),
        "excinfo": list(result.exception_info_events),
        "feedback_cycles": list(result.feedback_slow_valid_cycles),
        "flush_cycles": list(result.flush_sbuffer_valid_cycles),
        "completed": result.completed,
    }


CONTROL_DEFAULTS = {
    "sbuf_empty": 1, "dcache_req_ready": 1, "dcache_block_lr": 0,
    "pmp_ld": 0, "pmp_st": 0, "pmp_mmio": 0,
    "csr_cache_error_enable": 0, "redirect_valid": 0,
    "trigger_update_valid": 0, "trigger_update_addr": 0,
    "trigger_update_matchType": 0, "trigger_update_select": 0,
    "trigger_update_action": 0, "trigger_update_chain": 0,
    "trigger_update_store": 0, "trigger_update_load": 0,
    "trigger_update_tdata2": 0,
    "trigger_enable_0": 0, "trigger_enable_1": 0,
    "trigger_enable_2": 0, "trigger_enable_3": 0,
    "trigger_debug_mode": 0, "trigger_can_raise_bp_exp": 0,
}


def set_controls(env, **overrides):
    levels = dict(CONTROL_DEFAULTS)
    levels.update(overrides)
    env.set_static(**levels)


async def drive_control_cycle(env, **updates):
    values = {name: 0 for name in INPUT_PINS if name != "clock"}
    values.update(env.static_inputs)
    values.update(updates)
    return await env.step(values)


async def program_trigger(env, group, *, match_type=0, select=0, action=1,
                          chain=0, store=1, load=1, tdata2=0):
    await drive_control_cycle(
        env,
        trigger_update_valid=1,
        trigger_update_addr=group,
        trigger_update_matchType=match_type,
        trigger_update_select=select,
        trigger_update_action=action,
        trigger_update_chain=chain,
        trigger_update_store=store,
        trigger_update_load=load,
        trigger_update_tdata2=tdata2,
    )
    await drive_control_cycle(env)


async def pulse_redirect(env):
    env.set_static(redirect_valid=1)
    await drive_control_cycle(env)
    env.set_static(redirect_valid=0)


def run_checks(ut_check, checks):
    """Execute every comparison, recording all cells; re-raise the first failure."""

    first = None
    for cell, expected, actual in checks:
        try:
            ut_check(cell, expected=expected, actual=actual)
        except Exception as exc:  # ScoreboardMismatch or assertion failure
            if first is None:
                first = exc
    if first is not None:
        raise first
