"""Functional coverage model for the Uncache DUT.

The model is organised by the behavior groups, requirements, checkpoints and
scenarios declared in `docs/spec/design/Uncache.md` and
`docs/spec/verification/Uncache.md`.  Every formal group description carries
the exact checkpoint ID (and requirement/scenario IDs) so coverage entries can
be traced back to the verification contract.

Sampling contract (implemented by the environment Monitor/checker in later
stages, never by raw pin writes in tests):
  * Each sample is produced on the rising clock edge at which the observed
    interface event or checked transaction result is valid.
  * All sample field values are derived from real exported DUT ports and the
    independent transaction/entry model.  DUT-internal arrays are never read
    as an oracle.
  * Auxiliary self-check groups use `capture=False` and are never part of the
    formal functional coverage database.

Coverage groups are deliberately not created for:
  * C-DUT-IDENTITY (G-SCOPE): static identity/fingerprint check only;
  * C-RESET (G-RESET): Q-RESET is open, S-RESET-* are deferred;
  * C-LEGAL (G-LEGAL): Q-LEGAL is open, S-LEGAL-BOUNDARY is gap and
    S-LEGAL-OOD-ISOLATED is out-of-domain.
Those items remain declared gaps in the verification specification and must
not gain functional-bin credit from legal-stimulus tests.

Coverage goal and scope: every formal group/point/cross keeps the default
goal=100.0 and weight=1, with no ignored or illegal bins and no catch-all
Bin.default() bins; crosses use explicit include lists restricted to
reachable, contract-legal combinations.  No bin is removed, ignored or given
a lowered goal to obtain a green result; any revision requires an independent
contract change recorded in the verification specification.
"""

from __future__ import annotations

from enum import IntEnum
from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef

# Candidate legal command encoding from the design specification
# (OBS-IS2LQ-ENC: XRD(0) / XWR(1), basis inferred).
XRD = 0
XWR = 1

ALIGNED_PAIR_MASKS = frozenset((0x03, 0x0C, 0x30, 0xC0))
ALIGNED_NIBBLE_MASKS = frozenset((0x0F, 0xF0))


class Cmd(IntEnum):
    LOAD = XRD
    STORE = XWR


class Handshake(IntEnum):
    STALLED = 0
    ACCEPTED = 1


class MergeDecision(IntEnum):
    MERGED = 0
    ALLOC_NEW_BLOCK = 1
    ALLOC_WAITSAME = 2
    REJECTED_CONFLICT = 3


class MergeMaskClass(IntEnum):
    SINGLE_BYTE = 0
    ALIGNED_PAIR = 1
    ALIGNED_NIBBLE = 2
    FULL_BLOCK = 3
    NON_CONTIGUOUS = 4


class MergeRelation(IntEnum):
    NO_SAME_BLOCK = 0
    MERGEABLE = 1
    BUSY_INFLIGHT = 2
    BUSY_WAIT_RETURN = 3
    SAME_TICK_CONTENTION = 4
    INCOMPATIBLE_ATTR = 5


class IdOrigin(IntEnum):
    ALLOC = 0
    MERGE = 1


class OpcodeKind(IntEnum):
    GET = 0
    PUT = 1


class OutstandingMode(IntEnum):
    SERIAL = 0
    CONCURRENT = 1


class DOrdering(IntEnum):
    IN_ORDER = 0
    OUT_OF_ORDER = 1


class SameBlockWaiters(IntEnum):
    NONE = 0
    CLEARED = 1


class LsqError(IntEnum):
    OK = 0
    NDERR = 1
    DERR = 2


class RespChannelState(IntEnum):
    STALLED = 0
    CONSUMED = 1


class FlushTriggerKind(IntEnum):
    EXPLICIT = 0
    TAG_MISMATCH = 1


class FlushOutcome(IntEnum):
    DRAIN_STARTED = 0
    NO_DRAIN_EMPTY_BUFFER = 1


class FlushContent(IntEnum):
    ENTRIES_ONLY = 0
    ENTRIES_AND_SKID = 1
    EMPTY_BUFFER = 2


class FlushPhase(IntEnum):
    DRAIN_ACTIVE = 0
    EMPTY_CLEARED = 1
    RECOVERED = 2


class GateState(IntEnum):
    ACCEPTING = 0
    BLOCKED = 1


class ForwardMatchKind(IntEnum):
    MISS = 0
    HIT_INFLIGHT = 1
    HIT_WAIT_RETURN = 2
    HIT_WAIT_SAME = 3
    HIT_MIXED = 4


class ForwardMaskSpan(IntEnum):
    NONE = 0
    WITHIN_8B_BLOCK = 1
    CROSSES_BOUNDARY = 2


class TagResult(IntEnum):
    MATCH = 0
    MISMATCH = 1


class S1Kill(IntEnum):
    NOT_KILLED = 0
    KILLED = 1


class WfiReq(IntEnum):
    LOW = 0
    HIGH = 1


class WfiSafe(IntEnum):
    LOW = 0
    HIGH = 1


class PendingState(IntEnum):
    NONE = 0
    PENDING = 1


class ReriValid(IntEnum):
    NO_EVENT = 0
    EVENT = 1


class ReriSource(IntEnum):
    ADDRESS_ERROR = 0
    DATA_ERROR = 1
    NONE = 2


class PaddrAlign(IntEnum):
    ALIGNED_64B = 0
    MISALIGNED = 1
    NOT_APPLICABLE = 2


def classify_merge_mask(mask: int) -> MergeMaskClass:
    """Classify the union mask of a candidate merge request (8-byte block)."""
    value = mask & 0xFF
    if value == 0:
        return MergeMaskClass.NON_CONTIGUOUS
    if value & (value - 1) == 0:
        return MergeMaskClass.SINGLE_BYTE
    if value in ALIGNED_PAIR_MASKS:
        return MergeMaskClass.ALIGNED_PAIR
    if value in ALIGNED_NIBBLE_MASKS:
        return MergeMaskClass.ALIGNED_NIBBLE
    if value == 0xFF:
        return MergeMaskClass.FULL_BLOCK
    return MergeMaskClass.NON_CONTIGUOUS


