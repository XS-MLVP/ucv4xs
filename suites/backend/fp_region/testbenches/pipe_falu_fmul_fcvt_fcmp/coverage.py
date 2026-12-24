"""Functional coverage model for IssuePipeFaluFmulFcvtFcmp.

This module only *declares* functional coverage groups, cover points, bins and
the passive sampling interface.  It deliberately does not import the native DUT
package, does not read any DUT output to build an expected value, and never
claims that a bin hit proves the design correct: bin hits are a proxy that later
stages must pair with an independent checker.

Behaviour-family -> requirement -> checkpoint -> scenario mapping
================================================================

Each :class:`CoverGroupDef` below corresponds to one design behaviour group
(G-*) and one or more checkpoints (C-*) from
``docs/spec/design/IssuePipeFaluFmulFcvtFcmp.md``.  Observations use the real
top-level ports declared in ``dut/IssuePipeFaluFmulFcvtFcmp`` and are sampled
passively on the rising edge of ``clock`` (the only clock; there is no ready /
valid handshake).  ``*WbNext`` is a combinational writeback that is registered on
the next rising edge, so it is observed on that same rising edge.

    G-ACCEPT    IPF-ACCEPT, IPF-NOBP, IPF-RESET  C-ACCEPT, C-NOBP, C-RESET
    G-BYPASS    IPF-BYPASS                       C-BYPASS
    G-DISPATCH  IPF-DISPATCH, IPF-FRM            C-DISPATCH, C-FRM
    G-ALU       IPF-ALU                          C-ALU
    G-MUL       IPF-MUL                          C-MUL
    G-CVT       IPF-CVT                          C-CVT, C-CVT-MOVE
    G-CMP       IPF-CMP                          C-CMP, C-CMP-FLAGS
    G-WRITEBACK IPF-WB                           C-WB
    G-WAKEUP    IPF-WAKEUP                       C-WAKEUP
    G-RESP      IPF-RESP                         C-RESP
    G-RECOVERY  IPF-RECOVERY                     C-RECOVERY

Open / inferred items stay as gaps and are intentionally *not* turned into
bins here (no illegal stimulus is fabricated to chase them):

    C-ENCODE     IPF-ENCODE      full ISA/config encoding table unavailable
    C-LAT0       IPF-LAT0        latency=0 FALU data aggregation unreachable/unknown
    C-ENV        IPF-ENV         external flush/load/bypass protocol unformalised
    C-CVT-HIFILL IPF-CVT-HIFILL  16/32/64-bit integer high-fill rule unresolved
    C-RDADDR     IPF-RDADDR      upstream FP read protocol inferred, unconfirmed
    C-WBTIME     IPF-WB-TIMING   downstream WbNext sampling phase inferred

The verification specification associates these with the scenarios
S-ENCODE-MAP, S-LAT0-DATA, S-ENV-PROTOCOL, S-CVT-HIFILL, S-RDADDR-GATING and
S-WB-TIMING-PHASE, all of which remain deferred.  Observation limitations that
must not be read as positive proof are also recorded here: response bits carry
no robIdx/pdest (O-RESP-ID), and ``out_fpWb*Wakeup_loadDependency_*`` /
``out_fpWbM4Wakeup_isLoad`` are measured constant 0 (O-LOADDEP), so they are not
used as bins.
"""

from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge

#: Default functional coverage target for this task (see task contract).
COVERAGE_GOAL = 100.0

#: Checkpoints that are explicitly open/inferred and therefore carry no bins.
OPEN_CHECKPOINTS = frozenset(
    {
        "C-ENCODE",
        "C-LAT0",
        "C-ENV",
        "C-CVT-HIFILL",
        "C-RDADDR",
        "C-WBTIME",
    }
)


def _bit(name: str, description: str) -> CoverPointDef:
    """A boolean 0/1 cover point over a real one-bit port."""
    return CoverPointDef(
        name,
        {"low": Bin.values(0), "high": Bin.values(1)},
        source=name,
        description=description,
    )


