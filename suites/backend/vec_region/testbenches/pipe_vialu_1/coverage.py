"""Functional coverage for the IssuePipeVialu_1 vector issue pipe.

The definitions below map the design-spec behavior families
``G-ADMIT/G-RDADDR/G-OPERAND/G-EX0/G-WAKEUP/G-FLUSH/G-RDFAIL/G-RESPONSE/G-RESET``
to real, same-cycle DUT observations produced by :class:`env.IssuePipeEnv`.
Every point carries its requirement and checkpoint IDs in ``description`` so the
batched coverage review can trace the definition back to the verified spec.

Sampling is passive: the sample fields are built from actual output pins and
legal input values captured on the same rising edge.  No field in this module
computes a pass/fail verdict or an expected value; comparisons stay in the
model/checker path.

Coverage targets from the design spec:
``COV-NORMAL`` (admit/rdaddr/ex0 normal flow), ``COV-OPERAND`` (source select),
``COV-BOUNDARY`` (wakeup latency/fuType gates, idle) and ``COV-RECOVERY``
(flush, read failure, reset).
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


SAMPLING_ENTRY = (
    "env.IssuePipeEnv._sample_coverage -> coverage.FunctionalCoverage.sample -> "
    "CoverGroup.sample(fields, details=False); called after every real posedge clock"
)

CHECKPOINT_COVERAGE: Mapping[str, Mapping[str, Any]] = {
    "C-ADMIT": {"group": "admit", "points": ("pipeline_stage",), "scenarios": ("S-ADMIT-NORMAL", "S-ADMIT-IDLE", "S-ADMIT-BACK2BACK")},
    "C-ADMIT-FLUSH-MISS": {"group": "admit", "points": ("flush_ex0_identity_match",), "scenarios": ("S-ADMIT-FLUSH-MISS",)},
    "C-RDADDR": {"group": "rdaddr", "points": ("vp_ren_pattern", "v0vl_gate", "rd_identity_passthrough"), "scenarios": ("S-RDADDR-REN-ALL", "S-RDADDR-REN-MIX", "S-RDADDR-IDLE")},
    "C-OBS-01": {"group": "rdaddr", "points": ("psrc7_driven",), "scenarios": ("S-RDADDR-PSRC7",)},
    "C-OPERAND": {"group": "operand", "points": ("operand_src_relation", "imm_field_present"), "scenarios": ("S-OPERAND-RF", "S-OPERAND-IMM", "S-OPERAND-MIX", "S-OPERAND-IMM-MISS")},
    "C-OBS-02": {"group": "operand", "points": ("v0_data_value",), "scenarios": ("S-OPERAND-V0",)},
    "C-EX0": {"group": "ex0", "points": ("ex0_valid", "ex0_vpwen"), "scenarios": ("S-EX0-LAUNCH", "S-EX0-FLUSH-IS2", "S-EX0-FLUSH-EX0")},
    "C-OBS-03": {"group": "ex0", "points": ("dropped_field_bits",), "scenarios": ("S-EX0-DROPPED-FIELDS",)},
    "C-WAKEUP": {"group": "wakeup", "points": ("wakeup_wen", "wakeup_latency", "wakeup_pdest_zero", "wakeup_delay"), "scenarios": ("S-WAKEUP-LATENCY", "S-WAKEUP-FUTYPE-EXCLUDE", "S-WAKEUP-VPWEN-OFF", "S-WAKEUP-MULTI")},
    "C-FLUSH-HIT": {"group": "flush", "points": ("flush_requested", "flush_ex0_identity_match", "post_flush_stage"), "scenarios": ("S-FLUSH-HIT", "S-FLUSH-LEVELS")},
    "C-FLUSH-MISS": {"group": "flush", "points": ("flush_requested", "flush_ex0_identity_match", "post_flush_stage"), "scenarios": ("S-FLUSH-MISS",)},
    "C-RDFAIL": {"group": "rdfail", "points": ("rdfail_combo", "is0_fail", "rdfail_combo_x_is0_fail"), "scenarios": ("S-RDFAIL-AND", "S-RDFAIL-NONAND", "S-RDFAIL-WTFAIL")},
    "C-RESPONSE": {"group": "response", "points": ("is0_success", "is0_fail", "is1_success", "is1_fail"), "scenarios": ("S-RESPONSE-LEVELS",)},
    "C-RESET": {"group": "reset", "points": ("reset_level", "reset_pipeline_stage", "reset_level_x_stage"), "scenarios": ("S-RESET-INFLIGHT", "S-RESET-RELEASE", "S-RESET-PAYLOAD")},
}

GROUP_CONTRACTS: Mapping[str, Mapping[str, str]] = {
    "admit": {
        "legal_stimulus": "env.dispatch(IssueUop(robIdx..., psrc..., vpRen...)) with robIdx flushed only for the miss scenario; env.idle() for empty cycles",
        "sampling_edge": "posedge clock after each Step, reading is1 vp read-request/is1Resp.success/out_ex0_valid",
        "comparison": "test/model checks stage sequence and flush survival against the legal input sequence; coverage only classifies observed stage",
    },
    "rdaddr": {
        "legal_stimulus": "env.dispatch with vpRen_0/1/2 all-off/all-on/mixed, psrcV0/psrcVl valid, psrc[7] set; env.snapshot at is1 read-request edge",
        "sampling_edge": "posedge clock while the real out_is1VpRdAddrNext_* request is visible",
        "comparison": "test compares ren/addr/robIdx/chanelIdx against input psrc/vpRen; coverage bins the observed ren pattern and identity match",
    },
    "operand": {
        "legal_stimulus": "env.dispatch with vpRen all-on/all-off/mixed and env.set_read_data providing lane values before the is2->ex0 sample",
        "sampling_edge": "posedge clock on the registered out_ex0 data_src/data_v0/data_imm fields",
        "comparison": "test/model checks each source against RF-return or immediate-extension expected; coverage classifies equality to offered RF lane data only",
    },
    "ex0": {
        "legal_stimulus": "legal uop advanced to ex0, optionally with flush targeting is2/ex0; vxsatWen/vtype fields set for dropped-field scenario",
        "sampling_edge": "posedge clock when out_ex0_valid is observed (registered copy one edge after VFEX3 sample)",
        "comparison": "test compares ex0 fields to the expected uop snapshot; coverage records valid/vpWen and dropped-field bit class",
    },
    "wakeup": {
        "legal_stimulus": "uop with latency 0..3, vpWen=1/0 and fuType[23]/[25] combinations advanced through each stage",
        "sampling_edge": "posedge clock on out_vpWbM3Wakeup_wen/pdest/delay together with ex0 latency",
        "comparison": "test checks latency-to-stage matching and fuType exclusion; coverage records wen/pdest/delay/latency classes",
    },
    "flush": {
        "legal_stimulus": "env.set_flush(valid=1, robIdx...) before a Step, with a live uop in is0/is1/is2/ex0; miss control uses a different robIdx",
        "sampling_edge": "posedge clock on in_flush_* and the visible ex0/vp-read robIdx, plus the next-stage snapshot",
        "comparison": "test checks hit cancellation and miss survival against robIdx comparison; coverage records flush request and visible identity match",
    },
    "rdfail": {
        "legal_stimulus": "env.dispatch(..., rd_fail, ld_cancel) for the four legal input combinations with an is0 uop",
        "sampling_edge": "posedge clock on out_is0Resp_fail together with the presented inputs",
        "comparison": "test checks only RdFail&LdCancel reports fail and blocks is1; coverage cross records input combo x observed fail level",
    },
    "response": {
        "legal_stimulus": "advance/idle/fail cycles produced by env.dispatch/idle with is2Next_valid 0/1",
        "sampling_edge": "posedge clock on all four response output pins",
        "comparison": "test checks is0.success=0, is1.fail=0, is1.success=is2Next_valid, is0.fail=is0_valid&is0Failed; coverage records raw levels",
    },
    "reset": {
        "legal_stimulus": "env.reset() with uops in flight, then env.dispatch a new uop after release",
        "sampling_edge": "posedge clock on the real reset pin and observed pipeline stage",
        "comparison": "test checks valid clearing/no ghost advance and post-release acceptance; coverage cross records asserted/reset stage and released stages",
    },
}


def _values(*values: int) -> Bin:
    return Bin.values(*values)


BEHAVIOR_GROUPS: Mapping[str, Mapping[str, Any]] = {
    "admit": {
        "requirement": "R-ADMIT",
        "checkpoints": ("C-ADMIT", "C-ADMIT-FLUSH-MISS"),
        "cov_target": ("COV-NORMAL", "COV-BOUNDARY"),
        "observe": ("out_is1VpRdAddrNext_*_ren", "out_is1Resp_success", "out_ex0_valid"),
        "scenarios": (
            "S-ADMIT-NORMAL",
            "S-ADMIT-IDLE",
            "S-ADMIT-BACK2BACK",
            "S-ADMIT-FLUSH-MISS",
        ),
    },
    "rdaddr": {
        "requirement": "R-RDADDR",
        "checkpoints": ("C-RDADDR", "C-OBS-01"),
        "cov_target": ("COV-NORMAL",),
        "observe": (
            "out_is1VpRdAddrNext_*_ren/addr/robIdx",
            "out_is1V0RdAddrNext_0_*",
            "out_is1VlRdAddrNext_0_*",
        ),
        "scenarios": (
            "S-RDADDR-REN-ALL",
            "S-RDADDR-REN-MIX",
            "S-RDADDR-IDLE",
            "S-RDADDR-PSRC7",
        ),
    },
    "operand": {
        "requirement": "R-OPERAND",
        "checkpoints": ("C-OPERAND", "C-OBS-02"),
        "cov_target": ("COV-OPERAND",),
        "observe": ("out_ex0_bits_data_src_0/1/2", "out_ex0_bits_data_v0", "out_ex0_bits_data_vl"),
        "scenarios": (
            "S-OPERAND-RF",
            "S-OPERAND-IMM",
            "S-OPERAND-MIX",
            "S-OPERAND-IMM-MISS",
            "S-OPERAND-V0",
        ),
    },
    "ex0": {
        "requirement": "R-EX0",
        "checkpoints": ("C-EX0", "C-OBS-03"),
        "cov_target": ("COV-NORMAL", "COV-RECOVERY"),
        "observe": (
            "out_ex0_valid",
            "out_ex0_bits_ctrl_vpWen",
            "out_ex0_bits_ctrl_vxsatWen",
            "out_ex0_bits_ctrl_vtype_illegal",
            "out_ex0_bits_ctrl_vtype_vlmul",
        ),
        "scenarios": (
            "S-EX0-LAUNCH",
            "S-EX0-FLUSH-IS2",
            "S-EX0-FLUSH-EX0",
            "S-EX0-DROPPED-FIELDS",
        ),
    },
    "wakeup": {
        "requirement": "R-WAKEUP",
        "checkpoints": ("C-WAKEUP",),
        "cov_target": ("COV-BOUNDARY",),
        "observe": ("out_vpWbM3Wakeup_wen", "out_vpWbM3Wakeup_pdest", "out_vpWbM3Wakeup_delay"),
        "scenarios": (
            "S-WAKEUP-LATENCY",
            "S-WAKEUP-FUTYPE-EXCLUDE",
            "S-WAKEUP-VPWEN-OFF",
            "S-WAKEUP-MULTI",
        ),
    },
    "flush": {
        "requirement": "R-FLUSH",
        "checkpoints": ("C-FLUSH-HIT", "C-FLUSH-MISS"),
        "cov_target": ("COV-RECOVERY",),
        "observe": ("in_flush_*", "out_ex0_bits_ctrl_robIdx_*", "pipeline_stage"),
        "scenarios": (
            "S-FLUSH-HIT",
            "S-FLUSH-MISS",
            "S-FLUSH-LEVELS",
            "S-FLUSH-SEMANTICS",
        ),
    },
    "rdfail": {
        "requirement": "R-RDFAIL",
        "checkpoints": ("C-RDFAIL",),
        "cov_target": ("COV-RECOVERY",),
        "observe": ("in_is0RdFail", "in_is0LdCancel", "out_is0Resp_fail"),
        "scenarios": ("S-RDFAIL-AND", "S-RDFAIL-NONAND", "S-RDFAIL-WTFAIL"),
    },
    "response": {
        "requirement": "R-RESPONSE",
        "checkpoints": ("C-RESPONSE",),
        "cov_target": ("COV-NORMAL", "COV-BOUNDARY"),
        "observe": (
            "out_is0Resp_success",
            "out_is0Resp_fail",
            "out_is1Resp_success",
            "out_is1Resp_fail",
        ),
        "scenarios": ("S-RESPONSE-LEVELS",),
    },
    "reset": {
        "requirement": "R-RESET",
        "checkpoints": ("C-RESET",),
        "cov_target": ("COV-RECOVERY",),
        "observe": ("reset", "pipeline_stage"),
        "scenarios": ("S-RESET-INFLIGHT", "S-RESET-RELEASE", "S-RESET-PAYLOAD"),
    },
}


def _definition(
    name: str,
    points: Sequence[CoverPointDef],
    *,
    crosses: Sequence[CrossDef] = (),
    description: str,
) -> CoverGroupDef:
    return CoverGroupDef(name, tuple(points), tuple(crosses), description=description)


_ADMIT = _definition(
    "admit",
    (
        CoverPointDef(
            "pipeline_stage",
            {
                "idle": _values(0),
                "is1_read_request": _values(1),
                "is2_ready": _values(2),
                "ex0_launch": _values(3),
            },
            description=(
                "C-ADMIT: per-posedge accepted uop stage; 0=no read request/ex0, "
                "1=is1 read request, 2=is1Resp.success (is2Next_valid), 3=ex0 valid"
            ),
        ),
        CoverPointDef(
            "flush_ex0_identity_match",
            {"no_match": _values(0), "match_ex0_robIdx": _values(1)},
            description=(
                "C-ADMIT-FLUSH-MISS / C-FLUSH-HIT / C-FLUSH-MISS: same-cycle flush "
                "compared with real ex0 robIdx output; 0=no matching live ex0 uop, "
                "1=flush robIdx equals visible ex0 robIdx"
            ),
        ),
    ),
    description=(
        "requirement R-ADMIT; checkpoints C-ADMIT,C-ADMIT-FLUSH-MISS; "
        "observe is1 read-request, is1Resp.success, ex0_valid and flush/ex0 identity; "
        "scenarios S-ADMIT-NORMAL,S-ADMIT-IDLE,S-ADMIT-BACK2BACK,S-ADMIT-FLUSH-MISS"
    ),
)

_RDADDR = _definition(
    "rdaddr",
    (
        CoverPointDef(
            "vp_ren_pattern",
            {
                "all_off": _values(0),
                "one_enabled": _values(1, 2, 4),
                "two_enabled": _values(3, 5, 6),
                "all_on": _values(7),
            },
            description=(
                "C-RDADDR: vpRen_0/1/2 observed on out_is1VpRdAddrNext_*_ren as a "
                "3-bit pattern while is1Next_valid is high"
            ),
        ),
        CoverPointDef(
            "v0vl_gate",
            {
                "none": _values(0),
                "v0_only": _values(1),
                "vl_only": _values(2),
                "both": _values(3),
            },
            description=(
                "C-RDADDR: real V0/VL read-enable gate combination on "
                "out_is1V0RdAddrNext_0_ren and out_is1VlRdAddrNext_0_ren"
            ),
        ),
        CoverPointDef(
            "rd_identity_passthrough",
            {
                "no_request": _values(0),
                "identity_match": _values(1),
            },
            description=(
                "C-RDADDR: comparison of real is1 read-address robIdx/chanelIdx output "
                "against the legal dispatched uop identity; 1=match. A mismatch is an "
                "IssuePipeChecker.check_read_request violation, not a legal functional "
                "class, so it is asserted by the checker rather than binned here."
            ),
        ),
        CoverPointDef(
            "psrc7_driven",
            {"clear": _values(0), "set": _values(1)},
            description=(
                "C-OBS-01: legal uop psrc[7] input class driven while its truncated "
                "7-bit addr is observed; consumer width contract remains open"
            ),
        ),
    ),
    description=(
        "requirement R-RDADDR; checkpoints C-RDADDR,C-OBS-01; observe "
        "out_is1VpRdAddrNext_*, out_is1V0RdAddrNext_0_*, out_is1VlRdAddrNext_0_* and "
        "input psrc[7]; scenarios S-RDADDR-REN-ALL,S-RDADDR-REN-MIX,S-RDADDR-IDLE,S-RDADDR-PSRC7"
    ),
)

_OPERAND = _definition(
    "operand",
    (
        CoverPointDef(
            "operand_src_relation",
            {
                "no_ex0": _values(0),
                "equals_rf_data": _values(1),
                "other_value": _values(2),
            },
            description=(
                "C-OPERAND: real out_ex0_bits_data_src_0/1/2 compared with the "
                "environment-supplied vpReadData lane values; 1=equal, 2=different"
            ),
        ),
        CoverPointDef(
            "v0_data_value",
            {"zero": _values(0), "nonzero": _values(1)},
            description=(
                "C-OBS-02: out_ex0_bits_data_v0 observed value class; top level has no "
                "V0 read-data input, so V0 source correctness stays open"
            ),
        ),
        CoverPointDef(
            "imm_field_present",
            {"cannot_observe": _values(0), "observed": _values(1)},
            description=(
                "C-OPERAND: out_ex0_bits_data_imm sampled with an active ex0 uop; "
                "immediate extension encoding remains an inferred oracle"
            ),
        ),
    ),
    description=(
        "requirement R-OPERAND; checkpoints C-OPERAND,C-OBS-02; observe "
        "out_ex0_bits_data_src_0/1/2, data_v0, data_vl, data_imm at a real ex0 sample; "
        "scenarios S-OPERAND-RF,S-OPERAND-IMM,S-OPERAND-MIX,S-OPERAND-IMM-MISS,S-OPERAND-V0"
    ),
)

_EX0 = _definition(
    "ex0",
    (
        CoverPointDef(
            "ex0_valid",
            {"idle": _values(0), "launched": _values(1)},
            description=(
                "C-EX0: out_ex0_valid observed on the registered ex0 copy; launch "
                "sampling is one posedge after the is2->ex0 VFEX3 sample"
            ),
        ),
        CoverPointDef(
            "ex0_vpwen",
            {"clear": _values(0), "set": _values(1)},
            description="C-EX0: out_ex0_bits_ctrl_vpWen field with valid ex0 launch",
        ),
        CoverPointDef(
            "dropped_field_bits",
            {"all_clear": _values(0), "any_set": _values(1, 2, 3, 4, 5, 6, 7)},
            description=(
                "C-OBS-03: out_ex0 vxsatWen/vtype_illegal/vtype_vlmul packed as 3 bits; "
                "these fields are not wired to the internal VFEX3"
            ),
        ),
    ),
    description=(
        "requirement R-EX0; checkpoints C-EX0,C-OBS-03; observe out_ex0_valid, "
        "out_ex0_bits_ctrl_vpWen and dropped vxsatWen/vtype_illegal/vtype_vlmul; "
        "scenarios S-EX0-LAUNCH,S-EX0-FLUSH-IS2,S-EX0-FLUSH-EX0,S-EX0-DROPPED-FIELDS"
    ),
)

_WAKEUP = _definition(
    "wakeup",
    (
        CoverPointDef(
            "wakeup_wen",
            {"no_broadcast": _values(0), "broadcast": _values(1)},
            description="C-WAKEUP: out_vpWbM3Wakeup_wen observed every sampling edge",
        ),
        CoverPointDef(
            "wakeup_latency",
            {"latency0": _values(0), "latency1": _values(1), "latency2": _values(2), "latency3": _values(3)},
            description=(
                "C-WAKEUP: latency field of the launched ex0 uop (out_ex0_bits_ctrl_latency) "
                "observed when the matching wakeup is sampled"
            ),
        ),
        CoverPointDef(
            "wakeup_pdest_zero",
            {"zero_target": _values(0), "nonzero_target": _values(1)},
            description=(
                "C-WAKEUP: observed out_vpWbM3Wakeup_pdest[6:0] class; pdest[7] truncation "
                "stays open under OPEN-OBS-01"
            ),
        ),
        CoverPointDef(
            "wakeup_delay",
            {"zero_delay": _values(0)},
            description=(
                "C-WAKEUP/R-WAKEUP: out_vpWbM3Wakeup_delay observed; contract constant 0. "
                "A nonzero delay is an assertion violation, not a legal functional bin."
            ),
        ),
    ),
    description=(
        "requirement R-WAKEUP; checkpoints C-WAKEUP; observe "
        "out_vpWbM3Wakeup_wen/pdest/delay and launched latency; scenarios "
        "S-WAKEUP-LATENCY,S-WAKEUP-FUTYPE-EXCLUDE,S-WAKEUP-VPWEN-OFF,S-WAKEUP-MULTI"
    ),
)

_FLUSH = _definition(
    "flush",
    (
        CoverPointDef(
            "flush_requested",
            {"none": _values(0), "valid": _values(1)},
            description="C-FLUSH-HIT / C-FLUSH-MISS: real in_flush_valid input class",
        ),
        CoverPointDef(
            "flush_ex0_identity_match",
            {"no_live_ex0_match": _values(0), "ex0_identity_match": _values(1)},
            description=(
                "C-FLUSH-HIT / C-FLUSH-MISS: actual flush robIdx compared with the "
                "visible ex0 robIdx output; 1=hit candidate, 0=miss or no live ex0"
            ),
        ),
        CoverPointDef(
            "post_flush_stage",
            {
                "idle": _values(0),
                "is1_read_request": _values(1),
                "is2_ready": _values(2),
                "ex0_launch": _values(3),
            },
            description=(
                "C-FLUSH-HIT / C-FLUSH-MISS: sampled pipeline stage after a flush edge "
                "to show cancellation versus survival"
            ),
        ),
    ),
    description=(
        "requirement R-FLUSH; checkpoints C-FLUSH-HIT,C-FLUSH-MISS; observe "
        "in_flush_* against real vp read-address/ex0 robIdx and post-flush stage; "
        "scenarios S-FLUSH-HIT,S-FLUSH-MISS,S-FLUSH-LEVELS,S-FLUSH-SEMANTICS"
    ),
)

_RDFAIL = _definition(
    "rdfail",
    (
        CoverPointDef(
            "rdfail_combo",
            {
                "neither": _values(0),
                "ldcancel_only": _values(1),
                "rdfail_only": _values(2),
                "rd_fail_and_ldcancel": _values(3),
            },
            description=(
                "C-RDFAIL: legal (in_is0RdFail,in_is0LdCancel) stimulus combinations "
                "0..3 presented with an is0 uop"
            ),
        ),
        CoverPointDef(
            "is0_fail",
            {"no_fail": _values(0), "fail": _values(1)},
            description="C-RDFAIL: out_is0Resp_fail response level for the sampled stimulus",
        ),
    ),
    crosses=(
        CrossDef(
            "rdfail_combo_x_is0_fail",
            ("rdfail_combo", "is0_fail"),
            include=(
                ("neither", "no_fail"),
                ("ldcancel_only", "no_fail"),
                ("rdfail_only", "no_fail"),
                ("rd_fail_and_ldcancel", "fail"),
            ),
            description="C-RDFAIL: input combination x observed fail response",
        ),
    ),
    description=(
        "requirement R-RDFAIL; checkpoints C-RDFAIL; observe the four legal "
        "(RdFail,LdCancel) inputs and real out_is0Resp_fail; scenarios "
        "S-RDFAIL-AND,S-RDFAIL-NONAND,S-RDFAIL-WTFAIL"
    ),
)

_RESPONSE = _definition(
    "response",
    (
        CoverPointDef(
            "is0_success",
            {"low": _values(0)},
            description=(
                "C-RESPONSE/R-RESPONSE: out_is0Resp_success sampled per cycle; assignment "
                "constant 0. The checker asserts the constant; high is a violation, not a "
                "legal functional bin."
            ),
        ),
        CoverPointDef(
            "is0_fail",
            {"low": _values(0), "high": _values(1)},
            description="C-RESPONSE: out_is0Resp_fail sampled per cycle",
        ),
        CoverPointDef(
            "is1_success",
            {"low": _values(0), "high": _values(1)},
            description="C-RESPONSE: out_is1Resp_success sampled per cycle; assignment fact tracks is2Next_valid",
        ),
        CoverPointDef(
            "is1_fail",
            {"low": _values(0)},
            description=(
                "C-RESPONSE/R-RESPONSE: out_is1Resp_fail sampled per cycle; assignment "
                "constant 0. The checker asserts the constant; high is a violation, not a "
                "legal functional bin."
            ),
        ),
    ),
    description=(
        "requirement R-RESPONSE; checkpoints C-RESPONSE; observe all four response "
        "levels on real output pins; scenario S-RESPONSE-LEVELS"
    ),
)

_RESET = _definition(
    "reset",
    (
        CoverPointDef(
            "reset_level",
            {"released": _values(0), "asserted": _values(1)},
            description="C-RESET: real reset pin level observed at the rising edge",
        ),
        CoverPointDef(
            "reset_pipeline_stage",
            {
                "idle": _values(0),
                "is1_read_request": _values(1),
                "is2_ready": _values(2),
                "ex0_launch": _values(3),
            },
            description="C-RESET: pipeline stage observed after the reset edge",
        ),
    ),
    crosses=(
        CrossDef(
            "reset_level_x_stage",
            ("reset_level", "reset_pipeline_stage"),
            include=tuple(("asserted", stage) for stage in ("idle",))
            + tuple(("released", stage) for stage in ("idle", "is1_read_request", "is2_ready", "ex0_launch")),
            description="C-RESET: reset assertion observed with cleared valid, release observed with normal stages",
        ),
    ),
    description=(
        "requirement R-RESET; checkpoints C-RESET; observe reset pin and real pipeline "
        "stage; scenarios S-RESET-INFLIGHT,S-RESET-RELEASE,S-RESET-PAYLOAD"
    ),
)


FORMAL_DEFINITIONS: Mapping[str, CoverGroupDef] = {
    "admit": _ADMIT,
    "rdaddr": _RDADDR,
    "operand": _OPERAND,
    "ex0": _EX0,
    "wakeup": _WAKEUP,
    "flush": _FLUSH,
    "rdfail": _RDFAIL,
    "response": _RESPONSE,
    "reset": _RESET,
}


def build_coverage_groups(*, capture: bool = True) -> dict[str, Any]:
    """Instantiate one fresh formal group per behavior family for one test."""
    return {
        name: definition.instantiate(f"IssuePipeVialu_1.{name}", capture=capture)
        for name, definition in FORMAL_DEFINITIONS.items()
    }


_SELF_CHECK = CoverGroupDef(
    "selfcheck",
    (
        CoverPointDef(
            "plumbing_seen",
            {"unseen": _values(0), "seen": _values(1)},
            description="selfcheck-only: local sample plumbing seen; capture=False, not functional DUT credit",
        ),
    ),
    description="selfcheck-only coverage group; capture=False, report() assertions only",
)


def build_self_check_group() -> Any:
    return _SELF_CHECK.instantiate("IssuePipeVialu_1.selfcheck", capture=False)


def pipeline_stage(observation: Any) -> int:
    """Classify the real output stage sampled on this edge (0..3)."""
    any_read = any(int(value) for value in getattr(observation, "vp_rd_ren", ()))
    if any_read:
        return 1
    if int(getattr(observation, "is1_success", 0)):
        return 2
    if int(getattr(observation, "ex0_valid", 0)):
        return 3
    return 0


def _sample_fields(
    observation: Any,
    *,
    flush_valid: int = 0,
    flush_robIdx: Sequence[int] = (0, 0, 0),
    rd_fail: int = 0,
    ld_cancel: int = 0,
    psrc7_driven: int = 0,
    rf_lanewise: Sequence[int] = (),
    reset_level: int = 0,
) -> dict[str, int]:
    stage = pipeline_stage(observation)
    vp_ren = tuple(int(value) for value in getattr(observation, "vp_rd_ren", (0, 0, 0)))
    ren_pattern = (vp_ren[0] & 1) | ((vp_ren[1] & 1) << 1) | ((vp_ren[2] & 1) << 2)
    v0vl = (int(getattr(observation, "v0_rd_ren", 0)) & 1) | (
        (int(getattr(observation, "vl_rd_ren", 0)) & 1) << 1
    )
    ex0_valid = int(getattr(observation, "ex0_valid", 0))
    ex0_identity = (
        int(getattr(observation, "ex0_robIdx_flag", 0)),
        int(getattr(observation, "ex0_robIdx_value", 0)),
        int(getattr(observation, "ex0_robIdx_isFormer", 0)),
    )
    flush_ident = tuple(int(value) for value in flush_robIdx)
    flush_match = int(bool(flush_valid) and bool(ex0_valid) and flush_ident == ex0_identity)

    identity = 0
    rd_identities = tuple(getattr(observation, "vp_rd_identity", ()))
    rd_chanels = tuple(getattr(observation, "vp_rd_chanel", ()))
    expected_identity = getattr(observation, "rd_expected_identity", None)
    expected_chanel = int(getattr(observation, "rd_expected_chanel", 0))
    if any(vp_ren):
        if expected_identity is None or len(rd_identities) < 3 or len(rd_chanels) < 3:
            identity = 2
        else:
            active = [index for index, enabled in enumerate(vp_ren) if enabled]
            expected = tuple(int(value) for value in expected_identity)
            identity = 1 if all(
                tuple(int(value) for value in rd_identities[index]) == expected
                and int(rd_chanels[index]) == expected_chanel
                for index in active
            ) else 2

    src_values = tuple(getattr(observation, "ex0_data_src", (0, 0, 0)))
    rf_values = tuple(int(value) for value in rf_lanewise)
    if not ex0_valid:
        operand_relation = 0
    elif src_values and rf_values and tuple(src_values) == rf_values:
        operand_relation = 1
    else:
        operand_relation = 2

    dropped = (
        (int(getattr(observation, "ex0_vxsatWen", 0)) & 1)
        | ((int(getattr(observation, "ex0_vtype_illegal", 0)) & 1) << 1)
        | ((int(getattr(observation, "ex0_vtype_vlmul", 0)) & 1) << 2)
    )

    return {
        "pipeline_stage": stage,
        "flush_ex0_identity_match": flush_match,
        "vp_ren_pattern": ren_pattern,
        "v0vl_gate": v0vl,
        "rd_identity_passthrough": identity,
        "psrc7_driven": int(bool(psrc7_driven)),
        "operand_src_relation": operand_relation,
        "v0_data_value": int(bool(getattr(observation, "ex0_data_v0", 0))),
        "imm_field_present": int(bool(ex0_valid)),
        "ex0_valid": ex0_valid,
        "ex0_vpwen": int(getattr(observation, "ex0_vpWen", 0)),
        "dropped_field_bits": dropped,
        "wakeup_wen": int(getattr(observation, "wakeup_wen", 0)),
        "wakeup_latency": int(getattr(observation, "ex0_latency", 0)) & 3,
        "wakeup_pdest_zero": int(bool(getattr(observation, "wakeup_pdest", 0))),
        "wakeup_delay": int(getattr(observation, "wakeup_delay", 0)) & 3,
        "flush_requested": int(bool(flush_valid)),
        "post_flush_stage": stage,
        "rdfail_combo": (int(bool(ld_cancel)) << 0) | (int(bool(rd_fail)) << 1),
        "is0_fail": int(getattr(observation, "is0_fail", 0)) & 1,
        "is0_success": int(getattr(observation, "is0_success", 0)) & 1,
        "is1_success": int(getattr(observation, "is1_success", 0)) & 1,
        "is1_fail": int(getattr(observation, "is1_fail", 0)) & 1,
        "reset_level": int(bool(reset_level)),
        "reset_pipeline_stage": stage,
    }


class FunctionalCoverage:
    """Passive sampler for one real DUT; owns fresh groups for one test case."""

    def __init__(self, *, capture: bool = True):
        self.groups = build_coverage_groups(capture=capture)
        self.self_check = build_self_check_group()
        self.samples = 0
        self.last_fields: dict[str, int] = {}

    def sample(
        self,
        observation: Any,
        *,
        flush_valid: int = 0,
        flush_robIdx: Sequence[int] = (0, 0, 0),
        rd_fail: int = 0,
        ld_cancel: int = 0,
        psrc7_driven: int = 0,
        rf_lanewise: Sequence[int] = (),
        reset_level: int = 0,
    ) -> dict[str, int]:
        fields = _sample_fields(
            observation,
            flush_valid=flush_valid,
            flush_robIdx=flush_robIdx,
            rd_fail=rd_fail,
            ld_cancel=ld_cancel,
            psrc7_driven=psrc7_driven,
            rf_lanewise=rf_lanewise,
            reset_level=reset_level,
        )
        for group in self.groups.values():
            group.sample(fields, details=False)
        self.self_check.sample({"plumbing_seen": 1}, details=False)
        self.samples += 1
        self.last_fields = fields
        return fields

    def reports(self) -> dict[str, Any]:
        return {name: group.report() for name, group in self.groups.items()}

    def self_check_report(self) -> dict[str, Any]:
        return self.self_check.report()