def classify_lsq_error(error: int, nderr: int) -> int:
    """Map observed io_lsq_resp_bits_error/nderr to a result-domain class."""
    error = int(bool(error))
    nderr = int(bool(nderr))
    if not error and not nderr:
        return int(LsqError.OK)
    if not error and nderr:
        return int(LsqError.NDERR)
    if error and not nderr:
        return int(LsqError.DERR)
    # Both flags set is not a legal result domain in the candidate contract;
    # pass a value outside all bins so it never creates credit.
    return 3


def classify_reri_source(valid: int, error_source_bit: int) -> ReriSource:
    """Map observed errorSource bit to the contract error source class."""
    if not valid:
        return ReriSource.NONE
    # Source RTL encodes errorSource = ~denied: 0=addressError, 1=dataError.
    return ReriSource.ADDRESS_ERROR if not error_source_bit else ReriSource.DATA_ERROR


def classify_paddr_alignment(valid: int, error_paddr: int) -> PaddrAlign:
    if not valid:
        return PaddrAlign.NOT_APPLICABLE
    return PaddrAlign.ALIGNED_64B if (error_paddr & 0x3F) == 0 else PaddrAlign.MISALIGNED


# ---------------------------------------------------------------------------
# Traceability metadata (exact checkpoint/requirement/scenario IDs)
# ---------------------------------------------------------------------------

GROUP_METADATA: dict[str, dict[str, str]] = {
    "buffer.accept": {
        "behavior_group": "G-BUFFER",
        "requirement": "Q-REQ-ACCEPT",
        "checkpoint": "C-REQ-ACCEPT",
        "scenarios": "S-ACCEPT-SINGLE, S-ACCEPT-SKID-BACKPRESSURE, S-ACCEPT-CONFLICT-REJECT",
        "observation": (
            "io_lsq_req_valid/io_lsq_req_ready handshake at rising edge with "
            "independent occupancy model and later idResp/resp outcome"
        ),
    },
    "buffer.merge": {
        "behavior_group": "G-BUFFER",
        "requirement": "Q-REQ-MERGE",
        "checkpoint": "C-REQ-MERGE",
        "scenarios": "S-MERGE-COMPAT, S-MERGE-INCOMPATIBLE, S-MERGE-BUSY-ALLOC-WAITSAME, S-ACCEPT-CONFLICT-REJECT",
        "observation": (
            "TL A handshake address/mask/data/opcode/source, LSQ resp count/id and "
            "independent entry merge/allocation decision state"
        ),
    },
    "buffer.idresp": {
        "behavior_group": "G-BUFFER",
        "requirement": "Q-REQ-IDRESP",
        "checkpoint": "C-REQ-IDRESP",
        "scenarios": "S-IDRESP-ALLOC-MERGE",
        "observation": (
            "io_lsq_idResp_valid pulse bits_mid/bits_sid/bits_is2lq at rising edge, "
            "cross-checked with later io_lsq_resp_bits_id; idResp.nc is OBS-IDRESP-NC gap"
        ),
    },
    "tl.issue": {
        "behavior_group": "G-ISSUE",
        "requirement": "Q-TL-ISSUE",
        "checkpoint": "C-TL-ISSUE",
        "scenarios": "S-ISSUE-FIELDS, S-ISSUE-SAME-BLOCK-WAIT, S-ISSUE-STATE-EXCLUDE",
        "observation": (
            "auto_client_out_a_valid && auto_client_out_a_ready handshake fields "
            "opcode/size/source/address/mask/data/user_memPageType_NC/user_memBackType_MM"
        ),
    },
    "outstanding": {
        "behavior_group": "G-ISSUE",
        "requirement": "Q-OUTSTANDING",
        "checkpoint": "C-OUTSTANDING",
        "scenarios": "S-OUTSTANDING-SERIAL, S-OUTSTANDING-CONCURRENT",
        "observation": (
            "independent in-flight count from A/D handshakes, D response source order "
            "and io_enableOutstanding level"
        ),
    },
    "tl.resp": {
        "behavior_group": "G-RESP",
        "requirement": "Q-TL-RESP",
        "checkpoint": "C-TL-RESP",
        "scenarios": "S-TLRESP-DATA-NORMAL, S-TLRESP-ERRORS, S-TLRESP-WAITSAME-CLEAR",
        "observation": (
            "auto_client_out_d_valid handshake bits_source/denied/corrupt/data and "
            "independent entry state; non-in-flight source is out-of-domain"
        ),
    },
    "lsq.resp": {
        "behavior_group": "G-RESP",
        "requirement": "Q-LSQ-RESP",
        "checkpoint": "C-LSQ-RESP",
        "scenarios": "S-LSQRESP-ORDER-BACKPRESSURE, S-LSQRESP-REUSE",
        "observation": (
            "io_lsq_resp_valid/io_lsq_resp_ready handshake bits_data/id/is2lq/error/nderr; "
            "nc/miss/replay/tag_error remain OBS-RESP-FIELDS gap"
        ),
    },
    "flush.trigger": {
        "behavior_group": "G-FLUSH",
        "requirement": "Q-FLUSH",
        "checkpoint": "C-FLUSH",
        "scenarios": "S-FLUSH-EXPLICIT, S-FLUSH-TAG-MISMATCH",
        "observation": (
            "io_flush_valid, forward s2Resp matchInvalid drain trigger and independent "
            "entry/skid occupancy model"
        ),
    },
    "flush.lifecycle": {
        "behavior_group": "G-FLUSH",
        "requirement": "Q-FLUSH",
        "checkpoint": "C-FLUSH",
        "scenarios": "S-FLUSH-EXPLICIT, S-FLUSH-TAG-MISMATCH",
        "observation": (
            "io_flush_empty, io_lsq_req_ready input gating and post-empty acceptance "
            "sampled at rising edges"
        ),
    },
    "forward": {
        "behavior_group": "G-FORWARD",
        "requirement": "Q-FORWARD",
        "checkpoint": "C-FORWARD",
        "scenarios": (
            "S-FORWARD-HIT-PARTIAL, S-FORWARD-MISS, S-FORWARD-TAG-MISMATCH, "
            "S-FORWARD-S1KILL, S-FORWARD-CROSS-MASK"
        ),
        "observation": (
            "io_forward_0..2 s0Req/s1Req/s1Kill and s2Resp_valid with "
            "forwardMask_0..15/forwardData_0..15/matchInvalid at the s2 window"
        ),
    },
    "wfi": {
        "behavior_group": "G-WFI",
        "requirement": "Q-WFI",
        "checkpoint": "C-WFI",
        "scenarios": "S-WFI-IDLE, S-WFI-PENDING, S-WFI-RELEASE",
        "observation": (
            "io_wfi_wfiReq/io_wfi_wfiSafe sampled each rising edge alongside the "
            "independent noPending/in-flight model"
        ),
    },
    "reri": {
        "behavior_group": "G-ERROR",
        "requirement": "Q-RERI",
        "checkpoint": "C-RERI",
        "scenarios": "S-RERI-STORE-ERROR, S-RERI-NO-EVENT",
        "observation": (
            "io_reriError_valid/bits_errorPaddr/severity/errorSource sampled at the "
            "D handshake together with D source/denied/corrupt"
        ),
    },
}

