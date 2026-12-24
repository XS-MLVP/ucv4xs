"""Functional coverage model for FpRFReadArbiter.

Source contracts (do not restate as verified behaviour here):

* ``docs/spec/design/FpRFReadArbiter.md`` - requirements, checkpoints,
  behaviour groups and coverage targets ``COV-*``.
* ``docs/spec/verification/FpRFReadArbiter.md`` - scenarios, independent
  oracles and completion obligations.

This module only defines cover groups, semantic bins and real port sampling
hooks.  It never advances the DUT and it does not claim that any bin was hit.
Counting is produced later by :class:`toffee.Execution` on real runs; a bin hit
is coverage evidence, not a functional comparison.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence, Tuple

from toffee import (
    Bin,
    CoverGroup,
    CoverGroupDef,
    CoverPointDef,
    CrossDef,
    Execution,
    RisingEdge,
)

# ---------------------------------------------------------------------------
# Channel map
# ---------------------------------------------------------------------------

# 12 single-source pass-through routes: (input channel, output channel).
PASS_ROUTES: Tuple[Tuple[str, str], ...] = (
    ("io_in_13_0_0", "io_out_0"),
    ("io_in_13_0_1", "io_out_1"),
    ("io_in_13_0_2", "io_out_2"),
    ("io_in_14_0_0", "io_out_3"),
    ("io_in_14_0_1", "io_out_4"),
    ("io_in_14_0_2", "io_out_5"),
    ("io_in_15_0_0", "io_out_6"),
    ("io_in_15_0_1", "io_out_7"),
    ("io_in_15_0_2", "io_out_8"),
    ("io_in_16_0_0", "io_out_9"),
    ("io_in_16_0_1", "io_out_10"),
    ("io_in_16_0_2", "io_out_11"),
)

# Two-input oldest-first arbitration groups: (id, ch0, ch1, output channel).
ARB_GROUPS: Tuple[Tuple[str, str, str, str], ...] = (
    ("arbA", "io_in_11_0_0", "io_in_17_0_0", "io_out_12"),
    ("arbB", "io_in_12_0_0", "io_in_18_0_0", "io_out_13"),
)

# 35 unconnected input channels; ready is contractually constant 1 and the
# payload must not influence any output or arbitration history.
UNUSED_INPUTS: Tuple[str, ...] = (
    "io_in_22_0_0",
    "io_in_21_0_0",
    "io_in_20_0_2",
    "io_in_20_0_1",
    "io_in_20_0_0",
    "io_in_19_0_2",
    "io_in_19_0_1",
    "io_in_19_0_0",
    "io_in_18_0_2",
    "io_in_18_0_1",
    "io_in_17_0_2",
    "io_in_17_0_1",
    "io_in_10_0_0",
    "io_in_9_0_0",
    "io_in_8_0_0",
    "io_in_7_0_0",
    "io_in_6_0_0",
    "io_in_5_0_1",
    "io_in_5_0_0",
    "io_in_4_0_1",
    "io_in_4_0_0",
    "io_in_3_0_1",
    "io_in_3_0_0",
    "io_in_2_1_1",
    "io_in_2_1_0",
    "io_in_2_0_1",
    "io_in_2_0_0",
    "io_in_1_1_1",
    "io_in_1_1_0",
    "io_in_1_0_1",
    "io_in_1_0_0",
    "io_in_0_1_1",
    "io_in_0_1_0",
    "io_in_0_0_1",
    "io_in_0_0_0",
)

ALL_OUTPUTS: Tuple[str, ...] = tuple(f"io_out_{index}" for index in range(14))
PASS_INPUTS: Tuple[str, ...] = tuple(source for source, _ in PASS_ROUTES)


# ---------------------------------------------------------------------------
# Reusable semantic bin rules
# ---------------------------------------------------------------------------


def _b01() -> Dict[str, Any]:
    """Two-value control bin (invalid / valid, release / active, ...)."""
    return {"0": Bin.values(0), "1": Bin.values(1)}


def _b_addr() -> Dict[str, Any]:
    """8-bit address boundaries and the interior range (P-PASS 边界)."""
    return {"zero": Bin.values(0), "mid": Bin.range(1, 254), "max": Bin.values(255)}


def _b_rob_value() -> Dict[str, Any]:
    """8-bit ROB value boundaries and interior range."""
    return {"zero": Bin.values(0), "mid": Bin.range(1, 254), "max": Bin.values(255)}


def _b_chanel() -> Dict[str, Any]:
    """3-bit channel index: both boundaries plus the interior."""
    return {"c0": Bin.values(0), "cMid": Bin.range(1, 6), "c7": Bin.values(7)}


def _b_age_value() -> Dict[str, Any]:
    """Age key value buckets: wrap boundary, low half, high half, boundary."""
    return {
        "zero": Bin.values(0),
        "low": Bin.range(1, 127),
        "high": Bin.range(128, 254),
        "max": Bin.values(255),
    }


def _b_constant_one() -> Dict[str, Any]:
    """Contractually constant-1 ready plus a recorded illegal-0 detection bin."""
    return {"ready": Bin.values(1), "violation": Bin.illegal(Bin.values(0))}


# ---------------------------------------------------------------------------
# COV-PASS / COV-PASS-BOUNDARY
# ---------------------------------------------------------------------------


def _pass_route_definition() -> CoverGroupDef:
    """12 pass-through lanes: input valid propagated to output valid.

    Traceability: ``COV-PASS`` / ``FPR-PASS-DATA`` / ``C-PASS-DATA`` /
    ``S-PASS-ROUTE`` and ``S-PASS-DEVALID``.  The legal cross tuples encode the
    identity relation; a mismatch is reported as an unmatched sample and is
    separately compared by the environment checker.
    """
    points: List[CoverPointDef] = []
    crosses: List[CrossDef] = []
    for source, sink in PASS_ROUTES:
        in_valid = f"{source}_valid"
        out_valid = f"{sink}_valid"
        points.append(
            CoverPointDef(
                in_valid,
                _b01(),
                description="COV-PASS C-PASS-DATA S-PASS-ROUTE S-PASS-DEVALID: producer valid level, sampled at rising edge",
            )
        )
        points.append(
            CoverPointDef(
                out_valid,
                _b01(),
                description="COV-PASS C-PASS-DATA S-PASS-ROUTE S-PASS-DEVALID: pass-through output valid, sampled at rising edge",
            )
        )
        crosses.append(
            CrossDef(
                f"{sink}_propagation",
                (in_valid, out_valid),
                include=(("0", "0"), ("1", "1")),
                description=f"COV-PASS C-PASS-DATA S-PASS-ROUTE: {source} -> {sink} equal valid propagation",
            )
        )
    return CoverGroupDef(
        "pass_route",
        tuple(points),
        tuple(crosses),
        description=(
            "COV-PASS / FPR-PASS-DATA / C-PASS-DATA / S-PASS-ROUTE,S-PASS-DEVALID: "
            "12 single-source pass-through lanes, observed on real io_in_*_valid and io_out_*_valid pins"
        ),
    )


def _pass_boundary_definition() -> CoverGroupDef:
    """Boundary payload pass-through for all 12 lanes.

    Traceability: ``COV-PASS-BOUNDARY`` / ``FPR-PASS-DATA`` / ``C-PASS-DATA`` /
    ``S-PASS-BOUNDARY``.  Every output payload field keeps its full width; the
    bins separate ``addr`` 0x00/0xFF, ``chanelIdx`` 0/7 and the ROB field
    extremes required by the design specification.
    """
    points: List[CoverPointDef] = []
    for _, sink in PASS_ROUTES:
        points.extend(
            (
                CoverPointDef(
                    f"{sink}_bits_addr",
                    _b_addr(),
                    description=f"COV-PASS-BOUNDARY C-PASS-DATA S-PASS-BOUNDARY: {sink} addr[7:0] boundary pass-through",
                ),
                CoverPointDef(
                    f"{sink}_bits_robIdx_flag",
                    _b01(),
                    description=f"COV-PASS-BOUNDARY C-PASS-DATA S-PASS-BOUNDARY: {sink} robIdx_flag full-width pass-through",
                ),
                CoverPointDef(
                    f"{sink}_bits_robIdx_value",
                    _b_rob_value(),
                    description=f"COV-PASS-BOUNDARY C-PASS-DATA S-PASS-BOUNDARY: {sink} robIdx_value[7:0] boundary pass-through",
                ),
                CoverPointDef(
                    f"{sink}_bits_robIdx_isFormer",
                    _b01(),
                    description=f"COV-PASS-BOUNDARY C-PASS-DATA S-PASS-BOUNDARY: {sink} robIdx_isFormer pass-through",
                ),
                CoverPointDef(
                    f"{sink}_bits_chanelIdx",
                    _b_chanel(),
                    description=f"COV-PASS-BOUNDARY C-PASS-DATA S-PASS-BOUNDARY: {sink} chanelIdx[2:0] 0/7 boundary pass-through",
                ),
                CoverPointDef(
                    f"{sink}_bits_issueValid",
                    _b01(),
                    description=f"COV-PASS-BOUNDARY C-PASS-DATA S-PASS-BOUNDARY: {sink} issueValid pass-through (no gating assumed)",
                ),
            )
        )
    return CoverGroupDef(
        "pass_boundary",
        tuple(points),
        description=(
            "COV-PASS-BOUNDARY / FPR-PASS-DATA / C-PASS-DATA / S-PASS-BOUNDARY: "
            "all 12 pass-through lanes with addr 0x00/0xFF, chanelIdx 0/7 and ROB field boundaries observed on io_out_* pins"
        ),
    )


# ---------------------------------------------------------------------------
# COV-ARB / COV-AGE / COV-API
# ---------------------------------------------------------------------------


def _arb_select_definition() -> CoverGroupDef:
    """Two-input arbitration selection and acceptance relation.

    Traceability: ``COV-ARB`` / ``FPR-ARB-SELECT`` / ``C-ARB-SELECT`` /
    ``S-ARB-SINGLE``, ``S-ARB-DUAL-DISTINCT``, ``S-ARB-DEFAULT-PRIORITY``,
    ``S-ARB-OR-VALID``.  Only legal tuple combinations are required bins so the
    open tie case (``OPEN-TIE-01``) is not silently counted as a unique
    selection pass.
    """
    points: List[CoverPointDef] = []
    crosses: List[CrossDef] = []
    for name, ch0, ch1, sink in ARB_GROUPS:
        in0_valid, in1_valid = f"{ch0}_valid", f"{ch1}_valid"
        in0_ready, in1_ready = f"{ch0}_ready", f"{ch1}_ready"
        out_valid = f"{sink}_valid"
        points.extend(
            (
                CoverPointDef(in0_valid, _b01(), description=f"COV-ARB C-ARB-SELECT S-ARB-OR-VALID: {name} channel 0 valid"),
                CoverPointDef(in1_valid, _b01(), description=f"COV-ARB C-ARB-SELECT S-ARB-OR-VALID: {name} channel 1 valid"),
                CoverPointDef(in0_ready, _b01(), description=f"COV-ARB C-ARB-SELECT S-ACCEPT-WAIT: {name} channel 0 ready"),
                CoverPointDef(in1_ready, _b01(), description=f"COV-ARB C-ARB-SELECT S-ACCEPT-WAIT: {name} channel 1 ready"),
                CoverPointDef(out_valid, _b01(), description=f"COV-ARB C-ARB-SELECT S-ARB-OR-VALID: {name} arbitration output valid"),
            )
        )
        crosses.extend(
            (
                CrossDef(
                    f"{name}_valid_or",
                    (in0_valid, in1_valid, out_valid),
                    include=(("0", "0", "0"), ("1", "0", "1"), ("0", "1", "1"), ("1", "1", "1")),
                    description=f"COV-ARB C-ARB-SELECT S-ARB-OR-VALID: {name} output valid equals input valid OR",
                ),
                CrossDef(
                    f"{name}_ch0_accept",
                    (in0_valid, in0_ready),
                    include=(("0", "1"), ("1", "0"), ("1", "1")),
                    description=f"COV-ARB C-ARB-SELECT S-ARB-SINGLE S-ACCEPT-WAIT: {name} ch0 ready=!valid||selected",
                ),
                CrossDef(
                    f"{name}_ch1_accept",
                    (in1_valid, in1_ready),
                    include=(("0", "1"), ("1", "0"), ("1", "1")),
                    description=f"COV-ARB C-ARB-SELECT S-ARB-SINGLE S-ACCEPT-WAIT: {name} ch1 ready=!valid||selected",
                ),
                CrossDef(
                    f"{name}_single_accept",
                    (in0_valid, in1_valid, in0_ready, in1_ready),
                    include=(
                        ("0", "0", "1", "1"),
                        ("1", "0", "1", "1"),
                        ("0", "1", "1", "1"),
                        ("1", "1", "1", "0"),
                        ("1", "1", "0", "1"),
                    ),
                    description=f"COV-ARB C-ARB-SELECT S-ARB-DUAL-DISTINCT S-ARB-DEFAULT-PRIORITY S-ACCEPT-WAIT: {name} idle/single/dual exactly-one acceptance",
                ),
            )
        )
    return CoverGroupDef(
        "arb_select",
        tuple(points),
        tuple(crosses),
        description=(
            "COV-ARB / FPR-ARB-SELECT / C-ARB-SELECT / S-ARB-SINGLE,S-ARB-DUAL-DISTINCT,"
            "S-ARB-DEFAULT-PRIORITY,S-ARB-OR-VALID,S-ACCEPT-WAIT: both arbitration groups observed on real valid/ready pins"
        ),
    )


def _arb_age_definition() -> CoverGroupDef:
    """Age-key observation for both arbitration groups.

    Traceability: ``COV-AGE`` / ``FPR-ARB-AGE`` / ``C-ARB-AGE`` /
    ``S-AGE-FLAG``, ``S-AGE-VALUE``, ``S-AGE-ISFORMER``, ``S-AGE-CHANEL`` and
    ``S-AGE-PIPELINE``.  The module only records the four key relations; the
    independent age oracle that decides which request is older lives in the
    environment checker, never in this coverage module.
    """
    points: List[CoverPointDef] = []
    crosses: List[CrossDef] = []
    for name, ch0, ch1, _ in ARB_GROUPS:
        flag0, flag1 = f"{ch0}_bits_robIdx_flag", f"{ch1}_bits_robIdx_flag"
        val0, val1 = f"{ch0}_bits_robIdx_value", f"{ch1}_bits_robIdx_value"
        former0, former1 = f"{ch0}_bits_robIdx_isFormer", f"{ch1}_bits_robIdx_isFormer"
        chan0, chan1 = f"{ch0}_bits_chanelIdx", f"{ch1}_bits_chanelIdx"
        points.extend(
            (
                CoverPointDef(flag0, _b01(), description=f"COV-AGE C-ARB-AGE S-AGE-FLAG: {name} ch0 robIdx_flag"),
                CoverPointDef(flag1, _b01(), description=f"COV-AGE C-ARB-AGE S-AGE-FLAG: {name} ch1 robIdx_flag"),
                CoverPointDef(val0, _b_age_value(), description=f"COV-AGE C-ARB-AGE S-AGE-VALUE: {name} ch0 robIdx_value buckets"),
                CoverPointDef(val1, _b_age_value(), description=f"COV-AGE C-ARB-AGE S-AGE-VALUE: {name} ch1 robIdx_value buckets"),
                CoverPointDef(former0, _b01(), description=f"COV-AGE C-ARB-AGE S-AGE-ISFORMER: {name} ch0 robIdx_isFormer"),
                CoverPointDef(former1, _b01(), description=f"COV-AGE C-ARB-AGE S-AGE-ISFORMER: {name} ch1 robIdx_isFormer"),
                CoverPointDef(chan0, _b_chanel(), description=f"COV-AGE C-ARB-AGE S-AGE-CHANEL: {name} ch0 chanelIdx buckets"),
                CoverPointDef(chan1, _b_chanel(), description=f"COV-AGE C-ARB-AGE S-AGE-CHANEL: {name} ch1 chanelIdx buckets"),
            )
        )
        crosses.extend(
            (
                CrossDef(f"{name}_flag_relation", (flag0, flag1), description=f"COV-AGE C-ARB-AGE S-AGE-FLAG: {name} flag relation"),
                CrossDef(f"{name}_value_relation", (val0, val1), description=f"COV-AGE C-ARB-AGE S-AGE-VALUE: {name} value relation"),
                CrossDef(f"{name}_former_relation", (former0, former1), description=f"COV-AGE C-ARB-AGE S-AGE-ISFORMER: {name} isFormer relation"),
                CrossDef(f"{name}_chanel_relation", (chan0, chan1), description=f"COV-AGE C-ARB-AGE S-AGE-CHANEL: {name} chanelIdx relation"),
            )
        )
    return CoverGroupDef(
        "arb_age",
        tuple(points),
        tuple(crosses),
        description=(
            "COV-AGE / FPR-ARB-AGE / C-ARB-AGE / S-AGE-FLAG,S-AGE-VALUE,S-AGE-ISFORMER,"
            "S-AGE-CHANEL,S-AGE-PIPELINE: age keys observed on real input pins; independent oracle decides older"
        ),
    )


def _accept_api_definition() -> CoverGroupDef:
    """Constant ready, arbitration wait cycles and single acceptance.

    Traceability: ``COV-API`` / ``FPR-ACCEPT`` / ``C-ACCEPT`` /
    ``S-ACCEPT-WAIT``, ``S-ACCEPT-READY``.  Pass-through and unconnected ready
    are contractually constant 1; an observed 0 is recorded as an illegal hit.
    """
    points: List[CoverPointDef] = []
    crosses: List[CrossDef] = []
    for source in PASS_INPUTS:
        points.append(
            CoverPointDef(
                f"{source}_ready",
                _b_constant_one(),
                description=f"COV-API C-ACCEPT S-ACCEPT-READY: {source} pass-through ready constant 1",
            )
        )
    for name, ch0, ch1, _ in ARB_GROUPS:
        in0_valid, in1_valid = f"{ch0}_valid", f"{ch1}_valid"
        in0_ready, in1_ready = f"{ch0}_ready", f"{ch1}_ready"
        points.extend(
            (
                CoverPointDef(in0_valid, _b01(), description=f"COV-API C-ACCEPT S-ACCEPT-WAIT: {name} ch0 valid"),
                CoverPointDef(in0_ready, _b01(), description=f"COV-API C-ACCEPT S-ACCEPT-WAIT: {name} ch0 ready wait/accept"),
                CoverPointDef(in1_valid, _b01(), description=f"COV-API C-ACCEPT S-ACCEPT-WAIT: {name} ch1 valid"),
                CoverPointDef(in1_ready, _b01(), description=f"COV-API C-ACCEPT S-ACCEPT-WAIT: {name} ch1 ready wait/accept"),
            )
        )
        crosses.extend(
            (
                CrossDef(
                    f"{name}_ch0_wait",
                    (in0_valid, in0_ready),
                    include=(("1", "0"),),
                    description=f"COV-API C-ACCEPT S-ACCEPT-WAIT: {name} ch0 valid=1&ready=0 waiting cycle",
                ),
                CrossDef(
                    f"{name}_ch1_wait",
                    (in1_valid, in1_ready),
                    include=(("1", "0"),),
                    description=f"COV-API C-ACCEPT S-ACCEPT-WAIT: {name} ch1 valid=1&ready=0 waiting cycle",
                ),
            )
        )
    return CoverGroupDef(
        "accept_api",
        tuple(points),
        tuple(crosses),
        description=(
            "COV-API / FPR-ACCEPT / C-ACCEPT / S-ACCEPT-WAIT,S-ACCEPT-READY: pass-through constant ready, "
            "arbitration valid=1&ready=0 waiting cycles and single acceptance observed on real pins"
        ),
    )


# ---------------------------------------------------------------------------
# COV-RESET
# ---------------------------------------------------------------------------


def _reset_definition() -> CoverGroupDef:
    """Reset active/release combinations with pass and arbitration outputs.

    Traceability: ``COV-RESET`` / ``FPR-RESET``, ``FPR-RESET-ROB`` /
    ``C-RESET``, ``C-RESET-ROB`` / ``S-RESET-ACTIVE``, ``S-RESET-ROB``.
    Release-first/second/third cycle ordering is a temporal obligation that the
    scenario tests observe; the static bins here prove sampling covered reset
    active, release and post-release output/ready states.
    """
    points: List[CoverPointDef] = [
        CoverPointDef(
            "reset",
            {"inactive": Bin.values(0), "active": Bin.values(1)},
            description="COV-RESET C-RESET S-RESET-ACTIVE S-RESET-ROB: asynchronous reset level",
        ),
    ]
    for _, sink in PASS_ROUTES[:1]:
        points.append(
            CoverPointDef(
                f"{sink}_valid",
                _b01(),
                description=f"COV-RESET C-RESET S-RESET-ACTIVE: {sink} pass-through output during/after reset",
            )
        )
    crosses: List[CrossDef] = [
        CrossDef(
            "reset_x_pass_valid",
            ("reset", f"{PASS_ROUTES[0][1]}_valid"),
            description="COV-RESET C-RESET S-RESET-ACTIVE: pass-through propagation during reset and after release",
        )
    ]
    for name, ch0, ch1, sink in ARB_GROUPS:
        points.extend(
            (
                CoverPointDef(f"{sink}_valid", _b01(), description=f"COV-RESET C-RESET S-RESET-ACTIVE: {name} arbitration output valid during/after reset"),
                CoverPointDef(f"{ch0}_ready", _b01(), description=f"COV-RESET C-RESET-ROB S-RESET-ROB: {name} ch0 ready during/after reset"),
                CoverPointDef(f"{ch1}_ready", _b01(), description=f"COV-RESET C-RESET-ROB S-RESET-ROB: {name} ch1 ready during/after reset"),
            )
        )
        crosses.append(
            CrossDef(
                f"reset_x_{name}_valid",
                ("reset", f"{sink}_valid"),
                description=f"COV-RESET C-RESET S-RESET-ACTIVE: {name} output valid is still combinational while reset is active",
            )
        )
        crosses.append(
            CrossDef(
                f"reset_x_{name}_ready",
                ("reset", f"{ch0}_ready"),
                # ``#P-RESET`` restores the default first-input priority and
                # ``#P-ACCEPT`` defines ready=!valid||selected.  While reset is
                # active the first input is therefore always selected when it is
                # valid (and its ready is 1 when it is invalid), so the first
                # input ready is contractually always 1 during reset.  The
                # ``active x 0`` tuple is not a legal observation and is excluded
                # rather than being counted as a missing hit.
                include=(("inactive", "0"), ("inactive", "1"), ("active", "1")),
                description=f"COV-RESET C-RESET-ROB S-RESET-ROB: {name} ready relation observed across reset (contract-legal tuples only)",
            )
        )
    return CoverGroupDef(
        "reset",
        tuple(points),
        tuple(crosses),
        description=(
            "COV-RESET / FPR-RESET,FPR-RESET-ROB / C-RESET,C-RESET-ROB / "
            "S-RESET-ACTIVE,S-RESET-ROB: reset active, release and post-release outputs/ready on real pins"
        ),
    )


# ---------------------------------------------------------------------------
# COV-UNUSED
# ---------------------------------------------------------------------------


def _unused_definition() -> CoverGroupDef:
    """Unconnected input toggles and their no-side-effect obligation.

    Traceability: ``COV-UNUSED`` / ``FPR-UNUSED`` / ``C-UNUSED`` /
    ``S-UNUSED-SINGLE``, ``S-UNUSED-MULTI``.  Each of the 35 channels has an
    on/off bin and a constant-ready bin; the output valid points record that
    every output was sampled while unused inputs toggled.  The actual equality
    "outputs unchanged" is compared by the checker, not assumed from a hit.
    """
    points: List[CoverPointDef] = []
    for source in UNUSED_INPUTS:
        points.append(
            CoverPointDef(
                f"{source}_valid",
                _b01(),
                description=f"COV-UNUSED C-UNUSED S-UNUSED-SINGLE: {source} unconnected valid toggle",
            )
        )
        points.append(
            CoverPointDef(
                f"{source}_ready",
                _b_constant_one(),
                description=f"COV-UNUSED C-UNUSED S-UNUSED-SINGLE: {source} unconnected ready constant 1",
            )
        )
    for sink in ALL_OUTPUTS:
        points.append(
            CoverPointDef(
                f"{sink}_valid",
                _b01(),
                description=f"COV-UNUSED C-UNUSED S-UNUSED-SINGLE,S-UNUSED-MULTI: {sink} output valid sampled across unused toggles",
            )
        )
    multi_points = tuple(f"{source}_valid" for source in UNUSED_INPUTS[:3])
    crosses: Tuple[CrossDef, ...] = (
        CrossDef(
            "unused_multi_toggle",
            multi_points,
            include=(("0", "0", "0"), ("1", "0", "0"), ("0", "1", "0"), ("0", "0", "1"), ("1", "1", "1")),
            description="COV-UNUSED C-UNUSED S-UNUSED-MULTI: single-channel and simultaneous multi-channel toggles",
        ),
    )
    return CoverGroupDef(
        "unused",
        tuple(points),
        crosses,
        description=(
            "COV-UNUSED / FPR-UNUSED / C-UNUSED / S-UNUSED-SINGLE,S-UNUSED-MULTI: "
            "35 unconnected valid/ready pins plus all 14 output valid pins observed together"
        ),
    )


# ---------------------------------------------------------------------------
# Open / deferred observation groups (not PASS credit)
# ---------------------------------------------------------------------------


def _tie_open_definition() -> CoverGroupDef:
    """Open age-tie observation group.

    Traceability: ``C-TIE`` / ``FPR-TIE`` / ``S-TIE`` / ``OPEN-TIE-01``.
    The age keys are indistinguishable, so the current expectation is
    unconfirmed.  This group records both-ready double-hit candidates and
    merged output payloads; it is observation-only and must not be reported as
    a unique-selection PASS.
    """
    points: List[CoverPointDef] = []
    crosses: List[CrossDef] = []
    for name, ch0, ch1, sink in ARB_GROUPS:
        in0_valid, in1_valid = f"{ch0}_valid", f"{ch1}_valid"
        in0_ready, in1_ready = f"{ch0}_ready", f"{ch1}_ready"
        points.extend(
            (
                CoverPointDef(in0_valid, _b01(), description=f"C-TIE OPEN-TIE-01 S-TIE: {name} ch0 valid"),
                CoverPointDef(in1_valid, _b01(), description=f"C-TIE OPEN-TIE-01 S-TIE: {name} ch1 valid"),
                CoverPointDef(in0_ready, _b01(), description=f"C-TIE OPEN-TIE-01 S-TIE: {name} ch0 ready (double-hit candidate)"),
                CoverPointDef(in1_ready, _b01(), description=f"C-TIE OPEN-TIE-01 S-TIE: {name} ch1 ready (double-hit candidate)"),
                CoverPointDef(f"{sink}_bits_addr", _b_addr(), description=f"C-TIE OPEN-TIE-01 S-TIE: {name} merged output addr observation"),
                CoverPointDef(f"{sink}_bits_robIdx_value", _b_rob_value(), description=f"C-TIE OPEN-TIE-01 S-TIE: {name} merged output robIdx_value observation"),
            )
        )
        crosses.append(
            CrossDef(
                f"{name}_tie_both_valid",
                (in0_valid, in1_valid, in0_ready, in1_ready),
                # The confirmed ``FPR-ARB-SELECT`` contract requires exactly one
                # ready for a dual-valid pair; the shared checker rejects a
                # double-ready edge as a mismatch.  A ``(1,1,1,1)`` double-ready
                # would therefore be a FAIL, not a passing observation, and can
                # only arise from the unconfirmed ``OPEN-TIE-01`` tie semantics.
                # Keep the two contract-legal unique-selection tuples here; the
                # double-hit stays an open observation owned by the tie owner.
                include=(("1", "1", "1", "0"), ("1", "1", "0", "1")),
                description=f"C-TIE OPEN-TIE-01 S-TIE: {name} both-valid unique-selection observation; double-ready is open/never a passing hit",
            )
        )
    return CoverGroupDef(
        "tie_open",
        tuple(points),
        tuple(crosses),
        goal=0.0,
        description=(
            "OBSERVATION-ONLY: C-TIE / FPR-TIE / S-TIE / OPEN-TIE-01: age-key tie double-ready and merged payload "
            "candidates on real pins; expectation unconfirmed, never counted as unique-selection PASS"
        ),
    )


def _reset_order_open_definition() -> CoverGroupDef:
    """Open reset-release ordering observation group.

    Traceability: ``C-RESET-ORDER`` / ``FPR-RESET-ORDER`` /
    ``S-RESET-ORDER`` / ``OPEN-RESET-ORDER-01``.  First/second release cycles
    are a temporal obligation; these static bins record reset/release phases
    and output/ready states so the scenario test can attach cycle ordering.
    """
    points: List[CoverPointDef] = [
        CoverPointDef(
            "reset",
            {"inactive": Bin.values(0), "active": Bin.values(1)},
            description="C-RESET-ORDER OPEN-RESET-ORDER-01 S-RESET-ORDER: reset level at release-first/second/third observation",
        )
    ]
    crosses: List[CrossDef] = []
    for name, ch0, ch1, sink in ARB_GROUPS:
        points.extend(
            (
                CoverPointDef(f"{sink}_valid", _b01(), description=f"C-RESET-ORDER OPEN-RESET-ORDER-01 S-RESET-ORDER: {name} output valid across release cycles"),
                CoverPointDef(f"{ch0}_ready", _b01(), description=f"C-RESET-ORDER OPEN-RESET-ORDER-01 S-RESET-ORDER: {name} ch0 ready across release cycles"),
                CoverPointDef(f"{ch1}_ready", _b01(), description=f"C-RESET-ORDER OPEN-RESET-ORDER-01 S-RESET-ORDER: {name} ch1 ready across release cycles"),
            )
        )
        crosses.append(
            CrossDef(
                f"{name}_release_valid",
                ("reset", f"{sink}_valid"),
                description=f"C-RESET-ORDER OPEN-RESET-ORDER-01 S-RESET-ORDER: {name} reset/release x output valid observation",
            )
        )
        crosses.append(
            CrossDef(
                f"{name}_release_ready",
                ("reset", f"{ch0}_ready"),
                # Same contract argument as the functional reset group: the
                # default first-input priority restored by reset keeps the first
                # input ready at 1 while reset is active, so ``active x 0`` is not
                # a legal observation.
                include=(("inactive", "0"), ("inactive", "1"), ("active", "1")),
                description=f"C-RESET-ORDER OPEN-RESET-ORDER-01 S-RESET-ORDER: {name} reset/release x ready observation (contract-legal tuples only)",
            )
        )
    return CoverGroupDef(
        "reset_order_open",
        tuple(points),
        tuple(crosses),
        goal=0.0,
        description=(
            "OBSERVATION-ONLY: C-RESET-ORDER / FPR-RESET-ORDER / S-RESET-ORDER / OPEN-RESET-ORDER-01: "
            "reset release phase and output/ready observation; first-two-cycle order unconfirmed, not PASS"
        ),
    )


def _stable_open_definition() -> CoverGroupDef:
    """Open producer-hold observation group.

    Traceability: ``C-STABLE`` / ``FPR-STABLE`` / ``S-STABLE`` /
    ``OPEN-STABLE-01``.  Holding unselected payload is a producer obligation;
    these bins record waiting cycles and both-channel payload pairs so the
    scenario test can compare stability; they are not a DUT PASS criterion.
    """
    points: List[CoverPointDef] = []
    crosses: List[CrossDef] = []
    for name, ch0, ch1, _ in ARB_GROUPS:
        in0_valid, in1_valid = f"{ch0}_valid", f"{ch1}_valid"
        in0_ready, in1_ready = f"{ch0}_ready", f"{ch1}_ready"
        addr0, addr1 = f"{ch0}_bits_addr", f"{ch1}_bits_addr"
        value0, value1 = f"{ch0}_bits_robIdx_value", f"{ch1}_bits_robIdx_value"
        points.extend(
            (
                CoverPointDef(in0_valid, _b01(), description=f"C-STABLE OPEN-STABLE-01 S-STABLE: {name} ch0 held valid"),
                CoverPointDef(in1_valid, _b01(), description=f"C-STABLE OPEN-STABLE-01 S-STABLE: {name} ch1 held valid"),
                CoverPointDef(in0_ready, _b01(), description=f"C-STABLE OPEN-STABLE-01 S-STABLE: {name} ch0 wait/accept"),
                CoverPointDef(in1_ready, _b01(), description=f"C-STABLE OPEN-STABLE-01 S-STABLE: {name} ch1 wait/accept"),
                CoverPointDef(addr0, _b_addr(), description=f"C-STABLE OPEN-STABLE-01 S-STABLE: {name} ch0 held addr"),
                CoverPointDef(addr1, _b_addr(), description=f"C-STABLE OPEN-STABLE-01 S-STABLE: {name} ch1 held addr"),
                CoverPointDef(value0, _b_rob_value(), description=f"C-STABLE OPEN-STABLE-01 S-STABLE: {name} ch0 held robIdx_value"),
                CoverPointDef(value1, _b_rob_value(), description=f"C-STABLE OPEN-STABLE-01 S-STABLE: {name} ch1 held robIdx_value"),
            )
        )
        crosses.extend(
            (
                CrossDef(
                    f"{name}_hold_wait0",
                    (in0_valid, in0_ready),
                    include=(("1", "0"),),
                    description=f"C-STABLE OPEN-STABLE-01 S-STABLE: {name} ch0 unselected valid=1&ready=0 hold observation",
                ),
                CrossDef(
                    f"{name}_hold_wait1",
                    (in1_valid, in1_ready),
                    include=(("1", "0"),),
                    description=f"C-STABLE OPEN-STABLE-01 S-STABLE: {name} ch1 unselected valid=1&ready=0 hold observation",
                ),
                CrossDef(
                    f"{name}_payload_pair",
                    (addr0, addr1),
                    description=f"C-STABLE OPEN-STABLE-01 S-STABLE: {name} both-channel payload pair during wait observation",
                ),
            )
        )
    return CoverGroupDef(
        "stable_open",
        tuple(points),
        tuple(crosses),
        goal=0.0,
        description=(
            "OBSERVATION-ONLY: C-STABLE / FPR-STABLE / S-STABLE / OPEN-STABLE-01: waiting cycles and held payload pairs; "
            "producer hold rule unconfirmed, not a DUT PASS criterion"
        ),
    )


def _unused_intent_open_definition() -> CoverGroupDef:
    """Open unused-channel tie-off/misconnection observation group.

    Traceability: ``C-UNUSED-INTENT`` / ``FPR-UNUSED-INTENT`` /
    ``S-UNUSED-INTENT`` / ``OPEN-UNUSED-01``.  Three representative channels
    (first, middle, last of the unconnected set) record misdriven-valid and
    constant-ready observations; the integration intent is unconfirmed.
    """
    sample_sources = (UNUSED_INPUTS[0], UNUSED_INPUTS[len(UNUSED_INPUTS) // 2], UNUSED_INPUTS[-1])
    points: List[CoverPointDef] = []
    for source in sample_sources:
        points.append(
            CoverPointDef(
                f"{source}_valid",
                _b01(),
                description=f"C-UNUSED-INTENT OPEN-UNUSED-01 S-UNUSED-INTENT: {source} misdriven valid observation",
            )
        )
        points.append(
            CoverPointDef(
                f"{source}_ready",
                _b_constant_one(),
                description=f"C-UNUSED-INTENT OPEN-UNUSED-01 S-UNUSED-INTENT: {source} constant ready observation",
            )
        )
    for sink in ALL_OUTPUTS[:2]:
        points.append(
            CoverPointDef(
                f"{sink}_valid",
                _b01(),
                description=f"C-UNUSED-INTENT OPEN-UNUSED-01 S-UNUSED-INTENT: {sink} output side-effect observation",
            )
        )
    crosses: Tuple[CrossDef, ...] = (
        CrossDef(
            "unused_intent_multi",
            tuple(f"{source}_valid" for source in sample_sources),
            include=(("0", "0", "0"), ("1", "0", "0"), ("0", "1", "0"), ("0", "0", "1"), ("1", "1", "1")),
            description="C-UNUSED-INTENT OPEN-UNUSED-01 S-UNUSED-INTENT: multi-channel misdrive observation",
        ),
    )
    return CoverGroupDef(
        "unused_intent_open",
        tuple(points),
        crosses,
        goal=0.0,
        description=(
            "OBSERVATION-ONLY: C-UNUSED-INTENT / FPR-UNUSED-INTENT / S-UNUSED-INTENT / OPEN-UNUSED-01: "
            "representative unused-channel misdrive and constant ready observation; tie-off intent unconfirmed, not PASS"
        ),
    )


# ---------------------------------------------------------------------------
# Auxiliary self-check group (excluded from the functional coverage JSON)
# ---------------------------------------------------------------------------


SELF_CHECK_DEF = CoverGroupDef(
    "selfcheck",
    (
        CoverPointDef(
            "io_out_0_valid",
            _b01(),
            description="C-PASS-DATA local self-check only: pass-through output valid",
        ),
        CoverPointDef(
            "io_out_0_bits_addr",
            _b_addr(),
            description="C-PASS-DATA local self-check only: pass-through address boundary",
        ),
    ),
    description="Auxiliary capture=False group for local sampling assertions; excluded from the formal functional coverage JSON",
)


# ---------------------------------------------------------------------------
# Registry and sampling path
# ---------------------------------------------------------------------------

FUNCTIONAL_GROUP_DEFS: Tuple[CoverGroupDef, ...] = (
    _pass_route_definition(),
    _pass_boundary_definition(),
    _arb_select_definition(),
    _arb_age_definition(),
    _accept_api_definition(),
    _reset_definition(),
    _unused_definition(),
)

# Open/deferred observations required to be instrumented but explicitly not
# part of the confirmed functional PASS targets (design spec "退出约定").
OBSERVATION_GROUP_DEFS: Tuple[CoverGroupDef, ...] = (
    _tie_open_definition(),
    _reset_order_open_definition(),
    _stable_open_definition(),
    _unused_intent_open_definition(),
)

FORMAL_GROUP_DEFS: Tuple[CoverGroupDef, ...] = FUNCTIONAL_GROUP_DEFS + OBSERVATION_GROUP_DEFS


COVERAGE_TRACEABILITY: Mapping[str, Mapping[str, Sequence[str]]] = {
    "COV-PASS": {
        "requirement": ("FPR-PASS-DATA",),
        "checkpoints": ("C-PASS-DATA",),
        "scenarios": ("S-PASS-ROUTE", "S-PASS-DEVALID"),
        "groups": ("fprf.pass_route",),
    },
    "COV-PASS-BOUNDARY": {
        "requirement": ("FPR-PASS-DATA",),
        "checkpoints": ("C-PASS-DATA",),
        "scenarios": ("S-PASS-BOUNDARY",),
        "groups": ("fprf.pass_boundary",),
    },
    "COV-ARB": {
        "requirement": ("FPR-ARB-SELECT",),
        "checkpoints": ("C-ARB-SELECT",),
        "scenarios": (
            "S-ARB-SINGLE",
            "S-ARB-DUAL-DISTINCT",
            "S-ARB-DEFAULT-PRIORITY",
            "S-ARB-OR-VALID",
        ),
        "groups": ("fprf.arb_select",),
    },
    "COV-AGE": {
        "requirement": ("FPR-ARB-AGE",),
        "checkpoints": ("C-ARB-AGE",),
        "scenarios": (
            "S-AGE-FLAG",
            "S-AGE-VALUE",
            "S-AGE-ISFORMER",
            "S-AGE-CHANEL",
            "S-AGE-PIPELINE",
        ),
        "groups": ("fprf.arb_age",),
    },
    "COV-API": {
        "requirement": ("FPR-ACCEPT",),
        "checkpoints": ("C-ACCEPT",),
        "scenarios": ("S-ACCEPT-WAIT", "S-ACCEPT-READY"),
        "groups": ("fprf.accept_api",),
    },
    "COV-RESET": {
        "requirement": ("FPR-RESET", "FPR-RESET-ROB"),
        "checkpoints": ("C-RESET", "C-RESET-ROB"),
        "scenarios": ("S-RESET-ACTIVE", "S-RESET-ROB"),
        "groups": ("fprf.reset",),
    },
    "COV-UNUSED": {
        "requirement": ("FPR-UNUSED",),
        "checkpoints": ("C-UNUSED",),
        "scenarios": ("S-UNUSED-SINGLE", "S-UNUSED-MULTI"),
        "groups": ("fprf.unused",),
    },
}

# Open checkpoints are instrumented for observation but never counted as a
# functional PASS target.  Their scenarios stay in DEFERRED_SCENARIOS.
OPEN_TRACEABILITY: Mapping[str, Mapping[str, Sequence[str]]] = {
    "C-TIE": {
        "requirement": ("FPR-TIE",),
        "scenarios": ("S-TIE",),
        "groups": ("fprf.tie_open",),
        "open_item": ("OPEN-TIE-01",),
    },
    "C-RESET-ORDER": {
        "requirement": ("FPR-RESET-ORDER",),
        "scenarios": ("S-RESET-ORDER",),
        "groups": ("fprf.reset_order_open",),
        "open_item": ("OPEN-RESET-ORDER-01",),
    },
    "C-STABLE": {
        "requirement": ("FPR-STABLE",),
        "scenarios": ("S-STABLE",),
        "groups": ("fprf.stable_open",),
        "open_item": ("OPEN-STABLE-01",),
    },
    "C-UNUSED-INTENT": {
        "requirement": ("FPR-UNUSED-INTENT",),
        "scenarios": ("S-UNUSED-INTENT",),
        "groups": ("fprf.unused_intent_open",),
        "open_item": ("OPEN-UNUSED-01",),
    },
}

# All 11 design-spec checkpoints must be instrumented.  The first 7 are
# confirmed functional targets; the last 4 are open observation-only checks.
REQUIRED_CHECKPOINTS: Tuple[str, ...] = (
    "C-PASS-DATA",
    "C-ARB-SELECT",
    "C-ARB-AGE",
    "C-ACCEPT",
    "C-RESET",
    "C-RESET-ROB",
    "C-UNUSED",
    "C-UNUSED-INTENT",
    "C-TIE",
    "C-RESET-ORDER",
    "C-STABLE",
)

DEFERRED_SCENARIOS: Tuple[str, ...] = (
    "S-UNUSED-INTENT",
    "S-TIE",
    "S-RESET-ORDER",
    "S-STABLE",
)

OUT_OF_DOMAIN_SCENARIOS: Tuple[str, ...] = (
    "S-NA-ERROR-DOMAIN",
    "S-OOD-OUTPUT-BACKPRESSURE",
    "S-OOD-UPSTREAM-ORDER",
)

# Sampling / comparison contract per formal covergroup.  Coverage only records
# that a legal stimulus reached the sampling phase; the independent comparison
# stays in the environment checker named here.  A bin hit is never a PASS.
COVERAGE_CHECK_CONTRACT: Mapping[str, Mapping[str, Any]] = {
    "fprf.pass_route": {
        "requirement": "FPR-PASS-DATA",
        "checkpoints": ("C-PASS-DATA",),
        "scenarios": ("S-PASS-ROUTE", "S-PASS-DEVALID"),
        "legal_stimulus": "producer drives io_in_13_0_0..io_in_16_0_2 valid/6 payload fields, other channels invalid, reset released",
        "sampling_phase": "RisingEdge(dut.clock) on real io_in_*_valid and io_out_*_valid pins",
        "valid_condition": "no X/Z on enabled inputs; combinational propagation settled before the edge",
        "comparison_owner": "environment pass checker compares input snapshot to output 7 fields per C-PASS-DATA",
        "completion": "all 12 lanes observed at least once; idle lanes output valid=0; no outstanding request",
    },
    "fprf.pass_boundary": {
        "requirement": "FPR-PASS-DATA",
        "checkpoints": ("C-PASS-DATA",),
        "scenarios": ("S-PASS-BOUNDARY",),
        "legal_stimulus": "drive addr 0x00/0xFF, chanelIdx 0/7, robIdx flag/value/isFormer extremes and issueValid 0/1 on pass-through lanes",
        "sampling_phase": "RisingEdge(dut.clock) on real io_out_* payload pins",
        "valid_condition": "only the observed lane changes; other lanes keep distinguishable values; input valid=1",
        "comparison_owner": "environment pass checker compares full-width payload fields, including boundary preservation",
        "completion": "addr 0x00/0xFF and chanelIdx 0/7 each observed at least once per lane boundary run",
    },
    "fprf.arb_select": {
        "requirement": "FPR-ARB-SELECT",
        "checkpoints": ("C-ARB-SELECT",),
        "scenarios": ("S-ARB-SINGLE", "S-ARB-DUAL-DISTINCT", "S-ARB-DEFAULT-PRIORITY", "S-ARB-OR-VALID"),
        "legal_stimulus": "drive arbA/arbB ch0/ch1 valid with distinguishable age keys; unselected producer holds valid/payload",
        "sampling_phase": "RisingEdge(dut.clock) on real arbitration input valid/ready and output valid pins",
        "valid_condition": "reset released; only legal ready/valid tuples; duplicate source consumes are not treated as pass",
        "comparison_owner": "environment arbitration checker uses independent age key and exact-one-accept rule",
        "completion": "each group covers idle/single/dual-distinct/default-priority and wait cycles; every accepted request consumed once",
    },
    "fprf.arb_age": {
        "requirement": "FPR-ARB-AGE",
        "checkpoints": ("C-ARB-AGE",),
        "scenarios": ("S-AGE-FLAG", "S-AGE-VALUE", "S-AGE-ISFORMER", "S-AGE-CHANEL", "S-AGE-PIPELINE"),
        "legal_stimulus": "hold dual-valid requests for two cycles; vary one age key at a time (flag, value, isFormer, chanelIdx)",
        "sampling_phase": "RisingEdge(dut.clock) on real robIdx/chanelIdx input pins and arbitration ready/output pins",
        "valid_condition": "dual valid with a distinguishable key; history established before judging age order",
        "comparison_owner": "environment age oracle derives older request from input history, never from DUT priority registers",
        "completion": "four age keys checked per group; older accepted first, newer later; all requests settled or explicitly held",
    },
    "fprf.accept_api": {
        "requirement": "FPR-ACCEPT",
        "checkpoints": ("C-ACCEPT",),
        "scenarios": ("S-ACCEPT-WAIT", "S-ACCEPT-READY"),
        "legal_stimulus": "drive pass-through and unconnected inputs valid=0/1; create dual-valid arbitration wait with selected producer active",
        "sampling_phase": "RisingEdge(dut.clock) on real input ready and output valid pins",
        "valid_condition": "ready relation is combinational; producer holds an unselected valid request",
        "comparison_owner": "environment acceptance checker verifies ready=!valid||selected and exactly-once acceptance",
        "completion": "both arbitration groups observe valid=1&ready=0 waiting cycles; pass/unused ready checked in three arbitration states",
    },
    "fprf.reset": {
        "requirement": "FPR-RESET",
        "checkpoints": ("C-RESET", "C-RESET-ROB"),
        "scenarios": ("S-RESET-ACTIVE", "S-RESET-ROB"),
        "legal_stimulus": "build dual-valid history, assert async reset, keep arbitration and at least one pass-through request active, then release",
        "sampling_phase": "RisingEdge(dut.clock) during reset active and at release first/second/third cycles",
        "valid_condition": "reset release edge externally synchronized to clock; pass-through input remains driven",
        "comparison_owner": "environment reset checker verifies valid-history clear, default priority and unchanged pass-through",
        "completion": "reset active, release first cycle and later cycles observed; ROB/channel retained-history sample recorded separately",
    },
    "fprf.unused": {
        "requirement": "FPR-UNUSED",
        "checkpoints": ("C-UNUSED",),
        "scenarios": ("S-UNUSED-SINGLE", "S-UNUSED-MULTI"),
        "legal_stimulus": "toggle each of 35 unconnected inputs valid/payload once and simultaneously toggle a multi-channel subset while arbitration is active",
        "sampling_phase": "RisingEdge(dut.clock) on real unconnected valid/ready pins and all 14 output pins",
        "valid_condition": "reset released; arbitration history active; only unconnected channels change",
        "comparison_owner": "environment unused checker compares all 14 outputs and arbitration ready/output before and after the toggle",
        "completion": "all 35 channels toggled once, one multi-channel toggle checked, outputs unchanged and unconnected ready constant 1",
    },
    "fprf.tie_open": {
        "requirement": "FPR-TIE",
        "checkpoints": ("C-TIE",),
        "scenarios": ("S-TIE",),
        "legal_stimulus": "hold dual-valid with indistinguishable age keys for the next cycle",
        "sampling_phase": "RisingEdge(dut.clock) on real arbitration valid/ready and merged output payload pins",
        "valid_condition": "open expectation: observation only, not a unique-selection pass or fail",
        "comparison_owner": "no confirmed oracle; observation recorded for OPEN-TIE-01 owner confirmation",
        "completion": "observation only; never closes or counts as PASS before the owner confirms tie semantics",
    },
    "fprf.reset_order_open": {
        "requirement": "FPR-RESET-ORDER",
        "checkpoints": ("C-RESET-ORDER",),
        "scenarios": ("S-RESET-ORDER",),
        "legal_stimulus": "inject dual-valid requests immediately after reset release or idle",
        "sampling_phase": "RisingEdge(dut.clock) at release first/second/third cycles on real ready/output pins",
        "valid_condition": "open expectation: record first-two-cycle default order without judging it",
        "comparison_owner": "no confirmed oracle; observation recorded for OPEN-RESET-ORDER-01 owner confirmation",
        "completion": "observation only; never counts as PASS before the reset-order owner confirms expectations",
    },
    "fprf.stable_open": {
        "requirement": "FPR-STABLE",
        "checkpoints": ("C-STABLE",),
        "scenarios": ("S-STABLE",),
        "legal_stimulus": "keep an unselected valid request with stable payload and inject a new request inside the two-cycle window",
        "sampling_phase": "RisingEdge(dut.clock) on real arbitration valid/ready and input payload pins",
        "valid_condition": "open producer-hold assumption: observation only, not a DUT pass/fail criterion",
        "comparison_owner": "no confirmed oracle; observation recorded for OPEN-STABLE-01 producer-hold confirmation",
        "completion": "observation only; never counts as PASS before the producer-hold rule is confirmed",
    },
    "fprf.unused_intent_open": {
        "requirement": "FPR-UNUSED-INTENT",
        "checkpoints": ("C-UNUSED-INTENT",),
        "scenarios": ("S-UNUSED-INTENT",),
        "legal_stimulus": "misdrive representative unconnected channels and observe ready/output side effects",
        "sampling_phase": "RisingEdge(dut.clock) on real unconnected valid/ready and output valid pins",
        "valid_condition": "open tie-off intent: observation only, no error indication contract exists",
        "comparison_owner": "no confirmed oracle; observation recorded for OPEN-UNUSED-01 integrator confirmation",
        "completion": "observation only; never counts as PASS before tie-off/misconnection intent is confirmed",
    },
}

COVERAGE_MODEL_NOTES: Mapping[str, str] = {
    "functional_goal": "confirmed COV-* groups use goal=100.0; gaps must be reported, not deleted or lowered",
    "open_goal": "C-TIE/C-RESET-ORDER/C-STABLE/C-UNUSED-INTENT groups use goal=0.0 and are observation-only, never PASS credit",
    "weights": "all cover points keep the default weight=1; no weight is used to hide a hard bin",
    "ignore": "no normal bin is ignored; unconnected/pass-through ready only records an illegal-0 detection bin",
    "crosses": "cross include lists enumerate only contract-legal tuple combinations; unmatched samples are not converted into hits",
    "sampling": "every formal point source is a real native DUT pin named by the point source; RisingEdge(dut.clock) is the sampling phase",
    "comparison": "coverage records reached observations; independent field/age/reset comparison stays in the environment checker",
}


def _group_instance_prefix() -> str:
    return "fprf"


def _bind_definition(
    definition: CoverGroupDef,
    dut: Any,
    *,
    capture: bool = True,
    clock: Any = None,
) -> CoverGroup:
    """Instantiate one definition and bind it to the real DUT pins.

    Every cover point is sampled by the exact signal named by its ``source``;
    the source defaults to the point name, which is the native DUT pin name.
    ``clock`` must be the ``Execution`` backend XClock so the sampling phase
    belongs to that backend; the raw ``dut.clock`` pin is not the same object
    and coverage rejects it even when it is a registered clock pin.
    """
    fields: Dict[str, Any] = {}
    for point in definition.points:
        source = point.source or point.name
        if not hasattr(dut, source):
            raise AttributeError(f"coverage point {point.name!r} requires missing DUT signal {source!r}")
        fields[source] = getattr(dut, source)
    group = definition.instantiate(
        f"{_group_instance_prefix()}.{definition.name}",
        capture=capture,
        illegal_policy="record",
    )
    sample_clock = dut.clock if clock is None else clock
    group.bind(trigger=RisingEdge(sample_clock), fields=fields, strategy="auto")
    return group


def formal_coverage_groups(dut: Any, clock: Any = None) -> List[CoverGroup]:
    """Return the real-pin formal coverage groups for one DUT instance."""
    return [
        _bind_definition(definition, dut, capture=True, clock=clock)
        for definition in FORMAL_GROUP_DEFS
    ]


def functional_execution(backend: Any, dut: Any) -> Execution:
    """Build the managed Execution whose formal groups sample real DUT pins."""
    return Execution(backend, coverage=formal_coverage_groups(dut, clock=backend.clock))


def self_check_group(dut: Any, clock: Any = None) -> CoverGroup:
    """Return the auxiliary capture=False group used for local assertions."""
    return _bind_definition(SELF_CHECK_DEF, dut, capture=False, clock=clock)


def self_check_execution(backend: Any, dut: Any) -> Execution:
    """Execution carrying only the auxiliary self-check group."""
    return Execution(backend, coverage=[self_check_group(dut, clock=backend.clock)])


# ---------------------------------------------------------------------------
# Executable consistency self-check
# ---------------------------------------------------------------------------


def _definition_names() -> Dict[str, CoverGroupDef]:
    return {definition.name: definition for definition in FORMAL_GROUP_DEFS}


def coverage_contract_errors() -> List[str]:
    """Check the per-group sampling/comparison contract record.

    This proves that legal stimulus, sampling phase, valid condition,
    comparison owner and completion are all named, not that they ran.
    """
    errors: List[str] = []
    instances = {f"{_group_instance_prefix()}.{definition.name}" for definition in FORMAL_GROUP_DEFS}
    missing = instances - set(COVERAGE_CHECK_CONTRACT)
    if missing:
        errors.append(f"covergroups missing sampling/comparison contract: {sorted(missing)}")
    extra = set(COVERAGE_CHECK_CONTRACT) - instances
    if extra:
        errors.append(f"sampling/comparison contract references unknown groups: {sorted(extra)}")
    required_fields = (
        "requirement",
        "checkpoints",
        "scenarios",
        "legal_stimulus",
        "sampling_phase",
        "valid_condition",
        "comparison_owner",
        "completion",
    )
    for instance, contract in COVERAGE_CHECK_CONTRACT.items():
        for key in required_fields:
            if not contract.get(key):
                errors.append(f"contract {instance} has empty {key}")
        for scenario in contract.get("scenarios", ()):
            if scenario in OUT_OF_DOMAIN_SCENARIOS:
                errors.append(f"contract {instance} must not claim out-of-domain scenario {scenario}")
    for key in ("functional_goal", "open_goal", "weights", "ignore", "crosses", "sampling", "comparison"):
        if not COVERAGE_MODEL_NOTES.get(key):
            errors.append(f"coverage model note {key} is missing")
    return errors


def _check_trace_entry(
    errors: List[str],
    by_name: Mapping[str, CoverGroupDef],
    entry_id: str,
    entry: Mapping[str, Sequence[str]],
    *,
    required_keys: Sequence[str],
) -> None:
    for key in required_keys:
        if not entry.get(key):
            errors.append(f"{entry_id} has empty {key}")
    group_names = [name.split(".", 1)[1] for name in entry.get("groups", ()) if "." in name]
    for group_name in group_names:
        definition = by_name.get(group_name)
        if definition is None:
            continue
        description = definition.description
        if entry_id not in description:
            errors.append(f"group {group_name} description does not carry {entry_id}")
        for checkpoint in entry.get("checkpoints", ()):
            if checkpoint not in description:
                errors.append(f"group {group_name} description does not carry checkpoint {checkpoint}")
        for scenario in entry.get("scenarios", ()):
            if scenario not in description:
                errors.append(f"group {group_name} description does not carry scenario {scenario}")
        for open_item in entry.get("open_item", ()):
            if open_item not in description:
                errors.append(f"group {group_name} description does not carry open item {open_item}")


def consistency_errors() -> List[str]:
    """Return traceability/schema errors for the coverage model.

    This only checks that requirements, checkpoints, scenarios, groups and
    sample points are wired consistently.  It is not a functional proof.
    """
    errors: List[str] = []
    by_name = _definition_names()
    if len(by_name) != len(FORMAL_GROUP_DEFS):
        errors.append("duplicate formal covergroup definition name")

    functional_groups = {f"{_group_instance_prefix()}.{definition.name}" for definition in FUNCTIONAL_GROUP_DEFS}
    observation_groups = {f"{_group_instance_prefix()}.{definition.name}" for definition in OBSERVATION_GROUP_DEFS}
    listed_functional = {name for entry in COVERAGE_TRACEABILITY.values() for name in entry["groups"]}
    listed_observation = {name for entry in OPEN_TRACEABILITY.values() for name in entry["groups"]}
    for label, listed, expected in (
        ("functional", listed_functional, functional_groups),
        ("observation", listed_observation, observation_groups),
    ):
        missing = listed - expected
        if missing:
            errors.append(f"{label} traceability references missing groups: {sorted(missing)}")
        uncovered = expected - listed
        if uncovered:
            errors.append(f"{label} groups missing traceability: {sorted(uncovered)}")

    for cover_id, entry in COVERAGE_TRACEABILITY.items():
        _check_trace_entry(
            errors,
            by_name,
            cover_id,
            entry,
            required_keys=("requirement", "checkpoints", "scenarios", "groups"),
        )

    for checkpoint, entry in OPEN_TRACEABILITY.items():
        _check_trace_entry(
            errors,
            by_name,
            checkpoint,
            entry,
            required_keys=("requirement", "scenarios", "groups", "open_item"),
        )
        for scenario in entry.get("scenarios", ()):
            if scenario not in DEFERRED_SCENARIOS:
                errors.append(f"open checkpoint {checkpoint} scenario {scenario} must stay deferred")

    all_descriptions = "\n".join(definition.description for definition in FORMAL_GROUP_DEFS)
    for checkpoint in REQUIRED_CHECKPOINTS:
        if checkpoint not in all_descriptions:
            errors.append(f"required checkpoint {checkpoint} is not instrumented in any covergroup description")

    errors.extend(coverage_contract_errors())

    for definition in FORMAL_GROUP_DEFS:
        if not definition.points:
            errors.append(f"group {definition.name} has no cover points")
            continue
        sources = {point.source or point.name for point in definition.points}
        names = {point.name for point in definition.points}
        for point in definition.points:
            if not point.bins:
                errors.append(f"point {definition.name}.{point.name} has no bins")
        for cross in definition.crosses:
            for referenced in cross.points:
                if referenced not in names:
                    errors.append(f"cross {definition.name}.{cross.name} references missing point {referenced}")
        if len(sources) != len(names):
            errors.append(f"group {definition.name} mixes duplicate/mismatched point sources")

    assigned = {scenario for entry in COVERAGE_TRACEABILITY.values() for scenario in entry["scenarios"]}
    for scenario in DEFERRED_SCENARIOS:
        if scenario in assigned:
            errors.append(f"deferred scenario {scenario} must not be counted as a coverage pass")
    for scenario in OUT_OF_DOMAIN_SCENARIOS:
        if scenario in assigned:
            errors.append(f"out-of-domain scenario {scenario} must not be counted as functional coverage")
    return errors


def assert_consistency() -> None:
    """Raise AssertionError when the coverage model is internally inconsistent."""
    errors = consistency_errors()
    if errors:
        raise AssertionError("coverage consistency errors:\n- " + "\n- ".join(errors))


def missing_dut_signals(dut: Any) -> List[str]:
    """Return coverage point sources that are not present on the given DUT."""
    required = set()
    for definition in FORMAL_GROUP_DEFS + (SELF_CHECK_DEF,):
        for point in definition.points:
            required.add(point.source or point.name)
    return sorted(source for source in required if not hasattr(dut, source))


__all__ = [
    "PASS_ROUTES",
    "ARB_GROUPS",
    "UNUSED_INPUTS",
    "ALL_OUTPUTS",
    "FUNCTIONAL_GROUP_DEFS",
    "OBSERVATION_GROUP_DEFS",
    "FORMAL_GROUP_DEFS",
    "SELF_CHECK_DEF",
    "COVERAGE_TRACEABILITY",
    "OPEN_TRACEABILITY",
    "COVERAGE_CHECK_CONTRACT",
    "COVERAGE_MODEL_NOTES",
    "REQUIRED_CHECKPOINTS",
    "DEFERRED_SCENARIOS",
    "OUT_OF_DOMAIN_SCENARIOS",
    "formal_coverage_groups",
    "functional_execution",
    "self_check_group",
    "self_check_execution",
    "consistency_errors",
    "assert_consistency",
    "missing_dut_signals",
]
