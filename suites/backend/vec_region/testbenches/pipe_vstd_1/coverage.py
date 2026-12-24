"""Functional coverage model for the IssuePipeVstd_1 native DUT.

Design source : ut_project/docs/spec/design/IssuePipeVstd_1.md
Verification  : ut_project/docs/spec/verification/IssuePipeVstd_1.md
Reference     : guide_doc/ut_coverage.md (Toffee 2.4.1 coverage API)

The approved design spec requires the nine ``Coverage Summary`` bins
COV-INGRESS, COV-EX0, COV-RESP, COV-VPREAD, COV-WAKEUP, COV-BYPASS,
COV-VSTDWB, COV-FLUSH and COV-IDLE.  Each ``CoverGroupDef`` below models one
of those bins and every ``CoverPointDef.description`` carries the exact
checkpoint ID (CK-*) and requirement ID (R-*) from the design spec so that the
batched checkpoint-to-coverage traceability check can match them literally.

Sampling interface
------------------
Formal groups are bound to the *real* native pins of one ``dut`` instance by
``formal_groups(dut)`` and handed to ``Execution(backend, coverage=[...])`` by
``build_execution(backend, dut)`` on the single ``clock`` rising edge.  The
legal stimulus entry, effective sampling edge, valid qualification and the
transaction checker that performs the independent comparison are recorded per
group in ``GROUP_METADATA``.  A functional bin hit by itself is only evidence
that a stimulus class was observed; it is never evidence that an output was
independently compared.

The auxiliary self-check group ``COV_AUX_SELFTEST`` is explicitly created with
``capture=False`` so local ``report()`` assertions during environment selftest
do not pollute the formal functional coverage JSON.  Formal and auxiliary
groups are never mixed into the same JSON aggregation.
"""

from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


# ---------------------------------------------------------------------------
# Bin helpers.  A fresh Bin object is created per cover point so bin objects
# are never shared between cover points.
# ---------------------------------------------------------------------------
def _low_high():
    """Two-state bin for a one-bit valid/ren/wen/select observation."""
    return {"low": Bin.values(0), "high": Bin.values(1)}


def _enumerated(prefix, values):
    """One bin per enumerated value (sizes are small, so no sampling loss)."""
    return {f"{prefix}_{value:x}": Bin.values(value) for value in values}


def _constant(value, name="present"):
    """Single bin documenting a contractually constant output."""
    return {name: Bin.values(value)}


# ---------------------------------------------------------------------------
# Formal functional coverage groups (nine required Coverage Summary bins).
# ---------------------------------------------------------------------------
COV_INGRESS = CoverGroupDef(
    "issuepipe_ingress",
    (
        CoverPointDef(
            "is0_accept",
            _low_high(),
            description=(
                "CK-INGRESS (R-PIPE-ACCEPT): in_is0Next_valid low=idle "
                "high=implicitly accepted uop on clock rising edge"
            ),
        ),
        CoverPointDef(
            "ex0_fire",
            _low_high(),
            description=(
                "CK-PIPE-ADV (R-PIPE-ADV): out_ex0_valid low=no ex0 item "
                "high=is2 item advanced to ex0"
            ),
        ),
    ),
)

COV_EX0 = CoverGroupDef(
    "issuepipe_ex0",
    (
        CoverPointDef(
            "ex0_valid",
            _low_high(),
            description=(
                "CK-EX0-OUT (R-EX0-OUT): out_ex0_valid fire/no-fire on a "
                "non-reset rising edge"
            ),
        ),
        CoverPointDef(
            "ctrl_latency",
            _enumerated("latency", (0, 1, 2, 3)),
            description=(
                "CK-EX0-OUT (R-EX0-OUT): out_ex0_bits_ctrl_latency captured "
                "class 0..3 for the ex0 payload comparison"
            ),
        ),
        CoverPointDef(
            "bypass_delay",
            _enumerated("delay", (0, 1, 2, 3)),
            description=(
                "CK-EX0-OUT (R-EX0-OUT): out_ex0_bits_bypassCtrl_bypassDelay_0 "
                "captured group select"
            ),
        ),
        CoverPointDef(
            "bypass_vpren",
            _low_high(),
            description=(
                "CK-EX0-OUT (R-EX0-OUT): out_ex0_bits_bypassCtrl_vpRen_0 "
                "captured select enable"
            ),
        ),
    ),
)

COV_RESP = CoverGroupDef(
    "issuepipe_resp",
    (
        CoverPointDef(
            "is0_fail",
            _low_high(),
            description=(
                "CK-RESP-FAIL (R-RESP-IS0FAIL): out_is0Resp_fail pulse with "
                "is0 progress suppression"
            ),
        ),
        CoverPointDef(
            "is0_success",
            _constant(0),
            description=(
                "CK-RESP-FAIL (R-RESP-IS0FAIL): out_is0Resp_success is "
                "constant zero in this instance"
            ),
        ),
        CoverPointDef(
            "is0_rd_fail",
            _low_high(),
            description=(
                "CK-RESP-FAIL (R-RESP-IS0FAIL): in_is0RdFail control input "
                "for the fail AND term"
            ),
        ),
        CoverPointDef(
            "is0_ld_cancel",
            _low_high(),
            description=(
                "CK-RESP-FAIL (R-RESP-IS0FAIL): in_is0LdCancel control input "
                "for the fail AND term"
            ),
        ),
        CoverPointDef(
            "is1_success",
            _low_high(),
            description=(
                "CK-RESP-SUCC (R-RESP-IS1SUCC): out_is1Resp_success equals "
                "is2Next validity; paired with the is2 acceptance check"
            ),
        ),
        CoverPointDef(
            "is1_fail",
            _constant(0),
            description=(
                "CK-RESP-SUCC (R-RESP-IS1SUCC): out_is1Resp_fail is constant "
                "zero in this instance"
            ),
        ),
    ),
)

