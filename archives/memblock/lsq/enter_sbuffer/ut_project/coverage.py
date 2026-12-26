"""Functional coverage model for EnterSbufferQueue.

The model mirrors the nine behavior groups in docs/spec/design/EnterSbufferQueue.md
and maps every group/point to requirement, checkpoint and planned scenario IDs from
docs/spec/verification/EnterSbufferQueue.md.

Sampling policy:
- Formal groups are instantiated with capture=True and are meant to be sampled from
  the unique transaction observation/consumption path in the environment. They are
  supplied to the native Toffee managed runner so the functional coverage JSON
  contains the formal group counts.
- Auxiliary self-check groups use capture=False so local checks can sample and call
  report() without polluting formal coverage.
- A bin hit is only an observation-count record; it never replaces an independent
  comparison or changes a scenario result to PASS.
"""

from __future__ import annotations

from typing import Any, Mapping

from toffee import Bin, CoverGroup, CoverGroupDef, CoverPointDef, CrossDef


# ---------------------------------------------------------------------------
# G-RESET: reset clears queued state and old consumption obligations
# ---------------------------------------------------------------------------
RESET = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset_context",
            {
                "idle": Bin.values(0),
                "outstanding_one": Bin.values(1),
                "outstanding_two": Bin.values(2),
            },
            description="C-RESET R-RESET-STATE: reset applied with 0/1/2 queued requests",
        ),
        CoverPointDef(
            "old_uid_result",
            {
                "not_applicable": Bin.values(0),
                "aborted_no_output": Bin.values(1),
                "aborted_no_credit": Bin.values(2),
            },
            description="C-RESET R-RESET-STATE: old UID has no output and no credit after reset",
        ),
        CoverPointDef(
            "post_reset_progress",
            {
                "new_uid_accepted": Bin.values(0),
                "new_uid_completed": Bin.values(1),
            },
            description="C-RESET R-RESET-STATE: a new UID can be accepted and completed after reset",
        ),
        CoverPointDef(
            "edge_observation",
            {
                "asserted_outside_edge": Bin.values(0),
                "asserted_near_edge": Bin.values(1),
                "released_outside_edge": Bin.values(2),
                "released_near_edge": Bin.values(3),
            },
            description="C-RESET-EDGE R-RESET-EDGE: observed reset assert/release phase",
        ),
        CoverPointDef(
            "data_lane_observation",
            {
                "valid_lane_compared": Bin.values(0),
                "invalid_lane_open": Bin.values(1),
            },
            description="C-RESET-DATA R-RESET-DATA-OPEN: valid lane compared, invalid lane kept open",
        ),
    ),
    description=(
        "G-RESET; requirements: R-RESET-STATE, R-RESET-EDGE, R-RESET-DATA-OPEN; "
        "checkpoints: C-RESET, C-RESET-EDGE, C-RESET-DATA; "
        "scenarios: S-RESET-IDLE, S-RESET-OUTSTANDING, S-RESET-EDGE, S-RESET-DATA; "
        "observed ports: io_empty, io_toSbuffer_req_0/1_valid, "
        "io_fromDeqModule_0/1_ready, io_deqPtrMove_0/1"
    ),
)


# ---------------------------------------------------------------------------
# G-ADMIT: legal prefix input, capacity ready and acceptance
# ---------------------------------------------------------------------------
ADMIT = CoverGroupDef(
    "admit",
    (
        CoverPointDef(
            "occupancy_before",
            {"n0": Bin.values(0), "n1": Bin.values(1), "n2": Bin.values(2)},
            description="C-ADMIT R-ADMIT-READY: old queue occupancy n=0/1/2",
        ),
        CoverPointDef(
            "out_fire_count",
            {"d0": Bin.values(0), "d1": Bin.values(1), "d2": Bin.values(2)},
            description="C-ADMIT R-ADMIT-READY: actual output fire count d=0/1/2 in the cycle",
        ),
        CoverPointDef(
            "ready_pair",
            {
                "both_low": Bin.values(0),
                "lane0_only": Bin.values(1),
                "both_high": Bin.values(3),
            },
            description=(
                "C-ADMIT R-ADMIT-READY: input ready pair readiness0 | readiness1<<1 "
                "with lane1 gated by lane0"
            ),
        ),
        CoverPointDef(
            "accept_count",
            {"a0": Bin.values(0), "a1": Bin.values(1), "a2": Bin.values(2)},
            description="C-ADMIT-ACCEPT R-ADMIT-ACCEPT: accepted lane count in the cycle",
        ),
        CoverPointDef(
            "admit_case",
            {
                "blocked": Bin.values(0),
                "single_lane0": Bin.values(1),
                "dual_lanes": Bin.values(2),
                "partial_lane0_only": Bin.values(3),
                "unaccepted_retry": Bin.values(4),
            },
            description="C-ADMIT-ACCEPT R-ADMIT-ACCEPT: single/dual/partial/blocked admission",
        ),
        CoverPointDef(
            "domain_event",
            {
                "legal_prefix_accepted": Bin.values(0),
                "illegal_valid_prefix_rejected": Bin.values(1),
                "illegal_ready_prefix_rejected": Bin.values(2),
                "overwide_payload_rejected": Bin.values(3),
            },
            description="C-DOMAIN-STATIC R-DOMAIN-LEGAL: static input-domain acceptance/rejection",
        ),
    ),
    crosses=(
        CrossDef(
            "occupancy_by_fire",
            ("occupancy_before", "out_fire_count"),
            include=(
                ("n0", "d0"),
                ("n1", "d0"),
                ("n1", "d1"),
                ("n2", "d0"),
                ("n2", "d1"),
                ("n2", "d2"),
            ),
            description="C-ADMIT R-ADMIT-READY: capacity 2-n+d combinations for legal outputs",
        ),
    ),
    description=(
        "G-ADMIT; requirements: R-DOMAIN-LEGAL, R-ADMIT-READY, R-ADMIT-ACCEPT; "
        "checkpoints: C-DOMAIN-STATIC, C-ADMIT, C-ADMIT-ACCEPT; "
        "scenarios: S-DOMAIN-STATIC, S-ADMIT-READY, S-ADMIT-SINGLE, S-ADMIT-DUAL, "
        "S-ADMIT-PARTIAL, S-ADMIT-BLOCKED; observed ports: "
        "io_fromDeqModule_0/1_valid, io_fromDeqModule_0/1_ready, "
        "io_toSbuffer_req_0/1_valid, io_toSbuffer_req_0/1_ready"
    ),
)


# ---------------------------------------------------------------------------
# G-ORDER: FIFO ordering, lane compaction, no bypass and empty flag
# ---------------------------------------------------------------------------
ORDER = CoverGroupDef(
    "order",
    (
        CoverPointDef(
            "order_event",
            {
                "single_visible": Bin.values(0),
                "dual_visible": Bin.values(1),
                "compact_old_second_to_lane0": Bin.values(2),
                "fifo_three_wrap": Bin.values(3),
                "drain_to_empty": Bin.values(4),
            },
            description="C-ORDER/C-COMPACT R-ORDER-FIFO/R-ORDER-COMPACT: ordering and compaction",
        ),
        CoverPointDef(
            "queue_length",
            {"len0": Bin.values(0), "len1": Bin.values(1), "len2": Bin.values(2)},
            description="C-EMPTY R-ORDER-EMPTY: independent model queue length",
        ),
        CoverPointDef(
            "empty",
            {"low": Bin.values(0), "high": Bin.values(1)},
            description="C-EMPTY R-ORDER-EMPTY: io_empty matches independent queue length",
        ),
        CoverPointDef(
            "no_bypass",
            {
                "empty_accept_edge_only": Bin.values(0),
                "full_reuse_old_payload": Bin.values(1),
                "new_payload_next_cycle": Bin.values(2),
            },
            description="C-NO-BYPASS R-ORDER-NO-BYPASS: new payload visible only after clock edge",
        ),
    ),
    crosses=(
        CrossDef(
            "empty_by_length",
            ("queue_length", "empty"),
            include=(("len0", "high"), ("len1", "low"), ("len2", "low")),
            description="C-EMPTY R-ORDER-EMPTY: io_empty is high only for an empty queue",
        ),
    ),
    description=(
        "G-ORDER; requirements: R-ORDER-FIFO, R-ORDER-COMPACT, R-ORDER-NO-BYPASS, "
        "R-ORDER-EMPTY; checkpoints: C-ORDER, C-COMPACT, C-NO-BYPASS, C-EMPTY; "
        "scenarios: S-ORDER-FIFO, S-ORDER-COMPACT, S-ORDER-NO-BYPASS, S-ORDER-EMPTY; "
        "observed ports: io_toSbuffer_req_0/1_valid, payload, io_empty"
    ),
)


