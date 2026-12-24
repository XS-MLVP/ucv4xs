"""Functional coverage model for the IssuePipeVstd native DUT.

Declarative Toffee coverage groups (``CoverGroupDef`` / ``CoverPointDef`` / ``Bin``)
derived from the accepted checkpoints ``C-*`` in
``docs/spec/design/IssuePipeVstd.md`` and the active scenarios ``S-*`` in
``docs/spec/verification/IssuePipeVstd.md``.

Scope contract
--------------
This module only *defines* functional coverage and the passive sampling interface.
A bin hit is an observation, never a comparison or a hardware pass.  The env /
Execution stage binds these groups to the real native DUT; the test/scoreboard
stage performs the independent comparison and completion accounting.  Each group
has exactly one sampling mechanism (passive ``bind`` on the rising edge of
``clock``) and its ``description`` records the requirement, checkpoint and
source scenarios so the checkpoint -> coverage trace stays auditable.

Sampling phase: every cover point is a top-level DUT signal sampled on
``posedge clock``.  Fields whose validity depends on a companion ``valid`` line
are still sampled unconditionally here; the consumer comparison (not coverage)
enforces the valid gate (for example ``sq.wb.data`` only when
``sq.wb.valid=1``, OBS-SQ-DATA-HOLD).
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef, RisingEdge

__all__ = [
    "ALL_GROUPS",
    "AUX_SELFCHECK",
    "GROUP_CHECKPOINTS",
    "GROUP_REQUIREMENTS",
    "GROUP_SCENARIOS",
    "GROUP_SIGNALS",
    "build_execution",
    "build_selfcheck_group",
    "instantiate_groups",
]


# ---------------------------------------------------------------------------
# Cover group definitions.
# ---------------------------------------------------------------------------
# Each CoverPointDef maps its ``name`` to a same-named entry in the ``fields``
# mapping produced by ``GROUP_SIGNALS`` below.  Descriptions keep the exact
# checkpoint ID plus the driving scenario IDs for traceability.

ISSUE_ACCEPT = CoverGroupDef(
    "issue_accept",
    (
        CoverPointDef(
            "request_valid",
            {"idle": Bin.values(0), "offered": Bin.values(1)},
            description="C-ACCEPT/C-PIPE: issue.request.valid sampled per posedge. S-ACC-SINGLE,S-ACC-CONSEC,S-ACC-GAP.",
        ),
        CoverPointDef(
            "ex0_valid",
            {"empty": Bin.values(0), "active": Bin.values(1)},
            description="C-ACCEPT/C-EX0: ex0.uop.valid marks an executable UID. S-ACC-SINGLE,S-ACC-CONSEC,S-EX0-EMPTY.",
        ),
        CoverPointDef(
            "is1_success",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-ACCEPT/C-RESP: resp.is1.success marks second->third stage advance. S-ACC-SINGLE,S-RESP-SUCCESS.",
        ),
    ),
    description="Requirement R-ACCEPT,R-PIPE; observe entry offer, execution-level valid and stage advance on posedge clock.",
)

ISSUE_FAILURE = CoverGroupDef(
    "issue_failure",
    (
        CoverPointDef(
            "is0_rd_fail",
            {"ok": Bin.values(0), "fail": Bin.values(1)},
            description="C-FAIL: issue.status.is0RdFail input is one term of entry failure. S-FAIL-COMBOS,S-FAIL-SUPPRESS.",
        ),
        CoverPointDef(
            "is0_ld_cancel",
            {"ok": Bin.values(0), "cancel": Bin.values(1)},
            description="C-FAIL: issue.status.is0LdCancel input is the other term of entry failure. S-FAIL-COMBOS,S-FAIL-SUPPRESS.",
        ),
        CoverPointDef(
            "is0_resp_fail",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-FAIL/C-RESP: resp.is0.fail is expected = valid AND rdFail AND ldCancel. S-FAIL-COMBOS,S-RESP-FAIL.",
        ),
    ),
    crosses=(
        # Legal entry-failure input domains (request valid); all four combinations
        # are reachable and are required by C-FAIL.
        CrossDef(
            "fail_combination",
            ("is0_rd_fail", "is0_ld_cancel"),
            description="C-FAIL: is0RdFail x is0LdCancel four legal combinations. S-FAIL-COMBOS.",
        ),
    ),
    description="Requirement R-FAIL; observe the two failure inputs and the composed entry-failure response on posedge clock.",
)

FLUSH_CANCEL = CoverGroupDef(
    "flush_cancel",
    (
        CoverPointDef(
            "flush_valid",
            {"off": Bin.values(0), "on": Bin.values(1)},
            description="C-FLUSH: control.flush.valid sampled per posedge. S-FLUSH-L0-MATCH,S-FLUSH-L1-MATCH,S-FLUSH-MISS,S-FLUSH-SAMECYCLE-PRIORITY.",
        ),
        CoverPointDef(
            "flush_level",
            {"level0": Bin.values(0), "level1": Bin.values(1)},
            description="C-FLUSH: control.flush.level selects cancel scope; meaningful only while flush_valid=1. S-FLUSH-L0-MATCH,S-FLUSH-L1-MATCH.",
        ),
        CoverPointDef(
            "rob_wb_valid",
            {"clear": Bin.values(0), "write": Bin.values(1)},
            description="C-FLUSH/C-VSTD: rob.wb.valid shows surviving vs cancelled completion. S-FLUSH-MISS,S-FLUSH-SAMECYCLE-PRIORITY.",
        ),
        CoverPointDef(
            "sq_wb_valid",
            {"clear": Bin.values(0), "write": Bin.values(1)},
            description="C-FLUSH/C-VSTD: sq.wb.valid shows surviving vs cancelled completion. S-FLUSH-MISS,S-FLUSH-SAMECYCLE-PRIORITY.",
        ),
    ),
    description="Requirement R-FLUSH; observe flush request level and downstream valid of hit/miss in-flight UIDs on posedge clock.",
)

VP_READ = CoverGroupDef(
    "vp_read",
    (
        CoverPointDef(
            "vp_rd_ren",
            {"off": Bin.values(0), "on": Bin.values(1)},
            description="C-VPREAD: vp.rdAddr.ren = advance AND vpRen; compare on posedge. S-VPREAD-ADDR,S-VPREAD-RENOFF.",
        ),
        CoverPointDef(
            "vp_rd_addr",
            {"low": Bin.range(0, 63), "high": Bin.range(64, 127)},
            description="C-VPREAD: vp.rdAddr.addr is psrc_0[6:0] (7-bit). S-VPREAD-ADDR; OBS-PSRC-ADDR high bit not exported.",
        ),
        CoverPointDef(
            "vp_rd_chanel",
            {"c0": Bin.values(0), "c1to7": Bin.range(1, 7)},
            description="C-VPREAD: vp.rdAddr.chanelIdx metadata passthrough. S-VPREAD-ADDR.",
        ),
    ),
    description="Requirement R-VPREAD; observe vector read request ren/addr/metadata on posedge clock.",
)

BYPASS = CoverGroupDef(
    "bypass",
    (
        CoverPointDef(
            "bypass_delay",
            {
                "delay0": Bin.values(0),
                "delay1": Bin.values(1),
                "delay2": Bin.values(2),
                "delay3": Bin.values(3),
            },
            description="C-BYPASS: ex0 bypassDelay_0 selects wbM1/wb0/wb1 or raw fallback. S-BYPASS-DELAY012,S-BYPASS-DELAY3.",
        ),
        CoverPointDef(
            "bypass_index",
            {
                "idx0_7_equiv": Bin.values(0, 7),
                "idx_mid": Bin.values(1, 2, 3, 4, 5, 6),
            },
            description="C-BYPASS: bypassSource_0_idx[2:0] selection domain; idx7 and idx0 select the same element, bit3 ignored (OBS-BPSRC-IDX). S-BYPASS-DELAY012.",
        ),
        CoverPointDef(
            "ex0_gp_ren",
            {"off": Bin.values(0), "on": Bin.values(1)},
            description="C-BYPASS: captured ex0 gpRen_0; any read enable clears raw data. S-BYPASS-GPFPREN-ZERO,S-BYPASS-NO-REN-KEEP.",
        ),
        CoverPointDef(
            "ex0_fp_ren",
            {"off": Bin.values(0), "on": Bin.values(1)},
            description="C-BYPASS: captured ex0 fpRen_0; gp/fp-only enable yields all-zero result. S-BYPASS-GPFPREN-ZERO,S-BYPASS-NO-REN-KEEP.",
        ),
        CoverPointDef(
            "ex0_vp_ren",
            {"off": Bin.values(0), "on": Bin.values(1)},
            description="C-BYPASS: captured ex0 vpRen_0; vpRen enables wb selection by delay/index. S-BYPASS-DELAY012,S-BYPASS-NO-REN-KEEP.",
        ),
    ),
    crosses=(
        CrossDef(
            "bypass_delay_index",
            ("bypass_delay", "bypass_index"),
            description="C-BYPASS: delay 0/1/2/3 x index boundary/middle; all bins reachable from directed samples. S-BYPASS-DELAY012,S-BYPASS-DELAY3.",
        ),
    ),
    description="Requirement R-BYPASS; observe captured bypass control at ex0 (delay, source index) on posedge clock; result compared via sq.wb.data in tests.",
)

WAKEUP = CoverGroupDef(
    "wakeup",
    (
        CoverPointDef(
            "wakeup_wen",
            {"none": Bin.values(0), "candidate": Bin.values(1)},
            description="C-WAKEUP: vp.wakeup.wen is OR of entry/second-stage candidates. S-WAKEUP-D0,S-WAKEUP-D1,S-WAKEUP-EMPTY.",
        ),
        CoverPointDef(
            "wakeup_delay",
            {"delay0": Bin.values(0)},
            description="C-WAKEUP: vp.wakeup.delay is constant zero per P-WAKEUP. S-WAKEUP-D0,S-WAKEUP-D1.",
        ),
        CoverPointDef(
            "wakeup_pdest",
            {"zero": Bin.values(0), "nonzero": Bin.range(1, 127)},
            description="C-WAKEUP: vp.wakeup.pdest is 7-bit target OR. S-WAKEUP-D0,S-WAKEUP-D1,S-WAKEUP-EMPTY; OBS-PDEST-WAKE high bit not exported.",
        ),
    ),
    description="Requirement R-WAKEUP; observe wakeup wen/pdest/delay on posedge clock; S-WAKEUP-MULTITARGET remains OPEN-WAKEUP-01 (record only).",
)

RESPONSE = CoverGroupDef(
    "response",
    (
        CoverPointDef(
            "is0_fail",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-RESP: resp.is0.fail entry-failure response. S-RESP-FAIL.",
        ),
        CoverPointDef(
            "is1_success",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-RESP: resp.is1.success second-stage advance response. S-RESP-SUCCESS.",
        ),
        CoverPointDef(
            "is0_success",
            {"const0": Bin.values(0)},
            description="C-RESP: resp.is0.success is constant zero (OBS-CONST-RESP, OPEN-CONST-01). S-RESP-CONST.",
        ),
        CoverPointDef(
            "is1_fail",
            {"const0": Bin.values(0)},
            description="C-RESP: resp.is1.fail is constant zero (OBS-CONST-RESP, OPEN-CONST-01). S-RESP-CONST.",
        ),
    ),
    description="Requirement R-RESP; observe all four response bits on posedge clock; constant bits are observations only.",
)

EXEC_OUTPUT = CoverGroupDef(
    "exec_output",
    (
        CoverPointDef(
            "ex0_valid",
            {"empty": Bin.values(0), "active": Bin.values(1)},
            description="C-EX0: ex0.uop.valid; payload judged only when valid=1. S-EX0-VALID,S-EX0-EMPTY.",
        ),
        CoverPointDef(
            "ex0_latency",
            {"zero": Bin.values(0), "nonzero": Bin.range(1, 7)},
            description="C-EX0/C-VSTD: latency payload forwarded to execution writeback. S-EX0-VALID,S-VSTD-NOCOMPLETE.",
        ),
    ),
    description="Requirement R-EX0; observe execution-level valid and latency payload on posedge clock; separate from writeback completion.",
)

VSTD_WRITEBACK = CoverGroupDef(
    "vstd_writeback",
    (
        CoverPointDef(
            "rob_wb_valid",
            {"clear": Bin.values(0), "write": Bin.values(1)},
            description="C-VSTD: rob.wb.valid completion requires valid AND select AND latency==0. S-VSTD-COMPLETE,S-VSTD-NOCOMPLETE.",
        ),
        CoverPointDef(
            "sq_wb_valid",
            {"clear": Bin.values(0), "write": Bin.values(1)},
            description="C-VSTD: sq.wb.valid completion; data only judged when valid=1 (OBS-SQ-DATA-HOLD). S-VSTD-COMPLETE,S-VSTD-NOCOMPLETE.",
        ),
        CoverPointDef(
            "sq_wb_fuType",
            {"const_00020000": Bin.masked(0x00020000, 0xFFFFFFFF, width=32)},
            description="C-VSTD: sq.wb.fuType constant 0x00020000 (OBS-CONST-SQFU, OPEN-CONST-01) recorded only. S-VSTD-COMPLETE.",
        ),
        CoverPointDef(
            "ex0_fuType_sel",
            {
                "sel0": Bin.masked(0x00000000, 0x00020000, width=32),
                "sel1": Bin.masked(0x00020000, 0x00020000, width=32),
            },
            description="C-VSTD-SEL: ex0.uop.ctrl.fuType[17] write-enable select bit (RTL inferred; characterization only). S-VSTD-SEL.",
        ),
    ),
    description="Requirement R-VSTD,R-VSTD-SEL; observe ROB/SQ completion valid and fuType on posedge clock; fuType[17] is inferred (OBS-VSTD-SEL).",
)

RESET_RECOVERY = CoverGroupDef(
    "reset_recovery",
    (
        CoverPointDef(
            "reset_active",
            {"released": Bin.values(0), "asserted": Bin.values(1)},
            description="C-RESET: control.reset asynchronous active-high sampled on posedge. S-RESET-DURING,S-RESET-RESUME.",
        ),
        CoverPointDef(
            "ex0_valid",
            {"clear": Bin.values(0), "active": Bin.values(1)},
            description="C-RESET: ex0.uop.valid must clear while reset asserted and recover after release. S-RESET-DURING,S-RESET-RESUME.",
        ),
        CoverPointDef(
            "vp_rd_ren",
            {"clear": Bin.values(0), "active": Bin.values(1)},
            description="C-RESET: vp.rdAddr.ren clears during reset and resumes after release. S-RESET-DURING,S-RESET-RESUME.",
        ),
        CoverPointDef(
            "wakeup_wen",
            {"clear": Bin.values(0), "active": Bin.values(1)},
            description="C-RESET: vp.wakeup.wen clears during reset and resumes after release. S-RESET-DURING,S-RESET-RESUME.",
        ),
        CoverPointDef(
            "rob_wb_valid",
            {"clear": Bin.values(0), "write": Bin.values(1)},
            description="C-RESET: rob.wb.valid completion clears during reset and recovers after release. S-RESET-DURING,S-RESET-RESUME.",
        ),
        CoverPointDef(
            "sq_wb_valid",
            {"clear": Bin.values(0), "write": Bin.values(1)},
            description="C-RESET: sq.wb.valid completion clears during reset and recovers after release. S-RESET-DURING,S-RESET-RESUME.",
        ),
    ),
    description="Requirement R-RESET; observe reset level and downstream valid/ren/wen during reset and after release on posedge clock.",
)


ALL_GROUPS = (
    ISSUE_ACCEPT,
    ISSUE_FAILURE,
    FLUSH_CANCEL,
    VP_READ,
    BYPASS,
    WAKEUP,
    RESPONSE,
    EXEC_OUTPUT,
    VSTD_WRITEBACK,
    RESET_RECOVERY,
)


# Auxiliary self-check group: capture=False keeps it out of the formal functional
# coverage JSON.  It is used only by local env self-checks / assertions.
AUX_SELFCHECK = CoverGroupDef(
    "selfcheck",
    (
        CoverPointDef(
            "ex0_valid",
            {"empty": Bin.values(0), "active": Bin.values(1)},
            description="AUX self-check only (capture=False); not functional coverage credit.",
        ),
    ),
    description="Auxiliary capture=False self-check group; isolated from formal functional coverage JSON.",
)


# ---------------------------------------------------------------------------
# Traceability maps (requirement / checkpoint / scenario / sampled signals).
# ---------------------------------------------------------------------------
GROUP_REQUIREMENTS = {
    "issue_accept": ("R-ACCEPT", "R-PIPE"),
    "issue_failure": ("R-FAIL",),
    "flush_cancel": ("R-FLUSH",),
    "vp_read": ("R-VPREAD",),
    "bypass": ("R-BYPASS",),
    "wakeup": ("R-WAKEUP",),
    "response": ("R-RESP",),
    "exec_output": ("R-EX0",),
    "vstd_writeback": ("R-VSTD", "R-VSTD-SEL"),
    "reset_recovery": ("R-RESET",),
}

GROUP_CHECKPOINTS = {
    "issue_accept": ("C-ACCEPT", "C-PIPE"),
    "issue_failure": ("C-FAIL",),
    "flush_cancel": ("C-FLUSH",),
    "vp_read": ("C-VPREAD",),
    "bypass": ("C-BYPASS",),
    "wakeup": ("C-WAKEUP",),
    "response": ("C-RESP",),
    "exec_output": ("C-EX0",),
    "vstd_writeback": ("C-VSTD", "C-VSTD-SEL"),
    "reset_recovery": ("C-RESET",),
}

GROUP_SCENARIOS = {
    "issue_accept": ("S-ACC-SINGLE", "S-ACC-CONSEC", "S-ACC-GAP", "S-EX0-EMPTY"),
    "issue_failure": ("S-FAIL-COMBOS", "S-FAIL-SUPPRESS", "S-RESP-FAIL"),
    "flush_cancel": (
        "S-FLUSH-L0-MATCH",
        "S-FLUSH-L1-MATCH",
        "S-FLUSH-MISS",
        "S-FLUSH-SAMECYCLE-PRIORITY",
    ),
    "vp_read": ("S-VPREAD-ADDR", "S-VPREAD-RENOFF"),
    "bypass": ("S-BYPASS-DELAY012", "S-BYPASS-DELAY3", "S-BYPASS-GPFPREN-ZERO", "S-BYPASS-NO-REN-KEEP"),
    "wakeup": ("S-WAKEUP-D0", "S-WAKEUP-D1", "S-WAKEUP-EMPTY"),
    "response": ("S-RESP-FAIL", "S-RESP-SUCCESS", "S-RESP-CONST"),
    "exec_output": ("S-EX0-VALID", "S-EX0-EMPTY"),
    "vstd_writeback": ("S-VSTD-COMPLETE", "S-VSTD-NOCOMPLETE", "S-VSTD-SEL"),
    "reset_recovery": ("S-RESET-DURING", "S-RESET-RESUME"),
}

# Cover point name -> native DUT attribute name for the passive fields mapping.
GROUP_SIGNALS = {
    "issue_accept": {
        "request_valid": "in_is0Next_valid",
        "ex0_valid": "out_ex0_valid",
        "is1_success": "out_is1Resp_success",
    },
    "issue_failure": {
        "is0_rd_fail": "in_is0RdFail",
        "is0_ld_cancel": "in_is0LdCancel",
        "is0_resp_fail": "out_is0Resp_fail",
    },
    "flush_cancel": {
        "flush_valid": "in_flush_valid",
        "flush_level": "in_flush_bits_level",
        "rob_wb_valid": "out_robWbNext_valid",
        "sq_wb_valid": "out_sqWbNext_valid",
    },
    "vp_read": {
        "vp_rd_ren": "out_is1VpRdAddrNext_0_ren",
        "vp_rd_addr": "out_is1VpRdAddrNext_0_addr",
        "vp_rd_chanel": "out_is1VpRdAddrNext_0_chanelIdx",
    },
    "bypass": {
        "bypass_delay": "out_ex0_bits_bypassCtrl_bypassDelay_0",
        "bypass_index": "out_ex0_bits_bypassCtrl_bypassSource_0_idx",
        "ex0_gp_ren": "out_ex0_bits_bypassCtrl_gpRen_0",
        "ex0_fp_ren": "out_ex0_bits_bypassCtrl_fpRen_0",
        "ex0_vp_ren": "out_ex0_bits_bypassCtrl_vpRen_0",
    },
    "wakeup": {
        "wakeup_wen": "out_vpWbM3Wakeup_wen",
        "wakeup_delay": "out_vpWbM3Wakeup_delay",
        "wakeup_pdest": "out_vpWbM3Wakeup_pdest",
    },
    "response": {
        "is0_fail": "out_is0Resp_fail",
        "is1_success": "out_is1Resp_success",
        "is0_success": "out_is0Resp_success",
        "is1_fail": "out_is1Resp_fail",
    },
    "exec_output": {
        "ex0_valid": "out_ex0_valid",
        "ex0_latency": "out_ex0_bits_ctrl_latency",
    },
    "vstd_writeback": {
        "rob_wb_valid": "out_robWbNext_valid",
        "sq_wb_valid": "out_sqWbNext_valid",
        "sq_wb_fuType": "out_sqWbNext_bits_fuType",
        "ex0_fuType_sel": "out_ex0_bits_ctrl_fuType",
    },
    "reset_recovery": {
        "reset_active": "reset",
        "ex0_valid": "out_ex0_valid",
        "vp_rd_ren": "out_is1VpRdAddrNext_0_ren",
        "wakeup_wen": "out_vpWbM3Wakeup_wen",
        "rob_wb_valid": "out_robWbNext_valid",
        "sq_wb_valid": "out_sqWbNext_valid",
    },
}


# ---------------------------------------------------------------------------
# Passive sampling interface (one sampling mode per group).
# ---------------------------------------------------------------------------
def instantiate_groups(dut):
    """Instantiate, bind and return ``{group_name: CoverGroup}`` for the DUT.

    Every cover point is bound directly to a top-level native signal and sampled
    on ``posedge clock`` (``strategy="auto"``).  Callers pass the returned groups
    to ``toffee.Execution(backend, coverage=[...])`` or drive ``.sync()`` /
    ``.sample()`` from the consumer path.  Binding only configures passive
    observation; it performs no comparison.
    """
    groups = {}
    trigger = RisingEdge(dut.GetXClock())
    for definition in ALL_GROUPS:
        group = definition.instantiate(f"issuepipe.{definition.name}")
        fields = {
            point: getattr(dut, signal_name)
            for point, signal_name in GROUP_SIGNALS[definition.name].items()
        }
        group.bind(trigger=trigger, fields=fields, strategy="auto")
        groups[definition.name] = group
    return groups


def build_execution(backend, dut):
    """Build an ``Execution`` that samples every formal group on posedge clock."""
    from toffee import Execution

    groups = instantiate_groups(dut)
    return Execution(backend, coverage=list(groups.values()))


def build_selfcheck_group(dut):
    """Return the isolated ``capture=False`` self-check group for local assertions."""
    group = AUX_SELFCHECK.instantiate("issuepipe.selfcheck", capture=False)
    group.bind(
        trigger=RisingEdge(dut.GetXClock()),
        fields={"ex0_valid": dut.out_ex0_valid},
        strategy="auto",
    )
    return group
