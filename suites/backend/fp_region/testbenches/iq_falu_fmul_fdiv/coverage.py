"""Functional coverage model for the IssueQueueFaluFmulFdiv UT project.

Every formal group carries the checkpoint / requirement / behaviour-family IDs
from ``docs/spec/design/IssueQueueFaluFmulFdiv.md`` and
``docs/spec/verification/IssueQueueFaluFmulFdiv.md`` in its ``description``.

Design rule for the formal bins
-------------------------------
A formal bin is a *legally reachable observed event/field class*: either an
input event the dispatch/execute side may legally present, or an egress field
value the DUT actually produced in a case whose independent comparison was
evaluated.  Checker invariants ("never mismatch", "never violate") and
``fail``-cancel correctness are **not** encoded as bins: those are scored by the
test assertions (and by the known S-RESP-02 RTL FAIL), so a real design failure
stays a FAIL instead of silently becoming a missing coverage bin.  The local
invariants live in the ``capture=False`` ``SELFCHECK_GROUP``; the still-open
architecture semantics (``level``/``isFormer`` containment, timer->channel,
bypass encoding) live in ``capture=False`` characterisation groups.

Sampling contract
-----------------
Formal groups are instantiated with ``capture=True`` from a single process-wide
``Coverage`` facade in ``env`` and sampled by the tests only *after* the DUT
output for that event was read and asserted, so a bin means "legally exercised
and observed", not a bare declaration.  ``OpenCharacterization`` groups are
``capture=False`` and never enter the formal functional-coverage JSON.

This module does not import or drive the DUT.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroupDef, CoverPointDef

__all__ = [
    "CHECKPOINT_IDS",
    "COVERAGE_GROUPS",
    "Coverage",
    "GROUP_SAMPLING_PLAN",
    "OpenCharacterization",
    "SELFCHECK_GROUP",
    "group_definitions",
]


CHECKPOINT_IDS: tuple[str, ...] = (
    "C-ENQ",
    "C-ALLOC",
    "C-WAKE",
    "C-BYPASS-ENC",
    "C-ARB",
    "C-PAYLOAD",
    "C-RESP",
    "C-RESP-CHANNEL",
    "C-CANCEL",
    "C-FLUSH",
    "C-FLUSH-SEM",
    "C-RESET",
    "C-CAP",
    "C-OBS-FIELD",
)


GROUP_SAMPLING_PLAN: dict[str, dict[str, str]] = {
    "iq_enq": {
        "checkpoint": "C-ENQ",
        "stimulus": "legal single/dual/offered-on-flush enqueue after reset under the out_canAccept discipline",
        "phase": "accept rising edge for the offered pattern and out_validNum delta",
        "valid": "reset released; the offered request is width-legal and capacity-compliant",
        "comparison": "accepted history / occupancy delta and flush mask vs the observed snapshot",
    },
    "iq_alloc": {
        "checkpoint": "C-ALLOC",
        "stimulus": "legal fills giving fast free slots 0/1/2/>=3 and dual/single staging moves",
        "phase": "allocation edge observed through out_validNum / out_canAccept",
        "valid": "staging entries existed and no illegal over-capacity offer was made",
        "comparison": "independent free-slot count (18-fast) and occupancy conservation vs observation",
    },
    "iq_wakeup": {
        "checkpoint": "C-WAKE",
        "stimulus": "fpWbM4/fpWbM2/fpWbM2D1 single-port and multi-port pdest hits plus misses",
        "phase": "wakeup edge; readiness proven by the following egress issue or bounded no-issue",
        "valid": "entry valid and not flushed; wakeup ports stable",
        "comparison": "independent wakeup event set vs source readiness and later issue",
    },
    "iq_issue_arb": {
        "checkpoint": "C-ARB",
        "stimulus": "single/multiple ready candidates, in-group age order, same-edge enqueue",
        "phase": "issue edge for out_deq_0_valid and payload identity",
        "valid": "reset released; candidates ready and not blocked",
        "comparison": "independent age/priority model vs selected identity and one-per-cycle",
    },
    "iq_issue_payload": {
        "checkpoint": "C-PAYLOAD",
        "stimulus": "issued entries covering fuType[14]/[23] x latency boundaries",
        "phase": "same issue edge after combinational settle",
        "valid": "out_deq_0_valid=1",
        "comparison": "selected-entry input model vs every payload field, busy valid/bits, NonFixedLatFu",
    },
    "iq_response": {
        "checkpoint": "C-RESP",
        "stimulus": "success and fail offered on each channel to issued and un-issued targets",
        "phase": "response consumption edge and the following bounded window",
        "valid": "target issued (or deliberately un-issued for the negative class)",
        "comparison": "issue/response history vs observed occupancy effect and no duplicate release",
    },
    "iq_cancel": {
        "checkpoint": "C-CANCEL",
        "stimulus": "srcCancel, loadCancel (bypass source 4/5/6 delay 2), ex0FailLat1, same-edge wake+cancel",
        "phase": "cancel edge and the following bounded no-issue window",
        "valid": "entry valid; cancel inputs stable; source predicates evaluated from stimulus",
        "comparison": "independent affected-source set vs entry survival and issueability",
    },
    "iq_flush": {
        "checkpoint": "C-FLUSH",
        "stimulus": "flush tag matching resident entries at level/isFormer 0/1, both with and without same-cycle enqueue",
        "phase": "flush edge for the observed occupancy change and mask",
        "valid": "flush inputs stable; reset inactive; independent ROB tag set",
        "comparison": "tag set vs invalidated count and same-cycle enqueue mask",
    },
    "iq_reset": {
        "checkpoint": "C-RESET",
        "stimulus": "assert reset with 0/1/many in-flight entries, then release and enqueue on the first edge",
        "phase": "asynchronous reset level for combinational outputs; first edge after release",
        "valid": "reset driven high then released per the design contract",
        "comparison": "pre-reset live set vs zeroed outputs and first post-release accept/issue",
    },
    "iq_capacity": {
        "checkpoint": "C-CAP",
        "stimulus": "change occupancy through legal enqueue/issue/release across free 0/1/2 and >=3",
        "phase": "combinational settle of each validity change",
        "valid": "legal dispatch history; no over-capacity enqueue",
        "comparison": "staged+fast live-entry count vs out_validNum and out_canAccept threshold",
    },
    "iq_obs_field": {
        "checkpoint": "C-OBS-FIELD",
        "stimulus": "issue entries with srcType_0 low-3-bit patterns 000..111 and varied src12Rev/fuType",
        "phase": "same issue edge after combinational settle",
        "valid": "entry issued; mapping is inferred from the port contract, not an architecture oracle",
        "comparison": "port-declaration bit-mapping model vs gpRen/fpRen/vpRen, src12Rev, fmaSrc3 fields",
    },
}


_ENQ = CoverGroupDef(
    "iq_enq",
    (
        CoverPointDef(
            "enq_offer",
            {
                "idle": Bin.values(0),
                "slot0_only": Bin.values(1),
                "slot1_only": Bin.values(2),
                "dual_same_cycle": Bin.values(3),
            },
            description="C-ENQ R-ENQ-ACCEPT G-ENQ FP-ENQ-1/2: offered enqueue pattern",
        ),
        CoverPointDef(
            "flush_cycle",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-ENQ FP-ENQ-3 G-ENQ: enqueue offered on a flush cycle",
        ),
        CoverPointDef(
            "capacity_seen",
            {"blocked": Bin.values(0), "open": Bin.values(1)},
            description="C-ENQ/C-CAP R-ENQ-ACCEPT R-CAPACITY: out_canAccept seen at the offer",
        ),
        CoverPointDef(
            "accepted_delta",
            {"zero": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2)},
            description="C-ENQ FP-ENQ-1/2 G-ENQ: out_validNum increase for the offered requests",
        ),
    ),
    description="G-ENQ (R-ENQ-ACCEPT) checkpoint C-ENQ: single/dual accept, flush mask, capacity",
)

_ALLOC = CoverGroupDef(
    "iq_alloc",
    (
        CoverPointDef(
            "fast_free_before",
            {
                "free0": Bin.values(0),
                "free1": Bin.values(1),
                "free2": Bin.values(2),
                "free_ge3": Bin.range(3, 18),
            },
            description="C-ALLOC R-FAST-ALLOC G-ALLOC: free fast slots before allocation",
        ),
        CoverPointDef(
            "moved_count",
            {"none": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2)},
            description="C-ALLOC FP-ALLOC-2 G-ALLOC: staging entries moved into fast this cycle",
        ),
        CoverPointDef(
            "slot_released",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-ALLOC FP-ALLOC-3 G-ALLOC: staging slot released after the move",
        ),
    ),
    description="G-ALLOC (R-FAST-ALLOC) checkpoint C-ALLOC: free 0/1/2, dual move, slot release",
)

_WAKEUP = CoverGroupDef(
    "iq_wakeup",
    (
        CoverPointDef(
            "wake_group",
            {
                "none": Bin.values(0),
                "fpWbM4": Bin.values(1),
                "fpWbM2": Bin.values(2),
                "fpWbM2D1": Bin.values(3),
            },
            description="C-WAKE R-WAKEUP G-WAKEUP: write-back group that drove the event",
        ),
        CoverPointDef(
            "hit",
            {"miss": Bin.values(0), "hit": Bin.values(1)},
            description="C-WAKE FP-WAKE-3 G-WAKEUP: pdest matched a source psrc",
        ),
        CoverPointDef(
            "port_count",
            {"zero": Bin.values(0), "one": Bin.values(1), "multi": Bin.range(2, 7)},
            description="C-WAKE FP-WAKE-2 G-WAKEUP: simultaneously active wakeup ports",
        ),
        CoverPointDef(
            "target_source",
            {"src0": Bin.values(0), "src1": Bin.values(1), "src2": Bin.values(2),
             "none": Bin.values(3)},
            description="C-WAKE FP-WAKE-1 G-WAKEUP: source index woken by the event",
        ),
        CoverPointDef(
            "ready_after",
            {"still_unready": Bin.values(0), "ready": Bin.values(1)},
            description="C-WAKE FP-WAKE-1/3 G-WAKEUP: source readiness after the wakeup edge",
        ),
        CoverPointDef(
            "bypass_updated",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-WAKE R-BYPASS-ENC G-WAKEUP: bypass source traced from the hit port",
        ),
    ),
    description="G-WAKEUP (R-WAKEUP) checkpoint C-WAKE: M4/M2/M2D1 single and multi-port hits",
)

_ARB = CoverGroupDef(
    "iq_issue_arb",
    (
        CoverPointDef(
            "deq_valid",
            {"none": Bin.values(0), "issue": Bin.values(1)},
            description="C-ARB FP-ARB-1/3 G-ISSUE: out_deq_0_valid in the cycle",
        ),
        CoverPointDef(
            "candidate_count",
            {"none": Bin.values(0), "single": Bin.values(1), "multiple": Bin.range(2, 8)},
            description="C-ARB FP-ARB-1 G-ISSUE: number of simultaneously issue-ready candidates",
        ),
        CoverPointDef(
            "selection_is_oldest",
            {"single": Bin.values(0), "oldest": Bin.values(1)},
            description="C-ARB FP-ARB-2 G-ISSUE: selection agrees with the independent age model",
        ),
        CoverPointDef(
            "same_cycle_enq_issue",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-ARB S-ARB-05 G-ISSUE: enqueue and issue in the same cycle",
        ),
    ),
    description="G-ISSUE (R-ISSUE-ARB) checkpoint C-ARB: one-per-cycle, oldest, same-edge enqueue",
)

_PAYLOAD = CoverGroupDef(
    "iq_issue_payload",
    (
        CoverPointDef(
            "fu_type_bits",
            {
                "fl0_fl3_0": Bin.values(0),
                "fl4_1_fl23_0": Bin.values(1),
                "fl4_0_fl23_1": Bin.values(2),
                "fl4_1_fl23_1": Bin.values(3),
            },
            description="C-PAYLOAD FP-PAYLOAD-2/3 G-ISSUE: fuType[14] x fuType[23]",
        ),
        CoverPointDef(
            "latency_boundary",
            {"min": Bin.values(0), "mid": Bin.values(1), "max": Bin.values(2)},
            description="C-PAYLOAD S-PAYLOAD-02 G-ISSUE: latency 0 / mid / max boundary",
        ),
        CoverPointDef(
            "busy_valid",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-PAYLOAD FP-PAYLOAD-2 G-ISSUE: busy-table valid = canIssue & ~fuType[14]",
        ),
        CoverPointDef(
            "non_fixed_lat",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-PAYLOAD FP-PAYLOAD-3 G-ISSUE: NonFixedLatFu tracks fuType[23]",
        ),
        CoverPointDef(
            "payload_match",
            {"match": Bin.values(1)},
            description="C-PAYLOAD FP-PAYLOAD-1 G-ISSUE: egress bits equal the selected-entry model",
        ),
    ),
    description="G-ISSUE (R-ISSUE-PAYLOAD) checkpoint C-PAYLOAD: payload equality, busy table, NonFixedLatFu",
)

_RESPONSE = CoverGroupDef(
    "iq_response",
    (
        CoverPointDef(
            "channel",
            {"is0": Bin.values(0), "is1": Bin.values(1), "ex0": Bin.values(2), "ex1": Bin.values(3)},
            description="C-RESP R-RESP-COMPLETE G-RESPONSE: response channel exercised",
        ),
        CoverPointDef(
            "kind",
            {"success": Bin.values(0), "fail": Bin.values(1), "none": Bin.values(2)},
            description="C-RESP FP-RESP-1/2 G-RESPONSE: success / fail / no completion beat",
        ),
        CoverPointDef(
            "issued_match",
            {"not_issued": Bin.values(0), "issued": Bin.values(1)},
            description="C-RESP FP-RESP-3/S-RESP-03 G-RESPONSE: target was issued at response time",
        ),
        CoverPointDef(
            "timer_stage",
            {"t0": Bin.values(0), "t1": Bin.values(1), "t2": Bin.values(2), "t3_sat": Bin.values(3)},
            description="C-RESP FP-RESP-3 G-RESPONSE: issuedTimer 0..3 increment and saturation stage",
        ),
        CoverPointDef(
            "duplicate_release",
            {"no": Bin.values(0)},
            description="C-RESP S-RESP-03 G-RESPONSE: a released identity did not reappear",
        ),
    ),
    description="G-RESPONSE (R-RESP-COMPLETE) checkpoint C-RESP: success/fail, timer, no duplicate release",
)

_CANCEL = CoverGroupDef(
    "iq_cancel",
    (
        CoverPointDef(
            "cancel_kind",
            {
                "none": Bin.values(0),
                "src_cancel": Bin.values(1),
                "load_cancel": Bin.values(2),
                "ex0_fail_lat1": Bin.values(3),
                "wake_and_cancel": Bin.values(4),
            },
            description="C-CANCEL R-SRC-CANCEL G-CANCEL: source/load/ex0 cancel kind",
        ),
        CoverPointDef(
            "target_source",
            {"src0": Bin.values(0), "src1": Bin.values(1), "src2": Bin.values(2),
             "none": Bin.values(3)},
            description="C-CANCEL FP-CANCEL-1 FP-CANCEL-2/3 G-CANCEL: source index targeted by the cancel",
        ),
        CoverPointDef(
            "hit",
            {"miss": Bin.values(0), "hit": Bin.values(1)},
            description="C-CANCEL FP-CANCEL-2/3 G-CANCEL: cancel matched its bypass predicate",
        ),
        CoverPointDef(
            "entry_still_valid",
            {"valid": Bin.values(1)},
            description="C-CANCEL S-CANCEL-01/03 G-CANCEL: source-level cancel keeps the entry live",
        ),
    ),
    description="G-CANCEL (R-SRC-CANCEL) checkpoint C-CANCEL: src/load/ex0 cancel, per-source scope",
)

_FLUSH = CoverGroupDef(
    "iq_flush",
    (
        CoverPointDef(
            "flush_valid",
            {"idle": Bin.values(0), "active": Bin.values(1)},
            description="C-FLUSH R-FLUSH-OP G-FLUSH: flush asserted on the sampling edge",
        ),
        CoverPointDef(
            "flush_level",
            {"level0": Bin.values(0), "level1": Bin.values(1)},
            description="C-FLUSH FP-FLUSH-1 R-FLUSH-OP G-FLUSH: in_flush_bits_level value",
        ),
        CoverPointDef(
            "flush_is_former",
            {"normal": Bin.values(0), "former": Bin.values(1)},
            description="C-FLUSH R-FLUSH-OP G-FLUSH: in_flush_bits_robIdx_isFormer value",
        ),
        CoverPointDef(
            "same_cycle_enq",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-FLUSH FP-FLUSH-2 G-FLUSH: enqueue offered on the flush cycle",
        ),
    ),
    description="G-FLUSH (R-FLUSH-OP) checkpoint C-FLUSH: active/idle, level, isFormer, same-cycle enqueue",
)

_RESET = CoverGroupDef(
    "iq_reset",
    (
        CoverPointDef(
            "reset_active",
            {"released": Bin.values(0), "asserted": Bin.values(1)},
            description="C-RESET R-RESET G-RESET: asynchronous reset asserted during observation",
        ),
        CoverPointDef(
            "entries_before",
            {"empty": Bin.values(0), "one": Bin.values(1), "two_or_more": Bin.range(2, 20)},
            description="C-RESET S-RESET-01 G-RESET: in-flight entries present before reset",
        ),
        CoverPointDef(
            "deq_valid_during_reset",
            {"low": Bin.values(0)},
            description="C-RESET FP-RESET-1 G-RESET: out_deq_0_valid while reset asserted",
        ),
        CoverPointDef(
            "can_accept_during_reset",
            {"high": Bin.values(1)},
            description="C-RESET FP-RESET-1 G-RESET: out_canAccept while reset asserted",
        ),
        CoverPointDef(
            "valid_num_during_reset",
            {"zero": Bin.values(0)},
            description="C-RESET FP-RESET-1 G-RESET: out_validNum while reset asserted",
        ),
        CoverPointDef(
            "busy_valid_during_reset",
            {"low": Bin.values(0)},
            description="C-RESET FP-RESET-1 G-RESET: busy-table valid while reset asserted",
        ),
        CoverPointDef(
            "post_reset_accept",
            {"no": Bin.values(0), "yes": Bin.values(1)},
            description="C-RESET FP-RESET-2 G-RESET: first edge after release accepts enqueue",
        ),
    ),
    description="G-RESET (R-RESET) checkpoint C-RESET: async zeroing and post-release recovery",
)

_CAPACITY = CoverGroupDef(
    "iq_capacity",
    (
        CoverPointDef(
            "fast_free",
            {
                "free0": Bin.values(0),
                "free1": Bin.values(1),
                "free2": Bin.values(2),
                "free_ge3": Bin.range(3, 18),
            },
            description="C-CAP R-CAPACITY G-CAPACITY: fast free slots (0/1/2 boundary)",
        ),
        CoverPointDef(
            "can_accept",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-CAP FP-CAP-1 G-CAPACITY: out_canAccept = (fast free >= 2)",
        ),
        CoverPointDef(
            "valid_num",
            {"zero": Bin.values(0), "mid": Bin.range(1, 19)},
            description="C-CAP FP-CAP-2 G-CAPACITY: out_validNum boundary 0 / legally reachable mid",
        ),
    ),
    description="G-CAPACITY (R-CAPACITY) checkpoint C-CAP: free-slot threshold and occupancy total",
)

_OBS_FIELD = CoverGroupDef(
    "iq_obs_field",
    (
        CoverPointDef(
            "src_type_low3",
            {
                "t000": Bin.values(0),
                "t001": Bin.values(1),
                "t010": Bin.values(2),
                "t011": Bin.values(3),
                "t100": Bin.values(4),
                "t101": Bin.values(5),
                "t110": Bin.values(6),
                "t111": Bin.values(7),
            },
            description="C-OBS-FIELD R-OBS-FIELD G-OBS FP-OBS-1: srcType[0..2] bit pattern (inferred mapping)",
        ),
        CoverPointDef(
            "gp_ren",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-OBS-FIELD FP-OBS-1 G-OBS: out_deq_0_bits_gpRen_0 for the issued source",
        ),
        CoverPointDef(
            "fp_ren",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-OBS-FIELD FP-OBS-1 G-OBS: out_deq_0_bits_fpRen_0 for the issued source",
        ),
        CoverPointDef(
            "vp_ren",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-OBS-FIELD FP-OBS-1 G-OBS: out_deq_0_bits_vpRen_0 for the issued source",
        ),
        CoverPointDef(
            "src12_rev",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-OBS-FIELD FP-OBS-1 G-OBS: src12Rev pass-through on egress",
        ),
        CoverPointDef(
            "mapping_match",
            {"match": Bin.values(1)},
            description="C-OBS-FIELD FP-OBS-1 G-OBS: read-enable bits match the inferred srcType model",
        ),
    ),
    description=(
        "G-OBS (R-OBS-FIELD) checkpoint C-OBS-FIELD: srcType mapping and src12Rev (inferred); "
        "fmaSrc3Wait/fmaSrc3LoadM4 semantics stay OPEN-OBS-01 and are not formal bins"
    ),
)

COVERAGE_GROUPS: tuple[CoverGroupDef, ...] = (
    _ENQ,
    _ALLOC,
    _WAKEUP,
    _ARB,
    _PAYLOAD,
    _RESPONSE,
    _CANCEL,
    _FLUSH,
    _RESET,
    _CAPACITY,
    _OBS_FIELD,
)

SELFCHECK_GROUP = CoverGroupDef(
    "iq_selfcheck",
    (
        CoverPointDef(
            "occupancy_model",
            {"consistent": Bin.values(1)},
            description="C-CAP differential self-check: monitor occupancy model vs out_validNum",
        ),
        CoverPointDef(
            "no_duplicate_issue",
            {"clean": Bin.values(1)},
            description="C-ARB/C-RESP differential self-check: an issued/released identity never reappears",
        ),
        CoverPointDef(
            "reset_zeroing",
            {"clean": Bin.values(1)},
            description="C-RESET differential self-check: reset outputs are all zeroed",
        ),
        CoverPointDef(
            "capacity_relation",
            {"consistent": Bin.values(1)},
            description="C-CAP differential self-check: out_canAccept == (fast free >= 2)",
        ),
        CoverPointDef(
            "alloc_conserved",
            {"conserved": Bin.values(1)},
            description="C-ALLOC differential self-check: occupancy conserved across slot->fast move",
        ),
    ),
    goal=100.0,
    description="Auxiliary capture=False self-check groups; local assertions only, not formal coverage",
)


def group_definitions() -> tuple[CoverGroupDef, ...]:
    """Return the formal functional coverage group definitions."""

    return COVERAGE_GROUPS


class Coverage:
    """Formal functional coverage facade sampled by the scenario tests."""

    def __init__(self, *, instance_prefix: str = "iq", capture: bool = True) -> None:
        self.instance_prefix = instance_prefix
        self._groups = {
            definition.name: definition.instantiate(
                f"{instance_prefix}.{definition.name}", capture=capture
            )
            for definition in COVERAGE_GROUPS
        }

    def groups(self) -> tuple[Any, ...]:
        return tuple(self._groups.values())

    def group(self, name: str) -> Any:
        return self._groups[name]

    def _sample(self, name: str, fields: Mapping[str, Any]) -> Any:
        return self._groups[name].sample(dict(fields))

    def sample_enq(self, fields: Mapping[str, Any]) -> Any:
        return self._sample("iq_enq", fields)

    def sample_alloc(self, fields: Mapping[str, Any]) -> Any:
        return self._sample("iq_alloc", fields)

    def sample_wakeup(self, fields: Mapping[str, Any]) -> Any:
        return self._sample("iq_wakeup", fields)

    def sample_issue_arb(self, fields: Mapping[str, Any]) -> Any:
        return self._sample("iq_issue_arb", fields)

    def sample_issue_payload(self, fields: Mapping[str, Any]) -> Any:
        return self._sample("iq_issue_payload", fields)

    def sample_response(self, fields: Mapping[str, Any]) -> Any:
        return self._sample("iq_response", fields)

    def sample_cancel(self, fields: Mapping[str, Any]) -> Any:
        return self._sample("iq_cancel", fields)

    def sample_flush(self, fields: Mapping[str, Any]) -> Any:
        return self._sample("iq_flush", fields)

    def sample_reset(self, fields: Mapping[str, Any]) -> Any:
        return self._sample("iq_reset", fields)

    def sample_capacity(self, fields: Mapping[str, Any]) -> Any:
        return self._sample("iq_capacity", fields)

    def sample_obs_field(self, fields: Mapping[str, Any]) -> Any:
        return self._sample("iq_obs_field", fields)

    def report(self) -> dict[str, Any]:
        return {name: group.report() for name, group in self._groups.items()}


class OpenCharacterization:
    """Observation-only model for still-open semantics (never formal coverage)."""

    def __init__(self, *, instance_prefix: str = "iq.open") -> None:
        self._groups = {
            "iq_open_bypass_enc": CoverGroupDef(
                "iq_open_bypass_enc",
                (
                    CoverPointDef(
                        "source_index",
                        {
                            "s0": Bin.values(0), "s1": Bin.values(1), "s2": Bin.values(2),
                            "s3": Bin.values(3), "load4": Bin.values(4),
                            "load5": Bin.values(5), "load6": Bin.values(6),
                        },
                        description="C-BYPASS-ENC OPEN-BYPASS-01: bypassSource_idx characterisation",
                    ),
                    CoverPointDef(
                        "bypass_delay",
                        {"d0": Bin.values(0), "d1": Bin.values(1), "d2": Bin.values(2)},
                        description="C-BYPASS-ENC OPEN-BYPASS-01: bypassDelay characterisation",
                    ),
                ),
                description="C-BYPASS-ENC OPEN-BYPASS-01: characterisation only, not proven",
            ).instantiate(f"{instance_prefix}.bypass_enc", capture=False),
            "iq_open_resp_channel": CoverGroupDef(
                "iq_open_resp_channel",
                (
                    CoverPointDef(
                        "timer_to_channel",
                        {
                            "t0_is0": Bin.values(0), "t1_is1": Bin.values(1),
                            "t2_ex0": Bin.values(2), "t3_ex1": Bin.values(3),
                            "other": Bin.values(4),
                        },
                        description="C-RESP-CHANNEL OPEN-RESP-01: issuedTimer-to-channel characterisation",
                    ),
                ),
                description="C-RESP-CHANNEL OPEN-RESP-01: characterisation only, not proven",
            ).instantiate(f"{instance_prefix}.resp_channel", capture=False),
            "iq_open_flush_sem": CoverGroupDef(
                "iq_open_flush_sem",
                (
                    CoverPointDef(
                        "level_is_former",
                        {
                            "l0_nf": Bin.values(0), "l0_f": Bin.values(1),
                            "l1_nf": Bin.values(2), "l1_f": Bin.values(3),
                        },
                        description="C-FLUSH-SEM OPEN-FLUSH-01: level x isFormer characterisation",
                    ),
                ),
                description="C-FLUSH-SEM OPEN-FLUSH-01: characterisation only, not proven",
            ).instantiate(f"{instance_prefix}.flush_sem", capture=False),
        }

    def groups(self) -> tuple[Any, ...]:
        return tuple(self._groups.values())

    def sample_bypass_enc(self, fields: Mapping[str, Any]) -> Any:
        return self._groups["iq_open_bypass_enc"].sample(dict(fields))

    def sample_resp_channel(self, fields: Mapping[str, Any]) -> Any:
        return self._groups["iq_open_resp_channel"].sample(dict(fields))

    def sample_flush_sem(self, fields: Mapping[str, Any]) -> Any:
        return self._groups["iq_open_flush_sem"].sample(dict(fields))

    def report(self) -> dict[str, Any]:
        return {name: group.report() for name, group in self._groups.items()}
