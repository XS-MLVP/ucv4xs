"""Functional coverage model for LoadPipe.

Traceability
------------
Requirements are defined in `ut_project/docs/spec/design/LoadPipe.md`
(LP-REQ-001..LP-REQ-010) and scenarios in
`ut_project/docs/spec/verification/LoadPipe.md`.

Behavior groups -> checkpoints -> formal coverage groups:
  * G-PIPE / LP-REQ-001      -> C-PIPE     -> load_pipe.transaction
  * G-ADDR / LP-REQ-002      -> C-ADDR     -> load_pipe.transaction, load_pipe.miss
  * G-HIT  / LP-REQ-003      -> C-HIT      -> load_pipe.transaction
  * G-MISS / LP-REQ-004      -> C-MISS     -> load_pipe.miss
  * G-KILL / LP-REQ-005      -> C-KILL     -> load_pipe.transaction
  * G-S2KILL / LP-REQ-010    -> C-S2KILL   -> load_pipe.observation.deferred (capture=False)
  * G-CONFLICT / LP-REQ-006  -> C-CONFLICT -> load_pipe.conflict
  * G-MASK / LP-REQ-007      -> C-MASK     -> load_pipe.transaction
  * G-SPEC / LP-REQ-008      -> C-SPEC     -> load_pipe.miss
  * G-RESET / LP-REQ-009     -> C-RESET    -> load_pipe.observation.deferred (capture=False)

Formal functional coverage groups captured by RunToffee:
  * load_pipe.transaction
  * load_pipe.miss
  * load_pipe.conflict

Auxiliary groups explicitly use capture=False so local selftest / deferred
observation sampling does not enter the formal functional coverage JSON:
  * load_pipe.observation.deferred - C-S2KILL and C-RESET observation only;
    LP-REQ-010 and LP-REQ-009 are open/deferred in the verification spec.
  * load_pipe.selftest.auxiliary   - coverage infrastructure selftest only.

Sampling ownership
------------------
The formal groups are sampled from immutable transaction snapshots captured by
the monitor/scoreboard in the single consumption path, using the same snapshot
that is used for comparison. The snapshot keys are the declared cover point
names below; the monitor derives them from exported DUT pins and request
identity without reading DUT internal registers or copying expected values.

The auxiliary selftest group is bound directly to exported DUT pins and
registered with `Execution(backend, coverage=[group])` following
`guide_doc/ut_coverage.md`.

A coverage bin hit or a complete definition does not prove functional
correctness; actual field comparisons and completion obligations remain with
the environment/checker and real tests.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


GROUP_TRANSACTION = "load_pipe.transaction"
GROUP_MISS = "load_pipe.miss"
GROUP_CONFLICT = "load_pipe.conflict"
GROUP_DEFERRED = "load_pipe.observation.deferred"
GROUP_SELFTEST = "load_pipe.selftest.auxiliary"

# Checkpoint ID -> requirement ID, mirroring the design specification.
CHECKPOINT_REQUIREMENTS = {
    "C-PIPE": "LP-REQ-001",
    "C-ADDR": "LP-REQ-002",
    "C-HIT": "LP-REQ-003",
    "C-MISS": "LP-REQ-004",
    "C-KILL": "LP-REQ-005",
    "C-S2KILL": "LP-REQ-010",
    "C-CONFLICT": "LP-REQ-006",
    "C-MASK": "LP-REQ-007",
    "C-SPEC": "LP-REQ-008",
    "C-RESET": "LP-REQ-009",
}

# Checkpoint -> formal/auxiliary cover group and cover point names.
CHECKPOINT_COVERAGE_POINTS = {
    "C-PIPE": (
        GROUP_TRANSACTION,
        ("accept_ready", "request_gap"),
    ),
    "C-ADDR": (
        GROUP_TRANSACTION,
        ("addr_offset_class", "set_index_boundary", "load128", "miss_addr_aligned"),
    ),
    "C-HIT": (
        GROUP_TRANSACTION,
        ("way_hit", "coh_state_valid", "resp_miss", "data_pattern"),
    ),
    "C-MISS": (
        GROUP_MISS,
        (
            "miss_req_valid",
            "miss_req_ready",
            "mshr_full",
            "wbq_block",
            "miss_resp_handled",
            "resp_handled",
            "mq_nack",
            "miss_control_cross",
        ),
    ),
    "C-KILL": (
        GROUP_TRANSACTION,
        ("s1_kill",),
    ),
    "C-S2KILL": (
        GROUP_DEFERRED,
        ("s2_kill_input",),
    ),
    "C-CONFLICT": (
        GROUP_CONFLICT,
        (
            "bank_conflict_slow",
            "rr_bank_conflict_slow",
            "s2_bank_conflict",
            "s2_rr_bank_conflict",
            "conflict_input_combo",
            "conflict_output_combo",
            "conflict_cycle_kind",
        ),
    ),
    "C-MASK": (
        GROUP_TRANSACTION,
        (
            "instrtype_prefetch",
            "bank_read_valid",
            "mask_kind",
            "mask_offset_cross",
            "lqidx_flag",
            "load128",
        ),
    ),
    "C-SPEC": (
        GROUP_MISS,
        (
            "spec_query_valid",
            "specmiss_input",
            "grant_valid",
            "isSpecMiss",
            "spec_control_cross",
        ),
    ),
    "C-RESET": (
        GROUP_DEFERRED,
        ("reset_active",),
    ),
}


def _define_aux_group(name, points):
    """Create an auxiliary cover group with capture disabled when supported."""
    try:
        return CoverGroupDef(name, points, capture=False)
    except TypeError:
        return CoverGroupDef(name, points)


TRANSACTION_GROUP = CoverGroupDef(
    "transaction",
    (
        CoverPointDef(
            "accept_ready",
            {
                "ready_low": Bin.values(0),
                "ready_high": Bin.values(1),
            },
            description=(
                "C-PIPE / LP-REQ-001: S0 acceptance boundary "
                "io_lsu_req_valid && io_lsu_req_ready at rising edge."
            ),
        ),
        CoverPointDef(
            "request_gap",
            {
                "back_to_back": Bin.values(0),
                "one_cycle_gap": Bin.values(1),
                "two_or_more_cycle_gap": Bin.values(2),
            },
            description=(
                "C-PIPE / LP-REQ-001: accepted-request spacing classes for "
                "back-to-back and gapped pipeline streams."
            ),
        ),
        CoverPointDef(
            "addr_offset_class",
            {
                "offset_0": Bin.values(0),
                "offset_1": Bin.values(1),
                "offset_2": Bin.values(2),
                "offset_3": Bin.values(3),
            },
            description=(
                "C-ADDR / LP-REQ-002: vaddr[5:4] 16B offset classes used by "
                "tag/meta index, bank address and bankMask shifting."
            ),
        ),
        CoverPointDef(
            "set_index_boundary",
            {
                "set_index_zero": Bin.values(0),
                "set_index_max": Bin.values(255),
            },
            description=(
                "C-ADDR / LP-REQ-002: 8-bit set-index boundary classes "
                "0 and 255 with adjacent samples supplied by scenarios."
            ),
        ),
        CoverPointDef(
            "load128",
            {
                "load128_off": Bin.values(0),
                "load128_on": Bin.values(1),
            },
            description=(
                "C-ADDR/C-MASK / LP-REQ-002/LP-REQ-007: load128Req=0/1 "
                "address low-4-bit clearing and contiguous 8-bank mask."
            ),
        ),
        CoverPointDef(
            "way_hit",
            {
                "no_way_hit": Bin.values(0),
                "way0_hit": Bin.values(1),
                "way1_hit": Bin.values(2),
                "way2_hit": Bin.values(4),
                "way3_hit": Bin.values(8),
            },
            description=(
                "C-HIT / LP-REQ-003: legal at-most-one-way matches and the "
                "no-match class; value is the S1 one-hot way_en."
            ),
        ),
        CoverPointDef(
            "coh_state_valid",
            {
                "coh_state_zero": Bin.values(0),
                "coh_state_nonzero": Bin.values(1),
            },
            description=(
                "C-HIT / LP-REQ-003: matched-way coh_state zero/nonzero "
                "classification used by the independent way-match model."
            ),
        ),
        CoverPointDef(
            "resp_miss",
            {
                "resp_hit": Bin.values(0),
                "resp_miss": Bin.values(1),
            },
            description=(
                "C-HIT / LP-REQ-003: S2 io_lsu_resp_bits_miss result domain "
                "for hit and no-match requests."
            ),
        ),
        CoverPointDef(
            "data_pattern",
            {
                "data_all_zero": Bin.values(0),
                "data_all_one": Bin.values(1),
                "data_walking_one": Bin.values(2),
                "data_unique_per_bank": Bin.values(3),
            },
            description=(
                "C-HIT / LP-REQ-003: 128-bit bank concatenation data patterns "
                "all-zero, all-one, walking-one and per-bank unique ID."
            ),
        ),
        CoverPointDef(
            "s1_kill",
            {
                "s1_no_kill": Bin.values(0),
                "s1_kill": Bin.values(1),
            },
            description=(
                "C-KILL / LP-REQ-005: S1 kill event class at the S1 request "
                "phase; post-kill suppression is compared by the checker."
            ),
        ),
        CoverPointDef(
            "instrtype_prefetch",
            {
                "instrtype_other": Bin.values(0),
                "instrtype_prefetch": Bin.values(1),
            },
            description=(
                "C-MASK / LP-REQ-007: instrtype=3 prefetch exclusion versus "
                "non-prefetch control for banked_data_read.valid."
            ),
        ),
        CoverPointDef(
            "bank_read_valid",
            {
                "bank_read_invalid": Bin.values(0),
                "bank_read_valid": Bin.values(1),
            },
            description=(
                "C-MASK / LP-REQ-007: S1 io_banked_data_read_valid observed "
                "value for normal and prefetch requests."
            ),
        ),
        CoverPointDef(
            "mask_kind",
            {
                "mask_all_zero": Bin.values(0),
                "mask_single_pair": Bin.values(1),
                "mask_all_one": Bin.values(2),
                "mask_single_bit_in_pair": Bin.values(3),
                "mask_load128": Bin.values(4),
            },
            description=(
                "C-MASK / LP-REQ-007: 16-bit mask pair-OR classes plus the "
                "load128 contiguous 8-bank mask class."
            ),
        ),
        CoverPointDef(
            "mask_offset_cross",
            {
                "kind0_offset0": Bin.values(0),
                "kind0_offset1": Bin.values(1),
                "kind0_offset2": Bin.values(2),
                "kind0_offset3": Bin.values(3),
                "kind1_offset0": Bin.values(4),
                "kind1_offset1": Bin.values(5),
                "kind1_offset2": Bin.values(6),
                "kind1_offset3": Bin.values(7),
                "kind2_offset0": Bin.values(8),
                "kind2_offset1": Bin.values(9),
                "kind2_offset2": Bin.values(10),
                "kind2_offset3": Bin.values(11),
                "kind3_offset0": Bin.values(12),
                "kind3_offset1": Bin.values(13),
                "kind3_offset2": Bin.values(14),
                "kind3_offset3": Bin.values(15),
            },
            description=(
                "C-MASK / LP-REQ-007: explicit cross of mask pair-OR kind "
                "(0..3) with vaddr[5:4] shift class (0..3), encoded as "
                "mask_kind * 4 + addr_offset_class."
            ),
        ),
        CoverPointDef(
            "lqidx_flag",
            {
                "lqidx_flag_zero": Bin.values(0),
                "lqidx_flag_one": Bin.values(1),
            },
            description=(
                "C-MASK / LP-REQ-007: lqIdx_flag passthrough to "
                "banked_data_read.lqIdx_flag."
            ),
        ),
    ),
)


MISS_GROUP = CoverGroupDef(
    "miss",
    (
        CoverPointDef(
            "miss_req_valid",
            {
                "miss_req_invalid": Bin.values(0),
                "miss_req_valid": Bin.values(1),
            },
            description=(
                "C-MISS / LP-REQ-004: S2 io_miss_req_valid observation for "
                "normal miss and no-miss request windows."
            ),
        ),
        CoverPointDef(
            "miss_req_ready",
            {
                "miss_ready_low": Bin.values(0),
                "miss_ready_high": Bin.values(1),
            },
            description=(
                "C-MISS / LP-REQ-004: io_miss_req_ready 0/1 boundary at the "
                "S2 miss request window."
            ),
        ),
        CoverPointDef(
            "mshr_full",
            {
                "mshr_not_full": Bin.values(0),
                "mshr_full": Bin.values(1),
            },
            description=(
                "C-MISS / LP-REQ-004: io_mshr_full=0/1 control; must suppress "
                "only speculative query, not ordinary miss_req.valid."
            ),
        ),
        CoverPointDef(
            "wbq_block",
            {
                "wbq_not_blocked": Bin.values(0),
                "wbq_blocked": Bin.values(1),
            },
            description=(
                "C-MISS / LP-REQ-004: io_wbq_block_miss_req=0/1 control; must "
                "not suppress miss_req.valid but forces handled=0."
            ),
        ),
        CoverPointDef(
            "miss_resp_handled",
            {
                "miss_resp_handled_low": Bin.values(0),
                "miss_resp_handled_high": Bin.values(1),
            },
            description=(
                "C-MISS / LP-REQ-004: io_miss_resp_handled 0/1 input at the "
                "S2 aligned response window."
            ),
        ),
        CoverPointDef(
            "resp_handled",
            {
                "resp_handled_low": Bin.values(0),
                "resp_handled_high": Bin.values(1),
            },
            description=(
                "C-MISS / LP-REQ-004: io_lsu_resp_bits_handled observed value "
                "under ready/block/cancel combinations."
            ),
        ),
        CoverPointDef(
            "mq_nack",
            {
                "mq_nack_low": Bin.values(0),
                "mq_nack_high": Bin.values(1),
            },
            description=(
                "C-MISS / LP-REQ-004: io_lsu_s2_mq_nack observed value for "
                "ready=0, wbq block, cancel and occupy-fail conditions."
            ),
        ),
        CoverPointDef(
            "miss_control_cross",
            {
                "ready0_block0_mshr0": Bin.values(0),
                "ready0_block0_mshr1": Bin.values(1),
                "ready0_block1_mshr0": Bin.values(2),
                "ready0_block1_mshr1": Bin.values(3),
                "ready1_block0_mshr0": Bin.values(4),
                "ready1_block0_mshr1": Bin.values(5),
                "ready1_block1_mshr0": Bin.values(6),
                "ready1_block1_mshr1": Bin.values(7),
            },
            description=(
                "C-MISS / LP-REQ-004: explicit cross of miss_req_ready, "
                "wbq_block and mshr_full control combinations at S2, encoded "
                "as ready * 4 + wbq_block * 2 + mshr_full."
            ),
        ),
        CoverPointDef(
            "miss_addr_aligned",
            {
                "miss_addr_64b_aligned": Bin.values(1),
            },
            description=(
                "C-ADDR / LP-REQ-002: S2 miss_req.addr[5:0] is 64B aligned "
                "in the valid miss_req window."
            ),
        ),
        CoverPointDef(
            "spec_query_valid",
            {
                "spec_query_invalid": Bin.values(0),
                "spec_query_valid": Bin.values(1),
            },
            description=(
                "C-SPEC / LP-REQ-008: S1 io_spec_query_req_valid observed "
                "value for candidate and non-candidate control cycles."
            ),
        ),
        CoverPointDef(
            "specmiss_input",
            {
                "specmiss_low": Bin.values(0),
                "specmiss_high": Bin.values(1),
            },
            description=(
                "C-SPEC / LP-REQ-008: io_specmiss candidate input 0/1 at S1."
            ),
        ),
        CoverPointDef(
            "grant_valid",
            {
                "grant_invalid": Bin.values(0),
                "grant_valid": Bin.values(1),
            },
            description=(
                "C-SPEC / LP-REQ-008: io_spec_query_grant_valid 0/1 aligned "
                "to the S2 request phase."
            ),
        ),
        CoverPointDef(
            "isSpecMiss",
            {
                "is_spec_miss_low": Bin.values(0),
                "is_spec_miss_high": Bin.values(1),
            },
            description=(
                "C-SPEC / LP-REQ-008: io_miss_req_bits_isSpecMiss observed "
                "value under grant/no-grant and query/no-query controls."
            ),
        ),
        CoverPointDef(
            "spec_control_cross",
            {
                "no_spec_no_query": Bin.values(0),
                "spec_query_emitted": Bin.values(1),
                "spec_suppressed_mshr_full": Bin.values(2),
                "spec_suppressed_s1_kill": Bin.values(3),
                "spec_granted": Bin.values(4),
                "spec_query_without_grant": Bin.values(5),
            },
            description=(
                "C-SPEC / LP-REQ-008: explicit cross of specmiss, mshr_full, "
                "s1_kill, query and grant classes; grow encoding and "
                "non-spec grant_bits default remain OBS-011 gaps."
            ),
        ),
    ),
)


CONFLICT_GROUP = CoverGroupDef(
    "conflict",
    (
        CoverPointDef(
            "bank_conflict_slow",
            {
                "bank_conflict_slow_low": Bin.values(0),
                "bank_conflict_slow_high": Bin.values(1),
            },
            description=(
                "C-CONFLICT / LP-REQ-006: io_bank_conflict_slow input 0/1 at "
                "the sampled conflict observation point."
            ),
        ),
        CoverPointDef(
            "rr_bank_conflict_slow",
            {
                "rr_conflict_slow_low": Bin.values(0),
                "rr_conflict_slow_high": Bin.values(1),
            },
            description=(
                "C-CONFLICT / LP-REQ-006: io_rr_bank_conflict_slow input 0/1 "
                "at the sampled conflict observation point."
            ),
        ),
        CoverPointDef(
            "s2_bank_conflict",
            {
                "s2_bank_conflict_low": Bin.values(0),
                "s2_bank_conflict_high": Bin.values(1),
            },
            description=(
                "C-CONFLICT / LP-REQ-006: io_lsu_s2_bank_conflict output 0/1 "
                "compared as same-cycle combinational passthrough."
            ),
        ),
        CoverPointDef(
            "s2_rr_bank_conflict",
            {
                "s2_rr_conflict_low": Bin.values(0),
                "s2_rr_conflict_high": Bin.values(1),
            },
            description=(
                "C-CONFLICT / LP-REQ-006: io_lsu_s2_rr_bank_conflict output "
                "0/1 compared as same-cycle combinational passthrough."
            ),
        ),
        CoverPointDef(
            "conflict_input_combo",
            {
                "input_00": Bin.values(0),
                "input_01": Bin.values(1),
                "input_10": Bin.values(2),
                "input_11": Bin.values(3),
            },
            description=(
                "C-CONFLICT / LP-REQ-006: explicit cross of the two conflict "
                "inputs (bank*2 + rr) in the S2 valid request window."
            ),
        ),
        CoverPointDef(
            "conflict_output_combo",
            {
                "output_00": Bin.values(0),
                "output_01": Bin.values(1),
                "output_10": Bin.values(2),
                "output_11": Bin.values(3),
            },
            description=(
                "C-CONFLICT / LP-REQ-006: explicit cross of the two conflict "
                "outputs (s2_bank*2 + s2_rr) in the S2 valid request window."
            ),
        ),
        CoverPointDef(
            "conflict_cycle_kind",
            {
                "idle_no_s2_request": Bin.values(0),
                "s2_valid_window": Bin.values(1),
            },
            description=(
                "C-CONFLICT / LP-REQ-006: observation window class; idle "
                "passthrough is recorded per OBS-012 without asserting a "
                "default-zero contract."
            ),
        ),
    ),
)


DEFERRED_OBSERVATION_GROUP = _define_aux_group(
    "observation",
    (
        CoverPointDef(
            "s2_kill_input",
            {
                "s2_kill_low": Bin.values(0),
                "s2_kill_high": Bin.values(1),
            },
            description=(
                "C-S2KILL / LP-REQ-010 (open/deferred): observe "
                "io_lsu_s2_kill=0/1 at the S2 window; no pass/fail expected "
                "until the cancel contract is confirmed."
            ),
        ),
        CoverPointDef(
            "reset_active",
            {
                "reset_released": Bin.values(0),
                "reset_asserted": Bin.values(1),
            },
            description=(
                "C-RESET / LP-REQ-009 (open/deferred): observe reset asserted "
                "versus released; reset defaults and in-flight cancellation "
                "remain open until the reset contract is confirmed."
            ),
        ),
    ),
)


SELFTEST_AUX_GROUP = _define_aux_group(
    "selftest",
    (
        CoverPointDef(
            "req_valid",
            {
                "req_valid_low": Bin.values(0),
                "req_valid_high": Bin.values(1),
            },
            description=(
                "Auxiliary coverage selftest only (capture=False): exported "
                "io_lsu_req_valid pin sampling check."
            ),
        ),
        CoverPointDef(
            "tag_read_ready",
            {
                "tag_read_ready_low": Bin.values(0),
                "tag_read_ready_high": Bin.values(1),
            },
            description=(
                "Auxiliary coverage selftest only (capture=False): exported "
                "io_tag_read_ready pin sampling check."
            ),
        ),
    ),
)


TRANSACTION_FIELDS = (
    "accept_ready",
    "request_gap",
    "addr_offset_class",
    "set_index_boundary",
    "load128",
    "way_hit",
    "coh_state_valid",
    "resp_miss",
    "data_pattern",
    "s1_kill",
    "instrtype_prefetch",
    "bank_read_valid",
    "mask_kind",
    "mask_offset_cross",
    "lqidx_flag",
)

MISS_FIELDS = (
    "miss_req_valid",
    "miss_req_ready",
    "mshr_full",
    "wbq_block",
    "miss_resp_handled",
    "resp_handled",
    "mq_nack",
    "miss_control_cross",
    "miss_addr_aligned",
    "spec_query_valid",
    "specmiss_input",
    "grant_valid",
    "isSpecMiss",
    "spec_control_cross",
)

CONFLICT_FIELDS = (
    "bank_conflict_slow",
    "rr_bank_conflict_slow",
    "s2_bank_conflict",
    "s2_rr_bank_conflict",
    "conflict_input_combo",
    "conflict_output_combo",
    "conflict_cycle_kind",
)

DEFERRED_FIELDS = (
    "s2_kill_input",
    "reset_active",
)


def _instantiate(definition, name, *, capture=True):
    """Instantiate a cover group, supporting capture on instantiate or attribute."""
    if capture:
        try:
            return definition.instantiate(name, capture=True)
        except TypeError:
            return definition.instantiate(name)
    try:
        return definition.instantiate(name, capture=False)
    except TypeError:
        group = definition.instantiate(name)
        try:
            group.capture = False
        except Exception:
            pass
        return group


def instantiate_transaction_group():
    """Return the formal load_pipe.transaction cover group instance."""
    return _instantiate(TRANSACTION_GROUP, GROUP_TRANSACTION, capture=True)


def instantiate_miss_group():
    """Return the formal load_pipe.miss cover group instance."""
    return _instantiate(MISS_GROUP, GROUP_MISS, capture=True)


def instantiate_conflict_group():
    """Return the formal load_pipe.conflict cover group instance."""
    return _instantiate(CONFLICT_GROUP, GROUP_CONFLICT, capture=True)


def instantiate_deferred_group():
    """Return the auxiliary capture=False deferred observation group."""
    return _instantiate(DEFERRED_OBSERVATION_GROUP, GROUP_DEFERRED, capture=False)


def _sample_group(group, fields):
    """Call the cover group's snapshot sample API."""
    sample = getattr(group, "sample")
    try:
        return sample(fields)
    except TypeError:
        return sample(**fields)