# Explicit stimulus / sampling phase / valid condition / comparison location
# mapping for each formal group (the "sampling entry" used by Monitor/checker).
SAMPLING_CONTRACT: dict[str, dict[str, str]] = {
    "buffer.accept": {
        "stimulus": "legal LSQ request sequences with valid/ready hold; empty, partial, full buffer and same-block conflict (S-ACCEPT-*)",
        "sampling_phase": "rising clock edge where io_lsq_req_valid=1; accepted iff io_lsq_req_ready=1 else stalled",
        "valid_condition": "candidate legal request fields held stable; out-of-domain requests are not sampled",
        "comparator": "checker C-REQ-ACCEPT: accepted request vs idResp/resp pairing and independent request history",
    },
    "buffer.merge": {
        "stimulus": "same/different-block partial-byte load/store sequences with compatible/incompatible attrs, busy old entry and same-tick contention",
        "sampling_phase": "request evaluation edge / TL A handshake and resp completion driven by the independent entry model",
        "valid_condition": "candidate legal request and existing valid entry state; union mask classified from old|new masks",
        "comparator": "checker C-REQ-MERGE: TL A mask/data/address/source and A/resp counts vs independent byte merge model",
    },
    "buffer.idresp": {
        "stimulus": "accepted allocation and merge requests with varied mid/sid and load/store commands (S-IDRESP-ALLOC-MERGE)",
        "sampling_phase": "rising clock edge with io_lsq_idResp_valid=1",
        "valid_condition": "exactly one idResp pulse per accepted e0_fire; idResp.nc not observable (OBS-IDRESP-NC gap)",
        "comparator": "checker C-REQ-IDRESP: mid/sid/is2lq vs independent request->entry mapping and later resp.id",
    },
    "tl.issue": {
        "stimulus": "single and backpressured load/store entries, four NC/MM combos, 1/2/4/8-byte masks, same-block wait exclusion (S-ISSUE-*)",
        "sampling_phase": "rising clock edge with auto_client_out_a_valid && auto_client_out_a_ready",
        "valid_condition": "entry eligible to send and A channel handshake occurs; stalled cycles recorded via stable-hold history",
        "comparator": "checker C-TL-ISSUE: raw A opcode/size/address/mask/data/source/user fields vs independent request model",
    },
    "outstanding": {
        "stimulus": "serial (enableOutstanding=0) and concurrent (enableOutstanding=1) multi-request sequences with varied D latency/order",
        "sampling_phase": "rising clock edge with auto_client_out_d_valid=1 (d_ready fixed 1), using in-flight count before the response",
        "valid_condition": "D source corresponds to an inside outstanding issued source (legal response domain)",
        "comparator": "checker C-OUTSTANDING/C-TL-RESP: in-flight count, source ownership, completion count vs state model",
    },
    "tl.resp": {
        "stimulus": "normal, denied, corrupt and corrupt+denied D responses for load/store, plus same-block waiting entries",
        "sampling_phase": "rising clock edge with auto_client_out_d_valid=1",
        "valid_condition": "source corresponds to an in-flight issued entry; non-in-flight source is out-of-domain and not sampled",
        "comparator": "checker C-TL-RESP: data/error/nderr/waitSame clear and subsequent LSQ resp fields vs truth table",
    },
    "lsq.resp": {
        "stimulus": "multiple waitReturn entries with io_lsq_resp_ready backpressure and release (S-LSQRESP-ORDER-BACKPRESSURE, S-LSQRESP-REUSE)",
        "sampling_phase": "rising clock edge while io_lsq_resp_valid=1; consumed iff io_lsq_resp_ready=1 else stalled",
        "valid_condition": "waitReturn entry selected and allowed by response handshake; nc/miss/replay/tag_error are OBS-RESP-FIELDS gap",
        "comparator": "checker C-LSQ-RESP: data/id/is2lq/error/nderr and exactly-once per-entry return obligation",
    },
    "flush.trigger": {
        "stimulus": "io_flush_valid with occupied entries/skid; forward tag mismatch on non-empty buffer plus empty-buffer control",
        "sampling_phase": "clock edge where explicit flush or tag-mismatch trigger is applied (drain_started) or empty-buffer mismatch is observed",
        "valid_condition": "legal trigger stimulus with independent occupancy/skid model; empty-buffer mismatch must not drain",
        "comparator": "checker C-FLUSH: drain start, empty condition, accepted request settlement and drain clear vs occupancy model",
    },
    "flush.lifecycle": {
        "stimulus": "drain until empty and atomic clear, then new request accepted after recovery",
        "sampling_phase": "rising edges during drain_active, empty_cleared, and post-empty recovery",
        "valid_condition": "drain/skid state derived from independent model and observed io_flush_empty/req ready",
        "comparator": "checker C-FLUSH: req_ready gating, io_flush_empty vs occupancy and recovery acceptance",
    },
    "forward": {
        "stimulus": "forward s0/s1/s2 requests on ports 0..2 with hit/miss/partial byte/cross-boundary/s1Kill/tag mismatch",
        "sampling_phase": "s2 response cycle after the fixed two-stage pipeline (observed or expected response window for killed requests)",
        "valid_condition": "legal forward pipeline timing; forwardData interpreted only with observed valid/mask",
        "comparator": "checker C-FORWARD: byte mask/data model, matchInvalid and drain causality vs independent store model",
    },
    "wfi": {
        "stimulus": "wfiReq idle rising, pending transaction, release and re-request windows (S-WFI-*)",
        "sampling_phase": "each rising clock edge during the scenario observation window",
        "valid_condition": "observed io_wfi_wfiReq/io_wfi_wfiSafe plus independent pending transaction state",
        "comparator": "checker C-WFI: one-cycle registered safe relation and absence of unexpected A/D/resp side effects",
    },
    "reri": {
        "stimulus": "store/load x denied/corrupt four-combination D responses with legal source (S-RERI-STORE-ERROR, S-RERI-NO-EVENT)",
        "sampling_phase": "rising clock edge with auto_client_out_d_valid=1 sampled on the same edge as io_reriError_valid/bits",
        "valid_condition": "D source corresponds to an in-flight entry; out-of-domain sources are not sampled",
        "comparator": "checker C-RERI: same-cycle valid, 64-byte aligned paddr, severity UEC, errorSource vs transaction record",
    },
}

