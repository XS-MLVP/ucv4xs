"""Functional coverage model for Arbiter3_StoreStageIO.

The DUT is a purely combinational 2-source fixed-priority arbiter (no clock, no
reset, no state). One evaluation is one stable combinational snapshot: drive
both input sources, wait for combinational settling, then read all 23 outputs.

Traceability to the design specification:
* FG-ARBITRATION / R-PRIORITY / CK-PRIORITY -> ARBITRATION_COVERAGE
* FG-ARBITRATION / R-READY-BACKPRESSURE / CK-READY -> ARBITRATION_COVERAGE
* FG-PAYLOAD / R-PASSTHROUGH-IN0 / CK-IN0-PASS -> PAYLOAD_COVERAGE
* FG-PAYLOAD / R-PASSTHROUGH-IN1 / CK-IN1-PASS -> PAYLOAD_COVERAGE
* FG-PAYLOAD / R-ISOLATION-GATED / CK-ISOLATION -> ISOLATION_COVERAGE,
  ISOLATION_FLIP_COVERAGE
* FG-BUBBLE / R-BUBBLE / CK-BUBBLE -> BUBBLE_COVERAGE
* FG-TIMING / R-COMB-NO-STATE / CK-COMB -> COMB_TIMING_COVERAGE
* FG-PAYLOAD / R-OBS-IN1-FIELDS / CK-OBS-FIELDS -> OBSERVATION_COVERAGE

Sampling entry points are declared at the bottom of this module:
* sample_evaluation(snapshot, expected_outputs=..., stimulus_mode=...) samples
  every per-evaluation group from one stable snapshot of the real DUT pins.
* sample_unselected_flip(kind, invariant) samples paired flip checks.
* sample_stateless_sequence(kind, held) samples stateless sequence checks.

All groups below are formal functional coverage groups (capture=True default)
with goal 100% over the legal, reachable bins declared here.

Hit rules and cross scope:
* Every normal bin uses weight=1 (Toffee default) and at_least=1 (a single
  observed hit) and the group/point goal is 100.0.
* No bin is ignored or excluded; no illegal bin is declared, and every declared
  bin is reachable by a compliant DUT under legal input combinations.
* The only cross (gated_field x gating_condition in ISOLATION_COVERAGE) expands
  the full 11 x 3 legal cartesian product (33 bins); all 33 are reachable
  because each gated field is observed in selected-zero, selected-nonzero and
  unselected-zero conditions.
* Sampling condition: one call of sample_evaluation() per stable combinational
  evaluation (after input drive plus combinational settling, before any failing
  assertion). Payload match masks are only credited when expected_outputs from
  the independent reference model is supplied and the field matched; gated-field
  conditions are computed from the real snapshot plus selected source; bubble
  points are gated by Iff(is_bubble). Paired flip and stateless sequences use
  sample_unselected_flip() and sample_stateless_sequence().
* Planned comparison positions (implemented in later env/test stages, not yet
  exercised here): the independent reference-model comparator calls ut_check
  for each planned behavior_matrix cell on the same snapshot; coverage only
  projects the actual/expected comparison outcome and never feeds it back into
  the comparator.
"""

from __future__ import annotations

from typing import Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, Iff


# ---------------------------------------------------------------------------
# Field tables shared with the sampler (keyed by DUT port suffixes)
# ---------------------------------------------------------------------------

OUTPUT_PAYLOAD_FIELDS = (
    "accessType_instrType",
    "accessType_isCbo",
    "accessType_isCboNoZero",
    "uop_exceptionVec_19",
    "uop_isRVC",
    "uop_ftqPtr_flag",
    "uop_ftqPtr_value",
    "uop_ftqOffset",
    "uop_fuOpType",
    "uop_robIdx_flag",
    "uop_robIdx_value",
    "uop_robIdx_isFormer",
    "uop_sqIdx_first_flag",
    "uop_sqIdx_second_flag",
    "uop_sqIdx_value",
    "vaddr",
    "fullva",
    "size",
    "mask",
    "ssid",
    "storeSetHit",
)

