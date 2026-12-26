"""Functional coverage model for the ExceptionInfoGen ToffeeUT project.

Formal functional coverage is organized by the design specification's
5 behavior groups (FG-*), 10 requirements/function points (EI-* / FC) and
10 checkpoints (CK-*):

  FG-IN     : EI-IN-ADMIT (CK-ADMIT), EI-FLUSH (CK-FLUSH)
  FG-SELECT : EI-SEL-OLDEST (CK-SEL-OLDEST), EI-SEL-TIE (CK-SEL-TIE)
  FG-HIST   : EI-HIST-UPDATE (CK-HIST-UPDATE), EI-RESET (CK-RESET)
  FG-OUT    : EI-VA-EXT (CK-VA-EXT), EI-OUT-PASS (CK-OUT-PASS)
  FG-OBS    : EI-OBS-VALID (CK-OBS-VALID), EI-OBS-PORT (CK-OBS-PORT)

Every coverage point/cross description begins with the checkpoint tag
[CK-...] and states its counting source. Definitions use the task default
100% goal; diagnostics for open/illegal distributions use weight=0 and do
not contribute coverage credit.

Sampling entry (declared here, wired in the environment/test stage):
Each group is instantiated once via instantiate_formal_groups() and sampled
manually in the unique Monitor/Scoreboard consumer path after a real DUT
snapshot and independent comparison. sample_group() forwards one complete
transaction/event snapshot and rejects missing fields instead of silently
skipping. Formal functional coverage counts come from the same run's
functional coverage JSON; no sampling or hit is fabricated at import time.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

DEFAULT_COVERAGE_GOAL = 100.0

# ---------------------------------------------------------------------------
# FG-IN / EI-IN-ADMIT / CK-ADMIT
# Observed: io_req_0..7_* input pins on posedge clock and
# io_exceptionInfo_{vaddr,gpaddr,isForVSnonLeafPTE} after T3.
# ---------------------------------------------------------------------------
FG_IN_EI_IN_ADMIT = CoverGroupDef(
    "FG-IN_EI-IN-ADMIT",
    (
        CoverPointDef(
            "req_port",
            {
                "req_0": Bin.values("req_0"),
                "req_1": Bin.values("req_1"),
                "req_2": Bin.values("req_2"),
                "req_3": Bin.values("req_3"),
                "req_4": Bin.values("req_4"),
                "req_5": Bin.values("req_5"),
                "req_6": Bin.values("req_6"),
                "req_7": Bin.values("req_7"),
            },
            description="[CK-ADMIT] Observed request port identity at the DUT input "
            "(io_req_i_valid/exceptionVec), sampled on the rising edge for every "
            "admission check event. Count source: actual stimulus.",
        ),
        CoverPointDef(
            "req_state",
            {
                "invalid": Bin.values("invalid"),
                "valid_no_exception": Bin.values("valid_no_exception"),
                "valid_with_exception": Bin.values("valid_with_exception"),
            },
            description="[CK-ADMIT] Per-port admission state: valid=0, valid=1 with "
            "exported exceptionVec OR=0, or valid=1 with exported exceptionVec OR=1 "
            "(io_req_i_valid/io_req_i_bits_exceptionVec_*). Count source: actual "
            "stimulus sampled on the rising edge.",
        ),
        CoverPointDef(
            "port_exc_vector_pattern",
            {
                "p0126_all0": Bin.values("p0126_all0"),
                "p0126_bit23": Bin.values("p0126_bit23"),
                "p0126_bit21": Bin.values("p0126_bit21"),
                "p0126_bit19": Bin.values("p0126_bit19"),
                "p0126_bit15": Bin.values("p0126_bit15"),
                "p0126_bit13": Bin.values("p0126_bit13"),
                "p0126_bit7": Bin.values("p0126_bit7"),
                "p0126_bit6": Bin.values("p0126_bit6"),
                "p0126_bit5": Bin.values("p0126_bit5"),
                "p0126_bit4": Bin.values("p0126_bit4"),
                "p0126_bit3": Bin.values("p0126_bit3"),
                "p0126_multi": Bin.values("p0126_multi"),
                "p34_all0": Bin.values("p34_all0"),
                "p34_bit23": Bin.values("p34_bit23"),
                "p34_bit19": Bin.values("p34_bit19"),
                "p34_bit15": Bin.values("p34_bit15"),
                "p34_bit7": Bin.values("p34_bit7"),
                "p34_bit6": Bin.values("p34_bit6"),
                "p34_bit3": Bin.values("p34_bit3"),
                "p34_multi": Bin.values("p34_multi"),
                "p5_all0": Bin.values("p5_all0"),
                "p5_bit19": Bin.values("p5_bit19"),
                "p5_bit7": Bin.values("p5_bit7"),
                "p5_multi": Bin.values("p5_multi"),
                "p7_all0": Bin.values("p7_all0"),
                "p7_bit23": Bin.values("p7_bit23"),
                "p7_bit21": Bin.values("p7_bit21"),
                "p7_bit19": Bin.values("p7_bit19"),
                "p7_bit15": Bin.values("p7_bit15"),
                "p7_bit13": Bin.values("p7_bit13"),
                "p7_bit7": Bin.values("p7_bit7"),
                "p7_bit6": Bin.values("p7_bit6"),
                "p7_bit5": Bin.values("p7_bit5"),
                "p7_bit4": Bin.values("p7_bit4"),
                "p7_bit3": Bin.values("p7_bit3"),
                "p7_multi": Bin.values("p7_multi"),
            },
            description="[CK-ADMIT] Exported exceptionVec pattern per port class: "
            "req_0/1/2/6 ({23,21,19,15,13,7,6,5,4,3}), req_3/4 "
            "({23,19,15,7,6,3}), req_5 ({19,7}) and req_7 "
            "({23,21,19,15,13,7,6,5,4,3}); all-zero, each exported single bit and "
            "representative multi-bit combinations. Count source: actual stimulus "
            "captured from io_req_i_bits_exceptionVec_* on the rising edge. "
            "Matrix: M-ADMIT-OR-SINGLE-MULTI, M-ADMIT-PORT-BITS-0126, "
            "M-ADMIT-PORT-BITS-34, M-ADMIT-PORT-BITS-5, M-ADMIT-PORT-BITS-7.",
        ),
        CoverPointDef(
            "active_req_count",
            {
                "zero": Bin.values("zero"),
                "one": Bin.values("one"),
                "two_to_four": Bin.values("two_to_four"),
                "five_to_eight": Bin.values("five_to_eight"),
            },
            description="[CK-ADMIT] Number of ports driven valid with a non-zero "
            "exported exceptionVec in one sampled cycle (io_req_i_valid and "
            "exceptionVec OR). Count source: actual stimulus.",
        ),
        CoverPointDef(
            "admit_checks",
            {
                "m_admit_valid_accept": Bin.values("m_admit_valid_accept"),
                "m_admit_invalid_reject": Bin.values("m_admit_invalid_reject"),
                "m_admit_or_single_multi": Bin.values("m_admit_or_single_multi"),
                "m_admit_port_bits_0126": Bin.values("m_admit_port_bits_0126"),
                "m_admit_port_bits_34": Bin.values("m_admit_port_bits_34"),
                "m_admit_port_bits_5": Bin.values("m_admit_port_bits_5"),
                "m_admit_port_bits_7": Bin.values("m_admit_port_bits_7"),
                "m_admit_payload_pass": Bin.values("m_admit_payload_pass"),
                "m_admit_payload_ext": Bin.values("m_admit_payload_ext"),
                "m_admit_latency_fixed": Bin.values("m_admit_latency_fixed"),
                "m_admit_no_side_effect": Bin.values("m_admit_no_side_effect"),
                "m_admit_concurrent_admit": Bin.values("m_admit_concurrent_admit"),
                "m_admit_concurrent_only_oldest": Bin.values("m_admit_concurrent_only_oldest"),
                "m_admit_latency_concurrent": Bin.values("m_admit_latency_concurrent"),
            },
            description="[CK-ADMIT] One bin per planned behavior_matrix cell in "
            "S-ADMIT-PORT-BASICS/S-ADMIT-PAYLOAD/S-ADMIT-CONCURRENT (M-ADMIT-VALID-ACCEPT, "
            "M-ADMIT-INVALID-REJECT, M-ADMIT-OR-SINGLE-MULTI, M-ADMIT-PORT-BITS-0126, "
            "M-ADMIT-PORT-BITS-34, M-ADMIT-PORT-BITS-5, M-ADMIT-PORT-BITS-7, "
            "M-ADMIT-PAYLOAD-PASS, M-ADMIT-PAYLOAD-EXT, M-ADMIT-LATENCY-FIXED, "
            "M-ADMIT-NO-SIDE-EFFECT, M-ADMIT-CONCURRENT-ADMIT, "
            "M-ADMIT-CONCURRENT-ONLY-OLDEST, M-ADMIT-LATENCY-CONCURRENT). Count "
            "source: actual ut_check comparison event against ORA-ADMIT at T3 or "
            "the rejection window; a bin hits only when the named matrix cell was "
            "actually compared.",
        ),
    ),
    crosses=(
        CrossDef(
            "port_x_state",
            ("req_port", "req_state"),
            description="[CK-ADMIT] Cross of request port identity and admission "
            "state; covers valid/invalid and exceptionVec OR=0/1 for each of the "
            "8 ports (io_req_0..7_valid with exceptionVec). Count source: actual "
            "stimulus sampled on the rising edge. Matrix: M-ADMIT-VALID-ACCEPT, "
            "M-ADMIT-INVALID-REJECT; scenario S-ADMIT-PORT-BASICS.",
        ),
    ),
    goal=DEFAULT_COVERAGE_GOAL,
    description="Behavior group FG-IN, requirement EI-IN-ADMIT (FC), checkpoint "
    "CK-ADMIT. Observes io_req_0..7_valid, io_req_i_bits_exceptionVec_* and "
    "payload pins on the rising edge plus io_exceptionInfo_{vaddr,gpaddr,"
    "isForVSnonLeafPTE} after the fixed 3-stage pipeline; ORA-ADMIT; basis "
    "inferred (no independent behavior contract supplied).",
)

# ---------------------------------------------------------------------------
# FG-IN / EI-FLUSH / CK-FLUSH
# Observed: io_redirect_{valid,bits_level,bits_robIdx_*} vs request/current
# robIdx on input pins and output pin changes after each rising edge.
# ---------------------------------------------------------------------------
FG_IN_EI_FLUSH = CoverGroupDef(
    "FG-IN_EI-FLUSH",
    (
        CoverPointDef(
            "redirect_mode",
            {
                "redirect_off": Bin.values("redirect_off"),
                "redirect_on_level0": Bin.values("redirect_on_level0"),
                "redirect_on_level1": Bin.values("redirect_on_level1"),
            },
            description="[CK-FLUSH] Observed redirect control mode: "
            "io_redirect_valid=0, or valid=1 with io_redirect_bits_level=0/1. "
            "Count source: actual stimulus.",
        ),
        CoverPointDef(
            "flush_relation",
            {
                "valid0_bypass": Bin.values("valid0_bypass"),
                "level1_same_instance_same_former_hit": Bin.values("level1_same_instance_same_former_hit"),
                "level0_same_instance_same_former_miss": Bin.values("level0_same_instance_same_former_miss"),
                "same_slot_former_0to1_hit": Bin.values("same_slot_former_0to1_hit"),
                "same_slot_former_1to0_miss": Bin.values("same_slot_former_1to0_miss"),
                "age_same_flag_value_gt_hit": Bin.values("age_same_flag_value_gt_hit"),
                "age_same_flag_value_lt_miss": Bin.values("age_same_flag_value_lt_miss"),
                "age_flag_flip_boundary_hit": Bin.values("age_flag_flip_boundary_hit"),
                "age_flag_flip_boundary_miss": Bin.values("age_flag_flip_boundary_miss"),
            },
            description="[CK-FLUSH] Candidate/current versus io_redirect "
            "needFlush relation classified by the independent ORA-FLUSH model from "
            "io_redirect_{valid,bits_level,bits_robIdx_flag,value,isFormer} and "
            "candidate/current robIdx: valid=0 bypass, level same-slot same-isFormer "
            "hit/miss, same-slot 0->1 hit / 1->0 miss, same-flag age hit/miss and "
            "flag-flip wrap boundary hit/miss. Count source: actual stimulus "
            "classifier at the applicable rising-edge/selection cycle (no DUT "
            "internal state read). Matrix: M-FLUSH-VALID-OFF, "
            "M-FLUSH-LEVEL-SAME-FORMER, M-FLUSH-AGE-RELATION, "
            "M-FLUSH-ISFORMER-TRANSITION, M-FLUSH-WRAP-FLAG, M-FLUSH-WRAP-EQUAL.",
        ),
        CoverPointDef(
            "flush_stage",
            {
                "s0_hit": Bin.values("s0_hit"),
                "s0_miss": Bin.values("s0_miss"),
                "s1_hit": Bin.values("s1_hit"),
                "s1_miss": Bin.values("s1_miss"),
                "s2_hit": Bin.values("s2_hit"),
                "s2_miss": Bin.values("s2_miss"),
                "current_hit_no_out": Bin.values("current_hit_no_out"),
                "current_hit_with_out": Bin.values("current_hit_with_out"),
            },
            description="[CK-FLUSH] Pipeline stage where redirect filtering was "
            "exercised and whether it hit: s0/s1/s2 hit and miss by current-cycle "
            "io_redirect, plus current hit with outValid=0 and outValid=1; judged "
            "by ORA-FLUSH/ORA-HIST and output changes. Count source: actual "
            "comparison event in the four-stage flush checks.",
        ),
        CoverPointDef(
            "flush_checks",
            {
                "m_flush_valid_off": Bin.values("m_flush_valid_off"),
                "m_flush_level_same_former": Bin.values("m_flush_level_same_former"),
                "m_flush_age_relation": Bin.values("m_flush_age_relation"),
                "m_flush_isformer_transition": Bin.values("m_flush_isformer_transition"),
                "m_flush_s0": Bin.values("m_flush_s0"),
                "m_flush_s1": Bin.values("m_flush_s1"),
                "m_flush_s2": Bin.values("m_flush_s2"),
                "m_flush_current_hold_noout": Bin.values("m_flush_current_hold_noout"),
                "m_flush_current_with_out": Bin.values("m_flush_current_with_out"),
                "m_flush_wrap_flag": Bin.values("m_flush_wrap_flag"),
                "m_flush_wrap_equal": Bin.values("m_flush_wrap_equal"),
            },
            description="[CK-FLUSH] One bin per planned behavior_matrix cell in "
            "S-FLUSH-RELATION/S-FLUSH-STAGES/S-FLUSH-WRAP (M-FLUSH-VALID-OFF, "
            "M-FLUSH-LEVEL-SAME-FORMER, M-FLUSH-AGE-RELATION, "
            "M-FLUSH-ISFORMER-TRANSITION, M-FLUSH-S0, M-FLUSH-S1, M-FLUSH-S2, "
            "M-FLUSH-CURRENT-HOLD-NOOUT, M-FLUSH-CURRENT-WITH-OUT, "
            "M-FLUSH-WRAP-FLAG, M-FLUSH-WRAP-EQUAL). Count source: actual "
            "ut_check comparison event against ORA-FLUSH/ORA-HIST.",
        ),
    ),
    goal=DEFAULT_COVERAGE_GOAL,
    description="Behavior group FG-IN, requirement EI-FLUSH (FC), checkpoint "
    "CK-FLUSH. Observes io_redirect_{valid,bits_level,bits_robIdx_flag,value,"
    "isFormer}, request robIdx input pins and io_exceptionInfo_* hold/update "
    "after rising edges; internal currentValid only as waveform diagnosis, not "
    "formal credit; ORA-FLUSH/ORA-HIST; basis inferred/open.",
)

# ---------------------------------------------------------------------------
# FG-SELECT / EI-SEL-OLDEST / CK-SEL-OLDEST
# Observed: io_req_0..7 robIdx/payload pins on the rising edge and
# io_exceptionInfo_{vaddr,gpaddr,isForVSnonLeafPTE} after T3.
# ---------------------------------------------------------------------------
FG_SELECT_EI_SEL_OLDEST = CoverGroupDef(
    "FG-SELECT_EI-SEL-OLDEST",
    (
        CoverPointDef(
            "select_scope",
            {
                "group0_internal": Bin.values("group0_internal"),
                "group1_internal": Bin.values("group1_internal"),
                "cross_group0_wins": Bin.values("cross_group0_wins"),
                "cross_group1_wins": Bin.values("cross_group1_wins"),
                "only_group0": Bin.values("only_group0"),
                "only_group1": Bin.values("only_group1"),
            },
            description="[CK-SEL-OLDEST] Selection scope and winning group judged "
            "by the independent ORA-OLDEST model from io_req_0..7 valid/robIdx "
            "inputs: group 0 internal (req_0..3), group 1 internal (req_4..7), "
            "cross-group winner group 0 or group 1, or only one group valid. "
            "Count source: actual stimulus/expected model at T1 plus T3 output "
            "comparison. Matrix: M-SEL-GROUP0, M-SEL-GROUP1, M-SEL-CROSS-G0WIN, "
            "M-SEL-CROSS-G1WIN, M-SEL-ONE-GROUP.",
        ),
        CoverPointDef(
            "select_noise_filter",
            {
                "invalid_port_present_winner_valid": Bin.values("invalid_port_present_winner_valid"),
                "no_exception_port_present_winner_valid": Bin.values("no_exception_port_present_winner_valid"),
            },
            description="[CK-SEL-OLDEST] Winner came from a valid candidate while "
            "at least one other same-cycle port was valid=0 or had exceptionVec "
            "OR=0; checked by ORA-OLDEST and T3 output comparison. Count source: "
            "actual stimulus/expected model + comparison event. Matrix: "
            "M-SEL-INVALID-IGNORE.",
        ),
        CoverPointDef(
            "age_boundary_pair",
            {
                "same_flag_0_255": Bin.values("same_flag_0_255"),
                "same_flag_1_254": Bin.values("same_flag_1_254"),
                "flag_diff_254_1": Bin.values("flag_diff_254_1"),
                "flag_diff_1_254": Bin.values("flag_diff_1_254"),
                "flag_diff_0_255": Bin.values("flag_diff_0_255"),
                "flag_diff_255_0": Bin.values("flag_diff_255_0"),
                "same_fv_isformer_1_0": Bin.values("same_fv_isformer_1_0"),
                "same_fv_isformer_0_1": Bin.values("same_fv_isformer_0_1"),
            },
            description="[CK-SEL-OLDEST] Observable robIdx boundary pair present "
            "in the same-cycle candidate set (io_req_i_bits_robIdx_{flag,value,"
            "isFormer}): flag 0/1 x value 0/1/254/255 pairs and same flag/value "
            "differing isFormer pairs that distinguish cyclic comparison from "
            "naive unsigned comparison. Count source: actual stimulus captured at "
            "T1. Matrix: M-SEL-AGE-WRAP-VALUE, M-SEL-AGE-FLAG-DIFF, "
            "M-SEL-AGE-ISFORMER; scenario S-SEL-AGE-BOUNDARY.",
        ),
        CoverPointDef(
            "select_checks",
            {
                "m_sel_group0": Bin.values("m_sel_group0"),
                "m_sel_group1": Bin.values("m_sel_group1"),
                "m_sel_invalid_ignore": Bin.values("m_sel_invalid_ignore"),
                "m_sel_cross_g0win": Bin.values("m_sel_cross_g0win"),
                "m_sel_cross_g1win": Bin.values("m_sel_cross_g1win"),
                "m_sel_one_group": Bin.values("m_sel_one_group"),
                "m_sel_payload_integrity": Bin.values("m_sel_payload_integrity"),
                "m_sel_age_wrap_value": Bin.values("m_sel_age_wrap_value"),
                "m_sel_age_flag_diff": Bin.values("m_sel_age_flag_diff"),
                "m_sel_age_isformer": Bin.values("m_sel_age_isformer"),
            },
            description="[CK-SEL-OLDEST] One bin per planned behavior_matrix cell in "
            "S-SEL-GROUP/S-SEL-CROSS/S-SEL-AGE-BOUNDARY (M-SEL-GROUP0, "
            "M-SEL-GROUP1, M-SEL-INVALID-IGNORE, M-SEL-CROSS-G0WIN, "
            "M-SEL-CROSS-G1WIN, M-SEL-ONE-GROUP, M-SEL-PAYLOAD-INTEGRITY, "
            "M-SEL-AGE-WRAP-VALUE, M-SEL-AGE-FLAG-DIFF, M-SEL-AGE-ISFORMER). "
            "Count source: actual ut_check comparison event against ORA-OLDEST "
            "using the T3 output snapshot.",
        ),
    ),
    goal=DEFAULT_COVERAGE_GOAL,
    description="Behavior group FG-SELECT, requirement EI-SEL-OLDEST (FC), "
    "checkpoint CK-SEL-OLDEST. Observes io_req_0..7_valid, robIdx_{flag,value,"
    "isFormer}, exceptionVec and payload pins on the rising edge and "
    "io_exceptionInfo_{vaddr,gpaddr,isForVSnonLeafPTE} after T3; ORA-OLDEST; "
    "basis inferred.",
)

# ---------------------------------------------------------------------------
# FG-SELECT / EI-SEL-TIE / CK-SEL-TIE
# Observed: two same-cycle io_req_i pins with identical robIdx and isFormer,
# distinguishable payload, and T3 output field integrity.
# ---------------------------------------------------------------------------
FG_SELECT_EI_SEL_TIE = CoverGroupDef(
    "FG-SELECT_EI-SEL-TIE",
    (
        CoverPointDef(
            "tie_scope",
            {
                "same_group_tie": Bin.values("same_group_tie"),
                "cross_group_tie": Bin.values("cross_group_tie"),
            },
            description="[CK-SEL-TIE] Two valid same-cycle candidates with identical "
            "robIdx(flag,value,isFormer) and distinguishable payload: within one "
            "group (req_0..3 or req_4..7) or across groups. Count source: actual "
            "stimulus sampled at T1. Scenario S-TIE-SAME-GROUP/S-TIE-CROSS-GROUP.",
        ),
        CoverPointDef(
            "tie_repeat",
            {
                "same_group_repeat_stable": Bin.values("same_group_repeat_stable"),
                "cross_group_repeat_stable": Bin.values("cross_group_repeat_stable"),
            },
            description="[CK-SEL-TIE] Repeated identical tie stimulus produced the "
            "same observable output choice (payload integrity and repeat "
            "stability invariant ORA-TIE). Count source: actual ut_check "
            "comparison event. Matrix: M-TIE-GROUP-PAYLOAD, M-TIE-CROSS-PAYLOAD "
            "repeat-stability obligations.",
        ),
        CoverPointDef(
            "tie_checks",
            {
                "m_tie_group_payload": Bin.values("m_tie_group_payload"),
                "m_tie_cross_payload": Bin.values("m_tie_cross_payload"),
            },
            description="[CK-SEL-TIE] One bin per planned behavior_matrix cell in "
            "S-TIE-SAME-GROUP/S-TIE-CROSS-GROUP (M-TIE-GROUP-PAYLOAD, "
            "M-TIE-CROSS-PAYLOAD). Count source: actual ut_check comparison "
            "event checking that vaddr/gpaddr/isForVSnonLeafPTE come from one "
            "candidate without mixing.",
        ),
        CoverPointDef(
            "tie_order_diag",
            {
                "same_group_high_port_selected": Bin.values("same_group_high_port_selected"),
                "same_group_low_port_selected": Bin.values("same_group_low_port_selected"),
                "cross_group_high_group_selected": Bin.values("cross_group_high_group_selected"),
                "cross_group_low_group_selected": Bin.values("cross_group_low_group_selected"),
            },
            weight=0,
            description="[CK-SEL-TIE] weight=0 diagnostic only: records which "
            "port/group a tie selected to retain the open tie-break distribution "
            "(M-TIE-GROUP-ORDER-OPEN, M-TIE-CROSS-ORDER-OPEN, M-TIE-UOPIDX-OPEN). "
            "No independent tie-break contract or uopIdx port exists; these bins "
            "are not required to hit and do not provide formal hit credit.",
        ),
    ),
    goal=DEFAULT_COVERAGE_GOAL,
    description="Behavior group FG-SELECT, requirement EI-SEL-TIE (FC), checkpoint "
    "CK-SEL-TIE. Observes same-cycle io_req_i valid/robIdx/payload input pins "
    "and io_exceptionInfo_{vaddr,gpaddr,isForVSnonLeafPTE} at T3; ORA-TIE "
    "(payload integrity and repeat stability only); tie order and uopIdx remain "
    "open gaps (weight=0 diagnostic).",
)

# ---------------------------------------------------------------------------
# FG-HIST / EI-HIST-UPDATE / CK-HIST-UPDATE
# Observed: io_exceptionInfo_{vaddr,gpaddr,isForVSnonLeafPTE} before/after
# rising edges together with io_req/io_redirect input history; currentValid
# is not exported and is only tracked by the independent model.
# ---------------------------------------------------------------------------
FG_HIST_EI_HIST_UPDATE = CoverGroupDef(
    "FG-HIST_EI-HIST-UPDATE",
    (
        CoverPointDef(
            "hist_event",
            {
                "first_load": Bin.values("first_load"),
                "replace_older": Bin.values("replace_older"),
                "hold_idle": Bin.values("hold_idle"),
                "hold_newer": Bin.values("hold_newer"),
                "hold_same_identity": Bin.values("hold_same_identity"),
                "clear_hit_no_out": Bin.values("clear_hit_no_out"),
                "hit_with_out_replace": Bin.values("hit_with_out_replace"),
                "hit_with_out_hold": Bin.values("hit_with_out_hold"),
                "load_after_clear_no_out": Bin.values("load_after_clear_no_out"),
            },
            description="[CK-HIST-UPDATE] History transition class predicted by "
            "ORA-HIST from currentExcp/currentValid model and input history: "
            "first load, replace with older candidate, idle hold, hold newer, "
            "hold same identity, clear on redirect hit without outValid, hit with "
            "outValid replace/hold, and load after clear without outValid. Count "
            "source: actual comparison event comparing output after the rising "
            "edge with ORA-HIST (no DUT internal state read). Matrix: "
            "M-HIST-FIRST-LOAD, M-HIST-REPLACE-OLDER, M-HIST-HOLD-NEWER, "
            "M-HIST-IDLE-HOLD, M-HIST-REPLACE-PAYLOAD, M-HIST-CLEAR-THEN-NOOUT-LOAD, "
            "M-HIST-CLEAR-HIT-NOOUT, M-HIST-HIT-WITH-OUT.",
        ),
        CoverPointDef(
            "hist_checks",
            {
                "m_hist_first_load": Bin.values("m_hist_first_load"),
                "m_hist_replace_older": Bin.values("m_hist_replace_older"),
                "m_hist_hold_newer": Bin.values("m_hist_hold_newer"),
                "m_hist_idle_hold": Bin.values("m_hist_idle_hold"),
                "m_hist_replace_payload": Bin.values("m_hist_replace_payload"),
                "m_hist_clear_then_noout_load": Bin.values("m_hist_clear_then_noout_load"),
                "m_hist_clear_hit_noout": Bin.values("m_hist_clear_hit_noout"),
                "m_hist_hit_with_out": Bin.values("m_hist_hit_with_out"),
            },
            description="[CK-HIST-UPDATE] One bin per planned behavior_matrix cell "
            "in S-HIST-REPLACE-HOLD/S-HIST-CLEAR-LOAD/S-HIST-REDIRECT-CONFLICT "
            "(M-HIST-FIRST-LOAD, M-HIST-REPLACE-OLDER, M-HIST-HOLD-NEWER, "
            "M-HIST-IDLE-HOLD, M-HIST-REPLACE-PAYLOAD, "
            "M-HIST-CLEAR-THEN-NOOUT-LOAD, M-HIST-CLEAR-HIT-NOOUT, "
            "M-HIST-HIT-WITH-OUT). Count source: actual ut_check comparison event "
            "against ORA-HIST after the update rising edge.",
        ),
    ),
    goal=DEFAULT_COVERAGE_GOAL,
    description="Behavior group FG-HIST, requirement EI-HIST-UPDATE (FC), "
    "checkpoint CK-HIST-UPDATE. Observes io_req/io_redirect input history and "
    "io_exceptionInfo_{vaddr,gpaddr,isForVSnonLeafPTE} after each rising edge; "
    "currentValid/robIdx/uopIdx are not exported (gap, no formal credit); "
    "ORA-HIST; basis inferred.",
)

# ---------------------------------------------------------------------------
# FG-HIST / EI-RESET / CK-RESET
# Observed: io_exceptionInfo_{vaddr,gpaddr,isForVSnonLeafPTE} around reset
# assertion/release and after the first legal candidate following release.
# ---------------------------------------------------------------------------
FG_HIST_EI_RESET = CoverGroupDef(
    "FG-HIST_EI-RESET",
    (
        CoverPointDef(
            "reset_stimulus",
            {
                "reset_with_known_history": Bin.values("reset_with_known_history"),
                "reset_held_across_edge": Bin.values("reset_held_across_edge"),
                "reset_released_idle": Bin.values("reset_released_idle"),
                "first_candidate_after_reset": Bin.values("first_candidate_after_reset"),
                "async_reset_between_edges": Bin.values("async_reset_between_edges"),
                "no_reset_control_later_candidate": Bin.values("no_reset_control_later_candidate"),
            },
            description="[CK-RESET] Reset scenario stimulus observed on reset and "
            "input pins: reset asserted over known history, reset held across a "
            "clock edge, idle cycles after release, first legal candidate after "
            "reset, asynchronous reset between clock edges, and the no-reset "
            "control later-candidate sequence. Count source: actual stimulus on "
            "reset/clock/io_req_* pins. Scenarios S-RESET-PULSE, S-RESET-ASYNC; "
            "matrix M-RESET-FIRST-CANDIDATE, M-RESET-ASYNC-CONTROL.",
        ),
        CoverPointDef(
            "reset_control",
            {
                "no_reset_control_holds_old": Bin.values("no_reset_control_holds_old"),
            },
            description="[CK-RESET] No-reset control sequence keeps the older "
            "currentExcp when a later candidate arrives (ORA-HIST baseline for "
            "M-RESET-ASYNC-CONTROL). Count source: actual ut_check comparison "
            "event on the control sequence.",
        ),
        CoverPointDef(
            "reset_checks",
            {
                "m_reset_first_candidate": Bin.values("m_reset_first_candidate"),
                "m_reset_async_control": Bin.values("m_reset_async_control"),
            },
            description="[CK-RESET] One bin per planned behavior_matrix cell in "
            "S-RESET-PULSE/S-RESET-ASYNC (M-RESET-FIRST-CANDIDATE, "
            "M-RESET-ASYNC-CONTROL). Count source: actual ut_check comparison "
            "event against ORA-RESET + ORA-ADMIT/ORA-HIST; reset-period and "
            "pre-first-candidate output is recorded only, not a fixed expected.",
        ),
    ),
    goal=DEFAULT_COVERAGE_GOAL,
    description="Behavior group FG-HIST, requirement EI-RESET (FC), checkpoint "
    "CK-RESET. Observes reset, clock, io_req_* and io_exceptionInfo_{vaddr,"
    "gpaddr,isForVSnonLeafPTE} around asynchronous reset and the following "
    "first legal candidate; currentValid is not exported and reset-period "
    "uninitialised output has no fixed oracle (gap); ORA-RESET; basis open.",
)

# ---------------------------------------------------------------------------
# FG-OUT / EI-VA-EXT / CK-VA-EXT
# Observed: io_exceptionInfo_vaddr[63:0] combinationally from
# currentExcp.vaddr/vaNeedExt/isHyper (loaded from inputs) and
# io_fromCsr_{satp_mode,vsatp_mode,hgatp_mode,priv_virt,priv_dmode}.
# ---------------------------------------------------------------------------
FG_OUT_EI_VA_EXT = CoverGroupDef(
    "FG-OUT_EI-VA-EXT",
    (
        CoverPointDef(
            "va_mode_outcome",
            {
                "direct_pass": Bin.values("direct_pass"),
                "bare_zero_ext": Bin.values("bare_zero_ext"),
                "sv39_sign_ext": Bin.values("sv39_sign_ext"),
                "sv48_sign_ext": Bin.values("sv48_sign_ext"),
                "sv39x4_zero_ext": Bin.values("sv39x4_zero_ext"),
                "sv48x4_zero_ext": Bin.values("sv48x4_zero_ext"),
            },
            description="[CK-VA-EXT] Address-expansion outcome predicted by ORA-VA "
            "and checked on io_exceptionInfo_vaddr[63:0]: vaNeedExt=0 direct "
            "pass, Bare zero extension, Sv39/Sv48 sign extension, Sv39x4/Sv48x4 "
            "zero extension. Count source: actual combinational-stable output "
            "comparison event. Matrix: M-VA-DIRECT-PASS, M-VA-BARE, M-VA-SV39, "
            "M-VA-SV48, M-VA-SV39X4, M-VA-SV48X4.",
        ),
        CoverPointDef(
            "va_selector_path",
            {
                "nonvirt_dmode3_bare": Bin.values("nonvirt_dmode3_bare"),
                "nonvirt_satp0_bare": Bin.values("nonvirt_satp0_bare"),
                "nonvirt_satp8_sv39": Bin.values("nonvirt_satp8_sv39"),
                "nonvirt_satp9_sv48": Bin.values("nonvirt_satp9_sv48"),
                "virt_vsatp8_sv39": Bin.values("virt_vsatp8_sv39"),
                "virt_vsatp9_sv48": Bin.values("virt_vsatp9_sv48"),
                "virt_vsatp0_hgatp0_bare": Bin.values("virt_vsatp0_hgatp0_bare"),
                "virt_vsatp0_hgatp8_sv39x4": Bin.values("virt_vsatp0_hgatp8_sv39x4"),
                "virt_vsatp0_hgatp9_sv48x4": Bin.values("virt_vsatp0_hgatp9_sv48x4"),
                "virt_isHyper_override": Bin.values("virt_isHyper_override"),
                "needext0_direct": Bin.values("needext0_direct"),
            },
            description="[CK-VA-EXT] Mode-selection path classified from actual "
            "io_fromCsr_{satp_mode,vsatp_mode,hgatp_mode,priv_virt,priv_dmode} "
            "and the selected candidate's vaNeedExt/isHyper: non-virtual dmode==3 "
            "Bare, non-virtual satp 0/8/9, virtual vsatp 8/9, virtual vsatp=0 "
            "with hgatp 0/8/9, isHyper forcing virtual path, and vaNeedExt=0 "
            "direct pass. Count source: actual stimulus/CSR state at the "
            "combinational check point. Matrix: M-VA-MODE-PRIORITY.",
        ),
        CoverPointDef(
            "va_virt_source",
            {
                "pv0_ih0": Bin.values("pv0_ih0"),
                "pv1_ih0": Bin.values("pv1_ih0"),
                "pv0_ih1": Bin.values("pv0_ih1"),
                "pv1_ih1": Bin.values("pv1_ih1"),
            },
            description="[CK-VA-EXT] Cross of io_fromCsr_priv_virt and selected "
            "candidate's isHyper that drives isVirt=(priv_virt|isHyper). Count "
            "source: actual stimulus/CSR state. Matrix: M-VA-MODE-PRIORITY.",
        ),
        CoverPointDef(
            "va_sign_extension",
            {
                "sv39_bit38_0": Bin.values("sv39_bit38_0"),
                "sv39_bit38_1": Bin.values("sv39_bit38_1"),
                "sv48_bit47_0": Bin.values("sv48_bit47_0"),
                "sv48_bit47_1": Bin.values("sv48_bit47_1"),
            },
            description="[CK-VA-EXT] Sign-extension boundary values of the loaded "
            "currentExcp.vaddr observed at io_exceptionInfo_vaddr: Sv39 bit38=0/1 "
            "and Sv48 bit47=0/1 in the matching legal CSR mode. Count source: "
            "actual candidate vaddr/CSR stimulus plus 64-bit output comparison. "
            "Matrix: M-VA-BOUNDARY-SIGN.",
        ),
        CoverPointDef(
            "va_trunc_boundary",
            {
                "bare_bit47_0": Bin.values("bare_bit47_0"),
                "bare_bit47_1": Bin.values("bare_bit47_1"),
                "sv39x4_bit40_0": Bin.values("sv39x4_bit40_0"),
                "sv39x4_bit40_1": Bin.values("sv39x4_bit40_1"),
                "sv48x4_bit49_0": Bin.values("sv48x4_bit49_0"),
                "sv48x4_bit49_1": Bin.values("sv48x4_bit49_1"),
                "direct_high_bits_preserved": Bin.values("direct_high_bits_preserved"),
                "ext_high_bits_overwritten": Bin.values("ext_high_bits_overwritten"),
            },
            description="[CK-VA-EXT] Truncation boundary values and high-bit "
            "direction on io_exceptionInfo_vaddr[63:0]: Bare bit47=0/1, Sv39x4 "
            "bit40=0/1, Sv48x4 bit49=0/1, direct mode preserving high bits and "
            "extension mode overwriting high bits. Count source: actual "
            "candidate vaddr/CSR stimulus plus 64-bit output comparison. Matrix: "
            "M-VA-BOUNDARY-WIDTH, M-VA-HIGH-BITS.",
        ),
        CoverPointDef(
            "va_checks",
            {
                "m_va_direct_pass": Bin.values("m_va_direct_pass"),
                "m_va_bare": Bin.values("m_va_bare"),
                "m_va_sv39": Bin.values("m_va_sv39"),
                "m_va_sv48": Bin.values("m_va_sv48"),
                "m_va_sv39x4": Bin.values("m_va_sv39x4"),
                "m_va_sv48x4": Bin.values("m_va_sv48x4"),
                "m_va_mode_priority": Bin.values("m_va_mode_priority"),
                "m_va_combinational": Bin.values("m_va_combinational"),
                "m_va_boundary_width": Bin.values("m_va_boundary_width"),
                "m_va_boundary_sign": Bin.values("m_va_boundary_sign"),
                "m_va_high_bits": Bin.values("m_va_high_bits"),
                "m_va_invalid_passthru_stable": Bin.values("m_va_invalid_passthru_stable"),
            },
            description="[CK-VA-EXT] One bin per planned behavior_matrix cell in "
            "S-VA-MODE-SWEEP/S-VA-BOUNDARY/S-VA-INVALID-CSR (M-VA-DIRECT-PASS, "
            "M-VA-BARE, M-VA-SV39, M-VA-SV48, M-VA-SV39X4, M-VA-SV48X4, "
            "M-VA-MODE-PRIORITY, M-VA-COMBINATIONAL, M-VA-BOUNDARY-WIDTH, "
            "M-VA-BOUNDARY-SIGN, M-VA-HIGH-BITS, M-VA-INVALID-PASSTHRU-STABLE). "
            "Count source: actual ut_check comparison event on the full 64-bit "
            "io_exceptionInfo_vaddr (and gpaddr/isForVSnonLeafPTE stability where "
            "applicable).",
        ),
        CoverPointDef(
            "va_invalid_mode_diag",
            {
                "no_illegal_code": Bin.values("no_illegal_code"),
                "satp_illegal_code": Bin.values("satp_illegal_code"),
                "vsatp_illegal_code": Bin.values("vsatp_illegal_code"),
                "hgatp_illegal_code": Bin.values("hgatp_illegal_code"),
            },
            weight=0,
            description="[CK-VA-EXT] weight=0 diagnostic only: records whether "
            "satp/vsatp/hgatp were driven outside legal {0,8,9} codes (matrix gaps "
            "M-VA-INVALID-MODE, M-VA-INVALID-COMBINATION). Illegal encoding "
            "semantics are open; these bins are not required to hit and do not "
            "provide formal hit credit or assert RTL output 0 as confirmed.",
        ),
    ),
    goal=DEFAULT_COVERAGE_GOAL,
    description="Behavior group FG-OUT, requirement EI-VA-EXT (FC), checkpoint "
    "CK-VA-EXT. Observes io_fromCsr_{satp_mode,vsatp_mode,hgatp_mode,priv_virt,"
    "priv_dmode} and selected currentExcp vaddr/vaNeedExt/isHyper via input "
    "history and io_exceptionInfo_vaddr[63:0] combinationally after CSR or "
    "currentExcp change; ORA-VA; basis inferred/open.",
)

# ---------------------------------------------------------------------------
# FG-OUT / EI-OUT-PASS / CK-OUT-PASS
# Observed: io_exceptionInfo_gpaddr[63:0] and isForVSnonLeafPTE compared to
# currentExcp fields across CSR changes, idle cycles and replacement.
# ---------------------------------------------------------------------------
FG_OUT_EI_OUT_PASS = CoverGroupDef(
    "FG-OUT_EI-OUT-PASS",
    (
        CoverPointDef(
            "out_gpaddr_class",
            {
                "zero": Bin.values("zero"),
                "low_nonzero": Bin.values("low_nonzero"),
                "high_bit_set": Bin.values("high_bit_set"),
            },
            description="[CK-OUT-PASS] Observed io_exceptionInfo_gpaddr[63:0] value "
            "class after selecting a candidate: zero, nonzero with bit63=0, or "
            "bit63=1. Count source: DUT output snapshot compared with ORA-PASS. "
            "Matrix: M-OUT-GPADDR.",
        ),
        CoverPointDef(
            "out_pte_class",
            {
                "pte_0": Bin.values("pte_0"),
                "pte_1": Bin.values("pte_1"),
            },
            description="[CK-OUT-PASS] Observed io_exceptionInfo_isForVSnonLeafPTE "
            "value 0/1 after selecting a candidate. Count source: DUT output "
            "snapshot compared with ORA-PASS. Matrix: M-OUT-PTE.",
        ),
        CoverPointDef(
            "out_invariance",
            {
                "csr_change_gpaddr_hold": Bin.values("csr_change_gpaddr_hold"),
                "csr_change_pte_hold": Bin.values("csr_change_pte_hold"),
                "idle_gpaddr_hold": Bin.values("idle_gpaddr_hold"),
                "idle_pte_hold": Bin.values("idle_pte_hold"),
                "replace_gpaddr_update": Bin.values("replace_gpaddr_update"),
                "replace_pte_update": Bin.values("replace_pte_update"),
            },
            description="[CK-OUT-PASS] Pass-through invariance checks: gpaddr and "
            "isForVSnonLeafPTE hold across io_fromCsr_* changes and idle clock "
            "cycles, and update only when currentExcp is replaced; each judged "
            "separately against ORA-PASS. Count source: actual comparison events "
            "on the output snapshot. Matrix: M-OUT-CSR-ISOLATION, "
            "M-OUT-REPLACE-UPDATE, M-OUT-GPADDR, M-OUT-PTE.",
        ),
        CoverPointDef(
            "out_checks",
            {
                "m_out_gpaddr": Bin.values("m_out_gpaddr"),
                "m_out_pte": Bin.values("m_out_pte"),
                "m_out_replace_update": Bin.values("m_out_replace_update"),
                "m_out_csr_isolation": Bin.values("m_out_csr_isolation"),
            },
            description="[CK-OUT-PASS] One bin per planned behavior_matrix cell "
            "in S-OUT-PASS-THRU/S-OUT-CSR-ISOLATION (M-OUT-GPADDR, M-OUT-PTE, "
            "M-OUT-REPLACE-UPDATE, M-OUT-CSR-ISOLATION). Count source: actual "
            "ut_check comparison event on io_exceptionInfo_gpaddr and "
            "io_exceptionInfo_isForVSnonLeafPTE independent of vaddr.",
        ),
    ),
    goal=DEFAULT_COVERAGE_GOAL,
    description="Behavior group FG-OUT, requirement EI-OUT-PASS (FC), checkpoint "
    "CK-OUT-PASS. Observes io_exceptionInfo_gpaddr[63:0] and "
    "io_exceptionInfo_isForVSnonLeafPTE with io_fromCsr_* scans, idle cycles "
    "and currentExcp replacement; output has no valid/ready handshake and "
    "vstart/vl are not exported (gaps); ORA-PASS; basis inferred.",
)

# ---------------------------------------------------------------------------
# FG-OBS / EI-OBS-VALID / CK-OBS-VALID
# Observed: the three exported output ports and the fact that hidden fields
# (exceptionVec reason bits, valid, vstart/vl, robIdx/uopIdx) have no ports.
# ---------------------------------------------------------------------------
FG_OBS_EI_OBS_VALID = CoverGroupDef(
    "FG-OBS_EI-OBS-VALID",
    (
        CoverPointDef(
            "obs_vaddr_observed",
            {
                "vaddr_observed": Bin.values("vaddr_observed"),
            },
            description="[CK-OBS-VALID] io_exceptionInfo_vaddr[63:0] captured from "
            "a real DUT output snapshot at the legal observation point. Count "
            "source: DUT measured output.",
        ),
        CoverPointDef(
            "obs_gpaddr_observed",
            {
                "gpaddr_observed": Bin.values("gpaddr_observed"),
            },
            description="[CK-OBS-VALID] io_exceptionInfo_gpaddr[63:0] captured "
            "from a real DUT output snapshot at the legal observation point. "
            "Count source: DUT measured output.",
        ),
        CoverPointDef(
            "obs_pte_observed",
            {
                "pte_observed": Bin.values("pte_observed"),
            },
            description="[CK-OBS-VALID] io_exceptionInfo_isForVSnonLeafPTE "
            "captured from a real DUT output snapshot at the legal observation "
            "point. Count source: DUT measured output.",
        ),
        CoverPointDef(
            "obs_hidden_pair",
            {
                "equal_observable_outputs": Bin.values("equal_observable_outputs"),
                "matches_observable_expected": Bin.values("matches_observable_expected"),
            },
            description="[CK-OBS-VALID] Paired legal inputs differing only in "
            "hidden exceptionVec reason bits with identical observable fields "
            "produced identical three exported output ports and matched the "
            "observable expected value. Count source: actual ut_check comparison "
            "event (ORA-OBS port/invariant). Matrix: M-OBS-PORT-INVARIANT.",
        ),
        CoverPointDef(
            "obs_checks",
            {
                "m_obs_port_invariant": Bin.values("m_obs_port_invariant"),
            },
            description="[CK-OBS-VALID] One bin for the planned behavior_matrix "
            "cell in S-OBS-MISSING-FIELDS (M-OBS-PORT-INVARIANT). Count source: "
            "actual ut_check comparison event on the three exported output ports.",
        ),
        CoverPointDef(
            "obs_missing_field_diag",
            {
                "no_missing_field_probe": Bin.values("no_missing_field_probe"),
                "valid_not_exported_probe": Bin.values("valid_not_exported_probe"),
                "vstart_vl_not_exported_probe": Bin.values("vstart_vl_not_exported_probe"),
                "identity_not_exported_probe": Bin.values("identity_not_exported_probe"),
            },
            weight=0,
            description="[CK-OBS-VALID] weight=0 diagnostic only: records probes "
            "for missing exported fields (M-OBS-VALID-MISSING, "
            "M-OBS-VSTART-VL-MISSING, M-OBS-IDENTITY-MISSING, "
            "M-OBS-INDISTINGUISHABLE). These are observation gaps with no port; "
            "not required to hit and never formal hit credit.",
        ),
    ),
    goal=DEFAULT_COVERAGE_GOAL,
    description="Behavior group FG-OBS, requirement EI-OBS-VALID (FC), checkpoint "
    "CK-OBS-VALID. Observes only io_exceptionInfo_vaddr, gpaddr and "
    "isForVSnonLeafPTE; missing valid/currentValid/vstart/vl/robIdx/uopIdx/"
    "exceptionVec/vaNeedExt/isHyper are recorded as observation gaps, not "
    "filled with zeros; ORA-OBS; basis open.",
)

# ---------------------------------------------------------------------------
# FG-OBS / EI-OBS-PORT / CK-OBS-PORT
# Observed: per-port exported exceptionVec bits and constant connections
# (req_5/req_6/req_7) through legal pin driving and output consequences.
# ---------------------------------------------------------------------------
FG_OBS_EI_OBS_PORT = CoverGroupDef(
    "FG-OBS_EI-OBS-PORT",
    (
        CoverPointDef(
            "obs_port_exposed_accept",
            {
                "p0126_single_bit_accept": Bin.values("p0126_single_bit_accept"),
                "p34_single_bit_accept": Bin.values("p34_single_bit_accept"),
                "p5_single_bit_accept": Bin.values("p5_single_bit_accept"),
                "p7_single_bit_accept": Bin.values("p7_single_bit_accept"),
            },
            description="[CK-OBS-PORT] Each port class was driven with a real "
            "single exported exceptionVec bit and accepted/compared at T3: "
            "req_0/1/2/6, req_3/4, req_5 and req_7. Count source: actual "
            "stimulus from exported pins plus ut_check comparison event. Matrix: "
            "M-PORT-EXPOSED-BITS.",
        ),
        CoverPointDef(
            "obs_port_const_effect",
            {
                "req5_gpaddr0_pte0_vaext1": Bin.values("req5_gpaddr0_pte0_vaext1"),
                "req6_vaext1": Bin.values("req6_vaext1"),
                "req7_vaext0_isHyper0": Bin.values("req7_vaext0_isHyper0"),
            },
            description="[CK-OBS-PORT] Observable consequences of documented "
            "constant connections when the port is selected: req_5 gpaddr=0/"
            "isForVSnonLeafPTE=0/vaNeedExt=1, req_6 vaNeedExt=1, req_7 "
            "vaNeedExt=0/isHyper=0 checked on io_exceptionInfo_* at T3. Count "
            "source: actual ut_check comparison event. Matrix: M-PORT-REQ5-CONST, "
            "M-PORT-REQ6-VAEXT, M-PORT-REQ7-CONST.",
        ),
        CoverPointDef(
            "obs_port_checks",
            {
                "m_port_exposed_bits": Bin.values("m_port_exposed_bits"),
                "m_port_req5_const": Bin.values("m_port_req5_const"),
                "m_port_req6_vaext": Bin.values("m_port_req6_vaext"),
                "m_port_req7_const": Bin.values("m_port_req7_const"),
            },
            description="[CK-OBS-PORT] One bin per planned behavior_matrix cell in "
            "S-OBS-PORT-MAP/S-OBS-CONST-OBSERVABLE (M-PORT-EXPOSED-BITS, "
            "M-PORT-REQ5-CONST, M-PORT-REQ6-VAEXT, M-PORT-REQ7-CONST). Count "
            "source: actual ut_check comparison event on the three exported "
            "output ports.",
        ),
    ),
    goal=DEFAULT_COVERAGE_GOAL,
    description="Behavior group FG-OBS, requirement EI-OBS-PORT (FC), checkpoint "
    "CK-OBS-PORT. Observes exported io_req_0..7 exceptionVec bits, constant "
    "connections on req_5/6/7 and io_exceptionInfo_{vaddr,gpaddr,"
    "isForVSnonLeafPTE}; unexported bits/constants and missing uopIdx/vstart/vl "
    "remain gaps; ORA-PORT; basis inferred/open.",
)

# ---------------------------------------------------------------------------
# Registry, sampling entry and traceability metadata
# ---------------------------------------------------------------------------
FORMAL_GROUPS = {
    "FG-IN_EI-IN-ADMIT": FG_IN_EI_IN_ADMIT,
    "FG-IN_EI-FLUSH": FG_IN_EI_FLUSH,
    "FG-SELECT_EI-SEL-OLDEST": FG_SELECT_EI_SEL_OLDEST,
    "FG-SELECT_EI-SEL-TIE": FG_SELECT_EI_SEL_TIE,
    "FG-HIST_EI-HIST-UPDATE": FG_HIST_EI_HIST_UPDATE,
    "FG-HIST_EI-RESET": FG_HIST_EI_RESET,
    "FG-OUT_EI-VA-EXT": FG_OUT_EI_VA_EXT,
    "FG-OUT_EI-OUT-PASS": FG_OUT_EI_OUT_PASS,
    "FG-OBS_EI-OBS-VALID": FG_OBS_EI_OBS_VALID,
    "FG-OBS_EI-OBS-PORT": FG_OBS_EI_OBS_PORT,
}

# Each formal group belongs to exactly one (FG, FC/EI, CK) tuple and declares
# the DUT pins/transaction attributes it observes and the fields its sampling
# entry requires. No sampling occurs at import time.
GROUP_META = {
    "FG-IN_EI-IN-ADMIT": {
        "fg": "FG-IN",
        "requirement": "EI-IN-ADMIT",
        "checkpoint": "CK-ADMIT",
        "observed": (
            "io_req_0..7_valid, io_req_i_bits_exceptionVec_* (exported subsets), "
            "io_req_i_bits_{vaddr,vaNeedExt,isHyper,gpaddr,isForVSnonLeafPTE,"
            "robIdx_flag,robIdx_value,robIdx_isFormer}, io_redirect_* and "
            "io_exceptionInfo_{vaddr,gpaddr,isForVSnonLeafPTE} after T3"
        ),
        "count_sources": "actual stimulus, independent ORA-ADMIT expectation, DUT measured output, ut_check comparison event",
        "scenarios": ("S-ADMIT-PORT-BASICS", "S-ADMIT-PAYLOAD", "S-ADMIT-CONCURRENT"),
        "sampling": "manual transaction/event sample in the Monitor/Scoreboard consumer path",
        "sampling_condition": "Sample on each real posedge-clock transaction after T1 input capture; req_port/req_state/port_exc_vector_pattern/active_req_count are valid for every sampled clock edge (invalid/zero ports are explicit states, not skipped); admit_checks only when a real ut_check comparison for that matrix id completed at T3 or in the rejection window.",
        "comparison_location": "env/monitor snapshot -> ORA-ADMIT -> ut_check at T3 output io_exceptionInfo_* and rejection window (M-ADMIT-*) -> sample_in_admit",
    },
    "FG-IN_EI-FLUSH": {
        "fg": "FG-IN",
        "requirement": "EI-FLUSH",
        "checkpoint": "CK-FLUSH",
        "observed": (
            "io_redirect_{valid,bits_level,bits_robIdx_flag,bits_robIdx_value,"
            "bits_robIdx_isFormer}, io_req_i_bits_robIdx_* and "
            "io_exceptionInfo_{vaddr,gpaddr,isForVSnonLeafPTE} hold/update"
        ),
        "count_sources": "actual stimulus, independent ORA-FLUSH/ORA-HIST expectation, DUT measured output, ut_check comparison event",
        "scenarios": ("S-FLUSH-RELATION", "S-FLUSH-STAGES", "S-FLUSH-WRAP"),
        "sampling": "manual transaction/event sample in the Monitor/Scoreboard consumer path",
        "sampling_condition": "Sample only on a legal request/redirect cycle with io_redirect_valid/bits driven as specified; capture pre-edge/selection inputs and post-edge outputs; flush_checks only on a completed ut_check comparison at the applicable stage/cycle.",
        "comparison_location": "env/monitor snapshot -> ORA-FLUSH/ORA-HIST -> ut_check at stage-specific edge and following 3-cycle window (M-FLUSH-*) -> sample_flush",
    },
    "FG-SELECT_EI-SEL-OLDEST": {
        "fg": "FG-SELECT",
        "requirement": "EI-SEL-OLDEST",
        "checkpoint": "CK-SEL-OLDEST",
        "observed": (
            "io_req_0..7_valid, robIdx_{flag,value,isFormer}, exceptionVec and "
            "payload pins at T1; io_exceptionInfo_{vaddr,gpaddr,"
            "isForVSnonLeafPTE} at T3"
        ),
        "count_sources": "actual stimulus, independent ORA-OLDEST expectation, DUT measured output, ut_check comparison event",
        "scenarios": ("S-SEL-GROUP", "S-SEL-CROSS", "S-SEL-AGE-BOUNDARY"),
        "sampling": "manual transaction/event sample in the Monitor/Scoreboard consumer path",
        "sampling_condition": "Sample only for a rising edge with at least one valid candidate (or explicitly injected invalid/no-exception noise alongside a valid winner); winner payload compared after T3; select_checks only on a completed ut_check comparison.",
        "comparison_location": "env/monitor snapshot -> ORA-OLDEST -> ut_check on io_exceptionInfo_{vaddr,gpaddr,isForVSnonLeafPTE} at T3 (M-SEL-*) -> sample_sel_oldest",
    },
    "FG-SELECT_EI-SEL-TIE": {
        "fg": "FG-SELECT",
        "requirement": "EI-SEL-TIE",
        "checkpoint": "CK-SEL-TIE",
        "observed": (
            "two same-cycle io_req_i valid/robIdx/payload pins with identical "
            "robIdx(flag,value,isFormer) and io_exceptionInfo_{vaddr,gpaddr,"
            "isForVSnonLeafPTE} field-integrity at T3; observed order is weight=0 diagnostic"
        ),
        "count_sources": "actual stimulus, ORA-TIE payload-integrity/repeat invariant, ut_check comparison event; diagnostic order weight=0",
        "scenarios": ("S-TIE-SAME-GROUP", "S-TIE-CROSS-GROUP"),
        "sampling": "manual transaction/event sample in the Monitor/Scoreboard consumer path",
        "sampling_condition": "Sample only when a same-cycle pair with identical robIdx(flag,value,isFormer) and distinguishable payload is sampled on posedge clock; tie_checks only on completed ut_check comparison; tie_order_diag is weight=0 diagnostic only.",
        "comparison_location": "env/monitor snapshot -> ORA-TIE payload-integrity/repeat invariant -> ut_check on three exported outputs at T3 (M-TIE-*) -> sample_sel_tie",
    },
    "FG-HIST_EI-HIST-UPDATE": {
        "fg": "FG-HIST",
        "requirement": "EI-HIST-UPDATE",
        "checkpoint": "CK-HIST-UPDATE",
        "observed": (
            "io_req/io_redirect input history and io_exceptionInfo_{vaddr,"
            "gpaddr,isForVSnonLeafPTE} before/after each rising edge; "
            "currentValid/robIdx/uopIdx not exported"
        ),
        "count_sources": "actual stimulus history, independent ORA-HIST expectation, DUT measured output, ut_check comparison event",
        "scenarios": ("S-HIST-REPLACE-HOLD", "S-HIST-CLEAR-LOAD", "S-HIST-REDIRECT-CONFLICT"),
        "sampling": "manual transaction/event sample in the Monitor/Scoreboard consumer path",
        "sampling_condition": "Sample once per rising-edge history step after the edge using model state before/after and output snapshot; hist_event/hist_checks only when ORA-HIST outcome and output comparison completed; an idle cycle counts as hold_idle only when currentValid=1 in the independent model.",
        "comparison_location": "env/monitor snapshot -> ORA-HIST -> ut_check after each rising-edge output snapshot in the history sequence (M-HIST-*) -> sample_hist_update",
    },
    "FG-HIST_EI-RESET": {
        "fg": "FG-HIST",
        "requirement": "EI-RESET",
        "checkpoint": "CK-RESET",
        "observed": (
            "reset, clock, io_req_* and io_exceptionInfo_{vaddr,gpaddr,"
            "isForVSnonLeafPTE} around asynchronous reset and first legal candidate"
        ),
        "count_sources": "actual stimulus, ORA-RESET structural facts plus ORA-ADMIT/ORA-HIST after first candidate, DUT measured output, ut_check comparison event",
        "scenarios": ("S-RESET-PULSE", "S-RESET-ASYNC"),
        "sampling": "manual transaction/event sample in the Monitor/Scoreboard consumer path",
        "sampling_condition": "Sample around legal reset assertion/release and first-candidate observation; reset_stimulus records only events that actually occurred on reset/clock/io_req pins; reset_checks/control only after completed ut_check comparison; reset-period/uninitialized outputs have no fixed expected and are never sampled as a pass.",
        "comparison_location": "env/monitor snapshot -> ORA-RESET + ORA-ADMIT/ORA-HIST -> ut_check after first candidate T3 and no-reset control (M-RESET-*) -> sample_reset",
    },
    "FG-OUT_EI-VA-EXT": {
        "fg": "FG-OUT",
        "requirement": "EI-VA-EXT",
        "checkpoint": "CK-VA-EXT",
        "observed": (
            "selected currentExcp vaddr/vaNeedExt/isHyper via input history, "
            "io_fromCsr_{satp_mode,vsatp_mode,hgatp_mode,priv_virt,priv_dmode} "
            "and io_exceptionInfo_vaddr[63:0] combinationally"
        ),
        "count_sources": "actual CSR/candidate stimulus, independent ORA-VA formula, DUT measured 64-bit output, ut_check comparison event; illegal CSR codes weight=0 diagnostic",
        "scenarios": ("S-VA-MODE-SWEEP", "S-VA-BOUNDARY", "S-VA-INVALID-CSR"),
        "sampling": "manual combinational-stable event sample in the Monitor/Scoreboard consumer path",
        "sampling_condition": "Sample when currentExcp is loaded from a legal candidate and io_fromCsr_* is held at a legal mode during the combinational check (illegal codes only in separately marked weight=0 diagnostic); never sample during reset/uninitialized state; va_checks only after full 64-bit comparison at the stable combinational point.",
        "comparison_location": "env/monitor snapshot -> ORA-VA -> ut_check on full io_exceptionInfo_vaddr[63:0] after CombStable/CSR change without clock wait (M-VA-*) -> sample_va_ext",
    },
    "FG-OUT_EI-OUT-PASS": {
        "fg": "FG-OUT",
        "requirement": "EI-OUT-PASS",
        "checkpoint": "CK-OUT-PASS",
        "observed": (
            "io_exceptionInfo_gpaddr[63:0] and io_exceptionInfo_isForVSnonLeafPTE "
            "against currentExcp fields across io_fromCsr_* changes, idle cycles "
            "and currentExcp replacement"
        ),
        "count_sources": "actual stimulus, independent ORA-PASS invariant, DUT measured output, ut_check comparison event",
        "scenarios": ("S-OUT-PASS-THRU", "S-OUT-CSR-ISOLATION"),
        "sampling": "manual transaction/event sample in the Monitor/Scoreboard consumer path",
        "sampling_condition": "Sample when currentExcp holds a legal loaded candidate and after stable CSR-sweep, idle or replacement points; compare gpaddr and isForVSnonLeafPTE separately; out_checks only on completed ut_check comparison; no sample during reset/uninitialized state.",
        "comparison_location": "env/monitor snapshot -> ORA-PASS -> ut_check on io_exceptionInfo_gpaddr and io_exceptionInfo_isForVSnonLeafPTE after CSR sweep/idle/replacement (M-OUT-*) -> sample_out_pass",
    },
    "FG-OBS_EI-OBS-VALID": {
        "fg": "FG-OBS",
        "requirement": "EI-OBS-VALID",
        "checkpoint": "CK-OBS-VALID",
        "observed": (
            "three exported output ports io_exceptionInfo_{vaddr,gpaddr,"
            "isForVSnonLeafPTE} only; missing valid/vstart/vl/robIdx/uopIdx/"
            "exceptionVec/vaNeedExt/isHyper recorded as gaps (weight=0 probes)"
        ),
        "count_sources": "DUT measured output plus ut_check comparison event; missing-field probes weight=0 diagnostic",
        "scenarios": ("S-OBS-MISSING-FIELDS",),
        "sampling": "manual output-snapshot event sample in the Monitor/Scoreboard consumer path",
        "sampling_condition": "Sample only after a legal candidate has reached the exported outputs (not reset/uninitialized); hidden-field pair sample only when both pair members were actually sampled and compared at T3; missing-field probes are weight=0 diagnostic only.",
        "comparison_location": "env/monitor snapshot -> ORA-OBS port/invariant -> ut_check on three exported outputs for paired hidden-field inputs at T3 (M-OBS-PORT-INVARIANT) -> sample_obs_valid",
    },
    "FG-OBS_EI-OBS-PORT": {
        "fg": "FG-OBS",
        "requirement": "EI-OBS-PORT",
        "checkpoint": "CK-OBS-PORT",
        "observed": (
            "exported io_req_i exceptionVec bits, documented constant connections "
            "on req_5/6/7 and io_exceptionInfo_{vaddr,gpaddr,isForVSnonLeafPTE}"
        ),
        "count_sources": "actual stimulus from exported pins, independent ORA-PORT table/ORA-VA, DUT measured output, ut_check comparison event",
        "scenarios": ("S-OBS-PORT-MAP", "S-OBS-CONST-OBSERVABLE"),
        "sampling": "manual transaction/event sample in the Monitor/Scoreboard consumer path",
        "sampling_condition": "Sample only when the selected candidate actually comes from the specified port with a real exported exceptionVec bit or documented constant connection; compare all three exported outputs at T3; obs_port_checks only on completed ut_check comparison; unexported bits are never driven via hierarchy.",
        "comparison_location": "env/monitor snapshot -> ORA-PORT/ORA-VA -> ut_check on three exported outputs at T3 for per-port driven bits and constant consequences (M-PORT-*) -> sample_obs_port",
    },
}

# Fields required by each group's sample() call. Declared explicitly so the
# environment samples all point attributes together and never silently skips
# a missing field (Toffee also treats missing fields as a sampling error).
FORMAL_SAMPLE_FIELDS = {
    "FG-IN_EI-IN-ADMIT": (
        "req_port", "req_state", "port_exc_vector_pattern",
        "active_req_count", "admit_checks",
    ),
    "FG-IN_EI-FLUSH": (
        "redirect_mode", "flush_relation", "flush_stage", "flush_checks",
    ),
    "FG-SELECT_EI-SEL-OLDEST": (
        "select_scope", "select_noise_filter", "age_boundary_pair", "select_checks",
    ),
    "FG-SELECT_EI-SEL-TIE": (
        "tie_scope", "tie_repeat", "tie_checks", "tie_order_diag",
    ),
    "FG-HIST_EI-HIST-UPDATE": (
        "hist_event", "hist_checks",
    ),
    "FG-HIST_EI-RESET": (
        "reset_stimulus", "reset_control", "reset_checks",
    ),
    "FG-OUT_EI-VA-EXT": (
        "va_mode_outcome", "va_selector_path", "va_virt_source",
        "va_sign_extension", "va_trunc_boundary", "va_checks",
        "va_invalid_mode_diag",
    ),
    "FG-OUT_EI-OUT-PASS": (
        "out_gpaddr_class", "out_pte_class", "out_invariance", "out_checks",
    ),
    "FG-OBS_EI-OBS-VALID": (
        "obs_vaddr_observed", "obs_gpaddr_observed", "obs_pte_observed",
        "obs_hidden_pair", "obs_checks", "obs_missing_field_diag",
    ),
    "FG-OBS_EI-OBS-PORT": (
        "obs_port_exposed_accept", "obs_port_const_effect", "obs_port_checks",
    ),
}

SAMPLE_ENTRY = {
    "mode": "manual transaction/event sample() in the unique Monitor/Scoreboard consumer path",
    "instantiate": "instantiate_formal_groups(prefix='ExceptionInfoGen') once per test/env; default capture=True for formal groups",
    "sample": "sample_group(groups, group_key, snapshot) with all FORMAL_SAMPLE_FIELDS supplied; one call per real DUT observation/comparison event",
    "formal_counts": "same-run functional coverage JSON / manifest functional_groups; only formal groups (capture=True) count",
    "auxiliary": "self-check groups, if added later, must use instantiate(..., capture=False) and be checked locally via report() without mixing into formal counts",
    "note": "definitions only in this stage; no sample()/hit is produced at import or definition time",
}


def instantiate_formal_groups(prefix: str = "ExceptionInfoGen"):
    """Instantiate the 10 formal coverage groups once for a test/env."""
    return {
        key: definition.instantiate(f"{prefix}.{key}")
        for key, definition in FORMAL_GROUPS.items()
    }


def sample_group(groups, group_key: str, snapshot: dict):
    """Sample one formal group from one complete transaction/event snapshot."""
    if group_key not in FORMAL_GROUPS:
        raise KeyError(f"unknown formal coverage group: {group_key}")
    required = FORMAL_SAMPLE_FIELDS[group_key]
    missing = [field for field in required if field not in snapshot]
    if missing:
        raise ValueError(
            f"{group_key} sample snapshot missing fields: {missing}"
        )
    return groups[group_key].sample({field: snapshot[field] for field in required})


# Planned behavior_matrix cells are traced to the formal check-point bin
# for the same checkpoint. 68 planned cells + 28 gap dispositions = 96 cells.
MATRIX_TO_COVERAGE = {
    "M-ADMIT-VALID-ACCEPT": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_valid_accept"),
    "M-ADMIT-INVALID-REJECT": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_invalid_reject"),
    "M-ADMIT-OR-SINGLE-MULTI": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_or_single_multi"),
    "M-ADMIT-PORT-BITS-0126": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_port_bits_0126"),
    "M-ADMIT-PORT-BITS-34": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_port_bits_34"),
    "M-ADMIT-PORT-BITS-5": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_port_bits_5"),
    "M-ADMIT-PORT-BITS-7": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_port_bits_7"),
    "M-ADMIT-PAYLOAD-PASS": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_payload_pass"),
    "M-ADMIT-PAYLOAD-EXT": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_payload_ext"),
    "M-ADMIT-LATENCY-FIXED": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_latency_fixed"),
    "M-ADMIT-NO-SIDE-EFFECT": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_no_side_effect"),
    "M-ADMIT-CONCURRENT-ADMIT": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_concurrent_admit"),
    "M-ADMIT-CONCURRENT-ONLY-OLDEST": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_concurrent_only_oldest"),
    "M-ADMIT-LATENCY-CONCURRENT": ("FG-IN_EI-IN-ADMIT", "admit_checks", "m_m_admit_latency_concurrent"),
    "M-FLUSH-VALID-OFF": ("FG-IN_EI-FLUSH", "flush_checks", "m_m_flush_valid_off"),
    "M-FLUSH-LEVEL-SAME-FORMER": ("FG-IN_EI-FLUSH", "flush_checks", "m_m_flush_level_same_former"),
    "M-FLUSH-AGE-RELATION": ("FG-IN_EI-FLUSH", "flush_checks", "m_m_flush_age_relation"),
    "M-FLUSH-ISFORMER-TRANSITION": ("FG-IN_EI-FLUSH", "flush_checks", "m_m_flush_isformer_transition"),
    "M-FLUSH-S0": ("FG-IN_EI-FLUSH", "flush_checks", "m_m_flush_s0"),
    "M-FLUSH-S1": ("FG-IN_EI-FLUSH", "flush_checks", "m_m_flush_s1"),
    "M-FLUSH-S2": ("FG-IN_EI-FLUSH", "flush_checks", "m_m_flush_s2"),
    "M-FLUSH-CURRENT-HOLD-NOOUT": ("FG-IN_EI-FLUSH", "flush_checks", "m_m_flush_current_hold_noout"),
    "M-FLUSH-CURRENT-WITH-OUT": ("FG-IN_EI-FLUSH", "flush_checks", "m_m_flush_current_with_out"),
    "M-FLUSH-WRAP-FLAG": ("FG-IN_EI-FLUSH", "flush_checks", "m_m_flush_wrap_flag"),
    "M-FLUSH-WRAP-EQUAL": ("FG-IN_EI-FLUSH", "flush_checks", "m_m_flush_wrap_equal"),
    "M-SEL-GROUP0": ("FG-SELECT_EI-SEL-OLDEST", "select_checks", "m_m_sel_group0"),
    "M-SEL-GROUP1": ("FG-SELECT_EI-SEL-OLDEST", "select_checks", "m_m_sel_group1"),
    "M-SEL-INVALID-IGNORE": ("FG-SELECT_EI-SEL-OLDEST", "select_checks", "m_m_sel_invalid_ignore"),
    "M-SEL-CROSS-G0WIN": ("FG-SELECT_EI-SEL-OLDEST", "select_checks", "m_m_sel_cross_g0win"),
    "M-SEL-CROSS-G1WIN": ("FG-SELECT_EI-SEL-OLDEST", "select_checks", "m_m_sel_cross_g1win"),
    "M-SEL-ONE-GROUP": ("FG-SELECT_EI-SEL-OLDEST", "select_checks", "m_m_sel_one_group"),
    "M-SEL-PAYLOAD-INTEGRITY": ("FG-SELECT_EI-SEL-OLDEST", "select_checks", "m_m_sel_payload_integrity"),
    "M-SEL-AGE-WRAP-VALUE": ("FG-SELECT_EI-SEL-OLDEST", "select_checks", "m_m_sel_age_wrap_value"),
    "M-SEL-AGE-FLAG-DIFF": ("FG-SELECT_EI-SEL-OLDEST", "select_checks", "m_m_sel_age_flag_diff"),
    "M-SEL-AGE-ISFORMER": ("FG-SELECT_EI-SEL-OLDEST", "select_checks", "m_m_sel_age_isformer"),
    "M-TIE-GROUP-PAYLOAD": ("FG-SELECT_EI-SEL-TIE", "tie_checks", "m_m_tie_group_payload"),
    "M-TIE-CROSS-PAYLOAD": ("FG-SELECT_EI-SEL-TIE", "tie_checks", "m_m_tie_cross_payload"),
    "M-HIST-FIRST-LOAD": ("FG-HIST_EI-HIST-UPDATE", "hist_checks", "m_m_hist_first_load"),
    "M-HIST-REPLACE-OLDER": ("FG-HIST_EI-HIST-UPDATE", "hist_checks", "m_m_hist_replace_older"),
    "M-HIST-HOLD-NEWER": ("FG-HIST_EI-HIST-UPDATE", "hist_checks", "m_m_hist_hold_newer"),
    "M-HIST-IDLE-HOLD": ("FG-HIST_EI-HIST-UPDATE", "hist_checks", "m_m_hist_idle_hold"),
    "M-HIST-REPLACE-PAYLOAD": ("FG-HIST_EI-HIST-UPDATE", "hist_checks", "m_m_hist_replace_payload"),
    "M-HIST-CLEAR-THEN-NOOUT-LOAD": ("FG-HIST_EI-HIST-UPDATE", "hist_checks", "m_m_hist_clear_then_noout_load"),
    "M-HIST-CLEAR-HIT-NOOUT": ("FG-HIST_EI-HIST-UPDATE", "hist_checks", "m_m_hist_clear_hit_noout"),
    "M-HIST-HIT-WITH-OUT": ("FG-HIST_EI-HIST-UPDATE", "hist_checks", "m_m_hist_hit_with_out"),
    "M-RESET-FIRST-CANDIDATE": ("FG-HIST_EI-RESET", "reset_checks", "m_m_reset_first_candidate"),
    "M-RESET-ASYNC-CONTROL": ("FG-HIST_EI-RESET", "reset_checks", "m_m_reset_async_control"),
    "M-VA-DIRECT-PASS": ("FG-OUT_EI-VA-EXT", "va_checks", "m_m_va_direct_pass"),
    "M-VA-BARE": ("FG-OUT_EI-VA-EXT", "va_checks", "m_m_va_bare"),
    "M-VA-SV39": ("FG-OUT_EI-VA-EXT", "va_checks", "m_m_va_sv39"),
    "M-VA-SV48": ("FG-OUT_EI-VA-EXT", "va_checks", "m_m_va_sv48"),
    "M-VA-SV39X4": ("FG-OUT_EI-VA-EXT", "va_checks", "m_m_va_sv39x4"),
    "M-VA-SV48X4": ("FG-OUT_EI-VA-EXT", "va_checks", "m_m_va_sv48x4"),
    "M-VA-MODE-PRIORITY": ("FG-OUT_EI-VA-EXT", "va_checks", "m_m_va_mode_priority"),
    "M-VA-COMBINATIONAL": ("FG-OUT_EI-VA-EXT", "va_checks", "m_m_va_combinational"),
    "M-VA-BOUNDARY-WIDTH": ("FG-OUT_EI-VA-EXT", "va_checks", "m_m_va_boundary_width"),
    "M-VA-BOUNDARY-SIGN": ("FG-OUT_EI-VA-EXT", "va_checks", "m_m_va_boundary_sign"),
    "M-VA-HIGH-BITS": ("FG-OUT_EI-VA-EXT", "va_checks", "m_m_va_high_bits"),
    "M-VA-INVALID-PASSTHRU-STABLE": ("FG-OUT_EI-VA-EXT", "va_checks", "m_m_va_invalid_passthru_stable"),
    "M-OUT-GPADDR": ("FG-OUT_EI-OUT-PASS", "out_checks", "m_m_out_gpaddr"),
    "M-OUT-PTE": ("FG-OUT_EI-OUT-PASS", "out_checks", "m_m_out_pte"),
    "M-OUT-REPLACE-UPDATE": ("FG-OUT_EI-OUT-PASS", "out_checks", "m_m_out_replace_update"),
    "M-OUT-CSR-ISOLATION": ("FG-OUT_EI-OUT-PASS", "out_checks", "m_m_out_csr_isolation"),
    "M-OBS-PORT-INVARIANT": ("FG-OBS_EI-OBS-VALID", "obs_checks", "m_m_obs_port_invariant"),
    "M-PORT-EXPOSED-BITS": ("FG-OBS_EI-OBS-PORT", "obs_port_checks", "m_m_port_exposed_bits"),
    "M-PORT-REQ5-CONST": ("FG-OBS_EI-OBS-PORT", "obs_port_checks", "m_m_port_req5_const"),
    "M-PORT-REQ6-VAEXT": ("FG-OBS_EI-OBS-PORT", "obs_port_checks", "m_m_port_req6_vaext"),
    "M-PORT-REQ7-CONST": ("FG-OBS_EI-OBS-PORT", "obs_port_checks", "m_m_port_req7_const"),
}

# 28 gap behavior_matrix cells keep explicit dispositions: no fabricated
# comparison, no fabricated hit, and each names the missing evidence/owner.
GAP_DISPOSITIONS = {
    "M-ADMIT-CONCURRENT-UNCONFIRMED": ("CK-ADMIT", "upstream producer contract for same-cycle multi-exception legality is missing; keep gap in S-ADMIT-CONCURRENT"),
    "M-FLUSH-FORMULA-OPEN": ("CK-FLUSH", "independent RobPtr.needFlush and redirect level/age/isFormer contract missing; RTL formula is inferred only"),
    "M-FLUSH-CURRENT-VALID-OBS": ("CK-FLUSH", "currentValid is not exported and consumer/reset contract is missing; only internal waveform diagnosis"),
    "M-FLUSH-CONFLICT-OPEN": ("CK-FLUSH", "same-cycle redirect hit, outValid and current replacement priority contract missing"),
    "M-FLUSH-WRAP-PROTOCOL-OPEN": ("CK-FLUSH", "independent redirect producer protocol and legal timing contract missing"),
    "M-SEL-AGE-ORACLE-OPEN": ("CK-SEL-OLDEST", "independent RobPtr cyclic-age/isFormer ordering contract missing; current oracle inferred from RTL/Scala"),
    "M-TIE-GROUP-ORDER-OPEN": ("CK-SEL-TIE", "independent same-group tie-break contract missing; only weight=0 RTL observation retained"),
    "M-TIE-CROSS-ORDER-OPEN": ("CK-SEL-TIE", "independent cross-group tie-break priority contract missing; only weight=0 RTL observation retained"),
    "M-TIE-UOPIDX-OPEN": ("CK-SEL-TIE", "generated SV crops uopIdx/vstart/vl; no port observation and no independent crop baseline"),
    "M-HIST-CLEAR-STATUS-OBS": ("CK-HIST-UPDATE", "currentValid is not exported and valid sampling contract is missing; only waveform diagnosis"),
    "M-HIST-NOOUT-LOAD-OPEN": ("CK-HIST-UPDATE", "load semantics when outValid=0 and consumer valid contract need owner confirmation"),
    "M-HIST-CONFLICT-OPEN": ("CK-HIST-UPDATE", "independent history replace/hold/clear priority contract missing"),
    "M-RESET-CURRENT-VALID-OBS": ("CK-RESET", "currentValid is not exported; only internal waveform diagnosis and upper reset/start contract"),
    "M-RESET-UNINIT-OUTPUT": ("CK-RESET", "upper reset/start contract and ENABLE_INITIAL_REG_/RANDOMIZE build macro configuration missing"),
    "M-RESET-CANCEL-BOUNDARY": ("CK-RESET", "independent reset cancellation boundary contract missing"),
    "M-RESET-ASYNC-OBS": ("CK-RESET", "asynchronous reset edge cannot be observed directly from exported ports because currentValid is not exported"),
    "M-RESET-MACRO-CONF": ("CK-RESET", "native build initialization macro configuration not confirmed"),
    "M-VA-ORACLE-OPEN": ("CK-VA-EXT", "independent architecture/CSR address-expansion and mode-encoding contract missing"),
    "M-VA-INVALID-MODE": ("CK-VA-EXT", "illegal satp/vsatp/hgatp encoding semantics and priority contract missing; RTL output 0 not a confirmed oracle"),
    "M-VA-INVALID-COMBINATION": ("CK-VA-EXT", "illegal mode combined with priv_virt/dmode/isHyper priority contract missing"),
    "M-OUT-NO-HANDSHAKE": ("CK-OUT-PASS", "consumer sampling protocol and io_exceptionInfo_valid export missing"),
    "M-OUT-VSTART-VL": ("CK-OUT-PASS", "Scala declares vstart/vl but generated SV has no output; crop intent and consumer contract missing"),
    "M-OBS-VALID-MISSING": ("CK-OBS-VALID", "io_exceptionInfo_valid/currentValid not exported; consumer sampling contract or top-level export missing"),
    "M-OBS-VSTART-VL-MISSING": ("CK-OBS-VALID", "vstart/vl declared in source but no generated output; crop intent or consumer contract missing"),
    "M-OBS-IDENTITY-MISSING": ("CK-OBS-VALID", "robIdx/uopIdx/exceptionVec/vaNeedExt/isHyper have no output ports; identity/reason export and consumer contract missing"),
    "M-OBS-INDISTINGUISHABLE": ("CK-OBS-VALID", "observation gap: hidden-field-only samples are indistinguishable at exported ports; internal diagnostics cannot replace port evidence"),
    "M-PORT-CROP-OPEN": ("CK-OBS-PORT", "unexported exceptionVec bits tied to 0 and constant connections lack generated-config/baseline or producer contract"),
    "M-PORT-NO-UOPIDX": ("CK-OBS-PORT", "all ports lack uopIdx/vstart/vl inputs and s2 uopIdx is tied to 0; crop baseline and port observation missing"),
}

SCENARIO_TO_GROUP = {
    "S-ADMIT-PORT-BASICS": "FG-IN_EI-IN-ADMIT",
    "S-ADMIT-PAYLOAD": "FG-IN_EI-IN-ADMIT",
    "S-ADMIT-CONCURRENT": "FG-IN_EI-IN-ADMIT",
    "S-FLUSH-RELATION": "FG-IN_EI-FLUSH",
    "S-FLUSH-STAGES": "FG-IN_EI-FLUSH",
    "S-FLUSH-WRAP": "FG-IN_EI-FLUSH",
    "S-SEL-GROUP": "FG-SELECT_EI-SEL-OLDEST",
    "S-SEL-CROSS": "FG-SELECT_EI-SEL-OLDEST",
    "S-SEL-AGE-BOUNDARY": "FG-SELECT_EI-SEL-OLDEST",
    "S-TIE-SAME-GROUP": "FG-SELECT_EI-SEL-TIE",
    "S-TIE-CROSS-GROUP": "FG-SELECT_EI-SEL-TIE",
    "S-HIST-REPLACE-HOLD": "FG-HIST_EI-HIST-UPDATE",
    "S-HIST-CLEAR-LOAD": "FG-HIST_EI-HIST-UPDATE",
    "S-HIST-REDIRECT-CONFLICT": "FG-HIST_EI-HIST-UPDATE",
    "S-RESET-PULSE": "FG-HIST_EI-RESET",
    "S-RESET-ASYNC": "FG-HIST_EI-RESET",
    "S-VA-MODE-SWEEP": "FG-OUT_EI-VA-EXT",
    "S-VA-BOUNDARY": "FG-OUT_EI-VA-EXT",
    "S-VA-INVALID-CSR": "FG-OUT_EI-VA-EXT",
    "S-OUT-PASS-THRU": "FG-OUT_EI-OUT-PASS",
    "S-OUT-CSR-ISOLATION": "FG-OUT_EI-OUT-PASS",
    "S-OBS-MISSING-FIELDS": "FG-OBS_EI-OBS-VALID",
    "S-OBS-PORT-MAP": "FG-OBS_EI-OBS-PORT",
    "S-OBS-CONST-OBSERVABLE": "FG-OBS_EI-OBS-PORT",
}

# All 10 requirements remain inferred/open because startup inspect returned
# documents={} with no independent ExceptionInfoGen behaviour contract.
REQUIREMENT_BASIS = {
    "EI-IN-ADMIT": "inferred",
    "EI-FLUSH": "inferred",
    "EI-SEL-OLDEST": "inferred",
    "EI-SEL-TIE": "open",
    "EI-HIST-UPDATE": "inferred",
    "EI-RESET": "open",
    "EI-VA-EXT": "inferred",
    "EI-OUT-PASS": "inferred",
    "EI-OBS-VALID": "open",
    "EI-OBS-PORT": "open",
}


def traceability_errors():
    """Check local traceability metadata; does not sample or run the DUT."""
    errors = []
    checkpoint_to_group = {
        "CK-ADMIT": "FG-IN_EI-IN-ADMIT",
        "CK-FLUSH": "FG-IN_EI-FLUSH",
        "CK-SEL-OLDEST": "FG-SELECT_EI-SEL-OLDEST",
        "CK-SEL-TIE": "FG-SELECT_EI-SEL-TIE",
        "CK-HIST-UPDATE": "FG-HIST_EI-HIST-UPDATE",
        "CK-RESET": "FG-HIST_EI-RESET",
        "CK-VA-EXT": "FG-OUT_EI-VA-EXT",
        "CK-OUT-PASS": "FG-OUT_EI-OUT-PASS",
        "CK-OBS-VALID": "FG-OBS_EI-OBS-VALID",
        "CK-OBS-PORT": "FG-OBS_EI-OBS-PORT",
    }
    if len(FORMAL_GROUPS) != 10:
        errors.append(f"expected 10 formal groups, got {len(FORMAL_GROUPS)}")
    if len(MATRIX_TO_COVERAGE) != 68:
        errors.append(f"expected 68 planned matrix mappings, got {len(MATRIX_TO_COVERAGE)}")
    if len(GAP_DISPOSITIONS) != 28:
        errors.append(f"expected 28 gap dispositions, got {len(GAP_DISPOSITIONS)}")
    if set(MATRIX_TO_COVERAGE) & set(GAP_DISPOSITIONS):
        errors.append("matrix cell appears in both planned and gap mappings")
    for mid, (group, point, bin_name) in MATRIX_TO_COVERAGE.items():
        if group not in FORMAL_GROUPS:
            errors.append(f"{mid}: unknown group {group}")
        elif point not in FORMAL_SAMPLE_FIELDS.get(group, ()):
            errors.append(f"{mid}: point {point} not in FORMAL_SAMPLE_FIELDS[{group}]")
    for mid, (ck, reason) in GAP_DISPOSITIONS.items():
        if ck not in checkpoint_to_group:
            errors.append(f"{mid}: unknown checkpoint {ck}")
        if not reason or not reason.strip():
            errors.append(f"{mid}: missing gap reason")
    for scenario, group in SCENARIO_TO_GROUP.items():
        if group not in FORMAL_GROUPS:
            errors.append(f"{scenario}: unknown group {group}")
    if set(REQUIREMENT_BASIS) != set(GROUP_META[g]['requirement'] for g in FORMAL_GROUPS):
        errors.append("requirement basis keys do not match GROUP_META requirements")
    return errors


__all__ = [
    "DEFAULT_COVERAGE_GOAL",
    "FG_IN_EI_IN_ADMIT",
    "FG_IN_EI_FLUSH",
    "FG_SELECT_EI_SEL_OLDEST",
    "FG_SELECT_EI_SEL_TIE",
    "FG_HIST_EI_HIST_UPDATE",
    "FG_HIST_EI_RESET",
    "FG_OUT_EI_VA_EXT",
    "FG_OUT_EI_OUT_PASS",
    "FG_OBS_EI_OBS_VALID",
    "FG_OBS_EI_OBS_PORT",
    "FORMAL_GROUPS",
    "GROUP_META",
    "FORMAL_SAMPLE_FIELDS",
    "SAMPLE_ENTRY",
    "MATRIX_TO_COVERAGE",
    "GAP_DISPOSITIONS",
    "SCENARIO_TO_GROUP",
    "REQUIREMENT_BASIS",
    "instantiate_formal_groups",
    "sample_group",
    "traceability_errors",
]


class FormalCoverageModel:
    """Owns one instance of each formal coverage group with explicit samplers.

    The environment creates one model per test/DUT instance and calls the
    matching sample_* method from the same Monitor/Scoreboard consumer path
    that captured the immutable DUT snapshot and performed the independent
    comparison.  All fields in FORMAL_SAMPLE_FIELDS for that group must be
    supplied; a missing field raises instead of being silently skipped.
    """

    def __init__(self, prefix: str = "ExceptionInfoGen"):
        self.fg_in_ei_in_admit = FG_IN_EI_IN_ADMIT.instantiate(f"{prefix}.FG-IN_EI-IN-ADMIT")
        self.fg_in_ei_flush = FG_IN_EI_FLUSH.instantiate(f"{prefix}.FG-IN_EI-FLUSH")
        self.fg_select_ei_sel_oldest = FG_SELECT_EI_SEL_OLDEST.instantiate(
            f"{prefix}.FG-SELECT_EI-SEL-OLDEST"
        )
        self.fg_select_ei_sel_tie = FG_SELECT_EI_SEL_TIE.instantiate(
            f"{prefix}.FG-SELECT_EI-SEL-TIE"
        )
        self.fg_hist_ei_hist_update = FG_HIST_EI_HIST_UPDATE.instantiate(
            f"{prefix}.FG-HIST_EI-HIST-UPDATE"
        )
        self.fg_hist_ei_reset = FG_HIST_EI_RESET.instantiate(f"{prefix}.FG-HIST_EI-RESET")
        self.fg_out_ei_va_ext = FG_OUT_EI_VA_EXT.instantiate(f"{prefix}.FG-OUT_EI-VA-EXT")
        self.fg_out_ei_out_pass = FG_OUT_EI_OUT_PASS.instantiate(f"{prefix}.FG-OUT_EI-OUT-PASS")
        self.fg_obs_ei_obs_valid = FG_OBS_EI_OBS_VALID.instantiate(
            f"{prefix}.FG-OBS_EI-OBS-VALID"
        )
        self.fg_obs_ei_obs_port = FG_OBS_EI_OBS_PORT.instantiate(
            f"{prefix}.FG-OBS_EI-OBS-PORT"
        )
        self.groups = {
            "FG-IN_EI-IN-ADMIT": self.fg_in_ei_in_admit,
            "FG-IN_EI-FLUSH": self.fg_in_ei_flush,
            "FG-SELECT_EI-SEL-OLDEST": self.fg_select_ei_sel_oldest,
            "FG-SELECT_EI-SEL-TIE": self.fg_select_ei_sel_tie,
            "FG-HIST_EI-HIST-UPDATE": self.fg_hist_ei_hist_update,
            "FG-HIST_EI-RESET": self.fg_hist_ei_reset,
            "FG-OUT_EI-VA-EXT": self.fg_out_ei_va_ext,
            "FG-OUT_EI-OUT-PASS": self.fg_out_ei_out_pass,
            "FG-OBS_EI-OBS-VALID": self.fg_obs_ei_obs_valid,
            "FG-OBS_EI-OBS-PORT": self.fg_obs_ei_obs_port,
        }

    def sample_in_admit(self, snapshot: dict):
        """Sample CK-ADMIT / EI-IN-ADMIT coverage from one event snapshot."""
        return self.fg_in_ei_in_admit.sample(
            _checked_snapshot("FG-IN_EI-IN-ADMIT", snapshot)
        )

    def sample_flush(self, snapshot: dict):
        """Sample CK-FLUSH / EI-FLUSH coverage from one event snapshot."""
        return self.fg_in_ei_flush.sample(
            _checked_snapshot("FG-IN_EI-FLUSH", snapshot)
        )

    def sample_sel_oldest(self, snapshot: dict):
        """Sample CK-SEL-OLDEST / EI-SEL-OLDEST coverage from one event snapshot."""
        return self.fg_select_ei_sel_oldest.sample(
            _checked_snapshot("FG-SELECT_EI-SEL-OLDEST", snapshot)
        )

    def sample_sel_tie(self, snapshot: dict):
        """Sample CK-SEL-TIE / EI-SEL-TIE coverage from one event snapshot."""
        return self.fg_select_ei_sel_tie.sample(
            _checked_snapshot("FG-SELECT_EI-SEL-TIE", snapshot)
        )

    def sample_hist_update(self, snapshot: dict):
        """Sample CK-HIST-UPDATE / EI-HIST-UPDATE coverage from one event snapshot."""
        return self.fg_hist_ei_hist_update.sample(
            _checked_snapshot("FG-HIST_EI-HIST-UPDATE", snapshot)
        )

    def sample_reset(self, snapshot: dict):
        """Sample CK-RESET / EI-RESET coverage from one event snapshot."""
        return self.fg_hist_ei_reset.sample(
            _checked_snapshot("FG-HIST_EI-RESET", snapshot)
        )

    def sample_va_ext(self, snapshot: dict):
        """Sample CK-VA-EXT / EI-VA-EXT coverage from one event snapshot."""
        return self.fg_out_ei_va_ext.sample(
            _checked_snapshot("FG-OUT_EI-VA-EXT", snapshot)
        )

    def sample_out_pass(self, snapshot: dict):
        """Sample CK-OUT-PASS / EI-OUT-PASS coverage from one event snapshot."""
        return self.fg_out_ei_out_pass.sample(
            _checked_snapshot("FG-OUT_EI-OUT-PASS", snapshot)
        )

    def sample_obs_valid(self, snapshot: dict):
        """Sample CK-OBS-VALID / EI-OBS-VALID coverage from one event snapshot."""
        return self.fg_obs_ei_obs_valid.sample(
            _checked_snapshot("FG-OBS_EI-OBS-VALID", snapshot)
        )

    def sample_obs_port(self, snapshot: dict):
        """Sample CK-OBS-PORT / EI-OBS-PORT coverage from one event snapshot."""
        return self.fg_obs_ei_obs_port.sample(
            _checked_snapshot("FG-OBS_EI-OBS-PORT", snapshot)
        )


def _checked_snapshot(group_key: str, snapshot: dict) -> dict:
    required = FORMAL_SAMPLE_FIELDS[group_key]
    missing = [field for field in required if field not in snapshot]
    if missing:
        raise ValueError(f"{group_key} sample snapshot missing fields: {missing}")
    return {field: snapshot[field] for field in required}


# Conventions for this coverage model (checked by traceability and later runs).
COVERAGE_CONVENTIONS = {
    "goal": DEFAULT_COVERAGE_GOAL,
    "bin_hit_threshold": "at_least=1 for every formal bin (Bin.values default)",
    "ignore_bins": "none in formal groups; open/illegal distribution diagnostics are weight=0 points instead of ignore",
    "illegal_bins": "none in formal groups; illegal stimulus is a comparator failure, not a coverage target",
    "weight_zero_points": (
        "tie_order_diag (CK-SEL-TIE), va_invalid_mode_diag (CK-VA-EXT), "
        "obs_missing_field_diag (CK-OBS-VALID): diagnostic distribution only; "
        "do not provide formal hit credit and are not required to reach goal"
    ),
    "cross_scope": (
        "one cross per admission group (port_x_state = 8 ports x 3 states); "
        "all other combinations are explicit combined bins limited to legal DUT "
        "values and documented port/CSR domains, not full Cartesian products"
    ),
    "sampling_validity": (
        "only real DUT observations/comparisons after reset and legal input states "
        "are sampled; reset/uninitialized intervals, selftest periods and scoring-"
        "only bookkeeping are not sampled; each sample supplies all FORMAL_SAMPLE_FIELDS "
        "for its group and missing fields are errors"
    ),
    "declaration_vs_hit": (
        "defining a bin here proves only that the model covers that value; reached, "
        "accepted, observed and ut_check-compared are separate evidence levels "
        "verified only in later RunToffee functional coverage JSON and comparison nodes"
    ),
    "formal_credit_source": (
        "formal functional coverage groups (capture=True) and counts come from the "
        "same round RunToffee functional coverage JSON/manifest; auxiliary self-check "
        "groups, if added in env/tests, must be instantiated with capture=False and "
        "checked locally via report() without mixing into formal counts"
    ),
}
