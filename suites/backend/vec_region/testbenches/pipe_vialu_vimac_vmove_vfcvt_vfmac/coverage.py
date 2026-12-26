"""Functional coverage model for IssuePipeVialuVimacVmoveVfcvtVfmac.

Coverage points are associated with design checkpoints via the leading [CK-...]
markers in each CoverPointDef description, per guide_doc/ut_coverage.md.  Sampling
is performed from actual DUT snapshots in the test environment/checker path; no
coverage counter implies functional correctness by itself.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef

PIPE_GROUP = CoverGroupDef(
    "pipe_control",
    (
        CoverPointDef(
            "in_valid", {"idle": Bin.values(0), "active": Bin.values(1)},
            goal=80.0,
            description="[CK-PIPE] in_is0Next_valid observed at rising edge",
        ),
        CoverPointDef(
            "ex0_valid", {"idle": Bin.values(0), "valid": Bin.values(1)},
            goal=80.0,
            description="[CK-PIPE] out_ex0_valid observed at rising edge",
        ),
        CoverPointDef(
            "latency", {f"lat{l}": Bin.values(l) for l in range(8)},
            goal=80.0,
            description="[CK-PIPE, CK-WAKEUP] latency field of observed uop",
        ),
        CoverPointDef(
            "flush_level", {"l0": Bin.values(0), "l1": Bin.values(1)},
            goal=80.0,
            description="[CK-FLUSH] in_flush_bits_level when flush asserted",
        ),
        CoverPointDef(
            "flush_former",
            {"f0": Bin.values(0), "f1": Bin.values(1)},
            goal=80.0,
            description="[CK-FLUSH] in_flush_bits_robIdx_isFormer when flush asserted",
        ),
        CoverPointDef(
            "flush_outcome",
            {"none": Bin.values(0), "cancel": Bin.values(1), "keep": Bin.values(2)},
            goal=80.0,
            description="[CK-FLUSH] independent observer classification of flush effect",
        ),
        CoverPointDef(
            "reset_phase",
            {"none": Bin.values(0), "asserted": Bin.values(1), "recovered": Bin.values(2)},
            goal=80.0,
            description="[CK-RESET] reset phase classification sampled from active stimuli",
        ),
    ),
    goal=80.0,
    description="[CK-PIPE, CK-FLUSH, CK-RESET] pipeline/control observation bins",
)

READ_IMM_GROUP = CoverGroupDef(
    "read_imm_bypass",
    (
        CoverPointDef(
            "fp_ren", {"off": Bin.values(0), "on": Bin.values(1)},
            goal=80.0,
            description="[CK-READ-ADDR] out_is1FpRdAddrNext_0_ren observed",
        ),
        CoverPointDef(
            "vp_ren",
            {"vp0": Bin.values(1), "vp1": Bin.values(2), "vp2": Bin.values(4), "multi": Bin.values(7), "none": Bin.values(0)},
            goal=80.0,
            description="[CK-READ-ADDR] vector read ren bitmask observed",
        ),
        CoverPointDef(
            "v0vl_ren",
            {"vl": Bin.values(1), "v0": Bin.values(2), "both": Bin.values(3), "none": Bin.values(0)},
            goal=80.0,
            description="[CK-READ-ADDR] v0/vl read enable observed",
        ),
        CoverPointDef(
            "imm_vsew", {"s0": Bin.values(0), "s1": Bin.values(1), "s2": Bin.values(2), "s3": Bin.values(3)},
            goal=80.0,
            description="[CK-IMM] vsew used for immediate extension",
        ),
        CoverPointDef(
            "imm_kind",
            {"sign": Bin.values(0), "zero": Bin.values(1), "unmatched": Bin.values(2)},
            goal=80.0,
            description="[CK-IMM] immediate extension sign/zero/unmatched classification",
        ),
        CoverPointDef(
            "imm_imm",
            {"zero": Bin.values(0), "pos": Bin.values(1), "neg": Bin.values(2)},
            goal=80.0,
            description="[CK-IMM] immediate sign/value class",
        ),
        CoverPointDef(
            "srcsel",
            {"rd0": Bin.values(0), "rd1": Bin.values(1), "rd2": Bin.values(2), "imm0": Bin.values(3), "imm1": Bin.values(4), "imm2": Bin.values(5)},
            goal=80.0,
            description="[CK-IMM] source register/immediate selection class observed",
        ),
        CoverPointDef(
            "bypass_delay", {f"d{d}": Bin.values(d) for d in range(4)},
            goal=80.0,
            description="[CK-BYPASS] bypassDelay observed for a source",
        ),
        CoverPointDef(
            "bypass_source", {f"src{i}": Bin.values(i) for i in range(8)},
            goal=80.0,
            description="[CK-BYPASS] bypassSource index[2:0] observed",
        ),
        CoverPointDef(
            "bypass_ren",
            {"none": Bin.values(0), "gp": Bin.values(1), "fp": Bin.values(2), "vp": Bin.values(3)},
            goal=80.0,
            description="[CK-BYPASS] source read-enable class observed",
        ),
        CoverPointDef(
            "src12rev", {"normal": Bin.values(0), "swap": Bin.values(1)},
            goal=80.0,
            description="[CK-BYPASS] src12Rev observation",
        ),
    ),
    goal=80.0,
    description="[CK-READ-ADDR, CK-IMM, CK-BYPASS] read/immediate/bypass bins",
)

DISPATCH_EXEC_GROUP = CoverGroupDef(
    "dispatch_exec",
    (
        CoverPointDef(
            "unit",
            {"alu": Bin.values(1), "mac": Bin.values(2), "move": Bin.values(4), "cvt": Bin.values(8), "fmac": Bin.values(16), "multi": Bin.values(31)},
            goal=80.0,
            description="[CK-DISPATCH] dispatched unit selection class",
        ),
        CoverPointDef(
            "exec_latency", {f"l{l}": Bin.values(l) for l in range(4)},
            goal=80.0,
            description="[CK-DISPATCH, CK-EXEC-VIALU, CK-EXEC-VIMAC, CK-EXEC-VCVT, CK-EXEC-VFMAC] result latency class",
        ),
        CoverPointDef(
            "alu_class",
            {"add": Bin.values(0), "sub": Bin.values(1), "sat": Bin.values(2), "cmp": Bin.values(3), "shift": Bin.values(4), "ext": Bin.values(5), "other": Bin.values(6)},
            goal=80.0,
            description="[CK-EXEC-VIALU] vector integer ALU operation class",
        ),
        CoverPointDef(
            "mac_class",
            {"mul": Bin.values(0), "macc": Bin.values(1), "fixp": Bin.values(2), "widen": Bin.values(3), "other": Bin.values(4)},
            goal=80.0,
            description="[CK-EXEC-VIMAC] vector MAC operation class",
        ),
        CoverPointDef(
            "move_class",
            {"vec": Bin.values(0), "int": Bin.values(1), "fp16": Bin.values(2), "fp32": Bin.values(3), "fp64": Bin.values(4)},
            goal=80.0,
            description="[CK-EXEC-VMOVE] VMove operation/width class",
        ),
        CoverPointDef(
            "cvt_class",
            {"widen": Bin.values(0), "narrow": Bin.values(1), "int_fp": Bin.values(2), "fp_int": Bin.values(3), "other": Bin.values(4)},
            goal=80.0,
            description="[CK-EXEC-VCVT] vector conversion operation class",
        ),
        CoverPointDef(
            "fmac_class",
            {"add": Bin.values(0), "mul": Bin.values(1), "fma": Bin.values(2), "sub": Bin.values(3), "other": Bin.values(4)},
            goal=80.0,
            description="[CK-EXEC-VFMAC] vector floating operation class",
        ),
        CoverPointDef(
            "vxsat",
            {"clear": Bin.values(0), "set": Bin.values(1)},
            goal=80.0,
            description="[CK-EXEC-VIALU, CK-EXEC-VIMAC] observed vxsat aggregate",
        ),
        CoverPointDef(
            "fflags",
            {"none": Bin.values(0), "nv": Bin.values(1), "dz": Bin.values(2), "of": Bin.values(3), "uf": Bin.values(4), "nx": Bin.values(5), "multi": Bin.values(6)},
            goal=80.0,
            description="[CK-EXEC-VCVT, CK-EXEC-VFMAC] observed fflags class",
        ),
    ),
    goal=80.0,
    description="[CK-DISPATCH, CK-EXEC-VIALU, CK-EXEC-VIMAC, CK-EXEC-VMOVE, CK-EXEC-VCVT, CK-EXEC-VFMAC] dispatch and execution bins",
)

WB_MERGE_GROUP = CoverGroupDef(
    "writeback_merge",
    (
        CoverPointDef(
            "mask_vm", {"masked": Bin.values(0), "all": Bin.values(1)},
            goal=80.0,
            description="[CK-MERGE] vector mask mode observed",
        ),
        CoverPointDef(
            "vta_vma",
            {"00": Bin.values(0), "01": Bin.values(1), "10": Bin.values(2), "11": Bin.values(3)},
            goal=80.0,
            description="[CK-MERGE] vta/vma combination observed",
        ),
        CoverPointDef(
            "mask_pattern",
            {"all0": Bin.values(0), "all1": Bin.values(1), "mixed": Bin.values(2)},
            goal=80.0,
            description="[CK-MERGE] v0/mask pattern class observed",
        ),
        CoverPointDef(
            "wb_valid", {"none": Bin.values(0), "valid": Bin.values(1)},
            goal=80.0,
            description="[CK-WRITEBACK] out_robWbNext_valid observed",
        ),
        CoverPointDef(
            "wb_chan",
            {"none": Bin.values(0), "gp": Bin.values(1), "fp": Bin.values(2), "vp": Bin.values(4), "v0": Bin.values(8), "multi": Bin.values(16)},
            goal=80.0,
            description="[CK-WRITEBACK] active writeback channels observed",
        ),
        CoverPointDef(
            "wb_collision",
            {"none": Bin.values(0), "two_stages": Bin.values(1), "multi_unit": Bin.values(2)},
            goal=80.0,
            description="[CK-WRITEBACK] simultaneous result collision class observed",
        ),
        CoverPointDef(
            "wake_delay", {f"d{d}": Bin.values(d) for d in range(4)},
            goal=80.0,
            description="[CK-WAKEUP] observed wakeup delay/pipeline match class",
        ),
        CoverPointDef(
            "wake_suppress",
            {"none": Bin.values(0), "fu23": Bin.values(1), "fu25": Bin.values(2), "vpwen0": Bin.values(3)},
            goal=80.0,
            description="[CK-WAKEUP] wakeup suppression cause observed",
        ),
        CoverPointDef(
            "wake_collision", {"none": Bin.values(0), "collision": Bin.values(1)},
            goal=80.0,
            description="[CK-WAKEUP] multiple wakeup terms observed in same cycle",
        ),
        CoverPointDef(
            "resp_is0",
            {"none": Bin.values(0), "fail": Bin.values(1)},
            goal=80.0,
            description="[CK-RESPONSE] out_is0Resp_fail observed; out_is0Resp_success is contract-constant 0",
        ),
        CoverPointDef(
            "resp_is1",
            {"none": Bin.values(0), "fail": Bin.values(1), "success": Bin.values(2)},
            goal=80.0,
            description="[CK-RESPONSE] out_is1Resp_fail/success observed; fail and success are mutually exclusive by is2Next_valid gating",
        ),
    ),
    goal=80.0,
    description="[CK-MERGE, CK-WRITEBACK, CK-WAKEUP, CK-RESPONSE] merge/writeback/wakeup/response bins",
)

PARAM_GROUP = CoverGroupDef(
    "param_build",
    (
        CoverPointDef(
            "build_identity",
            {"checked": Bin.values(1)},
            goal=80.0,
            description="[CK-PARAM] build receipt identity checked against inventory",
        ),
    ),
    goal=80.0,
    description="[CK-PARAM] fixed-parameter build identity check",
)

GROUPS = [
    PIPE_GROUP,
    READ_IMM_GROUP,
    DISPATCH_EXEC_GROUP,
    WB_MERGE_GROUP,
    PARAM_GROUP,
]

# Explicit sampling conditions and comparison locations (guide_doc/ut_coverage.md).
# Each sample is taken from the same immutable DUT snapshot/transaction already
# checked by the corresponding matrix unit; idle cycles never count as accepted
# transactions.
SAMPLE_CONDITIONS = {
    "pipe_control.in_valid": "sample every rising edge after reset release from driven in_is0Next_valid; compared in CK-PIPE",
    "pipe_control.ex0_valid": "sample every rising edge from out_ex0_valid; compared in CK-PIPE payload/valid checks",
    "pipe_control.latency": "sample only for an observed valid uop (in_is0Next_valid or out_robWbNext_valid); compared in CK-PIPE/CK-WAKEUP",
    "pipe_control.flush_level/former/outcome": "sample only when an in-flight uop exists and in_flush_valid is driven; outcome classification from independent flush model compared in CK-FLUSH",
    "pipe_control.reset_phase": "sample phases when reset is asserted with in-flight uops and after release; outputs compared in CK-RESET",
    "read_imm_bypass.fp_ren/vp_ren/v0vl_ren": "sample in the cycle is1Next_valid is true; compared against independent read conditions in CK-READ-ADDR",
    "read_imm_bypass.imm_*": "sample for the valid uop reaching is2/ex0 with immType/vsew/imm; compared in CK-IMM",
    "read_imm_bypass.srcsel": "sample for observed ex0 source operand selection, only on valid uop; compared in CK-IMM",
    "read_imm_bypass.bypass_*": "sample when a valid uop enters VFEX0 ex_0 or its result is checked via execution effect; compared in CK-BYPASS",
    "dispatch_exec.unit": "sample on a valid ex_0 uop where exactly one of fuType[21,22,27,26,24] is set (multi kept as out-of-domain probe); compared in CK-DISPATCH",
    "dispatch_exec.exec_latency/class": "sample only on the cycle a unit result is valid (ex_latency & valid); compared in CK-EXEC-VIALU/VIMAC/VMOVE/VCVT/VFMAC",
    "dispatch_exec.vxsat/fflags": "sample from out_robWbNext_vxsat/fflags on writeback valid cycles; compared in CK-EXEC-VIALU/VIMAC/VCVT/VFMAC",
    "writeback_merge.mask_vm/vta_vma/mask_pattern": "sample on ex_k valid cycles driving MergeUnit inputs; compared byte-wise in CK-MERGE",
    "writeback_merge.wb_valid/wb_chan/wb_collision": "sample every rising edge from out_robWbNext_valid / out_*WbNext_wen and stage-valid observables; compared in CK-WRITEBACK",
    "writeback_merge.wake_*": "sample every rising edge from out_vpWbM3Wakeup_* with current stage valid/latency/fuType; compared in CK-WAKEUP",
    "writeback_merge.resp_*": "sample every rising edge from out_*Resp_*; compared in CK-RESPONSE",
    "param_build.build_identity": "sample in build-identity test after reading build receipt and inventory; compared in CK-PARAM",
}

__all__ = [
    "PIPE_GROUP",
    "READ_IMM_GROUP",
    "DISPATCH_EXEC_GROUP",
    "WB_MERGE_GROUP",
    "PARAM_GROUP",
    "GROUPS",
    "SAMPLE_CONDITIONS",
    "FunctionalCoverage",
]



def _flush_hits(rob_flag, rob_value, rob_is_former, f_flag, f_value, f_former, level):
    same = (rob_flag == f_flag) and (rob_value == f_value)
    level_hit = bool(level) and same and (rob_is_former == f_former)
    age_hit = ((rob_flag ^ f_flag ^ (1 if rob_value > f_value else 0)) & 1) == 1
    former_hit = same and (not rob_is_former) and bool(f_former)
    return bool(level_hit or age_hit or former_hit)


def _fflags_class(flags):
    flags &= 0x1F
    if flags == 0:
        return 0
    if flags == 0x10:
        return 1
    if flags == 0x08:
        return 2
    if flags & 0x04:
        return 3 if (flags & ~0x05) == 0 else 6
    if flags & 0x02:
        return 4 if (flags & ~0x03) == 0 else 6
    if flags == 0x01:
        return 5
    return 6


def _unit_code(fu_type):
    bits = ((fu_type >> 21) & 1) | (((fu_type >> 22) & 1) << 1) | (
        ((fu_type >> 27) & 1) << 2) | (((fu_type >> 26) & 1) << 3) | (
        ((fu_type >> 24) & 1) << 4)
    if bits == 0:
        return None
    if bits & (bits - 1):
        return 31
    return bits


def _alu_class(opcode):
    hi = (opcode >> 8) & 0xF
    mid = (opcode >> 5) & 0x7
    if mid == 1 and hi == 6:
        return 2
    if mid == 0 and hi == 4:
        return 0
    if mid == 0 and hi == 0xC:
        return 1
    if mid == 0 and hi in (8, 9, 0xA, 0xB, 0xD, 0xE, 0xF):
        return 3
    if mid in (3, 7):
        return 4
    if mid == 6:
        return 5
    return 6


def _mac_class(opcode):
    grp = (opcode >> 4) & 0x7
    bit3 = (opcode >> 3) & 1
    widen = (opcode >> 2) & 1
    if widen:
        return 3
    if grp == 2 and not bit3:
        return 2
    if (grp == 2 and bit3) or (grp == 0 and bit3):
        return 1
    if grp == 0 and not bit3:
        return 0
    return 4


def _move_class(opcode):
    group = (opcode & 0x1F) >> 2
    low2 = opcode & 3
    if group == 3:
        return {0: 1, 1: 2, 2: 3, 3: 4}[low2]
    if group == 6:
        return 1
    return 0


def _cvt_class(opcode):
    typ = (opcode >> 1) & 3
    out_sew = (opcode >> 7) & 3
    in_sew = out_sew if typ == 3 else ((opcode >> 5) & 3)
    if out_sew > in_sew:
        return 0
    if out_sew < in_sew:
        return 1
    if typ == 2:
        return 2
    if typ == 1:
        return 3
    return 4


def _fmac_class(opcode, latency):
    opf = (opcode >> 6) & 0xF
    bit5 = (opcode >> 5) & 1
    if opf == 4 and not bit5:
        return 1
    if latency == 3 and opf == 0:
        return 2
    if latency == 1 and opf == 0:
        return 0
    if latency == 1 and opf == 1:
        return 3
    return 4


class FunctionalCoverage:
    """Instantiate formal groups and sample them from real DUT snapshots only."""

    def __init__(self):
        self.pipe = PIPE_GROUP.instantiate("issuepipe.pipe_control")
        self.read_imm = READ_IMM_GROUP.instantiate("issuepipe.read_imm_bypass")
        self.dispatch_exec = DISPATCH_EXEC_GROUP.instantiate("issuepipe.dispatch_exec")
        self.wb_merge = WB_MERGE_GROUP.instantiate("issuepipe.writeback_merge")
        self.param = PARAM_GROUP.instantiate("issuepipe.param_build")
        self._prev_reset = 0
        self._recent_inputs = []
        self._pending = []

    def sample_pipe(self, in_valid=0, ex0_valid=0, latency=8, flush_level=2, flush_former=2, flush_outcome=0, reset_phase=0):
        self.pipe.sample({
            "in_valid": int(in_valid),
            "ex0_valid": int(ex0_valid),
            "latency": int(latency),
            "flush_level": int(flush_level),
            "flush_former": int(flush_former),
            "flush_outcome": int(flush_outcome),
            "reset_phase": int(reset_phase),
        })

    def sample_read_imm(self, fp_ren=0, vp_ren=0, v0vl_ren=0, imm_vsew=0, imm_kind=0, imm_imm=0, srcsel=0, bypass_delay=0, bypass_source=0, bypass_ren=0, src12rev=0):
        self.read_imm.sample({
            "fp_ren": int(fp_ren) & 0x1,
            "vp_ren": int(vp_ren) & 0x7,
            "v0vl_ren": int(v0vl_ren) & 0x3,
            "imm_vsew": int(imm_vsew) & 0x3,
            "imm_kind": int(imm_kind),
            "imm_imm": int(imm_imm),
            "srcsel": int(srcsel),
            "bypass_delay": int(bypass_delay) & 0x3,
            "bypass_source": int(bypass_source) & 0x7,
            "bypass_ren": int(bypass_ren),
            "src12rev": int(src12rev) & 0x1,
        })

    def sample_dispatch_exec(self, unit=1, exec_latency=0, alu_class=9, mac_class=9, move_class=9, cvt_class=9, fmac_class=9, vxsat=0, fflags=0):
        self.dispatch_exec.sample({
            "unit": int(unit),
            "exec_latency": int(exec_latency) & 0x3,
            "alu_class": int(alu_class),
            "mac_class": int(mac_class),
            "move_class": int(move_class),
            "cvt_class": int(cvt_class),
            "fmac_class": int(fmac_class),
            "vxsat": int(vxsat) & 0x1,
            "fflags": int(fflags),
        })

    def sample_wb_merge(self, mask_vm=2, vta_vma=4, mask_pattern=3, wb_valid=0, wb_chan=0, wb_collision=0, wake_delay=4, wake_suppress=0, wake_collision=0, resp_is0=0, resp_is1=0):
        self.wb_merge.sample({
            "mask_vm": int(mask_vm),
            "vta_vma": int(vta_vma),
            "mask_pattern": int(mask_pattern),
            "wb_valid": int(wb_valid) & 0x1,
            "wb_chan": int(wb_chan),
            "wb_collision": int(wb_collision),
            "wake_delay": int(wake_delay),
            "wake_suppress": int(wake_suppress),
            "wake_collision": int(wake_collision),
            "resp_is0": int(resp_is0),
            "resp_is1": int(resp_is1),
        })

    def sample_param(self, build_identity=1):
        self.param.sample({"build_identity": int(build_identity)})

    def observe(self, inputs, snapshot, cycle):
        """Sample all formal groups from one real DUT snapshot and driven inputs."""
        def iv(name, default=0):
            return int(inputs.get(name, default))

        def sv(name):
            return int(snapshot[name].as_int())

        reset_in = iv("reset") & 1
        if reset_in:
            self._recent_inputs = []
            self._pending = []
        elif iv("in_is0Next_valid") & 1:
            rec_in = {"cycle": cycle}
            for key, val in inputs.items():
                rec_in[key] = int(val)
            self._recent_inputs.append(rec_in)
        self._recent_inputs = [r for r in self._recent_inputs if cycle - r["cycle"] <= 8]

        # ---- pipeline/control ------------------------------------------------
        in_valid = 1 if (iv("in_is0Next_valid") & 1) else 0
        ex0_valid = sv("out_ex0_valid") & 1
        latency = (sv("out_ex0_bits_ctrl_latency") & 7) if ex0_valid else 8
        if (not reset_in) and (iv("in_flush_valid") & 1):
            f_level = iv("in_flush_bits_level") & 1
            f_flag = iv("in_flush_bits_robIdx_flag") & 1
            f_val = iv("in_flush_bits_robIdx_value") & 0xFF
            f_former = iv("in_flush_bits_robIdx_isFormer") & 1
            canceled = False
            for rec in self._recent_inputs:
                if rec.get("in_is0Next_valid", 0) and _flush_hits(
                        rec.get("in_is0Next_bits_robIdx_flag", 0),
                        rec.get("in_is0Next_bits_robIdx_value", 0),
                        rec.get("in_is0Next_bits_robIdx_isFormer", 0),
                        f_flag, f_val, f_former, f_level):
                    canceled = True
                    break
            flush_outcome = 1 if canceled else 2
        else:
            f_level = 2
            f_former = 2
            flush_outcome = 0
        if reset_in:
            reset_phase = 1
        elif self._prev_reset:
            reset_phase = 2
        else:
            reset_phase = 0
        self.sample_pipe(in_valid=in_valid, ex0_valid=ex0_valid, latency=latency,
                         flush_level=f_level, flush_former=f_former,
                         flush_outcome=flush_outcome, reset_phase=reset_phase)

        # ---- read address / immediate / bypass -------------------------------
        if (not reset_in) and in_valid:
            fp_ren = sv("out_is1FpRdAddrNext_0_ren") & 1
            vp = ((sv("out_is1VpRdAddrNext_0_ren") & 1)
                  | ((sv("out_is1VpRdAddrNext_1_ren") & 1) << 1)
                  | ((sv("out_is1VpRdAddrNext_2_ren") & 1) << 2))
            v0 = sv("out_is1V0RdAddrNext_0_ren") & 1
            vl = sv("out_is1VlRdAddrNext_0_ren") & 1
            v0vl = (v0 << 1) | vl
            vsew = iv("in_is0Next_bits_vtype_vsew") & 3
            immtype = iv("in_is0Next_bits_immType")
            immv = iv("in_is0Next_bits_imm") & 0x1F
            imm_kind = 0 if immtype == 8 else (1 if immtype == 9 else 2)
            imm_imm = 0 if immv == 0 else (2 if (immv & 0x10) else 1)
            bdelay = iv("in_is0Next_bits_bypassDelay_0") & 3
            bsource = iv("in_is0Next_bits_bypassSource_0_idx") & 7
            vpren = [iv(f"in_is0Next_bits_vpRen_{i}") & 1 for i in range(3)]
            fpren = [iv(f"in_is0Next_bits_fpRen_{i}") & 1 for i in range(3)]
            gpren = [iv(f"in_is0Next_bits_gpRen_{i}") & 1 for i in range(3)]
            if any(vpren):
                bren = 3
            elif any(fpren):
                bren = 2
            elif any(gpren):
                bren = 1
            else:
                bren = 0
            srev = iv("in_is0Next_bits_src12Rev") & 1
            for i in range(3):
                if vpren[i] or (i == 0 and fpren[0]):
                    ssel = i
                else:
                    ssel = 3 + i
                self.sample_read_imm(fp_ren=fp_ren, vp_ren=vp, v0vl_ren=v0vl,
                                     imm_vsew=vsew, imm_kind=imm_kind,
                                     imm_imm=imm_imm, srcsel=ssel,
                                     bypass_delay=bdelay, bypass_source=bsource,
                                     bypass_ren=bren, src12rev=srev)

        # ---- dispatch/exec tracking ------------------------------------------
        if (not reset_in) and ex0_valid:
            fu = sv("out_ex0_bits_ctrl_fuType")
            unit_bits = sum((fu >> b) & 1 for b in (21, 22, 27, 26, 24))
            self._pending.append({
                "cycle": cycle,
                "fuType": fu,
                "opcode": sv("out_ex0_bits_ctrl_opcode") & 0xFFF,
                "latency": sv("out_ex0_bits_ctrl_latency") & 7,
                "vm": sv("out_ex0_bits_ctrl_vm") & 1,
                "vta": sv("out_ex0_bits_ctrl_vtype_vta") & 1,
                "vma": sv("out_ex0_bits_ctrl_vtype_vma") & 1,
                "vsew": sv("out_ex0_bits_ctrl_vtype_vsew") & 3,
                "uopIdx": sv("out_ex0_bits_ctrl_uopIdx") & 7,
                "vl": sv("out_ex0_bits_data_vl") & 0xFF,
                "robIdx_flag": sv("out_ex0_bits_ctrl_robIdx_flag") & 1,
                "robIdx_value": sv("out_ex0_bits_ctrl_robIdx_value") & 0xFF,
                "robIdx_isFormer": sv("out_ex0_bits_ctrl_robIdx_isFormer") & 1,
                "multi": unit_bits > 1,
            })
        self._pending = [r for r in self._pending if cycle - r["cycle"] <= 12]
        due_now = [r for r in self._pending if r["cycle"] + r["latency"] == cycle]
        if any(r["multi"] for r in due_now):
            wb_collision = 2
        elif len(due_now) >= 2:
            wb_collision = 1
        else:
            wb_collision = 0

        wb_valid = (sv("out_robWbNext_valid") & 1) if not reset_in else 0
        matched = None
        if wb_valid:
            w_key = (sv("out_robWbNext_bits_robIdx_flag") & 1,
                     sv("out_robWbNext_bits_robIdx_value") & 0xFF,
                     sv("out_robWbNext_bits_robIdx_isFormer") & 1)
            for idx, rec in enumerate(self._pending):
                if (rec["robIdx_flag"], rec["robIdx_value"],
                        rec["robIdx_isFormer"]) == w_key:
                    matched = self._pending.pop(idx)
                    break
        vxsat = sv("out_robWbNext_bits_vxsat") & 1
        fflags = _fflags_class(sv("out_robWbNext_bits_fflags"))
        if matched is not None and matched["latency"] <= 3:
            unit = _unit_code(matched["fuType"])
            if unit is not None:
                fu = matched["fuType"]
                ac = _alu_class(matched["opcode"]) if (fu >> 21) & 1 else 9
                mc = _mac_class(matched["opcode"]) if (fu >> 22) & 1 else 9
                mv = _move_class(matched["opcode"]) if (fu >> 27) & 1 else 9
                cv = _cvt_class(matched["opcode"]) if (fu >> 26) & 1 else 9
                fm = _fmac_class(matched["opcode"], matched["latency"]) if (fu >> 24) & 1 else 9
                self.sample_dispatch_exec(unit=unit, exec_latency=matched["latency"],
                                          alu_class=ac, mac_class=mc, move_class=mv,
                                          cvt_class=cv, fmac_class=fm, vxsat=vxsat,
                                          fflags=fflags)

        # ---- merge / writeback ------------------------------------------------
        if matched is not None:
            mask_vm = matched["vm"]
            vta_vma = (matched["vta"] << 1) | matched["vma"]
            if matched["uopIdx"] == 0:
                nbytes = max(0, min(16, matched["vl"] * (1 << matched["vsew"])))
            else:
                nbytes = 0
            vm_mask = 0xFFFF if matched["vm"] else 0
            active = vm_mask & ((1 << nbytes) - 1)
            mask_pattern = 0 if active == 0 else (1 if active == 0xFFFF else 2)
        else:
            mask_vm = 2
            vta_vma = 4
            mask_pattern = 3
        gp_wen = sv("out_gpWbNext_wen") & 1
        fp_wen = sv("out_fpWbNext_wen") & 1
        vp_wen = sv("out_vpWbNext_wen") & 1
        v0_wen = sv("out_v0WbNext_wen") & 1
        nch = gp_wen + fp_wen + vp_wen + v0_wen
        if nch == 0:
            wb_chan = 0
        elif nch > 1:
            wb_chan = 16
        elif gp_wen:
            wb_chan = 1
        elif fp_wen:
            wb_chan = 2
        elif vp_wen:
            wb_chan = 4
        else:
            wb_chan = 8

        # ---- wakeup ------------------------------------------------------------
        active = []
        for rec in self._recent_inputs:
            age = cycle - rec["cycle"]
            if 0 <= age <= 3:
                active.append((age, rec))

        def _fu(rec):
            return rec.get("in_is0Next_bits_fuType", 0)

        def _suppressed(rec):
            fu = _fu(rec)
            return bool(((fu >> 23) & 1) or ((fu >> 25) & 1))

        def _would_wake(rec, age):
            return bool(rec.get("in_is0Next_bits_vpWen", 0) & 1) and (
                not _suppressed(rec)) and (
                (rec.get("in_is0Next_bits_latency", 0) & 7) == age)

        wake_wen = sv("out_vpWbM3Wakeup_wen") & 1
        wake_lat = (sv("out_vpWbM3Wakeup_delay") & 3)
        wake_matches = [age for age, rec in active if _would_wake(rec, age)]
        if wake_wen and len(wake_matches) == 1:
            wake_delay = wake_matches[0]
        else:
            wake_delay = 4
        if wake_wen:
            wake_suppress = 0
        else:
            wake_suppress = 0
            for age, rec in active:
                if (rec.get("in_is0Next_bits_latency", 0) & 7) != age:
                    continue
                fu = _fu(rec)
                if (fu >> 23) & 1:
                    wake_suppress = 1
                    break
                if (fu >> 25) & 1:
                    wake_suppress = 2
                    break
                if not (rec.get("in_is0Next_bits_vpWen", 0) & 1):
                    wake_suppress = 3
                    break
        wake_collision = 1 if len(wake_matches) >= 2 else 0

        # ---- response ----------------------------------------------------------
        is0_fail = sv("out_is0Resp_fail") & 1
        is0_succ = sv("out_is0Resp_success") & 1
        resp_is0 = 1 if is0_fail else (2 if is0_succ else 0)
        is1_fail = sv("out_is1Resp_fail") & 1
        is1_succ = sv("out_is1Resp_success") & 1
        if is1_fail and is1_succ:
            resp_is1 = 3
        elif is1_fail:
            resp_is1 = 1
        elif is1_succ:
            resp_is1 = 2
        else:
            resp_is1 = 0

        self.sample_wb_merge(mask_vm=mask_vm, vta_vma=vta_vma,
                             mask_pattern=mask_pattern, wb_valid=wb_valid,
                             wb_chan=wb_chan, wb_collision=wb_collision,
                             wake_delay=wake_delay, wake_suppress=wake_suppress,
                             wake_collision=wake_collision,
                             resp_is0=resp_is0, resp_is1=resp_is1)
        self._prev_reset = reset_in