# ---------------------------------------------------------------------------
# G-HOLD: backpressure hold, stability, delayed consumption
# ---------------------------------------------------------------------------
HOLD = CoverGroupDef(
    "hold",
    (
        CoverPointDef(
            "hold_depth",
            {"single_entry": Bin.values(0), "dual_entry": Bin.values(1)},
            description="C-HOLD R-HOLD-BACKPRESSURE: backpressure applied to one or two entries",
        ),
        CoverPointDef(
            "hold_cycles",
            {
                "one": Bin.values(1),
                "two": Bin.values(2),
                "three_plus": Bin.range(3, 1_000_000),
            },
            description="C-HOLD R-HOLD-BACKPRESSURE: duration of output backpressure",
        ),
        CoverPointDef(
            "hold_state",
            {
                "stable_single": Bin.values(0),
                "stable_dual": Bin.values(1),
                "no_consume_pulse": Bin.values(2),
                "resumed_consumed_once": Bin.values(3),
            },
            description="C-HOLD R-HOLD-BACKPRESSURE: stable payload and no early consumption",
        ),
        CoverPointDef(
            "resume_pattern",
            {
                "lane0_then_lane1": Bin.values(0),
                "same_cycle_both": Bin.values(1),
            },
            description="C-HOLD R-HOLD-BACKPRESSURE: legal consumption resume pattern",
        ),
    ),
    description=(
        "G-HOLD; requirement: R-HOLD-BACKPRESSURE; checkpoint: C-HOLD; "
        "scenario: S-HOLD-BACKPRESSURE; observed ports: io_toSbuffer_req_0/1_valid, "
        "payload, io_toSbuffer_req_0/1_ready, io_deqPtrMove_0/1"
    ),
)


# ---------------------------------------------------------------------------
# G-REUSE: same-cycle slot reuse and full-queue blocking
# ---------------------------------------------------------------------------
REUSE = CoverGroupDef(
    "reuse",
    (
        CoverPointDef(
            "reuse_form",
            {
                "one_to_one": Bin.values(0),
                "two_to_two": Bin.values(1),
                "one_to_two": Bin.values(2),
                "two_to_one": Bin.values(3),
            },
            description="C-REUSE R-REUSE-CAPACITY: same-cycle accept/consume combinations",
        ),
        CoverPointDef(
            "full_block_fire",
            {
                "d0_blocked": Bin.values(0),
                "d1_one_slot": Bin.values(1),
                "d2_two_slots": Bin.values(2),
            },
            description="C-REUSE-FULL R-REUSE-FULL-BLOCK: full queue with 0/1/2 output fires",
        ),
        CoverPointDef(
            "isolation_check",
            {
                "old_payload_on_cycle": Bin.values(0),
                "new_payload_next_cycle": Bin.values(1),
                "ledger_conserved": Bin.values(2),
            },
            description="C-REUSE R-REUSE-CAPACITY: old/new UID payload isolation and ledger",
        ),
        CoverPointDef(
            "reuse_credit_context",
            {
                "old_true_new_false": Bin.values(0),
                "old_false_new_true": Bin.values(1),
            },
            description="C-CREDIT-SAME-CYCLE R-CREDIT-SAME-CYCLE: old/new credit combinations",
        ),
    ),
    description=(
        "G-REUSE; requirements: R-REUSE-CAPACITY, R-REUSE-FULL-BLOCK, "
        "R-CREDIT-SAME-CYCLE; checkpoints: C-REUSE, C-REUSE-FULL, "
        "C-CREDIT-SAME-CYCLE; scenarios: S-REUSE-ONE-ONE, S-REUSE-TWO-TWO, "
        "S-REUSE-ONE-TWO, S-REUSE-TWO-ONE, S-REUSE-FULL; observed ports: "
        "io_fromDeqModule_0/1_ready, input handshake, old output payload, next-cycle queue"
    ),
)


# ---------------------------------------------------------------------------
# G-CREDIT: credit preservation, split pair and same-cycle isolation
# ---------------------------------------------------------------------------
CREDIT = CoverGroupDef(
    "credit",
    (
        CoverPointDef(
            "credit_value",
            {"credit_false": Bin.values(0), "credit_true": Bin.values(1)},
            description="C-CREDIT R-CREDIT-PRESERVE: saved request credit value",
        ),
        CoverPointDef(
            "fire",
            {"no_fire": Bin.values(0), "fire": Bin.values(1)},
            description="C-CREDIT R-CREDIT-PRESERVE: output handshake in the cycle",
        ),
        CoverPointDef(
            "credit_event",
            {
                "lane0_credit_false": Bin.values(0),
                "lane0_credit_true": Bin.values(1),
                "lane1_fixed_true": Bin.values(2),
                "backpressure_no_pulse": Bin.values(3),
                "invalid_no_pulse": Bin.values(4),
            },
            description="C-CREDIT R-CREDIT-PRESERVE: credit source and pulse-gating paths",
        ),
        CoverPointDef(
            "split_case",
            {
                "split_pair": Bin.values(0),
                "split_separate": Bin.values(1),
                "zero_credit": Bin.values(2),
            },
            description="C-CREDIT-SPLIT R-CREDIT-SPLIT: half-write credit distribution cases",
        ),
        CoverPointDef(
            "same_cycle_case",
            {
                "old_true_new_false": Bin.values(0),
                "old_false_new_true": Bin.values(1),
                "old_pulse_uses_old": Bin.values(2),
                "new_pulse_next_cycle": Bin.values(3),
            },
            description="C-CREDIT-SAME-CYCLE R-CREDIT-SAME-CYCLE: old/new credit boundary",
        ),
        CoverPointDef(
            "pulse_total",
            {"zero": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2)},
            description="C-CREDIT R-CREDIT-PRESERVE: total consumption pulses for the request",
        ),
        CoverPointDef(
            "credit_path",
            {
                "preserved_through_hold": Bin.values(0),
                "compacted": Bin.values(1),
                "slot_reuse": Bin.values(2),
            },
            description="C-CREDIT R-CREDIT-PRESERVE: credit follows request history",
        ),
    ),
    crosses=(
        CrossDef(
            "fire_by_credit",
            ("fire", "credit_value"),
            include=(
                ("no_fire", "credit_false"),
                ("no_fire", "credit_true"),
                ("fire", "credit_false"),
                ("fire", "credit_true"),
            ),
            description="C-CREDIT R-CREDIT-PRESERVE: pulse is gated by fire and request credit",
        ),
    ),
    description=(
        "G-CREDIT; requirements: R-CREDIT-PRESERVE, R-CREDIT-SPLIT, "
        "R-CREDIT-SAME-CYCLE; checkpoints: C-CREDIT, C-CREDIT-SPLIT, "
        "C-CREDIT-SAME-CYCLE; scenarios: S-CREDIT-PRESERVE, S-CREDIT-SPLIT-PAIR, "
        "S-CREDIT-SPLIT-SEPARATE, S-CREDIT-ZERO, S-CREDIT-SAME-CYCLE; observed ports: "
        "io_fromDeqModule_0_bits_deqPtrMove, output fire, io_deqPtrMove_0/1"
    ),
)


