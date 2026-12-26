"""Functional coverage model for the LoadUnitS3 Toffee UT project.

Derived from:
* ut_project/docs/spec/design/LoadUnitS3.md (behavior_groups, requirements,
  checkpoints, observation precision OBS-01..OBS-15)
* ut_project/docs/spec/verification/LoadUnitS3.md (behavior_matrix, scenarios,
  equivalence classes and independent oracle notes)

All requirements remain inferred/open in this derive-mode project.  Coverage
definitions and bin names do not constitute a functional PASS; a bin is only a
request to observe and classify a real transaction snapshot after the
environment and tests compare it against the independent oracle.

Sampling contract:
Every formal group is sampled from the single transaction-snapshot consumption
path (monitor -> compare -> sample).  The snapshot must be built from real DUT
ports at the declared phase; missing fields raise KeyError instead of being
defaulted to zero.  Derived classification fields are computed by the monitor
from observed inputs/outputs and history on that same path.

Open/conflict observations (S3-FAULT-TRIGGER-CONFLICT, S3-SPECIAL-CONFLICT,
S3-DOMAIN-ILLEGAL-DOMAIN, missing-field gaps and static OBS) are kept in a
separate capture=False auxiliary group so they never enter the formal
functional coverage JSON.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef


ACTIVE_CHECKPOINTS = (
    "C-DOMAIN",
    "C-KILL",
    "C-CANCEL",
    "C-CONCAT",
    "C-WB",
    "C-RFW",
    "C-LQ-1",
    "C-LQ-2",
    "C-REPLAY",
    "C-REVOKE",
    "C-ROLLBACK",
    "C-EXCINFO",
    "C-FAULT",
    "C-REG",
)

OPEN_OR_STATIC_CHECKPOINTS = ("C-SPECIAL", "C-OBS")

ACTIVE_SCENARIOS = (
    "S3-DOMAIN-RESET",
    "S3-DOMAIN-IFACE",
    "S3-KILL-PAIR",
    "S3-CANCEL-WRITEBACK",
    "S3-CANCEL-SIGNAL",
    "S3-CONCAT-FIELDS",
    "S3-CONCAT-PIPEOUT",
    "S3-WB-ARM",
    "S3-WB-DEBUGINFO",
    "S3-RFW-ENABLE",
    "S3-RFW-PDEST",
    "S3-LQ-VALID",
    "S3-LQ-ADDR-SELECT",
    "S3-LQ-UOP-HEAD",
    "S3-LQ-CAUSE-PRIORITY",
    "S3-LQ-REPINFO",
    "S3-REPLAY-ACCEPT",
    "S3-REPLAY-PAYLOAD",
    "S3-REVOKE-ENCODE",
    "S3-ROLLBACK-TRIGGER",
    "S3-ROLLBACK-LEVEL-PAYLOAD",
    "S3-EXCINFO-VALID",
    "S3-EXCINFO-FIELDS",
    "S3-FAULT-DCACHE",
    "S3-FAULT-ECC",
    "S3-REG-VALID",
    "S3-REG-BITS",
)

DEFERRED_OR_OUT_OF_DOMAIN_SCENARIOS = (
    "S3-DOMAIN-ILLEGAL-DOMAIN",
    "S3-LQ-MISSING-FIELDS",
    "S3-REPLAY-MISSING-FIELDS",
    "S3-FAULT-TRIGGER-CONFLICT",
    "S3-SPECIAL-CONFLICT",
    "S3-OBS-STATIC",
)


COVERAGE_POLICY = {
    "default_goal_percent": 100,
    "goal_override": "none: task convention keeps default 100% for every bin",
    "weight": "uniform: no weight overrides",
    "ignore": "none: no bin is ignored or removed to obtain green results",
    "cross_scope": (
        "key cross products are encoded as derived classification coverpoints "
        "(concat_condition_mode, debuginfo_mode, cause_priority_winner, "
        "denied_corrupt_priority, ecc_case, fast_replay_outcome, revoke_pair, "
        "reg_edge_class) rather than a separate Cross API; no cross is narrowed"
    ),
    "sampling_phase": (
        "combinational outputs sampled in the stable window before posedge clock; "
        "registered pipeOut outputs sampled after posedge clock; async reset "
        "sampled after reset edge; all sampled from real DUT ports in the monitor"
    ),
    "comparison_location": (
        "environment monitor/checker compares the same immutable snapshot with the "
        "independent model before calling LoadUnitS3Coverage.sample_*; coverage "
        "never substitutes for the comparison and no expected is read from DUT"
    ),
    "legal_stimulus": "scenario IDs in CoverPointDef descriptions map each bin to verification spec scenarios",
    "auxiliary_capture": "AuxiliaryCoverage uses capture=False and is excluded from formal functional coverage JSON",
}


DOMAIN_COVERAGE = CoverGroupDef("domain", (
    CoverPointDef("reset_asserted", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-DOMAIN R-DOMAIN-001 S3-DOMAIN-RESET: async reset observed high/low"),
    CoverPointDef("idle_cycle", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-DOMAIN R-DOMAIN-001 S3-DOMAIN-RESET: pipeIn_valid=0 idle cycle observed"),
    CoverPointDef("pipe_in_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-DOMAIN R-DOMAIN-001 S3-DOMAIN-IFACE: legal pipeIn transaction offered"),
    CoverPointDef("pipe_out_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-DOMAIN R-DOMAIN-001 S3-DOMAIN-IFACE: registered pipeOut valid observed"),
    CoverPointDef("fast_replay_ready", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-DOMAIN R-DOMAIN-001 S3-DOMAIN-IFACE: only ready input sampled both values"),
    CoverPointDef("pipe_out_bits_history_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-DOMAIN R-DOMAIN-001 S3-DOMAIN-RESET: before/after first legal pipeIn capture"),
    CoverPointDef("reset_release_observed", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-DOMAIN R-DOMAIN-001 S3-DOMAIN-RESET: reset release followed by legal cycle"),
))

KILL_COVERAGE = CoverGroupDef("kill", (
    CoverPointDef("redirect_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-KILL R-KILL-001 S3-KILL-PAIR: redirect valid control"),
    CoverPointDef("kill", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-KILL R-KILL-001 S3-KILL-PAIR: independent kill formula result"),
    CoverPointDef("fast_replay_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-KILL R-KILL-001 S3-KILL-PAIR: same-cycle fastReplay suppression"),
    CoverPointDef("pipe_out_valid_next", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-KILL R-KILL-001 S3-KILL-PAIR: next-cycle pipeOutValid suppression"),
    CoverPointDef("same_rob_index", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-KILL R-KILL-001 S3-KILL-PAIR: same ROB flag/value comparison branch"),
    CoverPointDef("ring_compare", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-KILL R-KILL-001 S3-KILL-PAIR: ring flag/value comparison branch"),
    CoverPointDef("is_former_boundary", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-KILL R-KILL-001 S3-KILL-PAIR: isFormer boundary branch"),
    CoverPointDef("writeback_any_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-KILL R-KILL-001 S3-KILL-PAIR: same-cycle writeback outputs active"),
    CoverPointDef("kill_writeback_mode",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3)},
                  description="C-KILL R-KILL-001 S3-KILL-PAIR: encoded kill x writeback_any_valid"),
    CoverPointDef("kill_suppression_context",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2),
                   "3": Bin.values(3), "4": Bin.values(4)},
                  description=(
                      "C-KILL R-KILL-001 S3-KILL-PAIR: kill=0 / kill with fastReplay-only "
                      "request / kill with pipeOut-only request / kill with both requests / "
                      "kill with neither request"
                  )),
))

CANCEL_COVERAGE = CoverGroupDef("cancel", (
    CoverPointDef("unalign_head", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CANCEL R-CANCEL-001 S3-CANCEL-WRITEBACK: unalignHead input"),
    CoverPointDef("unalign_tail_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CANCEL R-CANCEL-001 S3-CANCEL-WRITEBACK: unalignTailValid input"),
    CoverPointDef("cancel_t", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CANCEL R-CANCEL-001 S3-CANCEL-WRITEBACK: cancel_T combination"),
    CoverPointDef("io_cancel", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CANCEL R-CANCEL-001 S3-CANCEL-SIGNAL: io_cancel output"),
    CoverPointDef("instr_type0_scalar", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CANCEL R-CANCEL-001 S3-CANCEL-SIGNAL: inferred isScalar instrType[0]"),
    CoverPointDef("should_wakeup_merged", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CANCEL R-CANCEL-001 S3-CANCEL-SIGNAL: merged shouldWakeup"),
    CoverPointDef("pipe_in_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CANCEL R-CANCEL-001 S3-CANCEL-WRITEBACK: valid gating of cancel side effects"),
    CoverPointDef("pipe_out_valid_next", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CANCEL R-CANCEL-001 S3-CANCEL-WRITEBACK: next-cycle pipeOutValid"),
    CoverPointDef("writeback_any_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CANCEL R-CANCEL-001 S3-CANCEL-WRITEBACK: writeback-class valid aggregate"),
    CoverPointDef("update_addr_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CANCEL R-CANCEL-001 S3-CANCEL-WRITEBACK: lqWrite updateAddrValid"),
    CoverPointDef("cancel_head_tail_mode",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3)},
                  description="C-CANCEL R-CANCEL-001 S3-CANCEL-WRITEBACK: unalignHead x unalignTailValid"),
    CoverPointDef("cancel_io_condition",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3)},
                  description="C-CANCEL R-CANCEL-001 S3-CANCEL-SIGNAL: cancel_T x (~shouldWakeup&scalar)"),
))

CONCAT_COVERAGE = CoverGroupDef("concat", (
    CoverPointDef("concat_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CONCAT R-CONCAT-001 S3-CONCAT-FIELDS: unalignConcat_valid control"),
    CoverPointDef("concat_has_exception", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CONCAT R-CONCAT-001 S3-CONCAT-FIELDS: concat hasException control"),
    CoverPointDef("concat_cause_or_r", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CONCAT R-CONCAT-001 S3-CONCAT-FIELDS: concat causeOrR control"),
    CoverPointDef("concat_condition_mode",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3),
                   "4": Bin.values(4), "5": Bin.values(5), "6": Bin.values(6), "7": Bin.values(7)},
                  description="C-CONCAT R-CONCAT-001 S3-CONCAT-FIELDS: valid x hasException x causeOrR"),
    CoverPointDef("e_tail_select", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CONCAT R-CONCAT-001 S3-CONCAT-FIELDS: E=concat_valid&hasException"),
    CoverPointDef("use_s4_head_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CONCAT R-CONCAT-001 S3-CONCAT-FIELDS: useS4HeadReplay=concat_valid&causeOrR"),
    CoverPointDef("exception_vec_5", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CONCAT R-CONCAT-001 S3-CONCAT-FIELDS: merged exceptionVec_5"),
    CoverPointDef("exception_vec_19", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CONCAT R-CONCAT-001 S3-CONCAT-FIELDS: merged exceptionVec_19"),
    CoverPointDef("pipe_out_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CONCAT R-CONCAT-001 S3-CONCAT-PIPEOUT: registered pipeOut valid"),
    CoverPointDef("pipe_out_tail_differs", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CONCAT R-CONCAT-001 S3-CONCAT-PIPEOUT: tail fields differ from head"),
    CoverPointDef("lq_addr_tail_select", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CONCAT R-CONCAT-001 S3-CONCAT-FIELDS: concat selected for vaddr/mask/paddr"),
    CoverPointDef("va_need_ext_tail_select", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-CONCAT R-CONCAT-001 S3-CONCAT-FIELDS: vaNeedExt tail selection condition"),
))

WB_COVERAGE = CoverGroupDef("wb", (
    CoverPointDef("should_writeback_in", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: pipeIn.shouldWriteback input"),
    CoverPointDef("should_wakeup_in", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: pipeIn.shouldWakeup input"),
    CoverPointDef("vec_wen", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: vecWen ldout/vldout routing"),
    CoverPointDef("dcache_fault", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: dcacheFault arm contribution"),
    CoverPointDef("ecc_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: eccReplay wakeup/writeback gating"),
    CoverPointDef("concat_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: concat valid arm selection"),
    CoverPointDef("head_always_writeback", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: immediate exception-head writeback arm"),
    CoverPointDef("writeback_depend_on_tail", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: tail-dependent writeback arm"),
    CoverPointDef("s3_should_writeback", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: s3ShouldWriteback result"),
    CoverPointDef("s3_should_wakeup", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: s3ShouldWakeup result"),
    CoverPointDef("ldout_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: ldout_toRob valid"),
    CoverPointDef("vldout_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: vldout_toRob valid"),
    CoverPointDef("update_addr_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: lqWrite updateAddrValid"),
    CoverPointDef("wb_split_class",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2)},
                  description="C-WB R-WB-001 S3-WB-ARM: none/ldout/vldout mutually exclusive split"),
    CoverPointDef("cancel_t", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-ARM: cancel_T writeback suppression"),
    CoverPointDef("uncache_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-DEBUGINFO: uncacheReplay debugInfo input"),
    CoverPointDef("nc_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-DEBUGINFO: ncReplay debugInfo input"),
    CoverPointDef("pmp_mmio", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-DEBUGINFO: pmp_mmio debugInfo input"),
    CoverPointDef("debug_is_mmio", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-DEBUGINFO: ldout debugInfo_isMMIO output"),
    CoverPointDef("debug_is_ncio", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-WB R-WB-001 S3-WB-DEBUGINFO: ldout debugInfo_isNCIO output"),
    CoverPointDef("debuginfo_mode",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3),
                   "4": Bin.values(4), "5": Bin.values(5), "6": Bin.values(6), "7": Bin.values(7)},
                  description="C-WB R-WB-001 S3-WB-DEBUGINFO: uncacheReplay x ncReplay x pmp_mmio"),
))

RFW_COVERAGE = CoverGroupDef("rfw", (
    CoverPointDef("rf_wen", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-ENABLE: pipeIn.rfWen"),
    CoverPointDef("fp_wen", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-ENABLE: pipeIn.fpWen"),
    CoverPointDef("vec_wen", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-ENABLE: pipeIn.vecWen"),
    CoverPointDef("v0_wen", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-ENABLE: pipeIn.v0Wen"),
    CoverPointDef("should_wakeup_merged", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-ENABLE: merged shouldWakeup gate"),
    CoverPointDef("cancel_t", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-ENABLE: cancel_T gate"),
    CoverPointDef("should_writeback_in", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-ENABLE: RF write independence from shouldWriteback"),
    CoverPointDef("ldout_to_int_rf_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-ENABLE: ldout_toIntRf_valid"),
    CoverPointDef("ldout_to_fp_rf_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-ENABLE: ldout_toFpRf_valid"),
    CoverPointDef("vldout_to_vec_rf_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-ENABLE: vldout_toVecRf_valid"),
    CoverPointDef("vldout_to_v0_rf_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-ENABLE: vldout_toV0Rf_valid"),
    CoverPointDef("vld_s3_wakeup_wen", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-ENABLE: vldS3WakeUp_wen"),
    CoverPointDef("pdest_bit7", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-PDEST: pdest bit7 pass-through boundary"),
    CoverPointDef("pdest_low7_nonzero", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-RFW R-RFW-001 S3-RFW-PDEST: pdest low 7 bits nonzero"),
    CoverPointDef("pdest_sample_class",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3)},
                  description="C-RFW R-RFW-001 S3-RFW-PDEST: 0x00/0x7F/0x80/0xA5 samples"),
    CoverPointDef("rfw_gate_mode",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3)},
                  description="C-RFW R-RFW-001 S3-RFW-ENABLE: shouldWakeup x cancel_T gate"),
))

LQ_FIELDS_COVERAGE = CoverGroupDef("lq_fields", (
    CoverPointDef("pipe_in_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-VALID: pipeIn valid gate"),
    CoverPointDef("lq_write_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-VALID: io_lqWrite_valid output"),
    CoverPointDef("fast_replay_accepted", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-VALID: fastReplay valid&ready accepted"),
    CoverPointDef("fast_replay_ready", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-VALID: fastReplay_ready input"),
    CoverPointDef("should_fast_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-VALID: shouldFastReplay input"),
    CoverPointDef("allow_rr", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-VALID: allowRR result"),
    CoverPointDef("exception", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-VALID: merged exception gate"),
    CoverPointDef("ecc_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-VALID: eccReplay gate"),
    CoverPointDef("cancel_t", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-VALID: cancel_T gate"),
    CoverPointDef("concat_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-ADDR-SELECT: concat valid selection"),
    CoverPointDef("concat_has_exception", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-ADDR-SELECT: concat hasException selection"),
    CoverPointDef("addr_select_tail", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-ADDR-SELECT: vaddr/mask/paddr tail select"),
    CoverPointDef("fullva_select_tail", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-ADDR-SELECT: fullva/gpaddr tail select"),
    CoverPointDef("is_hyper", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-ADDR-SELECT: isHyper always head"),
    CoverPointDef("head_is_hyper", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-ADDR-SELECT: head tlbException_isHyper input"),
    CoverPointDef("is_hyper_tail_exception_mode",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3)},
                  description=(
                      "C-LQ-1 R-LQ-001 S3-LQ-ADDR-SELECT: E=concat_valid&hasException x "
                      "isHyper output (head-only; OBS-13 concat input exports no isHyper)"
                  )),
    CoverPointDef("sched_index_tail_select", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-ADDR-SELECT: schedIndex concat select"),
    CoverPointDef("handled_by_mshr_concat_select", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-ADDR-SELECT: handledByMSHR concat cause_6 select"),
    CoverPointDef("isvec", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-UOP-HEAD: isvec from instrType[1]"),
    CoverPointDef("update_addr_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-UOP-HEAD: updateAddrValid output"),
    CoverPointDef("lq_fast_replay_mode",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2)},
                  description="C-LQ-1 R-LQ-001 S3-LQ-VALID: neither/lqWrite-only/accepted-fastReplay-only"),
))

LQ_REPINFO_COVERAGE = CoverGroupDef("lq_repinfo", (
    CoverPointDef("use_s4_head_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-CAUSE-PRIORITY: useS4HeadReplay side select"),
    CoverPointDef("cause_priority_winner",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3),
                   "4": Bin.values(4), "5": Bin.values(5), "6": Bin.values(6), "8": Bin.values(8),
                   "9": Bin.values(9), "10": Bin.values(10), "11": Bin.values(11),
                   "13": Bin.values(13)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-CAUSE-PRIORITY: priority winner 0>1>2>3>4>5>6>8>9>10>11/none=13"),
    CoverPointDef("cause_conflict", {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-CAUSE-PRIORITY: none/adjacent/cross cause conflict"),
    CoverPointDef("head_cause_5", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-CAUSE-PRIORITY: head cause_5 before ecc injection"),
    CoverPointDef("ecc_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-CAUSE-PRIORITY: eccReplay injects head cause_5/causeOrR"),
    CoverPointDef("concat_cause_6_select", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-REPINFO: concat.valid&cause_6 selects mshr"),
    CoverPointDef("paddr5_selected", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-REPINFO: merged paddr[5] last_beat"),
    CoverPointDef("need_rep", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-REPINFO: rep_info_need_rep output"),
    CoverPointDef("last_beat", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-REPINFO: rep_info_last_beat output"),
    CoverPointDef("rep_from_unalign_head", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-REPINFO: rep_info_rep_from_unalign_head"),
    CoverPointDef("mshr_from_concat", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-REPINFO: rep_info_mshr_id concat select"),
    CoverPointDef("tlb_from_concat", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-REPINFO: rep_info_tlb_id/full concat select"),
    CoverPointDef("cause_7_const", {"zero": Bin.values(0)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-CAUSE-PRIORITY: rep_info_cause_7 structural constant zero"),
    CoverPointDef("cause_12_const", {"zero": Bin.values(0)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-CAUSE-PRIORITY: rep_info_cause_12 structural constant zero"),
    CoverPointDef("data_inv_sq_idx_nonzero", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-REPINFO: data invalid sq idx from head"),
    CoverPointDef("addr_inv_sq_idx_nonzero", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-2 R-LQ-002 S3-LQ-REPINFO: addr invalid sq idx from head"),
))

REPLAY_COVERAGE = CoverGroupDef("replay", (
    CoverPointDef("pipe_in_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REPLAY R-REPLAY-001 S3-REPLAY-ACCEPT: pipeIn valid gate"),
    CoverPointDef("kill", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REPLAY R-REPLAY-001 S3-REPLAY-ACCEPT: kill suppresses fastReplay"),
    CoverPointDef("exception", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REPLAY R-REPLAY-001 S3-REPLAY-ACCEPT: merged exception suppresses fastReplay"),
    CoverPointDef("should_fast_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REPLAY R-REPLAY-001 S3-REPLAY-ACCEPT: shouldFastReplay request"),
    CoverPointDef("rr_bank_conflict_fast_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REPLAY R-REPLAY-001 S3-REPLAY-ACCEPT: rr bank conflict marker"),
    CoverPointDef("rr_grant", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REPLAY R-REPLAY-001 S3-REPLAY-ACCEPT: RR grant input"),
    CoverPointDef("fast_replay_ready", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REPLAY R-REPLAY-001 S3-REPLAY-ACCEPT: consumer ready input"),
    CoverPointDef("ecc_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REPLAY R-REPLAY-001 S3-REPLAY-ACCEPT: eccReplay suppresses fastReplay"),
    CoverPointDef("allow_rr", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REPLAY R-REPLAY-001 S3-REPLAY-ACCEPT: allowRR result"),
    CoverPointDef("fast_replay_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REPLAY R-REPLAY-001 S3-REPLAY-ACCEPT: io_fastReplay_valid output"),
    CoverPointDef("fast_replay_accepted", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REPLAY R-REPLAY-001 S3-REPLAY-ACCEPT: valid & ready accepted"),
    CoverPointDef("lq_write_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REPLAY R-REPLAY-001 S3-REPLAY-ACCEPT: LQ write side effect / exclusion"),
    CoverPointDef("fast_replay_outcome",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2)},
                  description="C-REPLAY R-REPLAY-001 S3-REPLAY-ACCEPT: not_valid/backpressured/accepted"),
))

REVOKE_COVERAGE = CoverGroupDef("revoke", (
    CoverPointDef("s3_exception", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REVOKE R-REVOKE-001 S3-REVOKE-ENCODE: s3Exception input to s3Revoke"),
    CoverPointDef("s3_cause_or_r", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REVOKE R-REVOKE-001 S3-REVOKE-ENCODE: pipeIn.causeOrR input"),
    CoverPointDef("ecc_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REVOKE R-REVOKE-001 S3-REVOKE-ENCODE: eccReplay into causeOrR"),
    CoverPointDef("s3_revoke", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REVOKE R-REVOKE-001 S3-REVOKE-ENCODE: s3Revoke derived"),
    CoverPointDef("concat_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REVOKE R-REVOKE-001 S3-REVOKE-ENCODE: concat valid gating"),
    CoverPointDef("concat_has_exception", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REVOKE R-REVOKE-001 S3-REVOKE-ENCODE: concat hasException input"),
    CoverPointDef("concat_cause_or_r", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REVOKE R-REVOKE-001 S3-REVOKE-ENCODE: concat causeOrR input"),
    CoverPointDef("s4_head_revoke", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REVOKE R-REVOKE-001 S3-REVOKE-ENCODE: s4HeadRevoke derived"),
    CoverPointDef("pipe_in_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REVOKE R-REVOKE-001 S3-REVOKE-ENCODE: pipeIn_valid=0/1 combination boundary"),
    CoverPointDef("revoke_last_cycle", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REVOKE R-REVOKE-001 S3-REVOKE-ENCODE: io_revokeLastCycle output"),
    CoverPointDef("revoke_last_last_cycle", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REVOKE R-REVOKE-001 S3-REVOKE-ENCODE: io_revokeLastLastCycle output"),
    CoverPointDef("revoke_pair",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2)},
                  description="C-REVOKE R-REVOKE-001 S3-REVOKE-ENCODE: neither/last_cycle_only/last_last_only"),
    CoverPointDef("revoke_s3_s4_mode",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3)},
                  description="C-REVOKE R-REVOKE-001 S3-REVOKE-ENCODE: s3Revoke x s4HeadRevoke"),
))

ROLLBACK_COVERAGE = CoverGroupDef("rollback", (
    CoverPointDef("pipe_in_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: pipeIn valid gate"),
    CoverPointDef("rar_nuke_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: rarNukeQueryResp valid"),
    CoverPointDef("rar_nuke_bits", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: rarNukeQueryResp nuke"),
    CoverPointDef("ldld_vio_check_enable", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: csrCtrl ldldVioCheckEnable"),
    CoverPointDef("s3_exception", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: s3Exception masks s3 side only"),
    CoverPointDef("pipe_match_invalid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: pipeIn matchInvalid"),
    CoverPointDef("concat_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: concat valid gating"),
    CoverPointDef("concat_match_invalid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: concat matchInvalid"),
    CoverPointDef("concat_should_rar_violation", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: concat shouldRarViolation"),
    CoverPointDef("cancel_t", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: cancel_T suppresses rollback"),
    CoverPointDef("s3_rar_violation", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: s3RarViolation derived"),
    CoverPointDef("s3_match_invalid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: s3MatchInvalid derived"),
    CoverPointDef("match_invalid_merged", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-LEVEL-PAYLOAD: merged matchInvalid"),
    CoverPointDef("rollback_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: io_rollback_valid output"),
    CoverPointDef("rollback_level", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-LEVEL-PAYLOAD: level=matchInvalid"),
    CoverPointDef("s3_masked_by_exception", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: s3 trigger present with s3Exception"),
    CoverPointDef("concat_active_under_s3_exception", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-ROLLBACK R-ROLLBACK-001 S3-ROLLBACK-TRIGGER: concat trigger not masked by s3Exception"),
))

EXCINFO_COVERAGE = CoverGroupDef("excinfo", (
    CoverPointDef("ldout_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-VALID: ldoutValid gate"),
    CoverPointDef("vec_wen", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-VALID: vecWen excludes ldoutValid"),
    CoverPointDef("cancel_t", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-VALID: cancel_T excludes ldoutValid"),
    CoverPointDef("should_writeback_in", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-VALID: shouldWriteback arm input"),
    CoverPointDef("uncache_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-VALID: uncacheReplay input"),
    CoverPointDef("nc_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-VALID: ncReplay input"),
    CoverPointDef("is_mmio_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-VALID: uncacheReplay&~ncReplay exclusion"),
    CoverPointDef("exception_info_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-VALID: io_exceptionInfo_valid output"),
    CoverPointDef("replay_mode",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-VALID: uncacheReplay x ncReplay"),
    CoverPointDef("concat_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-FIELDS: concat valid selection"),
    CoverPointDef("concat_has_exception", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-FIELDS: concat hasException selection"),
    CoverPointDef("va_need_ext_select_tail", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-FIELDS: vaNeedExt tail select condition"),
    CoverPointDef("va_need_ext", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-FIELDS: io_exceptionInfo_bits_vaNeedExt"),
    CoverPointDef("head_is_hyper", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-FIELDS: head tlbException_isHyper"),
    CoverPointDef("is_hyper_tail_exception_mode",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3)},
                  description=(
                      "C-EXCINFO R-EXCINFO-001 S3-EXCINFO-FIELDS: E=concat_valid&hasException x "
                      "isHyper output (head-only; OBS-13 concat input exports no isHyper)"
                  )),
    CoverPointDef("is_hyper_out", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-FIELDS: isHyper always head output"),
    CoverPointDef("excinfo_valid_class",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2)},
                  description="C-EXCINFO R-EXCINFO-001 S3-EXCINFO-VALID: invalid_ldout/valid_non_mmio/invalid_mmio"),
))

FAULT_COVERAGE = CoverGroupDef("fault", (
    CoverPointDef("cache_error_enable", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: csrCtrl_cacheErrorEnable"),
    CoverPointDef("trouble_maker", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: pipeIn troubleMaker"),
    CoverPointDef("dcache_denied", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: dcacheDenied input"),
    CoverPointDef("dcache_corrupt", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: dcacheCorrupt input"),
    CoverPointDef("dcache_error", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: dcacheError input"),
    CoverPointDef("dcache_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-ECC: dcacheReplay input"),
    CoverPointDef("head_exception_vec_5", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: head exceptionVec_5 input"),
    CoverPointDef("head_exception_vec_19", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: head exceptionVec_19 input"),
    CoverPointDef("concat_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-ECC: concat valid in ecc exception gate"),
    CoverPointDef("concat_has_exception", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-ECC: concat hasException suppresses eccReplay"),
    CoverPointDef("dcache_fault", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: dcacheFault derived"),
    CoverPointDef("s3_exception_vec_5", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: s3ExceptionVec_5 derived"),
    CoverPointDef("s3_exception_vec_19", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: s3ExceptionVec_19 derived"),
    CoverPointDef("s3_exception", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: s3Exception derived"),
    CoverPointDef("ecc_replay", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-ECC: eccReplay derived"),
    CoverPointDef("denied_corrupt_priority",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: none/denied/corrupt/both-denied-wins"),
    CoverPointDef("ecc_case",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-ECC: none/asserted/s3-exception/concat-exception"),
    CoverPointDef("cause_5_out", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-ECC: cause_5 output with ecc injection"),
    CoverPointDef("cause_or_r_out", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-ECC: causeOrR output with ecc injection"),
    CoverPointDef("should_wakeup_s3", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: s3ShouldWakeup gated by fault/ecc"),
    CoverPointDef("should_writeback_s3", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: s3ShouldWriteback gated by fault/ecc"),
    CoverPointDef("lq_write_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-ECC: LQ write suppressed by eccReplay"),
    CoverPointDef("fast_replay_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-ECC: fastReplay suppressed by eccReplay"),
    CoverPointDef("revoke_last_cycle", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-ECC: revoke set by eccReplay"),
    CoverPointDef("pipe_out_exception_vec_5", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: pipeOut exceptionVec_5 corrected"),
    CoverPointDef("pipe_out_exception_vec_19", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT R-FAULT-001 S3-FAULT-DCACHE: pipeOut exceptionVec_19 corrected"),
))

REG_COVERAGE = CoverGroupDef("reg", (
    CoverPointDef("reset_asserted", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REG R-REG-001 S3-REG-VALID: async reset observation"),
    CoverPointDef("pipe_in_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REG R-REG-001 S3-REG-BITS: pipeIn valid update condition"),
    CoverPointDef("kill", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REG R-REG-001 S3-REG-BITS: kill still updates bits"),
    CoverPointDef("cancel_t", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REG R-REG-001 S3-REG-BITS: cancel_T=0/1 bits update and valid"),
    CoverPointDef("pipe_out_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REG R-REG-001 S3-REG-VALID: registered pipeOutValid"),
    CoverPointDef("pipe_out_bits_updated", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REG R-REG-001 S3-REG-BITS: bits updated on this clock edge"),
    CoverPointDef("pipe_out_bits_held", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REG R-REG-001 S3-REG-BITS: idle edge holds previous bits"),
    CoverPointDef("reg_edge_class",
                  {"0": Bin.values(0), "1": Bin.values(1), "2": Bin.values(2), "3": Bin.values(3)},
                  description="C-REG R-REG-001 S3-REG-BITS: idle_hold/capture_valid/capture_kill/capture_cancel"),
    CoverPointDef("reset_pipe_out_valid", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REG R-REG-001 S3-REG-VALID: pipeOutValid during/after reset"),
    CoverPointDef("reset_pipe_out_bits_preserved", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REG R-REG-001 S3-REG-BITS: pipeOutBits not cleared by reset after capture"),
    CoverPointDef("first_capture_boundary", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REG R-REG-001 S3-REG-BITS: before/after first legal pipeIn capture"),
    CoverPointDef("tail_fields_absent_from_pipeout", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REG R-REG-001 S3-REG-BITS: pipeOut carries head fields only"),
    CoverPointDef("s3_corrected_fields_present", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REG R-REG-001 S3-REG-BITS: s3 corrected fields registered in pipeOut"),
))

# Auxiliary capture=False group for open conflicts, deferred gaps and static OBS.
# It is intentionally excluded from the formal functional coverage JSON.
AUX_OPEN_CONFLICT_COVERAGE = CoverGroupDef("open_conflict_observations", (
    CoverPointDef("trigger_conflict_case", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-FAULT S3-FAULT-TRIGGER-CONFLICT: trigger==1 vs RTL s3Exception conflict observed only"),
    CoverPointDef("special_mode_conflict_case", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-SPECIAL S3-SPECIAL-CONFLICT: specialModeEligible vs specialModeRequest conflict observed only"),
    CoverPointDef("illegal_domain_case", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-DOMAIN S3-DOMAIN-ILLEGAL-DOMAIN: prefetch/identity/grant-marker open domain noted only"),
    CoverPointDef("missing_lq_field_case", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-LQ-1 S3-LQ-MISSING-FIELDS: unexported LQ fields gap noted only"),
    CoverPointDef("missing_replay_field_case", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-REPLAY S3-REPLAY-MISSING-FIELDS: unexported fastReplay fields gap noted only"),
    CoverPointDef("static_obs_case", {"0": Bin.values(0), "1": Bin.values(1)},
                  description="C-OBS S3-OBS-STATIC: static OBS-01..OBS-15 record, not dynamic PASS"),
))


GROUP_SPECS = {
    "domain": {
        "definition": DOMAIN_COVERAGE,
        "behavior_group": "G-DOMAIN",
        "requirements": ("R-DOMAIN-001",),
        "checkpoints": ("C-DOMAIN",),
        "scenarios": ("S3-DOMAIN-RESET", "S3-DOMAIN-IFACE"),
        "fields": ("reset_asserted", "idle_cycle", "pipe_in_valid", "pipe_out_valid",
                   "fast_replay_ready", "pipe_out_bits_history_valid", "reset_release_observed"),
        "description": "Async reset, idle hold and valid-only extracted interface observation",
    },
    "kill": {
        "definition": KILL_COVERAGE,
        "behavior_group": "G-KILL",
        "requirements": ("R-KILL-001",),
        "checkpoints": ("C-KILL",),
        "scenarios": ("S3-KILL-PAIR",),
        "fields": ("redirect_valid", "kill", "fast_replay_valid", "pipe_out_valid_next",
                   "same_rob_index", "ring_compare", "is_former_boundary", "writeback_any_valid",
                   "kill_writeback_mode", "kill_suppression_context"),
        "description": "Redirect kill formula and its exact pipeOut/fastReplay suppression scope",
    },
    "cancel": {
        "definition": CANCEL_COVERAGE,
        "behavior_group": "G-CANCEL",
        "requirements": ("R-CANCEL-001",),
        "checkpoints": ("C-CANCEL",),
        "scenarios": ("S3-CANCEL-WRITEBACK", "S3-CANCEL-SIGNAL"),
        "fields": ("unalign_head", "unalign_tail_valid", "cancel_t", "io_cancel",
                   "instr_type0_scalar", "should_wakeup_merged", "pipe_in_valid",
                   "pipe_out_valid_next", "writeback_any_valid", "update_addr_valid",
                   "cancel_head_tail_mode", "cancel_io_condition"),
        "description": "cancel_T writeback suppression and independent io_cancel formula",
    },
    "concat": {
        "definition": CONCAT_COVERAGE,
        "behavior_group": "G-CONCAT",
        "requirements": ("R-CONCAT-001",),
        "checkpoints": ("C-CONCAT",),
        "scenarios": ("S3-CONCAT-FIELDS", "S3-CONCAT-PIPEOUT"),
        "fields": ("concat_valid", "concat_has_exception", "concat_cause_or_r",
                   "concat_condition_mode", "e_tail_select", "use_s4_head_replay",
                   "exception_vec_5", "exception_vec_19", "pipe_out_valid",
                   "pipe_out_tail_differs", "lq_addr_tail_select", "va_need_ext_tail_select"),
        "description": "Separate hasException and causeOrR field-source selection and head-only pipeOut",
    },
    "wb": {
        "definition": WB_COVERAGE,
        "behavior_group": "G-WB",
        "requirements": ("R-WB-001",),
        "checkpoints": ("C-WB",),
        "scenarios": ("S3-WB-ARM", "S3-WB-DEBUGINFO"),
        "fields": ("should_writeback_in", "should_wakeup_in", "vec_wen", "dcache_fault",
                   "ecc_replay", "concat_valid", "head_always_writeback",
                   "writeback_depend_on_tail", "s3_should_writeback", "s3_should_wakeup",
                   "ldout_valid", "vldout_valid", "update_addr_valid", "wb_split_class",
                   "cancel_t", "uncache_replay", "nc_replay", "pmp_mmio",
                   "debug_is_mmio", "debug_is_ncio", "debuginfo_mode"),
        "description": "Writeback arming, ldout/vldout split and debugInfo encoding",
    },
    "rfw": {
        "definition": RFW_COVERAGE,
        "behavior_group": "G-RFW",
        "requirements": ("R-RFW-001",),
        "checkpoints": ("C-RFW",),
        "scenarios": ("S3-RFW-ENABLE", "S3-RFW-PDEST"),
        "fields": ("rf_wen", "fp_wen", "vec_wen", "v0_wen", "should_wakeup_merged",
                   "cancel_t", "should_writeback_in", "ldout_to_int_rf_valid",
                   "ldout_to_fp_rf_valid", "vldout_to_vec_rf_valid",
                   "vldout_to_v0_rf_valid", "vld_s3_wakeup_wen", "pdest_bit7",
                   "pdest_low7_nonzero", "pdest_sample_class", "rfw_gate_mode"),
        "description": "Four RF write enables, wakeup gating and pdest width pass-through",
    },
    "lq_fields": {
        "definition": LQ_FIELDS_COVERAGE,
        "behavior_group": "G-LQ",
        "requirements": ("R-LQ-001",),
        "checkpoints": ("C-LQ-1",),
        "scenarios": ("S3-LQ-VALID", "S3-LQ-ADDR-SELECT", "S3-LQ-UOP-HEAD"),
        "fields": ("pipe_in_valid", "lq_write_valid", "fast_replay_accepted",
                   "fast_replay_ready", "should_fast_replay", "allow_rr", "exception",
                   "ecc_replay", "cancel_t", "concat_valid", "concat_has_exception",
                   "addr_select_tail", "fullva_select_tail", "is_hyper", "head_is_hyper",
                   "is_hyper_tail_exception_mode", "sched_index_tail_select",
                   "handled_by_mshr_concat_select", "isvec", "update_addr_valid",
                   "lq_fast_replay_mode"),
        "description": "LQ write validity and exported LQ field source selection",
    },
    "lq_repinfo": {
        "definition": LQ_REPINFO_COVERAGE,
        "behavior_group": "G-LQ",
        "requirements": ("R-LQ-002",),
        "checkpoints": ("C-LQ-2",),
        "scenarios": ("S3-LQ-CAUSE-PRIORITY", "S3-LQ-REPINFO"),
        "fields": ("use_s4_head_replay", "cause_priority_winner", "cause_conflict",
                   "head_cause_5", "ecc_replay", "concat_cause_6_select",
                   "paddr5_selected", "need_rep", "last_beat", "rep_from_unalign_head",
                   "mshr_from_concat", "tlb_from_concat", "cause_7_const",
                   "cause_12_const", "data_inv_sq_idx_nonzero", "addr_inv_sq_idx_nonzero"),
        "description": "Replay cause one-hot priority and rep_info field selection",
    },
    "replay": {
        "definition": REPLAY_COVERAGE,
        "behavior_group": "G-REPLAY",
        "requirements": ("R-REPLAY-001",),
        "checkpoints": ("C-REPLAY",),
        "scenarios": ("S3-REPLAY-ACCEPT", "S3-REPLAY-PAYLOAD"),
        "fields": ("pipe_in_valid", "kill", "exception", "should_fast_replay",
                   "rr_bank_conflict_fast_replay", "rr_grant", "fast_replay_ready",
                   "ecc_replay", "allow_rr", "fast_replay_valid", "fast_replay_accepted",
                   "lq_write_valid", "fast_replay_outcome"),
        "description": "fastReplay validity, acceptance and LQ-write exclusion",
    },
    "revoke": {
        "definition": REVOKE_COVERAGE,
        "behavior_group": "G-REVOKE",
        "requirements": ("R-REVOKE-001",),
        "checkpoints": ("C-REVOKE",),
        "scenarios": ("S3-REVOKE-ENCODE",),
        "fields": ("s3_exception", "s3_cause_or_r", "ecc_replay", "s3_revoke",
                   "concat_valid", "concat_has_exception", "concat_cause_or_r",
                   "s4_head_revoke", "pipe_in_valid", "revoke_last_cycle",
                   "revoke_last_last_cycle", "revoke_pair", "revoke_s3_s4_mode"),
        "description": "Two-level revoke encoding and mutual exclusion",
    },
    "rollback": {
        "definition": ROLLBACK_COVERAGE,
        "behavior_group": "G-ROLLBACK",
        "requirements": ("R-ROLLBACK-001",),
        "checkpoints": ("C-ROLLBACK",),
        "scenarios": ("S3-ROLLBACK-TRIGGER", "S3-ROLLBACK-LEVEL-PAYLOAD"),
        "fields": ("pipe_in_valid", "rar_nuke_valid", "rar_nuke_bits",
                   "ldld_vio_check_enable", "s3_exception", "pipe_match_invalid",
                   "concat_valid", "concat_match_invalid", "concat_should_rar_violation",
                   "cancel_t", "s3_rar_violation", "s3_match_invalid",
                   "match_invalid_merged", "rollback_valid", "rollback_level",
                   "s3_masked_by_exception", "concat_active_under_s3_exception"),
        "description": "Rollback trigger sources, s3-only exception masking, level and payload",
    },
    "excinfo": {
        "definition": EXCINFO_COVERAGE,
        "behavior_group": "G-EXCINFO",
        "requirements": ("R-EXCINFO-001",),
        "checkpoints": ("C-EXCINFO",),
        "scenarios": ("S3-EXCINFO-VALID", "S3-EXCINFO-FIELDS"),
        "fields": ("ldout_valid", "vec_wen", "cancel_t", "should_writeback_in",
                   "uncache_replay", "nc_replay", "is_mmio_replay",
                   "exception_info_valid", "replay_mode", "concat_valid",
                   "concat_has_exception", "va_need_ext_select_tail", "va_need_ext",
                   "head_is_hyper", "is_hyper_tail_exception_mode", "is_hyper_out",
                   "excinfo_valid_class"),
        "description": "exceptionInfo validity excluding MMIO replay and field source selection",
    },
    "fault": {
        "definition": FAULT_COVERAGE,
        "behavior_group": "G-FAULT",
        "requirements": ("R-FAULT-001",),
        "checkpoints": ("C-FAULT",),
        "scenarios": ("S3-FAULT-DCACHE", "S3-FAULT-ECC"),
        "fields": ("cache_error_enable", "trouble_maker", "dcache_denied",
                   "dcache_corrupt", "dcache_error", "dcache_replay",
                   "head_exception_vec_5", "head_exception_vec_19", "concat_valid",
                   "concat_has_exception", "dcache_fault", "s3_exception_vec_5",
                   "s3_exception_vec_19", "s3_exception", "ecc_replay",
                   "denied_corrupt_priority", "ecc_case", "cause_5_out", "cause_or_r_out",
                   "should_wakeup_s3", "should_writeback_s3", "lq_write_valid",
                   "fast_replay_valid", "revoke_last_cycle",
                   "pipe_out_exception_vec_5", "pipe_out_exception_vec_19"),
        "description": "dcache fault priority, eccReplay gating and injected cause/exception fields",
    },
    "reg": {
        "definition": REG_COVERAGE,
        "behavior_group": "G-REG",
        "requirements": ("R-REG-001",),
        "checkpoints": ("C-REG",),
        "scenarios": ("S3-REG-VALID", "S3-REG-BITS"),
        "fields": ("reset_asserted", "pipe_in_valid", "kill", "cancel_t",
                   "pipe_out_valid", "pipe_out_bits_updated", "pipe_out_bits_held",
                   "reg_edge_class", "reset_pipe_out_valid",
                   "reset_pipe_out_bits_preserved", "first_capture_boundary",
                   "tail_fields_absent_from_pipeout", "s3_corrected_fields_present"),
        "description": "pipeOutValid reset/update and pipeOutBits capture/hold semantics",
    },
}

AUX_FIELDS = ("trigger_conflict_case", "special_mode_conflict_case", "illegal_domain_case",
              "missing_lq_field_case", "missing_replay_field_case", "static_obs_case")

AUX_CHECKPOINTS = ("C-FAULT", "C-SPECIAL", "C-DOMAIN", "C-LQ-1", "C-REPLAY", "C-OBS")
AUX_SCENARIOS = DEFERRED_OR_OUT_OF_DOMAIN_SCENARIOS


def _pick_fields(snapshot: Mapping[str, Any], fields: tuple[str, ...]) -> dict[str, Any]:
    """Select required fields; never default a missing observed field to zero."""
    missing = [name for name in fields if name not in snapshot]
    if missing:
        raise KeyError("coverage snapshot missing required fields: " + ", ".join(missing))
    return {name: snapshot[name] for name in fields}


def _instantiate(definition: CoverGroupDef, name: str, capture: bool | None = None) -> Any:
    """Instantiate a group, optionally isolating it from formal capture."""
    if capture is None:
        return definition.instantiate(name)
    try:
        return definition.instantiate(name, capture=capture)
    except TypeError:
        group = definition.instantiate(name)
        try:
            group.capture = capture
        except Exception:
            pass
        return group


def _sample_group(group: Any, fields: Mapping[str, Any]) -> Any:
    """Sample one group from an already-observed snapshot on the unique path."""
    sampler = getattr(group, "sample", None)
    if sampler is None:
        raise AttributeError("coverage group has no sample() interface")
    try:
        return sampler(**fields)
    except TypeError as kw_error:
        try:
            return sampler(dict(fields))
        except TypeError:
            raise kw_error


class LoadUnitS3Coverage:
    """Formal functional coverage collector for LoadUnitS3.

    The environment monitor builds one immutable snapshot per observed cycle or
    transaction, compares it with the independent model, and then calls the
    matching sample_* method.  One group uses exactly one sampling path.
    """

    def __init__(self, prefix: str = "loadunits3"):
        self.prefix = prefix
        self.groups = {
            key: _instantiate(spec["definition"], f"{prefix}.{key}")
            for key, spec in GROUP_SPECS.items()
        }

    def formal_groups(self) -> list[Any]:
        """Return instantiated formal groups for Execution/coverage registration."""
        return [self.groups[key] for key in GROUP_SPECS]

    def sample(self, key: str, snapshot: Mapping[str, Any]) -> Any:
        if key not in self.groups:
            raise KeyError(f"unknown coverage group: {key}")
        spec = GROUP_SPECS[key]
        values = _pick_fields(snapshot, spec["fields"])
        return _sample_group(self.groups[key], values)

    def sample_domain(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("domain", snapshot)

    def sample_kill(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("kill", snapshot)

    def sample_cancel(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("cancel", snapshot)

    def sample_concat(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("concat", snapshot)

    def sample_wb(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("wb", snapshot)

    def sample_rfw(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("rfw", snapshot)

    def sample_lq_fields(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("lq_fields", snapshot)

    def sample_lq_repinfo(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("lq_repinfo", snapshot)

    def sample_replay(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("replay", snapshot)

    def sample_revoke(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("revoke", snapshot)

    def sample_rollback(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("rollback", snapshot)

    def sample_excinfo(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("excinfo", snapshot)

    def sample_fault(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("fault", snapshot)

    def sample_reg(self, snapshot: Mapping[str, Any]) -> Any:
        return self.sample("reg", snapshot)


class AuxiliaryCoverage:
    """capture=False auxiliary observations for open/conflict/static gaps.

    This group is intentionally isolated from the formal functional coverage
    JSON.  It may be sampled by self-checks and local assertions only.
    """

    def __init__(self, prefix: str = "loadunits3.aux"):
        self.group = _instantiate(AUX_OPEN_CONFLICT_COVERAGE, prefix, capture=False)

    def sample(self, snapshot: Mapping[str, Any]) -> Any:
        values = _pick_fields(snapshot, AUX_FIELDS)
        return _sample_group(self.group, values)

    def report(self) -> Any:
        reporter = getattr(self.group, "report", None)
        if reporter is None:
            raise AttributeError("auxiliary coverage group has no report() interface")
        return reporter()


def validate_traceability() -> list[str]:
    """Pure-Python consistency check for group/checkpoint/scenario mappings.

    Passing this check only proves the bookkeeping is consistent; it is not
    simulation evidence and never establishes a functional PASS.
    """
    issues: list[str] = []
    mapped_checkpoints: set[str] = set()
    mapped_scenarios: set[str] = set()
    for key, spec in GROUP_SPECS.items():
        fields = spec["fields"]
        if len(fields) != len(set(fields)):
            issues.append(f"group {key} has duplicate field names")
        if not fields:
            issues.append(f"group {key} has no sampled fields")
        mapped_checkpoints.update(spec["checkpoints"])
        mapped_scenarios.update(spec["scenarios"])
    for checkpoint in ACTIVE_CHECKPOINTS:
        if checkpoint not in mapped_checkpoints:
            issues.append(f"active checkpoint {checkpoint} not mapped to a formal group")
    for scenario in ACTIVE_SCENARIOS:
        if scenario not in mapped_scenarios:
            issues.append(f"active scenario {scenario} not mapped to a formal group")
    for checkpoint in OPEN_OR_STATIC_CHECKPOINTS:
        if checkpoint not in AUX_CHECKPOINTS:
            issues.append(f"open/static checkpoint {checkpoint} not assigned to auxiliary group")
    for scenario in DEFERRED_OR_OUT_OF_DOMAIN_SCENARIOS:
        if scenario not in AUX_SCENARIOS:
            issues.append(f"deferred/out-of-domain scenario {scenario} not assigned to auxiliary group")
    return issues


__all__ = [
    "LoadUnitS3Coverage",
    "AuxiliaryCoverage",
    "GROUP_SPECS",
    "AUX_OPEN_CONFLICT_COVERAGE",
    "ACTIVE_CHECKPOINTS",
    "OPEN_OR_STATIC_CHECKPOINTS",
    "ACTIVE_SCENARIOS",
    "DEFERRED_OR_OUT_OF_DOMAIN_SCENARIOS",
    "validate_traceability",
]