# ---------------------------------------------------------------------------
# G-ACCEPT: C-ACCEPT, C-NOBP, C-RESET
# ---------------------------------------------------------------------------
G_ACCEPT = CoverGroupDef(
    "accept",
    (
        _bit(
            "in_is0Next_valid",
            "C-ACCEPT C-NOBP / S-ACCEPT-BASE S-NOBP-STREAM: single-cycle offer "
            "at the in_is0Next_valid level sampled on the clock rising edge; "
            "no ready pin exists, so idle and valid cycles are the whole domain",
        ),
        _bit(
            "in_flush_valid",
            "C-ACCEPT / S-ACCEPT-FLUSH: same-cycle flush request; matching is a "
            "checker obligation, the bin only records that a flush edge occurred",
        ),
        _bit(
            "reset",
            "C-RESET / S-RESET-INFLIGHT: asynchronous active-high reset level "
            "observed at the rising edge",
        ),
    ),
    goal=COVERAGE_GOAL,
    description=(
        "G-ACCEPT; requirements IPF-ACCEPT/IPF-NOBP/IPF-RESET; "
        "checkpoints C-ACCEPT/C-NOBP/C-RESET; family scenarios "
        "S-ACCEPT-BASE/S-NOBP-STREAM/S-RESET-INFLIGHT. Flush production legality "
        "is out of domain (IPF-ENV). The is0/is1 success outputs are fixed 0 by "
        "the provided specification (P-RESP: success is reported only at "
        "ex0/ex1), so they are not binned here as a reachable high class; "
        "acceptance is evidenced by in_is0Next_valid plus the checker."
    ),
)

# ---------------------------------------------------------------------------
# G-BYPASS: C-BYPASS (C-RDADDR stays open)
# ---------------------------------------------------------------------------
G_BYPASS = CoverGroupDef(
    "bypass",
    (
        CoverPointDef(
            "out_ex0_bits_bypassCtrl_bypassDelay_0",
            {"d0": Bin.values(0), "d1": Bin.values(1), "d2": Bin.values(2),
             "d3": Bin.values(3)},
            source="out_ex0_bits_bypassCtrl_bypassDelay_0",
            description=(
                "C-BYPASS / S-BYPASS-SELECT: source 0 bypass delay class "
                "(regRd=0/1/2/3); sampled at ex0 register output on rising edge"
            ),
        ),
        CoverPointDef(
            "out_ex0_bits_bypassCtrl_bypassDelay_1",
            {"d0": Bin.values(0), "d1": Bin.values(1), "d2": Bin.values(2),
             "d3": Bin.values(3)},
            source="out_ex0_bits_bypassCtrl_bypassDelay_1",
            description=(
                "C-BYPASS / S-BYPASS-SELECT: source 1 bypass delay class"
            ),
        ),
        CoverPointDef(
            "out_ex0_bits_bypassCtrl_bypassDelay_2",
            {"d0": Bin.values(0), "d1": Bin.values(1), "d2": Bin.values(2),
             "d3": Bin.values(3)},
            source="out_ex0_bits_bypassCtrl_bypassDelay_2",
            description=(
                "C-BYPASS / S-BYPASS-SELECT: source 2 bypass delay class"
            ),
        ),
        _bit(
            "out_ex0_bits_bypassCtrl_fpRen_0",
            "C-BYPASS / S-BYPASS-SELECT: source 0 fpRen gate class",
        ),
        _bit(
            "out_ex0_bits_bypassCtrl_fpRen_1",
            "C-BYPASS / S-BYPASS-SELECT: source 1 fpRen gate class",
        ),
        _bit(
            "out_ex0_bits_bypassCtrl_fpRen_2",
            "C-BYPASS / S-BYPASS-SELECT: source 2 fpRen gate class",
        ),
        _bit(
            "out_ex0_bits_ctrl_src12Rev",
            "C-BYPASS / S-BYPASS-SELECT: src1/src2 swap class entering ex0",
        ),
    ),
    goal=COVERAGE_GOAL,
    description=(
        "G-BYPASS; requirement IPF-BYPASS; checkpoint C-BYPASS; scenario "
        "S-BYPASS-SELECT. Read-address gating (IPF-RDADDR/C-RDADDR) is an "
        "inferred upstream protocol and remains a gap, not covered here."
    ),
)