# ---------------------------------------------------------------------------
# G-PAYLOAD: full-width field preservation across storage/lane/rotation
# ---------------------------------------------------------------------------
PAYLOAD = CoverGroupDef(
    "payload",
    (
        CoverPointDef(
            "field_mode",
            {
                "all_zero": Bin.values(0),
                "all_one": Bin.values(1),
                "walking_one": Bin.values(2),
                "walking_zero": Bin.values(3),
            },
            description="C-PAYLOAD R-PAYLOAD-FIELDS: payload bit-pattern family",
        ),
        CoverPointDef(
            "field_lane_source",
            {"from_lane0": Bin.values(0), "from_lane1": Bin.values(1)},
            description="C-PAYLOAD R-PAYLOAD-FIELDS: input lane that supplied the request",
        ),
        CoverPointDef(
            "field_route",
            {
                "lane0_direct": Bin.values(0),
                "lane1_direct": Bin.values(1),
                "compacted_to_lane0": Bin.values(2),
                "slot_wrapped": Bin.values(3),
            },
            description="C-PAYLOAD R-PAYLOAD-FIELDS: output lane and slot rotation path",
        ),
        CoverPointDef(
            "field_checked",
            {
                "addr": Bin.values(0),
                "vaddr": Bin.values(1),
                "data": Bin.values(2),
                "mask": Bin.values(3),
                "wline": Bin.values(4),
            },
            description="C-PAYLOAD R-PAYLOAD-FIELDS: field compared bit-for-bit on valid output lane",
        ),
        CoverPointDef(
            "field_result",
            {"all_fields_preserved": Bin.values(0)},
            description="C-PAYLOAD R-PAYLOAD-FIELDS: all five fields compared on the valid lane",
        ),
    ),
    description=(
        "G-PAYLOAD; requirement: R-PAYLOAD-FIELDS; checkpoint: C-PAYLOAD; "
        "scenarios: S-PAYLOAD-WALK, S-PAYLOAD-ROTATE, S-RESET-DATA; observed ports: "
        "io_toSbuffer_req_0/1_bits_addr/vaddr/data/mask/wline"
    ),
)


# ---------------------------------------------------------------------------
# G-IDLE: disabled input payload noise and empty-state isolation
# ---------------------------------------------------------------------------
IDLE = CoverGroupDef(
    "idle",
    (
        CoverPointDef(
            "idle_context",
            {"empty": Bin.values(0), "one_backpressured": Bin.values(1)},
            description="C-IDLE R-IDLE-NOISE: idle-noise context",
        ),
        CoverPointDef(
            "noise_kind",
            {
                "payload_toggle": Bin.values(0),
                "ready_toggle": Bin.values(1),
                "repeated_no_valid": Bin.values(2),
            },
            description="C-IDLE R-IDLE-NOISE: disabled-input noise kind",
        ),
        CoverPointDef(
            "idle_effect",
            {
                "no_write": Bin.values(0),
                "no_valid_output": Bin.values(1),
                "no_credit_pulse": Bin.values(2),
                "empty_holds": Bin.values(3),
                "subsequent_txn_ok": Bin.values(4),
            },
            description="C-IDLE R-IDLE-NOISE: observed no-side-effect and recovery checks",
        ),
    ),
    description=(
        "G-IDLE; requirement: R-IDLE-NOISE; checkpoint: C-IDLE; scenario: S-IDLE-NOISE; "
        "observed ports: io_fromDeqModule_0/1_valid, payload, ready, "
        "io_toSbuffer_req_0/1_valid, io_deqPtrMove_0/1, io_empty"
    ),
)


# ---------------------------------------------------------------------------
# G-CONCURRENT: sustained legal traffic conservation and throughput
# ---------------------------------------------------------------------------
CONCURRENT = CoverGroupDef(
    "concurrent",
    (
        CoverPointDef(
            "traffic_mode",
            {
                "seeded_random_conserve": Bin.values(0),
                "continuous_throughput": Bin.values(1),
            },
            description="C-CONCURRENT/C-THROUGHPUT: sustained-traffic mode",
        ),
        CoverPointDef(
            "conserve_invariant",
            {
                "per_cycle_uid_balance": Bin.values(0),
                "ordered_consumption": Bin.values(1),
                "final_drain_empty": Bin.values(2),
            },
            description="C-CONCURRENT R-CONCURRENT-CONSERVE: UID conservation obligations",
        ),
        CoverPointDef(
            "throughput_check",
            {
                "both_ready_continuous": Bin.values(0),
                "no_unjustified_stall": Bin.values(1),
                "window_conservation": Bin.values(2),
                "drain_after_window": Bin.values(3),
            },
            description="C-THROUGHPUT R-CONCURRENT-THROUGHPUT: continuous window checks",
        ),
    ),
    description=(
        "G-CONCURRENT; requirements: R-CONCURRENT-CONSERVE, R-CONCURRENT-THROUGHPUT; "
        "checkpoints: C-CONCURRENT, C-THROUGHPUT; scenarios: S-CONCURRENT-CONSERVE, "
        "S-CONCURRENT-THROUGHPUT; observed ports: per-cycle input/output handshakes, "
        "UID ledger, io_empty"
    ),
)


FORMAL_GROUP_DEFS: Mapping[str, CoverGroupDef] = {
    "reset": RESET,
    "admit": ADMIT,
    "order": ORDER,
    "hold": HOLD,
    "reuse": REUSE,
    "credit": CREDIT,
    "payload": PAYLOAD,
    "idle": IDLE,
    "concurrent": CONCURRENT,
}


GROUP_TRACEABILITY: Mapping[str, Mapping[str, Any]] = {
    "reset": {
        "behavior_group": "G-RESET",
        "requirements": ("R-RESET-STATE", "R-RESET-EDGE", "R-RESET-DATA-OPEN"),
        "checkpoints": ("C-RESET", "C-RESET-EDGE", "C-RESET-DATA"),
        "scenarios": (
            "S-RESET-IDLE",
            "S-RESET-OUTSTANDING",
            "S-RESET-EDGE",
            "S-RESET-DATA",
        ),
        "observation": (
            "io_empty, output valid, input ready and io_deqPtrMove during and "
            "after reset; valid-lane payload comparison"
        ),
    },
    "admit": {
        "behavior_group": "G-ADMIT",
        "requirements": ("R-DOMAIN-LEGAL", "R-ADMIT-READY", "R-ADMIT-ACCEPT"),
        "checkpoints": ("C-DOMAIN-STATIC", "C-ADMIT", "C-ADMIT-ACCEPT"),
        "scenarios": (
            "S-DOMAIN-STATIC",
            "S-ADMIT-READY",
            "S-ADMIT-SINGLE",
            "S-ADMIT-DUAL",
            "S-ADMIT-PARTIAL",
            "S-ADMIT-BLOCKED",
        ),
        "observation": (
            "input/output handshakes, ready pair vs independent capacity 2-n+d, "
            "accepted UID ledger and static domain rejection"
        ),
    },
    "order": {
        "behavior_group": "G-ORDER",
        "requirements": (
            "R-ORDER-FIFO",
            "R-ORDER-COMPACT",
            "R-ORDER-NO-BYPASS",
            "R-ORDER-EMPTY",
        ),
        "checkpoints": ("C-ORDER", "C-COMPACT", "C-NO-BYPASS", "C-EMPTY"),
        "scenarios": (
            "S-ORDER-FIFO",
            "S-ORDER-COMPACT",
            "S-ORDER-NO-BYPASS",
            "S-ORDER-EMPTY",
        ),
        "observation": (
            "output lanes and payload on valid cycles, compaction next cycle, "
            "edge visibility and io_empty vs independent queue length"
        ),
    },
    "hold": {
        "behavior_group": "G-HOLD",
        "requirements": ("R-HOLD-BACKPRESSURE",),
        "checkpoints": ("C-HOLD",),
        "scenarios": ("S-HOLD-BACKPRESSURE",),
        "observation": (
            "valid/payload stability under backpressure, no early io_deqPtrMove, "
            "and exactly-once consumption after release"
        ),
    },
    "reuse": {
        "behavior_group": "G-REUSE",
        "requirements": (
            "R-REUSE-CAPACITY",
            "R-REUSE-FULL-BLOCK",
            "R-CREDIT-SAME-CYCLE",
        ),
        "checkpoints": ("C-REUSE", "C-REUSE-FULL", "C-CREDIT-SAME-CYCLE"),
        "scenarios": (
            "S-REUSE-ONE-ONE",
            "S-REUSE-TWO-TWO",
            "S-REUSE-ONE-TWO",
            "S-REUSE-TWO-ONE",
            "S-REUSE-FULL",
        ),
        "observation": (
            "same-cycle ready, input acceptance, old output payload, next-cycle "
            "queue content and independent old/new UID ledgers"
        ),
    },
    "credit": {
        "behavior_group": "G-CREDIT",
        "requirements": (
            "R-CREDIT-PRESERVE",
            "R-CREDIT-SPLIT",
            "R-CREDIT-SAME-CYCLE",
        ),
        "checkpoints": ("C-CREDIT", "C-CREDIT-SPLIT", "C-CREDIT-SAME-CYCLE"),
        "scenarios": (
            "S-CREDIT-PRESERVE",
            "S-CREDIT-SPLIT-PAIR",
            "S-CREDIT-SPLIT-SEPARATE",
            "S-CREDIT-ZERO",
            "S-CREDIT-SAME-CYCLE",
        ),
        "observation": (
            "saved lane0 credit and lane1 fixed credit, output fire and "
            "io_deqPtrMove_0/1 pulse gating"
        ),
    },
    "payload": {
        "behavior_group": "G-PAYLOAD",
        "requirements": ("R-PAYLOAD-FIELDS",),
        "checkpoints": ("C-PAYLOAD",),
        "scenarios": ("S-PAYLOAD-WALK", "S-PAYLOAD-ROTATE", "S-RESET-DATA"),
        "observation": (
            "all five payload fields compared on each valid output lane and across "
            "lane compaction/slot wrap; invalid-lane payload not compared"
        ),
    },
    "idle": {
        "behavior_group": "G-IDLE",
        "requirements": ("R-IDLE-NOISE",),
        "checkpoints": ("C-IDLE",),
        "scenarios": ("S-IDLE-NOISE",),
        "observation": (
            "no valid/credit/occupancy side effect while input valid=0, followed by "
            "a normal accepted and consumed transaction"
        ),
    },
    "concurrent": {
        "behavior_group": "G-CONCURRENT",
        "requirements": (
            "R-CONCURRENT-CONSERVE",
            "R-CONCURRENT-THROUGHPUT",
        ),
        "checkpoints": ("C-CONCURRENT", "C-THROUGHPUT"),
        "scenarios": (
            "S-CONCURRENT-CONSERVE",
            "S-CONCURRENT-THROUGHPUT",
        ),
        "observation": (
            "per-cycle UID balance, order, drain to empty and continuous throughput "
            "window conservation with recorded seed"
        ),
    },
}


