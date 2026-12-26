"""ForwardModule functional coverage model, bins, and sampling interfaces.

This module implements the Toffee declarative coverage model for the
ForwardModule Toffee UT project. It is built from the design requirements and
checkpoints in ut_project/docs/spec/design/ForwardModule.md and the scenario
matrix in ut_project/docs/spec/verification/ForwardModule.md.

Scope and status (stage 7 only):
- This file defines coverage groups, cover points, bins, and the sampling
  interface that the future transaction environment and monitor will use.
- No testbench environment, monitor, oracle, or test has been implemented in
  this stage, so none of the sampling paths below has been executed on the
  real native DUT yet. Definitions and bin names are NOT evidence of a passing
  comparison or a hit. Real execution, per-bin reachability, and same-run
  checker evidence are verified in later environment/test stages.
- Every direct-signal group is bound through bind(trigger=..., fields=...) and
  returned to Execution(coverage=[...]) by build_direct_execution().
- Every derived/transaction group exposes an explicit sample_*() method on
  CoverageRecorder that the monitor must call on the same consumption path as
  the independent comparison, using the already-captured immutable snapshot.
- The auxiliary open/deferred tracker OPEN_AUX is declared with capture=False
  and is NOT functional coverage credit for FWD-INIT-OPEN, FWD-ENCODING-OPEN,
  or FWD-SCOPE-OPEN.

Behavior-family traceability (all 13 behavior groups, 26 requirements,
25 active scenarios, 3 deferred/out-of-domain scenarios, 26 checkpoints):

  G-PIPE      FWD-PIPE-ORDER, FWD-KILL
              S-PIPE-ORDER, S-KILL
              C-PIPE-ORDER, C-KILL
  G-AGE       FWD-AGE-DOMAIN, FWD-AGE-WRAP
              S-AGE-DOMAIN, S-AGE-OUT-OF-RANGE, S-AGE-WRAP
              C-AGE-DOMAIN, C-AGE-WRAP
  G-SELECT    FWD-SELECT-YOUNGEST, FWD-SELECT-NODATA, FWD-SELECT-MULTI
              S-SELECT-YOUNGEST, S-SELECT-NODATA, S-SELECT-MULTI
              C-SELECT-YOUNGEST, C-SELECT-NODATA, C-SELECT-MULTI
  G-BYTE      FWD-BYTE-RANGE, FWD-BYTE-ROTATE, FWD-SIZE-DOMAIN
              S-BYTE-RANGE, S-BYTE-ROTATE, S-SIZE-DOMAIN
              C-BYTE-RANGE, C-BYTE-ROTATE, C-SIZE-DOMAIN
  G-CROSS     FWD-CROSS-16B, FWD-CROSS-PAGE
              S-CROSS-16B, S-CROSS-PAGE
              C-CROSS-16B, C-CROSS-PAGE
  G-VAPA      FWD-VAPA-CONSISTENCY, FWD-VAPA-ALIAS-SAFETY
              S-VAPA-CONSISTENCY, S-VAPA-ALIAS-SAFETY
              C-VAPA-CONSISTENCY, C-VAPA-ALIAS-SAFETY
  G-WAIT      FWD-WAIT-STRICT, FWD-WAIT-PRECISE, FWD-WAIT-IDENTITY
              S-WAIT-STRICT, S-WAIT-PRECISE, S-WAIT-IDENTITY-ADDR,
              S-WAIT-IDENTITY-DATA
              C-WAIT-STRICT, C-WAIT-PRECISE, C-WAIT-IDENTITY
  G-CBO       FWD-CBO-ZERO, FWD-CBO-OTHER
              S-CBO-ZERO, S-CBO-OTHER
              C-CBO-ZERO, C-CBO-OTHER
              (encoding-dependent; inferred/gap until MemCommon.scala confirms)
  G-UQ        FWD-UQ
              S-UQ
              C-UQ
  G-LIVE      FWD-LIVE-S2
              S-LIVE-S2
              C-LIVE-S2
  G-IDLE      FWD-IDLE
              S-IDLE
              C-IDLE
  G-CONCURRENT FWD-CONCURRENT
              S-CONCURRENT
              C-CONCURRENT
  G-OPEN      FWD-INIT-OPEN, FWD-ENCODING-OPEN, FWD-SCOPE-OPEN
              S-INIT-OPEN, S-ENCODING-OPEN, S-SCOPE-OPEN
              C-INIT-OPEN, C-ENCODING-OPEN, C-SCOPE-OPEN
              (auxiliary capture=False tracker only; no functional credit)

Observation objects are limited to public ports:
- Inputs: io_query_<lane>_s0Req_* (valid, vaddr, sqIdx, size, loadWaitBit,
  loadWaitStrict, waitSqIdx), io_query_<lane>_s1Req_paddr, s1Kill,
  io_dataEntriesIn_<slot>_*, io_ctrlEntriesIn_<slot>_*, io_unalignEntriesIn_*,
  io_unalignValidIn_*, io_ctrlInfo_deqPtr_*, io_ctrlInfo_physicalQueueUpper_*.
- Outputs (sampled only on the contract phase): per lane s2Resp.valid,
  forwardMask, forwardData, forwardInvalid, matchInvalid, addrInvalid.valid
  and bits{first_flag, second_flag, value}, dataInvalid.valid and
  bits{first_flag, second_flag, value}. Payload is compared/sampled only when
  s2Resp.valid=1; dataInvalid.bits only when dataInvalid.valid=1.
- No unexported internal field (selectOH, ageMask, overlap, vaddrForward) is
  used as a coverage observation or as an expectation source.

Functional coverage goal: 100 percent of the declared bins for every formal
group (default Toffee goal). No bin is removed, ignored, or assigned a lowered
goal to obtain a green result.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution, RisingEdge


DEFAULT_GOAL_PERCENT = 100

# Coverage policy checked against guide_doc/ut_coverage.md for this stage:
# - Every formal group/point targets DEFAULT_GOAL_PERCENT (100) using Toffee's
#   default hit threshold; no goal is lowered and no bin is deleted or ignored.
# - No weight or ignore overrides are used, so every declared bin is required.
# - The only composite cross-like point is rotation_cell: the directed 16 load
#   byte offsets x {1,2,4,8,16} byte lengths grid (80 legal cells); all other
#   combinations are represented by dedicated categorical points per family.
# - OPEN_AUX is capture=False (auxiliary tracker, no functional credit);
#   CBO bins remain encoding-dependent/inferred under FWD-ENCODING-OPEN and
#   must not be reported as independent PASS until MemCommon.scala is provided.
# - Future comparator/assertion locations are in the environment/checker/tests
#   to be implemented in later stages (ut_project/env, checker.py, tests);
#   they are not present or executed in stage 7.
COVERAGE_POLICY = {
    "formal_goal_percent": DEFAULT_GOAL_PERCENT,
    "auxiliary_capture": False,
    "weight_overrides": {},
    "ignore_bins": (),
    "cross_scope": "rotation_cell = 16 load offsets x 5 lengths (80 cells)",
    "comparison_location_status": "pending later env/checker/tests stages; not executed",
}

# ---------------------------------------------------------------------------
# Stable numeric encoding used by the transaction sample interface.
# Bins use integers so the coverage model does not depend on string hashing.
# ---------------------------------------------------------------------------

# G-PIPE outcomes
PIPE_OUT_FORWARD = 0
PIPE_OUT_FORWARD_INVALID_REPLAY = 1
PIPE_OUT_MATCH_INVALID_REPLAY = 2
PIPE_OUT_ADDR_INVALID_WAIT = 3
PIPE_OUT_DATA_INVALID_UNKNOWN = 4

# G-PIPE kill results
KILL_KEPT_RESPONSE = 0
KILL_SUPPRESSED_NO_RESPONSE = 1
KILL_NEXT_UID_CLEAN = 0

# G-AGE
AGE_IN_WINDOW = 0
AGE_OUT_OF_WINDOW = 1
AGE_RETIRED_BEFORE_DEQ = 2
AGE_YOUNGER_THAN_LOAD = 3

WRAP_NONE = 0
WRAP_TWO_SEGMENTS = 1
WRAP_MULTI_FLAG = 2
WRAP_FULL_POOL_128_ENDPOINT = 3

LOAD_WITHIN_UPPER = 0
LOAD_BEYOND_UPPER = 1

ADDR_VALID0_EXCLUDED = 0
ADDR_VALID1_CONSIDERED = 1

# G-SELECT
CANDIDATE_NONE = 0
CANDIDATE_SINGLE = 1
CANDIDATE_MULTI = 2

SELECT_SINGLE_CANDIDATE = 0
SELECT_YOUNGEST_MULTI = 1
SELECT_NO_CANDIDATE = 2

YOUNGEST_READY = 0
YOUNGEST_NOT_READY_NO_FALLBACK = 1

COVERAGE_SINGLE_FULL = 0
COVERAGE_MULTI_FULL = 1
COVERAGE_MULTI_PARTIAL = 2

# G-BYTE range relations and cross-16B
RANGE_ALIGNED_SAME_16B = 0
RANGE_UNALIGNED_OVERLAP = 1
RANGE_CROSS_16B_STORE = 2
RANGE_SHORTENED_NO_TAIL = 3
RANGE_NO_OVERLAP = 4

LOAD_NO_CROSS_16B = 0
LOAD_CROSSES_16B = 1

ROTATION_LENGTHS = (1, 2, 4, 8, 16)

# G-CROSS
CROSS16_SAME_16B = 0
CROSS16_NEXT_16B_HIT = 1
CROSS16_SHORTENED_NO_CROSS = 2
CROSS16_PAGE_TAG_MISMATCH = 3

PAGE_SAME_PAGE = 0
PAGE_DIFFERENT_PAGE = 1

CROSS_PAGE_OLDER_VALID_MATCH = 0
CROSS_PAGE_INVALID_PAGE = 1
CROSS_PAGE_YOUNGER_PAGE = 2
CROSS_PAGE_WRONG_SQ = 3
CROSS_PAGE_ADDR_MISMATCH = 4

# G-VAPA
VAPA_CONSISTENT = 0
VAPA_SAME_VA_DIFF_PA = 1
VAPA_ALIAS_SAME_PA = 2
VAPA_SET_MISMATCH = 3

SAFE_FORWARD_FALSE = 0
SAFE_FORWARD_TRUE = 1

ALIAS_BLOCKED_MATCH_INVALID = 0
ALIAS_BLOCKED_FORWARD_INVALID = 1
ALIAS_BLOCKED_WAIT = 2
ALIAS_NON_ALIAS_NO_FLAG = 3

LIVE_PA_STABLE = 0
LIVE_PA_UPDATED_BEFORE_S2 = 1
LIVE_PA_UPDATED_DURING_S2 = 2

# G-WAIT
WAIT_STRICT = 0
WAIT_PRECISE_MDP = 1
WAIT_LOAD_WAIT_BIT0 = 2
WAIT_STRICT_SHADOWS_PRECISE = 3

PRECISE_RETIRED = 0
PRECISE_IN_WINDOW_ADDR_VALID0 = 1
PRECISE_IN_WINDOW_ADDR_VALID1 = 2
PRECISE_OUT_OF_WINDOW = 3

IDENTITY_STRICT_LOAD_MINUS_ONE = 0
IDENTITY_PRECISE_WAIT_SQIDX = 1
IDENTITY_DATA_SELECTED_SLOT = 2

IDENTITY_REGION_LOW_SEGMENT = 0
IDENTITY_REGION_HIGH_SEGMENT = 1
IDENTITY_REGION_CROSS_FLAG = 2
IDENTITY_REGION_OUTSIDE_PHYSICAL_WINDOW = 3

DATA_INVALID_FLAG_UPPER = 0
DATA_INVALID_FLAG_DEQ_OPERATION = 1

# G-CBO
CBO_ZERO_FORWARD = 0
CBO_OTHER_FORWARD_INVALID = 1
CBO_NORMAL_STORE = 2

CBO_SAME_16B_OFFSET = 0
CBO_DIFFERENT_16B_SAME_CACHELINE = 1

# G-LIVE
LIVE_FIELD_PADDR = 0
LIVE_FIELD_CROSS16BYTE = 1
LIVE_FIELD_ISCBO = 2
LIVE_FIELD_DEQPTR = 3
LIVE_FIELD_PHYSICAL_QUEUE_UPPER = 4
LIVE_FIELD_ADDRVALID = 5
LIVE_FIELD_NONE = 6

LIVE_PHASE_S1_TO_S2_EDGE = 0
LIVE_PHASE_DURING_S2_VALID = 1
LIVE_PHASE_NONE = 2

SNAPSHOT_DATA_HOLD = 0
SNAPSHOT_MASK_HOLD = 1
SNAPSHOT_BOTH_HOLD = 2

LIVE_OUTCOME_NO_CHANGE = 0
LIVE_OUTCOME_FORWARD_INVALID = 1
LIVE_OUTCOME_MATCH_INVALID = 2
LIVE_OUTCOME_ADDR_INVALID = 3
LIVE_OUTCOME_DATA_UNKNOWN = 4

# G-IDLE
IDLE_INVALID_S0_NO_OBLIGATION = 0
IDLE_DRAIN_AFTER_VALID = 1
IDLE_OLD_UQ_PAYLOAD_DISABLED = 2
IDLE_VALID_QUERY_AFTER_GAP = 3

# G-CONCURRENT
CONC_SINGLE_LANE = 0
CONC_TWO_LANES = 1
CONC_THREE_LANES_SAME_CYCLE = 2
CONC_BACK_TO_BACK_SAME_LANE = 3

SEED_DIRECTED = 0
SEED_CONSTRAINED_RANDOM_FIXED = 1

# G-OPEN auxiliary (capture=False, not functional credit)
OPEN_INIT_CONDITION = 0
OPEN_ENCODING_CONDITION = 1
OPEN_SCOPE_CONDITION = 2

UQ_VALID0 = 0
UQ_VALID1 = 1
UQ_OLDER_THAN_LOAD = 0
UQ_YOUNGER_THAN_LOAD = 1
UQ_ADDR_MISMATCH = 0
UQ_ADDR_MATCH_PADDR_47_4 = 1


def rotation_cell_value(offset, length):
    """Return the stable composite value for a 16-byte-offset x length cell."""
    if offset not in range(16):
        raise ValueError("load byte offset must be in 0..15")
    if length not in ROTATION_LENGTHS:
        raise ValueError("load length must be one of 1, 2, 4, 8, 16")
    return int(offset) * 100 + int(length)


_ROTATION_CELL_BINS = {
    "off{}_len{}".format(offset, length): Bin.values(offset * 100 + length)
    for offset in range(16)
    for length in ROTATION_LENGTHS
}


# ---------------------------------------------------------------------------
# Direct-signal coverage groups (NATIVE bind via RisingEdge(clock), fields=...)
# Observed objects are public valid/control pins only; payload flags are
# sampled on s2Resp.valid=1 through the transaction groups.
# ---------------------------------------------------------------------------

PIPE_DIRECT = CoverGroupDef("forward.pipe.direct", (
    CoverPointDef(
        "s0_valid",
        {"s0_inactive": Bin.values(0), "s0_request": Bin.values(1)},
        description=(
            "G-PIPE | C-PIPE-ORDER | C-IDLE | FWD-PIPE-ORDER | FWD-IDLE | "
            "S-PIPE-ORDER | S-IDLE | obs: io_query_<lane>_s0Req_valid | "
            "phase: every RisingEdge(clock); legal producer submits a query "
            "for one cycle in S0"
        ),
    ),
    CoverPointDef(
        "s1_kill",
        {"s1_keep": Bin.values(0), "s1_kill": Bin.values(1)},
        description=(
            "G-PIPE | C-KILL | FWD-KILL | S-KILL | obs: "
            "io_query_<lane>_s1Kill | phase: RisingEdge(clock) on S1 cycle of "
            "the previous S0 query; kill=1 cancels that UID"
        ),
    ),
    CoverPointDef(
        "s2_valid",
        {"s2_silent": Bin.values(0), "s2_response": Bin.values(1)},
        description=(
            "G-PIPE | C-PIPE-ORDER | C-IDLE | C-CONCURRENT | FWD-PIPE-ORDER | "
            "FWD-IDLE | FWD-CONCURRENT | S-PIPE-ORDER | S-IDLE | "
            "S-CONCURRENT | obs: io_query_<lane>_s2Resp_valid | phase: "
            "RisingEdge(clock); valid=1 identifies the response cycle whose "
            "payload is compared and sampled by transaction coverage"
        ),
    ),
))

IDLE_DIRECT = CoverGroupDef("forward.idle.direct", (
    CoverPointDef(
        "s0_valid",
        {"s0_inactive": Bin.values(0), "s0_request": Bin.values(1)},
        description=(
            "G-IDLE | C-IDLE | FWD-IDLE | S-IDLE | obs: "
            "io_query_<lane>_s0Req_valid | phase: RisingEdge(clock); "
            "valid=0 creates no response obligation"
        ),
    ),
    CoverPointDef(
        "s2_valid",
        {"s2_silent": Bin.values(0), "s2_response": Bin.values(1)},
        description=(
            "G-IDLE | C-IDLE | FWD-IDLE | S-IDLE | obs: "
            "io_query_<lane>_s2Resp_valid | phase: RisingEdge(clock); "
            "s2Resp.valid=0 payload is not compared or sampled"
        ),
    ),
    CoverPointDef(
        "uq_valid_0",
        {"uq0_disabled": Bin.values(0), "uq0_enabled": Bin.values(1)},
        description=(
            "G-IDLE | C-IDLE | FWD-IDLE | FWD-UQ | S-IDLE | obs: "
            "io_unalignValidIn_0 | phase: RisingEdge(clock); valid=0 means "
            "old UQ item 0 payload must not affect replay"
        ),
    ),
    CoverPointDef(
        "uq_valid_1",
        {"uq1_disabled": Bin.values(0), "uq1_enabled": Bin.values(1)},
        description=(
            "G-IDLE | C-IDLE | FWD-IDLE | FWD-UQ | S-IDLE | obs: "
            "io_unalignValidIn_1 | phase: RisingEdge(clock); valid=0 means "
            "old UQ item 1 payload must not affect replay"
        ),
    ),
))


# ---------------------------------------------------------------------------
# Transaction/result-domain coverage groups (Monitor snapshot sample())
# ---------------------------------------------------------------------------

PIPE_TXN = CoverGroupDef("forward.pipe.txn", (
    CoverPointDef(
        "pipe_outcome",
        {
            "normal_forward": Bin.values(PIPE_OUT_FORWARD),
            "forward_invalid_replay": Bin.values(PIPE_OUT_FORWARD_INVALID_REPLAY),
            "match_invalid_replay": Bin.values(PIPE_OUT_MATCH_INVALID_REPLAY),
            "addr_invalid_wait": Bin.values(PIPE_OUT_ADDR_INVALID_WAIT),
            "data_invalid_unknown": Bin.values(PIPE_OUT_DATA_INVALID_UNKNOWN),
        },
        description=(
            "G-PIPE | C-PIPE-ORDER | FWD-PIPE-ORDER | S-PIPE-ORDER | obs: "
            "s2Resp.valid=1 snapshot (forwardInvalid, matchInvalid, "
            "addrInvalid.valid, dataInvalid.valid) | sample: "
            "CoverageRecorder.sample_pipe() on response consumption path | "
            "legal stimulus: LoadQueue query producer s0Req_valid=1 one cycle"
        ),
    ),
    CoverPointDef(
        "response_latency_cycles",
        {"s0_plus_2": Bin.values(2)},
        description=(
            "G-PIPE | C-PIPE-ORDER | FWD-PIPE-ORDER | S-PIPE-ORDER | obs: "
            "cycle count from S0 valid edge to matching s2Resp.valid=1 edge "
            "(two rising edges) | sample: sample_pipe() with the monitor's "
            "UID ledger | legal stimulus: single/back-to-back legal queries "
            "without s1Kill; first-response phase inferred, verified in run"
        ),
    ),
    CoverPointDef(
        "lane_id",
        {"lane0": Bin.values(0), "lane1": Bin.values(1), "lane2": Bin.values(2)},
        description=(
            "G-PIPE | C-PIPE-ORDER | C-CONCURRENT | FWD-PIPE-ORDER | "
            "FWD-CONCURRENT | S-PIPE-ORDER | S-CONCURRENT | obs: lane index "
            "0..2 of the valid response | sample: sample_pipe() per lane"
        ),
    ),
))

KILL_TXN = CoverGroupDef("forward.kill.txn", (
    CoverPointDef(
        "kill_result",
        {
            "kept_response": Bin.values(KILL_KEPT_RESPONSE),
            "suppressed_no_response": Bin.values(KILL_SUPPRESSED_NO_RESPONSE),
        },
        description=(
            "G-PIPE | C-KILL | FWD-KILL | S-KILL | obs: s2Resp.valid of the "
            "killed UID on the next rising edge after s1Kill=1 | sample: "
            "sample_kill() from monitor UID ledger | legal stimulus: clean "
            "s0Req_valid=1 followed by same-lane s1Kill=1 in S1"
        ),
    ),
    CoverPointDef(
        "next_uid_clean",
        {"next_uid_clean": Bin.values(KILL_NEXT_UID_CLEAN)},
        description=(
            "G-PIPE | C-KILL | FWD-KILL | S-KILL | obs: successor UID and "
            "other-lane responses settle without killed-UID leakage | "
            "sample: sample_kill() from monitor UID ledger"
        ),
    ),
))

AGE_TXN = CoverGroupDef("forward.age.txn", (
    CoverPointDef(
        "age_region",
        {
            "in_physical_window": Bin.values(AGE_IN_WINDOW),
            "out_of_physical_window": Bin.values(AGE_OUT_OF_WINDOW),
            "retired_before_deq": Bin.values(AGE_RETIRED_BEFORE_DEQ),
            "younger_than_load": Bin.values(AGE_YOUNGER_THAN_LOAD),
        },
        description=(
            "G-AGE | C-AGE-DOMAIN | FWD-AGE-DOMAIN | S-AGE-DOMAIN | "
            "S-AGE-OUT-OF-RANGE | obs: candidate/store SqPtr vs public "
            "io_ctrlInfo_deqPtr_* and physicalQueueUpper_* on s2Resp.valid=1 | "
            "sample: sample_age() from monitor snapshot; oracle compares "
            "full SqPtr age, not slot value"
        ),
    ),
    CoverPointDef(
        "wrap_phase",
        {
            "no_wrap": Bin.values(WRAP_NONE),
            "two_segment_wrap": Bin.values(WRAP_TWO_SEGMENTS),
            "multi_flag_wrap": Bin.values(WRAP_MULTI_FLAG),
            "full_pool_128_endpoint": Bin.values(WRAP_FULL_POOL_128_ENDPOINT),
        },
        description=(
            "G-AGE | C-AGE-WRAP | FWD-AGE-WRAP | S-AGE-WRAP | obs: "
            "first_flag/second_flag/value rollover across public boundaries "
            "on s2Resp.valid=1 | sample: sample_age(); 128 endpoint semantics "
            "remain inferred until first real-run verification"
        ),
    ),
    CoverPointDef(
        "load_out_of_range",
        {
            "within_upper": Bin.values(LOAD_WITHIN_UPPER),
            "beyond_upper": Bin.values(LOAD_BEYOND_UPPER),
        },
        description=(
            "G-AGE | C-AGE-DOMAIN | FWD-AGE-DOMAIN | S-AGE-DOMAIN | "
            "S-AGE-OUT-OF-RANGE | FWD-WAIT-STRICT | obs: S0 load sqIdx vs "
            "public physicalQueueUpper sample | sample: sample_age()"
        ),
    ),
    CoverPointDef(
        "addr_valid_filter",
        {
            "addr_valid0_excluded": Bin.values(ADDR_VALID0_EXCLUDED),
            "addr_valid1_considered": Bin.values(ADDR_VALID1_CONSIDERED),
        },
        description=(
            "G-AGE | C-AGE-DOMAIN | FWD-AGE-DOMAIN | S-AGE-DOMAIN | obs: "
            "io_ctrlEntriesIn_<slot>_addrValid effect on candidate domain on "
            "s2Resp.valid=1 | sample: sample_age()"
        ),
    ),
))

SELECT_TXN = CoverGroupDef("forward.select.txn", (
    CoverPointDef(
        "candidate_count",
        {
            "none": Bin.values(CANDIDATE_NONE),
            "single": Bin.values(CANDIDATE_SINGLE),
            "multi": Bin.values(CANDIDATE_MULTI),
        },
        description=(
            "G-SELECT | C-SELECT-YOUNGEST | C-SELECT-NODATA | C-SELECT-MULTI | "
            "FWD-SELECT-YOUNGEST | FWD-SELECT-NODATA | FWD-SELECT-MULTI | "
            "S-SELECT-YOUNGEST | S-SELECT-NODATA | S-SELECT-MULTI | obs: "
            "number of matching older addrValid stores in the candidate domain "
            "on s2Resp.valid=1 | sample: sample_select()"
        ),
    ),
    CoverPointDef(
        "selection_kind",
        {
            "single_candidate": Bin.values(SELECT_SINGLE_CANDIDATE),
            "youngest_multi": Bin.values(SELECT_YOUNGEST_MULTI),
            "no_candidate": Bin.values(SELECT_NO_CANDIDATE),
        },
        description=(
            "G-SELECT | C-SELECT-YOUNGEST | FWD-SELECT-YOUNGEST | "
            "S-SELECT-YOUNGEST | obs: which candidate matched the selected "
            "output/identity on s2Resp.valid=1 | sample: sample_select(); "
            "independent oracle sorts by full SqPtr age"
        ),
    ),
    CoverPointDef(
        "youngest_ready",
        {
            "data_valid_ready": Bin.values(YOUNGEST_READY),
            "not_ready_no_fallback": Bin.values(YOUNGEST_NOT_READY_NO_FALLBACK),
        },
        description=(
            "G-SELECT | C-SELECT-YOUNGEST | C-SELECT-NODATA | "
            "FWD-SELECT-YOUNGEST | FWD-SELECT-NODATA | S-SELECT-YOUNGEST | "
            "S-SELECT-NODATA | obs: dataValid of the youngest selected store "
            "and dataInvalid.valid on s2Resp.valid=1 | sample: sample_select()"
        ),
    ),
    CoverPointDef(
        "multi_coverage",
        {
            "single_full": Bin.values(COVERAGE_SINGLE_FULL),
            "multi_full": Bin.values(COVERAGE_MULTI_FULL),
            "multi_partial": Bin.values(COVERAGE_MULTI_PARTIAL),
        },
        description=(
            "G-SELECT | C-SELECT-MULTI | FWD-SELECT-MULTI | S-SELECT-MULTI | "
            "obs: selected store byteStart/byteEnd vs load byte range on "
            "s2Resp.valid=1 and forwardInvalid/matchInvalid | sample: "
            "sample_select()"
        ),
    ),
    CoverPointDef(
        "data_invalid_valid",
        {"valid0": Bin.values(0), "valid1": Bin.values(1)},
        description=(
            "G-SELECT | C-SELECT-NODATA | FWD-SELECT-NODATA | "
            "S-SELECT-NODATA | obs: s2Resp.dataInvalid.valid on s2Resp.valid=1 "
            "| sample: sample_select(); bits compared only when valid=1"
        ),
    ),
))

BYTE_RANGE_TXN = CoverGroupDef("forward.byte_range.txn", (
    CoverPointDef(
        "size_domain",
        {
            "size_0": Bin.values(0),
            "size_1": Bin.values(1),
            "size_2": Bin.values(2),
            "size_3": Bin.values(3),
            "size_4": Bin.values(4),
            "size_5": Bin.values(5),
            "size_6": Bin.values(6),
            "size_7": Bin.values(7),
        },
        description=(
            "G-BYTE | C-SIZE-DOMAIN | FWD-SIZE-DOMAIN | S-SIZE-DOMAIN | obs: "
            "io_query_<lane>_s0Req_size and store size on s2Resp.valid=1 | "
            "sample: sample_byte_range(); size 4..7 stay inferred/gap under "
            "FWD-ENCODING-OPEN, not claimed as independent PASS"
        ),
    ),
    CoverPointDef(
        "range_relation",
        {
            "aligned_same_16b": Bin.values(RANGE_ALIGNED_SAME_16B),
            "unaligned_overlap": Bin.values(RANGE_UNALIGNED_OVERLAP),
            "cross_16b_store": Bin.values(RANGE_CROSS_16B_STORE),
            "shortened_no_tail": Bin.values(RANGE_SHORTENED_NO_TAIL),
            "no_overlap": Bin.values(RANGE_NO_OVERLAP),
        },
        description=(
            "G-BYTE | C-BYTE-RANGE | FWD-BYTE-RANGE | S-BYTE-RANGE | obs: "
            "store/load byteStart/byteEnd overlap relation and valid "
            "forwardMask/forwardData bytes on s2Resp.valid=1 | sample: "
            "sample_byte_range(); range uses 5-bit byte range not byteMask "
            "bitwise intersection"
        ),
    ),
    CoverPointDef(
        "load_crosses_16b",
        {
            "no_cross": Bin.values(LOAD_NO_CROSS_16B),
            "crosses_16b": Bin.values(LOAD_CROSSES_16B),
        },
        description=(
            "G-BYTE | C-BYTE-RANGE | C-CROSS-16B | FWD-BYTE-RANGE | "
            "FWD-CROSS-16B | S-BYTE-RANGE | S-CROSS-16B | obs: load byte "
            "range crossing the 16B boundary on s2Resp.valid=1 | sample: "
            "sample_byte_range()"
        ),
    ),
))

BYTE_ROTATE_TXN = CoverGroupDef("forward.byte_rotate.txn", (
    CoverPointDef(
        "load_offset",
        {"off{}".format(i): Bin.values(i) for i in range(16)},
        description=(
            "G-BYTE | C-BYTE-ROTATE | FWD-BYTE-ROTATE | S-BYTE-ROTATE | obs: "
            "load vaddr[3:0] byte offset 0..15 on s2Resp.valid=1 | sample: "
            "sample_byte_rotate() with the rotation helper"
        ),
    ),
    CoverPointDef(
        "length_bucket",
        {
            "len_1": Bin.values(1),
            "len_2": Bin.values(2),
            "len_4": Bin.values(4),
            "len_8": Bin.values(8),
            "len_16": Bin.values(16),
        },
        description=(
            "G-BYTE | C-BYTE-ROTATE | FWD-BYTE-ROTATE | S-BYTE-ROTATE | obs: "
            "load length 1/2/4/8/16 bytes on s2Resp.valid=1 | sample: "
            "sample_byte_rotate()"
        ),
    ),
    CoverPointDef(
        "rotation_cell",
        _ROTATION_CELL_BINS,
        description=(
            "G-BYTE | C-BYTE-ROTATE | FWD-BYTE-ROTATE | S-BYTE-ROTATE | obs: "
            "directed cross of 16 load byte offsets x {1,2,4,8,16} byte "
            "lengths on s2Resp.valid=1 | sample: sample_byte_rotate(); each "
            "bin has legal stimulus (load offset and matching aligned store) "
            "and byte-wise comparison against the independent rotation model"
        ),
    ),
))

CROSS16_TXN = CoverGroupDef("forward.cross16.txn", (
    CoverPointDef(
        "cross16_mode",
        {
            "same_16b_match": Bin.values(CROSS16_SAME_16B),
            "next_16b_hit": Bin.values(CROSS16_NEXT_16B_HIT),
            "shortened_no_cross": Bin.values(CROSS16_SHORTENED_NO_CROSS),
            "page_tag_mismatch": Bin.values(CROSS16_PAGE_TAG_MISMATCH),
        },
        description=(
            "G-CROSS | C-CROSS-16B | FWD-CROSS-16B | S-CROSS-16B | obs: "
            "cross16Byte, page tag and 16B offset relation with forwardMask, "
            "forwardData, matchInvalid on s2Resp.valid=1 | sample: "
            "sample_cross16()"
        ),
    ),
    CoverPointDef(
        "page_offset_relation",
        {
            "same_page": Bin.values(PAGE_SAME_PAGE),
            "different_page": Bin.values(PAGE_DIFFERENT_PAGE),
        },
        description=(
            "G-CROSS | C-CROSS-16B | FWD-CROSS-16B | S-CROSS-16B | obs: "
            "store/load 4KB page tag equality on s2Resp.valid=1 | sample: "
            "sample_cross16(); page tag mismatch must not carry across pages"
        ),
    ),
))

CROSS_PAGE_TXN = CoverGroupDef("forward.cross_page.txn", (
    CoverPointDef(
        "cross_page_relation",
        {
            "older_valid_match": Bin.values(CROSS_PAGE_OLDER_VALID_MATCH),
            "invalid_page": Bin.values(CROSS_PAGE_INVALID_PAGE),
            "younger_page": Bin.values(CROSS_PAGE_YOUNGER_PAGE),
            "wrong_sq": Bin.values(CROSS_PAGE_WRONG_SQ),
            "addr_mismatch": Bin.values(CROSS_PAGE_ADDR_MISMATCH),
        },
        description=(
            "G-CROSS | G-UQ | C-CROSS-PAGE | FWD-CROSS-PAGE | FWD-UQ | "
            "S-CROSS-PAGE | obs: io_unalignValidIn/io_unalignEntriesIn sqIdx "
            "and paddr[47:4] vs lane S1 paddr and forwardInvalid on "
            "s2Resp.valid=1 | sample: sample_cross_page()"
        ),
    ),
    CoverPointDef(
        "uq_item",
        {"item0": Bin.values(0), "item1": Bin.values(1)},
        description=(
            "G-CROSS | G-UQ | C-CROSS-PAGE | FWD-CROSS-PAGE | FWD-UQ | "
            "S-CROSS-PAGE | S-UQ | obs: UQ input item 0 or 1 used by the "
            "matching rule | sample: sample_cross_page()"
        ),
    ),
    CoverPointDef(
        "forward_invalid_flag",
        {"not_flagged": Bin.values(0), "flagged": Bin.values(1)},
        description=(
            "G-CROSS | C-CROSS-PAGE | FWD-CROSS-PAGE | S-CROSS-PAGE | obs: "
            "s2Resp.forwardInvalid on s2Resp.valid=1 | sample: "
            "sample_cross_page(); only older valid paddr/SQ match sets it"
        ),
    ),
))

VAPA_TXN = CoverGroupDef("forward.vapa.txn", (
    CoverPointDef(
        "va_pa_set_relation",
        {
            "consistent": Bin.values(VAPA_CONSISTENT),
            "same_va_diff_pa": Bin.values(VAPA_SAME_VA_DIFF_PA),
            "alias_same_pa": Bin.values(VAPA_ALIAS_SAME_PA),
            "set_mismatch": Bin.values(VAPA_SET_MISMATCH),
        },
        description=(
            "G-VAPA | C-VAPA-CONSISTENCY | C-VAPA-ALIAS-SAFETY | "
            "FWD-VAPA-CONSISTENCY | FWD-VAPA-ALIAS-SAFETY | S-VAPA-CONSISTENCY | "
            "S-VAPA-ALIAS-SAFETY | obs: independent VA/PA hit sets and "
            "matchInvalid/forwardInvalid on s2Resp.valid=1 | sample: "
            "sample_vapa(); never reads internal vaddrForward/overlap masks"
        ),
    ),
    CoverPointDef(
        "safe_forward_gating",
        {
            "not_safe_forward": Bin.values(SAFE_FORWARD_FALSE),
            "safe_forward": Bin.values(SAFE_FORWARD_TRUE),
        },
        description=(
            "G-VAPA | C-VAPA-CONSISTENCY | FWD-VAPA-CONSISTENCY | "
            "S-VAPA-CONSISTENCY | obs: multi-candidate incomplete coverage "
            "gating of matchInvalid vs forwardInvalid on s2Resp.valid=1 | "
            "sample: sample_vapa()"
        ),
    ),
    CoverPointDef(
        "alias_guard",
        {
            "blocked_match_invalid": Bin.values(ALIAS_BLOCKED_MATCH_INVALID),
            "blocked_forward_invalid": Bin.values(ALIAS_BLOCKED_FORWARD_INVALID),
            "blocked_wait": Bin.values(ALIAS_BLOCKED_WAIT),
            "non_alias_no_flag": Bin.values(ALIAS_NON_ALIAS_NO_FLAG),
        },
        description=(
            "G-VAPA | C-VAPA-ALIAS-SAFETY | FWD-VAPA-ALIAS-SAFETY | "
            "S-VAPA-ALIAS-SAFETY | obs: younger physical alias guard result "
            "on s2Resp.valid=1; independent safety property rejects old value "
            "being accepted | sample: sample_vapa()"
        ),
    ),
    CoverPointDef(
        "live_pa_update",
        {
            "stable": Bin.values(LIVE_PA_STABLE),
            "updated_before_s2": Bin.values(LIVE_PA_UPDATED_BEFORE_S2),
            "updated_during_s2": Bin.values(LIVE_PA_UPDATED_DURING_S2),
        },
        description=(
            "G-VAPA | G-LIVE | C-VAPA-CONSISTENCY | FWD-VAPA-CONSISTENCY | "
            "FWD-LIVE-S2 | S-VAPA-CONSISTENCY | S-LIVE-S2 | obs: S2 live "
            "paddr/cross16Byte/isCbo update timing on s2Resp.valid=1 | "
            "sample: sample_vapa()"
        ),
    ),
))

WAIT_TXN = CoverGroupDef("forward.wait.txn", (
    CoverPointDef(
        "wait_path",
        {
            "strict": Bin.values(WAIT_STRICT),
            "precise_mdp": Bin.values(WAIT_PRECISE_MDP),
            "load_wait_bit0": Bin.values(WAIT_LOAD_WAIT_BIT0),
            "strict_shadows_precise": Bin.values(WAIT_STRICT_SHADOWS_PRECISE),
        },
        description=(
            "G-WAIT | C-WAIT-STRICT | C-WAIT-PRECISE | FWD-WAIT-STRICT | "
            "FWD-WAIT-PRECISE | S-WAIT-STRICT | S-WAIT-PRECISE | obs: "
            "loadWaitStrict/loadWaitBit and addrInvalid.valid on "
            "s2Resp.valid=1 | sample: sample_wait()"
        ),
    ),
    CoverPointDef(
        "precise_target_state",
        {
            "retired": Bin.values(PRECISE_RETIRED),
            "in_window_addr_valid0": Bin.values(PRECISE_IN_WINDOW_ADDR_VALID0),
            "in_window_addr_valid1": Bin.values(PRECISE_IN_WINDOW_ADDR_VALID1),
            "out_of_window": Bin.values(PRECISE_OUT_OF_WINDOW),
        },
        description=(
            "G-WAIT | C-WAIT-PRECISE | FWD-WAIT-PRECISE | S-WAIT-PRECISE | "
            "obs: S2 live deqPtr/physicalQueueUpper and ctrlEntriesIn "
            "addrValid for waitSqIdx on s2Resp.valid=1 | sample: sample_wait(); "
            "uses live S2 values, not an S1-frozen snapshot"
        ),
    ),
    CoverPointDef(
        "addr_invalid_valid",
        {"valid0": Bin.values(0), "valid1": Bin.values(1)},
        description=(
            "G-WAIT | C-WAIT-STRICT | C-WAIT-PRECISE | FWD-WAIT-STRICT | "
            "FWD-WAIT-PRECISE | S-WAIT-STRICT | S-WAIT-PRECISE | obs: "
            "s2Resp.addrInvalid.valid on s2Resp.valid=1 | sample: sample_wait()"
        ),
    ),
    CoverPointDef(
        "data_invalid_valid",
        {"valid0": Bin.values(0), "valid1": Bin.values(1)},
        description=(
            "G-WAIT | C-WAIT-IDENTITY | FWD-WAIT-IDENTITY | "
            "S-WAIT-IDENTITY-DATA | obs: s2Resp.dataInvalid.valid on "
            "s2Resp.valid=1 | sample: sample_wait()"
        ),
    ),
    CoverPointDef(
        "identity_source",
        {
            "strict_load_minus_one": Bin.values(IDENTITY_STRICT_LOAD_MINUS_ONE),
            "precise_wait_sqidx": Bin.values(IDENTITY_PRECISE_WAIT_SQIDX),
            "data_selected_slot": Bin.values(IDENTITY_DATA_SELECTED_SLOT),
        },
        description=(
            "G-WAIT | C-WAIT-IDENTITY | FWD-WAIT-IDENTITY | "
            "S-WAIT-IDENTITY-ADDR | S-WAIT-IDENTITY-DATA | obs: full SqPtr "
            "bits source of addrInvalid/dataInvalid on valid output cycle | "
            "sample: sample_wait(); all flags and value bits compared"
        ),
    ),
    CoverPointDef(
        "identity_region",
        {
            "low_age_segment": Bin.values(IDENTITY_REGION_LOW_SEGMENT),
            "high_age_segment": Bin.values(IDENTITY_REGION_HIGH_SEGMENT),
            "deq_upper_cross_flag": Bin.values(IDENTITY_REGION_CROSS_FLAG),
            "outside_physical_window": Bin.values(
                IDENTITY_REGION_OUTSIDE_PHYSICAL_WINDOW
            ),
        },
        description=(
            "G-WAIT | C-WAIT-IDENTITY | FWD-WAIT-IDENTITY | "
            "S-WAIT-IDENTITY-ADDR | S-WAIT-IDENTITY-DATA | obs: low/high age "
            "segment and deqPtr/upper cross-generation region of the identity "
            "on s2Resp.valid=1 | sample: sample_wait()"
        ),
    ),
    CoverPointDef(
        "data_invalid_flag_source",
        {
            "s1_upper_flag": Bin.values(DATA_INVALID_FLAG_UPPER),
            "s1_deq_operation_flag": Bin.values(DATA_INVALID_FLAG_DEQ_OPERATION),
        },
        description=(
            "G-WAIT | C-WAIT-IDENTITY | FWD-WAIT-IDENTITY | "
            "S-WAIT-IDENTITY-DATA | obs: source flag of dataInvalid.bits "
            "when valid=1 on s2Resp.valid=1 | sample: sample_wait()"
        ),
    ),
))

CBO_TXN = CoverGroupDef("forward.cbo.txn", (
    CoverPointDef(
        "cbo_kind",
        {
            "zero_forward": Bin.values(CBO_ZERO_FORWARD),
            "other_forward_invalid": Bin.values(CBO_OTHER_FORWARD_INVALID),
            "normal_store": Bin.values(CBO_NORMAL_STORE),
        },
        description=(
            "G-CBO | C-CBO-ZERO | C-CBO-OTHER | FWD-CBO-ZERO | "
            "FWD-CBO-OTHER | S-CBO-ZERO | S-CBO-OTHER | obs: isCbo/cboType "
            "classification and forwardInvalid/forwardData/forwardMask on "
            "s2Resp.valid=1 | sample: sample_cbo(); CboType zero encoding is "
            "inferred/gap under FWD-ENCODING-OPEN and is not independent PASS"
        ),
    ),
    CoverPointDef(
        "cbo_data_valid",
        {"data_valid0": Bin.values(0), "data_valid1": Bin.values(1)},
        description=(
            "G-CBO | C-CBO-ZERO | C-CBO-OTHER | FWD-CBO-ZERO | FWD-CBO-OTHER | "
            "S-CBO-ZERO | S-CBO-OTHER | obs: io_ctrlEntriesIn_<slot>_dataValid "
            "for selected CBO candidate on s2Resp.valid=1 | sample: "
            "sample_cbo()"
        ),
    ),
    CoverPointDef(
        "cbo_offset_relation",
        {
            "same_16b_offset": Bin.values(CBO_SAME_16B_OFFSET),
            "different_16b_same_cacheline": Bin.values(
                CBO_DIFFERENT_16B_SAME_CACHELINE
            ),
        },
        description=(
            "G-CBO | C-CBO-ZERO | C-CBO-OTHER | FWD-CBO-ZERO | FWD-CBO-OTHER | "
            "S-CBO-ZERO | S-CBO-OTHER | obs: store/load 16B offset within the "
            "same cacheline on s2Resp.valid=1 | sample: sample_cbo()"
        ),
    ),
))

UQ_TXN = CoverGroupDef("forward.uq.txn", (
    CoverPointDef(
        "uq_valid",
        {"disabled": Bin.values(UQ_VALID0), "enabled": Bin.values(UQ_VALID1)},
        description=(
            "G-UQ | C-UQ | FWD-UQ | S-UQ | obs: io_unalignValidIn_<item> on "
            "the S1 sampling cycle and s2Resp.valid=1 output | sample: "
            "sample_uq()"
        ),
    ),
    CoverPointDef(
        "uq_age_relation",
        {
            "older_than_load": Bin.values(UQ_OLDER_THAN_LOAD),
            "younger_than_load": Bin.values(UQ_YOUNGER_THAN_LOAD),
        },
        description=(
            "G-UQ | C-UQ | FWD-UQ | S-UQ | obs: full SqPtr age relation of UQ "
            "item vs loadSqIdx | sample: sample_uq(); independent rule uses "
            "complete SqPtr comparison, not slot value"
        ),
    ),
    CoverPointDef(
        "uq_addr_match",
        {
            "mismatch": Bin.values(UQ_ADDR_MISMATCH),
            "match_paddr_47_4": Bin.values(UQ_ADDR_MATCH_PADDR_47_4),
        },
        description=(
            "G-UQ | C-UQ | FWD-UQ | S-UQ | obs: UQ entry paddr[47:4] vs lane "
            "S1 s1Req_paddr[47:4] | sample: sample_uq()"
        ),
    ),
    CoverPointDef(
        "uq_forward_invalid",
        {"not_flagged": Bin.values(0), "flagged": Bin.values(1)},
        description=(
            "G-UQ | C-UQ | FWD-UQ | S-UQ | obs: s2Resp.forwardInvalid on "
            "s2Resp.valid=1 | sample: sample_uq(); false replay on invalid, "
            "younger, wrong-SQ or wrong-address pages is a failure"
        ),
    ),
    CoverPointDef(
        "uq_item",
        {"item0": Bin.values(0), "item1": Bin.values(1)},
        description=(
            "G-UQ | C-UQ | FWD-UQ | S-UQ | obs: UQ input item 0 or 1 | "
            "sample: sample_uq(); both items must be covered by legal stimuli"
        ),
    ),
))

LIVE_TXN = CoverGroupDef("forward.live.txn", (
    CoverPointDef(
        "live_field_changed",
        {
            "paddr": Bin.values(LIVE_FIELD_PADDR),
            "cross16byte": Bin.values(LIVE_FIELD_CROSS16BYTE),
            "iscbo": Bin.values(LIVE_FIELD_ISCBO),
            "deqptr": Bin.values(LIVE_FIELD_DEQPTR),
            "physical_queue_upper": Bin.values(
                LIVE_FIELD_PHYSICAL_QUEUE_UPPER
            ),
            "addrvalid": Bin.values(LIVE_FIELD_ADDRVALID),
            "none": Bin.values(LIVE_FIELD_NONE),
        },
        description=(
            "G-LIVE | C-LIVE-S2 | FWD-LIVE-S2 | S-LIVE-S2 | obs: which S2 "
            "live input (paddr/cross16Byte/isCbo/deqPtr/physicalQueueUpper/"
            "addrValid) changed after S1 selection | sample: sample_live()"
        ),
    ),
    CoverPointDef(
        "live_phase",
        {
            "s1_to_s2_edge": Bin.values(LIVE_PHASE_S1_TO_S2_EDGE),
            "during_s2_valid": Bin.values(LIVE_PHASE_DURING_S2_VALID),
            "none": Bin.values(LIVE_PHASE_NONE),
        },
        description=(
            "G-LIVE | C-LIVE-S2 | FWD-LIVE-S2 | S-LIVE-S2 | obs: timing phase "
            "of the live update relative to the S2 valid cycle | sample: "
            "sample_live()"
        ),
    ),
    CoverPointDef(
        "s1_snapshot_hold",
        {
            "data_hold": Bin.values(SNAPSHOT_DATA_HOLD),
            "mask_hold": Bin.values(SNAPSHOT_MASK_HOLD),
            "both_hold": Bin.values(SNAPSHOT_BOTH_HOLD),
        },
        description=(
            "G-LIVE | C-LIVE-S2 | FWD-LIVE-S2 | S-LIVE-S2 | obs: forwardData/"
            "forwardMask on s2Resp.valid=1 still equal the S1 snapshot "
            "selected store data/mask after live changes | sample: sample_live()"
        ),
    ),
    CoverPointDef(
        "live_outcome_changed",
        {
            "no_change": Bin.values(LIVE_OUTCOME_NO_CHANGE),
            "to_forward_invalid": Bin.values(LIVE_OUTCOME_FORWARD_INVALID),
            "to_match_invalid": Bin.values(LIVE_OUTCOME_MATCH_INVALID),
            "to_addr_invalid": Bin.values(LIVE_OUTCOME_ADDR_INVALID),
            "to_data_unknown": Bin.values(LIVE_OUTCOME_DATA_UNKNOWN),
        },
        description=(
            "G-LIVE | C-LIVE-S2 | FWD-LIVE-S2 | S-LIVE-S2 | obs: change of "
            "reason outputs caused by S2 live inputs on s2Resp.valid=1 | "
            "sample: sample_live()"
        ),
    ),
))

IDLE_TXN = CoverGroupDef("forward.idle.txn", (
    CoverPointDef(
        "idle_case",
        {
            "invalid_s0_no_obligation": Bin.values(IDLE_INVALID_S0_NO_OBLIGATION),
            "drain_after_valid": Bin.values(IDLE_DRAIN_AFTER_VALID),
            "old_uq_payload_disabled": Bin.values(
                IDLE_OLD_UQ_PAYLOAD_DISABLED
            ),
            "valid_query_after_gap": Bin.values(IDLE_VALID_QUERY_AFTER_GAP),
        },
        description=(
            "G-IDLE | C-IDLE | FWD-IDLE | S-IDLE | obs: invalid s0 queries, "
            "drain after valid, disabled old UQ payload and valid query after "
            "gap produce no extra s2Resp.valid=1 | sample: sample_idle()"
        ),
    ),
    CoverPointDef(
        "invalid_uq_payload_ignored",
        {"not_ignored_control": Bin.values(0), "ignored": Bin.values(1)},
        description=(
            "G-IDLE | G-UQ | C-IDLE | FWD-IDLE | FWD-UQ | S-IDLE | obs: old "
            "UQ payload with unalignValidIn=0 does not create false replay "
            "on the next valid response | sample: sample_idle()"
        ),
    ),
))

CONCURRENT_TXN = CoverGroupDef("forward.concurrent.txn", (
    CoverPointDef(
        "lane_concurrency",
        {
            "single_lane": Bin.values(CONC_SINGLE_LANE),
            "two_lanes": Bin.values(CONC_TWO_LANES),
            "three_lanes_same_cycle": Bin.values(CONC_THREE_LANES_SAME_CYCLE),
            "back_to_back_same_lane": Bin.values(CONC_BACK_TO_BACK_SAME_LANE),
        },
        description=(
            "G-CONCURRENT | C-CONCURRENT | FWD-CONCURRENT | S-CONCURRENT | "
            "obs: number of lanes active on the same cycle and back-to-back "
            "traffic on one lane | sample: sample_concurrent()"
        ),
    ),
    CoverPointDef(
        "lane_id",
        {"lane0": Bin.values(0), "lane1": Bin.values(1), "lane2": Bin.values(2)},
        description=(
            "G-CONCURRENT | C-CONCURRENT | FWD-CONCURRENT | S-CONCURRENT | "
            "obs: lane index of the settled query | sample: "
            "sample_concurrent()"
        ),
    ),
    CoverPointDef(
        "outstanding_settled",
        {"all_settled": Bin.values(1)},
        description=(
            "G-CONCURRENT | C-CONCURRENT | FWD-CONCURRENT | S-CONCURRENT | "
            "obs: accepted/completed/cancelled ledger settles to zero "
            "outstanding and no extra response after two idle cycles | "
            "sample: sample_concurrent() from monitor ledger"
        ),
    ),
    CoverPointDef(
        "seed_mode",
        {
            "directed": Bin.values(SEED_DIRECTED),
            "constrained_random_fixed_seed": Bin.values(
                SEED_CONSTRAINED_RANDOM_FIXED
            ),
        },
        description=(
            "G-CONCURRENT | C-CONCURRENT | FWD-CONCURRENT | S-CONCURRENT | "
            "obs: directed concurrency vs fixed-seed legal constrained random "
            "accepted queries | sample: sample_concurrent(); random run must "
            "record seed and run id"
        ),
    ),
))


# ---------------------------------------------------------------------------
# G-OPEN auxiliary tracker. capture=False: local sampling and assertions only,
# NOT part of the formal functional coverage JSON and NOT PASS credit.
# ---------------------------------------------------------------------------

OPEN_AUX = CoverGroupDef(
    "forward.open.aux",
    (
        CoverPointDef(
            "open_condition",
            {
                "init_open": Bin.values(OPEN_INIT_CONDITION),
                "encoding_open": Bin.values(OPEN_ENCODING_CONDITION),
                "scope_open": Bin.values(OPEN_SCOPE_CONDITION),
            },
            description=(
                "G-OPEN | C-INIT-OPEN | C-ENCODING-OPEN | C-SCOPE-OPEN | "
                "FWD-INIT-OPEN | FWD-ENCODING-OPEN | FWD-SCOPE-OPEN | "
                "S-INIT-OPEN | S-ENCODING-OPEN | S-SCOPE-OPEN | auxiliary "
                "tracker only, capture=False, NOT functional coverage credit"
            ),
        ),
    ),
)


TRANSACTION_GROUPS = {
    "pipe": PIPE_TXN,
    "kill": KILL_TXN,
    "age": AGE_TXN,
    "select": SELECT_TXN,
    "byte_range": BYTE_RANGE_TXN,
    "byte_rotate": BYTE_ROTATE_TXN,
    "cross16": CROSS16_TXN,
    "cross_page": CROSS_PAGE_TXN,
    "vapa": VAPA_TXN,
    "wait": WAIT_TXN,
    "cbo": CBO_TXN,
    "uq": UQ_TXN,
    "live": LIVE_TXN,
    "idle": IDLE_TXN,
    "concurrent": CONCURRENT_TXN,
}

DIRECT_GROUPS = {
    "pipe_direct": PIPE_DIRECT,
    "idle_direct": IDLE_DIRECT,
}


def _sample_group(group, **fields):
    """Feed one immutable snapshot into a Toffee coverage group."""
    sample = getattr(group, "sample", None)
    if sample is None:
        raise AttributeError(
            "Toffee coverage group has no sample() method: {!r}".format(group)
        )
    try:
        return sample(**fields)
    except TypeError as kw_error:
        try:
            return sample(fields)
        except TypeError:
            raise kw_error


class CoverageRecorder:
    """Explicit monitor-path sampler for transaction/result-domain groups.

    The monitor owns the immutable response/request snapshot used for the
    independent comparison and calls the matching sample_* method on the same
    consumption path. This module never derives expected values.
    """

    def __init__(self):
        self.groups = {
            name: definition.instantiate("forward.txn.{}".format(name))
            for name, definition in TRANSACTION_GROUPS.items()
        }
        # Auxiliary tracker: capture=False keeps it out of formal functional
        # coverage credit; local report()/assertions only.
        self.open_aux = OPEN_AUX.instantiate("forward.open.aux", capture=False)

    def sample(self, group_name, **fields):
        """Dispatch sampling by transaction group name."""
        if group_name in self.groups:
            return _sample_group(self.groups[group_name], **fields)
        if group_name == "open_aux":
            return _sample_group(self.open_aux, **fields)
        raise KeyError("unknown coverage group: {}".format(group_name))

    def sample_pipe(self, pipe_outcome, response_latency_cycles, lane_id):
        return _sample_group(
            self.groups["pipe"],
            pipe_outcome=pipe_outcome,
            response_latency_cycles=response_latency_cycles,
            lane_id=lane_id,
        )

    def sample_kill(self, kill_result, next_uid_clean):
        return _sample_group(
            self.groups["kill"],
            kill_result=kill_result,
            next_uid_clean=next_uid_clean,
        )

    def sample_age(
        self,
        age_region,
        wrap_phase,
        load_out_of_range,
        addr_valid_filter,
    ):
        return _sample_group(
            self.groups["age"],
            age_region=age_region,
            wrap_phase=wrap_phase,
            load_out_of_range=load_out_of_range,
            addr_valid_filter=addr_valid_filter,
        )

    def sample_select(
        self,
        candidate_count,
        selection_kind,
        youngest_ready,
        multi_coverage,
        data_invalid_valid,
    ):
        return _sample_group(
            self.groups["select"],
            candidate_count=candidate_count,
            selection_kind=selection_kind,
            youngest_ready=youngest_ready,
            multi_coverage=multi_coverage,
            data_invalid_valid=data_invalid_valid,
        )

    def sample_byte_range(self, size_domain, range_relation, load_crosses_16b):
        return _sample_group(
            self.groups["byte_range"],
            size_domain=size_domain,
            range_relation=range_relation,
            load_crosses_16b=load_crosses_16b,
        )

    def sample_byte_rotate(self, offset, length):
        """Sample the directed 16-offset x length rotation grid cell."""
        return _sample_group(
            self.groups["byte_rotate"],
            load_offset=offset,
            length_bucket=length,
            rotation_cell=rotation_cell_value(offset, length),
        )

    def sample_cross16(self, cross16_mode, page_offset_relation):
        return _sample_group(
            self.groups["cross16"],
            cross16_mode=cross16_mode,
            page_offset_relation=page_offset_relation,
        )

    def sample_cross_page(self, cross_page_relation, uq_item, forward_invalid):
        return _sample_group(
            self.groups["cross_page"],
            cross_page_relation=cross_page_relation,
            uq_item=uq_item,
            forward_invalid_flag=forward_invalid,
        )

    def sample_vapa(
        self,
        va_pa_set_relation,
        safe_forward_gating,
        alias_guard,
        live_pa_update,
    ):
        return _sample_group(
            self.groups["vapa"],
            va_pa_set_relation=va_pa_set_relation,
            safe_forward_gating=safe_forward_gating,
            alias_guard=alias_guard,
            live_pa_update=live_pa_update,
        )

    def sample_wait(
        self,
        wait_path,
        precise_target_state,
        addr_invalid_valid,
        data_invalid_valid,
        identity_source,
        identity_region,
        data_invalid_flag_source,
    ):
        return _sample_group(
            self.groups["wait"],
            wait_path=wait_path,
            precise_target_state=precise_target_state,
            addr_invalid_valid=addr_invalid_valid,
            data_invalid_valid=data_invalid_valid,
            identity_source=identity_source,
            identity_region=identity_region,
            data_invalid_flag_source=data_invalid_flag_source,
        )

    def sample_cbo(self, cbo_kind, cbo_data_valid, cbo_offset_relation):
        return _sample_group(
            self.groups["cbo"],
            cbo_kind=cbo_kind,
            cbo_data_valid=cbo_data_valid,
            cbo_offset_relation=cbo_offset_relation,
        )

    def sample_uq(
        self,
        uq_valid,
        uq_age_relation,
        uq_addr_match,
        uq_forward_invalid,
        uq_item,
    ):
        return _sample_group(
            self.groups["uq"],
            uq_valid=uq_valid,
            uq_age_relation=uq_age_relation,
            uq_addr_match=uq_addr_match,
            uq_forward_invalid=uq_forward_invalid,
            uq_item=uq_item,
        )

    def sample_live(
        self,
        live_field_changed,
        live_phase,
        s1_snapshot_hold,
        live_outcome_changed,
    ):
        return _sample_group(
            self.groups["live"],
            live_field_changed=live_field_changed,
            live_phase=live_phase,
            s1_snapshot_hold=s1_snapshot_hold,
            live_outcome_changed=live_outcome_changed,
        )

    def sample_idle(self, idle_case, invalid_uq_payload_ignored):
        return _sample_group(
            self.groups["idle"],
            idle_case=idle_case,
            invalid_uq_payload_ignored=invalid_uq_payload_ignored,
        )

    def sample_concurrent(
        self,
        lane_concurrency,
        lane_id,
        outstanding_settled,
        seed_mode,
    ):
        return _sample_group(
            self.groups["concurrent"],
            lane_concurrency=lane_concurrency,
            lane_id=lane_id,
            outstanding_settled=outstanding_settled,
            seed_mode=seed_mode,
        )

    def record_open_condition(self, open_condition):
        """Auxiliary capture=False tracker; never functional coverage."""
        return _sample_group(self.open_aux, open_condition=open_condition)


def _coverage_clock_source(dut):
    """Return the clock object shared with XCommClockBackend.

    Toffee requires direct-signal coverage sampling triggers to reference the
    same clock object held by the Execution backend. The picker wrapper's
    GetXClock() returns its XClock; fall back to the port only for a plain
    signal-driven clock.
    """
    getter = getattr(dut, "GetXClock", None)
    return getter() if callable(getter) else dut.clock


def build_direct_groups(dut):
    """Instantiate and bind direct-signal coverage groups to public pins."""
    groups = []
    for lane in range(3):
        pipe = PIPE_DIRECT.instantiate(
            "forward.pipe.direct.lane{}".format(lane)
        )
        pipe.bind(
            trigger=RisingEdge(_coverage_clock_source(dut)),
            fields={
                "s0_valid": getattr(dut, "io_query_{}_s0Req_valid".format(lane)),
                "s1_kill": getattr(dut, "io_query_{}_s1Kill".format(lane)),
                "s2_valid": getattr(
                    dut, "io_query_{}_s2Resp_valid".format(lane)
                ),
            },
            strategy="auto",
        )
        groups.append(pipe)

        idle = IDLE_DIRECT.instantiate(
            "forward.idle.direct.lane{}".format(lane)
        )
        idle.bind(
            trigger=RisingEdge(_coverage_clock_source(dut)),
            fields={
                "s0_valid": getattr(dut, "io_query_{}_s0Req_valid".format(lane)),
                "s2_valid": getattr(
                    dut, "io_query_{}_s2Resp_valid".format(lane)
                ),
                "uq_valid_0": dut.io_unalignValidIn_0,
                "uq_valid_1": dut.io_unalignValidIn_1,
            },
            strategy="auto",
        )
        groups.append(idle)
    return groups


def build_direct_execution(backend, dut):
    """Return the Execution that carries the direct-signal coverage groups."""
    return Execution(backend, coverage=build_direct_groups(dut))


# ---------------------------------------------------------------------------
# Static traceability ledger and consistency self-check (no hardware credit).
# ---------------------------------------------------------------------------

EXPECTED_BEHAVIOR_GROUPS = (
    "G-PIPE",
    "G-AGE",
    "G-SELECT",
    "G-BYTE",
    "G-CROSS",
    "G-VAPA",
    "G-WAIT",
    "G-CBO",
    "G-UQ",
    "G-LIVE",
    "G-IDLE",
    "G-CONCURRENT",
    "G-OPEN",
)

EXPECTED_REQUIREMENTS = (
    "FWD-PIPE-ORDER",
    "FWD-KILL",
    "FWD-AGE-DOMAIN",
    "FWD-AGE-WRAP",
    "FWD-SELECT-YOUNGEST",
    "FWD-SELECT-NODATA",
    "FWD-SELECT-MULTI",
    "FWD-BYTE-RANGE",
    "FWD-BYTE-ROTATE",
    "FWD-SIZE-DOMAIN",
    "FWD-CROSS-16B",
    "FWD-CROSS-PAGE",
    "FWD-VAPA-CONSISTENCY",
    "FWD-VAPA-ALIAS-SAFETY",
    "FWD-WAIT-STRICT",
    "FWD-WAIT-PRECISE",
    "FWD-WAIT-IDENTITY",
    "FWD-CBO-ZERO",
    "FWD-CBO-OTHER",
    "FWD-UQ",
    "FWD-LIVE-S2",
    "FWD-IDLE",
    "FWD-CONCURRENT",
    "FWD-INIT-OPEN",
    "FWD-ENCODING-OPEN",
    "FWD-SCOPE-OPEN",
)

EXPECTED_CHECKPOINTS = (
    "C-PIPE-ORDER",
    "C-KILL",
    "C-AGE-DOMAIN",
    "C-AGE-WRAP",
    "C-SELECT-YOUNGEST",
    "C-SELECT-NODATA",
    "C-SELECT-MULTI",
    "C-BYTE-RANGE",
    "C-BYTE-ROTATE",
    "C-SIZE-DOMAIN",
    "C-CROSS-16B",
    "C-CROSS-PAGE",
    "C-VAPA-CONSISTENCY",
    "C-VAPA-ALIAS-SAFETY",
    "C-WAIT-STRICT",
    "C-WAIT-PRECISE",
    "C-WAIT-IDENTITY",
    "C-CBO-ZERO",
    "C-CBO-OTHER",
    "C-UQ",
    "C-LIVE-S2",
    "C-IDLE",
    "C-CONCURRENT",
    "C-INIT-OPEN",
    "C-ENCODING-OPEN",
    "C-SCOPE-OPEN",
)

EXPECTED_ACTIVE_SCENARIOS = (
    "S-PIPE-ORDER",
    "S-KILL",
    "S-AGE-DOMAIN",
    "S-AGE-OUT-OF-RANGE",
    "S-AGE-WRAP",
    "S-SELECT-YOUNGEST",
    "S-SELECT-NODATA",
    "S-SELECT-MULTI",
    "S-BYTE-RANGE",
    "S-BYTE-ROTATE",
    "S-SIZE-DOMAIN",
    "S-CROSS-16B",
    "S-CROSS-PAGE",
    "S-VAPA-CONSISTENCY",
    "S-VAPA-ALIAS-SAFETY",
    "S-WAIT-STRICT",
    "S-WAIT-PRECISE",
    "S-WAIT-IDENTITY-ADDR",
    "S-WAIT-IDENTITY-DATA",
    "S-CBO-ZERO",
    "S-CBO-OTHER",
    "S-UQ",
    "S-LIVE-S2",
    "S-IDLE",
    "S-CONCURRENT",
)

DEFERRED_OR_OUT_OF_DOMAIN_SCENARIOS = (
    "S-INIT-OPEN",
    "S-ENCODING-OPEN",
    "S-SCOPE-OPEN",
)

TRACEABILITY = {
    "G-PIPE": {
        "requirements": ("FWD-PIPE-ORDER", "FWD-KILL"),
        "scenarios": ("S-PIPE-ORDER", "S-KILL"),
        "checkpoints": ("C-PIPE-ORDER", "C-KILL"),
        "groups": ("forward.pipe.direct", "forward.pipe.txn", "forward.kill.txn"),
        "sampling": ("direct_bind", "transaction_sample"),
    },
    "G-AGE": {
        "requirements": ("FWD-AGE-DOMAIN", "FWD-AGE-WRAP"),
        "scenarios": ("S-AGE-DOMAIN", "S-AGE-OUT-OF-RANGE", "S-AGE-WRAP"),
        "checkpoints": ("C-AGE-DOMAIN", "C-AGE-WRAP"),
        "groups": ("forward.age.txn",),
        "sampling": ("transaction_sample",),
    },
    "G-SELECT": {
        "requirements": (
            "FWD-SELECT-YOUNGEST",
            "FWD-SELECT-NODATA",
            "FWD-SELECT-MULTI",
        ),
        "scenarios": (
            "S-SELECT-YOUNGEST",
            "S-SELECT-NODATA",
            "S-SELECT-MULTI",
        ),
        "checkpoints": (
            "C-SELECT-YOUNGEST",
            "C-SELECT-NODATA",
            "C-SELECT-MULTI",
        ),
        "groups": ("forward.select.txn",),
        "sampling": ("transaction_sample",),
    },
    "G-BYTE": {
        "requirements": ("FWD-BYTE-RANGE", "FWD-BYTE-ROTATE", "FWD-SIZE-DOMAIN"),
        "scenarios": ("S-BYTE-RANGE", "S-BYTE-ROTATE", "S-SIZE-DOMAIN"),
        "checkpoints": ("C-BYTE-RANGE", "C-BYTE-ROTATE", "C-SIZE-DOMAIN"),
        "groups": ("forward.byte_range.txn", "forward.byte_rotate.txn"),
        "sampling": ("transaction_sample",),
    },
    "G-CROSS": {
        "requirements": ("FWD-CROSS-16B", "FWD-CROSS-PAGE"),
        "scenarios": ("S-CROSS-16B", "S-CROSS-PAGE"),
        "checkpoints": ("C-CROSS-16B", "C-CROSS-PAGE"),
        "groups": ("forward.cross16.txn", "forward.cross_page.txn"),
        "sampling": ("transaction_sample",),
    },
    "G-VAPA": {
        "requirements": ("FWD-VAPA-CONSISTENCY", "FWD-VAPA-ALIAS-SAFETY"),
        "scenarios": ("S-VAPA-CONSISTENCY", "S-VAPA-ALIAS-SAFETY"),
        "checkpoints": ("C-VAPA-CONSISTENCY", "C-VAPA-ALIAS-SAFETY"),
        "groups": ("forward.vapa.txn",),
        "sampling": ("transaction_sample",),
    },
    "G-WAIT": {
        "requirements": ("FWD-WAIT-STRICT", "FWD-WAIT-PRECISE", "FWD-WAIT-IDENTITY"),
        "scenarios": (
            "S-WAIT-STRICT",
            "S-WAIT-PRECISE",
            "S-WAIT-IDENTITY-ADDR",
            "S-WAIT-IDENTITY-DATA",
        ),
        "checkpoints": ("C-WAIT-STRICT", "C-WAIT-PRECISE", "C-WAIT-IDENTITY"),
        "groups": ("forward.wait.txn",),
        "sampling": ("transaction_sample",),
    },
    "G-CBO": {
        "requirements": ("FWD-CBO-ZERO", "FWD-CBO-OTHER"),
        "scenarios": ("S-CBO-ZERO", "S-CBO-OTHER"),
        "checkpoints": ("C-CBO-ZERO", "C-CBO-OTHER"),
        "groups": ("forward.cbo.txn",),
        "sampling": ("transaction_sample",),
        "status_note": "encoding-dependent inferred/gap under FWD-ENCODING-OPEN",
    },
    "G-UQ": {
        "requirements": ("FWD-UQ",),
        "scenarios": ("S-UQ",),
        "checkpoints": ("C-UQ",),
        "groups": ("forward.uq.txn",),
        "sampling": ("transaction_sample",),
    },
    "G-LIVE": {
        "requirements": ("FWD-LIVE-S2",),
        "scenarios": ("S-LIVE-S2",),
        "checkpoints": ("C-LIVE-S2",),
        "groups": ("forward.live.txn",),
        "sampling": ("transaction_sample",),
    },
    "G-IDLE": {
        "requirements": ("FWD-IDLE",),
        "scenarios": ("S-IDLE",),
        "checkpoints": ("C-IDLE",),
        "groups": ("forward.idle.direct", "forward.idle.txn"),
        "sampling": ("direct_bind", "transaction_sample"),
    },
    "G-CONCURRENT": {
        "requirements": ("FWD-CONCURRENT",),
        "scenarios": ("S-CONCURRENT",),
        "checkpoints": ("C-CONCURRENT",),
        "groups": ("forward.concurrent.txn",),
        "sampling": ("transaction_sample",),
    },
    "G-OPEN": {
        "requirements": ("FWD-INIT-OPEN", "FWD-ENCODING-OPEN", "FWD-SCOPE-OPEN"),
        "scenarios": ("S-INIT-OPEN", "S-ENCODING-OPEN", "S-SCOPE-OPEN"),
        "checkpoints": ("C-INIT-OPEN", "C-ENCODING-OPEN", "C-SCOPE-OPEN"),
        "groups": ("forward.open.aux",),
        "sampling": ("capture_false_aux",),
        "status_note": "open/deferred; auxiliary capture=False; not functional coverage credit",
    },
}


def check_traceability_consistency():
    """Check the local coverage ledger covers all declared spec IDs.

    This pure-Python bookkeeping check proves only that the declared IDs are
    listed consistently; it does not execute the DUT, prove reachability, or
    grant functional coverage/behavior PASS.
    """
    errors = []
    groups = set(TRACEABILITY)
    if groups != set(EXPECTED_BEHAVIOR_GROUPS):
        errors.append("behavior group ledger mismatch")

    for key, field, expected in (
        ("requirements", "requirements", EXPECTED_REQUIREMENTS),
        ("scenarios", "scenarios", EXPECTED_ACTIVE_SCENARIOS),
        ("checkpoints", "checkpoints", EXPECTED_CHECKPOINTS),
    ):
        seen = set()
        for entry in TRACEABILITY.values():
            seen.update(entry[field])
        missing = sorted(set(expected) - seen)
        if missing:
            errors.append("{} missing from traceability: {}".format(key, missing))

    aux = TRACEABILITY["G-OPEN"]
    if aux["groups"] != ("forward.open.aux",):
        errors.append("G-OPEN must map only to capture=False auxiliary group")
    if aux["sampling"] != ("capture_false_aux",):
        errors.append("G-OPEN must be marked auxiliary, not functional credit")

    return {"ok": not errors, "errors": errors}