IN0_PAYLOAD_FIELDS = tuple(
    f for f in OUTPUT_PAYLOAD_FIELDS if f not in ("ssid", "storeSetHit")
)
IN1_PAYLOAD_FIELDS = tuple(
    f
    for f in OUTPUT_PAYLOAD_FIELDS
    if f not in ("accessType_instrType", "uop_exceptionVec_19")
)

GATED_FIELDS = (
    ("accessType_isCbo", ("in0", "in1")),
    ("accessType_isCboNoZero", ("in0", "in1")),
    ("uop_isRVC", ("in0", "in1")),
    ("uop_ftqPtr_flag", ("in0", "in1")),
    ("uop_robIdx_flag", ("in0", "in1")),
    ("uop_robIdx_isFormer", ("in0", "in1")),
    ("uop_sqIdx_first_flag", ("in0", "in1")),
    ("uop_sqIdx_second_flag", ("in0", "in1")),
    ("uop_exceptionVec_19", ("in0",)),
    ("ssid", ("in1",)),
    ("storeSetHit", ("in1",)),
)

BUBBLE_ZERO_FIELDS = tuple(
    f
    for f in OUTPUT_PAYLOAD_FIELDS
    if f not in ("accessType_instrType", "size", "mask")
)


def _out_key(field: str) -> str:
    return "io_out_bits_" + field


# ---------------------------------------------------------------------------
# FG-ARBITRATION: priority, entrance encoding, backpressure and acceptance
# ---------------------------------------------------------------------------

