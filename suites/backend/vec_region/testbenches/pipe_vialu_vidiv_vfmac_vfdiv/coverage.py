"""Functional coverage model for IssuePipeVialuVidivVfmacVfdiv.

The model follows the verified design/verification specifications:

- ``docs/spec/design/IssuePipeVialuVidivVfmacVfdiv.md`` behaviour groups
  (``G-*``), requirements (``R-*``) and checkpoints (``C-*``).
- ``docs/spec/verification/IssuePipeVialuVidivVfmacVfdiv.md`` equivalence
  classes and scenario ids (``S-*``).

Every declared group maps a behaviour family to a real observation object.
Cover points sample the actual DUT pins listed in ``FIELD_PINS`` on the
rising edge of ``clock``; the group ``description`` keeps the checkpoint /
scenario ids so the coverage JSON can be audited against the specification.

This module only defines the groups, bins and sampling wiring. It does not
run the DUT, does not compare values and does not claim functional pass.
The environment/test stages consume ``build_coverage_groups`` and attach the
returned groups to the single ``Execution``; the real sampling path is then
verified by the same signed run.
"""

from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Execution, RisingEdge


def _bin(*values):
    """Build a value bin, tolerating both varargs and single-value APIs."""
    try:
        return Bin.values(*values)
    except TypeError:
        return Bin.values(values[0])


def _nonzero_bin(width):
    """One bin matching every non-zero value of a small field."""
    return _bin(*range(1, 1 << width))


def _enum_bins(prefix, width):
    """One bin per value of a small field, named ``prefix_<value>``."""
    return {f"{prefix}_{value}": _bin(value) for value in range(1 << width)}


def _value_bins(prefix, values):
    """One bin per documented legal value, named ``prefix_<value>``.

    Used where the field encoding has a confirmed legal subset (for example
    ``immType`` 8/9 and ``vsew`` 0..3); values outside that subset are not
    legal stimulus and must not inflate the coverage denominator.
    """
    return {f"{prefix}_{value}": _bin(value) for value in values}


def _binary_bins(zero_name, one_name):
    """Two bins for a one-bit field."""
    return {zero_name: _bin(0), one_name: _bin(1)}


# ---------------------------------------------------------------------------
# Field map: coverage field name -> real DUT pin attribute.
#
# Inputs are sampled where the specification defines the stimulus class;
# outputs are sampled where the specification defines the observation object.
# No field is invented: a pin missing from this map must be treated as a
# specification/observation gap instead of being defaulted to zero.
# ---------------------------------------------------------------------------
FIELD_PINS = {
    # is0 acceptance / flush / failure inputs
    "is0_offer": "in_is0Next_valid",
    "flush_request": "in_flush_valid",
    "flush_level": "in_flush_bits_level",
    "flush_rob_flag": "in_flush_bits_robIdx_flag",
    "flush_rob_value": "in_flush_bits_robIdx_value",
    "flush_is_former": "in_flush_bits_robIdx_isFormer",
    "is0_rd_fail": "in_is0RdFail",
    "is0_wt_fail": "in_is0WtFail",
    "is0_ld_cancel": "in_is0LdCancel",
    "is2_fp_rd_fail": "in_is2FpRdFailNext_0",
    "in_imm_type": "in_is0Next_bits_immType",
    "in_latency": "in_is0Next_bits_latency",
    "in_frm": "in_frm",
    "in_vxrm": "in_vxrm",
    # is0/is1 responses
    "is0_resp_fail": "out_is0Resp_fail",
    "is0_resp_success": "out_is0Resp_success",
    "is1_resp_fail": "out_is1Resp_fail",
    "is1_resp_success": "out_is1Resp_success",
    # is1 read requests
    "fp_rd_ren": "out_is1FpRdAddrNext_0_ren",
    "fp_rd_addr": "out_is1FpRdAddrNext_0_addr",
    "vp_rd_ren_0": "out_is1VpRdAddrNext_0_ren",
    "vp_rd_addr_0": "out_is1VpRdAddrNext_0_addr",
    "vp_rd_ren_1": "out_is1VpRdAddrNext_1_ren",
    "vp_rd_addr_1": "out_is1VpRdAddrNext_1_addr",
    "vp_rd_ren_2": "out_is1VpRdAddrNext_2_ren",
    "vp_rd_addr_2": "out_is1VpRdAddrNext_2_addr",
    "v0_rd_ren": "out_is1V0RdAddrNext_0_ren",
    "v0_rd_addr": "out_is1V0RdAddrNext_0_addr",
    "vl_rd_ren": "out_is1VlRdAddrNext_0_ren",
    "vl_rd_addr": "out_is1VlRdAddrNext_0_addr",
    # ex0 operand assembly controls and payload
    "ex0_vp_ren_0": "out_ex0_bits_bypassCtrl_vpRen_0",
    "ex0_vp_ren_1": "out_ex0_bits_bypassCtrl_vpRen_1",
    "ex0_vp_ren_2": "out_ex0_bits_bypassCtrl_vpRen_2",
    "ex0_fp_ren_0": "out_ex0_bits_bypassCtrl_fpRen_0",
    "ex0_fp_ren_1": "out_ex0_bits_bypassCtrl_fpRen_1",
    "ex0_fp_ren_2": "out_ex0_bits_bypassCtrl_fpRen_2",
    "ex0_gp_ren_0": "out_ex0_bits_bypassCtrl_gpRen_0",
    "ex0_gp_ren_1": "out_ex0_bits_bypassCtrl_gpRen_1",
    "ex0_gp_ren_2": "out_ex0_bits_bypassCtrl_gpRen_2",
    "ex0_vsew": "out_ex0_bits_ctrl_vtype_vsew",
    "ex0_data_vl": "out_ex0_bits_data_vl",
    "ex0_data_imm": "out_ex0_bits_data_imm",
    "ex0_data_v0": "out_ex0_bits_data_v0",
    "ex0_data_src_0": "out_ex0_bits_data_src_0",
    "ex0_data_src_1": "out_ex0_bits_data_src_1",
    "ex0_data_src_2": "out_ex0_bits_data_src_2",
    # ex0 entry / latency / writeback
    "ex0_valid": "out_ex0_valid",
    "ex0_latency": "out_ex0_bits_ctrl_latency",
    "fu_lat_0_valid": "out_outFuLat_0_valid",
    "fu_lat_0_bits": "out_outFuLat_0_bits",
    "fu_lat_1_valid": "out_outFuLat_1_valid",
    "fu_lat_1_bits": "out_outFuLat_1_bits",
    "vp_wb_wen": "out_vpWbNext_wen",
    "vp_wb_pdest": "out_vpWbNext_pdest",
    "v0_wb_wen": "out_v0WbNext_wen",
    "rob_wb_valid": "out_robWbNext_valid",
    "rob_fflags": "out_robWbNext_bits_fflags",
    "rob_vxsat": "out_robWbNext_bits_vxsat",
    "rob_exception_2": "out_robWbNext_bits_exceptionVec_2",
    # ex0 bypass controls
    "ex0_bypass_delay_0": "out_ex0_bits_bypassCtrl_bypassDelay_0",
    "ex0_bypass_delay_1": "out_ex0_bits_bypassCtrl_bypassDelay_1",
    "ex0_bypass_delay_2": "out_ex0_bits_bypassCtrl_bypassDelay_2",
    "ex0_bypass_idx_0": "out_ex0_bits_bypassCtrl_bypassSource_0_idx",
    "ex0_bypass_idx_1": "out_ex0_bits_bypassCtrl_bypassSource_1_idx",
    "ex0_bypass_idx_2": "out_ex0_bits_bypassCtrl_bypassSource_2_idx",
    "ex0_src12_rev": "out_ex0_bits_ctrl_src12Rev",
    # wakeup
    "wakeup_wen": "out_vpWbM3Wakeup_wen",
    "wakeup_pdest": "out_vpWbM3Wakeup_pdest",
    "wakeup_delay": "out_vpWbM3Wakeup_delay",
    # reset and constants
    "reset_active": "reset",
    "v0_wb_data": "out_v0WbNext_data",
}


# ---------------------------------------------------------------------------
# Formal coverage groups. Each group samples the real pins of its fields at
# the rising edge of clock and is handed to the single Execution. Groups are
# not self-checks; their hits are reported in the functional coverage JSON.
# ---------------------------------------------------------------------------
ACCEPT = CoverGroupDef(
    "accept",
    (
        CoverPointDef(
            "is0_offer",
            _binary_bins("idle", "offer"),
            description="C-IS0-ACCEPT S-IS0-ACCEPT S-IS0-VALID-LOW COV-ACCEPT COV-WAIT",
        ),
        CoverPointDef(
            "flush_request",
            _binary_bins("quiet", "flush"),
            description="C-FLUSH S-FLUSH-SAMECYCLE COV-BOUNDARY",
        ),
    ),
)