# ---------------------------------------------------------------------------
# G-DISPATCH: C-DISPATCH, C-FRM
# ---------------------------------------------------------------------------
G_DISPATCH = CoverGroupDef(
    "dispatch",
    (
        _bit(
            "out_ex0_valid",
            "C-DISPATCH / S-DISPATCH-CHANNEL: ex0 valid class; confirms a uop "
            "reached the execution stage with its locked operands",
        ),
        CoverPointDef(
            "out_ex0_bits_ctrl_latency",
            {"lat1": Bin.values(1), "lat2": Bin.values(2), "lat3": Bin.values(3)},
            source="out_ex0_bits_ctrl_latency",
            description=(
                "C-DISPATCH / S-DISPATCH-CHANNEL: latency category at ex0; "
                "FALU=1, FMUL=2, FCVT/FCMP=3 by provided specification. Only "
                "1/2/3 are legal latency classes; latency=0 is the open "
                "IPF-LAT0 path and 4..7 are not produced, so no default bin is "
                "fabricated here."
            ),
        ),
        CoverPointDef(
            "out_ex0_bits_ctrl_frm",
            {"resolved": Bin.range(0, 6)},
            source="out_ex0_bits_ctrl_frm",
            description=(
                "C-FRM / S-FRM-DYNAMIC: frm selected/latched at ex0. Per "
                "IPF-FRM a 3'b111 dynamic instruction selects the live in_frm, "
                "so the ex0 value is the resolved 0..6 rounding mode, never the "
                "3'b111 selector; the dynamic/static encoding is binned on the "
                "in_is0Next_bits_frm input point."
            ),
        ),
        CoverPointDef(
            "in_is0Next_bits_frm",
            {"dynamic": Bin.values(7), "static": Bin.range(0, 6)},
            source="in_is0Next_bits_frm",
            description=(
                "C-FRM / S-FRM-DYNAMIC: offered instruction frm class used to "
                "cross-check the dynamic/static selection"
            ),
        ),
        _bit(
            "out_ex0_bits_ctrl_fpWen",
            "C-DISPATCH / S-DISPATCH-CHANNEL: FP write-enable class at ex0",
        ),
        _bit(
            "out_ex0_bits_ctrl_gpWen",
            "C-DISPATCH / S-DISPATCH-CHANNEL: GP write-enable class at ex0",
        ),
    ),
    goal=COVERAGE_GOAL,
    description=(
        "G-DISPATCH; requirements IPF-DISPATCH/IPF-FRM; checkpoints "
        "C-DISPATCH/C-FRM; scenario S-DISPATCH-CHANNEL/S-FRM-DYNAMIC. Full "
        "fuType/opcode encoding is IPF-ENCODE/C-ENCODE open and is not binned."
    ),
)

# ---------------------------------------------------------------------------
# G-ALU: C-ALU
# ---------------------------------------------------------------------------
G_ALU = CoverGroupDef(
    "alu",
    (
        _bit(
            "out_fpWbNext_wen",
            "C-ALU / S-ALU-FLOAT: FP writeback enable class observed on the "
            "rising edge that registers WbNext",
        ),
        CoverPointDef(
            "out_robWbNext_bits_fflags",
            {"none": Bin.values(0), "any_set": Bin.range(1, 31)},
            source="out_robWbNext_bits_fflags",
            description=(
                "C-ALU / S-ALU-FLOAT: 5-bit fflags class; exact NV/DZ/OF/UF/NX "
                "semantics are an independent-model obligation, not a bin claim"
            ),
        ),
        _bit(
            "out_robWbNext_valid",
            "C-ALU / S-ALU-FLOAT: ROB writeback-valid class for the result",
        ),
    ),
    goal=COVERAGE_GOAL,
    description=(
        "G-ALU; requirement IPF-ALU; checkpoint C-ALU; scenario S-ALU-FLOAT. "
        "latency=0 aggregation (IPF-LAT0/C-LAT0) stays open. FMUL shares the FP "
        "writeback port, so this group is a family proxy, not per-opcode proof."
    ),
)

# ---------------------------------------------------------------------------
# G-MUL: C-MUL
# ---------------------------------------------------------------------------
G_MUL = CoverGroupDef(
    "mul",
    (
        CoverPointDef(
            "in_is0Next_bits_fmaSrc3Wait",
            {"ready": Bin.values(0), "wait": Bin.range(1, 3)},
            source="in_is0Next_bits_fmaSrc3Wait",
            description=(
                "C-MUL / S-MUL-FMUL-FMA: FMA third-source wait class offered by "
                "the upstream producer"
            ),
        ),
        _bit(
            "in_is0Next_bits_fmaSrc3LoadM4",
            "C-MUL / S-MUL-FMUL-FMA: FMA third-source M4 load-cancel marker class",
        ),
        _bit(
            "out_fpWbNext_wen",
            "C-MUL / S-MUL-FMUL-FMA: FMUL result FP writeback class at ex_2",
        ),
        CoverPointDef(
            "out_robWbNext_bits_fflags",
            {"none": Bin.values(0), "any_set": Bin.range(1, 31)},
            source="out_robWbNext_bits_fflags",
            description=(
                "C-MUL / S-MUL-FMUL-FMA: multiplication result fflags class"
            ),
        ),
    ),
    goal=COVERAGE_GOAL,
    description=(
        "G-MUL; requirement IPF-MUL; checkpoint C-MUL; scenario "
        "S-MUL-FMUL-FMA. FMA forwarding versus direct FADD and single final "
        "writeback are checker obligations, not bin-hit claims."
    ),
)