DEFERRED_CHECKPOINTS: dict[str, dict[str, str]] = {
    "C-DUT-IDENTITY": {
        "behavior_group": "G-SCOPE",
        "requirement": "Q-DUT-IDENTITY",
        "reason": "static identity/fingerprint check; no dynamic functional bin",
    },
    "C-RESET": {
        "behavior_group": "G-RESET",
        "requirement": "Q-RESET",
        "reason": "Q-RESET open and S-RESET-* deferred; independent reset contract missing",
    },
    "C-LEGAL": {
        "behavior_group": "G-LEGAL",
        "requirement": "Q-LEGAL",
        "reason": "Q-LEGAL open; S-LEGAL-BOUNDARY gap and S-LEGAL-OOD-ISOLATED out-of-domain",
    },
}

FORMAL_CHECKPOINTS = tuple(
    dict.fromkeys(meta["checkpoint"] for meta in GROUP_METADATA.values())
)


def _group_description(key: str) -> str:
    meta = GROUP_METADATA[key]
    return (
        f"checkpoint={meta['checkpoint']} requirement={meta['requirement']} "
        f"behavior_group={meta['behavior_group']} scenarios={meta['scenarios']}; "
        f"observation={meta['observation']}"
    )


def _cmd_point() -> CoverPointDef:
    return CoverPointDef(
        "cmd",
        {"load_xrd": Bin.values(int(Cmd.LOAD)), "store_xwr": Bin.values(int(Cmd.STORE))},
        description="command class: load XRD vs store XWR (candidate legal domain)",
    )


# ---------------------------------------------------------------------------
# Formal cover group definitions
# ---------------------------------------------------------------------------

BUFFER_ACCEPT = CoverGroupDef(
    "buffer_accept",
    (
        _cmd_point(),
        CoverPointDef(
            "handshake",
            {"stalled": Bin.values(int(Handshake.STALLED)), "accepted": Bin.values(int(Handshake.ACCEPTED))},
            description="io_lsq_req_valid && io_lsq_req_ready accepted vs stalled",
        ),
        CoverPointDef(
            "occupancy_band",
            {"empty": Bin.values(0), "partial": Bin.range(1, 15), "full": Bin.values(16)},
            description="independent entry occupancy before the sampled request edge",
        ),
    ),
    crosses=(
        CrossDef(
            "cmd_x_handshake",
            ("cmd", "handshake"),
            description="load/store accepted or backpressured",
        ),
    ),
    description=_group_description("buffer.accept"),
)