FORWARD = CoverGroupDef(
    "forward",
    (
        CoverPointDef(
            "is0_rd_fail",
            _binary_bins("clear", "active"),
            description="C-IS1-FORWARD S-IS1-FORWARD-PASS S-IS1-FORWARD-FAIL COV-FORWARD",
        ),
        CoverPointDef(
            "is0_ld_cancel",
            _binary_bins("clear", "active"),
            description="C-IS1-FORWARD S-IS1-FORWARD-PASS S-IS1-FORWARD-FAIL COV-FORWARD",
        ),
        CoverPointDef(
            "fp_rd_ren",
            _binary_bins("none", "request"),
            description="C-IS1-READREQ S-READREQ-ISSUE S-READREQ-GATE COV-FORWARD",
        ),
        CoverPointDef(
            "fp_rd_addr",
            {"zero": _bin(0), "nonzero": _nonzero_bin(8)},
            description="C-IS1-READREQ S-READREQ-ISSUE O-VP-ADDR",
        ),
        CoverPointDef(
            "vp_rd_ren_0",
            _binary_bins("none", "request"),
            description="C-IS1-READREQ S-READREQ-ISSUE S-READREQ-GATE COV-FORWARD",
        ),
        CoverPointDef(
            "vp_rd_addr_0",
            {"zero": _bin(0), "nonzero": _nonzero_bin(7)},
            description="C-IS1-READREQ S-READREQ-ISSUE O-VP-ADDR",
        ),
        CoverPointDef(
            "vp_rd_ren_1",
            _binary_bins("none", "request"),
            description="C-IS1-READREQ S-READREQ-ISSUE S-READREQ-GATE COV-FORWARD",
        ),
        CoverPointDef(
            "vp_rd_addr_1",
            {"zero": _bin(0), "nonzero": _nonzero_bin(7)},
            description="C-IS1-READREQ S-READREQ-ISSUE O-VP-ADDR",
        ),
        CoverPointDef(
            "vp_rd_ren_2",
            _binary_bins("none", "request"),
            description="C-IS1-READREQ S-READREQ-ISSUE S-READREQ-GATE COV-FORWARD",
        ),
        CoverPointDef(
            "vp_rd_addr_2",
            {"zero": _bin(0), "nonzero": _nonzero_bin(7)},
            description="C-IS1-READREQ S-READREQ-ISSUE O-VP-ADDR",
        ),
        CoverPointDef(
            "v0_rd_ren",
            _binary_bins("none", "request"),
            description="C-IS1-READREQ S-READREQ-ISSUE S-READREQ-GATE COV-FORWARD",
        ),
        CoverPointDef(
            "v0_rd_addr",
            {"zero": _bin(0), "nonzero": _nonzero_bin(5)},
            description="C-IS1-READREQ S-READREQ-ISSUE O-VP-ADDR",
        ),
        CoverPointDef(
            "vl_rd_ren",
            _binary_bins("none", "request"),
            description="C-IS1-READREQ S-READREQ-ISSUE S-READREQ-GATE COV-FORWARD",
        ),
        CoverPointDef(
            "vl_rd_addr",
            {"zero": _bin(0), "nonzero": _nonzero_bin(5)},
            description="C-IS1-READREQ S-READREQ-ISSUE O-VP-ADDR",
        ),
    ),
)

RESPONSE = CoverGroupDef(
    "response",
    (
        CoverPointDef(
            "is0_rd_fail",
            _binary_bins("clear", "active"),
            description="C-IS0-FAIL S-IS0-FAIL-BRANCHES COV-FAIL",
        ),
        CoverPointDef(
            "is0_ld_cancel",
            _binary_bins("clear", "active"),
            description="C-IS0-FAIL S-IS0-FAIL-BRANCHES COV-FAIL",
        ),
        CoverPointDef(
            "is0_wt_fail",
            _binary_bins("clear", "active"),
            description="C-IS0-FAIL S-IS0-FAIL-BRANCHES COV-FAIL",
        ),
        CoverPointDef(
            "is0_resp_fail",
            _binary_bins("clear", "fail"),
            description="C-IS0-FAIL S-IS0-FAIL-BRANCHES COV-FAIL",
        ),
        CoverPointDef(
            "is0_resp_success",
            {"zero": _bin(0)},
            description="C-IS0-FAIL S-IS0-FAIL-BRANCHES O-IS0-SUCCESS COV-FAIL",
        ),
        CoverPointDef(
            "is2_fp_rd_fail",
            _binary_bins("clear", "fail"),
            description="C-IS1-RESP S-IS1-RESP-BRANCHES COV-FAIL",
        ),
        CoverPointDef(
            "is1_resp_fail",
            _binary_bins("clear", "fail"),
            description="C-IS1-RESP S-IS1-RESP-BRANCHES COV-FAIL",
        ),
        CoverPointDef(
            "is1_resp_success",
            _binary_bins("clear", "success"),
            description="C-IS1-RESP S-IS1-RESP-BRANCHES COV-FAIL",
        ),
    ),
)

OPERAND = CoverGroupDef(
    "operand",
    (
        CoverPointDef(
            "ex0_vp_ren_0",
            _binary_bins("inactive", "active"),
            description="C-IS2-OPERAND S-OPERAND-VP-SELECT S-OPERAND-SRC0-IMM COV-OPERAND",
        ),
        CoverPointDef(
            "ex0_vp_ren_1",
            _binary_bins("inactive", "active"),
            description="C-IS2-OPERAND S-OPERAND-VP-SELECT S-OPERAND-SRC12-IMM COV-OPERAND",
        ),
        CoverPointDef(
            "ex0_vp_ren_2",
            _binary_bins("inactive", "active"),
            description="C-IS2-OPERAND S-OPERAND-VP-SELECT S-OPERAND-SRC12-IMM COV-OPERAND",
        ),
        CoverPointDef(
            "ex0_fp_ren_0",
            _binary_bins("inactive", "active"),
            description="C-IS2-OPERAND S-OPERAND-SRC0-IMM COV-OPERAND",
        ),
        CoverPointDef(
            "ex0_fp_ren_1",
            _binary_bins("inactive", "active"),
            description="C-IS2-OPERAND S-OPERAND-SRC12-IMM COV-OPERAND",
        ),
        CoverPointDef(
            "ex0_fp_ren_2",
            _binary_bins("inactive", "active"),
            description="C-IS2-OPERAND S-OPERAND-SRC12-IMM COV-OPERAND",
        ),
        CoverPointDef(
            "in_imm_type",
            _value_bins("type", (8, 9)),
            description="C-IS2-OPERAND S-OPERAND-SRC0-IMM S-OPERAND-SRC12-IMM S-OPERAND-IMM-EXPAND COV-IMM",
        ),
        CoverPointDef(
            "ex0_vsew",
            _value_bins("vsew", (0, 1, 2, 3)),
            description="C-IS2-OPERAND S-OPERAND-SRC0-IMM S-OPERAND-SRC12-IMM S-OPERAND-IMM-EXPAND COV-IMM",
        ),
        CoverPointDef(
            "ex0_data_vl",
            {"zero": _bin(0), "nonzero": _nonzero_bin(8)},
            description="C-IS2-OPERAND S-OPERAND-VL-V0-IMM COV-OPERAND",
        ),
        CoverPointDef(
            "ex0_data_imm",
            _enum_bins("imm", 5),
            description="C-IS2-OPERAND S-OPERAND-VL-V0-IMM COV-IMM",
        ),
        CoverPointDef(
            "ex0_data_v0",
            {"zero": _bin(0)},
            description="C-IS2-OPERAND S-OPERAND-VL-V0-IMM O-V0-DATA COV-OPERAND",
        ),
        CoverPointDef(
            "ex0_data_src_0",
            {"zero": _bin(0)},
            description="C-IS2-OPERAND S-OPERAND-SRC0-IMM COV-OPERAND",
        ),
        CoverPointDef(
            "ex0_data_src_1",
            {"zero": _bin(0)},
            description="C-IS2-OPERAND S-OPERAND-SRC12-IMM COV-OPERAND",
        ),
        CoverPointDef(
            "ex0_data_src_2",
            {"zero": _bin(0)},
            description="C-IS2-OPERAND S-OPERAND-SRC12-IMM COV-OPERAND",
        ),
    ),
)