class EnterSbufferCoverage:
    """Runtime holder for the nine formal functional cover groups."""

    def __init__(
        self,
        *,
        instance_prefix: str = "entersbufferqueue",
        capture: bool = True,
    ) -> None:
        if not instance_prefix:
            raise ValueError("instance_prefix must not be empty")
        self.instance_prefix = instance_prefix
        self.capture = capture
        self.groups: dict[str, CoverGroup] = {
            name: definition.instantiate(
                f"{instance_prefix}.{name}",
                capture=capture,
            )
            for name, definition in FORMAL_GROUP_DEFS.items()
        }
        self.reset = self.groups["reset"]
        self.admit = self.groups["admit"]
        self.order = self.groups["order"]
        self.hold = self.groups["hold"]
        self.reuse = self.groups["reuse"]
        self.credit = self.groups["credit"]
        self.payload = self.groups["payload"]
        self.idle = self.groups["idle"]
        self.concurrent = self.groups["concurrent"]

    @property
    def group_list(self) -> tuple[CoverGroup, ...]:
        return tuple(self.groups.values())

    def sample_reset(
        self,
        *,
        reset_context: int,
        old_uid_result: int,
        post_reset_progress: int,
        edge_observation: int,
        data_lane_observation: int,
    ):
        return self.reset.sample(
            {
                "reset_context": reset_context,
                "old_uid_result": old_uid_result,
                "post_reset_progress": post_reset_progress,
                "edge_observation": edge_observation,
                "data_lane_observation": data_lane_observation,
            }
        )

    def sample_admit(
        self,
        *,
        occupancy_before: int,
        out_fire_count: int,
        ready_pair: int,
        accept_count: int,
        admit_case: int,
        domain_event: int,
    ):
        return self.admit.sample(
            {
                "occupancy_before": occupancy_before,
                "out_fire_count": out_fire_count,
                "ready_pair": ready_pair,
                "accept_count": accept_count,
                "admit_case": admit_case,
                "domain_event": domain_event,
            }
        )

    def sample_order(
        self,
        *,
        order_event: int,
        queue_length: int,
        empty: int,
        no_bypass: int,
    ):
        return self.order.sample(
            {
                "order_event": order_event,
                "queue_length": queue_length,
                "empty": empty,
                "no_bypass": no_bypass,
            }
        )

    def sample_hold(
        self,
        *,
        hold_depth: int,
        hold_cycles: int,
        hold_state: int,
        resume_pattern: int,
    ):
        return self.hold.sample(
            {
                "hold_depth": hold_depth,
                "hold_cycles": hold_cycles,
                "hold_state": hold_state,
                "resume_pattern": resume_pattern,
            }
        )

    def sample_reuse(
        self,
        *,
        reuse_form: int,
        full_block_fire: int,
        isolation_check: int,
        reuse_credit_context: int,
    ):
        return self.reuse.sample(
            {
                "reuse_form": reuse_form,
                "full_block_fire": full_block_fire,
                "isolation_check": isolation_check,
                "reuse_credit_context": reuse_credit_context,
            }
        )

    def sample_credit(
        self,
        *,
        credit_value: int,
        fire: int,
        credit_event: int,
        split_case: int,
        same_cycle_case: int,
        pulse_total: int,
        credit_path: int,
    ):
        return self.credit.sample(
            {
                "credit_value": credit_value,
                "fire": fire,
                "credit_event": credit_event,
                "split_case": split_case,
                "same_cycle_case": same_cycle_case,
                "pulse_total": pulse_total,
                "credit_path": credit_path,
            }
        )

    def sample_payload(
        self,
        *,
        field_mode: int,
        field_lane_source: int,
        field_route: int,
        field_checked: int,
        field_result: int,
    ):
        return self.payload.sample(
            {
                "field_mode": field_mode,
                "field_lane_source": field_lane_source,
                "field_route": field_route,
                "field_checked": field_checked,
                "field_result": field_result,
            }
        )

    def sample_idle(
        self,
        *,
        idle_context: int,
        noise_kind: int,
        idle_effect: int,
    ):
        return self.idle.sample(
            {
                "idle_context": idle_context,
                "noise_kind": noise_kind,
                "idle_effect": idle_effect,
            }
        )

    def sample_concurrent(
        self,
        *,
        traffic_mode: int,
        conserve_invariant: int,
        throughput_check: int,
    ):
        return self.concurrent.sample(
            {
                "traffic_mode": traffic_mode,
                "conserve_invariant": conserve_invariant,
                "throughput_check": throughput_check,
            }
        )

    def report(self) -> dict[str, Any]:
        return {name: group.report() for name, group in self.groups.items()}


def create_formal_coverage(
    *, instance_prefix: str = "entersbufferqueue"
) -> EnterSbufferCoverage:
    """Create captured formal groups for environment/transaction sampling."""
    return EnterSbufferCoverage(instance_prefix=instance_prefix, capture=True)


SELFTEST_SCHEMA = CoverGroupDef(
    "coverage_selftest",
    (
        CoverPointDef(
            "path",
            {
                "happy": Bin.values(0),
                "fault_injected": Bin.values(1),
            },
            description="Auxiliary self-check only; never represents DUT functional coverage",
        ),
        CoverPointDef(
            "verdict",
            {
                "accepted": Bin.values(0),
                "rejected": Bin.values(1),
            },
            description="Auxiliary local assertion outcome; sampling uses capture=False",
        ),
    ),
    description=(
        "Auxiliary coverage-model self-check group; capture=False; "
        "used only for local report() assertions, not formal DUT coverage"
    ),
)


def create_selftest_coverage(
    *, instance_prefix: str = "entersbufferqueue"
) -> CoverGroup:
    """Create an uncaptured self-check group for local sampling assertions."""
    return SELFTEST_SCHEMA.instantiate(
        f"{instance_prefix}.coverage_selftest",
        capture=False,
    )