COV_VPREAD = CoverGroupDef(
    "issuepipe_vpread",
    (
        CoverPointDef(
            "ren",
            _low_high(),
            description=(
                "CK-VPREAD (R-VPREAD-ADDR): out_is1VpRdAddrNext_0_ren is "
                "is1Next valid AND vpRen_0"
            ),
        ),
        CoverPointDef(
            "addr",
            _enumerated("addr", (0x00, 0x2C, 0x7F)),
            description=(
                "CK-VPREAD (R-VPREAD-ADDR): out_is1VpRdAddrNext_0_addr "
                "= psrc_0[6:0]; boundary 0x00, scenario 0x2C and 0xFF->0x7F"
            ),
        ),
        CoverPointDef(
            "chanel",
            _enumerated("chanel", (0, 5, 7)),
            description=(
                "CK-VPREAD (R-VPREAD-ADDR): out_is1VpRdAddrNext_0_chanelIdx "
                "metadata passthrough"
            ),
        ),
        CoverPointDef(
            "data_capture",
            _low_high(),
            description=(
                "CK-VPREAD-DATA (R-VPREAD-DATA): out_ex0_valid marks that a "
                "captured in_is2VpRdDataNext_0_data value is available; the "
                "128-bit data is compared by the transaction checker"
            ),
        ),
    ),
)

COV_WAKEUP = CoverGroupDef(
    "issuepipe_wakeup",
    (
        CoverPointDef(
            "wen",
            _low_high(),
            description=(
                "CK-WAKEUP (R-WAKEUP): out_vpWbM3Wakeup_wen for is0/is1 "
                "latency 0/1, vpWen and fuType[23]/[25] exclusion"
            ),
        ),
        CoverPointDef(
            "delay",
            _constant(0),
            description=(
                "CK-WAKEUP (R-WAKEUP): out_vpWbM3Wakeup_delay is constant zero"
            ),
        ),
        CoverPointDef(
            "pdest",
            _enumerated("pdest", (0x00, 0x05, 0x42, 0x47, 0x7B)),
            description=(
                "CK-WAKEUP (R-WAKEUP): out_vpWbM3Wakeup_pdest low-seven-bit "
                "values: 0x80->0x00, individual 0x05/0x7B and OR 0x47"
            ),
        ),
        CoverPointDef(
            "latency",
            _enumerated("latency", (0, 1, 2, 3)),
            description=(
                "CK-WAKEUP (R-WAKEUP): in_is0Next_bits_latency class 0..3; "
                "only 0/1 may wake and >=2 must not"
            ),
        ),
        CoverPointDef(
            "vpwen",
            _low_high(),
            description=(
                "CK-WAKEUP (R-WAKEUP): in_is0Next_bits_vpWen required for wen"
            ),
        ),
    ),
)

COV_BYPASS = CoverGroupDef(
    "issuepipe_bypass",
    (
        CoverPointDef(
            "delay",
            _enumerated("delay", (0, 1, 2, 3)),
            description=(
                "CK-BYPASS (R-BYPASS): out_ex0_bits_bypassCtrl_bypassDelay_0 "
                "selects M1/W0/W1/read-data"
            ),
        ),
        CoverPointDef(
            "source",
            _enumerated("source", tuple(range(0, 7))),
            description=(
                "CK-BYPASS (R-BYPASS): out_ex0_bits_bypassCtrl_bypassSource_0_idx "
                "channels 0..6"
            ),
        ),
        CoverPointDef(
            "source_alias",
            _enumerated("source", (7,)),
            description=(
                "CK-BYPASS (R-BYPASS): bypassSource_0_idx=7 alias bin; "
                "deferred under O-BYPASS-ALIAS until an independent model exists"
            ),
        ),
        CoverPointDef(
            "vpren",
            _low_high(),
            description=(
                "CK-BYPASS (R-BYPASS): out_ex0_bits_bypassCtrl_vpRen_0 gates "
                "the bypass overlay"
            ),
        ),
        CoverPointDef(
            "gpren",
            _low_high(),
            description=(
                "CK-BYPASS (R-BYPASS): out_ex0_bits_bypassCtrl_gpRen_0 "
                "clears the read-data base value"
            ),
        ),
        CoverPointDef(
            "fpren",
            _low_high(),
            description=(
                "CK-BYPASS (R-BYPASS): out_ex0_bits_bypassCtrl_fpRen_0 "
                "clears the read-data base value"
            ),
        ),
        CoverPointDef(
            "sqwb_valid",
            _low_high(),
            description=(
                "CK-BYPASS (R-BYPASS): out_sqWbNext_valid qualifies the "
                "out_sqWbNext_bits_data comparison on the writeback cycle"
            ),
        ),
    ),
)