EXEC = CoverGroupDef(
    "exec",
    (
        CoverPointDef(
            "ex0_valid",
            _binary_bins("idle", "valid"),
            description="C-EX0-EXEC-WB S-EXEC-ENTRY-PAYLOAD COV-EXEC",
        ),
        CoverPointDef(
            "ex0_latency",
            _value_bins("lat", (0, 1, 2, 3)),
            description="C-EX0-EXEC-WB S-EXEC-WB-FIXED COV-EXEC",
        ),
        CoverPointDef(
            "fu_lat_0_valid",
            _binary_bins("idle", "valid"),
            description="C-EX0-EXEC-WB S-EXEC-WB-FIXED S-EXEC-WB-NONFIXED COV-EXEC",
        ),
        CoverPointDef(
            "fu_lat_1_valid",
            _binary_bins("idle", "valid"),
            description="C-EX0-EXEC-WB S-EXEC-WB-FIXED S-EXEC-WB-NONFIXED COV-EXEC",
        ),
        CoverPointDef(
            "fu_lat_0_bits",
            {"observed": _bin(*range(32))},
            description="C-EX0-EXEC-WB S-EXEC-WB-FIXED COV-EXEC",
        ),
        CoverPointDef(
            "fu_lat_1_bits",
            {"value_31": _bin(0x1F)},
            description="C-EX0-EXEC-WB S-EXEC-WB-FIXED O-FU1-LAT COV-EXEC",
        ),
        CoverPointDef(
            "vp_wb_wen",
            _binary_bins("idle", "wen"),
            description="C-EX0-EXEC-WB S-EXEC-WB-FIXED S-EXEC-WB-NONFIXED COV-EXEC",
        ),
        CoverPointDef(
            "vp_wb_pdest",
            {"zero": _bin(0), "nonzero": _nonzero_bin(7)},
            description="C-EX0-EXEC-WB S-EXEC-WB-FIXED O-VP-ADDR COV-EXEC",
        ),
        CoverPointDef(
            "v0_wb_wen",
            _binary_bins("idle", "wen"),
            description="C-EX0-EXEC-WB S-EXEC-WB-FIXED S-EXEC-WB-NONFIXED COV-EXEC",
        ),
        CoverPointDef(
            "rob_wb_valid",
            _binary_bins("idle", "valid"),
            description="C-EX0-EXEC-WB S-EXEC-WB-FIXED S-EXEC-WB-NONFIXED COV-EXEC",
        ),
        CoverPointDef(
            "rob_fflags",
            {"observed": _bin(*range(32))},
            description="C-EX0-EXEC-WB S-EXEC-WB-DATA COV-EXEC",
        ),
        CoverPointDef(
            "rob_vxsat",
            {"observed": _bin(0, 1)},
            description="C-EX0-EXEC-WB S-EXEC-WB-DATA COV-EXEC",
        ),
    ),
)

BYPASS = CoverGroupDef(
    "bypass",
    (
        CoverPointDef(
            "ex0_bypass_delay_0",
            _enum_bins("delay", 2),
            description="C-BYPASS S-BYPASS-PREBYPASS COV-BYPASS",
        ),
        CoverPointDef(
            "ex0_bypass_delay_1",
            _enum_bins("delay", 2),
            description="C-BYPASS S-BYPASS-PREBYPASS COV-BYPASS",
        ),
        CoverPointDef(
            "ex0_bypass_delay_2",
            _enum_bins("delay", 2),
            description="C-BYPASS S-BYPASS-PREBYPASS COV-BYPASS",
        ),
        CoverPointDef(
            "ex0_bypass_idx_0",
            _enum_bins("idx", 4),
            description="C-BYPASS S-BYPASS-SELECT COV-BYPASS",
        ),
        CoverPointDef(
            "ex0_bypass_idx_1",
            _enum_bins("idx", 4),
            description="C-BYPASS S-BYPASS-SELECT COV-BYPASS",
        ),
        CoverPointDef(
            "ex0_bypass_idx_2",
            _enum_bins("idx", 4),
            description="C-BYPASS S-BYPASS-SELECT COV-BYPASS",
        ),
        CoverPointDef(
            "ex0_src12_rev",
            _binary_bins("straight", "reversed"),
            description="C-BYPASS S-BYPASS-PREBYPASS COV-BYPASS",
        ),
        CoverPointDef(
            "ex0_data_src_0",
            {"zero": _bin(0)},
            description="C-BYPASS S-BYPASS-PREBYPASS O-BYPASS-SRC COV-BYPASS",
        ),
        CoverPointDef(
            "ex0_data_src_1",
            {"zero": _bin(0)},
            description="C-BYPASS S-BYPASS-PREBYPASS O-BYPASS-SRC COV-BYPASS",
        ),
        CoverPointDef(
            "ex0_data_src_2",
            {"zero": _bin(0)},
            description="C-BYPASS S-BYPASS-PREBYPASS O-BYPASS-SRC COV-BYPASS",
        ),
    ),
)

FLUSH = CoverGroupDef(
    "flush",
    (
        CoverPointDef(
            "flush_request",
            _binary_bins("quiet", "flush"),
            description="C-FLUSH S-FLUSH-FILTER S-FLUSH-SAMECYCLE COV-FLUSH COV-BOUNDARY",
        ),
        CoverPointDef(
            "flush_level",
            _binary_bins("level_0", "level_1"),
            description="C-FLUSH S-FLUSH-FILTER COV-FLUSH",
        ),
        CoverPointDef(
            "flush_rob_flag",
            _binary_bins("flag_0", "flag_1"),
            description="C-FLUSH S-FLUSH-FILTER COV-FLUSH",
        ),
        CoverPointDef(
            "flush_rob_value",
            {"zero": _bin(0), "nonzero": _nonzero_bin(8)},
            description="C-FLUSH S-FLUSH-FILTER COV-FLUSH",
        ),
        CoverPointDef(
            "flush_is_former",
            _binary_bins("younger", "former"),
            description="C-FLUSH S-FLUSH-FILTER COV-FLUSH",
        ),
    ),
)

WAKEUP = CoverGroupDef(
    "wakeup",
    (
        CoverPointDef(
            "in_latency",
            _value_bins("lat", (0, 1, 2, 3)),
            description="C-WAKEUP S-WAKEUP-FIXED S-WAKEUP-MERGE COV-WAKEUP",
        ),
        CoverPointDef(
            "wakeup_wen",
            _binary_bins("idle", "wen"),
            description="C-WAKEUP S-WAKEUP-FIXED S-WAKEUP-MERGE S-WAKEUP-NONFIXED-WEN COV-WAKEUP",
        ),
        CoverPointDef(
            "wakeup_pdest",
            {"zero": _bin(0), "nonzero": _nonzero_bin(7)},
            description="C-WAKEUP S-WAKEUP-FIXED S-WAKEUP-MERGE S-WAKEUP-NONFIXED-WEN O-VP-ADDR COV-WAKEUP",
        ),
        CoverPointDef(
            "wakeup_delay",
            {"fixed_zero": _bin(0), "nonfixed_nonzero": _bin(1, 2, 3)},
            description="C-WAKEUP S-WAKEUP-FIXED S-WAKEUP-NONFIXED-DELAY COV-WAKEUP",
        ),
    ),
)

RESET = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset_active",
            _binary_bins("released", "active"),
            description="C-RESET S-RESET-ASYNC COV-RESET",
        ),
    ),
)

CONSTANTS = CoverGroupDef(
    "constants",
    (
        CoverPointDef(
            "v0_wb_data",
            {"zero": _bin(0)},
            description="C-OUTPUT-CONSTANTS S-CONST-OUT O-V0-DATA COV-CONST",
        ),
        CoverPointDef(
            "rob_exception_2",
            {"zero": _bin(0)},
            description="C-OUTPUT-CONSTANTS S-CONST-OUT COV-CONST",
        ),
        CoverPointDef(
            "is0_resp_success",
            {"zero": _bin(0)},
            description="C-OUTPUT-CONSTANTS S-CONST-OUT O-IS0-SUCCESS COV-CONST",
        ),
    ),
)

INPUT_DOMAIN = CoverGroupDef(
    "input_domain",
    (
        CoverPointDef(
            "ex0_gp_ren_0",
            {"inactive": _bin(0)},
            description="C-INPUT-DOMAIN S-INPUT-LEGAL S-INPUT-GP COV-INPUT",
        ),
        CoverPointDef(
            "ex0_gp_ren_1",
            {"inactive": _bin(0)},
            description="C-INPUT-DOMAIN S-INPUT-LEGAL S-INPUT-GP COV-INPUT",
        ),
        CoverPointDef(
            "ex0_gp_ren_2",
            {"inactive": _bin(0)},
            description="C-INPUT-DOMAIN S-INPUT-LEGAL S-INPUT-GP COV-INPUT",
        ),
        CoverPointDef(
            "ex0_fp_ren_1",
            {"inactive": _bin(0)},
            description="C-INPUT-DOMAIN S-INPUT-LEGAL S-INPUT-FP12 COV-INPUT",
        ),
        CoverPointDef(
            "ex0_fp_ren_2",
            {"inactive": _bin(0)},
            description="C-INPUT-DOMAIN S-INPUT-LEGAL S-INPUT-FP12 COV-INPUT",
        ),
    ),
)

CONFIG = CoverGroupDef(
    "config",
    (
        CoverPointDef(
            "in_frm",
            _enum_bins("frm", 3),
            description="C-CONFIG-RANGE S-CONFIG-RANGE COV-CONFIG",
        ),
        CoverPointDef(
            "in_vxrm",
            _enum_bins("vxrm", 2),
            description="C-CONFIG-RANGE S-CONFIG-RANGE COV-CONFIG",
        ),
    ),
)