def selftest_coverage_model() -> None:
    """Exercise local sampling and report assertions without formal capture."""
    group = create_selftest_coverage()
    group.sample({"path": 0, "verdict": 0})
    report = group.report()
    point_map = {item["name"]: item for item in report["points"]}
    assert point_map["path"]["counts"]["happy"] == 1, report
    assert point_map["path"]["counts"]["fault_injected"] == 0, report
    assert point_map["verdict"]["counts"]["accepted"] == 1, report
    assert report["samples"] == 1, report
    fault = create_selftest_coverage(instance_prefix="selftest_fault")
    fault.sample({"path": 1, "verdict": 1})
    fault_report = fault.report()
    fault_points = {item["name"]: item for item in fault_report["points"]}
    assert fault_points["path"]["counts"]["fault_injected"] == 1, fault_report
    assert fault_points["verdict"]["counts"]["rejected"] == 1, fault_report


# ---------------------------------------------------------------------------
# Checkpoint -> legal stimulus / sampling phase / valid condition / comparison
# ---------------------------------------------------------------------------
# The environment and future tests use these contracts when calling the
# sample_* methods. Direct port values are sampled synchronously just before
# each rising clock edge (or across held cycles for backpressure). Derived
# transaction attributes are sampled from the same immutable snapshot used by
# the independent checker so coverage cannot diverge from comparison.
CHECKPOINT_OBSERVATION_CONTRACTS: Mapping[str, Mapping[str, str]] = {
    "C-RESET": {
        "group": "reset",
        "sample": "sample_reset",
        "legal_stimulus": "async-high reset asserted while idle, with 1 item, or with 2 items queued",
        "sampling_phase": "during reset assertion, first cycle after release, and new-UID completion cycle",
        "valid_condition": "reset visible at port; all other inputs use legal prefix values",
        "comparison": "independent UID ledger and R-RESET-STATE port expectations",
    },
    "C-RESET-EDGE": {
        "group": "reset",
        "sample": "sample_reset",
        "legal_stimulus": "reset asserted and released outside and near a clock edge",
        "sampling_phase": "before/after assert and release edges",
        "valid_condition": "observation only; contract remains open until designer confirms edge semantics",
        "comparison": "recorded phase observation; no PASS claim without independent reset contract",
    },
    "C-RESET-DATA": {
        "group": "reset",
        "sample": "sample_reset",
        "legal_stimulus": "reset release followed by valid-lane output comparison and invalid-lane observation",
        "sampling_phase": "first valid output cycle and any invalid lane cycle",
        "valid_condition": "compare valid lanes only; invalid lane payload stays open",
        "comparison": "payload field compare on valid lane; invalid lane recorded as open residual",
    },
    "C-DOMAIN-STATIC": {
        "group": "admit",
        "sample": "sample_admit",
        "legal_stimulus": "static legal domain records plus injected illegal valid/ready prefix and overwide payload samples",
        "sampling_phase": "before dynamic traffic and during adapter domain checks",
        "valid_condition": "illegal probes must be rejected by adapter, never sent as DUT dynamic traffic",
        "comparison": "adapter static rejection result; ready-prefix contract source remains open",
    },
    "C-ADMIT": {
        "group": "admit",
        "sample": "sample_admit",
        "legal_stimulus": "legal prefix inputs with occupancy n=0/1/2 and legal output ready pairs (00,10,11)",
        "sampling_phase": "combinational ready sampled before each rising edge together with actual output fire count d",
        "valid_condition": "all input and output ready prefixes legal; ready must not assume input valid",
        "comparison": "independent capacity model 2-n+d and ready1 gated by ready0",
    },
    "C-ADMIT-ACCEPT": {
        "group": "admit",
        "sample": "sample_admit",
        "legal_stimulus": "single, dual, partial lane0-only, blocked, and retried unaccepted requests",
        "sampling_phase": "input handshake at rising edge; next-cycle lane visibility and later consumption",
        "valid_condition": "valid and ready both true on lane at the edge; unaccepted item retried on lane0 by upstream",
        "comparison": "independent accepted UID queue and payload store; unaccepted attempt creates no UID",
    },
    "C-ORDER": {
        "group": "order",
        "sample": "sample_order",
        "legal_stimulus": "at least three distinct UIDs accepted across slot wrap with single/continuous/backpressured consumption",
        "sampling_phase": "every output valid/fire cycle at rising edge",
        "valid_condition": "compare valid lanes only; lane0 is head, lane1 second",
        "comparison": "independent FIFO UID/payload ledger with exactly-once consumption obligation",
    },
    "C-COMPACT": {
        "group": "order",
        "sample": "sample_order",
        "legal_stimulus": "two queued entries, consume lane0 only with lane1 ready low, then consume remaining item",
        "sampling_phase": "cycle after lane0-only fire and subsequent consumption cycle",
        "valid_condition": "old lane1 must move to lane0 and lane1 valid becomes zero",
        "comparison": "independent compaction model and UID ledger",
    },
    "C-NO-BYPASS": {
        "group": "order",
        "sample": "sample_order",
        "legal_stimulus": "empty-queue acceptance and full-queue same-cycle output fire plus input acceptance",
        "sampling_phase": "acceptance cycle outputs before the edge and next cycle after the edge",
        "valid_condition": "new payload absent in acceptance cycle, visible only after edge",
        "comparison": "independent old-snapshot and new-request ledgers",
    },
    "C-EMPTY": {
        "group": "order",
        "sample": "sample_order",
        "legal_stimulus": "fill from empty to full, same-cycle equal drain/refill at full, then drain to empty",
        "sampling_phase": "every cycle at rising-edge snapshot",
        "valid_condition": "io_empty high iff independent queue length is zero",
        "comparison": "independent accepted/consumed queue length model",
    },
    "C-HOLD": {
        "group": "hold",
        "sample": "sample_hold",
        "legal_stimulus": "one or two queued entries with output ready low for multiple cycles then legal ready restore",
        "sampling_phase": "every backpressure cycle and recovery fire cycle",
        "valid_condition": "valid and payload stable, no credit pulse while held, exactly-once consumption after release",
        "comparison": "independent UID/payload/credit ledgers and cycle-by-cycle stability check",
    },
    "C-REUSE": {
        "group": "reuse",
        "sample": "sample_reuse",
        "legal_stimulus": "same-cycle combinations one_to_one, two_to_two, one_to_two, two_to_one",
        "sampling_phase": "same-cycle ready/fire/accept snapshot and next-cycle queue snapshot",
        "valid_condition": "released slot immediately available; old output payload isolated from new payload",
        "comparison": "independent capacity model and old/new UID ledgers",
    },
    "C-REUSE-FULL": {
        "group": "reuse",
        "sample": "sample_reuse",
        "legal_stimulus": "full queue with output fire counts d=0/1/2 and legal inputs",
        "sampling_phase": "combinational ready sampled before the rising edge",
        "valid_condition": "ready pair must not depend on input valid",
        "comparison": "independent capacity model 2-n+d and acceptance-limit check",
    },
    "C-CREDIT": {
        "group": "credit",
        "sample": "sample_credit",
        "legal_stimulus": "lane0 credit false/true and lane1 fixed-true requests through hold, compaction and slot reuse",
        "sampling_phase": "every output cycle for fire and io_deqPtrMove_0/1",
        "valid_condition": "pulse high iff corresponding output fire and saved credit true",
        "comparison": "independent per-UID credit ledger and pulse sum",
    },
    "C-CREDIT-SPLIT": {
        "group": "credit",
        "sample": "sample_credit",
        "legal_stimulus": "split_pair same-cycle halves, split_separate separate-cycle halves, and zero_credit lane0 request",
        "sampling_phase": "each half consumption cycle and total pulse count",
        "valid_condition": "credit-false consumption produces no pulse; split total credit equals 1; zero equals 0",
        "comparison": "independent half-write credit ledger",
    },
    "C-CREDIT-SAME-CYCLE": {
        "group": "credit",
        "sample": "sample_credit",
        "legal_stimulus": "same-cycle old consumption and new acceptance with old/new credits differing in both directions",
        "sampling_phase": "old consumption cycle and next-cycle new consumption cycle",
        "valid_condition": "old pulse uses old saved credit; new credit becomes visible only after edge",
        "comparison": "independent edge-separated old/new credit ledgers",
    },
    "C-PAYLOAD": {
        "group": "payload",
        "sample": "sample_payload",
        "legal_stimulus": "all-zero/all-one/walking-one/walking-zero payloads across both input lanes, compaction and slot wrap",
        "sampling_phase": "each valid output lane handshake snapshot",
        "valid_condition": "five fields compared bit-for-bit on valid lanes only; invalid lanes excluded",
        "comparison": "independent per-UID payload storage captured at input handshake",
    },
    "C-IDLE": {
        "group": "idle",
        "sample": "sample_idle",
        "legal_stimulus": "input valid low with random payload/ready toggles on empty queue and on one-entry backpressured queue",
        "sampling_phase": "each disabled-noise cycle and following legal transaction",
        "valid_condition": "no write, no valid output, no credit pulse, empty correct; later legal transaction succeeds",
        "comparison": "independent occupancy ledger and port side-effect checks",
    },
    "C-CONCURRENT": {
        "group": "concurrent",
        "sample": "sample_concurrent",
        "legal_stimulus": "seeded legal prefix random traffic with legal ready prefix until fair drain",
        "sampling_phase": "every traffic cycle and final drain cycle; seed recorded on test node",
        "valid_condition": "accepted UID set equals consumed plus outstanding; order preserved; final empty high",
        "comparison": "independent UID FIFO ledger and conservation invariant",
    },
    "C-THROUGHPUT": {
        "group": "concurrent",
        "sample": "sample_concurrent",
        "legal_stimulus": "continuous legal prefix input with downstream ready held high for a multi-cycle window then drain",
        "sampling_phase": "each cycle of the continuous window and drain",
        "valid_condition": "accept/consume/outstanding conservation each cycle with no unjustified stall",
        "comparison": "independent cycle count model and UID ledger",
    },
}


