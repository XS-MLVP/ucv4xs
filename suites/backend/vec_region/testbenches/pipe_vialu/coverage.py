"""Functional coverage model for the IssuePipeVialu native DUT.

The model is organised by the four confirmed ``behavior_groups`` of
``docs/spec/design/IssuePipeVialu.md`` (G-ISSUE, G-DATA, G-WB, G-RECOVERY) and
one coverage group per confirmed checkpoint C-INGRESS, C-IS0-FAIL, C-VP-READ,
C-IMM-SEL, C-BYPASS, C-EXEC-WB, C-WAKEUP, C-FLUSH and C-RESET.  Every
``CoverPointDef`` carries the exact requirement (``R-*``) and checkpoint
(``C-*``) identifier, plus the source ``COV-*`` candidate from the design
document, in its ``description`` so the structure stays traceable to
``docs/spec/design`` and ``docs/spec/verification``.

Sampling contract
-----------------
``build_execution`` / ``bind_group`` bind the declared cover points to real
top-level DUT signals handed in by the environment monitor.  The caller passes
the *actual* ``XData`` handles (for example ``dut.out_ex0_valid``) keyed by the
exact port name; nothing here substitutes constants, synthetic values or labels
for a real sample.  Samples are taken on the DUT clock ``RisingEdge`` with
``strategy="auto"``.

Several checkpoints need a *derived* dimension that the top level does not
export as a single pin (flush age relative to an in-flight robIdx, the
``(RdFail, LdCancel)`` failure combination, whether a wakeup level is the
latency-matched stage, or the effective bypass channel).  Those derivations are
implemented as pure helper functions below (``is0_fail_combo``,
``flush_age``, ``wakeup_level_hits``, ``bypass_effective_channel``) so a monitor
can compute them from a real per-cycle snapshot and feed the resulting value
back through the same sampling path.  The helpers never guess and never read
DUT internals; they only operate on values the monitor already observed.

This module does not run functional tests and does not claim any bin is hit.
It is the coverage *definition* plus sampling entry point used by later
environment, API and regression stages.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, Mapping, Sequence, Tuple

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge

__all__ = [
    "GroupSpec",
    "GROUP_SPECS",
    "SELFCHECK_GROUP",
    "CHECKPOINT_TO_REQUIREMENT",
    "REQUIREMENT_TO_CHECKPOINTS",
    "COV_IDS",
    "COVERAGE_POLICY",
    "bind_group",
    "build_execution",
    "instantiate_selfcheck",
    "is0_fail_combo",
    "flush_age",
    "wakeup_level_hits",
    "bypass_effective_channel",
    "consistency_issues",
]


def _one(value: int) -> "Bin":
    """Single-value bin; keeps every declaration to one concrete value."""

    return Bin.values(value)


def _point(name: str, bins: Mapping[str, "Bin"], description: str) -> "CoverPointDef":
    return CoverPointDef(name, dict(bins), description=description)


# ---------------------------------------------------------------------------
# Traceability registry (kept as data so the consistency check is executable).
# ---------------------------------------------------------------------------

CHECKPOINT_TO_REQUIREMENT: Dict[str, str] = {
    "C-INGRESS": "R-INGRESS",
    "C-FLUSH": "R-FLUSH",
    "C-IS0-FAIL": "R-IS0-FAIL",
    "C-VP-READ": "R-VP-READ",
    "C-IMM-SEL": "R-IMM-SEL",
    "C-BYPASS": "R-BYPASS",
    "C-EXEC-WB": "R-EXEC-WB",
    "C-WAKEUP": "R-WAKEUP",
    "C-RESET": "R-RESET",
}

REQUIREMENT_TO_BEHAVIOR_GROUP: Dict[str, str] = {
    "R-INGRESS": "G-ISSUE",
    "R-IS0-FAIL": "G-ISSUE",
    "R-VP-READ": "G-DATA",
    "R-IMM-SEL": "G-DATA",
    "R-BYPASS": "G-DATA",
    "R-EXEC-WB": "G-WB",
    "R-WAKEUP": "G-WB",
    "R-FLUSH": "G-RECOVERY",
    "R-RESET": "G-RECOVERY",
}

REQUIREMENT_TO_CHECKPOINTS: Dict[str, Tuple[str, ...]] = {
    req: tuple(cp for cp, r in CHECKPOINT_TO_REQUIREMENT.items() if r == req)
    for req in REQUIREMENT_TO_BEHAVIOR_GROUP
}

# Candidate functional coverage IDs from the design document Coverage Summary.
COV_IDS: Tuple[str, ...] = (
    "COV-ISSUE",
    "COV-ORDER",
    "COV-IS0FAIL",
    "COV-RESP",
    "COV-VPREAD",
    "COV-SRC",
    "COV-BYPASS",
    "COV-WAIT",
    "COV-WB",
    "COV-WAKEUP",
    "COV-FLUSH",
    "COV-RESET",
)

# Coverage policy reviewed for this checkpoint set.
# - goal: every formal point keeps the default 100% goal; no point is lowered.
# - weight: all points are weight 1 (the framework default); no weighting hacks.
# - ignore: no bin is ignored or deleted to reach a target; constants are real
#   contract constants, not suppressed bins.
# - cross: large spaces are covered by equivalence-class samples (address
#   0/mid/max, imm 0/15/16/31, immType/vsew representatives, bypass idx 0/3/6)
#   rather than the full cartesian product, matching the verification spec's
#   sampling strategy.  Any future change to these ranges must state why the
#   requirement set changed and what coverage it affects.
COVERAGE_POLICY: Dict[str, object] = {
    "goal": 100,
    "weight": 1,
    "ignore": (),
    "cross_sampling": "equivalence-classes",
    "evidence": "docs/spec/verification/IssuePipeVialu.md#大空间与抽样策略",
}


# ---------------------------------------------------------------------------
# G-ISSUE / R-INGRESS : entry acceptance, four-stage advance and hold.
# ---------------------------------------------------------------------------

INGRESS = CoverGroupDef(
    "issue.ingress",
    (
        _point(
            "in_is0Next_valid",
            {"idle": _one(0), "accept": _one(1)},
            "R-INGRESS; C-INGRESS; COV-ISSUE - entry accept vs is0 hold",
        ),
        _point(
            "out_is1Resp_success",
            {"low": _one(0), "pulse": _one(1)},
            "R-INGRESS; C-INGRESS; COV-ORDER/COV-RESP - is0->is1 advance response",
        ),
        _point(
            "out_is1Resp_fail",
            {"constant_zero": _one(0)},
            "R-INGRESS; C-INGRESS; COV-RESP - is1 fail is contract constant 0 (OBS-CONST-01)",
        ),
        _point(
            "out_is0Resp_success",
            {"constant_zero": _one(0)},
            "R-INGRESS; C-INGRESS; COV-RESP - is0 success is constant 0 (OBS-CONST-01)",
        ),
        _point(
            "out_is0Resp_fail",
            {"low": _one(0), "pulse": _one(1)},
            "R-IS0-FAIL; C-IS0-FAIL; COV-IS0FAIL - is0 failure pulse",
        ),
        _point(
            "out_ex0_valid",
            {"low": _one(0), "high": _one(1)},
            "R-INGRESS; C-INGRESS; COV-ISSUE - four-stage arrival at ex0",
        ),
        _point(
            "out_ex0_bits_ctrl_robIdx_value",
            {
                "low": _one(0x00),
                "one": _one(0x01),
                "mid": _one(0x80),
                "max": _one(0xFF),
            },
            "R-INGRESS; C-INGRESS; COV-ORDER - accepted uop identity survives advance",
        ),
        _point(
            "in_flush_valid",
            {"low": _one(0), "high": _one(1)},
            "R-INGRESS; C-INGRESS; COV-FLUSH - flush competes with same-cycle accept",
        ),
    ),
)


# ---------------------------------------------------------------------------
# G-ISSUE / R-IS0-FAIL : the four (RdFail, LdCancel) combinations.
# ---------------------------------------------------------------------------

IS0_FAIL = CoverGroupDef(
    "issue.is0fail",
    (
        _point(
            "in_is0RdFail",
            {"low": _one(0), "high": _one(1)},
            "R-IS0-FAIL; C-IS0-FAIL; COV-IS0FAIL - read-fail term of the failure predicate",
        ),
        _point(
            "in_is0LdCancel",
            {"low": _one(0), "high": _one(1)},
            "R-IS0-FAIL; C-IS0-FAIL; COV-IS0FAIL - load-cancel term of the failure predicate",
        ),
        _point(
            "in_is0WtFail",
            {"low": _one(0), "high": _one(1)},
            "R-IS0-FAIL; C-IS0-FAIL; COV-IS0FAIL - observed only; no reader (OPEN-WTFAIL-01)",
        ),
        _point(
            "out_is0Resp_fail",
            {"low": _one(0), "pulse": _one(1)},
            "R-IS0-FAIL; C-IS0-FAIL; COV-IS0FAIL - fail = is0_valid & RdFail & LdCancel",
        ),
        _point(
            "out_is0Resp_success",
            {"constant_zero": _one(0)},
            "R-IS0-FAIL; C-IS0-FAIL; COV-RESP - success constant 0 (OBS-CONST-01)",
        ),
    ),
)


# ---------------------------------------------------------------------------
# G-DATA / R-VP-READ : three VP sources plus V0/VL request generation.
# ---------------------------------------------------------------------------

VP_READ = CoverGroupDef(
    "data.vpread",
    (
        _point("out_is1VpRdAddrNext_0_ren", {"low": _one(0), "high": _one(1)},
               "R-VP-READ; C-VP-READ; COV-VPREAD - source 0 read enable"),
        _point("out_is1VpRdAddrNext_1_ren", {"low": _one(0), "high": _one(1)},
               "R-VP-READ; C-VP-READ; COV-VPREAD - source 1 read enable"),
        _point("out_is1VpRdAddrNext_2_ren", {"low": _one(0), "high": _one(1)},
               "R-VP-READ; C-VP-READ; COV-VPREAD - source 2 read enable"),
        _point("out_is1VpRdAddrNext_0_addr",
               {"zero": _one(0x00), "mid": _one(0x40), "max": _one(0x7F)},
               "R-VP-READ; C-VP-READ; COV-VPREAD - source 0 address psrc[6:0]"),
        _point("out_is1VpRdAddrNext_1_addr",
               {"zero": _one(0x00), "mid": _one(0x40), "max": _one(0x7F)},
               "R-VP-READ; C-VP-READ; COV-VPREAD - source 1 address psrc[6:0]"),
        _point("out_is1VpRdAddrNext_2_addr",
               {"zero": _one(0x00), "mid": _one(0x40), "max": _one(0x7F)},
               "R-VP-READ; C-VP-READ; COV-VPREAD - source 2 address psrc[6:0]"),
        _point("out_is1V0RdAddrNext_0_ren", {"low": _one(0), "high": _one(1)},
               "R-VP-READ; C-VP-READ; COV-VPREAD - V0 read enable from psrcV0.valid"),
        _point("out_is1V0RdAddrNext_0_addr",
               {"zero": _one(0x00), "mid": _one(0x10), "max": _one(0x1F)},
               "R-VP-READ; C-VP-READ; COV-VPREAD - V0 address psrcV0[4:0]"),
        _point("out_is1VlRdAddrNext_0_ren", {"low": _one(0), "high": _one(1)},
               "R-VP-READ; C-VP-READ; COV-VPREAD - VL read enable from psrcVl.valid"),
        _point("out_is1VlRdAddrNext_0_addr",
               {"zero": _one(0x00), "mid": _one(0x10), "max": _one(0x1F)},
               "R-VP-READ; C-VP-READ; COV-VPREAD - VL address psrcVl[4:0]"),
        _point("out_is1VpRdAddrNext_0_robIdx_value",
               {"low": _one(0x00), "mid": _one(0x80), "max": _one(0xFF)},
               "R-VP-READ; C-VP-READ; COV-VPREAD - robIdx carried on request (identity)"),
        _point("out_is1VpRdAddrNext_0_chanelIdx",
               {"c0": _one(0), "c3": _one(3), "c7": _one(7)},
               "R-VP-READ; C-VP-READ; COV-VPREAD - chanelIdx carried on request"),
    ),
)


# ---------------------------------------------------------------------------
# G-DATA / R-IMM-SEL : source selection decision inputs and imm sampling.
# ---------------------------------------------------------------------------

IMM_SEL = CoverGroupDef(
    "data.immsel",
    (
        _point("in_is0Next_bits_vpRen_0", {"low": _one(0), "high": _one(1)},
               "R-IMM-SEL; C-IMM-SEL; COV-SRC - source 0 chooses read data vs imm"),
        _point("in_is0Next_bits_vpRen_1", {"low": _one(0), "high": _one(1)},
               "R-IMM-SEL; C-IMM-SEL; COV-SRC - source 1 chooses read data vs imm"),
        _point("in_is0Next_bits_vpRen_2", {"low": _one(0), "high": _one(1)},
               "R-IMM-SEL; C-IMM-SEL; COV-SRC - source 2 chooses read data vs imm"),
        _point("in_is0Next_bits_imm",
               {"zero": _one(0), "s1": _one(15), "s2": _one(16), "s3": _one(31)},
               "R-IMM-SEL; C-IMM-SEL; COV-SRC - 5-bit imm boundary samples"),
        _point("in_is0Next_bits_immType",
               {"t0": _one(0), "t1": _one(1), "t2": _one(2), "t3": _one(3),
                "t8": _one(8), "t15": _one(15)},
               "R-IMM-SEL; C-IMM-SEL; COV-SRC - immType representative encoding samples"),
        _point("in_is0Next_bits_vtype_vsew",
               {"s0": _one(0), "s1": _one(1), "s2": _one(2), "s3": _one(3)},
               "R-IMM-SEL; C-IMM-SEL; COV-SRC - legal vsew encodings 8/16/32/64 only"),
        _point("out_ex0_bits_data_imm",
               {"zero": _one(0), "s1": _one(15), "s2": _one(16), "s3": _one(31)},
               "R-IMM-SEL; C-IMM-SEL; COV-SRC - raw imm[4:0] observed at ex0"),
        _point("out_ex0_bits_data_v0",
               {"constant_zero": _one(0)},
               "R-IMM-SEL; C-IMM-SEL; COV-SRC - data_v0 constant 0 (OBS-CONST-01)"),
        _point("out_ex0_bits_data_vl",
               {"zero": _one(0), "max": _one(0xFF)},
               "R-IMM-SEL; C-IMM-SEL; COV-SRC - VL passthrough boundary samples"),
    ),
)


# ---------------------------------------------------------------------------
# G-DATA / R-BYPASS : bypass delay per source, select index and ren branches.
# ---------------------------------------------------------------------------

BYPASS = CoverGroupDef(
    "data.bypass",
    (
        _point("out_ex0_bits_bypassCtrl_bypassDelay_0",
               {"d0": _one(0), "d1": _one(1), "d2": _one(2), "d3": _one(3)},
               "R-BYPASS; C-BYPASS; COV-BYPASS - source 0 bypass delay 0..3"),
        _point("out_ex0_bits_bypassCtrl_bypassDelay_1",
               {"d0": _one(0), "d1": _one(1), "d2": _one(2), "d3": _one(3)},
               "R-BYPASS; C-BYPASS; COV-BYPASS - source 1 bypass delay 0..3"),
        _point("out_ex0_bits_bypassCtrl_bypassDelay_2",
               {"d0": _one(0), "d1": _one(1), "d2": _one(2), "d3": _one(3)},
               "R-BYPASS; C-BYPASS; COV-BYPASS - source 2 bypass delay 0..3"),
        _point("out_ex0_bits_bypassCtrl_bypassSource_0_idx",
               {"idx0": _one(0), "idx3": _one(3), "idx6": _one(6)},
               "R-BYPASS; C-BYPASS; COV-BYPASS - source 0 broadcast channel idx samples"),
        _point("out_ex0_bits_bypassCtrl_bypassSource_1_idx",
               {"idx0": _one(0), "idx3": _one(3), "idx6": _one(6)},
               "R-BYPASS; C-BYPASS; COV-BYPASS - source 1 broadcast channel idx samples"),
        _point("out_ex0_bits_bypassCtrl_bypassSource_2_idx",
               {"idx0": _one(0), "idx3": _one(3), "idx6": _one(6)},
               "R-BYPASS; C-BYPASS; COV-BYPASS - source 2 broadcast channel idx samples"),
        _point("out_ex0_bits_bypassCtrl_gpRen_0", {"low": _one(0), "high": _one(1)},
               "R-BYPASS; C-BYPASS; COV-BYPASS - gpRen masks read data"),
        _point("out_ex0_bits_bypassCtrl_fpRen_0", {"low": _one(0), "high": _one(1)},
               "R-BYPASS; C-BYPASS; COV-BYPASS - fpRen masks read data"),
        _point("out_ex0_bits_bypassCtrl_vpRen_0", {"low": _one(0), "high": _one(1)},
               "R-BYPASS; C-BYPASS; COV-BYPASS - vpRen enables VP channel selection"),
        _point("out_vpWbNext_wen", {"low": _one(0), "high": _one(1)},
               "R-BYPASS; C-BYPASS; COV-BYPASS - writeback enable observed with bypass"),
    ),
)


# ---------------------------------------------------------------------------
# G-WB / R-EXEC-WB : latency, write-enable, src12Rev, dest identity, ROB result.
# ---------------------------------------------------------------------------

EXEC_WB = CoverGroupDef(
    "wb.exec",
    (
        _point("out_ex0_bits_ctrl_latency",
               {"l0": _one(0), "l1": _one(1), "l2": _one(2), "l3": _one(3)},
               "R-EXEC-WB; C-EXEC-WB; COV-WB - latency 0/1 writeback, 2/3 wakeup-only (OBS-LAT-01)"),
        _point("out_ex0_bits_ctrl_vpWen", {"low": _one(0), "high": _one(1)},
               "R-EXEC-WB; C-EXEC-WB; COV-WB - VP write enable term"),
        _point("out_ex0_bits_ctrl_v0Wen", {"low": _one(0), "high": _one(1)},
               "R-EXEC-WB; C-EXEC-WB; COV-WB - V0 write enable term"),
        _point("out_ex0_bits_ctrl_src12Rev", {"low": _one(0), "high": _one(1)},
               "R-EXEC-WB; C-EXEC-WB; COV-WB - src_0/src_1 swap control"),
        _point("out_ex0_bits_ctrl_pdest",
               {"zero": _one(0x00), "mid": _one(0x40), "low7max": _one(0x7F),
                "bit7": _one(0x80), "max": _one(0xFF)},
               "R-EXEC-WB; C-EXEC-WB; COV-WB - pdest boundary incl. pdest[7] (OBS-PDEST-01)"),
        _point("out_ex0_bits_ctrl_pdestV0",
               {"zero": _one(0x00), "mid": _one(0x10), "max": _one(0x1F)},
               "R-EXEC-WB; C-EXEC-WB; COV-WB - pdestV0 5-bit boundary"),
        _point("out_vpWbNext_wen", {"low": _one(0), "high": _one(1)},
               "R-EXEC-WB; C-EXEC-WB; COV-WB - VP writeback enable"),
        _point("out_vpWbNext_pdest",
               {"zero": _one(0x00), "mid": _one(0x40), "max": _one(0x7F)},
               "R-EXEC-WB; C-EXEC-WB; COV-WB - VP writeback dest pdest[6:0]"),
        _point("out_v0WbNext_wen", {"low": _one(0), "high": _one(1)},
               "R-EXEC-WB; C-EXEC-WB; COV-WB - V0 writeback enable"),
        _point("out_v0WbNext_pdest",
               {"zero": _one(0x00), "mid": _one(0x10), "max": _one(0x1F)},
               "R-EXEC-WB; C-EXEC-WB; COV-WB - V0 writeback dest pdestV0[4:0]"),
        _point("out_robWbNext_valid", {"low": _one(0), "high": _one(1)},
               "R-EXEC-WB; C-EXEC-WB; COV-WB - ROB writeback valid"),
        _point("out_robWbNext_bits_robIdx_value",
               {"low": _one(0x00), "mid": _one(0x80), "max": _one(0xFF)},
               "R-EXEC-WB; C-EXEC-WB; COV-WB - ROB writeback identity"),
        _point("out_robWbNext_bits_exceptionVec_2", {"constant_zero": _one(0)},
               "R-EXEC-WB; C-EXEC-WB; COV-WB - exceptionVec_2 constant 0 (OBS-CONST-01)"),
    ),
)

# ``out_robWbNext_bits_vxsat`` is intentionally not a goal-bearing formal point:
# its semantics are explicitly open (OPEN-VXSAT-01 / OBS-VXSAT-01) and scenario
# S-WB-VXSAT is deferred, so no confirmed requirement pins its value.  It is
# still observed in the S-WB-LAT1 runs but is not demanded as a functional bin.


# ---------------------------------------------------------------------------
# G-WB / R-WAKEUP : delayed wakeup broadcast.
# ---------------------------------------------------------------------------

WAKEUP = CoverGroupDef(
    "wb.wakeup",
    (
        _point("out_vpWbM3Wakeup_wen", {"low": _one(0), "high": _one(1)},
               "R-WAKEUP; C-WAKEUP; COV-WAKEUP - OR of level hits; mask reflected as 0"),
        _point("out_vpWbM3Wakeup_pdest",
               {"zero": _one(0x00), "mid": _one(0x40), "max": _one(0x7F)},
               "R-WAKEUP; C-WAKEUP; COV-WAKEUP - wakeup pdest[6:0]"),
        _point("out_vpWbM3Wakeup_delay",
               {"constant_zero": _one(0)},
               "R-WAKEUP; C-WAKEUP; COV-WAKEUP - wakeup.delay is contract constant 0"),
        _point("out_ex0_bits_ctrl_latency",
               {"l0": _one(0), "l1": _one(1), "l2": _one(2), "l3": _one(3)},
               "R-WAKEUP; C-WAKEUP; COV-WAKEUP - latency selects the wakeup level"),
        _point("out_ex0_bits_ctrl_fuType",
               {"f0": _one(0), "f1": _one(1)},
               "R-WAKEUP; C-WAKEUP; COV-WAKEUP - fuType observed; bit[23]/[25] mask via derived helper"),
    ),
)


# ---------------------------------------------------------------------------
# G-RECOVERY / R-FLUSH : flush boundary identity and cancellation observation.
# ---------------------------------------------------------------------------

FLUSH = CoverGroupDef(
    "recovery.flush",
    (
        _point("in_flush_valid", {"low": _one(0), "high": _one(1)},
               "R-FLUSH; C-FLUSH; COV-FLUSH - one-cycle and persistent flush"),
        _point("in_flush_bits_robIdx_value",
               {"low": _one(0x00), "mid": _one(0x80), "max": _one(0xFF)},
               "R-FLUSH; C-FLUSH; COV-FLUSH - flush boundary robIdx value"),
        _point("in_flush_bits_robIdx_flag", {"low": _one(0), "high": _one(1)},
               "R-FLUSH; C-FLUSH; COV-FLUSH - flush boundary robIdx flag"),
        _point("in_flush_bits_robIdx_isFormer", {"low": _one(0), "high": _one(1)},
               "R-FLUSH; C-FLUSH; COV-FLUSH - flush boundary isFormer term"),
        _point("in_flush_bits_level", {"low": _one(0), "high": _one(1)},
               "R-FLUSH; C-FLUSH; COV-FLUSH - flush level term"),
        _point("out_ex0_valid", {"low": _one(0), "high": _one(1)},
               "R-FLUSH; C-FLUSH; COV-FLUSH - cancelled uop absent from ex0"),
        _point("out_vpWbNext_wen", {"low": _one(0), "high": _one(1)},
               "R-FLUSH; C-FLUSH; COV-FLUSH - cancelled uop produces no writeback"),
    ),
)


# ---------------------------------------------------------------------------
# G-RECOVERY / R-RESET : async reset during / release / resubmit.
# ---------------------------------------------------------------------------

RESET = CoverGroupDef(
    "recovery.reset",
    (
        _point("reset", {"low": _one(0), "high": _one(1)},
               "R-RESET; C-RESET; COV-RESET - async reset assertion"),
        _point("out_ex0_valid", {"low": _one(0), "high": _one(1)},
               "R-RESET; C-RESET; COV-RESET - ex0 invalid during reset and release"),
        _point("out_vpWbNext_wen", {"low": _one(0), "high": _one(1)},
               "R-RESET; C-RESET; COV-RESET - VP writeback gated off by reset"),
        _point("out_v0WbNext_wen", {"low": _one(0), "high": _one(1)},
               "R-RESET; C-RESET; COV-RESET - V0 writeback gated off by reset"),
        _point("out_vpWbM3Wakeup_wen", {"low": _one(0), "high": _one(1)},
               "R-RESET; C-RESET; COV-RESET - wakeup gated off by reset"),
        _point("in_is0Next_valid", {"low": _one(0), "high": _one(1)},
               "R-RESET; C-RESET; COV-RESET - resubmit after reset release"),
    ),
)


# ---------------------------------------------------------------------------
# Group registry: checkpoint, behavior group, real signal fields, capture flag.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class GroupSpec:
    """One coverage group and the real DUT signals it samples."""

    name: str
    checkpoint: str
    behavior_group: str
    definition: "CoverGroupDef"
    fields: Tuple[str, ...]
    capture: bool = True

    @property
    def requirement(self) -> str:
        return CHECKPOINT_TO_REQUIREMENT[self.checkpoint]


GROUP_SPECS: Tuple[GroupSpec, ...] = (
    GroupSpec(
        "issue.ingress",
        "C-INGRESS",
        "G-ISSUE",
        INGRESS,
        (
            "in_is0Next_valid",
            "out_is1Resp_success",
            "out_is1Resp_fail",
            "out_is0Resp_success",
            "out_is0Resp_fail",
            "out_ex0_valid",
            "out_ex0_bits_ctrl_robIdx_value",
            "in_flush_valid",
        ),
    ),
    GroupSpec(
        "issue.is0fail",
        "C-IS0-FAIL",
        "G-ISSUE",
        IS0_FAIL,
        (
            "in_is0RdFail",
            "in_is0LdCancel",
            "in_is0WtFail",
            "out_is0Resp_fail",
            "out_is0Resp_success",
        ),
    ),
    GroupSpec(
        "data.vpread",
        "C-VP-READ",
        "G-DATA",
        VP_READ,
        (
            "out_is1VpRdAddrNext_0_ren",
            "out_is1VpRdAddrNext_1_ren",
            "out_is1VpRdAddrNext_2_ren",
            "out_is1VpRdAddrNext_0_addr",
            "out_is1VpRdAddrNext_1_addr",
            "out_is1VpRdAddrNext_2_addr",
            "out_is1V0RdAddrNext_0_ren",
            "out_is1V0RdAddrNext_0_addr",
            "out_is1VlRdAddrNext_0_ren",
            "out_is1VlRdAddrNext_0_addr",
            "out_is1VpRdAddrNext_0_robIdx_value",
            "out_is1VpRdAddrNext_0_chanelIdx",
        ),
    ),
    GroupSpec(
        "data.immsel",
        "C-IMM-SEL",
        "G-DATA",
        IMM_SEL,
        (
            "in_is0Next_bits_vpRen_0",
            "in_is0Next_bits_vpRen_1",
            "in_is0Next_bits_vpRen_2",
            "in_is0Next_bits_imm",
            "in_is0Next_bits_immType",
            "in_is0Next_bits_vtype_vsew",
            "out_ex0_bits_data_imm",
            "out_ex0_bits_data_v0",
            "out_ex0_bits_data_vl",
        ),
    ),
    GroupSpec(
        "data.bypass",
        "C-BYPASS",
        "G-DATA",
        BYPASS,
        (
            "out_ex0_bits_bypassCtrl_bypassDelay_0",
            "out_ex0_bits_bypassCtrl_bypassDelay_1",
            "out_ex0_bits_bypassCtrl_bypassDelay_2",
            "out_ex0_bits_bypassCtrl_bypassSource_0_idx",
            "out_ex0_bits_bypassCtrl_bypassSource_1_idx",
            "out_ex0_bits_bypassCtrl_bypassSource_2_idx",
            "out_ex0_bits_bypassCtrl_gpRen_0",
            "out_ex0_bits_bypassCtrl_fpRen_0",
            "out_ex0_bits_bypassCtrl_vpRen_0",
            "out_vpWbNext_wen",
        ),
    ),
    GroupSpec(
        "wb.exec",
        "C-EXEC-WB",
        "G-WB",
        EXEC_WB,
        (
            "out_ex0_bits_ctrl_latency",
            "out_ex0_bits_ctrl_vpWen",
            "out_ex0_bits_ctrl_v0Wen",
            "out_ex0_bits_ctrl_src12Rev",
            "out_ex0_bits_ctrl_pdest",
            "out_ex0_bits_ctrl_pdestV0",
            "out_vpWbNext_wen",
            "out_vpWbNext_pdest",
            "out_v0WbNext_wen",
            "out_v0WbNext_pdest",
            "out_robWbNext_valid",
            "out_robWbNext_bits_robIdx_value",
            "out_robWbNext_bits_exceptionVec_2",
        ),
    ),
    GroupSpec(
        "wb.wakeup",
        "C-WAKEUP",
        "G-WB",
        WAKEUP,
        (
            "out_vpWbM3Wakeup_wen",
            "out_vpWbM3Wakeup_pdest",
            "out_vpWbM3Wakeup_delay",
            "out_ex0_bits_ctrl_latency",
            "out_ex0_bits_ctrl_fuType",
        ),
    ),
    GroupSpec(
        "recovery.flush",
        "C-FLUSH",
        "G-RECOVERY",
        FLUSH,
        (
            "in_flush_valid",
            "in_flush_bits_robIdx_value",
            "in_flush_bits_robIdx_flag",
            "in_flush_bits_robIdx_isFormer",
            "in_flush_bits_level",
            "out_ex0_valid",
            "out_vpWbNext_wen",
        ),
    ),
    GroupSpec(
        "recovery.reset",
        "C-RESET",
        "G-RECOVERY",
        RESET,
        (
            "reset",
            "out_ex0_valid",
            "out_vpWbNext_wen",
            "out_v0WbNext_wen",
            "out_vpWbM3Wakeup_wen",
            "in_is0Next_valid",
        ),
    ),
)


# Auxiliary self-check group: local consistency sampling only, never formal
# functional coverage.  ``capture=False`` keeps it out of the functional JSON.
SELFCHECK_GROUP = CoverGroupDef(
    "coverage.selfcheck",
    (
        _point(
            "registry_consistent",
            {"bad": _one(0), "ok": _one(1)},
            "SELFCHECK - traceability registry consistency, not DUT functional credit",
        ),
    ),
)


def instantiate_selfcheck():
    """Instantiate the auxiliary group with ``capture=False`` when supported."""

    try:
        return SELFCHECK_GROUP.instantiate("coverage.selfcheck", capture=False)
    except TypeError:
        group = SELFCHECK_GROUP.instantiate("coverage.selfcheck")
        try:
            group.capture = False
        except Exception:  # pragma: no cover - best-effort for older Toffee
            pass
        return group


# ---------------------------------------------------------------------------
# Sampling entry points used by a monitor with an Execution.
# ---------------------------------------------------------------------------

def bind_group(spec: GroupSpec, clock, signals: Mapping[str, object]):
    """Instantiate one formal group and bind it to real DUT signal handles."""

    missing = [field for field in spec.fields if field not in signals]
    if missing:
        raise KeyError(
            f"coverage group {spec.name!r} is missing real DUT fields: {missing}"
        )
    group = spec.definition.instantiate(spec.name)
    fields = {field: signals[field] for field in spec.fields}
    group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
    return group


def build_execution(
    backend,
    clock,
    signals: Mapping[str, object],
    names: Iterable[str] | None = None,
):
    """Bind the requested groups and return the Toffee ``Execution``.

    ``signals`` maps the exact port name (for example ``out_ex0_valid``) to the
    live ``XData`` handle.  ``clock`` is the DUT clock handle.  ``names`` limits
    the selection to a subset of group names for targeted work.
    """

    wanted = set(names) if names is not None else None
    groups = []
    for spec in GROUP_SPECS:
        if wanted is not None and spec.name not in wanted:
            continue
        groups.append(bind_group(spec, clock, signals))
    return Execution(backend, coverage=groups)


# ---------------------------------------------------------------------------
# Derived-dimension helpers for snapshot-driven monitor sampling.
# ---------------------------------------------------------------------------

def is0_fail_combo(rd_fail: int, ld_cancel: int) -> int:
    """Return an index 0..3 for the four (RdFail, LdCancel) combinations."""

    return ((1 if rd_fail else 0) << 1) | (1 if ld_cancel else 0)


def flush_age(
    flush_flag: int,
    flush_value: int,
    flush_is_former: int,
    uop_flag: int,
    uop_value: int,
    uop_is_former: int,
) -> str:
    """Classify an in-flight uop age relative to a flush boundary.

    Mirrors the document result domain (same boundary or younger cancelled,
    strictly older survives) using the robIdx flag/value/isFormer fields.  It is
    a monitor-side classifier, not a replacement for the DUT comparator.
    """

    if flush_flag != uop_flag:
        return "wrap"
    if flush_is_former != uop_is_former:
        return "same" if flush_value == uop_value else "unknown"
    if flush_value == uop_value:
        return "same"
    return "younger" if uop_value > flush_value else "older"


def wakeup_level_hits(
    level_valid: Sequence[int],
    level_vp_wen: Sequence[int],
    level_latency: Sequence[int],
    fu_type_23: int,
    fu_type_25: int,
) -> Tuple[int, ...]:
    """Return which levels (0=is0 .. 3=ex0) produce a wakeup hit."""

    if fu_type_23 or fu_type_25:
        return tuple()
    hits = []
    for level in range(min(4, len(level_valid), len(level_vp_wen), len(level_latency))):
        if level_valid[level] and level_vp_wen[level] and level_latency[level] == level:
            hits.append(level)
    return tuple(hits)


def bypass_effective_channel(
    vp_ren: int,
    gp_ren: int,
    fp_ren: int,
    bypass_delay: int,
    bypass_idx: int,
) -> str:
    """Return the source selected for one bypass operand.

    ``gp_ren``/``fp_ren`` zero the read data; ``vp_ren`` with delay 0/1/2 picks
    ``vpWbM1/W0/W1[idx]`` while delay 3 falls back to the register read data.
    Illegal simultaneous ren combinations are returned as ``illegal`` and stay
    out-of-domain (OPEN-BYPASS-01).
    """

    active = [1 if vp_ren else 0, 1 if gp_ren else 0, 1 if fp_ren else 0]
    if sum(active) > 1:
        return "illegal"
    if gp_ren or fp_ren:
        return "masked_zero"
    if not vp_ren:
        return "read_data"
    if bypass_delay == 3:
        return "read_data"
    channel = {0: "vpWbM1", 1: "vpWbW0", 2: "vpWbW1"}
    if bypass_delay in channel and 0 <= bypass_idx <= 6:
        return f"{channel[bypass_delay]}_{bypass_idx}"
    return "illegal"


def consistency_issues() -> Tuple[str, ...]:
    """Return traceability/registry defects; empty means structurally sound.

    This checks only the coverage *declaration* (IDs, group fields and bins); a
    clean result is not functional coverage or a hardware pass.
    """

    issues = []
    if COVERAGE_POLICY.get("goal") != 100:
        issues.append("coverage goal must stay at 100 for formal points")
    if COVERAGE_POLICY.get("weight") != 1:
        issues.append("formal points must keep weight 1")
    if COVERAGE_POLICY.get("ignore"):
        issues.append("no bin may be ignored to obtain a green result")
    seen_checkpoints = set()
    for spec in GROUP_SPECS:
        if spec.checkpoint not in CHECKPOINT_TO_REQUIREMENT:
            issues.append(f"{spec.name}: unknown checkpoint {spec.checkpoint}")
        if spec.requirement != CHECKPOINT_TO_REQUIREMENT.get(spec.checkpoint):
            issues.append(f"{spec.name}: checkpoint/requirement mismatch")
        if REQUIREMENT_TO_BEHAVIOR_GROUP.get(spec.requirement) != spec.behavior_group:
            issues.append(f"{spec.name}: behavior group mismatch")
        if spec.capture is not True:
            issues.append(f"{spec.name}: formal group must capture")
        seen_checkpoints.add(spec.checkpoint)
        if len(set(spec.fields)) != len(spec.fields):
            issues.append(f"{spec.name}: duplicate field entries")
    missing = set(CHECKPOINT_TO_REQUIREMENT) - seen_checkpoints
    if missing:
        issues.append(f"checkpoints without a formal group: {sorted(missing)}")
    return tuple(issues)