# ---------------------------------------------------------------------------
# G-CVT: C-CVT, C-CVT-MOVE
# ---------------------------------------------------------------------------
G_CVT = CoverGroupDef(
    "cvt",
    (
        _bit(
            "out_gpWbNext_wen",
            "C-CVT / S-CVT-NUMERIC: integer-target FCVT writeback class at ex_3",
        ),
        _bit(
            "out_fpWbNext_wen",
            "C-CVT C-CVT-MOVE / S-CVT-MOVE: FP-target FCVT/FMV writeback "
            "class at ex_3 (move-class writes must carry zero fflags)",
        ),
        CoverPointDef(
            "out_robWbNext_bits_fflags",
            {"none": Bin.values(0), "any_set": Bin.range(1, 31)},
            source="out_robWbNext_bits_fflags",
            description=(
                "C-CVT / S-CVT-NUMERIC: conversion fflags class; move-class "
                "fflags must be zero and is checked independently"
            ),
        ),
        CoverPointDef(
            "out_ex0_bits_ctrl_latency",
            {"ex_3": Bin.values(3), "other": Bin.default()},
            source="out_ex0_bits_ctrl_latency",
            description=(
                "C-CVT / S-CVT-NUMERIC: ex_3 latency class at ex0 for CVT/FCMP"
            ),
        ),
    ),
    goal=COVERAGE_GOAL,
    description=(
        "G-CVT; requirement IPF-CVT; checkpoints C-CVT/C-CVT-MOVE; scenarios "
        "S-CVT-NUMERIC/S-CVT-MOVE. Integer high-fill (IPF-CVT-HIFILL/"
        "C-CVT-HIFILL) and full SEW encoding (C-ENCODE) remain open."
    ),
)

# ---------------------------------------------------------------------------
# G-CMP: C-CMP, C-CMP-FLAGS
# ---------------------------------------------------------------------------
G_CMP = CoverGroupDef(
    "cmp",
    (
        _bit(
            "out_gpWbNext_wen",
            "C-CMP / S-CMP-BOOL: GP comparison writeback-enable class at ex_3",
        ),
        CoverPointDef(
            "out_gpWbNext_data",
            {"false": Bin.values(0), "true": Bin.values(1),
             "other": Bin.default()},
            source="out_gpWbNext_data",
            description=(
                "C-CMP / S-CMP-BOOL: 64-bit comparison result observed by its "
                "low-boolean class (0/1); the exact truth table is an "
                "independent-model obligation"
            ),
        ),
        CoverPointDef(
            "out_robWbNext_bits_fflags",
            {"none": Bin.values(0), "any_set": Bin.range(1, 31)},
            source="out_robWbNext_bits_fflags",
            description=(
                "C-CMP-FLAGS / S-CMP-NAN-FLAGS: comparison fflags class, "
                "including signaling-NaN NV and quiet-NaN classes"
            ),
        ),
        CoverPointDef(
            "out_ex0_bits_ctrl_latency",
            {"ex_3": Bin.values(3), "other": Bin.default()},
            source="out_ex0_bits_ctrl_latency",
            description=(
                "C-CMP / S-CMP-BOOL: ex_3 latency class for comparison results"
            ),
        ),
    ),
    goal=COVERAGE_GOAL,
    description=(
        "G-CMP; requirement IPF-CMP; checkpoints C-CMP/C-CMP-FLAGS; scenarios "
        "S-CMP-BOOL/S-CMP-NAN-FLAGS. NaN/Inf/zero truth and NV propagation are "
        "checked by an independent model, not inferred from a bin."
    ),
)

# ---------------------------------------------------------------------------
# G-WRITEBACK: C-WB (C-WBTIME stays open)
# ---------------------------------------------------------------------------
G_WRITEBACK = CoverGroupDef(
    "writeback",
    (
        _bit(
            "out_fpWbNext_wen",
            "C-WB / S-WB-EXACTLY-ONCE: FP writeback channel active on the "
            "rising edge that registers WbNext",
        ),
        _bit(
            "out_gpWbNext_wen",
            "C-WB / S-WB-EXACTLY-ONCE: GP writeback channel active",
        ),
        _bit(
            "out_robWbNext_valid",
            "C-WB / S-WB-EXACTLY-ONCE: ROB writeback-valid channel active",
        ),
        CoverPointDef(
            "out_robWbNext_bits_fflags",
            {"none": Bin.values(0), "any_set": Bin.range(1, 31)},
            source="out_robWbNext_bits_fflags",
            description=(
                "C-WB / S-WB-EXACTLY-ONCE: fflags carried on the ROB writeback"
            ),
        ),
    ),
    goal=COVERAGE_GOAL,
    description=(
        "G-WRITEBACK; requirement IPF-WB; checkpoint C-WB; scenario "
        "S-WB-EXACTLY-ONCE. Exactly-once delivery and per-robIdx association "
        "are checker obligations. WbNext sampling phase (IPF-WB-TIMING/"
        "C-WBTIME) is inferred and remains a gap."
    ),
)