# Auxiliary accounting self-check group. The group is instantiated with
# capture=False by build_selfcheck_group, so the Execution does not
# auto-collect it; self-check code samples/reports locally and the formal
# functional coverage JSON stays limited to the groups above.
ACCOUNTING = CoverGroupDef(
    "coverage_accounting",
    (
        CoverPointDef(
            "is0_offer",
            _binary_bins("idle", "offer"),
            description="COV-ACCOUNTING local self-check only",
        ),
    ),
    description="COV-ACCOUNTING local self-check only; capture=False at instantiation",
)


def _with_metadata(definition, description, crosses=()):
    """Attach group-level description, goal and crosses to a declaration."""
    return CoverGroupDef(
        definition.name,
        definition.points,
        crosses=tuple(crosses),
        iff=definition.iff,
        goal=definition.goal,
        description=description,
    )


ACCEPT = _with_metadata(
    ACCEPT,
    "G-ACCEPT C-IS0-ACCEPT COV-ACCEPT COV-WAIT COV-BOUNDARY",
    (
        CrossDef(
            "X-FLUSH-SAMECYCLE",
            ("is0_offer", "flush_request"),
            description="S-FLUSH-SAMECYCLE X-FLUSH-SAMECYCLE",
        ),
    ),
)

FORWARD = _with_metadata(
    FORWARD,
    "G-FORWARD C-IS1-FORWARD C-IS1-READREQ COV-FORWARD",
    (
        CrossDef(
            "X-READREQ-GATE",
            (
                "fp_rd_ren",
                "vp_rd_ren_0",
                "vp_rd_ren_1",
                "vp_rd_ren_2",
                "v0_rd_ren",
                "vl_rd_ren",
            ),
            description="S-READREQ-ISSUE S-READREQ-GATE X-READREQ-GATE",
        ),
    ),
)

RESPONSE = _with_metadata(
    RESPONSE,
    "G-RESPONSE C-IS0-FAIL C-IS1-RESP COV-FAIL",
    (
        CrossDef(
            "X-RESP-FAIL",
            ("is0_rd_fail", "is0_ld_cancel", "is0_wt_fail"),
            description="S-IS0-FAIL-BRANCHES X-RESP-FAIL",
        ),
        CrossDef(
            "X-RESP-BRANCHES",
            ("is2_fp_rd_fail", "is1_resp_fail", "is1_resp_success"),
            illegal=[
                ("clear", "fail", "clear"),
                ("clear", "fail", "success"),
                ("fail", "clear", "success"),
                ("fail", "fail", "success"),
            ],
            description="S-IS1-RESP-BRANCHES X-RESP-BRANCHES",
        ),
    ),
)

OPERAND = _with_metadata(
    OPERAND,
    "G-OPERAND C-IS2-OPERAND COV-OPERAND COV-IMM",
    (
        CrossDef(
            "X-SRC0-SEL",
            ("ex0_vp_ren_0", "ex0_fp_ren_0"),
            description="S-OPERAND-SRC0-IMM X-SRC0-SEL",
        ),
        CrossDef(
            "X-SRC12-SEL",
            ("ex0_vp_ren_1", "ex0_vp_ren_2", "ex0_fp_ren_1", "ex0_fp_ren_2"),
            description="S-OPERAND-SRC12-IMM X-SRC12-SEL",
        ),
        CrossDef(
            "X-IMM-TYPE-VSEW",
            ("in_imm_type", "ex0_vsew"),
            description="S-OPERAND-IMM-EXPAND COV-IMM X-IMM-TYPE-VSEW",
        ),
    ),
)

EXEC = _with_metadata(
    EXEC,
    "G-EXEC C-EX0-EXEC-WB C-FU-NUMERIC C-EX0-PHASE COV-EXEC",
    (
        CrossDef(
            "X-EXEC-LAT-WB",
            ("ex0_latency", "rob_wb_valid"),
            description="S-EXEC-WB-FIXED S-EXEC-WB-NONFIXED X-EXEC-LAT-WB",
        ),
    ),
)

BYPASS = _with_metadata(
    BYPASS,
    "G-BYPASS C-BYPASS COV-BYPASS",
    (
        CrossDef(
            "X-BYPASS-DELAY-IDX-0",
            ("ex0_bypass_delay_0", "ex0_bypass_idx_0"),
            description="S-BYPASS-PREBYPASS X-BYPASS-DELAY-IDX-0",
        ),
        CrossDef(
            "X-BYPASS-DELAY-IDX-1",
            ("ex0_bypass_delay_1", "ex0_bypass_idx_1"),
            description="S-BYPASS-PREBYPASS X-BYPASS-DELAY-IDX-1",
        ),
        CrossDef(
            "X-BYPASS-DELAY-IDX-2",
            ("ex0_bypass_delay_2", "ex0_bypass_idx_2"),
            description="S-BYPASS-PREBYPASS X-BYPASS-DELAY-IDX-2",
        ),
    ),
)

FLUSH = _with_metadata(
    FLUSH,
    "G-FLUSH C-FLUSH C-ENV-FLUSH COV-FLUSH COV-BOUNDARY",
    (
        CrossDef(
            "X-FLUSH-LEVEL-FORMER",
            ("flush_level", "flush_is_former"),
            description="S-FLUSH-FILTER X-FLUSH-LEVEL-FORMER",
        ),
        CrossDef(
            "X-FLUSH-REQUEST-LEVEL",
            ("flush_request", "flush_level"),
            description="S-FLUSH-FILTER S-FLUSH-SAMECYCLE X-FLUSH-REQUEST-LEVEL",
        ),
    ),
)

WAKEUP = _with_metadata(
    WAKEUP,
    "G-WAKEUP C-WAKEUP COV-WAKEUP",
    (
        CrossDef(
            "X-WAKEUP-LAT-WEN",
            ("in_latency", "wakeup_wen"),
            description="S-WAKEUP-FIXED S-WAKEUP-MERGE X-WAKEUP-LAT-WEN",
        ),
    ),
)

RESET = _with_metadata(RESET, "G-RESET C-RESET COV-RESET")
CONSTANTS = _with_metadata(CONSTANTS, "G-OUTPUT-CONSTANTS C-OUTPUT-CONSTANTS COV-CONST")
INPUT_DOMAIN = _with_metadata(INPUT_DOMAIN, "G-INPUT-DOMAIN C-INPUT-DOMAIN COV-INPUT")
CONFIG = _with_metadata(CONFIG, "G-CONFIG C-CONFIG-RANGE COV-CONFIG")


# Group name -> field names bound from FIELD_PINS.
GROUP_FIELDS = {
    "accept": ("is0_offer", "flush_request"),
    "forward": (
        "is0_rd_fail",
        "is0_ld_cancel",
        "fp_rd_ren",
        "fp_rd_addr",
        "vp_rd_ren_0",
        "vp_rd_addr_0",
        "vp_rd_ren_1",
        "vp_rd_addr_1",
        "vp_rd_ren_2",
        "vp_rd_addr_2",
        "v0_rd_ren",
        "v0_rd_addr",
        "vl_rd_ren",
        "vl_rd_addr",
    ),
    "response": (
        "is0_rd_fail",
        "is0_ld_cancel",
        "is0_wt_fail",
        "is0_resp_fail",
        "is0_resp_success",
        "is2_fp_rd_fail",
        "is1_resp_fail",
        "is1_resp_success",
    ),
    "operand": (
        "ex0_vp_ren_0",
        "ex0_vp_ren_1",
        "ex0_vp_ren_2",
        "ex0_fp_ren_0",
        "ex0_fp_ren_1",
        "ex0_fp_ren_2",
        "in_imm_type",
        "ex0_vsew",
        "ex0_data_vl",
        "ex0_data_imm",
        "ex0_data_v0",
        "ex0_data_src_0",
        "ex0_data_src_1",
        "ex0_data_src_2",
    ),
    "exec": (
        "ex0_valid",
        "ex0_latency",
        "fu_lat_0_valid",
        "fu_lat_1_valid",
        "fu_lat_0_bits",
        "fu_lat_1_bits",
        "vp_wb_wen",
        "vp_wb_pdest",
        "v0_wb_wen",
        "rob_wb_valid",
        "rob_fflags",
        "rob_vxsat",
    ),
    "bypass": (
        "ex0_bypass_delay_0",
        "ex0_bypass_delay_1",
        "ex0_bypass_delay_2",
        "ex0_bypass_idx_0",
        "ex0_bypass_idx_1",
        "ex0_bypass_idx_2",
        "ex0_src12_rev",
        "ex0_data_src_0",
        "ex0_data_src_1",
        "ex0_data_src_2",
    ),
    "flush": (
        "flush_request",
        "flush_level",
        "flush_rob_flag",
        "flush_rob_value",
        "flush_is_former",
    ),
    "wakeup": ("in_latency", "wakeup_wen", "wakeup_pdest", "wakeup_delay"),
    "reset": ("reset_active",),
    "constants": ("v0_wb_data", "rob_exception_2", "is0_resp_success"),
    "input_domain": (
        "ex0_gp_ren_0",
        "ex0_gp_ren_1",
        "ex0_gp_ren_2",
        "ex0_fp_ren_1",
        "ex0_fp_ren_2",
    ),
    "config": ("in_frm", "in_vxrm"),
}