BUFFER_MERGE = CoverGroupDef(
    "buffer_merge",
    (
        CoverPointDef(
            "decision",
            {
                "merged": Bin.values(int(MergeDecision.MERGED)),
                "alloc_new_block": Bin.values(int(MergeDecision.ALLOC_NEW_BLOCK)),
                "alloc_waitsame": Bin.values(int(MergeDecision.ALLOC_WAITSAME)),
                "rejected_conflict": Bin.values(int(MergeDecision.REJECTED_CONFLICT)),
            },
            description="independent merge/allocate/reject decision on same-block request",
        ),
        _cmd_point(),
        CoverPointDef(
            "mask_union",
            {
                "single_byte": Bin.values(int(MergeMaskClass.SINGLE_BYTE)),
                "aligned_pair": Bin.values(int(MergeMaskClass.ALIGNED_PAIR)),
                "aligned_nibble": Bin.values(int(MergeMaskClass.ALIGNED_NIBBLE)),
                "full_block": Bin.values(int(MergeMaskClass.FULL_BLOCK)),
                "non_contiguous": Bin.values(int(MergeMaskClass.NON_CONTIGUOUS)),
            },
            description="class of old/new mask union restricted to the 8-byte block",
        ),
        CoverPointDef(
            "relation",
            {
                "no_same_block": Bin.values(int(MergeRelation.NO_SAME_BLOCK)),
                "mergeable": Bin.values(int(MergeRelation.MERGEABLE)),
                "busy_inflight": Bin.values(int(MergeRelation.BUSY_INFLIGHT)),
                "busy_wait_return": Bin.values(int(MergeRelation.BUSY_WAIT_RETURN)),
                "same_tick_contention": Bin.values(int(MergeRelation.SAME_TICK_CONTENTION)),
                "incompatible_attr": Bin.values(int(MergeRelation.INCOMPATIBLE_ATTR)),
            },
            description="target entry relation derived from the independent entry model",
        ),
    ),
    crosses=(
        CrossDef(
            "decision_x_cmd",
            ("decision", "cmd"),
            description="merge decisions across load/store requests",
        ),
    ),
    description=_group_description("buffer.merge"),
)

BUFFER_IDRESP = CoverGroupDef(
    "buffer_idresp",
    (
        CoverPointDef(
            "origin",
            {"alloc": Bin.values(int(IdOrigin.ALLOC)), "merge": Bin.values(int(IdOrigin.MERGE))},
            description="idResp sid came from new allocation or merge",
        ),
        _cmd_point(),
        CoverPointDef(
            "sid_region",
            {"low": Bin.range(0, 7), "high": Bin.range(8, 15)},
            description="sampled io_lsq_idResp_bits_sid slot region",
        ),
        CoverPointDef(
            "mid_class",
            {"zero": Bin.values(0), "mid": Bin.range(1, 126), "max": Bin.values(127)},
            description="sampled io_lsq_idResp_bits_mid representative range",
        ),
        CoverPointDef(
            "is2lq_observed",
            {"false": Bin.values(0), "true": Bin.values(1)},
            description="sampled io_lsq_idResp_bits_is2lq output bit",
        ),
    ),
    crosses=(
        CrossDef(
            "origin_x_cmd",
            ("origin", "cmd"),
            description="allocation vs merge for load/store idResp",
        ),
    ),
    description=_group_description("buffer.idresp"),
)

TL_ISSUE = CoverGroupDef(
    "tl_issue",
    (
        _cmd_point(),
        CoverPointDef(
            "opcode_kind",
            {"get": Bin.values(int(OpcodeKind.GET)), "put": Bin.values(int(OpcodeKind.PUT))},
            description="observed TL A opcode classified as Get or Put",
        ),
        CoverPointDef(
            "size_code",
            {"bytes_1": Bin.values(0), "bytes_2": Bin.values(1), "bytes_4": Bin.values(2), "bytes_8": Bin.values(3)},
            description="observed auto_client_out_a_bits_size log2-byte encoding",
        ),
        CoverPointDef(
            "user_nc",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="observed auto_client_out_a_bits_user_memPageType_NC",
        ),
        CoverPointDef(
            "user_mm",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="observed auto_client_out_a_bits_user_memBackType_MM",
        ),
        CoverPointDef(
            "stall_before_issue",
            {"no_stall": Bin.values(0), "stalled": Bin.values(1)},
            description="whether A valid was held with ready=0 before this handshake",
        ),
        CoverPointDef(
            "source_region",
            {"low": Bin.range(0, 7), "high": Bin.range(8, 15)},
            description="observed auto_client_out_a_bits_source entry slot region",
        ),
    ),
    crosses=(
        CrossDef(
            "cmd_x_opcode",
            ("cmd", "opcode_kind"),
            include=(("load_xrd", "get"), ("store_xwr", "put")),
            description="load uses Get and store uses Put",
        ),
        CrossDef(
            "nc_x_mm",
            ("user_nc", "user_mm"),
            description="all four NC/MM user combinations",
        ),
        CrossDef(
            "cmd_x_size_code",
            ("cmd", "size_code"),
            description="load/store across 1/2/4/8-byte mask sizes",
        ),
    ),
    description=_group_description("tl.issue"),
)

OUTSTANDING = CoverGroupDef(
    "outstanding",
    (
        CoverPointDef(
            "mode",
            {"serial": Bin.values(int(OutstandingMode.SERIAL)), "concurrent": Bin.values(int(OutstandingMode.CONCURRENT))},
            description="io_enableOutstanding mode at sampled D handshake",
        ),
        CoverPointDef(
            "inflight_count",
            {"one": Bin.values(1), "two": Bin.values(2), "many": Bin.range(3, 16)},
            description="independent in-flight count including the responding request",
        ),
        CoverPointDef(
            "d_ordering",
            {"in_order": Bin.values(int(DOrdering.IN_ORDER)), "out_of_order": Bin.values(int(DOrdering.OUT_OF_ORDER))},
            description="D source matches oldest outstanding source or not",
        ),
    ),
    crosses=(
        CrossDef(
            "mode_x_ordering",
            ("mode", "d_ordering"),
            include=(
                ("serial", "in_order"),
                ("concurrent", "in_order"),
                ("concurrent", "out_of_order"),
            ),
            description="serial only in-order; concurrent in-order and out-of-order",
        ),
    ),
    description=_group_description("outstanding"),
)