# ---------------------------------------------------------------------------
# G-WAKEUP: C-WAKEUP
# ---------------------------------------------------------------------------
G_WAKEUP = CoverGroupDef(
    "wakeup",
    (
        _bit(
            "out_fpWbM2Wakeup_wen",
            "C-WAKEUP / S-WAKEUP-CLASS: M2 wakeup enable class (registered)",
        ),
        _bit(
            "out_fpWbM4Wakeup_wen",
            "C-WAKEUP / S-WAKEUP-CLASS: M4 wakeup enable class (same-cycle comb)",
        ),
        _bit(
            "out_wakeupF2I_wen",
            "C-WAKEUP / S-WAKEUP-CLASS: integer wakeup enable class",
        ),
        CoverPointDef(
            "out_busyTableF2I",
            {"empty": Bin.values(0), "busy": Bin.range(1, 7)},
            source="out_busyTableF2I",
            description=(
                "C-WAKEUP / S-WAKEUP-CLASS: 3-bit busy-table snapshot class"
            ),
        ),
        _bit(
            "out_fpWbM2WakeupIs1Lat",
            "C-WAKEUP / S-WAKEUP-CANCEL: is1-latency M2 candidate class used "
            "for load-cancel suppression checks",
        ),
    ),
    goal=COVERAGE_GOAL,
    description=(
        "G-WAKEUP; requirement IPF-WAKEUP; checkpoint C-WAKEUP; scenarios "
        "S-WAKEUP-CLASS/S-WAKEUP-CANCEL. loadDependency/isLoad outputs are "
        "constant 0 (O-LOADDEP) and are not used as positive bins."
    ),
)

# ---------------------------------------------------------------------------
# G-RESP: C-RESP
# ---------------------------------------------------------------------------
G_RESP = CoverGroupDef(
    "resp",
    (
        _bit("out_is0Resp_fail", "C-RESP / S-RESP-FAIL: is0 fail class"),
        _bit("out_ex0Resp_success", "C-RESP / S-RESP-SUCCESS: ex0 success class"),
        _bit("out_ex0Resp_fail", "C-RESP / S-RESP-FAIL: ex0 fail class"),
        _bit("out_ex1Resp_success", "C-RESP / S-RESP-SUCCESS: ex1 success class"),
        _bit("out_ex1Resp_fail", "C-RESP / S-RESP-FAIL: ex1 fail class"),
        _bit(
            "out_is0Resp_srcCancel_0",
            "C-RESP / S-RESP-FAIL: source-0 cancellation class at is0",
        ),
        _bit(
            "out_is0Resp_srcCancel_1",
            "C-RESP / S-RESP-FAIL: source-1 cancellation class at is0",
        ),
        _bit(
            "out_is0Resp_srcCancel_2",
            "C-RESP / S-RESP-FAIL: source-2 cancellation class at is0",
        ),
        _bit(
            "out_ex0RespFailLat1Next",
            "C-RESP / S-RESP-LAT1NEXT: next-cycle ex0 fail preview class",
        ),
    ),
    goal=COVERAGE_GOAL,
    description=(
        "G-RESP; requirement IPF-RESP; checkpoint C-RESP; scenarios "
        "S-RESP-SUCCESS/S-RESP-FAIL/S-RESP-LAT1NEXT. Response bits carry no "
        "robIdx/pdest (O-RESP-ID); stage/phase association is a checker duty. "
        "The is0/is1 success outputs are fixed 0 by the provided specification "
        "(P-RESP: success is reported only at ex0/ex1), so they are not binned "
        "as reachable high classes. is1 fail is driven solely by the load-cancel "
        "path (IPF-ENV/OPEN-ENV-01), so it stays a documented gap rather than a "
        "fabricated bin."
    ),
)