ARBITRATION_GROUP_DEF = CoverGroupDef(
    "arbitration",
    (
        CoverPointDef(
            "valid_combo",
            {
                "both_idle_00": Bin.values(0),
                "only_in1_01": Bin.values(1),
                "only_in0_10": Bin.values(2),
                "both_valid_11": Bin.values(3),
            },
            goal=100.0,
            description=(
                "[CK-PRIORITY, CK-READY] one stable combination evaluation valid "
                "combination (value = io_in_0_valid*2 + io_in_1_valid)"
            ),
        ),
        CoverPointDef(
            "entrance_value",
            {
                "in0_entrance_1": Bin.values(1),
                "in1_entrance_8": Bin.values(8),
                "bubble_entrance_2": Bin.values(2),
            },
            goal=100.0,
            description=(
                "[CK-PRIORITY] observed io_out_bits_entrance reachable encodings "
                "(4'h1=unalignTail, 4'h8=scalarIssue, 4'h2=bubble)"
            ),
        ),
        CoverPointDef(
            "out_valid",
            {"invalid_0": Bin.values(0), "valid_1": Bin.values(1)},
            goal=100.0,
            description="[CK-PRIORITY] observed io_out_valid level",
        ),
        CoverPointDef(
            "in1_ready",
            {"ready_1": Bin.values(1), "blocked_0": Bin.values(0)},
            goal=100.0,
            description="[CK-READY] observed io_in_1_ready level",
        ),
        CoverPointDef(
            "in1_handshake",
            {"no_handshake_0": Bin.values(0), "accepted_1": Bin.values(1)},
            goal=100.0,
            description=(
                "[CK-READY] observed io_in_1_valid && io_in_1_ready combinational "
                "accept event"
            ),
        ),
        CoverPointDef(
            "in0_accept_state",
            {"in0_idle_0": Bin.values(0), "in0_accepted_1": Bin.values(1)},
            goal=100.0,
            description=(
                "[CK-READY] in_0_valid=1 evaluation observed out_valid=1 and "
                "entrance=4'h1 unconditional accept state (in_0_valid=0 -> idle)"
            ),
        ),
        CoverPointDef(
            "stimulus_mode",
            {
                "directed": Bin.values("directed"),
                "random_bernoulli": Bin.values("random_bernoulli"),
            },
            goal=100.0,
            description=(
                "[CK-PRIORITY, CK-COMB] actual stimulus source for combination "
                "evaluation (directed or legal independent Bernoulli random)"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-ARBITRATION: R-PRIORITY, R-READY-BACKPRESSURE; observes io_in_0_valid, "
        "io_in_1_valid, io_in_1_ready, io_out_valid, io_out_bits_entrance."
    ),
)

ARBITRATION_COVERAGE = ARBITRATION_GROUP_DEF.instantiate("arbiter.arbitration")


# ---------------------------------------------------------------------------
# FG-PAYLOAD: per-field passthrough fidelity for the selected source
# ---------------------------------------------------------------------------

PAYLOAD_GROUP_DEF = CoverGroupDef(
    "payload_passthrough",
    (
        CoverPointDef(
            "in0_field_match_mask",
            {
                "accessType_instrType": Bin.masked(value=1 << 0, mask=1 << 0, width=21),
                "accessType_isCbo": Bin.masked(value=1 << 1, mask=1 << 1, width=21),
                "accessType_isCboNoZero": Bin.masked(value=1 << 2, mask=1 << 2, width=21),
                "uop_exceptionVec_19": Bin.masked(value=1 << 3, mask=1 << 3, width=21),
                "uop_isRVC": Bin.masked(value=1 << 4, mask=1 << 4, width=21),
                "uop_ftqPtr_flag": Bin.masked(value=1 << 5, mask=1 << 5, width=21),
                "uop_ftqPtr_value": Bin.masked(value=1 << 6, mask=1 << 6, width=21),
                "uop_ftqOffset": Bin.masked(value=1 << 7, mask=1 << 7, width=21),
                "uop_fuOpType": Bin.masked(value=1 << 8, mask=1 << 8, width=21),
                "uop_robIdx_flag": Bin.masked(value=1 << 9, mask=1 << 9, width=21),
                "uop_robIdx_value": Bin.masked(value=1 << 10, mask=1 << 10, width=21),
                "uop_robIdx_isFormer": Bin.masked(value=1 << 11, mask=1 << 11, width=21),
                "uop_sqIdx_first_flag": Bin.masked(value=1 << 12, mask=1 << 12, width=21),
                "uop_sqIdx_second_flag": Bin.masked(value=1 << 13, mask=1 << 13, width=21),
                "uop_sqIdx_value": Bin.masked(value=1 << 14, mask=1 << 14, width=21),
                "vaddr": Bin.masked(value=1 << 15, mask=1 << 15, width=21),
                "fullva": Bin.masked(value=1 << 16, mask=1 << 16, width=21),
                "size": Bin.masked(value=1 << 17, mask=1 << 17, width=21),
                "mask": Bin.masked(value=1 << 18, mask=1 << 18, width=21),
                "ssid": Bin.masked(value=1 << 19, mask=1 << 19, width=21),
                "storeSetHit": Bin.masked(value=1 << 20, mask=1 << 20, width=21),
            },
            iff=Iff.equals("in0_selected", True),
            goal=100.0,
            description=(
                "[CK-IN0-PASS] selected in_0: 21 output payload fields per-field "
                "match mask against independent passthrough expectation"
            ),
        ),
        CoverPointDef(
            "in1_field_match_mask",
            {
                "accessType_instrType": Bin.masked(value=1 << 0, mask=1 << 0, width=21),
                "accessType_isCbo": Bin.masked(value=1 << 1, mask=1 << 1, width=21),
                "accessType_isCboNoZero": Bin.masked(value=1 << 2, mask=1 << 2, width=21),
                "uop_exceptionVec_19": Bin.masked(value=1 << 3, mask=1 << 3, width=21),
                "uop_isRVC": Bin.masked(value=1 << 4, mask=1 << 4, width=21),
                "uop_ftqPtr_flag": Bin.masked(value=1 << 5, mask=1 << 5, width=21),
                "uop_ftqPtr_value": Bin.masked(value=1 << 6, mask=1 << 6, width=21),
                "uop_ftqOffset": Bin.masked(value=1 << 7, mask=1 << 7, width=21),
                "uop_fuOpType": Bin.masked(value=1 << 8, mask=1 << 8, width=21),
                "uop_robIdx_flag": Bin.masked(value=1 << 9, mask=1 << 9, width=21),
                "uop_robIdx_value": Bin.masked(value=1 << 10, mask=1 << 10, width=21),
                "uop_robIdx_isFormer": Bin.masked(value=1 << 11, mask=1 << 11, width=21),
                "uop_sqIdx_first_flag": Bin.masked(value=1 << 12, mask=1 << 12, width=21),
                "uop_sqIdx_second_flag": Bin.masked(value=1 << 13, mask=1 << 13, width=21),
                "uop_sqIdx_value": Bin.masked(value=1 << 14, mask=1 << 14, width=21),
                "vaddr": Bin.masked(value=1 << 15, mask=1 << 15, width=21),
                "fullva": Bin.masked(value=1 << 16, mask=1 << 16, width=21),
                "size": Bin.masked(value=1 << 17, mask=1 << 17, width=21),
                "mask": Bin.masked(value=1 << 18, mask=1 << 18, width=21),
                "ssid": Bin.masked(value=1 << 19, mask=1 << 19, width=21),
                "storeSetHit": Bin.masked(value=1 << 20, mask=1 << 20, width=21),
            },
            iff=Iff.equals("in1_selected", True),
            goal=100.0,
            description=(
                "[CK-IN1-PASS] selected in_1: 21 output payload fields per-field "
                "match mask against independent passthrough expectation"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-PAYLOAD: R-PASSTHROUGH-IN0, R-PASSTHROUGH-IN1; observes the 21 "
        "io_out_bits_* payload fields against independent expectations."
    ),
)

PAYLOAD_COVERAGE = PAYLOAD_GROUP_DEF.instantiate("arbiter.payload_passthrough")


# ---------------------------------------------------------------------------
# FG-PAYLOAD: unselected isolation and valid-gated fields (per evaluation)
# ---------------------------------------------------------------------------

ISOLATION_GROUP_DEF = CoverGroupDef(
    "isolation_gating",
    (
        CoverPointDef(
            "gated_field",
            {
                "accessType_isCbo": Bin.values("accessType_isCbo"),
                "accessType_isCboNoZero": Bin.values("accessType_isCboNoZero"),
                "uop_isRVC": Bin.values("uop_isRVC"),
                "uop_ftqPtr_flag": Bin.values("uop_ftqPtr_flag"),
                "uop_robIdx_flag": Bin.values("uop_robIdx_flag"),
                "uop_robIdx_isFormer": Bin.values("uop_robIdx_isFormer"),
                "uop_sqIdx_first_flag": Bin.values("uop_sqIdx_first_flag"),
                "uop_sqIdx_second_flag": Bin.values("uop_sqIdx_second_flag"),
                "uop_exceptionVec_19": Bin.values("uop_exceptionVec_19"),
                "ssid": Bin.values("ssid"),
                "storeSetHit": Bin.values("storeSetHit"),
            },
            goal=100.0,
            description="[CK-ISOLATION] identity of the 11 valid-gated fields",
        ),
        CoverPointDef(
            "gating_condition",
            {
                "selected_source_zero": Bin.values("selected_source_zero"),
                "selected_source_nonzero": Bin.values("selected_source_nonzero"),
                "unselected_zero": Bin.values("unselected_zero"),
            },
            goal=100.0,
            description=(
                "[CK-ISOLATION] observed gated-field condition: selected source "
                "zero/nonzero or unselected/invalid source zero"
            ),
        ),
    ),
    (
        CrossDef(
            "gated_field_x_condition",
            ("gated_field", "gating_condition"),
            goal=100.0,
            description=(
                "[CK-ISOLATION] 11 valid-gated fields x three observed conditions "
                "(selected_source_zero/selected_source_nonzero/unselected_zero)"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-PAYLOAD: R-ISOLATION-GATED; observes the 11 valid-gated outputs "
        "against selected source value or unselected zero."
    ),
)

ISOLATION_COVERAGE = ISOLATION_GROUP_DEF.instantiate("arbiter.isolation_gating")


# ---------------------------------------------------------------------------
# FG-PAYLOAD: paired flip invariance for the unselected source (flip events)
# ---------------------------------------------------------------------------

ISOLATION_FLIP_GROUP_DEF = CoverGroupDef(
    "isolation_flip",
    (
        CoverPointDef(
            "unselected_flip_invariance",
            {
                "in0_selected": Bin.values("in0_selected"),
                "in1_selected": Bin.values("in1_selected"),
                "bubble": Bin.values("bubble"),
            },
            goal=100.0,
            description=(
                "[CK-ISOLATION] paired unselected-source payload flip comparisons "
                "holding all 23 outputs invariant in in_0-selected, in_1-selected "
                "and bubble cases"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-PAYLOAD: R-ISOLATION-GATED; observes paired comparisons of all 23 "
        "outputs before/after flipping unselected source payload."
    ),
)

ISOLATION_FLIP_COVERAGE = ISOLATION_FLIP_GROUP_DEF.instantiate(
    "arbiter.isolation_flip"
)


# ---------------------------------------------------------------------------
# FG-BUBBLE: default bubble control and payload constants
# ---------------------------------------------------------------------------

BUBBLE_GROUP_DEF = CoverGroupDef(
    "bubble_default",
    (
        CoverPointDef(
            "bubble_out_valid",
            {"bubble_out_valid_0": Bin.values(0)},
            goal=100.0,
            description="[CK-BUBBLE] both sources idle: observed io_out_valid=0",
        ),
        CoverPointDef(
            "bubble_in1_ready",
            {"bubble_ready_1": Bin.values(1)},
            goal=100.0,
            description="[CK-BUBBLE] both sources idle: observed io_in_1_ready=1",
        ),
        CoverPointDef(
            "bubble_entrance",
            {"bubble_entrance_2": Bin.values(2)},
            goal=100.0,
            description=(
                "[CK-BUBBLE] both sources idle: observed "
                "io_out_bits_entrance=4'h2"
            ),
        ),
        CoverPointDef(
            "bubble_instrType",
            {"const_3h4": Bin.values(4)},
            goal=100.0,
            description=(
                "[CK-BUBBLE] both sources idle: observed "
                "io_out_bits_accessType_instrType=3'h4"
            ),
        ),
        CoverPointDef(
            "bubble_size",
            {"const_3h4": Bin.values(4)},
            goal=100.0,
            description=(
                "[CK-BUBBLE] both sources idle: observed io_out_bits_size=3'h4"
            ),
        ),
        CoverPointDef(
            "bubble_mask",
            {"const_ffff": Bin.values(0xFFFF)},
            goal=100.0,
            description=(
                "[CK-BUBBLE] both sources idle: observed io_out_bits_mask=16'hFFFF"
            ),
        ),
        CoverPointDef(
            "bubble_zero_field_mask",
            {
                "accessType_isCbo": Bin.masked(value=1 << 0, mask=1 << 0, width=18),
                "accessType_isCboNoZero": Bin.masked(value=1 << 1, mask=1 << 1, width=18),
                "uop_exceptionVec_19": Bin.masked(value=1 << 2, mask=1 << 2, width=18),
                "uop_isRVC": Bin.masked(value=1 << 3, mask=1 << 3, width=18),
                "uop_ftqPtr_flag": Bin.masked(value=1 << 4, mask=1 << 4, width=18),
                "uop_ftqPtr_value": Bin.masked(value=1 << 5, mask=1 << 5, width=18),
                "uop_ftqOffset": Bin.masked(value=1 << 6, mask=1 << 6, width=18),
                "uop_fuOpType": Bin.masked(value=1 << 7, mask=1 << 7, width=18),
                "uop_robIdx_flag": Bin.masked(value=1 << 8, mask=1 << 8, width=18),
                "uop_robIdx_value": Bin.masked(value=1 << 9, mask=1 << 9, width=18),
                "uop_robIdx_isFormer": Bin.masked(value=1 << 10, mask=1 << 10, width=18),
                "uop_sqIdx_first_flag": Bin.masked(value=1 << 11, mask=1 << 11, width=18),
                "uop_sqIdx_second_flag": Bin.masked(value=1 << 12, mask=1 << 12, width=18),
                "uop_sqIdx_value": Bin.masked(value=1 << 13, mask=1 << 13, width=18),
                "vaddr": Bin.masked(value=1 << 14, mask=1 << 14, width=18),
                "fullva": Bin.masked(value=1 << 15, mask=1 << 15, width=18),
                "ssid": Bin.masked(value=1 << 16, mask=1 << 16, width=18),
                "storeSetHit": Bin.masked(value=1 << 17, mask=1 << 17, width=18),
            },
            goal=100.0,
            description=(
                "[CK-BUBBLE] both sources idle: mask of the other 18 payload "
                "fields observed zero (bit i=1 means field i is zero)"
            ),
        ),
    ),
    iff=Iff.equals("is_bubble", True),
    goal=100.0,
    description=(
        "FG-BUBBLE: R-BUBBLE; observes io_out_valid, io_in_1_ready, entrance and "
        "all 21 payload constant fields when both sources are idle."
    ),
)

BUBBLE_COVERAGE = BUBBLE_GROUP_DEF.instantiate("arbiter.bubble_default")


# ---------------------------------------------------------------------------
# FG-TIMING: stateless combination sequence checks
# ---------------------------------------------------------------------------

COMB_TIMING_GROUP_DEF = CoverGroupDef(
    "comb_timing",
    (
        CoverPointDef(
            "stateless_sequence",
            {
                "repeat_identical": Bin.values("repeat_identical"),
                "alternate_valid": Bin.values("alternate_valid"),
                "payload_change": Bin.values("payload_change"),
            },
            goal=100.0,
            description=(
                "[CK-COMB] compared stateless sequence kinds: identical repeat, "
                "four-valid-combination alternate, payload change"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-TIMING: R-COMB-NO-STATE; observes consistency of each evaluation "
        "against current-input combination expectation across sequences."
    ),
)

COMB_TIMING_COVERAGE = COMB_TIMING_GROUP_DEF.instantiate("arbiter.comb_timing")


# ---------------------------------------------------------------------------
# FG-PAYLOAD: missing-input-port observation checks
# ---------------------------------------------------------------------------

OBSERVATION_GROUP_DEF = CoverGroupDef(
    "observation_fields",
    (
        CoverPointDef(
            "in1_instrType_observed",
            {"const_3h1": Bin.values(1)},
            iff=Iff.equals("in1_selected", True),
            goal=100.0,
            description=(
                "[CK-OBS-FIELDS] selected in_1: observed "
                "io_out_bits_accessType_instrType=3'h1 (no in_1 input port)"
            ),
        ),
        CoverPointDef(
            "in1_exceptionVec19_observed",
            {"const_0": Bin.values(0)},
            iff=Iff.equals("in1_selected", True),
            goal=100.0,
            description=(
                "[CK-OBS-FIELDS] selected in_1: observed "
                "io_out_bits_uop_exceptionVec_19=1'b0 (no in_1 input port)"
            ),
        ),
        CoverPointDef(
            "in0_ssid_observed",
            {"const_0": Bin.values(0)},
            iff=Iff.equals("in0_selected", True),
            goal=100.0,
            description=(
                "[CK-OBS-FIELDS] selected in_0: observed io_out_bits_ssid=6'h0 "
                "(no in_0 input port)"
            ),
        ),
        CoverPointDef(
            "in0_storeSetHit_observed",
            {"const_0": Bin.values(0)},
            iff=Iff.equals("in0_selected", True),
            goal=100.0,
            description=(
                "[CK-OBS-FIELDS] selected in_0: observed "
                "io_out_bits_storeSetHit=1'b0 (no in_0 input port)"
            ),
        ),
    ),
    goal=100.0,
    description=(
        "FG-PAYLOAD: R-OBS-IN1-FIELDS; observes the four fields without input "
        "ports when their owner source is selected."
    ),
)

OBSERVATION_COVERAGE = OBSERVATION_GROUP_DEF.instantiate("arbiter.observation_fields")


# ---------------------------------------------------------------------------
# Sampling entry points (called from env/tests after the real DUT snapshot)
# ---------------------------------------------------------------------------

def _selected_payload_match_mask(
    snapshot: Mapping[str, int],
    expected_outputs: Mapping[str, int] | None,
) -> int:
    """Project the per-field comparison outcome into a 21-bit mask.

    A bit is set only when the expected value is present and the real output
    matched. This projection is coverage-only and never feeds the comparator.
    """
    if expected_outputs is None:
        return 0
    mask = 0
    for index, field in enumerate(OUTPUT_PAYLOAD_FIELDS):
        key = _out_key(field)
        if key not in expected_outputs or key not in snapshot:
            continue
        if int(snapshot[key]) == int(expected_outputs[key]):
            mask |= 1 << index
    return mask


def _gated_condition(
    snapshot: Mapping[str, int],
    field: str,
    sources: tuple[str, ...],
    in0_selected: bool,
    in1_selected: bool,
) -> str:
    """Classify one gated field observation from the real snapshot only."""
    actual = int(snapshot[_out_key(field)])
    if in0_selected and "in0" in sources:
        source_value = int(snapshot["io_in_0_bits_" + field])
        if actual == source_value:
            return (
                "selected_source_zero"
                if source_value == 0
                else "selected_source_nonzero"
            )
        return "unexpected"
    if in1_selected and "in1" in sources:
        source_value = int(snapshot["io_in_1_bits_" + field])
        if actual == source_value:
            return (
                "selected_source_zero"
                if source_value == 0
                else "selected_source_nonzero"
            )
        return "unexpected"
    return "unselected_zero" if actual == 0 else "unexpected"


def sample_evaluation(
    snapshot: Mapping[str, int],
    *,
    expected_outputs: Mapping[str, int] | None = None,
    stimulus_mode: str = "directed",
) -> None:
    """Sample all per-evaluation functional coverage groups.

    snapshot is one stable combinational evaluation of the real DUT keyed by
    exact DUT port names. expected_outputs is the independent reference
    model's output mapping using the same io_out_* port keys; when omitted no
    payload field match is credited. Callers must record coverage before any
    failing assertion can abort the test.
    """
    in_0_valid = int(snapshot["io_in_0_valid"])
    in_1_valid = int(snapshot["io_in_1_valid"])
    out_valid = int(snapshot["io_out_valid"])
    entrance = int(snapshot["io_out_bits_entrance"])
    in_1_ready = int(snapshot["io_in_1_ready"])

    in0_selected = in_0_valid == 1
    in1_selected = in_0_valid == 0 and in_1_valid == 1
    is_bubble = in_0_valid == 0 and in_1_valid == 0

    ARBITRATION_COVERAGE.sample(
        {
            "valid_combo": (in_0_valid << 1) | in_1_valid,
            "entrance_value": entrance,
            "out_valid": out_valid,
            "in1_ready": in_1_ready,
            "in1_handshake": int(in_1_valid == 1 and in_1_ready == 1),
            "in0_accept_state": (
                0
                if not in0_selected
                else (1 if (out_valid == 1 and entrance == 1) else 2)
            ),
            "stimulus_mode": stimulus_mode,
        }
    )

    match_mask_in0 = (
        _selected_payload_match_mask(snapshot, expected_outputs)
        if in0_selected
        else 0
    )
    match_mask_in1 = (
        _selected_payload_match_mask(snapshot, expected_outputs)
        if in1_selected
        else 0
    )
    PAYLOAD_COVERAGE.sample(
        {
            "in0_selected": in0_selected,
            "in1_selected": in1_selected,
            "in0_field_match_mask": match_mask_in0,
            "in1_field_match_mask": match_mask_in1,
        }
    )

    for field, sources in GATED_FIELDS:
        condition = _gated_condition(
            snapshot, field, sources, in0_selected, in1_selected
        )
        ISOLATION_COVERAGE.sample(
            {"gated_field": field, "gating_condition": condition}
        )

    zero_mask = 0
    for index, field in enumerate(BUBBLE_ZERO_FIELDS):
        if int(snapshot[_out_key(field)]) == 0:
            zero_mask |= 1 << index
    BUBBLE_COVERAGE.sample(
        {
            "is_bubble": is_bubble,
            "bubble_out_valid": out_valid,
            "bubble_in1_ready": in_1_ready,
            "bubble_entrance": entrance,
            "bubble_instrType": int(snapshot["io_out_bits_accessType_instrType"]),
            "bubble_size": int(snapshot["io_out_bits_size"]),
            "bubble_mask": int(snapshot["io_out_bits_mask"]),
            "bubble_zero_field_mask": zero_mask,
        }
    )

    OBSERVATION_COVERAGE.sample(
        {
            "in0_selected": in0_selected,
            "in1_selected": in1_selected,
            "in1_instrType_observed": int(
                snapshot["io_out_bits_accessType_instrType"]
            ),
            "in1_exceptionVec19_observed": int(
                snapshot["io_out_bits_uop_exceptionVec_19"]
            ),
            "in0_ssid_observed": int(snapshot["io_out_bits_ssid"]),
            "in0_storeSetHit_observed": int(snapshot["io_out_bits_storeSetHit"]),
        }
    )


def sample_unselected_flip(kind: str, invariant: bool) -> None:
    """Sample one paired unselected-source flip invariance comparison.

    kind is one of "in0_selected", "in1_selected" or "bubble"; credited only
    when the paired comparison actually held.
    """
    if kind not in ("in0_selected", "in1_selected", "bubble"):
        raise ValueError("unknown flip kind: " + repr(kind))
    ISOLATION_FLIP_COVERAGE.sample(
        {"unselected_flip_invariance": kind if invariant else "violation_" + kind}
    )


def sample_stateless_sequence(kind: str, held: bool) -> None:
    """Sample one completed stateless combination sequence check.

    kind is one of "repeat_identical", "alternate_valid" or "payload_change";
    credited only when the sequence check held.
    """
    if kind not in ("repeat_identical", "alternate_valid", "payload_change"):
        raise ValueError("unknown sequence kind: " + repr(kind))
    COMB_TIMING_COVERAGE.sample(
        {"stateless_sequence": kind if held else "violation_" + kind}
    )


FORMAL_COVERAGE_GROUPS = {
    "FG-ARBITRATION": ARBITRATION_COVERAGE,
    "FG-PAYLOAD": (
        PAYLOAD_COVERAGE,
        ISOLATION_COVERAGE,
        ISOLATION_FLIP_COVERAGE,
        OBSERVATION_COVERAGE,
    ),
    "FG-BUBBLE": BUBBLE_COVERAGE,
    "FG-TIMING": COMB_TIMING_COVERAGE,
}