TL_RESP = CoverGroupDef(
    "tl_resp",
    (
        _cmd_point(),
        CoverPointDef(
            "denied",
            {"no_denied": Bin.values(0), "denied": Bin.values(1)},
            description="observed auto_client_out_d_bits_denied",
        ),
        CoverPointDef(
            "corrupt",
            {"no_corrupt": Bin.values(0), "corrupt": Bin.values(1)},
            description="observed auto_client_out_d_bits_corrupt",
        ),
        CoverPointDef(
            "same_block_waiters",
            {"none": Bin.values(int(SameBlockWaiters.NONE)), "cleared": Bin.values(int(SameBlockWaiters.CLEARED))},
            description="whether D response cleared same-block waitSame entries in the independent model",
        ),
    ),
    crosses=(
        CrossDef(
            "cmd_x_denied_x_corrupt",
            ("cmd", "denied", "corrupt"),
            description="load/store x denied/corrupt four-combination truth table",
        ),
    ),
    description=_group_description("tl.resp"),
)

LSQ_RESP = CoverGroupDef(
    "lsq_resp",
    (
        _cmd_point(),
        CoverPointDef(
            "error_class",
            {
                "ok": Bin.values(int(LsqError.OK)),
                "nderr": Bin.values(int(LsqError.NDERR)),
                "derr": Bin.values(int(LsqError.DERR)),
            },
            description="observed io_lsq_resp_bits_error/nderr result domain",
        ),
        CoverPointDef(
            "channel_state",
            {"stalled": Bin.values(int(RespChannelState.STALLED)), "consumed": Bin.values(int(RespChannelState.CONSUMED))},
            description="resp.valid with ready=0 held vs ready=1 handshake",
        ),
        CoverPointDef(
            "waitreturn_count",
            {"one": Bin.values(1), "multiple": Bin.range(2, 16)},
            description="independent waitReturn entry count at sampled resp edge",
        ),
    ),
    crosses=(
        CrossDef(
            "cmd_x_error_class",
            ("cmd", "error_class"),
            description="load/store with ok/nderr/derr resp results",
        ),
    ),
    description=_group_description("lsq.resp"),
)

FLUSH_TRIGGER = CoverGroupDef(
    "flush_trigger",
    (
        CoverPointDef(
            "trigger",
            {"explicit": Bin.values(int(FlushTriggerKind.EXPLICIT)), "tag_mismatch": Bin.values(int(FlushTriggerKind.TAG_MISMATCH))},
            description="flush cause: io_flush_valid vs forward tag mismatch",
        ),
        CoverPointDef(
            "outcome",
            {"drain_started": Bin.values(int(FlushOutcome.DRAIN_STARTED)), "no_drain_empty": Bin.values(int(FlushOutcome.NO_DRAIN_EMPTY_BUFFER))},
            description="whether the observed trigger started drain or empty-buffer control did not",
        ),
        CoverPointDef(
            "content",
            {
                "entries_only": Bin.values(int(FlushContent.ENTRIES_ONLY)),
                "entries_and_skid": Bin.values(int(FlushContent.ENTRIES_AND_SKID)),
                "empty_buffer": Bin.values(int(FlushContent.EMPTY_BUFFER)),
            },
            description="independent buffer/skid occupancy at trigger",
        ),
    ),
    crosses=(
        CrossDef(
            "trigger_x_outcome",
            ("trigger", "outcome"),
            include=(
                ("explicit", "drain_started"),
                ("tag_mismatch", "drain_started"),
                ("tag_mismatch", "no_drain_empty"),
            ),
            description="explicit flush and non-empty tag mismatch drain; empty-buffer mismatch control",
        ),
    ),
    description=_group_description("flush.trigger"),
)

FLUSH_LIFECYCLE = CoverGroupDef(
    "flush_lifecycle",
    (
        CoverPointDef(
            "phase",
            {
                "drain_active": Bin.values(int(FlushPhase.DRAIN_ACTIVE)),
                "empty_cleared": Bin.values(int(FlushPhase.EMPTY_CLEARED)),
                "recovered": Bin.values(int(FlushPhase.RECOVERED)),
            },
            description="drain active, empty cleared, and post-empty new request accepted",
        ),
        CoverPointDef(
            "req_gate",
            {"accepting": Bin.values(int(GateState.ACCEPTING)), "blocked": Bin.values(int(GateState.BLOCKED))},
            description="observed io_lsq_req_ready gate while a new request is offered",
        ),
        CoverPointDef(
            "flush_empty",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="observed io_flush_empty output level",
        ),
    ),
    description=_group_description("flush.lifecycle"),
)

FORWARD = CoverGroupDef(
    "forward",
    (
        CoverPointDef(
            "port",
            {"port0": Bin.values(0), "port1": Bin.values(1), "port2": Bin.values(2)},
            description="forward port index 0..2",
        ),
        CoverPointDef(
            "match_kind",
            {
                "miss": Bin.values(int(ForwardMatchKind.MISS)),
                "hit_inflight": Bin.values(int(ForwardMatchKind.HIT_INFLIGHT)),
                "hit_wait_return": Bin.values(int(ForwardMatchKind.HIT_WAIT_RETURN)),
                # A waitSame new entry is only allocated together with a
                # same-block inflight old entry (canMergeSecondary false), so
                # any forward hit involving waitSame also matches the old entry
                # and is classified as hit_mixed.  The standalone wait_same bin
                # is unreachable under the candidate contract and is covered by
                # hit_mixed instead.
                "hit_mixed": Bin.values(int(ForwardMatchKind.HIT_MIXED)),
            },
            description="independent store match class (old inflight/waitReturn and new waitSame)",
        ),
        CoverPointDef(
            "mask_span",
            {
                "none": Bin.values(int(ForwardMaskSpan.NONE)),
                "within_block": Bin.values(int(ForwardMaskSpan.WITHIN_8B_BLOCK)),
                "crosses_boundary": Bin.values(int(ForwardMaskSpan.CROSSES_BOUNDARY)),
            },
            description="observed forwardMask byte span relative to 8-byte block boundaries",
        ),
        CoverPointDef(
            "tag_result",
            {"match": Bin.values(int(TagResult.MATCH)), "mismatch": Bin.values(int(TagResult.MISMATCH))},
            description="independent vaddr/paddr tag comparison result",
        ),
        CoverPointDef(
            "s1kill",
            {"not_killed": Bin.values(int(S1Kill.NOT_KILLED)), "killed": Bin.values(int(S1Kill.KILLED))},
            description="observed io_forward_<n>_s1Kill at the second pipeline stage",
        ),
        CoverPointDef(
            "match_invalid",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="observed io_forward_<n>_s2Resp_bits_matchInvalid at s2",
        ),
    ),
    crosses=(
        CrossDef(
            "tag_x_kill",
            ("tag_result", "s1kill"),
            include=(("match", "not_killed"), ("match", "killed"), ("mismatch", "not_killed")),
            description="matching request with/without kill and mismatching non-killed request",
        ),
    ),
    description=_group_description("forward"),
)