# ---------------------------------------------------------------------------
# G-RECOVERY: C-RECOVERY
# ---------------------------------------------------------------------------
G_RECOVERY = CoverGroupDef(
    "recovery",
    (
        _bit(
            "in_flush_valid",
            "C-RECOVERY / S-RECOVERY-FLUSH: flush edge class consumed by the "
            "in-flight pipeline",
        ),
        _bit(
            "in_flush_bits_level",
            "C-RECOVERY / S-RECOVERY-FLUSH: flush level-match class",
        ),
        _bit(
            "in_flush_bits_robIdx_flag",
            "C-RECOVERY / S-RECOVERY-FLUSH: flushed robIdx flag class",
        ),
        _bit(
            "in_flush_bits_robIdx_isFormer",
            "C-RECOVERY / S-RECOVERY-FLUSH: flushed robIdx isFormer class",
        ),
        _bit(
            "out_ex0Resp_success",
            "C-RECOVERY / S-RECOVERY-FLUSH: post-recovery acceptance proxy at "
            "the ex0 completion stage (is0/is1 success are fixed 0 per P-RESP)",
        ),
    ),
    goal=COVERAGE_GOAL,
    description=(
        "G-RECOVERY; requirement IPF-RECOVERY; checkpoint C-RECOVERY; scenario "
        "S-RECOVERY-FLUSH. Load-cancel recovery (S-RECOVERY-LOADCANCEL) and "
        "external flush/load protocol legality (IPF-ENV/C-ENV) remain gaps."
    ),
)

#: All official functional coverage groups, one per design behaviour family.
FUNCTIONAL_COVER_GROUPS: tuple[CoverGroupDef, ...] = (
    G_ACCEPT,
    G_BYPASS,
    G_DISPATCH,
    G_ALU,
    G_MUL,
    G_CVT,
    G_CMP,
    G_WRITEBACK,
    G_WAKEUP,
    G_RESP,
    G_RECOVERY,
)

#: Traceability table (behaviour family -> requirements/checkpoints/scenarios).
GROUP_SPECS: dict[str, dict[str, object]] = {
    "accept": {
        "behavior_group": "G-ACCEPT",
        "requirements": ("IPF-ACCEPT", "IPF-NOBP", "IPF-RESET"),
        "checkpoints": ("C-ACCEPT", "C-NOBP", "C-RESET"),
        "scenarios": ("S-ACCEPT-BASE", "S-NOBP-STREAM", "S-RESET-INFLIGHT"),
        "sample": "rising edge of clock (accepted is a single-cycle event)",
    },
    "bypass": {
        "behavior_group": "G-BYPASS",
        "requirements": ("IPF-BYPASS",),
        "checkpoints": ("C-BYPASS",),
        "scenarios": ("S-BYPASS-SELECT",),
        "sample": "ex0 register output on the rising edge",
    },
    "dispatch": {
        "behavior_group": "G-DISPATCH",
        "requirements": ("IPF-DISPATCH", "IPF-FRM"),
        "checkpoints": ("C-DISPATCH", "C-FRM"),
        "scenarios": ("S-DISPATCH-CHANNEL", "S-FRM-DYNAMIC"),
        "sample": "ex0 register output on the rising edge",
    },
    "alu": {
        "behavior_group": "G-ALU",
        "requirements": ("IPF-ALU",),
        "checkpoints": ("C-ALU",),
        "scenarios": ("S-ALU-FLOAT", "S-FRM-DYNAMIC"),
        "sample": "WbNext on the rising edge that registers the ex_1 result",
    },
    "mul": {
        "behavior_group": "G-MUL",
        "requirements": ("IPF-MUL",),
        "checkpoints": ("C-MUL",),
        "scenarios": ("S-MUL-FMUL-FMA",),
        "sample": "WbNext on the rising edge that registers the ex_2 result",
    },
    "cvt": {
        "behavior_group": "G-CVT",
        "requirements": ("IPF-CVT",),
        "checkpoints": ("C-CVT", "C-CVT-MOVE"),
        "scenarios": ("S-CVT-NUMERIC", "S-CVT-MOVE"),
        "sample": "WbNext on the rising edge that registers the ex_3 result",
    },
    "cmp": {
        "behavior_group": "G-CMP",
        "requirements": ("IPF-CMP",),
        "checkpoints": ("C-CMP", "C-CMP-FLAGS"),
        "scenarios": ("S-CMP-BOOL", "S-CMP-NAN-FLAGS"),
        "sample": "WbNext on the rising edge that registers the ex_3 result",
    },
    "writeback": {
        "behavior_group": "G-WRITEBACK",
        "requirements": ("IPF-WB",),
        "checkpoints": ("C-WB",),
        "scenarios": ("S-WB-EXACTLY-ONCE",),
        "sample": "fp/gp/rob WbNext on the registering rising edge",
    },
    "wakeup": {
        "behavior_group": "G-WAKEUP",
        "requirements": ("IPF-WAKEUP",),
        "checkpoints": ("C-WAKEUP",),
        "scenarios": ("S-WAKEUP-CLASS", "S-WAKEUP-CANCEL"),
        "sample": "registered M2 / same-cycle M4 / F2I on the rising edge",
    },
    "resp": {
        "behavior_group": "G-RESP",
        "requirements": ("IPF-RESP",),
        "checkpoints": ("C-RESP",),
        "scenarios": ("S-RESP-SUCCESS", "S-RESP-FAIL", "S-RESP-LAT1NEXT"),
        "sample": "response bits per pipeline stage on the rising edge",
    },
    "recovery": {
        "behavior_group": "G-RECOVERY",
        "requirements": ("IPF-RECOVERY",),
        "checkpoints": ("C-RECOVERY",),
        "scenarios": ("S-RECOVERY-FLUSH",),
        "sample": "flush inputs and post-recovery response on the rising edge",
    },
}