COV_VSTDWB = CoverGroupDef(
    "issuepipe_vstdwb",
    (
        CoverPointDef(
            "robwb_valid",
            _low_high(),
            description=(
                "CK-VSTDWB (R-VSTDWB): out_robWbNext_valid; only valid wide "
                "when ex0 valid, fuType[17] and latency==0"
            ),
        ),
        CoverPointDef(
            "sqwb_valid",
            _low_high(),
            description=(
                "CK-VSTDWB (R-VSTDWB): out_sqWbNext_valid paired with the "
                "rob_wb valid and payload checks"
            ),
        ),
        CoverPointDef(
            "sqwb_futype",
            {"vstd": Bin.values(0x00020000)},
            description=(
                "CK-VSTDWB (R-VSTDWB): out_sqWbNext_bits_fuType is the "
                "constant 32'h00020000 VSTD FU select"
            ),
        ),
        CoverPointDef(
            "ex0_latency",
            _enumerated("latency", (0, 1)),
            description=(
                "CK-VSTDWB (R-VSTDWB): latency==0 writeback vs non-zero "
                "suppression class"
            ),
        ),
        CoverPointDef(
            "ex0_valid",
            _low_high(),
            description=(
                "CK-VSTDWB (R-VSTDWB): out_ex0_valid gate for VSTD writeback"
            ),
        ),
    ),
)

COV_FLUSH = CoverGroupDef(
    "issuepipe_flush",
    (
        CoverPointDef(
            "flush_valid",
            _low_high(),
            description=(
                "CK-FLUSH (R-FLUSH-FILTER): in_flush_valid enables the "
                "level/robIdx predicate"
            ),
        ),
        CoverPointDef(
            "flush_level",
            _low_high(),
            description=(
                "CK-FLUSH (R-FLUSH-FILTER): in_flush_bits_level term of the "
                "same-entry predicate"
            ),
        ),
        CoverPointDef(
            "flush_rob_flag",
            _low_high(),
            description=(
                "CK-FLUSH (R-FLUSH-FILTER): in_flush_bits_robIdx_flag term of "
                "the wrap predicate"
            ),
        ),
        CoverPointDef(
            "flush_rob_value",
            _enumerated("rob", (0x00, 0x10, 0x40, 0xFF)),
            description=(
                "CK-FLUSH (R-FLUSH-FILTER): in_flush_bits_robIdx_value "
                "representative and wrap boundary comparison classes"
            ),
        ),
        CoverPointDef(
            "flush_isformer",
            _low_high(),
            description=(
                "CK-FLUSH (R-FLUSH-FILTER): in_flush_bits_robIdx_isFormer term"
            ),
        ),
        CoverPointDef(
            "reset",
            _low_high(),
            description=(
                "CK-RESET (R-RESET): asynchronous active-high reset observed "
                "on a clock rising edge; clears all valid without clearing payload"
            ),
        ),
    ),
)