WFI = CoverGroupDef(
    "wfi",
    (
        CoverPointDef(
            "wfi_req",
            {"low": Bin.values(int(WfiReq.LOW)), "high": Bin.values(int(WfiReq.HIGH))},
            description="observed io_wfi_wfiReq level",
        ),
        CoverPointDef(
            "wfi_safe",
            {"low": Bin.values(int(WfiSafe.LOW)), "high": Bin.values(int(WfiSafe.HIGH))},
            description="observed io_wfi_wfiSafe registered output",
        ),
        CoverPointDef(
            "pending",
            {"none": Bin.values(int(PendingState.NONE)), "pending": Bin.values(int(PendingState.PENDING))},
            description="independent noPending/in-flight model state",
        ),
    ),
    crosses=(
        CrossDef(
            "req_safe_pending",
            ("wfi_req", "wfi_safe", "pending"),
            include=(
                ("low", "low", "none"),
                ("low", "high", "none"),
                ("low", "low", "pending"),
                ("high", "low", "none"),
                ("high", "high", "none"),
                ("high", "low", "pending"),
            ),
            description="WFI request/safe registered latency, release and pending-blocking states",
        ),
    ),
    description=_group_description("wfi"),
)

RERI = CoverGroupDef(
    "reri",
    (
        _cmd_point(),
        CoverPointDef(
            "denied",
            {"no_denied": Bin.values(0), "denied": Bin.values(1)},
            description="observed auto_client_out_d_bits_denied at event",
        ),
        CoverPointDef(
            "corrupt",
            {"no_corrupt": Bin.values(0), "corrupt": Bin.values(1)},
            description="observed auto_client_out_d_bits_corrupt at event",
        ),
        CoverPointDef(
            "reri_valid",
            {"no_event": Bin.values(int(ReriValid.NO_EVENT)), "event": Bin.values(int(ReriValid.EVENT))},
            description="observed io_reriError_valid at the D handshake",
        ),
        CoverPointDef(
            "error_source",
            {
                "address_error": Bin.values(int(ReriSource.ADDRESS_ERROR)),
                "data_error": Bin.values(int(ReriSource.DATA_ERROR)),
                "none": Bin.values(int(ReriSource.NONE)),
            },
            description="observed io_reriError_bits_errorSource class",
        ),
        CoverPointDef(
            "paddr_align",
            {
                "aligned_64b": Bin.values(int(PaddrAlign.ALIGNED_64B)),
                # Q-RERI requires errorPaddr aligned to a 64-byte block.  A
                # misaligned value is a contract violation checked directly by
                # the independent model (reri_error_paddr), not a reachable
                # coverage goal bin.
                "not_applicable": Bin.values(int(PaddrAlign.NOT_APPLICABLE)),
            },
            description="observed io_reriError_bits_errorPaddr low-6-bit alignment",
        ),
    ),
    crosses=(
        CrossDef(
            "cmd_x_denied_x_corrupt",
            ("cmd", "denied", "corrupt"),
            description="store/load x denied/corrupt error truth table",
        ),
        CrossDef(
            "cmd_x_valid",
            ("cmd", "reri_valid"),
            include=(("load_xrd", "no_event"), ("store_xwr", "no_event"), ("store_xwr", "event")),
            description="RERI event only for anomalous store; load and normal store are controls",
        ),
    ),
    description=_group_description("reri"),
)

FORMAL_GROUP_DEFS: dict[str, CoverGroupDef] = {
    "buffer.accept": BUFFER_ACCEPT,
    "buffer.merge": BUFFER_MERGE,
    "buffer.idresp": BUFFER_IDRESP,
    "tl.issue": TL_ISSUE,
    "outstanding": OUTSTANDING,
    "tl.resp": TL_RESP,
    "lsq.resp": LSQ_RESP,
    "flush.trigger": FLUSH_TRIGGER,
    "flush.lifecycle": FLUSH_LIFECYCLE,
    "forward": FORWARD,
    "wfi": WFI,
    "reri": RERI,
}

# Group -> UncacheCoverage sampler method name (actual sampling entry point).
SAMPLER_METHODS: dict[str, str] = {
    "buffer.accept": "sample_buffer_accept",
    "buffer.merge": "sample_buffer_merge",
    "buffer.idresp": "sample_buffer_idresp",
    "tl.issue": "sample_tl_issue",
    "outstanding": "sample_outstanding",
    "tl.resp": "sample_tl_resp",
    "lsq.resp": "sample_lsq_resp",
    "flush.trigger": "sample_flush_trigger",
    "flush.lifecycle": "sample_flush_lifecycle",
    "forward": "sample_forward",
    "wfi": "sample_wfi",
    "reri": "sample_reri",
}

# Auxiliary self-check group: capture=False only, never part of formal coverage.
AUX_SELFTEST_GROUP = CoverGroupDef(
    "coverage_probe",
    (
        CoverPointDef(
            "probe",
            {"zero": Bin.values(0), "one": Bin.values(1)},
            description="auxiliary capture=False sampling probe; not a DUT checkpoint",
        ),
    ),
    description="selftest-only group; must not appear in formal functional coverage",
)


