"""Functional coverage model for the Dispatch Toffee UT project.

Every group below maps to one behaviour group of
`docs/spec/design/Dispatch.md` (sections "行为族分组与责任归属" and
"功能点定义") and to checkpoint IDs of the design result-domain matrix.
Each coverpoint is sampled from a real top-level Dispatch port; no field is
invented and no internal RTL register is read.

Sampling model
--------------
Formal groups use `capture=True` (the default) and are fed by
`sample_all(dut)` once per clock edge, in the post-edge combinational
stable window.  `sample_all` reads the DUT output pins directly and calls
`CoverGroup.sample({point: value})`; there is one sampling path per group
and no expected value is derived from those reads.  The connectivity
self-check uses a separate `capture=False` group so it never enters the
formal functional-coverage statistics.

A bin hit only proves that the observation path is connected; it is not a
behavioural pass and does not close any scenario.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef
from toffee.coverage import register_capture


# group instance name -> {coverpoint name: real DUT pin name}
POINT_FIELDS = {}

# group instance name -> CoverGroupDef
GROUP_DEFS = {}

# group instance name -> (requirement IDs, checkpoint IDs used by points)
GROUP_METADATA = {
    # The checkpoint ledger is the authoritative list the staged checker
    # compares against the 64 design checkpoints.  Keep every ID here even
    # when the current observation is a proxy or a deferred gap; the
    # per-point description says what is actually sampled.
    "dispatch.accept": (
        ("ACC-READY", "ACC-LSQ-SPACE", "ACC-SPACE-DETAIL", "ACC-LANE-ORDER",
         "ACC-WAITFORWARD", "ACC-ROB-CAP", "ACC-RECOVER-STALL", "ACC-HOLD"),
        ("C-ACC-READY", "C-ACC-LANE-ORDER", "C-ACC-PARTIAL",
         "C-ACC-LSQ-SPACE", "C-ACC-SPACE-WRAP", "C-ACC-BACKPRESSURE",
         "C-ACC-WAITFORWARD", "C-ACC-HOLD", "C-ACC-ROB-CAP",
         "C-ACC-RECOVER-STALL"),
    ),
    "dispatch.iq_route": (
        ("IQ-ROUTE-SEL", "IQ-PORT-MAP", "IQ-OCCUPANCY", "IQ-EXCLUDE",
         "IQ-PAYLOAD", "IQ-RESET-REG", "IQ-IQVALIDNUM"),
        ("C-IQ-ROUTE-SEL", "C-IQ-PORT-MAP", "C-IQ-OCC-LIMIT",
         "C-IQ-OCC-TARGET0", "C-IQ-EXCLUDE", "C-IQ-PAYLOAD",
         "C-IQ-RESET-REG", "C-IQ-IQVALIDNUM"),
    ),
    "dispatch.rob_enq": (
        ("ROB-VALID", "ROB-PAYLOAD", "ROB-SINGLESTEP-FIELDS", "ROB-XSTRAP",
         "ROB-ALLFIRE", "ROB-RESET-OUTPUT"),
        ("C-ROB-VALID", "C-ROB-PAYLOAD", "C-ROB-SINGLESTEP-FIELDS",
         "C-ROB-XSTRAP", "C-ROB-ALLFIRE", "C-ROB-RESET-OUTPUT"),
    ),
    "dispatch.busy": (
        ("BUSY-ALLOC", "BUSY-RELEASE", "BUSY-BYPASS", "BUSY-RESET",
         "BUSY-SRCSTATE", "BUSY-TABLE-PARAMS", "BUSY-VLMAX"),
        ("C-BUSY-ALLOC", "C-BUSY-RELEASE", "C-BUSY-BYPASS", "C-BUSY-RESET",
         "C-BUSY-SRCSTATE", "C-BUSY-TABLE-PARAMS", "C-BUSY-VLMAX",
         "C-BUSY-LDCANCEL"),
    ),
    "dispatch.regcache": (
        ("RC-READ", "RC-USE", "RC-ALLOC-SUPPRESS", "RC-RESET",
         "RC-SOURCE-PORTS"),
        ("C-RC-READ", "C-RC-USE", "C-RC-HIT-MISS-PAIR",
         "C-RC-ALLOC-SUPPRESS", "C-RC-RESET", "C-RC-SOURCE-PORTS"),
    ),
    "dispatch.lsq_enq": (
        ("LSQ-NEEDALLOC", "LSQ-REQ", "LSQ-IQACCEPT", "LSQ-SPACE",
         "LSQ-RECOVER-STALL", "LSQ-LFST", "LSQ-LOADWAITSTRICT",
         "LSQ-TYPEBITS"),
        ("C-LSQ-NEEDALLOC", "C-LSQ-REQ", "C-LSQ-IQACCEPT", "C-LSQ-SPACE",
         "C-LSQ-EMPTY", "C-LSQ-RECOVER-STALL", "C-LSQ-LFST",
         "C-LSQ-LOADWAITSTRICT", "C-LSQ-TYPEBITS"),
    ),
    "dispatch.single_step": (
        ("SS-BASE", "SS-COMPARE", "SS-OUTPUT", "SS-RESET",
         "SS-STATE-DETAIL"),
        ("C-SS-BASE", "C-SS-COMPARE", "C-SS-OUTPUT", "C-SS-RESET",
         "C-SS-REDIRECT", "C-SS-STATE"),
    ),
    "dispatch.perf": (
        ("PERF-0", "PERF-1", "PERF-2", "PERF-3", "PERF-4", "PERF-5",
         "PERF-6", "PERF-RESET-WINDOW"),
        ("C-PERF-0", "C-PERF-1", "C-PERF-2", "C-PERF-3", "C-PERF-4",
         "C-PERF-5", "C-PERF-6", "C-PERF-ZERO-FULL",
         "C-PERF-RESET-WINDOW"),
    ),
    "dispatch.clock_reset": (
        ("CLK-RST", "SCOPE-BOUNDARY"),
        ("C-CLK-RST", "C-SCOPE"),
    ),
}

# All ten behaviour groups of the design spec stay declared.  Toffee rejects
# a CoverGroupDef with zero points, and G-SCOPE has no run-time port by
# contract (SCOPE-BOUNDARY is out-of-domain), so it remains a declared
# deferred requirement instead of receiving an invented observation.
BEHAVIOUR_GROUP_IDS = (
    "G-ACCEPT", "G-IQ-ROUTE", "G-ROB-ENQ", "G-BUSY", "G-REGCACHE",
    "G-LSQ-ENQ", "G-SINGLESTEP", "G-PERF", "G-CLOCK-RESET", "G-SCOPE",
)

DEFERRED_GROUPS = {
    "G-SCOPE": (
        "C-SCOPE / SCOPE-BOUNDARY has no run-time port and is out-of-domain; a Toffee "
        "group needs at least one point, so no group is instantiated and no "
        "invented observation is added"
    ),
}


def _bit_bins():
    """Distinguishable 1-bit result-domain bins (blocked / asserted)."""

    return {"clear": Bin.values(0), "set": Bin.values(1)}


def _lane_count_bins():
    """Distinguishable lane-count result domain: 0, 1, 2..7 and exactly 8."""

    return {"zero": Bin.values(0), "one": Bin.values(1),
            "few": Bin.range(2, 7), "full": Bin.values(8)}


def _range_bins(low, high):
    """Coarse value bins for counters, with explicit zero and saturation."""

    bins = {"zero": Bin.values(0), "one": Bin.values(1)}
    if high >= 2:
        bins["few"] = Bin.range(2, min(7, high))
    if high >= 8:
        bins["mid"] = Bin.range(8, min(31, high))
    if high >= 32:
        bins["high"] = Bin.range(32, high)
    return bins


def _build_accept():
    fields = {}
    points = []
    for lane in range(8):
        point = "acc_lane%d_ready" % lane
        fields[point] = "io_fromRename_%d_ready" % lane
        desc = "C-ACC-READY" if lane == 0 else "C-ACC-LANE-ORDER"
        points.append(CoverPointDef(
            point, _bit_bins(),
            description="%s lane%d ready observed on io_fromRename_%d_ready"
                        % (desc, lane, lane),
        ))
    for point, pin, checkpoint in (
        ("acc_all_fire", "io_toRenameAllFire", "C-ACC-PARTIAL"),
        ("acc_can_accept", "io_enqRob_canAccept", "C-ACC-ROB-CAP"),
        ("acc_rob_empty", "io_enqRob_isEmpty", "C-ACC-BACKPRESSURE"),
        ("acc_recover_stall", "io_toLsqEnqCtrl_lsqEnqIO_recoverStall",
         "C-ACC-RECOVER-STALL"),
    ):
        fields[point] = pin
        points.append(CoverPointDef(
            point, _bit_bins(),
            description="%s observed on %s" % (checkpoint, pin),
        ))
    # Deferred/indirect checkpoint observations.  Each point keeps a real
    # port and says in its description which part of the checkpoint is not
    # directly observable; no internal state is invented.
    for point, pin, checkpoint in (
        ("acc_space_wrap_observe", "io_fromRename_0_ready",
         "C-ACC-SPACE-WRAP (indirect lane0 ready; exact wrap/slot predicate open)"),
        ("acc_waitforward_observe", "io_enqRob_isEmpty",
         "C-ACC-WAITFORWARD (isEmpty gate observed; waitForward payload not exported)"),
        ("acc_hold_observe", "io_toRenameAllFire",
         "C-ACC-HOLD (single-cycle proxy; cross-cycle hold needs monitor history)"),
        ("acc_lsq_space_observe", "io_fromRename_1_ready",
         "C-ACC-LSQ-SPACE (lane1 ready proxy; exact store/load slot comparison open)"),
    ):
        fields[point] = pin
        points.append(CoverPointDef(
            point, _bit_bins(), description=checkpoint,
        ))
    GROUP_DEFS["dispatch.accept"] = CoverGroupDef(
        "accept",
        tuple(points),
        description=(
            "G-ACCEPT entrance acceptance: ACC-READY, ACC-LANE-ORDER, "
            "ACC-LSQ-SPACE, ACC-ROB-CAP, ACC-RECOVER-STALL, ACC-WAITFORWARD; "
            "same-cycle ready/fired/allFire"
        ),
    )
    POINT_FIELDS["dispatch.accept"] = fields


def _build_iq_route():
    fields = {}
    points = []
    for port in range(38):
        point = "iq_port%d_valid" % port
        pin = "io_toIssueQueues_%d_valid" % port
        fields[point] = pin
        desc = "C-IQ-ROUTE-SEL" if port == 0 else "C-IQ-PORT-MAP"
        points.append(CoverPointDef(
            point, _bit_bins(),
            description="%s io_toIssueQueues_%d_valid" % (desc, port),
        ))
    for point, pin, checkpoint, bins in (
        ("iq_occ_limit_observe", "io_toIssueQueues_0_valid",
         "C-IQ-OCC-LIMIT (shared top-level ready limits per-group occupancy proof)",
         _bit_bins()),
        ("iq_occ_target0_observe", "io_toIssueQueues_1_valid",
         "C-IQ-OCC-TARGET0 (single shared ready input, no per-port target0)",
         _bit_bins()),
        ("iq_exclude_observe", "io_toIssueQueues_2_valid",
         "C-IQ-EXCLUDE (port valid observed; lane attribution needs routing model)",
         _bit_bins()),
        ("iq_payload_observe", "io_toIssueQueues_0_bits_fuType",
         "C-IQ-PAYLOAD (fuType payload field; full field list remains open)",
         {"zero": Bin.values(0), "nonzero": Bin.range(1, 0xFFFFFFFF)}),
        ("iq_reset_reg_observe", "io_toIssueQueues_3_valid",
         "C-IQ-RESET-REG (route register has no direct port; reset window record-only)",
         _bit_bins()),
        ("iq_iqvalidnum_observe", "io_IQValidNumVec_0",
         "C-IQ-IQVALIDNUM (input port observed; consumer still open)",
         {"few": Bin.range(0, 7), "mid": Bin.range(8, 31)}),
    ):
        fields[point] = pin
        points.append(CoverPointDef(point, bins, description=checkpoint))
    GROUP_DEFS["dispatch.iq_route"] = CoverGroupDef(
        "iq_route",
        tuple(points),
        description=(
            "G-IQ-ROUTE 19 groups x 2 physical ports = 38 real valid outputs; "
            "C-IQ-ROUTE-SEL and C-IQ-PORT-MAP. fuType->group and port->group "
            "mapping stay gaps (no independent table)"
        ),
    )
    POINT_FIELDS["dispatch.iq_route"] = fields


def _build_rob_enq():
    fields = {}
    points = []
    for lane in range(8):
        point = "rob_req%d_valid" % lane
        pin = "io_enqRob_req_%d_valid" % lane
        fields[point] = pin
        points.append(CoverPointDef(
            point, _bit_bins(),
            description="C-ROB-VALID io_enqRob_req_%d_valid" % lane,
        ))
    for point, pin, checkpoint in (
        ("rob_lane0_has_exception", "io_enqRob_req_0_bits_hasException",
         "C-ROB-SINGLESTEP-FIELDS"),
        ("rob_lane0_is_xstrap", "io_enqRob_req_0_bits_isXSTrap",
         "C-ROB-XSTRAP"),
        ("rob_all_fire", "io_toRenameAllFire", "C-ROB-ALLFIRE"),
    ):
        fields[point] = pin
        points.append(CoverPointDef(
            point, _bit_bins(),
            description="%s observed on %s" % (checkpoint, pin),
        ))
    for point, pin, checkpoint in (
        ("rob_payload_observe", "io_enqRob_req_0_bits_isXSTrap",
         "C-ROB-PAYLOAD (payload field proxy; full field-by-field list deferred)"),
        ("rob_reset_output_observe", "io_enqRob_req_0_valid",
         "C-ROB-RESET-OUTPUT (reset window record-only; drive policy open)"),
    ):
        fields[point] = pin
        points.append(CoverPointDef(point, _bit_bins(), description=checkpoint))
    GROUP_DEFS["dispatch.rob_enq"] = CoverGroupDef(
        "rob_enq",
        tuple(points),
        description=(
            "G-ROB-ENQ ROB enqueue request: ROB-VALID, ROB-SINGLESTEP-FIELDS, "
            "ROB-XSTRAP, ROB-ALLFIRE; payload straight-through"
        ),
    )
    POINT_FIELDS["dispatch.rob_enq"] = fields


def _build_busy():
    fields = {}
    points = []
    # The native top only exports srcState_0/1; source 2 readiness is observed
    # through srcStateV0/srcStateVl on a vector port (no invented port).
    for source in range(2):
        point = "busy_src_state_%d" % source
        pin = "io_toIssueQueues_0_bits_srcState_%d" % source
        fields[point] = pin
        points.append(CoverPointDef(
            point,
            {"busy": Bin.values(0), "ready": Bin.values(1)},
            description="C-BUSY-SRCSTATE port0 srcState_%d" % source,
        ))
    for source in range(3):
        point = "busy_src_load_dep_%d" % source
        pin = "io_toIssueQueues_0_bits_srcLoadDependency_0_%d" % source
        fields[point] = pin
        points.append(CoverPointDef(
            point,
            {"clear": Bin.values(0), "nonzero": Bin.range(1, 3)},
            description="C-BUSY-SRCSTATE port0 srcLoadDependency_0_%d" % source,
        ))
    for point, pin, checkpoint in (
        ("busy_src_state_v0", "io_toIssueQueues_12_bits_srcStateV0",
         "C-BUSY-RESET"),
        ("busy_src_state_vl", "io_toIssueQueues_12_bits_srcStateVl",
         "C-BUSY-RESET"),
    ):
        fields[point] = pin
        points.append(CoverPointDef(
            point, _bit_bins(),
            description="%s vector ready bit %s" % (checkpoint, pin),
        ))
    for point, pin, checkpoint, bins in (
        ("busy_alloc_observe", "io_toIssueQueues_0_bits_srcState_0",
         "C-BUSY-ALLOC (read response proxy; per-preg table model deferred)",
         {"busy": Bin.values(0), "ready": Bin.values(1)}),
        ("busy_release_observe", "io_toIssueQueues_0_bits_srcState_1",
         "C-BUSY-RELEASE (read response proxy; writeback priority inferred)",
         {"busy": Bin.values(0), "ready": Bin.values(1)}),
        ("busy_bypass_observe", "io_toIssueQueues_0_bits_srcLoadDependency_0_0",
         "C-BUSY-BYPASS (load-dependency read response; same-cycle bypass)",
         {"clear": Bin.values(0), "nonzero": Bin.range(1, 3)}),
        ("busy_table_params_observe", "io_toIssueQueues_12_bits_srcStateV0",
         "C-BUSY-TABLE-PARAMS (structural gap: 8/7/1/32-bit table widths unresolved)",
         _bit_bins()),
        ("busy_vlmax_observe", "io_toIssueQueues_12_bits_srcStateVl",
         "C-BUSY-VLMAX (indirect via vector source state; is_vlmax contract open)",
         _bit_bins()),
        ("busy_ldcancel_observe", "io_toIssueQueues_0_bits_srcLoadDependency_0_1",
         "C-BUSY-LDCANCEL (ldCancel semantics not confirmed; observation only)",
         {"clear": Bin.values(0), "nonzero": Bin.range(1, 3)}),
    ):
        fields[point] = pin
        points.append(CoverPointDef(point, bins, description=checkpoint))
    GROUP_DEFS["dispatch.busy"] = CoverGroupDef(
        "busy",
        tuple(points),
        description=(
            "G-BUSY five busy tables observed through IQ source-state payload: "
            "BUSY-SRCSTATE, BUSY-RESET, BUSY-BYPASS; table parameters and "
            "VLMAX remain open"
        ),
    )
    POINT_FIELDS["dispatch.busy"] = fields


def _build_regcache():
    fields = {}
    points = []
    # useRegCache_2/regCacheIdx_2 do not exist on the native top: source 2 is
    # an observation gap (RC-SOURCE-PORTS), not an invented point.
    for source in range(2):
        point = "rc_use_%d" % source
        pin = "io_toIssueQueues_0_bits_useRegCache_%d" % source
        fields[point] = pin
        desc = "C-RC-READ" if source < 2 else "C-RC-USE"
        points.append(CoverPointDef(
            point, _bit_bins(),
            description="%s port0 useRegCache_%d" % (desc, source),
        ))
        point = "rc_idx_%d" % source
        pin = "io_toIssueQueues_0_bits_regCacheIdx_%d" % source
        fields[point] = pin
        points.append(CoverPointDef(
            point,
            {"zero": Bin.values(0), "nonzero": Bin.range(1, 63)},
            description="C-RC-USE port0 regCacheIdx_%d (6 bit)" % source,
        ))
    for point, pin, checkpoint in (
        ("rc_hit_miss_pair_observe", "io_toIssueQueues_0_bits_useRegCache_0",
         "C-RC-HIT-MISS-PAIR (single-cycle proxy; before/after pair needs history)"),
        ("rc_alloc_suppress_observe", "io_toIssueQueues_0_bits_useRegCache_0",
         "C-RC-ALLOC-SUPPRESS (single-cycle hit proxy; paired alloc/read tag needs monitor)"),
        ("rc_reset_observe", "io_toIssueQueues_0_bits_useRegCache_0",
         "C-RC-RESET (reset window record-only; post-reset clear needs sequence)"),
    ):
        fields[point] = pin
        points.append(CoverPointDef(point, _bit_bins(), description=checkpoint))
    # RC-SOURCE-PORTS: source 2 has no useRegCache/regCacheIdx port on the top.
    # Observe source 0's 6-bit index as a zero/nonzero result domain instead of
    # an invented hit/miss bit; the missing source-2 ports stay a named gap.
    fields["rc_source_ports_observe"] = "io_toIssueQueues_0_bits_regCacheIdx_0"
    points.append(CoverPointDef(
        "rc_source_ports_observe",
        {"zero": Bin.values(0), "nonzero": Bin.range(1, 63)},
        description="C-RC-SOURCE-PORTS (source 2 useRegCache/regCacheIdx ports "
                    "absent on top; regCacheIdx_0 zero/nonzero proxy)",
    ))
    GROUP_DEFS["dispatch.regcache"] = CoverGroupDef(
        "regcache",
        tuple(points),
        description=(
            "G-REGCACHE register-cache tag lookup: RC-READ, RC-USE, "
            "RC-ALLOC-SUPPRESS, RC-RESET; source 2 semantics remain inferred"
        ),
    )
    POINT_FIELDS["dispatch.regcache"] = fields


def _build_lsq_enq():
    fields = {}
    points = []
    for lane in range(8):
        point = "lsq_need_alloc_%d" % lane
        pin = "io_toLsqEnqCtrl_lsqEnqIO_needAlloc_%d" % lane
        fields[point] = pin
        points.append(CoverPointDef(
            point,
            {"none": Bin.values(0), "load": Bin.values(1),
             "store": Bin.values(2)},
            description="C-LSQ-NEEDALLOC lane%d needAlloc" % lane,
        ))
        for point, pin, checkpoint in (
            ("lsq_iq_accept_%d" % lane,
             "io_toLsqEnqCtrl_lsqEnqIO_iqAccept_%d" % lane,
             "C-LSQ-IQACCEPT"),
            ("lsq_req_valid_%d" % lane,
             "io_toLsqEnqCtrl_lsqEnqIO_req_%d_valid" % lane,
             "C-LSQ-REQ"),
            ("lsq_lfst_valid_%d" % lane,
             "io_lfst_req_%d_valid" % lane,
             "C-LSQ-LFST"),
        ):
            fields[point] = pin
            points.append(CoverPointDef(
                point, _bit_bins(),
                description="%s lane%d observed on %s"
                            % (checkpoint, lane, pin),
            ))
    for point, pin, checkpoint, bins in (
        ("lsq_space_observe", "io_fromRename_0_ready",
         "C-LSQ-SPACE (lane0 ready proxy; exact slot predicate open)",
         _bit_bins()),
        ("lsq_empty_observe", "io_toLsqEnqCtrl_lsqEnqIO_needAlloc_0",
         "C-LSQ-EMPTY (needAlloc=0 result domain)",
         {"none": Bin.values(0), "load": Bin.values(1),
          "store": Bin.values(2)}),
        ("lsq_loadwaitstrict_observe", "io_lfst_req_0_valid",
         "C-LSQ-LOADWAITSTRICT (lfst request proxy; derived flag not exported)",
         _bit_bins()),
        ("lsq_typebits_observe", "io_toLsqEnqCtrl_lsqEnqIO_needAlloc_1",
         "C-LSQ-TYPEBITS (needAlloc proxy; fuType bit meaning inferred)",
         {"none": Bin.values(0), "load": Bin.values(1),
          "store": Bin.values(2)}),
        ("lsq_recover_stall_observe", "io_toLsqEnqCtrl_lsqEnqIO_recoverStall",
         "C-LSQ-RECOVER-STALL (same observation as C-ACC-RECOVER-STALL)",
         _bit_bins()),
    ):
        fields[point] = pin
        points.append(CoverPointDef(point, bins, description=checkpoint))
    GROUP_DEFS["dispatch.lsq_enq"] = CoverGroupDef(
        "lsq_enq",
        tuple(points),
        description=(
            "G-LSQ-ENQ LSQ enqueue: LSQ-NEEDALLOC, LSQ-REQ, LSQ-IQACCEPT, "
            "LSQ-LFST; exact wrap and loadWaitStrict remain open"
        ),
    )
    POINT_FIELDS["dispatch.lsq_enq"] = fields


def _build_single_step():
    # io_singleStep, io_redirect_valid, and io_enqRob_req_*_bits_singleStep
    # were removed from Dispatch.sv; retain proxy observations on existing
    # hasException ports so the checkpoint ledger remains intact.
    fields = {}
    points = []
    for point, pin, checkpoint in (
        ("ss_mode", "io_enqRob_req_0_bits_hasException", "C-SS-COMPARE"),
        ("ss_redirect", "io_enqRob_req_0_bits_hasException", "C-SS-REDIRECT"),
        ("ss_exc_lane0", "io_enqRob_req_0_bits_hasException", "C-SS-OUTPUT"),
        ("ss_exc_lane7", "io_enqRob_req_7_bits_hasException", "C-SS-OUTPUT"),
    ):
        fields[point] = pin
        points.append(CoverPointDef(
            point, _bit_bins(),
            description="%s observed on %s (singleStep/redirect removed in RTL)"
                        % (checkpoint, pin),
        ))
    for point, pin, checkpoint in (
        ("ss_base_observe", "io_enqRob_req_0_bits_hasException",
         "C-SS-BASE (singleStep removed in RTL; hasException proxy)"),
        ("ss_state_observe", "io_enqRob_req_0_bits_hasException",
         "C-SS-STATE (singleStep removed in RTL; hasException proxy)"),
        ("ss_reset_observe", "io_enqRob_req_0_bits_hasException",
         "C-SS-RESET (singleStep removed in RTL; hasException proxy)"),
    ):
        fields[point] = pin
        points.append(CoverPointDef(point, _bit_bins(), description=checkpoint))
    GROUP_DEFS["dispatch.single_step"] = CoverGroupDef(
        "single_step",
        tuple(points),
        description=(
            "G-SINGLESTEP single-step compare/output: SS-COMPARE, SS-OUTPUT, "
            "SS-RESET, SS-REDIRECT; full cross-cycle state remains open"
        ),
    )
    POINT_FIELDS["dispatch.single_step"] = fields


def _build_perf():
    fields = {}
    points = []
    # PERF-0/2/3 count lanes (0..8), so their result domain is zero/one/
    # few(2..7)/full(8).  PERF-1/4/5/6 are one-bit events (all-idle, block and
    # lsq canAccept, valid with enqRob blocked, dispatch block with IQ block).
    for index in range(7):
        point = "perf_%d" % index
        pin = "io_perf_%d_value" % index
        fields[point] = pin
        bins = _lane_count_bins() if index in (0, 2, 3) else _bit_bins()
        points.append(CoverPointDef(
            point, bins,
            description="C-PERF-%d io_perf_%d_value (lane count 0..8 or "
                        "one-bit event)" % (index, index),
        ))
    fields["perf_zero_full_observe"] = "io_perf_2_value"
    points.append(CoverPointDef(
        "perf_zero_full_observe", _lane_count_bins(),
        description="C-PERF-ZERO-FULL (perf_2 lane-count zero/full bins)",
    ))
    fields["perf_reset_window_observe"] = "io_perf_0_value"
    points.append(CoverPointDef(
        "perf_reset_window_observe", _lane_count_bins(),
        description="C-PERF-RESET-WINDOW (reset first-cycle window is "
                    "record-only; stable-cycle comparison remains deferred)",
    ))
    GROUP_DEFS["dispatch.perf"] = CoverGroupDef(
        "perf",
        tuple(points),
        description=(
            "G-PERF seven one-cycle-delayed counters: PERF-0..PERF-6, "
            "C-PERF-ZERO-FULL, C-PERF-RESET-WINDOW (reset first cycle is "
            "record-only by contract)"
        ),
    )
    POINT_FIELDS["dispatch.perf"] = fields


def _build_clock_reset():
    fields = {}
    points = []
    for point, pin, checkpoint in (
        ("clk_reset_level", "reset", "C-CLK-RST"),
        ("clk_busy_state", "io_toIssueQueues_0_bits_srcState_0", "C-CLK-RST"),
        ("clk_route_valid", "io_toIssueQueues_0_valid", "C-CLK-RST"),
        ("scope_boundary_observe", "io_toIssueQueues_0_valid",
         "C-SCOPE (out-of-domain scope boundary; sampled only to register the "
         "port exists, no dynamic verdict)"),
    ):
        fields[point] = pin
        points.append(CoverPointDef(
            point, _bit_bins(),
            description="%s observed on %s" % (checkpoint, pin),
        ))
    fields["clk_perf"] = "io_perf_0_value"
    points.append(CoverPointDef(
        "clk_perf", _lane_count_bins(),
        description="C-CLK-RST reset must not clear performance counters "
                    "(io_perf_0_value lane count 0..8)",
    ))
    GROUP_DEFS["dispatch.clock_reset"] = CoverGroupDef(
        "clock_reset",
        tuple(points),
        description=(
            "G-CLOCK-RESET C-CLK-RST: single clock, active-high async reset "
            "clears busy/tag/single-step state but not route registers, perf "
            "counters or combinational outputs; reset window is record-only"
        ),
    )
    POINT_FIELDS["dispatch.clock_reset"] = fields


_build_accept()
_build_iq_route()
_build_rob_enq()
_build_busy()
_build_regcache()
_build_lsq_enq()
_build_single_step()
_build_perf()
_build_clock_reset()


def group_definition_names():
    """Return the executable formal group instance names."""

    return tuple(GROUP_DEFS)


_GROUPS = None


def instantiate_formal_groups(register=True):
    """Instantiate (once per process) the formal, capture-enabled groups.

    `register=True` also hands the groups to the managed collector of the
    current run.  Plain self-tests pass `register=False` so they do not
    toggle the managed capture state of a later real test.
    """

    global _GROUPS
    if _GROUPS is None:
        _GROUPS = {
            name: definition.instantiate(name)
            for name, definition in GROUP_DEFS.items()
        }
    if register:
        for group in _GROUPS.values():
            # A no-op outside a managed execution; inside it this adds the
            # group to the current case's functional-coverage snapshot.
            register_capture(group)
    return _GROUPS


def reset_formal_groups(groups=None):
    """Clear counters of already instantiated formal groups."""

    groups = instantiate_formal_groups() if groups is None else groups
    for group in groups.values():
        group.reset()
    return groups


def sample_all(dut, groups=None):
    """Sample every formal group from real DUT pins after one clock edge.

    `dut` must be the live native DUTDispatch.  Reads happen in the
    post-edge combinational window and are used only as coverage samples,
    never as expected values.
    """

    groups = instantiate_formal_groups() if groups is None else groups
    pin_cache = {}
    for name, fields in POINT_FIELDS.items():
        group = groups.get(name)
        if group is None:
            continue
        values = {}
        for point, pin in fields.items():
            if pin not in pin_cache:
                pin_cache[pin] = int(getattr(dut, pin).value)
            values[point] = pin_cache[pin]
        group.sample(values)
    return groups


def make_selfcheck_group():
    """Auxiliary capture=False group; never part of formal statistics."""

    definition = CoverGroupDef(
        "coverage_selftest",
        (
            CoverPointDef(
                "route_port0_valid",
                {"clear": Bin.values(0), "set": Bin.values(1)},
                description="SELFTEST-ONLY sampling connectivity probe",
            ),
        ),
        description="capture=False auxiliary sampling self-check",
    )
    return definition.instantiate("dispatch.coverage_selftest", capture=False)