#: Explicit sampling phase for each group.  ``clock`` is the only clock and there
#: is no ready/valid handshake, so every group samples on ``RisingEdge(clock)``;
#: the distinction below is *which* pipeline result that edge presents.
#:
#: ``valid_condition`` is the legality gate a later test must establish (never a
#: value read back from the DUT).  ``comparison`` names the future checker duty:
#: coverage only records that the class occurred, it never decides correctness.
SAMPLING_PHASES: dict[str, dict[str, str]] = {
    "accept": {
        "trigger": "RisingEdge(clock)",
        "phase": "single-cycle accept event at the is0 boundary",
        "valid_condition": "offered uop legal; reset released; flush legality external",
        "comparison": "checker compares accepted robIdx history and flush match",
    },
    "bypass": {
        "trigger": "RisingEdge(clock)",
        "phase": "ex0 register output / combinational latch on the rising edge",
        "valid_condition": "valid uop in ex0; bypassDelay/fpRen in legal domain",
        "comparison": "independent bypass model compares data_src_0..2 per source",
    },
    "dispatch": {
        "trigger": "RisingEdge(clock)",
        "phase": "ex0 register output on the rising edge",
        "valid_condition": "out_ex0_valid and legal fuType/latency/frm offer",
        "comparison": "checker compares locked ctrl/latency/frm against stimulus",
    },
    "alu": {
        "trigger": "RisingEdge(clock)",
        "phase": "FALU ex_1 result presented on WbNext at the registering edge",
        "valid_condition": "FADD/FMA legal uop; frm legal",
        "comparison": "independent IEEE-754 model compares data and 5-bit fflags",
    },
    "mul": {
        "trigger": "RisingEdge(clock)",
        "phase": "FMUL ex_2 result presented on WbNext at the registering edge",
        "valid_condition": "FMUL/FMA legal uop; third-source state legal",
        "comparison": "independent multiply/FMA model compares data, fflags, latency",
    },
    "cvt": {
        "trigger": "RisingEdge(clock)",
        "phase": "FCVT ex_3 result presented on WbNext at the registering edge",
        "valid_condition": "legal FCVT/FMV uop and SEW/rounding (encoding open)",
        "comparison": "independent ISA/IEEE-754 conversion model compares data/flags",
    },
    "cmp": {
        "trigger": "RisingEdge(clock)",
        "phase": "FCMP ex_3 result presented on WbNext at the registering edge",
        "valid_condition": "legal FEQ/FLT/FLE/FCLASS uop and operands",
        "comparison": "independent compare model compares boolean data and fflags",
    },
    "writeback": {
        "trigger": "RisingEdge(clock)",
        "phase": "WbNext is combinational and registered on the next rising edge",
        "valid_condition": "at least one live result lane has a valid uop",
        "comparison": "robIdx ledger checks exactly-once fp/gp/rob delivery",
    },
    "wakeup": {
        "trigger": "RisingEdge(clock)",
        "phase": "M2 registered / M4 same-cycle combinational / F2I on rising edge",
        "valid_condition": "legal latency/fpWen/gpWen/fuType; M4 FMA wait state",
        "comparison": "independent wakeup-class model plus busy-table snapshot",
    },
    "resp": {
        "trigger": "RisingEdge(clock)",
        "phase": "per-stage response bits sampled at the rising edge",
        "valid_condition": "legal rd_fail/ldCancel/ex0RespFailLat1 inputs",
        "comparison": "checker enforces fail/success/cancel exclusivity and no writeback",
    },
    "recovery": {
        "trigger": "RisingEdge(clock)",
        "phase": "flush input level and post-recovery response at the rising edge",
        "valid_condition": "flush match info legal; protocol legality external (IPF-ENV)",
        "comparison": "checker reconciles flushed robIdx with absent writeback/wakeup",
    },
}