_DOMAIN_EVENT_CODES: Mapping[str, int] = {
    "legal_prefix_accepted": 0,
    "illegal_valid_prefix_rejected": 1,
    "illegal_ready_prefix_rejected": 2,
    "overwide_payload_rejected": 3,
}


class EnterSbufferCoverageSampler:
    """Transaction-path sampler for the nine formal functional groups.

    The sampler consumes only the immutable pre-edge CycleSnapshot, the
    independent software ledger state before/after the edge and static
    legal-domain rejection events recorded by the adapter.  It never reads DUT
    internal state.  EnterSbufferChecker.observe calls on_cycle only after the
    scoreboard comparison for that cycle has passed.
    """

    SENTINEL = -1

    def __init__(self, coverage: EnterSbufferCoverage) -> None:
        self.coverage = coverage
        self.prev_snapshot: Any | None = None
        self.prev_n = 0
        self.prev_fire_lanes: tuple[int, ...] = ()
        self.prev_accepted: tuple[Any, ...] = ()
        self.prev_reuse_new: tuple[Any, ...] = ()
        self.prev_was_hold = False
        self.prev_hold_depth: int | None = None
        self.prev_hold_payloads: Any | None = None
        self.hold_cycles = 0
        self.expect_compaction_uid: int | None = None
        self.in_reset = False
        self.pending_assert_phase = "outside"
        self.pending_release_phase = "outside"
        self.post_reset_accepted: set[int] = set()
        self.post_reset_observed = False
        self.accepted_order: list[int] = []
        self.history: dict[int, dict[str, Any]] = {}
        self.next_accept_ordinal = 0
        self.seen_offered_uids: set[int] = set()
        self.accepted_seen_uids: set[int] = set()
        self.seen_idle_noise = False
        self.seen_lane0_false_accept = False
        self.consecutive_idle = 0
        self.seen_continuous = False

    # -- sampling helpers: unspecified points use a value that matches no bin --
    def _sample_reset(self, **overrides: int) -> None:
        values = {
            "reset_context": self.SENTINEL,
            "old_uid_result": self.SENTINEL,
            "post_reset_progress": self.SENTINEL,
            "edge_observation": self.SENTINEL,
            "data_lane_observation": self.SENTINEL,
        }
        values.update(overrides)
        self.coverage.sample_reset(**values)

    def _sample_admit(self, **overrides: int) -> None:
        values = {
            "occupancy_before": self.SENTINEL,
            "out_fire_count": self.SENTINEL,
            "ready_pair": self.SENTINEL,
            "accept_count": self.SENTINEL,
            "admit_case": self.SENTINEL,
            "domain_event": self.SENTINEL,
        }
        values.update(overrides)
        self.coverage.sample_admit(**values)

    def _sample_order(self, **overrides: int) -> None:
        values = {
            "order_event": self.SENTINEL,
            "queue_length": self.SENTINEL,
            "empty": self.SENTINEL,
            "no_bypass": self.SENTINEL,
        }
        values.update(overrides)
        self.coverage.sample_order(**values)

    def _sample_hold(self, **overrides: int) -> None:
        values = {
            "hold_depth": self.SENTINEL,
            "hold_cycles": self.SENTINEL,
            "hold_state": self.SENTINEL,
            "resume_pattern": self.SENTINEL,
        }
        values.update(overrides)
        self.coverage.sample_hold(**values)

    def _sample_reuse(self, **overrides: int) -> None:
        values = {
            "reuse_form": self.SENTINEL,
            "full_block_fire": self.SENTINEL,
            "isolation_check": self.SENTINEL,
            "reuse_credit_context": self.SENTINEL,
        }
        values.update(overrides)
        self.coverage.sample_reuse(**values)

    def _sample_credit(self, **overrides: int) -> None:
        values = {
            "credit_value": self.SENTINEL,
            "fire": self.SENTINEL,
            "credit_event": self.SENTINEL,
            "split_case": self.SENTINEL,
            "same_cycle_case": self.SENTINEL,
            "pulse_total": self.SENTINEL,
            "credit_path": self.SENTINEL,
        }
        values.update(overrides)
        self.coverage.sample_credit(**values)

    def _sample_payload(self, **overrides: int) -> None:
        values = {
            "field_mode": self.SENTINEL,
            "field_lane_source": self.SENTINEL,
            "field_route": self.SENTINEL,
            "field_checked": self.SENTINEL,
            "field_result": self.SENTINEL,
        }
        values.update(overrides)
        self.coverage.sample_payload(**values)

    def _sample_idle(self, **overrides: int) -> None:
        values = {
            "idle_context": self.SENTINEL,
            "noise_kind": self.SENTINEL,
            "idle_effect": self.SENTINEL,
        }
        values.update(overrides)
        self.coverage.sample_idle(**values)

    def _sample_concurrent(self, **overrides: int) -> None:
        values = {
            "traffic_mode": self.SENTINEL,
            "conserve_invariant": self.SENTINEL,
            "throughput_check": self.SENTINEL,
        }
        values.update(overrides)
        self.coverage.sample_concurrent(**values)

    # -- adapter/static event hooks --
    def record_reset_phase(self, assert_phase: str, release_phase: str) -> None:
        if assert_phase not in ("outside", "near"):
            raise ValueError(f"invalid reset assert phase: {assert_phase!r}")
        if release_phase not in ("outside", "near"):
            raise ValueError(f"invalid reset release phase: {release_phase!r}")
        self.pending_assert_phase = assert_phase
        self.pending_release_phase = release_phase

    def on_domain_event(self, event: str) -> None:
        if event not in _DOMAIN_EVENT_CODES:
            raise ValueError(f"unknown domain event: {event!r}")
        self._sample_admit(domain_event=_DOMAIN_EVENT_CODES[event])

    # -- per-cycle sampling --
    def _on_reset_cycle(self, snapshot: Any, pre_queue: tuple[Any, ...]) -> None:
        n = len(pre_queue)
        if not self.in_reset:
            self.in_reset = True
            self._sample_reset(reset_context=n if n <= 2 else self.SENTINEL)
            self._sample_reset(
                edge_observation=1 if self.pending_assert_phase == "near" else 0
            )
        if n == 0:
            self._sample_reset(old_uid_result=0)
        else:
            if snapshot.out_valid == (0, 0):
                self._sample_reset(old_uid_result=1)
            if snapshot.deq_ptr_move == (0, 0):
                self._sample_reset(old_uid_result=2)
        self.post_reset_accepted.clear()
        self.post_reset_observed = False
        self.hold_cycles = 0
        self.prev_was_hold = False
        self.prev_hold_depth = None
        self.prev_hold_payloads = None
        self.expect_compaction_uid = None
        self.prev_n = 0
        self.prev_fire_lanes = ()
        self.prev_accepted = ()
        self.prev_reuse_new = ()
        self.consecutive_idle = 0
        self.seen_continuous = False
        self.seen_offered_uids.clear()
        self.accepted_seen_uids.clear()
        self.seen_lane0_false_accept = False
        self.prev_snapshot = snapshot

    @staticmethod
    def _ledger_conserved(model: Any) -> bool:
        return len(model.accepted) == (
            len(model.completed) + len(model.cancelled) + len(model.queue)
        )

    @staticmethod
    def _classify_payload(payload: Any) -> int:
        fields = (payload.addr, payload.vaddr, payload.data, payload.mask)
        widths = (48, 50, 128, 16)
        if all(v == 0 for v in fields) and payload.wline == 0:
            return 0
        if all(v == (1 << w) - 1 for v, w in zip(fields, widths)) and payload.wline == 1:
            return 1
        if all(v.bit_count() == 1 for v in fields) and payload.wline == 1:
            return 2
        if all(v.bit_count() == w - 1 for v, w in zip(fields, widths)) and payload.wline == 0:
            return 3
        return -1

    def on_cycle(
        self,
        snapshot: Any,
        pre_queue: tuple[Any, ...],
        offer: Any,
        model: Any,
    ) -> None:
        if snapshot.reset:
            self._on_reset_cycle(snapshot, pre_queue)
            return

        if self.in_reset:
            self.in_reset = False
            self._sample_reset(
                edge_observation=3 if self.pending_release_phase == "near" else 2
            )
        self.post_reset_observed = True

        if any(snapshot.out_valid):
            self._sample_reset(data_lane_observation=0)
        if any(v == 0 for v in snapshot.out_valid):
            self._sample_reset(data_lane_observation=1)

        n = len(pre_queue)
        out_ready = snapshot.out_ready
        fire_lanes = [
            lane for lane in (0, 1) if snapshot.out_valid[lane] and out_ready[lane]
        ]
        d = len(fire_lanes)
        accepted: list[tuple[int, Any]] = []
        if offer is not None:
            for lane in (0, 1):
                if snapshot.in_valid[lane] and snapshot.in_ready[lane]:
                    request = offer.request_for_lane(lane)
                    if request is not None:
                        accepted.append((lane, request))
        a = len(accepted)
        ready_pair = snapshot.in_ready[0] | (snapshot.in_ready[1] << 1)
        completed = [
            (lane, pre_queue[lane]) for lane in fire_lanes if lane < n
        ]

        # -- compaction and held-request history --
        compacted_now = False
        if (
            self.expect_compaction_uid is not None
            and n >= 1
            and pre_queue[0].uid == self.expect_compaction_uid
            and snapshot.out_valid == (1, 0)
        ):
            compacted_now = True
            self.history.setdefault(pre_queue[0].uid, {})["compacted"] = True
        self.expect_compaction_uid = None
        if n >= 2 and fire_lanes == [0]:
            self.expect_compaction_uid = pre_queue[1].uid

        backpressure = False
        if n >= 1 and snapshot.out_valid[0] and not out_ready[0]:
            backpressure = True
        if n >= 2 and snapshot.out_valid[1] and not out_ready[1]:
            backpressure = True
        if backpressure:
            for lane in (0, 1):
                if lane < n and snapshot.out_valid[lane] and not out_ready[lane]:
                    self.history.setdefault(pre_queue[lane].uid, {})["held"] = True

        retry_accepted = any(
            request.uid in self.seen_offered_uids
            and request.uid not in self.accepted_seen_uids
            for _, request in accepted
        )
        for lane, request in accepted:
            info = self.history.setdefault(request.uid, {})
            info["origin_lane"] = lane
            info["ordinal"] = self.next_accept_ordinal
            self.next_accept_ordinal += 1
            if d > 0:
                info["reused"] = True
            self.accepted_order.append(request.uid)
            if self.post_reset_observed:
                self.post_reset_accepted.add(request.uid)
                self._sample_reset(post_reset_progress=0)

        # -- G-ADMIT --
        admit_case = self.SENTINEL
        if a == 0 and (snapshot.in_valid[0] or snapshot.in_valid[1]):
            admit_case = 0
        elif a == 2:
            admit_case = 2
        elif a == 1 and snapshot.in_valid == (1, 1):
            admit_case = 3
        elif a == 1 and snapshot.in_valid == (1, 0):
            admit_case = 1
        self._sample_admit(
            occupancy_before=n,
            out_fire_count=d,
            ready_pair=ready_pair,
            accept_count=a,
            admit_case=admit_case,
            domain_event=0,
        )
        if retry_accepted:
            self._sample_admit(admit_case=4)

        # -- G-ORDER --
        order_event = self.SENTINEL
        if compacted_now:
            order_event = 2
        elif snapshot.out_valid == (1, 1):
            order_event = 1
        elif snapshot.out_valid == (1, 0):
            order_event = 0
        no_bypass = self.SENTINEL
        if n == 0 and a > 0 and snapshot.out_valid == (0, 0):
            no_bypass = 0
        elif n == 2 and d > 0 and a > 0:
            no_bypass = 1
        self._sample_order(
            order_event=order_event,
            queue_length=n,
            empty=snapshot.empty,
            no_bypass=no_bypass,
        )
        if accepted and len(self.accepted_order) >= 3:
            self._sample_order(order_event=3)
        if self.prev_n > 0 and n == 0 and snapshot.empty == 1:
            self._sample_order(order_event=4)
        if self.prev_accepted:
            prev_payloads = {request.payload for request in self.prev_accepted}
            if any(
                snapshot.out_valid[lane]
                and snapshot.out_payload[lane] in prev_payloads
                for lane in (0, 1)
            ):
                self._sample_order(no_bypass=2)

        # -- G-HOLD --
        if backpressure:
            self.hold_cycles += 1
            depth = 0 if n == 1 else 1
            if self.hold_cycles == 1:
                cycles_bin = 1
            elif self.hold_cycles == 2:
                cycles_bin = 2
            else:
                cycles_bin = 3
            stable = self.SENTINEL
            if (
                self.hold_cycles >= 2
                and self.prev_was_hold
                and self.prev_snapshot is not None
                and snapshot.out_valid == self.prev_snapshot.out_valid
                and all(
                    snapshot.out_payload[lane] == self.prev_snapshot.out_payload[lane]
                    for lane in (0, 1)
                    if snapshot.out_valid[lane]
                )
            ):
                stable = 0 if n == 1 else 1
            self._sample_hold(
                hold_depth=depth, hold_cycles=cycles_bin, hold_state=stable
            )
            if snapshot.deq_ptr_move == (0, 0):
                self._sample_hold(hold_state=2)
            self.prev_was_hold = True
            self.prev_hold_depth = depth
            self.prev_hold_payloads = snapshot.out_payload
        else:
            if self.prev_was_hold:
                if self.prev_hold_depth == 1:
                    if fire_lanes == [0, 1]:
                        self._sample_hold(resume_pattern=1)
                    elif fire_lanes == [0]:
                        self._sample_hold(resume_pattern=0)
                if d > 0:
                    self._sample_hold(hold_state=3)
            self.hold_cycles = 0
            self.prev_was_hold = False
            self.prev_hold_depth = None
            self.prev_hold_payloads = None

        # -- G-REUSE --
        ledger_ok = self._ledger_conserved(model)
        previous_reuse_new = self.prev_reuse_new
        if d > 0 and a > 0:
            form = self.SENTINEL
            if n == 1 and d == 1 and a == 1:
                form = 0
            elif n == 2 and d == 2 and a == 2:
                form = 1
            elif n == 1 and d == 1 and a == 2:
                form = 2
            elif n == 2 and d == 1 and a == 1:
                form = 3
            old_credits = [pre_queue[lane].credit for lane in fire_lanes if lane < n]
            new_credits = [request.credit for _, request in accepted]
            context = self.SENTINEL
            if any(old_credits) and any(not credit for credit in new_credits):
                context = 0
            if any(not credit for credit in old_credits) and any(new_credits):
                context = 1
            self._sample_reuse(
                reuse_form=form,
                isolation_check=0 if ledger_ok else self.SENTINEL,
                reuse_credit_context=context,
            )
            if ledger_ok:
                self._sample_reuse(isolation_check=2)
            if all(
                snapshot.deq_ptr_move[lane] == int(pre_queue[lane].credit)
                for lane in fire_lanes
                if lane < n
            ):
                self._sample_credit(same_cycle_case=2)
            if context == 0:
                self._sample_credit(same_cycle_case=0)
            elif context == 1:
                self._sample_credit(same_cycle_case=1)
            self.prev_reuse_new = tuple(request for _, request in accepted)
        else:
            self.prev_reuse_new = ()
        if n == 2:
            self._sample_reuse(
                full_block_fire={0: 0, 1: 1, 2: 2}.get(d, self.SENTINEL)
            )
        if previous_reuse_new:
            reuse_payloads = {request.payload for request in previous_reuse_new}
            if any(
                snapshot.out_valid[lane]
                and snapshot.out_payload[lane] in reuse_payloads
                for lane in (0, 1)
            ):
                self._sample_reuse(isolation_check=1)

        # -- G-CREDIT --
        for lane in (0, 1):
            if lane < n and snapshot.out_valid[lane]:
                request = pre_queue[lane]
                self._sample_credit(
                    credit_value=int(request.credit),
                    fire=1 if lane in fire_lanes else 0,
                )
        for lane, request in completed:
            if lane == 0 and not request.credit:
                self._sample_credit(credit_event=0)
            elif lane == 0 and request.credit:
                self._sample_credit(credit_event=1)
            elif lane == 1:
                self._sample_credit(credit_event=2)
            if snapshot.deq_ptr_move[lane] == int(request.credit):
                info = self.history.get(request.uid, {})
                if info.get("held"):
                    self._sample_credit(credit_path=0)
                if info.get("compacted"):
                    self._sample_credit(credit_path=1)
                if info.get("reused"):
                    self._sample_credit(credit_path=2)
                    self._sample_credit(same_cycle_case=3)
        if backpressure and snapshot.deq_ptr_move == (0, 0):
            self._sample_credit(credit_event=3)
        if snapshot.out_valid == (0, 0) and snapshot.deq_ptr_move == (0, 0):
            self._sample_credit(credit_event=4)
        pulse_sum = sum(snapshot.deq_ptr_move)
        if pulse_sum in (0, 1, 2):
            self._sample_credit(pulse_total=pulse_sum)

        accepted_l0_false = any(
            lane == 0 and not request.credit for lane, request in accepted
        )
        accepted_l1_true = any(
            lane == 1 and request.credit for lane, request in accepted
        )
        if accepted_l0_false and accepted_l1_true:
            self._sample_credit(split_case=0)
        if accepted_l1_true and self.seen_lane0_false_accept:
            self._sample_credit(split_case=1)
        if any(
            lane == 0
            and not request.credit
            and n == 1
            and d == 1
            and snapshot.deq_ptr_move == (0, 0)
            for lane, request in completed
        ):
            self._sample_credit(split_case=2)
        if accepted_l0_false:
            self.seen_lane0_false_accept = True

        # -- G-PAYLOAD --
        for lane in (0, 1):
            if lane < n and snapshot.out_valid[lane]:
                request = pre_queue[lane]
                payload = snapshot.out_payload[lane]
                info = self.history.get(request.uid, {})
                route = self.SENTINEL
                if info.get("compacted"):
                    route = 2
                elif info.get("ordinal", 0) >= 2:
                    route = 3
                elif info.get("origin_lane") == 0 and lane == 0:
                    route = 0
                elif info.get("origin_lane") == 1 and lane == 1:
                    route = 1
                self._sample_payload(
                    field_mode=self._classify_payload(payload),
                    field_lane_source=0 if info.get("origin_lane", 0) == 0 else 1,
                    field_route=route,
                    field_result=0 if payload == request.payload else self.SENTINEL,
                )
                for index, field_name in enumerate(
                    ("addr", "vaddr", "data", "mask", "wline")
                ):
                    if getattr(payload, field_name) == getattr(
                        request.payload, field_name
                    ):
                        self._sample_payload(field_checked=index)

        # -- G-IDLE --
        if snapshot.in_valid == (0, 0):
            self.consecutive_idle += 1
            idle_context = self.SENTINEL
            if n == 0:
                idle_context = 0
            elif n == 1 and out_ready == (0, 0):
                idle_context = 1
            payload_toggle = (
                self.prev_snapshot is not None
                and self.prev_snapshot.in_valid == (0, 0)
                and snapshot.in_payload != self.prev_snapshot.in_payload
            )
            ready_toggle = (
                self.prev_snapshot is not None
                and snapshot.out_ready != self.prev_snapshot.out_ready
            )
            self._sample_idle(idle_context=idle_context)
            if payload_toggle:
                self._sample_idle(noise_kind=0)
            if ready_toggle:
                self._sample_idle(noise_kind=1)
            if self.consecutive_idle >= 2:
                self._sample_idle(noise_kind=2)
            if a == 0:
                self._sample_idle(idle_effect=0)
            if n == 0 and snapshot.out_valid == (0, 0):
                self._sample_idle(idle_effect=1)
            if snapshot.deq_ptr_move == (0, 0):
                self._sample_idle(idle_effect=2)
            if n == 0 and snapshot.empty == 1:
                self._sample_idle(idle_effect=3)
            if payload_toggle or ready_toggle or self.consecutive_idle >= 2:
                self.seen_idle_noise = True
        else:
            self.consecutive_idle = 0
        if self.seen_idle_noise and completed:
            self._sample_idle(idle_effect=4)

        # -- G-CONCURRENT --
        ordered_ok = (
            not model.cancelled
            and list(model.completed)
            == list(model.accepted)[: len(model.completed)]
        )
        continuous = (
            snapshot.in_valid == (1, 1)
            and out_ready == (1, 1)
            and snapshot.in_ready == (1, 1)
            and a == 2
        )
        if continuous:
            self._sample_concurrent(traffic_mode=1)
            self._sample_concurrent(throughput_check=0)
            self._sample_concurrent(throughput_check=1)
            if d == 2 and ledger_ok:
                self._sample_concurrent(throughput_check=2)
            self.seen_continuous = True
        elif (
            (snapshot.in_valid != (0, 0) or snapshot.out_valid != (0, 0))
            and (out_ready != (1, 1) or snapshot.in_valid != (1, 1))
            and (a > 0 or d > 0)
        ):
            self._sample_concurrent(traffic_mode=0)
        if (a > 0 or d > 0) and ledger_ok:
            self._sample_concurrent(conserve_invariant=0)
        if completed and ordered_ok:
            self._sample_concurrent(conserve_invariant=1)
        if (
            n == 0
            and snapshot.empty == 1
            and self.accepted_order
            and len(model.queue) == 0
            and len(model.accepted)
            == len(model.completed) + len(model.cancelled)
        ):
            self._sample_concurrent(conserve_invariant=2)
            if self.seen_continuous and self.prev_n > 0:
                self._sample_concurrent(throughput_check=3)

        # -- post-reset completion and end-of-cycle bookkeeping --
        for _, request in completed:
            if request.uid in self.post_reset_accepted:
                self._sample_reset(post_reset_progress=1)
        if offer is not None:
            for _, request in offer.lanes:
                self.seen_offered_uids.add(request.uid)
        for _, request in accepted:
            self.accepted_seen_uids.add(request.uid)
        self.prev_snapshot = snapshot
        self.prev_n = n
        self.prev_fire_lanes = tuple(fire_lanes)
        self.prev_accepted = tuple(request for _, request in accepted)


__all__ = [
    "ADMIT",
    "CHECKPOINT_OBSERVATION_CONTRACTS",
    "CONCURRENT",
    "CREDIT",
    "EnterSbufferCoverage",
    "EnterSbufferCoverageSampler",
    "FORMAL_GROUP_DEFS",
    "GROUP_TRACEABILITY",
    "HOLD",
    "IDLE",
    "ORDER",
    "PAYLOAD",
    "RESET",
    "REUSE",
    "SELFTEST_SCHEMA",
    "create_formal_coverage",
    "create_selftest_coverage",
    "selftest_coverage_model",
]