GROUP_DEFS = {
    "accept": ACCEPT,
    "forward": FORWARD,
    "response": RESPONSE,
    "operand": OPERAND,
    "exec": EXEC,
    "bypass": BYPASS,
    "flush": FLUSH,
    "wakeup": WAKEUP,
    "reset": RESET,
    "constants": CONSTANTS,
    "input_domain": INPUT_DOMAIN,
    "config": CONFIG,
}


# Traceability: scenario -> formal group (None means an explicit gap/out-of-domain).
SCENARIO_GROUPS = {
    "S-IS0-ACCEPT": "accept",
    "S-IS0-VALID-LOW": "accept",
    "S-IS1-FORWARD-PASS": "forward",
    "S-IS1-FORWARD-FAIL": "forward",
    "S-READREQ-ISSUE": "forward",
    "S-READREQ-GATE": "forward",
    "S-IS0-FAIL-BRANCHES": "response",
    "S-IS1-RESP-BRANCHES": "response",
    "S-OPERAND-VP-SELECT": "operand",
    "S-OPERAND-SRC0-IMM": "operand",
    "S-OPERAND-SRC12-IMM": "operand",
    "S-OPERAND-VL-V0-IMM": "operand",
    "S-OPERAND-IMM-EXPAND": None,
    "S-EXEC-WB-FIXED": "exec",
    "S-EXEC-WB-NONFIXED": "exec",
    "S-EXEC-WB-DATA": None,
    "S-EXEC-ENTRY-PAYLOAD": "exec",
    "S-BYPASS-PREBYPASS": "bypass",
    "S-BYPASS-SELECT": None,
    "S-FLUSH-FILTER": "flush",
    "S-FLUSH-SAMECYCLE": "flush",
    "S-WAKEUP-FIXED": "wakeup",
    "S-WAKEUP-MERGE": "wakeup",
    "S-WAKEUP-NONFIXED-WEN": "wakeup",
    "S-WAKEUP-NONFIXED-DELAY": None,
    "S-RESET-ASYNC": "reset",
    "S-FU-NUMERIC": None,
    "S-CONFIG-RANGE": None,
    "S-INPUT-LEGAL": "input_domain",
    "S-INPUT-GP": None,
    "S-INPUT-FP12": None,
    "S-CONST-OUT": "constants",
    "S-ENV-FLUSH": None,
    "S-EX0-PHASE": None,
}


SCENARIO_GAP_REASONS = {
    "S-OPERAND-IMM-EXPAND": "immType 编码表未提供，无法独立预期 128 位展开值",
    "S-EXEC-WB-DATA": "R-FU-NUMERIC open，需子单元级数值 oracle",
    "S-BYPASS-SELECT": "旁路后操作数无导出，需独立写回 oracle 或内部探针",
    "S-WAKEUP-NONFIXED-DELAY": "非固定 delay 无独立可预测端口",
    "S-FU-NUMERIC": "本层不承担功能单元数值正确性",
    "S-CONFIG-RANGE": "需外部 CSR/指令字段合法范围合同",
    "S-INPUT-GP": "本层无 gp 读数据端口，越域由上层承接",
    "S-INPUT-FP12": "本层仅装配 fp src_0，fp1/2 越域由上层承接",
    "S-ENV-FLUSH": "需外部集成 flush/读数据/写回时序合同",
    "S-EX0-PHASE": "execute.entry 观测用途需集成确认",
}


CHECKPOINT_GROUPS = {
    "C-IS0-ACCEPT": "accept",
    "C-IS1-FORWARD": "forward",
    "C-IS1-READREQ": "forward",
    "C-IS0-FAIL": "response",
    "C-IS1-RESP": "response",
    "C-IS2-OPERAND": "operand",
    "C-EX0-EXEC-WB": "exec",
    "C-BYPASS": "bypass",
    "C-FLUSH": "flush",
    "C-WAKEUP": "wakeup",
    "C-RESET": "reset",
    "C-INPUT-DOMAIN": "input_domain",
    "C-OUTPUT-CONSTANTS": "constants",
    "C-FU-NUMERIC": "exec",
    "C-CONFIG-RANGE": "config",
    "C-ENV-FLUSH": "flush",
    "C-EX0-PHASE": "exec",
}


BEHAVIOR_GROUPS = {
    "G-ACCEPT": "accept",
    "G-FORWARD": "forward",
    "G-RESPONSE": "response",
    "G-OPERAND": "operand",
    "G-EXEC": "exec",
    "G-BYPASS": "bypass",
    "G-FLUSH": "flush",
    "G-WAKEUP": "wakeup",
    "G-RESET": "reset",
    "G-FU-NUMERIC": "exec",
    "G-CONFIG": "config",
    "G-INPUT-DOMAIN": "input_domain",
    "G-OUTPUT-CONSTANTS": "constants",
    "G-ENV-FLUSH": "flush",
    "G-EX0-PHASE": "exec",
}


# Declared cover-point names per group. Kept alongside the declarations so the
# executable accounting check does not depend on private Toffee attributes.
GROUP_POINTS = {
    "accept": ("is0_offer", "flush_request"),
    "forward": (
        "is0_rd_fail",
        "is0_ld_cancel",
        "fp_rd_ren",
        "fp_rd_addr",
        "vp_rd_ren_0",
        "vp_rd_addr_0",
        "vp_rd_ren_1",
        "vp_rd_addr_1",
        "vp_rd_ren_2",
        "vp_rd_addr_2",
        "v0_rd_ren",
        "v0_rd_addr",
        "vl_rd_ren",
        "vl_rd_addr",
    ),
    "response": (
        "is0_rd_fail",
        "is0_ld_cancel",
        "is0_wt_fail",
        "is0_resp_fail",
        "is0_resp_success",
        "is2_fp_rd_fail",
        "is1_resp_fail",
        "is1_resp_success",
    ),
    "operand": (
        "ex0_vp_ren_0",
        "ex0_vp_ren_1",
        "ex0_vp_ren_2",
        "ex0_fp_ren_0",
        "ex0_fp_ren_1",
        "ex0_fp_ren_2",
        "in_imm_type",
        "ex0_vsew",
        "ex0_data_vl",
        "ex0_data_imm",
        "ex0_data_v0",
        "ex0_data_src_0",
        "ex0_data_src_1",
        "ex0_data_src_2",
    ),
    "exec": (
        "ex0_valid",
        "ex0_latency",
        "fu_lat_0_valid",
        "fu_lat_1_valid",
        "fu_lat_0_bits",
        "fu_lat_1_bits",
        "vp_wb_wen",
        "vp_wb_pdest",
        "v0_wb_wen",
        "rob_wb_valid",
        "rob_fflags",
        "rob_vxsat",
    ),
    "bypass": (
        "ex0_bypass_delay_0",
        "ex0_bypass_delay_1",
        "ex0_bypass_delay_2",
        "ex0_bypass_idx_0",
        "ex0_bypass_idx_1",
        "ex0_bypass_idx_2",
        "ex0_src12_rev",
        "ex0_data_src_0",
        "ex0_data_src_1",
        "ex0_data_src_2",
    ),
    "flush": (
        "flush_request",
        "flush_level",
        "flush_rob_flag",
        "flush_rob_value",
        "flush_is_former",
    ),
    "wakeup": ("in_latency", "wakeup_wen", "wakeup_pdest", "wakeup_delay"),
    "reset": ("reset_active",),
    "constants": ("v0_wb_data", "rob_exception_2", "is0_resp_success"),
    "input_domain": (
        "ex0_gp_ren_0",
        "ex0_gp_ren_1",
        "ex0_gp_ren_2",
        "ex0_fp_ren_1",
        "ex0_fp_ren_2",
    ),
    "config": ("in_frm", "in_vxrm"),
}


