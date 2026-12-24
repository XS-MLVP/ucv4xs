"""Functional coverage model for the FusionDecoder DUT.

The model follows the reviewed design and verification contracts in
``docs/spec/design/FusionDecoder.md`` and ``docs/spec/verification/FusionDecoder.md``.
Each formal group is tied to a behaviour family, its requirements and checkpoints.
Signal-level groups bind real DUT pins at the rising edge.  Transaction-level
groups are sampled from a monitor snapshot in the single consumer path, because
the fields require identity matching, previous-cycle history or response
classification.  The auxiliary self-check group is isolated with ``capture=False``.

Checkpoint IDs are kept verbatim in ``description`` strings so that the batch
check can reconcile the coverage definitions with the design contract.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, RisingEdge


# ---------------------------------------------------------------------------
# Traceability tables
# ---------------------------------------------------------------------------

GROUP_TRACEABILITY = {
    "G-ACCEPT-SIGNALS": {
        "requirements": ("R-ACCEPT", "R-CAPTURE"),
        "checkpoints": ("C-ACCEPT", "C-WAIT"),
        "scenarios": ("S-ACCEPT", "S-WAIT"),
        "observation": "instr.slot0..7.valid, accept.ready0..6, reset, disableFusion",
    },
    "G-CLEAR-OUT-SIGNALS": {
        "requirements": ("R-CLEAR", "R-EMPTY", "R-RESET"),
        "checkpoints": ("C-CLEAR", "C-EMPTY", "C-RESET"),
        "scenarios": ("S-CLEAR-OVERLAP", "S-CLEAR-NONOVERLAP", "S-CLEAR-SLOT-BOUNDARY", "S-EMPTY", "S-RESET"),
        "observation": "clear.slot1..7 and fused.slot0..6.out_valid",
    },
    "G-RS2-SIGNALS": {
        "requirements": ("R-RS2", "R-DISABLE"),
        "checkpoints": ("C-RS2", "C-DISABLE"),
        "scenarios": ("S-RS2", "S-RS2-QUAL", "S-DISABLE"),
        "observation": "rs2src.slot0..6 three source flags and fused out_valid",
    },
    "G-REPLACE-SIGNALS": {
        "requirements": (
            "R-REPLACE-FUTYPE",
            "R-REPLACE-FUOPTYPE",
            "R-REPLACE-LSRC2",
            "R-REPLACE-SRC2TYPE",
            "R-REPLACE-IMM",
            "R-REPLACE-CONST",
        ),
        "checkpoints": (
            "C-REPLACE-FUTYPE",
            "C-REPLACE-FUOPTYPE",
            "C-REPLACE-LSRC2",
            "C-REPLACE-SRC2TYPE",
            "C-REPLACE-IMM",
            "C-REPLACE-CONST",
        ),
        "scenarios": (
            "S-REPLACE-FUTYPE",
            "S-REPLACE-FUOPTYPE",
            "S-REPLACE-LSRC2",
            "S-REPLACE-SRC2TYPE",
            "S-REPLACE-IMM",
            "S-REPLACE-CONST",
        ),
        "observation": "fused.slot0..6 payload valid flags and payload fields",
    },
    "G-DETECT-TRANSACTION": {
        "requirements": ("R-DETECT", "R-DETECT-ENCODING"),
        "checkpoints": ("C-DETECT", "C-DETECT-ENCODING"),
        "scenarios": ("S-DETECT-CATEGORY", "S-DETECT-ENCODING"),
        "observation": "accepted pair representative mode, slot, clear/out_valid and payload valid mask",
    },
    "G-HINT-TRANSACTION": {
        "requirements": ("R-HINT", "R-DETECT"),
        "checkpoints": ("C-HINT", "C-BOUNDARY"),
        "scenarios": ("S-HINT", "S-CLEAR-SLOT-BOUNDARY"),
        "observation": "rd zero mask of both slots, hint condition, clear outcome and slot6/7 boundary",
    },
    "G-CAPTURE-TRANSACTION": {
        "requirements": ("R-CAPTURE", "R-EMPTY"),
        "checkpoints": ("C-CAPTURE", "C-WAIT"),
        "scenarios": ("S-CAPTURE", "S-WAIT"),
        "observation": "ready=0 hold history, payload changes and output hold",
    },
    "G-REPLACE-MODE-TRANSACTION": {
        "requirements": (
            "R-REPLACE-FUOPTYPE",
            "R-REPLACE-LSRC2",
            "R-REPLACE-SRC2TYPE",
            "R-REPLACE-IMM",
            "R-REPLACE-CONST",
            "R-DISABLE",
        ),
        "checkpoints": (
            "C-REPLACE-FUOPTYPE",
            "C-REPLACE-LSRC2",
            "C-REPLACE-SRC2TYPE",
            "C-REPLACE-IMM",
            "C-REPLACE-CONST",
            "C-DISABLE",
        ),
        "scenarios": (
            "S-REPLACE-FUOPTYPE",
            "S-REPLACE-LSRC2",
            "S-REPLACE-SRC2TYPE",
            "S-REPLACE-IMM",
            "S-REPLACE-CONST",
            "S-DISABLE",
        ),
        "observation": "slot-rotated mode class, fuOpType class, payload valid fields and disable",
    },
    "G-RS2-SOURCE-TRANSACTION": {
        "requirements": ("R-RS2", "R-DISABLE"),
        "checkpoints": ("C-RS2", "C-DISABLE"),
        "scenarios": ("S-RS2", "S-RS2-QUAL", "S-DISABLE"),
        "observation": "slot-rotated rs2 source class, mutual-exclusion count, out_valid, r predicate and disable",
    },
    "G-DISABLE-TRANSACTION": {
        "requirements": ("R-DISABLE", "R-REPLACE-LSRC2", "R-REPLACE-SRC2TYPE", "R-RS2"),
        "checkpoints": ("C-DISABLE", "C-REPLACE-LSRC2", "C-REPLACE-SRC2TYPE", "C-RS2"),
        "scenarios": ("S-DISABLE", "S-REPLACE-LSRC2", "S-REPLACE-SRC2TYPE", "S-RS2"),
        "observation": "old pair hold, new pair gating, lsrc2/src2Type/rs2 gate difference and payload-valid open range",
    },
    "G-RESET-TRANSACTION": {
        "requirements": ("R-RESET", "R-RESET-PAYLOAD"),
        "checkpoints": ("C-RESET", "C-RESET-PAYLOAD"),
        "scenarios": ("S-RESET", "S-RESET-PAYLOAD"),
        "observation": "reset high/low, clear/out_valid zero, post-reset rebuild and payload residual open range",
    },
    "G-EMPTY-TRANSACTION": {
        "requirements": ("R-EMPTY", "R-CLEAR"),
        "checkpoints": ("C-EMPTY", "C-WAIT"),
        "scenarios": ("S-EMPTY", "S-WAIT"),
        "observation": "no-match clear/out_valid/payload/rs2 all-zero response and ready=0 wait hold",
    },
    "AUX-SELFCHECK": {
        "requirements": (),
        "checkpoints": (),
        "scenarios": (),
        "observation": "coverage-definition bookkeeping only; capture=False and isolated from formal groups",
    },
}


# Checkpoints that remain deferred or open.  They are not represented by a
# reachable normal bin; keeping them here prevents a false claim of coverage.
DEFERRED_OR_OPEN = {
    "C-DETECT-ENCODING": {
        "requirement": "R-DETECT-ENCODING",
        "reason": "OPEN-PATTERN-ENCODING: the 28 per-predicate field constants are not enumerated in the independent input.",
        "next_action": "Provide the 28-mode encoding table or upstream FusionDecoder specification; until then only RTL-inferred structure is checked.",
    },
    "C-REPLACE-CONST": {
        "requirement": "R-REPLACE-CONST",
        "reason": "OPEN-REPLACE-CONST: the non-24/25 fuOpType constant table is not enumerated in the independent input.",
        "next_action": "Provide the mode-to-fuOpType constant table or consumer contract.",
    },
    "C-REPLACE-FUTYPE-NUMERIC": {
        "requirement": "R-REPLACE-FUTYPE",
        "reason": "OBS-FUTYPE: no fuType_bits port and no consumer numeric contract.",
        "next_action": "Provide the consumer fuType numeric contract or upstream source.",
    },
    "C-RS2-QUAL": {
        "requirement": "R-RS2",
        "reason": "OPEN-INFO-QUAL: rs2src is not qualified by instrPairValid and no consumer sampling contract is provided.",
        "next_action": "Provide the consumer sampling contract or RTL qualification evidence.",
    },
    "C-PAYLOAD-QUAL": {
        "requirement": "R-REPLACE-FUTYPE",
        "reason": "OPEN-PAYLOAD-QUAL: individual payload valid bits are not gated by enabled_i.",
        "next_action": "Provide the consumer protocol that samples payload only under out_valid.",
    },
    "C-RESET-PAYLOAD": {
        "requirement": "R-RESET-PAYLOAD",
        "reason": "OPEN-RESET-INIT: payload registers are not in the reset branch.",
        "next_action": "Provide the synthesis/simulation initialisation policy and reset terminal-state contract.",
    },
}


# Checkpoint-to-sampling reconciliation used by the batch coverage checks.
# ``sampling`` names the actual construction path: signal groups are bound to
# real DUT pins, transaction groups are sampled from the single monitor
# snapshot, and deferred/open checkpoints explicitly carry no pass claim.
CHECKPOINT_SAMPLING = {
    "C-ACCEPT": {
        "status": "active",
        "groups": ("G-ACCEPT-SIGNALS",),
        "sampling": "bind RisingEdge(dut.clock) over instr.slot0..7.valid and accept.ready0..6; pair acceptance crossed",
    },
    "C-CAPTURE": {
        "status": "active",
        "groups": ("G-CAPTURE-TRANSACTION",),
        "sampling": "monitor snapshot hold_cycles/payload_changed/output_held sampled in the comparison consumer path",
    },
    "C-DETECT": {
        "status": "active",
        "groups": ("G-DETECT-TRANSACTION",),
        "sampling": "monitor snapshot mode_bit/pair_slot/clear_set/out_valid/payload_valid_mask/clear_equals_out_valid",
    },
    "C-DETECT-ENCODING": {
        "status": "deferred",
        "groups": ("G-DETECT-TRANSACTION",),
        "sampling": "mode_bit is a representative scenario classification, not an independent per-predicate encoding oracle",
        "note": "OPEN-PATTERN-ENCODING; keep deferred until an independent 28-mode encoding table is provided",
    },
    "C-CLEAR": {
        "status": "active",
        "groups": ("G-CLEAR-OUT-SIGNALS", "G-DETECT-TRANSACTION"),
        "sampling": "signal bind clear.slot1..7/out_valid plus monitor snapshot clear_equals_out_valid",
    },
    "C-REPLACE-FUTYPE": {
        "status": "active",
        "groups": ("G-REPLACE-SIGNALS", "G-REPLACE-MODE-TRANSACTION"),
        "sampling": "signal bind fuType_valid and monitor snapshot fuType_valid; numeric fuType has no port",
        "note": "C-REPLACE-FUTYPE-NUMERIC remains deferred (OBS-FUTYPE)",
    },
    "C-REPLACE-FUOPTYPE": {
        "status": "active",
        "groups": ("G-REPLACE-SIGNALS", "G-REPLACE-MODE-TRANSACTION"),
        "sampling": "signal bind fuOpType_valid/bits plus monitor snapshot mode_class/fuOpType_low7_class/fuOpType_high5_zero",
        "note": "non-24/25 constants remain inferred (OPEN-REPLACE-CONST)",
    },
    "C-REPLACE-LSRC2": {
        "status": "active",
        "groups": ("G-REPLACE-SIGNALS", "G-REPLACE-MODE-TRANSACTION", "G-DISABLE-TRANSACTION"),
        "sampling": "signal bind lsrc2_valid/bits plus monitor snapshot lsrc2_valid/lsrc2_bits_zero_ext and disable gating",
    },
    "C-REPLACE-SRC2TYPE": {
        "status": "active",
        "groups": ("G-REPLACE-SIGNALS", "G-REPLACE-MODE-TRANSACTION", "G-DISABLE-TRANSACTION"),
        "sampling": "signal bind src2Type_valid plus monitor snapshot src2Type_valid and disable pair difference",
    },
    "C-REPLACE-IMM": {
        "status": "active",
        "groups": ("G-REPLACE-SIGNALS", "G-REPLACE-MODE-TRANSACTION"),
        "sampling": "signal bind selImm/imm valid and bits plus monitor snapshot selImm_bits_class/imm_bits_nonzero",
    },
    "C-REPLACE-CONST": {
        "status": "deferred",
        "groups": ("G-REPLACE-MODE-TRANSACTION",),
        "sampling": "mode_low7_consistent is an RTL-inferred structural check only",
        "note": "OPEN-REPLACE-CONST; keep deferred until an independent constant table is provided",
    },
    "C-RS2": {
        "status": "active",
        "groups": ("G-RS2-SIGNALS", "G-RS2-SOURCE-TRANSACTION", "G-DISABLE-TRANSACTION"),
        "sampling": "signal bind three rs2src flags plus monitor snapshot source_class/rs2_count/r_match/out_valid",
        "note": "out_valid=0 residual scope remains OPEN-INFO-QUAL",
    },
    "C-DISABLE": {
        "status": "active",
        "groups": ("G-DISABLE-TRANSACTION", "G-REPLACE-MODE-TRANSACTION", "G-RS2-SOURCE-TRANSACTION"),
        "sampling": "monitor snapshot disable/old_pair_kept/new_pair_gated with lsrc2/src2Type/rs2 gate crosses",
    },
    "C-RESET": {
        "status": "active",
        "groups": ("G-RESET-TRANSACTION", "G-CLEAR-OUT-SIGNALS"),
        "sampling": "monitor snapshot reset_high/clear_zero/post_reset_rebuilt plus signal clear/out_valid bind",
    },
    "C-WAIT": {
        "status": "active",
        "groups": ("G-ACCEPT-SIGNALS", "G-CAPTURE-TRANSACTION", "G-EMPTY-TRANSACTION"),
        "sampling": "signal bind valid/ready plus monitor snapshot hold_cycles and wait_hold",
    },
    "C-BOUNDARY": {
        "status": "active",
        "groups": ("G-HINT-TRANSACTION",),
        "sampling": "monitor snapshot boundary_pair and clear_outcome for slot6/7 terminal pair",
    },
    "C-HINT": {
        "status": "active",
        "groups": ("G-HINT-TRANSACTION",),
        "sampling": "monitor snapshot rd_zero_mask/hint_condition/clear_outcome from the accepted instruction pair",
    },
    "C-EMPTY": {
        "status": "active",
        "groups": ("G-EMPTY-TRANSACTION",),
        "sampling": "monitor snapshot mode_none/clear_vector/out_valid_vector/payload_valid_mask/rs2_nonzero_mask",
    },
    "C-RESET-PAYLOAD": {
        "status": "open",
        "groups": ("G-RESET-TRANSACTION",),
        "sampling": "payload_residual_open records the observed residual only; it is not a pass/fail oracle",
        "note": "OPEN-RESET-INIT; keep open until the reset terminal-state contract is provided",
    },
}


# Sampling contract for each formal group: legal stimulus, phase, valid
# condition and the comparison location that consumes the same observation.
SAMPLING_CONTRACT = {
    "G-ACCEPT-SIGNALS": {
        "legal_stimulus": "reset low; upstream drives instr.slot0..7.valid and stable bits; downstream drives accept.ready0..6",
        "sampling_phase": "passive RisingEdge(dut.clock) bind; no driver ownership",
        "valid_condition": "reset=0; valid/ready are current-cycle legal levels; functional results are not sampled while reset=1",
        "comparison_location": "environment scoreboard compares pair acceptance and clear/out_valid in the same consumer path",
    },
    "G-CLEAR-OUT-SIGNALS": {
        "legal_stimulus": "legal accepted pairs and non-matching pairs; reset low except the reset scenario",
        "sampling_phase": "passive RisingEdge(dut.clock) bind of clear.slot1..7 and fused.slot0..6.out_valid",
        "valid_condition": "reset=0 for functional checks; reset high is checked only for clear/out_valid zero",
        "comparison_location": "environment checker compares clear chain, out_valid equality and no-match zero response",
    },
    "G-RS2-SIGNALS": {
        "legal_stimulus": "legal accepted pairs with src2WithMux, zero-source and rd_i==rs1_(i+1) histories",
        "sampling_phase": "passive RisingEdge(dut.clock) bind of rs2src.slot0..6 and fused out_valid",
        "valid_condition": "rs2src is recorded with out_valid; out_valid=0 residual scope remains OPEN-INFO-QUAL",
        "comparison_location": "environment checker compares three-source exclusivity and the latched r predicate",
    },
    "G-REPLACE-SIGNALS": {
        "legal_stimulus": "legal accepted pairs for 24/25/26/27 and ordinary modes; dec.optypei stable while out_valid",
        "sampling_phase": "passive RisingEdge(dut.clock) bind of fused.slot0..6 payload flags and fields",
        "valid_condition": "out_valid=1 for functional payload comparison; out_valid=0 payload-valid residual is recorded as open",
        "comparison_location": "environment checker compares valid flags, zero extension and mode-dependent fields",
    },
    "G-DETECT-TRANSACTION": {
        "legal_stimulus": "28 representative legal instruction pairs accepted at legal slots; disable=0; reset low",
        "sampling_phase": "monitor snapshot of the accepted transaction after the capturing rising edge",
        "valid_condition": "accepted pair is legal and out_valid/clear are sampled at the declared register-delay phase",
        "comparison_location": "environment checker consumes the same snapshot for mode/slot/clear/payload comparison",
    },
    "G-HINT-TRANSACTION": {
        "legal_stimulus": "same matching mode with both rd nonzero and with at least one rd=0; slot6/7 terminal pair",
        "sampling_phase": "monitor snapshot of the accepted pair after the capturing rising edge",
        "valid_condition": "pair accepted; rd values are taken from the accepted instruction words",
        "comparison_location": "environment checker compares hint suppression and terminal-pair clear",
    },
    "G-CAPTURE-TRANSACTION": {
        "legal_stimulus": "accept a matching pair, then hold accept.ready=0 while changing payload/dec.optype for multiple cycles",
        "sampling_phase": "monitor snapshot per held cycle in the same consumer path",
        "valid_condition": "no new acceptance during hold; output is sampled at the declared register-delay phase",
        "comparison_location": "environment checker compares output hold against the accepted history",
    },
    "G-REPLACE-MODE-TRANSACTION": {
        "legal_stimulus": "slot-rotated legal 24/25/26/27/normal/none transactions with stable dec.optypei; disable=1 samples observe src2Type payload only as OPEN-PAYLOAD-QUAL",
        "sampling_phase": "monitor snapshot of the selected fused slot in the consumer path",
        "valid_condition": "out_valid and the slot selection are recorded; deferred numeric/constant scopes are excluded from pass claims; out_valid=0 payload-valid observations are not pass evidence",
        "comparison_location": "environment checker compares mode class, fuOpType class, lsrc2/src2Type gating and selImm/imm",
    },
    "G-RS2-SOURCE-TRANSACTION": {
        "legal_stimulus": "slot-rotated legal Rs1/Rs2/Zero source transactions with rd==rs1 and rd!=rs1 histories; inferred Zero-source modes 0..3 require rd==rs1, so Zero is only reachable with r=1 while Rs1/Rs2 cover r=0/1",
        "sampling_phase": "monitor snapshot of the selected fused slot in the consumer path",
        "valid_condition": "source flags recorded with out_valid; out_valid=0 residual remains open",
        "comparison_location": "environment checker compares source class, mutual exclusion, r predicate and disable gating",
    },
    "G-DISABLE-TRANSACTION": {
        "legal_stimulus": "accept an enabled pair, then switch disableFusion=1 and accept a new pair",
        "sampling_phase": "monitor snapshot before/after the disable switch in the consumer path",
        "valid_condition": "old pair was accepted while enabled; new pair accepted with the current disable level",
        "comparison_location": "environment checker compares old-pair hold, new-pair gating and payload-valid open range",
    },
    "G-RESET-TRANSACTION": {
        "legal_stimulus": "latched matching pair, reset high for at least one rising edge, reset release, new legal pair",
        "sampling_phase": "monitor snapshot during reset high and after release",
        "valid_condition": "functional matching is not compared while reset=1; only clear/out_valid zero is checked",
        "comparison_location": "environment checker compares reset zeroing and post-reset rebuild; payload residual stays open",
    },
    "G-EMPTY-TRANSACTION": {
        "legal_stimulus": "legal non-matching pair accepted, and an unaccepted pair held with accept.ready=0",
        "sampling_phase": "monitor snapshot after acceptance and during wait cycles",
        "valid_condition": "no-match response or ready=0 wait, with reset low",
        "comparison_location": "environment checker compares all-zero clear/payload/rs2 response and wait hold",
    },
}


# Explicit policy review for goals, hit thresholds, weights, ignore bins and
# cross scope.  No formal bin is ignored and no goal is lowered for deferred
# checkpoints; those remain gaps in DEFERRED_OR_OPEN.
COVERAGE_POLICY = {
    "formal_goal": "Every formal group, point and cross keeps the default 100% goal; deferred/open checkpoints are not represented by reachable normal bins and stay gaps.",
    "hit_threshold": "Default at_least=1 for every normal bin; no bin is relaxed to zero hits.",
    "weight": "Default weight=1 for every formal point and cross; weights are not used to hide uncovered bins.",
    "ignore": "No formal bin uses Bin.ignore. Illegal bins are structural/contract violations and raise IllegalBinError; they are not coverage exclusions.",
    "cross_scope": "Crosses include only legal combinations; illegal combinations are listed explicitly. Cross bins are not pruned to obtain a green result.",
    "auxiliary": "AUX-SELFCHECK is instantiated with capture=False and is excluded from formal coverage JSON.",
}


# ---------------------------------------------------------------------------
# Bin helpers
# ---------------------------------------------------------------------------

def _bit_bins():
    return {"0": Bin.values(0), "1": Bin.values(1)}


def _bit_point(name, description):
    return CoverPointDef(name, _bit_bins(), description=description)


def _exact_bins(**values):
    return {name: Bin.values(value) for name, value in values.items()}


# ---------------------------------------------------------------------------
# Formal signal-level groups (bound to real DUT pins at the rising edge)
# ---------------------------------------------------------------------------

_ACCEPT_POINTS = tuple(
    [_bit_point(f"slot{i}_valid", f"C-ACCEPT/R-ACCEPT instr.slot{i}.valid") for i in range(8)]
    + [_bit_point(f"ready{i}", f"C-ACCEPT/R-ACCEPT accept.ready{i}") for i in range(7)]
    + [
        _bit_point("reset", "C-RESET/R-RESET control.reset"),
        _bit_point("disable", "C-DISABLE/R-DISABLE config.disableFusion"),
    ]
)

_ACCEPT_CROSSES = tuple(
    CrossDef(
        f"accept_pair{i}",
        (f"slot{i}_valid", f"slot{i + 1}_valid", f"ready{i}"),
        description=f"C-ACCEPT/R-ACCEPT pair{i} acceptance; C-WAIT ready=0 hold",
    )
    for i in range(7)
)

ACCEPT_SIGNAL_GROUP = CoverGroupDef(
    "G-ACCEPT-SIGNALS",
    _ACCEPT_POINTS,
    crosses=_ACCEPT_CROSSES,
    description=(
        "G-ACCEPT/R-ACCEPT,R-CAPTURE; C-ACCEPT,C-WAIT; "
        "observes instr.slot0..7.valid, accept.ready0..6, reset and disableFusion at the rising edge."
    ),
)

_CLEAR_POINTS = tuple(
    [_bit_point(f"clear{i}", f"C-CLEAR/R-CLEAR clear.slot{i}") for i in range(1, 8)]
    + [_bit_point(f"out{i}_valid", f"C-CLEAR/R-CLEAR fused.slot{i}.out_valid") for i in range(7)]
)

_CLEAR_CROSSES = tuple(
    CrossDef(
        f"clear{i}_clear{i + 1}",
        (f"clear{i}", f"clear{i + 1}"),
        include=(("0", "0"), ("0", "1"), ("1", "0")),
        illegal=(("1", "1"),),
        description=f"C-CLEAR/R-CLEAR priority chain clear.slot{i} suppresses clear.slot{i + 1}",
    )
    for i in range(1, 7)
) + tuple(
    CrossDef(
        f"out{i}_equals_clear{i + 1}",
        (f"out{i}_valid", f"clear{i + 1}"),
        include=(("0", "0"), ("1", "1")),
        illegal=(("0", "1"), ("1", "0")),
        description=f"C-CLEAR/R-CLEAR fused.slot{i}.out_valid must equal clear.slot{i + 1}",
    )
    for i in range(7)
)

CLEAR_OUT_SIGNAL_GROUP = CoverGroupDef(
    "G-CLEAR-OUT-SIGNALS",
    _CLEAR_POINTS,
    crosses=_CLEAR_CROSSES,
    description=(
        "G-CLEAR,R-EMPTY,R-RESET; C-CLEAR,C-EMPTY,C-RESET; "
        "observes clear.slot1..7 and fused.slot0..6.out_valid; adjacent clear suppression and out_valid equality are crossed."
    ),
)

_RS2_POINTS = tuple(
    [
        _bit_point(f"rs2_{i}_from_rs1", f"C-RS2/R-RS2 rs2src.slot{i}.rs2FromRs1")
        for i in range(7)
    ]
    + [
        _bit_point(f"rs2_{i}_from_rs2", f"C-RS2/R-RS2 rs2src.slot{i}.rs2FromRs2")
        for i in range(7)
    ]
    + [
        _bit_point(f"rs2_{i}_from_zero", f"C-RS2/R-RS2 rs2src.slot{i}.rs2FromZero")
        for i in range(7)
    ]
    + [_bit_point(f"out{i}_valid", f"C-RS2/R-RS2 fused.slot{i}.out_valid") for i in range(7)]
)

_RS2_CROSSES = tuple(
    CrossDef(
        f"rs2_source_{i}",
        (f"rs2_{i}_from_rs1", f"rs2_{i}_from_rs2", f"rs2_{i}_from_zero"),
        include=(
            ("0", "0", "0"),
            ("1", "0", "0"),
            ("0", "1", "0"),
            ("0", "0", "1"),
            ("1", "1", "0"),
            ("1", "0", "1"),
            ("0", "1", "1"),
            ("1", "1", "1"),
        ),
        description=f"C-RS2/R-RS2 rs2src.slot{i} three source flags; residual multi-source scope is OPEN-INFO-QUAL",
    )
    for i in range(7)
) + tuple(
    CrossDef(
        f"rs2_{i}_with_out_valid",
        (
            f"rs2_{i}_from_rs1",
            f"rs2_{i}_from_rs2",
            f"rs2_{i}_from_zero",
            f"out{i}_valid",
        ),
        include=(
            ("0", "0", "0", "0"),
            ("0", "0", "0", "1"),
            ("1", "0", "0", "0"),
            ("1", "0", "0", "1"),
            ("0", "1", "0", "0"),
            ("0", "1", "0", "1"),
            ("0", "0", "1", "0"),
            ("0", "0", "1", "1"),
            ("1", "1", "0", "0"),
            ("1", "0", "1", "0"),
            ("0", "1", "1", "0"),
            ("1", "1", "1", "0"),
        ),
        illegal=(
            ("1", "1", "0", "1"),
            ("1", "0", "1", "1"),
            ("0", "1", "1", "1"),
            ("1", "1", "1", "1"),
        ),
        description=f"C-RS2/R-RS2 rs2src.slot{i} recorded with out_valid; multi-source only legal in open residual scope",
    )
    for i in range(7)
)

RS2_SIGNAL_GROUP = CoverGroupDef(
    "G-RS2-SIGNALS",
    _RS2_POINTS,
    crosses=_RS2_CROSSES,
    description=(
        "G-RS2,R-DISABLE; C-RS2,C-DISABLE; "
        "observes rs2src.slot0..6 three source flags with fused out_valid; mutual exclusion is illegal-checked."
    ),
)

_FUOPTYPE_BINS = {
    "zero": Bin.values(0),
    "mode24_25_class": Bin.masked(0x060, 0xFF0, width=12),
    "mode26_const": Bin.masked(0x023, 0xFBF, width=12),
    "mode27_const": Bin.masked(0x013, 0xF9F, width=12),
    "normal_const": Bin.ranges((0x001, 0x012), (0x014, 0x022), (0x024, 0x05F)),
    "high5_nonzero": Bin.illegal(Bin.ranges((0x080, 0xFFF))),
}

_LSRC2_BINS = {
    "zero": Bin.values(0),
    "low5_nonzero": Bin.range(1, 31),
    "high_bit_set_illegal": Bin.illegal(Bin.range(32, 63)),
}

_SELIMM_BINS = {
    "zero": Bin.values(0),
    "e": Bin.values(14),
    "other_illegal": Bin.illegal(Bin.values(*[v for v in range(16) if v not in (0, 14)])),
}

_IMM_BINS = {
    "zero": Bin.values(0),
    "nonzero": Bin.range(1, (1 << 32) - 1),
}

_REPLACE_POINTS = tuple(
    [
        _bit_point(f"fuType_valid_{i}", f"C-REPLACE-FUTYPE/R-REPLACE-FUTYPE fused.slot{i}.fuType_valid")
        for i in range(7)
    ]
    + [
        _bit_point(f"fuOpType_valid_{i}", f"C-REPLACE-FUOPTYPE/R-REPLACE-FUOPTYPE fused.slot{i}.fuOpType_valid")
        for i in range(7)
    ]
    + [
        CoverPointDef(
            f"fuOpType_bits_{i}",
            dict(_FUOPTYPE_BINS),
            description=f"C-REPLACE-FUOPTYPE,C-REPLACE-CONST/R-REPLACE-FUOPTYPE,R-REPLACE-CONST fused.slot{i}.fuOpType_bits 12-bit high5=0 and low7 classes",
        )
        for i in range(7)
    ]
    + [
        _bit_point(f"lsrc2_valid_{i}", f"C-REPLACE-LSRC2/R-REPLACE-LSRC2 fused.slot{i}.lsrc2_valid")
        for i in range(7)
    ]
    + [
        CoverPointDef(
            f"lsrc2_bits_{i}",
            dict(_LSRC2_BINS),
            description=f"C-REPLACE-LSRC2/R-REPLACE-LSRC2 fused.slot{i}.lsrc2_bits 6-bit zero extension",
        )
        for i in range(7)
    ]
    + [
        _bit_point(f"src2Type_valid_{i}", f"C-REPLACE-SRC2TYPE/R-REPLACE-SRC2TYPE fused.slot{i}.src2Type_valid")
        for i in range(7)
    ]
    + [
        _bit_point(f"selImm_valid_{i}", f"C-REPLACE-IMM/R-REPLACE-IMM fused.slot{i}.selImm_valid")
        for i in range(7)
    ]
    + [
        CoverPointDef(
            f"selImm_bits_{i}",
            dict(_SELIMM_BINS),
            description=f"C-REPLACE-IMM/R-REPLACE-IMM fused.slot{i}.selImm_bits 4-bit value",
        )
        for i in range(7)
    ]
    + [
        _bit_point(f"imm_valid_{i}", f"C-REPLACE-IMM/R-REPLACE-IMM fused.slot{i}.imm_valid")
        for i in range(7)
    ]
    + [
        CoverPointDef(
            f"imm_bits_{i}",
            dict(_IMM_BINS),
            description=f"C-REPLACE-IMM/R-REPLACE-IMM fused.slot{i}.imm_bits 32-bit value",
        )
        for i in range(7)
    ]
    + [_bit_point(f"out{i}_valid", f"C-REPLACE-*/R-REPLACE-* fused.slot{i}.out_valid") for i in range(7)]
)

_REPLACE_CROSSES = tuple(
    [
        CrossDef(
            f"fuType_valid_{i}_with_out_valid",
            (f"fuType_valid_{i}", f"out{i}_valid"),
            include=(("0", "0"), ("0", "1"), ("1", "0"), ("1", "1")),
            description=f"C-REPLACE-FUTYPE/R-REPLACE-FUTYPE fused.slot{i}.fuType_valid with out_valid",
        )
        for i in range(7)
    ]
    + [
        CrossDef(
            f"fuOpType_valid_{i}_with_out_valid",
            (f"fuOpType_valid_{i}", f"out{i}_valid"),
            include=(("0", "0"), ("0", "1"), ("1", "0"), ("1", "1")),
            description=f"C-REPLACE-FUOPTYPE/R-REPLACE-FUOPTYPE fused.slot{i}.fuOpType_valid with out_valid",
        )
        for i in range(7)
    ]
    + [
        CrossDef(
            f"fuOpType_bits_{i}_with_out_valid",
            (f"fuOpType_bits_{i}", f"out{i}_valid"),
            include=(
                ("zero", "0"),
                ("zero", "1"),
                ("mode24_25_class", "0"),
                ("mode24_25_class", "1"),
                ("mode26_const", "0"),
                ("mode26_const", "1"),
                ("mode27_const", "0"),
                ("mode27_const", "1"),
                ("normal_const", "0"),
                ("normal_const", "1"),
            ),
            description=f"C-REPLACE-FUOPTYPE,C-REPLACE-CONST fused.slot{i}.fuOpType_bits classes with out_valid",
        )
        for i in range(7)
    ]
    + [
        CrossDef(
            f"lsrc2_valid_{i}_with_out_valid",
            (f"lsrc2_valid_{i}", f"out{i}_valid"),
            include=(("0", "0"), ("0", "1"), ("1", "0"), ("1", "1")),
            description=f"C-REPLACE-LSRC2/R-REPLACE-LSRC2 fused.slot{i}.lsrc2_valid with out_valid",
        )
        for i in range(7)
    ]
    + [
        CrossDef(
            f"lsrc2_bits_{i}_with_out_valid",
            (f"lsrc2_bits_{i}", f"out{i}_valid"),
            include=(
                ("zero", "0"),
                ("zero", "1"),
                ("low5_nonzero", "0"),
                ("low5_nonzero", "1"),
            ),
            description=f"C-REPLACE-LSRC2 fused.slot{i}.lsrc2_bits zero-extension with out_valid",
        )
        for i in range(7)
    ]
    + [
        CrossDef(
            f"src2Type_valid_{i}_with_out_valid",
            (f"src2Type_valid_{i}", f"out{i}_valid"),
            include=(("0", "0"), ("0", "1"), ("1", "0"), ("1", "1")),
            description=f"C-REPLACE-SRC2TYPE/R-REPLACE-SRC2TYPE fused.slot{i}.src2Type_valid with out_valid",
        )
        for i in range(7)
    ]
    + [
        CrossDef(
            f"lsrc2_src2Type_{i}_gate_difference",
            (f"lsrc2_valid_{i}", f"src2Type_valid_{i}"),
            include=(("0", "0"), ("0", "1"), ("1", "0"), ("1", "1")),
            description=f"C-REPLACE-LSRC2,C-REPLACE-SRC2TYPE fused.slot{i} enabled gate difference",
        )
        for i in range(7)
    ]
    + [
        CrossDef(
            f"selImm_valid_{i}_with_out_valid",
            (f"selImm_valid_{i}", f"out{i}_valid"),
            include=(("0", "0"), ("0", "1"), ("1", "0"), ("1", "1")),
            description=f"C-REPLACE-IMM/R-REPLACE-IMM fused.slot{i}.selImm_valid with out_valid",
        )
        for i in range(7)
    ]
    + [
        CrossDef(
            f"selImm_bits_{i}_with_out_valid",
            (f"selImm_bits_{i}", f"out{i}_valid"),
            include=(("zero", "0"), ("zero", "1"), ("e", "0"), ("e", "1")),
            description=f"C-REPLACE-IMM/R-REPLACE-IMM fused.slot{i}.selImm_bits with out_valid",
        )
        for i in range(7)
    ]
    + [
        CrossDef(
            f"imm_valid_{i}_with_out_valid",
            (f"imm_valid_{i}", f"out{i}_valid"),
            include=(("0", "0"), ("0", "1"), ("1", "0"), ("1", "1")),
            description=f"C-REPLACE-IMM/R-REPLACE-IMM fused.slot{i}.imm_valid with out_valid",
        )
        for i in range(7)
    ]
    + [
        CrossDef(
            f"selImm_imm_{i}_agreement",
            (f"selImm_valid_{i}", f"imm_valid_{i}"),
            include=(("0", "0"), ("1", "1")),
            illegal=(("0", "1"), ("1", "0")),
            description=f"C-REPLACE-IMM/R-REPLACE-IMM fused.slot{i}.selImm_valid and imm_valid agree",
        )
        for i in range(7)
    ]
)

REPLACE_SIGNAL_GROUP = CoverGroupDef(
    "G-REPLACE-SIGNALS",
    _REPLACE_POINTS,
    crosses=_REPLACE_CROSSES,
    description=(
        "G-REPLACE; C-REPLACE-FUTYPE,C-REPLACE-FUOPTYPE,C-REPLACE-LSRC2,"
        "C-REPLACE-SRC2TYPE,C-REPLACE-IMM,C-REPLACE-CONST; "
        "observes fused.slot0..6 payload valid flags and payload fields; fuOpType high5 nonzero and "
        "lsrc2/selImm illegal encodings raise IllegalBinError."
    ),
)


# ---------------------------------------------------------------------------
# Formal transaction-level groups (sampled from a real monitor snapshot)
# ---------------------------------------------------------------------------

_PAYLOAD_VALID_BINS = {
    "none": Bin.values(0),
    "fuType_only": Bin.values(1 << 0),
    "fuOpType_only": Bin.values(1 << 1),
    "lsrc2_only": Bin.values(1 << 2),
    "src2Type_only": Bin.values(1 << 3),
    "selImm_only": Bin.values(1 << 4),
    "imm_only": Bin.values(1 << 5),
    "selImm_imm": Bin.values((1 << 4) | (1 << 5)),
    "all": Bin.values((1 << 6) - 1),
}

_CLEAR_VECTOR_BINS = {
    "none": Bin.values(0),
    "slot1": Bin.values(0x01),
    "slot2": Bin.values(0x02),
    "slot3": Bin.values(0x04),
    "slot4": Bin.values(0x08),
    "slot5": Bin.values(0x10),
    "slot6": Bin.values(0x20),
    "slot7": Bin.values(0x40),
    "pair0_pair2": Bin.values(0x05),
    "pair0_pair1": Bin.values(0x03),
    "all": Bin.values(0x7F),
}

_RS2_NONZERO_BINS = {
    "none": Bin.values(0),
    "slot0": Bin.values(0x01),
    "slot1": Bin.values(0x02),
    "slot2": Bin.values(0x04),
    "slot3": Bin.values(0x08),
    "slot4": Bin.values(0x10),
    "slot5": Bin.values(0x20),
    "slot6": Bin.values(0x40),
    "all": Bin.values(0x7F),
}

_MODE_BINS = {f"mode_{i:02d}": Bin.values(i) for i in range(28)}
_SLOT_BINS = {f"slot{i}": Bin.values(i) for i in range(7)}
_MODE_CLASS_BINS = _exact_bins(
    mode24=24,
    mode25=25,
    mode26=26,
    mode27=27,
    normal=28,
    none=29,
)
_FUOPTYPE_LOW7_CLASS_BINS = {
    "zero": Bin.values(0),
    "mode24_25_class": Bin.masked(0x60, 0x70, width=7),
    "mode26_const": Bin.masked(0x23, 0x3F, width=7),
    "mode27_const": Bin.masked(0x13, 0x1F, width=7),
    "normal_const": Bin.ranges((0x01, 0x12), (0x14, 0x22), (0x24, 0x5F)),
}

DETECT_TRANSACTION_GROUP = CoverGroupDef(
    "G-DETECT-TRANSACTION",
    (
        CoverPointDef(
            "mode_bit",
            dict(_MODE_BINS),
            description="C-DETECT/R-DETECT representative 28-mode classification supplied by the accepted legal pair; encoding table is inferred (OPEN-PATTERN-ENCODING)",
        ),
        CoverPointDef(
            "pair_slot",
            dict(_SLOT_BINS),
            description="C-DETECT/R-DETECT accepted pair slot rotation pair0..6",
        ),
        _bit_point("clear_set", "C-DETECT/R-DETECT accepted pair produced clear"),
        _bit_point("out_valid", "C-DETECT/R-DETECT fused out_valid"),
        CoverPointDef(
            "payload_valid_mask",
            dict(_PAYLOAD_VALID_BINS),
            description="C-DETECT/R-DETECT payload valid mask: bit0 fuType, bit1 fuOpType, bit2 lsrc2, bit3 src2Type, bit4 selImm, bit5 imm",
        ),
        CoverPointDef(
            "clear_equals_out_valid",
            {
                "equal": Bin.values(1),
                "mismatch": Bin.illegal(Bin.values(0)),
            },
            description="C-DETECT,C-CLEAR/R-DETECT,R-CLEAR fused out_valid equals clear.slot(i+1)",
        ),
    ),
    crosses=(
        CrossDef(
            "mode_with_clear",
            ("mode_bit", "clear_set"),
            include=tuple((f"mode_{i:02d}", "1") for i in range(28)),
            description="C-DETECT/R-DETECT each representative mode produces clear on acceptance",
        ),
        CrossDef(
            "slot_with_clear",
            ("pair_slot", "clear_set"),
            include=tuple((f"slot{i}", "1") for i in range(7)),
            description="C-DETECT/R-DETECT each accepted pair slot produces clear",
        ),
        CrossDef(
            "clear_out_valid",
            ("clear_set", "out_valid"),
            include=(("0", "0"), ("1", "1")),
            illegal=(("0", "1"), ("1", "0")),
            description="C-DETECT,C-CLEAR/R-DETECT,R-CLEAR clear and out_valid agree",
        ),
    ),
    description=(
        "G-DETECT; C-DETECT,C-DETECT-ENCODING; "
        "transaction snapshot of the accepted pair: representative mode class, slot, clear/out_valid and payload valid mask. "
        "C-DETECT-ENCODING remains deferred because no independent encoding table exists."
    ),
)

HINT_TRANSACTION_GROUP = CoverGroupDef(
    "G-HINT-TRANSACTION",
    (
        CoverPointDef(
            "rd_zero_mask",
            {
                "both_nonzero": Bin.values(0),
                "rd0_zero": Bin.values(1),
                "rd1_zero": Bin.values(2),
                "both_zero": Bin.values(3),
            },
            description="C-HINT/R-HINT rd zero mask of the two accepted instruction slots",
        ),
        _bit_point("hint_condition", "C-HINT/R-HINT notHint condition: both rd nonzero"),
        _bit_point("clear_outcome", "C-HINT/R-HINT clear outcome for the accepted pair"),
        _bit_point("boundary_pair", "C-BOUNDARY,C-HINT pair6/slot6..7 boundary versus other pairs"),
    ),
    crosses=(
        CrossDef(
            "hint_with_clear",
            ("hint_condition", "clear_outcome"),
            include=(("1", "1"), ("0", "0")),
            illegal=(("1", "0"), ("0", "1")),
            description="C-HINT/R-HINT hint must clear, not-hint must suppress clear",
        ),
        CrossDef(
            "rd_zero_with_clear",
            ("rd_zero_mask", "clear_outcome"),
            include=(("both_nonzero", "1"), ("rd0_zero", "0"), ("rd1_zero", "0"), ("both_zero", "0")),
            description="C-HINT/R-HINT rd=0 suppresses clear, both nonzero permits clear",
        ),
        CrossDef(
            "boundary_with_clear",
            ("boundary_pair", "clear_outcome"),
            include=(("1", "1"), ("1", "0"), ("0", "1"), ("0", "0")),
            description="C-BOUNDARY,C-HINT slot6/7 terminal pair clear and other pair clear",
        ),
    ),
    description=(
        "G-HINT; C-HINT,C-BOUNDARY; "
        "transaction snapshot of rd zero mask, hint condition, clear outcome and slot6/7 boundary."
    ),
)

CAPTURE_TRANSACTION_GROUP = CoverGroupDef(
    "G-CAPTURE-TRANSACTION",
    (
        CoverPointDef(
            "hold_cycles",
            {
                "0": Bin.values(0),
                "1": Bin.values(1),
                "2plus": Bin.range(2, 64),
            },
            description="C-CAPTURE/R-CAPTURE consecutive ready=0 hold cycles after acceptance",
        ),
        _bit_point("payload_changed", "C-CAPTURE/R-CAPTURE input payload or dec.optype changed while ready=0"),
        _bit_point("output_held", "C-CAPTURE/R-CAPTURE output remained at the accepted value"),
    ),
    crosses=(
        CrossDef(
            "hold_with_output",
            ("hold_cycles", "output_held"),
            include=(("0", "0"), ("0", "1"), ("1", "1"), ("2plus", "1")),
            illegal=(("1", "0"), ("2plus", "0")),
            description="C-CAPTURE/R-CAPTURE held cycles must preserve output",
        ),
        CrossDef(
            "payload_change_with_output",
            ("payload_changed", "output_held"),
            include=(("0", "0"), ("0", "1"), ("1", "1")),
            illegal=(("1", "0"),),
            description="C-CAPTURE/R-CAPTURE changing payload while ready=0 must not change output",
        ),
    ),
    description=(
        "G-CAPTURE; C-CAPTURE,C-WAIT; "
        "transaction snapshot of ready=0 hold history, payload changes and output hold."
    ),
)

REPLACE_MODE_TRANSACTION_GROUP = CoverGroupDef(
    "G-REPLACE-MODE-TRANSACTION",
    (
        CoverPointDef("slot_index", dict(_SLOT_BINS), description="C-REPLACE-*/R-REPLACE-* slot rotation slot0..6"),
        CoverPointDef("mode_class", dict(_MODE_CLASS_BINS), description="C-REPLACE-*/R-REPLACE-* mode class 24/25/26/27/normal/none"),
        CoverPointDef(
            "fuOpType_low7_class",
            dict(_FUOPTYPE_LOW7_CLASS_BINS),
            description="C-REPLACE-FUOPTYPE,C-REPLACE-CONST/R-REPLACE-FUOPTYPE,R-REPLACE-CONST low 7-bit class",
        ),
        CoverPointDef(
            "fuOpType_high5_zero",
            {
                "zero": Bin.values(0),
                "nonzero": Bin.illegal(Bin.range(1, 31)),
            },
            description="C-REPLACE-FUOPTYPE/R-REPLACE-FUOPTYPE fuOpType_bits high 5 bits must be zero",
        ),
        _bit_point("fuType_valid", "C-REPLACE-FUTYPE/R-REPLACE-FUTYPE"),
        _bit_point("lsrc2_valid", "C-REPLACE-LSRC2/R-REPLACE-LSRC2"),
        _bit_point("src2Type_valid", "C-REPLACE-SRC2TYPE/R-REPLACE-SRC2TYPE"),
        _bit_point("selImm_valid", "C-REPLACE-IMM/R-REPLACE-IMM"),
        _bit_point("imm_valid", "C-REPLACE-IMM/R-REPLACE-IMM"),
        _bit_point("disable", "C-DISABLE/R-DISABLE config.disableFusion at acceptance"),
        CoverPointDef(
            "lsrc2_bits_zero_ext",
            dict(_LSRC2_BINS),
            description="C-REPLACE-LSRC2/R-REPLACE-LSRC2 6-bit zero extension",
        ),
        CoverPointDef(
            "selImm_bits_class",
            dict(_SELIMM_BINS),
            description="C-REPLACE-IMM/R-REPLACE-IMM 4-bit selImm value",
        ),
        CoverPointDef(
            "imm_bits_nonzero",
            dict(_IMM_BINS),
            description="C-REPLACE-IMM/R-REPLACE-IMM 32-bit imm value",
        ),
        CoverPointDef(
            "mode_low7_consistent",
            {
                "consistent": Bin.values(1),
                "inconsistent": Bin.illegal(Bin.values(0)),
            },
            description="C-REPLACE-FUOPTYPE,C-REPLACE-CONST mode class and low7 class must agree",
        ),
    ),
    crosses=(
        CrossDef(
            "mode_with_low7",
            ("mode_class", "fuOpType_low7_class"),
            include=(
                ("mode24", "mode24_25_class"),
                ("mode25", "mode24_25_class"),
                ("mode26", "mode26_const"),
                ("mode27", "mode27_const"),
                ("normal", "normal_const"),
                ("none", "zero"),
            ),
            description="C-REPLACE-FUOPTYPE,C-REPLACE-CONST mode-to-fuOpType class mapping",
        ),
        CrossDef(
            "mode_with_high5",
            ("mode_class", "fuOpType_high5_zero"),
            include=tuple((mode, "zero") for mode in ("mode24", "mode25", "mode26", "mode27", "normal", "none")),
            description="C-REPLACE-FUOPTYPE/R-REPLACE-FUOPTYPE high 5 bits zero for every mode class",
        ),
        CrossDef(
            "mode_with_selImm",
            ("mode_class", "selImm_valid"),
            include=(
                ("mode24", "0"),
                ("mode25", "0"),
                ("mode26", "1"),
                ("mode27", "1"),
                ("normal", "0"),
                ("none", "0"),
            ),
            description="C-REPLACE-IMM/R-REPLACE-IMM only modes 26/27 set selImm_valid",
        ),
        CrossDef(
            "mode_with_imm",
            ("mode_class", "imm_valid"),
            include=(
                ("mode24", "0"),
                ("mode25", "0"),
                ("mode26", "1"),
                ("mode27", "1"),
                ("normal", "0"),
                ("none", "0"),
            ),
            description="C-REPLACE-IMM/R-REPLACE-IMM only modes 26/27 set imm_valid",
        ),
        CrossDef(
            "selImm_imm_agreement",
            ("selImm_valid", "imm_valid"),
            include=(("0", "0"), ("1", "1")),
            illegal=(("0", "1"), ("1", "0")),
            description="C-REPLACE-IMM/R-REPLACE-IMM selImm_valid and imm_valid agree",
        ),
        CrossDef(
            "disable_with_lsrc2",
            ("disable", "lsrc2_valid"),
            include=(("0", "0"), ("0", "1"), ("1", "0")),
            illegal=(("1", "1"),),
            description="C-DISABLE,C-REPLACE-LSRC2/R-DISABLE,R-REPLACE-LSRC2 lsrc2_valid is gated by enabled",
        ),
        CrossDef(
            "disable_with_src2Type",
            ("disable", "src2Type_valid"),
            include=(("0", "0"), ("0", "1"), ("1", "0"), ("1", "1")),
            description="C-DISABLE,C-REPLACE-SRC2TYPE/R-DISABLE,R-REPLACE-SRC2TYPE src2Type_valid is not gated by enabled",
        ),
    ),
    description=(
        "G-REPLACE; C-REPLACE-FUOPTYPE,C-REPLACE-LSRC2,C-REPLACE-SRC2TYPE,C-REPLACE-IMM,"
        "C-REPLACE-CONST,C-DISABLE; transaction snapshot of slot-rotated mode class, fuOpType class, "
        "payload valid fields and disable. Numeric fuType and non-24/25 constants remain deferred/open."
    ),
)

RS2_SOURCE_TRANSACTION_GROUP = CoverGroupDef(
    "G-RS2-SOURCE-TRANSACTION",
    (
        CoverPointDef("slot_index", dict(_SLOT_BINS), description="C-RS2/R-RS2 slot rotation slot0..6"),
        CoverPointDef(
            "source_class",
            _exact_bins(rs1=0, rs2=1, zero=2, none=3, multiple=4),
            description="C-RS2/R-RS2 source class from the three rs2src flags",
        ),
        CoverPointDef(
            "rs2_count",
            {
                "0": Bin.values(0),
                "1": Bin.values(1),
                "2": Bin.illegal(Bin.values(2)),
                "3": Bin.illegal(Bin.values(3)),
            },
            description="C-RS2/R-RS2 number of asserted source flags; 2 or 3 is illegal",
        ),
        _bit_point("out_valid", "C-RS2/R-RS2 fused out_valid recorded with source flags"),
        _bit_point("r_match", "C-RS2/R-RS2 rd_i == rs1_(i+1) predicate r"),
        _bit_point("disable", "C-DISABLE/R-DISABLE config.disableFusion at acceptance"),
    ),
    crosses=(
        CrossDef(
            "source_with_r",
            ("source_class", "r_match"),
            include=(
                ("rs1", "0"),
                ("rs2", "1"),
                ("zero", "0"),
                ("zero", "1"),
                ("none", "0"),
                ("none", "1"),
            ),
            illegal=(("rs1", "1"), ("rs2", "0"), ("multiple", "0"), ("multiple", "1")),
            description="C-RS2/R-RS2 Rs1/Rs2 are complementary through the latched r predicate",
        ),
        CrossDef(
            "source_with_out_valid",
            ("source_class", "out_valid"),
            include=(
                ("rs1", "0"),
                ("rs1", "1"),
                ("rs2", "0"),
                ("rs2", "1"),
                ("zero", "0"),
                ("zero", "1"),
                ("none", "0"),
                ("none", "1"),
            ),
            description="C-RS2/R-RS2 source flags recorded with out_valid; residual scope is OPEN-INFO-QUAL",
        ),
        CrossDef(
            "disable_with_source",
            ("disable", "source_class"),
            include=(
                ("0", "rs1"),
                ("0", "rs2"),
                ("0", "zero"),
                ("0", "none"),
                ("1", "none"),
            ),
            illegal=(("1", "rs1"), ("1", "rs2"), ("1", "zero"), ("1", "multiple")),
            description="C-DISABLE,C-RS2/R-DISABLE,R-RS2 disable gates rs2src to zero",
        ),
        CrossDef(
            "count_with_out_valid",
            ("rs2_count", "out_valid"),
            include=(("0", "0"), ("0", "1"), ("1", "0"), ("1", "1")),
            description="C-RS2/R-RS2 mutual-exclusion count with out_valid",
        ),
    ),
    description=(
        "G-RS2; C-RS2,C-DISABLE; "
        "transaction snapshot of slot-rotated rs2 source class, mutual-exclusion count, out_valid, r predicate and disable. "
        "out_valid=0 residual scope remains OPEN-INFO-QUAL."
    ),
)

DISABLE_TRANSACTION_GROUP = CoverGroupDef(
    "G-DISABLE-TRANSACTION",
    (
        _bit_point("disable", "C-DISABLE/R-DISABLE config.disableFusion"),
        _bit_point("old_pair_kept", "C-DISABLE/R-DISABLE previously latched pair output kept"),
        _bit_point("new_pair_gated", "C-DISABLE/R-DISABLE newly accepted pair gated by enabled"),
        _bit_point("lsrc2_valid", "C-DISABLE,C-REPLACE-LSRC2/R-DISABLE,R-REPLACE-LSRC2"),
        _bit_point("src2Type_valid", "C-DISABLE,C-REPLACE-SRC2TYPE/R-DISABLE,R-REPLACE-SRC2TYPE"),
        _bit_point("rs2_zero", "C-DISABLE,C-RS2/R-DISABLE,R-RS2 all rs2src flags zero"),
        _bit_point("payload_valid_open", "C-PAYLOAD-QUAL payload valid observed while out_valid=0; open scope"),
    ),
    crosses=(
        CrossDef(
            "disable_with_old_pair",
            ("disable", "old_pair_kept"),
            include=(("0", "0"), ("0", "1"), ("1", "1")),
            illegal=(("1", "0"),),
            description="C-DISABLE/R-DISABLE real-time disable must not retroactively drop an old pair",
        ),
        CrossDef(
            "disable_with_new_pair",
            ("disable", "new_pair_gated"),
            include=(("1", "1"), ("0", "0")),
            illegal=(("0", "1"), ("1", "0")),
            description="C-DISABLE/R-DISABLE new pair is gated only when accepted with disable=1",
        ),
        CrossDef(
            "disable_with_lsrc2",
            ("disable", "lsrc2_valid"),
            include=(("0", "0"), ("0", "1"), ("1", "0")),
            illegal=(("1", "1"),),
            description="C-DISABLE,C-REPLACE-LSRC2/R-DISABLE,R-REPLACE-LSRC2 lsrc2_valid is gated by enabled",
        ),
        CrossDef(
            "disable_with_src2Type",
            ("disable", "src2Type_valid"),
            include=(("0", "0"), ("0", "1"), ("1", "0"), ("1", "1")),
            description="C-DISABLE,C-REPLACE-SRC2TYPE/R-DISABLE,R-REPLACE-SRC2TYPE src2Type_valid is not gated by enabled",
        ),
        CrossDef(
            "disable_with_rs2",
            ("disable", "rs2_zero"),
            include=(("0", "0"), ("0", "1"), ("1", "1")),
            illegal=(("1", "0"),),
            description="C-DISABLE,C-RS2/R-DISABLE,R-RS2 disable drives rs2src to zero",
        ),
    ),
    description=(
        "G-DISABLE; C-DISABLE,C-REPLACE-LSRC2,C-REPLACE-SRC2TYPE,C-RS2; "
        "transaction snapshot of old-pair hold, new-pair gating and payload-valid open scope."
    ),
)

RESET_TRANSACTION_GROUP = CoverGroupDef(
    "G-RESET-TRANSACTION",
    (
        _bit_point("reset_high", "C-RESET/R-RESET control.reset high"),
        _bit_point("clear_zero", "C-RESET/R-RESET all clear.slot1..7 and fused out_valid are zero"),
        _bit_point("post_reset_rebuilt", "C-RESET/R-RESET new legal pair rebuilds clear/out_valid"),
        _bit_point("payload_residual_open", "C-RESET-PAYLOAD payload/rs2src residual after reset; open scope"),
    ),
    crosses=(
        CrossDef(
            "reset_with_clear",
            ("reset_high", "clear_zero"),
            include=(("1", "1"), ("0", "0"), ("0", "1")),
            illegal=(("1", "0"),),
            description="C-RESET/R-RESET reset high forces clear/out_valid zero",
        ),
        CrossDef(
            "reset_with_rebuild",
            ("reset_high", "post_reset_rebuilt"),
            include=(("1", "0"), ("0", "0"), ("0", "1")),
            illegal=(("1", "1"),),
            description="C-RESET/R-RESET new pair rebuilds only after reset release",
        ),
    ),
    description=(
        "G-RESET; C-RESET,C-RESET-PAYLOAD; "
        "transaction snapshot of reset high/low, clear/out_valid zero, post-reset rebuild and payload residual open scope."
    ),
)

EMPTY_TRANSACTION_GROUP = CoverGroupDef(
    "G-EMPTY-TRANSACTION",
    (
        _bit_point("mode_none", "C-EMPTY/R-EMPTY observed no-match response: clear and out_valid all zero"),
        CoverPointDef("clear_vector", dict(_CLEAR_VECTOR_BINS), description="C-EMPTY,C-WAIT/R-EMPTY clear.slot1..7 vector"),
        CoverPointDef("out_valid_vector", dict(_CLEAR_VECTOR_BINS), description="C-EMPTY,C-WAIT/R-EMPTY fused out_valid vector"),
        CoverPointDef("payload_valid_mask", dict(_PAYLOAD_VALID_BINS), description="C-EMPTY/R-EMPTY payload valid mask"),
        CoverPointDef("rs2_nonzero_mask", dict(_RS2_NONZERO_BINS), description="C-EMPTY/R-EMPTY rs2src nonzero slot mask"),
        _bit_point("wait_hold", "C-WAIT/R-CLEAR ready=0 wait without a new fusion transaction"),
    ),
    crosses=(
        CrossDef(
            "no_match_with_clear",
            ("mode_none", "clear_vector"),
            include=(("1", "none"),),
            illegal=tuple(("1", name) for name in _CLEAR_VECTOR_BINS if name != "none"),
            description="C-EMPTY/R-EMPTY no-match acceptance produces no clear",
        ),
        CrossDef(
            "no_match_with_payload",
            ("mode_none", "payload_valid_mask"),
            include=(("1", "none"),),
            illegal=tuple(("1", name) for name in _PAYLOAD_VALID_BINS if name != "none"),
            description="C-EMPTY/R-EMPTY no-match acceptance produces no payload valid",
        ),
        CrossDef(
            "no_match_with_rs2",
            ("mode_none", "rs2_nonzero_mask"),
            include=(("1", "none"),),
            illegal=tuple(("1", name) for name in _RS2_NONZERO_BINS if name != "none"),
            description="C-EMPTY/R-EMPTY no-match acceptance produces all-zero rs2src",
        ),
        CrossDef(
            "wait_with_clear",
            ("wait_hold", "clear_vector"),
            include=(("1", "none"),)
            + tuple(("0", name) for name in _CLEAR_VECTOR_BINS),
            illegal=tuple(("1", name) for name in _CLEAR_VECTOR_BINS if name != "none"),
            description="C-WAIT/R-CLEAR ready=0 wait produces no new clear",
        ),
    ),
    description=(
        "G-EMPTY; C-EMPTY,C-WAIT; "
        "transaction snapshot of no-match all-zero response, payload/rs2 masks and ready=0 wait hold."
    ),
)


# ---------------------------------------------------------------------------
# Auxiliary self-check group (capture=False, isolated from formal coverage)
# ---------------------------------------------------------------------------

AUX_SELFCHECK_GROUP = CoverGroupDef(
    "AUX-SELFCHECK",
    (
        CoverPointDef(
            "definition_trace_complete",
            {
                "complete": Bin.values(1),
                "missing": Bin.illegal(Bin.values(0)),
            },
            description="AUX-SELFCHECK every formal group has requirement/checkpoint/scenario traceability",
        ),
        CoverPointDef(
            "formal_group_instances",
            {
                "positive": Bin.range(1, 64),
                "zero": Bin.illegal(Bin.values(0)),
            },
            description="AUX-SELFCHECK formal groups instantiated and registered in Execution",
        ),
        CoverPointDef(
            "formal_aux_isolation",
            {
                "isolated": Bin.values(1),
                "mixed": Bin.illegal(Bin.values(0)),
            },
            description="AUX-SELFCHECK auxiliary sampling is isolated from formal coverage JSON",
        ),
    ),
    description=(
        "AUX-SELFCHECK; not a DUT requirement and not part of formal coverage; "
        "capture=False local sampling and assertions only."
    ),
)


# ---------------------------------------------------------------------------
# Public builder and sampling helpers
# ---------------------------------------------------------------------------

FORMAL_SIGNAL_GROUPS = (
    ACCEPT_SIGNAL_GROUP,
    CLEAR_OUT_SIGNAL_GROUP,
    RS2_SIGNAL_GROUP,
    REPLACE_SIGNAL_GROUP,
)

FORMAL_TRANSACTION_GROUPS = (
    DETECT_TRANSACTION_GROUP,
    HINT_TRANSACTION_GROUP,
    CAPTURE_TRANSACTION_GROUP,
    REPLACE_MODE_TRANSACTION_GROUP,
    RS2_SOURCE_TRANSACTION_GROUP,
    DISABLE_TRANSACTION_GROUP,
    RESET_TRANSACTION_GROUP,
    EMPTY_TRANSACTION_GROUP,
)

TRANSACTION_SNAPSHOT_FIELDS = {
    "G-DETECT-TRANSACTION": (
        "mode_bit",
        "pair_slot",
        "clear_set",
        "out_valid",
        "payload_valid_mask",
        "clear_equals_out_valid",
    ),
    "G-HINT-TRANSACTION": (
        "rd_zero_mask",
        "hint_condition",
        "clear_outcome",
        "boundary_pair",
    ),
    "G-CAPTURE-TRANSACTION": (
        "hold_cycles",
        "payload_changed",
        "output_held",
    ),
    "G-REPLACE-MODE-TRANSACTION": (
        "slot_index",
        "mode_class",
        "fuOpType_low7_class",
        "fuOpType_high5_zero",
        "fuType_valid",
        "lsrc2_valid",
        "src2Type_valid",
        "selImm_valid",
        "imm_valid",
        "disable",
        "lsrc2_bits_zero_ext",
        "selImm_bits_class",
        "imm_bits_nonzero",
        "mode_low7_consistent",
    ),
    "G-RS2-SOURCE-TRANSACTION": (
        "slot_index",
        "source_class",
        "rs2_count",
        "out_valid",
        "r_match",
        "disable",
    ),
    "G-DISABLE-TRANSACTION": (
        "disable",
        "old_pair_kept",
        "new_pair_gated",
        "lsrc2_valid",
        "src2Type_valid",
        "rs2_zero",
        "payload_valid_open",
    ),
    "G-RESET-TRANSACTION": (
        "reset_high",
        "clear_zero",
        "post_reset_rebuilt",
        "payload_residual_open",
    ),
    "G-EMPTY-TRANSACTION": (
        "mode_none",
        "clear_vector",
        "out_valid_vector",
        "payload_valid_mask",
        "rs2_nonzero_mask",
        "wait_hold",
    ),
}


def _accept_fields(dut):
    fields = {}
    for i in range(8):
        fields[f"slot{i}_valid"] = getattr(dut, f"io_in_{i}_valid")
    for i in range(7):
        fields[f"ready{i}"] = getattr(dut, f"io_inReady_{i}")
    fields["reset"] = dut.reset
    fields["disable"] = dut.io_disableFusion
    return fields


def _clear_fields(dut):
    fields = {}
    for i in range(1, 8):
        fields[f"clear{i}"] = getattr(dut, f"io_clear_{i}")
    for i in range(7):
        fields[f"out{i}_valid"] = getattr(dut, f"io_out_{i}_valid")
    return fields


def _rs2_fields(dut):
    fields = {}
    for i in range(7):
        fields[f"rs2_{i}_from_rs1"] = getattr(dut, f"io_info_{i}_rs2FromRs1")
        fields[f"rs2_{i}_from_rs2"] = getattr(dut, f"io_info_{i}_rs2FromRs2")
        fields[f"rs2_{i}_from_zero"] = getattr(dut, f"io_info_{i}_rs2FromZero")
        fields[f"out{i}_valid"] = getattr(dut, f"io_out_{i}_valid")
    return fields


def _replace_fields(dut):
    fields = {}
    for i in range(7):
        fields[f"fuType_valid_{i}"] = getattr(dut, f"io_out_{i}_bits_fuType_valid")
        fields[f"fuOpType_valid_{i}"] = getattr(dut, f"io_out_{i}_bits_fuOpType_valid")
        fields[f"fuOpType_bits_{i}"] = getattr(dut, f"io_out_{i}_bits_fuOpType_bits")
        fields[f"lsrc2_valid_{i}"] = getattr(dut, f"io_out_{i}_bits_lsrc2_valid")
        fields[f"lsrc2_bits_{i}"] = getattr(dut, f"io_out_{i}_bits_lsrc2_bits")
        fields[f"src2Type_valid_{i}"] = getattr(dut, f"io_out_{i}_bits_src2Type_valid")
        fields[f"selImm_valid_{i}"] = getattr(dut, f"io_out_{i}_bits_selImm_valid")
        fields[f"selImm_bits_{i}"] = getattr(dut, f"io_out_{i}_bits_selImm_bits")
        fields[f"imm_valid_{i}"] = getattr(dut, f"io_out_{i}_bits_imm_valid")
        fields[f"imm_bits_{i}"] = getattr(dut, f"io_out_{i}_bits_imm_bits")
        fields[f"out{i}_valid"] = getattr(dut, f"io_out_{i}_valid")
    return fields


def build_signal_coverage(dut, clock=None):
    """Instantiate and bind the signal-level formal groups to real DUT pins.

    The returned groups are ready for ``Execution(backend, coverage=groups)``.
    Sampling is passive on the DUT clock rising edge; the environment must not
    drive from this helper.  ``clock`` must be the XClock owned by the Execution
    backend; it defaults to ``dut.GetXClock()``.
    """

    clock_source = dut.GetXClock() if clock is None else clock
    specifications = (
        (ACCEPT_SIGNAL_GROUP, "fusiondecoder.accept.signals", _accept_fields(dut)),
        (CLEAR_OUT_SIGNAL_GROUP, "fusiondecoder.clear_out.signals", _clear_fields(dut)),
        (RS2_SIGNAL_GROUP, "fusiondecoder.rs2.signals", _rs2_fields(dut)),
        (REPLACE_SIGNAL_GROUP, "fusiondecoder.replace.signals", _replace_fields(dut)),
    )
    groups = []
    for definition, instance, fields in specifications:
        group = definition.instantiate(instance)
        group.bind(trigger=RisingEdge(clock_source), fields=fields, strategy="auto")
        groups.append(group)
    return groups


def build_transaction_coverage():
    """Instantiate the transaction-level formal groups for monitor sampling.

    The environment must call ``sample_transaction`` from the same monitor
    consumption path that performs the independent comparison.  Do not sample
    these groups from a separate reader.
    """

    return {
        definition.name: definition.instantiate(f"fusiondecoder.{definition.name.lower()}.transaction")
        for definition in FORMAL_TRANSACTION_GROUPS
    }


def sample_transaction(group, snapshot):
    """Sample one transaction-level group from a real monitor snapshot."""

    return group.sample(snapshot)


def sample_all_transactions(groups, snapshot):
    """Sample every transaction-level group with the same real snapshot."""

    return {name: sample_transaction(group, snapshot) for name, group in groups.items()}


def build_aux_selfcheck():
    """Instantiate the isolated auxiliary self-check group with capture disabled."""

    return AUX_SELFCHECK_GROUP.instantiate("fusiondecoder.aux.selfcheck", capture=False)


__all__ = [
    "GROUP_TRACEABILITY",
    "DEFERRED_OR_OPEN",
    "CHECKPOINT_SAMPLING",
    "SAMPLING_CONTRACT",
    "COVERAGE_POLICY",
    "TRANSACTION_SNAPSHOT_FIELDS",
    "FORMAL_SIGNAL_GROUPS",
    "FORMAL_TRANSACTION_GROUPS",
    "ACCEPT_SIGNAL_GROUP",
    "CLEAR_OUT_SIGNAL_GROUP",
    "RS2_SIGNAL_GROUP",
    "REPLACE_SIGNAL_GROUP",
    "DETECT_TRANSACTION_GROUP",
    "HINT_TRANSACTION_GROUP",
    "CAPTURE_TRANSACTION_GROUP",
    "REPLACE_MODE_TRANSACTION_GROUP",
    "RS2_SOURCE_TRANSACTION_GROUP",
    "DISABLE_TRANSACTION_GROUP",
    "RESET_TRANSACTION_GROUP",
    "EMPTY_TRANSACTION_GROUP",
    "AUX_SELFCHECK_GROUP",
    "build_signal_coverage",
    "build_transaction_coverage",
    "sample_transaction",
    "sample_all_transactions",
    "build_aux_selfcheck",
]