#: No cover-group uses ``Bin.ignore`` or cross definitions.  Exact fuType/opcode
#: crossings are deferred with IPF-ENCODE/C-ENCODE, and the scenarios that would
#: justify specific crosses (FMA x FALU, CVT x SEW, CMP x NaN, WB x latency,
#: WAKEUP/RESP x cancel) are checker obligations until the encoding table is
#: confirmed.  Crosses are therefore intentionally not fabricated here rather
#: than deleted to obtain a green result.
CROSS_POLICY = "no crosses: high-risk crossings gated by IPF-ENCODE/C-ENCODE"


# ---------------------------------------------------------------------------
# Auxiliary self-check group (capture=False: never part of functional credit)
# ---------------------------------------------------------------------------
SELFCHECK_GROUP = CoverGroupDef(
    "selfcheck",
    (
        CoverPointDef(
            "clock",
            {"low": Bin.values(0), "high": Bin.values(1)},
            source="clock",
            description=(
                "harness self-check: proves the declared sampling path and bin "
                "engine execute; not a functional checkpoint"
            ),
        ),
    ),
    goal=COVERAGE_GOAL,
    description=(
        "Auxiliary capture=False self-check group. It is sampled locally and "
        "asserted with report(); it must never appear as a functional group in "
        "the signed full-run coverage report."
    ),
)


def observed_fields(group: CoverGroupDef) -> tuple[str, ...]:
    """Return the sorted port names one group needs bound for sampling."""
    return tuple(sorted({point.source for point in group.points if point.source}))


def all_observed_fields() -> tuple[str, ...]:
    """Return every real port name referenced by any functional group."""
    names: set[str] = set()
    for group in FUNCTIONAL_COVER_GROUPS:
        names.update(observed_fields(group))
    return tuple(sorted(names))


def instantiate_functional_coverage(
    instance_prefix: str = "issuepipe",
) -> tuple[object, ...]:
    """Instantiate (but do not bind) every functional cover group.

    Used by coverage self-checks that must not need a live DUT.  Each group
    keeps the default ``capture=True`` so it is eligible for the signed report.
    """
    return tuple(
        group.instantiate(f"{instance_prefix}.{group.name}")
        for group in FUNCTIONAL_COVER_GROUPS
    )


def build_functional_coverage(
    clock,
    fields,
    *,
    instance_prefix: str = "issuepipe",
    strategy: str = "auto",
) -> tuple[object, ...]:
    """Bind every functional group to the real ports and sample on ``clock``.

    ``fields`` maps a real port name to the source that carries it (for example
    a native ``XData`` pin).  Only the ports a group actually uses are bound.
    The returned groups are passed to ``Execution(backend, coverage=[...])`` by
    the environment stage; binding here performs no simulation and no comparison.
    """
    built = []
    for group_def in FUNCTIONAL_COVER_GROUPS:
        used = observed_fields(group_def)
        missing = [name for name in used if name not in fields]
        if missing:
            raise KeyError(
                f"coverage group {group_def.name!r} is missing real ports: {missing}"
            )
        group = group_def.instantiate(f"{instance_prefix}.{group_def.name}")
        group.bind(
            trigger=RisingEdge(clock),
            fields={name: fields[name] for name in used},
            strategy=strategy,
        )
        built.append(group)
    return tuple(built)


def build_selfcheck_coverage(
    clock,
    *,
    instance_prefix: str = "issuepipe",
    strategy: str = "auto",
):
    """Bind the auxiliary ``capture=False`` self-check group (local assertions)."""
    group = SELFCHECK_GROUP.instantiate(
        f"{instance_prefix}.selfcheck", capture=False
    )
    group.bind(
        trigger=RisingEdge(clock),
        fields={"clock": clock},
        strategy=strategy,
    )
    return group


def functional_execution(backend, clock, fields, *, instance_prefix="issuepipe"):
    """Convenience factory: an ``Execution`` carrying only functional groups."""
    groups = build_functional_coverage(
        clock, fields, instance_prefix=instance_prefix
    )
    return Execution(backend, coverage=list(groups))