# Per-checkpoint traceability: legal stimulus, sampling phase, valid condition
# and the future comparison location. Default goal is 100%; no bin is ignored
# and no weight override is applied. "observed_gap" means the observable bins
# exist but the independent proof still needs external input.
COVERAGE_CHECKPOINTS = {
    "C-IS0-ACCEPT": {
        "requirement": "R-IS0-ACCEPT",
        "behavior_group": "G-ACCEPT",
        "coverage_group": "accept",
        "cover_points": ["is0_offer", "flush_request"],
        "scenarios": ["S-IS0-ACCEPT", "S-IS0-VALID-LOW"],
        "legal_stimulus": "reset 释放后 valid 与稳定载荷同拍；valid=0 空拍；flush 同拍",
        "sampling_phase": "RisingEdge(clock); is0_offer/flush_request 为边沿前输入",
        "valid_condition": "每个上升沿采样，valid=0 与 valid=1 均成 bin",
        "comparison_location": "后续 env/tests 以输入 uop 历史独立比较 is0 接受与转发",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "implemented",
    },
    "C-IS1-FORWARD": {
        "requirement": "R-IS1-FORWARD",
        "behavior_group": "G-FORWARD",
        "coverage_group": "forward",
        "cover_points": ["is0_rd_fail", "is0_ld_cancel"],
        "scenarios": ["S-IS1-FORWARD-PASS", "S-IS1-FORWARD-FAIL"],
        "legal_stimulus": "is0 有存活 uop，rdFail/ldCancel 组合",
        "sampling_phase": "RisingEdge(clock); fail 为组合输出",
        "valid_condition": "is0 存活时采样；wtFail 不参与",
        "comparison_location": "后续 env/tests 按 is0Failed 条件独立比较 is1 接受与 fail",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "implemented",
    },
    "C-IS1-READREQ": {
        "requirement": "R-IS1-READREQ",
        "behavior_group": "G-FORWARD",
        "coverage_group": "forward",
        "cover_points": [
            "fp_rd_ren",
            "fp_rd_addr",
            "vp_rd_ren_0",
            "vp_rd_addr_0",
            "vp_rd_ren_1",
            "vp_rd_addr_1",
            "vp_rd_ren_2",
            "vp_rd_addr_2",
            "v0_rd_ren",
            "v0_rd_addr",
            "vl_rd_ren",
            "vl_rd_addr",
        ],
        "scenarios": ["S-READREQ-ISSUE", "S-READREQ-GATE"],
        "legal_stimulus": "is1Next 接受同拍设置 fp/vp/v0/vl ren 与 psrc",
        "sampling_phase": "RisingEdge(clock); 读请求与 is1 接受同拍组合",
        "valid_condition": "fpRen_0&bypassDelay_0[1]、vpRen_n、psrcV0/Vl_valid 门控",
        "comparison_location": "后续 env/tests 按 ren/addr 独立比较，含 7/5 位裁剪",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "implemented",
    },
    "C-IS0-FAIL": {
        "requirement": "R-IS0-FAIL",
        "behavior_group": "G-RESPONSE",
        "coverage_group": "response",
        "cover_points": [
            "is0_rd_fail",
            "is0_ld_cancel",
            "is0_wt_fail",
            "is0_resp_fail",
            "is0_resp_success",
        ],
        "scenarios": ["S-IS0-FAIL-BRANCHES"],
        "legal_stimulus": "is0 存活，rdFail/ldCancel/wtFail 组合",
        "sampling_phase": "RisingEdge(clock); 响应为组合输出",
        "valid_condition": "fail=is0_valid&(rdFail&ldCancel); success 恒 0",
        "comparison_location": "后续 env/tests 独立比较 fail 分支与常量 success",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "implemented",
    },
    "C-IS1-RESP": {
        "requirement": "R-IS1-RESP",
        "behavior_group": "G-RESPONSE",
        "coverage_group": "response",
        "cover_points": ["is2_fp_rd_fail", "is1_resp_fail", "is1_resp_success"],
        "scenarios": ["S-IS1-RESP-BRANCHES"],
        "legal_stimulus": "is1 存活，is2 接受与 fp 读失败分支",
        "sampling_phase": "RisingEdge(clock); success=is2Next_valid",
        "valid_condition": "fail=is1_valid&in_is2FpRdFailNext_0",
        "comparison_location": "后续 env/tests 独立比较 is1 success/fail",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "implemented",
    },
    "C-IS2-OPERAND": {
        "requirement": "R-IS2-OPERAND",
        "behavior_group": "G-OPERAND",
        "coverage_group": "operand",
        "cover_points": [
            "ex0_vp_ren_0",
            "ex0_vp_ren_1",
            "ex0_vp_ren_2",
            "ex0_fp_ren_0",
            "ex0_fp_ren_1",
            "ex0_fp_ren_2",
            "in_imm_type",
            "ex0_vsew",
            "ex0_data_vl",
            "ex0_data_imm",
            "ex0_data_v0",
            "ex0_data_src_0",
            "ex0_data_src_1",
            "ex0_data_src_2",
        ],
        "scenarios": [
            "S-OPERAND-VP-SELECT",
            "S-OPERAND-SRC0-IMM",
            "S-OPERAND-SRC12-IMM",
            "S-OPERAND-VL-V0-IMM",
        ],
        "legal_stimulus": "is1 存活，is2 读数据与 vpRen/fpRen/immType/vsew 组合",
        "sampling_phase": "RisingEdge(clock); 在 ex0 寄存器采样预旁路装配值",
        "valid_condition": "src_0 由 fpRen_0|vpRen_0 抑制立即数；src_1/2 仅由 vpRen_n 抑制",
        "comparison_location": "后续 env/tests 用独立装配模型逐字段比较；immType 精确展开保持 gap",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "implemented",
    },
    "C-EX0-EXEC-WB": {
        "requirement": "R-EX0-EXEC-WB",
        "behavior_group": "G-EXEC",
        "coverage_group": "exec",
        "cover_points": [
            "ex0_valid",
            "ex0_latency",
            "fu_lat_0_valid",
            "fu_lat_1_valid",
            "fu_lat_0_bits",
            "fu_lat_1_bits",
            "vp_wb_wen",
            "vp_wb_pdest",
            "v0_wb_wen",
            "rob_wb_valid",
            "rob_fflags",
            "rob_vxsat",
        ],
        "scenarios": [
            "S-EXEC-WB-FIXED",
            "S-EXEC-WB-NONFIXED",
            "S-EXEC-ENTRY-PAYLOAD",
        ],
        "legal_stimulus": "is2 存活，fuType/latency 与内部完成路径",
        "sampling_phase": "RisingEdge(clock); 固定延迟按 latency，非固定按内部完成",
        "valid_condition": "写回 valid 与 latency/fu0/fu1 有效；数值数据不比较",
        "comparison_location": "后续 env/tests 独立比较写回有效与字段汇聚；数值 oracle 保持 open",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "implemented",
    },
    "C-BYPASS": {
        "requirement": "R-BYPASS",
        "behavior_group": "G-BYPASS",
        "coverage_group": "bypass",
        "cover_points": [
            "ex0_bypass_delay_0",
            "ex0_bypass_delay_1",
            "ex0_bypass_delay_2",
            "ex0_bypass_idx_0",
            "ex0_bypass_idx_1",
            "ex0_bypass_idx_2",
            "ex0_src12_rev",
            "ex0_data_src_0",
            "ex0_data_src_1",
            "ex0_data_src_2",
        ],
        "scenarios": ["S-BYPASS-PREBYPASS"],
        "legal_stimulus": "ex_0 接受，bypassSource/bypassDelay/src12Rev 命中与未命中",
        "sampling_phase": "RisingEdge(clock); execute.entry 预旁路载荷",
        "valid_condition": "预旁路值不随 bypassCtrl 改变",
        "comparison_location": "后续 env/tests 比较预旁路值；旁路后选择无导出，保持 gap",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "implemented",
    },
    "C-FLUSH": {
        "requirement": "R-FLUSH",
        "behavior_group": "G-FLUSH",
        "coverage_group": "flush",
        "cover_points": [
            "flush_request",
            "flush_level",
            "flush_rob_flag",
            "flush_rob_value",
            "flush_is_former",
        ],
        "scenarios": ["S-FLUSH-FILTER", "S-FLUSH-SAMECYCLE"],
        "legal_stimulus": "level 0/1、robIdx 命中/更年轻/更老、同拍 flush+接受",
        "sampling_phase": "RisingEdge(clock); flush 与上升沿同拍作用于下一 valid",
        "valid_condition": "flush 优先于同拍接受",
        "comparison_location": "后续 env/tests 独立比较丢弃/存活集合与禁止副作用",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "implemented",
    },
    "C-WAKEUP": {
        "requirement": "R-WAKEUP",
        "behavior_group": "G-WAKEUP",
        "coverage_group": "wakeup",
        "cover_points": ["in_latency", "wakeup_wen", "wakeup_pdest", "wakeup_delay"],
        "scenarios": ["S-WAKEUP-FIXED", "S-WAKEUP-MERGE", "S-WAKEUP-NONFIXED-WEN"],
        "legal_stimulus": "各级 vpWen/latency 与非固定延迟唤醒",
        "sampling_phase": "RisingEdge(clock); wakeup 为组合输出",
        "valid_condition": "非固定优先，pdest 按级或合并；精确非固定 delay 保持 gap",
        "comparison_location": "后续 env/tests 独立比较 wen/pdest 与固定 delay",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "implemented",
    },
    "C-RESET": {
        "requirement": "R-RESET",
        "behavior_group": "G-RESET",
        "coverage_group": "reset",
        "cover_points": ["reset_active"],
        "scenarios": ["S-RESET-ASYNC"],
        "legal_stimulus": "流水有存活指令时异步 reset 与释放后新 uop",
        "sampling_phase": "RisingEdge(clock); reset 高有效异步",
        "valid_condition": "reset 高时各级 valid 清零，载荷由 valid 保护",
        "comparison_location": "后续 env/tests 独立比较复位清零与释放后路径",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "implemented",
    },
    "C-INPUT-DOMAIN": {
        "requirement": "R-INPUT-DOMAIN",
        "behavior_group": "G-INPUT-DOMAIN",
        "coverage_group": "input_domain",
        "cover_points": [
            "ex0_gp_ren_0",
            "ex0_gp_ren_1",
            "ex0_gp_ren_2",
            "ex0_fp_ren_1",
            "ex0_fp_ren_2",
        ],
        "scenarios": ["S-INPUT-LEGAL"],
        "legal_stimulus": "合法域 gpRen=0、fpRen_1/2=0，仅 vp/fp0/vl/imm",
        "sampling_phase": "RisingEdge(clock); ex0 bypassCtrl 携带的 ren",
        "valid_condition": "gp/fp1/2 越域不作正常功能反例",
        "comparison_location": "后续 env/tests 核对合法域；越域由上层承接",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "implemented",
    },
    "C-OUTPUT-CONSTANTS": {
        "requirement": "R-OUTPUT-CONSTANTS",
        "behavior_group": "G-OUTPUT-CONSTANTS",
        "coverage_group": "constants",
        "cover_points": ["v0_wb_data", "rob_exception_2", "is0_resp_success"],
        "scenarios": ["S-CONST-OUT"],
        "legal_stimulus": "reset 释放后任意合法写回",
        "sampling_phase": "RisingEdge(clock); 常量输出",
        "valid_condition": "v0.data 与 exceptionVec_2 恒 0；is0.success 恒 0",
        "comparison_location": "后续 env/tests 核对常量 0 且与事务无关",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "implemented",
    },
    "C-FU-NUMERIC": {
        "requirement": "R-FU-NUMERIC",
        "behavior_group": "G-FU-NUMERIC",
        "coverage_group": "exec",
        "cover_points": ["rob_fflags", "rob_vxsat"],
        "scenarios": [],
        "legal_stimulus": "待功能单元级验证提供合法激励",
        "sampling_phase": "RisingEdge(clock); 写回字段汇聚可观察",
        "valid_condition": "数值正确性需独立数值 oracle，本层不证明",
        "comparison_location": "子单元级验证承接；本层仅观察字段汇聚",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "observed_gap",
    },
    "C-CONFIG-RANGE": {
        "requirement": "R-CONFIG-RANGE",
        "behavior_group": "G-CONFIG",
        "coverage_group": "config",
        "cover_points": ["in_frm", "in_vxrm"],
        "scenarios": [],
        "legal_stimulus": "待上层给出 frm/vxrm/vtype 合法范围",
        "sampling_phase": "RisingEdge(clock); 实时配置输入",
        "valid_condition": "合法范围合同未提供",
        "comparison_location": "需外部 CSR 合同；当前仅观察输入取值",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "observed_gap",
    },
    "C-ENV-FLUSH": {
        "requirement": "R-ENV-FLUSH",
        "behavior_group": "G-ENV-FLUSH",
        "coverage_group": "flush",
        "cover_points": [
            "flush_request",
            "flush_level",
            "flush_rob_flag",
            "flush_rob_value",
            "flush_is_former",
        ],
        "scenarios": [],
        "legal_stimulus": "待集成环境给出 flush/读数据/写回时序合同",
        "sampling_phase": "RisingEdge(clock); flush 字段可观察",
        "valid_condition": "同拍合法性与更年轻判定由外部集成保证",
        "comparison_location": "需集成协议断言；本层不独立确认",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "observed_gap",
    },
    "C-EX0-PHASE": {
        "requirement": "R-EX0-PHASE",
        "behavior_group": "G-EX0-PHASE",
        "coverage_group": "exec",
        "cover_points": ["ex0_valid", "ex0_latency"],
        "scenarios": [],
        "legal_stimulus": "待集成环境确认 execute.entry 观测用途",
        "sampling_phase": "RisingEdge(clock); ex0 寄存器载荷",
        "valid_condition": "ex0Next 消费值与寄存器载荷存在一拍相位差",
        "comparison_location": "需集成确认；不以其替代执行单元消费值",
        "goal": 100,
        "weight": 1,
        "ignore": False,
        "status": "observed_gap",
    },
}