def instantiate_formal_groups(*, capture: bool = True) -> dict[str, Any]:
    """Create the formal cover group instances (instance prefix `uncache.`)."""
    return {
        key: definition.instantiate(f"uncache.{key}", capture=capture)
        for key, definition in FORMAL_GROUP_DEFS.items()
    }


class UncacheCoverage:
    """Thin sampling facade consumed by the environment Monitor/checker.

    Every method takes already-observed port values and independent-model
    classifications; it performs no pin access and no expected-value
    calculation of its own beyond deterministic bin classification helpers.
    """

    def __init__(self, *, capture: bool = True) -> None:
        self.groups = instantiate_formal_groups(capture=capture)

    def group(self, key: str) -> Any:
        return self.groups[key]

    def sample_buffer_accept(self, *, cmd: int, accepted: bool, occupancy: int) -> None:
        self.groups["buffer.accept"].sample(
            {
                "cmd": int(cmd),
                "handshake": int(Handshake.ACCEPTED if accepted else Handshake.STALLED),
                "occupancy_band": int(occupancy),
            }
        )

    def sample_buffer_merge(
        self,
        *,
        decision: int,
        cmd: int,
        union_mask: int,
        relation: int,
    ) -> None:
        self.groups["buffer.merge"].sample(
            {
                "decision": int(decision),
                "cmd": int(cmd),
                "mask_union": int(classify_merge_mask(union_mask)),
                "relation": int(relation),
            }
        )

    def sample_buffer_idresp(
        self,
        *,
        origin: int,
        cmd: int,
        sid: int,
        mid: int,
        is2lq: int,
    ) -> None:
        self.groups["buffer.idresp"].sample(
            {
                "origin": int(origin),
                "cmd": int(cmd),
                "sid_region": int(sid) & 0xF,
                "mid_class": int(mid) & 0x7F,
                "is2lq_observed": int(bool(is2lq)),
            }
        )

    def sample_tl_issue(
        self,
        *,
        cmd: int,
        opcode_kind: int,
        size_code: int,
        nc: int,
        mm: int,
        stalled_before_issue: bool,
        source: int,
    ) -> None:
        self.groups["tl.issue"].sample(
            {
                "cmd": int(cmd),
                "opcode_kind": int(opcode_kind),
                "size_code": int(size_code),
                "user_nc": int(bool(nc)),
                "user_mm": int(bool(mm)),
                "stall_before_issue": int(bool(stalled_before_issue)),
                "source_region": int(source) & 0xF,
            }
        )

    def sample_outstanding(
        self,
        *,
        mode: int,
        inflight_count: int,
        d_ordering: int,
    ) -> None:
        self.groups["outstanding"].sample(
            {
                "mode": int(mode),
                "inflight_count": int(inflight_count),
                "d_ordering": int(d_ordering),
            }
        )

    def sample_tl_resp(
        self,
        *,
        cmd: int,
        denied: int,
        corrupt: int,
        same_block_waiters: int,
    ) -> None:
        self.groups["tl.resp"].sample(
            {
                "cmd": int(cmd),
                "denied": int(bool(denied)),
                "corrupt": int(bool(corrupt)),
                "same_block_waiters": int(same_block_waiters),
            }
        )

    def sample_lsq_resp(
        self,
        *,
        cmd: int,
        error: int,
        nderr: int,
        consumed: bool,
        waitreturn_count: int,
    ) -> None:
        self.groups["lsq.resp"].sample(
            {
                "cmd": int(cmd),
                "error_class": classify_lsq_error(error, nderr),
                "channel_state": int(RespChannelState.CONSUMED if consumed else RespChannelState.STALLED),
                "waitreturn_count": int(waitreturn_count),
            }
        )

    def sample_flush_trigger(
        self,
        *,
        trigger: int,
        outcome: int,
        content: int,
    ) -> None:
        self.groups["flush.trigger"].sample(
            {
                "trigger": int(trigger),
                "outcome": int(outcome),
                "content": int(content),
            }
        )

    def sample_flush_lifecycle(
        self,
        *,
        phase: int,
        req_gate: int,
        flush_empty: int,
    ) -> None:
        self.groups["flush.lifecycle"].sample(
            {
                "phase": int(phase),
                "req_gate": int(req_gate),
                "flush_empty": int(bool(flush_empty)),
            }
        )

    def sample_forward(
        self,
        *,
        port: int,
        match_kind: int,
        mask_span: int,
        tag_result: int,
        s1kill: int,
        match_invalid: int,
    ) -> None:
        self.groups["forward"].sample(
            {
                "port": int(port),
                "match_kind": int(match_kind),
                "mask_span": int(mask_span),
                "tag_result": int(tag_result),
                "s1kill": int(s1kill),
                "match_invalid": int(bool(match_invalid)),
            }
        )

    def sample_wfi(
        self,
        *,
        wfi_req: int,
        wfi_safe: int,
        pending: int,
    ) -> None:
        self.groups["wfi"].sample(
            {
                "wfi_req": int(bool(wfi_req)),
                "wfi_safe": int(bool(wfi_safe)),
                "pending": int(pending),
            }
        )

    def sample_reri(
        self,
        *,
        cmd: int,
        denied: int,
        corrupt: int,
        reri_valid: int,
        error_source_bit: int,
        error_paddr: int,
    ) -> None:
        valid = int(bool(reri_valid))
        self.groups["reri"].sample(
            {
                "cmd": int(cmd),
                "denied": int(bool(denied)),
                "corrupt": int(bool(corrupt)),
                "reri_valid": valid,
                "error_source": int(classify_reri_source(valid, error_source_bit)),
                "paddr_align": int(classify_paddr_alignment(valid, error_paddr)),
            }
        )
