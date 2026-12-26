"""Functional coverage model for the LoadQueueUncache Toffee unit test.

The definitions below follow the behavior groups and checkpoints in
ut_project/docs/spec/design/LoadQueueUncache.md and the scenario matrix in
ut_project/docs/spec/verification/LoadQueueUncache.md.

Every formal coverage group has one sampling method:

* signal groups (*_SIGNAL_GROUP) bind real DUT pins on a rising clock edge
  and are registered with Execution(backend, coverage=[...]);
* transaction groups (the behavior-family groups) are instantiated by the
  environment monitor and sampled from real observed transaction snapshots in
  the same compare path that performs the independent check.

The auxiliary SPEC_CONSISTENCY group is never captured into the formal
functional coverage JSON (capture=False); it exists for local assertions in
self-checks that reconcile the design specification, verification specification
and coverage metadata.

Bin values are observations, never stimulus placeholders.  A bin hit only shows
that the observed field value occurred; it does not by itself prove that the
independent comparison or the completion obligation passed.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


def _bool_bins():
    """Return the two-value bin set used for single-bit observations."""
    return {"low": Bin.values(0), "high": Bin.values(1)}


def _value_bins(*values):
    """Return one single-value bin per integer observation."""
    return {f"value_{value}": Bin.values(value) for value in values}


# Traceability from each formal group to the design behavior group, requirements,
# checkpoints and real observation object.  The keys are the group instance
# names passed to CoverGroupDef.instantiate.
GROUP_SPECS = {
    "loadqueueuncache.sort_filter": {
        "behavior_group": "G-SORT-FILTER",
        "requirements": ("LQU-SORT", "LQU-FILTER"),
        "checkpoints": ("C-SORT", "C-FILTER"),
        "observation": (
            "io_req_0..2 valid/lane/age fields and redirect/exception/need_rep/"
            "nc/mmio attributes, with the resulting entry/request/rollback "
            "identities observed by the monitor"
        ),
        "sampling": "monitor transaction snapshot on each request acceptance beat",
    },
    "loadqueueuncache.alloc_capacity": {
        "behavior_group": "G-ALLOC-CAPACITY",
        "requirements": ("LQU-ALLOC", "LQU-CAPACITY"),
        "checkpoints": ("C-ALLOC", "C-CAPACITY"),
        "observation": (
            "accepted and rejected request counts, free-list occupancy inferred "
            "from observed request/consume/cancel events, and same-cycle "
            "allocate/free history"
        ),
        "sampling": "monitor transaction snapshot at accept/reject/consume events",
    },
    "loadqueueuncache.rollback": {
        "behavior_group": "G-ROLLBACK",
        "requirements": ("LQU-ROLLBACK",),
        "checkpoints": ("C-ROLLBACK",),
        "observation": (
            "io_rollback_valid and bits_ftqIdx_flag/value, ftqOffset, isRVC, "
            "level, robIdx_flag/value/isFormer plus the predicted oldest "
            "rejected request identity"
        ),
        "sampling": "monitor transaction snapshot on rollback valid beats",
    },
    "loadqueueuncache.arb_pipe": {
        "behavior_group": "G-BUS-ARB-PIPE",
        "requirements": ("LQU-ARB", "LQU-PIPE"),
        "checkpoints": ("C-ARB", "C-PIPE"),
        "observation": (
            "io_uncache_req_valid/ready and full request payload on every beat, "
            "MMIO pendingPtr permit, active mmioSelect, NC group and "
            "backpressure/redirect history"
        ),
        "sampling": "monitor transaction snapshot on every bus request beat",
    },
    "loadqueueuncache.resp_route": {
        "behavior_group": "G-RESP-ROUTE",
        "requirements": ("LQU-ID", "LQU-REUSE"),
        "checkpoints": ("C-ID", "C-REUSE"),
        "observation": (
            "io_uncache_idResp_valid/bits_mid/bits_sid, io_uncache_resp_valid/"
            "bits_data/id/error/nderr and the agent ledger mapping mid to sid "
            "and entry"
        ),
        "sampling": "monitor transaction snapshot on idResp and resp events",
    },
    "loadqueueuncache.wake_bypass": {
        "behavior_group": "G-WAKE-BYPASS",
        "requirements": ("LQU-WAKE", "LQU-BYPASS"),
        "checkpoints": ("C-WAKE", "C-BYPASS"),
        "observation": (
            "io_mmioWakeup/io_ncWakeup valid and lqIdx identity, bypass s0Req "
            "lqIdx/type, s1Resp paddr and s2Resp data/nderr/derr"
        ),
        "sampling": "monitor transaction snapshot on wakeup and bypass response beats",
    },
    "loadqueueuncache.exception_info": {
        "behavior_group": "G-EXCEPTION",
        "requirements": ("LQU-EXCEPTION",),
        "checkpoints": ("C-EXCEPTION",),
        "observation": (
            "io_exceptionInfo_valid and bits_robIdx*/exceptionVec_*/vaddr/"
            "gpaddr/isHyper/isForVSnonLeafPTE compared with the original "
            "request metadata"
        ),
        "sampling": "monitor transaction snapshot on exceptionInfo valid beats",
    },
    "loadqueueuncache.reset_flush": {
        "behavior_group": "G-RESET-FLUSH",
        "requirements": ("LQU-RESET", "LQU-FLUSH"),
        "checkpoints": ("C-RESET", "C-FLUSH"),
        "observation": (
            "clock/reset, io_redirect_valid/bits_level/bits_robIdx* and the "
            "observed in-flight entry/request/candidate state around reset and "
            "redirect"
        ),
        "sampling": "monitor transaction snapshot on reset and redirect events",
    },
    "loadqueueuncache.idle_observability": {
        "behavior_group": "G-IDLE",
        "requirements": ("LQU-IDLE",),
        "checkpoints": ("C-IDLE",),
        "observation": (
            "io_rob_mmioBusy, active MMIO/NC transaction ledger, disabled input "
            "valid bits and non-matching bypass requests"
        ),
        "sampling": "monitor transaction snapshot on stable activity windows",
    },
    "loadqueueuncache.observability": {
        "behavior_group": "G-OBSERVABILITY",
        "requirements": ("LQU-OBS-READY", "LQU-OBS-GPADDR", "LQU-OBS-REQDATA"),
        "checkpoints": ("C-OBS-READY", "C-OBS-GPADDR", "C-OBS-REQDATA"),
        "observation": (
            "actual exported ports: io_uncache_req_bits_data, "
            "io_exceptionInfo_bits_gpaddr and io_uncache_req_valid/ready"
        ),
        "sampling": "monitor transaction snapshot on uncache request and exception beats",
    },
}

# Coverage policy used by this task.  Default goals are 100% per bin; no bin is
# ignored or down-weighted to obtain a green result.  The verification spec
# forbids a full Cartesian product for the 16-entry space, so high-risk
# combinations are represented by dedicated multi-dimensional CoverPoints
# (for example age_boundary, filter_reason, bypass_match, error_domain and
# fill_state) instead of a broad automatic cross.
COVERAGE_POLICY = {
    "default_goal_percent": 100,
    "bin_weight": 1,
    "ignore": (),
    "cross_scope": (
        "targeted combinations encoded in explicit multi-dimensional CoverPoints; "
        "no full Cartesian cross per verification spec section 2"
    ),
    "hit_rule": (
        "a hit is an observed field value on the declared sampling beat; "
        "reached, scenario tag and checked comparison remain separate evidence layers"
    ),
    "sampling_phases": {
        "signal_groups": "rising clock edge via bind(trigger=RisingEdge(clock))",
        "transaction_groups": "monitor compare path after real DUT transaction snapshot",
    },
}


# ---------------------------------------------------------------------------
# Transaction-level behavior-family groups
# ---------------------------------------------------------------------------

# G-SORT-FILTER / LQU-SORT / LQU-FILTER / C-SORT / C-FILTER
SORT_FILTER_GROUP = CoverGroupDef(
    "sort_filter",
    (
        CoverPointDef(
            "lane_valid_mask",
            _value_bins(0, 1, 2, 3, 4, 5, 6, 7),
            description="C-SORT: io_req_0..2 valid mask observed at input beat",
        ),
        CoverPointDef(
            "valid_lane_count",
            _value_bins(0, 1, 2, 3),
            description="C-SORT: number of valid lanes in the request beat",
        ),
        CoverPointDef(
            "lane_permutation",
            {
                "perm_0": Bin.values(0),
                "perm_1": Bin.values(1),
                "perm_2": Bin.values(2),
                "perm_3": Bin.values(3),
                "perm_4": Bin.values(4),
                "perm_5": Bin.values(5),
                "not_three_lanes": Bin.values(6),
            },
            description=(
                "C-SORT: age-order permutation of the three valid lanes; "
                "0..5 enumerate the six full-lane permutations, 6 marks sparse beats"
            ),
        ),
        CoverPointDef(
            "age_boundary",
            {
                "distinct": Bin.values(0),
                "same_value_former": Bin.values(1),
                "same_value_latter": Bin.values(2),
                "same_age_tie": Bin.values(3),
                "flag_wrap": Bin.values(4),
                "none": Bin.values(5),
            },
            description="C-SORT: ROB age boundary class derived from flag/value/isFormer",
        ),
        CoverPointDef(
            "filter_reason",
            {
                "accepted": Bin.values(0),
                "exception": Bin.values(1),
                "need_rep": Bin.values(2),
                "attr": Bin.values(3),
                "redirect_cover": Bin.values(4),
                "mixed": Bin.values(5),
            },
            description="C-FILTER: independent filter classification for the request beat",
        ),
        CoverPointDef(
            "exception_vec_present",
            {"none": Bin.values(0), "single": Bin.values(1), "multi": Bin.values(2)},
            description="C-FILTER: 10-bit exported exception vector observation",
        ),
        CoverPointDef(
            "need_rep_cause",
            _value_bins(0, 1, 2, 3),
            description="C-FILTER: rep_info_need_rep/rep_info_cause_0 combination",
        ),
        CoverPointDef(
            "attr_class",
            {
                "neither": Bin.values(0),
                "nc_only": Bin.values(1),
                "mmio_only": Bin.values(2),
            },
            description="C-FILTER: legal nc/mmio attribute class (both deferred)",
        ),
        CoverPointDef(
            "redirect_cover",
            {"none": Bin.values(0), "covers_req": Bin.values(1), "unrelated": Bin.values(2)},
            description="C-FILTER: current-beat redirect coverage relation",
        ),
    ),
)

# G-ALLOC-CAPACITY / LQU-ALLOC / LQU-CAPACITY / C-ALLOC / C-CAPACITY
ALLOC_CAPACITY_GROUP = CoverGroupDef(
    "alloc_capacity",
    (
        CoverPointDef(
            "accepted_count",
            _value_bins(0, 1, 2, 3),
            description="C-ALLOC: number of requests accepted into entries on the beat",
        ),
        CoverPointDef(
            "remaining_before",
            {
                "zero": Bin.values(0),
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three": Bin.values(3),
                "many": Bin.values(4),
            },
            description="C-CAPACITY: inferred free slots before allocation, many means >=4",
        ),
        CoverPointDef(
            "rejected_count",
            _value_bins(0, 1, 2, 3),
            description="C-CAPACITY: number of requests rejected for capacity on the beat",
        ),
        CoverPointDef(
            "alloc_free_same_cycle",
            _bool_bins(),
            description="C-CAPACITY: same-cycle allocate and free observed",
        ),
        CoverPointDef(
            "reuse_after_release",
            _bool_bins(),
            description="C-ALLOC: slot reuse observed after a consumed/cancelled entry",
        ),
        CoverPointDef(
            "pool_round",
            _value_bins(1, 2, 3),
            description="C-CAPACITY: fill/reject/reuse round index, clamped to 3",
        ),
        CoverPointDef(
            "fill_state",
            {"partial": Bin.values(0), "full_16": Bin.values(1), "overflow_reject": Bin.values(2)},
            description="C-CAPACITY: occupancy state when the request beat is accepted",
        ),
    ),
)

# G-ROLLBACK / LQU-ROLLBACK / C-ROLLBACK
ROLLBACK_GROUP = CoverGroupDef(
    "rollback",
    (
        CoverPointDef(
            "rejected_count",
            _value_bins(1, 2, 3),
            description="C-ROLLBACK: number of capacity-rejected requests on the rollback beat",
        ),
        CoverPointDef(
            "reject_scope",
            {"partial": Bin.values(0), "all": Bin.values(1)},
            description="C-ROLLBACK: partial versus all-request capacity rejection",
        ),
        CoverPointDef(
            "selected_rank",
            {"oldest": Bin.values(0)},
            description="C-ROLLBACK: selected identity is the oldest rejected request",
        ),
        CoverPointDef(
            "ftq_idx_flag",
            _bool_bins(),
            description="C-ROLLBACK: observed io_rollback_bits_ftqIdx_flag",
        ),
        CoverPointDef(
            "is_rvc",
            _bool_bins(),
            description="C-ROLLBACK: observed io_rollback_bits_isRVC",
        ),
        CoverPointDef(
            "level",
            {"high": Bin.values(1)},
            description=(
                "C-ROLLBACK: observed io_rollback_bits_level on a valid rollback; "
                "the generated design drives level=1 on every valid rollback beat "
                "(oldestOneHot selection OR), so the low value is unreachable"
            ),
        ),
        CoverPointDef(
            "rob_idx_is_former",
            _bool_bins(),
            description="C-ROLLBACK: observed io_rollback_bits_robIdx_isFormer",
        ),
        CoverPointDef(
            "redirect_cover",
            {"none": Bin.values(0), "unrelated": Bin.values(2)},
            description=(
                "C-ROLLBACK: redirect relation to the oldest rejected item on a valid "
                "rollback beat; a covering redirect suppresses rollback valid by "
                "contract (RB-REDIRECT-COVER), so only none/unrelated are observable"
            ),
        ),
        CoverPointDef(
            "consecutive_reject",
            _value_bins(1, 2, 3),
            description="C-ROLLBACK: consecutive rollback reuse count, clamped to 3",
        ),
    ),
)

# G-BUS-ARB-PIPE / LQU-ARB / LQU-PIPE / C-ARB / C-PIPE
ARB_PIPE_GROUP = CoverGroupDef(
    "arb_pipe",
    (
        CoverPointDef(
            "handshake_state",
            {"idle": Bin.values(0), "valid_wait": Bin.values(1), "valid_ready": Bin.values(2)},
            description="C-ARB: io_uncache_req valid/ready handshake observation",
        ),
        CoverPointDef(
            "request_type",
            {"nc": Bin.values(0), "mmio": Bin.values(1)},
            description="C-ARB: observed request type from bits_nc/bits_memBackTypeMM",
        ),
        CoverPointDef(
            "mmio_permit",
            {"not_permitted": Bin.values(0), "permitted": Bin.values(1), "not_mmio": Bin.values(2)},
            description="C-ARB: ROB pendingPtr permit relation for an MMIO request",
        ),
        CoverPointDef(
            "mmio_select_active",
            _bool_bins(),
            description="C-ARB: any active mmioSelect blocks NC entry",
        ),
        CoverPointDef(
            "nc_group",
            {"low": Bin.values(0), "high": Bin.values(1), "not_nc": Bin.values(2)},
            description="C-ARB: NC two-level round-robin group of the observed request",
        ),
        CoverPointDef(
            "ready_value",
            _bool_bins(),
            description="C-PIPE: io_uncache_req_ready level while a payload is present",
        ),
        CoverPointDef(
            "redirect_while_captured",
            _bool_bins(),
            description="C-PIPE: redirect occurs while a bus request is captured",
        ),
        CoverPointDef(
            "priority_change_with_nc_buffered",
            _bool_bins(),
            description="C-PIPE: mmioSelect changes while an NC request is buffered",
        ),
        CoverPointDef(
            "nc_candidate_withdrawn",
            _bool_bins(),
            description="C-ARB: selected NC candidate withdrawn before external handshake",
        ),
    ),
)

# G-RESP-ROUTE / LQU-ID / LQU-REUSE / C-ID / C-REUSE
RESP_ROUTE_GROUP = CoverGroupDef(
    "resp_route",
    (
        CoverPointDef(
            "mid_value",
            {
                **{f"mid_{i}": Bin.values(i) for i in range(16)},
                "mid_16": Bin.values(16),
                "mid_17": Bin.values(17),
                "mid_127": Bin.values(127),
            },
            description="C-ID: observed idResp bits_mid legal 0..15 and protocol-out 16/17/127",
        ),
        CoverPointDef(
            "idresp_event",
            _bool_bins(),
            description="C-ID: io_uncache_idResp_valid observed with a legal mid",
        ),
        CoverPointDef(
            "resp_event",
            _bool_bins(),
            description="C-ID: io_uncache_resp_valid observed",
        ),
        CoverPointDef(
            "resp_match",
            {"matched": Bin.values(0), "unmatched_sid": Bin.values(1), "unbound_sid": Bin.values(2)},
            description="C-ID: response routing result against the agent mid/sid ledger",
        ),
        CoverPointDef(
            "sid_merge",
            {"single_mid": Bin.values(0), "multi_mid": Bin.values(1)},
            description="C-ID: multiple mids sharing one sid write-back",
        ),
        CoverPointDef(
            "resp_order",
            {"in_order": Bin.values(0), "out_of_order": Bin.values(1)},
            description="C-ID: response arrival order relative to request issue order",
        ),
        CoverPointDef(
            "error_nderr",
            {
                "clean": Bin.values(0),
                "nderr": Bin.values(1),
                "derr": Bin.values(2),
                "both": Bin.values(3),
            },
            description="C-ID: response error/nderr combination observed at write-back",
        ),
        CoverPointDef(
            "sid_reuse",
            {"first_use": Bin.values(0), "normal_reuse": Bin.values(1)},
            description="C-REUSE: sid use after old entry was consumed (overlap deferred)",
        ),
    ),
)

# G-WAKE-BYPASS / LQU-WAKE / LQU-BYPASS / C-WAKE / C-BYPASS
WAKE_BYPASS_GROUP = CoverGroupDef(
    "wake_bypass",
    (
        CoverPointDef(
            "wakeup_type",
            {"mmio": Bin.values(0), "nc": Bin.values(1), "both": Bin.values(2)},
            description="C-WAKE: wakeup channel observed on the beat",
        ),
        CoverPointDef(
            "wakeup_multi",
            {"single": Bin.values(0), "multi_waiting": Bin.values(1)},
            description="C-WAKE: multiple entries waiting in the same wakeup class",
        ),
        CoverPointDef(
            "bypass_lane",
            {
                "lane_0": Bin.values(0),
                "lane_1": Bin.values(1),
                "lane_2": Bin.values(2),
                "multi_lane": Bin.values(3),
            },
            description="C-BYPASS: bypass lane(s) active on the beat",
        ),
        CoverPointDef(
            "bypass_match",
            {
                "nc_match": Bin.values(0),
                "mmio_match": Bin.values(1),
                "nonmatch_type": Bin.values(2),
                "nonmatch_lqidx": Bin.values(3),
                "nonmatch_not_out": Bin.values(4),
                "valid_zero": Bin.values(5),
            },
            description="C-BYPASS: s0Req match class against real entry type/lqIdx/Out state",
        ),
        CoverPointDef(
            "repeat_lane",
            {
                "single": Bin.values(0),
                "two_same_entry": Bin.values(1),
                "three_same_entry": Bin.values(2),
            },
            description="C-BYPASS: multiple lanes hitting the same entry on one beat",
        ),
        CoverPointDef(
            "error_domain",
            {
                "clean": Bin.values(0),
                "nderr": Bin.values(1),
                "derr": Bin.values(2),
                "both": Bin.values(3),
            },
            description="C-BYPASS: observed s2Resp nderr/derr result domain",
        ),
        CoverPointDef(
            "s2_data_class",
            {"zero": Bin.values(0), "nonzero": Bin.values(1)},
            description="C-BYPASS: observed 128-bit s2Resp data content class",
        ),
    ),
)

# G-EXCEPTION / LQU-EXCEPTION / C-EXCEPTION
EXCEPTION_INFO_GROUP = CoverGroupDef(
    "exception_info",
    (
        CoverPointDef(
            "exception_vec_class",
            {"none": Bin.values(0), "single": Bin.values(1), "multi": Bin.values(2)},
            description="C-EXCEPTION: 10-bit exception vector class observed at exceptionInfo",
        ),
        CoverPointDef(
            "exception_bit_index",
            {
                "vec5": Bin.values(2),
                "vec19": Bin.values(7),
                "none": Bin.values(10),
            },
            description=(
                "C-EXCEPTION: observable exported exceptionVec bit index; "
                "LQU-FILTER rejects any request carrying an exception bit so the "
                "request-derived bits 3/4/6/7/13/15/21/23 are constant 0 for "
                "admitted entries and only response nderr/derr map to vec5/vec19"
            ),
        ),
        CoverPointDef(
            "vaddr_source",
            {"equals_fullva": Bin.values(0)},
            description=(
                "C-EXCEPTION: observed exceptionInfo vaddr equals request 64-bit "
                "fullva; a differing value is an independent-compare failure, not "
                "a coverage target"
            ),
        ),
        CoverPointDef(
            "gpaddr_high_nonzero",
            _bool_bins(),
            description="C-EXCEPTION: upper 14 bits of observed 64-bit gpaddr (OBS-GPADDR conflict)",
        ),
        CoverPointDef(
            "is_hyper",
            _bool_bins(),
            description="C-EXCEPTION: observed io_exceptionInfo_bits_isHyper",
        ),
        CoverPointDef(
            "vsnonleaf",
            _bool_bins(),
            description="C-EXCEPTION: observed io_exceptionInfo_bits_isForVSnonLeafPTE",
        ),
        CoverPointDef(
            "multi_entry_priority",
            {"single": Bin.values(0), "multi_same_cycle": Bin.values(1)},
            description="C-EXCEPTION: one or multiple entries consumed on the same beat",
        ),
        CoverPointDef(
            "rob_idx_is_former",
            _bool_bins(),
            description="C-EXCEPTION: observed io_exceptionInfo_bits_robIdx_isFormer",
        ),
    ),
)

# G-RESET-FLUSH / LQU-RESET / LQU-FLUSH / C-RESET / C-FLUSH
RESET_FLUSH_GROUP = CoverGroupDef(
    "reset_flush",
    (
        CoverPointDef(
            "reset_seen",
            _bool_bins(),
            description="C-RESET: reset asserted around an observed state window",
        ),
        CoverPointDef(
            "redirect_current",
            {"none": Bin.values(0), "covers": Bin.values(1), "unrelated": Bin.values(2)},
            description="C-FLUSH: current-beat redirect coverage of an in-flight entry",
        ),
        CoverPointDef(
            "redirect_with_buffered_req",
            _bool_bins(),
            description="C-FLUSH: redirect while a bus request is already captured",
        ),
        CoverPointDef(
            "redirect_with_candidate",
            _bool_bins(),
            description="C-FLUSH: redirect while an NC candidate is selected but not handshaken",
        ),
        CoverPointDef(
            "redirect_level",
            _bool_bins(),
            description="C-FLUSH: observed io_redirect_bits_level",
        ),
    ),
)

# G-IDLE / LQU-IDLE / C-IDLE
IDLE_OBSERVABILITY_GROUP = CoverGroupDef(
    "idle_observability",
    (
        CoverPointDef(
            "mmio_busy",
            _bool_bins(),
            description="C-IDLE: observed io_rob_mmioBusy level on the stable window",
        ),
        CoverPointDef(
            "activity_class",
            {"idle": Bin.values(0), "nc_only": Bin.values(1), "mmio_inflight": Bin.values(2)},
            description="C-IDLE: activity ledger class at the observation beat",
        ),
        CoverPointDef(
            "all_req_valid_zero",
            _bool_bins(),
            description="C-IDLE: all io_req_0..2 valid inputs are disabled",
        ),
        CoverPointDef(
            "nonmatch_bypass",
            _bool_bins(),
            description="C-IDLE: a valid bypass request did not match any Out-valid entry",
        ),
        CoverPointDef(
            "side_effect_output_valid",
            {"none": Bin.values(0), "present": Bin.values(1)},
            description="C-IDLE: any valid output produced during a no-side-effect window",
        ),
    ),
)

# G-OBSERVABILITY / LQU-OBS-READY / LQU-OBS-GPADDR / LQU-OBS-REQDATA
OBSERVABILITY_GROUP = CoverGroupDef(
    "observability",
    (
        CoverPointDef(
            "req_data_class",
            {"zero": Bin.values(0)},
            description=(
                "C-OBS-REQDATA: observed io_uncache_req_bits_data on a handshake; "
                "generated RTL drives constant 0 and a nonzero value is a checker finding"
            ),
        ),
        CoverPointDef(
            "gpaddr_high14",
            {"zero": Bin.values(0), "nonzero": Bin.values(1)},
            description="C-OBS-GPADDR: upper 14 bits of observed io_exceptionInfo_bits_gpaddr",
        ),
        CoverPointDef(
            "uncache_req_ready",
            _bool_bins(),
            description="C-OBS-READY: observed io_uncache_req_ready handshake input",
        ),
        CoverPointDef(
            "req_valid_with_ready_low",
            _bool_bins(),
            description="C-OBS-READY: request valid held while ready is low",
        ),
    ),
)


# ---------------------------------------------------------------------------
# Direct signal groups (bound to real DUT pins and registered with Execution)
# ---------------------------------------------------------------------------

# C-SORT / C-FILTER direct input observations
REQ_SIGNAL_GROUP = CoverGroupDef(
    "req_signals",
    (
        CoverPointDef("req0_valid", _bool_bins(), description="C-SORT: io_req_0_valid"),
        CoverPointDef("req1_valid", _bool_bins(), description="C-SORT: io_req_1_valid"),
        CoverPointDef("req2_valid", _bool_bins(), description="C-SORT: io_req_2_valid"),
        CoverPointDef("req0_nc", _bool_bins(), description="C-FILTER: io_req_0_bits_nc"),
        CoverPointDef("req0_mmio", _bool_bins(), description="C-FILTER: io_req_0_bits_mmio"),
        CoverPointDef("req1_nc", _bool_bins(), description="C-FILTER: io_req_1_bits_nc"),
        CoverPointDef("req1_mmio", _bool_bins(), description="C-FILTER: io_req_1_bits_mmio"),
        CoverPointDef("req2_nc", _bool_bins(), description="C-FILTER: io_req_2_bits_nc"),
        CoverPointDef("req2_mmio", _bool_bins(), description="C-FILTER: io_req_2_bits_mmio"),
        CoverPointDef("req0_need_rep", _bool_bins(), description="C-FILTER: io_req_0_bits_rep_info_need_rep"),
        CoverPointDef("req0_cause_0", _bool_bins(), description="C-FILTER: io_req_0_bits_rep_info_cause_0"),
        CoverPointDef("req0_rob_flag", _bool_bins(), description="C-SORT: io_req_0_bits_uop_robIdx_flag"),
        CoverPointDef("req0_rob_isFormer", _bool_bins(), description="C-SORT: io_req_0_bits_uop_robIdx_isFormer"),
        CoverPointDef("redirect_valid", _bool_bins(), description="C-FILTER: io_redirect_valid"),
        CoverPointDef("redirect_level", _bool_bins(), description="C-FLUSH: io_redirect_bits_level"),
    ),
)

# C-ARB / C-PIPE direct bus request observations
UNCACHE_REQ_SIGNAL_GROUP = CoverGroupDef(
    "uncache_req_signals",
    (
        CoverPointDef("valid", _bool_bins(), description="C-ARB: io_uncache_req_valid"),
        CoverPointDef("ready", _bool_bins(), description="C-ARB: io_uncache_req_ready"),
        CoverPointDef("bits_nc", _bool_bins(), description="C-ARB: io_uncache_req_bits_nc"),
        CoverPointDef("bits_memBackTypeMM", _bool_bins(), description="C-ARB: io_uncache_req_bits_memBackTypeMM"),
        CoverPointDef("bits_robIdx_flag", _bool_bins(), description="C-ARB: io_uncache_req_bits_robIdx_flag"),
        CoverPointDef("bits_robIdx_isFormer", _bool_bins(), description="C-ARB: io_uncache_req_bits_robIdx_isFormer"),
        CoverPointDef(
            "bits_id",
            {f"id_{i}": Bin.values(i) for i in range(16)},
            description="C-ARB: io_uncache_req_bits_id legal entry id 0..15",
        ),
    ),
)

# C-WAKE direct wakeup observations
WAKEUP_SIGNAL_GROUP = CoverGroupDef(
    "wakeup_signals",
    (
        CoverPointDef("mmio_valid", _bool_bins(), description="C-WAKE: io_mmioWakeup_valid"),
        CoverPointDef("nc_valid", _bool_bins(), description="C-WAKE: io_ncWakeup_valid"),
        CoverPointDef("mmio_flag", _bool_bins(), description="C-WAKE: io_mmioWakeup_bits_flag"),
        CoverPointDef("nc_flag", _bool_bins(), description="C-WAKE: io_ncWakeup_bits_flag"),
    ),
)

# C-BYPASS direct bypass observations
BYPASS_SIGNAL_GROUP = CoverGroupDef(
    "bypass_signals",
    (
        CoverPointDef("bypass0_s0_valid", _bool_bins(), description="C-BYPASS: io_bypass_0_s0Req_valid"),
        CoverPointDef("bypass1_s0_valid", _bool_bins(), description="C-BYPASS: io_bypass_1_s0Req_valid"),
        CoverPointDef("bypass2_s0_valid", _bool_bins(), description="C-BYPASS: io_bypass_2_s0Req_valid"),
        CoverPointDef("bypass0_s1_valid", _bool_bins(), description="C-BYPASS: io_bypass_0_s1Resp_valid"),
        CoverPointDef("bypass1_s1_valid", _bool_bins(), description="C-BYPASS: io_bypass_1_s1Resp_valid"),
        CoverPointDef("bypass2_s1_valid", _bool_bins(), description="C-BYPASS: io_bypass_2_s1Resp_valid"),
        CoverPointDef("bypass0_s2_valid", _bool_bins(), description="C-BYPASS: io_bypass_0_s2Resp_valid"),
        CoverPointDef("bypass1_s2_valid", _bool_bins(), description="C-BYPASS: io_bypass_1_s2Resp_valid"),
        CoverPointDef("bypass2_s2_valid", _bool_bins(), description="C-BYPASS: io_bypass_2_s2Resp_valid"),
        CoverPointDef("bypass0_s2_nderr", _bool_bins(), description="C-BYPASS: io_bypass_0_s2Resp_bits_nderr"),
        CoverPointDef("bypass0_s2_derr", _bool_bins(), description="C-BYPASS: io_bypass_0_s2Resp_bits_derr"),
        CoverPointDef("bypass0_s0_isNCReplay", _bool_bins(), description="C-BYPASS: io_bypass_0_s0Req_bits_isNCReplay"),
        CoverPointDef("bypass0_s0_isMMIOReplay", _bool_bins(), description="C-BYPASS: io_bypass_0_s0Req_bits_isMMIOReplay"),
    ),
)

# C-ROLLBACK direct rollback observations
ROLLBACK_SIGNAL_GROUP = CoverGroupDef(
    "rollback_signals",
    (
        CoverPointDef("valid", _bool_bins(), description="C-ROLLBACK: io_rollback_valid"),
        CoverPointDef("ftqIdx_flag", _bool_bins(), description="C-ROLLBACK: io_rollback_bits_ftqIdx_flag"),
        CoverPointDef("isRVC", _bool_bins(), description="C-ROLLBACK: io_rollback_bits_isRVC"),
        CoverPointDef(
            "level",
            {"high": Bin.values(1)},
            description=(
                "C-ROLLBACK: io_rollback_bits_level; generated design drives level=1 "
                "on every valid rollback (oldestOneHot OR) and the register has no reset, "
                "so low is unreachable on valid beats and stale non-valid payload is not "
                "a functional target"
            ),
        ),
        CoverPointDef("robIdx_flag", _bool_bins(), description="C-ROLLBACK: io_rollback_bits_robIdx_flag"),
        CoverPointDef("robIdx_isFormer", _bool_bins(), description="C-ROLLBACK: io_rollback_bits_robIdx_isFormer"),
    ),
)

# C-EXCEPTION direct exception observations
EXCEPTION_SIGNAL_GROUP = CoverGroupDef(
    "exception_signals",
    (
        CoverPointDef("valid", _bool_bins(), description="C-EXCEPTION: io_exceptionInfo_valid"),
        CoverPointDef("isHyper", _bool_bins(), description="C-EXCEPTION: io_exceptionInfo_bits_isHyper"),
        CoverPointDef("isForVSnonLeafPTE", _bool_bins(), description="C-EXCEPTION: io_exceptionInfo_bits_isForVSnonLeafPTE"),
        CoverPointDef("robIdx_flag", _bool_bins(), description="C-EXCEPTION: io_exceptionInfo_bits_robIdx_flag"),
        CoverPointDef("robIdx_isFormer", _bool_bins(), description="C-EXCEPTION: io_exceptionInfo_bits_robIdx_isFormer"),
        CoverPointDef("vec3", {"low": Bin.values(0)}, description="C-EXCEPTION: io_exceptionInfo_bits_exceptionVec_3 (constant 0: request exception bits filtered)"),
        CoverPointDef("vec4", {"low": Bin.values(0)}, description="C-EXCEPTION: io_exceptionInfo_bits_exceptionVec_4 (constant 0: request exception bits filtered)"),
        CoverPointDef("vec5", _bool_bins(), description="C-EXCEPTION: io_exceptionInfo_bits_exceptionVec_5 (response nderr)"),
        CoverPointDef("vec6", {"low": Bin.values(0)}, description="C-EXCEPTION: io_exceptionInfo_bits_exceptionVec_6 (constant 0: request exception bits filtered)"),
        CoverPointDef("vec7", {"low": Bin.values(0)}, description="C-EXCEPTION: io_exceptionInfo_bits_exceptionVec_7 (constant 0: request exception bits filtered)"),
        CoverPointDef("vec13", {"low": Bin.values(0)}, description="C-EXCEPTION: io_exceptionInfo_bits_exceptionVec_13 (constant 0: request exception bits filtered)"),
        CoverPointDef("vec15", {"low": Bin.values(0)}, description="C-EXCEPTION: io_exceptionInfo_bits_exceptionVec_15 (constant 0: request exception bits filtered)"),
        CoverPointDef("vec19", _bool_bins(), description="C-EXCEPTION: io_exceptionInfo_bits_exceptionVec_19 (response derr)"),
        CoverPointDef("vec21", {"low": Bin.values(0)}, description="C-EXCEPTION: io_exceptionInfo_bits_exceptionVec_21 (constant 0: request exception bits filtered)"),
        CoverPointDef("vec23", {"low": Bin.values(0)}, description="C-EXCEPTION: io_exceptionInfo_bits_exceptionVec_23 (constant 0: request exception bits filtered)"),
    ),
)

# C-IDLE direct idle observations
IDLE_SIGNAL_GROUP = CoverGroupDef(
    "idle_signals",
    (
        CoverPointDef("mmioBusy", _bool_bins(), description="C-IDLE: io_rob_mmioBusy"),
        CoverPointDef("uncache_req_valid", _bool_bins(), description="C-IDLE: io_uncache_req_valid"),
        CoverPointDef("rollback_valid", _bool_bins(), description="C-IDLE: io_rollback_valid"),
        CoverPointDef("exceptionInfo_valid", _bool_bins(), description="C-IDLE: io_exceptionInfo_valid"),
    ),
)


# ---------------------------------------------------------------------------
# Auxiliary self-check group (capture=False, never part of formal coverage JSON)
# ---------------------------------------------------------------------------

SPEC_CONSISTENCY_GROUP = CoverGroupDef(
    "spec_consistency",
    (
        CoverPointDef(
            "scenario_status",
            {"active": Bin.values(0), "deferred": Bin.values(1), "out_of_domain": Bin.values(2)},
            description="self-check: scenario status from verification spec",
        ),
        CoverPointDef(
            "requirement_covered",
            {"covered": Bin.values(0), "missing": Bin.values(1)},
            description="self-check: every requirement has a scenario or explicit disposition",
        ),
        CoverPointDef(
            "checkpoint_mapped",
            {"mapped": Bin.values(0), "missing": Bin.values(1)},
            description="self-check: every checkpoint ID is present in coverage.py",
        ),
    ),
)


# ---------------------------------------------------------------------------
# Sampling entry points
# ---------------------------------------------------------------------------

def _signal_execution(backend, clock, group_def, name, fields):
    """Bind real DUT pin fields on the rising edge and register with Execution."""
    group = group_def.instantiate(name)
    group.bind(trigger=RisingEdge(clock), fields=fields, strategy="auto")
    return Execution(backend, coverage=[group])


def request_signal_execution(backend, clock, dut):
    """Sample request/redirect input pins used by SORT/FILTER checkpoints."""
    fields = {
        "req0_valid": dut.io_req_0_valid,
        "req1_valid": dut.io_req_1_valid,
        "req2_valid": dut.io_req_2_valid,
        "req0_nc": dut.io_req_0_bits_nc,
        "req0_mmio": dut.io_req_0_bits_mmio,
        "req1_nc": dut.io_req_1_bits_nc,
        "req1_mmio": dut.io_req_1_bits_mmio,
        "req2_nc": dut.io_req_2_bits_nc,
        "req2_mmio": dut.io_req_2_bits_mmio,
        "req0_need_rep": dut.io_req_0_bits_rep_info_need_rep,
        "req0_cause_0": dut.io_req_0_bits_rep_info_cause_0,
        "req0_rob_flag": dut.io_req_0_bits_uop_robIdx_flag,
        "req0_rob_isFormer": dut.io_req_0_bits_uop_robIdx_isFormer,
        "redirect_valid": dut.io_redirect_valid,
        "redirect_level": dut.io_redirect_bits_level,
    }
    return _signal_execution(
        backend, clock, REQ_SIGNAL_GROUP, "loadqueueuncache.req_signals", fields
    )


def uncache_req_signal_execution(backend, clock, dut):
    """Sample uncache request output/ready pins used by ARB/PIPE checkpoints."""
    fields = {
        "valid": dut.io_uncache_req_valid,
        "ready": dut.io_uncache_req_ready,
        "bits_nc": dut.io_uncache_req_bits_nc,
        "bits_memBackTypeMM": dut.io_uncache_req_bits_memBackTypeMM,
        "bits_robIdx_flag": dut.io_uncache_req_bits_robIdx_flag,
        "bits_robIdx_isFormer": dut.io_uncache_req_bits_robIdx_isFormer,
        "bits_id": dut.io_uncache_req_bits_id,
    }
    return _signal_execution(
        backend,
        clock,
        UNCACHE_REQ_SIGNAL_GROUP,
        "loadqueueuncache.uncache_req_signals",
        fields,
    )


def wakeup_signal_execution(backend, clock, dut):
    """Sample MMIO/NC wakeup pins used by WAKE checkpoints."""
    fields = {
        "mmio_valid": dut.io_mmioWakeup_valid,
        "nc_valid": dut.io_ncWakeup_valid,
        "mmio_flag": dut.io_mmioWakeup_bits_flag,
        "nc_flag": dut.io_ncWakeup_bits_flag,
    }
    return _signal_execution(
        backend, clock, WAKEUP_SIGNAL_GROUP, "loadqueueuncache.wakeup_signals", fields
    )


def bypass_signal_execution(backend, clock, dut):
    """Sample bypass request/response pins used by BYPASS checkpoints."""
    fields = {
        "bypass0_s0_valid": dut.io_bypass_0_s0Req_valid,
        "bypass1_s0_valid": dut.io_bypass_1_s0Req_valid,
        "bypass2_s0_valid": dut.io_bypass_2_s0Req_valid,
        "bypass0_s1_valid": dut.io_bypass_0_s1Resp_valid,
        "bypass1_s1_valid": dut.io_bypass_1_s1Resp_valid,
        "bypass2_s1_valid": dut.io_bypass_2_s1Resp_valid,
        "bypass0_s2_valid": dut.io_bypass_0_s2Resp_valid,
        "bypass1_s2_valid": dut.io_bypass_1_s2Resp_valid,
        "bypass2_s2_valid": dut.io_bypass_2_s2Resp_valid,
        "bypass0_s2_nderr": dut.io_bypass_0_s2Resp_bits_nderr,
        "bypass0_s2_derr": dut.io_bypass_0_s2Resp_bits_derr,
        "bypass0_s0_isNCReplay": dut.io_bypass_0_s0Req_bits_isNCReplay,
        "bypass0_s0_isMMIOReplay": dut.io_bypass_0_s0Req_bits_isMMIOReplay,
    }
    return _signal_execution(
        backend, clock, BYPASS_SIGNAL_GROUP, "loadqueueuncache.bypass_signals", fields
    )


def rollback_signal_execution(backend, clock, dut):
    """Sample rollback output pins used by ROLLBACK checkpoints."""
    fields = {
        "valid": dut.io_rollback_valid,
        "ftqIdx_flag": dut.io_rollback_bits_ftqIdx_flag,
        "isRVC": dut.io_rollback_bits_isRVC,
        "level": dut.io_rollback_bits_level,
        "robIdx_flag": dut.io_rollback_bits_robIdx_flag,
        "robIdx_isFormer": dut.io_rollback_bits_robIdx_isFormer,
    }
    return _signal_execution(
        backend, clock, ROLLBACK_SIGNAL_GROUP, "loadqueueuncache.rollback_signals", fields
    )


def exception_signal_execution(backend, clock, dut):
    """Sample exceptionInfo output pins used by EXCEPTION checkpoints."""
    fields = {
        "valid": dut.io_exceptionInfo_valid,
        "isHyper": dut.io_exceptionInfo_bits_isHyper,
        "isForVSnonLeafPTE": dut.io_exceptionInfo_bits_isForVSnonLeafPTE,
        "robIdx_flag": dut.io_exceptionInfo_bits_robIdx_flag,
        "robIdx_isFormer": dut.io_exceptionInfo_bits_robIdx_isFormer,
        "vec3": dut.io_exceptionInfo_bits_exceptionVec_3,
        "vec4": dut.io_exceptionInfo_bits_exceptionVec_4,
        "vec5": dut.io_exceptionInfo_bits_exceptionVec_5,
        "vec6": dut.io_exceptionInfo_bits_exceptionVec_6,
        "vec7": dut.io_exceptionInfo_bits_exceptionVec_7,
        "vec13": dut.io_exceptionInfo_bits_exceptionVec_13,
        "vec15": dut.io_exceptionInfo_bits_exceptionVec_15,
        "vec19": dut.io_exceptionInfo_bits_exceptionVec_19,
        "vec21": dut.io_exceptionInfo_bits_exceptionVec_21,
        "vec23": dut.io_exceptionInfo_bits_exceptionVec_23,
    }
    return _signal_execution(
        backend,
        clock,
        EXCEPTION_SIGNAL_GROUP,
        "loadqueueuncache.exception_signals",
        fields,
    )


def idle_signal_execution(backend, clock, dut):
    """Sample idle/busy output pins used by IDLE checkpoints."""
    fields = {
        "mmioBusy": dut.io_rob_mmioBusy,
        "uncache_req_valid": dut.io_uncache_req_valid,
        "rollback_valid": dut.io_rollback_valid,
        "exceptionInfo_valid": dut.io_exceptionInfo_valid,
    }
    return _signal_execution(
        backend, clock, IDLE_SIGNAL_GROUP, "loadqueueuncache.idle_signals", fields
    )


def instantiate_transaction_group(group_def, name):
    """Create one transaction-level group instance for monitor-side sampling."""
    return group_def.instantiate(name)


def sample_transaction(group, snapshot):
    """Sample real observed transaction fields into an instantiated group.

    The monitor builds snapshot from actual DUT pins and its independent
    ledger (accepted/rejected requests, observed responses and outputs).  It
    must not pass scenario tags, expected values, or constants in place of
    observed fields.
    """
    group.sample(dict(snapshot))


def consistency_group():
    """Return the auxiliary local self-check group with capture disabled."""
    return SPEC_CONSISTENCY_GROUP.instantiate(
        "loadqueueuncache.spec_consistency", capture=False
    )


__all__ = [
    "GROUP_SPECS",
    "COVERAGE_POLICY",
    "SORT_FILTER_GROUP",
    "ALLOC_CAPACITY_GROUP",
    "ROLLBACK_GROUP",
    "ARB_PIPE_GROUP",
    "RESP_ROUTE_GROUP",
    "WAKE_BYPASS_GROUP",
    "EXCEPTION_INFO_GROUP",
    "RESET_FLUSH_GROUP",
    "IDLE_OBSERVABILITY_GROUP",
    "OBSERVABILITY_GROUP",
    "REQ_SIGNAL_GROUP",
    "UNCACHE_REQ_SIGNAL_GROUP",
    "WAKEUP_SIGNAL_GROUP",
    "BYPASS_SIGNAL_GROUP",
    "ROLLBACK_SIGNAL_GROUP",
    "EXCEPTION_SIGNAL_GROUP",
    "IDLE_SIGNAL_GROUP",
    "SPEC_CONSISTENCY_GROUP",
    "request_signal_execution",
    "uncache_req_signal_execution",
    "wakeup_signal_execution",
    "bypass_signal_execution",
    "rollback_signal_execution",
    "exception_signal_execution",
    "idle_signal_execution",
    "instantiate_transaction_group",
    "sample_transaction",
    "consistency_group",
]