# Necessary crosses are co-sampled from the constituent points on the same
# rising edge. Derived transaction attributes (latency, matched identity) are
# added by the monitor snapshot path in the environment stage.
COVERAGE_CROSSES = (
    {
        "id": "X-RESP-FAIL",
        "group": "response",
        "points": ("is0_rd_fail", "is0_ld_cancel", "is0_wt_fail"),
        "scenarios": ("S-IS0-FAIL-BRANCHES",),
        "note": "rdFail/ldCancel/wtFail 组合区分 is0 fail 与 wtFail-only",
    },
    {
        "id": "X-RESP-BRANCHES",
        "group": "response",
        "points": ("is2_fp_rd_fail", "is1_resp_fail", "is1_resp_success"),
        "scenarios": ("S-IS1-RESP-BRANCHES",),
        "note": "is1 success 与 fp 读失败互斥分支",
    },
    {
        "id": "X-IMM-TYPE-VSEW",
        "group": "operand",
        "points": ("in_imm_type", "ex0_vsew"),
        "scenarios": ("S-OPERAND-IMM-EXPAND",),
        "note": "immType×vsew 交叉；精确展开仍为 gap",
    },
    {
        "id": "X-FLUSH-REQUEST-LEVEL",
        "group": "flush",
        "points": ("flush_request", "flush_level"),
        "scenarios": ("S-FLUSH-FILTER", "S-FLUSH-SAMECYCLE"),
        "note": "flush 请求与 level 0/1 的交叉",
    },
    {
        "id": "X-FLUSH-LEVEL-FORMER",
        "group": "flush",
        "points": ("flush_level", "flush_is_former"),
        "scenarios": ("S-FLUSH-FILTER",),
        "note": "level 0/1 与 isFormer 组合决定命中/更年轻丢弃集合",
    },
    {
        "id": "X-FLUSH-SAMECYCLE",
        "group": "accept",
        "points": ("is0_offer", "flush_request"),
        "scenarios": ("S-FLUSH-SAMECYCLE",),
        "note": "同拍 valid 与 flush 优先关系",
    },
    {
        "id": "X-READREQ-GATE",
        "group": "forward",
        "points": (
            "fp_rd_ren",
            "vp_rd_ren_0",
            "vp_rd_ren_1",
            "vp_rd_ren_2",
            "v0_rd_ren",
            "vl_rd_ren",
        ),
        "scenarios": ("S-READREQ-ISSUE", "S-READREQ-GATE"),
        "note": "四类请求 ren 门控组合",
    },
    {
        "id": "X-SRC0-SEL",
        "group": "operand",
        "points": ("ex0_vp_ren_0", "ex0_fp_ren_0"),
        "scenarios": ("S-OPERAND-SRC0-IMM",),
        "note": "src_0 由 fpRen_0|vpRen_0 抑制立即数",
    },
    {
        "id": "X-SRC12-SEL",
        "group": "operand",
        "points": (
            "ex0_vp_ren_1",
            "ex0_vp_ren_2",
            "ex0_fp_ren_1",
            "ex0_fp_ren_2",
        ),
        "scenarios": ("S-OPERAND-SRC12-IMM",),
        "note": "src_1/2 仅由 vpRen_n 抑制，fpRen_n 不影响",
    },
    {
        "id": "X-BYPASS-DELAY-IDX-0",
        "group": "bypass",
        "points": ("ex0_bypass_delay_0", "ex0_bypass_idx_0"),
        "scenarios": ("S-BYPASS-PREBYPASS",),
        "note": "src_0 旁路命中与未命中的 delay×idx 组合",
    },
    {
        "id": "X-BYPASS-DELAY-IDX-1",
        "group": "bypass",
        "points": ("ex0_bypass_delay_1", "ex0_bypass_idx_1"),
        "scenarios": ("S-BYPASS-PREBYPASS",),
        "note": "src_1 旁路命中与未命中的 delay×idx 组合",
    },
    {
        "id": "X-BYPASS-DELAY-IDX-2",
        "group": "bypass",
        "points": ("ex0_bypass_delay_2", "ex0_bypass_idx_2"),
        "scenarios": ("S-BYPASS-PREBYPASS",),
        "note": "src_2 旁路命中与未命中的 delay×idx 组合",
    },
    {
        "id": "X-WAKEUP-LAT-WEN",
        "group": "wakeup",
        "points": ("in_latency", "wakeup_wen", "wakeup_pdest"),
        "scenarios": ("S-WAKEUP-FIXED", "S-WAKEUP-MERGE"),
        "note": "固定延迟各级唤醒与多级 pdest 合并",
    },
    {
        "id": "X-EXEC-LAT-WB",
        "group": "exec",
        "points": ("ex0_latency", "rob_wb_valid", "vp_wb_wen"),
        "scenarios": ("S-EXEC-WB-FIXED", "S-EXEC-WB-NONFIXED"),
        "note": "固定/非固定延迟写回有效",
    },
)



