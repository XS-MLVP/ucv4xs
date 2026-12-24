"""Functional coverage for CtrlBlock/DecodeStage.

This module only defines coverage groups, bins, and the sampling interfaces that
bind them to the real DUT ports.  It does not run the DUT, does not compare
results, and does not claim that any bin has been hit.  Actual sampling credit is
established later by the environment and signed RunToffee receipts.

Traceability:
  * Design contract: ``docs/spec/design/DecodeStage.md`` (behavior_groups /
    requirements / checkpoints).
  * Verification contract: ``docs/spec/verification/DecodeStage.md``
    (scenario matrix and coverage association plan).
  * Each ``CoverPointDef`` ``description`` carries the owning ``COV-*`` group,
    the checkpoint ``C-*``, and the requirement ``R-*`` so the coverage points can
    be audited in batches against the accepted specifications.
  * Sampling binds only real top-level DUT ports exported by
    ``dut/DecodeStage/__init__.py``.  Internal state such as ``uopBufferNum`` is
    never read as an expected value; buffer occupancy is only inferred from the
    observable valid/ready history by the environment.

The auxiliary self-check group uses ``capture=False`` so that local assertions can
sample without contributing to the formal functional-coverage report.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


def _bit(name_low="low", name_high="high"):
    """Return the two bins for a 1-bit observed signal."""
    return {name_low: Bin.values(0), name_high: Bin.values(1)}


# ---------------------------------------------------------------------------
# COV-NORMAL: four decode channels, uop payload presence, illegal/exception,
# RAT addresses/hold, and stall pass-through.
# ---------------------------------------------------------------------------
COV_NORMAL = CoverGroupDef(
    "cov_normal",
    (
        CoverPointDef(
            "out_uop_0_valid",
            _bit("no_uop", "uop"),
            description="COV-NORMAL C-DECODE-CHANNEL R-DECODE-CHANNEL",
        ),
        CoverPointDef(
            "out_uop_0_bits_isVset",
            _bit("not_vset", "vset"),
            description="COV-NORMAL C-DECODE-CHANNEL R-DECODE-CHANNEL",
        ),
        CoverPointDef(
            "out_uop_0_bits_vecWen",
            _bit("scalar_or_no_vec_write", "vector_write"),
            description="COV-NORMAL C-DECODE-CHANNEL R-DECODE-CHANNEL",
        ),
        CoverPointDef(
            "out_uop_0_bits_v0Wen",
            _bit("v0_not_written", "v0_written"),
            description="COV-NORMAL C-UOP-REG R-UOP-REG",
        ),
        CoverPointDef(
            "out_uop_0_bits_isMove",
            _bit("not_move", "move"),
            description="COV-NORMAL C-DECODE R-DECODE-UOP",
        ),
        CoverPointDef(
            "out_uop_0_bits_uopIdx",
            {
                "uop_idx_0": Bin.values(0),
                "uop_idx_1": Bin.values(1),
                "uop_idx_2": Bin.values(2),
                "uop_idx_3": Bin.values(3),
            },
            description="COV-NORMAL C-DECODE R-DECODE-UOP",
        ),
        CoverPointDef(
            "out_uop_0_bits_firstUop",
            _bit("not_first", "first"),
            description="COV-NORMAL C-DECODE R-DECODE-UOP",
        ),
        CoverPointDef(
            "out_uop_0_bits_lastUop",
            _bit("not_last", "last"),
            description="COV-NORMAL C-DECODE R-DECODE-UOP",
        ),
        CoverPointDef(
            "out_uop_0_bits_exceptionVec_2",
            _bit("no_exception_ii", "exception_ii"),
            description="COV-NORMAL C-ILLEGAL R-DECODE-ILLEGAL",
        ),
        CoverPointDef(
            "out_uop_0_bits_exceptionVec_22",
            _bit("no_exception_vi", "exception_vi"),
            description="COV-NORMAL C-UOP-EXC R-UOP-EXC",
        ),
        CoverPointDef(
            "out_uop_0_bits_exceptionVec_3",
            _bit("trigger_nonzero", "trigger_zero"),
            description="COV-NORMAL C-UOP-EXC R-UOP-EXC",
        ),
        CoverPointDef(
            "out_uop_0_bits_selImm",
            {
                "selimm_zero": Bin.values(0),
                "selimm_five": Bin.values(5),
                "selimm_low4": Bin.values(1),
            },
            description="COV-NORMAL C-UOP-IMM R-UOP-IMM",
        ),
        CoverPointDef(
            "out_uop_0_bits_latency",
            {
                "latency_0": Bin.values(0),
                "latency_1": Bin.values(1),
                "latency_max": Bin.values(7),
            },
            description="COV-NORMAL C-UOP-LAT R-UOP-LAT",
        ),
        CoverPointDef(
            "out_uop_0_bits_lsrc_0",
            {
                "lsrc_0_zero": Bin.values(0),
                "lsrc_0_nonzero": Bin.values(1),
                "lsrc_0_max": Bin.values(31),
            },
            description="COV-NORMAL C-RAT-ADDR R-RAT-ADDR",
        ),
        CoverPointDef(
            "out_uop_0_bits_ldest",
            {
                "ldest_zero": Bin.values(0),
                "ldest_nonzero": Bin.values(1),
                "ldest_max": Bin.values(31),
            },
            description="COV-NORMAL C-UOP-REG R-UOP-REG",
        ),
        CoverPointDef(
            "out_intRat_0_0_hold",
            _bit("int_rat_not_held", "int_rat_held"),
            description="COV-NORMAL C-RAT R-RAT-HOLD",
        ),
        CoverPointDef(
            "out_fpRat_0_0_hold",
            _bit("fp_rat_not_held", "fp_rat_held"),
            description="COV-NORMAL C-RAT R-RAT-HOLD",
        ),
        CoverPointDef(
            "out_vecRat_0_0_hold",
            _bit("vec_rat_not_held", "vec_rat_held"),
            description="COV-NORMAL C-RAT R-RAT-HOLD",
        ),
    ),
)


# ---------------------------------------------------------------------------
# COV-BOUNDARY: 7-entry uop buffer capacity, order, occupancy next-state, and
# same-cycle enqueue/dequeue boundaries.
# ---------------------------------------------------------------------------
COV_BOUNDARY = CoverGroupDef(
    "cov_boundary",
    (
        CoverPointDef(
            "out_uop_0_valid",
            _bit("buffer_or_bypass_empty", "uop_present"),
            description="COV-BOUNDARY C-BUFFER C-OCC-NEXT R-BUFFER-CAP R-OCC-NEXT",
        ),
        CoverPointDef(
            "out_uop_7_valid",
            _bit("slots_0_6_only", "slot_7_occupied"),
            description="COV-BOUNDARY C-BUFFER C-OCC-NEXT R-BUFFER-CAP",
        ),
        CoverPointDef(
            "in_mop_0_ready",
            _bit("mop0_blocked", "mop0_accepting"),
            description="COV-BOUNDARY C-BUFFER C-OCC-NEXT R-BUFFER-CAP",
        ),
        CoverPointDef(
            "in_mop_1_ready",
            _bit("mop1_blocked", "mop1_accepting"),
            description="COV-BOUNDARY C-ACCEPT-VEC C-OCC-NEXT R-ACCEPT-VEC",
        ),
        CoverPointDef(
            "in_mop_7_ready",
            _bit("mop7_blocked", "mop7_accepting"),
            description="COV-BOUNDARY C-ACCEPT-VEC C-OCC-NEXT R-ACCEPT-VEC",
        ),
        CoverPointDef(
            "out_uop_0_ready",
            _bit("downstream_stall", "downstream_accept"),
            description="COV-BOUNDARY C-BUFFER C-BUFFER-ORDER R-BUFFER-CAP R-BUFFER-ORDER",
        ),
        CoverPointDef(
            "out_uop_0_bits_uopIdx",
            {
                "uop_idx_0": Bin.values(0),
                "uop_idx_1": Bin.values(1),
                "uop_idx_7": Bin.values(7),
            },
            description="COV-BOUNDARY C-BUFFER-ORDER R-BUFFER-ORDER",
        ),
        CoverPointDef(
            "out_uop_0_bits_firstUop",
            _bit("not_first", "first"),
            description="COV-BOUNDARY C-BUFFER-ORDER R-BUFFER-ORDER",
        ),
        CoverPointDef(
            "out_uop_0_bits_lastUop",
            _bit("not_last", "last"),
            description="COV-BOUNDARY C-BUFFER-ORDER R-BUFFER-ORDER",
        ),
    ),
)


# ---------------------------------------------------------------------------
# COV-BYPASS: empty-buffer bypass, empty selection, and buffer priority over the
# current-cycle decode result.
# ---------------------------------------------------------------------------
COV_BYPASS = CoverGroupDef(
    "cov_bypass",
    (
        CoverPointDef(
            "out_uop_0_valid",
            _bit("no_bypass_uop", "bypass_uop"),
            description="COV-BYPASS C-BYPASS C-BYPASS-NONE R-BYPASS-EMPTY R-BYPASS-NONE",
        ),
        CoverPointDef(
            "in_mop_0_valid",
            _bit("no_mop", "mop_valid"),
            description="COV-BYPASS C-BYPASS C-BYPASS-NONE R-BYPASS-EMPTY R-BYPASS-NONE",
        ),
        CoverPointDef(
            "out_uop_0_ready",
            _bit("bypass_wait", "bypass_accept"),
            description="COV-BYPASS C-BYPASS C-BYPASS-NONE R-BYPASS-EMPTY R-BYPASS-NONE",
        ),
        CoverPointDef(
            "out_uop_0_bits_uopIdx",
            {
                "uop_idx_0": Bin.values(0),
                "uop_idx_1": Bin.values(1),
            },
            description="COV-BYPASS C-BUFFER-PRIORITY R-BUFFER-PRIORITY",
        ),
        CoverPointDef(
            "out_uop_1_valid",
            _bit("single_uop", "second_uop_present"),
            description="COV-BYPASS C-BUFFER-PRIORITY R-BUFFER-PRIORITY",
        ),
    ),
)


# ---------------------------------------------------------------------------
# COV-WAIT: downstream backpressure and mop0 / mop1..7 wait reasons.
# ---------------------------------------------------------------------------
COV_WAIT = CoverGroupDef(
    "cov_wait",
    (
        CoverPointDef(
            "out_uop_0_ready",
            _bit("ready_low_wait", "ready_high_accept"),
            description="COV-WAIT C-ACCEPT R-ACCEPT-READY",
        ),
        CoverPointDef(
            "in_mop_0_valid",
            _bit("valid_low", "valid_high"),
            description="COV-WAIT C-ACCEPT C-ACCEPT-STABLE R-ACCEPT-READY R-ACCEPT-STABLE",
        ),
        CoverPointDef(
            "in_mop_0_ready",
            _bit("mop0_not_ready", "mop0_ready"),
            description="COV-WAIT C-ACCEPT R-ACCEPT-READY",
        ),
        CoverPointDef(
            "in_mop_1_valid",
            _bit("mop1_valid_low", "mop1_valid_high"),
            description="COV-WAIT C-ACCEPT-VEC R-ACCEPT-VEC",
        ),
        CoverPointDef(
            "in_mop_1_ready",
            _bit("mop1_wait_reason", "mop1_ready"),
            description="COV-WAIT C-ACCEPT-VEC R-ACCEPT-VEC",
        ),
        CoverPointDef(
            "in_mop_7_ready",
            _bit("mop7_wait_reason", "mop7_ready"),
            description="COV-WAIT C-ACCEPT-VEC R-ACCEPT-VEC",
        ),
        CoverPointDef(
            "out_uop_0_valid",
            _bit("no_delivery", "delivery_candidate"),
            description="COV-WAIT C-ACCEPT R-ACCEPT-READY",
        ),
    ),
)


# ---------------------------------------------------------------------------
# COV-RECOVERY: trap report/timing, redirect clear and next-cycle bypass, and
# reset occupancy/bypass recovery.
# ---------------------------------------------------------------------------
COV_RECOVERY = CoverGroupDef(
    "cov_recovery",
    (
        CoverPointDef(
            "out_toCSR_trapInstInfo_valid",
            _bit("no_trap", "trap_reported"),
            description="COV-RECOVERY C-TRAP C-TRAP-TIMING C-TRAP-FIRE R-TRAP-INFO R-TRAP-TIMING R-TRAP-FIRE",
        ),
        CoverPointDef(
            "in_redirect_valid",
            _bit("no_redirect", "redirect_active"),
            description="COV-RECOVERY C-REDIRECT C-TRAP-TIMING R-REDIRECT-CLEAR R-TRAP-TIMING",
        ),
        CoverPointDef(
            "reset",
            _bit("reset_released", "reset_active"),
            description="COV-RECOVERY C-RESET C-RESET-BYPASS R-RESET-OCC R-RESET-BYPASS",
        ),
        CoverPointDef(
            "out_uop_0_valid",
            _bit("no_output_after_recovery", "output_after_recovery"),
            description="COV-RECOVERY C-REDIRECT C-RESET-BYPASS R-REDIRECT-CLEAR R-RESET-BYPASS",
        ),
        CoverPointDef(
            "out_uop_0_ready",
            _bit("recovery_wait", "recovery_accept"),
            description="COV-RECOVERY C-REDIRECT C-RESET R-REDIRECT-CLEAR R-RESET-OCC",
        ),
        CoverPointDef(
            "out_uop_0_bits_uopIdx",
            {
                "uop_idx_0": Bin.values(0),
                "uop_idx_1": Bin.values(1),
                "uop_idx_7": Bin.values(7),
            },
            description="COV-RECOVERY C-TRAP R-TRAP-INFO",
        ),
        CoverPointDef(
            "out_toCSR_trapInstInfo_bits_ftqPtr_flag",
            _bit("trap_ftq_flag_0", "trap_ftq_flag_1"),
            description="COV-RECOVERY C-RESET-TRACK R-RESET-TRACK",
        ),
    ),
)


# ---------------------------------------------------------------------------
# COV-CONFIG: real-time vtype/vstart/CSR configuration participation without
# latching, plus config-dependent exception and simple/numWB effects.
# ---------------------------------------------------------------------------
COV_CONFIG = CoverGroupDef(
    "cov_config",
    (
        CoverPointDef(
            "in_mop_0_bits_vtype_illegal",
            _bit("vtype_legal", "vtype_illegal"),
            description="COV-CONFIG C-CONFIG R-CONFIG-REALTIME",
        ),
        CoverPointDef(
            "in_mop_0_bits_vtype_vsew",
            {
                "vsew_0": Bin.values(0),
                "vsew_1": Bin.values(1),
                "vsew_max": Bin.values(7),
            },
            description="COV-CONFIG C-CONFIG R-CONFIG-REALTIME",
        ),
        CoverPointDef(
            "in_mop_0_bits_vtype_vlmul",
            {
                "vlmul_0": Bin.values(0),
                "vlmul_1": Bin.values(1),
                "vlmul_max": Bin.values(7),
            },
            description="COV-CONFIG C-CONFIG R-CONFIG-REALTIME",
        ),
        CoverPointDef(
            "in_vstart",
            {
                "vstart_zero": Bin.values(0),
                "vstart_one": Bin.values(1),
                "vstart_max": Bin.values(127),
            },
            description="COV-CONFIG C-CONFIG R-CONFIG-REALTIME",
        ),
        CoverPointDef(
            "in_fromCSR_illegalInst_vsIsOff",
            _bit("vs_on", "vs_off"),
            description="COV-CONFIG C-CONFIG C-UOP-EXC R-CONFIG-REALTIME R-UOP-EXC",
        ),
        CoverPointDef(
            "in_fromCSR_illegalInst_fsIsOff",
            _bit("fs_on", "fs_off"),
            description="COV-CONFIG C-CONFIG R-CONFIG-REALTIME",
        ),
        CoverPointDef(
            "in_fromCSR_custom_highDensityRobCompressionEnable",
            _bit("compression_disabled", "compression_enabled"),
            description="COV-CONFIG C-UOP-WB R-UOP-WB",
        ),
        CoverPointDef(
            "out_uop_0_bits_simple",
            _bit("not_simple", "simple"),
            description="COV-CONFIG C-UOP-WB R-UOP-WB",
        ),
        CoverPointDef(
            "out_uop_0_bits_exceptionVec_2",
            _bit("no_exception_ii", "exception_ii"),
            description="COV-CONFIG C-UOP-EXC R-UOP-EXC",
        ),
        CoverPointDef(
            "out_uop_0_bits_numWB",
            {
                "numwb_1": Bin.values(1),
                "numwb_2": Bin.values(2),
                "numwb_max": Bin.values(16),
            },
            description="COV-CONFIG C-UOP-WB R-UOP-WB",
        ),
    ),
)


# ---------------------------------------------------------------------------
# Formal group registry and traceability metadata.
# ---------------------------------------------------------------------------
COVERAGE_GROUPS = {
    "cov_normal": COV_NORMAL,
    "cov_boundary": COV_BOUNDARY,
    "cov_bypass": COV_BYPASS,
    "cov_wait": COV_WAIT,
    "cov_recovery": COV_RECOVERY,
    "cov_config": COV_CONFIG,
}

GROUP_METADATA = (
    {
        "name": "cov_normal",
        "family": "COV-NORMAL",
        "requirements": (
            "R-DECODE-CHANNEL",
            "R-DECODE-UOP",
            "R-DECODE-ILLEGAL",
            "R-UOP-EXC",
            "R-UOP-REG",
            "R-UOP-WB",
            "R-UOP-IMM",
            "R-UOP-LAT",
            "R-RAT-HOLD",
            "R-RAT-ADDR",
            "R-STALL-PASS",
        ),
        "checkpoints": (
            "C-DECODE-CHANNEL",
            "C-DECODE",
            "C-ILLEGAL",
            "C-UOP-EXC",
            "C-UOP-REG",
            "C-UOP-WB",
            "C-UOP-IMM",
            "C-UOP-LAT",
            "C-RAT",
            "C-RAT-ADDR",
            "C-STALL",
        ),
        "scenarios": (
            "DEC-CHANNEL-FOUR",
            "DEC-UOP-FIELDS",
            "DEC-ILLEGAL",
            "UOP-EXC",
            "UOP-REG",
            "UOP-WB",
            "UOP-IMM",
            "UOP-LAT",
            "RAT-HOLD",
            "RAT-ADDR",
            "STALL-PASS",
        ),
        "observation": "egress.uop valid/payload fields, RAT addr/hold, stall reason",
    },
    {
        "name": "cov_boundary",
        "family": "COV-BOUNDARY",
        "requirements": (
            "R-BUFFER-CAP",
            "R-BUFFER-ORDER",
            "R-OCC-NEXT",
            "R-ACCEPT-VEC",
            "R-BUFFER-PRIORITY",
        ),
        "checkpoints": (
            "C-BUFFER",
            "C-BUFFER-ORDER",
            "C-OCC-NEXT",
            "C-ACCEPT-VEC",
            "C-BUFFER-PRIORITY",
        ),
        "scenarios": ("BUF-CAP", "BUF-ORDER", "OCC-NEXT", "ACC-VEC", "BUF-PRIORITY"),
        "observation": "out_uop_*_valid, in_mop_*_ready, out_uop_0_ready, uopIdx/order",
    },
    {
        "name": "cov_bypass",
        "family": "COV-BYPASS",
        "requirements": ("R-BYPASS-EMPTY", "R-BYPASS-NONE", "R-BUFFER-PRIORITY"),
        "checkpoints": ("C-BYPASS", "C-BYPASS-NONE", "C-BUFFER-PRIORITY"),
        "scenarios": ("BYPASS-EMPTY", "BYPASS-NONE", "BUF-PRIORITY"),
        "observation": "out_uop_0/1 valid, in_mop_0_valid, out_uop_0_ready",
    },
    {
        "name": "cov_wait",
        "family": "COV-WAIT",
        "requirements": ("R-ACCEPT-READY", "R-ACCEPT-STABLE", "R-ACCEPT-VEC"),
        "checkpoints": ("C-ACCEPT", "C-ACCEPT-STABLE", "C-ACCEPT-VEC"),
        "scenarios": ("ACC-READY-M0", "ACC-READY-M17", "ACC-STABLE", "ACC-VEC"),
        "observation": "out_uop_0_ready, in_mop_0/1/7 valid and ready",
    },
    {
        "name": "cov_recovery",
        "family": "COV-RECOVERY",
        "requirements": (
            "R-TRAP-INFO",
            "R-TRAP-TIMING",
            "R-TRAP-FIRE",
            "R-REDIRECT-CLEAR",
            "R-RESET-OCC",
            "R-RESET-BYPASS",
            "R-RESET-TRACK",
        ),
        "checkpoints": (
            "C-TRAP",
            "C-TRAP-TIMING",
            "C-TRAP-FIRE",
            "C-REDIRECT",
            "C-RESET",
            "C-RESET-BYPASS",
            "C-RESET-TRACK",
        ),
        "scenarios": (
            "TRAP-INFO",
            "TRAP-TIMING",
            "TRAP-FIRE",
            "REDIRECT-CLEAR",
            "RESET-OCC",
            "RESET-BYPASS",
            "RESET-TRACK",
        ),
        "observation": "out_toCSR_trapInstInfo_valid, in_redirect_valid, reset, egress valid/ready",
    },
    {
        "name": "cov_config",
        "family": "COV-CONFIG",
        "requirements": ("R-CONFIG-REALTIME", "R-UOP-EXC", "R-UOP-WB"),
        "checkpoints": ("C-CONFIG", "C-UOP-EXC", "C-UOP-WB"),
        "scenarios": ("CONFIG-REALTIME", "UOP-EXC", "UOP-WB"),
        "observation": "vtype/specvtype/vstart/CSR inputs and same-cycle exception/simple/numWB",
    },
)


# ---------------------------------------------------------------------------
# Sampling interfaces.  Each formal group is sampled once per rising edge with
# only the pins that its coverage points observe.
# ---------------------------------------------------------------------------
def _bind_normal(dut):
    group = COV_NORMAL.instantiate("decodestage.cov_normal")
    group.bind(
        trigger=RisingEdge(dut.GetXClock()),
        fields={
            "out_uop_0_valid": dut.out_uop_0_valid,
            "out_uop_0_bits_isVset": dut.out_uop_0_bits_isVset,
            "out_uop_0_bits_vecWen": dut.out_uop_0_bits_vecWen,
            "out_uop_0_bits_v0Wen": dut.out_uop_0_bits_v0Wen,
            "out_uop_0_bits_isMove": dut.out_uop_0_bits_isMove,
            "out_uop_0_bits_uopIdx": dut.out_uop_0_bits_uopIdx,
            "out_uop_0_bits_firstUop": dut.out_uop_0_bits_firstUop,
            "out_uop_0_bits_lastUop": dut.out_uop_0_bits_lastUop,
            "out_uop_0_bits_exceptionVec_2": dut.out_uop_0_bits_exceptionVec_2,
            "out_uop_0_bits_exceptionVec_22": dut.out_uop_0_bits_exceptionVec_22,
            "out_uop_0_bits_exceptionVec_3": dut.out_uop_0_bits_exceptionVec_3,
            "out_uop_0_bits_selImm": dut.out_uop_0_bits_selImm,
            "out_uop_0_bits_latency": dut.out_uop_0_bits_latency,
            "out_uop_0_bits_lsrc_0": dut.out_uop_0_bits_lsrc_0,
            "out_uop_0_bits_ldest": dut.out_uop_0_bits_ldest,
            "out_intRat_0_0_hold": dut.out_intRat_0_0_hold,
            "out_fpRat_0_0_hold": dut.out_fpRat_0_0_hold,
            "out_vecRat_0_0_hold": dut.out_vecRat_0_0_hold,
        },
        strategy="auto",
    )
    return group


def _bind_boundary(dut):
    group = COV_BOUNDARY.instantiate("decodestage.cov_boundary")
    group.bind(
        trigger=RisingEdge(dut.GetXClock()),
        fields={
            "out_uop_0_valid": dut.out_uop_0_valid,
            "out_uop_7_valid": dut.out_uop_7_valid,
            "in_mop_0_ready": dut.in_mop_0_ready,
            "in_mop_1_ready": dut.in_mop_1_ready,
            "in_mop_7_ready": dut.in_mop_7_ready,
            "out_uop_0_ready": dut.out_uop_0_ready,
            "out_uop_0_bits_uopIdx": dut.out_uop_0_bits_uopIdx,
            "out_uop_0_bits_firstUop": dut.out_uop_0_bits_firstUop,
            "out_uop_0_bits_lastUop": dut.out_uop_0_bits_lastUop,
        },
        strategy="auto",
    )
    return group


def _bind_bypass(dut):
    group = COV_BYPASS.instantiate("decodestage.cov_bypass")
    group.bind(
        trigger=RisingEdge(dut.GetXClock()),
        fields={
            "out_uop_0_valid": dut.out_uop_0_valid,
            "in_mop_0_valid": dut.in_mop_0_valid,
            "out_uop_0_ready": dut.out_uop_0_ready,
            "out_uop_0_bits_uopIdx": dut.out_uop_0_bits_uopIdx,
            "out_uop_1_valid": dut.out_uop_1_valid,
        },
        strategy="auto",
    )
    return group


def _bind_wait(dut):
    group = COV_WAIT.instantiate("decodestage.cov_wait")
    group.bind(
        trigger=RisingEdge(dut.GetXClock()),
        fields={
            "out_uop_0_ready": dut.out_uop_0_ready,
            "in_mop_0_valid": dut.in_mop_0_valid,
            "in_mop_0_ready": dut.in_mop_0_ready,
            "in_mop_1_valid": dut.in_mop_1_valid,
            "in_mop_1_ready": dut.in_mop_1_ready,
            "in_mop_7_ready": dut.in_mop_7_ready,
            "out_uop_0_valid": dut.out_uop_0_valid,
        },
        strategy="auto",
    )
    return group


def _bind_recovery(dut):
    group = COV_RECOVERY.instantiate("decodestage.cov_recovery")
    group.bind(
        trigger=RisingEdge(dut.GetXClock()),
        fields={
            "out_toCSR_trapInstInfo_valid": dut.out_toCSR_trapInstInfo_valid,
            "in_redirect_valid": dut.in_redirect_valid,
            "reset": dut.reset,
            "out_uop_0_valid": dut.out_uop_0_valid,
            "out_uop_0_ready": dut.out_uop_0_ready,
            "out_uop_0_bits_uopIdx": dut.out_uop_0_bits_uopIdx,
            "out_toCSR_trapInstInfo_bits_ftqPtr_flag": (
                dut.out_toCSR_trapInstInfo_bits_ftqPtr_flag
            ),
        },
        strategy="auto",
    )
    return group


def _bind_config(dut):
    group = COV_CONFIG.instantiate("decodestage.cov_config")
    group.bind(
        trigger=RisingEdge(dut.GetXClock()),
        fields={
            "in_mop_0_bits_vtype_illegal": dut.in_mop_0_bits_vtype_illegal,
            "in_mop_0_bits_vtype_vsew": dut.in_mop_0_bits_vtype_vsew,
            "in_mop_0_bits_vtype_vlmul": dut.in_mop_0_bits_vtype_vlmul,
            "in_vstart": dut.in_vstart,
            "in_fromCSR_illegalInst_vsIsOff": dut.in_fromCSR_illegalInst_vsIsOff,
            "in_fromCSR_illegalInst_fsIsOff": dut.in_fromCSR_illegalInst_fsIsOff,
            "in_fromCSR_custom_highDensityRobCompressionEnable": (
                dut.in_fromCSR_custom_highDensityRobCompressionEnable
            ),
            "out_uop_0_bits_simple": dut.out_uop_0_bits_simple,
            "out_uop_0_bits_exceptionVec_2": dut.out_uop_0_bits_exceptionVec_2,
            "out_uop_0_bits_numWB": dut.out_uop_0_bits_numWB,
        },
        strategy="auto",
    )
    return group


_BINDERS = (
    _bind_normal,
    _bind_boundary,
    _bind_bypass,
    _bind_wait,
    _bind_recovery,
    _bind_config,
)


def build_coverage_groups(dut):
    """Return the formal coverage groups bound to the real DUT ports."""
    return [binder(dut) for binder in _BINDERS]


def build_coverage_execution(backend, dut):
    """Return the formal-coverage ``Execution`` bound to the real DUT ports.

    The environment registers this execution and drives real transactions.  No
    bin hit or comparison is claimed here; the signed run's functional-coverage
    JSON is the only source of actual hit counts.
    """
    groups = build_coverage_groups(dut)
    return Execution(backend, coverage=groups)


# ---------------------------------------------------------------------------
# Auxiliary self-check group.  It is intentionally isolated from formal
# functional coverage with capture=False and is only used by local self-checks.
# ---------------------------------------------------------------------------
def selftest_ready_equality_group():
    """Build a capture=False group for the mop0 ready equality local assertion."""
    definition = CoverGroupDef(
        "selftest_ready_equality",
        (
            CoverPointDef(
                "in_mop_0_ready",
                _bit("mop0_ready_low", "mop0_ready_high"),
                description="SELFTEST C-ACCEPT R-ACCEPT-READY (not formal coverage)",
            ),
            CoverPointDef(
                "out_uop_0_ready",
                _bit("rename_ready_low", "rename_ready_high"),
                description="SELFTEST C-ACCEPT R-ACCEPT-READY (not formal coverage)",
            ),
        ),
        capture=False,
    )
    return definition


def build_selftest_execution(backend, dut):
    """Return a capture=False ``Execution`` for local ready-equality assertions."""
    group = selftest_ready_equality_group().instantiate("decodestage.selftest_ready")
    group.bind(
        trigger=RisingEdge(dut.GetXClock()),
        fields={
            "in_mop_0_ready": dut.in_mop_0_ready,
            "out_uop_0_ready": dut.out_uop_0_ready,
        },
        strategy="auto",
    )
    return Execution(backend, coverage=[group])


# ---------------------------------------------------------------------------
# Executable consistency self-check: account for every behavior family,
# requirement, checkpoint and scenario declared by the accepted specs.
# ---------------------------------------------------------------------------
_EXPECTED_FAMILIES = (
    "COV-NORMAL",
    "COV-BOUNDARY",
    "COV-BYPASS",
    "COV-WAIT",
    "COV-RECOVERY",
    "COV-CONFIG",
)

_EXPECTED_CHECKPOINTS = (
    "C-ACCEPT",
    "C-ACCEPT-STABLE",
    "C-DECODE-CHANNEL",
    "C-DECODE",
    "C-ILLEGAL",
    "C-BUFFER",
    "C-BUFFER-ORDER",
    "C-BYPASS",
    "C-BYPASS-NONE",
    "C-BUFFER-PRIORITY",
    "C-RAT",
    "C-RAT-ADDR",
    "C-TRAP",
    "C-TRAP-TIMING",
    "C-STALL",
    "C-CONFIG",
    "C-REDIRECT",
    "C-RESET",
    "C-RESET-BYPASS",
    "C-RESET-TRACK",
    "C-ACCEPT-VEC",
    "C-UOP-EXC",
    "C-UOP-REG",
    "C-UOP-WB",
    "C-UOP-IMM",
    "C-UOP-LAT",
    "C-TRAP-FIRE",
    "C-OCC-NEXT",
)


def check_consistency():
    """Mechanically verify group/requirement/checkpoint/scenario accounting.

    This proves only that the coverage module's bookkeeping matches the accepted
    specifications.  It does not prove any oracle, comparison, stimulus legality,
    or bin hit.
    """
    names = [row["name"] for row in GROUP_METADATA]
    assert len(names) == len(set(names)), "duplicate coverage group names"
    assert set(names) == set(COVERAGE_GROUPS), "metadata and group registry differ"

    families = {row["family"] for row in GROUP_METADATA}
    assert families == set(_EXPECTED_FAMILIES), f"missing families: {set(_EXPECTED_FAMILIES) - families}"

    checkpoints = {cp for row in GROUP_METADATA for cp in row["checkpoints"]}
    missing = set(_EXPECTED_CHECKPOINTS) - checkpoints
    assert not missing, f"checkpoints without a coverage group: {sorted(missing)}"
    unknown = checkpoints - set(_EXPECTED_CHECKPOINTS)
    assert not unknown, f"unknown checkpoint references: {sorted(unknown)}"

    for row in GROUP_METADATA:
        assert row["requirements"], f"{row['name']} has no requirement mapping"
        assert row["checkpoints"], f"{row['name']} has no checkpoint mapping"
        assert row["scenarios"], f"{row['name']} has no scenario mapping"
        assert row["observation"], f"{row['name']} has no observation description"
    return True


if __name__ == "__main__":
    check_consistency()
    print("DecodeStage coverage accounting OK:", ", ".join(sorted(COVERAGE_GROUPS)))