COV_IDLE = CoverGroupDef(
    "issuepipe_idle",
    (
        CoverPointDef(
            "ex0_event",
            _low_high(),
            description=(
                "CK-COVER-IDLE (R-IDLE): out_ex0_valid event vs empty cycle; "
                "empty cycle must not fabricate an ex0 item"
            ),
        ),
        CoverPointDef(
            "robwb_event",
            _low_high(),
            description=(
                "CK-COVER-IDLE (R-IDLE): out_robWbNext_valid event vs empty "
                "cycle writeback suppression"
            ),
        ),
        CoverPointDef(
            "sqwb_event",
            _low_high(),
            description=(
                "CK-COVER-IDLE (R-IDLE): out_sqWbNext_valid event vs empty "
                "cycle writeback suppression"
            ),
        ),
        CoverPointDef(
            "ren_event",
            _low_high(),
            description=(
                "CK-COVER-IDLE (R-IDLE): out_is1VpRdAddrNext_0_ren event vs "
                "empty cycle read suppression"
            ),
        ),
        CoverPointDef(
            "succ_event",
            _low_high(),
            description=(
                "CK-COVER-IDLE (R-IDLE): out_is1Resp_success event vs empty "
                "cycle response suppression"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Auxiliary local-sampling group: capture=False, never formal functional credit.
# ---------------------------------------------------------------------------
COV_AUX_SELFTEST = CoverGroupDef(
    "issuepipe_aux_selftest",
    (
        CoverPointDef(
            "ex0_valid",
            _low_high(),
            description=(
                "auxiliary selftest only: out_ex0_valid local sampling; "
                "not formal functional coverage and not a comparison"
            ),
        ),
        CoverPointDef(
            "sqwb_valid",
            _low_high(),
            description=(
                "auxiliary selftest only: out_sqWbNext_valid local sampling; "
                "not formal functional coverage and not a comparison"
            ),
        ),
    ),
)


# ---------------------------------------------------------------------------
# Traceability metadata: requirement / checkpoint / scenario / observation.
# The transaction checker that performs the independent comparison is named so
# a green bin is never mistaken for a checked DUT response.
# ---------------------------------------------------------------------------
GROUP_METADATA = {
    "issuepipe_ingress": {
        "cov": "COV-INGRESS",
        "behavior_group": "G-INGRESS",
        "requirements": ("R-PIPE-ACCEPT", "R-PIPE-ADV", "R-EX0-OUT"),
        "checkpoints": ("CK-INGRESS", "CK-PIPE-ADV", "CK-EX0-OUT"),
        "scenarios": (
            "S-INGRESS-SINGLE",
            "S-PIPE-BACK2BACK",
            "S-PIPE-BUBBLE",
            "S-EX0-PAYLOAD",
        ),
        "legal_stimulus": (
            "issue0 drives in_is0Next_valid with a stable legal uop before the "
            "rising edge; no ready/back-pressure; reset released"
        ),
        "observation": (
            "in_is0Next_valid accept phase and out_ex0_valid/four-stage "
            "arrival phase on non-reset clock rising edges"
        ),
        "sample_edge": "RisingEdge(dut.clock)",
        "comparator": (
            "env transaction scoreboard compares the accepted UID sequence and "
            "captured ex0 payload against the independent input history"
        ),
    },
    "issuepipe_ex0": {
        "cov": "COV-EX0",
        "behavior_group": "G-INGRESS",
        "requirements": ("R-EX0-OUT",),
        "checkpoints": ("CK-EX0-OUT",),
        "scenarios": ("S-EX0-PAYLOAD",),
        "legal_stimulus": (
            "an is2-valid item with distinguishable full ex0 payload advances "
            "to ex0; neighbouring bubbles and another item disambiguate delay"
        ),
        "observation": (
            "out_ex0_valid and out_ex0_bits_ctrl_*/data_src_0/bypassCtrl on the "
            "ex0 fire cycle"
        ),
        "sample_edge": "RisingEdge(dut.clock)",
        "comparator": (
            "env scoreboard compares every ex0 field with the one-cycle-delayed "
            "is2 capture (P-EX0) without reading ex0 as its own expected"
        ),
    },
    "issuepipe_resp": {
        "cov": "COV-RESP",
        "behavior_group": "G-RESP",
        "requirements": ("R-RESP-IS0FAIL", "R-RESP-IS1SUCC"),
        "checkpoints": ("CK-RESP-FAIL", "CK-RESP-SUCC"),
        "scenarios": ("S-RESP-IS0FAIL", "S-RESP-IS1SUCC"),
        "legal_stimulus": (
            "is0 valid with same-cycle RdFail/LdCancel pairs and controls; is1 "
            "valid with and without a same-entry flush"
        ),
        "observation": (
            "out_is0Resp_fail/success and out_is1Resp_success/fail with is0->is1 "
            "and is1->is2 acceptance"
        ),
        "sample_edge": "RisingEdge(dut.clock)",
        "comparator": (
            "env checker compares fail = is0&RdFail&LdCancel and success = "
            "is2Next_valid and asserts the two constant-zero directions"
        ),
    },
    "issuepipe_vpread": {
        "cov": "COV-VPREAD",
        "behavior_group": "G-VPREAD",
        "requirements": ("R-VPREAD-ADDR", "R-VPREAD-DATA"),
        "checkpoints": ("CK-VPREAD", "CK-VPREAD-DATA"),
        "scenarios": (
            "S-VPREAD-ADDR-ON",
            "S-VPREAD-ADDR-OFF",
            "S-VPREAD-DATA",
        ),
        "legal_stimulus": (
            "vpRen_0=1/0 uop transferred is0->is1 with psrc boundaries 0x00/0xFF; "
            "is1 item not flushed with distinguishable in_is2VpRdDataNext_0_data"
        ),
        "observation": (
            "out_is1VpRdAddrNext_0_ren/addr/robIdx/chanelIdx on the is1Next "
            "transfer cycle and src_0 availability on ex0"
        ),
        "sample_edge": "RisingEdge(dut.clock)",
        "comparator": (
            "env checker compares addr = psrc[6:0], metadata passthrough and the "
            "128-bit captured data by time-aligned input history"
        ),
    },
    "issuepipe_wakeup": {
        "cov": "COV-WAKEUP",
        "behavior_group": "G-WAKEUP",
        "requirements": ("R-WAKEUP",),
        "checkpoints": ("CK-WAKEUP",),
        "scenarios": (
            "S-WAKEUP-LAT0",
            "S-WAKEUP-LAT1",
            "S-WAKEUP-EXCLUDE",
            "S-WAKEUP-OR",
        ),
        "legal_stimulus": (
            "latency 0/1 and >=2, vpWen and fuType[23]/[25] exclusion "
            "combinations; same-cycle is0+is1 both waking"
        ),
        "observation": (
            "out_vpWbM3Wakeup_wen/pdest/delay on is0/is1 combination cycles"
        ),
        "sample_edge": "RisingEdge(dut.clock)",
        "comparator": (
            "env checker compares wen condition, low-seven-bit pdest and constant "
            "zero delay against the independent wakeup model"
        ),
    },
    "issuepipe_bypass": {
        "cov": "COV-BYPASS",
        "behavior_group": "G-BYPASS",
        "requirements": ("R-BYPASS",),
        "checkpoints": ("CK-BYPASS",),
        "scenarios": (
            "S-BYPASS-DELAY",
            "S-BYPASS-SOURCE",
            "S-BYPASS-RENBASE",
            "S-BYPASS-ALIAS",
        ),
        "legal_stimulus": (
            "vpRen/gpRen/fpRen combinations, bypassDelay 0..3, bypassSource 0..7 "
            "with unique writeback data; alias values are deferred"
        ),
        "observation": (
            "out_ex0_bits_bypassCtrl_* and out_sqWbNext_bits_data on a valid "
            "writeback cycle"
        ),
        "sample_edge": "RisingEdge(dut.clock)",
        "comparator": (
            "env checker compares the selected data with the independent "
            "delay/source/ren model; source 7 and bit4 remain O-BYPASS-ALIAS"
        ),
    },
    "issuepipe_vstdwb": {
        "cov": "COV-VSTDWB",
        "behavior_group": "G-VSTDWB",
        "requirements": ("R-VSTDWB",),
        "checkpoints": ("CK-VSTDWB",),
        "scenarios": ("S-VSTDWB-VALID", "S-VSTDWB-INVALID"),
        "legal_stimulus": (
            "ex0 item with fuType[17]=0/1 and latency 0/non-zero; idle/reset "
            "suppresses ex0Next for the invalid direction"
        ),
        "observation": (
            "out_robWbNext_valid and out_sqWbNext_valid/fuType/fuOpType/data/"
            "sqIdx on the ex0 writeback combination cycle"
        ),
        "sample_edge": "RisingEdge(dut.clock)",
        "comparator": (
            "env checker compares valid = ex0&fuSel&latency0, constant "
            "sqWb fuType 0x00020000 and passthrough payloads"
        ),
    },
    "issuepipe_flush": {
        "cov": "COV-FLUSH",
        "behavior_group": "G-FLUSH",
        "requirements": ("R-FLUSH-FILTER", "R-RESET"),
        "checkpoints": ("CK-FLUSH", "CK-RESET"),
        "scenarios": (
            "S-FLUSH-DISABLED",
            "S-FLUSH-SAME",
            "S-FLUSH-WRAP",
            "S-RESET-INFLIGHT",
            "S-RESET-EMPTY",
        ),
        "legal_stimulus": (
            "flush valid/level/robIdx triple aligned with an in-flight item at "
            "the four pipe boundaries; wrap combinations are deferred; reset "
            "asserted asynchronously with items in flight and on an empty pipe"
        ),
        "observation": (
            "in_flush_valid/level/robIdx and reset with the survivor/discard "
            "result at each pipe boundary"
        ),
        "sample_edge": "RisingEdge(dut.clock)",
        "comparator": (
            "env checker compares the per-item survive/discard outcome with the "
            "independent predicate model; wrap truth table is O-FLUSH-WRAP"
        ),
    },
    "issuepipe_idle": {
        "cov": "COV-IDLE",
        "behavior_group": "G-IDLE",
        "requirements": ("R-IDLE",),
        "checkpoints": ("CK-COVER-IDLE",),
        "scenarios": ("S-IDLE-BUBBLE",),
        "legal_stimulus": (
            "two or more consecutive in_is0Next_valid=0 cycles, then a legal uop, "
            "then drain bubbles with no reset"
        ),
        "observation": (
            "out_ex0_valid/rob_wb/sq_wb/ren/success over empty-phase cycles"
        ),
        "sample_edge": "RisingEdge(dut.clock)",
        "comparator": (
            "env checker asserts empty phases produce no completion event and a "
            "bubble never fabricates a phantom item"
        ),
    },
}


# ---------------------------------------------------------------------------
# Necessary high-risk crosses.  Crosses that need several live pins or a
# transaction history are sampled from the real transaction snapshot on the
# single rising-edge path, not by fabricating a second observation channel.
# Deferred entries stay visible instead of being silently removed.
# ---------------------------------------------------------------------------
CROSS_COVERAGE = (
    {
        "id": "X-FLUSH-BOUNDARY",
        "group": "issuepipe_flush",
        "checkpoint": "CK-FLUSH",
        "dimensions": (
            "pipe boundary (accept / is0->is1 / is1->is2 / is2->ex0)",
            "level 0/1",
            "robIdx isFormer 0/1",
            "same-entry vs wrap comparison",
        ),
        "legal_domain": (
            "flush valid aligned with an in-flight item; only the valid/level/"
            "robIdx triple participates"
        ),
        "sampling": (
            "real snapshot at the containing rising edge plus the surviving/"
            "discarded UID ledger of the in-flight items"
        ),
        "scenarios": ("S-FLUSH-DISABLED", "S-FLUSH-SAME", "S-FLUSH-WRAP"),
        "status": (
            "S-FLUSH-SAME active at all four boundaries; S-FLUSH-WRAP deferred "
            "under O-FLUSH-WRAP until an independent predicate model exists"
        ),
    },
    {
        "id": "X-BYPASS-SELECT",
        "group": "issuepipe_bypass",
        "checkpoint": "CK-BYPASS",
        "dimensions": (
            "bypassDelay 0/1/2/3",
            "bypassSource 0..6 (alias 7 deferred)",
            "vpRen/gpRen/fpRen base-clear combination",
        ),
        "legal_domain": (
            "vpRen_0=1 for channel selection; writeback data stable before the "
            "is2->ex0 capture edge"
        ),
        "sampling": (
            "real snapshot at the is2->ex0 capture and out_sqWbNext_bits_data "
            "on a valid writeback cycle"
        ),
        "scenarios": (
            "S-BYPASS-DELAY",
            "S-BYPASS-SOURCE",
            "S-BYPASS-RENBASE",
            "S-BYPASS-ALIAS",
        ),
        "status": (
            "delay x source 0..6 x ren active; source 7 and bit4 ignore deferred "
            "under O-BYPASS-ALIAS"
        ),
    },
    {
        "id": "X-WAKEUP-COND",
        "group": "issuepipe_wakeup",
        "checkpoint": "CK-WAKEUP",
        "dimensions": (
            "latency 0/1/>=2",
            "vpWen 0/1",
            "fuType[23] and fuType[25] exclusion",
            "same-cycle is0+is1 OR",
        ),
        "legal_domain": (
            "is0/is1 valid with vpWen and the exclusion bits; only the low seven "
            "pdest bits are observed"
        ),
        "sampling": (
            "real snapshot on the is0/is1 combination cycle; same-cycle pdest "
            "OR is checked as a single wen/pdest/delay tuple"
        ),
        "scenarios": (
            "S-WAKEUP-LAT0",
            "S-WAKEUP-LAT1",
            "S-WAKEUP-EXCLUDE",
            "S-WAKEUP-OR",
        ),
        "status": (
            "all four wakeup scenarios active; system legality of same-cycle "
            "merge remains O-WAKEUP-MERGE (non-blocking, disclosed)"
        ),
    },
    {
        "id": "X-RESP-CONTROL",
        "group": "issuepipe_resp",
        "checkpoint": "CK-RESP-FAIL",
        "dimensions": (
            "RdFail x LdCancel = 00/10/01/11",
            "is1 success with and without a same-entry flush",
        ),
        "legal_domain": (
            "control signals aligned on the same cycle as the is0/is1 item; no "
            "robIdx identity match is required by this DUT"
        ),
        "sampling": (
            "real snapshot at the is0/is1 cycle with the UID progress ledger"
        ),
        "scenarios": ("S-RESP-IS0FAIL", "S-RESP-IS1SUCC"),
        "status": "all active; both constant-zero directions are also binned",
    },
    {
        "id": "X-VPREAD-PHASE",
        "group": "issuepipe_vpread",
        "checkpoint": "CK-VPREAD-DATA",
        "dimensions": (
            "vpRen 0/1",
            "psrc boundary 0x00/0xFF",
            "is1Next transfer vs is2 capture phase",
            "bubble vs valid history",
        ),
        "legal_domain": (
            "vpRen_0 uop with stable psrc; the read-data value is stable before "
            "the is1->is2 capture edge"
        ),
        "sampling": (
            "real snapshot on the is1Next transfer cycle and the is2 capture "
            "cycle; addr and captured data are compared by time-aligned history"
        ),
        "scenarios": (
            "S-VPREAD-ADDR-ON",
            "S-VPREAD-ADDR-OFF",
            "S-VPREAD-DATA",
        ),
        "status": "active; psrc bit 7 remains out-of-domain under O-PSRC-WIDTH",
    },
    {
        "id": "X-VSTDWB-GATE",
        "group": "issuepipe_vstdwb",
        "checkpoint": "CK-VSTDWB",
        "dimensions": (
            "fuSel = fuType[17] 0/1",
            "latency == 0 vs non-zero",
            "ex0 valid vs idle/reset",
        ),
        "legal_domain": (
            "an ex0 item with captured fuType/latency; idle/reset suppresses "
            "ex0Next for the invalid direction"
        ),
        "sampling": (
            "real snapshot on the ex0 writeback combination cycle; valid and "
            "payloads are compared only when valid is asserted"
        ),
        "scenarios": ("S-VSTDWB-VALID", "S-VSTDWB-INVALID"),
        "status": "all four gate combinations active",
    },
)


# ---------------------------------------------------------------------------
# Coverage goal policy (task convention: 100% per formal bin, no silent ignore).
# ---------------------------------------------------------------------------
GOAL_POLICY = {
    "goal": (
        "100% per formal functional bin (task default); no bin is deleted or "
        "lowered to obtain a green result"
    ),
    "weight": "uniform weight 1; no weight override",
    "ignore": (
        "none silently ignored; deferred bins stay visible and cited: "
        "source_alias under O-BYPASS-ALIAS and flush-wrap crosses under "
        "O-FLUSH-WRAP"
    ),
    "cross_range": (
        "CROSS_COVERAGE lists every required high-risk cross, its dimensions, "
        "scenarios, sampling source and active/deferred state"
    ),
    "sampling": (
        "one RisingEdge(dut.clock) path per formal group via formal_groups(dut); "
        "multi-signal/transaction crosses use the real snapshot in env/tests"
    ),
}


COV_BIN_IDS = (
    "COV-INGRESS",
    "COV-EX0",
    "COV-RESP",
    "COV-VPREAD",
    "COV-WAKEUP",
    "COV-BYPASS",
    "COV-VSTDWB",
    "COV-FLUSH",
    "COV-IDLE",
)

CHECKPOINT_IDS = (
    "CK-INGRESS",
    "CK-PIPE-ADV",
    "CK-EX0-OUT",
    "CK-RESET",
    "CK-RESP-FAIL",
    "CK-RESP-SUCC",
    "CK-VPREAD",
    "CK-VPREAD-DATA",
    "CK-WAKEUP",
    "CK-BYPASS",
    "CK-VSTDWB",
    "CK-FLUSH",
    "CK-COVER-IDLE",
)

BEHAVIOR_GROUP_IDS = (
    "G-INGRESS",
    "G-FLUSH",
    "G-RESP",
    "G-VPREAD",
    "G-WAKEUP",
    "G-BYPASS",
    "G-VSTDWB",
    "G-IDLE",
)


# ---------------------------------------------------------------------------
# Real pin bindings.  Field names must match the CoverPointDef names above.
# ---------------------------------------------------------------------------
def _ingress_fields(dut):
    return {
        "is0_accept": dut.in_is0Next_valid,
        "ex0_fire": dut.out_ex0_valid,
    }


def _ex0_fields(dut):
    return {
        "ex0_valid": dut.out_ex0_valid,
        "ctrl_latency": dut.out_ex0_bits_ctrl_latency,
        "bypass_delay": dut.out_ex0_bits_bypassCtrl_bypassDelay_0,
        "bypass_vpren": dut.out_ex0_bits_bypassCtrl_vpRen_0,
    }


def _resp_fields(dut):
    return {
        "is0_fail": dut.out_is0Resp_fail,
        "is0_success": dut.out_is0Resp_success,
        "is0_rd_fail": dut.in_is0RdFail,
        "is0_ld_cancel": dut.in_is0LdCancel,
        "is1_success": dut.out_is1Resp_success,
        "is1_fail": dut.out_is1Resp_fail,
    }


def _vpread_fields(dut):
    return {
        "ren": dut.out_is1VpRdAddrNext_0_ren,
        "addr": dut.out_is1VpRdAddrNext_0_addr,
        "chanel": dut.out_is1VpRdAddrNext_0_chanelIdx,
        "data_capture": dut.out_ex0_valid,
    }


def _wakeup_fields(dut):
    return {
        "wen": dut.out_vpWbM3Wakeup_wen,
        "delay": dut.out_vpWbM3Wakeup_delay,
        "pdest": dut.out_vpWbM3Wakeup_pdest,
        "latency": dut.in_is0Next_bits_latency,
        "vpwen": dut.in_is0Next_bits_vpWen,
    }


def _bypass_fields(dut):
    return {
        "delay": dut.out_ex0_bits_bypassCtrl_bypassDelay_0,
        "source": dut.out_ex0_bits_bypassCtrl_bypassSource_0_idx,
        "source_alias": dut.out_ex0_bits_bypassCtrl_bypassSource_0_idx,
        "vpren": dut.out_ex0_bits_bypassCtrl_vpRen_0,
        "gpren": dut.out_ex0_bits_bypassCtrl_gpRen_0,
        "fpren": dut.out_ex0_bits_bypassCtrl_fpRen_0,
        "sqwb_valid": dut.out_sqWbNext_valid,
    }


def _vstdwb_fields(dut):
    return {
        "robwb_valid": dut.out_robWbNext_valid,
        "sqwb_valid": dut.out_sqWbNext_valid,
        "sqwb_futype": dut.out_sqWbNext_bits_fuType,
        "ex0_latency": dut.out_ex0_bits_ctrl_latency,
        "ex0_valid": dut.out_ex0_valid,
    }


def _flush_fields(dut):
    return {
        "flush_valid": dut.in_flush_valid,
        "flush_level": dut.in_flush_bits_level,
        "flush_rob_flag": dut.in_flush_bits_robIdx_flag,
        "flush_rob_value": dut.in_flush_bits_robIdx_value,
        "flush_isformer": dut.in_flush_bits_robIdx_isFormer,
        "reset": dut.reset,
    }


def _idle_fields(dut):
    return {
        "ex0_event": dut.out_ex0_valid,
        "robwb_event": dut.out_robWbNext_valid,
        "sqwb_event": dut.out_sqWbNext_valid,
        "ren_event": dut.out_is1VpRdAddrNext_0_ren,
        "succ_event": dut.out_is1Resp_success,
    }


def _aux_fields(dut):
    return {
        "ex0_valid": dut.out_ex0_valid,
        "sqwb_valid": dut.out_sqWbNext_valid,
    }


_FORMAL_GROUP_SPECS = (
    ("issuepipe_ingress", COV_INGRESS, _ingress_fields),
    ("issuepipe_ex0", COV_EX0, _ex0_fields),
    ("issuepipe_resp", COV_RESP, _resp_fields),
    ("issuepipe_vpread", COV_VPREAD, _vpread_fields),
    ("issuepipe_wakeup", COV_WAKEUP, _wakeup_fields),
    ("issuepipe_bypass", COV_BYPASS, _bypass_fields),
    ("issuepipe_vstdwb", COV_VSTDWB, _vstdwb_fields),
    ("issuepipe_flush", COV_FLUSH, _flush_fields),
    ("issuepipe_idle", COV_IDLE, _idle_fields),
)


# ---------------------------------------------------------------------------
# Sampling interface.
# ---------------------------------------------------------------------------
def _instantiate(definition, instance_name, capture):
    """Instantiate a group, keeping auxiliary groups out of the formal report."""
    if capture:
        return definition.instantiate(instance_name)
    try:
        return definition.instantiate(instance_name, capture=False)
    except TypeError:
        group = definition.instantiate(instance_name)
        try:
            group.capture = False
        except Exception:  # pragma: no cover - attribute may be read-only
            pass
        return group


def bind_group(definition, instance_name, field_builder, dut, capture=True, clock=None):
    """Bind one coverage group to the real DUT pins on the clock rising edge.

    ``clock`` lets the caller pass the exact clock object owned by the
    Execution backend.  A waveform/trace build may expose a backend clock that
    is not the same wrapper as ``dut.clock``; sampling must use the backend's
    object or the reactor rejects the group.
    """
    group = _instantiate(definition, instance_name, capture)
    trigger_clock = dut.clock if clock is None else clock
    group.bind(
        trigger=RisingEdge(trigger_clock),
        fields=field_builder(dut),
        strategy="auto",
    )
    return group


def formal_groups(dut, clock=None):
    """Return every formal coverage group bound to one native ``dut``."""
    return [
        bind_group(definition, f"issuepipe.{name}", builder, dut, clock=clock)
        for name, definition, builder in _FORMAL_GROUP_SPECS
    ]


def auxiliary_group(dut, clock=None):
    """Return the capture=False self-check group for local sampling."""
    return bind_group(
        COV_AUX_SELFTEST,
        "issuepipe.aux_selftest",
        _aux_fields,
        dut,
        capture=False,
        clock=clock,
    )


def build_execution(backend, dut, include_auxiliary=False):
    """Register the formal groups (and optional auxiliary group) with Execution."""
    clock = getattr(backend, "clock", None)
    coverage = formal_groups(dut, clock=clock)
    if include_auxiliary:
        coverage.append(auxiliary_group(dut, clock=clock))
    return Execution(backend, coverage=coverage)


def auxiliary_report(dut):
    """Bind the auxiliary group and return its report for local assertions."""
    return auxiliary_group(dut).report()


# ---------------------------------------------------------------------------
# Executable traceability self-check (accounting only; not DUT evidence).
# ---------------------------------------------------------------------------
def defined_checkpoint_ids():
    """Collect every checkpoint ID referenced by a formal group's metadata."""
    ids = set()
    for metadata in GROUP_METADATA.values():
        ids.update(metadata["checkpoints"])
    return ids


def traceability_issues():
    """Return a list of accounting problems; empty means the IDs reconcile."""
    issues = []

    defined = defined_checkpoint_ids()
    missing = [ck for ck in CHECKPOINT_IDS if ck not in defined]
    if missing:
        issues.append("checkpoints without a formal group: " + ", ".join(missing))

    mapped_cov = {metadata["cov"] for metadata in GROUP_METADATA.values()}
    for cov in COV_BIN_IDS:
        if cov not in mapped_cov:
            issues.append(f"coverage summary bin without a group: {cov}")

    mapped_behavior = {
        metadata["behavior_group"] for metadata in GROUP_METADATA.values()
    }
    for group in BEHAVIOR_GROUP_IDS:
        if group not in mapped_behavior:
            issues.append(f"behavior group without a coverage group: {group}")

    for name, metadata in GROUP_METADATA.items():
        if not metadata.get("sample_edge"):
            issues.append(f"{name}: missing sample edge")
        if not metadata.get("comparator"):
            issues.append(f"{name}: missing independent comparator")
        if not metadata.get("legal_stimulus"):
            issues.append(f"{name}: missing legal stimulus entry")

    cross_ids = set()
    for cross in CROSS_COVERAGE:
        cross_id = cross.get("id")
        if not cross_id:
            issues.append("cross without an id")
            continue
        if cross_id in cross_ids:
            issues.append(f"duplicate cross id: {cross_id}")
        cross_ids.add(cross_id)
        if cross.get("group") not in GROUP_METADATA:
            issues.append(f"{cross_id}: unknown formal group {cross.get('group')!r}")
        if cross.get("checkpoint") not in CHECKPOINT_IDS:
            issues.append(
                f"{cross_id}: unknown checkpoint {cross.get('checkpoint')!r}"
            )
        if not cross.get("dimensions"):
            issues.append(f"{cross_id}: missing dimensions")
        if not cross.get("sampling"):
            issues.append(f"{cross_id}: missing sampling source")
        if not cross.get("scenarios"):
            issues.append(f"{cross_id}: missing scenario trace")

    if not GOAL_POLICY.get("goal"):
        issues.append("goal policy missing goal")
    for key in ("weight", "ignore", "cross_range", "sampling"):
        if not GOAL_POLICY.get(key):
            issues.append(f"goal policy missing {key}")

    return issues


def assert_traceability():
    """Raise when the checkpoint/group/COV ledger does not reconcile."""
    issues = traceability_issues()
    if issues:
        raise AssertionError("coverage traceability issues: " + "; ".join(issues))
    return True


__all__ = [
    "COV_INGRESS",
    "COV_EX0",
    "COV_RESP",
    "COV_VPREAD",
    "COV_WAKEUP",
    "COV_BYPASS",
    "COV_VSTDWB",
    "COV_FLUSH",
    "COV_IDLE",
    "COV_AUX_SELFTEST",
    "COV_BIN_IDS",
    "CHECKPOINT_IDS",
    "BEHAVIOR_GROUP_IDS",
    "GROUP_METADATA",
    "CROSS_COVERAGE",
    "GOAL_POLICY",
    "bind_group",
    "formal_groups",
    "auxiliary_group",
    "build_execution",
    "auxiliary_report",
    "defined_checkpoint_ids",
    "traceability_issues",
    "assert_traceability",
]