def _resolve_fields(dut, names):
    """Resolve coverage fields to real DUT pins, rejecting missing fields."""
    resolved = {}
    for name in names:
        pin_name = FIELD_PINS[name]
        if not hasattr(dut, pin_name):
            raise AttributeError(
                f"coverage field {name!r} needs DUT pin {pin_name!r} which is missing"
            )
        resolved[name] = getattr(dut, pin_name)
    return resolved


def build_coverage_groups(dut, clock=None):
    """Instantiate and bind every formal group to the real DUT pins.

    The returned list is passed to the single ``Execution`` as
    ``Execution(backend, coverage=groups)``. Sampling phase is the rising edge
    of the supplied Execution backend clock; when ``clock`` is omitted the DUT
    ``clock`` pin is used (for standalone binding self-checks).  The Execution
    backend requires the sampling source to be its own clock object, so callers
    that start an Execution must pass ``backend.clock``.
    """
    trigger = RisingEdge(dut.clock if clock is None else clock)
    groups = []
    for name, definition in GROUP_DEFS.items():
        group = definition.instantiate(f"coverage.{name}")
        fields = _resolve_fields(dut, GROUP_FIELDS[name])
        group.bind(trigger=trigger, fields=fields, strategy="auto")
        groups.append(group)
    return groups


def coverage_execution(backend, dut):
    """Register the formal coverage groups with the single Execution."""
    return Execution(
        backend, coverage=build_coverage_groups(dut, clock=backend.clock))


def build_selfcheck_group(dut):
    """Bind the capture=False accounting group for local self-check sampling."""
    try:
        group = ACCOUNTING.instantiate("coverage.accounting", capture=False)
    except TypeError:
        group = ACCOUNTING.instantiate("coverage.accounting")
    group.bind(
        trigger=RisingEdge(dut.clock),
        fields={"is0_offer": dut.in_is0Next_valid},
        strategy="auto",
    )
    return group


def assert_coverage_accounting():
    """Executable consistency check for groups, checkpoints and scenarios.

    This only proves the bookkeeping is complete: every active scenario and
    checkpoint resolves to an existing group, the declared points and crosses
    belong to that group, and every gap carries a reason. It does not prove
    any oracle, sampling path or DUT behaviour.
    """
    errors = []
    if set(GROUP_POINTS) != set(GROUP_DEFS):
        errors.append("GROUP_POINTS and GROUP_DEFS declare different groups")
    for group_name, point_names in GROUP_POINTS.items():
        if not point_names:
            errors.append(f"group {group_name} has no cover points")
        for point_name in point_names:
            if point_name not in GROUP_FIELDS.get(group_name, ()):
                errors.append(
                    f"group {group_name} point {point_name} has no bound field"
                )
    if set(COVERAGE_CHECKPOINTS) != set(CHECKPOINT_GROUPS):
        errors.append("COVERAGE_CHECKPOINTS and CHECKPOINT_GROUPS differ")
    for checkpoint, entry in COVERAGE_CHECKPOINTS.items():
        group_name = CHECKPOINT_GROUPS.get(checkpoint)
        if entry.get("coverage_group") != group_name:
            errors.append(
                f"checkpoint {checkpoint} group mismatch "
                f"{entry.get('coverage_group')} != {group_name}"
            )
        if group_name not in GROUP_POINTS:
            errors.append(f"checkpoint {checkpoint} maps to unknown group {group_name}")
            continue
        for point_name in entry.get("cover_points", ()):
            if point_name not in GROUP_POINTS[group_name]:
                errors.append(
                    f"checkpoint {checkpoint} point {point_name} not in {group_name}"
                )
        goal = entry.get("goal")
        if not isinstance(goal, int) or not 0 <= goal <= 100:
            errors.append(f"checkpoint {checkpoint} has invalid goal {goal!r}")
        weight = entry.get("weight")
        if not isinstance(weight, int) or weight <= 0:
            errors.append(f"checkpoint {checkpoint} has invalid weight {weight!r}")
        if not isinstance(entry.get("ignore"), bool):
            errors.append(f"checkpoint {checkpoint} ignore must be bool")
        for scenario in entry.get("scenarios", ()):
            if scenario not in SCENARIO_GROUPS:
                errors.append(f"checkpoint {checkpoint} unknown scenario {scenario}")
            elif SCENARIO_GROUPS[scenario] != group_name:
                errors.append(
                    f"checkpoint {checkpoint} scenario {scenario} maps to "
                    f"{SCENARIO_GROUPS[scenario]} not {group_name}"
                )
    for scenario, group_name in SCENARIO_GROUPS.items():
        if group_name is not None and group_name not in GROUP_DEFS:
            errors.append(f"scenario {scenario} maps to unknown group {group_name}")
        if group_name is None and scenario not in SCENARIO_GAP_REASONS:
            errors.append(f"scenario {scenario} has no group and no gap reason")
    for behavior, group_name in BEHAVIOR_GROUPS.items():
        if group_name is not None and group_name not in GROUP_DEFS:
            errors.append(f"behavior {behavior} maps to unknown group {group_name}")
    for cross in COVERAGE_CROSSES:
        group_name = cross.get("group")
        if group_name not in GROUP_POINTS:
            errors.append(f"cross {cross.get('id')} unknown group {group_name}")
            continue
        for point_name in cross.get("points", ()):
            if point_name not in GROUP_POINTS[group_name]:
                errors.append(
                    f"cross {cross.get('id')} point {point_name} not in {group_name}"
                )
        for scenario in cross.get("scenarios", ()):
            if scenario not in SCENARIO_GROUPS:
                errors.append(f"cross {cross.get('id')} unknown scenario {scenario}")
    if errors:
        raise AssertionError("coverage accounting failed: " + "; ".join(errors))
    return {
        "groups": len(GROUP_DEFS),
        "points": sum(len(names) for names in GROUP_POINTS.values()),
        "crosses": len(COVERAGE_CROSSES),
        "scenarios": len(SCENARIO_GROUPS),
        "active_scenarios": sum(1 for value in SCENARIO_GROUPS.values() if value),
        "gap_scenarios": len(SCENARIO_GAP_REASONS),
        "checkpoints": len(CHECKPOINT_GROUPS),
        "behaviors": len(BEHAVIOR_GROUPS),
    }


def assert_coverage_points():
    """Validate point/bin/cross declarations and return a local summary.

    Bin objects and CrossDef points are checked from the declarative
    definitions. This is a bookkeeping self-check, not a DUT pass.
    """
    summary = assert_coverage_accounting()
    bin_count = 0
    declared_crosses = {(entry["group"], entry["id"]) for entry in COVERAGE_CROSSES}
    actual_crosses = set()
    errors = []
    for group_name, definition in GROUP_DEFS.items():
        points = getattr(definition, "points", None)
        if not points:
            continue
        for point in points:
            bins = getattr(point, "bins", None)
            if bins:
                bin_count += len(bins)
        for cross in getattr(definition, "crosses", ()) or ():
            actual_crosses.add((group_name, cross.name))
            for point_name in getattr(cross, "points", ()):
                if point_name not in GROUP_POINTS[group_name]:
                    errors.append(
                        f"cross {cross.name} in {group_name} references "
                        f"undeclared point {point_name}"
                    )
    if actual_crosses != declared_crosses:
        errors.append(
            "CrossDef declarations do not match COVERAGE_CROSSES: "
            f"actual={sorted(actual_crosses)} declared={sorted(declared_crosses)}"
        )
    if errors:
        raise AssertionError("coverage point check failed: " + "; ".join(errors))
    summary["bins"] = bin_count
    summary["crosses"] = len(actual_crosses)
    return summary



__all__ = [
    "FIELD_PINS",
    "GROUP_FIELDS",
    "GROUP_DEFS",
    "GROUP_POINTS",
    "SCENARIO_GROUPS",
    "SCENARIO_GAP_REASONS",
    "CHECKPOINT_GROUPS",
    "BEHAVIOR_GROUPS",
    "COVERAGE_CHECKPOINTS",
    "COVERAGE_CROSSES",
    "build_coverage_groups",
    "coverage_execution",
    "build_selfcheck_group",
    "assert_coverage_accounting",
    "assert_coverage_points",
]