def sample_transaction(group, snapshot):
    """Sample load_pipe.transaction from a real transaction snapshot.

    The snapshot must be captured by the monitor/scoreboard in the single
    consumption path and contain every key in TRANSACTION_FIELDS. Derived
    values are computed from exported DUT pins and request identity, not from
    DUT internal registers or expected values.
    """
    return _sample_group(group, {name: snapshot[name] for name in TRANSACTION_FIELDS})


def sample_miss(group, snapshot):
    """Sample load_pipe.miss from a real S2 transaction snapshot."""
    return _sample_group(group, {name: snapshot[name] for name in MISS_FIELDS})


def sample_conflict(group, snapshot):
    """Sample load_pipe.conflict from a real S2/observation snapshot."""
    return _sample_group(group, {name: snapshot[name] for name in CONFLICT_FIELDS})


def sample_deferred(group, snapshot):
    """Sample auxiliary deferred observations; capture=False keeps them isolated."""
    return _sample_group(group, {name: snapshot[name] for name in DEFERRED_FIELDS})


def auxiliary_selftest_execution(backend, clock, dut):
    """Bind the auxiliary capture=False group to exported pins for selftest.

    This group is not part of the formal functional coverage JSON. It exists
    only to exercise direct-signal binding and report() in coverage selftests.
    """
    group = _instantiate(SELFTEST_AUX_GROUP, GROUP_SELFTEST, capture=False)
    group.bind(
        trigger=RisingEdge(clock),
        fields={
            "req_valid": dut.io_lsu_req_valid,
            "tag_read_ready": dut.io_tag_read_ready,
        },
        strategy="auto",
    )
    return Execution(backend, coverage=[group])


def assert_traceability():
    """Check the static checkpoint -> requirement -> cover point bookkeeping.

    This only verifies document/code ID consistency; it does not prove that
    sampling ran or that DUT behavior is correct.
    """
    expected_checkpoints = {
        "C-PIPE",
        "C-ADDR",
        "C-HIT",
        "C-MISS",
        "C-KILL",
        "C-S2KILL",
        "C-CONFLICT",
        "C-MASK",
        "C-SPEC",
        "C-RESET",
    }
    if set(CHECKPOINT_REQUIREMENTS) != expected_checkpoints:
        raise AssertionError("checkpoint requirement map is incomplete")
    if set(CHECKPOINT_COVERAGE_POINTS) != expected_checkpoints:
        raise AssertionError("checkpoint coverage point map is incomplete")
    for checkpoint, (group_name, points) in CHECKPOINT_COVERAGE_POINTS.items():
        if not group_name or not points:
            raise AssertionError(f"missing cover group/points for {checkpoint}")
        for point in points:
            if not point:
                raise AssertionError(f"empty cover point for {checkpoint}")
    return True
