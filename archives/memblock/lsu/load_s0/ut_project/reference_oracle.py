"""Independent cycle-level reference oracle for LoadUnitS0 scenario tests.

All expected values are computed from the documented formulas in
docs/spec/design/LoadUnitS0.md and docs/spec/verification/LoadUnitS0.md using
only the sampled input pins of one rising-edge snapshot.  No DUT output or
internal wire is read to form an expectation.

Basis: inferred (document_mode=derive; no owner-confirmed independent contract).
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from env.monitor import snapshot_value
from transactions import LANE_FIELD_WIDTHS, LANE_NAMES, PIPE_OUT_FIELDS

SOURCES = ("unalign_tail", "replay_hi", "replay_lo", "fast_replay", "ldin")
PRIORITY = ("unalign_tail", "replay_hi", "fast_replay", "replay_lo", "ldin")
UOP_FIELDS = tuple(name for name in PIPE_OUT_FIELDS if name.startswith("uop_"))


@dataclass(frozen=True)
class LaneState:
    valid: int
    bits: Mapping[str, int]


@dataclass(frozen=True)
class InputState:
    tick: int
    reset: int
    dcache_req_ready: int
    lrq_alloc_index: int
    lanes: Mapping[str, LaneState]


def read_input_state(snapshot: Any) -> InputState:
    tick = int(getattr(snapshot, "tick", 0))
    lanes = {}
    for lane in LANE_NAMES:
        bits = {
            name: snapshot_value(snapshot, f"inputs.{lane}.bits.{name}")
            for name in LANE_FIELD_WIDTHS[lane]
        }
        lanes[lane] = LaneState(
            valid=snapshot_value(snapshot, f"inputs.{lane}.valid"),
            bits=MappingProxyType(bits),
        )
    return InputState(
        tick=tick,
        reset=snapshot_value(snapshot, "inputs.reset"),
        dcache_req_ready=snapshot_value(snapshot, "inputs.dcache_req_ready"),
        lrq_alloc_index=snapshot_value(snapshot, "inputs.lrq_alloc_index"),
        lanes=MappingProxyType(lanes),
    )


def ring_greater(a_flag: int, a_value: int, b_flag: int, b_value: int) -> int:
    """Independent ring-age predicate from R-ORDER-YOUNG."""
    return (int(a_flag) ^ int(b_flag) ^ (int(a_value) > int(b_value))) & 1


def gen_vwmask(size: int, vaddr: int) -> int:
    """Independent 16-byte mask formula: base mask shifted by vaddr[3:0]."""
    base = 1 if size == 0 else (3 if size == 1 else (0xF if size == 2 else (0xFF if size == 3 else 0xFFFF)))
    return (base << (vaddr & 0xF)) & 0xFFFF


def sext12(value: int) -> int:
    value &= 0xFFF
    return value - 0x1000 if value & 0x800 else value


def byte_offset(size: int) -> int:
    return (0, 1, 3, 7, 15, 15, 15, 15)[size & 0x7]


def _lane_view(lane: str, state: LaneState, lrq_alloc_index: int) -> dict[str, int]:
    bits = state.bits
    view: dict[str, int] = {}
    if lane == "ldin":
        fu = bits["fuOpType"]
        imm = sext12(bits["imm"])
        src0 = bits["src_0"]
        vaddr = ((src0 & ((1 << 50) - 1)) + imm) & ((1 << 50) - 1)
        fullva = (src0 + imm) & ((1 << 64) - 1)
        size = (fu >> 1) & 0x7
        view.update({
            "entrance": 0x40,
            "accessType_instrType": 4 if (fu & 1) else 1,
            "accessType_pftType": 2 | (1 if fu == 1 else 0),
            "accessType_pftCoh": 1 if fu == 5 else 0,
            "uop_exceptionVec_23": 0,
            "uop_exceptionVec_19": 0,
            "uop_exceptionVec_15": 0,
            "uop_exceptionVec_7": 0,
            "uop_exceptionVec_6": 0,
            "uop_isRVC": bits["isRVC"],
            "uop_ftqPtr_flag": bits["ftqIdx_flag"],
            "uop_ftqPtr_value": bits["ftqIdx_value"],
            "uop_ftqOffset": bits["ftqOffset"],
            "uop_fuOpType": fu,
            "uop_rfWen": bits["rfWen"],
            "uop_fpWen": bits["fpWen"],
            "uop_vecWen": bits["vecWen"],
            "uop_v0Wen": bits["v0Wen"],
            "uop_pdest": bits["pdest"],
            "uop_robIdx_flag": bits["robIdx_flag"],
            "uop_robIdx_value": bits["robIdx_value"],
            "uop_robIdx_isFormer": bits["robIdx_isFormer"],
            "uop_storeSetHit": bits["storeSetHit"],
            "uop_waitSqIdx_first_flag": bits["waitSqIdx_first_flag"],
            "uop_waitSqIdx_second_flag": bits["waitSqIdx_second_flag"],
            "uop_waitSqIdx_value": bits["waitSqIdx_value"],
            "uop_loadWaitBit": bits["loadWaitBit"],
            "uop_loadWaitStrict": bits["loadWaitStrict"],
            "uop_lqIdx_flag": bits["lqIdx_flag"],
            "uop_lqIdx_value": bits["lqIdx_value"],
            "uop_sqIdx_first_flag": bits["sqIdx_first_flag"],
            "uop_sqIdx_second_flag": bits["sqIdx_second_flag"],
            "uop_sqIdx_value": bits["sqIdx_value"],
            "vaddr": vaddr,
            "fullva": fullva,
            "size": size,
            "mask": 0 if (fu & 1) else gen_vwmask(size, vaddr),
            "paddr": 0,
            "noQuery": 1 if fu == 1 else 0,
            "mshrId": 0,
            "replayQueueIdx": lrq_alloc_index,
            "uncacheReplay": 0,
            "ncReplay": 0,
        })
        return view

    for name in UOP_FIELDS:
        view[name] = bits[name]
    view["vaddr"] = bits["vaddr"]
    view["fullva"] = bits["fullva"]
    view["mask"] = bits["mask"]
    view["mshrId"] = bits["mshrId"]
    view["replayQueueIdx"] = bits["replayQueueIdx"]
    view["uncacheReplay"] = bits["uncacheReplay"]
    view["ncReplay"] = bits["ncReplay"]
    if lane == "unalign_tail":
        view.update({
            "entrance": 0x01,
            "accessType_instrType": bits["accessType_instrType"],
            "accessType_pftType": bits["accessType_pftType"],
            "accessType_pftCoh": bits["accessType_pftCoh"],
            "size": 4,
            "paddr": bits["paddr"],
            "noQuery": 0,
        })
    elif lane == "replay":
        is_hi = bool(bits["entrance"] & 0x02)
        view.update({
            "entrance": 0x02 if is_hi else 0x08,
            "accessType_instrType": bits["accessType_instrType"],
            "accessType_pftType": 0,
            "accessType_pftCoh": 0,
            "size": bits["size"],
            "paddr": 0,
            "noQuery": bits["uncacheReplay"],
        })
    elif lane == "fast_replay":
        raw_entrance = bits["entrance"]
        view.update({
            "entrance": (raw_entrance & 0xF8) | ((raw_entrance & 0x07) | 0x04),
            "accessType_instrType": bits["accessType_instrType"],
            "accessType_pftType": bits["accessType_pftType"],
            "accessType_pftCoh": bits["accessType_pftCoh"],
            "size": bits["size"],
            "paddr": bits["paddr"],
            "noQuery": 1,
        })
    else:
        raise ValueError(f"unknown lane {lane}")
    return view


def _default_view() -> dict[str, int]:
    view = {name: 0 for name in PIPE_OUT_FIELDS}
    view.update({"entrance": 0x80, "accessType_instrType": 4, "noQuery": 1})
    return view


@dataclass(frozen=True)
class ModelResult:
    state: InputState
    replay_hi_valid: int
    replay_lo_valid: int
    arb_valid: int
    arb_source: str | None
    pipe_in_valid: int
    replay_is_lo_prio: int
    ring_is_younger: int | None
    first_issue: int
    always_unalign: int
    no_align_check: int
    up_bound: int
    cross_bank: int
    align_bit: int
    is128_req: int
    tile_expected: Mapping[str, int | None]
    # Derived observation classes exposed for coverage sampling (same formulas).
    arb_view: Mapping[str, int]
    bound_vaddr: int
    bound_size: int
    instr_type: int
    instr_type_bit2: int
    pft_type_bit0: int
    pft_type_bit1: int
    pft_coh: int
    uncache_replay: int
    forward_dchannel: int
    tlb_fu_op_type: int
    in1_ready: int
    need0: int
    need1: int
    need2: int
    need3: int
    need_scalar: int
    need_any: int
    nonscalar_accepted: int

    @property
    def expected(self) -> Mapping[str, int | None]:
        return self.tile_expected


def compute_cycle(snapshot: Any) -> ModelResult:
    state = read_input_state(snapshot)
    lanes = state.lanes
    unalign = lanes["unalign_tail"]
    replay = lanes["replay"]
    fast = lanes["fast_replay"]
    ldin = lanes["ldin"]

    out_ready = state.dcache_req_ready
    unalign_valid = unalign.valid
    replay_entrance_bit1 = (replay.bits["entrance"] >> 1) & 1
    replay_hi_valid = replay.valid & replay_entrance_bit1
    ring_younger = None
    replay_is_lo = (~replay_entrance_bit1) & 1
    if ldin.valid:
        ring_younger = ring_greater(
            replay.bits["uop_lqIdx_flag"],
            replay.bits["uop_lqIdx_value"],
            ldin.bits["lqIdx_flag"],
            ldin.bits["lqIdx_value"],
        )
        replay_is_lo = (~replay_entrance_bit1) & (1 ^ ring_younger) & 1
    replay_lo_valid = replay.valid & replay_is_lo
    fast_valid = fast.valid
    ldin_valid = ldin.valid

    in0_ready = out_ready
    in1_ready = (1 - unalign_valid) & out_ready
    in2_ready = (1 - (unalign_valid | replay_hi_valid)) & out_ready
    in3_ready = (1 - (unalign_valid | replay_hi_valid | fast_valid)) & out_ready
    in5_ready = (1 - (unalign_valid | replay_hi_valid | fast_valid | replay_lo_valid)) & out_ready

    valid_by_source = {
        "unalign_tail": unalign_valid,
        "replay_hi": replay_hi_valid,
        "fast_replay": fast_valid,
        "replay_lo": replay_lo_valid,
        "ldin": ldin_valid,
    }
    arb_source = None
    for source in PRIORITY:
        if valid_by_source[source]:
            arb_source = source
            break
    arb_valid = 1 if arb_source is not None else 0

    views = {
        "unalign_tail": _lane_view("unalign_tail", unalign, state.lrq_alloc_index),
        "replay_hi": _lane_view("replay", replay, state.lrq_alloc_index),
        "replay_lo": _lane_view("replay", replay, state.lrq_alloc_index),
        "fast_replay": _lane_view("fast_replay", fast, state.lrq_alloc_index),
        "ldin": _lane_view("ldin", ldin, state.lrq_alloc_index),
    }
    arb_view = views[arb_source] if arb_source is not None else _default_view()
    pipe_in_valid = arb_valid & out_ready

    first_issue = in5_ready & ldin_valid
    always_unalign = in0_ready & unalign_valid
    instr_type = arb_view["accessType_instrType"]
    instr_type_bit2 = (instr_type >> 2) & 1
    no_align_check = always_unalign | instr_type_bit2

    if replay_hi_valid:
        bound_view = views["replay_hi"]
    elif fast_valid:
        bound_view = views["fast_replay"]
    elif replay_lo_valid:
        bound_view = views["replay_lo"]
    else:
        bound_view = views["ldin"]
    bound_size = bound_view["size"]
    bound_vaddr = bound_view["vaddr"]
    up_bound = (byte_offset(bound_size) + (bound_vaddr & 0xF)) & 0x1F
    cross_bank = int((not no_align_check) and bool(up_bound & 0x10))
    aligned = (
        bound_size == 0
        or (bound_size == 1 and (bound_vaddr & 0x1) == 0)
        or (bound_size == 2 and (bound_vaddr & 0x3) == 0)
        or (bound_size == 3 and (bound_vaddr & 0x7) == 0)
        or (bound_size >= 4 and (bound_vaddr & 0xF) == 0)
    )
    align_bit = int((not always_unalign) and (bool(no_align_check) or aligned))
    if unalign_valid:
        is128 = 1
    else:
        is128 = int(
            (not no_align_check)
            and not bool(up_bound & 0x10)
            and not bool(bound_vaddr & 0x8)
            and bool(up_bound & 0x8)
        )

    expected: dict[str, int | None] = {}
    expected["ready.unalign_tail"] = in0_ready
    expected["ready.replay"] = None if not replay.valid else int(
        (replay_entrance_bit1 & in1_ready) | (replay_is_lo & in3_ready)
    )
    expected["ready.fast_replay"] = in2_ready
    expected["ready.ldin"] = in5_ready

    pipe_valid_expected = 0 if state.reset else pipe_in_valid
    expected["pipe_out.valid"] = pipe_valid_expected
    if pipe_valid_expected:
        for name in PIPE_OUT_FIELDS:
            if name == "align":
                expected[f"pipe_out.bits.{name}"] = align_bit
            elif name == "unalignHead":
                expected[f"pipe_out.bits.{name}"] = cross_bank
            else:
                expected[f"pipe_out.bits.{name}"] = arb_view[name]
    else:
        for name in PIPE_OUT_FIELDS:
            expected[f"pipe_out.bits.{name}"] = None

    expected["is128_req"] = is128

    tlb_valid = (unalign_valid | replay_hi_valid | replay_lo_valid | ldin_valid) & out_ready
    if unalign_valid:
        tlb_vaddr = views["unalign_tail"]["vaddr"]
    elif replay_hi_valid:
        tlb_vaddr = views["replay_hi"]["vaddr"]
    elif replay_lo_valid:
        tlb_vaddr = views["replay_lo"]["vaddr"]
    else:
        tlb_vaddr = views["ldin"]["vaddr"]
    if unalign_valid:
        tlb_fu = unalign.bits["uop_fuOpType"] & 0x7F
    elif replay_hi_valid:
        tlb_fu = replay.bits["uop_fuOpType"] & 0x7F
    elif replay_lo_valid:
        tlb_fu = replay.bits["uop_fuOpType"] & 0x7F
    else:
        tlb_fu = ldin.bits["fuOpType"] & 0x7F
    is_write_prefetch = instr_type_bit2 & arb_view["accessType_pftCoh"]
    expected["tlb_req.valid"] = tlb_valid
    if tlb_valid:
        expected["tlb_req.bits.vaddr"] = tlb_vaddr
        expected["tlb_req.bits.fullva"] = arb_view["fullva"]
        expected["tlb_req.bits.checkfullva"] = first_issue
        expected["tlb_req.bits.cmd"] = is_write_prefetch
        expected["tlb_req.bits.hyperinst"] = ((tlb_fu >> 6) & 1) & (1 - (tlb_fu & 1))
        expected["tlb_req.bits.hlvx"] = (
            ((tlb_fu >> 6) & 1) & ((tlb_fu >> 5) & 1) & (1 - (tlb_fu & 1))
        )
        expected["tlb_req.bits.kill"] = arb_view["noQuery"]
        expected["tlb_req.bits.fromHwPrefetch"] = instr_type_bit2 & (
            1 - ((arb_view["accessType_pftType"] >> 1) & 1)
        )
        expected["tlb_req.bits.no_translate"] = arb_view["noQuery"]
        expected["tlb_req.bits.debug_robIdx_flag"] = arb_view["uop_robIdx_flag"]
        expected["tlb_req.bits.debug_robIdx_value"] = arb_view["uop_robIdx_value"]
        expected["tlb_req.bits.debug_robIdx_isFormer"] = arb_view["uop_robIdx_isFormer"]
    else:
        for name in (
            "vaddr", "fullva", "checkfullva", "cmd", "hyperinst", "hlvx", "kill",
            "fromHwPrefetch", "no_translate", "debug_robIdx_flag",
            "debug_robIdx_value", "debug_robIdx_isFormer",
        ):
            expected[f"tlb_req.bits.{name}"] = None

    dcache_suppress = (instr_type_bit2 & (arb_view["accessType_pftType"] & 1)) | arb_view["uncacheReplay"]
    dcache_valid = arb_valid & (1 - int(bool(dcache_suppress)))
    expected["dcache_req.valid"] = dcache_valid
    if dcache_valid:
        expected["dcache_req.bits.cmd"] = (2 | is_write_prefetch) if instr_type_bit2 else 0
        expected["dcache_req.bits.vaddr"] = arb_view["vaddr"]
        expected["dcache_req.bits.vaddr_dup"] = arb_view["vaddr"]
        expected["dcache_req.bits.mask"] = arb_view["mask"]
        expected["dcache_req.bits.instrtype"] = 3 if instr_type_bit2 else 0
        expected["dcache_req.bits.lqIdx_flag"] = arb_view["uop_lqIdx_flag"]
        expected["dcache_req.bits.lqIdx_value"] = arb_view["uop_lqIdx_value"]
    else:
        for name in ("cmd", "vaddr", "vaddr_dup", "mask", "instrtype", "lqIdx_flag", "lqIdx_value"):
            expected[f"dcache_req.bits.{name}"] = None

    expected["sq_sb_forward_req.valid"] = arb_valid
    if arb_valid:
        for out_name, src_name in (
            ("vaddr", "vaddr"),
            ("sqIdx_first_flag", "uop_sqIdx_first_flag"),
            ("sqIdx_second_flag", "uop_sqIdx_second_flag"),
            ("sqIdx_value", "uop_sqIdx_value"),
            ("size", "size"),
            ("loadWaitBit", "uop_loadWaitBit"),
            ("loadWaitStrict", "uop_loadWaitStrict"),
            ("waitSqIdx_first_flag", "uop_waitSqIdx_first_flag"),
            ("waitSqIdx_second_flag", "uop_waitSqIdx_second_flag"),
            ("waitSqIdx_value", "uop_waitSqIdx_value"),
        ):
            expected[f"sq_sb_forward_req.bits.{out_name}"] = arb_view[src_name]
    else:
        for name in (
            "vaddr", "sqIdx_first_flag", "sqIdx_second_flag", "sqIdx_value", "size",
            "loadWaitBit", "loadWaitStrict", "waitSqIdx_first_flag",
            "waitSqIdx_second_flag", "waitSqIdx_value",
        ):
            expected[f"sq_sb_forward_req.bits.{name}"] = None

    gate_hi = in1_ready & replay_hi_valid
    uncache_fwd = gate_hi & replay.bits["uncacheReplay"]
    dcache_fwd = gate_hi & replay.bits["forwardDChannel"]
    expected["uncache_forward_req.valid"] = uncache_fwd
    expected["uncache_forward_req.bits.vaddr"] = arb_view["vaddr"] if uncache_fwd else None
    expected["mshr_forward_req.valid"] = dcache_fwd
    expected["mshr_forward_req.bits.mshrId"] = arb_view["mshrId"] if dcache_fwd else None
    expected["tld_forward_req.valid"] = dcache_fwd
    expected["tld_forward_req.bits.mshrId"] = arb_view["mshrId"] if dcache_fwd else None
    expected["uncache_bypass_req.valid"] = uncache_fwd
    if uncache_fwd:
        expected["uncache_bypass_req.bits.lqIdx_flag"] = replay.bits["uop_lqIdx_flag"]
        expected["uncache_bypass_req.bits.lqIdx_value"] = replay.bits["uop_lqIdx_value"]
        expected["uncache_bypass_req.bits.isNCReplay"] = (
            replay.bits["uncacheReplay"] & replay.bits["ncReplay"]
        )
        expected["uncache_bypass_req.bits.isMMIOReplay"] = (
            replay.bits["uncacheReplay"] & (1 - replay.bits["ncReplay"])
        )
    else:
        for name in ("lqIdx_flag", "lqIdx_value", "isNCReplay", "isMMIOReplay"):
            expected[f"uncache_bypass_req.bits.{name}"] = None

    need0 = always_unalign & (unalign.bits["accessType_instrType"] & 1)
    need1 = gate_hi & (replay.bits["accessType_instrType"] & 1)
    need2 = in2_ready & fast_valid & (fast.bits["accessType_instrType"] & 1)
    need3 = in3_ready & replay_lo_valid & (replay.bits["accessType_instrType"] & 1)
    need_scalar = first_issue & (1 - (ldin.bits["fuOpType"] & 1))
    acc0 = always_unalign
    acc1 = in1_ready & replay_hi_valid
    acc2 = in2_ready & fast_valid
    acc3 = in3_ready & replay_lo_valid
    acc_scalar = first_issue
    need_any = int(bool(need0 or need1 or need2 or need3 or need_scalar))
    nonscalar_accepted = int(
        (bool(acc0) and not need0)
        or (bool(acc1) and not need1)
        or (bool(acc2) and not need2)
        or (bool(acc3) and not need3)
        or (bool(acc_scalar) and not need_scalar)
    )
    wake_valid = int(bool(need0 or need1 or need2 or need3 or need_scalar) and not cross_bank)
    expected["wakeup.valid"] = wake_valid
    if wake_valid:
        if need0:
            expected["wakeup.bits.rfWen"] = unalign.bits["uop_rfWen"]
            expected["wakeup.bits.fpWen"] = unalign.bits["uop_fpWen"]
            expected["wakeup.bits.pdest"] = unalign.bits["uop_pdest"]
        elif need1:
            expected["wakeup.bits.rfWen"] = replay.bits["uop_rfWen"]
            expected["wakeup.bits.fpWen"] = replay.bits["uop_fpWen"]
            expected["wakeup.bits.pdest"] = replay.bits["uop_pdest"]
        elif need2:
            expected["wakeup.bits.rfWen"] = fast.bits["uop_rfWen"]
            expected["wakeup.bits.fpWen"] = fast.bits["uop_fpWen"]
            expected["wakeup.bits.pdest"] = fast.bits["uop_pdest"]
        elif need3:
            expected["wakeup.bits.rfWen"] = replay.bits["uop_rfWen"]
            expected["wakeup.bits.fpWen"] = replay.bits["uop_fpWen"]
            expected["wakeup.bits.pdest"] = replay.bits["uop_pdest"]
        else:
            expected["wakeup.bits.rfWen"] = ldin.bits["rfWen"]
            expected["wakeup.bits.fpWen"] = ldin.bits["fpWen"]
            expected["wakeup.bits.pdest"] = ldin.bits["pdest"]
    else:
        for name in ("rfWen", "fpWen", "pdest"):
            expected[f"wakeup.bits.{name}"] = None

    lrq_valid = first_issue & (1 - (ldin.bits["fuOpType"] & 1))
    expected["lrq_alloc.valid"] = lrq_valid
    if lrq_valid:
        expected["lrq_alloc.bits.robIdx_flag"] = ldin.bits["robIdx_flag"]
        expected["lrq_alloc.bits.robIdx_value"] = ldin.bits["robIdx_value"]
        expected["lrq_alloc.bits.robIdx_isFormer"] = ldin.bits["robIdx_isFormer"]
        expected["lrq_alloc.bits.lqIdx_flag"] = ldin.bits["lqIdx_flag"]
        expected["lrq_alloc.bits.lqIdx_value"] = ldin.bits["lqIdx_value"]
    else:
        for name in ("robIdx_flag", "robIdx_value", "robIdx_isFormer", "lqIdx_flag", "lqIdx_value"):
            expected[f"lrq_alloc.bits.{name}"] = None

    return ModelResult(
        state=state,
        replay_hi_valid=replay_hi_valid,
        replay_lo_valid=replay_lo_valid,
        arb_valid=arb_valid,
        arb_source=arb_source,
        pipe_in_valid=pipe_in_valid,
        replay_is_lo_prio=replay_is_lo,
        ring_is_younger=ring_younger,
        first_issue=first_issue,
        always_unalign=always_unalign,
        no_align_check=no_align_check,
        up_bound=up_bound,
        cross_bank=cross_bank,
        align_bit=align_bit,
        is128_req=is128,
        tile_expected=MappingProxyType(expected),
        arb_view=MappingProxyType(dict(arb_view)),
        bound_vaddr=bound_vaddr,
        bound_size=bound_size,
        instr_type=instr_type,
        instr_type_bit2=instr_type_bit2,
        pft_type_bit0=arb_view["accessType_pftType"] & 1,
        pft_type_bit1=(arb_view["accessType_pftType"] >> 1) & 1,
        pft_coh=arb_view["accessType_pftCoh"],
        uncache_replay=arb_view["uncacheReplay"],
        forward_dchannel=replay.bits["forwardDChannel"],
        tlb_fu_op_type=tlb_fu,
        in1_ready=in1_ready,
        need0=need0,
        need1=need1,
        need2=need2,
        need3=need3,
        need_scalar=need_scalar,
        need_any=need_any,
        nonscalar_accepted=nonscalar_accepted,
    )


def check_snapshot(snapshot: Any, model: ModelResult, prefixes: tuple[str, ...] | None = None) -> None:
    """Compare requested output fields of one snapshot against the oracle."""
    tick = int(getattr(snapshot, "tick", 0))
    for path, expected in model.expected.items():
        if expected is None:
            continue
        if prefixes is not None and not any(path == p or path.startswith(p + ".") or path.startswith(p) for p in prefixes):
            continue
        actual = snapshot_value(snapshot, f"outputs.{path}")
        if actual != expected:
            raise AssertionError(
                f"tick {tick}: {path} expected {expected:#x}, actual {actual:#x} "
                f"(arb_source={model.arb_source}, inputs={_summary_inputs(model.state)})"
            )


def _summary_inputs(state: InputState) -> str:
    parts = [f"ready={state.dcache_req_ready}", f"reset={state.reset}"]
    for lane in LANE_NAMES:
        st = state.lanes[lane]
        parts.append(f"{lane}.valid={st.valid}")
    return ",".join(parts)


def check_snapshots(snapshots: list[Any], prefixes: tuple[str, ...] | None = None) -> list[ModelResult]:
    models = []
    for snapshot in snapshots:
        model = compute_cycle(snapshot)
        check_snapshot(snapshot, model, prefixes)
        models.append(model)
    return models


def check_perf(snapshots: list[Any], *, skip_post_reset: int = 2) -> None:
    """Compare perf_0/1 (2-flop delay) on snapshots with known history."""
    prev_model: ModelResult | None = None
    last_reset_tick: int | None = None
    for snapshot in snapshots:
        tick = int(getattr(snapshot, "tick", 0))
        model = compute_cycle(snapshot)
        if model.state.reset:
            last_reset_tick = tick
        prev_events_known = prev_model is not None
        if last_reset_tick is not None and tick <= last_reset_tick + skip_post_reset:
            prev_events_known = False
        if prev_events_known:
            prev_state = prev_model.state
            pipe_event = prev_model.pipe_in_valid
            bp_event = prev_model.arb_valid & (1 - prev_state.dcache_req_ready)
            actual0 = snapshot_value(snapshot, "outputs.perf.perf_0")
            actual1 = snapshot_value(snapshot, "outputs.perf.perf_1")
            if actual0 != pipe_event:
                raise AssertionError(
                    f"tick {tick}: perf_0 expected {pipe_event} (two-cycle delayed pipeIn_valid), actual {actual0}"
                )
            if actual1 != bp_event:
                raise AssertionError(
                    f"tick {tick}: perf_1 expected {bp_event} (two-cycle delayed backpressure event), actual {actual1}"
                )
        prev_model = model


def compare_fields(snapshots: list[Any], expected_by_path: Mapping[str, int]) -> None:
    """Check fixed expected values at specific output paths (last snapshot)."""
    snapshot = snapshots[-1]
    tick = int(getattr(snapshot, "tick", 0))
    for path, expected in expected_by_path.items():
        actual = snapshot_value(snapshot, f"outputs.{path}")
        if actual != expected:
            raise AssertionError(f"tick {tick}: {path} expected {expected:#x}, actual {actual:#x}")
